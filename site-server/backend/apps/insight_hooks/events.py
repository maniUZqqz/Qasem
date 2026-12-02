# -*- coding: utf-8 -*-
"""رویدادهای کسب‌وکارِ خودِ NM که به «کنترل بازدید و بازخورد مارکتینگ» (nm_insight) گزارش می‌شوند.

چه می‌کند: هر جایی که مشتری کاری می‌کند که برای بازاریابی مهم است (ثبت‌نام، ورود، ساختِ فروشگاه، انتخابِ پلن،
شروعِ پرداخت، پرداختِ موفق، استفاده از یک قابلیتِ اصلی) یک رویداد در صفِ ردیسِ nm_insight می‌گذارد.
فلاشر (تسکِ Celery هر ۳۰ ثانیه) بعداً آن را در دیتابیس می‌نویسد؛ پس هیچ‌کدام از این توابع به دیتابیسِ nm_insight
دست نمی‌زنند و هیچ‌کدام هرگز استثنا بالا نمی‌اندازند — یک خطای آمار نباید ثبت‌نام یا پرداختِ مشتری را بشکند.

دو دسته تابع هست:
  • با درخواست (request): ثبت‌نام و ورود و انتخابِ پلن و شروعِ پرداخت. چون request هست، رویداد به «بازدیدکنندهٔ
    ناشناس»ِ همان مرورگر (با کمپین/UTMِ خودش) می‌چسبد و بازدیدکننده به کاربر وصل می‌شود؛ اتریبیوشنِ «این خرید از کدام
    کمپین بود» از همین وصل‌شدن می‌آید.
  • بی‌درخواست (سیگنال‌های دیتابیس): ساختِ فروشگاه، پرداختِ موفق، ساختِ کارِ تولیدی. با `track_user` رویداد به
    آخرین بازدیدکنندهٔ همان کاربر می‌چسبد. این‌ها فقط بعد از commit ِ تراکنش فرستاده می‌شوند.

قرارداد نام‌ها (برای قیف‌ها و قانون‌های امتیاز در ادمین):
    signup        ثبت‌نام                      login        ورود
    add_to_cart   انتخابِ پلنِ پولی («سبد»)       checkout     شروعِ پرداخت (رفتن به درگاه)
    purchase      پرداختِ موفق (مبلغ = تومان)    custom       «ساخت فروشگاه» و «استفاده از قابلیت …»

چه کسی صدا می‌زند: apps/accounts/views.py، apps/stores/views.py، apps/billing/views.py و payment_views.py (توابعِ با
request)؛ سیگنال‌هایی که `connect()` در `apps.py` وصل می‌کند (توابعِ بی‌request)؛ `tasks.rearm_unpaid_payments`.
"""
from __future__ import annotations

import contextlib
import contextvars
import logging

from django.conf import settings
from django.db import transaction

logger = logging.getLogger(__name__)

#: درخواستِ در حالِ پردازش، فقط داخلِ `request_scope()`؛ گیرندهٔ سیگنالِ Store با آن رویداد را به بازدیدکنندهٔ همان مرورگر می‌چسباند
_SCOPE: contextvars.ContextVar = contextvars.ContextVar("insight_hooks_request", default=None)

#: نوعِ کارهایی که «استفادهٔ واقعی از یک قابلیت» حساب می‌شوند. کارهای زیرمجموعه (پلانِ ویدیو، چسباندن، امبدینگ) عمداً نیستند
#: تا هر ویدیو ده‌ها رویداد نسازد.
FEATURE_JOB_TYPES = (
    "product_analysis", "market_analysis", "caption_generation", "image_generation", "video_generation",
    "voice_generation", "publishing", "video_analysis", "video_edit",
)

#: نامِ فارسیِ رویدادِ «ساخت فروشگاه»؛ قیف‌های پیش‌فرض (seed.py) با همین نام می‌شمارند.
EVENT_STORE_CREATED = "ساخت فروشگاه"
#: پیشوندِ نامِ رویدادِ «استفاده از قابلیت»؛ بعدش نامِ فارسیِ نوعِ کار می‌آید.
EVENT_FEATURE_PREFIX = "استفاده: "
#: رویدادِ «پرداختِ ناتمام» که `tasks.rearm_unpaid_payments` برای یادآوری می‌سازد (پیشوندِ نام + شمارهٔ پرداخت).
EVENT_UNPAID_PREFIX = "پرداختِ ناتمام #"


def active() -> bool:
    """آیا اتصال به nm_insight روشن است؟ (بسته نصب است و کلیدِ `NM_INSIGHT_ENABLED` خاموش نشده)

    خروجی: bool. اثرِ جانبی ندارد.
    """
    return bool(getattr(settings, "NM_INSIGHT_ACTIVE", False)) and "nm_insight" in settings.INSTALLED_APPS


