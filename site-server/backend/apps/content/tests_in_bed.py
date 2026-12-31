"""آدمِ خوابیده: سر روی بالش و پتو تا سینه؛ بدنِ درازکشیده را مدلِ عکس خراب می‌کشید (۱۴۰۵/۱۰/۰۸). همتای InstAI: ``tests/test_in_bed.py``."""
from django.test import SimpleTestCase

from services.video import framing

CASES = [
    ("A cartoon man is sleeping peacefully on a comfortable bed, his mouth slightly open.", True), ("The sleeping person is now smiling and waving goodbye.", True),
    ("She is still lying in bed in the bright bedroom.", True), ("Wide shot. A woman lies on a sofa under a lamp.", True), ("Photo of a man about 45, asleep in his bed. The man snores.", True),
    ("A woman watches her sleeping child from the door.", False), ("The doctor holds a box of sleeping pills.", False), ("A man lies on his back on a yoga mat and lifts his legs.", False),
    ("A cat is sleeping on a pillow.", False), ("A man sits on the edge of the bed.", False), ("Close-up of the hands of a sleeping woman.", False), ("A healthy lung resting on a pillow in a bedroom.", False)]


class InBed(SimpleTestCase):
    """قابِ نمای آدمِ خوابیده."""

    def test_who_is_in_bed(self):
        """فقط آدمی که خودش خوابیده؛ نه بیننده‌اش، نه گربه، نه حرکتِ روی زمین."""
        for text, lying in CASES:
            with self.subTest(text=text):
                self.assertIs(framing.in_bed(text), lying)

    def test_the_order_for_a_sleeper(self):
        """یک اندازه گفته می‌شود و دستِ مشغول زیرِ پتو نمی‌رود."""
        text = "Wide shot of a man sleeping in his bed."
        self.assertEqual(framing.bed(text), framing.sentence(text) + " A man sleeping in his bed.")
        self.assertNotIn("under the blanket", framing.sentence("The sleeping woman is now waving goodbye."))
        self.assertEqual(framing.bed("A man waters a plant."), "A man waters a plant.")

    def test_the_movement_is_calm(self):
        """لرزش، عرق و دیوارِ موج‌دار از جملهٔ حرکت می‌رود؛ برگ می‌لرزد و کارِ اصلی می‌ماند."""
        calm = framing.calm
        self.assertEqual(calm("The man raises his finger slowly, a subtle twitch in his hand. A leaf trembles in the pot."), "The man raises his finger slowly. A leaf trembles in the pot.")
        self.assertEqual(calm("A ripple passes through the wall, the woman nods shakily and smiles, her hands tremble"), "the woman nods and smiles")
        self.assertEqual(calm("The man's hands tremble."), "The man's hands tremble.")
        self.assertEqual(calm("The farmer pours water on the soil; the water shines."), "The farmer pours water on the soil; the water shines.")

    def test_the_other_hand_has_a_place(self):
        """دست‌تکان‌دادن، چانه‌مالیدن و نشان‌دادن: جای دستِ دیگر هم گفته می‌شود، وگرنه مدل دستِ سوم می‌کشد."""
        for text, said in (("Wide shot. The woman waves goodbye, a warm smile on her face.", "waves goodbye with one hand, the other hand is on the hip, a warm smile"),
                           ("The man sits up in bed, rubbing his chin with a worried expression.", "rubbing his chin with one hand, the other hand rests on the knee, with a worried expression."),
                           ("The doctor sits at his desk and points at a big, colourful chart.", "points with one hand at a big, colourful chart, the other hand lies on the desk."),
                           ("The woman raises her hand.", "raises her hand, the other hand is on the hip.")):
            self.assertIn(said, framing.scene(text, alone=True))
            self.assertEqual(framing.scene(text), text)
        self.assertIn("The woman stands with both feet side by side, points with one hand at", framing.scene("Wide shot. The woman points at a chart.", alone=True))
        for text in ("Waist-up shot. The woman waves.", "Wide shot. The man walks and waves.", "Wide shot. The woman sits on a chair and waves."):
            self.assertEqual(framing.feet(text), text)
        for text in ("The man holds a cup and waves.", "She waves with both hands.", "Close-up. The man touches his cheek.", "He looks at the waves.", "A woman with waves of dark hair smiles.", "The man walks."):
            self.assertEqual(framing.scene(text, alone=True), text)

    def test_both_hands_are_at_the_cup(self):
        """چیزی در دست دارد و کارِ دیگری نمی‌کند ⇐ هر دو دست روی همان؛ وگرنه فقط شمارِ دست؛ خوابیده ⇐ هیچ."""
        self.assertIn(framing.BOTH_HANDS, framing.arms("A man reads a book."))
        self.assertEqual(framing.arms("He holds a cup in one hand and waves."), "One person with two arms and two hands.")
        self.assertEqual(framing.arms("A man is sleeping in his bed, holding a pillow."), "")


