# -*- coding: utf-8 -*-
"""آزمونِ «قفلِ کالا» در ویدیو (services/video/product_lock.py): کالا در هیچ قابی عوض نمی‌شود، بریده نمی‌شود و نمی‌لغزد."""
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2
import numpy as np
from django.test import SimpleTestCase
from PIL import Image

from apps.content import product_scene, tasks
from services.video import enhance, product_lock
from services.video.ffmpeg import FFMPEG

W, H = 240, 416


def scenery(change=None, shift=0.0, n=20):
    """قاب‌های یک صحنهٔ خالیِ بافت‌دار؛ shift = جابه‌جاییِ کلِ دوربین (پیکسل)، change = قابی که صحنه از آن به بعد عوض می‌شود."""
    rng = np.random.default_rng(5)
    base = [cv2.GaussianBlur(rng.integers(40, 235, (H + 60, W + 60, 3), dtype=np.uint8), (0, 0), 2.0) for _ in range(2)]
    base = [cv2.normalize(b, None, 90, 200, cv2.NORM_MINMAX) for b in base]
    for i in range(n):
        d = shift * i / (n - 1)
        yield cv2.warpAffine(base[1 if change is not None and i >= change else 0], np.array([[1, 0, -20 + d], [0, 1, -20]], dtype=float), (W, H))


