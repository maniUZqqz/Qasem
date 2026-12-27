"""ابزارهای متنِ فارسی: `en_digits`/`fa_digits` (تبدیلِ ارقام)، `fa_datetime` (تاریخ شمسی)، `normalize`
(یکدست‌سازیِ نویسه‌ها)، `contains_phrase` (جست‌وجوی عبارت، با گزینهٔ نادیده‌گرفتنِ نفی).
در بررسی‌های متنیِ فارسی (مثلاً کیفیتِ خروجیِ AI و آزمون‌ها) استفاده می‌شود.

Small Persian-text helpers shared by the checks that read Persian prose.

Why this exists: the same sentence can be typed in several byte-different
ways — Persian or Arabic-Indic or Latin digits, with or without a half-space
(ZWNJ), with Arabic ي/ك from an old keyboard, with a kasra mark that the
brand copy uses («جایگزینِ مربی»). A "never say" list written one way and a
caption written another way must still meet, otherwise the protection looks
on but silently misses the very words the owner banned.
"""
from __future__ import annotations

import re

_FA_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_EN_TO_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

# ZWNJ, ZWJ, LRM/RLM, tatweel, and the Arabic short-vowel / kasra marks.
_STRIP = re.compile("[\u200c\u200d\u200e\u200f\u0640\u064b-\u065f\u0670]")
_PERCENT = str.maketrans({"٪": "%"})
_LETTERS = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ۀ": "ه", "ة": "ه"})
_SPACES = re.compile(r"\s+")


def en_digits(text: str) -> str:
    """Persian and Arabic-Indic digits -> ASCII digits."""
    return (text or "").translate(_FA_TO_EN)


#: پسوندهایی که واژه را عوض نمی‌کنند (کشاورزان، عطرهای، باغداری)
_SUFFIX = r"(?:هایی|های|ها|ان|انی|ات|ی|ای|یی|مان|تان|شان|م|ت|ش|s|es|ing)?"


def has_word(text: str, *words: str) -> bool:
    """آیا یکی از واژه‌ها به‌عنوانِ واژهٔ کامل (با پسوندِ جمع و نسبت) در متن هست؟ ورودی: متن، واژه‌ها؛ خروجی: bool.

    چرا: جست‌وجوی زیررشته «گل» را در «گلخانه» و «فر» را در «فروشنده» می‌دید؛ شخصیتِ یک فروشگاهِ آبیاری «عاشقانه» و فروشنده «موفرفری» می‌شد (۱۴۰۵/۱۰/۰۵)."""
    hay = normalize(text).lower()
    return any(re.search(rf"(?<!\w){re.escape(normalize(w).lower())}{_SUFFIX}(?!\w)", hay) for w in words if w)


def fa_digits(text) -> str:
    """ASCII digits -> Persian digits (for text a person will read)."""
    return str(text if text is not None else "").translate(_EN_TO_FA)


def fa_datetime(value, *, with_time: bool = True) -> str:
    """A moment as a person in Iran reads it: «۱۴۰۵/۰۸/۲۳ ۰۶:۰۰», Tehran time.

    `value` is an ISO string or a datetime (naive = UTC). Anything unreadable
    gives "" so a caller can fall back to a plain sentence. The panel used to
    print «۲۰۲۶-۱۱-۱۴ ۰۲:۳۰» (UTC, Gregorian) next to «۱۴۰۵/۸/۲۳» (Tehran,
    Shamsi) on the same card.
    """
    import datetime as dt

    from apps.common.versioning import gregorian_to_jalali

    if isinstance(value, str):
        try:
            when = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return ""
    elif isinstance(value, dt.datetime):
        when = value
    else:
        return ""
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo

        when = when.astimezone(ZoneInfo("Asia/Tehran"))
    except Exception:  # no tz database: Iran has used a fixed +03:30 since 2022
        when = when.astimezone(dt.timezone(dt.timedelta(hours=3, minutes=30)))
    jy, jm, jd = gregorian_to_jalali(when.year, when.month, when.day)
    text = f"{jy:04d}/{jm:02d}/{jd:02d}"
    if with_time:
        text += f" {when.hour:02d}:{when.minute:02d}"
    return fa_digits(text)


