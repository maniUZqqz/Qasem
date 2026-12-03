"""حالتِ «سبک» ورودِ فروشگاه از سایت: فقط مهم‌ترین‌ها، نه همهٔ سایت.

مالک (۱۴۰۵/۰۹/۱۲): «فقط چیزهای مهم؛ همه‌چیز را نیاور، فروشگاه را بی‌خودی سنگین و پرحجم نکن.» پس ورودِ پیش‌فرض:

* **محصول:** از هر «خانوادهٔ محصول» (صفحهٔ محصولِ سایت) فقط نمایندهٔ مهم؛ در کلِ فروشگاه حداکثر ``max_products`` (پیش‌فرض ۴۸) محصول،
  به‌صورتِ چرخشی بینِ دسته‌ها (هر دسته چند محصولِ شاخص) تا هر خطِ کالا دیده شود.
* **سایز و کد:** ردیفِ ``ProductVariant`` ساخته نمی‌شود؛ جدولِ سایز/کد به‌صورتِ متنِ فشرده در توضیحِ محصول و ستون‌های جدول در «ویژگی‌ها» می‌ماند.
  شمارِ واقعیِ سایزهای سایت (مثلاً ۲۸۹) در «ویژگی»ها و در ``SiteImportItem.data`` ِ دسته‌ها نگه داشته می‌شود تا آمارِ پوستر و کپشن درست بماند.
* **عکس:** یک عکسِ اصلی برای هر محصول (حداکثر ۲)، بزرگ‌ترین بعد ۱۲۰۰ پیکسل، WebP با کیفیتِ ۸۰.
* **دادهٔ خامِ خزش:** بعد از ورود پاک می‌شود؛ فقط ``snapshot.json`` (حقایقِ استخراج‌شده) می‌ماند.

``ImportOptions.full()`` همان رفتارِ کاملِ قبلی است (همهٔ محصول‌ها، ردیفِ سایز، عکس‌های بزرگ‌تر). این ماژول به مدل‌ها و پایگاه‌داده وابسته نیست (تابع‌های خالص)
تا بی‌پایگاه‌داده آزموده شود.
"""
from __future__ import annotations

import io
import re
from dataclasses import asdict, dataclass, fields
from typing import Any

#: سقف‌های امنِ ورودیِ کاربر (API/فرمان)
MAX_PRODUCTS_CAP = 400
MAX_IMAGES_CAP = 8
MAX_VARIANT_ROWS = 400
#: قطعهٔ جانبیِ بدیهی (واشر، گسکت…) که نمایندهٔ خطِ کالا نیست؛ فقط نامِ فارسیِ خودِ محصول سنجیده می‌شود («اتصال سریع پکینگی» جانبی نیست)
MINOR_PART = re.compile(r"(واشر|گسکت|gasket|washer|grommet|o-?ring)", re.I)
#: حداکثرِ نویسهٔ جدولِ فشردهٔ سایز/کد در توضیحِ یک محصول
COMPACT_CHARS = 1800
IMAGE_FORMATS = ("webp", "jpeg", "auto")


