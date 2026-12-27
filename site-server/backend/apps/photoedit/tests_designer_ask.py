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


class PeopleInThePhotoTests(SimpleTestCase):
    """عکسِ آدم‌دار (طراحیِ ۷۴ چغر): نوشته روی صورت نمی‌افتد، دعوت و قیمت هر دو چاپ می‌شوند."""

    AN = dict(PlanCopyTests.AN, faces=[[0.55, 0.14, 0.62, 0.26], [0.33, 0.08, 0.41, 0.2]], size=[1024, 1024])

    def plan(self, recipe, fmt="square", **kw):
        """برنامهٔ الگو با عکسِ دو نفره. خروجی: برنامه."""
        brief = {"prompt": "", "format": fmt, "mood": "auto", "copy": {}, "has_logo": True, "an": self.AN, "can_cutout": False, "studio": False, "variation": 0} | kw
        return recipes.make_plan(recipe, brief)

    def test_poster_with_a_price_and_an_invitation(self):
        said = "پوسترِ باشگاه برای برنامهٔ ورزشی؛ تیتر «هر شاگرد، برنامهٔ خودش»، قیمت ۶۰۰٬۰۰۰ تومان، دعوت به امتحانِ رایگان"
        self.assertEqual(recipes.infer_recipe(said), "product_ad")
        self.assertEqual(recipes.infer_recipe("قیمت ۶۰۰ هزار تومان، دعوت به ثبت‌نام"), "product_ad")
        self.assertEqual(recipes.infer_recipe("قیمت ۶۰۰ هزار تومان"), "price_tag")
        self.assertEqual(recipes.infer_recipe("پوستر با برچسبِ قیمت"), "price_tag")
        steps = {s["id"]: s["params"] for s in self.plan("product_ad", prompt=said)["steps"]}
        self.assertEqual((steps["p"]["slot"], steps["cta"]["slot"], steps["cta"]["text"]), ("cta_r", "cta_l", "رایگان امتحان کنید"))
        self.assertEqual(steps["h"]["slot"], "talk")

    def test_every_recipe_keeps_clear_of_the_faces(self):
        from .designer import analyze, grid

        for recipe in ("product_ad", "price_tag", "sale_banner", "new_arrival"):
            for fmt in ("square", "portrait"):
                for s in self.plan(recipe, fmt, copy={"headline": "تیتر", "price": "۶۰۰٬۰۰۰ تومان", "cta": "ثبت‌نام کنید"})["steps"]:
                    slot = s["params"].get("slot")
                    if s["tool"] == "text" and slot not in ("free", "auto"):
                        self.assertLess(analyze.face_cover(grid.slot(slot, fmt, 1080, 1080), self.AN["faces"]), 0.12, (recipe, fmt, s["id"], slot))

    def test_logo_moves_off_a_face(self):
        an = dict(self.AN, faces=[[0.05, 0.05, 0.25, 0.3]])
        self.assertEqual(recipes._logo_spot({"an": an, "format": "square"}, "tl", "tr"), "tr")
        self.assertEqual(recipes._logo_spot({"an": self.AN, "format": "square"}, "tl", "tr"), "tl")

    def test_the_check_reports_words_on_a_face_and_cut_words(self):
        from .designer import analyze, qa

        self.assertEqual(analyze.face_cover((0, 0, 1, 0.3), self.AN["faces"]), 1.0)
        self.assertEqual(analyze.face_cover((0, 0.6, 1, 1), self.AN["faces"]), 0.0)
        self.assertTrue({"face", "cut"} <= set(qa.PENALTY) and set(qa.PENALTY) == set(qa.CAPS))

    def test_sale_for_an_audience(self):
        got = recipes.parse_prompt("تخفیفِ ۳۰ درصدی برای مربی‌ها، دعوت به ثبت‌نام")
        self.assertEqual((got["headline"], got["discount"], got["cta"]), ("تخفیف ویژهٔ مربی‌ها", "30", "ثبت‌نام کنید"))
        self.assertNotIn("subline", got)
        words = [s["params"]["text"] for s in self.plan("sale_banner", prompt="تخفیفِ ۲۰ درصدی")["steps"] if s["params"].get("text")]
        self.assertIn("تخفیفِ ویژه", words)

    def test_no_lonely_last_word_in_a_headline(self):
        from .designer import typo

        text = "از خانه شروع کن"
        layer = {"type": "text", "text": text, "size": 0.1, "font": "estedad", "weight": 800, "align": "right", "lh": 1.3, "color": "#111111", "width": 0.5}
        fit = typo.fit_text(layer, 1200, 520, 400, min_size=0.03, max_lines=2)
        fit = typo.no_orphan(layer, text, 0.1, 1200, 520, 400, 2, fit)
        self.assertGreater(len(str(fit["lines"][-1]).split()), 1)
