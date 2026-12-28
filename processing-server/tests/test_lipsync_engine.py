"""آزمونِ هندسهٔ لب‌خوانی (بی مدل و بی کارت): جای صورت، تکه‌های صورت‌دار، پر کردنِ جای خالی، و این‌که فقط دهان عوض شود."""
import os
import sys
import unittest

try:
    import cv2  # noqa: F401
    import numpy as np
except ImportError:
    raise unittest.SkipTest("numpy + OpenCV live in the node's own environment")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lipsync_engine as L  # noqa: E402


def face(cx=300, cy=200, s=2.0, turn=0.0):
    p = (L.TEMPLATE - L.TEMPLATE.mean(0)) * s
    c, d = np.cos(turn), np.sin(turn)
    return p @ np.array([[c, d], [-d, c]]) + (cx, cy)


class Geometry(unittest.TestCase):
    def test_the_face_lands_on_the_template(self):
        for turn in (0.0, 0.35, -0.6):
            m = L.affine(face(turn=turn))
            got = (m[:, :2] @ face(turn=turn).T + m[:, 2:]).T
            np.testing.assert_allclose(got, L.TEMPLATE * L.STRETCH, atol=1e-6)

    def test_runs_bridge_a_blink_but_not_a_cut(self):
        p = [face()] * 6 + [None] * 2 + [face()] * 6 + [None] * 20 + [face()] * 5 + [None] * 9 + [face()] * 2
        self.assertEqual(L.runs(p), [(0, 14), (34, 39)])
        q = L.fill(list(p), 0, 14)
        self.assertTrue(all(x is not None for x in q[:14]))

    def test_smoothing_keeps_a_still_face_still_and_ignores_the_other_side_of_a_cut(self):
        p = L.smooth([face(300)] * 4 + [face(900)] * 4)
        np.testing.assert_allclose(p[3], face(300), atol=1e-6)
        np.testing.assert_allclose(p[4], face(900), atol=1e-6)

    def test_only_the_mouth_changes(self):
        keep = cv2.imread(os.path.join(L.VENDOR, "mask.png"))[..., 0] / 255.0
        a = L.alpha_mask(keep.astype(np.float32))
        self.assertEqual(float(a[:80].max()), 0.0)          # چشم‌ها دست‌نخورده
        self.assertGreater(float(a[180, 128]), 0.95)        # دهان کاملِ تازه
        frame = np.full((400, 600, 3), 90, np.uint8)
        m = L.affine(face())
        out = L.paste(frame.copy(), np.full((L.SIZE, L.SIZE, 3), 200, np.uint8), m, a)
        eye = face()[:2].mean(0).astype(int)
        self.assertEqual(out[eye[1], eye[0], 0], 90)
        self.assertEqual(int(out.max()), 200)
        self.assertTrue((out[:60] == 90).all() and (out[:, :70] == 90).all())

    def test_the_colour_of_the_patch_follows_the_skin(self):
        rng = np.random.default_rng(1)
        skin = rng.integers(90, 160, (L.SIZE, L.SIZE, 3)).astype(np.uint8)
        keep = np.ones((L.SIZE, L.SIZE), np.float32)
        keep[120:220, 60:200] = 0
        out = L.match_colour(skin.astype(np.float32) * 0.9 + 25, skin, keep)
        self.assertLess(float(np.abs(out - skin).mean()), 1.0)


if __name__ == "__main__":
    unittest.main()
