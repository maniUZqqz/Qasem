"""محصولاتِ فروشگاه ⇒ «عکسِ لحظه‌ای» (snapshot) برای کاتالوگ و ارائه.

نام، توضیح، قیمت و عکس‌ها همان‌طور که در فروشگاه ثبت شده‌اند برداشته می‌شوند (قیمت هرگز ساخته یا گرد نمی‌شود). سند یک نسخهٔ ثابت نگه می‌دارد تا
خروجی‌ها پایدار باشند؛ «به‌روزرسانیِ محصولات» دوباره از فروشگاه می‌خواند.
"""
from __future__ import annotations

import re

from . import typeset

MAX_PRODUCTS = 300
SHORT_LEN = 140
#: سقفِ نویسهٔ «توضیحِ کامل» در عکسِ لحظه‌ای؛ سندهای قدیمی توضیح را همین‌جا (وسطِ ردیف) بریده‌اند
DESC_CAP = 1500


def _short(p) -> str:
    """توضیحِ کوتاهِ محصول را می‌دهد؛ اگر خالی بود از بخشی از توضیحِ کامل می‌سازد.

    ورودی: p؛ خروجی: str.
    """
    s = (p.short_description or "").strip()
    if s:
        return typeset.clean_text(s, 300)
    d = re.sub(r"\s+", " ", (p.description or "").strip())
    if len(d) <= SHORT_LEN:
        return d
    cut = d[:SHORT_LEN].rsplit(" ", 1)[0]
    return cut.rstrip(" ،,؛;:.") + "…"


def _placeholder_image(pi) -> bool:
    """آیا فایلِ ``ProductImage`` فقط یک زمینهٔ سادهٔ بی‌جزئیات است (نه عکسِ واقعیِ محصول)؟ فایلِ نبود ⇒ False."""
    try:
        from . import images

        return images.looks_like_placeholder(pi.image.path)
    except Exception:  # noqa: BLE001 — بی‌فایل/ذخیره‌گاهِ غیرمحلی ⇒ عکسِ واقعی فرض می‌شود
        return False


def brand_visuals(store) -> dict[str, list[str]]:
    """تصویرهای «صحنهٔ شخصیتِ برند» فروشگاه برای جای محصولِ بی‌عکس: {"portrait"|"square"|"wide"|"tall": ["photo:<شناسه>", …]}.

    چرا (۱۲/۰۶): محصولِ بی‌عکس (اپ/سرویس مثلِ چغر) در کاتالوگ و ارائه یک کادرِ گرادیانِ تهی می‌شد. شخصیتِ برندِ فروشگاه (``brandchar``) صحنه‌هایی با پس‌زمینه دارد
    که در کتابخانهٔ عکس (``PhotoAsset``) ذخیره شده («شخصیتِ برند «مربیِ چغر» — اشاره به جلو · افقی ۱۶:۹»)؛ همان‌ها تصویرِ برندِ جای‌خالی‌اند. فقط عکسِ
    بی‌شفافیت (استیکرِ شفاف و برگهٔ مدل نه) و شخصیتِ اصلی؛ «آزمون…» و هر شخصیتِ دیگر نه. دسته‌بندی بر پایهٔ نسبتِ ابعاد: wide ≥ ۱٫۵، square ≈ ۱، portrait ≈ ۰٫۸ (۴:۵)،
    tall ≈ ۰٫۵۶ (۹:۱۶). فروشگاهِ بی‌شخصیت یا بی‌عکس ⇒ {}. فقط می‌خواند."""
    try:
        from apps.brandchar import services as BS
        from apps.photoedit.models import PhotoAsset

        ch = BS.primary(store)
        name = str(getattr(ch, "name", "") or "")
        qs = PhotoAsset.objects.filter(store=store, title__startswith="شخصیتِ برند", has_alpha=False).exclude(title__contains="استیکرِ شفاف").exclude(title__contains="برگهٔ مدل")
        out: dict[str, list[str]] = {}
        for a in qs.order_by("id"):
            if "آزمون" in a.title or (name and f"«{name}»" not in a.title) or not a.width or not a.height:
                continue
            r = a.width / a.height
            key = "wide" if r >= 1.5 else "square" if 0.9 <= r <= 1.12 else "portrait" if 0.7 <= r < 0.9 else "tall" if r < 0.7 else ""
            if key:
                out.setdefault(key, []).append(f"photo:{a.pk}")
        return out
    except Exception:  # noqa: BLE001 — بی‌شخصیت/اپِ نصب‌نشده ⇒ همان رفتارِ پیش از این (جعبهٔ بی‌عکس)
        return {}


