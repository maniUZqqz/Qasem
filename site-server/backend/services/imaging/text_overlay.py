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


def _black_font() -> str:
    """فونتِ تیترِ پوستر: «استعداد»ِ خیلی‌ضخیم (کنارِ ادیتورِ عکس)؛ نبود ⇒ وزیرمتنِ ضخیم."""
    return _find_font([os.getenv("POSTER_FONT_PATH", ""), str(FONTS_DIR.parents[2] / "apps" / "photoedit" / "fonts" / "Estedad-ExtraBold.ttf"),
                       *FONT_CANDIDATES_BOLD])


def _rgb(accent: str) -> tuple[int, int, int]:
    """رنگِ برند از hex؛ نامعتبر یا خالی ⇒ بنفشِ پیش‌فرض."""
    return badge_colors(accent)[0][:3]


def _luminance(rgb) -> float:
    """روشناییِ نسبیِ رنگ (WCAG)."""
    lin = [(v / 255 / 12.92) if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def poster_tones(accent: str = "") -> tuple[tuple, tuple]:
    """(زمینهٔ تیرهٔ پایینِ پوستر، رنگِ روشنِ برند که رویش خواناست). زمینه همان رنگِ برند است که تقریباً سیاه شده؛ رنگِ برند تا رسیدن به تضادِ ۵ روشن می‌شود."""
    base = _rgb(accent)
    ink = tuple(round(v * 0.13 + 6) for v in base)
    tone, k = base, 0.0
    while (_luminance(tone) + 0.05) / (_luminance(ink) + 0.05) < 5.0 and k < 1:
        k += 0.08
        tone = tuple(round(v + (255 - v) * min(k, 1)) for v in base)
    return ink, tone


def _lines_px(draw, text: str, font, max_width: int, limit: int = 2) -> list[str] | None:
    """شکستنِ متن به کمترین تعداد خط (تا `limit`) که هر خط در `max_width` جا شود، با خط‌های هم‌اندازه؛ جا نشد ⇒ None."""
    width = lambda s: draw.textlength(shape_rtl(s), font=font, **_draw_kwargs())  # noqa: E731
    words = text.split()
    if width(text) <= max_width:
        return [text]
    if limit < 2 or len(words) < 2:
        return None
    cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    best = min(cuts, key=lambda c: max(width(c[0]), width(c[1])))
    return list(best) if max(width(best[0]), width(best[1])) <= max_width else None


def _fit_lines(draw, text: str, font_path: str, max_width: int, big: int, small: int) -> tuple[list[str], ImageFont.FreeTypeFont]:
    """بزرگ‌ترین اندازهٔ فونت که متن در دو خط جا شود. ورودی: متن، فونت، پهنا، بیشترین و کمترین اندازه؛ خروجی: (خط‌ها، فونت)."""
    for size in range(big, small - 1, -2):
        font = ImageFont.truetype(font_path, size)
        lines = _lines_px(draw, text, font, max_width)
        if lines:
            return lines, font
    font = ImageFont.truetype(font_path, small)
    return balanced_lines(text, max(8, int(max_width / (small * 0.5)))), font


def _logo_tile(logo, side: int) -> Image.Image | None:
    """کاشیِ سفیدِ گوشه‌گرد با لوگوی فروشگاه در میانش. ورودی: تصویر یا مسیرِ لوگو، ضلع؛ خروجی: RGBA یا None (لوگو خراب است)."""
    try:
        mark = (logo if isinstance(logo, Image.Image) else Image.open(logo)).convert("RGBA")
    except Exception as exc:  # noqa: BLE001 — لوگوی خراب نباید پوستر را بخواباند
        logger.warning("poster: logo unreadable: %s", exc)
        return None
    box = mark.getchannel("A").getbbox()
    mark = mark.crop(box) if box else mark
    k = 4
    tile = Image.new("RGBA", (side * k, side * k), (0, 0, 0, 0))
    ImageDraw.Draw(tile).rounded_rectangle([0, 0, side * k - 1, side * k - 1], radius=round(side * k * 0.24), fill=(255, 255, 255, 255))
    tile = tile.resize((side, side), Image.Resampling.LANCZOS)
    room = round(side * 0.80)
    mark.thumbnail((room, room), Image.Resampling.LANCZOS)
    tile.alpha_composite(mark, ((side - mark.width) // 2, (side - mark.height) // 2))
    return tile


def add_poster_text(
    image_path,
    out_path,
    headline: str,
    subline: str = "",
    badge: str = "",
    accent: str = "",
    *,
    logo=None,
    shop: str = "",
    site: str = "",
    phone: str = "",
    min_width: int = 0,
):
    """
    نوشته و امضای پوستر را روی تصویر می‌کشد و در out_path ذخیره می‌کند؛ عدد/کد با shape_rtl یک‌تکه می‌ماند.

    چیدمان (راست‌چین، از بالا به پایین): برچسبِ قیمت در گوشهٔ بالا؛ تیترِ درشت با خطِ رنگِ برند کنارش (خطِ دومِ تیتر به رنگِ برند)؛ زیرخط؛
    امضای فروشگاه: لوگو، نام و تلفن در راست و نشانیِ سایت در چپ. زمینهٔ نوشته رنگِ برند است که رو به تیره محو می‌شود.
    پوسترِ قبلی (تا ۴.۵۰) تیترِ ریز داشت و نه لوگو نه راهِ تماس: بیننده نمی‌فهمید مالِ کدام فروشگاه است (۱۴۰۵/۱۰/۰۵).

    ورودی: مسیرِ تصویر و خروجی، تیتر، زیرخط، قیمت، رنگِ برند (hex)، لوگو (مسیر یا تصویر)، نامِ فروشگاه، سایت، تلفن، کمترین پهنای خروجی
    (تصویرِ کوچک‌تر بزرگ می‌شود تا نوشته تیز بماند؛ ۰ ⇒ همان اندازه). خروجی: out_path. چیزی برای نوشتن نیست ⇒ OverlayError.
    """
    headline, subline, badge = ((x or "").strip() for x in (headline, subline, badge))
    if not (headline or subline or badge):
        raise OverlayError("Nothing to draw: empty headline/subline/badge.")

    bold, regular, black = _find_font(FONT_CANDIDATES_BOLD), _find_font(FONT_CANDIDATES_REGULAR), _black_font()
    with Image.open(image_path) as raw:
        image = raw.convert("RGBA")
    if image.width < min_width:
        image = image.resize((min_width, round(image.height * min_width / image.width)), Image.Resampling.LANCZOS)
    W, H = image.size
    draw = ImageDraw.Draw(image)
    margin = round(W * 0.065)
    ink, tone = poster_tones(accent)
    bar, gap = max(4, round(W * 0.011)), round(W * 0.028)
    text_right = W - margin - bar - gap
    room = text_right - margin

    # ── اندازه‌ها از پایین به بالا: امضا، زیرخط، تیتر
    signed = bool(logo or shop or site or phone)
    tile = round(W * 0.115) if signed else 0
    foot_top = H - margin - tile
    y = foot_top - (round(W * 0.055) if signed else 0)
    sub_lines, sub_font, sub_h = [], None, 0
    if subline:
        sub_lines, sub_font = _fit_lines(draw, subline, regular, room, max(16, round(W * 0.043)), max(14, round(W * 0.032)))
        sub_h = round(sub_font.size * 1.5)
        y -= sub_h * len(sub_lines)
    sub_top = y
    head_lines, head_font, head_h = [], None, 0
    if headline:
        head_lines, head_font = _fit_lines(draw, headline, black, room, round(W * 0.110), max(18, round(W * 0.062)))
        head_h = round(head_font.size * 1.3)
        y -= round(W * 0.018) + head_h * len(head_lines)
    head_top = y

    if headline or subline or signed:
        # زمینهٔ تیرهٔ رنگِ برند: از بالای تیتر نرم شروع می‌شود و زیرِ نوشته‌ها تقریباً یک‌دست است
        start, full = max(0, head_top - round(H * 0.11)), head_top + round(H * 0.045)
        column = Image.new("L", (1, H), 0)
        for row in range(start, H):
            t = min(1.0, (row - start) / max(1, full - start))
            column.putpixel((0, row), round(238 * t * t * (3 - 2 * t)))
        image.paste(Image.new("RGBA", (W, H), (*ink, 255)), (0, 0), column.resize((W, H)))
        draw = ImageDraw.Draw(image)

    kw = _draw_kwargs()
    for i, line in enumerate(head_lines):
        fill = (*tone, 255) if i and i == len(head_lines) - 1 else (255, 255, 255, 255)
        draw.text((text_right, head_top + i * head_h), shape_rtl(line), font=head_font, fill=fill, anchor="ra", **kw)
    for i, line in enumerate(sub_lines):
        draw.text((text_right, sub_top + i * sub_h), shape_rtl(line), font=sub_font, fill=(232, 236, 240, 255), anchor="ra", **kw)
    if head_lines:
        pad = round(head_font.size * 0.20)
        draw.rounded_rectangle([W - margin - bar, head_top + pad, W - margin, head_top + head_h * len(head_lines) - round(pad * 0.4)],
                               radius=bar // 2, fill=(*tone, 255))

    if signed:
        draw.line([(margin, foot_top - round(W * 0.026)), (W - margin, foot_top - round(W * 0.026))], fill=tuple(round(v + (255 - v) * 0.22) for v in ink),
                  width=max(1, round(W * 0.0018)))
        x, middle = W - margin, foot_top + tile / 2
        mark = _logo_tile(logo, tile) if logo else None
        if mark is not None:
            image.alpha_composite(mark, (x - tile, foot_top))
            x -= tile + round(W * 0.022)
        in_pill = site or phone                       # سایت در قاب می‌آید و تلفن زیرِ نام؛ بی‌سایت خودِ تلفن در قاب است
        under = phone if site else ""
        pill_w = 0
        if in_pill:
            ltr = {} if site else kw
            words = site if site else shape_rtl(phone)
            pill_font = _fit_font(draw, words, bold, round(W * 0.36), round(W * 0.036))
            pill_w, pill_h = round(draw.textlength(words, font=pill_font, **ltr) + W * 0.056), round(W * 0.072)
            top = round(middle - pill_h / 2)
            draw.rounded_rectangle([margin, top, margin + pill_w, top + pill_h], radius=pill_h // 2, fill=(*tone, 255))
            draw.text((margin + pill_w / 2, middle), words, font=pill_font, fill=(*ink, 255), anchor="mm", **ltr)
        name_room = x - margin - pill_w - round(W * 0.03)
        if shop:
            name_font = _fit_font(draw, shape_rtl(shop), bold, name_room, round(W * 0.046))
            draw.text((x, middle - (W * 0.022 if under else 0)), shape_rtl(shop), font=name_font, fill=(255, 255, 255, 255), anchor="rm", **kw)
        if under:
            draw.text((x, middle + (W * 0.030 if shop else 0)), shape_rtl(under), font=_fit_font(draw, shape_rtl(under), regular, name_room, round(W * 0.034)),
                      fill=(222, 228, 234, 255), anchor="rm", **kw)

    if badge:
        shaped = shape_rtl(badge)
        badge_font = _fit_font(draw, shaped, bold, int(W * 0.46), int(W * 0.052))
        pad_x, pad_y = int(W * 0.034), int(W * 0.020)
        text_w = draw.textlength(shaped, font=badge_font, **kw)
        top, bottom = (badge_font.getbbox("آگن۲")[k] for k in (1, 3))      # خودِ حرف‌ها، نه ارتفاعِ خط: متن به لبهٔ پایینِ برچسب می‌چسبید
        fill, letters = badge_colors(accent)
        x1, y0 = W - margin, margin
        x0, y1 = x1 - text_w - 2 * pad_x, y0 + bottom - top + 2 * pad_y
        draw.rounded_rectangle([x0, y0, x1, y1], radius=(y1 - y0) // 2, fill=fill[:3] + (255,))
        draw.text(((x0 + x1) / 2, y0 + pad_y - top), shaped, font=badge_font, fill=letters, anchor="ma", **kw)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(out_path, quality=93)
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
