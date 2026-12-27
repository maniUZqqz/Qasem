"""«ایده بساز»: ایده‌های تازهٔ محتوا برای این فروشگاه، با هوش مصنوعی و، وقتی نیست، با فرمول‌های آمادهٔ فارسی.

SOURCE: ported from InstAI:instai/ideabank/agent.py @ 2f8aa90 (idea_generator: یک پرسشِ وارسی‌شده، هدایت با ایده‌های ستاره‌دار، فهرستِ عنوان‌های موجود برای
جلوگیری از تکرار) و از روشِ دومسیرهٔ NM در apps/thumbs/ideation.py (هوش مصنوعی ⇒ وارسی ⇒ فرمول‌ها)، برای ایده‌های محتوای فروشگاه بازنویسی شده.

دو مسیر، همیشه به این ترتیب:

1. **هوش مصنوعی** از مسیریابِ پروژه (لوکال روی سرورِ پردازش ⇄ متیس). خروجی JSON است و سخت‌گیرانه وارسی می‌شود: قالبِ ناشناخته، ادعای ساختگی
   (عدد، قیمت، درصد، آمار، نقلِ قول)، جای‌گیرِ ناشناخته، متنِ خیلی کوتاه یا عنوانِ تکراری ⇒ آن ایده دور ریخته می‌شود.
2. **فرمول‌های آماده** (``formulas.rule_ideas``) وقتی هوش مصنوعی در دسترس نیست (متیس ۴۰۲، گره خاموش، سیاستِ داده…) یا ایده‌ی معتبرِ کافی نیاورد. پیام
   می‌گوید چرا؛ هر بار که هوش مصنوعی برگردد مسیرِ اول دوباره امتحان می‌شود. بانکِ ایده‌های آماده هیچ‌وقت منتظرِ هوش مصنوعی نمی‌ماند.
"""
from __future__ import annotations

import datetime as _dt
import itertools
import json
import logging
import re

from services.ai.away import away
from services.research import news as real_news

from . import ai, bank, fill, formulas, guard
from .catalog import CATEGORIES, CHANNELS, DEFAULT_CHANNEL, FORMATS

logger = logging.getLogger(__name__)

MAX_IDEAS = 8
LIKED_LIMIT = 6
#: چند عنوانِ موجود به مدل گفته شود. با ۱۴۰ عنوان مدلِ ۱۲ میلیاردی همان‌ها را رونویسی می‌کرد (از شش ایدهٔ اباوان چهارتا عنوانِ موجودِ بانک بود)؛
#: تکراری‌ها را به هر حال کد می‌اندازد، پس فقط هم‌موضوع‌ها گفته می‌شوند
TITLES_LIMIT = 12
KNOWN_PLACEHOLDERS = set(fill.FALLBACK) | {"فروشگاه"}
#: در جوابِ هوش مصنوعی «{حوزه}» قبول نیست: مدل آن را به معنیِ کارِ خواننده می‌نوشت و پر که می‌شد می‌خواندی «دشمنِ بهره‌وریِ آبپاش و اتصالات شماست»
AI_PLACEHOLDERS = KNOWN_PLACEHOLDERS - {"حوزه"}
_EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")
_HAS_DIGIT = re.compile("[0-9۰-۹٠-٩]")

class IdeaPoolExhausted(ValueError):
    """بانکِ ایده برای این درخواست خالی شده: هیچ ایدهٔ تازه‌ای (که عنوانش از قبل در بانک نباشد) نمانده.

    زیرکلاسِ ``ValueError`` است تا کدِ قدیمی که ``ValueError`` می‌گیرد (نمای API، پولیشِ برنامه) همان‌طور کار کند؛ برنامهٔ بازاریابی با گرفتنِ همین کلاس
    کارِ «ایده‌ها» را «نیازمندِ شما» می‌کند، نه «ناموفق» (پیامش فارسی و برای مالک است). ورودی: پیامِ فارسی، ai (وضعِ هوش مصنوعیِ همین درخواست؛
    ``parkable`` یعنی با صبر جواب می‌دهد و نما می‌تواند درخواست را در صف بگذارد). بدون اثرِ جانبی.
    """

    def __init__(self, message: str = "", ai: dict | None = None):
        """پیام و وضعِ هوش مصنوعی را نگه می‌دارد. ورودی: message، ai."""
        super().__init__(message)
        self.ai = dict(ai or {})


SYSTEM = (
    "You write short Persian content ideas for ONE specific small online shop (Instagram and Telegram). You answer with a single valid JSON object and "
    "nothing else. You never invent a product, a price, a discount, a percentage, a statistic, a number, a result, a customer quote, an award or any "
    "claim about the shop that is not in the facts you were given."
)


# ───────────────────────────── واقعیت‌های فروشگاه

def default_product_names(store, variation: int = 0, limit: int = 6) -> list[str]:
    """نامِ چند محصولِ خودِ فروشگاه برای وقتی که کاربر نه موضوعی نوشته نه محصولی انتخاب کرده؛ هر بار با ``variation`` چرخیده می‌شود."""
    if not getattr(store, "pk", 0):
        return []
    try:
        from apps.products.models import Product

        names = [str(n).strip() for n in Product.objects.filter(store=store).order_by("pk").values_list("name", flat=True)[:40] if str(n).strip()]
    except Exception:  # noqa: BLE001 — فهرستِ محصول فقط تزئینِ ایده‌هاست
        return []
    names = sorted(dict.fromkeys(names), key=lambda n: bool(_HAS_DIGIT.search(n)))     # نامِ بی‌عدد اول (عدد در نام خودش «ادعا»ی ایده می‌شود)؛ پایدار
    if names and variation:
        shift = variation % len(names)
        names = names[shift:] + names[:shift]
    return names[:limit]


