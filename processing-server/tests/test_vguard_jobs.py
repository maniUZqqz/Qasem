"""«نگهبانِ فریم‌ها» روی نود: ثبتِ نوعِ کار، ضربان، آمادگی و خطاهای ورودی (بی مدل و بی onnxruntime).

    python -m unittest tests/test_vguard_jobs.py        (from the processing folder)
"""
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PROC = os.path.dirname(HERE)
sys.path.insert(0, PROC)
import vguard_jobs as vg  # noqa: E402


class JobError(Exception):
    def __init__(self, message, retryable=True):
        super().__init__(message)
        self.retryable = retryable


def agent(data):
    class Capabilities:
        def probe(self):
            return {"agent": "x"}

    return types.SimpleNamespace(DATA=data, DOWNLOADS=None, JobError=JobError, Capabilities=Capabilities)


class UnseenPerson(unittest.TestCase):
    """آدمی که YOLOX نمی‌بیند (کارتونِ روسری‌دار، خوابیده): نقطه‌های تن روی کلِ عکس."""

    def look(self, head, limbs=0.9):
        """خروجیِ ``unseen`` وقتی سر و شانه‌ها این اطمینان را دارند."""
        try:
            import numpy as np
            import vguard_engine as eng
        except ImportError as exc:
            self.skipTest(str(exc))
        kp = np.array([[100 + n, 200 + 2 * n, limbs] for n in range(133)], np.float32)
        kp[[0, 1, 2, 5, 6], 2] = head
        with mock.patch.object(eng, "pose", return_value=kp):
            return eng.unseen(None, np.zeros((600, 400, 3), np.uint8))

    def test_a_clear_head_and_shoulders_is_a_person(self):
        """باید نقطه‌ها، کادر و نمره برگردد تا شمردنِ دست و بریدنِ سر مثلِ هر آدمِ دیگری کار کند."""
        him = self.look(0.8)
        self.assertEqual((len(him["kp"]), him["score"]), (133, 0.8))
        x1, y1, x2, y2 = him["box"]
        self.assertTrue(0 <= x1 <= 100 and 0 <= y1 <= 200 and 232 <= x2 <= 400 and 464 <= y2 <= 600)

    def test_a_pot_or_two_people_are_not_one_person(self):
        """گلدان، دمبل و نوشته تا ۰٫۴۱ گرفتند و دو نفرِ کنارِ هم تا ۰٫۴۴."""
        self.assertIsNone(self.look(0.41))
        self.assertIsNone(self.look(0.44))


class Vguard(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)

    def test_manifest_matches_the_code(self):
        with open(os.path.join(PROC, "downloads", "vguard.json"), encoding="utf-8") as fh:
            text = fh.read()
        manifest = json.loads(text)
        self.assertIn(vg.PKG, text)
        self.assertIn(vg.PKG_HANDS, text)
        for sub, name, size in (*vg.FILES, vg.HANDS):
            if sub == "vguard":
                self.assertIn(name, text)
                self.assertIn(str(size), text)
        self.assertLess(sum(s for sub, _n, s in vg.FILES if sub == "vguard"), 400 * 1024 * 1024)
        self.assertTrue(manifest)

    def test_register_and_heartbeat(self):
        ag, handlers = agent(self.data), {}
        self.assertTrue(vg.register(ag, handlers))
        self.assertEqual(sorted(handlers), sorted(vg.KINDS))
        beat = ag.Capabilities().probe()
        self.assertTrue(beat["vguard"])
        self.assertFalse(beat["vguard_ready"])
        self.assertFalse(beat["vguard_hands"])

    def test_off_switch(self):
        with mock.patch.dict(os.environ, {"NM_VGUARD": "0"}):
            handlers = {}
            self.assertFalse(vg.register(agent(self.data), handlers))
            self.assertEqual(handlers, {})

    def test_ready_needs_every_model(self):
        ag = agent(self.data)
        with mock.patch.object(vg.multiangle_jobs, "find_python", return_value=("py", {})):
            self.assertFalse(vg.ready(ag))
            with mock.patch.object(vg, "missing_files", return_value=[]):
                self.assertTrue(vg.ready(ag))

    def test_the_download_rule_is_obeyed(self):
        ag = agent(self.data)
        ag.DOWNLOADS = mock.Mock()
        ag.DOWNLOADS.available.return_value = True
        ag.download_allowed = lambda: False                       # «فقط دستی» یا بیرون از بازه
        vg.ensure_installed(ag)
        ag.DOWNLOADS.start.assert_not_called()
        ag.download_allowed = lambda: True
        vg.ensure_installed(ag)
        ag.DOWNLOADS.start.assert_called_once_with([vg.PKG, vg.PKG_HANDS], "vguard: automatic install")

    def test_the_hand_counter_is_optional(self):
        """نگهبان بی شمارندهٔ دست هم آماده است؛ فقط همان یک بسته خواسته می‌شود."""
        ag = agent(self.data)
        ag.DOWNLOADS, ag.download_allowed = mock.Mock(), lambda: True
        ag.DOWNLOADS.available.return_value = True
        with mock.patch.object(vg, "missing_files", side_effect=lambda root, files=vg.FILES: [] if files is vg.FILES else ["x"]), \
                mock.patch.object(vg.multiangle_jobs, "find_python", return_value=("py", {})):
            self.assertTrue(vg.ready(ag))
            vg.ensure_installed(ag)
        ag.DOWNLOADS.start.assert_called_once_with([vg.PKG_HANDS], "vguard: automatic install")

    def test_bad_input_is_not_retried(self):
        job = types.SimpleNamespace(payload={"videos": []})
        with self.assertRaises(JobError) as caught:
            vg.run_scan(job, agent(self.data))
        self.assertFalse(caught.exception.retryable)


if __name__ == "__main__":
    unittest.main()
