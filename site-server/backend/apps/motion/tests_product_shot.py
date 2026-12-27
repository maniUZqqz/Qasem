"""آزمونِ «عکسِ واقعیِ محصول در موشن»."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.motion import product_shot
from apps.products.models import Product, ProductAttribute, ProductImage
from apps.stores.models import Store


class ProductShotTests(TestCase):
    """پیدا کردنِ محصول از متنِ ایده و گذاشتنِ عکسش در طرح."""

    def setUp(self):
        user = get_user_model().objects.create_user("ps", "ps@example.com", "x")
        self.store = Store.objects.create(owner=user, name="اباوان", slug="ps-shop")
        self.short = Product.objects.create(store=self.store, name="آبپاش", price=0, slug="a1")
        self.gear = Product.objects.create(store=self.store, name="آبپاش گیربکسی", price=0, slug="a2")
        self.image = ProductImage.objects.create(product=self.gear, image="products/images/x.jpg", is_main=True)
        ProductAttribute.objects.create(product=self.gear, key="جنس", value="پلی‌پروپیلن")

    def test_the_fuller_name_wins(self):
        self.assertEqual(product_shot.product_in_idea(self.store, "معرفیِ آبپاش گیربکسی برای کشاورز"), self.gear)
        self.assertIsNone(product_shot.product_in_idea(self.store, "خبرِ ورزشیِ روز"))

    def test_scene_with_photo_is_added_once(self):
        scenes = [{"type": "title", "title": "معرفی"}, {"type": "cta", "title": "تماس"}]
        out = product_shot.with_product_photo(scenes, self.store, "معرفیِ آبپاش گیربکسی")
        self.assertEqual([s["type"] for s in out], ["title", "product", "cta"])
        self.assertEqual(out[1]["image"], f"pimg:{self.image.pk}")
        self.assertEqual(out[1]["features"], ["جنس: پلی‌پروپیلن"])
        self.assertEqual(product_shot.with_product_photo(out, self.store, "معرفیِ آبپاش گیربکسی"), out)

    def test_facts_are_for_the_buyer(self):
        """زیرِ عکس کدِ کالا و شمارِ سایز و نشانیِ سایت نمی‌آید؛ سایزها بازه و یکا فارسی می‌شود (موشنِ ۹۱ اباوان)."""
        for key, value in [("گروه کالا", "آبپاش"), ("تعداد سایز", "۱"), ("نمونه کد کالا", "3552000-83532-0001"), ("نشانی در سایت", "https://abaone.net/x"),
                           ("سایز لوله (mm)", "63، 75، 90، 110"), ("سایز (in)", "21/2، 1 1/2"), ("گرید", "PE100، PE80")]:
            ProductAttribute.objects.create(product=self.gear, key=key, value=value)
        facts = product_shot.product_facts(self.gear, limit=6)
        self.assertEqual(facts[0], "جنس: پلی‌پروپیلن")
        self.assertIn("سایز لوله: ۶۳ تا ۱۱۰ میلی‌متر", facts)
        self.assertIn("سایز: ۱ ۱/۲ و ۲ ۱/۲ اینچ", facts)
        self.assertIn("گرید: PE100 و PE80", facts)
        self.assertEqual(len(facts), 4)
        self.assertIn("سایز لوله: ۶۳ تا ۱۱۰", product_shot.facts_line(self.gear))
        self.assertEqual(product_shot.facts_line(None), "")

    def test_half_space_in_the_name_is_a_space(self):
        """«لی‌فلت» در ایده همان «لی فلت» در نامِ کالاست؛ وگرنه عکسِ کالای دیگری می‌آمد (موشنِ ۹۹ اباوان)."""
        valve = Product.objects.create(store=self.store, name="شیر انشعاب لی فلت", price=0, slug="v1")
        plain = Product.objects.create(store=self.store, name="شیر انشعاب", price=0, slug="v2")
        for p in (valve, plain):
            ProductImage.objects.create(product=p, image="products/images/v.jpg", is_main=True)
        self.assertEqual(product_shot.product_in_idea(self.store, "شیرِ انشعابِ لی‌فلت برای نوارِ تیپ"), valve)

    def test_two_mixed_units_are_not_shown(self):
        """فهرستی که اینچ و میلی‌متر در آن قاطی است روی فیلم نمی‌آید («سر اول: ۱/۲ تا ۲۰» را کسی نمی‌فهمد)."""
        self.assertEqual(product_shot.short_fact("سر اول", "12، 1/2، 3/4، 16"), "")
        self.assertEqual(product_shot.short_fact("سر اول (in)", "1/2، 3/4"), "سر اول: ۱/۲ و ۳/۴ اینچ")

    def test_the_name_of_the_attribute_is_not_said_twice(self):
        """«نازل: دو نازل برنجی» روی پوستر تکراری خوانده می‌شد؛ مقداری که نامِ ویژگی را دارد تنها می‌آید."""
        self.assertEqual(product_shot.short_fact("نازل", "دو نازل برنجی"), "دو نازل برنجی")
        self.assertEqual(product_shot.short_fact("جنس نازل", "برنج"), "جنس نازل: برنج")
        self.assertEqual(product_shot.short_fact("سایز نازل", "دو نازل برنجی"), "سایز نازل: دو نازل برنجی")

    def test_brand_name_is_persian(self):
        """نامِ روی فیلم نامِ فارسیِ فروشگاه است؛ فروشگاهِ بی‌نامِ فارسی همان نامِ ثبت‌شده."""
        from apps.motion import ai

        self.assertEqual(ai._brand_name(self.store), "اباوان")

    def test_no_photo_leaves_the_plan_alone(self):
        scenes = [{"type": "title", "title": "معرفی"}]
        self.assertEqual(product_shot.with_product_photo(scenes, self.store, "آبپاش"), scenes)