def write(path, frames):
    """قاب‌ها را یک ویدیوی کوتاه می‌کند."""
    p = subprocess.Popen([FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "16", "-i", "-", "-c:v", "libx264", "-crf", "12",
                          "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    p.wait()
    return path


def product():
    """کالای نمونه: مکعبِ سرخ با یک نوارِ آبی روی زمینهٔ شفاف."""
    im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    im.paste((205, 30, 30, 255), (20, 20, 280, 280))
    im.paste((30, 60, 200, 255), (20, 130, 280, 170))
    return im


class CameraTests(SimpleTestCase):
    """حرکتِ دوربین — 4 آزمون."""

    def test_the_product_is_never_cropped_in_any_scene(self):
        """آزمون: در هر صحنه و هر لحظه، کلِ کالا داخلِ پنجرهٔ دوربین است و پنجره از کادر بیرون نمی‌زند."""
        for box in ((0.2, 0.5, 0.6, 0.38), (0.05, 0.2, 0.9, 0.68), (0.4, 0.3, 0.2, 0.55), (0.07, 0.1, 0.86, 0.8)):
            for index in range(1, 5):
                move = product_lock.move_for(index, box)
                self.assertGreaterEqual(abs(move[0] - move[1]), 0.05, (box, index))
                for t in (0, 0.3, 0.7, 1):
                    x, y, z = product_lock.window(t, move, box)
                    self.assertTrue(0 <= x and 0 <= y and x + 1 / z <= 1.0001 and y + 1 / z <= 1.0001, (box, index, t))
                    self.assertTrue(x <= box[0] + 0.001 and box[0] + box[2] <= x + 1 / z + 0.001, (box, index, t))
                    self.assertTrue(y <= box[1] + 0.001 and box[1] + box[3] <= y + 1 / z + 0.001, (box, index, t))

    def test_the_product_stays_above_the_subtitles(self):
        """آزمون: در قابِ عمودی پایینِ کالا از ۸۰٪ کادر پایین‌تر نمی‌آید (زیرش زیرنویس است)."""
        box = (0.14, 0.2, 0.72, 0.54)
        for index in range(1, 5):
            move = product_lock.move_for(index, box)
            for t in (0, 0.5, 1):
                _x, y, z = product_lock.window(t, move, box)
                self.assertLessEqual((box[1] + box[3] - y) * z, 0.801, (index, t))

    def test_the_second_scene_is_a_closer_view(self):
        """آزمون: برشِ صحنهٔ دوم دیده می‌شود (نمای نزدیک‌تر)."""
        box = (0.2, 0.5, 0.6, 0.38)
        self.assertGreater(product_lock.move_for(2, box)[0], product_lock.move_for(1, box)[1] + 0.1)

    def test_the_prompt_animates_only_the_background(self):
        """آزمون: پرامپت دوربینِ ثابت و سطحِ خالی می‌خواهد؛ جنبش به جای صحنه می‌خورد و بارِ دوم آرام‌تر است."""
        text = product_lock.plate_prompt("wheat field, bright sunlight")
        self.assertIn("static view", text)
        self.assertIn("breeze", text)
        self.assertNotRegex(text, r"\b(?:no|people|person|hand|nothing|camera|tripod|lens)\b")      # مدل نفی را نمی‌فهمد
        self.assertNotIn("breeze", product_lock.plate_prompt("wheat field, bright sunlight", 2))
        self.assertIn("light beams", product_lock.plate_prompt("a modern gym"))
        self.assertTrue(product_lock.plate_prompt(""))
        shot = product_lock.plate_prompt("sunlit orchard, shot on a 50mm lens, the camera slowly pushes in, stone ledge")      # «camera» خودِ دوربین را واردِ کادر می‌کرد
        self.assertNotRegex(shot, r"camera|lens")
        self.assertIn("sunlit orchard", shot)
        self.assertIn("stone ledge", shot)


class DetailViewTests(SimpleTestCase):
    """نمای نزدیکِ جزئیات."""

    @staticmethod
    def part():
        """کالای ساده با یک تکهٔ برنجیِ پرجزئیات در گوشهٔ راستِ بالا."""
        im = Image.new("RGBA", (480, 832), (0, 0, 0, 0))
        im.paste((60, 62, 66, 255), (80, 300, 400, 640))
        for i in range(0, 60, 6):
            im.paste((225, 170, 40, 255) if i % 12 else (120, 80, 10, 255), (320, 330 + i, 390, 336 + i))
        return im, (80 / 480, 300 / 832, 320 / 480, 340 / 832)

    def test_the_camera_ends_on_the_detail(self):
        im, box = self.part()
        start, end = product_lock.detail_view(im, box, 1200)
        x, y, z = product_lock.glide(1, (start, end))
        self.assertTrue(x <= 320 / 480 and 390 / 480 <= x + 1 / z + 0.01, (x, z))
        self.assertTrue(y <= 330 / 832 and 390 / 832 <= y + 1 / z, (y, z))
        self.assertGreater(end[2], start[2])
        for t in (0, 0.2, 0.5, 0.8, 1):
            x, y, z = product_lock.glide(t, (start, end))
            self.assertTrue(0 <= x <= 1 - 1 / z + 1e-9 and 0 <= y <= 1 - 1 / z + 1e-9)

    def test_a_small_photo_keeps_the_whole_product(self):
        im, box = self.part()
        self.assertIsNone(product_lock.detail_view(im, box, 380))

    def test_a_view_that_only_clips_the_tip_is_not_a_close_up(self):
        """فیلمِ آبپاش (سناریوی ۲۶): بزرگ‌نماییِ ۱٫۴۹ فقط سرِ لوله را بیرونِ کادر می‌برد؛ یا واقعاً نزدیک، یا کلِ کالا."""
        im, box = self.part()
        for width in range(380, 1300, 40):
            view = product_lock.detail_view(im, box, width)
            if view:
                self.assertLessEqual(1 / view[1][2], (1 - product_lock.CLOSE_HIDES) * max(box[2], box[3]) + 1e-6)

    def test_a_middling_photo_gets_a_gentler_close_up(self):
        im, box = self.part()
        (_x, _y, near), (_a, _b, z) = product_lock.detail_view(im, box, 580)
        self.assertTrue(product_lock.CLOSE_LEAST <= z < product_lock.CLOSE[1] and 1 < near < z, (near, z))
        self.assertLessEqual(box[2] * product_lock.OUT_SHORT * z * product_lock.SHARP, 580.5)         # تیزی همان است که قول داده‌ایم


class TrackTests(SimpleTestCase):
    """دنبال کردنِ سطح و پیدا کردنِ بخشِ سالم — 4 آزمون."""

    def _track(self, **kw):
        """قاب‌های خاکستریِ صحنه را دنبال می‌کند."""
        return product_lock.track([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in scenery(**kw)], (W / 2, H * 0.88))

    def test_a_still_camera_gives_a_perfectly_still_product(self):
        """آزمون: دوربینِ ثابت ⇒ ماتریسِ همانی، بی‌هیچ لرزش."""
        path, ok, _why = self._track()
        self.assertTrue(ok)
        self.assertTrue(all(np.array_equal(m, path[0]) for m in path))

    def test_the_product_follows_the_surface(self):
        """آزمون: دوربینِ مدل ۱۲ پیکسل لغزید ⇒ کالا هم همان‌قدر."""
        path, ok, _why = self._track(shift=12)
        self.assertTrue(ok)
        self.assertAlmostEqual(path[-1][0, 2] - path[0][0, 2], 12, delta=1.2)
        self.assertAlmostEqual(path[-1][1, 2], 0, delta=1.0)

    def test_an_intruder_ends_the_usable_part(self):
        """آزمون: چیزی که ناگهان وارد شود پیدا می‌شود؛ حرکتِ آرامِ صحنه نه."""
        self.assertEqual(product_lock.clean_until(list(scenery(shift=12))), 20)
        frames = [f.copy() for f in scenery()]
        for f in frames[12:]:
            f[20:90, 150:230] = (60, 90, 190)
        self.assertEqual(product_lock.clean_until(frames), 7)
        slow = [f.copy() for f in scenery(n=30)]                                         # از لبه کم‌کم وارد می‌شود
        for i, f in enumerate(slow[14:]):
            f[200:280, W - 6 * (i + 1):] = (60, 90, 190)
        self.assertTrue(8 <= product_lock.clean_until(slow) <= 14)

    def test_a_leaf_in_the_wind_is_not_an_intruder(self):
        """آزمون: تکانِ یک‌بارهٔ برگ و جنبشِ همیشگیِ همان گوشه صحنه را ثابت نمی‌کند (ویدیوی آبپاشِ اباوان، ۱۴۰۵/۱۰/۰۷)."""
        frames = [f.copy() for f in scenery(n=30)]
        frames[5][300:340, 40:80] = np.clip(frames[5][300:340, 40:80].astype(int) + 34, 0, 255).astype(np.uint8)
        frames = frames[:5] + [frames[5]] * 25                                           # برگ یک بار جابه‌جا شد و همان‌جا ماند
        self.assertEqual(product_lock.clean_until(frames), 30)

    def test_a_short_background_clip_covers_the_whole_scene(self):
        """آزمون: کلیپِ زمینه دستِ بالا ۴۹ قاب است و صحنه همان طولِ خواسته‌شده را دارد."""
        self.assertEqual((product_lock.plate_frames(81), product_lock.plate_frames(33)), (49, 33))
        self.assertEqual(product_lock.plate_frames(81) % 4, 1)
        folder = Path(tempfile.mkdtemp(prefix="nm-lock-"))
        plate = write(folder / "plate.mp4", scenery(n=30))
        layer, shade, box = product_scene.lock_parts(product(), (W, H))
        product_scene_path = folder / "scene.png"
        Image.new("RGB", (W, H), (150, 150, 150)).save(product_scene_path)
        report = product_lock.compose(plate, product_lock.Lock(product_scene_path, layer, shade, box), folder / "out.mp4", frames_wanted=50)
        self.assertEqual(report["frames"], 100)                                          # ۵۰ قابِ ۱۶تایی ⇒ ۱۰۰ قابِ ۳۲تایی
        self.assertFalse(report["still_plate"])

    def test_the_usable_part_fills_the_whole_scene(self):
        """آزمون: بخشِ سالم به اندازهٔ کلِ صحنه پخش می‌شود و هیچ‌وقت از آن بیرون نمی‌زند."""
        self.assertEqual(product_lock.timeline(81, 81), [float(i) for i in range(81)])
        for good in (64, 45, 30):
            at = product_lock.timeline(81, good)
            self.assertEqual(len(at), 81)
            self.assertTrue(0 <= min(at) and max(at) <= good - 1 + 1e-6)
            self.assertLess(max(abs(a - b) for a, b in zip(at, at[1:])), 1.6)
        self.assertEqual(set(product_lock.timeline(81, 10)), {0.0})


class ComposeTests(SimpleTestCase):
    """نشاندنِ کالا روی قاب‌ها — 2 آزمون."""

    def _made(self, index=1, **kw):
        """یک ویدیوی کامل می‌سازد؛ خروجی: (گزارش، قاب‌ها)."""
        folder = Path(tempfile.mkdtemp(prefix="nm-lock-"))
        plate = write(folder / "plate.mp4", scenery(**kw))
        layer, shade, box = product_scene.lock_parts(product(), (W, H))
        out = folder / "out.mp4"
        report = product_lock.compose(plate, product_lock.Lock(plate, layer, shade, box), out, index=index)
        cap, frames = cv2.VideoCapture(str(out)), []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            frames.append(f)
        return report, frames

    def test_the_product_keeps_its_shape_and_colour_in_every_frame(self):
        """آزمون: مکعبِ سرخ در همهٔ قاب‌ها همان مکعب است: رنگِ ثابت، نسبتِ ثابت، نوارِ آبی سرِ جایش."""
        report, frames = self._made(shift=10)
        self.assertEqual((report["frames"], report["fps"], len(frames)), (40, 32.0, 40))      # ۲۰ قابِ ۱۶ِ مدل ⇒ ۴۰ قابِ ۳۲، همان مدت
        self.assertEqual((frames[0].shape[1], frames[0].shape[0]), (720, 1248))
        for f in frames:
            b, g, r = [f[..., i].astype(int) for i in range(3)]
            ys, xs = np.where((r > 150) & (g < 80) & (b < 80))
            w, h = xs.max() - xs.min(), ys.max() - ys.min()
            self.assertAlmostEqual(w / h, 1.0, delta=0.03)
            self.assertLess(abs(np.median(r[ys, xs]) - 205), 14)
            band = f[int(ys.min() + h * 0.5), int(xs.min() + w * 0.5)]
            self.assertGreater(int(band[0]), 140)

    def test_a_scene_that_changes_keeps_its_first_picture(self):
        """آزمون: صحنهٔ عوض‌شده ⇒ قابِ اول ثابت، ولی دوربین و کالا هنوز حرکتِ نرم دارند."""
        report, frames = self._made(change=8)
        self.assertTrue(report["still_plate"])
        self.assertEqual(report["frames"], 40)
        self.assertLess(np.abs(frames[10][:200].astype(int) - frames[9][:200]).mean(), 12)


class JoinTests(SimpleTestCase):
    """دوختِ صحنهٔ قفل‌شده و صحنهٔ خودِ مدل — ۱ آزمون."""

    def test_a_slow_scene_is_smoothed_before_the_join(self):
        """آزمون: صحنهٔ ۱۶ قابِ کوچک کنارِ صحنهٔ ۳۲ قابِ بزرگ ⇒ ویدیوی ۳۲ قاب با اندازهٔ بزرگ‌تر و همان مدت."""
        from services.video.ffmpeg import FFMPEG, concat_videos, probe_video

        folder = Path(tempfile.mkdtemp(prefix="nm-lock-"))
        for name, size, fps in (("a", "120x208", 16), ("b", "180x312", 32)):
            subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={fps}:duration=1", "-pix_fmt", "yuv420p", str(folder / f"{name}.mp4")], check=True)
        parts = [folder / "a.mp4", folder / "b.mp4"]
        with mock.patch.object(enhance, "config", return_value={**enhance.config(), "enabled": True}):
            even = enhance.even_rate(parts, folder)
        self.assertEqual([p.name for p in even], ["a_smooth.mp4", "b.mp4"])
        self.assertEqual(enhance.even_rate([parts[1], parts[1]], folder), [parts[1], parts[1]])
        info = probe_video(concat_videos(even, folder / "out.mp4"))
        self.assertEqual((info["width"], info["height"]), (180, 312))
        self.assertAlmostEqual(info["fps"], 32, delta=0.1)
        self.assertAlmostEqual(info["duration"], 2.0, delta=0.07)


class SceneTests(SimpleTestCase):
    """کجا قفل به کار می‌رود — 4 آزمون."""

    def _scene(self, index=1, transition="NEW_SCENE"):
        """صحنهٔ نمونه."""
        return SimpleNamespace(index=index, transition=transition, state={}, speaker_on_camera=False, script=SimpleNamespace(frame=(W, H), scenes=SimpleNamespace(count=lambda: 3)))

    def test_the_layer_sits_where_the_plate_expects_it(self):
        """آزمون: جای کالا در لایهٔ ریز همان جای کادرِ Wan است، حتی برای عکسِ کوچک."""
        for size in ((300, 300), (60, 60), (900, 120)):
            cut = Image.new("RGBA", size, (200, 40, 40, 255))
            small = (product_scene.lay if product_scene.is_long(cut) else product_scene.prepare)(cut, (480, 832), "TALL_VIDEO")
            layer, shade, box = product_scene.lock_parts(cut, (480, 832), "TALL_VIDEO")
            self.assertEqual((layer.size, shade.size), ((960, 1664), (960, 1664)))
            for a, b, side in zip(box, small.box, (480, 832, 480, 832)):
                self.assertAlmostEqual(a, b / side, delta=0.012)
            self.assertLess(np.asarray(shade).min(), 200)

    def test_a_sprinkler_field_shows_distant_water(self):
        """آزمون: مزرعهٔ فیلمِ آبپاش در دوردست آب دارد؛ کالای دیگر و جای دیگر دست نمی‌خورد."""
        sprinkler, phone = SimpleNamespace(name="آبپاش گیربکسی", short_description=""), SimpleNamespace(name="برنامهٔ باشگاه", short_description="")
        wet = product_scene.at_work("crop field, sunrise", sprinkler)
        self.assertIn("water spray", wet)
        self.assertIn("glittering drops", product_lock.plate_prompt(wet))
        self.assertEqual(product_scene.at_work("crop field, sunrise", phone), "crop field, sunrise")
        self.assertEqual(product_scene.at_work("wooden table, workshop", sprinkler), "wooden table, workshop")
        self.assertEqual(product_scene.at_work("", None), "")

    def test_people_and_worn_goods_go_the_old_way(self):
        """آزمون: صحنهٔ آدم‌دار و عکسی که بریده نمی‌شود قفل نمی‌شود."""
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            self.assertIsNone(tasks._product_lock(None, self._scene(), "/tmp", f.name, None, None, allow_people=True, cuts={}))
            with mock.patch.object(product_scene, "cutout", return_value=None):
                self.assertIsNone(tasks._product_lock(None, self._scene(), "/tmp", f.name, None, None, allow_people=False, cuts={}))

    def test_a_continuing_scene_reuses_the_same_place(self):
        """آزمون: صحنهٔ ادامه همان صحنهٔ خالی را می‌گیرد؛ FLUX دوباره صدا زده نمی‌شود و عکس یک بار بریده می‌شود."""
        folder = Path(tempfile.mkdtemp(prefix="nm-lock-"))
        photo = folder / "p.png"
        product().save(photo)
        Image.new("RGB", (W, H), (180, 180, 170)).save(folder / "plate_1_scene.png")
        cuts = {}
        near = ((0.5, 0.5, 1.5), (0.6, 0.4, 2.0))
        with mock.patch.object(product_scene, "plate", side_effect=AssertionError("no new scene")), mock.patch.object(product_lock, "detail_view", return_value=near), \
                mock.patch.object(product_scene, "cutout", return_value=product()) as cut, mock.patch.object(product_scene, "stage_of_state", return_value="a field"):
            for index in (2, 3):
                lock = tasks._product_lock(None, self._scene(index, "CONTINUE"), folder, photo, None, None, allow_people=False, cuts=cuts)
                self.assertTrue(lock.plate.exists())
                self.assertEqual(lock.view, near if index == 2 else None)
        self.assertEqual(cut.call_count, 1)

    def test_a_small_photo_gets_another_corner_instead_of_three_equal_views(self):
        """آزمون: نمای نزدیک ممکن نیست ⇒ صحنهٔ دوم صحنهٔ خالیِ تازه می‌گیرد و صحنهٔ سوم به جای اول برمی‌گردد (سناریوی ۲۶ اباوان)."""
        folder = Path(tempfile.mkdtemp(prefix="nm-lock-"))
        photo = folder / "p.png"
        product().save(photo)
        Image.new("RGB", (W, H), (180, 180, 170)).save(folder / "plate_1_scene.png")
        made = []

        def plate(_client, _cut, stage, _kind, _frame, out_dir, _seed, name):
            """صحنهٔ خالیِ تازه با رنگِ دیگر."""
            made.append(name)
            path = Path(out_dir) / f"{name}_scene.png"
            Image.new("RGB", (W, H), (40, 90, 40)).save(path)
            return path, SimpleNamespace(flat=True, box=(0, 0, 10, 10))

        with mock.patch.object(product_scene, "plate", side_effect=plate), mock.patch.object(product_lock, "detail_view", return_value=None), \
                mock.patch.object(product_scene, "cutout", return_value=product()), mock.patch.object(product_scene, "stage_of_state", return_value="a field"):
            colours = []
            for index in (2, 3, 4):
                lock = tasks._product_lock(None, self._scene(index, "CONTINUE"), folder, photo, None, None, allow_people=False, cuts={})
                colours.append(Image.open(lock.plate).convert("RGB").getpixel((3, 3)))
        self.assertEqual(made, ["plate_2"])
        self.assertEqual(colours, [(40, 90, 40), (180, 180, 170), (40, 90, 40)])

    def test_a_sprinkler_with_a_small_photo_shows_what_it_does(self):
        """آزمون: به‌جای قابِ تکراری، صحنهٔ ۲ نتیجهٔ کار است: عکسِ بی‌کالا با متنِ حرکتِ خودش؛ کالای دیگر، جای دیگر و صحنهٔ دیگر همان راهِ قبلی (فیلمِ ۵۷ اباوان)."""
        folder = Path(tempfile.mkdtemp(prefix="nm-lock-"))
        photo = folder / "p.png"
        product().save(photo)
        Image.new("RGB", (W, H), (180, 180, 170)).save(folder / "plate_1_scene.png")
        said = []

        def draw(_client, words, _size, out_dir, _seed, name):
            """عکسِ ساختگیِ نمای نتیجه."""
            said.append(words)
            path = Path(out_dir) / f"{name}_scene.png"
            Image.new("RGB", (W, H), (30, 120, 30)).save(path)
            return path

        def plate(_client, _cut, _stage, _kind, _frame, out_dir, _seed, name):
            """صحنهٔ خالیِ ساختگی."""
            path = Path(out_dir) / f"{name}_scene.png"
            Image.new("RGB", (W, H), (40, 90, 40)).save(path)
            return path, SimpleNamespace(flat=True, box=(0, 0, 10, 10))

        goods = {"آبپاش گیربکسی": SimpleNamespace(name="آبپاش گیربکسی", short_description="", store=None), "دفترچه": SimpleNamespace(name="دفترچه", short_description="", store=None)}
        with mock.patch.object(product_scene, "result_plate", side_effect=draw), mock.patch.object(product_scene, "plate", side_effect=plate), \
                mock.patch.object(product_lock, "detail_view", return_value=None), mock.patch.object(product_scene, "cutout", return_value=product()), \
                mock.patch.object(product_scene, "stage_of_state", return_value="green crop field, morning light"):
            seen = {(n, i): tasks._product_lock(None, self._scene(i, "CONTINUE"), folder, photo, None, p, allow_people=False, cuts={}).result for n, p in goods.items() for i in (2, 3)}
        self.assertIn("leaves", seen["آبپاش گیربکسی", 2])
        self.assertEqual([seen["آبپاش گیربکسی", 3], seen["دفترچه", 2], seen["دفترچه", 3]], ["", "", ""])
        self.assertEqual(len(said), 1)
        self.assertNotIn("sprinkler", said[0].lower())
        self.assertIsNone(product_scene.result_view("wooden table, workshop", goods["آبپاش گیربکسی"]))

    def test_the_final_frame_is_the_standard_size(self):
        """آزمون: ۷۲۰×۱۲۴۸ ِ صحنهٔ قفل‌شده دقیقاً ۷۲۰×۱۲۸۰ می‌شود و ویدیوی استاندارد دست نمی‌خورد."""
        self.assertEqual(enhance.target_size(720, 1248), (720, 1280, "cover"))
        self.assertEqual(enhance.target_size(720, 1280)[2], "none")
        self.assertEqual(enhance.target_size(1080, 1920)[2], "none")


class PlaceInFilmTests(SimpleTestCase):
    """نمای بی‌جا جای درست می‌گیرد؛ آبپاش در اتاقِ پذیرایی دیده نمی‌شود (فیلم‌نامهٔ ۴۹ اباوان)."""

    @staticmethod
    def film(*states):
        from types import SimpleNamespace

        rows = [SimpleNamespace(index=i, state=s) for i, s in enumerate(states, start=1)]
        script = SimpleNamespace(scenes=SimpleNamespace(all=lambda: rows))
        for row in rows:
            row.script = script
        return rows

    def test_the_place_comes_from_the_film_or_from_the_goods(self):
        from types import SimpleNamespace

        from apps.content import product_scene

        sprinkler, mug = SimpleNamespace(name="آبپاش گیربکسی", short_description=""), SimpleNamespace(name="ماگ سرامیکی", short_description="")
        rows = self.film({}, {"location": "crop field", "lighting": "sunrise"}, {"location": "workshop", "lighting": ""})
        self.assertEqual(product_scene.stage_in_film(rows[0], None, sprinkler), "crop field, sunrise")
        self.assertEqual(product_scene.stage_in_film(rows[2], None, sprinkler), "workshop")
        self.assertIn("crop field", product_scene.stage_in_film(self.film({})[0], {}, sprinkler))
        self.assertEqual(product_scene.stage_in_film(self.film({})[0], None, mug), "")
        self.assertTrue(product_scene.same_place("crop field, sunrise", "crop field, noon"))
        self.assertTrue(product_scene.same_place("", "crop field"))
        self.assertFalse(product_scene.same_place("crop field, soft morning light", "workshop, soft morning light"))
