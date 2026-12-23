"""ویزاردِ پر کردنِ هویت: از داده‌های موجودِ فروشگاه (ورودِ سایت، صفحهٔ برند، شخصیتِ گفتار، محصول‌ها و کپشن‌های گذشته) یک
«پیش‌نویسِ پیشنهادی» می‌سازد؛ هیچ‌چیز ذخیره نمی‌شود — کاربر مرور، ویرایش و تأیید می‌کند (`propose`).

Principles:

* **Evidence, not invention.** Every proposed field carries the list of sources it came from («از توضیحِ فروشگاه»، «۱۲ کپشنِ گذشته»…)
  and a confidence (high / medium / low). A field with no evidence stays empty — the wizard never guesses a goal or an audience.
* **Statistics over models.** The proposal is computed from counts (most frequent product words, hashtags, emoji per caption,
  caption length percentiles), so it is reproducible, testable and needs no node or network.
* **The user confirms.** `propose` is read-only; saving goes through `service.save_version(..., source="wizard")` after the user
  edits the draft, which is also what makes the history show «ساخته با ویزارد».
"""
from __future__ import annotations

import re
from collections import Counter

from . import schema, textutil

#: واژه‌های کلی که «موضوعِ کانال» نیستند
GENERIC = frozenset("""محصول محصولات فروشگاه کالا خرید قیمت ارسال رایگان سفارش جدید تازه بهترین ویژه مدل رنگ سایز نو اصل کیفیت عالی
ست عدد بسته تومان ریال همه انواع""".split())


def _pct(values: list[int], q: float) -> int:
    """صدکِ q (۰..۱) از فهرستِ عددها."""
    if not values:
        return 0
    s = sorted(values)
    return s[min(len(s) - 1, int(q * (len(s) - 1)))]


def _top_words(texts: list[str], n: int = 12, min_count: int = 2) -> list[str]:
    """پرتکرارترین واژه‌های محتوایی (بدونِ بی‌اطلاع/کلی) در فهرستِ متن‌ها."""
    c: Counter = Counter()
    for t in texts:
        for w in set(textutil.tokens(t)):
            if w not in GENERIC and len(w) >= 3 and not w.isdigit():
                c[w] += 1
    return [w for w, k in c.most_common(n * 2) if k >= min_count][:n]


def _from_store(store, data: dict, ev: dict) -> None:
    """از خودِ فروشگاه و پروفایلِ آن: توضیح، نوعِ کسب‌وکار، مخاطب، رنگ‌ها، لحن."""
    desc = (getattr(store, "description", "") or "").strip()
    if getattr(store, "business_type", ""):
        data["niche"]["topic"] = store.business_type.strip()[:120]
        ev["niche.topic"] = ["نوعِ کسب‌وکارِ فروشگاه"]
    if desc:
        data["niche"]["summary"] = desc[:400]
        ev["niche.summary"] = ["توضیحِ فروشگاه"]
    if getattr(store, "target_audience", ""):
        data["audience"]["summary"] = store.target_audience.strip()[:400]
        ev["audience.summary"] = ["مخاطبِ هدفِ ثبت‌شدهٔ فروشگاه"]
    colors = getattr(store, "colors", None) or {}
    vals = [v for v in (colors.values() if isinstance(colors, dict) else colors) if isinstance(v, str)]
    prof = getattr(store, "profile", None)
    if prof is not None:
        vp = prof.visual_preferences or {}
        vals += [v for v in (vp.get("palette") or []) if isinstance(v, str)]
        if vp.get("font"):
            data["visual"]["fonts"] = [str(vp["font"])[:60]]
            ev["visual.fonts"] = ["ترجیح‌های دیداریِ پروفایلِ برند"]
        if vp.get("style"):
            data["visual"]["filter"] = str(vp["style"])[:80]
            ev["visual.filter"] = ["ترجیح‌های دیداریِ پروفایلِ برند"]
        avoid = [str(a) for a in (vp.get("avoid") or []) if a]
        for a in avoid[:6]:
            data["never"].append({"text": a, "words": [a] if len(a.split()) <= 3 else []})
        if avoid:
            ev["never"] = ["«پرهیز»های پروفایلِ برند"]
        tone_text = " ".join([prof.tone or "", prof.brand_voice or "", prof.content_style or ""])
        form, key = tone_from_text(tone_text)
        if form:
            data["voice"]["formality"] = form
        if key:
            data["voice"]["tone"] = key
        if data["voice"]["tone"]:
            ev["voice.tone"] = ["لحن و صدای برندِ ثبت‌شده در پروفایل"]
        try:
            saved = prof.voice_profile or {}
            if saved.get("tone"):
                data["voice"]["tone"], data["voice"]["intensity"] = saved["tone"], saved.get("tone_intensity") or "medium"
                ev["voice.tone"] = ["لحنِ پیش‌فرضِ تنظیماتِ صدا"]
        except Exception:  # noqa: BLE001
            pass
    hexes = []
    for v in vals:
        m = re.match(r"^#?([0-9a-fA-F]{6})$", v.strip())
        if m and "#" + m.group(1).upper() not in hexes:
            hexes.append("#" + m.group(1).upper())
    if hexes:
        data["visual"]["colors"] = hexes[:6]
        ev["visual.colors"] = ["رنگ‌های فروشگاه / پروفایلِ برند"]


