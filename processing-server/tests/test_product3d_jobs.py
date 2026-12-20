# -*- coding: utf-8 -*-
"""آزمون‌های سمتِ گرهٔ «مدل سه‌بعدی از عکس محصول» (processing/product3d_jobs.py) — بی‌شبکه، بی‌GPU و بی‌Blender.

ثبتِ انواعِ کار و heartbeat، کلیدِ امن، آمادگیِ موتورها، آزادسازیِ کارت (MANAGER ِ عامل یا Ollama ِ مستقیم)، ردِ کارِ ساخت پیش از
آمادگی/بی‌تأییدِ قلمرو، نگه‌داشتنِ حداکثر N مدل و پاک‌کردنِ داراییِ یک مدل.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: Product3DJobsTests
# وابسته به: product3d_jobs
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import product3d_jobs as P  # noqa: E402


class JobError(RuntimeError):
    """همان شکلِ agent.JobError (پیام + retryable)."""

    def __init__(self, message, retryable=True):
        """سازنده. ورودی: پیام، retryable."""
        super().__init__(message)
        self.retryable = retryable


class FakeManager:
    """جای MANAGER ِ عامل: فقط ثبت می‌کند کدام آزادسازی صدا زده شد."""

    def __init__(self):
        """سازنده: فهرستِ فراخوانی‌ها."""
        self.calls = []

    def stop_audio(self):
        """موتورِ صوتی را «می‌بندد»."""
        self.calls.append("stop_audio")

    def unload_ollama(self):
        """مدل‌های Ollama را «آزاد» می‌کند."""
        self.calls.append("unload_ollama")

    def free_comfy(self):
        """ComfyUI را «آزاد» می‌کند."""
        self.calls.append("free_comfy")

    def hand_over_vram(self, need, kind):
        """برنامه‌های همسایه + صبر برای حافظه. ورودی: need، kind."""
        self.calls.append("hand_over_vram:%s:%s" % (need, kind))

    def running(self, key):
        """آیا سرویس روشن است؟ (ساختگی: همیشه بله). ورودی: key."""
        return True

    def stop(self, key):
        """سرویس را «می‌بندد». ورودی: key. خروجی: True."""
        self.calls.append("stop:%s" % key)
        return True


def fake_agent(data, blender="", manager=None):
    """یک «ماژولِ عامل»ِ ساختگی با DATA، blender_path، JobError، Capabilities و (اختیاری) MANAGER. خروجی: SimpleNamespace."""
    class Capabilities:
        """جای Capabilities ِ عامل."""

        def probe(self):
            """heartbeat ِ پایه."""
            return {"agent": "9.9"}

    a = types.SimpleNamespace(DATA=data, blender_path=lambda: blender, JobError=JobError, Capabilities=Capabilities, log=lambda m: None)
    if manager is not None:
        a.MANAGER = manager
    return a


class Product3DJobsTests(unittest.TestCase):
    """گرهٔ ساختگی در پوشهٔ موقت."""

    def setUp(self):
        """پوشهٔ دادهٔ موقت."""
        self.data = tempfile.mkdtemp(prefix="p3d-node-")
        self.addCleanup(shutil.rmtree, self.data, True)

    def touch(self, *parts, size=0):
        """فایلی با اندازهٔ دلخواه (sparse) می‌سازد. ورودی: اجزای مسیر، size. خروجی: مسیر."""
        p = os.path.join(self.data, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            if size:
                fh.truncate(size)
        return p

    def make_triposr_ready(self):
        """همهٔ چیزهایی که TripoSR لازم دارد را (ساختگی) می‌گذارد."""
        self.touch("venvs", "product3d", "Scripts" if sys.platform.startswith("win") else "bin", "python.exe" if sys.platform.startswith("win") else "python")
        rel, size = P.ENGINE_FILES["triposr"]
        self.touch(*rel, size=size)
        self.touch("vendor", "triposr", "tsr", "system.py")
        self.touch("models", "product3d", "triposr", "config.local.yaml")

    def test_register_adds_the_four_kinds_and_the_heartbeat_keys(self):
        """register: چهار نوعِ کار و کلیدهای product3d در heartbeat (یک بار پیچیده می‌شود)."""
        a = fake_agent(self.data)
        handlers = {}
        self.assertTrue(P.register(a, handlers))
        self.assertEqual(sorted(handlers), sorted(P.KINDS))
        P.register(a, handlers)                                   # دوباره: probe دوباره پیچیده نمی‌شود
        caps = a.Capabilities().probe()
        self.assertEqual(caps["agent"], "9.9")
        self.assertTrue(caps["product3d"])
        self.assertFalse(caps["product3d_ready"]["build"])
        self.assertIn("نصبِ خودکارِ", caps["product3d_ready"]["detail"])

    def test_switch_off(self):
        """NM_PRODUCT3D=0 ⇒ هیچ نوعی ثبت نمی‌شود."""
        with mock.patch.dict(os.environ, {"NM_PRODUCT3D": "0"}):
            handlers = {}
            self.assertFalse(P.register(fake_agent(self.data), handlers))
            self.assertEqual(handlers, {})

    def test_safe_key(self):
        """کلیدِ دارایی فقط حرف/عدد/-/_ و حداکثر ۸۰ نویسه."""
        self.assertEqual(P.safe_key("s3-r12-AbCd_x"), "s3-r12-AbCd_x")
        for bad in ("", None, "../etc", "a/b", "a b", "x" * 81):
            self.assertEqual(P.safe_key(bad), "", bad)

    def test_engine_ready_and_caps_follow_the_files(self):
        """TripoSR آماده فقط با پایتونِ محیط + وزنِ درست‌اندازه + کدِ وصله‌شده؛ با Blender و IS-Net ⇒ build آماده."""
        self.assertFalse(P.engine_ready(self.data, "triposr"))
        self.make_triposr_ready()
        self.assertTrue(P.engine_ready(self.data, "triposr"))
        self.assertFalse(P.engine_ready(self.data, "hunyuan"))
        self.assertFalse(P.caps(fake_agent(self.data, blender="/x/blender"))["product3d_ready"]["build"])      # IS-Net هنوز نیست
        self.touch("models", "photo-matting", "isnet-general-use.onnx")
        ready = P.caps(fake_agent(self.data, blender="/x/blender"))["product3d_ready"]
        self.assertTrue(ready["build"])
        self.assertEqual(ready["engines"], {"triposr": True, "hunyuan": False})

    def test_free_vram_uses_the_agent_manager_like_up3d(self):
        """با MANAGER: صوت، Ollama، ComfyUI و سپس hand_over_vram (همسایه‌ها + صبر)؛ خطای یکی بقیه را نمی‌خواباند."""
        m = FakeManager()
        done = P.free_vram(fake_agent(self.data, manager=m))
        self.assertEqual(m.calls, ["stop_audio", "unload_ollama", "free_comfy", "hand_over_vram:comfyui:product3d.build"])
        self.assertEqual(done, ["stop_audio", "unload_ollama", "free_comfy", "peers"])
        m2 = FakeManager()
        m2.free_comfy = mock.Mock(side_effect=RuntimeError("comfy down"))
        self.assertNotIn("free_comfy", P.free_vram(fake_agent(self.data, manager=m2)))

    def test_idle_comfy_that_keeps_the_card_is_stopped(self):
        """ComfyUI پس از /free ۱۱ گیگ نگه داشت و صفش خالی است ⇒ بسته می‌شود؛ صفِ پر یا کارتِ آزاد ⇒ دست نمی‌خورد."""
        state = {"used": 11000}

        def stop(key):
            """بستنِ ساختگی: حافظه برمی‌گردد."""
            m.calls.append("stop:%s" % key)
            state["used"] = 900
            return True

        m = FakeManager()
        m.stop = stop
        a = fake_agent(self.data, manager=m)
        a.vram_mb = lambda: (state["used"], 12288)
        with mock.patch.object(P, "_comfy_idle", lambda agent: True), mock.patch.object(P.time, "sleep", lambda s: None):
            self.assertEqual(P.free_vram(a)[-1], "stop_comfy")
        self.assertIn("stop:comfyui", m.calls)
        state["used"] = 11000
        m2 = FakeManager()
        a2 = fake_agent(self.data, manager=m2)
        a2.vram_mb = lambda: (state["used"], 12288)
        with mock.patch.object(P, "_comfy_idle", lambda agent: False):
            self.assertNotIn("stop_comfy", P.free_vram(a2))        # ComfyUI کار دارد ⇒ صبر، نه بستن
        a2.vram_mb = lambda: (2000, 12288)
        with mock.patch.object(P, "_comfy_idle", lambda agent: True):
            self.assertNotIn("stop_comfy", P.free_vram(a2))        # جا هست ⇒ بستن لازم نیست
        self.assertNotIn("stop:comfyui", m2.calls)

    def test_free_vram_without_manager_unloads_ollama_directly(self):
        """بی‌MANAGER: /api/ps و keep_alive=0 برای هر مدل؛ Ollama ِ خاموش خطا نمی‌دهد."""
        seen = []

        class R:
            """پاسخِ ساختگیِ urlopen."""

            def __init__(self, body):
                """ورودی: بدنه."""
                self.body = body

            def read(self):
                """بدنه را برمی‌گرداند."""
                return self.body

            def __enter__(self):
                """با with."""
                return self

            def __exit__(self, *a):
                """پایانِ with."""
                return False

        def urlopen(req, timeout=0):
            """جای urllib.request.urlopen."""
            url = req if isinstance(req, str) else req.full_url
            seen.append(url)
            return R(json.dumps({"models": [{"name": "gemma3:12b"}]}).encode() if url.endswith("/api/ps") else b"{}")

        with mock.patch.object(P.urllib.request, "urlopen", urlopen), mock.patch.object(P.time, "sleep", lambda s: None):
            self.assertEqual(P.free_vram(fake_agent(self.data)), ["ollama:1"])
        self.assertTrue(seen[0].endswith("/api/ps") and seen[1].endswith("/api/generate"))
        with mock.patch.object(P.urllib.request, "urlopen", mock.Mock(side_effect=OSError("refused"))):
            self.assertEqual(P.free_vram(fake_agent(self.data)), ["ollama:0"])

    def test_build_is_refused_clearly_before_it_can_run(self):
        """کلیدِ نامعتبر و Hunyuan بی‌تأییدِ قلمرو ⇒ خطای قطعی؛ موتورِ نصب‌نشده ⇒ «DOWNLOADING» (تکرارپذیر، کار در صف می‌ماند)."""
        a = fake_agent(self.data, blender="/x/blender")
        job = types.SimpleNamespace(kind="product3d.build", payload={"key": "../x", "engine": "triposr", "photos": ["a.png"]})
        with self.assertRaises(JobError) as e:
            P.run_build(job, a)
        self.assertFalse(e.exception.retryable)
        job.payload = {"key": "k1", "engine": "hunyuan", "photos": ["a.png"]}
        with self.assertRaises(JobError) as e:
            P.run_build(job, a)
        self.assertIn("territory", str(e.exception))
        job.payload = {"key": "k1", "engine": "triposr", "photos": ["a.png"]}
        with self.assertRaises(JobError) as e:
            P.run_build(job, a)
        self.assertTrue(e.exception.retryable)
        self.assertTrue(str(e.exception).startswith("DOWNLOADING"))

    def test_trim_keeps_the_newest_and_the_protected_one(self):
        """بیش از keep مدل ⇒ قدیمی‌ترها پاک؛ protect حتی اگر قدیمی باشد می‌ماند."""
        root = P.assets_root(self.data)
        for i in range(5):
            d = os.path.join(root, "m%d" % i)
            os.makedirs(d)
            os.utime(d, (1000 + i, 1000 + i))
        self.assertEqual(P.trim_assets(self.data, keep=2, protect="m0"), 2)
        self.assertEqual(sorted(os.listdir(root)), ["m0", "m3", "m4"])

    def test_drop_removes_one_model(self):
        """product3d.drop پوشهٔ یک مدل را پاک و drop.json را می‌نویسد."""
        self.touch("assets", "product3d", "k9", "web.glb")
        out = tempfile.mkdtemp(prefix="p3d-out-")
        self.addCleanup(shutil.rmtree, out, True)
        job = types.SimpleNamespace(kind="product3d.drop", payload={"key": "k9"}, out=lambda n: os.path.join(out, n))
        meta = P.run_drop(job, fake_agent(self.data))
        self.assertTrue(meta["removed"])
        self.assertFalse(os.path.exists(os.path.join(P.assets_root(self.data), "k9")))
        with open(os.path.join(out, "drop.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["key"], "k9")


if __name__ == "__main__":
    unittest.main()
