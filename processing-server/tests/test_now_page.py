"""agent 2.42: the local «الان چه کاری انجام می‌شود» page — now_info (meanings, remote sessions, masking, diagnosis, allowed controls),
now_page (controls, job gate, collection with fake data, 127.0.0.1 + CSRF server, panel sync), node_helper (privileged controls with a
fake PowerShell, re-allow timers), autostart.ensure_now_shortcut and the agent hooks. No Windows, no network, no GPU needed.

    python tests/test_now_page.py
"""
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

PROC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROC)
os.environ.setdefault("NM_DATA", tempfile.mkdtemp(prefix="nm-test-data-"))   # never the real data folder
os.environ.setdefault("NM_DATA_POINTER", os.path.join(os.environ["NM_DATA"], "pointer.txt"))
os.environ.setdefault("NM_NO_MIGRATE", "1")

import autostart  # noqa: E402
import node_helper as NH  # noqa: E402
import now_info as NI  # noqa: E402
import now_page as NP  # noqa: E402

# ── داده‌های ساختگی (هیچ دادهٔ واقعیِ کسی نیست)
SNAP = {
    "procs": [
        {"pid": 10, "ppid": 1, "name": "ssh.exe", "cmd": '"C:\\WINDOWS\\System32\\OpenSSH\\ssh.exe" -N -T -p 22 -i C:\\NM\\link\\key_main '
                                                    '-o BatchMode=yes -R 22302:127.0.0.1:22 linkuser@203.0.113.9', "start": "2026-12-19T09:00:00"},
        {"pid": 20, "ppid": 1, "name": "sshd.exe", "cmd": "C:\\WINDOWS\\System32\\OpenSSH\\sshd.exe", "start": "2026-12-19T08:00:00"},
        {"pid": 21, "ppid": 20, "name": "sshd.exe", "cmd": '"C:\\WINDOWS\\System32\\OpenSSH\\sshd.exe" -R', "start": "2026-12-19T10:12:58"},
        {"pid": 22, "ppid": 21, "name": "sshd.exe", "cmd": '"C:\\WINDOWS\\System32\\OpenSSH\\sshd.exe" -z', "start": "2026-12-19T10:12:59"},
        {"pid": 23, "ppid": 22, "name": "powershell.exe", "cmd": "powershell -NoProfile -EncodedCommand AAAABBBBCCCC token=abcdef123", "start": "2026-12-19T10:13:00"},
        {"pid": 30, "ppid": 1, "name": "rustdesk.exe", "cmd": '"C:\\Program Files\\RustDesk\\RustDesk.exe" --cm', "start": "2026-12-19T10:00:00"},
        {"pid": 40, "ppid": 1, "name": "python.exe", "cmd": "python C:\\NM\\node\\agent.py", "start": "2026-12-19T07:00:00", "mem": 300},
        {"pid": 41, "ppid": 1, "name": "python.exe", "cmd": "python ComfyUI\\main.py --windows-standalone-build", "mem": 2000},
        {"pid": 42, "ppid": 1, "name": "game.exe", "cmd": "game.exe", "mem": 900},
        {"pid": 43, "ppid": 1, "name": "notepad.exe", "cmd": "notepad.exe"},
    ],
    "conns": [
        {"la": "127.0.0.1", "lp": 22, "ra": "127.0.0.1", "rp": 60061, "state": "Established", "pid": 20},
        {"la": "127.0.0.1", "lp": 60061, "ra": "127.0.0.1", "rp": 22, "state": "Established", "pid": 10},
        {"la": "192.168.1.6", "lp": 51000, "ra": "203.0.113.9", "rp": 22, "state": "Established", "pid": 10},
        {"la": "192.168.1.6", "lp": 3389, "ra": "198.51.100.7", "rp": 50123, "state": "Established", "pid": 900},
        {"la": "192.168.1.6", "lp": 52000, "ra": "198.51.100.20", "rp": 21117, "state": "Established", "pid": 30},
        {"la": "192.168.1.6", "lp": 53000, "ra": "203.0.113.50", "rp": 443, "state": "Established", "pid": 40},
    ],
    "ssh_events": [
        {"t": "2026-12-19T10:12:58", "kind": "accepted", "user": "Dragon", "ip": "127.0.0.1", "port": "60061", "fp": "SHA256:4yR3nJp2z7kzJ66HQpuQxogyCiZe"},
        {"t": "2026-12-19T10:10:00", "kind": "accepted", "user": "Dragon", "ip": "127.0.0.1", "port": "60010", "fp": "SHA256:OTHER"},
        {"t": "2026-12-19T10:11:00", "kind": "disconnected", "ip": "127.0.0.1", "port": "60010"},
        {"t": "2026-12-19T09:00:00", "kind": "failed", "user": "admin", "ip": "198.51.100.66", "port": "4444"},
    ],
    "keys": {"SHA256:4yR3nJp2z7kzJ66HQpuQxogyCiZe": "nm_gpu"},
    "tasks": [{"name": "NM-Server-Link", "state": "Disabled", "args": "link.ps1"}, {"name": "NM-Server-Link-Fallback", "state": "Running", "args": "link2.ps1"},
              {"name": "Other", "state": "Ready", "args": "x.ps1"}],
    "cpu": 12, "mem_total": 32 * 2 ** 30, "mem_free": 20 * 2 ** 30, "net_rx": 1000, "net_tx": 500, "console_user": "PC\\owner", "privileged": True,
}


