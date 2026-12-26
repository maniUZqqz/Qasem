"""آزمونِ «دستورِ فارسی ⇒ متنِ روی طرح» (بی هوشِ مصنوعی) و این‌که نوشتهٔ راهنما هرگز چاپ نشود."""
from django.test import SimpleTestCase

from .designer import ask, recipes


class AskReadTests(SimpleTestCase):
    """حرفِ آگهی تیتر می‌شود؛ حرف با طراح چاپ نمی‌شود."""

    def test_message_topic_audience_and_button(self):
        """طراحیِ ۷۳ (چغر، ۱۰/۰۵): سه پیشنهادِ بی‌نوشته."""
        r = ask.read("بنرِ چغر برای مربی‌ها؛ برنامهٔ تمرین و غذا در کمتر از یک دقیقه، دعوت به ثبت‌نام")
        self.assertEqual(r, {"headline": "برنامهٔ تمرین و غذا در کمتر از یک دقیقه", "subline": "ویژهٔ مربی‌ها", "cta": "ثبت‌نام کنید"})

    def test_instructions_are_never_printed(self):
        """طراحیِ ۷۲ (اباوان، ۱۰/۰۵): «تیترِ کوتاه» دستور است، «شیرِ انشعابِ لی فلت» موضوع."""
        r = ask.read("بنرِ اینستاگرام برای شیرِ انشعابِ لی فلت؛ تیترِ کوتاه و دعوت به استعلامِ قیمت")
        self.assertEqual(r, {"headline": "شیر انشعاب لی فلت", "cta": "استعلام قیمت"})
        for order in ("عکس رو شاد کن", "رنگ و نور را بهتر کن", "یک پوسترِ شیک و مدرن بساز", "زمینه تیره باشد، لوگو پایین", "سلام",
                      "متن را درشت و سفید بنویس", "لطفاً یک استوری جذاب بساز", "شیک و لوکس"):
            self.assertNotIn("headline", ask.read(order), order)

    def test_topic_without_a_kind_word_and_numbers(self):
        self.assertEqual(ask.read("پوسترِ آبپاشِ بارانیِ ۱٫۵ اینچ").get("headline"), "آبپاش بارانی ۱٫۵ اینچ")
        self.assertEqual(ask.read("پوستر برای کفشِ چرم با تخفیف ۳۰ درصد").get("headline"), "کفش چرم")
        self.assertEqual(ask.read("هر روز پانزده دقیقه برای خودت. شیک باشد").get("headline"), "هر روز پانزده دقیقه برای خودت")


class SaleAndRepeatTests(SimpleTestCase):
    """تخفیف، دکمهٔ تکراری و جملهٔ بی‌موضوع."""

    def test_the_discounted_thing_is_the_headline(self):
        self.assertEqual(ask.read("تخفیف ۲۰ درصدی شیرِ انشعاب"), {"headline": "تخفیف شیر انشعاب"})
        self.assertEqual(ask.read("تخفیف ۳۰ درصدی اشتراک برای مربی‌ها"), {"headline": "تخفیف اشتراک", "subline": "ویژهٔ مربی‌ها"})
        self.assertNotIn("headline", ask.read("تخفیف ۲۰٪"))

    def test_the_button_is_not_repeated_as_a_line(self):
        self.assertEqual(ask.read("استوریِ چغر؛ هر روز پانزده دقیقه برای خودت، ثبت‌نام کنید"),
                         {"headline": "هر روز پانزده دقیقه برای خودت", "cta": "ثبت‌نام کنید"})

    def test_a_reveal_without_a_subject_is_left_to_the_product_name(self):
        self.assertEqual(ask.read("رونمایی از محصولِ تازه"), {})


class WholePhotoTests(SimpleTestCase):
    """استوری و بنرِ افقی عکسِ مربع را نمی‌برند."""

    def test_story_and_banner_show_the_whole_square_photo(self):
        from .designer import build

        b = {"format": "landscape", "an": {"size": [1024, 1024]}, "studio": False}
        self.assertTrue(recipes._whole(b))
        self.assertTrue(recipes._whole(dict(b, format="story")))
        self.assertFalse(recipes._whole(dict(b, format="portrait")))
        self.assertFalse(recipes._whole(dict(b, an={"size": [1200, 640]})))
        zoom, cx, cy = build.shifted_view({"format": "landscape", "fit": "contain", "padding": 0}, (1024, 1024), -50)
        self.assertEqual((zoom, cy), (1.0, 0.5))
        from . import ops

        geo = ops.crop_format_geometry({"format": "landscape", "fit": "contain", "subject": "auto", "view": [zoom, cx, cy]}, 1024, 1024)
        self.assertEqual(geo["pos"][0], 0)


