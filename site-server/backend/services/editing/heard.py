"""تصحیحِ املای گفتارِ شنیده‌شده، بی عوض کردنِ حرفِ گوینده: `repair(words, store=…)` واژه‌های زمان‌دار را می‌گیرد و همان‌ها را با املای درست،
نیم‌فاصله و نشانهٔ جمله پس می‌دهد.

چرا: مدلِ شنیدن (Whisper) هم‌صداها را غلط می‌نویسد و نیم‌فاصله ندارد؛ ویدیوی اباوان «موزره باقو و گل خانه» و ویدیوی چغر «شروع را یگانست»
زیرنویس شد (۱۴۰۵/۱۰/۰۵). مدلِ متن با واژه‌های خودِ فروشگاه املا را پیشنهاد می‌دهد و این‌جا فقط پیشنهادِ **هم‌صدا** پذیرفته می‌شود؛ واژهٔ تازه،
حذفِ واژه و عوض شدنِ عدد، نفی و زمانِ فعل رد می‌شود (قاعده: `respell.pairs`، با InstAI یکی). مدل در دسترس نبود ⇒ همان واژه‌های خام (زیرنویس هیچ‌وقت برای این مرحله نمی‌ماند).
"""
from __future__ import annotations

import logging
import re
from difflib import SequenceMatcher

from . import respell

logger = logging.getLogger(__name__)

#: بیشترین واژه‌ای که یک گفتار برای تصحیح می‌فرستد (گفتارِ خیلی بلند کارت را چند دقیقه می‌گیرد) و اندازهٔ هر پرسش
MAX_WORDS, BATCH = 900, 130

#: حرف‌های هم‌صدا و نزدیک به هم یکی می‌شوند؛ ع و همزه خوانده نمی‌شوند
_SOUND = str.maketrans({"غ": "ق", "ذ": "ز", "ض": "ز", "ظ": "ز", "ص": "س", "ث": "س", "ح": "ه", "ط": "ت", "پ": "ب", "آ": "ا", "أ": "ا", "إ": "ا",
                        "ي": "ی", "ى": "ی", "ئ": "ی", "ك": "ک", "گ": "ک", "ۀ": "ه", "ة": "ه", "ؤ": "و", "ع": None, "ء": None, "ٔ": None})
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_NOT_LETTER = re.compile(r"[^\w]|_", re.UNICODE)
_TAIL = re.compile(r"[.!?؟…،؛:]+$")

SYSTEM = "تو ویراستارِ زیرنویسِ فارسی هستی. فقط املای درستِ همان حرفی را می‌نویسی که گفته شده است و فقط JSON می‌دهی."
PROMPT = """متنِ زیر را یک نرم‌افزار از روی صدا نوشته است. واژه‌های هم‌صدا را با املای غلط نوشته، چند واژه را به هم چسبانده یا از وسط بریده، و نیم‌فاصله و نشانه ندارد.
همان متن را با املای درست بنویس:
- همان واژه‌هایی که شنیده می‌شود؛ واژه‌ای اضافه، کم یا با مترادفش عوض نکن و جمله را زیباتر نکن.
- هر واژهٔ بی‌معنی را با واژهٔ هم‌صدایی عوض کن که در این جمله معنی می‌دهد. چند مثال: «موزره» ⇐ «مزرعه»، «استلام» ⇐ «استعلام»، «موردن زر» ⇐ «مورد نظر»، «را یگانست» ⇐ «رایگان است»، «کتابو دفتر» ⇐ «کتاب و دفتر»، «باقدار» ⇐ «باغدار».
- نیم‌فاصله را درست بگذار (می‌بینید، برنامه‌ات، گلخانه‌دارها)، میانِ چیزهای پشتِ هم «،» و آخرِ هر جملهٔ کامل نقطه یا «؟».
- عددها را همان‌طور که هست بنویس.
{shop}
متنِ شنیده‌شده:
{text}

جواب فقط این JSON است: {{"text": "…"}}"""


