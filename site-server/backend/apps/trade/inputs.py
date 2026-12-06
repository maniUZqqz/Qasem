"""اعتبارسنجیِ ورودیِ API بخشِ تجارت: شناسه‌ها، سال، مبلغ‌ها، فهرستِ «هزینه‌های دیگر» و تاریخ‌ها.

چرا این فایل هست: ورودیِ بدشکل نباید ۵۰۰ بدهد. پیش از این، «۱٬۲۰۰» یا «abc» برای `freight` در ساختِ سند `InvalidOperation` می‌انداخت،
`1e400` پذیرفته و در عکسِ لحظه‌ای ذخیره می‌شد، و شناسهٔ غیرعددی در فیلترِ فهرست‌ها (`?party=abc`) یا شناسهٔ بسیار بزرگ `OverflowError` می‌داد.
اینجا همهٔ آن‌ها به `TradeError` (پاسخِ ۴۰۰ با پیامِ فارسی) تبدیل می‌شوند؛ ویوها و `docs_pdf.make_snapshot` از همین توابع استفاده می‌کنند.

قاعده‌ها
* رقم‌های فارسی/عربی و جداکنندهٔ هزارگان («۱٬۲۰۰»، «1,200»، «1 200») در مبلغ‌ها پذیرفته می‌شوند (همان `apps.common.numbers`)؛ در «شناسه» فقط رقم.
* مبلغ‌ها عددِ متناهی و نامنفی در بازهٔ [۰، ۱۰¹⁵] هستند؛ NaN، بی‌نهایت، `1e400` و رشتهٔ بلند رد می‌شوند. دقتِ ذخیره دو رقمِ اعشار است.
* هیچ تابعی دیتابیس را نمی‌خواند؛ همه خالص‌اند و آزمونِ واحد دارند (`tests_fuzz.InputsTests`).
"""
from __future__ import annotations

import datetime as dt
import json
import re
from decimal import ROUND_HALF_UP, Decimal

from . import calc
from .services import TradeError

#: بزرگ‌ترین شناسهٔ مجاز (عددِ صحیحِ ۳۲ بیتی؛ شناسه‌های ما هرگز به آن نمی‌رسند ولی پایگاه‌های دیگر بیشتر را نمی‌پذیرند)
MAX_ID = 2_147_483_647
#: سقفِ هر مبلغِ ورودی در ساختِ سند (۱۰¹⁵؛ هزار تریلیون واحد)
MONEY_MAX = Decimal("1e15")
#: بیشینهٔ تعدادِ ردیفِ «هزینه‌های دیگر» و طولِ متن‌ها
MAX_CHARGES = 20
MAX_LABEL = 80
MAX_TEXT = 2000
#: بازهٔ سالِ میلادیِ مجاز برای فیلترِ سال
YEAR_MIN, YEAR_MAX = 1900, 2200
#: بازهٔ مجازِ تاریخ در ورودی‌ها (جلوی `date + timedelta` ِ سرریز را می‌گیرد)
DATE_MIN, DATE_MAX = dt.date(1900, 1, 1), dt.date(2200, 12, 31)
#: سقفِ «روز» برای مهلت‌ها و تنظیم‌ها
DAYS_MAX = 3650

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_TO_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
#: نامِ فارسیِ پارامترهای فیلتر برای پیامِ خطا («فیلترِ party» ⇒ «فیلترِ طرفِ معامله»)
PARAM_LABELS = {"party": "طرفِ معامله", "deal": "پرونده", "year": "سال", "id": "شناسه", "product": "کالا", "store": "فروشگاه"}
_ID_RE = re.compile(r"\d{1,10}")
_TWO = Decimal("0.01")


def fa_num(value) -> str:
    """عدد (یا هر متنِ دارای رقم) ⇒ همان با رقم‌های فارسی؛ فقط برای پیام‌های خطا، تا «ردیف 1» در متنِ فارسی نیاید."""
    return str(value).translate(_TO_FA)


def filter_label(param: str) -> str:
    """برچسبِ فارسیِ یک پارامترِ فیلتر برای پیامِ خطا: «فیلترِ طرفِ معامله»؛ نامِ ناشناخته همان‌طور که هست می‌آید."""
    return f"فیلترِ {PARAM_LABELS.get(param, param)}"


