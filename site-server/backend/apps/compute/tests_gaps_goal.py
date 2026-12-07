# -*- coding: utf-8 -*-
"""هدفِ کلی («با روشن‌کردنِ سرورِ پردازش همه‌چیز خودکار نصب، اجرا و آزموده شود»): آزمونِ خودکار با روشن‌شدنِ گره و «کارهای مالک» (ردیفِ InstAI از آزمونِ «instai» می‌خواند).

بدونِ گرهٔ واقعی: گره و جوابش ساختگی‌اند.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: PresenceTests، OwnerStepsTests
# وابسته به: compute.autopilot، compute.models، compute.owner_steps
import json
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import autopilot, owner_steps
from .models import ComputeNode, SelfTestResult, SelfTestRun


class PresenceTests(TestCase):
    """گروهِ آزمون‌های «حضور» — 5 آزمون."""
    def setUp(self):
        """آماده‌سازیِ هر آزمون (دادهٔ نمونه، کلاینت API، تنظیمات)."""
        self.tmp = Path(tempfile.mkdtemp(prefix="nm-presence-"))
        self.ov = override_settings(NM_DATA_DIR=self.tmp)
        self.ov.enable()
        self.node = ComputeNode.objects.create(name="n1", capabilities={"agent": "2.24"}, last_seen=timezone.now() - timedelta(hours=20))

    def tearDown(self):
        """پاک‌سازی پس از هر آزمون."""
        self.ov.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_first_sight_of_an_offline_node_remembers_since_when(self):
        """آزمون: اولین دیدنِ گرهٔ آفلاین «از کِی» را به‌خاطر می‌سپارد."""
        self.assertFalse(autopilot.note_presence(self.node))
        st = json.loads((self.tmp / "node-online-state.json").read_text(encoding="utf-8"))
        rec = st[str(self.node.pk)]
        self.assertFalse(rec["online"])
        self.assertLess(rec["since"], timezone.now().timestamp() - 3600 * 19, "the outage starts at last_seen, not at the first check")

    def test_coming_back_after_a_real_outage_fires_once(self):
        """آزمون: بازگشت بعد از قطعیِ واقعی یک بار شلیک می‌کند."""
        self.assertFalse(autopilot.note_presence(self.node))
        self.node.last_seen = timezone.now()
        self.node.save()
        self.assertTrue(autopilot.note_presence(self.node), "off for 20 h then on ⇒ test everything")
        self.assertFalse(autopilot.note_presence(self.node), "only once per outage")

    def test_a_short_blip_does_not_count(self):
        """آزمون: قطعیِ لحظه‌ای حساب نمی‌شود."""
        self.node.last_seen = timezone.now()
        self.node.save()
        self.assertFalse(autopilot.note_presence(self.node))           # online, remembered
        self.node.last_seen = timezone.now() - timedelta(minutes=3)
        self.node.save()
        self.assertFalse(autopilot.note_presence(self.node))           # offline (3 min)
        self.node.last_seen = timezone.now()
        self.node.save()
        self.assertFalse(autopilot.note_presence(self.node), "three minutes is a network blip, not a power-on")

    def test_tick_starts_an_online_run_for_the_updated_node(self):
        """آزمون: tick برای گرهٔ به‌روزشده یک اجرای آنلاین شروع می‌کند."""
        self.assertFalse(autopilot.note_presence(self.node))
        self.node.last_seen = timezone.now()
        self.node.save()
        with mock.patch("apps.compute.selftests.runner.start_run") as start, mock.patch("apps.compute.autopilot.update_wanted", return_value=(False, "")), \
                mock.patch("apps.compute.autopilot.send_update", return_value=None), mock.patch("apps.compute.selftests.runner.advance_all", return_value={}),                 mock.patch("apps.compute.autopilot.nightly_due", return_value=""):
            out = autopilot.tick()
        start.assert_called_once()
        self.assertEqual(start.call_args[0][1], "online")
        self.assertEqual(out["online"], 1)

    def test_tick_waits_for_a_pending_update_first(self):
        """آزمون: tick اول منتظرِ به‌روزرسانیِ در انتظار می‌ماند."""
        self.assertFalse(autopilot.note_presence(self.node))
        self.node.last_seen = timezone.now()
        self.node.save()
        with mock.patch("apps.compute.selftests.runner.start_run") as start, mock.patch("apps.compute.autopilot.update_wanted", return_value=(True, "x")), \
                mock.patch("apps.compute.autopilot.send_update", return_value=None), mock.patch("apps.compute.selftests.runner.advance_all", return_value={}),                 mock.patch("apps.compute.autopilot.nightly_due", return_value=""):
            autopilot.tick()
        start.assert_not_called()


class OwnerStepsTests(TestCase):
    """گروهِ آزمون‌های «مراحلِ مالک» — 7 آزمون."""
    def setUp(self):
        """آماده‌سازیِ هر آزمون (دادهٔ نمونه، کلاینت API، تنظیمات)."""
        self.tmp = Path(tempfile.mkdtemp(prefix="nm-owner-"))
        self.ov = override_settings(NM_DATA_DIR=self.tmp)
        self.ov.enable()
        U = get_user_model()
        self.staff = U.objects.create_user("os-staff", password="x", is_staff=True)
        self.user = U.objects.create_user("os-user", password="x")
        self.c = APIClient()
        self.c.force_authenticate(self.staff)

    def tearDown(self):
        """پاک‌سازی پس از هر آزمون."""
        self.ov.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_lists_every_manual_step_with_a_state_and_how(self):
        """آزمون: ساخت هر گامِ دستی را با وضع و روش فهرست می‌کند."""
        d = owner_steps.build()
        keys = [s["key"] for s in d["steps"]]
        for want in ("node_on", "instai_fresh", "ig_login", "metis_credit", "c21st_key", "remotion_licence"):
            self.assertIn(want, keys)
        for s in d["steps"]:
            self.assertIn(s["state"], ("ok", "todo", "wait", "unknown"))
            self.assertTrue(s["title"] and s["how"] and s["detail"])
        self.assertEqual(d["total"], len(keys))

    def test_node_step_follows_the_live_node(self):
        """آزمون: گامِ گره زنده‌بودنِ گره را دنبال می‌کند."""
        self.assertEqual(next(s for s in owner_steps.build()["steps"] if s["key"] == "node_on")["state"], "unknown")
        node = ComputeNode.objects.create(name="gpu1", capabilities={"agent": "2.24"}, last_seen=timezone.now() - timedelta(hours=30))
        row = next(s for s in owner_steps.build()["steps"] if s["key"] == "node_on")
        self.assertEqual(row["state"], "todo")
        self.assertIn("30 ساعت", row["detail"].replace("۳۰", "30"))
        node.last_seen = timezone.now()
        node.save()
        self.assertEqual(next(s for s in owner_steps.build()["steps"] if s["key"] == "node_on")["state"], "ok")

    def test_instai_step_is_a_manual_zip_until_the_node_agent_has_the_neighbour(self):
        """آزمون: گامِ InstAI تا وقتی عاملِ گره همسایه را ندارد zip ِ دستی است."""
        with mock.patch.object(owner_steps, "_instai_auto", return_value=False):
            row = next(s for s in owner_steps.build()["steps"] if s["key"] == "instai_fresh")
        self.assertEqual(row["state"], "todo")
        self.assertIn("ZIP", row["title"])
        self.assertIn("START.bat", row["how"])
        self.assertNotIn("کارِ دستی لازم نیست", row["how"], "never promise automation the agent does not have")

    @mock.patch.object(owner_steps, "_instai_auto", return_value=True)
    def test_instai_step_follows_the_selftest_result(self, _auto):
        """آزمون: گامِ InstAI نتیجهٔ آزمونِ خودکار را دنبال می‌کند."""
        node = ComputeNode.objects.create(name="gpu2", capabilities={"agent": "2.24"}, last_seen=timezone.now())
        run = SelfTestRun.objects.create(node=node, trigger="online")
        SelfTestResult.objects.create(run=run, key="instai", label="x", state="FAILED", detail="پوشهٔ InstAI یک ZIPِ قدیمی است")
        row = next(s for s in owner_steps.build()["steps"] if s["key"] == "instai_fresh")
        self.assertEqual(row["state"], "todo")
        self.assertIn("ZIPِ قدیمی", row["detail"])
        SelfTestResult.objects.filter(run=run, key="instai").update(state="WAITING", detail="InstAI در حالِ به‌روزرسانی است")
        row = next(s for s in owner_steps.build()["steps"] if s["key"] == "instai_fresh")
        self.assertEqual(row["state"], "wait", "an update in progress is not a task for the owner")
        SelfTestResult.objects.filter(run=run, key="instai").update(state="PASSED", detail="InstAI 0.12.0 روشن است")
        self.assertEqual(next(s for s in owner_steps.build()["steps"] if s["key"] == "instai_fresh")["state"], "ok")
        row = next(s for s in owner_steps.build()["steps"] if s["key"] == "instai_fresh")
        self.assertIn("کارِ دستی لازم نیست", row["how"])

    def _write_extra(self, items):
        """فایلِ کارهای مخصوصِ نصب (owner-steps-extra.json) را در پوشهٔ دادهٔ آزمون می‌نویسد."""
        import json

        (self.tmp / "owner-steps-extra.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")

    def test_no_brand_specific_step_is_built_into_the_code(self):
        """آزمون: هیچ کارِ مخصوصِ یک برند در کد نیست (پیش‌تر «تأییدِ واقعیت‌های چغر» بود)؛ بدونِ فایلِ داده فقط کارهای عمومی هست."""
        keys = [s["key"] for s in owner_steps.build()["steps"]]
        self.assertNotIn("chagher_facts", keys)
        self.assertEqual(owner_steps.custom_steps(), [])

    def test_extra_steps_come_from_the_data_file(self):
        """آزمون: کارهای مخصوصِ نصب از owner-steps-extra.json می‌آیند؛ ورودیِ خراب، کلیدِ تکراری یا کلیدِ عمومی نادیده است و رقم‌ها فارسی می‌شود."""
        self._write_extra([
            {"key": "brand_facts", "title": "تأییدِ قیمت‌ها", "detail": "از 12 مورد 3 مانده", "how": "در دانشِ محصول وارد کنید."},
            {"key": "brand_facts", "title": "تکراری", "detail": "x", "how": "y"},
            {"key": "node_on", "title": "تداخل با کارِ عمومی", "detail": "x", "how": "y"},
            {"title": "بی‌کلید"},
            "نه-دیکشنری",
        ])
        rows = {s["key"]: s for s in owner_steps.build()["steps"]}
        self.assertIn("brand_facts", rows)
        self.assertEqual(rows["brand_facts"]["state"], "wait")
        self.assertTrue(rows["brand_facts"]["markable"])
        self.assertEqual(rows["brand_facts"]["detail"], "از ۱۲ مورد ۳ مانده")
        self.assertEqual(rows["node_on"]["title"], "روشن‌کردنِ سرورِ پردازش (کامپیوترِ گرافیکی)")
        (self.tmp / "owner-steps-extra.json").write_text("not json", encoding="utf-8")
        self.assertEqual(owner_steps.custom_steps(), [])

    def test_node_step_counts_every_enabled_node(self):
        """آزمون: دو سرورِ پردازش: تا یکی روشن است «انجام‌شده» است و خاموشِ دیگر فقط گزارش می‌شود؛ هر دو خاموش ⇒ هر دو با زمانِ فارسی نام برده می‌شوند."""
        a = ComputeNode.objects.create(name="gpu-a", capabilities={"agent": "2.39"}, last_seen=timezone.now() - timedelta(hours=30))
        b = ComputeNode.objects.create(name="gpu-b", capabilities={"agent": "2.39"}, last_seen=timezone.now() - timedelta(days=3))
        row = next(s for s in owner_steps.build()["steps"] if s["key"] == "node_on")
        self.assertEqual(row["state"], "todo")
        self.assertIn("«gpu-a»", row["detail"])
        self.assertIn("«gpu-b»", row["detail"])
        self.assertIn("۳۰ ساعت", row["detail"])
        self.assertIn("۳ روز", row["detail"])
        b.last_seen = timezone.now()
        b.save()
        row = next(s for s in owner_steps.build()["steps"] if s["key"] == "node_on")
        self.assertEqual(row["state"], "ok")
        self.assertIn("«gpu-b» روشن است", row["detail"])
        self.assertIn("«gpu-a»", row["detail"])
        self.assertIn("منتظر نمی‌مانند", row["detail"])
        self.assertNotRegex(row["detail"], r"[0-9]")

    def test_decision_steps_close_with_the_owner_tick_only(self):
        """آزمون: گام‌های تصمیم فقط با تیکِ مالک بسته می‌شوند."""
        self._write_extra([{"key": "chagher_facts", "title": "تأییدِ واقعیت‌ها", "detail": "هنوز نه", "how": "تأیید کنید"}])
        row = next(s for s in owner_steps.build()["steps"] if s["key"] == "chagher_facts")
        self.assertEqual(row["state"], "wait")
        self.assertTrue(row["markable"])
        live = next(s for s in owner_steps.build()["steps"] if s["key"] == "instai_fresh")
        self.assertFalse(live["markable"], "a live-checked step cannot be ticked by hand")
        owner_steps.set_mark("chagher_facts", True)
        self.assertEqual(next(s for s in owner_steps.build()["steps"] if s["key"] == "chagher_facts")["state"], "ok")
        owner_steps.set_mark("chagher_facts", False)
        self.assertEqual(next(s for s in owner_steps.build()["steps"] if s["key"] == "chagher_facts")["state"], "wait")
        with self.assertRaises(KeyError):
            owner_steps.set_mark("nope", True)

    def test_api_is_staff_only_and_posts_marks(self):
        """آزمون: API فقط کارکنان است و علامت‌ها را ثبت می‌کند."""
        self.assertIn(APIClient().get("/api/v1/compute/owner-steps/").status_code, (401, 403))
        u = APIClient()
        u.force_authenticate(self.user)
        self.assertEqual(u.get("/api/v1/compute/owner-steps/").status_code, 403)
        r = self.c.get("/api/v1/compute/owner-steps/")
        self.assertEqual(r.status_code, 200, r.content)
        r = self.c.post("/api/v1/compute/owner-steps/", {"key": "remotion_licence", "done": True}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(next(s for s in r.json()["steps"] if s["key"] == "remotion_licence")["state"], "ok")
        self.assertEqual(self.c.post("/api/v1/compute/owner-steps/", {"key": "zzz", "done": True}, format="json").status_code, 404)

    def test_a_broken_live_check_does_not_break_the_list(self):
        """آزمون: بررسیِ زندهٔ خراب فهرست را نمی‌شکند."""
        with mock.patch.object(owner_steps, "_metis", side_effect=RuntimeError("boom")):
            defs = owner_steps.definitions()
        self.assertTrue(defs)
        with mock.patch("apps.compute.owner_steps._latest_selftest", side_effect=RuntimeError("db down")), mock.patch.object(owner_steps, "_instai_auto", return_value=True):
            d = owner_steps.build()
        self.assertTrue(any(s["key"] == "instai_fresh" and s["state"] == "unknown" for s in d["steps"]))
