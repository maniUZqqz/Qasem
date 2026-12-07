"""API پنلِ تجارت (همه زیرِ `/api/v1/stores/<store_id>/trade/…`، دسترسیِ «trade»: مالک و مدیر می‌نویسند، بیننده فقط می‌خواند).

فهرستِ کاملِ مسیرها و بدنه‌ها: `urls.py` و docs/trade/API-fa.md. خطای منطقی: پاسخِ ۴۰۰ به شکلِ {"detail", "error": {"code", "message", "data"}}.
مبلغ‌های Decimal در پاسخِ ماشین‌حساب‌ها به‌صورتِ رشته می‌آیند تا دقت از دست نرود.
"""
from __future__ import annotations

import datetime as dt
import logging
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import FileResponse, HttpResponse, QueryDict
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.stores import access

from . import alerts as alerts_mod, calc, docs_pdf, inputs, params, rates, reports, services, stages as st, textnorm
from .models_core import (
    AlertAck, CommitmentSettlement, ComplianceItem, CostEstimate, CurrencyCommitment, Deal, DealDocument, DealLine, DealTask, ExchangeRate,
    GeneratedDocument, LcDocument, LetterOfCredit, MarketStudy, Party, PartyNote, Payment, Shipment, ShipmentContainer, ShipmentMilestone,
    TariffEntry, TradeProduct,
)
from .models_ref import ContainerType, Currency
from .serializers import (
    CommitmentSer, ComplianceSer, ContainerSer, DealLineSer, DealSer, DocumentSer, EstimateSer, EventSer, GeneratedSer, LcDocSer, LcSer, MarketSer,
    MilestoneSer, PartyNoteSer, PartySer, PaymentSer, ProductSer, RateSer, SettingsSer, SettlementSer, ShipmentSer, StageSer, TariffSer, TaskSer,
)

SAFE = ("GET", "HEAD", "OPTIONS")
log = logging.getLogger(__name__)


def fail(message: str, code: str = "trade", http: int = 400, data: dict | None = None) -> Response:
    """پاسخِ خطای هم‌شکل با بقیهٔ NM: {detail, error: {code, message, data}}."""
    return Response({"detail": message, "error": {"code": code, "message": message, "data": calc.jsonable(data or {})}}, status=http)


def _int(v, default: int, lo: int = 0, hi: int = 1000) -> int:
    """عددِ صحیحِ پارامتر را می‌خواند و در بازهٔ [lo, hi] نگه می‌دارد؛ نامعتبر ⇒ default."""
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


class StoreView(APIView):
    """پایهٔ همهٔ ویوهای فروشگاهیِ تجارت: دسترسی با `access.TRADE`، تبدیلِ TradeError به ۴۰۰ و ابزارهای مشترک."""

    parser_classes = (JSONParser, FormParser, MultiPartParser)

    def store(self, request, store_id, write: bool | None = None):
        """فروشگاه را با سنجشِ دسترسیِ «trade» برمی‌گرداند (خواندن برای همهٔ اعضای مجاز، نوشتن فقط مالک/مدیر).

        `write=None` یعنی «از روی متدِ درخواست»؛ برای کنشِ شخصیِ بی‌اثر بر داده‌ها (مثلاً «دیدم») `write=False` می‌دهند.
        پس از سنجشِ دسترسی، در درخواست‌های نوشتن بدنه باید یک شیء (کلید و مقدار) باشد؛ فهرست/رشته/عدد ⇒ ۴۰۰ (نه ۵۰۰ از `.get` روی فهرست).
        """
        store = access.get_store(request.user, store_id, access.TRADE, write=(request.method not in SAFE) if write is None else write)
        if request.method not in SAFE and not isinstance(request.data, (dict, QueryDict)):
            raise services.TradeError("بدنهٔ درخواست باید یک شیءِ JSON (کلید و مقدار) باشد.", "bad_body")
        return store

    def ctx(self, request, store) -> dict:
        """context برای سریالایزرها."""
        return {"request": request, "store": store}

    def handle_exception(self, exc):
        """TradeError/StageError/CalcError ⇒ ۴۰۰ با پیامِ فارسی؛ بقیه به مدیریتِ پیش‌فرضِ DRF.

        تورِ ایمنیِ آخر: سرریزِ عددی/تاریخ (`OverflowError`)، `InvalidOperation`ِ Decimal و `ValidationError`ِ جنگو که از ورودیِ بدشکل می‌آیند
        هم ۴۰۰ می‌شوند (و در لاگ می‌مانند تا ریشه‌شان دیده شود)؛ مسیرهای شناخته‌شده پیش‌تر خودشان با `inputs.*` اعتبارسنجی می‌کنند.
        """
        if isinstance(exc, services.TradeError):
            return fail(exc.message, exc.code, 400, exc.data)
        if isinstance(exc, calc.CalcError):
            return fail(str(exc), "calc", 400)
        if isinstance(exc, (OverflowError, InvalidOperation, DjangoValidationError)):
            log.warning("trade: ورودیِ نامعتبر ⇒ ۴۰۰ (%s)", type(exc).__name__, exc_info=exc)
            return fail("ورودی نامعتبر یا بیش‌ازحد بزرگ است؛ مقدارها را بررسی کنید.", "bad_input", 400)
        return super().handle_exception(exc)

    def page(self, request, qs, ser_cls, store, default_limit: int = 100):
        """صفحه‌بندیِ ساده با limit/offset ⇒ {count, results}."""
        limit = _int(request.query_params.get("limit"), default_limit, 1, 500)
        offset = _int(request.query_params.get("offset"), 0, 0, 10 ** 9)
        total = qs.count()
        rows = ser_cls(qs[offset: offset + limit], many=True, context=self.ctx(request, store)).data
        return Response({"count": total, "results": rows})


class SettingsView(StoreView):
    """GET/PATCH `settings/`: مشخصاتِ شرکت برای اسناد، پیش‌فرض‌ها، سررسیدِ کارتِ بازرگانی و تنظیمِ دریافتِ نرخ."""

    def get(self, request, store_id):
        """تنظیماتِ جاری. اگر هنوز ثبت نشده، مقدارهای پیش‌فرضِ خالی برمی‌گردد و چیزی در دیتابیس نوشته نمی‌شود (GET نباید بنویسد)؛ ردیف با اولین PATCH ساخته می‌شود."""
        store = self.store(request, store_id)
        return Response(SettingsSer(params.peek_settings(store)).data)

    def patch(self, request, store_id):
        """ویرایشِ بخشی از تنظیمات."""
        store = self.store(request, store_id)
        obj = params.get_settings(store)
        ser = SettingsSer(obj, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data)


class DashboardView(StoreView):
    """GET `dashboard/`: شمارنده‌ها، هشدارهای مهم، تعهدهای باز و محموله‌های نزدیک."""

    def get(self, request, store_id):
        """نمای کلی (همان reports.dashboard)."""
        store = self.store(request, store_id)
        return Response(calc.jsonable(reports.dashboard(store, request.user)))


class AlertsView(StoreView):
    """GET `alerts/`: فهرستِ هشدارهای درون‌برنامه‌ای؛ POST `alerts/ack/`: «دیدم» {key, until?}."""

    def get(self, request, store_id):
        """همهٔ هشدارهای فعال برای این کاربر (دیده‌شده‌ها حذف می‌شوند؛ `?all=1` همه را نشان می‌دهد)."""
        store = self.store(request, store_id)
        user = None if request.query_params.get("all") else request.user
        items = alerts_mod.compute_alerts(store, user)
        lv = request.query_params.get("level")
        if lv:
            items = [a for a in items if a["level"] == lv]
        return Response(calc.jsonable({"count": len(items), "results": items}))

    def post(self, request, store_id):
        """«دیدم»: هشدار با کلیدِ `key` تا تاریخِ `until` (یا تا تغییرِ دلیل) پنهان می‌شود.

        این کار فقط «حالتِ شخصیِ» خودِ کاربر را عوض می‌کند و چیزی از داده‌های فروشگاه را نه؛ پس برای بیننده هم مجاز است (دسترسیِ خواندن کافی است).
        """
        store = self.store(request, store_id, write=False)
        key = inputs.parse_text(request.data.get("key"), "کلیدِ هشدار", 120)
        if not key:
            return fail("کلیدِ هشدار لازم است.", "no_key")
        until = inputs.parse_date(request.data.get("until"), "تاریخِ «تا»")
        AlertAck.objects.update_or_create(store=store, user=request.user, key=key, defaults={"until": until})
        return Response({"ok": True})