def normalize(text: str) -> str:
    """A comparison form: casefolded, ASCII digits, no half-spaces or marks,
    Persian letters unified, single spaces. Never shown to a person."""
    t = en_digits(text or "")
    t = _STRIP.sub("", t)
    t = t.translate(_LETTERS).translate(_PERCENT)
    # "98 %" and "98%" are the same claim
    t = re.sub(r"(\d)\s+%", r"\1%", t)
    return _SPACES.sub(" ", t).casefold().strip()


# A clause ends at sentence punctuation, a comma, a colon or a bracket. Persian
# puts the finite verb (and with it «نیست» / «نمی‌…») at the END of the clause,
# so the negation of «جایگزینِ مربی» is looked for after the phrase, inside the
# same clause.
_CLAUSE_END = re.compile(r"[.!؟?؛;:\n،,()\[\]«»\"—–]")
# Words that open a NEW clause; a negation behind one of them belongs to
# something else («تضمین می‌دهیم و پشتیبانی نداریم» is not a negated guarantee).
_CLAUSE_JOINERS = frozenset({"و", "اما", "ولی", "بلکه", "که", "تا", "یا", "پس", "ولیکن", "امّا"})
# Negated verb forms, compared after `normalize` (half-spaces are gone):
# نیست/نیستیم/نبود/ندارد/نخواهد/نمی‌کنیم («نمی کنیم» too)/نشد/نکن…
_NEGATED_WORD = re.compile(r"^(?:نیست\w*|نبود\w*|ندار\w*|نخواه\w*|نمی\w*|نشد\w*|نشو\w*|نکن\w*|نباش\w*|نباید)$")
# «نه» / «هرگز» right before the phrase, or a negated verb right before it
# («چغر نمی‌خواهد جایگزین مربی شود»).
_NEGATING_HEAD = re.compile(r"^(?:نه|هرگز|هیچ‌وقت|هیچوقت|نباید)$")
_WORD = re.compile(r"\w+")
_TAIL_WORDS = 6
_HEAD_WORDS = 2


def _is_negated(norm_text: str, start: int, end: int) -> bool:
    """Whether the occurrence `norm_text[start:end]` is stated as NOT true.

    «چغر جایگزینِ مربی نیست» and «نتیجه را تضمین نمی‌کنیم» are exactly the
    answers the brand wants the agent to give, yet both contain the phrase the
    owner banned for the *claim* («جایگزین مربی», «تضمین»). A guard that cannot
    tell a claim from its denial rejects the correct answer to the flagship
    question «جای مربی رو می‌گیره؟» and sends the chat to a human.
    """
    tail = _WORD.findall(_CLAUSE_END.split(norm_text[end:], maxsplit=1)[0])
    for word in tail[:_TAIL_WORDS]:
        if word in _CLAUSE_JOINERS:
            break
        if _NEGATED_WORD.match(word):
            return True
    head_clause = _WORD.findall(_CLAUSE_END.split(norm_text[:start])[-1])
    head = head_clause[-_HEAD_WORDS:]
    for i, word in enumerate(head):
        if word == "نه" and i + 1 < len(head) and head[i + 1] == "تنها":
            continue  # «نه تنها جایگزین مربی است» is a claim, not a denial
        if _NEGATING_HEAD.match(word) or _NEGATED_WORD.match(word):
            return True
    return False


def contains_phrase(text: str, phrase: str, *, ignore_negated: bool = False) -> bool:
    """Whether the normalised `phrase` occurs in the normalised `text`.

    With `ignore_negated`, an occurrence the sentence itself denies
    («چغر جایگزینِ مربی نیست») does not count. Still no stemmer or model: a
    short window around the phrase is read for a negated verb, so the rule is
    cheap, predictable and works when the AI is off.
    """
    p = normalize(phrase)
    if not p:
        return False
    t = normalize(text)
    start = t.find(p)
    while start != -1:
        if not ignore_negated or not _is_negated(t, start, start + len(p)):
            return True
        start = t.find(p, start + 1)
    return False


# ───────────────────────────── بهداشتِ رقم و تاریخ در متنِ فارسی (۱۲/۰۵)

