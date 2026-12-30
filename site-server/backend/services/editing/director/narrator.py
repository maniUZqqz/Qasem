"""گویندهٔ تبلیغی که از فیلمِ واقعیِ گوشی ساخته می‌شود: متن را می‌نویسد (یا همان متنِ مالک را برمی‌دارد)، با صدای خودِ فروشگاه می‌خواند و طولِ
فیلم را با حرفش جور می‌کند.

چرا: تبلیغی که از شش فیلمِ گوشی ساخته شد (۱۴۰۵/۱۰/۰۹) تصویرِ واقعی داشت ولی هیچ‌کس چیزی نمی‌گفت؛ موتورِ برش جای گوینده را داشت (`adcut`) و فقط
«فیلم‌برداری با راهنما» آن را پر می‌کرد، نه تدوینِ خودکارِ پنل.

روند: `put` ← `text_of` (متنِ مالک ← مدل با سنجشِ ادعا ← نام و ویژگی‌ها و دعوت) ← `ctx.make_narration` (صدا، یک بار برای همهٔ نسخه‌ها) ← `brief["voice"]`
که `recipes` روی تایم‌لاین می‌گذارد. هیچ خطایی تدوین را نمی‌اندازد: فیلم بی گوینده تحویل می‌شود و دلیلش فارسی گفته می‌شود.
قاعده: گوینده چیزی نمی‌گوید که در دستورِ مالک یا دادهٔ کالا نیست (عدد، قیمت، تضمین، «بهترین»).
آزمون: `services/tests_narrator.py`.
"""
from __future__ import annotations

import logging
import math
import re

from .brief import PLATFORMS

logger = logging.getLogger(__name__)

PROMPT_ID = "video_ad_narrator"
#: تندیِ گویندهٔ تبلیغ: واژه در ثانیه (اندازهٔ صداهای فارسیِ خودمان ۲٫۱ تا ۲٫۵ بود)
WORDS_PER_SECOND = 2.2
#: گوینده کمی بعد از شروعِ تصویر حرف می‌زند، و فیلم کمی بعد از حرفش تمام می‌شود
START_AT = 0.35
TAIL = 1.0
#: این نوع‌ها خودشان حرف دارند (گفتگو، نظرِ مشتری)؛ گویندهٔ دوم روی حرفِ آدم می‌افتد
OWN_VOICE = ("polish", "testimonial")
MAX_OWNER_CHARS = 600
_DIGIT = re.compile(r"\d+")
_LATIN = re.compile(r"[A-Za-z]{2,}")


def product_of(store, *texts: str):
    """کالای فروشگاه که نامش در این متن‌ها آمده (دستورِ مالک، تیتر، نامِ رسانه‌ها)؛ بلندترین نام برنده است. خروجی: محصول یا None."""
    if store is None or not hasattr(store, "products"):
        return None
    from apps.common.fatext import normalize

    said = f" {normalize(' '.join(t for t in texts if t))} "
    best, size = None, 0
    for product in store.products.all()[:2000]:
        name = normalize(getattr(product, "name", "") or "")
        if len(name) > size and len(name) >= 3 and f" {name} " in said:
            best, size = product, len(name)
    return best


def _sentences(text: str) -> list[str]:
    """متن را به جمله می‌شکند."""
    return [s.strip() for s in re.split(r"(?<=[.!؟?])\s+|\n+", text or "") if s.strip()]


def honest(text: str, known: str, *, inquiry: bool = False) -> str:
    """جمله‌هایی که از دانسته‌ها بیرون زده‌اند (عددِ تازه، ادعا، کلیشه، واژهٔ لاتین، «بخرید» برای کالای بی‌قیمت) برداشته می‌شوند. خروجی: str."""
    from apps.common import fa_register, spelling
    from apps.common.fatext import en_digits, half_spaces, normalize
    from apps.content import poster_copy
    from apps.shoot.plan import _BUY_NOW

    numbers = set(_DIGIT.findall(en_digits(known)))
    out: list[str] = []
    for s in _sentences(re.sub(r"[«»\"“”*#_]+", " ", str(text or ""))):
        plain = normalize(s)
        if set(_DIGIT.findall(en_digits(s))) - numbers or poster_copy.unsupported(s, known) or (inquiry and _BUY_NOW.search(plain)):
            continue
        if any(w.lower() not in known.lower() for w in _LATIN.findall(s)) or plain in {normalize(x) for x in out}:
            continue
        out.append(s)
    said = re.sub(r"\s+", " ", " ".join(out)).strip()
    return fa_register.unify({"t": spelling.fix(half_spaces(said))})["t"] if said else ""


