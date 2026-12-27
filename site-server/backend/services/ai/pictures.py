# -*- coding: utf-8 -*-
"""عکسی که به مدلِ بینایی می‌رود همیشه JPEG یا PNG ِ سالم و هم‌اندازهٔ نیازِ مدل است.

چرا (۱۴۰۵/۱۰/۰۶، تحلیلِ محصولِ اباوان): سایت عکسِ کالا را WebP نگه می‌دارد و تحلیلِ محصول همان فایلِ خام را می‌فرستاد. Ollama برای مدل‌های GGUF ِ بینایی
WebP را نمی‌خواند و به‌جای پیامِ خطا خودش می‌افتاد («model runner has unexpectedly stopped»): تحلیل هیچ‌وقت تمام نمی‌شد و هر تلاش سرویسِ متن را یک بار دیگر می‌انداخت.

`for_model(image)`: base64 / data-URL / بایت / مسیر ⇒ base64 ِ آماده. `for_models(images)`: همان برای فهرست.
استفاده: `services/ai/ollama.py` ⇐ `generate` (هم سرورِ همین‌جا، هم سرورِ پردازش). آزمون: `services/tests_ai_pictures.py`.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path

#: بزرگ‌ترین ضلع؛ مدل‌های بینایی خودشان عکس را تا حدودِ ۹۰۰ پیکسل کوچک می‌کنند، پس بزرگ‌تر فقط ارسال را کند می‌کند
MAX_SIDE = 1536
_READY = {"JPEG", "PNG"}


def raw_bytes(image) -> bytes:
    """بایت‌های عکس. ورودی: bytes، data-URL، مسیرِ فایل یا base64؛ خطا: ``ValueError`` وقتی هیچ‌کدام نیست."""
    if isinstance(image, (bytes, bytearray)):
        return bytes(image)
    text = str(image)
    if len(text) < 1024 and not text.startswith("data:"):
        path = Path(text)
        if path.is_file():
            return path.read_bytes()
    if text.startswith("data:") and "," in text:
        text = text.split(",", 1)[1]
    return base64.b64decode(text, validate=False)


def for_model(image) -> str:
    """یک عکس ⇒ base64 ِ JPEG/PNG. عکسِ سالم و هم‌اندازه دست نمی‌خورد؛ شفافیت روی سفید می‌نشیند (نه سیاه). خطا: ``ValueError`` برای فایلِ ناخوانا."""
    from PIL import Image, ImageOps

    raw = raw_bytes(image)
    try:
        with Image.open(io.BytesIO(raw)) as opened:
            opened.load()
            if opened.format in _READY and max(opened.size) <= MAX_SIDE:
                return base64.b64encode(raw).decode("ascii")
            img = ImageOps.exif_transpose(opened)
            if img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info:
                img = img.convert("RGBA")
                paper = Image.new("RGBA", img.size, (255, 255, 255, 255))
                img = Image.alpha_composite(paper, img)
            img = img.convert("RGB")
    except Exception as exc:  # noqa: BLE001 — هر قالبِ خراب یا ناشناخته
        raise ValueError(f"عکس خوانده نشد: {exc}") from exc
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return base64.b64encode(out.getvalue()).decode("ascii")


def for_models(images) -> list[str]:
    """فهرستِ عکس‌ها ⇒ فهرستِ base64 ِ آماده؛ خالی ⇒ []."""
    return [for_model(i) for i in images or []]