def sound(text: str) -> str:
    """صورتِ «صدایی»ِ یک متن: بی فاصله و نشانه، هم‌صداها یکی. ورودی: متن؛ خروجی: رشتهٔ حرف‌ها."""
    return _NOT_LETTER.sub("", str(text or "").lower().translate(_SOUND).translate(_DIGITS))


def alike(a: str, b: str) -> float:
    """شباهتِ صدای دو متن از ۰ تا ۱؛ عددِ متفاوت ⇒ ۰."""
    x, y = sound(a), sound(b)
    if re.sub(r"\D", "", x) != re.sub(r"\D", "", y):
        return 0.0
    if not x or not y:
        return 0.0
    return SequenceMatcher(None, x, y, autojunk=False).ratio()


def shop_words(store, limit: int = 40) -> list[str]:
    """نام‌هایی که در گفتارِ این فروشگاه شنیده می‌شود: برند، دسته‌ها و کالاها (بی‌تکرار). خطای دیتابیس ⇒ هر چه تا آن‌جا جمع شده."""
    if store is None:
        return []
    out: list[str] = []
    try:
        out += [getattr(store, "brand_name_fa", ""), getattr(store, "name", ""), getattr(store, "business_type", "")]
        out += list(store.categories.values_list("name", flat=True)[:12])
        out += list(store.products.order_by("-id").values_list("name", flat=True)[:limit])
    except Exception as exc:  # noqa: BLE001 — واژه‌نامه کمک است، نه شرط
        logger.debug("shop words: %s", exc)
    clean = (re.sub(r"\s+", " ", str(x or "")).strip()[:60] for x in out)
    return list(dict.fromkeys(x for x in clean if x))[:limit]


def own_lines(store) -> list[str]:
    """جمله‌هایی که فروشگاه خودش ثبت کرده و گوینده عیناً می‌گوید: شعار و دعوت (سه واژه به بالا، بی‌نشانی). خروجی: متن‌ها؛ خطا ⇒ تهی."""
    if store is None:
        return []
    try:
        from apps.brandchar import persona_store

        data = getattr(persona_store.get(store), "data", None) or {}
        out = [data.get("tagline"), *(data.get("catchphrases") or [])]
    except Exception as exc:  # noqa: BLE001 — شعار کمک است، نه شرط
        logger.debug("own lines: %s", exc)
        return []
    clean = (re.sub(r"\s+", " ", str(x or "")).strip(" .،!") for x in out)
    return list(dict.fromkeys(x for x in clean if 3 <= len(x.split()) <= 12 and "/" not in x))


#: شعار سه واژه یا بیشتر است؛ پس شباهتِ لازم بالاتر از یک واژهٔ تنهاست
SAME_LINE = 0.86


def own_spelling(words: list[dict], lines: list[str]) -> tuple[list[dict], int]:
    """شعارِ ثبت‌شده هر جا گفته شده با املای خودِ فروشگاه نوشته می‌شود. ورودی: واژه‌ها، ``own_lines``؛ خروجی: (واژه‌ها، شمارِ جاها).

    «با چغر چغر تر شو» را مدلِ شنیدن «با چقره چقره ترشو» و مدلِ متن «چغر ترشبو» نوشت (۱۲/۲۶)؛ این‌جا هیچ حدسی لازم نیست، جملهٔ درست را داریم."""
    count = 0
    for line in lines:
        wanted, k = line.split(), 0
        while k < len(words):
            best = (0.0, 0)
            for n in range(max(2, len(wanted) - 2), len(wanted) + 3):
                if k + n <= len(words):
                    best = max(best, (alike(" ".join(w["w"] for w in words[k:k + n]), line), n))
            score, n = best
            # یک واژه جلوتر بهتر می‌نشیند ⇒ صبر کن؛ وگرنه واژهٔ پیش از شعار هم خورده می‌شود
            ahead = max((alike(" ".join(w["w"] for w in words[k + 1:k + 1 + m]), line) for m in range(max(2, len(wanted) - 2), len(wanted) + 3)
                         if k + 1 + m <= len(words)), default=0.0)
            if score >= SAME_LINE and score >= ahead:
                span = words[k:k + n]
                tail = _TAIL.search(span[-1]["w"])
                fresh = _retime(span, wanted)
                fresh[-1]["w"] += tail.group(0) if tail else ""
                count += [w["w"] for w in span] != [w["w"] for w in fresh]
                words = [*words[:k], *fresh, *words[k + n:]]
                k += len(fresh)
            else:
                k += 1
    return words, count


