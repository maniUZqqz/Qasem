"""پیش‌نویسِ متنی بدونِ هوش مصنوعی — فقط از واقعیت‌های فروشگاه (``facts.store_facts``) و قالب‌های بی‌ادعا.

هرجا چیزی را فقط خودِ مالک می‌داند (قیمت، پیشنهادِ ویژه، نظرِ مشتری، کارِ واقعیِ تیم) جای‌گیرِ «[…]» می‌ماند و کار «نیازمندِ شما» می‌شود؛ هیچ عدد، درصد،
قیمت یا نظری ساخته نمی‌شود. هرجا واقعیتِ فروشگاه جواب را دارد (قدم‌های روندِ کار، پرسش‌وپاسخ، اعتراض‌های رایج، تلفن/واتساپ، نشانیِ سایت) همان نوشته می‌شود،
نه جای‌گیر (``slots``). هر قالبِ محتوا (پست، کاروسل، استوری، ریلز) ساختارِ خودش را دارد؛ نامِ فارسیِ برند (``f["brand"]``) در متن و هشتگ می‌آید نه نامِ لاتین.
این متن‌ها «نقطهٔ شروعِ قابلِ تأیید»اند؛ وقتی هوش مصنوعی در دسترس باشد ``ai.polish`` همان‌ها را با لحنِ برند بازنویسی می‌کند (و اگر نبود، همین‌ها می‌مانند).
"""
from __future__ import annotations

import re
from typing import Any

from apps.common.fatext import fa_text_digits, half_spaces
from apps.ideabank import guard

from . import slots as slots_mod

#: جملهٔ پایانیِ پیامک؛ کوتاه، چون هر ۶۷ نویسه یک صفحهٔ پولی است
OPT_OUT = "لغوِ پیام‌ها: «لغو» را بفرستید."
SLOT = "[پیشنهادِ واقعیِ شما]"
NOTE_SLOTS = "فقط پیش‌نویس است؛ چیزی خودکار منتشر نمی‌شود. هرچه در [ ] آمده را خودتان پر کنید."
NOTE_PLAIN = "فقط پیش‌نویس است؛ چیزی خودکار منتشر نمی‌شود."
#: (۱۲/۱۳) فاصلهٔ چرخشِ «variant» بینِ دو دورِ برنامه: دورِ تازه پرسش‌وپاسخ، اعتراض و خطِ محصولِ دیگری برمی‌دارد (``producers.cycle_variant``)
CYCLE_SHIFT = 2


def _cycle(f) -> int:
    """شمارهٔ دورِ برنامه که در واقعیت‌ها گذاشته شده (``f["cycle"]``؛ ``producers.Ctx``)؛ نبود ⇒ ۱. ورودی: f؛ خروجی: int."""
    try:
        return max(1, int((f or {}).get("cycle") or 1))
    except (TypeError, ValueError):
        return 1


def _alt(options: list[str], f, **kw) -> str:
    """گزینهٔ دورِ فعلی از فهرستِ جایگزین‌ها (دورِ ۲ ⇒ اولی، دورِ ۳ ⇒ دومی، …) با پرکردنِ {n}/{p}/… از ``kw``؛ دورِ ۱ یا فهرستِ تهی ⇒ ''.
    ورودی: options، f، kw؛ خروجی: str."""
    c = _cycle(f)
    if c < 2 or not options:
        return ""
    return options[(c - 2) % len(options)].format(**kw)


_NORM_LINK = re.compile(r"^لینکِ ردیابی‌شده:.*$", re.M)
_NORM_URL = re.compile(r"https?://\S+|(?:www\.)?[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:ir|net|com|org|me|io|app)\S*", re.I)
_NORM_DIGITS = re.compile("[0-9\u06f0-\u06f9\u0660-\u0669]+")


def norm_text(text) -> str:
    """متنِ عادی‌شده برای «آیا این همان متنِ دورِ قبل است؟»: بی‌خطِ لینکِ ردیابی، بی‌نشانیِ اینترنتی، بی‌رقم (لاتین/فارسی) و فاصلهٔ یکدست.
    همان معیارِ بازبینِ مستقل (۱۲/۱۳: «پس از حذفِ لینک و رقم یکی است»). ورودی: text؛ خروجی: str (تهی برای متنِ تهی)."""
    t = _NORM_LINK.sub(" ", str(text or ""))
    t = _NORM_URL.sub(" ", t)
    t = _NORM_DIGITS.sub("", t)
    return re.sub(r"\s+", " ", t).strip()


def _name(f) -> str:
    """نامِ برند برای متنِ فارسی (نامِ فارسیِ برند، وگرنه نامِ فروشگاه)؛ خالی ⇒ «فروشگاه ما».

    ورودی: f؛ خروجی: str.
    """
    return f.get("brand") or f.get("name") or "فروشگاه ما"


def _one_liner(f) -> str:
    """توضیحِ یک‌خطیِ فروشگاه (از one_liner یا about…).

    ورودی: f؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: bio_versions, _pillar_lines, caption_block, _spoken_beats…؛ فایل‌های
    دیگر: mktplan/producers.py.
    """
    return (f.get("one_liner") or f.get("about") or f.get("summary") or f.get("business") or "").strip()


def _clip(text: str, n: int) -> str:
    """تا n نویسه، در مرزِ واژه؛ اگر بریده شد «…» می‌گذارد."""
    text = " ".join(str(text or "").split())
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0].rstrip(" ،؛:")
    return cut + "…"


_QA_SPLIT = re.compile(r"\s*—\s*پاسخ\s*:\s*")


def _story_beat(text: str, n: int = 110) -> str:
    """یک بندِ استوری (کوتاه، **بی‌«…»**): جملهٔ کامل یا «پرسش — پاسخِ کوتاه» که در ``n`` نویسه جا شود؛ وگرنه فقط پرسش (پاسخ در کپشن می‌آید).

    چرا (۱۲/۰۷): ``_clip`` پاسخ را وسطِ جمله می‌برید («… یک کدِ پیامکی می‌آید و…»). «پرسش؟ پاسخ …» (بی‌خط‌تیرهٔ «— پاسخ:») هم پرسش را با بندِ کاملِ
    پاسخش می‌آورد، نه پرسشِ تنها («چغر چیست؟» بی‌جواب فریمِ خالی بود). ورودی: text (بی‌برچسبِ «فریم n:»)، n؛ خروجی: str."""
    t = " ".join(str(text or "").split())
    if len(t) <= n:
        return t
    qa = _QA_SPLIT.search(t)
    if qa:
        q, a = t[:qa.start()], t[qa.end():]
        first = re.split(r"(?<=[.؟!])\s", a.strip(), maxsplit=1)[0]
        cand = f"{q} — پاسخ: {first}"
        return cand if len(cand) <= n + 20 and first else q.strip()
    parts = re.split(r"(?<=[.؟!])\s", t, maxsplit=1)
    first = parts[0]
    if first.endswith(("؟", "?")) and len(parts) > 1 and parts[1].strip():
        # «چغر چیست؟ چغر دستیار …»: پرسش بی‌پاسخ در استوری فریمِ خالی است (۱۲/۰۷)؛ پاسخ تا بندِ کامل کنارش می‌آید و اگر جا نشد فقط پرسش
        cand = f"{first} {slots_mod._short(parts[1], max(40, n - len(first)))}"
        return cand if len(cand) <= n + 40 else first
    if len(first) <= n + 20:
        return first
    head = t[:n]
    k = max(head.rfind("،"), head.rfind("؛"), head.rfind(":"))
    return (head[:k] if k >= 25 else head.rsplit(" ", 1)[0]).rstrip(" ،؛:-—") + "."


def _subject_row(f, pillar: str = "", variant: int = 0) -> dict | None:
    """موضوعِ محصولیِ این زاویه وقتی فروشگاه چند خطِ محصول دارد (``facts.subjects``): هر زاویه (و هر ``variant`` از همان زاویه) روی یک خط می‌چرخد.

    ورودی: f، pillar (کلیدِ زاویه)، variant؛ خروجی: {name, stats, sample, notes, variants} یا None (فروشگاهِ کم‌خط یا زاویهٔ ناشناخته ⇒ رفتارِ پیشین)."""
    subs = f.get("subjects") or []
    if len(subs) >= 3 and pillar in _PILLAR_ORDER:
        return subs[(_PILLAR_ORDER.index(pillar) + variant) % len(subs)]
    return None


def _size_concern(f: dict, pillar: str, variant: int = 0) -> dict | None:
    """موضوعِ این زاویه اگر خطش جدولِ سایز/کدِ واقعی دارد (``variants`` > ۰)؛ آن‌گاه «سایز و کدِ درست؟» نگرانیِ رایجِ قابلِ‌گفتن است، با پاسخِ واقعی."""
    row = _subject_row(f, pillar, variant)
    return row if row and int(row.get("variants") or 0) > 0 else None


def _product(f, pillar: str = "", variant: int = 0) -> str:
    """نامِ موضوعِ محصولیِ پیش‌نویس؛ خالی ⇒ «محصولِ ما».

    ورودی: f، pillar (اختیاری)، variant؛ خروجی: str. فروشگاهِ چندخطی (``facts.subjects``): با ``pillar`` نامِ خطِ همان زاویه (آبپاش، شیرآلات، …؛ نه همیشه یک محصول)،
    بدونِ ``pillar`` دو خطِ اول («آبپاش، شیرآلات»). فروشگاهِ تک‌خطی: محصولِ شاخص مثلِ پیش.
    """
    row = _subject_row(f, pillar, variant)
    if row:
        return row["name"]
    subs = f.get("subjects") or []
    if len(subs) >= 3 and not pillar:
        return "، ".join(x["name"] for x in subs[:2])
    return f["flagship"] or "محصولِ ما"


def _site(f) -> str:
    """نشانیِ سایتِ فروشگاه؛ خالی ⇒ جای‌نگهدارِ «[نشانیِ سایت یا اپِ شما]».

    ورودی: f؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: highlights, profile_draft, _pillar_lines, email_draft؛ فایل‌های
    دیگر: mktplan/producers.py.
    """
    return f["site"] or "[نشانیِ سایت یا اپِ شما]"


def site_host(f) -> str:
    """نشانیِ سایت بی‌«https://» و بی‌اسلشِ آخر (مثلاً «abaone.net»)؛ بدونِ سایت ⇒ ''."""
    return re.sub(r"^https?://", "", str(f.get("site") or ""), flags=re.I).strip("/")


def contact_line(f: dict, label: str = "استعلام و سفارش") -> str:
    """«استعلام و سفارش: واتساپ و تلفن 09199122517 — abaone.net» با رقمِ لاتینِ شمارهٔ قابلِ‌لمس؛ بدونِ تلفن/سایت ⇒ ''.

    تلفن و واتساپ از پروفایلِ فروشگاه می‌آیند (``Store.contact`` و پیوندِ واتساپ)؛ چیزی ساخته نمی‌شود."""
    phone, wa, host = str(f.get("phone") or ""), str(f.get("whatsapp") or ""), site_host(f)
    bits = []
    if phone:
        bits.append(("واتساپ و تلفن " if wa else "تلفن ") + phone)
    elif wa:
        bits.append("واتساپ " + wa.replace("https://", ""))
    if host:
        bits.append(host)
    return f"{label}: " + " — ".join(bits) if bits else ""


def inquiry_how(f: dict) -> str:
    """«قیمت و موجودی: استعلام از راهِ …» — می‌گوید استعلام چطور انجام می‌شود (تلفن/واتساپ/سایت)، نه فقط «از طریقِ استعلام»."""
    phone, host = str(f.get("phone") or ""), site_host(f)
    if phone:
        return f"قیمت و موجودی: با استعلام — واتساپ یا تلفن {phone}" + (f" یا دکمهٔ «استعلامِ قیمت» در {host}" if host else "")
    if host:
        return f"قیمت و موجودی: با دکمهٔ «استعلامِ قیمت» در {host}"
    return "قیمت و موجودی: با استعلام"


