"""نام‌گذاریِ امن برای Blender/FBX/glTF با حفظِ فارسی (پایتونِ خالص؛ مشترکِ blender_ops و آزمون‌ها).

Blender نامِ شیء/Action را تا ۶۳ بایتِ UTF-8 نگه می‌دارد و یونیکد را کامل پشتیبانی می‌کند؛ FBX نویسهٔ «|» را جداکنندهٔ «آرماتور|اکشن»
می‌گیرد. پیش‌تر هر نویسهٔ غیرِ ASCII به «_» بدل می‌شد و «بازبین — سلام و معرفیِ محصول» در فایل «_ _ _ _ _ _» می‌شد.

نمادهای اصلی: blender_name، BLENDER_NAME_BYTES.
"""
from __future__ import annotations

import re

BLENDER_NAME_BYTES = 63


def blender_name(name, fallback: str = "motion", ascii_only: bool = False) -> str:
    """نامِ امن.

    ورودی: name (هر متنی)، fallback (اگر چیزی نماند)، ascii_only (فقط A-Z/0-9/_-. — برای رُبلاکس).
    خروجی: متنِ بی‌نویسهٔ کنترلی و بی‌«|» که در ۶۳ بایتِ UTF-8 جا می‌شود؛ بریدن روی مرزِ نویسه است (حرفِ فارسی نصفه نمی‌شود).
    """
    txt = "".join(ch for ch in str(name or "") if ch.isprintable() and ch != "|").strip()
    if ascii_only:
        txt = re.sub(r"[^A-Za-z0-9_\-\. ]+", "_", txt).strip("_ ")
        if not re.search(r"[A-Za-z0-9]", txt):
            txt = ""
    txt = txt or fallback
    b = txt.encode("utf-8")
    if len(b) > BLENDER_NAME_BYTES:
        txt = b[:BLENDER_NAME_BYTES].decode("utf-8", "ignore").rstrip()
    return txt or fallback
