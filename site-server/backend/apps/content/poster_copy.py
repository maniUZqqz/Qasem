"""متن و امضای پوستر: تیتری که رهگذر را نگه می‌دارد و فقط چیزی را می‌گوید که در دادهٔ محصول هست.

چرا (۱۴۰۵/۱۰/۰۵، پوسترهای واقعیِ چغر و اباوان): کارگردانِ تصویر در یک جواب هم صحنه را می‌نوشت هم تیتر را؛ نتیجه یا فقط نامِ محصول بود
(«توسعه فردی، بدن‌سازی») یا ادعایی که در داده نبود («آبیاری هوشمند، برداشت فراوان» برای آبپاشِ مکانیکی). هیچ‌کدام چاپ‌کردنی نیست.

راه: یک پرسشِ جدا و کوتاه از مدل (`lines`) با دانسته‌های محصول، پنج پیشنهاد، و سنجشِ هر پیشنهاد با کد (`problems`)؛ اولین پیشنهادِ بی‌ایراد می‌ماند.
هیچ‌کدام خوب نبود ⇒ تیترِ خودِ کارگردان اگر بی‌ایراد است، وگرنه نامِ محصول با مشخصاتِ واقعی‌اش. `signature` لوگو، نام، سایت و تلفنِ فروشگاه را می‌دهد.

فراخوان: `apps.content.tasks.generate_image_task`. رسم: `services.imaging.text_overlay.add_poster_text`. آزمون‌ها: `apps.content.tests_poster_copy`.
"""
from __future__ import annotations

import logging
import re

from apps.common import sizes
from apps.common.fatext import normalize

logger = logging.getLogger(__name__)

PROMPT_ID = "poster_copy"
#: 3: کالایی که داده‌اش فقط سایز و کد است هم تیترِ گویا می‌گیرد (کارِ کالا در زمین)، نه «انتخابِ مدلِ مناسب» (پوسترِ ۴۶ اباوان)
#: 4: «حتی …» باید شرطِ سخت را بگوید (پوسترِ ۶۰ اباوان نوشت «پاشش نرم، حتی با بادِ کم»؛ مزیتِ کالا کار کردن در بادِ شدید است)
#: 5: پوسترِ خبری تیترِ واقعیِ منبع را دارد (`news_lines`)؛ «راهی به …» کلیشه است
#: 6: سفارشِ مالک («سه حرکتِ کششی بعد از تمرین») موضوعِ پوستر است، نه فقط توضیحِ تصویر (پوسترِ ۷۷ چغر نوشته بود «تمرینت رو هدفمند کن»)
PROMPT_VERSION = "6"
MAX_HEAD, MAX_SUB = 34, 78                    # نویسه؛ بلندتر از این روی پوستر ریز می‌شود

