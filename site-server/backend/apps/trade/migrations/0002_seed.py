"""مهاجرتِ داده: دادهٔ مرجع (کشور، ارز، اینکوترمز، کانتینر، پارامترهای قانونی، HS) و محتوای آموزشیِ بخشِ تجارت را می‌ریزد.

از همان seederهای `trade_seed` استفاده می‌کند ولی با مدل‌های تاریخیِ مهاجرت؛ بنابراین اگر مدل‌ها بعداً عوض شوند این مهاجرت همچنان کار می‌کند.
برگشت (reverse) عمداً هیچ‌چیز را پاک نمی‌کند (دادهٔ مرجع ممکن است در ردیف‌های دیگر به‌کار رفته باشد).
"""
from django.db import migrations


def seed(apps, schema_editor):
    """seed_all را روی مدل‌های تاریخیِ همین نقطهٔ مهاجرت اجرا می‌کند."""
    from apps.trade.seed_learn import seed_all

    seed_all(lambda name: apps.get_model("trade", name))


def noop(apps, schema_editor):
    """برگشت: هیچ‌کاری نمی‌کند."""


class Migration(migrations.Migration):
    """۰۰۰۲: ریختنِ دادهٔ مرجع و آموزشی."""

    dependencies = [("trade", "0001_initial")]

    operations = [migrations.RunPython(seed, noop)]
