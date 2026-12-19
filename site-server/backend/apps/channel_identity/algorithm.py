"""پنلِ «الگوریتم»: اصولِ مستند و منبع‌دارِ رتبه‌بندیِ اینستاگرام + بررسیِ برنامه با همان اصول (`PRINCIPLES`، `evaluate`).

An honest panel, by construction:

* Every principle names its **source** (title, URL, date) and a **confidence class**:
  `official` — written by Instagram/Meta itself (the «Ranking Explained» post, the Creators blog);
  `reported` — said by Instagram's head (Adam Mosseri) and relayed by trade press, or a vendor's study — a real statement or
  measurement, but second-hand;
  `inference` — our own reading of an official signal (e.g. «watch time matters» ⇒ «open with a hook»); labelled as such.
* Nothing is a promise. The panel says «این‌ها راهنمایند، نه تضمین»; the checks only look at the PLAN (what the store is about to
  publish) and report «matches / does not match the principle». No number is presented as an algorithm constant.
* What is NOT claimed: any «ideal posting hour», any fixed hashtag cap, any weight ratio between sends and likes. Sources found
  while building this (Dec 2026) disagreed or were second-hand, so they are deliberately absent.

Sources were looked up on 1405/09/21 (2026-12-12). Instagram changes its product often: each entry carries its own date so the owner
can see how old the statement is.
"""
from __future__ import annotations

import datetime as dt
import re

from . import textutil

DISCLAIMER = ("این بخش راهنمای عمومی و منبع‌دار است، نه تضمینِ دیده‌شدن. اینستاگرام الگوریتمش را کامل منتشر نمی‌کند و مدام تغییرش می‌دهد؛ "
              "هر اصل تاریخ و منبعِ خودش را دارد و هر بررسی فقط می‌گوید «برنامهٔ شما با این اصل می‌خواند یا نه».")

CONFIDENCE_FA = {"official": "سندِ رسمیِ اینستاگرام", "reported": "گفتهٔ مدیرِ اینستاگرام یا گزارشِ صنعتی (دست‌دوم)", "inference": "استنباطِ ما از یک نشانهٔ رسمی"}

SRC_RANKING = {"title": "Instagram Ranking Explained", "url": "https://about.instagram.com/blog/announcements/instagram-ranking-explained",
               "date": "2023-05", "publisher": "Instagram"}
SRC_SMT_2025 = {"title": "Looking to improve your performance on Instagram in 2025? (Social Media Today)",
                "url": "https://www.socialmediatoday.com/news/instagram-shares-algorithm-2025/738034/", "date": "2025-01", "publisher": "Social Media Today (نقلِ گفتهٔ Adam Mosseri)"}
SRC_ORIGINAL = {"title": "Helping Creators Find New Audiences (Instagram Creators)", "url": "https://creators.instagram.com/blog/recommendations-and-originality",
                "date": "2024-04", "publisher": "Instagram Creators"}
SRC_REELS3 = {"title": "Instagram officially expands Reels length to 3 minutes (Social Media Today)",
              "url": "https://www.socialmediatoday.com/news/instagram-officially-expands-reels-length-to-3-minutes/737766/", "date": "2025-01", "publisher": "Social Media Today / Instagram Creators"}
SRC_HASHTAG = {"title": "Instagram hashtags (Shopify) / Social Media Today: Instagram chief answers creator questions",
               "url": "https://www.socialmediatoday.com/news/instagram-chief-answers-creator-questions/744813/", "date": "2025", "publisher": "Social Media Today (نقلِ گفتهٔ Adam Mosseri)"}
SRC_FREQ = {"title": "Head of Instagram answers «How often should you post on Instagram?» (RouteNote)",
            "url": "https://routenote.com/blog/how-often-you-should-post-on-instagram/", "date": "2024", "publisher": "RouteNote (نقلِ ویدیوی Adam Mosseri)"}
SRC_BUFFER = {"title": "How often should you post on Instagram? Data from 2 million posts (Buffer)", "url": "https://buffer.com/resources/how-often-to-post-on-instagram/",
              "date": "2025", "publisher": "Buffer (مطالعهٔ همبستگی، نه سندِ اینستاگرام)"}

