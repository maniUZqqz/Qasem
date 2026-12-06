"""مدلِ «قاعدهٔ زمانیِ پردازش» (ProcessingRule): کارهای سنگین کِی اجازهٔ اجرا دارند.

هر ردیف می‌گوید «کارهای یک دسته (دانلود / رندر / متنِ هوشمند / صدا / ویدیو) چه موقع روی سرورِ پردازش اجرا شوند»:
همین الان، امشب، فردا شب، تاریخ و ساعتِ مشخص، هر شب بین دو ساعت، فقط وقتی سرورِ پردازش بیکار است، یا (برای دانلودها)
فقط دستی. همهٔ ساعت‌ها به وقتِ تهران‌اند.

دامنه (چندمستأجری): `store` خالی = قاعدهٔ پیش‌فرضِ همهٔ فروشگاه‌ها؛ `store` پر = بازنویسیِ همان فروشگاه. هیچ نامِ
ماشین یا فروشگاهِ خاصی در کد نیست. منطقِ ارزیابی در `rules.py` است؛ این فایل فقط جدولِ دیتابیس را تعریف می‌کند.
"""
# ── نقشهٔ فایل ──
# اجزای اصلی: ProcessingRule
# وابسته به: stores.Store
# توسط: compute.rules، compute.views_rules، compute.schedule، compute.services (claim)
# آزمون‌ها: compute.tests_rules
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver


class ProcessingRule(models.Model):
    """یک قاعدهٔ زمانیِ پردازش برای یک دسته از کارها (در یک فروشگاه، یا پیش‌فرضِ همه).

    فیلدها: store (خالی = پیش‌فرض)، category، mode، night_start/night_end (تعریفِ «شب» به وقتِ تهران)، run_at (برای
    «تاریخ و ساعتِ مشخص»)، starts_at/ends_at (شبِ مشخص‌شده برای «امشب/فردا شب»)، after (وقتی شبِ مشخص‌شده تمام شد چه شود)،
    updated_by و زمان‌ها. یکتایی: برای هر فروشگاه و دسته یک ردیف، و یک ردیفِ پیش‌فرض برای هر دسته.
    """

    store = models.ForeignKey("stores.Store", null=True, blank=True, on_delete=models.CASCADE,
                              related_name="processing_rules", verbose_name="فروشگاه")
    #: download | render | ai_text | voice | video (فهرست در rules.CATEGORIES)
    category = models.CharField("دستهٔ کار", max_length=12)
    #: now | tonight | tomorrow_night | at | nightly | idle | manual (فهرست در rules.MODES)
    mode = models.CharField("زمانِ اجرا", max_length=16, default="now")
    night_start = models.CharField("شروعِ شب (وقتِ تهران)", max_length=5, default="23:00")
    night_end = models.CharField("پایانِ شب (وقتِ تهران)", max_length=5, default="07:00")
    #: «تاریخ و ساعتِ مشخص»: از این لحظه به بعد کارها آزادند
    run_at = models.DateTimeField("از چه لحظه‌ای", null=True, blank=True)
    #: «امشب» و «فردا شب»: شبِ مشخص‌شده هنگامِ ذخیره (UTC) — پس از end دیگر معتبر نیست
    starts_at = models.DateTimeField("شروعِ شبِ مشخص", null=True, blank=True)
    ends_at = models.DateTimeField("پایانِ شبِ مشخص", null=True, blank=True)
    #: وقتی شبِ مشخص‌شده تمام شد: nightly (هر شب) | now (همیشه) | manual (فقط دستی؛ ویژهٔ دانلود)
    after = models.CharField("پس از پایانِ آن شب", max_length=10, default="nightly")
    updated_by = models.CharField("آخرین ویرایش", max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """تنظیماتِ Django: نامِ فارسی، ترتیب و یکتایی (برای هر فروشگاه+دسته یک ردیف؛ یک پیش‌فرض برای هر دسته)."""
        verbose_name = "قاعدهٔ زمانیِ پردازش"
        verbose_name_plural = "قاعده‌های زمانیِ پردازش"
        ordering = ["category", "store_id"]
        constraints = [
            models.UniqueConstraint(fields=["store", "category"], condition=models.Q(store__isnull=False),
                                    name="compute_rule_store_category_uniq"),
            models.UniqueConstraint(fields=["category"], condition=models.Q(store__isnull=True),
                                    name="compute_rule_default_category_uniq"),
        ]

    def __str__(self):
        """نمایشِ متنیِ شیء (ادمین/لاگ): «دسته — حالت (فروشگاه یا پیش‌فرض)»."""
        who = f"فروشگاهِ {self.store_id}" if self.store_id else "پیش‌فرض"
        return f"{self.category}: {self.mode} ({who})"


@receiver([post_save, post_delete], sender=ProcessingRule, dispatch_uid="compute.rules_cache_clear")
def _clear_rules_cache(sender, **_kwargs):
    """با هر ذخیره/حذفِ یک قاعده، حافظهٔ کوتاه‌مدتِ قاعده‌ها پاک می‌شود تا تغییر بی‌درنگ دیده شود (rules.clear_cache)."""
    from . import rules

    rules.clear_cache()