# ------------------------------------------------------------------ CRUD عمومی

class CrudList(StoreView):
    """فهرست + ساخت برای یک مدلِ فروشگاهی. زیرکلاس‌ها `model`، `serializer`، `search`، `filters` و `ordering` را می‌گذارند."""

    model = None
    serializer = None
    search: tuple = ()
    filters: dict = {}
    ordering: tuple = ()

    def queryset(self, store, request, **kw):
        """مجموعهٔ پایه (پیش‌فرض: همهٔ ردیف‌های فروشگاه)."""
        return self.model.objects.filter(store=store)

    @staticmethod
    def filter_value(param: str, lookup: str, value: str):
        """مقدارِ یک فیلترِ فهرست را بر پایهٔ نوعِ ستون آماده می‌کند: شناسه (`…_id`) و سال باید عددِ معقول باشند (غیرعددی/بسیار بزرگ ⇒ ۴۰۰ با پیامِ فارسی، نه ۵۰۰)؛ بقیه رشته‌اند."""
        if lookup.endswith("_id"):
            return inputs.parse_id(value, inputs.filter_label(param))
        if lookup == "year":
            return inputs.parse_year(value, inputs.filter_label(param))
        if lookup.startswith("hs_code"):  # «۳۹۰۱» و «3901.2» ⇐ رقم‌های لاتین (وگرنه پیشوندِ فارسی هیچ‌وقت نمی‌خواند)؛ بی‌رقم ⇒ همان متنِ پاک‌شده
            return services.hs_digits(value) or str(value).replace("\x00", "")[:100]
        return str(value).replace("\x00", "")[:100]

    def get(self, request, store_id, **kw):
        """فهرست با فیلتر (طبقِ `filters`)، جست‌وجوی `?q=` در `search` و صفحه‌بندی."""
        store = self.store(request, store_id)
        qs = self.queryset(store, request, **kw)
        for param, lookup in self.filters.items():
            v = request.query_params.get(param)
            if v not in (None, ""):
                qs = qs.filter(**{lookup: self.filter_value(param, lookup, v)})
        q = (request.query_params.get("q") or "").strip()
        if q and self.search:
            qs = textnorm.filter_queryset(qs, self.search, q)  # جست‌وجوی فارسیِ نرمال‌شده (ی/ک عربی، کسره، ZWNJ ...)
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        return self.page(request, qs, self.serializer, store)

    def create(self, request, store, ser, **kw):
        """ذخیرهٔ ردیفِ تازه (زیرکلاس می‌تواند عوض کند)."""
        return ser.save(store=store)

    def post(self, request, store_id, **kw):
        """ساختِ ردیف؛ خروجی: ردیفِ ساخته‌شده (۲۰۱)."""
        store = self.store(request, store_id)
        ser = self.serializer(data=request.data, context=self.ctx(request, store))
        ser.is_valid(raise_exception=True)
        obj = self.create(request, store, ser, **kw)
        return Response(self.serializer(obj, context=self.ctx(request, store)).data, status=status.HTTP_201_CREATED)


class CrudDetail(StoreView):
    """جزئیات/ویرایش/حذفِ یک ردیفِ فروشگاهی (`pk` در URL)."""

    model = None
    serializer = None
    allow_delete = True
    #: اگر درست باشد، ردیفی که جای دیگر به آن ارجاع شده حذف نمی‌شود (۴۰۹) و کاربر به «غیرفعال‌کردن» راهنمایی می‌شود
    protect_in_use = False

    def obj(self, store, pk, **kw):
        """ردیف را از همین فروشگاه می‌گیرد (۴۰۴ اگر نبود)."""
        return get_object_or_404(self.model, pk=pk, store=store)

    def get(self, request, store_id, pk, **kw):
        """جزئیات."""
        store = self.store(request, store_id)
        return Response(self.serializer(self.obj(store, pk, **kw), context=self.ctx(request, store)).data)

    def patch(self, request, store_id, pk, **kw):
        """ویرایشِ بخشی."""
        store = self.store(request, store_id)
        o = self.obj(store, pk, **kw)
        ser = self.serializer(o, data=request.data, partial=True, context=self.ctx(request, store))
        ser.is_valid(raise_exception=True)
        o = self.update(request, store, o, ser)
        return Response(self.serializer(o, context=self.ctx(request, store)).data)

    def update(self, request, store, o, ser):
        """ذخیره؛ زیرکلاس‌ها اثرِ جانبی اضافه می‌کنند."""
        return ser.save()

    def delete(self, request, store_id, pk, **kw):
        """حذف (۲۰۴)."""
        store = self.store(request, store_id)
        if not self.allow_delete:
            return fail("حذفِ این مورد مجاز نیست.", "no_delete", 405)
        o = self.obj(store, pk, **kw)
        if self.protect_in_use:
            used = services.delete_blockers(o)
            if used:
                return fail("این مورد در " + "، ".join(f"{n} {label}" for label, n in used) + " به‌کار رفته و حذفش آن‌ها را بی‌ارجاع می‌کند؛ به‌جای حذف، آن را غیرفعال کنید (is_active=false).",
                            "in_use", 409, {"used_in": [{"label": label, "count": n} for label, n in used]})
        o.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PartiesView(CrudList):
    """GET/POST `parties/`: فهرست (فیلتر: kind، status، country، screening) و ساختِ طرفِ معامله."""

    model, serializer = Party, PartySer
    search = ("name_fa", "name_en", "city", "contact_person", "email")
    filters = {"kind": "kind", "status": "status", "country": "country__iso2", "screening": "screening_status"}
    ordering = ("-created_at",)


class PartyView(CrudDetail):
    """یک طرفِ معامله: خواندن، ویرایش، حذف — GET/PATCH/DELETE `parties/<pk>/`."""

    model, serializer = Party, PartySer
    protect_in_use = True


class PartyNotesView(StoreView):
    """GET/POST `parties/<pk>/notes/`: ثبتِ تماس/ایمیل/جلسه و قدمِ بعد."""

    def get(self, request, store_id, pk):
        """فهرستِ یادداشت‌ها."""
        store = self.store(request, store_id)
        party = get_object_or_404(Party, pk=pk, store=store)
        return Response(PartyNoteSer(party.log.all(), many=True).data)

    def post(self, request, store_id, pk):
        """یادداشتِ تازه؛ اگر طرف هنوز «سرنخ» بود و تماس ثبت شد، وضعیتش «تماس گرفته شد» می‌شود."""
        store = self.store(request, store_id)
        party = get_object_or_404(Party, pk=pk, store=store)
        ser = PartyNoteSer(data=request.data)
        ser.is_valid(raise_exception=True)
        note = ser.save(party=party, created_by=request.user)
        if party.status == "prospect" and note.kind in ("call", "email", "meeting"):
            party.status = "contacted"
            party.save(update_fields=["status", "updated_at"])
        return Response(PartyNoteSer(note).data, status=201)


