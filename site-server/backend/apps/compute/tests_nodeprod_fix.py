"""آزمون‌های رفعِ کمبودهای «سخت‌سازیِ تولیدِ سرورهای پردازش» (۱۴۰۵/۰۹/۳۰، عاملِ ۲٫۴۷).

* دیسکِ پرِ سایت کار را نمی‌سوزاند (node_guard.requeue_for_site_disk / site_disk_blocked / transfer.disk_hold)؛
* مسیریابیِ پیش‌دستانهٔ موتورهای صوتی با caps.audio_jobs_ready (services.audio_blocked)؛
* توضیحِ فارسیِ آخرین خطای گره (api.error_fa و قاعدهٔ dll_missing ِ report)؛
* ذخیرهٔ پیش‌فرضِ دیسک (transfer.DISK_RESERVE) و پیامِ مهلتِ انتظارِ کارِ منتظرِ دیسک.
همه با دادهٔ ساختگی (بی دادهٔ واقعی).
"""
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import api, node_guard, report, transfer
from . import services as SV
from .models import ComputeJob, ComputeNode

S = ComputeJob.State


class SiteDiskTests(TestCase):
    """دیسکِ پرِ سایت: کار با پیامِ فارسی بی‌شمارشِ تلاش در صف می‌ماند، به هیچ گره‌ای داده نمی‌شود و بعد از آزاد شدنِ جا تمام می‌شود."""

    def setUp(self):
        """گره و کارِ ساختگی، پوشهٔ دادهٔ موقت و جای خالیِ ساختگیِ فراوان."""
        self.tmp = Path(tempfile.mkdtemp(prefix="nm-sitedisk-"))
        self.ctx = override_settings(NM_DATA_DIR=self.tmp, IS_TEST=True)
        self.ctx.enable()
        self.node = ComputeNode.objects.create(name="gpu-d", token="d-tok", last_seen=timezone.now(),
                                               capabilities={"ffmpeg": True, "edit": {"render": True}})
        self.job = SV.enqueue("edit.render", {"graph": "x"}, dedupe=False)
        self.assertEqual(SV.claim(self.node).pk, self.job.pk)
        self.c = APIClient()
        self.base = f"/api/v1/compute/jobs/{self.job.uid}"
        self.free = 50 << 30
        self.patch = mock.patch.object(transfer, "free_bytes", side_effect=lambda: self.free)
        self.patch.start()
        node_guard.reset_free_cache()

    def tearDown(self):
        """برداشتنِ mock، تنظیمات و پوشهٔ موقت."""
        self.patch.stop()
        self.ctx.disable()
        node_guard.reset_free_cache()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, name, body, total, offset=0):
        """یک تکه با PUT. ورودی: name، body، total، offset؛ خروجی: پاسخ."""
        return self.c.generic("PUT", f"{self.base}/chunks/{name}/?offset={offset}&total={total}", body,
                              content_type="application/octet-stream", HTTP_AUTHORIZATION="Node d-tok")

    def get(self, name):
        """وضعِ آپلود با GET. ورودی: name؛ خروجی: پاسخ."""
        return self.c.get(f"{self.base}/chunks/{name}/", HTTP_AUTHORIZATION="Node d-tok")

    def low(self):
        """دیسک را «کم» می‌کند: فقط ۱۰۰ مگابایت بیش از ذخیره."""
        self.free = transfer.DISK_RESERVE + (100 << 20)
        node_guard.reset_free_cache()

    def test_default_reserve_is_2_gb(self):
        """آزمون: ذخیرهٔ پیش‌فرضِ دیسکِ سایت ۲۰۴۸ مگابایت است (NM_COMPUTE_UPLOAD_RESERVE_MB)."""
        self.assertEqual(transfer.DISK_RESERVE, 2048 << 20)

    def test_disk_full_requeues_without_attempt_with_persian_reason(self):
        """آزمون: ۵۰۷ ⇒ کار QUEUED، تلاش پس داده شد، پیامِ انتظارِ فارسی، result.site_disk و last_node_name."""
        self.low()
        r = self.put("music.wav", b"x" * 10, 200 << 20)
        self.assertEqual(r.status_code, 507)
        self.assertIn("بی‌شمارشِ تلاش", r.json()["error"])
        self.job.refresh_from_db()
        self.assertEqual((self.job.state, self.job.attempts, self.job.node_id), (S.QUEUED, 0, None))
        self.assertIn("جای خالیِ دیسکِ سایت کم است", self.job.message)
        self.assertEqual(self.job.last_node_name, "gpu-d")
        sd = self.job.result["site_disk"]
        self.assertEqual((sd["count"], sd["need"]), (1, (200 << 20) + transfer.DISK_RESERVE))
        self.assertFalse(self.job.error)

    def test_while_disk_is_low_no_node_gets_it_and_the_outbox_is_not_adopted(self):
        """آزمون: تا جا باز نشده claim آن را نمی‌دهد و GET/PUT ِ صندوقِ خروجی ۵۰۷ می‌گیرد بی آن‌که کار به گره برگردد."""
        self.low()
        self.put("music.wav", b"x" * 10, 200 << 20)
        self.assertIsNone(SV.claim(self.node))
        self.assertEqual(self.get("music.wav").status_code, 507)
        self.assertEqual(self.put("music.wav", b"x" * 10, 200 << 20).status_code, 507)
        self.job.refresh_from_db()
        self.assertEqual((self.job.state, self.job.node_id), (S.QUEUED, None))
        self.assertEqual(self.job.result["site_disk"]["count"], 1, "a held upload does not count again")

    def test_after_space_is_freed_the_kept_result_is_delivered_and_completes(self):
        """آزمون: با آزاد شدنِ جا همان گره نتیجهٔ نگه‌داشته را می‌فرستد (adopt_orphan) و کار با همان یک تلاش تمام می‌شود."""
        self.low()
        self.put("music.wav", b"x" * 10, 200 << 20)
        self.free = 50 << 30
        node_guard.reset_free_cache()
        self.assertEqual(self.get("music.wav").status_code, 200)
        r = self.put("music.wav", b"abc", 3)
        self.assertEqual((r.status_code, r.json()["complete"]), (200, True))
        r = self.c.post(f"{self.base}/finish/", {"ok": True, "meta": {}}, format="json", HTTP_AUTHORIZATION="Node d-tok")
        self.assertEqual(r.status_code, 200)
        self.job.refresh_from_db()
        self.assertEqual(self.job.state, S.COMPLETED)
        self.assertLessEqual(self.job.attempts, 1)

    def test_space_freed_before_redelivery_lets_any_node_claim_it(self):
        """آزمون: وقتی جا باز شد کار دوباره قابلِ گرفتن است (اگر نتیجهٔ نگه‌داشته نرسید، دوباره ساخته می‌شود)."""
        self.low()
        self.put("music.wav", b"x" * 10, 200 << 20)
        self.free = 50 << 30
        node_guard.reset_free_cache()
        got = SV.claim(self.node)
        self.assertIsNotNone(got)
        self.assertEqual(got.pk, self.job.pk)

    def test_cap_falls_back_to_the_old_failure(self):
        """آزمون: بیش از SITE_DISK_MAX بار ⇒ مثلِ قبل ناموفق با پیامِ فارسی."""
        self.low()
        with mock.patch.object(node_guard, "SITE_DISK_MAX", 0):
            r = self.put("music.wav", b"x" * 10, 200 << 20)
        self.assertEqual(r.status_code, 507)
        self.job.refresh_from_db()
        self.assertEqual(self.job.state, S.FAILED)
        self.assertIn("جای خالیِ دیسکِ سایت کم است", self.job.error)

    def test_release_pins_keeps_a_disk_waiting_pin(self):
        """آزمون: کارِ سنجاق‌شده‌ای که منتظرِ دیسکِ سایت است با release_pins آزاد نمی‌شود."""
        self.low()
        self.put("music.wav", b"x" * 10, 200 << 20)
        old = timezone.now() - timedelta(hours=2)
        ComputeJob.objects.filter(pk=self.job.pk).update(node_wanted="gpu-d", queued_at=old)
        ComputeNode.objects.filter(pk=self.node.pk).update(last_seen=old)
        out = node_guard.release_pins()
        self.assertEqual(out["released"], 0)
        self.job.refresh_from_db()
        self.assertEqual(self.job.node_wanted, "gpu-d")

    def test_unknown_free_space_never_holds_a_job(self):
        """آزمون: جای خالیِ نامعلوم (خطای statvfs) کار را نگه نمی‌دارد."""
        self.low()
        self.put("music.wav", b"x" * 10, 200 << 20)
        self.job.refresh_from_db()
        with mock.patch.object(transfer, "free_bytes", side_effect=OSError("x")):
            node_guard.reset_free_cache()
            self.assertFalse(node_guard.site_disk_waiting(self.job))

    def test_max_wait_error_names_the_site_disk(self):
        """آزمون: کارِ منتظرِ دیسک اگر به مهلتِ انتظار برسد دلیلِ درست («جای دیسکِ سایت») را می‌گیرد."""
        self.low()
        self.put("music.wav", b"x" * 10, 200 << 20)
        ComputeJob.objects.filter(pk=self.job.pk).update(max_wait_s=3600, queued_at=timezone.now() - timedelta(hours=3))
        SV.expire_overdue(force=True)
        self.job.refresh_from_db()
        self.assertEqual(self.job.state, S.FAILED)
        self.assertIn("جای دیسکِ سایت", self.job.error)
        self.assertIn("مهلتِ انتظار تمام شد", self.job.error)


