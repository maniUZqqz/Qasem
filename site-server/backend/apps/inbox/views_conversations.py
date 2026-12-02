"""APIِ صندوقِ سه‌ستونه: فهرست، رشته پیام، پاسخ، یادداشت، انتقال، بستن و پیگیری.

The three-pane inbox API: list, thread, reply, note, transfer, close, follow-up.

Everything is scoped by `access.get_store(..., CONVERSATIONS)` first - the only
tenant-isolation check - and every conversation is looked up *inside* that
store, never by bare id.
"""
from __future__ import annotations

from datetime import timedelta

from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.utils import with_tag
from apps.customers import ai_retry
from apps.customers.models import Conversation, Message
from apps.stores import access

from . import contacts as contacts_mod
from . import followups, replies, serializers as ser, sla, team
from .models import CannedReply, ConversationMeta, InternalNote, MessageMeta
from .owed import OPEN_STATES, OWED, OWED_BY_AI, OWED_BY_PERSON  # noqa: F401 - re-exported for views_team

DEFAULT_PAGE = 50
MAX_PAGE = 500


def fail(code: str, message: str, http=status.HTTP_400_BAD_REQUEST) -> Response:
    """پاسخِ خطای هم‌شکل {error: {code, message}} با کدِ HTTP (پیش‌فرض ۴۰۰).

    ورودی: code, message, http=…؛ خروجی: Response.
    """
    return Response({"error": {"code": code, "message": message}}, status=http)


def store_of(request, store_id, *, write=False):
    """ذخیرهٔ «of»

    ورودی: request, store_id, write=False؛ خروجی: access.get_store(…).
    فراخوانی‌شده از: فایل‌های دیگر: inbox/views_crm.py.
    """
    return access.get_store(request.user, store_id, access.CONVERSATIONS, write=write)


def conversation_of(store, pk) -> Conversation:
    """گفتگوی pk را در همین فروشگاه برمی‌گرداند؛ نبود ⇒ ۴۰۴.

    ورودی: store, pk؛ خروجی: Conversation.
    مدل‌ها ⇐ خواندن: Conversation.
    فراخوانی‌شده از: فایل‌های دیگر: inbox/views_crm.py.
    """
    return get_object_or_404(
        Conversation.objects.select_related("customer", "assigned_to", "store"), pk=pk, store=store,
    )


