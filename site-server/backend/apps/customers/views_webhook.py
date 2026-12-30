"""نقطهٔ ورودیِ وب‌هوک که پلتفرم‌های پیام‌رسان به آن POST می‌کنند.

The endpoint a platform posts to. See `webhooks.py` for why it exists.

It does as little as possible and then returns. Telegram gives a webhook a few
seconds before it calls the delivery failed and retries; Meta is stricter and
will disable a webhook that keeps timing out. An LLM turn does not fit in that
budget on a bad day, so the message is stored, `200` goes back, and the agent
runs after.

**Always 200, except for a caller that failed verification.** A platform that
gets anything else retries, backs off, and eventually stops delivering — so a
payload we do not understand, a duplicate, or a message on a conversation a
human has taken over are all "thank you, received". The refusals are 403, and
they say nothing about which check failed.
"""
from __future__ import annotations

import json
import logging

from django.conf import settings
from django.db import close_old_connections, connection
from django.http import HttpResponse, JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from apps.billing import services as billing
from services.ai.gateway import PolicyBlocked
from services.ai.ollama import OllamaError

from . import ai_retry, links, webhooks
from .models import Conversation, Message, Notification, notify
from .turn import answer

logger = logging.getLogger(__name__)


def _respond_later(conversation_id: int, text: str, message_id: int | None = None) -> None:
    """Run the agent for a message already stored.

    Celery when there is a broker, inline when there is not. Development runs
    with `CELERY_TASK_ALWAYS_EAGER`, and a webhook that only works with a
    worker running is one nobody can try out.
    """
    from .tasks import answer_inbound

    answer_inbound.delay(conversation_id, text, message_id)


@method_decorator(csrf_exempt, name="dispatch")
class InboundWebhook(View):
    """`/api/v1/webhooks/<channel>/<secret>/` — one message in.

    A plain Django view, not DRF: the body has to be read as raw bytes to check
    Meta's signature over exactly what was sent, and DRF has already parsed and
    thrown those bytes away by the time a handler runs.
    """

    def get(self, request, channel, secret):
        """Meta's subscription handshake.

        Meta verifies a webhook by asking for it with a challenge before it
        will send anything. Telegram has no handshake, so this is a 404 there
        rather than a pretend success.
        """
        if channel not in ("instagram", "whatsapp"):
            return HttpResponse(status=404)
        try:
            webhooks.store_for(secret)
        except webhooks.WebhookRefused:
            return HttpResponse(status=403)

        expected = settings.UPMARKET_AI.get("META_VERIFY_TOKEN", "")
        given = request.GET.get("hub.verify_token", "")
        if not expected or given != expected:
            return HttpResponse(status=403)
        return HttpResponse(request.GET.get("hub.challenge", ""), content_type="text/plain")

    def post(self, request, channel, secret):
        """وب‌هوکِ ورودیِ کانال‌های پیام‌رسان (بدونِ ورودِ کاربر؛ اعتبار با راز در آدرس): پیام را می‌گیرد و
        پردازشِ پاسخ را به تأخیر می‌اندازد.

        مسیر: POST /api/v1/webhooks/<str:channel>/<str:secret>/.
        ورودی: request, channel, secret؛ خروجی: JsonResponse(…) | HttpResponse(…).
        فراخوانی می‌کند: _respond_later.
        """
        if channel not in webhooks.CHANNELS:
            return HttpResponse(status=404)

        body = request.body
        try:
            store = webhooks.store_for(secret)
            webhooks.verify(channel, store, body, request.headers)
        except webhooks.WebhookRefused as exc:
            logger.warning("Webhook refused on %s: %s", channel, exc)
            return HttpResponse(status=403)

        try:
            payload = json.loads(body or b"{}")
        except ValueError:
            # Not a retry-worthy failure: the same bytes will not parse next
            # time either.
            return JsonResponse({"ok": True, "ignored": "unparseable"})

        channel_key = webhooks.CHANNELS[channel]
        accepted = 0
        for inbound in webhooks.parse(channel, payload):
            message = webhooks.deliver(store, channel_key, inbound)
            if message is None:
                continue  # already delivered
            accepted += 1
            conversation = message.conversation
            # A thread a person took over must not get an AI reply on top of
            # theirs — the customer would get two answers from "one" shop.
            # A photo still goes through: downloading it and filing it as a
            # receipt is bookkeeping, not an answer, and it must happen even
            # while a human is handling the conversation.
            if conversation.state == Conversation.State.AI or inbound.image:
                _respond_later(conversation.id, inbound.text, message.id)

        return JsonResponse({"ok": True, "accepted": accepted})