class InfoTests(unittest.TestCase):
    """now_info: معنا، پوشاندنِ رازها، اتصال‌ها، تشخیص و فهرستِ مجاز."""

    def test_mask_hides_secrets(self):
        """توکن، رمزِ درونِ نشانی، کلیدِ خصوصی و رشتهٔ بلند پوشانده می‌شوند."""
        t = NI.mask("curl -H 'Authorization: Node SECRETTOKEN123' https://u:pw@site/x --token abc password=hunter2 " + "z" * 50)
        for bad in ("SECRETTOKEN123", "pw@", "hunter2", "z" * 50, "abc "):
            self.assertNotIn(bad, t)
        self.assertIn("***", t)
        self.assertEqual(NI.mask("-----BEGIN " + "OPENSSH PRIVATE KEY-----\nAAA\n-----END " + "OPENSSH PRIVATE KEY-----"), "[کلیدِ خصوصی پنهان شد]")

    def test_kind_fa_never_raw_english(self):
        """هر نوعِ کار — حتی ناشناخته — نامِ فارسی دارد."""
        for k in list(NI.KIND_FA) + ["weird.kind", "", "comfy.unknown", "x"]:
            self.assertRegex(NI.kind_fa(k), r"[\u0600-\u06FF]")

    def test_a_video_picture_is_called_video(self):
        """قابِ اولِ ویدیو «ویدیو» نامیده می‌شود، نه «عکس»؛ عکسِ واقعی همان عکس است."""
        def job(prefix, kind="KSampler"):
            return {"graph": {"1": {"class_type": kind, "inputs": {}}, "2": {"class_type": "SaveImage", "inputs": {"filename_prefix": prefix}}}}
        self.assertEqual(NI.job_fa("comfy.graph", job("upmarket/anchors/scene_1")), "ساختِ ویدیو: قابِ اولِ صحنهٔ ۱")
        self.assertEqual(NI.job_fa("comfy.graph", job("upmarket/scenes/plate_2")), "ساختِ ویدیو: قابِ اولِ صحنهٔ ۲")
        self.assertEqual(NI.job_fa("comfy.graph", job("upmarket/script_54/segment_3", "WanImageToVideo")), "ساختِ ویدیو: صحنهٔ ۳")
        self.assertEqual(NI.job_fa("comfy.graph", job("upmarket/images/product_57")), "ساختِ عکس")
        self.assertEqual(NI.job_fa("comfy.graph", {}), NI.kind_fa("comfy.graph"))
        self.assertEqual(NI.job_fa("voice.tts", None), "ساختِ گفتار")

    def test_eta(self):
        """ETA از شیبِ پیشرفت؛ کمتر از دو نمونه ⇒ None."""
        now = 1000.0
        self.assertIsNone(NI.eta_seconds([(990, 0.1)], now))
        self.assertAlmostEqual(NI.eta_seconds([(900, 0.1), (1000, 0.2)], now), 800, delta=1)

    def test_explain_process(self):
        """برنامه‌های شناخته‌شده معنا دارند؛ ناشناختهٔ بی‌GPU نیامده؛ ناشناختهٔ با GPU می‌آید."""
        rows = NI.classify_processes(SNAP["procs"], [{"pid": 42, "mem": 3000}], {41})
        titles = [r["title"] for r in rows]
        self.assertTrue(any("ComfyUI" in t for t in titles))
        self.assertTrue(any("برنامهٔ سرورِ پردازشِ NM" in t for t in titles))
        self.assertTrue(any("game.exe" in t for t in titles))
        self.assertFalse(any("notepad" in t for t in titles))
        self.assertTrue(next(r for r in rows if "ComfyUI" in r["title"])["by_node"])
        self.assertNotIn("abcdef123", json.dumps(rows, ensure_ascii=False))

    def test_remote_items(self):
        """تونلِ پیوند، نشستِ SSH (با کلید و فرمان و pid برای قطع)، RustDesk، Remote Desktop و جریانِ سایت."""
        items = {i["kind"]: i for i in NI.remote_items(SNAP, site_host="203.0.113.50")}
        self.assertIn("تونلِ پیوندِ NM", items["tunnel"]["title"])
        self.assertIn("۲۲۳۰۲", items["tunnel"]["meaning"])
        self.assertEqual(items["tunnel"]["key"], "key_main")
        ssh = [i for i in NI.remote_items(SNAP) if i["kind"] == "ssh"]
        self.assertEqual(len(ssh), 1, "the disconnected session and the failed login are not «now»")
        self.assertEqual(ssh[0]["pid"], 21)
        self.assertIn("nm_gpu", ssh[0]["key"])
        self.assertIn("تونل", ssh[0]["from"])
        self.assertNotIn("AAAABBBBCCCC", ssh[0]["command"])
        self.assertNotIn("abcdef123", ssh[0]["command"])
        self.assertTrue(items["rustdesk"]["can_disconnect"])
        self.assertIn("198.51.100.7", items["rdp"]["from"])
        self.assertIn("سرورِ سایت", items["stream"]["title"])
        rec = NI.recent_remote(SNAP)
        self.assertEqual(rec[0]["kind"], "accepted")
        self.assertTrue(any("ناموفق" in r["text"] for r in rec))

    def test_diagnose(self):
        """رمِ پر، دیسکِ کم، کارتِ داغ، مدلِ بی‌کار در VRAM و مکث‌ها گفته می‌شوند؛ وضعِ عادی ⇒ «نشانه‌ای نیست»."""
        st = {"node": {"paused": {"by": "x"}}, "jobs": {"running": [{"kind_fa": "ساختِ گفتار", "paused": True, "service": "voice"}], "waiting": []},
              "system": {"cpu": 97, "mem_total": 100, "mem_free": 5, "gpu": {"mem_total": 1000, "mem_used": 990, "temp": 88},
                         "disks": [{"drive": "C", "free": 2 ** 30, "total": 2 ** 40}], "line": {}},
              "models": {"ollama": {"loaded": [{"name": "qwen3:8b"}]}}, "downloads": [], "programs": [], "server": {}}
        texts = " ".join(d["text"] for d in NI.diagnose(st))
        for word in ("مکث", "پردازنده", "رم", "کارتِ گرافیک تقریباً پر", "داغ", "qwen3:8b", "دیسکِ C"):
            self.assertIn(word, texts)
        self.assertEqual(NI.diagnose({})[0]["level"], "ok")

    def test_check_action(self):
        """فقط کنترل‌های مجاز؛ سقفِ زمان؛ مکثِ تونل بی «می‌دانم» رد؛ شناسهٔ بد رد."""
        self.assertFalse(NI.check_action("rm -rf", {})[0])
        ok, a = NI.check_action("remote.block", {"minutes": 99999})
        self.assertTrue(ok)
        self.assertEqual(a["minutes"], 24 * 60)
        self.assertEqual(NI.check_action("remote.block", {})[1]["minutes"], 60)
        self.assertFalse(NI.check_action("link.pause", {"minutes": 30})[0])
        self.assertEqual(NI.check_action("link.pause", {"minutes": 999, "i_understand": True})[1]["minutes"], 240)
        self.assertEqual(NI.check_action("node.pause", {"minutes": 0})[1]["minutes"], 0)
        self.assertFalse(NI.check_action("job.cancel", {})[0])
        self.assertFalse(NI.check_action("job.cancel", {"uid": "x;rm"})[0])
        for k in NI.ACTIONS:
            self.assertRegex(NI.ACTIONS[k][0] + NI.ACTIONS[k][1], r"[\u0600-\u06FF]")

    def test_autopilot_rows(self):
        """کارهای خودگردان با عنوانِ فارسی؛ nm-node مکث‌شدنی نیست؛ غیرفعال ⇒ «ادامه»."""
        reg = {"jobs": [{"name": "nm-node"}, {"name": "acestep"}, {"name": "x", "enabled": False, "note": "something"}]}
        rows = {r["name"]: r for r in NI.autopilot_rows(reg, {"acestep": "running", "nm-node": "running"})["jobs"]}
        self.assertFalse(rows["nm-node"]["can_pause"])
        self.assertTrue(rows["acestep"]["can_pause"])
        self.assertTrue(rows["x"]["can_resume"])


