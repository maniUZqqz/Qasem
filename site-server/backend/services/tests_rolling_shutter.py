"""آزمونِ «رفعِ کج‌شدنِ تصویر»: فیلمِ ساختگی با رولینگ شاترِ دانسته ساخته می‌شود؛ ابزار باید همان را پیدا و صاف کند،
و به فیلمی که کج‌شدن ندارد دست نزند.

Rolling-shutter repair, checked on footage whose lean is known exactly.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from django.test import SimpleTestCase

from services.editing import edl as edl_module
from services.editing import tools
from services.editing.agent import MANUAL, run
from services.video import rolling_shutter
from services.video.ffmpeg import FFMPEG, probe_video

BIG = 1000


def _wall():
    """یک دیوارِ پر از ستون و قفسه با بافتِ ریز."""
    rng = np.random.default_rng(3)
    wall = cv2.GaussianBlur(rng.integers(0, 255, (BIG, BIG, 3)).astype(np.uint8), (0, 0), 4)
    wall = cv2.normalize(wall, None, 20, 235, cv2.NORM_MINMAX)
    for x in range(40, BIG, 110):
        cv2.rectangle(wall, (x, 0), (x + 16, BIG), (int(rng.integers(0, 255)), 40, 200), -1)
    for y in range(60, BIG, 150):
        cv2.rectangle(wall, (0, y), (BIG, y + 9), (30, int(rng.integers(0, 255)), 60), -1)
    return wall


def _camera(t):
    """دستِ لرزان: جای دوربین در لحظهٔ t ثانیه."""
    t = np.asarray(t, float)
    return np.stack([16 * np.sin(2 * np.pi * 2.7 * t) + 6 * np.sin(2 * np.pi * 5.1 * t + 1) + 60 * np.sin(2 * np.pi * 0.3 * t),
                     9 * np.sin(2 * np.pi * 2.1 * t + 2)], -1)


def film(path, readout: float, *, sideways=False, size=(480, 270), frames=54, sound=False):
    """فیلمی با رولینگ شاترِ `readout` (۰ = بی کج‌شدن)."""
    w, h = size
    wall, x, y = _wall(), *np.meshgrid(np.arange(w), np.arange(h))
    cmd = [FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", "30", "-i", "-"]
    if sound:
        cmd += ["-f", "lavfi", "-t", f"{frames / 30:.3f}", "-i", "sine=frequency=440", "-c:a", "aac"]
    writer = subprocess.Popen(cmd + ["-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    n = w if sideways else h
    line = (np.arange(n) + 0.5) / n - 0.5
    for i in range(frames):
        at = _camera((i + readout * line) / 30)
        ox, oy = (at[x, 0], at[x, 1]) if sideways else (at[y, 0], at[y, 1])
        frame = cv2.remap(wall, (x + (BIG - w) / 2 - ox).astype(np.float32), (y + (BIG - h) / 2 - oy).astype(np.float32),
                          cv2.INTER_LINEAR)
        writer.stdin.write(frame.tobytes())
    writer.stdin.close()
    writer.wait()
    return path


def lean(path) -> float:
    """چقدر حرکتِ بالای قاب با پایینِ قاب فرق دارد (پیکسل، میانگین): کج‌شدنِ لرزان."""
    motion = rolling_shutter.measure(path)
    strips = motion.columns if motion.width < motion.height else motion.bands
    return float(np.nanmean(np.abs(strips[:, 0] - strips[:, -1]).max(1)))


class RollingShutter(SimpleTestCase):
    """یافتن، صاف کردن و دست نزدن."""

    def setUp(self):
        """پوشهٔ کارِ موقت."""
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.work = Path(holder.name)

    def test_finds_the_readout_and_straightens(self):
        """سهمِ خواندن پیدا می‌شود، کج‌شدن کم می‌شود و صدا و اندازه می‌ماند."""
        src = film(self.work / "a.mp4", 0.7, sound=True)
        report = rolling_shutter.correct(src, self.work / "b.mkv")
        self.assertTrue(report.applied, report.as_dict())
        self.assertAlmostEqual(report.readout, 0.7, delta=0.12)
        self.assertFalse(report.sideways)
        self.assertLess(lean(self.work / "b.mkv"), 0.5 * lean(src))
        info = probe_video(self.work / "b.mkv")
        self.assertEqual((info["width"], info["height"], info["has_audio"]), (480, 270, True))

    def test_a_phone_held_upright_reads_sideways(self):
        """گوشیِ ایستاده تصویر را از پهلو می‌خواند؛ جهت و علامت هم درست پیدا می‌شود."""
        src = film(self.work / "a.mp4", -0.8, sideways=True, size=(270, 480))
        report = rolling_shutter.correct(src, self.work / "b.mkv")
        self.assertTrue(report.applied and report.sideways, report.as_dict())
        self.assertAlmostEqual(report.readout, -0.8, delta=0.15)
        self.assertLess(lean(self.work / "b.mkv"), 0.5 * lean(src))

    def test_clean_footage_is_left_alone(self):
        """فیلمِ لرزان ولی بی کج‌شدن (مثلِ ساختهٔ مدل) دست نمی‌خورد."""
        report = rolling_shutter.correct(film(self.work / "a.mp4", 0.0), self.work / "b.mkv")
        self.assertFalse(report.applied, report.as_dict())
        self.assertIn("ندارد", report.reason)
        self.assertFalse((self.work / "b.mkv").exists())

    def test_the_editor_uses_it_and_says_when_it_was_not_needed(self):
        """ابزارِ دستی روی فیلمِ کج اجرا می‌شود؛ روی فیلمِ سالم می‌گوید لازم نبود."""
        order = [{"tool": "rolling_shutter", "params": {"strength": 1}}]
        src = film(self.work / "a.mp4", 0.7, sound=True)
        done = run(src, self.work / "out.mp4", self.work / "w1", mode=MANUAL, operations=order)
        self.assertTrue(done.plan.edl.straighten_report["applied"])
        self.assertLess(lean(done.output), 0.5 * lean(src))
        clean = film(self.work / "c.mp4", 0.0)
        same = run(clean, self.work / "out2.mp4", self.work / "w2", mode=MANUAL, operations=order)
        self.assertTrue(any("لازم نبود" in line for line in same.plan.edl.refusals), same.plan.edl.refusals)

    def test_the_stabiliser_straightens_first_unless_told_not_to(self):
        """لرزش‌گیر خودش اول کج‌شدن را برمی‌دارد؛ با ۰ خاموش می‌شود."""
        src = film(self.work / "a.mp4", 0.7)
        for value, expected in ((1, True), (0, False)):
            order = [{"tool": "stabilize", "params": {"straighten": value}}]
            done = run(src, self.work / f"o{value}.mp4", self.work / f"s{value}", mode=MANUAL, operations=order)
            self.assertEqual(bool(done.plan.edl.straighten_report.get("applied")), expected)
            self.assertTrue(done.output and Path(done.output).exists())

    def test_a_failure_does_not_cost_the_edit(self):
        """اگر سنجش بشکند، بقیهٔ تدوین انجام می‌شود."""
        from unittest import mock

        src = film(self.work / "a.mp4", 0.7, frames=40)
        order = [{"tool": "rolling_shutter", "params": {}}, {"tool": "brightness", "params": {"amount": 0.1}}]
        with mock.patch.object(rolling_shutter, "correct", side_effect=RuntimeError("x")):
            done = run(src, self.work / "o.mp4", self.work / "w", mode=MANUAL, operations=order)
        self.assertTrue(Path(done.output).exists())
        self.assertTrue(any("کج‌شدن" in line for line in done.plan.edl.refusals))

    def test_the_tool_is_in_the_box(self):
        """ابزار در جعبه و در فهرستِ «کلِ ویدیو» هست."""
        from services.editing import timeline

        self.assertIn("rolling_shutter", tools.TOOLS)
        self.assertIn("rolling_shutter", timeline.PROGRAM_TOOLS)
        self.assertTrue(edl_module.needs_stabilization_pass(edl_module.EDL(source=Path("x"), duration=1, straighten=1.0)))
