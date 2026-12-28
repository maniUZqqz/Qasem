# -*- coding: utf-8 -*-
"""آزمون‌های «الان چه کاری انجام می‌شود» (now.py / views_now.py؛ عاملِ ۲٫۴۲): «برای چه» ِ فارسی برای هر منشأ، دسترسیِ توکنِ گره فقط
به کارهای خودش، برگرداندن به صف بی‌شمارشِ تلاش، کارتِ پنل (عکس، کنترل‌ها، نتیجه)، سقفِ اندازه، دلیلِ انتظارِ «گرهٔ مکث‌شده»
و برابریِ فهرستِ کنترل‌ها با processing/now_info.py."""
import importlib.util
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import now as N
from . import queue as QV
from .models import ComputeJob, ComputeNode

S = ComputeJob.State


class _Base(TestCase):
    """پایه: دو گره، یک کارمند، پوشهٔ دادهٔ موقت."""

    def setUp(self):
        """آماده‌سازی."""
        self.tmp = Path(tempfile.mkdtemp())
        self.ctx = override_settings(NM_DATA_DIR=self.tmp)
        self.ctx.enable()
        self.node = ComputeNode.objects.create(name="gpu-now", last_seen=timezone.now(), capabilities={"agent": "2.42", "now_page": {"port": 8799}})
        self.other = ComputeNode.objects.create(name="gpu-other", last_seen=timezone.now(), capabilities={"agent": "2.40"})
        self.staff = get_user_model().objects.create_user("staff-now", password="x", is_staff=True)
        self.plain = get_user_model().objects.create_user("plain-now", password="x")
        self.c = APIClient()
        self.c.credentials(HTTP_AUTHORIZATION="Node " + self.node.token)

    def tearDown(self):
        """پاک‌سازی."""
        self.ctx.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def job(self, **kw):
        """ساختنِ یک کارِ نمونه."""
        d = {"kind": "echo", "payload": {"title": "نمونه"}, "origin": "selftest"}
        d.update(kw)
        return ComputeJob.objects.create(**d)


class PurposeTests(_Base):
    """«برای چه» ِ فارسی."""

    def test_every_origin_is_persian(self):
        """هر منشأ — شناخته یا ناشناخته یا خالی — متنِ فارسی دارد و اولِ متنِ کار کوتاه می‌آید."""
        for origin in list(N.ORIGIN_FA) + ["brand_new_thing", ""]:
            j = self.job(origin=origin, kind="ollama.generate", payload={"prompt": "x" * 500 + "\nsecond line", "model": "qwen3:8b"})
            p = N.purpose_fa(j)
            self.assertRegex(p, r"[؀-ۿ]", origin)
            self.assertLess(len(p), 400)
            self.assertNotIn("second line", p)
        j = self.job(origin="ollama", payload={"prompt": "api_key=SECRET123 write a caption"}, kind="ollama.generate")
        self.assertNotIn("SECRET123", N.purpose_fa(j))


