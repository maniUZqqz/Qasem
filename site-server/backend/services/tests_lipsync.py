"""آزمونِ لب‌خوانی سمتِ سایت: گرهِ آماده یک کار برای همهٔ صحنه‌ها می‌گیرد، صحنهٔ بی‌صورت و خطا تصویرِ اول را نگه می‌دارد و هیچ خطایی بیرون نمی‌رود."""
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from django.test import SimpleTestCase

from services.video import lipsync


def scene(index, on=True, text="سلام"):
    return NS(index=index, speaker_on_camera=on, narration=text)


class OnNode(SimpleTestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        for p in (mock.patch.object(lipsync, "ready_node", return_value=True),
                  mock.patch.object(lipsync, "_to_rate", side_effect=lambda s, o, fps, duration=None: o),
                  mock.patch("services.video.ffmpeg._run"),
                  mock.patch("services.video.ffmpeg.probe_video", return_value={"fps": 16.0, "duration": 5.0}),
                  mock.patch("apps.compute.services.output_path", side_effect=lambda row, name: self.dir / name)):
            p.start()
            self.addCleanup(p.stop)

    def run_it(self, meta, scenes=None):
        scenes = scenes or [scene(0), scene(1, on=False), scene(2)]
        row = NS(timeout_s=600, result={"meta": {"scenes": meta}})
        with mock.patch("apps.compute.services.enqueue", return_value=row) as put, mock.patch("apps.compute.services.wait", return_value=row):
            got = lipsync.apply(scenes, {i: f"v{i}.mp4" for i in range(3)}, {i: f"a{i}.wav" for i in range(3)}, self.dir)
        return got, put

    def test_all_speaking_scenes_go_in_one_job(self):
        (synced, report), put = self.run_it([{"faces": 9, "file": "lips_0.mp4"}, {"faces": 9, "file": "lips_1.mp4"}])
        self.assertEqual(put.call_count, 1)
        self.assertEqual(put.call_args.args[1]["pairs"], [["scene0.mp4", "scene0.wav"], ["scene2.mp4", "scene2.wav"]])
        self.assertEqual(sorted(synced), [0, 2])
        self.assertEqual({r["status"] for r in report}, {"done"})

    def test_no_face_and_errors_keep_the_first_picture(self):
        (synced, report), _put = self.run_it([{"faces": 0, "file": ""}, {"error": "boom", "file": ""}])
        self.assertEqual(synced, {})
        self.assertEqual([r["status"] for r in report], ["skipped", "failed"])
        self.assertIn("صورتی", report[0]["note"])
        self.assertNotIn("boom", report[1]["note"])

    def test_a_silent_scene_is_skipped_and_a_dead_queue_never_raises(self):
        with mock.patch("apps.compute.services.enqueue", side_effect=RuntimeError("queue is closed")):
            synced, report = lipsync.apply([scene(0), scene(1, text="")], {0: "v", 1: "v"}, {0: "a", 1: "a"}, self.dir)
        self.assertEqual(synced, {})
        self.assertEqual(sorted(r["status"] for r in report), ["failed", "skipped"])


class Gate(SimpleTestCase):
    def test_the_job_waits_until_the_model_is_installed(self):
        from apps.compute import services as compute
        job = NS(kind="lipsync.video")
        self.assertTrue(compute.lipsync_blocked(NS(capabilities={"lipsync": True}), job))
        self.assertFalse(compute.lipsync_blocked(NS(capabilities={"lipsync_ready": True}), job))
        self.assertFalse(compute.lipsync_blocked(NS(capabilities={}), NS(kind="comfy.graph")))
