"""ماشین‌حساب‌های تجارت (توابعِ خالص با Decimal، بدونِ دیتابیس): بهای تمام‌شدهٔ واردات، قیمتِ صادراتی، تبدیلِ اینکوترمز،
جایگیریِ کانتینر، تاریخ‌های اعتبارِ اسنادی و نمرهٔ بازارشناسی.

قاعده‌ها
* همهٔ مبلغ‌ها `Decimal`‌اند؛ ورودی‌ها می‌توانند رشته (حتی با رقمِ فارسی) باشند. خروجی `Decimal` است و API آن را به رشته می‌دهد.
* ریال واحدِ پایه است؛ هر قلمِ ریالی به ریالِ صحیحِ نزدیک (نیم به بالا) گرد می‌شود و جمع‌ها از جمعِ همین عددهای گردشده ساخته می‌شوند
  تا ستون‌ها دقیقاً جمع بزنند. هزینه‌های مشترک با روشِ «بیشترین باقی‌مانده» بینِ سطرها تقسیم می‌شوند تا جمعشان عوض نشود.
* هیچ نرخِ مقرراتی (حقوق، سود بازرگانی، ارزش‌افزوده) در این فایل ثابت نیست؛ همه ورودی‌اند (از RegParam/TariffEntry/تنظیمات می‌آیند).
"""
from __future__ import annotations

import functools
import math
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

from apps.common.numbers import parse_decimal

ZERO = Decimal("0")
ONE = Decimal("1")
HUNDRED = Decimal("100")
#: بزرگ‌ترین مقدارِ مجازِ هر عددِ ورودی (برای جلوگیری از سرریز و خطای ۵۰۰ با ورودی‌هایی مثل 1e400)
MAX_ABS = Decimal("1e18")
#: دقتِ محاسبه درونِ ماشین‌حساب‌ها (پیش‌فرضِ پایتون ۲۸ رقم است و ضربِ چند عددِ بزرگ را رد می‌کند)
CALC_PREC = 60
PCT_MAX = Decimal("1000")

#: مؤلفه‌های هزینه‌ای که قیمتِ فروشنده بسته به قاعدهٔ اینکوترمز «شامل» می‌کند (EXW کمترین، DDP بیشترین).
COMPONENTS = ("origin_inland", "export_clearance", "origin_port", "freight", "insurance", "dest_port", "dest_inland", "unloading", "import_duties")
COMPONENT_LABELS = {
    "origin_inland": "حملِ داخلی و بارگیری در مبدأ", "export_clearance": "ترخیصِ صادراتی", "origin_port": "هزینه‌های بندر/ترمینالِ مبدأ (THC)",
    "freight": "کرایهٔ حملِ اصلی", "insurance": "بیمهٔ باربری", "dest_port": "هزینه‌های بندر/ترمینالِ مقصد", "dest_inland": "حملِ داخلیِ مقصد",
    "unloading": "تخلیه در مقصد", "import_duties": "حقوق و عوارضِ واردات",
}
_BASE = {"origin_inland", "export_clearance", "origin_port"}
TERM_COMPONENTS: dict[str, set[str]] = {
    "EXW": set(),
    "FCA": {"origin_inland", "export_clearance"},
    "FAS": {"origin_inland", "export_clearance"},
    "FOB": set(_BASE),
    "CFR": _BASE | {"freight"},
    "CIF": _BASE | {"freight", "insurance"},
    "CPT": _BASE | {"freight"},
    "CIP": _BASE | {"freight", "insurance"},
    "DAP": _BASE | {"freight", "insurance", "dest_port", "dest_inland"},
    "DPU": _BASE | {"freight", "insurance", "dest_port", "dest_inland", "unloading"},
    "DDP": _BASE | {"freight", "insurance", "dest_port", "dest_inland", "unloading", "import_duties"},
}
#: اجزایی که در «ارزشِ گمرکی» (CIF مرز/بندرِ ورود) می‌آیند.
CUSTOMS_COMPONENTS = ("origin_inland", "export_clearance", "origin_port", "freight", "insurance")
#: ضریبِ بیمهٔ استاندارد: ۱۱۰٪ ارزشِ CIF/CIP.
INSURANCE_FACTOR = Decimal("1.10")


class CalcError(ValueError):
    """خطای ورودیِ ماشین‌حساب (پیامِ فارسی برای کاربر)."""


def dec(value, default: Decimal | None = ZERO, field: str = "") -> Decimal:
    """مقدار را به Decimal تبدیل می‌کند (رقم‌های فارسی و جداکنندهٔ هزارگان هم قبول است)؛ خالی ⇒ `default`؛ نامعتبر یا بیش‌ازحد بزرگ ⇒ CalcError."""
    if value is None or (isinstance(value, str) and not value.strip()):
        if default is None:
            raise CalcError(f"«{field or 'مقدار'}» لازم است.")
        return default
    out = parse_decimal(value)
    if out is None:
        raise CalcError(f"«{field or 'مقدار'}» باید عدد باشد (دریافت شد: {str(value)[:40]!r}).")
    if abs(out) > MAX_ABS:
        raise CalcError(f"«{field or 'مقدار'}» بیش‌ازحد بزرگ است (حداکثر ۱۰ به توانِ ۱۸).")
    return out


#: رقم‌های لاتین ⇒ فارسی برای پیام‌های خطا (مثلاً «بین ۰ و ۱۰۰»، نه «بین ۰ و 100»)
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def dec_nonneg(value, default: Decimal | None = ZERO, field: str = "") -> Decimal:
    """مثلِ `dec` ولی منفی را رد می‌کند (برای مبلغ، وزن و هزینه)."""
    out = dec(value, default, field)
    if out < 0:
        raise CalcError(f"«{field or 'مقدار'}» نمی‌تواند منفی باشد.")
    return out


