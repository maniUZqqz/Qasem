"""«آخرین نگاهِ ویراستار به طرحِ موشن»: سه خطای کوچکِ مدل که بیننده فوری می‌بیند، با قاعدهٔ ساده و بی هوش مصنوعی درست می‌شود.

* `inch_decimals`: «۱ ۱/۲ اینچ» در متنِ راست‌به‌چپ وارونه خوانده می‌شود («۱/۲ ۱») ⇐ «۱٫۵ اینچ» (موشنِ ۹۶ اباوان).
* `cta_button`: دکمه باید بگوید چه کنم؛ «با چغر» دکمه نیست (موشنِ ۹۵) ⇐ به عنوان می‌چسبد و دکمه «شروع کنید» یا «تماس بگیرید» می‌شود.
* `news_first`: ویدیوی خبری با خودِ خبر باز می‌شود، نه با «اخبار ورزشی امروز»، و تیتر همان تیترِ منبع است (مدل تیتر را نصفه می‌نوشت؛ یک بار هم پرسشِ
  «پاز به کدام غولِ اروپا می‌رود؟» را «پاز به غولِ اروپا می‌رود» کرد که خبرِ دروغ است).
* `no_repeats`: اسلایدِ توخالی («آمار و ارقام» و دیگر هیچ) و فهرستی که همان حرفِ اسلایدِ قبل را دوباره می‌زند، کنار می‌رود.
* `other_news`: خبرهای نامربوط زیرِ یک تیتر و یک منبع نمی‌آیند؛ یک صحنهٔ «خبرهای دیگرِ امروز» می‌شوند، هرکدام با منبعِ خودش.
* `count_fits`: عنوان می‌گوید «سه اشتباه» ولی فهرست دو ردیف دارد (یکی در سنجشِ درستی کنار رفته) ⇐ عددِ عنوان با ردیف‌ها یکی می‌شود.
* `news_only`: ردیف‌هایی که نه از خودِ خبرند و نه یک کارِ مشخص («ارزیابی ریسک»، «شناسایی فرصت‌ها») از ویدیوی خبری کنار می‌روند.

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
        whole = _words(" ".join(str(scenes[i].get(k) or "") for k in ("title", "text", "caption", "subtitle")))
        for said in (whole, _words(scenes[i].get("title") or scenes[i].get("text"))):          # زیرتیترِ پر از عدد سهمِ تیترِ درست را کم می‌کرد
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


def _rows(sc: dict) -> list:
    """متنِ هر ردیفِ یک صحنهٔ فهرستی (چک‌لیست، گام‌ها، کارت‌ها). صحنه‌ای که فهرست ندارد ⇒ []"""
    field = next((f for f in ("items", "steps", "cards") if isinstance(sc.get(f), list)), None)
    return [] if field is None else [row if isinstance(row, str) else " ".join(str(row.get(k) or "") for k in ("title", "text", "label"))
                                     for row in sc[field] if isinstance(row, (str, dict))]


def no_repeats(scenes: list) -> list:
    """اسلایدِ بی‌حرف و اسلایدِ تکراری را برمی‌دارد. ورودی و خروجی: صحنه‌ها؛ همیشه دستِ‌کم سه صحنه می‌ماند و صحنهٔ اول و دعوتِ آخر دست نمی‌خورند.

    توخالی = صحنهٔ «عنوان» در میانهٔ فیلم با سه واژه یا کمتر، بی زیرتیتر و بی عدد؛ یا «تیترِ متحرک» با دو واژه
    یا کمتر («مربیِ فعال» وسطِ موشنِ چغر، ۱۴۰۵/۱۰/۱۰: نامِ یک چیز است، نه حرفی دربارهٔ آن). تکراری = فهرستی که دستِ‌کم دو سومِ ردیف‌هایش را بیننده همین حالا در
    صحنهٔ قبلی خوانده است (بیش از نیمی از واژه‌های هر ردیف). چرا: خبرِ قهرمانیِ والیبال یک اسلایدِ ۳٫۵ ثانیه‌ایِ «آمار و ارقام» داشت و سه ردیفِ
    کارت‌ها یک بارِ دیگر در چک‌لیست آمده بود؛ بیننده همان‌جا رد می‌شود."""
    out, seen, left = [], [], len(scenes)
    for at, sc in enumerate(scenes):
        kinetic = sc.get("type") == "kinetic_title"
        title, rows = str((kinetic and sc.get("text")) or sc.get("title") or ""), [_words(r) for r in _rows(sc)]
        empty = (at and (kinetic or sc.get("type") == "title") and not sc.get("subtitle") and not (kinetic and sc.get("kicker"))
                 and len(title.split()) <= (2 if kinetic else 3) and not re.search(r"\d", title))
        again = bool(rows) and sum(any(len(r & s) > len(r) / 2 for s in seen) for r in rows if r) >= max(2, len(rows) * 2 / 3)
        if (empty or again) and left > 3:
            left -= 1
            continue
        seen += [r for r in rows if r] + [_words(f) for f in sc.get("features") or [] if isinstance(f, str) and _words(f)]      # کارتِ «سایز» و «مدل» پس از صحنهٔ کالا که همان‌ها را گفته
        out.append(sc)
    return out


_PARTS = re.compile(r"[:：؛;\n!؟?]+|\.(?=\s|$)")
#: تکه‌ای از سفارش که حرفِ خودِ ویدیو نیست: شرحِ کار، مخاطب، لحن یا وعدهٔ تعداد
_NOT_MESSAGE = re.compile(r"(?<!\w)(?:برای|درباره|دربارهٔ|با لحن|لحن|سبک|رنگ|ثانیه|موسیقی|ویدی?و|موشن|کلیپ|مخاطب|معرفی|دعوت|بنویس\w*|بساز\w*|نباشد|باشد|نکته|عادت|اشتباه|مزیت|دلیل|خبر\w*)(?!\w)")


def _asked_kind(idea: str, kinds):
    """دعوتی که سفارش پس از موضوع نوشته («…؛ استعلامِ قیمت»). ورودی: ایده، `ai._CTA_KINDS`؛ خروجی: ردیفِ همان دعوت یا None."""
    for part in [p.strip() for p in _PARTS.split(idea or "")][1:]:
        kind = next((k for k in kinds if any(key in part.lower() for key in k[0])), None)
        if kind and len(part.split()) <= 7:
            return kind
    return None


def kept_message(scenes: list, idea: str, kinds) -> list:
    """جملهٔ اصلیِ سفارش روی صفحه می‌آید. ورودی: صحنه‌ها، ایده، دعوت‌ها؛ خروجی: صحنه‌ها.

    «شیرِ انشعابِ لی‌فلت: هر ردیفِ باغ یک شیرِ جدا؛ استعلامِ قیمت» (موشنِ ۱۰۶ اباوان، ۱۲/۲۷): طرح فقط سایز و مدل داشت و حرفِ خودِ فروشنده هیچ‌جا نبود.
    جمله زیرتیترِ عنوان می‌شود؛ عنوان زیرتیتر داشت ⇒ یک صحنهٔ تک‌جمله پس از آن."""
    if len(scenes) < 2 or not isinstance(scenes[0], dict):
        return scenes
    shown = _words(" ".join(str(v) for sc in scenes if isinstance(sc, dict) for v in (*[x for x in sc.values() if isinstance(x, str)], *_rows(sc))))
    for part in [p.strip(" -•\t،,") for p in _PARTS.split(idea or "")][1:]:
        words = _words(part)
        if not 3 <= len(part.split()) <= 10 or len(words) < 2 or _NOT_MESSAGE.search(part) or any(key in part.lower() for k in kinds for key in k[0]):
            continue
        if len(words & shown) >= 0.6 * len(words):
            return scenes
        if scenes[0].get("type") == "title" and not scenes[0].get("subtitle"):
            return [{**scenes[0], "subtitle": part}, *scenes[1:]]
        return [scenes[0], {"type": "kinetic_title", "duration": 3, "text": part}, *scenes[1:]]
    return scenes


def asked_button(scenes: list, idea: str, kinds, lang: str = "fa") -> list:
    """دکمهٔ پایانی همان کاری است که سفارش خواسته، نه «مشاهده»؛ و همان دعوت بندِ فهرست نمی‌ماند. ورودی: صحنه‌ها، ایده، `ai._CTA_KINDS`، زبان؛ خروجی: صحنه‌ها."""
    kind = _asked_kind(idea, kinds)
    end = next((i for i in range(len(scenes) - 1, -1, -1) if isinstance(scenes[i], dict) and scenes[i].get("type") == "cta"), None)
    if kind is None or end is None:
        return scenes
    out = list(scenes)
    if not any(key in str(out[end].get("button") or "").lower() for key in kind[0]):      # عنوانِ «استعلامِ قیمت» با دکمهٔ «مشاهده» هم همان نیست
        title, button = kind[1] if lang == "fa" else kind[2]
        out[end] = {**out[end], "title": title, "button": button}
    for i, sc in enumerate(out):
        items = sc.get("items") if isinstance(sc, dict) else None
        if isinstance(items, list) and len(items) > 2:
            left = [x for x in items if not (isinstance(x, str) and len(x.split()) <= 3 and any(key in x.lower() for key in kind[0]))]
            out[i] = {**sc, "items": left} if len(left) >= 2 else sc
    return out


_SOURCE_ROW = re.compile(r"^\s*منبع\b|(?:منتشر|گزارش|اعلام) (?:شد|کرد|داد)[.\s]*$")


def other_news(scenes: list, rows: list) -> list:
    """فیلمِ خبری یک خبر را می‌گوید؛ صحنه‌هایی که از خبرهای دیگرند یک صحنهٔ «خبرهای دیگرِ امروز» می‌شوند. ورودی: صحنه‌ها (پس از `news_first`)، ردیف‌های خبر؛ خروجی: صحنه‌ها.

    چرا: زیرِ تیترِ «لیگِ هاکی … منبع: ایرنا» کارت‌هایی از کشتی، پاراگلایدر و فوتبال آمده بود که نه به تیتر ربط داشت و نه منبعشان ایرنا بود.
    اگر فیلم کوتاه ماند (کمتر از چهار صحنه)، جملهٔ اولِ خلاصهٔ همان خبر پس از تیتر می‌آید."""
    if not rows or not scenes or not isinstance(scenes[0], dict):
        return scenes
    texts = [(r, _words(f"{r.get('title') or ''} {r.get('summary') or ''}")) for r in rows]

    def of(text: str):
        """خبری که متن از آن می‌گوید؛ None اگر معلوم نیست."""
        said = _words(text)
        row, share = max(((r, len(said & w)) for r, w in texts), key=lambda x: x[1])
        return row if share >= 2 else None

    lead = of(str(scenes[0].get("title") or scenes[0].get("text") or ""))
    if lead is None:
        return scenes
    about_lead = next(w for r, w in texts if r is lead)
    out, others, at = [], [], None
    for i, sc in enumerate(scenes):
        said = _rows(sc) if isinstance(sc, dict) else []
        found = [of(t) for t in said]
        if i and said and any(f is not None and f is not lead for f in found) and not any(len(_words(t) & about_lead) >= 2 and f is lead for t, f in zip(said, found)):
            others += [f for f in found if f is not None and f is not lead and f not in others]
            at = len(out) if at is None else at
            continue
        out.append(sc)
    if others:
        cards = [{"icon": "globe", "title": str(r.get("publisher") or "خبرِ روز"), "text": real_news.headline(r)[:90]} for r in others[:3]]
        out.insert(at, {"type": "feature_cards", "duration": max(6.0, 2.4 * len(cards) + 1.5), "title": "خبرهای دیگرِ امروز", "cards": cards} if len(cards) > 1 else
                   {"type": "kinetic_title", "duration": 5.0, "kicker": f"خبرِ دیگر • {real_news.credit(others[0])}", "text": real_news.headline(others[0])[:110]})
    if len(out) < 4:
        head = _words(real_news.headline(lead))
        first = next((s.strip() for s in re.split(r"(?<=[.!؟؛])\s+", str(lead.get("summary") or "")) if 5 <= len(s.split()) <= 20 and len(_words(s) - head) >= 3), "")
        if first:
            out.insert(1, {"type": "kinetic_title", "duration": 5.5, "text": first.rstrip(".؛")[:140]})
    return out


_NUMBERS = ("", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه", "ده")
_PROMISE = re.compile(r"(?<![\w‌])(دو|سه|چهار|پنج|شش|هفت|هشت|[2-8۲-۸])(\s+)(?=(?:اشتباه|نکته|کار|راه|گام|قدم|دلیل|ترفند|عادت|حرکت|تمرین|مرحله|نشانه|روش|توصیه|چیز|قانون)[\w‌\u064B-\u0652]*)")


def count_fits(scenes: list) -> list:
    """عددِ وعدهٔ عنوان را با شمارِ واقعیِ ردیف‌ها یکی می‌کند («سه اشتباهِ رایج» بالای دو ردیف ⇒ «دو اشتباهِ رایج»). ورودی و خروجی: صحنه‌ها.

    اگر یکی از فهرست‌ها، یا جمعِ همهٔ فهرست‌ها، همان عدد را دارد یا فیلم فهرستی ندارد، چیزی عوض نمی‌شود."""
    counts = [len(r) for r in (_rows(sc) for sc in scenes if isinstance(sc, dict)) if len(r) >= 2]
    if not counts:
        return scenes

    def one(m) -> str:
        said = m.group(1).translate(_EN)
        n = int(said) if said.isdigit() else _NUMBERS.index(said)
        return m.group(0) if n in counts or n == sum(counts) or counts[0] >= len(_NUMBERS) else _NUMBERS[counts[0]] + m.group(2)
    return [{**sc, **{k: _PROMISE.sub(one, sc[k]) for k in ("title", "text", "subtitle", "kicker") if isinstance(sc.get(k), str)}} for sc in scenes]


def news_only(scenes: list, rows: list, instructs) -> list:
    """صحنه‌های فهرستیِ ویدیوی خبری فقط چیزی دارند که در خودِ خبر هست یا یک کارِ مشخص است.

    ورودی: صحنه‌ها، ردیف‌های خبر، تابعی که می‌گوید جمله دستوری است؛ خروجی: صحنه‌ها. صحنه‌ای که کمتر از دو ردیفِ به‌دردبخور داشته باشد می‌رود، به شرطی که
    دستِ‌کم سه صحنه بماند. چرا: زیرِ خبرِ انتقالِ یک بازیکن «ارزیابی ریسک، برنامه‌ریزی آینده» آمده بود؛ مشتری آن را پُرکنندهٔ بی‌معنی می‌بیند."""
    known = set()
    for row in rows:
        known |= _words(f"{row.get('title') or ''} {row.get('summary') or ''}")
    out = []
    for at, sc in enumerate(scenes):
        field = next((f for f in ("items", "steps", "cards") if isinstance(sc.get(f), list)), None)
        if field is None or at == 0:
            out.append(sc)
            continue
        kept = []
        for row in sc[field]:
            said = row if isinstance(row, str) else " ".join(str(row.get(k) or "") for k in ("title", "text", "label")) if isinstance(row, dict) else ""
            if _SOURCE_ROW.search(said) and len(said.split()) <= 9:                # «منبع: خبر از ایرنا منتشر شد» را بالای تیتر گفته‌ایم
                continue
            if len(_words(said) & known) >= 2 or (len(said.split()) >= 4 and instructs(said)):
                kept.append(row)
        if len(kept) >= 2:
            out.append({**sc, field: kept})
    return out if len(out) >= 3 else scenes
