"""آزمونِ شکلِ کالا در ویدیوی سه‌بعدی: هیچ کالایی بی‌دلیل شیشهٔ عطر نمی‌شود، عنوان روی صورتِ مجری نیست و دعوت نامِ همان برند است."""
import sys

from django.conf import settings
from django.test import SimpleTestCase

if str(settings.UP3D_ROOT) not in sys.path:
    sys.path.insert(0, str(settings.UP3D_ROOT))

from up3d import director, overlays, templates  # noqa: E402
from up3d.assets import registry  # noqa: E402
from up3d.shape import shape_for, with_shape  # noqa: E402

RISER = {"product_name": "رایزر پلیمری", "brand": "ABAone", "description": "آبپاش، اتصالات و شیرآلاتِ آبیاری برای مزرعه."}
COACH = {"product_name": "برنامهٔ ورزشی + غذایی با هوش مصنوعی", "brand": "چغر", "description": "چغر دستیارِ مربی‌هاست."}


class ShapeTests(SimpleTestCase):
    """انتخابِ شکل."""

    def setUp(self):
        """دفترِ دارایی‌ها."""
        self.reg = registry()

    def test_shape_follows_the_product(self):
        """آزمون: هر کالا شکلِ خودش."""
        cases = {
            "رایزر پلیمری": "box_package", "کفشِ دویدن": "box_package", "برنامه‌ریزِ رومیزی": "box_package",
            "عطرِ رز": "perfume_bottle", "کرمِ مرطوب‌کننده": "cream_jar", "کرم خاکی": "box_package",
            "نوشابهٔ گازدار": "can_drink", "برنامهٔ ورزشی و غذایی": "phone_showcase", "دورهٔ عکاسی": "phone_showcase",
        }
        for name, shape in cases.items():
            self.assertEqual(shape_for({"product_name": name}, self.reg), shape, name)

    def test_a_choice_or_a_real_model_wins(self):
        """آزمون: انتخابِ کاربر و مدلِ سه‌بعدیِ خودِ کالا بر حدس برتری دارد."""
        self.assertEqual(shape_for({**RISER, "product_asset": "can_drink"}, self.reg), "can_drink")
        self.assertEqual(shape_for({**RISER, "model_path": "/x/riser.glb"}, self.reg), "custom_model")

    def test_the_products_own_model_is_used(self):
        """آزمون: مدلی که برای همین کالا ساخته شده خودش پیدا می‌شود؛ تازه‌ترینش."""
        class Asset(dict):
            """داراییِ نمونه."""
            id = property(lambda self: self["id"])

        real = self.reg
        names = [("p3d_39_9", "رایزر پلیمری"), ("p3d_39_24", "رایزرِ پلیمری"), ("p3d_39_30", "شیر")]

        class Reg:
            """دفتری با سه مدلِ ساخته‌شده."""
            has, default = real.has, real.default

            @staticmethod
            def list(kind):
                """فهرستِ دارایی‌ها."""
                return [Asset(id=i, builder="file", name={"fa": n}) for i, n in names]

        self.assertEqual(shape_for(RISER, Reg), "p3d_39_24")

    def test_a_service_gets_a_phone_with_its_own_screens(self):
        """آزمون: خدمات روی گوشی، با صفحه‌های همان برند."""
        brief = with_shape(COACH, self.reg)
        self.assertEqual(brief["product_asset"], "phone_showcase")
        self.assertTrue(brief["product_params"]["screen_image"])
        self.assertNotIn("product_asset", COACH)


class SceneTests(SimpleTestCase):
    """سندِ صحنه."""

    def test_no_perfume_no_foreign_brand_no_title_on_the_face(self):
        """آزمون: همهٔ قالب‌های محصول و مجری، برای هر دو فروشگاه."""
        for brief in (RISER, COACH):
            for name in ("showcase", "quick", "testimonial", "ritual", "product_only", "turntable", "hero_reveal", "golden_hour"):
                doc = templates.build(name, brief)
                text = str(doc["products"]) + str(doc["overlays"]) + str(doc["speech"])
                self.assertNotIn("perfume", text, name)
                self.assertNotIn("آپ‌مارکت", text, name)
                title = next((o for o in doc["overlays"] if o["type"] == "title"), None)
                if doc["actors"] and title:
                    self.assertEqual(title["position"], "chest", name)

    def test_the_ai_directors_shape_is_corrected(self):
        """آزمون: مدلِ زبانی «شیشهٔ عطر» برداشته بود؛ شکلِ درست می‌نشیند و تنظیمِ عطر می‌رود."""
        reg = registry()
        doc = templates.build("showcase", {**RISER, "product_asset": "perfume_bottle"}, reg)
        doc["products"][0]["params"] = {"liquid_color": "#aa7700"}
        fixed = director._apply_brief(doc, with_shape(RISER, reg), reg)
        self.assertEqual(fixed["products"][0]["asset"], "box_package")
        self.assertNotIn("liquid_color", fixed["products"][0]["params"])
        self.assertEqual(fixed["products"][0]["params"]["brand"], "ABAone")

    def test_the_default_presenter_can_be_published(self):
        """آزمون: مجریِ پیش‌فرض آقاست (خانمِ بی‌روسری در تبلیغِ ایرانی منتشر نمی‌شود) و صدایش با او جور است."""
        doc = templates.build("showcase", RISER)
        self.assertEqual(doc["actors"][0]["character"], "presenter_m_01")
        self.assertIn("male", doc["speech"][0]["voice"])
        self.assertNotIn("female", doc["speech"][0]["voice"])

    def test_chest_title_is_below_the_face(self):
        """آزمون: نوشتهٔ «chest» در نیمهٔ پایین و بالای زیرنویس است."""
        image = overlays.render_overlay({"type": "title", "text": "رایزر پلیمری", "position": "chest"}, (360, 640))
        _left, top, _right, bottom = image.getbbox()
        self.assertGreater(top, 640 * 0.5)
        self.assertLess(bottom, 640 * 0.78)
