"""نکته‌های آموزشی، پیش از کپشن و فیلم‌نامه: وقتی هدف «یک عادت»، «سه نکته» یا «چطور …» است، اول خودِ نکته‌ها نوشته و سنجیده می‌شوند.

چرا: مدلی که هم‌زمان باید سه طول متن، هشتگ و دعوت بنویسد، به‌جای نکته می‌گفت «داشتنِ برنامهٔ منظم مهم است» (کپشن‌های ۷۵ و ۸۰ چغر، ۱۴۰۵/۱۰/۰۶).
یک درخواستِ کوچکِ جدا که فقط نکته می‌خواهد، جوابِ مشخص می‌دهد؛ بعد همان نکته‌ها در پرامپتِ اصلی می‌آیند و اگر مدل ننوشتشان، کد می‌گذاردشان.

استفاده: `apps.content.tasks` (کپشن و فیلم‌نامه). معیارِ «نکتهٔ واقعی»: `apps.content.caption_rules.is_tip`. آزمون: `services/tests_tips.py`.
"""
import re

from services.ai.promise import promised_points

from .moves import Tip

TIPS_PROMPT_ID = "content_tips"
#: 9: هر نکته تصویرِ خودش را هم دارد، تا صحنهٔ فیلم همان کاری را نشان بدهد که گوینده می‌گوید
TIPS_PROMPT_VERSION = "9"
TIPS_SYSTEM = ("You are a practitioner with 20 years of hands-on work in the field you are asked about. You give short practical advice in natural, correct Persian. "
               "Answer only with the JSON.")
#: نمونهٔ پرامپت؛ اگر مدل همان را پس داد نکتهٔ این موضوع نیست
_EXAMPLE = "نیم ساعت پیش از خواب گوشی را در اتاقِ دیگر بگذارید."
_EXAMPLE_NAMED = "صافیِ یخچال را هر سه ماه یک بار با آبِ ولرم بشویید."
_LATIN = re.compile(r"[A-Za-z]{3,}")
#: کار با برنامه و سایت نکتهٔ موضوع نیست («اطلاعاتِ تجهیزات را در سیستم وارد کنید» جوابِ «یک عادت برای پیوسته ماندنِ تمرین» نبود؛ کپشنِ ۸۱)
_TOOL_USE = re.compile(r"(?:در|توی|با|از) (?:این |همین )?(?:سیستم|ابزار|نرم ?افزار|اپ|اپلیکیشن|پنل|سامانه|سایت|وب ?سایت|پلتفرم)\b(?! (?:آبیاری|گرمایش|سرمایش))|اطلاعات .{0,40}(?:وارد|ثبت) (?:کنید|نمایید)|توکن|ثبت ?نام")


#: بندی از سفارش که شکلِ پست را می‌گوید، نه موضوعش («؛ دعوت به ذخیرهٔ پست»). با آن، مدل هدف را «ذخیرهٔ پست» می‌فهمید
_FORM = re.compile(r"^\s*(?:و |با )?(?:دعوت به|دعوت برای|لحن|هشتگ|بدون هشتگ|کوتاه(?: و|$)|برای (?:اینستاگرام|تلگرام|لینکدین|استوری|ریلز))")


def topic(objective: str) -> str:
    """فقط موضوعِ پست، بی بندهای شکل و دعوت. ورودی/خروجی: متن؛ اگر چیزی نماند همان سفارش."""
    text = re.sub(r"^\s*(?:خبر|تازه|اخبار)\S*(?: [^\s،؛]+){0,4}? و (?=یک|دو|سه|چهار|پنج|نکته|ترفند)", "", objective or "")        # «خبرِ ورزشیِ روز و یک نکتهٔ تمرینی»: نکته‌ها دربارهٔ خبر نیستند
    kept = [c.strip() for c in re.split(r"[؛;.\n]", text) if c.strip() and not _FORM.search(c)]
    return "؛ ".join(kept) or str(objective or "")


#: شمرده‌ای که خودش نام دارد («سه حرکتِ کششی»، «دو اشتباه»)؛ «سه نکته» نام ندارد و همان نکتهٔ معمولی است
_NAMED = re.compile(r"حرکت|تمرین|اشتباه|باور|روش|گام|مرحله|قدم|قانون|نشانه|exercise|mistake|step", re.I)
_ORDINAL = re.compile(r"^(?:در )?(?:حرکت|تمرین|گام|مرحله|اشتباه|قدم|نکته|روش)\S*\s+(?:اول|دوم|سوم|چهارم|پنجم|ششم)\s*[،,:]\s*")


def names_things(objective: str) -> bool:
    """آیا سفارش چیزهای نام‌دار را می‌شمارد (هر نکته یکی از همان‌هاست) یا فقط چند نکته می‌خواهد؟"""
    return bool(promised_points(objective) and _NAMED.search(topic(objective)))