def shorten(text: str, words: int) -> str:
    """تا `words` واژه، فقط جمله‌های کامل؛ جملهٔ آخر (دعوت) می‌ماند و از میانه کم می‌شود. خروجی: str."""
    rows = _sentences(text)
    while len(rows) > 2 and sum(len(r.split()) for r in rows) > words:
        rows.pop(-2)
    return " ".join(rows)


def build_prompt(request: str, facts: str, words: int, cta: str) -> str:
    """پرامپتِ متنِ گوینده. ورودی: دستورِ مالک، دانسته‌ها، سقفِ واژه، دعوتِ پایان."""
    return "\n".join([
        "Write what the narrator SAYS over a short Persian advert that is cut from the owner's own phone footage of a real product.",
        f"What the owner asked for (Persian; words about cutting, music, length or platform are NOT the subject): {request[:500]}",
        f"Everything known about the product: {facts[:900]}",
        f"The last sentence invites, in this sense: {cta}",
        "",
        f"- {max(8, int(words * 0.7))} to {words} words in all, in 3 to 5 short sentences that are easy to say in one breath.",
        "- Sentence 1 starts from the buyer's own situation or need, not from «معرفی می‌کنیم» and not from a greeting. Then what the product is and does. Then the invitation.",
        "- The way one calm person talks to another: plain correct Persian, polite plural («کنید», «ببینید») from the first word to the last. No slogans, no exclamation marks.",
        "- Say only what is written above. No number, size, price, guarantee, comparison («بهترین», «ارزان‌ترین») or result that is not there.",
        "- Do not describe the pictures. No Latin letters, emoji, hashtags or quotation marks.",
        "",
        'Answer exactly: {"text": ""}',
    ])


def text_of(store, request: str, brief: dict, assets: list[dict], *, call=None, job=None) -> str:
    """متنِ گوینده: متنِ خودِ مالک (دست‌نخورده) ← نوشتهٔ مدل بعد از سنجش ← نام + ویژگی‌ها + دعوت. `call=None` ⇒ بی مدل. خروجی: str (شاید خالی)."""
    if brief.get("say"):
        return str(brief["say"]).strip()[:MAX_OWNER_CHARS]
    from apps.common.fatext import en_digits, normalize
    from apps.content import poster_copy
    from apps.products.pricing import product_is_inquiry
    from apps.shoot.plan import _CALL, _fallback_features, default_cta, default_voiceover

    points = [str(p) for p in brief.get("points") or []]
    product = product_of(store, request, brief.get("name") or "", brief.get("title") or "", *[str(a.get("title") or "") for a in assets])
    request = re.sub(r"\d+\s*(?:ثانیه|دقیقه|sec\w*|min\w*)\S*", " ", en_digits(request))      # the length of the film is not a fact about the product
    known = " ".join([poster_copy.facts(product) if product is not None else "", normalize(" ".join([request, *points, *(str(brief.get(k) or "") for k in ("name", "price", "cta", "brand"))]))])
    name = (getattr(product, "name", "") if product is not None else brief.get("name")) or ""
    if product is not None and not points:
        points = _fallback_features(product)
    inquiry = product is not None and product_is_inquiry(product)
    cta = default_cta(product) if product is not None else brief.get("cta") or "همین حالا سفارش بدهید"
    words = max(10, int((float(brief.get("duration") or 15) - START_AT - TAIL) * WORDS_PER_SECOND))
    if call is not None:
        # `known` is normalised for comparing («اب پاش»); the model reads the words as they are really written
        told = "؛ ".join(str(x).strip() for x in [name, *points, getattr(product, "short_description", ""), getattr(product, "description", ""), brief.get("price")] if str(x or "").strip())
        parsed, _info = call(store, prompt=build_prompt(request, told or "(only what the owner wrote above)", words, cta), prompt_id=PROMPT_ID, job=job,
                             validate=lambda p: (isinstance(p, dict) and len(str(p.get("text") or "").split()) >= 8, ["text must be the full Persian narration"]))
        said = honest(str((parsed or {}).get("text") or ""), known, inquiry=inquiry)
        body = [s for s in _sentences(said) if not _CALL.search(normalize(s))]
        if len(" ".join(body)) >= 25:                              # a call to action alone is not a narration
            if len(body) == len(_sentences(said)):
                said = said.rstrip(" .!") + ". " + cta.rstrip(" .!") + "."
            return shorten(said, int(words * 1.15))
    if not name and not points:
        return ""
    brief["plain_words"] = True                                     # `put` tells the owner that this is only the bare facts
    return default_voiceover(name, points, cta)


