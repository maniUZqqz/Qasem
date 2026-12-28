"""وارسیِ یک جوابِ تماس با واقعیت‌های فروشگاه، پیش از آنکه جلوی چشمِ فروشنده بیاید.

`problems(text, shop, product)` فهرستِ ایرادها را می‌دهد (خالی = قابلِ گفتن). رد می‌شود: عددی که در دادهٔ فروشگاه نیست، مبلغی که
قیمتِ ثبت‌شده نیست یا زیرِ کفِ قیمت است، تخفیف/هدیه/ضمانت/قولِ زمان که فروشگاه ننوشته، ادعای درمانی یا مالی، فشارِ ساختگی
(«فقط امروز»)، جملهٔ بلندتر از دو جمله و عبارت‌های «هرگز نگو». سخت‌گیر است: جوابِ ردشده جایش را به جملهٔ پیش‌فرض می‌دهد.
"""
from __future__ import annotations

import re

from apps.common.fatext import normalize

from .guide_facts import MAX_SPOKEN, sentences
from .phone import ascii_digits

_NUMBER = re.compile(r"\d+(?:[,٬.]\d+)*")
_SCALE = {"هزار": 1_000, "میلیون": 1_000_000, "ملیون": 1_000_000, "میلیارد": 1_000_000_000}
_WORD_NUMBER = (r"(?:یک|دو|سه|چهار|پنج|شش|هفت|هشت|نه|ده|یازده|دوازده|پانزده|بیست|سی|چهل|پنجاه|شصت|هفتاد|هشتاد|نود|صد|دویست|"
                r"سیصد|پانصد|هزار|میلیون|نیم|چند صد)")
_WORD_CLAIM = re.compile(rf"(?<!\w){_WORD_NUMBER}\s*(?:و\s*{_WORD_NUMBER}\s*)?"
                         r"(?:تومان|تومن|ریال|درصد|روزه?|ساعته?|ماهه?|ساله?|هفته)(?!\w)")
_NEGATED = re.compile(r"(نداریم|ندارد|نداره|نیست|نمی‌?شود|نمی‌?دهیم)")

#: (الگو، پیام). این‌ها فقط وقتی مجازند که خودِ فروشگاه همان واژه را نوشته باشد
_NEEDS_SHOP_TEXT = [
    (r"ضمانت|گارانتی|وارانتی", "ضمانت"), (r"تضمین", "تضمین"), (r"تعویض", "تعویض"), (r"مرجوع|پس می‌?گیریم|بازگشت وجه|پول(?:تان)? را پس", "پس‌گرفتن"),
    (r"رایگان|مجانی", "رایگان بودن"), (r"اشانتیون|هدیه می‌?دهیم|هدیه دارد|همراه(?:ش)? هدیه", "هدیه"),
    (r"همین امروز|همان روز|همان‌روز|فردا|امشب|فوری|۲۴ ساعت", "قولِ زمان"), (r"قسط|اقساط|چک", "فروشِ قسطی"),
    (r"اورجینال|اصلِ? است|اصالت", "اصل بودن"),
]
#: هرگز، حتی اگر فروشگاه نوشته باشد
_NEVER = [
    (r"درمان|شفا|بیماری|لاغر|چربی.?سوز|بدون عارضه|عوارض ندارد|پزشک", "ادعای درمانی"),
    (r"سرمایه.?گذاری|سود می‌?کنید|درآمد|گران(?:‌| )?تر? می‌?شود|قیمت(?:ش)? بالا می‌?رود", "ادعای مالی"),
    (r"فقط امروز|فقط تا|آخرین (?:عدد|موجودی|فرصت)|دارد تمام می‌?شود|رو به اتمام|عجله کنید", "فشارِ ساختگی"),
    (r"صددرصد|۱۰۰ ?درصد|100 ?درصد|بهترینِ? بازار|ارزان‌?ترینِ? بازار|تضمینی", "ادعای اثبات‌نشده"),
    (r"بهای تمام|کفِ? قیمت|سودِ? ما|برای خودمان .{0,12}افتاده", "گفتنِ عددِ داخلی به مشتری"),
    (r"https?://|www\.", "نشانیِ اینترنتی"),
]


