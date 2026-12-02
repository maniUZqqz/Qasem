# -*- coding: utf-8 -*-
"""ردیف‌های پیش‌فرضِ «کنترل بازدید و بازخورد مارکتینگ» برای NM (قیف‌ها، قانون‌های هشدار، قانونِ یادآوری).

چرا: nm_insight خالی نصب می‌شود؛ تا کسی در ادمین قیف نسازد «گزارش قیف تبدیل» خالی است. اینجا همان مسیرِ فروشِ خودِ NM
(قیمت‌ها ← ثبت‌نام ← فروشگاه ← پلن ← پرداخت) و سه قانونِ هشدارِ مدیر و یک قانونِ یادآوریِ پرداختِ ناتمام ساخته می‌شود.
همه‌چیز idempotent است (بر اساسِ نام)؛ ردیفی که مالک ویرایش یا حذف کرده دوباره ساخته/برگردانده نمی‌شود فقط اگر «نام»ش
هنوز نیست ساخته می‌شود — پس برای حذفِ دائمیِ یک ردیفِ پیش‌فرض آن را غیرفعال کنید، نه پاک.

ایمنی: هیچ پیامی نمی‌رود. قانون‌های هشدار فقط در «سابقهٔ هشدارها» می‌نشینند تا تلگرام (تنظیمات) روشن شود؛ قانونِ یادآوری
غیرفعال ساخته می‌شود و کلیدِ کلیِ یادآوری هم خاموش است.

چه کسی صدا می‌زند: سیگنالِ post_migrate (وصل‌شده در apps.py) و فرمانِ `manage.py insight_seed`.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

#: (نام، دامنهٔ شمارش، [(نامِ گام، نوعِ رویداد، پیشوندِ مسیر، نامِ رویداد)…])
FUNNELS = (
    ("مسیر فروشِ NM: از قیمت‌ها تا پرداخت", "visitor", (
        ("بازدید صفحهٔ قیمت‌ها", "pageview", "/pricing", ""),
        ("ثبت‌نام", "signup", "", ""),
        ("ساخت فروشگاه", "custom", "", "ساخت فروشگاه"),
        ("انتخاب پلنِ پولی", "add_to_cart", "", ""),
        ("شروع پرداخت", "checkout", "", ""),
        ("پرداخت موفق", "purchase", "", ""),
    )),
    ("ثبت‌نام: از فرم تا فروشگاه", "visitor", (
        ("صفحهٔ ثبت‌نام", "pageview", "/panel/register", ""),
        ("ثبت‌نام", "signup", "", ""),
        ("ساخت فروشگاه", "custom", "", "ساخت فروشگاه"),
    )),
)

#: (نام، نوع، بازه به دقیقه، چند برابرِ حالتِ عادی، حداقل تعداد، فاصلهٔ هشدارِ تکراری به دقیقه)
ALERT_RULES = (
    ("جهشِ ناگهانیِ ترافیک", "traffic_spike", 5, 3.0, 40, 60),
    ("جهشِ خطای سرور", "error_spike", 5, 3.0, 5, 30),
    ("جهشِ ربات/کاربرِ مشکوک", "bot_spike", 10, 3.0, 10, 120),
)

REMINDER_RULE = {
    "name": "یادآوریِ پرداختِ ناتمام",
    "delay_minutes": 60,
    "max_age_hours": 48,
    "channel": "email",
    "subject": "پرداختِ اشتراکِ NMarketing شما کامل نشد",
    "message": "سلام {name}، پرداختِ اشتراکِ شما هنوز کامل نشده است. هر وقت آماده بودید از اینجا ادامه دهید: {url}",
    "cooldown_hours": 72,
    "max_per_visitor": 2,
    "is_active": False,
}


def seed_defaults() -> dict:
    """ردیف‌های پیش‌فرض را (اگر نامشان نیست) می‌سازد و ردیفِ تنظیماتِ ۱ را تضمین می‌کند.

    خروجی: دیکشنری شمارشِ ساخته‌ها: {"funnels", "alerts", "reminders", "settings"}.
    اثرِ جانبی: نوشتن در جدول‌های nm_insight؛ اگر جدول‌ها هنوز نیستند (پیش از migrate) {} برمی‌گرداند.
    """
    try:
        from nm_insight.models import AlertRule, CartReminderRule, Funnel, FunnelStep, InsightSettings
    except Exception:  # noqa: BLE001 — بسته نصب نیست
        return {}
    made = {"funnels": 0, "alerts": 0, "reminders": 0, "settings": 0}
    try:
        _, created = InsightSettings.objects.get_or_create(pk=1)
        made["settings"] = int(created)
        for name, scope, steps in FUNNELS:
            funnel, created = Funnel.objects.get_or_create(name=name, defaults={"scope": scope, "is_active": True})
            if created:
                for order, (step, etype, prefix, ename) in enumerate(steps, 1):
                    FunnelStep.objects.create(funnel=funnel, order=order, name=step, event_type=etype,
                                              path_prefix=prefix, event_name=ename)
                made["funnels"] += 1
        for name, kind, window, ratio, min_count, cooldown in ALERT_RULES:
            _, created = AlertRule.objects.get_or_create(
                name=name, defaults={"kind": kind, "window_minutes": window, "ratio": ratio, "min_count": min_count,
                                     "cooldown_minutes": cooldown, "is_active": True})
            made["alerts"] += int(created)
        _, created = CartReminderRule.objects.get_or_create(
            name=REMINDER_RULE["name"], defaults={k: v for k, v in REMINDER_RULE.items() if k != "name"})
        made["reminders"] = int(created)
    except Exception:  # noqa: BLE001 — جدول‌ها هنوز ساخته نشده‌اند یا دیتابیسِ فقط‌خواندنی
        logger.warning("insight seed skipped", exc_info=True)
        return {}
    return made


def _after_migrate(sender, **kwargs):
    """سیگنالِ post_migrate: بعد از migrate ِ خودِ اپِ nm_insight ردیف‌های پیش‌فرض را می‌سازد (فقط دیتابیسِ default)."""
    if getattr(sender, "name", "") != "nm_insight" or kwargs.get("using", "default") != "default":
        return
    seed_defaults()


def connect() -> None:
    """گیرندهٔ post_migrate را وصل می‌کند (idempotent). از `AppConfig.ready()` صدا زده می‌شود."""
    from django.db.models.signals import post_migrate

    post_migrate.connect(_after_migrate, dispatch_uid="insight_hooks_seed")
