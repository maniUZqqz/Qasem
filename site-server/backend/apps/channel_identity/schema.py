"""شکلِ دادهٔ «هویتِ کانال»: هدف، حوزه، مخاطب، ستون‌های محتوایی، سبکِ دیداری و کپشن، لحنِ صدا، ریتمِ انتشار و «هرگز نکن»
(`blank`، `clean`، `GOALS`، `options`)؛ همهٔ ورودی‌ها اینجا اعتبارسنجی و به شکلِ ثابت درمی‌آیند.

The profile is a plain JSON document (one per store and channel, versioned in `models.ChannelIdentityVersion`).
`clean()` is the only door in: it accepts anything a form or an API client might send, drops what it does not know,
clamps numbers, de-duplicates lists and returns the canonical dict plus a list of Persian *problems* that must be
fixed (`errors`) and softer *notes* (`warnings`, e.g. «سهمِ ستون‌ها ۱۰۰ نمی‌شود»). Nothing here talks to the database.
"""
from __future__ import annotations

import copy
import re

#: هدفِ کانال (کلید ⇒ برچسبِ فارسی)
GOALS = {"sales": "فروش", "awareness": "آگاهی از برند", "leads": "جذبِ سرنخ", "education": "آموزش", "entertainment": "سرگرمی",
         "community": "ساختنِ جامعه و وفاداری"}
#: طولِ کپشن (کلید ⇒ (برچسب، حداقل، حداکثرِ نویسه))
CAPTION_LENGTHS = {"short": ("کوتاه", 0, 220), "medium": ("متوسط", 60, 700), "long": ("بلند", 300, 2200)}
#: سیاستِ شکلک (کلید ⇒ (برچسب، سقفِ تعدادِ شکلک))
EMOJI_POLICY = {"none": ("بدونِ شکلک", 0), "light": ("کم", 3), "moderate": ("متوسط", 6), "heavy": ("زیاد", 12)}
FORMALITY = {"formal": "رسمی", "friendly": "دوستانه", "casual": "خودمانی"}
CHANNELS = {"instagram": "اینستاگرام"}
LOOKS = {"": "—", "clean": "تمیز و مینیمال", "warm": "گرم و صمیمی", "bold": "پررنگ و جسور", "luxury": "لوکس و آرام", "playful": "بازیگوش و رنگی",
         "natural": "طبیعی و بی‌فیلتر", "dark": "تیره و سینمایی"}
FRAMING = {"": "—", "closeup": "نزدیک (جزئیات)", "product": "محصول‌محور", "lifestyle": "سبکِ زندگی", "people": "آدم‌محور", "flatlay": "فلت‌لی (از بالا)"}

MAX_LIST = 40
MAX_TEXT = 600
HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")
KEY = re.compile(r"[^a-z0-9_]+")


def blank() -> dict:
    """پروفایلِ خالیِ کامل با مقدارهای پیش‌فرضِ معقول (هیچ ادعایی دربارهٔ کسب‌وکار نمی‌کند)."""
    return copy.deepcopy({
        "goal": {"primary": "", "secondary": [], "note": ""},
        "niche": {"topic": "", "summary": "", "include": [], "exclude": [], "keywords": []},
        "audience": {"summary": "", "age_min": None, "age_max": None, "gender": "", "regions": [], "interests": [], "pain_points": []},
        "pillars": [],
        "visual": {"colors": [], "fonts": [], "look": "", "filter": "", "framing": "",
                   "caption": {"length": "medium", "emoji": "light", "hashtag_min": 3, "hashtag_max": 5, "branded_hashtag": "", "cta": ""}},
        "voice": {"tone": "", "intensity": "medium", "formality": "friendly"},
        "rhythm": {"posts_per_week": 3, "reels_per_week": 2, "stories_per_week": 5, "days": [], "hours": []},
        "never": [],
    })


def _s(value, limit=MAX_TEXT) -> str:
    """رشتهٔ تمیز: فاصله‌های اضافی یکی، دو سر برش‌خورده، سقفِ طول."""
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _list(value, limit=80) -> list[str]:
    """فهرستِ رشته‌های یکتا و غیرِ خالی (ورودیِ کاما/خطِ‌جدیدی هم پذیرفته می‌شود)."""
    if isinstance(value, str):
        value = re.split(r"[\n,،;؛]+", value)
    out: list[str] = []
    for item in value if isinstance(value, (list, tuple)) else []:
        text = _s(item, limit)
        if text and text not in out:
            out.append(text)
    return out[:MAX_LIST]


def _int(value, low, high, default=None):
    """عددِ صحیحِ بین low و high؛ نامعتبر ⇒ default."""
    try:
        return max(low, min(high, int(float(value))))
    except (TypeError, ValueError):
        return default


