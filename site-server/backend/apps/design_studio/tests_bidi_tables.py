"""دورِ «بازبینیِ بازارِ ۴» (۱۲/۱۳) در استودیوی طراحی: ترتیبِ عدد/کد/تلفنِ رقمِ فارسی در همهٔ مسیرهای سند، و جهتِ صریحِ هر خانهٔ جدول.

چه آزموده می‌شود (همه با دادهٔ ساختگی؛ شمارهٔ تلفنِ ساختگی، نه شمارهٔ واقعیِ کسی):
* خانهٔ «مشخصات»ِ جدولِ سایز و کد با ردیف‌هایی مثلِ ردیف‌های واقعیِ کاتالوگ («110 mm · بات فیوژن · 26 · 6.3 bar» که با واحدِ لاتین شروع می‌شود،
  «نر · رزوه‌ای ماده · 1 1/2 in») جهتِ «rtl» می‌گیرد و رندرِ واقعیِ PNG (Pillow + raqm، همان مسیرِ ``render_png``) بخشِ «۱۱۰ mm» را سمتِ راست و
  «۶٫۳ bar» را یک‌تکه سمتِ چپ می‌کشد؛
  خانهٔ «سایز» و «کد» ⇒ «ltr».
* عنوانِ کادرِ تماس متناسب با فروشگاه (نرم‌افزار/خدمت ⇒ «برای پرسش و سفارش»؛ کالای کددار ⇒ «… سفارش با کد»).
* PPTX (LRM دورِ تلفنِ رقمِ فارسی)، SVGِ متنی (LRI…PDI)، خطِ تراز‌دوطرفه (تلفن یک واژه) و نسخهٔ رندر در نامِ کشِ پیش‌نمایش.
"""
from django.test import SimpleTestCase, TestCase

from apps.common import bidi

from . import catalog_doc, catalog_pages as cp, scene, services as S, typeset
from .tests_marketfix import make_store

PHONE_FA = "۰۹۱۲ ۰۰۰ ۱۲۳۴"
SPEC_TABLE = """«سه‌راهِ نمونه» از گروهِ «اتصالات جوشی» با ۳ سایز و کدِ جداگانه.
جدولِ سایز و کد (۲ ردیفِ اول از ۳ ردیفِ سایت):
• 90 mm · 110 mm · بات فیوژن · 26 · 6.3 bar — 0971130-83532-0044
• 32 mm · نر · رزوه‌ای ماده · 1 1/2 in — 0971240-83532-0073
… و ۱ ردیفِ دیگر در سایت؛ جدولِ کامل و قیمت با استعلام."""


def _block_diff(img, box, ref) -> float:
    """اختلافِ نسبیِ یک برشِ تصویر با تصویرِ مرجعِ هم‌اندازه (۰ = یکسان). ورودی: img، box، ref؛ خروجی: float."""
    a = list(img.crop(box).getdata())
    b = list(ref.getdata())
    return sum(abs(x - y) for x, y in zip(a, b)) / (max(1, len(a)) * 255)


def _render_line(text: str, rtl: bool, size: int = 40, width: int = 1400):
    """یک خط با همان مسیرِ رندرِ صفحه (``typeset.draw_line``) روی بومِ سفید؛ لبهٔ چپِ متن در x=20. خروجی: (تصویر، پهنای متن)."""
    from PIL import Image, ImageDraw

    img = Image.new("L", (width, 80), 255)
    typeset.draw_line(ImageDraw.Draw(img), 20, 56, text, "vazirmatn", 400, size, 0, rtl)
    return img, typeset.line_width_px(text, "vazirmatn", 400, size, rtl)


