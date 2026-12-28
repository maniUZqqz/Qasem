"""«واقعیت‌های» فروشگاه که جمله‌های راهنمای تماس از آن ساخته و با آن وارسی می‌شوند.

فقط دادهٔ خودِ فروشگاه: قیمت، قیمتِ قبل از تخفیف، موجودی، ویژگی‌ها، شرایطِ ارسال/پس‌دادن/پرداخت، تنظیماتِ ایجنت و کفِ قیمت.
چیزی که ثبت نشده باشد None یا رشتهٔ خالی است و حدس زده نمی‌شود. توابع: money، excerpt، shop_facts، product_facts.
"""
from __future__ import annotations

import re

from apps.common.fatext import fa_digits
from apps.products.digital import is_digital, store_is_digital
from apps.products.pricing import product_is_inquiry
from apps.stores.brand import display_name

from .products import floor_for

CURRENCY_FA = {"IRT": "تومان", "IRR": "ریال"}
#: بلندتر از این را فروشنده وسطِ تماس نمی‌تواند در دو ثانیه بخواند
MAX_SPOKEN = 180


def money(value, currency: str = "IRT") -> str:
    """۱۲۵۰۰۰ ⇒ «۱۲۵٬۰۰۰ تومان»."""
    return fa_digits(f"{int(value):,}").replace(",", "٬") + " " + CURRENCY_FA.get(currency, currency)


def sentences(text: str) -> list[str]:
    """متن را به جمله‌ها می‌شکند (نقطه، علامتِ سؤال/تعجب و خطِ تازه؛ نقطهٔ میانِ دو رقم جمله را نمی‌شکند)."""
    parts = re.split(r"(?<=[!?؟])\s+|(?<!\d)\.(?!\d)\s*|\.(?=\s)|[\r\n]+", str(text or ""))
    return [p.strip(" \t-•*·:؛،") for p in parts if p and p.strip(" \t-•*·:؛،.")]


def excerpt(text: str) -> str:
    """حداکثر دو جملهٔ کوتاه از اولِ متنِ فروشگاه، برای گفتنِ پشتِ تلفن؛ جملهٔ اولِ خیلی بلند ⇒ «» (متنِ کامل را فروشنده می‌بیند)."""
    out = ""
    for s in sentences(text)[:2]:
        s = s if s[-1:] in "؟!" else s + "."
        if len(out) + len(s) + 1 > MAX_SPOKEN:
            break
        out = (out + " " + s).strip()
    return out


def shop_facts(store) -> dict:
    """واقعیت‌های سطحِ فروشگاه (نام، سیاست‌ها، اجازهٔ تخفیف، «همیشه/هرگز بگو»)."""
    from apps.stores.models import StoreProfile

    profile = StoreProfile.objects.filter(store=store).first()
    agent = getattr(store, "agent_settings", None)

    def get(obj, name):
        """فیلدِ متنی یا رشتهٔ خالی."""
        return str(getattr(obj, name, "") or "").strip() if obj is not None else ""

    return {
        "store": display_name(store),
        "shipping": get(profile, "shipping_policy"),
        "returns": get(profile, "return_policy") or get(profile, "refund_policy"),
        "payment": get(profile, "payment_info"),
        "rules": get(profile, "business_rules"),
        "always_say": get(agent, "always_say"),
        "never_say": [x.strip() for x in get(agent, "never_say").splitlines() if x.strip()],
        "sale_terms": get(agent, "sale_terms"),
        "limits": get(agent, "limits"),
        "can_discount": bool(getattr(agent, "can_offer_discount", False)),
        "discount_policy": get(agent, "discount_policy"),
        "digital_shop": store_is_digital(store),
    }


def product_facts(product, shop: dict) -> dict | None:
    """واقعیت‌های یک محصول؛ محصولِ «استعلام قیمت» قیمت ندارد (نه «۰»). کالای دیجیتال موجودیِ شمردنی ندارد."""
    if product is None:
        return None
    inquiry = product_is_inquiry(product)
    price = None if inquiry or not product.price else int(product.price)
    compare = int(product.compare_at_price) if price and product.compare_at_price and product.compare_at_price > product.price else None
    digital = is_digital(product, shop.get("digital_shop"))
    variants = [{"name": v.name, "price": int(v.price_override) if v.price_override else price, "available": v.available_quantity}
                for v in list(product.variants.all())[:12]]
    in_stock = digital or product.available_quantity > 0 or any(v["available"] > 0 for v in variants)
    if product.stock_status == "OUT_OF_STOCK" or not product.is_available:
        in_stock = False
    floor, _basis = floor_for(product, getattr(product, "mobile_pricing", None))
    attributes = [(a.key, a.value) for a in list(product.attributes.all())[:8]]
    ship = product.shipping_info if isinstance(product.shipping_info, dict) else {}
    return {
        "id": product.pk, "name": product.name, "price": price, "compare": compare, "inquiry": inquiry,
        "currency": product.currency or "IRT", "digital": digital, "in_stock": in_stock,
        "preorder": product.stock_status == "PREORDER", "floor": floor, "attributes": attributes,
        "short": (product.short_description or "").strip(), "description": (product.description or "").strip()[:1200],
        "variants": variants, "shipping_info": " ".join(str(v) for v in ship.values() if v),
    }


def shop_text(shop: dict, product: dict | None) -> str:
    """همهٔ متن‌هایی که خودِ فروشگاه نوشته: هر ادعا و عددی که در جواب می‌آید باید این‌جا (یا در قیمت‌ها) باشد."""
    parts = [shop.get(k, "") for k in ("store", "shipping", "returns", "payment", "rules", "always_say", "sale_terms", "discount_policy")]
    if product:
        parts += [product["name"], product["short"], product["description"], product["shipping_info"]]
        parts += [f"{k} {v}" for k, v in product["attributes"]] + [v["name"] for v in product["variants"]]
    return "\n".join(p for p in parts if p)
