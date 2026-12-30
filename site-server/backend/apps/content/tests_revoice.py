"""آزمونِ «همین حرف با صدای دیگر»: شنیدن، درست کردنِ متن، گفتنِ جمله‌جمله و چیدن سرِ زمانِ ضبط.

سرورِ پردازش در همین فرایند بازی می‌شود (کار را می‌گیرد، خروجی می‌نویسد، تمام می‌کند) و صدا با ffmpegِ واقعی ساخته می‌شود.
"""
from __future__ import annotations

import io
import json
import shutil
import tempfile
import wave
from pathlib import Path

import numpy as np
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from apps.ai.models import AudioAsset
from apps.compute import services as SV
from apps.compute.models import ComputeJob, ComputeNode
from apps.stores.models import Store
from services.audio import revoice, revoice_core, studio

TMP = tempfile.mkdtemp(prefix="nm-revoice-")


def tone_wav(*spans, total: float, sr: int = 24000, level: float = 0.3) -> bytes:
    """wav با بوق در بازه‌های داده‌شده (ثانیه، ثانیه) و سکوت در بقیه."""
    x = np.zeros(int(total * sr), np.float32)
    for a, b in spans:
        t = np.arange(int(a * sr), int(b * sr))
        x[t] = level * np.sin(2 * np.pi * 220 * t / sr)
    out = io.BytesIO()
    with wave.open(out, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes((x * 32767).astype("<i2").tobytes())
    return out.getvalue()


def sounding(path) -> list[tuple[float, float]]:
    """بازه‌هایی از یک wav که در آن صدا هست."""
    with wave.open(str(path)) as handle:
        sr = handle.getframerate()
        x = np.frombuffer(handle.readframes(handle.getnframes()), "<i2").reshape(-1, handle.getnchannels())[:, 0] / 32768
    hop = sr // 50
    loud = np.sqrt((x[: len(x) // hop * hop].reshape(-1, hop) ** 2).mean(1)) > 0.02
    edges = np.flatnonzero(np.diff(np.concatenate([[0], loud.astype(int), [0]])))
    return [(a / 50, b / 50) for a, b in zip(edges[::2], edges[1::2])]


def words(*rows):
    """(واژه، آغاز، پایان)ها به شکلِ سرورِ پردازش."""
    return [{"w": w, "s": s, "e": e} for w, s, e in rows]


SAID = words(("سلام", 0.5, 0.8), ("به", 0.8, 0.9), ("فروشگاهِ", 0.9, 1.3), ("ما", 1.3, 1.5), ("خوش", 1.5, 1.8), ("آمدید.", 1.8, 2.3),
             ("امروز", 3.6, 4.0), ("همهٔ", 4.0, 4.3), ("کفش‌ها", 4.3, 4.8), ("ارزان", 4.8, 5.2), ("شده", 5.2, 5.6))


class RevoiceCore(SimpleTestCase):
    """جمله کردن و زمان‌بندی، بی دیتابیس."""

    def test_lines_end_at_full_stops_and_pauses(self):
        """نقطه یا مکث جمله را تمام می‌کند و خرده‌ها به همسایه می‌چسبند."""
        lines = revoice_core.lines_from(SAID)
        self.assertEqual([x["text"] for x in lines], ["سلام به فروشگاهِ ما خوش آمدید.", "امروز همهٔ کفش‌ها ارزان شده"])
        self.assertEqual((lines[0]["start"], lines[0]["end"], lines[1]["start"]), (0.5, 2.3, 3.6))
        crumbs = revoice_core.lines_from(words(("بله.", 0, 0.3), ("این", 0.5, 0.7), ("کفش", 0.7, 1.0), ("خوب", 1.0, 1.3), ("است.", 1.3, 1.6)))
        self.assertEqual(len(crumbs), 1)

    def test_a_very_long_sentence_is_cut_at_a_pause(self):
        """جملهٔ خیلی بلند سرِ مکث نصف می‌شود، نه وسطِ عبارت."""
        rows, t = [], 0.0
        for i in range(60):
            t += 0.45 if i == 28 else 0.0
            rows.append((f"واژهٔ{i}", t, t + 0.3))
            t += 0.3
        lines = revoice_core.lines_from(words(*rows))
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(len(x["text"]) <= revoice_core.MAX_CHARS for x in lines))
        self.assertIn("واژهٔ28", [x["text"].split()[0] for x in lines])

    def test_keeping_time_hurries_a_little_and_then_runs_late(self):
        """جملهٔ بلندتر اول تا ۱٫۲۵ برابر تند می‌شود و فقط اگر جا نشد بعدی را عقب می‌برد."""
        lines = [{"start": 1.0, "end": 3.0, "text": "a"}, {"start": 3.5, "end": 5.0, "text": "b"}]
        calm = revoice_core.schedule(lines, [2.0, 1.4], 6)
        self.assertEqual([(p["at"], p["tempo"], p["late"]) for p in calm], [(1.0, 1.0, 0.0), (3.5, 1.0, 0.0)])
        tight = revoice_core.schedule(lines, [2.8, 1.4], 6)
        self.assertTrue(1.1 < tight[0]["tempo"] < 1.2 and tight[1]["late"] == 0)
        late = revoice_core.schedule(lines, [4.0, 1.4], 6)
        self.assertEqual(late[0]["tempo"], revoice_core.FASTEST)
        self.assertGreater(late[1]["late"], 0.6)
        free = revoice_core.schedule(lines, [4.0, 1.4], 6, keep=False)
        self.assertEqual([p["at"] for p in free], [0.0, 4.5])

    def test_every_line_is_as_loud_as_the_networks_play(self):
        """جملهٔ آهسته و جملهٔ تیز هر دو به ۱۶- می‌رسند و هیچ قلّه‌ای از سقف رد نمی‌شود؛ یک «ت»ی تیز کلِ جمله را کم‌صدا نمی‌کند."""
        folder = Path(tempfile.mkdtemp(prefix="nm-loud-"))
        self.addCleanup(shutil.rmtree, folder, True)
        for name, level in (("quiet", 0.05), ("loud", 0.5)):
            (folder / name).write_bytes(tone_wav((0.2, 2.2), total=2.5, level=level))
            x = revoice_core.spoken(folder / name)
            self.assertAlmostEqual(20 * np.log10(np.sqrt((x[4000:-6000] ** 2).mean())), revoice_core.TARGET_DB, delta=1.0, msg=name)
        x = 0.1 * np.sin(np.arange(88200) / 30).astype(np.float32)
        x[40000:40060] = 2.0
        y = revoice_core.limited(x)
        self.assertTrue(np.abs(y).max() <= revoice_core.PEAK + 1e-4 and np.allclose(y[:38000], x[:38000]) and np.allclose(y[42500:], x[42500:]))


@override_settings(NM_DATA_DIR=Path(TMP), MEDIA_ROOT=TMP, IS_TEST=True, CELERY_TASK_ALWAYS_EAGER=True)
class RevoiceApi(TestCase):
    """راهِ کامل از آپلودِ ضبط تا صدای تازه."""

    @classmethod
    def tearDownClass(cls):
        """پوشهٔ موقت پاک می‌شود."""
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def setUp(self):
        """فروشگاه، گرهٔ روشن و یک ضبطِ شش‌ثانیه‌ای."""
        self.owner = User.objects.create_user("revoice-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="کفشِ آزمون")
        self.client.force_login(self.owner)
        self.base = f"/api/v1/stores/{self.store.pk}/audio/assets/"
        self.node = ComputeNode.objects.create(name="GPU-1", last_seen=timezone.now(), capabilities={
            "voice": True, "agent": "2.62", "kinds": ["voice.tts", "asr.transcribe"], "asr_models": ["large-v3-turbo"],
            "audio": {"moss": True, "sfx": True, "music": True}})
        sound = SimpleUploadedFile("ضبط.wav", tone_wav((0.5, 2.3), (3.6, 5.6), total=6.0), content_type="audio/wav")
        self.source = self.client.post(self.base + "upload/", {"file": sound, "kind": "speech"}).json()

    def send(self, path, **body):
        """POST با json."""
        return self.client.post(f"{self.base}{path}", json.dumps(body), content_type="application/json")

    def finish(self, job, files: dict | None = None, error: str = "", heard: dict | None = None):
        """گره یک کار را می‌گیرد و تمام می‌کند."""
        claimed = SV.claim(self.node)
        self.assertEqual(getattr(claimed, "pk", None), job.pk)
        for name, data in (files or {}).items():
            SV.output_path(job, name).write_bytes(data)
        SV.finish(job, self.node, not error, error, {"heard": heard} if heard else {"retryable": False} if error else {})

    def hear(self):
        """ضبط شنیده می‌شود و جمله‌ها می‌آیند."""
        first = self.send(f"{self.source['id']}/hear/").json()
        self.assertEqual(first["params"]["said"]["state"], "running")
        self.finish(ComputeJob.objects.get(kind="asr.transcribe"), {"transcript.json": json.dumps(
            {"words": [{"word": w["w"], "start": w["s"], "end": w["e"]} for w in SAID]}).encode()})
        return self.client.get(f"{self.base}{self.source['id']}/").json()["params"]["said"]

    def test_from_a_recording_to_the_same_words_in_another_voice(self):
        """متنِ درست‌شدهٔ کاربر گفته می‌شود و هر جمله سرِ زمانِ خودش می‌نشیند."""
        said = self.hear()
        self.assertEqual((said["state"], len(said["lines"])), ("ready", 2))
        voice = next(v["id"] for v in studio.voices(self.store) if v["id"].startswith("moss:"))
        made = self.send(f"{self.source['id']}/revoice/", voice=voice, lines=[{"i": 1, "text": "امروز همهٔ کیف‌ها ارزان شده"}])
        self.assertEqual(made.status_code, 201, made.content)
        made = made.json()
        self.assertEqual((made["status"], made["job"]["state"]), ("PENDING", "QUEUED"))
        jobs = list(ComputeJob.objects.filter(kind="voice.tts").order_by("created_at", "pk"))
        self.assertEqual(len(jobs), 2)
        self.assertIn("کیف", jobs[1].payload["check"]["want"])
        self.finish(jobs[0], {"speech.wav": tone_wav((0.4, 2.0), total=2.6)}, heard={"score": 1.0, "wrong": []})
        half = self.client.get(f"{self.base}{made['id']}/").json()
        self.assertIn("۱ از ۲", half["job"]["message"])
        self.finish(jobs[1], {"speech.wav": tone_wav((0.1, 1.9), total=2.2, level=0.05)}, heard={"score": 0.9, "wrong": ["ارزان"]})
        done = self.client.get(f"{self.base}{made['id']}/").json()
        self.assertEqual(done["status"], "READY", done["error"])
        self.assertAlmostEqual(done["duration"], 6.0, delta=0.1)
        spans = sounding(studio.asset_path(AudioAsset.objects.get(pk=made["id"])))
        self.assertEqual(len(spans), 2, spans)
        self.assertAlmostEqual(spans[0][0], 0.5, delta=0.1)
        self.assertAlmostEqual(spans[1][0], 3.6, delta=0.1)
        self.assertIn("ارزان", done["params"]["heard_note"])
        self.assertEqual(done["params"]["fit_note"], "")

    def test_the_heard_text_is_spelled_right_before_it_is_shown(self):
        """املا در کارِ پس‌زمینه درست می‌شود؛ دیر کرد ⇐ متنِ خام، و جوابِ دیررسیده متنِ آماده را عوض نمی‌کند."""
        from unittest.mock import patch

        from services.audio import revoice

        with patch("apps.content.tasks_audio.mend_heard_task.delay") as later:
            said = self.hear()
            self.assertEqual(said["state"], "running")
            asset = AudioAsset.objects.get(pk=self.source["id"])
            later.assert_called_once_with(asset.pk)
            self.client.get(f"{self.base}{asset.pk}/")
            later.assert_called_once()
            better = [{**w, "w": "کیف‌ها" if w["w"] == "کیفها" else w["w"]} for w in SAID]
            with patch("services.editing.heard.repair", return_value=(better, True)) as repair:
                revoice.mend(asset)
                self.assertEqual(repair.call_args.kwargs["store"], self.store)
            asset.refresh_from_db()
            self.assertEqual((asset.params["said"]["state"], len(asset.params["said"]["lines"])), ("ready", 2))
            with patch("services.editing.heard.repair", return_value=([], True)):
                revoice.mend(asset)
            asset.refresh_from_db()
            self.assertEqual(asset.params["said"]["state"], "ready")
            asset.params = {**asset.params, "said": {"state": "running", "job": asset.params["said"].get("job") or str(ComputeJob.objects.get(kind="asr.transcribe").uid), "mending": 1.0}}
            asset.save()
            self.assertEqual(revoice.hear_sync(asset).params["said"]["state"], "ready")

    def test_a_line_that_failed_is_made_again_alone(self):
        """جملهٔ ناموفق پیغامِ فارسی می‌دهد و «دوباره بساز» فقط همان را می‌سازد."""
        self.hear()
        voice = next(v["id"] for v in studio.voices(self.store) if v["id"].startswith("moss:"))
        made = self.send(f"{self.source['id']}/revoice/", voice=voice).json()
        jobs = list(ComputeJob.objects.filter(kind="voice.tts").order_by("created_at", "pk"))
        self.finish(jobs[0], {"speech.wav": tone_wav((0.1, 1.6), total=1.8)})
        self.finish(jobs[1], error="حافظهٔ کارت پر شد")
        failed = self.client.get(f"{self.base}{made['id']}/").json()
        self.assertEqual(failed["status"], "FAILED")
        self.assertIn("جملهٔ 2", failed["error"].replace("۲", "2"))
        again = self.send(f"{made['id']}/retry/").json()
        self.assertIn(again["status"], ("PENDING", "RUNNING"))
        fresh = ComputeJob.objects.filter(kind="voice.tts", state="QUEUED")
        self.assertEqual(fresh.count(), 1)
        self.finish(fresh.get(), {"speech.wav": tone_wav((0.1, 1.6), total=1.8)})
        self.assertEqual(self.client.get(f"{self.base}{made['id']}/").json()["status"], "READY")

    def test_parts_are_not_orphans_and_go_with_their_sound(self):
        """جاروی کارهای بی‌صاحب جمله‌ها را لغو نمی‌کند؛ پاک کردنِ صدا آن‌ها را لغو می‌کند."""
        self.hear()
        voice = next(v["id"] for v in studio.voices(self.store) if v["id"].startswith("moss:"))
        made = self.send(f"{self.source['id']}/revoice/", voice=voice).json()
        self.assertEqual(studio.cancel_orphan_jobs(self.store, min_age_min=-1), 0)
        self.client.delete(f"{self.base}{made['id']}/")
        self.assertEqual(set(ComputeJob.objects.filter(kind="voice.tts").values_list("state", flat=True)), {"CANCELLED"})

    def test_clear_messages_when_something_is_missing(self):
        """پیش از شنیدن، با صدای نامناسب و با متنِ خالی پیغامِ روشن می‌آید."""
        voice = next(v["id"] for v in studio.voices(self.store) if v["id"].startswith("moss:"))
        early = self.send(f"{self.source['id']}/revoice/", voice=voice)
        self.assertEqual((early.status_code, early.json()["error"]["code"]), (409, "not_heard"))
        self.hear()
        self.assertEqual(self.send(f"{self.source['id']}/revoice/", voice="edge:fa-IR-FaridNeural").status_code, 400)
        empty = self.send(f"{self.source['id']}/revoice/", voice=voice, lines=[{"i": 0, "text": ""}, {"i": 1, "text": " "}])
        self.assertIn("خالی", empty.json()["error"]["message"])
        self.assertFalse(ComputeJob.objects.filter(kind="voice.tts").exists())

    def test_a_recording_with_no_speech_says_so(self):
        """ضبطِ بی‌حرف: «گفتاری شنیده نشد»."""
        self.send(f"{self.source['id']}/hear/")
        self.finish(ComputeJob.objects.get(kind="asr.transcribe"), {"transcript.json": b'{"words": []}'})
        said = self.client.get(f"{self.base}{self.source['id']}/").json()["params"]["said"]
        self.assertEqual(said["state"], "failed")
        self.assertIn("شنیده نشد", said["error"])

    def test_the_note_for_a_film_only_when_it_matters(self):
        """یادداشتِ «دیرتر شروع می‌شود» فقط وقتی عقب‌افتادن دیده می‌شود."""
        self.assertEqual(revoice.fit_note({"late": 0.3}), "")
        self.assertIn("۱٫۲", revoice.fit_note({"late": 1.2}))