def run_agent_for(
    conversation_id: int, text: str, message_id: int | None = None, retry: bool = False,
) -> str:
    """The body of the task, importable without Celery.

    Failure here is the shop's problem to see, not the platform's to retry: the
    message is already stored, so the owner can answer it by hand from the
    inbox. Telling the platform it failed would only produce a duplicate.

    A failure is *recorded on the conversation* (`ai_retry.mark_failed`): the
    inbox counts the customer as waiting, and `ai_retry.run_cycle` asks the AI
    again when it is back. `retry=True` is that second kind of call — it
    updates the attempt count but does not notify the owner a second time.

    Returns "answered", "failed", "skipped" (nothing to do: a person has the
    thread, or the message was only a payment slip) or "missing".
    """
    # A worker thread may hold a connection that outlived its age, so it is
    # refreshed here. Never while the caller is inside a transaction: an eager
    # task run from a request, or a test, owns that connection, and closing it
    # under them is "Cannot operate on a closed database" for everything after.
    if not connection.in_atomic_block:
        close_old_connections()
    try:
        conversation = Conversation.objects.select_related("store").get(pk=conversation_id)
    except Conversation.DoesNotExist:
        return "missing"

    # A payment slip, before anything else. It is filed even on a thread a
    # human has taken over, and it never waits behind a model call.
    if message_id is not None:
        receipt = _file_receipt(conversation, message_id)
        if receipt is not None and not text.strip():
            # A photo with no words needs no answer from the agent — the
            # acknowledgement has already gone out. Remember that, so the
            # beat does not mistake the thread for an unanswered one.
            ai_retry.mark_receipt_filed(message_id)
            return "skipped"

    if conversation.state != Conversation.State.AI:
        return "skipped"

    if not billing.feature_allowed(conversation.store, "sales_agent"):
        _tell_agent_is_off(conversation)
        return "skipped"

    try:
        turn = answer(conversation, text)
    except PolicyBlocked as exc:
        _record_failure(conversation, exc, retry, policy=True)
        return "failed"
    except OllamaError as exc:
        _record_failure(conversation, exc, retry)
        return "failed"
    except Exception as exc:  # noqa: BLE001 - a lost answer must still be visible
        logger.exception("Sales agent crashed on conversation %s", conversation.pk)
        _record_failure(conversation, exc, retry)
        return "failed"

    reply = turn.reply
    try:
        # The unified inbox may swap a low-confidence answer for a handoff line
        # (it never sends a guess); it can never stop an answer from going out.
        from apps.inbox import bot as inbox_bot

        override = inbox_bot.after_turn(conversation, turn)
        if override:
            reply = override
    except Exception:  # noqa: BLE001
        logger.exception("inbox after_turn failed for conversation %s", conversation.pk)
    _send(conversation, reply)
    return "answered"


def _tell_agent_is_off(conversation: Conversation) -> None:
    """پیامِ مشتری می‌ماند تا آدم جواب دهد؛ صاحبِ فروشگاه (تا اعلانِ قبلی خوانده نشده، یک بار) خبر می‌شود."""
    store = conversation.store
    title = "کارمندِ فروشِ هوشمند خاموش است — مشتری منتظرِ جوابِ شماست"
    if Notification.objects.filter(store=store, title=title, is_read=False).exists():
        return
    notify(
        store, Notification.Type.BILLING, title,
        body=billing.feature_message(store, "sales_agent"), link=f"/stores/{store.id}/plan",
    )


def _record_failure(conversation: Conversation, exc: Exception, retry: bool, policy: bool = False) -> None:
    """Remember it on the thread; tell the owner and the customer (once)."""
    ai_retry.mark_failed(conversation, exc, retry=retry)
    if retry:
        return  # the owner already knows; this was only another attempt
    store = conversation.store
    if policy:
        notify(
            store,
            Notification.Type.AI_ERROR,
            "سیاست داده‌ی فروشگاه جلوی پاسخ AI را گرفت",
            body=f"گفتگو #{conversation.id}: {exc}",
            link=links.data_policy_link(store.id),
            context={"conversation_id": conversation.id, "policy": True},
        )
    else:
        notify(
            store,
            Notification.Type.AI_ERROR,
            "AI به پیام مشتری جواب نداد — مشتری منتظر است",
            body=f"گفتگو #{conversation.id}: {ai_retry.failure_reason(exc)}",
            link=links.conversation_link(conversation),
            context={"conversation_id": conversation.id},
        )
    ai_retry.send_ack(conversation)


def _file_receipt(conversation: Conversation, message_id: int):
    """Turn an image on this message into a payment receipt, if it is one.

    Never raises: a shop whose Telegram is briefly unreachable must still get
    the customer's question answered, and the owner is told separately when a
    download fails.
    """
    from . import receipts

    message = Message.objects.filter(pk=message_id, conversation=conversation).first()
    if message is None or not (message.grounding or {}).get("image"):
        return None
    try:
        receipt = receipts.absorb(message)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not file the receipt image: %s", exc)
        return None
    if receipt is not None:
        try:
            receipts.acknowledge(conversation, receipt.order)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Receipt stored but the customer was not told: %s", exc)
    return receipt


def _send(conversation: Conversation, reply: str) -> None:
    """Deliver the reply on the channel it came in on.

    A send that fails is recorded on the message rather than raised: the reply
    is already in the inbox, and the owner pressing "send" by hand is a better
    outcome than a traceback nobody reads.
    """
    from services.publishing import channels

    try:
        outcome = channels.send(
            conversation.channel, conversation.store,
            to=conversation.external_id, text=reply,
        )
    except Exception as exc:  # noqa: BLE001 - never lose a stored reply
        logger.warning("Could not deliver reply on %s: %s", conversation.channel, exc)
        # The same two keys `channels.send` returns. They used to be `ok` and
        # `error` here, which no sender has ever returned: every successful
        # reply raised "پاسخ ساخته شد ولی فرستاده نشد", and a real failure
        # showed an empty reason because the text lives in `reason`.
        outcome = {"sent": False, "reason": str(exc)}

    if not outcome.get("sent"):
        notify(
            conversation.store,
            Notification.Type.AI_ERROR,
            "پاسخ ساخته شد ولی فرستاده نشد",
            body=f"گفتگو #{conversation.id} — {outcome.get('reason', '')}"[:300],
            link=links.conversation_link(conversation),
            context={"conversation_id": conversation.id},
        )
