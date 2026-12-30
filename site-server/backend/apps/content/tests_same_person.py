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

    def test_a_movement_with_a_wrong_pose_is_drawn_again_closer_to_its_guide(self):
        from services.ai.prompts import moves
        from services.video import pose_check

        text = f"{moves._MAN} {next(m for m in moves.MOVES if m[4] == 'doorchest')[3]}, {moves._LOOK}."
        self.one.visual_prompt = f"{moves._MAN} {moves.MOVES[7][3]}, {moves._LOOK}."                # همان مرد در حرکتِ دیگر
        self.one.save()
        for film, start in ((2, same_person.MOVE_DENOISE), (3, moves.GUIDE_DENOISE)):
            if film == 3:
                self.script.segments.update(status="PENDING")                        # بی صحنهٔ آماده: راهِ معمولیِ راهنما
            client, scene = Client(), self.scene(film, text)
            with mock.patch.object(pose_check, "measure", side_effect=[{"worst": 75.0, "part": "upper_arm_1"}, {"worst": 9.0, "part": "shin_0"}]) as seen:
                self.draw(scene, client)
            self.assertEqual([g["2"]["inputs"]["denoise"] for g in client.sent], [start, round(start - 0.08, 2)])
            self.assertTrue(str(seen.call_args.args[0]).endswith(f"anchor_{film}_guide.png"))


def body(dx=0.0, arm=0.0):
    """هفده نقطهٔ تنِ یک آدمِ ایستاده در عکسِ ۴۸۰×۸۳۲؛ dx جابه‌جایی، arm بالا آوردنِ دست‌ها."""
    pts = [(207, 117), (216, 101), (189, 116), (247, 107), (180, 142), (318, 206), (159, 216), (330, 300 - arm), (150, 300 - arm), (335, 380 - 2 * arm), (145, 380 - 2 * arm),
           (290, 400), (190, 400), (290, 560), (190, 560), (290, 720), (190, 720)]
    return [[x + dx, y, 0.9] for x, y in pts]


class SameFace(TestCase):
    """چهرهٔ صحنهٔ آماده روی قابِ تازه؛ فقط وقتی بدن همان می‌ماند."""

    CAPS = {"comfy_models": {"unet": ["flux-2-klein-4b-fp8.safetensors"], "clip": ["qwen_3_4b_fp8_mixed.safetensors"]}}

    def run_it(self, after, caps=None):
        """یک بار ``same_face`` با سیستمِ پردازشِ ساختگی. خروجی: (نتیجه، رنگِ عکس، گراف‌های فرستاده‌شده، اندازهٔ سر)."""
        from apps.thumbs import aibg
        from services.video import pose_check

        sent = []

        class Klein:
            """به‌جای ComfyUI: عکسِ سبز می‌دهد."""

            def upload_image(self, path):
                """نامِ فایل."""
                return Path(path).name

            def generate(self, graph, out_dir, filename):
                """عکسِ سبز در اندازهٔ خواسته‌شده."""
                sent.append(graph)
                Image.new("RGB", (graph["7"]["inputs"]["width"], graph["10"]["inputs"]["height"]), (0, 128, 0)).save(Path(out_dir) / filename)
                return Path(out_dir) / filename

        with tempfile.TemporaryDirectory() as d:
            kept, drawn = Path(d) / "person_1.png", Path(d) / "anchor_2.png"
            Image.new("RGB", (480, 832), (200, 0, 0)).save(kept)
            Image.new("RGB", (480, 832), (0, 0, 200)).save(drawn)
            people = lambda pics, store=None: [[body()], after if Path(pics[0]) == drawn else [body()]]      # noqa: E731
            with mock.patch.object(aibg, "node_caps", return_value=self.CAPS if caps is None else caps), mock.patch.object(pose_check, "people", people):
                done = same_person.same_face(Klein(), kept, drawn, seed=5)
            head = drawn.with_name("anchor_2_head.png")
            with Image.open(drawn) as im:
                self.assertEqual(im.size, (480, 832))
                return done, im.getpixel((5, 5)), sent, Image.open(head).size if head.is_file() else None

    def test_the_face_is_changed_and_the_size_stays(self):
        done, colour, sent, head = self.run_it([body(arm=4)])
        self.assertEqual((done, colour, head), (True, (0, 128, 0), (768, 768)))
        self.assertEqual((sent[0]["7"]["inputs"]["width"], sent[0]["10"]["inputs"]["height"]), (768, 1344))
        self.assertEqual((sent[0]["20"]["inputs"]["image"], sent[0]["30"]["inputs"]["image"]), ("anchor_2.png", "anchor_2_head.png"))
        self.assertIn("Change only the head", sent[0]["4"]["inputs"]["text"])

    def test_a_changed_body_a_second_person_or_nobody_is_refused(self):
        for after in ([body(arm=80)], [body(), body(dx=100)], []):
            done, colour, sent, _head = self.run_it(after)
            self.assertEqual((done, colour, len(sent)), (False, (0, 0, 200), 1))

    def test_without_the_model_nothing_happens(self):
        self.assertEqual(self.run_it([body()], caps={})[:3], (False, (0, 0, 200), []))

    def test_every_link_of_the_graph_exists(self):
        from services.comfyui.workflows import load_workflow

        graph, manifest = load_workflow("flux2_face", "v1")
        self.assertTrue(all(v[0] in graph for n in graph.values() for v in n["inputs"].values() if isinstance(v, list)))
        pairs = [p for v in manifest["inputs"].values() for p in (v if isinstance(v[0], list) else [v])]
        self.assertTrue(all(field in graph[node]["inputs"] for node, field in pairs))