@dataclass(frozen=True)
class ImportOptions:
    """گزینه‌های حجمِ ورود. پیش‌فرض‌ها «سبک»‌اند؛ ``full()`` ورودِ کامل.

    فیلدها: max_products (۰ = بی‌سقف)، max_images (عکس برای هر محصول)، image_max_px (۰ = بدونِ کوچک‌کردن)، image_format (webp | jpeg | auto = PNG/JPEG ِ قدیمی)،
    image_quality، variant_rows (چند ردیفِ ProductVariant برای هر محصول؛ ۰ = هیچ)، compact_rows (چند ردیف در متنِ فشردهٔ سایز/کد؛ ۰ = متن نساز)،
    keep_raw (دادهٔ خامِ خزش بعد از ورود بماند؟)."""

    max_products: int = 48
    max_images: int = 1
    image_max_px: int = 1200
    image_format: str = "webp"
    image_quality: int = 80
    variant_rows: int = 0
    compact_rows: int = 30
    keep_raw: bool = False

    @classmethod
    def full(cls) -> "ImportOptions":
        """ورودِ کامل (رفتارِ پیشین): همهٔ محصول‌ها، تا ۴۰۰ ردیفِ سایز برای هر محصول، تا ۸ عکسِ اصلی‌اندازه (PNG/JPEG)، خزشِ خام می‌ماند."""
        return cls(max_products=0, max_images=MAX_IMAGES_CAP, image_max_px=0, image_format="auto", image_quality=90, variant_rows=MAX_VARIANT_ROWS, compact_rows=0, keep_raw=True)

    @classmethod
    def from_dict(cls, data: dict | None) -> "ImportOptions":
        """از دیکشنریِ ناامن (API، رکوردِ SiteImport) بسازد: کلیدِ ناشناس نادیده، مقدارِ نامعتبر ⇒ پیش‌فرض، همه‌چیز به بازهٔ مجاز بسته می‌شود."""
        base = cls()
        data = data or {}
        if data.get("full") is True:
            base = cls.full()
        kw: dict[str, Any] = {}
        for f in fields(cls):
            if f.name not in data:
                continue
            raw = data[f.name]
            try:
                kw[f.name] = (bool(raw) if f.type in (bool, "bool") else str(raw).lower() if f.name == "image_format" else int(raw))
            except (TypeError, ValueError):
                continue
        o = cls(**{**asdict(base), **kw})
        return cls(max_products=min(max(o.max_products, 0), MAX_PRODUCTS_CAP), max_images=min(max(o.max_images, 1), MAX_IMAGES_CAP),
                   image_max_px=0 if o.image_max_px <= 0 else min(max(o.image_max_px, 320), 4000), image_format=o.image_format if o.image_format in IMAGE_FORMATS else "webp",
                   image_quality=min(max(o.image_quality, 40), 95), variant_rows=min(max(o.variant_rows, 0), MAX_VARIANT_ROWS), compact_rows=min(max(o.compact_rows, 0), 200),
                   keep_raw=bool(o.keep_raw))

    def to_dict(self) -> dict:
        """به دیکشنریِ JSON‌پذیر (برای ذخیره در ``SiteImport.options`` و ``snapshot['lean']``)."""
        return asdict(self)

    @property
    def is_full(self) -> bool:
        """آیا این همان ورودِ کامل است (بی‌سقفِ محصول)؟"""
        return self.max_products == 0


# ---------------------------------------------------------------- عکس

def _has_alpha(im) -> bool:
    """عکس شفافیت دارد؟ (RGBA/LA یا پالتی با transparency)."""
    return im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)


