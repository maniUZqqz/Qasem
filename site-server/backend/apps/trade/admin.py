"""ادمینِ فارسیِ بخشِ تجارت: دادهٔ مرجع، آموزش (قابل‌ویرایش)، و نمای فقط‌خواندنیِ پرونده‌ها برای پشتیبانی.

محتوای آموزشی و پارامترهای مقرراتی (نرخ‌ها، مهلت‌ها) را مدیر از این‌جا اصلاح می‌کند؛ هر بار که قاعده‌ای تغییر کرد، «آخرین بررسی» و «منبع»
را هم به‌روز کنید تا هشدارِ «کهنه‌شدن» درست کار کند.
"""
from django import forms
from django.contrib import admin
from django.db import models as dj_models


class LtrJsonMixin:
    """پایهٔ مشترکِ ادمین‌های trade: فیلدِ JSON چپ‌به‌راست و تک‌فاصله نمایش داده می‌شود و منوی گزینه‌ها پهنای کافی دارد.

    در صفحهٔ راست‌به‌چپِ ادمین، textareaِ JSON (مسئولیت‌ها، مؤلفه‌ها، نکته‌های کلیدی ...) کروشه و ویرگول را جابه‌جا نشان می‌داد؛ این‌جا جهتِ پایه LTR
    است (متنِ فارسیِ داخلِ رشته‌ها همچنان درست نمایش داده می‌شود). منوی گزینه‌ای (مثلاً «نوعِ حمل» اینکوترمز) کمینهٔ پهنا و ارتفاعِ کافی دارد تا بریده نشود.
    """

    formfield_overrides = {
        dj_models.JSONField: {"widget": forms.Textarea(attrs={"dir": "ltr", "rows": 8, "cols": 90, "style": "direction:ltr;text-align:left;font-family:monospace;"})},
    }

    #: استایلِ منوی گزینه‌ای: پهنای کافی و ارتفاعِ خودکار (در پوستهٔ ادمین ارتفاعِ ۳۰ پیکسلی متنِ وزیرمتن را از بالا و پایین می‌برید)
    SELECT_STYLE = "min-width:22em;height:auto;min-height:2.8em;line-height:1.7;padding-top:.45em;padding-bottom:.45em;"

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        """منوی گزینه‌ها (انتخابی) با پهنا و ارتفاعِ کافی تا متن بریده نشود."""
        field = super().formfield_for_choice_field(db_field, request, **kwargs)
        if hasattr(field, "widget"):
            field.widget.attrs.setdefault("style", self.SELECT_STYLE)
        return field

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """منوی کلیدِ خارجی هم همان استایل را می‌گیرد."""
        field = super().formfield_for_foreignkey(db_field, request, **kwargs)
        if field is not None and hasattr(field, "widget") and not getattr(field.widget, "is_hidden", False):
            field.widget.attrs.setdefault("style", self.SELECT_STYLE)
        return field


from .models_core import (
    ComplianceItem, CurrencyCommitment, Deal, DealDocument, DealLine, DealStage, DealTask, ExchangeRate, LetterOfCredit, MarketStudy, Party, Payment,
    Shipment, TariffEntry, TradeProduct, TradeSettings,
)
from .models_ext import CustomsDeclaration, DealCost, PriceObservation, Rfq, RfqOffer, TradeFair, TradeFlow
from .models_learn import Course, GlossaryTerm, HelpTopic, Lesson, Module, Quiz, QuizQuestion
from .models_ref import ContainerType, Country, Currency, HsChapter, HsHeading, HsSection, Incoterm, RegParam


@admin.register(Country)
class CountryAdmin(LtrJsonMixin, admin.ModelAdmin):
    """کشورها: جست‌وجو با نام/کد."""

    list_display = ("iso2", "name_fa", "name_en", "region", "currency_code", "is_active")
    search_fields = ("iso2", "iso3", "name_fa", "name_en")
    list_filter = ("region", "is_active")


@admin.register(Currency)
class CurrencyAdmin(LtrJsonMixin, admin.ModelAdmin):
    """ارزها."""

    list_display = ("code", "name_fa", "name_en", "symbol", "decimals", "sort", "is_active")


@admin.register(Incoterm)
class IncotermAdmin(LtrJsonMixin, admin.ModelAdmin):
    """قاعده‌های اینکوترمز ۲۰۲۰."""

    list_display = ("code", "name_fa", "name_en", "mode", "rank")


@admin.register(ContainerType)
class ContainerTypeAdmin(LtrJsonMixin, admin.ModelAdmin):
    """انواعِ کانتینر."""

    list_display = ("code", "name_fa", "volume_cbm", "max_payload_kg", "source")


@admin.register(RegParam)
class RegParamAdmin(LtrJsonMixin, admin.ModelAdmin):
    """پارامترهای مقرراتی با منبع و آخرین بررسی؛ هر عددی که عوض می‌کنید «آخرین بررسی» و «میزان اطمینان» را هم به‌روز کنید."""

    list_display = ("key", "title_fa", "value_num", "value_text", "unit", "confidence", "last_checked")
    list_filter = ("confidence", "volatile")
    search_fields = ("key", "title_fa", "note_fa")


class _HeadingInline(LtrJsonMixin, admin.TabularInline):
    """سرفصل‌های یک فصل."""

    model = HsHeading
    extra = 0