class NodeApiTests(_Base):
    """API ِ گره: صف، عکس، برگرداندن."""

    def test_queue_only_own_jobs(self):
        """گره فقط کارهای در حالِ اجرای خودش + منتظرهایی که می‌تواند بگیرد را می‌بیند؛ نه کارِ در حالِ اجرای گرهٔ دیگر یا سنجاق‌شده به آن."""
        mine = self.job(state=S.RUNNING, node=self.node, claimed_at=timezone.now())
        theirs = self.job(state=S.RUNNING, node=self.other, claimed_at=timezone.now())
        waiting = self.job()
        pinned = self.job(node_wanted="gpu-other")
        done = self.job(state=S.COMPLETED, node=self.node, finished_at=timezone.now())
        d = self.c.get("/api/v1/compute/node/now/").json()
        uids = lambda rows: {r["uid"] for r in rows}  # noqa: E731
        self.assertEqual(uids(d["running"]), {str(mine.uid)})
        self.assertIn(str(waiting.uid), uids(d["waiting"]))
        self.assertNotIn(str(pinned.uid), uids(d["waiting"]))
        self.assertNotIn(str(theirs.uid), uids(d["running"]) | uids(d["waiting"]) | uids(d["recent"]))
        self.assertEqual(uids(d["recent"]), {str(done.uid)})
        self.assertTrue(d["running"][0]["purpose_fa"])
        self.assertNotIn("payload", d["running"][0])

    def test_needs_node_token(self):
        """بی توکنِ گره ⇒ ۴۰۱/۴۰۳."""
        self.assertIn(APIClient().get("/api/v1/compute/node/now/").status_code, (401, 403))

    def test_requeue_does_not_count_an_attempt(self):
        """برگرداندن به صف: QUEUED، بی‌گره، تلاش کم می‌شود، دو دقیقه بعد گرفتنی؛ کارِ گرهٔ دیگر ⇒ ۴۰۳."""
        j = self.job(state=S.RUNNING, node=self.node, claimed_at=timezone.now(), attempts=1)
        r = self.c.post("/api/v1/compute/node/jobs/%s/requeue/" % j.uid, {"delay_s": 120}, format="json").json()
        self.assertTrue(r["ok"])
        j.refresh_from_db()
        self.assertEqual(j.state, S.QUEUED)
        self.assertIsNone(j.node)
        self.assertEqual(j.attempts, 0)
        self.assertGreater(j.not_before, timezone.now())
        self.assertIn("gpu-now", j.message)
        t = self.job(state=S.RUNNING, node=self.other, claimed_at=timezone.now())
        self.assertEqual(self.c.post("/api/v1/compute/node/jobs/%s/requeue/" % t.uid, {}, format="json").status_code, 403)
        t.refresh_from_db()
        self.assertEqual(t.state, S.RUNNING)

    def test_snapshot_and_panel_actions_round_trip(self):
        """پنل کنترل می‌زند ⇒ گره یک بار می‌گیرد ⇒ نتیجه برمی‌گردد ⇒ کارت نشان می‌دهد."""
        staff = APIClient()
        staff.force_authenticate(self.staff)
        r = staff.post("/api/v1/compute/nodes/%d/now/" % self.node.pk, {"action": "node.pause", "args": {"minutes": 60}}, format="json")
        self.assertEqual(r.status_code, 202)
        aid = r.json()["action"]["id"]
        got = self.c.post("/api/v1/compute/node/now/", {"snapshot": {"running": [], "version": "2.42"}, "done": []}, format="json").json()
        self.assertEqual([a["id"] for a in got["actions"]], [aid])
        self.assertEqual(got["actions"][0]["by"], "staff-now")
        self.assertTrue(got["watch"])
        again = self.c.post("/api/v1/compute/node/now/", {"snapshot": {}, "done": []}, format="json").json()
        self.assertEqual(again["actions"], [], "an action is handed over once")
        self.c.post("/api/v1/compute/node/now/", {"snapshot": {"version": "2.42"}, "done": [{"id": aid, "ok": True, "text": "مکث شد"}]}, format="json")
        v = staff.get("/api/v1/compute/nodes/%d/now/" % self.node.pk).json()
        self.assertEqual(v["results"][0]["text"], "مکث شد")
        self.assertEqual(v["pending"], [])
        self.assertTrue(v["node"]["supported"])
        self.assertEqual(v["snapshot"]["version"], "2.42")
        self.assertIn("node.pause", v["catalog"])

    def test_bad_actions_and_limits(self):
        """کنترلِ ناشناخته، مکثِ تونل بی «می‌دانم»، شناسهٔ بد ⇒ ۴۰۹؛ زمانِ بیش از سقف بریده می‌شود؛ کاربرِ عادی ⇒ ۴۰۳."""
        staff = APIClient()
        staff.force_authenticate(self.staff)
        url = "/api/v1/compute/nodes/%d/now/" % self.node.pk
        self.assertEqual(staff.post(url, {"action": "shell", "args": {}}, format="json").status_code, 409)
        self.assertEqual(staff.post(url, {"action": "link.pause", "args": {"minutes": 30}}, format="json").status_code, 409)
        self.assertEqual(staff.post(url, {"action": "job.cancel", "args": {"uid": "a;b"}}, format="json").status_code, 409)
        r = staff.post(url, {"action": "remote.block", "args": {"minutes": 10 ** 6}}, format="json").json()
        self.assertEqual(r["action"]["args"]["minutes"], 24 * 60)
        plain = APIClient()
        plain.force_authenticate(self.plain)
        self.assertEqual(plain.get(url).status_code, 403)
        for _ in range(N.MAX_PENDING):
            staff.post(url, {"action": "diagnose"}, format="json")
        self.assertEqual(staff.post(url, {"action": "diagnose"}, format="json").status_code, 409)

    def test_big_snapshot_is_cut(self):
        """عکسِ بیش از سقف ذخیره نمی‌شود (فقط خلاصه)."""
        N.store_snapshot(self.node, {"running": [{"x": "y" * 100}] * 400, "version": "2.42"}, [])
        v = N.panel_view(self.node, watch=False)
        self.assertTrue(v["snapshot"]["too_big"])

    def test_unanswered_actions_expire(self):
        """کنترلی که گره در ۱۰ دقیقه جواب نداد «بی‌جواب» می‌شود."""
        row = N.request_action(self.node, "diagnose", {}, "staff-now")
        import time as _t
        from unittest import mock
        with mock.patch.object(N.time, "time", return_value=_t.time() + N.PENDING_TTL_S + 5):
            v = N.panel_view(self.node, watch=False)
        self.assertEqual(v["results"][0]["id"], row["id"])
        self.assertEqual(v["results"][0]["state"], "expired")


