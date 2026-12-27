"""دستورِ فارسیِ صاحبِ فروشگاه ⇒ متنِ روی طرح (تیتر، متنِ دوم، دکمه)، بی هوشِ مصنوعی.

چرا: «کمکِ هوش مصنوعی» در طراحِ عکس پیش‌فرض خاموش است (تصمیمِ مالک). با دستورِ «بنرِ چغر برای مربی‌ها؛ برنامهٔ تمرین و غذا در کمتر از یک دقیقه، دعوت به
ثبت‌نام» هر سه پیشنهاد بی‌نوشته و عینِ هم بود (طراحیِ ۷۳، ۱۴۰۵/۱۰/۰۵) و «دعوت به استعلامِ قیمت» یک برچسبِ «قیمت را وارد کنید» روی بنر می‌گذاشت (۷۲).

روش: دستور تکه‌تکه می‌شود؛ تکه‌ای که به طراح می‌گوید چه کند («تیترِ کوتاه»، «زمینهٔ تیره بگذار») هرگز روی طرح چاپ نمی‌شود، تکه‌ای که حرفِ خودِ آگهی است
تیتر می‌شود و آنچه پس از «برای …» آمده موضوع یا مخاطب است. شک ⇒ چاپ نمی‌شود: بنرِ بی‌تیتر را مشتری خودش پر می‌کند، دستورِ چاپ‌شده آبرو می‌برد.

فراخوان: `designer.recipes.parse_prompt`. آزمون: `photoedit.tests_designer_ask`.
"""
from __future__ import annotations

import re

#: تکهٔ دستور: «.» و «،»ِ میانِ دو رقم جداکننده نیست (۱٫۵ یا ۴۵۰،۰۰۰)
_SPLIT = re.compile(r"[؛;\n!؟?]+|(?<!\d)[.،,]+|[.،,]+(?!\d)")
_KIND = r"(?:بنر|پوستر|استوری|پست|تبلیغ|آگهی|طرح|کاور|عکس|تصویر|کارت|بروشور|تراکت|ریلز)"
_KIND_START = re.compile(rf"^(?:لطفا |یک |یه |برای من )*(?:طراحی |ساخت )?{_KIND}(?:ی)?\b")
#: آنچه کنارِ «بنر» و «پوستر» می‌آید و موضوع نیست
_KIND_ADJ = re.compile(rf"\b(?:{_KIND}|تبلیغاتی|تبلیغ|اینستاگرامی|اینستاگرام|تلگرام|حرفه ای|زیبا|ساده|شیک|لوکس|جذاب|مدرن|مینیمال|عمودی|افقی|مربع|مربعی|یک|یه|لطفا|طراحی|ساخت)\b")
#: تکه‌ای که با طراح حرف می‌زند، نه با مشتری
_ORDER = re.compile(
    r"\b(?:تیتر|عنوان|زیرنویس|متن|نوشته|فونت|قلم|رنگ|رنگی|زمینه|پس زمینه|پشت زمینه|لوگو|دکمه|حاشیه|قالب|سایه|نور|کنتراست|گوشه|وسط|بالا|پایین|چیدمان|سبک|حال وهوا|"
    r"بساز|بسازید|بساز ید|بگذار|بگذارید|بذار|بذارید|بنویس|بنویسید|باشد|باشه|بزن|بزنید|میخوام|می خوام|می خواهم|میخواهم|طراحی|دعوت به|دعوت برای|فراخوان)\b"
    r"|\b(?:کن|بشه|بشود|نباشد|نباشه)$|^(?:شیک|ساده|لوکس|مدرن|مینیمال|شاد|حرفه ای|تمیز)(?: و \S+)*$")
_MONEY = re.compile(r"(?:٪|%|درصد|تومان|تومن|ریال|تخفیف|حراج|\bقیمت)")
_PEOPLE = re.compile(r"\b(?:مربی|ورزشکار|باشگاه|شاگرد|مادر|پدر|خانم|آقا|بانو|کودک|بچه|نوجوان|جوان|دانشجو|دانش آموز|کشاورز|باغدار|گلخانه دار|پیمانکار|مهندس|همکار|مشتری|فروشنده|"
                     r"فروشگاه|شرکت|کارمند|کارگر|مبتدی|حرفه ای)")
_FOR = re.compile(r"\b(?:برای|درباره|در مورد|از)\s+(.+)$")
_TAIL = re.compile(r"\s+(?:با|که|بدون|به همراه|همراه|تا|در ابعاد|در قالب)\s.*$")
#: دکمه: دعوتی که خودِ دستور گفته؛ «استعلام» اول، چون «دعوت به استعلامِ قیمت برای خرید» هم استعلام است
_CTA = (("استعلام", "استعلام قیمت"), ("امتحان رایگان", "رایگان امتحان کنید"), ("رایگان امتحان", "رایگان امتحان کنید"), ("دعوت به امتحان", "همین امروز امتحان کنید"),
        ("امتحان کن", "همین امروز امتحان کنید"), ("ثبت نام", "ثبت‌نام کنید"), ("مشاوره", "مشاوره بگیرید"), ("نوبت", "نوبت بگیرید"), ("رزرو", "رزرو کنید"),
        ("سفارش", "همین حالا سفارش دهید"), ("بخر", "همین حالا بخرید"), ("خرید", "همین حالا بخرید"), ("تماس", "تماس بگیرید"), ("زنگ", "تماس بگیرید"),
        ("دایرکت", "پیام بدهید"), ("پیام بد", "پیام بدهید"), ("عضو", "عضو شوید"), ("نصب", "نصب کنید"), ("دانلود", "دانلود کنید"), ("ببین", "ببینید"))