class SizeTableCellDirectionTests(TestCase):
    """هر خانهٔ جدولِ سایز و کد جهتِ صریحِ خودش را از محتوایش می‌گیرد و رندرِ PNG ترتیبِ درست دارد."""

    def setUp(self):
        """فروشگاهِ ساختگیِ اباوان‌مانند که هر محصولش جدولِ بالا را دارد."""
        from apps.products.models import Product

        self.owner, self.store = make_store(lines=1)
        Product.objects.filter(store=self.store).update(description=SPEC_TABLE)
        self.doc = S.create_doc(self.store, self.owner, "catalog")
        self.sc = catalog_doc.build_scene(self.doc.data, S.store_info(self.store, self.doc.data["settings"]), S.image_source(self.store))
        self.page = next(p for p in self.sc["pages"] if p["type"] == "size_table")

    def _el(self, eid: str) -> dict:
        """عنصرِ متنیِ صفحهٔ جدول با شناسهٔ eid."""
        return next(e for e in self.page["elements"] if e.get("id") == eid)

    def test_cells_get_an_explicit_direction(self):
        """مشخصاتِ دارای حرفِ فارسی ⇒ rtl؛ سایزِ «۹۰ mm» و کد ⇒ ltr؛ هیچ خانه‌ای «auto» نیست."""
        spec, size, code = self._el("r0-spec"), self._el("r0-size"), self._el("r0-code")
        self.assertEqual(spec["text"], "۱۱۰ mm · بات فیوژن · ۲۶ · ۶٫۳ bar")
        self.assertEqual(spec["dir"], "rtl")
        self.assertTrue(all(ln["rtl"] for ln in spec["lay"]["lines"]))
        self.assertEqual(size["dir"], "ltr")
        self.assertEqual(code["dir"], "ltr")
        self.assertEqual(self._el("r1-spec")["dir"], "rtl")

    def test_spec_cell_renders_in_reading_order(self):
        """رندرِ واقعی: سمتِ چپِ خطِ مشخصات «۶٫۳ bar» یک‌تکه است و سمتِ راستش «۱۱۰ mm» (پیش‌تر «bar» کنارِ «بات فیوژن» و «۶٫۳» جدا بود)."""
        from PIL import features

        if not features.check("raqm"):
            self.skipTest("raqm نیست")
        line = self._el("r0-spec")["lay"]["lines"][0]
        img, w = _render_line(line["t"], line["rtl"])
        left_ref, lw = _render_line("۶٫۳ bar", False)
        right_ref, rw = _render_line("۱۱۰ mm", False)
        self.assertLess(_block_diff(img, (20, 0, 20 + int(lw), 80), left_ref.crop((20, 0, 20 + int(lw), 80))), 0.03)
        x0 = 20 + int(round(w - rw))
        self.assertLess(_block_diff(img, (x0, 0, x0 + int(rw), 80), right_ref.crop((20, 0, 20 + int(rw), 80))), 0.03)

    def test_fraction_row_keeps_inch_size_whole(self):
        """ردیفِ «… · ۱ ۱/۲ in»: سمتِ چپِ خط «۱ ۱/۲ in» یک‌تکه است (نه «۱/۲ ۱»)."""
        from PIL import features

        if not features.check("raqm"):
            self.skipTest("raqm نیست")
        line = self._el("r1-spec")["lay"]["lines"][0]
        self.assertTrue(line["t"].endswith("۱ ۱/۲ in"), line["t"])
        img, _w = _render_line(line["t"], line["rtl"])
        ref, lw = _render_line("۱ ۱/۲ in", False)
        self.assertLess(_block_diff(img, (20, 0, 20 + int(lw), 80), ref.crop((20, 0, 20 + int(lw), 80))), 0.03)

    def test_help_title_matches_the_kind_of_store(self):
        """فروشگاهِ کالای کددار ⇒ «… سفارش با کد»؛ نرم‌افزار/خدمتِ قیمت‌دار ⇒ «برای پرسش و سفارش»."""
        ctx = cp.Ctx({}, {"palette": {}, "fonts": {"heading": "x", "body": "x"}}, {1: {"id": 1, "desc": SPEC_TABLE, "price": None, "price_note": "استعلام قیمت"}}, "x", [])
        self.assertEqual(cp.help_title(ctx), "برای قیمت و موجودی و سفارش با کد")
        ctx.products = {1: {"id": 1, "desc": "بستهٔ توکن", "price": 600000.0}}
        self.assertEqual(cp.help_title(ctx), "برای پرسش و سفارش")
        ctx.products = {1: {"id": 1, "desc": "کالا", "price": None, "price_note": "استعلام قیمت"}}
        self.assertEqual(cp.help_title(ctx), "برای قیمت، موجودی و سفارش")