def facts_of(store, product=None, product_names: list[str] | None = None) -> dict:
    """واقعیت‌های فروشگاه و محصول (نام، ویژگی‌ها، قیمت…) را برای ساختِ ایده جمع می‌کند.

    ورودی: store, product=None, product_names=None؛ خروجی: dict.
    """
    prof = getattr(store, "profile", None)
    f = {
        "store": store.name, "business": store.business_type or "", "about": (store.description or "")[:240], "audience": store.target_audience or "",
        "tone": (getattr(prof, "tone", "") or getattr(prof, "brand_voice", "") or "") if prof else "",
    }
    if product is not None:
        f["product"] = {"name": product.name, "short": (product.short_description or product.description or "")[:200], "brand": product.brand or ""}
    elif product_names:
        f["products"] = list(product_names)
    return f


def source_text(store, product, topic: str, instruction: str, facts: list[str], product_names: list[str] | None = None) -> str:
    """متنی که خودِ کاربر/فروشگاه نوشته؛ واژه یا عددی که این‌جاست «ادعای ساختگی» حساب نمی‌شود."""
    return " ".join([topic or "", instruction or "", *facts, json.dumps(facts_of(store, product, product_names), ensure_ascii=False)])


# ───────────────────────────── پرسش از هوش مصنوعی

def _identity_block(store) -> str:
    """بلوکِ «هویتِ کانال» (حوزه، ستون‌ها، ممنوع‌ها) برای ایده‌ها؛ بدونِ هویتِ ثبت‌شده ⇒ '' (پرامپت مثلِ پیش)."""
    try:
        from apps.channel_identity import hooks

        block = hooks.prompt_block(store, "ideas").strip()
        return block + "\n" if block else ""
    except Exception:  # noqa: BLE001 — لایهٔ هویت اختیاری است
        return ""


#: مناسبتی که بیش از این مانده، ایدهٔ امروز نیست («روزِ درختکاری» در دی‌ماه، دورِ سومِ آزمونِ چغر)
OCCASION_WINDOW_DAYS = 21


def occasions(today: _dt.date | None = None) -> tuple[list[str], list[str]]:
    """مناسبت‌های بانک به دو دسته: (نزدیک، دور). ورودی: تاریخِ امروز (اختیاری)؛ خروجی: دو فهرستِ نام. خطا ⇒ دو فهرستِ خالی."""
    near: list[str] = []
    far: list[str] = []
    try:
        for row in bank._builtin_normalized().values():
            occ = row.get("occasion")
            if not occ:
                continue
            info = bank.occasion_info(occ, today) or {}
            days = info.get("days")
            name = str(occ.get("name") or "").strip()
            if name:
                (near if days is not None and 0 <= int(days) <= OCCASION_WINDOW_DAYS else far).append(name)
    except Exception:  # noqa: BLE001 — مناسبت فقط راهنماست
        logger.info("ideabank: occasions unavailable", exc_info=True)
        return [], []
    return near, far


def _plain(text: str) -> str:
    """متنِ یکدست بی نشانهٔ اضافه («روزِ درختکاری» = «روز درختکاری») برای مقایسه. ورودی/خروجی: str."""
    return re.sub(r"[\u064B-\u0652\u200c]", "", str(text or "")).replace("ي", "ی").replace("ك", "ک")


def _topic_rules(topic: str, today: _dt.date | None = None, news: list[dict] | None = None) -> str:
    """قاعده‌هایی که ایده را «دربارهٔ همین موضوع و به‌دردخور» نگه می‌دارد. ورودی: موضوعِ کاربر؛ خروجی: متنِ پرامپت."""
    near, _far = occasions(today)
    lines = []
    if topic:
        lines.append("- owner_topic IS THE SUBJECT. Every idea is about that topic itself and gives its audience something to use or to talk about. "
                     "An idea about the shop, its team, its office or an unrelated day is wrong here.")
        lines.append("- The reader is a CUSTOMER of this shop. Write what helps the reader choose, use, maintain or decide, or what the reader likes to talk about; "
                     "never the shop's production troubles, its economy, its workers or its history.")
    lines.append("- points = THE CONTENT ITSELF: exactly three sentences that will be on the slides or said in the video, each one a concrete thing to do or to check "
                 "(what, when or how; seven to eighteen words). Not a label and not a promise: «نکاتِ مهم» is wrong, «شب قبل کفش و لباسِ تمرین را کنارِ در بگذار» is right. "
                 "Slogans are not points: «تلاش کنید», «هدف‌های بلند بگذارید», «انگیزه داشته باشید» are wrong. "
                 "Only common, safe knowledge you are sure of; for a technical value say where to read it (the product label or manual), for body or diet leave the decision to the coach or doctor.")
    lines.append("- Never assume an office, a gym, a warehouse, staff, a customer meeting or an event the facts do not mention.")
    if news:
        lines.append("- NEWS: every idea is built on ONE different item of REAL NEWS above; put its number in \"news\". Skip items that do not suit this shop's "
                     "audience. logline = what happened (only what the item says) + the practical lesson for the audience, written out (what to do, when). "
                     "hook = the news itself in one plain sentence, with the names that are in the item. "
                     "shoot = what the shop films ITSELF: the headline as big text over its own footage, a person showing the lesson. Never a photo of the "
                     "person in the news, a match scene or an agency picture; the shop has no right to use them. Digits are allowed only when they are in the item. "
                     "Never add a result, a name or a number that is not in the item, and never claim a link between the shop and the news.")
    else:
        lines.append("- NEWS: never write a news item yourself. A news-style idea has the slot [تیتر و منبعِ خبرِ واقعی] for the owner to fill, "
                     "plus the lesson or tip that goes with such news.")
    lines.append(f"- Occasions close enough to use now: {', '.join(near)}. Mention no other day or occasion." if near
                 else "- No calendar occasion is close: do not mention any day or occasion.")
    lines.append("- Empty phrases are forbidden: «با ما همراه باشید», «همین امروز شروع کنید», «کلیدِ موفقیت», «جزئیات بیشتر را ببینید». "
                 "cta names one small thing the reader does (save the post, answer a question, send it to a training partner).")
    return "\n".join(lines) + "\n"