#: ادعاهایی که فقط وقتی مجازند که همان واژه در دادهٔ محصول آمده باشد (به شکلِ `normalize`: بی‌نیم‌فاصله و بی‌کسره).
#: نگاه‌به‌جلوها برای توصیهٔ درست است: «۱۰ دقیقه پیاده‌روی» با «دقیق» یکی گرفته می‌شد و موشنِ ۹۷ چغر از نکته خالی ماند؛ «تمرینِ مقاومتی»، «شکم را محکم نگه دارید» هم ادعا نیست
CLAIMS = tuple(re.compile(p) for p in (
    r"هوشمند", r"خودکار|اتوماتیک", r"تضمین|ضمانت|گارانتی", r"رایگان|مجانی", r"ارزان|مقرون|اقتصادی|قیمت مناسب", r"بهترین|برترین|اولین(?! (?:قدم|گام|ست|تمرین|جلسه|کار|روز|هفته|حرکت|بار|وعده|نوبت))|تنها ترین|شماره یک",
    r"بی ?نظیر|بی ?رقیب|فوق ?العاده|شگفت|معجزه|استثنایی", r"صد ?در ?صد|100 ?%|۱۰۰", r"ضد ?زنگ|ضد ?آب|ضد ?ضربه", r"دوام|ماندگار|مقاوم(?!تی)|مستحکم|محکم(?! (?:نگه|بگیر|ببند|کن|شو))",
    r"فراوان|پربار|چند ?برابر|دو ?برابر|بیشترین", r"استاندارد", r"تخفیف|حراج|جشنواره", r"اورجینال|اصیل", r"ارگانیک", r"درمان|لاغری|(?:بدن|اندام) ?(?:ایده ?ال|رویایی)|چربی ?سوز|کاهش وزن|عضله ?سازی سریع",
    r"(?<!روی )(?<!دوی )(?<!قدم )(?<!رفتن )سریع|فوری|لحظه ای", r"صادرات", r"(?:نصب|کاربرد|استفاده) (?:آسان|راحت|ساده)", r"کیفیت(?! (?:خواب|تمرین|حرکت|زندگی))", r"دقیق(?!ه)|دقت(?! (?:کن|داشته))", r"دردسر", r"(?:مطمین|مطمئن)(?! (?:شو|باش))|اطمینان(?! حاصل)|خیالم? راحت", r"نشتی?\b",
    # همان قاعدهٔ کپشن: ابزار جای مربی و پزشک را نمی‌گیرد (`caption_rules._HARD_CLAIMS`)
    r"(?:نیاز|احتیاج)ی? به (?:مربی|متخصص|پزشک|دکتر|کارشناس|وکیل)[^.،!]{0,25}(?:ندار|نیست|نخواه)|(?:بدون|بی) (?:نیاز به )?(?:مربی|پزشک|دکتر|متخصص)(?!\w)|جایگزین (?:مربی|پزشک|دکتر|متخصص)"))
#: حرفِ کلیشه‌ای که هیچ خریداری را نگه نمی‌دارد
CLICHE = re.compile(r"انتخاب (?:مدل|سایز|قطر|درست|مناسب|هوشمندانه|حرفه ?ای)|(?:مدل|سایز|قطر|ابعاد|گزینه)(?:ی)? (?:دلخواه|مناسب)|بهترین نسخه|نسخه (?:ی )?(?:بهتر|بهترین)|هدف ?ها\w*(?: (?:رو|را))? محقق|ر[وؤ]یا(?: ?ها)? ?ی?(?:ت|تان|تون)\b|ر[وؤ]یا(?: ?ها)? ?ی (?:شما|تو|خود)\b|به اوج|کلید موفقیت|راز موفقیت|مسیر موفقیت|راه موفقیت|برای موفقیت|همراه شما(?:ست|یم)?\b|همراه ما\b|با ما\b|تجربه ای متفاوت|تجربه متفاوت|آینده ای روشن|دنیای|راهی (?:به|برای|به سوی)|انتخابی مطمین|انتخابی مطمئن|حرفه ای ها")
#: پرسشِ واقعی واژهٔ پرسشی یا فعلِ خطاب به خواننده دارد؛ «آبپاشی نرم، بدون لرزش؟» و «باد، پاشش را مختل نمی‌کند؟» پرسش نیستند و علامتشان برداشته می‌شود
_QUESTION = re.compile(r"\b(?:آیا|چرا|چطور|چگونه|چی|چه|کی|کجا|چند|کدام|کو|خسته ای|خسته اید|آماده ای|آماده اید|وقتش|ن?می\w*(?:ی|ید|ین)|ن?دار(?:ی|ید|ین)|هست(?:ی|ید|ین))\b")
#: مزیتِ وارونه: سختیِ «کم» که مزیت نیست («حتی با بادِ کم»). «حتی در فشارِ کم» درست است، چون فشارِ کم خودش سختی است
WEAK_EVEN = re.compile(r"حتی (?:با|در|زیر|توی) ?(?:باد|باران|گرما|سرما|آفتاب|گرد ?و ?غبار|شیب|ضربه|یخبندان)\w* ?(?:ی |های )?(?:کم|ملایم|ضعیف|اندک|سبک|آرام)")
#: بندی از سفارش که از ظاهر می‌گوید (رنگ، نور، زمینه، چیدمان) موضوعِ پوستر نیست
_LOOK = re.compile(r"\bنما(?:ی|یی)?\b|تیتر|زیر ?خط|زمینه|رنگ|عکس|تصویر|کادر|\bنور|سبک|پوستر|استودیو|مینیمال|لوگو|فونت|چیدمان|\bطرح|\bقاب|گوشه|روی میز|فضای|واقع ?گرا|بنویس|نوشته|بدون|\bبی ")
#: متنی که مالک خودش برای پوستر داده: «تیتر: «جمعه‌ها هم بازیم»»، «رویش بنویس "تخفیفِ یلدا"»
_EXACT = re.compile(r"(?:تیتر|عنوان|متن|نوشته|بنویس)[\w\u064B-\u0652\u200c]*(?:[\s:=-]+(?:روی|رو|آن|پوستر|این|باشد|شود|را|که|هم)[\u0650]?)*[\s:=-]*[«\"“]([^»\"”\n]{2,60})[»\"”]")
#: واژه‌هایی که بودنشان در تیتر نشان نمی‌دهد حرف همان موضوع است
_LOOSE = {"بعد", "پیش", "قبل", "پس", "ساده", "خوب", "تازه", "جدید", "یک", "دو", "سه", "چهار", "پنج", "چند", "هر", "روز", "روزانه", "درباره", "معرفی", "برای", "دعوت", "پست", "نکته"}
_SMALL = {"و", "با", "برای", "در", "از", "به", "را", "که", "هم", "یک", "این", "آن"}

