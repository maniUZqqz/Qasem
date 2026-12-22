"""آزمون‌های دورِ دومِ «لحنِ صدا + هویتِ کانال» (voicech2، ۱۲/۲۰): تطبیقِ واژهٔ کامل/صرفی در نگهبان (جنگ ≠ جنگل)، اعمالِ سیاستِ هشتگِ
هویت در خودِ مولدها (کپشنِ محصول و پیش‌نویسِ برنامهٔ بازاریابی)، و طرح/گزارشِ آزمونِ لحن روی گره با چند شدت. همه با فروشگاهِ ساختگی؛
بی‌شبکه، بی‌گره، بی‌مدل.
"""
import copy
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase

from apps.channel_identity import guard, hooks, service, textutil
from apps.channel_identity.tests import BASE
from apps.mktplan.testkit import make_store


class StemMatchTests(SimpleTestCase):
    """`textutil.matches` / `phrase_in`: «ریشه + پسوندِ صرفی»، نه هر پیشوندی."""

    def test_war_is_not_forest(self):
        """«جنگ» در «جنگل» پیدا نمی‌شود ولی «جنگی» و «جنگ‌ها» هست."""
        self.assertFalse(textutil.matches("جنگل", {"جنگ"}))
        self.assertTrue(textutil.matches("جنگی", {"جنگ"}))
        self.assertTrue(textutil.matches("جنگها", {"جنگ"}))

    def test_common_derivations_still_match(self):
        """ورزش ⇐ ورزشی/ورزشکار، کتاب ⇐ کتابش/کتابهایی، و جهتِ برعکس (واژهٔ هویت جمع، متن مفرد)."""
        for word in ("ورزشی", "ورزشکار", "ورزشها"):
            self.assertTrue(textutil.matches(word, {"ورزش"}), word)
        self.assertTrue(textutil.matches("کتابش", {"کتاب"}))
        self.assertTrue(textutil.matches("کتابهایی", {"کتاب"}))
        self.assertTrue(textutil.matches("قهوه", {"قهوهها"}))
        self.assertTrue(textutil.matches("coffees", {"coffee"}))

    def test_unrelated_prefixes_do_not_match(self):
        """کار ≠ کارتون، قهوه ≠ قهوهخانهدار؟ (پسوندِ ناشناخته ⇒ نه)."""
        self.assertFalse(textutil.matches("کارتون", {"کار"}))
        self.assertFalse(textutil.matches("سیبزمینی", {"سیب"}))

    def test_phrase_in(self):
        """عبارتِ چندواژه‌ای پشتِ‌سرِ‌هم و با صرف پیدا می‌شود؛ زیررشته نه."""
        toks = textutil.words("فیلم‌های جنگی جدید و پیاده‌روی در جنگل")
        self.assertTrue(textutil.phrase_in("جنگ", toks))
        self.assertTrue(textutil.phrase_in("فیلم جنگی", toks))
        self.assertFalse(textutil.phrase_in("جنگل بانی", toks))
        self.assertFalse(textutil.phrase_in("جنگ", textutil.words("پیاده‌روی و تمرین در جنگل")))


class GuardWholeWordTests(TestCase):
    """نگهبان روی هویتِ واقعی: موضوعِ ممنوعِ «جنگ» متنِ «جنگل» را نمی‌گیرد."""

    def setUp(self):
        """فروشگاه با هویتِ قهوه + «جنگ» در موضوع‌های ممنوع و قاعدهٔ «هرگز نکن»."""
        _o, self.store, _p = make_store()
        data = copy.deepcopy(BASE)
        data["niche"]["exclude"] = list(data["niche"].get("exclude") or []) + ["جنگ"]
        data["never"] = list(data.get("never") or []) + [{"text": "دربارهٔ جنگ حرف نزن", "words": ["جنگ"]}]
        service.save_version(self.store, data)
        self.ctx = service.context_for(self.store)

    def _codes(self, text):
        """کدهای هشدارِ نگهبان برای یک پست."""
        r = guard.check(self.ctx, guard.Subject(kind="post", text=text))
        return {w["code"] for w in r["warnings"]}

    def test_forest_is_not_flagged(self):
        """«قهوه در جنگل» ⇒ نه topic_excluded و نه never_rule."""
        codes = self._codes("یک فنجان قهوه کنارِ آتش در جنگل؛ دانه‌های تازهٔ قهوه را امتحان کنید")
        self.assertNotIn("topic_excluded", codes)
        self.assertNotIn("never_rule", codes)

    def test_war_is_flagged(self):
        """«جنگ» و «جنگی» همچنان گرفته می‌شوند."""
        codes = self._codes("قهوه و خبرهای جنگی امروز؛ دربارهٔ جنگ بخوانید")
        self.assertIn("topic_excluded", codes)
        self.assertIn("never_rule", codes)


