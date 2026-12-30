"""نوبتِ کارت بینِ عاملِ NM و InstAI ِ همان رایانه (gpu_turn.py و take_card_turn ِ عامل)."""
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent  # noqa: E402
import gpu_turn  # noqa: E402


class TurnTests(unittest.TestCase):
    """خودِ نوبت: یکی در هر لحظه، یکی‌درمیان."""

    def setUp(self):
        """پوشهٔ جدا."""
        self.tmp = tempfile.mkdtemp(prefix="nm-turn-")
        self.nm, self.ia = gpu_turn.Turn("nm", self.tmp), gpu_turn.Turn("instai", self.tmp)

    def test_one_at_a_time(self):
        """دومی صبر می‌کند و می‌داند دستِ کیست."""
        heard = []
        self.assertTrue(self.nm.take())
        self.assertFalse(self.ia.take(heard.append, limit_s=0.6))
        self.assertEqual(heard, ["nm"])
        self.nm.give()
        self.assertTrue(self.ia.take(limit_s=0.6))
        self.ia.give()

    def test_a_long_queue_lets_the_other_in(self):
        """صفِ بلندِ یکی، دیگری را گرسنه نمی‌گذارد."""
        order = []
        self.nm.take()
        t = threading.Thread(target=lambda: (self.ia.take(), order.append("instai"), self.ia.give()))
        t.start()
        time.sleep(0.8)
        for _ in range(2):
            self.nm.give()
            self.nm.take()
            order.append("nm")
        self.nm.give()
        t.join(20)
        self.assertEqual(order, ["instai", "nm", "nm"])


class AgentTests(unittest.TestCase):
    """عامل کِی نوبت می‌گیرد و کِی پس می‌دهد."""

    def setUp(self):
        """عامل با پوشهٔ نوبتِ جدا."""
        self.tmp = tempfile.mkdtemp(prefix="nm-turn-")
        p = mock.patch.object(agent, "CARD_TURN", gpu_turn.Turn("nm", self.tmp))
        p.start()
        self.addCleanup(p.stop)
        agent._CARD_HELD["uid"] = ""

    @staticmethod
    def job(kind, payload=None, uid="u1"):
        """یک کارِ ساده."""
        said = []
        return types.SimpleNamespace(kind=kind, payload=payload or {}, uid=uid, outputs="", said=said, progress=lambda f, m="": said.append(m))

    def test_which_jobs_need_the_card(self):
        """ساختِ عکس و ویدیو و متن بله؛ خواندنِ وب، دانلود و صدای پردازنده نه."""
        for kind in ("comfy.graph", "ollama.generate", "video.lipsync", "voice.music", "edit.render"):
            self.assertTrue(agent.needs_card(kind), kind)
        for kind in ("echo", "node.update", "ig.scrape", "crawl.render", "ollama.pull", "motionlib.preview"):
            self.assertFalse(agent.needs_card(kind), kind)
        self.assertTrue(agent.needs_card("voice.tts", {"engine": "moss"}))
        self.assertFalse(agent.needs_card("voice.tts", {"engine": "piper"}))

    def test_taken_before_the_work_and_given_back_when_only_the_line_is_busy(self):
        """هنگامِ ارسالِ فایل کارت برای دیگری آزاد است؛ کارِ دیگر نوبتِ این کار را پس نمی‌دهد."""
        job = self.job("comfy.graph")
        agent.take_card_turn(job)
        self.assertEqual(agent.CARD_TURN.holder(), "nm")
        agent.give_card_turn(self.job("comfy.graph", uid="other"))
        self.assertEqual(agent.CARD_TURN.holder(), "nm")
        t = threading.Thread(target=agent.mark_delivering, args=(job,))
        t.start()
        t.join(10)
        self.assertEqual(agent.CARD_TURN.holder(), "")

    def test_the_wait_is_explained_in_persian(self):
        """وقتی InstAI کار می‌کند، کارِ NM می‌گوید منتظرِ چیست."""
        ia = gpu_turn.Turn("instai", self.tmp)
        ia.take()
        job = self.job("comfy.graph")
        threading.Timer(1.0, ia.give).start()
        agent.take_card_turn(job)
        self.assertIn("InstAI", job.said[0])
        self.assertIn("نوبت", job.said[0])
        agent.give_card_turn(job)

    def test_a_job_without_the_card_does_not_wait(self):
        """خواندنِ صفحهٔ وب منتظرِ کارت نمی‌ماند."""
        ia = gpu_turn.Turn("instai", self.tmp)
        ia.take()
        t0 = time.time()
        agent.take_card_turn(self.job("crawl.render"))
        self.assertLess(time.time() - t0, 0.5)
        ia.give()


if __name__ == "__main__":
    unittest.main()
