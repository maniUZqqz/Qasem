"""سریالایزرهای DRF اپِ trade: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودی (از جمله «هر ارجاع باید از همین فروشگاه باشد»).

همهٔ مدل‌های فروشگاهی `store` را از context می‌گیرند (از URL)، نه از بدنهٔ درخواست؛ پس کاربر نمی‌تواند رکورد را به فروشگاهِ دیگر بفرستد.
"""
from __future__ import annotations

from rest_framework import serializers

from .models_core import (
    CommitmentSettlement, ComplianceItem, CostEstimate, CurrencyCommitment, Deal, DealDocument, DealEvent, DealLine, DealStage, DealTask,
    ExchangeRate, GeneratedDocument, LcDocument, LetterOfCredit, MarketStudy, Party, PartyNote, Payment, Shipment, ShipmentContainer,
    ShipmentMilestone, TariffEntry, TradeProduct, TradeSettings,
)
from .models_learn import GlossaryTerm, HelpTopic, Lesson, Module
from .models_ref import ContainerType, Country, Currency, HsChapter, HsHeading, HsSection, Incoterm, RegParam

MAX_UPLOAD = 10 * 1024 * 1024
ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png", ".xlsx", ".xls", ".docx", ".doc", ".txt", ".zip"}


class StoreScoped(serializers.ModelSerializer):
    """پایهٔ سریالایزرهای فروشگاهی: فیلدهای ارجاعی که در `store_fks` آمده‌اند باید به همین فروشگاه تعلق داشته باشند."""

    store_fks: tuple[str, ...] = ()

    def validate(self, attrs):
        """هر ارجاع به Party/Deal/TradeProduct را با فروشگاهِ جاری می‌سنجد؛ ناهم‌خوان ⇒ خطای اعتبارسنجی."""
        store = self.context.get("store")
        for name in self.store_fks:
            obj = attrs.get(name)
            if obj is not None and store is not None:
                sid = getattr(obj, "store_id", None)
                if sid is None and hasattr(obj, "deal"):
                    sid = obj.deal.store_id
                if sid != store.id:
                    raise serializers.ValidationError({name: "این مورد از فروشگاهِ دیگری است."})
        return attrs


class SettingsSer(serializers.ModelSerializer):
    """تنظیماتِ تجارتِ فروشگاه (مشخصاتِ شرکت برای اسناد، پیش‌فرض‌ها، کارتِ بازرگانی، دریافتِ نرخ)."""

    class Meta:
        """همهٔ فیلدها جز store/زمان‌ها."""

        model = TradeSettings
        exclude = ("store", "created_at", "updated_at")


class PartySer(StoreScoped):
    """طرفِ معامله با نامِ کشور و تعدادِ پرونده‌ها."""

    store_fks = ("fair",)
    country_name = serializers.CharField(source="country.name_fa", read_only=True, default="")
    display_name = serializers.CharField(read_only=True)
    deal_count = serializers.IntegerField(source="deals.count", read_only=True)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = Party
        exclude = ("store",)
        read_only_fields = ("created_at", "updated_at")

    def validate_rating(self, v):
        """امتیاز باید ۱ تا ۵ باشد."""
        if v is not None and not 1 <= v <= 5:
            raise serializers.ValidationError("امتیاز باید بین ۱ و ۵ باشد.")
        return v


class PartyNoteSer(serializers.ModelSerializer):
    """یادداشتِ ارتباط با طرف."""

    class Meta:
        """همهٔ فیلدها جز party (از URL)."""

        model = PartyNote
        exclude = ("party",)
        read_only_fields = ("created_by",)


