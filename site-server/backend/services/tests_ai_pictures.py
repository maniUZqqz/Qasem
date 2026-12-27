# -*- coding: utf-8 -*-
"""آزمونِ «عکسِ مدلِ بینایی همیشه خواندنی است» (services/ai/pictures.py) و استفاده‌اش در OllamaProvider."""
import base64
import io
from unittest import mock

from django.test import SimpleTestCase
from PIL import Image

from services.ai import ollama, pictures


def picture(fmt, size=(80, 60), mode="RGB", colour=(200, 30, 30)) -> str:
    """عکسِ نمونه با قالبِ خواسته‌شده (base64)."""
    out = io.BytesIO()
    Image.new(mode, size, colour).save(out, fmt)
    return base64.b64encode(out.getvalue()).decode("ascii")


def opened(b64) -> Image.Image:
    """base64 ⇒ تصویر."""
    return Image.open(io.BytesIO(base64.b64decode(b64)))


class PictureTests(SimpleTestCase):
    """تبدیلِ عکس — ۳ آزمون."""

    def test_webp_with_transparency_becomes_a_jpeg_on_white(self):
        """آزمون: WebP ِ شفافِ عکسِ کالا JPEG می‌شود و جای خالی‌اش سفید است، نه سیاه."""
        img = opened(pictures.for_model(picture("WEBP", mode="RGBA", colour=(0, 0, 0, 0))))
        self.assertEqual((img.format, img.size), ("JPEG", (80, 60)))
        self.assertGreater(min(img.convert("RGB").getpixel((40, 30))), 250)

    def test_a_ready_picture_is_untouched_and_a_huge_one_is_made_smaller(self):
        """آزمون: JPEG ِ معمولی همان می‌ماند؛ عکسِ ۴۰۰۰ پیکسلی کوچک می‌شود؛ data-URL هم پذیرفته است."""
        ready = picture("JPEG")
        self.assertEqual(pictures.for_model(ready), ready)
        self.assertEqual(pictures.for_model("data:image/jpeg;base64," + ready), ready)
        self.assertEqual(max(opened(pictures.for_model(picture("JPEG", (4000, 200)))).size), pictures.MAX_SIDE)

    def test_the_provider_sends_only_readable_pictures(self):
        """آزمون: ارائه‌دهندهٔ Ollama عکس را پیش از فرستادن آماده می‌کند و برای فایلِ خراب خطای روشن می‌دهد (سرویس نمی‌افتد)."""
        prov = ollama.OllamaProvider(base_url="http://127.0.0.1:9")
        reply = mock.Mock(status_code=200, headers={})
        reply.json.return_value = {"response": "ok", "done": True}
        with mock.patch.object(ollama.requests, "post", return_value=reply) as post, mock.patch.object(ollama, "is_listening", return_value=True, create=True):
            try:
                prov.generate("m", "p", images=[picture("WEBP")])
            except ollama.OllamaError:
                pass
        sent = post.call_args.kwargs["json"]["images"][0]
        self.assertEqual(opened(sent).format, "JPEG")
        with self.assertRaises(ollama.OllamaError):
            prov.generate("m", "p", images=[base64.b64encode(b"not a picture").decode()])
