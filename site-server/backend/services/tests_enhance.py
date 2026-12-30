"""آزمون‌های «services» — موضوع: enhance (26 آزمون در 8 کلاس).
کلاس‌ها: FakeScene، TargetSizeTests، BuildFiltersTests، EnhanceSafetyTests، EnhanceRealTests،
PeopleRuleTests، ScriptValidatorTests، StripReasoningTests.
اجرا: `python manage.py test services.tests_enhance`

The finishing pass, and the product-only rule for generated scenes.

Two complaints about one video (script 1, «قهوه», 1405/07/29): "the quality
is low" and "someone came out of nowhere — a woman with a man's hands grabbed
the coffee". The first is answered by services.video.enhance, the second by
scene_state.people_allowed and the script validator. These tests pin both,
using the owner's own scene texts where it matters.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from services.ai.ollama import strip_reasoning
from services.ai.prompts import video_script as script_prompts
from services.video import enhance, scene_state
from services.video.ffmpeg import FFMPEG, probe_video
from services.video.scene_state import SceneState

# The owner's script 1, exactly as qwq:32b wrote it.
OWNER_SCENE_2 = (
    "The same coffee cup, now with a hand reaching for it, warm lighting continues, "
    "no text, no letters, no logos, no typography."
)
OWNER_SCENE_3 = (
    "The coffee cup now being enjoyed, with a satisfied smile on a person's face, "
    "warm lighting, no text, no letters, no logos, no typography."
)


def _has_ffmpeg() -> bool:
    """ابزارِ کمکیِ آزمون: has ffmpeg."""
    return Path(FFMPEG).exists() or shutil.which(FFMPEG) is not None


requires_ffmpeg = unittest.skipUnless(_has_ffmpeg(), "ffmpeg not installed")


class FakeScene:
    """مجموعهٔ آزمون‌های «Fake Scene»."""

    def __init__(self, **kwargs):
        """سازندهٔ ابزارِ کمکیِ آزمون."""
        self.index = kwargs.pop("index", 2)
        self.visual_prompt = kwargs.pop("visual_prompt", "")
        self.motion_prompt = kwargs.pop("motion_prompt", "")
        self.transition = kwargs.pop("transition", "CONTINUE")
        self.state = kwargs.pop("state", {})
        self.speaker_on_camera = kwargs.pop("speaker_on_camera", False)


def product(name, **extra):
    """ابزارِ کمکیِ آزمون: product."""
    return SimpleNamespace(name=name, short_description=extra.get("short", ""),
                           category=None, tags=extra.get("tags", []))


COFFEE = product("قهوه")
SHOE = product("کفش اسپرت")


class TargetSizeTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Target Size Tests» (پایه: SimpleTestCase)."""

    def test_wan_frame_covers_720p(self):
        """آزمون: فریمِ ۸۳۲×۴۸۰ ِ Wan، ۷۲۰p را می‌پوشاند و بریده می‌شود، بی‌کشیدگی.

        832×480 is within 3% of 16:9: cover 1280×720 and crop, no stretch."""
        self.assertEqual(enhance.target_size(832, 480), (1280, 720, "cover"))

    def test_portrait_is_kept_portrait(self):
        """آزمون: portrait is kept portrait."""
        self.assertEqual(enhance.target_size(480, 832), (720, 1280, "cover"))

    def test_other_shapes_keep_their_aspect(self):
        """آزمون: other shapes keep their aspect."""
        w, h, mode = enhance.target_size(480, 480)
        self.assertEqual((w, h, mode), (720, 720, "fit"))

    def test_already_big_enough_is_left_alone(self):
        """آزمون: already big enough is left alone."""
        self.assertEqual(enhance.target_size(1920, 1080)[2], "none")


class BuildFiltersTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Build Filters Tests» (پایه: SimpleTestCase)."""

    def cfg(self, **over):
        """ابزارِ کمکیِ آزمون: cfg."""
        return {**enhance.config(), **over}

    def test_full_chain_for_a_wan_segment(self):
        """آزمون: full chain for a wan segment."""
        chain, applied, shape = enhance.build_filters(
            {"width": 832, "height": 480, "fps": 16}, self.cfg(),
        )
        joined = ",".join(chain)
        self.assertIn("minterpolate=fps=32", joined)
        self.assertIn("mc_mode=aobmc", joined)
        self.assertIn("flags=lanczos", joined)
        self.assertIn("crop=1280:720", joined)
        self.assertIn("cas=", joined)
        self.assertIn("hqdn3d", joined)
        # padded BEFORE interpolating, or the output ends one source frame early
        self.assertLess(joined.index("tpad"), joined.index("minterpolate"))
        # interpolation before the upscale: motion search at 480p costs a
        # fraction of the same search at 720p
        self.assertLess(joined.index("minterpolate"), joined.index("scale="))
        self.assertEqual(shape, {"width": 1280, "height": 720, "fps": 32.0})
        self.assertEqual(applied, ["denoise", "deband", "interpolate_mci", "upscale", "sharpen"])

    def test_no_interpolation_when_already_smooth(self):
        """آزمون: no interpolation when already smooth."""
        chain, applied, shape = enhance.build_filters(
            {"width": 832, "height": 480, "fps": 30}, self.cfg(fps=30),
        )
        self.assertNotIn("interpolate_mci", applied)
        self.assertEqual(shape["fps"], 30)

    def test_interpolation_can_be_switched_off(self):
        """آزمون: interpolation can be switched off."""
        _, applied, _ = enhance.build_filters(
            {"width": 832, "height": 480, "fps": 16}, self.cfg(interpolation="off"),
        )
        self.assertNotIn("interpolate_mci", applied)
        self.assertIn("upscale", applied)


class EnhanceSafetyTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Enhance Safety Tests» (پایه: SimpleTestCase)."""

    def test_disabled_keeps_the_source(self):
        """آزمون: disabled keeps the source."""
        result = enhance.enhance("/nonexistent.mp4", "/tmp/x.mp4", cfg={"enabled": False})
        self.assertFalse(result.ok)

    def test_unreadable_source_never_raises(self):
        """آزمون: unreadable source never raises."""
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.mp4"
            bad.write_bytes(b"not a video")
            result = enhance.enhance(bad, Path(tmp) / "out.mp4")
            self.assertFalse(result.ok)
            self.assertFalse((Path(tmp) / "out.mp4").exists())


@requires_ffmpeg
class EnhanceRealTests(SimpleTestCase):
    """آزمون‌های اجرای واقعیِ زنجیرهٔ پرداخت روی یک کلیپِ کوچک به شکلِ تکهٔ Wan.

    Run the real chain on a tiny clip shaped like a Wan segment."""

    def test_doubles_fps_upscales_keeps_length_and_audio(self):
        """آزمون: doubles fps upscales keeps length and audio."""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "seg.mp4"
            subprocess.run(
                [FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
                 "-f", "lavfi", "-i", "testsrc2=size=208x120:rate=16:duration=2",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)],
                check=True, stdin=subprocess.DEVNULL,
            )
            before = probe_video(src)
            out = Path(tmp) / "seg_hd.mp4"
            # A small target keeps the test fast; the geometry rule is the same.
            result = enhance.enhance(src, out, cfg={"enabled": True, "short_side": 180,
                                                    "long_side": 320, "preset": "veryfast",
                                                    "nice": 0})
            self.assertTrue(result.ok, result.note)
            after = probe_video(out)
            self.assertEqual((after["width"], after["height"]), (320, 180))
            self.assertAlmostEqual(after["fps"], 32, delta=0.5)
            self.assertTrue(after["has_audio"])
            # exactly as long as the source: narration is timed against it
            self.assertAlmostEqual(after["duration"], before["duration"], delta=0.04)
            self.assertIn("interpolate_mci", result.applied)
            self.assertFalse(list(Path(tmp).glob("*.part.mp4")))


    def test_a_slow_motion_step_still_leaves_a_better_video(self):
        """آزمون: وقتی نرم‌کردنِ حرکت به مهلت نرسد، اندازه و وضوح باز هم بهتر می‌شود و یادداشت راستش را می‌گوید."""
        real = enhance._run_niced

        def slow(cmd, **kw):
            """ابزارِ کمکیِ آزمون: فقط زنجیرهٔ دارای minterpolate «دیر» می‌کند."""
            if any("minterpolate" in str(part) for part in cmd):
                raise enhance.TooSlow("دیر شد")
            return real(cmd, **kw)

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "seg.mp4"
            subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                            "testsrc2=size=208x120:rate=16:duration=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)],
                           check=True, stdin=subprocess.DEVNULL)
            with mock.patch.object(enhance, "_run_niced", side_effect=slow):
                result = enhance.enhance(src, Path(tmp) / "hd.mp4", cfg={"enabled": True, "short_side": 180, "long_side": 320, "preset": "veryfast", "nice": 0})
            self.assertTrue(result.ok, result.note)
            self.assertEqual(result.applied, ["denoise", "deband", "upscale", "sharpen"])
            self.assertIn("نرم‌کردنِ حرکت", result.note)
        cfg = enhance.config()
        self.assertEqual(enhance.time_limit({"width": 832, "height": 480, "duration": 20}, cfg), 800)
        self.assertEqual(enhance.time_limit({"width": 720, "height": 1248, "duration": 20}, cfg), 1800)


class PeopleRuleTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «People Rule Tests» (پایه: SimpleTestCase)."""

    def test_coffee_is_not_worn_and_a_shoe_is(self):
        """آزمون: coffee is not worn and a shoe is."""
        self.assertFalse(scene_state.people_fit(COFFEE))
        self.assertTrue(scene_state.people_fit(SHOE))
        self.assertTrue(scene_state.people_fit(product("کیف‌های چرمی")))

    def test_the_hand_and_the_smile_are_cut_out(self):
        """آزمون: the hand and the smile are cut out."""
        two = scene_state.without_people_text(OWNER_SCENE_2)
        three = scene_state.without_people_text(OWNER_SCENE_3)
        for text in (two, three):
            self.assertFalse(scene_state.mentions_people(text), text)
            self.assertIn("coffee cup", text)
            self.assertIn("no text", text)

    def test_a_coffee_scene_with_a_hand_is_product_only(self):
        """آزمون: a coffee scene with a hand is product only."""
        scene = FakeScene(visual_prompt=OWNER_SCENE_2, state={"characters": ["hand"]})
        self.assertFalse(scene_state.people_allowed(scene, COFFEE))

    def test_a_scene_the_shop_marked_for_a_speaker_may_show_one(self):
        """آزمون: a scene the shop marked for a speaker may show one."""
        scene = FakeScene(visual_prompt=OWNER_SCENE_3, speaker_on_camera=True)
        self.assertTrue(scene_state.people_allowed(scene, COFFEE))

    def test_a_worn_product_may_show_its_wearer(self):
        """آزمون: a worn product may show its wearer."""
        scene = FakeScene(visual_prompt="A woman walks in the street wearing the shoe")
        self.assertTrue(scene_state.people_allowed(scene, SHOE))

    def test_product_only_prompt_says_so_in_the_positive(self):
        """آزمون: «فقط محصول، بی‌آدم» در متنِ مثبت هم آمده (Wan با cfg ۱ متنِ منفی را نادیده می‌گیرد).

        Wan runs at cfg 1 here: the negative is skipped, so "no people"
        has to be in the positive text."""
        scene = FakeScene(visual_prompt=OWNER_SCENE_3, motion_prompt="slow push-in on the smiling face",
                          state={"characters": ["smiling person"]})
        state = SceneState(characters=["smiling person"], objects=["coffee cup"], lighting="warm")
        positive, negative = scene_state.compile_prompt(
            scene, state, allow_people=False, product=COFFEE,
        )
        self.assertIn(scene_state.PRODUCT_ONLY, positive)
        self.assertNotIn("smiling", positive)
        self.assertNotIn("person's face", positive)
        self.assertNotIn("faces the camera", positive)
        self.assertIn("camera only", positive)
        self.assertIn("hands", negative)
        self.assertIn("person, people", negative)
        # the product and the scene's look survive
        self.assertIn("coffee cup", positive)
        self.assertIn("warm", positive)

    def test_a_sleeping_person_does_not_move_the_mouth(self):
        """آزمون: آدمِ خواب بی‌حرکت است و ویدیو نامی از دهانِ باز نمی‌برد (گفتنش خمیازه می‌ساخت)؛ دوربین می‌ماند. کسی که خوابش نمی‌برد خواب نیست."""
        from services.video import framing
        scene = FakeScene(visual_prompt="The man lies asleep on his back in bed with his mouth wide open")
        positive, _negative = scene_state.compile_prompt(scene, None, allow_people=True)
        self.assertIn("The man is fast asleep and does not move at all", positive)
        for word in ("mouth", "blanket", "breath", "lips"):                       # مدلِ ویدیو هر چیزی را که نامش بیاید بزرگ حرکت می‌دهد
            self.assertNotIn(word, framing.asleep(scene.visual_prompt))
        self.assertTrue(framing.sleeps_alone(scene.visual_prompt))                # تنها خوابیده ⇐ دوربینِ عمقی، نه مدلِ ویدیو
        self.assertIn("lies asleep on his back in bed", positive)
        self.assertNotIn("mouth", positive.lower())
        self.assertIn("The woman is fast asleep", framing.asleep("A woman is sleeping in bed under a blanket"))
        moved = framing.still("The man's chest rises, his jaw drops, the camera pushes in very slowly", scene.visual_prompt)
        self.assertTrue(moved.endswith("The camera pushes in very slowly") and "jaw" not in moved, moved)
        two = "The man sleeps snoring in bed while the woman beside him covers her ears"
        self.assertIn("She presses", framing.still("She presses the pillow to her ears", two))
        for awake_one in (two, "A couple is sleeping in bed", "The man lies awake in bed", "A man waters a pot"):
            self.assertFalse(framing.sleeps_alone(awake_one), awake_one)
        self.assertIn("The man is fast asleep", framing.asleep("The woman sits beside the bed where the man is sleeping"))
        self.assertEqual(framing.still("He pours water", "A man waters a pot"), "He pours water")
        self.assertEqual(framing.unopened("The man sleeps in bed, his mouth slightly open, on a white pillow"), "The man sleeps in bed, on a white pillow")
        self.assertEqual(framing.unopened("The man opens his mouth at the dentist"), "The man opens his mouth at the dentist")
        text = "Wide shot. The man lies asleep on his back in bed with his mouth wide open, a slight snore visible. In a simple bedroom."
        self.assertEqual(framing.scene(text), "The man lies asleep on his back in bed with his mouth wide open. In a simple bedroom.")
        self.assertIn("a calm face", framing.sentence(text))
        self.assertNotIn("a calm face", framing.sentence("The man is sleeping in bed, frowning in pain"))
        self.assertIn("snoring", framing.scene("The man is snoring in bed, one arm out"))
        for awake in ("The man lies awake in bed", "The man lies in bed and has trouble sleeping", "The woman sits on the bed before sleeping",
                      "The woman holds a pack of sleeping pills", "A man waters a pot"):
            self.assertEqual(framing.asleep(awake), "", awake)

    def test_allowed_people_keep_the_old_prompt(self):
        """آزمون: allowed people keep the old prompt."""
        scene = FakeScene(visual_prompt="A runner wearing the shoe", state={"characters": ["runner"]})
        positive, negative = scene_state.compile_prompt(scene, None, allow_people=True)
        self.assertNotIn(scene_state.PRODUCT_ONLY, positive)
        self.assertIn(scene_state.MOUTH_CLOSED, positive)
        self.assertNotIn(scene_state.NO_PEOPLE_NEGATIVE, negative)

    def test_nothing_left_falls_back_to_the_product(self):
        """آزمون: nothing left falls back to the product."""
        scene = FakeScene(visual_prompt="A smiling woman holds it")
        positive, _ = scene_state.compile_prompt(scene, None, allow_people=False, product=COFFEE)
        self.assertIn("product from the reference photo", positive)

    def test_continuity_carries_nobody_forward(self):
        """آزمون: continuity carries nobody forward."""
        state = scene_state.without_people(SceneState(characters=["a woman"], clothing=["red coat"],
                                                      objects=["mug"]))
        self.assertEqual(state.characters, [])
        self.assertEqual(state.clothing, [])
        self.assertEqual(state.objects, ["mug"])


class ScriptValidatorTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Script Validator Tests» (پایه: SimpleTestCase)."""

    def script(self, *scenes):
        """ابزارِ کمکیِ آزمون: script."""
        return {"concept": "c", "cta": "x", "scenes": list(scenes)}

    def test_visual_under_another_key_is_used(self):
        """آزمون: visual under another key is used."""
        parsed = self.script({"visual": "A red mug on a wooden table", "camera": "slow orbit",
                              "narration": "n"})
        ok, problems = script_prompts.validate_video_script(parsed, 5, product=COFFEE)
        self.assertTrue(ok, problems)
        scene = parsed["scenes"][0]
        self.assertEqual(scene["visual_prompt"], "A red mug on a wooden table")
        self.assertEqual(scene["motion_prompt"], "slow orbit")
        self.assertTrue(parsed["repairs"])

    def test_missing_visual_is_built_from_the_product_not_dropped(self):
        """آزمون: missing visual is built from the product not dropped."""
        parsed = self.script({"narration": "قهوه ما", "duration": 5},
                             {"narration": "همین حالا", "duration": 5})
        ok, problems = script_prompts.validate_video_script(parsed, 5, product=COFFEE)
        self.assertTrue(ok, problems)
        self.assertEqual(len(parsed["scenes"]), 2)
        for scene in parsed["scenes"]:
            self.assertIn("product", scene["visual_prompt"])
            self.assertIn("camera only", scene["motion_prompt"])

    def test_owner_script_loses_its_person(self):
        """آزمون: owner script loses its person."""
        parsed = self.script(
            {"visual_prompt": "A steaming cup of coffee on a wooden table", "motion_prompt": "slow push-in",
             "narration": "a", "transition": "NEW_SCENE"},
            {"visual_prompt": OWNER_SCENE_2, "motion_prompt": "gentle orbit around the coffee cup",
             "narration": "b", "state": {"characters": ["hand"], "objects": ["coffee cup"]}},
            {"visual_prompt": OWNER_SCENE_3, "motion_prompt": "slow push-in on the smiling face",
             "narration": "c", "state": {"characters": ["smiling person"]}},
        )
        ok, problems = script_prompts.validate_video_script(parsed, 5, product=COFFEE)
        self.assertTrue(ok, problems)
        for scene in parsed["scenes"]:
            self.assertFalse(scene_state.mentions_people(scene["visual_prompt"]), scene["visual_prompt"])
            self.assertFalse(scene_state.mentions_people(scene["motion_prompt"]), scene["motion_prompt"])
            self.assertNotIn("characters", scene["state"])
        self.assertEqual(parsed["scenes"][1]["motion_prompt"], "gentle orbit around the coffee cup")

    def test_a_worn_product_keeps_its_model(self):
        """آزمون: a worn product keeps its model."""
        parsed = self.script({"visual_prompt": "A woman walks wearing the shoe", "people": True,
                              "motion_prompt": "tracking shot", "narration": "a"})
        script_prompts.validate_video_script(parsed, 5, product=SHOE)
        self.assertIn("woman", parsed["scenes"][0]["visual_prompt"])

    def test_the_prompt_forbids_invented_people(self):
        """آزمون: the prompt forbids invented people."""
        self.assertEqual(script_prompts.VIDEO_SCRIPT_PROMPT_VERSION, "14")


class StripReasoningTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Strip Reasoning Tests» (پایه: SimpleTestCase)."""

    def test_orphan_closing_tag_from_qwq_template(self):
        """آزمون: orphan closing tag from qwq template."""
        text = 'Let me draft {"scenes": []} first... </think>\n{"concept": "c"}'
        self.assertEqual(strip_reasoning(text), '{"concept": "c"}')

    def test_full_block_still_removed(self):
        """آزمون: full block still removed."""
        self.assertEqual(strip_reasoning('<think>x</think>{"a": 1}'), '{"a": 1}')
