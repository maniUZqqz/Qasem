"""برنامهٔ «خط‌های محصول»: برای هر خطِ اصلیِ کالای فروشگاه یک پوستر، یک ریلزِ کوتاه، یک کپشنِ هشتگ‌دار و یک کاتالوگ در تقویمِ دو هفته.

عمومی است (هیچ‌چیزِ مخصوصِ یک فروشگاه ندارد): «خط» همان دسته‌بندیِ محصول‌هاست (``Category``)؛ دسته‌هایی که بیشترین محصول را دارند خطِ اصلی‌اند.
متن‌ها فقط از واقعیتِ ثبت‌شدهٔ همان دسته (نام، شمارِ خانواده/کد، ستون‌های جدولِ سایز) و پروفایل می‌آیند؛ قیمت، آمار و ادعای ساختگی نیست.
پوستر روی «عکسِ واقعیِ محصولِ شاخصِ آن خط» ساخته می‌شود (پس‌زمینهٔ FLUX در صفِ ماندگارِ سرورِ پردازش). هیچ‌چیز منتشر یا فرستاده نمی‌شود.
"""
from __future__ import annotations

import datetime as dt
import re
from typing import Any

from django.db.models import Count

from apps.common.fatext import en_digits, fa_digits, fa_text_digits, sort_numeric_list

from . import clock, drafts, kinds

KEY = "lines"
#: برچسبِ «چرا» روی کارِ بوردِ کمپینِ این برنامه؛ تولیدکننده‌های برنامهٔ دو هفته با همین کارِ این برنامه را «کارِ آزادِ قدیمی» نمی‌گیرند
BECAUSE = "برنامهٔ خط‌های محصول"
MAX_LINES = 6
MAX_CATALOG_PRODUCTS = 40
MAX_SOURCE_LINES = 30                  # برای «منبعِ مجازِ» نگهبانِ ادعا همهٔ دسته‌های بزرگ حساب می‌شوند، نه فقط خط‌های برنامه
#: ستون‌هایی که در کپشن نمی‌آیند (وزن/قیمت/کد؛ سایز و مدل می‌آید)
_SKIP_COLUMN = re.compile(r"(وزن|weight|قیمت|price|کد|sku|شناسه)", re.I)

#: نوع‌های کارِ این برنامه (به ``kinds.KINDS`` اضافه می‌شوند)
LINE_KINDS = ("line_poster", "line_post", "line_reel", "line_catalog")
LINE_TITLES = {
    "line_poster": "پوستر",
    "line_post": "کپشن و هشتگ",
    "line_reel": "ریلزِ کوتاه",
    "line_catalog": "کاتالوگ",
}
LINE_BRIEF = {
    "line_poster": "پوسترِ ۴:۵ با عکسِ واقعیِ کالای شاخصِ این خط؛ پس‌زمینهٔ FLUX با رنگ‌های برند (روی سرورِ پردازش، در صفِ ماندگار).",
    "line_post": "کپشنِ آمادهٔ این خط با هشتگ‌های خودِ برند؛ فقط پیش‌نویس است و چیزی خودکار منتشر نمی‌شود.",
    "line_reel": "ریلزِ ۹:۱۶ (موشن) با نامِ خط و شمارِ خانواده/کدِ کالا؛ رندرِ نهایی در صفِ ماندگارِ سرورِ پردازش.",
    "line_catalog": "کاتالوگِ کوتاهِ همین خط (فقط کالاهای این دسته) در استودیوی طراحی؛ PDF و تصویر.",
}


def _slug(text: str, n: int = 24) -> str:
    """کلیدِ کوتاهِ ASCII ِ پایدار برای یک نام (برای کلیدِ کار): حروف/رقمِ لاتین و در غیرِ این صورت یک اثرانگشتِ کوتاه."""
    import hashlib

    base = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return (base or hashlib.sha1(str(text).encode("utf-8")).hexdigest()[:8])[:n]


def _column_note(key: str, value: str, n: int = 5) -> str:
    """«سایز (mm): ۶۳، ۷۵، ۹۰» — حداکثر ``n`` مقدارِ ستون (از خودِ جدولِ سایزِ سایت)؛ مقدارِ عددی صعودی و بی‌تکرار، رقم‌ها یکدستِ فارسی (۷۵، ۶۳، ۹۰ ⇒ ۶۳، ۷۵، ۹۰)."""
    vals = sort_numeric_list([v.strip() for v in str(value).replace("…", "").split("،") if v.strip()])
    return fa_text_digits(f"{key}: " + "، ".join(vals[:n]))