def about(store) -> str:
    """یک خط دربارهٔ فروشگاه و مخاطبش (واژه‌های رشتهٔ کارش همین‌جاست). خروجی: متن، یا رشتهٔ خالی."""
    parts = (re.sub(r"\s+", " ", str(getattr(store, k, "") or "")).strip() for k in ("description", "target_audience"))
    return " ".join(x for x in parts if x)[:420]


def hint(store, limit: int = 300) -> str:
    """یک خطِ کوتاه از نام‌های فروشگاه برای خودِ مدلِ شنیدن (`hotwords`). خروجی: متن، یا رشتهٔ خالی."""
    text = ""
    for word in shop_words(store, 24):
        if len(text) + len(word) + 2 > limit:
            break
        text += ("، " if text else "") + word
    return text


def _accept(old: list[dict], proposed: str) -> tuple[list[tuple[list[dict], list[str]]], int]:
    """تکه‌های عوض‌شده را یکی‌یکی می‌سنجد. خروجی: ([(واژه‌های شنیده، واژه‌های نهایی)…]، شمارِ تکه‌های پذیرفته).

    تا ۱۴۰۵/۱۰/۰۸ فقط «۷۸ در صد شباهتِ صدا» لازم بود و «نمی‌تواند ⇐ می‌تواند»، «ندارد ⇐ دارد» و «می‌شود ⇐ می‌شد» هم رد می‌شد؛ یعنی زیرنویس می‌توانست برعکسِ حرفِ گوینده شود."""
    new = [t for t in str(proposed or "").replace("«", "").replace("»", "").split() if sound(t)]
    a = [_NOT_LETTER.sub("", w["w"]) for w in old]
    b = [_NOT_LETTER.sub("", t) for t in new]
    out, good = [], 0
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        heard, wanted = old[i1:i2], new[j1:j2]
        if tag == "equal":
            out += [([w], [t]) for w, t in zip(heard, wanted)]
            continue
        at = i1
        for k, n, j, m in (respell.pairs([w["w"] for w in old], new, i1, i2, j1, j2) if tag == "replace" else []):
            out += [([w], [w["w"]]) for w in old[at:k]] + [(old[k:k + n], new[j:j + m])]
            good, at = good + 1, k + n
        out += [([w], [w["w"]]) for w in old[at:i2]]      # حذف یا جایگزینیِ ناهم‌صدا ⇒ همان که شنیده شد
    return out, good


def _retime(heard: list[dict], wanted: list[str]) -> list[dict]:
    """زمانِ واژه‌های تازه را از حرف‌های هم‌صدای واژه‌های شنیده می‌گیرد (دو واژه یکی شده یا یکی دو تا شده باشد هم درست است)."""
    # «را یگانست» ⇐ «رایگان است»: شمارِ واژه‌ها یکی است ولی مرزشان نه؛ پس تک‌تک هم باید هم‌صدا باشند
    if len(heard) == len(wanted) and all(alike(w["w"], t) >= 0.6 for w, t in zip(heard, wanted)):
        return [{**w, "w": t} for w, t in zip(heard, wanted)]
    marks: list[tuple[float, float]] = []             # زمانِ هر حرفِ شنیده
    letters = ""
    for w in heard:
        s = sound(w["w"]) or "-"
        step = (w["e"] - w["s"]) / len(s)
        marks += [(w["s"] + k * step, w["s"] + (k + 1) * step) for k in range(len(s))]
        letters += s
    target, owner = "", []
    for k, t in enumerate(wanted):
        s = sound(t)
        target += s
        owner += [k] * len(s)
    spans: list[list[float] | None] = [None] * len(wanted)
    for i, j, n in SequenceMatcher(None, letters, target, autojunk=False).get_matching_blocks():
        for d in range(n):
            s, e = marks[i + d]
            box = spans[owner[j + d]]
            spans[owner[j + d]] = [s, e] if box is None else [min(box[0], s), max(box[1], e)]
    begin, end = heard[0]["s"], heard[-1]["e"]
    out, cursor = [], begin
    for k, t in enumerate(wanted):
        nxt = next((x[0] for x in spans[k + 1:] if x), end)
        s, e = spans[k] if spans[k] else (cursor, nxt)
        s = begin if k == 0 else max(cursor, min(s, end))
        e = end if k == len(wanted) - 1 else max(s, min(e, end))
        out.append({"w": t, "s": round(s, 3), "e": round(e, 3)})
        cursor = e
    return out