class ProductSer(StoreScoped):
    """کالای تجاری با نامِ سرفصلِ HS."""

    heading_name = serializers.SerializerMethodField()

    class Meta:
        """همهٔ فیلدها جز store."""

        model = TradeProduct
        exclude = ("store",)
        read_only_fields = ("heading", "created_at", "updated_at")

    def get_heading_name(self, obj) -> str:
        """نامِ فارسی (یا انگلیسی) سرفصلِ چهاررقمیِ HS یا ''."""
        h = obj.heading
        return (h.name_fa or h.name_en) if h else ""

    def validate_compliance_tags(self, v):
        """برچسب‌ها باید از فهرستِ مجاز باشند."""
        ok = {k for k, _ in TradeProduct.TAGS}
        bad = [t for t in (v or []) if t not in ok]
        if bad:
            raise serializers.ValidationError("برچسبِ نامعتبر: " + "، ".join(map(str, bad)))
        return v or []

    def validate_hs_code(self, v):
        """کدِ HS فقط رقم، نقطه و فاصله دارد و دست‌کم ۴ رقم است (یا خالی)."""
        digits = "".join(ch for ch in (v or "") if ch.isdigit())
        if v and (len(digits) < 4 or any(not (ch.isdigit() or ch in " .") for ch in v)):
            raise serializers.ValidationError("کدِ HS باید دست‌کم ۴ رقم باشد (مثلاً 8413.70).")
        return digits if digits else ""


class DealLineSer(serializers.ModelSerializer):
    """سطرِ کالا با مبلغِ محاسبه‌شده."""

    amount = serializers.DecimalField(max_digits=30, decimal_places=4, read_only=True)

    class Meta:
        """همهٔ فیلدها جز deal."""

        model = DealLine
        exclude = ("deal",)


class DealSer(StoreScoped):
    """پروندهٔ معامله (خلاصه برای فهرست و جزئیات)؛ فیلدهای مرحله و شماره فقط‌خواندنی‌اند."""

    store_fks = ("party", "bank")
    party_name = serializers.CharField(source="party.display_name", read_only=True, default="")
    incoterm_code = serializers.CharField(source="incoterm.code", read_only=True, default="")
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    stage_title = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()

    class Meta:
        """همهٔ فیلدها جز store."""

        model = Deal
        exclude = ("store",)
        read_only_fields = ("number", "stage", "status", "goods_total", "created_at", "updated_at", "owner")

    def get_stage_title(self, obj) -> str:
        """عنوانِ فارسیِ مرحلهٔ جاری."""
        from . import services

        return services._stage_title(obj, obj.stage) if obj.stage else ""

    def get_progress(self, obj) -> dict:
        """پیشرفتِ پرونده (تعدادِ مرحله‌های انجام‌شده، درصد، عقب‌افتادگی)."""
        from . import services

        return services.progress(obj)


class StageSer(serializers.ModelSerializer):
    """وضعیتِ یک مرحله با عنوانِ فارسی از قالب."""

    title = serializers.SerializerMethodField()

    class Meta:
        """فیلدهای مرحله."""

        model = DealStage
        fields = ("key", "order", "status", "due_on", "started_at", "done_at", "blocked_reason", "assignee", "note", "title")

    def get_title(self, obj) -> str:
        """عنوانِ فارسیِ مرحله."""
        from . import services

        return services._stage_title(obj.deal, obj.key)


class TaskSer(serializers.ModelSerializer):
    """کارِ مرحله."""

    class Meta:
        """همهٔ فیلدها جز deal."""

        model = DealTask
        exclude = ("deal",)
        read_only_fields = ("key", "done_at", "done_by")
        extra_kwargs = {"stage_key": {"required": False}}


class DocumentSer(serializers.ModelSerializer):
    """سندِ پرونده؛ آپلودِ فایل با پسوند و حجمِ مجاز."""

    file_url = serializers.SerializerMethodField()
    kind_title = serializers.SerializerMethodField()

    class Meta:
        """همهٔ فیلدها جز deal."""

        model = DealDocument
        exclude = ("deal",)
        read_only_fields = ("key", "created_at")

    def get_file_url(self, obj) -> str:
        """نشانیِ فایل (یا '')."""
        return obj.file.url if obj.file else ""

    def get_kind_title(self, obj) -> str:
        """عنوانِ فارسیِ نوعِ سند."""
        from .stages import DOC_TYPES

        return DOC_TYPES.get(obj.kind, DOC_TYPES["other"])["fa"]

    def validate_file(self, f):
        """فقط پسوندهای مجاز و حداکثر ۱۰ مگابایت."""
        if f is None:
            return f
        import os

        if os.path.splitext(f.name)[1].lower() not in ALLOWED_EXT:
            raise serializers.ValidationError("این نوعِ فایل مجاز نیست (pdf، تصویر، اکسل، ورد، txt، zip).")
        if f.size > MAX_UPLOAD:
            raise serializers.ValidationError("حجمِ فایل نباید از ۱۰ مگابایت بیشتر باشد.")
        return f


