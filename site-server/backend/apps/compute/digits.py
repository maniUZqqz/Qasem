# -*- coding: utf-8 -*-
"""رقم‌های فارسی در «متنِ دیده‌شده» (۱۴۰۵/۰۹/۱۶): هر عددِ سادهٔ داخلِ جملهٔ فارسی با رقمِ فارسی نوشته شود، ولی کدها دست نخورند.

چرا: متنِ جزئیاتِ پیشرفت و آزمونِ خودکار از چند جا می‌آید (سایت، عاملِ گره، آزمون‌ها) و بعضی با رقمِ لاتین نوشته شده‌اند
(«از 30 ساعت پیش خاموش است»، «(1225 ثانیه)»). به‌جای دست‌زدن به همهٔ منبع‌ها، این‌جا یک‌بار در مرزِ خروجی اصلاح می‌شود.

قاعده: فقط «تکه‌های فنی» که کاملاً عددی‌اند تبدیل می‌شوند (۱۲۵، ۲۷٫۴۷، ۲۳:۰۰، ۰۲:۰۰-۰۷:۰۰، ٪)؛ هر تکه‌ای که حرفِ لاتین، «/»، «:» با حرف،
یا چند نقطه دارد (نسخهٔ v2.39، نشانیِ IP، `qwen3:30b`، `comfy.graph`، مسیرِ فایل) همان‌طور می‌ماند.
"""
from __future__ import annotations

import re

#: یک «تکهٔ فنی»: دنباله‌ای از حرف/رقم و نمادهای رایجِ نشانی، نسخه و کد (فاصله و حروفِ فارسی تکه را می‌شکنند)
_TOKEN = re.compile(r"[A-Za-z0-9_./:\\@#=+%\-]+")
#: تکه‌هایی که کاملاً عددی‌اند: «۱۲۳»، «۲۷٫۴۷»، «۱٬۲۰۰»، «۵۰%»، «۲۳:۰۰»، «۰۲:۰۰-۰۷:۰۰»
_PURE_NUMBER = re.compile(r"\d+(?:[.,]\d+)*%?")
_CLOCK = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?(?:-\d{1,2}:\d{2}(?::\d{2})?)?")

_TO_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def _convert(token: str) -> str:
    """یک تکه را اگر کاملاً عددی یا ساعت است به رقم‌های فارسی برمی‌گرداند؛ وگرنه همان را.

    نقطه/ویرگول/خط‌تیرهٔ آغاز و پایانِ تکه («5.» در پایانِ جمله) کنار گذاشته و بعد از تبدیل برگردانده می‌شود.
    ورودی: token؛ خروجی: str.
    """
    m = re.fullmatch(r"([-+]*)(.*?)([.,:\-/]*)", token, re.S)
    lead, core, tail = m.group(1), m.group(2), m.group(3)
    if _CLOCK.fullmatch(core):
        return lead + core.translate(_TO_FA) + tail
    if _PURE_NUMBER.fullmatch(core):
        dotted = core.count(".")
        if dotted > 1:
            return token                       # شبیهِ نسخه یا IP (۱.۲.۳)؛ دست نمی‌خورد
        out = core.translate(_TO_FA).replace(".", "٫").replace(",", "٬")
        return lead + out + tail
    return token


def prose_digits(text):
    """رقم‌های لاتینِ «عددهای سادهٔ» یک متنِ فارسی را فارسی می‌کند؛ کد، نسخه و نشانی را نگه می‌دارد.

    ورودی: text (هر چیزی؛ فقط str تغییر می‌کند)؛ خروجی: همان نوع.
    مثال: «از 30 ساعت پیش (1225 ثانیه) v2.39 qwen3:30b» ⇒ «از ۳۰ ساعت پیش (۱۲۲۵ ثانیه) v2.39 qwen3:30b».
    """
    if not isinstance(text, str) or not any("0" <= c <= "9" for c in text):
        return text
    return _TOKEN.sub(lambda m: _convert(m.group(0)), text)


#: کلیدهایی که متنِ دیده‌شده‌اند (نه کد/لاگ/خطای خام): فقط مقدارِ این‌ها تبدیل می‌شود
PROSE_KEYS = frozenset({"title", "detail", "text", "phase_text", "note", "how", "reason", "label", "message", "summary"})


def prose_tree(obj):
    """مقدارِ کلیدهای متنیِ (PROSE_KEYS) یک ساختارِ تودرتوی dict/list را با `prose_digits` اصلاح می‌کند (کپیِ تازه برمی‌گرداند).

    ورودی: obj (dict | list | مقدارِ ساده)؛ خروجی: همان ساختار.
    کلیدهایی مثل `error`، `tail`، `output`، `model`، `key`، `kind` دست نمی‌خورند (کد و خروجیِ خام‌اند).
    """
    if isinstance(obj, dict):
        return {k: (prose_digits(v) if k in PROSE_KEYS and isinstance(v, str) else prose_tree(v)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [prose_tree(v) for v in obj]
    return obj


__all__ = ["prose_digits", "prose_tree", "PROSE_KEYS"]
