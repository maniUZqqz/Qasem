"""عکسِ تبلیغاتی با «خودِ محصول»: فقط صحنه و پس‌زمینه ساخته می‌شود، پیکسل‌های محصول دست نمی‌خورند.

مسئله (۱۴۰۵/۱۰/۰۵، فروشگاهِ واقعیِ آبیاری با ۴۸ عکسِ بی‌پس‌زمینه): عکسِ شفاف پیش از رفتن به مدل «RGB» می‌شد ⇒ زمینهٔ سیاه و لبهٔ دندانه‌دار؛
و چون کلِ عکس با img2img از نو کشیده می‌شد، شکلِ خودِ محصول هم عوض می‌شد (آبپاشی که فروشگاه ندارد). چنین عکسی قابلِ فروش نیست.

راه:
  1. `cutout`  محصولِ بریده: آلفای خودِ عکس؛ نبود ⇒ برشِ دقیق روی سرورِ پردازش (photo.matting)؛ نشد ⇒ برشِ سبکِ سایت، فقط اگر مطمئن است.
  2. FLUX فقط صحنهٔ خالی را می‌سازد (`stage_prompt`): سطحی جلوی دوربین و زمینهٔ محو، بی‌آن‌که نامی از محصول ببرد. (ساختنِ صحنه دورِ محصول با ماسک
     هم آزموده شد: مدل یک محصولِ دومِ خیالی پشتش می‌کشید و محصول روی هوا می‌ماند.)
  3. `prepare` جای محصول را در کادر پیدا می‌کند: پایه‌اش روی همان سطح.
  4. `finish`  سایهٔ نرم زیرِ محصول می‌افتد و پیکسل‌های واقعیِ محصول روی صحنه می‌نشیند (لبهٔ نرم، بی‌هالهٔ سفید).

برشی در کار نیست (عکسِ صفحهٔ گوشی، کارتِ خدمات) ⇒ None و همان مسیرِ قدیمیِ `flux_img_edit`.
فراخوان: `apps.content.tasks.generate_image_task`. آزمون‌ها: `apps.content.tests_product_scene`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

#: جای محصول در کادر برای هر نوع: (بیشترین پهنا، بیشترین بلندی، خطِ کفِ محصول) نسبت به کادر. پوستر پایینش جای نوشته است.
BOXES = {"PRODUCT_SHOT": (0.74, 0.64, 0.83), "ENHANCED": (0.80, 0.72, 0.87), "POSTER": (0.86, 0.44, 0.63), "VIDEO": (0.60, 0.74, 0.88)}
#: عکسِ کوچک بیش از این بزرگ نمی‌شود (تار می‌شد)؛ محصول کمی کوچک‌تر در کادر می‌نشیند
MAX_UPSCALE = 2.4
#: محصولِ دراز (لوله، رایزر): خطِ کف بالاتر می‌آید تا وسطِ کادر خالی نماند
LONG_RATIO = 2.6
WORK_SIDE = 2000


@dataclass
class Prepared:
    """محصول در جای خودش: لایهٔ هم‌اندازهٔ کادر و جعبهٔ (چپ، بالا، پهنا، بلندی)."""

    layer: Image.Image
    box: tuple[int, int, int, int]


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


def _place(size: tuple[int, int], canvas: tuple[int, int], kind: str) -> tuple[int, int, int, int]:
    """جا و اندازهٔ محصول در کادر. ورودی: اندازهٔ محصول، کادر، نوع؛ خروجی: (چپ، بالا، پهنا، بلندی)."""
    w, h = size
    W, H = canvas
    bw, bh, floor = BOXES.get(kind, BOXES["PRODUCT_SHOT"])
    k = min(W * bw / w, H * bh / h, MAX_UPSCALE)
    nw, nh = max(1, round(w * k)), max(1, round(h * k))
    if w / h > LONG_RATIO:
        floor = min(floor, (0.5 if kind == "POSTER" else 0.6) + nh / H / 2)
    return (W - nw) // 2, round(H * floor) - nh, nw, nh


def _foot(piece: Image.Image) -> tuple[int, int]:
    """چپ و راستِ بخشی از محصول که روی زمین می‌نشیند (۷٪ پایینِ آن). ورودی: لایهٔ محصول؛ خروجی: (چپ، راست)."""
    a = piece.getchannel("A")
    box = a.crop((0, int(a.height * 0.93), a.width, a.height)).point(lambda v: 255 if v > 90 else 0).getbbox()
    return (box[0], box[2]) if box else (0, a.width)


def prepare(cut: Image.Image, canvas: tuple[int, int], kind: str) -> Prepared:
    """محصولِ بریده را در جای درستِ کادر می‌گذارد. ورودی: RGBA ِ تمیز، اندازهٔ کادر، نوعِ تصویر؛ خروجی: Prepared."""
    x, y, nw, nh = _place(cut.size, canvas, kind)
    piece = cut.resize((nw, nh), Image.Resampling.LANCZOS)
    if nw > cut.width:                                    # بزرگ شده: تیزیِ ازدست‌رفته برگردد (آلفا نه)
        alpha = piece.getchannel("A")
        piece = piece.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.6, percent=110, threshold=2)).convert("RGBA")
        piece.putalpha(alpha)
    layer = Image.new("RGBA", canvas, (0, 0, 0, 0))
    layer.paste(piece, (x, y))
    return Prepared(layer, (x, y, nw, nh))


def cast_shadow(scene: Image.Image, prep: Prepared) -> Image.Image:
    """سایهٔ محصول روی سطح: یک سایهٔ نرمِ خوابیده به شکلِ خودِ محصول و یک خطِ تیرهٔ باریک زیرِ پایه‌اش (وگرنه روی هوا دیده می‌شود)."""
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


def finish(result_path, prep: Prepared, out_path) -> Path:
    """سایه و پیکسل‌های واقعیِ محصول را روی صحنهٔ ساخته‌شده می‌گذارد. خروجی: مسیرِ فایلِ نهایی (PNG)."""
    with Image.open(result_path) as raw:
        scene = raw.convert("RGB")
    if scene.size != prep.layer.size:
        scene = ImageOps.fit(scene, prep.layer.size, Image.Resampling.LANCZOS)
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
        prep = prepare(cut, size, "PRODUCT_SHOT")
        done = cast_shadow(backdrop(size), prep)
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


def studio_source(path, fmt: str = "source") -> Path:
    """`studio` با حافظهٔ فایلی (generated/sources). ورودی: مسیرِ عکس، قالب؛ خروجی: مسیرِ آماده. هر خطا ⇒ همان عکسِ ورودی."""
    import hashlib

    from django.conf import settings

    path = Path(path)
    try:
        key = hashlib.sha1(path.read_bytes()).hexdigest()[:20]
        out = Path(settings.MEDIA_ROOT) / "generated" / "sources" / f"studio_{key}_{fmt.replace(':', 'x')}.jpg"
        return out if out.is_file() else studio(path, out, fmt)
    except Exception as exc:  # noqa: BLE001 — زمینه‌سازی هرگز خودِ کار را نمی‌خواباند
        logger.warning("product scene: no studio picture for %s: %s", path, exc)
        return path


#: صحنهٔ پیش‌فرض وقتی کارگردانِ هوش مصنوعی صحنه‌ای ننوشته
DEFAULT_STAGE = {
    "ENHANCED": "Seamless light grey studio backdrop with a smooth pale floor, large softbox light from the left",
    "": "Smooth pale stone table top, softly blurred bright interior with daylight from a window",
}
EMPTY = ("Eye-level view of an EMPTY display surface: the surface fills the lower third of the frame, is wide, flat and completely bare, nothing stands "
         "on it; the background is softly out of focus. Empty scene ready for a product, no objects on the surface, no people, no text, no letters. "
         "Commercial product photography backdrop, high detail, natural light falloff")


def stage_prompt(scene: str, kind: str) -> str:
    """پرامپتِ «صحنهٔ خالی» برای FLUX. ورودی: توصیفِ انگلیسیِ صحنه (بی‌نامِ محصول؛ خالی ⇒ پیش‌فرض)، نوع؛ خروجی: متن."""
    base = " ".join(str(scene or "").split()).strip(" .,") or DEFAULT_STAGE.get(kind, DEFAULT_STAGE[""])
    tail = ", calm darker area at the bottom edge of the frame" if kind == "POSTER" else ""
    return f"{base}. {EMPTY}{tail}."


def stage_of_state(state) -> str:
    """صحنهٔ خالی از وضعیتِ یک صحنهٔ ویدیو: مکان و نور (services.video.scene_state). ورودی: شیء یا dict یا None؛ خروجی: متن."""
    get = (lambda k: state.get(k)) if isinstance(state, dict) else (lambda k: getattr(state, k, ""))
    return ", ".join(str(get(k)).strip(" .,") for k in ("location", "lighting") if state is not None and str(get(k) or "").strip())


# ───────────────────────────── بخشِ وابسته به پروژه (فایل، سرورِ پردازش، ComfyUI)

#: مدل‌های برشِ سرورِ پردازش به ترتیبِ دقتِ لبه
NODE_MODELS = ("birefnet-lite", "isnet")
NODE_WAIT_S = 240
WORKFLOW = "flux_product_scene@v1"      # flux_txt2img ِ صحنهٔ خالی + محصولِ واقعی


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
            return tidy(im)
        cache = Path(settings.MEDIA_ROOT) / "generated" / "sources" / ("cut_%s.png" % hashlib.sha1(path.read_bytes()).hexdigest()[:20])
        if not cache.is_file():
            got = _node_cutout(path, store)
            if got is None:
                return None
            cache.parent.mkdir(parents=True, exist_ok=True)
            got.save(cache, "PNG")
        with Image.open(cache) as c:
            return tidy(c)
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


def render(client, cut: Image.Image, scene: str, kind: str, size: tuple[int, int], out_dir, seed: int, name: str) -> Path:
    """یک عکسِ کامل: صحنهٔ خالی را FLUX می‌سازد و محصولِ واقعی با سایه‌اش روی آن می‌نشیند.

    ورودی: کلاینتِ ComfyUI، محصولِ بریده، توصیفِ انگلیسیِ صحنه، نوع، اندازه، پوشهٔ خروجی، دانه، نامِ فایل (بی‌پسوند).
    خروجی: مسیرِ PNG. خطا: خطاهای ComfyUI (مثلِ هر عکسِ دیگر در صف می‌ماند)."""
    from services.comfyui.workflows import load_workflow, patch_workflow

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    graph, manifest = load_workflow("flux_txt2img", "v1")
    graph = patch_workflow(graph, manifest, positive=stage_prompt(scene, kind), negative="", seed=seed, width=size[0], height=size[1],
                           filename_prefix="upmarket/scenes/" + name)
    raw = Path(client.generate(graph, out_dir, filename=f"{name}_scene.png"))
    done = finish(raw, prepare(cut, size, kind), out_dir / f"{name}.png")
    if raw != done:
        raw.unlink(missing_ok=True)
    return done
