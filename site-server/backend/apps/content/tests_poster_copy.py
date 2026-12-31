"""آزمونِ متن و امضای پوستر: ادعای بی‌سند و تیترِ «فقط نام» رد شود، جوابِ بد پوستر را نخواباند، لوگو و سایتِ فروشگاه روی پوستر بیاید."""
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase
from PIL import Image, ImageDraw

from apps.content import poster_copy as C
from apps.content import product_scene as PS
from services.imaging import text_overlay as T


def product(**kw):
    """کالای ساختگی با همان فیلدهایی که `poster_copy` می‌خواند."""
    store = SimpleNamespace(name="آب‌یار", description="آبپاش و اتصالات", contact={"phone": "09120000000"}, colors={"primary": "#55b947"},
                            social_links={"website": "https://shop.example"}, logo=None)
    base = dict(name="آبپاش گیربکسی", short_description="چرخشِ نرم با نیروی آب", description="پاششِ یکنواخت؛ در فشارِ پایین هم کار می‌کند. ورودی ۲ اینچ.", tags=[],
                price=0, marketing_notes="", category_id=None, category=None, store=store, attributes=SimpleNamespace(all=lambda: []))
    return SimpleNamespace(**{**base, **kw})


class ProblemsTests(SimpleTestCase):
    """گروهِ آزمون‌های «سنجشِ تیتر» — 3 آزمون."""

    def test_a_headline_about_choosing_a_model_says_nothing(self):
        """«انتخابِ مدلِ مناسب» (پوسترِ ۴۶ اباوان) و «قطر دلخواه، ابعاد مناسب» (۳۸) رد می‌شود؛ تیترِ کارِ کالا می‌ماند."""
        known = "شیر انشعاب لی فلت 20 16 bbl rb"
        for text in ("انتخاب مدلِ مناسب", "قطر دلخواه، ابعاد مناسب"):
            self.assertTrue(C.unsupported(text, known), text)
        for text in ("هر ردیف، یک شیرِ جدا", "آبپاش، بالاتر از محصول"):
            self.assertEqual(C.unsupported(text, known), "", text)

    def test_true_training_advice_is_not_a_claim(self):
        """موشنِ ۹۷ چغر: «۱۰ دقیقه پیاده‌روی» با ادعای «دقیق» یکی گرفته می‌شد و نکته‌ها حذف می‌شدند. ادعای واقعیِ همان واژه‌ها هنوز رد می‌شود."""
        from apps.content.caption_rules import claim_problem

        known = "چغر برنامه تمرین و غذا"
        advice = ("۱۰ دقیقه پیاده‌رویِ سریع بعد از ناهار", "تمرینِ مقاومتی با کش", "شکم را محکم نگه دارید", "کیفیتِ خواب را بالا ببرید", "اولین قدم: کفش را کنارِ در بگذارید",
                  "به نفس دقت کنید", "از گرم بودنِ بدن مطمئن شوید", "عضله را با ماساژ آرام کنید", "همراهِ ماست بخورید")
        for text in advice:
            self.assertEqual((C.unsupported(text, known), claim_problem(text, known)), ("", ""), text)
        for text in ("اندازه‌گیریِ دقیق", "بدنهٔ مقاوم", "اتصالِ محکم", "اولین در ایران", "ارسالِ سریع", "کیفیتِ بالا", "انتخابی مطمئن", "با ما پیشرفت کنید"):
            self.assertTrue(C.unsupported(text, known), text)

    def test_unproved_claims_and_bare_names_are_refused(self):
        """آزمون: «هوشمند» بی‌سند، نامِ تنها، کلیشه، عددِ بی‌سند و متنِ بلند رد می‌شوند."""
        p = product()
        self.assertIn("هوشمند", C.problems("آبیاری هوشمند، برداشت فراوان", "", p)[0])
        self.assertIn("only the product's name", C.problems("آبپاشِ گیربکسی", "", p)[0])
        self.assertTrue(C.problems("پاششِ نرم", "کلیدِ موفقیتِ شما", p))
        self.assertTrue(C.problems("تا ۴۰ متر پاشش", "", p))
        self.assertTrue(C.problems("پاششِ نرم و یکنواخت برای مزرعه و باغ و گلخانه و چمن", "", p))

    def test_a_list_of_words_and_an_easy_promise_are_refused(self):
        """آزمون: زیرخطِ «عادت، نظم، ریکاوری» جمله نیست؛ «دقیق، بدون دردسر» برای لوله قولِ بی‌سند است؛ فهرستِ اندازه‌ها مجاز است."""
        p = product(description="آبپاش با ورودیِ ۲ اینچ، ۳ اینچ و ۴ اینچ")
        self.assertIn("list of words", C.problems("تمرینت رو هدفمند کن", "چغر: عادت، نظم، ریکاوری، برنامهٔ منظم", p)[0])
        self.assertTrue(C.problems("آبیاری دقیق، بدون دردسر", "", p))
        self.assertEqual(C.problems("پاششِ نرم برای زمینِ تو", "ورودیِ ۲ اینچ، ۳ اینچ، ۴ اینچ", p), [])

    def test_even_names_the_hard_condition(self):
        """«حتی با بادِ کم» مزیت نیست (پوسترِ ۶۰ اباوان)؛ «حتی در باد» و «حتی در فشارِ کم» درست‌اند."""
        p = product(description="آبپاشی که باد روی چرخشِ آن اثر ندارد و در فشارِ کم کار می‌کند")
        self.assertIn("hard condition", " ".join(C.problems("پاششِ نرم، حتی با بادِ کم", "", p)))
        for text in ("پاششِ نرم، حتی در باد", "پاششِ نرم، حتی در فشارِ کم"):
            self.assertEqual(C.problems(text, "", p), [], text)

    def test_a_claim_found_in_the_data_is_allowed(self):
        """آزمون: همان واژه وقتی در دادهٔ کالا هست ایراد نیست؛ عددِ ثبت‌شده هم."""
        self.assertEqual(C.problems("پاششِ نرم و یکنواخت", "ورودیِ ۲ اینچ، در فشارِ پایین هم کار می‌کند", product()), [])
        self.assertEqual(C.problems("آبیاریِ هوشمند", "", product(description="کنترلرِ هوشمند دارد")), [])


