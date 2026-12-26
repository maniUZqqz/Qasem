"""آزمونِ پوششِ آدم‌ها در پرامپتِ تصویر و ویدیو."""
from django.test import SimpleTestCase

from services.ai import modest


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

    def test_woman_gets_a_headscarf(self):
        self.assertIn("headscarf", modest.modest_people("A woman holding a bag in a street"))

    def test_product_only_picture_is_untouched(self):
        text = "A sprinkler on a wooden table, no people, no text"
        self.assertEqual(modest.modest_people(text), text)
