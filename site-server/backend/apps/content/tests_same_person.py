"""آزمونِ «همان آدم در همهٔ صحنه‌ها»: صحنهٔ بعدی کنارِ عکسِ صحنهٔ آماده کشیده می‌شود و فقط نیمهٔ تازه بریده می‌شود."""

import tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from PIL import Image

from apps.content import same_person, tasks
from apps.content.models import VideoScene, VideoScript, VideoSegment
from apps.products.models import Product
from apps.stores.models import Store

MAN = "Candid photo of an Iranian man with black hair and a short beard, gray t-shirt."
DOOR = MAN + " He stands in an open wooden doorway, one forearm on the door frame, in a bright home."


class Client:
    """به‌جای سیستمِ پردازش: عکسِ خواسته را با رنگِ ثابت می‌سازد و آنچه فرستاده شد را نگه می‌دارد."""

    def __init__(self):
        self.sent, self.up = [], []

    def upload_image(self, path):
        self.up.append(Path(path).name)
        return Path(path).name

    def generate(self, graph, out_dir, filename):
        self.sent.append(graph)
        size = graph["17"]["inputs"]
        im = Image.new("RGB", (size["width"], size["height"]), (200, 0, 0))
        im.paste((0, 0, 200), (size["width"] // 2 if size["width"] > 900 else 0, size["height"] // 2 if size["height"] > 900 else 0, size["width"], size["height"]))
        im.save(Path(out_dir) / filename)
        return Path(out_dir) / filename


class SamePerson(TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        user = get_user_model().objects.create_user(**{get_user_model().USERNAME_FIELD: "same@example.com", "password": "x"})
        self.store = Store.objects.create(name="ورزش", owner=user)
        self.script = VideoScript.objects.create(store=self.store, product=Product.objects.create(store=self.store, name="تمرین"), total_duration=10)
        self.frame = mock.patch.object(VideoScript, "frame", (480, 832))
        self.frame.start()
        self.addCleanup(mock.patch.stopall)
        self.one = self.scene(1, DOOR, done=True)

    def scene(self, index, text, done=False, **more):
        VideoSegment.objects.create(script=self.script, index=index, status="DONE" if done else "PENDING")
        if done:
            Image.new("RGB", (480, 832), (0, 120, 0)).save(self.dir / f"person_{index}.png")
        return VideoScene.objects.create(script=self.script, index=index, duration=5, transition="NEW_SCENE", visual_prompt=text, motion_prompt="", **more)

    def draw(self, scene, client):
        ready = lambda shoot, store, prompt, loosen=False: (shoot(prompt, 0), [], 1)      # noqa: E731
        with mock.patch.object(tasks.modest_check, "covered_image", ready), mock.patch.object(tasks.gpu, "before_comfyui_work"):
            return tasks._flux_anchor(client, scene, self.dir, allow_people=True, product=None)

    def test_the_speaker_is_drawn_next_to_the_finished_scene(self):
        client, two = Client(), self.scene(2, MAN + " He kneels on one knee, in a sunny living room.", speaker_on_camera=True)
        made = self.draw(two, client)
        graph = client.sent[0]
        self.assertEqual((graph["17"]["inputs"]["width"], graph["17"]["inputs"]["height"]), (960, 832))
        self.assertEqual(graph["2"]["inputs"]["latent_image"], ["21", 0])
        self.assertEqual(graph["2"]["inputs"]["denoise"], same_person.SPEAKER_DENOISE)
        self.assertIn("same person: an Iranian man", graph["4"]["inputs"]["text"])
        self.assertIn("Right photo: a waist-up portrait", graph["4"]["inputs"]["text"])
        with Image.open(made) as im:
            self.assertEqual((im.size, im.getpixel((5, 5))), ((480, 832), (0, 0, 200)))          # نیمهٔ تازه
        with Image.open(self.dir / "anchor_2_pair.png") as pair, Image.open(self.dir / "anchor_2_mask.png") as mask:
            self.assertEqual(pair.getpixel((5, 5)), (0, 120, 0))                                  # عکسِ آماده دست نمی‌خورد
            self.assertEqual((mask.getpixel((5, 5)), mask.getpixel((900, 5))), ((0, 0, 0), (255, 255, 255)))
        self.assertTrue((self.dir / "person_2.png").is_file())

    def test_a_wide_film_puts_them_one_above_the_other(self):
        self.frame.stop()
        with mock.patch.object(VideoScript, "frame", (832, 480)):
            Image.new("RGB", (832, 480), (0, 120, 0)).save(self.dir / "person_1.png")
            client, two = Client(), self.scene(2, MAN + " He kneels.", speaker_on_camera=True)
            with Image.open(self.draw(two, client)) as im:
                self.assertEqual((im.size, im.getpixel((5, 5))), ((832, 480), (0, 0, 200)))
        self.assertIn("Bottom photo", client.sent[0]["4"]["inputs"]["text"])
        self.frame.start()

    def test_another_person_or_an_unfinished_scene_is_no_reference(self):
        two = self.scene(2, "Candid photo of an old man with white hair. He sits.", speaker_on_camera=True)
        self.assertIsNone(same_person.reference(two, self.dir))
        three = self.scene(3, MAN + " He sits.", speaker_on_camera=True)
        self.assertEqual(same_person.reference(three, self.dir)[0].index, 1)
        self.script.segments.filter(index=1).update(status="PENDING")
        self.assertIsNone(same_person.reference(three, self.dir))

    def test_remaking_the_first_scene_keeps_the_man_of_the_others(self):
        self.scene(2, MAN + " He kneels.", done=True)
        self.assertEqual(same_person.reference(self.one, self.dir)[0].index, 2)

    def test_a_second_speaking_scene_uses_the_same_picture_a_little_closer(self):
        text = "Photo of an Iranian woman with a beige headscarf. She smiles, in a bright shop."
        self.scene(2, text, done=True, speaker_on_camera=True)
        im = Image.new("RGB", (480, 832), (0, 120, 0))
        im.paste((250, 0, 0), (0, 0, 20, 832))                                       # نوارِ کناری با نزدیک شدن بیرون می‌رود
        im.save(self.dir / "person_2.png")
        client, three = Client(), self.scene(3, text, speaker_on_camera=True)
        with Image.open(self.draw(three, client)) as got:
            self.assertEqual((got.size, got.getpixel((2, 400))), ((480, 832), (0, 120, 0)))
        self.assertEqual(client.sent, [])                                            # بی کارتِ گرافیک
        other = self.scene(4, "Photo of an old man. He sits, in a park.", speaker_on_camera=True)
        self.assertIsNone(same_person.same_speaker(other, self.dir))

    def test_the_guide_of_the_speaker_is_a_man(self):
        look = NS(speaker_on_camera=True, visual_prompt="Photo of an Iranian woman with a headscarf. She smiles.")
        self.assertIsNone(same_person.guide_of(look))
        self.assertIsNone(same_person.guide_of(NS(speaker_on_camera=True, visual_prompt="Close-up of a sprinkler.")))
        self.assertTrue(same_person.SPEAKER_GUIDE.is_file())

    def test_when_it_fails_the_scene_is_drawn_the_usual_way(self):
        client, two = Client(), self.scene(2, MAN + " He kneels.", speaker_on_camera=True)
        with mock.patch.object(same_person, "shooter", side_effect=RuntimeError("نشد")), \
                mock.patch.object(tasks, "patch_workflow", return_value={"17": {"inputs": {"width": 480, "height": 832}}}):
            self.assertTrue(Path(self.draw(two, client)).is_file())
