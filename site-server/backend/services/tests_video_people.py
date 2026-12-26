"""آزمونِ ویدیوی خدمات: آدمِ واقعی به‌جای کاغذ و نشان، و گفتارِ بی‌ادعا (`services.ai.prompts.video_script`، `services.video.scene_state`)."""
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from services.ai.prompts import video_script
from services.video import scene_state

GOODS = SimpleNamespace(name="آبپاش گیربکسی", short_description="", description="پاششِ یکنواخت", tags=[], category=None)
SERVICE = SimpleNamespace(name="توسعهٔ فردی و بدن‌سازی", short_description="", description="برنامهٔ تمرین", tags=[], category=None)


def _service(product):
    """قاعدهٔ خدمات در آزمون: فقط SERVICE."""
    return product is SERVICE


def _script(**scene):
    """جوابِ ساختگیِ مدل با یک صحنه."""
    return {"concept": "نظمِ تمرین را تضمین می‌کند", "cta": "همین امروز شروع کنید", "scenes": [
        {"visual_prompt": "x", "motion_prompt": "Slow push-in", "narration": "پاششِ یکنواخت را تضمین می‌کند.", "transition": "CONTINUE", **scene}]}


@mock.patch("apps.shoot.plan.is_service", _service)
class ServicePeopleTests(SimpleTestCase):
    """خدمات: آدم در قاب، هر صحنه جایی دیگر."""

    def test_people_stay_in_a_service_scene_and_leave_a_goods_scene(self):
        visual = "A man in a t-shirt tying his running shoes on a quiet street at dawn, warm light, sharp footage"
        for product, stays in ((SERVICE, True), (GOODS, False)):
            data = _script(visual_prompt=visual, people=True)
            ok, _ = video_script.validate_video_script(data, 5, product)
            self.assertTrue(ok)
            self.assertEqual("man" in data["scenes"][0]["visual_prompt"].split(), stays, product.name)

    def test_paper_and_brand_marks_leave_the_picture(self):
        data = _script(visual_prompt="Close-up of a neatly stacked pile of printed workout plans and nutritional guides, branded with the Chegar logo. "
                                     "The guides are on a clean wooden table in a bright office. No text, no letters, no logos.")
        video_script.validate_video_script(data, 5, SERVICE)
        visual = data["scenes"][0]["visual_prompt"]
        for word in ("Chegar", "workout plans", "nutritional guides"):
            self.assertNotIn(word, visual)
        self.assertIn("documentary style", visual)              # چیزی برای دیدن مانده: آدمِ مشغول، نه میزِ خالی
        self.assertEqual(scene_state.without_brand_mark("a mug with the shop logo, warm light, no logos"), "a mug, warm light, no logos")

    def test_a_print_shop_may_show_its_brochures(self):
        shop = SimpleNamespace(name="چاپ بروشور", short_description="", description="", tags=[], category=None)
        self.assertFalse(scene_state.shows_screen("A stack of glossy brochures on a table", shop))
        self.assertTrue(scene_state.shows_screen("A stack of glossy brochures on a table", GOODS))

    def test_every_service_scene_is_its_own_shot(self):
        data = _script(visual_prompt="A coach standing beside an athlete who does a slow squat in a small gym")
        data["scenes"].append(dict(data["scenes"][0], visual_prompt="A woman in a headscarf stretching beside a sunny window at home"))
        video_script.validate_video_script(data, 5, SERVICE)
        self.assertEqual([s["transition"] for s in data["scenes"]], ["NEW_SCENE", "NEW_SCENE"])

    def test_no_guarantee_without_a_warranty_in_the_data(self):
        data = _script(visual_prompt="A sprinkler in a wheat field at noon, water arcs in the sun")
        video_script.validate_video_script(data, 5, GOODS)
        self.assertEqual(data["scenes"][0]["narration"], "پاششِ یکنواخت را فراهم می‌کند.")
        self.assertNotIn("تضمین", data["concept"])
        sure = SimpleNamespace(**{**vars(GOODS), "description": "ضمانتِ دو ساله"})
        data = _script(visual_prompt="A sprinkler in a wheat field at noon, water arcs in the sun")
        video_script.validate_video_script(data, 5, sure)
        self.assertIn("تضمین می‌کند", data["scenes"][0]["narration"])

    def test_the_prompt_asks_for_people_only_for_a_service(self):
        with mock.patch.object(video_script, "product_context", return_value=""), mock.patch.object(video_script, "brand_context", return_value=""):
            store = SimpleNamespace()
            service = video_script.build_video_script_prompt(SERVICE_WITH(store), None, 10, 5, "عادتِ تمرین", aspect="9:16")
            goods = video_script.build_video_script_prompt(SimpleNamespace(**vars(GOODS), store=store), None, 10, 5, "فروش")
        self.assertIn("THIS IS A SERVICE", service)
        self.assertNotIn("PRODUCT ONLY, NO PEOPLE", service)
        self.assertNotIn("LAST FRAME", service)
        self.assertIn("PRODUCT ONLY, NO PEOPLE", goods)
        self.assertIn("LAST FRAME", goods)


def SERVICE_WITH(store):
    """همان محصولِ خدماتی با فروشگاه (شیء باید همان بماند تا قاعدهٔ آزمون بشناسدش)."""
    SERVICE.store = store
    return SERVICE


class MachinePartTests(SimpleTestCase):
    """بازوی آبپاش بازوی آدم نیست."""

    def test_a_sprinkler_arm_is_not_a_person(self):
        """سناریوی ۱۹ اباوان: با «arm» جملهٔ خودِ آبپاش بریده شد و «spraying water» بی‌فاعل ماند."""
        text = "In the center of the frame, the sprinkler arm rotates smoothly, spraying water evenly across the wheat"
        self.assertFalse(scene_state.mentions_people(text))
        self.assertEqual(scene_state.without_people_text(text), text)
        self.assertFalse(scene_state.mentions_people("a row of palm trees behind the pump"))
        for human in ("an arm reaches for the valve", "her arm beside the pump", "a hand turns the handle"):
            self.assertTrue(scene_state.mentions_people(human), human)
