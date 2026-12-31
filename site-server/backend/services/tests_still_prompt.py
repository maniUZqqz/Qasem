"""آزمونِ دستورِ «عکسِ شروع»: عکسِ آدم باید حالتِ تن، کار، جا و نور را هم بگیرد؛ دستورِ ویدیو کوتاه و حرکت‌محور می‌ماند.

ایرادِ واقعی (فیلمِ کششِ گردن، ۱۴۰۵/۱۰/۱۰): سقفِ ۲۸ واژهٔ ویدیو روی عکسِ شروع هم بود و از «پشتِ میز نشسته، در اتاقِ کار» چیزی به مدلِ عکس نمی‌رسید."""
from types import SimpleNamespace as NS

from django.test import SimpleTestCase

from services.ai.prompts import cast
from services.video import scene_state

LOOK = "Candid photo of an Iranian man with black hair and a short beard, gray crew-neck t-shirt, black trousers, dark blue sneakers."
DESK = f"{LOOK} Candid photo of the man. He sits at a wooden desk and rubs the back of his neck with one hand, other hand resting on the desk, in a home office, soft daylight, DSLR photo, fully clothed, modest."


def scene(text=DESK, **more):
    return NS(**{"index": 1, "visual_prompt": text, "motion_prompt": "he slowly rubs the back of his neck, the camera pushes in very slowly", "transition": "NEW_SCENE",
                 "speaker_on_camera": False, "duration": 5, "script": NS(frame=(480, 832), store=None), **more})


class StillPrompt(SimpleTestCase):
    def test_the_first_picture_is_told_the_whole_scene(self):
        text, _ = scene_state.compile_prompt(scene(), None, still=True, allow_people=True)
        for part in ("gray crew-neck t-shirt", "sits at a wooden desk", "other hand resting on the desk", "in a home office", "soft daylight"):
            self.assertIn(part, text)
        for part in ("camera", "Candid photo of the man", "no cuts", "movement"):
            self.assertNotIn(part, text)

    def test_the_video_prompt_stays_short_and_about_the_motion(self):
        text, _ = scene_state.compile_prompt(scene(), None, allow_people=True)
        self.assertTrue(text.startswith("He slowly rubs the back of his neck"), text)
        self.assertNotIn("home office", text)
        self.assertIn("no cuts", text)

    def test_speakers_and_products_are_the_same_in_both(self):
        for one, people in ((scene(speaker_on_camera=True), True), (scene("Close-up of a black sprinkler on wet grass.", motion_prompt="slow pan"), False)):
            self.assertEqual(scene_state.compile_prompt(one, None, still=True, allow_people=people), scene_state.compile_prompt(one, None, allow_people=people))

    def test_the_writer_does_not_say_the_look_twice(self):
        scenes = [{"visual_prompt": f"Candid photo of the tired man in a gray shirt. He sits at desk {n} in a home office."} for n in (1, 2)]
        cast.apply(scenes, [{"short": "the man", "look": "a 30-year-old Iranian man with short black hair, a gray shirt and black trousers",
                             "phrases": ["the tired man in a gray shirt"], "scenes": [1, 2]}])
        self.assertEqual([s["visual_prompt"].count("Candid photo of") for s in scenes], [1, 1], scenes)
        self.assertIn("He sits at desk 1 in a home office", scenes[0]["visual_prompt"])