@admin.register(HsChapter)
class HsChapterAdmin(LtrJsonMixin, admin.ModelAdmin):
    """فصل‌های HS با سرفصل‌ها (نامِ فارسی را می‌توان کامل کرد)."""

    list_display = ("code", "name_fa", "name_en", "section")
    search_fields = ("code", "name_fa", "name_en")
    inlines = [_HeadingInline]


@admin.register(HsHeading)
class HsHeadingAdmin(LtrJsonMixin, admin.ModelAdmin):
    """سرفصل‌های چهاررقمی."""

    list_display = ("code", "name_fa", "name_en")
    search_fields = ("code", "name_fa", "name_en")


admin.site.register(HsSection, type("HsSectionAdmin", (LtrJsonMixin, admin.ModelAdmin), {"__doc__": "بخش‌های HS."}))


class _LessonInline(LtrJsonMixin, admin.StackedInline):
    """درس‌های یک فصل."""

    model = Lesson
    extra = 0


@admin.register(Module)
class ModuleAdmin(LtrJsonMixin, admin.ModelAdmin):
    """فصل‌های آموزشی."""

    list_display = ("order", "key", "title_fa", "course")
    inlines = [_LessonInline]


@admin.register(Lesson)
class LessonAdmin(LtrJsonMixin, admin.ModelAdmin):
    """درس‌ها."""

    list_display = ("key", "title_fa", "module", "order", "minutes")
    search_fields = ("key", "title_fa", "body")
    list_filter = ("module",)


class _QuestionInline(LtrJsonMixin, admin.StackedInline):
    """پرسش‌های یک آزمون."""

    model = QuizQuestion
    extra = 0


@admin.register(Quiz)
class QuizAdmin(LtrJsonMixin, admin.ModelAdmin):
    """آزمون‌ها."""

    list_display = ("title_fa", "module", "pass_pct")
    inlines = [_QuestionInline]


@admin.register(GlossaryTerm)
class GlossaryAdmin(LtrJsonMixin, admin.ModelAdmin):
    """واژه‌نامه."""

    list_display = ("term_fa", "term_en", "abbreviation", "category")
    search_fields = ("term_fa", "term_en", "abbreviation", "definition_fa")
    list_filter = ("category",)


@admin.register(HelpTopic)
class HelpAdmin(LtrJsonMixin, admin.ModelAdmin):
    """راهنماهای بافتاری (هر کلید یک «این چیست و چرا مهم است»)."""

    list_display = ("key", "title_fa", "volatile")
    search_fields = ("key", "title_fa", "what_fa")


admin.site.register(Course, type("CourseAdmin", (LtrJsonMixin, admin.ModelAdmin), {"__doc__": "دورهٔ آموزشی."}))


class _LineInline(LtrJsonMixin, admin.TabularInline):
    """سطرهای کالا."""

    model = DealLine
    extra = 0


class _StageInline(LtrJsonMixin, admin.TabularInline):
    """مرحله‌ها."""

    model = DealStage
    extra = 0


@admin.register(Deal)
class DealAdmin(LtrJsonMixin, admin.ModelAdmin):
    """پرونده‌ها (برای پشتیبانی؛ کارِ روزمره از پنل است)."""

    list_display = ("number", "title", "store", "direction", "stage", "status", "created_at")
    list_filter = ("direction", "status")
    search_fields = ("number", "title")
    inlines = [_StageInline, _LineInline]


class _OfferInline(LtrJsonMixin, admin.TabularInline):
    """پیشنهادهای یک استعلام."""

    model = RfqOffer
    extra = 0


@admin.register(Rfq)
class RfqAdmin(LtrJsonMixin, admin.ModelAdmin):
    """استعلام‌های قیمت با پیشنهادها."""

    list_display = ("number", "title", "kind", "status", "store", "due_on")
    list_filter = ("kind", "status")
    search_fields = ("number", "title")
    inlines = [_OfferInline]


@admin.register(TradeFair)
class FairAdmin(LtrJsonMixin, admin.ModelAdmin):
    """نمایشگاه‌ها."""

    list_display = ("__str__", "country", "city", "start_on", "status", "role")
    list_filter = ("status", "role")
    search_fields = ("name_fa", "name_en", "city")


@admin.register(CustomsDeclaration)
class CustomsAdmin(LtrJsonMixin, admin.ModelAdmin):
    """اظهارنامه‌های گمرکی."""

    list_display = ("__str__", "deal", "customs_office", "procedure", "lane", "status")
    list_filter = ("procedure", "lane", "status")
    search_fields = ("declaration_no", "cotage_no", "customs_office")


@admin.register(DealCost)
class DealCostAdmin(LtrJsonMixin, admin.ModelAdmin):
    """هزینه‌های پرونده (برآوردی/واقعی)."""

    list_display = ("title", "deal", "category", "amount", "currency", "is_estimate", "amount_irr")
    list_filter = ("category", "is_estimate")
    search_fields = ("title", "reference")


for _m in (PriceObservation, TradeFlow, Party, TradeProduct, TradeSettings, Shipment, Payment, LetterOfCredit, CurrencyCommitment, ExchangeRate, TariffEntry, MarketStudy, DealTask, DealDocument, ComplianceItem):
    admin.site.register(_m, type(f"{_m.__name__}Admin", (LtrJsonMixin, admin.ModelAdmin), {"__doc__": "ادمینِ ساده با پایهٔ LtrJsonMixin."}))