def convert_image(data: bytes, opts: ImportOptions) -> tuple[bytes, str] | None:
    """بایت‌های یک عکس ⇒ (بایتِ خروجی، پسوند) طبق گزینه‌ها؛ نامعتبر ⇒ None.

    ``image_format='auto'``: رفتارِ قدیمی (شفاف ⇒ PNG، بقیه JPEG ِ ۹۰، بدونِ کوچک‌کردن). وگرنه: بعدِ بزرگ‌تر به ``image_max_px`` کوچک می‌شود (LANCZOS)،
    سپس WebP (شفافیت می‌ماند) یا JPEG (شفاف ⇒ PNG) با ``image_quality``. اگر فایلِ اصلی همین قالب و درِ حدِ اندازه بود و از نسخهٔ دوباره‌فشرده کوچک‌تر بود،
    همان بدونِ تغییر برمی‌گردد (فشرده‌سازیِ دوباره کیفیت را بی‌خود نمی‌برد). EXIF (موقعیتِ مکانی و …) در خروجی نمی‌ماند."""
    from PIL import Image, ImageOps

    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:  # noqa: BLE001 — فایلِ خراب
        return None
    src_fmt = (im.format or "").upper()
    alpha = _has_alpha(im)
    buf = io.BytesIO()
    if opts.image_format == "auto":
        if alpha:
            im.convert("RGBA").save(buf, "PNG", optimize=True)
            return buf.getvalue(), "png"
        im.convert("RGB").save(buf, "JPEG", quality=90, optimize=True)
        return buf.getvalue(), "jpg"
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:  # noqa: BLE001 — EXIF خراب
        pass
    resized = False
    w, h = im.size
    if opts.image_max_px and max(w, h) > opts.image_max_px:
        k = opts.image_max_px / max(w, h)
        im = im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
        resized = True
    if opts.image_format == "webp":
        (im.convert("RGBA") if alpha else im.convert("RGB")).save(buf, "WEBP", quality=opts.image_quality, method=4)
        ext, same = "webp", "WEBP"
    elif alpha:
        im.convert("RGBA").save(buf, "PNG", optimize=True)
        ext, same = "png", "PNG"
    else:
        im.convert("RGB").save(buf, "JPEG", quality=opts.image_quality, optimize=True, progressive=True)
        ext, same = "jpg", "JPEG"
    out = buf.getvalue()
    if not resized and src_fmt == same and len(data) <= len(out):
        return data, ext
    return out, ext


# ---------------------------------------------------------------- انتخابِ محصولِ مهم

def variant_count(p: dict) -> int:
    """شمارِ واقعیِ سایز/کدِ یک محصولِ snapshot (``variant_total`` اگر snapshot قبلاً فشرده شده، وگرنه طولِ فهرست)."""
    return int(p.get("variant_total") or len(p.get("variants") or []))


def product_score(p: dict) -> int:
    """امتیازِ اهمیتِ محصول برای بازاریابی: خانوادهٔ پرسایز مهم‌تر است (تا ۱۰۰)، محصولی که سایت برایش متنِ توضیحی نوشته (+۳۰)، و قطعهٔ جانبی مثلِ واشر (−۶۰) نمایندهٔ خط نیست."""
    return min(variant_count(p), 100) + (30 if (p.get("description") or "").strip() else 0) - (60 if MINOR_PART.search(p.get("name") or "") else 0)


def _category_key(p: dict) -> str:
    """نشانیِ آخرین دستهٔ محصول (برگِ مسیر)؛ بی‌دسته ⇒ ''."""
    path = p.get("category_path") or []
    return path[-1]["url"] if path else ""


def _norm(name: str) -> str:
    """نامِ بی‌فاصلهٔ اضافه و کوچک‌حرف (برای تشخیصِ محصولِ هم‌نام)."""
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def select_products(snap: dict, max_products: int) -> list[dict]:
    """مهم‌ترین محصول‌ها: ``max_products`` (۰ ⇒ همه). در هر دسته به ترتیبِ (عکس‌دار، امتیاز، نام)؛ بعد چرخشی بینِ دسته‌ها (سنگین‌ترین خط اول) تا سقف پر شود.

    ورودی: snap (دارای products و category_path). خروجی: فهرستِ محصول‌ها (همان dictها). محصولِ هم‌نام در همان دسته دوباره نمی‌آید.
    اگر کلِ محصول‌ها از سقف کمتر است همه می‌آیند."""
    products = list(snap.get("products") or [])
    if not max_products or len(products) <= max_products:
        return products
    groups: dict[str, list[dict]] = {}
    for p in products:
        groups.setdefault(_category_key(p), []).append(p)
    for g in groups.values():
        g.sort(key=lambda p: (not p.get("images"), -product_score(p), p.get("name") or ""))
    order = sorted(groups, key=lambda k: (-sum(variant_count(p) for p in groups[k]), k))
    cursor = {k: 0 for k in order}
    taken: set[tuple[str, str]] = set()
    chosen: list[dict] = []
    while len(chosen) < max_products:
        progressed = False
        for k in order:
            g = groups[k]
            while cursor[k] < len(g):
                p = g[cursor[k]]
                cursor[k] += 1
                tag = (k, _norm(p.get("name") or ""))
                if tag in taken:
                    continue
                taken.add(tag)
                chosen.append(p)
                progressed = True
                break
            if len(chosen) >= max_products:
                break
        if not progressed:
            break
    return chosen