def cta_verb(f: dict, pillar: str = "") -> str:
    """فعلِ فراخوان بر پایهٔ نوعِ کسب‌وکار: فروشگاهِ «استعلامی» (قیمتِ منتشرنشده) ⇒ «استعلام و سفارش»؛ فروشگاهی که ثبت‌نام دارد ⇒ «ثبت‌نام و شروع»؛ وگرنه «شروع و سفارش»."""
    if f.get("inquiry"):
        return "برای شروع و استعلام" if pillar in ("intro", "offer", "how") else "برای استعلام و سفارش"
    if any("ثبت" in str(s.get("title")) for s in f.get("steps") or []) or any("ثبت" in x.get("q", "") + x.get("a", "") for x in f.get("faq") or []):
        return "برای ثبت‌نام و شروع"
    return "برای شروع و سفارش"


def cta_line(f: dict, pillar: str = "") -> str:
    """فراخوانِ واقعی (فعل + راهِ تماس) به‌جای شعار: «برای استعلام و سفارش: …»؛ بدونِ راهِ تماس ⇒ شعار/عبارتِ ثبت‌شدهٔ برند."""
    line = contact_line(f, cta_verb(f, pillar))
    return line or (f.get("cta") or "همین حالا شروع کنید")


def _host_or_slot(f: dict) -> str:
    """نشانیِ سایت بی‌«https://» برای متنِ کپشن؛ بدونِ سایت ⇒ جای‌گیرِ مالک."""
    return site_host(f) or "[نشانیِ سایت یا اپِ شما]"


def who_line(f: dict) -> str:
    """پاسخِ کاملِ «برای چه کسی؟» از مخاطبِ ثبت‌شدهٔ فروشگاه (نه فقط برچسبِ کوتاهِ «کشاورزان»؛ ۱۲/۱۳: کاروسلِ ۷۹ با یک واژه جواب می‌داد).

    ورودی: f؛ خروجی: str. بندِ اولِ ``audience`` (تا «؛»)؛ بخشِ «فروشنده/همکار/نمایندگی» (مخاطبِ دیگر) کنار می‌رود تا مخاطب قاطی نشود؛ کوتاه‌تر از برچسب
    یا تهی ⇒ ``audience_short``. چیزی ساخته نمی‌شود."""
    short = str(f.get("audience_short") or "").strip()
    aud = re.sub(r"\s+", " ", str(f.get("audience") or "")).strip()
    if not aud:
        return short
    first = re.split(r"[؛;]", aud)[0].strip()
    m = _PARTNER.search(first)
    if m:
        cut = first[:m.start()]
        k = cut.rfind(" و ")
        first = (cut[:k] if k > 0 else cut).strip(" ،,")
    first = slots_mod._short(first.rstrip("."), 130).rstrip(".")
    return first if len(first) >= len(short) else short


# ----------------------------------------------------------------- پروفایل

def bio_versions(f: dict) -> list[dict]:
    """سه نسخهٔ بایو (زیرِ سقفِ ۱۵۰ نویسه) را از واقعیت‌های فروشگاه می‌سازد.

    ورودی: f؛ خروجی: list[dict].
    فراخوانی می‌کند: _name, _one_liner.
    فراخوانی‌شده از: همین فایل: profile_draft.
    """
    name, one, aud, cta = _name(f), _one_liner(f), f["audience_short"], f["cta"]
    first = re.split(r"[.؛:]", one)[0].strip() if one else ""
    cands = [
        ("معرفی", f"{name}\n{first or f['business'] or 'نام و حوزهٔ کارتان را بنویسید'}\n{cta} 👇"),
        ("برای مخاطب", f"برای {aud}\n{first or name}\nلینکِ شروع 👇"),
        ("شعار", f"{f['tagline'] or name}\n{f['business'] or first or ''}\nشروع از لینکِ زیر 👇".replace("\n\n", "\n")),
    ]
    out = []
    for label, text in cands:
        text = text.strip()[:150].rstrip()
        out.append({"label": label, "text": text, "chars": len(text)})
    return out


def highlights(f: dict) -> list[dict]:
    """عنوان‌های هایلایت‌های پروفایل را برای محصولِ شاخص می‌سازد (پرسش‌ها از پرسش‌وپاسخِ همان فروشگاه).

    ورودی: f؛ خروجی: list[dict].
    فراخوانی می‌کند: _product, _name, _site.
    فراخوانی‌شده از: همین فایل: profile_draft.
    """
    p = _product(f)
    steps = f.get("steps") or []
    how = (f"مسیرِ سفارش قدم‌به‌قدم: " + " ← ".join(str(s.get("title")) for s in steps[:4] if s.get("title"))) if len(steps) >= 2 else f"مسیرِ استفاده از {p} قدم‌به‌قدم."
    faq = [x["q"] for x in (f.get("faq") or [])[:3]]
    return [
        {"name": "معرفی", "what": f"چند اسلاید: {_name(f)} چیست و برای چه کسی است."},
        {"name": "چطور کار می‌کند", "what": how},
        {"name": "پرسش‌ها", "what": ("پاسخ‌های کوتاه به پرسش‌های پرتکرار: " + "؛ ".join(faq)) if faq else "پاسخ‌های کوتاه به پرسش‌های پرتکرار (از قوانینِ فروشگاه)."},
        {"name": "پشتِ صحنه", "what": "کارِ روزمرهٔ تیم؛ بدونِ ادعا."},
        {"name": "شروع کنید", "what": f"لینکِ شروع و راهِ تماس: {_site(f)}"},
    ]


def profile_draft(f: dict) -> str:
    """متنِ کاملِ پیش‌نویسِ پروفایل (بایو، هایلایت‌ها…) را می‌سازد.

    ورودی: f؛ خروجی: str.
    فراخوانی می‌کند: bio_versions, highlights, _site.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/producers.py.
    """
    lines = ["بایو (سقفِ ۱۵۰ نویسه؛ هر سه نسخه زیرِ سقف است):", ""]
    for v in bio_versions(f):
        lines += [f"نسخهٔ «{v['label']}» ({v['chars']} نویسه):", v["text"], ""]
    lines.append("هایلایت‌های پیشنهادی:")
    for i, h in enumerate(highlights(f), 1):
        lines.append(f"  {i}) {h['name']} — {h['what']}")
    lines += ["", f"پستِ سنجاق‌شده: یک پستِ «معرفی» + یک پستِ «چطور کار می‌کند» + یک پستِ «شروع کنید» ({_site(f)})",
              NOTE_PLAIN]
    return fa_text_digits("\n".join(lines))


def profile_review_draft(f: dict, still_open: list[str] | None = None) -> str:
    """فهرستِ «بازبینیِ پروفایل» برای دورِ دوم به بعد: پروفایل در دورِ قبل راه‌اندازی شده، پس این دور فقط هم‌خوانیِ آن با پست‌های تازه سنجیده می‌شود.

    ورودی: f، still_open (عنوانِ کارهای راه‌اندازیِ دورِ قبل که هنوز باز است؛ فقط نام برده می‌شود، به این کار وصل نیست). خروجی: str.
    چیزی نمی‌سازد که قبلاً ساخته شده باشد؛ بایو و هایلایتِ تازه نمی‌نویسد. فراخوانی‌شده از: mktplan/producers.py (_profile_review)."""
    lines = ["بازبینیِ پروفایل (۵ دقیقه) پیش از پستِ این دور:", "",
             f"  ۱) بایو هنوز همان چیزی را می‌گوید که {_name(f)} امروز انجام می‌دهد؟ (نام، حوزه، شعار، لینک)",
             "  ۲) لینکِ بایو کار می‌کند و به همان صفحه‌ای می‌رود که پست‌های این دور صدا می‌زنند؟",
             "  ۳) پستِ سنجاق‌شده و هایلایت‌ها با پیشنهادِ این دو هفته جور است؟ اگر نه، فقط همان یکی را عوض کنید.",
             "  ۴) راهِ تماس (تلفن/واتساپ/پیام) درست و روشن است؟"]
    if still_open:
        lines += ["", "کارهای راه‌اندازیِ دورِ قبل که هنوز باز است (در تابلوی کارها، زیرِ همان دور؛ اینجا دوباره ساخته نشد):"]
        lines += [f"  • {t}" for t in still_open[:8]]
    lines += ["", NOTE_PLAIN]
    return fa_text_digits("\n".join(lines))


# ----------------------------------------------------------------- محتوا (پست / کاروسل / استوری / ریلز)

def partner_steps(f: dict) -> bool:
    """آیا قدم‌های ثبت‌شدهٔ فروشگاه مسیرِ «همکاری/نمایندگی» است (نه مسیرِ مشتریِ نهایی)؟ ورودی: f؛ خروجی: bool."""
    return any(_PARTNER.search(f"{s.get('title')} {s.get('text')}") for s in f.get("steps") or [])


def _how_lines(f: dict, p: str, variant: int, alt: str) -> tuple[str, list[str]] | None:
    """قلاب و قدم‌های «چطور کار می‌کند» برای فروشگاهی که قدم‌های ثبت‌شده‌اش مالِ همکار است؛ وگرنه None.

    پستِ اباوان (۱۴۰۵/۱۰/۰۶) می‌پرسید «با شیرآلات از کجا شروع کنم؟» و جواب می‌داد «نامِ فروشگاه و شهر را در فرمِ همکاری بنویسید»: پرسشِ کشاورز، جوابِ
    فروشنده. یکی در میان: کارِ اول مسیرِ خریدِ مشتری از کاتالوگِ استعلامی، کارِ بعد مسیرِ همکار با قلابِ خودش. چیزی ساخته نمی‌شود."""
    if not partner_steps(f):
        return None
    if variant % 2 or not (f.get("inquiry") and (f.get("site") or f.get("phone"))):
        return (f"چطور همکارِ {_name(f)} شوم؟", _beat_how(f))
    where = f"در {site_host(f)} " if f.get("site") else ""
    ask = " یا ".join(x for x in ("دکمهٔ «استعلامِ قیمت»" if f.get("site") else "", "واتساپ" if f.get("whatsapp") else "", "تلفن" if f.get("phone") else "") if x)
    return (alt or f"{p} را چطور سفارش بدهم؟",
            [f"قدمِ ۱: کالا را پیدا کنید — {where}گروهِ {p} را باز کنید.", "قدمِ ۲: سایز را انتخاب کنید — کدِ هر سایز در جدولِ همان کالا نوشته شده است.",
             f"قدمِ ۳: قیمت و موجودی را بپرسید — با {ask}."])


def _beat_how(f: dict) -> list[str]:
    """قدم‌های «چطور کار می‌کند» از روندِ کارِ ثبت‌شدهٔ فروشگاه؛ نبود ⇒ جای‌گیرِ مالک."""
    steps = f.get("steps") or []
    if steps:
        return [f"قدمِ {i}: {slots_mod.step_line(s)}" for i, s in enumerate(steps[:3], 1)]
    return ["قدمِ ۱: [نخستین قدمِ مشتری]", "قدمِ ۲: [قدمِ بعد]", "قدمِ ۳: [نتیجهٔ کار — بدونِ وعدهٔ اغراق‌آمیز]"]


def _series_hook(f: dict, p: str, aud: str, variant: int) -> tuple[str, str]:
    """قلابِ واقعیِ استوریِ تعاملی: پرسشِ دوگزینه‌ای از دو خطِ محصول (یا پرسش دربارهٔ موضوع) + گزینه‌ها برای نظرسنجی."""
    subs = f.get("subjects") or []
    if len(subs) >= 2:
        a, b = subs[variant % len(subs)]["name"], subs[(variant + 1) % len(subs)]["name"]
        return f"{a} یا {b}؟ این هفته کدام را بیشتر لازم دارید؟", f"{a} | {b}"
    return f"دربارهٔ {p} چه چیزی را بیشتر می‌خواهید بدانید؟", "سایز و کد | قیمت و استعلام" if f.get("inquiry") else "روشِ استفاده | هزینه"


