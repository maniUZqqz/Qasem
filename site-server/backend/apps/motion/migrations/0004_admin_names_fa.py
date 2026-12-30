"""نامِ فارسیِ جدول‌ها در ادمین (فقط برچسب؛ هیچ تغییری در دیتابیس نیست)."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("motion", "0003_custom_styles"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="motionasset",
            options={
                "ordering": ["-created_at"],
                "verbose_name": "تصویرِ موشن",
                "verbose_name_plural": "تصویرهای موشن",
            },
        ),
        migrations.AlterModelOptions(
            name="motionrender",
            options={
                "ordering": ["-created_at"],
                "verbose_name": "فیلمِ موشن",
                "verbose_name_plural": "فیلم\u200cهای موشن",
            },
        ),
    ]
