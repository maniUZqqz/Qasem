"""آزمونِ فیلم‌نامهٔ ویدیو: وقتی هدف «سه عادت» قول می‌دهد، جوابِ بی سه مورد پذیرفته نمی‌شود و صحنه کالای بیگانه ندارد."""
from unittest import mock

from django.test import SimpleTestCase

from services.ai.prompts import video_script as vs


def _answer(points, visual="A dumbbell set on a wooden gym floor, soft light."):
    """جوابِ نمونهٔ مدل با سه صحنه."""
    scene = {"visual_prompt": visual, "motion_prompt": "Slow push-in.", "narration": "ده دقیقه گرم کنید.",
             "transition": "CONTINUE", "state": {"objects": ["dumbbell set"], "location": "gym"}}
    return {"concept": "سه عادت", "cta": "به چغر پیام بدهید", "points": points, "scenes": [dict(scene) for _ in range(3)]}


class PointsTests(SimpleTestCase):
    """قولِ عددیِ عنوان."""

    def test_promise_is_read_from_the_objective(self):
        self.assertEqual(vs.promised_points("سه عادتِ کوچک برای تمرینِ پیوسته"), 3)
        self.assertEqual(vs.promised_points("۵ نکته برای خوابِ بهتر"), 5)
        self.assertEqual(vs.promised_points("فروش محصول"), 0)
        self.assertEqual(vs.promised_points("سه کارِ ساده که باغدار پیش از یخبندان می‌کند"), 3)
        self.assertEqual(vs.promised_points("دو کارگاه و سه کارت"), 0)

    def test_answer_without_the_points_is_rejected(self):
        ok, problems = vs.validate_video_script(_answer([]), 5, objective="سه عادتِ کوچک")
        self.assertFalse(ok)
        self.assertTrue(any("points" in p for p in problems))

    def test_answer_with_the_points_passes(self):
        ok, problems = vs.validate_video_script(_answer(["گرم کردن", "ساعتِ ثابت", "یادداشت"]), 5, objective="سه عادتِ کوچک")
        self.assertTrue(ok, problems)

    def test_no_promise_needs_no_points(self):
        ok, problems = vs.validate_video_script(_answer([]), 5, objective="فروش محصول")
        self.assertTrue(ok, problems)

    def test_the_idea_is_persian(self):
        """آزمون: ایدهٔ انگلیسی در پنلِ فارسی نمی‌آید."""
        parsed = {**_answer([]), "concept": "Introducing the sprinkler"}
        vs.validate_video_script(parsed, 5, language="fa", objective="معرفیِ آبپاش")
        self.assertEqual(parsed["concept"], "معرفیِ آبپاش")

    def test_goods_are_filmed_where_they_are_used(self):
        """آزمون: قاعدهٔ «جای واقعیِ کاربرد» برای کالا هست و برای خدمات نه."""
        class Goods:
            """کالای نمونه."""
            def __getattr__(self, name):
                return ""
        with mock.patch.object(vs, "product_context", return_value=""), mock.patch.object(vs, "brand_context", return_value=""):
            with mock.patch("services.video.scene_state.is_service", return_value=False):
                self.assertIn("REAL PLACE OF USE", vs.build_video_script_prompt(Goods(), None, 10, 5, "فروش"))
            with mock.patch("services.video.scene_state.is_service", return_value=True):
                self.assertNotIn("REAL PLACE OF USE", vs.build_video_script_prompt(Goods(), None, 10, 5, "فروش"))

    def test_foreign_goods_leave_a_real_scene(self):
        parsed = _answer([], visual="A neatly organized collection of protein powders, vitamins, and snacks displayed on a countertop. Soft light.")
        vs.validate_video_script(parsed, 5, product=type("P", (), {"name": "برنامهٔ تمرینی", "tags": [], "category": None})())
        text = parsed["scenes"][0]["visual_prompt"].lower()
        self.assertNotIn("protein", text)
        self.assertGreater(len(text.split()), 6)