#: یک ایدهٔ نمونه از صنفی دیگر. مدلِ کوچک «مشخص بنویس» را با دیدنِ نمونه می‌فهمد، نه با تکرارِ دستور
EXAMPLE = (
    "- THE DEPTH WE WANT, shown on another trade (a bakery). Copy the depth, never the subject or the words: "
    + json.dumps({"title": "نانِ مانده را دور نریز", "logline": "سه کارِ ساده که نانِ دیروز را دوباره خوش‌خوراک می‌کند.", "hook": "نانِ دیروز هنوز تمام نشده است.",
                  "points": ["نان را مکعبی ببُرید و با کمی روغن در فر خشک کنید تا نانِ سوپ شود.",
                             "تکه‌ها را در کیسهٔ دربسته در فریزر بگذارید و هر بار فقط به‌اندازهٔ یک وعده بیرون بیاورید.",
                             "نانِ خیلی خشک را آسیاب کنید و به‌جای آردِ سوخاری در شیشه نگه دارید."],
                  "shoot": "دستِ یک نفر روی میزِ آشپزخانه، هر کار در یک نمای نزدیک.", "cta": "برای کسی بفرست که نان دور می‌ریزد"}, ensure_ascii=False) + "\n")


def near_titles(titles: list[str], topic: str) -> list[str]:
    """عنوان‌های موجودی که با موضوع واژهٔ مشترک دارند (بی‌موضوع ⇒ همان اولی‌ها). ورودی: عنوان‌ها، موضوع؛ خروجی: حداکثر TITLES_LIMIT."""
    words = real_news.words_of(topic)
    rows = [t for t in titles if words & real_news.words_of(t)] if words else list(titles)
    return rows[:TITLES_LIMIT]


def build_prompt(*, store, product, category: str, count: int, topic: str, instruction: str, facts: list[str], liked: list[dict],
                 existing_titles: list[str], product_names: list[str] | None = None, today: _dt.date | None = None, news: list[dict] | None = None) -> str:
    """پرامپتِ «ایده بساز» را از فروشگاه، محصول، دسته، تعداد، موضوع و حقایقِ واقعی می‌سازد.

    ورودی: store, product, category, count, topic, instruction, facts, liked…؛ خروجی: str.
    فراخوانی می‌کند: facts_of.
    """
    cat_line = (f"Category: {CATEGORIES[category]['fa']} — {CATEGORIES[category]['hint']}" if category else
                "Category: mix — give each idea its own category, one of: " + ", ".join(f"{k} ({v['fa']})" for k, v in CATEGORIES.items()))
    # با موضوعِ مشخص، معرفیِ بلندِ فروشگاه حذف می‌شود: مدل از «مربی‌ها و مهندس‌ها با هم ساخته‌اند» ایده می‌ساخت، نه از موضوع
    shop = json.dumps({k: v for k, v in facts_of(store, product, product_names).items() if v and not (topic and k == "about")}, ensure_ascii=False)
    ctx = {
        "owner_topic": topic or None, "owner_instruction": instruction or None, "brand_facts_verbatim": facts or None,
        "liked": [{"title": x["filled"]["title"], "logline": x["filled"]["logline"]} for x in liked[:LIKED_LIMIT]] or None,
        "existing_titles": near_titles(existing_titles, topic) or None,
    }
    ctx = {k: v for k, v in ctx.items() if v}
    return (
        (f"Write exactly {count} NEW content ideas about «{topic}» for the audience of this shop. The subject comes first: a product of the shop is named in at most "
           "one idea, and only if it helps with that subject.\n" if topic else f"Write exactly {count} NEW content ideas for this shop.\n")
        + f"{cat_line}\n\n"
        f"Known facts about the shop (use ONLY these; do not invent anything): {shop}\n"
        f"{_identity_block(store)}"
        f"Context: {json.dumps(ctx, ensure_ascii=False)}\n\n"
        f"{real_news.block(news or [])}"
        "Rules:\n"
        "- Everything is natural Persian (fa), except JSON keys and the values of format/channel/category.\n"
        "- Every idea differs from the others and from every title in existing_titles. If liked ideas are given, write more in their spirit (not copies).\n"
        "- NEVER write prices, discounts, percentages, statistics, digits, results, guarantees, awards or customer quotes. Where the shop must add real data "
        "(its offer, its policy, a real review) write a bracket slot such as [پیشنهادِ واقعیِ شما] instead of inventing it.\n"
        f"{_topic_rules(topic, today, news)}"
        "- No emoji. title: 2-9 words. logline: one sentence saying what the post is. hook: the first sentence of the content, under 15 words. "
        "shoot: what to photograph/film, 1-2 sentences. cta: a short call to action, under 8 words.\n"
        f"{EXAMPLE}"
        "- Write every word out in full. Never leave a curly-brace placeholder; name the readers by what they are (farmers, coaches).\n"
        f"- format is one of: {', '.join(FORMATS)}. channel is one of: {', '.join(CHANNELS)}.\n"
        + (f"THE SUBJECT OF ALL {count} IDEAS: «{topic}»." + (f" The owner asked: {instruction}" if instruction else "") + " Titles are new; never copy one from existing_titles.\n" if topic else "") +
        'Reply with ONLY this JSON: {"ideas": [{"category": "", "title": "", "logline": "", "hook": "", "points": ["", "", ""], "shoot": "", "cta": "", "format": "", "channel": "", "tags": [""]' + (', "news": 1' if news else "") + "}]}"
    )


