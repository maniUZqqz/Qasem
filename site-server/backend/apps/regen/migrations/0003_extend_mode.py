"""گزینهٔ «درازتر کردنِ ویدیو» به حالت‌های نسخهٔ بازسازی اضافه شد (فقط فهرستِ گزینه‌ها؛ ستون عوض نمی‌شود)."""
from django.db import migrations, models


class Migration(migrations.Migration):
    """فقط choices ِ RegenVersion.mode."""

    dependencies = [("regen", "0002_regenversion_audio_regenversion_mode")]

    operations = [
        migrations.AlterField(
            model_name="regenversion",
            name="mode",
            field=models.CharField(
                choices=[
                    ("picture", "تصویرِ تازه (و اگر خواسته شد صدا)"),
                    ("audio", "فقط صدای بازه"),
                    ("cut", "حذفِ بازه (برش)"),
                    ("extend", "درازتر کردنِ ویدیو"),
                ],
                default="picture",
                max_length=8,
            ),
        ),
    ]