def site_totals(store) -> dict:
    """جمعِ شمارِ واقعیِ سایتِ فروشگاه (از «ورودِ سبک از سایت»): {families، variants، groups}؛ فروشگاهِ بی‌ورود ⇒ {}.

    ارائه/کاتالوگ به‌جای شمارِ «محصولِ ثبت‌شده در NM» (مثلاً ۴۸ خانواده، ۱٬۶۱۰ ردیف) آمارِ اعلام‌شدهٔ خودِ سایت (۱۸۷ خانواده، ۲٬۰۹۳ کد) را بنویسد."""
    try:
        from apps.site_import import services as si

        got = si.declared_totals(store)                  # همان عددی که توضیحِ فروشگاه و صفحهٔ فرود می‌گویند (فقط گروه‌های اصلیِ اعلام‌شده)
        if got:
            return got
        rows = si.category_totals(store)
    except Exception:  # noqa: BLE001 — اپِ ورود از سایت نصب نیست
        return {}
    fam = sum(int(r.get("families") or 0) for r in rows.values())
    var = sum(int(r.get("variants") or 0) for r in rows.values())
    return {"families": fam, "variants": var, "groups": len(rows)} if fam else {}


def snapshot(store, ids: list[int] | None = None, *, only_available: bool = True, limit: int = MAX_PRODUCTS) -> list[dict]:
    """⇒ فهرستِ محصولات (ترتیب: دسته، شناسه). هر مورد: id، name، sku، short، desc، price، compare_at، currency، category، images[ref]، attrs، tags، price_note و (اگر مدلِ سه‌بعدیِ عمومی دارد) model3d_url.

    محصولِ «استعلام قیمت» (قیمتِ صفر + یادداشتِ «استعلام»؛ ``apps.products.pricing``) ``price=None`` می‌گیرد و ``price_note="استعلام قیمت"``: قیمتِ منتشرنشده
    «رایگان» چاپ نمی‌شود، فهرستِ قیمت برایش صفحه نمی‌سازد و دکمه/قرصِ قیمت به‌جایش «استعلام قیمت» می‌نویسد. قیمتِ صفرِ بدونِ این نشانه همان‌طور می‌ماند (آن واقعاً رایگان است)."""
    from apps.products.models import Product
    from apps.products.pricing import INQUIRY_LABEL, product_is_inquiry

    qs = Product.objects.filter(store=store).select_related("category").prefetch_related("images", "attributes")
    if ids:
        qs = qs.filter(pk__in=ids)
    if only_available:
        qs = qs.filter(is_available=True)
    out = []
    visuals = brand_visuals(store)                   # تصویرِ برندِ جای محصولِ بی‌عکس (فقط وقتی محصولی عکس ندارد خوانده می‌شود)
    pool = [r for k in ("wide", "square", "portrait", "tall") for r in visuals.get(k, [])]
    n_missing = 0
    for p in qs.order_by("category__name", "id")[:limit]:
        imgs = sorted(p.images.all(), key=lambda i: (not i.is_main, i.order, i.pk))
        inquiry = product_is_inquiry(p)
        full = typeset.clean_text(p.description, 20000)            # توضیحِ کامل (جدولِ سایز/کد تا ردیفِ آخر)؛ جدول جدا و ساخت‌یافته نگه داشته می‌شود
        tbl = parse_size_table(full)
        row = {
            "id": p.pk, "name": p.name, "sku": p.sku or "", "short": _short(p), "desc": typeset.clean_text(_without_table(full), DESC_CAP),
            "price": None if inquiry else (float(p.price) if p.price is not None else None),
            "compare_at": float(p.compare_at_price) if p.compare_at_price is not None else None,
            "currency": p.currency or "IRT", "category": p.category.name if p.category_id else "", "category_id": p.category_id or 0,
            "images": [f"product:{i.pk}" for i in imgs[:6] if i.image],
            "attrs": [[a.key, a.value] for a in p.attributes.all()[:12]], "tags": [str(t) for t in (p.tags or [])[:8]], "brand": p.brand or "",
        }
        if tbl:
            row["table"] = tbl                       # {rows، total}: ردیفِ کامل و بی‌برش (جدولِ سایز و کد)؛ ``size_table`` اول از همین می‌خواند
        if inquiry:
            row["price_note"] = INQUIRY_LABEL
        if pool and row["images"] and all(_placeholder_image(i) for i in imgs[:6] if i.image):      # فقط «زمینهٔ ساده» (backdrop) دارد ⇒ مثلِ بی‌عکس
            row["images"] = []
        if not row["images"] and pool:               # بی‌عکس ⇒ صحنهٔ شخصیتِ برند (چرخشی تا هر محصول یک حالتِ متفاوت بگیرد)؛ ``image_fallback`` می‌گوید عکسِ خودِ محصول نیست
            row["images"] = [pool[n_missing % len(pool)]]
            row["image_fallback"] = True
            n_missing += 1
        out.append(row)
    try:                                             # مدلِ سه‌بعدیِ عمومی (اپِ product3d) ⇒ QR ِ «سه‌بعدی و AR» در صفحهٔ هیروی کاتالوگ
        from apps.product3d.services import public_view_urls

        m3d = public_view_urls(store, [r["id"] for r in out])
    except Exception:  # noqa: BLE001 — اپِ مدلِ سه‌بعدی نصب نیست یا جدولش هنوز نیست
        m3d = {}
    for r in out:
        if r["id"] in m3d:
            r["model3d_url"] = m3d[r["id"]]
    if ids:                                          # به ترتیبِ خواستهٔ کاربر
        order = {pk: i for i, pk in enumerate(ids)}
        out.sort(key=lambda r: order.get(r["id"], 10**9))
    return out


