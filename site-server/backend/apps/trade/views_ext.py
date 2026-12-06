"""API افزودهٔ بخشِ تجارت (همه زیرِ `/api/v1/stores/<store_id>/trade/…`): نمایشگاه، استعلام و پیشنهاد، اظهارنامهٔ گمرکی، هزینهٔ پرونده، قیمت و آمارِ بازار.

از همان پایه‌های `views.py` (`StoreView`، `CrudList`، `CrudDetail`) استفاده می‌کند: مالک/مدیر می‌نویسند، بیننده می‌خواند، پشتیبان/بازاریاب هیچ، غیرعضو ۴۰۴.
مسیرها و بدنه‌ها: docs/trade/API-fa.md.
"""
from __future__ import annotations

import datetime as dt

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from . import calc, demo, services, services_ext as sx
from .models_core import Deal
from .models_ext import CustomsDeclaration, DealCost, PriceObservation, Rfq, RfqOffer, TradeFair, TradeFlow
from .serializers_ext import CostSer, CustomsSer, FairSer, FlowSer, PriceSer, RfqOfferSer, RfqSer
from .views import CrudDetail, CrudList, StoreView, fail, get_deal
from . import inputs  # اعتبارسنجیِ ورودی (شناسه/سال/مبلغ) ⇒ ۴۰۰ به‌جای ۵۰۰


class FairsView(CrudList):
    """GET/POST `fairs/`: نمایشگاه‌ها (فیلتر: status، country، role، `upcoming=1` برای نمایشگاه‌های از امروز به بعد)."""

    model, serializer = TradeFair, FairSer
    search = ("name_fa", "name_en", "city", "sector")
    filters = {"status": "status", "country": "country__iso2", "role": "role"}
    ordering = ("start_on", "-id")

    def queryset(self, store, request, **kw):
        """همهٔ نمایشگاه‌های فروشگاه؛ با `?upcoming=1` فقط آن‌هایی که هنوز تمام نشده‌اند."""
        qs = super().queryset(store, request, **kw)
        if request.query_params.get("upcoming"):
            qs = sx.upcoming_fairs(store)
        return qs


class FairView(CrudDetail):
    """یک نمایشگاه: GET/PATCH/DELETE `fairs/<pk>/` (حذفِ نمایشگاه آشناییِ طرف‌ها را خالی می‌کند، خودِ طرف‌ها می‌مانند)."""

    model, serializer = TradeFair, FairSer


class RfqsView(CrudList):
    """GET/POST `rfqs/`: استعلام‌ها (فیلتر: kind، status، deal)؛ شماره خودکار RFQ-سال-چهاررقمی."""

    model, serializer = Rfq, RfqSer
    search = ("number", "title", "description")
    filters = {"kind": "kind", "status": "status", "deal": "deal_id"}
    ordering = ("-created_at", "-id")

    def create(self, request, store, ser, **kw):
        """ذخیره با شمارهٔ بعدی و وضعیتِ اولیهٔ مجاز (پیش‌نویس/فرستاده‌شده)."""
        if ser.validated_data.get("status") in ("decided",):
            raise services.TradeError("ابتدا پیشنهاد ثبت و برگزیده شود.", "bad_status")
        return ser.save(store=store, number=sx.next_rfq_number(store))


class RfqView(CrudDetail):
    """یک استعلام همراه با پیشنهادها: GET/PATCH/DELETE `rfqs/<pk>/`."""

    model, serializer = Rfq, RfqSer

    def get(self, request, store_id, pk, **kw):
        """جزئیاتِ استعلام + فهرستِ پیشنهادها."""
        store = self.store(request, store_id)
        o = self.obj(store, pk)
        data = RfqSer(o, context=self.ctx(request, store)).data
        data["offers"] = RfqOfferSer(o.offers.all(), many=True, context=self.ctx(request, store)).data
        return Response(data)


class RfqOffersView(StoreView):
    """GET/POST `rfqs/<pk>/offers/`: فهرست و ثبتِ پیشنهاد؛ ثبتِ پیشنهاد استعلامِ «پیش‌نویس/فرستاده‌شده» را «در حالِ مقایسه» می‌کند."""

    def get(self, request, store_id, pk):
        """پیشنهادهای این استعلام."""
        store = self.store(request, store_id)
        rfq = get_object_or_404(Rfq, pk=pk, store=store)
        return Response(RfqOfferSer(rfq.offers.all(), many=True, context=self.ctx(request, store)).data)

    @transaction.atomic
    def post(self, request, store_id, pk):
        """پیشنهادِ تازه (قیمتِ کل، ارز، شرایط)."""
        store = self.store(request, store_id)
        rfq = get_object_or_404(Rfq, pk=pk, store=store)
        if rfq.status == "cancelled":
            return fail("استعلامِ لغوشده پیشنهادِ تازه نمی‌پذیرد.", "rfq_cancelled")
        ser = RfqOfferSer(data=request.data, context=self.ctx(request, store))
        ser.is_valid(raise_exception=True)
        o = ser.save(rfq=rfq)
        if rfq.status in ("draft", "sent"):
            rfq.status = "comparing"
            rfq.save(update_fields=["status", "updated_at"])
        return Response(RfqOfferSer(o, context=self.ctx(request, store)).data, status=status.HTTP_201_CREATED)


