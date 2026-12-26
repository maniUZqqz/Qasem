"""آزمونِ «خودِ محصول در صحنهٔ تازه»: شکلِ محصول عوض نشود، زمینه سیاه نشود، سایه زیرِ پایهٔ محصول باشد."""
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np
from django.test import SimpleTestCase, override_settings
from PIL import Image, ImageDraw

from apps.content import product_scene as PS
from services.imaging.preprocess import flatten, prepare_source_image


def product_png(size=(400, 300)) -> Image.Image:
    """کالای ساختگی: قرمز، پایهٔ باریک و بازوی بلند، روی زمینهٔ شفاف با آشغالِ سیاه زیرِ آلفای صفر."""
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([60, 40, 340, 110], fill=(200, 30, 30, 255))
    d.rectangle([80, 110, 150, 280], fill=(200, 30, 30, 255))
    return im


class CutoutTests(SimpleTestCase):
    """گروهِ آزمون‌های «برش» — 4 آزمون."""

    def test_transparent_photo_is_recognised_and_trimmed(self):
        """آزمون: آلفای خودِ عکس به کار می‌رود و حاشیهٔ خالی می‌رود."""
        im = product_png()
        self.assertTrue(PS.has_alpha(im))
        self.assertFalse(PS.has_alpha(im.convert("RGB")))
        cut = PS.tidy(im)
        self.assertLessEqual(cut.width, 283)
        self.assertGreaterEqual(cut.width, 278)

    def test_an_opaque_rgba_photo_is_not_a_cutout(self):
        """آزمون: RGBA ِ کاملاً مات «بریده» نیست؛ عکسِ خالی هم چیزی نمی‌دهد."""
        self.assertFalse(PS.has_alpha(Image.new("RGBA", (50, 50), (1, 2, 3, 255))))
        self.assertIsNone(PS.tidy(Image.new("RGBA", (200, 200), (0, 0, 0, 0))))

    def test_the_edge_has_no_foreign_colour(self):
        """آزمون: رنگِ لبهٔ نیمه‌شفاف از خودِ محصول است، نه سیاه یا سفیدِ زمینه."""
        im = product_png().resize((200, 150), Image.Resampling.BILINEAR)
        cut = np.asarray(PS.tidy(im)).astype(int)
        half = (cut[..., 3] > 60) & (cut[..., 3] < 230)
        self.assertTrue(half.any())
        self.assertGreater(cut[half][:, 0].min(), 150)

    @override_settings(MEDIA_ROOT=tempfile.mkdtemp())
    def test_a_plain_photo_without_a_ready_node_gives_none(self):
        """آزمون: عکسِ معمولی و سرورِ پردازشِ ناآماده ⇒ None (مسیرِ قدیمی)؛ فایلِ خراب هم کار را نمی‌خواباند."""
        p = Path(tempfile.mkdtemp()) / "a.jpg"
        Image.new("RGB", (300, 300), "white").save(p)
        with mock.patch("apps.compute.matting.status", return_value={"models": {}}):
            self.assertIsNone(PS.cutout(p))
        p.write_bytes(b"not a picture")
        self.assertIsNone(PS.cutout(p))


