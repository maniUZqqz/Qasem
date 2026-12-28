"""دانشِ محصول (آنچه NM واقعاً ارائه می‌دهد، به زبانِ تیم) و نسخه‌های پیامِ نوشته‌شده با هوش
مصنوعی.

Product knowledge (what NM really offers, in the team's words) and the AI-written versions of outreach messages.

``KnowledgeItem`` is the ONLY thing the AI writer may talk about: it is written by people, editable in the panel, seeded
with statements taken from what the product and its public site actually say. A price is never invented: the price item
is empty until someone types the real number («قیمت را وارد کنید»).

``GeneratedMessage`` is one AI-written version of one outreach item's message: it records what it was grounded on, the
warnings the checks raised, and which model answered; a person approves or rejects it, and approving it only replaces the
item's TEXT (the item still needs its own send approval, and a changed text voids any earlier one).
"""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class KnowledgeItem(TimeStampedModel):
    """یک بندِ پایگاهِ دانشِ کسب‌وکار (بخش، عنوان، متن، نشانی، ترتیب) که در تولیدِ پیام به‌کار می‌رود.

    فیلدها: section, title, body, url, sort_order, is_active, product, seed_key, note, updated_by.
    روابط: updated_by⇒settings.AUTH_USER_MODEL.
    ترتیبِ پیش‌فرض: ['section', 'sort_order', 'id'].
    """
    class Section(models.TextChoices):
        """گزینه‌های ثابتِ «Section»"""
        FEATURE = "feature", "قابلیت"
        BENEFIT = "benefit", "مزیت"
        LIMITATION = "limitation", "محدودیت (صادقانه بگویید)"
        AUDIENCE = "audience", "مشتریِ مناسب"
        DEMO = "demo", "نمونه / دمو"
        OFFER = "offer", "پیشنهادِ فعلی"
        PRICE = "price", "قیمت"
        NOTE = "note", "نکتهٔ دیگر"

    section = models.CharField("بخش", max_length=12, choices=Section.choices)
    title = models.CharField("عنوان", max_length=200)
    body = models.TextField("متن", blank=True, help_text="آنچه نوشته می‌شود همان است که نویسندهٔ هوشمند می‌تواند به آن تکیه کند")
    url = models.CharField("نشانی (نمونه یا پیشنهاد)", max_length=500, blank=True)
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=100)
    is_active = models.BooleanField("فعال", default=True)
    product = models.CharField("محصول", max_length=20, default="nm", db_index=True, help_text="nm یا chagher (products.py): نویسنده فقط به دانشِ محصولِ همان کمپین تکیه می‌کند")
    seed_key = models.CharField("کلیدِ موردِ پیش‌فرض", max_length=60, null=True, blank=True, unique=True)
    note = models.CharField("یادداشتِ داخلی", max_length=400, blank=True, help_text="برای تیم؛ در پیام‌ها نمی‌آید")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="آخرین ویرایش"
    )

    class Meta:
        """تنظیماتِ جدولِ مدل (ترتیب، نام، ایندکس و ...)"""
        verbose_name = "موردِ دانشِ محصول"
        verbose_name_plural = "دانشِ محصول"
        ordering = ["section", "sort_order", "id"]
        indexes = [models.Index(fields=["is_active", "section", "sort_order"], name="gk_item_active_idx")]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.get_section_display()}: {self.title}"

    @property
    def needs_value(self) -> bool:
        """A price (or an offer) waiting for its real number: nothing is made up in its place."""
        return self.section == self.Section.PRICE and not (self.body or "").strip()


class LeadResearch(TimeStampedModel):
    """شناختِ یک کسب‌وکار پیش از پیام (برداشتِ مستند؛ ``services/research.py``). هر لید یکی."""

    lead = models.OneToOneField("growth_leads.Lead", on_delete=models.CASCADE, related_name="research", verbose_name="لید")
    data = models.JSONField("شناخت", default=dict, blank=True, help_text="{what, customers, needs:[{text, refs}], opener, unsure, facts}")
    facts_sha256 = models.CharField("اثرِ انگشتِ واقعیت‌ها", max_length=64, blank=True)
    route = models.JSONField("چه کسی نوشت", default=dict, blank=True)

    class Meta:
        """تنظیماتِ جدولِ مدل"""
        verbose_name = "شناختِ کسب‌وکار"
        verbose_name_plural = "شناختِ کسب‌وکارها"

    def __str__(self):
        """نمایشِ متنیِ شیء"""
        return f"شناختِ لیدِ {self.lead_id}"