class RfqOfferView(StoreView):
    """GET/PATCH/DELETE `rfqs/<pk>/offers/<oid>/`: یک پیشنهاد؛ حذفِ پیشنهادِ برگزیده، استعلام را به «در حالِ مقایسه» برمی‌گرداند."""

    def offer(self, store, pk, oid) -> tuple[Rfq, RfqOffer]:
        """استعلام و پیشنهاد را از همین فروشگاه می‌گیرد (۴۰۴ اگر نبود)."""
        rfq = get_object_or_404(Rfq, pk=pk, store=store)
        return rfq, get_object_or_404(RfqOffer, pk=oid, rfq=rfq)

    def get(self, request, store_id, pk, oid):
        """جزئیاتِ پیشنهاد."""
        store = self.store(request, store_id)
        return Response(RfqOfferSer(self.offer(store, pk, oid)[1], context=self.ctx(request, store)).data)

    def patch(self, request, store_id, pk, oid):
        """ویرایشِ بخشی."""
        store = self.store(request, store_id)
        _, o = self.offer(store, pk, oid)
        ser = RfqOfferSer(o, data=request.data, partial=True, context=self.ctx(request, store))
        ser.is_valid(raise_exception=True)
        return Response(RfqOfferSer(ser.save(), context=self.ctx(request, store)).data)

    def delete(self, request, store_id, pk, oid):
        """حذف؛ اگر برگزیده بود وضعیتِ استعلام به «در حالِ مقایسه» برمی‌گردد."""
        store = self.store(request, store_id)
        rfq, o = self.offer(store, pk, oid)
        was = o.is_selected
        o.delete()
        if was and rfq.status == "decided":
            rfq.status = "comparing"
            rfq.save(update_fields=["status", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class RfqSelectView(StoreView):
    """POST `rfqs/<pk>/offers/<oid>/select/`: این پیشنهاد را برمی‌گزیند (فقط یکی در هر استعلام)."""

    @transaction.atomic
    def post(self, request, store_id, pk, oid):
        """پیشنهاد را برمی‌گزیند و استعلام را «تصمیم گرفته شد» می‌کند."""
        store = self.store(request, store_id)
        rfq = get_object_or_404(Rfq, pk=pk, store=store)
        offer = get_object_or_404(RfqOffer, pk=oid, rfq=rfq)
        sx.select_offer(rfq, offer, request.user)
        return Response(RfqSer(rfq, context=self.ctx(request, store)).data)


class RfqCompareView(StoreView):
    """GET `rfqs/<pk>/compare/`: مقایسهٔ پیشنهادها به ریالِ هم‌پایه (ارزان‌ترین، سریع‌ترین، هشدارها)؛ چیزی نمی‌نویسد (بیننده هم می‌تواند)."""

    def get(self, request, store_id, pk):
        """جدولِ مقایسه."""
        store = self.store(request, store_id)
        rfq = get_object_or_404(Rfq, pk=pk, store=store)
        return Response(calc.jsonable(sx.compare_offers(rfq)))


class CustomsView(CrudList):
    """GET/POST `customs/`: اظهارنامه‌های گمرکی (فیلتر: deal، status، lane، procedure)."""

    model, serializer = CustomsDeclaration, CustomsSer
    search = ("declaration_no", "cotage_no", "customs_office", "hs_code")
    filters = {"deal": "deal_id", "status": "status", "lane": "lane", "procedure": "procedure"}
    ordering = ("-created_at", "-id")


class CustomsItemView(CrudDetail):
    """یک اظهارنامه: GET/PATCH/DELETE `customs/<pk>/`."""

    model, serializer = CustomsDeclaration, CustomsSer


class CostsView(CrudList):
    """GET/POST `costs/`: هزینه‌های پرونده (فیلتر: deal، category، estimate=1|0)؛ مبلغِ ریالی از نرخ محاسبه می‌شود."""

    model, serializer = DealCost, CostSer
    search = ("title", "reference", "note")
    filters = {"deal": "deal_id", "category": "category"}
    ordering = ("deal_id", "category", "id")

    def queryset(self, store, request, **kw):
        """با `?estimate=1` فقط برآوردها و با `?estimate=0` فقط هزینه‌های واقعی."""
        qs = super().queryset(store, request, **kw)
        e = request.query_params.get("estimate")
        if e in ("0", "1"):
            qs = qs.filter(is_estimate=(e == "1"))
        return qs

    def create(self, request, store, ser, **kw):
        """ذخیره و محاسبهٔ ریال."""
        return sx.fill_cost_irr(ser.save(store=store))


class CostView(CrudDetail):
    """یک هزینه: GET/PATCH/DELETE `costs/<pk>/` (پس از ویرایش ریال دوباره حساب می‌شود)."""

    model, serializer = DealCost, CostSer

    def update(self, request, store, o, ser):
        """ذخیره و محاسبهٔ دوبارهٔ ریال."""
        return sx.fill_cost_irr(ser.save())


class CostRecalcView(StoreView):
    """POST `costs/recalc/` {deal?}: ریالِ هزینه‌های «نرخ پیدا نشد» را با آخرین نرخ‌ها دوباره حساب می‌کند (پس از ثبتِ نرخ)."""

    def post(self, request, store_id):
        """برمی‌گرداند {updated, still_missing}."""
        store = self.store(request, store_id)
        qs = DealCost.objects.filter(store=store, rate_missing=True).select_related("currency", "store")
        deal = request.data.get("deal")
        if deal not in (None, ""):
            qs = qs.filter(deal_id=inputs.parse_id(deal, "پرونده"))
        updated = still = 0
        for c in qs:
            sx.fill_cost_irr(c)
            if c.rate_missing:
                still += 1
            else:
                updated += 1
        return Response({"updated": updated, "still_missing": still})


class DealCostVarianceView(StoreView):
    """GET `deals/<pk>/cost-variance/`: برآورد در برابر هزینهٔ واقعیِ پرونده (به‌تفکیکِ دسته) و بهای هر یکای واقعی."""

    def get(self, request, store_id, pk):
        """گزارش."""
        store = self.store(request, store_id)
        return Response(calc.jsonable(sx.cost_variance(get_deal(store, pk))))


class PricesView(CrudList):
    """GET/POST `prices/`: قیمت‌های دیده‌شده (فیلتر: hs (پیشوند)، country، competitor، source_kind)."""

    model, serializer = PriceObservation, PriceSer
    search = ("title", "competitor", "source", "hs_code")
    filters = {"hs": "hs_code__startswith", "country": "country__iso2", "source_kind": "source_kind"}
    ordering = ("-observed_on", "-id")


class PriceView(CrudDetail):
    """یک قیمتِ دیده‌شده: GET/PATCH/DELETE `prices/<pk>/`."""

    model, serializer = PriceObservation, PriceSer


class FlowsView(CrudList):
    """GET/POST `flows/`: آمارِ تجارت (فیلتر: hs (پیشوند)، country، partner، flow، year)."""

    model, serializer = TradeFlow, FlowSer
    search = ("hs_code", "source")
    filters = {"hs": "hs_code__startswith", "country": "country__iso2", "partner": "partner__iso2", "flow": "flow", "year": "year"}
    ordering = ("country_id", "hs_code", "flow", "-year")


class FlowView(CrudDetail):
    """یک ردیفِ آمارِ تجارت: GET/PATCH/DELETE `flows/<pk>/`."""

    model, serializer = TradeFlow, FlowSer


def ext_report(store, name: str, params) -> dict | None:
    """گزارش‌های افزوده را برای `ReportView` می‌سازد: party-funnel | cost-variance (با `?deal=`) | market-intel (با `?hs=&country=`). ناشناخته ⇒ None."""
    if name == "party-funnel":
        return sx.party_funnel(store)
    if name == "cost-variance":
        raw = params.get("deal")
        # بدونِ `?deal=` همان ۴۰۴ِ همیشگی («deal لازم است»)؛ مقدارِ غیرعددی/صفر/بسیار بزرگ ⇒ ۴۰۰ (TradeError)، نه ۵۰۰
        deal_id = 0 if raw in (None, "") else inputs.parse_id(raw, inputs.filter_label("deal"))
        return sx.cost_variance(get_object_or_404(Deal, pk=deal_id, store=store))
    if name == "market-intel":
        return sx.market_intel(store, params.get("hs") or "", params.get("country") or "")
    return None


class DemoView(StoreView):
    """«نمونهٔ آموزشی» — GET `demo/` وضعیت (آیا نمونه هست؟)، POST `demo/` ساختِ دو پروندهٔ نمونه (صادرات آبپاش به عراق، واردات گرانول)، DELETE `demo/` حذفِ فقط ردیف‌های علامت‌دارِ نمونه.

    ساخت و حذف دسترسیِ نوشتن می‌خواهند (مالک/مدیر)؛ دیدنِ وضعیت برای بیننده هم آزاد است. دادهٔ نمونه ساختگی و علامت‌دار است.
    """

    def get(self, request, store_id):
        """وضعیتِ نمونه: `{exists, deals:[…]}`."""
        store = self.store(request, store_id)
        return Response(demo.status(store))

    def post(self, request, store_id):
        """ساختِ نمونه (دوباره‌اجراپذیر: اگر هست ۲۰۰ و `created=false`)."""
        store = self.store(request, store_id)
        out = demo.create_demo(store, request.user)
        return Response(calc.jsonable(out), status=status.HTTP_201_CREATED if out["created"] else status.HTTP_200_OK)

    def delete(self, request, store_id):
        """حذفِ پرونده‌ها، طرف‌ها و کالاهای نمونه؛ شمارشِ حذف‌شده‌ها را می‌دهد."""
        store = self.store(request, store_id)
        return Response(demo.remove_demo(store))
