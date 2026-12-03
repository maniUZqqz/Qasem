"""دادهٔ مرجعِ سراسریِ بخشِ تجارت (برای همهٔ فروشگاه‌ها یکسان؛ با seed پر می‌شود و از ادمین قابل‌ویرایش است).

مدل‌ها: Country (کشور)، Currency (ارز)، Incoterm (اینکوترمز ۲۰۲۰)، ContainerType (نوعِ کانتینر)، RegParam (پارامترِ مقرراتی با
منبع و تاریخِ آخرین بررسی)، HsSection / HsChapter / HsHeading (بخش/فصل/سرفصلِ چهاررقمیِ HS).
هیچ‌کدام وابسته به فروشگاه نیستند. اعدادِ مقرراتی (نرخ‌ها، مهلت‌ها) هرگز «حقیقتِ ثابت» در کد نیستند؛ در RegParam می‌نشینند
تا با تغییرِ بخشنامه‌ها از ادمین یا API عوض شوند و برچسبِ «آخرین بررسی» و «میزانِ اطمینان» داشته باشند.
"""
from __future__ import annotations

from django.db import models


class Country(models.Model):
    """کشور (کدِ ISO دوحرفی/سه‌حرفی، نامِ فارسی/انگلیسی، منطقه و ارزِ رایج).

    فقط مرجع است: هیچ برچسبِ «تحریم/ریسک» در آن نیست چون وضعیتِ تحریم‌ها مدام عوض می‌شود؛ برای آن به آموزشِ «ریسک و انطباق» و
    فهرست‌های رسمیِ روز مراجعه شود.
    """

    REGIONS = [
        ("IR", "ایران"), ("NEIGHBOR", "همسایگان"), ("GULF", "خلیج فارس و خاورمیانه"), ("CIS", "اوراسیا و آسیای میانه"),
        ("ASIA", "آسیا"), ("EUROPE", "اروپا"), ("AFRICA", "آفریقا"), ("AMERICAS", "قاره‌های آمریکا"), ("OCEANIA", "اقیانوسیه"),
    ]

    iso2 = models.CharField("کد دوحرفی", max_length=2, unique=True)
    iso3 = models.CharField("کد سه‌حرفی", max_length=3, unique=True)
    name_fa = models.CharField("نام فارسی", max_length=80)
    name_en = models.CharField("نام انگلیسی", max_length=80)
    region = models.CharField("منطقه", max_length=10, choices=REGIONS, default="ASIA")
    currency_code = models.CharField("ارزِ رایج", max_length=3, blank=True)
    note_fa = models.CharField("یادداشت", max_length=300, blank=True)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        """نامِ فارسی و ترتیبِ الفبایی (نامِ انگلیسی)."""

        verbose_name = "کشور"
        verbose_name_plural = "کشورها"
        ordering = ["name_en"]

    def __str__(self):
        """نامِ فارسیِ کشور با کدِ دوحرفی."""
        return f"{self.name_fa} ({self.iso2})"


class Currency(models.Model):
    """ارز (کدِ ISO 4217 سه‌حرفی، نام، نماد و تعدادِ اعشارِ نمایش). ریال (IRR) واحدِ پایهٔ همهٔ محاسبه‌هاست؛ تومان = ریال ÷ ۱۰."""

    code = models.CharField("کد", max_length=3, unique=True)
    name_fa = models.CharField("نام فارسی", max_length=60)
    name_en = models.CharField("نام انگلیسی", max_length=60)
    symbol = models.CharField("نماد", max_length=8, blank=True)
    decimals = models.PositiveSmallIntegerField("اعشار", default=2)
    sort = models.PositiveSmallIntegerField("ترتیب", default=100)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        """ترتیبِ نمایش: `sort` سپس کد."""

        verbose_name = "ارز"
        verbose_name_plural = "ارزها"
        ordering = ["sort", "code"]

    def __str__(self):
        """کدِ ارز و نامِ فارسی."""
        return f"{self.code} — {self.name_fa}"


