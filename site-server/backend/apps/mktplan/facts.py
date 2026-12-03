"""واقعیت‌های فروشگاه برای ساختِ برنامه — فقط از چیزهایی که خودِ فروشگاه در NM ثبت کرده.

هیچ‌چیز ساخته نمی‌شود: نام، نوعِ کسب‌وکار، توضیح، مخاطب، لحن، شخصیتِ گفتار (شعار، ارزش‌ها، واژه‌های بگو/نگو)، محصول‌ها و نشانیِ سایت و
اپ از پروفایل و پایگاه‌داده می‌آیند. قیمت و آمار و نظرِ مشتری هرگز از این‌جا وارد متن نمی‌شود (جای‌گیرِ «[…]» می‌ماند تا خودِ مالک پر کند).
"""
from __future__ import annotations

import re
from typing import Any

from apps.ideabank import fill as idea_fill

_SENT = re.compile(r"(?<=[.!؟?])\s+|\n+")
_URL = re.compile(r"^https?://", re.I)
#: نوشته‌ای که خودِ فروشگاه کنارِ یک قیمت گذاشته و می‌گوید «این قیمت تأیید/منتشر نشده» (مثلاً «محاسبه‌شده از قیمتِ بستهٔ توکن؛ جداگانه منتشر نشده»)
UNCONFIRMED_PRICE = re.compile(r"منتشر[\s\u200c]*نشده|تأیید[\s\u200c]*نشده|تایید[\s\u200c]*نشده|محاسبه[\s\u200c]*شده|برآورد")


def _first_sentences(text: str, n: int = 2, limit: int = 220) -> str:
    """n جملهٔ اولِ متن را (حداکثر limit نویسه) برمی‌گرداند.

    ورودی: text, n=2, limit=220؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: _products, store_facts.
    """
    parts = [p.strip() for p in _SENT.split(str(text or "")) if p.strip()]
    out = " ".join(parts[:n])
    return out[:limit].rstrip(" ،؛") if out else ""


def _persona(store) -> dict:
    """شخصیتِ گفتارِ ذخیره‌شده؛ اگر نبود پیش‌نویسِ قاعده‌محور (بدونِ هوش مصنوعی)."""
    try:
        from apps.brandchar import persona as P, persona_store

        row = persona_store.get(store)
        if row is not None and row.data:
            return P.normalize(row.data)
        return (P.draft(store) or {}).get("persona") or {}
    except Exception:  # noqa: BLE001 — شخصیت فقط لحن را بهتر می‌کند؛ نبودنش برنامه را نمی‌خواباند
        return {}


def _products(store, limit: int = 8) -> list[dict]:
    """محصول‌های فروشگاه را (حداکثر limit) به‌صورتِ dict برای واقعیت‌های برنامه می‌دهد.

    ورودی: store, limit=8؛ خروجی: list[dict].
    مدل‌ها ⇐ خواندن: Product.
    فراخوانی می‌کند: _first_sentences.
    فراخوانی‌شده از: همین فایل: sample_product_id, store_facts.
    """
    from apps.products.models import Product

    out = []
    for p in Product.objects.filter(store=store).order_by("pk")[:limit]:
        out.append({
            "id": p.pk, "name": str(p.name or "").strip(),
            "short": _first_sentences(p.short_description or p.description or "", 1, 160),
            # «رایگان» فقط وقتی که قیمتِ صفر نشانهٔ «استعلام» (قیمتِ منتشرنشده) نیست؛ محصولِ بی‌قیمتِ واردشده از سایت رایگان نیست
            "free": (p.price is not None and float(p.price) == 0.0 and "استعلام" not in (p.marketing_notes or "")),
        })
    return out


def price_review(store) -> list[dict]:
    """محصول‌هایی که قیمتشان را خودِ فروشگاه «تأییدنشده / منتشرنشده / محاسبه‌شده» نوشته (در توضیح یا در ویژگی‌های محصول).

    این قیمت‌ها نباید بی‌تأییدِ مالک در اسلاید، کاتالوگ یا ویدیو بیایند؛ سازندهٔ برنامه آن‌ها را از سندهای طراحی کنار می‌گذارد و در کارت هشدار می‌دهد.
    ⇒ [{id, name, price}]؛ نبودنِ چنین نشانه‌ای ⇒ []."""
    from apps.products.models import Product

    out = []
    for p in Product.objects.filter(store=store).prefetch_related("attributes").order_by("pk"):
        if p.price is None or float(p.price) <= 0:
            continue
        bits = [p.short_description or "", p.description or ""] + [f"{a.key} {a.value}" for a in p.attributes.all()]
        if any(UNCONFIRMED_PRICE.search(b) for b in bits):
            out.append({"id": p.pk, "name": str(p.name or "").strip(), "price": float(p.price)})
    return out


def sample_product_id(store) -> int | None:
    """محصولی که راهنمای آزمون برای نشان‌دادنِ «صفحهٔ محصول» باز می‌کند: همان محصولِ اصلیِ برنامه (نه شناسهٔ فروشگاه)."""
    prods = _products(store)
    flagship = next((p for p in prods if p["name"] and not any(ch.isdigit() for ch in p["name"])), prods[0] if prods else None)
    return flagship["id"] if flagship else None