class BalanceTests(SimpleTestCase):
    """شکستنِ تیتر در مرزِ معنایی."""

    def test_second_line_starts_with_the_connector(self):
        from .designer import typo

        self.assertEqual(typo.balance("برنامهٔ تمرین و غذا در کمتر از یک دقیقه"), "برنامهٔ تمرین و غذا\nدر کمتر از یک دقیقه")
        self.assertEqual(typo.balance("شیر انشعاب لی فلت"), "شیر انشعاب لی فلت")
        self.assertEqual(typo.balance("هر روز پانزده دقیقه برای خودت"), "هر روز پانزده دقیقه\nبرای خودت")
        self.assertEqual(typo.balance("خطِ اول\nخطِ دومِ این تیترِ بلند"), "خطِ اول\nخطِ دومِ این تیترِ بلند")


class PlanCopyTests(SimpleTestCase):
    """الگو از دستور و نامِ محصول."""

    AN = {"size": [1024, 1024], "background": {"plain": False, "color": "#888888"}, "brightness": {"p50": 0.45, "contrast": 0.8, "p5": 0.1, "p95": 0.9, "mean": 0.5},
          "dominant": "#8a6a4a", "accent": "#6f903c", "subject": {"box": [0.3, 0.3, 0.7, 0.8], "method": "saliency", "area": 0.2, "center": [0.5, 0.55]},
          "slots": {"top": {"score": 0.2}, "bottom": {"score": 0.1}}}

    def texts(self, recipe, **kw):
        """متن‌های چاپ‌شدهٔ هر سه سبک. خروجی: list[list[str]]."""
        brief = {"prompt": "", "format": "portrait", "mood": "auto", "copy": {}, "has_logo": True, "an": self.AN, "can_cutout": False, "studio": False} | kw
        return [[s["params"]["text"] for s in recipes.make_plan(recipe, dict(brief, variation=v))["steps"] if s["params"].get("text")] for v in range(3)]

    def test_inquiry_is_a_button_not_a_price_tag(self):
        ask_price = "بنرِ اینستاگرام برای شیرِ انشعابِ لی فلت؛ تیترِ کوتاه و دعوت به استعلامِ قیمت"
        self.assertEqual(recipes.pick(ask_price, False), "product_ad")
        for t in self.texts("product_ad", prompt=ask_price):
            self.assertEqual(t, ["شیر انشعاب لی فلت", "استعلام قیمت"])

    def test_the_hint_is_never_printed(self):
        for t in self.texts("price_tag", item={"name": "شیر انشعاب لی فلت (مدل ۲)", "price": ""}):
            self.assertEqual(t, ["شیر انشعاب لی فلت", "استعلام قیمت"])
        for t in self.texts("price_tag", item={"name": "کفش", "price": "450000 تومان"}):
            self.assertIn("۴۵۰٬۰۰۰ تومان", t)

    def test_a_button_needs_a_template_with_a_button(self):
        self.assertEqual(recipes.pick("هر روز پانزده دقیقه برای خودت، ثبت‌نام کنید", False), "product_ad")
        self.assertEqual(recipes.pick("یک شعارِ ساده روی عکس", False), "caption")

    def test_three_proposals_really_differ(self):
        """سه پیشنهاد باید سه ظاهر داشته باشند، حتی روی عکسِ شلوغ و بی‌تیتر."""
        for recipe, prompt in (("product_ad", "بنر برای شیرِ انشعابِ لی فلت، دعوت به ثبت‌نام"), ("caption", "هر روز پانزده دقیقه برای خودت"), ("caption", "")):
            brief = {"prompt": prompt, "format": "portrait", "mood": "auto", "copy": {}, "has_logo": True, "an": self.AN, "can_cutout": False, "studio": False}
            looks = [str([(s["tool"], {k: v for k, v in s["params"].items() if k not in ("font", "weight")}) for s in recipes.make_plan(recipe, dict(brief, variation=v))["steps"]])
                     for v in range(3)]
            self.assertEqual(len(set(looks)), 3, (recipe, prompt))
