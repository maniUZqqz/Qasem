"""API هویتِ کانال (زیرِ `/api/v1/stores/<id>/channel-identity/…`): خواندن/ذخیرهٔ نسخه‌دار، تاریخچه و بازگشت، ویزارد،
سنجشِ یک متن، اصلاحِ یک‌کلیکی، امتیازِ هم‌خوانیِ N پستِ اخیر و پنلِ الگوریتم.

Views are thin: validation and rules live in `service`, `guard`, `fixes`, `wizard`, `algorithm`.
Reading needs the CONTENT permission; saving / rolling back (a deliberate change of the channel's identity) needs SETTINGS, like the
brand profile; fixing a plan item needs CAMPAIGNS, like the plan itself. Nothing here publishes or sends anything.
"""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView as _BaseAPIView

from apps.stores import access

from . import algorithm, fixes, guard, schema, service, wizard


class APIView(_BaseAPIView):
    """پایهٔ همهٔ نماهای «هویتِ کانال»: بدنهٔ POST/PUT/PATCH باید شیءِ JSON باشد؛ آرایه یا رشته ⇒ ۴۰۰ با پیامِ فارسی (۱۲/۲۰، voicech2؛
    پیش‌تر `request.data.get` روی آرایه خطای ۵۰۰ می‌داد). ورودی/خروجی همان `APIView`ِ DRF است."""

    def initial(self, request, *args, **kwargs):
        """پیش از هر متد: بدنهٔ غیرِشیء را با ۴۰۰ رد می‌کند."""
        super().initial(request, *args, **kwargs)
        if request.method in ("POST", "PUT", "PATCH") and not isinstance(request.data, dict):
            raise ValidationError({"detail": "بدنهٔ درخواست باید یک شیءِ JSON باشد (مثلاً {\"data\": {...}}).", "code": "bad_body"})


def _err(message: str, http: int = status.HTTP_400_BAD_REQUEST, code: str = "bad_request", **extra) -> Response:
    """پاسخِ خطای هم‌شکل {detail، code، …}."""
    return Response({"detail": message, "code": code, **extra}, status=http)


def _channel(request) -> str:
    """کانالِ درخواست (`?channel=` یا بدنه)؛ پیش‌فرض instagram."""
    value = request.query_params.get("channel") or (request.data.get("channel") if hasattr(request.data, "get") else None) or "instagram"
    return value if value in schema.CHANNELS else "instagram"


def _payload(store, channel: str) -> dict:
    """پاسخِ استاندارد: هویتِ فعال، گزینه‌های فرم، کامل‌بودن و تعدادِ نسخه‌ها."""
    row = service.get(store, channel)
    data, errors, notes = schema.clean(row.data if row and row.current_version else {})
    from services.audio import tone as tone_mod

    return {"exists": bool(row and row.current_version), "channel": channel, "version": row.current_version if row else 0,
            "confirmed_at": row.confirmed_at if row else None, "data": data, "errors": errors, "notes": notes,
            "completeness": schema.completeness(data), "options": {**schema.options(), "tones": tone_mod.catalogue(), "intensities": tone_mod.options()["intensities"]},
            "store": {"id": store.pk, "name": store.name}}


