"""تبدیلِ «پرداخت» به «اشتراکِ فعال» — قواعدِ تغییرناپذیر یک‌جا: فعال‌سازی فقط پس از تأییدِ سمتِ سرور،
هر پرداخت حداکثر یک‌بار فعال می‌شود، همهٔ رویدادها در BillingEvent ثبت می‌شود.
توابعِ اصلی: `start_payment`، `verify_payment`، `activate`، `confirm_manual`، `refund`، `log_event`.
فراخوان: apps/billing/payment_views.py.

Turning a payment into an active subscription.

The rules that must not bend, in one place:

* **Nothing is activated on the browser's word.** The callback query string is
  a hint. Money is confirmed by a call we make to the gateway.
* **The amount is ours, not the client's.** A start request names a plan; the
  price is read from that plan server-side. A client cannot propose what it
  would like to pay.
* **Verification is idempotent.** Gateways retry, users refresh the callback,
  and ZarinPal answers "already verified" the second time. Verifying twice must
  extend a subscription once.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.common.fatext import fa_datetime
from apps.common.numbers import fa_digits, fa_money

from . import receipts
from .models import Plan, Subscription
from .payment_models import BillingEvent, Payment
from .payments import PaymentError, get_provider

logger = logging.getLogger(__name__)


def log_event(store, kind, summary, *, actor=None, payment=None, **context):
    """یک رویدادِ حسابرسی (`BillingEvent`) برای فروشگاه می‌سازد (نوع، خلاصه، عامل، پرداخت و زمینهٔ
    اضافه) و برمی‌گرداند.
    """
    return BillingEvent.objects.create(
        store=store, kind=kind, summary=summary,
        actor=actor, payment=payment, context=context,
    )


def grace_days() -> int:
    """How long a lapsed subscription keeps working after its period ends.

    Cutting a paying customer off the minute a renewal fails is how you lose
    someone whose card simply expired.
    """
    return int(getattr(settings, "UPMARKET_PAYMENT", {}).get("GRACE_DAYS", 3))


def period_days() -> int:
    """طولِ دورهٔ صورت‌حساب به روز (`PERIOD_DAYS` در تنظیمات، پیش‌فرض ۳۰)."""
    return int(getattr(settings, "UPMARKET_PAYMENT", {}).get("PERIOD_DAYS", 30))


# ---------------------------------------------------------------- start

@transaction.atomic
def start_payment(*, store, plan: Plan, provider_key: str, callback_url: str,
                  actor=None) -> tuple[Payment, str]:
    """Create a pending Payment and ask the gateway for a redirect URL."""
    if plan.price_toman <= 0:
        raise PaymentError("این پلن رایگان است و پرداخت لازم ندارد.")
    if Subscription.objects.filter(store=store, complimentary=True).exists():
        raise PaymentError("این فروشگاه دسترسیِ همیشگی دارد و نیازی به پرداخت نیست.")

    provider = get_provider(provider_key)
    if not provider.automatic:
        # دو بار زدنِ دکمه نباید دو فاکتورِ واریز بسازد
        open_one = Payment.objects.filter(
            store=store, plan=plan, provider=provider.key,
            status=Payment.Status.PENDING, amount_toman=plan.price_toman,
        ).first()
        if open_one is not None:
            return open_one, ""

    payment = Payment.objects.create(
        store=store,
        subscription=getattr(store, "subscription", None),
        plan=plan,
        # Price comes from the plan row, never from the request body.
        amount_toman=plan.price_toman,
        provider=provider.key,
        status=Payment.Status.PENDING,
    )

    try:
        result = provider.start(
            amount_toman=payment.amount_toman,
            description=f"{plan.name} — {store.name}",
            callback_url=callback_url,
            reference=payment.invoice_number,
        )
    except PaymentError as exc:
        payment.status = Payment.Status.FAILED
        payment.error = str(exc)[:300]
        payment.save(update_fields=["status", "error", "updated_at"])
        log_event(
            store, BillingEvent.Kind.PAYMENT_FAILED,
            f"شروع پرداخت ناموفق: {exc}", actor=actor, payment=payment,
        )
        raise

    payment.token = result.token
    payment.gateway_response = result.raw
    payment.save(update_fields=["token", "gateway_response", "updated_at"])

    log_event(
        store, BillingEvent.Kind.PAYMENT_STARTED,
        f"شروع پرداخت {fa_money(payment.amount_toman)} تومان برای پلن {plan.name}",
        actor=actor, payment=payment, provider=provider.key,
    )
    return payment, result.redirect_url


# --------------------------------------------------------------- verify

@transaction.atomic
def verify_payment(*, token: str, actor=None) -> Payment:
    """Confirm a payment with the gateway and activate on success."""
    payment = (
        Payment.objects.select_for_update()
        .select_related("store", "plan")
        .filter(token=token)
        .first()
    )
    if payment is None:
        raise PaymentError("پرداختی با این شناسه پیدا نشد.")

    # Already settled: return it unchanged. A refreshed callback or a retried
    # webhook must not extend the subscription a second time.
    if payment.status == Payment.Status.PAID:
        return payment
    if payment.status in (Payment.Status.REFUNDED, Payment.Status.FAILED):
        return payment

    provider = get_provider(payment.provider)
    # واریزِ دستی را فقط آدم تأیید یا رد می‌کند؛ کسی با بازدیدِ callback نباید بتواند آن را خراب کند
    if not provider.automatic:
        return payment
    result = provider.verify(token=token, amount_toman=payment.amount_toman)

    if not result.paid:
        payment.status = Payment.Status.FAILED
        payment.error = result.message[:300]
        payment.gateway_response = result.raw
        payment.save(update_fields=["status", "error", "gateway_response", "updated_at"])
        log_event(
            payment.store, BillingEvent.Kind.PAYMENT_FAILED,
            f"پرداخت تأیید نشد: {result.message or 'بدون توضیح'}",
            actor=actor, payment=payment,
        )
        return payment

    # The gateway says paid — but does it agree on how much? A mismatch means
    # either a tampered request or a gateway bug, and either way this is not
    # something to activate quietly.
    if result.amount and result.amount != payment.amount_toman:
        payment.status = Payment.Status.FAILED
        payment.error = (
            f"مبلغ نخواند: انتظار {payment.amount_toman} — گزارش {result.amount}"
        )
        payment.gateway_response = result.raw
        payment.save(update_fields=["status", "error", "gateway_response", "updated_at"])
        log_event(
            payment.store, BillingEvent.Kind.PAYMENT_FAILED,
            payment.error, actor=actor, payment=payment,
        )
        logger.error("Payment %s amount mismatch: %s", payment.pk, payment.error)
        return payment

    payment.status = Payment.Status.PAID
    payment.reference = result.reference
    payment.paid_at = timezone.now()
    payment.gateway_response = result.raw
    payment.error = ""
    payment.save(
        update_fields=["status", "reference", "paid_at", "gateway_response",
                       "error", "updated_at"]
    )
    log_event(
        payment.store, BillingEvent.Kind.PAYMENT_PAID,
        f"پرداخت {fa_money(payment.amount_toman)} تومان تأیید شد (مرجع {result.reference})",
        actor=actor, payment=payment,
    )

    activate(payment, actor=actor)
    return payment


# ------------------------------------------------------------- activate

def activate(payment: Payment, *, actor=None) -> Subscription:
    """Put the store on the paid plan and start a fresh period."""
    store = payment.store
    now = timezone.now()

    sub = Subscription.objects.filter(store=store).first()
    if sub is None:
        sub = Subscription(store=store, plan=payment.plan, period_start=now,
                           period_end=now + timedelta(days=period_days()))
        created = True
        previous_plan = None
        was_active = False
    else:
        created = False
        previous_plan = sub.plan
        # "Renewed" only makes sense if it was already a paying subscription.
        # A first payment on a trial is an activation, and the audit trail is
        # read during billing disputes — calling it a renewal there is wrong.
        was_active = sub.status == Subscription.Status.ACTIVE
    # روزهای مانده فقط از دوره‌ای منتقل می‌شود که واقعاً باز است (آزمایشی یا پولی)، نه از دورهٔ تمام‌شده
    running = not created and sub.status in (Subscription.Status.ACTIVE, Subscription.Status.TRIALING)
    sub.plan = payment.plan
    sub.status = Subscription.Status.ACTIVE
    sub.cancel_at_period_end = False

    # A renewal while still inside a paid period should extend it, not throw
    # away the days already bought. A renewal after expiry starts from now.
    base = sub.period_end if (running and sub.period_end and sub.period_end > now) else now
    # هر پرداخت سهمیهٔ تازه می‌دهد؛ روزهای مانده به پایانِ دوره اضافه می‌شوند
    sub.period_start = now
    sub.wanted_plan = None
    sub.period_end = base + timedelta(days=period_days())
    sub.save()

    payment.subscription = sub
    payment.save(update_fields=["subscription", "updated_at"])

    # Logged before the activation line so the history reads in the order the
    # events actually happened: plan changed, then subscription activated.
    if previous_plan and previous_plan.pk != payment.plan.pk:
        log_event(
            store, BillingEvent.Kind.PLAN_CHANGED,
            f"پلن از «{previous_plan.name}» به «{payment.plan.name}» تغییر کرد",
            actor=actor, payment=payment,
            from_plan=previous_plan.slug, to_plan=payment.plan.slug,
        )

    log_event(
        store,
        BillingEvent.Kind.RENEWED if was_active else BillingEvent.Kind.ACTIVATED,
        f"اشتراک «{payment.plan.name}» تا {fa_datetime(sub.period_end, with_time=False)} فعال است",
        actor=actor, payment=payment,
        carried_over_days=max(0, (base - now).days) if not created else 0,
    )
    return sub


# --------------------------------------------------------------- manual

@transaction.atomic
def confirm_manual(payment: Payment, *, actor, reference: str = "") -> Payment:
    """Mark a bank transfer as received. Always a human decision."""
    if payment.provider != "manual":
        raise PaymentError("این پرداخت از درگاه آمده و تأیید دستی لازم ندارد.")
    payment = Payment.objects.select_for_update().select_related("store", "plan").get(pk=payment.pk)
    if payment.status == Payment.Status.PAID:
        return payment
    if payment.status == Payment.Status.REFUNDED:
        raise PaymentError("وجهِ این پرداخت بازگردانده شده و دوباره تأیید نمی‌شود.")

    payment.status = Payment.Status.PAID
    payment.error = ""
    payment.reference = reference or payment.tracking_number or payment.invoice_number
    payment.paid_at = timezone.now()
    payment.confirmed_by = actor
    payment.save(
        update_fields=["status", "error", "reference", "paid_at", "confirmed_by", "updated_at"]
    )
    log_event(
        payment.store, BillingEvent.Kind.PAYMENT_PAID,
        f"واریز بانکی {fa_money(payment.amount_toman)} تومان تأیید شد",
        actor=actor, payment=payment,
    )
    sub = activate(payment, actor=actor)
    receipts.tell_owner(
        payment, "واریزِ شما تأیید شد",
        f"پلنِ «{payment.plan.name}» فعال شد و {fa_digits(max(0, sub.days_left))} روز اعتبار دارد. شمارهٔ فاکتور: {payment.invoice_number}",
    )
    return payment


@transaction.atomic
def reject_manual(payment: Payment, *, actor, reason: str) -> Payment:
    """رسیدِ واریز را با دلیلی که مشتری می‌بیند رد می‌کند؛ مشتری می‌تواند رسیدِ درست بفرستد."""
    reason = (reason or "").strip()
    if not reason:
        raise PaymentError("دلیلِ رد را بنویسید تا مشتری بداند چه کند.")
    payment = Payment.objects.select_for_update().select_related("store", "plan").get(pk=payment.pk)
    if payment.provider != "manual" or payment.status != Payment.Status.PENDING:
        raise PaymentError("فقط واریزِ دستیِ بررسی‌نشده رد می‌شود.")
    payment.status = Payment.Status.FAILED
    payment.error = reason[:300]
    payment.confirmed_by = actor
    payment.save(update_fields=["status", "error", "confirmed_by", "updated_at"])
    log_event(
        payment.store, BillingEvent.Kind.PAYMENT_FAILED,
        f"رسیدِ واریز رد شد: {reason}"[:300], actor=actor, payment=payment,
    )
    receipts.tell_owner(
        payment, "رسیدِ واریزِ شما تأیید نشد",
        f"دلیل: {reason}\nاز صفحهٔ «پلن و مصرف» می‌توانید رسیدِ درست را دوباره بفرستید.",
    )
    return payment


@transaction.atomic
def refund(payment: Payment, *, actor, reason: str = "") -> Payment:
    """Record a refund.

    The money itself moves in the gateway's own panel — no Iranian gateway
    exposes a reliable refund API — so this records the decision rather than
    pretending to execute it. Saying so out loud beats a button that looks like
    it moved money and did not.
    """
    if payment.status != Payment.Status.PAID:
        raise PaymentError("فقط پرداخت موفق قابل بازگشت است.")

    payment.status = Payment.Status.REFUNDED
    payment.refunded_at = timezone.now()
    payment.refund_reason = reason[:300]
    payment.save(
        update_fields=["status", "refunded_at", "refund_reason", "updated_at"]
    )
    log_event(
        payment.store, BillingEvent.Kind.PAYMENT_REFUNDED,
        f"بازگشت وجه {fa_money(payment.amount_toman)} تومان — {reason or 'بدون توضیح'}",
        actor=actor, payment=payment,
    )
    return payment
