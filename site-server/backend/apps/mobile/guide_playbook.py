"""ترکیبِ جمله‌های پیش‌فرض با ویرایش‌های فروشگاه و پیشنهادهای هوش مصنوعی.

برتری: متنِ خودِ فروشگاه (برای همین محصول، بعد برای همه) > پیشنهادِ هوش مصنوعی که همین حالا هم با دادهٔ فروشگاه می‌خواند > پیش‌فرض.
پیشنهادِ هوش مصنوعی هر بار دوباره وارسی می‌شود تا با عوض شدنِ قیمت، جوابِ کهنه نشان داده نشود.
توابع: fill، render، save_line.
"""
from __future__ import annotations

import uuid

from . import guide_check, guide_defaults
from .guide_facts import money, product_facts, shop_facts
from .models import PlaybookLine

SECTIONS = ("opening", "question", "benefit", "objection", "closing", "next")


def fill(text: str, shop: dict, product: dict | None, name: str) -> str | None:
    """جای‌خالی‌های {فروشگاه} {مشتری} {محصول} {قیمت} را پر می‌کند؛ اگر داده‌ای برای یکی نبود None (تا جملهٔ ناقص گفته نشود)."""
    values = {
        "{فروشگاه}": shop["store"], "{مشتری}": name,
        "{محصول}": product["name"] if product else "",
        "{قیمت}": money(product["price"], product["currency"]) if product and product["price"] else "",
    }
    for mark, value in values.items():
        if mark in text:
            if not value and mark != "{مشتری}":
                return None
            text = text.replace(mark, value)
    return " ".join(text.split(" ")).replace(" ،", "،")


def render(store, product=None, *, name: str = "", direction: str = "in", include_hidden: bool = False) -> dict:
    """سطرهای نهاییِ راهنما، به تفکیکِ بخش. هر سطر: key، title، text، hint، source (default|owner|ai)، custom، hidden، warnings."""
    shop = shop_facts(store)
    facts = product_facts(product, shop)
    rows = list(PlaybookLine.objects.filter(store=store, product__isnull=True))
    if product is not None:
        rows += list(PlaybookLine.objects.filter(store=store, product=product))
    by = {(r.section, r.key, r.product_id is not None): r for r in rows}

    lines = guide_defaults.build(shop, facts, name, direction)
    have = {(ln["section"], ln["key"]) for ln in lines}
    for r in rows:                                   # سطرهایی که خودِ فروشگاه اضافه کرده
        if r.key.startswith("c-") and (r.section, r.key) not in have:
            lines.append({"section": r.section, "key": r.key, "title": r.title, "text": "", "hint": "", "custom": True})
            have.add((r.section, r.key))

    out = {s: [] for s in SECTIONS}
    for ln in lines:
        section, key = ln["section"], ln["key"]
        specific, general = by.get((section, key, True)), by.get((section, key, False))
        item = {**ln, "source": "default", "custom": bool(ln.get("custom")), "warnings": [], "template": ln["text"],
                "default": ln["text"], "scope": "", "hidden": bool((specific and specific.hidden) or (general and general.hidden))}
        for r in (general, specific):
            if r is not None and r.title:
                item["title"] = r.title
        owner = next((r for r in (specific, general) if r is not None and r.text), None)
        many = 6 if section == "benefit" else 2
        if owner is not None:
            text = fill(owner.text, shop, facts, name)
            item.update(source="owner", template=owner.text, scope="product" if owner.product_id else "store")
            if text is None:
                item["warnings"] = ["در متنِ شما جای‌خالی‌ای هست که داده‌اش نیست؛ فعلاً جملهٔ آماده نشان داده می‌شود."]
            else:
                item["text"] = text
                if section != "benefit":
                    item["warnings"] = guide_check.problems(text, shop, facts, max_sentences=many)
        else:
            for r in (specific, general):
                if r is None or not r.ai_text:
                    continue
                text = fill(r.ai_text, shop, facts, name)
                checks = r.ai_text.split("\n") if section == "benefit" else [text or ""]
                if text and not any(guide_check.problems(c, shop, facts) for c in checks):
                    item.update(text=text, template=r.ai_text, source="ai", scope="product" if r.product_id else "store")
                    break
        if item["hidden"] and not include_hidden:
            continue
        out[section].append(item)
    return {"sections": out, "shop": shop, "product": facts}


def save_line(store, user, *, section: str, key: str = "", product=None, title=None, text=None, hidden=None) -> PlaybookLine | None:
    """ویرایشِ فروشگاه روی یک سطر. متنِ خالی = برگشت به جملهٔ آماده (سطرِ خودساخته حذف می‌شود). کلیدِ خالی = سطرِ تازه."""
    if section not in SECTIONS:
        raise ValueError("بخش ناشناخته است.")
    key = str(key or "").strip()[:40]
    new = not key
    if new:
        if section != "objection" or not str(title or "").strip() or not str(text or "").strip():
            raise ValueError("برای سطرِ تازه، هم «مشتری چه می‌گوید» و هم جواب را بنویسید.")
        key = "c-" + uuid.uuid4().hex[:10]
        product = None
    elif not key.startswith("c-"):
        known = guide_defaults.build(shop_facts(store), product_facts(product, shop_facts(store)), "", "in")
        if not any(ln["section"] == section and ln["key"] == key for ln in known) and section != "benefit":
            raise ValueError("سطرِ ناشناخته است.")
    elif not PlaybookLine.objects.filter(store=store, section=section, key=key).exists():
        raise ValueError("سطرِ ناشناخته است.")
    row = PlaybookLine.objects.filter(store=store, section=section, key=key, product=product).first()
    if row is None:
        row = PlaybookLine(store=store, section=section, key=key, product=product)
    if title is not None:
        row.title = str(title).strip()[:120]
    if text is not None:
        row.text = str(text).strip()[:600]
    if hidden is not None:
        row.hidden = bool(hidden)
    row.updated_by = user
    if key.startswith("c-"):
        if text is not None and not row.text:
            row.delete()
            return None
    elif not (row.text or row.ai_text or row.title or row.hidden):
        if row.pk:
            row.delete()
        return None
    row.save()
    return row
