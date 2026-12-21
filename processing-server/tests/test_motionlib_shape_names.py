"""آزمون‌های «بررسیِ انسان‌نما بودن» (motionlib_core.bodyshape) و «نامِ امنِ Blender» (motionlib_core.naming) — فقط numpy.

    python -m unittest tests/test_motionlib_shape_names.py        (از پوشهٔ processing)
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from motionlib_core import bodyshape  # noqa: E402
from motionlib_core.naming import blender_name  # noqa: E402


def _box(cx, cy, cz, sx, sy, sz, n=400, rng=None):
    """ابرِ نقطهٔ تصادفی روی/درونِ یک جعبه (مرکز، اندازه). خروجی: (n، ۳)."""
    rng = rng or np.random.default_rng(0)
    u = rng.random((n, 3)) - 0.5
    return np.c_[cx + u[:, 0] * sx, cy + u[:, 1] * sy, cz + u[:, 2] * sz]


def humanoid_cloud(pose="T", h=1.75):
    """بدنِ مصنوعیِ ساده (پا، تنه، سر، بازو) در ژستِ T یا A یا دست‌پایین؛ Z بالا، رو به −Y."""
    r = np.random.default_rng(1)
    s = h / 1.75
    parts = [_box(-0.1 * s, 0, 0.45 * s, 0.12 * s, 0.14 * s, 0.9 * s, rng=r), _box(0.1 * s, 0, 0.45 * s, 0.12 * s, 0.14 * s, 0.9 * s, rng=r),
             _box(0, 0, 1.2 * s, 0.38 * s, 0.22 * s, 0.6 * s, rng=r), _box(0, 0, 1.62 * s, 0.18 * s, 0.2 * s, 0.24 * s, rng=r)]
    if pose == "T":
        parts += [_box(-0.55 * s, 0, 1.42 * s, 0.75 * s, 0.1 * s, 0.1 * s, rng=r), _box(0.55 * s, 0, 1.42 * s, 0.75 * s, 0.1 * s, 0.1 * s, rng=r)]
    elif pose == "A":
        parts += [_box(-0.38 * s, 0, 1.15 * s, 0.35 * s, 0.1 * s, 0.55 * s, rng=r), _box(0.38 * s, 0, 1.15 * s, 0.35 * s, 0.1 * s, 0.55 * s, rng=r)]
    else:
        parts += [_box(-0.26 * s, 0, 1.1 * s, 0.1 * s, 0.1 * s, 0.6 * s, rng=r), _box(0.26 * s, 0, 1.1 * s, 0.1 * s, 0.1 * s, 0.6 * s, rng=r)]
    return np.concatenate(parts)


class BodyShapeTests(unittest.TestCase):
    """مکعب و شیءهای غیرانسانی رد، بدنِ ایستاده در ژست‌های رایج پذیرفته."""

    def test_unit_cube_obj_is_rejected(self):
        """همان مکعبِ ۱۲مثلثیِ بازبین (۸ رأس) ⇒ رد با دلیلِ فارسی."""
        cube = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], dtype=float)
        r = bodyshape.humanoid_shape(cube, 12)
        self.assertFalse(r["ok"])
        self.assertTrue(r["reasons"] and "مثلث" in r["reasons"][0])

    def test_dense_cube_cylinder_and_bottle_are_rejected(self):
        """مکعبِ پُرمثلث، استوانه و بطری (گردن باریک ولی مقطعِ گرد) ⇒ رد."""
        self.assertFalse(bodyshape.humanoid_shape(_box(0, 0, 0.5, 1, 1, 1, n=2000), 5000)["ok"])
        t = np.random.default_rng(3).random((3000, 2))
        cyl = np.c_[0.3 * np.cos(t[:, 0] * 6.283), 0.3 * np.sin(t[:, 0] * 6.283), t[:, 1] * 1.2]
        self.assertFalse(bodyshape.humanoid_shape(cyl, 4000)["ok"])
        rad = np.where(cyl[:, 2] > 0.9, 0.08, 0.3)
        bottle = np.c_[rad * np.cos(t[:, 0] * 6.283), rad * np.sin(t[:, 0] * 6.283), cyl[:, 2]]
        r = bodyshape.humanoid_shape(bottle, 4000)
        self.assertFalse(r["ok"])
        self.assertTrue(any("گرد" in x for x in r["reasons"]))

    def test_humanoids_in_t_a_and_arms_down_pose_pass(self):
        """بدنِ مصنوعی در سه ژست و دو مقیاس (متر و سانتی‌متر) ⇒ پذیرفته."""
        for pose in ("T", "A", "down"):
            for h in (1.75, 175.0):
                r = bodyshape.humanoid_shape(humanoid_cloud(pose, h), 3000)
                self.assertTrue(r["ok"], (pose, h, r))

    def test_lying_figure_and_bad_input(self):
        """بدنِ خوابیده (قد در محورِ Y) رد؛ ورودیِ خراب ⇒ ok=False بی‌استثنا."""
        lying = humanoid_cloud("down")[:, [0, 2, 1]]
        self.assertFalse(bodyshape.humanoid_shape(lying, 3000)["ok"])
        self.assertFalse(bodyshape.humanoid_shape("x", 3000)["ok"])
        self.assertFalse(bodyshape.humanoid_shape(np.zeros((100, 3)), 3000)["ok"])


class BlenderNameTests(unittest.TestCase):
    """نامِ Action: فارسی حفظ، ۶۳ بایت، بی‌«|»؛ حالتِ ASCII برای رُبلاکس."""

    def test_persian_is_kept(self):
        """«بازبین — سلام و معرفیِ محصول» دیگر «_ _ _» نمی‌شود."""
        n = "بازبین — سلام و معرفیِ محصول"
        out = blender_name(n)
        self.assertNotIn("_", out)
        self.assertTrue(out.startswith("بازبین"))
        self.assertLessEqual(len(out.encode("utf-8")), 63)
        self.assertEqual(out.encode("utf-8").decode("utf-8"), out)      # نیم‌حرف ندارد

    def test_pipe_control_and_fallback(self):
        """«|» و نویسهٔ کنترلی حذف؛ خالی ⇒ fallback؛ ASCII-only برای متنِ فقط فارسی ⇒ fallback."""
        self.assertEqual(blender_name("Armature|Wave"), "ArmatureWave")
        self.assertEqual(blender_name("a\x00b\nc"), "abc")
        self.assertEqual(blender_name("   "), "motion")
        self.assertEqual(blender_name("سلام", "Motion_01", ascii_only=True), "Motion_01")
        self.assertEqual(blender_name("Wave — CMU 111_37", ascii_only=True), "Wave _ CMU 111_37")

    def test_long_name_cut_on_character_boundary(self):
        """نامِ بلندِ فارسی روی مرزِ نویسه بریده می‌شود."""
        out = blender_name("ب" * 100)
        self.assertLessEqual(len(out.encode("utf-8")), 63)
        self.assertEqual(set(out), {"ب"})


if __name__ == "__main__":
    unittest.main()