class LinesTests(SimpleTestCase):
    """گروهِ آزمون‌های «انتخابِ تیتر» — 5 آزمون."""

    def test_the_first_clean_option_wins(self):
        """آزمون: پیشنهادِ اولِ ایراددار کنار می‌رود و بعدی می‌ماند."""
        ask = lambda prompt: {"options": [{"headline_fa": "بهترین آبپاش", "subline_fa": ""}, {"headline_fa": "«پاششِ نرم»", "subline_fa": "در فشارِ پایین هم کار می‌کند."}]}  # noqa: E731
        self.assertEqual(C.lines(product(), ask), ("پاششِ نرم", "در فشارِ پایین هم کار می‌کند"))

    def test_the_second_try_hears_why_the_first_was_refused(self):
        """آزمون: دورِ دوم دلیلِ رد شدن را در پرامپت دارد."""
        seen = []

        def ask(prompt):
            """بارِ اول ادعای بی‌سند، بارِ دوم جوابِ خوب."""
            seen.append(prompt)
            return {"options": [{"headline_fa": "آبیاری هوشمند" if len(seen) == 1 else "باد حریفش نیست", "subline_fa": ""}]}

        self.assertEqual(C.lines(product(), ask)[0], "باد حریفش نیست")
        self.assertIn("هوشمند» is not in the product data", seen[1])

    def test_a_statement_loses_its_question_mark(self):
        """آزمون: علامتِ پرسش فقط روی پرسشِ واقعی می‌ماند."""
        self.assertEqual(C._clean("باد، پاشش را مختل نمی‌کند؟"), "باد، پاشش را مختل نمی‌کند")
        self.assertEqual(C._clean("آب رو کجا می‌خوای هدایت کنی؟"), "آب رو کجا می‌خوای هدایت کنی؟")
        self.assertEqual(C._clean("برنامهٔ تمرین داری؟"), "برنامهٔ تمرین داری؟")

    def test_a_good_headline_survives_a_bad_subline(self):
        """آزمون: زیرخطِ ایراددار حذف می‌شود، تیترِ خوب می‌ماند."""
        ask = lambda prompt: {"options": [{"headline_fa": "پاششِ نرم", "subline_fa": "با کیفیتِ تضمینی"}]}  # noqa: E731
        self.assertEqual(C.lines(product(), ask), ("پاششِ نرم", ""))

    def test_a_dead_model_still_gives_a_true_poster(self):
        """آزمون: مدل خطا داد ⇒ تیترِ کارگردان اگر درست است؛ وگرنه نامِ کالا و خطی از دادهٔ خودش."""
        def dead(prompt):
            """مدلِ خاموش."""
            raise RuntimeError("offline")

        self.assertEqual(C.lines(product(), dead, headline="پاششِ یکنواخت", subline="بهترینِ بازار"), ("پاششِ یکنواخت", ""))
        self.assertEqual(C.lines(product(), dead, headline="آبیاری هوشمند"), ("آبپاش گیربکسی", "چرخشِ نرم با نیروی آب"))
        self.assertFalse(C.valid({"options": []})[0])
        self.assertTrue(C.valid({"options": [{"headline_fa": "الف"}, "x"]})[0])


