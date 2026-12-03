"""نرمال‌سازی و جست‌وجوی متنِ فارسی در سمتِ سرور (برای HS، واژه‌نامه، درس‌ها، کشورها و فهرست‌های فروشگاهی).

مشکل: متنِ ذخیره‌شده پر از کسره/تشدید/همزه و نیم‌فاصله (ZWNJ) است و کاربر هم «ي» و «ك» عربی یا فاصلهٔ معمولی می‌نویسد؛
`icontains`ِ خام این‌ها را یکی نمی‌داند و «گواهی مبدأ» را در «گواهیِ مبدأ» پیدا نمی‌کند.

راه‌حل: هر دو طرف (متنِ ذخیره‌شده و پرسشِ کاربر) به یک شکلِ استاندارد درمی‌آیند و بعد مقایسه می‌شوند:
* ي ى ئ ⇐ ی؛ ك ڪ ⇐ ک؛ ة ۀ ھ ⇐ ه؛ أ إ آ ٱ ⇐ ا؛ ؤ ⇐ و؛ همزهٔ تنها (ء) و کشیده (ـ) و اعراب (کسره، فتحه، ضمه، تشدید، تنوین ...) حذف؛
* رقم‌های فارسی و عربی ⇐ لاتین؛ حروفِ لاتین ⇐ کوچک؛
* هر نویسهٔ غیرِ حرف/رقم (از جمله ZWNJ، نقطه، خط‌تیره، «/») ⇐ فاصله و فاصله‌های پشت‌سرهم ⇐ یکی.
پرسش کلمه‌به‌کلمه سنجیده می‌شود (همهٔ کلمه‌ها باید در متن باشند) و اگر نشد، شکلِ «بی‌فاصله» هم امتحان می‌شود تا «پلی‌اتیلن»، «پلی اتیلن» و «پلیاتیلن» یکی باشند.

همهٔ توابع خالص‌اند (به دیتابیس وابسته نیستند) جز `filter_queryset` / `matching_ids` که فقط ستون‌های لازم را می‌خوانند و در پایتون می‌سنجند
(جدول‌های مرجع و آموزش کوچک‌اند؛ فهرست‌های فروشگاهی هم در حدِ چند هزار ردیف‌اند). خروجی‌ها از ۵۰۰۰ ردیف بیشتر نمی‌شوند.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

#: اعرابِ عربی/فارسی، علامت‌های قرآنی و کشیده (ـ): حذف می‌شوند
_MARKS = re.compile("[ؐ-ًؚ-ٰٟۖ-ۜ۟-۪ۤۧۨ-ۭـ]")
_TABLE = {
    **{ord(c): "ی" for c in "يىئۍێېۑ"},
    **{ord(c): "ک" for c in "كڪګ"},
    **{ord(c): "ه" for c in "ةۀھہۃ"},
    **{ord(c): "ا" for c in "أإآٱ"},
    ord("ؤ"): "و",
    ord("ء"): None,
    ord("‍"): None, ord("‎"): None, ord("‏"): None, ord("‪"): None, ord("‫"): None, ord("‬"): None,
    **{ord("۰") + i: str(i) for i in range(10)},
    **{ord("٠") + i: str(i) for i in range(10)},
}

#: سقفِ تعدادِ ردیفِ برگردانده‌شده از فیلترِ پایتونی
MAX_MATCHES = 5000


@lru_cache(maxsize=16384)
def normalize_fa(text) -> str:
    """متن را به شکلِ استانداردِ جست‌وجو درمی‌آورد (ورودی: هر مقدار؛ خروجی: رشتهٔ کوچک‌شده با کلمه‌های جداشده با یک فاصله).

    «گواهیِ مبدأ» و «گواهی مبدا» و «گواهي مبدأ» هر سه می‌شوند «گواهی مبدا»؛ «پلی‌اتیلن» می‌شود «پلی اتیلن». None و خالی ⇐ رشتهٔ خالی.
    """
    if text is None:
        return ""
    s = unicodedata.normalize("NFKC", str(text))
    s = _MARKS.sub("", s).translate(_TABLE).casefold()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def compile_query(q) -> tuple[list[str], str]:
    """پرسش را به (فهرستِ کلمه‌های نرمال‌شده، شکلِ بی‌فاصله) تبدیل می‌کند؛ پرسشِ خالی ⇐ ([], '')."""
    toks = normalize_fa(q).split()
    return toks, "".join(toks)


def text_matches(haystack_norm: str, toks: list[str], joined: str) -> bool:
    """آیا متنِ نرمال‌شده با پرسشِ کامپایل‌شده می‌خواند؟ همهٔ کلمه‌ها در متن باشند، یا (برای پرسشِ ≥ ۳ نویسه) شکلِ بی‌فاصله در متنِ بی‌فاصله باشد."""
    if not toks:
        return True
    if all(t in haystack_norm for t in toks):
        return True
    return len(joined) >= 3 and joined in haystack_norm.replace(" ", "")


def contains(q, *fields) -> bool:
    """میانبرِ آزمون/استفادهٔ تکی: آیا پرسشِ `q` در یکی از متن‌های `fields` (پس از نرمال‌سازی) هست؟"""
    toks, joined = compile_query(q)
    return text_matches(normalize_fa(" ".join(str(f) for f in fields if f)), toks, joined)


def matching_ids(qs, fields, q, limit: int = MAX_MATCHES) -> list:
    """شناسهٔ ردیف‌هایی از `qs` که پرسشِ `q` در (هر ترکیبی از) ستون‌های `fields` آن‌ها هست؛ به ترتیبِ خودِ `qs`.

    `fields` می‌تواند مسیرِ رابطه هم باشد (مثلاً «party__name_fa»). پرسشِ خالی ⇐ همهٔ ردیف‌ها (تا سقف).
    """
    toks, joined = compile_query(q)
    out: list = []
    for row in qs.values_list("pk", *fields):
        if not toks or text_matches(normalize_fa(" ".join(str(v) for v in row[1:] if v)), toks, joined):
            out.append(row[0])
            if len(out) >= limit:
                break
    return out


def filter_queryset(qs, fields, q):
    """`qs` را به ردیف‌هایی که پرسشِ فارسی `q` در ستون‌های `fields` آن‌هاست محدود می‌کند (ترتیب و بقیهٔ فیلترها حفظ می‌شود)."""
    if not compile_query(q)[0]:
        return qs
    return qs.filter(pk__in=matching_ids(qs, fields, q))
