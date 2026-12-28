"""جمله‌های آمادهٔ «راهنمای تماس»؛ بدونِ هیچ هوش مصنوعی کار می‌کنند و فقط عدد و شرطی می‌گویند که فروشگاه ثبت کرده.

`build(shop, product, name, direction)` فهرستِ سطرها را می‌دهد: {section, key, title, text, hint}. `hint` فقط برای چشمِ فروشنده است و
به مشتری گفته نمی‌شود. ترتیبِ اعتراض‌ها همان کلیدهای ۱ تا ۹ صفحه است.
"""
from __future__ import annotations

import re

from .guide_facts import excerpt, money, sentences


def _line(section, key, title, text, hint=""):
    """یک سطرِ پیش‌فرض."""
    return {"section": section, "key": key, "title": title, "text": text, "hint": hint}


def build(shop: dict, product: dict | None, name: str = "", direction: str = "in") -> list[dict]:
    """همهٔ سطرهای پیش‌فرض برای این فروشگاه، محصول و مشتری."""
    p = product
    store = shop["store"]
    price = money(p["price"], p["currency"]) if p and p["price"] else ""
    compare = money(p["compare"], p["currency"]) if p and p["compare"] else ""
    digital = (p["digital"] if p else shop["digital_shop"])
    who = f" {name}" if name else ""

    hello_in = f"سلام{who + ' عزیز' if name else ''}، {store} هستم؛ بفرمایید."
    hello_out = f"سلام{who}، از {store} تماس می‌گیرم. الان یک دقیقه وقت دارید؟"
    openings = [_line("opening", "in", "وقتی مشتری زنگ زده", hello_in), _line("opening", "out", "وقتی شما زنگ زده‌اید", hello_out)]
    if direction == "out":
        openings.reverse()

    questions = [
        _line("question", "need", "نیاز", "دقیقاً دنبال چه چیزی هستید؟"),
        _line("question", "use", "برای چه کسی", "برای خودتان می‌خواهید یا برای کس دیگری؟"),
        _line("question", "when", "زمان", "تا کِی لازمش دارید؟"),
        _line("question", "count", "تعداد", "چند تا لازم دارید؟"),
    ]

    # ---- گران است
    if compare:
        dear = f"متوجه‌ام. الان {price} است، به‌جای {compare}."
    elif price:
        dear = f"متوجه‌ام. قیمتش {price} است؛ کدام ویژگی برایتان از همه مهم‌تر است؟"
    else:
        dear = "متوجه‌ام. بودجه‌تان حدوداً چقدر است تا مناسب‌ترین را پیشنهاد بدهم؟"
    floor_hint = ""
    if p and p["floor"] and shop["can_discount"]:
        floor_hint = f"اگر تخفیف می‌دهید از {money(p['floor'], p['currency'])} پایین‌تر نروید (به مشتری نگویید)."
    elif p and p["floor"]:
        floor_hint = f"کمترین قیمتِ بی‌ضرر: {money(p['floor'], p['currency'])} (به مشتری نگویید)."
    policy = f"شرطِ تخفیفِ شما: {shop['discount_policy']}" if shop["can_discount"] and shop["discount_policy"] else ""

    # ---- تخفیف
    if compare:
        off = f"بله، همین الان تخفیف خورده: {price} به‌جای {compare}."
        off_hint = floor_hint
    elif shop["can_discount"]:
        off = "چند تا می‌خواهید؟ شرایط تخفیف را همین الان نگاه می‌کنم."
        off_hint = " ".join(x for x in (policy, floor_hint) if x)
    else:
        off = f"قیمتش همین {price} است؛ الان تخفیفی رویش نیست." if price else "الان تخفیف ثبت‌شده‌ای نداریم."
        off_hint = "اگر تخفیف می‌دهید، این جواب را ویرایش کنید."

    # ---- ارسال
    ship = excerpt(p["shipping_info"]) if p and p["shipping_info"] else ""
    ship = ship or excerpt(shop["shipping"])
    ship_hint = ""
    if digital and not ship:
        ship = "این محصول دیجیتال است و پست فیزیکی ندارد."
    elif not ship:
        ship = "زمان دقیقش را بررسی می‌کنم و خبرتان می‌دهم. به کدام شهر بفرستیم؟"
        ship_hint = ("متنِ ارسالِ شما بلند است: " + shop["shipping"]) if shop["shipping"] else "شرایطِ ارسال در تنظیماتِ فروشگاه ثبت نشده."

    # ---- موجودی
    if not p:
        stock = "کدام مدل را می‌خواهید تا موجودی‌اش را نگاه کنم؟"
    elif p["preorder"]:
        stock = "الان به‌صورتِ پیش‌سفارش است. می‌خواهید برایتان ثبت کنم؟"
    elif p["in_stock"]:
        stock = "بله، الان موجود است."
    else:
        stock = "الان تمام شده. می‌خواهید وقتی رسید خبرتان کنم؟"

    # ---- قیمت
    if price:
        short_name = p["name"] if len(p["name"]) <= 60 else "این محصول"
        cost = f"قیمت {short_name} {price} است."
    elif p and p["inquiry"]:
        cost = "قیمتش را استعلام می‌گیرم و خبرتان می‌دهم."
    elif p:
        cost = "قیمت دقیقش را نگاه می‌کنم و می‌گویم."
    else:
        cost = "کدام مدل مدِ نظرتان است تا قیمتِ دقیق را بگویم؟"

    # ---- اصالت و ضمانت
    warranty = next((s for s in sentences(shop["always_say"]) if re.search("ضمانت|گارانتی|اصالت|اصل", s) and len(s) <= 180), "")
    warranty = (warranty + ".") if warranty else ""
    if not warranty and p:
        attr = next(((k, v) for k, v in p["attributes"] if re.search("ضمانت|گارانتی|اصالت", k)), None)
        warranty = f"{attr[0]}: {attr[1]}." if attr else ""
    warranty_hint = "" if warranty else "دربارهٔ ضمانت چیزی ثبت نشده؛ تا مطمئن نیستید قول ندهید."
    warranty = warranty or "اجازه بدهید دقیق بپرسم و بگویم؛ نمی‌خواهم چیزِ نادرستی گفته باشم."

    back = excerpt(shop["returns"])
    back_hint = "" if back else ("متنِ کامل: " + shop["returns"] if shop["returns"] else "شرایطِ پس‌دادن ثبت نشده.")
    back = back or "شرایطِ پس‌دادن را دقیق نگاه می‌کنم و قبل از خرید به شما می‌گویم."

    pay = excerpt(shop["payment"])
    pay_hint = "" if pay else ("متنِ کامل: " + shop["payment"] if shop["payment"] else "روشِ پرداخت در تنظیماتِ فروشگاه ثبت نشده.")
    pay = pay or "روشِ پرداخت را نگاه می‌کنم و دقیق می‌گویم."

    objections = [
        _line("objection", "expensive", "گران است", dear, " ".join(x for x in (floor_hint, policy) if x)),
        _line("objection", "discount", "تخفیف دارد؟", off, off_hint),
        _line("objection", "think", "باید فکر کنم", "حتماً. چه چیزی هنوز برایتان روشن نیست که همین الان بگویم؟"),
        _line("objection", "shipping", "ارسال چقدر طول می‌کشد؟", ship, ship_hint),
        _line("objection", "stock", "موجود است؟", stock),
        _line("objection", "price", "قیمتش چند است؟", cost),
        _line("objection", "genuine", "اصل است؟ ضمانت دارد؟", warranty, warranty_hint),
        _line("objection", "return", "اگر خوشم نیاید؟", back, back_hint),
        _line("objection", "elsewhere", "جای دیگر ارزان‌تر است",
              "حق دارید مقایسه کنید. کدام ویژگی برایتان مهم‌تر است تا دقیق بگویم ما چه داریم؟"),
        _line("objection", "payment", "چطور پرداخت کنم؟", pay, pay_hint),
        _line("objection", "later", "بعداً خبر می‌دهم", "حتماً. کِی دوباره تماس بگیرم که وقت داشته باشید؟"),
        _line("objection", "send", "اطلاعاتش را بفرستید", "حتماً. در کدام پیام‌رسان روی همین شماره بفرستم؟"),
        _line("objection", "noneed", "لازم ندارم", "کاملاً متوجه‌ام. ممنون از وقتتان؛ اگر لازم شد در خدمتیم."),
    ]

    closing = [
        _line("closing", "order", "ثبتِ سفارش", "پس همین را برایتان ثبت کنم؟"),
        _line("closing", "count", "انتخاب", "یکی می‌خواهید یا بیشتر؟"),
        _line("closing", "address", "گرفتنِ اطلاعات",
              "اگر موافقید، اطلاعاتتان را بفرمایید تا سفارش را ثبت کنم." if digital
              else "اگر موافقید، نشانی‌تان را بفرمایید تا سفارش را ثبت کنم."),
    ]
    nexts = [
        _line("next", "summary", "فرستادنِ خلاصه", "خلاصه‌اش را روی همین شماره برایتان می‌فرستم."),
        _line("next", "callback", "تماسِ دوباره", "چه روزی و چه ساعتی دوباره تماس بگیرم؟"),
        _line("next", "bye", "خداحافظی", "ممنون از وقتتان؛ روزِ خوبی داشته باشید."),
    ]

    benefits = []
    if p:
        items = [f"{k}: {v}" for k, v in p["attributes"][:4]]
        if p["short"]:
            items.insert(0, p["short"])
        benefits = [_line("benefit", "main", "خوبی‌های " + p["name"], "\n".join(items[:4]),
                          "" if items else "برای این محصول ویژگی ثبت نشده؛ از صفحهٔ محصول اضافه کنید.")]
    return openings + questions + benefits + objections + closing + nexts