class FakeJob:
    """کارِ ساختگی برای دروازه."""

    def __init__(self, uid="0123456789abcdef", kind="comfy.graph"):
        """سازنده."""
        self.uid, self.kind, self.payload, self.cancelled = uid, kind, {"title": "پست"}, False
        self.site = FakeSite()


class FakeSite:
    """سایتِ ساختگی: درخواست‌ها را نگه می‌دارد و پاسخِ از پیش گفته‌شده می‌دهد."""

    def __init__(self, answer=None):
        """سازنده."""
        self.calls, self.answer = [], answer or {"ok": True}

    def post(self, path, data=None, timeout=60):
        """ارسالِ ساختگی."""
        self.calls.append((path, data))
        return self.answer

    def get_json(self, path, timeout=30):
        """خواندنِ ساختگی."""
        self.calls.append((path, None))
        return {"running": [{"uid": "0123456789abcdef", "purpose_fa": "تصویرِ پستِ فروشگاه", "store": "فروشگاهِ نمونه"}],
                "waiting": [{"uid": "w1", "kind_label": "ساختِ گفتار", "status_text": "در صف — نوبتِ بعدی", "purpose_fa": "استودیوی صدا"}],
                "recent": []}


class ControlTests(unittest.TestCase):
    """now_page.Control: مکثِ کلی، دروازهٔ کار، دفترِ کنترل‌ها."""

    def setUp(self):
        """پوشهٔ دادهٔ موقت و ساعتِ ساختگی."""
        self.tmp = tempfile.mkdtemp()
        self.t = [1000.0]
        self.ctl = NP.Control(self.tmp, clock=lambda: self.t[0], sleep=self._sleep)

    def _sleep(self, s):
        """خوابِ ساختگی: ساعت جلو می‌رود."""
        self.t[0] += s

    def tearDown(self):
        """پاک‌سازی."""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_pause_expires(self):
        """مکثِ ۶۰ دقیقه‌ای پس از زمانش خودکار برداشته و ثبت می‌شود؛ ۰ = تا ادامهٔ دستی."""
        self.ctl.set_pause(60, "owner")
        self.assertTrue(self.ctl.paused())
        self.t[0] += 3601
        self.assertIsNone(self.ctl.paused())
        self.assertEqual(self.ctl.actions(1)[0]["action"], "node.resume")
        self.ctl.set_pause(0, "owner")
        self.t[0] += 10 ** 6
        self.assertTrue(self.ctl.paused())

    def test_the_reason_of_a_pause_is_kept_and_said(self):
        """دلیلِ مکث نگه داشته و در تشخیص گفته می‌شود (مالک ۱۴۰۵/۱۰/۰۷ پرسید «چرا تا ۱۰:۴۵ مکث شده؟» و صفحه جوابی نداشت)."""
        self.ctl.set_pause(50, "nm", requeue=False, why="آزمایشِ موتورِ صدای تازه")
        self.assertEqual(self.ctl.paused()["why"], "آزمایشِ موتورِ صدای تازه")
        said = NI.diagnose({"node": {"paused": self.ctl.paused()}})[0]
        self.assertEqual(said["level"], "warn")
        self.assertIn("آزمایشِ موتورِ صدای تازه", said["text"])
        self.ctl.set_pause(50, "owner")
        self.assertEqual(NI.diagnose({"node": {"paused": self.ctl.paused()}})[0]["level"], "bad")

    def test_gate_pause_cancel_requeue(self):
        """مکث تا پایانِ زمان صبر می‌کند و «زنده‌ام» می‌فرستد؛ لغو ⇒ cancelled؛ برگرداندن ⇒ Requeued."""
        job = FakeJob()
        self.ctl.job_started(job)
        self.ctl.on_progress(job, 0.3, "step")
        self.ctl.mark_job(job.uid[:8], pause_minutes=2)
        t0 = self.t[0]
        self.ctl.on_progress(job, 0.4, "step")
        self.assertGreaterEqual(self.t[0] - t0, 119)
        self.assertTrue(any("مکث" in (d or {}).get("message", "") for _p, d in job.site.calls))
        self.ctl.mark_job(job.uid, want="cancel")
        self.ctl.on_progress(job, 0.5)
        self.assertTrue(job.cancelled)
        job2 = FakeJob("fedcba9876543210")
        self.ctl.job_started(job2)
        self.ctl.mark_job(job2.uid, want="requeue")
        with self.assertRaises(NP.Requeued):
            self.ctl.on_progress(job2, 0.1)
        self.ctl.job_ended(job2, "requeued")
        self.assertEqual(self.ctl.recent[0]["outcome"], "requeued")

    def test_pause_requeues_running_and_new(self):
        """مکثِ کلی با requeue: کارهای در حال و کارِ تازه هر دو برمی‌گردند."""
        job = FakeJob()
        self.ctl.job_started(job)
        self.ctl.set_pause(0, "owner", requeue=True)
        with self.assertRaises(NP.Requeued):
            self.ctl.on_progress(job, 0.2)
        job2 = FakeJob("1111222233334444")
        self.ctl.job_started(job2)
        with self.assertRaises(NP.Requeued):
            self.ctl.gate(job2)


