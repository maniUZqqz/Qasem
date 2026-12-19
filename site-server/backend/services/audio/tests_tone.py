"""آزمون‌های «لحن و احساسِ صدا»: فهرست و اعتبارسنجیِ لحن، نگاشتِ بومیِ هر موتور، پردازشِ صوتیِ باقی‌مانده (با ffmpeg و سیگنالِ
ساختگیِ شبیهِ گفتار)، سنجشِ عینی (F0، سرعت، روشنی) و اتصال به گوینده‌ها. هیچ مدل یا شبکه‌ای لازم نیست.

Tone layer tests. The DSP/measure tests use a synthetic «speech-like» signal (harmonic voice with syllable bursts and pauses) so
they are deterministic and need only ffmpeg + numpy; the Piper-with-real-Persian-voice evidence is in the build report, not here.
"""
import shutil
import tempfile
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import patch

import numpy as np
from django.test import SimpleTestCase

from services.audio import tone, tone_dsp, tone_measure, tts

TMP = Path(tempfile.mkdtemp(prefix="nm-tone-tests-"))
HAVE_FFMPEG = bool(shutil.which("ffmpeg"))


def speech_like(f0=120.0, seconds=4.0, sr=22050, path=None):
    """سیگنالِ ساختگیِ شبیهِ گفتار: صدای هارمونیک با F0 ثابت، «هجا»هایی ۴ بار در ثانیه و دو مکثِ ۰٫۴ثانیه‌ای؛ مسیرِ wav را برمی‌گرداند."""
    t = np.arange(int(seconds * sr)) / sr
    sig = np.zeros_like(t)
    for k in range(1, 25):
        sig += np.sin(2 * np.pi * f0 * k * t) / k
    env = 0.55 + 0.45 * np.sin(2 * np.pi * 4.0 * t - np.pi / 2)        # هجاها
    for start in (1.2, 2.6):                                            # دو مکث
        env[(t >= start) & (t < start + 0.4)] = 0.0
    sig = 0.25 * sig / np.max(np.abs(sig)) * env
    path = Path(path or TMP / f"speech_{f0:.0f}_{seconds}.wav")
    data = (np.clip(sig, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())
    return path


class ToneSpecTests(SimpleTestCase):
    """فهرست، شدت، ریزتنظیم، اعتبارسنجی و انتخاب."""

    def test_catalogue_has_the_eight_tones_plus_neutral(self):
        """هشت لحنِ خواسته + خنثی؛ هر کدام نام و توضیحِ فارسی دارد."""
        keys = {t["key"] for t in tone.catalogue()}
        self.assertEqual(keys, {"neutral", "warm_friendly", "cheerful_energetic", "calm_assured", "serious_formal", "excited", "empathetic_sad",
                                "storyteller", "promo_hype"})
        for row in tone.catalogue():
            self.assertTrue(row["label"] and row["short"])

    def test_neutral_changes_nothing(self):
        """بی‌لحن ⇒ محورها خنثی و `active` نادرست."""
        self.assertTrue(tone.ToneSpec("neutral").axes().is_neutral())
        self.assertFalse(tone.ToneSpec().active)

    def test_intensity_scales_the_axes_and_everything_is_capped(self):
        """کم < متوسط < زیاد؛ و هیچ محوری از سقفِ طبیعی‌بودن نمی‌گذرد حتی با ریزتنظیمِ بیشینه."""
        low, mid, high = (tone.ToneSpec("excited", i).axes() for i in ("low", "medium", "high"))
        self.assertLess(low.rate, mid.rate)
        self.assertLess(mid.rate, high.rate)
        worst = tone.ToneSpec("excited", "high", rate=15, pitch=2).axes()
        self.assertLessEqual(worst.rate, tone.CAPS["rate"])
        self.assertLessEqual(worst.pitch, tone.CAPS["pitch"])
        self.assertLessEqual(worst.loud, tone.CAPS["loud"])

    def test_sad_goes_the_opposite_way_of_excited(self):
        """جهتِ محورها با پژوهشِ احساسِ صدا می‌خواند: غمگین کندتر، بم‌تر، تیره‌تر؛ هیجان‌زده برعکس."""
        sad, hot = tone.ToneSpec("empathetic_sad").axes(), tone.ToneSpec("excited").axes()
        self.assertLess(sad.rate, 0)
        self.assertGreater(hot.rate, 0)
        self.assertLess(sad.pitch, 0)
        self.assertGreater(hot.pitch, 0)
        self.assertLess(sad.bright, 0)
        self.assertGreater(hot.bright, 0)
        self.assertGreater(sad.pause, 1.0)
        self.assertLess(hot.pause, 1.0)

    def test_validation_errors_are_persian(self):
        """لحن/شدت/ریزتنظیمِ نامعتبر ⇒ `ToneError` با پیامِ فارسی."""
        for bad in ({"tone": "angry"}, {"tone": "excited", "intensity": "max"}, {"tone": "excited", "tone_rate": 40}, {"tone": "excited", "tone_pitch": 5},
                    {"tone": "excited", "tone_rate": "x"}):
            with self.assertRaises(tone.ToneError) as ctx:
                tone.ToneSpec.from_dict(bad)
            self.assertRegex(str(ctx.exception), r"[آ-ی]")

    def test_old_or_broken_saved_data_never_raises(self):
        """دادهٔ قدیمی/خراب با strict=False بی‌صدا به بی‌لحن می‌رود."""
        self.assertFalse(tone.ToneSpec.from_dict({"tone": "zzz"}, strict=False).active)
        self.assertFalse(tone.ToneSpec.from_dict(None, strict=False).active)

    def test_fingerprint_changes_with_every_input(self):
        """اثرِ انگشت (کلیدِ کشِ نمونه) با لحن، شدت و ریزتنظیم عوض می‌شود."""
        base = tone.ToneSpec("excited").fingerprint()
        self.assertNotEqual(base, tone.ToneSpec("excited", "high").fingerprint())
        self.assertNotEqual(base, tone.ToneSpec("excited", rate=3).fingerprint())
        self.assertNotEqual(base, tone.ToneSpec("calm_assured").fingerprint())
        self.assertEqual(base, tone.ToneSpec("excited").fingerprint())

    def test_suggest_by_pillar_kind_goal(self):
        """پیشنهاد: لحنِ ستونِ هویت ⇒ واژه‌های ستون ⇒ قالب ⇒ هدف ⇒ دوستانه."""
        self.assertEqual(tone.suggest("post", "x", "sales", "serious_formal")[0], "serious_formal")
        self.assertEqual(tone.suggest("post", "تخفیف و حراجِ آخرِ هفته")[0], "promo_hype")
        self.assertEqual(tone.suggest("post", "آموزش و نکته")[0], "calm_assured")
        self.assertEqual(tone.suggest("reel")[0], "cheerful_energetic")
        self.assertEqual(tone.suggest("", "", "education")[0], "calm_assured")
        self.assertEqual(tone.suggest()[0], "warm_friendly")
        for key in ("reel", "story", "post"):
            self.assertTrue(tone.suggest(key)[1])

    def test_resolve_precedence(self):
        """انتخابِ کاربر برای کار > پیش‌فرضِ فروشگاه > هویتِ کانال > پیشنهادِ برنامه‌ریز > هیچ."""
        store = SimpleNamespace(profile=SimpleNamespace(voice_profile={"tone": "calm_assured", "tone_intensity": "high"}))
        self.assertEqual(tone.resolve(store, override={"tone": "excited"}, kind="reel")[1], "item")
        spec, src = tone.resolve(store, kind="reel")
        self.assertEqual((spec.tone, spec.intensity, src), ("calm_assured", "high", "store"))
        bare = SimpleNamespace(profile=SimpleNamespace(voice_profile={}))
        self.assertEqual(tone.resolve(bare, identity_tone="storyteller", kind="reel")[1], "identity")
        self.assertEqual(tone.resolve(bare, kind="reel")[1], "planner")
        self.assertEqual(tone.resolve(bare)[1], "none")
        self.assertEqual(tone.resolve(bare, override={"tone": "neutral"}, kind="reel")[0].key, "neutral")

    def test_options_include_every_engine_and_an_honest_note(self):
        """گزینه‌های فرم: پشتیبانیِ هر موتور (بومی/ترکیبی/پس‌پردازش) و یادداشتِ «احساسِ واقعی نیست»."""
        opts = tone.options()
        for engine in ("piper", "edge", "azure", "openai_tts", "elevenlabs", "moss", "gtts", "clone"):
            self.assertIn(engine, opts["engines"])
        self.assertIn("نه احساسِ واقعیِ انسان", opts["note"])
        self.assertEqual([i["key"] for i in opts["intensities"]], ["low", "medium", "high"])


class NativeMappingTests(SimpleTestCase):
    """هر موتور بخشی از دستور را خودش اجرا می‌کند و بقیه برای پردازش می‌ماند."""

    def test_piper_does_rate_variation_and_pause_natively(self):
        """Piper: length/noise scale و مکثِ جمله‌ها بومی؛ زیروبمی و روشنی با پردازش."""
        n = tone.native_for("piper", tone.ToneSpec("excited"), base={"sentence_silence": 0.25})
        self.assertEqual(n.done, {"rate", "variation", "pause"})
        self.assertGreater(n.params["noise_mul"], 1.0)
        self.assertLess(n.params["sentence_silence"], 0.25)
        sad = tone.native_for("piper", tone.ToneSpec("empathetic_sad"), base={"sentence_silence": 0.25})
        self.assertGreater(sad.params["sentence_silence"], 0.25)
        self.assertLess(sad.params["noise_mul"], 1.0)

    def test_edge_and_azure_use_ssml_prosody_with_gender_aware_hz(self):
        """Edge/Azure: سرعت درصدی و زیروبمی به هرتز؛ مردانه و زنانه مقدارِ هرتزِ متفاوت می‌گیرند."""
        male = tone.native_for("edge", tone.ToneSpec("excited"), gender="male")
        female = tone.native_for("edge", tone.ToneSpec("excited"), gender="female")
        self.assertEqual(male.done, {"rate", "pitch"})
        self.assertGreater(male.params["rate"], 0)
        self.assertGreater(male.params["pitch_hz"], 0)
        self.assertGreater(female.params["pitch_hz"], male.params["pitch_hz"])
        self.assertLess(tone.native_for("azure", tone.ToneSpec("empathetic_sad")).params["pitch_hz"], 0)

    def test_instruction_engines_are_hybrid(self):
        """OpenAI/ElevenLabs: دستورِ سبک/برچسب + نیمی از پردازش برای اطمینان؛ MOSS: نمونه‌برداری و فاصله."""
        o = tone.native_for("openai_tts", tone.ToneSpec("calm_assured"))
        self.assertIn("calm", o.params["instructions"].lower())
        self.assertLess(o.dsp_share, 1.0)
        e = tone.native_for("elevenlabs", tone.ToneSpec("excited"))
        self.assertEqual(e.params["tag"], "excited")
        self.assertLess(e.params["stability"], tone.native_for("elevenlabs", tone.ToneSpec("serious_formal")).params["stability"])
        m = tone.native_for("moss", tone.ToneSpec("storyteller"))
        self.assertEqual(m.done, {"variation", "pause"})
        self.assertGreater(m.params["gap"], 0.3)
        self.assertGreater(m.params["temperature"], 0.8)

    def test_clone_never_shifts_pitch_and_gtts_does_everything_in_post(self):
        """صدای کلون‌شده: زیروبمی دست نمی‌خورد؛ gTTS: هیچ‌چیز بومی نیست."""
        self.assertFalse(tone.native_for("clone", tone.ToneSpec("excited")).allow_pitch)
        self.assertEqual(tone.native_for("gtts", tone.ToneSpec("excited")).done, set())

    def test_neutral_gives_empty_native(self):
        """بی‌لحن ⇒ هیچ پارامتر و هیچ کاری."""
        n = tone.native_for("piper", tone.ToneSpec("neutral"))
        self.assertEqual((n.params, n.done), ({}, set()))

    def test_merge_prosody_sums_profile_and_tone(self):
        """سرعت/زیروبمیِ پروفایلِ فروشگاه با لحن جمع می‌شود و سقفِ ±۵۰ دارد."""
        out = tts._merge_prosody({"rate": "+10%", "pitch": "-5Hz", "volume": "+5%"}, {"rate": 8, "pitch_hz": 12})
        self.assertEqual((out["rate"], out["pitch"], out["volume"]), ("+18%", "+7Hz", "+5%"))
        self.assertNotIn("rate", tts._merge_prosody({"rate": "+5%"}, {"rate": -5}))
        self.assertEqual(tts._merge_prosody({"rate": "+45%"}, {"rate": 30})["rate"], "+50%")
        self.assertEqual(tts._merge_prosody({"rate": "+5%"}, {}), {"rate": "+5%"})

    def test_reference_filter_never_touches_pitch_and_is_whitelisted(self):
        """فیلترِ مرجعِ هم‌لحنِ MOSS: فقط atempo/highshelf/volume؛ فیلترِ نامجاز یا تزریق رد می‌شود."""
        flt = tone_dsp.reference_filter(tone.ToneSpec("excited", "high"))
        self.assertIn("atempo", flt)
        self.assertNotIn("rubberband", flt)
        self.assertNotIn("asetrate", flt)
        self.assertEqual(tone_dsp.safe_reference_filter(flt), flt)
        for bad in ("rubberband=pitch=1.2", "atempo=1.1,movie=/etc/passwd", "volume=3dB;rm", "", "atempo=1.1,anull"):
            self.assertEqual(tone_dsp.safe_reference_filter(bad), "")
        self.assertEqual(tone_dsp.reference_filter(tone.ToneSpec("neutral")), "")


class PiperConfigTests(SimpleTestCase):
    """Piper لحن را به length/noise scale می‌رساند (بدونِ مدل، با صدای ساختگی)."""

    def _voice(self):
        """صدای ساختگی با تنظیمِ پیش‌فرضِ یک صدای فارسی."""
        return SimpleNamespace(config=SimpleNamespace(length_scale=1.0, noise_scale=0.667, noise_w_scale=0.8))

    def test_tone_changes_length_and_noise_scale_but_not_noise_w(self):
        """هیجان‌زده: length کمتر (تندتر) و noise_scale بیشتر؛ noise_w دست‌نخورده (مدتِ واج‌ها را نمی‌لرزاند)."""
        plain = tts.PiperProvider("fa_IR-gyro-medium")
        hot = tts.PiperProvider("fa_IR-gyro-medium")
        hot.set_tone(tone.ToneSpec("excited", "high"))
        a, b = plain._config(self._voice()), hot._config(self._voice())
        self.assertLess(b.length_scale, a.length_scale)
        self.assertGreater(b.noise_scale, 0.667)
        self.assertEqual(b.noise_w_scale, a.noise_w_scale)

    def test_sad_is_slower_and_flatter(self):
        """غمگین: length بیشتر و noise_scale کمتر."""
        sad = tts.PiperProvider("fa_IR-gyro-medium")
        sad.set_tone(tone.ToneSpec("empathetic_sad"))
        cfg = sad._config(self._voice())
        self.assertGreater(cfg.length_scale, 1.0)
        self.assertLess(cfg.noise_scale, 0.667)

    def test_no_tone_means_exactly_the_old_config(self):
        """بدونِ لحن، پیکربندی دقیقاً مثلِ پیش است (هیچ اثری روی فروشگاه‌هایی که لحن نمی‌خواهند)."""
        cfg = tts.PiperProvider("fa_IR-gyro-medium")._config(self._voice())
        self.assertEqual((cfg.length_scale, cfg.noise_scale, cfg.noise_w_scale), (1.0, None, None))


@skipUnless(HAVE_FFMPEG, "ffmpeg لازم است")
class DspAndMeasureTests(SimpleTestCase):
    """پردازشِ باقی‌مانده و سنجشِ عینی روی سیگنالِ ساختگی."""

    def test_measure_reads_the_pitch_of_a_known_voice(self):
        """F0 صدای ساختگیِ ۱۲۰ و ۲۲۰ هرتز در ±۴٪ خوانده می‌شود."""
        for f0 in (120.0, 220.0):
            got = tone_measure.measure(speech_like(f0))["f0_median"]
            self.assertAlmostEqual(got / f0, 1.0, delta=0.04, msg=f"{f0} -> {got}")

    def test_pitch_shift_up_and_down_are_both_measured(self):
        """هیجان‌زده زیرتر و غمگین بم‌تر از ورودی اندازه‌گیری می‌شود (اندازه‌گیریِ پایین‌رفتن هم درست است)."""
        src = speech_like(120.0)
        base = tone_measure.measure(src)["f0_median"]
        hot = tone_dsp.apply(src, TMP / "hot.wav", tone.ToneSpec("excited", "high"), tone.native_for("gtts", tone.ToneSpec("excited", "high")))
        sad = tone_dsp.apply(src, TMP / "sad.wav", tone.ToneSpec("empathetic_sad", "high"), tone.native_for("gtts", tone.ToneSpec("empathetic_sad", "high")))
        self.assertGreater(tone_measure.measure(hot)["f0_median"], base * 1.08)
        self.assertLess(tone_measure.measure(sad)["f0_median"], base * 0.92)

    def test_rate_moves_the_intended_way(self):
        """هیجان‌زده: کوتاه‌تر (تندتر)؛ غمگین: بلندتر (کندتر)."""
        src = speech_like(150.0)
        m0 = tone_measure.measure(src)
        hot = tone_measure.measure(tone_dsp.apply(src, TMP / "h2.wav", tone.ToneSpec("excited", "high"), tone.native_for("gtts", tone.ToneSpec("excited"))))
        sad = tone_measure.measure(tone_dsp.apply(src, TMP / "s2.wav", tone.ToneSpec("empathetic_sad", "high"), tone.native_for("gtts", tone.ToneSpec("empathetic_sad"))))
        self.assertLess(hot["speech_s"], m0["speech_s"])
        self.assertGreater(sad["speech_s"], m0["speech_s"])

    def test_brightness_shelf_moves_the_spectral_tilt(self):
        """فقط محورِ روشنی (لحنِ آزمایشیِ تک‌محوره): روشن ⇒ شیبِ طیفی بالاتر، تیره ⇒ پایین‌تر (بدونِ اثرِ کشش/تغییرِ زیروبمی روی سیگنالِ ساختگی)."""
        src = speech_like(150.0)
        m0 = tone_measure.measure(src)
        extra = {"t_bright": tone.Tone("t_bright", "روشن", "", tone.Axes(bright=4.0)), "t_dark": tone.Tone("t_dark", "تیره", "", tone.Axes(bright=-4.0))}
        with patch.dict(tone.TONES, extra):
            up = tone_measure.measure(tone_dsp.apply(src, TMP / "b1.wav", tone.ToneSpec("t_bright"), tone.native_for("gtts", tone.ToneSpec("t_bright"))))
            down = tone_measure.measure(tone_dsp.apply(src, TMP / "b2.wav", tone.ToneSpec("t_dark"), tone.native_for("gtts", tone.ToneSpec("t_dark"))))
        self.assertGreater(up["tilt_db"], m0["tilt_db"] + 1.0)
        self.assertLess(down["tilt_db"], m0["tilt_db"] - 1.0)

    def test_loudness_is_kept_near_minus_18_with_the_tone_offset(self):
        """بلندیِ خروجی نزدیکِ −۱۸ LUFS + جابه‌جاییِ لحن می‌ماند (هیجان‌زده کمی بلندتر، غمگین کمی آرام‌تر)."""
        src = speech_like(130.0, seconds=6.0)
        hot = tone_measure.lufs(tone_dsp.apply(src, TMP / "h3.wav", tone.ToneSpec("excited"), tone.native_for("gtts", tone.ToneSpec("excited"))))
        sad = tone_measure.lufs(tone_dsp.apply(src, TMP / "s3.wav", tone.ToneSpec("empathetic_sad"), tone.native_for("gtts", tone.ToneSpec("empathetic_sad"))))
        self.assertAlmostEqual(hot, -18 + tone.ToneSpec("excited").axes().loud, delta=1.2)
        self.assertAlmostEqual(sad, -18 + tone.ToneSpec("empathetic_sad").axes().loud, delta=1.2)
        self.assertGreater(hot, sad)

    def test_axes_done_natively_are_not_applied_twice(self):
        """محورهایی که موتور خودش انجام داده (done) دوباره اعمال نمی‌شوند: فیلترِ Edge بدونِ tempo و زیروبمی است؛ Piper فقط سهمِ
        باقی‌ماندهٔ اندازه‌گیری‌شدهٔ سرعت (`PIPER_RATE_RESIDUAL`) را با پردازش می‌گیرد، نه کلِ آن را."""
        spec = tone.ToneSpec("excited", "high")
        rate = spec.axes().rate
        edge = tone_dsp.build_filter(spec, tone.native_for("edge", spec))
        self.assertNotIn("rubberband", edge)                                  # سرعت و زیروبمی را SSML انجام داده
        flt = tone_dsp.build_filter(spec, tone.native_for("piper", spec))
        self.assertIn("tempo=%.4f" % (1 + rate * tone.PIPER_RATE_RESIDUAL / 100.0), flt)
        self.assertIn("pitch=", flt)
        both = tone_dsp.build_filter(spec, tone.native_for("gtts", spec))
        self.assertIn("tempo=%.4f" % (1 + rate / 100.0), both)               # gTTS چیزِ بومی ندارد ⇒ کلِ سرعت با پردازش
        self.assertNotEqual(flt, both)

    def test_residual_is_ignored_for_axes_the_engine_does_not_do(self):
        """`residual` فقط برای محورِ done معنا دارد؛ موتورِ بی‌residual (MOSS) سرعت را کامل به پردازش می‌دهد."""
        spec = tone.ToneSpec("calm_assured", "medium")
        flt = tone_dsp.build_filter(spec, tone.native_for("moss", spec))
        self.assertIn("tempo=%.4f" % (1 + spec.axes().rate / 100.0), flt)
        self.assertEqual(tone.native_for("moss", spec).residual, {})

    def test_clone_keeps_the_pitch(self):
        """برای صدای کلون‌شده (use_pitch=False) زیروبمی تغییر نمی‌کند."""
        src = speech_like(125.0)
        out = tone_dsp.apply(src, TMP / "c.wav", tone.ToneSpec("excited", "high"), tone.native_for("clone", tone.ToneSpec("excited")), use_pitch=False)
        self.assertAlmostEqual(tone_measure.measure(out)["f0_median"] / tone_measure.measure(src)["f0_median"], 1.0, delta=0.04)

    def test_pauses_scale_and_speech_is_untouched(self):
        """ضریبِ مکث ۱٫۵ فقط مکث‌ها را بلند می‌کند: طولِ کل زیاد، ولی بخشِ واک‌دار همان."""
        src = speech_like(120.0)
        x, sr = tone_measure.load_mono(src)
        longer = tone_dsp.scale_pauses(x, sr, 1.6)
        shorter = tone_dsp.scale_pauses(x, sr, 0.6)
        self.assertGreater(len(longer), len(x) + int(0.2 * sr))
        self.assertLess(len(shorter), len(x) - int(0.1 * sr))
        self.assertTrue(np.allclose(tone_dsp.scale_pauses(x, sr, 1.0), x))

    def test_failure_returns_the_original_file(self):
        """نبودِ ffmpeg یا فایلِ خراب ⇒ فایلِ اصلی برگردانده می‌شود، نه خطا."""
        src = speech_like(120.0)
        with patch.object(tone_dsp, "_ffmpeg", return_value="/no/such/ffmpeg"):
            self.assertEqual(tone_dsp.apply(src, TMP / "x.wav", tone.ToneSpec("excited")), src)
        bad = TMP / "bad.wav"
        bad.write_bytes(b"not audio")
        self.assertEqual(tone_dsp.apply(bad, TMP / "y.wav", tone.ToneSpec("excited")), bad)

    def test_neutral_returns_the_same_file_untouched(self):
        """خنثی ⇒ همان فایل (هیچ پردازشی)."""
        src = speech_like(120.0)
        self.assertEqual(tone_dsp.apply(src, TMP / "n.wav", tone.ToneSpec("neutral")), src)

    def test_verify_passes_for_correct_and_fails_for_flat_results(self):
        """`verify`: خروجیِ درست قبول؛ تونِ بی‌اثر (مثلِ خنثی) رد."""
        src = speech_like(120.0)
        spec = tone.ToneSpec("excited", "high")
        good = tone_dsp.apply(src, TMP / "g.wav", spec, tone.native_for("gtts", spec))
        results = {"neutral": tone_measure.measure(src), "excited": tone_measure.measure(good)}
        self.assertTrue(tone_measure.verify(results, specs={"excited": spec})["ok"])
        flat = {"neutral": tone_measure.measure(src), "excited": tone_measure.measure(src)}
        self.assertFalse(tone_measure.verify(flat, specs={"excited": spec})["ok"])


@skipUnless(HAVE_FFMPEG, "ffmpeg لازم است")
class ProviderToneTests(SimpleTestCase):
    """گویندهٔ ساختگی با لحن: پردازش یک بار اعمال می‌شود (حتی زیرِ زنجیره)."""

    class Dummy(tts.BaseTTSProvider):
        """گوینده‌ای که همیشه همان سیگنالِ ساختگی را می‌نویسد."""

        name = "dummy"
        is_local = True
        tone_engine = "gtts"
        calls = 0

        def synthesize(self, text, out_path):
            """سیگنالِ ساختگی را در out_path (با پسوندِ wav) می‌نویسد."""
            type(self).calls += 1
            out = Path(out_path).with_suffix(".wav")
            out.write_bytes(speech_like(120.0).read_bytes())
            return out

    def test_toned_provider_changes_the_audio_and_untoned_does_not(self):
        """بدونِ لحن خروجی دقیقاً همان؛ با لحن خروجی فرق دارد و `describe` لحن را می‌گوید."""
        plain = self.Dummy()
        a = plain.synthesize("سلام دنیا", TMP / "p.wav")
        self.assertEqual(a.read_bytes(), speech_like(120.0).read_bytes())
        hot = self.Dummy()
        hot.set_tone(tone.ToneSpec("excited", "high"))
        b = hot.synthesize("سلام دنیا", TMP / "t.wav")
        self.assertNotEqual(b.read_bytes(), a.read_bytes())
        self.assertGreater(tone_measure.measure(b)["f0_median"], tone_measure.measure(a)["f0_median"] * 1.05)
        self.assertIn("هیجان", hot.describe()["tone"])
        self.assertNotIn("tone", plain.describe())

    def test_chain_applies_the_tone_exactly_once(self):
        """زنجیره لحن را به زیرموتور می‌دهد و خودش دوباره اعمال نمی‌کند: F0 فقط یک بار جابه‌جا می‌شود."""
        solo = self.Dummy()
        solo.set_tone(tone.ToneSpec("excited", "high"))
        one = tone_measure.measure(solo.synthesize("متن", TMP / "one.wav"))["f0_median"]
        chain = tts.ChainTTSProvider([self.Dummy(), self.Dummy()])
        chain.set_tone(tone.ToneSpec("excited", "high"))
        got = tone_measure.measure(chain.synthesize("متن", TMP / "chain.wav"))["f0_median"]
        self.assertAlmostEqual(got / one, 1.0, delta=0.03)

    def test_mp3_request_returns_a_wav_next_to_it(self):
        """وقتی `out_path` .mp3 است، خروجیِ لحن‌دار .wav کنارش است (مثلِ Piper)."""
        hot = self.Dummy()
        hot.set_tone(tone.ToneSpec("calm_assured"))
        out = hot.synthesize("متن", TMP / "z.mp3")
        self.assertEqual(out.suffix, ".wav")
        self.assertTrue(out.is_file())


class StoreToneChoiceTests(SimpleTestCase):
    """انتخابِ لحن برای گوینده: صریح > پروفایلِ پیش‌نمایش > پیش‌فرضِ فروشگاه > هویتِ کانال."""

    def test_explicit_tone_wins_then_profile_then_store(self):
        """ترتیبِ اولویت در `_choose_tone`."""
        store = SimpleNamespace(profile=SimpleNamespace(voice_profile={"tone": "calm_assured"}))
        self.assertEqual(tts._choose_tone(store, None, {"tone": "excited"}).tone, "excited")
        prof = SimpleNamespace(tone="storyteller", tone_spec=lambda: tone.ToneSpec("storyteller"))
        self.assertEqual(tts._choose_tone(store, prof, None).tone, "storyteller")
        self.assertEqual(tts._choose_tone(store, None, None).tone, "calm_assured")
        bare = SimpleNamespace(profile=SimpleNamespace(voice_profile={}))
        # پروفایلِ در حالِ پیش‌نمایش مرجع است: «بدونِ لحنِ پیش‌فرض» لحنِ ذخیره‌شدهٔ فروشگاه را کنار می‌گذارد
        inactive = SimpleNamespace(tone="", tone_spec=lambda: tone.ToneSpec())
        with patch("apps.channel_identity.hooks.identity_tone", return_value=None):
            self.assertIsNone(tts._choose_tone(store, inactive, None))
            self.assertIsNone(tts._choose_tone(bare, None, None))
        with patch("apps.channel_identity.hooks.identity_tone", return_value=tone.ToneSpec("serious_formal")):
            self.assertEqual(tts._choose_tone(bare, None, None).tone, "serious_formal")