class ListView(APIView):
    """نمای فهرستِ گفتگوهای صندوق (سه‌ستونه) با فیلتر و صفحه‌بندی."""
    # متدها: get.
    # مسیر: GET /api/v1/stores/<int:store_id>/inbox/v2/.
    # permission_classes = [IsAuthenticated].
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """فهرستِ گفتگوهای صندوقِ ورودیِ نسخهٔ ۲ با فیلتر، جست‌وجو، صفحه‌بندی و شمارنده‌های نوار کناری."""
        # مسیر: GET /api/v1/stores/<int:store_id>/inbox/v2/.
        # ورودی: request, store_id؛ خروجی: Response(…).
        # مدل‌ها ⇐ خواندن: Conversation.
        # فراخوانی می‌کند: store_of, _page_of.
        store = store_of(request, store_id)
        qp = request.query_params
        base = Conversation.objects.filter(store=store)
        show_tests = qp.get("test") in ("1", "true", "only")
        if qp.get("test") == "only":
            base = base.filter(Q(inbox_meta__is_test=True) | Q(customer__channel="web-test"))
        elif not show_tests:
            base = base.exclude(Q(inbox_meta__is_test=True) | Q(customer__channel="web-test"))

        rows = base.select_related("customer", "customer__inbox_link__contact", "assigned_to", "store", "inbox_meta")

        channels = [c.upper() for c in qp.get("channel", "").split(",") if c]
        if channels:
            rows = rows.filter(channel__in=channels)

        state = qp.get("state", "")
        if state == "open":
            rows = rows.filter(state__in=OPEN_STATES)
        elif state == "waiting":
            rows = rows.filter(OWED)
        elif state in ("AI", "HUMAN", "ESCALATED", "RESOLVED"):
            rows = rows.filter(state=state)

        assigned = qp.get("assigned", "")
        if assigned == "nobody":
            rows = rows.filter(assigned_to__isnull=True)
        elif assigned:
            if assigned == "me":
                rows = rows.filter(assigned_to=request.user)
            else:
                rows = rows.filter(assigned_to__username=assigned)
            if not state:
                # «مال من» counts the open ones (`counts.mine`); the list it opens must too.
                rows = rows.filter(state__in=OPEN_STATES)

        if qp.get("unread") in ("1", "true"):
            rows = rows.filter(inbox_meta__unread_count__gt=0)
        sla_filter = qp.get("sla")
        if sla_filter == "breached":
            rows = rows.filter(inbox_meta__sla_breached_at__isnull=False, inbox_meta__waiting_since__isnull=False)
        elif sla_filter == "warning":
            rows = rows.filter(
                inbox_meta__sla_warned_at__isnull=False, inbox_meta__sla_breached_at__isnull=True,
                inbox_meta__waiting_since__isnull=False,
            )
        if qp.get("tag"):
            rows = with_tag(rows, qp["tag"])
        term = (qp.get("q") or "").strip()
        if term:
            rows = rows.filter(
                Q(customer__name__icontains=term) | Q(customer__phone__icontains=term)
                | Q(customer__inbox_link__contact__phone__icontains=term)
                | Q(customer__inbox_link__contact__name__icontains=term)
                | Q(messages__text__icontains=term)
            ).distinct()

        limit, offset = _page_of(qp)
        # «Longest waiting first» for everyone owed an answer - a person's clock if it is
        # running, otherwise when the customer last wrote (an AI failure has no clock).
        owed_rows = (
            rows.filter(OWED)
            .annotate(_since=Coalesce("inbox_meta__waiting_since", "last_customer_at", "updated_at"))
            .order_by("_since", "id")
        )
        rest_rows = rows.exclude(OWED).order_by("-updated_at", "-id")
        owed_total = owed_rows.count()
        rest_total = rest_rows.count()
        page = list(owed_rows[offset: offset + limit]) if offset < owed_total else []
        owed_ids = {c.pk for c in page}  # these rows are the owed ones - no second question per row
        room = limit - len(page)
        if room > 0:
            rest_from = max(0, offset - owed_total)
            page += list(rest_rows[rest_from: rest_from + room])
        total = owed_total + rest_total

        everything = base
        now = timezone.now()
        cfg = team.settings_for(store)
        last_by_conversation = ser.last_visible_messages([c.pk for c in page])
        counts = {
            "waiting": everything.filter(OWED).count(),
            "unread": everything.filter(inbox_meta__unread_count__gt=0).count(),
            # The same set the «بدون مسئول» tab lists (assigned=nobody&state=waiting): a
            # thread the bot failed to answer is owed an answer too, and it has no owner.
            "unassigned": everything.filter(OWED, assigned_to__isnull=True).count(),
            "mine": everything.filter(assigned_to=request.user, state__in=OPEN_STATES).count(),
            "breached": everything.filter(
                inbox_meta__sla_breached_at__isnull=False, inbox_meta__waiting_since__isnull=False,
            ).count(),
            "tests": Conversation.objects.filter(store=store).filter(
                Q(inbox_meta__is_test=True) | Q(customer__channel="web-test")).count(),
        }
        by_channel = {
            row["channel"]: row["n"]
            for row in everything.filter(state__in=OPEN_STATES).order_by().values("channel").annotate(n=Count("id"))
        }
        members = []
        for user in team.members(store):
            profile = team.profile_for(store, user)
            members.append({"username": user.username, "name": profile.name, "status": profile.effective_status})
        return Response({
            "conversations": [
                ser.conversation_row(
                    c, me=request.user, last=last_by_conversation.get(c.pk), cfg=cfg, now=now, owed=c.pk in owed_ids,
                )
                for c in page
            ],
            "counts": counts,
            "by_channel": by_channel,
            #: how many conversations match the filters, and how many this page holds - the
            #: panel's «نمایش بیشتر» button appears while `total > offset + len(conversations)`.
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(page) < total,
            "now": now,
            "me": {
                "username": request.user.username,
                "can_write": access.can(request.user, store, access.CONVERSATIONS, write=True),
                "can_settings": access.can(request.user, store, access.SETTINGS, write=True),
                "is_staff": bool(request.user.is_staff),
            },
            "members": members,
        })


def _page_of(qp) -> tuple[int, int]:
    """(limit, offset) from the query string, clamped. A bad number is the default."""
    try:
        limit = int(qp.get("limit", DEFAULT_PAGE) or DEFAULT_PAGE)
    except (TypeError, ValueError):
        limit = DEFAULT_PAGE
    try:
        offset = int(qp.get("offset", 0) or 0)
    except (TypeError, ValueError):
        offset = 0
    return max(1, min(limit, MAX_PAGE)), max(0, offset)