class ComplianceSer(serializers.ModelSerializer):
    """بندِ چک‌لیستِ انطباق."""

    class Meta:
        """همهٔ فیلدها جز deal."""

        model = ComplianceItem
        exclude = ("deal",)
        read_only_fields = ("key",)


class EventSer(serializers.ModelSerializer):
    """رویدادِ تاریخچهٔ پرونده با نامِ کاربر."""

    user_name = serializers.CharField(source="user.username", read_only=True, default="")

    class Meta:
        """فیلدهای رویداد."""

        model = DealEvent
        fields = ("id", "at", "kind", "text", "data", "user_name")


class GeneratedSer(serializers.ModelSerializer):
    """سندِ تولیدشده (بدونِ عکسِ لحظه‌ای کامل؛ فقط خلاصه)."""

    total = serializers.SerializerMethodField()
    currency = serializers.SerializerMethodField()

    class Meta:
        """فیلدهای سندِ تولیدشده."""

        model = GeneratedDocument
        fields = ("id", "kind", "number", "lang", "issued_on", "valid_until", "created_at", "total", "currency")

    def get_total(self, obj) -> str:
        """جمعِ سند از عکسِ لحظه‌ای."""
        return str((obj.snapshot or {}).get("total", ""))

    def get_currency(self, obj) -> str:
        """ارزِ سند."""
        return (obj.snapshot or {}).get("currency", "")


class ContainerSer(serializers.ModelSerializer):
    """کانتینرِ محموله."""

    type_name = serializers.CharField(source="type.name_fa", read_only=True, default="")

    class Meta:
        """همهٔ فیلدها جز shipment."""

        model = ShipmentContainer
        exclude = ("shipment",)


class MilestoneSer(serializers.ModelSerializer):
    """نقطهٔ مسیرِ محموله."""

    class Meta:
        """همهٔ فیلدها جز shipment."""

        model = ShipmentMilestone
        exclude = ("shipment",)
        read_only_fields = ("key", "order", "label")


class ShipmentSer(StoreScoped):
    """محموله با کانتینرها و نقطه‌های مسیر."""

    store_fks = ("deal",)
    containers = ContainerSer(many=True, read_only=True)
    milestones = MilestoneSer(many=True, read_only=True)
    deal_number = serializers.CharField(source="deal.number", read_only=True)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = Shipment
        exclude = ("store",)
        read_only_fields = ("number", "created_at", "updated_at")


class PaymentSer(StoreScoped):
    """پرداخت/دریافت با وضعیتِ محاسبه‌شدهٔ «عقب‌افتاده»."""

    store_fks = ("deal", "party")
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    deal_number = serializers.CharField(source="deal.number", read_only=True, default="")
    late = serializers.SerializerMethodField()

    class Meta:
        """همهٔ فیلدها جز store."""

        model = Payment
        exclude = ("store",)
        read_only_fields = ("created_at", "updated_at")

    def get_late(self, obj) -> bool:
        """آیا برنامه‌ریزی‌شده و گذشته از سررسید است؟"""
        from django.utils import timezone

        return obj.status == "planned" and bool(obj.due_on and obj.due_on < timezone.localdate())

    def validate_amount(self, v):
        """مبلغ باید مثبت باشد."""
        if v <= 0:
            raise serializers.ValidationError("مبلغ باید مثبت باشد.")
        return v


class LcDocSer(serializers.ModelSerializer):
    """سندِ خواسته‌شده در اعتبار."""

    class Meta:
        """همهٔ فیلدها جز lc."""

        model = LcDocument
        exclude = ("lc",)


