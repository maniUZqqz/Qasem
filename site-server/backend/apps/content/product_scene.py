"""عکسِ تبلیغاتی با «خودِ محصول»: فقط صحنه و پس‌زمینه ساخته می‌شود، پیکسل‌های محصول دست نمی‌خورند.

مسئله (۱۴۰۵/۱۰/۰۵، فروشگاهِ واقعیِ آبیاری با ۴۸ عکسِ بی‌پس‌زمینه): عکسِ شفاف پیش از رفتن به مدل «RGB» می‌شد ⇒ زمینهٔ سیاه و لبهٔ دندانه‌دار؛
و چون کلِ عکس با img2img از نو کشیده می‌شد، شکلِ خودِ محصول هم عوض می‌شد (آبپاشی که فروشگاه ندارد). چنین عکسی قابلِ فروش نیست.

راه:
  1. `cutout`  محصولِ بریده: آلفای خودِ عکس؛ نبود ⇒ برشِ دقیق روی سرورِ پردازش (photo.matting)؛ نشد ⇒ برشِ سبکِ سایت، فقط اگر مطمئن است.
  2. FLUX فقط صحنهٔ خالی را می‌سازد (`stage_prompt`): سطحی جلوی دوربین و زمینهٔ محو، بی‌آن‌که نامی از محصول ببرد. (ساختنِ صحنه دورِ محصول با ماسک
     هم آزموده شد: مدل یک محصولِ دومِ خیالی پشتش می‌کشید و محصول روی هوا می‌ماند.)
  3. `prepare` جای محصول را در کادر پیدا می‌کند: پایه‌اش روی همان سطح.
  4. `finish`  سایهٔ نرم زیرِ محصول می‌افتد و پیکسل‌های واقعیِ محصول روی صحنه می‌نشیند (لبهٔ نرم، بی‌هالهٔ سفید).
کالای دراز و باریک (لوله، تیپ) روی میز یک خطِ نازک و معلق می‌شد (پوسترِ ۳۷). برایش صحنه «از بالا» است (`flat_prompt`) و محصول مورب روی سطح می‌خوابد (`lay`):
در نمای از بالا هر زاویه‌ای درست است و قاب پر می‌شود.

برشی در کار نیست (عکسِ صفحهٔ گوشی، کارتِ خدمات) ⇒ None و همان مسیرِ قدیمیِ `flux_img_edit`.
فراخوان: `apps.content.tasks.generate_image_task`. آزمون‌ها: `apps.content.tests_product_scene`.
"""
from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

#: جای محصول در کادر برای هر نوع: (بیشترین پهنا، بیشترین بلندی، خطِ کفِ محصول) نسبت به کادر. پوستر چهل‌وپنج درصدِ پایینش جای تیتر و امضاست.
BOXES = {"PRODUCT_SHOT": (0.74, 0.64, 0.83), "ENHANCED": (0.80, 0.72, 0.87), "POSTER": (0.84, 0.42, 0.55), "VIDEO": (0.60, 0.74, 0.88),
         "TALL": (0.80, 0.60, 0.755),              # قابِ ۹:۱۶: پایینِ ریلز و استوری زیرِ دکمه‌ها و کپشن می‌رود
         "TALL_VIDEO": (0.72, 0.54, 0.74)}         # همان، برای ویدیو: کمی کوچک‌تر تا دوربین جای نزدیک شدن داشته باشد؛ زیرنویس زیرِ کالا می‌آید
#: عکسِ کوچک بیش از این بزرگ نمی‌شود (تار می‌شد)؛ محصول کمی کوچک‌تر در کادر می‌نشیند
MAX_UPSCALE = 2.4
#: محصولِ دراز (لوله، رایزر): خطِ کف بالاتر می‌آید تا وسطِ کادر خالی نماند
LONG_RATIO = 2.6
#: از این درازتر: یک عدد در قاب نازک می‌ماند ⇒ دو عددِ موازی که هر کدام یک سرش را نشان می‌دهد و سرِ دیگرش از قاب بیرون می‌رود
VERY_LONG = 5.0
#: بخشی از کادر که کالای خوابیده در آن می‌نشیند: (حاشیهٔ چپ و راست، بالا، پایین)؛ پایینِ پوستر جای تیتر و امضاست
FLAT_AREA = {"POSTER": (0.06, 0.07, 0.55), "": (0.07, 0.10, 0.90)}
WORK_SIDE = 2000


@dataclass
class Prepared:
    """محصول در جای خودش: لایهٔ هم‌اندازهٔ کادر و جعبهٔ (چپ، بالا، پهنا، بلندی)."""

    layer: Image.Image
    box: tuple[int, int, int, int]
    flat: bool = False                                     # نمای «از بالا» (`lay`): سایه دورِ خودِ محصول است، نه زیرِ پایه


def has_alpha(im: Image.Image) -> bool:
    """آیا عکس پس‌زمینهٔ شفافِ واقعی دارد (۲ تا ۹۹٫۵ درصد شفاف)؟"""
    if im.mode not in ("RGBA", "LA", "PA") and "transparency" not in im.info:
        return False
    hist = im.convert("RGBA").getchannel("A").histogram()
    clear = sum(hist[:16]) / max(1, sum(hist))
    return 0.02 <= clear <= 0.995


def tidy(im: Image.Image) -> Image.Image | None:
    """محصولِ بریده را تمیز می‌کند: لکه‌های دور و حاشیهٔ خالی کنار می‌رود و رنگِ لبه از داخلِ محصول می‌آید (بی‌هالهٔ سفید).

    ورودی: RGBA. خروجی: RGBA ِ چسبیده به محصول، یا None (چیزی نمانده)."""
    im = im.convert("RGBA")
    if max(im.size) > WORK_SIDE:
        im.thumbnail((WORK_SIDE, WORK_SIDE), Image.Resampling.LANCZOS)
    a = im.getchannel("A").point(lambda v: 0 if v < 24 else v)
    box = a.getbbox()
    if not box or (box[2] - box[0]) < 24 or (box[3] - box[1]) < 24:
        return None
    im, a = im.crop(box), a.crop(box)
    rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
    al = np.asarray(a, dtype=np.float32) / 255.0
    solid = (al > 0.96).astype(np.float32)
    if solid.mean() < 0.01:
        return None
    # رنگِ پیکسل‌های نیمه‌شفاف از نزدیک‌ترین پیکسل‌های کاملاً مات (میانگینِ وزن‌دارِ محو)
    def blur(arr):
        """محوِ یک کانالِ اعشاری."""
        return np.asarray(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)

    weight = blur(solid * 255.0) / 255.0
    near = np.stack([blur(rgb[..., c] * solid) for c in range(3)], axis=-1) / np.maximum(weight, 0.02)[..., None]
    edge = ((al < 0.96) & (weight > 0.02))[..., None]
    rgb = np.where(edge, near, rgb)
    a = Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.6))
    out = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    out.putalpha(a)
    return out