def _offer_pick(f: dict, variant: int = 0) -> dict | None:
    """پرسش‌وپاسخِ «شروع/ثبت‌نام/رایگان» برای زاویهٔ «دعوت به شروع»؛ پرسشِ «همکاری/نمایندگی» مخاطبِ دیگری (فروشنده) دارد و برای مشتری نمی‌آید.

    ورودی: f، variant؛ خروجی: {q, a} یا None. مخاطب قاطی نشود: کنارِ «برای چه کسی؟ کشاورزان» پرسشِ فروشنده‌ها جا ندارد (۱۲/۰۷)."""
    picks = ([x for x in (f.get("faq") or []) if re.search(r"رایگان|ثبت‌?نام|شروع|رمز", x["q"] + x["a"]) and not _PARTNER.search(x["q"] + x["a"])][:1]
             or [x for x in slots_mod.faq_pick(f, 1, variant) if not _PARTNER.search(x["q"] + x["a"])][:1])
    return picks[0] if picks else None


def _what_is(f: dict) -> str:
    """جملهٔ گفتنیِ «X یعنی …» از توضیحِ یک‌خطیِ فروشگاه، کوتاه و کامل (بی‌«…»)؛ توضیح نداشت ⇒ ''.

    اگر توضیح خودش با نامِ برند شروع شود («چغر دستیار …») همان می‌آید، نه «چغر یعنی چغر دستیار». ورودی: f؛ خروجی: str."""
    one = _one_liner(f)
    if not one:
        return ""
    n = _name(f)
    short = slots_mod._short(one, 110).rstrip(".")
    return (short if short.startswith(n) else f"{n} یعنی {short}") + "."


def _start_beat(f: dict) -> str:
    """جملهٔ گفتنیِ «شروعش ساده است: …» که **چطور شروع کردن** را از واقعیتِ ثبت‌شدهٔ فروشگاه می‌گوید؛ چیزی نداشت ⇒ ''.

    اولویت: قدم‌های ثبت‌شدهٔ فروشگاه (``steps``) ⇒ فروشگاهِ استعلامی (قیمتِ منتشرنشده: کالا را در سایت پیدا کنید، قیمت و موجودی را استعلام کنید) ⇒ فقط سایت.
    هیچ قدم، عدد یا وعده‌ای ساخته نمی‌شود؛ آدرس و شماره را فراخوانِ پایانی می‌گوید، نه این جمله. ورودی: f؛ خروجی: str."""
    steps = [str(s.get("title")) for s in (f.get("steps") or [])[:3] if s.get("title")]
    if len(steps) >= 2 and not any(_PARTNER.search(f"{s.get('title')} {s.get('text')}") for s in (f.get("steps") or [])[:3]):    # قدم‌های «فرمِ همکاری» مالِ فروشنده است، نه مشتری
        return "شروعش ساده است: " + " ← ".join(steps)
    if f.get("inquiry") and (f.get("site") or f.get("phone")):
        return ("شروعش ساده است: کالا و کدِ موردنظر را " + ("در سایت پیدا کنید و " if f.get("site") else "") + "قیمت و موجودی را استعلام بگیرید")
    if f.get("site"):
        return "شروعش ساده است: از سایتِ ما شروع کنید"
    return ""


def _groups_beat(f: dict) -> str:
    """جملهٔ «گروه‌های کالا»: نامِ چند خطِ محصولِ واقعیِ فروشگاه (فقط فروشگاهِ چندخطی)؛ وگرنه ''."""
    names = [str(x.get("name")) for x in (f.get("subjects") or [])[:4] if x.get("name")]
    return ("گروه‌های اصلی: " + "، ".join(names)) if len(names) >= 3 else ""


def _pillar_lines(pillar: str, f: dict, variant: int = 0) -> tuple[str, list[str], str]:
    """برای یک ستونِ محتوایی (pillar) عنوان، خطوطِ متن و فراخوان را از دادهٔ فروشگاه می‌سازد.

    ورودی: pillar, f, variant (برای چرخاندنِ پرسش‌وپاسخ/موضوع بینِ کارهای هم‌زاویه)؛ خروجی: tuple[str, list[str], str].
    هرجا واقعیتِ فروشگاه هست (قدم‌ها، پرسش‌وپاسخ، اعتراض‌ها، تلفن، سایت) همان می‌آید؛ جای‌گیرِ «[…]» فقط برای چیزی می‌ماند که فقط مالک می‌داند.
    فراخوانی می‌کند: _name, _product, _one_liner, _site.
    فراخوانی‌شده از: همین فایل: caption_block, content_draft, reel_script, motion_spec….
    """
    n, p, aud, one = _name(f), _product(f, pillar, variant), f["audience_short"], _one_liner(f)
    who = who_line(f) or aud
    cta = cta_line(f, pillar)
    alt = _alt(_CYCLE_HOOKS.get(pillar, []), f, n=n, p=p, aud=aud)            # دورِ ۲ به بعد: قلابِ تازهٔ همین زاویه (۱۲/۱۳)
    if pillar == "intro":
        if alt:                                                       # دورِ تازه: همان واقعیت‌ها با زاویهٔ دیگر (یک جمله، برای چه کسی، یک پرسش‌وپاسخِ واقعی)
            qa = [x for x in slots_mod.faq_pick(f, 1, variant) if not _PARTNER.search(x["q"] + x["a"])]
            beats = [f"{n} در یک جمله: {one or '[یک جمله دربارهٔ کارتان]'}", f"مناسبِ چه کسی است؟ {who}"]
            beats.append(f"{qa[0]['q']} {qa[0]['a']}" if qa else f"شروع: {_host_or_slot(f)}")
            return (alt, beats, cta)
        return (f"{n}؛ {f['tagline'] or one or 'یک معرفیِ کوتاه'}",
                [f"{n} چیست؟ {one or '[یک جمله دربارهٔ کارتان]'}", f"برای چه کسی؟ {who}", f"از کجا شروع کنم؟ {_host_or_slot(f)}"], cta)
    if pillar == "how":
        if mine := _how_lines(f, p, variant, alt):
            return (*mine, cta)
        if alt and f.get("steps"):
            return (alt, [slots_mod.step_line(s) for s in (f.get("steps") or [])[:3]], cta)
        return (alt or f"با {p} از کجا شروع کنم؟", _beat_how(f), cta)
    if pillar == "objection":
        row = _size_concern(f, pillar, variant)
        if row:                                                       # فروشگاهِ دارای جدولِ سایز/کد: نگرانیِ «کدام سایز؟» از دادهٔ واقعیِ همان خط
            note = f" — مثلاً {row['notes'][0]}" if row.get("notes") else ""
            return (f"سایز و کدِ درستِ {p} را چطور پیدا کنم؟",
                    [f"نگرانی: سایز و کدِ درستِ {p} را چطور پیدا کنم؟",
                     f"پاسخِ صادقانه: برای هر کالا جدولِ سایز و کدِ جداگانه هست{note}",
                     inquiry_how(f)], cta)
        objs = f.get("objections") or []
        if objs:
            o = objs[variant % len(objs)]
            return (_alt(["«{q}» — پاسخِ کوتاه و روشن", "اگر فکر می‌کنید «{q}»…"], f, q=o["q"].rstrip(".")) or f"«{o['q'].rstrip('.')}» — جوابِ صادقانه",
                    [f"نگرانی: {o['q']}", f"پاسخِ صادقانه: {slots_mod._short(o['a'], 200)}"], cta)
        return (f"یک نگرانیِ رایجِ {aud}",
                ["نگرانی را با زبانِ خودِ مخاطب بنویسید: [نگرانیِ واقعی]", f"پاسخِ صادقانه: {f['values'][0] if f['values'] else '[پاسخِ شما]'}"], cta)
    if pillar == "faq":
        picks = slots_mod.faq_pick(f, 3, variant)
        if picks:
            return (alt or f"{'سه' if len(picks) == 3 else 'چند'} پرسشِ پرتکرار دربارهٔ {n}",
                    [f"پرسش {i}: {x['q']} — پاسخ: {x['a']}" for i, x in enumerate(picks, 1)], "پرسشِ دیگری دارید؟ همین‌جا بپرسید.")
        return (f"سه پرسشِ پرتکرار دربارهٔ {p}",
                ["پرسش ۱ و پاسخِ کوتاه: [از قوانینِ فروشگاه]", "پرسش ۲ و پاسخِ کوتاه: [از قوانینِ فروشگاه]", "پرسش ۳ و پاسخِ کوتاه: [از قوانینِ فروشگاه]"],
                "پرسشِ دیگری دارید؟ همین‌جا بپرسید.")
    if pillar == "offer":
        picks = _offer_pick(f, variant)
        first = (f"{picks['q']} {slots_mod._short(picks['a'], 120)}" if picks else (f"{n} یعنی: {one}" if one else f"پیشنهادِ واقعی: {SLOT}"))
        return (alt or f"دعوت به شروع با {n}", [first, f"برای چه کسی؟ {who}", f"چطور شروع کنم؟ {_host_or_slot(f)}"], cta)
    if pillar == "behind":
        if _cycle(f) >= 2:                                            # دورِ تازه: پرسش‌های دیگری برای پشتِ صحنه (باز هم فقط آنچه مالک می‌داند)
            return (alt or f"{n} از نزدیک",
                    ["ابزار یا مرحله‌ای که هر روز با آن کار می‌کنید: [کارِ واقعیِ تیم]", "این دو هفته چه چیزی را بهتر کردید و چرا؟ [دلیلِ واقعی]",
                     "از مخاطب بپرسید دربارهٔ کدام بخشِ کار بیشتر بداند."], cta)
        return (f"پشتِ صحنهٔ {n}",
                ["یک کارِ روزمره را نشان دهید: [کارِ واقعیِ تیم]", "چرا این کار را می‌کنید؟ [دلیلِ واقعی]", "از مخاطب بپرسید چه چیزی را بیشتر ببیند."], cta)
    if pillar == "process":
        pair = before_after(f, p, variant)
        if pair:                                                      # «قبل و بعد»ِ واقعی از دادهٔ خودِ فروشگاه (۱۲/۱۳: کاروسل فقط مسیرِ قدم‌ها و یک تکهٔ «همان کار با …» داشت)
            return (alt or f"قبل و بعد: روندِ کار با {n}", pair, cta)
        return (alt or "کارِ تکراری یا مسیرِ ساده‌تر؟",
                ["قبل: [کارِ تکراریِ مخاطب]", f"بعد: [همان کار با {p}، قدم‌به‌قدم]", "فقط دربارهٔ «روندِ کار»؛ عددِ ساعت یا درصد ننویسید."], cta)
    if pillar == "series":
        hook, options = _series_hook(f, p, aud, variant)
        return (hook, [f"فریم ۱: پرسش — {hook}", f"فریم ۲: نظرسنجی (دو گزینه) — {options}", f"فریم ۳: جعبهٔ سؤال — «دربارهٔ {p} هر چه می‌خواهید بپرسید»"], cta)
    return (n, [one or "[یک جمله]"], cta)


#: پرسش‌های «همکاری/نمایندگی/فروشندگی» مخاطبشان فروشنده است نه مشتریِ نهایی؛ در زاویهٔ «دعوت به شروع» برای مشتری نمی‌آید (مخاطب قاطی نشود)
_PARTNER = re.compile(r"همکار|نمایندگ|فروشنده|عمده")

