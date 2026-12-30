"""آزمونِ صحنهٔ «آدمِ گوینده در تصویر»: کادرِ نزدیکِ رو به دوربین، بی حالتِ ورزشی، بی راهنمای حرکت و بی عکسِ کالا."""

import tempfile
from types import SimpleNamespace as NS
from unittest import mock

from django.test import SimpleTestCase

from services.video import scene_state

KNEEL = ("Candid photo of an Iranian man with black hair and a short beard, gray t-shirt. He kneels on one knee, the other foot flat in front of him, "
         "both hands on the front thigh, in a sunny living room, soft daylight, DSLR photo, fully clothed, modest.")
PRODUCT = NS(name="آب‌پاش", name_en="sprinkler", category=None, description="", kind="PRODUCT", store=None)


def scene(text, on=True, **more):
    return NS(**{"index": 3, "visual_prompt": text, "motion_prompt": "he slowly moves his hips forward", "transition": "CONTINUE", "speaker_on_camera": on,
                 "duration": 5, "script": NS(frame=(832, 480), store=None), **more})


class SpeakerShot(SimpleTestCase):
    def test_the_pose_goes_and_the_person_and_the_room_stay(self):
        text = scene_state.speaker_visual(KNEEL)
        self.assertTrue(text.startswith(scene_state.SPEAKER_SHOT))
        self.assertIn("short beard, gray t-shirt", text)
        self.assertIn("In a sunny living room, soft daylight", text)
        self.assertNotIn("kneels", text)

    def test_a_product_scene_gets_a_presenter(self):
        text = scene_state.speaker_visual("Close-up of the ABAone Gear-drive Sprinkler (CUDU23) with a slight tilt up. No text, no logos.")
        self.assertIn("Iranian presenter", text)
        self.assertNotIn("CUDU23", text)

    def test_the_prompt_talks_to_the_viewer(self):
        positive, negative = scene_state.compile_prompt(scene(KNEEL), None, allow_people=True, attempt=2, hints=["MOTION"])
        self.assertIn("talks to the viewer", positive)
        self.assertIn("from the chest up", positive)
        self.assertIn("short beard, gray t-shirt", positive)          # سقفِ واژهٔ صحنه ظاهرِ آدم را نمی‌اندازد
        self.assertIn("sunny living room", positive)
        self.assertNotIn("hips", positive)
        self.assertNotIn("mouth stays closed", positive)
        self.assertNotIn("talking", negative)
        plain, _ = scene_state.compile_prompt(scene(KNEEL, on=False), None, allow_people=True)
        self.assertIn("hips", plain)
        self.assertNotIn("talks to the viewer", plain)

    def test_the_first_frame_is_drawn_from_words_only(self):
        from apps.content import tasks

        client = mock.Mock()
        with tempfile.TemporaryDirectory() as out, mock.patch.object(tasks.modest_check, "covered_image", lambda shoot, store, prompt, loosen=False: (shoot(prompt, 0), prompt)), \
                mock.patch.object(tasks, "_product_anchor", side_effect=AssertionError("گوینده از عکسِ کالا ساخته نمی‌شود")), \
                mock.patch.object(tasks.moves, "guide_for", side_effect=AssertionError("گوینده راهنمای حرکت نمی‌گیرد")), \
                mock.patch.object(tasks, "patch_workflow", return_value={}):
            segment = NS(anchor_source="", metadata={})
            made = tasks._anchor_for_segment(scene(KNEEL), out + "/last.png", "/x/photo.jpg", segment, client, out, allow_people=True, product=PRODUCT)
        self.assertEqual((segment.anchor_source, made), ("flux_speaker", client.generate.return_value))
        client.upload_image.assert_not_called()

    def test_a_failed_close_up_falls_back_to_the_usual_start(self):
        from apps.content import tasks

        segment = NS(anchor_source="", metadata={})
        with mock.patch.object(tasks, "_flux_anchor", side_effect=RuntimeError("نشد")):
            made = tasks._anchor_for_segment(scene(KNEEL), "/x/last.png", "/x/photo.jpg", segment, mock.Mock(), "/x", allow_people=True, product=PRODUCT)
        self.assertEqual((made, segment.anchor_source), ("/x/last.png", "previous_frame"))
