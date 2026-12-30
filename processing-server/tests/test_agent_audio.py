"""agent.py 1.7 GPU audio engines, without a GPU: the real worker scripts run in --fake mode (a test tone instead of
a voice), ACE-Step's API is faked here, the site is faked as in test_agent_voice.py.

    python tests\\test_agent_audio.py
"""
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import wave
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

PROC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROC)
os.environ.setdefault("NM_DATA", tempfile.mkdtemp(prefix="nm-test-data-"))   # never the real data folder
os.environ.setdefault("NM_DATA_POINTER", os.path.join(os.environ["NM_DATA"], "pointer.txt"))
os.environ.setdefault("NM_NO_MIGRATE", "1")
import agent  # noqa: E402


def wav(seconds=1.0, rate=22050):
    """تابعِ کمکیِ آزمون: تابعِ «wav»"""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x01\x00" * int(seconds * rate))
    return buf.getvalue()


def free_port():
    """تابعِ کمکیِ آزمون: تابعِ «free port»"""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Ace:
    """کلاسِ «Ace»"""
    tasks = {}
    fail = False
    calls = []


class AceHandler(BaseHTTPRequestHandler):
    """کلاسِ «AceHandler»

    متدها: log_message, _send, wrap, do_GET, do_POST.
    """
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        """تابعِ کمکیِ آزمون: لاگِ «message»"""
        pass

    def _send(self, code, obj, ctype="application/json"):
        """تابعِ کمکیِ آزمون: ارسال (متدِ «send»)"""
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def wrap(self, data):
        """تابعِ کمکیِ آزمون: پوشاندن (متدِ «wrap»)"""
        return {"data": data, "code": 200, "error": None, "timestamp": 1, "extra": None}

    def do_GET(self):
        """تابعِ کمکیِ آزمون: انجامِ «get»"""
        if self.path == "/health":
            return self._send(200, self.wrap({"status": "ok", "service": "ACE-Step API"}))
        if self.path.startswith("/v1/audio"):
            return self._send(200, wav(2.0, 48000), "audio/wav")
        self._send(404, {"error": "?"})

    def do_POST(self):
        """تابعِ کمکیِ آزمون: انجامِ «post»"""
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n).decode() or "{}")
        Ace.calls.append((self.path, body))
        if self.path == "/release_task":
            Ace.tasks["t1"] = 0
            return self._send(200, self.wrap({"task_id": "t1", "status": "queued"}))
        if self.path == "/query_result":
            Ace.tasks["t1"] += 1
            if Ace.fail:
                return self._send(200, self.wrap([{"task_id": "t1", "status": 2, "result": "boom"}]))
            if Ace.tasks["t1"] < 2:
                return self._send(200, self.wrap([{"task_id": "t1", "status": 0, "result": ""}]))
            res = json.dumps([{"file": "/v1/audio?path=%2Ftmp%2Fa.wav", "status": 1,
                               "metas": {"bpm": 96, "duration": body and 30}}])
            return self._send(200, self.wrap([{"task_id": "t1", "status": 1, "result": res}]))
        self._send(404, {"error": "?"})


class FakeSite:
    """کلاسِ «FakeSite»

    متدها: post, download, upload.
    """
    def __init__(self, payload=None, inputs=None):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.payload, self.inputs = payload or {}, inputs or {}
        self.posts, self.uploads = [], []

    def post(self, path, data=None, timeout=60):
        """تابعِ کمکیِ آزمون: ارسال (متدِ «post»)"""
        self.posts.append((path, data))
        return {"cancel": False}

    def download(self, path, dest, timeout=600, attempts=5, extra=None):
        """تابعِ کمکیِ آزمون: دانلود (متدِ «download»)"""
        with zipfile.ZipFile(dest, "w") as z:
            z.writestr("payload.json", json.dumps({"payload": self.payload, "timeout_s": 600}))
            for name, data in self.inputs.items():
                z.writestr("inputs/" + name, data)

    def upload(self, path, files, timeout=1800, attempts=4):
        """تابعِ کمکیِ آزمون: آپلود (متدِ «upload»)"""
        self.uploads.append(sorted(files))
        return {"ok": True}