def _pow10_text(hi: Decimal) -> str:
    """سقفِ مبلغ را خوانا می‌نویسد: ۱۰¹⁵ ⇒ «۱۰ به توانِ ۱۵»؛ عددِ دیگر ⇒ همان با رقمِ فارسی."""
    exp = hi.adjusted()
    if hi == Decimal(10) ** exp:
        return f"۱۰ به توانِ {fa_num(exp)}"
    return fa_num(f"{hi:f}")


def parse_id(value, label: str = "شناسه") -> int:
    """شناسهٔ عددیِ مثبت را می‌خواند («۱۲» و «12» هر دو درست است).

    ورودی: مقدار (رشته/عدد)، برچسبِ فارسی برای پیام. خروجی: int در [۱، MAX_ID].
    خطا: TradeError با کدِ `bad_id` (۴۰۰) برای غیرعددی، بولی، منفی، صفر و بسیار بزرگ.
    """
    if isinstance(value, bool) or value is None:
        raise TradeError(f"«{label}» باید یک شناسهٔ عددی باشد.", "bad_id")
    if isinstance(value, int):
        n = value
    else:
        text = str(value).translate(_DIGITS).strip()
        if not _ID_RE.fullmatch(text):
            raise TradeError(f"«{label}» باید یک شناسهٔ عددی باشد (دریافت شد: {str(value)[:30]!r}).", "bad_id")
        n = int(text)
    if not 1 <= n <= MAX_ID:
        raise TradeError(f"«{label}» در بازهٔ مجاز نیست.", "bad_id")
    return n


def parse_year(value, label: str = "سال") -> int:
    """سالِ میلادیِ فیلتر (۱۹۰۰ تا ۲۲۰۰؛ رقم‌های فارسی هم قبول است). نامعتبر ⇒ TradeError با کدِ `bad_year`."""
    try:
        n = parse_id(value, label)
    except TradeError:
        raise TradeError(f"«{label}» باید عددِ چهاررقمیِ سالِ میلادی باشد.", "bad_year") from None
    if not YEAR_MIN <= n <= YEAR_MAX:
        raise TradeError(f"«{label}» باید بین {fa_num(YEAR_MIN)} و {fa_num(YEAR_MAX)} باشد.", "bad_year")
    return n


def parse_date(value, label: str = "تاریخ") -> dt.date | None:
    """تاریخِ ISO (`YYYY-MM-DD`) را می‌خواند؛ خالی ⇒ None؛ نامعتبر یا بیرون از ۱۹۰۰ تا ۲۲۰۰ ⇒ TradeError با کدِ `bad_date`."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, dt.datetime):
        value = value.date()
    if isinstance(value, dt.date):
        d = value
    else:
        try:
            d = dt.date.fromisoformat(str(value).translate(_DIGITS).strip())
        except ValueError:
            raise TradeError(f"«{label}» باید به شکلِ YYYY-MM-DD باشد.", "bad_date") from None
    if not DATE_MIN <= d <= DATE_MAX:
        raise TradeError(f"«{label}» باید بین سال‌های {fa_num(DATE_MIN.year)} و {fa_num(DATE_MAX.year)} باشد.", "bad_date")
    return d


def parse_money(value, label: str, *, hi: Decimal = MONEY_MAX) -> Decimal | None:
    """مبلغِ نامنفیِ ورودی را به Decimal (دو رقمِ اعشار) تبدیل می‌کند؛ خالی/None ⇒ None.

    می‌پذیرد: عدد، رشتهٔ لاتین/فارسی/عربی با جداکنندهٔ هزارگان («۱٬۲۰۰»، «1,200»). رد می‌کند: غیرعدد، NaN، بی‌نهایت، `1e400`، منفی،
    بزرگ‌تر از `hi`، لیست/دیکشنری/بولی، و رشتهٔ بیش از ۴۰ نویسه. خطا: TradeError با کدِ `bad_number` (۴۰۰).
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, (bool, list, dict, tuple, set)) or (isinstance(value, str) and len(value) > 40):
        raise TradeError(f"«{label}» باید یک عدد باشد.", "bad_number")
    try:
        d = calc.dec(value, None, label)
    except calc.CalcError as exc:
        raise TradeError(str(exc), "bad_number") from None
    except (ValueError, ArithmeticError):  # مثلاً عددِ صحیحِ چندهزاررقمی که به رشته تبدیل نمی‌شود
        raise TradeError(f"«{label}» باید یک عددِ معقول باشد.", "bad_number") from None
    if d < 0:
        raise TradeError(f"«{label}» نمی‌تواند منفی باشد.", "bad_number")
    if d > hi:
        raise TradeError(f"«{label}» بیش‌ازحد بزرگ است (حداکثر {_pow10_text(hi)}).", "bad_number")
    return d.quantize(_TWO, rounding=ROUND_HALF_UP)


