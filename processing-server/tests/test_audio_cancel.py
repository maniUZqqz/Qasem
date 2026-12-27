"""لغوِ کارِ صدا وسطِ ساخت: سایت هر چند ثانیه خبر می‌گیرد، لغو موتور را می‌بندد و کارت آزاد می‌شود.

Run: python -m unittest tests.test_audio_cancel
"""
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

PROC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROC)
os.environ.setdefault("NM_DATA", tempfile.mkdtemp(prefix="nm-test-data-"))
os.environ.setdefault("NM_DATA_POINTER", os.path.join(os.environ["NM_DATA"], "pointer.txt"))
os.environ.setdefault("NM_NO_MIGRATE", "1")
import agent  # noqa: E402


class FakeJob:
    """کارِ ساختگی: پس از چند گزارش، لغو می‌شود."""

    def __init__(self, cancel_after=None):
        self.seen, self.cancel_after = [], cancel_after

    def progress(self, fraction, message="", meta=None):
        self.seen.append((fraction, message))
        if self.cancel_after and len(self.seen) >= self.cancel_after:
            raise agent.Cancelled()


class AudioCancelTests(unittest.TestCase):
    def setUp(self):
        self.gate = threading.Event()
        self.stopped = []
        manager = mock.Mock()
        manager.stop.side_effect = lambda k: (self.stopped.append(k), self.gate.set())
        for p in (mock.patch.object(agent, "AUDIO_BEAT_S", 0.05), mock.patch.object(agent, "MANAGER", manager)):
            p.start()
            self.addCleanup(p.stop)

    def slow(self, *a, **k):
        if not self.gate.wait(5):
            raise AssertionError("موتور بسته نشد")
        raise OSError("connection closed")

    def test_cancel_stops_the_engine_at_once(self):
        job = FakeJob(cancel_after=3)
        t0 = time.time()
        with mock.patch.object(agent, "http", side_effect=self.slow), self.assertRaises(agent.Cancelled):
            agent.audio_run("sfx", "http://x", {}, 600, job=job, message="m")
        self.assertEqual(self.stopped, ["sfx"])
        self.assertLess(time.time() - t0, 3)
        self.assertEqual(agent.AUDIO_BUSY.get("sfx"), 0)

    def test_progress_moves_while_the_sound_is_made(self):
        job = FakeJob()

        def work(*a, **k):
            time.sleep(0.4)
            return {"ok": True}
        with mock.patch.object(agent, "http", side_effect=work):
            self.assertEqual(agent.audio_run("sfx", "http://x", {}, 600, job=job, message="m"), {"ok": True})
        got = [f for f, _ in job.seen]
        self.assertGreaterEqual(len(got), 2)
        self.assertEqual(got, sorted(got))
        self.assertTrue(all(0.2 <= f < 0.9 for f in got))
        self.assertEqual(self.stopped, [])

    def test_engine_errors_still_reach_the_caller(self):
        with mock.patch.object(agent, "http", side_effect=OSError("boom")), self.assertRaises(agent.JobError):
            agent.audio_run("sfx", "http://x", {}, 600, job=FakeJob())


if __name__ == "__main__":
    unittest.main()
