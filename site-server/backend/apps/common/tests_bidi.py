"""آزمونِ ``apps.common.bidi``: کد و عددِ لاتین داخلِ متنِ فارسی چپ‌به‌راست و جدا نوشته می‌شود (۱۲/۰۷)، و رندرِ واقعیِ Pillow/raqm کد را درست می‌کشد."""
from django.test import SimpleTestCase

from . import bidi

CODE = "3552000-83532-0001"


class IsolateTests(SimpleTestCase):
    """قاعده‌های ``isolate_ltr``: چه چیزی جدا می‌شود و چه چیزی بی‌تغییر می‌ماند."""

    def test_code_in_persian_text_gets_isolated(self):
        """کدِ خط‌تیره‌دار بعد از حرفِ فارسی ⇒ یک LRI…PDI دورِ کلِ کد (نه هر بخش)."""
        out = bidi.isolate_ltr(f"نمونه کد کالا: {CODE}")
        self.assertEqual(out, f"نمونه کد کالا: {bidi.LRI}{CODE}{bidi.PDI}")

    def test_number_with_unit_is_one_run(self):
        """«75 mm» (عدد + واحدِ لاتین) یک قطعه است تا «mm 75» نشود."""
        out = bidi.isolate_ltr("قطر 75 mm است")
        self.assertIn(f"{bidi.LRI}75 mm{bidi.PDI}", out)

    def test_urls_and_ratios_are_runs(self):
        """نشانی و نسبت (۱/۲ لاتین، wa.me/…) هم یک قطعهٔ چپ‌به‌راست‌اند."""
        out = bidi.isolate_ltr("واتساپ wa.me/989191234567 و رزوه 1/2 اینچ")
        self.assertIn(f"{bidi.LRI}wa.me/989191234567{bidi.PDI}", out)
        self.assertIn(f"{bidi.LRI}1/2{bidi.PDI}", out)

    def test_idempotent_and_noop_cases(self):
        """دوباره‌کاری، متنِ لاتینِ خالص، متنِ بی‌لاتین و تهی بی‌تغییر می‌مانند."""
        once = bidi.isolate_ltr(f"کد: {CODE}")
        self.assertEqual(bidi.isolate_ltr(once), once)
        for s in (CODE, "فقط فارسی ۱۲۳", "", "Polymer male adaptor"):
            self.assertEqual(bidi.isolate_ltr(s), s)
        self.assertEqual(bidi.isolate_ltr(None), None)

    def test_lrm_mode_for_office(self):
        """حالتِ «lrm» (برای PowerPoint) به‌جای جداساز نشانهٔ LRM می‌گذارد."""
        out = bidi.isolate_ltr(f"کد: {CODE}", "lrm")
        self.assertEqual(out, f"کد: {bidi.LRM}{CODE}{bidi.LRM}")
        self.assertEqual(bidi.strip_marks(out), f"کد: {CODE}")

    def test_trailing_period_and_persian_comma_stay_outside(self):
        """نقطهٔ پایانِ جمله و «،» جزوِ قطعه نیستند."""
        out = bidi.isolate_ltr(f"کدها {CODE}، و PE100.")
        self.assertIn(f"{bidi.LRI}{CODE}{bidi.PDI}،", out)
        self.assertTrue(out.endswith(f"{bidi.LRI}PE100{bidi.PDI}."))


class RenderOrderTests(SimpleTestCase):
    """رندرِ واقعیِ Pillow: بخش‌های کد باید به همان ترتیبِ نوشته چیده شوند."""

    def test_raqm_draws_code_in_logical_order(self):
        """بخشِ چپِ تصویرِ «برچسب: کد» باید با رندرِ خودِ کد (چپ‌به‌راست) یکی باشد، نه برعکسش."""
        from PIL import Image, ImageDraw, features

        if not features.check("raqm"):
            self.skipTest("raqm نیست")
        from apps.design_studio import fonts, typeset

        code = "1111-2222-3333"
        path = fonts.resolve("vazirmatn", 500)
        size = 40
        txt = f"نمونه کد کالا: {code}"
        wide = Image.new("L", (700, 70), 255)
        typeset.draw_line(ImageDraw.Draw(wide), 20, 50, txt, "vazirmatn", 500, size, 0, True)
        width = typeset.line_width_px(txt, "vazirmatn", 500, size, True)
        cw = typeset.line_width_px(code, "vazirmatn", 500, size, False)
        ref = Image.new("L", (700, 70), 255)
        typeset.draw_line(ImageDraw.Draw(ref), 20, 50, code, "vazirmatn", 500, size, 0, False)
        self.assertGreater(width, cw)
        box = (20, 0, 20 + int(cw), 70)
        a, b = list(wide.crop(box).getdata()), list(ref.crop(box).getdata())
        diff = sum(abs(x - y) for x, y in zip(a, b)) / (len(a) * 255)
        self.assertLess(diff, 0.02, "کد در متنِ فارسی برعکس یا جابه‌جا کشیده شد")
        self.assertTrue(path)

    def test_isolates_add_no_width(self):
        """جداساز بی‌پهناست: عرضِ خطِ جداشده با خطِ خام یکی است (چیدمانِ خطوط تغییر نمی‌کند)."""
        from PIL import features

        if not features.check("raqm"):
            self.skipTest("raqm نیست")
        from apps.design_studio import typeset

        a = typeset.line_width_px(f"نمونه: {CODE}", "vazirmatn", 500, 40, True)
        b = typeset.line_width_px(f"نمونه: {bidi.LRI}{CODE}{bidi.PDI}", "vazirmatn", 500, 40, True)
        self.assertAlmostEqual(a, b, delta=1.5)


class ShapingHooksTests(SimpleTestCase):
    """نقطه‌های شکل‌دهیِ متن (پوسترِ تامبنیل/ادیتورِ عکس و پوسترِ فروشگاه) کد را جدا می‌کنند؛ خطِ چپ‌به‌راست دست‌نخورده می‌ماند."""

    def test_textlayer_shape_isolates_codes_in_rtl_lines_only(self):
        """``textlayer._shape``: خطِ راست‌به‌چپ ⇒ جداساز؛ خطِ چپ‌به‌راست و متنِ تهی ⇒ بی‌تغییر."""
        from apps.photoedit import textlayer

        if not textlayer.HAS_RAQM:
            self.skipTest("raqm نیست")
        out = textlayer._shape(f"کد: {CODE}", True)
        self.assertEqual(out, f"کد: {bidi.LRI}{CODE}{bidi.PDI}")
        self.assertEqual(textlayer._shape(CODE, False), CODE)
        self.assertEqual(textlayer._shape("", True), "")

    def test_poster_overlay_shape_isolates_codes(self):
        """``text_overlay.shape_rtl`` (پوسترِ فروشگاه) هم همان را می‌کند."""
        from services.imaging import text_overlay as tov

        if not tov._HAS_RAQM:
            self.skipTest("raqm نیست")
        self.assertEqual(tov.shape_rtl(f"کد: {CODE}"), f"کد: {bidi.LRI}{CODE}{bidi.PDI}")
