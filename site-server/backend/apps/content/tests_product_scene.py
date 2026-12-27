"""آزمونِ «خودِ محصول در صحنهٔ تازه»: شکلِ محصول عوض نشود، زمینه سیاه نشود، سایه زیرِ پایهٔ محصول باشد."""
import json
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


class DrawingTests(SimpleTestCase):
    """کالایی که به‌جای عکس نقشهٔ خطی دارد، و عکسی که تقریباً خالی است (اباوان، ۱۲/۲۶)."""

    def _drawing(self) -> Image.Image:
        """نقشهٔ ساختگی: چند چهارگوشِ توخالیِ مشکی روی زمینهٔ شفاف."""
        im = Image.new("RGBA", (420, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for x in range(20, 380, 72):
            d.rectangle([x, 60, x + 70, 240], outline=(0, 0, 0, 255), width=3)
        return im

    def test_a_line_drawing_stands_on_a_white_card(self):
        """آزمون: نقشه روی کارتِ مات می‌آید (کالا شفاف نیست)؛ عکسِ واقعی همان می‌ماند."""
        card = PS.drawing_card(PS.tidy(self._drawing()))
        self.assertTrue(card.info["drawing"])
        px = np.asarray(card)
        self.assertGreater((px[..., 3] > 250).mean(), 0.98)
        self.assertEqual(px[0, 0, 3], 0)                       # گوشه گرد است
        self.assertLess(px[..., :3].min(), 40)                 # خط‌ها مانده‌اند
        photo = PS.tidy(product_png())
        self.assertIsNone(PS.drawing_card(photo).info.get("drawing"))
        self.assertIsNone(PS.drawing_card(None))

    def test_an_almost_empty_photo_is_said_in_words(self):
        """آزمون: عکسی که فقط یک خط دارد پیامِ فارسی می‌گیرد؛ عکسِ سالم و عکسِ بی‌آلفا نه."""
        folder = Path(tempfile.mkdtemp())
        thin = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        ImageDraw.Draw(thin).line([(150, 10), (150, 290)], fill=(90, 90, 90, 255), width=2)
        for name, im, bad in (("thin.png", thin, True), ("ok.png", product_png(), False), ("flat.png", Image.new("RGB", (200, 200), "white"), False)):
            im.save(folder / name)
            self.assertEqual("عکسِ سالم" in PS.photo_problem(folder / name), bad, name)
        (folder / "broken.png").write_bytes(b"png")
        self.assertIn("خراب است", PS.photo_problem(folder / "broken.png"))


class SceneTests(SimpleTestCase):
    """گروهِ آزمون‌های «صحنه» — 6 آزمون."""

    def test_the_drawing_card_ends_above_the_dark_text_area(self):
        """آزمون: کارتِ سفیدِ نقشه بالاتر از سایهٔ زیرِ نوشته تمام می‌شود و از کادر بیرون نمی‌زند."""
        for size in ((1260, 900), (760, 1400)):
            card = Image.new("RGBA", size, (252, 253, 253, 255))
            card.info["drawing"] = True
            _x, y, _w, h = PS.prepare(card, (832, 1216), "POSTER").box
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(y + h, 1216 * 0.48)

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
        workshop = PS.stage_prompt("Weathered wooden workbench in a workshop, daylight from a window", "ENHANCED")      # عکسِ ۴۴: آشپزخانه شد
        self.assertIn("steel racks stacked with pipes", workshop)
        self.assertTrue(workshop.startswith("Weathered wooden workbench"))
        self.assertNotIn("steel racks", PS.stage_prompt("Marble table top in a bright cafe", "PRODUCT_SHOT"))
        self.assertIn("table top", PS.stage_prompt("", "PRODUCT_SHOT"))
        self.assertEqual(PS.stage_of_state({"location": "orchard at dawn.", "lighting": "low warm sun"}), "orchard at dawn, low warm sun")
        self.assertEqual(PS.stage_of_state(None), "")


def pipe_png(size=(1000, 110), colour=(40, 40, 42)) -> Image.Image:
    """کالای درازِ ساختگی: لولهٔ تیره با سرِ چپِ سبز و سرِ راستِ نارنجی."""
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w, h = size
    d.rectangle([10, 20, w - 10, h - 20], fill=(*colour, 255))
    d.rectangle([10, 8, 80, h - 8], fill=(20, 180, 60, 255))
    d.rectangle([w - 80, 8, w - 10, h - 8], fill=(240, 120, 20, 255))
    return im


class StudioLayersTests(SimpleTestCase):
    """لایه‌های جدا برای حرکتِ دوربین: زمینه، سایه و محصول کنارِ عکسِ استودیویی."""

    def test_a_cutout_gets_three_layers_and_a_photo_none(self):
        """عکسِ شفاف ⇒ سه فایلِ هم‌اندازه؛ در قابِ عمودی محصول بالاتر از دکمه‌های ریلز می‌ایستد. عکسِ معمولی ⇒ بی‌لایه."""
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "a.png", Path(d) / "s.jpg"
            im = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
            im.paste((60, 90, 40, 255), (60, 40, 340, 260))
            im.save(src)
            PS.studio(src, out, "reel")
            got = PS.studio_layers(out)
            self.assertEqual(sorted(got), ["cutout", "plate", "shade"])
            sizes = {Image.open(f).size for f in [*got.values(), out]}
            self.assertEqual(sizes, {(1080, 1920)})
            box = Image.open(got["cutout"]).getchannel("A").getbbox()
            self.assertLess(box[3], 1920 * 0.77)
            photo = Path(d) / "b.jpg"
            Image.new("RGB", (1200, 1200), "white").save(photo)
            self.assertEqual(PS.studio_layers(PS.studio(photo, Path(d) / "c.jpg", "reel")), {})


class LongProductTests(SimpleTestCase):
    """کالای دراز (لوله، تیپ) «از بالا» و مورب می‌خوابد؛ روی میز یک خطِ نازکِ معلق می‌شد (پوسترِ ۳۷)."""

    SIZE = (832, 1216)

    def test_only_a_lying_long_product_takes_the_overhead_view(self):
        """لوله بله؛ آبپاش و رایزرِ ایستاده نه."""
        self.assertTrue(PS.is_long(PS.tidy(pipe_png())))
        self.assertFalse(PS.is_long(PS.tidy(product_png())))
        self.assertFalse(PS.is_long(PS.tidy(pipe_png().rotate(90, expand=True))))

    def test_a_slanted_long_product_is_laid_straight(self):
        """رایزری که در عکس مورب است افقی می‌شود (و نمای «از بالا» می‌گیرد)؛ ایستاده و کالای معمولی دست نمی‌خورد."""
        pipe = PS.tidy(pipe_png())
        for turn in (25, -25, 60):
            slanted = PS.tidy(pipe_png().rotate(turn, expand=True))
            self.assertTrue(PS.is_long(PS.straight(slanted)), turn)
        self.assertEqual(PS.straight(pipe).size, pipe.size)
        upright = PS.tidy(pipe_png().rotate(90, expand=True))
        self.assertEqual(PS.straight(upright).size, upright.size)
        plain = PS.tidy(product_png())
        self.assertIs(PS.straight(plain), plain)
        self.assertIsNone(PS.straight(None))

    def test_both_ends_of_a_very_long_pipe_are_inside_the_picture_above_the_headline(self):
        """سرِ سبز و سرِ نارنجی هر دو در قاب و بالای جای تیتر دیده می‌شوند و قاب پر است."""
        prep = PS.lay(PS.tidy(pipe_png()), self.SIZE, "POSTER")
        a = np.asarray(prep.layer).astype(int)
        for name, mask in (("green", (a[..., 1] > 140) & (a[..., 0] < 90)), ("orange", (a[..., 0] > 200) & (a[..., 2] < 90))):
            ys, xs = np.nonzero(mask & (a[..., 3] > 200))
            self.assertGreater(len(ys), 1500, name)
            self.assertGreater(ys.min(), 10, name)
            self.assertLess(ys.max(), self.SIZE[1] * 0.62, name)
            self.assertGreater(xs.min(), 20, name)
            self.assertLess(xs.max(), self.SIZE[0] - 20, name)
        self.assertGreater(prep.box[3], self.SIZE[1] * 0.35)

    def test_a_moderately_long_product_is_shown_once_and_whole(self):
        """کالای نه‌چندان دراز یک بار و کامل می‌آید (هیچ لبه‌ای بریده نمی‌شود)."""
        prep = PS.lay(PS.tidy(pipe_png((600, 190))), self.SIZE, "POSTER")
        x, y, w, h = prep.box
        self.assertGreater(x, 20)
        self.assertLess(x + w, self.SIZE[0] - 20)
        self.assertGreater(w, self.SIZE[0] * 0.6)
        self.assertLess(y + h, self.SIZE[1] * 0.6)

    def test_the_surface_contrasts_with_the_product_and_keeps_the_mood(self):
        """کالای تیره روی سطحِ روشن؛ حال‌وهوای مزرعه با برگ می‌آید و صحنهٔ کارگردان (افق، میز) نه."""
        self.assertTrue(PS.is_dark(PS.tidy(pipe_png())))
        self.assertFalse(PS.is_dark(PS.tidy(pipe_png(colour=(210, 212, 215)))))
        dark = PS.flat_prompt("A wooden workbench in a green field at sunrise", True)
        self.assertIn("Pale sun-bleached wooden planks", dark)
        self.assertIn("green leaves", dark)
        self.assertNotIn("sunrise", dark)
        self.assertIn("slate", PS.flat_prompt("", False))

    def test_the_shadow_follows_the_product_and_the_pixels_stay(self):
        """سایه کنارِ خودِ لوله است و رنگِ لوله دست نمی‌خورد."""
        prep = PS.lay(PS.tidy(pipe_png()), self.SIZE, "POSTER")
        scene = Image.new("RGB", self.SIZE, (214, 205, 190))
        shaded = np.asarray(PS.cast_shadow(scene, prep)).astype(int)[..., 0]
        self.assertLess(shaded.min(), 130)
        self.assertGreater(shaded[-60:].min(), 208)              # پایینِ کادر سایه‌ای نیست
        with tempfile.TemporaryDirectory() as d:
            scene.save(Path(d) / "s.png")
            out = Image.open(PS.finish(Path(d) / "s.png", prep, Path(d) / "o.png", "POSTER"))
            solid = np.asarray(prep.layer.getchannel("A")) == 255
            diff = np.abs(np.asarray(out).astype(int) - np.asarray(prep.layer.convert("RGB")).astype(int)).max(axis=-1)
            self.assertLessEqual(int(diff[solid].max()), 1)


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


class SurfaceTests(SimpleTestCase):
    """سطحِ زیرِ محصول."""

    def test_the_front_edge_of_the_table_is_never_in_the_picture(self):
        """لولهٔ اباوان جلوتر از لبهٔ پیشخوان معلق بود (عکسِ ۴۸)."""
        from apps.content import product_scene

        for kind in ("POSTER", "PRODUCT_SHOT", "ENHANCED"):
            self.assertIn("its front edge is outside the frame", product_scene.stage_prompt("Concrete counter in a workshop", kind))


class ServicePictureTests(SimpleTestCase):
    """خدمات عکسِ کالا ندارد: طرحِ گرافیکیِ ثبت‌شده زمینهٔ تصویر نمی‌شود (تصویرِ ۴۵ چغر)."""

    def test_only_enhancing_uses_the_cover_of_a_service(self):
        from unittest import mock

        from apps.content.tasks import edits_photo

        with mock.patch("apps.shoot.plan.is_service", return_value=True):
            self.assertEqual([edits_photo(None, k) for k in ("ENHANCED", "PRODUCT_SHOT", "POSTER", "LIFESTYLE")], [True, False, False, False])
        with mock.patch("apps.shoot.plan.is_service", return_value=False):
            self.assertEqual([edits_photo(None, k) for k in ("ENHANCED", "PRODUCT_SHOT", "POSTER", "LIFESTYLE")], [True, True, True, False])


class ContrastTests(SimpleTestCase):
    """کالا در زمینه گم نمی‌شود (آبپاشِ سیاه روی بتنِ تیره، عکسِ ۵۵ اباوان)."""

    def cut(self, colour):
        """کالای یک‌رنگِ بریده. ورودی: رنگ؛ خروجی: RGBA."""
        im = Image.new("RGBA", (400, 500), (0, 0, 0, 0))
        im.paste(Image.new("RGBA", (300, 400), (*colour, 255)), (50, 50))
        return im

    def test_a_dark_product_asks_for_a_light_scene_and_the_other_way(self):
        """آزمون: واژه‌های تیره برای کالای تیره روشن می‌شوند؛ کالای سفید زمینهٔ سایه‌دار می‌گیرد؛ کالای میانه همان صحنه را."""
        self.assertEqual(PS.contrasting("Dark grey concrete surface", 40), "light grey concrete surface, bright airy light-toned backdrop")
        self.assertIn("mid-grey marble", PS.contrasting("white marble table", 240))
        self.assertEqual(PS.contrasting("Dark walnut table", 140), "Dark walnut table")
        self.assertEqual(PS.contrasting("", 40), "")

    def test_a_product_lost_in_its_background_is_seen(self):
        """آزمون: سیاه روی سیاه گم است؛ سیاه روی خاکستریِ روشن و آبی روی خاکستریِ هم‌روشنایی نه."""
        prep = PS.prepare(self.cut((35, 35, 38)), (512, 512), "ENHANCED")
        self.assertFalse(PS.stands_out(Image.new("RGB", (512, 512), (28, 30, 32)), prep))
        self.assertTrue(PS.stands_out(Image.new("RGB", (512, 512), (190, 190, 190)), prep))
        blue = PS.prepare(self.cut((30, 90, 200)), (512, 512), "ENHANCED")
        self.assertTrue(PS.stands_out(Image.new("RGB", (512, 512), (95, 95, 95)), blue))

    def test_the_scene_is_made_once_more_when_the_product_is_lost(self):
        """آزمون: بارِ اول گم بود ⇒ یک بار دیگر با زمینهٔ روشن؛ بارِ دوم هر چه بود می‌ماند."""
        asked = []

        def generate(graph, out_dir, filename):
            asked.append(json.dumps(graph))
            path = Path(out_dir) / filename
            Image.new("RGB", (512, 512), (30, 30, 30) if len(asked) == 1 else (200, 200, 200)).save(path)
            return path

        with tempfile.TemporaryDirectory() as d:
            PS.render(SimpleNamespace(generate=generate), PS.tidy(self.cut((35, 35, 38))), "Concrete surface", "ENHANCED", (512, 512), d, 7, "t")
        self.assertEqual(len(asked), 2)
        self.assertIn("light grey studio backdrop", asked[1])
