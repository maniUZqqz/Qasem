"""آزمونِ «عکسِ شروع همان حالتِ راهنما را دارد؟»: مقایسهٔ زاویه‌ها و ساختِ دوبارهٔ حالتِ غلط."""
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from services.video import pose_check, pose_match

#: تنِ ایستاده: دستِ راستِ بیننده بالا روی چهارچوب، دستِ دیگر پایین (شمارهٔ نقطه: x، y)
STAND = {5: (60, 60), 6: (30, 60), 7: (64, 85), 8: (8, 66), 9: (66, 110), 10: (4, 38), 11: (55, 110), 12: (35, 110), 13: (56, 145), 14: (34, 145), 15: (57, 180), 16: (30, 178)}


def body(**moved):
    """۱۷ نقطه با اطمینانِ کامل؛ moved: p8=(x, y) نقطهٔ جابه‌جاشده."""
    spots = {**STAND, **{int(k[1:]): v for k, v in moved.items()}}
    return [[*spots.get(i, (45, 30)), 0.9] for i in range(17)]


class Compare(SimpleTestCase):
    def test_the_same_pose_passes_and_a_dropped_elbow_does_not(self):
        self.assertLess(pose_match.compare(body(), body(p8=(9, 70), p10=(3, 42)))["worst"], 15)
        lean = pose_match.compare(body(), body(p8=(22, 88), p10=(12, 66)))           # فیلمِ ۵۶: آرنج پایین افتاد و کشش شد «تکیه به در»
        self.assertGreater(lean["worst"], pose_check.LIMIT)
        self.assertTrue(lean["part"].startswith("upper_arm"))

    def test_left_and_right_may_be_swapped_in_a_side_view(self):
        turned = body()
        for a, b in ((5, 6), (7, 8), (9, 10), (11, 12), (13, 14), (15, 16)):
            turned[a], turned[b] = turned[b], turned[a]
        self.assertLess(pose_match.compare(body(), turned)["worst"], 5)

    def test_unseen_limbs_are_not_judged(self):
        hidden = [[x, y, 0.0] for x, y, _c in body()]
        self.assertIsNone(pose_match.compare(body(), hidden))


class DrawAgain(SimpleTestCase):
    def shoot(self, *found):
        """هر سنجش یکی از found را می‌دهد؛ خروجی: (عکسِ پذیرفته، ساخت‌ها)."""
        made = []

        def draw(prompt, n, less):
            made.append((n, less))
            return Path(f"p{n}.png")

        with mock.patch.object(pose_check, "measure", side_effect=[f and {"worst": f, "part": "x"} for f in found]):
            return pose_check.matched(draw, "guide.png")("p", 0).name, made

    def test_a_wrong_pose_is_drawn_again_closer_to_the_guide(self):
        self.assertEqual(self.shoot(75.0, 12.0), ("p1.png", [(0, 0.0), (1, 0.08)]))
        self.assertEqual(self.shoot(12.0), ("p0.png", [(0, 0.0)]))

    def test_the_closest_picture_stays_when_none_is_right(self):
        self.assertEqual(self.shoot(75.0, 48.0, 60.0)[0], "p1.png")

    def test_no_measure_no_second_drawing(self):
        self.assertEqual(self.shoot(None), ("p0.png", [(0, 0.0)]))
        self.assertEqual(self.shoot(75.0, None)[0], "p0.png")

    def test_without_a_ready_server_nothing_is_measured(self):
        with mock.patch("services.video.autofix.available", return_value=False):
            self.assertIsNone(pose_check.measure("a.png", "b.png"))


class SmallOnTheWay(SimpleTestCase):
    """عکسِ وارسی سبک به سیستمِ پردازش می‌رود (خطِ کند، ۱۴۰۵/۱۰/۱۰)."""

    def test_one_picture_travels_as_a_small_clip_of_two_frames(self):
        import tempfile
        from types import SimpleNamespace

        from PIL import Image

        sent = {}

        def enqueue(kind, payload, files, **_k):
            """کلیپِ فرستاده‌شده را می‌سنجد و بعد کار را می‌اندازد."""
            clip = Path(files["clip.mp4"])
            sent.update(size=clip.stat().st_size, frames=len(pose_check._run([pose_check.FFMPEG, "-v", "error", "-i", str(clip), "-f", "framemd5", "-"]).stdout.split("\n0,")) - 1)
            raise RuntimeError("enough")

        with tempfile.TemporaryDirectory() as d:
            photo = Path(d) / "a.png"
            Image.effect_noise((832, 1472), 24).convert("RGB").save(photo)
            with mock.patch("services.video.autofix.available", return_value=True), mock.patch("apps.compute.services.enqueue", side_effect=enqueue):
                self.assertIsNone(pose_check.look([photo]))
            old = Path(d) / "old.mp4"
            pose_check._run([pose_check.FFMPEG, "-y", "-loop", "1", "-framerate", "16", "-t", "0.125", "-i", str(photo), "-c:v", "libx264", "-crf", "8", "-g", "1", "-pix_fmt", "yuv420p", str(old)])
            self.assertLess(sent["size"] * 2, old.stat().st_size)
        self.assertEqual(sent["frames"], 2)


