"""نامِ پیش‌فرضِ سایت و نویسندهٔ مقاله: NMarketing (پیش از این «آپ‌مارکت»). فقط مقدارِ پیش‌فرض و برچسبِ فیلدها؛ دادهٔ موجود دست نمی‌خورد."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0005_alter_seopage_locale"),
    ]

    operations = [
        migrations.AlterField(
            model_name="article",
            name="author",
            field=models.CharField(default="تیم NMarketing", max_length=120),
        ),
        migrations.AlterField(
            model_name="casestudy",
            name="solution",
            field=models.TextField(blank=True, verbose_name="کاری که NMarketing کرد"),
        ),
        migrations.AlterField(
            model_name="seorow",
            name="us",
            field=models.CharField(max_length=300, verbose_name="NMarketing"),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="name",
            field=models.CharField(default="NMarketing", max_length=80),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="name_en",
            field=models.CharField(default="NMarketing", max_length=80),
        ),
    ]
