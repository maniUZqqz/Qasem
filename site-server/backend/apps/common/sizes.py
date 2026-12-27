"""اندازه‌هایی که در متنِ تبلیغ نوشته می‌شود («۱ ۱/۲ اینچ»، «۱۱۰ میلی‌متر»، «۳۰٪ صرفه‌جویی») با دادهٔ کالا سنجیده می‌شود.

چرا (۱۴۰۵/۱۰/۰۶، پوسترِ واقعیِ اباوان): آبپاشی که ورودی‌اش «۱ ۱/۲ اینچ» است روی پوستر و در متنِ گوینده «ورودی ۱/۲ اینچ» شد. سنجشِ قدیم عدد را
زیررشته می‌دید و «1/2» داخلِ «1 1/2» پیدا می‌شد. مشتری با اندازهٔ غلط قطعهٔ غلط می‌خرد.

* `wrong_size(text, known)`: نخستین اندازهٔ متن که در دانسته‌ها نیست؛ هیچ ⇒ «». معیار مقدار است، نه نوشتار («1.5» = «1 1/2» = «21/2»ِ جدولِ سایت یعنی ۲٫۵).
* `true_sizes(text, known)`: کسری که عددِ صحیحش جا افتاده کامل می‌شود («۱/۲ اینچ» ⇒ «۱ ۱/۲ اینچ») وقتی دانسته‌ها فقط یک امکان دارند؛ زمان هم (`true_time`).
* `true_word(text, known)`: «برنامه‌نویسی» ⇒ «نوشتنِ برنامه» برای برنامهٔ ورزشی و غذایی.
* `true_time(text, known)`: «در عرضِ چند ثانیه» ⇒ زمانی که خودِ کالا گفته («در کمتر از یک دقیقه»).

استفاده: `apps.content.poster_copy` (پوستر، تبلیغِ فیلم‌برداری، موشن)، `apps.content.caption_rules` (کپشن). `known` همیشه خروجیِ `fatext.normalize` است.
آزمون: `apps.common.tests_sizes`.
"""
from __future__ import annotations

import re

from .fatext import en_digits, fa_digits, normalize

#: عدد: «2 1/2»، «1/2»، «1.5»، «63»؛ «1405/10/05» و «24/7» عددِ اندازه نیست
_NUMBER = re.compile(r"(?<![\d/.])(?:(?:(\d{1,2}) )?([1-9])/(2|4|8|16)|(\d+(?:[.٫]\d+)?))(?![\d/]|\.\d)")
#: جدولِ سایت «2 1/2» را «21/2» می‌نویسد
_GLUED = re.compile(r"(?<![\d/.])(\d)(1/2|1/4|3/4)(?!\d)")
_UNIT = re.compile(r"^ ?(?:میلی ?متر|سانتی ?متر|اینچ|اتمسفر|وات|ولت|mm\b|cm\b|inch|in\b|\")")
_SIZED = re.compile(r"\d ?(?:میلی ?متر|سانتی ?متر|اینچ|mm\b|cm\b|inch|in\b|\")|\((?:mm|cm|in|inch)\)|[1-9]/(?:2|4|8|16)(?!\d)")
_INCH = re.compile(r"اینچ|\bin\b|\binch|\"")
#: درصدی که ادعای نتیجه است؛ «با ۷۰ درصدِ توان تمرین کنید» توصیه است و سنجیده نمی‌شود
_PERCENT = re.compile(r"(\d+(?:\.\d+)?) ?(?:%|درصد)")
_RESULT = re.compile(r"تخفیف|افزایش|کاهش|صرفه|بیشتر|کمتر|رضایت|رشد|سریع|ارزان")


def _value(m) -> float:
    """مقدارِ یک تطبیقِ `_NUMBER`."""
    if m.group(4):
        return float(m.group(4).replace("٫", "."))
    return round(int(m.group(1) or 0) + int(m.group(2)) / int(m.group(3)), 4)


def values(known: str) -> set[float]:
    """همهٔ عددهای دانسته‌ها به شکلِ مقدار. ورودی: متنِ normalize شده؛ خروجی: set[float]."""
    out = {_value(m) for m in _NUMBER.finditer(known)}
    for m in _GLUED.finditer(known):
        a, b = m.group(2).split("/")
        out.add(round(int(m.group(1)) + int(a) / int(b), 4))
    return out


