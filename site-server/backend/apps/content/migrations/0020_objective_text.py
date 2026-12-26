"""هدفِ کپشن و فیلم‌نامه متنِ آزاد شد: ایدهٔ بانک حالا خودِ نکته‌ها و منبعِ خبر را همراه دارد و در ۲۰۰ حرف جا نمی‌شود (۴٫۵۰)."""
from django.db import migrations, models


class Migration(migrations.Migration):
    """CharField(200) ⇒ TextField برای Caption.objective و VideoScript.objective؛ داده دست نمی‌خورد."""

    dependencies = [("content", "0019_directordraft")]

    operations = [
        migrations.AlterField(model_name="caption", name="objective", field=models.TextField(blank=True)),
        migrations.AlterField(model_name="videoscript", name="objective", field=models.TextField(blank=True)),
    ]
