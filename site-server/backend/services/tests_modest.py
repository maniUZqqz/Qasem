"""آزمونِ پوششِ آدم‌ها در پرامپتِ تصویر و ویدیو."""
from unittest import mock

from django.test import SimpleTestCase

from services.ai import modest, modest_check


class ModestTests(SimpleTestCase):
    """آدم ⇒ پوششِ مناسب؛ بی‌آدم ⇒ بی‌تغییر."""

    def test_athlete_gets_clothes_and_loses_bare_words(self):
        out = modest.modest_people("A powerful shirtless male weightlifter in a gym, cinematic light.")
        self.assertNotIn("shirtless", out)
        self.assertIn("fully clothed", out)
        self.assertEqual(modest.modest_people(out), out)

    def test_a_described_body_does_not_undress_the_athlete(self):
        """آزمون: وصفِ عضله و عرقِ روی پوست می‌رود و لباس درست کنارِ خودِ ورزشکار گفته می‌شود (پوسترِ ۳۴ چغر بی‌پیراهن شد)."""
        out = modest.modest_people("A muscular Iranian male athlete, torso and arms visible, lifting a barbell. Side light, highlighting his physique and the "
                                   "metallic sheen of the weights. Sharp, defined muscles, sweat glistening on his skin. No people in the back.")
        self.assertTrue(out.startswith("A muscular Iranian male athlete wearing a sports t-shirt and long training trousers, lifting a barbell"), out)
        for word in ("torso", "physique", "defined muscles", "his skin"):
            self.assertNotIn(word, out)
        self.assertIn("metallic sheen", out)

    def test_a_trainer_in_a_rebuilt_clip_is_dressed(self):
        """«male fitness instructor … full workout attire» مربی را با رکابی و شلوارک ساخت (بازسازیِ تکه، ۱۰/۰۵): لباس کنارِ خودِ آدم گفته می‌شود."""
        out = modest.modest_people("A male fitness instructor, in full workout attire, smoothly lifts a dumbbell from the floor.")
        self.assertIn("A male fitness instructor wearing a sports t-shirt and long training trousers,", out)
        self.assertIn("fully clothed", out)

    def test_a_dressed_person_keeps_his_own_clothes(self):
        """آزمون: لباسی که خودِ پرامپت گفته دو بار گفته نمی‌شود."""
        out = modest.modest_people("A farmer in a blue shirt beside a pump")
        self.assertTrue(out.startswith("A farmer in a blue shirt beside a pump"), out)

    def test_tight_clothes_become_loose(self):
        """«a woman in a t-shirt and leggings» و «a headscarf and loose clothing» در یک پرامپت تناقض بود (سناریوی ۱۷ چغر، ۱۰/۰۵)."""
        out = modest.modest_people("A woman in a t-shirt and leggings stretching beside a window.")
        self.assertIn("A woman in a loose long-sleeved top and baggy wide-leg sweatpants stretching", out)
        self.assertTrue(out.endswith("covers the hips and baggy wide-leg sweatpants, fully clothed, modest."), out)
        self.assertTrue(modest.modest_people("A woman at a desk").endswith("and loose long-sleeved clothing, fully clothed, modest."))
        self.assertIn("a t-shirt and loose training trousers", modest.modest_people("A man in a tank top and shorts runs"))

    def test_training_trousers_of_a_woman_are_named_baggy(self):
        """«black training trousers» را مدلِ تصویر لگِ چسبان کشید (عکسِ ۵۰ چغر)؛ شلوارِ مرد و شلوارِ فروشی دست نمی‌خورد."""
        out = modest.modest_people("A female athlete wearing a dark grey t-shirt and black training trousers, performing a lunge in a gym")
        self.assertIn("a dark grey loose long-sleeved top and baggy wide-leg black sweatpants", out)
        self.assertEqual(out.count("baggy wide-leg"), 2)
        self.assertIn("black training trousers", modest.modest_people("A male athlete in a t-shirt and black training trousers"))
        self.assertIn("black training trousers", modest.modest_people("A woman in black training trousers", loosen=False))

    def test_clothes_for_sale_stay_what_they_are(self):
        """آزمون: وقتی لباس خودش کالاست، تی‌شرت همان تی‌شرت می‌ماند."""
        self.assertIn("a white t-shirt", modest.modest_people("A woman in a white t-shirt", loosen=False))

    def test_a_dressed_woman_is_not_dressed_twice(self):
        """آزمون: خانمِ پوشیده همان لباس را دارد؛ «athletic wear»ِ بی‌نام به نامِ لباسِ گشاد عوض می‌شود."""
        out = modest.modest_people("A female coach in a headscarf and loose-fitting athletic wear beside a treadmill in a gym")
        self.assertTrue(out.startswith("A female coach in a headscarf and a long loose tunic with baggy wide-leg sweatpants beside a treadmill"), out)

    def test_sportswear_at_the_end_of_the_prompt_does_not_bare_the_belly(self):
        """پوسترِ ۵۲ چغر: «torso and legs visible … Athletic wear, headscarf» نیم‌تنه و شکمِ برهنه ساخت."""
        out = modest.modest_people("A determined Iranian woman running on a track, torso and legs visible, dawn light. Athletic wear, modest clothing, headscarf.")
        self.assertTrue(out.startswith("A determined Iranian woman wearing a headscarf, a long loose long-sleeved tunic that covers the hips"), out)
        self.assertNotIn("visible", out)
        self.assertNotIn("Athletic wear", out)

    def test_man_and_woman_each_have_their_own_clothes(self):
        out = modest.modest_people("A man and a woman in shirts at a desk")
        self.assertIn("the woman is wearing a headscarf", out)
        self.assertIn("everyone is fully clothed", out)

    def test_woman_gets_a_headscarf(self):
        self.assertIn("headscarf", modest.modest_people("A woman holding a bag in a street"))

    def test_a_model_number_and_a_threaded_fitting_are_not_people(self):
        """آزمون: «model CUDU23» و «male/female thread» آدم نیستند (عکسِ ۵۵ اباوان)؛ «a model in a park» هست."""
        for text in ("A gear-drive sprinkler, model CUDU23, 1 1/2 inch, on a concrete surface", "A brass valve with a female threaded outlet and a male thread",
                     "A male to female adapter on a workbench", "A 3D model of a pump", "A couple of pipe fittings, man-made stone"):
            self.assertEqual(modest.modest_people(text), text)
        self.assertIn("fully clothed", modest.modest_people("A model in a park"))
        both = modest.modest_people("A farmer holding a valve with a female threaded end")
        self.assertNotIn("headscarf", both)

    def test_product_only_picture_is_untouched(self):
        text = "A sprinkler on a wooden table, no people, no text"
        self.assertEqual(modest.modest_people(text), text)