#: (۱۲/۱۳) قلابِ جایگزینِ هر زاویه برای دورِ دوم به بعد (دورِ ۲ ⇒ اولی، دورِ ۳ ⇒ دومی…)؛ بی‌ادعا، بی‌عدد؛ {n} برند، {p} موضوع، {aud} مخاطب
_CYCLE_HOOKS: dict[str, list[str]] = {
    "intro": ["{n} را در سه جمله بشناسید", "اگر {n} را تازه می‌بینید، از این‌جا شروع کنید", "{n}: کوتاه و بی‌حاشیه"],
    "how": ["{n} قدم‌به‌قدم", "از اولین قدم تا {p}", "روشِ کار با {n}، ساده"],
    "faq": ["پیش از شروع با {n} این‌ها را بدانید", "{n}: پرسش و پاسخ", "پرسش‌هایی که پیش از انتخابِ {p} پیش می‌آید"],
    "offer": ["قدمِ اول با {n}", "همین حالا با {n} شروع کنید", "شروع با {n}، بی‌پیچیدگی"],
    "behind": ["{n} از نزدیک", "یک روزِ کاری در {n}", "کسانی که {n} را می‌سازند"],
    "process": ["روندِ کار، قبل و بعد از {n}", "همان کار، ساده‌تر با {n}", "قبل و بعد: یک کار با {n}"],
}
#: قلابِ استوری/ریلزِ دورِ دوم به بعد (پرسشِ تازه به‌جای ``_STORY_Q``/``_REEL_Q``)
_CYCLE_STORY_Q: dict[str, list[str]] = {
    "intro": ["{n} را از نزدیک دیده‌اید؟", "دربارهٔ {n} چه می‌خواهید بدانید؟"],
    "offer": ["این هفته با {n} شروع می‌کنید؟", "قدمِ اول را با {n} برمی‌دارید؟"],
    "process": ["روندِ کارتان را ساده‌تر می‌خواهید؟", "قبل و بعد را ببینید؟"],
    "behind": ["پشتِ صحنهٔ {n} را از نزدیک ببینید؟", "دوست دارید ببینید {n} چطور کار می‌کند؟"],
}
_CYCLE_REEL_Q: dict[str, list[str]] = {
    "intro": ["{n} برای چه کسی است؟", "{n} در سه جمله چیست؟"],
    "offer": ["قدمِ اول با {n} چیست؟", "شروع با {n} چقدر ساده است؟"],
    "process": ["قبل و بعد از {n} چه فرقی می‌کند؟", "روندِ کار با {n} چطور ساده‌تر می‌شود؟"],
    "behind": ["{n} را چه کسانی می‌سازند؟", "یک روزِ کاری در {n} چطور می‌گذرد؟"],
}
#: اعتراضِ «وضعِ موجود» (مشتری الان خودش/دستی این کار را می‌کند) — پایهٔ «قبل» در کاروسلِ «قبل و بعد»
_STATUS_QUO = re.compile(r"خودم|دستی|تا حالا|تا الان|همیشه|عادت|قبلاً|فعلاً|همین الان")


def before_after(f: dict, p: str = "", variant: int = 0) -> list[str]:
    """بندهای واقعیِ «قبل و بعد» برای زاویهٔ «روندِ کار»، فقط از دادهٔ ثبت‌شدهٔ فروشگاه؛ داده‌ای نبود ⇒ [] (جای‌گیرِ مالک).

    گزینه‌ها (به ترتیبِ دور/variant می‌چرخد):
    * اعتراضِ «وضعِ موجود» («خودم هم برنامه می‌نویسم.») ⇒ «قبل: «…»» و «بعد: <پاسخِ ثبت‌شده>»؛
    * فروشگاهِ دارای جدولِ سایز و کد ⇒ «قبل: «کدام سایز؟ کدام کد؟»…» و «بعد: سایز و کد از جدولِ همان کالا، مثلاً <نمونهٔ واقعی>»؛
    * قدم‌های ثبت‌شدهٔ مشتری (نه «فرمِ همکاری» که مالِ فروشنده است) ⇒ «قبل: «از کجا شروع کنم؟»» و «بعد: مسیرِ روشن — a ← b ← c».
    هر گزینه با «مسیرِ تازه»ٔ قدم‌ها (اگر هست) تمام می‌شود. ورودی: f، p (موضوع)، variant؛ خروجی: list[str]. هیچ عدد، درصد یا وعده‌ای ساخته نمی‌شود."""
    steps = [s for s in (f.get("steps") or [])[:4] if s.get("title")]
    customer_steps = [] if any(_PARTNER.search(f"{s.get('title')} {s.get('text')}") for s in steps) else steps
    flow = " ← ".join(str(s.get("title")) for s in customer_steps[:3])
    options: list[list[str]] = []
    for o in f.get("objections") or []:
        if _STATUS_QUO.search(str(o.get("q") or "")) and o.get("a"):
            options.append([f"قبل: «{str(o['q']).strip()}»", f"بعد: {slots_mod._short(o['a'], 170)}"])
    rows = [x for x in (f.get("subjects") or []) if int(x.get("variants") or 0) > 0]
    if rows:
        row = rows[variant % len(rows)]
        sample = re.sub(r"\s*\([^)]*\)", "", str(row["notes"][0])).strip() if row.get("notes") else ""
        note = f" (مثلاً {row['name']}: {sample})" if sample else ""
        options.append(["قبل: «کدام سایز؟ کدام کد؟» — پرسشی که پیش از هر سفارش پیش می‌آید",
                        f"بعد: سایز و کد را از جدولِ همان کالا برمی‌دارید و با همان کد استعلام می‌گیرید{note}"])
    if len(customer_steps) >= 2:
        options.append(["قبل: «از کجا شروع کنم و قدمِ بعد چیست؟»", f"بعد: مسیرِ روشن — {flow}"])
    if not options:
        return []
    pick = options[(variant + _cycle(f) - 1) % len(options)]
    if flow and not pick[1].startswith("بعد: مسیرِ روشن"):
        pick = pick + [f"مسیرِ تازه: {flow}"]
    return pick
_STOP_TAG = {"و", "با", "برای", "از", "در", "به", "که", "را", "یا", "هر", "مستقیم", "کار", "کارتان"}


def _tag(words: list[str]) -> str:
    """واژه‌ها ⇒ یک هشتگِ بی‌«#» (نیمه‌کاره‌ها و حرفِ ربطِ آخر برداشته می‌شود)؛ نامناسب ⇒ ''."""
    words = [w for w in words if w][:3]
    while words and words[-1] in _STOP_TAG:
        words.pop()
    tag = re.sub("[" + chr(0x64B) + "-" + chr(0x65F) + chr(0x670) + "]", "", "_".join(words).replace(chr(0x200C), "_"))          # بی‌اعراب (شیرآلاتِ_آبیاری ⇒ شیرآلات_آبیاری)
    return tag if tag and len(tag) >= 3 and tag not in _STOP_TAG and not any(ch.isdigit() for ch in tag) else ""


def hashtags_from(f: dict, subject: str = "", limit: int = 8) -> list[str]:
    """هشتگ‌ها از نامِ فارسیِ برند، ``subject`` (نامِ خط/محصول)، بخش‌های حوزهٔ کار و مخاطب؛ بی‌تکرار، بدونِ رقم، «#» اول.

    «حوزهٔ کار» تکه‌تکه می‌شود («آبپاش، اتصالات و شیرآلات» ⇒ #آبپاش #اتصالات #شیرآلات)؛ نامِ فارسیِ برند اول می‌آید تا «#ABAone» جای «#اباوان» نیاید.
    نیم‌فاصله در هشتگ زیرخط می‌شود (#نرم_افزار). با `f["store_id"]` سیاستِ هشتگِ هویتِ کانال (سقف و هشتگِ برند) هم اعمال می‌شود (۱۲/۲۰)."""
    from apps.content import hashtags as H

    def words_of(s: str) -> list[str]:
        """«شیرآلاتِ آبیاری» ⇒ واژه‌های هشتگ."""
        return [w for w in H.clean(re.sub(r"[^\w‌\s]", " ", s)).split("_") if w]

    business = str(f.get("business") or "")
    parts = [p.strip() for p in re.split(r"[،,؛/]|\sو\s|\sبرای\s|\sاز\s", business) if p.strip()]
    srcs = [f.get("brand") or f.get("name", ""), subject] + parts[:4] + [" ".join((f.get("audience_short") or "").split()[:3])]
    out: list[str] = []
    for s in srcs:
        tag = _tag(words_of(s))
        if tag and tag not in out:
            out.append(tag)
    tags = ["#" + t for t in out[:limit]]
    if f.get("store_id"):
        # سیاستِ هشتگِ «هویتِ کانال» (سقف + هشتگِ برند) همان لحظهٔ ساختِ پیش‌نویس (۱۲/۲۰)؛ بی‌هویت ⇒ همان فهرست
        from apps.channel_identity import hooks as identity_hooks

        tags = identity_hooks.apply_hashtag_policy(int(f["store_id"]), tags, limit, prefix="#")
    return tags


def hashtags_for(f: dict, limit: int = 8, pillar: str = "", variant: int = 0) -> list[str]:
    """هشتگ‌های پیشنهادی فقط از نام و حوزه و مخاطبِ خودِ فروشگاه (بدونِ هشتگِ ساختگیِ پرطرفدار).

    فروشگاهِ چندخطی با ``pillar``: هشتگِ موضوعِ همان زاویه (``_product``)، نه همیشه محصولِ شاخص."""
    subject = _product(f, pillar, variant) if _subject_row(f, pillar, variant) else f.get("flagship", "")
    return hashtags_from(f, subject, limit)


def caption_block(f: dict, pillar: str, variant: int = 0) -> str:
    """کپشنِ یک پست را از ستونِ محتوایی (pillar) می‌سازد (قلاب، بدنه، فراخوان، هشتگ).

    ورودی: f, pillar, variant؛ خروجی: str.
    فراخوانی می‌کند: _pillar_lines, hashtags_for, _one_liner.
    فراخوانی‌شده از: همین فایل: content_draft.
    """
    hook, beats, cta = _pillar_lines(pillar, f, variant)
    body = [re.sub(r"^(?:قدمِ|پرسش) [۰-۹0-9]+\s*:\s*", "", b) for b in beats if not b.startswith("فریم")]
    cap = "\n".join([hook, *(body[:3] or [_one_liner(f) or "[یک جمله دربارهٔ کارتان]"]), cta])
    tags = " ".join(hashtags_for(f, pillar=pillar, variant=variant))
    return "کپشنِ پیشنهادی:\n" + cap + (("\nهشتگ‌های پیشنهادی: " + tags) if tags else "")


def _visual(pillar: str, f: dict, variant: int = 0) -> str:
    """جهتِ تصویرِ ریلز: «نمای نزدیک از جدولِ سایز» فقط برای فروشگاهی که جدولِ سایز دارد؛ وگرنه کارتِ نگرانی و پاسخ."""
    if pillar == "objection" and not _size_concern(f, pillar, variant):
        return "کارتِ بزرگِ نگرانی در سه ثانیهٔ اول و پاسخِ کوتاه زیرِ آن؛ بدونِ مقایسه با رقیب."
    return _VISUAL.get(pillar, _VISUAL["intro"])


_VISUAL = {
    "intro": "لوگو و چند نمای واقعی از محصولات/صفحهٔ سایت؛ بدونِ متنِ طولانی روی تصویر.",
    "how": "ضبطِ صفحهٔ سایت یا اپ در هر قدم؛ شمارهٔ قدم گوشهٔ تصویر.",
    "objection": "نمای نزدیک از جدولِ سایز/کد یا صفحهٔ محصول؛ پرسش در سه ثانیهٔ اول روی تصویر.",
    "faq": "هر پرسش یک کارتِ جدا با پاسخِ کوتاه؛ پشتِ سرِ هم و ساده.",
    "offer": "نمایشِ مسیرِ شروع روی گوشی؛ دکمه/لینکِ شروع در پایان.",
    "behind": "فیلمِ واقعیِ کارِ روزمرهٔ تیم (از خودتان)؛ بدونِ متنِ ساختگی.",
    "process": "نمودارِ ساده‌ی گام‌ها از چپ به راست یا راست به چپ؛ هر گام یک کادر.",
    "series": "استوری‌های ساده با برچسبِ نظرسنجی و جعبهٔ سؤال.",
}


