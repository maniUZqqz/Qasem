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