class Proc:
    """کلاسِ «Proc»

    متدها: poll.
    """
    def __init__(self, alive=True):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.alive = alive
        self.pid = 4242

    def poll(self):
        """تابعِ کمکیِ آزمون: پایشِ دوره‌ای (متدِ «poll»)"""
        return None if self.alive else 0


class AgentAudioTests(unittest.TestCase):
    """مجموعه آزمون‌های «AgentAudioTests» (15 تست)"""
    @classmethod
    def setUpClass(cls):
        """آماده‌سازیِ یک‌بارهٔ کلاسِ آزمون"""
        cls.tmp = tempfile.mkdtemp(prefix="nm-agent-audio-")
        cls.ports = {"moss": free_port(), "sfx": free_port()}
        cls.workers = []
        env = dict(os.environ, NM_FAKE_LOAD_S="0.5", PYTHONIOENCODING="utf-8")
        for key, script in (("moss", "moss_tts_server.py"), ("sfx", "moss_sfx_server.py")):
            log = open(os.path.join(cls.tmp, "%s.log" % key), "w")
            cls.workers.append(subprocess.Popen(
                [sys.executable, os.path.join(PROC, "audio", script), "--fake", "--port", str(cls.ports[key]),
                 "--parent-pid", str(os.getpid())], stdout=log, stderr=subprocess.STDOUT, env=env))
        cls.ace = ThreadingHTTPServer(("127.0.0.1", 0), AceHandler)
        threading.Thread(target=cls.ace.serve_forever, daemon=True).start()
        os.environ["NM_MOSS_URL"] = "http://127.0.0.1:%d" % cls.ports["moss"]
        os.environ["NM_SFX_URL"] = "http://127.0.0.1:%d" % cls.ports["sfx"]
        os.environ["NM_MUSIC_URL"] = "http://127.0.0.1:%d" % cls.ace.server_address[1]
        for key in cls.ports:
            deadline = time.time() + 20
            while time.time() < deadline and not agent.listening(agent.service_url(key), 0.5):
                time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        """پاک‌سازیِ یک‌بارهٔ کلاسِ آزمون"""
        for p in cls.workers:
            p.kill()
            p.wait()
        cls.ace.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        """آماده‌سازیِ دادهٔ آزمون پیش از هر تست"""
        self.home = tempfile.mkdtemp(prefix="nm-home-", dir=self.tmp)
        voices = os.path.join(self.home, "tools", "PersianAiKit", "Voice", "voice", "voices")
        os.makedirs(voices)
        with open(os.path.join(voices, "voices.json"), "w", encoding="utf-8") as fh:
            json.dump([{"id": "mana", "file": "mana-cc0.wav", "gender": "زن"},
                       {"id": "arash", "file": "piper-ganji.wav", "gender": "مرد"}], fh)
        open(os.path.join(voices, "mana-cc0.wav"), "wb").write(wav(3))
        open(os.path.join(voices, "piper-ganji.wav"), "wb").write(wav(3))
        for name, value in {"HERE": self.home, "DATA": self.home, "WORK": os.path.join(self.home, "work"),
                            "LOGS": os.path.join(self.home, "logs"),
                            "VOICE_ROOT": os.path.join(self.home, "tools", "PersianAiKit", "Voice")}.items():
            p = mock.patch.object(agent, name, value)
            p.start()
            self.addCleanup(p.stop)
        agent.CONFIG = {"name": "TEST-NODE"}
        agent.AUDIO_USE.clear()
        agent.AUDIO_BUSY.clear()
        Ace.tasks, Ace.fail, Ace.calls = {}, False, []
        p = mock.patch.object(agent, "MANAGER", None)
        p.start()
        self.addCleanup(p.stop)

    def install(self, *keys):
        """تابعِ کمکیِ آزمون: نصب (متدِ «install»)"""
        for key in keys:
            eng = agent.AUDIO_ENGINES[key]
            for f in eng["files"]:
                path = os.path.join(self.home, *f.split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").close()
            py = agent.audio_venv_python(key)
            os.makedirs(os.path.dirname(py), exist_ok=True)
            open(py, "wb").close()
            open(os.path.join(os.path.dirname(os.path.dirname(py)), ".nm-pip-venv-%s.json" % eng["venv"]), "w").write("{}")

    def job(self, kind, payload, inputs=None):
        """تابعِ کمکیِ آزمون: تابعِ «job»"""
        site = FakeSite(payload, inputs)
        j = agent.Job(site, {"uid": "a%08x" % id(site), "kind": kind, "payload": payload})
        j.fetch()
        return j, site

    def test_a_file_this_computer_has_is_not_sent_to_it_again(self):
        """آزمون: گره می‌گوید کدام فایل‌ها را دارد، سایت آن‌ها را در بسته نمی‌گذارد و از انبارِ خودِ گره می‌آیند؛ گم شده بود ⇒ بستهٔ کامل."""
        import outbox

        box = outbox.Outbox(os.path.join(self.home, "outbox"), agent)
        photo, asked = os.urandom(300_000), []
        src = os.path.join(self.home, "photo.bin")
        with open(src, "wb") as fh:
            fh.write(photo)
        sha = outbox.packing.digest(src)

        class Knows(FakeSite):
            """سایتی که سرآیندِ «این‌ها را دارم» را می‌فهمد."""
            def download(self, path, dest, timeout=600, attempts=5, extra=None):
                """تابعِ کمکیِ آزمون: بستهٔ کامل یا بستهٔ بی آن فایل"""
                asked.append((extra or {}).get("X-NM-Known"))
                lean = sha[:12] in (asked[-1] or "")
                with zipfile.ZipFile(dest, "w") as z:
                    z.writestr("payload.json", json.dumps(dict({"payload": {"n": 1}}, **({"here": {"image.png": sha}} if lean else {}))))
                    if not lean:
                        z.writestr("inputs/image.png", photo)

        def run():
            """یک کار. خروجی: بایت‌های عکسِ ورودی."""
            j = agent.Job(Knows({}, None), {"uid": "k%d" % len(asked), "kind": "x", "payload": {}})
            j.fetch()
            with open(os.path.join(j.inputs, "image.png"), "rb") as fh:
                return fh.read(), j.payload
        with mock.patch.object(agent, "OUTBOX", box):
            self.assertEqual(run(), (photo, {"n": 1}))                    # the first time it travels and is kept
            self.assertEqual(run(), (photo, {"n": 1}))
            self.assertEqual(asked, [None, sha[:12]])
            with mock.patch.object(box.known, "take", lambda sha, dest: False):
                self.assertEqual(run(), (photo, {"n": 1}))
            self.assertEqual(asked[2:], [sha[:12], None])

    def manager(self, running=()):
        """تابعِ کمکیِ آزمون: تابعِ «manager»"""
        with mock.patch.object(agent, "find_comfy_start", lambda: None):
            m = agent.ServiceManager()
        calls = []
        state = set(running)
        m.running = lambda key: key in state
        m.start = lambda key, wait=True, tick=None, **kw: (calls.append(("start", key)), state.add(key), True)[-1]
        m.stop = lambda key: (calls.append(("stop", key)), state.discard(key), True)[-1]
        m.unload_ollama = lambda: calls.append(("unload_ollama",)) or True
        m.free_comfy = lambda: calls.append(("free_comfy",)) or True
        return m, calls

    # ------------------------------------------------------------ install state, routing
    def test_engine_for_kind(self):
        """آزمون: «engine for kind»"""
        self.assertEqual(agent.audio_engine_for("voice.sfx"), "sfx")
        self.assertEqual(agent.audio_engine_for("voice.music"), "music")
        self.assertEqual(agent.audio_engine_for("voice.tts", {"engine": "moss-fa"}), "moss")
        self.assertEqual(agent.audio_engine_for("voice.clone", {"engine": "moss-fa"}), "moss")
        self.assertEqual(agent.audio_engine_for("voice.pron_eval", {"engine": "moss"}), "moss")      # 2.58: its engine was never started
        self.assertIsNone(agent.audio_engine_for("voice.pron_eval", {"engine": "piper"}))
        self.assertIsNone(agent.audio_engine_for("voice.tts", {"engine": "pocket"}))
        self.assertIsNone(agent.audio_engine_for("comfy.graph"))

    def test_an_engine_nobody_started_is_reported_within_minutes(self):
        """agent 2.58: a dead port is told after 3 minutes; an engine that answers «loading» is still waited for."""
        clock = [1000.0]

        def sleep(s):
            """The fake clock moves instead of waiting."""
            clock[0] += s

        with mock.patch.object(agent.time, "time", lambda: clock[0]), mock.patch.object(agent.time, "sleep", sleep), \
                mock.patch.object(agent, "_job_tick", lambda job, p: (lambda text: None)):
            with mock.patch.object(agent, "http", side_effect=OSError("refused")), self.assertRaises(agent.JobError) as e:
                agent.audio_ready("moss", None)
            self.assertIn("SERVICE_DOWN", str(e.exception))
            self.assertLess(clock[0], 1000 + 240)
            answers = [{"status": "loading"}] * 100 + [{"status": "ready"}]
            with mock.patch.object(agent, "http", side_effect=lambda *a, **k: answers.pop(0)):
                self.assertTrue(agent.audio_ready("moss", None))

    def test_missing_models_say_run_download_models(self):
        """آزمون: «missing models say run download models» — از عاملِ ۲٫۴۳: NodeNotReady (تکرارپذیر، بی‌شمارشِ تلاش) و دانلودِ
        «کارِ خودِ گره» به‌جای دانلود داخلِ کار؛ متنِ راهنمای Download-Models.bat همچنان در پیام است."""
        self.assertFalse(agent.audio_installed("moss"))
        m, calls = self.manager()
        with mock.patch.object(agent.DOWNLOADS, "start", return_value="waiting") as start, \
                self.assertRaises(agent.NodeNotReady) as ctx:
            m.prepare_audio("moss", True)
        msg = str(ctx.exception)
        self.assertTrue(ctx.exception.retryable)
        start.assert_called_once()
        self.assertIn("MODELS_MISSING", msg)
        self.assertIn("Download-Models.bat --only moss-tts", msg)
        self.assertIn("نصب نیست", msg)
        self.assertEqual(calls, [], "nothing is started or freed for a job that cannot run")
        self.install("moss")
        self.assertTrue(agent.audio_installed("moss"))
        self.assertTrue(m.startable("moss"))
        self.assertFalse(m.startable("sfx"))

    def test_switching_frees_the_gpu(self):
        """آزمون: «switching frees the gpu»"""
        self.install("moss", "sfx")
        m, calls = self.manager(running={"sfx"})
        m.prepare_audio("moss", True)
        self.assertEqual(calls, [("unload_ollama",), ("free_comfy",), ("stop", "sfx"), ("start", "moss")])
        calls.clear()
        m.prepare_audio("moss", True)
        self.assertEqual(calls, [], "an engine already running is reused")

    def test_without_auto_switch_the_vram_decides(self):
        """آزمون: «without auto switch the vram decides»"""
        self.install("sfx")
        m, calls = self.manager()
        with mock.patch.object(agent, "vram_mb", lambda: (11000, 12288)):
            with self.assertRaises(agent.JobError) as ctx:
                m.prepare_audio("sfx", False)
        self.assertIn("auto-switch", str(ctx.exception))
        with mock.patch.object(agent, "vram_mb", lambda: (500, 12288)):
            m.prepare_audio("sfx", False)
        self.assertEqual(calls, [("start", "sfx")], "auto-switch off: nothing else is unloaded")

    def test_video_and_text_jobs_stop_the_audio_engines(self):
        """آزمون: «video and text jobs stop the audio engines»"""
        self.install("moss")
        with mock.patch.object(agent, "find_comfy_start", lambda: None):
            m = agent.ServiceManager()
        stopped = []
        m.procs["moss"] = Proc()
        m.stop = lambda key: stopped.append(key) or True
        m.unload_ollama = lambda: True
        m.free_comfy = lambda: True
        m.running = lambda key: True
        m.prepare_for("comfy.graph", True)
        self.assertEqual(stopped, ["moss"])
        agent.AUDIO_BUSY["moss"] = 1
        stopped.clear()
        m.prepare_for("ollama.generate", True)
        self.assertEqual(stopped, [], "an engine in the middle of a job is not stopped")

    def test_idle_engines_are_reaped(self):
        """آزمون: «idle engines are reaped»"""
        with mock.patch.object(agent, "find_comfy_start", lambda: None):
            m = agent.ServiceManager()
        stopped = []
        m.stop = lambda key: stopped.append(key) or True
        m.procs["sfx"] = Proc()
        agent.AUDIO_USE["sfx"] = time.time()
        m.reap_audio(60)
        self.assertEqual(stopped, [])
        agent.AUDIO_USE["sfx"] = time.time() - 120
        m.reap_audio(60)
        self.assertEqual(stopped, ["sfx"])

    def test_brandchar_starts_comfyui(self):
        """ساختِ شخصیتِ برند از ComfyUI استفاده می‌کند، پس مثلِ comfy.graph باید پیش از کار روشنش کند."""
        for kind in ("comfy.graph", "brandchar.render"):
            m = agent.ServiceManager.__new__(agent.ServiceManager)
            started = []
            m.running = lambda key: False
            m.start = lambda key, **kw: started.append(key) or True
            m.stop_audio = lambda *a: None
            m.hand_over_vram = lambda *a: None
            m.prepare_for(kind, True)
            self.assertEqual(started, ["comfyui"], kind)

    def test_idle_comfyui_gives_its_memory_back_once(self):
        """بعد از بی‌کاری فقط یک بار /free زده می‌شود؛ وسطِ کار یا وقتی اصلاً استفاده نشده هرگز."""
        m = agent.ServiceManager.__new__(agent.ServiceManager)
        freed = []
        m.running = lambda key: True
        m.free_comfy = lambda: freed.append(1) or True
        old = dict(agent.COMFY_USE)
        try:
            agent.COMFY_USE.update(last=None, busy=0)
            self.assertFalse(m.reap_comfy(600))
            seen = []
            run = agent._comfy_in_use(lambda g, j: seen.append(agent.COMFY_USE["busy"]) or "ok")
            self.assertEqual(run({}, None), "ok")
            self.assertEqual((seen, agent.COMFY_USE["busy"]), ([1], 0))
            self.assertFalse(m.reap_comfy(600), "just used")
            agent.COMFY_USE["last"] -= 700
            agent.COMFY_USE["busy"] = 1
            self.assertFalse(m.reap_comfy(600), "a job runs")
            agent.COMFY_USE["busy"] = 0
            self.assertTrue(m.reap_comfy(600))
            self.assertFalse(m.reap_comfy(600), "only once")
            self.assertEqual(freed, [1])
        finally:
            agent.COMFY_USE.clear()
            agent.COMFY_USE.update(old)

    def test_prepare_for_uses_the_payload(self):
        """آزمون: «prepare for uses the payload»"""
        self.install("moss")
        m, calls = self.manager()
        m.prepare_for("voice.tts", True, payload={"engine": "moss-fa"})
        self.assertIn(("start", "moss"), calls)
        self.assertNotIn(("start", "voice"), calls, "MOSS speech does not need the .NET voice kit")

    # ------------------------------------------------------------ handlers against the real workers (--fake)
    def test_moss_speaks_with_a_kit_voice(self):
        """آزمون: «moss speaks with a kit voice»"""
        j, _ = self.job("voice.tts", {"text": "سلام دنیا", "engine": "moss-fa", "voice": "mana", "out": "speech.wav"})
        meta = agent.h_voice_tts(j)
        self.assertEqual(meta["engine"], "voice:moss-fa")
        self.assertEqual(meta["license"], "Apache-2.0")
        with wave.open(j.out("speech.wav")) as w:
            self.assertGreater(w.getnframes(), 0)

    def test_moss_speaks_with_an_attached_reference(self):
        """آزمون: «moss speaks with an attached reference»"""
        j, _ = self.job("voice.tts", {"text": "سلام", "engine": "moss-fa", "reference": "moss_ref.wav", "clone": True},
                        {"moss_ref.wav": wav(12)})
        meta = agent.h_voice_tts(j)
        self.assertEqual(meta["voice"], "clone")

    def test_unknown_voice_and_no_fallback(self):
        """آزمون: «unknown voice and no fallback»"""
        j, _ = self.job("voice.tts", {"text": "سلام", "engine": "moss-fa", "voice": "nobody"})
        with self.assertRaises(agent.JobError):
            agent.h_voice_tts(j)
        j, _ = self.job("voice.tts", {"text": "سلام", "engine": "moss-fa", "voice": "mana"})
        with mock.patch.dict(os.environ, {"NM_MOSS_URL": "http://127.0.0.1:%d" % free_port()}):
            with mock.patch.object(agent, "audio_ready", side_effect=agent.JobError("not reachable")):
                with mock.patch.object(agent, "kit_request") as kit:
                    with self.assertRaises(agent.JobError):
                        agent.h_voice_tts(j)
                    kit.assert_not_called()

    def test_moss_clone_needs_consent_and_makes_a_sample(self):
        """آزمون: «moss clone needs consent and makes a sample»"""
        clips = [{"file": "clip_0001.wav", "index": 1, "text": "x", "in_reference": True}]
        j, _ = self.job("voice.clone", {"engine": "moss-fa", "name": "nm-s1-v2", "clips": clips, "reference": "moss_ref.wav",
                                        "consent": {"given": False}}, {"moss_ref.wav": wav(12)})
        with self.assertRaises(agent.JobError) as ctx:
            agent.h_voice_clone(j)
        self.assertFalse(ctx.exception.retryable)
        j, _ = self.job("voice.clone", {"engine": "moss-fa", "name": "nm-s1-v2", "clips": clips, "reference": "moss_ref.wav",
                                        "consent": {"given": True, "text": "رضایت"}, "sample_text": "سلام"},
                        {"moss_ref.wav": wav(12)})
        meta = agent.h_voice_clone(j)
        self.assertTrue(meta["ready"])
        out = json.load(open(j.out("clone.json"), encoding="utf-8"))
        self.assertEqual(out["engine"], "moss-fa")
        self.assertEqual(out["voice_id"], "nm-s1-v2")
        self.assertTrue(out["clips"][0]["ok"])
        self.assertTrue(os.path.getsize(j.out("sample.wav")) > 44 and os.path.getsize(j.out("ref.wav")) > 44)

    def test_moss_clone_listens_to_its_own_sentence(self):
        """جملهٔ آزمونِ صدای تازه شنیده می‌شود: واژهٔ غلط ⇐ دوباره گفتن، و سهمِ خطا در نتیجه می‌آید."""
        said = ["سلام این صدای نو است", "سلام این صدای تو است", "سلام این صدای تو است"]
        ear = mock.Mock()
        ear.available.return_value = True
        ear.hear.side_effect = ["چیز دیگری شنیده شد", *said[:1]]
        j, _ = self.job("voice.clone", {"engine": "moss-fa", "name": "nm-s1-v3", "clips": [], "reference": "moss_ref.wav",
                                        "consent": {"given": True, "text": "رضایت"}, "sample_text": "سلام این صدای نو است"},
                        {"moss_ref.wav": wav(12)})
        with mock.patch.object(agent, "EAR", ear):
            agent.h_voice_clone(j)
        out = json.load(open(j.out("clone.json"), encoding="utf-8"))
        self.assertEqual((out["check"], out["wrong"]), (0.0, []))
        self.assertEqual(ear.hear.call_count, 2, "the bad take is said again")
        self.assertTrue(os.path.getsize(j.out("sample.wav")) > 44)

    def test_a_persons_voice_starts_with_less_of_the_persian_layer(self):
        """کلونِ مشتری و صدای آمادهٔ هر کسی جز مانا: قدرتِ کم، و فقط با واژهٔ غلط بیشتر؛ مانا دست‌نخورده می‌ماند."""
        self.assertIsNone(agent.moss_strength({"voice": "preset:mana"}, 0))
        self.assertIsNone(agent.moss_strength({}, None))
        self.assertEqual([agent.moss_strength({"voice": "kit:arash"}, n) for n in (0, 1, 2)], [0.5, 0.65, 0.8])
        self.assertEqual(agent.moss_strength({"reference": "moss_ref.wav", "voice": "mana"}, None), 0.65)
        self.assertEqual(agent.moss_strength({"reference": "x.wav", "strength": 0.9}, 0), 0.9)
        asked, real = [], agent.audio_run

        def run(kind, url, body, **kw):
            """همان اجرا، با یادداشتِ قدرتِ خواسته‌شده."""
            asked.append(body.get("strength", "—"))
            return real(kind, url, body, **kw)

        def speak(payload, heard):
            """یک گفتار با گوشی که این‌ها را می‌شنود."""
            ear, lines = mock.Mock(), list(heard)
            ear.available.return_value = bool(heard)
            ear.hear.side_effect = lambda _p: lines.pop(0)
            j, _ = self.job("voice.tts", {"engine": "moss-fa", "text": "کشتی سفید آمد", **payload}, {"moss_ref.wav": wav(12)})
            asked.clear()
            with mock.patch.object(agent, "EAR", ear), mock.patch.object(agent, "audio_run", run):
                agent.h_moss_tts(j)
            return list(asked)

        check = {"check": {"want": "کشتی سفید آمد", "takes": 3}}
        clone = {"reference": "moss_ref.wav", "clone": True}
        self.assertEqual(speak({**clone, **check}, ["کشتی سفید آمد"]), [0.5])
        self.assertEqual(speak({**clone, **check}, ["بله", "نه", "کشتی سفید آمد"]), [0.5, 0.65, 0.8])
        self.assertEqual(speak(clone, []), [0.65], "nobody listens: the middle strength, once")

    def test_sound_effect(self):
        """آزمون: «sound effect»"""
        j, _ = self.job("voice.sfx", {"prompt": "light rain on a window", "seconds": 45})
        meta = agent.h_voice_sfx(j)
        self.assertEqual(meta["seconds"], 30.0, "MOSS-SoundEffect makes at most 30 s")
        self.assertEqual(meta["license"], "Apache-2.0")
        self.assertTrue(os.path.getsize(j.out("sfx.wav")) > 44)
        j, _ = self.job("voice.sfx", {"prompt": ""})
        with self.assertRaises(agent.JobError):
            agent.h_voice_sfx(j)

    def test_a_steady_sound_that_is_mostly_silent_is_made_again(self):
        """آزمون: «پاشیدنِ آب» که یک شالاپِ کوتاه در سکوت شد دوباره ساخته می‌شود؛ ضربه و زنگ یک بار؛ بلندی به هدف می‌رسد و نمی‌شکند."""
        import array
        import math
        import wave

        import sound_fill

        def write(path, loud, level=3000):
            """۴ ثانیه صدا که فقط در سهمِ ``loud`` از مدت بلند است."""
            n = 4 * 8000
            data = array.array("h", (int((level if i < loud * n else 4) * math.sin(i * 0.9)) for i in range(n)))
            with wave.open(path, "wb") as w:
                w.setparams((1, 2, 8000, 0, "NONE", ""))
                w.writeframes(data.tobytes())

        def effect(prompt, shares, level=3000):
            """کارِ افکت با سروری که برداشت‌هایش این سهم از صدا را دارند؛ خروجی: (نتیجه، درخواست‌ها، نشانیِ فایل)."""
            asked, left = [], list(shares)

            def run(kind, url, body, **kw):
                """سرورِ ساختگیِ افکت."""
                asked.append(body)
                write(body["out"], left.pop(0), level)
                return {"seconds": 4.0}

            j, _ = self.job("voice.sfx", {"prompt": prompt, "seconds": 4})
            with mock.patch.object(agent, "audio_run", run):
                return agent.h_voice_sfx(j), asked, j.out("sfx.wav")

        meta, asked, path = effect("water spraying, on grass", [0.2, 0.5, 1.0])
        self.assertEqual((meta["takes"], len(asked), meta["filled"]), (3, 3, 1.0))
        self.assertEqual(len({b["seed"] for b in asked}), 3)
        self.assertIn("steady continuous sound", asked[0]["prompt"])
        self.assertIn("no music", asked[0]["prompt"])
        self.assertAlmostEqual(sound_fill._loud(sound_fill._levels(*sound_fill._read(path))), sound_fill.STEADY_DB, delta=1.0)
        self.assertEqual(effect("water spraying", [0.5, 0.2, 0.3])[0]["filled"], 0.5, "none is full: the fullest one stays")
        meta, asked, path = effect("door closing", [0.1], level=300)
        self.assertEqual((meta["takes"], len(asked), meta["gain_db"]), (1, 1, sound_fill.MAX_GAIN_DB), "a door closes once; a faint one is only made louder")
        self.assertNotIn("continuous", asked[0]["prompt"])
        self.assertFalse(os.path.exists(path + ".best"))
        self.assertEqual([sound_fill.steady(x) for x in ("light rain on a window", "water drop", "car door closing", "crowd cheering and applause", "bell ringing", "weights clanking, gym")],
                         [True, False, False, True, False, False])

    def test_music_through_the_ace_step_api(self):
        """آزمون: «music through the ace step api»"""
        j, _ = self.job("voice.music", {"prompt": "calm acoustic guitar, warm", "seconds": 30, "bpm": 90})
        with mock.patch.object(agent.time, "sleep", lambda s: None):
            meta = agent.h_voice_music(j)
        self.assertEqual(meta["engine"], "audio:acestep")
        self.assertEqual(meta["bpm"], 96)
        release = [b for p, b in Ace.calls if p == "/release_task"][0]
        self.assertEqual(release["lyrics"], "[Instrumental]")
        self.assertFalse(release["thinking"], "no 5Hz language model on a 12 GB card")
        self.assertEqual(release["audio_duration"], 30)
        self.assertEqual(release["bpm"], 90)
        self.assertTrue(os.path.getsize(j.out("music.wav")) > 1000)
        # 2.59: the site asks for a compressed file; a node without ffmpeg (or a broken run) still sends the WAV
        import edit_render

        def fake_run(cmd, **kw):
            """جایگزینِ ffmpeg: فایلِ مقصد را می‌نویسد."""
            with open(cmd[-1], "wb") as fh:
                fh.write(b"m" * 5000)
            return mock.Mock(returncode=self.ff_code)

        for code, want in ((0, "music.m4a"), (1, "music.wav")):
            self.ff_code = code
            j, _ = self.job("voice.music", {"prompt": "calm", "seconds": 20, "format": "m4a"})
            with mock.patch.object(agent.time, "sleep", lambda s: None), mock.patch.object(edit_render, "ffmpeg_exe", return_value="ffmpeg"), \
                    mock.patch.object(agent.subprocess, "run", side_effect=fake_run):
                meta = agent.h_voice_music(j)
            self.assertEqual(meta["primary"], want)
            self.assertTrue(os.path.isfile(j.out(want)))
            self.assertFalse(os.path.isfile(j.out("music.wav" if code == 0 else "music.m4a")), "one file is sent, not two")
        Ace.fail = True
        j, _ = self.job("voice.music", {"prompt": "x", "seconds": 20})
        with mock.patch.object(agent.time, "sleep", lambda s: None):
            with self.assertRaises(agent.JobError):
                agent.h_voice_music(j)

    # ------------------------------------------------------------ the whole job, as the site sees it
    def test_run_job_reports_missing_models_as_final(self):
        """آزمون: «run job reports missing models» — از عاملِ ۲٫۴۳ دیگر «نهایی» نیست: کار با node_not_ready و why_fa ِ فارسی
        بی‌شمارشِ تلاش پس داده می‌شود (سایت آن را به گرهٔ دارای مدل می‌دهد) و همین نوع مدتی روی این گره بسته می‌شود."""
        site = FakeSite({"prompt": "rain", "seconds": 5})
        with mock.patch.object(agent, "MANAGER", self.manager()[0]), \
                mock.patch.object(agent.DOWNLOADS, "start", return_value="waiting"):
            agent.run_job(site, {"uid": "sfx-missing", "kind": "voice.sfx", "payload": site.payload})
        finish = [d for p, d in site.posts if p.endswith("/finish/")][-1]
        self.assertFalse(finish["ok"])
        self.assertIn("MODELS_MISSING", finish["error"])
        self.assertIs(finish["meta"]["retryable"], True)
        self.assertIs(finish["meta"]["node_not_ready"], True)
        self.assertTrue(finish["meta"]["why_fa"])
        if agent.ENV_BLOCKS is not None:
            self.assertIn("voice.sfx", agent.ENV_BLOCKS.caps())
            agent.ENV_BLOCKS.clear()

    def test_run_job_sound_effect_uploads_its_output(self):
        """آزمون: «run job sound effect uploads its output»"""
        self.install("sfx")
        site = FakeSite({"prompt": "footsteps on wood", "seconds": 3})
        m, calls = self.manager(running={"sfx"})
        with mock.patch.object(agent, "MANAGER", m):
            agent.run_job(site, {"uid": "sfx-ok", "kind": "voice.sfx", "payload": site.payload})
        finish = [d for p, d in site.posts if p.endswith("/finish/")][-1]
        self.assertTrue(finish["ok"], finish)
        self.assertEqual(site.uploads, [["file_sfx.wav"]])


if __name__ == "__main__":
    unittest.main()
