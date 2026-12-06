"""منطقِ افزودهٔ بخشِ تجارت: شمارهٔ استعلام، تبدیلِ هزینه به ریال، مقایسهٔ پیشنهادها، انتخابِ پیشنهاد، سنجشِ برآورد با واقعی، قیفِ طرف‌ها و تحلیلِ بازار.

همهٔ تابع‌ها از دیتابیسِ همان فروشگاه می‌خوانند و هیچ نرخِ مقرراتی ندارند؛ نرخ‌های ارز از جدولِ `ExchangeRate` (ثبتِ دستی) می‌آیند و اگر
نبودند، نتیجه با نشانِ «نرخ پیدا نشد» می‌آید (نه عددِ حدسی). مبلغ‌های Decimal در لایهٔ API به رشته تبدیل می‌شوند.
"""
from __future__ import annotations

import datetime as dt
from collections import OrderedDict, defaultdict
from decimal import Decimal

from django.utils import timezone

from . import calc, services
from .models_core import Deal, DealLine, Party
from .models_ext import DealCost, PriceObservation, Rfq, RfqOffer, TradeFlow

ZERO = Decimal("0")


# ------------------------------------------------------------------ شماره و ریال

def next_rfq_number(store, day: dt.date | None = None) -> str:
    """شمارهٔ استعلامِ بعدی: RFQ-۱۴۰۵-۰۰۰۱ (شمارنده در هر فروشگاه و هر سالِ جلالی جداست)."""
    prefix = f"RFQ-{services.jalali_year(day)}-"
    nums = list(Rfq.objects.filter(store=store, number__startswith=prefix).values_list("number", flat=True))
    return f"{prefix}{services._next_seq(nums, prefix):04d}"


def to_irr(store, amount, currency, rate=None) -> tuple[Decimal | None, Decimal | None]:
    """مبلغ را با نرخِ داده‌شده (یا آخرین نرخِ ثبت‌شده) به ریال برمی‌گرداند: (ریالِ صحیح یا None، نرخِ به‌کاررفته یا None).

    ریال ⇒ نرخ ۱؛ ارزِ بدونِ نرخ ⇒ (None, None) تا فراخواننده «نرخ پیدا نشد» را نشان دهد (هرگز حدس زده نمی‌شود).
    """
    amount = calc.dec(amount, ZERO)
    code = currency.code if currency is not None else "IRR"
    r = Decimal("1") if code == "IRR" else (calc.dec(rate, None, "نرخ") if rate not in (None, "") else services.rate_value(store, code))
    if r is None or r <= 0:
        return None, None
    return calc.rial(amount * r), r


def fill_cost_irr(cost: DealCost) -> DealCost:
    """مبلغِ ریالیِ یک `DealCost` را از نرخِ خودش یا آخرین نرخ محاسبه و ذخیره می‌کند؛ نرخ نبود ⇒ `rate_missing=True` و ریال صفر."""
    irr, _ = to_irr(cost.store, cost.amount, cost.currency, cost.rate_irr)
    cost.amount_irr = irr if irr is not None else ZERO
    cost.rate_missing = irr is None
    cost.save(update_fields=["amount_irr", "rate_missing", "updated_at"])
    return cost


def upcoming_fairs(store, today: dt.date | None = None):
    """نمایشگاه‌های «پیشِ رو»ی فروشگاه: تمام‌نشده (پایانش از امروز نگذشته، یا بدونِ پایان و شروعش از امروز به بعد) و غیرِ «شرکت نمی‌کنیم»؛ QuerySet."""
    from django.db.models import Q

    from .models_ext import TradeFair

    today = today or timezone.localdate()
    return TradeFair.objects.filter(store=store).filter(Q(end_on__gte=today) | Q(end_on__isnull=True, start_on__gte=today)).exclude(status="skipped")


# ------------------------------------------------------------------ استعلام و مقایسه

