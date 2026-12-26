"""«نشانِ درست کنارِ نوشته»: مدلِ متن گاهی نشانِ بی‌ربط می‌گذارد (موشنِ ۹۴ چغر: ترازو برای «بدن‌سازی»).

این‌جا فقط با واژه‌های خودِ عنوانِ هر خانه نشانِ درست گذاشته می‌شود؛ عنوانی که واژهٔ آشنا ندارد دست نمی‌خورد و دو خانهٔ یک صحنه نشانِ یکسان نمی‌گیرند.
استفاده: `apps.motion.ai.polish`. آزمون: `apps.motion.tests_scene_photo`.
"""
from __future__ import annotations

import re

from apps.common.fatext import normalize

#: (الگوی واژه در عنوان، نام‌های نشان به ترتیبِ ترجیح). نام‌ها همان فهرستِ Lucide ِ موتورِ رندرند؛ نامِ ناموجود نادیده می‌ماند.
_WORDS: tuple = (
    (r"بدن ?ساز|باشگاه|عضل|وزنه|قدرتی", ("dumbbell",)),
    (r"تغذیه|رژیم|غذا|وعده", ("salad", "utensils")),
    (r"تمرین|ورزش", ("dumbbell", "activity")),
    (r"خواب", ("bed", "moon")),
    (r"دویدن|پیاده ?روی|قدم", ("footprints",)),
    (r"قلب|ضربان|سلامت", ("heart-pulse", "heart")),
    (r"زمان|وقت|سریع|سرعت|فوری|دقیقه", ("timer", "clock", "zap")),
    (r"تقویم|برنامه ?ریزی|هفتگی|نوبت", ("calendar", "list-checks")),
    (r"هوش مصنوعی|هوشمند", ("bot", "sparkles")),
    (r"توسعه فردی|ذهن|تمرکز|یادگیر", ("brain", "lightbulb")),
    (r"آموزش|دوره|درس", ("graduation-cap", "book-open")),
    (r"آبیاری|آبپاش|آب ?رسان|فشار آب|قطره", ("droplet", "waves")),
    (r"مزرعه|گیاه|باغ|گلخانه|کشاورز|محصول سبز", ("leaf", "wheat")),
    (r"نصب|راه ?اندازی|تعمیر|سرویس", ("settings", "gauge")),
    (r"ضمانت|گارانتی|اصالت|دوام|مقاوم|ایمن", ("shield-check", "badge-check")),
    (r"ارسال|تحویل|حمل", ("truck", "package")),
    (r"تخفیف|حراج", ("percent", "tag")),
    (r"قیمت|هزینه|صرفه ?جویی در هزینه", ("wallet", "tag")),
    (r"مشاوره|پشتیبان|تماس", ("phone", "message-circle")),
    (r"گزارش|آمار|پیشرفت|نمودار", ("trending-up", "chart-column")),
    (r"مشتری|مربی|تیم|شاگرد", ("users", "user")),
)
_RULES = tuple((re.compile(p), names) for p, names in _WORDS)


def icon_for(text: str, names=None) -> tuple:
    """نشان‌های مناسبِ یک عنوان به ترتیبِ ترجیح. ورودی: متنِ عنوان، نام‌های مجاز (پیش‌فرض: همهٔ نشان‌های موتور)؛ خروجی: tuple (شاید خالی)."""
    from . import components

    allowed = set(components.ICON_NAMES if names is None else names)
    clean = normalize(str(text or "")).replace("\u200c", " ")
    clean = re.sub("[\u064b-\u0652\u0670]", "", clean).replace("ۀ", "ه").replace("هٔ", "ه").replace("\u0654", "")
    for rx, icons in _RULES:
        if rx.search(clean):
            return tuple(i for i in icons if i in allowed)
    return ()


def fix(scene: dict) -> dict:
    """نشان‌های خانه‌های یک صحنه را با عنوانشان جور می‌کند. ورودی: صحنه؛ خروجی: صحنه (همان شیء اگر چیزی عوض نشد)."""
    for field in ("items", "cards", "steps"):
        rows = scene.get(field)
        if not isinstance(rows, list) or not any(isinstance(r, dict) and r.get("icon") for r in rows):
            continue
        wanted = [icon_for(r.get("title") or r.get("label") or "") if isinstance(r, dict) and r.get("icon") else () for r in rows]
        used = {r["icon"] for r, w in zip(rows, wanted) if isinstance(r, dict) and r.get("icon") and not w}
        out = []
        for r, options in zip(rows, wanted):
            if options:
                pick = r["icon"] if r["icon"] in options and r["icon"] not in used else next((o for o in options if o not in used), r["icon"])
                used.add(pick)
                r = {**r, "icon": pick}
            out.append(r)
        if out != rows:
            scene = {**scene, field: out}
    return scene