class HashtagPolicyTests(TestCase):
    """`hooks.apply_hashtag_policy` و فراخوانِ آن در مولدها."""

    def setUp(self):
        """فروشگاه با هویتِ قهوه (حداکثر ۵ هشتگ، برند «قهوه_خانه»)."""
        _o, self.store, self.product = make_store()
        service.save_version(self.store, BASE)

    def test_cap_and_branded_tag(self):
        """سقفِ هویت (۵) زیرِ سقفِ مولد (۸) اعمال و هشتگِ برند اول می‌آید؛ تکرار حذف می‌شود."""
        tags = [f"تگ{i}" for i in range(8)]
        out = hooks.apply_hashtag_policy(self.store, tags, 8)
        self.assertEqual(len(out), 5)
        self.assertEqual(out[0], "قهوه_خانه")
        out2 = hooks.apply_hashtag_policy(self.store.pk, ["#قهوه_خانه", "#الف"], 8, prefix="#")
        self.assertEqual(out2, ["#قهوه_خانه", "#الف"])

    def test_zero_max_means_no_tags(self):
        """حداکثرِ ۰ در هویت ⇒ بی‌هشتگ."""
        data = copy.deepcopy(BASE)
        data["visual"]["caption"]["hashtag_max"] = 0
        data["visual"]["caption"]["hashtag_min"] = 0
        service.save_version(self.store, data)
        self.assertEqual(hooks.apply_hashtag_policy(self.store, ["الف", "ب"], 8), [])

    def test_without_identity_nothing_changes(self):
        """فروشگاهِ بی‌هویت، فروشگاهِ ساختگی (pk=0) و None ⇒ همان فهرست تا سقفِ مولد."""
        _o, other, _p = make_store()
        self.assertEqual(hooks.apply_hashtag_policy(other, ["a", "b", "c"], 2), ["a", "b"])
        self.assertEqual(hooks.apply_hashtag_policy(SimpleNamespace(pk=0), ["a"], 8), ["a"])
        self.assertEqual(hooks.apply_hashtag_policy(None, ["a"], 8), ["a"])

    def test_caption_generator_applies_policy(self):
        """`validate_captions` (کپشنِ محصول): ۸ هشتگِ مدل ⇒ ۵ و هشتگِ برند اول."""
        from services.ai.prompts import captions

        item = {"platform": "INSTAGRAM", "short": "قهوهٔ تازه", "medium": "قهوهٔ تازهٔ امروز را بچشید", "long": "قهوهٔ تازهٔ امروز را با دوستانتان بچشید و لذت ببرید",
                "cta": "همین حالا سفارش بده", "hashtags": [f"قهوه{i}" for i in range(8)]}
        captions.validate_captions({"captions": [item]}, ["INSTAGRAM"], product=self.product, strict=False)
        tags = item["hashtags"]                                   # validate_captions اصلاح را درجا روی همان مورد انجام می‌دهد
        self.assertLessEqual(len(tags), 5)
        self.assertEqual(tags[0], "قهوه_خانه")

    def test_mktplan_draft_hashtags_apply_policy(self):
        """`drafts.hashtags_from` با `store_id`: سقفِ هویت و هشتگِ برند."""
        from apps.mktplan import drafts

        f = {"store_id": self.store.pk, "brand": "کافه نمونه", "business": "قهوه، چای، کیک، دمنوش، شکلات داغ", "audience_short": "دانشجوها"}
        tags = drafts.hashtags_from(f, "قهوه ترک", 8)
        self.assertLessEqual(len(tags), 5)
        self.assertEqual(tags[0], "#قهوه_خانه")
        f.pop("store_id")
        self.assertNotIn("#قهوه_خانه", drafts.hashtags_from(f, "قهوه ترک", 8))


