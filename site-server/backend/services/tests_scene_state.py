"""آزمون‌های «services» — موضوع: scene state (18 آزمون در 5 کلاس).
کلاس‌ها: FakeScene، StateTests، ContinuityPromptTests، InheritanceTests، BuildPromptTests.
اجرا: `python manage.py test services.tests_scene_state`

Continuity between segments.

The failure this prevents: the jacket is blue in segment one, the last frame
happens to show only a sleeve, and segment two invents a colour. A frame
carries one instant; the state carries what the scene *is*.
"""
from django.test import SimpleTestCase

from services.video import scene_state
from services.video.scene_state import SceneState


class FakeScene:
    """Just the attributes the builder reads."""

    def __init__(self, **kwargs):
        """سازندهٔ ابزارِ کمکیِ آزمون."""
        self.visual_prompt = kwargs.pop("visual_prompt", "")
        self.motion_prompt = kwargs.pop("motion_prompt", "")
        self.transition = kwargs.pop("transition", "CONTINUE")
        self.state = kwargs.pop("state", {})


class StateTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «State Tests» (پایه: SimpleTestCase)."""

    def test_an_empty_state_says_so(self):
        """آزمون: an empty state says so."""
        self.assertTrue(SceneState().is_empty)

    def test_round_trips_through_json(self):
        """آزمون: round trips through json."""
        original = SceneState(
            characters=["a young woman"], location="sunlit kitchen",
            clothing=["blue denim jacket"], action="picks up the mug",
        )
        again = SceneState.from_dict(original.as_dict())
        self.assertEqual(again.as_dict(), original.as_dict())

    def test_unknown_keys_are_ignored(self):
        """Old rows and renamed fields must not break a resume of a half-done
        job."""
        state = SceneState.from_dict({"location": "kitchen", "weather": "rain"})
        self.assertEqual(state.location, "kitchen")
        self.assertFalse(hasattr(state, "weather"))

    def test_a_string_where_a_list_belongs_is_accepted(self):
        """آزمون: a string where a list belongs is accepted."""
        state = SceneState.from_dict({"clothing": "red coat"})
        self.assertEqual(state.clothing, ["red coat"])

    def test_carry_forward_keeps_everything_but_the_action(self):
        """The action is the one field that is meant to change. Everything else
        changing is drift."""
        state = SceneState(
            characters=["a man"], clothing=["grey suit"], action="opens the door",
        )
        nxt = state.carry_forward("walks to the desk")
        self.assertEqual(nxt.characters, ["a man"])
        self.assertEqual(nxt.clothing, ["grey suit"])
        self.assertEqual(nxt.action, "walks to the desk")

    def test_carry_forward_does_not_mutate_the_original(self):
        """آزمون: carry forward does not mutate the original."""
        state = SceneState(characters=["a man"], action="opens the door")
        state.carry_forward("something else")
        self.assertEqual(state.action, "opens the door")


class ContinuityPromptTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Continuity Prompt Tests» (پایه: SimpleTestCase)."""

    def test_it_is_phrased_as_constraints_not_description(self):
        """A plain restatement reads to the model as a new subject to
        introduce, and it will happily add a second person in the same coat."""
        state = SceneState(characters=["a young woman"], clothing=["blue jacket"])
        prompt = state.continuity_prompt()
        self.assertIn("the same", prompt)
        self.assertIn("still wearing", prompt)

    def test_an_empty_state_produces_nothing(self):
        """آزمون: an empty state produces nothing."""
        self.assertEqual(SceneState().continuity_prompt(), "")

    def test_every_axis_that_is_set_appears(self):
        """آزمون: every axis that is set appears."""
        state = SceneState(
            characters=["a man"], objects=["a leather bag"], location="cafe",
            lighting="warm afternoon light", camera="slow push in",
            clothing=["wool coat"], colors=["amber", "deep brown"],
        )
        prompt = state.continuity_prompt()
        for fragment in ("a man", "leather bag", "cafe", "warm afternoon",
                         "slow push in", "wool coat", "amber"):
            self.assertIn(fragment, prompt)


class InheritanceTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Inheritance Tests» (پایه: SimpleTestCase)."""

    def test_silence_means_as_before_not_reset(self):
        """This is the whole bug. A scene that says nothing about clothing
        means "as before"; treating it as a reset is what makes video drift."""
        previous = SceneState(clothing=["blue denim jacket"], location="kitchen")
        scene = FakeScene(visual_prompt="she turns to the window")

        state = scene_state.from_scene(scene, previous)

        self.assertEqual(state.clothing, ["blue denim jacket"])
        self.assertEqual(state.location, "kitchen")

    def test_what_the_script_declares_wins(self):
        """آزمون: what the script declares wins."""
        previous = SceneState(location="kitchen")
        scene = FakeScene(state={"location": "balcony"})

        state = scene_state.from_scene(scene, previous)

        self.assertEqual(state.location, "balcony")

    def test_a_new_scene_transition_carries_nothing_over(self):
        """A deliberate cut is not drift."""
        previous = SceneState(characters=["a man"], location="kitchen")
        scene = FakeScene(transition="NEW_SCENE", state={"location": "street"})

        state = scene_state.from_scene(scene, previous)

        self.assertEqual(state.location, "street")
        self.assertEqual(state.characters, [])

    def test_the_action_comes_from_the_motion_prompt_when_unstated(self):
        """آزمون: the action comes from the motion prompt when unstated."""
        scene = FakeScene(motion_prompt="camera pans left")
        self.assertEqual(scene_state.from_scene(scene, None).action, "camera pans left")

    def test_the_first_segment_has_no_previous_state(self):
        """آزمون: the first segment has no previous state."""
        scene = FakeScene(visual_prompt="a shoe on a table")
        state = scene_state.from_scene(scene, None)
        self.assertEqual(state.characters, [])


class BuildPromptTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Build Prompt Tests» (پایه: SimpleTestCase)."""

    def test_the_scene_text_and_the_continuity_are_both_present(self):
        """آزمون: the scene text and the continuity are both present."""
        scene = FakeScene(visual_prompt="she lifts the cup", motion_prompt="slow zoom")
        state = SceneState(clothing=["blue jacket"])

        prompt = scene_state.build_prompt(scene, state)

        self.assertIn("she lifts the cup", prompt)
        self.assertIn("slow zoom", prompt)
        self.assertIn("blue jacket", prompt)

    def test_a_deliberate_cut_gets_no_continuity_clause(self):
        """آزمون: a deliberate cut gets no continuity clause."""
        scene = FakeScene(visual_prompt="a street at night", transition="NEW_SCENE")
        state = SceneState(clothing=["blue jacket"])

        prompt = scene_state.build_prompt(scene, state)

        self.assertIn("a street at night", prompt)
        self.assertNotIn("blue jacket", prompt)

    def test_no_state_still_produces_the_scene_prompt(self):
        """آزمون: no state still produces the scene prompt."""
        scene = FakeScene(visual_prompt="a shoe")
        self.assertEqual(scene_state.build_prompt(scene, None), "a shoe")

    def test_an_empty_scene_with_only_motion_still_works(self):
        """آزمون: an empty scene with only motion still works."""
        scene = FakeScene(motion_prompt="dolly in")
        self.assertIn("dolly in", scene_state.build_prompt(scene, SceneState()))


