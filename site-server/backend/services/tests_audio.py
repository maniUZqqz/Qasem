"""آزمون‌های «services» — موضوع: audio (51 آزمون در 13 کلاس).
کلاس‌ها: PronunciationTests، StorePronunciationTests، AudibilityTests، ContinuityTests،
DistortionTests، CompletenessTests، PaceTests، CombineTests ….
اجرا: `python manage.py test services.tests_audio`

The audio engine: how a name is said, and whether the result is listenable.

Two halves, and the split is the point.

`lexicon` is about what the voice is *asked* to say. Its bugs are silent — the
audio comes out fine, it just says the wrong thing — so the tests here are about
exact strings.

`qc` is about what came back. Every waveform below is built in Python rather
than rendered, which means each test contains exactly one defect and nothing
else: the choppy clip differs from the clean one only in the holes punched in
it. A recorded fixture would carry a dozen properties at once and could never
prove which one moved the score.
"""
import array
import math
import random
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase

from services.audio import lexicon, narration, qc

RATE = 16_000


def speech(seconds=4.0, level=6000, tail_silence=0.4, dropouts=0, seed=1):
    """A speech-like envelope: syllables with ordinary pauses between them.

    `dropouts` punches holes in the *middle* of loud syllables, which is what a
    decoder dropping frames does and what an inter-word pause never does.
    """
    rnd = random.Random(seed)
    out = array.array("h")
    elapsed = 0.0
    while elapsed < seconds - tail_silence:
        length = int(RATE * 0.18)
        amplitude = level * rnd.uniform(0.6, 1.0)
        for i in range(length):
            value = (
                amplitude
                * math.sin(2 * math.pi * 180 * i / RATE)
                * math.sin(math.pi * i / length)
            )
            out.append(int(max(-32768, min(32767, value))))
        elapsed += 0.18
        out.extend([0] * int(RATE * 0.05))  # normal inter-syllable pause
        elapsed += 0.05
    out.extend([0] * int(RATE * max(0.0, seconds - elapsed)))

    for index in range(dropouts):
        start = int(RATE * (0.09 + index * 0.23))
        for i in range(start, min(start + int(RATE * 0.03), len(out))):
            out[i] = 0
    return out


SENTENCE = "این کفش چرم طبیعی است و دو سال ضمانت دارد"


def scores(samples, text=SENTENCE) -> dict:
    """ابزارِ کمکیِ آزمون: scores."""
    return {a.name: a.score for a in qc.measure(samples, RATE, text=text)}


# --------------------------------------------------------------- lexicon


class PronunciationTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Pronunciation Tests» (پایه: SimpleTestCase)."""

    def test_a_brand_is_said_not_spelled(self):
        """آزمون: a brand is said not spelled."""
        self.assertIn("نایکی", lexicon.apply("کفش Nike اصل"))

    def test_the_written_form_is_left_alone(self):
        """The caption still says Nike. Only the narration is rewritten, and
        conflating the two would corrupt the shop's own copy."""
        original = "کفش Nike اصل"
        lexicon.apply(original)
        self.assertEqual(original, "کفش Nike اصل")

    def test_a_longer_entry_wins(self):
        """آزمون: a longer entry wins."""
        table = {"Galaxy": "گلکسی", "Galaxy Watch": "گلکسی واچ"}
        with patch.object(lexicon, "COMMON_BRANDS", table):
            spoken = lexicon.apply("Galaxy Watch جدید")
        self.assertIn("گلکسی واچ", spoken)
        self.assertNotIn("Watch", spoken)

    def test_a_brand_inside_a_longer_word_is_not_touched(self):
        """آزمون: a brand inside a longer word is not touched."""
        with patch.object(lexicon, "COMMON_BRANDS", {"Nik": "نیک"}):
            self.assertNotIn("نیک", lexicon.apply("Nike"))

    def test_a_price_is_read_as_a_quantity(self):
        """Digit-by-digit is the failure that ruins a sales video."""
        self.assertIn("دویست و پنجاه هزار", lexicon.apply("۲۵۰۰۰۰ تومان"))

    def test_persian_and_arabic_digits_both_work(self):
        """آزمون: persian and arabic digits both work."""
        self.assertEqual(
            lexicon.spell_numbers_in("۱۲۰۰۰"), lexicon.spell_numbers_in("١٢٠٠٠"),
        )

    def test_separators_do_not_break_a_price(self):
        """آزمون: separators do not break a price."""
        self.assertEqual(
            lexicon.spell_numbers_in("1,250,000"), lexicon.spell_number(1_250_000),
        )

    def test_persian_separator_is_understood(self):
        """جداکنندهٔ فارسی («٬») هم قیمت را نمی‌شکند."""
        self.assertEqual(lexicon.spell_numbers_in("۱٬۲۵۰٬۰۰۰"), lexicon.spell_number(1_250_000))

    def test_phone_numbers_and_codes_are_not_quantities(self):
        """شمارهٔ موبایل/ثابت، کدِ با صفرِ اول و تاریخ «مقدار» خوانده نمی‌شوند («نهصد و دوازده میلیون…» نمی‌شود)."""
        for text in ("با ۰۹۱۲۳۴۵۶۷۸۹ تماس بگیرید", "تلفن ۰۲۱-۱۲۳۴۵۶۷۸"):
            spoken = lexicon.spell_numbers_in(text)
            self.assertIn("صفر", spoken)
            self.assertNotIn("میلیون", spoken)
            self.assertNotRegex(spoken, r"[0-9۰-۹]")
        self.assertEqual(lexicon.spell_numbers_in("کد ۰۴۵۰"), "کد صفر چهار پنج صفر")
        self.assertIn("هزار و چهارصد و پنج", lexicon.spell_numbers_in("۱۴۰۵/۱۰/۰۵"))

    def test_a_short_number_is_left_alone(self):
        """A model number like 250 is already read correctly, and rewriting it
        only adds a chance of being wrong."""
        self.assertEqual(lexicon.spell_numbers_in("مدل 250"), "مدل 250")

    def test_numbers_across_every_scale(self):
        """آزمون: numbers across every scale."""
        cases = {
            0: "صفر",
            15: "پانزده",
            100: "صد",
            1_000: "یک هزار",
            25_000: "بیست و پنج هزار",
            1_250_000: "یک میلیون و دویست و پنجاه هزار",
            2_000_000_000: "دو میلیارد",
        }
        for number, expected in cases.items():
            self.assertEqual(lexicon.spell_number(number), expected, number)

    def test_words_we_cannot_say_are_reported_not_guessed(self):
        """A transliteration engine inventing a pronunciation it has never seen
        is worse than asking the one person who knows."""
        unknown = lexicon.unresolved_latin("Nike و Hoka")
        self.assertEqual(unknown, ["Hoka"])

    def test_a_word_is_reported_once_however_often_it_appears(self):
        """آزمون: a word is reported once however often it appears."""
        self.assertEqual(lexicon.unresolved_latin("Hoka Hoka HOKA"), ["Hoka"])