#: «۲۶ خانواده» / «۳۲۵ کالا» در آمارِ صفحهٔ دستهٔ سایت (ارقامِ فارسی یا لاتین)
_DECLARED = re.compile(r"(\d[\d,٬]*)\s*(خانواده|کالا)")
_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٬،", "0123456789,,")


def declared_counts(cat: dict) -> dict[str, int]:
    """شمارهایی که **خودِ سایت** در صفحهٔ دسته اعلام کرده (``cat["stats"]``، مثلاً ``["۲۶ خانواده", "۳۲۵ کالا"]``) ⇒ ``{families?, variants?}``.

    «خانواده» = تعدادِ خانوادهٔ محصول؛ «کالا» = تعدادِ کد/سایزِ کالا. چیزی که اعلام نشده در خروجی نیست. تابعِ خالص."""
    out: dict[str, int] = {}
    for text in cat.get("stats") or []:
        for num, word in _DECLARED.findall(str(text).translate(_FA_DIGITS)):
            try:
                n = int(num.replace(",", ""))
            except ValueError:
                continue
            if n > 0:
                out["families" if word == "خانواده" else "variants"] = n
    return out


def with_declared(snap_categories: list[dict], totals: dict[str, dict]) -> dict[str, dict]:
    """شمارِ **اعلام‌شدهٔ خودِ سایت** را روی شمارِ شمرده‌شده می‌نشاند (نسخهٔ تازه؛ ورودی دست‌نخورده).

    چرا: فروشگاه، پروفایلِ برند و متنِ سایت «۲۶ خانواده و ۳۲۵ کالا» می‌گویند؛ شمارِ سایز/کدی که از جدول‌های صفحه‌های محصول شمرده می‌شود ممکن است کمی کمتر باشد
    (جدولِ ناقص/صفحهٔ نخزیده) و پوستر و ریلز «۳۱۸ کدِ کالا» می‌نوشتند. برای هر دسته ارقامِ اعلام‌شده (اگر هست) مقدم‌اند؛ نبودنشان ⇒ همان شمارِ شمرده‌شده."""
    out = {url: dict(t) for url, t in totals.items()}
    for c in snap_categories or []:
        d = declared_counts(c)
        if d:
            t = out.setdefault(c["url"], {"families": 0, "variants": 0})
            t.update(d)
    return out


def category_totals(snap: dict) -> dict[str, dict]:
    """شمارِ واقعیِ هر دسته در سایت: {نشانیِ دسته: {families، variants}}؛ دستهٔ بالادست جمعِ زیرمجموعه‌هایش را دارد.

    شمارِ اعلام‌شدهٔ خودِ سایت (آمارِ صفحهٔ دسته، ``declared_counts``) اگر باشد بر شمارِ شمرده‌شده مقدم است (``with_declared``)."""
    totals: dict[str, dict] = {c["url"]: {"families": 0, "variants": 0} for c in snap.get("categories") or []}
    for p in snap.get("products") or []:
        n = variant_count(p)
        for c in p.get("category_path") or []:
            t = totals.setdefault(c["url"], {"families": 0, "variants": 0})
            t["families"] += 1
            t["variants"] += n
    return with_declared(snap.get("categories") or [], totals)


def _slim_product(p: dict, opts: ImportOptions) -> dict:
    """نسخهٔ سبکِ یک محصول: عکس‌ها تا ``max_images``، ردیف‌های سایز تا بزرگ‌ترینِ (variant_rows، compact_rows) و ``variant_total`` = شمارِ واقعی."""
    q = dict(p)
    q["variant_total"] = variant_count(p)
    q["variants"] = list(p.get("variants") or [])[: max(opts.variant_rows, opts.compact_rows)]
    q["images"] = list(p.get("images") or [])[: opts.max_images]
    return q


