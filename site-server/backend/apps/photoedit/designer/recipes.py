"""الگوهای طراحی (recipes): هر الگو از «تحلیلِ عکس + متن‌ها + حال‌وهوا» یک برنامهٔ کامل می‌سازد — بی هوشِ مصنوعی.

هوشِ مصنوعی فقط الگو، متن‌ها، حال‌وهوا و اصلاحِ رنگ را پیشنهاد می‌دهد؛ چیدمان، اندازه‌ها، رنگ‌ها و حاشیه‌ها از این‌جا و از
``build``/``qa`` می‌آید (کفِ کیفیت). هر الگو سه «سبک» (variation ۰ تا ۲) دارد: سه پیشنهادِ متفاوت.

نام‌های فارسیِ مرحله‌ها (title/why) همان چیزی است که کاربر در پنل می‌بیند.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: parse_prompt، infer_recipe، merged_copy، auto_grade، product_ad، story، catalog_white، sale_banner و 6
# مورد دیگر
# وابسته به: photoedit.designer.colorx، photoedit.designer.grid، photoedit.designer.typo
# توسط: photoedit.batch، photoedit.designer.ai، photoedit.designer.engine، photoedit.views_designer
# آزمون‌ها: photoedit.tests_designer، photoedit.tests_r4
from __future__ import annotations

import math
import re

from . import analyze, ask, colorx, grid, typo

#: ابزارِ «محصول از پس‌زمینه جدا شود؟» فقط وقتی معنا دارد که زمینه ساده باشد یا عکس شفاف باشد
CUTOUT_RECIPES = ("product_ad", "story", "catalog_white", "price_tag")


def _s(tool: str, sid: str, title: str, why: str = "", **params) -> dict:
    """یک گامِ دستور (ابزار، شناسه، عنوان، دلیل، پارامترها) می‌سازد.
    ورودی: tool: str، sid: str، title: str، why: str = «»، **params؛ خروجی: dict.
    برمی‌گرداند: {'id': sid, 'tool': tool, 'title': title, 'why': why, 'on': True, 'params':
    params}
    """
    return {"id": sid, "tool": tool, "title": title, "why": why, "on": True, "params": params}


# ───────────────────────────── متن‌ها از دستور

_DISCOUNT = re.compile(r"([\d۰-۹]{1,3})\s*(?:٪|%|درصد)")
_PRICE = re.compile(r"([\d۰-۹][\d۰-۹٬,\.]*)\s*(هزار|میلیون)?\s*(?:تومان|تومن|ریال)")
_QUOTE = re.compile(r"[«\"“]([^»\"”]{2,60})[»\"”]")


def _clean_title(t: str | None) -> str:
    """عنوان را تمیز می‌کند (فاصله‌ها، نویسه‌های اضافه).
    ورودی: t: str | None؛ خروجی: str.
    فراخوانی‌ها: re.fullmatch.
    """
    t = (t or "").strip()
    if not t or re.fullmatch(r"(?i)(img|dsc|pxl|photo|image|screenshot)?[-_ ]?\d[\w\- ]*", t) or re.fullmatch(r"[A-Za-z0-9_\-. ]+", t):
        return ""
    return t[:40]


def parse_prompt(prompt: str) -> dict:
    """دستورِ فارسی ⇒ {headline?, discount?, price?, cta?, mood?, recipe?}؛ ساده و قطعی (وقتی هوشِ مصنوعی نیست)."""
    p = str(prompt or "")
    out: dict = {}
    m = _QUOTE.search(p)
    if m:
        out["headline"] = m.group(1).strip()
    m = _DISCOUNT.search(p)
    if m:
        out["discount"] = typo.en_digits(m.group(1))
    m = _PRICE.search(p)
    if m:
        out["price"] = typo.format_price(m.group(0))
    for k, v in ask.read(p).items():                      # تیتر، متنِ دوم و دکمه از خودِ دستور (بی هوشِ مصنوعی)
        out.setdefault(k, v)
    for words, mood in ((("لوکس", "شیک", "مشکی", "طلایی"), "elegant"), (("تیره", "دارک", "شب"), "dark"), (("گرم", "نارنجی", "پاییز"), "warm"),
                        (("سرد", "آبی", "مدرن"), "cool"), (("شاد", "پرانرژی", "رنگی", "جوان"), "vibrant"),
                        (("مینیمال", "ساده", "تمیز"), "minimal"), (("روشن", "سفید"), "light")):
        if any(w in p for w in words):
            out["mood"] = mood
            break
    out["recipe"] = infer_recipe(p)
    return out


def infer_recipe(prompt: str) -> str | None:
    """از دستورِ کاربر الگوی مناسب را حدس می‌زند؛ نبود ⇒ None.
    ورودی: prompt: str؛ خروجی: str | None.
    """
    p = re.sub(r"(?:استعلام|پرسیدن|بدون|بی)(?:ِ)?\s*قیمت", " ", str(prompt or ""))     # «دعوت به استعلامِ قیمت» برچسبِ قیمت نمی‌خواهد
    for words, key in ((("قبل و بعد", "قبل‌وبعد", "قبل/بعد"), "before_after"), (("تخفیف", "حراج", "فروش ویژه", "off"), "sale_banner"),
                       (("جدید", "رونمایی", "تازه", "اولین"), "new_arrival"), (("کاتالوگ", "پس‌زمینه سفید", "پس زمینه سفید", "فروشگاهی"), "catalog_white"),
                       (("برچسب قیمت", "برچسبِ قیمت"), "price_tag"), (("استوری", "ریلز"), "story"),
                       (("تبلیغ", "آگهی", "پوستر", "بنر"), "product_ad")):
        if any(w in p for w in words):
            return key
    # «قیمت» تنها برچسبِ قیمت است؛ ولی اگر دعوت هم خواسته، الگویی لازم است که دکمه دارد (طراحیِ ۷۴ دعوت به امتحانِ رایگان را جا انداخت)
    return ("product_ad" if ask.call_to_action(prompt) else "price_tag") if "قیمت" in p else None


def pick(prompt: str, plain: bool) -> str:
    """الگو وقتی نه کاربر گفته نه هوشِ مصنوعی: از دستور؛ وگرنه زمینهٔ ساده یا دستورِ دکمه‌دار ⇒ «تبلیغ محصول»، بقیه ⇒ «عکس با شعار» (که دکمه ندارد)."""
    return infer_recipe(prompt) or ("product_ad" if plain or ask.call_to_action(prompt) else "caption")


#: الگوهایی که بی‌تیتر ناتمام‌اند؛ نامِ محصولِ وصل‌شده به عکس تیترشان می‌شود
_NAMED = ("product_ad", "story", "price_tag", "new_arrival")


def _short_name(name: str) -> str:
    """نامِ محصول برای تیتر: پرانتز و مدل حذف، حداکثر ۴۰ نویسه و بی‌بریدنِ واژه. ورودی/خروجی: متن."""
    t = re.sub(r"\s*[(（\[].*?[)）\]]", "", str(name or ""))
    t = re.split(r"\s+[-–—|]\s+", ask.printed(t))[0]
    while len(t) > 40 and " " in t:
        t = t.rsplit(" ", 1)[0]
    return _clean_title(t)


def merged_copy(brief: dict) -> dict:
    """متن‌های کاربر + آنچه از دستور فهمیده شد + پیش‌فرض‌ها (خالی‌ها پر می‌شود، متنِ کاربر هرگز عوض نمی‌شود)."""
    user = {k: str(v).strip() for k, v in (brief.get("copy") or {}).items() if v is not None and str(v).strip()}
    parsed = parse_prompt(brief.get("prompt", ""))
    ai = {k: str(v).strip() for k, v in (brief.get("ai_copy") or {}).items() if v}
    out = {}
    for k in ("headline", "subline", "price", "old_price", "discount", "cta", "badge"):
        out[k] = user.get(k) or ai.get(k) or (parsed.get(k) if k in parsed else "") or ""
    item = brief.get("item") or {}
    if not out["headline"] and brief.get("recipe") in _NAMED:
        out["headline"] = _short_name(item.get("name"))
    if not out["price"] and brief.get("recipe") == "price_tag":
        out["price"] = str(item.get("price") or "")
    out["brand"] = user.get("brand") or ""
    if out["price"]:
        out["price"] = typo.format_price(out["price"])
    if out["old_price"]:
        out["old_price"] = typo.format_price(out["old_price"])
    return out


# ───────────────────────────── رنگ و نور

def auto_grade(an: dict, mood: str, *, pop: float = 1.0) -> dict:
    """لغزنده‌های ظهورِ قطعی از روی اندازه‌گیری‌ها و حال‌وهوا. فقط آنچه لازم است."""
    adj: dict = {}
    b = an["brightness"]
    p50 = max(0.08, b["p50"])
    ev = max(-1.0, min(1.0, math.log2(0.46 / p50) * 0.6))
    if abs(ev) > 0.08:
        adj["exposure"] = round(ev, 2)
    if b["contrast"] < 0.55:
        adj["contrast"] = int(min(25, (0.55 - b["contrast"]) * 80))
    adj["vibrance"] = int(10 * pop)
    adj["clarity"] = int(8 * pop)
    adj["sharpen"] = 25
    adj["sharpenMasking"] = 40
    mood_adj = {"warm": {"temperature": 12, "tint": 2}, "cool": {"temperature": -12}, "dark": {"contrast": 10, "blacks": -10},
                "elegant": {"saturation": -8, "contrast": 8, "highlights": -8}, "vibrant": {"vibrance": 22, "saturation": 8},
                "minimal": {"saturation": -4}, "light": {"exposure": 0.1, "whites": 8}}.get(mood, {})
    for k, v in mood_adj.items():
        adj[k] = round(adj.get(k, 0) + v, 2)
    return adj


# ───────────────────────────── صحنهٔ محصول

def _staged(b: dict) -> bool:
    """آیا محصول تنهاست (عکسِ شفاف یا زمینهٔ ساده که جدا می‌شود)؟ آن‌وقت طرح روی صحنهٔ تازه ساخته می‌شود، نه روی خودِ عکس."""
    return bool(b.get("studio"))


def _cover_cuts(an: dict, fmt: str) -> bool:
    """آیا «پر کردنِ قاب» لبهٔ خودِ محصول را می‌برد؟ (آبپاشِ پهن در استوری: لوله‌اش بریده می‌شد)"""
    W, H = an["size"]
    w, h = grid.canvas_size(fmt, (W, H))
    x0, y0, x1, y1 = an["subject"]["box"]
    seen = (w / h) / (W / H)
    return (x1 - x0) > seen * 0.97 if seen < 1 else (y1 - y0) > 0.97 / seen


def _whole(b: dict) -> bool:
    """آیا عکس باید کامل در قاب جا شود (دورش زمینهٔ مات) نه این‌که بریده شود؟ در استوری و بنرِ افقی، وقتی برش بیش از ۳۰٪ عکس را می‌خورد.

    بنرِ افقیِ چغر سرِ مربی را می‌برید و استوریِ اباوان دو سرِ شیر را (برگهٔ ۱۰/۰۶). ورودی: یادداشتِ طراحی؛ خروجی: bool."""
    if _staged(b) or grid.class_of(b["format"]) == "post":
        return False
    W, H = b["an"]["size"]
    w, h = grid.canvas_size(b["format"], (W, H))
    seen = (w / h) / (W / H)
    return min(seen, 1 / seen) < 0.7


def _focus(an: dict, fmt: str) -> str:
    """کدام تکهٔ عکس در قاب بماند؟ اگر سوژه در برشِ وسط، بالا، پایین یا کنار کامل جا می‌شود همان؛ وگرنه انتخابِ خودکار (که گاهی سوژه را به لبه می‌چسباند)."""
    if an["subject"]["method"] not in ("plain-bg", "saliency", "alpha"):
        return "smart"
    W, H = an["size"]
    w, h = grid.canvas_size(fmt, (W, H))
    x0, y0, x1, y1 = an["subject"]["box"]
    seen = (w / h) / (W / H)
    lo, hi, names = (x0, x1, ("center", "left", "right")) if seen < 1 else (y0, y1, ("center", "top", "bottom"))
    part = seen if seen < 1 else 1 / seen
    fits = [n for n, a in zip(names, ((1 - part) / 2, 0.0, 1 - part)) if a + 0.02 <= lo and hi <= a + part - 0.02]
    return fits[0] if fits else "smart"


def _frame(b: dict, cut: bool = False, why: str = "", padding: int = 0) -> dict:
    """گامِ قاب. محصولی که جدا می‌شود هرگز در قاب بریده نمی‌شود: عکسِ شفاف با دورِ شفاف، زمینهٔ ساده با همان رنگ جا داده می‌شود."""
    fmt, an = b["format"], b["an"]
    how = {"fit": "cover", "focus": _focus(an, fmt)}
    if _whole(b):                                      # عکسِ کامل: در قابِ افقی چپ (نوشته راست)، در استوری کمی پایین‌تر (تیتر بالای آن)
        how = {"fit": "contain", "fill": "blur", "shift": -50 if grid.class_of(fmt) == "wide" else 14}
    if cut or _staged(b):
        if an["subject"]["method"] == "alpha":
            how = {"fit": "contain", "fill": "transparent", "padding": padding}
        elif an["background"]["plain"] and _cover_cuts(an, fmt):
            how = {"fit": "contain", "fill": "color", "fill_color": an["background"]["color"]}
    return _s("frame", "f", "قابِ خروجی", why or f"اندازهٔ {grid.FORMAT_FA.get(fmt, fmt)}", format=fmt, **how)


def _scene(b: dict, mood: str, pop: float = 1.0) -> list[dict]:
    """گام‌های صحنه: محصول در جای خالیِ میانِ نوشته‌ها، زمینهٔ هم‌رنگِ برند، سایه و کمی رنگ."""
    var = b["variation"]
    dark_item = mood != "light" and colorx.luminance(colorx.hex_to_rgb(b["an"]["dominant"])) < 0.12      # کالای مشکی روی زمینهٔ تیره گم می‌شد ⇒ نورِ پشتِ محصول
    return [_s("cutout", "c", "جداکردنِ محصول", "محصول کامل دیده می‌شود و نوشته‌ای رویش نمی‌افتد", fit="free", scale=0.6, anchor_y=0.52, anchor_x=0.5),
            _s("backdrop", "bg", "زمینهٔ هماهنگ", "رنگِ زمینه با برند و محصول هماهنگ است", style="studio" if dark_item else ("gradient", "studio", "gradient")[var % 3], c0="bg_a", c1="bg_b",
               angle=100 + 25 * (var % 2), vignette=0.18 if var == 1 else 0.0),
            _s("shadow", "sh", "سایهٔ محصول", "سایه تا محصول روی زمینه «بایستد»", kind="both", strength=0.55),
            _grade(b["an"], mood, scope="all", pop=pop)]


# ───────────────────────────── الگوها

def _fmt_defaults(fmt: str, bottom_row: bool = True) -> dict:
    """جاگیریِ محصولِ «قهرمان». با دکمه/قیمتِ پایین: محصول بینِ تیتر (بالا) و ردیفِ پایین جا می‌گیرد تا هیچ متنی رویش نیفتد."""
    cls = grid.class_of(fmt)
    if bottom_row:
        return {"post": {"scale": 0.48, "anchor_y": 0.505, "anchor_x": 0.5}, "story": {"scale": 0.55, "anchor_y": 0.50, "anchor_x": 0.5},
                "wide": {"scale": 0.78, "anchor_y": 0.52, "anchor_x": 0.30}}[cls]
    return {"post": {"scale": 0.60, "anchor_y": 0.54, "anchor_x": 0.5}, "story": {"scale": 0.68, "anchor_y": 0.52, "anchor_x": 0.5},
            "wide": {"scale": 0.78, "anchor_y": 0.52, "anchor_x": 0.30}}[cls]


def _headline_fonts(variation: int) -> tuple[str, int]:
    """فونتِ تیتر (نام، وزن) را برای نسخهٔ variation برمی‌گزیند.
    ورودی: variation: int؛ خروجی: tuple[str, int].
    برمی‌گرداند: (('estedad', 800), ('lalezar', 400), ('vazirmatn', 800))[variation % 3]
    """
    return (("estedad", 800), ("lalezar", 400), ("vazirmatn", 800))[variation % 3]


def _title_role(text: str) -> str:
    """نقشِ تیتر: «hero» برای متنِ کوتاه (تا ۱۴ نویسه)، وگرنه «title».
    ورودی: text: str؛ خروجی: str.
    برمی‌گرداند: 'hero' if len (text) <= 14 else 'title'
    """
    return "hero" if len(text) <= 14 else "title"


def _text_steps(cp: dict, cls: str, *, variation: int, slot: str, with_cta: bool = True, align: str = "center", v: str = "start",
                role: str | None = None, ids=("h", "s"), scale: float = 1.0) -> list[dict]:
    """گام‌های متنِ طرح (تیتر، زیرتیتر، دعوت‌به‌اقدام) را بر پایهٔ اسلات و نسخه می‌سازد.
    ورودی: cp: dict، variation: int، slot: str، with_cta: bool = True، align: str = «center»، v:
    str = «start»، role: str | None = None، …؛ خروجی: list[dict].
    فراخوانی‌ها: _headline_fonts، _s، _title_role.
    """
    out: list[dict] = []
    font, weight = _headline_fonts(variation)
    if cp["headline"]:
        out.append(_s("text", ids[0], "تیتر", "پیامِ اصلی؛ درشت‌ترین متن", text=typo.balance(cp["headline"]), role=role or _title_role(cp["headline"]),
                      slot=slot, align=align, v=v, font=font, weight=weight, color="auto", max_lines=2, scale=scale))
    if cp["subline"]:
        out.append(_s("text", ids[1], "متنِ دوم", "توضیحِ کوتاه زیرِ تیتر", text=cp["subline"], role="sub", slot=slot, align=align,
                      below=ids[0] if cp["headline"] else "", font="estedad", weight=500, color="auto", max_lines=2, scale=scale))
    return out


def _grade(an, mood, scope="auto", pop=1.0, **extra) -> dict:
    """گامِ «نور و رنگ» خودکار (با حالِ‌وهوا و دامنه).
    ورودی: an، mood، scope = «auto»، pop = 1.0، **extra؛ خروجی: dict.
    روی صحنهٔ تازه (scope=all) نوردهی دست نمی‌خورد: اندازه‌گیری از عکسی است که زمینه‌اش سفید یا شفاف بود و «زمینهٔ سفیدِ کاتالوگ» را خاکستری می‌کرد.
    """
    adj = auto_grade(an, mood, pop=pop)
    if scope == "all":
        adj = {k: v for k, v in adj.items() if k not in ("exposure", "contrast", "whites", "blacks", "highlights")}
    return _s("grade", "g", "نور و رنگ", "تنظیمِ خودکارِ نور و رنگ از روی اندازه‌گیریِ همین عکس", adjust=adj, scope=scope, **extra)


def text_low(b: dict) -> bool:
    """آیا نوشته باید پایینِ عکس بنشیند؟ بله اگر عکسِ خدمات است (آدم دارد و سرها بالا هستند) یا بالای عکس شلوغ‌تر از پایین است و سوژه آنجاست.

    بنرِ چغر (طراحیِ ۷۳، ۱۰/۰۵) تیتر را درست روی صورتِ مربی می‌گذاشت. ورودی: یادداشتِ طراحی؛ خروجی: bool."""
    if grid.class_of(b["format"]) == "wide" or b["can_cutout"] or _whole(b):
        return False
    s, heads = b["an"]["slots"], b["an"].get("faces") or []
    if heads:                                          # صورت دیده شده: نوشته سمتی می‌رود که صورت کمتری را بپوشاند
        W, H = grid.canvas_size(b["format"], b["an"]["size"])
        up, down = (analyze.face_cover(grid.slot(k, b["format"], W, H), heads) for k in ("top", "talk"))
        if max(up, down) > 0.05:
            return down <= up
    return bool((b.get("item") or {}).get("service")) or s["bottom"]["score"] > s["top"]["score"] + 0.1


def _logo_spot(b: dict, wanted: str, *others: str, size: float = 0.14) -> str:
    """گوشهٔ لوگو: همان خواسته، مگر روی صورتِ کسی بیفتد؛ آن‌وقت اولین گوشهٔ دیگرِ آزاد. ورودی: یادداشت، گوشه‌ها، اندازه؛ خروجی: نامِ گوشه."""
    heads = b["an"].get("faces") or []
    x0, y0, x1, y1 = grid.safe_rect(b["format"])
    for where in (wanted, *others):
        x, y = (x0 if where[1] == "l" else x1 - size), (y0 if where[0] == "t" else y1 - size)
        if analyze.face_cover((x, y, x + size, y + size), heads) < 0.15:
            return where
    return wanted


def product_ad(b: dict) -> dict:
    """الگوی «تبلیغِ محصول» را به گام‌های طراحی تبدیل می‌کند.
    ورودی: b: dict؛ خروجی: dict.
    فراخوانی‌ها: grid.class_of، _fmt_defaults، _text_steps، _s، _grade.
    """
    fmt, an, cp, var = b["format"], b["an"], b["copy"], b["variation"]
    cls = grid.class_of(fmt)
    mood = b["mood"]
    cutout_ok, band, low = b["can_cutout"], False, text_low(b)
    steps = [_frame(b, cut=cutout_ok)]
    d = _fmt_defaults(fmt, bool(cp["cta"] or cp["price"]))
    if cutout_ok:
        steps.append(_s("cutout", "c", "جداکردنِ محصول", "محصول از زمینه جدا می‌شود تا روی زمینهٔ هماهنگ با رنگش بنشیند", fit="free", **d))
        steps.append(_s("backdrop", "bg", "زمینهٔ هماهنگ", "رنگِ زمینه از رنگِ خودِ محصول ساخته شد (هارمونی)",
                        style=("gradient", "studio", "solid")[var % 3], c0="bg_a", c1="bg_b", angle=100 + 25 * (var % 2),
                        vignette=0.18 if var == 1 else 0.0))
        steps.append(_s("shadow", "sh", "سایهٔ محصول", "سایه تا محصول روی زمینه «بایستد»", kind="both", strength=0.55))
        steps.append(_grade(an, mood, scope="all"))
        steps.append(_s("local_adjust", "la", "نورِ نقطه‌ای", "کمی نور روی محصول تا جلو بیاید", kind="spotlight", strength=0.45))
    else:
        steps.append(_grade(an, mood, scope="photo"))
        # روی خودِ عکس: تیتر بالا است (پایین برای دکمه و قیمت آزاد می‌ماند)، مگر `text_low`؛ سایهٔ خوانایی از همان لبه می‌آید
        edge = "right" if cls == "wide" else "bottom" if low else "top"
        if var == 2 and cls != "wide" and cp["headline"]:                   # سبکِ سوم: نوارِ هم‌رنگِ برند به‌جای سایه تا سه پیشنهاد سه ظاهر داشته باشند
            band = True
            steps.append(_s("shape", "band", "نوارِ رنگی", "نوارِ هم‌رنگِ برند پشتِ تیتر", shape="rect", slot="talk" if low else "top", h_frac=0.9 if cp["subline"] else 0.62,
                            color="accent", opacity=0.94, radius=0.0))
        else:
            steps.append(_s("scrim", "sc", "سایهٔ خوانایی", "تیرگیِ نرم پشتِ متن تا روی عکس خوانا بماند", edge=edge,
                            strength=0.9 if cls == "wide" and _whole(b) else 0.55 if var != 1 else 0.7, size=0.62 if low else 0.5))
    if cls == "wide":
        slot, align = "right", "right"
    else:
        slot, align = ("talk" if low else "top"), ("center" if var != 1 else "right")
    big = 1.3 if cls == "story" and not cutout_ok and not _whole(b) else 1.0      # استوریِ تمام‌صفحه: نوشتهٔ هم‌اندازهٔ پست، روی گوشی ریز دیده می‌شد
    words = _text_steps(cp, cls, variation=var, slot=slot, align=align, v="end" if low else "start", scale=big)
    if band:
        for s in words:
            s["params"].update(color="accent_text", plate="none")
        words[0]["params"]["v"] = "center"
    steps += words
    pair = low and cls == "post"                       # نوشته‌ها پایینِ عکس‌اند: قیمت کنارِ دکمه می‌نشیند، نه وسطِ آدم‌ها
    if cp["price"]:
        if pair:
            steps.append(_s("text", "p", "قیمت", "قیمت کنارِ دکمه", text=cp["price"], role="cta", slot="cta_r" if cp["cta"] else "cta", align="center", v="center",
                            plate="pill", font="estedad", weight=800, max_lines=1))
        elif cls == "wide":
            steps.append(_s("text", "p", "قیمت", "قیمت در کادرِ رنگی", text=cp["price"], role="price", slot="br", align="right", v="end",
                            plate="accent", font="estedad", weight=800, max_lines=1))
        else:
            steps.append(_s("badge", "pb", "برچسبِ قیمت", "قیمت در برچسبِ گرد کنارِ محصول", text=cp["price"], kind="pill", slot="free" if cutout_ok else "mr", size=0.3, color="accent"))
    if cp["cta"] and not (cls == "wide" and cp["price"]):
        steps.append(_s("text", "cta", "دکمه", "فراخوان به اقدام", text=cp["cta"], role="cta", slot="cta_l" if pair and cp["price"] else "cta" if cls != "wide" else "br",
                        align="center" if cls != "wide" else "right", v="center" if cls != "wide" else "end", plate="accent", font="estedad",
                        weight=700, max_lines=1, scale=big))
    if b["has_logo"]:
        steps.append(_s("logo", "lg", "لوگو", "لوگوی فروشگاه", position=_logo_spot(b, "tl", "tr") if low else "bl" if cls != "wide" else "tl", size=0.09 if cls == "wide" and _whole(b) else 0.14))
    return {"recipe": "product_ad", "format": fmt, "mood": mood, "variation": var, "title": "تبلیغ محصول", "steps": steps}


def story(b: dict) -> dict:
    """الگوی «استوری» (قابِ استوری).
    ورودی: b: dict؛ خروجی: dict.
    فراخوانی‌ها: product_ad.
    """
    b = dict(b, format="story")
    plan = product_ad(b)
    plan["recipe"] = "story"
    plan["title"] = "استوری"
    return plan


def catalog_white(b: dict) -> dict:
    """الگوی «کاتالوگِ سفید» (محصول روی زمینهٔ سفید).
    ورودی: b: dict؛ خروجی: dict.
    فراخوانی‌ها: _s، _grade.
    """
    fmt, an, var = b["format"], b["an"], b["variation"]
    steps = [_frame(b, cut=b["can_cutout"], why="قابِ فروشگاه/کاتالوگ")]
    if b["can_cutout"]:
        steps += [_s("cutout", "c", "جداکردنِ محصول", "محصول روی زمینهٔ سفید", fit="hero", scale=0.74, anchor_y=0.5, anchor_x=0.5),
                  _s("backdrop", "bg", "زمینهٔ سفید", "زمینهٔ سفیدِ تمیز برای کاتالوگ و بازار", style="gradient", c0="#ffffff",
                     c1="#eef0f3" if var else "#f8f9fb", angle=90),
                  _s("shadow", "sh", "سایهٔ نرم", "سایهٔ ملایم زیرِ محصول", kind="both", strength=0.6),
                  _grade(an, "light", scope="all", pop=0.7)]
    else:
        steps = [_s("frame", "f", "قابِ خروجی", "کلِ عکس با حاشیه (بدونِ برش)", format=fmt, fit="contain", fill="white", padding=8),
                 _grade(an, "light", scope="photo", pop=0.7)]
    if b["has_logo"] and var == 2:
        steps.append(_s("logo", "lg", "لوگو", "لوگوی کوچک", position="br", size=0.1, opacity=0.8))
    steps.append(_s("export", "ex", "خروجی", "JPEG با کیفیتِ بالا", format="jpeg", quality=94))
    return {"recipe": "catalog_white", "format": fmt, "mood": "light", "variation": var, "title": "عکسِ کاتالوگ", "steps": steps}


def sale_banner(b: dict) -> dict:
    """الگوی «بنرِ حراج».
    ورودی: b: dict؛ خروجی: dict.
    فراخوانی‌ها: grid.class_of، _headline_fonts، _s، _grade، typo.fa_digits.
    """
    fmt, an, cp, var = b["format"], b["an"], b["copy"], b["variation"]
    cls = grid.class_of(fmt)
    staged, whole = _staged(b), _whole(b)
    service = bool((b.get("item") or {}).get("service"))
    mood = b["mood"] if b["mood"] != "auto" else (("vibrant", "light", "dark")[var % 3] if staged else "vibrant")
    head = cp["headline"] or ("حراجِ ویژه" if not service and "حراج" in str(b.get("prompt") or "") else "تخفیفِ ویژه")
    steps = [_frame(b), *(_scene(b, mood) if staged else [_grade(an, mood, scope="photo", pop=1.3)])]
    side = (staged or whole) and cls == "wide"         # قابِ افقی: نوشته‌ها یک ستون در راست، محصول در چپ (نوارِ سراسری جای محصول را می‌گرفت)
    low = not staged and text_low(b)                   # آدم در عکس: نوار و تیتر پایین‌تر از صورت
    band_slot = "right" if side else "talk" if low else "top"
    if side and not staged:
        steps.append(_s("scrim", "sc", "سایهٔ خوانایی", "تیرگیِ نرم پشتِ ستونِ نوشته", edge="right", strength=0.5, size=0.5))
    elif staged and (side or var == 1):
        pass                                           # زمینهٔ تازه: تیتر خودش خواناست، نوار و تیرگی لازم نیست
    elif var == 1:
        steps.append(_s("scrim", "sc", "سایهٔ تیره", "عکس کمی تیره می‌شود تا متن بدرخشد", edge="full", strength=0.5, size=1.0, color="#0b0f1a"))
    else:
        steps.append(_s("shape", "band", "نوارِ رنگی", "نوارِ هم‌رنگِ برند پشتِ تیتر", shape="rect", slot=band_slot, h_frac=0.9 if cp["subline"] else 0.62 if cls != "story" else 0.5,
                        color="accent", opacity=0.94, radius=0.0))
    font, weight = _headline_fonts(1 if var != 2 else 0)
    ink = "auto" if side or (staged and var == 1) else "white" if var == 1 else "accent_text"
    plate = "auto" if var == 1 and not staged else "none"
    align = "right" if side else "center"
    steps.append(_s("text", "h", "تیتر", "تیترِ درشت", text=head, role="display", slot=band_slot, align=align, v="start" if side else "center",
                    font=font, weight=weight, color=ink, max_lines=2, plate=plate))
    if cp["subline"]:                                  # زیرِ تیتر، نه روی محصول
        steps.append(_s("text", "s", "متنِ دوم", "شرطِ تخفیف یا مهلت", text=cp["subline"], role="sub", slot=band_slot, align=align, below="h", font="estedad",
                        weight=600, color=ink, max_lines=2, plate=plate))
    if cp["discount"]:
        steps.append(_s("badge", "d", "برچسبِ تخفیف", "درصدِ تخفیف، بزرگ و پرجلوه", text=typo.fa_digits(f"{cp['discount']}٪"), sub="تخفیف",
                        kind="circle", slot="br" if low else "free", size=0.17 if cls == "wide" else 0.2 if low else 0.27, color="accent"))
    elif cp["price"]:
        steps.append(_s("badge", "d", "برچسبِ قیمت", "قیمت در برچسب", text=cp["price"], kind="pill", slot="free", size=0.2 if cls == "wide" else 0.32, color="accent"))
    cta = cp["cta"] or ("ثبت‌نام کنید" if service else "همین حالا بخرید")
    steps.append(_s("text", "cta", "دکمه", "فراخوان به اقدام", text=cta, role="cta", slot="br" if side else "cta", align=align, v="end" if side else "center",
                    plate="accent", font="estedad", weight=700, max_lines=1))
    if b["has_logo"]:
        steps.append(_s("logo", "lg", "لوگو", "لوگوی فروشگاه", position="tl" if side or low else "bl", size=0.13))
    return {"recipe": "sale_banner", "format": fmt, "mood": mood, "variation": var, "title": "بنرِ تخفیف", "steps": steps}


def new_arrival(b: dict) -> dict:
    """الگوی «تازه‌ها» (new arrival).
    ورودی: b: dict؛ خروجی: dict.
    فراخوانی‌ها: grid.class_of، _headline_fonts، _s، _grade، _title_role.
    """
    fmt, an, cp, var = b["format"], b["an"], b["copy"], b["variation"]
    cls = grid.class_of(fmt)
    mood = b["mood"] if b["mood"] != "auto" else ("elegant", "light", "dark")[var % 3]
    head = cp["headline"] or "محصولِ جدید"
    staged = _staged(b)
    slot = "right" if cls == "wide" else "bottom"
    people = bool((b.get("item") or {}).get("service") or (an.get("faces") and text_low(b)))
    if not staged and slot == "bottom" and not people and (_whole(b) or an["slots"]["top"]["score"] > an["slots"]["bottom"]["score"]):
        slot = "top"                                   # روی خودِ عکس: سمتی که محصول نیست
    steps = [_frame(b), *(_scene(b, mood, 0.9) if staged else [_grade(an, mood, scope="photo", pop=0.9), _s(
        "scrim", "sc", "سایهٔ نرم", "تیرگیِ ملایم برای خوانایی", edge=slot, strength=0.5, size=0.55)])]
    font, weight = _headline_fonts(var)
    steps.append(_s("badge", "n", "برچسبِ «جدید»", "نشانِ تازه‌بودن", text=cp["badge"] or "جدید", kind="pill", slot="mr" if people and slot == "bottom" and not staged and not _whole(b) else "tr" if slot == "bottom" else "free", size=0.2 if cls != "wide" else 0.12, color="accent",
                    font=font))
    steps.append(_s("text", "h", "تیتر", "نامِ محصول یا پیام", text=head, role=_title_role(head), slot=slot, align="right", v={"bottom": "end", "top": "start"}.get(slot, "center"),
                    font=font, weight=weight, color="auto", max_lines=2, plate="none"))
    if cp["subline"]:
        steps.append(_s("text", "s", "متنِ دوم", "توضیحِ کوتاه", text=cp["subline"], role="sub", slot=slot, align="right", below="h", font="vazirmatn",
                        weight=500, color="auto", max_lines=2, plate="none"))
    if b["has_logo"]:
        steps.append(_s("logo", "lg", "لوگو", "لوگوی فروشگاه", position="tl", size=0.13))
    return {"recipe": "new_arrival", "format": fmt, "mood": mood, "variation": var, "title": "محصولِ جدید", "steps": steps}


def price_tag(b: dict) -> dict:
    """الگوی «برچسبِ قیمت».
    ورودی: b: dict؛ خروجی: dict.
    فراخوانی‌ها: grid.class_of، _s، _grade، _headline_fonts، typo.fa_digits.
    """
    fmt, an, cp, var = b["format"], b["an"], b["copy"], b["variation"]
    cls = grid.class_of(fmt)
    staged = _staged(b)
    mood = b["mood"] if b["mood"] != "auto" else (("light", "vibrant", "dark")[var % 3] if staged else "vibrant")
    low = not staged and text_low(b)                   # بالای عکس صورتِ آدم است: نام هم پایین، درست بالای قیمت
    steps = [_frame(b), *(_scene(b, mood) if staged else [_grade(an, mood, scope="photo", pop=1.0), _s(
        "scrim", "sc", "سایهٔ نرم", "تیرگیِ ملایمِ پایین برای برچسبِ قیمت", edge="bottom", strength=0.6 if low else 0.45, size=0.62 if low else 0.4)])]
    side = (staged or _whole(b)) and cls == "wide"     # قابِ افقی: نام و قیمت یک ستون در راست، محصول در چپ
    ask_first = not cp["price"]
    if cp["headline"]:
        font, weight = _headline_fonts(var)
        steps.append(_s("text", "h", "تیتر", "نامِ محصول", text=cp["headline"], role="hero" if side else "title", slot="right" if side else "talk" if low else "top",
                        align="right" if side else "center", v="end" if low else "start", font=font, weight=weight, color="auto", max_lines=2))
    if cp["old_price"]:
        steps.append(_s("text", "op", "قیمتِ قبلی", "قیمتِ خط‌خورده", text=cp["old_price"], role="sub", slot="lower" if side else "bottom",
                        align="right" if side else "center", v="center" if side else "start", color="auto", strike=True, font="estedad", weight=500, max_lines=1))
    price = cp["price"] or "استعلام قیمت"                # نوشتهٔ راهنما هرگز روی طرح چاپ نمی‌شود (طراحیِ ۷۲، ۱۰/۰۵)
    steps.append(_s("text", "p", "قیمت", "قیمت، درشت در کادرِ رنگی", text=price, role="cta" if ask_first else "title" if side else "hero" if len(price) < 14 else "price", slot="br" if side else "bottom",
                    align="right" if side else "center", v="start" if cp["old_price"] and not side else "end", below="op" if cp["old_price"] and not side else "", plate="accent",
                    font="estedad", weight=800, max_lines=1))
    if cp["discount"]:
        steps.append(_s("badge", "d", "برچسبِ تخفیف", "درصدِ تخفیف", text=typo.fa_digits(f"{cp['discount']}٪"), sub="تخفیف", kind="circle", slot="free",
                        size=0.17 if cls == "wide" else 0.26, color="accent"))
    if b["has_logo"]:
        steps.append(_s("logo", "lg", "لوگو", "لوگوی فروشگاه", position=_logo_spot(b, "tl", "tr", size=0.13), size=0.13))
    return {"recipe": "price_tag", "format": fmt, "mood": mood, "variation": var, "title": "برچسبِ قیمت", "steps": steps}


def before_after(b: dict) -> dict:
    """الگوی «قبل و بعد».
    ورودی: b: dict؛ خروجی: dict.
    فراخوانی‌ها: _s، _grade.
    """
    fmt, an, var = b["format"], b["an"], b["variation"]
    mood = b["mood"] if b["mood"] != "auto" else "light"
    if an["subject"]["method"] == "alpha":             # کالای شفاف: هر دو نیمه روی سفید، وگرنه «قبل» سیاه و «بعد» شطرنجی می‌شد
        base = [_frame(b, cut=True, padding=17), _s("cutout", "c", "محصول", "محصول همان‌جا که هست", fit="keep"),
                _s("backdrop", "bg", "زمینهٔ سفید", "هر دو نیمه روی یک زمینه", style="solid", c0="#ffffff", c1="#ffffff"),
                _s("grade", "g", "نور و رنگ", "نیمهٔ «بعد» روشن‌تر و زنده‌تر", adjust={"exposure": 0.35, "contrast": 8, "vibrance": 24, "clarity": 14}, scope="all")]
    else:
        base = [_frame(b), _grade(an, mood, scope="photo", pop=1.6)]
    steps = [*base,
             _s("compare", "cmp", "قبل و بعد", "نیمهٔ راست اصل، نیمهٔ چپ ویرایش‌شده", labels=True, before="قبل", after="بعد")]
    if b["has_logo"]:
        steps.append(_s("logo", "lg", "لوگو", "لوگوی فروشگاه", position="bottom_center" if an["subject"]["method"] != "alpha" else "bl", size=0.14))
    return {"recipe": "before_after", "format": fmt, "mood": mood, "variation": var, "title": "قبل و بعد", "steps": steps}


def caption(b: dict) -> dict:
    """الگوی «کپشن‌دار» (متنِ زیرِ عکس).
    ورودی: b: dict؛ خروجی: dict.
    فراخوانی‌ها: _s، _grade، _headline_fonts، _text_steps، grid.class_of.
    """
    fmt, an, cp, var = b["format"], b["an"], b["copy"], b["variation"]
    mood = b["mood"] if b["mood"] != "auto" else ("auto", "warm", "vibrant")[var % 3]     # بی‌تیتر هم سه پیشنهاد باید فرق کنند: نورِ طبیعی، گرم، زنده
    staged = _staged(b) and an["subject"]["method"] == "alpha"     # عکسِ معمولی با زمینهٔ ساده همان عکس می‌ماند؛ فقط عکسِ شفاف صحنه می‌خواهد
    steps = [_frame(b, cut=staged) if staged or not _staged(b) else _frame(dict(b, studio=False)), *(_scene(b, mood) if staged else [_grade(an, mood, scope="photo")])]
    if cp["headline"] and staged:
        steps += _text_steps(cp, grid.class_of(fmt), variation=var, slot="right" if grid.class_of(fmt) == "wide" else "top",
                             align="right" if grid.class_of(fmt) == "wide" else "center", role=None)
    elif cp["headline"]:
        steps.append(_s("scrim", "sc", "سایهٔ خوانایی", "تیرگیِ نرم از سمتی که متن می‌نشیند", edge="auto", strength=(0.5, 0.62, 0.5)[var % 3], size=0.45))
        steps += _text_steps(cp, grid.class_of(fmt), variation=var, slot="auto", align="right" if var == 1 else "center", role=None)
    if b["has_logo"]:
        steps.append(_s("logo", "lg", "لوگو", "لوگوی فروشگاه", position="br", size=0.13))
    return {"recipe": "caption", "format": fmt, "mood": mood, "variation": var, "title": "عکس با متن", "steps": steps}


RECIPES = {
    "product_ad": {"title": "تبلیغ محصول", "help": "محصول روی زمینهٔ هماهنگ با رنگش، با تیتر، قیمت و دکمه", "fn": product_ad, "format": "square",
                   "fields": ["headline", "subline", "price", "cta"]},
    "sale_banner": {"title": "بنرِ تخفیف / حراج", "help": "نوارِ رنگی، تیترِ درشت و برچسبِ درصدِ تخفیف", "fn": sale_banner, "format": "square",
                    "fields": ["headline", "subline", "discount", "cta"]},
    "new_arrival": {"title": "محصولِ جدید", "help": "شیک و آرام با برچسبِ «جدید»", "fn": new_arrival, "format": "portrait",
                    "fields": ["headline", "subline", "badge"]},
    "story": {"title": "استوری", "help": "۹:۱۶ با رعایتِ حاشیهٔ امنِ استوری", "fn": story, "format": "story",
              "fields": ["headline", "subline", "price", "cta"]},
    "catalog_white": {"title": "عکسِ کاتالوگ (زمینهٔ سفید)", "help": "برای دیجی‌کالا، باسلام و کاتالوگ؛ بی متن", "fn": catalog_white, "format": "store",
                      "fields": []},
    "before_after": {"title": "قبل و بعد", "help": "نیمه‌نیمه، با برچسب‌ها", "fn": before_after, "format": "square", "fields": []},
    "price_tag": {"title": "برچسبِ قیمت", "help": "قیمتِ درشت (با قیمتِ قبلیِ خط‌خورده) روی عکس", "fn": price_tag, "format": "square",
                  "fields": ["headline", "price", "old_price", "discount"]},
    "caption": {"title": "عکس با شعار", "help": "یک جمله روی آرام‌ترین جای عکس", "fn": caption, "format": "square", "fields": ["headline", "subline"]},
}


def ui_list() -> list[dict]:
    """فهرستِ الگوها برای پنل (کلید، عنوان، راهنما، قالب‌ها). (فهرست)
    خروجی: list[dict].
    """
    return [{"key": k, "title": v["title"], "help": v["help"], "format": v["format"], "fields": v["fields"]} for k, v in RECIPES.items()]


def make_plan(recipe: str, brief: dict) -> dict:
    """الگو + یادداشتِ طراحی ⇒ برنامهٔ خام (هنوز وارسی نشده)."""
    spec = RECIPES.get(recipe) or RECIPES["caption"]
    b = dict(brief)
    b.setdefault("variation", 0)
    b["recipe"] = recipe
    b["copy"] = merged_copy(b)
    b["format"] = b.get("format") or spec["format"]
    if recipe == "story":
        b["format"] = "story"
    return spec["fn"](b)