ATHLETE = "An athlete wearing a sports t-shirt and long training trousers"
LOOK = "a 30-year-old Iranian man with short black hair and a trimmed beard, a navy sports t-shirt, gray training trousers and white sports shoes"


class TheCastOfAFilm(TestCase):
    """یک نفر در همهٔ صحنه‌های خودش یک جملهٔ ظاهر دارد، و صحنهٔ بی‌راهنما از روی عکسِ آمادهٔ او کشیده می‌شود."""

    def scenes(self):
        """سناریوی واقعیِ «سه عادت برای خوابِ بهتر» (۴۶)، کوتاه‌شده."""
        return [{"visual_prompt": f"{ATHLETE} checks the time on their watch before getting into bed, soft natural light"}, {"visual_prompt": f"{ATHLETE} sits cross-legged in a dimly lit room, eyes closed"},
                {"visual_prompt": "Close-up of a glass of water on a table"}, {"visual_prompt": "A 30-year-old woman, wearing a headscarf and a loose blouse, smiles gently at the camera in a bright gym."}]

    def test_one_look_in_every_scene_of_the_same_person(self):
        from services.ai.prompts import cast

        scenes, asked = self.scenes(), []
        people = [{"short": "the man", "look": LOOK + ".", "phrases": [ATHLETE], "scenes": [1, 2, 3, 9]}, {"short": "the woman", "look": "a woman with a beige headscarf and a long blue tunic", "scenes": [4]}]
        self.assertEqual(cast.fix(scenes, lambda text: asked.append(text) or {"people": people}), 2)
        self.assertIn("4. A 30-year-old woman", asked[0])
        self.assertEqual(scenes[0]["visual_prompt"], f"Candid photo of {LOOK}. The man checks the time on their watch before getting into bed, soft natural light")
        self.assertEqual(scenes[2:], self.scenes()[2:])                              # صحنهٔ بی‌آدم و آدمِ یک‌باره دست نمی‌خورند
        look = {same_person.scene_state.person_look(NS(visual_prompt=s["visual_prompt"], speaker_on_camera=False)) for s in scenes[:2]}
        self.assertEqual(look, {f"Candid photo of {LOOK}"})

    def test_what_the_person_does_is_never_lost(self):
        from services.ai.prompts import cast

        coach = "A 40-year-old male coach, wearing a grey polo shirt and dark training trousers"
        self.assertEqual(cast._short_name(f"{coach}, slowly adjusts a dumbbell in a gym. Warm light.", [coach, "the person is wearing a sports t-shirt"], "the coach"), "the coach slowly adjusts a dumbbell in a gym. Warm light.")
        whole = "A young man in a grey t-shirt, tying his running shoes at dawn in a quiet park"      # مدل کارِ او را هم جزوِ شرح نوشت
        self.assertEqual(cast._short_name(whole + ". Soft light.", [whole + "."], "the man"), whole + ". Soft light.")
        scenes = [{"visual_prompt": f"{ATHLETE} {x}, no logos, the person is wearing a sports t-shirt and long training trousers, fully clothed, modest."} for x in ("drinks a glass of water", "reads a book in bed")]
        cast.apply(scenes, [{"short": "the man", "look": LOOK, "phrases": ["the person is wearing a sports t-shirt and long training trousers", ATHLETE], "scenes": [1, 2]}])
        self.assertEqual(scenes[1]["visual_prompt"], f"Candid photo of {LOOK}. The man reads a book in bed, no logos, fully clothed, modest.")

    def test_a_film_without_a_returning_person_or_a_broken_answer_stays_as_it_was(self):
        from services.ai.prompts import cast, moves

        scenes = self.scenes()
        self.assertEqual(cast.fix(scenes, lambda text: {"people": [{"look": "یک مرد", "scenes": [1, 2]}, {"look": LOOK, "scenes": [1]}]}), 0)
        self.assertEqual(cast.fix(scenes, mock.Mock(side_effect=RuntimeError("نشد"))), 0)
        self.assertEqual(scenes, self.scenes())
        never, move = mock.Mock(), f"{moves._MAN} {moves.MOVES[7][3]}, {moves._LOOK}."
        self.assertEqual(cast.fix([{"visual_prompt": move}, {"visual_prompt": move}, {"visual_prompt": "Close-up of a sprinkler."}], never), 0)      # حرکتِ فهرست ظاهرِ خودش را دارد
        never.assert_not_called()
        self.assertEqual((cast.valid({"people": []})[0], cast.valid({"people": ["x"]})[0], cast.valid([])[0]), (True, False, False))


