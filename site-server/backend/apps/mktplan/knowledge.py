"""خواندنِ «دانشِ برند» (``StoreProfile.business_rules``) به‌صورتِ ساختاریافته: پرسش‌وپاسخ، قدم‌های روندِ کار، اعتراض‌های رایج.

چرا: پیش‌نویس‌های برنامهٔ بازاریابی تا امروز به‌جای پاسخِ پرسش‌های پرتکرار و قدم‌های واقعیِ روندِ کار، جای‌گیرِ «[از قوانینِ فروشگاه]» و «[نخستین قدمِ مشتری]»
می‌گذاشتند، در حالی که همان‌ها در ``business_rules`` نوشته شده بود. این ماژول فقط می‌خواند و هیچ‌چیز نمی‌سازد؛ هرچه نبود لیستِ خالی برمی‌گرداند
تا جای‌گیرِ «فقط مالک می‌داند» بماند (و کار ⇐ «نیازمندِ شما» شود).

دو قالبِ پرسش‌وپاسخ پشتیبانی می‌شود (هر دو را «ورودِ سبک از سایت» و راهنمای برندِ دستی می‌سازند)::

    پرسش: چه کسی می‌تواند همکار شود؟            - چغر چیست؟ ⇐ دستیارِ هوش مصنوعیِ مربی‌ها…
    پاسخ: هر فروشگاهی که …

بخش‌ها از روی عنوانِ شماره‌دار («۴) پرسش‌های پرتکرار»، «۴) روندِ سفارش»، «۵) اعتراض‌های رایج») شناخته می‌شوند. پاسخی که «دستورِ داخلی» است
(«قول نده»، «تضمین نکن»)، جای‌گیرِ تأییدِ مالک دارد یا «نامعلوم» است به متنِ مشتری نمی‌رسد.
"""
from __future__ import annotations

import re
from typing import Any

from apps.common.fatext import en_digits

#: عنوانِ بخش در ستونِ اول: «۴) روندِ سفارش (…)»، «۴ب) صفحه‌ها» (قدم‌ها با «۱.» می‌آیند، نه «۱)»، و تو‌رفته‌اند)
_NUM_HEAD = re.compile(r"^[۰-۹0-9]+\s*[آ-یب]?\s*\)\s*(?P<t>.+?)\s*$")
_STEP = re.compile(r"^\s*[-•]?\s*(?P<n>[۰-۹0-9]+)\s*[.)]\s*(?P<t>.+?)\s*$")
_Q = re.compile(r"^\s*[-•]?\s*پرسش\s*[:：]\s*(?P<t>.+?)\s*$")
_A = re.compile(r"^\s*[-•]?\s*پاسخ\s*[:：]\s*(?P<t>.+?)\s*$")
_ARROW = re.compile(r"^\s*[-•]?\s*(?P<q>.+?)\s*(?:⇐|⇒|<-|->)\s*(?P<a>.+?)\s*$")
#: دستورِ داخلی برای نویسنده/ایجنت (به مشتری نمی‌رسد)
_NOT_LETTER = "(?<![\u0621-\u064A\u067E\u0686\u0698\u06A9\u06AF\u06CC\u200c])"           # «تولیدکننده.» دستورِ «نده» نیست؛ «قول نده» هست
_INTERNAL = re.compile(_NOT_LETTER + r"(?:نده|نکن|نگو|نزن|ننویس|نیاید|نیاور)(?:[\s.)؛،:]|$)|^\s*[(«]?(?:هرگز|فقط اگر)")
_PAREN_TAIL = re.compile(r"\s*\((?=[^)]*(?:نکن|نده|نگو|نزن|قیاس|تضمین))[^)]*\)\s*\.?$")
_SLOTY = re.compile(r"\[[^\]\n]*\]|نامعلوم|تأییدِ?\s*مالک")


def _section_kind(title: str) -> str:
    """نوعِ بخش از روی عنوانش: faq | objections | steps | ''."""
    t = title or ""
    if "پرسش" in t:
        return "faq"
    if "اعتراض" in t or "نگرانی" in t:
        return "objections"
    if "قدم" in t or "روندِ" in t or "روند " in t or "مراحل" in t or "مرحله" in t:
        return "steps"
    return ""


def _sections(text: str) -> list[tuple[str, list[str]]]:
    """متن را به بخش‌های (عنوان، خط‌ها) می‌شکند؛ عنوان = خطِ ستونِ اول که با «شماره)» شروع می‌شود."""
    out: list[tuple[str, list[str]]] = []
    cur: tuple[str, list[str]] | None = None
    for raw in str(text or "").splitlines():
        m = _NUM_HEAD.match(raw)
        if m:
            cur = (m.group("t"), [])
            out.append(cur)
        elif cur is not None:
            cur[1].append(raw)
    return out