_TABLE_HEAD = re.compile(r"جدولِ سایز و کد\s*\(([^)]*)\)\s*:")
_SIZE_CELL = re.compile(r"^[0-9۰-۹][0-9۰-۹./ ]*\s*(?:mm|cm|m|in|inch|اینچ|میلی‌?متر|سانتی‌?متر)$", re.I)
_TOTAL = re.compile(r"از\s*([۰-۹0-9]+)\s*ردیف")
_COUNT = re.compile(r"([۰-۹0-9]+)\s*ردیف")
_TAIL = re.compile(r"^…?\s*و\s*[۰-۹0-9]+\s*ردیفِ\s*دیگر")


def _without_table(text: str) -> str:
    """توضیحِ محصول بدونِ بخشِ «جدولِ سایز و کد» (فقط جملهٔ معرفی می‌ماند). ورودی: text؛ خروجی: str. بی‌جدول ⇒ همان متن."""
    m = _TABLE_HEAD.search(text or "")
    return (text[:m.start()] if m else (text or "")).strip()


def _row_cells(body: str) -> dict:
    """یک سطرِ «• 73 mm · نر · رزوه‌ای ماده — 0971240-83532-0073» ⇒ {size، spec، code}. «سایز» = اولین بخشِ عدد+واحد (63 mm، 2 1/2 in)، «مشخصات» = بقیه، «کد» = پس از «—»."""
    spec, sep, code = body.rpartition(" — ")
    if not sep:
        spec, code = body, ""
    cells = [c.strip() for c in spec.split(" · ") if c.strip()]
    i = next((k for k, c in enumerate(cells) if _SIZE_CELL.match(c)), None)
    size = cells[i] if i is not None else ""
    return {"size": size, "spec": " · ".join(c for k, c in enumerate(cells) if k != i), "code": code.strip()}