class Incoterm(models.Model):
    """یکی از ۱۱ قاعدهٔ اینکوترمز ۲۰۲۰ (ICC): چه کسی چه چیزی را می‌پردازد و ریسک کجا منتقل می‌شود.

    `duties` یک دیکشنری است با کلیدِ وظیفه و مقدارِ «S» (فروشنده)، «B» (خریدار) یا «-» (موردی ندارد). `components` فهرستِ مؤلفه‌های
    هزینه‌ای است که قیمتِ فروشنده در این قاعده «شامل» می‌کند (برای ماشین‌حسابِ تبدیلِ قیمت): origin_inland، export_clearance،
    origin_port، freight، insurance، dest_port، dest_inland، unloading، import_duties.
    """

    MODES = [("any", "هر نوعِ حمل"), ("sea", "فقط دریایی/آبراهِ داخلی")]

    code = models.CharField("کد", max_length=3, unique=True)
    name_en = models.CharField("نام انگلیسی", max_length=60)
    name_fa = models.CharField("نام فارسی", max_length=80)
    mode = models.CharField("نوعِ حمل", max_length=4, choices=MODES, default="any")
    rank = models.PositiveSmallIntegerField("ترتیبِ مسئولیتِ فروشنده (۰ = کمترین)", default=0)
    summary_fa = models.TextField("خلاصه")
    risk_transfer_fa = models.CharField("انتقالِ ریسک", max_length=200)
    cost_transfer_fa = models.CharField("انتقالِ هزینه", max_length=200, blank=True)
    insurance_fa = models.CharField("بیمه", max_length=200, blank=True)
    duties = models.JSONField("مسئولیت‌ها", default=dict, blank=True)
    components = models.JSONField("مؤلفه‌های داخلِ قیمت", default=list, blank=True)
    advice_fa = models.TextField("توصیه برای تازه‌کار", blank=True)

    class Meta:
        """ترتیبِ نمایش بر پایهٔ `rank`."""

        verbose_name = "اینکوترمز"
        verbose_name_plural = "اینکوترمزها"
        ordering = ["rank", "code"]

    def __str__(self):
        """کدِ سه‌حرفی و نام."""
        return f"{self.code} — {self.name_fa}"


class ContainerType(models.Model):
    """نوعِ کانتینر یا واحدِ بارگیری با ابعادِ داخلی و ظرفیتِ تقریبی (منبعِ ثبت‌شده؛ ارقامِ هر کانتینر کمی فرق می‌کند)."""

    code = models.CharField("کد", max_length=12, unique=True)
    name_fa = models.CharField("نام", max_length=80)
    length_m = models.DecimalField("طولِ داخلی (متر)", max_digits=6, decimal_places=3)
    width_m = models.DecimalField("عرضِ داخلی (متر)", max_digits=6, decimal_places=3)
    height_m = models.DecimalField("ارتفاعِ داخلی (متر)", max_digits=6, decimal_places=3)
    volume_cbm = models.DecimalField("حجمِ تقریبی (مترمکعب)", max_digits=7, decimal_places=2)
    max_payload_kg = models.PositiveIntegerField("حداکثر بارِ خالص (کیلوگرم)")
    source = models.CharField("منبع", max_length=300, blank=True)
    note_fa = models.CharField("یادداشت", max_length=300, blank=True)
    sort = models.PositiveSmallIntegerField("ترتیب", default=100)

    class Meta:
        """ترتیبِ نمایش."""

        verbose_name = "نوعِ کانتینر"
        verbose_name_plural = "انواعِ کانتینر"
        ordering = ["sort", "code"]

    def __str__(self):
        """کدِ کانتینر و نام."""
        return f"{self.code} — {self.name_fa}"