class ThreadView(APIView):
    """One conversation: messages + internal notes, oldest first. Reading marks it read."""

    permission_classes = [IsAuthenticated]

    def get(self, request, store_id, pk):
        """رشتهٔ پیام‌های یک گفتگو (پیام‌ها، یادداشت‌ها، رویدادها)."""
        # مسیر: GET /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…).
        # فراخوانی می‌کند: store_of, conversation_of.
        store = store_of(request, store_id)
        conversation = conversation_of(store, pk)
        messages = list(
            conversation.messages.select_related("inbox_meta", "inbox_meta__author").order_by("-created_at", "-id")[:200]
        )
        notes = list(conversation.inbox_notes.select_related("author").order_by("-created_at")[:100])
        thread = [ser.message_json(m) for m in messages] + [ser.note_json(n) for n in notes]
        thread.sort(key=lambda item: (item["at"], item["id"]))
        if request.query_params.get("read", "1") != "0" and access.can(request.user, store, access.CONVERSATIONS, write=True):
            replies.mark_read(conversation)
        meta = getattr(conversation, "inbox_meta", None)
        return Response({
            "conversation": ser.conversation_row(conversation, me=request.user),
            "thread": thread,
            "followups": [
                ser.followup_json(f) for f in conversation.followups.filter(status="PENDING").select_related("assigned_to", "conversation__customer")
            ],
            "meta": {
                "first_response_seconds": meta.first_response_seconds if meta else None,
                "reopened_count": meta.reopened_count if meta else 0,
                "survey_sent_at": meta.survey_sent_at if meta else None,
            },
        })


class ReplyView(APIView):
    """نمای «ReplyView» — POST: به یک گفتگو پاسخ می‌دهد (از راهِ کانالِ همان گفتگو)"""
    # متدها: post.
    # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/reply/.
    # permission_classes = [IsAuthenticated].
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk):
        """POST: به یک گفتگو پاسخ می‌دهد (از راهِ کانالِ همان گفتگو)."""
        # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/reply/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…) | fail(…).
        # مدل‌ها ⇐ خواندن: CannedReply.
        # فراخوانی می‌کند: store_of, conversation_of, fail.
        store = store_of(request, store_id, write=True)
        conversation = conversation_of(store, pk)
        text = str(request.data.get("text", "")).strip()
        if not text:
            return fail("empty", "متن پیام خالی است.")
        if len(text) > 4000:
            return fail("too_long", "پیام بیش از ۴۰۰۰ نویسه است.")
        canned = None
        if request.data.get("canned_id"):
            canned = CannedReply.objects.filter(pk=request.data["canned_id"], store=store).first()
        result = replies.reply(conversation, request.user, text, canned=canned)
        return Response({
            "message": ser.message_json(result["message"]),
            "delivered": bool(result["outcome"].get("sent")),
            "reason": result["outcome"].get("reason", ""),
            "response_seconds": result["response_seconds"],
        })


class NoteView(APIView):
    """نمای «NoteView» — POST: یادداشتِ داخلی روی گفتگو می‌گذارد (@منشن ممکن است)"""
    # متدها: post.
    # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/note/.
    # permission_classes = [IsAuthenticated].
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk):
        """POST: یادداشتِ داخلی روی گفتگو می‌گذارد (@منشن ممکن است)."""
        # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/note/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…) | fail(…).
        # فراخوانی می‌کند: store_of, conversation_of, fail.
        store = store_of(request, store_id, write=True)
        conversation = conversation_of(store, pk)
        text = str(request.data.get("text", "")).strip()
        if not text:
            return fail("empty", "متن یادداشت خالی است.")
        note = replies.add_note(conversation, request.user, text[:4000])
        return Response(ser.note_json(note), status=status.HTTP_201_CREATED)


class AssignView(APIView):
    """Take it, hand it over (transfer, with a note), or put it back in the queue."""

    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk):
        """POST: گفتگو را برمی‌دارد، به دیگری واگذار می‌کند (با یادداشت) یا به صفِ بی‌مسئول برمی‌گرداند."""
        # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/assign/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…) | fail(…).
        # مدل‌ها ⇐ خواندن: User.
        # فراخوانی می‌کند: store_of, conversation_of, fail.
        store = store_of(request, store_id, write=True)
        conversation = conversation_of(store, pk)
        username = request.data.get("username")
        note = str(request.data.get("note", ""))[:300]
        if username in (None, "", "nobody"):
            team.transfer(conversation, None, by=request.user, note=note)
        else:
            person = request.user if username == "me" else User.objects.filter(username=username).first()
            if person is None or not access.can(person, store, access.CONVERSATIONS, write=True):
                return fail("not_a_member", "این شخص عضو تیم پاسخ‌گویی این فروشگاه نیست.")
            team.transfer(conversation, person, by=request.user, note=note)
        conversation.refresh_from_db()
        return Response(ser.conversation_row(conversation, me=request.user))


