"""ساختِ اسنادِ تجاریِ PDF (پیش‌فاکتور، فاکتورِ تجاری، پکینگ‌لیست، قیمت‌دهی/درخواستِ قیمت) به فارسی، انگلیسی یا دوزبانه.

جریان: `make_snapshot(deal, kind, lang, extras, user)` یک «عکسِ لحظه‌ای» JSON از پرونده می‌سازد (در `GeneratedDocument.snapshot` ذخیره می‌شود تا
چاپِ دوباره دقیقاً همان باشد)؛ `render_pdf(snapshot)` از روی آن PDF می‌سازد (pdfkit.Pdf). زبان‌ها: fa (راست‌به‌چپ، ارقام و تاریخِ فارسی)،
en (چپ‌به‌راست)، bi (چپ‌به‌راست با برچسبِ انگلیسی و فارسی کنار هم).

جهتِ فروشنده/خریدار: در صادرات فروشنده «ما» (تنظیماتِ فروشگاه) و خریدار «طرفِ پرونده» است؛ در واردات برعکس.
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from apps.common.fatext import fa_digits
from services.audio.fa_pron.numwords import cardinal

from . import inputs, params, services
from .calc import jsonable, money
from .pdfkit import Pdf

KINDS = ("proforma", "commercial_invoice", "packing_list", "quote")

#: کلید ⇐ (English, فارسی)
L = {
    "proforma": ("PROFORMA INVOICE", "پیش‌فاکتور"), "commercial_invoice": ("COMMERCIAL INVOICE", "فاکتورِ تجاری"),
    "packing_list": ("PACKING LIST", "فهرستِ بسته‌بندی"), "quote": ("QUOTATION", "قیمت‌دهی"), "rfq": ("REQUEST FOR QUOTATION", "درخواستِ قیمت"),
    "no": ("No.", "ردیف"), "date": ("Date", "تاریخ"), "valid": ("Valid until", "اعتبار تا"), "ref": ("Reference", "مرجع"), "seller": ("Seller / Exporter", "فروشنده"),
    "buyer": ("Buyer / Consignee", "خریدار"), "desc": ("Description of goods", "شرحِ کالا"), "hs": ("HS code", "کدِ HS"), "qty": ("Quantity", "تعداد"),
    "unit": ("Unit", "یکا"), "price": ("Unit price", "قیمتِ واحد"), "amount": ("Amount", "مبلغ"), "subtotal": ("Subtotal", "جمعِ کالا"), "total": ("TOTAL", "جمعِ کل"),
    "incoterm": ("Incoterms® 2020", "اینکوترمز ۲۰۲۰"), "payment": ("Payment terms", "شرایطِ پرداخت"), "delivery": ("Delivery / lead time", "تحویل / زمان"),
    "origin": ("Country of origin", "کشورِ مبدأ"), "loading": ("Port of loading", "بندرِ بارگیری"), "discharge": ("Port of discharge", "بندرِ تخلیه"),
    "mode": ("Mode of transport", "نوعِ حمل"), "bank": ("Bank details", "مشخصاتِ بانکی"), "notes": ("Notes", "یادداشت"), "sign": ("Authorized signature & stamp", "مهر و امضا"),
    "packages": ("Packages", "بسته"), "ptype": ("Package type", "نوعِ بسته"), "net": ("Net weight (kg)", "وزنِ خالص (کیلوگرم)"), "gross": ("Gross weight (kg)", "وزنِ ناخالص (کیلوگرم)"),
    "volume": ("Volume (CBM)", "حجم (مترمکعب)"), "marks": ("Shipping marks", "علامت‌گذاری"), "freight": ("Freight", "کرایهٔ حمل"), "insurance": ("Insurance", "بیمه"),
    "discount": ("Discount", "تخفیف"), "currency": ("Currency", "ارز"), "tel": ("Tel", "تلفن"), "email": ("Email", "ایمیل"), "taxid": ("Economic code", "کدِ اقتصادی"),
    "page": ("Page", "صفحه"), "of": ("of", "از"), "rfq_note": ("Please quote your best price, lead time and payment terms for the items below.", "لطفاً بهترین قیمت، زمانِ تحویل و شرایطِ پرداخت را برای اقلامِ زیر اعلام کنید."),
    "totals_w": ("Totals", "جمع‌ها"), "words": ("Amount in words", "مبلغ به حروف"),
}
#: روشِ پرداخت ⇐ (English، فارسی) برای «شرایطِ پرداخت» در سند؛ سندِ en فقط انگلیسی و سندِ fa فقط فارسی می‌گیرد
PAYMENT_NAMES = {
    "advance": ("Advance payment (bank transfer)", "پیش‌پرداخت (حواله بانکی)"), "open_account": ("Open account", "حساب باز / نسیه"),
    "collection_dp": ("Documentary collection - D/P (documents against payment)", "برات اسنادی: اسناد در برابر پرداخت (D/P)"),
    "collection_da": ("Documentary collection - D/A (documents against acceptance)", "برات اسنادی: اسناد در برابر قبولی (D/A)"),
    "lc_sight": ("Documentary letter of credit at sight (L/C)", "اعتبار اسنادی دیداری (L/C at sight)"),
    "lc_usance": ("Documentary letter of credit - usance (L/C)", "اعتبار اسنادی مدت‌دار (usance)"),
    "mixed": ("Mixed (advance payment + balance)", "ترکیبی (پیش‌پرداخت + باقی‌مانده)"),
}
MODE_NAMES = {"sea": ("Sea freight", "دریایی"), "air": ("Air freight", "هوایی"), "road": ("Road (truck)", "جاده‌ای"), "rail": ("Rail", "ریلی"),
              "multimodal": ("Multimodal", "ترکیبی"), "courier": ("Courier", "پیک"), "": ("", "")}
#: یکای رایج که کاربر فارسی نوشته، در سندِ انگلیسی و دوزبانه؛ یکای دیگر همان‌طور چاپ می‌شود
UNITS_EN = {"عدد": "pcs", "دستگاه": "unit", "کیلوگرم": "kg", "کیلو": "kg", "گرم": "g", "تن": "ton", "متر": "m", "مترمربع": "m²", "مترمکعب": "m³", "لیتر": "L",
            "رول": "roll", "حلقه": "roll", "شاخه": "piece", "جفت": "pair", "بسته": "pack", "کارتن": "carton", "کیسه": "bag", "ست": "set"}
GREY, DARK, LIGHT = "0.90 0.92 0.95", "0.12 0.20 0.33", "0.97 0.97 0.98"


def _party(obj) -> dict:
    """مشخصاتِ یک طرف (Party) را به دیکشنریِ ساده برای عکسِ لحظه‌ای تبدیل می‌کند."""
    if obj is None:
        return {}
    return {"name_en": obj.name_en, "name_fa": obj.name_fa, "address": obj.address, "city": obj.city, "country_en": obj.country.name_en if obj.country_id else "",
            "country_fa": obj.country.name_fa if obj.country_id else "", "phone": obj.phone, "email": obj.email, "contact": obj.contact_person, "tax_id": obj.tax_id}


def _us(settings_obj, store) -> dict:
    """مشخصاتِ شرکتِ ما از تنظیماتِ تجارتِ فروشگاه؛ هر چه آنجا خالی است از خودِ فروشگاه (نامِ فارسی، تلفن، ایمیل، نشانی، لوگو) برداشته می‌شود تا
    سند بی راهِ تماس به دستِ مشتری نرسد."""
    c = store.contact if isinstance(store.contact, dict) else {}
    return {"name_en": settings_obj.legal_name_en or store.name, "name_fa": settings_obj.legal_name_fa or store.brand_name_fa or store.name,
            "address_en": settings_obj.address_en, "address_fa": settings_obj.address_fa or str(c.get("address") or ""),
            "phone": settings_obj.phone or str(c.get("phone") or ""), "email": settings_obj.email or str(c.get("email") or ""), "website": settings_obj.website,
            "tax_id": settings_obj.economic_code, "country_en": "Iran", "country_fa": "ایران", "logo": store.logo.name if store.logo else ""}


def phone_text(v: str, lang: str) -> str:
    """تلفن برای سند: فارسی «۰۹۱۲ ۰۰۰ ۰۰۰۰»، انگلیسی و دوزبانه «+98 912 000 0000» (خریدارِ خارجی باید بتواند بگیرد). شمارهٔ ناشناخته دست نمی‌خورد."""
    raw = str(v or "").strip()
    d = "".join(str(int(ch)) for ch in raw if ch.isdigit())
    if d.startswith("0098"):
        d = "0" + d[4:]
    elif d.startswith("98") and len(d) == 12:
        d = "0" + d[2:]
    if len(d) != 11 or not d.startswith("0") or any(ch.isalpha() for ch in raw):
        return raw
    a, b, c = (d[1:4], d[4:7], d[7:]) if d[1] == "9" else (d[1:3], d[3:7], d[7:])
    return fa_digits(f"0{a} {b} {c}") if lang == "fa" else f"+98 {a} {b} {c}"


def _logo(name: str):
    """لوگوی ذخیره‌شده در عکسِ لحظه‌ای را باز می‌کند (بی حاشیهٔ شفاف)؛ نبودن یا خرابیِ فایل ⇒ None و سند بی‌لوگو ساخته می‌شود."""
    from django.core.files.storage import default_storage
    from PIL import Image

    if not name:
        return None
    try:
        with default_storage.open(name) as f:
            im = Image.open(f).convert("RGBA")
        return im.crop(im.getchannel("A").getbbox() or (0, 0, *im.size))
    except Exception:  # noqa: BLE001 - لوگو زینت است؛ سند باید ساخته شود
        return None


def amount_words(total, code: str, name_fa: str) -> str:
    """مبلغ به حروف برای سندِ فارسی: «ده میلیون ریال (یک میلیون تومان)»، «سیصد و شصت دلارِ آمریکا». مبلغِ اعشاری ⇒ متنِ خالی (رقمش در جدول هست)."""
    d = Decimal(str(total or 0))
    if d <= 0 or d != d.to_integral_value() or d >= Decimal(10) ** 18:
        return ""
    n = int(d)
    say = lambda v: cardinal(v).replace("نُه", "نه")  # noqa: E731
    if code == "IRR":
        return f"{say(n)} ریال" + (f" ({say(n // 10)} تومان)" if n % 10 == 0 else "")
    return f"{say(n)} {name_fa or code}"


def make_snapshot(deal, kind: str, lang: str = "bi", extras: dict | None = None, issued_on: dt.date | None = None) -> dict:
    """عکسِ لحظه‌ای از پرونده برای یک نوع سند (JSON‌پذیر).

    ورودی: deal، kind (از KINDS)، lang (fa|en|bi)، extras (valid_until، freight، insurance، discount، notes، marks، other_charges[{label_en,label_fa,amount}]).
    `extras` با `inputs.clean_doc_extras` اعتبارسنجی می‌شود: رقم‌های فارسی و جداکنندهٔ هزارگان («۱٬۲۰۰») قبول، و غیرعدد، NaN، `1e400`، منفی و
    مبلغِ بیش از ۱۰¹⁵ رد می‌شود. تخفیفِ بیشتر از جمعِ کالا و هزینه‌ها (جمعِ منفی) هم رد می‌شود.
    خطا: TradeError (۴۰۰) اگر سطرِ کالا یا ارز نبود یا ورودی نامعتبر بود.
    """
    if kind not in KINDS:
        raise services.TradeError("نوعِ سندِ نامعتبر است.", "bad_kind")
    if lang not in ("fa", "en", "bi"):
        raise services.TradeError("زبانِ سند باید fa، en یا bi باشد.", "bad_lang")
    lines = list(deal.lines.select_related("origin_country").order_by("order", "id"))
    if not lines:
        raise services.TradeError("برای ساختنِ سند دست‌کم یک سطرِ کالا در پرونده لازم است.", "no_lines")
    if kind != "packing_list" and deal.currency_id is None:
        raise services.TradeError("ارزِ پرونده را مشخص کنید.", "no_currency")
    extras = inputs.clean_doc_extras(extras)
    s = params.get_settings(deal.store)
    us, other = _us(s, deal.store), _party(deal.party)
    seller, buyer = (us, other) if deal.direction == "export" else (other, us)
    issued = issued_on or dt.date.today()
    valid = extras.get("valid_until")
    if kind in ("proforma", "quote") and not valid:
        valid = issued + dt.timedelta(days=min(max(int(deal.validity_days or 0), 0), inputs.DAYS_MAX))
    out_lines = []
    for i, l in enumerate(lines, 1):
        out_lines.append({
            "no": i, "desc_en": l.description_en or (l.product.name_en if l.product_id else ""), "desc_fa": l.description_fa or (l.product.name_fa if l.product_id else ""),
            "hs": l.hs_code, "qty": l.qty, "unit": l.unit, "unit_price": l.unit_price, "amount": l.amount, "packages": l.packages, "ptype": l.package_type,
            "net": l.net_weight_kg, "gross": l.gross_weight_kg, "volume": l.volume_cbm, "origin": l.origin_country.name_en if l.origin_country_id else "", "remarks": l.remarks,
        })
    charges = []
    for key in ("freight", "insurance"):
        if extras.get(key):
            charges.append({"label_en": L[key][0], "label_fa": L[key][1], "amount": extras[key]})
    for c in extras.get("other_charges") or []:
        charges.append({"label_en": c["label_en"], "label_fa": c["label_fa"], "amount": c["amount"]})
    discount = extras.get("discount") or Decimal("0")
    goods = sum((x["amount"] for x in out_lines), Decimal("0"))
    if kind in ("proforma", "commercial_invoice", "quote") and goods <= 0:
        raise services.TradeError("قیمتِ هیچ کالایی وارد نشده و جمعِ سند صفر می‌شود؛ اول قیمتِ واحد را در سطرهای پرونده بنویسید.", "no_price")
    total = goods + sum((c["amount"] for c in charges), Decimal("0")) - discount
    if total < 0:
        raise services.TradeError("تخفیف از جمعِ کالا و هزینه‌ها بیشتر است؛ جمعِ سند منفی می‌شود.", "bad_discount")
    snap = {
        "kind": kind, "lang": lang, "rfq": bool(kind == "quote" and deal.direction == "import"), "deal_number": deal.number, "direction": deal.direction,
        "issued_on": issued, "valid_until": valid, "seller": seller, "buyer": buyer, "lines": out_lines, "charges": charges, "discount": discount,
        "goods_total": goods, "total": total, "currency": deal.currency.code if deal.currency_id else "",
        "currency_fa": deal.currency.name_fa if deal.currency_id else "", "decimals": deal.currency.decimals if deal.currency_id else 2, "incoterm": deal.incoterm.code if deal.incoterm_id else "",
        "named_place": deal.named_place, "payment_terms": deal.payment_terms_en or "", "payment_method": deal.get_payment_method_display(), "payment_key": deal.payment_method,
        "delivery_terms": deal.delivery_terms_en,
        "origin_country": deal.origin_country.name_en if deal.origin_country_id else "", "port_loading": deal.port_loading, "port_discharge": deal.port_discharge,
        "mode": deal.transport_mode, "bank_details": s.bank_details_en, "notes": extras.get("notes", ""), "marks": extras.get("marks", ""),
        "footer_en": s.doc_footer_en, "footer_fa": s.doc_footer_fa,
    }
    return jsonable(snap)


# ------------------------------------------------------------------ نمایش

def _num(v, lang: str, places: int = 2, min_places: int | None = None) -> str:
    """عددِ قابلِ نمایش با جداکنندهٔ هزارگان؛ صفرهای اضافیِ اعشار تا `min_places` (پیش‌فرض = places) حذف می‌شود؛ در زبانِ فارسی ارقامِ فارسی."""
    d = money(Decimal(str(v or 0)), places)
    text = f"{d:,.{places}f}"
    keep = places if min_places is None else min_places
    if places > keep and "." in text:
        a, b = text.split(".")
        b = b.rstrip("0").ljust(keep, "0")
        text = a + ("." + b if b else "")
    return fa_digits(text.replace(",", "٬").replace(".", "٫")) if lang == "fa" else text


def _date(v: str | None, lang: str) -> str:
    """تاریخ: fa ⇐ جلالی؛ en ⇐ میلادی؛ bi ⇐ هر دو."""
    if not v:
        return ""
    d = dt.date.fromisoformat(v) if isinstance(v, str) else v
    g, j = d.isoformat(), services.jalali_text(d)
    return fa_digits(j) if lang == "fa" else g if lang == "en" else f"{g} ({fa_digits(j)})"


class _Doc:
    """سازندهٔ صفحه‌های یک سند از روی عکسِ لحظه‌ای (چینش، جدول، شکستنِ صفحه، پانویس)."""

    M = 36.0  # حاشیه

    def __init__(self, snap: dict):
        """ورودی: عکسِ لحظه‌ای؛ صفحهٔ اول ساخته می‌شود."""
        self.s = snap
        self.lang = snap["lang"]
        self.rtl = self.lang == "fa"
        title = (L["rfq"] if snap.get("rfq") else L[snap["kind"]])
        self.pdf = Pdf(title=f"{title[0]} {snap['deal_number']}", author=snap["seller"].get("name_en") or "", subject=title[1], lang="fa-IR" if self.rtl else "en")
        self.page = self.pdf.new_page()
        self.y = 0.0
        self.W = self.page.w - 2 * self.M

    # --- ابزارهای برچسب
    def lab(self, key: str) -> tuple[str, str]:
        """برچسبِ (اصلی، دومی) بر پایهٔ زبان: fa ⇐ (فارسی، ''); en ⇐ (English، ''); bi ⇐ (English، فارسی)."""
        en, fa = L[key]
        return (fa, "") if self.lang == "fa" else (en, "") if self.lang == "en" else (en, fa)

    def num(self, v, places=2, min_places=None) -> str:
        """عددِ قالب‌بندی‌شده (ارقامِ فارسی در سندِ فارسی)."""
        return _num(v, self.lang, places, min_places)

    @property
    def dec(self) -> int:
        """شمارِ رقمِ اعشارِ ارزِ سند (ریال صفر، دلار دو)؛ عکسِ لحظه‌ایِ قدیمی ⇒ ۲."""
        return int(self.s.get("decimals", 2))

    def cur(self, long: bool = False) -> str:
        """نامِ ارز به زبانِ سند: فارسی «ریال»، «دلارِ آمریکا»؛ وگرنه کدِ سه‌حرفی. long: در جعبهٔ مشخصات کد هم کنارش می‌آید."""
        code, fa = self.s.get("currency") or "", self.s.get("currency_fa") or ""
        if not self.rtl or not fa:
            return code
        return "ریال" if code == "IRR" else f"{fa} ({code})" if long else fa

    def x_edge(self) -> tuple[float, str]:
        """(مختصاتِ ابتدای خط، align) برای متنِ هم‌جهت با سند: راست‌به‌چپ ⇐ لبهٔ راست."""
        return (self.page.w - self.M, "r") if self.rtl else (self.M, "l")

    def new_page(self) -> None:
        """صفحهٔ تازه با سرِ کوچک (شمارهٔ سند)."""
        self.page = self.pdf.new_page()
        self.y = self.M + 6
        x, al = self.x_edge()
        self.page.text(x, self.y + 6, f"{self.s['deal_number']} — {self.lab(self.s['kind'])[0]}", 8, color="0.4 0.4 0.4", align=al)
        self.y += 20

    def need(self, h: float) -> None:
        """اگر `h` پوینت جا نیست، صفحهٔ تازه می‌گشاید."""
        if self.y + h > self.page.h - self.M - 30:
            self.new_page()

    # --- بخش‌ها
    def header(self) -> None:
        """سرِ سند: نامِ شرکت، عنوان و شمارهٔ سند."""
        p, s = self.page, self.s
        sel = s["seller"]
        p.rect(0, 0, p.w, 70, fill=DARK, stroke=None)
        x, al = self.x_edge()
        name = sel.get("name_fa") if self.rtl else sel.get("name_en")
        logo = _logo(sel.get("logo") or "")
        room = self.W
        if logo is not None:                               # لوگو روی پلاکِ سفید، آن سوی نوار
            lw = min(120.0, max(46.0, 38.0 * logo.width / logo.height + 12))
            lx = self.M if self.rtl else p.w - self.M - lw
            p.rect(lx, 11, lw, 48, fill="1 1 1", stroke=None)
            p.image(lx + 6, 15, lw - 12, 40, logo)
            room -= lw + 14
        sub = [str(t) for t in (phone_text(sel.get("phone"), self.lang), sel.get("email"), sel.get("website"), sel.get("address_fa") if self.rtl else sel.get("address_en")) if t]
        p.text(x, 30 if sub else 41, name or "", 15, bold=True, align=al, color="1 1 1")
        while sub and p.pdf.regular.width("  |  ".join(sub), 8) > room:      # جا نشد ⇒ نشانیِ بلند در جعبهٔ فروشنده هست
            sub.pop()
        p.text(x, 48, "  |  ".join(sub), 8, align=al, color="0.85 0.88 0.93")
        title = L["rfq"] if s.get("rfq") else L[s["kind"]]
        self.y = 92
        ex, eal = (p.w - self.M, "r") if self.rtl else (self.M, "l")
        if self.lang == "bi":
            p.text(ex, self.y, title[0], 17, bold=True, align=eal, color=DARK)
            p.text(p.w - self.M, self.y, title[1], 15, bold=True, align="r", color=DARK)
        else:
            p.text(ex, self.y, title[1] if self.rtl else title[0], 17, bold=True, align=eal, color=DARK)
        self.y += 10

    def meta(self) -> None:
        """جعبهٔ مشخصات: شماره، تاریخ، اعتبار، ارز و شرایط."""
        s = self.s
        rows = [("ref", s["deal_number"]), ("date", _date(s["issued_on"], self.lang))]
        if s.get("valid_until"):
            rows.append(("valid", _date(s["valid_until"], self.lang)))
        if s.get("currency") and s["kind"] != "packing_list":
            rows.append(("currency", self.cur(long=True)))
        if s.get("incoterm"):
            rows.append(("incoterm", f"{s['incoterm']} {s['named_place']}".strip()))
        self._kv_box(rows)

    def _kv_box(self, rows: list[tuple[str, str]], cols: int = 2) -> None:
        """جعبهٔ «برچسب: مقدار» در چند ستون با پس‌زمینهٔ ملایم."""
        p = self.page
        cell_w = self.W / cols
        n = len(rows)
        h = 22.0 * ((n + cols - 1) // cols) + 8
        self.need(h)
        p.rect(self.M, self.y, self.W, h, fill=LIGHT)
        for i, (k, v) in enumerate(rows):
            r, c = divmod(i, cols)
            cx = (p.w - self.M - c * cell_w - 8) if self.rtl else (self.M + c * cell_w + 8)
            al = "r" if self.rtl else "l"
            yy = self.y + 16 + r * 22
            a, b = self.lab(k)
            p.text2(cx, yy - 1, a, b, 7.5, align=al, color="0.35 0.35 0.4", suffix=":")
            p.text(cx, yy + 9, str(v), 9, bold=True, align=al)
        self.y += h + 10

    def parties(self) -> None:
        """دو جعبهٔ فروشنده و خریدار کنارِ هم."""
        p, s = self.page, self.s
        boxes = [("seller", s["seller"]), ("buyer", s["buyer"])]
        if self.rtl:
            boxes.reverse()
        bw = (self.W - 12) / 2
        info = []
        for key, party in boxes:
            lines = [(party.get("name_fa") if self.rtl else party.get("name_en")) or party.get("name_en") or party.get("name_fa") or "—"]
            addr = party.get("address_fa") if self.rtl else party.get("address_en")
            addr = addr or party.get("address") or ""
            city = party.get("city", "")
            country = party.get("country_fa") if self.rtl else party.get("country_en")
            tax = f"{self.lab('taxid')[0]}: {party['tax_id']}" if party.get("tax_id") else ""
            for t in (addr, ("، " if self.rtl else ", ").join(x for x in (city, country) if x), party.get("contact"), phone_text(party.get("phone"), self.lang), party.get("email"), tax):
                if t:
                    lines += [w for w in self.page.wrap(str(t), 9, bw - 12) if w][:3]
            info.append((key, lines))
        hmax = max(len(x[1]) for x in info) * 12 + 26
        self.need(hmax)
        for idx, (key, lines) in enumerate(info):
            x = self.M + idx * (bw + 12)
            p.rect(x, self.y, bw, hmax, stroke="0.6 0.62 0.68")
            a, b = self.lab(key)
            p.rect(x, self.y, bw, 16, fill=GREY, stroke="0.6 0.62 0.68")
            tx, al = (x + bw - 6, "r") if self.rtl else (x + 6, "l")
            p.text2(tx, self.y + 11.5, a, b, 8, bold=True, align=al)
            for j, t in enumerate(lines):
                p.text(tx, self.y + 29 + j * 12, t if j else t[:70], 9 if j else 10, bold=(j == 0), align=al)
        self.y += hmax + 10

    def table(self, cols: list[tuple[str, float, str]], rows: list[list[str]], total_row: list[str] | None = None) -> None:
        """جدول با سرستونِ تکرارشونده در صفحه‌های بعد. cols: [(کلیدِ برچسب، سهمِ پهنا، align)]؛ rows: متنِ هر سلول."""
        p = self.page
        wsum = sum(c[1] for c in cols)
        widths = [self.W * c[1] / wsum for c in cols]
        order = list(range(len(cols)))
        if self.rtl:
            order.reverse()  # ستونِ اول در راست
        xs, cursor = {}, self.M
        for i in order:
            xs[i] = cursor
            cursor += widths[i]

        def edge(i: int, al: str) -> tuple[float, str]:
            """(x، align) ِ متنِ ستونِ i: عدد به لبهٔ پایانی، «c» وسط، متن به لبهٔ آغاز."""
            if al == "c":
                return xs[i] + widths[i] / 2, "c"
            right = (al == "n") != self.rtl
            return (xs[i] + widths[i] - 4, "r") if right else (xs[i] + 4, "l")

        def head() -> None:
            """سرستون‌ها."""
            hh = 28.0 if self.lang == "bi" else 20.0
            self.need(hh + 30)
            pg = self.page
            pg.rect(self.M, self.y, self.W, hh, fill=DARK, stroke=None)
            for i, (key, _, al) in enumerate(cols):
                a, b = self.lab(key)
                cx, ca = edge(i, al)                       # هم‌راستا با عددهای زیرش
                pg.text(cx, self.y + (11 if b else 13.5), a, 7.5, bold=True, align=ca, color="1 1 1")
                if b:
                    pg.text(cx, self.y + 22, b, 7, align=ca, color="0.85 0.88 0.93")
            self.y += hh

        head()
        for ri, row in enumerate(rows + ([total_row] if total_row else [])):
            is_total = total_row is not None and ri == len(rows)
            wrapped = []
            for i, cell in enumerate(row):
                wrapped.append(self.page.wrap(str(cell), 8.5, widths[i] - 8, bold=is_total))
            rh = max(len(w) for w in wrapped) * 11 + 8
            if self.y + rh > self.page.h - self.M - 30:
                self.new_page()
                head()
            pg = self.page
            if is_total:
                pg.rect(self.M, self.y, self.W, rh, fill=GREY, stroke="0.6 0.62 0.68")
            elif ri % 2:
                pg.rect(self.M, self.y, self.W, rh, fill=LIGHT, stroke=None)
            for i, w in enumerate(wrapped):
                tx, a = edge(i, cols[i][2])
                for j, t in enumerate(w):
                    pg.text(tx, self.y + 12 + j * 11, t, 8.5, bold=is_total, align=a)
            pg.line(self.M, self.y + rh, self.M + self.W, self.y + rh, 0.3, "0.75 0.77 0.8")
            self.y += rh
        self.y += 8

    def totals(self) -> None:
        """جعبهٔ جمع‌ها (کالا، هزینه‌های افزوده، تخفیف، جمعِ کل)."""
        s = self.s
        rows = [(self.lab("subtotal"), self.num(s["goods_total"], self.dec))]
        for c in s["charges"]:
            rows.append((((c["label_fa"] or c["label_en"]) if self.rtl else (c["label_en"] or c["label_fa"]), ""), self.num(c["amount"], self.dec)))
        if Decimal(str(s["discount"])) != 0:
            rows.append((self.lab("discount"), "-" + self.num(s["discount"], self.dec)))
        rows.append((self.lab("total"), f"{self.num(s['total'], self.dec)} {self.cur()}"))
        bw = 230.0
        h = len(rows) * 16 + 6
        self.need(h + 10)
        p = self.page
        x = self.M if self.rtl else self.page.w - self.M - bw
        p.rect(x, self.y, bw, h, fill=LIGHT)
        for i, ((a, b), v) in enumerate(rows):
            yy = self.y + 14 + i * 16
            last = i == len(rows) - 1
            p.text2((x + bw - 8) if self.rtl else (x + 8), yy, a, b, 9, bold=last, align="r" if self.rtl else "l")
            p.text((x + 8) if self.rtl else (x + bw - 8), yy, v, 9.5 if last else 9, bold=last, align="l" if self.rtl else "r")
        self.y += h + 12
        if self.rtl:
            self.kv_text("words", amount_words(s["total"], s.get("currency") or "", s.get("currency_fa") or ""))

    def kv_text(self, key: str, text: str) -> None:
        """یک پاراگرافِ «برچسب: متن» (شرایط، بانک، یادداشت)؛ متنِ خالی نادیده گرفته می‌شود."""
        if not text:
            return
        a, b = self.lab(key)
        lines = self.page.wrap(str(text), 8.5, self.W - 6)
        self.need(14 + 11 * len(lines))
        x, al = self.x_edge()
        self.page.text2(x, self.y + 10, a, b, 8.5, bold=True, align=al, color=DARK)
        self.y += 14
        for t in lines:
            self.page.text(x, self.y + 8, t, 8.5, align=al)
            self.y += 11
        self.y += 6

    def footer(self) -> None:
        """امضا و پانویس و شمارهٔ صفحه روی همهٔ صفحه‌ها."""
        self.need(60)
        a, b = self.lab("sign")
        x = self.M if not self.rtl else self.page.w - self.M - 170
        self.page.rect(x, self.y + 4, 170, 46, stroke="0.6 0.62 0.68")
        self.page.text2(x + 85, self.y + 60, a, b, 7.5, align="c", color="0.4 0.4 0.45")
        n = len(self.pdf.pages)
        pa = L["page"]
        foot = (self.s["footer_fa"] if self.rtl else self.s["footer_en"]) or ""
        for i, pg in enumerate(self.pdf.pages, 1):
            pg.line(self.M, pg.h - self.M - 6, pg.w - self.M, pg.h - self.M - 6, 0.4, "0.7 0.72 0.76")
            label = f"{pa[1] if self.rtl else pa[0]} {fa_digits(i) if self.rtl else i} {L['of'][1] if self.rtl else L['of'][0]} {fa_digits(n) if self.rtl else n}"
            pg.text(pg.w / 2, pg.h - self.M + 6, label, 7.5, align="c", color="0.4 0.4 0.45")
            if foot:
                pg.text(pg.w / 2, pg.h - self.M - 12, foot[:120], 7.5, align="c", color="0.4 0.4 0.45")


def _payment_text(snap: dict, lang: str) -> str:
    """متنِ «شرایطِ پرداخت» به زبانِ سند: en ⇐ فقط انگلیسی؛ fa ⇐ فقط فارسی؛ bi ⇐ انگلیسی «—» فارسی.

    متنِ آزادِ کاربر (`payment_terms_en`) انگلیسی است و در en/bi جای برچسبِ استاندارد را می‌گیرد. عکس‌های لحظه‌ایِ قدیمی که `payment_key` ندارند
    همان `payment_method` (فارسی) را نشان می‌دهند.
    """
    en_fa = PAYMENT_NAMES.get(snap.get("payment_key") or "", None)
    fa = en_fa[1] if en_fa else (snap.get("payment_method") or "")
    en = (snap.get("payment_terms") or "").strip() or (en_fa[0] if en_fa else "")
    if lang == "fa":
        return fa
    if lang == "en":
        return en or (fa if en_fa is None else "")  # عکسِ لحظه‌ایِ قدیمی (بدونِ payment_key) ⇐ همان برچسبِ ذخیره‌شده
    return " — ".join(t for t in (en, fa) if t)


def render_pdf(snap: dict) -> tuple[bytes, list[str]]:
    """از روی عکسِ لحظه‌ای PDF می‌سازد. خروجی: (بایت‌های PDF، فهرستِ رشته‌های منطقیِ نوشته‌شده برای آزمون)."""
    d = _Doc(snap)
    kind = snap["kind"]
    d.header()
    d.meta()
    d.parties()
    if snap.get("rfq"):
        d.kv_text("notes", L["rfq_note"][1] if d.rtl else L["rfq_note"][0] + ("" if d.lang == "en" else "  " + L["rfq_note"][1]))
    lines = snap["lines"]
    whole = lambda v: d.num(v, 0) if v else ""  # noqa: E731 - شمارِ صحیح با رقمِ زبانِ سند
    some = lambda v, places: d.num(v, places) if Decimal(str(v or 0)) else ""  # noqa: E731 - وزن و حجمِ واردنشده خالی می‌ماند؛ «۰٫۰۰ کیلوگرم» دروغ است
    keep = lambda cols, rows, drop: ([c for c in cols if c[0] not in drop], [[v for v, c in zip(r, cols) if c[0] not in drop] for r in rows])  # noqa: E731
    unit = lambda v: v if d.rtl else UNITS_EN.get(str(v or "").replace("\u200c", "").strip(), v)  # noqa: E731
    lines = [{**l, "unit": unit(l["unit"])} for l in lines]
    blank = {k for k, f in (("hs", "hs"), ("ptype", "ptype"), ("unit", "unit")) if not any(str(l.get(f) or "").strip() for l in lines)}      # ستونی که هیچ سطری ندارد چاپ نمی‌شود

    def desc(l):
        """شرحِ کالا: فارسی در سندِ فارسی؛ انگلیسی (و فارسی در سندِ دوزبانه)."""
        if d.rtl:
            return l["desc_fa"] or l["desc_en"]
        if d.lang == "en":
            return l["desc_en"] or l["desc_fa"]
        return "\n".join(t for t in (l["desc_en"], l["desc_fa"]) if t)

    if kind == "packing_list":
        cols = [("no", 4, "c"), ("desc", 24, "t"), ("qty", 8, "n"), ("unit", 6, "c"), ("packages", 8, "n"), ("ptype", 10, "c"), ("net", 10, "n"), ("gross", 10, "n"), ("volume", 9, "n")]
        rows = [[whole(l["no"]), desc(l), d.num(l["qty"], 3, 0), l["unit"], whole(l["packages"]), l["ptype"], some(l["net"], 2), some(l["gross"], 2), some(l["volume"], 3)] for l in lines]
        tot = ["", "Total / جمع" if d.lang == "bi" else ("جمع" if d.rtl else "Total"), "", "", whole(sum(int(l["packages"] or 0) for l in lines)), "",
               some(sum(Decimal(str(l["net"] or 0)) for l in lines), 2), some(sum(Decimal(str(l["gross"] or 0)) for l in lines), 2),
               some(sum(Decimal(str(l["volume"] or 0)) for l in lines), 3)]
        cols, (*rows, tot) = keep(cols, [*rows, tot], blank)
        d.table(cols, rows, tot)
        d.kv_text("marks", snap.get("marks"))
    else:
        if snap.get("rfq"):
            cols = [("no", 4, "c"), ("desc", 40, "t"), ("hs", 12, "c"), ("qty", 10, "n"), ("unit", 8, "c")]
            rows = [[whole(l["no"]), desc(l), l["hs"], d.num(l["qty"], 3, 0), l["unit"]] for l in lines]
            d.table(*keep(cols, rows, blank))
        else:
            cols = [("no", 4, "c"), ("desc", 30, "t"), ("hs", 10, "c"), ("qty", 9, "n"), ("unit", 6, "c"), ("price", 12, "n"), ("amount", 14, "n")]
            rows = [[whole(l["no"]), desc(l), l["hs"], d.num(l["qty"], 3, 0), l["unit"], d.num(l["unit_price"], 4, d.dec), d.num(l["amount"], d.dec)] for l in lines]
            d.table(*keep(cols, rows, blank))
            d.totals()
    mode = MODE_NAMES.get(snap.get("mode") or "", ("", ""))
    shipping = [("loading", snap.get("port_loading")), ("discharge", snap.get("port_discharge")), ("origin", snap.get("origin_country")),
                ("mode", (mode[1] if d.rtl else mode[0]) if snap.get("mode") else "")]
    if kind in ("proforma", "commercial_invoice", "quote"):
        d.kv_text("payment", _payment_text(snap, d.lang))
        d.kv_text("delivery", snap.get("delivery_terms"))
    if any(v for _, v in shipping):
        d._kv_box([(k, v) for k, v in shipping if v])
    if kind in ("proforma", "commercial_invoice"):
        d.kv_text("bank", snap.get("bank_details"))
    d.kv_text("notes", snap.get("notes"))
    d.footer()
    return d.pdf.save(), d.pdf.text_log