class NearFaceTests(SimpleTestCase):
    """نمای سر و شانه واقعاً نزدیک، موی زیرِ روسری ناگفته، و حالتِ چهرهٔ عکسِ مرجع بی‌اثر."""

    def test_hair_under_a_headscarf_is_not_described(self):
        """«موی بلند، روسری» دو حرفِ متناقض است و موی بلند از زیرِ روسری بیرون می‌آمد."""
        said = framing.look("a woman about 35 years old, with long, wavy dark brown hair, a neat lavender hijab, a light pink sweater, and white sneakers", "Close-up of the woman, smiling")
        self.assertIn("a neat lavender hijab covering all of her hair", said)
        self.assertIn("light pink sweater", said)
        self.assertNotRegex(said, "wavy|brown|sneakers")
        self.assertEqual(framing.veiled(said), said)
        self.assertEqual(framing.look("a man with grey hair, a wool scarf, a coat", "The man smiles"), "a man with grey hair, a wool scarf, a coat")

    def test_house_socks_become_shoes_outside_the_home(self):
        """آزمون: جورابِ لباسِ خانه در مطب و خیابان کفش می‌شود؛ در خانه، روی تشکِ یوگا و برای آدمِ کفش‌دار همان می‌ماند."""
        him = "a man about 35 years old, a grey t-shirt, dark grey sweatpants, and black socks"
        self.assertEqual(framing.look(him, "Wide shot. The man sits in front of a doctor's desk, listening."), him.replace("black socks", "white sneakers"))
        self.assertIn("white sneakers", framing.look("a woman in a blue dress with bare feet", "Wide shot. She walks along a busy street."))
        for text in ("Wide shot. The man sits on the edge of the bed.", "The man drinks tea on the sofa.", "The man does yoga in a park.", "The man smiles."):
            self.assertEqual(framing.look(him, text), him)
        dressed = "a man, a coat, thick wool socks and brown boots"
        self.assertEqual(framing.look(dressed, "He walks in the street."), dressed)
        self.assertNotIn("sneakers", framing.look(him, "Close-up. The man talks at the clinic."))

    def test_words_that_push_the_camera_away_are_left_out(self):
        """شلوارِ ورزشی و «دو دست» در نمای نزدیک گفته نمی‌شود، مگر دست کاری داشته باشد."""
        self.assertNotIn("sweatpants", framing.look("a man, a grey t-shirt, dark grey sweatpants", "Close-up, head and shoulders. The man nods."))
        self.assertEqual(framing.arms("Close-up, head and shoulders. The man nods."), "")
        self.assertIn("two arms", framing.arms("Close-up. The man holds a cup."))
        self.assertIn("two arms", framing.arms("Waist-up shot. The man smiles."))

    def test_nobody_looks_at_a_reflection(self):
        """بازتابِ آدم در فیلم آدمِ دومِ ناهمگام می‌شود: چه با واژهٔ آینه، چه فقط «بازتابش»؛ بازتاب روی آب می‌ماند."""
        self.assertEqual(framing.no_mirror("The man stares intently at his reflection in a gym mirror, sad."), "The man looks ahead, sad.")
        self.assertEqual(framing.tucked("The man continues to gaze intently at his reflection", "The man stands."), "The man continues to look ahead")
        self.assertEqual(framing.no_mirror("She looks at her reflection in the lake."), "She looks at her reflection in the lake.")
