"""آزمون‌های تدوینِ «فیلم‌برداری با راهنما» با موتورِ تبلیغ (`cut.py`) و چیزهایی که برایش ساخته شد: لرزش‌گیرِ هر قطعه، فیلمِ چرخیدهٔ گوشی،
برداشتی که در آن حرف می‌زنند، متنی که مالِ یک نماست، عکس‌ها، کارتِ پایانی در هر قاب.

فیلم‌ها ساختگی‌اند (ffmpeg)؛ شبکه و هوشِ مصنوعی لازم نیست."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: RotationTests، SteadyTests، PlanTests، CardTests، CutTests
# وابسته به: shoot.cut، shoot.render، shoot.tests، services.editing (steady، director)، services.video.ffmpeg
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase
import numpy as np
from PIL import Image

from services.editing import autolook, steady, timeline as tl
from services.editing.director import adcut, projectops as ops, recipes, runner
from services.editing.director.ctx import Ctx

from . import cut, media, render, services
from .models import ShootTake
from .tests import Base, make_clip, make_photo, make_tone, media_ff, probe


def ff(*args) -> None:
    """ffmpeg را اجرا می‌کند؛ خطا ⇒ استثنا."""
    subprocess.run([media_ff(), "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def phone(path: Path, seconds: float = 2.0) -> Path:
    """فیلمِ ایستادهٔ گوشی: خوابیده ذخیره شده و برچسبِ چرخش دارد."""
    flat = path.with_name("flat-" + path.name)
    make_clip(flat, seconds=seconds, size="640x360")
    ff("-display_rotation", "90", "-i", flat, "-c", "copy", path)
    return path


class RotationTests(SimpleTestCase):
    """گوشی فیلمِ ایستاده را خوابیده ذخیره می‌کند؛ همه باید اندازهٔ دیده‌شده را بگیرند."""

    def test_an_upright_phone_clip_is_upright_everywhere(self):
        """تا ۴٫۶۱ قاب‌بندیِ خودکار این فیلم را افقی می‌دید و کالا از قاب بیرون می‌ماند."""
        from apps.content import editor_project
        from services.editing import media_cache
        from services.video.ffmpeg import probe_video

        with tempfile.TemporaryDirectory() as d:
            f = phone(Path(d) / "a.mp4")
            for got in (probe_video(f), editor_project._probe(f), media_cache._info(f), cut.item_of("x", f)):
                self.assertEqual((got["width"], got["height"]), (360, 640))

    def test_a_photo_is_turned_upright(self):
        """عکسِ گوشی هم چرخشش را در EXIF دارد."""
        with tempfile.TemporaryDirectory() as d:
            im = Image.new("RGB", (400, 200), "red")
            exif = im.getexif()
            exif[274] = 6
            im.save(Path(d) / "p.jpg", exif=exif)
            out = cut.upright(Path(d) / "p.jpg", Path(d) / "q.jpg")
            self.assertEqual(cut.item_of("x", out)["height"], 400)


class SteadyTests(SimpleTestCase):
    """لرزش‌گیرِ یک قطعه."""

    @classmethod
    def setUpClass(cls):
        """یک فیلمِ لرزان و یک فیلمِ آرام از یک عکس."""
        super().setUpClass()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        grain = np.random.default_rng(5).integers(30, 225, (24, 32, 3), dtype=np.uint8)               # a stage with corners everywhere and no repeating pattern
        Image.fromarray(grain).resize((1280, 960), Image.BICUBIC).save(cls.dir / "p.jpg", quality=95)
        shake = "crop=640:360:x='320+18*sin(n*0.55)+8*sin(n*1.1)':y='300+14*sin(n*0.7)+6*cos(n*1.3)'"
        for name, vf in (("shaky", shake), ("calm", "crop=640:360:320:300")):
            ff("-loop", "1", "-r", "30", "-t", "3", "-i", cls.dir / "p.jpg", "-f", "lavfi", "-t", "3", "-i", "sine=frequency=300", "-vf", f"{vf},format=yuv420p", "-c:v", "libx264", "-crf", "16",
               "-c:a", "aac", "-shortest", cls.dir / f"{name}.mp4")

    @classmethod
    def tearDownClass(cls):
        """پاک کردنِ فیلم‌ها."""
        cls.tmp.cleanup()
        super().tearDownClass()

    def line(self, name: str) -> tl.Timeline:
        """تایم‌لاینی با همین یک قطعه که لرزش‌گیرش روشن است."""
        p = ops.new_project("wide")
        item = cut.item_of("x:1", self.dir / f"{name}.mp4")
        c = ops.media_clip(p, item, 0, start=0.5, end=2.5)
        c["steady"] = True
        ops.place(ops.main_track(p), c, exact=True)
        return tl.from_project(p, lambda r: item)

    def test_a_shaky_clip_becomes_calm_and_keeps_its_sound_and_length(self):
        """لرزش دست‌کم نصف می‌شود؛ طول و صدا سرِ جایش است."""
        line, notes = self.line("shaky"), []
        with mock.patch("services.editing.media_cache.cache_dir", return_value=self.dir):
            got = steady.apply(line, notes=notes)
        a, b = line.tracks[0].clips[0], got.tracks[0].clips[0]
        self.assertNotEqual(str(a.source), str(b.source))
        self.assertAlmostEqual(b.end - b.start, 2.0, places=2)
        before, after = steady.shake_of(a.source, a.start, a.end), steady.shake_of(b.source, b.start, b.end)
        self.assertGreater(before, steady.WORTH)
        self.assertLess(after, before / 2)
        self.assertTrue(probe(b.source)["audio"])
        self.assertEqual(notes, [])
        self.assertTrue(line.tracks[0].clips[0].steady)              # the caller's own timeline is not touched

    def test_a_calm_clip_stays_the_original(self):
        """فیلمِ آرام بی‌دلیل دوباره ساخته نمی‌شود."""
        line = self.line("calm")
        with mock.patch("services.editing.media_cache.cache_dir", return_value=self.dir):
            self.assertEqual(str(steady.apply(line).tracks[0].clips[0].source), str(line.tracks[0].clips[0].source))

    def test_a_failure_leaves_the_raw_take(self):
        """لرزش‌گیر نشد ⇒ همان فیلمِ خام، با یادداشت."""
        line, notes = self.line("shaky"), []
        with mock.patch.object(steady, "window", side_effect=OSError("x")):
            self.assertIs(steady.apply(line, notes=notes), line)
        self.assertEqual(len(notes), 1)


class LookTests(SimpleTestCase):
    """نورِ خودکار جلوی آسمان."""

    def test_a_bright_background_is_not_pulled_to_grey(self):
        """کالای تیره جلوی آسمان: میانهٔ تصویر آسمان است؛ تاریک کردنش فیلم را دلگیر می‌کرد. به‌جایش سایه‌ها باز می‌شود."""
        got = autolook.plan({"p5": 22, "p50": 228, "p95": 249, "clip_hi": 0.036}, height=1080)["color"]
        self.assertGreaterEqual(got.get("exposure", 0), -autolook.DOWN_STOPS[0])
        self.assertGreater(got.get("shadows", 0), 0)

    def test_a_washed_out_picture_still_comes_down(self):
        """فیلمی که سیاهی هم ندارد واقعاً زیادی روشن است."""
        got = autolook.plan({"p5": 125, "p50": 225, "p95": 252, "clip_hi": 0.1}, height=1080)["color"]
        self.assertLess(got["exposure"], -0.4)


class PlanTests(SimpleTestCase):
    """نماها و متن‌ها بی‌رندر."""

    def test_a_talking_take_is_played_whole(self):
        """از پیش از اولین کلمه تا بعد از آخرین کلمه، با سرعتِ عادی."""
        row = {"duration": 9.0, "spans": [[1.0, 2.4], [2.9, 5.1]], "look": []}
        got = adcut.talk_shot(row, 0.5)
        self.assertLessEqual(got["start"], 0.8)
        self.assertGreaterEqual(got["end"], 5.4)
        self.assertEqual((got["speed"], got["talk"]), (1.0, True))
        self.assertAlmostEqual(got["seconds"] / 0.5, round(got["seconds"] / 0.5), places=3)              # the next cut is on a beat again
        self.assertIsNone(adcut.talk_shot({"duration": 9.0, "spans": []}, 0.5))

    def test_a_line_sits_on_its_own_take(self):
        """خطِ «دستهٔ چوبی» وقتی می‌آید که دسته دیده می‌شود."""
        shots = [{"ref": "a", "seconds": 3.0}, {"ref": "b", "seconds": 2.5}, {"ref": "c", "seconds": 0.8}]
        out = adcut._pinned([{"text": "دستهٔ چوبی", "ref": "b"}, {"text": "کوتاه", "ref": "c"}, {"text": "نیست", "ref": "z"}], shots, [0.0, 3.0, 5.5], 2.0, 0.2, recipes.step)
        self.assertEqual(len(out), 1)
        self.assertAlmostEqual(out[0]["params"]["at"], 3.08)

    def test_words_leave_the_middle_in_a_short_frame(self):
        """در مربع سرِ کالا همان‌جایی است که در قابِ ایستاده نوشته می‌نشیند."""
        shots = [{"seconds": 3.0, "cy": 0.5, "top": 0.1, "low": 0.1}]
        self.assertLess(adcut.words_y(shots, None, tall=False), adcut.words_y(shots, None))


class CardTests(SimpleTestCase):
    """کارتِ پایانی روی فیلم."""

    def test_the_card_fits_every_frame(self):
        """در مربع نام و قیمت و دکمه بلندتر از قاب می‌شد و کلِ ساختِ فیلم خطا می‌داد."""
        film = {"ref": "x:1", "path": "a.mp4", "title": "", "kind": "video", "duration": 6.0, "has_audio": False, "width": 1080, "height": 1920, "fps": 30.0}
        logo = {"ref": "x:2", "path": "l.png", "title": "", "kind": "image", "duration": 0.0, "has_audio": False, "width": 400, "height": 400, "fps": 0.0}
        items = {"x:1": film, "x:2": logo}
        for preset in ("reel", "feed", "square", "wide"):
            with self.subTest(preset):
                p = ops.new_project(preset)
                ops.place(ops.main_track(p), ops.media_clip(p, film, 0, start=0, end=3), exact=True)
                step = recipes.step("end_card", {"text": "همین حالا سفارش بده", "style": "footage", "ref": "x:1", "logo": "x:2", "name": "باغچه‌ات همیشه سبز و تازه می‌ماند", "price": "۶۹۰٬۰۰۰ تومان",
                                                 "brand": "گل‌فروشیِ مینا", "text2": "nmarketing.ir", "accent": "#ffe000", "duration": 3}, "")
                done, results = runner.apply_steps(p, [step], Ctx(describe=items.get, path_of=lambda r: None))
                self.assertTrue(results[-1]["ok"], results[-1]["message"])
                for t in done["tracks"]:
                    for c in t["clips"]:
                        if c.get("type") == "media":
                            self.assertGreaterEqual(c["y"], 0)
                            self.assertLessEqual(c["y"] + c["height"], 1.0)
                        else:
                            self.assertTrue(0.04 <= c["y"] <= 0.97, (c.get("text"), c["y"]))


@mock.patch.dict(render.SIZES, {"9:16": (360, 640), "1:1": (360, 360)})
class CutTests(Base):
    """فیلمِ کامل از برداشت‌های یک جلسه."""

    def session(self, videos: int = 0, photos: int = 0):
        """جلسه‌ای با این تعداد برداشت."""
        s = services.create_session(self.store, self.product, self.user, purpose="ad", analyze=False)
        for shot in s.plan["video"][:videos]:
            rel = f"{s.dir_rel}/takes/{shot['key']}_1.mp4"
            make_clip(media.abs_path(rel), seconds=4)
            ShootTake.objects.create(session=s, shot=shot["key"], kind="video", file=rel, width=360, height=640, duration=4, ok=True, accepted=True, score=90)
        for shot in s.plan["photos"][:photos]:
            rel = f"{s.dir_rel}/takes/{shot['key']}_1.jpg"
            media.abs_path(rel).parent.mkdir(parents=True, exist_ok=True)
            make_photo(media.abs_path(rel))
            ShootTake.objects.create(session=s, shot=shot["key"], kind="photo", file=rel, width=1200, height=1600, ok=True, accepted=True, score=95)
        return s

    def make(self, session, aspect="9:16", **opts):
        """خروجی می‌سازد و گزارش را می‌دهد."""
        out = services.new_output(session, kind="video", aspect=aspect, template=opts.pop("template", "film"), options={"stabilize": False, "transition": "none", "texts": {}, **opts})
        got = render.render_video(out)
        return got, probe(media.abs_path(got["file"]))

    def test_only_photos_make_a_film(self):
        """بی هیچ فیلمی هم تبلیغ ساخته می‌شود: عکس‌ها با حرکتِ آرام و کارتِ پایانی."""
        got, info = self.make(self.session(photos=2))
        self.assertFalse([n for n in got["stats"]["notes"] if "تدوینِ ساده" in n], got["stats"]["notes"])
        self.assertEqual([s.get("still") for s in got["stats"]["segments"]], [True, True])
        self.assertAlmostEqual(info["dur"], got["stats"]["seconds"], delta=0.3)

    def test_a_square_film_with_a_poster_card(self):
        """کارتِ پوسترِ آماده هم روی همین موتور می‌نشیند."""
        got, info = self.make(self.session(videos=2), aspect="1:1", template="bold", transition="fade")
        self.assertFalse([n for n in got["stats"]["notes"] if "تدوینِ ساده" in n], got["stats"]["notes"])
        self.assertEqual((info["w"], info["h"]), (360, 360))

    def test_the_film_lasts_until_the_voice_ends(self):
        """گوینده بلندتر از نماها: فیلم زودتر از حرفش تمام نمی‌شود."""
        voice = make_tone(self.work / "v.mp3", 9, 220)
        with mock.patch("apps.shoot.voice.voiceover", return_value=(voice, "آزمون")):
            got, info = self.make(self.session(videos=2), voiceover=True)
        self.assertGreater(info["dur"], cut.VOICE_AT + 9)
        self.assertFalse([n for n in got["stats"]["notes"] if "تدوینِ ساده" in n], got["stats"]["notes"])

    def test_the_simple_cut_is_the_way_out(self):
        """موتورِ تبلیغ خطا داد ⇒ فیلمِ ساده‌تر، نه «ناموفق»."""
        with mock.patch.object(cut, "make", side_effect=RuntimeError("x")):
            got, info = self.make(self.session(videos=1))
        self.assertGreater(info["dur"], 3)
        self.assertTrue([n for n in got["stats"]["notes"] if "تدوینِ ساده" in n])
