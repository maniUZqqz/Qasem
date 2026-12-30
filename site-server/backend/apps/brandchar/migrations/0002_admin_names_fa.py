"""نامِ فارسیِ جدول‌ها در ادمین (فقط برچسب؛ هیچ تغییری در دیتابیس نیست)."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("brandchar", "0001_initial"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="usageevent",
            options={
                "ordering": ["-created_at", "-id"],
                "verbose_name": "استفاده از شخصیت",
                "verbose_name_plural": "استفاده\u200cهای شخصیت",
            },
        ),
    ]
