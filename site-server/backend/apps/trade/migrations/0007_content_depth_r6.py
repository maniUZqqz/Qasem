"""مهاجرتِ ۰۰۰۷ (دورِ ششم): عمقِ محتوای آموزشی.

* ۷ درسِ کم‌عمق (اینکوترمز چیست، اینکوترمز و قیمت، نرخِ ارز، گواهیِ مبدأ/بیمه/بازرسی، مسیرِ ترخیص و ارزش‌گذاری، بازارشناسی، یافتنِ خریدار و مذاکره) بیش از ۴۰۰ واژه
  می‌شوند: بخشِ افزوده به انتهای بدنه می‌چسبد، نکته‌های کلیدی و «حقیقتِ متغیر» (با منبع و تاریخ) اضافه می‌شود.
* همهٔ ۱۷۴ واژهٔ واژه‌نامه تعریفِ کامل‌تر و مثالِ واقعیِ فارسی می‌گیرند؛ فقط ردیف‌های دست‌نخوردهٔ بذرپاشی‌شده (ویرایشِ ادمین حفظ می‌شود).
فقط «اضافه/به‌روز» می‌کند؛ دوباره‌اجراپذیر است؛ برگشت چیزی پاک نمی‌کند.
"""
from django.db import migrations


def upgrade(apps_registry, schema_editor):
    """`seed_learn.upgrade_content` را روی مدل‌های تاریخیِ همین نقطهٔ مهاجرت اجرا می‌کند (درس‌ها، حقیقت‌های متغیر، واژه‌نامه)."""
    from apps.trade.seed_learn import upgrade_content

    upgrade_content(lambda name: apps_registry.get_model("trade", name))


def noop(apps_registry, schema_editor):
    """برگشت: هیچ‌کاری نمی‌کند (محتوا پاک نمی‌شود)."""


class Migration(migrations.Migration):
    """۰۰۰۷: عمقِ درس‌ها و واژه‌نامه."""

    dependencies = [
        ("trade", "0006_course_depth"),
    ]

    operations = [migrations.RunPython(upgrade, noop)]