class AudioJobsReadyTests(TestCase):
    """مسیریابیِ پیش‌دستانهٔ موسیقی/صدا با caps.audio_jobs_ready (عاملِ ۲٫۴۷)."""

    def mk(self, caps):
        """گره و کارِ voice.music ِ ساختگی. ورودی: caps؛ خروجی: (node، job)."""
        node = ComputeNode.objects.create(name="gpu-a%d" % ComputeNode.objects.count(), token="t%d" % ComputeNode.objects.count(),
                                          last_seen=timezone.now(), capabilities=caps)
        job = SV.enqueue("voice.music", {"prompt": "x", "seconds": 10}, dedupe=False, require_online=False)
        return node, job

    def test_not_ready_blocks(self):
        """آزمون: نصب هست ولی audio_jobs_ready.music = False ⇒ کار به این گره داده نمی‌شود."""
        node, job = self.mk({"audio": {"music": True}, "audio_jobs_ready": {"music": False}})
        self.assertTrue(SV.audio_blocked(node, job))

    def test_ready_or_old_agent_is_unchanged(self):
        """آزمون: آماده، یا عاملِ قدیمی بی این کلید ⇒ مثلِ قبل (مسدود نیست)."""
        node, job = self.mk({"audio": {"music": True}, "audio_jobs_ready": {"music": True}})
        self.assertFalse(SV.audio_blocked(node, job))
        node2, job2 = self.mk({"audio": {"music": True}})
        self.assertFalse(SV.audio_blocked(node2, job2))