# ───────────────────────────── وارسیِ جوابِ هوش مصنوعی

def _clean(v) -> str:
    """پاک‌سازی (متدِ «clean»)

    ورودی: v؛ خروجی: str.
    """
    return re.sub(r"\s+", " ", _EMOJI.sub("", str(v or ""))).strip()


#: این‌قدر ایده بیشتر از درخواست از مدل می‌خواهیم؛ چندتا در وارسی می‌افتد (دورِ ۵: از پنج ایدهٔ اباوان سه‌تا ماند)
SPARE = 2
#: ایدهٔ «دربارهٔ خودمان» وقتی موضوع چیزِ دیگری است
_ABOUT_US = re.compile(r"چالش ?های تولید|شرایط اقتصادی|نوسانات اقتصادی|مشکلات تولید|فر[اآ]یند تولید|کارگران|تاریخچه|دفتر کار|داستان شرکت")
#: جملهٔ کامل با فعل تمام می‌شود («… کنید»، «… بگذار»، «… می‌ماند»)؛ «تنظیمِ فشارِ آب» عنوان است، نه نکته
_VERB_END = re.compile(r"(?:ید|ند|[^ا]د|ست|یم|کن|نکن|باش|نباش|بگذار|نگذار|بنویس|بگیر|ببین|بزن|برو|بردار|بریز|بپوش|بخور|بخواب|بپرس|بشمار|انجام بده|قرار بده)[.!؟»)\s]*$")
_RESEARCH = re.compile(r"(?:تحقیقات|مطالعات|پژوهش ?ها|پژوهشگران|محققان|دانشمندان) (?:نشان|ثابت|می ?گوی|کشف|اعلام)|ثابت شده است که|از نظر علمی ثابت")
#: شعار به‌جای کارِ مشخص (دورِ خبرِ ورزشیِ چغر: «اهدافِ بلندپروازانه تعیین کنید و تلاش کنید»)
_SLOGAN = re.compile(r"تلاش (?:کنید|کن|خود)|انگیزه|بلندپروازانه|درس بگیر|نقاط قوت|رویا|باور داشته|موفقیت|بهترین نسخه|جزئیات بیشتر|اطلاعات بیشتر|مراجعه کنید|در سایت|قابل مشاهده|موجود است|"
                     r"تحقیق کنید|(?:منابع|منبع) معتبر|به دنبال .{2,40} باشید|آمادگی داشته باش|(?:مرتب|منظم)ا? (?:بررسی|دنبال) کنید|گفت ?و ?گو کنید|گفتگو کنید|شرایط بازار|کمک می ?کند|دست یابید|ایمان داشته|نگرش مثبت|جشن بگیر|به راحتی")
#: «سپس …» وقتی نکتهٔ پیش از آن افتاده باشد بی‌معناست
_STEP_WORD = re.compile(r"^(?:ابتدا|اول|نخست|سپس|بعد|در نهایت|در پایان|در آخر)[،:]?\s+")
#: برچسبِ خالی به‌جای خودِ نکته
_LABEL = re.compile(r"^(?:نکات|چند نکته|معرفی|بررسی|آشنایی با|توضیح|راهنمای|اهمیت|فواید|مزایای)(?!\w)")
#: عبارتِ توخالی در قلاب یا دعوت (آزمونِ دو فروشگاه، ۱۴۰۵/۱۰/۰۵: «… کلیدِ موفقیتِ کشاورزان است»، «برنامه‌ریزی را شروع کنید»): پرامپت منعش کرده بود، مدلِ کوچک باز می‌نوشت
_HOLLOW = re.compile(r"کلید (?:موفقیت|طلایی|رسیدن)|با ما همراه|همین (?:امروز|الان|حالا)|شروع کنید[.!]*$|جزئیات بیشتر|(?:سوالات|سؤالات|اطلاعات) بیشتر|تلاش ?(?:تان|خود)? ?را ادامه|"
                     r"با ما به اشتراک|دنیای جدید|تجربه ?ای متفاوت")