def _compact_shape(product) -> bool:
    """عکسِ اصلیِ محصول شکلی جمع‌وجور دارد (نسبتِ طول به ارتفاعِ خودِ کالا بینِ ۰٫۵ و ۲٫۲)؟

    پوستر روی کالای بسیار باریک (لوله، شلنگِ بلند) خوب درنمی‌آید و آن را کوچک و کم‌جلوه نشان می‌دهد. برای عکسِ شفاف، کادرِ خودِ کالا (نه بومِ عکس) سنجیده می‌شود؛
    عکسِ ناخواندنی ⇒ False. فقط سرایندِ عکس و (برای شفاف) کانالِ آلفا خوانده می‌شود."""
    from PIL import Image

    img = product.images.order_by("-is_main", "order", "id").first()
    if img is None or not img.image:
        return False
    try:
        with Image.open(img.image.path) as im:
            im.load()
            box = im.getchannel("A").getbbox() if im.mode in ("RGBA", "LA") else None
            w, h = (box[2] - box[0], box[3] - box[1]) if box else im.size
    except Exception:  # noqa: BLE001 — فایلِ گم/خراب ⇒ شکلِ نامعلوم، شاخص نمی‌شود
        return False
    return h > 0 and 0.5 <= w / h <= 2.2


def _site_totals(store) -> dict[int, dict]:
    """شمارِ واقعیِ سایتِ هر دسته ({شناسهٔ دسته: {families، variants}}) وقتی فروشگاه با «ورودِ سبک از سایت» (apps.site_import) ساخته شده؛ وگرنه {}.

    ورودِ سبک فقط چند محصولِ شاخص را در NM می‌آورد (بدونِ ردیفِ سایز)؛ آمارِ پوستر و کپشن باید شمارِ واقعیِ کاتالوگ باشد، نه شمارِ آنچه آمده. اپِ site_import اختیاری است."""
    try:
        from apps.site_import import services as si
    except Exception:  # noqa: BLE001 — اپِ ورود از سایت نصب نیست
        return {}
    try:
        return si.category_totals(store)
    except Exception:  # noqa: BLE001 — جدول نبود (migrate نشده) ⇒ شمارِ خودِ دیتابیس
        return {}


def _size_count(product) -> int:
    """شمارِ سایز/کدِ محصول: بیشینهٔ ردیف‌های ProductVariant و ویژگیِ «تعداد سایز» (ورودِ سبک ردیف نمی‌سازد ولی شمارِ واقعیِ سایت را در این ویژگی دارد)."""
    n = product.variants.count()
    for a in product.attributes.all():
        if a.key == "تعداد سایز":
            m = re.search(r"\d+", en_digits(a.value or ""))
            if m:
                n = max(n, int(m.group()))
    return n