class PausedNodeTests(_Base):
    """دلیلِ انتظار وقتی تنها گرهٔ توانا مکث شده."""

    def test_wait_reason_says_paused(self):
        """گرهٔ مکث‌شده کار برنمی‌دارد و صف دلیلش را به فارسی می‌گوید."""
        self.other.enabled = False
        self.other.save()
        self.node.capabilities = {"agent": "2.42", "paused": {"until": 0, "by": "owner"}}
        self.node.save()
        j = self.job()
        row = QV.one(j) if hasattr(QV, "one") else None
        reason = row["wait_reason"] if row else QV._wait_reason(j, timezone.now(), QV._nodes(), 1)[0]
        self.assertEqual(reason, "paused")
        self.assertIn("مکث", row["status_text"])


class CatalogParityTests(TestCase):
    """فهرستِ کنترل‌های سایت و گره یکی است."""

    def test_same_actions_as_the_agent(self):
        """کلیدها و سقف‌ها در processing/now_info.py و now.py برابرند."""
        path = Path(settings.BASE_DIR).parent / "processing" / "now_info.py"
        spec = importlib.util.spec_from_file_location("nm_now_info_parity", str(path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(set(mod.ACTIONS), set(N.ACTIONS))
        self.assertEqual(mod.MAX_MINUTES, N.MAX_MINUTES)
        self.assertEqual(mod.DEFAULT_MINUTES, N.DEFAULT_MINUTES)


class ComfyTitleTests(TestCase):
    """نامِ کارِ ComfyUI در صفِ پنل و کنسولِ سیستمِ پردازش یکی است و قابِ اولِ ویدیو «عکس» نامیده نمی‌شود."""

    def test_titles(self):
        """قابِ اول، صحنهٔ ویدیو، عکس."""
        from apps.compute import queue as QV

        def title(prefix, node="KSampler"):
            graph = {"1": {"class_type": node, "inputs": {}}, "2": {"class_type": "SaveImage", "inputs": {"filename_prefix": prefix}}}
            return QV.title_of(ComputeJob(kind="comfy.graph", payload={"graph": graph}))

        self.assertEqual(title("upmarket/anchors/scene_1"), "ساختِ ویدیو: قابِ اولِ صحنهٔ ۱")
        self.assertEqual(title("upmarket/script_54/segment_3", "WanFirstLastFrameToVideo"), "ساختِ ویدیو: صحنهٔ ۳")
        self.assertEqual(title("upmarket/images/product_57"), "ساختِ عکس")
        self.assertEqual(QV.title_of(ComputeJob(kind="comfy.graph", payload={})), QV.kind_label("comfy.graph"))
