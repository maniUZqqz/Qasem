"""«لحن و احساسِ صدا» در استودیوی صدا و نریشنِ ویدیو: لحنِ هر گفتار، لحنِ پیش‌فرضِ فروشگاه، پارامترهای کارِ MOSS روی گره، پردازشِ
بعد از برگشتِ فایل از گره و «دوباره بساز». گرهٔ پردازش درونِ همین آزمون شبیه‌سازی می‌شود (claim ⇒ نوشتنِ خروجی ⇒ finish).

Tone in the audio studio. The node is faked in-process like the other studio tests; the returned file is a synthetic speech-like signal
so the post-processing can be MEASURED (higher pitch for «هیجان‌زده», lower for «غمگین»).
"""
import json
import shutil
from unittest import skipUnless

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from apps.ai.models import AudioAsset
from apps.compute import services as SV
from apps.compute.models import ComputeJob, ComputeNode
from apps.content.tests_audio_studio import AUDIO_ALL
from apps.stores.models import Store
from services.audio import node_audio, studio, tone, tone_measure
from services.audio.tests_tone import speech_like

HAVE_FFMPEG = bool(shutil.which("ffmpeg"))


class ToneStudioTests(TestCase):
    """گفتارِ استودیو با لحن."""

    def setUp(self):
        """کاربر، فروشگاه و گرهٔ ساختگی با MOSS."""
        self.owner = User.objects.create_user("tone-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="فروشگاه لحن")
        self.client.force_login(self.owner)
        self.base = f"/api/v1/stores/{self.store.pk}/audio/"
        self.node = ComputeNode.objects.create(name="GPU-1", last_seen=timezone.now(), capabilities={"voice": True, "agent": "1.7", "audio": dict(AUDIO_ALL)})

    def post(self, **body):
        """ساختنِ یک گفتار از API."""
        return self.client.post(self.base + "assets/", body, content_type="application/json")

    def job_of(self, resp) -> ComputeJob:
        """کارِ صفِ پردازشِ یک پاسخِ موفق."""
        self.assertIn(resp.status_code, (200, 201), resp.content[:300])
        return ComputeJob.objects.get(uid=AudioAsset.objects.get(pk=resp.json()["id"]).job_uid)

    def complete(self, job, source):
        """گرهٔ ساختگی کار را برمی‌دارد و `source` را به‌عنوانِ speech.wav برمی‌گرداند."""
        claimed = SV.claim(self.node)
        self.assertEqual(claimed.pk, job.pk)
        SV.output_path(job, "speech.wav").write_bytes(source.read_bytes())
        SV.finish(job, self.node, True, "", {})

    # ------------------------------------------------------------------ payload
    def test_no_tone_means_the_job_is_exactly_as_before(self):
        """بدونِ لحن (و بدونِ پیش‌فرضِ فروشگاه): payload کار و params دارایی هیچ ردِ لحنی ندارند."""
        r = self.post(kind="speech", text="سلام دنیا", voice="moss:mana")
        job = self.job_of(r)
        self.assertNotIn("tone", job.payload)
        self.assertNotIn("temperature", job.payload)
        asset = AudioAsset.objects.get(pk=r.json()["id"])
        self.assertFalse({"tone", "tone_post", "tone_fp"} & set(asset.params))

    def test_tone_goes_to_the_node_job_and_is_remembered(self):
        """لحنِ درخواست ⇒ پارامترهای نمونه‌برداری و فیلترِ مرجعِ هم‌لحن در کارِ گره؛ در params دارایی می‌ماند."""
        r = self.post(kind="speech", text="سلام دنیا", voice="moss:mana", tone="excited", tone_intensity="high")
        job = self.job_of(r)
        self.assertGreater(job.payload["temperature"], 0.8)
        self.assertIn("gap", job.payload)
        self.assertEqual(job.payload["tone"]["key"], "excited")
        self.assertIn("atempo", job.payload["tone"]["ref_filter"])
        self.assertNotIn("rubberband", job.payload["tone"]["ref_filter"])
        params = AudioAsset.objects.get(pk=r.json()["id"]).params
        self.assertEqual((params["tone"]["tone"], params["tone"]["intensity"], params["tone_post"]), ("excited", "high", True))
        self.assertIn("هیجان", params["tone_label"])

    def test_store_default_tone_applies_when_the_request_has_none(self):
        """لحنِ پیش‌فرضِ فروشگاه (تنظیماتِ صدا) برای گفتارِ بدونِ لحنِ صریح اعمال می‌شود؛ لحنِ صریحِ «بدونِ لحن» آن را خنثی می‌کند."""
        p = self.store.profile
        p.voice_profile = {"tone": "calm_assured", "tone_intensity": "medium"}
        p.save()
        job = self.job_of(self.post(kind="speech", text="سلام دنیا", voice="moss:mana"))
        self.assertEqual(job.payload["tone"]["key"], "calm_assured")
        plain = self.job_of(self.post(kind="speech", text="سلامِ دوباره", voice="moss:mana", tone="neutral"))
        self.assertNotIn("tone", plain.payload)

    def test_bad_tone_is_a_persian_400(self):
        """لحنِ نامعتبر ⇒ ۴۰۰ با پیامِ فارسی و کدِ `bad_tone`؛ هیچ دارایی‌ای ساخته نمی‌شود."""
        r = self.post(kind="speech", text="سلام", voice="moss:mana", tone="angry")
        self.assertEqual(r.status_code, 400)
        self.assertIn("شناخته نشد", json.dumps(r.json(), ensure_ascii=False))
        self.assertFalse(AudioAsset.objects.exists())

    def test_tone_changes_the_reuse_key_of_site_speech(self):
        """گفتارِ Piper: همان متن با لحنِ متفاوت یک «take» نمی‌شود، همان متن با همان لحن دوباره ساخته نمی‌شود؛ و گوینده واقعاً لحن را دارد."""
        from unittest.mock import patch

        seen = []

        def fake(self_, text, out_path):
            """جایگزینِ Piper: لحنِ گوینده را ثبت و یک سیگنالِ ساختگی می‌نویسد (بدونِ مدل)."""
            from pathlib import Path

            seen.append(self_.tone.key if self_.tone else "")
            out = Path(out_path).with_suffix(".wav")
            out.write_bytes(speech_like(130.0, seconds=2.0).read_bytes())
            return out

        with patch("services.audio.tts.PiperProvider.synthesize", fake):
            plain = studio.create_speech(self.store, self.owner, text="سلام دنیا", voice_id="piper:fa_IR-gyro-medium")
            hot = studio.create_speech(self.store, self.owner, text="سلام دنیا", voice_id="piper:fa_IR-gyro-medium", tone={"tone": "excited"})
            hot_again = studio.create_speech(self.store, self.owner, text="سلام دنیا", voice_id="piper:fa_IR-gyro-medium", tone={"tone": "excited"})
            sad = studio.create_speech(self.store, self.owner, text="سلام دنیا", voice_id="piper:fa_IR-gyro-medium", tone={"tone": "empathetic_sad"})
        self.assertEqual(len({plain.pk, hot.pk, sad.pk}), 3)
        self.assertEqual(hot.pk, hot_again.pk)
        self.assertEqual(seen, ["", "excited", "empathetic_sad"])
        self.assertFalse(plain.params.get("tone_post"))
        self.assertEqual(hot.params["tone_fp"], tone.ToneSpec("excited").fingerprint())

    def test_tones_endpoint(self):
        """`GET /audio/tones/` فهرستِ لحن‌ها و پشتیبانیِ موتورها را می‌دهد (برای ورود لازم است)."""
        data = self.client.get("/api/v1/audio/tones/").json()
        self.assertEqual(len(data["tones"]), 9)
        self.assertIn("moss", data["engines"])
        self.client.logout()
        self.assertEqual(self.client.get("/api/v1/audio/tones/").status_code, 401)

    # ------------------------------------------------------------------ the node answers
    @skipUnless(HAVE_FFMPEG, "ffmpeg لازم است")
    def test_returned_file_is_post_processed_and_measurably_different(self):
        """فایلِ برگشتیِ گره با لحن پردازش می‌شود: هیجان‌زده زیرتر و غمگین بم‌تر از همان ورودیِ خام؛ بلندی نزدیکِ −۱۸ + جابه‌جاییِ لحن."""
        src = speech_like(125.0, seconds=5.0)
        base = tone_measure.measure(src)["f0_median"]
        got = {}
        for key in ("excited", "empathetic_sad"):
            r = self.post(kind="speech", text=f"جملهٔ آزمون {key}", voice="moss:mana", tone=key, tone_intensity="high")
            job = self.job_of(r)
            self.complete(job, src)
            asset = studio.sync(AudioAsset.objects.get(pk=r.json()["id"]))
            self.assertEqual(asset.status, AudioAsset.Status.READY, asset.error)
            self.assertTrue(asset.params.get("tone_applied"))
            got[key] = tone_measure.measure(studio.asset_path(asset))["f0_median"]
        self.assertGreater(got["excited"], base * 1.05)
        self.assertLess(got["empathetic_sad"], base * 0.95)

    @skipUnless(HAVE_FFMPEG, "ffmpeg لازم است")
    def test_clone_post_processing_keeps_the_pitch(self):
        """برای صدای کلون‌شده `_tone_post` زیروبمی را دست نمی‌زند (هویتِ صدا) ولی سرعت را عوض می‌کند."""
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace

        src = speech_like(125.0, seconds=5.0)
        asset = SimpleNamespace(cloned_voice_id=7, pk=1, params={"tone_post": True, "tone": {"tone": "excited", "intensity": "high"}})
        with tempfile.TemporaryDirectory() as work:
            out = studio._tone_post(asset, src, Path(work))
            self.assertNotEqual(out, src)
            m0, m1 = tone_measure.measure(src), tone_measure.measure(out)
            self.assertAlmostEqual(m1["f0_median"] / m0["f0_median"], 1.0, delta=0.05)
            self.assertLess(m1["speech_s"], m0["speech_s"])

    def test_tone_payload_helper(self):
        """`node_audio.tone_payload`: بدونِ لحن `{}`؛ با لحن فقط کلیدهای مجاز و فیلترِ مرجعِ لیستِ سفید."""
        self.assertEqual(node_audio.tone_payload(None), {})
        self.assertEqual(node_audio.tone_payload(tone.ToneSpec("neutral")), {})
        out = node_audio.tone_payload(tone.ToneSpec("storyteller", "high"))
        self.assertEqual(set(out), {"temperature", "top_p", "gap", "tone"})
        from services.audio import tone_dsp

        self.assertEqual(tone_dsp.safe_reference_filter(out["tone"]["ref_filter"]), out["tone"]["ref_filter"])
