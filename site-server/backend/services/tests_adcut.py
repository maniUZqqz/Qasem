"""«تبلیغ از فیلمِ واقعی»: موتورِ برش روی ضرب، قاب‌های بی‌پرشِ سیاه، رنگِ یکسانِ منبع‌های جورواجور، کادری که محصول را نمی‌اندازد بیرون.

Every test here is a failure that was SEEN in a real advert made of six real takes (1405/10/09)."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from django.test import SimpleTestCase

from services.editing import compose, export, media_cache, reframe, sourcecolour, titles
from services.editing import timeline as tl
from services.editing.director import adcut, footage
from services.editing.director import projectops as ops
from services.editing.director.brief import labelled
from services.video.ffmpeg import FFMPEG
from unittest import skipUnless

HAVE_FFMPEG = shutil.which(FFMPEG) is not None
PATCHES = [(200, 30, 30), (30, 160, 50), (240, 200, 20), (30, 60, 190), (222, 170, 140), (128, 128, 128)]


def sh(*args) -> subprocess.CompletedProcess:
    """یک دستورِ ffmpeg؛ خطا ⇒ استثنا با متنِ خودش."""
    done = subprocess.run([FFMPEG, "-hide_banner", "-nostats", *map(str, args)], capture_output=True)
    if done.returncode:
        raise AssertionError(done.stderr.decode("utf-8", "replace")[-600:])
    return done


class BeatTests(SimpleTestCase):
    """برش‌ها روی ضربِ خودِ آهنگ و مجموعشان درست به اندازهٔ خواسته‌شده."""

    def test_the_grid_follows_the_songs_own_pulse(self):
        """ضربِ هر آهنگ از نبضِ خودش می‌آید؛ شروع روی یک ضرب است و جا برای کلِ فیلم می‌ماند."""
        beat = 0.4762
        row = {"grid": [round(0.31 + i * beat + (0.004 if i % 3 else -0.004), 3) for i in range(120)], "beats": [20 + i * 0.1 for i in range(60)], "duration": 58.0}
        g = adcut.beat_grid(row, 15.0, "fast")
        self.assertAlmostEqual(g["beat"], beat, places=3)
        off = (g["start"] - 0.31) / beat
        self.assertLess(abs(off - round(off)), 0.05)
        self.assertLessEqual(g["start"] + 15.0, 58.0)
        self.assertFalse(adcut.beat_grid({"grid": [1, 2]}, 15, "fast")["music"])

    def test_lengths_fill_the_film_exactly_and_no_shot_is_a_flash(self):
        """جمعِ طول‌ها = فیلم (تا نیم ضرب) و هیچ نمایی از ۰٫۸۵ ثانیه کوتاه‌تر نیست."""
        for pace in ("fast", "normal", "slow"):
            for beat in (0.37, 0.4762, 0.66, 0.93):
                for most in (2, 5, 12):
                    out = adcut.lengths(12.3, beat, pace, most)
                    self.assertLessEqual(abs(sum(out) - 12.3), beat / 2 + 0.01, (pace, beat, most, out))
                    self.assertLessEqual(len(out), most)
                    self.assertGreaterEqual(min(out), adcut.MIN_SHOT - 0.01)

    @skipUnless(HAVE_FFMPEG, "ffmpeg لازم است")
    def test_a_syncopated_song_keeps_its_real_tempo(self):
        """آهنگی که تأکیدهایش بیرون از ضرب است ۸۶ خوانده می‌شد؛ ۱۲۶ است."""
        sr, bpm = 22050, 126.0
        x = np.zeros(int(sr * 14))
        tick = lambda f, d: np.sin(2 * np.pi * f * np.arange(int(sr * d)) / sr) * np.exp(-np.arange(int(sr * d)) / (sr * d / 5))      # noqa: E731
        step = 60 / bpm
        for i in range(int(14 / step) - 1):
            for at, f, amp in ((i * step, 60, 1.0), ((i + 0.5) * step, 5000, 0.35), ((i // 4) * 4 * step + (0, 1.5, 3, 3)[i % 4] * step, 900, 0.8)):
                a, w = int(at * sr), tick(f, 0.09) * amp
                x[a:a + len(w)] += w[: max(0, len(x) - a)]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "s.wav"
            import wave

            with wave.open(str(f), "wb") as w:
                w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
                w.writeframes((np.clip(x * 0.6, -1, 1) * 32767).astype("<i2").tobytes())
            got = media_cache.beats(str(f))
        self.assertAlmostEqual(got["bpm"], bpm, delta=1.5)
        gaps = np.diff(got["grid"])
        self.assertLess(float(np.std(gaps)), 0.03)


class ShotListTests(SimpleTestCase):
    """چیدمانِ نماها: زیباترین اول، بی‌تکرار، برداشتِ خراب بیرون."""

    @staticmethod
    def take(beauty, secs=8.0, fps=30.0):
        """یک برداشتِ ساختگی با زیباییِ یکنواخت."""
        look = [{"t": i * 0.5, "beauty": beauty, "colour": .5, "light": .6, "sharp": .5, "move": .3, "shake": 0, "cx": .5, "cy": .5, "top": .1, "low": .2} for i in range(int(secs * 2))]
        return {"kind": "video", "look": look, "duration": secs, "fps": fps, "width": 1920, "height": 1080}

    def test_best_first_nothing_twice_and_the_bad_take_left_out(self):
        """زیباترین برداشت شروع می‌کند، هیچ ثانیه‌ای دو بار نمی‌آید و برداشتِ خیلی بد کنار می‌رود."""
        an = {"by_ref": {"a": self.take(.55), "b": self.take(.8), "c": self.take(.6), "d": self.take(.5), "bad": self.take(.12)}}
        shots = adcut.shot_list(an, ["a", "b", "c", "d", "bad"], 9.0, pace="fast", grid={"beat": 0.5, "start": 0, "music": True})
        self.assertEqual(shots[0]["ref"], "b")
        self.assertNotIn("bad", {s["ref"] for s in shots})
        self.assertTrue(all(x["ref"] != y["ref"] for x, y in zip(shots, shots[1:])), "two shots of one take never touch")
        for i, x in enumerate(shots):
            for y in shots[i + 1:]:
                self.assertFalse(x["ref"] == y["ref"] and x["start"] < y["end"] - 0.01 and y["start"] < x["end"] - 0.01)
        self.assertAlmostEqual(sum(s["seconds"] for s in shots), 9.0, delta=0.3)
        again = [s for i, s in enumerate(shots) if s["ref"] in {p["ref"] for p in shots[:i]}]
        self.assertTrue(all(s["zoom"] > 1.2 for s in again), "a take comes back only as another framing")

    def test_slow_motion_only_from_real_frames(self):
        """آهستهٔ ۰٫۵ فقط برای فیلمِ ۵۰ قاب به بالا."""
        grid = {"beat": 0.5, "start": 0, "music": True}
        for fps, slow in ((30.0, False), (59.94, True)):
            an = {"by_ref": {k: self.take(.6, fps=fps) for k in "abc"}}
            self.assertEqual(any(s["speed"] < 1 for s in adcut.shot_list(an, list("abc"), 8.0, pace="fast", grid=grid)), slow)

    def test_no_measured_footage_means_the_ordinary_recipe(self):
        """بی سنجش ⇒ فهرستِ خالی، نه خطا."""
        self.assertEqual(adcut.shot_list({"by_ref": {"a": {"kind": "video"}}}, ["a"], 8.0), [])


class WindowTests(SimpleTestCase):
    """کادرِ عمودی محصول را نمی‌اندازد بیرون."""

    @staticmethod
    def moving(cx, spread=0.2, n=10):
        """نمونه‌های «چیزی تکان خورد» دورِ `cx`."""
        return [{"cx": cx, "cy": 0.5, "engine": "motion", "spread": spread} for _ in range(n)]

    def test_a_tight_window_leaves_the_middle_less(self):
        """آب به راست می‌پاشد؛ خودِ آب‌پاش وسط است و در کادرِ بسته هم داخل می‌ماند."""
        for w in (0.316, 0.23):
            cx = reframe.settle(self.moving(0.73), (w, 0.72))[0]["cx"]
            self.assertGreater(cx, 0.5)
            self.assertLess(abs(0.5 - cx) / w, 0.25, "the thing in the middle stays well inside the window")

    def test_something_that_walks_is_followed(self):
        """یک چیزِ جمع‌وجور که از قاب می‌گذرد دنبال می‌شود."""
        walk = [{"cx": 0.2 + 0.06 * i, "cy": 0.5, "engine": "motion", "spread": 0.05} for i in range(10)]
        self.assertEqual(reframe.settle(walk, (0.316, 1.0)), walk)

    def test_faces_are_left_to_the_face_rules(self):
        """چهره هست ⇒ دست نمی‌خورد."""
        rows = [{"cx": 0.8, "cy": 0.4, "engine": "face"}] * 4
        self.assertEqual(reframe.settle(rows, (0.3, 1.0)), rows)


class WordsTests(SimpleTestCase):
    """متنِ روی فیلم."""

    def test_long_words_get_smaller_instead_of_leaving_the_frame(self):
        """متنِ بلند ریزتر می‌شود و از عرضِ قاب بیرون نمی‌زند."""
        short = titles.fit_size("نصبِ آسان", 7.6, 1080, 1920, font="vazir_black", share=0.84, lines=1)
        long = titles.fit_size("نصبِ آسان در چند دقیقه بی هیچ ابزاری", 7.6, 1080, 1920, font="vazir_black", share=0.84, lines=1)
        self.assertLess(long, short)
        em = long / 100 * 1920
        self.assertLessEqual(titles._text_width("نصبِ آسان در چند دقیقه بی هیچ ابزاری", em, titles.FONTS["vazir_black"]), 0.845 * 1080)


@skipUnless(HAVE_FFMPEG, "ffmpeg لازم است")
class FilmTests(SimpleTestCase):
    """رندرِ واقعی: قابِ سیاه و رنگ."""

    @classmethod
    def setUpClass(cls):
        """منبع‌ها یک بار ساخته می‌شوند."""
        super().setUpClass()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        for r in (25, 30, 60):
            sh("-y", "-f", "lavfi", "-i", f"testsrc2=s=320x180:r={r}:d=3,eq=brightness=0.2", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", cls.dir / f"t{r}.mp4")
        from PIL import Image

        im = Image.new("RGB", (1296, 720))
        for i, c in enumerate(PATCHES):
            im.paste(c, (i * 216, 0, i * 216 + 216, 720))
        im.save(cls.dir / "p.png")
        for name, matrix, tag in (("v601", "bt601", "smpte170m"), ("v709", "bt709", "bt709"), ("none", "bt709", "")):
            tags = ["-color_range", "tv", "-colorspace", tag, "-color_primaries", tag, "-color_trc", tag] if tag else []
            sh("-y", "-loop", "1", "-t", "1.2", "-r", "30", "-i", cls.dir / "p.png", "-vf", f"scale=out_color_matrix={matrix}:out_range=tv,format=yuv420p" + ("" if tag else ",setparams=colorspace=unknown"),
               "-c:v", "libx264", "-crf", "8", *tags, cls.dir / f"{name}.mp4")

    @classmethod
    def tearDownClass(cls):
        """پاک کردنِ منبع‌ها."""
        cls.tmp.cleanup()
        super().tearDownClass()

    def film(self, clips, *, size=(320, 180), fps=30, transition=None, budget=0) -> Path:
        """[(فایل، ثانیه)] را پشتِ هم رندر می‌کند."""
        p = ops.new_project("wide")
        p["format"].update(width=size[0], height=size[1], fps=fps)
        src, at = {}, 0.0
        for k, (file, d) in enumerate(clips):
            kind = "image" if file.endswith(".png") else "video"
            ref = f"x:{k + 1}"
            src[ref] = {"path": str(self.dir / file), "kind": kind, "has_audio": False, "duration": 0.0 if kind == "image" else 3.0, "width": 320, "height": 180}
            c = ops.media_clip(p, {"ref": ref, "title": "x", **src[ref]}, round(at, 3), start=0.0 if kind == "image" else 0.1, end=round(d + (0 if kind == "image" else 0.1), 4))
            c["fit"] = "stretch"
            if transition and k:
                c["transition"] = transition
            ops.place(ops.main_track(p), c, exact=True)
            at += d
        out = self.dir / "out.mp4"
        export.render(tl.from_project(p, lambda r: src[r]), out, quality="draft" if size[0] < 640 else "final", slice_budget=budget)
        return out

    def black(self, path) -> list:
        """بازه‌های سیاهِ فیلم (حتی یک قاب)."""
        return re.findall(r"black_start:([\d.]+)", sh("-i", path, "-vf", "blackdetect=d=0.001:pix_th=0.05", "-an", "-f", "null", "-").stderr.decode("utf-8", "replace"))

    def test_no_black_flash_at_cuts_off_the_frame_grid(self):
        """سرِ هیچ برشی یک قابِ سیاه نمی‌آید: نه روی ضربِ موسیقی، نه روی قاب‌های ۳۰تایی، نه ۲۵تایی، نه با گذار، نه در رندرِ تکه‌تکه."""
        t = ("t25.mp4", "t30.mp4", "t60.mp4")
        beat = list(zip(t * 2, (0.952, 0.952, 0.952, 0.477, 0.713)))
        grid = list(zip(t * 2, (29 / 30, 31 / 30, 17 / 30, 20 / 30)))
        self.assertEqual(self.black(self.film(beat)), [])
        self.assertEqual(self.black(self.film(grid)), [])
        self.assertEqual(self.black(self.film(beat, fps=25)), [])
        self.assertEqual(self.black(self.film(beat[:3], transition={"kind": "crossfade", "duration": 0.43})), [])
        self.assertEqual(self.black(self.film(beat, budget=1)), [])

    def colours(self, path, at) -> list:
        """شش رنگی که گوشی نشان می‌دهد."""
        raw = sh("-ss", at, "-i", path, "-frames:v", "1", "-vf", "setparams=range=tv:colorspace=bt709,scale=in_color_matrix=bt709:in_range=tv,format=rgb24", "-f", "rawvideo", "-").stdout
        a = np.frombuffer(raw, np.uint8).reshape(720, 1280, 3).astype(float)
        return [a[300:420, int((i + .5) * 1280 / 6) - 40:int((i + .5) * 1280 / 6) + 40].mean((0, 1)) for i in range(6)]

    def test_every_source_keeps_its_colours(self):
        """عکس، فیلمِ برچسب‌دار و بی‌برچسب کنارِ هم: هر کدام همان رنگِ خودش."""
        out = self.film([("v601.mp4", 1.0), ("none.mp4", 1.0), ("p.png", 1.0), ("v709.mp4", 1.0)], size=(1280, 720))
        info = sourcecolour.info(out)
        self.assertEqual((info["space"], info["range"]), ("bt709", "tv"))
        for k in range(4):
            err = max(float(np.abs(g - np.array(c)).max()) for g, c in zip(self.colours(out, k + 0.5), PATCHES))
            self.assertLessEqual(err, 7, f"shot {k}")

    def test_hdr_table_keeps_white_grey_and_hue(self):
        """جدولِ HDR: خاکستری خاکستری می‌ماند، سفید سفید، و هیچ روشناییِ میانی بالا و پایین نمی‌پرد."""
        for kind in ("hlg", "pq"):
            t = sourcecolour.hdr_table(kind, 33).reshape(33, 33, 33, 3)
            grey = np.array([t[i, i, i] for i in range(33)])
            self.assertLess(float(np.ptp(grey, axis=1).max()), 0.01, kind)
            self.assertTrue((np.diff(grey[:, 0]) >= -1e-6).all(), kind)
            self.assertGreater(grey[-1, 0], 0.97)
            red = t[4, 4, 24]                                              # b, g, r
            self.assertGreater(red[0], red[1] + 0.2)


class BriefTests(SimpleTestCase):
    """چیزی که مشتری با برچسب نوشته همان‌طور برداشته می‌شود."""

    def test_labelled_words(self):
        """«تیتر:»، «قیمت:» و «ویژگی‌ها:» از متنِ دستور."""
        got = labelled("تبلیغ ۱۵ ثانیه‌ای. تیتر: باغچه‌ات تشنه است؟ ویژگی‌ها: پاششِ یکنواخت، نصب در چند دقیقه. قیمت: ۴۸۰٬۰۰۰ تومان. دعوت: همین امروز سفارش بده")
        self.assertIn("تشنه", str(got))
        self.assertIn("۴۸۰", str(got))