_DEFAULT_CTA = {"story": "جوابتان را بنویسید"}
_SAVE_CTA = "این پست را ذخیره کنید"
_COUNT_FA = {2: "دو", 3: "سه"}
#: نتیجهٔ بازی («4-0» ⇐ «۴ بر ۰») و عددِ تنها؛ عددِ چسبیده به لاتین (PN16، 1/2in) کدِ فنی است و دست نمی‌خورد
_SCORE = re.compile(r"(?<![0-9A-Za-z۰-۹./-])([0-9۰-۹]{1,2})\s*[-–]\s*([0-9۰-۹]{1,2})(?![0-9A-Za-z۰-۹./-])")
_NUMBER = re.compile(r"(?<![0-9A-Za-z./_#])(?<![A-Za-z]-)[0-9]+(?![0-9A-Za-z/_])")
_AGENT_NOUN = re.compile(r"(?<=[آ-ی]) کننده(?=[\s،.؛:!؟«»)]|\u200c|$)")
_NOT_OURS = re.compile("تصویر|عکس|ویدئو|ویدیو|فیلم|صحنه")
_OWN_SHOT = "تیترِ خبر با حروفِ درشت روی فیلمِ خودتان؛ بعد یک نفر همان نکتهٔ عملی را جلوی دوربین نشان بدهد."


def polish(text: str, score: bool = False) -> str:
    """ویرایشِ آخرِ جملهٔ مدل: عددِ لاتین فارسی می‌شود و «خیره کننده» ⇐ «خیره‌کننده». ورودی: متن، score (نتیجهٔ بازیِ «4-0» ⇐ «۴ بر ۰»؛ فقط در ایدهٔ خبری،
    چون «2-3 بار» بازه است)؛ خروجی: متن. کدِ فنیِ چسبیده به لاتین (PN16) دست نمی‌خورد."""
    t = _SCORE.sub(r"\1 بر \2", text) if score else text
    t = _NUMBER.sub(lambda m: m.group(0).translate(_FA_DIGITS), t)
    return _AGENT_NOUN.sub("\u200cکننده", t)


_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def _is_question(text: str) -> bool:
    """جمله پرسش است؟ (پرسشِ بی‌جواب «خودِ محتوا» نیست.) ورودی: متن؛ خروجی: bool."""
    return str(text or "").rstrip(" .»)").endswith(("؟", "?"))


def _names_in(title: str, shoot: str) -> bool:
    """آیا صحنهٔ پیشنهادی تصویرِ همان آدم یا رویدادِ خبر را می‌خواهد (دو واژهٔ تیتر در آن هست یا نامِ آدمِ خبر)؟ ورودی: تیتر، صحنه؛ خروجی: bool."""
    s = real_news.plain(shoot)
    return any(re.search(rf"(?:تصویر|عکس|ویدئو|ویدیو|فیلم|صحنه)[^.،؛]{{0,25}}{re.escape(w)}", s) for w in real_news.words_of(title))


def _news_of(raw: dict, news: list[dict] | None) -> dict | None:
    """خبرِ واقعیِ یک ایده از شماره‌ای که مدل داده. ورودی: ایدهٔ خام، فهرستِ خبرها؛ خروجی: ردیفِ خبر یا None."""
    try:
        n = int(str(raw.get("news")).strip("[] "))
    except (TypeError, ValueError):
        return None
    return news[n - 1] if news and 1 <= n <= len(news) else None


def _points(raw) -> list[str]:
    """نکته‌های خودِ محتوا از جوابِ مدل. ورودی: فهرستِ خام؛ خروجی: حداکثر سه جملهٔ فارسیِ کامل. کمتر از دو جملهٔ درست ⇒ خالی."""
    raw = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
    rows = [_clean(line).lstrip("•-–0123456789۰۱۲۳۴۵۶۷۸۹.) ").strip() for p in raw if isinstance(p, str) for line in p.split("\n")]
    rows = [_STEP_WORD.sub("", p) for p in rows]
    good = [p[:170] for p in rows if len(p.split()) >= 5 and not _is_question(p) and guard.is_persian(p) and not _LABEL.search(_plain(p)) and not _SLOGAN.search(_plain(p)) and _VERB_END.search(_plain(p))]
    return good[:3] if len(good) >= 2 else []


