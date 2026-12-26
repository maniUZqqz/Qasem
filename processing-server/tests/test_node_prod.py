"""آزمون‌های سخت‌سازیِ تولیدِ عاملِ ۲٫۴۳ (۱۴۰۵/۰۹/۲۹): پوشهٔ دادهٔ ACE-Step، «گره آماده نیست» بی‌شمارشِ تلاش، مدلِ متنِ هر گره،
Ollama ِ برنامهٔ سینیِ مالک، فضای درایوِ سیستم و حلقهٔ START.bat بی timeout.exe.

Production hardening of agent 2.43. Everything runs offline with fakes (no GPU, no Ollama, no download)."""
import importlib
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "audio"))
import agent  # noqa: E402
import node_ready  # noqa: E402
import ollama_guard  # noqa: E402
import ollama_jobs  # noqa: E402

acestep_server = importlib.import_module("acestep_server")


def _touch(path, data=b"x"):
    """فایلِ path را (با پوشه‌هایش) می‌سازد. ورودی: path، data؛ خروجی: path."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)
    return path


class AceHomeTests(unittest.TestCase):
    """--home ِ موسیقی: پوشهٔ داده اول، پوشهٔ کد فقط عقب‌نشینیِ قدیمی؛ بی دانلود داخلِ کار."""

    def setUp(self):
        """دو پوشهٔ موقت: «کد» و «داده». ورودی/خروجی: ندارد."""
        self.tmp = tempfile.mkdtemp(prefix="nm-ace-")
        self.code = os.path.join(self.tmp, "code")
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.code)
        os.makedirs(self.data)

    def tearDown(self):
        """پاک‌کردنِ پوشهٔ موقت. ورودی/خروجی: ندارد."""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _vendor(self, root):
        """کدِ ACE-Step را در root می‌گذارد. ورودی: root."""
        _touch(os.path.join(root, "vendor", "ACE-Step-1.5", "acestep", "api_server.py"))

    def test_data_folder_wins_over_code_folder(self):
        """آزمون: NM_DATA با کدِ ACE-Step بر پوشهٔ کد مقدم است (بی junction)."""
        self._vendor(self.data)
        self.assertEqual(acestep_server.resolve_home(None, {"NM_DATA": self.data}, self.code), self.data)

    def test_explicit_home_first_and_old_layout_still_works(self):
        """آزمون: --home صریح اول؛ نصبِ قدیمی (همه در پوشهٔ کد) هم هنوز کار می‌کند."""
        self._vendor(self.code)
        self.assertEqual(acestep_server.resolve_home(None, {"NM_DATA": self.data}, self.code), self.code)
        self._vendor(self.data)
        self.assertEqual(acestep_server.resolve_home(self.data, {}, self.code), self.data)
        self.assertEqual(acestep_server.resolve_home(None, {}, self.code), self.code)

    def test_missing_parts_ignores_the_language_model(self):
        """آزمون: فقط سه بخشِ لازم شمرده می‌شود؛ LM ِ ۵ هرتزی لازم نیست."""
        ck = os.path.join(self.data, "ck")
        self.assertEqual(acestep_server.missing_parts(ck), list(acestep_server.NEEDED_PARTS))
        _touch(os.path.join(ck, "acestep-v15-turbo", "model.safetensors"))
        _touch(os.path.join(ck, "vae", "diffusion_pytorch_model.safetensors"))
        _touch(os.path.join(ck, "Qwen3-Embedding-0.6B", "model.safetensors"))
        self.assertEqual(acestep_server.missing_parts(ck), [])

    @unittest.skipIf(sys.platform.startswith("win"), "symlink path is for posix (junction on Windows is tested on the node)")
    def test_link_checkpoints_points_ace_at_the_nm_download(self):
        """آزمون: نبودِ <repo>/checkpoints ⇒ پیوند به models/acestep/checkpoints؛ پوشهٔ موجود پاک نمی‌شود."""
        repo = os.path.join(self.data, "vendor", "ACE-Step-1.5")
        root = os.path.join(self.data, "models", "acestep")
        for part, f in (("acestep-v15-turbo", "model.safetensors"), ("vae", "diffusion_pytorch_model.safetensors"),
                        ("Qwen3-Embedding-0.6B", "model.safetensors")):
            _touch(os.path.join(root, "checkpoints", part, f))
        os.makedirs(repo)
        eff = acestep_server.link_checkpoints(repo, root)
        self.assertEqual(acestep_server.missing_parts(eff), [])
        # an existing folder with ACE-Step's own half download (a part folder without weights): that part folder is moved aside
        # (never deleted) and the complete NM copy is linked; the other files stay
        shutil.rmtree(repo)
        _touch(os.path.join(repo, "checkpoints", "vae", "partial.incomplete"))
        _touch(os.path.join(repo, "checkpoints", "keep.txt"))
        eff = acestep_server.link_checkpoints(repo, root)
        self.assertTrue(os.path.isfile(os.path.join(repo, "checkpoints", "keep.txt")))
        self.assertEqual(acestep_server.missing_parts(eff), [])
        aside = [n for n in os.listdir(eff) if n.startswith("vae.nm-incomplete-")]
        self.assertEqual(len(aside), 1)
        self.assertTrue(os.path.isfile(os.path.join(eff, aside[0], "partial.incomplete")))

    def test_narrow_checks_refuse_downloads(self):
        """آزمون: بررسیِ «مدلِ اصلی» فقط سه بخش را می‌خواهد و هر دانلود ⇒ refuse_download (کدِ ۳)."""
        md = types.ModuleType("acestep.model_downloader")
        md.check_main_model_exists = lambda d=None: False
        md.download_main_model = lambda *a, **k: (True, "downloaded")
        amd = types.ModuleType("acestep.api.model_download")
        amd.ensure_model_downloaded = lambda name, d: "real"
        pkg = types.ModuleType("acestep")
        api = types.ModuleType("acestep.api")
        ck = os.path.join(self.data, "ck")
        for part in acestep_server.NEEDED_PARTS:
            _touch(os.path.join(ck, part, "model.safetensors"))
        with mock.patch.dict(sys.modules, {"acestep": pkg, "acestep.model_downloader": md, "acestep.api": api,
                                           "acestep.api.model_download": amd}):
            pkg.model_downloader = md
            api.model_download = amd
            pkg.api = api
            with mock.patch.dict(os.environ, {"NM_ACESTEP_ALLOW_DOWNLOAD": ""}):
                patched = acestep_server.narrow_model_checks(ck)
            self.assertIn("check_main_model_exists", patched)
            self.assertTrue(md.check_main_model_exists(ck))
            self.assertEqual(amd.ensure_model_downloaded("vae", ck), "real")
            with mock.patch.object(acestep_server, "refuse_download", side_effect=SystemExit(3)) as refuse:
                md2 = sys.modules["acestep.model_downloader"]
                with self.assertRaises(SystemExit):
                    md2.download_main_model(ck)
                with self.assertRaises(SystemExit):
                    amd.ensure_model_downloaded("acestep-5Hz-lm-1.7B", ck)
                self.assertTrue(refuse.called)

    def test_allow_download_switch_leaves_ace_alone(self):
        """آزمون: NM_ACESTEP_ALLOW_DOWNLOAD=1 ⇒ هیچ وصله‌ای."""
        with mock.patch.dict(os.environ, {"NM_ACESTEP_ALLOW_DOWNLOAD": "1"}):
            self.assertEqual(acestep_server.narrow_model_checks("/nowhere"), [])

    def test_old_default_start_is_migrated_and_owner_edit_kept(self):
        """آزمون: پیش‌فرضِ کهنهٔ موسیقی در services.json ⇒ با --home؛ فرمانِ دست‌نوشتهٔ مالک دست نمی‌خورد."""
        cfg = {k: dict(v) for k, v in agent.DEFAULT_SERVICES.items()}
        cfg["music"]["start"] = agent.OLD_DEFAULT_STARTS["music"][0]
        self.assertEqual(agent.migrate_old_starts(cfg), ["music"])
        self.assertIn('--home "${NM_DATA}"', cfg["music"]["start"])
        cfg["music"]["start"] = "D:\\my\\python.exe my_ace.py"
        self.assertEqual(agent.migrate_old_starts(cfg), [])
        self.assertEqual(cfg["music"]["start"], "D:\\my\\python.exe my_ace.py")


class ComfyMovedTests(unittest.TestCase):
    """پوشهٔ ComfyUI که مالک جابه‌جا کرده (۱۲/۲۶: E: ⇒ D:\\Ai): نشانیِ کهنه رها و جای تازه پیدا می‌شود."""

    def test_gone_start_is_replaced_and_env_follows(self):
        """فایلِ شروعِ ناموجود ⇒ جست‌وجوی دوباره و ذخیره؛ متغیرِ پوشهٔ کهنه هم به جای تازه می‌رود؛ فایلِ موجود دست نمی‌خورد."""
        with tempfile.TemporaryDirectory() as d:
            new = os.path.join(d, "Ai", "portable")
            os.makedirs(os.path.join(new, "ComfyUI"))
            bat = os.path.join(new, "run_nvidia_gpu.bat")
            open(bat, "w").close()
            old = '"%s"' % os.path.join(d, "old place", "run_nvidia_gpu.bat")
            data = os.path.join(d, "data")
            os.makedirs(data)
            path = os.path.join(data, "services.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"comfyui": {"start": old}}, fh)
            env = {"NM_COMFY_DIR": os.path.join(d, "old place", "ComfyUI")}
            with mock.patch.object(agent, "DATA", data), mock.patch.object(agent, "find_comfy_start", lambda: '"%s"' % bat), mock.patch.dict(os.environ, env):
                cfg = agent.load_services_cfg()
                self.assertEqual(cfg["comfyui"]["start"], '"%s"' % bat)
                self.assertEqual(os.environ["NM_COMFY_DIR"], os.path.join(new, "ComfyUI"))
                with mock.patch.object(agent, "find_comfy_start", side_effect=AssertionError("must not search")):
                    self.assertEqual(agent.load_services_cfg()["comfyui"]["start"], '"%s"' % bat)

    def test_bare_command_and_not_found_are_kept(self):
        """فرمانِ بی‌مسیر داوری نمی‌شود؛ پیدا نشد ⇒ همان نشانیِ قبلی می‌ماند (پاک نمی‌شود)."""
        self.assertFalse(agent.comfy_start_gone("comfyui --listen"))
        self.assertFalse(agent.comfy_start_gone(""))
        self.assertEqual(agent.start_program('"C:\\a b\\run.bat" --x'), "C:\\a b\\run.bat")


class EnvBlockTests(unittest.TestCase):
    """node_ready.EnvBlocks و کمک‌تابع‌ها."""

    def test_block_expires_and_extends(self):
        """آزمون: بستن، تمدید با مهلتِ بلندتر و پایانِ خودکار."""
        now = [1000.0]
        b = node_ready.EnvBlocks(clock=lambda: now[0])
        b.block("voice.music", "مدل در حالِ دانلود", 600)
        self.assertTrue(b.active("voice.music"))
        b.block("voice.music", "کوتاه‌تر", 60)
        self.assertEqual(b.caps()["voice.music"]["until"], 1600)
        now[0] = 1601
        self.assertIsNone(b.active("voice.music"))
        self.assertEqual(b.caps(), {})

    def test_models_incomplete_marker_and_disk(self):
        """آزمون: نشانهٔ NM_MODELS_INCOMPLETE و فضای درایوِ سیستم (عدد یا None)."""
        self.assertTrue(node_ready.models_incomplete(["x", "NM_MODELS_INCOMPLETE: vae"]))
        self.assertFalse(node_ready.models_incomplete(["missing nothing"]))
        free = node_ready.system_disk_free_gb(tempfile.gettempdir())
        self.assertIsInstance(free, float)
        self.assertIsNone(node_ready.system_disk_free_gb("/no/such/drive/really"))


class FakeSite:
    """سایتِ ساختگی برای run_job: پست‌ها را نگه می‌دارد."""

    def __init__(self):
        """سازنده: فهرستِ پست‌ها."""
        self.posts = []

    def post(self, path, data=None, timeout=None, **kw):
        """ثبتِ پست و پاسخِ ساده. ورودی: path، data؛ خروجی: dict."""
        self.posts.append((path, data))
        return {"ok": True, "cancel": False}

    def get(self, path, timeout=None, **kw):
        """پاسخِ خالی. خروجی: dict."""
        return {}

    def download(self, *a, **k):
        """بستهٔ کار: zip ِ خالی با payload. خروجی: bytes."""
        import io
        import zipfile

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("payload.json", json.dumps({"uid": "nnr-1", "kind": "voice.music", "payload": {}}))
        return buf.getvalue()


class NodeNotReadyTests(unittest.TestCase):
    """«گره آماده نیست» ⇒ پایانِ تکرارپذیر با node_not_ready و بستنِ نوع روی گره؛ هیچ دانلودی داخلِ کار."""

    def setUp(self):
        """پوشهٔ دادهٔ موقت برای کار. ورودی/خروجی: ندارد."""
        self.tmp = tempfile.mkdtemp(prefix="nm-nnr-")
        self._old = (agent.DATA, agent.WORK, agent.LOGS)
        agent.DATA, agent.WORK, agent.LOGS = self.tmp, os.path.join(self.tmp, "work"), os.path.join(self.tmp, "logs")
        agent.CONFIG.setdefault("name", "test-node")
        if agent.ENV_BLOCKS is not None:
            agent.ENV_BLOCKS.clear()

    def tearDown(self):
        """بازگرداندنِ مسیرها و پاک‌کردن. ورودی/خروجی: ندارد."""
        agent.DATA, agent.WORK, agent.LOGS = self._old
        shutil.rmtree(self.tmp, ignore_errors=True)
        if agent.ENV_BLOCKS is not None:
            agent.ENV_BLOCKS.clear()

    def test_handler_not_ready_is_handed_back_without_attempt(self):
        """آزمون: NodeNotReady در هندلر ⇒ finish با retryable و node_not_ready و why_fa؛ نوع روی گره بسته می‌شود."""
        def boom(job):
            """هندلرِ ساختگیِ آزمون: همیشه NodeNotReady می‌دهد (سرویس بالا نیامد). ورودی: job؛ خروجی: ندارد (خطا)."""
            raise agent.NodeNotReady("SERVICE_DOWN: music did not start", why_fa="سرویس بالا نیامد", wait_s=900)

        finished = []
        with mock.patch.dict(agent.HANDLERS, {"test.nnr": boom}), \
                mock.patch.object(agent, "MANAGER", None), \
                mock.patch.object(agent, "finish_result", lambda job, ok, err, meta: finished.append((ok, err, meta)) or "done"), \
                mock.patch.object(agent.Job, "fetch", lambda self: None), \
                mock.patch.object(agent.Job, "progress", lambda self, *a, **k: None):
            agent.run_job(FakeSite(), {"uid": "nnr-1", "kind": "test.nnr", "payload": {}})
        ok, err, meta = finished[-1]
        self.assertFalse(ok)
        self.assertTrue(meta["node_not_ready"])
        self.assertTrue(meta["retryable"])
        self.assertEqual(meta["wait_s"], 900)
        self.assertEqual(meta["why_fa"], "سرویس بالا نیامد")
        self.assertIn("NODE_NOT_READY", err)
        if agent.ENV_BLOCKS is not None:
            self.assertIn("test.nnr", agent.ENV_BLOCKS.caps())

    def test_missing_audio_models_start_a_node_download_not_a_job_download(self):
        """آزمون: مدلِ صوتیِ ناقص ⇒ NodeNotReady و درخواستِ دانلودِ «کارِ خودِ گره» (نه داخلِ کار)."""
        m = agent.ServiceManager.__new__(agent.ServiceManager)
        m.procs, m.cfg, m.warned, m.deferred = {}, {}, set(), {}
        with mock.patch.object(agent, "audio_allowed", lambda k, p=None: True), \
                mock.patch.object(agent, "audio_installed", lambda k: False), \
                mock.patch.object(agent.DOWNLOADS, "downloading", lambda p: False), \
                mock.patch.object(agent.DOWNLOADS, "waiting_for", lambda p: False), \
                mock.patch.object(agent.DOWNLOADS, "start", return_value="waiting") as start:
            with self.assertRaises(agent.NodeNotReady) as ctx:
                m.prepare_audio("music", True)
        start.assert_called_once()
        self.assertEqual(start.call_args[0][0], [agent.AUDIO_ENGINES["music"]["package"]])
        self.assertTrue(ctx.exception.retryable)
        self.assertIn("MODELS_MISSING", str(ctx.exception))
        self.assertGreaterEqual(ctx.exception.wait_s, 600)

    def test_auto_prepare_switch(self):
        """آزمون: NM_NODE_AUTO_PREPARE=0 ⇒ هیچ دانلودی شروع نمی‌شود."""
        with mock.patch.dict(os.environ, {"NM_NODE_AUTO_PREPARE": "0"}), \
                mock.patch.object(agent.DOWNLOADS, "start") as start:
            self.assertIn("off", agent.prepare_models_on_node("acestep", "x"))
        start.assert_not_called()


class ModelChoiceTests(unittest.TestCase):
    """مدلِ متنِ هر گره (model_alternatives)."""

    def test_wanted_model_present_is_kept(self):
        """آزمون: مدلِ خواسته‌شده نصب است ⇒ همان؛ کلیدِ جایگزین‌ها به Ollama نمی‌رود."""
        p, sub = ollama_jobs.choose_model({"model": "gemma3:12b", "model_alternatives": ["gemma3:12b", "qwen3:8b"]},
                                          ["gemma3:12b", "qwen3:8b"])
        self.assertEqual((p["model"], sub), ("gemma3:12b", ""))
        self.assertNotIn("model_alternatives", p)

    def test_first_installed_alternative_runs_with_its_profile(self):
        """آزمون: گرهٔ بی gemma ⇒ qwen3:8b با think=false؛ gemma جایگزین ⇒ think حذف."""
        p, sub = ollama_jobs.choose_model({"model": "gemma3:12b", "model_alternatives": ["gemma3:12b", "qwen3:14b", "qwen3:8b"]},
                                          ["qwq:32b", "qwen3:8b"])
        self.assertEqual(sub, "qwen3:8b")
        self.assertIs(p["think"], False)
        p, sub = ollama_jobs.choose_model({"model": "qwen3:8b", "think": False, "model_alternatives": ["qwen3:8b", "gemma3:12b"]},
                                          ["gemma3:12b"])
        self.assertEqual(sub, "gemma3:12b")
        self.assertNotIn("think", p)

    def test_unknown_list_or_no_alternatives_changes_nothing(self):
        """آزمون: فهرستِ نامعلوم یا بی جایگزین ⇒ همان مدل."""
        p, sub = ollama_jobs.choose_model({"model": "gemma3:12b", "model_alternatives": ["qwen3:8b"]}, None)
        self.assertEqual((p["model"], sub), ("gemma3:12b", ""))
        p, sub = ollama_jobs.choose_model({"model": "gemma3:12b"}, ["qwen3:8b"])
        self.assertEqual((p["model"], sub), ("gemma3:12b", ""))

    SIZES = {"qwen3-vl:30b": 19.6e9, "qwq:32b": 19.9e9, "gemma3:12b": 8.1e9, "qwen3:8b": 5.2e9}

    def test_a_model_too_heavy_for_the_computer_is_replaced(self):
        """آزمون: مدلِ ۳۰ میلیاردی روی کارتِ ۱۲ گیگ + رمِ ۱۶ گیگ ⇒ اولین جایگزینی که کامل روی کارت جا می‌شود؛ ترتیبِ زنجیره حفظ می‌شود."""
        body = {"model": "qwen3-vl:30b", "think": False, "model_alternatives": ["qwen3-vl:30b", "qwq:32b", "gemma3:12b", "qwen3:8b"]}
        p, sub = ollama_jobs.choose_model(body, list(self.SIZES), self.SIZES, 12288, 16197)
        self.assertEqual((p["model"], sub), ("gemma3:12b", "gemma3:12b"))
        self.assertNotIn("think", p)

    def test_a_big_model_stays_where_the_ram_can_hold_it(self):
        """آزمون: همان مدل روی رمِ ۶۴ گیگ یا کارتِ ۲۴ گیگ ⇒ انتخابِ مالک می‌ماند؛ اندازه یا رمِ نامعلوم ⇒ مثلِ قبل."""
        body = {"model": "qwen3-vl:30b", "model_alternatives": ["qwen3-vl:30b", "gemma3:12b"]}
        for vram, ram, sizes in ((12288, 65400, self.SIZES), (24576, 16197, self.SIZES), (12288, None, self.SIZES), (12288, 16197, {})):
            p, sub = ollama_jobs.choose_model(body, list(self.SIZES), sizes, vram, ram)
            self.assertEqual((p["model"], sub), ("qwen3-vl:30b", ""), (vram, ram))

    def test_too_heavy_without_a_fitting_alternative_runs_as_asked(self):
        """آزمون: هیچ جایگزینِ نصب‌شده‌ای جا نمی‌شود ⇒ همان مدلِ خواسته‌شده (کار رد نمی‌شود)."""
        body = {"model": "qwen3-coder:30b", "model_alternatives": ["qwen3-coder:30b", "qwen3:14b"]}
        p, sub = ollama_jobs.choose_model(body, ["qwen3-coder:30b"], {"qwen3-coder:30b": 18.6e9}, 12288, 16197)
        self.assertEqual((p["model"], sub), ("qwen3-coder:30b", ""))


class OllamaGuardTests(unittest.TestCase):
    """Ollama ِ بیرونی: تشخیص، نوشتنِ فقط کلیدهای جاافتاده، بی بستنِ برنامهٔ مالک."""

    def test_agent_started_ollama_is_left_alone(self):
        """آزمون: Ollama ِ خودِ عامل ⇒ هیچ کاری."""
        res = ollama_guard.check(False, [], reader=lambda k: self.fail("must not read"), writer=lambda v: self.fail("no write"))
        self.assertFalse(res["foreign"])
        self.assertEqual(res["warn_fa"], "")

    def test_missing_settings_are_written_owner_values_kept(self):
        """آزمون: فقط کلیدهای جاافتاده نوشته می‌شود؛ مقدارِ خودِ مالک (فرق‌دار) دست نمی‌خورد و هشدارِ فارسی هست."""
        written = {}
        res = ollama_guard.check(True, ["a", "b"], fix=True,
                                 reader=lambda keys: {"OLLAMA_MAX_LOADED_MODELS": "3", "OLLAMA_NUM_PARALLEL": None,
                                                      "OLLAMA_FLASH_ATTENTION": None, "OLLAMA_KV_CACHE_TYPE": None},
                                 writer=lambda vals: written.update(vals) or list(vals), tray=lambda: True)
        self.assertNotIn("OLLAMA_MAX_LOADED_MODELS", written)
        self.assertEqual(written["OLLAMA_NUM_PARALLEL"], "1")
        self.assertEqual(res["differs"], ["OLLAMA_MAX_LOADED_MODELS"])
        self.assertEqual(res["loaded"], 2)
        self.assertIn("سینیِ ویندوز", res["warn_fa"])
        self.assertIn("۲", res["warn_fa"].translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")))

    def test_fix_off_only_warns(self):
        """آزمون: NM_OLLAMA_FIX_ENV=0 ⇒ فقط هشدار، بی نوشتن."""
        with mock.patch.dict(os.environ, {"NM_OLLAMA_FIX_ENV": "0"}):
            res = ollama_guard.check(True, [], reader=lambda keys: {k: None for k in keys},
                                     writer=lambda v: self.fail("must not write"), tray=lambda: False)
        self.assertEqual(res["applied"], [])
        self.assertTrue(res["missing"])
        self.assertIn("بیرون از عامل", res["warn_fa"])


class StartBatTests(unittest.TestCase):
    """حلقهٔ START.bat دیگر به timeout.exe تکیه نمی‌کند."""

    def test_loop_sleeps_without_timeout_exe(self):
        """آزمون: در بلوکِ :loop فرمانِ timeout نیست و خوابِ پایتون (با ping) هست؛ فایل CRLF می‌ماند."""
        with open(os.path.join(HERE, "START.bat"), "rb") as fh:
            raw = fh.read()
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        loop = raw.decode("ascii").split(":loop", 1)[1]
        code = [ln.strip() for ln in loop.splitlines() if ln.strip() and not ln.strip().lower().startswith("rem")]
        self.assertFalse(any(ln.lower().startswith("timeout") for ln in code))
        self.assertTrue(any("time.sleep(10)" in ln and "ping -n 11" in ln for ln in code))
        self.assertTrue(any(ln.lower() == "goto loop" for ln in code))


class ServiceDownTests(unittest.TestCase):
    """سرویسی که با سوئیچِ خودکار بالا نمی‌آید ⇒ NodeNotReady (نه خطای کار)."""

    def test_engine_that_does_not_start_hands_the_job_back(self):
        """آزمون: start() ⇒ False و سرویس خاموش ⇒ NodeNotReady با why_fa و wait_s؛ شروعِ موفق ⇒ بی خطا."""
        m = agent.ServiceManager.__new__(agent.ServiceManager)
        m.running = lambda key: False
        m.stop_audio = lambda: None
        m.hand_over_vram = lambda need, kind: None
        m.log_path = lambda key: os.path.join(tempfile.gettempdir(), "nm-no-such-service-%s.log" % key)
        m.start = lambda key, tick=None, wait=True: False
        with mock.patch.object(agent, "log", lambda *a, **k: None):
            with self.assertRaises(agent.NodeNotReady) as ctx:
                m.prepare_for("comfy.graph", True)
            self.assertIn("SERVICE_DOWN", str(ctx.exception))
            self.assertTrue(ctx.exception.why_fa)
            self.assertEqual(ctx.exception.wait_s, 900)
            m.start = lambda key, tick=None, wait=True: True
            m.prepare_for("comfy.graph", True)


class CapsTests(unittest.TestCase):
    """کلیدهای تازهٔ heartbeat."""

    def test_version_and_new_code_files(self):
        """آزمون: نسخه از ۲٫۴۲ (nodenow) بالاتر است (ادغام‌کننده عدد را «زنده + ۱» می‌کند) و ماژول‌های تازه در CODE_FILES هستند
        (ری‌استارت پس از به‌روزرسانی)."""
        self.assertGreater(tuple(int(x) for x in agent.VERSION.split(".")), (2, 42))
        self.assertIn("node_ready.py", agent.CODE_FILES)
        self.assertIn("ollama_guard.py", agent.CODE_FILES)


class ServiceNotOfferedTests(unittest.TestCase):
    """۲٫۵۳: پنل نباید سرویسی را «آماده» نشان بدهد که برنامه‌اش نیست یا پشتِ هم روشن نمی‌شود."""

    def manager(self, start):
        """یک ServiceManager بی تنظیمِ واقعی، با همین فرمانِ شروع برای ComfyUI."""
        m = agent.ServiceManager.__new__(agent.ServiceManager)
        m.cfg, m.procs, m.start_fails = {"comfyui": {"start": start, "url": "comfyui"}}, {}, {}
        return m

    def test_a_program_that_is_gone_is_not_startable(self):
        """مسیرِ کاملی که فایلش نیست ⇒ startable = False؛ فایلِ موجود ⇒ True."""
        with tempfile.TemporaryDirectory() as d:
            bat = os.path.join(d, "run_nvidia_gpu.bat")
            self.assertFalse(self.manager('"%s"' % bat).startable("comfyui"))
            with open(bat, "w") as fh:
                fh.write("rem")
            self.assertTrue(self.manager('"%s"' % bat).startable("comfyui"))

    def test_two_failed_starts_close_it_for_ten_minutes(self):
        """یک شکست هنوز فرصت دارد؛ دو شکستِ پشتِ هم ⇒ ده دقیقه بسته، بعد دوباره باز."""
        m = self.manager("comfyui")
        m._start_failed("comfyui")
        self.assertTrue(m.startable("comfyui"))
        m._start_failed("comfyui")
        self.assertFalse(m.startable("comfyui"))
        m.start_fails["comfyui"][1] -= agent.START_RETRY_S + 1
        self.assertTrue(m.startable("comfyui"))


class MattingOnTheCardTests(unittest.TestCase):
    """۲٫۵۳: BiRefNet روی کارتِ ۱۲ گیگی باید روی کارت بماند و اگر برگشت، دلیلش گفته شود."""

    def test_the_heavy_model_opens_without_graph_fusion_and_a_fallback_says_why(self):
        """onnxruntime ِ ساختگی: گزینهٔ DML فقط برای مدلِ سنگین، و پیامِ کمبودِ حافظه در note."""
        import types

        import photo_matting as pm
        seen = []

        class Opts:
            """جای SessionOptions."""
            def add_session_config_entry(self, k, v):
                """گزینه‌ها را نگه می‌دارد."""
                seen.append((k, v))

        class Sess:
            """جای InferenceSession: روی کارت کمبودِ حافظه می‌دهد، روی پردازنده جواب."""
            def __init__(self, path, sess_options=None, providers=None):
                """زنجیرهٔ provider را نگه می‌دارد."""
                self.p = providers

            def get_providers(self):
                """نامِ providerها."""
                return self.p

            def run(self, names, feed):
                """اجرای مدل."""
                if self.p[0] != "CPUExecutionProvider":
                    raise RuntimeError("8007000E Not enough memory resources are available")
                return ["out"]

        ort = types.SimpleNamespace(SessionOptions=Opts, InferenceSession=Sess, ExecutionMode=types.SimpleNamespace(ORT_SEQUENTIAL=0),
                                    get_available_providers=lambda: ["DmlExecutionProvider", "CPUExecutionProvider"])
        for key, want in (("isnet", []), ("birefnet-lite", [("ep.dml.disable_graph_fusion", "1")])):
            del seen[:]
            m = pm.Matter.__new__(pm.Matter)
            m.ort, m.np, m.spec, m.threads, m.path, m.note = ort, None, pm.MODELS[key], 0, "x", ""
            m.sess = m._open("x", "auto")
            m.provider = m.sess.get_providers()[0]
            self.assertEqual(seen, want)
            self.assertEqual(m.provider, "DmlExecutionProvider")
        m._feed = lambda rgb: {}
        m._post = lambda out: types.SimpleNamespace(shape=(2, 2))
        m.predict(types.SimpleNamespace(shape=(2, 2, 3)))
        self.assertEqual(m.provider, "CPUExecutionProvider")
        self.assertIn("memory", m.note)


if __name__ == "__main__":
    unittest.main()
