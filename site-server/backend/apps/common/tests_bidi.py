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


# ───────────────────────────── دورِ «بازبینیِ بازارِ ۴» (۱۲/۱۳): رقمِ فارسی/عربی، کسر، واحد، تلفن، جهتِ خانهٔ جدول

PHONE_FA = "۰۹۱۲ ۰۰۰ ۱۲۳۴"          # شمارهٔ ساختگی (نه شمارهٔ واقعیِ کسی)


class PersianDigitRunTests(SimpleTestCase):
    """قطعه‌های عددیِ رقمِ فارسی/عربی هم جدا و چپ‌به‌راست می‌شوند؛ دو استثنای عمدی (عددِ تک، بازهٔ دوبخشیِ کوتاه) دست نمی‌خورند."""

    def test_persian_phone_is_one_isolated_run(self):
        """«تلفن و واتساپ: ۰۹۱۲ ۰۰۰ ۱۲۳۴» ⇒ کلِ تلفن یک LRI…PDI (نه هر گروه جدا)."""
        out = bidi.isolate_ltr(f"تلفن و واتساپ: {PHONE_FA}")
        self.assertEqual(out, f"تلفن و واتساپ: {bidi.LRI}{PHONE_FA}{bidi.PDI}")

    def test_fraction_with_whole_part_and_latin_unit(self):
        """«سایز (in): ۱ ۱/۲» ⇒ «in» و «۱ ۱/۲» هر کدام یک قطعه؛ «۶٫۳ bar» و «۹۰ mm» عدد با واحد."""
        out = bidi.isolate_ltr("سایز (in): ۱ ۱/۲")
        self.assertIn(f"{bidi.LRI}۱ ۱/۲{bidi.PDI}", out)
        self.assertIn(f"({bidi.LRI}in{bidi.PDI})", out)
        spec = bidi.isolate_ltr("۹۰ mm · بات فیوژن · ۲۶ · ۶٫۳ bar")
        self.assertTrue(spec.startswith(f"{bidi.LRI}۹۰ mm{bidi.PDI}"), spec)
        self.assertTrue(spec.endswith(f"{bidi.LRI}۶٫۳ bar{bidi.PDI}"), spec)
        self.assertIn(" · ۲۶ · ", spec)                                      # عددِ تکِ فارسی بی‌جداساز می‌ماند (استثنای مستند؛ رندرش یکی است)
        self.assertNotIn(f"{bidi.LRI}۲۶{bidi.PDI}", spec)

    def test_separators_times_plus_and_arabic_digits(self):
        """«۲۰ × ۳۰»، «+98 912 …»، کدِ رقمِ فارسیِ خط‌تیره‌دار و رقمِ عربی (٠-٩) هر کدام یک قطعه‌اند."""
        self.assertIn(f"{bidi.LRI}۲۰ × ۳۰{bidi.PDI}", bidi.isolate_ltr("ابعاد ۲۰ × ۳۰ سانتی‌متر"))
        self.assertIn(f"{bidi.LRI}+98 912 000 1234{bidi.PDI}", bidi.isolate_ltr("تلفن +98 912 000 1234"))
        self.assertIn(f"{bidi.LRI}۳۵۵۲۰۰۰-۸۳۵۳۲-۰۰۰۱{bidi.PDI}", bidi.isolate_ltr("کد: ۳۵۵۲۰۰۰-۸۳۵۳۲-۰۰۰۱"))
        self.assertIn(f"{bidi.LRI}٠٩١٢ ٠٠٠{bidi.PDI}", bidi.isolate_ltr("هاتف: ٠٩١٢ ٠٠٠"))
        self.assertIn(f"{bidi.LRI}۶۰۰٬۰۰۰{bidi.PDI}", bidi.isolate_ltr("قیمت ۶۰۰٬۰۰۰ تومان"))

    def test_deliberate_exceptions_bare_number_and_short_range(self):
        """عددِ تکِ فارسی («۱۲۳») و بازهٔ دوبخشیِ کوتاه («۱۰-۲۰»، خوانندهٔ فارسی از راست می‌خواند) دست نمی‌خورند."""
        for s in ("فقط فارسی ۱۲۳", "سن ۱۰-۲۰ سال", "ساعت ۹-۱۷"):
            self.assertEqual(bidi.isolate_ltr(s), s)

    def test_lrm_mode_covers_persian_digits(self):
        """حالتِ «lrm» (PowerPoint) تلفنِ رقمِ فارسی را هم با LRM می‌پوشاند."""
        out = bidi.isolate_ltr(f"تلفن: {PHONE_FA}", "lrm")
        self.assertEqual(out, f"تلفن: {bidi.LRM}{PHONE_FA}{bidi.LRM}")

    def test_content_dir_and_split_words(self):
        """جهتِ صریحِ خانه از محتوا؛ واژه‌های خطِ راست‌به‌چپ قطعهٔ چندواژه‌ای را جدا نمی‌کنند."""
        self.assertEqual(bidi.content_dir("۹۰ mm · بات فیوژن · ۲۶ · ۶٫۳ bar"), "rtl")
        self.assertEqual(bidi.content_dir("۹۰ mm"), "ltr")
        self.assertEqual(bidi.content_dir("3552000-83532-0001"), "ltr")
        self.assertEqual(bidi.content_dir(PHONE_FA), "ltr")
        self.assertEqual(bidi.split_words(f"تلفن: {PHONE_FA} و سایت"), ["تلفن:", PHONE_FA, "و", "سایت"])
        self.assertEqual(bidi.split_words("قطر ۹۰ mm است"), ["قطر", "۹۰ mm", "است"])