def top_lines(store, limit: int = MAX_LINES, only: list | None = None, *, light: bool = False) -> list[dict[str, Any]]:
    """خط‌های اصلیِ فروشگاه: دسته‌هایی که محصول دارند.

    پیش‌فرض: بیشترین «کدِ کالا» (ردیفِ جدولِ سایز) اول، هم‌تعداد ⇒ بیشترین خانواده، بعد نام. شمارِ خانواده/کد، اگر فروشگاه از «ورودِ سبک از سایت» ساخته شده، شمارِ واقعیِ سایت است
    (نه شمارِ محصولِ شاخصِ آمده در NM). ``only`` (فهرستِ نام یا شناسهٔ دسته) انتخابِ صریحِ مالک است:
    همان دسته‌ها به همان ترتیب می‌آیند (نامِ ناشناس نادیده)، حداکثر ``limit``.

    هر خط: {category_id, name, families, variants, product_id (محصولِ شاخص: عکس‌دار و بزرگ‌ترین جدولِ سایز)، product_name, product_ids[≤۴۰], sample_names[≤۴]،
    column_notes[≤۳]، image_id (شناسهٔ عکسِ اصلیِ محصولِ شاخص؛ بی‌عکس یا ``light`` ⇒ None)، key}. دسته‌ای که هیچ محصولی ندارد نمی‌آید.

    محصولِ شاخص: عکس‌دارِ پرسایز؛ ولی اگر کالایش خیلی باریک باشد (``_compact_shape``) اولین عکس‌دارِ جمع‌وجور جایش می‌نشیند (پوستر روی لولهٔ بلند بد درمی‌آید).
    ``light=True`` (برای «منبعِ مجازِ» نگهبانِ ادعا که فقط شمارها را می‌خواهد) عکس‌ها را نمی‌خواند."""
    from apps.products.models import Category, Product

    qs = Category.objects.filter(store=store, products__isnull=False).annotate(n=Count("products", distinct=True), nv=Count("products__variants", distinct=True))
    totals = _site_totals(store)
    for c in qs:                                                       # شمارِ واقعیِ سایت (اگر ثبت شده) جای شمارِ آنچه در NM آمده می‌نشیند
        t = totals.get(c.pk) or {}
        c.n, c.nv = max(c.n, int(t.get("families") or 0)), max(c.nv, int(t.get("variants") or 0))
    if only:
        by: dict[str, Any] = {}
        for c in qs:
            by[str(c.pk)] = c
            by.setdefault(c.name.strip(), c)
        cats, seen = [], set()
        for want in (str(x).strip() for x in only):
            c = by.get(want)
            if c is not None and c.pk not in seen:
                seen.add(c.pk)
                cats.append(c)
        cats = cats[:limit]
    else:
        cats = sorted(qs, key=lambda c: (-c.nv, -c.n, c.name))[:limit]
    out: list[dict[str, Any]] = []
    for c in cats:
        prods = list(Product.objects.filter(store=store, category=c).annotate(ni=Count("images", distinct=True)).prefetch_related("attributes", "variants"))
        for p in prods:
            p.nv = _size_count(p)
        prods.sort(key=lambda p: (not p.ni, -p.nv, -p.ni, p.pk))               # عکس‌دارها اول؛ بینِ آن‌ها بزرگ‌ترین جدولِ سایز = نمایندهٔ خط
        flagship = prods[0]
        if not light:
            flagship = next((p for p in [x for x in prods if x.ni][:12] if _compact_shape(p)), flagship)
        notes = []
        for a in flagship.attributes.all().order_by("pk"):
            if a.key in ("گروه کالا", "تعداد سایز", "نمونه کد کالا", "نشانی در سایت", "قیمت و موجودی") or a.key.startswith("نام (") or _SKIP_COLUMN.search(a.key):
                continue
            notes.append(_column_note(a.key, a.value))
            if len(notes) >= 3:
                break
        site_url = next((str(a.value) for a in flagship.attributes.all() if a.key == "نشانی در سایت" and str(a.value).startswith("http")), "")
        image_id = None
        if not light:                                                    # عکسِ اصلیِ محصولِ شاخص (برای صحنهٔ «محصول» در ریلز)؛ بی‌عکس ⇒ None
            main = flagship.images.order_by("-is_main", "order", "id").first()
            image_id = main.pk if main is not None and main.image else None
        out.append({"category_id": c.pk, "name": c.name, "key": _slug(c.name) if re.search(r"[A-Za-z0-9]", c.name) else f"c{c.pk}", "families": c.n, "variants": c.nv,
                    "product_id": flagship.pk, "product_name": flagship.name, "product_ids": [p.pk for p in sorted(prods, key=lambda p: p.pk)][:MAX_CATALOG_PRODUCTS],
                    "sample_names": [p.name for p in prods[:4]], "column_notes": notes, "image_id": image_id, "site_url": site_url})
    return out


def stats_text(line: dict) -> str:
    """«۱۵ خانواده، ۲۱۱ کدِ کالا» به ارقامِ فارسی (از شمارِ واقعیِ ثبت‌شده در NM). جداکننده «،» است نه «·»: در فونتِ فارسی نقطهٔ وسط شبیهِ «۰» می‌شود و «۶ کد» را «۶۰ کد» نشان می‌داد."""
    bits = [f"{fa_digits(str(line['families']))} خانواده"]
    if line.get("variants"):
        bits.append(f"{fa_digits(str(line['variants']))} کدِ کالا")
    return "، ".join(bits)


#: «۲۶ خانواده، ۳۱۸ کدِ کالا» (یا فقط «۲۶ خانواده») در هر متنی؛ رقم‌ها فارسی یا لاتین
_STATS_RE = re.compile(r"([۰-۹0-9]+)\s*خانواده(?:\s*[،,]\s*([۰-۹0-9]+)\s*کدِ\s*کالا)?")


