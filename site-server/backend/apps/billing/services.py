"""دروازهٔ سهمیه: هر کارِ پرهزینه اول سهمیه را «رزرو» می‌کند (`reserve`)، پس از موفقیت «تأیید»
(`commit`) و در شکست «آزاد» (`release`) تا رندرِ ناموفق از ماه کم نشود.
توابعِ اصلی: `subscription_for`، `used`، `remaining`، `snapshot`، `reserved` (context manager)،
`check_product_limit`، `feature_allowed`؛ خطاها: `QuotaExceeded`، `NoSubscription`.

Quota enforcement — the gate every expensive job passes through.

Two rules shape this module:

1. **Reserve before, commit after.** A render that dies must not eat the
   month, so work takes a reservation up front and either commits it on
   success or releases it on failure.
2. **Never invent an allowance.** A store with no subscription gets the trial
   plan if one is configured and is otherwise blocked with a clear message —
   it is never quietly let through.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.common.numbers import fa_digits

from .models import Plan, Subscription, Usage

logger = logging.getLogger(__name__)

#: slugِ پلنِ پنهانِ دسترسیِ همیشگی
COMPLIMENTARY_SLUG = "complimentary"

# usage that still counts against the period
COUNTED = (Usage.State.RESERVED, Usage.State.COMMITTED)


class QuotaExceeded(Exception):
    """The store has run out of this month's allowance."""

    def __init__(self, metric: str, need: int, left: int, plan: str):
        """خطای «سهمیه تمام شد» با معیار، مقدارِ لازم، مقدارِ باقی‌مانده و نامِ پلن؛ پیامِ فارسی می‌سازد."""
        self.metric, self.need, self.left, self.plan = metric, need, left, plan
        label = dict(Usage.Metric.choices).get(metric, metric)
        super().__init__(
            f"سهمیهٔ «{label}» در پلنِ «{plan}» تمام شده است "
            f"(باقی‌مانده: {fa_digits(left)}، لازم: {fa_digits(need)}). "
            "برای ادامه، از صفحهٔ «پلن و مصرف» پلنِ بالاتر بخرید یا تا دورهٔ بعد صبر کنید."
        )


class NoSubscription(Exception):
    """The store cannot generate anything until it has a plan."""

    def __init__(self):
        """خطای «این فروشگاه اشتراک فعالی ندارد» با پیامِ فارسیِ ثابت."""
        super().__init__(
            "دورهٔ آزمایشی یا اشتراکِ این فروشگاه تمام شده است. "
            "برای ادامه، از صفحهٔ «پلن و مصرف» یک پلن بخرید."
        )


class PlanLimit(QuotaExceeded):
    """سقفِ ثابتِ پلن (مثلِ تعدادِ محصول) پر شده است."""

    def __init__(self, cap: int, plan: str):
        """پیامِ فارسیِ سقفِ محصول؛ می‌گوید داده‌های موجود سر جایشان می‌مانند و راهِ افزایش کجاست."""
        self.metric, self.need, self.left, self.plan = "PRODUCTS", 1, 0, plan
        Exception.__init__(
            self,
            f"پلنِ «{plan}» تا {fa_digits(cap)} محصول را می‌پذیرد و شما به این سقف رسیده‌اید. "
            "محصولاتِ فعلی‌تان سر جای خود می‌مانند؛ برای افزودنِ محصولِ تازه، از صفحهٔ «پلن و مصرف» پلنِ بالاتر بخرید.",
        )


# --------------------------------------------------------------- lookup


def current_subscription(store, *, create_trial: bool = True) -> Subscription | None:
    """اشتراکِ فروشگاه حتی اگر تمام شده باشد (برای نمایش و سقف‌ها)؛ `None` اگر هیچ نیست."""
    try:
        return subscription_for(store, create_trial=create_trial)
    except NoSubscription:
        return Subscription.objects.filter(store=store).select_related("plan").first()


def billing_enabled() -> bool:
    """Is anyone selling yet?

    A fresh install has no Plan rows. Enforcing quotas then would brick the
    product before `seed_plans` has ever run, so billing switches itself on
    the moment the first plan exists and stays off until then.
    """
    return Plan.objects.exists()


def subscription_for(store, *, create_trial: bool = True) -> Subscription:
    """The store's live subscription, starting a trial when that is allowed."""
    sub = Subscription.objects.filter(store=store).select_related("plan").first()

    if sub:
        sub.lapse()

    if sub and sub.is_usable:
        return sub
    if sub:
        raise NoSubscription()

    if not create_trial:
        raise NoSubscription()

    trial = Plan.objects.filter(is_trial=True).order_by("sort_order").first()
    if trial is None:
        raise NoSubscription()

    days = trial.trial_days or 14
    now = timezone.now()
    return Subscription.objects.create(
        store=store,
        plan=trial,
        status=Subscription.Status.TRIALING,
        period_start=now,
        period_end=now + timedelta(days=days),
    )