class StorePronunciationTests(TestCase):
    """مجموعهٔ آزمون‌های «Store Pronunciation Tests» (پایه: TestCase)."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (ساختِ دادهٔ لازم پیش از اجرای هر متد)."""
        from apps.stores.models import Store

        owner = User.objects.create_user("lex-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="فروشگاه تلفظ")

    def test_the_shop_overrules_us(self):
        """They know how they say their own brand name and we do not."""
        self.store.profile.pronunciations = {"Nike": "نایک"}
        self.store.profile.save()
        self.assertIn("نایک ", lexicon.apply("Nike اصل", self.store) + " ")

    def test_a_shop_with_no_entries_still_gets_ours(self):
        """آزمون: a shop with no entries still gets ours."""
        self.assertIn("سامسونگ", lexicon.apply("Samsung", self.store))

    def test_rubbish_in_the_field_does_not_break_narration(self):
        """آزمون: rubbish in the field does not break narration."""
        self.store.profile.pronunciations = ["not", "a", "dict"]
        self.store.profile.save()
        self.assertIn("نایکی", lexicon.apply("Nike", self.store))


# -------------------------------------------------------------------- QC


class AudibilityTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Audibility Tests» (پایه: SimpleTestCase)."""

    def test_a_silent_file_scores_zero_and_says_why(self):
        """The engine produced a file and no speech — the failure that would
        otherwise ship as a video with a silent gap in it."""
        axes = qc.measure(array.array("h", [0] * RATE * 3), RATE)
        self.assertEqual(axes[0].name, qc.AUDIBLE)
        self.assertEqual(axes[0].score, 0.0)

    def test_silence_stops_the_report_there(self):
        """Scoring the pace of silence would be arithmetic about nothing."""
        self.assertEqual(len(qc.measure(array.array("h", [0] * RATE), RATE)), 1)

    def test_quiet_speech_is_not_called_silence(self):
        """It is a real clip a gain filter fixes. Calling it inaudible sends it
        back to the voice engine, which returns exactly the same quiet audio."""
        result = scores(speech(level=300))
        self.assertEqual(result[qc.AUDIBLE], 100.0)
        self.assertLess(result[qc.LEVEL], 40)

    def test_normal_speech_passes_everything(self):
        """The test that matters most: an ordinary clip must not trip a single
        axis, or the whole engine is noise."""
        report_scores = scores(speech())
        self.assertEqual(qc.verdict_for(qc.combine(qc.measure(speech(), RATE, text=SENTENCE))),
                         "EXCELLENT")
        for name, score in report_scores.items():
            self.assertGreaterEqual(score, 95, name)


class ContinuityTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Continuity Tests» (پایه: SimpleTestCase)."""

    def test_ordinary_pauses_are_not_choppiness(self):
        """Speech is full of short silences — a /t/ closure is 50–100 ms. An
        axis that counts those flags every clip ever recorded."""
        self.assertEqual(scores(speech())[qc.CONTINUITY], 100.0)

    def test_holes_punched_in_loud_speech_are(self):
        """آزمون: holes punched in loud speech are."""
        self.assertLess(scores(speech(dropouts=12))[qc.CONTINUITY], 30)

    def test_only_continuity_moves(self):
        """Proves the axis is measuring what it claims: the clip differs from
        the clean one only in the holes."""
        clean, broken = scores(speech()), scores(speech(dropouts=12))
        for name in clean:
            if name != qc.CONTINUITY:
                self.assertEqual(clean[name], broken[name], name)


class DistortionTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Distortion Tests» (پایه: SimpleTestCase)."""

    def test_clipped_audio_is_caught(self):
        """آزمون: clipped audio is caught."""
        self.assertLess(scores(speech(level=45000))[qc.DISTORTION], 30)

    def test_clean_audio_is_not(self):
        """آزمون: clean audio is not."""
        self.assertEqual(scores(speech())[qc.DISTORTION], 100.0)


class FarmSoundTests(SimpleTestCase):
    """پاششِ آبپاش صدای شیشهٔ عطر ندارد (فیلمِ ۲۴ اباوان)."""

    def test_a_spray_in_a_field_is_a_sprinkler(self):
        from types import SimpleNamespace

        from services.audio import soundscape

        def keys(visual):
            """اثرهای یک صحنه."""
            return [e["key"] for e in soundscape.plan_scene(SimpleNamespace(visual_prompt=visual, motion_prompt="", narration="", duration=5, sound={"effects": [{"key": "spray", "at": 1}]}))["effects"]]

        self.assertEqual(keys("An impact sprinkler at the edge of a crop field"), ["sprinkler"])
        self.assertEqual(keys("A perfume bottle on a marble table"), ["spray"])


class SoundsThatFitTheScene(SimpleTestCase):
    """صدایی که با صحنه نمی‌خواند، حتی اگر مدلِ متن خواسته باشد، نمی‌آید؛ انتخابِ دستیِ فروشگاه همیشه می‌ماند."""

    STRETCH = ("Candid photo of an Iranian man with black hair, gray t-shirt. He stands in an open wooden doorway, one forearm on the door frame, "
               "in a bright home, soft daylight, DSLR photo")

    def plan(self, visual, **sound):
        """طرحِ صدای یک صحنه."""
        from types import SimpleNamespace

        from services.audio import soundscape

        return soundscape.plan_scene(SimpleNamespace(visual_prompt=visual, motion_prompt="he breathes, the camera pushes in very slowly", narration="", duration=5, sound=sound))

    def test_no_shutter_and_no_office_in_an_exercise_film(self):
        got = self.plan(self.STRETCH, ambience="office", effects=[{"key": "camera", "at": 3}])
        self.assertEqual((got["ambience"], got["effects"]), ("room_tone", []))
        self.assertEqual(self.plan("A photographer in a photo shoot takes a photo", effects=["camera"])["effects"][0]["key"], "camera")
        self.assertEqual(self.plan("A woman works in a coworking office", ambience="office")["ambience"], "office")

    def test_a_choice_by_hand_is_kept(self):
        got = self.plan(self.STRETCH, ambience="office", effects=[{"key": "camera", "at": 3}], by="user")
        self.assertEqual((got["ambience"], got["effects"][0]["key"]), ("office", "camera"))

    def test_the_thing_that_makes_the_sound_is_enough(self):
        self.assertEqual(self.plan("Tea in a glass on a tray", effects=["clink"])["effects"][0]["key"], "clink")
        self.assertEqual(self.plan("A field at sunrise", ambience="wind")["ambience"], "wind")


class CompletenessTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Completeness Tests» (پایه: SimpleTestCase)."""

    def test_a_clip_ending_mid_word_is_caught(self):
        """§7: «وسط جمله قطع نمی‌شود»."""
        whole = speech(tail_silence=0.0)
        self.assertLess(scores(whole[:-int(RATE * 0.14)])[qc.COMPLETENESS], 50)          # درست وسطِ آخرین هجا

    def test_a_breath_after_the_last_word_is_not_a_cut_sentence(self):
        """نفسِ آرامِ آخرِ جمله (یک‌دهمِ بلندیِ حرف) نمره را ۵۰ نمی‌کند؛ بریدنِ وسطِ حرف هنوز می‌کند."""
        whole = speech(tail_silence=0.0)
        loud = max(abs(v) for v in whole)
        breath = [int(loud * 0.1 * (1 if i % 2 else -1)) for i in range(int(RATE * 0.25))]
        self.assertGreater(scores(whole + type(whole)(breath) if isinstance(whole, list) else whole + __import__("array").array("h", breath))[qc.COMPLETENESS], 90)

    def test_a_voice_that_closes_the_file_right_after_the_last_word_is_whole(self):
        """گویندهٔ محلی ۵۰ تا ۱۰۰ هزارمِ ثانیه بعد از آخرین حرف فایل را می‌بندد؛ این بریده نیست."""
        self.assertEqual(scores(speech(tail_silence=0.08))[qc.COMPLETENESS], 100.0)

    def test_a_clip_that_finishes_its_sentence_is_not(self):
        """آزمون: a clip that finishes its sentence is not."""
        self.assertEqual(scores(speech())[qc.COMPLETENESS], 100.0)


class PaceTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Pace Tests» (پایه: SimpleTestCase)."""

    def test_speech_rushed_to_fit_a_scene_is_caught(self):
        """آزمون: speech rushed to fit a scene is caught."""
        self.assertLess(scores(speech(1.5))[qc.PACE], 40)

    def test_pace_is_not_scored_without_the_text(self):
        """Characters per second is meaningless when we do not know what was
        supposed to be said, and a number invented there would be a lie."""
        self.assertNotIn(qc.PACE, scores(speech(), text=""))


class CombineTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Combine Tests» (پایه: SimpleTestCase)."""

    def test_one_catastrophic_axis_is_not_averaged_away(self):
        """Same rule as video QC: loud, clean, well-paced and inaudible is not
        an 80."""
        axes = [
            qc.Axis(qc.AUDIBLE, 0.0),
            qc.Axis(qc.CONTINUITY, 100.0),
            qc.Axis(qc.DISTORTION, 100.0),
            qc.Axis(qc.LEVEL, 100.0),
        ]
        self.assertLessEqual(qc.combine(axes), qc.WORST_AXIS_HEADROOM)

    def test_loudness_alone_cannot_fail_a_clip_outright(self):
        """It is a comfort axis a filter fixes, not a correctness one."""
        good = [qc.Axis(n, 100.0) for n in (qc.AUDIBLE, qc.CONTINUITY, qc.DISTORTION)]
        self.assertGreater(qc.combine(good + [qc.Axis(qc.LEVEL, 55.0)]), 60)

    def test_no_axes_is_zero_not_an_error(self):
        """آزمون: no axes is zero not an error."""
        self.assertEqual(qc.combine([]), 0.0)


class ReportTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Report Tests» (پایه: SimpleTestCase)."""

    def test_an_unreadable_file_is_not_a_bad_score(self):
        """A missing ffmpeg is a configuration problem. Reporting it as a
        quality collapse turns one broken install into a wall of prompts."""
        report = qc.AudioQCReport(error="صدا قابل خواندن نبود")
        self.assertFalse(report.judged)
        self.assertIsNone(report.score_fraction)

    def test_pronunciation_is_never_scored(self):
        """There is no signal-level difference between a correctly and
        incorrectly pronounced word. A number there would be fabricated."""
        report = qc.AudioQCReport(axes=[qc.Axis(qc.AUDIBLE, 90.0)], overall=90.0)
        self.assertFalse(report.as_dict()["pronunciation_judged"])
        self.assertNotIn(
            "تلفظ", [a["name"] for a in report.as_dict()["axes"]],
        )


# ------------------------------------------------------------- narration


class FakeTTS:
    """Records what it was asked to say. Writes a byte so the file exists."""

    def __init__(self, fail_times=0):
        """سازندهٔ ابزارِ کمکیِ آزمون."""
        self.said = []
        self.fail_times = fail_times

    def synthesize(self, text, out_path):
        """ابزارِ کمکیِ آزمون: synthesize."""
        self.said.append(text)
        if len(self.said) <= self.fail_times:
            from services.audio.tts import TTSError

            raise TTSError("engine unavailable")
        path = Path(out_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\0")
        return path


class NarrationLengthTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Narration Length Tests» (پایه: SimpleTestCase)."""

    def test_a_line_that_fits_is_left_alone(self):
        """آزمون: a line that fits is left alone."""
        self.assertTrue(narration.fits("سلام", 5))

    def test_a_line_far_too_long_does_not_fit(self):
        """آزمون: a line far too long does not fit."""
        long_line = "این " * 60
        self.assertFalse(narration.fits(long_line, 5))

    def test_the_estimate_costs_nothing(self):
        """Deciding to shorten before synthesising saves a round trip; the
        estimate has to work without one."""
        self.assertAlmostEqual(narration.estimate_seconds("سلام"), 4 / narration.SPEAKING_CPS)
        self.assertGreater(narration.estimate_seconds("سلام دوستان عزیز"), 0)

    def test_tightening_keeps_the_original_when_the_model_is_unreachable(self):
        """A voice job dying because the shortening model was down would be a
        worse outcome than a slightly rushed sentence."""
        text = "این " * 60
        with patch("apps.ai.services.recorded_json_call", side_effect=RuntimeError("down")):
            result, changed = narration.tighten(text, 3)
        self.assertEqual(result, text)
        self.assertFalse(changed)

    def test_a_model_that_returns_something_longer_is_ignored(self):
        """Reporting `tightened=True` about a line we did not shorten would be
        a false claim in the job result."""
        text = "این " * 60
        with patch(
            "apps.ai.services.recorded_json_call",
            return_value=({"text": text + " و باز هم بیشتر"}, None),
        ):
            result, changed = narration.tighten(text, 3)
        self.assertEqual(result, text)
        self.assertFalse(changed)


    #: گفتارِ واقعیِ فیلمِ خبرِ چغر: ۷ ثانیه برای صحنهٔ ۵ ثانیه‌ای
    NEWS = "به گزارشِ مهر، نوجوانان والیبال نشسته ایران برای اولین بار قهرمان جهان شدند."

    def _down(self, text, seconds, **kw):
        """کوتاه کردن وقتی مدل در دسترس نیست (فقط قاعده‌ها)."""
        with patch("apps.ai.services.recorded_json_call", side_effect=RuntimeError("down")):
            return narration.tighten(text, seconds, **kw)

    def _model(self, text, answer, seconds=5):
        """کوتاه کردن با جوابِ ساختگیِ مدل."""
        with patch("apps.ai.services.recorded_json_call", return_value=({"text": answer}, None)):
            return narration.tighten(text, seconds)

    def test_the_estimate_matches_the_real_voice(self):
        """جمله‌ای که صدایش ۷ ثانیه شد، با تندیِ عادی در ۵ ثانیه جا نمی‌شود؛ برآوردِ قبلی می‌گفت می‌شود و آخرش بریده شد."""
        self.assertGreater(narration.estimate_seconds(self.NEWS), 5.06 * narration.MAX_TEMPO)
        self.assertTrue(narration.fits(self.NEWS, 5.06))                       # گویندهٔ خبر کمی تندتر می‌خواند؛ متنِ خبر دست نمی‌خورد
        self.assertGreater(narration.estimate_seconds(self.NEWS), 6)

    def test_numbers_and_marks_are_counted_as_spoken(self):
        """عدد به اندازهٔ شکلِ گفته‌شده‌اش حساب می‌شود و اعراب چیزی اضافه نمی‌کند."""
        self.assertEqual(narration.count_letters("۲۳"), narration.count_letters("بیست و سه"))
        self.assertEqual(narration.count_letters("گزارشِ مهر،"), narration.count_letters("گزارش مهر"))

    def test_a_line_only_a_little_long_is_not_touched(self):
        """فیلم‌نامهٔ ۳۱ چغر: چند حرف بیشتر بود و کوتاه شدنش جهتِ حرکت را انداخت."""
        self.assertTrue(narration.fits("زانوی جلو را به آرامی به سمت قفسه سینه بیاورید و ۲۰ ثانیه نگه دارید.", 5))

    def test_english_is_spoken_faster(self):
        """حرفِ بیشتری از انگلیسی در همان زمان گفته می‌شود."""
        self.assertGreater(narration.letter_budget("Water every row evenly", 5), narration.letter_budget("آب به هر ردیف یکسان", 5))

    def test_a_whole_piece_is_kept_never_a_fragment(self):
        """بی کمکِ مدل فقط سرِ نشانه‌گذاری بریده می‌شود و تکه جملهٔ کامل است."""
        text = "برای برنامه‌ریزی و دستیابی به اهدافتان در هر روزِ هفته، همین حالا با چغر شروع کنید."
        self.assertEqual(self._down(text, 4), ("همین حالا با چغر شروع کنید.", True))
        text = "هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید. این کار کمک می‌کند تا برنامه هر روز سرِ جایش بماند."
        self.assertEqual(self._down(text, 5), ("هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید.", True))
        self.assertEqual(narration.whole_part("آب به همهٔ ردیف‌ها می‌رسد، که باعث می‌شود محصول یکدست رشد کند و سود بیشتر شود", 30), "آب به همهٔ ردیف‌ها می‌رسد.")
        self.assertEqual(narration.whole_part("یک جملهٔ بلندِ بی نشانه‌گذاری که هیچ جای سالمی برای بریدن ندارد", 20), "")

    def test_the_news_source_always_stays(self):
        """خبر بی منبع گفته نمی‌شود: نه از قاعده، نه از جوابِ مدل."""
        text = "به گزارشِ مهر، نوجوانانِ والیبالِ نشسته قهرمانِ جهان شدند، این نخستین طلای این رده در تاریخِ ورزشِ ایران است."
        self.assertEqual(self._down(text, 5), ("به گزارشِ مهر، نوجوانانِ والیبالِ نشسته قهرمانِ جهان شدند.", True))
        self.assertEqual(self._model(text, "نوجوانان قهرمان شدند.")[0], "به گزارشِ مهر، نوجوانانِ والیبالِ نشسته قهرمانِ جهان شدند.")

    def test_the_model_never_rewrites_the_news(self):
        """فیلم‌نامهٔ ۳۲ چغر: «در فهرستِ تیمِ لهستانی» با بازنویسیِ مدل شد «در تیمِ لهستان»؛ یعنی خبرِ نادرست."""
        text = "به گزارشِ ایرنا، پدیدهٔ جوانِ والیبالِ ایران، در فهرستِ تیمِ لهستانی قرار گرفت."
        self.assertEqual(self._model(text, "به گزارشِ ایرنا، جوان والیبال ایران، در تیم لهستان قرار گرفت."), (text, False))
        self.assertEqual(self._model(text, "به گزارشِ ایرنا، جوان والیبال ایران، در تیم لهستان قرار گرفت.", seconds=3), (text, False))

    def test_a_condition_is_not_left_without_its_answer(self):
        """«اگر تیم ببرد» تنها جمله نیست."""
        self.assertEqual(narration.whole_part("اگر فشارِ آب کم باشد، آبپاش یکنواخت نمی‌چرخد و ردیفِ آخر خشک می‌ماند.", 22), "")

    def test_an_answer_that_is_still_too_long_or_brings_a_new_number_is_not_used(self):
        """جوابِ مدل هم سنجیده می‌شود."""
        text = "هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید. این کار کمک می‌کند تا برنامه هر روز سرِ جایش بماند."
        for answer in ("هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید و صبح دوباره نگاهش کنید تا یادتان بماند", "در ۷ روز نتیجه بگیرید."):
            self.assertEqual(self._model(text, answer)[0], "هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید.")
        self.assertEqual(self._model(text, "هر شب ساعتِ تمرینِ فردا را بنویسید."), ("هر شب ساعتِ تمرینِ فردا را بنویسید.", True))

    def test_a_new_script_is_fitted_scene_by_scene(self):
        """گفتارِ بلندِ فیلم‌نامه همان موقعِ نوشتن کوتاه می‌شود و متنِ قبلی در شرحِ اصلاح می‌ماند."""
        scenes = [{"narration": "آب به هر ردیف یکسان می‌رسد.", "duration": 5}, {"narration": "", "duration": 5},
                  {"narration": "برای برنامه‌ریزی و دستیابی به اهدافتان در هر روزِ هفته، همین حالا با چغر شروع کنید.", "duration": 4}]
        with patch("apps.ai.services.recorded_json_call", side_effect=RuntimeError("down")):
            fixes = narration.fit_script(scenes)
        self.assertEqual([s["narration"] for s in scenes], ["آب به هر ردیف یکسان می‌رسد.", "", "همین حالا با چغر شروع کنید."])
        self.assertEqual([f["scene"] for f in fixes], [3])
        self.assertIn("اهدافتان", fixes[0]["fix"])


class NarrateSceneTests(TestCase):
    """The orchestration, with ffmpeg stubbed — it is not installed here and
    these tests are about the decisions, not about the filters."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (ساختِ دادهٔ لازم پیش از اجرای هر متد)."""
        from apps.stores.models import Store

        owner = User.objects.create_user("narr-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="فروشگاه صدا")
        self.tmp = Path(__file__).resolve().parent / "_audio_tmp"
        self.tmp.mkdir(exist_ok=True)

    def tearDown(self):
        """پاک‌سازیِ پس از هر آزمون."""
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, text, *, reports, tts=None, target=5.0, seconds=1.0):
        """Run one scene with a scripted sequence of QC verdicts. `seconds`: طولِ صدای هر برداشت (عدد یا فهرست)."""
        tts = tts or FakeTTS()
        made = []
        self.tempos = []

        def fake_silence(duration, out_path, **kwargs):
            """ابزارِ کمکیِ درونیِ آزمون: fake silence."""
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            Path(out_path).write_bytes(b"")
            made.append(("silence", duration))
            return Path(out_path)

        def fake_fit(audio_path, out_path, target_duration, **kwargs):
            """ابزارِ کمکیِ درونیِ آزمون: fake fit."""
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            Path(out_path).write_bytes(b"\0")
            self.tempos.append(kwargs.get("max_tempo"))
            return Path(out_path)

        lengths = {"side_effect": list(seconds)} if isinstance(seconds, (list, tuple)) else {"return_value": seconds}
        with patch.object(narration, "make_silence", fake_silence), \
                patch.object(narration, "fit_audio", fake_fit), \
                patch.object(narration, "probe_duration", **lengths), \
                patch.object(narration.qc, "check", side_effect=list(reports)):
            result = narration.narrate_scene(
                tts=tts, text=text, target_duration=target,
                out_path=self.tmp / "scene.m4a", work_dir=self.tmp / "work",
                store=self.store, scene_label="صحنه ۱",
            )
        result.made = made
        return result

    def _report(self, score, *, fixable=None, resynth=None):
        """ابزارِ کمکیِ آزمون: report."""
        return qc.AudioQCReport(
            axes=[qc.Axis(qc.AUDIBLE, score)],
            overall=score,
            verdict=qc.verdict_for(score),
            code_fixable=fixable or [],
            needs_resynthesis=resynth or [],
        )

    def test_a_scene_with_no_narration_gets_real_silence(self):
        """§7: «برای صحنه‌های بدون حرف، سکوت می‌گذاریم نه صدای الکی»."""
        result = self._run("", reports=[])
        self.assertTrue(result.silent)
        self.assertEqual(result.made, [("silence", 5.0)])

    def test_silence_is_not_scored(self):
        """«شنیده شدن: ۰» on a scene we deliberately left quiet would be the
        system flagging its own correct behaviour."""
        self.assertIsNone(self._run("", reports=[]).report)

    def test_the_voice_is_given_the_spoken_form(self):
        """آزمون: the voice is given the spoken form."""
        tts = FakeTTS()
        self._run("کفش Nike", reports=[self._report(95)], tts=tts)
        self.assertIn("نایکی", tts.said[0])

    def test_a_good_take_is_not_retried(self):
        """آزمون: a good take is not retried."""
        tts = FakeTTS()
        self._run("سلام", reports=[self._report(95)], tts=tts)
        self.assertEqual(len(tts.said), 1)

    def test_a_voice_slower_than_the_estimate_gets_a_shorter_line_not_a_cut(self):
        """گویندهٔ کند: جمله از روی طولِ واقعیِ صدا کوتاه و دوباره خوانده می‌شود؛ زیرنویس هم همان متن را دارد."""
        tts = FakeTTS()
        text = "هر شب ساعتِ تمرین را بنویسید. صبح دوباره نگاهش کنید."
        with patch("apps.ai.services.recorded_json_call", side_effect=RuntimeError("down")):
            result = self._run(text, reports=[self._report(95)], tts=tts, seconds=[8.0, 4.4])
        self.assertEqual(len(tts.said), 2)
        self.assertEqual(result.written_text, "هر شب ساعتِ تمرین را بنویسید.")
        self.assertTrue(result.tightened)
        self.assertEqual(self.tempos, [narration.MAX_TEMPO])
        self.assertIn("کوتاه‌تر نوشته شد", " ".join(result.warnings))

    def test_a_line_that_cannot_be_shortened_is_read_faster(self):
        """آخرین راه تندتر خواندن است، نه انداختنِ واژهٔ آخر؛ و مالک خبردار می‌شود."""
        with patch("apps.ai.services.recorded_json_call", side_effect=RuntimeError("down")):
            result = self._run("سلام دوستان", reports=[self._report(95)], seconds=7.0)
        self.assertEqual(self.tempos, [narration.LAST_TEMPO])
        self.assertIn("تندتر خوانده می‌شود", " ".join(result.warnings))

    def test_a_bad_take_is_made_again(self):
        """§7: «اگر بد بود، دوباره ساخته می‌شود»."""
        tts = FakeTTS()
        self._run(
            "سلام",
            reports=[self._report(30, resynth=[qc.AUDIBLE]),
                     self._report(92)],
            tts=tts,
        )
        self.assertEqual(len(tts.said), 2)

    def test_the_best_take_wins_not_the_last(self):
        """A retry is allowed to come out worse. Keeping whatever finished last
        means sometimes shipping the worse take after paying for both."""
        result = self._run(
            "سلام",
            reports=[self._report(64, resynth=[qc.AUDIBLE]),
                     self._report(20, resynth=[qc.AUDIBLE])],
        )
        self.assertEqual(result.report.overall, 64)

    def test_a_filter_is_tried_before_the_voice_engine(self):
        """Loudness is fixable for free; asking for the same sentence again
        would return the same quiet audio."""
        tts = FakeTTS()
        with patch.object(narration, "normalize_audio") as normalize:
            normalize.side_effect = lambda src, dst, **kw: (
                Path(dst).write_bytes(b"\0") or Path(dst)
            )
            self._run(
                "سلام",
                reports=[self._report(55, fixable=[qc.LEVEL]), self._report(90)],
                tts=tts,
            )
        self.assertEqual(len(tts.said), 1)

    def test_the_first_failure_is_not_hidden(self):
        """No audio at all must not become a silent gap in a finished video
        that nobody was told about."""
        from services.audio.tts import TTSError

        with self.assertRaises(TTSError):
            self._run("سلام", reports=[], tts=FakeTTS(fail_times=1))

    def test_unknown_words_are_reported_to_the_shop(self):
        """آزمون: unknown words are reported to the shop."""
        result = self._run("کفش Hoka", reports=[self._report(95)])
        self.assertTrue(any("Hoka" in w for w in result.warnings))


class SummaryTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Summary Tests» (پایه: SimpleTestCase)."""

    def _scene(self, score=None, silent=False, attempts=1):
        """ابزارِ کمکیِ آزمون: scene."""
        report = None
        if score is not None:
            report = qc.AudioQCReport(
                axes=[qc.Axis(qc.AUDIBLE, score)], overall=score,
                verdict=qc.verdict_for(score),
            )
        return narration.SceneAudio(
            path=Path("scene.m4a"), report=report, silent=silent, attempts=attempts,
        )

    def test_the_track_scores_its_worst_scene_not_its_average(self):
        """A video is watched start to finish. One unlistenable scene is what
        the viewer remembers, and a mean describes an experience nobody has."""
        summary = narration.summarize([self._scene(95), self._scene(40), self._scene(95)])
        self.assertEqual(summary["overall"], 40)

    def test_it_names_the_scene_to_look_at(self):
        """آزمون: it names the scene to look at."""
        summary = narration.summarize([self._scene(95), self._scene(40)])
        self.assertIn("weakest_scene", summary)

    def test_a_track_nobody_could_score_says_so(self):
        """آزمون: a track nobody could score says so."""
        summary = narration.summarize([self._scene(silent=True), self._scene(silent=True)])
        self.assertEqual(summary["verdict"], "UNJUDGED")
        self.assertIsNone(summary["overall"])

    def test_silent_scenes_do_not_drag_the_score_down(self):
        """آزمون: silent scenes do not drag the score down."""
        summary = narration.summarize([self._scene(90), self._scene(silent=True)])
        self.assertEqual(summary["overall"], 90)
        self.assertEqual(summary["silent"], 1)

    def test_retries_are_counted_for_the_shop_to_see(self):
        """آزمون: retries are counted for the shop to see."""
        summary = narration.summarize([self._scene(90, attempts=2), self._scene(90)])
        self.assertEqual(summary["retries"], 1)


class NodeOutputChoiceTests(SimpleTestCase):
    """از چند فایلِ برگشتیِ گره، خودِ گفتار برداشته می‌شود نه نمونهٔ لحن (پیش‌تر صدای لحن‌دار چند ثانیه نمونه بود)."""

    def _pick(self, names, primary="", out=""):
        """نامِ فایلی که `output_file` برمی‌دارد."""
        import tempfile
        from types import SimpleNamespace

        from services.audio import node_audio

        with tempfile.TemporaryDirectory() as folder:
            for name in names:
                (Path(folder) / name).write_bytes(b"RIFF")
            job = SimpleNamespace(result={"meta": {"primary": primary}}, payload={"out": out}, outputs=lambda: [{"name": n} for n in names])
            with patch("apps.compute.services.output_path", side_effect=lambda _job, name: Path(folder) / name):
                found = node_audio.output_file(job)
        return found.name if found else None

    def test_the_speech_wins_over_the_tone_sample(self):
        """آزمون: primary، بعد نامِ خواسته‌شده، بعد هر چیزی جز ref."""
        self.assertEqual(self._pick(["ref-tone.wav", "speech.wav"], primary="speech.wav"), "speech.wav")
        self.assertEqual(self._pick(["ref-tone.wav", "speech.wav"], out="speech.wav"), "speech.wav")
        self.assertEqual(self._pick(["ref-tone.wav", "speech.wav"]), "speech.wav")
        self.assertIsNone(self._pick(["log.txt"]))

    def test_compressed_music_of_the_node_is_found(self):
        """آزمون: عاملِ ۲٫۵۹ موسیقی را m4a می‌فرستد."""
        self.assertEqual(self._pick(["music.m4a"], primary="music.m4a", out="music.wav"), "music.m4a")
