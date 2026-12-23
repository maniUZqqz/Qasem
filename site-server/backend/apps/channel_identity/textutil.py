"""ابزارِ متنِ فارسی برای «هویتِ کانال»: یکسان‌سازیِ نویسه‌ها، واژه‌شکنی، شمارشِ شکلک/هشتگ/اِگزلاماسیون و نشانه‌های
رسمی/محاوره‌ای (`normalize`، `tokens`، `count_emoji`، `hashtags_in`، `register`).

Small, dependency-free Persian text helpers shared by the guard, the wizard and the algorithm checks.

Why not a stemmer: the guard compares an item with a handful of owner-written keywords («قهوه», «دانه»). The same word
appears as «قهوه‌ها», «قهوه‌ای», «قهوه را»; matching «the whole word or the word plus a
known inflection suffix» (`stem_of`, with a list of independent look-alikes) is crude, but it is predictable, fast, explainable to the owner («این واژه در متن پیدا شد») and never needs a model.
"""
from __future__ import annotations

import re

# عربی ⇒ فارسی و حذفِ اعراب/کشیده؛ نیم‌فاصله ⇒ فاصله برای واژه‌شکنی
_MAP = str.maketrans({"ك": "ک", "ي": "ی", "ى": "ی", "ة": "ه", "ۀ": "ه", "أ": "ا", "إ": "ا", "ؤ": "و", "‌": " ", "‍": "", "ـ": ""})
_DIACRITICS = re.compile("[ً-ٰٟۖ-ۭ]")
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_WORD = re.compile(r"[A-Za-z؀-ۿ0-9]+")
_HASHTAG = re.compile(r"(?<![\w؀-ۿ])#([\w؀-ۿ‌]{1,60})")
#: شکلک: هر نویسهٔ تصویریِ Unicode یک شکلک است («🔥🔥🔥» سه تا)؛ ZWJ و VS16 فقط چسبانندهٔ همان شکلک‌اند و شمرده نمی‌شوند
_EMOJI = re.compile("[🌀-🫿☀-➿🀀-🋿⌚-⏿⬀-⯿]")
_JOINERS = re.compile("[️‍]")

#: واژه‌های پرتکرارِ بی‌اطلاع که در هم‌پوشانیِ موضوعی نباید حساب شوند
STOP = frozenset("""و در به از که این آن با را برای هم یا تا بر اگر ولی اما همه هر یک دو سه چه چی چرا کجا کی چطور چگونه
ما شما او ایشان من تو می نمی است بود شد شود شده کرد کنید کنیم کن کرده باشد باشید دارد دارید داریم دارند بی بدون روی زیر
پیش پس بعد بین تر ترین هیچ بسیار خیلی فقط همین همان خود خودتان خودمان نیز هستند هست نیست نیستند های ها ای ایم اید اند
the a an and or of to in for on with is are""".split())

#: نشانه‌های لحنِ محاوره‌ای (گفتاری) و رسمی (نوشتاری) برای سنجشِ «سطحِ زبان»
COLLOQUIAL = ("میخوام", "نمیخوام", "میخوای", "نمیشه", "میشه", "نمیشد", "بریم", "بگیرین", "بکنین", "بیاین", "اینجوری", "اونجوری",
              "همینجوری", "چقدر خفن", "خفنه", "عالیه", "قشنگه", "باحاله", "آخه", "دیگه", "یه ", "یهو", "اونم", "اینم", "بچه‌ها", "رفقا",
              "داداش", "جون", "بیخیال", "کلی ", "تازگیا", "فعلاً بای", "مرسی", "ممنون از")
FORMAL = ("لطفاً", "لطفا", "ضمناً", "بدین‌وسیله", "محترم", "مقتضی", "خواهشمند", "اینجانب", "همچنین", "بنابراین", "مشتریان گرامی",
          "گرامی", "ارجمند", "شایان ذکر", "با احترام", "جنابعالی", "مستحضر", "بهره‌مند", "ارائه می‌گردد", "می‌گردد", "می‌باشد")


def normalize(text: str) -> str:
    """متن را برای مقایسه یکسان می‌کند: ی/ک عربی ⇒ فارسی، حذفِ اعراب و کشیده، رقم‌ها ⇒ لاتین، حروفِ ریز."""
    t = str(text or "").translate(_MAP).translate(_DIGITS)
    return _DIACRITICS.sub("", t).lower()