#: نشانه‌هایی که رقمشان لاتین می‌ماند چون ماشین‌خوان‌اند: نشانی، ایمیل، دامنه، کدِ کالا (PE100، DN25، 3/4in)، رقم‌دنبالهٔ بلند (تلفن، شناسه)
_LATIN_KEEP = re.compile(
    r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.-]+"
    r"|\b[A-Za-z][A-Za-z0-9-]*(?:\.[A-Za-z0-9-]+)+(?:/\S*)?"
    r"|\b[A-Za-z]{1,6}[-_/]?\d[\w./-]*"
    r"|\b\d{3,}(?:-\d{2,})+\b|\b\d{9,}\b|\+\d[\d\s-]{8,}\d")
_ARABIC_TO_FA = str.maketrans("٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹")
_THOUSANDS = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+)(?![\d,])")
_DECIMAL = re.compile(r"(?<![\d.])(\d+)\.(\d+)(?![\d.])")
_ISO_DATE = re.compile(r"(?<!\d)(20\d\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?!\d)")


def fa_text_digits(text) -> str:
    """رقم‌های متنِ فارسی را یکدست فارسی می‌کند، جز نشانه‌های ماشین‌خوان (نشانی، ایمیل، دامنه، کدِ کالا مثل PE100، تلفنِ بلند).

    «12.5» ⇒ «۱۲٫۵»، «1,300» ⇒ «۱٬۳۰۰»، «75، 63، 90» ⇒ «۷۵، ۶۳، ۹۰». ورودی: text؛ خروجی: str. بی‌اثرِ تکرارپذیر (اجرای دوباره همان را می‌دهد).
    """
    src = str(text if text is not None else "")
    kept: list[str] = []

    def stash(m):
        """نشانهٔ ماشین‌خوان را موقتاً کنار می‌گذارد تا رقمش دست‌نخورده بماند."""
        kept.append(m.group(0))
        return f"{len(kept) - 1}"

    work = _LATIN_KEEP.sub(stash, src)
    work = _THOUSANDS.sub(lambda m: m.group(1).replace(",", "٬"), work)
    work = _DECIMAL.sub(lambda m: f"{m.group(1)}٫{m.group(2)}", work)
    work = fa_digits(work).translate(_ARABIC_TO_FA)
    return re.sub("(\d+)", lambda m: kept[int(m.group(1))], work)


def latin_phone(text) -> str:
    """شمارهٔ تلفن/واتساپ با رقم‌های لاتین و بدونِ فاصله و خط‌تیره («۰۹۱۹-۹۱۲ ۲۵۱۷» ⇒ «09199122517»)؛ برای لینکِ tel:/wa.me و شمارهٔ قابلِ‌لمس."""
    t = en_digits(str(text or ""))
    keep = "+" if t.strip().startswith("+") else ""
    return keep + re.sub(r"\D", "", t)


def wa_link(raw) -> str:
    """نشانیِ https://wa.me/<شمارهٔ بین‌المللی> با رقم‌های لاتین از یک نشانی یا شمارهٔ ایرانی؛ نامعتبر ⇒ ''."""
    t = latin_phone(raw)
    if "wa.me/" in str(raw or ""):
        m = re.search(r"wa\.me/(\+?\d+)", en_digits(str(raw)))
        t = m.group(1) if m else ""
    t = t.lstrip("+")
    if t.startswith("00"):
        t = t[2:]
    if t.startswith("0") and len(t) == 11:
        t = "98" + t[1:]
    return f"https://wa.me/{t}" if t.isdigit() and 10 <= len(t) <= 15 else ""