class SceneTests(SimpleTestCase):
    """گروهِ آزمون‌های «صحنه» — 5 آزمون."""

    def test_the_product_sits_inside_the_frame_for_every_kind(self):
        """آزمون: محصول در هر نوع کامل داخلِ کادر است؛ در پوستر جای نوشتهٔ پایین خالی می‌ماند."""
        for cut in (PS.tidy(product_png()), PS.tidy(product_png((1400, 300)).resize((1400, 60)))):
            for kind, size in (("PRODUCT_SHOT", (1024, 1024)), ("ENHANCED", (1024, 1024)), ("POSTER", (832, 1216)), ("VIDEO", (832, 480))):
                x, y, w, h = PS.prepare(cut, size, kind).box
                self.assertTrue(x >= 0 and y >= 0 and x + w <= size[0] and y + h <= size[1], (kind, x, y, w, h))
                if kind == "POSTER":
                    self.assertLess(y + h, size[1] * 0.70)

    def test_a_small_photo_is_not_blown_up(self):
        """آزمون: عکسِ کوچک بیش از سقف بزرگ نمی‌شود."""
        cut = PS.tidy(product_png())
        _, _, w, _ = PS.prepare(cut.resize((100, 80)), (1024, 1024), "PRODUCT_SHOT").box
        self.assertLessEqual(w, 100 * PS.MAX_UPSCALE + 1)

    def test_the_shadow_is_under_the_foot_only(self):
        """آزمون: زیرِ پایهٔ محصول تیره است و زیرِ بازوی آویزان روشن می‌ماند."""
        prep = PS.prepare(PS.tidy(product_png()), (1024, 1024), "PRODUCT_SHOT")
        x, y, w, h = prep.box
        row = np.asarray(PS.cast_shadow(Image.new("RGB", (1024, 1024), (200, 200, 200)), prep).convert("L")).astype(int)[y + h + 5]
        self.assertLess(row[x + int(w * 0.18)], row[x + int(w * 0.85)] - 40)

    def test_the_real_pixels_come_back_whatever_the_model_drew(self):
        """آزمون: خروجیِ مدل هر چه باشد، داخلِ محصول همان رنگِ عکسِ فروشگاه است و دورش صحنه."""
        prep = PS.prepare(PS.tidy(product_png()), (512, 512), "PRODUCT_SHOT")
        d = Path(tempfile.mkdtemp())
        Image.new("RGB", (512, 512), (10, 200, 10)).save(d / "raw.png")
        out = Image.open(PS.finish(d / "raw.png", prep, d / "x.png"))
        x, y, w, h = prep.box
        r, g, b = out.getpixel((x + w // 2, y + h // 10))
        self.assertTrue(r > 180 and g < 60, (r, g, b))
        self.assertEqual(out.getpixel((3, 3)), (10, 200, 10))

    def test_the_model_is_asked_for_an_empty_stage(self):
        """آزمون: به مدل فقط صحنهٔ خالی گفته می‌شود؛ یک فایلِ نهایی می‌ماند."""
        d = Path(tempfile.mkdtemp())
        seen = {}

        def generate(graph, out_dir, filename=None):
            """خروجیِ ساختگیِ مدل."""
            seen["graph"] = str(graph)
            p = Path(out_dir) / filename
            Image.new("RGB", (1024, 1024), (90, 120, 60)).save(p)
            return p

        out = PS.render(SimpleNamespace(generate=generate), PS.tidy(product_png()), "Wooden table at a wheat field", "PRODUCT_SHOT", (1024, 1024), d, 7, "t")
        self.assertIn("Wooden table at a wheat field", seen["graph"])
        self.assertIn("nothing stands on it", seen["graph"])
        self.assertEqual([p.name for p in d.iterdir()], ["t.png"])
        self.assertEqual(Image.open(out).size, (1024, 1024))

    def test_the_stage_has_a_default_and_comes_from_the_scene_state(self):
        """آزمون: بی‌توصیف ⇒ صحنهٔ پیش‌فرض؛ در ویدیو مکان و نورِ همان صحنه."""
        self.assertIn("studio backdrop", PS.stage_prompt("", "ENHANCED"))
        self.assertIn("table top", PS.stage_prompt("", "PRODUCT_SHOT"))
        self.assertEqual(PS.stage_of_state({"location": "orchard at dawn.", "lighting": "low warm sun"}), "orchard at dawn, low warm sun")
        self.assertEqual(PS.stage_of_state(None), "")


class FlattenTests(SimpleTestCase):
    """گروهِ آزمون‌های «زمینهٔ سیاه» — 1 آزمون."""

    def test_a_transparent_photo_never_becomes_black(self):
        """آزمون: زمینهٔ شفاف روشن می‌شود، هم در flatten هم در عکسِ آماده‌شده برای مدل."""
        im = product_png()
        self.assertGreater(min(flatten(im).getpixel((5, 5))), 200)
        d = Path(tempfile.mkdtemp())
        im.save(d / "a.png")
        out = Image.open(prepare_source_image(d / "a.png", d / "b.png", 512, 512))
        self.assertGreater(min(out.getpixel((4, 4))), 180)


class StudioTests(SimpleTestCase):
    """زمینهٔ استودیویی برای ابزاری که شفافیت را نمی‌فهمد: نه سیاه، نه کوچک (حرکتِ دوربین روی آبپاشِ اباوان، ۱۴۰۵/۱۰/۰۵)."""

    def _save(self, im, name):
        """عکس را در پوشهٔ موقت می‌گذارد و مسیرش را می‌دهد."""
        p = Path(tempfile.mkdtemp()) / name
        im.save(p)
        return p

    def test_transparent_product_gets_a_bright_backdrop_and_its_own_colour(self):
        """آزمون: گوشه‌ها روشن، محصول به رنگِ خودش، کوتاه‌ترین ضلع ۱۰۸۰."""
        p = self._save(product_png(), "a.png")
        out = PS.studio(p, p.with_name("s.jpg"), "9:16")
        im = np.asarray(Image.open(out).convert("RGB")).astype(int)
        self.assertEqual(im.shape[:2], (1920, 1080))
        self.assertGreater(min(im[5, 5].min(), im[5, -5].min(), im[-5, 5].min()), 150)
        red = (im[..., 0] > 170) & (im[..., 1] < 70)
        self.assertGreater(red.mean(), 0.05)

    def test_small_photo_grows_and_a_good_one_is_untouched(self):
        """آزمون: عکسِ کوچکِ معمولی بزرگ می‌شود؛ عکسِ خوب همان مسیر را برمی‌گرداند."""
        small = self._save(Image.new("RGB", (546, 432), "teal"), "b.jpg")
        self.assertEqual(min(Image.open(PS.studio(small, small.with_name("s.jpg"))).size), 1080)
        good = self._save(Image.new("RGB", (1440, 1920), "teal"), "c.jpg")
        self.assertEqual(PS.studio(good, good.with_name("s.jpg")), good)

    @override_settings(MEDIA_ROOT=tempfile.mkdtemp())
    def test_a_broken_file_goes_through_unchanged(self):
        """آزمون: زمینه‌سازی هرگز خودِ کار را نمی‌خواباند."""
        p = Path(tempfile.mkdtemp()) / "x.png"
        p.write_bytes(b"no")
        self.assertEqual(PS.studio_source(p), p)
