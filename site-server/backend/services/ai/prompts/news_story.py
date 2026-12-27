"""متنِ کپشنِ خبری، پیش از کپشن: یک خبرِ مناسب برگزیده می‌شود، بعد «چه شد»، «درسِ همین خبر» و «کارِ امروز» نوشته و سنجیده می‌شوند.

چرا: مدلی که هم‌زمان سه طول متن و هشتگ و دعوت می‌نویسد، زیرِ خبرِ اسنوکرِ آسیا نوشته بود «با هدف‌گذاریِ دقیق به اهدافتان برسید» (کپشنِ ۱۰۰ چغر،
۱۴۰۵/۱۰/۰۶)؛ درسی که زیرِ هر خبری می‌نشیند، درسِ آن خبر نیست. یک پرسشِ کوچکِ جدا جوابِ مشخص می‌دهد (همان راهِ `prompts.tips`).

استفاده: `apps.content.tasks._news_story` متن را در کلیدِ ``story`` ردیفِ خبر می‌گذارد و `prompts.captions._tell_news` آن را می‌نشاند. آزمون: `services/tests_news.py`.
"""
import re

from services.research import news as real_news

PROMPT_ID = "content_news_story"
PROMPT_VERSION = "1"
SYSTEM = ("You write the news post of a professional Persian Instagram page: exact about the event, then one honest, specific thought for the followers. "
          "Natural, correct written Persian. Answer only with the JSON.")
_LATIN = re.compile(r"[A-Za-z]{3,}")
_DIGITS = re.compile(r"\d+")
#: نمونهٔ پرامپت؛ پس‌دادنِ همان، جوابِ این خبر نیست
_EXAMPLE = "این تیم پس از شکستِ بازیِ اول ترکیبش را عوض نکرد"


def build(objective: str, subject: str, rows: list[dict], refused: list[str] | None = None) -> str:
    """پرسشِ متنِ خبر. ورودی: سفارش، موضوعِ صفحه، ردیف‌های خبر، ایرادهای جوابِ قبلی؛ خروجی: پرامپت."""
    again = ("\nYour last answer was refused: " + "; ".join(refused) + ". Fix exactly that.") if refused else ""
    return (
        f"The page is about: {subject[:400]}\nThe order: {objective}\n\n{real_news.block(rows)}\n"
        "Return JSON: {\"pick\": 2, \"what\": \"...\", \"lesson\": \"...\", \"today\": \"...\"}\n"
        "- pick: the number of the ONE item whose story these followers can learn something from. Prefer an item that tells HOW something was reached.\n"
        "- what: one or two Persian sentences, 10 to 35 words: who did what, where. Only the names, words and numbers of that item.\n"
        "- lesson: one or two Persian sentences, 12 to 40 words. Name one thing that is IN THIS STORY (the final, a comeback, a young player, a repeated title, a team that stayed together) and "
        "say what the reader does differently in their own work because of it. If the sentence could stand under any other news, it is wrong. Never invent how the winners trained or what they said.\n"
        "- today: one Persian imperative sentence, 8 to 22 words: a small thing the reader can do today, with a time, a place or a count.\n"
        f"Example of a lesson for another story: «{_EXAMPLE}؛ شما هم بعد از یک هفتهٔ بد، برنامه را نگه دارید و فقط یک چیز را عوض کنید.»\n"
        "Do not mention the shop or its product, and do not say «مهم است», «کلید موفقیت», «باید تلاش کرد»." + again)


#: «چه شد» جملهٔ کامل است، با فعل؛ «محصولات قابل کشت در زمستان؛ راهنمای کشت زمستانه در ایران» فقط عنوان است (کپشنِ ۱۰۴ اباوان)
_HAS_VERB = re.compile(r"(?:(?<!\w)ن?می ?\S+|(?<!\w)(?:شده |کرده |داده |گرفته )?(?:است|اند|هستند|دارند?|(?:شد|کرد|بود|داد|رسید|زد|برد|ماند|آمد|آورد|خورد|خرید|ایستاد|افتاد|نهاد|رفت|گرفت|یافت|گفت|ساخت|"
                       r"باخت|داشت|گذاشت|گذشت|نوشت|پرداخت|انداخت|شکست|پیوست)(?:ند)?))[.!…]?$")


def read(answer, rows: list[dict], last: bool = False) -> tuple[dict, list[str]]:
    """جواب را می‌سنجد. ورودی: جوابِ مدل، ردیف‌ها، آیا بارِ آخر است (عنوانِ بی‌فعل هم پذیرفته می‌شود)؛ خروجی: (متن یا {}، ایرادها برای پرسشِ دوباره)."""
    from apps.content import caption_rules as rules

    if not isinstance(answer, dict):
        return {}, ["no JSON object"]
    said = {k: re.sub(r"\s+", " ", str(answer.get(k) or "")).strip() for k in ("what", "lesson", "today")}
    pick = answer.get("pick")
    row = rows[pick - 1] if isinstance(pick, int) and 1 <= pick <= len(rows) else None
    row = row if row and real_news.related(said["what"], row) else real_news.told(said["what"], rows)
    if row is None:
        return {}, ["«what» tells none of the listed items"]
    source = real_news.plain(f"{row.get('title')} {row.get('summary')}")
    bad = []
    if set(_DIGITS.findall(real_news.plain(said["what"]))) - set(_DIGITS.findall(source)) or not 6 <= len(said["what"].split()) <= 45:
        said["what"] = real_news.headline(row)                       # عددی که در خبر نیست هرگز چاپ نمی‌شود
    elif not last and not _HAS_VERB.search(real_news.plain(said["what"])):
        bad.append("«what» is only a title; write a full sentence with a verb that tells what happened or what was published")
    lesson = said["lesson"]
    if not 8 <= len(lesson.split()) <= 50 or _LATIN.search(lesson) or _EXAMPLE[:24] in lesson:
        bad.append("«lesson» must be one or two full Persian sentences about this story")
    elif rules.cliche(lesson) or rules.hollow(lesson):
        bad.append(f"«lesson» is a worn-out sentence («{lesson[:60]}»); say one concrete thing from the story")
    elif not real_news.words_of(f"{row.get('title')} {row.get('summary')}") & set(re.findall(r"\w+", real_news.plain(lesson))):
        bad.append("«lesson» names nothing of the story itself")
    if set(_DIGITS.findall(real_news.plain(lesson))) - set(_DIGITS.findall(source)):
        bad.append("«lesson» has a number that is not in the news")
    today = said["today"]
    if not 5 <= len(today.split()) <= 30 or not rules.is_tip(today) or rules.body_advice(today) or _LATIN.search(today):
        said["today"] = ""                                           # بی کارِ امروز هم متن کامل است؛ کارِ مبهم یا حرکتِ بدنیِ حدسی نه
    return ({} if bad else dict(said, row=row)), bad


def text(story: dict, row: dict) -> str:
    """متنِ آمادهٔ کپشن: چه شد + منبع، بعد درس و کارِ امروز. ورودی: خروجیِ read، ردیف؛ خروجی: متن."""
    end = lambda s: s if re.search(r"[.!؟…]$", s) else f"{s}."      # noqa: E731
    return f"{end(story['what'])}\n(منبع: {real_news.credit(row)})\n\n" + "\n".join(end(x) for x in (story["lesson"], story.get("today")) if x)