#: قلابِ استوری (پرسشِ نظرسنجی) و ریلز (جملهٔ کوتاهِ گفتنی) برای زاویه‌هایی که قلابِ پایه‌شان یک شعار/عنوان است؛ زاویه‌ای که قلابش خودش پرسش است همان می‌ماند
_STORY_Q = {"intro": "{n} را می‌شناسید؟", "offer": "آمادهٔ شروع با {n} هستید؟", "process": "سفارش‌دادن را ساده‌تر می‌خواهید؟", "behind": "دوست دارید پشتِ صحنهٔ {n} را ببینید؟"}
_REEL_Q = {"intro": "{n} دقیقاً چه کاری می‌کند؟", "offer": "با {n} چطور شروع کنم؟", "process": "سفارش با {n} چقدر ساده است؟", "behind": "پشتِ صحنهٔ {n} چه خبر است؟"}


def kind_hook(kind: str, pillar: str, hook: str, f: dict) -> str:
    """قلابِ هر قالب: پست و کاروسل همان قلابِ زاویه (شعار/عنوان)؛ استوری یک پرسشِ نظرسنجی؛ ریلز یک پرسشِ کوتاهِ گفتنی.

    چرا (۱۲/۰۶): کاروسل، استوری و ریلزِ یک موضوع همه همان شعار را قلاب می‌کردند؛ حالا هر قالب متنِ خودش را دارد. زاویه‌ای که قلابش خودش پرسش است
    (how/objection/faq/series) برای همهٔ قالب‌ها همان می‌ماند. ورودی: kind, pillar, hook (قلابِ پایه)، f؛ خروجی: str."""
    n = _name(f)
    if kind == "story" and pillar in _STORY_Q:
        return _alt(_CYCLE_STORY_Q.get(pillar, []), f, n=n) or _STORY_Q[pillar].format(n=n)
    if kind == "reel" and pillar in _REEL_Q:
        return _alt(_CYCLE_REEL_Q.get(pillar, []), f, n=n) or _REEL_Q[pillar].format(n=n)
    return hook


def kind_cta(kind: str, pillar: str, cta: str, f: dict) -> str:
    """فراخوانِ هر قالب: کاروسل و پست همان فراخوانِ کاملِ زاویه (فعل + تلفن/واتساپ + سایت)؛ استوری فقط نشانیِ سایتِ برچسبِ لینک؛ ریلز «لینکِ بایو» یا واتساپ.

    فراخوانِ سفارشیِ زاویه (مثلاً «پرسشِ دیگری دارید؟») دست‌نخورده می‌ماند. ورودی: kind, pillar, cta (فراخوانِ پایه)، f؛ خروجی: str."""
    if cta != cta_line(f, pillar):
        return cta
    verb, host, phone = cta_verb(f, pillar), site_host(f), str(f.get("phone") or "")
    way = ("واتساپ " if f.get("whatsapp") else "تلفن ") + phone if phone else ""
    if kind == "story" and (host or way):
        return f"{verb}: " + " یا ".join(x for x in ((f"برچسبِ لینک ({host})" if host else ""), way) if x)
    if kind == "reel" and (host or way):
        return f"{verb}: " + " یا ".join(x for x in ((f"لینکِ بایو ({host})" if host else ""), way) if x)
    return cta


def content_draft(kind: str, pillar: str, f: dict, variant: int = 0) -> str:
    """پیش‌نویسِ محتوا برای نوعِ kind و ستونِ pillar را می‌سازد؛ هر قالب ساختار، قلاب و فراخوانِ خودش را دارد (پست، کاروسل، استوری، ریلز).

    ورودی: kind, pillar, f, variant؛ خروجی: str. جای‌گیرِ «[…]»ِ باقی‌مانده فقط چیزی است که فقط مالک می‌داند (``slots.open_slots``).
    رقم‌های شماره‌گذاری فارسی است (``fa_text_digits``)؛ تلفن، نشانی و کدِ کالا لاتین می‌ماند.
    فراخوانی می‌کند: _pillar_lines, caption_block, kind_hook, kind_cta.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/producers.py, mktplan/repair.py.
    """
    base_hook, beats, base_cta = _pillar_lines(pillar, f, variant)
    hook, cta = kind_hook(kind, pillar, base_hook, f), kind_cta(kind, pillar, base_cta, f)
    tags = " ".join(hashtags_for(f, pillar=pillar, variant=variant))
    lines: list[str]
    if kind == "post":
        lines = ["نوع: پستِ تصویری (۱:۱ یا ۴:۵)", f"متنِ روی تصویر (قلاب): {hook}", ""]
        lines += [f"  {i}) {re.sub(r'^(?:قدمِ|پرسش) [۰-۹0-9]+ ?: ?', '', b)}" for i, b in enumerate(beats, 1)]
    elif kind == "carousel":
        lines = ["نوع: کاروسل (قابِ ۴:۵)", f"اسلاید ۱ (جلد): {hook}", ""]
        lines += [f"  اسلاید {i + 1}) {b}" for i, b in enumerate(beats, 1)]
        lines.append(f"  اسلاید {len(beats) + 2} (پایان): {cta}")
    elif kind == "story":
        # استوری کوتاه است: دست‌بالا دو نکتهٔ فشرده + برچسبِ نظرسنجی/سؤال؛ نه کپیِ همهٔ اسلایدهای کاروسل
        short = [_story_beat(re.sub(r"^فریم [۰-۹0-9]+ ?: ?", "", b)) for b in beats if not b.startswith("فریم")][:2] or [_story_beat(re.sub(r"^فریم [۰-۹0-9]+ ?: ?", "", b)) for b in beats[:2]]
        lines = ["نوع: استوری (۹:۱۶)", f"فریم ۱ (قلاب): {hook}"] + (["  برچسبِ نظرسنجی روی فریم ۱: بله | نه"] if pillar in _STORY_Q else []) + [""]
        lines += [f"  فریم {i + 1}) {b}" for i, b in enumerate(short, 1)]
        lines.append(f"  فریمِ آخر: {cta if 'برچسبِ لینک' in cta else 'برچسبِ لینک — ' + cta}")
    elif kind == "reel":
        lines = ["نوع: ریلز (۹:۱۶، ۱۵ تا ۲۵ ثانیه)", f"۰ تا ۳ ثانیه (قلاب): {hook}", ""]
        spoken_beats = [b for b in _spoken_beats(pillar, f, variant) if b]
        shown = [re.sub(r"^(?:قدمِ|پرسش) [۰-۹0-9]+ ?: ?", "", b) for b in (spoken_beats or beats)[:3]]
        # بازه‌ها پشتِ‌هم‌اند (۰–۳ قلاب، ۲۰–۲۵ دعوت) و بینشان حفره نمی‌ماند (۱۲/۰۷: «۹ تا ۱۵» و بعد یکباره «۲۰ تا ۲۵»)
        spans = {1: ["۳ تا ۲۰ ثانیه"], 2: ["۳ تا ۱۰ ثانیه", "۱۰ تا ۲۰ ثانیه"]}.get(len(shown), ["۳ تا ۹ ثانیه", "۹ تا ۱۵ ثانیه", "۱۵ تا ۲۰ ثانیه"])
        lines += [f"  {spans[min(i, len(spans) - 1)]}: {b}" for i, b in enumerate(shown)]
        lines += [f"  ۲۰ تا ۲۵ ثانیه (دعوت): {cta}", "", f"جهتِ تصویر: {_visual(pillar, f, variant)}", f"متنِ گویندگی (پیشنهادی): {reel_script(f, pillar, variant, hook=hook)}"]
    else:
        lines = [f"نوع: {kind}", f"قلاب (جملهٔ اول): {hook}", ""] + [f"  {i}) {b}" for i, b in enumerate(beats, 1)]
    if kind not in ("reel",):
        lines += ["", f"دعوت به اقدام: {cta}"]
    caption = caption_block(f, pillar, variant) if kind in ("post", "carousel") else ("کپشنِ پیشنهادی:\n" + hook + "\n" + cta + (("\nهشتگ‌های پیشنهادی: " + tags) if tags else ""))
    text = fa_text_digits("\n".join(lines + ["", caption]))
    return text + "\n\n" + (NOTE_SLOTS if slots_mod.has_open(text) else NOTE_PLAIN)


_URL = re.compile(r"(?:https?://)?(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}(?:/\S*)?", re.I)
_PHONE = re.compile(r"(?<!\d)(?:\+?98|0)?9\d{9}(?!\d)|(?<!\d)0\d{10}(?!\d)")


