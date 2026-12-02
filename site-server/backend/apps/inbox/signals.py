"""کارهایی که باید انجام شود، از هر دری که پیام آمده باشد.

Bookkeeping that must happen no matter which door a message came through.

Why signals and not calls from the views: Telegram and Instagram messages enter
through `apps.customers.views_webhook`, the panel's test chat through
`ChatView`, the sales agent's own tools through `agent.py` - and none of them
know the inbox exists. A `post_save` on `Message` / `Conversation` is the one
place all of them pass, so the unread counter, the SLA clock, reopening a closed
thread, auto-assignment and the outgoing webhooks work for every channel
without a line changed in `apps.customers`.

The handlers do only database work. Anything that talks to the network (a
webhook delivery, an off-hours notice) is queued after the transaction commits.
"""
from __future__ import annotations

import logging
import threading
from contextlib import contextmanager

from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from apps.customers.models import Conversation, Message

logger = logging.getLogger(__name__)

OPEN = (Conversation.State.HUMAN, Conversation.State.ESCALATED)

_local = threading.local()


@contextmanager
def suppressed():
    """No inbox bookkeeping inside this block (demo seeding, imports, repairs).

    A conversation exists a moment before its meta row can say "this is a test",
    so seeding test data under this guard is how it stays silent: no webhook, no
    SLA clock, no assignment.
    """
    previous = getattr(_local, "off", False)
    _local.off = True
    try:
        yield
    finally:
        _local.off = previous


def _off() -> bool:
    """آیا سیگنال‌های صندوق در این رشته موقتاً خاموش شده‌اند؟

    خروجی: bool.
    فراخوانی‌شده از: همین فایل: on_conversation_saved, on_message_saved.
    """
    return getattr(_local, "off", False)


@contextmanager
def via_ingest():
    """`ingest.receive` is storing this message and will handle «relationship»
    messages (survey answers, opt-out words) itself right after."""
    previous = getattr(_local, "ingest", False)
    _local.ingest = True
    try:
        yield
    finally:
        _local.ingest = previous


def _via_ingest() -> bool:
    """دریافت و ذخیرهٔ «via»

    خروجی: bool.
    فراخوانی‌شده از: همین فایل: _customer_message.
    """
    return getattr(_local, "ingest", False)


def _is_test(conversation: Conversation) -> bool:
    """بررسیِ اینکه «test» (خروجی True/False)

    ورودی: conversation؛ خروجی: bool.
    فراخوانی‌شده از: همین فایل: _conversation_saved, _customer_message, _ai_message.
    """
    from . import sla

    return bool(conversation.pk) and sla.is_test(conversation)


@receiver(pre_save, sender=Conversation)
def remember_old_state(sender, instance, **kwargs):
    """گیرندهٔ signalِ Django: «remember old state»

    ورودی: sender, instance, **kwargs.
    مدل‌ها ⇐ خواندن: Conversation.
    """
    instance._inbox_old_state = None
    if instance.pk:
        instance._inbox_old_state = (
            Conversation.objects.filter(pk=instance.pk).values_list("state", flat=True).first()
        )


@receiver(post_save, sender=Conversation)
def on_conversation_saved(sender, instance, created, **kwargs):
    """گیرندهٔ signalِ Django: «on conversation saved»

    ورودی: sender, instance, created, **kwargs.
    فراخوانی می‌کند: _off, _conversation_saved.
    """
    if kwargs.get("raw") or _off():
        return
    try:
        _conversation_saved(instance, created)
    except Exception:  # noqa: BLE001 - bookkeeping must never break a save
        logger.exception("inbox: conversation hook failed for %s", instance.pk)


def _conversation_saved(conversation: Conversation, created: bool) -> None:
    """پس از ذخیرهٔ گفتگو رویداد/SLA/… را به‌روز می‌کند (آزمون‌ها نادیده گرفته می‌شوند).

    ورودی: conversation, created؛ خروجی: None.
    فراخوانی می‌کند: _is_test.
    فراخوانی‌شده از: همین فایل: on_conversation_saved.
    """
    from . import events, sla, team

    old = getattr(conversation, "_inbox_old_state", None)
    new = conversation.state
    if created:
        if not _is_test(conversation):
            events.emit(conversation.store, "conversation.created", {
                "conversation_id": conversation.id, "channel": conversation.channel,
                "customer": conversation.customer.name,
            })
        return
    if old is None or old == new or new not in OPEN:
        return
    # The thread just came into a person's hands (a handoff, or a colleague
    # taking it over): the customer is waiting for a human from now on.
    if _is_test(conversation):
        return
    last = conversation.messages.order_by("-created_at", "-id").first()
    # A handoff to ESCALATED always means "a person is needed now" (the bot's
    # last line may be a withheld draft, which the customer never saw). A plain
    # take-over by a colleague only starts the clock if the customer is the one
    # who spoke last.
    if new == Conversation.State.ESCALATED or last is None or last.role == Message.Role.CUSTOMER:
        sla.start(conversation)
    cfg = team.settings_for(conversation.store)
    assigned = team.assign(conversation) if not conversation.assigned_to_id else conversation.assigned_to
    if new == Conversation.State.ESCALATED:
        events.emit(conversation.store, "conversation.handoff", {
            "conversation_id": conversation.id, "channel": conversation.channel,
            "assigned_to": assigned.username if assigned else "",
            "reason": getattr(getattr(conversation, "inbox_meta", None), "handoff_reason", ""),
        })
    if assigned is not None:
        events.emit(conversation.store, "conversation.assigned", {
            "conversation_id": conversation.id, "assigned_to": assigned.username,
            "mode": cfg.assignment_mode,
        })


