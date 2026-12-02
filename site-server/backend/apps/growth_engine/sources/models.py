"""LeadSource: اطلاعاتِ یک سرنخ از کجا (و چطور) آمده است.

LeadSource: where (and how) a lead's information came from.

One row per discovery event. A lead found by a CSV import and later merged with a
manual entry has two sources; nothing is overwritten, both stay on record.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class SourceProvider(models.TextChoices):
    """گزینه‌های ثابتِ «SourceProvider»"""
    MANUAL = "manual", "ثبت دستی"
    WEBSITE_URL = "website_url", "آدرس وب‌سایت"
    INSTAGRAM_URL = "instagram_url", "پیج اینستاگرام"
    BUSINESS_NAME = "business_name", "نام کسب‌وکار"
    CSV_IMPORT = "csv_import", "فایل CSV"
    CONTACT_EXTRACTION = "contact_extraction", "استخراج از سایتِ خودِ کسب‌وکار"
    # M3: free discovery providers (see discovery/providers)
    OSM_OVERPASS = "osm_overpass", "نقشهٔ آزاد (OpenStreetMap)"
    BRAVE_SEARCH = "brave_search", "جست‌وجوی Brave (API)"
    GOOGLE_CSE = "google_cse", "جست‌وجوی گوگل (Programmable Search API)"
    # the customer finder (apps.growth_engine.crawler)
    CRAWL_OSM = "crawl_osm", "مشتری‌یاب ‹ نقشهٔ آزاد"
    CRAWL_SEARCH = "crawl_search", "مشتری‌یاب ‹ جست‌وجوی وب"
    CRAWL_DIRECTORY = "crawl_directory", "مشتری‌یاب ‹ فهرستِ عمومی"
    CRAWL_SITE = "crawl_site", "مشتری‌یاب ‹ سایتِ کسب‌وکار"
    CRAWL_INSTAGRAM = "crawl_instagram", "مشتری‌یاب ‹ اینستاگرام"
    CRAWL_NESHAN = "crawl_neshan", "مشتری‌یاب ‹ نشان"


class LeadSource(models.Model):
    """منبعِ پیدا شدنِ یک سرنخ (ارائه‌دهنده، شناسه/نشانیِ منبع، کارِ کشف، زمان).

    فیلدها: lead, provider, source_ref, source_url, discovered_at, job, created_by, raw_data.
    روابط: lead⇒growth_leads.Lead، job⇒growth_discovery.DiscoveryJob،
    created_by⇒settings.AUTH_USER_MODEL.
    ترتیبِ پیش‌فرض: ['discovered_at', 'id'].
    """
    lead = models.ForeignKey("growth_leads.Lead", on_delete=models.CASCADE, related_name="sources", verbose_name="لید")
    provider = models.CharField("روشِ کشف", max_length=24, choices=SourceProvider.choices)
    source_ref = models.CharField("مرجع", max_length=255, blank=True, help_text="manual / csv:<فایل>:<ردیف> / extract:<اجرا> / osm:<نوع/شناسه> / search:<ارائه‌دهنده>:<دامنه>")
    source_url = models.CharField("آدرسِ منبع", max_length=500, blank=True)
    discovered_at = models.DateTimeField("زمانِ کشف", default=timezone.now)
    job = models.ForeignKey(
        "growth_discovery.DiscoveryJob", null=True, blank=True, on_delete=models.SET_NULL, related_name="sources",
        verbose_name="کارِ کشف",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="ثبت‌کننده"
    )
    raw_data = models.JSONField("دادهٔ خامِ ورودی", default=dict, blank=True, help_text="همان چیزی که کاربر یا فایل داده، بدون دست‌کاری")

    class Meta:
        """تنظیماتِ جدولِ مدل (ترتیب، نام، ایندکس و ...)"""
        verbose_name = "منبعِ لید"
        verbose_name_plural = "منبع‌های لید"
        ordering = ["discovered_at", "id"]
        indexes = [
            models.Index(fields=["lead", "discovered_at"], name="gs_source_lead_idx"),
            models.Index(fields=["provider", "discovered_at"], name="gs_source_provider_idx"),
            models.Index(fields=["job"], name="gs_source_job_idx"),
        ]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.get_provider_display()} · {self.source_ref or '—'}"
