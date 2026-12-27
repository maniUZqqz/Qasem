"""آزمون‌های «services» — موضوع: ffmpeg real (7 آزمون در 1 کلاس).
کلاس‌ها: RealRenderTests.
اجرا: `python manage.py test services.tests_ffmpeg_real`

The filtergraphs, run against a real ffmpeg. §7, §8

Every other test in this repository checks the *command* we build. These check
what the command does, and the difference is not academic: a filtergraph can be
perfectly well-formed, produce a file, exit zero, and do nothing at all. The
ducking graph did exactly that in an early measurement, and only comparing
levels showed it was working.

Skipped when ffmpeg is absent, because most machines running the suite do not
have it and a skipped test is honest where a mocked one would not be.

**The measurement is the test.** `sidechaincompress` renders a file either way;
what has to be true is that the music is *quieter while someone is speaking and
not quieter in the gaps*. Nothing short of measuring both windows says that.
"""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from django.test import SimpleTestCase

from services.audio import music as M
from services.video import subtitles as sub
from services.video.ffmpeg import FFMPEG, probe_duration


def _has_ffmpeg() -> bool:
    """ابزارِ کمکیِ آزمون: has ffmpeg."""
    binary = FFMPEG
    if Path(binary).exists():
        return True
    return shutil.which(binary) is not None


requires_ffmpeg = unittest.skipUnless(_has_ffmpeg(), "ffmpeg not installed")

#: The narration in the fixture speaks over these windows, and is silent
#: between them. Every assertion below is anchored to them.
SPEAKING = (1.2, 2.8)
GAP = (3.5, 4.5)


def _run(args):
    """ابزارِ کمکیِ آزمون: run."""
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise AssertionError(result.stderr[-600:])


