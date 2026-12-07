"""جای‌گیرهای «[...]» در پیش‌نویس‌ها: یافتن، پرکردن از واقعیت‌های فروشگاه، و گزارشِ آنچه فقط مالک می‌داند.

قاعدهٔ محصول (۱۲/۰۵): کارِ آماده (READY/DRAFTED) هیچ‌وقت «[...]»ِ پرنشده ندارد. هرجا واقعیتِ فروشگاه (قدم‌های روندِ کار، پرسش‌وپاسخ، اعتراض‌های رایج، نشانیِ سایت،
معرفیِ یک‌جمله‌ای) جوابِ جای‌گیر را دارد همان نوشته می‌شود؛ هرجا فقط خودِ مالک می‌داند («کارِ واقعیِ تیم»، «دلیلِ واقعی») جای‌گیر می‌ماند و کار به
«نیازمندِ شما» می‌رود و تأیید/انتشارش بسته می‌شود تا مالک پرش کند.

این ماژول هیچ‌چیز نمی‌سازد؛ فقط از ``facts.store_facts`` می‌خواند.
"""
from __future__ import annotations

import re

from apps.common.fatext import en_digits

#: «[…]» با دست‌کم یک نویسهٔ غیرِ فاصله؛ «[ ]»ِ یادداشتِ پایانِ پیش‌نویس جای‌گیر نیست
OPEN = re.compile(r"\[(?=[^\[\]\n]*[^\s\[\]])[^\[\]\n]{1,90}\]")
#: جای‌گیرهایی که فقط مالک می‌داند (واقعیتِ تیم، دلیل، پیشنهادِ ویژه، نظرِ مشتری)؛ سایرِ جای‌گیرها از واقعیت‌های فروشگاه پر می‌شوند
OWNER_ONLY = ("کارِ واقعیِ تیم", "دلیلِ واقعی", "پیشنهادِ واقعیِ شما", "متنِ واقعیِ نظر", "نگرانیِ واقعی", "پاسخِ شما", "برای تأییدِ مالک")

_ONE = ("یک جمله دربارهٔ کارتان", "یک جملهٔ معرفی", "یک جمله", "پیامِ کوتاه")


#: «[دکمه: panel.chagher.ir]»، «[لینک: …]»، «[تصویر: …]»: یادداشتِ طراحیِ دارای مقدارِ مشخص است (نوشتهٔ خودِ طراح/کمپین)، نه جای‌گیرِ خالی؛ ۱۲/۰۵: شش استوری/کاروسلِ چغر به‌خاطرِ همین بی‌دلیل «نیازمندِ شما» شده بود
_ANNOTATION = re.compile(r"^\[\s*(?:دکمه|لینک|پیوند|برچسب|استیکر|تصویر|عکس|ویدیو|موسیقی|نشانی|button|link)\s*[:：]\s*\S[^\]]*\]$", re.I)


#: هر «[…]»ِ تک‌خطی (برای یافتنِ یادداشت‌های طراحی)
_ANNOTATION_ANY = re.compile(r"\[[^\[\]\n]{1,90}\]")


def open_slots(text) -> list[str]:
    """جای‌گیرهای پرنشدهٔ متن به ترتیبِ دیده‌شدن و بی‌تکرار (مثلاً ``['[کارِ واقعیِ تیم]']``)؛ یادداشتِ طراحیِ مقداردار («[دکمه: panel.example.ir]») جای‌گیر نیست."""
    seen: dict[str, None] = {}
    for m in OPEN.findall(str(text or "")):
        if not _ANNOTATION.match(m):
            seen[m] = None
    return list(seen)


def has_open(text) -> bool:
    """True اگر متن هنوز جای‌گیرِ پرنشده دارد."""
    return bool(open_slots(text))


def owner_message(slots: list[str]) -> str:
    """جملهٔ فارسی برای مالک: کدام جاها را فقط خودش می‌داند (بدونِ تکرار، حداکثر چهار مورد)."""
    names = [s.strip("[]").strip() for s in slots][:4]
    return "این بخش‌ها را فقط خودتان می‌دانید و باید در متن پر شود: " + "؛ ".join(names) + ". تا آن موقع تأیید و انتشار بسته است."


def _short(text: str, n: int = 150) -> str:
    """جملهٔ اولِ پاسخ برای کپشن و پیش‌نویس؛ **هرگز با «…» بریده نمی‌شود** (۱۲/۰۷: «… می‌آید و با همان وارد…» نیمه‌کاره بود).

    جملهٔ کامل تا ۱٫۵ برابرِ ``n`` می‌ماند؛ بلندتر ⇒ تا آخرین بندِ کاملِ پیش از ``n`` (بعد از «،»، «؛» یا «:») با نقطه؛ بی‌بند ⇒ تا آخرین واژهٔ جاشونده با نقطه.
    ورودی: text، n؛ خروجی: str.
    """
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    first = re.split(r"(?<=[.؟!])\s", t, maxsplit=1)[0]
    if len(first) <= int(n * 1.5):
        return first
    head = first[:n]
    k = max(head.rfind("،"), head.rfind("؛"), head.rfind(":"))
    cut = head[:k] if k >= 30 else head.rsplit(" ", 1)[0]
    return cut.rstrip(" ،؛:-—") + "."


