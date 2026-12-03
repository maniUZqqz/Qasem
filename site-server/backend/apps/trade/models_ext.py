"""مدل‌های افزودهٔ بخشِ تجارت (دورِ دوم): بازاریابی و منبع‌یابی، گمرک و هزینهٔ واقعی.

این فایل خلاصهٔ آن چیزی است که از مقایسه با `idea.md` (جدول‌های ERP و بخشِ «کمبودها») کم بود و در طراحیِ اول نیامده بود:

* `TradeFair` — نمایشگاهِ تجاری (برنامه‌ریزی، هزینهٔ غرفه، نتیجه)؛ طرف‌ها می‌توانند به نمایشگاهِ آشنایی وصل شوند (`Party.fair`).
* `Rfq` + `RfqOffer` — استعلام قیمت (کالا، کرایه، بیمه، ترخیص) و مقایسهٔ پیشنهادها به ریالِ هم‌پایه.
* `CustomsDeclaration` — اظهارنامه/کوتاژ، مسیرِ سبز/زرد/قرمز و حقوقِ پرداخت‌شده برای هر پرونده.
* `DealCost` — هزینهٔ پرونده (برآوردی یا واقعی) برای سنجشِ «برآورد در برابر واقعی».
* `PriceObservation` — قیمتِ دیده‌شده در بازار (رقیب، نمایشگاه، کاتالوگ).
* `TradeFlow` — آمارِ واردات/صادراتِ یک کشور به تفکیکِ کدِ HS و سال (دستی؛ منبعِ آن ثبت می‌شود).

همهٔ مبلغ‌ها `Decimal`‌اند و ریال واحدِ پایه است؛ هر ردیف به یک فروشگاه وصل است و دسترسی در لایهٔ API با `access.TRADE` سنجیده می‌شود.
"""
from __future__ import annotations

from decimal import Decimal

from django.db import models

from apps.common.models import TimeStampedModel

from .models_core import Deal, Party, Shipment, TradeProduct
from .models_ref import Country, Currency, Incoterm

ZERO = Decimal("0")