class PartyNoteView(StoreView):
    """PATCH/DELETE `parties/<pk>/notes/<nid>/` (مثلاً علامتِ «قدمِ بعد انجام شد»)."""

    def patch(self, request, store_id, pk, nid):
        """ویرایش."""
        store = self.store(request, store_id)
        note = get_object_or_404(PartyNote, pk=nid, party__pk=pk, party__store=store)
        ser = PartyNoteSer(note, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        return Response(PartyNoteSer(ser.save()).data)

    def delete(self, request, store_id, pk, nid):
        """حذف."""
        store = self.store(request, store_id)
        get_object_or_404(PartyNote, pk=nid, party__pk=pk, party__store=store).delete()
        return Response(status=204)


class PartyScreeningView(StoreView):
    """POST `parties/<pk>/screening/` {status, note}: ثبتِ نتیجهٔ غربالگریِ انطباق (تاریخِ امروز خودکار)."""

    def post(self, request, store_id, pk):
        """وضعیتِ غربالگری را به‌روز می‌کند؛ «رد شد» طرف را مسدود هم می‌کند."""
        store = self.store(request, store_id)
        party = get_object_or_404(Party, pk=pk, store=store)
        sv = request.data.get("status")
        if not isinstance(sv, str) or sv not in dict(Party.SCREENING):  # فهرست/دیکشنری قابلِ هش نیست ⇒ پیش‌تر ۵۰۰
            return fail("وضعیتِ غربالگری نامعتبر است.", "bad_status")
        party.screening_status, party.screening_note, party.screened_at = sv, str(request.data.get("note") or "")[:300], timezone.localdate()
        if sv == "blocked":
            party.status = "blocked"
        party.save()
        return Response(PartySer(party, context=self.ctx(request, store)).data)


class PartyHistoryView(StoreView):
    """GET `parties/<pk>/history/`: سابقهٔ معامله با این طرف."""

    def get(self, request, store_id, pk):
        """گزارشِ سابقه."""
        store = self.store(request, store_id)
        data = reports.party_history(store, pk)
        if not data:
            return fail("طرف پیدا نشد.", "not_found", 404)
        return Response(calc.jsonable(data))


class ProductsView(CrudList):
    """GET/POST `products/`: کالاهای تجاری (فیلتر: hs؛ جست‌وجو در نام/SKU/HS)."""

    model, serializer = TradeProduct, ProductSer
    search = ("name_fa", "name_en", "sku", "hs_code")
    filters = {"hs": "hs_code__startswith"}
    ordering = ("-created_at",)


class ProductView(CrudDetail):
    """یک کالای تجاری: خواندن، ویرایش، حذف — GET/PATCH/DELETE `products/<pk>/`."""

    model, serializer = TradeProduct, ProductSer
    protect_in_use = True


# ------------------------------------------------------------------ پرونده

class DealsView(CrudList):
    """GET/POST `deals/`: فهرست (فیلتر: direction، status، stage، party) و ساختِ پرونده با برنامهٔ مرحله‌ها."""

    model, serializer = Deal, DealSer
    search = ("number", "title", "party__name_fa", "party__name_en", "registration_no")
    filters = {"direction": "direction", "status": "status", "stage": "stage", "party": "party_id"}
    ordering = ("-created_at", "-id")

    def queryset(self, store, request, **kw):
        """با select_related برای سرعت."""
        return Deal.objects.filter(store=store).select_related("party", "incoterm", "currency")

    def create(self, request, store, ser, **kw):
        """ساختِ پرونده با `services.create_deal` (شماره، مرحله‌ها، کارها، سندها، انطباق)."""
        return services.create_deal(store, request.user, **ser.validated_data)


class DealView(CrudDetail):
    """GET/PATCH/DELETE `deals/<pk>/`. با عوض‌شدنِ روشِ پرداخت/اینکوترمز/حمل، فهرستِ کارها و سندهای لازم خودکار هم‌خوان می‌شود."""

    model, serializer = Deal, DealSer

    def update(self, request, store, o, ser):
        """ذخیره + هم‌خوان‌سازیِ برنامه اگر شرط‌ها عوض شد."""
        before = (o.payment_method, o.incoterm_id, o.transport_mode)
        o = ser.save()
        if (o.payment_method, o.incoterm_id, o.transport_mode) != before:
            services.refresh_plan(o, request.user)
        return o


def get_deal(store, pk) -> Deal:
    """پرونده را از همین فروشگاه می‌گیرد (۴۰۴ اگر نبود)."""
    return get_object_or_404(Deal, pk=pk, store=store)


class DealDetailFullView(StoreView):
    """GET `deals/<pk>/full/`: پرونده + مرحله‌ها + کارها + سندها + انطباق + سطرها در یک پاسخ (برای صفحهٔ پرونده)."""

    def get(self, request, store_id, pk):
        """بسته‌بندیِ کاملِ پرونده."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        c = self.ctx(request, store)
        stages = StageSer(deal.stages.all(), many=True).data
        blockers = {s.key: services.stage_blockers(deal, s.key) for s in deal.stages.filter(status__in=("active", "blocked"))}
        return Response(calc.jsonable({
            "deal": DealSer(deal, context=c).data, "lines": DealLineSer(deal.lines.all(), many=True).data, "stages": stages, "blockers": blockers,
            "tasks": TaskSer(deal.tasks.all(), many=True).data, "documents": DocumentSer(deal.documents.all(), many=True).data,
            "compliance": ComplianceSer(deal.compliance.all(), many=True).data, "events": EventSer(deal.events.all()[:50], many=True).data,
            "lc": LcSer(deal.lc, context=c).data if hasattr(deal, "lc") else None,
            "shipments": ShipmentSer(deal.shipments.all(), many=True, context=c).data, "payments": PaymentSer(deal.payments.all(), many=True, context=c).data,
            "commitments": CommitmentSer(deal.commitments.all(), many=True, context=c).data,
        }))


class DealLinesView(StoreView):
    """سطرهای کالای پرونده: فهرست و افزودن — GET/POST `deals/<pk>/lines/`."""

    def get(self, request, store_id, pk):
        """سطرهای کالا."""
        store = self.store(request, store_id)
        return Response(DealLineSer(get_deal(store, pk).lines.all(), many=True).data)

    @transaction.atomic
    def post(self, request, store_id, pk):
        """افزودنِ سطر؛ اگر `product` داده شود، مشخصاتش (نام، HS، یکا، وزن/حجم) برای فیلدهای خالی پر می‌شود. جمعِ پرونده به‌روز می‌شود."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        prod = None
        if data.get("product"):
            prod = TradeProduct.objects.filter(pk=inputs.parse_id(data.get("product"), "کالا"), store=store).first()
            if prod is None:
                return fail("کالا از این فروشگاه نیست.", "bad_product")
        ser = DealLineSer(data=data)
        ser.is_valid(raise_exception=True)
        extra = {}
        if prod:
            v = ser.validated_data
            qty = v.get("qty") or Decimal("1")
            for f, val in (("description_fa", prod.name_fa), ("description_en", prod.description_en or prod.name_en), ("hs_code", prod.hs_code), ("unit", prod.unit)):
                if not v.get(f) or (f == "unit" and v.get(f) == "pcs"):
                    extra[f] = val
            for f, per in (("net_weight_kg", prod.net_weight_kg), ("gross_weight_kg", prod.gross_weight_kg), ("volume_cbm", prod.volume_cbm)):
                if not v.get(f):
                    extra[f] = per * qty
            if not v.get("unit_price") and prod.list_price is not None:
                extra["unit_price"] = prod.list_price
            if prod.pack_qty and prod.pack_qty > 0 and not v.get("packages"):
                extra["packages"] = min(int((qty / prod.pack_qty).to_integral_value(rounding="ROUND_CEILING")), inputs.MAX_ID)
        line = ser.save(deal=deal, order=deal.lines.count() + 1, **extra)
        services.recalc_totals(deal)
        services.refresh_plan(deal, request.user)
        return Response(DealLineSer(line).data, status=201)


class DealLineView(StoreView):
    """ویرایش یا حذفِ یک سطرِ کالا — PATCH/DELETE `deals/<pk>/lines/<lid>/`."""

    def patch(self, request, store_id, pk, lid):
        """ویرایشِ سطر و به‌روزرسانیِ جمع."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        line = get_object_or_404(DealLine, pk=lid, deal=deal)
        ser = DealLineSer(line, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        line = ser.save()
        services.recalc_totals(deal)
        return Response(DealLineSer(line).data)

    def delete(self, request, store_id, pk, lid):
        """حذفِ سطر."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        get_object_or_404(DealLine, pk=lid, deal=deal).delete()
        services.recalc_totals(deal)
        return Response(status=204)


class StageActionView(StoreView):
    """POST `deals/<pk>/stages/<key>/<action>/`: complete | block | unblock | skip | reopen. بدنه: {note?, reason?, force?}."""

    def post(self, request, store_id, pk, key, action):
        """یکی از کنش‌های ماشینِ مرحله؛ complete/block/unblock فقط روی مرحلهٔ جاری مجازند."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        d = request.data
        if action in ("complete", "block", "unblock") and deal.stage != key:
            raise services.StageError("این مرحله، مرحلهٔ جاری پرونده نیست.", "not_current")
        if action == "complete":
            services.complete_stage(deal, request.user, note=str(d.get("note") or ""), force=bool(d.get("force")))
        elif action == "block":
            services.block_stage(deal, request.user, str(d.get("reason") or ""))
        elif action == "unblock":
            services.unblock_stage(deal, request.user, str(d.get("note") or ""))
        elif action == "skip":
            services.skip_stage(deal, request.user, key, str(d.get("reason") or ""))
        elif action == "reopen":
            services.reopen_stage(deal, request.user, key, str(d.get("reason") or ""))
        else:
            return fail("کنشِ نامعتبر.", "bad_action")
        deal.refresh_from_db()
        return Response(calc.jsonable({"deal": DealSer(deal, context=self.ctx(request, store)).data, "stages": StageSer(deal.stages.all(), many=True).data,
                                       "blockers": {s.key: services.stage_blockers(deal, s.key) for s in deal.stages.filter(status__in=("active", "blocked"))}}))


class StagesView(StoreView):
    """GET `deals/<pk>/stages/`: مرحله‌ها با عنوان، وضعیت، سررسید و موانعِ مرحلهٔ جاری."""

    def get(self, request, store_id, pk):
        """فهرستِ مرحله‌ها."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        return Response(calc.jsonable({"stages": StageSer(deal.stages.all(), many=True).data, "progress": services.progress(deal),
                                       "blockers": {s.key: services.stage_blockers(deal, s.key) for s in deal.stages.filter(status__in=("active", "blocked"))}}))


