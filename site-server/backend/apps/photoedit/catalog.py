"""ابزارها و دستورهای خودکارِ «ادیتور عکس».

هر ابزار یک جا اجرا می‌شود:

* ``server`` — همین سرورِ سایت با Pillow: سبک، بی هوشِ مصنوعی، وقتی سرورِ پردازش خاموش است هم کار می‌کند
  (برش برای شبکه‌ها، اندازه، چرخش، رنگِ ساده، فیلترِ ساده، متن، لوگو، واترمارک، قالبِ خروجی).
* ``node`` — سرورِ پردازش با کیتِ PersianAiKit.Photo (کارِ ``photo.edit``؛ نسخهٔ ویرایشِ کیت = «recipe»):
  بهبودِ خودکارِ حرفه‌ای، فیلترهای کیت، ۵۸ لغزندهٔ Camera Raw، نویزگیری، شارپ، ترمیمِ لکه، حذف/تعویضِ پس‌زمینه
  (سبک یا BiRefNet)، قابِ مربعِ فروشگاه، بزرگ‌نماییِ Real-ESRGAN و ویرایشِ هوشمند با هوشِ مصنوعیِ بینا.

کلیدها، بازه‌ها و فیلترهای کیت از خودِ کدِ C# خوانده شده‌اند (kit_catalog.json ⇐ scripts/gen_photo_kit_catalog.py).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: CatalogError، kit، kit_params، kit_presets، tools، tool_list، recipe_list، normalize_curve، normalize_view
# و 8 مورد دیگر
# وابسته به: photoedit.layers، services.imaging.text_overlay
# توسط: photoedit.designer.build، photoedit.designer.grid، photoedit.designer.render، photoedit.designer.toolspec،
# photoedit.develop_np، photoedit.frames، photoedit.layers و 4 مورد دیگر
# آزمون‌ها: photoedit.tests، photoedit.tests_designer، photoedit.tests_frames، photoedit.tests_modes و 4 مورد دیگر
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path


class CatalogError(ValueError):
    """پارامتر یا ابزارِ نادرست — متنش برای کاربر است."""


@lru_cache(maxsize=1)
def kit() -> dict:
    """کاتالوگِ ابزارهای کیتِ عکس را از فایلِ kit_catalog.json می‌خواند. (نتیجه کَش می‌شود)
    خروجی: dict.
    برمی‌گرداند: json.loads ((Path (__file__).resolve ().parent / 'kit_catalog.json').read_text
    (encoding='utf-8'))
    """
    return json.loads((Path(__file__).resolve().parent / "kit_catalog.json").read_text(encoding="utf-8"))


def kit_params() -> dict:
    """پارامترهای کیت را بر اساسِ کلید.
    خروجی: dict.
    برمی‌گرداند: {p['key']: p for p in kit ()['params']}
    """
    return {p["key"]: p for p in kit()["params"]}


def kit_presets() -> dict:
    """پیش‌تنظیم‌های کیت را بر اساسِ کلید.
    خروجی: dict.
    برمی‌گرداند: {p['key']: p for p in kit ()['presets']}
    """
    return {p["key"]: p for p in kit()["presets"]}


SOCIAL_FORMATS = {
    "square": (1080, 1080, "مربع ۱:۱ (پستِ اینستاگرام)"),
    "portrait": (1080, 1350, "عمودی ۴:۵ (پستِ عمودی)"),
    "story": (1080, 1920, "۹:۱۶ (استوری، ریلز، شورتز)"),
    "landscape": (1200, 630, "افقی ۱٫۹۱:۱ (بنرِ سایت، تلگرام، لینک)"),
    "wide": (1920, 1080, "افقی ۱۶:۹ (یوتیوب، اسلاید)"),
    "store": (2000, 2000, "مربعِ ۲۰۰۰ (دیجی‌کالا، باسلام، ترب)"),
}


def _opt(*pairs):
    """فهرستِ گزینه‌های {value, label} از جفت‌ها.
    ورودی: *pairs؛ خروجی: list.
    برمی‌گرداند: [{'value': v, 'label': l} for (v, l) in pairs]
    """
    return [{"value": v, "label": l} for v, l in pairs]


def _num(key, title, lo, hi, default, step=1, unit="", help_=""):
    """تعریفِ پارامترِ عددی (کلید، عنوان، بازه، پیش‌فرض، گام، واحد، راهنما).
    ورودی: key، title، lo، hi، default، step = 1، unit = «»، …؛ خروجی: dict با کلیدهای
    key/title/type/min/max/default.
    """
    return {"key": key, "title": title, "type": "number", "min": lo, "max": hi, "default": default, "step": step,
            "unit": unit, "help": help_}


def _sel(key, title, options, default, help_=""):
    """تعریفِ پارامترِ انتخابی.
    ورودی: key، title، options، default، help_ = «»؛ خروجی: dict با کلیدهای
    key/title/type/options/default/help.
    برمی‌گرداند: {'key': key, 'title': title, 'type': 'select', 'options': options, 'default':
    default, 'help': help_}
    """
    return {"key": key, "title": title, "type": "select", "options": options, "default": default, "help": help_}


def _bool(key, title, default=False, help_=""):
    """تعریفِ پارامترِ بولی.
    ورودی: key، title، default = False، help_ = «»؛ خروجی: dict با کلیدهای
    key/title/type/default/help.
    برمی‌گرداند: {'key': key, 'title': title, 'type': 'bool', 'default': default, 'help': help_}
    """
    return {"key": key, "title": title, "type": "bool", "default": default, "help": help_}


def _text(key, title, default="", help_="", max_len=200):
    """تعریفِ پارامترِ متنی با سقفِ طول.
    ورودی: key، title، default = «»، help_ = «»، max_len = 200؛ خروجی: dict با کلیدهای
    key/title/type/default/help/max.
    برمی‌گرداند: {'key': key, 'title': title, 'type': 'text', 'default': default, 'help': help_,
    'max': max_len}
    """
    return {"key": key, "title": title, "type": "text", "default": default, "help": help_, "max": max_len}


def _color(key, title, default="#ffffff"):
    """تعریفِ پارامترِ رنگ.
    ورودی: key، title، default = «#ffffff»؛ خروجی: dict با کلیدهای key/title/type/default/help.
    برمی‌گرداند: {'key': key, 'title': title, 'type': 'color', 'default': default, 'help': ''}
    """
    return {"key": key, "title": title, "type": "color", "default": default, "help": ""}


POSITIONS = _opt(("br", "پایین، گوشهٔ راست"), ("bl", "پایین، گوشهٔ چپ"), ("tr", "بالا، گوشهٔ راست"),
                 ("tl", "بالا، گوشهٔ چپ"), ("center", "وسط"))


def _tools() -> list[dict]:
    """فهرستِ همهٔ ابزارهای ادیتور (کیت + ابزارهای سایت) با پارامترهایشان.
    خروجی: list[dict].
    فراخوانی‌ها: kit، _num، _sel، _bool، _color، _text.
    """
    presets = kit()["presets"]
    return [
        # ─────────────── سرورِ سایت (سبک)
        {"key": "auto_tone", "title": "نور و رنگِ خودکار (سبک)", "where": "server", "icon": "sparkle",
         "help": "کشیدنِ تیره‌ترین و روشن‌ترین بخش‌ها تا دو سرِ هیستوگرام، رفعِ رنگ‌زدگیِ کلی و روشن کردنِ عکسِ تیره — "
                 "بی سرورِ پردازش. نسخهٔ حرفه‌ای‌اش «بهبودِ خودکارِ حرفه‌ای» است.",
         "params": [_num("strength", "شدت", 0, 100, 70)]},
        {"key": "color", "title": "نور و رنگِ ساده", "where": "server", "icon": "sun",
         "help": "روشنی، کنتراست، اشباع، گرمی و تیزی — همان لغزنده‌های ساده‌ای که همه می‌شناسند.",
         "params": [_num("brightness", "روشنی", -100, 100, 0), _num("contrast", "کنتراست", -100, 100, 0),
                    _num("saturation", "اشباعِ رنگ", -100, 100, 0), _num("warmth", "گرمی (منفی = سرد)", -100, 100, 0),
                    _num("sharpness", "تیزی", 0, 100, 0)]},
        {"key": "look", "title": "فیلترِ ساده", "where": "server", "icon": "image",
         "help": "حال‌وهوای آماده روی سرورِ سایت. فیلترهای دقیق‌ترِ کیت در «فیلترِ حرفه‌ای» است.",
         "params": [_sel("style", "فیلتر", _opt(("vivid", "پرجلوه"), ("warm", "گرم"), ("cool", "سرد"), ("bw", "سیاه‌وسفید"),
                                                ("sepia", "قهوه‌ای (قدیمی)"), ("fade", "مات و ملایم")), "vivid"),
                    _num("strength", "شدت", 0, 100, 100)]},
        {"key": "rotate", "title": "چرخش، صاف کردن و قرینه", "where": "server", "icon": "refresh",
         "help": "چرخشِ ۹۰ درجه‌ای، صاف کردنِ افقِ کج (با بریدنِ گوشه‌های خالی) و قرینه.",
         "params": [_sel("turn", "چرخش", _opt(("0", "بی‌چرخش"), ("90", "۹۰° پادساعتگرد"), ("180", "۱۸۰°"),
                                               ("270", "۹۰° ساعتگرد")), "0"),
                    _num("straighten", "صاف کردن (درجه)", -15, 15, 0, 0.5, "°"),
                    _bool("flip_h", "قرینهٔ افقی"), _bool("flip_v", "قرینهٔ عمودی")]},
        {"key": "crop_format", "title": "برش برای شبکه‌ها", "where": "server", "icon": "image",
         "help": "اندازهٔ دقیقِ هر شبکه. «پر کردن» برش می‌زند (جای سوژه را خودش پیدا می‌کند)؛ «جا دادن» چیزی را نمی‌بُرد و "
                 "دورش را با نسخهٔ محوِ خودِ عکس، یک رنگ یا شفاف پر می‌کند. «قابِ مربعِ دلخواه» ضلعش را خودتان می‌گویید.",
         "params": [_sel("format", "قالب", _opt(*[(k, v[2]) for k, v in SOCIAL_FORMATS.items()],
                                               ("custom", "مربعِ دلخواه (ضلع به پیکسل)")), "square"),
                    _num("size", "ضلعِ قابِ دلخواه (پیکسل)", 200, 4000, 2000, 10, "px",
                         "فقط وقتی قالب «مربعِ دلخواه» است"),
                    _sel("fit", "روش", _opt(("cover", "پر کردن (برش)"), ("contain", "جا دادن (بی‌برش)")), "cover"),
                    _sel("focus", "سوژه کجاست", _opt(("smart", "خودکار"), ("center", "وسط"), ("top", "بالا"),
                                                    ("bottom", "پایین"), ("left", "چپ"), ("right", "راست")), "smart"),
                    _sel("fill", "پرکردنِ دور (جا دادن)", _opt(("blur", "محوِ خودِ عکس"), ("white", "سفید"),
                                                             ("black", "سیاه"), ("color", "رنگِ دلخواه"),
                                                             ("transparent", "شفاف")), "blur"),
                    _color("fill_color", "رنگِ دلخواه", "#f3f4f6"),
                    _num("padding", "حاشیه (فقط جا دادن)", 0, 40, 0, 1, "%",
                         "کالا تا (۱ − ۲×حاشیه) از قاب بزرگ می‌شود"),
                    {"key": "window", "title": "پنجرهٔ برش", "type": "window", "default": [],
                     "help": "[چپ، بالا، پهنا، ارتفاع] به کسری از عکسِ ورودی (فقط پر کردن)؛ اگر باشد جای «سوژه کجاست» را می‌گیرد "
                             "تا پیش‌نمایشِ مرورگر و خروجی یکی باشند."},
                    _sel("subject", "جای کالا در قابِ «جا دادن»", _opt(("", "کلِ عکس (همان‌طور که هست)"),
                                                                        ("auto", "کالا وسطِ قاب (خودکار)")), "",
                         "«کالا وسطِ قاب»: کالا (با همان تشخیصِ «سوژه (خودکار)») کامل و با حاشیهٔ «حاشیه» وسطِ قاب می‌نشیند؛ "
                         "بیرونِ عکس با «پرکردنِ دور» پر می‌شود. پیش‌فرض (کلِ عکس) همان رفتارِ قدیمی است."),
                    {"key": "view", "title": "جای دوربین", "type": "view", "default": [],
                     "help": "[بزرگ‌نمایی، مرکزِ x، مرکزِ y] (مرکز = کسری از عکسِ ورودی که وسطِ قاب می‌افتد)؛ فقط با «کالا وسطِ قاب». "
                             "اگر باشد جایگزینِ تشخیصِ خودکار می‌شود (کشیدنِ عکس در قاب، یا همان که مرورگر حساب کرده) تا پیش‌نمایش "
                             "و خروجی یکی باشند."}]},
        {"key": "crop_rect", "title": "برشِ دلخواه (مستطیل)", "where": "server", "icon": "image",
         "help": "هر ناحیه از عکس را با مختصاتِ نسبی ببُرید (چپ، بالا، پهنا، ارتفاع به درصدِ عکس). در حالتِ «دستی» "
                 "همین را با کشیدنِ قاب روی عکس می‌سازید.",
         "params": [_num("x", "از چپ (٪)", 0, 95, 0, 0.1, "%"), _num("y", "از بالا (٪)", 0, 95, 0, 0.1, "%"),
                    _num("w", "پهنا (٪)", 5, 100, 100, 0.1, "%"), _num("h", "ارتفاع (٪)", 5, 100, 100, 0.1, "%")]},
        {"key": "resize", "title": "تغییرِ اندازه", "where": "server", "icon": "image",
         "help": "ضلعِ بلندتر به پیکسل (کوچک کردن؛ بزرگ کردنِ واقعی با «بزرگ‌نماییِ هوشمند» روی سرورِ پردازش است).",
         "params": [_num("long_edge", "ضلعِ بلندتر (پیکسل)", 200, 8000, 1600, 10, "px")]},
        {"key": "text", "title": "متن روی عکس", "where": "server", "icon": "subtitles",
         "help": "متنِ فارسی با فونتِ وزیرمتن و چیدمانِ راست‌به‌چپِ درست (مدل‌های تصویر فارسی نمی‌نویسند؛ این‌جا خودِ برنامه "
                 "می‌نویسد).",
         "params": [_text("text", "متنِ اصلی", "", "مثلاً نامِ محصول یا «تخفیفِ ویژه»", 120),
                    _text("subtext", "خطِ دوم (اختیاری)", "", "مثلاً قیمت", 160),
                    _sel("position", "جا", _opt(("bottom", "پایین"), ("top", "بالا"), ("center", "وسط")), "bottom"),
                    _num("size", "اندازه (٪ عرض)", 2, 16, 6, 0.5, "%"),
                    _color("color", "رنگِ متن", "#ffffff"),
                    _sel("band", "زمینهٔ متن", _opt(("gradient", "سایهٔ تیره"), ("box", "کادرِ تیره"),
                                                    ("light", "کادرِ روشن"), ("none", "بی‌زمینه")), "gradient")]},
        {"key": "logo", "title": "لوگو", "where": "server", "icon": "image",
         "help": "لوگوی فروشگاه (از «پروفایل برند») یا هر عکسی از کتابخانه (PNG ِ شفاف بهتر است) در گوشهٔ عکس.",
         "params": [_sel("source", "کدام لوگو", _opt(("store", "لوگوی فروشگاه"), ("asset", "عکسی از کتابخانه")), "store"),
                    _num("asset", "شمارهٔ عکسِ کتابخانه", 0, 10 ** 9, 0, 1, "", "وقتی «عکسی از کتابخانه» است"),
                    _sel("position", "جا", POSITIONS, "br"),
                    _num("size", "اندازه (٪ عرض)", 5, 50, 18, 1, "%"), _num("opacity", "پیدایی", 10, 100, 90, 1, "%"),
                    _num("margin", "فاصله از لبه", 0, 15, 4, 0.5, "%")]},
        {"key": "watermark", "title": "واترمارکِ متنی", "where": "server", "icon": "shield",
         "help": "نامِ فروشگاه (یا هر متنی) کم‌رنگ روی عکس — گوشه‌ای یا تکرارشونده روی کلِ عکس تا عکس دزدیده نشود.",
         "params": [_text("text", "متن (خالی = نامِ فروشگاه)", "", "", 80),
                    _sel("mode", "حالت", _opt(("corner", "گوشه"), ("tiled", "تکرار روی کلِ عکس")), "corner"),
                    _sel("position", "جا (حالتِ گوشه)", POSITIONS, "bl"),
                    _num("size", "اندازه (٪ عرض)", 2, 15, 4, 0.5, "%"), _num("opacity", "پیدایی", 5, 100, 40, 1, "%"),
                    _color("color", "رنگ", "#ffffff")]},
        {"key": "export", "title": "قالب و حجمِ خروجی", "where": "server", "icon": "upload",
         "help": "JPEG برای عکس، PNG برای شفاف، WebP برای سایت؛ با «حداکثر حجم» کیفیت آن‌قدر پایین می‌آید که فایل جا شود.",
         "params": [_sel("format", "قالب", _opt(("jpeg", "JPEG"), ("png", "PNG (شفاف)"), ("webp", "WebP")), "jpeg"),
                    _num("quality", "کیفیت", 40, 100, 90), _num("max_kb", "حداکثر حجم (کیلوبایت، ۰ = آزاد)", 0, 20000, 0, 10, "KB")]},

        # ─────────────── سرورِ پردازش (کیتِ PersianAiKit.Photo)
        {"key": "kit_auto", "title": "بهبودِ خودکارِ حرفه‌ای", "where": "node", "icon": "sparkle",
         "help": "کیت عکس را اندازه می‌گیرد و خودش تعادلِ سفیدی، نوردهی، سیاه/سفید، روشنی‌ها/سایه‌ها، کنتراست، مه، وایبرنس، "
                 "نویز و شارپ را تنظیم می‌کند (تنظیمِ خودکارِ تُن، کنتراست و رنگ).",
         "params": []},
        {"key": "kit_preset", "title": "فیلترِ حرفه‌ای", "where": "node", "icon": "image",
         "help": "فیلترهای آمادهٔ کیت (مثلِ پریست‌های لایت‌روم).",
         "params": [_sel("preset", "فیلتر", [{"value": p["key"], "label": p["title"], "help": p["help"]}
                                             for p in presets if p["kind"] == "look"], "clean")]},
        {"key": "kit_adjust", "title": "تنظیمِ دستیِ حرفه‌ای (ظهورِ خام)", "where": "node", "icon": "settings",
         "help": "۵۸ لغزندهٔ کیت: نور، رنگ، رنگ‌به‌رنگ (HSL)، رنگ‌دهیِ سایه/روشنی، سطوح، بافت/وضوح/مه، شارپ و نویز، "
                 "وینیت و دانه، اعوجاجِ لنز.",
         "params": [{"key": "adjust", "title": "لغزنده‌ها", "type": "adjust", "default": {}, "help": ""},
                    {"key": "curve", "title": "منحنیِ تُن (Curves)", "type": "curve", "default": {}, "help": ""}]},
        {"key": "kit_denoise", "title": "نویزگیری", "where": "node", "icon": "sparkle",
         "help": "Non-Local Means ِ کیت روی روشنایی و رنگ — عکسِ شب و ISO بالا.",
         "params": [_num("luma", "نویزِ روشنایی", 0, 100, 40), _num("color", "نویزِ رنگ", 0, 100, 40)]},
        {"key": "kit_sharpen", "title": "شارپِ حرفه‌ای", "where": "node", "icon": "sparkle",
         "help": "ماسکِ غیرشارپ روی روشنایی با ماسکِ لبه (پوست و آسمان دست نمی‌خورد).",
         "params": [_num("amount", "مقدار", 0, 150, 50), _num("radius", "شعاع", 0.5, 3, 1, 0.1, "px"),
                    _num("masking", "فقط لبه‌ها", 0, 100, 30)]},
        {"key": "kit_heal", "title": "ترمیمِ لکه", "where": "node", "icon": "sparkle", "single": True,
         "help": "روی عکس کلیک کنید تا لکه، گرد یا خراشِ کوچک با اطرافش پر شود (Spot Healing). فقط برای یک عکس.",
         "params": [{"key": "spots", "title": "لکه‌ها", "type": "spots", "default": [], "help": ""}]},
        {"key": "kit_background", "title": "حذف یا تعویضِ پس‌زمینه", "where": "node", "icon": "image",
         "help": "«خودکار»: زمینهٔ ساده/استودیویی بی مدل (زیرِ یک ثانیه)، وگرنه هوشِ مصنوعیِ BiRefNet؛ لبه خودکار تمیز می‌شود "
                 "و سایهٔ نرمِ زیرِ کالا اختیاری است.",
         "params": [_sel("method", "روش", _opt(("auto", "خودکار"), ("quick", "سبک (زمینهٔ ساده)"),
                                               ("ai", "هوشِ مصنوعی (BiRefNet)")), "auto"),
                    _sel("bg", "زمینهٔ تازه", _opt(("white", "سفید"), ("transparent", "شفاف (PNG)"),
                                                  ("color", "رنگِ دلخواه")), "white"),
                    _color("color", "رنگِ دلخواه", "#f5f5f5"),
                    _num("shadow", "سایهٔ زیرِ کالا", 0, 100, 20),
                    _num("cleanup", "تمیزکاریِ لبه (−۱ = خودکار)", -1, 100, -1)]},
        {"key": "kit_square", "title": "قابِ مربعِ فروشگاه (کالا وسط)", "where": "node", "icon": "box",
         "help": "کالا وسطِ قابِ مربع با حاشیه (با حذفِ پس‌زمینه، کادرِ خودِ کالا؛ بی آن، کلِ عکس).",
         "params": [_num("long_edge", "ضلعِ قاب (پیکسل)", 500, 4000, 2000, 10, "px"),
                    _num("padding", "حاشیه", 0, 40, 6, 1, "%")]},
        {"key": "kit_upscale", "title": "بزرگ‌نماییِ هوشمند (Real-ESRGAN)", "where": "node", "icon": "sparkle",
         "help": "۲ یا ۴ برابر با بازسازیِ جزئیات (برای عکسِ کوچک یا فشرده). سقفِ خروجی ۴۰۹۶ پیکسل.",
         "params": [_sel("factor", "چند برابر", _opt(("2", "۲ برابر"), ("4", "۴ برابر")), "2")]},
        {"key": "kit_smart", "title": "ویرایشِ هوشمند با دستور", "where": "node", "icon": "bulb",
         "help": "بگویید چه می‌خواهید؛ هوشِ مصنوعیِ بینا عکس و اندازه‌گیری‌ها را می‌بیند و لغزنده‌ها را تنظیم می‌کند. اگر «اول لوکال» است و "
                 "سرورِ پردازش روشن است، روی سرورِ پردازش (کیت)؛ وگرنه از سرورِ سایت: اول متیس یا لوکال طبقِ «تنظیماتِ هوش مصنوعی» "
                 "و اگر هیچ‌کدام جواب نداد، فقط نور و رنگِ خودکارِ سبک.",
         "params": [_text("goal", "چه می‌خواهید؟", "", "مثلاً: گرم و روشن، مناسبِ اینستاگرامِ کافه", 300)]},

        # ─────────────── ابزارهای پنهانِ ادیتورِ حرفه‌ای (سرورِ سایت؛ در دستورها و پیشنهاد نمی‌آیند)
        {"key": "develop", "title": "ظهورِ عکس (لغزنده‌های کیت روی سرورِ سایت)", "where": "server", "icon": "settings", "hidden": True,
         "help": "همان ۵۸ لغزنده، منحنی و ترمیمِ لکه، با پورتِ numpy ِ موتورِ کیت روی سرورِ سایت — بی سرورِ پردازش.",
         "params": [{"key": "adjust", "title": "لغزنده‌ها", "type": "adjust", "default": {}, "help": ""},
                    {"key": "curve", "title": "منحنیِ تُن (Curves)", "type": "curve", "default": {}, "help": ""},
                    {"key": "spots", "title": "لکه‌ها", "type": "spots", "default": [], "help": ""}]},
        {"key": "compose", "title": "ترکیبِ لایه‌ها", "where": "server", "icon": "image", "hidden": True,
         "help": "لایه‌های پروژه (عکس، تصویر، متن، شکل، تنظیم، روتوش) با ماسک و حالتِ ترکیب روی عکسِ پایه.",
         "params": [_num("project", "شمارهٔ پروژه (برای ماسک‌ها)", 0, 10 ** 9, 0, 1),
                    {"key": "layers", "title": "لایه‌ها", "type": "layers", "default": [], "help": ""}]},
        {"key": "perspective", "title": "اصلاحِ پرسپکتیو", "where": "server", "icon": "image", "hidden": True,
         "help": "چهارضلعیِ دلخواه (نسبی) به مستطیل تبدیل می‌شود.",
         "params": [{"key": "tl", "title": "بالا-چپ", "type": "point", "default": [0, 0], "help": ""},
                    {"key": "tr", "title": "بالا-راست", "type": "point", "default": [1, 0], "help": ""},
                    {"key": "br", "title": "پایین-راست", "type": "point", "default": [1, 1], "help": ""},
                    {"key": "bl", "title": "پایین-چپ", "type": "point", "default": [0, 1], "help": ""}]},
        {"key": "liquify", "title": "مایع‌سازی (Liquify)", "where": "server", "icon": "refresh", "hidden": True,
         "help": "نقشهٔ جابه‌جاییِ پروژه (liquify.bin) روی عکسِ پایه اعمال می‌شود؛ بی نقشه، عکس دست‌نخورده می‌ماند.",
         "params": [_num("project", "شمارهٔ پروژه (برای نقشهٔ مایع‌سازی)", 0, 10 ** 9, 0, 1)]},
    ]


@lru_cache(maxsize=1)
def tools() -> dict:
    """ابزارها بر اساسِ کلید. (نتیجه کَش می‌شود)
    خروجی: dict.
    برمی‌گرداند: {t['key']: t for t in _tools ()}
    """
    return {t["key"]: t for t in _tools()}


def tool_list() -> list[dict]:
    """فهرستِ ابزارها. (فهرست)
    خروجی: list[dict].
    برمی‌گرداند: list (tools ().values ())
    """
    return list(tools().values())


# ───────────────────────────── دستورهای خودکار

def _o(tool, optional=False, on=True, **params):
    """یک گامِ دستور (ابزار + پارامترها + اختیاری‌بودن + روشن‌بودن) می‌سازد.
    ورودی: tool، optional = False، on = True، **params؛ خروجی: dict با کلیدهای
    tool/params/optional/on.
    برمی‌گرداند: {'tool': tool, 'params': params, 'optional': optional, 'on': on}
    """
    return {"tool": tool, "params": params, "optional": optional, "on": on}


RECIPES = [
    {"key": "suggest", "title": "پیشنهادِ خودکار", "help": "از روی اندازه‌گیریِ همان عکس: فقط آن‌چه لازم است.",
     "operations": []},
    {"key": "instagram_post", "title": "پستِ اینستاگرام", "help": "بهبودِ نور و رنگ + برشِ مربعِ ۱۰۸۰ با سوژه در کادر.",
     "operations": [_o("kit_auto", optional=True), _o("auto_tone", optional=True, on=False, strength=60),
                    _o("crop_format", format="square", fit="cover", focus="smart"),
                    _o("export", format="jpeg", quality=90)]},
    {"key": "instagram_portrait", "title": "پستِ عمودی (۴:۵)", "help": "بیشترین جای صفحه در فیدِ اینستاگرام: ۱۰۸۰×۱۳۵۰.",
     "operations": [_o("kit_auto", optional=True), _o("auto_tone", optional=True, on=False, strength=60),
                    _o("crop_format", format="portrait", fit="cover", focus="smart"),
                    _o("export", format="jpeg", quality=90)]},
    {"key": "story", "title": "استوری و ریلز (۹:۱۶)", "help": "۱۰۸۰×۱۹۲۰ بی بریدنِ محصول: دورِ عکس با نسخهٔ محوِ خودش پر می‌شود.",
     "operations": [_o("kit_auto", optional=True), _o("auto_tone", optional=True, on=False, strength=60),
                    _o("crop_format", format="story", fit="contain", fill="blur"),
                    _o("export", format="jpeg", quality=90)]},
    {"key": "product_white", "title": "عکسِ محصول با پس‌زمینهٔ سفید",
     "help": "همان «عکسِ فروشگاهیِ» کیت: پس‌زمینه برداشته، سفید با سایهٔ نرم، کالا وسطِ مربعِ ۲۰۰۰ با حاشیهٔ ۶٪، شارپ.",
     "operations": [_o("kit_adjust", adjust={"whites": 15, "clarity": 10, "vibrance": 10}),
                    _o("kit_sharpen", amount=40, radius=1, masking=40),
                    _o("kit_background", method="auto", bg="white", shadow=25, cleanup=-1),
                    _o("kit_square", long_edge=2000, padding=6),
                    _o("export", format="jpeg", quality=92)]},
    {"key": "product_transparent", "title": "کالا بی‌پس‌زمینه (PNG)", "help": "کالا روی زمینهٔ شفاف، برای طراحی و بنر.",
     "operations": [_o("kit_adjust", adjust={"clarity": 10}), _o("kit_sharpen", amount=35, radius=1, masking=30),
                    _o("kit_background", method="auto", bg="transparent", shadow=0, cleanup=-1),
                    _o("export", format="png", quality=90)]},
    {"key": "enhance", "title": "بهبودِ کیفیتِ حرفه‌ای", "help": "بهبودِ خودکارِ کیت + بزرگ‌نماییِ ×۲ برای عکسِ کوچک.",
     "operations": [_o("kit_auto"), _o("kit_upscale", optional=True, on=False, factor="2"),
                    _o("export", format="jpeg", quality=92)]},
    {"key": "banner", "title": "بنرِ سایت و تلگرام", "help": "افقیِ ۱۲۰۰×۶۳۰ با متنِ فارسی روی عکس.",
     "operations": [_o("kit_auto", optional=True), _o("auto_tone", optional=True, on=False, strength=60),
                    _o("crop_format", format="landscape", fit="cover", focus="smart"),
                    _o("text", text="", subtext="", position="bottom", size=6, color="#ffffff", band="gradient"),
                    _o("export", format="jpeg", quality=90)]},
    {"key": "quick_fix", "title": "اصلاحِ سریع (بی سرورِ پردازش)", "help": "نور و رنگِ خودکارِ سبک + کمی تیزی، همین حالا.",
     "operations": [_o("auto_tone", strength=70), _o("color", sharpness=25), _o("export", format="jpeg", quality=90)]},
    {"key": "brand", "title": "لوگو و واترمارک", "help": "لوگوی فروشگاه در گوشه؛ واترمارکِ متنی اختیاری.",
     "operations": [_o("logo", source="store", position="br", size=18, opacity=90, margin=4),
                    _o("watermark", optional=True, on=False, text="", mode="tiled", size=4, opacity=20),
                    _o("export", format="jpeg", quality=92)]},
    {"key": "smart", "title": "ویرایش با دستور (هوشِ مصنوعی)", "help": "بگویید چه می‌خواهید؛ هوشِ مصنوعیِ بینا تنظیم می‌کند — بی سرورِ پردازشِ روشن هم کار می‌کند (از سرورِ سایت).",
     "operations": [_o("kit_smart", goal=""), _o("export", format="jpeg", quality=92)]},
    {"key": "manual", "title": "دستی", "help": "ابزارها را خودتان یکی‌یکی اضافه کنید.", "operations": []},
    {"key": "designer", "title": "طراحِ خودکار", "help": "طراحی با دستور (الگو + لایه‌های قابل‌ویرایش).", "operations": []},
]
#: هر دستور در کدام «حالت» ِ ادیتور زندگی می‌کند: auto (یک‌کلیک)، prompt (نیمه‌خودکار با دستور)، manual (دستی)
RECIPE_MODE = {"smart": "prompt", "manual": "manual", "designer": "design"}
#: دستورهایی که کارِ سرورِ پردازششان یک مسیرِ جایگزین روی سرورِ سایت دارد (ویرایش با دستور: هوشِ مصنوعیِ بینا از سایت)
SITE_FALLBACK_RECIPES = {"smart"}
RECIPE_BY_KEY = {r["key"]: r for r in RECIPES}


def recipe_list() -> list[dict]:
    """فهرستِ دستورهای خودکارِ آماده (recipes) برای پنل. (فهرست)
    خروجی: list[dict].
    فراخوانی‌ها: normalize_params، tools.
    """
    out = []
    for r in RECIPES:
        ops = [dict(o, params=normalize_params(o["tool"], o["params"], strict=False)) for o in r["operations"]]
        out.append({"key": r["key"], "title": r["title"], "help": r["help"], "operations": ops,
                    "mode": RECIPE_MODE.get(r["key"], "auto"),
                    "needs_node": r["key"] not in SITE_FALLBACK_RECIPES
                    and any(tools()[o["tool"]]["where"] == "node" and not o["optional"] for o in ops)})
    return out


# ───────────────────────────── وارسیِ پارامترها

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _clamp(v, lo, hi, default):
    """عدد را در بازهٔ [lo, hi] می‌گیرد؛ ناخوانا ⇒ default.
    ورودی: v، lo، hi، default؛ خروجی: مقدارِ default | نتیجهٔ max.
    """
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x:  # NaN
        return default
    return max(lo, min(hi, x))


CURVE_CHANNELS = ("rgb", "red", "green", "blue")


def normalize_curve(v) -> dict:
    """{rgb|red|green|blue: [[ورودی، خروجی], …]} ⇐ نقطه‌های ۰ تا ۲۵۵، مرتب، بی تکرار، حداکثر ۱۶ نقطه؛ منحنیِ بی‌اثر (خطِ راست) دور ریخته می‌شود."""
    out: dict = {}
    if not isinstance(v, dict):
        return out
    for ch in CURVE_CHANNELS:
        pts = v.get(ch)
        if not isinstance(pts, (list, tuple)):
            continue
        clean: dict[float, float] = {}
        for pt in pts:
            if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                continue
            x, y = _clamp(pt[0], 0, 255, None), _clamp(pt[1], 0, 255, None)
            if x is None or y is None:
                continue
            clean.setdefault(round(x, 2), round(y, 2))
        ordered = sorted(clean.items())[:16]
        if len(ordered) >= 2 and any(abs(a - b) > 1e-6 for a, b in ordered):
            out[ch] = [[a, b] for a, b in ordered]
    return out


VIEW_ZOOM_MAX = 8.0    # بیشترین بزرگ‌نماییِ «جای دوربین» (قابِ جا دادن با کالا وسط)
VIEW_CENTER = (-1.0, 2.0)  # بازهٔ مرکزِ دوربین (کسری از عکس؛ بیرونِ [۰,۱] یعنی عکس از وسطِ قاب کنار رفته)
WINDOW_MIN = 0.02      # کمترین پهنا/ارتفاعِ پنجرهٔ برش (کسری از عکس)
WINDOW_SLACK = 1e-3    # خطای گردکردنِ مرورگر (x+w کمی بیش از ۱) پذیرفته و به لبه چسبانده می‌شود


def normalize_view(v) -> list:
    """جای دوربینِ قابِ «جا دادن» ``[zoom, cx, cy]`` ⇐ فهرستِ ۳ عددی (zoom ۴ رقم، مرکز ۵ رقم) یا ``[]`` (= بی‌دوربین).

    zoom به [۱، ۸]، مرکز به [−۱، ۲] می‌رود؛ هر مقدارِ غیرعددی/بولی/ناپایان ⇒ کلِ فهرست دور ریخته می‌شود."""
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        return []
    nums = []
    for item in v:
        if isinstance(item, bool):
            return []
        x = _clamp(item, -1e6, 1e6, None)
        if x is None:
            return []
        nums.append(x)
    zoom = min(VIEW_ZOOM_MAX, max(1.0, nums[0]))
    cx = min(VIEW_CENTER[1], max(VIEW_CENTER[0], nums[1]))
    cy = min(VIEW_CENTER[1], max(VIEW_CENTER[0], nums[2]))
    def rhu(x, nd):          # نیم به بالا، مثلِ Math.round ِ مرورگر (نه نیم به زوجِ round)
        """گردکردنِ «نیم به بالا» مثلِ Math.round ِ مرورگر.
        ورودی: x، nd.
        """
        k = 10 ** nd
        return math.floor(x * k + 0.5) / k

    return [rhu(zoom, 4), rhu(cx, 5), rhu(cy, 5)]


def normalize_window(v) -> list:
    """پنجرهٔ برشِ [x, y, w, h] به کسری از عکسِ ورودی ⇐ فهرستِ ۴ عددی (۶ رقم اعشار) یا ``[]`` (= بی‌پنجره).

    هر چهار عدد به ۰..۱ می‌رود؛ پهنا و ارتفاع ≥ ۰٫۰۲ و x+w ≤ ۱ و y+h ≤ ۱ باید باشد وگرنه کلِ پنجره دور ریخته می‌شود
    (نه این‌که نصفه‌نیمه درست شود). x+w تا ۰٫۰۰۱ بیش از ۱ (خطای گردکردنِ مرورگر) به لبه چسبانده می‌شود.
    """
    if not isinstance(v, (list, tuple)) or len(v) != 4:
        return []
    nums = []
    for item in v:
        if isinstance(item, bool):
            return []
        x = _clamp(item, 0.0, 1.0, None)
        if x is None:
            return []
        nums.append(x)
    x, y, w, h = nums
    if w < WINDOW_MIN or h < WINDOW_MIN:
        return []
    if x + w > 1 + WINDOW_SLACK or y + h > 1 + WINDOW_SLACK:
        return []
    w, h = min(w, 1.0 - x), min(h, 1.0 - y)
    if w < WINDOW_MIN or h < WINDOW_MIN:
        return []
    return [round(x, 6), round(y, 6), round(w, 6), round(h, 6)]


def normalize_params(tool_key: str, params: dict | None, *, strict: bool = True) -> dict:
    """پارامترها را به بازهٔ مجاز می‌برد؛ کلیدِ ناشناخته دور ریخته می‌شود."""
    spec = tools().get(tool_key)
    if spec is None:
        raise CatalogError(f"ابزارِ «{tool_key}» نیست.")
    params = params if isinstance(params, dict) else {}
    out = {}
    for p in spec["params"]:
        k, t, v = p["key"], p["type"], params.get(p["key"], p["default"])
        if t == "number":
            x = _clamp(v, p["min"], p["max"], p["default"])
            out[k] = int(round(x)) if float(p.get("step", 1)).is_integer() else round(x, 3)
        elif t == "select":
            allowed = [o["value"] for o in p["options"]]
            v = str(v)
            if v not in allowed:
                if strict and k in params:
                    raise CatalogError(f"«{p['title']}» در «{spec['title']}» باید یکی از {', '.join(allowed)} باشد.")
                v = p["default"]
            out[k] = v
        elif t == "bool":
            out[k] = v in (True, 1, "1", "true", "True", "on")
        elif t == "text":
            out[k] = str(v or "").strip()[: p.get("max", 200)]
        elif t == "color":
            out[k] = v if isinstance(v, str) and _HEX.match(v) else p["default"]
        elif t == "adjust":
            catalog = kit_params()
            adj = {}
            for key, val in (v or {}).items() if isinstance(v, dict) else []:
                c = catalog.get(key)
                if c is None:
                    continue
                x = _clamp(val, c["min"], c["max"], c["default"])
                if abs(x - c["default"]) > 1e-9:
                    adj[key] = round(x, 3)
            out[k] = adj
        elif t == "curve":
            out[k] = normalize_curve(v)
        elif t == "layers":
            from . import layers as layers_mod

            lst = v if isinstance(v, list) else []
            out[k] = layers_mod.normalize_layers(lst, base="one") if (lst or strict) else []
        elif t == "point":
            d = p["default"]
            out[k] = ([round(_clamp(v[0], -1, 2, d[0]), 5), round(_clamp(v[1], -1, 2, d[1]), 5)]
                      if isinstance(v, (list, tuple)) and len(v) >= 2 else list(d))
        elif t == "spots":
            spots = []
            for s in (v or [])[:60] if isinstance(v, list) else []:
                if isinstance(s, dict):
                    spots.append({"x": round(_clamp(s.get("x"), 0, 1, 0.5), 4), "y": round(_clamp(s.get("y"), 0, 1, 0.5), 4),
                                  "r": round(_clamp(s.get("r"), 0.002, 0.2, 0.02), 4)})
            out[k] = spots
        elif t == "window":
            out[k] = normalize_window(v)
        elif t == "view":
            out[k] = normalize_view(v)
    if tool_key == "kit_preset" and out.get("preset") not in kit_presets():
        out["preset"] = "clean"
    return out


#: ترتیبِ قراردادیِ نسخهٔ ۲ برای کارهای سرورِ سایت: «قاب» (هندسه ⇐ برشِ شبکه‌ها) اول، بعد رنگ، بعد لایه‌ها و روکش‌ها
#: روی بومِ نهایی، آخرش اندازه و خروجی. ابزارهای رنگ پیش از compose می‌آیند تا متنِ سفید رنگ نخورد.
SERVER_ORDER_V2 = ("develop", "liquify", "perspective", "rotate", "crop_rect", "crop_format", "auto_tone", "look",
                   "color", "compose", "text", "logo", "watermark", "resize", "export")
_RANK_V2 = {k: i for i, k in enumerate(SERVER_ORDER_V2)}
#: نسخهٔ ترتیب که روی ``PhotoEdit.stats["order"]`` نشان می‌خورد (نبودنش ⇐ ۱ = ترتیبِ قدیمی)
ORDER_CURRENT = 2


def normalize_operations(ops, order: int = ORDER_CURRENT) -> list[dict]:
    """[{tool, params, on?}] ⇐ فقط آن‌هایی که روشن‌اند، با پارامترهای وارسی‌شده؛ کارهای سرورِ پردازش اول.

    ``order=2`` (پیش‌فرض، برای کارِ تازه): کارهای سرورِ سایت به ترتیبِ ``SERVER_ORDER_V2`` پایدار مرتب می‌شوند
    (هم‌رده‌ها به ترتیبِ فراخواننده)، ``export`` همیشه آخر. ``order=1``: ترتیبِ فراخواننده دقیقاً مثلِ قدیم
    (فقط export آخر) — برای ساختِ دوبارهٔ نسخه‌های قدیمی.
    """
    if not isinstance(ops, list):
        raise CatalogError("operations باید فهرست باشد.")
    if len(ops) > 30:
        raise CatalogError("بیشتر از ۳۰ کار در یک نسخه نمی‌شود.")
    clean = []
    for o in ops:
        if not isinstance(o, dict):
            raise CatalogError("هر کار باید {tool, params} باشد.")
        if o.get("on") is False:
            continue
        key = str(o.get("tool") or "")
        params = normalize_params(key, o.get("params"))
        if key == "kit_smart" and not params["goal"]:
            raise CatalogError("برای «ویرایشِ هوشمند» بنویسید چه می‌خواهید.")
        if key == "text" and not (params["text"] or params["subtext"]):
            raise CatalogError("برای «متن روی عکس» متن بنویسید (یا این کار را بردارید).")
        if key == "kit_heal" and not params["spots"]:
            raise CatalogError("برای «ترمیمِ لکه» روی عکس کلیک کنید تا لکه‌ها علامت بخورند.")
        item = {"tool": key, "params": params}
        reason = str(o.get("reason") or "").strip()
        if reason:
            item["reason"] = reason[:300]
        clean.append(item)
    node = [o for o in clean if tools()[o["tool"]]["where"] == "node"]
    server = [o for o in clean if tools()[o["tool"]]["where"] == "server"]
    if sum(1 for o in node if o["tool"] == "kit_smart") > 1:
        raise CatalogError("«ویرایشِ هوشمند» یک بار کافی است.")
    exports = [o for o in server if o["tool"] == "export"]
    body = [o for o in server if o["tool"] != "export"]
    if int(order or 1) >= 2:
        mid = _RANK_V2["compose"]
        body.sort(key=lambda o: _RANK_V2.get(o["tool"], mid))    # sort پایدار است
    server = body + exports[-1:]   # قالبِ خروجی همیشه آخر
    return node + server


def split(ops: list[dict]) -> tuple[list[dict], list[dict]]:
    """عملیات را به دو دسته (روی گره، روی سایت) تقسیم می‌کند.
    ورودی: ops: list[dict]؛ خروجی: tuple[list[dict], list[dict]].
    """
    node = [o for o in ops if tools()[o["tool"]]["where"] == "node"]
    return node, [o for o in ops if tools()[o["tool"]]["where"] == "server"]


def titles(ops: list[dict]) -> list[str]:
    """عنوانِ فارسیِ ابزارهای یک فهرستِ عملیات.
    ورودی: ops: list[dict]؛ خروجی: list[str].
    برمی‌گرداند: [tools ()[o['tool']]['title'] for o in ops if o['tool'] in tools ()]
    """
    return [tools()[o["tool"]]["title"] for o in ops if o["tool"] in tools()]


# ───────────────────────────── کارهای کیت ⇐ یک «نسخهٔ ویرایش» (recipe) برای photo.edit

def kit_payload(node_ops: list[dict], *, has_server_after: bool, final_format: str | None = None) -> dict:
    """همهٔ کارهای کیت در یک کارِ photo.edit: {"recipe": {...}, "auto": bool, "goal": str}.

    کیت ترتیبِ خودش را دارد (مثلِ Camera Raw: لکه ⇐ نور و رنگ ⇐ … ⇐ پس‌زمینه ⇐ قاب)، پس ترتیبِ کارها این‌جا مهم
    نیست. خروجیِ کیت اگر کارِ سرورِ سایت دنبالش است JPEG با کیفیتِ ۹۵ (یا PNG وقتی شفاف است) — فشرده‌سازیِ دوباره
    دیده نمی‌شود و آپلودِ سرورِ پردازش کوچک می‌ماند.
    """
    recipe: dict = {}
    adjust: dict = {}
    payload: dict = {}
    transparent = False
    for o in node_ops:
        t, p = o["tool"], o["params"]
        if t == "kit_auto":
            payload["auto"] = True
        elif t == "kit_preset":
            recipe["preset"] = p["preset"]
        elif t == "kit_adjust":
            adjust.update(p["adjust"])
            if p.get("curve"):
                recipe["curve"] = (recipe.get("curve") or {}) | p["curve"]
        elif t == "kit_denoise":
            adjust.update({"noiseLuma": p["luma"], "noiseColor": p["color"]})
        elif t == "kit_sharpen":
            adjust.update({"sharpen": p["amount"], "sharpenRadius": p["radius"], "sharpenMasking": p["masking"]})
        elif t == "kit_heal":
            recipe["spots"] = p["spots"]
        elif t == "kit_background":
            color = {"white": "#ffffff", "transparent": "transparent"}.get(p["bg"], p["color"])
            transparent = color == "transparent"
            recipe["background"] = {"remove": True, "method": p["method"], "color": color,
                                    "cleanup": p["cleanup"], "shadow": p["shadow"]}
        elif t == "kit_square":
            out = recipe.setdefault("output", {})
            out.update({"square": True, "longEdge": p["long_edge"], "padding": round(p["padding"] / 100, 3)})
        elif t == "kit_upscale":
            recipe.setdefault("output", {})["upscale"] = int(p["factor"])
        elif t == "kit_smart":
            payload["goal"] = p["goal"]
    if adjust:
        recipe["adjust"] = adjust
    out = recipe.setdefault("output", {})
    if transparent:
        out.update({"format": "png", "quality": 95})
    elif has_server_after or not final_format:
        out.update({"format": "jpeg", "quality": 95})
    else:
        out.update({"format": final_format if final_format in ("jpeg", "png", "webp") else "jpeg", "quality": 92})
    payload["recipe"] = recipe
    return payload


# ───────────────────────────── پیشنهاد از روی اندازه‌گیری

def suggest(facts: dict, findings: list[dict], *, node_online: bool) -> list[dict]:
    """کارهای لازم برای همین عکس، هر کدام با دلیلش. کارِ سرورِ پردازش وقتی خاموش است تیک نمی‌خورد (جایگزینِ سبک دارد)."""
    what = {f["what"]: f for f in findings}
    ops: list[dict] = []

    def add(tool, reason, optional=False, on=True, **params):
        """یک گامِ پیشنهادی (ابزار، دلیل، پارامترِ normalize‌شده) به فهرستِ پیشنهادها می‌افزاید.
        ورودی: tool، reason، optional = False، on = True، **params.
        """
        ops.append({"tool": tool, "params": normalize_params(tool, params, strict=False), "reason": reason,
                    "optional": optional, "on": on})

    tone = [k for k in ("dark", "bright", "flat", "cast", "clipped") if k in what]
    if tone or "noisy" in what:
        why = "، ".join(what[k]["note"] for k in tone + (["noisy"] if "noisy" in what else []))
        add("kit_auto", why + " ⇐ کیت نور، رنگ و نویز را با هم درست می‌کند.", optional=True, on=node_online)
        add("auto_tone", why + " ⇐ نسخهٔ سبک روی همین سرور" + ("" if not node_online else " (اگر نمی‌خواهید منتظرِ سرورِ پردازش بمانید)"),
            optional=True, on=not node_online, strength=75 if "dark" in what or "flat" in what else 60)
    if "blurry" in what:
        add("kit_sharpen", what["blurry"]["note"] + " ⇐ شارپِ لبه‌ها.", optional=True, on=node_online,
            amount=60, radius=1.2, masking=35)
        add("color", what["blurry"]["note"] + " ⇐ تیزیِ سبک روی همین سرور.", optional=True, on=not node_online, sharpness=40)
    if "small" in what:
        add("kit_upscale", what["small"]["note"] + " ⇐ بزرگ‌نماییِ هوشمند ×۲.", optional=True, on=node_online, factor="2")
    if "plain_bg" in what:
        add("kit_background", what["plain_bg"]["note"] + " ⇐ اگر عکسِ محصول است، زمینهٔ سفیدِ تمیز.", optional=True, on=False,
            method="auto", bg="white", shadow=20)
    if "huge" in what:
        add("resize", what["huge"]["note"] + " ⇐ کوچک‌تر برای وب و شبکه‌ها.", long_edge=2400)
    add("export", "قالبِ خروجی", format="png" if facts.get("has_alpha") else "jpeg", quality=90)
    return ops


# ───────────────────────────── آنچه کیت/هوشِ مصنوعی انتخاب کرد ⇐ کارهای قابل‌ویرایش

def _fa(text: str) -> str:
    """عدد را با رقم‌های فارسی (ابزارِ text_overlay) می‌نویسد.
    ورودی: text: str؛ خروجی: str.
    """
    from services.imaging.text_overlay import to_persian_digits

    return to_persian_digits(str(text))


def _num_text(v: float) -> str:
    """عدد را تا ۲ رقم گرد می‌کند و به متنِ کوتاه تبدیل می‌کند (بدونِ صفرِ اضافه).
    ورودی: v: float؛ خروجی: str.
    """
    v = round(float(v), 2)
    return _fa(("%+g" % v).replace("-", "−"))


def steps_from_kit_recipe(recipe: dict | None) -> list[dict]:
    """«نسخهٔ ویرایش»ی که کیت واقعاً به کار برد (خودکار یا انتخابِ هوشِ مصنوعی) ⇐ کارهای جدا، هرکدام با دلیلش،
    تا کاربر هرکدام را خاموش یا اصلاح کند و دوباره بسازد (بی‌این‌که هوشِ مصنوعی دوباره صدا زده شود).

    فقط چیزهایی که «ظاهرِ عکس» را عوض می‌کنند؛ قالب و کیفیتِ خروجی و اندازه با «قالب و حجمِ خروجی» جدا می‌ماند.
    """
    if not isinstance(recipe, dict) or not recipe:
        return []
    steps: list[dict] = []

    def add(tool: str, params: dict, title: str | None, reason: str, group: str = ""):
        """یک گامِ دستورِ کیت را با پارامترِ normalize‌شده و دلیل به فهرستِ گام‌ها می‌افزاید.
        ورودی: tool: str، params: dict، title: str | None، reason: str، group: str = «».
        """
        p = normalize_params(tool, params, strict=False)
        steps.append({"tool": tool, "params": p, "title": title or tools()[tool]["title"], "reason": reason,
                      "where": tools()[tool]["where"], "on": True, "group": group})

    preset = recipe.get("preset")
    if preset in kit_presets():
        info = kit_presets()[preset]
        add("kit_preset", {"preset": preset}, f"فیلتر: {info['title']}", info["help"], "preset")
    adjust = recipe.get("adjust") if isinstance(recipe.get("adjust"), dict) else {}
    params = kit_params()
    groups = {g["key"]: g for g in kit()["groups"]}
    by_group: dict[str, dict] = {}
    for key, val in adjust.items():
        c = params.get(key)
        if c is None:
            continue
        x = _clamp(val, c["min"], c["max"], c["default"])
        if abs(x - c["default"]) > 1e-9:
            by_group.setdefault(c["group"], {})[key] = round(x, 3)
    for gkey in [g["key"] for g in kit()["groups"]]:
        sub = by_group.get(gkey)
        if not sub:
            continue
        bits = [f"{params[k]['title']} {_num_text(v)}" for k, v in list(sub.items())[:6]]
        more = f" و {_fa(len(sub) - 6)} مورد دیگر" if len(sub) > 6 else ""
        add("kit_adjust", {"adjust": sub}, f"{groups[gkey]['title']}", "، ".join(bits) + more, gkey)
    curve = normalize_curve(recipe.get("curve"))
    if curve:
        add("kit_adjust", {"curve": curve}, "منحنیِ تُن (Curves)", "منحنیِ " + "، ".join(curve) + " تغییر کرده", "curve")
    spots = recipe.get("spots")
    if isinstance(spots, list) and spots:
        add("kit_heal", {"spots": spots}, None, f"{_fa(len(spots))} لکه ترمیم می‌شود", "spots")
    bg = recipe.get("background") if isinstance(recipe.get("background"), dict) else None
    if bg and bg.get("remove"):
        color = str(bg.get("color") or "#ffffff").lower()
        kind = "transparent" if color == "transparent" else "white" if color == "#ffffff" else "color"
        add("kit_background", {"method": bg.get("method", "auto"), "bg": kind, "color": color if kind == "color" else "#f5f5f5",
                               "shadow": bg.get("shadow", 0), "cleanup": bg.get("cleanup", -1)}, None,
            "پس‌زمینه برداشته می‌شود", "background")
    out = recipe.get("output") if isinstance(recipe.get("output"), dict) else {}
    if out.get("square"):
        add("kit_square", {"long_edge": out.get("longEdge") or 2000, "padding": round(float(out.get("padding", 0.06)) * 100)}, None,
            "کالا وسطِ قابِ مربع", "square")
    if int(out.get("upscale") or 1) > 1:
        add("kit_upscale", {"factor": str(int(out["upscale"]))}, None, "بزرگ‌نماییِ هوشمند", "upscale")
    return steps