SYSTEM = ("You are a Persian advertising copywriter. You write short, natural Persian headlines for printed posters. "
          "You answer with one valid JSON object and nothing else.")


def _words(text: str) -> list[str]:
    """واژه‌های معنادارِ متن به شکلِ `normalize` (بی حرفِ ربط و نشانه)."""
    return [w for w in re.findall(r"[^\W_]+", normalize(text or "")) if w not in _SMALL]


def facts(product) -> str:
    """همهٔ دانسته‌های ثبت‌شده دربارهٔ کالا (نام، توضیح، ویژگی‌ها، برچسب‌ها، توضیحِ فروشگاه)؛ معیارِ درست‌بودنِ ادعا."""
    said = lambda key: getattr(product, key, "") or ""  # noqa: E731
    parts = [said("name"), said("short_description"), said("description"), " ".join(said("tags") or []), getattr(getattr(product, "store", None), "description", "")]
    parts += [f"{a.key} {a.value}" for a in (product.attributes.all() if hasattr(product, "attributes") else [])]
    return normalize(" ".join(str(p or "") for p in parts))


def unsupported(text: str, known: str) -> str:
    """اولین ادعا، کلیشه یا اندازهٔ متن که در دانسته‌های کالا نیست («تضمین»، «بهترین نسخهٔ خودتان»، «۱/۲ اینچ» برای کالای ۱ ۱/۲ اینچی)؛ هیچ ⇒ «». ورودی: متن، دانسته‌ها (`facts`)؛ خروجی: str."""
    plain = normalize(text or "")
    for rx in CLAIMS:
        m = rx.search(plain)
        if m and not rx.search(known):
            return m.group(0)
    from .caption_rules import tech_claim

    m = CLICHE.search(plain)
    return m.group(0) if m else tech_claim(plain, known) or sizes.wrong_size(plain, known)