def straight(cut: Image.Image | None) -> Image.Image | None:
    """کالای درازی که در عکس مورب افتاده (رایزر، لوله) افقی می‌شود تا مثلِ دیگر کالاهای دراز روی سطح بخوابد.

    بی این، کادرِ دورِ رایزرِ مورب «دراز» نبود و کالا اریب در هوای بالای میز می‌ماند (پوسترِ ۶۷ اباوان). ورودی/خروجی: RGBA ِ تمیز یا None."""
    if cut is None:
        return None
    small = cut.getchannel("A").copy()
    small.thumbnail((400, 400))
    ys, xs = np.nonzero(np.asarray(small) > 128)
    if len(xs) < 50:
        return cut
    cov = np.cov(np.stack([xs - xs.mean(), ys - ys.mean()]))
    values, vectors = np.linalg.eigh(cov)
    if values[1] <= 0 or math.sqrt(values[1] / max(values[0], 1e-6)) < LONG_RATIO * 1.5:
        return cut                                                         # کالای معمولی، هرچند کج
    angle = math.degrees(math.atan2(vectors[1, 1], vectors[0, 1]))         # محورِ دراز نسبت به افق (محورِ y رو به پایین)
    angle = (angle + 90) % 180 - 90
    if not 8 <= abs(angle) <= 80:
        return cut                                                         # همین حالا خوابیده یا ایستاده است
    turned = cut.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    box = turned.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    return turned.crop(box) if box else cut


#: پایینِ کارتِ سفیدِ نقشه در پوستر: بالاتر از جایی که سایهٔ زیرِ نوشته شروع می‌شود، وگرنه پایینِ کارت خاکستری دیده می‌شود (شیرِ توپی، ۱۰/۰۶)
CARD_FLOOR = 0.465


def _place(size: tuple[int, int], canvas: tuple[int, int], kind: str, *, card: bool = False) -> tuple[int, int, int, int]:
    """جا و اندازهٔ محصول در کادر. ورودی: اندازهٔ محصول، کادر، نوع، card (کارتِ نقشه است؟)؛ خروجی: (چپ، بالا، پهنا، بلندی)."""
    w, h = size
    W, H = canvas
    bw, bh, floor = BOXES.get(kind, BOXES["PRODUCT_SHOT"])
    k = min(W * bw / w, H * bh / h, MAX_UPSCALE)
    nw, nh = max(1, round(w * k)), max(1, round(h * k))
    if w / h > LONG_RATIO:
        floor = min(floor, (0.48 if kind == "POSTER" else 0.6) + nh / H / 2)
    if card and kind == "POSTER":
        floor = min(floor, CARD_FLOOR)
        k = min(1.0, H * (floor - 0.04) / nh)              # کارتِ بلند از بالای پوستر بیرون نزند
        nw, nh = round(nw * k), round(nh * k)
    return (W - nw) // 2, round(H * floor) - nh, nw, nh


def _foot(piece: Image.Image) -> tuple[int, int]:
    """چپ و راستِ بخشی از محصول که روی زمین می‌نشیند (۷٪ پایینِ آن). ورودی: لایهٔ محصول؛ خروجی: (چپ، راست)."""
    a = piece.getchannel("A")
    box = a.crop((0, int(a.height * 0.93), a.width, a.height)).point(lambda v: 255 if v > 90 else 0).getbbox()
    return (box[0], box[2]) if box else (0, a.width)


def prepare(cut: Image.Image, canvas: tuple[int, int], kind: str) -> Prepared:
    """محصولِ بریده را در جای درستِ کادر می‌گذارد. ورودی: RGBA ِ تمیز، اندازهٔ کادر، نوعِ تصویر؛ خروجی: Prepared."""
    x, y, nw, nh = _place(cut.size, canvas, kind, card=bool(cut.info.get("drawing")))
    piece = cut.resize((nw, nh), Image.Resampling.LANCZOS)
    if nw > cut.width:                                    # بزرگ شده: تیزیِ ازدست‌رفته برگردد (آلفا نه)
        alpha = piece.getchannel("A")
        piece = piece.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.6, percent=110, threshold=2)).convert("RGBA")
        piece.putalpha(alpha)
    layer = Image.new("RGBA", canvas, (0, 0, 0, 0))
    layer.paste(piece, (x, y))
    return Prepared(layer, (x, y, nw, nh))


def is_long(cut: Image.Image) -> bool:
    """آیا کالا دراز و خوابیده است (لوله، تیپ، نوار)؟ رایزرِ ایستاده نه: آن روی پایه‌اش می‌ایستد."""
    return cut.width / max(1, cut.height) > LONG_RATIO


def tone(cut: Image.Image) -> float:
    """روشناییِ میانهٔ خودِ کالا (۰ سیاه تا ۲۵۵ سفید). ورودی: محصولِ بریده؛ خروجی: عدد (بی‌پیکسل ⇒ ۱۲۸)."""
    lum = np.asarray(cut.convert("L"), dtype=np.float32)
    mask = np.asarray(cut.getchannel("A")) > 200
    return float(np.median(lum[mask])) if mask.any() else 128.0


def is_dark(cut: Image.Image) -> bool:
    """آیا خودِ کالا تیره است؟ (برای انتخابِ سطحِ روشن یا تیره؛ لولهٔ سیاه روی خاکِ تیره دیده نمی‌شود)"""
    return tone(cut) < 118


#: کالای تیره‌تر از این زمینهٔ روشن می‌خواهد و روشن‌تر از آن یکی زمینهٔ سایه‌دار
DARK_TONE, LIGHT_TONE = 90, 205
_DARK_WORD = re.compile(r"\b(?:(?:very|deep|matte|rich)\s+)?(?:dark(?:er|ened)?|black|charcoal|midnight|moody|dim(?:ly[- ]lit)?|low-key|shadowy|ebony|anthracite)\b", re.IGNORECASE)
_LIGHT_WORD = re.compile(r"\b(?:(?:pure|bright|crisp|clean)\s+)?(?:white|ivory|snowy|pale)\b", re.IGNORECASE)
#: زمینهٔ بارِ دوم، وقتی کالا در عکسِ اول گم شده بود
_SURE = {"dark": "Seamless light grey studio backdrop with a smooth pale floor, large softbox light from the left",
         "light": "Smooth slate-blue stone surface, a softly shaded blue-grey wall far behind, directional daylight from the left"}


def contrasting(scene: str, level: float) -> str:
    """صحنه‌ای که کالا در آن گم نمی‌شود: برای کالای تیره واژه‌های تیرهٔ صحنه روشن می‌شود و برعکس. ورودی: توصیفِ انگلیسی، روشناییِ کالا؛ خروجی: توصیف.

    آبپاشِ سیاهِ اباوان روی «dark grey concrete» دیده نمی‌شد (عکسِ ۵۵، ۱۴۰۵/۱۰/۰۶). کالای میان‌روشن ⇒ بی‌تغییر."""
    text = str(scene or "")
    if level < DARK_TONE:
        return ", ".join(x for x in (_DARK_WORD.sub("light", text).strip(" .,"), "bright airy light-toned backdrop") if x) if text.strip() else text
    if level > LIGHT_TONE:
        return ", ".join(x for x in (_LIGHT_WORD.sub("mid-grey", text).strip(" .,"), "softly shaded mid-tone backdrop") if x) if text.strip() else _SURE["light"]
    return text


