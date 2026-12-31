"""گوینده‌ای که سفارش خواسته (`services.ai.prompts.on_camera`): سناریوهای ۶۰ (چغر) و ۶۱ (اباوان)، ۱۴۰۵/۱۰/۱۰."""
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from services.ai.prompts import moves, on_camera, video_script
from services.video import framing, presenter_look, scene_state

NECK = "یک حرکتِ کششیِ ساده برای گردن و شانه، برای کارمندی که پشتِ میز می‌نشیند؛ در پایان همان مربی رو به دوربین دعوت می‌کند"
FARM = "باغداری که با این آب‌پاش باغش را یکنواخت آبیاری می‌کند؛ در پایان همان باغدار رو به دوربین می‌گوید برای قیمت تماس بگیرید"


def _scene(visual, narration="", **state):
    return {"duration": 5, "visual_prompt": visual, "motion_prompt": "slow push-in", "narration": narration, "transition": "CONTINUE", "state": state, "sound": {}}


def _kind(service):
    """محصولِ آزمایشی: خدمات یا کالای ناپوشیدنی."""
    return mock.patch.object(scene_state, "people_fit", return_value=service)


class SeatsTests(SimpleTestCase):
    def test_the_order_says_where_the_speaker_sits(self):
        for text, seats in ((NECK, {2}), (FARM, {2}), ("در ابتدا آشپز رو به دوربین سلام می‌کند", {0}), ("مجری رو به دوربین کالا را معرفی می‌کند", {0, 2}),
                            ("کسی رو به دوربین حرف نزند", set()), ("معرفیِ آبپاش برای کشاورزان", set()), ("The coach talks to the camera at the end", {2})):
            self.assertEqual(presenter_look.seats(text, 3), seats, text)

    def test_the_audience_is_not_somebody_in_the_film(self):
        self.assertTrue(presenter_look.names_someone(FARM))
        for text in ("معرفیِ آبپاش برای کشاورزان", "آبپاش برای کشاورزی که وقت ندارد", "فروشِ ویژهٔ یلدا", ""):
            self.assertFalse(presenter_look.names_someone(text), text)

    def test_a_named_person_in_a_product_film_says_the_last_scene(self):
        product = SimpleNamespace()
        with _kind(False):
            self.assertEqual(on_camera.wanted("باغداری که باغش را با این آب‌پاش آبیاری می‌کند", product, 3), {2})
            self.assertEqual(on_camera.wanted("معرفیِ آبپاش", product, 3), set())
        with _kind(True):                                                          # در فیلمِ خدمات آدم‌ها خودشان در صحنه‌اند
            self.assertEqual(on_camera.wanted("مربی‌ای که تمرین می‌دهد", product, 3), set())


class MarkTests(SimpleTestCase):
    def test_the_farmer_comes_back_and_says_what_the_order_says(self):
        scenes = [_scene("Close-up of the sprinkler on a stone ledge.", "چرخشِ نرم دارد.", location="crop field", lighting="morning light") for _ in range(2)]
        scenes.append(_scene("looking directly at the camera. The sprinkler is visible in the background.", "هزینه را کاهش دهید. تماس بگیرید.", objects=["sprinkler"], location="crop field"))
        with _kind(False):
            self.assertEqual([r["scene"] for r in on_camera.mark(scenes, FARM, SimpleNamespace())], [3])
        last = scenes[-1]
        self.assertTrue(last["speaker_on_camera"])
        self.assertEqual((last["transition"], last["narration"]), ("NEW_SCENE", "برای قیمت تماس بگیرید."))
        self.assertNotIn("objects", last["state"])
        scene = SimpleNamespace(**last, script=SimpleNamespace(objective=FARM, concept="", store=None))
        drawn = scene_state.speaker_visual(last["visual_prompt"], scene)
        self.assertIn("a farmer", drawn)
        self.assertIn("crop field", drawn)
        self.assertNotIn("sprinkler", drawn)
        self.assertNotIn("speaker_on_camera", scenes[0])

    def test_the_coach_of_the_last_scene_is_the_same_man_in_the_same_room(self):
        neck = moves.for_objective(NECK, 3, "باشگاه", 5)
        self.assertEqual([str(t)[:3] for t in neck], ["گوش"])                       # «یک حرکت» یکی است و مالِ گردن، نه لگن
        scenes = [_scene("An Iranian man sits at a desk and rubs his stiff neck, in a quiet office."), _scene(neck[0].picture, str(neck[0])),
                  _scene("The man is now standing in his kitchen, leaning his forearms against a doorframe. He pushes his chest forward.", "همین حالا چغر رو امتحان کنید!", location="kitchen")]
        with _kind(True):
            on_camera.mark(scenes, NECK, SimpleNamespace())
        last = scenes[-1]
        self.assertEqual(scene_state.person_look(on_camera._Text(last)), scene_state.person_look(on_camera._Text(scenes[1])))
        self.assertIn("In a bright room with large windows", last["visual_prompt"])
        self.assertNotIn("doorframe", last["visual_prompt"])
        self.assertEqual(last["narration"], "همین حالا چغر رو امتحان کنید!")
        self.assertIsNone(moves.guide_for(last["visual_prompt"]))

    def test_a_scene_that_teaches_the_move_keeps_showing_it(self):
        tip = moves.for_objective("سه حرکتِ کششی برای ورزشکارها", 3)[2]
        scenes = [_scene("a"), _scene("b"), _scene(tip.picture, str(tip))]
        with _kind(True):
            self.assertEqual(on_camera.mark(scenes, "سه حرکتِ کششی؛ در پایان مربی رو به دوربین دعوت می‌کند", SimpleNamespace()), [])
        self.assertEqual(scenes[2]["visual_prompt"], tip.picture)

    def test_the_rule_reaches_the_prompt_only_when_asked(self):
        with _kind(False):
            self.assertIn("scene 3 shows", on_camera.rule(FARM, SimpleNamespace(), 3))
            self.assertEqual(on_camera.rule("معرفیِ آبپاش", SimpleNamespace(), 3), "")


