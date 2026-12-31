"""عکسی که مدلِ بینایی فقط نگاهش می‌کند سبک به سیستمِ پردازش می‌رود (``services/ai/glance.py``)."""
import io
import tempfile
from pathlib import Path

from django.test import SimpleTestCase
from PIL import Image

from services.ai import glance, ollama_remote


def _png(size=(1080, 1920), mode="RGB"):
    """عکسی با جزئیات (نویزِ نرم)، تا PNG اش مثلِ قابِ واقعی سنگین باشد."""
    im = Image.effect_noise((size[0] // 4, size[1] // 4), 60).resize(size).convert(mode)
    if mode == "RGBA":
        im.putalpha(Image.new("L", size, 0))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


class GlanceTests(SimpleTestCase):
    """اندازهٔ درست برای هر مدل؛ چیزی که عکس نیست دست نمی‌خورد."""

    def test_a_frame_for_gemma_is_small(self):
        """Gemma بیشتر از ۱۰۲۴ نقطه لازم ندارد؛ مدلی که ریزنوشته می‌خواند ۱۶۰۰."""
        raw = _png()
        said = glance.small(raw, "gemma3:12b-vision")
        self.assertLess(len(said), len(raw) // 4)
        self.assertEqual(Image.open(io.BytesIO(said)).size, (576, 1024))
        self.assertEqual(max(Image.open(io.BytesIO(glance.small(raw, "qwen3-vl:30b"))).size), 1600)

    def test_a_cut_out_product_lies_on_white(self):
        """زمینهٔ شفاف سفید می‌شود، نه سیاه."""
        self.assertEqual(Image.open(io.BytesIO(glance.small(_png(mode="RGBA"), "gemma3"))).getpixel((5, 5)), (255, 255, 255))

    def test_what_is_no_picture_goes_as_it_is(self):
        """بایتِ نامعلوم، و عکسی که سبک‌تر نمی‌شود."""
        self.assertEqual(glance.small(b"not a picture", "gemma3"), b"not a picture")
        tiny = glance.small(_png((64, 64)), "gemma3")
        self.assertLessEqual(len(glance.small(tiny, "gemma3")), len(tiny))

    def test_the_job_carries_the_small_ones(self):
        """فایلِ ورودیِ کار همان عکسِ سبک است و پسوندش با محتوا می‌خواند."""
        with tempfile.TemporaryDirectory() as d:
            files = ollama_remote._materialize_images([_png(), b"xx"], Path(d), "gemma3:12b")
            self.assertEqual(sorted(files), ["image_1.jpg", "image_2.bin"])
            self.assertLess(Path(files["image_1.jpg"]).stat().st_size, 400_000)