def step_line(s: dict) -> str:
    """«ورود با موبایل — شمارهٔ موبایل را می‌دهید…» از یک قدمِ دانشِ برند."""
    title, text = str(s.get("title") or "").strip(), str(s.get("text") or "").strip()
    return title if not text or text == title else f"{title} — {_short(text, 110)}"


def faq_pick(f: dict, k: int, variant: int = 0) -> list[dict]:
    """k پرسش‌وپاسخِ کوتاه از دانشِ برند؛ هر ``variant`` از جایی دیگر شروع می‌کند تا دو کارِ هم‌زاویه همان پرسش‌ها را تکرار نکنند."""
    faq = [x for x in (f.get("faq") or []) if x.get("q") and x.get("a")]
    if not faq:
        return []
    k = min(k, len(faq))
    start = (variant * k) % len(faq)
    rot = faq[start:] + faq[:start]
    return [{"q": x["q"], "a": _short(x["a"])} for x in rot[:k]]


def fill_known(text: str, f: dict, *, variant: int = 0) -> str:
    """جای‌گیرهای شناخته‌شدهٔ یک پیش‌نویسِ قدیمی را از واقعیت‌های فروشگاه می‌نویسد؛ چیزی که پاسخ ندارد همان‌طور می‌ماند (بی‌اثرِ تکرارپذیر).

    پرشونده‌ها: «قدمِ n: […]» از قدم‌های روند، «پرسش n و پاسخِ کوتاه: […]» از پرسش‌وپاسخ، «[یک جمله دربارهٔ کارتان]» از معرفی، «[نشانیِ سایت…]» از نشانی،
    «قبل/بعد» از مسیرِ قدم‌ها. جای‌گیرهای ``OWNER_ONLY`` دست نمی‌خورند."""
    out = str(text or "")
    # یادداشتِ طراحیِ مقداردار («[دکمه: panel.example.ir]») جای‌گیر نیست؛ ولی کروشه‌اش شبیهِ «جای‌گیرِ پرنشده» دیده می‌شود ⇒ گیومهٔ فارسی
    out = _ANNOTATION_ANY.sub(lambda m: "«" + m.group(0)[1:-1].strip() + "»" if _ANNOTATION.match(m.group(0)) else m.group(0), out)
    steps, faq = f.get("steps") or [], faq_pick(f, 3, variant)
    one, site = str(f.get("one_liner") or f.get("about") or "").strip(), str(f.get("site") or "").strip()

    def step_sub(m):
        """«قدمِ n: [...]» ⇒ قدمِ n از روندِ کار (اگر هست)."""
        i = int(en_digits(m.group(1))) - 1
        return f"{m.group(0).split(':')[0]}: {step_line(steps[i])}" if 0 <= i < len(steps) else m.group(0)

    out = re.sub(r"قدمِ\s*([۰-۹0-9])\s*:\s*\[[^\]\n]*\]", step_sub, out)

    def faq_sub(m):
        """«پرسش n و پاسخِ کوتاه: [...]» ⇒ پرسش و پاسخِ n از دانشِ برند."""
        i = int(en_digits(m.group(1))) - 1
        return f"پرسش {m.group(1)}: {faq[i]['q']} — پاسخ: {faq[i]['a']}" if 0 <= i < len(faq) else m.group(0)

    out = re.sub(r"پرسش\s*([۰-۹0-9])\s*و\s*پاسخِ\s*کوتاه\s*:\s*\[[^\]\n]*\]", faq_sub, out)
    if len(steps) >= 2:
        flow = " ← ".join(str(s.get("title") or "") for s in steps[:3] if s.get("title"))
        out = re.sub(r"قبل:\s*\[[^\]\n]*\]\s*\n?\s*بعد:[^\n]*", f"مسیرِ ساده‌شده: {flow}", out)
    if one:
        for label in _ONE:
            out = out.replace(f"[{label}]", one)
    if site:
        out = out.replace("[نشانیِ سایت یا اپِ شما]", site)
    return out


def status_after(item_meta: dict, draft: str) -> dict:
    """meta تازهٔ کار بر پایهٔ جای‌گیرهای باقی‌مانده: با جای‌گیر ⇒ ``needs_you`` و ``open_slots``؛ بی‌جای‌گیر ⇒ هر دو برداشته می‌شود
    (فقط اگر ``needs_you`` را همین ماژول گذاشته بود، نه جای دیگر)."""
    meta = dict(item_meta or {})
    slots = open_slots(draft)
    if slots:
        meta["open_slots"] = slots
        if not meta.get("needs_you") or meta.get("needs_you_by") == "slots":
            meta["needs_you"] = owner_message(slots)
            meta["needs_you_by"] = "slots"
    else:
        if meta.get("needs_you_by") == "slots":
            meta.pop("needs_you", None)
            meta.pop("needs_you_by", None)
        meta.pop("open_slots", None)
    return meta
