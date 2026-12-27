"""آزمونِ اصلاحِ غلطِ یک‌حرفیِ مدل (apps.common.spelling)."""
from django.test import SimpleTestCase

from apps.common import fatext, spelling


class SpellingTests(SimpleTestCase):
    """واژهٔ خراب درست می‌شود و واژهٔ درست دست نمی‌خورد."""

    def test_a_wrong_letter_inside_a_familiar_word_is_fixed(self):
        self.assertEqual(spelling.fix("بهره‌وریِ محصولات کشاورفی شما"), "بهره‌وریِ محصولات کشاورزی شما")
        self.assertEqual(fatext.half_spaces("محصولات کشاورفی"), "محصولات کشاورزی")

    def test_real_words_stay(self):
        for text in ("فرودگاه مهرآباد", "انتصاب مدیر", "نمایشگاه کشاورزی", "برای کشاورزها", "دانشگاه و فروشگاه", "تمرین‌های پیوسته", "می‌کنند و می‌کشند"):
            self.assertEqual(spelling.fix(text), text)

    def test_the_products_own_words_count_too(self):
        self.assertEqual(spelling.fix("آبپاشِ گیرتکسی", "آبپاش گیربکسی سودو"), "آبپاشِ گیربکسی")
        self.assertEqual(spelling.fix("آبپاشِ گیرتکسی"), "آبپاشِ گیرتکسی")

    def test_a_detached_ei_gets_its_half_space(self):
        """«آبپاش ضربه ای» روی پوسترِ عکاسیِ اباوان؛ «ای کاش» و «ای دوست» ندا است."""
        self.assertEqual(fatext.half_spaces("آبپاش ضربه ای تمام دور"), "آبپاش ضربه‌ای تمام دور")
        self.assertEqual(fatext.half_spaces("آبیاری قطره ای"), "آبیاری قطره‌ای")
        for text in ("دلم گرفته ای دوست", "به خانه ای کاش برسم"):
            self.assertEqual(fatext.half_spaces(text), text)