def tokens(text: str, *, drop_stop: bool = True) -> list[str]:
    """واژه‌های یکتای متن (به ترتیبِ دیدن) پس از یکسان‌سازی؛ واژه‌های بی‌اطلاع و کوتاه‌تر از ۲ نویسه حذف می‌شوند."""
    out, seen = [], set()
    for w in _WORD.findall(normalize(text)):
        if len(w) < 2 or w.isdigit() or (drop_stop and w in STOP) or w in seen:
            continue
        seen.add(w)
        out.append(w)
    return out


#: پسوندهای صرفیِ فارسی/انگلیسی که «همان واژه» را نگه می‌دارند (جمع، نسبت، صفتِ برتر، ضمیرِ ملکی و چند پسوندِ اشتقاقیِ رایج).
#: ۱۲/۲۰: پیش از این هر پیشوندی پذیرفته می‌شد و «جنگ» در «جنگل»، «کار» در «کارت» پیدا می‌شد؛ حالا فقط «ریشه + یکی از این‌ها».
_PLURAL = ("", "ها", "های", "هایی", "ان", "ات")
_POSS = ("", "م", "ت", "ش", "مان", "تان", "شان", "ام", "اش", "ی", "ای", "یی", "یم", "ید")
SUFFIXES = frozenset({p + q for p in _PLURAL for q in _POSS} | {"تر", "ترین", "تری", "کار", "کاران", "گر", "گری", "گاه", "ستان", "انه", "مند", "وار",
                                                             "s", "es", "ed", "ing", "er", "ers", "ly"}) - {""}


#: واژه‌های مستقلی که تصادفاً شکلِ «ریشه + پسوند» دارند ولی معنایشان چیزِ دیگری است (بار ≠ باران، باز ≠ بازی، شکل ≠ شکلات، گوش ≠ گوشی).
#: ۱۲/۲۲: این‌ها هرگز با آن ریشه یکی شمرده نمی‌شوند؛ خودشان به‌عنوانِ واژهٔ جست‌وجو (و صرفِ خودشان) سرِ جای خود کار می‌کنند.
INDEPENDENT = frozenset("""باران بارانی بازی بادام درمان درمانی دفتر بستر تنها جوان جوانی تابستان تابستانی زمستان داستان داستانی ماهی کشتی رسمی
کیفی گوشی صندلی گلابی کاشی شکلات شکلاتی کلمات سلامت سلامتی امانت پایان پایانی میزان ارزان ارزانی انسان انسانی پهلوان گردان سازمان سازمانی
ساختمان ساختمانی قهرمان قهرمانی مردمان دیوانه رایانه دستگاه دستگاهی corner number flower shower tower letter""".split())


def suffix_ok(term: str, suffix: str) -> bool:
    """آیا چسبیدنِ `suffix` به ریشهٔ `term` «همان واژه» را می‌سازد؟ (۱۲/۲۲؛ فقط برای پسوندِ ناتهی)

    • «م/ت/ش»ِ تکی فقط بعد از ریشهٔ ۴حرفی به بالا (کتابش بله؛ کار ⇏ کارت، مرد ⇏ مردم، بار ⇏ بارش)؛
    • ریشهٔ دوحرفی فقط جمعِ «ها…» (گل ⇒ گلها؛ نه خر ⇒ خرید) و s انگلیسی. ورودی: دو رشتهٔ یکسان‌شده؛ خروجی: bool."""
    if suffix not in SUFFIXES or len(term) < 2:
        return False
    if len(term) == 2:
        return suffix.startswith("ها") or suffix == "s"
    return len(term) >= 4 or suffix not in ("م", "ت", "ش")


#: نشانه‌های عربی/فارسی که در بازهٔ حروفِ `_WORD` هستند و به واژه می‌چسبند («سیاست؛»، «چرا؟»)
_PUNCT = "،؛؟٪٫٬۔"


def _bare(word: str) -> str:
    """واژه بدونِ نشانه‌های چسبیدهٔ عربی/فارسی (`_PUNCT`) در دو سرش."""
    return str(word or "").strip(_PUNCT)


def stem_of(word: str, term: str) -> bool:
    """آیا `word` همان `term` است یا `term` + یک پسوندِ صرفیِ مجاز (`suffix_ok`)؟ واژهٔ مستقلِ هم‌شکل (`INDEPENDENT`: باران، کیفی…) نه.
    نشانهٔ چسبیده («سیاست؛») نادیده گرفته می‌شود."""
    word, term = _bare(word), _bare(term)
    if not word or not term:
        return False
    if word == term:
        return True
    return word not in INDEPENDENT and word.startswith(term) and suffix_ok(term, word[len(term):])