class IdentityView(APIView):
    """`GET` هویتِ فعال؛ `PUT` ثبتِ نسخهٔ تازه (بدنه: {data، note?، source?})."""

    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """هویتِ فعال + گزینه‌ها."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        return Response(_payload(store, _channel(request)))

    def put(self, request, store_id):
        """ثبتِ نسخهٔ تازه؛ بدونِ تغییر ⇒ `version_created=false`؛ نامعتبر ⇒ ۴۰۰ با فهرستِ خطاها.

        `data` نبود یا شیءِ JSON نبود (آرایه، رشته، عدد، null) ⇒ ۴۰۰ (`bad_data`) و چیزی ذخیره نمی‌شود؛ پیش‌تر `schema.clean` آن را
        «هویتِ خالی» می‌خواند و یک نسخهٔ خالی جای هویتِ فعال می‌نشست (۱۲/۲۲، voicech3).
        """
        store = access.get_store(request.user, store_id, access.SETTINGS)
        channel = _channel(request)
        data = request.data.get("data")
        if not isinstance(data, dict):
            return _err("«data» باید یک شیءِ JSON با بخش‌های هویت باشد؛ چیزی ذخیره نشد.", code="bad_data")
        try:
            _row, ver, notes = service.save_version(store, data, user=request.user, note=str(request.data.get("note") or ""),
                                                    source=str(request.data.get("source") or "manual"), channel=channel)
        except service.IdentityError as exc:
            return _err(str(exc), code=exc.code, errors=exc.errors)
        out = _payload(store, channel)
        out.update({"version_created": ver is not None, "notes": notes})
        return Response(out)


class HistoryView(APIView):
    """`GET` تاریخچهٔ نسخه‌ها (تازه‌ترین اول) با فهرستِ تغییرها."""

    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """فهرستِ نسخه‌ها."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        return Response({"versions": service.history(store, _channel(request))})


class VersionView(APIView):
    """`GET` دادهٔ یک نسخه (برای نمایش/مقایسه)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, store_id, version):
        """دادهٔ نسخه + تفاوت با فعلی."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        try:
            data = service.version_data(store, int(version), _channel(request))
        except service.IdentityError as exc:
            return _err(str(exc), status.HTTP_404_NOT_FOUND, exc.code)
        current = service.active_data(store, _channel(request))
        return Response({"version": int(version), "data": data, "diff_to_current": service.diff(data, current) if current else []})


class RollbackView(APIView):
    """`POST` {version} ⇒ بازگشت به یک نسخه (به‌صورتِ نسخهٔ تازه)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, store_id):
        """بازگشت؛ نسخهٔ ناموجود ⇒ ۴۰۴."""
        store = access.get_store(request.user, store_id, access.SETTINGS)
        try:
            _row, ver = service.rollback(store, int(request.data.get("version") or 0), user=request.user, channel=_channel(request))
        except (service.IdentityError, ValueError) as exc:
            return _err(str(exc), status.HTTP_404_NOT_FOUND, getattr(exc, "code", "bad_request"))
        out = _payload(store, _channel(request))
        out["version_created"] = ver is not None
        return Response(out)


class WizardView(APIView):
    """`GET` پیش‌نویسِ پیشنهادیِ هویت از داده‌های فروشگاه (فقط می‌خواند؛ کاربر تأیید می‌کند)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پیشنهاد با شاهد و اطمینان."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        out = wizard.propose(store)
        out["options"] = schema.options()
        out["current_version"] = (service.get(store, _channel(request)) or type("x", (), {"current_version": 0})()).current_version
        return Response(out)


def _subject(request, store) -> guard.Subject:
    """`Subject` از بدنهٔ درخواست (text، kind، tone، pillar، hashtags، colors)."""
    d = request.data
    tags = d.get("hashtags")
    return guard.Subject(kind=str(d.get("kind") or "post")[:30], text=str(d.get("text") or "")[:8000], hashtags=[str(t).lstrip("#") for t in tags] if isinstance(tags, list) else None,
                         tone=str(d.get("tone") or "")[:30], pillar=str(d.get("pillar") or "")[:120],
                         colors=[str(c) for c in (d.get("colors") or []) if isinstance(c, str)][:12], extra_vocab=guard.store_vocab(store))


