"""شکلِ ویدیوی سناریو (۹:۱۶، ۱:۱، ۱۶:۹): ردیف‌های موجود افقی می‌مانند، سناریوی تازه عمودی است (۴٫۵۳)."""
from django.db import migrations, models


class Migration(migrations.Migration):
    """افزودنِ ستونِ `aspect` به VideoScript با پیش‌فرضِ «۱۶:۹»؛ دادهٔ دیگری دست نمی‌خورد."""

    dependencies = [("content", "0020_objective_text")]

    operations = [
        migrations.AddField(
            model_name="videoscript", name="aspect",
            field=models.CharField(choices=[("9:16", "عمودی (ریلز و استوری)"), ("1:1", "مربع (پست)"), ("16:9", "افقی (یوتیوب و سایت)")], default="16:9", max_length=5),
        ),
    ]
