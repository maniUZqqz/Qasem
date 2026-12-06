"""مایگریشنِ Django «0002_retire_tonight_page» از اپِ panel: پاک‌سازیِ منوی پنل (۱۴۰۵/۰۹/۱۵).

  * صفحهٔ یک‌شبهٔ «امشب: روشن کردنِ سرورِ پردازش» (کلیدِ compute_tonight) از دفترِ پنل برداشته می‌شود؛ کارش به زبانهٔ «برنامهٔ زمانیِ پردازش»
    (کلیدِ compute_schedule؛ پس از migrate توسطِ panel_seed ساخته می‌شود) رفته است؛
  * «راهنمای آزمونِ بخش‌ها» (test_guide) ابزارِ آزمون است و دیگر برای کاربرِ عادی نمایش داده نمی‌شود (staff_only).
فقط داده؛ ساختارِ جدول عوض نمی‌شود. برگشت‌پذیر نیست (ردیفِ پاک‌شده با panel_seed دوباره ساخته نمی‌شود چون دیگر در فهرست نیست).
"""
from django.db import migrations


def retire_and_restrict(apps, schema_editor):
    """ردیفِ compute_tonight را پاک می‌کند و test_guide را فقط‌کارکنان می‌کند (اگر ردیف نباشد، کاری نمی‌کند)."""
    PanelPage = apps.get_model("panel", "PanelPage")
    PanelPage.objects.filter(key="compute_tonight").delete()
    PanelPage.objects.filter(key="test_guide").update(staff_only=True)


class Migration(migrations.Migration):
    """پاک‌سازیِ دادهٔ منوی پنل: صفحهٔ «امشب» برداشته و «راهنمای آزمون» فقط‌کارکنان می‌شود."""

    dependencies = [("panel", "0001_initial")]

    operations = [migrations.RunPython(retire_and_restrict, migrations.RunPython.noop)]