def sync_numbers(text: str, line: dict) -> str:
    """شمارِ «n خانواده، m کدِ کالا»ی داخلِ متن را با دادهٔ خطِ همان کار (``meta.line``) یکی می‌کند؛ بقیهٔ متن دست‌نخورده. بی‌اثرِ تکرارپذیر.

    ریشهٔ ایرادِ «۳۱۸ به‌جای ۳۲۵» (۱۲/۰۵): پس از اصلاحِ آمارِ دسته، ``meta.line`` درست شد ولی پیش‌نویسِ ریلز و کاتالوگِ همان خط (که شمار را موقعِ ساخت در متن
    نوشته بودند) تازه نشد."""
    full, fam = stats_text(line), f"{fa_digits(str(line.get('families') or 0))} خانواده"
    return _STATS_RE.sub(lambda m: full if (m.group(2) and line.get("variants")) else fam, str(text or ""))


def number_problems(text: str, line: dict) -> list[str]:
    """شمارهای «خانواده/کدِ کالا»ی متن که با ``meta.line`` نمی‌خواند (برای آزمون و گزارش)؛ سالم ⇒ []."""
    from apps.common.fatext import en_digits

    out = []
    for m in _STATS_RE.finditer(str(text or "")):
        fam, var = int(en_digits(m.group(1))), (int(en_digits(m.group(2))) if m.group(2) else None)
        if fam != int(line.get("families") or 0) or (var is not None and line.get("variants") and var != int(line["variants"])):
            out.append(m.group(0))
    return out


def source_text(lines: list[dict]) -> str:
    """متنِ «منبعِ مجاز» برای نگهبانِ ادعا: شمارهایی که از دادهٔ خودِ فروشگاه آمده ادعای ساختگی حساب نشود."""
    return " ".join(f"{ln['name']} {stats_text(ln)} {' '.join(ln['sample_names'])} {' '.join(ln['column_notes'])}" for ln in lines)


def hashtags(f: dict, line: dict, limit: int = 8) -> list[str]:
    """هشتگ‌های پیشنهادی: نامِ فارسیِ برند، نامِ خط، بخش‌های حوزهٔ کار و مخاطب (بدونِ هشتگِ ساختگیِ پرطرفدار)."""
    return drafts.hashtags_from(f, line["name"], limit)


def caption_draft(f: dict, line: dict) -> str:
    """کپشنِ قاعده‌محورِ یک خط: قلاب (نامِ خط + نامِ فارسیِ برند)، یک جملهٔ واقعی از جدولِ سایز، راهِ استعلام (تلفن/واتساپ/سایت)، هشتگ."""
    name, brand = line["name"], f.get("brand") or f.get("name") or "فروشگاه"
    lines = [f"{name} از {brand}", f"{stats_text(line)}؛ برای هر کالا جدولِ سایز و کدِ جداگانه."]
    if line["sample_names"]:
        lines.append("از جمله: " + "، ".join(line["sample_names"][:3]) + ".")
    if line["column_notes"]:
        lines.append(f"نمونه از مشخصاتِ «{line['product_name']}» — " + "؛ ".join(line["column_notes"][:2]) + ".")
    lines.append(drafts.inquiry_how(f) + ".")
    contact = drafts.contact_line(f)
    if contact:
        lines.append(contact)
    tags = " ".join(hashtags(f, line))
    return fa_text_digits("کپشنِ پیشنهادی:\n" + "\n".join(lines) + (f"\nهشتگ‌های پیشنهادی: {tags}" if tags else "") + "\n\nفقط پیش‌نویس است؛ چیزی خودکار منتشر نمی‌شود.")


def poster_content(f: dict, line: dict) -> dict:
    """متنِ پوستر: عنوان = نامِ خط، زیرعنوان = شمارِ واقعی، نشان = نامِ برند."""
    # لوگو (اگر هست) خودش نامِ برند را دارد؛ نامِ برند دوباره در قرصِ بالا نمی‌آید (۱۲/۰۵: برند دو بار). فراخوانِ پایین: نشانیِ سایت (≤۳۰ نویسه)
    host = re.sub(r"^https?://", "", str(f.get("site") or "")).strip("/")
    cta = (f"استعلام: {host}" if host and len(host) <= 18 else host)[:30]
    return {"title": line["name"][:60], "subtitle": stats_text(line)[:70], "kicker": "" if f.get("has_logo") else (f.get("brand") or f.get("name") or "")[:24], "cta": cta}


