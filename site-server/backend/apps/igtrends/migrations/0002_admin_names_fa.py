"""نامِ فارسیِ جدول‌ها در ادمین (فقط برچسب؛ هیچ تغییری در دیتابیس نیست)."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("igtrends", "0001_initial"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="igaccount",
            options={
                "ordering": ["username"],
                "verbose_name": "صفحهٔ اینستاگرام",
                "verbose_name_plural": "صفحه\u200cهای اینستاگرام",
            },
        ),
        migrations.AlterModelOptions(
            name="igaudio",
            options={
                "ordering": ["-score", "title"],
                "verbose_name": "صدای ترند",
                "verbose_name_plural": "صداهای ترند",
            },
        ),
        migrations.AlterModelOptions(
            name="ighashtag",
            options={
                "ordering": ["-score", "tag"],
                "verbose_name": "هشتگ",
                "verbose_name_plural": "هشتگ\u200cها",
            },
        ),
        migrations.AlterModelOptions(
            name="igpost",
            options={
                "ordering": ["-taken_at"],
                "verbose_name": "پستِ اینستاگرام",
                "verbose_name_plural": "پست\u200cهای اینستاگرام",
            },
        ),
        migrations.AlterModelOptions(
            name="igscanrun",
            options={
                "ordering": ["-created_at"],
                "verbose_name": "دورِ جمع\u200cآوری",
                "verbose_name_plural": "دورهای جمع\u200cآوری",
            },
        ),
        migrations.AlterModelOptions(
            name="igseed",
            options={
                "ordering": ["kind", "value"],
                "verbose_name": "نقطهٔ شروعِ جست\u200cوجو",
                "verbose_name_plural": "نقطه\u200cهای شروعِ جست\u200cوجو",
            },
        ),
        migrations.AlterModelOptions(
            name="igstoreconfig",
            options={
                "verbose_name": "تنظیمِ ترندِ فروشگاه",
                "verbose_name_plural": "تنظیم\u200cهای ترندِ فروشگاه",
            },
        ),
        migrations.AlterModelOptions(
            name="igtrendcluster",
            options={
                "ordering": ["-score", "label"],
                "verbose_name": "ترند",
                "verbose_name_plural": "ترندها",
            },
        ),
    ]
