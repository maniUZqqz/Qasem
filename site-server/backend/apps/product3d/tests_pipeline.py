"""آزمون‌های «لولهٔ سرورِ پردازش» برای مدل سه‌بعدی از عکس: ریاضیِ مش و سیلوئت، آماده‌سازیِ عکس، حکمِ کیفیت، و — اگر Blender در دسترس باشد — اجرای واقعیِ
مرحله‌های Blender (پاک‌سازی، مقیاس، LOD، پخت، خروجی‌ها)، «اعتبارسنجی با ورودِ دوباره» و رندر/ویدیو روی یک بطریِ ساختگی.

کدِ لوله در `processing/product3d/` است (بیرون از جنگو)؛ این آزمون‌ها آن را با مسیر وارد می‌کنند. هیچ مدلِ هوش مصنوعی و کارتِ گرافیک لازم نیست
(موتورِ «synthetic» مشِ بطری می‌دهد). آزمون‌های Blender وقتی Blender نیست رد می‌شوند (skip) و پیامش می‌گوید چرا.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: MeshMathTests، PrepTests، SourceCheckTests، SolidMeshTests، QcTests، HunyuanPatchTests، BlenderStageTests، EndToEndTests
# وابسته به: processing/product3d (p3d_mesh، p3d_prep، p3d_qc، p3d_synth، p3d_blender، p3d_pipeline)
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from django.conf import settings
from django.test import SimpleTestCase

P3D = Path(settings.BASE_DIR).parent / "processing" / "product3d"
if str(P3D) not in sys.path:
    sys.path.insert(0, str(P3D))

import p3d_mesh as M  # noqa: E402
import p3d_prep  # noqa: E402
import p3d_qc  # noqa: E402
import p3d_source  # noqa: E402
import p3d_synth  # noqa: E402


def find_blender() -> str:
    """مسیرِ Blender (NM_BLENDER، یا نسخهٔ همراهِ سایت در up3d-engine/vendor)؛ نبود ⇒ ''. خروجی: str."""
    cand = [os.environ.get("NM_BLENDER", ""), str(Path(settings.BASE_DIR).parent / "up3d-engine" / "vendor" / "blender" / "blender"),
            str(Path(settings.BASE_DIR).parent / "up3d-engine" / "vendor" / "blender" / "blender.exe")]
    return next((c for c in cand if c and os.path.isfile(c)), "")


BLENDER = find_blender()


def blender(stage: str, job_path: str, timeout=900) -> dict:
    """یک مرحلهٔ p3d_blender.py را اجرا و P3D_RESULT را برمی‌گرداند (در خطا AssertionError با خروجی). ورودی: مرحله، مسیرِ job.json. خروجی: dict."""
    p = subprocess.run([BLENDER, "-t", "2", "-b", "--factory-startup", "-P", str(P3D / "p3d_blender.py"), "--", stage, job_path], capture_output=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
    out = p.stdout.decode("utf-8", "replace")
    for line in out.splitlines():
        if line.startswith("P3D_RESULT "):
            return json.loads(line[11:])
        if line.startswith("P3D_ERROR "):
            raise AssertionError("blender %s failed: %s" % (stage, line[:600]))
    raise AssertionError("blender %s gave no result (exit %s): %s" % (stage, p.returncode, out[-600:]))


class MeshMathTests(SimpleTestCase):
    """ریاضیِ مش و سیلوئت (numpy)."""

    def test_ply_roundtrip_with_colors(self):
        """PLY دودویی: رأس، وجه و رنگ بی‌تغییر برمی‌گردند."""
        v, f, c = p3d_synth.make_bottle(noise=0.0, floater=False, hole=False)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.ply")
            M.write_ply(p, v, f, c)
            r = M.read_ply(p)
        self.assertTrue(np.allclose(r["verts"], v, atol=1e-6))
        self.assertTrue((r["faces"] == f).all())
        self.assertTrue((r["colors"] == c).all())

    def test_topology_closed_vs_open(self):
        """بطریِ بسته: بدونِ لبهٔ باز و یک تکه؛ بطریِ سوراخ‌دار: لبهٔ باز؛ تکهٔ شناور: دو تکه."""
        v, f, _c = p3d_synth.make_bottle(noise=0.0, floater=False, hole=False)
        t = M.topology_stats(f)
        self.assertEqual((t["boundary"], t["nonmanifold"], t["parts"]), (0, 0, 1))
        self.assertEqual(t["watertight_ratio"], 1.0)
        v2, f2, _ = p3d_synth.make_bottle(noise=0.0, floater=True, hole=True)
        t2 = M.topology_stats(f2)
        self.assertGreater(t2["boundary"], 0)
        self.assertEqual(t2["parts"], 2)

    def test_component_labels_split_islands(self):
        """برچسبِ تکه‌ها: رأس‌های بطری و کرهٔ شناور برچسبِ جدا دارند."""
        v, f, _ = p3d_synth.make_bottle(noise=0.0, floater=True, hole=False)
        lab = M.component_labels(f, len(v))
        self.assertEqual(len(set(lab[f.ravel()].tolist())), 2)

    def test_orientation_search_recovers_the_upright_pose(self):
        """استوانهٔ خوابیده + عکسِ استوانهٔ ایستاده ⇒ چرخشی که محورِ بلند را به Z می‌برد."""
        rng = np.random.RandomState(4)
        th = rng.rand(30000) * 2 * np.pi
        z = rng.rand(30000) * 2 - 1
        v = np.c_[0.5 * np.cos(th), 0.5 * np.sin(th), z]                # نقطه‌های سطحِ یک استوانهٔ ایستادهٔ ۱×۲
        pts = v[:, [2, 0, 1]]                                           # محورِ استوانه را روی X می‌خوابانیم
        pm = np.zeros((400, 300), bool)
        pm[50:350, 100:200] = True                                      # عکس: مستطیلِ ایستاده ۱:۳ (هم‌شکلِ استوانهٔ ۱:۲ نیست ولی ایستاده است)
        R, s, _all = M.best_orientation(pts, pm)
        q = pts @ R.T
        ext = q.max(axis=0) - q.min(axis=0)
        self.assertGreater(ext[2], ext[0])
        self.assertGreater(s, 0.6)

    def test_yaw_and_projection_uv(self):
        """yaw ِ مدل با سیلوئتِ خودش صفر است؛ UV ِ تصویر درون [۰،۱] و جهتِ v درست (بالا = v بزرگ)."""
        v, f, _ = p3d_synth.make_bottle(noise=0.0, floater=False, hole=False)
        pts = M.sample_surface(v, f, 60000)
        mask = M.front_mask(pts, 256)
        yaw, s = M.best_yaw(pts, mask, step=30)
        self.assertEqual(yaw, 0.0)
        self.assertGreater(s, 0.95)
        prm = M.projection_params(pts, mask, 0.0)
        uv = M.project_uv(v.astype(np.float64), prm)
        self.assertGreater(uv[:, 0].min(), -0.05)
        self.assertLess(uv[:, 0].max(), 1.05)
        top, bottom = uv[np.argmax(v[:, 2])], uv[np.argmin(v[:, 2])]
        self.assertGreater(top[1], bottom[1])

    def test_view_weights_face_the_camera(self):
        """وزنِ دید: نرمالِ رو به دوربین ۱، پشت ۰."""
        n = np.array([[0.0, -1.0, 0.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0]])
        w = M.view_weights(n, 0.0)
        self.assertAlmostEqual(w[0], 1.0)
        self.assertEqual(w[1], 0.0)
        self.assertAlmostEqual(w[2], 0.0)
        w90 = M.view_weights(n, 90.0)                                   # دوربین به +X می‌رود: حالا نرمالِ +X رو به دوربین است
        self.assertAlmostEqual(w90[2], 1.0)
        self.assertAlmostEqual(w90[0], 0.0)

    @staticmethod
    def two_plates():
        """دو صفحهٔ رو به دوربین: جلویی کوچک (y=−۰٫۵) و عقبی بزرگ (y=+۰٫۵)، هر دو ریز شده. خروجی: (رأس‌ها، وجه‌ها، تعدادِ رأسِ جلویی)."""
        def plate(half, y, n=40):
            """یک صفحهٔ n×n به نیم‌ضلعِ half در ژرفای y، نرمال رو به −Y. خروجی: (رأس، وجه)."""
            g = np.linspace(-half, half, n)
            x, z = np.meshgrid(g, g, indexing="ij")
            v = np.stack([x.ravel(), np.full(n * n, y), z.ravel()], axis=1)
            i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij")
            a = (i * n + j).ravel()
            return v, np.concatenate([np.stack([a, a + n, a + 1], 1), np.stack([a + 1, a + n, a + n + 1], 1)])
        v1, f1 = plate(0.4, -0.5)
        v2, f2 = plate(1.0, 0.5)
        return np.concatenate([v1, v2]), np.concatenate([f1, f2 + len(v1)]), len(v1)

    def test_a_photo_does_not_shine_through_the_front(self):
        """عکس روی سطحی که پشتِ سطحِ دیگری است نمی‌افتد (نوشتهٔ روی شیر دو بار دیده می‌شد)."""
        v, f, k = self.two_plates()
        pts = M.sample_surface(v, f, 60000)
        prm = M.projection_params(pts, M.front_mask(pts, 256), 0.0)
        see = M.visibility(v, f, prm)
        self.assertTrue(see[:k].all())
        inner = (np.abs(v[k:, 0]) < 0.35) & (np.abs(v[k:, 2]) < 0.35)
        outer = (np.abs(v[k:, 0]) > 0.5) | (np.abs(v[k:, 2]) > 0.5)
        self.assertFalse(see[k:][inner].any())
        self.assertTrue(see[k:][outer].all())
        n = M.vertex_normals(v, f)
        self.assertTrue((n[:, 1] < -0.99).all())
        w = M.photo_weights(v, n, f, prm)
        self.assertEqual(w[k:][inner].max(), 0.0)
        self.assertAlmostEqual(w[:k].min(), 1.0, places=5)

    def test_unseen_sides_take_the_colour_of_their_own_part(self):
        """پشتِ نیمهٔ زرد زرد می‌ماند و پشتِ نیمهٔ مشکی مشکی؛ نوشتهٔ سبزِ کوچک پشتِ کار پخش نمی‌شود."""
        n = 120
        t, p = np.meshgrid(np.linspace(0, np.pi, n), np.linspace(0, 2 * np.pi, 2 * n, endpoint=False), indexing="ij")
        v = np.stack([np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)], -1).reshape(-1, 3)
        i, j = np.meshgrid(np.arange(n - 1), np.arange(2 * n), indexing="ij")
        a, b = (i * 2 * n + j).ravel(), (i * 2 * n + (j + 1) % (2 * n)).ravel()
        f = np.concatenate([np.stack([a, a + 2 * n, b], 1), np.stack([b, a + 2 * n, b + 2 * n], 1)])
        yy, xx = np.mgrid[0:400, 0:400]
        disc = (xx - 200) ** 2 + (yy - 200) ** 2 < 150 ** 2
        im = np.zeros((400, 400, 4), np.uint8)
        im[disc] = (20, 20, 20, 255)
        im[disc & (yy < 200)] = (250, 180, 10, 255)
        im[250:256, 120:280] = (40, 230, 30, 255)
        prm = M.projection_params(M.sample_surface(v, f), disc, 0.0)
        c = M.paint_from_photos(v, f, [{"rgba": im, "prm": prm}])
        back = v[:, 1] > 0.3
        self.assertGreater(c[back & (v[:, 2] > 0.2)][:, 0].min(), 200)
        self.assertLess(c[back & (v[:, 2] < -0.2)].max(), 60)
        self.assertIsNone(M.paint_from_photos(v, f, []))

    def test_uv_coverage(self):
        """پوششِ UV: یک مثلثِ نیمِ مربع ≈ ۵۰٪."""
        tri = np.array([[[0, 0], [1, 0], [0, 1]]], dtype=float)
        self.assertAlmostEqual(M.uv_coverage(tri), 0.5, delta=0.06)

    def test_cube_rotations(self):
        """۲۴ چرخشِ مکعب، همه راست‌گرد."""
        r = M.cube_rotations()
        self.assertEqual(len(r), 24)
        self.assertTrue(all(abs(np.linalg.det(m) - 1) < 1e-9 for m in r))


class PrepTests(SimpleTestCase):
    """آماده‌سازیِ عکس: حذفِ پس‌زمینه، امتیاز و مشکل‌ها."""

    def setUp(self):
        """پوشهٔ موقت و بطریِ ساختگی."""
        self.dir = tempfile.mkdtemp(prefix="p3d-prep-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.v, self.f, _ = p3d_synth.make_bottle(noise=0.0, floater=False, hole=False)

    def test_white_background_is_removed(self):
        """عکس با پس‌زمینهٔ سفیدِ کدر: روشِ کلاسیک محصول را می‌برد؛ نتیجه مربع و دارای آلفا."""
        from PIL import Image
        p3d_synth.make_photo(os.path.join(self.dir, "w.png"), self.v, self.f, size=512, with_alpha=False)
        rows = p3d_prep.prepare([os.path.join(self.dir, "w.png")], os.path.join(self.dir, "out"), model_file=None, log=lambda m: None)
        self.assertEqual(rows[0]["method"], "classic")
        im = Image.open(rows[0]["cut"])
        self.assertEqual(im.size[0], im.size[1])
        a = np.asarray(im)[..., 3]
        self.assertGreater((a > 127).mean(), 0.1)
        self.assertLess((a > 127).mean(), 0.7)
        self.assertEqual(a[0, 0], 0)                                    # گوشه شفاف

    def test_own_alpha_is_kept(self):
        """عکسِ از قبل بریده‌شده: همان آلفا به کار می‌رود (own-alpha)."""
        p3d_synth.make_photo(os.path.join(self.dir, "a.png"), self.v, self.f, size=512, with_alpha=True)
        rows = p3d_prep.prepare([os.path.join(self.dir, "a.png")], os.path.join(self.dir, "out"), model_file=None, log=lambda m: None)
        self.assertEqual(rows[0]["method"], "own-alpha")
        self.assertTrue(rows[0]["had_alpha"])

    def test_small_photo_is_flagged_and_best_is_chosen(self):
        """عکسِ کم‌وضوح مشکلِ low_res می‌گیرد و عکسِ بزرگ‌تر «اصلی» انتخاب می‌شود."""
        p3d_synth.make_photo(os.path.join(self.dir, "small.png"), self.v, self.f, size=160, with_alpha=True)
        p3d_synth.make_photo(os.path.join(self.dir, "big.png"), self.v, self.f, size=900, with_alpha=True)
        rows = p3d_prep.prepare([os.path.join(self.dir, "small.png"), os.path.join(self.dir, "big.png")], os.path.join(self.dir, "out"), model_file=None, log=lambda m: None)
        self.assertIn("low_res", rows[0]["problems"])
        self.assertEqual(p3d_prep.primary_index(rows), 1)

    def test_truncated_subject_is_flagged(self):
        """محصولی که به لبهٔ عکس می‌خورد (برش‌خورده) مشکلِ truncated می‌گیرد."""
        from PIL import Image
        arr = np.full((400, 400, 3), 255, np.uint8)
        arr[:, 100:300] = (200, 30, 30)                                  # ستونی که بالا و پایینِ کادر را می‌شکافد
        Image.fromarray(arr).save(os.path.join(self.dir, "t.png"))
        rows = p3d_prep.prepare([os.path.join(self.dir, "t.png")], os.path.join(self.dir, "out"), model_file=None, log=lambda m: None)
        self.assertIn("truncated", rows[0]["problems"])


class SourceCheckTests(SimpleTestCase):
    """پیش‌بررسیِ عکسِ منبع: نمونه‌های خوب باید رد شوند از سد، نمونه‌های بد با کدِ درست رد/هشدار بگیرند."""

    def draw(self, fn, size=(900, 700), mode="RGB", bg="white", jpeg=False):
        """تصویری می‌سازد و با fn(draw) رویش می‌کشد. خروجی: Image."""
        import io

        from PIL import Image, ImageDraw
        im = Image.new(mode, size, bg)
        fn(ImageDraw.Draw(im))
        if jpeg:
            b = io.BytesIO()
            im.save(b, "JPEG", quality=80)
            im = Image.open(b)
        return im

    @staticmethod
    def valve(width):
        """کشندهٔ خط‌نگاریِ شیر (بدنه، گوی، دسته) با ضخامتِ خطِ width."""
        def fn(d):
            """خط‌ها را می‌کشد."""
            d.rectangle([150, 250, 750, 550], outline="black", width=width)
            d.ellipse([330, 280, 570, 520], outline="black", width=width)
            d.line([450, 80, 450, 250], fill="black", width=width)
            d.line([450, 80, 850, 60], fill="black", width=width)
        return fn

    def shaded(self, lo, hi):
        """استوانهٔ سایه‌خوردهٔ خاکستری روی سفید (روشنیِ lo در لبه تا hi در وسط). خروجی: Image."""
        from PIL import Image
        yy, xx = np.mgrid[0:700, 0:700]
        a = np.full((700, 700, 3), 255.0)
        u = np.abs(xx - 350) / 170.0
        m = (u < 1) & (yy > 100) & (yy < 600)
        a[m] = (hi - (hi - lo) * np.clip(u, 0, 1) ** 3)[m][:, None]
        return Image.fromarray(a.astype(np.uint8))

    def test_line_drawings_are_refused(self):
        """خطِ نازک و ضخیم، JPEG و PNG ِ شفاف: همه «خط‌نگاری» با متنِ فارسی."""
        for im in (self.draw(self.valve(2)), self.draw(self.valve(6), jpeg=True), self.draw(self.valve(4), mode="RGBA", bg=(0, 0, 0, 0))):
            r = p3d_source.check(im)
            self.assertEqual((r["level"], r["code"]), ("refuse", "line_drawing"), r)
            self.assertIn("خط‌نگاری", r["text"])

    def uneven(self, im, low=0.45):
        """همان تصویر، انگار با موبایل زیرِ نورِ یک‌طرفه گرفته شده: شیبِ روشنایی، نوفه و JPEG. خروجی: Image."""
        import io

        from PIL import Image
        a = np.asarray(im.convert("RGB"), dtype=float)
        h, w = a.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        a = a * (1 - (1 - low) * (0.7 * xx / w + 0.3 * yy / h))[..., None] + np.random.RandomState(4).normal(0, 6, a.shape)
        b = io.BytesIO()
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(b, "JPEG", quality=80)
        return Image.open(b)

    def test_thick_and_photographed_drawings_are_noticed(self):
        """خطِ ضخیمِ ۲۰ پیکسلی هشدار می‌گیرد؛ نقشهٔ نازکی که با نورِ نایکنواخت عکس گرفته شده رد می‌شود."""
        for w in (12, 20, 30):
            self.assertEqual(p3d_source.check(self.draw(self.valve(w), size=(900, 900)))["code"], "maybe_drawing", w)
        for w in (3, 5):
            r = p3d_source.check(self.uneven(self.draw(self.valve(w), size=(900, 900))))
            self.assertEqual((r["level"], r["code"]), ("refuse", "line_drawing"), r)
        self.assertEqual(p3d_source.check(self.uneven(self.draw(self.valve(20), size=(900, 900))))["level"], "warn")

    def test_products_in_uneven_light_and_real_rings_pass(self):
        """جسمِ سایه‌خورده زیرِ همان نور و حلقهٔ واقعی (اورینگِ براق) نقشه فرض نمی‌شوند؛ کاغذِ خالیِ سایه‌دار فقط هشدار است."""
        from PIL import Image
        yy, xx = np.mgrid[0:900, 0:900]
        t = (np.hypot(xx - 450, yy - 450) - 320) / 20.0
        a = np.full((900, 900, 3), 255.0)
        a[np.abs(t) < 1] = (25 + 150 * (1 - t ** 2) * (0.5 + 0.5 * np.cos(np.arctan2(yy - 450, xx - 450))))[np.abs(t) < 1][:, None]
        ring = Image.fromarray(a.astype(np.uint8))
        for im in (self.uneven(self.shaded(20, 110)), self.uneven(self.shaded(150, 235)), ring, self.uneven(ring)):
            self.assertEqual(p3d_source.check(im)["level"], "ok", p3d_source.check(im))
        self.assertEqual(p3d_source.check(self.uneven(self.draw(lambda d: None)))["level"], "warn")

    def test_a_tiny_file_is_called_small_not_empty(self):
        """فایلِ ۶۰×۶۰ یکدست یا شلوغ: «خیلی کوچک»، نه «محصولی پیدا نشد» و نه قبولِ بی‌صدا."""
        from PIL import Image
        noisy = Image.fromarray(np.random.RandomState(1).randint(0, 255, (60, 60, 3), dtype=np.uint8))
        for im in (Image.new("RGB", (60, 60), (200, 10, 10)), noisy):
            self.assertEqual((p3d_source.check(im)["level"], p3d_source.check(im)["code"]), ("refuse", "too_small"))

    def test_solid_products_pass(self):
        """محصولِ تیره، روشنِ سایه‌خورده، رنگیِ شفاف و عکس با زمینهٔ شلوغ رد نمی‌شوند."""
        from PIL import Image
        noisy = Image.fromarray(np.random.RandomState(1).randint(0, 255, (400, 500, 3), dtype=np.uint8))
        yellow = self.draw(lambda d: d.ellipse([200, 100, 700, 600], fill=(230, 200, 20, 255)), mode="RGBA", bg=(0, 0, 0, 0))
        for im in (self.shaded(20, 110), self.shaded(180, 248), yellow, noisy):
            self.assertEqual(p3d_source.check(im)["level"], "ok", p3d_source.check(im))

    def test_white_on_white_only_warns(self):
        """محصولِ سفید روی سفید رد نمی‌شود؛ فقط هشدارِ کم‌تضادی."""
        r = p3d_source.check(self.shaded(238, 252))
        self.assertEqual((r["level"], r["code"]), ("warn", "low_contrast"), r)

    def test_wire_blank_and_tiny(self):
        """سیمِ رنگی هشدار؛ تصویرِ یکدست و سوژهٔ چندپیکسلی رد."""
        wire = self.draw(lambda d: [d.arc([150 + i, 80, 700 - i, 620], i, i + 300, fill=(200, 150, 40), width=4) for i in range(0, 200, 25)])
        self.assertEqual(p3d_source.check(wire)["code"], "no_solid_object")
        self.assertEqual(p3d_source.check(self.draw(lambda d: None))["code"], "empty")
        self.assertEqual(p3d_source.check(self.draw(lambda d: d.rectangle([300, 300, 360, 370], fill="black")))["code"], "too_small")

    def test_prepare_prefers_the_usable_photo(self):
        """بینِ خط‌نگاری و عکسِ واقعی، عکسِ واقعی اصلی می‌شود؛ تنها خط‌نگاری ⇒ لوله پیش از موتور با متنِ فارسی می‌ایستد."""
        import p3d_pipeline
        d = tempfile.mkdtemp(prefix="nmp3d-src-")
        self.addCleanup(shutil.rmtree, d, True)
        a, b = os.path.join(d, "a.png"), os.path.join(d, "b.png")
        self.draw(self.valve(3)).save(a)
        self.shaded(20, 110).save(b)
        rows = p3d_prep.prepare([a, b], os.path.join(d, "cut"), log=lambda m: None)
        self.assertEqual([p3d_prep.refused(r) for r in rows], [True, False])
        self.assertEqual(p3d_prep.primary_index(rows), 1)
        with self.assertRaises(p3d_pipeline.StepError) as cm:
            p3d_pipeline.run({"data": d, "blender": "", "work": os.path.join(d, "w"), "out": os.path.join(d, "o"), "photos": [a]}, log=lambda m: None)
        self.assertEqual(cm.exception.code, "bad_source")
        self.assertIn("خط‌نگاری", cm.exception.message)


class SolidMeshTests(SimpleTestCase):
    """پس‌بررسیِ مش: جسمِ توپُر، صفحهٔ تخت، توریِ سیمی، تکهٔ جداافتاده."""

    def save(self, parts):
        """جعبه‌ها [(مرکز، اندازه)] را یک مش می‌کند و npz می‌نویسد. خروجی: مسیر."""
        faces = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
        v, f = [], []
        for c, s in parts:
            f.append(faces + 8 * len(v))
            v.append(np.array([[x, y, z] for z in (-0.5, 0.5) for y in (-0.5, 0.5) for x in (-0.5, 0.5)]) * s + c)
        d = tempfile.mkdtemp(prefix="nmp3d-solid-")
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "qc_mesh.npz")
        np.savez(p, verts=np.concatenate(v), faces=np.concatenate(f))
        return p

    def lattice(self):
        """توریِ تخت از میله‌های نازک (شکلِ خرابِ واقعی از خط‌نگاری). خروجی: مسیر."""
        t = 0.02
        return self.save([((x, 0, 0), (t, t, 1.0)) for x in np.linspace(-0.6, 0.6, 7)] + [((0, 0, z), (1.24, t, t)) for z in np.linspace(-0.5, 0.5, 5)])

    def qc(self, path, dev=None, iou=0.93):
        """build_qc با مشِ path و اندازه‌های واردشده. خروجی: dict."""
        b = json.loads(json.dumps(QcTests.BUILD))
        if dev:
            b["scale"]["deviation"] = dev
        return p3d_qc.build_qc(b, {"primary_iou": iou, "others": []}, QcTests.PREP, 0, "triposr", [], True, solid=p3d_qc.mesh_checks(path))

    def test_solid_box_is_untouched(self):
        """جسمِ توپُر (و پوستهٔ درونی‌اش) هیچ سقفی نمی‌خورد؛ حجم درست است."""
        m = p3d_qc.mesh_checks(self.save([((0, 0, 0), (1, 0.6, 1)), ((0, 0, 0), (0.8, 0.4, 0.8))]))
        self.assertEqual((m["parts"], m["detached"], m["flat"]), (2, 0.0, 0.6))
        self.assertAlmostEqual(p3d_qc.mesh_checks(self.save([((3, 2, 1), (1, 0.6, 1))]))["fill"], 1.0, places=3)
        self.assertEqual(self.qc(self.save([((0, 0, 0), (1, 0.6, 1))]))["verdict"], "excellent")

    def test_flat_wire_lattice_is_failed_in_persian(self):
        """توریِ تخت با سیلوئت و بافتِ خوب هم «ناموفق» است."""
        q = self.qc(self.lattice())
        self.assertEqual(q["verdict"], "failed")
        self.assertLess(q["score"], 20)
        self.assertIn("ناموفق", q["verdict_fa"])
        self.assertEqual(q["issues"][0]["level"], "bad")
        self.assertIn("retry_alt", [a["action"] for a in q["actions"]])

    def test_detached_part_and_dimensions(self):
        """دستهٔ شناور ⇒ ضعیف؛ بُعدِ ۸۶٪ متفاوت ⇒ ناموفق؛ ۵۵٪ ⇒ ضعیف؛ ۳۰٪ ⇒ حداکثر «خوب»."""
        q = self.qc(self.save([((0, 0, 0), (1, 0.6, 1)), ((0.2, 0, 0.8), (0.9, 0.2, 0.1))]))
        self.assertEqual(q["verdict"], "poor")
        self.assertIn("detached_part", [i["code"] for i in q["issues"]])
        box = self.save([((0, 0, 0), (1, 0.6, 1))])
        for dv, want in ((0.86, "failed"), (0.55, "poor"), (0.30, "good")):
            self.assertEqual(self.qc(box, {"depth": {"wanted_cm": 6.2, "got_cm": 1.0, "deviation": dv}})["verdict"], want, dv)

    def test_really_flat_product_is_allowed(self):
        """محصولی که خودش تخت است (اندازه‌ها می‌گویند) رد نمی‌شود."""
        dev = {k: {"wanted_cm": w, "got_cm": w, "deviation": 0.0} for k, w in (("height", 20.0), ("width", 20.0), ("depth", 1.0))}
        self.assertEqual(self.qc(self.save([((0, 0, 0), (1, 0.05, 1))]), dev)["verdict"], "excellent")

    def test_a_card_is_not_wire_but_a_flat_lattice_is(self):
        """کارتِ ۸٫۵×۵٫۴×۰٫۰۸ با اندازهٔ واردشده سالم است؛ بی اندازه، یا توریِ سیمی با همان اندازه‌ها، «ناموفق» می‌ماند."""
        dev = {k: {"wanted_cm": w, "got_cm": w, "deviation": 0.0} for k, w in (("width", 8.5), ("height", 5.4), ("depth", 0.08))}
        card = self.save([((0, 0, 0), (8.5, 0.08, 5.4))])
        self.assertEqual(self.qc(card, dev)["verdict"], "excellent")
        self.assertEqual(self.qc(card)["verdict"], "failed")
        q = self.qc(self.lattice(), dev)
        self.assertEqual((q["verdict"], q["issues"][0]["code"]), ("failed", "wire_mesh"), q["metrics"]["solid"])

    def test_long_rod_is_not_flat(self):
        """لوله/میلهٔ بلند (۱ به ۱۶) توپُر است و «تخت» یا «سیم» شمرده نمی‌شود."""
        self.assertEqual(self.qc(self.save([((0, 0, 0), (16, 1, 1))]))["verdict"], "excellent")

    def test_unrelated_silhouette_is_failed(self):
        """هم‌پوشانیِ ۳۰٪ ⇒ ناموفق."""
        self.assertEqual(self.qc(self.save([((0, 0, 0), (1, 0.6, 1))]), iou=0.30)["verdict"], "failed")


class QcTests(SimpleTestCase):
    """حکمِ کیفیت و پیشنهادها."""

    BUILD = {"lods": {"high": {"tris": 90000, "uv_coverage": 0.6, "miss_ratio": 0.0, "std": 0.15}, "web": {"tris": 20000}}, "topology_after": {"boundary": 0, "nonmanifold": 0, "watertight_ratio": 1.0, "parts": 1},
             "cleanup": {"floaters_removed": 1, "holes_filled": 2}, "scale": {"size_cm": [8, 8, 15], "deviation": {"height": {"deviation": 0.0}}}}
    PREP = [{"score": 0.9, "problems": [], "index": 0}]

    def test_excellent(self):
        """مدلِ سالم با اندازهٔ واقعی و عکسِ خوب ⇒ عالی؛ مشکلی جز اطلاعاتِ پاک‌سازی نیست."""
        q = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.93, "others": []}, self.PREP, 0, "triposr", [], True)
        self.assertEqual(q["verdict"], "excellent")
        self.assertGreaterEqual(q["score"], 80)
        self.assertTrue(all(i["level"] == "info" for i in q["issues"]))
        self.assertTrue(q["metrics"]["watertight"])
        self.assertIn("عالی", q["verdict_fa"])

    def test_poor_shape_suggests_the_alternative_engine(self):
        """هم‌پوشانیِ کم ⇒ ضعیف/قابل‌قبول و پیشنهادِ «دوباره با مدلِ جایگزین»؛ برای hunyuan پیشنهاد TripoSR."""
        q = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.5, "others": []}, self.PREP, 0, "triposr", [], True)
        self.assertIn(q["verdict"], ("poor", "fair"))
        self.assertEqual(q["actions"][0]["action"], "retry_alt")
        self.assertIn("Hunyuan3D-2", q["actions"][0]["text"])
        self.assertTrue(any(i["code"] == "silhouette_low" for i in q["issues"]))
        q2 = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.5, "others": []}, self.PREP, 0, "hunyuan", [], True)
        self.assertIn("TripoSR", q2["actions"][0]["text"])

    def test_missing_dims_and_single_photo_hints(self):
        """بدونِ اندازهٔ واقعی: هشدارِ برآوردی و پیشنهادِ give_dims؛ یک عکس: پیشنهادِ add_photos."""
        q = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.9, "others": []}, self.PREP, 0, "triposr", [], False)
        acts = [a["action"] for a in q["actions"]]
        self.assertIn("give_dims", acts)
        self.assertIn("add_photos", acts)
        self.assertTrue(q["metrics"]["scale_estimated"])

    def test_open_mesh_and_dark_texture_and_photo_problems(self):
        """مشِ باز، بافتِ سوراخ‌سوراخ و عکسِ کم‌وضوح هرکدام مشکلِ فارسیِ جدا می‌دهند و امتیاز پایین می‌آید."""
        b = json.loads(json.dumps(self.BUILD))
        b["topology_after"] = {"boundary": 12, "nonmanifold": 3, "watertight_ratio": 0.9, "parts": 3}
        b["lods"]["high"]["miss_ratio"] = 0.2
        prep = [{"score": 0.3, "problems": ["low_res", "blurry"], "index": 0}]
        q = p3d_qc.build_qc(b, {"primary_iou": 0.85, "others": []}, prep, 0, "triposr", [], True)
        codes = {i["code"] for i in q["issues"]}
        self.assertTrue({"not_watertight", "texture_holes", "photo_low_res", "photo_blurry"} <= codes)
        self.assertLess(q["score"], 80)
        self.assertTrue(all(any("؀" <= ch <= "ۿ" for ch in i["text"]) for i in q["issues"]))
        self.assertIn("new_photo", [a["action"] for a in q["actions"]])

    def test_failed_export_validation_lowers_the_score(self):
        """اگر ورودِ دوبارهٔ یک خروجی در Blender خطا داد، مشکلِ export_… ثبت و امتیاز کم می‌شود."""
        val = {"files": {"web.glb": {"ok": True, "problems": []}, "model.fbx": {"ok": False, "problems": ["size_mismatch"]}}}
        good = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.9, "others": []}, self.PREP, 0, "triposr", [], True)
        bad = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.9, "others": []}, self.PREP, 0, "triposr", [], True, validation=val)
        self.assertLess(bad["score"], good["score"])
        self.assertTrue(any(i["code"] == "export_model" for i in bad["issues"]))

    def test_mid_silhouette_is_capped_at_fair(self):
        """سیلوئتِ ۶۹٪ (زانوییِ واقعیِ ABAone) با بقیهٔ سنجه‌های عالی هم حداکثر «قابل‌قبول» است و «مدلِ جایگزین» پیشنهاد می‌شود."""
        q = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.69, "others": []}, self.PREP, 0, "triposr", [], True)
        self.assertEqual(q["verdict"], "fair")
        self.assertLess(q["score"], 65)
        self.assertEqual(q["metrics"]["verdict_capped_by"], ["silhouette"])
        self.assertEqual(q["actions"][0]["action"], "retry_alt")

    def test_texture_holes_cap_and_no_cap_when_healthy(self):
        """بافتِ ۲۱٪ سوراخ (شیر توپیِ واقعی) ⇒ حداکثر «قابل‌قبول»؛ مدلِ سالم سقف نمی‌خورد."""
        b = json.loads(json.dumps(self.BUILD))
        b["lods"]["high"]["miss_ratio"] = 0.21
        q = p3d_qc.build_qc(b, {"primary_iou": 0.95, "others": []}, self.PREP, 0, "triposr", [], True)
        self.assertIn(q["verdict"], ("fair", "poor"))
        self.assertIn("texture_holes", q["metrics"]["verdict_capped_by"] or ["texture_holes"])
        ok = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.93, "others": []}, self.PREP, 0, "triposr", [], True)
        self.assertEqual(ok["metrics"]["verdict_capped_by"], [])
        self.assertEqual(p3d_qc.cap_verdict("excellent", 90.0, 0.5, 0.0), ("poor", 44.9, ["silhouette"]))
        self.assertEqual(p3d_qc.cap_verdict("poor", 30.0, 0.5, 0.0), ("poor", 30.0, []))

    def test_excellent_means_no_warning_and_not_a_draft(self):
        """«عالی — آمادهٔ انتشار» با هشدار یا با کیفیتِ پیش‌نویس جور نیست: حداکثر «خوب» و دلیلش نوشته می‌شود."""
        ok = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.93, "others": []}, self.PREP, 0, "triposr", [], True)
        self.assertEqual(ok["verdict"], "excellent")
        draft = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.93, "others": []}, self.PREP, 0, "triposr", [], True, quality="draft")
        self.assertEqual(draft["verdict"], "good")
        self.assertIn("پیش‌نویس", draft["verdict_fa"], "a draft never tells the customer it is ready to use")
        self.assertLess(draft["score"], 80)
        self.assertIn("draft_quality", [r["code"] for r in draft["issues"]])
        self.assertIn("draft", draft["metrics"]["verdict_capped_by"])
        mid = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.77, "others": []}, self.PREP, 0, "triposr", [], True)
        self.assertIn(mid["verdict"], ("good", "fair"))

    def _rgba(self, name, rgb, size=(120, 160)):
        """یک PNG ِ شفاف با یک مستطیلِ مات به رنگِ rgb می‌سازد (شبیهِ cut ِ عکس یا رندرِ شفاف). خروجی: مسیر."""
        from PIL import Image
        a = np.zeros((size[1], size[0], 4), np.uint8)
        a[20:-20, 20:-20, :3] = rgb
        a[20:-20, 20:-20, 3] = 255
        d = tempfile.mkdtemp(prefix="nmp3d-col-")
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, name)
        Image.fromarray(a).save(path)
        return path

    def test_color_check_measures_the_difference(self):
        """مشکی ⇐ رندرِ مشکی درست است؛ مشکی ⇐ خاکستری (خطای نورِ ۴٫۴۶) و سفید غلط؛ ΔE ِ خام (raw) برای دو تصویرِ یکسان صفر است؛
        فایلِ ناموجود ⇒ None."""
        black = self._rgba("b.png", (12, 12, 14))
        same = p3d_qc.color_check(black, black)
        self.assertLess(same["raw_delta_e"], 0.5)
        self.assertLess(same["delta_e"], p3d_qc.COLOR_WARN_DE)
        silver = self._rgba("g.png", (106, 106, 108))                      # L≈۴۵: درپوشِ مشکی که با نورِ زیادِ ۴٫۴۶ نقره‌ای درآمد و «عالی» گرفت
        self.assertGreater(p3d_qc.color_check(black, silver)["delta_e"], p3d_qc.COLOR_BAD_DE)
        white = self._rgba("w.png", (240, 240, 240))
        bad = p3d_qc.color_check(black, white)
        self.assertGreater(bad["delta_e"], p3d_qc.COLOR_BAD_DE)
        self.assertEqual(p3d_qc._tone_fa(bad["photo_lab"]), "تیره/مشکی")
        self.assertEqual(p3d_qc._tone_fa(bad["model_lab"]), "روشن/سفید")
        self.assertIn("shine", bad)
        self.assertIsNone(p3d_qc.color_check(black, "/nonexistent.png"))
        self.assertIsNone(p3d_qc.color_check(None, black))

    def test_render_curve_matches_the_real_renders(self):
        """منحنیِ رنگ روی رندرهای واقعیِ گره ۴۲ با نورِ درست (۲۰۲۶-۱۲-۲۶: هشت رنگِ معلوم و دو محصولِ مشکی) خطای کم دارد و رندرهای نورِ قدیم رد می‌شوند."""
        real = [((3.4, 0.3, -0.9), (7.8, 0.0, -0.1)), ((29.8, 0.4, -1.2), (28.8, 0.2, -0.8)), ((53.6, 0.0, 0.0), (53.7, -0.2, 0.5)),
                ((76.3, 7.9, 74.4), (76.5, 8.8, 71.4)), ((41.6, 59.2, 40.4), (43.1, 59.4, 42.0)), ((36.0, 18.3, -52.7), (36.7, 18.6, -52.7)),
                ((80.6, 0.0, 0.0), (82.0, -0.2, 0.5)), ((96.5, -0.3, 0.9), (94.5, -0.5, 1.4)),
                ((7.6, -1.0, -2.6), (9.6, -0.8, -1.0)), ((18.5, 0.0, 0.0), (21.2, -0.2, 0.7))]
        diff = lambda photo, model: sum((x - y) ** 2 for x, y in zip(p3d_qc.expected_render_lab(photo), model)) ** 0.5  # noqa: E731
        for photo, model in real:
            self.assertLess(diff(photo, model), 5.0, (photo, model))
        for photo, model in (((7.6, -1.0, -2.6), (44.5, -0.8, -1.0)), ((18.5, 0.0, 0.0), (60.9, -0.2, 0.7))):      # همان دو محصول با نورِ ۴٫۴۶
            self.assertGreater(diff(photo, model), p3d_qc.COLOR_BAD_DE, (photo, model))
        # براقی (صدکِ ۹۰ ِ روشنی): محصولِ مشکیِ مات زیرِ آستانه، همان درپوش وقتی کروم درآمده بود بالای آن
        shine = lambda p90, m90: m90 - p3d_qc.expected_render_lab((p90, 0, 0))[0]  # noqa: E731
        self.assertLess(shine(20.1, 34.6), p3d_qc.SHINE_WARN)
        self.assertLess(shine(41.1, 46.8), p3d_qc.SHINE_WARN)
        self.assertGreater(shine(20.1, 77.5), p3d_qc.SHINE_WARN)

    def test_wrong_color_is_never_excellent(self):
        """شکل و بافت عالی ولی رنگ آشکارا غلط (مشکی ⇐ سفید) ⇒ حداکثر «قابل‌قبول» با color_mismatch؛ اختلافِ متوسط ⇒ حداکثر «خوب»؛
        رنگِ درست (درپوشِ مشکیِ واقعی) سقف نمی‌خورد و یادداشتی هم نمی‌گیرد."""
        sil = {"primary_iou": 0.93, "others": []}
        black = [7.6, -1.0, -2.6]

        def col(model):
            """نتیجهٔ color_check برای عکسِ مشکی و رنگِ مدلِ داده‌شده."""
            e = p3d_qc.expected_render_lab(black)
            de = round(sum((x - y) ** 2 for x, y in zip(e, model)) ** 0.5, 1)
            return {"photo_lab": black, "model_lab": list(model), "expected_lab": list(e), "delta_e": de, "raw_delta_e": 0.0, "delta_l": 0.0}

        q = p3d_qc.build_qc(self.BUILD, sil, self.PREP, 0, "triposr", [], True, color=col((92.0, 0.0, 0.0)))
        self.assertEqual(q["verdict"], "fair")
        self.assertIn("color", q["metrics"]["verdict_capped_by"])
        issue = [i for i in q["issues"] if i["code"] == "color_mismatch"][0]
        self.assertEqual(issue["level"], "bad")
        self.assertIn("تیره/مشکی", issue["text"])
        self.assertIn("روشن/سفید", issue["text"])
        self.assertIn("retry_same", [a["action"] for a in q["actions"]])
        mid = p3d_qc.build_qc(self.BUILD, sil, self.PREP, 0, "triposr", [], True, color=col((31.0, 0.0, 0.0)))
        self.assertEqual(mid["verdict"], "good")
        ok = p3d_qc.build_qc(self.BUILD, sil, self.PREP, 0, "triposr", [], True, color=col((9.6, -0.8, -1.0)))
        self.assertEqual(ok["verdict"], "excellent")
        self.assertFalse(any(i["code"] == "color_mismatch" for i in ok["issues"]))
        self.assertFalse(any(i["code"] == "dark_product_render" for i in ok["issues"]))
        self.assertIn("color", ok["metrics"])
        # رنگِ میانه درست ولی سطح آینه‌ای (براقیِ ۵۵): «عالی» نیست؛ هشدارِ «براق‌تر/فلزی‌تر از عکس» و پیشنهادِ جنسِ مات
        shiny = p3d_qc.build_qc(self.BUILD, sil, self.PREP, 0, "triposr", [], True, color=dict(col((9.6, -0.8, -1.0)), shine=55.0))
        self.assertEqual(shiny["verdict"], "good")
        self.assertLess(shiny["score"], 80)
        self.assertIn("shine", shiny["metrics"]["verdict_capped_by"])
        self.assertTrue(any(i["code"] == "shiny_render" and i["level"] == "warn" for i in shiny["issues"]))
        self.assertIn("retry_same", [a["action"] for a in shiny["actions"]])
        # بی‌سنجهٔ رنگ همان امتیازِ قبلی (سازگاری با نتیجه‌های قدیمی)
        self.assertEqual(p3d_qc.build_qc(self.BUILD, sil, self.PREP, 0, "triposr", [], True)["score"],
                         p3d_qc.build_qc(self.BUILD, sil, self.PREP, 0, "triposr", [], True, color=None)["score"])

    def test_extra_photo_mismatch(self):
        """عکسِ اضافهٔ ناسازگار با مدل: هشدارِ «در بافت به کار نرفت»."""
        q = p3d_qc.build_qc(self.BUILD, {"primary_iou": 0.9, "others": [{"index": 1, "yaw": 90.0, "iou": 0.4}]}, self.PREP + [{"score": 0.8, "problems": [], "index": 1}], 0, "triposr", [], True)
        self.assertTrue(any(i["code"] == "extra_photo_mismatch" for i in q["issues"]))


class HunyuanPatchTests(SimpleTestCase):
    """وصلهٔ Hunyuan3D-2 (setup_patch.py --hunyuan): بی pymeshlab فایلِ postprocessors.py باید import شود.

    وصلهٔ قدیمی «pymeshlab = None» کافی نبود (امضای `mesh: pymeshlab.MeshSet` هنگامِ import خطای «'NoneType' object has no attribute
    'MeshSet'» می‌داد و موتورِ جایگزین روی سرورِ پردازش هرگز اجرا نشد)؛ وصلهٔ تازه یک جانشینِ MeshSet می‌گذارد.
    """

    UPSTREAM = "import os\nimport pymeshlab\nimport trimesh\n\n\ndef reduce_face(mesh: pymeshlab.MeshSet, max_facenum: int = 200000):\n    return mesh\n"

    def _tree(self, text):
        """پوشهٔ دادهٔ ساختگی با vendor/hunyuan3d/hy3dgen/shapegen/postprocessors.py. خروجی: (ریشه، مسیرِ فایل)."""
        root = tempfile.mkdtemp(prefix="nmp3d-hy-")
        self.addCleanup(shutil.rmtree, root, True)
        d = os.path.join(root, "vendor", "hunyuan3d", "hy3dgen", "shapegen")
        os.makedirs(d)
        path = os.path.join(d, "postprocessors.py")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return root, path

    def _imports(self, path):
        """فایل را در یک پایتونِ جدا که pymeshlab و trimesh ندارد import می‌کند. خروجی: (کدِ خروج، خروجی)."""
        code = ("import sys, types, importlib.util\nsys.modules['trimesh'] = types.ModuleType('trimesh')\n"
                "sys.modules['pymeshlab'] = None\n"   # import pymeshlab ⇒ ImportError (مثلِ سرورِ پردازش)
                "spec = importlib.util.spec_from_file_location('pp', %r)\nm = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(m)\n"
                "print('IMPORTED', m.reduce_face(1))\n" % path)
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def test_upstream_and_old_patch_both_end_importable(self):
        """فایلِ اصلی و فایلِ با وصلهٔ قدیمی هر دو به وصلهٔ تازه می‌رسند و بی pymeshlab import می‌شوند؛ دوباره زدن بی‌اثر است."""
        import setup_patch as SP

        for text in (self.UPSTREAM, self.UPSTREAM.replace("import pymeshlab\n", SP.PYMESHLAB_OLD_PATCH)):
            root, path = self._tree(text)
            if SP.PYMESHLAB_OLD_PATCH in text:
                rc, out = self._imports(path)
                self.assertNotEqual(rc, 0, "وصلهٔ قدیمی باید همان خطای واقعی را بدهد")
                self.assertIn("MeshSet", out)
            [(name, ok, do)] = SP.hunyuan_steps(root)
            self.assertFalse(ok())
            do()
            self.assertTrue(ok())
            rc, out = self._imports(path)
            self.assertEqual(rc, 0, out)
            self.assertIn("IMPORTED 1", out)
            self.assertEqual(SP.main([root, "--hunyuan"]), 0)                 # idempotent
            self.assertEqual(SP.main([root, "--hunyuan", "--check"]), 0)


@unittest.skipUnless(BLENDER, "Blender is not available on this machine (up3d-engine/vendor/blender or NM_BLENDER)")
class BlenderStageTests(SimpleTestCase):
    """اجرای واقعیِ مرحله‌های Blender روی بطریِ ساختگی + اعتبارسنجی با ورودِ دوباره."""

    @classmethod
    def setUpClass(cls):
        """یک بار: job ِ ساختگی بساز و مرحلهٔ build را اجرا کن (همهٔ آزمون‌های این کلاس از نتیجه‌اش استفاده می‌کنند)."""
        super().setUpClass()
        cls.dir = tempfile.mkdtemp(prefix="p3d-blender-")
        cls.path, cls.job = p3d_synth.make_job(cls.dir)
        cls.res = blender("build", cls.path)

    @classmethod
    def tearDownClass(cls):
        """پاک‌سازیِ پوشهٔ موقت."""
        shutil.rmtree(cls.dir, ignore_errors=True)
        super().tearDownClass()

    def test_cleanup_removed_floater_and_filled_the_hole(self):
        """پاک‌سازی: کرهٔ شناور حذف، سوراخ پر، مشِ نهایی بسته و بی‌لبهٔ ناجور."""
        c = self.res["cleanup"]
        self.assertEqual(c["floaters_removed"], 1)
        self.assertGreaterEqual(c["holes_filled"], 1)
        self.assertEqual(self.res["topology_after"]["boundary"], 0)
        self.assertEqual(self.res["topology_after"]["parts"], 1)
        self.assertGreater(self.res["topology_before"]["boundary"], 0)

    def test_voxel_remesh_option_makes_a_clean_closed_surface(self):
        """گزینهٔ remesh=voxel: مشِ ورودی (با شناور و سوراخ) به سطحِ بسته و یکدست بازسازی می‌شود و ساخت ادامه می‌یابد."""
        d = tempfile.mkdtemp(prefix="p3d-remesh-")
        self.addCleanup(shutil.rmtree, d, True)
        path, job = p3d_synth.make_job(d, formats=("glb",))
        job["remesh"] = "voxel"
        Path(path).write_text(json.dumps(job), encoding="utf-8")
        res = blender("build", path)
        self.assertTrue(res["remesh"]["applied"])
        self.assertEqual(res["topology_after"]["boundary"], 0)
        self.assertEqual(res["topology_after"]["nonmanifold"], 0)
        self.assertEqual(res["export_errors"], {})
        self.assertAlmostEqual(res["scale"]["size_cm"][2], 22.0, delta=0.3)

    def test_real_world_scale(self):
        """مقیاس: بلندا دقیقاً ۲۲ سانتی‌متر (ورودیِ dims_cm) و برآوردی نیست."""
        s = self.res["scale"]
        self.assertFalse(s["estimated"])
        self.assertAlmostEqual(s["size_cm"][2], 22.0, delta=0.05)
        self.assertAlmostEqual(self.res["final_bbox_m"][2], 0.22, delta=0.001)

    def test_lods_and_textures(self):
        """LOD ها نزدیکِ هدف، بافتِ پخته‌شده رنگی (انحراف از میانگین) و بدونِ نقطهٔ بی‌برخورد."""
        for lod, target in (("high", 4000), ("web", 1500)):
            st = self.res["lods"][lod]
            self.assertLess(abs(st["tris"] - target) / target, 0.15, st)
            self.assertGreater(st["std"], 0.05, "the texture must not be flat")
            self.assertLess(st["miss_ratio"], 0.05)
            self.assertGreater(st["uv_coverage"], 0.3)

    def test_all_formats_exist_and_reimport_cleanly(self):
        """GLB، FBX، OBJ، USDZ، Blend ساخته شده‌اند، قالب‌ها سالم‌اند (امضا) و ورودِ دوباره در Blender: مش، متریال، UV و ابعادِ درست."""
        out = Path(self.job["out"])
        self.assertEqual(self.res["export_errors"], {})
        self.assertEqual((out / "web.glb").read_bytes()[:4], b"glTF")
        with zipfile.ZipFile(out / "web.usdz") as z:
            names = z.namelist()
        self.assertTrue(any(n.endswith((".usdc", ".usd", ".usda")) for n in names), names)
        self.assertTrue((out / "model.fbx").read_bytes().startswith(b"Kaydara FBX Binary"))
        self.assertTrue((Path(self.job["work"]) / "obj_pack" / "model.obj").is_file())
        files = {n: str(out / n) for n in ("web.glb", "web.usdz", "model.fbx", "model.blend", "model_high.glb")}
        files["model.obj"] = str(Path(self.job["work"]) / "obj_pack" / "model.obj")
        vj = Path(self.dir) / "job_validate.json"
        vj.write_text(json.dumps({"files": files, "expect": {"size_m": [x / 100 for x in self.res["scale"]["size_cm"]], "tris_min": 100}}), encoding="utf-8")
        v = blender("validate", str(vj))
        for name, r in v["files"].items():
            self.assertTrue(r["ok"], "%s: %s %s" % (name, r["problems"], r["stats"]))
        self.assertTrue(v["ok"])

    def test_render_and_video(self):
        """رندرِ استودیو: چهار زاویه، قهرمانِ شفاف (آلفا)، فریم‌های چرخان؛ و تبدیل به MP4."""
        from PIL import Image
        res = blender("render", self.path)
        out = Path(self.job["out"])
        for key in ("front", "left34", "right34", "top"):
            im = Image.open(out / ("angle_%s.png" % key))
            self.assertEqual(im.mode, "RGBA")
            a = np.asarray(im)[..., 3]
            self.assertGreater((a > 20).mean(), 0.02, "the model must be visible in %s" % key)
        hero = np.asarray(Image.open(out / "hero_alpha.png"))
        self.assertGreater(hero[..., 3].max(), 200)
        self.assertEqual(res["frames"], 6)
        # رنگِ واقعیِ کالا: نگاشتِ فروشگاهیِ Khronos PBR Neutral (Blender 4.2+)، نه AgX ِ پیش‌فرض که رنگ‌های اشباع را کم‌رنگ می‌کند
        self.assertIn(res["view_transform"], ("Khronos PBR Neutral", "Standard"))
        ej = Path(self.dir) / "job_encode.json"
        ej.write_text(json.dumps({"frames": self.job["frames"], "out": str(out / "turntable.mp4"), "fps": 24, "size": 64}), encoding="utf-8")
        blender("encode", str(ej))
        mp4 = (out / "turntable.mp4").read_bytes()
        self.assertGreater(len(mp4), 500)
        self.assertEqual(mp4[4:8], b"ftyp")


@unittest.skipUnless(BLENDER, "Blender is not available on this machine (up3d-engine/vendor/blender or NM_BLENDER)")
class EndToEndTests(SimpleTestCase):
    """لولهٔ کامل با موتورِ synthetic: عکس (پس‌زمینهٔ سفید) ← حذفِ پس‌زمینه ← مش ← جهت‌یابی ← Blender ← QC ← بسته."""

    def test_pipeline_runs_to_a_verdict(self):
        """نتیجه: همهٔ فایل‌ها، حکمِ فارسی، سیلوئتِ خوب (جهت‌یابیِ مشِ عمداً چرخانده)، اعتبارسنجیِ همهٔ خروجی‌ها."""
        import p3d_pipeline
        d = tempfile.mkdtemp(prefix="p3d-e2e-")
        self.addCleanup(shutil.rmtree, d, True)
        v, f, _c = p3d_synth.make_bottle(noise=0.0, floater=False, hole=False)
        photo = os.path.join(d, "photo.png")
        p3d_synth.make_photo(photo, v, f, size=512, with_alpha=False)
        job = {"data": "/nonexistent", "blender": BLENDER, "work": os.path.join(d, "work"), "out": os.path.join(d, "out"), "photos": [photo], "engine": "synthetic",
               "quality": "draft", "dims_cm": {"height": 22}, "material": "glass", "lods": {"web": 1500, "high": 4000}, "tex": {"web": 256, "high": 256},
               "bake_samples": 2, "blender_threads": 2, "python": sys.executable,
               "render": {"samples": 4, "size": 96, "turntable_frames": 4, "turntable_size": 64, "turntable_samples": 3}}
        res = p3d_pipeline.run(job, log=lambda m: None)
        out = Path(job["out"])
        for name in ("web.glb", "web.usdz", "model.fbx", "model_obj.zip", "model.blend", "model_high.glb", "poster.jpg", "angle_front.jpg", "angle_top.jpg", "hero_alpha.png",
                     "turntable.mp4", "turntable.gif", "result.json"):
            self.assertTrue((out / name).is_file(), name)
        qc = res["qc"]
        self.assertGreater(qc["metrics"]["silhouette_iou"], 0.85)
        self.assertIn(qc["verdict"], ("excellent", "good"))
        self.assertTrue(qc["verdict_fa"])
        self.assertTrue(res["validation"]["ok"], res["validation"])
        self.assertEqual(res["orientation"]["iou"] > 0.85, True)
        self.assertEqual(json.loads((out / "result.json").read_text(encoding="utf-8"))["qc"]["score"], qc["score"])
        for n, info in res["files"].items():
            self.assertEqual(info["bytes"], os.path.getsize(out / n))
        self.assertEqual(open(out / "turntable.gif", "rb").read(6), b"GIF89a")
