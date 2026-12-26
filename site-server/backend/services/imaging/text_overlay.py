"""نوشتنِ متنِ فارسی روی پوسترهای تولیدشده (فاز ۹): مدل‌های انتشار نمی‌توانند خطِ فارسی را درست بسازند،
پس متن را با PIL (و در صورتِ وجودِ raqm راست‌به‌چپ) روی تصویر می‌گذاریم: `add_poster_text`،
`shape_rtl`، `format_price_fa`، `to_persian_digits`.

Persian text overlay for generated posters (Phase 9 / beter.md #4).

Diffusion models cannot render Persian script — they produce garbled
pseudo-Arabic. So FLUX generates a TEXT-FREE visual and this module draws the
real headline/price with Pillow, using the bundled Vazirmatn font and proper
RTL shaping (arabic_reshaper + python-bidi when Pillow lacks libraqm).
"""

import logging
import os
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

logger = logging.getLogger(__name__)

FONTS_DIR = Path(__file__).resolve().parent / "fonts"

# resolution order: env override → bundled Vazirmatn → common Windows fonts
FONT_CANDIDATES_BOLD = [
    os.getenv("POSTER_FONT_PATH", ""),
    str(FONTS_DIR / "Vazirmatn-Bold.ttf"),
    r"C:\Windows\Fonts\Vazirmatn-Bold.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
]
FONT_CANDIDATES_REGULAR = [
    os.getenv("POSTER_FONT_PATH", ""),
    str(FONTS_DIR / "Vazirmatn-Regular.ttf"),
    r"C:\Windows\Fonts\Vazirmatn-Regular.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
]

_HAS_RAQM = features.check("raqm")


class OverlayError(Exception):
    """خطای نوشتنِ متن روی تصویر (فونت/تصویر نامعتبر)."""

    pass


def _find_font(candidates) -> str:
    """اولین فونتِ موجود از فهرستِ مسیرها؛ نبودنِ همه ⇒ `OverlayError`."""
    for path in candidates:
        if path and Path(path).is_file():
            return path
    raise OverlayError("No Persian-capable TTF font found for the poster overlay.")


def shape_rtl(text: str) -> str:
    """متنِ فارسی را برای رسمِ Pillow آماده می‌کند.

    ورودی: text. خروجی: str. با libraqm هر قطعهٔ کد/عدد/تلفن/واحد — با رقمِ لاتین **یا فارسی/عربی** و جداکننده‌های «- / . : × x»، مثلِ
    «3552000-83532-0001»، «۰۹۱۹ ۹۱۲ ۲۵۱۷»، «۱ ۱/۲» و «۶٫۳ bar» — چپ‌به‌راست و جدا می‌شود (``apps.common.bidi.isolate_ltr``، ۱۲/۱۳)؛ بی‌libraqm متن با
    arabic_reshaper شکل می‌گیرد و با python-bidi چیده می‌شود (همان قطعه‌ها با نشانهٔ LRM چپ‌به‌راست می‌مانند و نشانه بعد برداشته می‌شود). بدونِ اثرِ جانبی."""
    from apps.common.bidi import isolate_ltr, strip_marks

    if _HAS_RAQM:
        # raqm شکل می‌دهد و می‌چیند؛ فقط قطعه‌های کد/عدد را چپ‌به‌راست و جدا می‌کنیم تا «3552000-83532-0001» و «۰۹۱۹ ۹۱۲ ۲۵۱۷» برعکس نشود
        return isolate_ltr(text)
    import arabic_reshaper
    from bidi.algorithm import get_display

    return strip_marks(get_display(arabic_reshaper.reshape(isolate_ltr(text, "lrm"))))


def _draw_kwargs():
    """آرگومان‌های رسم: جهتِ rtl و زبانِ fa اگر raqm در دسترس است، وگرنه خالی."""
    return {"direction": "rtl", "language": "fa"} if _HAS_RAQM else {}


def _fit_font(draw, text, font_path, max_width, start_size, min_size=18):
    """بزرگ‌ترین اندازهٔ فونت (از `start_size` تا `min_size`) که متن در `max_width` جا شود."""
    size = start_size
    while size > min_size:
        font = ImageFont.truetype(font_path, size)
        if draw.textlength(text, font=font, **_draw_kwargs()) <= max_width:
            return font
        size -= 2
    return ImageFont.truetype(font_path, min_size)


def balanced_lines(text: str, width: int, limit: int = 2) -> list[str]:
    """شکستنِ تیتر به خط‌های هم‌اندازه (یک واژهٔ تنها در خطِ دوم نمی‌ماند)؛ متنِ کوتاه یک خط، متنِ بلندتر از دو خط مثلِ قبل کوتاه می‌شود."""
    lines = textwrap.wrap(text, width=width)
    if len(lines) != 2 or limit < 2:
        return lines[:limit]
    words = text.split()
    cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    return list(min(cuts, key=lambda c: max(len(c[0]), len(c[1]))))


def badge_colors(accent: str = "") -> tuple[tuple, tuple]:
    """(رنگِ برچسب، رنگِ متنِ رویش) از رنگِ برندِ فروشگاه؛ نامعتبر یا خالی ⇒ بنفشِ پیش‌فرض. روی رنگِ روشن متن تیره است."""
    s = str(accent or "").strip().lstrip("#")
    try:
        rgb = tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) if len(s) == 6 else (124, 58, 237)
    except ValueError:
        rgb = (124, 58, 237)
    lin = [(v / 255 / 12.92) if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb]
    white_contrast = 1.05 / (0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] + 0.05)
    return (*rgb, 240), ((255, 255, 255, 255) if white_contrast >= 3.0 else (24, 24, 32, 255))


