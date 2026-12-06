"""مهاجرتِ دیتابیسِ اپِ `stores` (0013_store_brand_name_fa.py) — نامِ فارسیِ برند (``Store.brand_name_fa``).

عملیات: AddField store.brand_name_fa + پرکردنِ اولیه (RunPython، فقط ردیف‌های خالی): فروشگاهی که نامش لاتین است و در لایهٔ تلفظِ
پروفایلش املای فارسیِ ساده‌ای برای همان نام ثبت شده، آن املا را به‌عنوانِ نامِ فارسی می‌گیرد. هیچ ردیفِ پُری عوض نمی‌شود؛ برگشت‌پذیر (بی‌اثر).
"""

from django.db import migrations, models


def backfill(apps, schema_editor):
    """نامِ فارسیِ برند را برای فروشگاه‌های لاتین‌نام از املای تلفظِ ساده پر می‌کند (فقط وقتی خالی است)."""
    from apps.stores.brand import _SIMPLE_FA, is_latin_name

    Store = apps.get_model("stores", "Store")
    Profile = apps.get_model("stores", "StoreProfile")
    for store in Store.objects.filter(brand_name_fa=""):
        if not is_latin_name(store.name):
            continue
        prof = Profile.objects.filter(store_id=store.pk).first()
        pron = (prof.pronunciations or {}) if prof is not None else {}
        for key, val in pron.items():
            val = str(val or "").strip()
            if str(key).strip().lower() == store.name.strip().lower() and _SIMPLE_FA.match(val):
                Store.objects.filter(pk=store.pk).update(brand_name_fa=val)
                break


class Migration(migrations.Migration):
    """مهاجرتِ جنگو: ستونِ ``brand_name_fa`` + پرکردنِ اولیه."""

    dependencies = [
        ("stores", "0012_storeprofile_telegram_bot_token"),
    ]

    operations = [
        migrations.AddField(
            model_name="store",
            name="brand_name_fa",
            field=models.CharField(
                blank=True,
                default="",
                help_text="مثلاً «اباوان» برای فروشگاهی که در سایت فقط ABAone لاتین دارد؛ در متن‌های فارسی و هشتگ‌ها همین می‌آید.",
                max_length=200,
                verbose_name="نامِ فارسیِ برند",
            ),
        ),
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