class OwnerOrderTests(SimpleTestCase):
    """سفارشِ مالک موضوعِ پوستر است (پوسترِ ۷۷ چغر: سفارش «سه حرکتِ کششی»، تیتر «تمرینت رو هدفمند کن»)."""

    ORDER = "سه حرکتِ کششیِ ساده بعد از تمرین"
    WANT = {"description": "ساختنِ عادتِ تمرین، هدف‌گذاری، خواب و ریکاوری", "name": "توسعهٔ فردی و بدن‌سازی", "short_description": "محتوای آموزشی دربارهٔ تمرین"}

    def test_the_subject_is_the_order_without_its_look(self):
        """رنگ، نور، تیتر و چیدمان موضوع نیستند."""
        self.assertEqual(C.subject(self.ORDER + "؛ زمینهٔ روشن"), self.ORDER)
        self.assertEqual(C.subject("نمای تمیز روی میزِ کارگاه؛ تیترِ ساده و استعلامِ قیمت"), "")
        self.assertEqual(C.subject(""), "")

    def test_a_headline_away_from_the_order_is_refused(self):
        """تیترِ کلی رد می‌شود و تیتری که از کشش می‌گوید می‌ماند."""
        ask = lambda prompt: {"options": [{"headline_fa": "تمرینت رو هدفمند کن", "subline_fa": "خواب هم بخشی از تمرین است."},  # noqa: E731
                                          {"headline_fa": "بعد از تمرین، کشش یادت نره", "subline_fa": "ریکاوری هم بخشی از تمرین است."}]}
        self.assertEqual(C.lines(product(**self.WANT), ask, order=self.ORDER), ("بعد از تمرین، کشش یادت نره", "ریکاوری هم بخشی از تمرین است"))

    def test_the_inquiry_badge_only_when_ordered(self):
        """قیمتِ ثبت‌شده همیشه می‌ماند؛ «استعلامِ قیمت» فقط با سفارشِ مالک."""
        self.assertEqual(C.badge("", "تیترِ ساده و استعلامِ قیمت"), "استعلامِ قیمت")
        self.assertEqual((C.badge("", "نمای تمیز"), C.badge("۱۲۰٬۰۰۰ تومان", "استعلام")), ("", "۱۲۰٬۰۰۰ تومان"))

    def test_the_order_itself_is_the_last_resort(self):
        """هیچ پیشنهادی از موضوع نگفت ⇒ خودِ سفارش تیتر می‌شود، نه نامِ محصول."""
        ask = lambda prompt: {"options": [{"headline_fa": "تمرینت رو هدفمند کن", "subline_fa": ""}]}  # noqa: E731
        self.assertEqual(C.lines(product(**self.WANT), ask, order=self.ORDER), (self.ORDER, ""))

    def test_the_owners_quoted_headline_is_printed_as_is(self):
        """تیترِ داخلِ گیومه عینِ خودش می‌ماند و عددِ خودِ مالک «بی‌سند» نیست."""
        ask = lambda prompt: {"options": [{"headline_fa": "چیزِ دیگر", "subline_fa": "پاششِ نرم در فشارِ پایین."}]}  # noqa: E731
        self.assertEqual(C.lines(product(), ask, order="رویش بنویس «۲۰٪ تخفیفِ یلدا»، زمینهٔ قرمز"), ("۲۰٪ تخفیفِ یلدا", "پاششِ نرم در فشارِ پایین"))
        self.assertEqual(C.exact_headline("تیترِ پوستر: «جمعه‌ها هم بازیم»"), "جمعه‌ها هم بازیم")
        self.assertEqual(C.exact_headline("پوستری با متنِ کم و حسِ «صبحِ زود»"), "")
        ask = lambda prompt: {"options": [{"headline_fa": "تخفیفِ ۲۰ درصدیِ آخرِ هفته", "subline_fa": ""}]}  # noqa: E731
        self.assertEqual(C.lines(product(), ask, order="تخفیفِ ۲۰ درصدی تا آخرِ هفته")[0], "تخفیفِ ۲۰ درصدیِ آخرِ هفته")