class Held(SimpleTestCase):
    """گوینده می‌گوید «نگه دارید»: سر یا دست نباید وسطِ کلیپ به حالتِ عادی برگردد (فیلمِ ۵۶)."""

    def film(self, change, at=30, frames=80):
        """کلیپی که از قابِ at به بعد نقطه‌هایش عوض می‌شود."""
        eyes = {"p0": (45, 42), "p1": (49, 33), "p2": (40, 38)}                        # سرِ خم: خطِ چشم‌ها شیب دارد
        rows = [{"people": [{"box": [0, 0, 90, 200], "score": 0.9, "kp": body(**{**eyes, **(change if i >= at else {})}) + [[0, 0, 0.0]] * 116}],
                 "faces": [], "objects": [], "flow": {"bad": 0.0}} for i in range(frames)]
        return {"fps": 16, "width": 90, "height": 200, "frames": rows}

    def plan(self, change, hold=True, need=4.8, at=30):
        from services.video import guard_core as core

        return core.plan_repair(core.analyze(self.film(change, at), hold=hold), need_seconds=need)

    def test_a_straightened_head_is_made_again(self):
        straight = {"p1": (49, 35), "p2": (40, 35)}
        found = self.plan(straight)
        self.assertEqual((found.action, found.kinds), ("REGENERATE", ["pose"]))
        self.assertEqual(self.plan(straight, hold=False).action, "ACCEPT")            # بیرون از حرکت‌های «نگه دارید» سر آزاد است
        self.assertEqual(self.plan({}).action, "ACCEPT")

    def test_the_wrong_end_is_cut_when_the_voice_is_short(self):
        self.assertEqual(self.plan({"p1": (49, 35), "p2": (40, 35)}, need=2.5, at=55).action, "TRIM")
        self.assertEqual(self.plan({"p1": (49, 35), "p2": (40, 35)}, at=55).action, "REGENERATE")      # گفتار تا آخر است: بریدن جا ندارد

    def test_an_arm_that_leaves_the_door_frame_is_seen(self):
        self.assertEqual(self.plan({"p8": (28, 92), "p10": (27, 120)}).action, "REGENERATE")

    def test_only_the_held_movements_are_judged(self):
        from services.ai.prompts import moves

        said = {m[4]: moves.held(f"{moves._MAN} {m[3]}, {moves._LOOK}") for m in moves.MOVES}
        self.assertTrue(said["neck"] and said["doorchest"] and said["plank"])
        self.assertFalse(said["squat"] or said["circles"] or said["twist"] or moves.held("a quiet park"))


#: آدمِ ایستادهٔ بزرگ‌تر برای شمردنِ دست‌ها (تنه ۲۰۰ پیکسل)
def tall(scale=4, dx=0):
    """نقطه‌های همان تنِ ایستاده، بزرگ‌شده و جابه‌جاشده."""
    return [[x * scale + dx, y * scale, c] for x, y, c in body()]