def wanted(objective: str) -> int:
    """چند نکته به متن می‌رسد: همان عددی که سفارش قول داده، وگرنه سه."""
    return max(3, min(5, promised_points(objective)))


def build_pick_prompt(objective: str, tips: list[str]) -> str:
    """پرسشِ دوم: کدام نکته‌ها واقعاً به همین هدف می‌رسانند. ورودی: سفارش، نکته‌های پاک‌شده؛ خروجی: str."""
    rows = "\n".join(f"{i}. {t}" for i, t in enumerate(tips, 1))
    if names_things(objective):
        return (
            f"A reader was promised exactly this: {topic(objective)}\n\nCandidates:\n{rows}\n\n"
            "Judge every candidate like a strict expert. First `why`: which one of the promised things does it name? Then `score` from 0 to 10: 9 or 10 = it names one such thing, a different one, "
            "and says correctly how it is done; 5 = the thing is right but unclear; 0 to 3 = general advice around the subject, wrong, unsafe, or the same thing as an earlier candidate.\n"
            'JSON: {"scores": [{"tip": 1, "why": "...", "score": 0}, ...]} with one row for every candidate.'
        )
    return (
        f"A reader wants exactly this: {topic(objective)}\n\nCandidate tips:\n{rows}\n\n"
        "Judge every tip like a strict expert. First `why`: in a few words, does doing it cause THAT result by itself? Then `score` from 0 to 10: "
        "9 or 10 = it directly causes the result; 5 = it helps a little; 0 to 3 = only healthy or nice in general, belongs to another topic, wrong or unclear.\n"
        'JSON: {"scores": [{"tip": 1, "why": "...", "score": 0}, ...]} with one row for every tip.'
    )


def picked(parsed, tips: list[str], objective: str) -> list[str]:
    """نکته‌های برگزیده، بالاترین نمره اول. ورودی: جواب، نکته‌ها، سفارش؛ خروجی: فهرست؛ جوابِ نامعتبر ⇒ همان ترتیبِ اول.

    مدل به هر نکته نمره می‌دهد. وقتی فقط «شمارهٔ بهترین‌ها» خواسته می‌شد، عددهای نمونهٔ پرامپت را پس می‌داد."""
    marks = {}
    for row in (parsed.get("scores") if isinstance(parsed, dict) and isinstance(parsed.get("scores"), list) else []):
        try:
            number, score = int(row["tip"]), float(row["score"])
        except (TypeError, KeyError, ValueError):
            continue
        if 0 < number <= len(tips):
            marks[number - 1] = score
    order = sorted((i for i, s in marks.items() if s >= 5), key=lambda i: (-marks[i], i))
    count = wanted(objective)
    if len(order) < min(2, len(tips)) or (promised_points(objective) and len(order) < min(count, len(tips))):
        order += [i for i in range(len(tips)) if i not in order]
    return [tips[i] for i in order][:count]


def build_tips_prompt(objective: str, field: str, max_words: int = 20) -> str:
    """پرامپتِ نکته‌ها. ورودی: هدفِ پست، معرفیِ کوتاهِ رشته (موضوعِ محصول، نه توضیحِ فروشگاه)، بلندترین نکته (فیلم: به اندازهٔ یک صحنه)؛ خروجی: str."""
    count = wanted(objective)
    if names_things(objective):
        steps = (f"Step 2, `things`: the {count + 2} best known different things of exactly the kind the subject counts, each called by its own Persian name.\n"
                 f"Step 3, `tips`: one tip for each of them, for the person who will do it; `about` is its name. The tip names that ONE thing and says how it is done "
                 f"(form, from another subject: «{_EXAMPLE_NAMED}»). For a body movement say which part moves, in which direction and for how many seconds. A mistake is told as what to do instead. Do not number them, and add no general advice around them.\n")
        shape = '{"goal": "...", "things": ["...", "..."], "tips": [{"about": "...", "tip": "...", "picture": "..."}]}'
    else:
        steps = ("Step 2, `obstacles`: the four most common concrete reasons why people do not get that result, each in a few Persian words.\n"
                 f"Step 3, `tips`: {count + 3} different tips on exactly this subject, for the person who will do them (not for the shop, and not about the shop). "
                 "Each tip removes one of those obstacles, and `removes` names it.\n")
        shape = '{"goal": "...", "obstacles": ["...", "..."], "tips": [{"removes": "...", "tip": "...", "picture": "..."}]}'
    return (
        f"Subject of the post: {topic(objective)}\nBackground, only to know the field: {field[:400]}\n\n"
        "Step 1, `goal`: one short Persian sentence, the exact result the reader came for. Take it from the subject only, never from the background.\n"
        + steps +
        "Advice that is only healthy or good in general but belongs to "
        "another topic is wrong, unless the subject itself names that topic.\n"
        "Not one of them is about using a software, a site or a tool.\n"
        f"Every tip is ONE full Persian sentence of 7 to {max_words} words with a polite command verb (بنویسید، بگذارید، ببندید، …). It says exactly WHAT to do and also WHEN, "
        f"HOW LONG or HOW MANY. Example of the form, from another subject: «{_EXAMPLE}»\n"
        "The reader can do it today with things they already have. It is safe for a beginner and generally accepted in the field.\n"
        "`picture`: one short ENGLISH sentence, what a camera sees while one adult does exactly this tip: who, the visible action, the object in the hand, the place. No text, no screen, no paper with writing.\n"
        "Never write that something is important, needed or a key to success. No shop, app, brand or product name. No promise of a result. No question.\n"
        "JSON: " + shape
    )