class NewsPosterTests(SimpleTestCase):
    """پوسترِ «خبرِ ورزشیِ روز» تیترِ واقعی و نامِ منبع دارد (پوسترِ ۶۶ چغر فقط شعارِ محصول داشت)."""

    ROW = {"title": "قهرمانی تاریخی در ۲۰۲۶؛ نخستین طلای والیبال ایران در جهان", "summary": "تیم زیر ۱۷ سال پسر ایران قهرمان جهان شد.", "publisher": "مهر",
           "published": "2026-12-26T08:00:00+00:00", "url": "https://x"}

    def dead(self, prompt):
        """مدل نباید پرسیده شود."""
        raise AssertionError("the model is not needed")

    def test_the_source_title_is_the_headline(self):
        head, sub = C.news_lines(self.ROW, self.dead)
        self.assertEqual(head, "نخستین طلای والیبال ایران در جهان")
        self.assertEqual(sub, "قهرمانی تاریخی در ۲۰۲۶ • منبع: مهر، ۵ دی")

    def test_a_long_title_is_shortened_with_its_own_words_only(self):
        row = {**self.ROW, "title": "کشتی جهان در سال ۲۰۲۶ از همه رشته‌ها پیشی گرفت و رکوردشکنی کرد", "summary": "به ۲.۱ میلیارد مخاطب رسید"}
        ask = lambda prompt: {"options": [{"headline_fa": "فوتبال قهرمانِ بی‌رقیبِ جهان شد"}, {"headline_fa": "کشتی جهان رکوردشکنی کرد"}]}  # noqa: E731
        self.assertEqual(C.news_lines(row, ask), ("کشتی جهان رکوردشکنی کرد", "منبع: مهر، ۵ دی"))

        def off(prompt):
            """مدلِ خاموش."""
            raise RuntimeError("offline")
        head, _sub = C.news_lines(row, off)
        self.assertTrue(row["title"].replace("۲۰۲۶", "۲۰۲۶").startswith(head) and len(head) <= C.MAX_HEAD, head)

    def test_only_a_news_order_brings_news(self):
        store = SimpleNamespace(description="برنامهٔ تمرین و بدن‌سازی")
        with mock.patch("services.research.news.latest", return_value=[{**self.ROW, "title": "کشتی جهان در سال ۲۰۲۶ از همه رشته‌ها پیشی گرفت"}, self.ROW]):
            self.assertIs(C.news_row(store, "خبرِ ورزشیِ روز، پیستِ دو")["title"], self.ROW["title"])
            self.assertIsNone(C.news_row(store, "مربی در باشگاهِ روشن"))


