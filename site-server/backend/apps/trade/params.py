"""خواندنِ پارامترهای مقرراتی (`RegParam`) و پیش‌فرض‌های هر فروشگاه (`TradeSettings`) برای ماشین‌حساب‌ها.

قاعده: هیچ نرخِ مقرراتی در کد ثابت نیست. اگر پارامتری در دیتابیس نباشد `None` برمی‌گردد و ماشین‌حساب هشدار می‌دهد
(به‌جای این‌که عددِ حدسی بگذارد).
"""
from __future__ import annotations

from decimal import Decimal

from .models_ref import RegParam


def get_param(key: str) -> RegParam | None:
    """ردیفِ پارامتر با کلید (یا None)."""
    return RegParam.objects.filter(key=key).first()


def get_num(key: str) -> Decimal | None:
    """مقدارِ عددیِ پارامتر (یا None اگر پارامتر یا مقدار نباشد)."""
    p = get_param(key)
    return p.value_num if p is not None and p.value_num is not None else None


def get_settings(store):
    """تنظیماتِ تجارتِ فروشگاه را برمی‌گرداند؛ اگر نبود می‌سازد (با پیش‌فرض‌های خالی). فقط در مسیرهای «نوشتن» (PATCH، ساختِ پرونده/سند) به‌کار می‌رود."""
    from .models_core import TradeSettings

    obj, _ = TradeSettings.objects.get_or_create(store=store)
    return obj


def peek_settings(store):
    """تنظیماتِ تجارتِ فروشگاه برای «خواندن»: اگر ردیفی ثبت نشده، یک نمونهٔ ذخیره‌نشده با پیش‌فرض‌ها برمی‌گرداند و چیزی در دیتابیس نمی‌نویسد (GET نباید بنویسد)."""
    from .models_core import TradeSettings

    return TradeSettings.objects.filter(store=store).first() or TradeSettings(store=store)


def vat_pct(store) -> tuple[Decimal | None, str]:
    """نرخِ ارزش‌افزوده برای ماشین‌حساب: اول جایگزینِ فروشگاه، بعد پارامترِ `vat_rate_import`.

    خروجی: (نرخ یا None، منبع: 'store' | 'regparam' | 'missing').
    """
    s = peek_settings(store)
    if s.vat_pct is not None:
        return s.vat_pct, "store"
    n = get_num("vat_rate_import")
    return (n, "regparam") if n is not None else (None, "missing")


def stale_report(today=None) -> list[dict]:
    """فهرستِ پارامترهایی که مدت‌ها بررسی نشده‌اند یا حدسی‌اند (برای هشدار به مدیر)؛ هر مورد {key, title, last_checked, confidence, days}."""
    import datetime as dt

    today = today or dt.date.today()
    out = []
    for p in RegParam.objects.filter(volatile=True):
        days = (today - p.last_checked).days if p.last_checked else None
        if p.confidence == "guess" or days is None or days > 90:
            out.append({"key": p.key, "title": p.title_fa, "last_checked": p.last_checked, "confidence": p.confidence, "days": days})
    return out
