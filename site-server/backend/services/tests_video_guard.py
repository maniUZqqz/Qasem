"""آزمونِ نگهبانِ همهٔ فریم‌ها (guard_core) و تعمیرِ خودکار (autofix)؛ بی دیتابیس و بی سرورِ پردازش."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from services.video import autofix
from services.video import guard_core as core
from services.video.ffmpeg import FFMPEG, probe_video

W, H = 480, 832


def person(box=(100, 100, 300, 700), *, arm=80.0, hand_conf=0.9, hand_size=30.0):
    """آدمِ ساختگی با ۱۳۳ نقطه؛ درازیِ ساعد و دستِ چپ قابلِ تغییر."""
    kp = [[200.0, 150.0, 0.0] for _ in range(133)]

    def put(i, x, y, c=0.9):
        """یک نقطه."""
        kp[i] = [float(x), float(y), c]

    put(5, 160, 250)
    put(6, 240, 250)
    put(11, 170, 420)
    put(12, 230, 420)
    put(7, 140, 330)
    put(9, 140, 330 + arm)
    for k in range(21):
        put(91 + k, 140 + (k % 5) * hand_size / 4, 330 + arm + (k // 5) * hand_size / 4, hand_conf)
    return {"box": list(box), "score": 0.8, "kp": kp}


def frame(people=(), faces=(), objects=(), bad=0.001):
    """یک فریمِ مشاهده."""
    return {"people": list(people), "faces": list(faces), "objects": list(objects), "flow": {"bad": bad}}


def clip(frames):
    """مشاهده‌های یک کلیپ."""
    return {"fps": 16.0, "width": W, "height": H, "frames": frames}


def kinds(report, *, acting=None):
    """نوعِ بازه‌ها."""
    return sorted({w["kind"] for w in report["windows"] if acting is None or w["acting"] is acting})


CAT = [15, 0.9, [200, 500, 400, 700]]


class GuardRules(SimpleTestCase):
    """هر قانون: یک بار روی خرابی، یک بار روی سالم."""

    def test_clean_clip_has_no_window(self):
        report = core.analyze(clip([frame([person()]) for _ in range(40)]))
        self.assertEqual(report["windows"], [])
        self.assertEqual(core.plan_repair(report).action, core.ACCEPT)

    def test_stretching_limb_is_recorded_only(self):
        frames = [frame([person(arm=200 if 20 <= i <= 24 else 80)]) for i in range(40)]
        report = core.analyze(clip(frames))
        self.assertIn(core.BODY, kinds(report, acting=False))
        self.assertEqual(core.plan_repair(report).action, core.ACCEPT)

    def test_collapsing_hand_is_recorded_only(self):
        frames = [frame([person(hand_conf=0.2 if 20 <= i <= 25 else 0.9)]) for i in range(40)]
        report = core.analyze(clip(frames))
        self.assertEqual(kinds(report), [core.HAND])
        self.assertFalse(report["windows"][0]["acting"])
        self.assertIn("دست", report["windows"][0]["why_fa"])

    def test_face_drift_is_recorded_only(self):
        frames = [frame(faces=[{"sim": 0.05 if i > 20 else 0.8}]) for i in range(40)]
        report = core.analyze(clip(frames))
        self.assertEqual(kinds(report, acting=False), [core.FACE])

    def test_motion_spike_acts_and_steady_motion_does_not(self):
        spike = core.analyze(clip([frame(bad=0.4 if i == 20 else 0.002) for i in range(40)]))
        self.assertEqual(kinds(spike, acting=True), [core.MOTION])
        busy = core.analyze(clip([frame(bad=0.15) for _ in range(40)]))
        self.assertEqual(busy["windows"], [])

    def test_person_in_product_only_scene(self):
        hand = person(box=(100, 300, 380, 700))
        frames = [frame([hand] if i >= 30 else []) for i in range(40)]
        only_product = core.analyze(clip(frames), allow_people=False)
        self.assertEqual(kinds(only_product, acting=True), [core.PERSON])
        wanted = core.analyze(clip(frames), allow_people=True)
        self.assertNotIn(core.PERSON, kinds(wanted, acting=True))

    def test_tiny_person_picture_on_a_screen_is_ignored(self):
        picture = person(box=(10, 10, 70, 130))
        report = core.analyze(clip([frame([picture]) for _ in range(40)]), allow_people=False)
        self.assertNotIn(core.PERSON, kinds(report))

    def test_animal_walking_in(self):
        report = core.analyze(clip([frame(objects=[CAT] if i >= 25 else []) for i in range(40)]))
        self.assertEqual(kinds(report, acting=True), [core.OBJECT])

    def test_animal_present_from_start_small_blob_and_other_things_are_ignored(self):
        always = [frame(objects=[CAT]) for _ in range(40)]
        small = [frame(objects=[[14, 0.6, [0, 0, 40, 40]]] if i > 25 else []) for i in range(40)]
        plane = [frame(objects=[[4, 0.9, [100, 100, 400, 600]]] if i > 25 else []) for i in range(40)]
        for frames in (always, small, plane):
            self.assertEqual(core.analyze(clip(frames))["windows"], [])


def report_with(f0, f1, *, frames=81, kind=core.MOTION):
    """گزارشِ ساختگی با یک بازهٔ عمل‌کننده."""
    return {"frames": frames, "fps": 16.0, "windows": [{"f0": f0, "f1": f1, "kind": kind, "severity": 0.8, "acting": True,
                                                        "why_fa": "x"}]}


class Plans(SimpleTestCase):
    """تصمیم: ببُر، بساز، از نو، عکس."""

    def test_bad_tail_is_trimmed(self):
        plan = core.plan_repair(report_with(60, 80))
        self.assertEqual((plan.action, plan.keep), (core.TRIM, (0, 57)))

    def test_bad_head_is_trimmed(self):
        plan = core.plan_repair(report_with(0, 3))
        self.assertEqual((plan.action, plan.keep), (core.TRIM, (6, 80)))

    def test_narration_longer_than_the_rest_means_rebuild(self):
        plan = core.plan_repair(report_with(60, 80), need_seconds=4.5)
        self.assertEqual(plan.action, core.REBUILD)
        self.assertEqual(plan.end, 79)

    def test_middle_is_rebuilt_between_two_good_frames(self):
        plan = core.plan_repair(report_with(30, 40))
        self.assertEqual((plan.action, plan.start, plan.end), (core.REBUILD, 28, 42))

    def test_mostly_bad_is_rendered_again(self):
        self.assertEqual(core.plan_repair(report_with(10, 70)).action, core.REGENERATE)

    def test_after_two_tries_the_photo(self):
        self.assertEqual(core.plan_repair(report_with(30, 40), rebuilds=2).action, core.FALLBACK)

    def test_better_needs_a_real_improvement(self):
        self.assertTrue(core.better(report_with(30, 32), report_with(30, 40)))
        self.assertFalse(core.better(report_with(30, 40), report_with(30, 40)))


@unittest.skipUnless(shutil.which(FFMPEG) or Path(FFMPEG).is_file(), "ffmpeg")
class Cycle(SimpleTestCase):
    """چرخهٔ تعمیر با کلیپِ واقعیِ کوچک؛ سنجش و ساختِ دوباره ساختگی‌اند."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.video = self.tmp / "segment_1.mp4"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=160x288:rate=16", "-frames:v", "81",
                        "-pix_fmt", "yuv420p", str(self.video)], check=True)
        self.clean = {"frames": 81, "fps": 16.0, "windows": [], "bad_share": 0.0}

    def full(self, report):
        """گزارش با bad_share."""
        return {"bad_share": 0.2, **report}

    def run_cycle(self, reports, **kw):
        """autofix.run با سنجش‌های آماده."""
        with mock.patch.object(autofix, "available", return_value=True), \
                mock.patch.object(autofix, "inspect", side_effect=reports):
            return autofix.run(self.video, work_dir=self.tmp, **kw)

    def test_no_capable_node_changes_nothing(self):
        with mock.patch.object(autofix, "available", return_value=False), mock.patch.object(autofix, "inspect") as look:
            self.assertEqual(autofix.run(self.video, work_dir=self.tmp), (self.video, None))
        look.assert_not_called()

    def test_switched_off(self):
        with self.settings(UPMARKET_AI={"VIDEO_AUTOFIX": False}):
            self.assertEqual(autofix.run(self.video, work_dir=self.tmp), (self.video, None))

    def test_scan_failure_changes_nothing(self):
        self.assertEqual(self.run_cycle([None]), (self.video, None))

    def test_bad_tail_is_really_cut(self):
        fixed, record = self.run_cycle([self.full(report_with(60, 80)), self.clean])
        self.assertNotEqual(fixed, self.video)
        self.assertAlmostEqual(probe_video(fixed)["duration"], 58 / 16, delta=0.1)
        self.assertTrue(record["changed"])
        self.assertIn("بریده شد", record["line_fa"])

    def test_two_useless_rebuilds_end_with_the_photo(self):
        bad = self.full(report_with(30, 40))

        def fake_rebuild(video, start, end, work, **kw):
            made = self.tmp / f"made{kw['seed']}.mp4"
            shutil.copy(video, made)
            return made

        photo = self.tmp / "anchor.png"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(self.video), "-frames:v", "1", str(photo)], check=True)
        with mock.patch.object(autofix, "rebuild_window", side_effect=fake_rebuild) as rebuild, \
                mock.patch.object(autofix, "photo_move", side_effect=lambda i, o, **kw: autofix.still_clip(
                    i, o, width=kw["width"], height=kw["height"], fps=kw["fps"], seconds=kw["seconds"])):
            fixed, record = self.run_cycle([bad, bad, bad, self.clean], anchor_path=photo)
        self.assertEqual(rebuild.call_count, core.MAX_REBUILDS)
        self.assertEqual([s["action"] for s in record["steps"]], [core.REBUILD, core.REBUILD, core.FALLBACK])
        self.assertEqual([s["kept"] for s in record["steps"]], [False, False, True])
        self.assertTrue(fixed.is_file())

    def test_locked_product_scene_is_never_patched_by_the_model(self):
        bad = self.full(report_with(30, 40))

        def rerender(number):
            path = self.tmp / f"re{number}.mp4"
            shutil.copy(self.video, path)
            return path

        with mock.patch.object(autofix, "rebuild_window") as rebuild:
            fixed, record = self.run_cycle([bad, self.clean], lock=object(), rerender=rerender)
        rebuild.assert_not_called()
        self.assertEqual(record["steps"][0]["action"], core.REGENERATE)
        self.assertEqual(fixed.name, "re1.mp4")

    def test_cancelled_job_stays_cancelled(self):
        job = mock.Mock()
        job.cancel_pending.return_value = True
        with mock.patch.object(autofix, "rebuild_window") as rebuild:
            fixed, record = self.run_cycle([self.full(report_with(30, 40))], job=job)
        rebuild.assert_not_called()
        self.assertEqual(fixed, self.video)
        self.assertTrue(record["cancelled"])

    def test_a_brand_mark_is_replaced_in_the_same_file_and_told(self):
        """نودِ گرافیک کلیپِ بی‌نشان را فرستاده: جای همان فایل می‌نشیند، شمرده می‌شود و جمله‌اش به پنل می‌رود."""
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        clip, cleaned = work / "with.mp4", work / "clean_0.mp4"
        clip.write_bytes(b"with the mark")
        cleaned.write_bytes(b"without the mark")
        self.assertEqual(autofix._take_clean({"marks": {"count": 1, "cleaned": False}}, cleaned, clip), 0)
        self.assertEqual(clip.read_bytes(), b"with the mark")
        self.assertEqual(autofix._take_clean({"marks": {"count": 2, "cleaned": True}}, cleaned, clip), 2)
        self.assertEqual(clip.read_bytes(), b"without the mark")
        self.assertEqual(autofix.line_fa({"found": [], "marks": 2}), autofix.MARK_FA)
        self.assertEqual(autofix.line_fa({"found": [], "marks": 0}), "")

    def test_persian_line_joins_the_qc_axes(self):
        out = autofix.attach({"axes": [{"name": "a"}], "overall": 90}, {"line_fa": "جمله"})
        self.assertEqual(out["axes"][-1], {"name": autofix.AXIS_NAME, "score": 100.0, "note": "جمله"})
        self.assertEqual(out["overall"], 90)
        self.assertEqual(autofix.attach({"axes": []}, None), {"axes": []})

    def test_a_long_queue_is_given_up_on(self):
        row = mock.Mock(timeout_s=600)
        row.state = row.State.QUEUED

        def fake_wait(job_row, timeout, on_tick, **kw):
            on_tick(row)

        with mock.patch("apps.compute.services.wait", side_effect=fake_wait), \
                mock.patch("apps.compute.services.cancel") as cancel, \
                mock.patch.object(autofix.time, "monotonic", side_effect=[0.0, 1000.0]):
            with self.assertRaises(TimeoutError):
                autofix._wait(row, job=None, queue_s=240)
        cancel.assert_called_once()

    def test_rebuild_runs_the_real_regen_engine_around_a_pretend_gpu(self):
        """موتورِ واقعیِ «بازسازیِ تکه» (طرح، لنگرها، گراف، دوخت) با خروجیِ ساختگیِ کارت؛ طولِ کلیپ عوض نمی‌شود."""
        from PIL import Image

        from services.video.regen import plan as planmod

        video = self.tmp / "real.mp4"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=480x832:rate=16", "-frames:v", "81",
                        "-pix_fmt", "yuv420p", str(video)], check=True)
        job_dir = self.tmp / "job"
        (job_dir / "outputs").mkdir(parents=True)
        made, sent = planmod.make_plan, {}

        def spy(*a, **kw):
            sent["plan"] = made(*a, **kw)
            return sent["plan"]

        def enqueue(kind, payload, files, **kw):
            sent.update(kind=kind, payload=payload, files=files, kw=kw)
            plan = sent["plan"]
            for chunk in plan["chunks"]:
                for n in range(chunk["length"]):
                    Image.new("RGB", Image.open(next(iter(files.values()))).size, (90, 90, 90)).save(
                        job_dir / "outputs" / f"c{chunk['index']}_{n + 1:05d}_.png")
            return mock.Mock()

        with mock.patch.object(planmod, "make_plan", side_effect=spy), \
                mock.patch("apps.compute.services.enqueue", side_effect=enqueue), \
                mock.patch("apps.compute.services.job_root", return_value=job_dir), \
                mock.patch("apps.regen.services._models_on_nodes", return_value={}), \
                mock.patch.object(autofix, "_wait", side_effect=lambda row, **kw: row):
            out = autofix.rebuild_window(video, 30, 40, self.tmp / "w", prompt="a product", seed=7)
        self.assertEqual(sent["kind"], "comfy.graph")
        self.assertEqual(sorted(sent["payload"]["uploads"]), sorted(sent["files"]))
        self.assertGreaterEqual(sent["kw"]["timeout_s"], 900)
        shape = probe_video(out)
        self.assertEqual((shape["width"], shape["height"]), (480, 832))
        self.assertAlmostEqual(shape["duration"], 81 / 16, delta=0.1)