def _clean(text: str, limit: int = 220) -> str:
    """فاصله‌ها یکدست؛ توضیحِ پرانتزیِ دستوری از ته می‌افتد؛ حداکثر ``limit`` نویسه در مرزِ جمله/واژه."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    t = _PAREN_TAIL.sub("", t).strip()
    if t.count("«") != t.count("»"):                           # گیومهٔ نیمه‌کاره (بریده‌شده) نمی‌ماند
        t = t.replace("«", "").replace("»", "")
    if len(t) <= limit:
        return t
    cut = t[:limit]
    stop = max(cut.rfind(". "), cut.rfind("؛ "), cut.rfind("؟ "))
    if stop > limit * 0.5:
        return cut[:stop + 1].strip()
    return cut.rsplit(" ", 1)[0].rstrip(" ،؛:") + "…"


def _usable(answer: str) -> bool:
    """پاسخ برای مشتری قابلِ‌گفتن است: دستورِ داخلی، جای‌گیر یا «نامعلوم» ندارد."""
    a = str(answer or "")
    return bool(a.strip()) and not _SLOTY.search(a) and not _INTERNAL.search(_PAREN_TAIL.sub("", a))


def parse(text: str) -> dict[str, list[dict[str, Any]]]:
    """⇒ {"faq": [{q, a}], "steps": [{n, title, text}], "objections": [{q, a}]} از متنِ دانشِ برند (نبود ⇒ لیست‌های خالی).

    پاسخ‌ها کوتاه شده‌اند (≤۲۲۰ نویسه). بندهایی که به مشتری نمی‌رسند (دستورِ داخلی، جای‌گیر، «نامعلوم») کنار گذاشته می‌شوند.
    """
    res: dict[str, list[dict[str, Any]]] = {"faq": [], "steps": [], "objections": []}
    for title, lines in _sections(text):
        kind = _section_kind(title)
        if kind == "steps":
            for raw in lines:
                m = _STEP.match(raw)
                if not m:
                    continue
                body = m.group("t")
                parts = re.split(r"\s*[:：]\s*", body, maxsplit=1)
                head, rest = parts[0].strip(" ."), (parts[1].strip() if len(parts) > 1 else "")
                title = re.split(r"\s*[(—–]", head, maxsplit=1)[0].strip(" .")
                tail = re.sub(r"\s*\)\s*", " ", head[len(title):]).replace("(", " ").strip(" ()—–«».")
                text = _clean(rest or re.sub(r"\s*[—–]\s*", " — ", tail), 160)
                res["steps"].append({"n": int(en_digits(m.group("n")) or 0), "title": title[:60] or head[:60], "text": text})
        elif kind in ("faq", "objections"):
            pending_q = ""
            for raw in lines:
                mq, ma, mar = _Q.match(raw), _A.match(raw), _ARROW.match(raw)
                if mq:
                    pending_q = mq.group("t")
                elif ma and pending_q:
                    if _usable(ma.group("t")):
                        res[kind].append({"q": _clean(pending_q, 140).strip("«»\" "), "a": _clean(ma.group("t"))})
                    pending_q = ""
                elif mar:
                    q, a = mar.group("q"), mar.group("a")
                    if _usable(a):
                        res[kind].append({"q": _clean(q, 140).strip("«»\" "), "a": _clean(a)})
    return res


def facts_from_store(store) -> dict[str, list[dict[str, Any]]]:
    """دانشِ ساختاریافتهٔ فروشگاه (``parse`` روی ``profile.business_rules``)؛ فروشگاهِ بی‌پروفایل یا بی‌متن ⇒ لیست‌های خالی."""
    try:
        text = store.profile.business_rules or ""
    except Exception:  # noqa: BLE001 — فروشگاهِ بی‌پروفایل
        text = ""
    return parse(text)


#: خطِ «- عنوان: توضیح» در دانشِ برند (ویژگیِ کار)؛ خطِ نشانی و قیمت ویژگی نیست
_POINT = re.compile(r"^\s*[-•*]\s*([^:：\n]{3,48})[:：]\s*(\S.{8,})$")
_NOT_POINT = ("نشانی", "آدرس", "تلفن", "قیمت", "هزینه", "بستهٔ", "شعار", "تیتر", "لینک")


def points_from_store(store, limit: int = 6) -> list[dict[str, str]]:
    """ویژگی‌های کارِ فروشگاه از خط‌های «- عنوان: توضیح»ِ دانشِ برند ⇒ ``[{"title", "text"}]`` (بی‌تکرار، حداکثر ``limit``).

    فقط نوشتهٔ خودِ فروشگاه برمی‌گردد و چیزی ساخته نمی‌شود؛ خط‌های نشانی و قیمت کنار می‌روند (آن‌ها ویژگی نیستند). فروشگاهِ بی‌پروفایل ⇒ []."""
    try:
        text = store.profile.business_rules or ""
    except Exception:  # noqa: BLE001 — فروشگاهِ بی‌پروفایل
        return []
    out, seen = [], set()
    for line in text.splitlines():
        m = _POINT.match(line)
        if not m:
            continue
        title, body = m.group(1).strip(" «»"), m.group(2).strip()
        if title in seen or any(w in title for w in _NOT_POINT) or re.search(r"https?://|instagram\.com", body):
            continue
        seen.add(title)
        out.append({"title": title, "text": re.split(r"(?<=[.؛!؟])\s", body, maxsplit=1)[0].rstrip("؛").strip()})
        if len(out) >= limit:
            break
    return out