def put(store, request: str, brief: dict, assets: list[dict], an: dict, ctx, *, call=None, job=None) -> list[str]:
    """گوینده را می‌سازد و در `brief["voice"]` می‌گذارد (`recipes` آن را روی تایم‌لاین می‌نشاند). خروجی: جمله‌های فارسی برای مالک؛ `[]` یعنی همه‌چیز خوب بود."""
    if brief.get("recipe") in OWN_VOICE or an.get("has_speech"):
        return ["در همین فیلم کسی حرف می‌زند؛ گویندهٔ جدا گذاشته نشد تا دو صدا روی هم نیفتد."]
    if ctx.make_narration is None:
        return ["ساختنِ صدای گوینده اینجا در دسترس نیست؛ ویدیو بی گوینده ساخته شد."]
    try:
        text = text_of(store, request, brief, assets, call=call, job=job)
        if not text:
            return ["برای گوینده متنی نبود: نامِ کالا یا «متنِ گوینده: …» را در دستور بنویسید. ویدیو بی گوینده ساخته شد."]
        made = ctx.make_narration(text)
    except Exception as exc:  # noqa: BLE001 — یک گوینده هرگز تدوین را نمی‌اندازد
        logger.info("narration of the advert not made: %s", exc)
        return [f"صدای گوینده ساخته نشد ({str(exc)[:140]})؛ ویدیو بی گوینده ساخته شد."]
    seconds = float(made.get("seconds") or 0)
    brief["voice"] = {"ref": made["ref"], "seconds": round(seconds, 2), "at": START_AT, "text": text}
    most = int(PLATFORMS[brief["platform"]]["max"])
    brief["duration"] = min(most, max(int(brief["duration"]), math.ceil(START_AT + seconds + TAIL)))
    plain = "مدلِ نویسنده در دسترس نبود و گوینده فقط نام و ویژگی‌ها را گفت؛ متنِ بهتر را خودتان در «گوینده چه بگوید؟» بنویسید." if brief.pop("plain_words", False) and call is not None else ""
    return [x for x in (made.get("note"), plain) if x]


def steps_for(brief: dict, steps: list[dict], step) -> list[dict]:
    """گوینده را به نقشه‌ای می‌افزاید که خودش آن را نگذاشته (عکس‌ها، قبل و بعد…): پیش از موسیقی، و موسیقی زیرِ حرفش پایین می‌رود. خروجی: گام‌ها."""
    voice = brief.get("voice") or {}
    if not voice.get("ref") or any(s["tool"] == "add_voiceover" for s in steps):
        return steps
    at = next((i for i, s in enumerate(steps) if s["tool"] in ("add_music", "pick_music", "auto_mix", "set_loudness")), len(steps))
    out = steps[:at] + [step("add_voiceover", {"ref": voice["ref"], "at": float(voice.get("at") or 0)}, "گوینده")] + steps[at:]
    for s in out:
        if s["tool"] == "add_music":
            s["params"] = {**s["params"], "volume_db": min(-18, float(s["params"].get("volume_db") or 0)), "duck": True}
    return out