class RegParam(models.Model):
    """پارامترِ مقرراتیِ قابل‌ویرایش (نرخِ ارزش‌افزوده، مهلت‌ها، پیش‌فرض‌ها) با منبع، تاریخِ آخرین بررسی و میزانِ اطمینان.

    قاعده: هیچ نرخ/مهلتِ مقرراتی در کد ثابت نیست؛ ماشین‌حساب‌ها این‌جا را می‌خوانند (`apps.trade.params`). `confidence`:
    official = متنِ رسمی دیده شد؛ secondary = فقط خبر/وبلاگ؛ guess = حدسِ ما، حتماً بررسی شود.
    """

    CONFIDENCE = [("official", "منبعِ رسمی"), ("secondary", "منبعِ ثانویه (خبر/راهنما)"), ("guess", "حدس؛ باید بررسی شود")]

    key = models.SlugField("کلید", max_length=60, unique=True)
    title_fa = models.CharField("عنوان", max_length=160)
    value_num = models.DecimalField("مقدارِ عددی", max_digits=18, decimal_places=6, null=True, blank=True)
    value_text = models.CharField("مقدارِ متنی", max_length=300, blank=True)
    unit = models.CharField("یکا", max_length=30, blank=True)
    source_title = models.CharField("عنوانِ منبع", max_length=200, blank=True)
    source_url = models.URLField("نشانیِ منبع", max_length=500, blank=True)
    last_checked = models.DateField("آخرین بررسی (میلادی)", null=True, blank=True)
    confidence = models.CharField("میزانِ اطمینان", max_length=10, choices=CONFIDENCE, default="guess")
    note_fa = models.TextField("توضیح", blank=True)
    volatile = models.BooleanField("مدام تغییر می‌کند", default=True)

    class Meta:
        """ترتیبِ الفبایی بر پایهٔ کلید."""

        verbose_name = "پارامترِ مقرراتی"
        verbose_name_plural = "پارامترهای مقرراتی"
        ordering = ["key"]

    def __str__(self):
        """کلید و عنوان."""
        return f"{self.key} — {self.title_fa}"


class HsSection(models.Model):
    """بخشِ HS (۲۱ بخش، با عددِ رومی). فهرستِ بالاترین سطحِ طبقه‌بندیِ کالا."""

    code = models.CharField("بخش (رومی)", max_length=6, unique=True)
    name_en = models.CharField("نامِ انگلیسی", max_length=400)
    name_fa = models.CharField("نامِ فارسی", max_length=400, blank=True)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)

    class Meta:
        """ترتیبِ نمایش: `order`."""

        verbose_name = "بخشِ HS"
        verbose_name_plural = "بخش‌های HS"
        ordering = ["order"]

    def __str__(self):
        """عددِ رومی و نامِ فارسی (یا انگلیسی)."""
        return f"بخش {self.code}: {self.name_fa or self.name_en}"


class HsChapter(models.Model):
    """فصلِ HS (کدِ دورقمی، ۹۶ فصل). متعلق به یک بخش."""

    code = models.CharField("کدِ فصل", max_length=2, unique=True)
    section = models.ForeignKey(HsSection, on_delete=models.CASCADE, related_name="chapters", verbose_name="بخش")
    name_en = models.CharField("نامِ انگلیسی", max_length=500)
    name_fa = models.CharField("نامِ فارسی", max_length=500, blank=True)

    class Meta:
        """ترتیبِ کدِ فصل."""

        verbose_name = "فصلِ HS"
        verbose_name_plural = "فصل‌های HS"
        ordering = ["code"]

    def __str__(self):
        """کدِ فصل و نام."""
        return f"{self.code} — {self.name_fa or self.name_en}"


class HsHeading(models.Model):
    """سرفصلِ چهاررقمیِ HS (۱۲۲۸ سرفصل در HS 2022) با نامِ فارسی (ترجمهٔ خلاصه) و کلیدواژه‌های هم‌معنی/نام‌های رایج برای جست‌وجو (مثلاً «اسپرینکلر» برای ۸۴۲۴)."""

    code = models.CharField("کدِ چهاررقمی", max_length=4, unique=True)
    chapter = models.ForeignKey(HsChapter, on_delete=models.CASCADE, related_name="headings", verbose_name="فصل")
    name_en = models.CharField("نامِ انگلیسی", max_length=900)
    name_fa = models.CharField("نامِ فارسی", max_length=900, blank=True)
    keywords_fa = models.CharField("کلیدواژه‌های هم‌معنی (برای جست‌وجو؛ با «،» جدا کنید)", max_length=600, blank=True)

    class Meta:
        """ترتیبِ کد."""

        verbose_name = "سرفصلِ HS"
        verbose_name_plural = "سرفصل‌های HS"
        ordering = ["code"]

    def __str__(self):
        """کد و نامِ فارسی (یا انگلیسی)."""
        return f"{self.code} — {self.name_fa or self.name_en}"
