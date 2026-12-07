"""«استعلام قیمت»: قیمتِ صفرِ محصولی که قیمتش اصلاً منتشر نشده، «رایگان» نیست.

محصولی که از سایتِ خودِ مالک وارد شده (``apps.site_import``) و سایت قیمتش را ننوشته ``price = 0`` می‌گیرد و در ``marketing_notes`` عبارتِ «استعلام»
(«قیمت و موجودی در سایت منتشر نشده؛ مشتری را به استعلام هدایت کنید…») نوشته می‌شود. همین دو نشانه با هم یعنی «قیمت نامعلوم است». هر جایی که قیمت را
چاپ می‌کند (کاتالوگ، ارائه، کارتِ محصول در پنل، واقعیت‌های برنامهٔ بازاریابی، پرامپتِ هوش مصنوعی، APIِ محصول) باید با همین تابع بپرسد، نه این‌که صفر را
«رایگان» یا «۰ تومان» بنویسد. قیمتِ صفرِ بدونِ این نشانه (مثلاً بستهٔ واقعاً رایگان) همان‌طور که بود می‌ماند.

علاوه بر «آیا استعلامی است؟»، اینجا «چطور استعلام کنیم؟» هم از اطلاعاتِ تماسِ خودِ فروشگاه ساخته می‌شود (``inquiry_contact``، ``inquiry_how_fa``،
``inquiry_prompt_line``)؛ هیچ شماره یا نشانی‌ای ساخته نمی‌شود، فقط چیزی که در ``Store.contact`` و ``Store.social_links`` ثبت شده می‌آید.

وابستگیِ سنگین ندارد (فقط متن؛ ``apps.common.fatext`` که خودش سبک است، تنبل وارد می‌شود)؛ از هر جا بی‌خطر می‌شود صدا زد.
"""
from __future__ import annotations

import re

#: واژه‌ای که ورودِ از سایت در یادداشتِ محصولِ بی‌قیمت می‌نویسد و قاعدهٔ «قیمت نامعلوم» به آن تکیه دارد
INQUIRY_WORD = "استعلام"
#: برچسبی که به‌جای قیمت چاپ می‌شود
INQUIRY_LABEL = "استعلام قیمت"
#: یادداشتِ بازاریابی که به محصولی که بدونِ قیمت ساخته می‌شود (پنل/API؛ قیمت اصلاً فرستاده نشده) نوشته می‌شود تا برای هر فروشگاهی «استعلام قیمت» باشد،
#: نه «۰ تومان/رایگان»؛ همان واژهٔ «استعلام»ی را دارد که `is_inquiry` می‌شناسد. محصولی که صراحتاً قیمتِ «۰» گرفت (واقعاً رایگان) این یادداشت را نمی‌گیرد.
NO_PRICE_NOTE = "قیمت برای این محصول ثبت نشده؛ مشتری را به استعلام (تلفن/واتساپِ فروشگاه) هدایت کنید و قیمت نگویید."
#: کلیدهای «سایتِ فروشگاه» در ``Store.social_links`` به‌ترتیبِ اولویت («app» پنلِ برنامه است، پس آخر)
_SITE_KEYS = ("website", "site", "web", "app")
_URL = re.compile(r"^https?://", re.IGNORECASE)


def is_inquiry(price, marketing_notes: str = "") -> bool:
    """آیا این محصول «قیمتش منتشر نشده» است؟ (قیمتِ صفر یا خالی + واژهٔ «استعلام» در یادداشتِ بازاریابی).

    ورودی: price (عدد/Decimal/رشته/None)، marketing_notes (متن)؛ خروجی: bool. قیمتِ مثبت هرگز «استعلام» نیست.
    """
    try:
        value = float(price) if price not in (None, "") else 0.0
    except (TypeError, ValueError):
        return False
    return value == 0.0 and INQUIRY_WORD in str(marketing_notes or "")


def product_is_inquiry(product) -> bool:
    """مثلِ ``is_inquiry`` برای یک شیء ``Product`` (یا هر چیزی با ``price`` و ``marketing_notes``)."""
    return is_inquiry(getattr(product, "price", None), getattr(product, "marketing_notes", ""))


def price_note_for(product) -> str | None:
    """برچسبِ آمادهٔ نمایش برای APIها: «استعلام قیمت» برای محصولِ بی‌قیمت و ``None`` برای محصولِ عادی.

    ورودی: یک ``Product`` (یا شیءِ مشابه)؛ خروجی: ``str | None``. همان قراردادِ APIِ موبایل (`price_note`) و کارتِ چت است.
    """
    return INQUIRY_LABEL if product_is_inquiry(product) else None


