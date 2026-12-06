"""سریالایزرهای مدل‌های افزودهٔ بخشِ تجارت (نمایشگاه، استعلام و پیشنهاد، اظهارنامهٔ گمرکی، هزینهٔ پرونده، قیمت و آمارِ بازار).

مثلِ `serializers.py`: `store` از context (URL) می‌آید و هر ارجاع (پرونده، طرف، کالا، محموله) باید از همین فروشگاه باشد.
"""
from __future__ import annotations

from rest_framework import serializers

from . import services
from .models_ext import CustomsDeclaration, DealCost, PriceObservation, Rfq, RfqOffer, TradeFair, TradeFlow
from .serializers import StoreScoped, TradeModelSerializer


class FairSer(StoreScoped):
    """نمایشگاهِ تجاری با نامِ کشور و تعدادِ طرف‌هایی که از آن‌جا آمده‌اند."""

    country_name = serializers.CharField(source="country.name_fa", read_only=True, default="")
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    party_count = serializers.IntegerField(source="parties.count", read_only=True)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = TradeFair
        exclude = ("store",)
        read_only_fields = ("created_at", "updated_at")

    def validate(self, attrs):
        """پایانِ نمایشگاه نباید پیش از شروعش باشد؛ حداقل یکی از نام‌ها لازم است."""
        attrs = super().validate(attrs)
        s = attrs.get("start_on", getattr(self.instance, "start_on", None))
        e = attrs.get("end_on", getattr(self.instance, "end_on", None))
        if s and e and e < s:
            raise serializers.ValidationError({"end_on": "تاریخِ پایان پیش از شروع است."})
        fa = attrs.get("name_fa", getattr(self.instance, "name_fa", ""))
        en = attrs.get("name_en", getattr(self.instance, "name_en", ""))
        if not (fa or en):
            raise serializers.ValidationError({"name_fa": "نامِ نمایشگاه (فارسی یا انگلیسی) لازم است."})
        return attrs


class RfqOfferSer(TradeModelSerializer):
    """پیشنهادِ یک طرف به استعلام (نام و ارز و اینکوترمز برای نمایش)."""

    party_label = serializers.SerializerMethodField()
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    incoterm_code = serializers.CharField(source="incoterm.code", read_only=True, default="")

    class Meta:
        """همهٔ فیلدها جز rfq (از URL)؛ انتخاب فقط با کنشِ select."""

        model = RfqOffer
        exclude = ("rfq",)
        read_only_fields = ("is_selected", "created_at", "updated_at")

    def get_party_label(self, obj) -> str:
        """نامِ طرف یا نامِ دستی."""
        return str(obj)

    def validate_party(self, v):
        """طرف باید از همین فروشگاه باشد."""
        store = self.context.get("store")
        if v is not None and store is not None and v.store_id != store.id:
            raise serializers.ValidationError("این طرف از فروشگاهِ دیگری است.")
        return v

    def validate(self, attrs):
        """قیمتِ کل نباید منفی باشد؛ یا طرف یا نامِ دستی لازم است."""
        total = attrs.get("total_price", getattr(self.instance, "total_price", None))
        if total is not None and total < 0:
            raise serializers.ValidationError({"total_price": "قیمت نمی‌تواند منفی باشد."})
        extra = attrs.get("extra_cost", getattr(self.instance, "extra_cost", None))
        if extra is not None and extra < 0:
            raise serializers.ValidationError({"extra_cost": "هزینهٔ جاافتاده نمی‌تواند منفی باشد."})
        rate = attrs.get("rate_irr")
        if rate is not None and rate <= 0:
            raise serializers.ValidationError({"rate_irr": "نرخ باید مثبت باشد."})
        party = attrs.get("party", getattr(self.instance, "party", None))
        name = attrs.get("party_name", getattr(self.instance, "party_name", ""))
        if not party and not name:
            raise serializers.ValidationError({"party_name": "پیشنهاددهنده را از فهرستِ طرف‌ها انتخاب کنید یا نامش را بنویسید."})
        return attrs


