"""مایگریشنِ Django «0010_processing_rules» از اپِ compute: «برنامهٔ زمانیِ پردازش».

  * جدولِ قاعده‌های زمانیِ پردازش (ProcessingRule) — برای هر فروشگاه (یا پیش‌فرضِ سراسری) و دستهٔ کار؛
  * ستونِ `released_at` روی کارِ پردازش (کارِ آزادشده از قاعده‌ها)؛
  * پیش‌فرضِ تنظیمِ «زمانِ دانلودها» از «همین الان» به «فقط دستی» (فقط برای ردیف‌های تازه؛ ردیفِ موجود دست نمی‌خورد)؛
  * داده: «راهِ میان‌بُر»ِ قدیمیِ بازهٔ ۰۴:۰۰-۰۴:۰۱ (که عاملِ گره برای «دانلودِ خودکار نشود» گذاشته بود) با حالتِ واقعیِ «فقط دستی»
    جایگزین می‌شود؛ هر تنظیمِ دیگرِ موجود (now یا بازهٔ واقعی) همان‌طور می‌ماند.
"""
import django.db.models.deletion
from django.db import migrations, models


def workaround_to_manual(apps, schema_editor):
    """ردیفِ تنظیماتِ موجود: حالتِ «بازه» با بازهٔ یک‌دقیقه‌ایِ ۰۴:۰۰-۰۴:۰۱ (میان‌بُرِ «فقط دستی») ⇒ حالتِ واقعیِ «manual». بقیه دست نمی‌خورد."""
    Settings = apps.get_model("compute", "ComputeSettings")
    Settings.objects.filter(download_mode="window", download_window="04:00-04:01").update(download_mode="manual")


class Migration(migrations.Migration):
    """افزودنِ ProcessingRule و ComputeJob.released_at؛ تغییرِ پیش‌فرضِ download_mode؛ جایگزینیِ میان‌بُرِ ۰۴:۰۰-۰۴:۰۱."""

    dependencies = [
        ("compute", "0009_nodeplatform"),
        ("stores", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="computejob",
            name="released_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="آزاد از برنامهٔ زمانی"),
        ),
        migrations.AlterField(
            model_name="computesettings",
            name="download_mode",
            field=models.CharField(default="manual", max_length=10, verbose_name="زمانِ دانلودها"),
        ),
        migrations.CreateModel(
            name="ProcessingRule",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("category", models.CharField(max_length=12, verbose_name="دستهٔ کار")),
                ("mode", models.CharField(default="now", max_length=16, verbose_name="زمانِ اجرا")),
                ("night_start", models.CharField(default="23:00", max_length=5, verbose_name="شروعِ شب (وقتِ تهران)")),
                ("night_end", models.CharField(default="07:00", max_length=5, verbose_name="پایانِ شب (وقتِ تهران)")),
                ("run_at", models.DateTimeField(blank=True, null=True, verbose_name="از چه لحظه‌ای")),
                ("starts_at", models.DateTimeField(blank=True, null=True, verbose_name="شروعِ شبِ مشخص")),
                ("ends_at", models.DateTimeField(blank=True, null=True, verbose_name="پایانِ شبِ مشخص")),
                ("after", models.CharField(default="nightly", max_length=10, verbose_name="پس از پایانِ آن شب")),
                ("updated_by", models.CharField(blank=True, max_length=150, verbose_name="آخرین ویرایش")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("store", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                                            related_name="processing_rules", to="stores.store", verbose_name="فروشگاه")),
            ],
            options={
                "verbose_name": "قاعدهٔ زمانیِ پردازش",
                "verbose_name_plural": "قاعده‌های زمانیِ پردازش",
                "ordering": ["category", "store_id"],
            },
        ),
        migrations.AddConstraint(
            model_name="processingrule",
            constraint=models.UniqueConstraint(condition=models.Q(("store__isnull", False)), fields=("store", "category"),
                                               name="compute_rule_store_category_uniq"),
        ),
        migrations.AddConstraint(
            model_name="processingrule",
            constraint=models.UniqueConstraint(condition=models.Q(("store__isnull", True)), fields=("category",),
                                               name="compute_rule_default_category_uniq"),
        ),
        migrations.RunPython(workaround_to_manual, migrations.RunPython.noop),
    ]