class ModestCheckTests(SimpleTestCase):
    """وارسیِ خودِ عکسِ ساخته‌شده و ساختِ دوباره."""

    WOMAN = "A woman running on a track"

    def person(self, **kw):
        """یک آدمِ جوابِ مدلِ بینایی. ورودی: فیلدهای متفاوت؛ خروجی: دیکشنری."""
        return {"who": "woman", "hair_covered": True, "shirt": True, "tight": False, "bare": ["face", "hands"], **kw}

    def test_problems_are_told_in_persian(self):
        """آزمون: شکمِ پیدا و لباسِ تنگ ایراد است؛ دست و مچِ پا و مردِ تی‌شرت‌پوش نه."""
        self.assertEqual(modest_check.problems({"people": [self.person(bare=["belly", "ankles"], tight=True)]}), ["شکمِ خانم پیداست", "لباسِ خانم تنگ است"])
        self.assertEqual(modest_check.problems({"people": [self.person(), self.person(who="man", hair_covered=False, bare=["forearms", "back"])]}), [])
        self.assertEqual(modest_check.problems({"people": [self.person(who="man", shirt=False)]}), ["آقا پیراهن ندارد"])
        self.assertEqual(modest_check.problems({"people": ["?"]}), [])

    def test_a_bad_picture_is_made_once_more_with_a_firmer_prompt(self):
        """آزمون: عکسِ نامناسب یک بار دیگر با لباسِ نام‌برده ساخته و عکسِ خوب برداشته می‌شود."""
        asked, answers = [], iter([["شکمِ خانم پیداست"], []])

        def shoot(prompt, n):
            asked.append(prompt)
            return f"p{n}.png"

        got = modest_check.covered_image(shoot, None, self.WOMAN, check_with=lambda *a, **k: next(answers))
        self.assertEqual(got, ("p1.png", [], 2))
        self.assertEqual(asked[0], self.WOMAN)
        self.assertIn("knee-length coat", asked[1])

    def test_the_better_of_two_is_kept_and_no_answer_keeps_the_picture(self):
        """آزمون: دومی بدتر بود ⇒ اولی می‌ماند و ایرادش گفته می‌شود؛ وارسی نشد ⇒ همان عکسِ اول."""
        answers = iter([["الف"], ["الف", "ب"]])
        self.assertEqual(modest_check.covered_image(lambda p, n: n, None, self.WOMAN, check_with=lambda *a, **k: next(answers)), (0, ["الف"], 2))
        self.assertEqual(modest_check.covered_image(lambda p, n: n, None, self.WOMAN, check_with=lambda *a, **k: None), (0, [], 1))

    def test_a_picture_without_people_is_never_asked(self):
        """آزمون: عکسِ بی‌آدم پرسشی از مدل نمی‌سازد؛ خرابیِ مدل هم کار را نمی‌اندازد."""
        ask = mock.Mock(side_effect=RuntimeError("off"))
        self.assertEqual(modest_check.check(None, "x.png", prompt_en="A sprinkler, no people", ask=ask), [])
        ask.assert_not_called()
        self.assertIsNone(modest_check.check(None, "missing.png", prompt_en=self.WOMAN, ask=ask))

    def test_clothes_for_sale_may_be_fitted(self):
        """آزمون: وقتی لباس خودِ کالاست تنگی ایراد نیست و در بارِ دوم لباسِ دیگری نام برده نمی‌شود."""
        self.assertNotIn("coat", modest.stricter(self.WOMAN, loosen=False))
        self.assertIn("t-shirt", modest.stricter("A man lifting a barbell"))