class NewSceneOfTheSamePerson(SamePerson):
    """صحنهٔ بی‌راهنمای همان آدم."""

    def test_a_scene_without_a_guide_is_drawn_from_the_finished_picture(self):
        from apps.thumbs import aibg
        from services.video import pose_check

        sent = []

        class Klein(Client):
            """عکسِ سبز در اندازهٔ خواسته‌شده."""

            def generate(self, graph, out_dir, filename):
                """گراف را نگه می‌دارد و عکسِ سبز می‌دهد."""
                sent.append(graph)
                Image.new("RGB", (graph["7"]["inputs"]["width"], graph["7"]["inputs"]["height"]), (0, 128, 0)).save(Path(out_dir) / filename)
                return Path(out_dir) / filename

        two = self.scene(2, MAN + " He drinks a glass of water in a sunny kitchen.")
        with mock.patch.object(aibg, "node_caps", return_value=SameFace.CAPS), mock.patch.object(pose_check, "people", return_value=[[body()]]):
            with Image.open(self.draw(two, Klein())) as im:
                self.assertEqual((im.size, im.getpixel((5, 5))), ((480, 832), (0, 128, 0)))
        text = sent[0]["4"]["inputs"]["text"]
        self.assertEqual((sent[0]["20"]["inputs"]["image"], sent[0]["30"]["inputs"]["image"]), ("anchor_2_upper.png", "anchor_2_head.png"))
        with Image.open(self.dir / "anchor_2_upper.png") as upper:                     # پاها به مدل نشان داده نمی‌شود؛ حالتِ بدنِ صحنهٔ قبل می‌آمد
            self.assertLess(upper.height, 832 * 0.6)
        self.assertIn("glass of water", text)
        self.assertEqual(text.count("short beard"), 1)
        self.assertTrue((self.dir / "person_2.png").is_file())
        with mock.patch.object(aibg, "node_caps", return_value={}):
            self.assertIsNone(same_person.in_new_scene(Klein(), two, self.dir, "x", seed=1))