#: اصول: key، عنوان، گزارهٔ فارسی، منبع‌ها، سطحِ اطمینان، یادداشتِ صادقانه
PRINCIPLES = [
    {"key": "surfaces", "title": "هر بخشِ اینستاگرام رتبه‌بندیِ جدا دارد", "confidence": "official", "sources": [SRC_RANKING],
     "claim": "فید، استوری، اکسپلور، ریلز و جست‌وجو هر کدام سامانهٔ رتبه‌بندیِ خودشان را دارند؛ یک قاعده برای همه صادق نیست.",
     "note": "پس برنامه باید ترکیبی از قالب‌ها باشد، نه فقط یک قالب."},
    {"key": "signals", "title": "زمانِ تماشا، لایک و «ارسال» برای دوستان", "confidence": "reported", "sources": [SRC_SMT_2025],
     "claim": "طبقِ گفتهٔ مدیرِ اینستاگرام (ژانویهٔ ۲۰۲۵) سه نشانهٔ مهم: میانگینِ زمانِ تماشا، لایک به‌نسبتِ دسترسی و ارسال (DM) به‌نسبتِ دسترسی؛ ارسال بیشتر به دیده‌شدن نزدِ غیرِ دنبال‌کنندگان کمک می‌کند.",
     "note": "نسبتِ وزنِ این‌ها را اینستاگرام اعلام نکرده؛ عددهای «ارسال ۳ تا ۵ برابرِ لایک» در منبعِ رسمی نیست و اینجا نیامده."},
    {"key": "hook", "title": "ثانیه‌های اولِ ویدیو", "confidence": "inference", "sources": [SRC_SMT_2025],
     "claim": "چون زمانِ تماشا نشانهٔ اصلی است، شروعی که بیننده را نگه دارد (پرسش، عدد، نتیجه) به‌صرفه‌تر از معرفیِ طولانی است.",
     "note": "این استنباطِ ماست از «زمانِ تماشا مهم است»؛ اینستاگرام عددِ «سه ثانیه» را رسماً اعلام نکرده."},
    {"key": "original", "title": "محتوای اصیل", "confidence": "official", "sources": [SRC_ORIGINAL],
     "claim": "اینستاگرام (اردیبهشتِ ۱۴۰۳ / آوریلِ ۲۰۲۴) اعلام کرد محتوای اصیل را بیشتر پیشنهاد می‌دهد و حساب‌های بازنشرکننده را کمتر.",
     "note": "محتوای ساخته‌شده از کالا و واقعیت‌های خودِ فروشگاه اصیل است؛ ریپستِ بدونِ افزودنِ چیزی نه."},
    {"key": "keywords", "title": "کلیدواژه در کپشن", "confidence": "reported", "sources": [SRC_HASHTAG],
     "claim": "طبقِ گزارش‌ها از گفته‌های مدیرِ اینستاگرام، جست‌وجوی اینستاگرام از کلمه‌های کپشن می‌خواند و کلیدواژهٔ مرتبط از انبوهِ هشتگ مهم‌تر است.",
     "note": "دست‌دوم است و تاریخش دقیق نیست؛ پس فقط پیشنهادِ «واژهٔ کلیدیِ حوزه در همان جملهٔ اول» می‌کنیم."},
    {"key": "hashtags", "title": "هشتگِ کم و مرتبط", "confidence": "reported", "sources": [SRC_HASHTAG],
     "claim": "گزارش‌ها می‌گویند هشتگ اهرمِ اصلیِ دسترسی نیست؛ چند هشتگِ مرتبط کافی است.",
     "note": "سقفِ رسمیِ «۵ هشتگ» را در منبعِ تأییدشده نیافتیم و ادعا نمی‌کنیم؛ بازهٔ هشتگ را خودِ هویتِ کانال تعیین می‌کند."},
    {"key": "reels_length", "title": "طولِ ریلز", "confidence": "reported", "sources": [SRC_REELS3],
     "claim": "اینستاگرام در ژانویهٔ ۲۰۲۵ اعلام کرد ریلزهای تا ۳ دقیقه هم برای پیشنهاد به غیرِ دنبال‌کنندگان واجد شرایطند (در شروع، آمریکا) — به نقلِ رسانه از اعلامِ رسمی.",
     "note": "اجازهٔ ۳ دقیقه یعنی «ممکن است»؛ نه اینکه بلندتر بهتر است. برای فروشگاه معمولاً کوتاهِ بی‌حاشیه به نگه‌داشتنِ بیننده نزدیک‌تر است (مشاهده، نه قاعده)."},
    {"key": "consistency", "title": "ثباتِ حوزه و ریتم", "confidence": "reported", "sources": [SRC_FREQ, SRC_BUFFER, SRC_RANKING],
     "claim": "مدیرِ اینستاگرام گفته یک عددِ درست برای همه نیست و ثبات از حجم مهم‌تر است؛ مطالعهٔ Buffer هم رابطهٔ مثبتِ مشاهده‌ای میانِ تعدادِ پست و رشد دید. «ranking explained» هم می‌گوید پیشنهادها بر پایهٔ علاقه‌های بیننده است، پس حوزهٔ پایدار به سیستم کمک می‌کند بداند محتوا را به چه کسی نشان دهد.",
     "note": "همبستگی علت نیست و «ساعتِ طلایی/عددِ طلایی» اعلام‌شده‌ای وجود ندارد؛ ریتم را خودِ مالک در هویت تعیین می‌کند و ما فقط ثباتش را می‌سنجیم."},
]

