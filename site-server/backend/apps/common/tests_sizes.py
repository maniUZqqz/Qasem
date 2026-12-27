"""آزمونِ «اندازهٔ راست در تبلیغ» (`apps.common.sizes`) و جاهایی که از آن استفاده می‌کنند."""
from django.test import SimpleTestCase

from apps.common import sizes
from apps.common.fatext import normalize

GEAR = normalize("آبپاش گیربکسی ورودی این آبپاش ۱ ۱/۲ اینچ است جدولِ سایز: • 1 1/2 in · CUDU23 — 3552000-83532-0001 سایز (in) 1 1/2 وزن (کیلوگرم) 2.071")
PIPE = normalize("لولهٔ لی‌فلت سایز (in) 21/2، 1 1/2 سایز لوله (mm) 63، 75، 90، 110 فشار ۴ اتمسفر")
COACH = normalize("توسعهٔ فردی و بدن‌سازی؛ برنامهٔ تمرین و عادتِ روزانه")


class SizeTests(SimpleTestCase):
    """سنجش و کامل‌کردنِ اندازه‌ها."""

    def test_a_half_inch_is_not_one_and_a_half(self):
        """پوسترِ ۱۵ اباوان: «ورودی ۱/۲ اینچ» برای آبپاشِ ۱ ۱/۲ اینچ."""
        self.assertEqual(sizes.wrong_size("ورودی ۱/۲ اینچ", GEAR), "1/2")
        self.assertEqual(sizes.true_sizes("ورودی ۱/۲ اینچ", GEAR), "ورودی ۱ ۱/۲ اینچ")
        self.assertEqual(sizes.true_sizes("ورودی 1/2 اینچی", GEAR), "ورودی 1 1/2 اینچی")
        for right in ("ورودی ۱ ۱/۲ اینچ", "ورودی ۱.۵ اینچ", "آبپاش CUDU23 با ورودی 1 1/2 in"):
            self.assertEqual(sizes.wrong_size(right, GEAR), "", right)
            self.assertEqual(sizes.true_sizes(right, GEAR), right)

    def test_the_table_of_the_site_and_ambiguous_fractions(self):
        """«21/2»ِ جدول یعنی ۲ ۱/۲؛ وقتی دو سایزِ نیم‌دار هست حدس زده نمی‌شود و اندازهٔ غلط فقط گفته می‌شود."""
        self.assertEqual(sizes.wrong_size("سایز ۲ ۱/۲ اینچ و ۱۱۰ میلی‌متر، فشار ۴ اتمسفر", PIPE), "")
        self.assertEqual(sizes.true_sizes("سایز ۱/۲ اینچ", PIPE), "سایز ۱/۲ اینچ")
        self.assertEqual(sizes.wrong_size("سایز ۱/۲ اینچ", PIPE), "1/2")
        self.assertEqual(sizes.wrong_size("لولهٔ ۵۰ میلی‌متر", PIPE), "50")
        self.assertEqual(sizes.wrong_size("فشار ۶ اتمسفر", PIPE), "6")

    def test_training_advice_and_dates_are_left_alone(self):
        """عددِ توصیه و تاریخ اندازهٔ کالا نیست؛ درصدِ نتیجهٔ ساختگی هست."""
        for fine in ("پاها را ۲۰ سانتی‌متر باز کنید", "با ۷۰ درصد توان تمرین کنید", "روزی ۱۰ دقیقه", "تاریخ ۱۴۰۵/۱۰/۰۶", "پشتیبانی ۲۴/۷"):
            self.assertEqual(sizes.wrong_size(fine, COACH), "", fine)
        self.assertEqual(sizes.wrong_size("۳۰ درصد افزایش قدرت", COACH), "30 درصد")
        self.assertEqual(sizes.wrong_size("تا ۴۰٪ صرفه‌جویی در آب", PIPE), "40%")
        self.assertEqual(sizes.wrong_size("سال ۱۴۰۵/۱۰/۰۶ با ۲۴/۷", GEAR), "")

    def test_a_few_seconds_becomes_the_time_the_product_gives(self):
        """تبلیغِ عکاسیِ چغر: «در عرض چند ثانیه» وقتی شرحِ کالا «در کمتر از یک دقیقه» می‌گوید؛ نکتهٔ ورزشی و کالای بی‌زمان دست نمی‌خورد."""
        known = "چغر پیش نویس کامل برنامه را در کمتر از یک دقیقه می نویسد"
        self.assertEqual(sizes.true_sizes("برنامه‌ات رو در عرض چند ثانیه دریافت کن!", known), "برنامه‌ات رو در کمتر از یک دقیقه دریافت کن!")
        self.assertEqual(sizes.true_time("ظرف چند لحظه آماده است", known), "در کمتر از یک دقیقه آماده است")
        for text, facts in (("در چند ثانیه آماده است", "برنامه در چند ثانیه آماده می شود"), ("در عرض چند ثانیه", "آبپاش ضربه ای"), ("چند ثانیه نفس بکشید", known)):
            self.assertEqual(sizes.true_time(text, facts), text)

    def test_poster_caption_and_motion_use_it(self):
        """یک سنجه برای همه: تیترِ پوستر، کپشن، موشن."""
        from apps.content import caption_rules, poster_copy

        self.assertEqual(poster_copy.unsupported("ورودی ۱/۲ اینچ", GEAR), "1/2")
        self.assertEqual(caption_rules.claim_problem("ورودی ۱/۲ اینچ دارد", GEAR), "1/2")
        self.assertEqual(caption_rules.without_claims("چرخشِ نرم دارد. ورودی ۱/۲ اینچ دارد.", GEAR), "چرخشِ نرم دارد.")
        self.assertEqual(caption_rules.claim_problem("ورودی ۱ ۱/۲ اینچ دارد", GEAR), "")