class DesignTests(SimpleTestCase):
    """گروهِ آزمون‌های «طرحِ پوستر» — 3 آزمون."""

    def _poster(self, **kw):
        """پوستری روی زمینهٔ خاکستری می‌سازد و تصویرش را می‌دهد."""
        d = Path(tempfile.mkdtemp())
        Image.new("RGB", (832, 1216), (120, 120, 120)).save(d / "a.png")
        with Image.open(T.add_poster_text(d / "a.png", d / "b.jpg", "پاششِ نرم و یکنواخت", "در فشارِ پایین هم کار می‌کند", **kw)) as im:
            return im.convert("RGB").copy()

    def test_the_shop_signs_its_poster(self):
        """آزمون: لوگو در گوشهٔ راستِ پایین و قابِ سایت در چپ با رنگِ برند؛ پهنای خواسته‌شده رعایت می‌شود."""
        logo = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        ImageDraw.Draw(logo).rectangle([0, 0, 199, 199], fill=(255, 0, 0, 255))
        im = self._poster(accent="#55b947", logo=logo, shop="آب‌یار", site="shop.example", phone="۰۹۱۲", min_width=1248)
        W, H = im.size
        self.assertEqual((W, H), (1248, 1824))
        m, tile = round(W * 0.065), round(W * 0.115)
        r, g, b = im.getpixel((W - m - tile // 2, H - m - tile // 2))
        self.assertTrue(r > 200 and g < 60, (r, g, b))
        r, g, b = im.getpixel((m + 16, H - m - tile // 2))
        self.assertTrue(g > 150 and g > r + 50, (r, g, b))

    def test_an_unreadable_logo_does_not_stop_the_poster(self):
        """آزمون: لوگوی خراب فقط نمی‌آید؛ بی‌امضا هم پوستر ساخته می‌شود."""
        bad = Path(tempfile.mkdtemp()) / "logo.png"
        bad.write_bytes(b"x")
        self.assertEqual(self._poster(logo=str(bad), shop="آب‌یار").size, (832, 1216))
        self.assertEqual(self._poster().size, (832, 1216))

    def test_the_brand_colour_is_readable_on_the_dark_base(self):
        """آزمون: رنگِ تیره (سرمه‌ای) هم روی زمینهٔ خودش خوانا می‌شود."""
        for accent in ("#126F85", "#0b1f3a", "#55b947", "", "#ffee00"):
            ink, tone = T.poster_tones(accent)
            self.assertGreaterEqual((T._luminance(tone) + 0.05) / (T._luminance(ink) + 0.05), 4.9, accent)


class StageTests(SimpleTestCase):
    """گروهِ آزمون‌های «سطحِ زیرِ محصول» — 2 آزمون."""


    def test_a_field_gets_a_slab_to_stand_on(self):
        """آزمون: صحنه‌ای که سطح ندارد (دشتِ غروب) تخته‌سنگ می‌گیرد و خودش پس‌زمینه می‌شود؛ میزِ چوبی دست نمی‌خورد؛ پوستر سطحِ بلندتر می‌خواهد."""
        s = PS.stage_prompt("A field of vibrant green crops fills the foreground, softly blurred. Behind it, a golden sunset", "POSTER")
        self.assertTrue(s.startswith(PS.GROUND), s)
        self.assertNotIn("fills the foreground", s)
        self.assertIn("lower 60 percent", s)
        t = PS.stage_prompt("Wooden table at a wheat field", "PRODUCT_SHOT")
        self.assertTrue(t.startswith("Wooden table"), t)
        self.assertIn("lower third", t)

    def test_the_table_is_lifted_under_the_product(self):
        """آزمون: میزی که پایین‌تر از پایهٔ محصول کشیده شده بالا می‌آید؛ صحنهٔ بی‌لبه و میزِ سرِ جایش دست نمی‌خورند."""
        im = Image.new("RGB", (832, 1216), (60, 120, 40))
        ImageDraw.Draw(im).rectangle([0, 760, 832, 1216], fill=(150, 100, 60))
        self.assertAlmostEqual(PS.surface_edge(im), 760, delta=14)
        up = PS.raise_surface(im, 669)
        self.assertEqual(up.size, im.size)
        self.assertEqual(up.getpixel((400, 640)), (150, 100, 60))
        self.assertEqual(up.getpixel((400, 1210)), (150, 100, 60))
        self.assertEqual(up.getpixel((400, 500)), (60, 120, 40))
        self.assertIs(PS.raise_surface(im, 900), im)
        plain = Image.new("RGB", (832, 1216), (60, 120, 40))
        self.assertIs(PS.raise_surface(plain, 669), plain)

    def test_the_front_edge_of_the_table_is_not_doubled(self):
        """آزمون: سنگی که لبهٔ جلویش پیداست بعد از بالا آمدن همان یک لبه را دارد (نه قرینه‌اش)، و مرزِ پشتِ سطح بی پرش است."""
        im = Image.new("RGB", (832, 1216), (60, 120, 40))
        ImageDraw.Draw(im).rectangle([0, 820, 832, 1216], fill=(200, 190, 170))
        ImageDraw.Draw(im).rectangle([0, 1120, 832, 1216], fill=(70, 70, 80))
        up = PS.raise_surface(im, 760)
        column = [up.getpixel((400, y))[0] > 135 for y in range(up.height)]
        self.assertEqual(sum(a != b for a, b in zip(column, column[1:])), 2)          # سبزه ⇒ سنگ ⇒ لبهٔ جلو، و تا پایین همان
        self.assertLess(column.index(True), 760 - 40)
        self.assertEqual(up.getpixel((400, 1215)), (70, 70, 80))
