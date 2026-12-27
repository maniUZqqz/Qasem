"""نشانیِ سایت، شماره و شناسه‌ای که در متنِ تبلیغ نوشته می‌شود فقط می‌تواند مالِ خودِ فروشگاه (یا نوشتهٔ خودِ کاربر) باشد.

چرا (۱۴۰۵/۱۰/۰۷، موشن‌های واقعی): مدل برای چغر «www.chaghar.com» و برای اباوان «www.abaone.ir» نوشت؛ هیچ‌کدام سایتِ آن فروشگاه نیست. مشتری با چنین تبلیغی
به جای دیگری می‌رود، شاید به سایتِ یک رقیب یا یک کلاه‌بردار.

`true_contacts(text, store, known)`: هر نشانی/شماره/ایمیل/شناسهٔ ناآشنا با مالِ خودِ فروشگاه عوض می‌شود؛ اگر فروشگاه آن را ثبت نکرده باشد از متن برداشته می‌شود.
«آشنا» یعنی در `Store.social_links`، `Store.contact` یا در `known` (دادهٔ کالا، ایدهٔ کاربر، خبر) آمده باشد.

استفاده: `apps.motion.ai` (همهٔ متن‌های صحنه)، `services.ai.prompts.captions`، `apps.shoot.plan`. آزمون: `apps.common.tests_contacts`.
"""
from __future__ import annotations

import re

from .fatext import en_digits

_TLD = r"(?:com|net|org|ir|io|shop|store|app|co|me|info|biz|site|online|tv|xyz|link|dev|ai|edu|gov|uk|de|tr|ae)"
SITE = re.compile(r"(?<![\w@.\-])(?:https?://)?((?:[a-z0-9\-]+\.)+" + _TLD + r")\b(?:/[^\s،؛)»]*)?", re.I)
EMAIL = re.compile(r"[\w.+\-]+@(?:[a-z0-9\-]+\.)+[a-z]{2,}", re.I)
PHONE = re.compile(r"(?<![\d۰-۹])(?:(?:[+＋]|00|۰۰)?98|[+＋]?۹۸|[0۰])[\s\-]?[1-9۱-۹](?:[\s\-]?[0-9۰-۹]){8,9}(?![\d۰-۹])")
HANDLE = re.compile(r"(?<![\w.])@([A-Za-z][\w.]{2,29})")
_LEFTOVER = re.compile(r"[\s|،:؛\-–—•]+$|^[\s|،:؛\-–—•]+")


def _host(site: str) -> str:
    """نامِ دامنه بی www و بی مسیر، با حرفِ کوچک."""
    return re.sub(r"^(?:https?://)?(?:www\.)?", "", site.strip().lower()).split("/")[0]


def _digits(phone: str) -> str:
    """ده رقمِ آخرِ شماره؛ «0912…» و «+98912…» یکی است."""
    return re.sub(r"\D", "", en_digits(phone))[-10:]


def own_contacts(store) -> dict:
    """راه‌های تماسِ ثبت‌شدهٔ فروشگاه. خروجی: {hosts, handles, site, phone, phones, email, emails, handle}."""
    links = getattr(store, "social_links", None)
    contact = getattr(store, "contact", None)
    links = links if isinstance(links, dict) else {}
    contact = contact if isinstance(contact, dict) else {}
    values = [str(v) for v in [*links.values(), *contact.values()] if isinstance(v, (str, int))]
    insta = re.sub(r"^.*instagram\.com/|^@|[/?].*$", "", str(links.get("instagram") or "").replace("https://www.instagram.com/", ""))
    return {"values": values, "site": _host(str(links.get("website") or "")), "phone": str(contact.get("phone") or "").strip(),
            "email": str(contact.get("email") or "").strip(), "handle": insta if re.fullmatch(r"[\w.]{3,30}", insta or "") else ""}


def true_contacts(text: str, store, known: str = "") -> str:
    """متن با راه‌های تماسِ درست. ورودی: متن، فروشگاه، دانسته‌ها (دادهٔ کالا + نوشتهٔ کاربر)؛ خروجی: متن (چیزی برای درست‌کردن نبود ⇒ همان)."""
    if not text or store is None or not (SITE.search(text) or PHONE.search(text) or "@" in text):
        return text
    own = own_contacts(store)
    ours = " ".join([*own["values"], known or ""]).lower()
    hosts = {_host(m.group(1)) for m in SITE.finditer(ours)}
    phones = {_digits(m.group(0)) for m in PHONE.finditer(ours)} | ({_digits(own["phone"])} if own["phone"] else set())
    emails = {m.group(0).lower() for m in EMAIL.finditer(ours)}
    handles = {m.group(1).lower() for m in HANDLE.finditer(ours)} | ({own["handle"].lower()} if own["handle"] else set())
    fa = bool(re.search(r"[۰-۹]", text))

    out = EMAIL.sub(lambda m: m.group(0) if m.group(0).lower() in emails else own["email"], text)
    mails = [m.span() for m in EMAIL.finditer(out)]
    out = SITE.sub(lambda m: m.group(0) if _host(m.group(1)) in hosts or any(a <= m.start() < b for a, b in mails) else own["site"], out)
    out = PHONE.sub(lambda m: m.group(0) if _digits(m.group(0)) in phones else
                    (own["phone"].translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if fa else own["phone"]), out)
    out = HANDLE.sub(lambda m: m.group(0) if m.group(1).lower().rstrip(".") in handles else ("@" + own["handle"] if own["handle"] else ""), out)
    if out == text:
        return text
    lines = [_LEFTOVER.sub("", re.sub(r"[ \t]{2,}", " ", re.sub(r"\(\s*\)", "", line))) if line.strip() else line for line in out.split("\n")]
    return "\n".join(lines)