#: «تخفیفِ ۲۰ درصدیِ شیرِ انشعاب برای باغدارها» ⇒ چیزی که ارزان شده
_OFF = re.compile(r"(?:تخفیف|حراج|فروش ویژه)\s*(?:ویژه\s*)?(?:تا\s*)?(?:[\d۰-۹]{1,3}\s*(?:درصدی|درصد|٪|%)\s*)?(?:روی|برای)?\s*(.*)$")
#: جملهٔ خبریِ بی‌موضوع؛ برچسبِ «جدید» خودش همین را می‌گوید
_GENERIC = re.compile(r"^(?:رونمایی|معرفی)(?: از)?(?: یک| این)?(?: (?:محصول|کالا|کالای|خدمت|سرویس))?(?: (?:تازه|جدید))?(?: ما| مان)?$")
HEADLINE_MAX = 46
SUBLINE_MAX = 70


def flat(text: str) -> str:
    """متن برای «سنجیدن»: نیم‌فاصله ⇒ فاصله، اعراب و همزهٔ اضافه حذف، ي/ك فارسی. ورودی/خروجی: متن (برای چاپ نیست)."""
    t = str(text or "").replace("\u200c", " ").replace("ي", "ی").replace("ك", "ک").replace("هٔ", "ه").replace("ۀ", "ه")
    return re.sub(r"\s+", " ", re.sub(r"[\u064b-\u0652\u0654]", "", t)).strip()


def printed(text: str) -> str:
    """متن برای چاپ روی طرح: کسرهٔ اضافه (که در دستور نوشته شده) برداشته می‌شود، نیم‌فاصله می‌ماند. ورودی/خروجی: متن."""
    return re.sub(r"\s+", " ", str(text or "").replace("\u0650", "")).strip(" -–—:،؛«»\"")


def call_to_action(prompt: str) -> str:
    """دکمه‌ای که دستور خواسته («دعوت به ثبت‌نام» ⇒ «ثبت‌نام کنید»)؛ نبود ⇒ «»."""
    t = flat(prompt)
    return next((label for word, label in _CTA if word in t), "")


def _kind_topic(clause: str) -> tuple[str, bool]:
    """«بنرِ اینستاگرام برای شیرِ انشعاب» ⇒ («شیر انشعاب»، False)؛ «… برای مربی‌ها» ⇒ («مربی‌ها»، True = مخاطب). نبود ⇒ («»، False)."""
    said = printed(clause)
    m = _FOR.search(said)
    topic = m.group(1) if m else re.sub(r"\s+", " ", _KIND_ADJ.sub(" ", said.replace("\u200c", " "))).strip()
    topic = printed(_TAIL.sub("", topic))
    if not topic or len(topic) > HEADLINE_MAX or (not m and len(topic.split()) < 2) or _MONEY.search(flat(topic)) or _ORDER.search(flat(topic)):
        return "", False
    return topic, bool(m and _PEOPLE.search(flat(topic)))


def _on_sale(clause: str) -> tuple[str, str]:
    """تکهٔ تخفیف ⇒ (چیزی که ارزان شده، مخاطب)؛ نبود ⇒ («»، «»)."""
    m = _OFF.search(printed(clause))
    rest = printed(m.group(1)) if m else ""
    who = re.search(r"\bبرای\s+(.+)$", rest)
    audience = printed(_TAIL.sub("", who.group(1))) if who and _PEOPLE.search(flat(who.group(1))) else ""
    what = printed(_TAIL.sub("", rest[:who.start()] if who else rest))
    if _PEOPLE.search(flat(what)) and not audience:
        what, audience = "", what
    return (what if len(what) <= 30 and not _ORDER.search(flat(what)) and not re.search(r"[\d۰-۹]", what) else ""), audience


def read(prompt: str) -> dict:
    """دستور ⇒ {headline?, subline?, cta?}؛ فقط آنچه می‌شود روی طرح چاپ کرد. ورودی: متنِ دستور؛ خروجی: dict (کلیدِ نیامده یعنی چیزی نبود)."""
    topic, audience, said, sale = "", "", [], False
    cta = call_to_action(prompt)
    for raw in _SPLIT.split(str(prompt or "")):
        clause = printed(raw)
        test = flat(clause)
        if not test:
            continue
        if _KIND_START.search(test):
            found, people = _kind_topic(clause)
            if people:
                audience = audience or found
            else:
                topic = topic or found
            continue
        clause = printed(re.sub(r"^و\s+", "", clause))
        if re.search(r"تخفیف|حراج", test) and not topic:
            what, people = _on_sale(clause)
            topic, audience, sale = (f"تخفیف {what}" if what else ""), audience or people, True
            continue
        if _GENERIC.match(test) or (cta and len(test.split()) <= 4 and any(w in test for w, label in _CTA if label == cta)):
            continue
        if _ORDER.search(test) or _MONEY.search(test) or len(test.split()) < 3 or len(clause) > SUBLINE_MAX:
            continue
        said.append(clause)
    out: dict = {}
    if said and len(said[0]) <= HEADLINE_MAX:
        out["headline"] = said.pop(0)
    elif topic:
        out["headline"], topic = topic, ""
    elif sale and audience:                             # «تخفیفِ ۳۰ درصدی برای مربی‌ها»: مخاطب خودش خبرِ اصلی است
        out["headline"], audience = f"تخفیف ویژهٔ {audience}", ""
    if out.get("headline"):
        second = topic or (said[0] if said else "") or (f"ویژهٔ {audience}" if audience else "")
        if second:
            out["subline"] = second
    if cta:
        out["cta"] = cta
    return out
