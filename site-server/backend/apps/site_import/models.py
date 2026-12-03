"""مدل‌های «ورودِ فروشگاه از روی سایت»: ثبتِ هر ورود (SiteImport) و نگاشتِ «چیزِ سایت ⇐ چیزِ ساخته‌شده در NM» (SiteImportItem).

نگاشت همان چیزی است که اجرای دوباره را بی‌تکرار می‌کند: محصولی که پیش‌تر از همین نشانی ساخته شده به‌روز می‌شود، نه دوباره ساخته.
دادهٔ خامِ خزش در این جدول نیست (روی دیسک و زیرِ NM_DATA_DIR/site_crawls است).
"""
from __future__ import annotations

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedModel
from apps.stores import access
from apps.stores.models import Store


class SiteImportQuerySet(models.QuerySet):
    """پرس‌وجوهای SiteImport که «چه کسی چه می‌بیند» را از لایهٔ دسترسیِ فروشگاه (apps.stores.access) می‌گیرند، نه از مالکیتِ خام."""

    def start(self, user, **fields):
        """ورودِ تازه را به نامِ کاربرِ شروع‌کننده می‌سازد (نوشتن است، نه پرس‌وجو). خروجی: شیء SiteImport."""
        return self.create(owner=user, **fields)

    def started_by(self, user):
        """ورودهایی که همین کاربر شروع کرده (برای سقفِ «هر کاربر هم‌زمان یک ورودِ فعال»؛ مسئلهٔ دسترسی نیست). ورودی: user؛ خروجی: QuerySet."""
        return self.filter(owner=user)

    def visible_to(self, user):
        """ورودهایی که این کاربر حق دارد ببیند: همهٔ ورودهای فروشگاه‌هایی که مالک/عضوِ آن‌هاست (apps.stores.access.stores_for)،
        به‌علاوهٔ ورودهای بی‌فروشگاهِ خودش (ساختنِ فروشگاهِ تازه؛ هنوز هیچ فروشگاه و عضوی نیست). ورودی: user؛ خروجی: QuerySet."""
        return self.filter(Q(store__in=access.stores_for(user)) | Q(owner=user, store__isnull=True))


class SiteImport(TimeStampedModel):
    """یک ورودِ فروشگاه از روی یک سایت (نشانی، وضعیت، شمارنده‌ها، گزارشِ «چه نبود»).

    فیلدها: owner (شروع‌کننده)، store, url, host, state, languages, options, crawl_dir, stats, report, message.
    دیدنِ ورودها از راهِ ``SiteImport.objects.visible_to(user)`` است (اعضای فروشگاه هم می‌بینند)، نه با فیلترِ مستقیمِ owner.
    """

    class State(models.TextChoices):
        """مرحله‌های ورود"""
        PENDING = "PENDING", "در صف"
        CRAWLING = "CRAWLING", "در حالِ خواندنِ سایت"
        BUILDING = "BUILDING", "در حالِ ساختنِ فروشگاه"
        DONE = "DONE", "انجام شد"
        FAILED = "FAILED", "ناموفق"

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="site_imports")
    store = models.ForeignKey(Store, on_delete=models.SET_NULL, null=True, blank=True, related_name="site_imports")
    url = models.URLField(max_length=500)
    host = models.CharField(max_length=200, db_index=True)
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING)
    languages = models.JSONField(default=list, blank=True)
    #: {max_pages, delay, download_images, brief: {...}, name}
    options = models.JSONField(default=dict, blank=True)
    crawl_dir = models.CharField(max_length=500, blank=True)
    #: {categories, products, variants, images, ...} پس از ساخت
    stats = models.JSONField(default=dict, blank=True)
    #: {missing: [...], warnings: [...], site: {...خلاصه}}
    report = models.JSONField(default=dict, blank=True)
    message = models.CharField(max_length=300, blank=True)

    objects = SiteImportQuerySet.as_manager()

    class Meta:
        """تنظیماتِ جدولِ مدل"""
        verbose_name = "ورودِ فروشگاه از سایت"
        verbose_name_plural = "ورودهای فروشگاه از سایت"
        ordering = ["-created_at"]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.host} ({self.get_state_display()})"


class SiteImportItem(models.Model):
    """نگاشتِ یک چیزِ سایت (دسته/محصول) به ردیفِ ساخته‌شده در NM؛ کلیدِ یکتا: (فروشگاه، نوع، نشانیِ سایت)."""

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="site_import_items")
    kind = models.CharField(max_length=12)                  # category | product
    source_url = models.CharField(max_length=600)
    object_id = models.PositiveIntegerField()
    #: اثرانگشتِ محتوا؛ اگر عوض نشده باشد ردیف دوباره نوشته نمی‌شود
    fingerprint = models.CharField(max_length=40, blank=True)
    #: واقعیتِ اضافهٔ همان چیز؛ برای دسته: {families، variants} = شمارِ واقعیِ سایت، imported = چندتایش در NM آمد، site_name
    #: (ورودِ سبک فقط محصولِ مهم را می‌آورد؛ آمارِ پوستر/کپشن از همین شمارِ واقعیِ سایت می‌آید)
    data = models.JSONField(default=dict, blank=True)
    site_import = models.ForeignKey(SiteImport, on_delete=models.SET_NULL, null=True, blank=True, related_name="items")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """تنظیماتِ جدولِ مدل"""
        constraints = [models.UniqueConstraint(fields=["store", "kind", "source_url"], name="siteimport_item_once")]
        indexes = [models.Index(fields=["store", "kind"])]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.kind}:{self.object_id} ⇐ {self.source_url}"