def _track(request, event, *, user=None, value=None, props=None, name="") -> bool:
    """رویداد را با request (بازدیدکنندهٔ همان مرورگر) در صف می‌گذارد؛ هرگز استثنا نمی‌اندازد.

    ورودی: request (HttpRequest یا DRF Request)، event (نوعِ رویداد)، user (کاربرِ ثبت‌نام‌کرده/واردشده)،
    value (عدد، مثلاً مبلغ)، props (دیکشنریِ ساده)، name (نامِ فارسیِ رویداد).
    خروجی: True اگر در صف گذاشته شد. اثر: یک رکورد در ردیس.
    """
    if not active():
        return False
    try:
        from nm_insight.tracking import track

        return bool(track(request, event, value=value, props=props, name=name, user=user))
    except Exception:  # noqa: BLE001 — آمار هرگز کارِ مشتری را نمی‌شکند
        logger.debug("insight track failed", exc_info=True)
        return False


def _track_user(user_id, event, *, value=None, props=None, name="") -> bool:
    """رویداد را بدونِ request برای یک کاربر در صف می‌گذارد (سیگنال/تسک)؛ هرگز استثنا نمی‌اندازد.

    ورودی: user_id، event، value، props، name. خروجی: True اگر در صف گذاشته شد.
    """
    if not active() or not user_id:
        return False
    try:
        from nm_insight.tracking import track_user

        return bool(track_user(int(user_id), event, value=value, props=props, name=name))
    except Exception:  # noqa: BLE001
        logger.debug("insight track_user failed", exc_info=True)
        return False


def _after_commit(func) -> None:
    """`func` را بعد از commit ِ تراکنشِ جاری اجرا می‌کند (خارج از تراکنش: همان لحظه)، تا تراکنشِ برگشت‌خورده
    رویدادِ دروغ نسازد. هر خطای func بلعیده می‌شود.
    """

    def run():
        """اجرای امنِ `func`؛ خطا فقط در لاگِ debug می‌ماند."""
        try:
            func()
        except Exception:  # noqa: BLE001
            logger.debug("insight after-commit hook failed", exc_info=True)

    try:
        transaction.on_commit(run)
    except Exception:  # noqa: BLE001
        run()


# ───────────────────────────── توابعِ با request ─────────────────────────────
@contextlib.contextmanager
def request_scope(request):
    """داخلِ این بلوک، رویدادهایی که از سیگنال می‌آیند (فعلاً «ساخت فروشگاه») با همین `request` ثبت می‌شوند.

    چرا: رویدادِ بی‌request به «آخرین بازدیدکنندهٔ کاربر» چسبانده می‌شود، و اگر کاربر همین چند ثانیه پیش ثبت‌نام کرده باشد (فلاشر
    هنوز بازدیدکننده را نساخته) رویداد به یک بازدیدکنندهٔ جدا (`u<شناسه>`) می‌رود و قیف/اتریبیوشن از «ثبت‌نام» جدا می‌افتد.
    فقط جایی استفاده کنید که `request.user` همان کاربرِ صاحبِ رویداد است (ساختِ فروشگاه توسطِ خودِ مالک).

    ورودی: request. اثرِ جانبی: یک ContextVar در طولِ بلوک.
    """
    token = _SCOPE.set(request)
    try:
        yield
    finally:
        _SCOPE.reset(token)


def signup(request, user) -> bool:
    """ثبت‌نامِ تازه (RegisterView). بازدیدکنندهٔ ناشناسِ همین مرورگر به `user` وصل می‌شود.

    ورودی: request، user (کاربرِ تازه‌ساخته). خروجی: True اگر در صف گذاشته شد.
    """
    return _track(request, "signup", user=user, name="ثبت‌نام")


def login(request, user) -> bool:
    """ورودِ موفق با نام‌کاربری و رمز (LoginView، JWT). بازدیدکننده به کاربر وصل می‌شود.

    ورودی: request، user. خروجی: True اگر در صف گذاشته شد.
    """
    return _track(request, "login", user=user, name="ورود")


def plan_selected(request, store, plan) -> bool:
    """انتخابِ یک پلنِ پولی برای فروشگاه («افزودن به سبد»)؛ پلنِ رایگان رویداد نمی‌سازد.

    ورودی: request، store، plan (با `price_toman` و `slug`). خروجی: True اگر در صف گذاشته شد.
    """
    try:
        if int(getattr(plan, "price_toman", 0) or 0) <= 0:
            return False
        return _track(
            request, "add_to_cart", user=getattr(request, "user", None), value=plan.price_toman,
            props={"plan": plan.slug, "store_id": store.pk}, name="انتخاب پلن: %s" % (getattr(plan, "name", "") or plan.slug),
        )
    except Exception:  # noqa: BLE001
        return False


def checkout_started(request, store, plan, payment) -> bool:
    """شروعِ پرداخت (فاکتور ساخته شد و مشتری به درگاه می‌رود).

    ورودی: request، store، plan، payment (با `amount_toman`، `provider` و `invoice_number`).
    خروجی: True اگر در صف گذاشته شد.
    """
    try:
        return _track(
            request, "checkout", user=getattr(request, "user", None), value=payment.amount_toman,
            props={"plan": plan.slug, "store_id": store.pk, "provider": payment.provider, "invoice": payment.invoice_number},
            name="شروع پرداخت",
        )
    except Exception:  # noqa: BLE001
        return False