def matches(word: str, vocab: set[str]) -> bool:
    """آیا واژهٔ `word` با یکی از واژه‌های `vocab` یکی است، یا یکی «ریشه + پسوندِ صرفی»ِ دیگری است (ورزش ⇐ ورزشی/ورزشکار، کتاب ⇐ کتاب‌ها/کتابش)؟

    ۱۲/۲۰: تطبیقِ «پیشوندِ دلخواه» کنار رفت (جنگ ≠ جنگل، کار ≠ کارتون). ورودی: واژهٔ یکسان‌شده و مجموعهٔ واژه‌ها؛ خروجی: bool."""
    word = _bare(word)
    if word in vocab:
        return True
    for v in vocab:
        if stem_of(word, v) or stem_of(v, word):
            return True
    return False


def words(text: str) -> list[str]:
    """همهٔ واژه‌های یکسان‌شدهٔ متن به ترتیب و با تکرار (برای جست‌وجوی عبارتِ پشتِ‌سرِ‌هم در `phrase_in`)؛ نیم‌فاصله واژه را نمی‌شکند
    («فیلم‌های» ⇐ «فیلمهای» تا پسوندش با `stem_of` شناخته شود)."""
    return [_bare(w) for w in _WORD.findall(normalize(str(text or "").replace("\u200c", ""))) if _bare(w)]


def phrase_in(phrase: str, text_tokens: list[str]) -> bool:
    """آیا عبارتِ یکسان‌شدهٔ `phrase` (یک یا چند واژه با فاصله) پشتِ‌سرِ‌هم در `text_tokens` آمده است؟ هر واژه «ریشه + پسوندِ صرفی» هم پذیرفته است.

    ۱۲/۲۰: جای جست‌وجوی «زیررشته» را گرفت که «هرگز نکن»ِ «جنگ» را در «جنگل» هم پیدا می‌کرد. ورودی: عبارت و واژه‌های متن (بی‌حذفِ واژهٔ بی‌اطلاع)؛ خروجی: bool."""
    words = [w for w in str(phrase or "").split() if w]
    if not words or len(words) > len(text_tokens):
        return False
    for i in range(len(text_tokens) - len(words) + 1):
        if all(stem_of(text_tokens[i + j], w) for j, w in enumerate(words)):
            return True
    return False


#: یک «تکهٔ واژه» در متنِ خام: حرف/رقمِ فارسی و لاتین با اعراب و نیم‌فاصله، بی‌نشانه‌های `_PUNCT` و بی‌زیرخط
_CHUNK = re.compile("(?:(?![" + _PUNCT + "])[A-Za-z0-9\u0600-\u06ff\u200c\u200d])+")


def _unit_is(chunk: str, term: str) -> bool:
    """آیا تکهٔ خامِ `chunk` همان واژهٔ `term` است: کلِ تکه (نیم‌فاصله حذف) یا یکی از بخش‌های جداشده با نیم‌فاصله (جنگ‌زده ⇒ جنگ)؟"""
    whole = normalize(chunk.replace("\u200c", ""))
    return stem_of(whole, term) or any(stem_of(p, term) for p in normalize(chunk).split())


def spans(text: str, term: str) -> list[tuple[int, int]]:
    """بازه‌های (شروع، پایان) واژه یا عبارتِ `term` در متنِ **خام**، با همان قاعدهٔ «واژهٔ کامل + پسوند»ِ نگهبان (`stem_of`)، نه زیررشته.

    ۱۲/۲۲: پایهٔ اصلاحِ «حذفِ این واژه‌ها» تا «جنگ» دیگر «جنگل» را پاک نکند. عبارتِ چندواژه‌ای باید پشتِ‌سرِ‌هم بیاید؛ نوشتنِ همان عبارت با نیم‌فاصله
    («پیاده‌روی» برای «پیاده روی») هم پیدا می‌شود. ورودی: متن و عبارت؛ خروجی: بازه‌های بی‌هم‌پوشانی به ترتیب. اثرِ جانبی ندارد."""
    want = [_bare(w) for w in normalize(term).split() if _bare(w)]
    if not want:
        return []
    chunks = [(m.start(), m.end(), m.group(0)) for m in _CHUNK.finditer(str(text or ""))]
    joined, n, i, out = "".join(want), len(want), 0, []
    while i < len(chunks):
        if n > 1 and stem_of(normalize(chunks[i][2].replace("\u200c", "")), joined):
            out.append(chunks[i][:2])
        elif i + n <= len(chunks) and all(_unit_is(chunks[i + j][2], w) for j, w in enumerate(want)):
            out.append((chunks[i][0], chunks[i + n - 1][1]))
            i += n - 1
        i += 1
    return out