class RfqSer(StoreScoped):
    """استعلام با شمارنده‌ها (تعدادِ پیشنهاد و پیشنهادِ برگزیده)؛ شماره و وضعیتِ «تصمیم گرفته شد» از سرور می‌آید."""

    store_fks = ("deal", "product")
    deal_number = serializers.CharField(source="deal.number", read_only=True, default="")
    incoterm_code = serializers.CharField(source="incoterm.code", read_only=True, default="")
    offer_count = serializers.IntegerField(source="offers.count", read_only=True)
    selected_offer = serializers.SerializerMethodField()

    class Meta:
        """همهٔ فیلدها جز store."""

        model = Rfq
        exclude = ("store",)
        read_only_fields = ("number", "created_at", "updated_at")

    def get_selected_offer(self, obj):
        """شناسهٔ پیشنهادِ برگزیده (یا None)."""
        o = obj.offers.filter(is_selected=True).first()
        return o.pk if o else None

    def validate_status(self, v):
        """«تصمیم گرفته شد» فقط با انتخابِ یک پیشنهاد (کنشِ select) ثبت می‌شود."""
        if v == "decided" and (self.instance is None or not self.instance.offers.filter(is_selected=True).exists()):
            raise serializers.ValidationError("ابتدا یکی از پیشنهادها را برگزینید.")
        return v

    def validate(self, attrs):
        """مقدار نباید منفی باشد؛ مهلتِ پاسخ نباید پیش از تاریخِ ارسال باشد."""
        attrs = super().validate(attrs)
        qty = attrs.get("qty")
        if qty is not None and qty < 0:
            raise serializers.ValidationError({"qty": "مقدار نمی‌تواند منفی باشد."})
        sent = attrs.get("sent_on", getattr(self.instance, "sent_on", None))
        due = attrs.get("due_on", getattr(self.instance, "due_on", None))
        if sent and due and due < sent:
            raise serializers.ValidationError({"due_on": "مهلتِ پاسخ پیش از تاریخِ ارسال است."})
        return attrs


class CustomsSer(StoreScoped):
    """اظهارنامهٔ گمرکی با شمارهٔ پرونده و جمعِ حقوق و عوارض."""

    store_fks = ("deal", "shipment", "broker")
    deal_number = serializers.CharField(source="deal.number", read_only=True, default="")
    broker_name = serializers.CharField(source="broker.display_name", read_only=True, default="")
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    total_charges_irr = serializers.DecimalField(max_digits=26, decimal_places=0, read_only=True)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = CustomsDeclaration
        exclude = ("store",)
        read_only_fields = ("created_at", "updated_at")

    def validate(self, attrs):
        """محموله باید مالِ همین پرونده باشد؛ مبلغ‌ها منفی نباشند؛ ترتیبِ تاریخ‌ها (ثبت ≤ ترخیص) درست باشد."""
        attrs = super().validate(attrs)
        deal = attrs.get("deal", getattr(self.instance, "deal", None))
        ship = attrs.get("shipment", getattr(self.instance, "shipment", None))
        if ship is not None and deal is not None and ship.deal_id != deal.pk:
            raise serializers.ValidationError({"shipment": "این محموله مالِ این پرونده نیست."})
        for f in ("customs_value_irr", "duty_irr", "commercial_profit_irr", "vat_irr", "other_charges_irr"):
            v = attrs.get(f)
            if v is not None and v < 0:
                raise serializers.ValidationError({f: "مبلغ نمی‌تواند منفی باشد."})
        lodged = attrs.get("lodged_on", getattr(self.instance, "lodged_on", None))
        rel = attrs.get("released_on", getattr(self.instance, "released_on", None))
        if lodged and rel and rel < lodged:
            raise serializers.ValidationError({"released_on": "تاریخِ ترخیص پیش از تاریخِ ثبت است."})
        return attrs