#: واژه‌های متنِ «لحن/صدای برند» ⇒ (سطحِ زبان یا None، کلیدِ لحن)؛ به همین ترتیب سنجیده می‌شود و اولین مورد برنده است (۱۲/۲۰)
TONE_WORDS = (
    (r"رسمی|جدی(?!د)|اداری|سازمانی", "formal", "serious_formal"),
    (r"خودمانی", "casual", "warm_friendly"),
    (r"صمیمی|دوستانه|گرم|مهربان", "friendly", "warm_friendly"),
    (r"هیجان|پرهیجان", None, "excited"),
    (r"پرشور|تبلیغاتی|فروش\s*ویژه|حراج", None, "promo_hype"),
    (r"شاد|پرانرژی|جوان|سرزنده|بانشاط|نشاط|سرگرم|بامزه|شوخ|طنز", None, "cheerful_energetic"),
    (r"قصه|داستان|روایت", None, "storyteller"),
    (r"همدل|دلسوز|غمگین", None, "empathetic_sad"),
    (r"آرام|مطمئن|اطمینان|ساده|مستقیم|فنی|دقیق|تخصصی|علمی|بی\u200c?سند|بی‌ادعا", None, "calm_assured"),
)


#: حرفِ فارسی/لاتین: واژهٔ لحن باید سرِ واژه بیاید («گرم» در «سرگرم‌کننده» و «رسمی» در «غیررسمی» نه)؛ فقط پیشوندهای «پر» و «با» پذیرفته است
_NOT_IN_WORD = r"(?<![A-Za-z\u0621-\u06cc])"
#: لحنی که با نفی آمده: «غیررسمی»، «غیر رسمی»، «نه جدی»، «نه چندان رسمی»، «بدونِ هیجان»
_NEG_BEFORE = _NOT_IN_WORD + r"(?:غیر|نه|بدونِ?|بی|نا)[\s\u200c]*(?:(?:چندان|خیلی|زیاد|لزوماً?|آن‌?قدر)\s+)?"
#: نفیِ پس از واژه: «رسمی نیست»، «جدی نباشد»
_NEG_AFTER = r"[\u200c\u0621-\u06cc]*\s+(?:نیست|نیستیم|نباش|نمی)[\u200c\u0621-\u06cc]*"


def _drop_negated(text: str) -> tuple[str, set[str]]:
    """لحن‌های نفی‌شده را از متن برمی‌دارد ⇒ (متنِ باقی‌مانده، کلیدِ لحن‌های نفی‌شده). ورودی: متنِ آزاد؛ اثرِ جانبی ندارد."""
    negated: set[str] = set()
    for pattern, _form, key in TONE_WORDS:
        rx = re.compile(f"{_NEG_BEFORE}(?:{pattern})[\\u200c\\u0621-\\u06cc]*|{_NOT_IN_WORD}(?:{pattern}){_NEG_AFTER}")
        text, n = rx.subn(" ", text)
        if n:
            negated.add(key)
    return text, negated