def add_poster_text(
    image_path,
    out_path,
    headline: str,
    subline: str = "",
    badge: str = "",
    accent: str = "",
):
    """
    متنِ فارسیِ پوستر (تیتر، زیرخط، نشان) را روی تصویر می‌کشد و در out_path ذخیره می‌کند؛ عدد/کد با shape_rtl یک‌تکه می‌ماند.

    Draw Persian poster text onto a generated image.

    headline — main line (product / campaign title), bottom-centered on a
    dark gradient band; subline — smaller line under it; badge — short text
    (e.g. price) in a pill at the top corner; accent — brand colour (hex) of that pill. Returns out_path.
    """
    headline = (headline or "").strip()
    subline = (subline or "").strip()
    badge = (badge or "").strip()
    if not (headline or subline or badge):
        raise OverlayError("Nothing to draw: empty headline/subline/badge.")

    bold = _find_font(FONT_CANDIDATES_BOLD)
    regular = _find_font(FONT_CANDIDATES_REGULAR)

    image = Image.open(image_path).convert("RGBA")
    width, height = image.size
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if headline or subline:
        # legibility gradient over the bottom band
        band_height = int(height * 0.30)
        for y in range(band_height):
            alpha = int(200 * (y / band_height) ** 1.5)
            draw.line(
                [(0, height - band_height + y), (width, height - band_height + y)],
                fill=(0, 0, 0, alpha),
            )

    max_text_width = int(width * 0.88)
    cursor_y = height - int(height * 0.04)  # bottom margin; we draw upwards

    if subline:
        sub_lines = textwrap.wrap(subline, width=48)[:2]
        sub_font = ImageFont.truetype(regular, max(int(width * 0.032), 16))
        for line in reversed(sub_lines):
            shaped = shape_rtl(line)
            line_h = sub_font.getbbox("آگ")[3] + 6
            cursor_y -= line_h
            draw.text(
                (width / 2, cursor_y),
                shaped,
                font=sub_font,
                fill=(235, 235, 235, 255),
                anchor="ma",
                **_draw_kwargs(),
            )
        cursor_y -= int(height * 0.012)

    if headline:
        head_lines = balanced_lines(headline, 26)
        for line in reversed(head_lines):
            shaped = shape_rtl(line)
            font = _fit_font(draw, shaped, bold, max_text_width, int(width * 0.075))
            line_h = font.getbbox("آگ")[3] + 8
            cursor_y -= line_h
            # slight shadow for pop
            draw.text(
                (width / 2 + 2, cursor_y + 2),
                shaped,
                font=font,
                fill=(0, 0, 0, 160),
                anchor="ma",
                **_draw_kwargs(),
            )
            draw.text(
                (width / 2, cursor_y),
                shaped,
                font=font,
                fill=(255, 255, 255, 255),
                anchor="ma",
                **_draw_kwargs(),
            )

    if badge:
        shaped = shape_rtl(badge)
        badge_font = _fit_font(draw, shaped, bold, int(width * 0.42), int(width * 0.045))
        pad_x, pad_y = int(width * 0.03), int(width * 0.017)
        text_w = draw.textlength(shaped, font=badge_font, **_draw_kwargs())
        top, bottom = (badge_font.getbbox("آگن۲")[k] for k in (1, 3))      # خودِ حرف‌ها، نه ارتفاعِ خط: متن به لبهٔ پایینِ برچسب می‌چسبید
        text_h = bottom - top
        # RTL layout → pill sits in the top-right corner
        fill, ink = badge_colors(accent)
        x1 = width - int(width * 0.04)
        x0 = x1 - text_w - 2 * pad_x
        y0 = int(height * 0.04)
        y1 = y0 + text_h + 2 * pad_y
        draw.rounded_rectangle(
            [x0, y0, x1, y1], radius=(y1 - y0) // 2, fill=fill
        )
        draw.text(
            ((x0 + x1) / 2, y0 + pad_y - top),
            shaped,
            font=badge_font,
            fill=ink,
            anchor="ma",
            **_draw_kwargs(),
        )

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    composed = Image.alpha_composite(image, overlay).convert("RGB")
    composed.save(out_path, quality=95)
    return out_path


# Persian digits and the Persian thousands separator. A poster that mixes
# "2,450,000" into Persian typography looks like a mock-up, not a product.
_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

CURRENCY_LABEL = {
    "IRT": "تومان",
    "TOMAN": "تومان",
    "IRR": "ریال",
}


def to_persian_digits(text: str) -> str:
    """`1,250,000` → `۱٬۲۵۰٬۰۰۰` (Persian digits + Persian thousands mark)."""
    return str(text).translate(_PERSIAN_DIGITS).replace(",", "٬")


def format_price_fa(amount, currency: str = "IRT") -> str:
    """قیمتِ آماده برای پوسترِ فارسی (رقمِ فارسی + واحد)، یا «» وقتی قیمتی نیست. A price ready to be drawn on a Persian poster, or "" when there is none."""
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return ""
    if value <= 0:
        return ""
    label = CURRENCY_LABEL.get(str(currency or "").upper(), str(currency or "").strip())
    grouped = to_persian_digits(f"{value:,.0f}")
    return f"{grouped} {label}".strip()