def inquiry_contact(store) -> dict:
    """راه‌های «استعلام قیمت»ِ یک فروشگاه را از اطلاعاتِ تماسِ خودش می‌خواند (``Store.contact`` و ``Store.social_links``).

    ورودی: یک ``Store`` (یا ``None``/هر شیءِ بدونِ این فیلدها)؛ خروجی: ``{"phone", "whatsapp", "site"}`` — هر کلیدِ ثبت‌نشده ``""``.
    تلفن با رقمِ لاتین و بی‌فاصله است («09120000000»)؛ واتساپ نشانیِ ``https://wa.me/…`` است (از لینکِ ثبت‌شده یا از شمارهٔ موبایلِ 09…)؛
    سایت اولین نشانیِ http(s) از «website/site/web/app» است. چیزی ساخته یا حدس زده نمی‌شود. اثر جانبی ندارد.
    """
    from apps.common.fatext import latin_phone, wa_link

    contact = getattr(store, "contact", None)
    links = getattr(store, "social_links", None)
    contact = contact if isinstance(contact, dict) else {}
    links = links if isinstance(links, dict) else {}
    phone = latin_phone(contact.get("phone") or contact.get("mobile") or "")
    whatsapp = wa_link(links.get("whatsapp") or contact.get("whatsapp") or "") or (wa_link(phone) if phone.startswith("09") else "")
    site = next((str(links[k]).strip() for k in _SITE_KEYS if _URL.match(str(links.get(k) or "").strip())), "")
    return {"phone": phone, "whatsapp": whatsapp, "site": site}


def _site_host(url: str) -> str:
    """نشانیِ کوتاه‌شدهٔ سایت برای متنِ فارسی: «https://shop.example/fa/» ⇒ «shop.example»."""
    return _URL.sub("", str(url or "").strip()).split("/")[0].removeprefix("www.")


def inquiry_how_fa(store) -> str:
    """جملهٔ فارسیِ «چطور قیمت را بپرسیم» از اطلاعاتِ تماسِ فروشگاه؛ بدونِ هیچ راهِ ثبت‌شده ⇒ ``""``.

    نمونه: «واتساپ یا تلفن 09120000000 — shop.example». ورودی: یک ``Store``؛ خروجی: ``str``. اثر جانبی ندارد.
    """
    c = inquiry_contact(store)
    if c["whatsapp"] and c["phone"]:
        ways = [f"واتساپ یا تلفن {c['phone']}"]
    elif c["phone"]:
        ways = [f"تلفن {c['phone']}"]
    elif c["whatsapp"]:
        ways = [f"واتساپ {c['whatsapp']}"]
    else:
        ways = []
    if c["site"]:
        ways.append(_site_host(c["site"]))
    return " — ".join(ways)


def inquiry_ways_en(store) -> str:
    """راه‌های استعلامِ فروشگاه به‌صورتِ یک جملهٔ کوتاهِ انگلیسی برای پرامپتِ هوش مصنوعی («WhatsApp https://wa.me/…, phone 09…, website https://…»).

    ورودی: یک ``Store``؛ خروجی: ``str`` — اگر هیچ راهِ تماسی ثبت نشده باشد ``""``. اثر جانبی ندارد.
    """
    c = inquiry_contact(store)
    ways = []
    if c["whatsapp"]:
        ways.append(f"WhatsApp {c['whatsapp']}")
    if c["phone"]:
        ways.append(f"phone {c['phone']}")
    if c["site"]:
        ways.append(f"website {c['site']}")
    return ", ".join(ways)


def inquiry_prompt_line(store) -> str:
    """متنِ انگلیسیِ خطِ «Price:» در پرامپتِ هوش مصنوعی برای محصولِ استعلامی: قیمت منتشر نشده، هرگز «۰/رایگان/عدد» ننویس، و چطور بپرسند.

    ورودی: یک ``Store`` (برای راهِ تماس)؛ خروجی: ``str`` (بدونِ «Price: » و بدونِ خطِ جدید). اگر فروشگاه هیچ راهِ تماسی ثبت نکرده باشد
    به مدل صریحاً گفته می‌شود شماره/نشانی نسازد. جملهٔ ثابتِ فارسیِ مجاز «استعلام قیمت» همیشه داده می‌شود تا متنِ خروجی با برچسبِ پنل یکی باشد.
    """
    ways = inquiry_ways_en(store)
    if ways:
        how = f"The customer can ask for the price through: {ways}."
    else:
        how = (
            "No phone or website is on file for the shop, so do NOT invent a number or address: just say the price is given on "
            "inquiry and invite the reader to message or call the shop."
        )
    return (
        "NOT PUBLISHED - this product is sold by price inquiry (price on request; the shop's site shows no price). "
        f"Never write an amount, «0», «free» or a «starting from» price for it. Say the price is «{INQUIRY_LABEL}». {how}"
    )
