"""ابزارِ متنِ فارسی برای «هویتِ کانال»: یکسان‌سازیِ نویسه‌ها، واژه‌شکنی، شمارشِ شکلک/هشتگ/اِگزلاماسیون و نشانه‌های
رسمی/محاوره‌ای (`normalize`، `tokens`، `count_emoji`، `hashtags_in`، `register`).

Small, dependency-free Persian text helpers shared by the guard, the wizard and the algorithm checks.

Why not a stemmer: the guard compares an item with a handful of owner-written keywords («قهوه», «دانه»). The same word
appears as «قهوه‌ها», «قهوه‌ای», «قهوه را»; matching by a normalised *prefix of length ≥ 3* (and equality for shorter words)
is crude, but it is predictable, fast, explainable to the owner («این واژه در متن پیدا شد») and never needs a model.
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


def matches(word: str, vocab: set[str]) -> bool:
    """آیا واژهٔ `word` با یکی از واژه‌های `vocab` یکی است یا (برای واژه‌های ≥۴ نویسه) یکی پیشوندِ دیگری است؟"""
    if word in vocab:
        return True
    if len(word) < 4:
        return False
    for v in vocab:
        if len(v) >= 4 and (word.startswith(v) or v.startswith(word)):
            return True
    return False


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