class DealStatusView(StoreView):
    """تغییرِ وضعیتِ پرونده (باز، متوقف، لغو) با دلیل — POST `deals/<pk>/status/` {status: open|on_hold|cancelled, reason}."""

    def post(self, request, store_id, pk):
        """عوضِ وضعیتِ پرونده (متوقف/لغو/بازکردن)."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        services.set_deal_status(deal, request.user, str(request.data.get("status") or ""), str(request.data.get("reason") or ""))
        return Response(DealSer(deal, context=self.ctx(request, store)).data)


class RefreshPlanView(StoreView):
    """POST `deals/<pk>/refresh-plan/`: کارها و سندهای لازم را با شرایطِ جاری هم‌خوان می‌کند."""

    def post(self, request, store_id, pk):
        """نتیجه: شمارِ افزوده/حذف‌شده‌ها."""
        store = self.store(request, store_id)
        return Response(services.refresh_plan(get_deal(store, pk), request.user))


class DealTasksView(StoreView):
    """GET/POST `deals/<pk>/tasks/` (کارِ دستیِ تازه)."""

    def get(self, request, store_id, pk):
        """فهرست."""
        store = self.store(request, store_id)
        return Response(TaskSer(get_deal(store, pk).tasks.all(), many=True).data)

    def post(self, request, store_id, pk):
        """کارِ دستی؛ `stage_key` پیش‌فرض مرحلهٔ جاری است."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        ser = TaskSer(data=request.data)
        ser.is_valid(raise_exception=True)
        t = ser.save(deal=deal, stage_key=ser.validated_data.get("stage_key") or deal.stage, order=deal.tasks.count() + 100)
        return Response(TaskSer(t).data, status=201)


class DealTaskView(StoreView):
    """PATCH/DELETE `deals/<pk>/tasks/<tid>/` — `done` را با ثبتِ زمان و کاربر عوض می‌کند."""

    def patch(self, request, store_id, pk, tid):
        """ویرایش (و علامتِ انجام‌شد)."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        t = get_object_or_404(DealTask, pk=tid, deal=deal)
        ser = TaskSer(t, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        if "done" in ser.validated_data and ser.validated_data["done"] != t.done:
            services.set_task_done(t, request.user, ser.validated_data["done"])
        rest = {k: v for k, v in ser.validated_data.items() if k != "done"}
        for k, v in rest.items():
            setattr(t, k, v)
        t.save()
        return Response(TaskSer(t).data)

    def delete(self, request, store_id, pk, tid):
        """حذف (کارِ قالب هم قابلِ حذف است؛ با «بازسازیِ برنامه» دوباره می‌آید)."""
        store = self.store(request, store_id)
        get_object_or_404(DealTask, pk=tid, deal=get_deal(store, pk)).delete()
        return Response(status=204)


class DealDocumentsView(StoreView):
    """GET/POST `deals/<pk>/documents/` (آپلود با multipart)."""

    def get(self, request, store_id, pk):
        """فهرست؛ `?stage=` فیلتر."""
        store = self.store(request, store_id)
        qs = get_deal(store, pk).documents.all()
        if request.query_params.get("stage"):
            qs = qs.filter(stage_key=request.query_params["stage"])
        return Response(DocumentSer(qs, many=True).data)

    def post(self, request, store_id, pk):
        """سندِ دستیِ تازه (نوع از DOC_TYPES)."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        ser = DocumentSer(data=request.data)
        ser.is_valid(raise_exception=True)
        kind = ser.validated_data.get("kind")
        if kind not in st.DOC_TYPES:
            return fail("نوعِ سند نامعتبر است.", "bad_kind")
        d = ser.save(deal=deal, stage_key=ser.validated_data.get("stage_key") or deal.stage, title=ser.validated_data.get("title") or st.DOC_TYPES[kind]["fa"])
        return Response(DocumentSer(d).data, status=201)


