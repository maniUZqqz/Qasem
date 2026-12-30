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


class HeldMovement(SimpleTestCase):
    """حرکتِ «نگه دارید» که رها شده: ساختِ دوباره قابِ آخر را هم به همان حالت قفل می‌کند."""

    def remade_graph(self, visual_prompt):
        """گرافی که ساختِ دوباره به ComfyUI می‌دهد (بی سرور)."""
        graph, manifest = tasks.load_workflow("wan22_i2v", "v1")
        scene = SimpleNamespace(index=1, duration=5, narration="", visual_prompt=visual_prompt, voice_mode="", kind="")
        chosen = {"video_path": "a.mp4", "positive": "p", "negative": "n", "attempt": 1, "decision": SimpleNamespace(causes=())}
        client = mock.Mock()
        client.generate.return_value = "again.mp4"

        def run(source, **kw):
            """تعمیرِ ساختگی: یک بار نما را از نو می‌خواهد."""
            self.held = kw["hold"]
            kw["rerender"](1)
            return source, None

        with mock.patch.object(autofix, "run", side_effect=run), mock.patch.object(tasks.gpu, "before_comfyui_work"), \
                mock.patch.object(tasks.scene_state, "speaks_on_camera", return_value=False), mock.patch.object(tasks.scene_state, "compile_prompt", return_value=("p", "n")):
            tasks._autofix_segment(
                None, SimpleNamespace(store=None, id=1, frame=(480, 832), product=None), scene, chosen, SimpleNamespace(observed={}), out_dir="x", client=client,
                graph_template=graph, manifest=manifest, uploaded_name="u.png", anchor_path="s.png", lock=None, allow_people=True,
                product_image_path=None, scene_note="", watch_mouth=False, state=None, product_name="p")
        self.assertEqual(sum(n["class_type"] == "WanImageToVideo" for n in graph.values()), 1)      # گرافِ اصلی دست نخورده
        return client.generate.call_args.args[0]

    def test_a_held_stretch_gets_the_same_last_frame(self):
        sent = self.remade_graph("Candid photo of an Iranian man. He sits upright on a wooden stool, hands on his thighs, and tilts his head toward one shoulder, in a bright room with large windows")
        self.assertTrue(self.held)
        node = next(n for n in sent.values() if n["class_type"] == "WanFirstLastFrameToVideo")
        self.assertEqual(node["inputs"]["end_image"], node["inputs"]["start_image"])
        self.assertFalse(any(n["class_type"] == "WanImageToVideo" for n in sent.values()))

    def test_any_other_scene_is_made_again_as_before(self):
        sent = self.remade_graph("A cup of tea on a wooden table")
        self.assertFalse(self.held)
        self.assertTrue(any(n["class_type"] == "WanImageToVideo" for n in sent.values()))
