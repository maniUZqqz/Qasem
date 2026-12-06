"""سریالایزرهای DRF اپِ trade: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودی (از جمله «هر ارجاع باید از همین فروشگاه باشد»).

همهٔ مدل‌های فروشگاهی `store` را از context می‌گیرند (از URL)، نه از بدنهٔ درخواست؛ پس کاربر نمی‌تواند رکورد را به فروشگاهِ دیگر بفرستد.
"""
from __future__ import annotations

import os
from decimal import Decimal

from django.db.models import Q
from rest_framework import serializers

from .models_core import (
    MODES, CommitmentSettlement, ComplianceItem, CostEstimate, CurrencyCommitment, Deal, DealDocument, DealEvent, DealLine, DealStage, DealTask,
    ExchangeRate, GeneratedDocument, LcDocument, LetterOfCredit, MarketStudy, Party, PartyNote, Payment, Shipment, ShipmentContainer,
    ShipmentMilestone, TariffEntry, TradeProduct, TradeSettings,
)
from .models_learn import GlossaryTerm, HelpTopic, Lesson, Module
from .models_ref import ContainerType, Country, Currency, HsChapter, HsHeading, HsSection, Incoterm, RegParam

MAX_UPLOAD = 10 * 1024 * 1024
ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png", ".xlsx", ".xls", ".docx", ".doc", ".txt", ".zip"}
#: مدل‌های مرجع که در فیلدهای نوشتن علاوه بر شناسه (pk) با «کد» هم پذیرفته می‌شوند: مدل ⇐ فیلدهای کد
CODE_LOOKUPS = {Country: ("iso2", "iso3"), Currency: ("code",), Incoterm: ("code",), ContainerType: ("code",)}


class FlexiblePkField(serializers.PrimaryKeyRelatedField):
    """ارجاع به مدلِ مرجع با شناسه (pk، مثلاً 5) یا با کد (مثلاً «USD»، «FOB»، «DE»)؛ خروجی همیشه شناسه است.

    برای کلاینتی که فهرستِ مرجع را می‌گیرد و منوی ارز/اینکوترمز/کشور می‌سازد: هر دو شکل قبول است و دیگر لازم نیست کد را به شناسه برگرداند.
    """

    def to_internal_value(self, data):
        """رشتهٔ غیرعددی را به‌عنوانِ کد (بی‌توجه به حروفِ کوچک/بزرگ) می‌جوید؛ عدد مثلِ همیشه شناسه است."""
        lookups = CODE_LOOKUPS.get(self.get_queryset().model)
        if lookups and isinstance(data, str) and data.strip() and not data.strip().isdigit():
            text = data.strip()
            cond = Q()
            for f in lookups:
                cond |= Q(**{f"{f}__iexact": text})
            obj = self.get_queryset().filter(cond).first()
            if obj is None:
                raise serializers.ValidationError(f"کدِ «{text[:20]}» در فهرستِ مرجع نیست.")
            return obj
        return super().to_internal_value(data)


#: بازهٔ مجازِ ستون‌های صحیح به‌اندازهٔ نوعِ ستون (SQLite هیچ سقفی نمی‌گذارد، ولی PostgreSQL می‌گذارد؛ برنامه باید هر دو را یکسان رفتار کند)
_INT_RANGES = {
    "PositiveSmallIntegerField": (0, 32767), "SmallIntegerField": (-32768, 32767),
    "PositiveIntegerField": (0, 2_147_483_647), "IntegerField": (-2_147_483_648, 2_147_483_647),
}
#: سقفِ ستون‌هایی که «روز» هستند (مهلت، اعتبار، هشدار): ۱۰ سال؛ بیشتر از آن بی‌معنی است و در `date + timedelta` سرریز می‌کند
DAYS_MAX = 3650
#: بازهٔ سالِ مجازِ هر تاریخِ ورودی (پیش‌تر «۹۹۹۹-۱۲-۳۱» پذیرفته می‌شد و محاسبه‌های `تاریخ + مهلت` را سرریز می‌کرد)
YEAR_MIN, YEAR_MAX = 1900, 2200


