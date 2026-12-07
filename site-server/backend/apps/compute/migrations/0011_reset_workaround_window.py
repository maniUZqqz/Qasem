"""مایگریشنِ Django «0011_reset_workaround_window» از اپِ compute: بازنشانیِ راهِ میان‌بُرِ قدیمیِ «بازهٔ ۰۴:۰۰-۰۴:۰۱».

چرا: عاملِ گرهٔ قدیمی «فقط دستی» را نمی‌شناخت و برای «دانلودِ خودکار نشود» بازهٔ یک‌دقیقه‌ایِ ۰۴:۰۰-۰۴:۰۱ در `ComputeSettings.download_window`
گذاشته می‌شد. مایگریشنِ `0010` فقط «حالت» را به `manual` برگرداند؛ خودِ بازه در تنظیمات ماند و آن‌گاه که کاربر در کارتِ دانلود «هر شب/امشب/فردا شب»
یا «فقط در بازهٔ شبانه» را انتخاب می‌کرد، همان بازهٔ یک‌دقیقه‌ای پیش‌پُر می‌شد (دانلودِ چندگیگابایتی در یک دقیقه هرگز تمام نمی‌شود).

چه می‌کند (فقط همین، هیچ تنظیمِ دیگری دست نمی‌خورد):
  * هر ردیفِ تنظیماتی که `download_window` دقیقاً «04:00-04:01» است ⇒ بازهٔ شبانهٔ عادی («02:00-07:00»، همان پیش‌فرضِ مدل و `schedule.DEFAULT_WINDOW`)؛
  * اگر آن ردیف هنوز حالتِ «بازه» (`window`) داشت (یعنی همان میان‌بُرِ «دستی»)، حالتش هم `manual` می‌شود تا معنایش («دانلودِ خودکار نشود») نماند و
    ناگهان یک بازهٔ پنج‌ساعته نشود.
برگشت‌پذیر نیست و لازم هم نیست (no-op در برگشت): بازهٔ ۰۴:۰۰-۰۴:۰۱ هیچ‌جا مقصدِ مفیدی نبود. بلوکِ ضربان برای عاملِ قدیمی همچنان خودش
`schedule.NEVER_WINDOW` را می‌فرستد (از تنظیماتِ ذخیره‌شده نمی‌خواند).
"""
from django.db import migrations

#: بازهٔ یک‌دقیقه‌ایِ میان‌بُر (همان `schedule.NEVER_WINDOW`؛ در مایگریشن ثابتِ جدا می‌ماند تا به کدِ آینده وابسته نباشد)
WORKAROUND_WINDOW = "04:00-04:01"
#: بازهٔ شبانهٔ عادیِ دانلود (پیش‌فرضِ `ComputeSettings.download_window`)
NORMAL_WINDOW = "02:00-07:00"


def reset_workaround_window(apps, schema_editor):
    """ردیف‌های تنظیماتِ دارای بازهٔ «04:00-04:01» را به بازهٔ شبانهٔ عادی برمی‌گرداند؛ اگر حالتشان «window» بود «manual» می‌شود.

    ورودی: apps (رجیستریِ تاریخیِ مدل‌ها)، schema_editor؛ خروجی: ندارد.
    اثر جانبی: به‌روزرسانیِ ComputeSettings (دو UPDATE)؛ ردیفِ بی‌ارتباط دست نمی‌خورد.
    """
    Settings = apps.get_model("compute", "ComputeSettings")
    Settings.objects.filter(download_window=WORKAROUND_WINDOW, download_mode="window").update(download_mode="manual")
    Settings.objects.filter(download_window=WORKAROUND_WINDOW).update(download_window=NORMAL_WINDOW)


class Migration(migrations.Migration):
    """بازنشانیِ بازهٔ میان‌بُرِ ۰۴:۰۰-۰۴:۰۱ در تنظیماتِ دانلود (فقط داده؛ ساختارِ جدول عوض نمی‌شود)."""

    dependencies = [("compute", "0010_processing_rules")]

    operations = [migrations.RunPython(reset_workaround_window, migrations.RunPython.noop)]
