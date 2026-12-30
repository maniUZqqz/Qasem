"""پاک کردنِ نشانِ برندی که مدلِ ویدیو روی لباس کشیده (brandmark.py): روی کلیپِ ساختگی، بی مدل و بی کارتِ گرافیک.

    python -m unittest tests/test_brandmark.py        (from the processing folder)
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

PROC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROC)
try:
    import cv2
    import numpy as np

    import brandmark as bm
except ImportError as exc:
    raise unittest.SkipTest(str(exc))

W, H, FRAMES = 240, 416, 24
BODY = (60, 60, 190, 400)


def picture(i=0, mark=True, shape="tick"):
    """قابِ یک آدمِ ساده با شلوارِ تیره؛ نشانِ روشن روی شلوار آرام جابه‌جا می‌شود."""
    img = np.full((H, W, 3), (200, 190, 215), np.uint8)
    cv2.rectangle(img, (70, 80), (180, 240), (170, 220, 180), -1)
    cv2.rectangle(img, (70, 240), (180, 395), (70, 58, 62), -1)
    if mark:
        at = np.array([128 + i * 0.6, 318 + i * 0.3])
        if shape == "tick":
            pts = (bm._outline() - bm._outline().mean(0)) * 1.35 + at
        else:
            pts = np.array([[-12, -5], [12, -5], [12, 5], [-12, 5]], float) + at
        cv2.fillPoly(img, [np.round(pts * 8).astype(np.int32)], (245, 245, 245), cv2.LINE_AA, 3)
    return img


def rows(frames, boxes=(BODY,)):
    """خروجیِ look برای همهٔ قاب‌ها."""
    return [bm.look(f, list(boxes)) for f in frames]


class Finding(unittest.TestCase):
    """چه چیزی نشان است و چه چیزی نیست."""

    def test_a_tick_that_travels_with_the_cloth_is_found_in_every_frame(self):
        """نشانی که با پارچه جابه‌جا می‌شود در همهٔ قاب‌ها پیدا می‌شود."""
        count, todo = bm.plan(rows([picture(i) for i in range(FRAMES)]), (H, W))
        self.assertEqual((count, sorted(todo)), (1, list(range(FRAMES))))

    def test_a_label_a_plain_cloth_and_a_flash_are_left_alone(self):
        """مستطیل نشان نیست؛ پارچهٔ ساده چیزی ندارد؛ لکه‌ای که فقط چهار قاب هست اتفاق است."""
        for frames in ([picture(i, shape="label") for i in range(FRAMES)], [picture(i, mark=False) for i in range(FRAMES)],
                       [picture(i, mark=i < 4) for i in range(FRAMES)]):
            self.assertEqual(bm.plan(rows(frames), (H, W)), (0, {}))

    def test_only_people_are_searched(self):
        """نشان بیرون از کادرِ آدم (دیوار، کالا) دست نمی‌خورد."""
        self.assertEqual(bm.plan(rows([picture(i) for i in range(FRAMES)], boxes=[(60, 60, 190, 200)]), (H, W))[0], 0)
        self.assertEqual(bm.look(picture(), []), [])

    def test_an_eyebrow_and_a_hair_line_are_never_a_mark(self):
        """ابروی تیره روی پوست درست شکلِ نشان است؛ خطِ ریزتر از سه درصدِ پهنای قاب هم نشان نیست."""
        skin = []
        for i in range(FRAMES):
            img = picture(i, mark=False)
            cv2.rectangle(img, (70, 240), (180, 395), (150, 182, 232), -1)
            pts = (bm._outline() - bm._outline().mean(0)) * 1.35 + np.array([128, 318])
            cv2.fillPoly(img, [np.round(pts * 8).astype(np.int32)], (40, 45, 60), cv2.LINE_AA, 3)
            skin.append(img)
        self.assertEqual(bm.plan(rows(skin), (H, W)), (0, {}))
        self.assertTrue(bm._skin(np.array([[150, 182, 232]], np.uint8)) and not bm._skin(np.array([[70, 58, 62]], np.uint8)) and not bm._skin(np.array([[128, 128, 128]], np.uint8)))
        wide = [cv2.copyMakeBorder(picture(i), 0, 0, 0, 1700, cv2.BORDER_CONSTANT, value=(200, 190, 215)) for i in range(FRAMES)]
        self.assertEqual(bm.plan(rows(wide), wide[0].shape[:2])[0], 0)

    def test_the_customers_own_product_is_recognised(self):
        """عکسِ کالایی که خودش نشان را دارد، در اندازهٔ کوچک و بزرگ."""
        self.assertTrue(bm.has_mark(picture()))
        self.assertTrue(bm.has_mark(cv2.resize(picture()[280:360, 80:176], None, fx=6, fy=6, interpolation=cv2.INTER_CUBIC)))
        self.assertFalse(bm.has_mark(picture(mark=False)))
        self.assertFalse(bm.has_mark(picture(shape="label")))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is not on the PATH")
class Cleaning(unittest.TestCase):
    """فایلِ پاک‌شده: نشان نیست، شمارِ قاب‌ها و صدا و بقیهٔ تصویر همان است."""

    def setUp(self):
        """پوشهٔ موقت و یک کلیپِ کوچکِ صدادار با نشان."""
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.video, self.out = os.path.join(self.dir, "a.mp4"), os.path.join(self.dir, "b.mp4")
        raw = b"".join(picture(i).tobytes() for i in range(FRAMES))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (W, H), "-r", "16", "-i", "-", "-f", "lavfi", "-i", "sine=440:d=1.5",
                        "-shortest", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", self.video], input=raw, check=True)

    def read(self, path):
        """همهٔ قاب‌های یک فایل."""
        cap, out = cv2.VideoCapture(path), []
        while True:
            ok, f = cap.read()
            if not ok:
                cap.release()
                return out
            out.append(f)

    def test_the_mark_is_gone_and_nothing_else_changed(self):
        """نشان در فایلِ تازه پیدا نمی‌شود و بقیهٔ تصویر، شمارِ قاب‌ها و صدا همان است."""
        before = self.read(self.video)
        count, todo = bm.plan(rows(before), (H, W))
        self.assertEqual(count, 1)
        self.assertTrue(bm.clean_file(self.video, self.out, todo, (H, W), 16.0, "ffmpeg"))
        after = self.read(self.out)
        self.assertEqual(len(after), len(before))
        self.assertEqual(bm.plan(rows(after), (H, W))[0], 0)
        cloth = np.array([f[300:350, 100:170].max() for f in after])
        self.assertLess(cloth.max(), 110)                                                  # پیش از این ۲۴۵ بود
        away = max(np.abs(a[:230].astype(int) - b[:230]).mean() for a, b in zip(after, before))
        self.assertLess(away, 1.5)
        said = subprocess.run(["ffmpeg", "-hide_banner", "-i", self.out], capture_output=True).stderr.decode("utf-8", "replace")
        self.assertIn("Audio: aac", said)

    def test_nothing_to_clean_or_a_broken_ffmpeg_leaves_no_file(self):
        """کارِ خالی یا ffmpeg ِ خراب ⇒ فایلی نمی‌ماند و False."""
        self.assertFalse(bm.clean_file(self.video, self.out, {}, (H, W), 16.0, "ffmpeg"))
        with self.assertRaises(OSError):
            bm.clean_file(self.video, self.out, {0: bm.spots(picture())}, (H, W), 16.0, os.path.join(self.dir, "no-ffmpeg"))
        self.assertFalse(os.path.exists(self.out))


if __name__ == "__main__":
    unittest.main()