@receiver(post_save, sender=Message)
def on_message_saved(sender, instance, created, **kwargs):
    """گیرندهٔ signalِ Django: «on message saved»

    ورودی: sender, instance, created, **kwargs.
    فراخوانی می‌کند: _off, _customer_message, _ai_message.
    """
    if not created or kwargs.get("raw") or _off():
        return
    try:
        if instance.role == Message.Role.CUSTOMER:
            _customer_message(instance)
        elif instance.role == Message.Role.AI:
            _ai_message(instance)
    except Exception:  # noqa: BLE001
        logger.exception("inbox: message hook failed for %s", instance.pk)


def _customer_message(message: Message) -> None:
    """پس از پیامِ مشتری، دادهٔ رابطه و رویدادها را به‌روز می‌کند؛ خطا لاگ می‌شود و جلوی ذخیرهٔ پیام را
    نمی‌گیرد.

    ورودی: message؛ خروجی: None.
    اثر جانبی: نوشتن در دیتابیس.
    فراخوانی می‌کند: _is_test, _via_ingest.
    فراخوانی‌شده از: همین فایل: on_message_saved.
    """
    from . import bot, events, ingest, sla, team

    conversation = message.conversation
    store = conversation.store
    test = _is_test(conversation)

    # A satisfaction-survey answer («۵») or an opt-out word («لغو») is about the
    # relationship, not a new problem: it must not reopen a closed thread, light up
    # the unread counter, restart the SLA clock, fire «message.received» or reach the
    # bot. `ingest.receive` handles it right after storing the message; a message
    # that came through a door that does not know the inbox (the legacy Telegram /
    # Instagram webhook) is handled here, once the transaction is committed.
    special = ingest.relationship_kind(conversation, message)
    if special:
        message._inbox_special = special
        if not _via_ingest():
            def run(conv=conversation, msg=message):
                """اجرای (متدِ «run»)

                ورودی: conv=conversation, msg=message.
                """
                try:
                    ingest.handle_relationship(conv, msg)
                except Exception:  # noqa: BLE001 - never lose the message to a courtesy reply
                    logger.exception("inbox: relationship message %s failed", msg.pk)

            transaction.on_commit(run)
        return

    meta = sla.meta_for(conversation)
    meta.unread_count += 1
    meta.save(update_fields=["unread_count"])

    if conversation.state == Conversation.State.RESOLVED:
        # A closed thread that gets a new message is a new problem on an old
        # thread - reopen it, otherwise the customer writes into silence (the
        # AI skips anything that is not in the AI state).
        cfg = team.settings_for(store)
        conversation.state = (
            Conversation.State.AI if cfg.bot_enabled else Conversation.State.ESCALATED
        )
        conversation.save(update_fields=["state", "updated_at"])
        meta.resolved_at = None
        meta.reopened_count += 1
        meta.save(update_fields=["resolved_at", "reopened_count"])
        if not test:
            events.emit(store, "conversation.reopened", {"conversation_id": conversation.id})

    if not test:
        events.emit(store, "message.received", {
            "conversation_id": conversation.id, "message_id": message.id,
            "channel": conversation.channel, "text": message.text,
            "customer": {"id": conversation.customer_id, "name": conversation.customer.name},
        })

    if conversation.state == Conversation.State.AI:
        bot.gate(conversation, message)
    elif conversation.state in OPEN and not test:
        # A person owes the answer; this message restarts or continues the wait.
        sla.start(conversation)
        team.assign(conversation)

    if not test and conversation.state == Conversation.State.AI:
        cfg = team.settings_for(store)
        if cfg.assign_when == "ALWAYS" and not conversation.assigned_to_id:
            team.assign(conversation)


def _ai_message(message: Message) -> None:
    """پیامِ هوش مصنوعی را به وب‌هوک‌ها اعلام می‌کند.

    ورودی: message؛ خروجی: None.
    فراخوانی می‌کند: _is_test.
    فراخوانی‌شده از: همین فایل: on_message_saved.
    """
    from . import events

    conversation = message.conversation
    if _is_test(conversation):
        return
    if getattr(message, "_inbox_skip", False):
        return  # written by replies.system_reply, which says what it is
    events.emit(conversation.store, "message.sent", {
        "conversation_id": conversation.id, "message_id": message.id,
        "by": "bot", "channel": conversation.channel, "text": message.text,
    })
