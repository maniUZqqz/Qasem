"""آزمون‌های «لحنِ صدا» در عاملِ گره (agent.py، ۱۲/۱۲): لیستِ سفیدِ فیلترِ مرجعِ هم‌لحن، ساختِ مرجعِ هم‌لحن با ffmpeg و رسیدنِ
پارامترهای نمونه‌برداری (top_p، top_k، repetition_penalty، gap) به کارگرِ MOSS — بدونِ GPU و بدونِ مدل.

    python tests\\test_agent_tone.py
"""
import math
import os
import shutil
import struct
import sys
import tempfile
import unittest
import wave
from unittest import mock

PROC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROC)
os.environ.setdefault("NM_DATA", tempfile.mkdtemp(prefix="nm-test-data-"))   # never the real data folder
os.environ.setdefault("NM_DATA_POINTER", os.path.join(os.environ["NM_DATA"], "pointer.txt"))
os.environ.setdefault("NM_NO_MIGRATE", "1")
import agent  # noqa: E402


def write_tone_wav(path, seconds=1.0, rate=24000, hz=180.0):
    """یک فایلِ wavِ ساده (موجِ سینوسی) برای مرجعِ آزمایشی می‌نویسد. ورودی: مسیر، مدت، نرخِ نمونه، بسامد؛ خروجی: مسیر."""
    n = int(seconds * rate)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * hz * i / rate))) for i in range(n)))
    return path


class FakeJob:
    """کارِ ساختگی: فقط ``out(name)`` و ``payload`` و ``progress`` که tone_reference و h_moss_tts لازم دارند."""

    def __init__(self, folder, payload=None):
        """folder: پوشهٔ خروجی؛ payload: بدنهٔ کار."""
        self.folder = folder
        self.payload = payload or {}
        self.timeout_s = 600

    def out(self, name):
        """مسیرِ فایلِ خروجیِ این کار."""
        return os.path.join(self.folder, name)

    def progress(self, *_a, **_k):
        """گزارشِ پیشرفت (در آزمون بی‌اثر)."""


class SafeToneFilterTests(unittest.TestCase):
    """لیستِ سفیدِ فیلترِ ffmpegِ مرجعِ هم‌لحن: فقط نام‌های مجاز و نویسه‌های بی‌خطر."""

    def test_accepts_whitelisted_chain(self):
        """زنجیرهٔ atempo/highshelf/lowshelf/volume/acompressor پذیرفته می‌شود."""
        flt = "atempo=1.040,highshelf=f=3000:g=1.50,lowshelf=f=200:g=-0.75,volume=0.95"
        self.assertEqual(agent.safe_tone_filter(flt), flt)

    def test_rejects_unknown_filter_and_injection(self):
        """فیلترِ ناشناخته، خواندنِ فایل یا نویسهٔ خطرناک ⇒ رشتهٔ خالی (مرجعِ اصلی می‌ماند)."""
        for bad in ("amovie=/etc/passwd", "atempo=1.1;rm -rf x", "atempo=1.1,asetrate=48000", "atempo=1.1|x",
                    "aresample=8000", "atempo='1.1'", "x" * 500):
            self.assertEqual(agent.safe_tone_filter(bad), "", bad)

    def test_empty(self):
        """خالی یا None ⇒ خالی."""
        self.assertEqual(agent.safe_tone_filter(""), "")
        self.assertEqual(agent.safe_tone_filter(None), "")


