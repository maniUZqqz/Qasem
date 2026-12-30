"""آزمونِ کارتِ پایانیِ ویدیو و «لحنِ پیشنهادی» با ffmpeg ِ واقعی (بی کارتِ گرافیک و بی پایگاهِ داده)."""
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from django.test import SimpleTestCase, override_settings
from PIL import Image

from services.audio import tone
from services.video import endcard
from services.video.ffmpeg import FFMPEG, VIDEO_DELIVERY, _run, concat_audio, make_silence, mix_audio, probe_video

STORE = NS(name="فروشگاهِ آزمون", profile=NS(brand_colors={}, voice_profile={}), logo=None)


class EndCardTests(SimpleTestCase):
    """ویدیوی ساختگی + عکسِ ساختگی ⇒ ویدیوی بلندتر با همان اندازه و نرخ."""

    def setUp(self):
        """یک ویدیوی دو ثانیه‌ایِ ۳۲ قابی و یک عکس؛ شناسهٔ فروشگاه بی پایگاهِ داده."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.video = self.d / "v.mp4"
        _run([FFMPEG, "-y", "-f", "lavfi", "-i", "color=c=navy:s=360x640:r=32:d=2", *VIDEO_DELIVERY, str(self.video)])
        self.photo = self.d / "p.jpg"
        Image.new("RGB", (800, 600), (200, 40, 40)).save(self.photo)
        self.product = NS(name="کفشِ پیاده‌روی", price=1250000, kind="", category="", attributes={}, brand="")
        for name, value in (("contact_line", "shop.example"), ("store_logo", None), ("brand_color", (90, 60, 200))):
            p = mock.patch("apps.shoot.poster." + name, return_value=value)
            p.start()
            self.addCleanup(p.stop)

    def add(self, **kw):
        """کارت را با عکس (یا آنچه داده شد) می‌چسباند."""
        return endcard.append(self.video, self.product, STORE, cta="همین حالا سفارش بدهید",
                              **{"photo_path": self.photo, "out_path": self.d / "out.mp4", **kw})

    def test_the_card_is_added_at_the_end_with_the_same_size_and_rate(self):
        """آزمون: طول ۲٫۶ ثانیه بیشتر، اندازه و نرخ همان."""
        out, rec = self.add()
        a, b = probe_video(self.video), probe_video(out)
        self.assertTrue(rec["ok"], rec)
        self.assertAlmostEqual(b["duration"] - a["duration"], endcard.SECONDS, delta=0.1)
        self.assertEqual((a["width"], a["height"], a["fps_text"]), (b["width"], b["height"], b["fps_text"]))
        self.assertFalse(list(self.d.glob("*_card")), "work folder left behind")

    def test_the_narration_reaches_the_end_and_does_not_cut_the_card(self):
        """آزمون: گفتار + سکوتِ هم‌اندازهٔ کارت ⇒ میکس کارت را نمی‌بُرد."""
        out, rec = self.add()
        voice = concat_audio([make_silence(2.0, self.d / "a.m4a"), make_silence(rec["seconds"], self.d / "b.m4a")], self.d / "v.m4a")
        mixed = mix_audio(out, voice, self.d / "mixed.mp4")
        self.assertAlmostEqual(probe_video(mixed)["duration"], probe_video(out)["duration"], delta=0.15)

    def test_without_a_photo_or_with_a_failure_the_video_stays_as_it_was(self):
        """آزمون: بی عکس یا با خطا همان ویدیو برمی‌گردد."""
        self.assertEqual(self.add(photo_path=None)[0], self.video)
        with mock.patch.object(endcard, "draw", side_effect=RuntimeError("boom")):
            out, rec = self.add()
        self.assertEqual((out, rec["ok"]), (self.video, False))

    def test_words_come_from_the_shop_only(self):
        """آزمون: قیمتِ خالی ساخته نمی‌شود و دعوتِ خیلی بلند جایش را به دعوتِ معمول می‌دهد."""
        t = endcard.texts(self.product, STORE, "سفارش بدهید")
        self.assertEqual((t["title"], t["price"], t["cta"], t["contact"]), ("کفشِ پیاده‌روی", "۱٬۲۵۰٬۰۰۰ تومان", "سفارش بدهید", "shop.example"))
        self.product.price = None
        t = endcard.texts(self.product, STORE, "خیلی " * 30)
        self.assertEqual(t["price"], "")
        self.assertLessEqual(len(t["cta"]), 40)

    def test_the_words_stay_inside_a_wide_frame(self):
        """آزمون: در قابِ افقی دکمه و راهِ تماس از پایین بیرون نمی‌زنند (طرحِ پوستر عمودی است؛ `poster.compose_any`)."""
        from PIL import ImageChops

        from apps.shoot import poster

        photo = Image.new("RGB", (800, 600), (200, 40, 40))
        words = {"title": "کفشِ پیاده‌روی", "features": [], "price": "۱٬۲۵۰٬۰۰۰ تومان", "cta": "همین حالا سفارش بدهید", "contact": "shop.example"}
        for size in ((1280, 720), (720, 1280), (1080, 1080)):
            full = poster.compose_any(photo, size=size, template="bold", texts=words)
            self.assertEqual(full.size, size)
            box = ImageChops.difference(full, poster.compose_any(photo, size=size, template="bold", texts={**words, "contact": ""})).getbbox()
            self.assertLess(box[3], size[1] - 8, size)

    def test_a_cut_out_photo_does_not_get_a_black_box(self):
        """آزمون: عکسِ بی‌پس‌زمینه خودش برشِ کالاست؛ عکسِ معمولی نه."""
        from apps.shoot import poster

        cut = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
        cut.paste((200, 40, 40, 255), (200, 200, 400, 400))
        cut.save(self.d / "cut.png")
        with mock.patch.object(poster, "compose_any", wraps=poster.compose_any) as made:
            endcard.draw(self.d / "cut.png", (360, 640), self.product, STORE, "", self.d / "c1.png")
            endcard.draw(self.photo, (360, 640), self.product, STORE, "", self.d / "c2.png")
        self.assertEqual([c.kwargs["cutout"] is not None for c in made.call_args_list], [True, False])

    def test_the_shop_can_say_no(self):
        """آزمون: کلیدِ کلی و انتخابِ همان ویدیو."""
        from django.conf import settings

        with override_settings(UPMARKET_AI={**settings.UPMARKET_AI, "VIDEO_END_CARD": True}):
            self.assertTrue(endcard.wanted({}))
            self.assertFalse(endcard.wanted({"end_card": False}))
        with override_settings(UPMARKET_AI={**settings.UPMARKET_AI, "VIDEO_END_CARD": False}):
            self.assertFalse(endcard.wanted({"end_card": True}))


class ToneFromTextTests(SimpleTestCase):
    """دکمهٔ «لحنِ پیشنهادی»: از روی واژه‌های خودِ متن."""

    def test_the_text_decides_when_nothing_else_does(self):
        """آزمون: «تخفیف» پرهیجان، «آموزش» آرام؛ تکهٔ واژه حساب نیست؛ ستونِ محتوایی مقدم است."""
        self.assertEqual(tone.suggest("voiceover", text="تا جمعه تخفیف داریم")[0], "promo_hype")
        key, why = tone.suggest("voiceover", text="در این آموزش یک نکته می‌گوییم")
        self.assertEqual(key, "calm_assured")
        self.assertIn("آموزش", why)
        self.assertEqual(tone.suggest("voiceover", text="او خبره است")[0], tone.KIND_TONE["voiceover"])
        self.assertEqual(tone.suggest("voiceover", "داستان مشتری", text="تخفیف")[0], "storyteller")


class FilmColourTests(SimpleTestCase):
    """رنگِ فیلمِ ساختهٔ خودمان روی گوشی همان رنگِ عکس است: از صحنهٔ خام تا پرداخت و کارتِ پایانی."""

    GREEN = (40, 150, 60)

    def on_a_phone(self, path, at: float) -> list[int]:
        """رنگِ میانگینِ یک قاب آن‌طور که گوشی می‌خواند: برچسبِ فایل، و بی‌برچسبِ ۷۲۰ به بالا یعنی BT.709."""
        import subprocess

        import numpy as np

        from services.editing import sourcecolour

        c = sourcecolour.info(path)
        matrix = "bt709" if c["space"] == "bt709" or (not c["space"] and c["lines"] >= 700) else "bt601"
        raw = subprocess.run([FFMPEG, "-v", "error", "-ss", str(at), "-i", str(path), "-frames:v", "1", "-vf",
                              f"scale=in_color_matrix={matrix}:in_range=tv,format=rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        return [int(round(float(x))) for x in np.frombuffer(raw, np.uint8).reshape(-1, 3).mean(0)]

    def test_the_green_of_the_scene_is_the_green_of_the_finished_film_and_of_its_end_card(self):
        """آزمون: پیش از این سبز ۱۹ پله جابه‌جا می‌شد."""
        from services.video import enhance

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            Image.new("RGB", (240, 416), self.GREEN).save(d / "k.png")
            _run([FFMPEG, "-y", "-loop", "1", "-framerate", "16", "-i", str(d / "k.png"), "-t", "1", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", str(d / "raw.mp4")])
            cfg = {**enhance.config(), "enabled": True, "interpolation": "off", "short_side": 720, "long_side": 1280}
            done = enhance.enhance(d / "raw.mp4", d / "hd.mp4", cfg=cfg)
            self.assertTrue(done.ok, done.note)
            for got, want in zip(self.on_a_phone(done.path, 0.5), self.GREEN):
                self.assertAlmostEqual(got, want, delta=6)
            with mock.patch.object(endcard, "draw", side_effect=lambda photo, size, product, store, cta, out: (Image.new("RGB", size, self.GREEN).save(out), Path(out))[1]):
                film, rec = endcard.append(done.path, None, None, photo_path=d / "k.png", out_path=d / "out.mp4")
            self.assertTrue(rec["ok"], rec)
            for got, want in zip(self.on_a_phone(film, probe_video(film)["duration"] - 0.3), self.GREEN):
                self.assertAlmostEqual(got, want, delta=6)