def exact_headline(order: str) -> str:
    """تیتری که مالک خودش در گیومه داده؛ همان بی تغییر چاپ می‌شود. ورودی: سفارش؛ خروجی: تیتر یا ''."""
    m = _EXACT.search(order or "")
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def subject(order: str) -> str:
    """موضوعِ سفارش بی بندهای ظاهری («سه حرکتِ کششی بعد از تمرین؛ زمینهٔ روشن» ⇒ «سه حرکتِ کششی بعد از تمرین»). ورودی: سفارشِ مالک؛ خروجی: متن یا ''."""
    parts = [p.strip(" .،؛") for p in re.split(r"[؛;.\n]|،(?=\s)", re.sub(r"[«\"“][^»\"”]*[»\"”]", " ", order or ""))]
    return "؛ ".join(p for p in parts if len(p.split()) >= 2 and not _LOOK.search(normalize(p)))[:160]


def badge(price_text: str, order: str) -> str:
    """برچسبِ گوشهٔ پوستر: قیمتِ ثبت‌شده؛ اگر قیمت ندارد و مالک در سفارش «استعلام» خواسته ⇒ «استعلامِ قیمت». ورودی: متنِ قیمت، سفارش؛ خروجی: متن یا ''."""
    return price_text or ("استعلامِ قیمت" if re.search(r"استعلام", normalize(order or "")) else "")


def off_subject(text: str, about: str, known: str) -> bool:
    """آیا متن از موضوعِ سفارش حرفی نمی‌زند؟ دستِ‌کم یک واژهٔ ویژهٔ موضوع (واژه‌ای که در دانسته‌های خودِ کالا نیست) باید در متن باشد.
    ورودی: تیتر و زیرخط، موضوع (`subject`)، دانسته‌های کالا؛ خروجی: bool."""
    words = [w for w in _words(about) if w not in _LOOSE and len(w) > 2]
    key = [w for w in words if w not in known.split()] or words
    said = _words(text)
    return bool(key) and not any(a[:max(3, min(len(a), len(b)) - 1)] == b[:max(3, min(len(a), len(b)) - 1)] for a in key for b in said if len(b) > 2)


def problems(headline: str, subline: str, product, known: str = "", about: str = "") -> list[str]:
    """ایرادهای یک پیشنهادِ تیتر و زیرخط (فهرستِ انگلیسی برای پرامپتِ دوباره)؛ خالی ⇒ چاپ‌کردنی.
    ورودی: تیتر، زیرخط، محصول، دانسته‌ها (`facts`؛ خالی ⇒ خودش می‌خواند)، موضوعِ سفارش (`subject`؛ خالی ⇒ سنجیده نمی‌شود)."""
    head, sub = str(headline or "").strip(), str(subline or "").strip()
    known = known or facts(product)
    out = []
    words = _words(head)
    if not words:
        return ["empty headline"]
    if len(head) > MAX_HEAD or len(sub) > MAX_SUB:
        out.append("too long")
    if set(words) <= set(_words(f"{product.name} {product.store.name}")):
        out.append("the headline is only the product's name")
    if re.search(r"[A-Za-z]{3,}", head) and not re.search(r"[A-Za-z]{3,}", product.name):
        out.append("Latin letters in the headline")
    if sub.count("،") >= 2 and not re.search(r"\d", sub):
        out.append("the subline is only a list of words, write one sentence")     # «چغر: عادت، نظم، ریکاوری، برنامهٔ منظم» چیزی را ثابت نمی‌کند
    both = normalize(f"{head} {sub}")
    if about and off_subject(both, about, facts(product)):
        out.append(f"it does not speak about what the owner ordered («{about}»)")
    for rx in CLAIMS:
        m = rx.search(both)
        if m and not rx.search(known):
            out.append(f"«{m.group(0)}» is not in the product data")
    from .caption_rules import tech_claim

    made_up = tech_claim(both, known)
    if made_up:
        out.append(f"«{made_up}» is a technical property that is not in the product data")
    m = CLICHE.search(both)
    if m:
        out.append(f"«{m.group(0)}» is a cliché")
    m = WEAK_EVEN.search(both)
    if m:
        out.append(f"«{m.group(0)}» is no benefit, name the hard condition instead (for example «حتی در باد»)")
    size = sizes.wrong_size(both, known)
    if size:
        out.append(f"the size {size} is not the size in the product data, copy sizes whole («۱ ۱/۲ اینچ»)")
    for number in re.findall(r"\d+(?:[.,/]\d+)?", both):
        if number not in known:
            out.append(f"the number {number} is not in the product data")
    return out


