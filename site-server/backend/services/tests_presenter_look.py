"""آزمونِ «گوینده کیست و کجاست»: نقش از ایدهٔ مشتری، جا از سناریو، زن یا مرد هماهنگ با صدای فیلم."""
from types import SimpleNamespace as NS
from unittest import mock

from django.test import SimpleTestCase

from services.audio import profile as voice_profile
from services.video import presenter_look, scene_state

IDEA = "باغداری که با این آب‌پاش باغش را یکنواخت آبیاری می‌کند؛ در پایان خودش رو به دوربین می‌گوید چرا راضی است"
CASES = (
    ("باغداری که با این آب‌پاش باغش را یکنواخت آبیاری می‌کند؛ در پایان خودش رو به دوربین می‌گوید چرا راضی است", "male", "man, a farmer"),
    ("یک حرکتِ کششی برای کارمندی که پشتِ میز می‌نشیند؛ همان مربی رو به دوربین دعوت می‌کند", "male", "man, a sports coach"),
    ("مربیِ خانم حرکت را نشان می‌دهد", "male", "woman, a sports coach"),
    ("خانمِ آشپزی که با این قابلمه غذا می‌پزد", "male", "woman, a chef"),
    ("معرفیِ آب‌پاش برای کشاورزان و مردمِ شهر", "", "friendly Iranian presenter in"),
    ("معرفیِ آب‌پاش", "female", "woman, a presenter"),
    ("ویدیو برای خانم‌ها دربارهٔ کرم", "male", "man, a presenter"),
)
SPRINKLER = "Close-up of the ABAone CUDU23 gear-drive sprinkler, showing the manufacturer's label. No text, no logos."


def scene(text=SPRINKLER, idea=IDEA, state=None, store=None):
    return NS(index=3, visual_prompt=text, motion_prompt="Slow push-in.", transition="CONTINUE", speaker_on_camera=True, duration=5,
              state={"location": "crop field", "lighting": "morning light"} if state is None else state,
              script=NS(frame=(832, 480), store=store, objective=idea, concept=idea, narration_language="fa"))


class PresenterLook(SimpleTestCase):
    def test_the_role_and_the_gender_come_from_the_idea(self):
        for idea, voice, wanted in CASES:
            self.assertIn(wanted, presenter_look.look(idea, voice), idea)

    def test_a_place_is_english_only(self):
        self.assertIn("crop field, morning light", presenter_look.place("crop field", "morning light"))
        self.assertEqual(presenter_look.place("مزرعه", "morning light"), "")
        self.assertEqual(presenter_look.place("", "morning light"), "")

    def test_the_gardener_stands_in_his_field(self):
        """فیلمِ ۵۷: صحنهٔ آخر فقط کالا را می‌گفت و گوینده خانمی در راهروی خانه شد."""
        text = scene_state.speaker_visual(SPRINKLER, scene())
        self.assertIn("man, a farmer", text)
        self.assertIn("crop field, morning light", text)
        self.assertNotIn("CUDU23", text)
        positive, _ = scene_state.compile_prompt(scene(), None, allow_people=True)
        self.assertIn("a farmer", positive)
        self.assertIn("crop field", positive)                         # سقفِ واژه جا را نمی‌اندازد

    def test_a_described_person_keeps_their_own_look_and_room(self):
        text = scene_state.speaker_visual("Photo of an Iranian woman with a headscarf. She smiles, in a sunny kitchen.", scene())
        self.assertIn("woman with a headscarf", text)
        self.assertIn("sunny kitchen", text)
        self.assertNotIn("farmer", text)
        self.assertNotIn("crop field", text)

    def test_the_presenter_follows_the_voice_of_the_shop(self):
        store = NS(pk=1, profile=NS(voice_profile={"gender": "female"}))
        self.assertIn("Iranian woman, a presenter", scene_state.person_look(scene(idea="معرفیِ آب‌پاش", store=store)))
        store = NS(pk=1, profile=NS(voice_profile={"gender": "male"}))
        self.assertIn("Iranian man, a presenter", scene_state.person_look(scene(idea="معرفیِ آب‌پاش", store=store)))


class VoiceOfTheSpeaker(SimpleTestCase):
    def store(self, **saved):
        return NS(pk=1, profile=NS(voice_profile=saved))

    def test_a_woman_on_camera_does_not_speak_with_a_mans_voice(self):
        found, note = voice_profile.for_speaker(self.store(gender="male", rate=4), "fa", "female")
        self.assertEqual((found.gender, found.rate), ("female", 4))
        self.assertIn("صدای خانم", note)

    def test_a_matching_voice_is_left_alone(self):
        self.assertEqual(voice_profile.for_speaker(self.store(gender="female"), "fa", "female"), (None, ""))
        self.assertEqual(voice_profile.for_speaker(self.store(gender="male"), "fa", ""), (None, ""))

    def test_a_ready_voice_counts_with_its_own_gender(self):
        with mock.patch("services.audio.node_audio.preset", lambda name: {"id": name, "gender": "female"}):
            self.assertEqual(voice_profile.gender_of(self.store(gender="male", preset="mana")), "female")
            found, _ = voice_profile.for_speaker(self.store(gender="male", preset="mana"), "fa", "male")
        self.assertEqual((found.gender, found.preset), ("male", ""))

    def test_the_shops_own_cloned_voice_is_never_swapped(self):
        saved = voice_profile.VoiceProfile(gender="male", cloned_voice=7, cloned_voice_name="x")
        with mock.patch.object(voice_profile.VoiceProfile, "from_store", classmethod(lambda cls, store, language="fa": saved)):
            found, note = voice_profile.for_speaker(self.store(), "fa", "female")
        self.assertIsNone(found)
        self.assertIn("شبیه‌سازی‌شده", note)