def clean_ai_ideas(parsed, *, category: str, source: str, taken: set[str], limit: int = MAX_IDEAS, today: _dt.date | None = None,
                   news: list[dict] | None = None, topic: str = "") -> list[dict]:
    """JSON ِ خام ⇒ ایده‌های وارسی‌شده. ایده‌ای که قالبِ ناشناخته، ادعای ساختگی یا جای‌گیرِ ناشناخته دارد، خیلی کوتاه است یا تکراری است دور ریخته می‌شود."""
    if not isinstance(parsed, dict) or not isinstance(parsed.get("ideas"), list):
        return []
    out: list[dict] = []
    seen = set(taken)
    said = _plain(source)
    distant = [d for d in (_plain(name) for name in occasions(today)[1]) if d not in said]     # مناسبتی که خودِ کاربر خواسته مجاز است
    for raw in parsed["ideas"][: (limit + SPARE) * 2]:
        if not isinstance(raw, dict):
            continue
        fmt = _clean(raw.get("format")).lower()
        if fmt not in FORMATS:
            continue                                                 # قالبِ ناشناخته ⇒ دور ریخته (نه حدس‌زدن)
        cat = category or _clean(raw.get("category")).lower()
        if cat not in CATEGORIES:
            cat = "tips"                                             # مدل دسته را ننوشت: دستهٔ عمومی (قالبِ ناشناخته برعکس دور ریخته می‌شود)
        title, logline, hook = _clean(raw.get("title")), _clean(raw.get("logline")), _clean(raw.get("hook"))
        shoot, cta = _clean(raw.get("shoot")), _clean(raw.get("cta"))
        if not (2 <= len(title.split()) <= 12) or len(title) > 100 or len(logline) < 15 or len(hook) < 4:
            continue
        points = [p for p in _points(raw.get("points")) if not guard.problems(p, source)]      # یک جملهٔ نادرست نکته را می‌اندازد، نه کلِ ایده را
        points = points if len(points) >= 2 else []
        joined = " ".join([title, logline, hook, *points, shoot, cta])
        if not (guard.is_persian(title) and guard.is_persian(logline) and guard.is_persian(hook)):
            continue                                                 # جوابِ انگلیسی/غیرفارسیِ مدل در پنلِ فارسی ذخیره نمی‌شود
        item = _news_of(raw, news)
        if news and item is None:
            continue                                                 # ایدهٔ خبری که خبرِ واقعی ندارد، خبرِ ساختگی است
        if item and not real_news.related(f"{title} {hook} {logline}", item):
            continue                                                 # شمارهٔ خبر هست ولی ایده از آن نمی‌گوید
        if item and not real_news.related(hook, item):
            hook = real_news.headline(item)                          # قلابِ خبر خودِ خبر است، نه «از آمارها انگیزه بگیرید»
        if item and _NOT_OURS.search(shoot) and _names_in(item["title"], shoot):
            shoot = _OWN_SHOT                                        # عکسِ آدمِ خبر مالِ خبرگزاری است؛ به‌جایش فیلمِ خودِ فروشگاه
        if guard.problems(joined, f"{source} {item['title']} {item['summary']}" if item else source):
            continue
        if any(p not in AI_PLACEHOLDERS for p in guard.PLACEHOLDER.findall(joined)):
            continue                                                 # {چیزِ ناشناخته} هیچ‌وقت پر نمی‌شود؛ {حوزه} کارِ فروشگاه است، نه کارِ خواننده
        if _HOLLOW.search(_plain(hook)):
            if not points:
                continue                                             # نه قلابِ درست دارد نه نکته: ایده‌ای نمانده
            hook = f"{title}؛ {_COUNT_FA[len(points)]} کارِ مشخص."
        if not cta or _HOLLOW.search(_plain(cta)):
            cta = _DEFAULT_CTA.get(fmt, _SAVE_CTA)
        title, logline, hook, shoot, cta = (polish(x, bool(item)) for x in (title, logline, hook, shoot, cta))
        points = [polish(p, bool(item)) for p in points]
        if any(day in _plain(f"{title} {logline} {hook}") for day in distant):
            continue                                                 # «روزِ درختکاری» وقتی دو ماه مانده: ایدهٔ امروز نیست
        if not item and _RESEARCH.search(_plain(joined)) and not _RESEARCH.search(said):
            continue                                                 # «تحقیقات نشان می‌دهد» بی منبع ادعای ساختگی است
        if topic and _ABOUT_US.search(_plain(f"{title} {logline}")) and not _ABOUT_US.search(said):
            continue                                                 # «چالش‌های تولید در شرایطِ اقتصادی» برای کشاورز: دربارهٔ ماست، نه به‌کارِ او
        k = bank.title_key(title)
        if k in seen:
            continue
        seen.add(k)
        if item:
            logline = f"{logline} (خبر: {real_news.credit(item)})"
        logline = "\n".join([logline, *(f"• {p}" for p in points)])     # خودِ نکته‌ها با ایده می‌مانند: کارت، کپشن، موشن و تقویم همه همین متن را می‌گیرند
        channel = _clean(raw.get("channel")).lower()
        tags = raw.get("tags") if isinstance(raw.get("tags"), list) else []
        out.append(bank.normalize({"category": cat, "format": fmt, "channel": channel if channel in CHANNELS else DEFAULT_CHANNEL, "tags": tags[:6],
                                   "title": title, "logline": logline, "hook": hook, "shoot": shoot,
                                   "cta": cta, "news": item}))
        out[-1]["formula"] = "ai"
        if len(out) >= limit + SPARE:
            break
    subject = real_news.words_of(topic.split(" برای ")[0])            # پایدار: اول ایده‌ای که خودِ محتوا را دارد و از همان موضوع می‌گوید
    out.sort(key=lambda i: ("\n• " not in i["logline"], -sum(w in real_news.plain(f"{i['title']} {i['logline']} {i['hook']}") for w in subject)))
    return out[:limit]


