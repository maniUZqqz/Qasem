"""وصلِ تعمیرِ خودکار به خطِ تولید (tasks._autofix_segment): بی تغییر ⇒ همان گزارش؛ با تغییر ⇒ QC ِ همان فایلِ تازه."""
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from services.video import autofix

from . import tasks


class Wiring(SimpleTestCase):
    def call(self, result):
        """_autofix_segment با autofix.run ِ ساختگی."""
        scene = SimpleNamespace(index=1, duration=5, narration="")
        chosen = {"video_path": "a.mp4", "positive": "p", "negative": "n", "attempt": 1, "decision": SimpleNamespace(causes=())}
        with mock.patch.object(autofix, "run", return_value=result), mock.patch.object(tasks.qc, "check_segment") as check, \
                mock.patch.object(tasks, "_flag_unwanted_people"):
            check.return_value = "new-report"
            out = tasks._autofix_segment(
                None, SimpleNamespace(store=None), scene, chosen, SimpleNamespace(observed={}), out_dir="x", client=None,
                graph_template=None, manifest=None, uploaded_name="u", anchor_path="s.png", lock=None, allow_people=False,
                product_image_path=None, scene_note="", watch_mouth=False, state=None, product_name="p")
        return out, check

    def test_nothing_found_keeps_file_and_report(self):
        (path, report, record), check = self.call(("a.mp4", None))
        self.assertEqual((path, record), ("a.mp4", None))
        check.assert_not_called()

    def test_trimmed_file_is_checked_again_without_new_vision_call(self):
        record = {"changed": True, "steps": [{"kept": True, "action": autofix.core.TRIM}]}
        (path, report, _record), check = self.call(("b.mp4", record))
        self.assertEqual((path, report), ("b.mp4", "new-report"))
        self.assertFalse(check.call_args.kwargs["use_vision"])

    def test_regenerated_shot_is_looked_at_afresh(self):
        record = {"changed": True, "steps": [{"kept": True, "action": autofix.core.REGENERATE}]}
        _out, check = self.call(("b.mp4", record))
        self.assertTrue(check.call_args.kwargs["use_vision"])
        self.assertIsNone(check.call_args.kwargs["reuse_vision"])