def apply_text(words: list[dict], proposed: str) -> tuple[list[dict], int]:
    """پیشنهادِ مدل را روی واژه‌های زمان‌دار می‌نشاند. ورودی: واژه‌ها، متنِ پیشنهادی؛ خروجی: (واژه‌ها، شمارِ اصلاح)."""
    pieces, good = _accept(words, proposed)
    out: list[dict] = []
    for heard, wanted in pieces:
        out += _retime(heard, wanted)
    return out, good


def _persian(words: list[dict]) -> bool:
    """آیا گفتار بیشتر فارسی است؟ (زبانِ «خودکار» ممکن است انگلیسی شنیده باشد)"""
    text = "".join(w["w"] for w in words)
    return len(re.findall(r"[؀-ۿ]", text)) * 2 > len(text)


def _valid(parsed):
    """جوابِ مدل باید یک متنِ پر داشته باشد."""
    ok = isinstance(parsed, dict) and isinstance(parsed.get("text"), str) and bool(parsed["text"].strip())
    return ok, [] if ok else ["text"]


def repair(words: list[dict], *, store=None, ask=None, job=None) -> tuple[list[dict], bool]:
    """املای واژه‌های شنیده را درست می‌کند.

    ورودی: [{"w","s","e"}…]، فروشگاه، ask (تابعِ پرسش از مدلِ متن؛ پیش‌فرض `call_json`)؛ خروجی: (واژه‌ها، True اگر وارسی شد)."""
    from .captions import group_words

    if not words or len(words) > MAX_WORDS or not _persian(words):
        return words, False
    if ask is None:
        from .director.ai import call_json as ask
    # بریدن فقط سرِ مکث، تا جمله نصفه به مدل نرسد
    breaths = [g["words"] for g in group_words(words, max_chars=400, max_words=45, max_gap=0.9, max_dur=40.0)]
    names, facts = shop_words(store), about(store)
    shop = ("- نام‌های این فروشگاه را با همین املا بنویس (فقط جایی که گفته شده): " + "، ".join(names)) if names else ""
    shop += f"\n- دربارهٔ فروشگاه: {facts}" if facts else ""
    out: list[dict] = []
    checked = False
    while breaths:
        part: list[dict] = []
        while breaths and (not part or len(part) + len(breaths[0]) <= BATCH):
            part += breaths.pop(0)
        try:
            answer, info = ask(store, prompt=PROMPT.format(shop=shop, text=" ".join(w["w"] for w in part)), prompt_id="heard_fix",
                               validate=_valid, system=SYSTEM, job=job)
        except Exception as exc:  # noqa: BLE001 — تصحیح نباید زیرنویس را بیندازد
            logger.info("heard fix skipped: %s", exc)
            answer = None
        if not answer:
            out += part
            continue
        fixed, count = apply_text(part, str(answer["text"]))
        logger.info("heard fix: %s words, %s places corrected", len(part), count)
        out += fixed
        checked = True
    out, slogans = own_spelling(out, own_lines(store))
    return out, checked or bool(slogans)


def screen_text(text: str) -> str:
    """متنِ یک خطِ زیرنویس روی تصویر: نقطه و ویرگولِ آخرِ خط برداشته می‌شود («؟» و «!» می‌ماند)."""
    return re.sub(r"[.،؛:]+$", "", str(text or "").strip())
