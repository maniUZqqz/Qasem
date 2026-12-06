"""نامِ نمایشیِ فارسیِ برند — همان نامی که در متنِ فارسی (کپشن، هشتگ، امضا، کاتالوگ، ارائه، پوستر) نوشته می‌شود.

چرا: فروشگاهی مثلِ «ABAone» در سایتش فقط نامِ لاتین دارد، ولی مالک آن را «اباوان» می‌نویسد؛ اگر کپشن‌ها و کاتالوگ‌ها همان «ABAone» را
وسطِ جملهٔ فارسی بیاورند، متن ناهمگون و هشتگ (#ABAone) برای مخاطبِ فارسی‌زبان بی‌اثر است. ``Store.brand_name_fa`` این نام را نگه می‌دارد.

ترتیبِ انتخابِ نام (``display_name``):

1. ``Store.brand_name_fa`` (انتخابِ صریحِ مالک)؛
2. اگر نامِ فروشگاه لاتین است و در ``profile.pronunciations`` املای فارسیِ ساده‌ای برایش ثبت شده (فقط حرفِ فارسی، بدونِ فاصله و اعراب) همان؛
3. خودِ نامِ فروشگاه.

نامِ لاتین (``Store.name``) فقط جایی می‌ماند که نشانِ لاتین درست است (نشانیِ سایت، لوگو، نامِ فنی). این ماژول هیچ‌چیزِ مخصوصِ یک فروشگاه ندارد.
"""
from __future__ import annotations

import re

_LATIN = re.compile(r"[A-Za-z]")
_PERSIAN = re.compile(r"[؀-ۿ]")
#: املای ساده = فقط حرفِ فارسی/نیم‌فاصله؛ «اَبا وان» (اعراب و فاصله، مخصوصِ صدا) نام نمایشی نیست
_SIMPLE_FA = re.compile(r"^[ء-غف-يپچژکگی‌]{2,40}$")


def is_latin_name(name: str) -> bool:
    """True اگر نام حرفِ لاتین دارد و هیچ حرفِ فارسی ندارد (مثلاً «ABAone»).

    ورودی: name؛ خروجی: bool.
    """
    t = str(name or "")
    return bool(_LATIN.search(t)) and not _PERSIAN.search(t)


def fa_from_pronunciations(store) -> str:
    """املای فارسیِ ساده‌ای که در لایهٔ تلفظِ پروفایل برای نامِ فروشگاه ثبت شده؛ نبود یا مشکوک (اعراب/فاصله) ⇒ ''.

    ورودی: store؛ خروجی: str. فقط می‌خواند؛ خطا ⇒ ''.
    """
    try:
        pron = (store.profile.pronunciations or {}) if getattr(store, "profile", None) else {}
    except Exception:  # noqa: BLE001 — فروشگاهِ بی‌پروفایل
        return ""
    name = str(getattr(store, "name", "") or "").strip()
    if not name:
        return ""
    for key, val in pron.items():
        if str(key).strip().lower() == name.lower():
            val = str(val or "").strip()
            return val if _SIMPLE_FA.match(val) else ""
    return ""


def display_name(store) -> str:
    """نامِ فارسیِ برند برای متنِ فارسی: ``brand_name_fa``، وگرنه املای تلفظِ ساده برای نامِ لاتین، وگرنه ``store.name``.

    ورودی: store (یا None)؛ خروجی: str (هرگز None).
    """
    if store is None:
        return ""
    explicit = str(getattr(store, "brand_name_fa", "") or "").strip()
    if explicit:
        return explicit
    name = str(getattr(store, "name", "") or "").strip()
    if is_latin_name(name):
        return fa_from_pronunciations(store) or name
    return name


def hashtag_names(store) -> list[str]:
    """نام‌هایی که هشتگ‌ِ برند از آن‌ها ساخته می‌شود: نامِ فارسیِ نمایشی (اول) و، اگر فرق دارد، نامِ لاتین.

    ورودی: store؛ خروجی: list[str] (بی‌تکرار). هشتگ‌ساز معمولاً فقط اولی را می‌گیرد تا «#ABAone» جای «#اباوان» نیاید.
    """
    out = []
    for n in (display_name(store), str(getattr(store, "name", "") or "").strip()):
        if n and n not in out:
            out.append(n)
    return out