class ToneNodePlanTests(SimpleTestCase):
    """`tools/tone_node_plan.py`: طرحِ چندشدتی و گروه‌بندیِ گزارش (بی‌مدل؛ فقط ساختار)."""

    def test_plan_rows_for_two_intensities(self):
        """۴ لحن × ۲ شدت + یک خنثی ⇒ ۹ ردیف با id «لحن@شدت» و فیلترِ مرجع."""
        import importlib.util
        import sys

        path = Path(__file__).resolve().parents[2] / "tools" / "tone_node_plan.py"
        spec = importlib.util.spec_from_file_location("tone_node_plan_t", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "plan.json"
            args = SimpleNamespace(engine="moss", tones="neutral,excited,empathetic_sad,calm_assured,warm_friendly", intensity="high",
                                   intensities="medium,high", text="سلام", voice="mana", seed=7, out=str(out))
            mod._setup = lambda: None
            mod.cmd_plan(args)
            plan = json.loads(out.read_text(encoding="utf-8"))
        ids = [r["id"] for r in plan["tones"]]
        self.assertEqual(len(ids), 9)
        self.assertIn("excited@high", ids)
        self.assertEqual(ids.count("neutral"), 1)
        row = next(r for r in plan["tones"] if r["id"] == "excited@medium")
        self.assertTrue(row["ref_filter"].startswith("atempo="))
        from services.audio import tone as tone_mod

        specs = {r["id"]: tone_mod.ToneSpec(r["key"], r["intensity"]) for r in plan["tones"]}
        groups = mod.by_intensity(specs)
        self.assertEqual(set(groups), {"medium", "high"})
        self.assertEqual(groups["high"]["neutral"], "neutral")
        self.assertIn("excited@high", groups["high"])


class ProbeIdleGuardTests(SimpleTestCase):
    """`processing/audio/tone_probe.py`: نگهبانِ «گرهِ بی‌کار» از روی `agent.log`."""

    def _mod(self):
        """ماژولِ آزمونِ گره را بی‌وابستگی بار می‌کند."""
        import importlib.util

        path = Path(__file__).resolve().parents[3] / "processing" / "audio" / "tone_probe.py"
        spec = importlib.util.spec_from_file_location("tone_probe_t", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_open_jobs(self):
        """کارِ گرفته‌شده و تمام‌نشده «باز» است؛ done/failed/cancelled/discarded می‌بندند."""
        m = self._mod()
        lines = ["21:37:37  job e10b7827 (motion.render) claimed", "21:37:51  job e10b7827 done (10.4s, 2 file(s), cpu)",
                 "21:38:00  job aaaaaaaa (ollama.generate) claimed", "21:38:01  job bbbbbbbb (voice.music) claimed",
                 "21:38:05  ERROR: job bbbbbbbb (voice.music) failed: JobError: x", "21:38:09  job cccccccc (x) claimed", "21:38:10  job cccccccc cancelled"]
        self.assertEqual(m.open_jobs(lines), {"aaaaaaaa"})
        self.assertEqual(m.open_jobs(lines + ["21:40:00  job aaaaaaaa done (1s)"]), set())

    def test_node_busy_from_log(self):
        """لاگِ با کارِ باز ⇒ مشغول؛ بی‌لاگ ⇒ بی‌کار."""
        m = self._mod()
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(m.node_busy(tmp)[0])
            (Path(tmp) / "logs").mkdir()
            (Path(tmp) / "logs" / "agent.log").write_text("10:00:00  job 1234abcd (voice.tts) claimed\n", encoding="utf-8")
            busy, why = m.node_busy(tmp)
            self.assertTrue(busy)
            self.assertIn("1234abcd", why)


class BodyShapeTests(TestCase):
    """بدنهٔ آرایه/رشته به APIهای «هویتِ کانال» و «تنظیماتِ صدا» ⇒ ۴۰۰ با پیامِ فارسی، نه ۵۰۰ (۱۲/۲۰)."""

    def setUp(self):
        """مالکِ فروشگاه با هویتِ قهوه و کلاینتِ واردشده."""
        from rest_framework.test import APIClient

        self.owner, self.store, _p = make_store()
        service.save_version(self.store, BASE)
        self.c = APIClient()
        self.c.force_authenticate(self.owner)
        self.c.raise_request_exception = False

    def test_identity_endpoints_refuse_non_object_bodies(self):
        """PUT هویت، check، fix-text و rollback با [] یا "x" ⇒ ۴۰۰؛ بدنهٔ درست همچنان ۲۰۰."""
        p = f"/api/v1/stores/{self.store.pk}/channel-identity/"
        for path, method in ((p, "put"), (p + "check/", "post"), (p + "fix-text/", "post"), (p + "rollback/", "post")):
            for body in ([], "x"):
                r = getattr(self.c, method)(path, body, format="json")
                self.assertEqual(r.status_code, 400, (path, body, r.content[:200]))
        r = self.c.post(p + "check/", {"text": "قهوهٔ تازه برای دم‌آوری", "kind": "post"}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_store_voice_patch_refuses_non_object_bodies(self):
        """PATCH تنظیماتِ صدا با []، "x" یا profile=[] ⇒ ۴۰۰؛ profile با لحن ⇒ ۲۰۰ و ذخیره."""
        p = f"/api/v1/stores/{self.store.pk}/voice/"
        for body in ([], "x", {"profile": []}):
            r = self.c.patch(p, body, format="json")
            self.assertEqual(r.status_code, 400, (body, r.content[:200]))
        prof = self.c.get(p).json()["profile"]
        prof.update({"tone": "excited", "tone_intensity": "high"})
        r = self.c.patch(p, {"profile": prof}, format="json")
        self.assertEqual(r.status_code, 200, r.content[:300])
        self.assertEqual(r.json()["profile"]["tone"], "excited")


# ───────────── ۱۲/۲۱: اصلاحِ نگاشتِ لحن بر پایهٔ اجرای واقعیِ MOSS روی گرهٔ ۴۲ (docs/voice-tone-fa.md)

import shutil  # noqa: E402
import wave  # noqa: E402
from unittest import skipUnless  # noqa: E402
from unittest.mock import patch  # noqa: E402

import numpy as np  # noqa: E402

from services.audio import tone, tone_dsp  # noqa: E402


def moss_like(path, seconds=4.0, sr=24000, f0=210.0):
    """سیگنالِ ساختگیِ شبیهِ خروجیِ MOSS: صدای هارمونیک با هجا + نوارِ پرانرژیِ ۹ تا ۱۲kHz (همان چیزی که در خروجیِ واقعی دیده شد
    و rubberband با جابه‌جاییِ زیروبمی می‌بُرد). خروجی: مسیرِ wav (۱۶ بیتی)."""
    rng = np.random.default_rng(7)
    t = np.arange(int(seconds * sr)) / sr
    sig = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 20))
    spec = np.fft.rfft(rng.standard_normal(t.size))
    freqs = np.fft.rfftfreq(t.size, 1.0 / sr)
    spec[(freqs < 9000) | (freqs > 11800)] = 0
    hiss = np.fft.irfft(spec, n=t.size)
    sig = sig / np.max(np.abs(sig)) + 0.6 * hiss / np.max(np.abs(hiss))
    env = 0.55 + 0.45 * np.sin(2 * np.pi * 4.0 * t - np.pi / 2)
    sig = 0.25 * sig / np.max(np.abs(sig)) * env
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(sig, -1, 1) * 32767).astype("<i2").tobytes())
    return Path(path)