def news_formulas(news: list[dict], count: int, taken: set[str]) -> list[dict]:
    """ایدهٔ خبری وقتی هوش مصنوعی در دسترس نیست: تیترِ واقعی با منبع، و جای خالیِ نکتهٔ خودِ فروشگاه. ورودی: خبرها، تعداد، عنوان‌های موجود؛ خروجی: ایده‌ها."""
    out = []
    for n, item in enumerate(news):
        title = fill.clip_phrase(item["title"], 10, 90) or item["title"][:90]
        if bank.title_key(title) in taken or len(out) >= count:
            continue
        out.append(bank.normalize({
            "category": "tips", "format": ("story", "reel", "carousel")[n % 3], "channel": DEFAULT_CHANNEL, "tags": ["خبر"], "title": title, "hook": item["title"],
            "logline": f"خبر را در یک جمله بگویید و زیرش نکتهٔ خودتان را بنویسید: [نکتهٔ عملیِ شما برای مخاطب]. (خبر: {real_news.credit(item)})",
            "shoot": _OWN_SHOT, "cta": "نظرتان را بنویسید", "news": item}))
        out[-1]["formula"] = "news"
    return out


# ───────────────────────────── جمع‌بندی

def generate(store, *, category: str = "", count: int = 5, topic: str = "", instruction: str = "", facts: list[str] | None = None, product=None,
             use_ai: bool = True, variation: int = 0, ask=None, ctx: dict | None = None, today: _dt.date | None = None,
             find_news=None) -> dict:
    """⇒ {via, ai:{tried, ok, label, reason}, message, ideas[] (ذخیره‌نشده), category}. ``ask`` تزریق‌پذیر است (آزمون)."""
    if category and category not in CATEGORIES:
        raise ValueError("دستهٔ نامعتبر است.")
    count = max(1, min(MAX_IDEAS, int(count or 5)))
    parts = [_clean(p) for p in formulas.topic_parts(str(topic or "")[:200])]
    if len(parts) > 1 and count > 1:
        return _generate_parts(store, parts[:count], category=category, count=count, instruction=instruction, facts=facts, product=product, use_ai=use_ai,
                               variation=variation, ask=ask, ctx=ctx, today=today, find_news=find_news)
    topic = _clean(topic)[:200]
    instruction = _clean(instruction)[:500]
    facts = [_clean(f)[:240] for f in (facts or []) if _clean(f)][:5]
    ctx = ctx or fill.context(store, product)
    all_rows = bank.all_ideas(store, ctx, today)
    liked = [r for r in all_rows if r["favorite"] and (not category or r["category"] == category)] or [r for r in all_rows if r["favorite"]]
    taken = bank.existing_titles(store, ctx)
    # عنوان‌های موجودِ همین دسته (و بعد بقیه) برای اینکه مدل تکرار نکند
    titles = [r["filled"]["title"] for r in all_rows if not category or r["category"] == category] + [r["filled"]["title"] for r in all_rows if category and r["category"] != category]
    names = default_product_names(store, variation) if (product is None and (not topic or formulas.is_angle(topic))) else []
    source = source_text(store, product, topic, instruction, facts, names)

    ai_info = {"tried": False, "ok": False, "label": "", "reason": ""}
    ideas: list[dict] = []
    # موضوعِ خبری ⇒ خبرهای واقعیِ همین روزها از خبرگزاری‌ها؛ مدل فقط از همان‌ها می‌نویسد
    news = (find_news or real_news.latest)(f"{topic} {instruction}", getattr(store, "description", "") or "") if use_ai and real_news.wants_news(topic, instruction) else []
    if use_ai:
        ai_info["tried"] = True
        try:
            prompt = build_prompt(store=store, product=product, category=category, count=count + SPARE, topic=topic, instruction=instruction, facts=facts,
                                  liked=liked, existing_titles=titles, product_names=names, today=today, news=news)
            parsed, info = (ask or ai.default_ask)(store, prompt, SYSTEM)
            ideas = clean_ai_ideas(parsed, category=category, source=source, taken=taken, limit=count, today=today, news=news, topic=topic)
            ai_info.update(ok=bool(ideas), label=str((info or {}).get("label") or ""))
            if not ideas:
                ai_info["reason"] = "هوش مصنوعی جوابِ قابل‌استفاده نداد."
        except ai.AIUnavailable as exc:
            ai_info["reason"] = str(exc)[:300]
            ai_info["parkable"] = bool(getattr(exc, "parkable", False))         # با صبر درست می‌شود ⇒ view «در صف» می‌گذارد (compute.deferred)
        except Exception as exc:  # noqa: BLE001 — هیچ خطایی نباید «ایده بساز» را از کار بیندازد
            logger.exception("ideabank: AI path crashed")
            ai_info["reason"] = f"خطای پیش‌بینی‌نشده در هوش مصنوعی: {exc}"[:300]

    via = "formula"
    if ideas:
        via = "ai"
        if len(ideas) < min(3, count) and not news:                  # کنارِ ایدهٔ خبریِ واقعی، فرمولِ آمادهٔ بی‌خبر نمی‌نشیند
            have = set(taken) | {bank.title_key(i["title"]) for i in ideas}
            ideas += formulas.rule_ideas(ctx=ctx, topic=topic, product_name=getattr(product, "name", ""), facts=facts, category=category,
                                         count=count - len(ideas), variation=variation, liked=liked, taken=have, source=source, today=today,
                                         product_names=names)
            via = "mixed"
        ideas = ideas[:count]
    elif news and (ready := news_formulas(news, count, set(taken))):
        ideas = ready
    else:
        ideas = formulas.rule_ideas(ctx=ctx, topic=topic, product_name=getattr(product, "name", ""), facts=facts, category=category, count=count,
                                    variation=variation, liked=liked, taken=taken, source=source, today=today, product_names=names)
    if not ideas:
        raise IdeaPoolExhausted("برای این درخواست ایدهٔ تازه‌ای نمانده؛ موضوعِ دیگری بنویسید، دستهٔ دیگری را امتحان کنید یا چند واقعیتِ برند اضافه کنید.",
                                ai=ai_info)

    if via == "ai":
        message = "ایده‌ها را هوش مصنوعی نوشت" + (f" ({ai_info['label']})" if ai_info["label"] else "") + "؛ همه را پیش از انتشار با واقعیتِ فروشگاهتان تطبیق بدهید."
        if news:
            message = "این ایده‌ها بر پایهٔ خبرهای واقعیِ همین روزهاست. منبعِ هر خبر زیرش هست؛ پیش از انتشار یک بار بازش کنید."
    elif via == "mixed":
        message = "چند ایده از هوش مصنوعی آمد و بقیه از فرمول‌های آمادهٔ فارسی تکمیل شد."
    elif use_ai:
        why = ai_info["reason"].split("؛")[0].strip()          # فقط علتِ اول (سرور خاموش، اعتبار تمام)؛ دلیلِ کاملِ همهٔ مسیرها در ai.reason می‌ماند
        message = away(why) + "؛ فعلاً ایده‌های آمادهٔ فارسی را گذاشتیم. وقتی هوش مصنوعی برگردد همین دکمه پیشنهادهای هوشمند می‌دهد."
    else:
        message = "ایده‌ها از فرمول‌های آمادهٔ فارسی ساخته شد (هوش مصنوعی خاموش بود)."
    return {"via": via, "ai": ai_info, "message": message, "ideas": ideas, "category": category, "topic": topic}