def _lines_source(store) -> str:
    """متنِ «شمارِ واقعیِ هر خطِ محصول» برای نگهبانِ ادعا (تا «۱۵ خانواده» که از خودِ دسته‌ها آمده ادعای ساختگی حساب نشود)."""
    try:
        from . import lines

        return lines.source_text(lines.top_lines(store, limit=lines.MAX_SOURCE_LINES, light=True))
    except Exception:  # noqa: BLE001 — فقط یک کمک است
        return ""


def store_facts(store) -> dict[str, Any]:
    """حقایقِ فروشگاه (پرسونا، محصول‌ها، قیمت‌ها، سایت) را برای ساختِ طرحِ بازاریابی جمع می‌کند.

    ورودی: store؛ خروجی: dict[str, Any].
    فراخوانی می‌کند: _persona, _products, _first_sentences, price_review.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/runner.py, mktplan/planner.py, mktplan/views.py؛
    آزمون‌ها.
    """
    prof = getattr(store, "profile", None)
    persona = _persona(store)
    ctx = idea_fill.context(store)
    values = ctx["values"]
    links = dict(getattr(store, "social_links", None) or {})
    site = next((str(links[k]) for k in ("app", "website", "site", "web") if _URL.match(str(links.get(k) or ""))), "")
    instagram = str(links.get("instagram") or "")
    products = _products(store)
    flagship = next((p for p in products if p["name"] and not any(ch.isdigit() for ch in p["name"])), products[0] if products else None)
    about = _first_sentences(getattr(store, "description", ""), 2)
    # «یک جمله دربارهٔ کار»: جملهٔ اولِ توضیحِ فروشگاه؛ توضیحِ لحنِ شخصیتِ گفتار (summary) توصیفِ «صدا» است نه «محصول»، پس فقط جانشین است
    one_liner = _first_sentences(getattr(store, "description", ""), 1, 200) or str(persona.get("summary") or "").strip() or str(getattr(store, "business_type", "") or "").strip()
    tagline = str(persona.get("tagline") or "").strip()
    catch = [str(x) for x in (persona.get("catchphrases") or []) if str(x).strip()]
    return {
        "store_id": store.pk,
        "name": str(store.name or "").strip(),
        "business": str(getattr(store, "business_type", "") or "").strip(),
        "about": about,
        "one_liner": one_liner,
        "audience": str(getattr(store, "target_audience", "") or "").strip(),
        "audience_short": values["مخاطب"] if ctx["known"]["مخاطب"] else "مخاطبانتان",
        "tone": str(getattr(prof, "tone", "") or getattr(prof, "brand_voice", "") or "").strip() if prof else "",
        "tagline": tagline,
        "cta": (catch[0] if catch else tagline) or "همین حالا شروع کنید",
        "summary": str(persona.get("summary") or "").strip(),
        "values": [str(v) for v in (persona.get("values") or [])][:6],
        "do_words": [str(v) for v in (persona.get("do_words") or [])][:12],
        "dont_words": [str(v) for v in (persona.get("dont_words") or [])][:20],
        "products": products,
        "flagship": flagship["name"] if flagship else "",
        "flagship_short": flagship["short"] if flagship else "",
        "site": site,
        "instagram": instagram,
        "colors": dict(getattr(store, "colors", None) or {}),
        "has_logo": bool(getattr(getattr(store, "logo", None), "name", "")),
        "known": ctx["known"],
        "placeholders": ctx["values"],
        "price_review": price_review(store),
        "lines_source": _lines_source(store),
    }


def source_blob(f: dict) -> str:
    """متنی که «خودِ فروشگاه نوشته»؛ عددی که فقط این‌جا هست «ادعای ساختگی» حساب نمی‌شود (نگهبانِ ایده‌ها)."""
    bits = [f.get("name", ""), f.get("business", ""), f.get("about", ""), f.get("audience", ""), f.get("tagline", ""), f.get("summary", "")]
    bits += [p["name"] + " " + p.get("short", "") for p in f.get("products", [])]
    bits += f.get("values", []) + f.get("do_words", [])
    bits.append(str(f.get("lines_source") or ""))             # شمارِ خانواده/کدِ هر خطِ محصول (از دادهٔ خودِ فروشگاه)
    return " ".join(str(b) for b in bits if b)


def summary_public(f: dict) -> dict:
    """بخشِ سبکِ واقعیت‌ها برای نشان‌دادن در صفحه (چه چیزی از پروفایل خوانده شد و چه چیزی خالی بود)."""
    gaps = []
    if not f["about"]:
        gaps.append("توضیحِ فروشگاه (پروفایل) خالی است")
    if not f["audience"]:
        gaps.append("مخاطبِ هدف ثبت نشده")
    if not f["products"]:
        gaps.append("هیچ محصولی ثبت نشده")
    if not f["tagline"]:
        gaps.append("شعار/شخصیتِ گفتار ثبت نشده (در «شخصیتِ برند ⇐ شخصیتِ گفتار» پر کنید)")
    if not f["site"]:
        gaps.append("نشانیِ سایت/اپ در «اتصال شبکه‌ها / پروفایل» ثبت نشده")
    return {
        "name": f["name"], "business": f["business"], "about": f["about"], "audience": f["audience"], "tone": f["tone"], "tagline": f["tagline"],
        "products": [p["name"] for p in f["products"]], "site": f["site"], "dont_words": f["dont_words"], "gaps": gaps,
    }