def hand(x, y, size=50, sure=0.6):
    """کادرِ یک دست."""
    return [x - size // 2, y - size // 2, x + size // 2, y + size // 2, sure]


class HandCount(SimpleTestCase):
    """دستِ سوم در عکس (مردِ گلدان‌به‌دستِ InstAI و مردِ بندِ کفش در فیلمِ ۳۴)."""

    def extra(self, hands, *people):
        """شمارِ دستِ اضافه برای این آدم‌ها."""
        return pose_match.extra_hands([{"kp": kp} for kp in people or (tall(),)], hands)

    def test_two_hands_are_right_and_a_third_is_not(self):
        self.assertEqual(self.extra([hand(260, 440), hand(20, 150)]), 0)
        self.assertEqual(self.extra([hand(260, 440)]), 0)
        self.assertEqual(self.extra([hand(260, 440), hand(20, 150), hand(150, 300)]), 1)

    def test_doubtful_small_and_repeated_boxes_are_not_hands(self):
        two = [hand(260, 440), hand(20, 150)]
        self.assertEqual(self.extra([*two, hand(150, 300, sure=0.3)]), 0)
        self.assertEqual(self.extra([*two, hand(400, 300, size=12)]), 0)                       # دستِ آدم‌های پس‌زمینه
        self.assertEqual(self.extra([*two, hand(262, 442, size=30, sure=0.4)]), 0)              # همان دست، کادرِ کوچک‌تر
        clasped = [hand(100, 300), hand(150, 300), [70, 270, 180, 330, 0.5]]
        self.assertEqual(self.extra(clasped), 0)                                             # دو دستِ به‌هم‌چسبیده و کادرِ هر دو با هم

    def test_two_people_have_four_hands_and_a_crowd_does_not_count(self):
        four = [hand(260, 440), hand(20, 150), hand(660, 440), hand(420, 150)]
        self.assertEqual(self.extra(four, tall(), tall(dx=400)), 0)
        self.assertEqual(self.extra(four[:3], tall(), tall(scale=1, dx=500)), 1)
        self.assertIsNone(self.extra(four, [[x, y, 0.0] for x, y, _c in tall()]))
        self.assertIsNone(pose_match.extra_hands([], four))

    def test_the_hands_of_a_smaller_neighbour_are_his_own(self):
        """مربیِ ایستاده کنارِ ورزشکارِ نشسته (فیلمِ ۱۸): چهار دستِ درست، نه دو دستِ اضافه؛ دستِ سومِ خودِ مربی هنوز دیده می‌شود."""
        coach, other = tall(), [[x * 2 + 500, y * 2 + 300, c] for x, y, c in body()]
        four = [hand(260, 440), hand(20, 150), hand(632, 520), hand(508, 376)]
        self.assertEqual(self.extra(four, coach, other), 0)
        self.assertEqual(self.extra([*four, hand(150, 300)], coach, other), 1)

    def draws(self, *counts):
        """هر عکس یکی از counts دستِ اضافه دارد؛ خروجی: (عکسِ پذیرفته، دانه‌ها)."""
        made = []

        def draw(prompt, n):
            made.append(n)
            return Path(f"p{n}.png")

        with mock.patch.object(pose_check, "look", side_effect=[None if c is None else [{"n": c}] for c in counts]), \
                mock.patch.object(pose_check, "extra_hands", side_effect=lambda f: f["n"]):
            return pose_check.natural(draw)("p", 0).name, made

    def test_a_third_hand_is_drawn_again(self):
        self.assertEqual(self.draws(0), ("p0.png", [0]))
        self.assertEqual(self.draws(1, 0), ("p1.png", [0, 1]))
        self.assertEqual(self.draws(2, 1, 1), ("p1.png", [0, 1, 2]))                            # هیچ‌کدام پاک نشد: کمترین
        self.assertEqual(self.draws(None), ("p0.png", [0]))                                     # نودِ توانا نیست: همان عکسِ اول
        self.assertEqual(self.draws(1, None, 0), ("p2.png", [0, 1, 2]))                         # نشمردنی بعد از عکسِ خراب: باز هم گشته می‌شود
        self.assertEqual(self.draws(1, None, 2), ("p1.png", [0, 1, 2]))

    def test_a_hand_away_from_its_own_wrist_is_a_third_one(self):
        """هر دو مچ زیرِ چانه و انگشت‌ها روی زانو: دست‌های چسبیده یک کادرند و شمارنده «دو دست» می‌گوید."""
        def person(away, sure=0.8):
            """تنِ ایستاده با ۱۳۳ نقطه؛ دستِ چپ به اندازهٔ away دورتر از مچِ خودش."""
            kp = tall() + [[0, 0, 0.0]] * (91 - len(tall()))
            for wrist, dx in ((9, away), (10, 0)):
                kp += [[kp[wrist][0] + dx + n, kp[wrist][1] + 30, sure] for n in range(21)]
            return kp

        two = [hand(260, 440), hand(20, 150)]
        self.assertEqual(self.extra(two, person(200)), 1)
        self.assertEqual(self.extra(two, person(40)), 0)
        self.assertEqual(self.extra(two, person(200, sure=0.2)), 0)                             # دستِ نامطمئن حرفی نمی‌زند

    def test_a_movement_with_a_third_hand_is_refused_too(self):
        seen = [{"people": [{"kp": tall()}]}, {"people": [{"kp": tall()}], "hands": [hand(260, 440), hand(20, 150), hand(150, 300)]}]
        with mock.patch.object(pose_check, "look", return_value=seen):
            self.assertEqual(pose_check.measure("g.png", "p.png")["part"], "a hand too many")
        seen[1].pop("hands")                                                                  # شمارنده روی آن سیستم نیست
        with mock.patch.object(pose_check, "look", return_value=seen):
            self.assertLess(pose_check.measure("g.png", "p.png")["worst"], 1)


class ClipOfAPerson(SimpleTestCase):
    """سرِ بیرون‌رفته از قاب و دستِ سومِ وسطِ کلیپ."""

    def film(self, head_out=(), more=(), frames=81, top=40, every=16):
        """کلیپ؛ head_out: فریم‌هایی که سر بیرون است؛ more: نمونه‌هایی که سه دست دارند."""
        out = []
        for i in range(frames):
            kp, box = [list(q) for q in tall()] + [[0, 0, 0.0] for _ in range(116)], [0, top, 300, 780]
            if i in head_out:
                kp[0][2], box[1] = 0.1, 0
            f = {"people": [{"box": box, "score": 0.9, "kp": kp}], "faces": [], "objects": [], "flow": {"bad": 0.0}}
            if i % every == 0:
                f["hands"] = [hand(260, 440), hand(20, 150)] + ([hand(150, 300)] if i in more else [])
            out.append(f)
        return {"fps": 16.0, "width": 480, "height": 832, "frames": out}

    def plan(self, **kw):
        """تصمیمِ نگهبان برای این کلیپ."""
        from services.video import guard_core

        return guard_core.plan_repair(guard_core.analyze(self.film(**kw)))

    def test_a_head_that_leaves_the_picture_means_a_new_clip(self):
        plan = self.plan(head_out=range(30, 60))
        self.assertEqual((plan.action, plan.kinds), ("REGENERATE", ["head"]))
        self.assertEqual(self.plan(head_out=range(60, 81)).action, "TRIM")                      # ته کلیپ: بریدن کافی است
        self.assertEqual(self.plan(head_out=range(0, 81)).action, "ACCEPT")                      # نمایی که از اول سر ندارد
        self.assertEqual(self.plan(head_out=range(30, 33)).action, "ACCEPT")

    def test_a_body_without_its_head_is_no_person_any_more(self):
        """دوربین جلو رفت، سر بیرون افتاد و موتور دیگر «آدم» ندید (نمای ۳۵ ِ فیلمِ آزمایشیِ InstAI)؛ آدمی که از کنارِ قاب بیرون می‌رود این نیست."""
        from services.video import guard_core

        for top, up, action in ((0, 60, "REGENERATE"), (40, 0, "ACCEPT")):
            film = self.film(top=top)
            for i, f in enumerate(film["frames"]):
                for q in f["people"][0]["kp"][:17]:
                    q[1] -= up * min(i, 20) / 10
                if i > 20:
                    f["people"] = []
            self.assertEqual(guard_core.plan_repair(guard_core.analyze(film)).action, action)

    def test_a_speaker_who_slides_out_of_the_side_is_no_good(self):
        """نیمی از صورتِ گوینده از کنارِ قاب بریده شد (نمای ۲۰۱ ِ «دفترچهٔ سینا»)؛ کمی جابه‌جا شدن، گذشتن در نمای باز و پشت کردن ایراد نیست."""
        from services.video import guard_core

        for face, last, turn, found in ((124, 560, False, True), (124, 430, False, True), (124, 330, False, False), (40, 560, False, False), (124, 300, True, False)):
            film = {"fps": 16.0, "width": 480, "height": 832, "frames": []}
            for i in range(81):
                mid = 240 + min(20, max(0, i - 40)) / 20 * (last - 240)
                seen = mid - face / 2 < 460 and not (turn and i > 60)          # چهره‌ای که کامل بیرون رفت دیگر پیدا نمی‌شود
                film["frames"].append({"people": [], "faces": [{"box": [mid - face / 2, 100, min(480, mid + face / 2), 100 + face]}] if seen else [], "objects": [], "flow": {"bad": 0.0}})
            report = guard_core.analyze(film)
            self.assertEqual(any(w["acting"] and w["kind"] == "head" for w in report["windows"]), found, (face, last, turn))
            if found:
                self.assertEqual([guard_core.plan_repair(report, need_seconds=s).action for s in (0, 5)], ["TRIM", "REGENERATE"])

    def test_a_third_hand_in_the_middle_is_rebuilt(self):
        plan = self.plan(more=(32, 48))
        self.assertEqual((plan.action, plan.kinds), ("REBUILD", ["more_hands"]))
        self.assertEqual(self.plan(more=(32,)).action, "ACCEPT")                                # یک نمونهٔ تنها خطای مدل است
        self.assertEqual(self.plan(more=range(0, 81)).action, "ACCEPT")                         # عکسِ شروع خودش چنین است: ساختِ دوباره کمکی نمی‌کند

    def test_the_camera_is_told_to_keep_the_head(self):
        from services.video import framing

        self.assertIn("whole head", framing.gentle("slow push-in", "The man waters a pot"))
        self.assertEqual(framing.gentle("slow push-in", "Close-up of the man's hands in the soil"), "slow push-in")
        self.assertEqual(framing.gentle("slow push-in", "A sprinkler on green grass"), "slow push-in")
        once = framing.gentle("slow push-in", "The man waters a pot")
        self.assertEqual(framing.gentle(once, "The man waters a pot"), once)

    def test_a_thing_in_the_hand_stays_the_same_thing(self):
        """دفترچه‌ای که وسطِ کلیپ گوشی شد: گفته می‌شود همان می‌ماند؛ چیزِ روی میز، نبودنِ چیز و کاری که شکلِ آن را عوض می‌کند دست نمی‌خورد."""
        from services.video import framing

        said = framing.kept("he nods slowly", "The first man reaches out to take a notebook from the second man")
        self.assertIn("the notebook they hold stays the same notebook", said)
        self.assertEqual(framing.kept(said, "The first man takes a notebook"), said)                       # یک بار
        self.assertIn("same phone", framing.kept("she smiles", "A woman looks at her phone on a sofa"))
        self.assertIn("same mug", framing.kept("she smiles", "A woman holding a large white mug by the window"))
        for scene in ("A man at a desk with a book on it", "A man stretches his neck", "A woman opens a box", "He looks at a card on the wall", "He holds a glass full of water and drinks",
                      "He takes a bottle and pours milk"):
            self.assertEqual(framing.kept("he smiles", scene), "he smiles", scene)

    def test_a_hand_on_another_person_is_two_people_without_a_long_arm(self):
        """«دست روی شانهٔ او» دستِ سوم می‌کشید؛ عکس و حرکت هر دو همان متنِ تازه را می‌گیرند."""
        from services.video import framing

        self.assertIn("stand face to face, seen from the side, and shake hands, smiling", framing.touching("The first man puts a hand on the second man's shoulder, smiling."))
        self.assertIn("their arms relaxed at their sides", framing.scene("The woman rests her hand on the man's shoulder."))
        self.assertEqual(framing.touching("The coach places one hand on the bar."), "The coach places one hand on the bar.")

    def test_a_barbell_is_drawn_whole_in_a_wide_picture(self):
        """هالتر در نمای نزدیک دو تکه کشیده می‌شد (۵ عکس از ۶)؛ در نمای باز با جملهٔ «یک میلهٔ راست» درست می‌آید."""
        from services.video import framing

        text = "Waist-up shot. A man lifts a heavy barbell in a gym"
        self.assertTrue(framing.barbell(text))
        self.assertEqual(framing.kind(text), "wide")
        self.assertIn("one single straight steel bar", framing.scene(text))
        self.assertFalse(framing.barbell("A man looks at a barbell on the floor of a gym"))
        self.assertNotIn("steel bar", framing.scene("Waist-up shot. A man lifts a dumbbell"))

    def test_hair_does_not_move_under_a_headscarf(self):
        """برای زنِ باحجاب تکان خوردنِ مو گفته نمی‌شود؛ بی روسری یا دو نفره دست نمی‌خورد."""
        from services.video import framing

        veil = "a woman with a neat dark teal hijab waters a pot"
        self.assertEqual(framing.tucked("She smiles, a strand of hair falling across her cheek", veil), "She smiles")
        self.assertEqual(framing.tucked("she breathes, hair and clothes move slightly", veil), "she breathes, clothes move slightly")
        self.assertIn("hair", framing.tucked("Her hair moves in the wind", "a woman in a park"))

    def test_no_wind_blows_in_a_closed_room(self):
        """«نسیم» فقط بیرون از خانه می‌ماند."""
        from services.video import framing

        said = "The man counts on his fingers, a gentle breeze causing a slight ripple in the yoga mat"
        self.assertEqual(framing.grounded(said, "a man in a home gym with a yoga mat"), "The man counts on his fingers")
        self.assertIn("breeze", framing.grounded("The woman waters the pots, a gentle breeze moves her sleeves", "a woman waters pots in a garden"))