HOOK_WORDS = ("چرا", "چطور", "چگونه", "ببین", "بدون", "اشتباه", "راز", "نکته", "فقط", "اگر", "آیا", "باورتان", "قبل از", "هرگز", "همین حالا")
SAVE_SHARE_WORDS = ("ذخیره", "بفرست", "بفرستید", "برای دوست", "به اشتراک", "تگ کن", "تگ کنید", "ارسال کن", "ارسال کنید", "شیر کن")
FEED_KINDS = {"post", "carousel", "line_post"}
REEL_KINDS = {"reel", "line_reel"}


def _first_sentence(text: str) -> str:
    """اولین جمله/خطِ متن (بدونِ هشتگ)."""
    body = textutil.body_without_hashtags(text).strip()
    return re.split(r"(?<=[.!؟?۔])\s+|\n", body, maxsplit=1)[0] if body else ""


def hook_ok(text: str) -> bool:
    """آیا جملهٔ اول «قلاب» دارد: پرسش، عدد یا واژهٔ قلاب‌دار، و بلندتر از ۱۸ واژه نیست؟"""
    first = _first_sentence(text)
    if not first:
        return False
    words = first.split()
    if len(words) > 18:
        return False
    return "؟" in first or "?" in first or bool(re.search(r"[0-9۰-۹]", first)) or any(w in first for w in HOOK_WORDS)


def _items(plan) -> list:
    """کارهای برنامه که تصمیمِ «رد» ندارند."""
    return [i for i in plan.items.all() if i.decision != "skipped"] if plan is not None else []


def _date(item):
    """تاریخِ کار از meta.date (ISO) یا None."""
    try:
        return dt.date.fromisoformat((item.meta or {}).get("date") or "")
    except ValueError:
        return None


def evaluate(store, ctx, plan=None) -> list[dict]:
    """اصول را روی برنامهٔ بازاریابی می‌سنجد ⇒ فهرستِ {key، title، status، summary، detail، measured، confidence، confidence_label، sources، claim، note}.

    status: pass | warn | info | na. `plan` (یک `MarketingPlan`) نداشته باشد، آخرین برنامهٔ فروشگاه برداشته می‌شود؛ بدونِ برنامه ⇒ `na`.
    """
    if plan is None:
        try:
            from apps.mktplan.models import MarketingPlan

            plan = MarketingPlan.objects.filter(store=store).order_by("-created_at").first()
        except Exception:  # noqa: BLE001
            plan = None
    items = _items(plan)
    pol = ctx.caption_policy() if ctx is not None else {"hashtag_min": 3, "hashtag_max": 5}
    out = []
    for p in PRINCIPLES:
        row = {k: p[k] for k in ("key", "title", "claim", "note", "confidence", "sources")}
        row["confidence_label"] = CONFIDENCE_FA[p["confidence"]]
        row["status"], row["summary"], row["measured"] = _check(p["key"], items, ctx, pol)
        row["summary"] = textutil.fa_text(row["summary"])          # «۵۴٪ از …» مثلِ بقیهٔ پنل (نه 54٪)
        out.append(row)
    return out