def dec_pct(value, default: Decimal | None = ZERO, field: str = "", hi: Decimal = HUNDRED) -> Decimal:
    """درصد را می‌خواند و باید در بازهٔ [۰، hi] باشد (پیش‌فرض ۰ تا ۱۰۰؛ برای حقوقِ گمرکی تا ۱۰۰۰)."""
    out = dec(value, default, field)
    if out < 0 or out > hi:
        raise CalcError(f"«{field or 'درصد'}» باید بین ۰ و {f'{hi.normalize():f}'.translate(_FA_DIGITS)} باشد.")
    return out


def as_dict(value, name: str) -> dict:
    """ورودیِ اختیاریِ دیکشنری: None/خالی ⇒ {}؛ نوعِ دیگر ⇒ CalcError."""
    if value is None or value == "" or value == []:
        return {}
    if not isinstance(value, dict):
        raise CalcError(f"«{name}» باید یک شیء (کلید و مقدار) باشد.")
    return value


def as_dict_list(value, name: str) -> list[dict]:
    """ورودیِ اختیاریِ فهرستِ دیکشنری: None/خالی ⇒ []؛ فهرستِ غیرِ دیکشنری ⇒ CalcError."""
    if value is None or value == "":
        return []
    if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
        raise CalcError(f"«{name}» باید فهرستی از شیءها باشد.")
    return value


