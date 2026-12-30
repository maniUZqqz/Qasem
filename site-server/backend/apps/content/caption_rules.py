"""The caption prompt's own rules, enforced in code.

The caption prompt tells the model: at most 8 hashtags (LinkedIn 3), two to four
emoji (Telegram two, LinkedIn none), never two emoji in a row, a concrete call to
action, three lengths that say different things, the price exactly as given. A
model follows that most of the time and not always. Of the 33 Instagram captions
already stored for the Chagher store, 12 broke the hashtag rule, 9 the emoji
rule, one printed the prompt's own example word inside the PRICE
(«۳۰ نیم‌فاصله تومان»), two ended «برنامه خود را با ۲۵ توکن ساخته شود.» and one
had a medium and a long text that were the same paragraph.

`caption_guard` reads a stored caption and *says* what looks wrong, for the
owner. This module acts earlier, on the model's answer, in two ways:

* **fix what has one right answer** — cut the hashtag list to the cap, drop the
  duplicates («#چغر» twice, `برنامه_ورزشی` and `برنامه ورزشی`), cap and un-stack
  the emoji. Nothing here changes what the text says.
* **detect what only a better answer can fix** — an instruction word printed as
  copy, a price that is not the shop's, a CTA that is not a call to action,
  a medium text that is the long text. `validate_captions` sends these back to
  the next model, and on the last attempt keeps the text so the owner still gets
  a draft, with the problem named by `caption_guard` next to it.

Pure functions, no model and no database, so every rule is testable with the
real strings above and works when the AI is off.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: count_emoji، limit_emoji، limit_emoji_budget، clean_hashtags، instruction_leaks، amounts_in،
# allowed_amounts، own_words و 4 مورد دیگر
# وابسته به: common.fatext، content.hashtags
# توسط: services.ai.prompts.captions
# آزمون‌ها: content.tests_caption_rules
from __future__ import annotations

import re
from difflib import SequenceMatcher

from apps.common import sizes
from apps.common.fatext import en_digits, fa_digits, half_spaces, normalize

from . import hashtags as hashtag_tools

#: per platform: hashtags and emoji allowed in ONE caption, i.e. the whole object
#: the model returns for the platform (short + medium + long + cta together),
#: exactly as the prompt words it: «Instagram 2-4 per caption, Telegram at most 2,
#: LinkedIn none». The budget is shared between the texts, see `limit_emoji_budget`.
LIMITS = {
    "INSTAGRAM": {"hashtags": 8, "emoji": 4},
    "TELEGRAM": {"hashtags": 8, "emoji": 2},
    "LINKEDIN": {"hashtags": 3, "emoji": 0},
}

# ── emoji ────────────────────────────────────────────────────────────────────

_E = "[\U0001F300-\U0001FAFF☀-➿⭐⬆↔-↪⌚-⏿]"
_MARK = "(?:️|[\U0001F3FB-\U0001F3FF])*"
#: one emoji as a person sees it: 🏋️‍♂️ is five code points (and a flag two), one picture
_CLUSTER = re.compile(
    f"[\U0001F1E6-\U0001F1FF]{{2}}|{_E}{_MARK}(?:‍{_E}{_MARK})*"
)


def count_emoji(text: str) -> int:
    """تعدادِ ایموجی‌های متن (هر خوشهٔ ایموجی یکی).
    ورودی: text: str؛ خروجی: int.
    برمی‌گرداند: len (_CLUSTER.findall (text or ''))
    """
    return len(_CLUSTER.findall(text or ""))


def limit_emoji(text: str, max_n: int) -> str:
    """At most `max_n` emoji, and never two in a row (the prompt's rule).

    A run of emoji («🧠🏋️‍♂️🥗») keeps its first one. The rest is capped by
    dropping the later ones, so the hook at the start of a caption keeps its
    emoji and the trailing decoration goes.
    """
    text = text or ""
    out: list[str] = []
    pos = 0
    kept = 0
    prev_end = None
    changed = False
    for match in _CLUSTER.finditer(text):
        stacked = prev_end is not None and not text[prev_end:match.start()].strip()
        prev_end = match.end()
        if stacked or kept >= max_n:
            out.append(text[pos:match.start()])
            pos = match.end()
            if not stacked and "\n" in text[:match.start()] and not text[:match.start()].rsplit("\n", 1)[1].strip() and text[pos:pos + 1] == " ":
                out.append("•")                         # نشانهٔ سرِ خطِ فهرست بود؛ بی آن، سطر بی‌نشانه و با یک فاصلهٔ اضافه می‌ماند
            changed = True
        else:
            kept += 1
    if not changed:
        return text
    out.append(text[pos:])
    result = "".join(out)
    # tidy what the removal left behind: double spaces, a space before the full stop
    result = re.sub(r"[ \t]{2,}", " ", result)
    result = re.sub(r"[ \t]+([.!؟?،,؛:])", r"\1", result)
    lines = [line.rstrip() for line in result.split("\n")]
    for i in range(len(lines) - 2, -1, -1):              # «✅ … • … • …»: فهرستِ نیمه‌ایموجی یکدست می‌شود
        if lines[i + 1].startswith("• ") and _CLUSTER.match(lines[i]):
            lines[i] = "•" + lines[i][_CLUSTER.match(lines[i]).end():]
    return "\n".join(lines).strip()


def limit_emoji_budget(texts: dict, budget: int) -> dict:
    """`limit_emoji` over the texts of one caption with ONE shared budget.

    Each text keeps its first emoji before any text gets a second one (the hook
    of the short text, the closing emoji of the CTA), in the order the dict
    lists them, until `budget` is used up. «🧠🏋️‍♂️🥗» stacked at the end of a
    text is one emoji, as in `limit_emoji`.
    """
    clean = {key: limit_emoji(text, 99) for key, text in texts.items()}  # un-stack first
    have = {key: count_emoji(text) for key, text in clean.items()}
    keep = {key: 0 for key in clean}
    left = max(0, budget)
    progress = True
    while left > 0 and progress:
        progress = False
        for key in clean:
            if left > 0 and keep[key] < have[key]:
                keep[key] += 1
                left -= 1
                progress = True
    return {key: limit_emoji(text, keep[key]) for key, text in clean.items()}


# ── lines and points ─────────────────────────────────────────────────────────

_MARKDOWN_ITEM = re.compile(r"^[ \t]*(?:[*\-–—▪●◦·]|•)[ \t]+", re.MULTILINE)


def tidy_lines(text: str) -> str:
    """فهرست و تأکیدِ مارک‌داونیِ مدل به شکلی که اینستاگرام و تلگرام درست نشان می‌دهند: «* نکته» ⇒ «• نکته»، «**مهم**» ⇒ «مهم». ورودی/خروجی: str."""
    t = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", text or "")
    return half_spaces(re.sub(r"\n{3,}", "\n\n", _MARKDOWN_ITEM.sub("• ", t)).strip())


#: برچسبِ خالی یا وعده به‌جای خودِ نکته
_NOT_A_POINT = re.compile(r"یاد می ?دهد|یاد می ?ده|یاد می ?گیرید|محتوای آموزشی|کمک می ?کند|کمک می ?کنه|کمکتون|کمک میکنه")


#: واژهٔ کامل: «هنگامِ صبح» گام نیست و «فروش» روش نیست؛ فیلم‌نامهٔ ۴۹ اباوان به همین خاطر «نکته» گرفت و فشارِ ساختگی گفت
_TIPS = re.compile(r"(?<!\w)(?:عادت|نکته|ترفند|راهکار|روش(?!ن)|چطور|چگونه|آموزش|اشتباه|توصیه|گام|مرحله|یادگیری)"
                   r"|(?:یک|دو|سه|چهار|پنج|شش|هفت|ده|\d) (?:تا )?(?:حرکت|راه|قدم|کار|تمرین|پیشنهاد)\b")
#: دعوتی که صاحبِ فروشگاه خودش خواسته («دعوت به ذخیرهٔ پست»): (نشانه در سفارش، نشانه در جوابِ درست، جملهٔ آماده)
_ASKED = (
    (re.compile(r"ذخیره|سیو|\bsave\b"), re.compile(r"ذخیره"), "این پست را ذخیره کنید تا دمِ دستتان باشد."),
    (re.compile(r"(?:فرستادن|ارسال|اشتراک)(?: ?گذاشتن| ?گذاری)? .{0,12}(?:دوست|پست|دیگران|همکار|آشنا|هم ?تیمی|گروه|خانواده)|\bshare\b"), re.compile(r"بفرست|به اشتراک|ارسال"), "این پست را برای دوستی که به کارش می‌آید بفرستید."),
    (re.compile(r"کامنت|دیدگاه|نظر (?:دادن|بدهید|بگذارید|نوشتن)|\bcomment\b"), re.compile(r"کامنت|نظر|دیدگاه|بنویسید"), "تجربهٔ خودتان را زیرِ همین پست بنویسید."),
    (re.compile(r"دنبال ?کردن|دنبال کنید|فالو|\bfollow\b"), re.compile(r"دنبال|فالو"), "برای نکته‌های بعدی صفحه را دنبال کنید."),
)


def wants_tips(objective: str) -> bool:
    """هدف خودِ نکته را می‌خواهد («یک عادتِ کوچک»، «سه اشتباه»)، نه معرفیِ فروشگاه؟ ورودی: هدف؛ خروجی: bool."""
    return bool(_TIPS.search(normalize(objective or "")))


#: دعوتی که همیشه درست است؛ جای دعوتی که عددِ کالای دیگری را می‌گفت
PLAIN_CTA = "سؤالی دارید؟ همین‌جا پیام بدهید."


def foreign_number(cta: str, known: str) -> str:
    """عددی در دعوت که در داده‌های همین کالا نیست («همین حالا ۵۰ توکن را تهیه کنید» زیرِ محتوای آموزشی: از دعوتِ کالای دیگر آمده بود).
    ورودی: دعوت، همهٔ دانسته‌های کالا و سفارش؛ خروجی: عدد یا ''. نشانی و شمارهٔ تماس عدد شمرده نمی‌شود."""
    plain = lambda s: re.sub(r"(?<=\d)[,٬،](?=\d)", "", normalize(s or ""))      # noqa: E731
    mine = set(re.findall(r"\d+", plain(known)))
    text = re.sub(r"https?://\S+|\S+\.\S+/\S*|@\S+", " ", plain(cta))
    return next((n for n in re.findall(r"\d+", text) if n not in mine and len(n) < 7), "")


_BUY = re.compile(r"تهیه|خرید|بخرید|سفارش|فعال ?کنید|فعال ?سازی|پرداخت|دریافت")


def without_foreign_call(text: str, known: str, cta: str) -> str:
    """جملهٔ آخرِ متن اگر دعوت به خریدِ کالای دیگری است («همین حالا ۵۰ توکن را تهیه کنید») دعوتِ درست جایش می‌آید.
    ورودی: متن، همهٔ دانسته‌های کالا و سفارش، دعوتِ پذیرفته؛ خروجی: متن.

    چرا (۱۴۰۵/۱۰/۰۹): `foreign_number` همین جمله را از خانهٔ «دعوت» برمی‌داشت ولی تهِ متنِ بلند می‌ماند و همان به مشتری می‌رسید."""
    lines = (text or "").rstrip().split("\n")
    said = _SENTENCES.split(lines[-1])
    last = said[-1]
    if last.startswith("• ") or not _BUY.search(last.replace("\u200c", " ")) or not foreign_number(last, known):
        return text
    keep = "\n".join([*lines[:-1], " ".join(said[:-1])]).rstrip()
    if not keep:
        return text
    return keep if not cta or cta in keep else f"{keep}{chr(10) if len(lines) > 1 else ' '}{cta}"


def shop_call(notes: str) -> str:
    """کاری که صاحبِ فروشگاه در یادداشتِ کالا خواسته مشتری به آن دعوت شود («دعوت به ثبت‌نامِ رایگان در …»). ورودی: یادداشت؛ خروجی: جمله یا ''."""
    return next((s.strip(" .") for s in re.split(r"[؛\n]|(?<=[.!])\s", notes or "") if re.search(r"دعوت|هدایت کنید|استعلام", s)), "")[:160]


def asked_cta(cta: str, objective: str) -> str:
    """دعوتِ پایانی، همان که سفارش خواسته. ورودی: دعوتِ مدل، سفارش («…؛ دعوت به ذخیرهٔ پست»)؛ خروجی: دعوتِ مدل اگر همان را گفته یا سفارشی نبوده، وگرنه جملهٔ آماده."""
    order = normalize(objective or "").replace("\u200c", " ").lower()
    for wanted, said, ready in _ASKED:
        if wanted.search(order):
            return cta if said.search(normalize(cta or "").replace("\u200c", " ")) else ready
    return cta


#: همان دعوت در چند واژه، برای صحنه‌ای که جای جملهٔ کامل ندارد (به ترتیبِ `_ASKED`)
_ASKED_SHORT = ("این پست را ذخیره کنید.", "برای یک دوست بفرستید.", "تجربه‌تان را بنویسید.", "صفحه را دنبال کنید.")


def short_cta(objective: str) -> str:
    """کوتاه‌ترین شکلِ دعوتی که سفارش خواسته. ورودی: سفارش؛ خروجی: جمله، یا '' اگر سفارش دعوتِ مشخصی نخواسته."""
    order = normalize(objective or "").replace("\u200c", " ").lower()
    return next((short for (wanted, _said, _ready), short in zip(_ASKED, _ASKED_SHORT) if wanted.search(order)), "")


def clean_points(raw) -> list[str]:
    """نکته‌های خودِ محتوا از جوابِ مدل. ورودی: فهرستِ خام؛ خروجی: حداکثر سه جملهٔ کامل؛ کمتر از دو جملهٔ درست ⇒ خالی (متن دست نمی‌خورد)."""
    raw = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
    lines = [line for p in raw if isinstance(p, str) for line in p.split("\n")]         # مدل گاهی هر سه را در یک رشته با سرِ خط می‌دهد
    rows = [re.sub(r"\s+", " ", p).strip().lstrip("*•-–0123456789۰۱۲۳۴۵۶۷۸۹.) ").strip() for p in lines]
    good = [p[:180] for p in rows if len(p.split()) >= 5 and re.search("[\u0600-\u06ff]", p) and not _NOT_A_POINT.search(p.replace("\u200c", " "))]
    return good[:3] if len(good) >= 2 else []


def with_points(long_text: str, points: list[str]) -> str:
    """متنِ بلندی که واقعاً نکته‌ها را دارد. اگر مدل نکته‌ها را نوشته ولی در متن فقط برچسبشان را آورده، فهرستِ برچسب‌ها با خودِ نکته‌ها عوض می‌شود
    (یا پیش از بندِ آخر می‌آید). ورودی: متنِ بلند، خروجیِ clean_points؛ خروجی: متن."""
    if not points:
        return long_text
    words = lambda t: set(w for w in _TOKEN.findall(normalize(t)) if len(w) > 2)  # noqa: E731
    have = words(long_text)
    if sum(len(words(p) & have) >= 0.7 * len(words(p)) for p in points) >= 2:
        return long_text
    text, block = tidy_lines(long_text), "\n".join(f"• {p}" for p in points)
    lines = text.split("\n")
    marked = [i for i, line in enumerate(lines) if line.startswith("• ")]
    if marked:
        head, tail = lines[:marked[0]], [line for line in lines[marked[-1] + 1:]]
    else:
        paragraphs = [p for p in re.split(r"\n+", text) if p.strip()]
        head, tail = (paragraphs[:-1], paragraphs[-1:]) if len(paragraphs) > 1 else (paragraphs, [])
    return "\n".join(x for x in ("\n".join(head).strip(), block, "\n".join(tail).strip()) if x)


#: «چغر به شما کمک می‌کند …»، «تمرکزِ اصلیِ چغر بر …»: تعریف از فروشگاه است، نه نکته
_SHOP_TALK = re.compile(r"کمک می ?کن(?:د|ند|یم|ه)|تمرکز اصلی|با ارائه|ارائه می ?ده")


#: حرفِ درست ولی توخالی: می‌گوید چیزی مهم است، نمی‌گوید چه باید کرد
_HOLLOW = re.compile(r"مهم (?:است|هست)|مهمه|اهمیت (?:دارد|زیادی)|ضروری (?:است|ه)|باید شامل|لازم است|تأثیر (?:زیادی|بسزایی)|نقش (?:مهمی|کلیدی)")


def hollow(text: str) -> bool:
    """جمله‌ای که فقط می‌گوید چیزی «مهم است» یا «باید تلاش کرد»، بی این‌که چیزی بگوید. ورودی: متن؛ خروجی: bool."""
    return bool(_HOLLOW.search(normalize(text or "")))


def is_tip(text: str, name: str = "") -> bool:
    """آیا جمله خودش کارِ مشخصی به خواننده می‌گوید («هر شب ساعتِ تمرینِ فردا را بنویسید»)؟ دعوت به فروشگاه و حرفِ کلی نکته نیست.
    ورودی: متن، نامِ فروشگاه؛ خروجی: bool. ویدیو هم همین را صدا می‌زند (`video_script._is_tip`)."""
    from apps.motion.ai import _orders

    return any(len(s.split()) >= 5 and [w for w in _orders(s) if w not in ("شوید", "برسید", "باشید")]
               and not _SHOP_TALK.search(s.replace("\u200c", " ")) and not _HOLLOW.search(s.replace("\u200c", " ")) and not (name and name in s)
               for s in re.split(r"(?<=[.!؟?])\s+", text or ""))


_BODY = r"(?:ران|زانو|کمر|گردن|شانه|ساق|ستون فقرات|مچ|لگن|باسن|عضلات?|ماهیچه|سینه|بازو|همسترینگ|آرنج|مفصل)"
_MOVE = r"(?:بکشید|بکش|خم کنید|بچرخانید|بچسبانید|بیاورید|بالا ببرید|نگه دارید|تکیه دهید|تکیه بدهید|تکرار کنید|فشار دهید|انجام دهید|کشش|اسکات|اسکوات)"
_BODY_ADVICE = re.compile(rf"{_BODY}\w*\b[^.!؟\n]{{0,80}}\b{_MOVE}|{_MOVE}\b[^.!؟\n]{{0,80}}\b{_BODY}"
                          r"|\d+ ?(?:کالری|کیلوکالری|گرم (?:پروتئین|کربوهیدرات))|(?:مکمل|دارو|قرص)[^.!؟\n]{0,40}(?:مصرف کنید|بخورید)")


def body_advice(text: str) -> str:
    """یادآوری برای متنی که حرکتِ بدنی یا رژیم یاد می‌دهد. مدل در جهتِ یک کشش اشتباه می‌کند و کد نمی‌تواند آن را بسنجد؛ چشمِ یک مربی لازم است. ورودی: متن؛ خروجی: پیام یا ''."""
    plain = normalize(text or "").replace("\u200c", " ").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    return "این متن حرکتِ بدنی یا رژیم یاد می‌دهد؛ پیش از انتشار یک مربی یا کارشناس درستی‌اش را ببیند." if _BODY_ADVICE.search(plain) else ""


def only_checked_moves(text: str, tips: list) -> str:
    """دستورِ حرکتِ بدنی که در فهرستِ سنجیده نیست از متن برداشته می‌شود؛ مدل جهتِ کشش را اشتباه می‌گوید. ورودی: متن، حرکت‌های `prompts.moves`؛ خروجی: متن."""
    known = [set(normalize(t).split()) for t in tips]
    lines = []
    for line in (text or "").split("\n"):
        kept = [s for s in re.split(r"(?<=[.!؟?])\s+", line) if not body_advice(s) or any(len(k & set(normalize(s).split())) >= 0.8 * len(k) for k in known)]
        lines.append(" ".join(kept))
    out = "\n".join(x for x, raw in zip(lines, (text or "").split("\n")) if x.strip(" •") or not raw.strip())
    return re.sub(r"\n{3,}", "\n\n", out).strip()


_LISTS = re.compile(rf"^([^:\n]{{6,90}}:)\s*\S.*")


def tell_moves(text: str, moves: list) -> str:
    """متنِ آموزشِ حرکت، با همهٔ حرکت‌های سنجیده و دستورِ کاملِ هرکدام. ورودی: متن، حرکت‌های `prompts.moves`؛ خروجی: متن.

    کپشنِ ۹۴ چغر می‌گفت «این سه حرکت را انجام بدهید: دایره زدنِ دست‌ها، حرکتِ پا به دیوار و …» و زیرش فقط یکی را شرح می‌داد؛ خواننده دو حرکت را بلد نمی‌شد.
    شرحِ آزادِ مدل بعد از دونقطه برداشته می‌شود، فهرستِ کامل همان‌جا می‌نشیند و جمله‌های بعدی زیرِ فهرست می‌آید."""
    head, tail, seen = [], [], False
    for line in (text or "").split("\n"):
        if line.lstrip().startswith("•") or not line.strip():
            continue
        for s in _SENTENCES.split(line):
            m = _LISTS.match(s.strip())
            if not seen and m and re.search(r"حرکت|تمرین|کشش|نرمش", m.group(1)):
                head.append(m.group(1)); seen = True
            elif s.strip().endswith(":") and not seen:
                head.append(s.strip()); seen = True
            elif s.strip():
                (tail if seen else head).append(s.strip())
    if not seen and len(head) > 1 and (cta_in(head[-1]) or re.search(r"ذخیره|بفرست|دنبال کنید|بنویسید|امتحان کنید|شروع کنید", head[-1])):                  # دعوت زیرِ فهرست می‌ماند
        tail = [head.pop()]
    out = only_checked_moves(" ".join(head), moves), "\n".join(f"• {str(m).strip()}" for m in moves), only_checked_moves(" ".join(tail), moves)
    return "\n".join(x for x in out if x)


def only_tips(text: str) -> str:
    """از فهرستِ یک کپشنِ آموزشی ردیف‌هایی را که تعریف از فروشگاه است برمی‌دارد، به‌شرطِ این‌که دستِ‌کم دو نکته بماند. ورودی/خروجی: متن."""
    lines = (text or "").split("\n")
    talk = [i for i, l in enumerate(lines) if l.startswith("• ") and (_SHOP_TALK.search(l.replace("\u200c", " ")) or _HOLLOW.search(l.replace("\u200c", " ")))]
    if not talk or sum(l.startswith("• ") for l in lines) - len(talk) < 2:
        return text
    return "\n".join(l for i, l in enumerate(lines) if i not in talk)


def says(text: str, tip: str) -> bool:
    """آیا متن همین نکته را گفته (دستِ‌کم شش‌دهمِ واژه‌هایش)؟ ورودی: متن، نکته؛ خروجی: bool."""
    words = lambda t: set(w for w in _TOKEN.findall(normalize(t)) if len(w) > 2)  # noqa: E731
    return len(words(tip) & words(text)) >= 0.6 * max(1, len(words(tip)))


def with_a_tip(medium: str, points: list[str]) -> str:
    """متنِ میانه‌ای که دستِ‌کم یک نکتهٔ به‌کاربردنی دارد. ورودی: متن، خروجیِ clean_points؛ خروجی: متن.

    اگر هیچ نکته‌ای در متن نبود، جمله‌های «چغر به شما کمک می‌کند …» جای خود را به کوتاه‌ترین نکته می‌دهد (یا نکته زیرِ متن می‌آید)."""
    words = lambda t: set(w for w in _TOKEN.findall(normalize(t)) if len(w) > 2)  # noqa: E731
    have = words(medium)
    points = [p for p in points if is_tip(p)] or points              # نکتهٔ کاربردی جلوتر از «… مهم است»
    if not points or any(len(words(p) & have) >= 0.5 * len(words(p)) for p in points):
        return medium
    tip = min(points, key=len)
    out = []
    for line in (medium or "").split("\n"):
        kept = [s for s in _SENTENCES.split(line) if not (_SHOP_TALK.search(s.replace("\u200c", " ")) or _HOLLOW.search(s.replace("\u200c", " ")))]
        if kept or not line.strip():
            out.append(" ".join(kept))
    return f"{chr(10).join(out).strip()}\n\n• {tip}".strip()


def cta_last(text: str) -> str:
    """دعوتی که پیش از فهرست آمده («… اقدام کنید» و بعد «• …») به آخرِ متن می‌رود. ورودی/خروجی: متن."""
    lines = (text or "").split("\n")
    for i, line in enumerate(lines[:-1]):
        call = cta_in(line)
        if call and not line.startswith("• ") and any(l.startswith("• ") for l in lines[i + 1:]) and line.rstrip().endswith(call):
            rest = line.rstrip()[: -len(call)].rstrip()
            return "\n".join([*lines[:i], *([rest] if rest else []), *[l for l in lines[i + 1:] if l.strip()], call])
    return text


_CLICHE = re.compile(r"کلید (?:اصلی )?(?:موفقیت|پیروزی|رسیدن|پیشرفت|تمرین)|بهترین نسخه(?:‌| )?ی? ?(?:از )?خود|به اوج برس|فراتر از (?:یک|حد)|دنیایی از|ر[وؤ]یا(?: ?ها)? ?ی?(?:ت|تان|تون)\b|ر[وؤ]یا(?: ?ها)? ?ی (?:شما|تو|خود)\b")


def cliche(text: str) -> str:
    """عبارتِ نخ‌نما («کلیدِ موفقیت») برای درخواستِ دوباره از مدل. ورودی: متن؛ خروجی: عبارت یا ''."""
    m = _CLICHE.search(normalize(text or "").replace("\u200c", " "))
    return m.group(0) if m else ""


# ── hashtags ─────────────────────────────────────────────────────────────────

def _tag_key(tag: str) -> str:
    """Two tags that Instagram would treat as one: «#چغر»/«چغر», «Fitness»/«fitness»,
    «برنامه_ورزشی»/«برنامه ورزشی»/«برنامه‌ورزشی»."""
    return normalize(tag).replace("_", "").replace(" ", "")


def clean_hashtags(tags, limit: int) -> list[str]:
    """Stored form: plain words without «#» (the panel writes the «#»), glued
    words split where the word list knows how, duplicates dropped, at most
    `limit`. The first occurrence wins, so the order the model chose (its most
    relevant tags first) survives."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in hashtag_tools.parse(tags):
        tag = hashtag_tools.repair(raw).lstrip("#").strip()
        key = _tag_key(tag)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(tag)
    return out[:limit]


# ── brand name in Persian text ───────────────────────────────────────────────

_TAIL_TAGS = re.compile(r"(?:\s*#[\w\u200c]+)+\s*$")


def persian_brand(text: str, store) -> str:
    """نامِ لاتینِ برند را در متنِ فارسی به نامِ فارسی‌اش برمی‌گرداند («ABAone» ⇒ «اباوان»)؛ نشانیِ سایت (abaone.ir)، ‎@شناسه و متنِ بی‌فارسی دست نمی‌خورد.

    ورودی: text، store (یا None)؛ خروجی: str. بی نامِ فارسی یا با نامِ فارسیِ خودِ فروشگاه ⇒ همان متن.
    """
    from apps.stores.brand import display_name, is_latin_name

    name = str(getattr(store, "name", "") or "").strip()
    if not text or not is_latin_name(name) or not re.search("[\u0600-\u06ff]", text):
        return text
    fa = display_name(store)
    if not fa or fa == name:
        return text
    return re.sub(r"(?<![A-Za-z0-9_@./#-])" + re.escape(name) + r"(?![A-Za-z0-9_@/-]|\.[A-Za-z])", lambda _m: fa, text, flags=re.IGNORECASE)


def persian_brand_tags(tags, store) -> list[str]:
    """هشتگی که خودِ نامِ لاتینِ برند است به نامِ فارسی برمی‌گردد («#ABAone» برای مخاطبِ فارسی‌زبان بی‌اثر است). ورودی: tags، store؛ خروجی: list."""
    from apps.stores.brand import display_name

    name, fa = _tag_key(str(getattr(store, "name", "") or "").lower()), display_name(store)
    return [fa if fa and name and _tag_key(str(t).lstrip("#").lower()) == name else t for t in tags or []]


_URL = r"https?://[^\s،؛)»]+"
_BIO = re.compile(r"(?:از طریق |روی |با )?لینک (?:موجود )?(?:در|داخل|توی) (?:بیو|بایو)(?:گرافی)?")
_WHATSAPP = re.compile(r"(?:https?://)?wa\.me/(?:98|0098|\+98)(9\d{9})\b[^\s،؛)»]*")


def platform_links(text: str, platform: str) -> str:
    """لینکِ کپشن به شکلی که در همان شبکه کار می‌کند. ورودی: متن، نامِ شبکه؛ خروجی: متن.

    اینستاگرام: لینکِ داخلِ کپشن کلیک نمی‌شود ⇒ «لینک در بیو: https://…» فقط «لینک در بیو» می‌ماند، هر نشانیِ دیگر «(لینک در بیو)» می‌شود و نشانیِ واتساپ شماره می‌شود که بشود گرفت.
    تلگرام و لینکدین: لینک کلیک می‌شود ⇒ «از طریق لینک در بیو … https://…» می‌شود «از این لینک … https://…». بی لینک ⇒ همان متن.
    """
    text = text or ""
    if platform == "INSTAGRAM":
        text = _WHATSAPP.sub(lambda m: "۰" + fa_digits(m.group(1)), text)
        if _BIO.search(text):
            return re.sub(r"[ \t]*[:：،]?[ \t]*\(?" + _URL + r"\)?", "", text)
        return re.sub(r"[ \t]*[:：،]?[ \t]*\(?" + _URL + r"\)?", " (لینک در بیو)", text).strip()
    return _BIO.sub("از این لینک", text) if re.search(_URL, text) else text


def split_tail_hashtags(text: str) -> tuple[str, list[str]]:
    """هشتگ‌هایی را که مدل، برخلافِ دستور، تهِ متن چسبانده جدا می‌کند. ورودی: text؛ خروجی: (متنِ بی هشتگِ پایانی، هشتگ‌ها). متنِ تمام‌هشتگ دست نمی‌خورد."""
    m = _TAIL_TAGS.search(text or "")
    if not m or not text[:m.start()].strip():
        return text, []
    return text[:m.start()].rstrip(), re.findall(r"#([\w\u200c]+)", m.group(0))


# ── words that belong to the prompt, not to a post ───────────────────────────

#: the NAME of a typing character or a format («۳۰ نیم‌فاصله تومان»,
#: «بدون JSON»): the model copied an instruction word into the copy. Compared
#: in the `normalize` form, which has no half-space — so «نیم‌فاصله» is «نیمفاصله».
_INSTRUCTION = re.compile(
    r"(نیم\s*فاصله|half[\s_-]*space|zwnj|zero[\s_-]*width|پرامپت|\bprompt\b|\bjson\b)",
    re.IGNORECASE,
)


def instruction_leaks(text: str, context: str = "") -> list[str]:
    """Instruction words found in `text`. A word the shop's OWN data uses
    (`context`: product name, description, tags — an AI-tools shop may really
    sell «پرامپت») is not a leak."""
    own = normalize(context or "")
    return [
        m.group(1)
        for m in _INSTRUCTION.finditer(normalize(text or ""))
        if not own or normalize(m.group(1)) not in own
    ]


# ── prices ───────────────────────────────────────────────────────────────────

_AMOUNT = re.compile(r"(\d[\d,٬،.]*)\s*(هزار|میلیون|میلیارد)?\s*(تومان|تومن|ریال)")
_UNIT = {None: 1, "": 1, "هزار": 1_000, "میلیون": 1_000_000, "میلیارد": 1_000_000_000}


def _number(raw: str) -> float | None:
    """عدد را از متن (با جداکنندهٔ هزارگانِ فارسی/لاتین) می‌خواند؛ ناخوانا ⇒ None.
    ورودی: raw: str؛ خروجی: float | None.
    فراخوانی‌ها: re.fullmatch.
    """
    digits = re.sub(r"[,٬،]", "", raw)
    if digits.count(".") > 1 or re.fullmatch(r"\d{1,3}(?:\.\d{3})+", digits):
        digits = digits.replace(".", "")  # «1.500.000»: dots are thousands separators
    digits = digits.strip(".")
    try:
        return float(digits)
    except ValueError:
        return None


def amounts_in(text: str) -> list[int]:
    """Every price written in `text`, in toman («۳۰۰ هزار تومان» -> 300000)."""
    found: list[int] = []
    for number, unit, currency in _AMOUNT.findall(en_digits(text or "")):
        value = _number(number)
        if value is None:
            continue
        toman = value * _UNIT[unit or None] / (10 if currency == "ریال" else 1)
        found.append(int(round(toman)))
    return found


def allowed_amounts(product) -> set[int]:
    """The prices that are real for this caption: every priced product of the
    shop (a caption for one plan may quote the other: «یک برنامه ۳۰۰ هزار، هر دو ۶۰۰
    هزار») plus any amount the product's own description already states.
    Prices stay the owner's data — nothing is computed or rounded here."""
    allowed: set[int] = set()
    try:
        rows = type(product).objects.filter(store_id=product.store_id).values_list(
            "price", "compare_at_price", "currency",
        )
        for price, compare_at, currency in rows:
            for value in (price, compare_at):
                if not value:
                    continue
                toman = float(value) / (10 if str(currency).upper() in {"IRR", "RIAL", "ریال"} else 1)
                allowed.add(int(round(toman)))
    except Exception:  # noqa: BLE001 — no table, no shop: fall back to this product alone
        if getattr(product, "price", None):
            allowed.add(int(round(float(product.price))))
    store = getattr(product, "store", None)
    own_text = " ".join(
        str(part or "")
        for part in (
            product.description, product.short_description,
            getattr(store, "description", ""),  # «ارسال رایگان بالای ۵۰۰ هزار تومان»
        )
    )
    try:
        own_text += " " + " ".join(f"{a.key} {a.value}" for a in product.attributes.all())
    except Exception:  # noqa: BLE001
        pass
    allowed.update(amounts_in(own_text))
    return allowed


def own_words(product) -> str:
    """The shop's own wording for this product, to tell a leaked instruction
    word from one the shop really uses."""
    parts = [
        getattr(product, "name", ""), getattr(product, "description", ""),
        getattr(product, "short_description", ""), getattr(product, "brand", ""),
        " ".join(str(tag) for tag in (getattr(product, "tags", None) or [])),
    ]
    return " ".join(str(part or "") for part in parts)


#: ادعاهایی که مشتری از فروشگاه طلب می‌کند؛ بی پشتوانه در دانسته‌های کالا در کپشن نمی‌ماند. («هدف‌گذاریِ دقیق» نکتهٔ آموزشی است و این‌جا نیست.)
_HARD_CLAIMS = tuple(re.compile(p) for p in (
    r"تضمین|ضمانت|گارانتی", r"بهترین|برترین|شماره یک", r"بی ?نظیر|بی ?رقیب|فوق ?العاده|شگفت|معجزه|استثنایی", r"صد ?در ?صد|100 ?%", r"پربار|چند ?برابر|دو ?برابر|محصول بیشتر",
    r"(?:از )?آسیب (?:دیدن|رسیدن)[^.،]{0,20} جلوگیری", r"چشمگیر", r"ارگانیک", r"(?:نصب|کاربرد|استفاده) (?:آسان|راحت|ساده)", r"(?:مطمین|مطمئن)(?! (?:شو|باش))|خیال راحت",
    r"دوام|ماندگار|مقاوم(?!تی)|مستحکم|محکم(?! (?:نگه|بگیر|ببند|کن|شو))", r"استاندارد", r"تخفیف|حراج", r"ضد ?زنگ|ضد ?آب|ضد ?ضربه", r"باکیفیت|با کیفیت|کیفیت بالا",
    # نتیجه‌گیری از وزن و اندازه («وزنِ ۱ کیلو نشان‌دهندهٔ استحکام است»، کپشنِ ۶۷ اباوان) و قولِ «اصالت»
    r"نشان ?دهنده (?:ی )?[^.،]{0,30}(?:کیفیت|استحکام|مرغوبیت)", r"(?:اصالت|کیفیت)[^.،]{0,30} اطمینان",
    # «دیگر نیازی به مربی ندارید»: هم خلافِ توصیهٔ ایمنی است هم مشتریِ خودِ چغر مربی است (متنِ گویندهٔ جلسهٔ ۱۶ فیلم‌برداری)
    r"(?:نیاز|احتیاج)ی? به (?:مربی|متخصص|پزشک|دکتر|کارشناس|وکیل)[^.،!]{0,25}(?:ندار|نیست|نخواه)|(?:بدون|بی) (?:نیاز به )?(?:مربی|پزشک|دکتر|متخصص)(?!\w)|جایگزین (?:مربی|پزشک|دکتر|متخصص)"))
#: ویژگیِ فنی که مدل از خودش می‌سازد («BBL برای فشارِ کم و RB برای فشارِ بالاتر»، کپشنِ ۷۳ شیرِ انشعابِ اباوان)؛ خریدارِ صنعتی با همین اشتباه می‌خرد.
#: فقط برای کالای مشخصات‌دار سنجیده می‌شود: «تمرین زیرِ فشارِ کم» در کپشنِ باشگاه ادعای فنی نیست.
_TECH_CLAIMS = tuple(re.compile(p) for p in (
    r"فشار(?: ?های)? (?:کم|پایین|بالا|قوی|زیاد|بیشتر)|(?:کم|پر) ?فشار", r"(?:دما|حرارت|گرما|سرما|یخ ?زدگی|آفتاب|اشعه|خوردگی|مواد شیمیایی)[^.،]{0,25}(?:تحمل|مناسب|بالا|پایین)",
    r"(?:جلوگیری|بدون|کاهش|مانع)[^.،]{0,20}(?:نشت|گرفتگی|رسوب)", r"(?<!\w)عمر[^.،]{0,18}(?:طولانی|مفید|بالا|افزایش|بیشتر|زیاد)|طول عمر|(?:افزایش|بیشتر|طولانی)[^.،]{0,12}(?<!\w)عمر(?!\w)", r"زنگ ?زدگی|زنگ نمی ?زن|پوسیدگی|نمی ?پوسد", r"(?:وزن|بسیار) سبک|سبک ?وزن", r"صرفه ?جویی[^.،]{0,25}(?:برق|انرژی|آب|هزینه)|(?:کاهش|کمتر)[^.،]{0,12}(?:مصرف|برق|انرژی)",
    r"مدل(?: ?های)? [a-z]{2,8}[^.،]{0,14}(?:برای|مناسب)", 
    # «فشار … دقیقاً روی ۲٫۵ بار» و «بین ۲ تا ۳ بار»؛ «هفته‌ای ۲ بار» و «۲ بار در هفته» شمارش است، نه فشار
    r"فشار[^\n؛؟!]{0,60}?(?:(?<!\w)(?:روی|به|حدود|بین|از|تا|با|فشار)\s+\d+|\d+[.,/٫]\d+)(?:[.,/٫]\d+)?\s*(?:(?:تا|و|الی)\s*\d+(?:[.,/٫]\d+)?\s*)?(?:بار|اتمسفر|psi|bar)(?!\w)(?!\s+(?:در|بررسی|شست))"))
_HAS_SPECS = re.compile(r"سایز|وزن|ابعاد|جنس|اینچ|(?<!\w)mm(?!\w)")
#: ادعایی که با برداشتنِ یک واژه جمله‌ای درست می‌شود: «پاششِ یکنواختی را تضمین می‌کند» ⇒ «پاششِ یکنواختی دارد»
_SOFTER = ((re.compile(r"\s*را\s+(?:به\s+خوبی\s+)?تضمین\s+می[\u200c ]?کن(?:د|ند)"), " دارد"),
           (re.compile(r"\s*(?:به\s+طور|به\s+شکلِ?|به\s+میزانِ?)\s+(?:چشمگیری|قابل[\u200c ]?توجهی)"), ""),
           (re.compile(r"(راه|راهکار|انتخاب|گزینه)ی\s+(?:مطمئن|عالی|بی[\u200c ]?نظیر|فوق[\u200c ]?العاده)\s+برای"), r"\1ی برای"))
_DO_YOU_KNOW = re.compile(r"^\s*آیا\s+(?:می[\u200c ]?دانید|می[\u200c ]?دانستید)\s*(?:که\s+)?[،,؟?]?\s*([^.!؟?\n]*)([؟?])")
_ASKS = re.compile(r"(?:^|\s)(?:چه|چرا|چطور|چگونه|کدام|چند|کجا|کی)(?:\s|$|[\u200c])")
_RANGE = re.compile(r"از\s+([\d۰-۹]+)\s+تا\s+([\d۰-۹]+)(?=\s*(?:میلی|سانتی|اینچ|متر|کیلو))")
_SENTENCES = re.compile(r"(?<=[.!؟?])\s+(?=\S)")


def tech_claim(plain: str, known: str) -> str:
    """ویژگیِ فنیِ ساختگی («برای فشارِ کم»، «وزن سبک») که در دادهٔ کالای مشخصات‌دار نیست؛ هیچ ⇒ ''. پوستر و متنِ گوینده هم همین را صدا می‌زنند (`poster_copy`).
    ورودی: متنِ `normalize`شده، دانسته‌ها؛ خروجی: str."""
    if not _HAS_SPECS.search(known or ""):
        return ""
    return next((m.group(0) for rx in _TECH_CLAIMS if (m := rx.search(plain)) and not rx.search(known)), "")


def claim_problem(text: str, known: str) -> str:
    """نخستین ادعای سخت یا اندازهٔ نادرستِ متن که در دانسته‌های کالا نیست («تضمین»، «محصولِ بیشتر»، «۱/۲ اینچ»)؛ هیچ ⇒ ''. ورودی: متن، دانسته‌ها (`poster_copy.facts`)؛ خروجی: str."""
    plain = normalize(text or "")
    for rx in _HARD_CLAIMS:
        m = rx.search(plain)
        if m and not rx.search(known):
            return m.group(0)
    return tech_claim(plain, known) or (sizes.wrong_size(plain, known) if known else "")


def plain_opening(text: str) -> str:
    """«آیا می‌دانید …؟» که سرِ بیشترِ کپشن‌ها می‌آمد برداشته می‌شود: پرسشِ پشتش می‌ماند، و جملهٔ خبری نقطه می‌گیرد. ورودی/خروجی: متن."""
    m = _DO_YOU_KNOW.match(text or "")
    if not m or len(m.group(1).split()) < 3:
        return text
    return m.group(1).strip() + ("؟" if _ASKS.search(m.group(1)) else ".") + text[m.end():]


def ordered_ranges(text: str) -> str:
    """«از ۲۰ تا ۱۶ میلی‌متر» ⇒ «از ۱۶ تا ۲۰ میلی‌متر». ورودی/خروجی: متن."""
    def one(m):
        a, b = m.group(1), m.group(2)
        return f"از {b} تا {a}" if int(en_digits(a)) > int(en_digits(b)) else m.group(0)
    return _RANGE.sub(one, text or "")


def without_claims(text: str, known: str) -> str:
    """متن بی ادعای بی‌پشتوانه. اول واژهٔ نرم‌تر (`_SOFTER`)، بعد حذفِ همان جمله یا همان بندِ «• ».

    ورودی: متن، دانسته‌ها؛ خروجی: متن (خالی اگر همهٔ متن ادعا بود؛ تصمیمش با صداکننده است)."""
    for rx, word in _SOFTER:
        if claim_problem(text, known):
            text = rx.sub(word, text)
    if not claim_problem(text, known):
        return text
    lines = []
    for line in text.split("\n"):
        kept = [s for s in _SENTENCES.split(line) if not claim_problem(s, known) and re.search(r"[^\W\d_]", s)]     # شکلکِ تنها جمله نیست
        if kept and re.sub(r"^[•\s]+", "", " ".join(kept)):
            lines.append(" ".join(kept))
        elif not line.strip():
            lines.append(line)
    return "\n".join(lines).strip()


#: کدِ انبار («0981157-83532-2020001»)؛ تلفن («۰۲۱-۸۸۷۷۶۶۵۵») و سال کوتاه‌ترند و کد حساب نمی‌شوند
_STOCK_CODE = re.compile(r"(?<![\w/-])\d{5,}(?:-\d{3,})+(?![\w/-])")
_CODE_IN_BRACKETS = re.compile(r"\s*[(（](?:کد[^()]{0,20})?" + r"\d{5,}(?:-\d{3,})+[^()]{0,20}[)）]")


def without_codes(text: str) -> str:
    """کدِ انبار برای مشتری بی‌معنی است: پرانتزِ کد و جمله‌ای که کد دارد برداشته می‌شود. ورودی: متن؛ خروجی: متن (اگر همهٔ متن همان بود، فقط خودِ کد می‌رود)."""
    text = _CODE_IN_BRACKETS.sub("", text or "")
    if not _STOCK_CODE.search(en_digits(text)):
        return text
    lines = []
    for line in text.split("\n"):
        kept = [s for s in _SENTENCES.split(line) if not _STOCK_CODE.search(en_digits(s))]
        if kept or not line.strip():
            lines.append(" ".join(kept))
    out = "\n".join(lines).strip()
    return out or re.sub(r"\s{2,}", " ", _STOCK_CODE.sub("", en_digits(text))).strip()


def price_problems(text: str, allowed: set[int]) -> list[int]:
    """Amounts in `text` that are not one of the shop's own prices."""
    return [amount for amount in amounts_in(text) if amount not in allowed]


# ── call to action ───────────────────────────────────────────────────────────

_PASSIVE_END = re.compile(
    r"^(?:شود|گردد|شوند|میشود|میگردد|میشوند|است|هست|میکند|میکنیم|میکنند)$"
)
_TRAILING = re.compile(r"[\s.!؟?،,;؛:…\-—)»\"'‌️]+$")


def cta_problem(cta: str) -> str | None:
    """Why this is not a call to action, or None.

    A CTA tells the reader what to DO next, so its verb is a command («بسازید»,
    «پیام بدهید»). A verb in the third person passive («برنامه خود را با ۲۵ توکن
    ساخته شود.») or a plain statement («برنامه آماده است») asks nothing. Only
    clear cases are named; an unusual but correct command is never refused.
    """
    text = _CLUSTER.sub("", cta or "")
    text = _TRAILING.sub("", text)
    words = normalize(text).split()
    if not words:
        return None
    if _PASSIVE_END.match(words[-1]):
        shown = " ".join(re.split(r"\s+", text.strip())[-3:])
        return f"«{shown}» جملهٔ خبری/مجهول است، نه دعوت به اقدام"
    return None


_CTA_ABOUT = re.compile(r"استعلام|سفارش|خرید|پیام|تماس|ثبت ?نام|لینک|ذخیره|دنبال|واتساپ|تلگرام|مشاوره|وب ?سایت|برنامه")
_CTA_VERB = re.compile(r"(?<!\w)(?:بدهید|بگیرید|کنید|بزنید|بسازید|ببینید|بخوانید|بفرستید|بپرسید)(?:\s*[(（][^)）]*[)）])?\s*[:：]?[\s\d۰-۹+-]*[.!]*$")


def invites(text: str, brand: str = "") -> bool:
    """آیا گفتار بیننده را به فروشگاه یا کاری با همین پست دعوت می‌کند؟ «برنامه‌ات را در دفترچه بنویس» نکته است، نه دعوت. ورودی: متن، نامِ فروشگاه؛ خروجی: bool."""
    plain = (text or "").replace("\u200c", " ")
    return bool(brand and brand in plain) or bool(re.search(r"استعلام|سفارش|بخرید|خرید کنید|پیام (?:بدهید|بفرستید|دهید)|تماس|ثبت ?نام|لینک|ذخیره|دنبال کنید|واتساپ|تلگرام|مشاوره|سایت|بفرستید|کامنت|امتحان کنید|سر بزنید|دانلود|نصب کنید", plain))


def cta_in(text: str) -> str:
    """دعوتی که خودِ متن دارد («برای استعلامِ قیمت در واتساپ پیام بدهید: ۰۹…») برای خانهٔ «دعوت» وقتی مدل آن را خالی گذاشته. ورودی: متن؛ خروجی: جمله یا ''."""
    found = [s.strip(" •\u200c") for line in (text or "").split("\n") for s in _SENTENCES.split(line)]
    found = [s for s in found if 3 <= len(s.split()) and len(s) <= 140 and _CTA_VERB.search(_CLUSTER.sub("", s).strip()) and _CTA_ABOUT.search(s.replace("\u200c", " "))]
    return found[-1] if found else ""


# ── three lengths that must say different things ─────────────────────────────

_TOKEN = re.compile(r"\w+", re.UNICODE)
#: word-level similarity at which two texts read as the same paragraph.
SIMILARITY_LIMIT = 0.7


def similarity(a: str, b: str) -> float:
    """شباهتِ دو متن (۰ تا ۱) بر پایهٔ واژه‌های هم‌پوشان بعد از حذفِ ایموجی و یکدست‌سازی.
    ورودی: a: str، b: str؛ خروجی: float.
    فراخوانی‌ها: ratio، normalize، SequenceMatcher.
    """
    ta = _TOKEN.findall(normalize(_CLUSTER.sub(" ", a or "")))
    tb = _TOKEN.findall(normalize(_CLUSTER.sub(" ", b or "")))
    if not ta or not tb:
        return 0.0
    return SequenceMatcher(None, ta, tb, autojunk=False).ratio()


def too_similar(a: str, b: str) -> bool:
    """The medium and the long text are the same paragraph. Short texts are
    never compared: two sentences of nine words can overlap by chance."""
    if min(len(_TOKEN.findall(a or "")), len(_TOKEN.findall(b or ""))) < 12:
        return False
    return similarity(a, b) >= SIMILARITY_LIMIT