class ReferenceFace(SamePerson):
    """چهرهٔ مرجع: عکسِ آرامِ آدمِ فیلم، پیش از صحنهٔ اول."""

    HE = "Candid photo of a 60-year-old Iranian man with a grey mustache, green shirt."

    def film(self, *texts, **more):
        """صحنه‌های ۲ به بعد با همین متن‌ها."""
        return [self.scene(n, f"{self.HE} {t}", **more) for n, t in enumerate(texts, 2)]

    def make(self, scene):
        """یک صحنه را می‌سازد. خروجی: گراف‌هایی که به سیستمِ پردازش رفت."""
        from apps.thumbs import aibg
        from services.video import pose_check

        sent = []

        class Klein(Client):
            """عکسِ سبز در اندازهٔ خواسته‌شده؛ چهرهٔ مرجع آبی است."""

            def generate(self, graph, out_dir, filename):
                """گراف را نگه می‌دارد و عکس می‌دهد."""
                sent.append(graph)
                size = graph["7"]["inputs"] if "7" in graph and "width" in graph["7"]["inputs"] else {"width": 480, "height": 832}
                Image.new("RGB", (size["width"], size["height"]), (0, 0, 200) if "20" not in graph else (0, 128, 0)).save(Path(out_dir) / filename)
                return Path(out_dir) / filename

        with mock.patch.object(aibg, "node_caps", return_value=SameFace.CAPS), mock.patch.object(pose_check, "people", return_value=[[body()]]), mock.patch.object(pose_check, "look", return_value=None):
            self.draw(scene, Klein())
        return sent

    def test_the_first_scene_is_already_drawn_from_a_calm_picture_and_it_is_drawn_once(self):
        """آزمون: صحنهٔ اول هم از روی عکسِ آرامِ مرجع کشیده می‌شود و آن عکس فقط یک بار ساخته می‌شود."""
        two, three = self.film("He wipes sweat from his forehead, tired and frowning, his shirt covered with dirt.", "He smiles in a greenhouse.")
        sent = self.make(two)
        self.assertEqual(len(sent), 2)
        said = sent[0]["4"]["inputs"]["text"]
        self.assertNotIn("20", sent[0])
        self.assertIn("a 60-year-old Iranian man with a grey mustache", said)
        self.assertIn("calm friendly face", said)
        for of_the_scene in ("dirt", "sweat", "frowning", "Photo of Candid"):
            self.assertNotIn(of_the_scene, said)
        self.assertIn("frowning", sent[1]["4"]["inputs"]["text"])
        with Image.open(self.dir / "anchor_2_upper.png") as model:                    # صحنه از روی چهرهٔ مرجع کشیده شد
            self.assertEqual(model.convert("RGB").getpixel((5, 5)), (0, 0, 200))
        self.script.segments.filter(index=2).update(status="DONE")
        self.assertEqual(len(self.make(three)), 1)                                     # صحنهٔ بعد همان چهره را برمی‌دارد، نه صحنهٔ خاکی را
        with Image.open(self.dir / "anchor_3_upper.png") as model:
            self.assertEqual(model.convert("RGB").getpixel((5, 5)), (0, 0, 200))

    def test_no_reference_face_for_one_scene_an_old_film_or_a_guided_move(self):
        """آزمون: تک‌صحنه، فیلمِ قدیمی و حرکتِ راهنمادار چهرهٔ مرجع نمی‌گیرند."""
        from services.ai.prompts import moves

        alone = self.scene(2, "Candid photo of a young woman with a white headscarf. She reads.")
        self.assertFalse(any("calm friendly face" in str(g) for g in self.make(alone)))
        old = self.scene(3, MAN + " He drinks water.")                                 # صحنهٔ ۱ همین مرد آماده است
        self.assertFalse(any("calm friendly face" in str(g) for g in self.make(old)))
        with mock.patch.object(moves, "guide_for", side_effect=lambda text: "guide.jpg" if "squat" in text else None):
            four, _five = self.scene(4, f"{self.HE} He rests."), self.scene(5, f"{self.HE} He does a squat.")
            self.assertFalse(any("calm friendly face" in str(g) for g in self.make(four)))


class ShotSize(TestCase):
    """«نمای نزدیک» واقعاً نزدیک، و آدمِ اصلی میانِ آدم‌های پس‌زمینه."""

    LOOK = "a 60-year-old Iranian man with a grey mustache, wearing a green shirt, dark trousers and black shoes"

    def test_the_size_of_the_shot_is_said_first_and_plainly(self):
        """اندازه از متن خوانده می‌شود؛ متنی که اندازه نمی‌گوید جمله‌ای نمی‌گیرد."""
        from services.video import framing

        said = {"Waist-up shot of the man holding a pot": "waist", "Close-up shot of the man's hands digging": "hands", "Close-up shot of the man looking at a leaf": "close",
                "Over-the-shoulder shot of the man watering": "shoulder", "Wide shot of the man in a market": "wide", "The man walks in a park": ""}
        self.assertEqual({text: framing.kind(text) for text in said}, said)
        self.assertIn("outside the picture", framing.sentence("a close-up of her"))
        self.assertEqual(framing.sentence("He walks."), "")

    def test_clothes_outside_the_picture_are_not_named(self):
        """شلوار و کفش در نمای نزدیک گفته نمی‌شود، وگرنه مدل برای نشان دادنشان تمام‌قد می‌کشد؛ در نمای باز می‌ماند."""
        from services.video import framing

        self.assertEqual(framing.look(self.LOOK, "Waist-up shot of the man"), "a 60-year-old Iranian man with a grey mustache, wearing a green shirt")
        self.assertEqual(framing.look(self.LOOK, "Wide shot of the man"), self.LOOK)
        self.assertEqual(framing.look("jeans", "close-up"), "jeans")

    def test_the_main_person_of_a_crowded_picture(self):
        """آدم‌های کوچکِ پس‌زمینه کنار گذاشته می‌شوند؛ دو نفرِ هم‌اندازه یعنی معلوم نیست چه کسی."""
        from services.video import pose_match

        big, small = body(), [[x / 4, y / 4, c] for x, y, c in body()]
        self.assertIs(pose_match.leading([small, big, small]), big)
        self.assertIs(pose_match.leading([big]), big)
        self.assertIsNone(pose_match.leading([big, body()]))
        self.assertIsNone(pose_match.leading([]))
