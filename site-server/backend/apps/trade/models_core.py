"""مدل‌های اصلیِ بخشِ تجارت (واردات/صادرات)؛ همه به یک فروشگاه (`stores.Store`) وصل‌اند.

فهرست: تنظیمات (TradeSettings)، طرف‌های معامله (Party، PartyNote)، کالا (TradeProduct)، پروندهٔ معامله (Deal، DealLine، DealStage،
DealTask، DealDocument، DealEvent)، اسنادِ تولیدشده (GeneratedDocument)، محموله (Shipment، ShipmentContainer، ShipmentMilestone)،
پرداخت (Payment)، اعتبار اسنادی (LetterOfCredit، LcDocument)، تعهدِ ارزیِ صادرات (CurrencyCommitment، CommitmentSettlement)،
انطباق (ComplianceItem)، نرخِ ارز (ExchangeRate)، تعرفه (TariffEntry)، برآورد (CostEstimate)، بازارشناسی (MarketStudy)،
و دیدنِ هشدار (AlertAck).

مبلغ‌ها همه `Decimal`‌اند (هرگز float). ریال واحدِ پایه است. دسترسی در لایهٔ API با `apps.stores.access.TRADE` سنجیده می‌شود.
"""
from __future__ import annotations

import os
import uuid
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone
from django.utils.deconstruct import deconstructible

from apps.common.models import TimeStampedModel

from .models_ref import ContainerType, Country, Currency, HsHeading, Incoterm

DIRECTIONS = [("import", "واردات"), ("export", "صادرات")]
MODES = [("sea", "دریایی"), ("air", "هوایی"), ("road", "جاده‌ای"), ("rail", "ریلی"), ("multimodal", "ترکیبی"), ("courier", "پست/پیک")]
PAYMENT_METHODS = [
    ("advance", "پیش‌پرداخت (حواله بانکی)"), ("open_account", "حساب باز / نسیه"), ("collection_dp", "برات اسنادی: اسناد در برابر پرداخت (D/P)"),
    ("collection_da", "برات اسنادی: اسناد در برابر قبولی (D/A)"), ("lc_sight", "اعتبار اسنادی دیداری (L/C at sight)"),
    ("lc_usance", "اعتبار اسنادی مدت‌دار (usance)"), ("mixed", "ترکیبی (پیش‌پرداخت + باقی‌مانده)"),
]
DEAL_STATUSES = [("open", "باز"), ("on_hold", "متوقف"), ("done", "تمام‌شده"), ("cancelled", "لغوشده")]
STAGE_STATUSES = [("pending", "در انتظار"), ("active", "جاری"), ("done", "انجام‌شد"), ("blocked", "مسدود"), ("skipped", "ردشده")]
DOC_STATUSES = [("missing", "ندارم"), ("requested", "درخواست شد"), ("received", "دریافت شد"), ("verified", "کنترل و تأیید شد"),
                ("rejected", "ایراد دارد"), ("not_needed", "لازم نیست")]
DOC_OK = ("received", "verified", "not_needed")
FX_SUPPLIES = [("exchange_center", "مرکز مبادلهٔ ارز و طلا"), ("nima", "سامانهٔ نیما / بازارِ ثانویه"), ("exchange_house", "صرافی مجاز"), ("own_fx", "ارزِ خودِ شرکت (حسابِ ارزی)"),
               ("export_proceeds", "ارزِ حاصل از صادرات (رفعِ تعهد)"), ("barter", "تهاتر / بدونِ انتقالِ ارز"), ("other", "سایر / نامشخص")]


@deconstructible
class PrivateTradeStorage(FileSystemStorage):
    """مخزنِ خصوصیِ فایل‌های بخشِ تجارت (قراردادها، فاکتورها، کپیِ L/C، مشخصاتِ بانکی).

    فایل‌ها زیرِ `<NM_DATA_DIR>/trade_private/` می‌مانند، نه زیرِ MEDIA_ROOT؛ پس از `/media/…` قابلِ دانلود نیستند و در مخزنِ GitHub هم نمی‌روند
    (پوشهٔ data/ کنار گذاشته می‌شود). تنها راهِ دانلود API احرازشده است: `deals/<id>/documents/<id>/download/`. `url()` عمداً خالی است.
    """

    @property
    def base_location(self) -> str:
        """ریشهٔ خصوصی؛ هر بار از تنظیمات خوانده می‌شود تا آزمون‌ها بتوانند NM_DATA_DIR را عوض کنند."""
        return str(Path(settings.NM_DATA_DIR) / "trade_private")

    @property
    def location(self) -> str:
        """مسیرِ مطلقِ ریشهٔ خصوصی."""
        return os.path.abspath(self.base_location)

    def url(self, name):
        """نشانیِ عمومی ندارد (رشتهٔ خالی)؛ فایل فقط از راهِ API احرازشده داده می‌شود."""
        return ""


def trade_doc_path(instance, filename: str) -> str:
    """مسیرِ ذخیرهٔ فایلِ سند: سال/ماه/<uuid>.<پسوند>؛ نامِ اصلی در مسیر نمی‌آید تا حدس‌زدنی نباشد (نامِ اصلی در `original_name` ثبت می‌شود)."""
    ext = os.path.splitext(filename or "")[1].lower()
    ext = ext if ext[1:].isalnum() and len(ext) <= 8 else ""
    return f"{timezone.now():%Y/%m}/{uuid.uuid4().hex}{ext}"