class LcSer(StoreScoped):
    """اعتبار اسنادی با فهرستِ اسناد و مهلت‌های محاسبه‌شده."""

    store_fks = ("issuing_bank", "advising_bank", "confirming_bank")
    documents = LcDocSer(many=True, read_only=True)
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")

    class Meta:
        """همهٔ فیلدها جز store و deal."""

        model = LetterOfCredit
        exclude = ("store", "deal")
        read_only_fields = ("created_at", "updated_at", "amendments")


class SettlementSer(serializers.ModelSerializer):
    """تسویهٔ تعهدِ ارزی."""

    class Meta:
        """همهٔ فیلدها جز commitment."""

        model = CommitmentSettlement
        exclude = ("commitment",)


class CommitmentSer(StoreScoped):
    """تعهدِ ارزی با تسویه‌ها، باقی‌مانده و وضعیت."""

    store_fks = ("deal",)
    settlements = SettlementSer(many=True, read_only=True)
    settled_amount = serializers.DecimalField(max_digits=30, decimal_places=4, read_only=True)
    remaining = serializers.DecimalField(max_digits=30, decimal_places=4, read_only=True)
    state = serializers.SerializerMethodField()
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    deal_number = serializers.CharField(source="deal.number", read_only=True)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = CurrencyCommitment
        exclude = ("store",)
        read_only_fields = ("created_at", "updated_at")

    def get_state(self, obj) -> str:
        """وضعیتِ محاسبه‌شده: open/partial/overdue/settled."""
        return obj.state()


class RateSer(serializers.ModelSerializer):
    """نرخِ ارز با کدِ ارز."""

    currency_code = serializers.CharField(source="currency.code", read_only=True)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = ExchangeRate
        exclude = ("store",)
        read_only_fields = ("created_by",)

    def validate_rate_irr(self, v):
        """نرخ باید مثبت باشد."""
        if v <= 0:
            raise serializers.ValidationError("نرخ باید مثبت باشد.")
        return v


class TariffSer(StoreScoped):
    """ردیفِ تعرفه."""

    class Meta:
        """همهٔ فیلدها جز store."""

        model = TariffEntry
        exclude = ("store",)

    def validate_hs_prefix(self, v):
        """پیشوندِ HS فقط رقم و ۴ تا ۱۲ رقمی."""
        d = "".join(ch for ch in (v or "") if ch.isdigit())
        if not 4 <= len(d) <= 12:
            raise serializers.ValidationError("پیشوندِ HS باید ۴ تا ۱۲ رقم باشد.")
        return d

    def validate(self, attrs):
        """یکتایی (فروشگاه، پیشوند، کشور) را هنگامی که کشور خالی است هم می‌سنجد (قیدِ دیتابیس روی NULL کار نمی‌کند)."""
        attrs = super().validate(attrs)
        store = self.context.get("store")
        prefix = attrs.get("hs_prefix", getattr(self.instance, "hs_prefix", None))
        country = attrs.get("country", getattr(self.instance, "country", None))
        if store is not None and prefix:
            qs = TariffEntry.objects.filter(store=store, hs_prefix=prefix, country=country)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({"hs_prefix": "برای این پیشوند و کشور پیش‌تر نرخ ثبت شده است."})
        return attrs

    def validate_levies(self, v):
        """عوارض فهرستی از {name, pct, base} با مبنای مجاز."""
        for x in v or []:
            if not isinstance(x, dict) or x.get("base", "customs_value") not in ("customs_value", "duty", "duty_total", "fixed"):
                raise serializers.ValidationError("هر عوارض باید {name, pct, base} با مبنای معتبر باشد.")
        return v or []


class EstimateSer(StoreScoped):
    """برآوردِ ذخیره‌شده از ماشین‌حساب."""

    store_fks = ("deal",)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = CostEstimate
        exclude = ("store",)
        read_only_fields = ("created_by", "created_at")


class MarketSer(StoreScoped):
    """بازارشناسی با نمرهٔ محاسبه‌شده."""

    store_fks = ("product",)
    country_name = serializers.CharField(source="country.name_fa", read_only=True, default="")

    class Meta:
        """همهٔ فیلدها جز store."""

        model = MarketStudy
        exclude = ("store",)
        read_only_fields = ("total_score", "created_at", "updated_at")


