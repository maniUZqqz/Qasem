"""بلوکِ «انطباق» داشبوردِ رشد (تابعِ block) که از طریقِ apps.py به داشبورد ثبت می‌شود.

شامل: توابع: block.
استفاده‌کننده‌ها: growth_engine/compliance/apps.py.
"""
from ..models import GrowthSettings, SuppressionEntry


def block() -> dict:
    """بلوکِ «انطباق» داشبوردِ رشد: وضعِ توقفِ اضطراری، سقف و مصرفِ امروز.

    خروجی: dict.
    مدل‌ها ⇐ خواندن: SuppressionEntry.
    """
    s = GrowthSettings.load()
    return {"suppressed": SuppressionEntry.objects.count(), "emergency_stop": s.emergency_stop, "sending_enabled": s.sending_enabled}