def compare_offers(rfq: Rfq, today: dt.date | None = None) -> dict:
    """پیشنهادهای یک استعلام را به ریالِ هم‌پایه مقایسه می‌کند.

    هر سطر: قیمتِ کل + هزینه‌های جاافتاده ⇒ ریال (با نرخِ خودِ پیشنهاد یا آخرین نرخ)، قیمتِ هر یکا (اگر مقدارِ استعلام معلوم باشد)،
    مدتِ تحویل، اعتبار، و هشدارها. خروجی: {rows (از ارزان‌ترین)، cheapest, fastest, selected, warnings, qty, unit}.
    هشدارها: اینکوترمزِ پیشنهادها فرق دارد (مقایسه فقط با «هزینه‌های جاافتاده» منصفانه است)، پیشنهادِ منقضی، نرخ نیافتن، نبودِ مدت.
    """
    today = today or timezone.localdate()
    store = rfq.store
    rows, warnings = [], []
    for o in rfq.offers.select_related("party", "currency", "incoterm"):
        total_foreign = (o.total_price or ZERO) + (o.extra_cost or ZERO)
        irr, rate = to_irr(store, total_foreign, o.currency, o.rate_irr)
        per_unit = calc.rial(irr / rfq.qty) if irr is not None and rfq.qty and rfq.qty > 0 else None
        expired = bool(o.valid_until and o.valid_until < today)
        row_w = []
        if irr is None:
            row_w.append("نرخِ ریالیِ این ارز ثبت نشده؛ نرخ را در «نرخِ ارز» وارد کنید.")
        if expired:
            row_w.append("اعتبارِ پیشنهاد گذشته است.")
        if o.lead_time_days is None:
            row_w.append("مدتِ تحویل معلوم نیست.")
        rows.append({
            "offer_id": o.pk, "name": str(o), "party_id": o.party_id, "currency": o.currency.code if o.currency_id else "IRR",
            "total_price": o.total_price, "extra_cost": o.extra_cost, "total_comparable": total_foreign, "rate_irr": rate, "total_irr": irr,
            "per_unit_irr": per_unit, "incoterm": o.incoterm.code if o.incoterm_id else "", "lead_time_days": o.lead_time_days,
            "valid_until": o.valid_until, "expired": expired, "is_selected": o.is_selected, "payment_terms": o.payment_terms, "warnings": row_w,
            "rank": None, "vs_cheapest_pct": None,
        })
    priced = sorted([r for r in rows if r["total_irr"] is not None], key=lambda r: (r["total_irr"], r["offer_id"]))
    unpriced = [r for r in rows if r["total_irr"] is None]
    for i, r in enumerate(priced, start=1):
        r["rank"] = i
    cheapest = priced[0] if priced else None
    if cheapest and cheapest["total_irr"] > 0:
        for r in priced:
            r["vs_cheapest_pct"] = calc.money((r["total_irr"] - cheapest["total_irr"]) / cheapest["total_irr"] * 100, 2)
    timed = [r for r in rows if r["lead_time_days"] is not None]
    fastest = min(timed, key=lambda r: (r["lead_time_days"], r["offer_id"])) if timed else None
    if len({r["incoterm"] for r in rows if r["incoterm"]}) > 1:
        warnings.append("اینکوترمزِ پیشنهادها یکی نیست؛ برای مقایسهٔ منصفانه هزینه‌های جاافتاده (کرایه، بیمه، ...) را در «هزینه‌های جاافتاده» وارد کنید.")
    if len({r["currency"] for r in rows}) > 1:
        warnings.append("پیشنهادها به ارزهای مختلف‌اند؛ مقایسه با نرخِ ریالیِ ثبت‌شده انجام شد (نرخِ هر پیشنهاد یا آخرین نرخ).")
    if len(rows) < 3 and rows:
        warnings.append("کمتر از سه پیشنهاد دارید؛ برای مقایسهٔ مطمئن‌تر از چند طرفِ دیگر هم استعلام بگیرید.")
    sel = next((r for r in rows if r["is_selected"]), None)
    return {
        "rfq_id": rfq.pk, "number": rfq.number, "kind": rfq.kind, "qty": rfq.qty, "unit": rfq.unit, "rows": priced + unpriced,
        "cheapest_offer_id": cheapest["offer_id"] if cheapest else None, "fastest_offer_id": fastest["offer_id"] if fastest else None,
        "selected_offer_id": sel["offer_id"] if sel else None, "warnings": warnings,
    }