def strip_markup(text: str) -> str:
    """متنی که به گوینده می‌رسد: بدونِ نشانیِ اینترنتی («لینکِ سایت» جایش می‌آید)، بدونِ شمارهٔ تلفن، بدونِ جای‌گیرِ [ ] و فاصله‌های اضافه."""
    t = _URL.sub("لینکِ سایت", str(text or ""))
    t = _PHONE.sub("", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(r"(?:لینکِ سایت\s*[—،:-]?\s*){2,}", "لینکِ سایت ", t)
    return re.sub(r"\s+", " ", t).strip()


def spoken(text: str) -> str:
    """مثلِ ``strip_markup``؛ «برچسب: متن» هم برای گوینده «برچسب، متن» می‌شود (دونقطه را گوینده نمی‌خواند) و «لینکِ سایت» جمله‌ای خواندنی می‌شود."""
    t = strip_markup(text).replace(": ", "، ").replace(" + ", " و ").replace(" ← ", "، بعد ").replace(" — ", "، ").strip(" ،")
    t = re.sub(r"(?:واتساپ و تلفن|واتساپ|تلفن)\s*[،.]?\s*(?=$|،|\.)", "", t).strip(" ،")
    return re.sub(r"لینکِ سایت(?! را)", "لینکِ سایت را در توضیحات می‌بینید", t)


def spoken_cta(f: dict, pillar: str = "") -> str:
    """فراخوانِ گفتنی: «<فعلِ فروشگاه (``cta_verb``)>، لینکِ سایت را در توضیحات می‌بینید» (+ «یا واتساپ بزنید»)؛ بدونِ سایت ⇒ شعارِ ثبت‌شده."""
    verb = cta_verb(f, pillar)                                              # فروشگاهِ ثبت‌نام‌دار «برای ثبت‌نام و شروع» می‌گوید، نه «استعلام» (۱۲/۰۷)
    if f.get("site"):
        return f"{verb}، لینکِ سایت را در توضیحات می‌بینید" + (" یا در واتساپ پیام بدهید." if f.get("whatsapp") else ".")
    if f.get("whatsapp"):
        return f"{verb}، در واتساپ پیام بدهید."
    return spoken(f.get("cta") or "همین حالا شروع کنید")


def screen_cta(f: dict, pillar: str = "") -> str:
    """فراخوانِ روی صفحهٔ ویدیو (کوتاه، ≤۶۰ نویسه): نشانیِ سایت و شمارهٔ تماس؛ بدونِ آن‌ها شعارِ ثبت‌شده."""
    bits = [x for x in (site_host(f), str(f.get("phone") or "")) if x]
    return " — ".join(bits)[:60] if bits else strip_markup(f.get("cta") or "")


def _spoken_beats(pillar: str, f: dict, variant: int = 0) -> list[str]:
    """جمله‌هایی از زاویه که **برای گفتن** نوشته شده‌اند.

    بندهای ``_pillar_lines`` سه جور است: جملهٔ خواندنی (دربارهٔ برند، مخاطب، نشانی)، جای‌گیرِ [ ] برای مالک، و **دستورِ نویسنده** («بدونِ مقایسه با
    رقیب…»، «عددِ ساعت یا درصد ننویسید»، «از مخاطب بپرسید…»، «نظرسنجی (دو گزینه)»، یا پاسخی که از «ارزش‌های شخصیتِ برند» می‌آید). فقط جورِ اول را می‌خوانیم؛
    دو جورِ دیگر هرگز به صدا نمی‌رسد (پیش‌تر «پیش‌نویس را پیش‌نویس بگو» و «//panel…» روی صدا رفته بود)."""
    n, p, aud, one = _name(f), _product(f, pillar, variant), f["audience_short"], _one_liner(f)
    row = _size_concern(f, pillar, variant) if pillar == "objection" else None
    if row:
        # پرسشِ قلاب پیش‌تر گفته شده؛ دوباره نمی‌آید. بدنه فقط از واقعیتِ همان خط می‌آید: جدولِ سایز و کد، یک نمونهٔ واقعیِ سایزها، و استعلامِ قیمت (۱۲/۰۷: فقط یک جمله بود)
        out = ["برای هر کالا جدولِ سایز و کدِ جداگانه داریم."]
        if row.get("notes"):
            out.append(f"مثلاً در {row['name']}، " + re.sub(r"\s*\([^)]*\)", "", str(row["notes"][0])).strip())
        if f.get("inquiry"):
            out.append("قیمت و موجودیِ هر کد را با استعلام می‌گیرید.")
        return out
    if pillar == "objection" and f.get("objections"):
        o = f["objections"][variant % len(f["objections"])]
        # پاسخ تا سه جملهٔ کامل؛ هر جمله یک بند (یک بازهٔ زمانی). پیش‌تر فقط جملهٔ اولِ پاسخ می‌آمد و ریلز یک خطِ بدنه داشت (۱۲/۰۷)
        sentences = [x for x in re.split(r"(?<=[.؟!])\s+", re.sub(r"\s+", " ", str(o["a"])).strip()) if x.strip()][:3]
        return [slots_mod._short(x, 160) for x in sentences] or [slots_mod._short(o["a"], 160)]
    if pillar == "intro":
        # قلابِ ریلزِ «معرفی» خودش پرسش است («… دقیقاً چه کاری می‌کند؟»)؛ بندِ اول جوابش است، نه پرسشِ دوباره (۱۲/۰۷: گویندگی قلاب را دوبار می‌گفت)
        out = [_what_is(f)] if one else []
        out.append(f"برای چه کسی؟ {who_line(f) or aud}")
        extra = _groups_beat(f) or (f"محصولِ اصلی: {f['flagship']}" if f.get("flagship") and f["flagship"] not in one else "")
        return out + ([extra] if extra else [])                            # راهِ شروع را فراخوانِ پایانی می‌گوید (``spoken_cta``)؛ دوبار گفته نمی‌شود
    if pillar == "offer":
        out = [_what_is(f)] if one else []                                 # پرسش‌وپاسخِ سایت نشانی دارد و با قلاب هم‌پرسش است؛ گفتنی نیست (نشانی را فراخوانِ پایانی می‌گوید)
        out.append(f"برای چه کسی؟ {who_line(f) or aud}")
        start = _start_beat(f)                                             # قلاب «چطور شروع کنم؟» است ⇒ بدنه باید همین را جواب بدهد (۱۲/۰۷)، نه فقط بگوید برند چیست
        return out + ([start] if start else [])
    if pillar == "process":
        pair = before_after(f, p, variant)                                 # «قبل و بعد»ِ واقعی (۱۲/۱۳)، نه «همان کار با …»ِ نیمه‌کاره
        return [re.sub(r"^(?:قبل|بعد|مسیرِ تازه):\s*", lambda m: {"قبل": "قبلاً: ", "بعد": "حالا: "}.get(m.group(0).split(":")[0], ""), b) for b in pair]
    if pillar == "how" and (mine := _how_lines(f, p, variant, "")):
        return [re.sub(r"^قدمِ [۰-۹0-9]+: ?", "", b).replace(" — ", "، ") for b in mine[1]]
    if pillar == "how" and f.get("steps"):
        return [f"{s.get('title')}: {slots_mod._short(s.get('text'), 90)}" if s.get("text") and s.get("text") != s.get("title") else str(s.get("title"))
                for s in (f.get("steps") or [])[:3]]
    if pillar == "faq" and f.get("faq"):
        return [f"{x['q']} {x['a']}" for x in slots_mod.faq_pick(f, 2, variant)]
    return []                                 # behind / series / objection بی‌داده: بندها جای‌گیر یا دستورِ نویسنده است؛ چیزی برای خواندن نیست


def _end(sentence: str, default: str = ".") -> str:
    """پایانِ جمله بدونِ نقطهٔ بعد از «؟/!/…» (پیش‌تر «پیدا کنم؟.» می‌شد)."""
    s = sentence.strip()
    return s if not s or s[-1] in "؟?!.…" else s + default


def reel_script(f: dict, pillar: str, variant: int = 0, hook: str | None = None) -> str:
    """متنِ گویندهٔ یک ریلزِ ۱۵ تا ۲۵ ثانیه‌ای (چند جملهٔ کوتاه، بدونِ عدد و ادعا، بدونِ دستورِ نویسنده، بدونِ نشانیِ اینترنتی، بدونِ جملهٔ تکراری).

    ``hook``: قلابِ مخصوصِ ریلز (``kind_hook``)؛ ندادن ⇒ قلابِ پایهٔ زاویه."""
    base_hook, _beats, _cta = _pillar_lines(pillar, f, variant)
    hook = hook or base_hook
    h = spoken(hook)
    parts = [h.rstrip("؟?.") + ("؟" if hook.rstrip().endswith(("؟", "?")) else ".")]
    for b in _spoken_beats(pillar, f, variant):
        text = spoken(b)
        if text and len(text) < 170:
            parts.append(_end(text))
    parts.append(_end(spoken_cta(f, pillar)))
    seen, uniq = set(), []
    for x in (p for p in parts if p):                                   # جمله یا پرسشِ تکراری یک بار گفته می‌شود
        key = re.sub(r"[\s؟?.!،]+", " ", x).strip()
        if key not in seen:
            seen.add(key)
            uniq.append(x)
    return re.sub(r"\s+", " ", " ".join(uniq))[:600]


_NARR_LINE = re.compile(r"^[ \t•\-–]*متنِ گویندگی[^:\n]*:\s*(.+)$", re.M)
_NARR_BEAT = re.compile(r"^[ \t•\-–]*نریشن\s*:\s*(.+)$", re.M)


def narration_from_draft(draft: str) -> str:
    """متنِ گویندهٔ یک ریلز از پیش‌نویسِ خودش: خطِ «متنِ گویندگی (پیشنهادی): …» یا خط‌های «نریشن: …». نبود ⇒ ""."""
    text = str(draft or "")
    m = _NARR_LINE.search(text)
    if m:
        cand = m.group(1)
    else:
        beats = [b.strip() for b in _NARR_BEAT.findall(text) if b.strip()]
        cand = " ".join(b.rstrip(".") + "." for b in beats)
    cand = strip_markup(cand)
    return cand[:600] if len(cand) > 20 else ""


def hook_of(draft: str, fallback: str = "") -> str:
    """قلابِ یک پیش‌نویس (خطِ «قلاب/ثانیه…/اسلاید ۱/فریم ۱: …») برای عنوانِ صدا و کاور؛ نبود ⇒ fallback."""
    m = re.search(r"^(?:متنِ روی تصویر \(قلاب\)|قلاب[^:\n]*|۰ تا ۳ ثانیه[^:\n]*|اسلاید ۱[^:\n]*|فریم ۱[^:\n]*):\s*(.+)$", str(draft or ""), re.M)
    return m.group(1).strip() if m else fallback


def motion_spec(f: dict, pillar: str, variant: int = 0) -> dict:
    """سندِ قالبیِ موشن (سه صحنه: عنوان، فهرست، دعوت)."""
    hook, _beats, _cta = _pillar_lines(pillar, f, variant)
    # روی صفحهٔ ویدیو فقط جمله‌های خواندنی می‌آید (نه دستورِ نویسنده مثل «بدونِ مقایسه با رقیب…» یا «پیش‌نویس را پیش‌نویس بگو»)
    items = [spoken(b)[:70] for b in _spoken_beats(pillar, f, variant)][:4]
    if not items and f.get("subjects"):                               # بندی برای خواندن نیست: خط‌های واقعیِ فروشگاه با آمارشان (نه توضیحِ برند و نامِ مخاطب)
        items = [f"{x['name']} — {x['stats']}"[:70] for x in f["subjects"][:4]]
    items = items or [x for x in (_clip(_one_liner(f), 70), f["audience_short"]) if x][:3]
    cta = screen_cta(f, pillar)
    has_logo = bool(f.get("has_logo"))                      # فروشگاهِ بی‌لوگو: «show_logo» خاموش (وگرنه رندر «فروشگاه لوگو ندارد» می‌دهد)
    return {
        "style": "glassmorphism", "aspect": "9:16", "fps": 30, "lang": "fa",
        "brand": {"use_brand_colors": True, "show_logo": has_logo, "name": _name(f), **({"logo": "store-logo"} if has_logo else {})},
        "scenes": [
            {"type": "title", "duration": 4.0, "kicker": _name(f)[:40], "title": hook[:80], "subtitle": (f["tagline"] or _one_liner(f))[:90]},
            {"type": "list", "duration": 7.0, "title": "در یک نگاه", "items": items, "numbered": True},
            {"type": "cta", "duration": 4.0, "title": cta[:60], "button": "شروع", "note": ""},
        ],
        "platform": "reels",
    }


#: پس‌زمینه‌های آمادهٔ «تامنیل‌ساز» (apps.thumbs.aibg.PRESETS) برای هر حوزه؛ دستورِ انگلیسی و رنگ‌های برند را خودِ همان بخش می‌سازد،
#: پس هیچ توضیحِ فارسی‌ای به مدلِ تصویر نمی‌رسد (FLUX فارسی را خوب نمی‌فهمد) و ترجمه به هوش مصنوعی وابسته نیست.
_BG_BY_FIELD = (
    (("ورزش", "باشگاه", "تناسب", "بدنساز", "مربی", "gym", "fitness"), ("gym_blur", "tech_gradient", "studio_light", "cinematic_fog")),
    (("غذا", "آشپز", "کافه", "رستوران", "شیرینی", "نان", "food"), ("kitchen_warm", "pastel_paper", "studio_light", "luxury_dark")),
    (("نرم‌افزار", "نرمافزار", "اپ", "فناوری", "هوش مصنوعی", "دیجیتال", "software", "tech"), ("tech_gradient", "studio_light", "cinematic_fog", "pastel_paper")),
    (("طلا", "جواهر", "لوکس", "عطر", "luxury"), ("luxury_dark", "cinematic_fog", "studio_light", "pastel_paper")),
    (("گیاه", "طبیعت", "ارگانیک", "کوه", "nature"), ("nature_bokeh", "pastel_paper", "studio_light", "cinematic_fog")),
)
_BG_DEFAULT = ("studio_light", "pastel_paper", "tech_gradient", "cinematic_fog")
_PILLAR_ORDER = ("intro", "how", "objection", "faq", "offer", "behind", "process", "series")


def bg_preset(f: dict, pillar: str) -> str:
    """کلیدِ پس‌زمینهٔ آماده برای این فروشگاه و زاویه (هر زاویه یک حالِ‌وهوای متفاوت)."""
    blob = " ".join([f.get("business", ""), f.get("about", ""), f.get("name", "")]).lower()
    options = next((o for words, o in _BG_BY_FIELD if any(w in blob for w in words)), _BG_DEFAULT)
    idx = _PILLAR_ORDER.index(pillar) if pillar in _PILLAR_ORDER else 0
    return options[idx % len(options)]


# ----------------------------------------------------------------- پیام‌ها

def email_draft(f: dict, pillar: str, variant: int = 0) -> str:
    """پیش‌نویسِ ایمیل بازاریابی را برای ستونِ محتوایی می‌سازد (موضوع، متن، فراخوانِ واقعی، امضا با راهِ تماس).

    ورودی: f, pillar, variant؛ خروجی: str.
    فراخوانی می‌کند: _pillar_lines, _name, _site, _one_liner.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/producers.py.
    """
    n, site = _name(f), _site(f)
    hook, beats, cta = _pillar_lines(pillar, f, variant)
    subject = hook[:70]
    one = _one_liner(f) or "[یک جمله دربارهٔ کارتان]"
    # جملهٔ معرفی اگر همان در یکی از بندها («X چیست؟ …») آمده باشد، دوبار نوشته نمی‌شود (۱۲/۰۷: ایمیلِ چغر و اباوان جملهٔ اول را دو بار داشت)
    said = any(one.rstrip(".") in b for b in beats)
    intro = f"معرفیِ کوتاهِ {n}:" if said else (one if one.startswith(n) else f"{n}: {one}")
    body = ["سلام،", "", intro, ""]
    asked: set[str] = set()
    for b in beats:                                                    # دو نکته با یک پرسش («چطور شروع کنم؟» دوبار) تکرار است
        q = b.split("؟")[0].strip() if "؟" in b else b
        if q not in asked:
            asked.add(q)
            body.append(f"• {re.sub(chr(10), ' ', b)}")
    contact = contact_line(f, "تماس و سفارش")
    body += ["", f"{cta}" if "/" in cta or ":" in cta else f"{cta}: {site}"]
    if contact and not any(num in cta for num in re.findall(r"\d{7,}", contact)):   # فراخوان همین شماره را دارد؛ خطِ تماسِ دوم تکرار است
        body.append(contact)
    body += ["", "با احترام،", n, "", "اگر نمی‌خواهید این ایمیل‌ها را دریافت کنید، همین ایمیل را با عنوانِ «لغو» پاسخ دهید."]
    return fa_text_digits(f"موضوع: {subject}\n\n" + "\n".join(body))


#: چه چیزی در حرفِ خودِ فروشگاه برای خواننده «دلیل» است، از قوی به ضعیف: رایگان بودن، مستقیم از سازنده، پیدا بودنِ قیمت، دردسرِ کمتر
_REASON_RANK = (re.compile(r"رایگان|تخفیف|هدیه"), re.compile(r"مستقیم از|بی‌?واسطه|ضمانت|گارانتی"), re.compile(r"قیمت.{0,40}(?:می‌آید|نوشته|پیداست|جدول|کنار)"),
                re.compile(r"نمی‌خواهد|لازم نیست|بدونِ? |کمتر از"))
#: جمله‌ای که پشتش به جملهٔ قبلی است («با همان وارد می‌شوید») تنها در پیامک معنی ندارد
_LEANS = re.compile(r"^(?:و |با همان|همین|اگر |در این|این |بله|خیر|نه[،. ]|رمز )|\[")
#: جملهٔ کامل (فعل دارد)؛ تکه‌ای از یک جواب مثلِ «بدونِ هوش مصنوعی و فعلاً بدونِ هزینهٔ توکن» دلیل نیست
_SENTENCE_END = re.compile(r"(?:ست|ند|ود|یم|ید|کند|دهد|دارد|سازد|خواهد)$")


def reasons(f: dict, limit: int = 75) -> list[str]:
    """دلیل‌های کوتاهِ «چرا سر بزنم؟» از واقعیت‌های ثبت‌شده، قوی‌ترین اول؛ هیچ ادعایی ساخته نمی‌شود.

    ورودی: f (``facts.store_facts``)، limit (سقفِ نویسهٔ هر جمله)؛ خروجی: فهرستِ جمله‌های بی‌نقطهٔ پایان (تهی = دلیلی ثبت نشده).
    چرا (۱۲/۲۶): پیامکِ چغر فقط «چغر دستیار هوش مصنوعیِ مربی‌هاست + نشانی» بود؛ «ثبت‌نام و شروع رایگان است» که خواننده را می‌آورد در پرسش‌وپاسخِ خودش مانده بود.
    فراخوانی‌شده از: همین فایل: sms_text, dm_text."""
    about = re.split(r"(?<=[.؟!])\s+", str(f.get("about") or ""))[1:]            # جملهٔ اولِ معرفی همان خودِ معرفی است
    pool = list(about)
    for x in f.get("faq") or []:
        if not _PARTNER.search(f"{x.get('q', '')} {x.get('a', '')}"):            # شرطِ همکاری حرفِ مشتری نیست
            pool += re.split(r"(?<=[.؟!؛])\s+", str(x.get("a") or ""))
    ranked, seen = [], set()
    for text in pool:
        whole = text in about
        text = re.sub(r"\s+", " ", text).strip(" .؛!…")
        if not whole and not _SENTENCE_END.search(text):
            continue
        if not 12 <= len(text) <= limit or _URL.search(text) or _LEANS.search(text) or text.endswith("؟") or norm_text(text) in seen:
            continue
        rank = next((k for k, rx in enumerate(_REASON_RANK) if rx.search(text)), None)
        if rank is not None:
            seen.add(norm_text(text))
            ranked.append((rank, text))
    return [t for _, t in sorted(ranked, key=lambda r: r[0])]


def sms_text(f: dict, pillar: str = "offer") -> str:
    """پیامکِ کوتاهِ ارسالِ گروهی: چه کسی هستیم + چرا سر بزنید + دعوت با نشانی + جملهٔ لغو (تا سقفِ ``LIMITS['sms']``).

    ورودی: f, pillar='offer'؛ خروجی: str. (۱۲/۱۳) دورِ دوم به بعد (``f["cycle"]``) معرفی و دلیلِ دیگری از واقعیت‌ها می‌آید، نه همان متنِ دورِ قبل.
    (۱۲/۲۶) پیش از این فقط شعار و نشانی بود؛ پیامکی که نه پیشنهاد دارد نه دعوت، پولِ هدررفته است.
    فراخوانی می‌کند: _name, _one_liner, who_line, reasons, slots._short.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/producers.py، mktplan/repair.py.
    """
    n, site, turn = _name(f), f["site"] or "[لینک]", _cycle(f) - 1
    who, tag, line = who_line(f), str(f.get("tagline") or "").strip(), _one_liner(f)
    intros = [x for x in (slots_mod._short(line, 70) if line else "", tag if len(tag) <= 70 else "", f"ویژهٔ {who}" if who and len(who) <= 60 else "") if x] or ["[پیامِ کوتاه]"]
    if turn:                                                              # ترتیبِ دورهای بعد: معرفی، مخاطب، شعار
        intros = [intros[0], *reversed(intros[1:])]
    intro = intros[turn % len(intros)].rstrip(" .…")
    intro = intro if intro.startswith(n) or (tag and n in intro) else f"{n}: {intro}"
    why = reasons(f)
    why = why[turn % len(why)] if why else ""
    if not why and turn:                                                  # هیچ دلیلی ثبت نشده ⇒ سرخطِ چرخشی تا متن همان متنِ دورِ قبل نباشد (ادعا نمی‌سازد)
        heads = ("تازه‌های این دور", "یادآوری", "پیشنهادِ این دور")
        intro = f"{heads[(turn - 1) % len(heads)]}؛ {intro}"
    act = "از این‌جا شروع کنید" if re.search(r"رایگان|ثبت‌?نام|شروع", why) else "ببینید و انتخاب کنید" if f.get("products") else "بیشتر بدانید"
    head = re.split(r"[:؛]\s", intro[len(n) + 1:] if intro.startswith(f"{n}:") else intro)[0]      # «… دستیارِ مربی‌هاست: برنامهٔ هر ورزشکار را…» ⇐ بندِ اول
    lead = head if n in head else f"{n}: {head}"
    for parts in ((intro, why), (lead, why), (intro,)):                   # بلندتر از سقف شد ⇒ اول معرفی کوتاه می‌شود، دلیل آخر می‌رود
        body = " ".join(p if p.endswith(("؟", "!", "…")) else f"{p}." for p in parts if p)
        text = f"{body} {act}: {site}\n{OPT_OUT}"
        if not too_long("sms", text):
            break
    return text


def dm_text(f: dict) -> str:
    """پیامِ خصوصیِ اول: سلام، از طرفِ چه کسی، یک جمله معرفی، یک دلیل، و یک کارِ ساده برای جواب دادن («بله»).

    ورودی: f؛ خروجی: str (تا سقفِ ``LIMITS['dm']``). (۱۲/۲۶) «شاید برای کشاورزان مفید باشد» با خودِ گیرنده حرف نمی‌زد و برای جواب، کاری نمی‌خواست.
    فراخوانی می‌کند: _name, _one_liner, reasons.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/producers.py، mktplan/repair.py.
    """
    n, line = _name(f), _clip(_one_liner(f), 190) or "[یک جملهٔ معرفی]"
    link = "." if ":" in line else ":"                                    # دو «:» پشتِ هم خوانده نمی‌شود
    why = reasons(f)
    parts = [f"سلام، وقتتان بخیر. از طرفِ {n} پیام می‌دهم{link} {line if line.endswith(('.', '…', ']')) else line + '.'}",
             f"{why[(_cycle(f) - 1) % len(why)]}." if why else "",
             "اگر به کارتان می‌آید، بنویسید «بله» تا توضیحِ کوتاهی برایتان بفرستم.",
             "(برای نگرفتنِ پیامِ بعدی، «لغو» را بنویسید.)"]
    text = " ".join(p for p in parts if p)
    return text if not too_long("dm", text) else " ".join(p for k, p in enumerate(parts) if p and k != 1)


def testimonial_request(f: dict) -> str:
    """درخواستِ «testimonial»

    ورودی: f؛ خروجی: str.
    فراخوانی می‌کند: _name.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/producers.py.
    """
    return (f"سلام! از اینکه از {_name(f)} استفاده کردید ممنونیم. اگر راضی بودید، می‌شود یکی دو جمله دربارهٔ تجربهٔ خودتان بنویسید "
            "و اجازه بدهید با نامِ شما (یا بی‌نام) در شبکه‌ها بگذاریم؟ هر چه نوشتید همان را منتشر می‌کنیم؛ چیزی تغییر نمی‌کند.")


#: (۱۲/۱۳) خطِ «این دور» برای کارهایی که متنشان قالبیِ ثابت است (فهرستِ کار، یادداشتِ ساخت)؛ {c} شمارهٔ دور به رقمِ فارسی
_CYCLE_NOTE: dict[str, str] = {
    "inbox": "دورِ {c}: پاسخ‌های آمادهٔ دورِ قبل را با پرسش‌های تازهٔ مشتری‌ها به‌روز کنید؛ پیامی بی‌پاسخ نماند.",
    "review": "دورِ {c}: نتیجهٔ این بازه را کنارِ دورِ قبل بگذارید؛ زاویه‌ای که دوباره جواب داد بماند و بقیه عوض شود.",
    "testimonial": "دورِ {c}: این بار از مشتریِ دیگری (نه همان نفرِ دورِ قبل) اجازه و نظر بگیرید.",
    "finder": "دورِ {c}: لیدهای دورِ قبل دوباره ساخته نمی‌شود؛ شهر یا گروهِ مخاطبِ تازه‌ای را امتحان کنید.",
    "leads_review": "دورِ {c}: اول لیدهای پیگیری‌نشدهٔ دورِ قبل، بعد لیدهای تازه.",
    "dm": "دورِ {c}: به لیدهای تازه بفرستید؛ کسی که دورِ قبل پیام گرفته دوباره همین متن را نگیرد.",
    "catalog": "دورِ {c}: کاتالوگ با محصول‌ها و قیمت‌های امروز؛ برای مشتریِ قبلی فقط تفاوت‌ها را بفرستید.",
    "deck": "دورِ {c}: اسلایدها با دادهٔ امروز ساخته شد؛ پیش از ارسال با نسخهٔ دورِ قبل مقایسه کنید.",
    "landing": "دورِ {c}: پیش‌نویسِ صفحهٔ فرود با دادهٔ امروز؛ بخشی را که می‌خواهید این دور برجسته شود بالا بیاورید.",
    "video_edit": "دورِ {c}: ویدیو از ارائهٔ همین دور ساخته می‌شود.",
    "music": "دورِ {c}: موسیقیِ زمینهٔ تازه برای ویدیوهای این دور.",
    "character": "دورِ {c}: تصویرِ تازهٔ شخصیتِ برند برای پست‌ها و استوری‌های این دور.",
    "trends": "دورِ {c}: ترندهای تازه را با زاویه‌های این دور جور کنید.",
    "ideas": "دورِ {c}: ایده‌هایی که دورِ قبل استفاده شد این‌جا نمی‌آید.",
    "up3d": "دورِ {c}: ویدیوی سه‌بعدیِ تازه برای این دور.",
    "profile": "دورِ {c}: پروفایل را با پیشنهادِ این دور هم‌خوان کنید.",
}


def freshen(kind: str, text: str, f: dict, companion: str = "") -> str:
    """متنی که عیناً همان متنِ دورِ قبل است با یک خطِ واقعیِ «این دور» تازه می‌شود (۱۲/۱۳). ورودی: kind، text، f، companion (قلابِ ریلز/پستِ همراهِ این دور)؛
    خروجی: str (اگر چیزی برای افزودن نبود همان text).

    کارِ همراه (کاور، موشن، صدا، تصویر) ⇒ «برای «<قلابِ این دور>»: …»؛ نوع‌های قالبی ⇒ خطِ ``_CYCLE_NOTE``؛ محتوا/پیام ⇒ «زاویهٔ این دور: <یک پرسش‌وپاسخِ واقعی>».
    هیچ عدد یا ادعایی ساخته نمی‌شود؛ شمارهٔ دور به رقمِ فارسی."""
    c = fa_text_digits(str(_cycle(f)))
    body = str(text or "")
    if companion:
        return f"برای «{companion.strip()}» (دورِ {c}):\n{body}"
    note = _CYCLE_NOTE.get(kind, "")
    if note:
        return note.format(c=c) + "\n" + body
    qa = slots_mod.faq_pick(f, 1, _cycle(f) + 1)
    line = f"زاویهٔ این دور: {qa[0]['q']} {qa[0]['a']}" if qa else f"دورِ {c}: همان پیام با زاویهٔ تازه؛ پیش از انتشار جملهٔ اول را با حرفِ خودتان عوض کنید."
    return line + "\n" + body


def thumb_content(f: dict, pillar: str) -> dict:
    """متنِ کاورِ (thumbnail) محتوا را (تیتر و زیرتیتر) از ستونِ محتوایی می‌سازد.

    ورودی: f, pillar؛ خروجی: dict.
    فراخوانی می‌کند: _pillar_lines, _name, _one_liner.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/producers.py.
    """
    hook, _beats, _cta = _pillar_lines(pillar, f)
    return {"title": hook[:60], "subtitle": (f["tagline"] or _one_liner(f))[:70], "kicker": _name(f)[:24]}


#: شماره‌گذاریِ برچسب‌ها («قدمِ ۲:»، «اسلاید ۳)»، «(۸۸ نویسه)») ادعای عددی نیست و در بررسیِ «عددِ ساختگی» نمی‌آید
_ENUM = re.compile(r"(?:قدمِ|پرسش|اسلاید|فریم)\s*[۰-۹0-9]+\s*[):،]?|[۰-۹0-9]+\s*\)|\([۰-۹0-9]+\s*نویسه\)|[۰-۹0-9]+\s*(?:تا|-)\s*[۰-۹0-9]+\s*ثانیه|\bd[0-9]{2}\.\S+|[۰-۹0-9]+\s*ثانیه|[۰-۹0-9]+:[۰-۹0-9]+|سقفِ\s*[۰-۹0-9]+\s*نویسه|[۰-۹0-9]+\s*نویسه")


#: سال («پاییزِ ۱۴۰۵»، «۲۰۲۶») ادعای عددی نیست؛ همان عدد با یکا («۱۴۰۵ تومان»، «۱۴۰۵ مشتری») هست
_YEAR = re.compile(r"(?<![0-9۰-۹٬,./])(?:[1۱][4۴][01۰۱][0-9۰-۹]|[2۲][0۰][23۲۳][0-9۰-۹])(?![0-9۰-۹٬,]|[./][0-9۰-۹]|\s*(?:تومان|ریال|عدد|متر|نفر|گرم|کیلو|مشتری|محصول|درصد|٪|%|هزار|میلیون))")


#: خطِ «لینکِ ردیابی‌شده: …» که ``tracking.with_link`` به پایانِ پیش‌نویس می‌افزاید (نشانیِ آن در بررسیِ «عددِ ساختگی» نمی‌آید)
_LINK_LINE = re.compile(r"^لینکِ ردیابی‌شده:.*$", re.M)


#: سقفِ نویسهٔ پیام‌های کوتاه (بی خطِ لینکِ ردیابی). پیامکِ فارسی هر ۶۷ نویسه یک صفحه است و صفحه‌ای پول دارد: پولیشِ هوش مصنوعی پیامکِ اباوان را
#: ۹۰۰ نویسه (۱۴ صفحه) کرده بود و مالِ چغر وسطِ جمله بریده شد (۱۴۰۵/۱۰/۰۶)
LIMITS = {"sms": 200, "dm": 480}


#: برچسب‌هایی که ساختارِ پیش‌نویس‌اند: «اسلاید ۲)»، «فریم ۱»، «۳ تا ۹ ثانیه:»، «متنِ گویندگی»
_LABEL = re.compile(r"^\s*(?:اسلاید\s*[۰-۹0-9]+|فریم\s*[۰-۹0-9]+|[۰-۹0-9]+\s*تا\s*[۰-۹0-9]+\s*ثانیه|جهتِ تصویر|متنِ گویندگی|کپشنِ پیشنهادی|متنِ روی تصویر)", re.M)


def lost_structure(old: str, new: str) -> bool:
    """آیا بازنویسی برچسب‌های ساختار را انداخته است؟ (ریلزِ اباوان بازه‌های ثانیه و متنِ گویندگی‌اش را از دست داد، ۱۴۰۵/۱۰/۰۶). ورودی: دو متن؛ خروجی: bool."""
    had, has = len(_LABEL.findall(str(old or ""))), len(_LABEL.findall(str(new or "")))
    return had >= 2 and has < had - 1


#: واژه‌ای که گیرنده با آن از فهرست بیرون می‌رود؛ در پیامک و دایرکت باید بماند
OPT_OUT_WORD = "لغو"


def too_long(kind: str, text: str) -> bool:
    """آیا متنِ این نوعِ پیام از سقفش بلندتر است؟ ورودی: کلیدِ نوع (``sms``، ``dm``)، متن؛ خروجی: bool (نوعِ بی‌سقف ⇒ نادرست)."""
    limit = LIMITS.get(kind, 0)
    return bool(limit) and len(_LINK_LINE.sub("", str(text or "")).strip()) > limit


#: «… صرفِ مربیگری شود، نه نوشتنِ برنامه»: چیزی که کسب‌وکار می‌گوید وقتِ مشتری را نمی‌گیرد
_NOT_THIS = re.compile(r"(?:صرف|وقت|زمان)[^.؟!\n]{0,60}?،? نه ([^.،؛؟!\n]{4,40})")
_TIME_WORD = re.compile(r"صرف|وقت|زمان")
_SAVES = re.compile(r"(?<!\S)نه(?!\S)|به ?جای|کمتر|بدون|بی ?نیاز|صرفه ?جویی|آزاد|نجات|کاهش|دیگر|هدر|نمی|کوتاه|سریع|دقیقه")


def flipped(text: str, f: dict) -> str:
    """جمله‌ای که حرفِ خودِ کسب‌وکار را برعکس می‌گوید، یا «». ورودی: متن، واقعیت‌ها؛ خروجی: همان جمله.

    دایرکتِ چغر (۱۴۰۵/۱۰/۰۶): «وقتِ مربی صرفِ مربیگری شود، نه نوشتنِ برنامه» را هوش مصنوعی «تا زمانِ خود را در نوشتنِ برنامه صرف کنند» نوشت."""
    from apps.common.fatext import normalize

    said = normalize(" . ".join(str(f.get(k) or "") for k in ("about", "one_liner", "tagline", "values")))
    for m in _NOT_THIS.finditer(said):
        words = [w for w in m.group(1).split() if len(w) > 2][:3]
        for sentence in re.split(r"[.؟!\n]", str(text or "")):
            plain = normalize(sentence)
            if words and all(w in plain for w in words) and _TIME_WORD.search(plain) and not _SAVES.search(plain):
                return sentence.strip()
    return ""


def check(text: str, f: dict) -> list[str]:
    """هشدارِ ادعاهای پرخطر (عدد/درصد/قیمتی که در منبع نیست) و واژه‌های «نگو»ی شخصیتِ برند. بازنویسی نمی‌کند."""
    from apps.common.fatext import contains_phrase
    from .facts import source_blob

    clean = _YEAR.sub(" ", _ENUM.sub(" ", _LINK_LINE.sub("", str(text or ""))))         # خطِ «لینکِ ردیابی‌شده: http://87.107.160.17:8040/go/…» عددِ ادعا نیست (آی‌پی و شناسهٔ لینک)
    out = list(guard.problems(clean, source_blob(f)))
    for w in f.get("dont_words") or []:
        if w and contains_phrase(text, w, ignore_negated=True):
            out.append(f"واژهٔ «{w}» در فهرستِ «نگو»ی شخصیتِ برند است")
    if wrong := flipped(text, f):
        out.insert(0, f"این جمله برعکسِ حرفِ کسب‌وکار است: «{wrong[:70]}»")
    return out[:6]


_HASHTAG_LINE = re.compile(r"^(هشتگ‌های پیشنهادی:)[ \t]*(.*)$", re.M)


def sync_note(text: str) -> str:
    """پانوشتِ «هرچه در [ ] آمده را خودتان پر کنید» فقط وقتی بماند که واقعاً جای‌گیرِ پرنشده هست (پس از پُرشدنِ جای‌گیرها پانوشتِ ساده می‌شود).

    ورودی: text؛ خروجی: str. بی‌اثرِ تکرارپذیر؛ متنِ بی‌پانوشت دست‌نخورده می‌ماند."""
    t = str(text or "")
    if NOTE_SLOTS in t and not slots_mod.has_open(t):
        return t.replace(NOTE_SLOTS, NOTE_PLAIN)
    return t


def tidy_hashtag_lines(text: str) -> str:
    """خطِ «هشتگ‌های پیشنهادی: …» را یکدست می‌کند (همه با «#»، بی‌تکرار، «#pdf» فارسی)؛ بقیهٔ متن دست‌نخورده؛ بی‌اثرِ تکرارپذیر."""
    from apps.content import hashtags as H

    def sub(m):
        """یک خطِ هشتگ را یکدست می‌کند؛ خالی ⇒ همان خط."""
        tags = H.tidy(m.group(2))
        return f"{m.group(1)} {' '.join(tags)}" if tags else m.group(0)

    return _HASHTAG_LINE.sub(sub, str(text or ""))


def tidy(text: str) -> str:
    """یکدست‌سازیِ رقم‌ها و نیم‌فاصلهٔ متنِ فارسی (رقمِ لاتین بینِ جمله‌ها ⇒ فارسی، «لوله ها» ⇒ «لوله‌ها»؛ نشانی/تلفن/کدِ کالا دست‌نخورده)."""
    return half_spaces(fa_text_digits(text))