class CheckView(APIView):
    """`POST` {text، kind، tone؟، pillar؟، hashtags؟، colors؟} ⇒ گزارشِ هم‌خوانیِ این متن با هویتِ فعال."""

    permission_classes = [IsAuthenticated]

    def post(self, request, store_id):
        """سنجش؛ بدونِ هویتِ ثبت‌شده ⇒ ۴۰۹ با راهنما."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        ctx = service.context_for(store, _channel(request))
        if ctx is None:
            return _err("هویتِ کانال هنوز ثبت نشده؛ اول هویت را بسازید و ذخیره کنید.", status.HTTP_409_CONFLICT, "no_identity")
        return Response(guard.check(ctx, _subject(request, store)))


class FixTextView(APIView):
    """`POST` {text، action، params؟} ⇒ متنِ اصلاح‌شده (برای ابزارِ «متن را بسنج»؛ چیزی ذخیره نمی‌شود)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, store_id):
        """اصلاحِ متن."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        ctx = service.context_for(store, _channel(request))
        try:
            text, note = fixes.fix_text(str(request.data.get("text") or "")[:8000], str(request.data.get("action") or ""), request.data.get("params") or {}, ctx)
        except fixes.FixError as exc:
            return _err(str(exc), code="bad_fix")
        report = guard.check(ctx, guard.Subject(kind=str(request.data.get("kind") or "post"), text=text, extra_vocab=guard.store_vocab(store))) if ctx else None
        return Response({"text": text, "note": note, "report": report})


class ItemFixView(APIView):
    """`POST` {action، params؟} ⇒ اصلاحِ یک‌کلیکیِ یک کارِ برنامه و ذخیرهٔ آن؛ بعد وضعیتِ کار دوباره همگام می‌شود."""

    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, item_id):
        """اعمالِ اصلاح."""
        from apps.mktplan import runner
        from apps.mktplan.models import PlanItem

        store = access.get_store(request.user, store_id, access.CAMPAIGNS)
        item = get_object_or_404(PlanItem.objects.select_related("plan"), pk=item_id, plan__store=store)
        ctx = service.context_for(store)
        if ctx is None:
            return _err("هویتِ کانال ثبت نشده.", status.HTTP_409_CONFLICT, "no_identity")
        try:
            out = fixes.apply_to_item(item, str(request.data.get("action") or ""), request.data.get("params") or {}, ctx)
        except fixes.FixError as exc:
            return _err(str(exc), code="bad_fix")
        runner.sync_item(item)
        return Response({**out, "item": runner.item_public(item)})


class ItemIgnoreView(APIView):
    """`POST` {reason?} ⇒ «این انحراف عمدی است»: کار با هشدار می‌ماند ولی دیگر جلوی «آماده» را نمی‌گیرد."""

    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, item_id):
        """ثبتِ تصمیمِ مالک."""
        from apps.mktplan import runner
        from apps.mktplan.models import PlanItem

        store = access.get_store(request.user, store_id, access.CAMPAIGNS)
        item = get_object_or_404(PlanItem.objects.select_related("plan"), pk=item_id, plan__store=store)
        meta = dict(item.meta or {})
        meta["identity_ignored"] = {"reason": str(request.data.get("reason") or "")[:200], "by": getattr(request.user, "username", "")}
        item.meta = meta
        item.save(update_fields=["meta", "updated_at"])
        runner.sync_item(item)
        return Response({"item": runner.item_public(item)})


class ConsistencyView(APIView):
    """`GET ?n=20` ⇒ امتیازِ هم‌خوانیِ کانال روی N محتوای اخیر (محورها، روند، توازنِ ستون‌ها، رایج‌ترین هشدارها)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """امتیازِ اخیر."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        ctx = service.context_for(store, _channel(request))
        if ctx is None:
            return _err("هویتِ کانال هنوز ثبت نشده.", status.HTTP_409_CONFLICT, "no_identity")
        try:
            n = max(3, min(60, int(request.query_params.get("n") or 20)))
        except ValueError:
            n = 20
        return Response(guard.score_recent(store, ctx, n))


class AlgorithmView(APIView):
    """`GET` ⇒ پنلِ الگوریتم: اصولِ منبع‌دار + بررسیِ برنامهٔ بازاریابی با آن‌ها + هشدارِ صادقانه."""

    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """اصول و نتیجهٔ بررسی."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        ctx = service.context_for(store, _channel(request))
        results = algorithm.evaluate(store, ctx)
        return Response({"disclaimer": algorithm.DISCLAIMER, "principles": results, "summary": algorithm.summary(results), "has_identity": ctx is not None,
                         "confidence_labels": algorithm.CONFIDENCE_FA})