class GeneratedMessage(models.Model):
    """یک پیامِ تولیدشده برای یک مورد (نسخه، وضعیت، موضوع، متن) و هشدارهای مانع‌شونده.

    فیلدها: item, version, status, instructions, subject, body, text, personalization_reason,
    evidence, warnings (+8).
    روابط: item⇒growth_outreach.OutreachItem، created_by⇒settings.AUTH_USER_MODEL،
    decided_by⇒settings.AUTH_USER_MODEL.
    ترتیبِ پیش‌فرض: ['-version'].
    """
    class Status(models.TextChoices):
        """گزینه‌های ثابتِ «Status»"""
        GENERATING = "generating", "در حال نوشتن"
        PROPOSED = "proposed", "پیشنهاد"
        APPROVED = "approved", "پذیرفته شد"
        SUPERSEDED = "superseded", "جایگزین شد"
        REJECTED = "rejected", "ردشد"
        FAILED = "failed", "ناموفق"

    item = models.ForeignKey("growth_outreach.OutreachItem", on_delete=models.CASCADE, related_name="versions", verbose_name="مورد")
    version = models.PositiveIntegerField("نسخه")
    status = models.CharField("وضعیت", max_length=12, choices=Status.choices, default=Status.GENERATING)
    instructions = models.CharField("راهنمای شما به نویسنده", max_length=500, blank=True)
    tone = models.CharField("لحن", max_length=12, blank=True, default="", help_text="کلیدِ writer.TONES؛ خالی = لحنِ خودِ کانال")
    language = models.CharField("زبان", max_length=2, default="fa", choices=[("fa", "فارسی"), ("en", "English")])
    subject = models.CharField("موضوع", max_length=300, blank=True)
    body = models.TextField("متنِ نوشته‌شده", blank=True, help_text="آنچه هوش مصنوعی نوشت (بدونِ امضا و جملهٔ لغو)")
    text = models.TextField("متنِ نهایی", blank=True, help_text="همان متن + امضای فرستنده + جملهٔ لغو؛ این متن جایگزینِ پیام می‌شود")
    personalization_reason = models.CharField("چرا این‌طور شخصی شد", max_length=500, blank=True)
    evidence = models.JSONField("مدارک", default=list, blank=True, help_text="[{ref, label, text}] از دانشِ محصول و اطلاعاتِ خودِ لید")
    warnings = models.JSONField("هشدارها", default=list, blank=True, help_text="[{code, text, blocking}]")
    route = models.JSONField("چه کسی نوشت", default=dict, blank=True, help_text="{via: local|metis, model, attempts}")
    error = models.CharField("خطا", max_length=600, blank=True)
    prompt_sha256 = models.CharField("sha256 پرامپت", max_length=64, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="درخواست‌کننده"
    )
    created_at = models.DateTimeField("زمان", auto_now_add=True)
    finished_at = models.DateTimeField("پایانِ نوشتن", null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="تصمیم‌گیرنده"
    )
    decided_at = models.DateTimeField("زمانِ تصمیم", null=True, blank=True)

    class Meta:
        """تنظیماتِ جدولِ مدل (ترتیب، نام، ایندکس و ...)"""
        verbose_name = "نسخهٔ نوشته‌شده با هوش مصنوعی"
        verbose_name_plural = "نسخه‌های نوشته‌شده با هوش مصنوعی"
        ordering = ["-version"]
        constraints = [models.UniqueConstraint(fields=["item", "version"], name="gk_version_unique")]
        indexes = [models.Index(fields=["item", "-version"], name="gk_version_item_idx")]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.item_id} v{self.version} {self.status}"

    @property
    def blocking_warnings(self) -> list[dict]:
        """ویژگیِ محاسبه‌شدهٔ «blocking warnings» (بدونِ پرانتز خوانده می‌شود)

        خروجی: list[dict].
        """
        return [w for w in (self.warnings or []) if w.get("blocking")]