def motion_spec(f: dict, line: dict) -> dict:
    """سندِ قالبیِ موشنِ ریلز برای یک خط: عنوان (نامِ خط)، **عکسِ واقعیِ محصولِ شاخص** (صحنهٔ «محصول»؛ فقط اگر خط ``image_id`` دارد)، فهرستِ چند کالای
    واقعیِ همان خط، دعوت به استعلام. بدونِ قیمت و ادعا؛ ویژگی‌های صحنهٔ محصول همان ستون‌های جدولِ سایزِ سایت است."""
    base = drafts.motion_spec(f, "intro")
    site = (f.get("site") or "").replace("https://", "").replace("http://", "").strip("/")
    items = [n[:70] for n in line["sample_names"]][:4] or [stats_text(line)]
    cta = f"استعلامِ قیمت و سفارش: {site}" if site else (f.get("cta") or "برای استعلام تماس بگیرید")
    scenes = [{"type": "title", "duration": 4.0, "kicker": (f.get("brand") or f.get("name") or "")[:40], "title": line["name"][:80], "subtitle": stats_text(line)[:90]}]
    if line.get("image_id"):
        scenes.append({"type": "product", "duration": 5.0, "name": line["product_name"][:100], "price": "", "badge": "", "image": f"pimg:{int(line['image_id'])}",
                       "features": [n[:120] for n in line.get("column_notes", [])][:3]})
    scenes += [
        {"type": "list", "duration": 7.0, "title": "در این گروه", "items": items, "numbered": True},
        {"type": "cta", "duration": 4.0, "title": cta[:60], "button": "استعلام", "note": ""},
    ]
    return {**base, "scenes": scenes}


def slot_items(f: dict, start: dt.date, lines: list[dict]) -> list[dict[str, Any]]:
    """کارهای برنامهٔ «خط‌های محصول»: برای هر خط (روزهای ۱، ۳، ۵، …) پوستر و کپشن همان روز، ریلز و کاتالوگ روزِ بعد؛ بازبینی در روز ۱۴.

    هر کار ``meta.line`` دارد (دادهٔ خط) تا تولیدکننده‌ها بدونِ پرس‌وجوی دوباره بسازند. کلید: ``d03.line_poster.<خط>``."""
    out: list[dict[str, Any]] = []
    order: dict[int, int] = {}

    def add(day: int, kind: str, line: dict | None, suffix: str, title: str, brief: str, extra: dict | None = None) -> None:
        """یک کار را به فهرست می‌افزاید (ترتیبِ هر روز همان ترتیبِ افزودن)."""
        order[day] = order.get(day, 0) + 1
        date = clock.day_date(start, day)
        out.append({"key": f"d{day:02d}.{kind}.{suffix}", "day": day, "order": order[day], "kind": kind, "section": kinds.default_section(kind), "title": title[:240],
                    "brief": brief, "needs_node": kinds.needs_node(kind),
                    "meta": {"pillar": "", "week": 1 if day <= 7 else 2, "for": "", "date": date.isoformat(), **({"line": line} if line else {}), **(extra or {})},
                    "scheduled_for": clock.when_for(kind, date)})

    for i, line in enumerate(lines):
        day = 1 + 2 * i
        label = line["name"]
        add(day, "line_poster", line, line["key"], f"{LINE_TITLES['line_poster']}: {label}", LINE_BRIEF["line_poster"])
        add(day, "line_post", line, line["key"], f"{LINE_TITLES['line_post']}: {label}", LINE_BRIEF["line_post"])
        add(day + 1, "line_reel", line, line["key"], f"{LINE_TITLES['line_reel']}: {label}", LINE_BRIEF["line_reel"])
        add(day + 1, "line_catalog", line, line["key"], f"{LINE_TITLES['line_catalog']}: {label}", LINE_BRIEF["line_catalog"])
    add(14, "review", None, "week2", "بازبینیِ دو هفته: کدام خط بهتر جواب داد؟",
        "نتیجهٔ پوسترها و ریلزهای هر خط را از «چه چیزی جواب داد» بخوانید و خطِ بعدی را انتخاب کنید.")
    return out


def default_goal(f: dict, lines: list[dict]) -> str:
    """هدفِ برنامه: برای هر خطِ اصلی محتوای آماده (پوستر، کپشن، ریلز، کاتالوگ) داشته باشیم؛ همه پیش‌نویس."""
    names = "، ".join(ln["name"] for ln in lines) or "خط‌های محصول"
    return (f"برای خط‌های اصلیِ {f.get('brand') or f.get('name') or 'فروشگاه'} ({names}) هرکدام یک پوستر، یک ریلز، یک کپشنِ هشتگ‌دار و یک کاتالوگ آماده کنیم. "
            "همه‌چیز پیش‌نویس است؛ انتشار و ارسال فقط با تأییدِ شما انجام می‌شود.")