class FakeAgent:
    """عاملِ ساختگی با همان نام‌هایی که now_page می‌خواند."""
    VERSION = "2.42"
    CONFIG = {"name": "node-test", "site": "https://203.0.113.50"}
    MANAGER = None
    DOWNLOADS = None
    BOOTSTRAP = None
    SITE_FOR_NOW = None

    def __init__(self, data):
        """سازنده."""
        self.DATA = data

    def service_url(self, key):
        """سرویس‌ها در آزمون جایی گوش نمی‌دهند."""
        return "http://127.0.0.1:9"

    def log(self, msg):
        """لاگِ ساختگی."""

    def warn(self, msg):
        """هشدارِ ساختگی."""


class NowTests(unittest.TestCase):
    """now_page.Now: جمع‌آوری با دادهٔ ساختگی، کنترل‌ها، سرورِ محلی و همگام‌سازی با پنل."""

    def setUp(self):
        """عامل/کنترل/جمع‌آورِ ساختگی."""
        self.tmp = tempfile.mkdtemp()
        self.agent = FakeAgent(self.tmp)
        self.agent.SITE_FOR_NOW = FakeSite()
        self.ctl = NP.Control(self.tmp)
        self.now = NP.Now(self.agent, self.ctl, snap_provider=lambda: dict(SNAP))
        NP.NOW = self.now
        NP.A = self.agent

    def tearDown(self):
        """پاک‌سازی."""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_collect_shape_and_purpose(self):
        """وضعیتِ کامل JSON‌پذیر است؛ «برای چه» از سایت می‌آید؛ صفِ انتظار با دلیل؛ هیچ راز."""
        job = FakeJob()
        self.ctl.job_started(job)
        st = self.now.collect()
        raw = json.dumps(st, ensure_ascii=False, default=str)
        self.assertEqual(st["jobs"]["running"][0]["purpose"], "تصویرِ پستِ فروشگاه")
        self.assertEqual(st["jobs"]["waiting"][0]["status_text"], "در صف — نوبتِ بعدی")
        self.assertIn("tunnel", [i["kind"] for i in st["remote"]["items"]])
        self.assertTrue(st["diagnosis"])
        for secret in ("abcdef123", "AAAABBBBCCCC"):
            self.assertNotIn(secret, raw)

    def test_collect_with_no_server_and_no_snapshot(self):
        """سایت در دسترس نیست و فرایندی دیده نمی‌شود: صفحه باز هم ساخته می‌شود و دلیل را می‌گوید."""
        class Down(FakeSite):
            """سایتِ قطع."""

            def get_json(self, path, timeout=30):
                """قطع."""
                raise OSError("unreachable")
        self.agent.SITE_FOR_NOW = Down()
        self.now.snap_provider = lambda: {}
        self.now.net_ok = lambda: True
        st = self.now.collect()
        self.assertIn("سرورِ سایت جواب نمی‌دهد", st["server"]["err"])
        self.assertTrue(st["server"]["since"])
        self.assertEqual(st["jobs"]["running"], [])

    def test_lost_line_says_whose_fault_since_when_and_what_waits(self):
        """اینترنتِ قطع از سایتِ خاموش جدا گفته می‌شود، با ساعتِ شروع و تعدادِ کارِ منتظرِ ارسال؛ با وصل شدن پاک می‌شود."""
        calls = []

        class Line(FakeSite):
            """سایتی که راهش قطع و وصل می‌شود."""
            err = OSError("getaddrinfo failed")

            def get_json(self, path, timeout=30):
                """تا وقتی err هست قطع است."""
                calls.append(timeout)
                if self.err:
                    raise self.err
                return super().get_json(path, timeout)

        class Box:
            """صندوقِ خروجی با دو نتیجهٔ مانده."""

            def count(self):
                """دو."""
                return 2
        site = Line()
        self.agent.SITE_FOR_NOW, self.agent.OUTBOX = site, Box()
        self.agent.CONNECT = type("C", (), {"down_since": 1798532940.0})()      # ۱۱:۵۹ به وقتِ تهران
        self.now.net_ok = lambda: False
        st = self.now.collect()
        self.assertIn("اینترنتِ این کامپیوتر قطع است؛ از ساعتِ ۱۱:۵۹", st["server"]["err"])
        self.assertIn("۲ کارِ تمام‌شده همین‌جا مانده", st["server"]["err"])
        self.assertEqual([d["level"] for d in st["diagnosis"] if "اینترنتِ این کامپیوتر" in d["text"]], ["bad"])
        self.now.server["at"] = 0
        site.err = Exception("GET /x -> HTTP 503 busy")
        st = self.now.collect()
        self.assertIn("سایت جواب داد ولی با خطا (کدِ ۵۰۳)", st["server"]["err"])
        self.assertIsNone(st["server"]["since"])
        self.now.server["at"], site.err = 0, None
        st = self.now.collect()
        self.assertTrue(st["server"]["ok"])
        self.assertEqual((st["server"]["err"], st["server"]["since"], st["server"]["unsent"]), ("", None, 0))
        self.assertEqual(calls, [20, 5, 20])

    def test_perform_logs_who(self):
        """هر کنترل با «چه کسی» و «از کجا» ثبت می‌شود؛ کنترلِ ناشناخته رد و باز هم ثبت می‌شود."""
        ok, text = self.now.perform("node.pause", {"minutes": 60}, "owner (روی همین کامپیوتر)")
        self.assertTrue(ok, text)
        self.assertTrue(self.ctl.paused())
        ok, _ = self.now.perform("format.disk", {}, "x")
        self.assertFalse(ok)
        log = self.ctl.actions(5)
        self.assertEqual(log[0]["action"], "format.disk")
        self.assertEqual(log[1]["who"], "owner (روی همین کامپیوتر)")
        ok, text = self.now.perform("node.resume", {}, "owner")
        self.assertTrue(ok)
        self.assertIsNone(self.ctl.paused())

    def test_instai_is_seen_and_held(self):
        """کارگرِ InstAI کنارِ کارهای خودمان دیده می‌شود، جدا یا همراهِ کلِ سرور مکث می‌کند و با «ادامه» برمی‌گردد؛ نبودش هیچ چیزی را خراب نمی‌کند."""
        self.assertIsNone(self.now.collect()["instai"])
        self.assertFalse(self.now.perform("instai.pause", {}, "x")[0])
        told = []

        class Svc:
            """سرویسِ ساختگی."""
            folder = "/x"

            def remembered(self):
                """هیچ."""
                return ""

        class IJ:
            """ماژولِ ساختگیِ همسایگی."""
            get_service = staticmethod(lambda: Svc())
            worker_now = staticmethod(lambda f: {"alive": True, "state": "working", "online": True, "server": "https://site.test", "version": "0.40.0", "paused": None,
                                                 "task": {"title": "نوشتنِ متن", "text": "writing the text", "text_fa": "در حالِ نوشتن", "progress": 0.4, "started": 5.0},
                                                 "recent": [{"title": "ساختنِ صدا", "at": 4.0, "seconds": 61.0, "outcome": "done", "error": ""}]})
            hold_worker = staticmethod(lambda until, by, requeue=True: told.append(("hold", bool(until), by, requeue)) or True)
            release_worker = staticmethod(lambda: told.append(("release",)) or True)

        with mock.patch.object(NP, "_instai", lambda: IJ):
            st = self.now.collect()["instai"]
            self.assertEqual((st["task"]["title"], st["task"]["text"], st["recent"][0]["outcome"]), ("نوشتنِ متن", "در حالِ نوشتن", "done"))
            self.now.st, self.now.st_at = self.now.collect(), NP._now()
            sent = self.now.compact()["instai"]                      # همین ردیف به پنلِ سایت هم می‌رسد
            self.assertEqual((sent["alive"], sent["task"]["title"], sent["task"]["progress"], "recent" in sent), (True, "نوشتنِ متن", 0.4, False))
            self.assertTrue(self.now.perform("instai.pause", {"minutes": 60}, "owner")[0])
            self.assertTrue(self.now.perform("instai.resume", {}, "owner")[0])
            self.assertEqual(told, [("hold", True, "owner", True), ("release",)])
            del told[:]
            self.ctl.on_pause = NP._hold_instai
            self.ctl.set_pause(0, "owner")
            self.ctl.clear_pause("owner")
            self.assertEqual(told, [("hold", False, "owner", True), ("release",)])
        for name in ("instaiRow(s)", "btn('instai.pause'", "btn('instai.resume'"):
            with open(os.path.join(PROC, "now_page.html"), encoding="utf-8") as fh:
                self.assertIn(name, fh.read())

    def test_helper_actions_need_the_helper(self):
        """بی دستیارِ سیستمی، کنترل‌های راه‌دور با توضیحِ فارسی رد می‌شوند (نه خطای خام)."""
        ok, text = self.now.perform("remote.block", {}, "owner")
        self.assertFalse(ok)
        self.assertIn("دستیار", text)

    def test_helper_round_trip(self):
        """با دستیارِ زنده: درخواست در helper-in نوشته و جواب از helper-out خوانده می‌شود."""
        cdir = NH.control_dir(self.tmp)
        open(os.path.join(cdir, "helper-alive"), "w").write("1")
        calls = []

        def fake_helper():
            """دستیارِ ساختگی: یک دور."""
            for _ in range(50):
                files = os.listdir(os.path.join(cdir, "helper-in"))
                if files:
                    break
                time.sleep(0.05)
            calls.append(1)
            NH.serve(self.tmp, once=True, runner=lambda s, t=60: (0, "Running" if "RustDesk" in s else '{"procs":[]}'))
        th = threading.Thread(target=fake_helper)
        th.start()
        ok, text = self.now.perform("remote.block", {"minutes": 15}, "owner")
        th.join()
        self.assertTrue(ok, text)
        self.assertTrue(os.path.exists(os.path.join(cdir, "remote-block.json")))
        st = self.now.collect()
        self.assertTrue(st["remote"]["timers"]["remote_block"])

    def test_compact_is_small(self):
        """عکسِ فشردهٔ پنل حتی با دادهٔ زیاد زیرِ سقف می‌ماند."""
        for i in range(40):
            self.ctl.job_started(FakeJob("%016d" % i))
        self.now.collect()
        c = self.now.compact()
        self.assertLessEqual(len(json.dumps(c, ensure_ascii=False, default=str).encode("utf-8")), NP.PANEL_MAX_BYTES + 6000)
        self.assertTrue(c["running"])

    def test_panel_sync_runs_actions_and_reports(self):
        """همگام‌سازی: کنترلِ پنل اجرا و نتیجه دورِ بعد فرستاده می‌شود؛ «چه کسی» = کارمندِ پنل."""
        site = FakeSite({"actions": [{"id": "a1", "action": "node.pause", "args": {"minutes": 0}, "by": "staff1"}], "watch": True})
        self.now.sync(site, force=True)
        for _ in range(100):
            if self.now.panel["done"]:
                break
            time.sleep(0.02)
        self.assertTrue(self.ctl.paused())
        self.assertIn("staff1", self.ctl.actions(1)[0]["who"])
        site.answer = {"actions": [], "watch": False}
        self.now.sync(site, force=True)
        self.assertEqual(site.calls[-1][1]["done"][0]["id"], "a1")
        self.assertIn("snapshot", site.calls[-1][1])