def slim_snapshot(snap: dict, opts: ImportOptions) -> dict:
    """snapshot را طبق گزینه‌ها سبک می‌کند (نسخهٔ تازه؛ ورودی دست‌نخورده): محصولِ مهم، عکس و سایزِ کم، و دسته‌هایی که محصولشان رفت حذف.

    هر دستهٔ نگه‌داشته‌شده ``totals`` (شمارِ واقعیِ سایت) و ``imported`` (چندتایش در NM می‌آید) می‌گیرد؛ ``category_totals``، ``selected`` و ``lean`` (گزینه‌ها) به snapshot
    افزوده می‌شود. ``counts`` همان شمارِ واقعیِ سایت می‌ماند (حقیقت). اجرای دوباره روی snapshotِ سبک بی‌ضرر است (شمارها از ``variant_total``/``category_totals`` می‌آید)."""
    totals = with_declared(snap.get("categories") or [], snap.get("category_totals") or category_totals(snap))   # snapshotِ قدیمی هم با آمارِ اعلام‌شدهٔ سایت اصلاح می‌شود
    chosen = select_products(snap, opts.max_products)
    prods = [_slim_product(p, opts) for p in chosen]
    keep: set[str] = set()
    imported: dict[str, int] = {}
    for p in prods:
        path = p.get("category_path") or []
        for c in path:
            keep.add(c["url"])
        if path:
            imported[path[-1]["url"]] = imported.get(path[-1]["url"], 0) + 1
    cats = []
    for c in snap.get("categories") or []:
        if keep and c["url"] not in keep and not opts.is_full:
            continue
        cats.append({**c, "totals": totals.get(c["url"], {"families": 0, "variants": 0}), "imported": imported.get(c["url"], 0)})
    out = dict(snap)
    out["products"], out["categories"], out["category_totals"] = prods, cats, totals
    out["lean"] = opts.to_dict()
    out["selected"] = {"products": len(prods), "images": sum(len(p["images"]) for p in prods), "variants_in_selected": sum(p["variant_total"] for p in prods)}
    return out


# ---------------------------------------------------------------- متنِ فشردهٔ سایز و کد

def compact_table(p: dict, rows: int, limit: int = COMPACT_CHARS) -> str:
    """جدولِ فشردهٔ سایز و کدِ یک محصول به‌صورتِ متن: «• نامِ سایز — کد»؛ حداکثر ``rows`` ردیف و ``limit`` نویسه، با شمارِ واقعیِ ردیف‌های سایت.

    ``rows=0`` یا محصولِ بی‌ردیف ⇒ ''. فقط از خودِ جدولِ سایت (نام و SKU) می‌نویسد؛ چیزی نمی‌سازد. ردیفِ برش‌خورده با «… و N ردیفِ دیگر در سایت» خبر داده می‌شود."""
    vs = p.get("variants") or []
    total = variant_count(p)
    if rows <= 0 or not vs:
        return ""
    lines: list[str] = []
    size = 0
    for v in vs[:rows]:
        line = f"• {v.get('name') or ''}" + (f" — {v['sku']}" if v.get("sku") else "")
        if size + len(line) > limit:
            break
        lines.append(line)
        size += len(line) + 1
    if not lines:
        return ""
    from apps.common.fatext import fa_digits

    more = total - len(lines)
    head = f"جدولِ سایز و کد ({fa_digits(str(len(lines)))} ردیفِ اول از {fa_digits(str(total))} ردیفِ سایت):" if more > 0 else f"جدولِ سایز و کد ({fa_digits(str(total))} ردیف):"
    tail = f"… و {fa_digits(str(more))} ردیفِ دیگر در سایت؛ جدولِ کامل و قیمت با استعلام." if more > 0 else ""
    return head + "\n" + "\n".join(lines) + ("\n" + tail if tail else "")
