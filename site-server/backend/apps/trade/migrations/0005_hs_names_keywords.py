"""مهاجرتِ ۰۰۰۵: نامِ فارسیِ سرفصل‌های HS کامل می‌شود و کلیدواژه‌های هم‌معنی برای جست‌وجو اضافه می‌شود.

* فیلدِ `HsHeading.keywords_fa` (نام‌های رایج و هم‌معنی مثل «اسپرینکلر» برای ۸۴۲۴) اضافه می‌شود.
* برای سرفصل‌هایی که `name_fa` ندارند، ترجمهٔ خلاصه از `seed_data/hs_headings_fa2.txt` (و در صورت نبود از `hs_headings_fa.txt`) گذاشته می‌شود؛
  نامی که مدیر پیش‌تر در ادمین نوشته دست‌نمی‌خورد.
* کلیدواژه‌ها از `seed_data/hs_keywords_fa.txt` فقط برای ردیف‌هایی که کلیدواژه ندارند گذاشته می‌شود.
برگشت (reverse) چیزی پاک نمی‌کند (جز برداشتنِ فیلد با مهاجرتِ برگشتی).
"""
from django.db import migrations, models


def fill_hs(apps_registry, schema_editor):
    """نام‌های فارسیِ خالی و کلیدواژه‌های خالیِ سرفصل‌های HS را از فایل‌های seed پر می‌کند (ویرایش‌های ادمین حفظ می‌شود)."""
    from apps.trade.seed_ref import read_pairs

    H = apps_registry.get_model("trade", "HsHeading")
    names = {**read_pairs("hs_headings_fa2.txt"), **read_pairs("hs_headings_fa.txt")}
    kws = read_pairs("hs_keywords_fa.txt")
    todo = []
    for h in H.objects.all():
        changed = False
        if not h.name_fa and names.get(h.code):
            h.name_fa, changed = names[h.code], True
        if not h.keywords_fa and kws.get(h.code):
            h.keywords_fa, changed = kws[h.code], True
        if changed:
            todo.append(h)
    H.objects.bulk_update(todo, ["name_fa", "keywords_fa"], batch_size=300)


def noop(apps_registry, schema_editor):
    """برگشت: چیزی پاک نمی‌شود."""


class Migration(migrations.Migration):
    """۰۰۰۵: نامِ فارسیِ کاملِ HS و کلیدواژه‌های جست‌وجو."""

    dependencies = [
        ("trade", "0004_private_document_files"),
    ]

    operations = [
        migrations.AddField(
            model_name="hsheading",
            name="keywords_fa",
            field=models.CharField(blank=True, max_length=600, verbose_name="کلیدواژه‌های هم‌معنی (برای جست‌وجو؛ با «،» جدا کنید)"),
        ),
        migrations.RunPython(fill_hs, noop),
    ]