class ScreenTests(SimpleTestCase):
    """رابطِ برنامه و سند در پرامپتِ ویدیو نمی‌ماند: مدلِ ویدیو آن را با حروفِ بی‌معنی از خودش می‌سازد."""

    SCRIPT = "Close-up of the Cheghr app interface on a tablet in a bright modern gym, warm light, no text, no letters, no typography"

    class _Product:
        """محصولِ ساختگی: فقط نام و ویژگی‌هایی که `_product_words` می‌خواند."""

        def __init__(self, name):
            self.name, self.category, self.tags = name, None, []

    def test_interface_is_cut_and_the_place_stays(self):
        """آزمون: «اپ روی تبلت» می‌رود؛ باشگاه و نور می‌ماند."""
        out = scene_state.without_screens_text(self.SCRIPT)
        self.assertFalse(scene_state.shows_screen(out), out)
        self.assertIn("in a bright modern gym", out)
        self.assertIn("warm light", out)

    def test_saying_no_text_is_not_a_screen(self):
        """آزمون: «no typography, no screens» قید است، نه صفحه."""
        self.assertFalse(scene_state.shows_screen("A sprinkler on grass, no text, no letters, no typography, no screens"))
        self.assertFalse(scene_state.shows_screen("The sprinkler displayed on a wooden table"))

    def test_a_phone_shop_may_show_its_phone(self):
        """آزمون: فروشندهٔ گوشی خودِ گوشی را نشان می‌دهد ولی رابطِ برنامه را نه."""
        phone = self._Product("گوشی سامسونگ")
        self.assertFalse(scene_state.shows_screen("a black smartphone on marble", phone))
        self.assertTrue(scene_state.shows_screen("a black smartphone on marble", self._Product("بستهٔ توکن")))
        self.assertTrue(scene_state.shows_screen("a smartphone with an app interface", phone))

    def test_render_prompt_of_an_old_script_is_cleaned_too(self):
        """آزمون: سناریویی که پیش از این قاعده نوشته شده هم موقعِ رندر پاک می‌شود."""
        scene = FakeScene(visual_prompt=self.SCRIPT, motion_prompt="slow scroll through the app")
        prompt, _negative = scene_state.compile_prompt(scene, SceneState(objects=["tablet with dashboard", "dumbbell"]))
        self.assertIn(scene_state.NO_SCREENS, prompt)
        self.assertFalse(scene_state.shows_screen(prompt), prompt)

    def test_an_ordinary_scene_is_untouched(self):
        """آزمون: صحنهٔ عادی هیچ جملهٔ تازه‌ای نمی‌گیرد."""
        prompt, _negative = scene_state.compile_prompt(FakeScene(visual_prompt="a black sprinkler on wet grass"), SceneState())
        self.assertNotIn(scene_state.NO_SCREENS, prompt)
        self.assertIn("a black sprinkler on wet grass", prompt)

    def test_the_script_validator_repairs_it(self):
        """آزمون: سناریوی مدل هم ترمیم می‌شود، برچسبِ «EN,» می‌رود و کانسپتِ انگلیسی از گفتارِ فارسی نوشته می‌شود."""
        from services.ai.prompts.video_script import validate_video_script

        parsed = {"concept": "A coach saves time", "cta": "همین امروز شروع کنید", "scenes": [
            {"visual_prompt": "EN, " + self.SCRIPT, "motion_prompt": "EN, slow push-in", "narration": "برنامهٔ شاگردت را زودتر آماده کن."},
            {"visual_prompt": "user dashboard on a laptop", "motion_prompt": "", "narration": "وقتت را برای تمرین بگذار."}]}
        ok, problems = validate_video_script(parsed, 5, product=self._Product("بستهٔ توکن"), language="fa")
        self.assertTrue(ok, problems)
        for scene in parsed["scenes"]:
            self.assertFalse(scene_state.shows_screen(scene["visual_prompt"]), scene["visual_prompt"])
            self.assertFalse(scene["visual_prompt"].startswith("EN"))
            self.assertTrue(scene["motion_prompt"])
        self.assertIn("برنامهٔ شاگردت", parsed["concept"])