def _check(key: str, items: list, ctx, pol: dict) -> tuple[str, str, dict]:
    """بررسیِ یک اصل روی کارهای برنامه ⇒ (status، خلاصهٔ فارسی، اعدادِ اندازه‌گیری‌شده)."""
    if not items:
        return "na", "برنامه‌ای ساخته نشده؛ بعد از ساختنِ برنامهٔ بازاریابی این بررسی کار می‌کند.", {}
    kinds = {}
    for i in items:
        kinds[i.kind] = kinds.get(i.kind, 0) + 1
    caption_items = [i for i in items if i.kind in FEED_KINDS | REEL_KINDS | {"story"} and (i.draft or "").strip()]
    if key == "surfaces":
        have = [k for k, ks in (("ریلز", REEL_KINDS), ("پست/کاروسل", FEED_KINDS), ("استوری", {"story"})) if any(x in ks for x in kinds)]
        ok = len(have) >= 3
        return ("pass" if ok else "warn"), ("برنامه هر سه قالبِ اصلی را دارد: " + "، ".join(have) + "." if ok else "فقط این قالب‌ها در برنامه‌اند: " + ("، ".join(have) or "—") + "؛ قالبِ دیگر را هم اضافه کنید."), {"kinds": have}
    if key == "signals":
        cands = [i for i in caption_items]
        if not cands:
            return "na", "هنوز متنی برای بررسی نیست.", {}
        with_cta = [i for i in cands if any(w in (i.draft or "") for w in SAVE_SHARE_WORDS)]
        share = round(100.0 * len(with_cta) / len(cands))
        return ("pass" if share >= 25 else "warn"), (f"{share}٪ از متن‌ها مخاطب را به ذخیره یا فرستادن برای دوست دعوت می‌کنند." + ("" if share >= 25 else " دست‌کم یک‌چهارم را با این فراخوان بنویسید.")), {"cta_share": share}
    if key == "hook":
        scripts = [i for i in items if i.kind in REEL_KINDS | {"voiceover", "story"} and (i.draft or "").strip()]
        if not scripts:
            return "na", "ریلز/استوری/گوینده‌ای با متن در برنامه نیست.", {}
        good = [i for i in scripts if hook_ok(i.draft)]
        share = round(100.0 * len(good) / len(scripts))
        return ("pass" if share >= 60 else "warn"), (f"{share}٪ از ریلز/استوری‌ها جملهٔ اولِ قلاب‌دار دارند (پرسش، عدد یا واژهٔ قلاب‌دار، حداکثر ۱۸ واژه)." + ("" if share >= 60 else " جملهٔ اول را کوتاه و پرسشی/عددی کنید.")), {"hook_share": share}
    if key == "original":
        repost = [i for i in items if re.search(r"ریپست|repost|بازنشر|ری‌پست", i.draft or "", re.I)]
        return ("warn" if repost else "pass"), (f"{len(repost)} کار بازنشرِ محتوای دیگران را پیشنهاد می‌دهد؛ اصیل‌شان کنید." if repost else "همهٔ متن‌ها از واقعیت‌های خودِ فروشگاه ساخته شده‌اند و بازنشر ندارند."), {"reposts": len(repost)}
    if key == "keywords":
        vocab = ctx.vocab() if ctx is not None else set()
        cands = [i for i in caption_items if i.kind in FEED_KINDS | REEL_KINDS]
        if not vocab or not cands:
            return "na", "برای این بررسی هم هویتِ کانال (واژه‌های کلیدی) و هم متنِ پست/ریلز لازم است.", {}
        good = [i for i in cands if textutil.overlap(textutil.tokens(_first_sentence(i.draft) + " " + textutil.body_without_hashtags(i.draft)[:125]), vocab)]
        share = round(100.0 * len(good) / len(cands))
        return ("pass" if share >= 70 else "warn"), (f"{share}٪ از کپشن‌ها در ۱۲۵ نویسهٔ اول واژه‌ای از حوزهٔ کانال دارند." + ("" if share >= 70 else " واژهٔ کلیدیِ حوزه را زودتر بیاورید.")), {"keyword_share": share}
    if key == "hashtags":
        cands = [i for i in caption_items if i.kind in FEED_KINDS | REEL_KINDS]
        if not cands:
            return "na", "هنوز کپشنی برای بررسی نیست.", {}
        counts = [len(textutil.hashtags_in(i.draft)) for i in cands]
        bad = [c for c in counts if c > pol["hashtag_max"] or c < pol["hashtag_min"]]
        return ("pass" if not bad else "warn"), (f"همهٔ کپشن‌ها در بازهٔ {pol['hashtag_min']}–{pol['hashtag_max']} هشتگِ هویتِ کانال‌اند." if not bad else f"{len(bad)} کپشن بیرون از بازهٔ {pol['hashtag_min']}–{pol['hashtag_max']} هشتگ است."), {"counts": counts[:30]}
    if key == "reels_length":
        from services.audio import narration

        reels = [i for i in items if i.kind in REEL_KINDS and (i.draft or "").strip()]
        if not reels:
            return "na", "ریلزِ دارای متن در برنامه نیست.", {}
        secs = [narration.estimate_seconds(i.draft) for i in reels]
        over = [s for s in secs if s > 180]
        return ("warn" if over else "pass"), (f"{len(over)} ریلز از ۳ دقیقه بلندتر برآورد شده." if over else f"طولِ برآوردیِ ریلزها {min(secs):.0f} تا {max(secs):.0f} ثانیه است؛ همه در بازهٔ مجاز."), {"seconds": [round(s) for s in secs[:20]]}
    if key == "consistency":
        return _consistency(items, ctx)
    return "info", "", {}