# ------------------------------------------------------------------ مرجع و آموزش

class CountrySer(serializers.ModelSerializer):
    """کشور."""

    class Meta:
        """فیلدهای کشور."""

        model = Country
        fields = ("iso2", "iso3", "name_fa", "name_en", "region", "currency_code", "note_fa")


class CurrencySer(serializers.ModelSerializer):
    """ارز."""

    class Meta:
        """فیلدهای ارز."""

        model = Currency
        fields = ("code", "name_fa", "name_en", "symbol", "decimals")


class IncotermSer(serializers.ModelSerializer):
    """اینکوترمز."""

    class Meta:
        """همهٔ فیلدها."""

        model = Incoterm
        fields = ("code", "name_en", "name_fa", "mode", "rank", "summary_fa", "risk_transfer_fa", "cost_transfer_fa", "insurance_fa", "duties", "components", "advice_fa")


class ContainerTypeSer(serializers.ModelSerializer):
    """نوعِ کانتینر."""

    class Meta:
        """همهٔ فیلدها."""

        model = ContainerType
        fields = ("id", "code", "name_fa", "length_m", "width_m", "height_m", "volume_cbm", "max_payload_kg", "source", "note_fa")


class RegParamSer(serializers.ModelSerializer):
    """پارامترِ مقرراتی با منبع و تاریخِ آخرین بررسی (فقط‌خواندنی در API)."""

    class Meta:
        """همهٔ فیلدها."""

        model = RegParam
        fields = ("key", "title_fa", "value_num", "value_text", "unit", "source_title", "source_url", "last_checked", "confidence", "note_fa", "volatile")


class HsSectionSer(serializers.ModelSerializer):
    """بخشِ HS."""

    chapter_count = serializers.IntegerField(source="chapters.count", read_only=True)

    class Meta:
        """فیلدها."""

        model = HsSection
        fields = ("code", "name_en", "name_fa", "order", "chapter_count")


class HsChapterSer(serializers.ModelSerializer):
    """فصلِ HS."""

    section = serializers.CharField(source="section.code", read_only=True)

    class Meta:
        """فیلدها."""

        model = HsChapter
        fields = ("code", "section", "name_en", "name_fa")


class HsHeadingSer(serializers.ModelSerializer):
    """سرفصلِ چهاررقمیِ HS."""

    chapter = serializers.CharField(source="chapter.code", read_only=True)

    class Meta:
        """فیلدها."""

        model = HsHeading
        fields = ("code", "chapter", "name_en", "name_fa")


class GlossarySer(serializers.ModelSerializer):
    """واژهٔ واژه‌نامه."""

    class Meta:
        """همهٔ فیلدها."""

        model = GlossaryTerm
        fields = ("key", "term_fa", "term_en", "abbreviation", "category", "definition_fa", "example_fa", "see_also")


class HelpSer(serializers.ModelSerializer):
    """راهنمای بافتاری؛ اگر `volatile` درست باشد `volatile_note` هشدارِ استانداردِ «این بخش مدام عوض می‌شود» را هم می‌دهد."""

    volatile_note = serializers.SerializerMethodField()

    class Meta:
        """همهٔ فیلدها."""

        model = HelpTopic
        fields = ("key", "title_fa", "what_fa", "why_fa", "tip_fa", "lesson_key", "glossary_key", "volatile", "volatile_note")

    def get_volatile_note(self, obj) -> str:
        """هشدارِ استاندارد برای راهنماهای متغیر؛ برای بقیه رشتهٔ خالی."""
        from .learn_help import VOLATILE_NOTE_FA

        return VOLATILE_NOTE_FA if obj.volatile else ""


class LessonSer(serializers.ModelSerializer):
    """درسِ کامل."""

    module = serializers.CharField(source="module.key", read_only=True)

    class Meta:
        """همهٔ فیلدها."""

        model = Lesson
        fields = ("key", "module", "order", "title_fa", "minutes", "body", "example", "key_points", "changing_facts", "glossary_keys", "tool_hint")