class CostSer(StoreScoped):
    """هزینهٔ پرونده؛ مبلغِ ریالی و «نرخ پیدا نشد» فقط‌خواندنی‌اند (از سرور محاسبه می‌شوند)."""

    store_fks = ("deal", "party")
    deal_number = serializers.CharField(source="deal.number", read_only=True, default="")
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        """همهٔ فیلدها جز store."""

        model = DealCost
        exclude = ("store",)
        read_only_fields = ("amount_irr", "rate_missing", "created_at", "updated_at")

    def validate(self, attrs):
        """مبلغ نباید منفی باشد و نرخ باید مثبت باشد."""
        attrs = super().validate(attrs)
        a = attrs.get("amount")
        if a is not None and a < 0:
            raise serializers.ValidationError({"amount": "مبلغ نمی‌تواند منفی باشد."})
        r = attrs.get("rate_irr")
        if r is not None and r <= 0:
            raise serializers.ValidationError({"rate_irr": "نرخ باید مثبت باشد."})
        return attrs


class PriceSer(StoreScoped):
    """قیمتِ دیده‌شده در بازار."""

    store_fks = ("product",)
    country_name = serializers.CharField(source="country.name_fa", read_only=True, default="")
    currency_code = serializers.CharField(source="currency.code", read_only=True, default="")
    incoterm_code = serializers.CharField(source="incoterm.code", read_only=True, default="")

    class Meta:
        """همهٔ فیلدها جز store."""

        model = PriceObservation
        exclude = ("store",)
        read_only_fields = ("created_at", "updated_at")

    def validate_price(self, v):
        """قیمت باید مثبت باشد."""
        if v is not None and v <= 0:
            raise serializers.ValidationError("قیمت باید مثبت باشد.")
        return v

    def validate_hs_code(self, v):
        """کدِ HS فقط رقم (نقطه و فاصله حذف می‌شود؛ رقمِ فارسی به لاتین برمی‌گردد) و حداکثر ۱۲ رقم."""
        d = services.hs_digits(v)
        if v and not 2 <= len(d) <= 12:
            raise serializers.ValidationError("کدِ HS باید ۲ تا ۱۲ رقم باشد.")
        return d


class FlowSer(StoreScoped):
    """آمارِ تجارتِ یک کشور و کد."""

    country_iso2 = serializers.CharField(source="country.iso2", read_only=True)
    country_name = serializers.CharField(source="country.name_fa", read_only=True)
    partner_iso2 = serializers.CharField(source="partner.iso2", read_only=True, default="")

    class Meta:
        """همهٔ فیلدها جز store."""

        model = TradeFlow
        exclude = ("store",)
        read_only_fields = ("created_at", "updated_at")

    def validate_hs_code(self, v):
        """کدِ HS دو تا شش رقم (رقمِ فارسی به لاتین برمی‌گردد)."""
        d = services.hs_digits(v)
        if not 2 <= len(d) <= 6:
            raise serializers.ValidationError("کدِ HS باید ۲ تا ۶ رقم باشد.")
        return d

    def validate_year(self, v):
        """سالِ میلادیِ معقول (۱۹۸۸ تا ۲۱۰۰)."""
        if not 1988 <= v <= 2100:
            raise serializers.ValidationError("سال باید میلادی و بین ۱۹۸۸ و ۲۱۰۰ باشد.")
        return v

    def validate_value_usd(self, v):
        """ارزش نباید منفی باشد."""
        if v is not None and v < 0:
            raise serializers.ValidationError("ارزش نمی‌تواند منفی باشد.")
        return v

    def validate(self, attrs):
        """کشورِ شریک نباید همان کشورِ گزارش‌دهنده باشد."""
        attrs = super().validate(attrs)
        c = attrs.get("country", getattr(self.instance, "country", None))
        p = attrs.get("partner", getattr(self.instance, "partner", None))
        if c and p and c.pk == p.pk:
            raise serializers.ValidationError({"partner": "کشورِ شریک با کشورِ گزارش‌دهنده یکی است."})
        return attrs