def parse_text(value, label: str, limit: int = MAX_TEXT) -> str:
    """متنِ آزادِ اختیاری (یادداشت، علامت‌گذاری): None ⇒ ''؛ عدد ⇒ رشته؛ لیست/دیکشنری ⇒ TradeError؛ به `limit` نویسه بریده می‌شود."""
    if value is None:
        return ""
    if isinstance(value, (list, dict, tuple, set)):
        raise TradeError(f"«{label}» باید متن باشد.", "bad_text")
    return str(value).replace("\x00", "")[:limit].strip()


def parse_other_charges(value) -> list[dict]:
    """فهرستِ «هزینه‌های دیگر» سند را می‌خواند: [{label_en, label_fa, amount}] ⇒ همان فهرست با مبلغِ Decimal و برچسبِ رشته.

    خالی/None ⇒ []؛ رشته‌ای که JSONِ یک فهرست است (فرمِ multipart) هم قبول است. هر چیزِ دیگر (رشتهٔ ساده، عدد، [null]، بیش از ۲۰ ردیف،
    ردیفِ بدونِ مبلغ، مبلغِ نامعتبر) ⇒ TradeError با کدِ `bad_charges` یا `bad_number` (۴۰۰).
    """
    if value is None or value == "" or value == []:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            raise TradeError("«هزینه‌های دیگر» باید فهرستی از شیءها باشد: [{label_en, label_fa, amount}].", "bad_charges") from None
    if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
        raise TradeError("«هزینه‌های دیگر» باید فهرستی از شیءها باشد: [{label_en, label_fa, amount}].", "bad_charges")
    if len(value) > MAX_CHARGES:
        raise TradeError(f"بیش از {fa_num(MAX_CHARGES)} ردیفِ «هزینهٔ دیگر» مجاز نیست.", "bad_charges")
    out = []
    for i, row in enumerate(value, 1):
        amount = parse_money(row.get("amount"), f"مبلغِ هزینهٔ دیگرِ ردیف {fa_num(i)}")
        if amount is None:
            raise TradeError(f"مبلغِ هزینهٔ دیگرِ ردیف {fa_num(i)} لازم است.", "bad_charges")
        out.append({"label_en": parse_text(row.get("label_en"), "عنوانِ انگلیسی", MAX_LABEL), "label_fa": parse_text(row.get("label_fa"), "عنوانِ فارسی", MAX_LABEL),
                    "amount": amount})
    return out


def clean_doc_extras(raw: dict | None) -> dict:
    """ورودیِ اضافهٔ ساختِ سند (`valid_until, freight, insurance, discount, notes, marks, other_charges`) را اعتبارسنجی و پاک می‌کند.

    خروجی: دیکشنریِ تازه که فقط کلیدهای پرشده را دارد: تاریخ ⇒ date، مبلغ‌ها ⇒ Decimal، notes/marks ⇒ str، other_charges ⇒ فهرستِ پاک‌شده.
    هر ورودیِ بد ⇒ TradeError (۴۰۰). چند بار صدا زدنش روی خروجیِ خودش بی‌اثر است (idempotent).
    """
    raw = raw or {}
    out: dict = {}
    vu = parse_date(raw.get("valid_until"), "تاریخِ اعتبار")
    if vu is not None:
        out["valid_until"] = vu
    for key, label in (("freight", "کرایهٔ حمل"), ("insurance", "بیمه"), ("discount", "تخفیف")):
        amount = parse_money(raw.get(key), label)
        if amount is not None and amount != 0:
            out[key] = amount
    for key, label in (("notes", "یادداشت"), ("marks", "علامت‌گذاری")):
        text = parse_text(raw.get(key), label)
        if text:
            out[key] = text
    charges = parse_other_charges(raw.get("other_charges"))
    if charges:
        out["other_charges"] = charges
    return out
