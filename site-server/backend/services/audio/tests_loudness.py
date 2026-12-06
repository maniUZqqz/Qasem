"""تراز بلندیِ گفتار (۱۲/۰۵): گفتارِ کم‌صدا (مثلِ MOSS) و پرصدا/کلیپ‌شده (مثلِ Piper) به −۱۸ LUFS با قلهٔ ≤ −۱ dBFS می‌رسد؛ ffmpeg نباشد آزمون رد می‌شود."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from django.test import SimpleTestCase

from . import loudness


def _ffmpeg():
    """مسیرِ ffmpeg یا None."""
    try:
        from services.video.ffmpeg import FFMPEG

        return str(FFMPEG) if shutil.which(str(FFMPEG)) or os.path.isfile(str(FFMPEG)) else None
    except Exception:  # noqa: BLE001
        return None


@unittest.skipUnless(_ffmpeg(), "ffmpeg در دسترس نیست")
class LoudnessTests(SimpleTestCase):
    """اندازه‌گیری و تراز با ffmpeg واقعی روی موجِ سینوسیِ ساختگی."""

    def _sine(self, d: Path, name: str, volume: float) -> Path:
        """یک موجِ سینوسیِ ۵ ثانیه‌ای با ``volume``."""
        out = d / name
        subprocess.run([_ffmpeg(), "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=5", "-af", f"volume={volume}", str(out)], check=True)
        return out

    def test_quiet_and_hot_speech_reach_the_store_target(self):
        """−۵۲ LUFS (خیلی کم‌صدا) و −۲۲ (پرصدا) هر دو ≈ −۱۸ می‌شوند و قلهٔ واقعی ≤ −۱ dBTP."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for name, vol in (("quiet.wav", 0.03), ("hot.wav", 1.0)):
                src = self._sine(d, name, vol)
                dst = d / ("n_" + name)
                self.assertTrue(loudness.normalize(src, dst, target=-18.0))
                after = loudness.measure(dst)
                self.assertAlmostEqual(after["input_i"], -18.0, delta=1.5)
                self.assertLessEqual(after["input_tp"], -1.0)

    def test_normalize_in_place_and_bad_input(self):
        """تراز در جا فایل را عوض می‌کند؛ فایلِ خراب ⇒ False و فایلِ اصلی دست‌نخورده."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            src = self._sine(d, "a.wav", 0.05)
            before = src.stat().st_size
            self.assertTrue(loudness.normalize_in_place(src, target=-18.0))
            self.assertAlmostEqual(loudness.measure(src)["input_i"], -18.0, delta=1.5)
            self.assertNotEqual(src.stat().st_size, 0)
            bad = d / "bad.wav"
            bad.write_bytes(b"not audio")
            self.assertFalse(loudness.normalize_in_place(bad))
            self.assertEqual(bad.read_bytes(), b"not audio")
            self.assertGreater(before, 0)


class TargetTests(SimpleTestCase):
    """هدفِ فروشگاه از تنظیماتِ ویرایش؛ همیشه در بازهٔ معقول."""

    def test_target_default_and_clamped(self):
        """بی‌تنظیم ⇒ −۱۸؛ مقدارِ عجیب به [−۳۰، −۹] می‌رسد."""
        class P:
            """پروفایلِ ساختگی."""

            def __init__(self, v):
                """پروفایلِ ساختگی با هدفِ بلندیِ ``v`` (یا بی‌تنظیم)."""
                self.ai_preferences = {"editing": {"audio_target": v}} if v is not None else {}

        class S:
            """فروشگاهِ ساختگی."""

            def __init__(self, v):
                """فروشگاهِ ساختگی با پروفایلِ ``P(v)``."""
                self.profile = P(v)

        self.assertEqual(loudness.target_for(S(None)), -18.0)
        self.assertEqual(loudness.target_for(S(-16)), -16.0)
        self.assertEqual(loudness.target_for(S(-99)), -30.0)
        self.assertEqual(loudness.target_for(object()), -18.0)