class ToneReferenceTests(unittest.TestCase):
    """ساختِ مرجعِ هم‌لحن از مرجعِ خنثی؛ هر شکستی ⇒ همان مرجعِ اصلی."""

    def setUp(self):
        """پوشهٔ موقت و مرجعِ خنثیِ آزمایشی."""
        self.dir = tempfile.mkdtemp(prefix="nm-tone-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.ref = write_tone_wav(os.path.join(self.dir, "ref.wav"))
        self.job = FakeJob(self.dir)

    def test_no_tone_keeps_reference(self):
        """بدونِ بلوکِ لحن یا با فیلترِ نامجاز ⇒ همان مرجع."""
        self.assertEqual(agent.tone_reference(self.job, self.ref, None), self.ref)
        self.assertEqual(agent.tone_reference(self.job, self.ref, {"ref_filter": "amovie=/etc/passwd"}), self.ref)
        self.assertEqual(agent.tone_reference(self.job, self.ref, "warm"), self.ref)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg نیست")
    def test_builds_toned_reference(self):
        """با فیلترِ مجاز ⇒ فایلِ ref-tone.wav ساخته می‌شود و کوتاه‌تر است (atempo>1)."""
        with mock.patch("edit_render.ffmpeg_exe", lambda *a, **k: shutil.which("ffmpeg")):
            got = agent.tone_reference(self.job, self.ref, {"key": "excited", "ref_filter": "atempo=1.250,volume=0.9"})
        self.assertEqual(got, self.job.out("ref-tone.wav"))
        with wave.open(got) as w:
            secs = w.getnframes() / float(w.getframerate())
        self.assertLess(secs, 0.9)

    def test_ffmpeg_failure_keeps_reference(self):
        """نبودِ ffmpeg ⇒ همان مرجع (لحن هرگز گفتار را نمی‌شکند)."""
        with mock.patch("edit_render.ffmpeg_exe", lambda *a, **k: None):
            self.assertEqual(agent.tone_reference(self.job, self.ref, {"ref_filter": "atempo=1.1"}), self.ref)


class MossSamplingTests(unittest.TestCase):
    """h_moss_tts پارامترهای نمونه‌برداریِ لحن را به کارگر می‌رساند و بدونِ آن‌ها بدنه مثلِ پیش است."""

    def run_job(self, payload):
        """h_moss_tts را با کارگرِ ساختگی اجرا می‌کند؛ خروجی: بدنهٔ فرستاده‌شده به /run."""
        folder = tempfile.mkdtemp(prefix="nm-moss-")
        self.addCleanup(shutil.rmtree, folder, True)
        job = FakeJob(folder, payload)
        ref = write_tone_wav(os.path.join(folder, "ref.wav"))
        sent = {}

        def fake_run(_key, _url, body, timeout=0):
            """کارگرِ ساختگی: بدنه را نگه می‌دارد و یک wav می‌نویسد."""
            sent.update(body)
            write_tone_wav(body["out"], 0.3)
            return {"seconds": 0.3}

        with mock.patch.object(agent, "moss_reference", lambda j, p: ref), \
                mock.patch.object(agent, "audio_ready", lambda key, j: "http://127.0.0.1:1"), \
                mock.patch.object(agent, "audio_run", fake_run), \
                mock.patch("edit_render.ffmpeg_exe", lambda *a, **k: None):
            agent.h_moss_tts(job)
        return sent

    def test_plain_body_unchanged(self):
        """بدونِ لحن: فقط کلیدهای پیشین (text, reference, out, seed, temperature)."""
        body = self.run_job({"text": "سلام", "engine": "moss-fa"})
        self.assertEqual(set(body), {"text", "reference", "out", "seed", "temperature"})
        self.assertEqual(body["temperature"], 0.8)

    def test_tone_sampling_passed(self):
        """با لحن: top_p/gap/... به کارگر می‌رسد؛ مقدارِ خالی فرستاده نمی‌شود."""
        body = self.run_job({"text": "سلام", "engine": "moss-fa", "temperature": 0.95, "top_p": 0.75, "gap": 0.2,
                             "top_k": "", "tone": {"key": "excited", "ref_filter": "atempo=1.1"}})
        self.assertEqual(body["temperature"], 0.95)
        self.assertEqual(body["top_p"], 0.75)
        self.assertEqual(body["gap"], 0.2)
        self.assertNotIn("top_k", body)


if __name__ == "__main__":
    unittest.main()
