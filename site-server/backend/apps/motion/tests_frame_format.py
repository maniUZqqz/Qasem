"""رگرسیونِ باگِ «You can only pass the `quality` option if `imageFormat` is 'jpeg'» (sweep4، ۱۴۰۵/۰۹/۲۱).

آزمونِ خودکارِ موشن روی نود (`processing/motion_jobs.py: smoke_test`) یک تصویرِ ثابتِ PNG می‌خواست و `render.mjs` همیشه `jpegQuality` را هم می‌فرستاد؛ Remotion
با imageFormat غیرِ jpeg حتی یک کلیدِ jpegQuality را رد می‌کند ⇒ نصبِ ابزارِ موشن روی نود «ناموفق» می‌ماند و هر `motion.render` (۱۴ کار) در صف می‌ماند.
اصلاح: تابعِ `frameFormat` در render.mjs تنها جایی است که فرمت و کیفیتِ فریم را می‌سازد (jpeg ⇒ با کیفیت؛ png/webp ⇒ بی‌کلیدِ کیفیت).

چهار لایه: (۱) خودِ تابع با node و ماتریسِ ورودی‌ها؛ (۲) نگهبانِ متنِ render.mjs (کیفیت بیرون از تابع نیامده)؛ (۳) خودِ کتابخانهٔ Remotion با ورودیِ
قدیم (باید خطا بدهد) و جدید (نباید همان خطا را بدهد)؛ (۴) رندرِ واقعیِ کوچک روی همین سرور (اگر ابزار ساخته شده باشد؛ وگرنه رد می‌شود).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: FrameFormatFunction، RenderSourceGuard، RemotionAcceptsTheOptions، RealStillRender
# وابسته به: motion.runner، motion.tests_e2e
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from django.test import SimpleTestCase

from . import runner

RENDER = runner.tools_dir() / "render.mjs"
NODE = runner.node_bin() or shutil.which("node")
STILL_OPTS = {"allowed": ["jpeg", "png", "webp"], "fallback": "jpeg", "defaultQuality": 85}
VIDEO_OPTS = {"allowed": ["jpeg", "png"], "fallback": "jpeg", "defaultQuality": 92}


def helper_source() -> str:
    """متنِ تابعِ frameFormat از render.mjs (بینِ نشانه‌های FRAME-FORMAT-BEGIN/END).
    خروجی: str؛ نبودِ نشانه‌ها ⇒ AssertionError (یعنی کسی تابع را برداشته).
    """
    m = re.search(r"// FRAME-FORMAT-BEGIN\n(.*?)// FRAME-FORMAT-END", RENDER.read_text(encoding="utf-8"), re.S)
    assert m, "render.mjs لازم است تابعِ frameFormat را بینِ نشانه‌های FRAME-FORMAT-BEGIN/END داشته باشد"
    return m.group(1)


def run_node(script: str, timeout: int = 60) -> str:
    """یک اسکریپتِ ESM را با node اجرا می‌کند و stdout را برمی‌گرداند (cwd = پوشهٔ motion تا node_modules پیدا شود).
    ورودی: script؛ خروجی: str. node نبود ⇒ آزمون رد می‌شود (unittest.SkipTest).
    """
    if not NODE:
        raise unittest.SkipTest("node is not installed here")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=timeout,
                         cwd=str(runner.repo_motion_dir()))
    if out.returncode != 0:
        raise AssertionError("node failed: " + out.stderr[-600:])
    return out.stdout.strip()


class FrameFormatFunction(SimpleTestCase):
    """خودِ تابعِ frameFormat با node، روی ماتریسِ ورودی‌ها."""

    def run_cases(self, cases):
        """تابع را روی فهرستِ [format, quality, opts] اجرا می‌کند؛ خروجی: فهرستِ نتیجه‌ها (dict)."""
        script = helper_source() + "\nconst cases = %s;\nconsole.log(JSON.stringify(cases.map((c) => frameFormat(c[0], c[1], c[2]))));" % json.dumps(cases)
        return json.loads(run_node(script))

    def test_png_and_webp_never_carry_a_quality_key(self):
        """آزمون: png و webp فقط imageFormat می‌گیرند؛ هیچ کلیدِ jpegQuality (حتی undefined/۰) در نتیجه نیست."""
        res = self.run_cases([["png", 85, STILL_OPTS], ["png", 92, VIDEO_OPTS], ["webp", 70, STILL_OPTS], ["PNG", None, STILL_OPTS]])
        self.assertEqual(res, [{"imageFormat": "png"}, {"imageFormat": "png"}, {"imageFormat": "webp"}, {"imageFormat": "png"}])
        for r in res:
            self.assertNotIn("jpegQuality", r)

    def test_jpeg_gets_a_valid_quality_or_the_default(self):
        """آزمون: jpeg (و jpg) کیفیتِ معتبرِ ۱..۱۰۰ را نگه می‌دارد؛ نامعتبر/خالی ⇒ پیش‌فرضِ همان حالت."""
        res = self.run_cases([["jpeg", 70, STILL_OPTS], ["jpg", None, STILL_OPTS], ["jpeg", 0, STILL_OPTS], ["jpeg", 101, VIDEO_OPTS],
                              ["jpeg", "55", VIDEO_OPTS], [None, None, VIDEO_OPTS], ["", "x", STILL_OPTS]])
        self.assertEqual(res, [{"imageFormat": "jpeg", "jpegQuality": 70}, {"imageFormat": "jpeg", "jpegQuality": 85},
                               {"imageFormat": "jpeg", "jpegQuality": 85}, {"imageFormat": "jpeg", "jpegQuality": 92},
                               {"imageFormat": "jpeg", "jpegQuality": 55}, {"imageFormat": "jpeg", "jpegQuality": 92},
                               {"imageFormat": "jpeg", "jpegQuality": 85}])

    def test_a_format_that_is_not_allowed_falls_back(self):
        """آزمون: فرمتِ غیرمجاز یا ناشناس (webp برای فریمِ ویدیو، bmp) به فرمتِ پیش‌فرض (jpeg) برمی‌گردد؛ کیفیتِ معتبرِ خواسته‌شده می‌ماند و نبودنش ⇒ پیش‌فرضِ همان حالت."""
        res = self.run_cases([["webp", 90, VIDEO_OPTS], ["bmp", 50, STILL_OPTS], ["webp", None, VIDEO_OPTS], ["tiff", 0, STILL_OPTS]])
        self.assertEqual(res, [{"imageFormat": "jpeg", "jpegQuality": 90}, {"imageFormat": "jpeg", "jpegQuality": 50},
                               {"imageFormat": "jpeg", "jpegQuality": 92}, {"imageFormat": "jpeg", "jpegQuality": 85}])


class BitrateCap(SimpleTestCase):
    """سقفِ حجمِ ویدیو (render.mjs: bitrateCap) — یک ویدیوی دانه‌دارِ ۱۸ ثانیه‌ای ۲۵ مگابایت شده بود."""

    def caps(self, cases):
        """bitrateCap را روی فهرستِ [w, h, fps, override] اجرا می‌کند؛ خروجی: فهرستِ dict."""
        m = re.search(r"/\* BITRATE-CAP-BEGIN.*?/\* BITRATE-CAP-END \*/", RENDER.read_text(encoding="utf-8"), re.S)
        self.assertTrue(m, "bitrateCap must stay between its markers")
        return json.loads(run_node(m.group(0) + "\nconst cases = %s;\nconsole.log(JSON.stringify(cases.map((c) => bitrateCap(...c))));" % json.dumps(cases)))

    def test_the_cap_follows_the_picture_size(self):
        """آزمون: ریلزِ کامل حدودِ ۷ مگابیت، پیش‌نمایشِ کوچک کمینه، ۴K سقفِ ثابت؛ بافر دو برابر."""
        reel, small, big = self.caps([[1080, 1920, 30], [270, 480, 30], [2160, 3840, 60]])
        k = int(reel["encodingMaxRate"][:-1])
        self.assertTrue(6500 <= k <= 8000, reel)
        self.assertEqual(reel["encodingBufferSize"], "%dk" % (2 * k))
        self.assertEqual(small["encodingMaxRate"], "2500k")
        self.assertEqual(big["encodingMaxRate"], "12000k")

    def test_a_job_may_set_or_remove_it(self):
        """آزمون: عددِ خودِ کار جای پیش‌فرض می‌نشیند؛ صفر یعنی بی‌سقف."""
        own, off = self.caps([[1080, 1920, 30, 4000], [1080, 1920, 30, 0]])
        self.assertEqual(own["encodingMaxRate"], "4000k")
        self.assertEqual(off, {})

    def test_the_render_uses_it(self):
        """آزمون: renderMedia واقعاً سقف را می‌گیرد."""
        self.assertIn("...bitrateCap(dims.width, dims.height, composition.fps, job.max_kbps)", RENDER.read_text(encoding="utf-8"))


class RenderSourceGuard(SimpleTestCase):
    """نگهبانِ متنِ render.mjs: کیفیت فقط از راهِ frameFormat به Remotion می‌رسد."""

    def test_no_literal_jpegquality_outside_the_helper(self):
        """آزمون: کلیدِ «jpegQuality:» در render.mjs فقط داخلِ تابعِ frameFormat هست؛ renderStill و renderMedia نتیجهٔ تابع را spread می‌کنند."""
        src = RENDER.read_text(encoding="utf-8")
        outside = src.replace(helper_source(), "")
        # جز کامنت‌ها: هر «jpegQuality:» بیرون از تابع یعنی کیفیت دوباره بی‌قید فرستاده می‌شود
        code = "\n".join(ln for ln in outside.splitlines() if not ln.lstrip().startswith("//"))
        self.assertNotIn("jpegQuality:", code)
        self.assertIn("...stillFmt", code)
        self.assertIn("...videoFmt", code)

    def test_other_tools_use_jpeg_only(self):
        """آزمون: qa/stills/thumbs همیشه jpeg می‌فرستند (کیفیتِ آن‌ها مجاز است)؛ هیچ‌کدام png با کیفیت نمی‌فرستد."""
        for name in ("qa.mjs", "stills.mjs", "thumbs.mjs"):
            src = (runner.tools_dir() / name).read_text(encoding="utf-8")
            for m in re.finditer(r"imageFormat:\s*\"(\w+)\"", src):
                self.assertEqual(m.group(1), "jpeg", name)


class RemotionAcceptsTheOptions(SimpleTestCase):
    """خودِ کتابخانهٔ Remotion (نسخهٔ نصب‌شده) ورودیِ قدیم را رد و ورودیِ تابع را قبول می‌کند."""

    def probe(self, options_js: str) -> str:
        """renderStill را با گزینه‌های ناقص صدا می‌زند و پیامِ خطای اولین اعتبارسنجی را برمی‌گرداند."""
        if not (runner.repo_motion_dir() / "node_modules" / "@remotion" / "renderer").exists():
            raise unittest.SkipTest("@remotion/renderer is not installed here")
        script = ('import { renderStill } from "@remotion/renderer";\n' + helper_source() +
                  "\nlet msg = 'no error';\ntry { await renderStill(%s); } catch (e) { msg = String(e && e.message); }\nconsole.log(msg);" % options_js)
        return run_node(script, timeout=90)

    def test_the_old_options_are_refused_with_the_known_message(self):
        """آزمون (حساسیتِ آزمون): همان ورودیِ قدیمی (png + jpegQuality) با همان پیامِ باگ رد می‌شود."""
        self.assertIn("You can only pass the `quality` option", self.probe("{ imageFormat: 'png', jpegQuality: 85 }"))

    def test_the_helper_output_passes_that_validation(self):
        """آزمون: خروجیِ frameFormat برای png از اعتبارسنجیِ کیفیت می‌گذرد (خطای بعدی چیزِ دیگری است: نبودِ composition و …)."""
        msg = self.probe("{ ...frameFormat('png', 85, %s) }" % json.dumps(STILL_OPTS))
        self.assertNotIn("You can only pass the `quality` option", msg)
        msg = self.probe("{ ...frameFormat('jpeg', 70, %s) }" % json.dumps(STILL_OPTS))
        self.assertNotIn("You can only pass the `quality` option", msg)


class RealStillRender(SimpleTestCase):
    """رندرِ واقعیِ کوچک (۰٫۲۵×) روی همین سرور: PNG، JPEG با کیفیت، و ویدیوی کوتاه با فریمِ PNG (اگر ابزارِ موشن ساخته شده)."""

    SPEC = {"style": "flat-vector", "aspect": "9:16", "fps": 30, "lang": "fa", "scenes": [{"type": "title", "duration": 1, "title": "سلام موشن", "subtitle": "Motion"}]}

    def setUp(self):
        """رد می‌شود اگر رندرِ سایت (node + مرورگر + bundle) آماده نیست."""
        from .tests_e2e import ready

        if not ready():
            self.skipTest("motion toolchain is not built on this machine (manage.py motion_build)")
        self.work = Path(tempfile.mkdtemp(prefix="nm-motion-fmt-"))

    def tearDown(self):
        """پوشهٔ موقت را پاک می‌کند."""
        shutil.rmtree(self.work, ignore_errors=True)

    def render(self, name: str, **extra) -> Path:
        """یک رندرِ کوچک می‌گیرد و مسیرِ خروجی را برمی‌گرداند؛ خطا ⇒ RenderError."""
        out = self.work / name
        runner.run_render({"composition": "Template", "props": {"spec": self.SPEC}, "out": str(out), "scale": 0.25, "timeout_ms": 120000, **extra},
                          workdir=self.work / (name + ".d"), timeout=300)
        return out

    def test_the_smoke_test_still_png_works(self):
        """آزمون: همان کاری که آزمونِ نود می‌کند (still + image_format=png) حالا خروجیِ PNG می‌دهد."""
        out = self.render("smoke.png", still=12, image_format="png")
        self.assertGreater(out.stat().st_size, 500)
        self.assertEqual(out.read_bytes()[:4], b"\x89PNG")

    def test_jpeg_still_with_quality_and_png_frames_video_work(self):
        """آزمون: jpeg با کیفیت و ویدیوی دارای فریمِ png هر دو رندر می‌شوند."""
        out = self.render("q.jpg", still=12, image_format="jpeg", jpeg_quality=70)
        self.assertEqual(out.read_bytes()[:2], b"\xff\xd8")
        video = self.render("v.mp4", crf=30, video_image_format="png")
        self.assertGreater(video.stat().st_size, 500)