class ServerTests(unittest.TestCase):
    """سرورِ HTTP ِ محلی: فقط 127.0.0.1، محافظِ Host/Origin، توکنِ CSRF."""

    @classmethod
    def setUpClass(cls):
        """یک سرور روی پورتِ آزاد."""
        cls.tmp = tempfile.mkdtemp()
        agent = FakeAgent(cls.tmp)
        agent.SITE_FOR_NOW = FakeSite()
        NP.NOW = NP.Now(agent, NP.Control(cls.tmp), snap_provider=lambda: dict(SNAP))
        cls.srv = NP.serve(port=0)
        cls.port = cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        """بستن."""
        cls.srv.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def req(self, method, path, body=None, headers=None):
        """درخواست به سرورِ محلی."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        h = {"Host": "127.0.0.1:%d" % self.port}
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def test_binds_loopback_only(self):
        """سرور فقط روی 127.0.0.1؛ درخواستِ نشانیِ دیگر رد می‌شود."""
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")
        with self.assertRaises(ValueError):
            NP.serve(port=0, host="0.0.0.0")

    def test_page_and_state(self):
        """صفحه با توکن و فارسی؛ /api/now JSON ِ معتبر."""
        code, html = self.req("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn(NP.NOW.csrf.encode(), html)
        self.assertIn("الان چه کاری".encode("utf-8"), html)
        code, data = self.req("GET", "/api/now")
        self.assertEqual(code, 200)
        self.assertIn("jobs", json.loads(data))

    def test_host_and_csrf_guards(self):
        """Host ِ بیگانه (DNS rebinding)، Origin ِ بیگانه و نبودِ CSRF رد می‌شوند؛ درستش ۲۰۰."""
        self.assertEqual(self.req("GET", "/api/now", headers={"Host": "evil.example:%d" % self.port})[0], 403)
        hdr = {"Content-Type": "application/json", "X-NM-CSRF": NP.NOW.csrf}
        self.assertEqual(self.req("POST", "/api/act", {"action": "diagnose"}, {"Content-Type": "application/json"})[0], 403)
        self.assertEqual(self.req("POST", "/api/act", {"action": "diagnose"}, dict(hdr, Origin="http://evil.example"))[0], 403)
        code, data = self.req("POST", "/api/act", {"action": "diagnose"}, dict(hdr, Origin="http://127.0.0.1:%d" % self.port))
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(data)["ok"])


class HelperTests(unittest.TestCase):
    """node_helper: کنترل‌های سیستمی با PowerShell ِ ساختگی و زمان‌سنج‌های بازکردنِ خودکار."""

    def setUp(self):
        """پوشهٔ موقت و ثبتِ اسکریپت‌ها."""
        self.tmp = tempfile.mkdtemp()
        self.cdir = NH.control_dir(self.tmp)
        self.scripts = []

    def run_ps(self, script, timeout=60):
        """PowerShell ِ ساختگی."""
        self.scripts.append(script)
        return 0, "Running" if "Get-Service" in script else ""

    def tearDown(self):
        """پاک‌سازی."""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_parse_events(self):
        """رخدادهای OpenSSH: پذیرش با کلید، قطع، ورودِ ناموفق."""
        ev = NH.parse_events([{"t": "1", "m": "sshd: Accepted publickey for Dragon from 127.0.0.1 port 60061 ssh2: ED25519 SHA256:abc"},
                              {"t": "2", "m": "sshd: Disconnected from 127.0.0.1 port 60061"},
                              {"t": "3", "m": "sshd: Failed password for invalid user root from 198.51.100.4 port 2222 ssh2"}])
        self.assertEqual([e["kind"] for e in ev], ["accepted", "disconnected", "failed"])
        self.assertEqual(ev[0]["fp"], "SHA256:abc")
        self.assertEqual(ev[2]["user"], "root")

    def test_block_then_timer_reallows(self):
        """بستن: قاعدهٔ دیوارِ آتش + RustDesk + کارِ پشتیبانِ بازکردن؛ پس از زمان، زمان‌سنج همه را باز می‌کند."""
        req = {"id": "r1", "action": "remote.block", "args": {"minutes": 15}, "who": "owner", "at": time.time()}
        res = NH.handle(req, self.cdir, self.tmp, lambda: dict(SNAP), self.run_ps)
        self.assertTrue(res["ok"], res)
        joined = "\n".join(self.scripts)
        self.assertIn("NM-Remote-Block", joined)
        self.assertIn("Stop-Service -Name RustDesk", joined)
        self.assertIn(NH.REALLOW_TASK, joined)
        self.assertIn("Stop-Process -Id 30", joined)            # the RustDesk session
        self.assertNotIn("Stop-Process -Id 21", joined)         # an SSH session through the link tunnel is left alone
        st = NH.read_json(os.path.join(self.cdir, "remote-block.json"))
        self.assertEqual(st["rustdesk_was"], "Running")
        self.scripts.clear()
        self.assertEqual(NH.enforce_timers(self.cdir, self.run_ps, now=time.time() + 10), [])
        done = NH.enforce_timers(self.cdir, self.run_ps, now=time.time() + 16 * 60)
        self.assertTrue(done)
        self.assertIn("delete rule", "\n".join(self.scripts))
        self.assertIn("Start-Service -Name RustDesk", "\n".join(self.scripts))
        self.assertFalse(os.path.exists(os.path.join(self.cdir, "remote-block.json")))

    def test_link_pause_restores_exactly(self):
        """مکثِ تونل: فقط کارهای روشن غیرفعال می‌شوند و همان‌ها برمی‌گردند؛ بی «می‌دانم» رد؛ درخواستِ کهنه رد."""
        bad = NH.handle({"id": "x", "action": "link.pause", "args": {"minutes": 30}, "at": time.time()}, self.cdir, self.tmp, lambda: SNAP, self.run_ps)
        self.assertFalse(bad["ok"])
        old = NH.handle({"id": "y", "action": "link.pause", "args": {"minutes": 30, "i_understand": True}, "at": time.time() - 999},
                        self.cdir, self.tmp, lambda: SNAP, self.run_ps)
        self.assertFalse(old["ok"])
        res = NH.handle({"id": "z", "action": "link.pause", "args": {"minutes": 30, "i_understand": True}, "at": time.time()},
                        self.cdir, self.tmp, lambda: dict(SNAP), self.run_ps)
        self.assertTrue(res["ok"], res)
        st = NH.read_json(os.path.join(self.cdir, "link-pause.json"))
        self.assertEqual(st["tasks"], ["NM-Server-Link-Fallback"])
        self.assertIn("Stop-Process -Id 10", "\n".join(self.scripts))
        self.scripts.clear()
        NH.enforce_timers(self.cdir, self.run_ps, now=time.time() + 31 * 60)
        joined = "\n".join(self.scripts)
        self.assertIn("Enable-ScheduledTask -TaskName 'NM-Server-Link-Fallback'", joined)
        self.assertNotIn("TaskName 'NM-Server-Link'", joined)

    def test_disconnect_only_known_sessions(self):
        """قطع فقط برای نشستِ شناخته با pid؛ شناسهٔ ناموجود رد."""
        ok, _ = NH.do_disconnect("ssh:127.0.0.1:60061", SNAP, self.run_ps)
        self.assertTrue(ok)
        self.assertIn("Stop-Process -Id 21", self.scripts[-1])
        self.assertFalse(NH.do_disconnect("ssh:9.9.9.9:1", SNAP, self.run_ps)[0])
        self.assertFalse(NH.do_disconnect("stream:203.0.113.50:x", SNAP, self.run_ps)[0])

    def test_autopilot_toggle(self):
        """مکثِ کارِ خودگردان: enabled=false در jobs.json + بستنِ همان کار؛ ادامه ⇒ برداشتنِ enabled؛ nm-node رد."""
        ap = os.path.join(self.tmp, "ap")
        os.makedirs(ap)
        NH.write_json(os.path.join(ap, "jobs.json"), {"jobs": [{"name": "acestep", "running_match": "acestep-install"}, {"name": "nm-node"}]})
        ok, _ = NH.do_autopilot("acestep", False, self.run_ps, ap)
        self.assertTrue(ok)
        reg = NH.read_json(os.path.join(ap, "jobs.json"))
        self.assertIs(reg["jobs"][0]["enabled"], False)
        self.assertIn("acestep-install", self.scripts[-1])
        NH.do_autopilot("acestep", True, self.run_ps, ap)
        self.assertNotIn("enabled", NH.read_json(os.path.join(ap, "jobs.json"))["jobs"][0])
        self.assertFalse(NH.do_autopilot("nm-node", False, self.run_ps, ap)[0])

    def test_collect_parses_powershell(self):
        """خروجیِ PowerShell (یک شیء به‌جای آرایه، رخدادها) درست خوانده می‌شود."""
        out = json.dumps({"procs": {"pid": 1, "name": "a"}, "conns": None, "events": [{"t": "1", "m": "Accepted publickey for u from 1.2.3.4 port 5 ssh2: RSA SHA256:q"}],
                          "cpu": 5, "memfree": 1024, "memtotal": 2048, "net": [{"r": 10, "s": 5}], "console_user": "PC\\u"})
        s = NH.collect(True, runner=lambda script, t=60: (0, "noise " + out))
        self.assertEqual(s["procs"][0]["pid"], 1)
        self.assertEqual(s["conns"], [])
        self.assertEqual(s["ssh_events"][0]["ip"], "1.2.3.4")
        self.assertEqual(s["mem_total"], 2048 * 1024)


class ShortcutTests(unittest.TestCase):
    """autostart.ensure_now_shortcut: میان‌برِ .url روی دسکتاپ و منوی شروع، یک بار در هر نسخه."""

    def test_makes_once_per_version(self):
        """ساختن، تکرار نکردن، و نساختنِ تکراری وقتی روی دسکتاپِ همگانی هست."""
        tmp = tempfile.mkdtemp()
        try:
            env = {"USERPROFILE": os.path.join(tmp, "u"), "APPDATA": os.path.join(tmp, "app"), "PUBLIC": os.path.join(tmp, "pub")}
            r = autostart.ensure_now_shortcut(os.path.join(tmp, "data"), 8799, "2.42", env=env, plat_windows=True)
            self.assertEqual(r["state"], "made")
            self.assertEqual(len(r["paths"]), 2)
            body = open(r["paths"][0], encoding="utf-8").read()
            self.assertIn("URL=http://127.0.0.1:8799/", body)
            self.assertTrue(r["paths"][0].endswith("الان چه کاری انجام می‌شود.url"))
            self.assertEqual(autostart.ensure_now_shortcut(os.path.join(tmp, "data"), 8799, "2.42", env=env, plat_windows=True)["state"], "unchanged")
            os.makedirs(os.path.join(tmp, "pub", "Desktop"))
            open(os.path.join(tmp, "pub", "Desktop", autostart.NOW_TITLE + ".url"), "w").write("x")
            r = autostart.ensure_now_shortcut(os.path.join(tmp, "data2"), 8799, "2.43", env=env, plat_windows=True)
            self.assertEqual(len(r["paths"]), 1)                 # only the Start menu
            self.assertEqual(autostart.ensure_now_shortcut(tmp, 8799, "x", env=dict(env, NM_NOW_SHORTCUT="0"), plat_windows=True)["state"], "disabled")
            self.assertEqual(autostart.ensure_now_shortcut(tmp, 8799, "x", env=env, plat_windows=False)["state"], "unsupported")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class AgentHookTests(unittest.TestCase):
    """قلاب‌های agent.py: نسخه، دروازهٔ Job.progress، مکثِ دانلود، توانمندی‌ها و «مکثِ کلی ⇒ کار برنداشتن»."""

    @classmethod
    def setUpClass(cls):
        """agent را با پوشهٔ دادهٔ موقت بار می‌کند."""
        import agent
        cls.agent = agent

    def setUp(self):
        """کنترل و جمع‌آورِ تازه روی پوشهٔ موقت."""
        self.tmp = tempfile.mkdtemp()
        self.ctl = NP.Control(self.tmp)
        NP.NOW = NP.Now(self.agent, self.ctl, snap_provider=lambda: {})

    def tearDown(self):
        """پاک‌سازی."""
        NP.NOW = None
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_version_and_code_files(self):
        """نسخهٔ ۲٫۴۲ و فایل‌های تازه در فهرستِ کد (به‌روزرسانی ⇒ راه‌اندازیِ دوباره)."""
        self.assertGreaterEqual(tuple(int(x) for x in self.agent.VERSION.split(".")), (2, 42))
        for f in ("now_page.py", "now_info.py", "now_page.html"):
            self.assertIn(f, self.agent.CODE_FILES)
        self.assertIs(self.agent.Requeued, NP.Requeued)

    def test_job_progress_goes_through_the_gate(self):
        """Job.progress ⇒ تاریخچه برای ETA؛ «برگرداندن» ⇒ Requeued."""
        site = FakeSite()
        job = self.agent.Job(site, {"uid": "abcdef0123456789", "kind": "comfy.graph", "payload": {}})
        self.ctl.job_started(job)
        job.progress(0.5, "half")
        self.assertEqual(self.ctl.jobs[job.uid]["fraction"], 0.5)
        self.ctl.mark_job(job.uid, want="requeue")
        with self.assertRaises(self.agent.Requeued):
            job.progress(0.6)

    def test_paused_flag_and_caps(self):
        """مکثِ کلی در _now_paused و در توانمندی‌های heartbeat دیده می‌شود."""
        self.assertFalse(self.agent._now_paused())
        self.ctl.set_pause(30, "owner")
        self.assertTrue(self.agent._now_paused())
        caps = self.agent.Capabilities("n", 1).probe()
        self.assertIn("paused", caps)
        self.assertIn("now_page", caps)

    def test_download_hold(self):
        """مکثِ دانلود: start چیزی شروع نمی‌کند و «منتظر» می‌ماند؛ release برمی‌دارد."""
        dm = self.agent.DownloadManager()
        dm.hold("test")
        with mock.patch.object(dm, "available", return_value=True), mock.patch.object(self.agent.subprocess, "Popen") as po:
            self.assertEqual(dm.start(["x"], "t"), "waiting")
            po.assert_not_called()
        self.assertTrue(dm.waiting())
        with mock.patch.object(dm, "_resume") as rs:
            dm.release()
            rs.assert_called_once()
        self.assertEqual(dm.held, "")

    def test_requeue_falls_back_on_old_site(self):
        """سایتِ قدیمی (۴۰۴) ⇒ پایانِ ناموفقِ تکرارپذیر تا کار گم نشود."""
        class OldSite(FakeSite):
            """سایتی که مسیرِ تازه را ندارد."""

            def post(self, path, data=None, timeout=60):
                """۴۰۴ برای requeue."""
                if path.endswith("/requeue/"):
                    raise self_agent.SiteError("POST %s -> HTTP 404 nope" % path)
                return super().post(path, data, timeout)
        self_agent = self.agent
        job = self.agent.Job(OldSite(), {"uid": "abcdef0123456789", "kind": "echo", "payload": {}})
        with mock.patch.object(self.agent, "finish_result") as fr:
            self.agent._now_requeue(job.site, job)
            fr.assert_called_once()
            self.assertEqual(fr.call_args[0][3], {"retryable": True})


if __name__ == "__main__":
    unittest.main(verbosity=1)
