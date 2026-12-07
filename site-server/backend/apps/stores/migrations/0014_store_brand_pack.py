"""مهاجرتِ دیتابیسِ اپِ `stores` (0014_store_brand_pack.py) — «بستهٔ برند» (``Store.brand_pack``).

چرا: چند جای کد (نمونهٔ آمادهٔ استودیوی طراحی، واقعیت‌های شخصیتِ برند، جمله‌های ماسکوت، صفحهٔ خودِ فروشگاه در ترندیاب، قاعدهٔ شعار در کپشن) رفتارِ ویژه‌ای
برای یک فروشگاهِ مشخص داشتند که با «نامِ فروشگاه شامل چغر باشد» تشخیص داده می‌شد. حالا این یک تنظیمِ ذخیره‌شده است و هیچ کدی نامِ فروشگاه نمی‌خواند.

عملیات: AddField store.brand_pack + یک‌بار پرکردن (RunPython): فروشگاهی که نامش شامل «چغر» (یا chagher) است و تنظیمش خالی است ⇒ «chagher»
(همان رفتارِ پیشین برای نصبِ موجود؛ فروشگاهِ تازه از این به بعد بدونِ ادمین چنین رفتاری نمی‌گیرد). برگشت‌پذیر؛ برگشتِ داده بی‌اثر است.
"""

from django.db import migrations, models


def seed_pack(apps, schema_editor):
    """فروشگاه‌های موجودی که نامشان «چغر»/chagher دارد بستهٔ «chagher» می‌گیرند (فقط وقتی تنظیمشان خالی است).

    ورودی: apps (رجیستریِ تاریخیِ مدل‌ها)، schema_editor؛ اثر جانبی: چند UPDATE روی stores_store.
    """
    Store = apps.get_model("stores", "Store")
    for store in Store.objects.filter(brand_pack=""):
        name = (store.name or "").lower()
        if "چغر" in name or "chagher" in name:
            Store.objects.filter(pk=store.pk).update(brand_pack="chagher")


class Migration(migrations.Migration):
    """مهاجرتِ جنگو: ستونِ ``brand_pack`` + پرکردنِ اولیه برای نصبِ موجود."""

    dependencies = [
        ("stores", "0013_store_brand_name_fa"),
    ]

    operations = [
        migrations.AddField(
            model_name="store",
            name="brand_pack",
            field=models.CharField(
                blank=True,
                default="",
                help_text="کلیدِ بستهٔ آمادهٔ برند (مثلاً chagher)؛ خالی = هیچ. فقط کارکنان.",
                max_length=40,
                verbose_name="بستهٔ برند",
            ),
        ),
        migrations.RunPython(seed_pack, migrations.RunPython.noop),
    ]
