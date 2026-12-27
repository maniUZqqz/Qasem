"""پاک‌سازیِ عکسِ محصولِ مالک پیش از دادنش به مدلِ انتشار: `prepare_source_image(source_path, out_path,
width, height)` تصویر را با برشِ «پوشاننده» (cover) به اندازهٔ هدف درمی‌آورد.

Clean up a store owner's product photo before it is handed to the diffusion
model.

img2img inherits the input's flaws: a small, soft, badly-exposed phone photo
comes back as a big, soft, badly-exposed poster (beter.md v2 #4). Upscaling
and normalising the source first gives the sampler real detail to work with,
which is worth far more than any wording in the prompt.

Everything here is deterministic image processing (Pillow only) — no model,
no network, no extra VRAM.
"""

import logging
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

# Below this, a photo is genuinely low-res and needs the most help.
LOW_RES_PIXELS = 700 * 700

JPEG_QUALITY = 96


#: کفِ روشنِ استودیو زیرِ عکسِ بی‌پس‌زمینه
STUDIO_GREY = (236, 237, 239)


def flatten(image: Image.Image, background=STUDIO_GREY) -> Image.Image:
    """عکسِ شفاف را روی زمینهٔ روشن می‌نشاند؛ `convert("RGB")` ِ خالی زمینه را سیاه و لبه را دندانه‌دار می‌کرد.

    ورودی: عکس با هر حالتی؛ خروجی: RGB."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        base = Image.new("RGB", rgba.size, background)
        base.paste(rgba, (0, 0), rgba)
        return base
    return image.convert("RGB")


def _cover_resize(image: Image.Image, width: int, height: int) -> Image.Image:
    """Scale to fully cover width x height, then centre-crop to exactly that."""
    src_w, src_h = image.size
    if src_w <= 0 or src_h <= 0:
        return image
    scale = max(width / src_w, height / src_h)
    new_size = (max(1, round(src_w * scale)), max(1, round(src_h * scale)))
    resized = image.resize(new_size, Image.LANCZOS)
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def prepare_source_image(source_path, out_path, width: int, height: int) -> Path:
    """Write an upscaled, tidied copy of `source_path` sized for the workflow.

    Returns the path actually written; on any failure the original path is
    returned unchanged, because a rough source image is still better than a
    failed job.
    """
    source_path, out_path = Path(source_path), Path(out_path)
    try:
        with Image.open(source_path) as raw:
            image = flatten(ImageOps.exif_transpose(raw))
            original_pixels = image.width * image.height

            # even exposure and colour before anything is scaled up
            image = ImageOps.autocontrast(image, cutoff=1)

            image = _cover_resize(image, width, height)

            # LANCZOS upscaling softens edges; restore them. A photo that was
            # tiny to begin with needs a firmer hand than one that was already
            # bigger than the target.
            weak = original_pixels < LOW_RES_PIXELS
            image = image.filter(
                ImageFilter.UnsharpMask(
                    radius=2 if weak else 1.4,
                    percent=140 if weak else 90,
                    threshold=3,
                )
            )
            if weak:
                image = ImageEnhance.Color(image).enhance(1.06)

            out_path.parent.mkdir(parents=True, exist_ok=True)
            image.save(out_path, format="PNG", optimize=True)
        logger.info(
            "Prepared source image %s -> %s (%sx%s)", source_path.name, out_path.name, width, height
        )
        return out_path
    except Exception as exc:  # noqa: BLE001 — never fail a job over preprocessing
        logger.warning("Source image preprocessing failed for %s: %s", source_path, exc)
        return source_path


def fit_guide(source_path, out_path, width: int, height: int) -> Path:
    """راهنمای تن را بی‌برش در قابِ خواسته می‌نشاند و کناره را با ادامهٔ همان دیوار و کف پر می‌کند. ورودی: عکسِ راهنما، مقصد، پهنا، بلندی؛ خروجی: مسیرِ PNG.

    `prepare_source_image` قاب را با برش پر می‌کند و در فیلمِ افقی سر و پای آدمِ ایستاده بیرون می‌افتد."""
    out_path = Path(out_path)
    with Image.open(source_path) as raw:
        image = raw.convert("RGB")
    scale = min(width / image.width, height / image.height)
    image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
    left, top = (width - image.width) // 2, (height - image.height) // 2
    canvas = Image.new("RGB", (width, height))
    if left > 0:
        canvas.paste(image.crop((0, 0, 1, image.height)).resize((left + 1, image.height)), (0, top))
        canvas.paste(image.crop((image.width - 1, 0, image.width, image.height)).resize((width - left - image.width + 1, image.height)), (left + image.width - 1, top))
    canvas.paste(image, (left, top))
    if top > 0:
        canvas.paste(canvas.crop((0, top, width, top + 1)).resize((width, top + 1)), (0, 0))
        low = top + image.height
        canvas.paste(canvas.crop((0, low - 1, width, low)).resize((width, height - low + 1)), (0, low - 1))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return out_path
