"""گزارش‌های بخشِ تجارت و خروجیِ اکسل.

گزارش‌ها: نمای کلی (داشبورد)، پرونده‌ها به‌تفکیکِ مرحله، تعهدهای ارزیِ باز، بهای تمام‌شدهٔ ذخیره‌شده به‌تفکیکِ کالا، تاریخچهٔ هر تأمین‌کننده/خریدار،
خلاصهٔ پرداخت‌ها و محموله‌های پیشِ رو. `excel_bytes(store, which)` همان داده‌ها را در یک فایلِ xlsx (چند برگه) می‌دهد.
همهٔ خروجی‌ها JSON‌پذیر نیستند (Decimal/date دارند)؛ لایهٔ API با `calc.jsonable` می‌فرستد.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
from decimal import Decimal

from django.db.models import Count
from django.utils import timezone

from . import alerts as alerts_mod, services, stages as st
from .models_core import CostEstimate, CurrencyCommitment, Deal, Party, Payment, Shipment, TradeProduct
from .models_ext import CustomsDeclaration, DealCost, PriceObservation, Rfq, TradeFair, TradeFlow
from .services_ext import upcoming_fairs
from .xlsx import build_xlsx

ZERO = Decimal("0")


def deals_by_stage(store) -> dict:
    """تعدادِ پرونده‌های باز در هر مرحله به‌تفکیکِ واردات/صادرات + شمارِ تمام‌شده/لغوشده/متوقف."""
    out = {"import": [], "export": [], "status": {}}
    for direction in ("import", "export"):
        counts = defaultdict(int)
        for d in Deal.objects.filter(store=store, direction=direction, status="open"):
            counts[d.stage] += 1
        for spec in st.stages_for(direction):
            out[direction].append({"key": spec["key"], "title": spec["title"], "count": counts.get(spec["key"], 0)})
    for row in Deal.objects.filter(store=store).values("direction", "status").annotate(n=Count("id")):
        out["status"].setdefault(row["direction"], {})[row["status"]] = row["n"]
    return out


def open_commitments(store, today=None) -> list[dict]:
    """تعهدهای ارزیِ باقی‌مانده (باز/بخشی/گذشته از مهلت) با مانده و روزهای باقی‌مانده تا مهلت."""
    today = today or timezone.localdate()
    out = []
    for c in CurrencyCommitment.objects.filter(store=store).select_related("deal", "currency").prefetch_related("settlements"):
        state = c.state(today)
        if state == "settled":
            continue
        out.append({"id": c.pk, "deal_id": c.deal_id, "deal_number": c.deal.number, "declaration_no": c.declaration_no, "currency": c.currency.code if c.currency_id else "",
                    "amount": c.amount, "settled": c.settled_amount, "remaining": c.remaining, "due_on": c.due_on, "state": state,
                    "days_left": (c.due_on - today).days if c.due_on else None})
    out.sort(key=lambda r: (r["due_on"] is None, r["due_on"] or dt.date.max))
    return out


def landed_cost_by_product(store) -> list[dict]:
    """از برآوردهای ذخیره‌شدهٔ «بهای تمام‌شدهٔ واردات»، برای هر کالا (نام + کدِ HS) آخرین، کمترین و بیشترین بهای هر واحد را می‌دهد."""
    agg: dict[tuple, dict] = {}
    for est in CostEstimate.objects.filter(store=store, kind="landed").order_by("created_at"):
        for ln in (est.result or {}).get("lines", []):
            key = (ln.get("name", ""), ln.get("hs_code", ""))
            try:
                val = Decimal(str(ln.get("unit_landed")))
            except Exception:
                continue
            row = agg.setdefault(key, {"name": key[0], "hs_code": key[1], "unit": ln.get("unit", ""), "count": 0, "min": val, "max": val, "latest": val, "latest_at": None, "deal_id": None})
            row["count"] += 1
            row["min"], row["max"], row["latest"] = min(row["min"], val), max(row["max"], val), val
            row["latest_at"], row["deal_id"] = est.created_at, est.deal_id
    return sorted(agg.values(), key=lambda r: r["name"])


def party_history(store, party_id: int) -> dict:
    """سابقهٔ یک طرف: پرونده‌ها، جمعِ ارزشِ معامله به‌تفکیکِ ارز، پرداخت‌ها، تأخیرِ محموله‌ها (ETA در برابر ATA) و امتیاز."""
    party = Party.objects.filter(store=store, pk=party_id).first()
    if party is None:
        return {}
    deals = list(Deal.objects.filter(store=store, party=party).select_related("currency"))
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for d in deals:
        totals[d.currency.code if d.currency_id else "—"] += d.goods_total
    delays = []
    for sh in Shipment.objects.filter(store=store, deal__party=party, eta__isnull=False, ata__isnull=False):
        delays.append((sh.ata - sh.eta).days)
    pays = Payment.objects.filter(store=store, deal__party=party)
    paid = defaultdict(lambda: ZERO)
    for p in pays.filter(status="paid").select_related("currency"):
        paid[p.currency.code if p.currency_id else "—"] += p.amount
    return {
        "party": {"id": party.pk, "name": party.display_name, "kind": party.kind, "status": party.status, "rating": party.rating, "screening": party.screening_status},
        "deals": [{"id": d.pk, "number": d.number, "title": d.title, "direction": d.direction, "status": d.status, "stage": d.stage, "total": d.goods_total,
                   "currency": d.currency.code if d.currency_id else ""} for d in deals],
        "totals_by_currency": dict(totals), "paid_by_currency": dict(paid), "shipments_measured": len(delays),
        "avg_delay_days": round(sum(delays) / len(delays), 1) if delays else None, "late_shipments": len([x for x in delays if x > 0]),
    }


def payments_summary(store, today=None) -> dict:
    """جمعِ پرداخت‌ها و دریافت‌ها به‌تفکیکِ ارز و وضعیت (برنامه‌ریزی‌شده، عقب‌افتاده، انجام‌شده)."""
    today = today or timezone.localdate()
    out: dict = defaultdict(lambda: defaultdict(lambda: ZERO))
    for p in Payment.objects.filter(store=store).exclude(status="cancelled").select_related("currency"):
        state = "paid" if p.status == "paid" else ("late" if p.due_on and p.due_on < today else "planned")
        key = f"{p.direction}:{p.currency.code if p.currency_id else '—'}"
        out[key][state] += p.amount
    return {k: dict(v) for k, v in out.items()}


def upcoming_shipments(store, days: int = 45, today=None) -> list[dict]:
    """محموله‌های فعالی که ETA آن‌ها گذشته یا تا `days` روزِ دیگر است."""
    today = today or timezone.localdate()
    out = []
    for sh in Shipment.objects.filter(store=store).exclude(status__in=("delivered", "cancelled")).select_related("deal"):
        if sh.eta and sh.eta <= today + dt.timedelta(days=days):
            out.append({"id": sh.pk, "number": sh.number, "deal_number": sh.deal.number, "mode": sh.mode, "status": sh.status, "eta": sh.eta, "days": (sh.eta - today).days,
                        "doc_no": sh.transport_doc_no})
    return sorted(out, key=lambda r: r["eta"])


def money_in_transit(store, today=None) -> dict:
    """«پول در راه» به‌تفکیکِ ارز (بدونِ تبدیل و جمعِ ارزهای مختلف): تعهدِ ارزیِ باز، پرداخت‌ها و دریافت‌های برنامه‌ریزی‌شده (با سهمِ عقب‌افتاده) و ارزشِ کالای پرونده‌های بازی که محمولهٔ فعال دارند.

    خروجی: {commitments:[{currency, amount}], payments_in:[{currency, amount, late}], payments_out:[…], goods:{export:[{currency, amount}], import:[…]}}.
    فقط می‌خواند؛ نرخِ ارزی حدس نمی‌زند و ارزها را با هم جمع نمی‌کند.
    """
    today = today or timezone.localdate()
    com: dict = defaultdict(lambda: ZERO)
    for c in open_commitments(store, today):
        com[c["currency"] or "—"] += c["remaining"]
    pay = {"in": defaultdict(lambda: [ZERO, ZERO]), "out": defaultdict(lambda: [ZERO, ZERO])}
    for p in Payment.objects.filter(store=store, status="planned").select_related("currency"):
        row = pay[p.direction][p.currency.code if p.currency_id else "—"]
        row[0] += p.amount
        if p.due_on and p.due_on < today:
            row[1] += p.amount
    goods: dict = {"export": defaultdict(lambda: ZERO), "import": defaultdict(lambda: ZERO)}
    moving = ("booked", "loaded", "in_transit", "arrived", "customs")
    for d in Deal.objects.filter(store=store, status="open", shipments__status__in=moving).select_related("currency").distinct():
        goods[d.direction][d.currency.code if d.currency_id else "—"] += d.goods_total

    def flat(m):
        """فهرستِ مرتب‌شدهٔ {currency, amount}."""
        return [{"currency": k, "amount": v} for k, v in sorted(m.items()) if v]

    def flat_pay(m):
        """فهرستِ مرتب‌شدهٔ {currency, amount, late}."""
        return [{"currency": k, "amount": v[0], "late": v[1]} for k, v in sorted(m.items()) if v[0]]

    return {"commitments": flat(com), "payments_in": flat_pay(pay["in"]), "payments_out": flat_pay(pay["out"]), "goods": {"export": flat(goods["export"]), "import": flat(goods["import"])}}


def dashboard(store, user=None, today=None) -> dict:
    """نمای کلی برای صفحهٔ اصلی: شمارنده‌ها، هشدارهای مهم، تعهدهای باز و محموله‌های نزدیک."""
    today = today or timezone.localdate()
    al = alerts_mod.compute_alerts(store, user, today)
    deals = Deal.objects.filter(store=store)
    open_n = {d: deals.filter(direction=d, status="open").count() for d in ("import", "export")}
    commitments = open_commitments(store, today)
    return {
        "open_deals": open_n, "total_deals": deals.count(), "parties": Party.objects.filter(store=store).count(), "products": TradeProduct.objects.filter(store=store).count(),
        "alerts": {"danger": len([a for a in al if a["level"] == "danger"]), "warn": len([a for a in al if a["level"] == "warn"]), "info": len([a for a in al if a["level"] == "info"]), "top": al[:8]},
        "open_commitments": {"count": len(commitments), "overdue": len([c for c in commitments if c["state"] == "overdue"]), "items": commitments[:5]},
        "shipments": upcoming_shipments(store, 30, today)[:6], "stages": deals_by_stage(store),
        "fairs_upcoming": upcoming_fairs(store, today).count(),
        "open_rfqs": Rfq.objects.filter(store=store, status__in=("sent", "comparing")).count(),
        "open_declarations": CustomsDeclaration.objects.filter(store=store, status__in=("draft", "lodged", "assessed")).count(),
        "money_in_transit": money_in_transit(store, today),
    }


# ------------------------------------------------------------------ اکسل

def _dt(v):
    """مقدارِ قابلِ نوشتن در اکسل: Decimal همان؛ datetime ⇐ date؛ None ⇐ ''."""
    if v is None:
        return ""
    if isinstance(v, dt.datetime):
        return v.replace(tzinfo=None).date()
    return v


def excel_bytes(store, which: str = "all") -> bytes:
    """فایلِ اکسلِ گزارش‌ها. which: all | deals | payments | shipments | commitments | parties | products | landed. هر برگه سرستونِ فارسی دارد."""
    sheets = []
    want = lambda k: which in ("all", k)  # noqa: E731
    if want("deals"):
        rows = []
        for d in Deal.objects.filter(store=store).select_related("party", "incoterm", "currency", "origin_country", "destination_country"):
            rows.append([d.number, d.get_direction_display(), d.title, d.party.display_name if d.party_id else "", d.incoterm.code if d.incoterm_id else "",
                         d.currency.code if d.currency_id else "", d.goods_total, d.get_payment_method_display(), services._stage_title(d, d.stage) if d.stage else "",
                         d.get_status_display(), d.opened_on, d.expected_close_on, d.registration_no])
        sheets.append({"name": "پرونده‌ها", "headers": ["شماره", "جهت", "عنوان", "طرفِ معامله", "اینکوترمز", "ارز", "جمعِ کالا", "روشِ پرداخت", "مرحله", "وضعیت", "گشودن", "پایانِ مورد انتظار", "کدِ ثبت سفارش"],
                       "rows": rows, "widths": [16, 10, 30, 24, 10, 8, 16, 26, 28, 12, 12, 14, 16]})
    if want("payments"):
        rows = [[p.deal.number if p.deal_id else "", "پرداخت" if p.direction == "out" else "دریافت", p.get_kind_display(), p.get_method_display(), p.amount,
                 p.currency.code if p.currency_id else "", _dt(p.due_on), _dt(p.paid_on), p.get_status_display(), p.reference]
                for p in Payment.objects.filter(store=store).select_related("deal", "currency")]
        sheets.append({"name": "پرداخت‌ها", "headers": ["پرونده", "جهت", "نوع", "روش", "مبلغ", "ارز", "سررسید", "تاریخِ انجام", "وضعیت", "مرجع"], "rows": rows})
    if want("shipments"):
        rows = [[s.number, s.deal.number, s.get_mode_display(), s.carrier, s.transport_doc_no, s.port_loading, s.port_discharge, _dt(s.etd), _dt(s.eta), _dt(s.atd), _dt(s.ata), s.get_status_display(), s.gross_weight_kg, s.volume_cbm]
                for s in Shipment.objects.filter(store=store).select_related("deal")]
        sheets.append({"name": "محموله‌ها", "headers": ["شماره", "پرونده", "حمل", "حمل‌کننده", "بارنامه/AWB/CMR", "بندرِ بارگیری", "بندرِ تخلیه", "ETD", "ETA", "ATD", "ATA", "وضعیت", "وزنِ ناخالص", "حجم"], "rows": rows})
    if want("commitments"):
        rows = [[c["deal_number"], c["declaration_no"], c["currency"], c["amount"], c["settled"], c["remaining"], c["due_on"], {"open": "باز", "partial": "بخشی", "overdue": "گذشته از مهلت"}.get(c["state"], c["state"])]
                for c in open_commitments(store)]
        sheets.append({"name": "تعهدهای ارزی", "headers": ["پرونده", "کوتاژ", "ارز", "مبلغ", "تسویه‌شده", "باقی‌مانده", "مهلت", "وضعیت"], "rows": rows})
    if want("parties"):
        rows = [[p.display_name, p.get_kind_display(), p.country.name_fa if p.country_id else "", p.city, p.contact_person, p.email, p.phone, p.get_status_display(), p.get_screening_status_display(), p.rating or ""]
                for p in Party.objects.filter(store=store).select_related("country")]
        sheets.append({"name": "طرف‌ها", "headers": ["نام", "نوع", "کشور", "شهر", "شخصِ تماس", "ایمیل", "تلفن", "وضعیت", "غربالگری", "امتیاز"], "rows": rows})
    if want("products"):
        rows = [[p.sku, p.name_fa, p.name_en, p.hs_code, p.unit, p.net_weight_kg, p.gross_weight_kg, p.volume_cbm, p.cost_irr or "", p.list_price or "", ", ".join(p.compliance_tags or [])]
                for p in TradeProduct.objects.filter(store=store)]
        sheets.append({"name": "کالاها", "headers": ["کد", "نام (فارسی)", "Name", "HS", "یکا", "وزنِ خالص", "وزنِ ناخالص", "حجم", "هزینهٔ کارخانه (ریال)", "قیمتِ فهرست", "برچسب‌های انطباق"], "rows": rows})
    if want("landed"):
        rows = [[r["name"], r["hs_code"], r["unit"], r["count"], r["latest"], r["min"], r["max"], _dt(r["latest_at"])] for r in landed_cost_by_product(store)]
        sheets.append({"name": "بهای تمام‌شده", "headers": ["کالا", "HS", "یکا", "تعدادِ برآورد", "آخرین بهای هر واحد (ریال)", "کمترین", "بیشترین", "تاریخِ آخرین"], "rows": rows})
    _ext_sheets(store, sheets, want)
    return build_xlsx(sheets)


def _ext_sheets(store, sheets: list, want) -> None:
    """برگه‌های اکسلِ بخش‌های افزوده (هزینه‌ها، بازار، نمایشگاه‌ها، استعلام‌ها، اظهارنامه‌ها) را به `sheets` می‌افزاید؛ `want(k)` می‌گوید کدام خواسته شده."""
    if want("costs"):
        rows = [[c.deal.number, c.get_category_display(), c.title, "برآورد" if c.is_estimate else "واقعی", c.amount, c.currency.code if c.currency_id else "IRR", c.rate_irr or "",
                 c.amount_irr, "بله" if c.rate_missing else "", c.party.display_name if c.party_id else "", _dt(c.paid_on), c.reference]
                for c in DealCost.objects.filter(store=store).select_related("deal", "currency", "party")]
        sheets.append({"name": "هزینه‌های پرونده", "headers": ["پرونده", "دسته", "شرح", "نوع", "مبلغ", "ارز", "نرخ", "ریال", "نرخ پیدا نشد", "طرف", "تاریخِ پرداخت", "مرجع"], "rows": rows})
    if want("market"):
        rows = [[p.title, p.hs_code, p.country.name_fa if p.country_id else "", p.competitor, p.price, p.currency.code if p.currency_id else "", p.unit,
                 p.incoterm.code if p.incoterm_id else "", _dt(p.observed_on), p.get_source_kind_display(), p.source]
                for p in PriceObservation.objects.filter(store=store).select_related("country", "currency", "incoterm")]
        sheets.append({"name": "قیمت‌های دیده‌شده", "headers": ["کالا", "HS", "بازار", "رقیب/فروشنده", "قیمت", "ارز", "یکا", "اینکوترمز", "تاریخ", "نوعِ منبع", "منبع"], "rows": rows})
        rows = [[f.country.name_fa, f.partner.name_fa if f.partner_id else "جهان", f.hs_code, f.get_flow_display(), f.year, f.value_usd, f.quantity or "", f.unit, f.source]
                for f in TradeFlow.objects.filter(store=store).select_related("country", "partner")]
        sheets.append({"name": "آمارِ تجارت", "headers": ["کشور", "شریک", "HS", "جریان", "سال", "ارزش (دلار)", "مقدار", "یکا", "منبع"], "rows": rows})
    if want("fairs"):
        rows = [[str(f), f.country.name_fa if f.country_id else "", f.city, _dt(f.start_on), _dt(f.end_on), f.sector, f.get_status_display(), f.get_role_display(), f.booth_cost or "",
                 f.currency.code if f.currency_id else "", f.results]
                for f in TradeFair.objects.filter(store=store).select_related("country", "currency")]
        sheets.append({"name": "نمایشگاه‌ها", "headers": ["نمایشگاه", "کشور", "شهر", "شروع", "پایان", "حوزه", "وضعیت", "نقش", "هزینه", "ارز", "نتیجه"], "rows": rows})
    if want("rfqs"):
        rows = []
        for r in Rfq.objects.filter(store=store).prefetch_related("offers__party", "offers__currency", "offers__incoterm"):
            for o in r.offers.all():
                rows.append([r.number, r.title, r.get_kind_display(), str(o), o.total_price, o.currency.code if o.currency_id else "IRR", o.extra_cost, o.incoterm.code if o.incoterm_id else "",
                             o.lead_time_days or "", _dt(o.valid_until), "بله" if o.is_selected else ""])
        sheets.append({"name": "استعلام‌ها", "headers": ["شمارهٔ استعلام", "عنوان", "نوع", "پیشنهاددهنده", "قیمتِ کل", "ارز", "هزینهٔ جاافتاده", "اینکوترمز", "مدت (روز)", "اعتبار تا", "برگزیده"], "rows": rows})
    if want("customs"):
        rows = [[c.deal.number, c.declaration_no, c.cotage_no, _dt(c.cotage_date), c.customs_office, c.get_procedure_display(), c.get_lane_display() if c.lane else "", c.get_status_display(),
                 c.customs_value_irr, c.duty_irr, c.commercial_profit_irr, c.vat_irr, c.other_charges_irr, c.total_charges_irr, _dt(c.released_on)]
                for c in CustomsDeclaration.objects.filter(store=store).select_related("deal")]
        sheets.append({"name": "اظهارنامه‌ها", "headers": ["پرونده", "اظهارنامه", "کوتاژ", "تاریخِ کوتاژ", "گمرک", "رویه", "مسیر", "وضعیت", "ارزشِ گمرکی", "حقوقِ گمرکی", "سودِ بازرگانی", "ارزش‌افزوده", "سایر", "جمعِ حقوق", "تاریخِ ترخیص"], "rows": rows})
