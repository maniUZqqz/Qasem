"""کپشنی که سفارشش «یک عادت» یا «یک نکته» است: همان یکی، کامل. موقعیتِ آشنا، خودِ نکته، راهِ شروع و چیزی که عوض می‌شود.

چرا: برای «یک عادتِ کوچکِ صبح» مدل سه عادتِ گذرا نوشت («هدف تعیین کنید، مدیتیشن کنید، سپاسگزاری هم خیلی مهم است»؛ کپشنِ ۱۰۱ چغر، ۱۴۰۵/۱۰/۰۶).
خواننده برای یک کارِ مشخص آمده که همین امروز بتواند شروعش کند.

استفاده: `apps.content.tasks._one_tip`؛ متن در `story` نکته می‌ماند و `prompts.captions` آن را متنِ میانی می‌کند. آزمون: `services/tests_tips.py`.
"""
import re

from .tips import TIPS_SYSTEM as SYSTEM, topic

PROMPT_ID = "content_one_tip"
PROMPT_VERSION = "1"
_LATIN = re.compile(r"[A-Za-z]{3,}")
#: «دیگر نیازی به تنظیماتِ پیچیده نیست» (کپشنِ ۱۰۷ اباوان): قولی که داده‌ای پشتش نیست
_NO_NEED = re.compile(r"دیگر (?:هیچ )?نیازی به|برای همیشه|هرگز دوباره")
_KEYS = {"hook": (5, 22), "how": (10, 48), "change": (6, 28)}
#: «به مرور زمان، متوجه خواهند شد که خوابیدن آسان‌تر شده» (کپشنِ ۱۱۱ چغر): جمله با خودِ خواننده است، نه با دیگران
_THEY = re.compile(r"((?:^|[،؛.]\s*)(?:کم ?کم )?متوجه )(خواهند شد|می[\u200c ]?شوند)")


def _to_you(line: str) -> str:
    """فعلِ «متوجه شدن» را به خواننده برمی‌گرداند. ورودی/خروجی: جمله."""
    return _THEY.sub(lambda m: m.group(1) + ("خواهید شد" if m.group(2).startswith("خواهند") else "می‌شوید"), line)


def _same_words(a: str, b: str) -> int:
    """بلندترین رشتهٔ واژه‌های پشتِ‌سرِهم که در هر دو جمله هست. ورودی: دو جمله؛ خروجی: تعدادِ واژه."""
    from difflib import SequenceMatcher

    from services.research.news import plain

    x, y = (re.sub(r"[^\w\s]", " ", plain(t)).split() for t in (a, b))
    return SequenceMatcher(None, x, y, autojunk=False).find_longest_match(0, len(x), 0, len(y)).size


def build(objective: str, tip: str, refused: list[str] | None = None) -> str:
    """پرسشِ متنِ یک نکته. ورودی: سفارش، نکتهٔ برگزیده، ایرادهای جوابِ قبلی؛ خروجی: پرامپت."""
    again = ("\nYour last answer was refused: " + "; ".join(refused) + ". Fix exactly that.") if refused else ""
    return (
        f"A Persian social post teaches exactly ONE thing: «{tip}»\nThe order was: {topic(objective)}\n\n"
        'Return JSON: {"hook": "...", "how": "...", "change": "..."}\n'
        "- hook: one Persian sentence, 6 to 18 words: the everyday moment in which the reader feels the problem this solves. No greeting, no small talk, no «آیا می‌دانید». Speak of the reader's day or work; never describe the tool or product itself as noisy, weak or faulty.\n"
        "- how: one or two Persian sentences, 14 to 40 words: how to do this ONE thing the first time: where, with what, and what to do on a day it is forgotten. No second habit and no other advice.\n"
        "- change: one Persian sentence, 8 to 22 words: what gets easier after doing it for a while. Honest: no number, no promise about the body, money or success.\n"
        "Polite written Persian («کنید»، not «کنین»). Do not repeat the sentence of the thing itself, never say something is important or a key, name no shop, app or product." + again)


def read(answer, tip: str, facts: str = "") -> tuple[dict, list[str]]:
    """جواب را می‌سنجد. ورودی: جوابِ مدل، نکته، دانسته‌های کالا (`poster_copy.facts`)؛ خروجی: (متن‌ها یا {}، ایرادها)."""
    good, bad = parts(answer, tip, facts)
    return ({} if bad else good), bad


def parts(answer, tip: str, facts: str = "") -> tuple[dict, list[str]]:
    """پاره‌های درستِ یک جواب. ورودی: مثلِ `read`؛ خروجی: (پاره‌های پذیرفته، ایرادها).

    کلیدِ `whole` = «چطور»ی که خودِ نکته را هم گفته: کنارِ نکته تکرار است، ولی به‌جای آن می‌نشیند. تا ۱۲/۲۷ همین تکرار کلِ جواب را رد می‌کرد
    و کپشنِ «یک عادتِ شب» با سه عادت بیرون آمد (کپشنِ ۱۰۸ چغر)."""
    from apps.content import caption_rules as rules

    said = {k: _to_you(re.sub(r"\s+", " ", str((answer or {}).get(k) or "")).strip()) if isinstance(answer, dict) else "" for k in _KEYS}
    bad, good = [], {}
    for key, (low, high) in _KEYS.items():
        line = said[key]
        if not low <= len(line.split()) <= high or _LATIN.search(line):
            bad.append(f"«{key}» must be a full Persian sentence of {low} to {high} words")
        elif rules.hollow(line) or rules.cliche(line):
            bad.append(f"«{key}» is a worn-out sentence; say the concrete thing")
        elif rules.claim_problem(line, facts) or _NO_NEED.search(line):
            bad.append(f"«{key}» claims something about the product that its data does not say; speak only of the reader's own work")
        elif rules.body_advice(line):
            bad.append(f"«{key}» gives a body movement; stay with the habit itself")
        else:
            good[key] = line
    # «سه هدفِ کوچک بنویسید» دو بار پشتِ هم (کپشنِ ۱۰۵ چغر)؛ «از ساعت سه بعد از ظهر …» با واژه‌های دیگر هم همان تکرار است (کپشنِ ۱۱۱)
    if "how" in good and (rules.similarity(said["how"], tip) > 0.8 or rules.says(said["how"], tip) or _same_words(said["how"], tip) >= 5):
        bad.append("«how» repeats the sentence of the thing itself; do not say it again, say where it is done, with what object, and what to do on a day it is forgotten")
        good["whole"] = good.pop("how")
    return good, bad


def text(said: dict, tip: str) -> str:
    """متنِ آمادهٔ کپشن. ورودی: پاره‌ها (`read` یا جمع‌شدهٔ `parts`)، نکته؛ خروجی: متن. پاره‌ای که نیست جا نمی‌گذارد."""
    end = lambda s: s if re.search(r"[.!؟…:]$", s) else f"{s}."      # noqa: E731
    middle = [end(str(tip)), end(said["how"])] if said.get("how") else [end(said.get("whole") or str(tip))]
    return "\n\n".join(x for x in (end(said["hook"]) if said.get("hook") else "", "\n".join(middle), end(said["change"]) if said.get("change") else "") if x)