def used(sub: Subscription, metric: str) -> int:
    """How much of this metric the current period has already spent."""
    total = (
        Usage.objects.filter(
            subscription=sub,
            metric=metric,
            period_start=sub.period_start,
            state__in=COUNTED,
        ).aggregate(total=Sum("quantity"))["total"]
    )
    return int(total or 0)


def remaining(sub: Subscription, metric: str) -> int:
    """سهمیهٔ باقی‌مانده برای یک معیار = سهمیهٔ کل − مصرف (حداقل ۰)."""
    return max(0, sub.allowance(metric) - used(sub, metric))


def snapshot(store) -> dict:
    """Everything the UI needs to draw the usage bars."""
    if not billing_enabled():
        return {"subscription": None, "metrics": [], "blocked": False, "billing": False}
    sub = current_subscription(store, create_trial=False)
    if sub is None:
        return {"subscription": None, "metrics": [], "blocked": True}
    if sub.complimentary:
        return {"subscription": None, "metrics": [], "blocked": False, "complimentary": True}

    # Refunds this period, per metric. Shown next to usage on purpose: a store
    # that got three credits back should see that, not quietly notice its
    # allowance lasting longer than expected.
    refunded = {
        row["metric"]: row["total"]
        for row in Usage.objects.filter(
            subscription=sub, period_start=sub.period_start,
            state=Usage.State.REFUNDED,
        ).values("metric").annotate(total=Sum("quantity"))
    }

    usable = sub.is_usable
    wanted = sub.wanted_plan
    metrics = []
    for metric, label in Usage.Metric.choices if usable else ():
        allowed = sub.allowance(metric)
        spent = used(sub, metric)
        metrics.append({
            "metric": metric,
            "label": label,
            "allowed": allowed,
            "used": spent,
            "remaining": max(0, allowed - spent),
            "percent": round(spent / allowed * 100, 1) if allowed else 0.0,
            "refunded": refunded.get(metric, 0),
        })
    return {
        "subscription": {
            "plan": sub.plan.name,
            "plan_slug": sub.plan.slug,
            "status": sub.status,
            "status_label": sub.get_status_display(),
            "period_start": sub.period_start,
            "period_end": sub.period_end,
            "days_left": sub.days_left if usable else 0,
            "price_toman": sub.plan.price_toman,
            "is_trial": sub.status == Subscription.Status.TRIALING,
            "wanted_plan": (
                {"slug": wanted.slug, "name": wanted.name, "price_toman": wanted.price_toman} if wanted else None
            ),
        },
        "metrics": metrics,
        "blocked": not usable,
        "complimentary": False,
    }


# ------------------------------------------------------------ reserve


@transaction.atomic
def reserve(store, metric: str, quantity: int, *, job=None, detail="", external=False) -> Usage | None:
    """Take `quantity` off the store's allowance, or raise.

    The row is created inside a locked read of prior usage so two jobs
    starting at once cannot both slip past the last unit.
    """
    if quantity <= 0:
        raise ValueError("مقدار رزرو باید مثبت باشد.")
    if not billing_enabled():
        return None  # nothing to bill against yet

    sub = subscription_for(store)
    # lock the subscription row; concurrent reserves for the same store queue up
    sub = Subscription.objects.select_for_update().select_related("plan").get(pk=sub.pk)

    left = remaining(sub, metric)
    if quantity > left:
        raise QuotaExceeded(metric, quantity, left, sub.plan.name)

    row = Usage.objects.create(
        subscription=sub,
        store=store,
        metric=metric,
        quantity=quantity,
        state=Usage.State.RESERVED,
        period_start=sub.period_start,
        job=job,
        detail=detail[:120],
        external=external,
    )
    logger.info(
        "quota reserve store=%s %s x%s (left %s)",
        store.id, metric, quantity, left - quantity,
    )
    return row


def commit(row: Usage | None) -> None:
    """Mark reserved usage as really spent."""
    if row is None or row.state != Usage.State.RESERVED:
        return
    row.state = Usage.State.COMMITTED
    row.save(update_fields=["state", "updated_at"])


def release(row: Usage | None, reason: str = "") -> None:
    """Give a reservation back after a failed job."""
    if row is None or row.state != Usage.State.RESERVED:
        return
    row.state = Usage.State.RELEASED
    row.detail = (f"{row.detail} · آزاد شد: {reason}".strip(" ·"))[:120]
    row.save(update_fields=["state", "detail", "updated_at"])
    logger.info("quota release store=%s %s x%s (%s)",
                row.store_id, row.metric, row.quantity, reason)