class ErrorFaTests(TestCase):
    """توضیحِ فارسیِ آخرین خطای گره."""

    def test_dll_error_is_explained_in_persian(self):
        """آزمون: خطای «Unable to load DLL 'libvosk'» ⇒ قاعدهٔ dll_missing و متنِ فارسی (نه ۵۰۳ ِ سایت)."""
        raw = ("job fddca8db (voice.asr) failed: RuntimeError: /api/asr -> HTTP 503 {\"error\":\"Unable to load DLL 'libvosk' "
               "or one of its dependencies: The specified module could not be found. (0x8007007E)\"}")
        self.assertEqual(report.explain(raw)["code"], "dll_missing")
        fa = api.error_fa(raw)
        self.assertIn("کتابخانه", fa)
        self.assertIn("سرورِ پردازش", fa)

    def test_unknown_or_empty_is_blank(self):
        """آزمون: خطای ناشناخته یا خالی ⇒ "" (پنل متنِ خام را نشان می‌دهد)."""
        self.assertEqual(api.error_fa(""), "")
        self.assertEqual(api.error_fa("zzqq unexplained thing"), "")

    def test_node_json_carries_it(self):
        """آزمون: node_json کلیدِ last_error_fa را دارد."""
        node = ComputeNode.objects.create(name="gpu-e", token="e", last_seen=timezone.now())
        self.assertIn("last_error_fa", api.node_json(node))
