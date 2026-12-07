# -*- coding: utf-8 -*-
"""«بستهٔ برند» — انتخابِ واقعیت‌های تأییدشده و نمونه‌های آمادهٔ یک فروشگاه با یک «تنظیم»، نه با نامِ فروشگاه (۱۴۰۵/۰۹/۱۶).

قبلاً چند جا در کد «اگر نامِ فروشگاه شامل چغر بود» را می‌پرسید (نمونهٔ آمادهٔ استودیوی طراحی، واقعیت‌های شخصیتِ برند، جمله‌های ماسکوت، صفحهٔ خودِ فروشگاه در
ترندیاب، قاعدهٔ «چغر چغر تر شو» در کپشن). این ماژول آن‌ها را یک‌جا می‌کند: هر فروشگاه یک ستونِ ``Store.brand_pack`` دارد (خالی = بدونِ بسته؛ فقط کارکنان در
ادمین مقدار می‌دهند) و هر بسته یک دفترچهٔ کوچکِ داده است (`PACKS`). کدِ عمومی فقط می‌پرسد «این فروشگاه چه بسته‌ای دارد؟» و از دفترچه می‌خواند؛ نامِ هیچ فروشگاهی
در منطقِ عمومی نیست و افزودنِ برندِ دیگر یعنی یک مدخلِ تازه در `PACKS` + یک مقدار در ادمین.

نمادها: PACKS، pack_key(store)، has_pack(store, key)، pack_info(store)، stores_with_pack(key)، design_sample_info(store)
"""
from __future__ import annotations

#: دفترچهٔ بسته‌ها: کلید ⇒ داده‌های خوانده‌شده توسطِ کدِ عمومی.
#:   title          نامِ نمایشیِ برند در متنِ فارسی؛
#:   niche          حوزهٔ کار (برای انتخابِ بستهٔ اولیهٔ ترندیاب)، خالی = نامشخص؛
#:   slogan         شعارِ تأییدشده؛ slogan_glued = نوشتنِ غلطِ رایجِ آن (چسبیده) که کپشن را هشدار می‌دهد؛
#:   own_instagram  (نامِ کاربری، یادداشت) صفحهٔ خودِ برند برای مقایسه با حوزه، یا None؛
#:   design_sample  توضیحِ دکمهٔ «نمونهٔ آماده» در استودیوی طراحی (قالبِ {name} = نامِ فروشگاه).
PACKS: dict[str, dict] = {
    "chagher": {
        "title": "چغر",
        "niche": "fitness",
        "slogan": "با چغر چغر تر شو",
        "slogan_glued": "چغرتر",
        "own_instagram": ("cheg_her", "صفحهٔ خودِ چغر (نامِ کاربری از لینکِ سایت؛ تأیید نشده)"),
        "design_sample": ("یک کاتالوگ، یک ارائهٔ کوتاه و یک طرحِ صفحهٔ فرود فقط از محصولات و واقعیت‌های ثبت‌شدهٔ {name}؛ "
                          "طرحِ UI به‌صورتِ پیش‌نویس به سایت‌ساز می‌رود (چیزی منتشر نمی‌شود)."),
    },
}


def pack_key(store) -> str:
    """کلیدِ بستهٔ یک فروشگاه؛ فروشگاهِ بی‌بسته، بستهٔ ناشناخته یا ``None`` ⇒ ``""``.
    ورودی: store (شیءِ Store یا هر چیزی با صفتِ brand_pack)؛ خروجی: str.
    """
    key = str(getattr(store, "brand_pack", "") or "").strip().lower()
    return key if key in PACKS else ""


def has_pack(store, key: str) -> bool:
    """آیا این فروشگاه بستهٔ ``key`` دارد؟
    ورودی: store، key؛ خروجی: bool.
    """
    return bool(key) and pack_key(store) == key


def pack_info(store) -> dict:
    """دفترچهٔ بستهٔ این فروشگاه (کپی)؛ بی‌بسته ⇒ ``{}``.
    ورودی: store؛ خروجی: dict.
    """
    key = pack_key(store)
    return {"key": key, **PACKS[key]} if key else {}


def stores_with_pack(key: str):
    """QuerySetِ فروشگاه‌هایی که بستهٔ ``key`` دارند (قدیمی‌ترین اول) — برای کارهایی که فروشگاهِ آن برند را لازم دارند (مثلاً آزمون و پیش‌تنظیم‌ها).
    ورودی: key؛ خروجی: QuerySet[Store].
    """
    from .models import Store

    return Store.objects.filter(brand_pack=key).order_by("pk") if key in PACKS else Store.objects.none()


def design_sample_info(store) -> dict | None:
    """توضیحِ «نمونهٔ آمادهٔ این فروشگاه» برای استودیوی طراحی؛ بی‌بسته ⇒ ``None``.

    خروجی: ``{"pack", "label", "note"}`` — برچسبِ دکمه و متنِ توضیح (نامِ فروشگاه از دیتابیس جایگذاری می‌شود).
    """
    info = pack_info(store)
    if not info or not info.get("design_sample"):
        return None
    name = getattr(store, "name", "") or info["title"]
    return {"pack": info["key"], "label": "نمونهٔ آمادهٔ %s" % name, "note": info["design_sample"].format(name=name)}


__all__ = ["PACKS", "pack_key", "has_pack", "pack_info", "stores_with_pack", "design_sample_info"]
