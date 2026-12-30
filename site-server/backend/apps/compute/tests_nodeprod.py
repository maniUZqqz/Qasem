"""آزمون‌های سخت‌سازیِ تولیدِ صفِ پردازش (۱۴۰۵/۰۹/۲۹، node_guard + node_health، عاملِ ۲٫۴۳).

«گره آماده نیست» بی‌شمارشِ تلاش، نوعِ بسته روی گره، مدلِ متنِ هر گره، سنجاقِ گرهٔ خاموش، برگشتِ کار پس از ری‌استارتِ عامل،
و سلامت/هشدارهای فارسیِ صفحهٔ گره. همه با دادهٔ ساختگی.
"""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: NotReadyTests، RoutingTests، PinTests، RestartTests، HealthTests
# وابسته به: compute.node_guard، compute.node_health، compute.services، compute.models
import tempfile
from datetime import timedelta
from pathlib import Path

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import node_guard as NG, services as SV
from .models import ComputeJob, ComputeNode
from .node_health import health

TMP = tempfile.mkdtemp(prefix="nm-compute-nodeprod-test-")


def _node(name="gpu-1", online=True, **caps):
    """گرهٔ ساختگی. ورودی: name، online، **caps؛ خروجی: ComputeNode. اثر: نوشتن در دیتابیس."""
    c = {"comfyui": True, "ollama": True, "voice": True, "agent": "2.43"}
    c.update(caps)
    return ComputeNode.objects.create(name=name, capabilities=c,
                                      last_seen=timezone.now() if online else timezone.now() - timedelta(hours=2))


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True)
class NotReadyTests(TestCase):
    """پایانِ node_not_ready ⇒ بی‌شمارشِ تلاش، پیامِ فارسی، و همان گره تا مهلت آن را نمی‌گیرد."""

    def test_not_ready_is_free_and_avoids_the_same_node(self):
        """آزمون: تلاش برمی‌گردد، کار QUEUED با why_fa، گرهٔ دیگر می‌گیرد، همان گره نه."""
        a, b = _node("gpu-1"), _node("gpu-2")
        job = SV.enqueue("comfy.graph", {"x": 1}, origin="test", require_online=False)
        got = SV.claim(a)
        self.assertEqual(got.pk, job.pk)
        got.refresh_from_db()
        self.assertEqual(got.attempts, 1)
        SV.finish(got, a, False, "NODE_NOT_READY: comfyui did not start",
                  {"retryable": True, "node_not_ready": True, "wait_s": 900, "why_fa": "سرویسِ ComfyUI بالا نیامد"})
        job.refresh_from_db()
        self.assertEqual(job.state, ComputeJob.State.QUEUED)
        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.message, "سرویسِ ComfyUI بالا نیامد")
        self.assertIsNone(SV.claim(a), "the node that said «not ready» must not get it back at once")
        self.assertEqual(SV.claim(b).pk, job.pk)

    def test_cap_charges_attempts_again(self):
        """آزمون: بیش از MAX_NOT_READY بار ⇒ مثلِ خطای عادی (تلاش حساب می‌شود)."""
        a = _node("gpu-1")
        job = SV.enqueue("comfy.graph", {"x": 2}, origin="test", require_online=False)
        job.result = {"not_ready": {"node": "other", "until": timezone.now().isoformat(), "count": NG.MAX_NOT_READY}}
        job.save()
        got = SV.claim(a)
        SV.finish(got, a, False, "NODE_NOT_READY: x", {"retryable": True, "node_not_ready": True})
        job.refresh_from_db()
        self.assertEqual(job.attempts, 1, "after the cap the attempt is charged like any failure")
        self.assertIn("تلاشِ دوباره", job.message)

    def test_env_blocked_kind_is_not_given(self):
        """آزمون: caps.env_blocked ِ زنده ⇒ آن نوع به این گره داده نمی‌شود؛ پایان‌یافته ⇒ داده می‌شود."""
        future = timezone.now().timestamp() + 600
        a = _node("gpu-1", env_blocked={"comfy.graph": {"until": future, "why": "x"}})
        SV.enqueue("comfy.graph", {"x": 3}, origin="test", require_online=False)
        self.assertIsNone(SV.claim(a))
        a.capabilities = {**a.capabilities, "env_blocked": {"comfy.graph": {"until": future - 1200, "why": "x"}}}
        a.save()
        self.assertIsNotNone(SV.claim(a))


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True)
class RoutingTests(TestCase):
    """مدلِ متن: فقط گره‌ای که مدل یا جایگزینش را دارد."""

    def test_ollama_job_goes_to_the_node_with_the_model(self):
        """آزمون: کارِ gemma3:12b به گرهٔ بی gemma (عاملِ قدیمی) نمی‌رسد؛ عاملِ ۲٫۴۳ با جایگزینِ نصب‌شده می‌گیرد."""
        old = _node("gpu-old", ollama_models=["qwen3:8b"])
        job = SV.enqueue("ollama.generate", {"model": "gemma3:12b", "prompt": "سلام",
                                             "model_alternatives": ["gemma3:12b", "qwen3:14b", "qwen3:8b"]}, origin="test", require_online=False)
        self.assertIsNone(SV.claim(old), "an agent without model choice must not get a model it does not have")
        old.capabilities = {**old.capabilities, "ollama_model_choice": True}
        old.save()
        self.assertEqual(SV.claim(old).pk, job.pk)

    def test_unknown_model_list_keeps_old_behaviour(self):
        """آزمون: گره‌ای که فهرستِ مدل نفرستاده ⇒ مثلِ قبل می‌گیرد."""
        n = _node("gpu-1")
        job = SV.enqueue("ollama.generate", {"model": "gemma3:12b", "prompt": "x"}, origin="test", require_online=False)
        self.assertEqual(SV.claim(n).pk, job.pk)

    def test_alternatives_follow_the_kind(self):
        """آزمون: جایگزین‌ها از زنجیرهٔ همان نوع (متن/بینایی) و مدلِ ناشناخته فقط خودش."""
        alts = NG.model_alternatives("gemma3:12b")
        self.assertEqual(alts[0], "gemma3:12b")
        self.assertIn("qwen3:8b", alts)
        self.assertEqual(NG.model_alternatives("my-own:1b"), ["my-own:1b"])
        self.assertTrue(NG.ollama_blocked(_node("v", ollama_models=["qwen3:8b"]),
                                          ComputeJob(kind="ollama.generate", payload={"model": "qwen3-vl:30b"})))
        self.assertFalse(NG.ollama_blocked(_node("w", ollama_models=["qwen3:8b:latest"]),
                                           ComputeJob(kind="ollama.generate", payload={"model": "qwen3:8b"})))


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True)
class PinTests(TestCase):
    """سنجاق به گرهٔ خاموش: آزمون لغو، کارِ واقعی آزاد، دستورِ گره دست‌نخورده."""

    def test_selftest_for_an_offline_node_expires(self):
        """آزمون: آزمونِ خودکارِ گرهٔ ۲ ساعت خاموش ⇒ لغو با یادداشتِ فارسی."""
        _node("gpu-off", online=False)
        job = SV.enqueue("ollama.generate", {"model": "qwen3:8b", "prompt": "t"}, origin="selftest", require_online=False, node="gpu-off")
        ComputeJob.objects.filter(pk=job.pk).update(queued_at=timezone.now() - timedelta(minutes=5))
        out = NG.release_pins()
        job.refresh_from_db()
        self.assertEqual(out["cancelled"], 1)
        self.assertEqual(job.state, ComputeJob.State.CANCELLED)
        self.assertIn("خاموش است", job.message)

    def test_real_job_falls_back_after_the_grace(self):
        """آزمون: کارِ واقعیِ سنجاق‌شده به گرهٔ خاموش پس از مهلت ⇒ سنجاق برداشته؛ پیش از مهلت دست نمی‌خورد."""
        _node("gpu-off", online=False)
        on = _node("gpu-on")
        job = SV.enqueue("comfy.graph", {"x": 9}, origin="test", require_online=False, node="gpu-off")
        self.assertEqual(NG.release_pins()["released"], 0)
        ComputeJob.objects.filter(pk=job.pk).update(queued_at=timezone.now() - timedelta(minutes=NG.PIN_FALLBACK_S // 60 + 1))
        self.assertEqual(NG.release_pins()["released"], 1)
        job.refresh_from_db()
        self.assertEqual(job.node_wanted, "")
        self.assertEqual(SV.claim(on).pk, job.pk)

    def test_node_specific_scheduled_and_hold_pins_are_left_alone(self):
        """آزمون: دانلودِ مدل روی همان گره (ollama.pull)، سنجش (bench)، کارِ زمان‌بندی‌شدهٔ هنوز-نرسیده و نگه‌داشتنِ «~…» دست نمی‌خورند."""
        _node("gpu-off", online=False)
        _node("gpu-on")
        old = timezone.now() - timedelta(hours=3)
        pull = SV.enqueue("ollama.pull", {"model": "m"}, origin="test", require_online=False, node="gpu-off")
        bench = SV.enqueue("photo.matting", {"model": "x", "bench": True}, origin="test", require_online=False, node="gpu-off")
        later = SV.enqueue("comfy.graph", {"x": 11}, origin="test", require_online=False, node="gpu-off")
        hold = SV.enqueue("comfy.graph", {"x": 12}, origin="test", require_online=False, node="~translating")
        ComputeJob.objects.filter(pk__in=[pull.pk, bench.pk, later.pk, hold.pk]).update(queued_at=old)
        ComputeJob.objects.filter(pk=later.pk).update(not_before=timezone.now() + timedelta(hours=5))
        self.assertEqual(NG.release_pins(), {"cancelled": 0, "released": 0})
        for j, want in ((pull, "gpu-off"), (bench, "gpu-off"), (later, "gpu-off"), (hold, "~translating")):
            j.refresh_from_db()
            self.assertEqual(j.node_wanted, want)

    def test_node_command_pin_is_strict(self):
        """آزمون: node.* هرگز آزاد نمی‌شود."""
        _node("gpu-off", online=False)
        job = SV.enqueue("node.models", {}, origin="test", require_online=False, node="gpu-off")
        ComputeJob.objects.filter(pk=job.pk).update(queued_at=timezone.now() - timedelta(hours=3))
        NG.release_pins()
        job.refresh_from_db()
        self.assertEqual(job.node_wanted, "gpu-off")
        self.assertEqual(job.state, ComputeJob.State.QUEUED)


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True)
class RestartTests(TestCase):
    """عاملِ ری‌استارت‌شده: کارِ فرایندِ قبلی بی‌شمارشِ تلاش همان لحظه به صف."""

    def test_new_started_at_requeues_without_attempt(self):
        """آزمون: heartbeat با started_at ِ تازه ⇒ کارِ RUNNING ِ قبلی QUEUED با تلاشِ برگشته؛ همان started_at ⇒ هیچ."""
        node = _node("gpu-1", started_at=1000)
        job = SV.enqueue("comfy.graph", {"x": 5}, origin="test", require_online=False)
        SV.claim(node)
        ComputeJob.objects.filter(pk=job.pk).update(state=ComputeJob.State.RUNNING, claimed_at=timezone.now() - timedelta(minutes=3),
                                                    heartbeat_at=timezone.now())
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION="Node " + node.token)
        self.assertEqual(c.post("/api/v1/compute/heartbeat/", {"comfyui": True, "started_at": 1000}, format="json").status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.state, ComputeJob.State.RUNNING, "same process: nothing happens")
        self.assertEqual(c.post("/api/v1/compute/heartbeat/", {"comfyui": True, "started_at": 2000}, format="json").status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.state, ComputeJob.State.QUEUED)
        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.last_node_name, "gpu-1")
        self.assertIn("دوباره راه افتاد", job.message)

    def test_a_file_on_its_way_does_not_hold_back_the_update(self):
        """آزمون: کارِ ساخته‌شده‌ای که فقط فایلش در راه است گره را «مشغول» نمی‌کند (به‌روزرسانی و کارِ تازه می‌رسد)؛ کارِ در حالِ ساخت می‌کند."""
        from . import autopilot
        node = _node("gpu-1", started_at=1000)
        jobs = [SV.enqueue("comfy.graph", {"x": n}, origin="test", require_online=False) for n in (1, 2)]
        ComputeJob.objects.filter(pk__in=[j.pk for j in jobs]).update(state=ComputeJob.State.RUNNING, node=node)
        self.assertFalse(autopilot.node_idle(node))
        node.capabilities = {**(node.capabilities or {}), "outbox": {"pending": 1, "uids": [str(jobs[0].uid)]}}
        self.assertFalse(autopilot.node_idle(node))              # دومی هنوز ساخته می‌شود
        node.capabilities["outbox"]["uids"].append(str(jobs[1].uid))
        self.assertTrue(autopilot.node_idle(node))
        node.capabilities["outbox"] = {"pending": 2}             # عاملِ قدیمی فقط شمار می‌فرستد
        self.assertFalse(autopilot.node_idle(node))

    def test_a_made_result_in_the_send_queue_is_neither_lost_nor_given_out_again(self):
        """آزمون: گره می‌گوید «ساخته‌ام، در نوبتِ فرستادن است» ⇒ مهلت تازه می‌شود؛ کارِ برگشته به صف همان لحظه پس می‌آید و دوباره داده نمی‌شود؛
        کارِ لغوشده و کارِ گرهٔ دیگر دست نمی‌خورد."""
        node = _node("gpu-1", started_at=1000)
        old = timezone.now() - timedelta(hours=1)
        R, Q = ComputeJob.State.RUNNING, ComputeJob.State.QUEUED

        def mk(n, **kw):
            j = SV.enqueue("comfy.graph", {"x": n}, origin="test", require_online=False)
            ComputeJob.objects.filter(pk=j.pk).update(claimed_at=old, heartbeat_at=old, **kw)
            return j
        waiting, back = mk(1, state=R, node=node), mk(2, state=Q, last_node_name="gpu-1")
        stopped, other = mk(3, state=R, node=node, cancel_requested=True), mk(4, state=Q, last_node_name="gpu-2")
        uids = [str(j.uid) for j in (waiting, back, stopped, other)] + ["نادرست"]
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION="Node " + node.token)
        body = {"comfyui": True, "started_at": 1000, "outbox": {"pending": 4, "uids": uids}}
        self.assertEqual(c.post("/api/v1/compute/heartbeat/", body, format="json").status_code, 200)
        SV.requeue_stale()
        for j in (waiting, back, stopped, other):
            j.refresh_from_db()
        self.assertEqual((waiting.state, back.state, back.node_id), (R, R, node.pk))
        self.assertGreater(waiting.heartbeat_at, old)
        self.assertEqual((stopped.state, other.state), (ComputeJob.State.CANCELLED, Q))
        # عامل ری‌استارت شد (به‌روزرسانی): کارِ برگشته به صف با همان ضربان دوباره مالِ خودش است
        self.assertEqual(c.post("/api/v1/compute/heartbeat/", {**body, "started_at": 2000}, format="json").status_code, 200)
        waiting.refresh_from_db()
        self.assertEqual((waiting.state, waiting.node_id), (R, node.pk))
        r = c.post("/api/v1/compute/claim/", {"lane": "main"}, format="json").json()
        self.assertNotIn((r.get("job") or {}).get("uid"), uids[:3])
        # نسخهٔ قدیمیِ عامل فقط شمار می‌فرستد
        node.capabilities = {"outbox": {"pending": 2}}
        self.assertEqual(SV.keep_delivering(node), 0)


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True, NM_NODE_SYS_DISK_LOW_GB=40)
class HealthTests(TestCase):
    """سلامت و هشدارهای فارسیِ صفحهٔ گره."""

    def test_down_and_disk_alerts(self):
        """آزمون: خاموشِ بیش از ۱۰ دقیقه و C: ِ کم ⇒ هشدارِ فارسی؛ API کلیدِ health را می‌دهد."""
        n = _node("gpu-1", online=False, disk_sys_free_gb=12.5, disk_sys_name="C:", gpu_temp_c=61, disk_free_gb=12.5)
        h = health(n)
        codes = {a["code"] for a in h["alerts"]}
        self.assertIn("down", codes)
        self.assertIn("sys_disk", codes)
        self.assertNotIn("data_disk", codes, "same drive: one alert, not two")
        self.assertIn("۱۲٫۵", [a for a in h["alerts"] if a["code"] == "sys_disk"][0]["text"])
        self.assertEqual(h["gpu_temp_c"], 61.0)
        from django.contrib.auth import get_user_model

        admin = get_user_model().objects.create_superuser("adm", "a@example.com", "x")
        c = APIClient()
        c.force_authenticate(admin)
        rows = c.get("/api/v1/compute/nodes/").json()
        row = rows[0] if isinstance(rows, list) else (rows.get("nodes") or rows.get("results"))[0]
        self.assertIn("health", row)

    def test_healthy_online_node_has_no_alerts(self):
        """آزمون: گرهٔ آنلاین با فضای کافی و دمای عادی ⇒ بی هشدار؛ هشدارِ Ollama ِ بیرونی دیده می‌شود."""
        n = _node("gpu-1", disk_sys_free_gb=120, gpu_temp_c=55, ollama_guard={"warn_fa": "Ollama ِ مالک بی تنظیم است."})
        h = health(n)
        self.assertEqual(h["alerts"], [])
        self.assertIn("Ollama", h["ollama_warn"])