class StateView(APIView):
    """`action`: close | reopen | take_from_ai | give_to_ai."""

    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk):
        """تغییرِ وضعیتِ گفتگو (باز/بسته/منتظر/…) با قواعدِ مجاز."""
        # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/state/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…) | fail(…).
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: store_of, conversation_of, fail.
        store = store_of(request, store_id, write=True)
        conversation = conversation_of(store, pk)
        action = request.data.get("action")
        if action == "close":
            replies.close(conversation, request.user)
        elif action == "reopen":
            conversation.state = Conversation.State.HUMAN
            conversation.save(update_fields=["state", "updated_at"])
            meta = sla.meta_for(conversation)
            meta.resolved_at = None
            meta.save(update_fields=["resolved_at"])
        elif action == "take_from_ai":
            conversation.state = Conversation.State.HUMAN
            conversation.assigned_to = conversation.assigned_to or request.user
            conversation.save(update_fields=["state", "assigned_to", "updated_at"])
        elif action == "give_to_ai":
            conversation.state = Conversation.State.AI
            conversation.save(update_fields=["state", "updated_at"])
            meta = sla.meta_for(conversation)
            meta.waiting_since = None
            meta.sla_due_at = None
            meta.save(update_fields=["waiting_since", "sla_due_at"])
        else:
            return fail("bad_action", "کار نامعتبر است.")
        conversation.refresh_from_db()
        return Response(ser.conversation_row(conversation, me=request.user))


class TagsView(APIView):
    """نمای «TagsView» — POST: برچسب‌های یک گفتگو را تنظیم می‌کند."""
    # متدها: post.
    # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/tags/.
    # permission_classes = [IsAuthenticated].
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk):
        """POST: برچسب‌های یک گفتگو را تنظیم می‌کند."""
        # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/tags/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…) | fail(…).
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: store_of, conversation_of, fail.
        store = store_of(request, store_id, write=True)
        conversation = conversation_of(store, pk)
        tags = request.data.get("tags")
        if not isinstance(tags, list):
            return fail("bad_tags", "برچسب‌ها باید فهرست باشند.")
        cleaned: list[str] = []
        for tag in tags[:60]:
            text = str(tag).strip()[:40]
            if text and text not in cleaned:
                cleaned.append(text)
        cleaned = cleaned[:12]
        conversation.tags = cleaned
        conversation.save(update_fields=["tags", "updated_at"])
        return Response(ser.conversation_row(conversation, me=request.user))


class FollowUpCreateView(APIView):
    """«فردا یادآوری کن» from inside a conversation."""

    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk):
        """ساختِ یک پیگیریِ زمان‌بندی‌شده برای گفتگو."""
        # مسیر: POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/followup/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…) | fail(…).
        # فراخوانی می‌کند: store_of, conversation_of, fail.
        store = store_of(request, store_id, write=True)
        conversation = conversation_of(store, pk)
        text = str(request.data.get("text", "")).strip()
        due = parse_datetime(str(request.data.get("due_at", ""))) if request.data.get("due_at") else None
        if due is None and request.data.get("in_hours") not in (None, ""):
            try:
                due = timezone.now() + timedelta(hours=float(request.data["in_hours"]))
            except (TypeError, ValueError):
                due = None
        if due is None:
            return fail("bad_due", "زمان پیگیری را مشخص کنید.")
        if timezone.is_naive(due):
            due = timezone.make_aware(due)
        target = "AGENT" if request.data.get("target") == "AGENT" else "CUSTOMER"
        if target == "CUSTOMER" and not text:
            return fail("empty", "متن پیام پیگیری خالی است.")
        row = followups.create(
            store, conversation=conversation, text=text or "پیگیری این گفتگو", due_at=due,
            by=request.user, target=target,
        )
        return Response(ser.followup_json(row), status=status.HTTP_201_CREATED)