class DealDocumentView(StoreView):
    """ویرایش یا حذفِ یک سندِ پرونده — PATCH/DELETE `deals/<pk>/documents/<did>/`."""

    def patch(self, request, store_id, pk, did):
        """ویرایش (وضعیت، شماره، تاریخ‌ها، فایل)."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        d = get_object_or_404(DealDocument, pk=did, deal=deal)
        old = d.status
        ser = DocumentSer(d, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        d = ser.save()
        if d.status != old:
            services.log(deal, request.user, "doc", f"سندِ «{d.title or d.kind}»: {d.get_status_display()}", doc=d.pk)
        return Response(DocumentSer(d).data)

    def delete(self, request, store_id, pk, did):
        """حذف (فایلِ آپلودشده هم از دیسک پاک می‌شود)."""
        store = self.store(request, store_id)
        get_object_or_404(DealDocument, pk=did, deal=get_deal(store, pk)).delete()
        return Response(status=204)


class DealDocumentDownloadView(StoreView):
    """GET `deals/<pk>/documents/<did>/download/`: دانلودِ فایلِ آپلودشدهٔ سند؛ فقط برای اعضای مجازِ همین فروشگاه (احرازِ هویت لازم است).

    فایل‌ها در پوشهٔ خصوصیِ `NM_DATA_DIR/trade_private` با نامِ تصادفی نگه داشته می‌شوند و از `/media/` در دسترس نیستند.
    پیش‌فرض دانلود (attachment) است؛ `?inline=1` فقط برای PDF و تصویر نمایش درون‌صفحه‌ای می‌دهد.
    """

    INLINE_OK = (".pdf", ".png", ".jpg", ".jpeg")

    def get(self, request, store_id, pk, did):
        """فایل را با نامِ اصلیِ آپلود برمی‌گرداند (۴۰۴ اگر سند فایل ندارد)."""
        import mimetypes
        import os

        store = self.store(request, store_id)
        d = get_object_or_404(DealDocument, pk=did, deal=get_deal(store, pk))
        if not d.file or not d.file.storage.exists(d.file.name):
            return fail("برای این سند فایلی بارگذاری نشده است.", "no_file", 404)
        name = d.original_name or os.path.basename(d.file.name)
        ext = os.path.splitext(name)[1].lower()
        inline = bool(request.query_params.get("inline")) and ext in self.INLINE_OK
        r = FileResponse(d.file.open("rb"), as_attachment=not inline, filename=name, content_type=mimetypes.guess_type(name)[0] or "application/octet-stream")
        r["X-Content-Type-Options"] = "nosniff"
        r["Cache-Control"] = "private, no-store"
        return r


class ComplianceView(StoreView):
    """GET/POST `deals/<pk>/compliance/` و PATCH/DELETE `deals/<pk>/compliance/<cid>/`."""

    def get(self, request, store_id, pk, cid=None):
        """فهرستِ چک‌لیستِ انطباق."""
        store = self.store(request, store_id)
        return Response(ComplianceSer(get_deal(store, pk).compliance.all(), many=True).data)

    def post(self, request, store_id, pk, cid=None):
        """بندِ دستی."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        ser = ComplianceSer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(ComplianceSer(ser.save(deal=deal)).data, status=201)

    def patch(self, request, store_id, pk, cid=None):
        """ویرایش (وضعیت، شماره، اعتبار)؛ بدونِ `<cid>` در مسیر ⇒ ۴۰۵."""
        if cid is None:
            raise MethodNotAllowed("PATCH")
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        c = get_object_or_404(ComplianceItem, pk=cid, deal=deal)
        old = c.status
        ser = ComplianceSer(c, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        c = ser.save()
        if c.status != old:
            services.log(deal, request.user, "compliance", f"انطباق «{c.title[:80]}»: {c.get_status_display()}", item=c.pk)
        return Response(ComplianceSer(c).data)

    def delete(self, request, store_id, pk, cid=None):
        """حذف؛ بدونِ `<cid>` در مسیر ⇒ ۴۰۵."""
        if cid is None:
            raise MethodNotAllowed("DELETE")
        store = self.store(request, store_id)
        get_object_or_404(ComplianceItem, pk=cid, deal=get_deal(store, pk)).delete()
        return Response(status=204)


class DealEventsView(StoreView):
    """GET `deals/<pk>/events/`: تاریخچه (جدیدترین اول)."""

    def get(self, request, store_id, pk):
        """۲۰۰ رویدادِ آخر."""
        store = self.store(request, store_id)
        return Response(EventSer(get_deal(store, pk).events.all()[:200], many=True).data)


class GenerateDocView(StoreView):
    """GET/POST `deals/<pk>/generate/`: فهرست و ساختنِ سندِ PDF (proforma | commercial_invoice | packing_list | quote) به fa/en/bi."""

    def get(self, request, store_id, pk):
        """اسنادِ تولیدشدهٔ این پرونده."""
        store = self.store(request, store_id)
        return Response(GeneratedSer(get_deal(store, pk).generated.all(), many=True).data)

    @transaction.atomic
    def post(self, request, store_id, pk):
        """سند می‌سازد و شماره می‌دهد. بدنه: {kind, lang?='bi', valid_until?, freight?, insurance?, discount?, notes?, marks?, other_charges?}.

        ورودیِ نامعتبر همیشه ۴۰۰ با پیامِ فارسی است (نگاه کنید به `inputs.clean_doc_extras`)، نه ۵۰۰ و نه ذخیرهٔ عکسِ لحظه‌ایِ خراب."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        d = request.data
        # اعتبارسنجیِ ورودی (مبلغ با ارقامِ فارسی/جداکنندهٔ هزارگان، NaN/1e400/منفی/غیرعدد ⇒ ۴۰۰ با پیامِ فارسی؛ other_charges باید فهرستِ شیء باشد)
        extras = inputs.clean_doc_extras({k: d.get(k) for k in ("valid_until", "freight", "insurance", "discount", "notes", "marks", "other_charges")})
        snap = docs_pdf.make_snapshot(deal, str(d.get("kind") or ""), str(d.get("lang") or (deal.party.preferred_lang if deal.party_id else "") or "bi"), extras)
        number = services.next_doc_number(store, snap["kind"])
        g = GeneratedDocument.objects.create(deal=deal, kind=snap["kind"], number=number, lang=snap["lang"], issued_on=dt.date.today(),
                                             valid_until=dt.date.fromisoformat(snap["valid_until"]) if snap.get("valid_until") else None, snapshot=snap, created_by=request.user)
        services.log(deal, request.user, "doc_generated", f"سندِ {g.get_kind_display()} شمارهٔ {number} ساخته شد.", generated=g.pk)
        return Response(GeneratedSer(g).data, status=201)


class GeneratedPdfView(StoreView):
    """GET `deals/<pk>/generated/<gid>/pdf/`: دانلودِ PDF از روی عکسِ لحظه‌ای (همیشه همان محتوای زمانِ ساخت)."""

    def get(self, request, store_id, pk, gid):
        """فایلِ PDF با نامِ شمارهٔ سند."""
        store = self.store(request, store_id)
        g = get_object_or_404(GeneratedDocument, pk=gid, deal=get_deal(store, pk))
        try:
            pdf, _ = docs_pdf.render_pdf(g.snapshot)
        except (ArithmeticError, ValueError, KeyError, TypeError, AttributeError):
            # عکسِ لحظه‌ایِ خراب (مثلاً از نسخه‌های پیش از اعتبارسنجیِ ورودی): ۴۰۹ با راهنما، نه ۵۰۰؛ با DELETE همین سند پاک می‌شود
            log.warning("trade: عکسِ لحظه‌ایِ سندِ %s قابلِ چاپ نیست", g.pk, exc_info=True)
            return fail("این سند قابلِ چاپ نیست (دادهٔ ذخیره‌شده خراب است)؛ آن را حذف کنید و دوباره بسازید.", "bad_snapshot", 409)
        r = HttpResponse(pdf, content_type="application/pdf")
        r["Content-Disposition"] = f'inline; filename="{g.number}.pdf"'
        return r


class GeneratedDocView(StoreView):
    """DELETE `deals/<pk>/generated/<gid>/`: حذفِ یک سندِ تولیدشده (مثلاً سندِ اشتباه یا خراب)؛ فقط مالک/مدیر. در تاریخچهٔ پرونده ثبت می‌شود."""

    def delete(self, request, store_id, pk, gid):
        """سند را حذف می‌کند (۲۰۴) و رویدادِ «doc_deleted» می‌نویسد؛ شماره‌ای که داده شده دوباره استفاده نمی‌شود."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        g = get_object_or_404(GeneratedDocument, pk=gid, deal=deal)
        number = g.number
        g.delete()
        services.log(deal, request.user, "doc_deleted", f"سندِ شمارهٔ {number} حذف شد.")
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ محموله

class ShipmentsView(CrudList):
    """GET `shipments/` (همهٔ محموله‌ها؛ فیلتر: status، deal، mode) و POST (با `deal`)."""

    model, serializer = Shipment, ShipmentSer
    search = ("number", "transport_doc_no", "carrier", "vessel", "booking_no")
    filters = {"status": "status", "deal": "deal_id", "mode": "mode"}
    ordering = ("eta", "-id")

    def queryset(self, store, request, **kw):
        """با پیش‌بارگذاریِ کانتینر و مسیر."""
        return Shipment.objects.filter(store=store).select_related("deal").prefetch_related("containers", "milestones")

    def create(self, request, store, ser, **kw):
        """ساخت با نقطه‌های مسیرِ پیش‌فرضِ نوعِ حمل."""
        fields = dict(ser.validated_data)
        deal = fields.pop("deal")
        return services.create_shipment(store, deal, **fields)


class DealShipmentsView(StoreView):
    """POST `deals/<pk>/shipments/`: محمولهٔ تازه برای همین پرونده."""

    def post(self, request, store_id, pk):
        """ساختِ محموله."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        data = dict(request.data.items()) if hasattr(request.data, "items") else dict(request.data)
        data["deal"] = deal.pk
        ser = ShipmentSer(data=data, context=self.ctx(request, store))
        ser.is_valid(raise_exception=True)
        fields = dict(ser.validated_data)
        fields.pop("deal")
        sh = services.create_shipment(store, deal, **fields)
        return Response(ShipmentSer(sh, context=self.ctx(request, store)).data, status=201)


class ShipmentView(CrudDetail):
    """یک محموله: خواندن، ویرایش، حذف — GET/PATCH/DELETE `shipments/<pk>/`."""

    model, serializer = Shipment, ShipmentSer

    def update(self, request, store, o, ser):
        """ذخیره؛ سپس خطِ زمانی را هم‌خوان می‌کند: تغییرِ ETD/ETA ⇒ «تاریخِ برنامه»ی نقطه‌های حرکت/رسیدن، و پیشرفتِ وضعیت (مثلاً «در راه») ⇒ تاریخِ واقعیِ نقطهٔ همان وضعیت."""
        old = (o.etd, o.eta, o.status)
        sh = ser.save()
        services.sync_shipment_timeline(sh, old[0], old[1], old[2], request.user)
        return sh


class MilestoneView(StoreView):
    """ثبتِ تاریخِ برنامه/واقعیِ یک نقطهٔ مسیرِ محموله — PATCH `shipments/<pk>/milestones/<mid>/` {actual_on?, planned_on?, note?}."""

    def patch(self, request, store_id, pk, mid):
        """تاریخِ واقعی ⇒ وضعیتِ محموله هم هم‌خوان می‌شود."""
        store = self.store(request, store_id)
        ms = get_object_or_404(ShipmentMilestone, pk=mid, shipment__pk=pk, shipment__store=store)
        ser = MilestoneSer(ms, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        for k, v in ser.validated_data.items():
            setattr(ms, k, v)
        ms.save()
        if "actual_on" in ser.validated_data:
            services.set_milestone(ms, ser.validated_data["actual_on"], request.user)
        return Response(MilestoneSer(ms).data)


class ContainersView(StoreView):
    """POST `shipments/<pk>/containers/`، DELETE `shipments/<pk>/containers/<cid>/`."""

    def post(self, request, store_id, pk, cid=None):
        """افزودنِ کانتینر."""
        store = self.store(request, store_id)
        sh = get_object_or_404(Shipment, pk=pk, store=store)
        ser = ContainerSer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(ContainerSer(ser.save(shipment=sh)).data, status=201)

    def delete(self, request, store_id, pk, cid=None):
        """حذفِ کانتینر؛ بدونِ `<cid>` در مسیر ⇒ ۴۰۵."""
        if cid is None:
            raise MethodNotAllowed("DELETE")
        store = self.store(request, store_id)
        get_object_or_404(ShipmentContainer, pk=cid, shipment__pk=pk, shipment__store=store).delete()
        return Response(status=204)


# ------------------------------------------------------------------ پرداخت، اعتبار، تعهد

class PaymentsView(CrudList):
    """GET/POST `payments/`: فیلتر: deal، status، direction، kind، late=1."""

    model, serializer = Payment, PaymentSer
    search = ("reference", "note", "deal__number")
    filters = {"deal": "deal_id", "status": "status", "direction": "direction", "kind": "kind"}
    ordering = ("due_on", "-id")

    def queryset(self, store, request, **kw):
        """با گزینهٔ late=1 فقط عقب‌افتاده‌ها."""
        qs = Payment.objects.filter(store=store).select_related("deal", "currency")
        if request.query_params.get("late"):
            qs = qs.filter(status="planned", due_on__lt=timezone.localdate())
        return qs


class PaymentView(CrudDetail):
    """یک پرداخت/دریافت: خواندن، ویرایش، حذف — GET/PATCH/DELETE `payments/<pk>/`."""

    model, serializer = Payment, PaymentSer


class PaymentPaidView(StoreView):
    """علامت‌زدنِ یک پرداخت به‌عنوانِ «انجام‌شد» — POST `payments/<pk>/mark-paid/` {paid_on?, rate_irr?, reference?}."""

    def post(self, request, store_id, pk):
        """وضعیت را «انجام‌شد» می‌کند و در تاریخچهٔ پرونده می‌نویسد."""
        store = self.store(request, store_id)
        p = get_object_or_404(Payment, pk=pk, store=store)
        d = request.data
        p.status = "paid"
        p.paid_on = inputs.parse_date(d.get("paid_on"), "تاریخِ پرداخت") or timezone.localdate()
        if d.get("rate_irr"):
            p.rate_irr = inputs.parse_money(d.get("rate_irr"), "نرخ", hi=Decimal("1e14"))
            if not p.rate_irr:
                return fail("نرخ باید بزرگ‌تر از صفر باشد.", "bad_number")
        if d.get("reference"):
            p.reference = str(d["reference"])[:80]
        p.save()
        if p.deal_id:
            services.log(p.deal, request.user, "payment", f"{p.get_kind_display()} {p.amount.normalize():f} {p.currency.code if p.currency_id else ''} انجام شد.", payment=p.pk)
        return Response(PaymentSer(p, context=self.ctx(request, store)).data)


class DealLcView(StoreView):
    """GET/POST/PATCH/DELETE `deals/<pk>/lc/`: اعتبار اسنادیِ پرونده + مهلت‌ها و بررسیِ مغایرت."""

    def _payload(self, lc, request, store):
        """JSON اعتبار با مهلتِ ارائهٔ اسناد و بررسیِ مبلغ/تاریخ‌ها (بر پایهٔ آخرین محمولهٔ پرونده)."""
        sh = lc.deal.shipments.exclude(status="cancelled").order_by("-id").first()
        ship_date = (sh.atd or sh.etd) if sh else None
        chk = calc.lc_check(lc.deal.goods_total, lc.amount, lc.tolerance_pct, ship_date, lc.latest_shipment_date, lc.expiry_date, lc.presentation_days)
        return {"lc": LcSer(lc, context=self.ctx(request, store)).data, "check": chk, "shipment_date_used": ship_date}

    def get(self, request, store_id, pk):
        """اعتبار پرونده. پروندهٔ بی‌اعتبار «خطا» نیست: ۲۰۰ با `{lc: null, check: null, shipment_date_used: null}` (حالتِ خالی)؛ پروندهٔ ناموجود همچنان ۴۰۴ است."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        if not hasattr(deal, "lc"):
            # تب «پرداخت و L/C» برای پروندهٔ بدونِ اعتبار هر بار باز می‌شود؛ ۴۰۴ هر بار در کنسولِ مرورگر خطا می‌ساخت (بازبینیِ trade2)
            return Response({"lc": None, "check": None, "shipment_date_used": None})
        return Response(calc.jsonable(self._payload(deal.lc, request, store)))

    def post(self, request, store_id, pk):
        """ساختِ اعتبار با فهرستِ سندهای پیش‌فرض."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        ser = LcSer(data=request.data, context=self.ctx(request, store))
        ser.is_valid(raise_exception=True)
        lc = services.create_lc(store, deal, **ser.validated_data)
        return Response(calc.jsonable(self._payload(lc, request, store)), status=201)

    def patch(self, request, store_id, pk):
        """ویرایش؛ هر تغییرِ «اصلاح» با `amend=1` شمارندهٔ اصلاح‌ها را زیاد می‌کند."""
        store = self.store(request, store_id)
        deal = get_deal(store, pk)
        lc = get_object_or_404(LetterOfCredit, deal=deal)
        ser = LcSer(lc, data=request.data, partial=True, context=self.ctx(request, store))
        ser.is_valid(raise_exception=True)
        lc = ser.save()
        if request.data.get("amend"):
            lc.amendments += 1
            lc.status = "amended"
            lc.save(update_fields=["amendments", "status", "updated_at"])
        return Response(calc.jsonable(self._payload(lc, request, store)))

    def delete(self, request, store_id, pk):
        """حذفِ اعتبار."""
        store = self.store(request, store_id)
        get_object_or_404(LetterOfCredit, deal=get_deal(store, pk)).delete()
        return Response(status=204)


class LcDocumentsView(StoreView):
    """POST `deals/<pk>/lc/documents/`، PATCH/DELETE `deals/<pk>/lc/documents/<lid>/`."""

    def post(self, request, store_id, pk, lid=None):
        """سندِ تازه در فهرستِ اعتبار."""
        store = self.store(request, store_id)
        lc = get_object_or_404(LetterOfCredit, deal=get_deal(store, pk))
        ser = LcDocSer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(LcDocSer(ser.save(lc=lc)).data, status=201)

    def patch(self, request, store_id, pk, lid=None):
        """ویرایش (وضعیت، مغایرت)؛ بدونِ `<lid>` در مسیر ⇒ ۴۰۵."""
        if lid is None:
            raise MethodNotAllowed("PATCH")
        store = self.store(request, store_id)
        d = get_object_or_404(LcDocument, pk=lid, lc__deal=get_deal(store, pk))
        ser = LcDocSer(d, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        return Response(LcDocSer(ser.save()).data)

    def delete(self, request, store_id, pk, lid=None):
        """حذف؛ بدونِ `<lid>` در مسیر ⇒ ۴۰۵."""
        if lid is None:
            raise MethodNotAllowed("DELETE")
        store = self.store(request, store_id)
        get_object_or_404(LcDocument, pk=lid, lc__deal=get_deal(store, pk)).delete()
        return Response(status=204)


class CommitmentsView(CrudList):
    """GET/POST `commitments/`: تعهدهای ارزیِ صادرات (فیلتر: deal). مهلتِ خالی با پارامترِ `export_fx_deadline_days` پر می‌شود."""

    model, serializer = CurrencyCommitment, CommitmentSer
    search = ("declaration_no", "deal__number")
    filters = {"deal": "deal_id"}
    ordering = ("due_on", "-id")

    def queryset(self, store, request, **kw):
        """با پیش‌بارگذاریِ تسویه‌ها؛ `?open=1` فقط باقی‌مانده‌دارها."""
        qs = CurrencyCommitment.objects.filter(store=store).select_related("deal", "currency").prefetch_related("settlements")
        return qs

    def get(self, request, store_id, **kw):
        """فهرست؛ اگر open=1 فقط تسویه‌نشده‌ها."""
        store = self.store(request, store_id)
        qs = self.queryset(store, request)
        if request.query_params.get("deal"):
            qs = qs.filter(deal_id=inputs.parse_id(request.query_params["deal"], inputs.filter_label("deal")))
        rows = list(qs.order_by("due_on", "-id"))
        if request.query_params.get("open"):
            rows = [c for c in rows if c.state() != "settled"]
        return Response({"count": len(rows), "results": CommitmentSer(rows, many=True, context=self.ctx(request, store)).data})

    def create(self, request, store, ser, **kw):
        """ذخیره + مهلتِ پیش‌فرض؛ فقط برای پروندهٔ صادراتی."""
        deal = ser.validated_data["deal"]
        if deal.direction != "export":
            raise services.TradeError("تعهدِ ارزی فقط برای پروندهٔ صادراتی است.", "not_export")
        extra = {}
        if not ser.validated_data.get("due_on"):
            extra["due_on"] = services.default_fx_deadline(ser.validated_data.get("declared_on"))
        c = ser.save(store=store, **extra)
        services.log(deal, request.user, "currency", f"تعهدِ ارزی {c.amount.normalize():f} ثبت شد.", commitment=c.pk)
        return c


class CommitmentView(CrudDetail):
    """یک تعهدِ ارزی: خواندن، ویرایش، حذف — GET/PATCH/DELETE `commitments/<pk>/`."""

    model, serializer = CurrencyCommitment, CommitmentSer


class CommitmentSettleView(StoreView):
    """ثبتِ تسویهٔ (رفعِ) تعهدِ ارزی — POST `commitments/<pk>/settle/` {method, amount, settled_on?, reference?, note?}."""

    def post(self, request, store_id, pk):
        """تسویه؛ بیش از باقی‌مانده رد می‌شود."""
        store = self.store(request, store_id)
        c = get_object_or_404(CurrencyCommitment, pk=pk, store=store)
        ser = SettlementSer(data=request.data)
        ser.is_valid(raise_exception=True)
        s = services.add_settlement(c, request.user, **ser.validated_data)
        c.refresh_from_db()
        return Response(calc.jsonable({"settlement": SettlementSer(s).data, "commitment": CommitmentSer(c, context=self.ctx(request, store)).data}), status=201)


# ------------------------------------------------------------------ نرخ، تعرفه، برآورد، بازار

class RatesView(CrudList):
    """GET/POST `rates/`: تاریخچهٔ نرخ‌ها (فیلتر: currency، kind)؛ `?latest=1` فقط جدیدترینِ هر ارز/نوع."""

    model, serializer = ExchangeRate, RateSer
    filters = {"currency": "currency__code", "kind": "kind"}
    ordering = ("-as_of", "-id")

    def queryset(self, store, request, **kw):
        """با select_related ارز."""
        return ExchangeRate.objects.filter(store=store).select_related("currency")

    def get(self, request, store_id, **kw):
        """فهرست یا جدیدترین‌ها."""
        if request.query_params.get("latest"):
            store = self.store(request, store_id)
            seen, out = set(), []
            for r in self.queryset(store, request).order_by("-as_of", "-id"):
                k = (r.currency.code, r.kind)
                if k not in seen:
                    seen.add(k)
                    out.append(r)
            return Response({"count": len(out), "results": RateSer(out, many=True).data})
        return super().get(request, store_id, **kw)

    def create(self, request, store, ser, **kw):
        """ذخیره با ثبتِ کاربر."""
        return ser.save(store=store, created_by=request.user)


class RateView(StoreView):
    """حذفِ یک نرخِ ارز — DELETE `rates/<pk>/`."""

    def delete(self, request, store_id, pk):
        """حذفِ یک نرخ."""
        store = self.store(request, store_id)
        get_object_or_404(ExchangeRate, pk=pk, store=store).delete()
        return Response(status=204)


class RatesFetchView(StoreView):
    """POST `rates/fetch/`: دریافتِ اختیاریِ نرخ از نشانیِ تنظیم‌شده (فقط وقتی روشن باشد)."""

    def post(self, request, store_id):
        """نرخ‌ها را می‌گیرد و ذخیره می‌کند؛ خروجی: {saved, source, as_of}."""
        store = self.store(request, store_id)
        return Response(calc.jsonable(rates.fetch_rates(store, request.user)))


class TariffsView(CrudList):
    """GET/POST `tariffs/`: تعرفه‌های ثبت‌شده (با منبع و تاریخِ آخرین بررسی)."""

    model, serializer = TariffEntry, TariffSer
    search = ("hs_prefix", "title_fa")
    ordering = ("hs_prefix",)


class TariffView(CrudDetail):
    """یک ردیفِ تعرفه: خواندن، ویرایش، حذف — GET/PATCH/DELETE `tariffs/<pk>/`."""

    model, serializer = TariffEntry, TariffSer


class TariffLookupView(StoreView):
    """GET `tariffs/lookup/?hs=8413.70[&country=IR]`: بلندترین پیشوندِ ثبت‌شده برای کدِ HS (یا `found: false`) + هشدارِ کهنگی.

    کدِ HS با رقمِ فارسی هم قبول است؛ `country` خالی یا IR یعنی تعرفهٔ ایران (ردیف‌های بدونِ کشور و ردیف‌های کشورِ IR هر دو دیده می‌شوند)."""

    def get(self, request, store_id):
        """ردیفِ تعرفه یا یادآوری که نرخی ثبت نشده."""
        store = self.store(request, store_id)
        t = services.lookup_tariff(store, request.query_params.get("hs", ""), request.query_params.get("country") or None)
        if t is None:
            return Response({"found": False, "message": "برای این کدِ HS نرخی ثبت نشده؛ نرخِ جاری را از تعرفهٔ گمرک بگیرید و ثبت کنید."})
        stale = t.last_checked is None or (timezone.localdate() - t.last_checked).days > 90
        return Response({"found": True, "tariff": TariffSer(t).data, "stale": stale})


class EstimatesView(CrudList):
    """GET/POST `estimates/`: برآوردهای ذخیره‌شدهٔ ماشین‌حساب (فیلتر: kind، deal)."""

    model, serializer = CostEstimate, EstimateSer
    filters = {"kind": "kind", "deal": "deal_id"}
    ordering = ("-created_at", "-id")

    def create(self, request, store, ser, **kw):
        """ذخیره با ثبتِ کاربر."""
        return ser.save(store=store, created_by=request.user)


class EstimateView(CrudDetail):
    """یک برآوردِ ذخیره‌شده: خواندن، ویرایش، حذف — GET/PATCH/DELETE `estimates/<pk>/`."""

    model, serializer = CostEstimate, EstimateSer


class MarketView(CrudList):
    """GET/POST `market/`: بازارشناسی با نمرهٔ وزنی؛ نمره هنگامِ ذخیره از `scores` محاسبه می‌شود."""

    model, serializer = MarketStudy, MarketSer
    search = ("title", "hs_code", "notes")
    filters = {"decision": "decision", "country": "country__iso2"}
    ordering = ("-total_score", "-id")

    def create(self, request, store, ser, **kw):
        """ذخیره + نمرهٔ محاسبه‌شده."""
        res = calc.market_score(ser.validated_data.get("scores") or {})
        return ser.save(store=store, total_score=res["total"])


class MarketItemView(CrudDetail):
    """یک بازارشناسی: خواندن، ویرایش، حذف — GET/PATCH/DELETE `market/<pk>/`."""

    model, serializer = MarketStudy, MarketSer

    def update(self, request, store, o, ser):
        """ذخیره و نمره را دوباره حساب می‌کند."""
        o = ser.save()
        o.total_score = calc.market_score(o.scores or {})["total"]
        o.save(update_fields=["total_score", "updated_at"])
        return o


# ------------------------------------------------------------------ ماشین‌حساب‌ها

class CalcView(StoreView):
    """POST `calc/<name>/`: landed-cost | export-price | incoterm-convert | container | lc-dates | currency | market-score. ورودی JSON، خروجی با مبلغ‌های رشته‌ای.

    پارامترهای مقرراتی که در ورودی نباشند از تنظیماتِ فروشگاه/RegParam پر می‌شوند و در `defaults_used` گزارش می‌شوند.
    ورودیِ بدشکل (رشته به‌جای فهرست، عددِ بسیار بزرگ، درصدِ منفی، بدنهٔ غیرِ شیء) همیشه ۴۰۰ با پیامِ فارسی می‌دهد، نه ۵۰۰.
    """

    def post(self, request, store_id, name):
        """اجرای ماشین‌حسابِ `name`. اگر `save=1` یا `save_title` داده شود، برآورد در `CostEstimate` هم ذخیره می‌شود.

        محاسبه چیزی را عوض نمی‌کند؛ پس بیننده هم می‌تواند حساب کند (دسترسیِ خواندن). فقط «ذخیرهٔ برآورد» دسترسیِ نوشتن می‌خواهد.
        """
        data = request.data
        if not isinstance(data, (dict, QueryDict)):
            store = access.get_store(request.user, store_id, access.TRADE, write=False)  # ابتدا دسترسی، بعد خطای بدنه
            raise calc.CalcError("بدنهٔ درخواست باید یک شیءِ JSON (کلید و مقدار) باشد.")
        body = data.dict() if isinstance(data, QueryDict) else dict(data)
        store = access.get_store(request.user, store_id, access.TRADE, write=bool(body.get("save") or body.get("save_title")))
        used: dict = {}
        out = self._run(store, name, body, used)
        if out is None:
            return fail("ماشین‌حسابِ ناشناخته.", "unknown_calc", 404)
        result, kind = out
        if used:
            result["defaults_used"] = used
        if kind and (body.get("save") or body.get("save_title")):
            deal = Deal.objects.filter(pk=body.get("deal"), store=store).first() if str(body.get("deal") or "").isdigit() else None
            est = CostEstimate.objects.create(store=store, deal=deal, kind=kind, title=str(body.get("save_title") or f"برآورد {timezone.localdate()}")[:200],
                                              inputs=calc.jsonable(body), result=calc.jsonable(result), created_by=request.user)
            result["estimate_id"] = est.pk
        return Response(calc.jsonable(result))

    @calc.guarded
    def _run(self, store, name: str, body: dict, used: dict):
        """ماشین‌حسابِ `name` را اجرا می‌کند؛ خروجی (نتیجه، نوعِ برآوردِ قابلِ ذخیره یا None) یا None برای نامِ ناشناخته.

        با `calc.guarded` پوشانده شده تا هر خطای ساختاریِ ورودی (حتی در لایهٔ چسباندنِ پیش‌فرض‌ها) به CalcErrorِ فارسی (۴۰۰) تبدیل شود.
        """
        if name == "landed-cost":
            self._fill_landed(store, body, used)
            return calc.landed_cost(body), "landed"
        if name == "export-price":
            self._fill_export(store, body, used)
            return calc.export_price(body), "export"
        if name == "incoterm-convert":
            return calc.convert_incoterm(body.get("from_term"), body.get("to_term"), body.get("price"), body.get("costs"), body.get("insurance_rate_pct")), "convert"
        if name == "container":
            types = [{"code": c.code, "name": c.name_fa, "volume_cbm": c.volume_cbm, "max_payload_kg": c.max_payload_kg} for c in ContainerType.objects.all()]
            wanted = body.get("containers")
            if wanted:
                if not isinstance(wanted, list):
                    raise calc.CalcError("«containers» باید فهرستی از کدِ کانتینرها باشد.")
                types = [t for t in types if t["code"] in wanted]
            return calc.container_fit(body.get("volume_cbm"), body.get("weight_kg"), types, body.get("efficiency_pct") or 85), None
        if name == "lc-dates":
            def _d(k):
                """تاریخِ ISO یا None."""
                try:
                    return dt.date.fromisoformat(str(body[k])) if body.get(k) else None
                except ValueError:
                    raise calc.CalcError("تاریخ‌ها باید به شکلِ YYYY-MM-DD باشند.")
            return calc.lc_check(body.get("amount") or 0, body.get("lc_amount") or 0, body.get("tolerance_pct") or 0, _d("shipment_date"), _d("latest_shipment_date"),
                                 _d("expiry_date"), calc.whole_days(body.get("presentation_days"), 21, "مهلتِ ارائهٔ اسناد (روز)")), None
        if name == "currency":
            fr = body.get("from_rate") or services.rate_value(store, str(body.get("from") or "IRR"))
            to = body.get("to_rate") or services.rate_value(store, str(body.get("to") or "IRR"))
            if fr is None or to is None:
                raise services.TradeError("برای این ارز نرخی ثبت نشده؛ نرخ را وارد کنید یا در بخشِ نرخ‌ها ثبت کنید.", "no_rate")
            return calc.convert_currency(body.get("amount"), fr, to), None
        if name == "market-score":
            return calc.market_score(body.get("scores") or {}, body.get("weights")), None
        return None

    def _fill_landed(self, store, body: dict, used: dict) -> None:
        """پیش‌فرض‌ها: نرخِ ارز از جدولِ نرخ‌ها، ارزش‌افزوده از تنظیمات/RegParam، حقوقِ سطر از تعرفه‌های ثبت‌شده؛ و بازپخشِ ورودیِ خام به لایهٔ محاسبه."""
        cur = str(body.get("currency") or "").upper()
        if not body.get("fx_rate_pay") and cur:
            r = services.rate_value(store, cur)
            if r is not None:
                body["fx_rate_pay"] = str(r)
                used["fx_rate_pay"] = "آخرین نرخِ ثبت‌شده"
        if body.get("vat_pct") in (None, ""):
            v, src = params.vat_pct(store)
            if v is not None:
                body["vat_pct"] = str(v)
                used["vat_pct"] = {"store": "تنظیماتِ فروشگاه", "regparam": "پارامترِ مقرراتی (بررسی کنید)"}.get(src, src)
        for ln in calc.as_dict_list(body.get("lines"), "سطرهای کالا"):
            if ln.get("hs_code") and "customs_duty_pct" not in ln and "commercial_profit_pct" not in ln:
                t = services.lookup_tariff(store, str(ln["hs_code"]))
                if t:
                    ln["customs_duty_pct"], ln["commercial_profit_pct"] = str(t.customs_duty_pct), str(t.commercial_profit_pct)
                    used.setdefault("tariffs", []).append({"hs": ln["hs_code"], "prefix": t.hs_prefix, "last_checked": t.last_checked, "confidence": t.confidence})

    def _fill_export(self, store, body: dict, used: dict) -> None:
        """نرخِ ارز را (اگر نیامده) از جدولِ نرخ‌های فروشگاه می‌گیرد."""
        cur = str(body.get("currency") or "").upper()
        if not body.get("fx_rate") and cur:
            r = services.rate_value(store, cur)
            if r is not None:
                body["fx_rate"] = str(r)
                used["fx_rate"] = "آخرین نرخِ ثبت‌شده"


# ------------------------------------------------------------------ گزارش

class ReportView(StoreView):
    """GET `reports/<name>/`: deals-by-stage | commitments | landed-by-product | payments | shipments | party (با `?id=`) | party-funnel | cost-variance (با `?deal=`) | market-intel (با `?hs=&country=`)."""

    def get(self, request, store_id, name):
        """گزارشِ خواسته."""
        store = self.store(request, store_id)
        if name == "deals-by-stage":
            data = reports.deals_by_stage(store)
        elif name == "commitments":
            data = {"results": reports.open_commitments(store)}
        elif name == "landed-by-product":
            data = {"results": reports.landed_cost_by_product(store)}
        elif name == "payments":
            data = reports.payments_summary(store)
        elif name == "shipments":
            data = {"results": reports.upcoming_shipments(store, _int(request.query_params.get("days"), 45, 1, 365))}
        elif name == "party":
            raw_id = request.query_params.get("id")  # بدونِ `?id=` ⇒ ۴۰۴ «طرف پیدا نشد»؛ غیرعددی/بسیار بزرگ ⇒ ۴۰۰
            data = reports.party_history(store, 0 if raw_id in (None, "") else inputs.parse_id(raw_id, "شناسهٔ طرف"))
            if not data:
                return fail("طرف پیدا نشد.", "not_found", 404)
        else:
            from .views_ext import ext_report

            data = ext_report(store, name, request.query_params)
            if data is None:
                return fail("گزارشِ ناشناخته.", "unknown_report", 404)
        return Response(calc.jsonable(data))


class ExcelView(StoreView):
    """GET `reports/export.xlsx?which=all|deals|payments|shipments|commitments|parties|products|landed|costs|market|fairs|rfqs|customs`: دانلودِ اکسل."""

    def get(self, request, store_id):
        """فایلِ xlsx با برگه‌های فارسیِ راست‌به‌چپ."""
        store = self.store(request, store_id)
        which = request.query_params.get("which", "all")
        if which not in ("all", "deals", "payments", "shipments", "commitments", "parties", "products", "landed", "costs", "market", "fairs", "rfqs", "customs"):
            return fail("بخشِ خروجی نامعتبر است.", "bad_which")
        data = reports.excel_bytes(store, which)
        r = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        r["Content-Disposition"] = f'attachment; filename="trade-{which}-{timezone.localdate()}.xlsx"'
        return r