class TradeSettings(TimeStampedModel):
    """تنظیماتِ تجارتِ هر فروشگاه: مشخصاتِ شرکت برای اسناد، پیش‌فرض‌ها، سررسیدِ کارتِ بازرگانی و نرخ‌های جایگزینِ مقرراتی."""

    store = models.OneToOneField("stores.Store", on_delete=models.CASCADE, related_name="trade_settings")
    legal_name_fa = models.CharField("نامِ شرکت (فارسی)", max_length=200, blank=True)
    legal_name_en = models.CharField("Company name (English)", max_length=200, blank=True)
    address_fa = models.CharField("نشانی (فارسی)", max_length=400, blank=True)
    address_en = models.CharField("Address (English)", max_length=400, blank=True)
    phone = models.CharField("تلفن", max_length=60, blank=True)
    email = models.EmailField("ایمیل", blank=True)
    website = models.CharField("وب‌سایت", max_length=200, blank=True)
    economic_code = models.CharField("کدِ اقتصادی", max_length=20, blank=True)
    national_id = models.CharField("شناسهٔ ملی / کدملی", max_length=20, blank=True)
    commercial_card_no = models.CharField("شمارهٔ کارتِ بازرگانی", max_length=40, blank=True)
    commercial_card_expiry = models.DateField("سررسیدِ کارتِ بازرگانی", null=True, blank=True)
    bank_details_en = models.TextField("مشخصاتِ حسابِ بانکی برای اسناد (انگلیسی: بانک، IBAN، SWIFT)", blank=True)
    default_currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    default_incoterm = models.ForeignKey(Incoterm, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    vat_pct = models.DecimalField("نرخِ ارزش‌افزوده (جایگزینِ پیش‌فرضِ سامانه)", max_digits=6, decimal_places=3, null=True, blank=True)
    doc_footer_en = models.CharField("پانویسِ اسناد (انگلیسی)", max_length=300, blank=True)
    doc_footer_fa = models.CharField("پانویسِ اسناد (فارسی)", max_length=300, blank=True)
    alert_days_ahead = models.PositiveSmallIntegerField("هشدار چند روز زودتر", default=7)
    rates_url = models.URLField("نشانیِ دریافتِ خودکارِ نرخ (اختیاری)", blank=True)
    rates_enabled = models.BooleanField("دریافتِ نرخ از نشانیِ بالا فعال باشد", default=False)

    class Meta:
        """نامِ فارسی."""

        verbose_name = "تنظیماتِ تجارت"
        verbose_name_plural = "تنظیماتِ تجارت"

    def __str__(self):
        """نامِ فروشگاه."""
        return f"تنظیماتِ تجارتِ {self.store}"


class Party(TimeStampedModel):
    """طرفِ معامله: تأمین‌کننده، خریدار، فورواردر، ترخیص‌کار، بانک، بازرس، بیمه‌گر و ...؛ با مرحلهٔ «سرنخ ⇐ مشتری» و وضعیتِ غربالگریِ انطباق."""

    KINDS = [
        ("supplier", "تأمین‌کننده / فروشنده"), ("buyer", "خریدار"), ("forwarder", "فورواردر / حمل‌کننده"), ("shipping_line", "خطِ کشتیرانی / ایرلاین"),
        ("customs_broker", "ترخیص‌کار (حق‌العمل‌کار)"), ("bank", "بانک / صرافی"), ("inspector", "شرکتِ بازرسی / آزمایشگاه"),
        ("insurer", "بیمه‌گر"), ("agent", "نماینده / واسطه"), ("other", "سایر"),
    ]
    STATUSES = [("prospect", "سرنخ (هنوز تماس نگرفته‌ایم)"), ("contacted", "تماس گرفته شد"), ("negotiating", "در مذاکره"), ("active", "طرفِ فعال"),
                ("inactive", "غیرفعال"), ("blocked", "مسدود (معامله نکنیم)")]
    SCREENING = [("unscreened", "غربالگری نشده"), ("clear", "غربالگری شد؛ مشکلی دیده نشد"), ("review", "نیازمندِ بررسیِ بیشتر"), ("blocked", "رد شد")]
    SOURCES = [("fair", "نمایشگاه"), ("registry", "ثبتِ رسمیِ شرکت‌ها / فهرستِ انجمن"), ("map", "نقشه و جست‌وجوی محلی"), ("website", "وب‌سایت / پلتفرمِ B2B"),
               ("inbound", "خودشان تماس گرفتند"), ("referral", "معرفی"), ("social", "شبکهٔ اجتماعی"), ("other", "سایر")]
    DOC_LANGS = [("fa", "فارسی"), ("en", "English"), ("bi", "دوزبانه")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_parties")
    kind = models.CharField("نوع", max_length=16, choices=KINDS, default="supplier")
    name_fa = models.CharField("نام (فارسی)", max_length=200, blank=True)
    name_en = models.CharField("Name (English)", max_length=200, blank=True)
    country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    city = models.CharField("شهر", max_length=100, blank=True)
    address = models.CharField("نشانی", max_length=400, blank=True)
    contact_person = models.CharField("شخصِ تماس", max_length=120, blank=True)
    email = models.EmailField("ایمیل", blank=True)
    phone = models.CharField("تلفن", max_length=60, blank=True)
    website = models.CharField("وب‌سایت", max_length=200, blank=True)
    tax_id = models.CharField("شناسهٔ مالیاتی / ثبتی", max_length=60, blank=True)
    status = models.CharField("وضعیت", max_length=12, choices=STATUSES, default="prospect")
    rating = models.PositiveSmallIntegerField("امتیاز (۱ تا ۵)", null=True, blank=True)
    screening_status = models.CharField("غربالگریِ انطباق", max_length=12, choices=SCREENING, default="unscreened")
    screening_note = models.CharField("یادداشتِ غربالگری (چه فهرست‌هایی، چه تاریخی)", max_length=300, blank=True)
    screened_at = models.DateField("تاریخِ غربالگری", null=True, blank=True)
    notes = models.TextField("یادداشت", blank=True)
    tags = models.JSONField("برچسب‌ها", default=list, blank=True)
    source = models.CharField("منبعِ آشنایی", max_length=10, choices=SOURCES, blank=True)
    fair = models.ForeignKey("trade.TradeFair", null=True, blank=True, on_delete=models.SET_NULL, related_name="parties", verbose_name="نمایشگاهِ آشنایی")
    preferred_lang = models.CharField("زبانِ پیش‌فرضِ اسناد", max_length=2, choices=DOC_LANGS, blank=True)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        """ترتیب: تازه‌ترین بالا."""

        verbose_name = "طرفِ معامله"
        verbose_name_plural = "طرف‌های معامله"
        ordering = ["-created_at"]

    def __str__(self):
        """نامِ فارسی یا انگلیسی."""
        return self.name_fa or self.name_en or f"طرف {self.pk}"

    @property
    def display_name(self) -> str:
        """نامِ قابلِ نمایش (فارسی، وگرنه انگلیسی)."""
        return self.name_fa or self.name_en or ""


class PartyNote(models.Model):
    """یادداشتِ ارتباط با یک طرف (تماس، ایمیل، جلسه، نمونه) و قدمِ بعدیِ او؛ پایهٔ پیگیریِ سرنخ‌ها."""

    KINDS = [("call", "تماس"), ("email", "ایمیل/پیام"), ("meeting", "جلسه/نمایشگاه"), ("sample", "نمونه/کاتالوگ"), ("quote", "قیمت‌دهی"), ("other", "سایر")]

    party = models.ForeignKey(Party, on_delete=models.CASCADE, related_name="log")
    kind = models.CharField("نوع", max_length=10, choices=KINDS, default="other")
    text = models.TextField("شرح")
    at = models.DateTimeField("زمان", default=timezone.now)
    next_action = models.CharField("قدمِ بعد", max_length=200, blank=True)
    next_action_on = models.DateField("تاریخِ قدمِ بعد", null=True, blank=True)
    done = models.BooleanField("قدمِ بعد انجام شد", default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        """تازه‌ترین بالا."""

        verbose_name = "یادداشتِ طرف"
        verbose_name_plural = "یادداشت‌های طرف‌ها"
        ordering = ["-at"]


class TradeProduct(TimeStampedModel):
    """کالای تجاری با کدِ HS، یکا، وزن/حجمِ هر واحد، برچسب‌های انطباق و هزینهٔ تمام‌شدهٔ کارخانه (برای قیمتِ صادراتی)."""

    TAGS = [
        ("standard_mandatory", "استانداردِ اجباری دارد"), ("health_permit", "مجوزِ بهداشتی/دارویی می‌خواهد"), ("quarantine_plant", "قرنطینهٔ گیاهی"),
        ("quarantine_animal", "قرنطینهٔ دامی"), ("dual_use", "دومنظوره/حساس (باید بررسی شود)"), ("hazardous", "کالای خطرناک (IMDG/ADR)"),
        ("license_required", "مجوزِ ویژه (وزارتخانه/سازمان)"), ("export_restricted", "محدودیتِ صادراتی"), ("perishable", "فسادپذیر"),
    ]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_products")
    catalog_product = models.ForeignKey("products.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    sku = models.CharField("کد کالا", max_length=60, blank=True)
    name_fa = models.CharField("نام (فارسی)", max_length=200, blank=True)
    name_en = models.CharField("Name (English)", max_length=200, blank=True)
    description_en = models.TextField("Description (English, for invoices)", blank=True)
    hs_code = models.CharField("کدِ HS (۴ تا ۱۲ رقم)", max_length=14, blank=True)
    heading = models.ForeignKey(HsHeading, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    unit = models.CharField("یکا", max_length=20, default="pcs")
    net_weight_kg = models.DecimalField("وزنِ خالصِ هر واحد (کیلوگرم)", max_digits=14, decimal_places=4, default=Decimal("0"))
    gross_weight_kg = models.DecimalField("وزنِ ناخالصِ هر واحد با بسته‌بندی (کیلوگرم)", max_digits=14, decimal_places=4, default=Decimal("0"))
    volume_cbm = models.DecimalField("حجمِ هر واحد با بسته‌بندی (مترمکعب)", max_digits=14, decimal_places=6, default=Decimal("0"))
    pack_qty = models.DecimalField("تعداد در هر بسته/کارتن", max_digits=14, decimal_places=3, default=Decimal("1"))
    origin_country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    cost_irr = models.DecimalField("هزینهٔ تمام‌شدهٔ کارخانه برای هر واحد (ریال)", max_digits=20, decimal_places=2, null=True, blank=True)
    list_price = models.DecimalField("قیمتِ فهرست برای هر واحد", max_digits=20, decimal_places=4, null=True, blank=True)
    price_currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    moq = models.DecimalField("حداقلِ سفارش", max_digits=14, decimal_places=3, null=True, blank=True)
    lead_time_days = models.PositiveSmallIntegerField("زمانِ تولید/تحویل (روز)", null=True, blank=True)
    compliance_tags = models.JSONField("برچسب‌های انطباق", default=list, blank=True)
    notes = models.TextField("یادداشت", blank=True)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        """تازه‌ترین بالا."""

        verbose_name = "کالای تجاری"
        verbose_name_plural = "کالاهای تجاری"
        ordering = ["-created_at"]

    def __str__(self):
        """نامِ کالا."""
        return self.name_fa or self.name_en or f"کالا {self.pk}"

    def save(self, *args, **kwargs):
        """هنگامِ ذخیره، سرفصلِ چهاررقمیِ HS را از روی `hs_code` خودکار وصل می‌کند (اگر در جدولِ HS باشد)."""
        digits = "".join(ch for ch in (self.hs_code or "") if ch.isdigit())
        if len(digits) >= 4:
            self.heading = HsHeading.objects.filter(code=digits[:4]).first()
        elif not digits:
            self.heading = None
        super().save(*args, **kwargs)


class Deal(TimeStampedModel):
    """پروندهٔ معامله (واردات یا صادرات) با ماشینِ مرحله؛ هستهٔ بخش. شماره: TRI/TRE-سالِ جلالی-چهاررقمی (یکتا در هر فروشگاه)."""

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_deals")
    number = models.CharField("شماره", max_length=24)
    direction = models.CharField("جهت", max_length=6, choices=DIRECTIONS)
    title = models.CharField("عنوان", max_length=200)
    party = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="deals")
    incoterm = models.ForeignKey(Incoterm, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    named_place = models.CharField("مکانِ نام‌برده در اینکوترمز (مثلاً Bandar Abbas port)", max_length=160, blank=True)
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    exchange_rate = models.DecimalField("نرخِ مرجع (ریال به ازای هر واحد ارز)", max_digits=20, decimal_places=4, null=True, blank=True)
    transport_mode = models.CharField("نوعِ حمل", max_length=10, choices=MODES, blank=True)
    origin_country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    destination_country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    port_loading = models.CharField("بندر/مرزِ بارگیری", max_length=120, blank=True)
    port_discharge = models.CharField("بندر/مرزِ تخلیه", max_length=120, blank=True)
    payment_method = models.CharField("روشِ پرداخت", max_length=14, choices=PAYMENT_METHODS, default="advance")
    advance_pct = models.DecimalField("درصدِ پیش‌پرداخت", max_digits=5, decimal_places=2, default=Decimal("0"))
    payment_terms_en = models.CharField("Payment terms (English)", max_length=300, blank=True)
    delivery_terms_en = models.CharField("Delivery / lead time (English)", max_length=200, blank=True)
    validity_days = models.PositiveSmallIntegerField("اعتبارِ پیش‌فاکتور (روز)", default=30)
    registration_no = models.CharField("کدِ ثبت سفارش (واردات)", max_length=30, blank=True)
    registration_expires_on = models.DateField("سررسیدِ ثبت سفارش", null=True, blank=True)
    fx_supply = models.CharField("محلِ تأمینِ ارز (راهنما؛ قاعده‌ها زود عوض می‌شود)", max_length=16, choices=FX_SUPPLIES, blank=True)
    bank = models.ForeignKey("trade.Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="bank_deals", verbose_name="بانکِ عامل")
    status = models.CharField("وضعیت", max_length=10, choices=DEAL_STATUSES, default="open")
    stage = models.CharField("مرحلهٔ جاری", max_length=30, blank=True)
    opened_on = models.DateField("تاریخِ گشودن", default=timezone.localdate)
    expected_close_on = models.DateField("پایانِ مورد انتظار", null=True, blank=True)
    goods_total = models.DecimalField("جمعِ کالا (به ارزِ پرونده)", max_digits=24, decimal_places=4, default=Decimal("0"))
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        """شمارهٔ پرونده در هر فروشگاه یکتاست؛ تازه‌ترین بالا."""

        verbose_name = "پروندهٔ معامله"
        verbose_name_plural = "پرونده‌های معامله"
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["store", "number"], name="trade_deal_number_uniq")]

    def __str__(self):
        """شماره و عنوان."""
        return f"{self.number} — {self.title}"

    def tags(self) -> set[str]:
        """برچسب‌های انطباقِ همهٔ کالاهای پرونده (برای شرطِ سندها و وظیفه‌ها)."""
        out: set[str] = set()
        for line in self.lines.select_related("product"):
            if line.product_id:
                out.update(line.product.compliance_tags or [])
        return out


class DealLine(models.Model):
    """سطرِ کالای یک پرونده: توضیح، HS، تعداد، قیمتِ واحد و وزن/حجم/بسته (برای پیش‌فاکتور، فاکتور و پکینگ‌لیست)."""

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="lines")
    order = models.PositiveSmallIntegerField("ردیف", default=0)
    product = models.ForeignKey(TradeProduct, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    description_fa = models.CharField("شرح (فارسی)", max_length=300, blank=True)
    description_en = models.CharField("Description (English)", max_length=300, blank=True)
    hs_code = models.CharField("کدِ HS", max_length=14, blank=True)
    qty = models.DecimalField("تعداد", max_digits=18, decimal_places=3, default=Decimal("1"))
    unit = models.CharField("یکا", max_length=20, default="pcs")
    unit_price = models.DecimalField("قیمتِ واحد (به ارزِ پرونده)", max_digits=20, decimal_places=4, default=Decimal("0"))
    net_weight_kg = models.DecimalField("وزنِ خالصِ کل (کیلوگرم)", max_digits=16, decimal_places=3, default=Decimal("0"))
    gross_weight_kg = models.DecimalField("وزنِ ناخالصِ کل (کیلوگرم)", max_digits=16, decimal_places=3, default=Decimal("0"))
    packages = models.PositiveIntegerField("تعدادِ بسته/کارتن", default=0)
    package_type = models.CharField("نوعِ بسته‌بندی", max_length=40, blank=True)
    volume_cbm = models.DecimalField("حجمِ کل (مترمکعب)", max_digits=14, decimal_places=4, default=Decimal("0"))
    origin_country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    remarks = models.CharField("ملاحظات", max_length=300, blank=True)

    class Meta:
        """ترتیبِ ردیف."""

        verbose_name = "سطرِ کالا"
        verbose_name_plural = "سطرهای کالا"
        ordering = ["order", "id"]

    @property
    def amount(self) -> Decimal:
        """مبلغِ سطر = تعداد × قیمتِ واحد (به ارزِ پرونده)."""
        return (self.qty or Decimal("0")) * (self.unit_price or Decimal("0"))


class DealStage(models.Model):
    """وضعیتِ یک مرحله در یک پرونده (در انتظار/جاری/انجام‌شد/مسدود/ردشده) با سررسید و دلیلِ انسداد."""

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="stages")
    key = models.CharField("کلیدِ مرحله", max_length=30)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    status = models.CharField("وضعیت", max_length=8, choices=STAGE_STATUSES, default="pending")
    due_on = models.DateField("سررسید", null=True, blank=True)
    started_at = models.DateTimeField("شروع", null=True, blank=True)
    done_at = models.DateTimeField("پایان", null=True, blank=True)
    blocked_reason = models.CharField("دلیلِ انسداد/ردشدن", max_length=300, blank=True)
    assignee = models.CharField("مسئول (نقش یا نام)", max_length=120, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """هر مرحله یک‌بار در هر پرونده؛ ترتیب."""

        verbose_name = "مرحلهٔ پرونده"
        verbose_name_plural = "مرحله‌های پرونده"
        ordering = ["order"]
        constraints = [models.UniqueConstraint(fields=["deal", "key"], name="trade_stage_uniq")]


class DealTask(models.Model):
    """کارِ یک مرحله («چه کاری، به دستِ چه کسی، تا کی»). `key` شناسهٔ قالب است تا ساختنِ دوباره تکراری نسازد."""

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="tasks")
    stage_key = models.CharField("مرحله", max_length=30)
    key = models.CharField("کلیدِ قالب", max_length=60, null=True, blank=True)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    title = models.CharField("کار", max_length=300)
    who = models.CharField("به دستِ چه کسی", max_length=120, blank=True)
    required = models.BooleanField("برای پایانِ مرحله لازم است", default=True)
    due_on = models.DateField("سررسید", null=True, blank=True)
    done = models.BooleanField("انجام شد", default=False)
    done_at = models.DateTimeField("زمانِ انجام", null=True, blank=True)
    done_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    help_key = models.CharField("کلیدِ راهنما", max_length=60, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """ترتیبِ مرحله و ردیف؛ کلیدِ قالب در هر پرونده یکتا (وقتی خالی نیست)."""

        verbose_name = "کارِ مرحله"
        verbose_name_plural = "کارهای مرحله"
        ordering = ["stage_key", "order", "id"]
        constraints = [models.UniqueConstraint(fields=["deal", "key"], name="trade_task_key_uniq")]


class DealDocument(models.Model):
    """سندِ لازم یا ثبت‌شدهٔ پرونده (پروفرما، بارنامه، گواهی مبدأ، ...) با وضعیتِ «ندارم/دریافت شد/تأیید شد» و فایلِ اختیاری."""

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="documents")
    stage_key = models.CharField("مرحله", max_length=30, blank=True)
    key = models.CharField("کلیدِ قالب", max_length=60, null=True, blank=True)
    kind = models.CharField("نوعِ سند", max_length=40)
    title = models.CharField("عنوان", max_length=200, blank=True)
    required = models.BooleanField("برای پایانِ مرحله لازم است", default=True)
    status = models.CharField("وضعیت", max_length=10, choices=DOC_STATUSES, default="missing")
    number = models.CharField("شماره", max_length=80, blank=True)
    issued_on = models.DateField("تاریخِ صدور", null=True, blank=True)
    expires_on = models.DateField("تاریخِ انقضا", null=True, blank=True)
    file = models.FileField("فایل", upload_to=trade_doc_path, storage=PrivateTradeStorage(), null=True, blank=True)
    original_name = models.CharField("نامِ اصلیِ فایلِ آپلودشده", max_length=200, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)
    help_key = models.CharField("کلیدِ راهنما", max_length=60, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """ترتیبِ مرحله."""

        verbose_name = "سندِ پرونده"
        verbose_name_plural = "سندهای پرونده"
        ordering = ["stage_key", "id"]
        constraints = [models.UniqueConstraint(fields=["deal", "key"], name="trade_doc_key_uniq")]


@receiver(post_delete, sender=DealDocument)
def drop_document_file(sender, instance, **kwargs):
    """با حذفِ سند (یا پرونده‌ای که سند را دارد) فایلِ خصوصیِ آن هم از دیسک پاک می‌شود تا فایلِ یتیم نماند."""
    if instance.file:
        try:
            instance.file.storage.delete(instance.file.name)
        except OSError:
            pass


class DealEvent(models.Model):
    """رویدادِ ثبت‌شده در تاریخچهٔ پرونده (ساخت، تغییرِ مرحله، انسداد، سند، پرداخت ...) برای ردگیری و اعتماد."""

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="events")
    at = models.DateTimeField(default=timezone.now)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    kind = models.CharField("نوع", max_length=30)
    text = models.CharField("شرح", max_length=500)
    data = models.JSONField(default=dict, blank=True)

    class Meta:
        """تازه‌ترین بالا."""

        verbose_name = "رویدادِ پرونده"
        verbose_name_plural = "رویدادهای پرونده"
        ordering = ["-at", "-id"]


class GeneratedDocument(models.Model):
    """سندِ تولیدشده (پیش‌فاکتور، فاکتورِ تجاری، پکینگ‌لیست، قیمت‌دهی) با شمارهٔ ترتیبی و «عکسِ لحظه‌ای» از داده‌ها تا چاپِ دوباره همان باشد."""

    KINDS = [("proforma", "پیش‌فاکتور / Proforma Invoice"), ("commercial_invoice", "فاکتورِ تجاری / Commercial Invoice"),
             ("packing_list", "فهرستِ بسته‌بندی / Packing List"), ("quote", "قیمت‌دهی / Quotation")]
    LANGS = [("fa", "فارسی"), ("en", "English"), ("bi", "دوزبانه")]

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="generated")
    kind = models.CharField("نوع", max_length=20, choices=KINDS)
    number = models.CharField("شماره", max_length=40)
    lang = models.CharField("زبان", max_length=2, choices=LANGS, default="bi")
    issued_on = models.DateField("تاریخِ صدور", default=timezone.localdate)
    valid_until = models.DateField("اعتبار تا", null=True, blank=True)
    snapshot = models.JSONField("دادهٔ لحظه‌ای", default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """شمارهٔ سند در هر پرونده یکتاست."""

        verbose_name = "سندِ تولیدشده"
        verbose_name_plural = "سندهای تولیدشده"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["deal", "number"], name="trade_gendoc_uniq")]


class Shipment(TimeStampedModel):
    """محمولهٔ یک پرونده: وسیله، شمارهٔ بارنامه/AWB/CMR، ETD/ETA و وضعیت؛ همراه با کانتینرها و نقطه‌های مسیر."""

    STATUSES = [("planned", "برنامه‌ریزی‌شده"), ("booked", "رزرو شد"), ("loaded", "بارگیری شد"), ("in_transit", "در راه"), ("arrived", "رسید به مقصد"),
                ("customs", "در گمرک"), ("cleared", "ترخیص شد"), ("delivered", "تحویل شد"), ("cancelled", "لغو")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_shipments")
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="shipments")
    number = models.CharField("شمارهٔ محموله", max_length=30, blank=True)
    mode = models.CharField("نوعِ حمل", max_length=10, choices=MODES, default="sea")
    carrier = models.CharField("حمل‌کننده / خط", max_length=120, blank=True)
    vessel = models.CharField("کشتی / پرواز / کامیون", max_length=120, blank=True)
    booking_no = models.CharField("شمارهٔ رزرو", max_length=60, blank=True)
    transport_doc_type = models.CharField("نوعِ سندِ حمل", max_length=10, default="bl", choices=[("bl", "B/L"), ("awb", "AWB"), ("cmr", "CMR"), ("rwb", "بارنامهٔ ریلی"), ("other", "سایر")])
    transport_doc_no = models.CharField("شمارهٔ بارنامه/AWB/CMR", max_length=60, blank=True)
    port_loading = models.CharField("بندر/مرزِ بارگیری", max_length=120, blank=True)
    port_discharge = models.CharField("بندر/مرزِ تخلیه", max_length=120, blank=True)
    etd = models.DateField("ETD (زمانِ حرکتِ برنامه‌ای)", null=True, blank=True)
    eta = models.DateField("ETA (زمانِ رسیدنِ برنامه‌ای)", null=True, blank=True)
    atd = models.DateField("ATD (حرکتِ واقعی)", null=True, blank=True)
    ata = models.DateField("ATA (رسیدنِ واقعی)", null=True, blank=True)
    status = models.CharField("وضعیت", max_length=12, choices=STATUSES, default="planned")
    packages = models.PositiveIntegerField("تعدادِ بسته", default=0)
    gross_weight_kg = models.DecimalField("وزنِ ناخالص (کیلوگرم)", max_digits=16, decimal_places=3, default=Decimal("0"))
    volume_cbm = models.DecimalField("حجم (مترمکعب)", max_digits=14, decimal_places=3, default=Decimal("0"))
    freight_amount = models.DecimalField("کرایهٔ حمل", max_digits=20, decimal_places=4, null=True, blank=True)
    freight_currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    tracking_url = models.CharField("نشانیِ ردیابی", max_length=300, blank=True)
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        """ترتیب: نزدیک‌ترین ETA بالاتر."""

        verbose_name = "محموله"
        verbose_name_plural = "محموله‌ها"
        ordering = ["eta", "-id"]


class ShipmentContainer(models.Model):
    """یک کانتینرِ محموله (نوع، شماره، پلمپ، وزن و تعدادِ بسته)."""

    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="containers")
    type = models.ForeignKey(ContainerType, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    number = models.CharField("شمارهٔ کانتینر", max_length=20, blank=True)
    seal_no = models.CharField("شمارهٔ پلمپ", max_length=30, blank=True)
    gross_weight_kg = models.DecimalField("وزنِ ناخالص", max_digits=14, decimal_places=3, default=Decimal("0"))
    packages = models.PositiveIntegerField("تعدادِ بسته", default=0)


class ShipmentMilestone(models.Model):
    """نقطهٔ مسیرِ محموله (رزرو، بارگیری، حرکت، رسیدن، ترخیص، تحویل) با زمانِ برنامه‌ای و واقعی."""

    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="milestones")
    key = models.CharField("کلید", max_length=30)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    label = models.CharField("عنوان", max_length=120)
    planned_on = models.DateField("برنامه", null=True, blank=True)
    actual_on = models.DateField("واقعی", null=True, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """ترتیبِ مسیر."""

        ordering = ["order", "id"]
        constraints = [models.UniqueConstraint(fields=["shipment", "key"], name="trade_milestone_uniq")]


class Payment(TimeStampedModel):
    """پرداخت یا دریافتِ یک پرونده (پیش‌پرداخت، باقی‌مانده، کرایه، حقوقِ گمرکی، کارمزد ...) به ارزِ خودش با سررسید و وضعیت."""

    KINDS = [("advance", "پیش‌پرداخت"), ("balance", "باقی‌مانده"), ("lc_payment", "پرداختِ اعتبار اسنادی"), ("collection", "وصولِ برات اسنادی"),
             ("freight", "کرایهٔ حمل"), ("insurance", "بیمه"), ("customs", "حقوقِ گمرکی و مالیات"), ("clearance", "ترخیص/بندر/انبار"),
             ("bank_fee", "کارمزدِ بانکی"), ("commission", "کمیسیون"), ("other", "سایر")]
    STATUSES = [("planned", "برنامه‌ریزی‌شده"), ("paid", "انجام‌شد"), ("cancelled", "لغو")]
    METHODS = [("transfer", "حوالهٔ بانکی"), ("lc", "اعتبار اسنادی"), ("collection", "برات اسنادی"), ("exchange_house", "صرافی"), ("cash", "نقد"), ("offset", "تهاتر"), ("other", "سایر")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_payments")
    deal = models.ForeignKey(Deal, null=True, blank=True, on_delete=models.CASCADE, related_name="payments")
    direction = models.CharField("جهت", max_length=3, choices=[("out", "پرداخت"), ("in", "دریافت")], default="out")
    kind = models.CharField("نوع", max_length=12, choices=KINDS, default="other")
    method = models.CharField("روش", max_length=14, choices=METHODS, default="transfer")
    amount = models.DecimalField("مبلغ", max_digits=24, decimal_places=4)
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    rate_irr = models.DecimalField("نرخِ ریالی هنگامِ پرداخت", max_digits=20, decimal_places=4, null=True, blank=True)
    due_on = models.DateField("سررسید", null=True, blank=True)
    paid_on = models.DateField("تاریخِ انجام", null=True, blank=True)
    status = models.CharField("وضعیت", max_length=10, choices=STATUSES, default="planned")
    party = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reference = models.CharField("شمارهٔ پیگیری/سوئیفت", max_length=80, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """سررسیدِ نزدیک‌تر بالاتر."""

        verbose_name = "پرداخت"
        verbose_name_plural = "پرداخت‌ها"
        ordering = ["due_on", "-id"]


class LetterOfCredit(TimeStampedModel):
    """اعتبار اسنادی (L/C) یک پرونده بر پایهٔ UCP 600: بانک‌ها، مبلغ و رواداری، تاریخ‌ها، شرط‌ها و وضعیت."""

    TYPES = [("sight", "دیداری (at sight)"), ("usance", "مدت‌دار (usance/deferred)"), ("confirmed", "تأییدشده (confirmed)"), ("transferable", "قابلِ انتقال"),
             ("back_to_back", "پشت‌به‌پشت"), ("red_clause", "شرطِ قرمز (پیش‌پرداخت)"), ("revolving", "گردان"), ("standby", "ضمانتی (standby)")]
    STATUSES = [("draft", "پیش‌نویس"), ("issued", "گشایش شد"), ("amended", "اصلاح شد"), ("presented", "اسناد ارائه شد"), ("accepted", "اسناد پذیرفته شد"),
                ("discrepant", "مغایرت دارد"), ("paid", "پرداخت شد"), ("expired", "منقضی شد"), ("closed", "بسته شد")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_lcs")
    deal = models.OneToOneField(Deal, on_delete=models.CASCADE, related_name="lc")
    lc_number = models.CharField("شمارهٔ اعتبار", max_length=60, blank=True)
    lc_type = models.CharField("نوع", max_length=14, choices=TYPES, default="sight")
    issuing_bank = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    advising_bank = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    confirming_bank = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    amount = models.DecimalField("مبلغ", max_digits=24, decimal_places=4, default=Decimal("0"))
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    tolerance_pct = models.DecimalField("رواداریِ مبلغ/مقدار (±٪)", max_digits=5, decimal_places=2, default=Decimal("0"))
    issue_date = models.DateField("تاریخِ گشایش", null=True, blank=True)
    expiry_date = models.DateField("تاریخِ انقضا", null=True, blank=True)
    expiry_place = models.CharField("محلِ انقضا (ارائهٔ اسناد)", max_length=120, blank=True)
    latest_shipment_date = models.DateField("آخرین مهلتِ بارگیری", null=True, blank=True)
    presentation_days = models.PositiveSmallIntegerField("مهلتِ ارائهٔ اسناد پس از بارگیری (روز)", default=21)
    usance_days = models.PositiveSmallIntegerField("روزهای مدت‌دار", default=0)
    partial_shipments = models.BooleanField("بارگیریِ جزئی مجاز", default=True)
    transhipment = models.BooleanField("انتقالِ میان‌راه مجاز", default=True)
    port_loading = models.CharField("بندرِ بارگیری", max_length=120, blank=True)
    port_discharge = models.CharField("بندرِ تخلیه", max_length=120, blank=True)
    goods_description = models.TextField("شرحِ کالا در اعتبار", blank=True)
    additional_conditions = models.TextField("شرط‌های اضافه (۴۷A)", blank=True)
    status = models.CharField("وضعیت", max_length=12, choices=STATUSES, default="draft")
    amendments = models.PositiveSmallIntegerField("تعدادِ اصلاح‌ها", default=0)
    rules = models.CharField("قواعد", max_length=20, default="UCP 600")

    class Meta:
        """نامِ فارسی."""

        verbose_name = "اعتبار اسنادی"
        verbose_name_plural = "اعتبارهای اسنادی"


class LcDocument(models.Model):
    """سندِ خواسته‌شده در اعتبار (فاکتور، بارنامه، بیمه‌نامه ...) با تعدادِ اصل/کپی، عبارتِ لازم و وضعیتِ آماده‌سازی."""

    STATUSES = [("pending", "در انتظار"), ("prepared", "آماده شد"), ("presented", "ارائه شد"), ("accepted", "پذیرفته شد"), ("discrepant", "مغایرت دارد")]

    lc = models.ForeignKey(LetterOfCredit, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField("نوعِ سند", max_length=40)
    originals = models.PositiveSmallIntegerField("تعدادِ اصل", default=1)
    copies = models.PositiveSmallIntegerField("تعدادِ کپی", default=0)
    wording = models.CharField("عبارتِ لازم", max_length=300, blank=True)
    status = models.CharField("وضعیت", max_length=10, choices=STATUSES, default="pending")
    discrepancy = models.CharField("شرحِ مغایرت", max_length=300, blank=True)

    class Meta:
        """ترتیبِ ثبت."""

        ordering = ["id"]


class CurrencyCommitment(TimeStampedModel):
    """تعهدِ ارزیِ صادرات (رفعِ تعهد): مبلغی که باید به چرخهٔ رسمیِ ارز برگردد، با سررسید و تسویه‌ها. مهلت و روش‌ها را بخشنامه‌ها عوض می‌کنند؛ این‌جا ثبت و پیگیری می‌شود."""

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_commitments")
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="commitments")
    declaration_no = models.CharField("شمارهٔ کوتاژ صادراتی", max_length=40, blank=True)
    declared_on = models.DateField("تاریخِ اظهار/صدور", null=True, blank=True)
    amount = models.DecimalField("مبلغِ تعهد", max_digits=24, decimal_places=4)
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    due_on = models.DateField("مهلتِ رفع تعهد", null=True, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """مهلتِ نزدیک‌تر بالاتر."""

        verbose_name = "تعهدِ ارزی"
        verbose_name_plural = "تعهدهای ارزی"
        ordering = ["due_on", "-id"]

    @property
    def settled_amount(self) -> Decimal:
        """جمعِ تسویه‌های ثبت‌شده."""
        return sum((s.amount for s in self.settlements.all()), Decimal("0"))

    @property
    def remaining(self) -> Decimal:
        """باقی‌ماندهٔ تعهد (هرگز منفی نمی‌شود)."""
        return max(self.amount - self.settled_amount, Decimal("0"))

    def state(self, today=None) -> str:
        """وضعیت: settled (تسویه‌شده) / overdue (گذشته از مهلت) / partial (بخشی تسویه) / open (باز)."""
        today = today or timezone.localdate()
        if self.remaining <= 0:
            return "settled"
        if self.due_on and self.due_on < today:
            return "overdue"
        return "partial" if self.settled_amount > 0 else "open"


class CommitmentSettlement(models.Model):
    """یک تسویه از تعهدِ ارزی (فروش ارز، مصرف برای واردات، واگذاری کوتاژ ...) با مبلغ، تاریخ و مرجع."""

    METHODS = [("sell_market", "فروش در بازار/سامانهٔ رسمیِ ارز"), ("sell_bank", "فروش به بانک یا صرافیِ مجاز"), ("own_import", "مصرف برای واردات خودمان"),
               ("assign_declaration", "واگذاریِ کوتاژ به واردکننده"), ("offset", "تهاتر / ارزِ دیگران بدون انتقالِ ارز"), ("deposit", "سپردهٔ ارزی نزدِ بانک"), ("other", "روشِ دیگر")]

    commitment = models.ForeignKey(CurrencyCommitment, on_delete=models.CASCADE, related_name="settlements")
    method = models.CharField("روش", max_length=20, choices=METHODS, default="sell_market")
    amount = models.DecimalField("مبلغ", max_digits=24, decimal_places=4)
    settled_on = models.DateField("تاریخ", default=timezone.localdate)
    reference = models.CharField("مرجع (کدِ رهگیری/سند)", max_length=80, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """ترتیبِ تاریخ."""

        ordering = ["settled_on", "id"]


class ComplianceItem(models.Model):
    """یک بندِ چک‌لیستِ انطباقِ پرونده (مجوز، استاندارد، قرنطینه، غربالگری، گواهی ...) با مرجع، وضعیت و اعتبار."""

    KINDS = [("registration", "ثبت‌ها و کارت"), ("license", "مجوز"), ("standard", "استاندارد"), ("health", "بهداشت/دارو"), ("quarantine", "قرنطینه"),
             ("customs", "گمرک"), ("screening", "غربالگریِ طرف‌ها و تحریم"), ("origin", "مبدأ"), ("inspection", "بازرسی"), ("currency", "ارز"), ("other", "سایر")]
    STATUSES = [("todo", "انجام نشده"), ("requested", "درخواست شد"), ("approved", "تأیید/دریافت شد"), ("rejected", "ردشد"), ("not_applicable", "مشمول نیست")]

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="compliance")
    key = models.CharField("کلیدِ قالب", max_length=60, null=True, blank=True)
    kind = models.CharField("نوع", max_length=14, choices=KINDS, default="other")
    title = models.CharField("عنوان", max_length=300)
    authority = models.CharField("مرجع", max_length=160, blank=True)
    required = models.BooleanField("الزامی", default=True)
    status = models.CharField("وضعیت", max_length=14, choices=STATUSES, default="todo")
    ref_no = models.CharField("شماره/کدِ رهگیری", max_length=80, blank=True)
    valid_until = models.DateField("اعتبار تا", null=True, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)
    help_key = models.CharField("کلیدِ راهنما", max_length=60, blank=True)

    class Meta:
        """ترتیبِ ثبت؛ کلیدِ قالب در هر پرونده یکتا."""

        verbose_name = "بندِ انطباق"
        verbose_name_plural = "بندهای انطباق"
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["deal", "key"], name="trade_compl_key_uniq")]


class ExchangeRate(models.Model):
    """نرخِ یک ارز (ریال به ازای هر واحد) با نوع، منبع و زمان. دستی یا از دریافتِ اختیاری؛ جدیدترین نرخِ هر نوع در محاسبه‌ها پیشنهاد می‌شود."""

    KINDS = [("free", "بازارِ آزاد"), ("exchange_center", "مرکزِ مبادلهٔ ارز و طلا / بازار ارز تجاری"), ("customs", "نرخِ مبنای گمرک"), ("bank", "نرخِ بانکی/حواله"),
             ("official", "نرخِ رسمیِ بانک مرکزی"), ("manual", "دستی")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_rates")
    currency = models.ForeignKey(Currency, on_delete=models.CASCADE, related_name="rates")
    kind = models.CharField("نوعِ نرخ", max_length=16, choices=KINDS, default="manual")
    rate_irr = models.DecimalField("ریال به ازای هر واحد", max_digits=22, decimal_places=4)
    as_of = models.DateTimeField("زمانِ نرخ", default=timezone.now)
    source = models.CharField("منبع", max_length=300, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        """جدیدترین نرخ بالا."""

        verbose_name = "نرخِ ارز"
        verbose_name_plural = "نرخ‌های ارز"
        ordering = ["-as_of", "-id"]


class TariffEntry(models.Model):
    """تعرفهٔ واردات/صادرات برای یک پیشوندِ HS (۴ تا ۱۰ رقم) که کاربر ثبت و بررسی کرده است: همیشه با منبع و تاریخِ آخرین بررسی.

    هیچ نرخی از پیش در سامانه نیست؛ نرخ‌های واقعی را باید از تعرفهٔ جاریِ گمرک/سامانهٔ جامع تجارت خواند و این‌جا ثبت کرد.
    `country` خالی = ایران (واردات). برای بازارِ مقصد (فقط اطلاع) کشورِ مقصد را بگذارید.
    """

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_tariffs")
    hs_prefix = models.CharField("پیشوندِ HS", max_length=12)
    country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    title_fa = models.CharField("شرح", max_length=200, blank=True)
    customs_duty_pct = models.DecimalField("حقوقِ گمرکی (٪)", max_digits=7, decimal_places=3, default=Decimal("0"))
    commercial_profit_pct = models.DecimalField("سود بازرگانی (٪)", max_digits=7, decimal_places=3, default=Decimal("0"))
    vat_pct = models.DecimalField("ارزش‌افزوده (٪؛ خالی = پیش‌فرض)", max_digits=6, decimal_places=3, null=True, blank=True)
    levies = models.JSONField("عوارضِ دیگر [{name, pct, base}]", default=list, blank=True)
    source = models.CharField("منبع", max_length=300, blank=True)
    last_checked = models.DateField("آخرین بررسی", null=True, blank=True)
    confidence = models.CharField("اطمینان", max_length=10, choices=[("official", "منبعِ رسمی"), ("secondary", "منبعِ ثانویه"), ("guess", "حدس")], default="guess")
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """هر پیشوند در هر کشور یک‌بار؛ بلندترین پیشوند اولویت دارد."""

        verbose_name = "ردیفِ تعرفه"
        verbose_name_plural = "ردیف‌های تعرفه"
        ordering = ["hs_prefix"]
        constraints = [models.UniqueConstraint(fields=["store", "hs_prefix", "country"], name="trade_tariff_uniq")]


class CostEstimate(models.Model):
    """برآوردِ ذخیره‌شده از ماشین‌حساب‌ها (بهای تمام‌شدهٔ واردات، قیمتِ صادراتی): ورودی و خروجیِ کامل برای مقایسه با واقعیت."""

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_estimates")
    deal = models.ForeignKey(Deal, null=True, blank=True, on_delete=models.SET_NULL, related_name="estimates")
    kind = models.CharField("نوع", max_length=12, choices=[("landed", "بهای تمام‌شدهٔ واردات"), ("export", "قیمتِ صادراتی"), ("convert", "تبدیلِ اینکوترمز")])
    title = models.CharField("عنوان", max_length=200)
    inputs = models.JSONField(default=dict)
    result = models.JSONField(default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """تازه‌ترین بالا."""

        ordering = ["-created_at", "-id"]


class MarketStudy(TimeStampedModel):
    """بازارشناسیِ یک کالا در یک کشور: امتیازِ ۱ تا ۵ برای هر معیار و نمرهٔ وزنی (۰ تا ۱۰۰) برای تصمیمِ «بازارِ هدف / زیرِ نظر / رد»."""

    DECISIONS = [("undecided", "تصمیم‌نگرفته"), ("target", "بازارِ هدف"), ("watch", "زیرِ نظر"), ("drop", "رد")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_markets")
    country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    product = models.ForeignKey(TradeProduct, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    hs_code = models.CharField("کدِ HS", max_length=14, blank=True)
    title = models.CharField("عنوان", max_length=200)
    scores = models.JSONField("امتیازها (۱ تا ۵)", default=dict, blank=True)
    total_score = models.DecimalField("نمرهٔ کل (۰ تا ۱۰۰)", max_digits=6, decimal_places=2, default=Decimal("0"))
    decision = models.CharField("تصمیم", max_length=10, choices=DECISIONS, default="undecided")
    competitors = models.TextField("رقبا و قیمتِ بازار", blank=True)
    entry_barriers = models.TextField("تعرفه، استاندارد و موانع", blank=True)
    sources = models.TextField("منبع‌ها (آدرس و تاریخ)", blank=True)
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        """بالاترین نمره اول."""

        verbose_name = "بازارشناسی"
        verbose_name_plural = "بازارشناسی‌ها"
        ordering = ["-total_score", "-id"]


class AlertAck(models.Model):
    """«دیدم» برای یک هشدارِ محاسبه‌شده (هر کاربر برای خودش)؛ تا تاریخِ `until` پنهان می‌ماند (خالی = تا وقتی دلیلِ هشدار عوض شود)."""

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    key = models.CharField("کلیدِ هشدار", max_length=120)
    until = models.DateField("پنهان تا", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """هر کاربر برای هر کلید یک ردیف."""

        constraints = [models.UniqueConstraint(fields=["store", "user", "key"], name="trade_alertack_uniq")]