#: تصویری که در صفحهٔ یک کسب‌وکارِ ایرانی دردسر دارد یا مدلِ تصویر آن را خراب می‌کشد (نوشته و صفحه‌نمایش)
_NOT_SHOWN = re.compile(r"\b(?:danc\w*|swimsuit|bikini|beach|pool|wine|beer|cocktail|kiss\w*|hugg?\w*|dogs?|phone|laptop|tablet|screen|app|spreadsheet|calendar|chart|sink|trash|garbage|dustbin|throw\w*|discard\w*)\b", re.I)


def clean_tips(raw, brand: str = "") -> list[str]:
    """نکته‌های واقعی از جوابِ مدل. ورودی: فهرستِ خام، نامِ فروشگاه؛ خروجی: list[Tip] (بی تکرار، با نقطهٔ پایان؛ `picture` = وصفِ انگلیسیِ همان کار)."""
    from apps.common.fatext import fa_text_digits, half_spaces
    from apps.content.caption_rules import is_tip
    from services.research.news import plain

    out: list[str] = []
    for row in raw if isinstance(raw, list) else []:
        picture = str(row.get("picture") or "").strip() if isinstance(row, dict) else getattr(row, "picture", "")
        picture = picture if len(picture.split()) >= 5 and not re.search(r"[\u0600-\u06ff]", picture) and not _NOT_SHOWN.search(picture) else ""
        row = row.get("tip") if isinstance(row, dict) else row
        text = re.sub(r"\s+", " ", str(row or "")).strip().lstrip("*•-–0123456789۰۱۲۳۴۵۶۷۸۹.) ").strip(" «»\"")
        text = half_spaces(fa_text_digits(_ORDINAL.sub("", text)))          # «حرکتِ اول، …»: ترتیب بعد از انتخاب عوض می‌شود
        if not 6 <= len(text.split()) <= 24 or _LATIN.search(text) or text.endswith(("؟", "?")) or not is_tip(text, brand) \
                or _TOOL_USE.search(plain(text)):
            continue
        if text.rstrip(".") in (_EXAMPLE.rstrip("."), _EXAMPLE_NAMED.rstrip(".")) or any(set(text.rstrip(".").split()) >= set(o.rstrip(".").split()) for o in out):
            continue
        out.append(Tip(text if text[-1] in ".!" else text + ".", picture))
    return out


def validate_tips(parsed, brand: str = "") -> tuple[bool, list[str]]:
    """دستِ‌کم دو نکتهٔ واقعی در جواب هست؟ نکته‌های پاک‌شده جای فهرستِ خام می‌نشینند (درجا). خروجی: (درست، ایرادها)."""
    tips = clean_tips((parsed or {}).get("tips") if isinstance(parsed, dict) else None, brand)
    if isinstance(parsed, dict):
        parsed["tips"] = tips
    return (True, []) if len(tips) >= 2 else (False, ["fewer than two usable tips"])


def with_tips(text: str, tips: list[str]) -> str:
    """نکته‌های سنجیده را به هدفِ پست در پرامپتِ اصلی می‌افزاید. ورودی: هدف (با خبر)، نکته‌ها؛ خروجی: str. بی‌نکته ⇒ همان."""
    if not tips:
        return text
    if len(tips) == 1 and getattr(tips[0], "story", ""):
        return (f"{text}\nThis post teaches exactly ONE thing. READY MEDIUM TEXT, already checked:\n«{tips[0].story}»\n"
                "Use it as the medium text. The short line, the long text, the hashtags and the CTA speak of this one thing only; add no second habit or tip.")
    return text + "\nCHECKED TIPS (the content of this post; use them as the points, almost word for word, and add no other advice):\n" + "\n".join(f"- {t}" for t in tips)