def _row_complete(row: dict, rows: list[dict]) -> bool:
    """آیا سطر کامل است (کد و مشخصاتِ نیمه‌کاره ندارد)؟ ورودی: row، rows (کلِ سطرهای جدول)؛ خروجی: bool.

    جدولِ دارای کد ⇒ کدِ سطر نباید تهی باشد، باید دست‌کم به‌اندازهٔ کدِ معمولِ جدول «-» داشته باشد (نه «0981157-8») و بیشتر از نیمهٔ طولِ معمول باشد
    (نه «09»، «0971»)؛ مشخصاتی که با «—»/«·»/«×» تمام شود ⇒ ناقص. جدولی که بیشترِ سطرهایش کد ندارند ⇒ نبودِ کد عیب نیست."""
    if not (row["size"] or row["spec"] or row["code"]):
        return False
    if row["spec"].rstrip().endswith(("—", "·", "×", "-")):
        return False
    coded = [r["code"] for r in rows if r["code"]]
    if not coded:
        return True
    if len(coded) * 2 < len(rows):                       # بیشترِ سطرها کد ندارند ⇒ نبودِ کد عیب نیست
        return True
    code = row["code"]
    if not code:
        return False
    dashes = sorted(c.count("-") for c in coded)[len(coded) // 2]
    lens = sorted(len(c) for c in coded)
    return code.count("-") >= dashes and len(code) * 2 > lens[len(lens) // 2]


def parse_size_table(text: str, *, cut: bool = False) -> dict | None:
    """متنِ توضیحِ محصول ⇒ جدولِ ساخت‌یافتهٔ سایز/کد: {rows: [{size، spec، code}]، total} یا None (بی‌جدول).

    متن را ورودِ از سایت با سطرهای «• …» نوشته؛ ``cut=True`` یعنی متن را کسی بریده (سقفِ نویسه) پس سطرِ آخر ممکن است وسطش بریده باشد.
    سطرِ ناقص هرگز نمی‌ماند: (۱) اگر شمارِ سطرهای خوانده‌شده از شمارِ اعلام‌شدهٔ سرتیتر («۳۰ ردیفِ اول از ۷۱» یا «۲۴ ردیف») کمتر باشد، یا متن بریده باشد
    و پایانِ جدول («… و N ردیفِ دیگر») نیامده باشد ⇒ سطرِ آخر کنار می‌رود؛ (۲) سپس تا وقتی سطرِ آخر ناقص است (کدِ تهی/کوتاه/نیم‌ساختار، مشخصاتِ نیمه‌کاره) ⇒ کنار می‌رود.
    ``total`` = کلِ ردیف‌های سایتِ اعلام‌شده در سرتیتر (نه شمارِ سطرهای خوانده‌شده). فقط دادهٔ ثبت‌شده؛ هیچ سطر یا کدی ساخته نمی‌شود."""
    from apps.common.fatext import en_digits

    text = str(text or "")
    m = _TABLE_HEAD.search(text)
    if not m:
        return None
    head = m.group(1)
    tm, cm = _TOTAL.search(head), _COUNT.search(head)
    total_decl = int(en_digits(tm.group(1))) if tm else (int(en_digits(cm.group(1))) if cm else 0)
    shown_decl = int(en_digits(cm.group(1))) if cm else 0           # «۳۰ ردیفِ اول از ۷۱» ⇒ ۳۰؛ «۲۴ ردیف» ⇒ ۲۴
    rows: list[dict] = []
    tail = False
    for line in text[m.end():].splitlines():
        line = line.strip()
        if _TAIL.match(line):
            tail = True
            break
        if not line.startswith("•"):
            continue
        body = line.lstrip("• ").strip()
        if body:
            rows.append(_row_cells(body))
    if rows and ((shown_decl and len(rows) < shown_decl) or (cut and not tail)):
        rows.pop()
    while rows and not _row_complete(rows[-1], rows):
        rows.pop()
    if not rows:
        return None
    return {"rows": rows, "total": max(total_decl, len(rows))}


def size_table(p: dict) -> dict | None:
    """«جدولِ سایز و کد»ِ یک محصول: ⇒ {rows: [{size، spec، code}]، total، shown، note} یا None.

    اول از ``p["table"]`` (جدولِ ساخت‌یافته‌ای که ``snapshot`` از توضیحِ کامل ساخته)؛ سندهای قدیمی که فقط ``desc`` دارند از متنِ همان خوانده می‌شوند و چون
    ``desc`` را سقفِ ``DESC_CAP`` وسطِ سطر بریده، سطرِ آخرِ ناقص دور ریخته می‌شود (``parse_size_table(cut=…)``). شمارِ «N ردیفِ اول از M» همیشه با سطرهای
    واقعاً چاپ‌شده یکی است. محصولِ بی‌جدول ⇒ None."""
    t = p.get("table")
    if isinstance(t, dict) and isinstance(t.get("rows"), list) and t["rows"]:
        rows = [r for r in t["rows"] if isinstance(r, dict)]
        while rows and not _row_complete(rows[-1], rows):
            rows.pop()
        total = max(int(t.get("total") or 0), len(rows))
    else:
        desc = str(p.get("desc") or p.get("short") or "")
        got = parse_size_table(desc, cut=len(desc) >= DESC_CAP - 1)
        if not got:
            return None
        rows, total = got["rows"], got["total"]
    if not rows:
        return None
    return {"rows": rows, "total": total, "shown": len(rows),
            "note": f"{len(rows)} ردیفِ اول از {total} ردیفِ سایت؛ جدولِ کامل و قیمت با استعلام." if total > len(rows) else ""}


def sample_codes(value, limit: int = 48) -> str:
    """«نمونه کد کالا»ی ثبت‌شده («کد۱، کد۲، کد۳») ⇒ فقط کدهای کاملی که در ``limit`` نویسه جا می‌شوند؛ هرگز وسطِ یک کد نمی‌برد. دست‌کم یک کد (هرچند بلند).

    ورودی: value (رشته)، limit؛ خروجی: str («کد۱، کد۲»). مقدارِ تهی ⇒ ''."""
    parts = [x.strip() for x in re.split(r"[،,]", str(value or "")) if x.strip()]
    out: list[str] = []
    used = 0
    for x in parts:
        if out and used + len(x) + 2 > limit:
            break
        out.append(x)
        used += len(x) + 2
    return "، ".join(out)


#: یادداشتِ داخلیِ درونِ پرانتز («محاسبه‌شده از…؛ جداگانه منتشر نشده») که برای فروشنده است، نه مشتری
_INTERNAL_NOTE = re.compile(r"\s*[(（][^()（）]*(?:محاسبه[\u200c ]?شده|منتشر[\u200c ]?نشده|برآورد|تخمین|تأیید[\u200c ]?نشده|تایید[\u200c ]?نشده|نامشخص|استخراج)[^()（）]*[)）]")
#: ویژگی‌هایی که در کاتالوگ و ارائه برای خریدار چیزی نمی‌گویند (نامِ انگلیسی، گروه، استعلام؛ گروه و قیمت جای خودشان را دارند)
_SKIP_SPEC = ("نام (", "name (", "قیمت و موجودی", "نشانی در سایت", "گروه کالا", "گروهِ کالا")
_NUM_CELL = re.compile(r"^(\d+(?:[./]\d+)?)(?:\s+(\d+)/(\d+))?$")
_MIXED = re.compile(r"^(\d+)/(\d+)/(\d+)$")
#: جملهٔ ماشینیِ «ورود از سایت» («X» از گروهِ «Y» در سایتِ Z با N سایز و کدِ جداگانه برای هر سایز)
_IMPORT_LINE = re.compile(r"^«([^»]+)» از گروهِ? «[^»]+» در سایتِ? [^.]{1,40}? با (.+? سایز) و کدِ? جداگانه برای هر سایز\.?$")
_DUMP = re.compile(r"^[^:.؛]{1,28}:\s*\S")


def _cell_number(text: str) -> float | None:
    """«73»، «0.196»، «2 1/2»، «3/4» ⇒ عدد (برای مرتب‌کردنِ سایزها)؛ چیزِ دیگر ⇒ None."""
    from apps.common.fatext import en_digits

    m = _NUM_CELL.match(_MIXED.sub(r"\1 \2/\3", en_digits(text).replace("٫", ".").strip()))
    if not m:
        return None
    a, _, b = m.group(1).partition("/")
    v = float(a) / float(b) if b and float(b) else float(a)
    return v + (int(m.group(2)) / int(m.group(3)) if m.group(3) and int(m.group(3)) else 0)


def buyer_specs(p: dict, limit: int = 6, *, codes: bool = True) -> list[tuple[str, str]]:
    """مشخصاتِ ثبت‌شدهٔ محصول آن‌طور که مشتری باید ببیند: [(نام، مقدار)].

    چرا (۱۴۰۵/۱۰/۰۵): ویژگی‌های خام روی کاتالوگ و اسلاید چاپ می‌شد و یادداشتِ داخلی («محاسبه‌شده از قیمتِ بستهٔ توکن؛ جداگانه منتشر نشده»)، نامِ انگلیسی،
    قیمتِ تکراری و فهرستِ نامرتب و نیمه‌کارهٔ وزن‌ها جلوی مشتری می‌آمد. چیزی ساخته نمی‌شود؛ فقط همان داده پاک، مرتب و کوتاه می‌شود."""
    from apps.common.fatext import en_digits

    price = p.get("price")
    out: list[tuple[str, str]] = []
    code_row = None
    for k, v in p.get("attrs") or []:
        key, val = str(k).strip(), _INTERNAL_NOTE.sub("", str(v or "")).strip(" ؛،")
        if not val or val == "نامشخص" or key.startswith(_SKIP_SPEC) or val == str(p.get("category") or ""):
            continue
        num = re.sub(r"\D", "", en_digits(val))
        if price and num and num == str(int(price)):                 # همان قیمت است که درشت روی کارت آمده
            continue
        if key.startswith("نمونه کد"):
            code_row = val
            continue
        if key == "تعداد سایز":
            if num and int(num) > 1:
                out.insert(0, ("تعدادِ سایز و کد", val))
            continue
        cells = [re.sub(r"[\s\-–—×]+$", "", c).strip() for c in val.split("،")]      # «1- -» دادهٔ سایت است (خانهٔ دومِ تهی) ⇒ «1»
        cells = list(dict.fromkeys(c for c in cells if c))
        val = "، ".join(cells)
        nums = [_cell_number(c) for c in cells if "…" not in c]
        if len(cells) > 2 and nums and all(n is not None for n in nums):
            if val.rstrip().endswith("…"):                           # فهرستِ عددیِ بریده (وزن‌ها) نه کامل است نه بازهٔ درست
                continue
            cells = [c for _, c in sorted({n: _MIXED.sub(r"\1 \2/\3", c) for n, c in zip(nums, cells)}.items(), key=lambda t: t[0])]      # «1/1/2» همان «1 1/2» است و همان‌طور چاپ می‌شود
            val = "، ".join(cells) if len(cells) <= 12 else f"{cells[0]} تا {cells[-1]}"
        elif len(val) > 72 and len(cells) > 3:                       # فهرستِ بلندِ نوع‌ها: چند موردِ کامل + شمارِ بقیه (وگرنه روی کارت وسطِ واژه بریده می‌شد)
            whole = [c for c in cells if not c.endswith("…")]
            keep = [c for i, c in enumerate(whole) if not i or len("، ".join(whole[:i + 1])) <= 56]
            rest = "" if len(keep) == len(cells) else " و موارد دیگر" if len(whole) < len(cells) else f" و {len(cells) - len(keep)} مورد دیگر"
            val = "، ".join(keep) + rest
        out.append((key, val))
    if codes and code_row:
        one = sample_codes(code_row, 1)
        out.append(("کدِ کالا" if not any(k == "تعدادِ سایز و کد" for k, _ in out) else "نمونهٔ کد", one))
        if len(out) > limit:                                         # کد برای سفارش لازم است؛ جایش را به ویژگیِ آخر نمی‌دهد
            out = out[:limit - 1] + out[-1:]
    return out[:limit]


def pitch(p: dict, limit: int = 420) -> str:
    """معرفیِ خواندنیِ محصول برای مشتری: جمله‌های کاملِ توضیحِ ثبت‌شده، بدونِ جمله‌های «نام: مقدار، مقدار…» (آن‌ها در ``buyer_specs`` می‌آیند).

    جمله وسطش بریده نمی‌شود؛ توضیح نبود یا همه‌اش فهرست بود ⇒ توضیحِ کوتاه."""
    text = _without_table(str(p.get("desc") or ""))
    parts = [s.strip() for s in re.split(r"(?<=[.!؟?])\s+|\n+", text) if s.strip()]
    out = ""
    for s in parts:
        if _DUMP.match(s) or s.endswith("…"):
            continue
        s = _IMPORT_LINE.sub(r"\1 در \2؛ هر سایز با کدِ جداگانه برای سفارش.", _INTERNAL_NOTE.sub("", s))
        if out and len(out) + len(s) + 1 > limit:
            break
        out = f"{out} {s}".strip()
    return (out if out and len(out) <= limit * 1.5 else "") or str(p.get("short") or "")


def order_lead(items: list[dict]) -> str:
    """سرِ جملهٔ راهِ تماس: همهٔ کالاها قیمتِ منتشرشده دارند ⇒ «سفارش و پرسش»؛ بعضی ندارند ⇒ «قیمتِ بقیهٔ کالاها با استعلام»؛ هیچ‌کدام ⇒ «قیمت و موجودی با استعلام»."""
    unpriced = sum(1 for p in items if p.get("price") is None)
    return "سفارش و پرسش" if items and not unpriced else "قیمتِ بقیهٔ کالاها با استعلام" if unpriced < len(items) else "قیمت و موجودی با استعلام"


def by_id(items: list[dict]) -> dict[int, dict]:
    """شناسهٔ «by»

    ورودی: items؛ خروجی: dict[int, dict].
    """
    return {int(p["id"]): p for p in items}


#: آستانهٔ عکسِ شایستهٔ لوک‌بوک: ضلعِ کوتاه ≥ ۶۰۰ پیکسل (وگرنه روی کاغذ دانه‌دانه می‌شود)؛ کالا دست‌کم نیمِ بلندی و ۴۰٪ِ پهنای کادر را بپوشاند (وگرنه «بالای خالیِ بزرگ»)
LOOKBOOK_MIN_SIDE = 600
LOOKBOOK_MIN_FILL = (0.4, 0.5)
#: کمترین «چگالیِ» محتوا (سهمِ پیکسلِ کالا از کلِ عکس): نمای انفجاریِ سه‌تکه‌ایِ پراکنده در لوک‌بوک خالی و ریز دیده می‌شود
LOOKBOOK_MIN_DENSITY = 0.22


def lookbook_images(items: list[dict], src, n: int = 4) -> list[str]:
    """عکس‌های صفحهٔ «لوک‌بوک»: از هر محصول بهترین عکسِ شایسته؛ ⇒ [ref…] (حداکثر n، هم‌محتواها یکی؛ ریزتر آخر).

    ورودی: items (محصول‌ها)، src (``images.ImageSource`` یا None)، n. شایسته = ضلعِ کوتاه ≥ ``LOOKBOOK_MIN_SIDE``، نسبتِ ابعادِ نه‌چندان کشیده (≤ ۲٫۲؛ لولهٔ ۶:۱ در کادرِ
    مربعی دانه‌دانه می‌شود)، کالا کادر را پر کرده و چگال است (``images.content_metrics``: ``fill_w/fill_h/density``). عکس‌ها به ترتیبِ کیفیت (ضلعِ کوتاه) می‌آیند تا بزرگ‌ترین قابِ صفحه بهترین عکس را بگیرد.
    اگر کمتر از ۳ عکسِ شایسته پیدا شود آستانه‌ها نرم می‌شود (۴۰۰ پیکسل، پُری ۰٫۳/۰٫۳۵)؛ باز هم کم بود ⇒ فهرستِ کوتاه (بی لوک‌بوک). بدونِ ``src`` ⇒ همان ``distinct_images``.
    """
    if src is None:
        return distinct_images(items, src)[:n]
    q_cache: dict[str, dict | None] = {}

    def q(ref: str):
        """کیفیتِ یک ref با کش (ورودی: ref؛ خروجی: dict|None)."""
        if ref not in q_cache:
            q_cache[ref] = src.quality(ref)
        return q_cache[ref]

    def pick(min_side: int, fw: float, fh: float) -> list[str]:
        """بهترین عکسِ هر محصول زیرِ آستانه‌ها؛ ورودی: آستانه‌ها؛ خروجی: [ref…] (به ترتیبِ محصول‌ها، هم‌محتواها یکی)."""
        seen, found = set(), []
        for p in items:
            best, best_key = "", None
            for ref in (p.get("images") or [])[:6]:
                m = q(ref)
                if (not m or min(m["w"], m["h"]) < min_side or m["fill_w"] < fw or m["fill_h"] < fh or max(m["w"], m["h"]) > 2.2 * min(m["w"], m["h"])
                        or m.get("density", 1.0) < LOOKBOOK_MIN_DENSITY):
                    continue
                key = (min(m["w"], m["h"]), m["fill_w"] * m["fill_h"])
                if best_key is None or key > best_key:
                    best, best_key = ref, key
            if best:
                fp = src.fingerprint(best)
                if fp and fp not in seen:
                    seen.add(fp)
                    found.append((best_key, best))
        found.sort(key=lambda t: t[0], reverse=True)
        return [ref for _k, ref in found[:n]]

    got = pick(LOOKBOOK_MIN_SIDE, *LOOKBOOK_MIN_FILL)
    if len(got) < 3:
        got = pick(400, 0.3, 0.35)
    return got


def distinct_images(items: list[dict], src) -> list[str]:
    """عکس‌های متمایزِ محصولات (هم‌محتواها یکی حساب می‌شوند) — برای لوک‌بوک."""
    seen, out = set(), []
    for p in items:
        for ref in p.get("images", [])[:1]:
            fp = src.fingerprint(ref) if src is not None else ref
            if fp and fp not in seen:
                seen.add(fp)
                out.append(ref)
    return out