class TradeFair(TimeStampedModel):
    """نمایشگاهِ تجاری: تاریخ و محل، وضعیتِ شرکتِ ما، هزینهٔ غرفه و نتیجه؛ منبعِ مهمِ یافتنِ خریدار و تأمین‌کننده."""

    STATUSES = [("considering", "در نظر داریم"), ("registered", "ثبت‌نام شد"), ("attending", "شرکت می‌کنیم"), ("attended", "شرکت کردیم"), ("skipped", "شرکت نمی‌کنیم")]
    ROLES = [("visitor", "بازدیدکننده"), ("exhibitor", "غرفه‌دار")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_fairs")
    name_fa = models.CharField("نامِ نمایشگاه (فارسی)", max_length=200, blank=True)
    name_en = models.CharField("Fair name (English)", max_length=200, blank=True)
    country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    city = models.CharField("شهر", max_length=100, blank=True)
    venue = models.CharField("محلِ برگزاری", max_length=200, blank=True)
    start_on = models.DateField("شروع", null=True, blank=True)
    end_on = models.DateField("پایان", null=True, blank=True)
    sector = models.CharField("حوزه (مثلاً کشاورزی، ساختمان)", max_length=120, blank=True)
    website = models.CharField("وب‌سایت", max_length=200, blank=True)
    status = models.CharField("وضعیتِ ما", max_length=12, choices=STATUSES, default="considering")
    role = models.CharField("نقشِ ما", max_length=10, choices=ROLES, default="visitor")
    booth_no = models.CharField("شمارهٔ غرفه", max_length=30, blank=True)
    booth_cost = models.DecimalField("هزینهٔ غرفه/ثبت‌نام", max_digits=20, decimal_places=4, null=True, blank=True)
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    goals = models.TextField("هدف‌ها (چه می‌خواهیم از آن بگیریم)", blank=True)
    results = models.TextField("نتیجه (چند تماس، چه سرنخی، چه درسی)", blank=True)
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        """نزدیک‌ترین تاریخ بالاتر (بدونِ تاریخ آخر)."""

        verbose_name = "نمایشگاه"
        verbose_name_plural = "نمایشگاه‌ها"
        ordering = ["start_on", "-id"]

    def __str__(self):
        """نامِ فارسی یا انگلیسی."""
        return self.name_fa or self.name_en or f"نمایشگاه {self.pk}"


class Rfq(TimeStampedModel):
    """استعلامِ قیمت (RFQ): درخواستِ پیشنهاد از چند تأمین‌کننده/فورواردر/بیمه‌گر برای مقایسهٔ منصفانه؛ ممکن است به یک پرونده وصل باشد."""

    KINDS = [("goods", "کالا از تأمین‌کننده"), ("freight", "کرایهٔ حمل"), ("insurance", "بیمهٔ باربری"), ("clearance", "ترخیص و خدماتِ گمرکی"), ("inspection", "بازرسی"), ("other", "سایر")]
    STATUSES = [("draft", "پیش‌نویس"), ("sent", "فرستاده شد"), ("comparing", "در حالِ مقایسه"), ("decided", "تصمیم گرفته شد"), ("cancelled", "لغو")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_rfqs")
    deal = models.ForeignKey(Deal, null=True, blank=True, on_delete=models.SET_NULL, related_name="rfqs")
    number = models.CharField("شمارهٔ استعلام", max_length=30, blank=True)
    kind = models.CharField("نوع", max_length=12, choices=KINDS, default="goods")
    title = models.CharField("عنوان", max_length=200)
    description = models.TextField("شرح و مشخصاتِ درخواست", blank=True)
    product = models.ForeignKey(TradeProduct, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    qty = models.DecimalField("مقدار", max_digits=18, decimal_places=3, null=True, blank=True)
    unit = models.CharField("یکا", max_length=20, blank=True)
    incoterm = models.ForeignKey(Incoterm, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="اینکوترمزِ درخواستی")
    destination = models.CharField("مقصد/محلِ تحویل", max_length=200, blank=True)
    needed_by = models.DateField("نیاز تا", null=True, blank=True)
    sent_on = models.DateField("تاریخِ ارسالِ استعلام", null=True, blank=True)
    due_on = models.DateField("مهلتِ پاسخ", null=True, blank=True)
    status = models.CharField("وضعیت", max_length=10, choices=STATUSES, default="draft")
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        """تازه‌ترین بالا."""

        verbose_name = "استعلامِ قیمت"
        verbose_name_plural = "استعلام‌های قیمت"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        """شماره و عنوان."""
        return f"{self.number} {self.title}".strip()


class RfqOffer(TimeStampedModel):
    """پیشنهادِ یک طرف به یک استعلام: قیمتِ کل به ارزِ خودش، شرایط و هزینه‌های جاافتاده تا با بقیه هم‌پایه شود."""

    rfq = models.ForeignKey(Rfq, on_delete=models.CASCADE, related_name="offers")
    party = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="rfq_offers")
    party_name = models.CharField("نامِ پیشنهاددهنده (اگر در فهرستِ طرف‌ها نیست)", max_length=200, blank=True)
    total_price = models.DecimalField("قیمتِ کلِ پیشنهاد", max_digits=22, decimal_places=4)
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    rate_irr = models.DecimalField("نرخِ ریالی برای مقایسه (خالی = آخرین نرخِ ثبت‌شده)", max_digits=20, decimal_places=4, null=True, blank=True)
    extra_cost = models.DecimalField("هزینه‌های جاافتاده (به همان ارز) تا با بقیه هم‌پایه شود", max_digits=22, decimal_places=4, default=ZERO)
    incoterm = models.ForeignKey(Incoterm, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    lead_time_days = models.PositiveSmallIntegerField("مدتِ آماده‌سازی/حمل (روز)", null=True, blank=True)
    moq = models.DecimalField("حداقل سفارش", max_digits=18, decimal_places=3, null=True, blank=True)
    payment_terms = models.CharField("شرطِ پرداخت", max_length=200, blank=True)
    received_on = models.DateField("تاریخِ دریافتِ پیشنهاد", null=True, blank=True)
    valid_until = models.DateField("اعتبارِ پیشنهاد تا", null=True, blank=True)
    is_selected = models.BooleanField("انتخاب‌شده", default=False)
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        """قدیمی‌ترین اول."""

        verbose_name = "پیشنهادِ استعلام"
        verbose_name_plural = "پیشنهادهای استعلام"
        ordering = ["id"]

    def __str__(self):
        """نامِ پیشنهاددهنده."""
        return (self.party.display_name if self.party_id else self.party_name) or f"پیشنهاد {self.pk}"


class CustomsDeclaration(TimeStampedModel):
    """اظهارنامهٔ گمرکی (کوتاژ) یک پرونده: گمرک، رویه، مسیرِ ارزیابی، ارزشِ گمرکی و حقوقِ پرداخت‌شده؛ برای سنجشِ برآورد با واقعی."""

    LANES = [("green", "سبز"), ("yellow", "زرد"), ("red", "قرمز")]
    STATUSES = [("draft", "پیش‌نویس"), ("lodged", "ثبت‌شده در گمرک"), ("assessed", "ارزیابی شد"), ("released", "ترخیص/پروانه صادر شد"), ("exited", "از مرز خارج شد"), ("cancelled", "باطل")]
    PROCEDURES = [("import_final", "واردات قطعی"), ("export_final", "صادرات قطعی"), ("temporary_in", "ورودِ موقت"), ("temporary_out", "خروجِ موقت"), ("transit", "ترانزیت"),
                  ("re_export", "صادراتِ مجدد"), ("other", "سایر")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_declarations")
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="declarations")
    shipment = models.ForeignKey(Shipment, null=True, blank=True, on_delete=models.SET_NULL, related_name="declarations")
    declaration_no = models.CharField("شمارهٔ اظهارنامه", max_length=40, blank=True)
    cotage_no = models.CharField("کوتاژ", max_length=40, blank=True)
    cotage_date = models.DateField("تاریخِ کوتاژ", null=True, blank=True)
    customs_office = models.CharField("گمرک", max_length=120, blank=True)
    procedure = models.CharField("رویه", max_length=14, choices=PROCEDURES, default="import_final")
    broker = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="declarations")
    lane = models.CharField("مسیرِ ارزیابی", max_length=6, choices=LANES, blank=True)
    status = models.CharField("وضعیت", max_length=10, choices=STATUSES, default="draft")
    hs_code = models.CharField("کدِ تعرفهٔ اظهارشده", max_length=14, blank=True)
    foreign_value = models.DecimalField("ارزشِ کالا به ارزِ فاکتور", max_digits=22, decimal_places=4, null=True, blank=True)
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    customs_value_irr = models.DecimalField("ارزشِ گمرکی (ریال)", max_digits=24, decimal_places=0, default=ZERO)
    duty_irr = models.DecimalField("حقوقِ گمرکی (ریال)", max_digits=24, decimal_places=0, default=ZERO)
    commercial_profit_irr = models.DecimalField("سودِ بازرگانی (ریال)", max_digits=24, decimal_places=0, default=ZERO)
    vat_irr = models.DecimalField("ارزش‌افزوده (ریال)", max_digits=24, decimal_places=0, default=ZERO)
    other_charges_irr = models.DecimalField("عوارض و سایر (ریال)", max_digits=24, decimal_places=0, default=ZERO)
    lodged_on = models.DateField("تاریخِ ثبت", null=True, blank=True)
    released_on = models.DateField("تاریخِ ترخیص/پروانه", null=True, blank=True)
    exit_on = models.DateField("تاریخِ خروج از مرز (صادرات)", null=True, blank=True)
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        """تازه‌ترین بالا."""

        verbose_name = "اظهارنامهٔ گمرکی"
        verbose_name_plural = "اظهارنامه‌های گمرکی"
        ordering = ["-created_at", "-id"]

    @property
    def total_charges_irr(self) -> Decimal:
        """جمعِ حقوق و عوارضِ پرداخت‌شده (حقوقِ گمرکی + سودِ بازرگانی + ارزش‌افزوده + سایر)."""
        return (self.duty_irr or ZERO) + (self.commercial_profit_irr or ZERO) + (self.vat_irr or ZERO) + (self.other_charges_irr or ZERO)

    def __str__(self):
        """شمارهٔ اظهارنامه یا کوتاژ."""
        return self.declaration_no or self.cotage_no or f"اظهارنامه {self.pk}"


class DealCost(TimeStampedModel):
    """یک هزینهٔ پرونده (برآوردی یا واقعی) با دسته؛ مبلغِ ریالی هنگامِ ذخیره از نرخ محاسبه می‌شود."""

    CATEGORIES = [("goods", "بهای کالا"), ("freight", "کرایهٔ حمل بین‌المللی"), ("insurance", "بیمه"), ("duty", "حقوقِ گمرکی و سودِ بازرگانی"), ("vat", "ارزش‌افزوده"),
                  ("port", "بندری، انبار و دموراژ"), ("clearance", "ترخیص و حق‌العمل"), ("inspection", "بازرسی و استاندارد"), ("bank", "کارمزد بانکی و ارزی"),
                  ("inland", "حملِ داخلی"), ("packaging", "بسته‌بندی و بارگیری"), ("other", "سایر")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_costs")
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="costs")
    category = models.CharField("دسته", max_length=12, choices=CATEGORIES, default="other")
    title = models.CharField("شرح", max_length=200)
    amount = models.DecimalField("مبلغ", max_digits=22, decimal_places=4)
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    rate_irr = models.DecimalField("نرخِ ریالی (خالی = آخرین نرخِ ثبت‌شده)", max_digits=20, decimal_places=4, null=True, blank=True)
    amount_irr = models.DecimalField("مبلغِ ریالی (محاسبه‌شده)", max_digits=24, decimal_places=0, default=ZERO)
    rate_missing = models.BooleanField("نرخِ ریالی پیدا نشد", default=False)
    is_estimate = models.BooleanField("برآورد است (نه هزینهٔ واقعی)", default=False)
    party = models.ForeignKey(Party, null=True, blank=True, on_delete=models.SET_NULL, related_name="costs")
    paid_on = models.DateField("تاریخِ پرداخت", null=True, blank=True)
    reference = models.CharField("مرجع (شمارهٔ فاکتور/قبض)", max_length=100, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """به‌ترتیبِ دسته و ثبت."""

        verbose_name = "هزینهٔ پرونده"
        verbose_name_plural = "هزینه‌های پرونده"
        ordering = ["deal_id", "category", "id"]

    def __str__(self):
        """دسته و عنوان."""
        return f"{self.get_category_display()}: {self.title}"


class PriceObservation(TimeStampedModel):
    """قیمتی که در بازار دیده شده (رقیب، نمایشگاه، کاتالوگ، گفتهٔ خریدار) با شرطِ تحویل و تاریخ؛ برای قیمت‌گذاری و بازارشناسی."""

    SOURCES = [("web", "وب‌سایت/پلتفرم"), ("fair", "نمایشگاه"), ("buyer", "گفتهٔ خریدار"), ("catalog", "کاتالوگ/لیستِ قیمت"), ("stat", "آمارِ رسمی"), ("other", "سایر")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_prices")
    product = models.ForeignKey(TradeProduct, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    title = models.CharField("کالا/مشخصات", max_length=200)
    hs_code = models.CharField("کدِ HS", max_length=14, blank=True)
    country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="بازار (کشور)")
    competitor = models.CharField("رقیب/فروشنده", max_length=200, blank=True)
    price = models.DecimalField("قیمتِ هر یکا", max_digits=22, decimal_places=4)
    currency = models.ForeignKey(Currency, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    unit = models.CharField("یکا", max_length=20, blank=True)
    incoterm = models.ForeignKey(Incoterm, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    observed_on = models.DateField("تاریخِ مشاهده", null=True, blank=True)
    source_kind = models.CharField("نوعِ منبع", max_length=8, choices=SOURCES, default="other")
    source = models.CharField("منبع (نشانی یا شرح)", max_length=300, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """تازه‌ترین مشاهده بالا."""

        verbose_name = "قیمتِ دیده‌شده"
        verbose_name_plural = "قیمت‌های دیده‌شده"
        ordering = ["-observed_on", "-id"]


class TradeFlow(TimeStampedModel):
    """آمارِ تجارتِ یک کشور: مقدارِ واردات یا صادراتِ یک کدِ HS در یک سال (کل یا با یک شریکِ مشخص)؛ ورودیِ دستی با منبع."""

    FLOWS = [("import", "واردات"), ("export", "صادرات")]

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="trade_flows")
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name="+", verbose_name="کشورِ گزارش‌دهنده")
    partner = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="کشورِ شریک (خالی = جهان)")
    hs_code = models.CharField("کدِ HS (۲ تا ۶ رقم)", max_length=8)
    flow = models.CharField("جریان", max_length=6, choices=FLOWS, default="import")
    year = models.PositiveSmallIntegerField("سال (میلادی)")
    value_usd = models.DecimalField("ارزش (دلارِ آمریکا)", max_digits=24, decimal_places=2)
    quantity = models.DecimalField("مقدار", max_digits=24, decimal_places=3, null=True, blank=True)
    unit = models.CharField("یکای مقدار", max_length=20, blank=True)
    source = models.CharField("منبع (مثلاً Trade Map، UN Comtrade)", max_length=200, blank=True)
    source_url = models.CharField("نشانیِ منبع", max_length=300, blank=True)
    note = models.CharField("یادداشت", max_length=300, blank=True)

    class Meta:
        """سالِ جدیدتر بالاتر."""

        verbose_name = "آمارِ تجارت"
        verbose_name_plural = "آمارهای تجارت"
        ordering = ["country_id", "hs_code", "flow", "-year"]