# ──────────────────────────── توابعِ بی‌request (سیگنال) ───────────────────────────
def store_created(store, request=None) -> bool:
    """فروشگاهِ تازه ساخته شد («ساخت فروشگاه»)؛ برای مالکِ فروشگاه ثبت می‌شود.

    ورودی: store؛ request (اختیاری، از `request_scope`): اگر باشد و کاربرِ واردشدهٔ آن همان مالک باشد رویداد به بازدیدکنندهٔ همان
    مرورگر می‌چسبد، وگرنه به آخرین بازدیدکنندهٔ مالک. خروجی: True اگر در صف گذاشته شد.
    """
    props = {"store_id": store.pk}
    user = getattr(request, "user", None)
    if request is not None and getattr(user, "is_authenticated", False) and user.pk == store.owner_id:
        return _track(request, "custom", user=user, name=EVENT_STORE_CREATED, props=props)
    return _track_user(store.owner_id, "custom", name=EVENT_STORE_CREATED, props=props)


def purchase(payment) -> bool:
    """پرداختِ موفق (درگاه یا حوالهٔ تأییدشده): رویدادِ «خرید» با مبلغِ تومان؛ مبنای اتریبیوشن و درآمد.

    ورودی: payment (با store، plan، amount_toman). خروجی: True اگر در صف گذاشته شد.
    """
    try:
        store = payment.store
        return _track_user(
            store.owner_id, "purchase", value=payment.amount_toman, name="خرید اشتراک",
            props={"plan": payment.plan.slug, "store_id": store.pk, "provider": payment.provider, "invoice": payment.invoice_number},
        )
    except Exception:  # noqa: BLE001
        return False


def feature_used(job) -> bool:
    """یک کارِ تولیدیِ تازه (تصویر، ویدیو، کپشن …) ساخته شد: «استفاده از قابلیت».

    ورودی: job (apps.jobs.Job). خروجی: True اگر در صف گذاشته شد. مالکِ فروشگاه به‌عنوان کاربر ثبت می‌شود.
    """
    try:
        from apps.stores.models import Store

        owner_id = Store.objects.filter(pk=job.store_id).values_list("owner_id", flat=True).first()
        label = dict(type(job).Type.choices).get(job.type, job.type)
        return _track_user(owner_id, "custom", name=(EVENT_FEATURE_PREFIX + str(label))[:80],
                           props={"feature": job.type, "store_id": job.store_id})
    except Exception:  # noqa: BLE001
        return False


# ───────────────────────────── گیرنده‌های سیگنال ─────────────────────────────
def _on_store_saved(sender, instance, created, **kwargs):
    """سیگنالِ post_save ِ Store: فقط هنگامِ ساخت، بعد از commit، `store_created` (با requestِ `request_scope` اگر باشد)."""
    if created and active():
        request = _SCOPE.get()
        _after_commit(lambda: store_created(instance, request))


def _on_billing_event_saved(sender, instance, created, **kwargs):
    """سیگنالِ post_save ِ BillingEvent: ردیفِ «پرداخت موفق» ⇒ `purchase` (بعد از commit)."""
    if not (created and active()):
        return
    try:
        from apps.billing.payment_models import BillingEvent

        if instance.kind != BillingEvent.Kind.PAYMENT_PAID or instance.payment_id is None:
            return
        payment = instance.payment
        _after_commit(lambda: purchase(payment))
    except Exception:  # noqa: BLE001
        logger.debug("insight billing hook failed", exc_info=True)


def _on_job_saved(sender, instance, created, **kwargs):
    """سیگنالِ post_save ِ Job: ساختِ کارِ تولیدیِ اصلی ⇒ `feature_used` (بعد از commit)."""
    if created and active() and instance.type in FEATURE_JOB_TYPES:
        _after_commit(lambda: feature_used(instance))


def connect() -> None:
    """سیگنال‌ها را وصل می‌کند (idempotent با dispatch_uid). از `AppConfig.ready()` صدا زده می‌شود.

    اثرِ جانبی: سه گیرنده روی Store، BillingEvent و Job. همیشه وصل می‌شوند؛ هر گیرنده اول `active()` را می‌سنجد و اگر
    اتصال خاموش باشد (یا اجرای آزمون‌ها) هیچ‌کاری نمی‌کند — پس هزینه‌اش یک فراخوانیِ تابعِ خالی است.
    """
    from django.db.models.signals import post_save

    from apps.billing.payment_models import BillingEvent
    from apps.jobs.models import Job
    from apps.stores.models import Store

    post_save.connect(_on_store_saved, sender=Store, dispatch_uid="insight_hooks_store")
    post_save.connect(_on_billing_event_saved, sender=BillingEvent, dispatch_uid="insight_hooks_billing")
    post_save.connect(_on_job_saved, sender=Job, dispatch_uid="insight_hooks_job")