def tilt_of(path):
    """شیبِ طیفیِ یک فایل با همان سنجهٔ `tone_dsp.spectral_tilt`."""
    import soundfile as sf

    x, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    return tone_dsp.spectral_tilt(x, sr)


class BrightFixMathTests(SimpleTestCase):
    """حسابِ بررسیِ روشنی (بی ffmpeg)."""

    def test_fix_is_the_missing_part_and_capped(self):
        """اصلاح = هدف − تغییرِ رسیده؛ زیرِ ۰٫۵dB ⇒ ۰؛ بیش از ±۸ ⇒ سقف؛ سنجشِ ناموفق ⇒ ۰."""
        self.assertAlmostEqual(tone_dsp.bright_fix_db(-14.0, -20.0, 4.5), 8.0)
        self.assertAlmostEqual(tone_dsp.bright_fix_db(-14.0, -15.0, 2.0), 3.0)
        self.assertEqual(tone_dsp.bright_fix_db(-14.0, -11.8, 2.0), 0.0)
        self.assertAlmostEqual(tone_dsp.bright_fix_db(-14.0, -10.0, -1.0), -5.0)
        self.assertEqual(tone_dsp.bright_fix_db(None, -10.0, 2.0), 0.0)

    def test_moss_gets_the_measured_brightness_gain_and_others_do_not(self):
        """MOSS ضریبِ روشنیِ ۱٫۴ دارد (پراکندگیِ روشنیِ اجراهای واقعی)؛ Piper/gTTS همان ۱."""
        spec = tone.ToneSpec("excited", "high")
        nat = tone.native_for("moss", spec)
        self.assertEqual(nat.bright_gain, tone.MOSS_BRIGHT_GAIN)
        self.assertAlmostEqual(tone_dsp.bright_target(spec, nat), spec.axes().bright * tone.MOSS_BRIGHT_GAIN, places=3)
        self.assertAlmostEqual(tone_dsp.bright_target(spec, tone.native_for("gtts", spec)), spec.axes().bright, places=3)
        self.assertIn("g=%.2f" % (spec.axes().bright * tone.MOSS_BRIGHT_GAIN), tone_dsp.build_filter(spec, nat))
        self.assertEqual(tone_dsp.bright_target(tone.ToneSpec("neutral"), nat), 0.0)

    def test_spectral_tilt_reads_air(self):
        """صدای پرنوارِ بالا روشن‌تر از همان صدای بی‌نوار سنجیده می‌شود؛ فایلِ کوتاه ⇒ None."""
        sr = 24000
        t = np.arange(sr * 2) / sr
        dull = np.sin(2 * np.pi * 200 * t).astype(np.float32)
        airy = dull + 0.3 * np.sin(2 * np.pi * 10000 * t).astype(np.float32)
        self.assertGreater(tone_dsp.spectral_tilt(airy, sr), tone_dsp.spectral_tilt(dull, sr) + 10)
        self.assertIsNone(tone_dsp.spectral_tilt(dull[:100], sr))