class reserved:
    """Context manager: reserve, then commit on success / release on error.

        with reserved(store, Usage.Metric.IMAGES, 1, job=job):
            ...generate...
    """

    def __init__(self, store, metric, quantity, *, job=None, detail="", external=False):
        """مدیرِ زمینهٔ رزرو: فروشگاه، معیار و مقدار را نگه می‌دارد (اختیاری: کار، توضیح، external)."""
        self.args = (store, metric, quantity)
        self.kwargs = {"job": job, "detail": detail, "external": external}
        self.row: Usage | None = None

    def __enter__(self) -> Usage:
        """سهمیه را رزرو می‌کند و ردیفِ `Usage` را برمی‌گرداند (در کمبود `QuotaExceeded`)."""
        self.row = reserve(*self.args, **self.kwargs)
        return self.row

    def __exit__(self, exc_type, exc, tb):
        """بدونِ خطا ⇒ `commit` (تأیید)؛ با خطا ⇒ `release` (آزادسازی). خطا را هرگز قورت نمی‌دهد."""
        if exc_type is None:
            commit(self.row)
        else:
            release(self.row, reason=f"{exc_type.__name__}")
        return False  # never swallow


# --------------------------------------------------------------- limits


def is_exempt(store, user=None) -> bool:
    """آیا سقف‌های پلن برای این فروشگاه اعمال نمی‌شود؟ (فروش هنوز راه نیفتاده، کارکنان، یا دسترسیِ همیشگی)."""
    if not billing_enabled():
        return True
    if user is not None and getattr(user, "is_staff", False):
        return True
    if getattr(store.owner, "is_staff", False):
        return True
    return Subscription.objects.filter(store=store, complimentary=True).exists()


def product_room(store, user=None) -> int | None:
    """چند محصولِ تازهٔ دیگر در این پلن جا دارد؛ `None` یعنی سقفی نیست."""
    if is_exempt(store, user):
        return None
    sub = current_subscription(store)
    if sub is None or not sub.plan.max_products:
        return None
    from apps.products.models import Product

    return max(0, sub.plan.max_products - Product.objects.filter(store=store).count())


def check_product_limit(store, user=None) -> None:
    """Plans may cap how many products a store keeps."""
    if product_room(store, user) == 0:
        sub = current_subscription(store)
        raise PlanLimit(sub.plan.max_products, sub.plan.name)


def feature_allowed(store, feature: str, user=None) -> bool:
    """`publishing` / `sales_agent` gates that are on/off rather than counted."""
    if is_exempt(store, user):
        return True
    try:
        sub = subscription_for(store, create_trial=not Subscription.objects.filter(store=store).exists())
    except NoSubscription:
        return False
    return bool(getattr(sub.plan, f"allows_{feature}", False))


def feature_message(store, feature: str) -> str:
    """جملهٔ فارسیِ «چرا این قابلیت باز نیست و چه کنم»."""
    name = {"publishing": "انتشار در شبکه‌های اجتماعی", "sales_agent": "کارمندِ فروشِ هوشمند"}.get(feature, "این قابلیت")
    sub = Subscription.objects.filter(store=store).select_related("plan").first()
    if sub is None or not sub.is_usable:
        return str(NoSubscription())
    return f"«{name}» در پلنِ «{sub.plan.name}» نیست. برای استفاده، از صفحهٔ «پلن و مصرف» پلنی بخرید که آن را دارد."


# --------------------------------------------------------------- complimentary


def complimentary_plan() -> Plan:
    """پلنِ پنهانِ «دسترسی همیشگی» (هرگز فروخته یا در سایت دیده نمی‌شود)."""
    plan, _ = Plan.objects.get_or_create(
        slug=COMPLIMENTARY_SLUG,
        defaults={
            "name": "دسترسی همیشگی", "price_toman": 0, "is_public": False, "sort_order": 90,
            "max_products": 0, "allows_publishing": True, "allows_sales_agent": True,
            "description": "فروشگاه‌هایی که پیش از فروشِ اشتراک ساخته شده‌اند",
        },
    )
    return plan


def grant_complimentary(store) -> Subscription:
    """به یک فروشگاه دسترسیِ همیشگی و بی‌سقف می‌دهد (بدونِ تاریخِ پایانِ واقعی و بدونِ شمارشِ معکوس)."""
    now = timezone.now()
    sub, _ = Subscription.objects.update_or_create(
        store=store,
        defaults={
            "plan": complimentary_plan(), "status": Subscription.Status.ACTIVE, "complimentary": True,
            "period_start": now, "period_end": now + timedelta(days=36500), "wanted_plan": None,
        },
    )
    return sub