def _year_in_range(value) -> None:
    """اعتبارسنجِ تاریخ/زمان: سالِ ۱۹۰۰ تا ۲۲۰۰؛ بیرونِ بازه ⇒ ValidationError فارسی (۴۰۰)."""
    year = getattr(value, "year", None)
    if year is not None and not YEAR_MIN <= year <= YEAR_MAX:
        raise serializers.ValidationError(f"تاریخ باید بین سال‌های {str(YEAR_MIN).translate(_FA_DIGITS)} و {str(YEAR_MAX).translate(_FA_DIGITS)} باشد.")


class TradeModelSerializer(serializers.ModelSerializer):
    """پایهٔ سریالایزرهای trade: ارجاع‌های FK با `FlexiblePkField` ساخته می‌شوند (شناسه یا کدِ ارز/اینکوترمز/کشور/کانتینر).

    ستون‌های صحیح به بازهٔ نوعِ ستون (و ستون‌های «روز» به ۳۶۵۰) محدود می‌شوند؛ پیش از این عددِ ۱۰⁹ در `alert_days_ahead` پذیرفته می‌شد و
    داشبورد و هشدارها را ۵۰۰ می‌کرد.
    """

    serializer_related_field = FlexiblePkField

    def build_standard_field(self, field_name, model_field):
        """فیلدِ استاندارد را می‌سازد: ستون‌های صحیح `min_value`/`max_value` را به بازهٔ نوعِ ستون (و برای «…days…» تا ۳۶۵۰) می‌گیرند و تاریخ‌ها باید سالِ ۱۹۰۰ تا ۲۲۰۰ باشند."""
        field_class, kwargs = super().build_standard_field(field_name, model_field)
        if issubclass(field_class, (serializers.DateField, serializers.DateTimeField)):
            kwargs["validators"] = [*kwargs.get("validators", []), _year_in_range]
        rng = _INT_RANGES.get(model_field.get_internal_type())
        if rng is not None and issubclass(field_class, serializers.IntegerField):
            lo, hi = rng
            if "days" in field_name:
                hi = min(hi, DAYS_MAX)
            kwargs["min_value"] = max(kwargs.get("min_value", lo), lo)
            kwargs["max_value"] = min(kwargs.get("max_value", hi), hi)
        return field_class, kwargs


def _non_negative(value, label: str):
    """مقدارِ عددیِ اختیاری که نباید منفی باشد؛ نقض ⇒ ValidationError فارسی. خروجی: همان مقدار."""
    if value is not None and value < 0:
        raise serializers.ValidationError(f"{label} نمی‌تواند منفی باشد.")
    return value


def _check_non_negative(attrs: dict, *pairs: tuple[str, str]) -> None:
    """برای هر (نامِ فیلد، برچسب) که در `attrs` آمده، منفی‌بودن را رد می‌کند؛ خطا به نامِ همان فیلد برمی‌گردد ({فیلد: پیام})."""
    for field, label in pairs:
        if attrs.get(field) is not None and attrs[field] < 0:
            raise serializers.ValidationError({field: f"{label} نمی‌تواند منفی باشد."})


def _pct_range(value, label: str, hi: int = 100):
    """درصدِ اختیاری در بازهٔ [۰، hi]؛ نقض ⇒ ValidationError فارسی."""
    if value is not None and not 0 <= value <= hi:
        raise serializers.ValidationError(f"{label} باید بین ۰ و {str(hi).translate(_FA_DIGITS)} باشد.")
    return value


