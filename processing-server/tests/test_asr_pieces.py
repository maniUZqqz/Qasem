"""آزمونِ شنیدنِ تکه‌به‌تکه (`asr_pieces.py`): جای آرام بلند می‌شود و تکه‌ها سرِ مکث‌اند. بی مدل و بی کارت."""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asr_pieces as P  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None


class Pieces(unittest.TestCase):
    """بلندی، تکه‌ها و زمان‌ها."""

    @unittest.skipIf(np is None, "numpy")
    def test_a_quiet_sentence_is_lifted(self):
        """جای آرام بلند می‌شود، جای بلند همان می‌ماند و سکوت بلند نمی‌شود."""
        t = np.arange(P.RATE * 6) / P.RATE
        tone = np.sin(2 * np.pi * 220 * t).astype(np.float32)
        out = P.level(np.concatenate([tone * 0.3, tone * 0.0, tone * 0.004]))
        self.assertAlmostEqual(float(np.abs(out[P.RATE:P.RATE * 5]).max()), 0.3, delta=0.02)
        self.assertGreater(float(np.abs(out[P.RATE * 14:P.RATE * 17]).max()), 0.15)
        self.assertEqual(float(np.abs(out[P.RATE * 8:P.RATE * 10]).max()), 0.0)

    def test_near_pieces_are_one_sentence_and_none_is_too_long(self):
        """مکثِ کوتاه جمله را نمی‌شکند؛ بلندتر از ۲۵ ثانیه نمی‌شود."""
        self.assertEqual(P.join([(0, 2), (2.4, 5), (6.5, 20), (20.5, 40)]), [(0, 5), (6.5, 20), (20.5, 40)])

    @unittest.skipIf(np is None, "numpy")
    def test_every_piece_is_heard_alone_and_keeps_its_time(self):
        """هر تکه یک بار جدا شنیده می‌شود، زبان از تکهٔ اول می‌ماند و زمانِ واژه همان زمانِ ضبط است."""
        asked = []

        class Model:
            """مدلِ ساختگی: از هر تکه یک واژه در ثانیهٔ اولِ همان تکه."""

            def transcribe(self, audio, language=None, **_more):
                """یک جمله با یک واژه."""
                asked.append((round(len(audio) / P.RATE, 1), language))
                word = types.SimpleNamespace(word=" سلام", start=1.0, end=1.5, probability=0.9)
                row = types.SimpleNamespace(start=1.0, end=1.5, text=" سلام", words=[word], avg_logprob=-0.1, no_speech_prob=0.0)
                return iter([row]), types.SimpleNamespace(language="fa", language_probability=0.98)

        old = {k: sys.modules.get(k) for k in ("faster_whisper", "faster_whisper.audio")}
        sys.modules["faster_whisper"] = types.ModuleType("faster_whisper")
        sys.modules["faster_whisper.audio"] = types.ModuleType("faster_whisper.audio")
        sys.modules["faster_whisper.audio"].decode_audio = lambda _path, sampling_rate: np.zeros(P.RATE * 60, dtype=np.float32)
        cut, P.cut = P.cut, lambda _audio: [(2.0, 12.0), (30.0, 40.0)]
        try:
            rows, language, _sure, seconds = P.listen(Model(), "x.wav", None)
        finally:
            P.cut = cut
            for name, mod in old.items():
                sys.modules.pop(name, None)
                if mod is not None:
                    sys.modules[name] = mod
        self.assertEqual((len(asked), language, seconds), (2, "fa", 60.0))
        self.assertEqual(asked[1][1], "fa")
        self.assertEqual([round(r["words"][0]["start"], 1) for r in rows], [round(2.0 - P.EDGE + 1, 1), round(30.0 - P.EDGE + 1, 1)])


if __name__ == "__main__":
    unittest.main()