def tone_from_text(text: str) -> tuple[str | None, str]:
    """متنِ آزادِ «لحنِ برند» (پروفایل) ⇒ (سطحِ زبان یا None، کلیدِ لحن یا '').

    ورودی: متنِ فارسی (مثلاً «ساده، مستقیم و فنی»). خروجی: اولین تطبیق در `TONE_WORDS`؛ بی‌تطبیق ⇒ (None، ''). اثرِ جانبی ندارد.
    ۱۲/۲۲: واژه باید سرِ واژه باشد و لحنِ نفی‌شده شمرده نمی‌شود؛ «غیررسمی» ⇒ زبانِ خودمانی، «نه جدی/نه رسمی» بی‌هیچ لحنِ دیگر ⇒ دوستانه.
    """
    raw = str(text or "")
    rest, negated = _drop_negated(raw)
    informal = bool(re.search(r"غیر[\s\u200c]*رسمی", raw))
    for pattern, form, key in TONE_WORDS:
        if re.search(f"{_NOT_IN_WORD}(?:پر|با)?(?:{pattern})", rest):
            return ("casual" if informal and form != "formal" else form), key
    if "serious_formal" in negated:
        return ("casual" if informal else "friendly"), "warm_friendly"
    return None, ""


def _tone_from_goal(data: dict, ev: dict) -> None:
    """اگر هیچ منبعی لحن نداد ولی هدفِ کانال معلوم است، لحنِ مناسبِ هدف (`services.audio.tone.GOAL_TONE`) پیشنهاد می‌شود.

    ورودی/خروجی: data و ev (درجا تغییر می‌کنند). شاهد «حدس» علامت می‌خورد تا کاربر ببیند و تأیید کند.
    """
    if data["voice"]["tone"] or not data["goal"]["primary"]:
        return
    from services.audio import tone as tone_mod

    key = tone_mod.GOAL_TONE.get(data["goal"]["primary"])
    if key:
        data["voice"]["tone"] = key
        ev["voice.tone"] = ["مناسبِ هدفِ کانال — حدس است؛ لطفاً تأیید کنید"]


def _from_persona(store, data: dict, ev: dict) -> None:
    """از «شخصیتِ گفتارِ برند» (صفحهٔ برند): واژه‌های بگو/نگو، سیاستِ شکلک، لحن، مخاطب."""
    try:
        from apps.brandchar import persona_store
    except Exception:  # noqa: BLE001
        return
    row = persona_store.get(store)
    if row is None or not row.data:
        return
    d = row.data
    if d.get("audience") and not data["audience"]["summary"]:
        data["audience"]["summary"] = str(d["audience"])[:400]
        ev["audience.summary"] = ["شخصیتِ گفتارِ برند"]
    dont = [str(w) for w in (d.get("dont_words") or []) if w]
    for w in dont[:10]:
        if not any(r["text"] == w for r in data["never"]):
            data["never"].append({"text": f"نگو: {w}", "words": [w]})
    if dont:
        ev["never"] = sorted(set(ev.get("never", []) + ["واژه‌های «نگو»ی شخصیتِ گفتار"]))
    do = [str(w) for w in (d.get("do_words") or []) if w]
    if do:
        data["niche"]["keywords"] = list(dict.fromkeys(data["niche"]["keywords"] + do))[:20]
        ev["niche.keywords"] = sorted(set(ev.get("niche.keywords", []) + ["واژه‌های «بگو»ی شخصیتِ گفتار"]))
    emoji = {"none": "none", "rare": "light", "moderate": "moderate", "lots": "heavy"}.get(str(d.get("emoji") or ""))
    if emoji:
        data["visual"]["caption"]["emoji"] = emoji
        ev["visual.caption.emoji"] = ["سیاستِ شکلکِ شخصیتِ گفتار"]
    tone = d.get("tone") if isinstance(d.get("tone"), dict) else {}
    if tone.get("formality") is not None:
        try:
            f = float(tone["formality"])
            data["voice"]["formality"] = "formal" if f >= 66 else "casual" if f <= 33 else "friendly"
            ev["voice.formality"] = ["لحنِ شخصیتِ گفتار"]
        except (TypeError, ValueError):
            pass


def _from_products(store, data: dict, ev: dict) -> None:
    """از دسته‌ها و نامِ محصول‌ها: واژه‌های کلیدی و ستون‌های پیشنهادی (محصول، آموزش، پشتِ صحنه)."""
    try:
        cats = list(store.categories.values_list("name", flat=True)[:30])
        names = list(store.products.values_list("name", flat=True)[:200])
        briefs = list(store.products.values_list("short_description", flat=True)[:100])
    except Exception:  # noqa: BLE001
        return
    words = _top_words(cats + names + briefs, n=12)
    if cats:
        words = list(dict.fromkeys([textutil.normalize(c).strip() for c in cats[:8] if len(c) >= 3] + words))
    if words:
        data["niche"]["keywords"] = list(dict.fromkeys(data["niche"]["keywords"] + words))[:20]
        ev["niche.keywords"] = sorted(set(ev.get("niche.keywords", []) + [f"{len(names)} محصول و {len(cats)} دستهٔ فروشگاه"]))
    if cats and not data["niche"]["topic"]:
        data["niche"]["topic"] = " و ".join(cats[:3])[:120]
        ev["niche.topic"] = ["دسته‌های فروشگاه"]