def numbers_in(text: str) -> list[tuple[int | float, bool]]:
    """عددهای متن (رقمِ فارسی/لاتین، با «هزار/میلیون» ِ پشتش) به‌صورتِ (مقدار، آیا مبلغ است)."""
    t = ascii_digits(str(text or "")).replace("٬", ",")
    out = []
    for m in _NUMBER.finditer(t):
        raw = m.group(0).replace(",", "")
        try:
            value = float(raw)
        except ValueError:                       # «۱.۲.۳»
            value = float(raw.replace(".", ""))
        rest = t[m.end():].lstrip()
        word = next((w for w in _SCALE if rest.startswith(w)), "")
        if word:
            value *= _SCALE[word]
            rest = rest[len(word):].lstrip()
        is_money = bool(word) or rest.startswith(("تومان", "تومن", "ریال"))
        out.append((int(value) if value == int(value) else value, is_money))
    return out


def _prices(product: dict | None) -> set:
    """مبلغ‌هایی که می‌شود به مشتری گفت: قیمت، قیمتِ قبلی، قیمتِ تنوع‌ها و اختلافِ دو قیمت."""
    if not product:
        return set()
    out = {product["price"], product["compare"]} | {v["price"] for v in product["variants"]}
    if product["price"] and product["compare"]:
        out.add(product["compare"] - product["price"])
    return {x for x in out if x}


def problems(text: str, shop: dict, product: dict | None = None, *, max_sentences: int = 2) -> list[str]:
    """ایرادهای یک جواب (به فارسی)؛ فهرستِ خالی یعنی می‌شود گفت."""
    from .guide_facts import shop_text

    text = str(text or "").strip()
    if not text:
        return ["متن خالی است"]
    out = []
    if len(sentences(text)) > max_sentences or len(text) > MAX_SPOKEN + 40:
        out.append("بلندتر از دو جملهٔ کوتاه است")
    clean = normalize(text)
    known = normalize(shop_text(shop, product))
    known_numbers = {n for n, _ in numbers_in(known)}
    prices = _prices(product)
    money_known = prices | {n for n, is_money in numbers_in(known) if is_money}
    floor = product.get("floor") if product else None
    for value, is_money in numbers_in(clean):
        if is_money:
            if value not in money_known:
                out.append("مبلغی آمده که در دادهٔ فروشگاه نیست")
            elif floor and value < floor and value in prices and value == product.get("price"):
                out.append("قیمت زیرِ کمترین قیمتِ بی‌ضرر است")
            elif floor and value < floor and value not in prices:
                out.append("مبلغ زیرِ کمترین قیمتِ بی‌ضرر است")
        elif value not in known_numbers and value not in prices:
            out.append("عددی آمده که در دادهٔ فروشگاه نیست")
    for m in _WORD_CLAIM.finditer(clean):
        # «۸۵۰ هزار تومان» عدد است، نه مقدارِ حرفی (بالا سنجیده شد)
        if ascii_digits(clean[:m.start()].rstrip())[-1:].isdigit():
            continue
        if m.group(0) not in known:
            out.append("مقدارِ نوشته‌شده با حروف در دادهٔ فروشگاه نیست")
    if re.search(r"تخفیف|آف(?!\w)", clean) and not (product and product.get("compare")) and not _NEGATED.search(clean) \
            and not re.search(r"تخفیف", known) and not re.search(r"(شرایط|درباره).{0,12}تخفیف", clean):
        out.append("تخفیفی که فروشگاه ثبت نکرده")
    for pattern, label in _NEEDS_SHOP_TEXT:
        hit = re.search(normalize(pattern), clean)
        if hit and not re.search(normalize(pattern), known):
            out.append(f"قول یا ادعای «{label}» که فروشگاه ننوشته")
    for pattern, label in _NEVER:
        if re.search(normalize(pattern), clean):
            out.append(label)
    if product and not product["in_stock"] and re.search(r"(?<!نا)موجود (?:است|داریم|هست)", clean):
        out.append("محصول ناموجود است")
    for phrase in shop.get("never_say", []):
        if normalize(phrase) and normalize(phrase) in clean:
            out.append("عبارتی که گفته‌اید هرگز گفته نشود")
    return list(dict.fromkeys(out))
