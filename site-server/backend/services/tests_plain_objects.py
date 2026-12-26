"""آزمونِ `plain_objects`: در تصویری که از روی متن ساخته می‌شود هیچ نامی روی وسایل چاپ نشود."""
from django.test import SimpleTestCase

from services.ai.prompts.image_studio import PLAIN, plain_objects


class PlainObjectsTests(SimpleTestCase):
    """گروهِ آزمون‌های «وسایلِ بی‌نوشته» — 4 آزمون."""

    def test_the_brand_name_leaves_the_prompt(self):
        """آزمون: نامِ فروشگاه داخلِ گیومه برداشته می‌شود و جمله سالم می‌ماند (پرامپتِ واقعیِ چغر)."""
        out = plain_objects("A product photo showcasing a 'Cheghor' training program notebook, a dumbbell, and a water bottle resting on a wooden bench.")
        self.assertNotIn("Cheghor", out)
        self.assertIn("showcasing a training program notebook, a dumbbell", out)
        self.assertTrue(out.endswith(PLAIN))
        self.assertNotIn("چغر", plain_objects("shot of the 'چغر' AI workout program on a table"))

    def test_an_apostrophe_is_not_a_quote(self):
        """آزمون: آپاستروفِ مالکیت چیزی را حذف نمی‌کند."""
        out = plain_objects("the coach's hands near the athlete's shoulder, soft light")
        self.assertIn("the coach's hands near the athlete's shoulder, soft light", out)

    def test_orders_inside_quotes_stay(self):
        """آزمون: «no text» دستور است و می‌ماند."""
        self.assertIn("no text, no letters", plain_objects("a bottle, 'no text, no letters'"))

    def test_labels_and_logos_are_not_asked_for(self):
        """آزمون: «labeled X» و «with the logo» نمی‌ماند؛ بارِ دوم چیزی اضافه نمی‌شود."""
        out = plain_objects('a jar labeled "Golden Honey" with the shop logo on a table')
        self.assertNotIn("Honey", out)
        self.assertNotIn("shop logo", out)
        self.assertEqual(plain_objects(out), out)
