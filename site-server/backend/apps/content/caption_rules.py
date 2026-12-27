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

from apps.common.fatext import en_digits, fa_digits, normalize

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
    return re.sub(r"\n{3,}", "\n\n", _MARKDOWN_ITEM.sub("• ", t)).strip()


#: برچسبِ خالی یا وعده به‌جای خودِ نکته
_NOT_A_POINT = re.compile(r"یاد می ?دهد|یاد می ?ده|یاد می ?گیرید|محتوای آموزشی|کمک می ?کند|کمک می ?کنه|کمکتون|کمک میکنه")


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

    اینستاگرام: لینکِ داخلِ کپشن کلیک نمی‌شود ⇒ «لینک در بیو: https://…» فقط «لینک در بیو» می‌ماند و نشانیِ واتساپ شماره می‌شود که بشود گرفت.
    تلگرام و لینکدین: لینک کلیک می‌شود ⇒ «از طریق لینک در بیو … https://…» می‌شود «از این لینک … https://…». بی لینک ⇒ همان متن.
    """
    text = text or ""
    if platform == "INSTAGRAM":
        text = _WHATSAPP.sub(lambda m: "۰" + fa_digits(m.group(1)), text)
        if _BIO.search(text):
            text = re.sub(r"[ \t]*[:：،]?[ \t]*\(?" + _URL + r"\)?", "", text)
        return text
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
    r"(?:از )?آسیب (?:دیدن|رسیدن)[^.،]{0,20} جلوگیری", r"چشمگیر", r"ارگانیک", r"(?:نصب|کاربرد|استفاده) (?:آسان|راحت|ساده)", r"مطمین|مطمئن|خیال راحت",
    r"دوام|ماندگار|مقاوم|مستحکم|محکم", r"استاندارد", r"تخفیف|حراج", r"ضد ?زنگ|ضد ?آب|ضد ?ضربه", r"باکیفیت|با کیفیت|کیفیت بالا"))
#: ادعایی که با برداشتنِ یک واژه جمله‌ای درست می‌شود: «پاششِ یکنواختی را تضمین می‌کند» ⇒ «پاششِ یکنواختی دارد»
_SOFTER = ((re.compile(r"\s*را\s+(?:به\s+خوبی\s+)?تضمین\s+می[\u200c ]?کن(?:د|ند)"), " دارد"),
           (re.compile(r"\s*(?:به\s+طور|به\s+شکلِ?|به\s+میزانِ?)\s+(?:چشمگیری|قابل[\u200c ]?توجهی)"), ""),
           (re.compile(r"(راه|راهکار|انتخاب|گزینه)ی\s+(?:مطمئن|عالی|بی[\u200c ]?نظیر|فوق[\u200c ]?العاده)\s+برای"), r"\1ی برای"))
_DO_YOU_KNOW = re.compile(r"^\s*آیا\s+(?:می[\u200c ]?دانید|می[\u200c ]?دانستید)\s*(?:که\s+)?[،,؟?]?\s*([^.!؟?\n]*)([؟?])")
_ASKS = re.compile(r"(?:^|\s)(?:چه|چرا|چطور|چگونه|کدام|چند|کجا|کی)(?:\s|$|[\u200c])")
_RANGE = re.compile(r"از\s+([\d۰-۹]+)\s+تا\s+([\d۰-۹]+)(?=\s*(?:میلی|سانتی|اینچ|متر|کیلو))")
_SENTENCES = re.compile(r"(?<=[.!؟?])\s+(?=\S)")


def claim_problem(text: str, known: str) -> str:
    """نخستین ادعای سختِ متن که در دانسته‌های کالا نیست («تضمین»، «محصولِ بیشتر»)؛ هیچ ⇒ ''. ورودی: متن، دانسته‌ها (`poster_copy.facts`)؛ خروجی: str."""
    plain = normalize(text or "")
    for rx in _HARD_CLAIMS:
        m = rx.search(plain)
        if m and not rx.search(known):
            return m.group(0)
    return ""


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
