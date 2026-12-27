# -*- coding: utf-8 -*-
"""آزمون‌های «نوشتهٔ کوتاهِ روی فیلمِ بی‌گفتار»، حال‌وهوای موسیقی از دستورِ مالک و نور از روی چهره (نقشهٔ ۴٫۵۶)."""
from unittest import mock

from django.test import SimpleTestCase

from services.editing import autolook
from services.editing.director import loop, screen_lines
from services.editing.director.brief import parse_prompt
from services.tests_director import fake_ctx

ASK = "برای ریلزِ اینستاگرام: رنگ را درست کن، چند زیرنویسِ کوتاهِ فارسی دربارهٔ تمرینِ منظم بگذار و موسیقیِ پرانرژیِ ورزشی زیرش بیاور"
GOOD = ["امروز را روزِ شروع کنید", "پیش از تمرین بدن را گرم کنید", "یک مربی مسیر را کوتاه می‌کند"]


class ScreenLinesTests(SimpleTestCase):
    """خط‌ها از کجا می‌آیند و کجا می‌نشینند."""

    def test_only_a_request_for_text_asks_for_lines(self):
        """زیرنویس/نوشته خواسته شده باشد، نه نفی شده."""
        self.assertTrue(screen_lines.asked(ASK))
        self.assertTrue(screen_lines.asked("چند نوشتهٔ کوتاه رویش بیاید"))
        self.assertFalse(screen_lines.asked("رنگ را درست کن"))
        self.assertFalse(screen_lines.asked("بدون زیرنویس، فقط موسیقی"))

    def test_every_shot_gets_its_own_line_and_a_long_shot_gets_more(self):
        """سه نمای پنج‌ثانیه‌ای سه خط؛ یک نمای ده‌ثانیه‌ای سه خط؛ هیچ دو خطی روی هم نمی‌افتند و از مرزِ نما رد نمی‌شوند."""
        rows = screen_lines.slots([5.07, 10.13], 15.19)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(b <= c for (_a, b), (c, _d) in zip(rows, rows[1:])))
        self.assertLess(rows[0][1], 5.07)
        self.assertGreater(rows[1][0], 5.07)
        self.assertEqual(len(screen_lines.slots([], 10.0)), 3)
        self.assertLessEqual(len(screen_lines.slots([], 120.0)), screen_lines.MAX_LINES)
        self.assertEqual(screen_lines.slots([], 0), [])

    def test_unusable_lines_are_dropped(self):
        """عددِ من‌درآوردی، لاتین، هشتگ، شکلک، تکرار و خطِ دراز بیرون می‌ماند."""
        raw = GOOD + ["در ۷ روز لاغر شوید", "شروع کن Go", "#ورزش هر روز", "بزن بریم 💪 همین حالا", GOOD[0], "این خط آن‌قدر دراز است که کسی در دو ثانیه نمی‌تواند همهٔ آن را بخواند"]
        self.assertEqual(screen_lines.clean(raw, ASK), GOOD)
        self.assertEqual(screen_lines.clean(["۱۰ دقیقه تمرین کنید"], "دربارهٔ 10 دقیقه تمرین"), ["۱۰ دقیقه تمرین کنید"])

    def test_two_lines_with_one_message_or_two_tones_are_refused(self):
        """جوابِ واقعیِ مدل برای فیلمِ چغر (۱۴۰۵/۱۰/۰۶): «شروع کن!»، «تمرینِ منظم، سلامتیِ بیشتر»، «همین حالا شروع کنید»."""
        self.assertLess(len(screen_lines.clean(["شروع کن!", "تمرینِ منظم، سلامتیِ بیشتر", "همین حالا شروع کنید"], ASK)), 3)
        self.assertTrue(screen_lines.same_message("شروع کن!", "همین حالا شروع کنید"))
        self.assertFalse(screen_lines.same_message(GOOD[0], GOOD[1]))
        self.assertTrue(screen_lines.mixed_tone(["از امروز شروع کن", "بدن را گرم کنید"]))
        self.assertFalse(screen_lines.mixed_tone(GOOD))

    def _run(self, answer):
        """اجرای «تدوینِ حرفه‌ای» روی یک فیلمِ بی‌گفتار با مدلِ ساختگی."""
        silent = {"ref": "video:9", "title": "x.mp4", "kind": "video", "duration": 15.19, "has_audio": False, "width": 720, "height": 1280}
        ctx = fake_ctx(describe=lambda ref: {"video:9": silent, "audio:1": {"ref": "audio:1", "title": "m", "kind": "audio", "duration": 40.0, "has_audio": True}}.get(ref), path_of=lambda ref: "/nowhere/x.mp4" if ref == "video:9" else None)
        calls = []

        def call(store, **kw):
            """مدلِ ساختگی: جواب را مثلِ مدلِ واقعی از سنجش می‌گذراند."""
            calls.append(kw)
            parsed = {"lines": list(answer)}
            ok, _why = kw["validate"](parsed)
            return (parsed, {"ok": True}) if ok else (None, {"ok": False, "error": "جواب مناسب نبود"})

        with mock.patch.object(screen_lines, "still", return_value="aGk="), \
                mock.patch("services.editing.scenes.detect_cuts", return_value={"cuts": [5.07, 10.13]}):
            res = loop.run(ASK, [silent], ctx, store=None, call=call,
                           options=loop.Options(variants=1, rounds=1, use_ai=False, preview=False, override={"recipe": "polish", "platform": "reels"}))
        return res, calls

    def test_a_silent_video_gets_the_text_the_owner_asked_for(self):
        """فیلمِ بی‌گفتار + «زیرنویس بگذار» ⇒ سه خط در جای خودشان روی تراکِ زیرنویس."""
        res, calls = self._run(GOOD)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(calls[0]["images"]), 3)
        texts = [c for t in res["variants"][0]["project"]["tracks"] if t["kind"] == "text" for c in t["clips"]]
        self.assertEqual([c["text"] for c in texts], GOOD)
        self.assertTrue(all(c.get("caption") for c in texts))
        self.assertGreaterEqual(float(texts[1]["at"]), 5.07)

    def test_when_nothing_could_be_written_the_owner_is_told(self):
        """جوابِ بد ⇒ ویدیو بی نوشته ولی با توضیحِ روشن."""
        res, _calls = self._run(["۷ روزه لاغر شوید"])
        self.assertTrue(any("نوشته‌های روی تصویر" in d for d in res["degraded"]))

    def test_the_music_mood_comes_from_the_words(self):
        """«موسیقیِ پرانرژیِ ورزشی» پرانرژی است، نه جازِ آرام؛ حرفِ دیگری که کنارِ موسیقی نیست اثر ندارد."""
        self.assertEqual(parse_prompt(ASK)["music_mood"], "energetic")
        self.assertEqual(parse_prompt("یک آهنگِ شاد بگذار")["music_mood"], "happy")
        self.assertEqual(parse_prompt("موسیقیِ آرام")["music_mood"], "calm")
        self.assertEqual(parse_prompt("دربارهٔ تندرستی، با موسیقی")["music_mood"], "")
        res, _calls = self._run(GOOD)
        step = next(s for s in res["variants"][0]["plan"] if s["tool"] == "pick_music")
        self.assertEqual(step["params"]["mood"], "energetic")