def _from_captions(store, data: dict, ev: dict) -> int:
    """از کپشن‌های گذشته: طولِ معمول، شکلکِ معمول، هشتگ‌های پرتکرار/برند. ⇒ تعدادِ کپشنِ استفاده‌شده."""
    try:
        from apps.content.models import Caption

        rows = list(Caption.objects.filter(store=store).order_by("-created_at")[:60])
    except Exception:  # noqa: BLE001
        return 0
    texts = [(r.medium_text or r.long_text or r.short_text or "").strip() for r in rows]
    texts = [t for t in texts if t]
    if len(texts) < 3:
        return len(texts)
    lengths = [len(textutil.body_without_hashtags(t)) for t in texts]
    med = _pct(lengths, 0.5)
    data["visual"]["caption"]["length"] = "short" if med <= 220 else "long" if med > 700 else "medium"
    ev["visual.caption.length"] = [f"میانهٔ طولِ {len(texts)} کپشنِ گذشته: {med} نویسه"]
    emo = [textutil.count_emoji(t) for t in texts]
    p80 = _pct(emo, 0.8)
    data["visual"]["caption"]["emoji"] = "none" if p80 == 0 else "light" if p80 <= 3 else "moderate" if p80 <= 6 else "heavy"
    ev["visual.caption.emoji"] = [f"شکلکِ {len(texts)} کپشنِ گذشته (صدکِ ۸۰: {p80})"]
    tag_lists = []
    for r, t in zip(rows, texts):
        tags = [str(x).lstrip("#") for x in (r.hashtags or [])] or textutil.hashtags_in(t)
        tag_lists.append(tags)
    counts = [len(x) for x in tag_lists if x]
    if counts:
        data["visual"]["caption"]["hashtag_min"], data["visual"]["caption"]["hashtag_max"] = max(0, _pct(counts, 0.2)), max(1, _pct(counts, 0.8))
        ev["visual.caption.hashtag_min"] = [f"تعدادِ هشتگِ {len(counts)} کپشنِ گذشته"]
    freq = Counter(t for tags in tag_lists for t in dict.fromkeys(tags))          # ترتیبِ دیدن حفظ می‌شود تا نتیجه قطعی باشد
    common = [t for t, k in freq.most_common(5) if k >= max(3, len(texts) // 3)]
    if common:
        # هشتگِ برند: اولویت با پرتکرارهایی که نامِ فروشگاه/برند در آن‌هاست؛ وگرنه پرتکرارترین (در تساوی، اولینی که دیده شد)
        names = set(textutil.tokens(f"{getattr(store, 'name', '')} {getattr(store, 'brand_name_fa', '')}"))
        pick = next((t for t in common if textutil.overlap(textutil.tokens(t.replace("_", " ")), names)), common[0])
        data["visual"]["caption"]["branded_hashtag"] = pick
        ev["visual.caption.branded_hashtag"] = [f"پرتکرارترین هشتگ در {freq[pick]} کپشن"]
    kw = _top_words(texts, n=10, min_count=max(2, len(texts) // 5))
    if kw:
        data["niche"]["keywords"] = list(dict.fromkeys(data["niche"]["keywords"] + kw))[:24]
        ev["niche.keywords"] = sorted(set(ev.get("niche.keywords", []) + [f"واژه‌های پرتکرارِ {len(texts)} کپشنِ گذشته"]))
    return len(texts)


def _from_plan(store, data: dict, ev: dict) -> None:
    """از برنامهٔ بازاریابیِ موجود: ریتمِ هفتگی (پست/ریلز/استوری) و ستون‌های محتوا از meta.pillar."""
    try:
        from apps.mktplan.models import MarketingPlan
        from apps.mktplan import planner

        plan = MarketingPlan.objects.filter(store=store).order_by("-created_at").first()
        if plan is None:
            return
        items = list(plan.items.exclude(decision="skipped"))
    except Exception:  # noqa: BLE001
        return
    weeks = max(1.0, plan.days / 7.0)
    per = lambda ks: int(round(sum(1 for i in items if i.kind in ks) / weeks))  # noqa: E731
    data["rhythm"]["posts_per_week"] = per({"post", "carousel", "line_post"})
    data["rhythm"]["reels_per_week"] = per({"reel", "line_reel"})
    data["rhythm"]["stories_per_week"] = per({"story"})
    ev["rhythm.posts_per_week"] = [f"برنامهٔ بازاریابیِ «{plan.name}»"]
    counts = Counter((i.meta or {}).get("pillar") for i in items if (i.meta or {}).get("pillar"))
    total = sum(counts.values())
    if total and not data["pillars"]:
        for key, k in counts.most_common(6):
            label = ""
            try:
                label = re.sub(r"\[.*?\]|\{.*?\}", "", planner.PILLARS[key][0]).strip(" :،—")
            except Exception:  # noqa: BLE001
                label = str(key)
            data["pillars"].append({"key": re.sub(r"[^a-z0-9_]", "_", str(key).lower()), "label": label[:60] or str(key), "share": int(round(100.0 * k / total)),
                                    "keywords": [], "tone": "", "kinds": [], "note": ""})
        ev["pillars"] = [f"ستون‌های برنامهٔ بازاریابی ({total} کار)"]


def _guess_goal(store, data: dict, ev: dict) -> None:
    """هدفِ پیشنهادی از «هدفِ برنامهٔ بازاریابی» یا کلمه‌های توضیحِ فروشگاه؛ بی‌نشانه ⇒ خالی."""
    text = ""
    try:
        from apps.mktplan.models import MarketingPlan

        plan = MarketingPlan.objects.filter(store=store).order_by("-created_at").first()
        text = (plan.goal if plan else "") or ""
    except Exception:  # noqa: BLE001
        pass
    text += " " + (getattr(store, "description", "") or "")
    rules = (("sales", r"فروش|خرید|سفارش"), ("leads", r"مشتری‌یاب|سرنخ|لید|مشاوره"), ("education", r"آموزش|یاد بگیر"), ("awareness", r"آگاهی|شناخت|برند"))
    for goal, pattern in rules:
        if re.search(pattern, text):
            data["goal"]["primary"] = goal
            ev["goal.primary"] = ["واژه‌های هدفِ برنامه/توضیحِ فروشگاه — حدس است؛ لطفاً تأیید کنید"]
            return


def propose(store) -> dict:
    """پیش‌نویسِ پیشنهادیِ هویت برای `store` ⇒ {data، errors، notes، evidence، confidence، sources، empty}.

    هیچ‌چیز نوشته نمی‌شود. evidence: {مسیرِ فیلد: [منبع‌ها]}؛ confidence: {مسیر: high|medium|low} (تعدادِ منبع‌ها/نمونه‌ها)؛
    sources: چه چیزهایی خوانده شد و چند مورد داشت؛ empty=True یعنی هیچ دادهٔ قابلِ‌استفاده‌ای نبود و کاربر باید خودش بنویسد.
    """
    data = schema.blank()
    ev: dict[str, list[str]] = {}
    _from_store(store, data, ev)
    _from_persona(store, data, ev)
    _from_products(store, data, ev)
    n_captions = _from_captions(store, data, ev)
    _from_plan(store, data, ev)
    _guess_goal(store, data, ev)
    _tone_from_goal(data, ev)
    cleaned, errors, notes = schema.clean(data)
    conf = {}
    for path, srcs in ev.items():
        conf[path] = "high" if len(srcs) >= 2 or any("کپشن" in s or "محصول" in s for s in srcs) and not any("حدس" in s for s in srcs) else "low" if any("حدس" in s for s in srcs) else "medium"
    sources = []
    try:
        sources.append({"label": "فروشگاه و پروفایلِ برند", "count": 1})
        sources.append({"label": "محصول‌ها", "count": store.products.count()})
    except Exception:  # noqa: BLE001
        pass
    sources.append({"label": "کپشن‌های گذشته", "count": n_captions})
    try:
        from apps.site_import.models import SiteImport

        sources.append({"label": "ورودِ سایت", "count": SiteImport.objects.filter(store=store).count()})
    except Exception:  # noqa: BLE001
        pass
    ev = {path: [textutil.fa_text(s) for s in srcs] for path, srcs in ev.items()}      # شاهدها برای نمایش با رقمِ فارسی
    return {"data": cleaned, "errors": errors, "notes": notes, "evidence": ev, "confidence": conf, "sources": sources, "empty": not ev}
