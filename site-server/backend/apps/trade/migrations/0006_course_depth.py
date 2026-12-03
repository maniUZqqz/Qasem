"""مهاجرتِ ۰۰۰۶: عمقِ محتوای آموزشی بیشتر می‌شود.

درس‌های تازه (چه کسانی بدونِ کارتِ بازرگانی هم می‌توانند معامله کنند؟ ...)، بخش‌های افزوده به درس‌های کم‌عمق، پرسش‌های تازهٔ آزمون و واژه‌های تازه از
`apps.trade.learn_extra` به دیتابیسِ موجود می‌رسد. فقط «اضافه» می‌کند و متنِ ویرایش‌شدهٔ ادمین را بازنویسی نمی‌کند؛ دوباره‌اجراپذیر است.
برگشت (reverse) چیزی پاک نمی‌کند.
"""
from django.db import migrations


def upgrade(apps_registry, schema_editor):
    """`seed_learn.upgrade_content` را روی مدل‌های تاریخیِ همین نقطهٔ مهاجرت اجرا می‌کند."""
    from apps.trade.seed_learn import upgrade_content

    upgrade_content(lambda name: apps_registry.get_model("trade", name))


def noop(apps_registry, schema_editor):
    """برگشت: هیچ‌کاری نمی‌کند (محتوا پاک نمی‌شود)."""


class Migration(migrations.Migration):
    """۰۰۰۶: درس‌ها و واژه‌ها و پرسش‌های تازهٔ آموزشی."""

    dependencies = [
        ("trade", "0005_hs_names_keywords"),
    ]

    operations = [migrations.RunPython(upgrade, noop)]
