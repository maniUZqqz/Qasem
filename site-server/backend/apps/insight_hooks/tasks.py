"""تسک‌های Celeryِ اتصالِ NM به «کنترل بازدید و بازخورد مارکتینگ».

دو تسک (زمان‌بندی‌شان در config/settings.py ← CELERY_BEAT_SCHEDULE):

۱. `insight_hooks.flush_gently` — فلاشرِ «آرام»: رکوردهای صفِ ردیس را در دسته‌های کوچک (۵۰ تایی) و با مکثِ کوتاه میانِ دسته‌ها
   در دیتابیس می‌نویسد. چرا آرام: دیتابیسِ NM یک فایلِ SQLite است و فلاشرِ خودِ بسته در هر دسته یک تراکنشِ نوشتن باز می‌کند که تا
   پایانِ ساختِ دستوراتِ `bulk_update` (پایتونِ سنگین) قفلِ نوشتن را نگه می‌دارد — با دستهٔ ۵۰۰ تایی اندازه‌گیری شد ≈ ۳٫۶ ثانیه (روی
   سرورِ شلوغ) که هر نویسندهٔ دیگر (کارهای Celery، وب) را همان‌قدر منتظر می‌گذاشت. دستهٔ ۵۰ تایی قفل را زیرِ نیم‌ثانیه نگه
   می‌دارد و مکث به نویسنده‌های دیگر فرصت می‌دهد (قفلِ SQLite عادلانه نیست؛ بدونِ مکث فلاشر می‌توانست گرسنه‌شان کند).
۲. `insight_hooks.rearm_unpaid_payments` — پرداختی که فاکتورش ساخته شد ولی تأیید نشد (مشتری از درگاه برنگشت یا پرداخت ناموفق
   بود) را بعد از ۳۰ دقیقه دوباره «سبدِ رهاشده» می‌کند (رویدادِ add_to_cart با نامِ «پرداختِ ناتمام #شماره») تا قانونِ یادآوریِ
   nm_insight (اگر مالک روشنش کرده) آن را ببیند.
"""
from __future__ import annotations

import time
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from . import events


@shared_task(name="insight_hooks.flush_gently")
def flush_gently(batch: int = 50, pause: float = 0.25, budget_seconds: float = 25.0) -> dict:
    """صفِ رکوردهای nm_insight را دسته‌دسته و با مکث در دیتابیس می‌نویسد (جایگزینِ تسکِ `nm_insight.flush_queue` در زمان‌بندی).

    ورودی: batch (تعدادِ رکورد در هر تراکنش)، pause (ثانیه مکث میانِ دسته‌ها تا نویسنده‌های دیگرِ SQLite وارد شوند)،
    budget_seconds (بیشینهٔ زمانِ یک اجرا؛ باقیِ صف در اجرای بعدی نوشته می‌شود).
    خروجی: {"flushed", "events", "bad", "failed", "batches"} و در صورتِ در دستِ فلاشرِ دیگر بودن `"locked": True`.
    اثرِ جانبی: نوشتن در جدول‌های nm_insight؛ اگر اتصال خاموش باشد {} برمی‌گرداند.
    """
    if not events.active():
        return {}
    from nm_insight import flusher

    total = {"flushed": 0, "events": 0, "bad": 0, "failed": 0, "batches": 0}
    deadline = time.monotonic() + budget_seconds
    while time.monotonic() < deadline:
        res = flusher.flush(max_records=batch, batch=batch)
        if res.get("locked"):
            total["locked"] = True
            break
        total["batches"] += 1
        for key in ("flushed", "events", "bad", "failed"):
            total[key] += int(res.get(key, 0) or 0)
        if int(res.get("flushed", 0) or 0) < batch:
            break                                   # صف خالی شد
        time.sleep(pause)
    return total


@shared_task(name="insight_hooks.rearm_unpaid_payments")
def rearm_unpaid_payments(wait_minutes: int = 30, max_age_hours: int = 48, limit: int = 200) -> int:
    """پرداخت‌های در انتظارِ قدیمی‌تر از `wait_minutes` (و جوان‌تر از `max_age_hours`) را یک‌بار «سبدِ رهاشده» می‌کند.

    ورودی: wait_minutes، max_age_hours، limit (سقفِ پرداخت در هر اجرا).
    خروجی: تعدادِ رویدادِ ساخته‌شده. قاعده‌ها: اگر همان فروشگاه بعدش پرداختِ موفق داشته یا برای همین پرداخت قبلاً رویداد
    ساخته شده باشد (جست‌وجو در جدولِ Event ِ nm_insight) رد می‌شود.
    اثرِ جانبی: رویداد در صفِ ردیس؛ هیچ ردیفی از billing تغییر نمی‌کند.
    """
    if not events.active():
        return 0
    from apps.billing.payment_models import Payment
    from nm_insight.models import Event

    now = timezone.now()
    pending = (Payment.objects.filter(status=Payment.Status.PENDING, created_at__lte=now - timedelta(minutes=wait_minutes),
                                      created_at__gte=now - timedelta(hours=max_age_hours))
               .select_related("store", "plan").order_by("id")[:limit])
    made = 0
    for pay in pending:
        name = "%s%d" % (events.EVENT_UNPAID_PREFIX, pay.pk)
        if Payment.objects.filter(store=pay.store, status=Payment.Status.PAID, created_at__gte=pay.created_at).exists():
            continue
        if Event.objects.filter(type="add_to_cart", name=name).exists():
            continue
        if events._track_user(pay.store.owner_id, "add_to_cart", value=pay.amount_toman, name=name,
                              props={"plan": pay.plan.slug, "store_id": pay.store_id, "unpaid": True}):
            made += 1
    return made
