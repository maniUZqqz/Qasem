"""«آخرین نگاهِ ویراستار به طرحِ موشن»: سه خطای کوچکِ مدل که بیننده فوری می‌بیند، با قاعدهٔ ساده و بی هوش مصنوعی درست می‌شود.

* `inch_decimals`: «۱ ۱/۲ اینچ» در متنِ راست‌به‌چپ وارونه خوانده می‌شود («۱/۲ ۱») ⇐ «۱٫۵ اینچ» (موشنِ ۹۶ اباوان).
* `cta_button`: دکمه باید بگوید چه کنم؛ «با چغر» دکمه نیست (موشنِ ۹۵) ⇐ به عنوان می‌چسبد و دکمه «شروع کنید» یا «تماس بگیرید» می‌شود.
* `news_first`: ویدیوی خبری با خودِ خبر باز می‌شود، نه با «اخبار ورزشی امروز»، و تیتر همان تیترِ منبع است (مدل تیتر را نصفه می‌نوشت).

استفاده: `apps.motion.ai` (`polish` و `script_from_idea`). آزمون: `apps.motion.tests_scene_photo`.
"""
from __future__ import annotations

import re

from services.research import news as real_news

_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_MIXED_INCH = re.compile(r"([\d۰-۹]{1,2})[ \u00a0]+([1۱]\s?/\s?[24۲۴]|[3۳]\s?/\s?[4۴])(?![\d۰-۹/])")
_PART = {"1/2": "5", "1/4": "25", "3/4": "75"}
_INCH = re.compile(r"اینچ|\binch|\bin\b", re.I)
_ACTION = re.compile(r"کن|بگیر|ببین|بخر|بخوان|شو|پیوند|بزن|بفرست|بنویس|بپرس|ثبت|خرید|سفارش|تماس|دریافت|شروع|عضو|دانلود|مشاهده|دیدن|استعلام|پیام|دنبال|مشاور|رزرو|"
                     r"ورود|بیشتر|رایگان|[A-Za-z]{2}|[\d۰-۹]{3}")
_PHONE = re.compile(r"[0۰][\d۰-۹\s\-]{8,}")
_GENERIC_NEWS = re.compile(r"^\s*(تازه‌ترین\s+)?(اخبار|خبر|خبرها|خبرهای|خبرِ)\b")
HEADLINE_WORDS = 15


def inch_decimals(text: str) -> str:
    """کسرِ مخلوطِ اینچ را اعشاری می‌کند. ورودی: متن؛ خروجی: همان متن («۱ ۱/۲ اینچ» ⇒ «۱٫۵ اینچ»). متنی که «اینچ» ندارد دست نمی‌خورد."""
    if not _INCH.search(text):
        return text

    def one(m) -> str:
        part = _PART[re.sub(r"\s", "", m.group(2)).translate(_EN)]
        whole = m.group(1).translate(_EN)
        return f"{whole.translate(_FA)}٫{part.translate(_FA)}" if re.search("[۰-۹]", m.group(0)) or "اینچ" in text else f"{whole}.{part}"
    return _MIXED_INCH.sub(one, text)


def walk(value, fn):
    """یک تابعِ متنی را روی همهٔ رشته‌های یک صحنه اجرا می‌کند (فهرست و دیکشنری تودرتو). خروجی: نسخهٔ تازه."""
    if isinstance(value, str):
        return fn(value)
    if isinstance(value, list):
        return [walk(v, fn) for v in value]
    if isinstance(value, dict):
        return {k: v if k in ("type", "image", "icon", "transition") else walk(v, fn) for k, v in value.items()}
    return value


def cta_button(scene: dict) -> dict:
    """دکمهٔ بی‌فعلِ صحنهٔ دعوت را درست می‌کند. ورودی: صحنه؛ خروجی: صحنه (همان شیء اگر دکمه خوب بود یا دکمه نداشت)."""
    button = str(scene.get("button") or "").strip()
    if scene.get("type") != "cta" or not button or _ACTION.search(button):
        return scene
    title = str(scene.get("title") or "").strip()
    out = {**scene, "button": "تماس بگیرید" if _PHONE.search(str(scene.get("note") or "")) else "شروع کنید"}
    if button.startswith(("با ", "از ", "در ")) and button not in title:
        out["title"] = f"{button} {title}".strip()[:140]
    return out


def _words(text) -> set:
    """واژه‌های معنادارِ متن (سه حرف به بالا) برای سنجیدنِ هم‌پوشانی."""
    return set(re.findall(r"\w{3,}", real_news.plain(str(text))))


def news_first(scenes: list, rows: list) -> list:
    """خبر را اول می‌آورد. ورودی: صحنه‌ها، ردیف‌های خبرِ واقعی که به مدل داده شد؛ خروجی: صحنه‌ها.

    خبری که مدل برداشته از روی واژه‌های مشترک پیدا می‌شود؛ صحنهٔ عنوانِ کلی («اخبار ورزشی امروز») کنار می‌رود و تیترِ منبع جایش می‌نشیند.
    تیترِ خیلی بلند یا خبری که شناخته نشد ⇒ طرح دست نمی‌خورد."""
    heads = [i for i, sc in enumerate(scenes[:3]) if isinstance(sc, dict) and sc.get("type") in ("title", "kinetic_title", "image_hero")]
    if not rows or not heads or heads[0] != 0:
        return scenes
    best, at, score = None, 0, 0.0
    for i in heads:
        said = _words(" ".join(str(scenes[i].get(k) or "") for k in ("title", "text", "caption", "subtitle")))
        for row in rows:
            words = _words(row.get("title"))
            share = len(said & words) / max(1, min(len(words), len(said) or 1))
            if len(said & words) >= 2 and share > score:
                best, at, score = row, i, share
    if best is None or score < 0.5:
        return scenes
    head = real_news.headline(best)
    if not head or len(head.split()) > HEADLINE_WORDS:
        return scenes
    first = scenes[0]
    generic = bool(_GENERIC_NEWS.search(str(first.get("title") or first.get("text") or "")))
    if at != 0 and not generic:
        return scenes
    lead = {"type": "title", "duration": max(4.5, float(first.get("duration") or 0)), "title": head[:140]}
    if first.get("kicker"):
        lead["kicker"] = first["kicker"]
    if at == 0 and first.get("subtitle"):
        lead["subtitle"] = first["subtitle"]
    return [lead, *[sc for i, sc in enumerate(scenes) if i not in (0, at)]]
