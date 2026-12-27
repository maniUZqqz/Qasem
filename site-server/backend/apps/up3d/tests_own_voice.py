"""صدای خودی در ویدیوی سه‌بعدی (۴٫۵۶): اول MOSS و موتورهای خودمان، بعد سرویسِ آنلاین؛ کلیدِ ردشده دیگر رندر را نمی‌شکند."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase
from up3d import tts

from . import own_voice

FEMALE = {"id": "fa_female_nova", "gender": "female", "provider": "openai", "voice": "nova"}


def tone(path, seconds=1.0):
    """یک فایلِ صوتیِ کوتاه می‌سازد."""
    subprocess.run([tts._ffmpeg(), "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=220:d={seconds}", "-ar", "24000", str(path)], check=True)


class OwnVoiceTests(SimpleTestCase):
    """ترتیبِ موتورها در ``up3d.tts.synthesize``."""

    def setUp(self):
        """کشِ صدا در پوشهٔ موقت."""
        self.dir = tempfile.mkdtemp(prefix="nm-own-voice-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.object(tts.paths, "cache_dir", return_value=self.dir)
        p.start()
        self.addCleanup(p.stop)

    def _hook(self, fn):
        """قلابِ صدای خودی را برای همین آزمون می‌گذارد."""
        p = mock.patch.object(tts, "OWN_VOICE", fn)
        p.start()
        self.addCleanup(p.stop)

    def test_our_voice_speaks_first_and_is_cached(self):
        """صدای خودی حتی بی‌کلیدِ آنلاین حرف می‌زند؛ بارِ دوم از کش می‌آید."""
        asked = []

        def own(text, voice, wav):
            asked.append((text, voice["gender"]))
            tone(wav)
            return "moss"

        self._hook(own)
        with mock.patch.object(tts, "_openai") as online:
            first = tts.synthesize("سلام به چغر", FEMALE, {"api_key": ""}, self.dir + "/job")
            again = tts.synthesize("سلام به چغر", FEMALE, {"api_key": "k"}, self.dir + "/job")
        online.assert_not_called()
        self.assertEqual(asked, [("سلام به چغر", "female")])
        self.assertEqual((first["provider"], first["cached"], again["cached"]), ("own", False, True))
        self.assertAlmostEqual(first["duration"], 1.0, delta=0.1)
        self.assertTrue(Path(first["file"]).is_file())

    def test_online_service_is_the_next_choice(self):
        """صدای خودی نشد ⇒ سرویسِ آنلاین؛ خطای صدای خودی کار را نمی‌شکند."""
        def broken(text, voice, wav):
            raise RuntimeError("no node")

        self._hook(broken)
        with mock.patch.object(tts, "_openai", side_effect=lambda text, voice, settings, wav, style: tone(wav)) as online:
            out = tts.synthesize("سلام", FEMALE, {"api_key": "k"})
        online.assert_called_once()
        self.assertEqual(out["provider"], "openai")

    def test_silent_is_silent(self):
        """صدای خاموش (تنظیمِ ادمین یا ادامهٔ بی‌صدا) سراغِ هیچ موتوری نمی‌رود."""
        self._hook(mock.Mock(side_effect=AssertionError("asked")))
        self.assertEqual(tts.synthesize("سلام", FEMALE, {"api_key": "k", "silent": True})["provider"], "silent")

    def test_the_owner_reads_persian(self):
        """خطای ۴۰۱ِ سرویسِ آنلاین یک جملهٔ فارسی است، بی متنِ خامِ انگلیسی."""
        exc = Exception("Error code: 401 - {'error': 'Unauthorized'}")
        exc.status_code = 401
        text = tts._plain_error(exc)
        self.assertIn("کلید", text)
        self.assertNotIn("Unauthorized", text)

    def test_one_speaker_for_the_whole_film(self):
        """گویندهٔ یک کار یک بار انتخاب می‌شود؛ ``begin`` برای کارِ بعد از نو."""
        from services.audio import tts as nm_tts

        speaker = mock.Mock(used=None)
        speaker.name = "moss"
        speaker.synthesize.side_effect = lambda text, out: (tone(out), out)[1]
        own_voice.begin()
        with mock.patch.object(nm_tts, "get_tts_provider", return_value=speaker) as pick:
            for text in ("یک", "دو"):
                self.assertEqual(own_voice.speak(text, FEMALE, f"{self.dir}/{len(text)}{text}.wav"), "moss")
            self.assertEqual(pick.call_count, 1)
            self.assertEqual(pick.call_args.kwargs["profile"].gender, "female")
            own_voice.begin()
            own_voice.speak("سه", FEMALE, f"{self.dir}/s.wav")
            self.assertEqual(pick.call_count, 2)
        own_voice.begin()