def _level(path, start, end) -> float:
    """Mean dB over one window, straight from ffmpeg."""
    result = subprocess.run(
        [FFMPEG, "-ss", str(start), "-to", str(end), "-i", str(path),
         "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    found = re.search(r"mean_volume:\s*(-?[\d.]+) dB", result.stderr)
    assert found, result.stderr[-400:]
    return float(found.group(1))


@requires_ffmpeg
class RealRenderTests(SimpleTestCase):
    """Built once: these fixtures cost a second each and nothing mutates them."""

    @classmethod
    def setUpClass(cls):
        """آماده‌سازیِ یک‌باره برای کلِ کلاسِ آزمون."""
        super().setUpClass()
        cls._dir = tempfile.TemporaryDirectory()
        work = cls.work = Path(cls._dir.name)

        # A video whose audio speaks over SPEAKING and is silent over GAP.
        cls.video = work / "voiced.mp4"
        _run([FFMPEG, "-y",
              "-f", "lavfi", "-i", "testsrc=size=320x240:rate=15:d=10",
              "-f", "lavfi", "-i",
              "sine=f=200:d=10,volume='if(between(t,1,3)+between(t,5,8),1,0)':eval=frame",
              "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
              "-shortest", str(cls.video)])

        # Deliberately shorter than the video, so the loop path is exercised.
        cls.track = work / "bed.mp3"
        _run([FFMPEG, "-y", "-f", "lavfi", "-i", "sine=f=440:d=4",
              "-c:a", "libmp3lame", str(cls.track)])

        # Three bursts with real gaps between them. Not speech, but the pause
        # detection only looks at the envelope, and that is what this is.
        cls.clip = work / "speechlike.m4a"
        _run([FFMPEG, "-y", "-f", "lavfi", "-i",
              "sine=f=180:d=8,volume='if(between(t,0,1.8)+between(t,3.0,4.6)"
              "+between(t,6.0,7.6),1,0)':eval=frame",
              "-c:a", "aac", str(cls.clip)])

    @classmethod
    def tearDownClass(cls):
        """پاک‌سازیِ یک‌باره پس از کلِ کلاسِ آزمون."""
        cls._dir.cleanup()
        super().tearDownClass()

    # ---------------------------------------------------------- music

    def test_music_is_quieter_while_somebody_is_speaking(self):
        """The whole reason `sidechaincompress` is in the graph. Flat music
        either drowns the narration or is inaudible."""
        flat, ducked = self._beds()
        self.assertLess(
            _level(ducked, *SPEAKING) + 3.0, _level(flat, *SPEAKING),
            "the music was not pulled down under the voice",
        )

    def test_music_comes_back_up_in_the_gaps(self):
        """A hole in the music is as noticeable as music over speech."""
        flat, ducked = self._beds()
        self.assertAlmostEqual(
            _level(ducked, *GAP), _level(flat, *GAP), delta=1.0,
        )

    def _beds(self):
        """The music bed alone, flat and ducked.

        Rendered without the voice on purpose: in the finished mix the voice is
        far louder than the music, so it masks the change entirely — which is
        correct, and also why measuring the mix proves nothing.
        """
        fitted = M._fit_filter(4.0, 10.0)
        flat, ducked = self.work / "flat.wav", self.work / "ducked.wav"
        if not flat.exists():
            _run([FFMPEG, "-y", "-i", str(self.video), "-i", str(self.track),
                  "-filter_complex", f"[1:a]{fitted},volume=-22.00dB[a]",
                  "-map", "[a]", str(flat)])
            _run([FFMPEG, "-y", "-i", str(self.video), "-i", str(self.track),
                  "-filter_complex",
                  f"[1:a]{fitted},volume=-22.00dB[bed];"
                  f"[bed][0:a]sidechaincompress=threshold=0.03:ratio="
                  f"{M.DUCK_RATIO}:attack=20:release=400[a]",
                  "-map", "[a]", str(ducked)])
        return flat, ducked

    def test_the_whole_mix_renders_and_keeps_the_video_length(self):
        """آزمون: the whole mix renders and keeps the video length."""
        out = self.work / "mixed.mp4"
        M.under_narration(self.video, M.Track(path=self.track), out)
        self.assertAlmostEqual(probe_duration(out), 10.0, delta=0.3)

    def test_short_music_fills_the_whole_video(self):
        """Four seconds of music under a ten-second video: without the loop,
        six seconds of the video have no music at all."""
        out = self.work / "looped.mp4"
        M.under_narration(self.video, M.Track(path=self.track), out, duck=False)
        # Measured late in the video, well past the end of the source track.
        self.assertGreater(_level(out, 8.2, 9.2), -80.0)

    def test_sound_effects_land_without_breaking_the_mix(self):
        """آزمون: sound effects land without breaking the mix."""
        sfx = self.work / "ding.mp3"
        _run([FFMPEG, "-y", "-f", "lavfi", "-i", "sine=f=880:d=1",
              "-c:a", "libmp3lame", str(sfx)])
        out = self.work / "sfx.mp4"
        M.add_effects(
            self.video,
            [M.Track(path=sfx, at=2.0), M.Track(path=sfx, at=6.5)],
            out,
        )
        self.assertAlmostEqual(probe_duration(out), 10.0, delta=0.3)

    # ------------------------------------------------------ subtitles

    def test_pauses_are_found_where_the_silences_actually_are(self):
        """The subtitle timing rests on this. Everywhere else it is mocked."""
        found = sub.pauses_in(self.clip, self.work, want=2)
        self.assertEqual(len(found), 2)
        # The two silences are 1.8–3.0 and 4.6–6.0; a boundary is placed in the
        # middle of each, so a cue neither clips the word before nor waits out
        # the whole pause before the word after.
        self.assertAlmostEqual(found[0], 2.4, delta=0.3)
        self.assertAlmostEqual(found[1], 5.3, delta=0.3)

    def test_a_real_clip_produces_measured_timing_not_an_estimate(self):
        """آزمون: a real clip produces measured timing not an estimate."""
        _, measured = sub.cues_for(
            "جمله‌ی اول. جمله‌ی دوم، و جمله‌ی سوم.",
            0.0, 8.0, audio_path=self.clip, work_dir=self.work,
        )
        self.assertTrue(measured)


class MusicAndBedTests(SimpleTestCase):
    """موسیقیِ گره بی سکوتِ آخر و درست به طولِ خواسته ذخیره می‌شود؛ ویدیوی بی‌صدا موسیقیِ زمینه می‌گیرد (ffmpeg واقعی)."""

    def setUp(self):
        """پوشهٔ موقتِ آزمون."""
        import shutil
        import tempfile
        from pathlib import Path

        self.dir = Path(tempfile.mkdtemp(prefix="nm-bedtest-"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def _ff(self, *args):
        """یک فرمانِ ffmpeg که باید بی خطا تمام شود."""
        import subprocess

        from services.video.ffmpeg import FFMPEG

        subprocess.run([str(FFMPEG), "-nostdin", "-y", "-v", "error", *map(str, args)], check=True, capture_output=True, timeout=120)

    def test_the_silent_tail_is_cut_to_the_asked_length(self):
        """آزمون: ۱۲ ثانیه صدا + ۴ ثانیه سکوت، خواستهٔ ۱۰ ثانیه ⇒ ۱۰ ثانیه، و خواستهٔ ۱۵ ⇒ همان ۱۲ ثانیه با همپوشانی ادامه داده می‌شود تا ۱۵."""
        from types import SimpleNamespace

        from services.audio import studio

        src = self.dir / "music.wav"
        self._ff("-f", "lavfi", "-i", "sine=440:d=12", "-af", "apad=pad_dur=4", src)
        for want, low, high in ((10, 9.9, 10.1), (15, 14.9, 15.1)):
            out = self.dir / f"out{want}.wav"
            self.assertTrue(studio._music_post(SimpleNamespace(pk=1, params={"seconds": want}), src, out))
            self.assertTrue(low <= studio._probe(out) <= high, (want, studio._probe(out)))

    def test_silence_only_is_left_to_the_caller(self):
        """آزمون: فایلی که همه‌اش سکوت است بریده نمی‌شود (False ⇒ کپیِ ساده)."""
        from types import SimpleNamespace

        from services.audio import studio

        src = self.dir / "quiet.wav"
        self._ff("-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "8", src)
        self.assertFalse(studio._music_post(SimpleNamespace(pk=1, params={"seconds": 8}), src, self.dir / "o.wav"))

    def test_a_silent_start_is_cut_and_a_short_piece_is_carried_on(self):
        """هفده ثانیه سکوت (با نویزِ آرام) اولِ موسیقیِ ۴۵۲ بود: بریده می‌شود و قطعهٔ کوتاه‌شده با همپوشانی به طولِ خواسته‌شده می‌رسد."""
        from types import SimpleNamespace

        from services.audio import studio

        src, out = self.dir / "late.wav", self.dir / "late-out.m4a"
        self._ff("-f", "lavfi", "-i", "anoisesrc=d=6:a=0.002:r=44100", "-f", "lavfi", "-i", "sine=frequency=330:duration=14:sample_rate=44100",
                 "-f", "lavfi", "-i", "anoisesrc=d=5:a=0.002:r=44100", "-filter_complex", "[0][1][2]concat=n=3:v=0:a=1", src)
        self.assertTrue(studio._music_post(SimpleNamespace(pk=1, params={"seconds": 24}), src, out))
        self.assertAlmostEqual(studio._probe(out), 24.0, delta=0.3)
        said = subprocess.run([str(FFMPEG), "-nostdin", "-i", str(out), "-af", "atrim=0:22,silencedetect=n=-40dB:d=0.5", "-f", "null", "-"], capture_output=True, text=True).stderr
        self.assertNotIn("silence_start", said)

    def test_a_silent_video_gets_music_and_keeps_its_length(self):
        """آزمون: ردِ صدا اضافه می‌شود، طول همان می‌ماند، فایلِ موقت نمی‌ماند؛ بی موسیقی ویدیو دست‌نخورده است."""
        from apps.motion import sound

        music, video = self.dir / "bed.wav", self.dir / "v.mp4"
        self._ff("-f", "lavfi", "-i", "sine=330:d=20", music)
        self._ff("-f", "lavfi", "-i", "color=c=teal:s=320x240:d=4", "-pix_fmt", "yuv420p", video)
        self.assertFalse(sound.has_audio(video))
        self.assertEqual(sound.add_bed(None, video, music_fn=lambda *_a: (None, {})), {})
        self.assertFalse(sound.has_audio(video))
        info = sound.add_bed(None, video, music_fn=lambda *_a: (music, {"title": "زمینه"}))
        self.assertEqual(info["title"], "زمینه")
        self.assertTrue(sound.has_audio(video))
        self.assertAlmostEqual(sound.duration_of(video), 4.0, delta=0.3)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["bed.wav", "v.mp4"])