def select_offer(rfq: Rfq, offer: RfqOffer, user=None) -> Rfq:
    """پیشنهادِ برگزیده را ثبت می‌کند (در هر استعلام فقط یکی)، وضعیتِ استعلام را «تصمیم گرفته شد» می‌کند و اگر استعلام به پرونده وصل است رویداد می‌نویسد."""
    if offer.rfq_id != rfq.pk:
        raise services.TradeError("این پیشنهاد مالِ این استعلام نیست.", "bad_offer")
    rfq.offers.exclude(pk=offer.pk).filter(is_selected=True).update(is_selected=False)
    if not offer.is_selected:
        offer.is_selected = True
        offer.save(update_fields=["is_selected", "updated_at"])
    if rfq.status != "decided":
        rfq.status = "decided"
        rfq.save(update_fields=["status", "updated_at"])
    if rfq.deal_id:
        services.log(rfq.deal, user, "rfq_selected", f"در استعلامِ {rfq.number} پیشنهادِ «{offer}» برگزیده شد.", rfq=rfq.pk, offer=offer.pk)
    return rfq


# ------------------------------------------------------------------ برآورد در برابر واقعی

def cost_variance(deal: Deal) -> dict:
    """هزینه‌های برآوردی و واقعیِ یک پرونده را به‌تفکیکِ دسته مقایسه می‌کند (ریال) و بهای هر یکای واقعی را می‌دهد.

    خروجی: {categories: [{category, label, estimate_irr, actual_irr, diff_irr, diff_pct}], totals, per_unit, qty, missing_rates}.
    اختلاف = واقعی − برآورد (مثبت یعنی گران‌تر از برآورد). درصد فقط وقتی برآورد صفر نیست. هزینه‌های بی‌نرخ شمرده نمی‌شوند و تعدادشان در `missing_rates` می‌آید.
    """
    est, act = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
    missing = 0
    for c in deal.costs.all():
        if c.rate_missing:
            missing += 1
            continue
        (est if c.is_estimate else act)[c.category] += c.amount_irr
    labels = dict(DealCost.CATEGORIES)
    cats = []
    for key in [k for k, _ in DealCost.CATEGORIES if k in est or k in act]:
        e, a = est[key], act[key]
        cats.append({"category": key, "label": labels[key], "estimate_irr": e, "actual_irr": a, "diff_irr": a - e,
                     "diff_pct": calc.money((a - e) / e * 100, 2) if e else None})
    te, ta = sum((c["estimate_irr"] for c in cats), ZERO), sum((c["actual_irr"] for c in cats), ZERO)
    qty = sum((l.qty for l in DealLine.objects.filter(deal=deal)), ZERO)
    totals = {"estimate_irr": te, "actual_irr": ta, "diff_irr": ta - te, "diff_pct": calc.money((ta - te) / te * 100, 2) if te else None}
    per_unit = {"estimate_irr": calc.rial(te / qty) if qty > 0 else None, "actual_irr": calc.rial(ta / qty) if qty > 0 else None}
    return {"deal_id": deal.pk, "deal_number": deal.number, "categories": cats, "totals": totals, "per_unit": per_unit, "qty": qty, "missing_rates": missing}


# ------------------------------------------------------------------ قیفِ طرف‌ها