def build_prompt(product, *, idea: str = "", refused: list[str] | None = None, about: str = "") -> str:
    """پرامپتِ «پنج تیتر». ورودی: محصول، ایدهٔ تصویر، ایرادهای دورِ پیش، موضوعِ سفارشِ مالک (`subject`)؛ خروجی: متن."""
    from apps.motion.product_shot import product_facts
    from apps.products.pricing import product_is_inquiry

    about = re.sub(r"\s+", " ", f"{product.short_description or ''} {product.description or ''}").strip()[:900]
    specs = "؛ ".join(product_facts(product, limit=5))
    return (
        f"Shop: {product.store.name} — {str(product.store.description or '')[:300]}\n"
        f"Poster is about: {product.name}\nWhat is true about it (the only facts you may use): {about}" + (f" | {specs}" if specs else "") + "\n"
        f"Picture on the poster: {idea or '-'}\n"
        + (f"THE OWNER ORDERED THIS POSTER ABOUT: {about}\nAll five headlines speak about exactly this subject and use its key word; the facts above only support it.\n" if about else "") + "\n"
        'Write FIVE different poster texts, best first: {"options": [{"headline_fa": "...", "subline_fa": "..."}, ...]}\n'
        "Rules:\n"
        "- headline_fa: 2 to 5 Persian words, at most 30 characters. One concrete benefit from the facts, or a short sentence or question the buyer says to himself. "
        "Everyday spoken-quality Persian with correct half-spaces, a full thought — never the bare product name, never a list of topics with commas.\n"
        "- subline_fa: at most 10 words; one more true fact that proves the headline, in plain words, as one natural sentence (not a list of words with commas). No slogan.\n"
        "- If the facts are only sizes, models and codes, the headline says the plain job this item does for its buyer, as its name already tells (a branch valve: "
        "«هر ردیف، یک شیرِ جدا»; a riser: «آبپاش، بالاتر از محصول»), and the subline gives the real sizes. Never a headline about choosing a model or a size.\n"
        "- If you write «حتی …», what follows is the HARD condition the item copes with («حتی در باد», «حتی در فشارِ کم»), never an easy one («حتی با بادِ کم»).\n"
        "- Never state a property, number, guarantee, price or result that is not in the facts (no «هوشمند», «بهترین», «تضمینی», «موفقیت»).\n"
        "- The five options use five different ideas.\n"
        + ("- The price is by inquiry: say no amount.\n" if product_is_inquiry(product) else "")
        + (f"- The last try was refused because: {'; '.join(refused[:6])}. Avoid that.\n" if refused else "")
        + "- Output JSON only."
    )


def valid(parsed) -> tuple[bool, list[str]]:
    """جوابِ مدل فهرستِ «options» با دستِ‌کم یک تیتر دارد؟ ⇒ (بله/نه، ایرادها)."""
    options = parsed.get("options") if isinstance(parsed, dict) else None
    good = [o for o in options or [] if isinstance(o, dict) and str(o.get("headline_fa") or "").strip()]
    if not good:
        return False, ["options"]
    parsed["options"] = good
    return True, []


def _clean(text) -> str:
    """فاصله‌های اضافه، گیومه و نقطهٔ پایان را از تیتر/زیرخط برمی‌دارد؛ رقم فارسی می‌شود."""
    from apps.common.fatext import fa_digits, half_spaces

    text = half_spaces(re.sub(r"\s+", " ", str(text or "")).strip(" «»\"'.،؛"))
    if text.endswith(("؟", "?")) and not _QUESTION.search(normalize(text)):
        text = text.rstrip("؟? ")
    return text if re.search(r"[A-Za-z]", text) else fa_digits(text)


