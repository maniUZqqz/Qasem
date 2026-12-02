"""کارهای سبکِ ادیتورِ عکس روی سرورِ سایت (Pillow + numpy) و اندازه‌گیریِ عکس.

همه روی تصویرِ RGB یا RGBA کار می‌کنند و شفافیت را نگه می‌دارند (مگر خروجیِ JPEG که روی سفید می‌نشیند).
سرورِ سایت کوچک است (۲ هسته، ۳ گیگ): هیچ کاری تمامِ عکس را چند بار در float64 کپی نمی‌کند و اندازه‌گیری روی
نسخهٔ ۸۰۰ پیکسلی است.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: OpError، load، orientation، flatten، encode، thumbnail، jpeg_bytes، graphic_like، measure و 23 مورد دیگر
# وابسته به: photoedit.catalog، photoedit.develop_np، photoedit.layers، photoedit.liquify، services.imaging،
# services.imaging.text_overlay
# توسط: mascot.services، photoedit.designer.engine، photoedit.designer.render، photoedit.frames، photoedit.layers،
# photoedit.management.commands.photoedit_reanalyze_findings، photoedit.matting_nodes و 9 مورد دیگر
# آزمون‌ها: photoedit.tests، photoedit.tests_audit_photo، photoedit.tests_frames، photoedit.tests_modes و 4 مورد دیگر
from __future__ import annotations

import io
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from services.imaging import text_overlay as tov

from .catalog import SOCIAL_FORMATS

Image.MAX_IMAGE_PIXELS = 80_000_000   # عکسِ ۸۰ مگاپیکسلی هنوز عکس است؛ بیشتر ⇐ بمبِ فشرده‌سازی


class OpError(Exception):
    """خطایی که متنش برای کاربر است."""


# ───────────────────────────── خواندن و نوشتن

def load(path) -> Image.Image:
    """تصویر را از مسیر باز می‌کند (خراب ⇒ OpError).
    ورودی: path؛ خروجی: Image.Image.
    خطا: OpError؛ فراخوانی‌ها: ImageOps.exif_transpose، img.load، img.convert، OpError،
    img.getextrema.
    """
    try:
        img = Image.open(path)
        img.load()
    except Image.DecompressionBombError as exc:
        raise OpError("عکس خیلی بزرگ است (بیش از ۸۰ مگاپیکسل).") from exc
    except Exception as exc:  # noqa: BLE001
        raise OpError("فایل عکسِ معتبر نیست.") from exc
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
        if img.getextrema()[3][0] >= 255:      # کانالِ آلفا هست ولی همه‌جا کامل ⇒ همان RGB
            img = img.convert("RGB")
    else:
        img = img.convert("RGB")
    return img


def orientation(path) -> int:
    """چرخشِ EXIF (۱ = صاف)."""
    try:
        with Image.open(path) as im:
            return int(im.getexif().get(0x0112, 1) or 1)
    except Exception:  # noqa: BLE001
        return 1


def _rgb(img: Image.Image) -> tuple[Image.Image, Image.Image | None]:
    """تصویر را به RGB و آلفای جدا می‌شکند.
    ورودی: img: Image.Image؛ خروجی: tuple[Image.Image, Image.Image | None].
    """
    if img.mode == "RGBA":
        return img.convert("RGB"), img.getchannel("A")
    return img, None


def _with_alpha(rgb: Image.Image, alpha: Image.Image | None) -> Image.Image:
    """آلفای جداشده را دوباره به RGB می‌چسباند؛ بدونِ آلفا ⇒ همان RGB.
    ورودی: rgb: Image.Image، alpha: Image.Image | None؛ خروجی: Image.Image.
    فراخوانی‌ها: rgb.convert، out.putalpha.
    """
    if alpha is None:
        return rgb
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def flatten(img: Image.Image, color=(255, 255, 255)) -> Image.Image:
    """تصویر را روی زمینهٔ تخت می‌گذارد؛ اگر آلفا ندارد همان.
    ورودی: img: Image.Image، color = …؛ خروجی: Image.Image.
    فراخوانی‌ها: Image.new، bg.paste، img.convert، img.getchannel.
    """
    if img.mode != "RGBA":
        return img.convert("RGB")
    bg = Image.new("RGB", img.size, color)
    bg.paste(img, mask=img.getchannel("A"))
    return bg


def encode(img: Image.Image, fmt: str = "jpeg", quality: int = 90, max_kb: int = 0) -> tuple[bytes, str]:
    """⇐ (بایت‌ها، قالب). JPEG ِ عکسِ شفاف روی سفید؛ با max_kb کیفیت پله‌پله پایین می‌آید (نه زیرِ ۴۰)."""
    fmt = {"jpg": "jpeg"}.get(fmt, fmt)
    if fmt not in ("jpeg", "png", "webp"):
        fmt = "jpeg"
    q = int(quality)
    while True:
        buf = io.BytesIO()
        if fmt == "jpeg":
            flatten(img).save(buf, "JPEG", quality=q, optimize=True, progressive=True, subsampling=0 if q >= 90 else 2)
        elif fmt == "png":
            img.save(buf, "PNG", optimize=img.width * img.height < 6_000_000)
        else:
            img.save(buf, "WEBP", quality=q, method=4)
        data = buf.getvalue()
        if not max_kb or fmt == "png" or len(data) <= max_kb * 1024 or q <= 40:
            return data, fmt
        q = max(40, q - 8)


def thumbnail(img: Image.Image, side: int) -> Image.Image:
    """کپیِ کوچک‌شدهٔ تصویر با ضلعِ بلندِ side.
    ورودی: img: Image.Image، side: int؛ خروجی: Image.Image.
    """
    t = img.copy()
    t.thumbnail((side, side), Image.Resampling.LANCZOS)
    return t


def jpeg_bytes(img: Image.Image, side: int, quality: int = 84) -> bytes:
    """تصویر را کوچک می‌کند و به بایت‌های JPEG (کیفیتِ quality) درمی‌آورد. (بایت)
    ورودی: img: Image.Image، side: int، quality: int = 84؛ خروجی: bytes.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: thumbnail، io.BytesIO، save، buf.getvalue، Image.new،
    ImageDraw.Draw.
    """
    t = thumbnail(img, side)
    if t.mode == "RGBA":   # شفاف ⇐ روی شطرنجیِ روشن تا «شفاف» دیده شود
        board = Image.new("RGB", t.size, (255, 255, 255))
        d = ImageDraw.Draw(board)
        s = max(8, side // 40)
        for y in range(0, t.height, s):
            for x in range((y // s) % 2 * s, t.width, 2 * s):
                d.rectangle([x, y, x + s - 1, y + s - 1], fill=(232, 232, 236))
        board.paste(t, mask=t.getchannel("A"))
        t = board
    buf = io.BytesIO()
    t.convert("RGB").save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue()


# ───────────────────────────── اندازه‌گیری

def _small_gray(img: Image.Image, side=800) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """تصویرِ کوچکِ خاکستری و آرایه‌های کمکی را برای اندازه‌گیریِ سریع می‌سازد.
    ورودی: img: Image.Image، side = 800؛ خروجی: tuple[np.ndarray, np.ndarray, np.ndar….
    فراخوانی‌ها: thumbnail، _rgb، np.asarray.
    """
    t = thumbnail(img, side)
    rgb, alpha = _rgb(t)
    a = np.asarray(rgb, dtype=np.float32)
    g = a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114
    return a, g, (np.asarray(alpha, dtype=np.float32) / 255 if alpha is not None else None)


#: اگر در ۸ پله‌ی هر کانال (بعد از بازکردنِ دامنهٔ روشنایی)، بیش از این سهمِ پیکسل‌ها در سه رنگِ پرتکرار باشد و رنگ‌ها کم باشند،
#: تصویر «طرحِ گرافیکی» است
GRAPHIC_TOP3 = 0.60
GRAPHIC_MAX_MAJOR_COLORS = 10     # رنگ‌های با سهمِ بیش از ۱٪
GRAPHIC_MAX_UNIQUE = 6000         # رنگ‌های یکتا در نسخهٔ ۲۵۶ پیکسلی؛ عکس‌ها معمولاً چندین برابرِ این دارند
GRAPHIC_MAX_NOISE = 0.9           # طرحِ رندرشده نویزِ حسگر ندارد (اسلایدها ۰٫۳ تا ۰٫۶؛ عکسِ واقعی ۱٫۳ تا ۲٫۲)
GRAPHIC_MIN_RANGE = 64.0          # دامنهٔ روشنایی را بیش از ×۴ باز نمی‌کنیم (زمینهٔ تقریباً تک‌رنگ را بزرگ‌نمایی نکنیم)


def graphic_like(img: Image.Image, noise: float | None = None) -> bool:
    """طرحِ ساخته‌شده است، نه عکس؟ (اسلایدِ طراحی با زمینهٔ تخت و متنِ درشت، زمینهٔ تک‌رنگ، لوگو، بنر)

    معیار: بیش از ۶۰٪ پیکسل‌ها در سه رنگِ پرتکرار (۸ پله در هر کانال، بعد از بازکردنِ دامنهٔ روشنایی تا عکسِ تیره طرح حساب نشود)،
    رنگ‌های اصلی کم، تعدادِ رنگ‌های یکتا کم و نویزِ حسگر نزدیکِ صفر.
    روی تصویرهای واقعیِ فروشگاه سنجیده شد: اسلایدها و زمینه‌های تک‌رنگ ۰٫۹ تا ۱ و عکس‌ها زیرِ ۰٫۵ بودند.
    پیکسل‌های شفاف حساب نمی‌شوند (برشِ کالا روی زمینهٔ شفاف عکس به حساب می‌آید). ``noise`` (اندازهٔ نویز از measure)
    اگر داده شود و بالا باشد، عکسِ نویزدار (مثلاً کالا روی زمینهٔ سفیدِ استودیو) هیچ‌وقت «طرح» حساب نمی‌شود.
    """
    if noise is not None and noise > GRAPHIC_MAX_NOISE:
        return False
    t = thumbnail(img, 256)
    rgb, alpha = _rgb(t)
    a = np.asarray(rgb, dtype=np.float32)
    if alpha is not None:
        keep = np.asarray(alpha) > 127
        if int(keep.sum()) < 64:
            return False
        flat = a[keep]
    else:
        flat = a.reshape(-1, 3)
    # دامنهٔ روشنایی را باز می‌کنیم تا عکسِ تیره/کم‌کنتراست (که همهٔ پیکسل‌هایش در چند پله می‌افتد) «کم‌رنگ» به نظر نیاید؛
    # فقط طرحِ واقعاً تخت بعد از بازکردنِ دامنه هم در چند رنگ می‌ماند.
    lum = flat @ np.array([0.299, 0.587, 0.114], np.float32)
    lo, hi = (float(x) for x in np.percentile(lum, [1, 99]))
    stretched = np.clip((flat - lo) * (255.0 / max(hi - lo, GRAPHIC_MIN_RANGE)), 0, 255).astype(np.int32)
    q = stretched >> 5
    key = (q[:, 0] * 8 + q[:, 1]) * 8 + q[:, 2]
    share = np.bincount(key, minlength=512).astype(np.float64) / max(1, len(key))
    top3 = float(np.sort(share)[::-1][:3].sum())
    if top3 < GRAPHIC_TOP3 or int((share >= 0.01).sum()) > GRAPHIC_MAX_MAJOR_COLORS:
        return False
    raw = flat.astype(np.int64)
    unique = len(np.unique(raw[:, 0] * 65536 + raw[:, 1] * 256 + raw[:, 2]))
    return unique <= GRAPHIC_MAX_UNIQUE


def measure(img: Image.Image) -> dict:
    """اندازه‌هایی که پنل نشان می‌دهد و پیشنهاد از رویشان ساخته می‌شود (۰ تا ۲۵۵ مگر خلافش گفته شود)."""
    a, g, alpha = _small_gray(img)
    keep = alpha > 0.5 if alpha is not None else np.ones(g.shape, bool)
    if keep.sum() < 64:
        keep = np.ones(g.shape, bool)
    gv = g[keep]
    p5, p50, p95 = (float(x) for x in np.percentile(gv, [5, 50, 95]))
    mx, mn = a.max(axis=2), a.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0) * 255
    # رنگ‌زدگی: میانگینِ (قرمز − آبی) و (سبز − بنفش) روی بخش‌های نزدیک به خنثی و میانه‌روشن
    neutral = keep & (sat < 90) & (g > 25) & (g < 230)
    if neutral.sum() > 200:
        r, gg, b = a[..., 0][neutral], a[..., 1][neutral], a[..., 2][neutral]
        cast_rb, cast_g = float(np.mean(r - b)), float(np.mean(gg - (r + b) / 2))
    else:
        cast_rb = cast_g = 0.0
    # تیزی: واریانسِ لاپلاسین؛ نویز: روشِ Immerkær روی همان خاکستری
    lap = 4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    sharp = float(lap[keep[1:-1, 1:-1]].var()) if keep[1:-1, 1:-1].any() else float(lap.var())
    k = (g[:-2, :-2] - 2 * g[:-2, 1:-1] + g[:-2, 2:] - 2 * g[1:-1, :-2] + 4 * g[1:-1, 1:-1] - 2 * g[1:-1, 2:]
         + g[2:, :-2] - 2 * g[2:, 1:-1] + g[2:, 2:])
    h, w = g.shape
    noise = float(math.sqrt(math.pi / 2) * np.abs(k).sum() / (6 * max(1, (w - 2) * (h - 2))))
    # زمینه: قابِ ۵٪ دورِ عکس
    m = max(2, int(min(h, w) * 0.05))
    border = np.concatenate([g[:m].ravel(), g[-m:].ravel(), g[:, :m].ravel(), g[:, -m:].ravel()])
    return {
        "width": img.width, "height": img.height, "megapixels": round(img.width * img.height / 1e6, 2),
        "has_alpha": img.mode == "RGBA",
        "p5": round(p5, 1), "p50": round(p50, 1), "p95": round(p95, 1), "contrast": round(p95 - p5, 1),
        "clip_hi": round(float((gv >= 250).mean()), 4), "clip_lo": round(float((gv <= 4).mean()), 4),
        "saturation": round(float(sat[keep].mean()), 1),
        "cast_rb": round(cast_rb, 1), "cast_g": round(cast_g, 1),
        "sharpness": round(sharp, 1), "noise": round(noise, 2),
        "border_mean": round(float(border.mean()), 1), "border_std": round(float(border.std()), 1),
        "graphic": graphic_like(img, noise),
    }


#: هشدارهای «کیفیتِ عکس» که برای طرحِ گرافیکی معنی ندارند (زمینهٔ تیره/تخت و متنِ روشن در طرح عیب نیست)
PHOTO_ONLY_FINDINGS = ("dark", "bright", "clipped", "flat", "cast", "blurry", "noisy", "plain_bg")


def findings(f: dict) -> list[dict]:
    """اندازه‌ها ⇐ جمله‌هایی که صاحبِ فروشگاه می‌فهمد (و پیشنهادِ خودکار از رویشان ساخته می‌شود).

    طرحِ گرافیکی (f["graphic"]) عکس نیست: فقط هشدارِ اندازه می‌گیرد، نه تیرگی/کم‌کنتراستی/رنگ‌زدگی.
    """
    out = []
    graphic = bool(f.get("graphic"))

    def add(what, note, value):
        """یک «یافته» (چه، یادداشت، مقدار) را اضافه می‌کند؛ برای گرافیک یافته‌های فقط‌عکس رد می‌شوند.
        ورودی: what، note، value.
        """
        if graphic and what in PHOTO_ONLY_FINDINGS:
            return
        out.append({"what": what, "note": note, "value": value})

    long_edge = max(f["width"], f["height"])
    if f["p50"] < 80:
        add("dark", f"عکس تیره است (روشناییِ میانه {round(f['p50'])} از ۲۵۵)", f["p50"])
    elif f["p50"] > 200 and f["clip_hi"] > 0.08 and not f.get("has_alpha"):
        add("bright", f"عکس خیلی روشن است ({round(f['clip_hi'] * 100)}٪ سفیدِ سوخته)", f["p50"])
    if f["clip_hi"] > 0.04 and f["p50"] <= 200 and f["border_std"] > 12:
        add("clipped", f"{round(f['clip_hi'] * 100)}٪ عکس سوخته (سفیدِ بی‌جزئیات)", f["clip_hi"])
    if f["contrast"] < 110:
        add("flat", f"عکس کم‌کنتراست و تخت است (فاصلهٔ تیره تا روشن {round(f['contrast'])})", f["contrast"])
    cast = max(abs(f["cast_rb"]), abs(f["cast_g"]) * 1.5)
    if cast > 14:
        tone = "زرد/نارنجی" if f["cast_rb"] > 14 else "آبی" if f["cast_rb"] < -14 else "سبز" if f["cast_g"] > 0 else "ارغوانی"
        add("cast", f"رنگ‌زدگیِ {tone} روی بخش‌های خنثی", round(cast, 1))
    if f["sharpness"] < 60 and long_edge >= 400:
        add("blurry", "عکس کمی تار است", f["sharpness"])
    if f["noise"] > 4.5:
        add("noisy", f"دانه/نویز دارد (حدودِ {f['noise']})", f["noise"])
    if long_edge < 1080:
        add("small", f"عکس کوچک است ({long_edge} پیکسل؛ اینستاگرام ۱۰۸۰ می‌خواهد)", long_edge)
    if long_edge > 4500:
        add("huge", f"عکس خیلی بزرگ است ({long_edge} پیکسل)", long_edge)
    if f["border_std"] < 14 and f["border_mean"] > 150 and not f.get("has_alpha"):
        add("plain_bg", "زمینهٔ ساده و روشن دارد (مناسبِ عکسِ فروشگاهی)", f["border_std"])
    return out


# ───────────────────────────── کارها

def _blend(a: Image.Image, b: Image.Image, strength: float) -> Image.Image:
    """ترکیبِ دو تصویر با نسبتِ strength (۰ تا ۱).
    ورودی: a: Image.Image، b: Image.Image، strength: float؛ خروجی: Image.Image.
    فراخوانی‌ها: Image.blend.
    """
    s = max(0.0, min(1.0, strength))
    if s >= 0.999:
        return b
    if s <= 0.001:
        return a
    return Image.blend(a, b, s)


def op_auto_tone(img, p, ctx):
    """تعادلِ سفیدیِ ملایم ⇐ کشش ⇐ گامای میانه‌ها؛ همه از روی نسخهٔ کوچک حساب و با جدولِ ۲۵۶تایی روی اصل اعمال
    می‌شود (عکسِ ۱۲ مگاپیکسلی در حافظهٔ اعشاری کپی نمی‌شود)."""
    rgb, alpha = _rgb(img)
    sm, _g, al = _small_gray(img, 600)
    mask = al > 0.5 if al is not None and (al > 0.5).sum() > 64 else np.ones(sm.shape[:2], bool)
    notes = []
    # ۱) تعادلِ سفیدیِ ملایم (دنیای خاکستری روی بخش‌های نزدیک به خنثی و میانه‌روشنِ خودِ اصل)
    gains = np.ones(3, np.float32)
    mx, mn, gray = sm.max(axis=2), sm.min(axis=2), sm.mean(axis=2)
    neutral = mask & ((mx - mn) < 0.35 * np.maximum(mx, 1)) & (gray > 30) & (gray < 235)
    if neutral.sum() > 300:
        means = sm[neutral].mean(axis=0)
        cand = np.clip(means.mean() / np.maximum(means, 1), 0.88, 1.12)
        if np.abs(cand - 1).max() > 0.02:
            gains = cand.astype(np.float32)
            notes.append("رفعِ رنگ‌زدگی")
    # ۲) کشیدنِ روشنایی تا دو سرِ هیستوگرام
    wb = sm * gains
    g2 = (wb[..., 0] * 0.299 + wb[..., 1] * 0.587 + wb[..., 2] * 0.114)[mask]
    lo, hi = (float(x) for x in np.percentile(g2, [0.5, 99.5]))
    scale = 1.0
    if hi - lo > 24:
        scale = min(255.0 / (hi - lo), 2.2)
        lo = max(0.0, min(lo, 60.0))
        if scale > 1.03:
            notes.append(f"دامنهٔ روشنایی ×{scale:.2f}")
    else:
        lo = 0.0
    # ۳) میانه‌های تیره ⇐ گامای روشن‌کننده
    gamma = 1.0
    med = float(np.median(np.clip((wb - lo) * scale, 0, 255).mean(axis=2)[mask]))
    if 20 < med < 105:
        gamma = max(0.62, math.log(0.45) / math.log(max(med, 1) / 255))
        notes.append("روشن کردنِ میانه‌ها")
    v = np.arange(256, dtype=np.float32)
    lut = []
    for c in range(3):
        x = np.clip((v * gains[c] - lo) * scale, 0, 255) / 255
        lut += [int(round(255 * y)) for y in np.power(x, gamma)]
    out = ImageEnhance.Color(rgb.point(lut)).enhance(1.06)
    ctx["notes"].append("نور و رنگِ خودکار: " + ("، ".join(notes) if notes else "تغییرِ چندانی لازم نبود"))
    return _with_alpha(_blend(rgb, out, p["strength"] / 100), alpha)


def op_color(img, p, ctx):
    """عملیاتِ «رنگ» (روشنایی، کنتراست، اشباع، ...) روی تصویر.
    ورودی: img، p، ctx؛ خروجی: نتیجهٔ _with_alpha.
    فراخوانی‌ها: _rgb، _with_alpha، enhance، r.point، b.point، Image.merge.
    """
    rgb, alpha = _rgb(img)
    out = rgb
    if p["brightness"]:
        out = ImageEnhance.Brightness(out).enhance(1 + p["brightness"] / 100 * 0.6)
    if p["contrast"]:
        out = ImageEnhance.Contrast(out).enhance(1 + p["contrast"] / 100 * (0.8 if p["contrast"] > 0 else 0.6))
    if p["saturation"]:
        out = ImageEnhance.Color(out).enhance(max(0.0, 1 + p["saturation"] / 100))
    if p["warmth"]:
        w = p["warmth"] / 100 * 0.12
        r, g, b = out.split()
        r = r.point(lambda v: min(255, int(v * (1 + w))))
        b = b.point(lambda v: min(255, int(v * (1 - w))))
        out = Image.merge("RGB", (r, g, b))
    if p["sharpness"]:
        out = out.filter(ImageFilter.UnsharpMask(radius=max(1.0, max(out.size) / 1500), percent=int(p["sharpness"] * 2.2),
                                                 threshold=2))
    return _with_alpha(out, alpha)


def op_look(img, p, ctx):
    """عملیاتِ «نگاه (look)» (افکتِ آماده) روی تصویر.
    ورودی: img، p، ctx؛ خروجی: نتیجهٔ _with_alpha.
    فراخوانی‌ها: _rgb، _with_alpha، convert، _blend، enhance، ImageOps.colorize.
    """
    rgb, alpha = _rgb(img)
    style = p["style"]
    if style == "bw":
        out = ImageEnhance.Contrast(ImageOps.grayscale(rgb)).enhance(1.12).convert("RGB")
    elif style == "sepia":
        g = ImageEnhance.Contrast(ImageOps.grayscale(rgb)).enhance(1.05)
        out = ImageOps.colorize(g, black=(38, 26, 16), white=(255, 240, 214), mid=(158, 122, 86))
    elif style == "warm":
        out = op_color(rgb, {"brightness": 4, "contrast": 0, "saturation": 8, "warmth": 45, "sharpness": 0}, ctx)
    elif style == "cool":
        out = op_color(rgb, {"brightness": 0, "contrast": 4, "saturation": -4, "warmth": -40, "sharpness": 0}, ctx)
    elif style == "vivid":
        out = ImageEnhance.Contrast(ImageEnhance.Color(rgb).enhance(1.35)).enhance(1.1)
    else:  # fade
        out = ImageEnhance.Color(rgb).enhance(0.82).point(lambda v: int(26 + v * (232 - 26) / 255))
    return _with_alpha(_blend(rgb, out.convert("RGB"), p["strength"] / 100), alpha)


def _inner_rect(w: int, h: int, angle_deg: float) -> tuple[int, int]:
    """بزرگ‌ترین مستطیلِ هم‌راستا داخلِ عکسِ چرخیده (بی گوشهٔ خالی)."""
    a = math.radians(abs(angle_deg))
    if a < 1e-6:
        return w, h
    long_side, short_side = max(w, h), min(w, h)
    sin_a, cos_a = math.sin(a), math.cos(a)
    if short_side <= 2 * sin_a * cos_a * long_side or abs(sin_a - cos_a) < 1e-10:
        x = 0.5 * short_side
        wr, hr = (x / sin_a, x / cos_a) if w >= h else (x / cos_a, x / sin_a)
    else:
        cos_2a = cos_a * cos_a - sin_a * sin_a
        wr, hr = (w * cos_a - h * sin_a) / cos_2a, (h * cos_a - w * sin_a) / cos_2a
    return max(1, int(wr)), max(1, int(hr))


def op_rotate(img, p, ctx):
    """عملیاتِ «چرخش» (turn و بریدنِ حاشیه).
    ورودی: img، p، ctx؛ خروجی: مقدارِ img.
    فراخوانی‌ها: img.rotate، _inner_rect، rot.crop، ImageOps.mirror، ImageOps.flip.
    """
    turn = int(p["turn"])
    if turn == 90:
        img = img.transpose(Image.Transpose.ROTATE_90)
    elif turn == 180:
        img = img.transpose(Image.Transpose.ROTATE_180)
    elif turn == 270:
        img = img.transpose(Image.Transpose.ROTATE_270)
    if p["straighten"]:
        w, h = img.size
        rot = img.rotate(p["straighten"], resample=Image.Resampling.BICUBIC, expand=False)
        iw, ih = _inner_rect(w, h, p["straighten"])
        left, top = (w - iw) // 2, (h - ih) // 2
        img = rot.crop((left, top, left + iw, top + ih))
    if p["flip_h"]:
        img = ImageOps.mirror(img)
    if p["flip_v"]:
        img = ImageOps.flip(img)
    return img


def _energy_arrays(img: Image.Image, center: bool = True):
    """(e, sx, sy, alpha): نقشهٔ «انرژی» روی کوچک‌نمای ۳۲۰ پیکسلیِ ``img`` — آلفا اگر عکس شفاف باشد (خودِ کالا)، وگرنه گرادیانِ
    روشنایی. ``center``: کمی سهمِ وسط (عکاس سوژه را وسط می‌گذارد؛ برای «جای پنجره» روشن، برای «جعبهٔ کالا» خاموش).
    sx/sy = نسبتِ کوچک‌نما به عکس. مرورگر همین را در smartFocus.energyMap بازتولید می‌کند."""
    side = 320
    t = thumbnail(img, side)
    sx, sy = t.width / img.width, t.height / img.height
    if t.mode == "RGBA":
        e = np.asarray(t.getchannel("A"), dtype=np.float32)
        return e, sx, sy, True
    g = np.asarray(ImageOps.grayscale(t), dtype=np.float32)
    gx = np.abs(np.diff(g, axis=1, append=g[:, -1:]))
    gy = np.abs(np.diff(g, axis=0, append=g[-1:, :]))
    e = gx + gy
    if center:
        # کمی سهمِ وسط (عکاس معمولاً سوژه را وسط می‌گذارد) تا لبه‌ی پرجزئیاتِ پس‌زمینه برنده نشود
        yy, xx = np.mgrid[0:e.shape[0], 0:e.shape[1]]
        cy, cx = (e.shape[0] - 1) / 2, (e.shape[1] - 1) / 2
        e *= 1.0 + 0.6 * np.exp(-(((yy - cy) / (0.45 * e.shape[0])) ** 2 + ((xx - cx) / (0.45 * e.shape[1])) ** 2))
    return e, sx, sy, False


def _energy_offset(img: Image.Image, crop_w: int, crop_h: int) -> tuple[int, int]:
    """جای پنجرهٔ برش که بیشترین «جزئیات» (یا خودِ کالا اگر شفاف است) را در بر بگیرد."""
    e, sx, sy, _alpha = _energy_arrays(img, True)
    cw, ch = max(1, int(round(crop_w * sx))), max(1, int(round(crop_h * sy)))
    col, row = e.sum(axis=0), e.sum(axis=1)
    best_x = best_y = 0
    if cw < e.shape[1]:
        c = np.concatenate([[0], np.cumsum(col)])
        wins = c[cw:] - c[:-cw]
        best_x = int(np.argmax(wins))
    if ch < e.shape[0]:
        c = np.concatenate([[0], np.cumsum(row)])
        wins = c[ch:] - c[:-ch]
        best_y = int(np.argmax(wins))
    return int(best_x / sx), int(best_y / sy)


# ───────────────────────────── «کالا وسطِ قاب» (قابِ جا دادن با دوربین)
# تشخیص همان نقشهٔ انرژیِ «سوژه (خودکار)» است (بی سهمِ وسط): جعبهٔ پیکسل‌های پرانرژی با بریدنِ ۰٫۳٪ِ کناری (لکهٔ تنها دور افتد).
# مرورگر همین را در smartFocus.subjectView با همین ثابت‌ها می‌سازد و خودش جای دوربین را به‌صورتِ ``view`` به کار می‌فرستد؛ این‌جا فقط
# وقتی لازم است که ``view`` نیامده باشد (کارِ بی‌مرورگر).
SUBJECT_MIN_FRAC = 0.004     # پیکسل‌های «سوژه» کمتر از این کسرِ کوچک‌نما ⇒ نویز ⇒ کلِ عکس
SUBJECT_TRIM = 0.003         # از هر سو این کسرِ جرم بریده می‌شود
SUBJECT_ALPHA_MIN = 32       # آلفای کمتر از این «سوژه» نیست (عکسِ شفاف)
SUBJECT_ENERGY_MIN = 12.0    # انرژیِ کمتر از این (نویزِ JPEG) هیچ‌وقت سوژه نیست
SUBJECT_ENERGY_REL = 0.2     # … و کمتر از این کسر از صدکِ ۹۹
SUBJECT_ZOOM_MAX = 6.0
SUBJECT_ZOOM_MIN = 1.08      # بزرگ‌نماییِ کمتر از این ⇒ کلِ عکس (همان جا دادنِ قدیمی)


def _rhu(x: float, nd: int) -> float:
    """گردکردنِ «نیم به بالا» (مثلِ Math.round ِ مرورگر؛ نه نیم به زوجِ round پایتون) تا مرورگر و سرور عددِ یکسان بدهند."""
    k = 10 ** nd
    return math.floor(x * k + 0.5) / k


def _subject_box(e, alpha: bool):
    """جعبهٔ (x0, y0, x1, y1) ِ پیکسل‌های سوژه در کوچک‌نما (x1/y1 انحصاری) یا None (تشخیص نشد)."""
    if alpha:
        mask = e >= SUBJECT_ALPHA_MIN
    else:
        p99 = float(np.percentile(e, 99))
        mask = e > max(SUBJECT_ENERGY_MIN, SUBJECT_ENERGY_REL * p99)
    total = int(mask.sum())
    if total < SUBJECT_MIN_FRAC * mask.size:
        return None
    trim = SUBJECT_TRIM * total

    def span(v):
        """بازهٔ غیرِ صفرِ یک بردارِ تجمعی (برای کادرِ سوژه).
        ورودی: v؛ خروجی: tuple (2 مقدار).
        فراخوانی‌ها: np.cumsum، np.argmax.
        """
        c = np.cumsum(v)
        lo = int(np.argmax(c > trim))
        r = np.cumsum(v[::-1])
        hi = len(v) - 1 - int(np.argmax(r > trim))
        return lo, hi + 1

    x0, x1 = span(mask.sum(axis=0))
    y0, y1 = span(mask.sum(axis=1))
    if not alpha:
        # انرژی تفاضلِ رو‌به‌جلو است: لبه‌ای بینِ پیکسلِ i و i+1 در اندیسِ i می‌افتد ⇒ مرزِ بالا/چپ یک پیکسل جلوتر است (x1/y1 از قبل مرز است)
        x0, y0 = min(x0 + 1, x1 - 1), min(y0 + 1, y1 - 1)
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def subject_view_from_box(w: int, h: int, box, tw: int, th: int):
    """جعبهٔ کالا (پیکسلِ عکسِ w×h) ⇒ ``[zoom, cx, cy]`` یا None (کالا تقریباً کلِ عکس است).

    zoom نسبت به «کلِ عکس در قاب» (``min(tw/w, th/h)``): ``min(tw/bw, th/bh) / min(tw/w, th/h)`` — کالا به‌اندازه‌ای بزرگ
    می‌شود که بُعدِ بزرگ‌ترش همهٔ جای قاب (منهای حاشیه) را پر کند؛ حاشیه خودش در قاب می‌نشیند (``padding``)."""
    x0, y0, x1, y1 = box
    bw, bh = max(1.0, x1 - x0), max(1.0, y1 - y0)
    zoom = min(tw / bw, th / bh) / min(tw / w, th / h)
    zoom = min(SUBJECT_ZOOM_MAX, zoom)
    if zoom < SUBJECT_ZOOM_MIN:
        return None
    return [_rhu(zoom, 4), _rhu((x0 + x1) / 2 / w, 5), _rhu((y0 + y1) / 2 / h, 5)]


def subject_view(img: Image.Image, tw: int, th: int):
    """جای دوربینِ «کالا وسطِ قاب» برای ``img`` (پس از هندسه) و قابِ tw×th؛ تشخیص نشد/کالا کلِ عکس است ⇒ None."""
    e, sx, sy, alpha = _energy_arrays(img, False)
    box = _subject_box(e, alpha)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    return subject_view_from_box(img.width, img.height, (x0 / sx, y0 / sy, x1 / sx, y1 / sy), tw, th)


def crop_format_target(p) -> tuple[int, int, str]:
    """(عرض، ارتفاع، برچسب) قابِ خروجیِ ``crop_format``؛ ``format="custom"`` ⇐ مربعِ ``size × size``."""
    if p.get("format") == "custom":
        side = int(max(200, min(4000, int(p.get("size") or 2000))))
        return side, side, f"قابِ {side}×{side}"
    return SOCIAL_FORMATS[p["format"]]


def crop_format_geometry(p, w: int, h: int, energy=None, subject=None) -> dict:
    """هندسهٔ قطعیِ ``crop_format`` برای ورودیِ w×h — یک منبعِ حقیقت برای ``op_crop_format``، ``frames.py`` و مرورگر.

    ⇐ cover:   ``{"mode": "cover", "size": (tw, th), "label", "box": (x0, y0, x1, y1) پیکسلِ ورودی،
                 "exact": True وقتی box از window آمده (اعشاری)، "upscale": بزرگ‌شدگی, "approx": bool}``
    ⇐ contain: ``{"mode": "contain", "size", "label", "fg": (nw, nh), "pos": (left, top)}``؛ با «کالا وسطِ قاب»
                 (``subject="auto"`` و دوربینی که ``view`` یا ``subject()`` داده) کلید‌های ``"view": {"scale", "left", "top"}`` (اعشاری،
                 جای عکس در بوم؛ ممکن است از بوم بیرون بزند) هم می‌آید و ``fg``/``pos`` فقط گردشدهٔ همان‌اند.
    ``energy(cw, ch) ⇐ (x, y)`` فقط برای cover با focus=smart و بی window لازم است؛ نبودنش ⇐ وسط و ``approx=True``.
    ``subject() ⇐ [zoom, cx, cy] | None`` فقط برای contain با subject=auto و بی view؛ نبودنش ⇐ کلِ عکس و ``approx=True``.
    """
    tw, th, label = crop_format_target(p)
    if p["fit"] == "cover":
        window = p.get("window") or []
        if len(window) == 4:
            wx, wy, ww, wh = (float(v) for v in window)
            box = (max(0.0, min(w - 1.0, wx * w)), max(0.0, min(h - 1.0, wy * h)),
                   max(1.0, min(float(w), (wx + ww) * w)), max(1.0, min(float(h), (wy + wh) * h)))
            if box[2] - box[0] < 1.0 or box[3] - box[1] < 1.0:
                box = (0.0, 0.0, float(w), float(h))
            up = max(tw / max(1e-9, box[2] - box[0]), th / max(1e-9, box[3] - box[1]))
            return {"mode": "cover", "size": (tw, th), "label": label, "box": box, "exact": True, "upscale": up,
                    "approx": False}
        scale = max(tw / w, th / h)
        cw, ch = min(w, int(round(tw / scale))), min(h, int(round(th / scale)))
        focus, approx = p["focus"], False
        if focus == "smart":
            if energy is not None:
                x, y = energy(cw, ch)
            else:
                x, y, approx = (w - cw) // 2, (h - ch) // 2, True
        else:
            x = {"left": 0, "right": w - cw}.get(focus, (w - cw) // 2)
            y = {"top": 0, "bottom": h - ch}.get(focus, (h - ch) // 2)
        x, y = max(0, min(w - cw, x)), max(0, min(h - ch, y))
        return {"mode": "cover", "size": (tw, th), "label": label, "box": (x, y, x + cw, y + ch), "exact": False,
                "upscale": scale, "approx": approx}
    pad = max(0.0, min(40.0, float(p.get("padding") or 0))) / 100.0
    scale = min(tw / w, th / h) * (1.0 - 2.0 * pad)
    view, approx = None, False
    if p.get("subject") == "auto":
        given = p.get("view") or []
        if len(given) == 3:
            view = [float(v) for v in given]
        elif subject is not None:
            view = subject()
        else:
            approx = True
    if view is not None and (view[0] > 1.0 + 1e-9 or abs(view[1] - 0.5) > 1e-9 or abs(view[2] - 0.5) > 1e-9):
        zoom, cx, cy = view
        s2 = scale * zoom
        fw, fh = w * s2, h * s2
        left, top = tw / 2.0 - cx * fw, th / 2.0 - cy * fh
        return {"mode": "contain", "size": (tw, th), "label": label, "fg": (max(1, int(round(fw))), max(1, int(round(fh)))),
                "pos": (int(math.floor(left)), int(math.floor(top))),
                "view": {"scale": s2, "left": left, "top": top, "zoom": zoom, "cx": cx, "cy": cy}}
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    geo = {"mode": "contain", "size": (tw, th), "label": label, "fg": (nw, nh), "pos": ((tw - nw) // 2, (th - nh) // 2)}
    if approx:
        geo["approx"] = True
    return geo


def op_crop_format(img, p, ctx):
    """قابِ نهایی (شبکه‌ها یا مربعِ دلخواه) — هندسه قطعی است و مرورگر عیناً همین را بازتولید می‌کند. ورودی w×h، قاب tw×th
    (``crop_format_target``، هندسه در ``crop_format_geometry``):

    * **cover** بی ``window``: ``scale = max(tw/w, th/h)``؛ پنجرهٔ برش ``cw×ch = min(w, round(tw/scale)) × min(h, round(th/scale))``
      در جای ``focus`` (left/right/top/bottom/center؛ ``smart`` ⇐ ``_energy_offset``)؛ برش ⇐ تغییرِ اندازه به tw×th با LANCZOS.
    * **cover با ``window=[x, y, w', h']``** (کسری از ورودی؛ ``focus`` را کنار می‌زند): جعبهٔ برش
      ``(x·w, y·h, (x+w')·w, (y+h')·h)`` به پیکسلِ اعشاری؛ برشِ صحیحِ دربرگیرنده (floor/ceil) و بعد
      ``resize((tw, th), LANCZOS, box=<همان جعبه نسبت به برش>)`` — یعنی «پنجره ⇐ برش ⇐ LANCZOS به tw×th» بی نشتِ پیکسل‌های
      بیرونِ پنجره (نسبتِ پنجره با قاب فرق کند کشیده می‌شود؛ مرورگر پنجره را هم‌نسبتِ قاب می‌دهد).
    * **contain**: ``scale = min(tw/w, th/h) · (1 − 2·padding/100)``؛ ``nw×nh = round(w·scale) × round(h·scale)`` (≥۱)،
      وسط‌چین در ``((tw−nw)//2, (th−nh)//2)``. ``fill``: ``blur`` (الگوریتمِ قدیم: نسخهٔ cover و ۸ برابر کوچک‌شده با
      GaussianBlur(6) و روشنی ×۰٫۸۲؛ به padding وابسته نیست)، ``white``، ``black``، ``color`` (= ``fill_color``) — خروجی RGB —
      یا ``transparent``: بومِ RGBA با آلفای ۰ بیرونِ محتوا (آلفای خودِ عکس درونِ محتوا می‌ماند). خروجیِ JPEG طبقِ معمول روی
      سفید flatten می‌شود.
    """
    w, h = img.size
    tw0, th0, _lbl = crop_format_target(p)
    geo = crop_format_geometry(p, w, h, lambda cw, ch: _energy_offset(img, cw, ch), lambda: subject_view(img, tw0, th0))
    tw, th = geo["size"]
    if geo["mode"] == "cover":
        if geo["exact"]:
            # برشِ صحیحِ دربرگیرندهٔ پنجره، بعد تغییرِ اندازهٔ اعشاریِ همان پنجره: پیکسل‌های بیرونِ پنجره نشت نمی‌کنند
            x0, y0, x1, y1 = geo["box"]
            ix0, iy0 = int(math.floor(x0 + 1e-6)), int(math.floor(y0 + 1e-6))
            ix1, iy1 = min(w, int(math.ceil(x1 - 1e-6))), min(h, int(math.ceil(y1 - 1e-6)))
            sub = img.crop((ix0, iy0, ix1, iy1))
            out = sub.resize((tw, th), Image.Resampling.LANCZOS,
                             box=(x0 - ix0, y0 - iy0, min(float(sub.width), x1 - ix0), min(float(sub.height), y1 - iy0)))
        else:
            out = img.crop(geo["box"]).resize((tw, th), Image.Resampling.LANCZOS)
        if geo["upscale"] > 1.05:
            ctx["notes"].append(f"عکس از {geo['label']} کوچک‌تر بود و بزرگ شد (برای کیفیتِ بهتر «بزرگ‌نماییِ هوشمند» را اضافه کنید)")
        return out
    # contain: کلِ عکس دیده می‌شود (با حاشیهٔ اختیاری)، دورش پر می‌شود
    if geo.get("view"):
        # «کالا وسطِ قاب»: عکس بزرگ‌تر از قاب می‌شود و از آن بیرون می‌زند ⇒ فقط بخشِ داخلِ قاب ساخته می‌شود (حافظه و دقت)
        got = _view_part(img, geo["view"], tw, th)
        if got is None:
            fg, pos = Image.new("RGBA" if img.mode == "RGBA" else "RGB", (1, 1), (0, 0, 0, 0)), (tw, th)     # بیرونِ کامل
        else:
            fg, pos = got
    else:
        fg = img.resize(geo["fg"], Image.Resampling.LANCZOS)
        pos = geo["pos"]
    fill = p["fill"]
    if fill == "transparent":
        canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        canvas.paste(fg.convert("RGBA"), pos)       # بی ماسک ⇒ RGBA و آلفا عیناً کپی می‌شود
        return canvas
    if fill == "blur":
        cover = max(tw / w, th / h)
        bg = flatten(img).resize((max(tw, int(w * cover)), max(th, int(h * cover))), Image.Resampling.BILINEAR)
        left, top = (bg.width - tw) // 2, (bg.height - th) // 2
        bg = bg.crop((left, top, left + tw, top + th))
        small = bg.resize((max(1, tw // 8), max(1, th // 8)), Image.Resampling.BILINEAR)
        bg = small.filter(ImageFilter.GaussianBlur(6)).resize((tw, th), Image.Resampling.BICUBIC)
        bg = ImageEnhance.Brightness(bg).enhance(0.82)
    else:
        color = {"white": "#ffffff", "black": "#000000"}.get(fill, p["fill_color"])
        bg = Image.new("RGB", (tw, th), color)
    # کالای شفاف روی همان زمینه می‌نشیند (قالبِ شبکه‌ها شفافیت نمی‌خواهد؛ شفاف‌خواه «transparent» را بگذارد)
    bg.paste(fg.convert("RGB"), pos, fg.getchannel("A") if fg.mode == "RGBA" else None)
    return bg


def _view_part(img: Image.Image, v: dict, tw: int, th: int):
    """بخشِ دیدنیِ عکس در قاب tw×th برای دوربینِ ``v`` ({scale, left, top}: جای عکس در بوم، اعشاری) ⇒ (تصویرِ همان بخش، گوشهٔ بالا-چپ
    در بوم) یا None (عکس کاملاً بیرونِ قاب است). برشِ صحیحِ دربرگیرنده و بعد تغییرِ اندازهٔ اعشاریِ همان بخش (مثلِ cover با window)."""
    w, h = img.size
    s, left, top = float(v["scale"]), float(v["left"]), float(v["top"])
    dx0, dy0 = max(0, int(round(left))), max(0, int(round(top)))
    dx1, dy1 = min(tw, int(round(left + w * s))), min(th, int(round(top + h * s)))
    if dx1 <= dx0 or dy1 <= dy0:
        return None
    x0, y0 = max(0.0, (dx0 - left) / s), max(0.0, (dy0 - top) / s)
    x1, y1 = min(float(w), (dx1 - left) / s), min(float(h), (dy1 - top) / s)
    if x1 - x0 < 1e-6 or y1 - y0 < 1e-6:
        return None
    ix0, iy0 = int(math.floor(x0 + 1e-6)), int(math.floor(y0 + 1e-6))
    ix1, iy1 = min(w, int(math.ceil(x1 - 1e-6))), min(h, int(math.ceil(y1 - 1e-6)))
    sub = img.crop((ix0, iy0, ix1, iy1))
    part = sub.resize((dx1 - dx0, dy1 - dy0), Image.Resampling.LANCZOS,
                      box=(x0 - ix0, y0 - iy0, min(float(sub.width), x1 - ix0), min(float(sub.height), y1 - iy0)))
    return part, (dx0, dy0)


def op_crop_rect(img, p, ctx):
    """برشِ مستطیلی با مختصاتِ نسبی (٪ از عکسی که همین‌جا هست)؛ کمتر از ۸ پیکسل نمی‌شود."""
    w, h = img.size
    x0 = max(0, min(w - 8, int(round(w * p["x"] / 100))))
    y0 = max(0, min(h - 8, int(round(h * p["y"] / 100))))
    x1 = max(x0 + 8, min(w, x0 + int(round(w * p["w"] / 100))))
    y1 = max(y0 + 8, min(h, y0 + int(round(h * p["h"] / 100))))
    if (x0, y0, x1, y1) == (0, 0, w, h):
        return img
    return img.crop((x0, y0, x1, y1))


def op_resize(img, p, ctx):
    """عملیاتِ «تغییرِ اندازه» (ضلعِ بلند).
    ورودی: img، p، ctx؛ خروجی: مقدارِ img | مقدارِ out.
    فراخوانی‌ها: out.thumbnail.
    """
    long_edge = int(p["long_edge"])
    if max(img.size) <= long_edge:
        ctx["notes"].append("اندازه: عکس از این کوچک‌تر بود و دست نخورد")
        return img
    out = img.copy()
    out.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
    return out


def _font(size: int, bold=True):
    """فونتِ پررنگ یا معمولی با اندازهٔ size.
    ورودی: size: int، bold = True؛ خروجی: نتیجهٔ truetype.
    """
    path = tov._find_font(tov.FONT_CANDIDATES_BOLD if bold else tov.FONT_CANDIDATES_REGULAR)
    return ImageFont.truetype(path, max(8, int(size)))


def _wrap(draw, text: str, font, max_w: int) -> list[str]:
    """متن را به خط‌هایی با پهنای حداکثرِ max_w می‌شکند.
    ورودی: draw، text: str، font، max_w: int؛ خروجی: list[str].
    فراخوانی‌ها: draw.textlength، tov.shape_rtl، tov._draw_kwargs.
    """
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if not cur or draw.textlength(tov.shape_rtl(trial), font=font, **tov._draw_kwargs()) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines[:4]


def _hex(c: str, alpha: int = 255):
    """رنگِ hex را به (R, G, B, A) تبدیل می‌کند.
    ورودی: c: str، alpha: int = 255؛ خروجی: tuple (4 مقدار).
    """
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha


def op_text(img, p, ctx):
    """عملیاتِ «متن»: متن را با فونت و جایگاهِ دلخواه روی تصویر می‌نویسد. (متن)
    ورودی: img، p، ctx.
    فراخوانی‌ها: img.convert، Image.new، ImageDraw.Draw، _hex، Image.alpha_composite، _font.
    """
    base = img.convert("RGBA")
    w, h = base.size
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    size = max(12, int(w * p["size"] / 100))
    main_font, sub_font = _font(size, True), _font(int(size * 0.62), False)
    max_w = int(w * 0.88)
    rows = [(line, main_font) for line in _wrap(d, p["text"], main_font, max_w)] if p["text"] else []
    rows += [(line, sub_font) for line in _wrap(d, p["subtext"], sub_font, max_w)] if p["subtext"] else []
    heights = [f.getbbox("آگ")[3] + int(f.size * 0.35) for _l, f in rows]
    block = sum(heights)
    pad = int(size * 0.6)
    top = {"top": int(h * 0.05) + pad, "center": (h - block) // 2}.get(p["position"], h - int(h * 0.05) - pad - block)
    band = p["band"]
    if band == "gradient":
        pos = p["position"]
        if pos == "top":
            y0, y1 = 0, min(h, top + block + pad * 3)
        elif pos == "bottom":
            y0, y1 = max(0, top - pad * 3), h
        else:
            y0, y1 = max(0, top - pad * 2), min(h, top + block + pad * 2)
        span = max(1, y1 - y0)
        for i in range(span):
            t = i / span
            alpha = 110 if pos == "center" else int(190 * ((1 - t) if pos == "top" else t) ** 1.3)
            d.line([(0, y0 + i), (w, y0 + i)], fill=(0, 0, 0, alpha))
    elif band in ("box", "light"):
        widths = [d.textlength(tov.shape_rtl(line), font=f, **tov._draw_kwargs()) for line, f in rows]
        bw = int(max(widths or [0]) + pad * 2)
        x0 = (w - bw) // 2
        d.rounded_rectangle([x0, top - pad, x0 + bw, top + block + pad // 2], radius=pad,
                            fill=(0, 0, 0, 150) if band == "box" else (255, 255, 255, 200))
    color = _hex(p["color"])
    y = top
    for (line, f), lh in zip(rows, heights):
        shaped = tov.shape_rtl(line)
        tw = d.textlength(shaped, font=f, **tov._draw_kwargs())
        x = (w - tw) / 2
        if band in ("none", "gradient"):
            d.text((x + max(1, size // 28), y + max(1, size // 28)), shaped, font=f, fill=(0, 0, 0, 140), **tov._draw_kwargs())
        d.text((x, y), shaped, font=f, fill=color, **tov._draw_kwargs())
        y += lh
    out = Image.alpha_composite(base, layer)
    return out if img.mode == "RGBA" else out.convert("RGB")


def _place(pos: str, w: int, h: int, lw: int, lh: int, margin: int) -> tuple[int, int]:
    """جایگاهِ (x, y) یک جعبه (lw×lh) در تصویرِ w×h برای گوشهٔ pos با حاشیهٔ margin.
    ورودی: pos: str، w: int، h: int، lw: int، lh: int، margin: int؛ خروجی: tuple[int, int].
    """
    return {
        "br": (w - lw - margin, h - lh - margin), "bl": (margin, h - lh - margin),
        "tr": (w - lw - margin, margin), "tl": (margin, margin),
        "center": ((w - lw) // 2, (h - lh) // 2),
    }.get(pos, (w - lw - margin, h - lh - margin))


def op_logo(img, p, ctx):
    """عملیاتِ «لوگو»: لوگوی برند را در گوشهٔ دلخواه می‌گذارد.
    ورودی: img، p، ctx.
    خطا: OpError؛ فراخوانی‌ها: convert، logo.resize، _place، img.convert، base.alpha_composite،
    OpError.
    """
    path = ctx["logo_path"](p)
    if not path:
        raise OpError("لوگویی پیدا نشد: در «پروفایل برند» لوگو بگذارید یا عکسی از کتابخانه انتخاب کنید.")
    logo = load(path).convert("RGBA")
    w, h = img.size
    lw = max(8, int(w * p["size"] / 100))
    lh = max(1, int(logo.height * lw / logo.width))
    if lh > h * 0.6:
        lh = int(h * 0.6)
        lw = max(1, int(logo.width * lh / logo.height))
    logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
    if p["opacity"] < 100:
        logo.putalpha(logo.getchannel("A").point(lambda v: int(v * p["opacity"] / 100)))
    x, y = _place(p["position"], w, h, lw, lh, int(min(w, h) * p["margin"] / 100))
    base = img.convert("RGBA")
    base.alpha_composite(logo, (max(0, x), max(0, y)))
    return base if img.mode == "RGBA" else base.convert("RGB")


def op_watermark(img, p, ctx):
    """عملیاتِ «واترمارک»: متنِ واترمارک (یا نامِ فروشگاه) را می‌نویسد.
    ورودی: img، p، ctx.
    فراخوانی‌ها: _font، tov.shape_rtl، _hex، img.convert، ImageDraw.Draw، Image.new.
    """
    text = p["text"] or ctx.get("store_name") or "NMarketing"
    w, h = img.size
    size = max(10, int(w * p["size"] / 100))
    font = _font(size, True)
    shaped = tov.shape_rtl(text)
    color = _hex(p["color"], int(255 * p["opacity"] / 100))
    shadow = (0, 0, 0, int(160 * p["opacity"] / 100))
    base = img.convert("RGBA")
    probe = ImageDraw.Draw(base)
    tw = int(probe.textlength(shaped, font=font, **tov._draw_kwargs())) + 4
    th = font.getbbox("آگ")[3] + 6
    stamp = Image.new("RGBA", (tw + 4, th + 4), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.text((3, 3), shaped, font=font, fill=shadow, **tov._draw_kwargs())
    sd.text((1, 1), shaped, font=font, fill=color, **tov._draw_kwargs())
    if p["mode"] == "corner":
        x, y = _place(p["position"], w, h, stamp.width, stamp.height, int(min(w, h) * 0.03))
        base.alpha_composite(stamp, (max(0, x), max(0, y)))
    else:
        tile = stamp.rotate(28, expand=True, resample=Image.Resampling.BICUBIC)
        step_x, step_y = int(tile.width * 1.6), int(tile.height * 2.2)
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        for row, yy in enumerate(range(-tile.height // 2, h, max(8, step_y))):
            for xx in range(-tile.width // 2 + (row % 2) * step_x // 2, w, max(8, step_x)):
                layer.paste(tile, (xx, yy), tile)
        base = Image.alpha_composite(base, layer)
    return base if img.mode == "RGBA" else base.convert("RGB")


def op_develop(img, p, ctx):
    """لغزنده‌های کیت (۵۸ تا + منحنی + لکه) روی سرورِ سایت — پورتِ numpy ِ موتورِ کیت (develop_np). شفافیت می‌ماند."""
    from . import develop_np, layers

    rgb, alpha = _rgb(img)
    w, h = rgb.size
    arr = np.asarray(rgb, dtype=np.uint8).astype(np.float32) / 255.0
    scale = float(ctx.get("scale") or 1.0)
    if w * h > layers.FLOAT_WORK_PIXELS:
        import cv2

        k = math.sqrt(layers.FLOAT_WORK_PIXELS / (w * h))
        small = cv2.resize(arr, (max(1, int(w * k)), max(1, int(h * k))), interpolation=cv2.INTER_AREA)
        del arr
        res = develop_np.develop(small, p["adjust"], p["curve"], p["spots"], scale=scale * k, inplace=True)
        out = cv2.resize(res, (w, h), interpolation=cv2.INTER_LANCZOS4)
        ctx["notes"].append("عکس بزرگ است؛ ظهور روی نسخهٔ ۱۶ مگاپیکسلی انجام و بزرگ شد")
    else:
        out = develop_np.develop(arr, p["adjust"], p["curve"], p["spots"], scale=scale, inplace=True)
    res_img = Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")
    return _with_alpha(res_img, alpha)


def op_compose(img, p, ctx):
    """عملیاتِ «ترکیب»: لایه‌های پروژه را با layers.compose ترکیب می‌کند.
    ورودی: img، p، ctx؛ خروجی: نتیجهٔ compose.
    """
    from . import layers

    return layers.compose(img, p["layers"], ctx, project=int(p.get("project") or 0))


def op_liquify(img, p, ctx):
    """نقشهٔ مایع‌سازیِ پروژه (liquify.bin) روی عکس؛ نقشه نبود یا خراب بود ⇒ یادداشت و عکسِ دست‌نخورده.
    پیش‌نمایش (ctx["scale"] < 1) با INTER_LINEAR، خروجیِ کامل با INTER_CUBIC."""
    from . import liquify

    getter = ctx.get("liquify_path")
    path = getter(int(p.get("project") or 0)) if getter else None
    if not path or not Path(path).is_file():
        ctx["notes"].append("نقشهٔ مایع‌سازیِ پروژه پیدا نشد و نادیده گرفته شد")
        return img
    try:
        field = liquify.load_field(path)
    except (liquify.LiquifyError, OSError):
        ctx["notes"].append("نقشهٔ مایع‌سازی خراب بود و نادیده گرفته شد")
        return img
    quality = "final" if float(ctx.get("scale") or 1.0) >= 0.999 else "fast"
    return liquify.apply(img, field, quality=quality)


def op_perspective(img, p, ctx):
    """اصلاحِ پرسپکتیو/کیستون: چهارضلعیِ tl,tr,br,bl (نسبی) ⇐ مستطیل."""
    import cv2

    pts = [p[k] for k in ("tl", "tr", "br", "bl")]
    full = [[0, 0], [1, 0], [1, 1], [0, 1]]
    if all(abs(a[0] - b[0]) < 1e-4 and abs(a[1] - b[1]) < 1e-4 for a, b in zip(pts, full)):
        return img
    w, h = img.size
    src = np.float32([[x * w - 0.5, y * h - 0.5] for x, y in pts])

    def dist(a, b):
        """فاصلهٔ پیکسلیِ دو نقطهٔ نسبی.
        ورودی: a، b؛ خروجی: نتیجهٔ hypot.
        برمی‌گرداند: math.hypot ((a[0] - b[0]) * w, (a[1] - b[1]) * h)
        """
        return math.hypot((a[0] - b[0]) * w, (a[1] - b[1]) * h)

    ow = (dist(pts[0], pts[1]) + dist(pts[3], pts[2])) / 2
    oh = (dist(pts[0], pts[3]) + dist(pts[1], pts[2])) / 2
    k = min(1.0, 8000 / max(ow, oh, 1))
    ow, oh = max(8, int(round(ow * k))), max(8, int(round(oh * k)))
    dst = np.float32([[-0.5, -0.5], [ow - 0.5, -0.5], [ow - 0.5, oh - 0.5], [-0.5, oh - 0.5]])
    m = cv2.getPerspectiveTransform(src, dst)
    arr = np.asarray(img.convert("RGBA") if img.mode == "RGBA" else img.convert("RGB"))
    out = cv2.warpPerspective(arr, m, (ow, oh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(out, "RGBA" if img.mode == "RGBA" else "RGB")


OPS = {
    "auto_tone": op_auto_tone, "color": op_color, "look": op_look, "rotate": op_rotate,
    "crop_format": op_crop_format, "crop_rect": op_crop_rect, "resize": op_resize, "text": op_text, "logo": op_logo, "watermark": op_watermark,
    "develop": op_develop, "compose": op_compose, "perspective": op_perspective, "liquify": op_liquify,
}


def run(img: Image.Image, ops: list[dict], ctx: dict) -> tuple[Image.Image, dict]:
    """کارهای سرورِ سایت به ترتیب ⇐ (تصویر، تنظیماتِ خروجی). «export» فقط قالب را تعیین می‌کند."""
    ctx.setdefault("notes", [])
    ctx.setdefault("scale", 1.0)      # اندازهٔ کار به اندازهٔ اصل (پیش‌نمایش < ۱) — شعاعِ شارپ و اندازهٔ دانه در develop
    export = None
    for o in ops:
        if o["tool"] == "export":
            export = o["params"]
            continue
        fn = OPS.get(o["tool"])
        if fn is None:
            raise OpError(f"ابزارِ «{o['tool']}» روی سرورِ سایت نیست.")
        img = fn(img, o["params"], ctx)
        if max(img.size) > 12000:
            raise OpError("نتیجه بیش از اندازه بزرگ شد.")
    return img, export or {}


def default_format(img: Image.Image, source_suffix: str) -> str:
    """قالبِ خروجیِ پیش‌فرض: PNG اگر آلفا دارد، وگرنه از پسوندِ منبع/JPEG.
    ورودی: img: Image.Image، source_suffix: str؛ خروجی: str.
    """
    if img.mode == "RGBA":
        return "png"
    return "webp" if source_suffix.lower() == ".webp" else "jpeg"


def save_bytes(path: Path, data: bytes) -> None:
    """بایت‌ها را در مسیر می‌نویسد (پوشه را اگر نبود می‌سازد).
    ورودی: path: Path، data: bytes.
    اثر: نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: parent.mkdir، tmp.write_bytes.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def same_image(a: Image.Image, b: Image.Image) -> bool:
    """آیا دو تصویر یکسان‌اند (اندازه، حالت، پیکسل‌ها)؟
    ورودی: a: Image.Image، b: Image.Image؛ خروجی: bool.
    """
    if a.size != b.size or a.mode != b.mode:
        return False
    return ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is None