def clean(raw) -> tuple[dict, list[str], list[str]]:
    """ورودیِ خام ⇒ (پروفایلِ استاندارد، خطاهای فارسی، یادداشت‌های فارسی).

    خطا = چیزی که باید اصلاح شود (مثلاً هدفِ ناشناخته)؛ یادداشت = هشدارِ نرم (سهمِ ستون‌ها، نبودنِ حوزه…). با خطا هم
    پروفایلِ قابلِ‌استفاده برگردانده می‌شود تا رابط بتواند فرم را نشان دهد.
    """
    raw = raw if isinstance(raw, dict) else {}
    out, errors, notes = blank(), [], []

    g = raw.get("goal") if isinstance(raw.get("goal"), dict) else {}
    primary = _s(g.get("primary"), 30)
    if primary and primary not in GOALS:
        errors.append(f"هدفِ «{primary}» شناخته نشد؛ یکی از: {'، '.join(GOALS.values())}.")
        primary = ""
    out["goal"] = {"primary": primary, "secondary": [x for x in _list(g.get("secondary"), 30) if x in GOALS and x != primary][:3], "note": _s(g.get("note"), 300)}

    n = raw.get("niche") if isinstance(raw.get("niche"), dict) else {}
    out["niche"] = {"topic": _s(n.get("topic"), 120), "summary": _s(n.get("summary"), 400), "include": _list(n.get("include")),
                    "exclude": _list(n.get("exclude")), "keywords": _list(n.get("keywords"))}
    clash = set(out["niche"]["include"]) & set(out["niche"]["exclude"])
    if clash:
        errors.append(f"این موضوع‌ها هم در «مجاز» و هم در «ممنوع» آمده‌اند: {'، '.join(sorted(clash))}.")

    a = raw.get("audience") if isinstance(raw.get("audience"), dict) else {}
    lo, hi = _int(a.get("age_min"), 10, 90), _int(a.get("age_max"), 10, 90)
    if lo is not None and hi is not None and lo > hi:
        lo, hi = hi, lo
    out["audience"] = {"summary": _s(a.get("summary"), 400), "age_min": lo, "age_max": hi, "gender": a.get("gender") if a.get("gender") in ("female", "male", "mixed") else "",
                       "regions": _list(a.get("regions")), "interests": _list(a.get("interests")), "pain_points": _list(a.get("pain_points"))}

    pillars, seen = [], set()
    for row in raw.get("pillars") if isinstance(raw.get("pillars"), list) else []:
        if not isinstance(row, dict):
            continue
        label = _s(row.get("label"), 60)
        if not label:
            continue
        key = KEY.sub("_", _s(row.get("key"), 30).lower()).strip("_") or f"p{len(pillars) + 1}"
        while key in seen:
            key += "_"
        seen.add(key)
        pillars.append({"key": key, "label": label, "share": _int(row.get("share"), 0, 100, 0), "keywords": _list(row.get("keywords")),
                        "tone": _s(row.get("tone"), 30), "kinds": _list(row.get("kinds"), 30)[:8], "note": _s(row.get("note"), 200)})
    out["pillars"] = pillars[:12]
    if pillars:
        total = sum(p["share"] for p in pillars)
        if total != 100:
            notes.append(f"مجموعِ سهمِ ستون‌ها {total} است، نه ۱۰۰؛ هنگامِ سنجش به نسبت برابر می‌شود.")

    v = raw.get("visual") if isinstance(raw.get("visual"), dict) else {}
    cap = v.get("caption") if isinstance(v.get("caption"), dict) else {}
    colors = []
    for c in _list(v.get("colors"), 12):
        if HEX.match(c):
            colors.append("#" + c.lstrip("#").upper())
        else:
            errors.append(f"رنگِ «{c}» کدِ هگز نیست (مثل #1A2B3C).")
    length = cap.get("length") if cap.get("length") in CAPTION_LENGTHS else "medium"
    emoji = cap.get("emoji") if cap.get("emoji") in EMOJI_POLICY else "light"
    hmin, hmax = _int(cap.get("hashtag_min"), 0, 30, 3), _int(cap.get("hashtag_max"), 0, 30, 5)
    if hmin > hmax:
        hmin, hmax = hmax, hmin
    branded = _s(cap.get("branded_hashtag"), 60).lstrip("#").replace(" ", "_")
    out["visual"] = {"colors": colors[:8], "fonts": _list(v.get("fonts"), 60)[:4], "look": v.get("look") if v.get("look") in LOOKS else "",
                     "filter": _s(v.get("filter"), 80), "framing": v.get("framing") if v.get("framing") in FRAMING else "",
                     "caption": {"length": length, "emoji": emoji, "hashtag_min": hmin, "hashtag_max": hmax, "branded_hashtag": branded, "cta": _s(cap.get("cta"), 160)}}

    vo = raw.get("voice") if isinstance(raw.get("voice"), dict) else {}
    try:
        from services.audio import tone as tone_mod

        tone = vo.get("tone") if vo.get("tone") in tone_mod.TONES else ""
        intensity = vo.get("intensity") if vo.get("intensity") in tone_mod.INTENSITY else "medium"
    except Exception:  # noqa: BLE001 — لایهٔ صدا در آزمونِ بی‌ffmpeg هم نباید این اپ را بشکند
        tone, intensity = _s(vo.get("tone"), 30), "medium"
    out["voice"] = {"tone": tone, "intensity": intensity, "formality": vo.get("formality") if vo.get("formality") in FORMALITY else "friendly"}

    r = raw.get("rhythm") if isinstance(raw.get("rhythm"), dict) else {}
    out["rhythm"] = {"posts_per_week": _int(r.get("posts_per_week"), 0, 21, 3), "reels_per_week": _int(r.get("reels_per_week"), 0, 21, 2),
                     "stories_per_week": _int(r.get("stories_per_week"), 0, 70, 5),
                     "days": [d for d in (_int(x, 0, 6) for x in (r.get("days") if isinstance(r.get("days"), list) else [])) if d is not None][:7],
                     "hours": [h for h in (_int(x, 0, 23) for x in (r.get("hours") if isinstance(r.get("hours"), list) else [])) if h is not None][:6]}

    never = []
    for row in raw.get("never") if isinstance(raw.get("never"), list) else []:
        if isinstance(row, str):
            row = {"text": row}
        if not isinstance(row, dict):
            continue
        text = _s(row.get("text"), 160)
        words = _list(row.get("words"), 40)
        if text and not words:
            words = [text] if len(text.split()) <= 3 else []        # «هرگز» با یک واژه/عبارتِ کوتاه خودش قاعدهٔ واژه‌ای است
        if text:
            never.append({"text": text, "words": words[:10]})
    out["never"] = never[:20]

    if not out["niche"]["topic"] and not out["niche"]["keywords"] and not any(p["keywords"] for p in pillars):
        notes.append("حوزهٔ کانال هنوز مشخص نیست؛ سنجشِ «انحرافِ موضوع» تا وقتی موضوع یا واژه‌های کلیدی ننویسید کار نمی‌کند.")
    if not out["goal"]["primary"]:
        notes.append("هدفِ اصلیِ کانال را انتخاب کنید؛ پیشنهادِ لحن و بررسیِ الگوریتم به آن تکیه دارد.")
    return out, errors, notes