#: رقم‌های لاتین ⇒ فارسی برای پیام‌های خطا
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def _string_list(value, label: str, *, allowed=None, max_items: int = 30, max_len: int = 60) -> list[str]:
    """فهرستِ متن‌های اختیاری را اعتبارسنجی و تمیز می‌کند (برای ستون‌های JSON که باید «فهرستِ رشته» باشند: برچسب‌ها، برچسب‌های انطباق).

    ورودی: مقدار (از JSON یا فرمِ multipart)، برچسبِ فارسی برای پیام، `allowed` (مجموعهٔ مقدارهای مجاز یا None = آزاد)، سقفِ تعداد و طولِ هر مورد.
    خروجی: فهرستِ بدونِ تکرار با حفظِ ترتیب؛ None و «» ⇒ [].
    خطا: ValidationError فارسی (۴۰۰) برای هر چیزِ غیرِ فهرست (عدد، بولی، شیء، رشتهٔ ساده)، موردِ غیرِ متن (عدد، فهرست، شیء)، تعدادِ بیش‌ازحد،
    متنِ بلند و مقدارِ بیرون از `allowed`. پیش‌تر `compliance_tags=5` در `[t for t in v]` با TypeError ⇒ ۵۰۰ می‌شد (بازبینیِ دورِ ششم).
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        return []
    if not isinstance(value, list):
        raise serializers.ValidationError(f"{label} باید فهرست باشد.")
    if len(value) > max_items:
        raise serializers.ValidationError(f"{label} حداکثر {str(max_items).translate(_FA_DIGITS)} مورد دارد.")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise serializers.ValidationError(f"هر مورد از {label} باید متن باشد.")
        text = item.replace("\x00", "").strip()
        if len(text) > max_len:
            raise serializers.ValidationError(f"هر مورد از {label} حداکثر {str(max_len).translate(_FA_DIGITS)} نویسه است.")
        if text and text not in out:
            out.append(text)
    if allowed is not None:
        bad = [t for t in out if t not in allowed]
        if bad:
            raise serializers.ValidationError("برچسبِ نامعتبر: " + "، ".join(t[:40] for t in bad[:10]))
    return out


class StoreScoped(TradeModelSerializer):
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


class SettingsSer(TradeModelSerializer):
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

    def validate_tags(self, v):
        """برچسب‌های طرف باید فهرستی از متن‌های کوتاه باشند (عددِ ذخیره‌شده در `tags` پاک‌سازیِ نمونه‌ها را می‌شکست)؛ غیرِ فهرست ⇒ ۴۰۰ فارسی."""
        return _string_list(v, "برچسب‌ها (tags)", max_items=30, max_len=40)

    def validate(self, attrs):
        """دست‌کم یکی از نام‌ها (فارسی یا انگلیسی) لازم است؛ در ویرایش هم نباید هر دو خالی شوند."""
        attrs = super().validate(attrs)
        fa = attrs.get("name_fa", getattr(self.instance, "name_fa", ""))
        en = attrs.get("name_en", getattr(self.instance, "name_en", ""))
        if not ((fa or "").strip() or (en or "").strip()):
            raise serializers.ValidationError({"name_fa": "نامِ طرف (فارسی یا انگلیسی) لازم است."})
        return attrs


class PartyNoteSer(TradeModelSerializer):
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
        """برچسب‌های انطباق باید «فهرستی» از کلیدهای مجازِ `TradeProduct.TAGS` باشند؛ عدد/بولی/شیء/رشتهٔ ساده ⇒ ۴۰۰ فارسی (نه ۵۰۰)."""
        return _string_list(v, "برچسب‌های انطباق (compliance_tags)", allowed={k for k, _ in TradeProduct.TAGS})

    def validate_hs_code(self, v):
        """کدِ HS فقط رقم، نقطه و فاصله دارد و دست‌کم ۴ رقم است (یا خالی)."""
        from . import services

        digits = services.hs_digits(v)  # رقم‌های فارسی هم به لاتین برمی‌گردند
        if v and (len(digits) < 4 or any(not (ch.isdigit() or ch in " .") for ch in v)):
            raise serializers.ValidationError("کدِ HS باید دست‌کم ۴ رقم باشد (مثلاً 8413.70).")
        return digits if digits else ""

    def validate(self, attrs):
        """وزن، حجم، هزینه، قیمت و حداقلِ سفارش نباید منفی باشند؛ تعداد در بسته مثبت باشد؛ دست‌کم یک نام لازم است."""
        attrs = super().validate(attrs)
        _check_non_negative(attrs, ("net_weight_kg", "وزنِ خالص"), ("gross_weight_kg", "وزنِ ناخالص"), ("volume_cbm", "حجم"), ("cost_irr", "هزینهٔ تمام‌شده"),
                            ("list_price", "قیمتِ فهرست"), ("moq", "حداقلِ سفارش"))
        if "pack_qty" in attrs and attrs["pack_qty"] is not None and attrs["pack_qty"] <= 0:
            raise serializers.ValidationError({"pack_qty": "تعداد در هر بسته باید مثبت باشد."})
        fa = attrs.get("name_fa", getattr(self.instance, "name_fa", ""))
        en = attrs.get("name_en", getattr(self.instance, "name_en", ""))
        if not ((fa or "").strip() or (en or "").strip()):
            raise serializers.ValidationError({"name_fa": "نامِ کالا (فارسی یا انگلیسی) لازم است."})
        return attrs


class DealLineSer(TradeModelSerializer):
    """سطرِ کالا با مبلغِ محاسبه‌شده."""

    amount = serializers.DecimalField(max_digits=30, decimal_places=4, read_only=True)

    class Meta:
        """همهٔ فیلدها جز deal."""

        model = DealLine
        exclude = ("deal",)

    def validate(self, attrs):
        """تعداد باید مثبت باشد؛ قیمت، وزن، حجم و تعدادِ بسته نباید منفی باشند."""
        attrs = super().validate(attrs)
        if "qty" in attrs and (attrs["qty"] is None or attrs["qty"] <= 0):
            raise serializers.ValidationError({"qty": "تعداد باید بزرگ‌تر از صفر باشد."})
        _check_non_negative(attrs, ("unit_price", "قیمتِ واحد"), ("net_weight_kg", "وزنِ خالص"), ("gross_weight_kg", "وزنِ ناخالص"), ("volume_cbm", "حجم"))
        return attrs


class DealSer(StoreScoped):
    """پروندهٔ معامله (خلاصه برای فهرست و جزئیات)؛ فیلدهای مرحله و شماره فقط‌خواندنی‌اند."""

    store_fks = ("party", "bank")
    party_name = serializers.CharField(source="party.display_name", read_only=True, default="")
    incoterm_code = serializers.CharField(source="incoterm.code", read_only=True, default="")
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    stage_title = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()
    warnings = serializers.SerializerMethodField()

    class Meta:
        """همهٔ فیلدها جز store."""

        model = Deal
        exclude = ("store",)
        read_only_fields = ("number", "stage", "status", "goods_total", "created_at", "updated_at", "owner")

    def get_warnings(self, obj) -> list[str]:
        """هشدارهای کمک‌کننده (نه خطا): ناهم‌خوانیِ قاعدهٔ اینکوترمز با نوعِ حمل، و پرداختِ اعتبار اسنادی بدونِ ارز. فهرستِ خالی = مشکلی دیده نشد."""
        out: list[str] = []
        inc, mode = obj.incoterm, obj.transport_mode
        if inc is not None and inc.mode == "sea" and mode and mode != "sea":
            label = dict(MODES).get(mode, mode)
            out.append(f"قاعدهٔ {inc.code} فقط برای حملِ دریایی و آبراهِ داخلی است ولی نوعِ حمل «{label}» انتخاب شده؛ برای حمل هوایی، جاده‌ای، ریلی، ترکیبی یا کانتینری "
                       "معمولاً FCA، CPT یا CIP درست‌تر است.")
        if obj.payment_method in ("lc_sight", "lc_usance") and obj.currency_id is None:
            out.append("برای اعتبار اسنادی ارزِ پرونده را مشخص کنید.")
        return out

    def validate(self, attrs):
        """درصدِ پیش‌پرداخت بین ۰ و ۱۰۰؛ نرخِ مرجع مثبت؛ پایانِ مورد انتظار پیش از تاریخِ گشودن نباشد."""
        attrs = super().validate(attrs)
        adv = attrs.get("advance_pct")
        if adv is not None and not 0 <= adv <= 100:
            raise serializers.ValidationError({"advance_pct": "درصدِ پیش‌پرداخت باید بین ۰ و ۱۰۰ باشد."})
        rate = attrs.get("exchange_rate")
        if rate is not None and rate <= 0:
            raise serializers.ValidationError({"exchange_rate": "نرخِ مرجع باید مثبت باشد."})
        opened = attrs.get("opened_on", getattr(self.instance, "opened_on", None))
        close = attrs.get("expected_close_on", getattr(self.instance, "expected_close_on", None))
        if opened and close and close < opened:
            raise serializers.ValidationError({"expected_close_on": "پایانِ مورد انتظار پیش از تاریخِ گشودن است."})
        return attrs

    def get_stage_title(self, obj) -> str:
        """عنوانِ فارسیِ مرحلهٔ جاری."""
        from . import services

        return services._stage_title(obj, obj.stage) if obj.stage else ""

    def get_progress(self, obj) -> dict:
        """پیشرفتِ پرونده (تعدادِ مرحله‌های انجام‌شده، درصد، عقب‌افتادگی)."""
        from . import services

        return services.progress(obj)


class StageSer(TradeModelSerializer):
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


class TaskSer(TradeModelSerializer):
    """کارِ مرحله."""

    class Meta:
        """همهٔ فیلدها جز deal."""

        model = DealTask
        exclude = ("deal",)
        read_only_fields = ("key", "done_at", "done_by")
        extra_kwargs = {"stage_key": {"required": False}}


class DocumentSer(TradeModelSerializer):
    """سندِ پرونده؛ آپلودِ فایل با پسوند و حجمِ مجاز.

    فایل در پوشهٔ خصوصی با نامِ تصادفی ذخیره می‌شود؛ `file_url` نشانیِ دانلودِ احرازشده است (نه `/media/…`)
    و `original_name` نامِ فایلِ آپلودشده را برای نمایش نگه می‌دارد.
    """

    file_url = serializers.SerializerMethodField()
    kind_title = serializers.SerializerMethodField()
    has_file = serializers.SerializerMethodField()
    file = serializers.FileField(required=False, allow_null=True, write_only=True)

    class Meta:
        """همهٔ فیلدها جز deal."""

        model = DealDocument
        exclude = ("deal",)
        read_only_fields = ("key", "created_at", "original_name")

    def get_has_file(self, obj) -> bool:
        """آیا فایلی بارگذاری شده است؟"""
        return bool(obj.file)

    def get_file_url(self, obj) -> str:
        """نشانیِ دانلودِ احرازشدهٔ فایل (یا '' اگر فایلی نیست)."""
        if not obj.file:
            return ""
        from django.urls import reverse

        return reverse("trade-deal-document-download", kwargs={"store_id": obj.deal.store_id, "pk": obj.deal_id, "did": obj.pk})

    def create(self, validated_data):
        """ساخت؛ نامِ اصلیِ فایل ثبت می‌شود."""
        f = validated_data.get("file")
        if f is not None:
            validated_data["original_name"] = os.path.basename(f.name)[:200]
        return super().create(validated_data)

    def update(self, instance, validated_data):
        """ویرایش؛ اگر فایلِ تازه آمد نامِ اصلی را به‌روز و فایلِ قبلی را از دیسک پاک می‌کند."""
        f = validated_data.get("file")
        old = instance.file.name if (f is not None and instance.file) else ""
        if f is not None:
            validated_data["original_name"] = os.path.basename(f.name)[:200]
        out = super().update(instance, validated_data)
        if old and old != out.file.name:
            out.file.storage.delete(old)
        return out

    def get_kind_title(self, obj) -> str:
        """عنوانِ فارسیِ نوعِ سند."""
        from .stages import DOC_TYPES

        return DOC_TYPES.get(obj.kind, DOC_TYPES["other"])["fa"]

    def validate_file(self, f):
        """فقط پسوندهای مجاز و حداکثر ۱۰ مگابایت."""
        if f is None:
            return f
        if os.path.splitext(f.name)[1].lower() not in ALLOWED_EXT:
            raise serializers.ValidationError("این نوعِ فایل مجاز نیست (pdf، تصویر، اکسل، ورد، txt، zip).")
        if f.size > MAX_UPLOAD:
            raise serializers.ValidationError("حجمِ فایل نباید از ۱۰ مگابایت بیشتر باشد.")
        return f


class ComplianceSer(TradeModelSerializer):
    """بندِ چک‌لیستِ انطباق."""

    class Meta:
        """همهٔ فیلدها جز deal."""

        model = ComplianceItem
        exclude = ("deal",)
        read_only_fields = ("key",)


class EventSer(TradeModelSerializer):
    """رویدادِ تاریخچهٔ پرونده با نامِ کاربر."""

    user_name = serializers.CharField(source="user.username", read_only=True, default="")

    class Meta:
        """فیلدهای رویداد."""

        model = DealEvent
        fields = ("id", "at", "kind", "text", "data", "user_name")


class GeneratedSer(TradeModelSerializer):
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


class ContainerSer(TradeModelSerializer):
    """کانتینرِ محموله."""

    type_name = serializers.CharField(source="type.name_fa", read_only=True, default="")

    class Meta:
        """همهٔ فیلدها جز shipment."""

        model = ShipmentContainer
        exclude = ("shipment",)


class MilestoneSer(TradeModelSerializer):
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

    def validate(self, attrs):
        """ETA پیش از ETD نباشد و ATA پیش از ATD نباشد؛ وزن، حجم و کرایه منفی نباشند؛ محموله باید به پرونده‌ای از همین فروشگاه وصل باشد."""
        attrs = super().validate(attrs)
        pairs = (("etd", "eta", "ETA (زمانِ رسیدن) پیش از ETD (زمانِ حرکت) است."), ("atd", "ata", "ATA (رسیدنِ واقعی) پیش از ATD (حرکتِ واقعی) است."))
        for a, b, msg in pairs:
            x = attrs.get(a, getattr(self.instance, a, None))
            y = attrs.get(b, getattr(self.instance, b, None))
            if x and y and y < x:
                raise serializers.ValidationError({b: msg})
        _check_non_negative(attrs, ("gross_weight_kg", "وزنِ ناخالص"), ("volume_cbm", "حجم"), ("freight_amount", "کرایه"))
        return attrs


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


class LcDocSer(TradeModelSerializer):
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

    def validate(self, attrs):
        """مبلغ منفی نباشد؛ رواداری ۰ تا ۱۰۰؛ انقضا پیش از گشایش نباشد؛ آخرین مهلتِ بارگیری پس از انقضا نباشد."""
        attrs = super().validate(attrs)
        _check_non_negative(attrs, ("amount", "مبلغِ اعتبار"))
        tol = attrs.get("tolerance_pct")
        if tol is not None and not 0 <= tol <= 100:
            raise serializers.ValidationError({"tolerance_pct": "رواداری باید بین ۰ و ۱۰۰ باشد."})
        issue = attrs.get("issue_date", getattr(self.instance, "issue_date", None))
        exp = attrs.get("expiry_date", getattr(self.instance, "expiry_date", None))
        last = attrs.get("latest_shipment_date", getattr(self.instance, "latest_shipment_date", None))
        if issue and exp and exp < issue:
            raise serializers.ValidationError({"expiry_date": "تاریخِ انقضا پیش از تاریخِ گشایش است."})
        if last and exp and last > exp:
            raise serializers.ValidationError({"latest_shipment_date": "آخرین مهلتِ بارگیری پس از انقضای اعتبار است."})
        return attrs


class SettlementSer(TradeModelSerializer):
    """تسویهٔ تعهدِ ارزی."""

    class Meta:
        """همهٔ فیلدها جز commitment."""

        model = CommitmentSettlement
        exclude = ("commitment",)

    def validate_amount(self, v):
        """مبلغِ تسویه باید مثبت باشد."""
        if v is None or v <= 0:
            raise serializers.ValidationError("مبلغِ تسویه باید بزرگ‌تر از صفر باشد.")
        return v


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

    def validate_amount(self, v):
        """مبلغِ تعهد باید مثبت باشد (تعهدِ صفر بی‌معنی است و بلافاصله «تسویه‌شده» می‌شد)."""
        if v is None or v <= 0:
            raise serializers.ValidationError("مبلغِ تعهد باید بزرگ‌تر از صفر باشد.")
        return v


class RateSer(TradeModelSerializer):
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
        """پیشوندِ HS فقط رقم و ۴ تا ۱۲ رقمی؛ رقم‌های فارسی/عربی به لاتین برمی‌گردند (تا جست‌وجوی «۳۹۰۱» و «3901» یکی باشد)."""
        from . import services

        d = services.hs_digits(v)
        if not 4 <= len(d) <= 12:
            raise serializers.ValidationError("پیشوندِ HS باید ۴ تا ۱۲ رقم باشد.")
        return d

    def validate_country(self, v):
        """کشورِ ایران (IR) همان «کشورِ خالی» است (تعرفهٔ ایران): یک شکلِ استاندارد ذخیره می‌شود تا جست‌وجو و یکتایی دو شکل نداشته باشد."""
        from . import services

        return None if v is not None and services.is_iran(v) else v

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
        """عوارض فهرستی از {name, pct|amount, base} با مبنای مجاز؛ درصد یا مبلغِ منفی/بیش‌ازحد رد می‌شود."""
        if v is not None and not isinstance(v, list):
            raise serializers.ValidationError("عوارض باید فهرست باشد.")
        for x in v or []:
            if not isinstance(x, dict) or x.get("base", "customs_value") not in ("customs_value", "duty", "duty_total", "fixed"):
                raise serializers.ValidationError("هر عوارض باید {name, pct, base} با مبنای معتبر باشد.")
            from .calc import CalcError, dec

            try:
                val = dec(x.get("amount") if x.get("base") == "fixed" else x.get("pct"), Decimal("0"), "عوارض")
            except CalcError as e:
                raise serializers.ValidationError(str(e))
            if val < 0 or (x.get("base") != "fixed" and val > 1000):
                raise serializers.ValidationError("درصدِ عوارض باید بین ۰ و ۱۰۰۰ و مبلغِ ثابت نامنفی باشد.")
        return v or []

    def validate_customs_duty_pct(self, v):
        """حقوقِ گمرکی بین ۰ و ۱۰۰۰ درصد."""
        return _pct_range(v, "حقوقِ گمرکی", 1000)

    def validate_commercial_profit_pct(self, v):
        """سودِ بازرگانی بین ۰ و ۱۰۰۰ درصد."""
        return _pct_range(v, "سودِ بازرگانی", 1000)

    def validate_vat_pct(self, v):
        """ارزش‌افزوده بین ۰ و ۱۰۰ درصد (خالی = پیش‌فرض)."""
        return _pct_range(v, "ارزش‌افزوده")


class EstimateSer(StoreScoped):
    """برآوردِ ذخیره‌شده از ماشین‌حساب."""

    store_fks = ("deal",)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = CostEstimate
        exclude = ("store",)
        read_only_fields = ("created_by", "created_at")

    def validate_inputs(self, v):
        """ورودیِ برآورد باید یک شیء (کلید و مقدار) باشد."""
        if not isinstance(v, dict):
            raise serializers.ValidationError("ورودی‌ها باید یک شیءِ JSON باشد.")
        return v

    def validate_result(self, v):
        """خروجیِ برآورد باید یک شیء (کلید و مقدار) باشد."""
        if not isinstance(v, dict):
            raise serializers.ValidationError("نتیجه باید یک شیءِ JSON باشد.")
        return v


class MarketSer(StoreScoped):
    """بازارشناسی با نمرهٔ محاسبه‌شده."""

    store_fks = ("product",)
    country_name = serializers.CharField(source="country.name_fa", read_only=True, default="")

    class Meta:
        """همهٔ فیلدها جز store."""

        model = MarketStudy
        exclude = ("store",)
        read_only_fields = ("total_score", "created_at", "updated_at")

    def validate_scores(self, v):
        """امتیازها دیکشنریِ معیار ⇐ عددِ ۱ تا ۵ است (معیارِ ناشناخته یا امتیازِ نامعتبر رد می‌شود)."""
        from . import calc

        if v in (None, ""):
            return {}
        if not isinstance(v, dict):
            raise serializers.ValidationError("امتیازها باید شیءِ «معیار ⇐ عدد» باشد.")
        unknown = [k for k in v if k not in calc.MARKET_CRITERIA]
        if unknown:
            raise serializers.ValidationError("معیارِ ناشناخته: " + "، ".join(map(str, unknown)))
        try:
            calc.market_score(v)
        except calc.CalcError as e:
            raise serializers.ValidationError(str(e))
        return v


# ------------------------------------------------------------------ مرجع و آموزش

class CountrySer(TradeModelSerializer):
    """کشور؛ `id` همان مقداری است که فیلدهای `country`/`origin_country`/... در نوشتن می‌خواهند (کدِ iso2 هم پذیرفته می‌شود)."""

    class Meta:
        """فیلدهای کشور."""

        model = Country
        fields = ("id", "iso2", "iso3", "name_fa", "name_en", "region", "currency_code", "note_fa")


class CurrencySer(TradeModelSerializer):
    """ارز؛ `id` همان مقداری است که فیلدهای `currency`/`price_currency`/... در نوشتن می‌خواهند (کدِ سه‌حرفی هم پذیرفته می‌شود)."""

    class Meta:
        """فیلدهای ارز."""

        model = Currency
        fields = ("id", "code", "name_fa", "name_en", "symbol", "decimals")


class IncotermSer(TradeModelSerializer):
    """اینکوترمز؛ `id` همان مقداری است که فیلدِ `incoterm` در نوشتن می‌خواهد (کدِ سه‌حرفی هم پذیرفته می‌شود)."""

    class Meta:
        """همهٔ فیلدها."""

        model = Incoterm
        fields = ("id", "code", "name_en", "name_fa", "mode", "rank", "summary_fa", "risk_transfer_fa", "cost_transfer_fa", "insurance_fa", "duties", "components", "advice_fa")


class ContainerTypeSer(TradeModelSerializer):
    """نوعِ کانتینر."""

    class Meta:
        """همهٔ فیلدها."""

        model = ContainerType
        fields = ("id", "code", "name_fa", "length_m", "width_m", "height_m", "volume_cbm", "max_payload_kg", "source", "note_fa")


class RegParamSer(TradeModelSerializer):
    """پارامترِ مقرراتی با منبع و تاریخِ آخرین بررسی (فقط‌خواندنی در API)."""

    class Meta:
        """همهٔ فیلدها."""

        model = RegParam
        fields = ("key", "title_fa", "value_num", "value_text", "unit", "source_title", "source_url", "last_checked", "confidence", "note_fa", "volatile")


class HsSectionSer(TradeModelSerializer):
    """بخشِ HS."""

    chapter_count = serializers.IntegerField(source="chapters.count", read_only=True)

    class Meta:
        """فیلدها."""

        model = HsSection
        fields = ("code", "name_en", "name_fa", "order", "chapter_count")


class HsChapterSer(TradeModelSerializer):
    """فصلِ HS."""

    section = serializers.CharField(source="section.code", read_only=True)

    class Meta:
        """فیلدها."""

        model = HsChapter
        fields = ("code", "section", "name_en", "name_fa")


class HsHeadingSer(TradeModelSerializer):
    """سرفصلِ چهاررقمیِ HS."""

    chapter = serializers.CharField(source="chapter.code", read_only=True)

    class Meta:
        """فیلدها."""

        model = HsHeading
        fields = ("code", "chapter", "name_en", "name_fa", "keywords_fa")


class GlossarySer(TradeModelSerializer):
    """واژهٔ واژه‌نامه."""

    class Meta:
        """همهٔ فیلدها."""

        model = GlossaryTerm
        fields = ("key", "term_fa", "term_en", "abbreviation", "category", "definition_fa", "example_fa", "see_also")


class HelpSer(TradeModelSerializer):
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


class LessonSer(TradeModelSerializer):
    """درسِ کامل."""

    module = serializers.CharField(source="module.key", read_only=True)

    class Meta:
        """همهٔ فیلدها."""

        model = Lesson
        fields = ("key", "module", "order", "title_fa", "minutes", "body", "example", "key_points", "changing_facts", "glossary_keys", "tool_hint")