def jalalize_iso_dates(text) -> str:
    """تاریخِ میلادیِ ISO («2026-12-03») داخلِ متنِ فارسی را به شمسی («۱۴۰۵/۰۹/۱۲») درمی‌آورد؛ بقیهٔ متن دست‌نخورده."""
    from apps.common.versioning import gregorian_to_jalali

    def sub(m):
        """یک تاریخِ ISO را به شمسی تبدیل می‌کند."""
        jy, jm, jd = gregorian_to_jalali(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return fa_digits(f"{jy:04d}/{jm:02d}/{jd:02d}")

    return _ISO_DATE.sub(sub, str(text if text is not None else ""))


def iso_dates_in(text) -> list[str]:
    """تاریخ‌های ISO میلادی که در متن مانده (برای بازرسیِ «تاریخِ میلادی در متنِ فارسی نیاید»)."""
    return [m.group(0) for m in _ISO_DATE.finditer(str(text or ""))]


def mixed_digits(text) -> bool:
    """True اگر متن هم رقمِ لاتین و هم رقمِ فارسی دارد (بیرون از نشانه‌های ماشین‌خوان) — نشانهٔ ناهمگونی."""
    work = _LATIN_KEEP.sub(" ", str(text or ""))
    return bool(re.search(r"[0-9]", work)) and bool(re.search(r"[۰-۹]", work))


def sort_numeric_list(values: list[str]) -> list[str]:
    """فهرستِ مقدارها؛ اگر همه عددند صعودی و بی‌تکرار («75، 63، 90» ⇒ 63، 75، 90)، وگرنه همان ترتیب و بی‌تکرار."""
    seen: list[str] = []
    for v in values:
        v = str(v).strip()
        if v and v not in seen:
            seen.append(v)
    try:
        nums = [(float(en_digits(v).replace("٫", ".").replace(",", ".")), v) for v in seen]
    except ValueError:
        return seen
    return [v for _n, v in sorted(nums, key=lambda x: x[0])]


# ───────────────────────────── یکتاسازیِ جمله‌های هم‌معنا (توضیحِ تکراریِ فروشگاه)

#: واژه‌های ربطی که در سنجشِ «این جمله قبلاً گفته شده؟» نادیده‌اند
_STOP_FA = frozenset({"و", "از", "با", "برای", "در", "به", "که", "را", "یا", "هم", "این", "آن", "تا", "بر", "هر", "یک", "های", "ها", "است", "می"})
_SENT_SPLIT = re.compile(r"(?<=[.!؟?؛])\s+")


def _content_tokens(sentence: str) -> set[str]:
    """واژه‌های معنادارِ یک جمله (بی‌اعراب و نیم‌فاصله، بدونِ حروفِ ربط) برای سنجشِ هم‌پوشانی. رقم (حتی تک‌رقمی) هم معنادار است: «آبپاش — ۵ خانواده، ۶ کالا» با عددهای تازه تکرارِ
    «آبپاش…»ِ جملهٔ اول نیست (۱۲/۰۶: گروهِ «آبپاش» از فهرستِ گروه‌های توضیحِ فروشگاه افتاده بود)."""
    return {w for w in re.findall(r"\w+", normalize(sentence)) if (len(w) > 1 or w.isdigit()) and w not in _STOP_FA}


def dedupe_text(text, covered: float = 0.85, min_tokens: int = 3) -> str:
    """جمله‌ای که (دست‌کم ``covered`` از) واژه‌های معنادارش پیش‌تر در همین متن آمده حذف می‌شود؛ ترتیب و خط‌های خالی می‌ماند.

    مثال: توضیحِ فروشگاه «آبپاش، اتصالات و شیرآلاتِ آبیاری برای مزرعه… مستقیم از تولیدکننده.» و سطرِ بعدی «آبپاش، اتصالات و شیرآلات برای مزرعه…؛ مستقیم از
    تولیدکننده.» ⇒ سطرِ دوم دوباره نمی‌آید. جمله‌های کوتاه‌تر از ``min_tokens`` واژه و جمله‌هایی که عدد/واژهٔ تازه دارند می‌مانند. بی‌اثرِ تکرارپذیر."""
    seen: set[str] = set()
    out: list[str] = []
    for line in str(text if text is not None else "").splitlines():
        if not line.strip():
            out.append("")
            continue
        kept = []
        dropped_prev = False
        for sent in _SENT_SPLIT.split(line.strip()):
            toks = _content_tokens(sent)
            ratio = len(toks & seen) / len(toks) if toks else 0.0
            # جملهٔ کوتاهِ کاملاً-تکراری که پشتِ جملهٔ حذف‌شدهٔ همان سطر می‌آید («…؛ مستقیم از تولیدکننده.») هم حذف می‌شود
            if toks and ((len(toks) >= min_tokens and ratio >= covered) or ((dropped_prev or len(toks) >= 2) and ratio >= 1.0)):
                dropped_prev = True
                continue
            dropped_prev = False
            kept.append(sent)
            seen |= toks
        if kept:
            out.append(" ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def replace_latin_brand(text, latin: str, fa: str) -> str:
    """نامِ لاتینِ برند را در متنِ فارسی با نامِ فارسی عوض می‌کند (هشتگِ «#ABAone» ⇒ «#اباوان»)؛ نشانی، دامنه، ایمیل و کدِ کالا («abaone.net») دست‌نخورده.

    ورودی: text، latin («ABAone»)، fa («اباوان»)؛ خروجی: str. حساس‌به‌حروف نیست؛ نامِ لاتین بخشی از واژهٔ لاتینِ بزرگ‌تر (مثلاً ABAoneX) نمی‌شود. بی‌اثرِ تکرارپذیر."""
    src = str(text if text is not None else "")
    if not latin or not fa or latin.strip().lower() == fa.strip().lower():
        return src
    kept: list[str] = []

    def stash(m):
        """نشانهٔ ماشین‌خوان (نشانی/دامنه/ایمیل) را موقتاً کنار می‌گذارد."""
        kept.append(m.group(0))
        return f"{len(kept) - 1}"

    work = _LATIN_KEEP.sub(stash, src)
    work = re.sub(rf"(?<![A-Za-z0-9]){re.escape(latin.strip())}(?![A-Za-z0-9])", fa.strip(), work, flags=re.I)
    return re.sub("(\d+)", lambda m: kept[int(m.group(1))], work)


_HARAKAT = re.compile("[\u064B-\u0652\u0670]")


_FA = "آ-ی"
_DETACHED_PLURAL = re.compile(rf"(?<=[{_FA}])[ ]+(ها|های|هایی|هایم|هایت|هایش|هایمان|هایتان|هایشان)(?![{_FA}\u200c])")
_DETACHED_MI = re.compile(rf"(?<![{_FA}\u200c])(ن?می)[ ]+(?=[{_FA}]{{2,}})")
_DETACHED_BEST = re.compile(rf"(?<=[{_FA}]{{2}})[ ]+ترین(?![{_FA}\u200c])")
_DETACHED_TAKING = re.compile(rf"(?<![{_FA}\u200c])(اندازه|نتیجه|تصمیم|بهره|سخت|یاد|جلو|شکل|قالب|پی|اوج|نمونه|فاصله)[ ]+(گیری|گیری‌های?|گیر)(?![{_FA}\u200c])")
# فقط با این ریشه‌ها؛ «این کار شدنی است» جمله‌ای جداست و نباید بچسبد
_DETACHED_ABLE = re.compile(rf"(?<![{_FA}\u200c])(تنظیم|تمام|فراموش|حل|تعویض|تعمیر|جدا|باز|خم|شارژ|باور|توصیف|وصف|کنترل)[ ]+(ن?شدنی|ن?کردنی)(?![{_FA}\u200c])")


#: «ضربه ای»، «قطره ای»، «حرفه ای» ⇐ با نیم‌فاصله (نامِ کالا روی پوسترِ آبپاشِ اباوان)؛ «ای کاش» و «ای دوست» ندا است و دست نمی‌خورد
_DETACHED_EI = re.compile(rf"(?<=[{_FA}]{{2}}ه)[ ]+ای(?![{_FA}\u200c])(?!\s+(?:کاش|که|دوست|یار|خدا|جان|وای|مردم|همه))")


#: حرفِ روسی ⇐ هم‌صدای فارسی‌اش. مدلِ محلی گاهی وسطِ واژهٔ فارسی حرفِ الفبای دیگری می‌نویسد («با Чغر»، فیلم‌نامهٔ ۳۴ چغر، ۱۴۰۵/۱۰/۰۶)
_CYRILLIC = str.maketrans({
    "а": "ا", "б": "ب", "в": "و", "г": "گ", "д": "د", "е": "ه", "ё": "یو", "ж": "ژ", "з": "ز", "и": "ی", "й": "ی", "к": "ک", "л": "ل", "м": "م", "н": "ن", "о": "و", "п": "پ",
    "р": "ر", "с": "س", "т": "ت", "у": "و", "ф": "ف", "х": "خ", "ц": "تس", "ч": "چ", "ш": "ش", "щ": "ش", "ъ": "", "ы": "ی", "ь": "", "э": "ا", "ю": "یو", "я": "یا"})
_ALIEN = "\u0530-\u05ff\u0900-\u0dff\u0e00-\u0e7f\u10a0-\u10ff\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af"
_HAS_ALIEN = re.compile(f"[\u0400-\u04ff{_ALIEN}\u3000-\u303f\uff01-\uff1f]")
_CYR_AND = re.compile(rf"(?<=[{_FA}] )[иИ](?= [{_FA}])")
_CYR_IN = re.compile(rf"(?<=[{_FA}\u200c])[\u0400-\u04ff]+|[\u0400-\u04ff]+(?=[{_FA}\u200c])")
_WIDE = str.maketrans({"，": "،", "、": "،", "。": ".", "：": ":", "；": "؛", "！": "!", "？": "؟", "（": "(", "）": ")"})
_WIDE_MARK = re.compile(rf"(?<=[{_FA}۰-۹])[，、。：；！？（）]")
_ALIEN_RUN = re.compile(rf"(?<=[{_FA}])[ \u200c]?[{_ALIEN}]+|[{_ALIEN}]+[ \u200c]?(?=[{_FA}])")


def native_letters(text) -> str:
    """حرفِ الفبای دیگر در متنِ فارسی: حرفِ روسیِ وسطِ واژه به هم‌صدای فارسی‌اش برمی‌گردد («Чغر» ⇒ «چغر») و واژهٔ چینی یا هندیِ چسبیده به متنِ فارسی برداشته می‌شود.

    ورودی: text؛ خروجی: str (بی‌اثرِ تکرارپذیر). متنی که خودش روسی یا چینی است و لاتین دست نمی‌خورد. همهٔ جواب‌های مدلِ متن از این‌جا رد می‌شوند
    (`services.ai.ollama.strip_reasoning`)."""
    t = str(text if text is not None else "")
    if not _HAS_ALIEN.search(t):
        return t
    t = _CYR_AND.sub("و", t)
    t = _CYR_IN.sub(lambda m: m.group(0).lower().translate(_CYRILLIC), t)
    t = _WIDE_MARK.sub(lambda m: m.group(0).translate(_WIDE), t)
    return _ALIEN_RUN.sub("", t)


def half_spaces(text) -> str:
    """نیم‌فاصلهٔ جاافتاده در متنِ نمایشی: «لوله ها» ⇒ «لوله‌ها»، «می توانید» ⇒ «می‌توانید»، «مهم ترین» ⇒ «مهم‌ترین».

    ورودی: text؛ خروجی: str (بی‌اثرِ تکرارپذیر). «تر» تنها دست نمی‌خورد («هوای تر»). مدلِ محلی گاهی این‌ها را جدا می‌نویسد و روی پوستر و فیلم
    غلطِ املایی دیده می‌شد (موشنِ ۱۰۲ اباوان، ۱۴۰۵/۱۰/۰۶). غلطِ یک‌حرفی هم همین‌جا درست می‌شود (`spelling.fix`)."""
    from .spelling import fix

    t = fix(text)
    t = _DETACHED_PLURAL.sub("\u200c\\1", t)
    t = _DETACHED_MI.sub("\\1\u200c", t)
    t = _DETACHED_EI.sub("\u200cای", _DETACHED_BEST.sub("\u200cترین", t))
    return _DETACHED_TAKING.sub("\\1\u200c\\2", _DETACHED_ABLE.sub("\\1\u200c\\2", t))


def strip_marks(text) -> str:
    """نشانه‌های اعراب (کسره/فتحه/ضمه/تنوین/سکون/شدّه) را برمی‌دارد: «شیرآلاتِ آبیاری» ⇒ «شیرآلات آبیاری». برای متنِ قابلِ‌انتشارِ اینستاگرام که
    کسرهٔ اضافه در آن غیرِ معمول است (۱۲/۰۵)؛ نیم‌فاصله و بقیهٔ نویسه‌ها دست‌نخورده. بی‌اثرِ تکرارپذیر."""
    return _HARAKAT.sub("", str(text if text is not None else ""))