def lines(product, ask, *, idea: str = "", headline: str = "", subline: str = "", order: str = "") -> tuple[str, str]:
    """تیتر و زیرخطِ نهاییِ پوستر. ورودی: محصول، `ask(prompt) -> dict` (تماس با مدل؛ خطایش بی‌اثر است)، ایدهٔ تصویر، تیتر/زیرخطِ کارگردان،
    order (سفارشِ مالک: موضوعش باید در متن باشد، عدد و قولِ خودش دانسته حساب می‌شود و متنِ داخلِ گیومه‌اش عینِ خودش تیتر می‌شود)؛ خروجی: (تیتر، زیرخط)."""
    known, refused, spare, about = f"{facts(product)} {normalize(order)}".strip(), [], "", subject(order)
    fixed = exact_headline(order)
    for _ in range(2):
        try:
            options = ask(build_prompt(product, idea=idea, refused=refused, about=fixed or about))["options"]
        except Exception as exc:  # noqa: BLE001 — متنِ بهتر اختیاری است؛ پوستر بی آن هم ساخته می‌شود
            logger.info("poster copy: no better headline: %s", exc)
            break
        refused = []
        for o in options:
            head, sub = (sizes.true_sizes(_clean(o.get(k)), known) for k in ("headline_fa", "subline_fa"))
            if fixed:                                         # تیتر از خودِ مالک است؛ از مدل فقط زیرخط می‌گیریم
                if sub and not problems("متن", sub, product, known) and normalize(sub) != normalize(fixed):
                    return fixed, sub
                continue
            bad = problems(head, sub, product, known, about)
            if not bad:
                return head, sub
            if not spare and not problems(head, "", product, known, about):
                spare = head                                  # تیتر خوب است و فقط زیرخطش ایراد دارد
            refused.append(f"«{head} / {sub}»: {bad[0]}")
    if fixed or spare:
        return fixed or spare, ""
    own = _clean(about)
    if own and not problems(own, "", product, known):          # هیچ پیشنهادی از موضوع نگفت ⇒ خودِ سفارش، اگر روی پوستر جا می‌شود
        return own, ""
    head, sub = sizes.true_sizes(_clean(headline), known), sizes.true_sizes(_clean(subline), known)
    if head and not problems(head, "", product, known):
        return head, sub if not problems(head, sub, product, known) else ""
    return product.name, _clean(_true_line(product))


def news_row(store, instructions: str) -> dict | None:
    """خبرِ واقعیِ پوستر وقتی کاربر «خبرِ ورزشیِ روز» خواسته. ورودی: فروشگاه، دستورِ کاربر؛ خروجی: ردیفِ خبر یا None (پوسترِ عادی، یا فید در دسترس نیست).

    اول خبری که تیترش بی دست‌کاری روی پوستر جا می‌شود؛ وگرنه بهترین خبرِ روز."""
    from services.research import news as real_news

    if not real_news.wants_news(instructions):
        return None
    try:
        rows = real_news.latest(instructions, getattr(store, "description", "") or "", limit=5)
    except Exception as exc:  # noqa: BLE001 — خبر نرسید ⇒ پوسترِ عادی
        logger.info("poster news: %s", exc)
        return None
    return next((r for r in rows if _news_pieces(r)[0]), rows[0] if rows else None)


def _news_pieces(row: dict) -> tuple[str, str]:
    """تیترِ خبر از خودِ تیترِ منبع: («نخستین طلای والیبال ایران در جهان»، «قهرمانی تاریخی در ۲۰۲۶»)؛ تکه‌ای که جا نشود ''."""
    from services.research import news as real_news

    parts = [_clean(p) for p in re.split(r"[؛:|/]", real_news.headline(row)) if len(p.split()) >= 3]
    fits = [p for p in parts if len(p) <= MAX_HEAD and len(p.split()) >= 4]
    head = max(fits, key=len) if fits else ""
    return head, next((p for p in parts if p != head), "")


