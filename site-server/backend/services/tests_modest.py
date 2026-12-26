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

    def test_woman_gets_a_headscarf(self):
        self.assertIn("headscarf", modest.modest_people("A woman holding a bag in a street"))

    def test_product_only_picture_is_untouched(self):
        text = "A sprinkler on a wooden table, no people, no text"
        self.assertEqual(modest.modest_people(text), text)