def completeness(data: dict) -> dict:
    """درصدِ پُربودنِ پروفایل و فهرستِ بخش‌های خالی: {percent، missing: [برچسب]}."""
    checks = [("هدف", bool(data["goal"]["primary"])), ("حوزه", bool(data["niche"]["topic"] or data["niche"]["keywords"])),
              ("مخاطب", bool(data["audience"]["summary"] or data["audience"]["interests"])), ("ستون‌های محتوا", len(data["pillars"]) >= 2),
              ("سبکِ دیداری", bool(data["visual"]["colors"] or data["visual"]["look"])), ("لحنِ صدا", bool(data["voice"]["tone"])),
              ("ریتمِ انتشار", bool(data["rhythm"]["days"] or data["rhythm"]["hours"] or data["rhythm"] != blank()["rhythm"])), ("قاعده‌های «هرگز نکن»", bool(data["never"]))]
    done = sum(1 for _l, ok in checks if ok)
    return {"percent": int(round(100.0 * done / len(checks))), "missing": [label for label, ok in checks if not ok]}


def options() -> dict:
    """گزینه‌های فرم برای رابط: هدف‌ها، طول و سیاستِ کپشن، سطحِ زبان، حالت‌های ظاهری، کانال‌ها."""
    return {
        "goals": [{"key": k, "label": v} for k, v in GOALS.items()],
        "caption_lengths": [{"key": k, "label": v[0], "min": v[1], "max": v[2]} for k, v in CAPTION_LENGTHS.items()],
        "emoji": [{"key": k, "label": v[0], "max": v[1]} for k, v in EMOJI_POLICY.items()],
        "formality": [{"key": k, "label": v} for k, v in FORMALITY.items()],
        "looks": [{"key": k, "label": v} for k, v in LOOKS.items() if k],
        "framing": [{"key": k, "label": v} for k, v in FRAMING.items() if k],
        "channels": [{"key": k, "label": v} for k, v in CHANNELS.items()],
        "weekdays": ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"],
    }