class PersianDigitRenderTests(SimpleTestCase):
    """رندرِ واقعیِ Pillow/raqm: گروه‌های تلفنِ رقمِ فارسی به همان ترتیبِ نوشته (چپ به راست) کشیده می‌شوند، نه برعکس."""

    def _left_block_matches(self, txt: str, block: str) -> float:
        """اختلافِ نسبیِ بخشِ چپِ «txt» (راست‌به‌چپ) با رندرِ تنهای «block» (چپ‌به‌راست). ورودی: دو متن؛ خروجی: float (۰ = یکسان)."""
        from PIL import Image, ImageDraw

        from apps.design_studio import typeset

        wide = Image.new("L", (900, 70), 255)
        typeset.draw_line(ImageDraw.Draw(wide), 20, 50, txt, "vazirmatn", 500, 40, 0, True)
        ref = Image.new("L", (900, 70), 255)
        typeset.draw_line(ImageDraw.Draw(ref), 20, 50, block, "vazirmatn", 500, 40, 0, False)
        bw = int(typeset.line_width_px(block, "vazirmatn", 500, 40, False))
        a, b = list(wide.crop((20, 0, 20 + bw, 70)).getdata()), list(ref.crop((20, 0, 20 + bw, 70)).getdata())
        return sum(abs(x - y) for x, y in zip(a, b)) / (len(a) * 255)

    def test_phone_groups_keep_their_order(self):
        """«تلفن: ۰۹۱۲ ۰۰۰ ۱۲۳۴» ⇒ لبهٔ چپِ تصویر همان «۰۹۱۲ ۰۰۰ ۱۲۳۴»ِ چپ‌به‌راست است؛ ترتیبِ برعکس («۱۲۳۴ ۰۰۰ ۰۹۱۲») نیست."""
        from PIL import features

        if not features.check("raqm"):
            self.skipTest("raqm نیست")
        self.assertLess(self._left_block_matches(f"تلفن: {PHONE_FA}", PHONE_FA), 0.02)
        self.assertGreater(self._left_block_matches(f"تلفن: {PHONE_FA}", "۱۲۳۴ ۰۰۰ ۰۹۱۲"), 0.02)

    def test_fraction_keeps_whole_part_first(self):
        """«سایز: ۱ ۱/۲» ⇒ «۱ ۱/۲» (نه «۱/۲ ۱») در لبهٔ چپ."""
        from PIL import features

        if not features.check("raqm"):
            self.skipTest("raqm نیست")
        self.assertLess(self._left_block_matches("سایز: ۱ ۱/۲", "۱ ۱/۲"), 0.02)


class PersianDigitShapingHooksTests(SimpleTestCase):
    """نقطه‌های شکل‌دهی (پوسترِ فروشگاه، تامبنیل، لایهٔ متنِ PDF) تلفنِ رقمِ فارسی را جدا می‌کنند."""

    def test_overlay_typo_and_pdf_text_layer(self):
        """``text_overlay.shape_rtl`` و ``thumbs.typo._shape`` جداساز می‌گذارند؛ ``design_studio.pdf._visual`` ترتیبِ دیداریِ درستِ گروه‌ها را می‌دهد."""
        from apps.design_studio import pdf
        from apps.thumbs import typo
        from services.imaging import text_overlay as tov

        txt = f"تلفن: {PHONE_FA}"
        if tov._HAS_RAQM:
            self.assertEqual(tov.shape_rtl(txt), f"تلفن: {bidi.LRI}{PHONE_FA}{bidi.PDI}")
        if typo.HAS_RAQM:
            self.assertEqual(typo._shape(txt, True), f"تلفن: {bidi.LRI}{PHONE_FA}{bidi.PDI}")
            self.assertEqual(typo._shape(txt, False), txt)
        vis = pdf._visual(txt)
        self.assertIn(PHONE_FA, vis)                                         # گروه‌ها به ترتیبِ چپ‌به‌راست، نه «۱۲۳۴ ۰۰۰ ۰۹۱۲»
        self.assertFalse(any(c in vis for c in "\u2066\u2067\u2068\u2069\u200e"))