def _consistency(items: list, ctx) -> tuple[str, str, dict]:
    """ثباتِ ریتم (پست/ریلز/استوری در هفته نسبت به هویت) و بیشینهٔ فاصلهٔ بین دو انتشار."""
    dated = [(d, i) for i in items if i.kind in FEED_KINDS | REEL_KINDS | {"story"} and (d := _date(i))]
    if not dated:
        return "na", "تاریخِ انتشارِ کارها در برنامه نیست.", {}
    first, last = min(d for d, _ in dated), max(d for d, _ in dated)
    weeks = max(1.0, ((last - first).days + 1) / 7.0)
    per = lambda ks: round(sum(1 for _, i in dated if i.kind in ks) / weeks, 1)  # noqa: E731
    measured = {"posts_per_week": per(FEED_KINDS), "reels_per_week": per(REEL_KINDS), "stories_per_week": per({"story"})}
    days = sorted({d for d, i in dated if i.kind in FEED_KINDS | REEL_KINDS})
    gap = max((b - a).days for a, b in zip(days, days[1:])) if len(days) >= 2 else 0
    measured["max_gap_days"] = gap
    notes = []
    status = "pass"
    if ctx is not None:
        r = ctx.data["rhythm"]
        for label, want, got in (("پست", r["posts_per_week"], measured["posts_per_week"]), ("ریلز", r["reels_per_week"], measured["reels_per_week"])):
            if want and got < want * 0.6:
                status = "warn"
                notes.append(f"{label}: برنامه {got} در هفته است ولی هویتِ کانال {want} می‌خواهد.")
    if gap > 4:
        status = "warn"
        notes.append(f"بیشترین فاصله بینِ دو پست/ریلز {gap} روز است؛ ریتمِ منظم بهتر است.")
    return status, (" ".join(notes) if notes else f"ریتمِ برنامه با هویتِ کانال می‌خواند: {measured['posts_per_week']} پست و {measured['reels_per_week']} ریلز در هفته، بیشینهٔ فاصله {gap} روز."), measured


def summary(results: list[dict]) -> dict:
    """جمع‌بندی: تعدادِ هر وضعیت و درصدِ اصولِ سنجیده‌شده‌ای که می‌خوانند."""
    judged = [r for r in results if r["status"] in ("pass", "warn")]
    passed = sum(1 for r in judged if r["status"] == "pass")
    return {"pass": passed, "warn": len(judged) - passed, "na": sum(1 for r in results if r["status"] == "na"),
            "percent": round(100.0 * passed / len(judged)) if judged else None}
