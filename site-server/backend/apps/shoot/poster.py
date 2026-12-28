"""پوسترِ تبلیغاتی (و کارتِ پایانیِ ویدیو) با Pillow روی سرورِ سایت.

بهترین عکس ⇐ (اگر سرورِ پردازش روشن است) حذفِ پس‌زمینه با کیتِ ادیتورِ عکس (photo.edit، kit_background) ⇐ روی
زمینهٔ رنگیِ برند؛ وگرنه همان عکس در یک قابِ گرد روی نسخهٔ محوشده و رنگی‌شدهٔ خودش. متن‌ها (نام، ویژگی‌ها، قیمت،
دعوت به خرید) راست‌به‌چپ با فونتِ وزیرمتن، لوگوی فروشگاه در گوشه.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: brand_color، grade، compose، request_cutout، store_logo
# وابسته به: photoedit، photoedit.models، photoedit.ops، photoedit.services، photoedit.tasks، shoot.media،
# services.imaging و 1 مورد دیگر
# توسط: shoot.render، shoot.views
# آزمون‌ها: shoot.tests
from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from .plan import _FA_DIGITS, spoken_fact

logger = logging.getLogger(__name__)

SIZES = {"1:1": (1080, 1080), "4:5": (1080, 1350), "9:16": (1080, 1920)}
TEMPLATES = {"clean": "روشن و تمیز", "bold": "تیره و پررنگ", "minimal": "ساده و سفید"}
DEFAULT_BRAND = (124, 58, 237)
#: صبرِ پوستر برای نوبتِ سرورِ پردازش. ۱۵۰ ثانیه کم بود: سرور سرگرمِ ساختِ یک عکس (۱۰۰ ثانیه) و چند متن بود و هر چهار پوسترِ آزمون بی‌حذفِ پس‌زمینه تحویل شد.
#: کار پس‌زمینه‌ای است و نوبت را به کاربر نشان می‌دهد
CUTOUT_WAIT_S = int(os.getenv("SHOOT_CUTOUT_WAIT", "900"))
CUTOUT_POLL_S = 5
#: برای هر برداشت یک کار: پوسترِ ۴:۵ و ۹:۱۶ ِ هم‌زمان یک نسخهٔ بی‌پس‌زمینه می‌خواهند، نه دو کارِ تکراری در صف
_cut_locks: dict[int, threading.Lock] = {}
_cut_guard = threading.Lock()


def _hex(value) -> tuple | None:
    """رنگِ hex را به (R, G, B) تبدیل می‌کند؛ نامعتبر ⇒ None.
    ورودی: value؛ خروجی: tuple | None.
    """
    s = str(value or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        return None
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def brand_color(store) -> tuple:
    """رنگِ اصلیِ برندِ فروشگاه (R, G, B)؛ نبود ⇒ رنگِ پیش‌فرض.
    ورودی: store؛ خروجی: tuple.
    فراخوانی‌ها: _hex.
    """
    colors = getattr(store, "colors", None) or {}
    if isinstance(colors, dict):
        for key in ("primary", "brand", "main", "accent", "color"):
            c = _hex(colors.get(key))
            if c:
                return c
    elif isinstance(colors, list):
        for item in colors:
            c = _hex(item)
            if c:
                return c
    return DEFAULT_BRAND


def _mix(a, b, t):
    """ترکیبِ خطیِ دو رنگ (R, G, B) با نسبتِ t.
    ورودی: a، b، t؛ خروجی: نتیجهٔ tuple.
    برمی‌گرداند: tuple ((int (a[i] + (b[i] - a[i]) * t) for i in range (3)))
    """
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _on(fill: tuple) -> tuple:
    """رنگِ متنِ خوانا روی این رنگ: سفید، مگر رنگِ برند روشن باشد (قیمتِ سفید روی سبزِ روشن یا زرد خوانده نمی‌شد)."""
    from apps.photoedit.designer import colorx

    return (255, 255, 255) if colorx.contrast((255, 255, 255), fill) >= 3.0 else (24, 24, 32)


def _ink_on_white(color: tuple) -> tuple:
    """همان رنگِ برند، آن‌قدر تیره که روی زمینهٔ سفید خوانا باشد (قالبِ ساده)."""
    from apps.photoedit.designer import colorx

    for k in range(8):
        c = _mix(color, (0, 0, 0), k * 0.1)
        if colorx.contrast(c, (248, 247, 250)) >= 4.5:
            return c
    return (28, 24, 40)


def _font(size: int, bold: bool = True):
    """فونتِ Pillow برای پوستر (پررنگ یا معمولی) از ابزارِ ادیتورِ عکس.
    ورودی: size: int، bold: bool = True؛ خروجی: نتیجهٔ pe_font.
    """
    from apps.photoedit.ops import _font as pe_font

    return pe_font(size, bold)


def _shape(text: str) -> str:
    """متنِ فارسی را برای رسمِ درست (شکل‌دهی) آماده می‌کند.
    ورودی: text: str؛ خروجی: str.
    """
    from services.imaging import text_overlay as tov

    return tov.shape_rtl(text)


def _kw() -> dict:
    """آرگومان‌های کشیدنِ متنِ فارسی (جهت و زبان) برای Pillow.
    خروجی: dict.
    """
    from services.imaging import text_overlay as tov

    return tov._draw_kwargs()


def _width(draw, text, font) -> float:
    """پهنای متنِ شکل‌داده‌شده (پیکسل) با فونتِ داده‌شده.
    ورودی: draw، text، font؛ خروجی: float.
    برمی‌گرداند: draw.textlength (_shape (text), font=font, **_kw ())
    """
    return draw.textlength(_shape(text), font=font, **_kw())


def _line_h(font) -> int:
    """ارتفاعِ خطِ متن (کادرِ «آگ» + ۳۰٪ اندازه).
    ورودی: font؛ خروجی: int.
    برمی‌گرداند: font.getbbox ('آگ')[3] + int (font.size * 0.3)
    """
    return font.getbbox("آگ")[3] + int(font.size * 0.3)


def _mid(font, y: float, h: float) -> float:
    """جای بالای متن تا وسطِ جعبه‌ای به ارتفاعِ h بنشیند (از روی خودِ حرف‌ها، نه ارتفاعِ خط: متن پایینِ دکمه می‌افتاد)."""
    box = font.getbbox("آگن۲")
    return y + (h - (box[1] + box[3])) / 2


def _wrap(draw, text: str, font, max_w: int, max_lines: int) -> list[str]:
    """متن را به حداکثرِ max_lines خط با پهنای max_w می‌شکند (با حذفِ دنبالهٔ اضافه).
    ورودی: draw، text: str، font، max_w: int، max_lines: int؛ خروجی: list[str].
    فراخوانی‌ها: _width.
    """
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if not cur or _width(draw, trial, font) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip("،.") + "…"
        return lines
    return _even(draw, words, font, max_w) if len(lines) == 2 else lines


def _even(draw, words: list[str], font, max_w: int) -> list[str]:
    """دو خطِ هم‌اندازه که خطِ اول روی واژهٔ ناتمام («با»، «+»، «برنامهٔ») تمام نشود. ورودی: قلم، واژه‌ها، فونت، پهنا؛ خروجی: دو خط.

    پوسترِ جلسهٔ ۱۸ چغر «برنامهٔ ورزشی + غذایی با هوش | مصنوعی» بود؛ یک واژهٔ تنها در خطِ دوم."""
    from apps.thumbs.phrases import dangling

    best = None
    for i in range(1, len(words)):
        first, second = " ".join(words[:i]), " ".join(words[i:])
        a, b = _width(draw, first, font), _width(draw, second, font)
        if max(a, b) > max_w:
            continue
        cost = abs(a - b) + (0.6 * max_w if dangling(words[i - 1]) else 0) + (0.05 * max_w if b > a else 0)
        if best is None or cost < best[0]:
            best = (cost, [first, second])
    return best[1] if best else [" ".join(words)]


def _text_center(draw, y, text, font, fill, W, shadow=None):
    """متن را وسطِ پوستر در ارتفاعِ y می‌کشد (با سایهٔ اختیاری).
    ورودی: draw، y، text، font، fill، W، shadow = None؛ خروجی: مقدارِ tw.
    فراخوانی‌ها: _shape، draw.textlength، draw.text، _kw.
    """
    shaped = _shape(text)
    tw = draw.textlength(shaped, font=font, **_kw())
    x = (W - tw) / 2
    if shadow:
        off = max(1, font.size // 22)
        draw.text((x + off, y + off), shaped, font=font, fill=shadow, **_kw())
    draw.text((x, y), shaped, font=font, fill=fill, **_kw())
    return tw


def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    """تصویر را بدونِ کشیدگی کامل می‌پوشاند و به اندازهٔ w×h می‌بُرد.
    ورودی: img: Image.Image، w: int، h: int؛ خروجی: Image.Image.
    برمی‌گرداند: ImageOps.fit (img, (w, h), Image.Resampling.LANCZOS)
    """
    return ImageOps.fit(img, (w, h), Image.Resampling.LANCZOS)


def _rounded_mask(size, radius) -> Image.Image:
    """ماسکِ مستطیلِ گوشه‌گرد (L) با شعاعِ radius.
    ورودی: size، radius؛ خروجی: Image.Image.
    """
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return m


def _drop_shadow(canvas: Image.Image, box, radius, blur, alpha):
    """سایهٔ نرمِ تصویرِ شفاف را می‌سازد و روی بوم می‌گذارد.
    ورودی: canvas: Image.Image، box، radius، blur، alpha.
    """
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(box, radius=radius, fill=(0, 0, 0, alpha))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))


def _trim_alpha(img: Image.Image) -> Image.Image:
    """حاشیهٔ شفافِ تصویر را می‌بُرد.
    ورودی: img: Image.Image؛ خروجی: Image.Image.
    فراخوانی‌ها: getbbox، img.crop، point، img.getchannel.
    """
    if img.mode != "RGBA":
        return img
    bbox = img.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    return img.crop(bbox) if bbox else img


def grade(img: Image.Image) -> Image.Image:
    """اصلاحِ ملایمِ نور و رنگ (همان کاری که در ویدیو با eq انجام می‌شود)."""
    from apps.photoedit import ops

    rgb = img.convert("RGB")
    try:
        f = ops.measure(rgb)
        p50 = f["p50"]
    except Exception:  # noqa: BLE001
        p50 = 128
    if p50 < 105:
        rgb = ImageEnhance.Brightness(rgb).enhance(min(1.35, 1 + (105 - p50) / 220))
    elif p50 > 205:
        rgb = ImageEnhance.Brightness(rgb).enhance(0.95)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.05)
    return ImageEnhance.Color(rgb).enhance(1.08)


def compose(photo: Image.Image, *, size: tuple, template: str, texts: dict, cutout: Image.Image | None = None,
            logo: Image.Image | None = None, brand: tuple = DEFAULT_BRAND, store_name: str = "",
            show_cta: bool = True) -> Image.Image:
    """پوستر را می‌سازد: عکس، قالب، متن‌ها، برشِ محصول و لوگو را روی بومِ size ترکیب می‌کند.
    ورودی: photo: Image.Image، size: tuple، template: str، texts: dict، cutout: Image.Image |
    None = None، logo: Image.Image | None = None، brand: tuple = DEFAULT_BRAND، …؛ خروجی:
    Image.Image.
    فراخوانی‌ها: grade، ImageDraw.Draw، _font، chip_rows، text_block_h، canvas.convert.
    """
    W, H = size
    template = template if template in TEMPLATES else "clean"
    pad = int(W * 0.06)
    photo = grade(photo)
    dark = template == "bold"
    ink = (255, 255, 255) if dark else (28, 24, 40)
    sub_ink = (235, 235, 245) if dark else (70, 64, 90)

    # ── زمینه
    if template == "minimal":
        canvas = Image.new("RGBA", (W, H), (248, 247, 250, 255))
    elif cutout is not None:
        top = _mix(brand, (0, 0, 0), 0.55) if dark else _mix(brand, (255, 255, 255), 0.82)
        bottom = _mix(brand, (0, 0, 0), 0.8) if dark else (255, 255, 255)
        grad = Image.new("RGB", (1, 256))
        for y in range(256):
            grad.putpixel((0, y), _mix(top, bottom, y / 255))
        canvas = grad.resize((W, H), Image.Resampling.BICUBIC).convert("RGBA")
    else:
        bg = _cover(photo, W // 4, H // 4).filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.Resampling.BICUBIC)
        canvas = bg.convert("RGBA")
        tint = (*_mix(brand, (0, 0, 0), 0.7), 170) if dark else (*_mix(brand, (255, 255, 255), 0.88), 190)
        canvas.alpha_composite(Image.new("RGBA", (W, H), tint))
    draw = ImageDraw.Draw(canvas)

    # ── سربرگ: لوگو یا نامِ فروشگاه
    header = lw = 0
    if logo is not None:
        lg = logo.convert("RGBA")
        lw = int(W * 0.17)
        lh = max(1, int(lg.height * lw / max(1, lg.width)))
        if lh > H * 0.08:
            lh = int(H * 0.08)
            lw = max(1, int(lg.width * lh / max(1, lg.height)))
        lg = lg.resize((lw, lh), Image.Resampling.LANCZOS)
        canvas.alpha_composite(lg, (W - pad - lw, pad))
        header = lh + int(pad * 0.5)
    elif store_name:
        f = _font(int(W * 0.032), True)
        _text_center(draw, pad * 0.7, store_name, f, sub_ink, W)
        header = _line_h(f) + int(pad * 0.4)

    # ── اندازهٔ بلوکِ متن
    square = W == H
    title_f = _font(int(W * (0.062 if square else 0.07)), True)
    feat_f = _font(int(W * (0.032 if square else 0.036)), False)
    price_f = _font(int(W * (0.055 if square else 0.062)), True)
    cta_f = _font(int(W * (0.04 if square else 0.044)), True)
    gap = int(H * 0.018)
    title = (texts.get("title") or "").strip()
    title_lines = _wrap(draw, title, title_f, W - 2 * pad, 2) if title else []
    features = [spoken_fact(f) for f in (texts.get("features") or []) if str(f).strip()][:3]
    price = (texts.get("price") or "").strip()
    old_price = (texts.get("old_price") or "").strip()
    cta = (texts.get("cta") or "").strip() if show_cta else ""
    contact = (texts.get("contact") or "").strip() if show_cta else ""        # پوستری که دست‌به‌دست می‌شود باید بگوید مالِ کجاست
    contact_f = _font(int(W * (0.03 if square else 0.034)), True)
    contact_h = _line_h(contact_f) if contact else 0

    def chip_rows(feats):
        """چیپ‌های ویژگی را در ردیف‌هایی که در عرض جا شوند می‌چیند.
        ورودی: feats.
        فراخوانی‌ها: _width.
        """
        rows, cur, cur_w = [], [], 0
        cpad = int(feat_f.size * 0.7)
        for ft in feats:
            ft = ft[:34]
            w = int(_width(draw, ft, feat_f)) + 2 * cpad
            if cur and cur_w + w + cpad > W - 2 * pad:
                rows.append(cur)
                cur, cur_w = [], 0
            cur.append((ft, w))
            cur_w += w + cpad
        if cur:
            rows.append(cur)
        return rows[:2]

    rows = chip_rows(features)
    chip_h = _line_h(feat_f) + int(feat_f.size * 0.5)
    price_h = (_line_h(price_f) + int(price_f.size * 0.5)) if price else 0
    cta_h = (_line_h(cta_f) + int(cta_f.size * 0.9)) if cta else 0
    price_w = int(_width(draw, price, price_f)) + int(price_f.size * 1.2) if price else 0
    cta_w = int(_width(draw, cta, cta_f)) + int(cta_f.size * 2.2) if cta else 0
    # در کادرِ مربع قیمت و دکمه کنارِ هم می‌نشینند تا جای عکس تنگ نشود (پوسترِ ۲۳ چغر: عکس یک‌چهارمِ کادر بود)
    beside = bool(square and price and cta and not old_price and price_w + cta_w + 2 * gap <= W - 2 * pad)

    def text_block_h(rows_):
        """ارتفاعِ کلِ بلوکِ متن (تیتر، زیرتیتر، چیپ‌ها).
        ورودی: rows_؛ خروجی: مقدارِ h.
        فراخوانی‌ها: _line_h.
        """
        h = len(title_lines) * _line_h(title_f)
        if rows_:
            h += gap + len(rows_) * (chip_h + int(gap * 0.5))
        if price:
            h += gap + price_h + (int(_line_h(feat_f) * 0.9) if old_price else 0)
        if cta:
            h += max(0, cta_h - price_h) if beside else gap + cta_h
        return h + (contact_h + int(gap * 0.6) if contact else 0)

    text_h = text_block_h(rows)
    area_top = pad + header
    area_bottom = H - pad - text_h - gap
    if area_bottom - area_top < H * 0.32 and rows:
        rows = rows[:1] if len(rows) > 1 else []
        text_h = text_block_h(rows)
        area_bottom = H - pad - text_h - gap
    area = (pad, area_top, W - pad, max(area_top + int(H * 0.25), area_bottom))

    # ── محصول
    cut = _trim_alpha(cutout.convert("RGBA")) if cutout is not None else None
    if logo is not None:
        area = _roomier(area, (pad + lw + 2 * gap, int(pad * 0.8), W - pad - lw - 2 * gap, area[3]), (cut or photo).size)
    aw, ah = area[2] - area[0], area[3] - area[1]
    if cut is not None:
        scale = min(aw * 0.92 / cut.width, ah * 0.9 / cut.height)
        cw, ch = max(1, int(cut.width * scale)), max(1, int(cut.height * scale))
        cut = cut.resize((cw, ch), Image.Resampling.LANCZOS)
        cx, cy = area[0] + (aw - cw) // 2, area[1] + (ah - ch) // 2
        if dark:                                       # کالای مشکی روی زمینهٔ تیره گم می‌شد: هالهٔ نورِ پشتِ کالا
            glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            r = int(max(cw, ch) * 0.5)
            ImageDraw.Draw(glow).ellipse([cx + cw // 2 - r, cy + ch // 2 - r, cx + cw // 2 + r, cy + ch // 2 + r], fill=(255, 255, 255, 62))
            canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(max(20, r // 3))))
        shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        foot = cut.getchannel("A").crop((0, int(ch * 0.93), cw, ch)).point(lambda v: 255 if v > 100 else 0).getbbox() or (0, 0, cw, 1)
        mid, sw = cx + (foot[0] + foot[2]) // 2, int(max(foot[2] - foot[0], cw * 0.12) * 1.25)      # زیرِ پای خودِ کالا، نه وسطِ جعبه‌اش
        ImageDraw.Draw(shadow).ellipse([mid - sw // 2, cy + ch - int(ch * 0.035), mid + sw // 2,
                                        cy + ch + int(ch * 0.03)], fill=(0, 0, 0, 130))
        canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(max(4, sw // 22))))
        canvas.alpha_composite(cut, (cx, cy))
    else:
        scale = min(aw / photo.width, ah / photo.height)              # عکسِ کوچک هم تا اندازهٔ جا بزرگ می‌شود
        ph = photo.resize((max(1, int(photo.width * scale)), max(1, int(photo.height * scale))), Image.Resampling.LANCZOS)
        radius = int(W * 0.035)
        px, py = area[0] + (aw - ph.width) // 2, area[1] + (ah - ph.height) // 2
        _drop_shadow(canvas, [px, py + int(W * 0.01), px + ph.width, py + ph.height + int(W * 0.01)], radius,
                     int(W * 0.02), 120 if not dark else 170)
        if template == "clean":
            border = int(W * 0.012)
            frame = Image.new("RGBA", (ph.width + 2 * border, ph.height + 2 * border), (255, 255, 255, 255))
            canvas.paste(frame, (px - border, py - border), _rounded_mask(frame.size, radius + border))
        canvas.paste(ph.convert("RGBA"), (px, py), _rounded_mask(ph.size, radius))
    draw = ImageDraw.Draw(canvas)

    # ── متن‌ها
    y = area[3] + gap
    shadow = (0, 0, 0, 120) if dark else None
    for line in title_lines:
        _text_center(draw, y, line, title_f, ink, W, shadow)
        y += _line_h(title_f)
    if rows:
        y += gap
        cpad = int(feat_f.size * 0.7)
        for row in rows:
            total = sum(w for _t, w in row) + cpad * (len(row) - 1)
            x = (W + total) / 2          # راست‌به‌چپ: اولین ویژگی سمتِ راست
            for ft, w in row:
                x0 = x - w
                # رنگِ توپُر: ImageDraw شفافیت را نمی‌آمیزد، جایگزین می‌کند؛ ویژگی‌ها سفید روی سفید و نادیدنی می‌شدند
                fill = _mix(_mix(brand, (0, 0, 0), 0.6), (255, 255, 255), 0.18) if dark else _mix(brand, (255, 255, 255), 0.85)
                draw.rounded_rectangle([x0, y, x, y + chip_h], radius=chip_h // 2, fill=fill)
                shaped = _shape(ft)
                tw = draw.textlength(shaped, font=feat_f, **_kw())
                draw.text((x0 + (w - tw) / 2, _mid(feat_f, y, chip_h)), shaped,
                          font=feat_f, fill=ink if dark else _mix(brand, (0, 0, 0), 0.45), **_kw())
                x = x0 - cpad
            y += chip_h + int(gap * 0.5)
    if price:
        y += gap
        if old_price:
            f = _font(int(feat_f.size * 0.9), False)
            tw = _text_center(draw, y, old_price, f, sub_ink, W)
            mid = y + _line_h(f) * 0.45
            draw.line([((W - tw) / 2, mid), ((W + tw) / 2, mid)], fill=(220, 38, 38), width=max(2, f.size // 12))
            y += int(_line_h(feat_f) * 0.9)
        badge = (255, 211, 77) if dark else brand
        pc, ph_ = (W + cta_w + 2 * gap) / 2 if beside else W / 2, max(price_h, cta_h) if beside else price_h      # کنارِ هم: قیمت سمتِ راست
        draw.rounded_rectangle([pc - price_w / 2, y, pc + price_w / 2, y + ph_], radius=ph_ // 3, fill=badge)
        _text_center(draw, _mid(price_f, y, ph_), price, price_f, (30, 24, 10) if dark else _on(badge), 2 * pc)
        y += 0 if beside else price_h
    if cta:
        if beside:
            cta_h = max(price_h, cta_h)
        else:
            y = max(y + gap, H - pad - cta_h - (contact_h + int(gap * 0.6) if contact else 0))
        cc, cw = (W - price_w - 2 * gap) / 2 if beside else W / 2, cta_w
        if template == "minimal":
            draw.rounded_rectangle([cc - cw / 2, y, cc + cw / 2, y + cta_h], radius=cta_h // 2,
                                   outline=brand, width=max(3, W // 300))
            color = _ink_on_white(brand)
        else:
            fill = (255, 255, 255) if dark else _mix(brand, (0, 0, 0), 0.25)
            draw.rounded_rectangle([cc - cw / 2, y, cc + cw / 2, y + cta_h], radius=cta_h // 2, fill=fill)
            color = (28, 24, 40) if dark else _on(fill)
        _text_center(draw, _mid(cta_f, y, cta_h), cta, cta_f, color, 2 * cc)
        y += cta_h
    if contact:
        _text_center(draw, y + int(gap * 0.6), contact, contact_f, ink if dark else _mix(brand, (0, 0, 0), 0.35), W)
    return canvas.convert("RGB")


def compose_any(photo: Image.Image, *, size: tuple, **kw) -> Image.Image:
    """همان `compose`، برای هر قابی. طرحِ پوستر عمودی و مربع است و اندازهٔ نوشته‌ها از پهنا می‌آید؛ در قابِ افقی دکمهٔ «سفارش» و راهِ تماس
    از پایین بیرون می‌زد (۱۴۰۵/۱۰/۰۷). پس در قابِ افقی همان مربع وسط می‌نشیند و کناره‌ها ادامهٔ نرمِ لبه‌های خودش است.

    ورودی: همان ورودی‌های `compose`؛ خروجی: تصویرِ RGB به اندازهٔ size. صدا می‌زنند: render.py (کارتِ پایانی)، services/video/endcard.py."""
    w, h = size
    if w <= h:
        return compose(photo, size=size, **kw).convert("RGB")
    card = compose(photo, size=(h, h), **kw).convert("RGB")
    strip, half = max(2, h // 24), (w + 1) // 2
    wide = Image.new("RGB", (w, h))
    wide.paste(card.crop((0, 0, strip, h)).resize((half, h)), (0, 0))
    wide.paste(card.crop((h - strip, 0, h, h)).resize((w - half, h)), (half, 0))
    wide = wide.filter(ImageFilter.GaussianBlur(h // 16))
    soft = h // 10
    edge = Image.new("L", (h, 1), 255)
    for x in range(soft):
        for at in (x, h - 1 - x):
            edge.putpixel((at, 0), 255 * x // soft)
    wide.paste(card, ((w - h) // 2, 0), edge.resize((h, h)))
    return wide


def _roomier(under: tuple, beside: tuple, size: tuple) -> tuple:
    """از دو جا (زیرِ لوگو، یا وسط و کنارِ لوگو) آن که عکس در آن بزرگ‌تر می‌شود. ورودی: دو کادر، اندازهٔ عکس؛ خروجی: کادر.

    عکسِ مربع و عمودی کنارِ لوگو جا می‌شود و نوارِ خالیِ بالای پوستر را می‌گیرد؛ عکسِ پهن زیرِ لوگو می‌ماند."""
    def fits(box):
        return min((box[2] - box[0]) / max(1, size[0]), (box[3] - box[1]) / max(1, size[1]))

    return beside if fits(beside) > fits(under) else under


def contact_line(store) -> str:
    """نشانیِ کوتاهِ فروشگاه برای پوستر: سایت، وگرنه تلفن. ورودی: فروشگاه؛ خروجی: متن یا ""."""
    from apps.common.contacts import _host, own_contacts

    own = own_contacts(store)
    return _host(str(own.get("site") or "")) or str(own.get("phone") or "")


# ───────────────────────────── حذفِ پس‌زمینه با سرورِ پردازش

def _ready_cut(take) -> tuple[Image.Image, str] | None:
    """نسخهٔ بی‌پس‌زمینهٔ ذخیره‌شدهٔ برداشت با یادداشتش؛ نبود ⇒ None. ورودی: برداشت؛ خروجی: (RGBA، متن) یا None."""
    from . import media

    checks = take.checks or {}
    rel = checks.get("cutout")
    if not rel or not media.abs_path(rel).is_file():
        return None
    note = "عکس خودش بی‌پس‌زمینه بود." if checks.get("cutout_by") == "upload" else "پس‌زمینه با سرورِ پردازش حذف شده بود (همان نسخه)."
    return Image.open(media.abs_path(rel)).convert("RGBA"), note


def request_cutout(session, take, user, progress=lambda message: None) -> tuple[Image.Image | None, str]:
    """(عکسِ بی‌پس‌زمینه یا None، یادداشت). نسخهٔ آماده (عکسِ شفافِ خودِ کاربر یا نتیجهٔ قبلی) بی‌درنگ برمی‌گردد؛ وگرنه اگر سرورِ پردازش روشن است تا
    ``CUTOUT_WAIT_S`` برای نوبت صبر می‌کند. هم‌زمان برای یک برداشت فقط یک کار به صف می‌رود؛ خروجیِ دوم منتظرِ همان می‌ماند.

    ورودی: جلسه، برداشت، کاربر، progress (پیامِ نوبت برای صفحه)؛ خروجی: (تصویر یا None، یادداشتِ فارسی)."""
    if (ready := _ready_cut(take)) is not None:
        return ready
    deadline = time.monotonic() + CUTOUT_WAIT_S
    with _cut_guard:
        lock = _cut_locks.setdefault(take.pk, threading.Lock())
    if not lock.acquire(timeout=CUTOUT_WAIT_S):
        return None, "سرورِ پردازش دیر جواب داد ⇐ زمینهٔ محو (نسخهٔ بی‌پس‌زمینه بعداً در ادیتورِ عکس هست)."
    try:
        take.refresh_from_db()
        return _ready_cut(take) or _new_cutout(session, take, user, progress, deadline)
    finally:
        lock.release()
        with _cut_guard:
            if not lock.locked():
                _cut_locks.pop(take.pk, None)


def _new_cutout(session, take, user, progress, deadline: float) -> tuple[Image.Image | None, str]:
    """کارِ «حذفِ پس‌زمینه» را به سرورِ پردازش می‌دهد و تا ``deadline`` منتظرِ نتیجه می‌ماند (نتیجه کنارِ برداشت ذخیره می‌شود).

    ورودی: جلسه، برداشت، کاربر، progress، deadline (time.monotonic)؛ خروجی: مثلِ ``request_cutout``."""
    from django.core.files import File

    from apps.photoedit import services as ps
    from apps.photoedit.models import PhotoEdit
    from apps.photoedit.tasks import start_edit_task

    from . import media
    from .services import cutout_rel

    try:
        if not ps.node_status()["online"]:
            return None, "سرورِ پردازش (GPU) خاموش است ⇐ به جای حذفِ پس‌زمینه، زمینهٔ محو و رنگی."
        with open(media.abs_path(take.file), "rb") as fh:
            asset = ps.add_upload(session.store, user, File(fh, name=f"shoot_{session.pk}_{take.shot}.jpg"),
                                  title=f"فیلم‌برداری: {session.product.name}")
        edit = ps.create_edits(session.store, user, [asset.pk], "custom", [
            {"tool": "kit_background", "params": {"method": "auto", "bg": "transparent", "shadow": 0,
                                                  "cleanup": -1}}])[0]
        try:
            start_edit_task.delay(edit.pk)
        except Exception:  # noqa: BLE001 — بی‌بروکر
            start_edit_task(edit.pk)
        started = time.monotonic()
        while time.monotonic() < deadline:
            waited = int((time.monotonic() - started) // 60)
            progress("حذفِ پس‌زمینه روی سرورِ پردازش" + (f"؛ در نوبت ({waited} دقیقه)".translate(_FA_DIGITS) if waited else ""))
            edit.refresh_from_db()
            if edit.state == PhotoEdit.State.NODE:
                ps.refresh(edit)
                edit.refresh_from_db()
                if edit.state == PhotoEdit.State.SERVER:
                    ps.run_server_stage(edit)
                    edit.refresh_from_db()
            if edit.state == PhotoEdit.State.READY:
                img = Image.open(ps.abs_path(edit.files["result"]))
                img.load()
                if img.mode != "RGBA":
                    return None, "سرورِ پردازش پس‌زمینهٔ شفاف برنگرداند ⇐ زمینهٔ محو."
                rel = cutout_rel(session, take)
                media.abs_path(rel).parent.mkdir(parents=True, exist_ok=True)
                img.save(media.abs_path(rel))
                take.checks = dict(take.checks or {}) | {"cutout": rel}
                take.save(update_fields=["checks", "updated_at"])
                return img.convert("RGBA"), "پس‌زمینه روی سرورِ پردازش (GPU) حذف شد."
            if edit.state in (PhotoEdit.State.FAILED, PhotoEdit.State.CANCELLED):
                return None, "حذفِ پس‌زمینه روی سرورِ پردازش ناموفق بود ⇐ زمینهٔ محو."
            time.sleep(CUTOUT_POLL_S)
        return None, "سرورِ پردازش دیر جواب داد ⇐ زمینهٔ محو (نسخهٔ بی‌پس‌زمینه بعداً در ادیتورِ عکس هست)."
    except Exception as exc:  # noqa: BLE001
        logger.exception("shoot: cutout for take %s failed", take.pk)
        return None, f"حذفِ پس‌زمینه انجام نشد ({str(exc)[:120]}) ⇐ زمینهٔ محو."


def store_logo(store) -> Image.Image | None:
    """لوگوی فروشگاه (Pillow)؛ نبود یا خراب ⇒ None.
    ورودی: store؛ خروجی: Image.Image | None.
    فراخوانی‌ها: img.load.
    """
    logo = getattr(store, "logo", None)
    if not logo:
        return None
    try:
        path = Path(logo.path)
        if path.is_file():
            img = Image.open(path)
            img.load()
            return img
    except Exception:  # noqa: BLE001
        return None
    return None
