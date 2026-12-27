"""آزمونِ «حرفِ راست در موشن» (`apps.motion.honest`)."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.motion import honest
from apps.products.models import Product, ProductAttribute
from apps.stores.models import Store


class HonestTests(TestCase):
    """ادعای بی‌پشتوانه و سایزِ ناخوانا روی فیلم نمی‌آید."""

    def setUp(self):
        user = get_user_model().objects.create_user("ho", "ho@example.com", "x")
        self.store = Store.objects.create(owner=user, name="اباوان", slug="ho-shop")
        self.valve = Product.objects.create(store=self.store, name="شیر انشعاب لی فلت", price=0, slug="h1", short_description="برای نوارِ تیپ، ۵۱ سایز")
        ProductAttribute.objects.create(product=self.valve, key="سر اول", value="12، 1/2، 3/4، 16، 20")
        ProductAttribute.objects.create(product=self.valve, key="جنس", value="پلی‌پروپیلن")
        self.facts = ["جنس: پلی‌پروپیلن", "مدل: BBL و RB"]

    def run_clean(self, scenes, idea="معرفیِ شیر انشعاب"):
        return honest.clean(scenes, honest.known_text(self.store, self.valve, idea), product=self.valve, facts=self.facts)

    def test_invented_cards_become_real_facts(self):
        """موشنِ ۹۹: «جنسِ باکیفیت» و «نصبِ آسان و اتصالِ محکم» می‌رود و مشخصهٔ واقعی می‌آید."""
        out = self.run_clean([{"type": "title", "title": "شیر انشعاب", "subtitle": "راهی مطمئن برای آبیاری"},
                              {"type": "feature_cards", "title": "چرا این شیر؟", "cards": [
                                  {"title": "تنوع سایز", "text": "۵۱ سایز"}, {"title": "جنس باکیفیت", "text": "پلی‌پروپیلن"},
                                  {"icon": "handshake", "title": "ساده", "text": "نصب آسان و اتصال محکم"}]},
                              {"type": "cta", "title": "برای سفارش", "button": "تماس با ما"}])
        self.assertNotIn("subtitle", out[0])
        self.assertEqual([c["title"] for c in out[1]["cards"]], ["تنوع سایز", "جنس", "مدل"])
        self.assertEqual(out[2]["button"], "تماس با ما")

    def test_unreadable_sizes_and_codes_go(self):
        """سایزِ دو یکایی و کدِ کالا فهرست نمی‌شود؛ فهرستی که چیزی از آن نماند صحنه‌اش هم می‌رود."""
        out = self.run_clean([{"type": "title", "title": "شیر"}, {"type": "product", "name": "شیر", "features": ["سر اول: ۱۲ تا ۲۰", "کد: 097411196401-1612"]},
                              {"type": "checklist", "title": "مشخصات", "items": ["سر اول: 12 تا 20", "جنس: پلی‌پروپیلن"]}, {"type": "cta", "title": "تماس"}])
        self.assertEqual([s["type"] for s in out], ["title", "product", "cta"])
        self.assertEqual(out[1]["features"], self.facts)

    def test_words_of_the_user_are_free(self):
        """ادعایی که خودِ کاربر در ایده نوشته می‌ماند."""
        scene = {"type": "checklist", "items": ["ارسال رایگان", "جنس: پلی‌پروپیلن"]}
        rest = [{"type": "title", "title": "شیر"}, {"type": "cta", "title": "تماس"}]
        self.assertEqual(self.run_clean([scene, *rest], "ارسال رایگان تا جمعه")[0]["items"], scene["items"])
        self.assertNotIn("ارسال رایگان", self.run_clean([scene, *rest])[0].get("items", []))

    def test_nothing_left_keeps_the_plan(self):
        """اگر همه چیز حذف شود، طرحِ خالی ساخته نمی‌شود."""
        scenes = [{"type": "kinetic_title", "text": "بهترین کیفیت"}, {"type": "kinetic_title", "text": "نصب آسان"}]
        self.assertEqual(self.run_clean(scenes), scenes)

    def test_mixed_units(self):
        self.assertTrue(honest.mixed_units("سر اول: 1/2 تا 20"))
        self.assertFalse(honest.mixed_units("سایز: ۱/۲ تا ۲ اینچ"))
        self.assertFalse(honest.mixed_units("۱۶ و ۲۰ میلی‌متر"))
