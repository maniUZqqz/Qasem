"""سقفِ روزانهٔ سراسریِ ارسال؛ شمارنده را ارتباط‌گیری ثبت می‌کند و انطباق به آن وابسته نیست.

The global daily cap. Outreach registers a counter that says how many send attempts happened on a day;
compliance itself never imports outreach."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

from django.utils import timezone

from ..models import GrowthSettings

_COUNTERS: list[Callable[[date], int]] = []


def register_counter(fn: Callable[[date], int]) -> None:
    """``fn(day) -> number of send attempts made on that (Tehran) day``. Registering the same function twice is a no-op."""
    if fn not in _COUNTERS:
        _COUNTERS.append(fn)


def sent_on(day: date) -> int:
    """واکنش به «sent»

    ورودی: day؛ خروجی: int.
    فراخوانی‌شده از: همین فایل: sent_today.
    """
    return sum(int(fn(day)) for fn in _COUNTERS)


def sent_today() -> int:
    """تعدادِ ارسال‌های امروز (به تاریخِ محلی).

    خروجی: int.
    فراخوانی می‌کند: sent_on.
    """
    return sent_on(timezone.localdate())


def cap_remaining(settings_obj: GrowthSettings | None = None) -> int:
    """سهمِ باقی‌ماندهٔ سقفِ روزانهٔ سراسریِ ارسال برای امروز.

    ورودی: settings_obj=None؛ خروجی: int.
    فراخوانی می‌کند: sent_today.
    """
    settings_obj = settings_obj or GrowthSettings.load()
    return max(0, settings_obj.daily_cap - sent_today())