def whole_days(value, default: int, field: str = "روز", hi: int = 3650) -> int:
    """تعدادِ روزِ صحیح در بازهٔ [۰، hi]؛ خالی ⇒ default؛ نامعتبر ⇒ CalcError."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    d = dec(value, None, field)
    if d != d.to_integral_value() or d < 0 or d > hi:
        raise CalcError(f"«{field}» باید عددِ صحیح بین ۰ و {str(hi).translate(_FA_DIGITS)} باشد.")
    return int(d)


def guarded(fn):
    """تزئینی برای ماشین‌حساب‌ها: با دقتِ بالا اجرا می‌کند و هر خطای عددی/ساختاری را به `CalcError` (پیامِ فارسی ⇒ ۴۰۰) تبدیل می‌کند.

    خطاهای ورودیِ نامعتبر (عددِ بسیار بزرگ، رشته به‌جای فهرست، کلیدِ ناموجود ...) نباید ۵۰۰ بدهند؛ CalcErrorِ خودِ تابع دست‌نخورده می‌ماند.
    """

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        """اجرای تابع زیرِ دقتِ بالا و ترجمهٔ خطاها."""
        try:
            with localcontext() as ctx:
                ctx.prec = CALC_PREC
                return fn(*args, **kwargs)
        except CalcError:
            raise
        except (InvalidOperation, ArithmeticError, OverflowError) as e:
            raise CalcError("عددها بیش‌ازحد بزرگ‌اند یا قابلِ محاسبه نیستند؛ ورودی‌ها را بررسی کنید.") from e
        except (TypeError, AttributeError, KeyError, ValueError, IndexError) as e:
            raise CalcError("ساختارِ ورودی درست نیست؛ نوعِ فیلدها (عدد، فهرست، شیء) را بررسی کنید.") from e

    return wrapper


def rial(x: Decimal) -> Decimal:
    """گردکردنِ ریال به عددِ صحیحِ نزدیک (نیم به بالا)."""
    return Decimal(x).quantize(ONE, rounding=ROUND_HALF_UP)


def money(x: Decimal, places: int = 2) -> Decimal:
    """گردکردنِ مبلغِ ارزی به `places` رقمِ اعشار (نیم به بالا)."""
    return Decimal(x).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def pct(x: Decimal) -> Decimal:
    """درصد را به ضریب تبدیل می‌کند (۱۰ ⇒ ۰٫۱)."""
    return Decimal(x) / HUNDRED


def allocate(total: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """`total` (ریالِ صحیح) را به نسبتِ `weights` بینِ سطرها بخش می‌کند به‌طوری‌که جمعِ اجزا دقیقاً `total` شود (بیشترین باقی‌مانده).

    ورودی: total, weights؛ خروجی: فهرستِ ریال‌های صحیح هم‌طولِ weights. اگر همهٔ وزن‌ها صفر باشند به‌طورِ مساوی تقسیم می‌شود.
    """
    n = len(weights)
    if n == 0:
        return []
    total = rial(total)
    s = sum(weights, ZERO)
    if s <= 0:
        weights = [ONE] * n
        s = Decimal(n)
    raw = [total * w / s for w in weights]
    floors = [r.to_integral_value(rounding="ROUND_FLOOR") for r in raw]
    rest = int(total - sum(floors, ZERO))
    order = sorted(range(n), key=lambda i: (raw[i] - floors[i]), reverse=True)
    for i in order[: max(rest, 0)]:
        floors[i] += 1
    if rest < 0:  # فقط اگر total منفی باشد
        for i in order[: -rest]:
            floors[i] -= 1
    return floors


# ------------------------------------------------------------------ تبدیلِ اینکوترمز

def _ins_k(rate_pct: Decimal) -> Decimal:
    """ضریبِ بیمه نسبت به ارزشِ CIF: نرخِ بیمه × ۱۱۰٪."""
    return pct(rate_pct) * INSURANCE_FACTOR


@guarded
def convert_incoterm(from_term: str, to_term: str, price, costs: dict | None = None, insurance_rate_pct=None) -> dict:
    """قیمتِ کالا را از یک قاعدهٔ اینکوترمز به قاعدهٔ دیگر تبدیل می‌کند.

    ورودی: from_term/to_term (مثلاً FOB، CIF)، price (قیمتِ کلِ فروشنده در from_term)، costs (دیکشنریِ هزینه‌ها به همان ارز: origin_inland،
    export_clearance، origin_port، freight، insurance، dest_port، dest_inland، unloading، import_duties) و اختیاریِ insurance_rate_pct
    (اگر هزینهٔ بیمه را نداریم، نرخِ بیمه؛ فرمول: CIF = CFR ÷ (1 − 1٫1×نرخ)).
    خروجی: {price_from, exw_value, price_to, steps: [{component, label, sign, amount}], insurance, notes}.
    """
    f, t = str(from_term or "").upper(), str(to_term or "").upper()
    if f not in TERM_COMPONENTS or t not in TERM_COMPONENTS:
        raise CalcError("قاعدهٔ اینکوترمز ناشناخته است.")
    costs = {k: dec_nonneg(v, ZERO, COMPONENT_LABELS.get(k, k)) for k, v in as_dict(costs, "هزینه‌ها").items()}
    price = dec_nonneg(price, None, "قیمت")
    rate = dec_pct(insurance_rate_pct, None, "نرخِ بیمه") if insurance_rate_pct not in (None, "") else None
    k = _ins_k(rate) if rate is not None else None
    if k is not None and k >= 1:
        raise CalcError("نرخِ بیمه بیش‌ازحد بزرگ است.")
    use_rate = rate is not None and "insurance" not in costs
    inc_f, inc_t = TERM_COMPONENTS[f], TERM_COMPONENTS[t]
    steps: list[dict] = []
    # ۱) جداکردنِ ارزشِ EXW از قیمتِ مبدأ
    other_in_f = {c: costs.get(c, ZERO) for c in inc_f if c != "insurance"}
    ins_in_f = ZERO
    if "insurance" in inc_f:
        ins_in_f = price * k if use_rate else costs.get("insurance", ZERO)
    exw = price - sum(other_in_f.values(), ZERO) - ins_in_f
    for c, v in other_in_f.items():
        if v:
            steps.append({"component": c, "label": COMPONENT_LABELS[c], "sign": -1, "amount": v})
    if ins_in_f:
        steps.append({"component": "insurance", "label": COMPONENT_LABELS["insurance"], "sign": -1, "amount": money(ins_in_f, 4)})
    # ۲) افزودنِ هزینه‌های قاعدهٔ مقصد
    other_in_t = {c: costs.get(c, ZERO) for c in inc_t if c != "insurance"}
    pre = exw + sum(other_in_t.values(), ZERO)
    for c, v in other_in_t.items():
        if v:
            steps.append({"component": c, "label": COMPONENT_LABELS[c], "sign": 1, "amount": v})
    ins_t = ZERO
    if "insurance" in inc_t:
        ins_t = pre * k / (1 - k) if use_rate else costs.get("insurance", ZERO)
        if ins_t:
            steps.append({"component": "insurance", "label": COMPONENT_LABELS["insurance"], "sign": 1, "amount": money(ins_t, 4)})
    notes = []
    missing = [c for c in (inc_t ^ inc_f) if c not in costs and not (c == "insurance" and use_rate)]
    if missing:
        notes.append("برای این مؤلفه‌ها هزینه‌ای وارد نشد و صفر فرض شد: " + "، ".join(COMPONENT_LABELS[c] for c in sorted(missing)))
    return {"from_term": f, "to_term": t, "price_from": price, "exw_value": money(exw, 4), "price_to": money(pre + ins_t, 4), "insurance": money(ins_t, 4), "steps": steps, "notes": notes}


# ------------------------------------------------------------------ بهای تمام‌شدهٔ واردات

@guarded
def landed_cost(inp: dict) -> dict:
    """بهای تمام‌شدهٔ واردات (Landed cost) با ارزشِ گمرکی، حقوقِ ورودی (حقوق گمرکی + سود بازرگانی)، عوارض، ارزش‌افزوده و هزینه‌های محلی.

    ورودی (دیکشنری): currency، incoterm، fx_rate_pay (ریال به ازای هر واحدِ ارز که واقعاً می‌پردازیم)، fx_rate_customs (نرخِ مبنای گمرک؛ پیش‌فرض
    = نرخِ پرداخت)، lines[{name, qty, unit, unit_price, weight_kg, customs_duty_pct, commercial_profit_pct}]، هزینه‌های ارزیِ جدا
    (origin_inland، export_clearance، origin_port، freight، insurance)، dest_deductions (هزینه‌های مقصد که در قیمتِ DAP/DPU/DDP هست و از ارزشِ گمرکی
    کم می‌شود)، other_customs_additions، customs_duty_pct و commercial_profit_pct پیش‌فرض، levies[{name, pct|amount, base}]
    (base: customs_value | duty | duty_total | fixed)، vat_pct، vat_exempt، vat_recoverable، vat_base_includes_levies، local_costs[{name, amount}]،
    allocation (value|weight).
    خروجی: {landed_cost_irr، landed_cost_toman، total_cash_irr، per_unit_irr (فقط وقتی همهٔ سطرها یک واحد دارند)، per_kg_irr، goods_foreign، customs_value_foreign، customs_value_irr، duties_total_irr، levies_irr، vat_irr، vat_recoverable، local_costs_irr، uplift_pct، fx_rate_pay، fx_rate_customs، breakdown:[{key, label, amount}]، lines:[{i, name, qty, unit, unit_price, goods_pay, adds_pay, cv, duty_pct, duty, profit_pct, profit, levies, vat, local, total_cash, landed, unit_landed, per_kg}]، warnings}. همهٔ ریال‌ها صحیح‌اند.
    """
    inp = as_dict(inp, "ورودی")
    term = str(inp.get("incoterm") or "FOB").upper()
    if term not in TERM_COMPONENTS:
        raise CalcError("قاعدهٔ اینکوترمز ناشناخته است.")
    rate_pay = dec(inp.get("fx_rate_pay"), None, "نرخِ ارز (پرداخت)")
    if rate_pay <= 0:
        raise CalcError("نرخِ ارز باید بزرگ‌تر از صفر باشد.")
    rate_cus = dec(inp.get("fx_rate_customs"), rate_pay, "نرخِ مبنای گمرک")
    if rate_cus <= 0:
        rate_cus = rate_pay
    raw_lines = as_dict_list(inp.get("lines"), "سطرهای کالا")
    if not raw_lines:
        raise CalcError("دست‌کم یک سطرِ کالا لازم است.")
    alloc_by = "weight" if str(inp.get("allocation")) == "weight" else "value"
    def_duty = dec_pct(inp.get("customs_duty_pct"), ZERO, "حقوقِ گمرکی", PCT_MAX)
    def_profit = dec_pct(inp.get("commercial_profit_pct"), ZERO, "سود بازرگانی", PCT_MAX)
    vat_pct = dec_pct(inp.get("vat_pct"), ZERO, "ارزش‌افزوده")
    vat_exempt = bool(inp.get("vat_exempt"))
    vat_recoverable = inp.get("vat_recoverable", True) not in (False, "false", "0", 0)
    vat_incl_levies = bool(inp.get("vat_base_includes_levies"))
    duties_in_price = term == "DDP"

    lines = []
    for i, ln in enumerate(raw_lines):
        qty = dec(ln.get("qty"), None, "تعداد")
        unit_price = dec(ln.get("unit_price"), None, "قیمتِ واحد")
        if qty <= 0 or unit_price < 0:
            raise CalcError("تعداد باید مثبت و قیمتِ واحد نامنفی باشد.")
        lines.append({
            "i": i, "name": str(ln.get("name") or f"کالا {i + 1}"), "unit": str(ln.get("unit") or ""), "qty": qty, "unit_price": unit_price,
            "value_f": qty * unit_price, "weight": dec_nonneg(ln.get("weight_kg"), ZERO, "وزن"),
            "duty_pct": dec_pct(ln.get("customs_duty_pct"), def_duty, "حقوقِ گمرکی", PCT_MAX),
            "profit_pct": dec_pct(ln.get("commercial_profit_pct"), def_profit, "سود بازرگانی", PCT_MAX),
            "hs_code": str(ln.get("hs_code") or ""),
        })
    n = len(lines)
    goods_f = sum((l["value_f"] for l in lines), ZERO)
    weights_for = [l["weight"] for l in lines] if alloc_by == "weight" and any(l["weight"] > 0 for l in lines) else [l["value_f"] for l in lines]
    warnings: list[str] = []
    if alloc_by == "weight" and weights_for is not None and not any(l["weight"] > 0 for l in lines):
        warnings.append("وزنی وارد نشده بود؛ هزینه‌های مشترک به نسبتِ ارزش تقسیم شد.")

    inc = TERM_COMPONENTS[term]
    # هزینه‌های ارزیِ جدا که خریدار می‌پردازد (جزءِ قیمتِ فروشنده نیستند) و وارد ارزشِ گمرکی می‌شوند
    adds_f: dict[str, Decimal] = {}
    ignored = []
    for c in CUSTOMS_COMPONENTS:
        v = dec_nonneg(inp.get(c), ZERO, COMPONENT_LABELS[c])
        if c in inc:
            if v:
                ignored.append(COMPONENT_LABELS[c])
        else:
            adds_f[c] = v
    if ignored:
        warnings.append("در اینکوترمزِ %s این اقلام در قیمتِ کالا هست و دوباره حساب نشد: %s" % (term, "، ".join(ignored)))
    other_add_f = dec(inp.get("other_customs_additions"), ZERO, "افزوده‌های ارزشِ گمرکی")
    ded_raw = as_dict(inp.get("dest_deductions"), "کسرِ هزینه‌های مقصد")
    ded_f = sum((dec_nonneg(ded_raw.get(c), ZERO, COMPONENT_LABELS[c]) for c in ("dest_port", "dest_inland", "unloading", "import_duties") if c in inc), ZERO)
    net_adds_f = sum(adds_f.values(), ZERO) + other_add_f - ded_f
    if goods_f + net_adds_f < 0:
        raise CalcError("کسرِ هزینه‌های مقصد از ارزشِ گمرکی بیشتر از ارزشِ کالاست.")

    # ۱) ارزشِ گمرکیِ هر سطر
    share_adds = [net_adds_f * w / sum(weights_for, ZERO) if sum(weights_for, ZERO) > 0 else net_adds_f / n for w in weights_for]
    for l, sh in zip(lines, share_adds):
        l["cv_f"] = l["value_f"] + sh
        l["cv"] = rial(l["cv_f"] * rate_cus)
        l["duty"] = rial(l["cv"] * pct(l["duty_pct"]))
        l["profit"] = rial(l["cv"] * pct(l["profit_pct"]))
        l["goods_pay"] = rial(l["value_f"] * rate_pay)
    # ۲) هزینه‌های ارزیِ جدا (کرایه، بیمه، ...) به ریالِ پرداخت و تقسیم بینِ سطرها
    adds_pay_items = {c: rial(v * rate_pay) for c, v in adds_f.items() if v}
    other_add_pay = rial(other_add_f * rate_pay) if other_add_f else ZERO
    ded_pay_zero = ZERO
    share_w = weights_for
    pay_extra_total = sum(adds_pay_items.values(), ZERO) + other_add_pay
    for l, x in zip(lines, allocate(pay_extra_total, share_w)):
        l["adds_pay"] = x
    # ۳) عوارض
    levy_defs = as_dict_list(inp.get("levies"), "عوارض")
    levies_total = []
    cv_sum = sum((l["cv"] for l in lines), ZERO)
    duty_sum = sum((l["duty"] for l in lines), ZERO)
    profit_sum = sum((l["profit"] for l in lines), ZERO)
    for lv in levy_defs:
        base = str(lv.get("base") or "customs_value")
        name = str(lv.get("name") or "عوارض")
        if base == "fixed":
            amt = rial(dec_nonneg(lv.get("amount"), ZERO, name))
        else:
            p = pct(dec_pct(lv.get("pct"), ZERO, name, PCT_MAX))
            b = {"customs_value": cv_sum, "duty": duty_sum, "duty_total": duty_sum + profit_sum}.get(base)
            if b is None:
                raise CalcError(f"مبنای عوارضِ «{name}» نامعتبر است.")
            amt = rial(b * p)
        levies_total.append({"name": name, "base": base, "amount": amt})
    levy_sum = sum((x["amount"] for x in levies_total), ZERO)
    for l, x in zip(lines, allocate(levy_sum, [l["cv"] for l in lines])):
        l["levies"] = x
    # ۴) ارزش‌افزوده
    for l in lines:
        base_vat = l["cv"] + l["duty"] + l["profit"] + (l["levies"] if vat_incl_levies else ZERO)
        l["vat"] = ZERO if vat_exempt else rial(base_vat * pct(vat_pct))
        if duties_in_price:
            l["duty"] = l["profit"] = l["levies"] = l["vat"] = ZERO
    # ۵) هزینه‌های محلی (ریال)
    local_items = [{"name": str(x.get("name") or "هزینه"), "amount": rial(dec_nonneg(x.get("amount"), ZERO, "هزینهٔ محلی"))}
                   for x in as_dict_list(inp.get("local_costs"), "هزینه‌های محلی")]
    local_sum = sum((x["amount"] for x in local_items), ZERO)
    for l, x in zip(lines, allocate(local_sum, share_w)):
        l["local"] = x
    # ۶) جمع‌ها
    for l in lines:
        l["total_cash"] = l["goods_pay"] + l["adds_pay"] + l["duty"] + l["profit"] + l["levies"] + l["vat"] + l["local"]
        l["landed"] = l["total_cash"] - (l["vat"] if vat_recoverable else ZERO)
        l["unit_landed"] = rial(l["landed"] / l["qty"]) if l["qty"] else ZERO
        l["per_kg"] = rial(l["landed"] / l["weight"]) if l["weight"] > 0 else None
    tot = {k: sum((l[k] for l in lines), ZERO) for k in ("goods_pay", "adds_pay", "cv", "duty", "profit", "levies", "vat", "local", "total_cash", "landed")}
    units = {l["unit"] for l in lines}
    total_qty = sum((l["qty"] for l in lines), ZERO)
    total_w = sum((l["weight"] for l in lines), ZERO)
    breakdown = [{"key": "goods", "label": "بهای کالا (به نرخِ پرداخت)", "amount": tot["goods_pay"]}]
    for c, v in adds_pay_items.items():
        breakdown.append({"key": c, "label": COMPONENT_LABELS[c], "amount": v})
    if other_add_pay:
        breakdown.append({"key": "other_customs_additions", "label": "سایرِ افزوده‌های ارزشِ گمرکی (حق‌امتیاز، کمیسیون ...)", "amount": other_add_pay})
    breakdown += [
        {"key": "customs_duty", "label": "حقوقِ گمرکی", "amount": tot["duty"]},
        {"key": "commercial_profit", "label": "سودِ بازرگانی", "amount": tot["profit"]},
    ]
    for lv in levies_total:
        breakdown.append({"key": "levy", "label": lv["name"], "amount": lv["amount"] if not duties_in_price else ZERO})
    breakdown.append({"key": "vat", "label": "ارزش‌افزوده" + (" (قابلِ استرداد/تهاتر؛ در بهای تمام‌شده نمی‌آید)" if vat_recoverable else ""), "amount": tot["vat"]})
    for lv in local_items:
        breakdown.append({"key": "local", "label": lv["name"], "amount": lv["amount"]})
    if rate_cus != rate_pay:
        warnings.append("نرخِ مبنای گمرک با نرخِ پرداخت فرق دارد؛ حقوق و عوارض با نرخِ گمرک و بهای کالا با نرخِ پرداخت حساب شد.")
    if all(l["duty_pct"] == 0 and l["profit_pct"] == 0 for l in lines) and not duties_in_price:
        warnings.append("حقوقِ گمرکی و سودِ بازرگانی صفر وارد شده؛ نرخِ واقعیِ کدِ HS را از تعرفهٔ جاریِ گمرک بخوانید.")
    if duties_in_price:
        warnings.append("در DDP فروشنده حقوق و عوارض را می‌پردازد و در قیمتِ کالاست؛ حقوق و مالیات دوباره اضافه نشد.")
    for l in lines:
        if not l["hs_code"]:
            warnings.append(f"برای «{l['name']}» کدِ HS وارد نشده است.")
    result = {
        "incoterm": term, "currency": str(inp.get("currency") or ""), "fx_rate_pay": rate_pay, "fx_rate_customs": rate_cus,
        "goods_foreign": goods_f, "customs_value_foreign": sum((l["cv_f"] for l in lines), ZERO), "customs_value_irr": tot["cv"],
        "duties_total_irr": tot["duty"] + tot["profit"], "levies_irr": tot["levies"] if not duties_in_price else ZERO, "vat_irr": tot["vat"],
        "local_costs_irr": tot["local"], "total_cash_irr": tot["total_cash"], "landed_cost_irr": tot["landed"],
        "landed_cost_toman": tot["landed"] / 10, "vat_recoverable": vat_recoverable,
        "per_unit_irr": rial(tot["landed"] / total_qty) if len(units) == 1 and total_qty else None,
        "per_kg_irr": rial(tot["landed"] / total_w) if total_w > 0 else None,
        "uplift_pct": ((tot["landed"] / tot["goods_pay"] - 1) * HUNDRED).quantize(Decimal("0.01")) if tot["goods_pay"] else None,
        "breakdown": breakdown,
        "lines": [{k: l[k] for k in ("i", "name", "unit", "qty", "unit_price", "hs_code", "duty_pct", "profit_pct", "cv", "duty", "profit", "levies", "vat",
                                    "goods_pay", "adds_pay", "local", "total_cash", "landed", "unit_landed", "per_kg")} for l in lines],
        "warnings": warnings,
    }
    return result


# ------------------------------------------------------------------ قیمتِ صادراتی

EXPORT_TERMS = ("EXW", "FCA", "FOB", "CFR", "CIF", "CIP", "DAP")


@guarded
def export_price(inp: dict) -> dict:
    """قیمتِ صادراتی از هزینه تا اینکوترمز: هزینهٔ تولید ⇐ سود ⇐ EXW ⇐ FCA/FOB ⇐ CFR ⇐ CIF/CIP ⇐ DAP.

    ورودی: fx_rate (ریال به ازای هر واحدِ ارز)، unit_cost_irr، qty، margin_pct و margin_mode (markup روی هزینه | margin روی قیمت)،
    هزینه‌های ریالیِ کل (origin_inland_irr، export_clearance_irr، origin_port_irr، other_costs_irr[{name, amount}])، هزینه‌های ارزیِ کل
    (freight، insurance یا insurance_rate_pct، dest_port، dest_inland، unloading)، bank_charges_pct و commission_pct (درصد از مبلغِ فاکتور)،
    incentive_irr (مشوقِ صادراتیِ ثبت‌شده، فقط به‌عنوانِ درآمدِ جدا نمایش داده می‌شود).
    خروجی: {exw_irr، base_cost_irr، other_costs_irr، fx_rate، qty، terms: {EXW|FCA|FOB|CFR|CIF|CIP|DAP: {irr، foreign (جمعِ ارزی)، unit_foreign (هر واحد)، charges_irr، insurance_irr، profit_irr}}، profit_irr، profit_pct_of_cost، margin_pct_of_price، incentive_irr، profit_with_incentive_irr، fx_commitment_foreign (=FOB ارزی)، exw_profit_check_irr، notes}.
    قیمتِ هر قاعده طوری است که پس از هزینه‌ها، کارمزدها، کمیسیون و بیمه، دقیقاً سودِ خواسته می‌ماند.
    """
    inp = as_dict(inp, "ورودی")
    fx = dec(inp.get("fx_rate"), None, "نرخِ ارز")
    if fx <= 0:
        raise CalcError("نرخِ ارز باید مثبت باشد.")
    qty = dec(inp.get("qty"), ONE, "تعداد")
    if qty <= 0:
        raise CalcError("تعداد باید مثبت باشد.")
    unit_cost = dec_nonneg(inp.get("unit_cost_irr"), None, "هزینهٔ تمام‌شدهٔ هر واحد")
    base_cost = unit_cost * qty
    m = dec_pct(inp.get("margin_pct"), ZERO, "حاشیهٔ سود", Decimal("100000"))
    mode = "margin" if str(inp.get("margin_mode")) == "margin" else "markup"
    if mode == "margin":
        if m >= 100:
            raise CalcError("حاشیهٔ سود روی قیمت باید کمتر از ۱۰۰٪ باشد.")
        exw_irr = base_cost / (1 - pct(m))
    else:
        exw_irr = base_cost * (1 + pct(m))
    profit = exw_irr - base_cost
    other = sum((dec_nonneg(x.get("amount"), ZERO, "هزینه") for x in as_dict_list(inp.get("other_costs_irr"), "سایرِ هزینه‌ها")), ZERO)
    irr_costs = {
        "origin_inland": dec_nonneg(inp.get("origin_inland_irr"), ZERO, "حملِ داخلی"),
        "export_clearance": dec_nonneg(inp.get("export_clearance_irr"), ZERO, "ترخیصِ صادراتی"),
        "origin_port": dec_nonneg(inp.get("origin_port_irr"), ZERO, "بندرِ مبدأ"),
    }
    # سایرِ هزینه‌های ریالی (بسته‌بندی ویژه، آزمون، گواهی ...) بخشی از قیمتِ EXW به‌شمار می‌آیند
    exw_irr += other
    fx_costs = {c: dec_nonneg(inp.get(c), ZERO, COMPONENT_LABELS[c]) * fx for c in ("freight", "dest_port", "dest_inland", "unloading")}
    pct_total = pct(dec_pct(inp.get("bank_charges_pct"), ZERO, "کارمزدِ بانکی") + dec_pct(inp.get("commission_pct"), ZERO, "کمیسیون"))
    rate = dec_pct(inp.get("insurance_rate_pct"), None, "نرخِ بیمه") if inp.get("insurance_rate_pct") not in (None, "") else None
    abs_ins = dec_nonneg(inp.get("insurance"), ZERO, "بیمه") * fx
    if pct_total >= 1:
        raise CalcError("جمعِ کارمزد و کمیسیون باید کمتر از ۱۰۰٪ باشد.")
    terms = {}
    notes = []
    for t in EXPORT_TERMS:
        comps = TERM_COMPONENTS[t]
        pre = exw_irr + sum(irr_costs[c] for c in comps if c in irr_costs) + sum(fx_costs[c] for c in comps if c in fx_costs)
        ins = ZERO
        if "insurance" in comps:
            if rate is not None and abs_ins == 0:
                k = _ins_k(rate)
                price = pre / (1 - pct_total - k)
                ins = price * k
            else:
                price = (pre + abs_ins) / (1 - pct_total)
                ins = abs_ins
        else:
            price = pre / (1 - pct_total)
        charges = price * pct_total
        terms[t] = {"irr": rial(price), "foreign": money(price / fx, 2), "unit_foreign": money(price / fx / qty, 4), "insurance_irr": rial(ins),
                    "charges_irr": rial(charges), "profit_irr": rial(price - base_cost - other - sum(irr_costs[c] for c in comps if c in irr_costs)
                                                                 - sum(fx_costs[c] for c in comps if c in fx_costs) - ins - charges)}
    if rate is None and abs_ins == 0:
        notes.append("بیمه وارد نشد؛ قیمتِ CIF/CIP/DAP بدونِ بیمه حساب شده است.")
    missing_fr = [t for t in ("CFR", "CIF", "CIP", "DAP") if fx_costs["freight"] == 0]
    if missing_fr:
        notes.append("کرایهٔ حمل وارد نشد؛ قیمتِ CFR/CIF/CIP/DAP برابرِ FOB است. برای قیمتِ درست، کرایه را از فورواردر بگیرید.")
    incentive = dec_nonneg(inp.get("incentive_irr"), ZERO, "مشوقِ صادراتی")
    profit_exw = terms["EXW"]["profit_irr"]
    return {
        "fx_rate": fx, "qty": qty, "base_cost_irr": rial(base_cost), "exw_irr": rial(exw_irr), "profit_irr": rial(profit), "other_costs_irr": rial(other),
        "profit_pct_of_cost": (profit / base_cost * HUNDRED).quantize(Decimal("0.01")) if base_cost else None,
        "margin_pct_of_price": (profit / exw_irr * HUNDRED).quantize(Decimal("0.01")) if exw_irr else None,
        "terms": terms, "incentive_irr": rial(incentive), "profit_with_incentive_irr": rial(profit + incentive),
        "fx_commitment_foreign": terms["FOB"]["foreign"], "notes": notes, "exw_profit_check_irr": profit_exw,
    }


# ------------------------------------------------------------------ کانتینر

@guarded
def container_fit(volume_cbm, weight_kg, containers: list[dict], efficiency_pct=85) -> dict:
    """چند کانتینر از هر نوع لازم است؟ بر پایهٔ حجم (با ضریبِ بازدهِ چینش) و وزنِ خالص؛ بیشینهٔ این دو ملاک است.

    ورودی: volume_cbm، weight_kg، containers[{code, name, volume_cbm, max_payload_kg}]، efficiency_pct (پیش‌فرض ۸۵٪: بخشی از حجم به‌دلیلِ چینش هدر می‌رود).
    خروجی: {options: [{code, count, by_volume, by_weight, volume_util_pct, weight_util_pct, limiting}], lcl_hint, notes}.
    """
    vol, wt = dec_nonneg(volume_cbm, ZERO, "حجم"), dec_nonneg(weight_kg, ZERO, "وزن")
    eff = dec(efficiency_pct, Decimal("85"), "بازده")
    if not (0 < eff <= 100):
        raise CalcError("بازدهِ چینش باید بین ۱ تا ۱۰۰ باشد.")
    if vol <= 0 and wt <= 0:
        raise CalcError("حجم یا وزن را وارد کنید.")
    opts = []
    for c in containers:
        cap = dec(c["volume_cbm"], ZERO) * pct(eff)
        payload = dec(c["max_payload_kg"], ZERO)
        by_v = math.ceil(vol / cap) if cap > 0 and vol > 0 else 0
        by_w = math.ceil(wt / payload) if payload > 0 and wt > 0 else 0
        count = max(by_v, by_w, 1)
        opts.append({
            "code": c["code"], "name": c.get("name", ""), "count": count, "by_volume": by_v, "by_weight": by_w,
            "volume_util_pct": money(vol / (count * dec(c["volume_cbm"], ONE)) * HUNDRED, 1) if vol > 0 else ZERO,
            "weight_util_pct": money(wt / (count * payload) * HUNDRED, 1) if wt > 0 and payload > 0 else ZERO,
            "limiting": "weight" if by_w > by_v else "volume",
        })
    opts.sort(key=lambda o: (o["count"], o["code"]))
    notes = ["ظرفیتِ هر کانتینر تقریبی است؛ ابعادِ دقیق و وزنِ مجاز را از خطِ کشتیرانی بگیرید."]
    hint = None
    if 0 < vol <= Decimal("15"):
        hint = "حجم کم است؛ حملِ LCL (بارِ جزئی) را هم از فورواردر قیمت بگیرید (قاعدهٔ سرانگشتی: زیرِ حدودِ ۱۰ تا ۱۵ مترمکعب)."
    return {"volume_cbm": vol, "weight_kg": wt, "efficiency_pct": eff, "options": opts, "lcl_hint": hint, "notes": notes}


# ------------------------------------------------------------------ اعتبار اسنادی

@guarded
def lc_dates(shipment_date: date | None, expiry_date: date | None, latest_shipment: date | None = None, presentation_days: int = 21,
             today: date | None = None) -> dict:
    """مهلتِ ارائهٔ اسناد در اعتبار اسنادی بر پایهٔ UCP 600: حداکثر `presentation_days` روز (پیش‌فرض ۲۱) پس از بارگیری و نه دیرتر از انقضا.

    خروجی: {latest_presentation, binding ('expiry'|'presentation_days'|None)، days_left، warnings}. بررسیِ اسنادِ بانک تا ۵ روزِ بانکی است (ماده ۱۴).
    """
    today = today or date.today()
    warns: list[str] = []
    latest = None
    binding = None
    if shipment_date:
        by_days = shipment_date + timedelta(days=whole_days(presentation_days, 21, "مهلتِ ارائهٔ اسناد (روز)"))
        latest, binding = by_days, "presentation_days"
        if expiry_date and expiry_date < by_days:
            latest, binding = expiry_date, "expiry"
        if latest_shipment and shipment_date > latest_shipment:
            warns.append("تاریخِ بارگیری از آخرین مهلتِ بارگیریِ اعتبار گذشته است؛ مغایرتِ حتمی.")
    elif expiry_date:
        latest, binding = expiry_date, "expiry"
    if expiry_date and expiry_date < today:
        warns.append("اعتبار منقضی شده است.")
    if latest and latest < today:
        warns.append("مهلتِ ارائهٔ اسناد گذشته است.")
    return {"latest_presentation": latest, "binding": binding, "days_left": (latest - today).days if latest else None, "warnings": warns,
            "bank_review_days": 5}


@guarded
def lc_check(amount, lc_amount, tolerance_pct=0, shipment_date: date | None = None, latest_shipment: date | None = None, expiry_date: date | None = None,
             presentation_days: int = 21, today: date | None = None) -> dict:
    """بررسیِ سریعِ ریسکِ مغایرتِ اسناد با اعتبار: مبلغِ فاکتور، تاریخِ بارگیری و مهلتِ ارائه.

    خروجی: {ok, issues: [متنِ فارسی]، dates}. این بررسی جایگزینِ کنترلِ دقیقِ سندبه‌سند (ISBP) نیست.
    """
    a, la, tol = dec_nonneg(amount, ZERO, "مبلغِ فاکتور"), dec_nonneg(lc_amount, ZERO, "مبلغِ اعتبار"), dec_pct(tolerance_pct, ZERO, "رواداری")
    issues = []
    if la > 0 and a > la * (1 + pct(tol)):
        issues.append(f"مبلغِ فاکتور از مبلغِ اعتبار (با رواداری {tol}٪) بیشتر است.")
    d = lc_dates(shipment_date, expiry_date, latest_shipment, presentation_days, today)
    issues += d["warnings"]
    return {"ok": not issues, "issues": issues, "dates": d}


# ------------------------------------------------------------------ بازارشناسی

MARKET_CRITERIA = {
    "demand": ("اندازه و رشدِ تقاضا", Decimal("25")),
    "competition": ("شدتِ رقابت (۵ = رقابتِ کم)", Decimal("15")),
    "tariff_access": ("دسترسی و تعرفه (۵ = مانعِ کم)", Decimal("15")),
    "logistics": ("سهولتِ لجستیک (۵ = آسان)", Decimal("15")),
    "payment_risk": ("ریسکِ پرداخت (۵ = ریسکِ کم)", Decimal("15")),
    "compliance_risk": ("ریسکِ انطباق و تحریم (۵ = ریسکِ کم)", Decimal("15")),
}


@guarded
def market_score(scores: dict, weights: dict | None = None) -> dict:
    """نمرهٔ کلِ بازار (۰ تا ۱۰۰) از امتیازهای ۱ تا ۵ با وزن‌های پیش‌فرض (جمع ۱۰۰) و پیشنهادِ تصمیم.

    خروجی: {total, suggestion ('target'|'watch'|'drop')، missing}. معیارِ بدون امتیاز نمرهٔ صفر می‌گیرد و در `missing` می‌آید.
    """
    scores, weights = as_dict(scores, "امتیازها"), as_dict(weights, "وزن‌ها")
    w = {k: dec_nonneg(weights.get(k), v[1], MARKET_CRITERIA[k][0]) for k, v in MARKET_CRITERIA.items()}
    wsum = sum(w.values(), ZERO) or ONE
    total = ZERO
    missing = []
    for k in MARKET_CRITERIA:
        raw = scores.get(k)
        if raw in (None, ""):
            missing.append(k)
            continue
        s = dec(raw, ZERO, k)
        if not (1 <= s <= 5):
            raise CalcError(f"امتیازِ «{MARKET_CRITERIA[k][0]}» باید بین ۱ و ۵ باشد.")
        total += w[k] * s / 5
    total = (total / wsum * HUNDRED).quantize(Decimal("0.01"))
    return {"total": total, "suggestion": "target" if total >= 70 else "watch" if total >= 50 else "drop", "missing": missing}


# ------------------------------------------------------------------ تبدیلِ ارز

@guarded
def convert_currency(amount, rate_from_irr, rate_to_irr) -> dict:
    """تبدیلِ مبلغ از یک ارز به ارزِ دیگر با نرخ‌های ریالی (ریال به ازای هر واحد). ریال خودش نرخِ ۱ دارد.

    خروجی: {amount, to_amount, irr, toman}.
    """
    a, rf, rt = dec(amount, None, "مبلغ"), dec(rate_from_irr, None, "نرخِ مبدأ"), dec(rate_to_irr, None, "نرخِ مقصد")
    if rf <= 0 or rt <= 0:
        raise CalcError("نرخ‌ها باید مثبت باشند.")
    irr = a * rf
    return {"amount": a, "irr": rial(irr), "toman": rial(irr / 10), "to_amount": money(irr / rt, 4)}


def jsonable(obj):
    """هر `Decimal`/`date` داخلِ ساختارِ تو در توی دیکشنری/فهرست را به رشته تبدیل می‌کند (برای JSON؛ بدونِ از دست رفتنِ دقت)."""
    if isinstance(obj, Decimal):
        s = format(obj, "f")
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return s or "0"
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [jsonable(v) for v in obj]
    return obj