def stands_out(scene: Image.Image, prep: Prepared, least: float = 24.0) -> bool:
    """آیا کالا از زمینهٔ دورش جدا دیده می‌شود؟ روشناییِ لبهٔ کالا با نوارِ باریکِ دورِ آن سنجیده می‌شود. ورودی: صحنهٔ خالی، محصولِ جاگذاری‌شده؛ خروجی: bool."""
    size = (256, max(1, round(256 * prep.layer.height / prep.layer.width)))
    small = prep.layer.resize(size, Image.Resampling.BILINEAR)
    solid = small.getchannel("A").point(lambda v: 255 if v > 150 else 0)
    ring = (np.asarray(solid.filter(ImageFilter.MaxFilter(13))) > 0) & (np.asarray(solid.filter(ImageFilter.MaxFilter(3))) == 0)
    edge = (np.asarray(solid) > 0) & (np.asarray(solid.filter(ImageFilter.MinFilter(9))) == 0)
    if not ring.any() or not edge.any():
        return True
    back = np.asarray(ImageOps.fit(scene.convert("RGB"), size, Image.Resampling.BILINEAR), dtype=np.float32)
    front = np.asarray(small.convert("RGB"), dtype=np.float32)
    return float(np.abs(np.median(back[ring], axis=0) - np.median(front[edge], axis=0)).max()) >= least     # رنگِ جدا هم کافی است (شیرِ آبی روی خاکستریِ هم‌روشنایی)


def lay(cut: Image.Image, canvas: tuple[int, int], kind: str) -> Prepared:
    """کالای دراز را مورب روی سطحِ نمای «از بالا» می‌خواباند. ورودی: RGBA ِ تمیز، کادر، نوع؛ خروجی: Prepared با `flat`.

    یک عدد وقتی قاب را پر می‌کند؛ درازتر از `VERY_LONG` ⇒ دو عددِ موازیِ درشت: یکی سرِ راستش پیداست و یکی سرِ چپش (اتصال‌ها مهم‌ترین بخشِ لوله‌اند)."""
    W, H = canvas
    side, top, bottom = FLAT_AREA.get(kind, FLAT_AREA[""])
    aw, ah = W * (1 - 2 * side), H * (bottom - top)
    ratio = cut.width / cut.height
    pair = ratio > VERY_LONG
    angle = 28.0 if pair else min(42.0, max(24.0, math.degrees(math.atan2(ah, aw)) * 0.9))
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    length = W * 1.30 / cos if pair else min(aw / (cos + sin / ratio), ah / (sin + cos / ratio))
    k = min(length / cut.width, MAX_UPSCALE)
    piece = cut.resize((max(1, round(cut.width * k)), max(1, round(cut.height * k))), Image.Resampling.LANCZOS)
    if k > 1:
        alpha = piece.getchannel("A")
        piece = piece.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.6, percent=110, threshold=2)).convert("RGBA")
        piece.putalpha(alpha)
    turned = piece.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    cx, cy = W / 2, H * (top + bottom) / 2
    spots = [(cx, cy)]
    if pair:
        half, thick = piece.width / 2, piece.height
        gap = max(thick * 0.8, ah * 0.15)                   # فاصلهٔ هر محور از خطِ وسط
        # از مرکز تا جایی که سرِ پیدا می‌ایستد: نه از پهلو بیرون برود، نه بالای کادر بریده شود
        reach = min(aw / 2 / cos * 0.96, (cy - H * 0.03 - cos * (gap + thick / 2)) / sin)
        along, across = (cos, -sin), (sin, cos)
        # بالاچپی سرِ راستش داخل است؛ پایین‌راستی سرِ چپش
        spots = [(cx + along[0] * (reach - half) * s - across[0] * gap * s, cy + along[1] * (reach - half) * s - across[1] * gap * s) for s in (1, -1)]
    layer = Image.new("RGBA", canvas, (0, 0, 0, 0))
    for x, y in spots:
        layer.alpha_composite(_shifted(turned, canvas, round(x - turned.width / 2), round(y - turned.height / 2)))
    x0, y0, x1, y1 = layer.getchannel("A").getbbox() or (0, 0, W, H)
    return Prepared(layer, (x0, y0, x1 - x0, y1 - y0), flat=True)


def _shifted(piece: Image.Image, canvas: tuple[int, int], x: int, y: int) -> Image.Image:
    """لایهٔ هم‌اندازهٔ کادر با تکه‌ای که از (x، y) شروع می‌شود؛ بخشِ بیرون از کادر بریده می‌شود (مختصاتِ منفی هم درست است)."""
    layer = Image.new("RGBA", canvas, (0, 0, 0, 0))
    layer.paste(piece, (x, y))
    return layer


def _flat_shadow(scene: Image.Image, prep: Prepared) -> Image.Image:
    """سایهٔ نمای «از بالا»: همان شکلِ محصول، کمی پایین‌تر و راست‌تر (نور از بالا چپ)؛ یک لایهٔ تیرهٔ چسبیده و یک لایهٔ محوِ پهن‌تر."""
    a = prep.layer.getchannel("A")
    W = scene.width
    dark = np.zeros((scene.height, W), dtype=np.float32)
    for shift, blur, power in ((W * 0.006, W / 260, 0.62), (W * 0.020, W / 60, 0.40)):
        soft = Image.new("L", scene.size, 0)
        soft.paste(a, (round(shift), round(shift * 1.15)))
        dark = np.maximum(dark, np.asarray(soft.filter(ImageFilter.GaussianBlur(max(2, blur))), dtype=np.float32) / 255.0 * power)
    return Image.fromarray((np.asarray(scene.convert("RGB"), dtype=np.float32) * (1 - dark[..., None])).astype(np.uint8))