class CleanPhraseTests(SimpleTestCase):
    """پاک‌سازیِ صحنه جملهٔ نیمه‌کاره جا نمی‌گذارد و کالای بیگانه را بیرون می‌آورد (فیلم‌نامهٔ ۱۱ چغر، ۱۴۰۵/۱۰/۰۵)."""

    RAW = ("Close-up of a printed, branded PDF workout plan, showcasing a clean and professional design. "
           "Soft, diffused lighting. Commercial product shot, sharp focus.")

    def test_cut_noun_phrase_leaves_no_fragment(self):
        out = scene_state.without_screens_text(self.RAW)
        self.assertNotIn("printed", out)
        self.assertNotIn("showcasing", out)
        self.assertIn("diffused lighting", out)
        self.assertTrue(scene_state.lost_subject(self.RAW, out))

    def test_place_is_kept_and_subject_not_lost(self):
        raw = "A dumbbell set and a dashboard on a tablet, in a bright gym, warm light."
        out = scene_state.without_screens_text(raw)
        self.assertIn("bright gym", out)

    def test_foreign_goods_only_when_not_sold(self):
        raw = "A neatly organized collection of protein powders, vitamins, and healthy snacks displayed on a clean countertop."
        self.assertTrue(scene_state.shows_foreign_goods(raw))
        self.assertNotIn("protein", scene_state.without_foreign_goods_text(raw))

        class Shop:
            name = "پودر پروتئین وانیلی"
            short_description = ""
            tags = []
            category = None

        self.assertFalse(scene_state.shows_foreign_goods(raw, Shop()))

    def test_half_an_adjective_list_goes_with_its_noun(self):
        """«a list of small,» بی «… PDF pages» جمله نیست (فیلم‌نامهٔ ۱۲ چغر)."""
        out = scene_state.without_screens_text("A notebook on a desk. The notebook is open to a page with a list of small, branded PDF pages. The desk is clean.")
        self.assertEqual(out, "A notebook on a desk. The desk is clean.")


class MotionComesFirst(SimpleTestCase):
    """دستورِ ویدیو برای صحنهٔ آدم‌دار: اول حرکت، صحنه کوتاه (آدم‌های خشک، ۱۴۰۵/۱۰/۰۷)."""

    def compiled(self, visual, motion, **kw):
        """متنِ مثبتِ یک صحنه."""
        return scene_state.compile_prompt(FakeScene(visual_prompt=visual, motion_prompt=motion), None, product_name="", **kw)[0]

    def test_a_person_moves_before_the_place_is_described(self):
        """آزمون: حرکت کامل می‌ماند (قبلاً به ۱۲ واژه بریده می‌شد) و پیش از صحنه می‌آید."""
        from services.ai.prompts import moves

        for guide in moves.MOTION:
            motion = moves.motion_for(guide, True)
            text = self.compiled("An Iranian man in a gray t-shirt stands in a bright gym " + "with large windows and wooden floor " * 8, motion)
            self.assertTrue(text.lower().startswith(motion.lower()[:60]), guide)
            self.assertIn("pushes in very slowly", text, guide)
            self.assertLess(len(text.split("the person's mouth")[0].split()), 95, guide)

    def test_every_move_has_its_own_motion(self):
        """آزمون: هیچ حرکتی دستورِ کلیِ «این حرکت را انجام می‌دهد» ندارد."""
        from services.ai.prompts import moves

        self.assertEqual({m[4] for m in moves.MOVES}, set(moves.MOTION))
        self.assertEqual(len(set(moves.MOTION.values())), len(moves.MOTION))

    def test_a_product_scene_still_starts_with_the_product(self):
        """آزمون: صحنهٔ کالا مثلِ قبل: اول کالا، بعد حرکتِ دوربین."""
        text = self.compiled("A ceramic mug on a wooden table", "slow push-in", allow_people=False)
        self.assertTrue(text.startswith("A ceramic mug"))
        self.assertIn("Motion: slow push-in", text)

    def test_a_retry_for_a_bad_body_does_not_invent_a_product(self):
        """آزمون: تلاشِ دومِ صحنهٔ آدم‌دارِ خدمات از «کالا» حرف نمی‌زند."""
        from types import SimpleNamespace
        from unittest import mock

        with mock.patch.object(scene_state, "is_service", return_value=True):
            text = self.compiled("A man does a squat in a gym", "he lowers his hips", hints=["ANATOMY"], attempt=2, product=SimpleNamespace())
        self.assertIn("breathes calmly", text)
        self.assertNotIn("push-in on the product", text)