def overlap(text_tokens: list[str], vocab: set[str]) -> list[str]:
    """واژه‌های متن که در `vocab` هستند (برای نمایش به مالک: «این واژه‌ها با حوزهٔ کانال می‌خورند»)."""
    return [t for t in text_tokens if matches(t, vocab)]


def count_emoji(text: str) -> int:
    """تعدادِ شکلک‌ها (هر نویسهٔ تصویری یکی؛ «🔥🔥🔥» سه تا)."""
    return len(_EMOJI.findall(str(text or "")))


def strip_emoji(text: str, keep: int = 0) -> str:
    """شکلک‌های اضافه را حذف می‌کند و `keep` شکلکِ اول را نگه می‌دارد؛ چسبانده‌های بی‌صاحب (ZWJ/VS16) و فاصله‌های دوگانه هم پاک می‌شود."""
    seen = 0

    def repl(m):
        """شکلکِ n‌ام را اگر از سقف گذشته حذف می‌کند."""
        nonlocal seen
        seen += 1
        return m.group(0) if seen <= keep else ""

    out = _EMOJI.sub(repl, str(text or ""))
    if count_emoji(out) == 0:          # هیچ شکلکی نمانده ⇒ چسبانده‌های بی‌صاحب هم پاک می‌شوند
        out = _JOINERS.sub("", out)
    return re.sub(r"[ \t]{2,}", " ", out).strip()


def hashtags_in(text: str) -> list[str]:
    """هشتگ‌های متن (بدونِ #، به ترتیب و بدونِ تکرار)."""
    out: list[str] = []
    for m in _HASHTAG.finditer(str(text or "")):
        tag = m.group(1)
        if tag not in out:
            out.append(tag)
    return out


def body_without_hashtags(text: str) -> str:
    """متن بدونِ بخشِ هشتگ‌ها (برای سنجشِ طولِ کپشن و موضوع)."""
    return re.sub(r"[ \t]{2,}", " ", _HASHTAG.sub("", str(text or ""))).strip()


def exclamations(text: str) -> int:
    """تعدادِ علامتِ تعجب (فارسی/لاتین؛ «!!!» سه تا شمرده می‌شود)."""
    return len(re.findall(r"[!！]", str(text or "")))


def register(text: str) -> dict:
    """سطحِ زبان: {formal، colloquial، exclaim_per_100، words}؛ بر پایهٔ شمارشِ نشانه‌های فهرستِ بالا (نه هوش مصنوعی)."""
    norm = normalize(text)
    plain = norm.replace(" ", "")
    words = max(1, len(_WORD.findall(norm)))
    formal = sum(1 for m in FORMAL if normalize(m).replace(" ", "") in plain)
    colloq = sum(1 for m in COLLOQUIAL if normalize(m).replace(" ", "") in plain)
    return {"formal": formal, "colloquial": colloq, "exclaim_per_100": round(100.0 * exclamations(text) / words, 2), "words": words}


_EN_TO_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_LATIN_TOKEN = re.compile(r"[A-Za-z#@]|://")
_DECIMAL = re.compile(r"(?<=\d)\.(?=\d)")


def fa_text(text) -> str:
    """ارقامِ لاتینِ یک پیامِ فارسیِ نمایشی را فارسی می‌کند (۵۴٪، ۲٫۵) — مثلِ بقیهٔ پنل.

    توکنی (بخشِ بی‌فاصله) که حرفِ لاتین، هشتگ، @ یا نشانیِ وب دارد (مثلاً ‎#shop24‎ یا ‎F0‎) دست نمی‌خورد تا داده عوض نشود.
    ورودی: متن یا None؛ خروجی: متن. بی‌اثرِ جانبی.
    """
    def one(m):
        """یک توکن: اگر لاتین/هشتگ/نشانی ندارد، ممیز و ارقامش فارسی می‌شود."""
        tok = m.group(0)
        return tok if _LATIN_TOKEN.search(tok) else _DECIMAL.sub("٫", tok).translate(_EN_TO_FA)

    return re.sub(r"\S+", one, str(text if text is not None else ""))


def shorten(text: str, limit: int) -> str:
    """متن را در مرزِ جمله (یا کلمه) تا `limit` نویسه کوتاه می‌کند و در صورتِ لزوم «…» می‌گذارد."""
    text = str(text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for mark in ("۔", ".", "؟", "?", "!", "\n"):
        pos = cut.rfind(mark)
        if pos >= limit * 0.5:
            return cut[: pos + 1].strip()
    pos = cut.rfind(" ")
    return (cut[:pos] if pos >= limit * 0.5 else cut).rstrip(" ،,;؛") + "…"