@skipUnless(shutil.which("ffmpeg"), "ffmpeg لازم است")
class MossBrightnessTests(SimpleTestCase):
    """روی سیگنالِ شبیهِ MOSS: rubberband بدونِ بررسی تیره می‌کند؛ با بررسی، تغییرِ روشنی همان هدفِ لحن است (جهتِ درست برای هر ۴ لحن)."""

    def setUp(self):
        """پوشهٔ موقت و سیگنالِ ورودی."""
        self.dir = Path(tempfile.mkdtemp(prefix="nm-vc2-bright-"))
        self.src = moss_like(self.dir / "in.wav")
        self.base = tilt_of(self.src)

    def tearDown(self):
        """پاک کردنِ پوشهٔ موقت."""
        shutil.rmtree(self.dir, ignore_errors=True)

    def _delta(self, key, level, *, check=True):
        """تغییرِ شیبِ طیفیِ خروجیِ `apply` برای لحنِ key@level با نگاشتِ MOSS (با/بی بررسیِ روشنی)."""
        spec = tone.ToneSpec(key, level)
        nat = tone.native_for("moss", spec)
        dest = self.dir / f"{key}-{level}-{int(check)}.wav"
        if check:
            out = tone_dsp.apply(self.src, dest, spec, nat)
        else:
            with patch.object(tone_dsp, "_bright_check", lambda x, sr, mid, work, want: mid):
                out = tone_dsp.apply(self.src, dest, spec, nat)
        self.assertNotEqual(Path(out), self.src)
        return tilt_of(out) - self.base, tone_dsp.bright_target(spec, nat)

    def test_rubberband_alone_darkens_excited(self):
        """بی بررسی: «هیجان‌زده» کمتر از هدفش روشن می‌شود (همان خطای دیده‌شده روی گره)."""
        got, want = self._delta("excited", "high", check=False)
        self.assertLess(got, want - 1.0)

    def test_with_the_check_every_tone_moves_the_intended_way(self):
        """با بررسی: تغییرِ روشنیِ ۴ لحن × ۲ شدت در جهتِ هدف و نزدیکِ آن (±۱٫۵dB)."""
        for key in ("excited", "empathetic_sad", "calm_assured", "warm_friendly"):
            for level in ("medium", "high"):
                got, want = self._delta(key, level)
                self.assertGreater(got * want, 0, f"{key}@{level}: {got:+.2f} vs {want:+.2f}")
                self.assertAlmostEqual(got, want, delta=1.5, msg=f"{key}@{level}")