def party_funnel(store) -> dict:
    """قیفِ «سرنخ ⇐ مشتری»: تعدادِ طرف‌ها در هر وضعیت به‌تفکیکِ نوع و به‌تفکیکِ منبعِ آشنایی، نرخِ تبدیل و قدم‌های بعدیِ سررسیدگذشته."""
    from .models_core import PartyNote

    order = [k for k, _ in Party.STATUSES]
    labels = dict(Party.STATUSES)
    by_status = OrderedDict((k, {"status": k, "label": labels[k], "count": 0, "by_kind": {}}) for k in order)
    by_source: dict[str, dict] = {}
    src_labels = dict(Party.SOURCES)
    for p in Party.objects.filter(store=store).only("status", "kind", "source"):
        b = by_status[p.status]
        b["count"] += 1
        b["by_kind"][p.kind] = b["by_kind"].get(p.kind, 0) + 1
        s = by_source.setdefault(p.source or "", {"source": p.source or "", "label": src_labels.get(p.source or "", "نامشخص"), "total": 0, "active": 0})
        s["total"] += 1
        s["active"] += int(p.status == "active")
    for s in by_source.values():
        s["conversion_pct"] = calc.money(Decimal(s["active"]) / Decimal(s["total"]) * 100, 1) if s["total"] else None
    total = sum(b["count"] for b in by_status.values())
    pipeline = total - by_status["blocked"]["count"] - by_status["inactive"]["count"]
    today = timezone.localdate()
    due = [{"party_id": n.party_id, "party": n.party.display_name, "next_action": n.next_action, "next_action_on": n.next_action_on}
           for n in PartyNote.objects.filter(party__store=store, done=False, next_action_on__isnull=False, next_action_on__lt=today).select_related("party").order_by("next_action_on")[:30]]
    return {"total": total, "stages": list(by_status.values()), "sources": sorted(by_source.values(), key=lambda s: -s["total"]),
            "conversion_pct": calc.money(Decimal(by_status["active"]["count"]) / Decimal(pipeline) * 100, 1) if pipeline else None, "overdue_next_actions": due}


# ------------------------------------------------------------------ تحلیلِ بازار

def market_intel(store, hs: str = "", country_iso2: str = "") -> dict:
    """جمع‌بندیِ آمارِ تجارت و قیمت‌های دیده‌شده برای یک کدِ HS (پیشوند) و/یا کشور.

    `flows`: برای هر (کشور، HS، جریان) مقدارِ هر سال و رشدِ سالِ آخر نسبت به سالِ پیش (درصد).
    `prices`: برای هر (HS، کشور، ارز) تعداد، کمترین/میانگین/بیشترین و آخرین قیمت. هیچ‌چیز به ارزِ دیگر تبدیل نمی‌شود.
    """
    hs = services.hs_digits(hs)  # «۳۹۰۱» و «3901» یکی‌اند
    fq = TradeFlow.objects.filter(store=store).select_related("country", "partner")
    pq = PriceObservation.objects.filter(store=store).select_related("country", "currency")
    if hs:
        fq, pq = fq.filter(hs_code__startswith=hs), pq.filter(hs_code__startswith=hs)
    if country_iso2:
        fq, pq = fq.filter(country__iso2=country_iso2.upper()), pq.filter(country__iso2=country_iso2.upper())
    groups: dict[tuple, dict] = {}
    for f in fq.order_by("year"):
        g = groups.setdefault((f.country.iso2, f.partner.iso2 if f.partner_id else "", f.hs_code, f.flow), {
            "country": f.country.iso2, "country_name": f.country.name_fa, "partner": f.partner.iso2 if f.partner_id else "", "hs_code": f.hs_code, "flow": f.flow, "years": OrderedDict()})
        g["years"][f.year] = f.value_usd
    flows = []
    for g in groups.values():
        ys = list(g["years"].items())
        last = ys[-1] if ys else None
        prev = ys[-2] if len(ys) > 1 else None
        growth = calc.money((last[1] - prev[1]) / prev[1] * 100, 1) if last and prev and prev[1] else None
        flows.append({**g, "years": [{"year": y, "value_usd": v} for y, v in ys], "last_year": last[0] if last else None, "last_value_usd": last[1] if last else None, "growth_pct": growth})
    stats: dict[tuple, list[PriceObservation]] = defaultdict(list)
    for p in pq:
        stats[(p.hs_code, p.country.iso2 if p.country_id else "", p.currency.code if p.currency_id else "")].append(p)
    prices = []
    for (h, c, cur), items in stats.items():
        vals = [i.price for i in items]
        newest = max(items, key=lambda i: (i.observed_on or dt.date.min, i.pk))
        prices.append({"hs_code": h, "country": c, "currency": cur, "count": len(vals), "min": min(vals), "max": max(vals),
                       "avg": calc.money(sum(vals, ZERO) / len(vals), 4), "latest": newest.price, "latest_on": newest.observed_on})
    prices.sort(key=lambda r: (r["hs_code"], r["country"], r["currency"]))
    return {"hs": hs, "country": country_iso2.upper(), "flows": flows, "prices": prices}