def wrong_size(text: str, known: str) -> str:
    """نخستین اندازهٔ متن که در دانسته‌ها نیست؛ هیچ ⇒ «». ورودی: متن، دانسته‌ها (normalize)؛ خروجی: str.

    کسرها و عددهای یکادار فقط برای کالایی سنجیده می‌شوند که خودش اندازه دارد؛ «پاها را ۲۰ سانتی‌متر باز کنید» در آموزشِ تمرین ادعای کالا نیست."""
    plain, have = normalize(text or ""), None
    for m in _PERCENT.finditer(plain):
        if _RESULT.search(plain[max(0, m.start() - 25): m.end() + 25]):
            have = values(known) if have is None else have
            if float(m.group(1)) not in have:
                return m.group(0)
    if not _SIZED.search(known):
        return ""
    have = values(known) if have is None else have
    inches = bool(_INCH.search(plain) or _INCH.search(known))
    for m in _NUMBER.finditer(plain):
        fraction = m.group(2) and inches
        if (fraction or _UNIT.search(plain[m.end():])) and _value(m) not in have:
            return m.group(0)
    return ""


_BARE = re.compile(r"(?<![\d۰-۹/.])(?<![\d۰-۹][ \u200c\u00a0])([1-9۱-۹])\s?/\s?(16|۱۶|[248۲۴۸])(?![\d۰-۹/])")


_FEW_SECONDS = re.compile(r"(?:در|طیِ?|ظرفِ?)\s+(?:(?:عرضِ?|مدتِ?|کمتر از)\s+)?(?:فقط\s+)?چند\s+(?:ثانیه|لحظه)(?![آ-ی])")
_OWN_TIME = re.compile(r"کمتر از (?:یک|دو|سه|پنج|ده|\d{1,2}) (?:ثانیه|دقیقه|ساعت|روز)(?![آ-ی])")


def true_time(text: str, known: str) -> str:
    """«در عرض چند ثانیه» برای کالایی که خودش «کمتر از یک دقیقه» گفته، ادعای نادرست است و همان زمان جایش می‌نشیند (تبلیغِ برنامهٔ چغر، ۱۴۰۵/۱۰/۰۶).

    ورودی: متنِ نمایشی، دانسته‌ها (normalize)؛ خروجی: متن (کالایی که زمانی نگفته یا خودش «چند ثانیه» گفته ⇒ همان)."""
    own = _OWN_TIME.search(known or "")
    if not text or own is None or _FEW_SECONDS.search(known):
        return text
    return _FEW_SECONDS.sub("در " + fa_digits(own.group(0)), text)


_CODING = re.compile(r"برنامه[ \u200c]?نویسیِ?(?![آ-ی])")
_WORKOUT_PLAN = re.compile(r"برنامه(?: ?های)? (?:\S+ ){0,2}(?:ورزشی|تمرین|تمرینی|غذایی|رژیم)")


def true_word(text: str, known: str) -> str:
    """«برنامه‌نویسی» برای کالایی که برنامهٔ ورزشی یا غذایی می‌سازد یعنی کدنویسی؛ «نوشتنِ برنامه» جایش می‌نشیند (فیلم‌نامهٔ ۳۹ چغر، ۱۴۰۵/۱۰/۰۶).

    ورودی: متنِ نمایشی، دانسته‌ها (normalize)؛ خروجی: متن (فروشگاهِ نرم‌افزار یا آموزشِ کدنویسی ⇒ همان)."""
    if not text or not _WORKOUT_PLAN.search(known or "") or re.search(r"برنامه ?نویس|کد ?نویسی", known):
        return text
    return _CODING.sub(lambda m: "برنامه‌نوشتنِ" if m.group(0).endswith("ِ") else "نوشتنِ برنامه", text)


def true_sizes(text: str, known: str) -> str:
    """کسرِ بی عددِ صحیح را کامل می‌کند. ورودی: متنِ نمایشی، دانسته‌ها (normalize)؛ خروجی: متن (بی نیاز ⇒ همان).

    «ورودی ۱/۲ اینچ» با دانستهٔ «ورودی 1 1/2 اینچ» ⇒ «ورودی ۱ ۱/۲ اینچ». اگر «1/2» خودش هم در دانسته‌ها هست یا چند امکان («1 1/2»، «2 1/2») هست دست نمی‌خورد."""
    text = true_word(true_time(text, known), known)
    if not text or "/" not in text:
        return text
    have = values(known)

    def one(m) -> str:
        part = round(int(en_digits(m.group(1))) / int(en_digits(m.group(2))), 4)
        wholes = sorted({int(v) for v in have if v > 1 and abs(v - int(v) - part) < 1e-3})
        if part in have or len(wholes) != 1:
            return m.group(0)
        whole = str(wholes[0])
        if m.group(1) in "۱۲۳۴۵۶۷۸۹":
            whole = whole.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
        return f"{whole} {m.group(0)}"

    return _BARE.sub(one, text)
