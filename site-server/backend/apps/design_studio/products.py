"""محصولاتِ فروشگاه ⇒ «عکسِ لحظه‌ای» (snapshot) برای کاتالوگ و ارائه.

نام، توضیح، قیمت و عکس‌ها همان‌طور که در فروشگاه ثبت شده‌اند برداشته می‌شوند (قیمت هرگز ساخته یا گرد نمی‌شود). سند یک نسخهٔ ثابت نگه می‌دارد تا
خروجی‌ها پایدار باشند؛ «به‌روزرسانیِ محصولات» دوباره از فروشگاه می‌خواند.
"""
from __future__ import annotations

import re

from . import typeset

MAX_PRODUCTS = 300
SHORT_LEN = 140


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
    """⇒ فهرستِ محصولات (ترتیب: دسته، شناسه). هر مورد: id، name، sku، short، desc، price، compare_at، currency، category، images[ref]، attrs، tags، price_note.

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
    pool = [r for k in ("portrait", "square", "tall", "wide") for r in visuals.get(k, [])]
    n_missing = 0
    for p in qs.order_by("category__name", "id")[:limit]:
        imgs = sorted(p.images.all(), key=lambda i: (not i.is_main, i.order, i.pk))
        inquiry = product_is_inquiry(p)
        row = {
            "id": p.pk, "name": p.name, "sku": p.sku or "", "short": _short(p), "desc": typeset.clean_text(p.description, 1500),
            "price": None if inquiry else (float(p.price) if p.price is not None else None),
            "compare_at": float(p.compare_at_price) if p.compare_at_price is not None else None,
            "currency": p.currency or "IRT", "category": p.category.name if p.category_id else "", "category_id": p.category_id or 0,
            "images": [f"product:{i.pk}" for i in imgs[:6] if i.image],
            "attrs": [[a.key, a.value] for a in p.attributes.all()[:12]], "tags": [str(t) for t in (p.tags or [])[:8]], "brand": p.brand or "",
        }
        if inquiry:
            row["price_note"] = INQUIRY_LABEL
        if pool and row["images"] and all(_placeholder_image(i) for i in imgs[:6] if i.image):      # فقط «زمینهٔ ساده» (backdrop) دارد ⇒ مثلِ بی‌عکس
            row["images"] = []
        if not row["images"] and pool:               # بی‌عکس ⇒ صحنهٔ شخصیتِ برند (چرخشی تا هر محصول یک حالتِ متفاوت بگیرد)؛ ``image_fallback`` می‌گوید عکسِ خودِ محصول نیست
            row["images"] = [pool[n_missing % len(pool)]]
            row["image_fallback"] = True
            n_missing += 1
        out.append(row)
    if ids:                                          # به ترتیبِ خواستهٔ کاربر
        order = {pk: i for i, pk in enumerate(ids)}
        out.sort(key=lambda r: order.get(r["id"], 10**9))
    return out


_TABLE_HEAD = re.compile(r"جدولِ سایز و کد\s*\(([^)]*)\)\s*:")
_SIZE_CELL = re.compile(r"^[0-9۰-۹][0-9۰-۹./ ]*\s*(?:mm|cm|m|in|inch|اینچ|میلی‌?متر|سانتی‌?متر)$", re.I)
_TOTAL = re.compile(r"از\s*([۰-۹0-9]+)\s*ردیف")


def size_table(p: dict) -> dict | None:
    """«جدولِ سایز و کد»ِ یک محصول از متنِ توضیحش (همان‌که ورودِ از سایت نوشته): ⇒ {rows: [{size، spec، code}]، total، shown، note} یا None.

    سطرهای متن «• 73 mm · نر · رزوه‌ای ماده · 2 1/2 in — 0971240-83532-0073» است؛ ستونِ «سایز» = اولین بخش، «مشخصات» = بقیهٔ بخش‌ها، «کد» = پس از «—».
    فقط دادهٔ ثبت‌شده خوانده می‌شود؛ هیچ ردیف یا کدی ساخته نمی‌شود. محصولِ بی‌جدول ⇒ None."""
    from apps.common.fatext import en_digits

    desc = str(p.get("desc") or p.get("short") or "")
    m = _TABLE_HEAD.search(desc)
    if not m:
        return None
    rows = []
    for line in desc[m.end():].splitlines():
        line = line.strip()
        if not line.startswith("•"):
            continue
        body = line.lstrip("• ").strip()
        spec, sep, code = body.rpartition(" — ")
        if not sep:
            spec, code = body, ""
        cells = [c.strip() for c in spec.split(" · ") if c.strip()]
        if cells:
            # «سایز» = اولین بخشی که عدد+واحد است (63 mm، 2 1/2 in)؛ بقیه «مشخصات»؛ بدونِ چنین بخشی ⇒ همهٔ بخش‌ها مشخصات
            i = next((k for k, c in enumerate(cells) if _SIZE_CELL.match(c)), None)
            size = cells[i] if i is not None else ""
            rest = [c for k, c in enumerate(cells) if k != i]
            rows.append({"size": size, "spec": " · ".join(rest), "code": code.strip()})
    if not rows:
        return None
    tm = _TOTAL.search(m.group(1))
    total = int(en_digits(tm.group(1))) if tm else len(rows)
    return {"rows": rows, "total": max(total, len(rows)), "shown": len(rows),
            "note": f"{len(rows)} ردیفِ اول از {total} ردیفِ سایت؛ جدولِ کامل و قیمت با استعلام." if total > len(rows) else ""}


def by_id(items: list[dict]) -> dict[int, dict]:
    """شناسهٔ «by»

    ورودی: items؛ خروجی: dict[int, dict].
    """
    return {int(p["id"]): p for p in items}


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
