"""کاتالوگِ سبک‌های «استودیوی موشن» — منبعِ یگانه (motion/remotion/src/styles.generated.json از همین ساخته می‌شود).

هر سبک یک «سامانهٔ بصری» است، نه یک تعویضِ رنگ: پالت + فونت (لاتین و فارسی) + پس‌زمینه + بافت + افکتِ متن + شکلِ کارت +
تزئین + زبانِ حرکت (فنر، تأخیر، گام‌به‌گام) + گذارِ بین صحنه‌ها. موتورِ Remotion (motion/remotion) فقط این پارامترها را
می‌خواند؛ پس سبکِ تازه = یک ردیف در این فایل، بدونِ کدِ تازهٔ ویدیو.

نام‌های «الهام‌گرفته از …» فقط الهامِ زیبایی‌شناختی‌اند: هیچ شخصیت، لوگو یا دارایی‌ای از آن استودیوها کپی نمی‌شود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: S، styles، get، public_list، export_json، write_generated
# وابسته به: motion.catalog_looks، motion.custom
# توسط: motion.ai، motion.buildlib، motion.custom، motion.custom_ai، motion.director_bridge،
# motion.management.commands.motion_style_audit، motion.motionlib و 11 مورد دیگر
# آزمون‌ها: motion.tests_api، motion.tests_audit، motion.tests_catalog، motion.tests_custom و 8 مورد دیگر
from __future__ import annotations

import json
from pathlib import Path

#: مقدارهایی که موتور می‌شناسد (آزمونِ یکپارچگی با آن‌ها می‌سنجد)
BG_KINDS = (
    "solid", "linear", "radial", "bands", "grid", "dots", "stripes", "checker", "paper", "notebook", "whiteboard", "chalk",
    "halftone", "mesh", "lowpoly", "stained", "isocubes", "isogrid", "studs", "hills", "clouds", "nightsky", "skyline", "sunset",
    "wood", "bricks", "blinds", "parchment", "wash", "newsprint", "arcs", "fans", "girih", "constellation", "hud", "towers",
    "studio", "spotlight", "layers", "rays", "noise",
    # from InstAI's looks (docs/motion/looks-from-instai-fa.md): motion/remotion/src/looks.tsx
    "mosaic", "ornament", "waves", "holo", "doubleexp", "tiltshift", "cloth",
)
DECOR_KINDS = (
    "confetti", "sparkles", "pixels", "corners", "bubbles", "shapes", "blobs", "speed", "burst", "rain", "smoke", "gears",
    "splats", "bars", "birds", "petals", "doodles", "stickman", "orbs", "cubes", "letterbox", "flare", "dust", "particles",
    "frame", "bauhaus", "shine", "grain",
    "kawaii",
)
TEX_KINDS = (
    "grain", "halftone", "scanlines", "crosshatch", "paper", "dither", "vignette", "bloom", "chalkdust", "flicker", "scratches",
    "vhs", "crt", "stitch",
)
TEXT_FX = (
    "plain", "outline", "hard", "outline-hard", "long", "extrude", "neon", "neon-outline", "neon-tube", "chrome", "gold",
    "gradient", "emboss", "clay", "chalk", "hand", "pencil", "ink", "glitch", "misregister", "stamp", "sticker", "pixel", "fold",
    "cel", "retro", "engrave", "phosphor", "vhs", "marker", "cutout", "felt", "glass", "brick", "softglow", "spray",
)
ENTER_KINDS = (
    "pop", "rise", "drop", "slide", "wipe", "type", "scan", "flip", "unfold", "spin", "blur", "bloom", "stamp", "swing", "build",
    "glitch", "sweep", "squash", "zoompunch", "float", "slam", "lightup", "grow", "fade",
)
TRANS_KINDS = (
    "cut", "fade", "dip", "slide", "push", "cover", "wipe", "wipe-diag", "zoom", "iris", "curtain", "flip", "spin", "whip",
    "glitch", "roll", "blocks", "flash", "ink",
)
SCENE_TYPES = ("title", "list", "quote", "stat", "compare", "product", "logo", "app", "cta")

GROUPS = {
    "digital": "دیجیتال و رترو",
    "cartoon": "کارتونی و تصویرسازی",
    "craft": "دست‌ساز و کاغذی",
    "dimensional": "سه‌بعدی و عمق‌دار",
    "graphic": "گرافیک و تایپوگرافی",
    "cinematic": "سینمایی و حال‌وهوایی",
    "lines": "خط و طرح",
    "painted": "نقاشی و چاپِ دستی",
}

PAL_KEYS = ("bg", "bg2", "ink", "paper", "accent", "accent2", "accent3", "muted")


def _pal(s: str) -> dict:
    """رشتهٔ پالت (فاصله‌جدا: زمینه، متن، تأکید، ...) را به dict تبدیل می‌کند.
    ورودی: s: str؛ خروجی: dict.
    """
    parts = s.split()
    assert len(parts) == 8, s
    return dict(zip(PAL_KEYS, parts))


def S(id, fa, en, group, pal, font, bg, text, *, shape=None, decor=None, tex=None, motion=None, trans=("fade", 16), fx=None,
      bg2=None, inspired=None, about="", tags=(), fits=""):
    """یک سبکِ کاتالوگ را با شناسه، نام‌ها، گروه، پالت، فونت، پس‌زمینه و متن می‌سازد.
    ورودی: id، fa، en، group، pal، font، bg، …؛ خروجی: مقدارِ row.
    فراخوانی‌ها: _pal.
    """
    f = {"latin": "vazirmatn", "fa": "vazirmatn", "weight": 700, "body_latin": None, "body_fa": None, "case": "none", "track": 0,
         "lh": 1.3}
    f.update(font)
    sh = {"radius": 16, "border": 0, "shadow": "soft", "fill": "paper"}
    sh.update(shape or {})
    m = {"enter": "pop", "spring": [14, 140, 0.9], "stagger": 6, "stepFps": None, "wobble": 0, "cam": None}
    m.update(motion or {})
    if isinstance(m["spring"], tuple):
        m["spring"] = list(m["spring"])
    row = {
        "id": id, "name_fa": fa, "name_en": en, "inspired": inspired, "group": group, "about": about, "tags": list(tags),
        "palette": _pal(pal), "font": f, "bg": bg, "bg2": bg2, "tex": tex or [], "text": text, "shape": sh,
        "decor": decor or [], "motion": m, "trans": {"kind": trans[0], "frames": trans[1]}, "fx": fx or {},
    }
    if fits:
        row["fits"] = fits          # «برای چه فروشگاهی مناسب است» — فقط سبک‌هایی که دارند (سی سبکِ تازه از InstAI)
    return row


STYLES = [
    # ───────────────────────────── دیجیتال و رترو
    S("pixel-art", "پیکسل‌آرت", "Pixel Art", "digital",
      "#1a1c2c #29366f #f4f4f4 #f4f4f4 #ffcd75 #41a6f6 #ef7d57 #94b0c2",
      {"latin": "press-start-2p", "fa": "vazirmatn", "weight": 900, "track": 0.02, "lh": 1.45},
      {"kind": "bands", "from": "bg2", "to": "bg", "n": 12},
      {"fx": "pixel", "shadow": "accent3"},
      shape={"radius": 0, "border": 6, "bc": "ink", "shadow": "hard", "sc": "bg", "offset": 8, "fill": "bg2", "clip": "notch", "badgeRound": False},
      decor=[{"kind": "pixels", "n": 26, "colors": ["accent", "accent2", "accent3"]}, {"kind": "sparkles", "n": 8, "colors": ["accent", "paper"]}],
      tex=[{"kind": "scanlines", "gap": 6, "opacity": 0.18}, {"kind": "dither", "size": 3, "opacity": 0.06}],
      motion={"enter": "pop", "spring": (14, 260, 0.7), "stagger": 5, "stepFps": 8}, trans=("blocks", 14), fx={"pixel": 5},
      about="بلوک‌های پیکسلی، آسمانِ پله‌ای، سایهٔ سخت و حرکتِ ۸ فریم‌بر‌ثانیه مثلِ بازیِ ۱۶ بیتی.", tags=("بازی", "رترو", "۱۶بیت")),

    S("ps2-style", "سبکِ پلی‌استیشن ۲", "PS2 Style", "digital",
      "#02030c #0b1d52 #e8f0ff #dbe7ff #5aa9ff #9ad1ff #ffffff #6e86b8",
      {"latin": "space-grotesk", "fa": "vazirmatn", "weight": 500, "case": "upper", "track": 0.16},
      {"kind": "towers", "n": 16, "color": "accent", "op": 0.3, "base": "bg", "bg2": "bg2"},
      {"fx": "softglow", "glow": "accent"},
      shape={"radius": 6, "border": 2, "bc": "accent2", "shadow": "glow", "sc": "accent", "fill": "glass"},
      decor=[{"kind": "particles", "n": 40, "colors": ["accent", "accent2", "paper"]}, {"kind": "dust", "n": 30}],
      tex=[{"kind": "bloom", "color": "accent", "opacity": 0.22, "at": "50% 60%"},
           {"kind": "grain", "opacity": 0.06, "blend": "screen", "rgb": [255, 255, 255]}, {"kind": "vignette", "opacity": 0.5}],
      motion={"enter": "blur", "spring": (24, 70, 1.2), "stagger": 9, "cam": {"zoom": 0.06, "pan": [0, -14]}}, trans=("fade", 22),
      inspired="منوی روشنِ کنسولِ نسلِ ۶", about="برج‌های شفافِ آبی در تاریکی، ذره‌های شناور و نوشتهٔ نرم و درخشان؛ حالوهوای منوی کنسول‌های اوایلِ دههٔ ۲۰۰۰.",
      tags=("کنسول", "نوستالژی")),

    S("glitch-art", "گلیچ‌آرت", "Glitch Art", "digital",
      "#050505 #14001f #f5f5f5 #f5f5f5 #00f0ff #ff2bd6 #f7ff00 #7a7a8c",
      {"latin": "space-grotesk", "fa": "vazirmatn", "weight": 700, "case": "upper", "track": 0.04},
      {"kind": "noise", "base": "bg", "colors": ["accent", "accent2", "paper"], "bars": 14, "rate": 10, "grain": 0.2},
      {"fx": "glitch", "a": "accent", "b": "accent2", "amp": 10},
      shape={"radius": 0, "border": 3, "bc": "accent", "shadow": "glow", "sc": "accent2", "fill": "bg2"},
      decor=[{"kind": "speed", "mode": "h", "n": 18, "color": "accent", "rate": 10}],
      tex=[{"kind": "scanlines", "gap": 4, "opacity": 0.25, "roll": True}, {"kind": "flicker", "opacity": 0.08}],
      motion={"enter": "glitch", "spring": (22, 200, 0.8), "stagger": 4, "stepFps": 15}, trans=("glitch", 14), fx={"chroma": 6},
      about="تصویرِ خراب‌شده: جداشدنِ رنگ‌ها، نوارهای نویز و پرش‌های ناگهانی.", tags=("خراب", "فناوری")),

    S("cyberpunk", "سایبرپانک", "Cyberpunk", "digital",
      "#0a0614 #2a0a4a #f2eaff #f2eaff #ff2a8a #00e5ff #ffe600 #8a6fb5",
      {"latin": "orbitron", "fa": "kufam", "weight": 900, "case": "upper", "track": 0.04},
      {"kind": "skyline", "sky": ["bg", "bg2"], "bld": "bg", "neon": True, "layers": 3, "speed": 10},
      {"fx": "neon", "glow": "accent2", "core": "paper"},
      shape={"radius": 4, "border": 2, "bc": "accent2", "shadow": "glow", "sc": "accent2", "fill": "bg", "extra": "corner"},
      decor=[{"kind": "rain", "n": 70, "color": "accent2", "angle": 14}],
      tex=[{"kind": "scanlines", "gap": 4, "opacity": 0.12}, {"kind": "bloom", "color": "accent", "opacity": 0.15}, {"kind": "vignette", "opacity": 0.5}],
      motion={"enter": "slide", "spring": (20, 170, 0.9), "stagger": 6}, trans=("glitch", 14), fx={"chroma": 3},
      about="شهرِ شبانهٔ نئونی با باران، پنجره‌های روشن و رنگ‌های صورتی و فیروزه‌ای.", tags=("نئون", "شهر")),

    S("synthwave", "سینت‌ویو", "Synthwave", "digital",
      "#1a0536 #3d0e6b #ffe9ff #ffe9ff #ff3ea5 #00e5ff #ff9a3c #b58ae0",
      {"latin": "righteous", "fa": "lalezar", "weight": 400, "case": "upper", "track": 0.03},
      {"kind": "sunset", "sky": ["bg", "bg2", "accent"], "sun": ["accent3", "accent"], "floor": "grid", "line": "accent2", "floorBase": "bg", "horizon": 0.66, "speed": 90, "veil": 0.62, "veilColor": "bg"},
      {"fx": "chrome", "edge": "bg"},
      shape={"radius": 14, "border": 3, "bc": "accent2", "shadow": "glow", "sc": "accent", "fill": "bg"},
      decor=[{"kind": "sparkles", "n": 10, "colors": ["paper", "accent2"]}],
      tex=[{"kind": "bloom", "color": "accent2", "opacity": 0.2}, {"kind": "scanlines", "gap": 4, "opacity": 0.08}, {"kind": "vignette", "opacity": 0.35}],
      motion={"enter": "sweep", "spring": (22, 130, 1), "stagger": 7, "cam": {"zoom": 0.05}}, trans=("slide", 18),
      about="خورشیدِ راه‌راه، کفِ شبکه‌ایِ در حالِ حرکت و نوشتهٔ کرومیِ دههٔ ۸۰.", tags=("دههٔ۸۰", "نئون")),

    S("vaporwave", "ویپورویو", "Vaporwave", "digital",
      "#f6c9ff #7fe9e0 #2b1460 #fff4fe #ff71ce #01cdfe #b967ff #8a6bd1",
      {"latin": "vt323", "fa": "vazirmatn", "weight": 700, "track": 0.03},
      {"kind": "sunset", "sky": ["accent3", "accent", "bg"], "sun": ["accent2", "paper"], "floor": "checker", "fa": "accent", "fb": "accent2", "horizon": 0.6, "speed": 70, "veil": 0.8, "veilColor": "bg"},
      {"fx": "hard", "color": "ink", "shadow": "accent", "depth": 5},
      shape={"radius": 0, "border": 4, "bc": "ink", "shadow": "hard", "sc": "accent2", "offset": 9, "fill": "paper", "extra": "titlebar", "bar": "accent3"},
      decor=[{"kind": "shapes", "n": 10, "kinds": ["tri", "ring", "cross", "half"], "colors": ["accent2", "accent3", "accent", "ink"], "spin": 10}],
      tex=[{"kind": "grain", "opacity": 0.08, "blend": "overlay"}, {"kind": "scanlines", "gap": 4, "opacity": 0.06}],
      motion={"enter": "pop", "spring": (14, 130, 0.9), "stagger": 8, "cam": {"zoom": 0.04}}, trans=("wipe", 16),
      about="پاستلیِ صورتی و فیروزه‌ای، کفِ شطرنجی و پنجره‌های سیستم‌عاملِ قدیمی.", tags=("پاستلی", "نوستالژی")),

    S("retro-terminal", "ترمینالِ رترو", "Retro Terminal", "digital",
      "#020a04 #04210b #3dff6b #b8ffc9 #3dff6b #ffd34d #ff5d5d #1f8a3a",
      {"latin": "vt323", "fa": "vazirmatn", "weight": 500},
      {"kind": "radial", "from": "bg2", "to": "bg", "at": "50% 45%"},
      {"fx": "phosphor"},
      shape={"radius": 0, "border": 2, "bc": "accent", "shadow": "glow", "sc": "accent", "fill": "none"},
      decor=[{"kind": "frame", "mode": "double", "color": "accent"}],
      tex=[{"kind": "crt"}, {"kind": "scanlines", "gap": 4, "opacity": 0.18, "roll": True}, {"kind": "flicker", "opacity": 0.06}],
      motion={"enter": "type", "spring": (40, 260, 1), "stagger": 4}, trans=("cut", 0),
      about="متنِ سبزِ فسفری روی صفحهٔ سیاه با خطوطِ اسکن و تایپِ حرف‌به‌حرف.", tags=("کد", "ترمینال")),

    S("vhs-tape", "نوارِ ویدیوی VHS", "VHS Tape", "digital",
      "#10121f #231a3d #f5f5f5 #f5f5f5 #ff3d81 #19e3ff #ffe14d #7f86a8",
      {"latin": "vt323", "fa": "vazirmatn", "weight": 700, "case": "upper"},
      {"kind": "noise", "base": "bg", "colors": ["accent2", "accent", "paper"], "bars": 10, "rate": 8, "grain": 0.25},
      {"fx": "vhs"},
      shape={"radius": 0, "border": 3, "bc": "paper", "shadow": "none", "fill": "bg2"},
      decor=[{"kind": "frame", "mode": "double", "color": "accent2"}],
      tex=[{"kind": "vhs", "opacity": 0.35}, {"kind": "scanlines", "gap": 4, "opacity": 0.12}, {"kind": "flicker", "opacity": 0.06}],
      motion={"enter": "glitch", "spring": (22, 180, 0.9), "stagger": 4, "stepFps": 15}, trans=("roll", 12), fx={"chroma": 3.5},
      about="رنگ‌پریدگیِ نوار، خطوطِ ردیابی و پرشِ تصویرِ دهه‌های ۸۰ و ۹۰.", tags=("نوستالژی", "ویدیو")),

    S("sci-fi-hud", "رابطِ علمی‌تخیلی (HUD)", "Sci-Fi HUD", "digital",
      "#020b14 #06243a #d6f6ff #d6f6ff #19d3ff #ffb020 #ff4d6d #3c7a99",
      {"latin": "orbitron", "fa": "kufam", "weight": 700, "case": "upper", "track": 0.08},
      {"kind": "hud", "base": "bg", "bg2": "bg2", "line": "accent", "sweep": "accent2"},
      {"fx": "softglow", "glow": "accent"},
      shape={"radius": 0, "border": 2, "bc": "accent", "shadow": "glow", "sc": "accent", "fill": "none", "extra": "corner"},
      decor=[{"kind": "corners", "color": "accent"}, {"kind": "particles", "n": 20, "colors": ["accent"]}],
      tex=[{"kind": "scanlines", "gap": 4, "opacity": 0.1}, {"kind": "bloom", "color": "accent", "opacity": 0.14}, {"kind": "vignette", "opacity": 0.4}],
      motion={"enter": "scan", "spring": (34, 200, 1), "stagger": 6}, trans=("wipe", 12),
      about="حلقه‌های رادار، خطوطِ اسکن و قاب‌های فنیِ فیروزه‌ای.", tags=("آینده", "فناوری")),

    S("particles", "ذره‌ها", "Particles", "digital",
      "#060812 #121a3a #f0f4ff #f0f4ff #7cf5ff #b28bff #ff8bd1 #6f7fb5",
      {"latin": "space-grotesk", "fa": "vazirmatn", "weight": 700},
      {"kind": "constellation", "base": "bg", "bg2": "bg2", "n": 70, "link": 230, "dot": "accent", "line": "accent2"},
      {"fx": "softglow", "glow": "accent"},
      shape={"radius": 20, "border": 1, "bc": "accent2", "shadow": "glow", "sc": "accent2", "fill": "glass"},
      decor=[{"kind": "particles", "n": 40, "colors": ["accent", "accent2", "accent3"]}],
      tex=[{"kind": "bloom", "color": "accent", "opacity": 0.1}, {"kind": "grain", "opacity": 0.04, "blend": "screen", "rgb": [255, 255, 255]}],
      motion={"enter": "bloom", "spring": (26, 90, 1.1), "stagger": 8}, trans=("fade", 20),
      about="نقطه‌های شناور که با خطوطِ نازک به هم وصل می‌شوند؛ شبکه و داده.", tags=("داده", "فناوری")),

    S("aurora", "شفقِ گرادیانی", "Aurora Gradient", "digital",
      "#050b1a #0b2a4a #f2fbff #f2fbff #34e0a1 #6a5cff #ff6ad5 #8fb3c9",
      {"latin": "space-grotesk", "fa": "vazirmatn", "weight": 700},
      {"kind": "mesh", "base": "bg", "blobs": ["accent", "accent2", "accent3", "bg2"], "speed": 0.22, "size": 0.85, "op": 0.7},
      {"fx": "gradient", "a": "accent", "b": "accent3", "angle": 100},
      shape={"radius": 24, "border": 1, "bc": "rgba(255,255,255,0.25)", "shadow": "soft", "fill": "glass"},
      decor=[{"kind": "particles", "n": 30, "colors": ["accent", "paper"]}],
      tex=[{"kind": "grain", "opacity": 0.05, "blend": "screen", "rgb": [255, 255, 255]}, {"kind": "vignette", "opacity": 0.35}],
      motion={"enter": "rise", "spring": (24, 90, 1.2), "stagger": 9}, trans=("fade", 22),
      about="لکه‌های رنگیِ شناور روی زمینهٔ تیره و نوشتهٔ گرادیانی؛ مدرن و نرم.", tags=("مدرن", "گرادیان")),

    # ───────────────────────────── کارتونی و تصویرسازی
    S("comic-art", "کمیک‌آرت", "Comic Art", "cartoon",
      "#ffe94d #ffd21a #111111 #ffffff #e63946 #1d6fe0 #ffffff #444444",
      {"latin": "bangers", "fa": "lalezar", "weight": 400, "case": "upper", "track": 0.03},
      {"kind": "halftone", "base": "bg", "dot": "#ffb300", "size": 30},
      {"fx": "outline-hard", "color": "ink", "stroke_c": "paper", "sw": 7, "depth": 8},
      shape={"radius": 0, "border": 7, "bc": "ink", "shadow": "hard", "sc": "ink", "offset": 10, "fill": "paper", "tilt": 1.2},
      decor=[{"kind": "speed", "n": 30, "color": "paper"}, {"kind": "burst", "color": "paper", "stroke": "ink", "spikes": 16, "r": 0.5, "cy": 0.46}],
      tex=[{"kind": "halftone", "color": "ink", "size": 18, "opacity": 0.06}, {"kind": "grain", "opacity": 0.05}],
      motion={"enter": "pop", "spring": (9, 190, 0.7), "stagger": 5}, trans=("wipe-diag", 12),
      about="نقطه‌چینِ چاپی، خطِ ضخیمِ سیاه، انفجارهای زرد و حبابِ کلمات.", tags=("کمیک", "کارتون")),

    S("pop-art", "پاپ‌آرت", "Pop Art", "cartoon",
      "#ffffff #ffe000 #111111 #ffffff #ff1f6d #00a6ff #ffe000 #444444",
      {"latin": "luckiest-guy", "fa": "lalezar", "weight": 400, "track": 0.02},
      {"kind": "halftone", "base": "bg2", "dot": "accent", "size": 40, "maskA": 1, "maskB": 0.85},
      {"fx": "outline-hard", "color": "ink", "stroke_c": "paper", "sw": 7, "depth": 8},        # dark letters with a white edge on the yellow dots (white letters on yellow measured 1.3:1)
      shape={"radius": 0, "border": 8, "bc": "ink", "shadow": "hard", "sc": "accent", "offset": 10, "fill": "paper", "tilt": 1.5},
      decor=[{"kind": "shapes", "n": 8, "kinds": ["circle", "tri", "cross"], "colors": ["accent", "accent2", "ink"], "outline": True, "size": 1.2}],
      tex=[{"kind": "halftone", "color": "accent2", "size": 26, "opacity": 0.1}],
      motion={"enter": "slam", "spring": (12, 190, 0.8), "stagger": 4}, trans=("blocks", 14),
      about="رنگ‌های تخت و پرانرژی با نقطه‌های بزرگِ چاپی و حاشیهٔ سیاه.", tags=("هنرِ مدرن", "رنگارنگ")),

    S("flat-vector", "وکتورِ تخت", "Flat Vector", "cartoon",
      "#fdf3e7 #f9dcc4 #26304f #ffffff #ff6b6b #4ecdc4 #ffd166 #8d93a8",
      {"latin": "nunito", "fa": "vazirmatn", "weight": 900},
      {"kind": "solid", "c": "bg", "alt": "bg2"},
      {"fx": "plain"},
      shape={"radius": 28, "shadow": "none", "fill": "paper"},
      decor=[{"kind": "blobs", "n": 5, "colors": ["accent2", "accent3", "accent"], "op": 0.32, "size": 1}],
      motion={"enter": "pop", "spring": (13, 150, 0.9), "stagger": 6}, trans=("slide", 16),
      about="شکل‌های ساده، رنگ‌های تختِ گرم و لبه‌های گرد؛ خوانا و دوستانه.", tags=("ساده", "مدرن")),

    S("flat-2d", "تختِ دوبعدی با سایهٔ بلند", "Flat 2D", "cartoon",
      "#1b9aaa #0f6e7a #ffffff #ffffff #ffc857 #e9724c #06d6a0 #b7e4e9",
      {"latin": "inter", "fa": "kufam", "weight": 900},
      {"kind": "stripes", "a": "bg", "b": "bg2", "w": 140, "angle": 35, "move": 30},
      {"fx": "long", "shadow": "bg2", "depth": 28, "color": "paper"},
      shape={"radius": 12, "shadow": "long", "sc": "bg2", "fill": "paper"},
      decor=[{"kind": "shapes", "n": 12, "kinds": ["circle", "tri", "half"], "colors": ["accent", "accent2", "accent3"]}],
      motion={"enter": "slide", "spring": (22, 170, 1), "stagger": 6}, trans=("push", 16),
      about="بلوک‌های رنگی، سایهٔ بلندِ ۴۵ درجه و حرکتِ لغزنده.", tags=("تخت", "گرافیک")),

    S("corporate-memphis", "ممفیسِ سازمانی", "Corporate Memphis", "cartoon",
      "#f7efe8 #efd9ff #2b2350 #ffffff #7c5cff #ff8fab #ffd23f #8c84b0",
      {"latin": "nunito", "fa": "baloo-bhaijaan-2", "weight": 800},
      {"kind": "linear", "from": "bg", "to": "bg2", "angle": 200},
      {"fx": "plain"},
      shape={"radius": 34, "shadow": "soft", "fill": "paper"},
      decor=[{"kind": "blobs", "n": 6, "colors": ["accent", "accent2", "accent3"], "op": 0.3, "size": 1.1},
             {"kind": "shapes", "n": 8, "kinds": ["ring", "cross", "dots", "squiggle"], "colors": ["ink"], "size": 0.8, "spin": 6}],
      motion={"enter": "pop", "spring": (16, 130, 0.95), "stagger": 7}, trans=("slide", 18),
      inspired="سبکِ تصویرسازیِ شرکت‌های فناوری", about="لکه‌های رنگیِ بزرگ و فرم‌های ارگانیک؛ همان حالوهوای تصویرسازیِ سایت‌های شرکتی.", tags=("شرکتی", "ملایم")),

    S("memphis", "ممفیس (دههٔ ۸۰)", "Memphis", "cartoon",
      "#fff7e6 #ffd9f0 #111111 #ffffff #ff4fa3 #00c2b8 #ffd400 #6b6b6b",
      {"latin": "archivo-black", "fa": "kufam", "weight": 900},
      {"kind": "dots", "base": "bg", "dot": "accent", "size": 44, "r": 5},
      {"fx": "hard", "color": "ink", "shadow": "accent", "depth": 7},
      shape={"radius": 0, "border": 5, "bc": "ink", "shadow": "hard", "sc": "accent2", "offset": 10, "fill": "paper", "tilt": 1.5},
      decor=[{"kind": "shapes", "n": 20, "colors": ["accent", "accent2", "accent3", "ink"], "outline": True, "spin": 20}],
      bg2={"kind": "stripes", "a": "bg", "b": "bg2", "w": 34, "angle": -30},
      motion={"enter": "swing", "spring": (11, 120, 0.9), "stagger": 6}, trans=("spin", 16),
      about="خط‌های موجی، مثلث و نقطه‌ها روی زمینهٔ روشن؛ گروهِ ممفیسِ ایتالیا.", tags=("دههٔ۸۰", "رنگارنگ")),

    S("cartoon-network-inspired", "کارتونیِ تلویزیونی", "Cartoon TV Style", "cartoon",
      "#19c3b1 #ff5fa2 #1a1a1a #ffffff #ffe14d #ff5fa2 #7a5cff #0b6d63",
      {"latin": "luckiest-guy", "fa": "lalezar", "weight": 400},
      {"kind": "checker", "a": "bg", "b": "#13a898", "size": 110, "move": 20},
      {"fx": "outline-hard", "color": "accent", "stroke_c": "ink", "sw": 7, "depth": 8},
      shape={"radius": 28, "border": 7, "bc": "ink", "shadow": "hard", "sc": "ink", "offset": 9, "fill": "paper", "tilt": 1.8},
      decor=[{"kind": "shapes", "n": 12, "kinds": ["circle", "tri", "cross", "half"], "colors": ["accent", "accent2", "accent3"], "outline": True, "spin": 24}],
      motion={"enter": "squash", "spring": (8, 170, 0.7), "stagger": 5, "cam": {"zoom": 0.04}}, trans=("spin", 14),
      inspired="کارتونِ تلویزیونیِ مدرن", about="خطِ یکنواختِ ضخیم، رنگ‌های اشباع، شکل‌های بامزه و فشرده‌شدن/کشیده‌شدنِ حرکت.", tags=("کارتون", "شاد")),

    S("anime-inspired", "انیمه", "Anime", "cartoon",
      "#4aa8ff #bfe6ff #12294d #ffffff #ff5e8a #ffd93d #7c5cff #1c3b6b",
      {"latin": "londrina-solid", "fa": "lalezar", "weight": 900, "track": 0.01},
      {"kind": "clouds", "sky": ["bg", "bg2"], "cloud": "paper", "shadow": "#a8d4f5", "crisp": True, "n": 8, "band": 0.6, "speed": 1.4},
      {"fx": "outline-hard", "color": "ink", "stroke_c": "paper", "sw": 7, "depth": 6},
      shape={"radius": 20, "border": 5, "bc": "muted", "shadow": "hard", "sc": "muted", "fill": "paper", "tilt": -1},
      decor=[{"kind": "speed", "n": 26, "color": "paper", "rate": 12}, {"kind": "petals", "n": 16, "colors": ["#ffc2d9", "paper"]},
             {"kind": "sparkles", "n": 10, "glow": True, "colors": ["accent2", "paper"]}],
      tex=[{"kind": "bloom", "color": "paper", "opacity": 0.25, "at": "70% 20%"}, {"kind": "vignette", "opacity": 0.15}],
      motion={"enter": "zoompunch", "spring": (12, 200, 0.8), "stagger": 5, "cam": {"zoom": 0.08}}, trans=("whip", 10),
      inspired="انیمهٔ ژاپنی", about="آسمانِ آبی با ابرهای تیز، خطوطِ سرعت، گلبرگ و ضربهٔ زومِ دراماتیک.", tags=("ژاپنی", "پرانرژی")),

    S("ghibli-inspired", "نقاشیِ افسانه‌ای (الهام از جیبلی)", "Ghibli-style", "cartoon",
      "#9fd8ef #f6f1d9 #1f3a3d #fffbea #e07a5f #3d8361 #f2cc8f #5f7f7a",
      {"latin": "caveat", "fa": "mirza", "weight": 700},
      {"kind": "hills", "sky": ["bg", "bg2"], "colors": ["#a8d5a2", "accent2", "#2f5d46"], "layers": 4, "parallax": 1.4, "speed": 7, "sun": True, "sunColor": "paper", "amp": 0.06},
      {"fx": "plain", "color": "ink"},
      shape={"radius": 26, "shadow": "soft", "fill": "paper"},
      decor=[{"kind": "birds", "n": 3, "color": "ink"}, {"kind": "petals", "n": 12, "colors": ["paper", "#f6d1da"]}, {"kind": "dust", "n": 25}],
      tex=[{"kind": "paper", "opacity": 0.25}, {"kind": "grain", "opacity": 0.08}, {"kind": "bloom", "color": "paper", "opacity": 0.15}],
      motion={"enter": "float", "spring": (28, 70, 1.3), "stagger": 11, "cam": {"zoom": 0.07, "pan": [-26, -6]}}, trans=("fade", 26),
      inspired="استودیو جیبلی", about="تپه‌های سبز و آسمانِ نرم، پرنده و گلبرگ؛ کند، گرم و نقاشی‌وار.", tags=("نقاشی", "طبیعت")),

    S("disney-inspired", "افسانهٔ شبانه (الهام از دیزنی)", "Fairy-tale Classic", "cartoon",
      "#0b1445 #2b3a99 #fff4d6 #fff4d6 #ffd34d #7fd1ff #ff8fd0 #9fb0ff",
      {"latin": "cinzel", "fa": "aref-ruqaa", "weight": 900, "track": 0.04},
      {"kind": "nightsky", "from": "bg", "to": "bg2", "stars": 110, "castle": True, "moon": True, "bld": "#050a28", "win": "accent"},
      {"fx": "gold"},
      shape={"radius": 22, "border": 3, "bc": "accent", "shadow": "glow", "sc": "accent", "fill": "bg2", "extra": "corner"},
      decor=[{"kind": "sparkles", "n": 18, "glow": True, "colors": ["accent", "paper", "accent2"]}],
      tex=[{"kind": "bloom", "color": "accent", "opacity": 0.15, "at": "50% 70%"}, {"kind": "vignette", "opacity": 0.3}],
      motion={"enter": "float", "spring": (24, 80, 1.2), "stagger": 9}, trans=("iris", 22),
      inspired="دیزنیِ کلاسیک", about="آسمانِ پرستاره، قصرِ سیاه‌نما، حروفِ طلایی و ذره‌های جادویی؛ گذارِ دایره‌ایِ کلاسیک.", tags=("افسانه", "جادو")),

    S("stickman", "آدمِ چوبی", "Stickman", "cartoon",
      "#fbfaf5 #f0eee3 #1a1a1a #ffffff #e63946 #1d7fd6 #2a9d4a #8a8a80",
      {"latin": "caveat", "fa": "lemonada", "weight": 700},
      {"kind": "notebook", "base": "bg", "line": "accent2", "margin": "accent"},
      {"fx": "hand", "color": "ink"},
      shape={"radius": 0, "border": 4, "bc": "ink", "shadow": "none", "fill": "none", "filter": "url(#nm-rough)"},
      decor=[{"kind": "stickman", "color": "ink", "mode": "walk", "size": 1}],
      motion={"enter": "pop", "spring": (16, 180, 0.9), "stagger": 9, "stepFps": 8, "wobble": 5}, trans=("slide", 14),
      about="دفترچهٔ خط‌دار با آدمِ چوبیِ در حالِ راه‌رفتن و خطِ لرزانِ ماژیک؛ حرکتِ فریم‌به‌فریمِ کارتونیِ ساده.", tags=("توضیحی", "ساده")),

    # ───────────────────────────── دست‌ساز و کاغذی
    S("chalkboard", "تختهٔ گچی", "ChalkBoard", "craft",
      "#26382f #1d2b24 #f3f1e6 #f3f1e6 #ffd966 #8fd3f4 #f4a6c0 #9fb3a8",
      {"latin": "gloria-hallelujah", "fa": "lemonada", "weight": 500},
      {"kind": "chalk", "base": "bg"},
      {"fx": "chalk", "color": "ink"},
      shape={"radius": 14, "border": 4, "bc": "ink", "dash": True, "shadow": "none", "fill": "none", "filter": "url(#nm-chalk)"},
      decor=[{"kind": "doodles", "color": "accent2", "sw": 5}],
      tex=[{"kind": "chalkdust", "opacity": 0.2}],
      motion={"enter": "wipe", "spring": (30, 140, 1), "stagger": 9, "stepFps": 12, "wobble": 5}, trans=("wipe", 14),
      about="تختهٔ سبزِ کلاس با قابِ چوبی، نوشتهٔ گچیِ ناهموار و پاک‌کردنِ دست‌ساز.", tags=("آموزشی", "کلاس")),

    S("whiteboard", "وایت‌برد", "Whiteboard", "craft",
      "#f4f6f8 #e6eaee #1d3fa6 #ffffff #e5383b #2a9d4a #111111 #5f6b7a",
      {"latin": "patrick-hand", "fa": "lemonada", "weight": 700},
      {"kind": "whiteboard", "base": "paper"},
      {"fx": "marker", "color": "ink", "hi": "#ffe066"},
      shape={"radius": 10, "border": 3, "bc": "muted", "shadow": "soft", "fill": "paper"},
      decor=[{"kind": "doodles", "color": "accent", "sw": 6, "arrow": True}],
      tex=[{"kind": "grain", "opacity": 0.04}],
      motion={"enter": "slide", "spring": (22, 170, 1.0), "stagger": 8, "wobble": 2}, trans=("push", 16),
      about="ماژیکِ آبی روی وایت‌بردِ قاب‌دار با هایلایتِ زرد؛ کارت‌های سفید که روان می‌لغزند؛ مثلِ ارائه‌ٔ جلسه.", tags=("آموزشی", "ارائه")),

    S("pencil-sketch", "طرحِ مداد", "Pencil Sketch", "craft",
      "#f5f2ea #e9e4d6 #3a3a3a #fffdf7 #6b6b6b #9a9a9a #c9a66b #8c8c8c",
      {"latin": "architects-daughter", "fa": "lemonada", "weight": 500},
      {"kind": "paper", "base": "bg", "fiber": 0.6},
      {"fx": "pencil", "color": "ink"},
      shape={"radius": 6, "border": 3, "bc": "ink", "shadow": "none", "fill": "none", "filter": "url(#nm-rough)"},
      decor=[{"kind": "doodles", "color": "ink", "sw": 3, "op": 0.75}],
      tex=[{"kind": "crosshatch", "color": "ink", "opacity": 0.06}, {"kind": "paper", "opacity": 0.3}, {"kind": "grain", "opacity": 0.08}],
      motion={"enter": "wipe", "spring": (30, 110, 1.1), "stagger": 10, "stepFps": 8, "wobble": 3}, trans=("wipe", 18),
      about="خطِ مدادِ خاکستری، سایه‌زنیِ هاشور و لرزشِ خطِ دست.", tags=("طراحی", "ظریف")),

    S("paper-collage", "کولاژِ کاغذ", "Paper Collage", "craft",
      "#d9c7a3 #efe6d2 #1f1b16 #faf5e9 #d94f3d #2f6f73 #f2b84b #7a6a52",
      {"latin": "abril-fatface", "fa": "lalezar", "weight": 400},
      {"kind": "paper", "base": "bg", "fiber": 0.7},
      {"fx": "cutout", "color": "ink"},
      shape={"radius": 2, "shadow": "float", "fill": "paper", "clip": "torn", "extra": "tape", "tilt": 1.5},
      decor=[{"kind": "shapes", "n": 10, "kinds": ["circle", "half", "tri"], "colors": ["accent", "accent2", "accent3"], "size": 1.3, "spin": 4}],
      tex=[{"kind": "grain", "opacity": 0.12}, {"kind": "paper", "opacity": 0.25}],
      motion={"enter": "slide", "spring": (26, 130, 1), "stagger": 8, "stepFps": 8}, trans=("slide", 14),
      about="تکه‌های پاره‌شدهٔ کاغذ، نوارچسب و حروفِ بریده‌شده مثلِ نامهٔ باج‌گیری.", tags=("دست‌ساز", "کولاژ")),

    S("papercraft", "کاغذبُری لایه‌ای", "Papercraft", "craft",
      "#fdf0d5 #c6d8d3 #2b2d42 #ffffff #f4978e #84a98c #f6bd60 #8d99ae",
      {"latin": "fredoka", "fa": "baloo-bhaijaan-2", "weight": 700},
      {"kind": "layers", "base": "bg", "colors": ["accent3", "accent", "accent2", "muted"], "n": 5, "veil": 0.7, "veilColor": "bg"},
      {"fx": "emboss", "color": "ink"},
      shape={"radius": 22, "shadow": "float", "fill": "paper"},
      decor=[{"kind": "dust", "n": 20, "color": "paper"}],
      tex=[{"kind": "paper", "opacity": 0.2}],
      motion={"enter": "rise", "spring": (22, 90, 1.1), "stagger": 9, "cam": {"zoom": 0.05, "pan": [0, -10]}}, trans=("curtain", 20),
      about="لایه‌های کاغذیِ موج‌دار با سایهٔ نرم؛ مثلِ کاغذبُریِ سه‌لایه.", tags=("کاغذ", "پاستلی")),

    S("origami", "اوریگامی", "Origami", "craft",
      "#f4e9ff #b7d3ff #23213a #ffffff #7b5cff #ff7a9c #38c6a9 #8b88a8",
      {"latin": "nunito", "fa": "vazirmatn", "weight": 800},
      {"kind": "lowpoly", "a": "bg2", "b": "bg", "cell": 210, "jitter": 0.5, "contrast": 0.16, "seed": 7, "edge": "paper", "drift": 0.03},
      {"fx": "fold", "color": "ink"},
      shape={"radius": 6, "shadow": "float", "fill": "paper", "fillGradient": 150},
      decor=[{"kind": "shapes", "n": 10, "kinds": ["tri"], "colors": ["accent", "accent2", "accent3"], "size": 1.2, "spin": 8}],
      motion={"enter": "unfold", "spring": (30, 140, 1), "stagger": 8}, trans=("flip", 18),
      about="وجه‌های تیز و تاشده با نورِ دو‌رنگ، بازشدنِ کاغذی.", tags=("کاغذ", "هندسی")),

    S("stop-motion", "استاپ‌موشن", "Stop Motion", "craft",
      "#8a5a2b #b98547 #2a1a0c #f1e6cf #e4572e #29b6a5 #f3a712 #6b4a2a",
      {"latin": "special-elite", "fa": "vazirmatn", "weight": 800},
      {"kind": "wood", "base": "bg", "plank": 260},
      {"fx": "felt", "color": "paper"},
      shape={"radius": 6, "border": 4, "bc": "paper", "dash": True, "shadow": "soft", "fill": "accent", "filter": "url(#nm-ink)"},
      decor=[{"kind": "confetti", "n": 12, "colors": ["accent", "accent2", "accent3", "paper"], "size": 1.2, "speed": 0.3}],
      tex=[{"kind": "vignette", "opacity": 0.35}, {"kind": "grain", "opacity": 0.1}],
      motion={"enter": "rise", "spring": (16, 140, 0.9), "stagger": 9, "stepFps": 6, "wobble": 3}, trans=("slide", 12),
      about="میزِ چوبی، نمدِ دوخته‌دوزی‌شده و حرکتِ لرزانِ ۶ فریم‌بر‌ثانیه.", tags=("دست‌ساز", "نمد")),

    S("claymation", "کلی‌میشن (خمیر)", "Claymation", "craft",
      "#c9a27e #e7d3b3 #3b2412 #f3e5c8 #d1495b #00798c #edae49 #7a5c3e",
      {"latin": "chelsea-market", "fa": "lalezar", "weight": 400},
      {"kind": "radial", "from": "bg2", "to": "bg", "at": "50% 40%"},
      {"fx": "clay", "color": "accent"},
      shape={"radius": 36, "shadow": "inner", "fill": "accent2", "filter": "url(#nm-ink)"},
      decor=[{"kind": "orbs", "mode": "clay", "n": 4, "colors": ["accent", "accent2", "accent3"]}],
      tex=[{"kind": "paper", "opacity": 0.35}, {"kind": "grain", "opacity": 0.2}],
      motion={"enter": "squash", "spring": (8, 120, 0.9), "stagger": 7, "stepFps": 8, "wobble": 5}, trans=("flip", 14),
      about="خمیرِ بازی با اثرِ انگشت، لبه‌های ناهموار و حرکتِ ۸ فریم‌بر‌ثانیه.", tags=("خمیر", "دست‌ساز")),

    S("watercolor", "آبرنگ", "Watercolor", "craft",
      "#fbf8f1 #f1ebe0 #2c3e50 #fffdf8 #e07a9a #5fa8d3 #f2c14e #8a97a8",
      {"latin": "caveat", "fa": "mirza", "weight": 700},
      {"kind": "wash", "base": "bg", "colors": ["accent", "accent2", "accent3", "#9bc995"], "n": 8, "op": 0.45, "veil": 0.6, "veilColor": "bg"},
      {"fx": "ink", "color": "ink"},
      shape={"radius": 30, "shadow": "soft", "fill": "rgba(255,253,248,0.8)"},
      decor=[{"kind": "blobs", "n": 4, "colors": ["accent", "accent2", "accent3"], "op": 0.2, "size": 1.3}],
      tex=[{"kind": "paper", "opacity": 0.35}, {"kind": "grain", "opacity": 0.05}],
      motion={"enter": "bloom", "spring": (28, 70, 1.3), "stagger": 10}, trans=("fade", 26),
      about="لکه‌های رنگِ آب‌دارِ لبه‌پخش روی کاغذِ زبر.", tags=("نقاشی", "نرم")),

    S("typewriter", "ماشینِ تحریر", "Typewriter", "craft",
      "#efe8d8 #e4dbc6 #1d1b17 #f8f3e6 #b3261e #5a5a52 #8a7f68 #8b8472",
      {"latin": "special-elite", "fa": "vazirmatn", "weight": 500},
      {"kind": "paper", "base": "bg", "fiber": 0.5},
      {"fx": "ink", "color": "ink"},
      shape={"radius": 2, "border": 2, "bc": "ink", "dash": True, "shadow": "none", "fill": "none"},
      tex=[{"kind": "grain", "opacity": 0.12}, {"kind": "paper", "opacity": 0.2}],
      motion={"enter": "type", "spring": (40, 260, 1), "stagger": 4}, trans=("cut", 0),
      about="حروفِ تایپی روی کاغذِ کاهی؛ نوشتنِ حرف‌به‌حرف (فارسی کلمه‌به‌کلمه).", tags=("کلاسیک", "متن")),

    S("risograph", "ریزوگراف", "Risograph", "craft",
      "#f2ece0 #e9e0cf #1b2a6b #fbf7ee #ff4d8d #ffd400 #00a6a6 #8a8576",
      {"latin": "archivo-black", "fa": "kufam", "weight": 900},
      {"kind": "paper", "base": "bg", "fiber": 0.5},
      {"fx": "misregister", "color": "ink", "shadow": "accent", "depth": 6},
      shape={"radius": 8, "border": 3, "bc": "ink", "shadow": "hard", "sc": "accent", "offset": 7, "fill": "paper", "tilt": 0.6},
      decor=[{"kind": "shapes", "n": 8, "kinds": ["circle", "ring", "half"], "colors": ["accent", "accent2", "accent3"]}],
      tex=[{"kind": "grain", "opacity": 0.18}, {"kind": "halftone", "color": "accent", "size": 16, "opacity": 0.12}],
      motion={"enter": "rise", "spring": (26, 110, 1), "stagger": 8, "stepFps": 12}, trans=("wipe", 14),
      about="جوهرِ دو‌رنگِ چاپِ ریزو با جابه‌جاییِ رنگ، دانهٔ کاغذ و نقطه‌های چاپی.", tags=("چاپ", "هنری")),

    S("newspaper", "روزنامه", "Newspaper", "craft",
      "#e9e2cf #ddd5bf #151515 #f4eedc #b3261e #3b3b3b #1f4e79 #6a6558",
      {"latin": "playfair-display", "fa": "markazi-text", "weight": 900, "track": -0.01},
      {"kind": "newsprint", "base": "bg", "cols": 3},
      {"fx": "ink", "color": "ink"},
      shape={"radius": 0, "border": 3, "bc": "ink", "shadow": "none", "fill": "none"},
      decor=[{"kind": "frame", "mode": "double", "color": "ink"}],
      tex=[{"kind": "halftone", "color": "ink", "size": 14, "opacity": 0.06}, {"kind": "grain", "opacity": 0.1}],
      motion={"enter": "stamp", "spring": (14, 180, 0.9), "stagger": 7}, trans=("wipe", 14),
      about="کاغذِ روزنامه با ستون‌بندی، چاپِ سیاه و مهرِ خبر.", tags=("خبر", "کلاسیک")),

    # ───────────────────────────── سه‌بعدی و عمق‌دار
    S("cgi-motion", "موشنِ CGI", "CGI Motion", "dimensional",
      "#e9edf5 #b8c4dd #14182b #ffffff #4f46e5 #06b6d4 #f43f5e #6b7694",
      {"latin": "unbounded", "fa": "kufam", "weight": 900},
      {"kind": "studio", "from": "paper", "to": "bg2", "horizon": 0.7},
      {"fx": "extrude", "shadow": "accent", "depth": 10, "color": "ink"},
      shape={"radius": 28, "shadow": "float", "fill": "paper"},
      decor=[{"kind": "orbs", "mode": "gloss", "n": 5, "colors": ["accent", "accent2", "accent3"]}],
      tex=[{"kind": "vignette", "opacity": 0.18}, {"kind": "grain", "opacity": 0.05}],
      motion={"enter": "rise", "spring": (16, 110, 1), "stagger": 7, "cam": {"zoom": 0.1, "pan": [24, 0], "rot": 1.2}}, trans=("zoom", 18),
      about="استودیوی روشن، کره‌های براقِ شناور و حروفِ برجسته با دوربینِ در حالِ چرخش.", tags=("سه‌بعدی", "براق")),

    S("photoreal-cgi", "نورپردازیِ فیلمی (شبه‌واقعی)", "Photoreal-lit", "dimensional",
      "#07080b #1b1f2b #f3efe6 #e6e1d6 #e0b36a #8fb4d9 #c9784a #8a8f9c",
      {"latin": "playfair-display", "fa": "markazi-text", "weight": 700},
      {"kind": "spotlight", "base": "bg", "light": "paper", "at": "50% 20%", "op": 0.5, "bokehColor": "accent", "veil": 0.5, "veilColor": "bg"},
      {"fx": "emboss", "color": "ink"},
      shape={"radius": 14, "border": 1, "bc": "muted", "shadow": "soft", "fill": "bg2"},
      decor=[{"kind": "dust", "n": 60}, {"kind": "flare", "color": "accent2", "y": 0.5}],
      tex=[{"kind": "vignette", "opacity": 0.6}, {"kind": "grain", "opacity": 0.1, "blend": "overlay", "rgb": [255, 255, 255]}],
      motion={"enter": "bloom", "spring": (30, 70, 1.4), "stagger": 10, "cam": {"zoom": 0.12, "pan": [0, -20]}}, trans=("fade", 26),
      about="نورِ نقطه‌ای، عمقِ میدانِ کم (بوکه)، گردوغبارِ هوا و گریدِ سینمایی. (نورپردازیِ کدنویسی‌شده؛ تصویرِ واقعی نیست.)", tags=("سینمایی", "نور")),

    S("low-poly", "لو‌پلی", "Low Poly", "dimensional",
      "#2b1055 #ff7e5f #ffffff #fff5ec #ffd166 #06d6a0 #ef476f #cbb8e8",
      {"latin": "inter", "fa": "vazirmatn", "weight": 900},
      {"kind": "lowpoly", "a": "bg", "b": "bg2", "cell": 190, "jitter": 0.7, "contrast": 0.22, "seed": 2, "gx": 0.2, "gy": 0.9, "veil": 0.55, "veilColor": "bg"},
      {"fx": "hard", "color": "ink", "shadow": "bg", "depth": 4},
      shape={"radius": 0, "shadow": "soft", "fill": "bg"},
      decor=[{"kind": "shapes", "n": 12, "kinds": ["tri"], "colors": ["accent", "accent2", "accent3"], "spin": 10}],
      tex=[{"kind": "vignette", "opacity": 0.3}, {"kind": "grain", "opacity": 0.04}],
      motion={"enter": "rise", "spring": (20, 120, 1), "stagger": 7}, trans=("slide", 16),
      about="مثلث‌های رنگی با سایه‌روشنِ تخت و جابه‌جاییِ آرامِ رأس‌ها؛ غروبِ هندسی.", tags=("هندسی", "سه‌بعدی")),

    S("voxel-art", "ووکسل‌آرت", "Voxel Art", "dimensional",
      "#8ed1fc #4aa3df #1b1b2f #ffffff #7bc043 #8d5524 #f6c945 #5b6c8a",
      {"latin": "silkscreen", "fa": "vazirmatn", "weight": 900},
      {"kind": "isocubes", "base": "bg", "top": "accent", "left": "accent2", "right": "#6b3f1a", "size": 70, "bob": True, "veil": 0.62, "veilColor": "bg"},
      {"fx": "extrude", "shadow": "accent2", "color": "paper", "depth": 10},
      shape={"radius": 0, "border": 5, "bc": "ink", "shadow": "hard", "sc": "accent2", "offset": 8, "fill": "paper", "clip": "notch"},
      decor=[{"kind": "cubes", "n": 5, "top": "accent3", "left": "accent2", "right": "#6b3f1a"}],
      motion={"enter": "build", "spring": (16, 200, 0.8), "stagger": 6}, trans=("blocks", 14),
      about="جهانِ بلوکیِ ایزومتریک مثلِ بازیِ ساخت‌وساز، با افتادنِ بلوک‌ها.", tags=("بازی", "بلوک")),

    S("lego-bricks", "آجرهای لگویی", "Lego-like Bricks", "dimensional",
      "#2a8ae0 #f5c600 #111111 #ffffff #e3000b #f5c600 #00a14b #cfe3ff",
      {"latin": "chelsea-market", "fa": "baloo-bhaijaan-2", "weight": 800},
      {"kind": "studs", "base": "bg", "size": 86},
      {"fx": "brick", "brick": "accent", "color": "paper"},
      shape={"radius": 12, "shadow": "inner", "fill": "accent2", "extra": "studs"},
      motion={"enter": "build", "spring": (11, 210, 0.8), "stagger": 7, "stepFps": 12}, trans=("blocks", 14),
      about="صفحهٔ پایهٔ دکمه‌دار و آجرهای رنگیِ پلاستیکی که روی هم می‌افتند.", tags=("بازی", "آجر")),

    S("isometric", "ایزومتریک", "Isometric", "dimensional",
      "#eaf2fb #d5e3f5 #1f2a44 #ffffff #5b8def #ff8fa3 #ffc857 #8fa3c4",
      {"latin": "space-grotesk", "fa": "vazirmatn", "weight": 800},
      {"kind": "isogrid", "base": "bg", "line": "muted", "size": 80, "lineOp": 0.4, "drift": 6},
      {"fx": "extrude", "shadow": "accent", "color": "ink", "depth": 9},
      shape={"radius": 14, "shadow": "float", "fill": "paper", "extra": "band"},
      decor=[{"kind": "cubes", "n": 7, "top": "accent3", "left": "accent2", "right": "accent"}],
      motion={"enter": "float", "spring": (24, 100, 1.1), "stagger": 8, "cam": {"zoom": 0.06, "rot": 1.5}}, trans=("slide", 18),
      about="شبکهٔ ۳۰ درجه، مکعب‌های شناور و نوشتهٔ برجسته.", tags=("هندسی", "فنی")),

    S("parallax-2-5d", "پارالاکسِ ۲٫۵ بعدی", "2.5D Parallax", "dimensional",
      "#7ec8e3 #fdf6e3 #12213a #fffdf7 #ff7f50 #2f855a #ffd166 #5b7a99",
      {"latin": "playfair-display", "fa": "markazi-text", "weight": 900},
      {"kind": "hills", "sky": ["bg", "bg2"], "colors": ["muted", "accent2", "ink"], "layers": 5, "parallax": 2.4, "speed": 14, "amp": 0.09, "spread": 0.32, "sun": True, "sunColor": "accent3", "veil": 0.62, "veilColor": "bg2"},
      {"fx": "hard", "color": "ink", "shadow": "paper", "depth": 4},
      shape={"radius": 20, "shadow": "float", "fill": "paper"},
      decor=[{"kind": "birds", "n": 4, "color": "ink"}],
      tex=[{"kind": "vignette", "opacity": 0.3}, {"kind": "grain", "opacity": 0.05}],
      motion={"enter": "float", "spring": (24, 90, 1.1), "stagger": 9, "cam": {"zoom": 0.08, "pan": [40, 0]}}, trans=("slide", 18),
      about="چند لایهٔ تپه با سرعت‌های متفاوت و دوربینِ سُرخورنده؛ حسِ عمق از دو بُعد.", tags=("عمق", "منظره")),

    S("claymation-3d", "خمیرِ سه‌بعدی", "3D Claymation", "dimensional",
      "#cdeffd #ffe3f1 #3d2c5c #fff8fb #ff8fab #7bdff2 #ffd670 #9b8ebf",
      {"latin": "fredoka", "fa": "baloo-bhaijaan-2", "weight": 700},
      {"kind": "linear", "from": "bg", "to": "bg2", "angle": 160},
      {"fx": "clay", "color": "ink"},
      shape={"radius": 44, "shadow": "inner", "fill": "paper", "fillGradient": 160},
      decor=[{"kind": "orbs", "mode": "clay", "n": 6, "colors": ["accent", "accent2", "accent3"]}],
      tex=[{"kind": "grain", "opacity": 0.06, "blend": "overlay"}],
      motion={"enter": "squash", "spring": (9, 150, 0.8), "stagger": 7, "stepFps": 12, "wobble": 3}, trans=("zoom", 14),
      about="شکل‌های پف‌کرده و نرمِ خمیری با نورِ ملایم؛ فشرده‌شدن و کش‌آمدن.", tags=("نرم", "پاستلی")),

    S("zackd-inspired", "توضیحیِ سریعِ سه‌بعدی", "Fast 3D Explainer", "dimensional",
      "#0d1b3d #1e3a8a #ffffff #ffffff #ffd60a #00d4ff #ff3d71 #8fb0ff",
      {"latin": "unbounded", "fa": "kufam", "weight": 900},
      {"kind": "radial", "from": "bg2", "to": "bg", "at": "50% 35%"},
      {"fx": "hard", "color": "paper", "shadow": "bg", "depth": 5},
      shape={"radius": 22, "border": 3, "bc": "accent2", "shadow": "glow", "sc": "accent2", "fill": "bg2"},
      decor=[{"kind": "orbs", "mode": "gloss", "n": 5, "colors": ["accent", "accent2", "accent3"]}],
      tex=[{"kind": "vignette", "opacity": 0.35}, {"kind": "bloom", "color": "accent2", "opacity": 0.12}],
      motion={"enter": "zoompunch", "spring": (11, 220, 0.75), "stagger": 4, "cam": {"zoom": 0.12, "sway": 5}}, trans=("whip", 8),
      inspired="ZackD Films", about="ریتمِ تند، زومِ ضربه‌ای، کره‌های براق و گذارِ شلاقی؛ حسِ ویدیوهای توضیحیِ سه‌بعدیِ پرسرعت.", tags=("توضیحی", "سریع")),

    S("chrome-22k", "کرومِ ۲۲ عیار", "Chrome 22K", "dimensional",
      "#07070d #1a1a2e #f3f6ff #e9eefc #7df9ff #ff7de9 #fff27d #7a809c",
      {"latin": "bowlby-one", "fa": "kufam", "weight": 900},
      {"kind": "radial", "from": "bg2", "to": "bg", "at": "50% 38%"},
      {"fx": "chrome", "edge": "bg"},
      shape={"radius": 30, "border": 2, "bc": "muted", "shadow": "float", "fill": "bg2"},
      decor=[{"kind": "sparkles", "n": 14, "glow": True, "colors": ["paper", "accent", "accent2"]}, {"kind": "shine", "speed": 0.3},
             {"kind": "flare", "y": 0.5, "color": "accent"}],
      tex=[{"kind": "bloom", "color": "accent", "opacity": 0.12}, {"kind": "grain", "opacity": 0.05}],
      motion={"enter": "pop", "spring": (14, 140, 0.9), "stagger": 7, "cam": {"zoom": 0.06}}, trans=("flash", 12),
      about="حروفِ فلزیِ آینه‌ای با برق‌افتادن، چشمک و فلشِ سفید؛ حالوهوای Y2K.", tags=("فلزی", "براق")),

    # ───────────────────────────── گرافیک و تایپوگرافی
    S("dan-koe-style", "مقالهٔ مینیمالِ سیاه‌وسفید", "Minimal Essay", "graphic",
      "#ffffff #f3f3f1 #0a0a0a #ffffff #0a0a0a #6b6b6b #e8e8e4 #9a9a9a",
      {"latin": "dm-serif-display", "fa": "markazi-text", "weight": 700, "body_latin": "inter", "body_fa": "vazirmatn", "lh": 1.25},
      {"kind": "solid", "c": "bg"},
      {"fx": "plain"},
      shape={"radius": 0, "shadow": "none", "fill": "none", "badge": "ink"},
      bg2={"kind": "solid", "c": "bg", "pal": {"bg": "ink", "ink": "bg", "paper": "ink", "accent": "bg", "muted": "muted"}},
      tex=[{"kind": "grain", "opacity": 0.03}],
      motion={"enter": "fade", "spring": (40, 60, 1.3), "stagger": 12}, trans=("fade", 20),
      inspired="Dan Koe", about="سفید و سیاه، تایپِ بزرگ و فاصلهٔ فراوان؛ ظاهرِ یک مقالهٔ تایپوگرافیک. صحنه‌ها یکی در میان وارونه می‌شوند.", tags=("مینیمال", "مقاله")),

    S("kinetic-typography", "تایپوگرافیِ متحرک", "Kinetic Typography", "graphic",
      "#111111 #ffdd00 #ffffff #ffffff #ffdd00 #ff3b30 #2dd4ff #888888",
      {"latin": "anton", "fa": "kufam", "weight": 900, "case": "upper", "track": 0.02, "lh": 1.05},
      {"kind": "solid", "c": "bg"},
      {"fx": "plain"},
      shape={"radius": 0, "shadow": "none", "fill": "accent"},
      bg2={"kind": "solid", "c": "accent", "pal": {"ink": "bg", "paper": "bg"}},
      decor=[{"kind": "speed", "mode": "h", "n": 16, "color": "paper", "rate": 10}],
      motion={"enter": "slam", "spring": (14, 200, 0.7), "stagger": 3}, trans=("zoom", 8),
      about="کلمه‌های غول‌پیکر که با ضربه وارد می‌شوند؛ زرد و سیاه، ریتمِ تند.", tags=("متن", "سریع")),

    S("infographic", "اینفوگرافیک", "Infographic", "graphic",
      "#f4f7fb #e4edf8 #1d2d44 #ffffff #3e7cb1 #f2a541 #4caf7d #8aa0b8",
      {"latin": "nunito", "fa": "vazirmatn", "weight": 900},
      {"kind": "grid", "base": "bg", "line": "rgba(62,124,177,0.12)", "size": 60, "w": 2},
      {"fx": "plain"},
      shape={"radius": 18, "shadow": "soft", "fill": "paper", "extra": "band", "bandColor": "accent"},
      decor=[{"kind": "bars", "n": 7, "colors": ["accent", "accent2", "accent3"], "op": 0.25}],
      motion={"enter": "rise", "spring": (18, 120, 1), "stagger": 6}, trans=("slide", 16),
      about="کارت‌های روشن با نوارِ رنگی، شبکهٔ نمودار و میله‌های در حالِ رشد.", tags=("داده", "آمار")),

    S("bauhaus", "باهاوس", "Bauhaus", "graphic",
      "#efe9dc #e2d9c6 #151515 #f7f2e8 #e63329 #1b4fb5 #f5c518 #6e6a5f",
      {"latin": "oswald", "fa": "kufam", "weight": 700, "case": "upper", "track": 0.05},
      {"kind": "solid", "c": "bg", "alt": "bg2"},
      {"fx": "plain"},
      shape={"radius": 0, "border": 4, "bc": "ink", "shadow": "hard", "sc": "accent", "offset": 8, "fill": "paper", "extra": "band", "bandColor": "accent2"},
      decor=[{"kind": "bauhaus"}],
      motion={"enter": "slide", "spring": (34, 200, 1), "stagger": 7}, trans=("wipe", 14),
      about="دایره، مربع و مثلثِ قرمز و زرد و آبی روی زمینهٔ کرم؛ شبکه و حرکتِ مکانیکی بدونِ پرش.", tags=("هندسی", "کلاسیک")),

    S("neo-brutalism", "نئو‌بروتالیسم", "Neo-brutalism", "graphic",
      "#ffe66d #b8f2e6 #111111 #ffffff #ff6b9d #4d96ff #7cff6b #333333",
      {"latin": "space-grotesk", "fa": "vazirmatn", "weight": 700},
      {"kind": "grid", "base": "bg", "line": "rgba(0,0,0,0.09)", "size": 60, "w": 2},
      {"fx": "hard", "color": "ink", "shadow": "paper", "depth": 5},
      shape={"radius": 14, "border": 5, "bc": "ink", "shadow": "hard", "sc": "ink", "offset": 9, "fill": "paper", "tilt": 1, "badge": "accent"},
      decor=[{"kind": "shapes", "n": 8, "kinds": ["cross", "ring", "tri"], "colors": ["ink"], "size": 0.7}],
      motion={"enter": "pop", "spring": (12, 180, 0.8), "stagger": 5}, trans=("cover", 12),
      about="رنگ‌های جیغ، حاشیهٔ سیاهِ ضخیم، سایهٔ سخت و کارت‌های کمی کج.", tags=("وب", "جسور")),

    S("glassmorphism", "شیشه‌ای (گلس‌مورفیسم)", "Glassmorphism", "graphic",
      "#0f1230 #2a1b5e #ffffff #ffffff #7aa2ff #ff7ad9 #7affd9 #b8bfe6",
      {"latin": "inter", "fa": "vazirmatn", "weight": 700, "body_latin": "inter"},
      {"kind": "mesh", "base": "bg", "blobs": ["accent", "accent2", "accent3", "bg2"], "speed": 0.3, "size": 0.8},
      {"fx": "plain", "color": "ink"},
      shape={"radius": 32, "border": 2, "bc": "rgba(255,255,255,0.35)", "shadow": "soft", "fill": "glass"},
      decor=[{"kind": "bubbles", "n": 8, "color": "paper"}],
      tex=[{"kind": "grain", "opacity": 0.05, "blend": "screen", "rgb": [255, 255, 255]}],
      motion={"enter": "rise", "spring": (22, 100, 1.1), "stagger": 9, "cam": {"zoom": 0.05}}, trans=("fade", 20),
      about="کارت‌های شیشه‌ایِ مات روی لکه‌های رنگیِ شناور.", tags=("مدرن", "نرم")),

    S("swiss-grid", "سبکِ سوئیسی", "Swiss Grid", "graphic",
      "#f4f4f0 #e8e8e3 #111111 #ffffff #e30613 #111111 #6b6b6b #9a9a95",
      {"latin": "inter", "fa": "vazirmatn", "weight": 900, "track": -0.03},
      {"kind": "grid", "base": "bg", "line": "rgba(0,0,0,0.12)", "size": 120, "w": 2},
      {"fx": "plain"},
      shape={"radius": 0, "shadow": "none", "fill": "paper", "extra": "band", "bandColor": "accent"},
      decor=[{"kind": "shapes", "n": 6, "kinds": ["cross", "circle"], "colors": ["accent", "ink"], "size": 0.6, "spin": 0}],
      motion={"enter": "slide", "spring": (36, 220, 1), "stagger": 6}, trans=("push", 14),
      about="شبکهٔ دقیق، نوشتهٔ درشتِ بدونِ زائده و یک رنگِ قرمز؛ سبکِ تایپوگرافیِ بین‌المللی.", tags=("مینیمال", "تایپوگرافی")),

    S("retro-70s", "دههٔ ۷۰ میلادی", "Retro 70s", "graphic",
      "#f2d3a0 #e08e45 #4a2410 #fff1d6 #d9534f #e8a33d #6a994e #a0643a",
      {"latin": "shrikhand", "fa": "lalezar", "weight": 400},
      {"kind": "arcs", "base": "bg", "colors": ["#d9534f", "#e8a33d", "#f2d3a0", "#6a994e", "#4a2410"], "n": 9, "cy": 0.85, "veil": 0.62, "veilColor": "bg"},
      {"fx": "retro", "color": "ink", "c2": "paper", "c3": "accent2", "c4": "accent", "depth": 5},
      shape={"radius": 30, "border": 5, "bc": "ink", "shadow": "hard", "sc": "accent", "offset": 8, "fill": "paper"},
      tex=[{"kind": "grain", "opacity": 0.14}, {"kind": "vignette", "opacity": 0.25}],
      motion={"enter": "swing", "spring": (14, 130, 1), "stagger": 8, "cam": {"zoom": 0.04}}, trans=("wipe", 18),
      about="کمان‌های هم‌مرکزِ نارنجی و قهوه‌ای، حروفِ گرد و سایهٔ چندلایه.", tags=("رترو", "گرم")),

    S("art-deco", "آرت‌دکو", "Art Deco", "graphic",
      "#0c1a2b #14304f #f3e3b0 #f3e3b0 #d4af37 #8fd1c0 #b76e79 #8a7a4e",
      {"latin": "limelight", "fa": "reem-kufi", "weight": 700, "track": 0.03},
      {"kind": "fans", "base": "bg", "bg2": "bg2", "line": "accent", "n": 28},
      {"fx": "gold"},
      shape={"radius": 0, "border": 4, "bc": "accent", "shadow": "none", "fill": "bg", "extra": "corner"},
      decor=[{"kind": "frame", "mode": "double", "color": "accent"}, {"kind": "sparkles", "n": 8, "colors": ["accent"]}],
      tex=[{"kind": "grain", "opacity": 0.06}, {"kind": "vignette", "opacity": 0.35}],
      motion={"enter": "unfold", "spring": (34, 120, 1.1), "stagger": 9}, trans=("curtain", 20),
      about="بادبزنِ طلایی، قابِ دوخطی و تقارنِ دههٔ ۲۰ میلادی.", tags=("طلایی", "لوکس")),

    S("persian-tile", "کاشیِ ایرانی", "Persian Tile", "graphic",
      "#0f3d5e #0a2a44 #fff4d9 #fff4d9 #2ec4b6 #1d6fa5 #e0b341 #6aa5c8",
      {"latin": "cinzel", "fa": "aref-ruqaa", "weight": 700},
      {"kind": "girih", "base": "bg", "a": "accent2", "b": "accent", "gold": "accent3", "size": 170, "speed": 6, "veil": 0.85, "veilColor": "bg2"},
      {"fx": "gold"},
      shape={"radius": 20, "border": 4, "bc": "accent3", "shadow": "soft", "fill": "bg2", "extra": "corner"},
      decor=[{"kind": "frame", "mode": "double", "color": "accent3"}],
      tex=[{"kind": "vignette", "opacity": 0.4}, {"kind": "grain", "opacity": 0.05}],
      motion={"enter": "rise", "spring": (28, 110, 1.1), "stagger": 9}, trans=("curtain", 20),
      about="ستاره‌های هشت‌پرِ گره‌چینیِ فیروزه‌ای و لاجوردی با قابِ طلایی؛ حالوهوای کاشی‌کاریِ ایرانی.", tags=("ایرانی", "سنتی")),

    S("sport-energy", "ورزشی و پرانرژی", "Sport Energy", "graphic",
      "#0b0b0b #1a1a1a #ffffff #ffffff #ffe600 #ff3d00 #00e0ff #8a8a8a",
      {"latin": "anton", "fa": "kufam", "weight": 900, "case": "upper", "track": 0.01, "lh": 1.1},
      {"kind": "stripes", "a": "bg", "b": "bg2", "w": 90, "angle": -60, "move": 40},
      {"fx": "hard", "color": "paper", "shadow": "accent", "depth": 7},
      shape={"radius": 0, "shadow": "hard", "sc": "accent2", "offset": 8, "fill": "accent", "tilt": 2},
      decor=[{"kind": "speed", "mode": "h", "n": 24, "color": "accent", "rate": 14}],
      tex=[{"kind": "grain", "opacity": 0.08}, {"kind": "vignette", "opacity": 0.35}],
      motion={"enter": "sweep", "spring": (13, 200, 0.8), "stagger": 4, "cam": {"zoom": 0.1}}, trans=("whip", 9),
      about="خطوطِ مورب، حروفِ فشرده و زردِ فلورسنت؛ پوسترِ تمرین و مسابقه.", tags=("ورزش", "انرژی")),

    # ───────────────────────────── سینمایی و حال‌وهوایی
    S("cineview", "سینه‌ویو", "Cineview", "cinematic",
      "#0b1a22 #1d3a46 #f2ebe0 #f2ebe0 #ff8a3d #2fb4c4 #ffd08a #86a3ad",
      {"latin": "cinzel", "fa": "markazi-text", "weight": 700, "case": "upper", "track": 0.14},
      {"kind": "linear", "from": "bg2", "to": "bg", "angle": 160, "drift": 6},
      {"fx": "plain"},
      shape={"radius": 4, "shadow": "soft", "fill": "bg2"},
      decor=[{"kind": "letterbox", "ratio": 2.39}, {"kind": "flare", "color": "accent2", "y": 0.45}],
      tex=[{"kind": "grain", "opacity": 0.12, "blend": "overlay", "rgb": [255, 255, 255]}, {"kind": "vignette", "opacity": 0.5}, {"kind": "scratches", "opacity": 0.12}],
      motion={"enter": "bloom", "spring": (34, 60, 1.5), "stagger": 12, "cam": {"zoom": 0.14, "pan": [-30, 0]}}, trans=("dip", 24),
      fx={"grade": "contrast(1.08) saturate(1.1)"},
      about="نوارهای سینمائی بالا و پایین، رنگ‌بندیِ فیروزه‌ای-نارنجی، لنزفلر و حرکتِ آرامِ دوربین.", tags=("سینمایی", "فیلم")),

    S("film-noir", "فیلمِ نوآر", "Film Noir", "cinematic",
      "#0a0a0a #2a2a2a #f2f2f2 #eeeeee #ffffff #bdbdbd #8a8a8a #7a7a7a",
      {"latin": "playfair-display", "fa": "markazi-text", "weight": 900},
      {"kind": "blinds", "base": "bg", "light": "paper", "op": 0.45, "w": 84, "skew": -22, "speed": 5},
      {"fx": "hard", "color": "ink", "shadow": "bg", "depth": 5},
      shape={"radius": 0, "border": 2, "bc": "paper", "shadow": "none", "fill": "bg2"},
      decor=[{"kind": "smoke", "n": 6, "color": "paper", "op": 0.12}, {"kind": "rain", "n": 40, "color": "paper", "angle": 10}],
      tex=[{"kind": "grain", "opacity": 0.2, "blend": "overlay", "rgb": [255, 255, 255]}, {"kind": "scratches", "opacity": 0.3},
           {"kind": "vignette", "opacity": 0.7}, {"kind": "flicker", "opacity": 0.07}],
      motion={"enter": "bloom", "spring": (36, 50, 1.6), "stagger": 14, "cam": {"zoom": 0.1, "pan": [-20, 0]}}, trans=("fade", 28),
      fx={"grade": "grayscale(1) contrast(1.15)"},
      about="سیاه‌وسفیدِ پرکنتراست، نوارِ پرده‌های کرکره‌ای، دود و باران.", tags=("کلاسیک", "تیره")),

    S("silhouette", "سیلوئت", "Silhouette", "cinematic",
      "#ff9a5c #ffd9a0 #16101f #fff1dc #16101f #5b2a4e #ffcf70 #7d4a5c",
      {"latin": "playfair-display", "fa": "markazi-text", "weight": 900},
      {"kind": "hills", "sky": ["bg", "bg2"], "colors": ["accent2", "ink"], "layers": 4, "sun": True, "sunColor": "paper", "horizon": 0.78, "speed": 10, "parallax": 1},
      {"fx": "plain", "color": "ink"},
      shape={"radius": 4, "shadow": "none", "fill": "ink", "badge": "accent3"},
      decor=[{"kind": "birds", "n": 5, "color": "ink"}],
      tex=[{"kind": "grain", "opacity": 0.06}, {"kind": "vignette", "opacity": 0.25}],
      motion={"enter": "rise", "spring": (30, 90, 1.2), "stagger": 10, "cam": {"zoom": 0.06, "pan": [30, 0]}}, trans=("fade", 24),
      about="تپه‌ها و پرنده‌هایِ سیاه در برابرِ آسمانِ غروب.", tags=("غروب", "داستانی")),

    S("steampunk", "استیم‌پانک", "Steampunk", "cinematic",
      "#2b1d12 #4a3320 #f3dcae #ead2a0 #c88a3c #8fa89b #b5443a #9b7b4b",
      {"latin": "fredericka-the-great", "fa": "aref-ruqaa", "weight": 700},
      {"kind": "parchment", "base": "bg2", "veil": 0.5, "veilColor": "bg"},
      {"fx": "engrave"},
      shape={"radius": 10, "border": 5, "bc": "accent", "shadow": "inner", "fill": "paper", "extra": "rivets"},
      decor=[{"kind": "gears", "n": 5, "colors": ["accent", "muted", "accent2"], "op": 0.55}, {"kind": "smoke", "n": 4, "color": "paper", "op": 0.1}],
      tex=[{"kind": "vignette", "opacity": 0.5}, {"kind": "grain", "opacity": 0.1}],
      motion={"enter": "swing", "spring": (30, 200, 1.1), "stagger": 8}, trans=("iris", 18),
      about="مس و برنج، دنده‌های چرخان، پرچ و کاغذِ کهنه.", tags=("مکانیکی", "قدیمی")),

    S("stained-glass", "شیشهٔ رنگی", "Stained Glass", "cinematic",
      "#120a1f #3a1c5c #fff6e0 #fff6e0 #e63946 #2a9d8f #f4a261 #6a4c93",
      {"latin": "cinzel", "fa": "aref-ruqaa", "weight": 900},
      {"kind": "stained", "base": "bg", "colors": ["accent", "accent2", "accent3", "#457b9d", "#8338ec", "#ffbe0b"], "cell": 240, "lead": "#0b0614", "leadw": 12, "veil": 0.9, "veilColor": "bg"},
      {"fx": "hard", "color": "paper", "shadow": "#0b0614", "depth": 5},
      shape={"radius": 4, "border": 6, "bc": "#0b0614", "shadow": "glow", "sc": "accent3", "fill": "bg"},
      decor=[{"kind": "sparkles", "n": 10, "glow": True, "colors": ["paper", "accent3"]}],
      tex=[{"kind": "bloom", "color": "paper", "opacity": 0.2}, {"kind": "grain", "opacity": 0.05}],
      motion={"enter": "lightup", "spring": (30, 100, 1.1), "stagger": 9}, trans=("iris", 20),
      about="تکه‌های جواهری با سربِ سیاه و نورِ پشتِ شیشه.", tags=("کلیسا", "رنگارنگ")),

    S("graffiti", "گرافیتی", "Graffiti", "cinematic",
      "#1a1a1f #2c2c36 #ffffff #ffffff #ff2e63 #08d9d6 #f9ed69 #7a7a88",
      {"latin": "permanent-marker", "fa": "lalezar", "weight": 400},
      {"kind": "bricks", "brick": "bg2", "mortar": "bg", "w": 160, "h": 66, "dark": 0.5, "jitter": 0.25},
      {"fx": "spray", "color": "accent3", "stroke_c": "ink", "glow": "accent"},
      shape={"radius": 6, "border": 4, "bc": "ink", "shadow": "hard", "sc": "accent2", "offset": 8, "fill": "paper"},
      decor=[{"kind": "splats", "n": 7, "colors": ["accent", "accent2", "accent3"]}],
      tex=[{"kind": "grain", "opacity": 0.1}, {"kind": "vignette", "opacity": 0.4}],
      motion={"enter": "blur", "spring": (20, 140, 0.9), "stagger": 5}, trans=("wipe", 12),
      about="دیوارِ آجریِ شبانه، رنگِ اسپری با چکه و استیکرهای چسبیده.", tags=("خیابانی", "شهری")),

    S("neon-sign", "تابلوی نئون", "Neon Sign", "cinematic",
      "#140b1f #26112e #fff0fa #fff0fa #ff3ea5 #35f0ff #ffd23f #7c5a8f",
      {"latin": "pacifico", "fa": "lalezar", "weight": 400},
      {"kind": "bricks", "brick": "bg2", "mortar": "bg", "dark": 0.6, "w": 150, "h": 64},
      {"fx": "neon-tube", "glow": "accent"},
      shape={"radius": 26, "border": 3, "bc": "accent2", "shadow": "glow", "sc": "accent2", "fill": "none"},
      decor=[{"kind": "sparkles", "n": 6, "glow": True, "colors": ["accent2", "accent"]}],
      tex=[{"kind": "vignette", "opacity": 0.5}, {"kind": "bloom", "color": "accent", "opacity": 0.12, "at": "50% 45%"}],
      motion={"enter": "lightup", "spring": (24, 110, 1), "stagger": 8}, trans=("fade", 16),
      about="لوله‌های نئونِ چشمک‌زن روی دیوارِ آجری.", tags=("نئون", "شب")),

    S("blueprint", "نقشهٔ فنی (بلوپرینت)", "Blueprint", "lines",
      "#0b3d91 #082c6c #eaf3ff #eaf3ff #ffffff #8fd3ff #ffd166 #6fa0e8",
      {"latin": "architects-daughter", "fa": "vazirmatn", "weight": 500, "body_latin": "architects-daughter", "body_fa": "vazirmatn", "track": 0.02},
      {"kind": "grid", "base": "bg", "line": "muted", "size": 44, "w": 1.5, "major": 5, "majorLine": "accent2"},
      {"fx": "plain"},
      shape={"radius": 0, "border": 2, "bc": "paper", "dash": True, "shadow": "none", "fill": "none", "extra": "corner"},
      decor=[{"kind": "corners", "color": "paper"}],
      tex=[{"kind": "vignette", "opacity": 0.35}, {"kind": "grain", "opacity": 0.05, "blend": "overlay", "rgb": [255, 255, 255]}],
      motion={"enter": "wipe", "spring": (30, 160, 1), "stagger": 8}, trans=("wipe", 16),
      about="کاغذِ آبیِ نقشه‌کشی با شبکهٔ دقیق، خطِ چین، علامتِ ثبت و اندازه‌گذاری.", tags=("فنی", "مهندسی")),

    S("glow-sketch", "طرحِ درخشان", "Glow Sketch", "lines",
      "#04060d #0b1230 #dffaff #dffaff #00e5ff #ff3df0 #b6ff3c #5c7ab8",
      {"latin": "caveat", "fa": "vazirmatn", "weight": 700},
      {"kind": "radial", "from": "bg2", "to": "bg", "at": "50% 40%"},
      {"fx": "neon-outline", "glow": "accent"},
      shape={"radius": 22, "border": 3, "bc": "accent2", "shadow": "glow", "sc": "accent2", "fill": "none", "filter": "url(#nm-rough)"},
      decor=[{"kind": "doodles", "color": "accent2", "sw": 7, "arrow": True}, {"kind": "sparkles", "n": 10, "glow": True, "colors": ["accent", "accent3"]}],
      tex=[{"kind": "bloom", "color": "accent", "opacity": 0.18}, {"kind": "grain", "opacity": 0.04, "blend": "screen", "rgb": [255, 255, 255]}],
      motion={"enter": "wipe", "spring": (28, 120, 1), "stagger": 9, "wobble": 3}, trans=("fade", 16),
      about="خط‌های نئونیِ دست‌کشیده با درخششِ نرم روی صفحهٔ سیاه؛ مثلِ طراحی با نور.", tags=("نئون", "طراحی")),

    S("line-art", "لاین‌آرت", "Line Art", "lines",
      "#fbfaf6 #f0eee6 #111111 #ffffff #e63946 #7a7a7a #111111 #9a9a95",
      {"latin": "space-grotesk", "fa": "vazirmatn", "weight": 500},
      {"kind": "solid", "c": "bg", "alt": "bg2"},
      {"fx": "plain"},
      shape={"radius": 22, "border": 3, "bc": "ink", "shadow": "none", "fill": "none", "badge": "paper"},
      decor=[{"kind": "doodles", "color": "ink", "sw": 3, "arrow": True}, {"kind": "shapes", "n": 10, "kinds": ["ring", "cross", "half"], "colors": ["ink"], "outline": True, "size": 0.8, "spin": 6}],
      tex=[{"kind": "grain", "opacity": 0.05}],
      motion={"enter": "wipe", "spring": (32, 110, 1.1), "stagger": 10}, trans=("wipe", 18),
      about="یک خطِ نازکِ سیاه، بدونِ پُرکردن؛ مینیمال و ظریف.", tags=("مینیمال", "ظریف")),

    S("cel-shading", "سل‌شید (کارتونِ سه‌بعدی)", "Cel Shading", "dimensional",
      "#ffb347 #ff6f61 #1b1b3a #fff7e0 #00bfa6 #5c6bc0 #ffe066 #6b4f3a",
      {"latin": "londrina-solid", "fa": "lalezar", "weight": 900},
      {"kind": "bands", "from": "bg2", "to": "bg", "n": 6},
      {"fx": "cel", "color": "accent3", "stroke_c": "ink"},
      shape={"radius": 16, "border": 6, "bc": "ink", "shadow": "hard", "sc": "ink", "offset": 8, "fill": "paper"},
      decor=[{"kind": "orbs", "mode": "cel", "n": 5, "colors": ["accent", "accent2", "accent3"]}],
      motion={"enter": "pop", "spring": (13, 160, 0.85), "stagger": 6}, trans=("wipe-diag", 12), fx={"posterize": 6},
      about="رنگ‌های تخت با سایهٔ پله‌ای، خطِ دورِ ضخیم و نورِ لبه؛ ظاهرِ کارتونیِ بازی‌های سه‌بعدی.", tags=("کارتونی", "بازی")),
]


# ───────────────────────────── سی سبکِ تازه از کتابخانهٔ هنریِ InstAI (فایلِ تولیدشده: backend/tools/gen_instai_looks.py)
try:
    from . import catalog_looks as _looks  # noqa: E402
except ImportError:             # این فایل را ابزارهایِ بیرونِ بسته (motion/tools/gen_style_table.py) با مسیر بار می‌کنند، نه به‌عنوانِ بخشی از اپ
    import importlib.util as _ilu

    _spec = _ilu.spec_from_file_location("nm_motion_catalog_looks", Path(__file__).with_name("catalog_looks.py"))
    _looks = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_looks)

STYLES.extend(_looks.rows(S))


def _validate_unique():
    """می‌سنجد شناسهٔ سبک‌ها یکتاست؛ تکراری ⇒ خطا."""
    ids = [s["id"] for s in STYLES]
    assert len(ids) == len(set(ids)), "duplicate style id"


_validate_unique()


def styles() -> list[dict]:
    """فهرستِ همهٔ سبک‌های کاتالوگ.
    خروجی: list[dict].
    برمی‌گرداند: STYLES
    """
    return STYLES


def get(style_id: str) -> dict | None:
    """سبکِ style_id را برمی‌گرداند؛ نبود ⇒ None.
    ورودی: style_id: str؛ خروجی: dict | None.
    فراخوانی‌ها: custom.lookup.
    """
    st = next((s for s in STYLES if s["id"] == style_id), None)
    if st is None and style_id and style_id[0] in "ug" and "-" in style_id:
        # a style the user made (u<store>-name / g-name): custom.py asks the database. Outside Django (tools that load this file by path) there is none.
        try:
            from . import custom
        except ImportError:
            return None
        return custom.lookup(style_id)
    return st


def public_list() -> list[dict]:
    """لیستِ سبک‌ها برای گالریِ پنل (همهٔ پارامترها هم هست تا پیش‌نمایشِ زنده بسازد)."""
    return [dict(s, group_label=GROUPS.get(s["group"], s["group"])) for s in STYLES]


def export_json() -> dict:
    """کاتالوگ را برای بستهٔ Remotion به dict ِ JSON تبدیل می‌کند (سبک‌ها، گروه‌ها، نوعِ صحنه‌ها).
    خروجی: dict.
    برمی‌گرداند: {'styles': STYLES, 'groups': GROUPS, 'scene_types': list (SCENE_TYPES)}
    """
    return {"styles": STYLES, "groups": GROUPS, "scene_types": list(SCENE_TYPES)}


def write_generated(path: str | Path) -> Path:
    """کاتالوگ را در فایلِ path می‌نویسد (برای ساختِ بسته).
    ورودی: path: str | Path؛ خروجی: Path.
    اثر: نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: parent.mkdir، p.write_text، export_json.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(export_json(), ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    return p