def news_lines(row: dict, ask) -> tuple[str, str]:
    """تیتر و زیرخطِ پوسترِ خبری: فقط همان چیزی که منبع گفته، با نامِ منبع و روز در زیرخط.

    ورودی: ردیفِ خبر، `ask(prompt) -> dict` (مدل فقط وقتی پرسیده می‌شود که تیترِ منبع جا نشود)؛ خروجی: (تیتر، زیرخط)."""
    from services.research import news as real_news

    credit = f"منبع: {real_news.credit(row)}"
    head, other = _news_pieces(row)
    source = normalize(f"{row.get('title')} {row.get('summary')}")
    if not head:
        try:
            options = ask(f"News: {real_news.headline(row)}\n{row.get('summary') or ''}\n\n"
                          'Write THREE short Persian poster headlines of this exact news: {"options": [{"headline_fa": "..."}, ...]}\n'
                          f"Rules: at most {MAX_HEAD} characters, 4 to 6 words, a full thought, only words and numbers of the news itself, no opinion, no question, no Latin letters. JSON only.")["options"]
        except Exception as exc:  # noqa: BLE001
            logger.info("poster news: no short headline: %s", exc)
            options = []
        for o in options:
            text = _clean(o.get("headline_fa"))
            words = _words(text)
            if 3 <= len(words) and len(text) <= MAX_HEAD and sum(w[:4] in source for w in words) >= 0.8 * len(words) and all(n in source for n in re.findall(r"\d+", normalize(text))):
                head, other = text, ""
                break
    if not head:                                              # آخرین راه: اولِ تیترِ منبع تا جایی که جا می‌شود، بی واژهٔ نیمه
        head = real_news.headline(row)[:MAX_HEAD].rsplit(" ", 1)[0]
        while head.split() and head.split()[-1] in _SMALL:
            head = head.rsplit(" ", 1)[0]
        head = _clean(head)
    room = MAX_SUB - len(credit) - 3
    return head, f"{other} • {credit}" if other and len(other) <= room else credit


def _true_line(product) -> str:
    """یک خطِ درست از خودِ داده برای وقتی که مدل چیزِ چاپ‌کردنی نداد: مشخصاتِ خریدار، وگرنه اولِ توضیحِ کوتاه."""
    from apps.motion.product_shot import product_facts

    specs = " • ".join(product_facts(product, limit=2))
    short = re.split(r"[.!؟\n]", str(product.short_description or ""))[0].strip()
    return specs or (short if len(short) <= MAX_SUB else short[:MAX_SUB].rsplit(" ", 1)[0])


def _shop_name(store) -> str:
    """نامِ فارسیِ فروشگاه برای امضا («اباوان»، نه «ABAone» که در لوگو هم هست). ورودی: Store؛ خروجی: str."""
    try:
        from apps.stores import brand

        return brand.display_name(store) or store.name
    except Exception:  # noqa: BLE001 — فروشگاهِ آزمایشی
        return store.name


def signature(store) -> dict:
    """امضای فروشگاه برای پای پوستر: {logo، shop، site، phone، accent} از دادهٔ ثبت‌شده؛ هرچه ثبت نشده خالی است."""
    from pathlib import Path

    from apps.design_studio.brand import contacts

    ways = {}
    for row in contacts(store):
        ways.setdefault(row["kind"], row["value"])
    colors = store.colors if isinstance(store.colors, dict) else {}
    logo = None
    try:
        if store.logo and Path(store.logo.path).is_file():
            logo = store.logo.path
    except Exception as exc:  # noqa: BLE001 — انبارِ بیرونی مسیرِ محلی ندارد
        logger.info("poster signature: logo not local: %s", exc)
    site = ways.get("website", "")
    return {"logo": logo, "shop": _shop_name(store), "site": site if len(site) <= 34 else site.split("/")[0], "phone": ways.get("phone") or ways.get("whatsapp", ""),
            "accent": colors.get("primary") or ""}