class OtherPathsTests(SimpleTestCase):
    """PPTX، SVG، تراز‌دوطرفه و کشِ پیش‌نمایش با تلفنِ رقمِ فارسی."""

    def test_pptx_wraps_persian_phone_with_lrm(self):
        """XMLِ اسلاید: «تلفن: ‎۰۹۱۲ ۰۰۰ ۱۲۳۴‎»."""
        import io
        import zipfile

        from . import images, pptx

        page = scene.finalize_page({"id": "s1", "w": 1920, "h": 1080, "bg": "#ffffff", "notes": "", "elements": [
            scene.text("t", 100, 100, 1200, 80, f"تلفن: {PHONE_FA}", font="vazirmatn", size=40, color="#000000", align="right")]})
        data = pptx.build_pptx([page], images.ImageSource(), unit="px")
        xml = zipfile.ZipFile(io.BytesIO(data)).read("ppt/slides/slide1.xml").decode("utf-8")
        self.assertIn(f"{bidi.LRM}{PHONE_FA}{bidi.LRM}", xml)

    def test_svg_text_isolates_persian_phone(self):
        """SVGِ متنی (نه منحنی): متنِ خط LRI…PDI دورِ تلفن دارد."""
        from . import images, render_svg

        page = scene.finalize_page({"id": "s1", "w": 800, "h": 200, "bg": "#ffffff", "notes": "", "elements": [
            scene.text("t", 10, 10, 700, 60, f"تلفن و واتساپ: {PHONE_FA}", font="vazirmatn", size=30, color="#000000", align="right")]})
        svg = render_svg.page_svg(page, images.ImageSource(), text_mode="text")
        self.assertIn("<text", svg)
        self.assertIn(f"{bidi.LRI}{PHONE_FA}{bidi.PDI}", svg)

    def test_auto_direction_and_justified_words(self):
        """«auto»: هر حرفِ فارسی ⇒ rtl (حتی اگر با واحدِ لاتین شروع شود)؛ خطِ تراز‌دوطرفه تلفن را یک واژه می‌بیند."""
        self.assertTrue(typeset.is_rtl("۹۰ mm · بات فیوژن"))
        self.assertTrue(typeset.is_rtl("ABAone چیست؟"))
        self.assertFalse(typeset.is_rtl("Hello world"))
        self.assertFalse(typeset.is_rtl("۹۰ mm"))
        text = ("برای استعلامِ قیمت و موجودی با شمارهٔ " + PHONE_FA + " در واتساپ پیام بدهید و کدِ کالا را بفرستید تا پاسخ بگیرید. ") * 3
        lay = typeset.layout_text(text, size=16, w=260, justify=True)
        words = [w["t"] for ln in lay["lines"] for w in (ln.get("words") or [])]
        self.assertTrue(words)
        self.assertFalse(any(w in ("۰۹۱۲", "۰۰۰", "۱۲۳۴") for w in words), words)

    def test_preview_cache_key_carries_the_render_revision(self):
        """کشِ پیش‌نمایش با نسخهٔ رندر کلید می‌خورد تا PNGِ رندرِ قدیمی پس از استقرار دیده نشود."""
        import inspect

        self.assertTrue(S.RENDER_REV)
        self.assertIn("RENDER_REV", inspect.getsource(S.preview_bytes))