class FaceLightTests(SimpleTestCase):
    """نورِ نمایی که آدم دارد از روی پوست سنجیده می‌شود."""

    GYM = {"p5": 15.0, "p50": 61.0, "p95": 146.0, "clip_hi": 0.0, "cast_measurable": True, "cast_rb": 5.6}

    def test_a_moody_shot_with_a_lit_face_keeps_its_mood(self):
        """باشگاهِ تیره با صورتِ روشن: نور تقریباً دست نمی‌خورد، کنتراست و رنگ بالا نمی‌رود (پیش از این +۰٫۷ و پوستِ نارنجی)."""
        col = autolook.plan({**self.GYM, "face_p50": 120.0}, has_face=True, height=1280)["color"]
        self.assertLessEqual(col.get("exposure", 0), autolook.FACE_OK_STOPS)
        self.assertNotIn("contrast", col)
        self.assertNotIn("saturation", col)

    def test_a_dark_face_is_brought_up_but_never_burnt(self):
        """صورتِ تاریک روشن می‌شود؛ صورتِ روشن هرگز از سقف رد نمی‌شود."""
        dark = autolook.plan({**self.GYM, "face_p50": 55.0}, has_face=True, height=1280)["color"]
        self.assertGreater(dark["exposure"], 0.4)
        bright = autolook.plan({"p5": 5, "p50": 60, "p95": 200, "clip_hi": 0, "cast_measurable": False, "cast_rb": None, "face_p50": 180.0}, has_face=True)["color"]
        self.assertNotIn("exposure", bright)

    def test_without_a_face_measure_nothing_changes(self):
        """بی اندازهٔ پوست همان رفتارِ قبلی."""
        self.assertAlmostEqual(autolook.plan(self.GYM, has_face=True)["color"]["exposure"], 0.7, delta=0.12)