def _generate_parts(store, parts: list[str], *, count: int, **kw) -> dict:
    """موضوعِ چندبخشی: برای هر بخش جدا ایده می‌سازد و یکی در میان کنارِ هم می‌گذارد. ورودی: بخش‌ها، تعدادِ کل، بقیهٔ ورودی‌های ``generate``؛ خروجی: همان شکل.

    بخشی که ایدهٔ تازه ندارد کنار می‌رود؛ اگر هیچ بخشی نداشت همان IdeaPoolExhausted بالا می‌رود. پیام و وضعِ هوش مصنوعی از بخشی می‌آید که جواب داده."""
    share, extra = divmod(count, len(parts))
    results, last = [], None
    for i, part in enumerate(parts):
        try:
            results.append(generate(store, topic=part, count=share + (i < extra), **kw))
        except IdeaPoolExhausted as exc:
            last = exc
    if not results:
        raise last
    ideas, seen = [], set()
    for row in itertools.zip_longest(*(r["ideas"] for r in results)):
        for idea in row:
            key = bank.title_key(idea["title"]) if idea else ""
            if idea and key not in seen:
                seen.add(key)
                ideas.append(idea)
    best = next((r for r in results if r["ai"].get("ok")), results[0])
    via = best["via"] if len({r["via"] for r in results}) == 1 else "mixed"
    message = best["message"] if via == best["via"] else "برای هر بخشِ موضوع جدا ایده آوردیم؛ بخشی را هوش مصنوعی نوشت و بخشی از فرمول‌های آمادهٔ فارسی است."
    return {**best, "via": via, "message": message, "ideas": ideas[:count], "topic": "؛ ".join(parts)}


def deferred_generate(store, *, category: str = "", count: int = 5, topic: str = "", instruction: str = "", facts=None, product_id=None, variation: int = 0,
                      save: bool = True, _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): همان generate_and_save با هوش مصنوعیِ واقعی؛ جواب = همان JSON ِ view."""
    product = None
    if product_id:
        from apps.products.models import Product

        product = Product.objects.filter(store=store, pk=int(product_id)).first()
    kw = dict(category=category, count=count, topic=topic, instruction=instruction, facts=list(facts or []), product=product, use_ai=True,
              variation=variation, ctx=fill.context(store, product))
    result = generate(store, **kw)
    if not save or result.get("via") not in ("ai", "mixed"):
        return result                                       # هنوز بی هوش مصنوعی ⇒ در صف می‌ماند؛ ایده‌های قاعده‌ای همان بارِ اول ذخیره شده‌اند
    return save_result(store, result, ctx=kw["ctx"])


def generate_and_save(store, **kw) -> dict:
    """مثلِ ``generate`` ولی ایده‌ها را به‌عنوانِ ایده‌های خودِ فروشگاه ذخیره می‌کند (عنوانِ تکراری رد می‌شود)."""
    return save_result(store, generate(store, **kw), ctx=kw.get("ctx") or fill.context(store, kw.get("product")))


def save_result(store, result: dict, *, ctx) -> dict:
    """نتیجهٔ ``generate`` را در بانکِ ایدهٔ فروشگاه ذخیره می‌کند. ورودی: store، result، ctx؛ خروجی: همان result با ideas/saved/skipped."""
    made = len(result["ideas"])
    saved = bank.add_generated(store, result["ideas"], ctx=ctx)
    result.update(ideas=saved, saved=len(saved), skipped=made - len(saved))
    return result