def cast_shadow(scene: Image.Image, prep: Prepared) -> Image.Image:
    """سایهٔ محصول روی سطح: یک سایهٔ نرمِ خوابیده به شکلِ خودِ محصول و یک خطِ تیرهٔ باریک زیرِ پایه‌اش (وگرنه روی هوا دیده می‌شود)."""
    if prep.flat:
        return _flat_shadow(scene, prep)
    x, y, w, h = prep.box
    width, floor = scene.width, y + h
    piece = prep.layer.crop((x, y, x + w, floor))
    flat = piece.getchannel("A").resize((w, max(6, round(h * 0.16)))).point(lambda v: int(v * 0.42))
    soft = Image.new("L", scene.size, 0)
    soft.paste(flat, (x + round(w * 0.02), floor - round(flat.height * 0.62)), flat)
    left, right = _foot(piece)                             # خطِ تماس فقط زیرِ جایی که محصول واقعاً نشسته (نه زیرِ بازوی آبپاش)
    thick = max(5, round(h * 0.018))
    # خطِ تماس همان لبهٔ پایینِ خودِ محصول است که کمی پایین آمده: زیرِ پایهٔ گرد خم می‌شود و زیرِ پایهٔ تخت صاف می‌ماند
    band = max(thick * 2, round(h * 0.12))
    hem = piece.getchannel("A").crop((left, h - band, right, h)).point(lambda v: 205 if v > 90 else 0)
    touch = Image.new("L", scene.size, 0)
    touch.paste(hem.resize((hem.width + 8, band)), (x + left - 4, floor - band + thick), hem.resize((hem.width + 8, band)))
    dark = np.maximum(np.asarray(soft.filter(ImageFilter.GaussianBlur(max(6, width // 80))), dtype=np.float32),
                      np.asarray(touch.filter(ImageFilter.GaussianBlur(max(3, width // 220))), dtype=np.float32)) / 255.0
    return Image.fromarray((np.asarray(scene.convert("RGB"), dtype=np.float32) * (1 - dark[..., None] * 0.92)).astype(np.uint8))


def surface_edge(scene: Image.Image) -> int | None:
    """ردیفی که سطحِ جلو از آن شروع می‌شود (لبهٔ پشتِ میز یا سنگ): بلندترین خطِ افقیِ یک‌دست در نیمهٔ پایینِ کادر. پیدا نشد ⇒ None."""
    small = np.asarray(scene.convert("RGB").resize((160, 240), Image.Resampling.BOX), dtype=np.float32)
    step = small[4:] - small[:-4]                          # ردیفِ y+4 منهای ردیفِ y، هر رنگ جدا (چوبِ قهوه‌ای و سبزهٔ هم‌روشنایی فقط در رنگ فرق دارند)
    mean = step.mean(axis=1, keepdims=True)
    agree = (np.sign(step) == np.sign(mean)).mean(axis=1)
    score = (np.abs(mean[:, 0]) * np.clip(agree - 0.5, 0, 1) * 2).max(axis=1)
    low, high = int(240 * 0.40), int(240 * 0.86)
    row = low + int(score[low:high].argmax())
    return round((row + 2) * scene.height / 240) if score[row] >= 6 else None


def raise_surface(scene: Image.Image, floor: int) -> Image.Image:
    """صحنه را آن‌قدر بالا می‌کشد که پایهٔ محصول روی سطح بیفتد، نه بالاتر از لبهٔ آن. ورودی: صحنه، ردیفِ کفِ محصول؛ خروجی: همان اندازه.

    مدل سطح را پایین‌تر از خواسته می‌کشد و آبپاشِ اباوان بالای میز روی هوا بود (پوسترِ ۳۳). جای خالیِ پایین با کشیده شدنِ خودِ سطح پر می‌شود:
    کنارِ لبهٔ پشت هیچ، هر چه نزدیک‌تر به بیننده بیشتر (مثلِ میزِ عمیق‌تر). قبلاً آینهٔ همان سطح بود و لبهٔ جلوی سنگ دو بار و قرینه دیده می‌شد
    (فیلمِ باغدار، ۱۰ دی)."""
    edge = surface_edge(scene)
    lift = 0 if edge is None else edge - (floor - round(scene.height * 0.075))
    if lift <= 0 or lift > scene.height * 0.4:
        return scene
    deep = scene.height - edge                             # بلندیِ سطح در عکسِ مدل
    tall = deep + lift                                     # بلندی‌ای که باید پر شود
    at = np.arange(tall, dtype=np.float32) / tall
    bend = min(lift / tall, 0.45)                          # بیشتر از این، پایینِ سطح دیگر جلو نمی‌رود؛ بقیه یکنواخت کشیده می‌شود
    rows = (at - bend * at * at) / (1 - bend) * (deep - 1)
    ground = np.asarray(scene.convert("RGB"), dtype=np.float32)[edge:]
    low = np.floor(rows).astype(int)
    part = (rows - low)[:, None, None]
    drawn = ground[low] * (1 - part) + ground[np.minimum(low + 1, deep - 1)] * part
    out = Image.new("RGB", scene.size)
    out.paste(scene, (0, -lift))
    out.paste(Image.fromarray((drawn + 0.5).astype(np.uint8)), (0, edge - lift))
    return out


def finish(result_path, prep: Prepared, out_path, kind: str = "") -> Path:
    """سایه و پیکسل‌های واقعیِ محصول را روی صحنهٔ ساخته‌شده می‌گذارد. خروجی: مسیرِ فایلِ نهایی (PNG)."""
    with Image.open(result_path) as raw:
        scene = raw.convert("RGB")
    if scene.size != prep.layer.size:
        scene = ImageOps.fit(scene, prep.layer.size, Image.Resampling.LANCZOS)
    if kind == "POSTER" and not prep.flat:
        scene = raise_surface(scene, prep.box[1] + prep.box[3])
    scene = cast_shadow(scene, prep)
    scene.paste(prep.layer, (0, 0), prep.layer)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scene.save(out_path, "PNG", optimize=True)
    return out_path


# ───────────────────────────── زمینهٔ استودیویی بی هوش مصنوعی

#: اندازهٔ عکسِ استودیویی برای هر قالبِ خروجی (کوتاه‌ترین ضلع ≥ ۱۰۸۰)
STUDIO_SIZES = {"source": (1080, 1350), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350), "16:9": (1920, 1080)}
STUDIO_SIZES.update(reel=STUDIO_SIZES["9:16"], square=STUDIO_SIZES["1:1"], feed=STUDIO_SIZES["4:5"], wide=STUDIO_SIZES["16:9"])      # نام‌های «چندزاویه»
MIN_SIDE = 1080


def backdrop(size: tuple[int, int]) -> Image.Image:
    """زمینهٔ سیکلورامای روشن: دیوارِ خاکستریِ خیلی ملایم، کفِ روشن و نورِ نرم از بالا چپ. ورودی: اندازه؛ خروجی: RGB."""
    W, H = size
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    seam = 1 / (1 + np.exp(-(y - 0.70) * 26))                               # گذرِ نرمِ دیوار به کف
    wall, floor = 206 + 30 * (1 - np.abs(y - 0.42) * 1.5), 238 - 26 * np.clip(y - 0.72, 0, 1) / 0.28
    light = 1 + 0.07 * np.exp(-(((x - 0.36) / 0.42) ** 2 + ((y - 0.34) / 0.40) ** 2)) - 0.10 * (((x - 0.5) / 0.5) ** 2) * 0.6
    tone = (wall * (1 - seam) + floor * seam) * light
    noise = np.random.default_rng(7).normal(0, 0.9, (H, W)).astype(np.float32)   # نویزِ نامحسوس تا در ویدیو نوارنوار نشود
    rgb = np.stack([tone + noise, tone + noise + 0.6, tone + noise + 2.0], axis=-1)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def studio(path, out_path, fmt: str = "source") -> Path:
    """عکسِ محصولِ بی‌پس‌زمینه ⇒ عکسِ استودیوییِ کامل با سایه؛ برای ابزارهایی که شفافیت را نمی‌فهمند (حرکتِ دوربین، ویدیو) و سیاه نشانش می‌دادند.
    عکسِ معمولیِ کوچک ⇒ همان عکس، بزرگ‌تر (کوتاه‌ترین ضلع ۱۰۸۰، حداکثر ۳ برابر). عکسِ خوب ⇒ همان مسیرِ ورودی.

    ورودی: مسیرِ عکس، مسیرِ خروجی (jpg)، قالب (source، 9:16، 1:1، 4:5، 16:9). خروجی: مسیری که باید به کار رود."""
    path, out_path = Path(path), Path(out_path)
    with Image.open(path) as raw:
        im = ImageOps.exif_transpose(raw)
        im.load()
    if has_alpha(im) and (cut := tidy(im)) is not None:
        size = STUDIO_SIZES.get(fmt, STUDIO_SIZES["source"])
        if fmt == "source" and cut.width > cut.height * 1.25:               # محصولِ پهن: قابِ مربع، نه ایستادهٔ خالی
            size = STUDIO_SIZES["1:1"]
        prep = prepare(cut, size, "TALL" if size[1] > size[0] * 1.6 else "PRODUCT_SHOT")
        plate = backdrop(size)
        done = cast_shadow(plate.copy(), prep)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        files = layer_files(out_path)                                      # برای حرکتِ دوربین: زمینه، سایه و محصول جدا از هم
        plate.save(files["plate"], "JPEG", quality=97, subsampling=0)
        done.save(files["shade"], "JPEG", quality=97, subsampling=0)
        prep.layer.save(files["cutout"], "PNG")
        done.paste(prep.layer, (0, 0), prep.layer)
    elif min(im.size) < MIN_SIDE:
        k = min(3.0, MIN_SIDE / min(im.size))
        done = im.convert("RGB").resize((round(im.width * k / 2) * 2, round(im.height * k / 2) * 2), Image.Resampling.LANCZOS)
        done = done.filter(ImageFilter.UnsharpMask(radius=1.4, percent=80, threshold=2))
    else:
        return path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done.save(out_path, "JPEG", quality=95, subsampling=0)
    return out_path


def layer_files(out_path) -> dict[str, Path]:
    """نشانیِ سه لایهٔ کنارِ عکسِ استودیویی (`studio`): زمینهٔ خالی، زمینهٔ سایه‌دار، محصولِ شفاف. ورودی: مسیرِ عکس؛ خروجی: {plate, shade, cutout}."""
    p = Path(out_path)
    return {"plate": p.with_name(p.stem + ".plate.jpg"), "shade": p.with_name(p.stem + ".shade.jpg"), "cutout": p.with_name(p.stem + ".cutout.png")}


def studio_layers(path) -> dict[str, Path]:
    """لایه‌های یک عکسِ استودیویی، فقط اگر هر سه هست؛ وگرنه {}. ورودی: خروجیِ `studio_source`."""
    files = layer_files(path)
    return files if all(f.is_file() for f in files.values()) else {}


def studio_source(path, fmt: str = "source") -> Path:
    """`studio` با حافظهٔ فایلی (generated/sources). ورودی: مسیرِ عکس، قالب؛ خروجی: مسیرِ آماده. هر خطا ⇒ همان عکسِ ورودی."""
    import hashlib

    from django.conf import settings

    path = Path(path)
    try:
        key = hashlib.sha1(path.read_bytes()).hexdigest()[:20]
        out = Path(settings.MEDIA_ROOT) / "generated" / "sources" / f"studio2_{key}_{fmt.replace(':', 'x')}.jpg"
        return out if out.is_file() else studio(path, out, fmt)
    except Exception as exc:  # noqa: BLE001 — زمینه‌سازی هرگز خودِ کار را نمی‌خواباند
        logger.warning("product scene: no studio picture for %s: %s", path, exc)
        return path


#: صحنهٔ پیش‌فرض وقتی کارگردانِ هوش مصنوعی صحنه‌ای ننوشته
DEFAULT_STAGE = {
    "ENHANCED": "Seamless light grey studio backdrop with a smooth pale floor, large softbox light from the left",
    "": "Smooth pale stone table top, softly blurred bright interior with daylight from a window",
}
#: چیزی که محصول می‌تواند رویش بایستد؛ صحنه‌ای که هیچ‌کدام را ندارد (دشت، آب، آسمان) سطحِ پیش‌فرض می‌گیرد، وگرنه محصول روی هوا می‌ماند (پوسترِ ۲۹)
_SURFACE = re.compile(r"\b(?:table|slab|desk|bench|workbench|counter|countertop|shelf|plinth|podium|pedestal|platform|deck|board|plank|surface|floor|flooring|"
                      r"marble|concrete|tiles?|pavement|ledge|crate|stump|boulder|rock|mat|tray)s?\b|\b(?:table|work|counter)tops?\b", re.IGNORECASE)
_FOREGROUND = re.compile(r"\s*\b(?:fills?|covers?|occup(?:y|ies)|dominates?|stretch(?:es)? across|in|across|filling|covering)\s+the\s+(?:entire\s+)?foreground\b,?", re.IGNORECASE)
GROUND = "A wide, flat, bare slab of weathered light stone in the foreground"
#: لبهٔ جلوی میز نباید دیده شود: لولهٔ اباوان (عکسِ ۴۸، ۱۰/۰۵) جلوتر از لبهٔ پیشخوان افتاد و معلق دیده می‌شد
EMPTY = ("Eye-level view of an EMPTY display surface: the surface fills the lower {part} of the frame and continues past the bottom of the picture, its front "
         "edge is outside the frame, it is wide, flat and completely bare, nothing stands on it; the background is softly out of focus. Empty scene ready for a product, no objects on the surface, no people, no text, no letters. "
         "Commercial product photography backdrop, high detail, natural light falloff")


#: «میزِ چوبی در کارگاه، نورِ پنجره» را FLUX آشپزخانه می‌کشید (عکسِ ۴۴ اباوان: شیرِ چدنی میانِ گلدان و کابینت)؛ جزئیاتِ خودِ جا باید گفته شود
_PLACES = (
    (re.compile(r"\b(?:workshop|work-?bench|garage|factory|warehouse|industrial|plant room|pump (?:room|house))s?\b", re.I),
     "the background is an industrial workshop with a raw concrete wall, steel racks stacked with pipes and metal fittings, and hanging hand tools"),
    (re.compile(r"\b(?:gym|fitness|weight room)\b", re.I), "the background is a training hall with barbell racks and black rubber flooring"),
    (re.compile(r"\bgreenhouses?\b", re.I), "the background is a commercial greenhouse with long rows of crops under a steel and glass roof"),
)


def _place_detail(scene: str) -> str:
    """جزئیاتِ جای صحنه برای مدلِ تصویر («» اگر جا از این فهرست نیست). ورودی: توصیفِ انگلیسی؛ خروجی: متن."""
    return next((text for rx, text in _PLACES if rx.search(scene)), "")


def stage_prompt(scene: str, kind: str) -> str:
    """پرامپتِ «صحنهٔ خالی» برای FLUX. ورودی: توصیفِ انگلیسیِ صحنه (بی‌نامِ محصول؛ خالی ⇒ پیش‌فرض)، نوع؛ خروجی: متن."""
    base = " ".join(str(scene or "").split()).strip(" .,") or DEFAULT_STAGE.get(kind, DEFAULT_STAGE[""])
    place = _place_detail(base)
    if not _SURFACE.search(base):
        far = " ".join(_FOREGROUND.sub(" ", base).split()).strip(" .,")
        base = f"{GROUND}; far behind it, out of focus: {far[:1].lower()}{far[1:]}"
    base = f"{base}; {place}" if place else base
    poster = kind == "POSTER"                              # محصول بالاتر می‌نشیند و نیمهٔ پایین جای نوشته است ⇒ سطح باید از میانهٔ کادر شروع شود
    tail = ", camera slightly above the surface, its front half falls into calm soft shadow" if poster else ""
    part = '60 percent' if poster else 'half' if kind == 'TALL_VIDEO' else 'third'
    return f"{base}. {EMPTY.format(part=part)}{tail}."


#: نشانه‌هایی در صحنهٔ کارگردان که حال‌وهوای نمای «از بالا» را می‌دهد؛ اولین جور می‌ماند
_FLAT_MOOD = (
    (re.compile(r"\b(?:field|farm|garden|crop|greenhouse|grass|leaf|leaves|plants?|orchard|green|irrigat\w*|soil|lawn|meadow)s?\b", re.I),
     "a few fresh green leaves reach in at the upper left and the right edge, with soft leaf shadows"),
    (re.compile(r"\b(?:gym|fitness|sport|training)\b", re.I), "a hard diagonal beam of light crosses it"),
)


def flat_prompt(scene: str, dark: bool) -> str:
    """پرامپتِ «سطحِ خالی از بالا» برای کالای دراز. ورودی: صحنهٔ کارگردان (فقط حال‌وهوایش برداشته می‌شود)، آیا کالا تیره است؛ خروجی: متن.
    جنسِ سطح با رنگِ کالا مخالف است تا کالا جدا دیده شود."""
    wood = bool(re.search(r"\bwood|timber|plank|oak|pine", str(scene or ""), re.I))
    surface = (("Pale sun-bleached wooden planks" if wood else "Smooth light beige concrete") if dark
               else ("Dark walnut wooden planks" if wood else "Dark matte slate stone"))
    mood = next((text for rx, text in _FLAT_MOOD if rx.search(str(scene or ""))), "soft window light falls diagonally across it")
    return (f"Overhead flat lay photograph, the camera looks straight down. {surface} covering the whole frame from edge to edge as a clean, bare backdrop; {mood}. "
            "The middle of the frame is completely empty, ready for a product. No objects, no tools, no people, no text, no letters, no horizon. "
            "Commercial product photography backdrop, crisp texture, soft daylight from the upper left")


def stage_of_state(state) -> str:
    """صحنهٔ خالی از وضعیتِ یک صحنهٔ ویدیو: مکان و نور (services.video.scene_state). ورودی: شیء یا dict یا None؛ خروجی: متن."""
    get = (lambda k: state.get(k)) if isinstance(state, dict) else (lambda k: getattr(state, k, ""))
    return ", ".join(str(get(k)).strip(" .,") for k in ("location", "lighting") if state is not None and str(get(k) or "").strip())


#: کارِ خودِ کالا، دور و محو در پس‌زمینه: (کالا، جا، جمله). فیلمِ آبپاش در مزرعه‌ای خشک چیزی از آبیاری نمی‌گفت (سناریوی ۲۶ اباوان، ۱۴۰۵/۱۰/۰۶).
#: خودِ کالا دست نمی‌خورد؛ فقط همان جا زنده‌تر است. کالای دیگری هم می‌شود افزود، به شرطی که جمله چیزی جز نتیجهٔ کارِ کالا نشان ندهد.
_AT_WORK = (
    (re.compile(r"آبپاش|آب ?پاش|آبیاری|آبفشان|قطره ?چکان|لی ?فلت|نوار ?تیپ|sprinkler|irrigat|dripper", re.I),
     re.compile(r"\b(?:field|farm|garden|orchard|crop|lawn|meadow|landscape|yard|plantation)s?\b", re.I),
     "in the far distance soft arcs of irrigation water spray over the green rows and fine backlit water mist drifts in the air"),
)


#: نتیجهٔ کارِ کالا از نزدیک، بی خودِ کالا: (کالا، جا، عکس، حرکت). کالا نام برده نمی‌شود، وگرنه مدل کالای خیالی می‌کشد
_RESULT_LOOK = "Real documentary photo, natural colours, soft morning backlight, shallow depth of field. Only plants, soil, water and sky; nobody, no machines, no pipes, no tools, no signs."
_RESULT = (
    (_AT_WORK[0][0], _AT_WORK[0][1],
     "Close view low among the green leaves of a crop row in a field: fresh water drops sit on the leaves and roll off their edges, glittering in the light. "
     f"Behind them, softly out of focus, more green rows and fine falling water. {_RESULT_LOOK}",
     "The leaves tremble softly as fresh water drops fall on them and roll off the edges, fine water keeps falling in the background, "
     "the camera glides very slowly to the side. Natural, realistic, real-time speed, steady light."),
)


#: جای طبیعیِ کالا وقتی صحنه جایی را نام نبرده است
_AT_HOME = (
    (_AT_WORK[0][0], "green crop field, soft morning light"),
    (re.compile(r"شیر ?آلات|شیر انشعاب|اتصال|رایزر|بست|لوله|کمربند|fitting|valve|riser|pipe", re.I), "irrigated farm yard, soft morning light"),
)


def film_scenes(scene) -> list:
    """صحنه‌های همان فیلم. ورودی: صحنه؛ خروجی: فهرست (صحنهٔ بی‌فیلم ⇒ خالی)."""
    rows = getattr(getattr(scene, "script", None), "scenes", None)
    return list(rows.all()) if hasattr(rows, "all") else []


def stage_in_film(scene, state, product) -> str:
    """صحنهٔ خالیِ یک نمای فیلم، همیشه با یک جای درست. ورودی: صحنه، حالت، کالا؛ خروجی: متن («» فقط وقتی هیچ‌کدام معلوم نیست).

    ترتیب: جای خودِ صحنه ⇐ جای نزدیک‌ترین صحنهٔ همین فیلم ⇐ جای طبیعیِ کالا (`_AT_HOME`). صحنهٔ بی‌جا پیش‌تر سطحِ سنگیِ کنارِ پنجره می‌گرفت و آبپاشِ مزرعه
    در اتاقِ پذیرایی دیده می‌شد (فیلم‌نامهٔ ۴۹ اباوان، ۱۴۰۵/۱۰/۰۶)."""
    own = stage_of_state(state or scene.state)
    if place_of(state or scene.state):
        return own
    near = sorted((s for s in film_scenes(scene) if s.index != scene.index and place_of(s.state)), key=lambda s: abs(s.index - scene.index))
    if near:
        return stage_of_state(near[0].state)
    name = " ".join(str(getattr(product, k, "") or "") for k in ("name", "short_description"))
    home = next((place for goods, place in _AT_HOME if goods.search(name)), "")
    return ", ".join(x for x in (home, own) if x)


def place_of(state) -> str:
    """فقط جای صحنه (بی نور). ورودی: شیء یا dict یا None؛ خروجی: متن."""
    return str((state.get("location") if isinstance(state, dict) else getattr(state, "location", "")) or "").strip(" .,") if state is not None else ""


def same_place(a: str, b: str) -> bool:
    """آیا دو صحنهٔ خالی یک جا هستند؟ ورودی: دو متن؛ خروجی: bool. جای نامعلوم با همه یکی حساب می‌شود."""
    words = lambda t: {w for w in re.findall(r"[a-z]{4,}", (t or "").lower())} - {"light", "soft", "warm", "morning", "with", "sunrise", "sunset", "natural"}  # noqa: E731
    return not words(a) or not words(b) or bool(words(a) & words(b))


def at_work(stage: str, product) -> str:
    """صحنهٔ خالی به‌اضافهٔ نشانهٔ کارِ کالا در دوردست. ورودی: توصیفِ انگلیسیِ صحنه، کالا (یا None)؛ خروجی: متن (بی جورشدن ⇒ همان)."""
    name = " ".join(str(getattr(product, k, "") or "") for k in ("name", "short_description"))
    extra = next((text for goods, place, text in _AT_WORK if goods.search(name) and place.search(stage or "")), "")
    return f"{stage}, {extra}" if extra else stage


def result_view(stage: str, product) -> tuple[str, str] | None:
    """نمای نتیجهٔ کارِ کالا (آب روی برگ برای آبپاش). ورودی: توصیفِ انگلیسیِ صحنه، کالا؛ خروجی: (متنِ عکس، متنِ حرکت) یا None وقتی برای این کالا و این‌جا نداریم."""
    name = " ".join(str(getattr(product, k, "") or "") for k in ("name", "short_description"))
    return next(((picture, move) for goods, place, picture, move in _RESULT if goods.search(name) and place.search(stage or "")), None)


# ───────────────────────────── بخشِ وابسته به پروژه (فایل، سرورِ پردازش، ComfyUI)

#: مدل‌های برشِ سرورِ پردازش به ترتیبِ دقتِ لبه
NODE_MODELS = ("birefnet-lite", "isnet")
NODE_WAIT_S = 240
WORKFLOW = "flux_product_scene@v1"      # flux_txt2img ِ صحنهٔ خالی + محصولِ واقعی


def photo_problem(path) -> str:
    """عکسی که کالا در آن دیده نمی‌شود: پیامِ فارسی برای پنل، یا «» وقتی مشکلی نیست.

    عکسِ «تبدیلِ جوشیِ» اباوان (۱۲/۲۶) شفاف بود و فقط دو خطِ باریک داشت؛ مدلِ تصویر از آن کالای خیالی می‌ساخت."""
    try:
        im = Image.open(path)
        im.load()
    except (OSError, ValueError):          # فایلِ خراب یا ناتمام: پیامِ روشن به‌جای خطای انگلیسیِ کتابخانه
        return "فایلِ عکسِ این کالا خراب است و باز نمی‌شود. یک عکسِ سالم برایش بگذارید و دوباره بسازید."
    with im:
        im = ImageOps.exif_transpose(im)
        if not has_alpha(im) and "A" not in im.getbands():
            return ""
        seen = 1 - sum(im.convert("RGBA").getchannel("A").histogram()[:16]) / max(1, im.width * im.height)
    return "" if seen >= 0.03 else "در عکسِ این کالا تقریباً چیزی دیده نمی‌شود (فقط چند خط). یک عکسِ سالم برایش بگذارید و دوباره بسازید."


#: پیامِ پنل وقتی «عکسِ» کالا نقشهٔ خطی است
DRAWING_NOTE = "عکسِ این کالا نقشهٔ خطی است، نه عکس؛ نقشه روی یک کارتِ سفید نشست. با یک عکسِ واقعیِ کالا خروجی خیلی بهتر می‌شود."


def drawing_card(cut: Image.Image | None) -> Image.Image | None:
    """نقشهٔ خطیِ کالا ⇒ همان نقشه روی یک کارتِ سفیدِ گوشه‌گرد (``info["drawing"]``)؛ هر عکسِ دیگری دست‌نخورده برمی‌گردد.

    «شیرِ توپیِ» اباوان (۱۲/۲۶) در سایت نقشه است: خط‌های مشکیِ توخالی روی سنگ و باغ نشسته بود و کالا مثلِ شیشه دیده می‌شد. واقعی کردنِ نقشه با هوش مصنوعی هم یعنی
    ساختنِ کالایی که وجود ندارد؛ کارتِ مشخصات راستش را می‌گوید و مرتب است. تشخیص: ``photoedit.designer.matte.fill_line_art``."""
    from PIL import ImageDraw

    from apps.photoedit.designer import matte

    if cut is None:
        return None
    cut = cut.convert("RGBA")
    if matte.fill_line_art(cut) is cut:
        return cut
    art = cut.crop(cut.getchannel("A").getbbox())
    k = 1000 / max(art.size)
    art = art.resize((max(1, round(art.width * k)), max(1, round(art.height * k))), Image.LANCZOS)
    pad = 130
    w, h = max(art.width + 2 * pad, 760), max(art.height + 2 * pad, 760)      # کارتِ خیلی باریک نمی‌ایستد
    card = Image.new("RGBA", (w, h), (252, 253, 253, 255))
    pen = ImageDraw.Draw(card)
    for v in range(40, max(w, h), 40):                                      # شطرنجیِ کم‌رنگِ کاغذِ نقشه
        pen.line([(v, 0), (v, h)], fill=(233, 238, 241, 255))
        pen.line([(0, v), (w, v)], fill=(233, 238, 241, 255))
    card.alpha_composite(art, ((w - art.width) // 2, (h - art.height) // 2))
    mask = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], radius=56, fill=255)
    pen.rounded_rectangle([1, 1, w - 2, h - 2], radius=27, outline=(196, 204, 210, 255), width=3)
    card.putalpha(mask.resize((w, h), Image.LANCZOS))
    card.info["drawing"] = True
    return card


def cutout(path, *, store=None) -> Image.Image | None:
    """محصولِ بریدهٔ تمیز از فایلِ عکس، یا None وقتی برشِ مطمئن ممکن نیست (آن‌وقت مسیرِ قدیمی می‌رود).

    عکسِ شفاف ⇒ همان آلفا؛ عکسِ معمولی ⇒ مدلِ برش روی سرورِ پردازش (نتیجه کنارِ عکس‌های آماده می‌ماند تا بارِ بعد تکرار نشود)."""
    import hashlib

    from django.conf import settings

    try:
        path = Path(path)
        with Image.open(path) as raw:
            im = ImageOps.exif_transpose(raw)
            im.load()
        if has_alpha(im):
            return drawing_card(straight(tidy(im)))
        cache = Path(settings.MEDIA_ROOT) / "generated" / "sources" / ("cut_%s.png" % hashlib.sha1(path.read_bytes()).hexdigest()[:20])
        if not cache.is_file():
            got = _node_cutout(path, store)
            if got is None:
                return None
            cache.parent.mkdir(parents=True, exist_ok=True)
            got.save(cache, "PNG")
        with Image.open(cache) as c:
            return drawing_card(straight(tidy(c)))
    except Exception as exc:  # noqa: BLE001 — نشدنِ برش هرگز ساختِ عکس را نمی‌خواباند
        logger.warning("product scene: no cutout for %s: %s", path, exc)
        return None


def _node_cutout(path: Path, store) -> Image.Image | None:
    """برش با مدلِ دقیق روی سرورِ پردازش و وارسیِ نتیجه (پوشش، لبه). ورودی: مسیر، فروشگاه؛ خروجی: RGBA یا None."""
    from apps.compute import matting
    from apps.compute import services as SV
    from apps.photoedit.matting import quality

    models = matting.status()["models"]
    model = next((m for m in NODE_MODELS if models.get(m, {}).get("ready_now")), None)
    if not model:
        return None
    job = SV.wait(matting.request(model, str(path), store=store, origin="product-scene", priority=55), timeout_s=NODE_WAIT_S)
    with Image.open(matting.result(job)["cutout"]) as im:
        im = im.convert("RGBA")
    ok, cover, why = quality(np.asarray(im.getchannel("A"), dtype=np.float32) / 255.0)
    if not ok:
        logger.info("product scene: cutout of %s refused (%.2f, %s)", path.name, cover, why)
        return None
    return im


def plate(client, cut: Image.Image, scene: str, kind: str, size: tuple[int, int], out_dir, seed: int, name: str) -> tuple[Path, Prepared]:
    """فقط صحنهٔ خالی (بی‌کالا)، با جای درستِ کالا. ورودی: مثلِ ``render``؛ خروجی: (فایلِ ``<name>_scene.png``، محصولِ جاگذاری‌شده).

    ``render`` محصول را رویش می‌نشاند؛ ویدیو همین صحنهٔ خالی را زنده می‌کند و کالا را قاب‌به‌قاب می‌گذارد (``services/video/product_lock.py``)."""
    from services.comfyui.workflows import load_workflow, patch_workflow

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    blank, manifest = load_workflow("flux_txt2img", "v1")
    flat, level = is_long(cut), tone(cut)
    prep = (lay if flat else prepare)(cut, size, kind)
    words = flat_prompt(scene, is_dark(cut)) if flat else stage_prompt(contrasting(scene, level), kind)
    for n in range(2):                                     # کالا در زمینه گم شد ⇒ یک بار دیگر با زمینهٔ مطمئن
        graph = patch_workflow(blank, manifest, positive=words, negative="", seed=seed + n, width=size[0], height=size[1], filename_prefix="upmarket/scenes/" + name)
        raw = Path(client.generate(graph, out_dir, filename=f"{name}_scene.png"))
        with Image.open(raw) as im:
            seen = stands_out(im, prep)
        if seen or n:
            break
        logger.info("product scene %s: the product is lost in its background, once more with a plain backdrop", name)
        words = flat_prompt("", level < 128) if flat else stage_prompt(_SURE["dark" if level < 128 else "light"], kind)
    return raw, prep


def result_plate(client, words: str, size: tuple[int, int], out_dir, seed: int, name: str) -> Path:
    """عکسِ نمای نتیجه (بی‌کالا) با همان مدلِ صحنهٔ خالی. ورودی: کلاینت، متن، اندازه، پوشه، دانه، نام؛ خروجی: مسیرِ PNG."""
    from services.comfyui.workflows import load_workflow, patch_workflow

    blank, manifest = load_workflow("flux_txt2img", "v1")
    return Path(client.generate(patch_workflow(blank, manifest, positive=words, negative="", seed=seed, width=size[0], height=size[1], filename_prefix="upmarket/scenes/" + name),
                                Path(out_dir), filename=f"{name}_scene.png"))


def lock_parts(cut: Image.Image, size: tuple[int, int], kind: str = "VIDEO", *, detail: int = 2):
    """کالای «قفل‌شده» برای ویدیو: لایهٔ کالا و سایه‌اش در اندازهٔ ``detail`` برابرِ کادر. خروجی: (لایهٔ RGBA، سایهٔ L که ۲۵۵ یعنی بی‌سایه، جعبهٔ نسبی).

    جای کالا همان است که ``plate`` برای همین کادر برگزیده؛ فقط ریزتر کشیده می‌شود تا در نمای نزدیک تیز بماند."""
    big = (size[0] * detail, size[1] * detail)
    place = lay if is_long(cut) else prepare
    small, prep = place(cut, size, kind), place(cut, big, kind)
    if abs(prep.box[2] - small.box[2] * detail) > big[0] * 0.02:        # عکسِ کوچک: سقفِ بزرگ‌نمایی در دو اندازه یکی نیست ⇒ جای کادرِ کوچک معیار است
        prep = Prepared(small.layer.resize(big, Image.Resampling.LANCZOS), tuple(v * detail for v in small.box), flat=small.flat)
    shade = cast_shadow(Image.new("RGB", big, "white"), prep).convert("L")
    return prep.layer, shade, tuple(v / s for v, s in zip(prep.box, big * 2))


def render(client, cut: Image.Image, scene: str, kind: str, size: tuple[int, int], out_dir, seed: int, name: str) -> Path:
    """یک عکسِ کامل: صحنهٔ خالی را FLUX می‌سازد (``plate``) و محصولِ واقعی با سایه‌اش روی آن می‌نشیند (``finish``).

    ورودی: کلاینتِ ComfyUI، محصولِ بریده، توصیفِ انگلیسیِ صحنه، نوع، اندازه، پوشهٔ خروجی، دانه، نامِ فایل (بی‌پسوند).
    خروجی: مسیرِ PNG. خطا: خطاهای ComfyUI (مثلِ هر عکسِ دیگر در صف می‌ماند)."""
    raw, prep = plate(client, cut, scene, kind, size, out_dir, seed, name)
    done = finish(raw, prep, Path(out_dir) / f"{name}.png", kind)
    if raw != done:
        raw.unlink(missing_ok=True)
    return done