class LeftoverTests(SimpleTestCase):
    def test_no_half_sentence_stays_from_a_removed_person(self):
        self.assertEqual(scene_state.without_people_text("A farmer in his 50s, looking directly at the camera. The sprinkler is on a ledge."), "The sprinkler is on a ledge.")
        self.assertEqual(scene_state.without_people_text("The sprinkler facing the field. No text."), "The sprinkler facing the field. No text.")

    def test_nobody_stands_before_a_mirror(self):
        for text, want in (("He is standing, facing a mirror, holding the stretch.", "He is standing, holding the stretch."), ("A man stands in front of a large mirror in a gym", "A man stands in a gym"),
                           ("She looks at herself in the bathroom mirror, smiling", "She looks ahead, smiling"), ("A man looks into the mirror and lifts a dumbbell", "A man looks ahead and lifts a dumbbell"),
                           ("A round table in a cafe", "A round table in a cafe")):
            self.assertEqual(framing.scene(text), want)


class OneMoveStoryTests(SimpleTestCase):
    """سناریوی ۶۳ چغر: صحنهٔ وسط از «هدف‌گذاری» می‌گفت و گویندهٔ آخر خانمی بود که حرکت را نشان نداده بود."""

    def _film(self, *said, order=NECK):
        tip = moves.for_objective(order, 3, "باشگاه", 5)
        scenes = [_scene("An Iranian woman in a headscarf writes in a notebook, sitting at a table in a bright, airy gym.", s) for s in said]
        for s in scenes:
            if s["narration"] == "TIP":
                s["narration"] = str(tip[0])
                video_script._show_tip(s, tip[0])
        return tip, scenes

    def test_the_film_is_why_the_move_and_the_invitation(self):
        tip, scenes = self._film("TIP", "هدف‌گذاریِ دقیق، اولین قدم برای رسیدن به نتیجه است.", "همین امروز با چغر شروع کنید!")
        self.assertTrue(video_script._one_move(scenes, tip[0], NECK))
        self.assertEqual([s["narration"] for s in scenes], ["ساعت‌ها پشتِ میز، گردن و شانه را خسته می‌کند.", str(tip[0]), "همین امروز با چغر شروع کنید!"])
        self.assertIn("rubs the back of his neck", scenes[0]["visual_prompt"])
        self.assertIsNotNone(moves.guide_for(scenes[1]["visual_prompt"]))
        with _kind(True):
            on_camera.mark(scenes, NECK, SimpleNamespace())
        self.assertEqual(len({scene_state.person_look(on_camera._Text(s)) for s in scenes}), 1)          # همان مرد در هر سه صحنه

    def test_a_scene_about_the_order_stays(self):
        tip, scenes = self._film("کارمندی که پشتِ میز می‌نشیند گردن خسته‌ای دارد.", "ریکاوری مهم است.", "با چغر شروع کنید!")
        video_script._one_move(scenes, tip[0], NECK)
        self.assertEqual([s["narration"] for s in scenes], ["کارمندی که پشتِ میز می‌نشیند گردن خسته‌ای دارد.", str(tip[0]), "با چغر شروع کنید!"])

    def test_a_longer_film_and_a_move_in_the_last_scene(self):
        tip, scenes = self._film("ریکاوری مهم است.", "هدف داشته باشید.", "عادت بسازید.", "TIP")
        video_script._one_move(scenes, tip[0], NECK)
        self.assertEqual([s["narration"] for s in scenes], [str(moves.hook_for(NECK)), str(tip[0]), moves.CALM, ""])   # جای دعوت خالی می‌ماند؛ `_say_the_invitation` پرش می‌کند
        self.assertEqual(len({id(s) for s in scenes}), 4)

    def test_every_opening_is_sayable_and_its_picture_fits(self):
        from services.audio import narration

        for words, said, *_ in moves.HOOKS:
            order = f"یک حرکتِ ساده برای {(words or 'همه').split('|')[0]}"
            hook = moves.hook_for(order)
            self.assertTrue(narration.fits(str(hook), 5.0), hook)
            self.assertLessEqual(len(hook.picture.split()), scene_state.SCENE_WORD_BUDGET, hook.picture)
            self.assertIsNone(moves.guide_for(hook.picture))
        self.assertTrue(narration.fits(moves.CALM, 5.0))