class CannedListView(APIView):
    """نمای «CannedListView» — GET: فهرستِ پاسخ‌های آماده (canned) ؛ POST: پاسخِ آمادهٔ تازه می‌سازد."""
    # متدها: get, post.
    # مسیر: GET / POST /api/v1/stores/<int:store_id>/inbox/canned/.
    # permission_classes = [IsAuthenticated].
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """GET: فهرستِ پاسخ‌های آماده (canned)."""
        # مسیر: GET /api/v1/stores/<int:store_id>/inbox/canned/.
        # ورودی: request, store_id؛ خروجی: Response(…).
        # مدل‌ها ⇐ خواندن: CannedReply.
        # فراخوانی می‌کند: store_of.
        store = store_of(request, store_id)
        rows = CannedReply.objects.filter(store=store)
        channel = (request.query_params.get("channel") or "").upper()
        data = [ser.canned_json(r) for r in rows if not channel or not r.channels or channel in r.channels]
        return Response({"replies": data})

    def post(self, request, store_id):
        """POST: پاسخِ آمادهٔ تازه می‌سازد."""
        # مسیر: POST /api/v1/stores/<int:store_id>/inbox/canned/.
        # ورودی: request, store_id؛ خروجی: Response(…) | fail(…).
        # مدل‌ها ⇐ نوشتن: CannedReply.
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: store_of, fail.
        store = store_of(request, store_id, write=True)
        title = str(request.data.get("title", "")).strip()[:80]
        text = str(request.data.get("text", "")).strip()
        if not title or not text:
            return fail("empty", "عنوان و متن پاسخ آماده لازم است.")
        shortcut = str(request.data.get("shortcut", "")).strip().lstrip("/")[:30]
        row = CannedReply.objects.create(
            store=store, title=title, text=text, shortcut=shortcut,
            channels=[c.upper() for c in (request.data.get("channels") or []) if c], created_by=request.user,
        )
        return Response(ser.canned_json(row), status=status.HTTP_201_CREATED)


class CannedDetailView(APIView):
    """نمای «CannedDetailView» — PATCH: یک پاسخِ آماده را ویرایش می‌کند ؛ DELETE: یک پاسخِ آماده را حذف می‌کند."""
    # متدها: patch, delete.
    # مسیر: DELETE / PATCH /api/v1/stores/<int:store_id>/inbox/canned/<int:pk>/.
    # permission_classes = [IsAuthenticated].
    permission_classes = [IsAuthenticated]

    def patch(self, request, store_id, pk):
        """PATCH: یک پاسخِ آماده را ویرایش می‌کند."""
        # مسیر: PATCH /api/v1/stores/<int:store_id>/inbox/canned/<int:pk>/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…).
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: store_of.
        store = store_of(request, store_id, write=True)
        row = get_object_or_404(CannedReply, pk=pk, store=store)
        for field, limit in (("title", 80), ("text", 4000), ("shortcut", 30)):
            if field in request.data:
                setattr(row, field, str(request.data[field]).strip().lstrip("/")[:limit] if field == "shortcut"
                        else str(request.data[field]).strip()[:limit])
        if "channels" in request.data:
            row.channels = [c.upper() for c in (request.data.get("channels") or []) if c]
        row.save()
        return Response(ser.canned_json(row))

    def delete(self, request, store_id, pk):
        """DELETE: یک پاسخِ آماده را حذف می‌کند."""
        # مسیر: DELETE /api/v1/stores/<int:store_id>/inbox/canned/<int:pk>/.
        # ورودی: request, store_id, pk؛ خروجی: Response(…).
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: store_of.
        store = store_of(request, store_id, write=True)
        get_object_or_404(CannedReply, pk=pk, store=store).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MentionsView(APIView):
    """Notes where a colleague @-mentioned me, newest first."""

    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """GET: یادداشت‌هایی که در آن‌ها همکاری مرا @منشن کرده (تازه‌ترین اول)."""
        # مسیر: GET /api/v1/stores/<int:store_id>/inbox/mentions/.
        # ورودی: request, store_id؛ خروجی: Response(…).
        # مدل‌ها ⇐ خواندن: InternalNote.
        # فراخوانی می‌کند: store_of.
        store = store_of(request, store_id)
        mine = []
        notes = (
            InternalNote.objects.filter(conversation__store=store).select_related("author", "conversation__customer")
            .order_by("-created_at")[:300]
        )
        for note in notes:
            if request.user.username in (note.mentions or []):
                mine.append({**ser.note_json(note), "conversation_id": note.conversation_id,
                             "customer": note.conversation.customer.name})
            if len(mine) >= 30:
                break
        return Response({"mentions": mine})
