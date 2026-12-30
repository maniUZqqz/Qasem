"""نامِ فارسیِ جدول‌ها در ادمین (فقط برچسب؛ هیچ تغییری در دیتابیس نیست)."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("motionlib", "0002_normalise_catalogue"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="assetjob",
            options={
                "ordering": ["-id"],
                "verbose_name": "کارِ ساختِ حرکت و مدل",
                "verbose_name_plural": "کارهای ساختِ حرکت و مدل",
            },
        ),
        migrations.AlterModelOptions(
            name="charactermodel",
            options={
                "ordering": ["kind", "name_fa"],
                "verbose_name": "مدلِ شخصیت",
                "verbose_name_plural": "مدل\u200cهای شخصیت",
            },
        ),
        migrations.AlterModelOptions(
            name="motionclip",
            options={
                "ordering": ["category", "name_fa"],
                "verbose_name": "کلیپِ حرکت",
                "verbose_name_plural": "کلیپ\u200cهای حرکت",
            },
        ),
        migrations.AlterModelOptions(
            name="motiontimeline",
            options={
                "ordering": ["-updated_at"],
                "verbose_name": "خطِ زمانِ حرکت",
                "verbose_name_plural": "خط\u200cهای زمانِ حرکت",
            },
        ),
    ]
