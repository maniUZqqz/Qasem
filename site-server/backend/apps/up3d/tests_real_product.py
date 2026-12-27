"""کالای واقعی در فیلمِ سه‌بعدی: کامل در قاب، واضح و بی‌پرش (بازبینیِ ۱۴۰۵/۱۰/۰۶ روی آبپاشِ یک فروشگاه).

پنج ایراد که با رندرِ واقعی دیده و رفع شد: مدلِ فروشگاه پشتِ پایه می‌نشست، از پهنا بریده می‌شد، تار بود، در اولین قابِ ایستا یک فریم سیاه
می‌شد و نورِ «ساعتِ طلایی» همه چیز را نارنجی می‌کرد. خودِ بلندر در آزمون نیست؛ تابع‌های بی‌بلندر اجرا و بقیه از متنِ کد وارسی می‌شوند.
"""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: FitTests (قاب)، SharpTests (وضوح)، PlaceTests (جای مدل)، FlashTests (پرشِ یک‌فریمی)، GoldenHourTests (نور)
import ast
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.test import SimpleTestCase

ROOTS = [Path(settings.UP3D_ROOT), Path(settings.BASE_DIR).parent / "processing"]
SPRINKLER = (0.20, 0.12, 0.17)          # پهنا، عمق، بلندی به متر
BOTTLE = (0.06, 0.06, 0.24)


def pure(path, *names):
    """تابع‌ها و ثابت‌های نام‌برده از فایلی که بلندر می‌خواهد، بدونِ خودِ بلندر؛ ورودی: path، names؛ خروجی: فضای نام."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    keep = [n for n in tree.body if getattr(n, "name", None) in names
            or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in names)]
    space = {"math": math}
    exec(compile(ast.Module(keep, []), str(path), "exec"), space)      # کدِ خودِ پروژه
    return SimpleNamespace(**{n: space[n] for n in names})


def engine(name):
    """هر دو رونوشتِ یک فایلِ موتور (سایت و سیستمِ پردازش)؛ ورودی: name؛ خروجی: list."""
    return [r / "engine" / "up3d_engine" / name for r in ROOTS if (r / "engine").is_dir()]


class FitTests(SimpleTestCase):
    """کلِ پهنای کالا در تمامِ حرکتِ دوربین داخلِ قاب است."""

    def setUp(self):
        if str(ROOTS[0]) not in sys.path:
            sys.path.insert(0, str(ROOTS[0]))
        from up3d import templates_ad
        self.ad = templates_ad

    def test_a_wide_product_gets_a_wider_frame_in_a_vertical_film(self):
        h = self.ad.fit_height(SPRINKLER, "9:16", "push_in", 0.30)
        self.assertGreater(h, 0.30)
        self.assertLessEqual(SPRINKLER[0], h * 9 / 16 * 0.86 * self.ad.FIT_WIDTH + 1e-3)

    def test_a_slim_bottle_keeps_the_shot_as_designed(self):
        self.assertEqual(self.ad.fit_height(BOTTLE, "9:16", "push_in", 0.30), 0.30)

    def test_landscape_already_has_room(self):
        self.assertEqual(self.ad.fit_height(SPRINKLER, "16:9", "drift", 0.30), 0.30)

    def test_a_full_turn_is_measured_at_the_diagonal(self):
        self.assertGreater(self.ad.fit_height(SPRINKLER, "9:16", "turntable", 0.1), self.ad.fit_height(SPRINKLER, "9:16", "dolly_zoom", 0.1))

    def test_no_size_changes_nothing(self):
        self.assertEqual(self.ad.fit_height((0, 0, 0), "9:16", "push_in", 0.3), 0.3)


class SharpTests(SimpleTestCase):
    """دیافراگم کلِ عمقِ کالا را واضح نگه می‌دارد."""

    def setUp(self):
        self.cam = [pure(p, "COC_DIVISOR", "SWING", "product_depth", "product_fstop") for p in engine("camera.py")]

    def test_the_depth_follows_the_angle(self):
        for c in self.cam:
            self.assertAlmostEqual(c.product_depth(SPRINKLER, "push_in"), 0.12, places=3)                       # روبه‌رو: خودِ عمق
            self.assertAlmostEqual(c.product_depth(SPRINKLER, "turntable"), math.hypot(0.20, 0.12), places=3)    # چرخِ کامل: قطر

    def test_a_close_shot_is_stopped_down_but_never_opened(self):
        for c in self.cam:
            near = c.product_fstop(2.8, 0.12, 0.9, 85, 36)
            self.assertGreater(near, 8)
            self.assertLessEqual(near, 22)
            self.assertEqual(c.product_fstop(11, 0.02, 4.0, 35, 36), 11)

    def test_a_fstop_chosen_by_the_user_wins(self):
        for p in engine("camera.py"):
            self.assertIn("if prod is not None and not rnd.get('fstop') and 'fstop' not in (shot.get('params') or {}):", p.read_text(encoding="utf-8"))


class PlaceTests(SimpleTestCase):
    """مدلِ واقعیِ فروشگاه درست روی پایه می‌نشیند، نه نسبت به مبدأ جهان."""

    def test_the_model_is_placed_relative_to_its_root(self):
        for p in engine("products.py"):
            text = p.read_text(encoding="utf-8")
            body = text[text.index("def from_file"):]
            body = body[:body.index("\ndef ", 5)] if "\ndef " in body[5:] else body
            self.assertIn("o.matrix_parent_inverse = Matrix.Identity(4)", body, str(p))
            self.assertIn("o.matrix_basis = local", body)
            self.assertNotIn("root.matrix_world.inverted()", body)


class FlashTests(SimpleTestCase):
    """پس از ایستادنِ کالا صحنه از نو ساخته می‌شود تا یک فریمِ سیاه نیاید."""

    @staticmethod
    def ctx(xs):
        frames = {f: [[1, 0, 0, x], [0, 1, 0, 0], [0, 0, 1, 0]] for f, x in enumerate(xs, 1)}
        return SimpleNamespace(products={"p": SimpleNamespace(baked=frames)})

    def test_only_the_last_moving_frame_forgets_the_scene(self):
        ctx = self.ctx([0, 1, 2, 2, 2, 2])
        for p in engine("render.py"):
            forget = pure(p, "_moves", "forget_scene_after").forget_scene_after
            self.assertEqual([f for f in range(1, 6) if forget(ctx, f, f + 1)], [3])
            self.assertFalse(forget(ctx, 3, None))

    def test_a_product_that_stands_still_costs_nothing(self):
        for p in engine("render.py"):
            forget = pure(p, "_moves", "forget_scene_after").forget_scene_after
            self.assertFalse(any(forget(self.ctx([0] * 6), f, f + 1) for f in range(1, 6)))


class GoldenHourTests(SimpleTestCase):
    """نورِ «ساعتِ طلایی» رنگِ خودِ کالا را نگه می‌دارد: نورِ جلو نزدیکِ روز، گرما فقط از لبه و آسمان."""

    def test_the_front_light_is_near_daylight_and_both_copies_match(self):
        seen = []
        for r in ROOTS:
            p = r / "assets" / "lighting" / "golden_hour" / "manifest.json"
            if not p.is_file():
                continue
            m = json.loads(p.read_text(encoding="utf-8"))
            seen.append(m)
            text = json.dumps(m)
            self.assertIn("venice_sunset", text)
            self.assertIn("front_key", text)
        self.assertTrue(seen)
        self.assertTrue(all(m == seen[0] for m in seen))
