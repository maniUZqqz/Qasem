"""آزمون‌های motion_jobs.py (عامل): نصب‌کنندهٔ خودکارِ ابزارِ موشن و کارِ motion.render؛ بی‌شبکه، بی‌ویندوز و بی‌GPU (با جانشین‌های ساختگی).

motion_jobs.py (agent): the automatic, idempotent installer of the motion studio toolchain and the `motion.render` handler.

    python -m unittest tests/test_motion_jobs.py        (from the processing folder)

No network, no Windows, no GPU: downloads and the renderer are replaced by fakes (motion_jobs.HOOKS); the data folder is a temp dir.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROC = os.path.dirname(HERE)
sys.path.insert(0, PROC)
import motion_jobs as mj  # noqa: E402


class FakeAgent:
    """کلاسِ «FakeAgent»

    متدها: log, warn, download_allowed, seconds_until_window.
    """
    def __init__(self, data, window_ok=True):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.DATA = data
        self.CONFIG = {"site": "https://site.example", "token": "t"}
        self.window_ok = window_ok
        self.logs = []

    def log(self, m, level="INFO"):
        """تابعِ کمکیِ آزمون: لاگ (متدِ «log»)"""
        self.logs.append(m)

    def warn(self, m):
        """تابعِ کمکیِ آزمون: تابعِ «warn»"""
        self.logs.append("WARN " + m)

    def download_allowed(self, now=None, window=None):
        """تابعِ کمکیِ آزمون: دانلودِ «allowed»"""
        return self.window_ok

    def seconds_until_window(self, now=None, window=None):
        """تابعِ کمکیِ آزمون: تابعِ «seconds until window»"""
        return 0 if self.window_ok else 3600


class JobError(RuntimeError):
    """استثناءِ «JobError»"""
    def __init__(self, message, retryable=True):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        super().__init__(message)
        self.retryable = retryable


class FakeJob:
    """کلاسِ «FakeJob»

    متدها: out, progress.
    """
    def __init__(self, work, payload, uid="abc123"):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.uid, self.payload, self.timeout_s, self.cancelled = uid, payload, 600, False
        self.dir = os.path.join(work, uid)
        self.inputs = os.path.join(self.dir, "inputs")
        self.outputs = os.path.join(self.dir, "outputs")
        os.makedirs(self.inputs, exist_ok=True)
        os.makedirs(self.outputs, exist_ok=True)
        self.calls = []

    def out(self, name):
        """تابعِ کمکیِ آزمون: تابعِ «out»"""
        return os.path.join(self.outputs, os.path.basename(name))

    def progress(self, fraction, message="", meta=None):
        """تابعِ کمکیِ آزمون: تابعِ «progress»"""
        self.calls.append((round(fraction, 3), message))


def make_zip(path, files):
    """تابعِ کمکیِ آزمون: ساختنِ «zip»"""
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)


class Site:
    """آینهٔ ساختگیِ فایل‌های سایت + fetch ای که از آن کپی می‌کند و دفعه‌ها را می‌شمارد.

    The site's mirror folder + a fetch() that copies from it and counts."""

    def __init__(self, root, version="v1"):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.root = root
        self.calls = []
        self.fail = set()
        self.publish(version)

    def publish(self, version, features=None):
        """تابعِ کمکیِ آزمون: انتشار (متدِ «publish»)"""
        make_zip(os.path.join(self.root, "node.zip"), {"node-v20-win-x64/node.exe": "NODE", "node-v20-win-x64/LICENSE": "MIT"})
        pack = {"render.mjs": "// render " + version, "bundle/index.html": "<html>", "node_modules/x/index.js": "1"}
        if features is not None:
            pack["FEATURES"] = "\n".join(features) + "\n"
        make_zip(os.path.join(self.root, "pack-%s.zip" % version), pack)
        make_zip(os.path.join(self.root, "chrome.zip"), {"chrome-headless-shell-win64/chrome-headless-shell.exe": "CHROME"})
        m = {"version": version,
             "pack": {"name": "pack-%s.zip" % version, "size": 1, "sha256": "x"},
             "node": {"name": "node.zip", "size": 1, "sha256": "n" + version},
             "browser": {"name": "chrome.zip", "size": 1, "sha256": "bb"}}
        with open(os.path.join(self.root, "nm-motion-pack.json"), "w") as fh:
            json.dump(m, fh)

    def fetch(self, name, dest, size, sha256):
        """تابعِ کمکیِ آزمون: دریافت (متدِ «fetch»)"""
        self.calls.append(name)
        if name in self.fail:
            raise mj.MotionError("fake download failure of " + name)
        shutil.copyfile(os.path.join(self.root, name), dest)
        return "downloaded"


class MotionBase(unittest.TestCase):
    """مجموعه آزمون‌های «MotionBase» (0 تست)"""
    def setUp(self):
        """آماده‌سازیِ دادهٔ آزمون پیش از هر تست"""
        self.tmp = tempfile.mkdtemp(prefix="nm-motion-test-")
        self.data = os.path.join(self.tmp, "data")
        self.mirror = os.path.join(self.tmp, "mirror")
        os.makedirs(self.data)
        os.makedirs(self.mirror)
        self.agent = FakeAgent(self.data)
        self.site = Site(self.mirror)
        self.saved = (dict(mj.HOOKS), dict(mj._STATE), mj.IS_WIN, dict(mj._THREAD), mj._JOBS["n"], dict(mj._AGENT))
        mj.IS_WIN = True                   # so the fake zips' *.exe names are the ones looked for
        mj.HOOKS["fetch"] = self.site.fetch
        self.renders = []
        mj.HOOKS["run"] = self.fake_run
        mj._STATE.update({"state": "checking", "step": "", "progress": 0.0, "message": "", "error": "", "pack_version": "", "node": "", "browser": "", "gl": "", "tested_at": ""})
        mj._THREAD.update({"t": None, "busy": False})
        mj._JOBS["n"] = 0
        mj._AGENT["mod"] = self.agent
        self.gpu = False
        self._has_gpu = mj.has_gpu
        mj.has_gpu = lambda: self.gpu
        self.fail_gl = set()
        self.fail_color = set()

    def tearDown(self):
        """پاک‌سازی پس از هر تست"""
        mj.HOOKS.update(self.saved[0])
        mj._STATE.clear()
        mj._STATE.update(self.saved[1])
        mj.IS_WIN = self.saved[2]
        mj._THREAD.update(self.saved[3])
        mj._JOBS["n"] = self.saved[4]
        mj._AGENT.update(self.saved[5])
        mj.has_gpu = self._has_gpu
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake_run(self, p, job_file, timeout, on_event=None, cancelled=None):
        """تابعِ کمکیِ آزمون: اجرایِ «fake»"""
        with open(job_file, encoding="utf-8") as fh:
            job = json.load(fh)
        self.renders.append(job)
        if job.get("gl") in self.fail_gl:
            return {}, "gpu backend failed"
        if job.get("color_space") in self.fail_color:
            return {}, "zscale filter missing"
        if cancelled and cancelled():
            return {}, "cancelled"
        os.makedirs(os.path.dirname(job["out"]), exist_ok=True)
        with open(job["out"], "wb") as fh:
            fh.write(b"X" * 2000)
        if on_event:
            on_event({"ev": "progress", "progress": 0.5, "rendered": 45, "total": 90})
            on_event({"ev": "progress", "progress": 1.0, "stage": "encoding", "rendered": 90, "total": 90})
        return {"ev": "done", "out": job["out"], "bytes": 2000, "width": 540, "height": 960, "fps": 30, "frames": 90}, ""


class ValidatePayload(MotionBase):
    """کلاسِ «ValidatePayload»

    متدها: test_template_ok, test_unknown_key_rejected_not_retryable, test_bad_values,
    test_user_code_needs_factory_and_size, test_still.
    """
    def test_template_ok(self):
        """آزمون: «template ok»"""
        out = mj.validate_payload({"composition": "Template", "props": {"spec": {"style": "x"}}, "scale": 0.5, "crf": 20, "title": "t", "render_id": 3})
        self.assertEqual(out["composition"], "Template")
        self.assertEqual(out["scale"], 0.5)
        self.assertLessEqual(out["max_seconds"], mj.MAX_SECONDS)

    def test_unknown_key_rejected_not_retryable(self):
        """آزمون: «unknown key rejected not retryable»"""
        with self.assertRaises(mj.MotionError) as cm:
            mj.validate_payload({"composition": "Template", "props": {}, "cmd": "calc.exe"})
        self.assertFalse(cm.exception.retryable)

    def test_bad_values(self):
        """آزمون: «bad values»"""
        for bad in ({"composition": "Evil"}, {"composition": "Template", "props": []}, {"scale": 3}, {"scale": 0.01}, {"crf": 3}, {"scale": "x"}, "nope"):
            with self.assertRaises(mj.MotionError):
                mj.validate_payload(bad)

    def test_user_code_needs_factory_and_size(self):
        """آزمون: «user code needs factory and size»"""
        with self.assertRaises(mj.MotionError):
            mj.validate_payload({"composition": "User", "user_js": "alert(1)"})
        with self.assertRaises(mj.MotionError):
            mj.validate_payload({"composition": "User", "user_js": "window.__NM_USER_FACTORY=1;" + "x" * mj.MAX_USER_JS})
        ok = mj.validate_payload({"composition": "User", "user_js": "window.__NM_USER_FACTORY=function(){};"})
        self.assertIn("user_js", ok)

    def test_still(self):
        """آزمون: «still»"""
        self.assertEqual(mj.validate_payload({"composition": "Template", "props": {}, "still": 5})["still"], 5)


class Installer(MotionBase):
    """کلاسِ «Installer»

    متدها: test_first_install_then_idempotent, test_survives_a_restart_without_downloading_again,
    test_new_package_is_fetched_only_when_the_site_publishes_it,
    test_browser_download_failure_falls_back_to_edge,
    test_failure_is_reported_in_persian_and_retried_later,
    test_small_downloads_never_wait_for_the_night_window,
    test_a_big_package_waits_for_the_download_window_unless_somebody_waits,
    test_gpu_backend_is_tried_first_then_software,
    test_the_encoder_is_proven_with_real_video_and_falls_back_on_colour_handling,
    test_an_encoder_that_cannot_encode_fails_the_install_with_a_reason (+2).
    """
    def test_first_install_then_idempotent(self):
        """آزمون: «first install then idempotent»"""
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "ready", st)
        self.assertEqual(sorted(self.site.calls), sorted(["nm-motion-pack.json", "node.zip", "pack-v1.zip", "chrome.zip"]))
        p = mj.paths(self.agent)
        self.assertTrue(os.path.isfile(p["node"]))                  # flattened: node/node.exe (not node/node-v20-win-x64/node.exe)
        self.assertTrue(os.path.isfile(p["render"]))
        self.assertTrue(os.path.isdir(p["bundle"]))
        self.assertEqual(st["gl"], "swangle")
        self.assertEqual(len(self.renders), 2)                       # the smoke test: ONE small still (GL) + ONE small real video (encoder)
        self.assertTrue(self.renders[0]["still"] >= 0 and self.renders[0]["scale"] <= 0.5)
        self.assertNotIn("still", self.renders[1])
        self.site.calls.clear()
        self.renders.clear()
        again = mj.install(self.agent)                               # a node that is ready only re-reads the manifest
        self.assertEqual(again["state"], "ready")
        self.assertEqual(self.site.calls, ["nm-motion-pack.json"])
        self.assertEqual(self.renders, [])

    def test_the_smoke_still_asks_for_png_and_never_sends_a_jpeg_quality(self):
        """آزمون (sweep4): آزمونِ رندرِ گره یک تصویرِ PNG می‌خواهد و هیچ jpeg_quality ای نمی‌فرستد — Remotion آن را با imageFormat غیرِ jpeg رد می‌کند
        («You can only pass the `quality` option if `imageFormat` is 'jpeg'»؛ ۱۴ کارِ موشن به‌خاطرش در صف ماندند). اصلاحِ اصلی در render.mjs (frameFormat) است."""
        mj.install(self.agent)
        still, video = self.renders[0], self.renders[1]
        self.assertEqual(still["image_format"], "png")
        self.assertNotIn("jpeg_quality", still)
        self.assertNotIn("jpeg_quality", video)
        self.assertNotIn("video_image_format", video, "ویدیو با فرمتِ پیش‌فرضِ render.mjs (jpeg) ساخته می‌شود")

    def test_survives_a_restart_without_downloading_again(self):
        """آزمون: «survives a restart without downloading again»"""
        mj.install(self.agent)
        self.site.calls.clear()
        mj._STATE.update({"state": "checking", "pack_version": ""})   # new process: nothing in memory
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "ready")
        self.assertEqual(self.site.calls, ["nm-motion-pack.json"], "node, pack and browser are already there (markers match)")

    def test_new_package_is_fetched_only_when_the_site_publishes_it(self):
        """آزمون: «new package is fetched only when the site publishes it»"""
        mj.install(self.agent)
        self.site.calls.clear()
        self.site.publish("v2")
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "ready")
        self.assertEqual(st["pack_version"], "v2")
        self.assertIn("pack-v2.zip", self.site.calls)
        self.assertNotIn("chrome.zip", self.site.calls)              # the browser did not change

    def test_browser_download_failure_falls_back_to_edge(self):
        """آزمون: «browser download failure falls back to edge»"""
        edge = os.path.join(self.tmp, "msedge.exe")
        open(edge, "w").close()
        self.site.fail.add("chrome.zip")
        orig = mj.edge_path
        mj.edge_path = lambda: edge
        try:
            st = mj.install(self.agent)
        finally:
            mj.edge_path = orig
        self.assertEqual(st["state"], "ready", st)
        self.assertEqual(st["browser"], edge)
        self.assertEqual(st["chrome_mode"], "chrome-for-testing")

    def test_failure_is_reported_in_persian_and_retried_later(self):
        """آزمون: «failure is reported in persian and retried later»"""
        self.site.fail.add("pack-v1.zip")
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "failed")
        self.assertIn("pack-v1.zip", st["error"])
        self.site.fail.clear()
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "ready")

    def test_small_downloads_never_wait_for_the_night_window(self):
        """آزمون: دانلودهای زیرِ ۲۰۰ مگابایت منتظرِ بازهٔ شبانه نمی‌مانند (نصب‌کننده خودش شروع می‌کند).

        The whole pack is ~170 MB: like bootstrap.py, only >= 200 MB items wait for the window. A queued render is never claimed by a node
        that is not ready, so the installer must start by itself (the owner: «turn the node on and it works»)."""
        self.agent.window_ok = False
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "ready", st)

    def test_a_big_package_waits_for_the_download_window_unless_somebody_waits(self):
        """آزمون: «a big package waits for the download window unless somebody waits»"""
        self.agent.window_ok = False
        mp = os.path.join(self.mirror, "nm-motion-pack.json")
        with open(mp) as fh:
            m = json.load(fh)
        m["browser"]["size"] = 300 << 20
        with open(mp, "w") as fh:
            json.dump(m, fh)
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "waiting")
        self.assertEqual(self.site.calls, ["nm-motion-pack.json"])        # only the tiny manifest was read
        st = mj.install(self.agent, exempt=True)
        self.assertEqual(st["state"], "ready")

    def test_gpu_backend_is_tried_first_then_software(self):
        """آزمون: «gpu backend is tried first then software»"""
        self.gpu = True
        self.fail_gl = {"angle"}
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "ready")
        self.assertEqual(st["gl"], "swangle")
        self.assertEqual([r["gl"] for r in self.renders if "still" in r], ["angle", "swangle"])
        mj._STATE.update({"state": "checking", "pack_version": "", "tested_at": ""})
        self.fail_gl = set()
        self.renders.clear()
        st = mj.install(self.agent)
        self.assertEqual(st["gl"], "angle")
        self.assertTrue(st["gpu"])

    def test_the_encoder_is_proven_with_real_video_and_falls_back_on_colour_handling(self):
        """آزمون: «the encoder is proven with real video and falls back on colour handling»"""
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "ready")
        self.assertEqual(st["color_space"], "bt709")
        videos = [r for r in self.renders if str(r["out"]).endswith(".mp4")]
        self.assertEqual(len(videos), 1)
        self.assertTrue(videos[0]["scale"] <= 0.5 and "still" not in videos[0])
        mj._STATE.update({"state": "checking", "pack_version": "", "tested_at": ""})
        self.fail_color = {"bt709"}
        st = mj.install(self.agent)
        self.assertEqual((st["state"], st["color_space"]), ("ready", "default"))

    def test_an_encoder_that_cannot_encode_fails_the_install_with_a_reason(self):
        """آزمون: «an encoder that cannot encode fails the install with a reason»"""
        self.fail_color = {"bt709", "default"}
        st = mj.install(self.agent)
        self.assertEqual(st["state"], "failed")
        self.assertIn("کدگذاری", st["error"])

    def test_zip_slip_is_refused(self):
        """آزمون: «zip slip is refused»"""
        bad = os.path.join(self.tmp, "bad.zip")
        make_zip(bad, {"../evil.txt": "x"})
        with self.assertRaises(mj.MotionError):
            mj._safe_extract(bad, os.path.join(self.tmp, "out"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "evil.txt")))

    def test_no_install_while_a_render_runs(self):
        """آزمون: «no install while a render runs»"""
        mj.install(self.agent)
        self.site.publish("v2")
        self.site.calls.clear()
        mj._JOBS["n"] = 1
        st = mj.install(self.agent)
        self.assertEqual(st["pack_version"], "v1")
        self.assertEqual(self.site.calls, [])


class Caps(MotionBase):
    """کلاسِ «Caps»

    متدها: test_disabled, test_caps_start_the_installer_once, test_register,
    test_register_puts_the_feature_into_every_heartbeat_once.
    """
    def test_disabled(self):
        """آزمون: «disabled»"""
        os.environ["NM_MOTION"] = "0"
        try:
            c = mj.caps(self.agent)
        finally:
            del os.environ["NM_MOTION"]
        self.assertFalse(c["motion_render"])
        self.assertEqual(c["motion"]["state"], "disabled")

    def test_caps_start_the_installer_once(self):
        """آزمون: «caps start the installer once»"""
        started = []
        orig = mj.start_background
        mj.start_background = lambda agent=None: started.append(1) or mj._THREAD.update({"t": object()})
        try:
            c1 = mj.caps(self.agent)
            c2 = mj.caps(self.agent)
        finally:
            mj.start_background = orig
        self.assertTrue(c1["motion_render"])
        self.assertEqual(c1["motion"]["state"], "checking")
        self.assertEqual(len(started), 1)
        self.assertIn("progress", c2["motion"])

    def test_register(self):
        """آزمون: «register»"""
        handlers = {}
        mj.register(handlers, self.agent)
        self.assertIn("motion.render", handlers)

    def test_register_puts_the_feature_into_every_heartbeat_once(self):
        """آزمون: agent.py یک بار ثبت می‌کند و کلیدهای این ویژگی در هر heartbeat یک بار می‌آیند.

        agent.py makes ONE call; the heartbeat keys come from a wrapper around Capabilities.probe (like multiangle_jobs.py)."""
        class Capabilities:
            """کلاسِ «Capabilities»

            متدها: probe.
            """
            def probe(self):
                """تابعِ کمکیِ آزمون: سنجش (متدِ «probe»)"""
                self.cache = {"agent": "2.99", "kinds": ["echo"]}
                return self.cache

        agent = FakeAgent(self.data)
        agent.Capabilities = Capabilities
        started = []
        orig = mj.start_background
        mj.start_background = lambda a=None: started.append(1) or mj._THREAD.update({"t": object()})
        try:
            handlers = {}
            mj.register(handlers, agent)
            mj.register(handlers, agent)                                    # a second call must not wrap twice
            c = Capabilities()
            out = c.probe()
            same = out is c.cache                                           # the agent hashes cache: the wrapper changes that same dict
            out2 = c.probe()
        finally:
            mj.start_background = orig
        self.assertTrue(out["motion_render"])
        self.assertIn("state", out["motion"])
        self.assertEqual(out["agent"], "2.99")
        self.assertTrue(same)
        self.assertEqual(len(started), 1)
        self.assertTrue(out2["motion_render"])


class Run(MotionBase):
    """کلاسِ «Run»

    متدها: setUp, job, test_render_happy_path_installs_first_and_answers_out_mp4,
    test_user_code_is_written_to_a_file_not_inlined, test_gpu_failure_retries_on_software,
    test_gpu_render_reports_the_card, test_invalid_payload_is_a_final_error,
    test_install_failure_makes_the_job_fail_with_a_reason, test_cancel, test_still.
    """
    def setUp(self):
        """آماده‌سازیِ دادهٔ آزمون پیش از هر تست"""
        super().setUp()
        self.agent.JobError = JobError
        self.work = os.path.join(self.tmp, "work")

    def job(self, **payload):
        """تابعِ کمکیِ آزمون: تابعِ «job»"""
        base = {"composition": "Template", "props": {"spec": {"style": "flat-vector"}}, "scale": 0.5}
        base.update(payload)
        return FakeJob(self.work, base)

    def test_render_happy_path_installs_first_and_answers_out_mp4(self):
        """آزمون: «render happy path installs first and answers out mp 4»"""
        j = self.job()
        meta = mj.run(j, self.agent)
        self.assertEqual(meta["primary"], "out.mp4")
        self.assertTrue(os.path.isfile(j.out("out.mp4")))
        self.assertTrue(os.path.isfile(j.out("motion-render.json")))
        self.assertEqual(meta["frames"], 90)
        self.assertEqual(meta["device"], "cpu", "no usable video card in this fake => the self-test must be able to tell")
        self.assertIn("software", meta["device_note"])
        self.assertTrue(any("کارتِ گرافیک" in m or "کدگذاری" in m for _p, m in j.calls))
        self.assertTrue(all(0 <= p <= 0.98 for p, _m in j.calls))
        job_json = self.renders[-1]
        self.assertEqual(job_json["assets_dir"], j.inputs)
        self.assertTrue(job_json["offline"])                           # nothing but localhost
        self.assertEqual(job_json["composition"], "Template")
        self.assertEqual(job_json["color_space"], "bt709", "a standard yuv420p TV-range file")
        self.assertFalse(os.path.isdir(os.path.join(mj.paths(self.agent)["jobs"], j.uid)), "the job's scratch folder is cleaned")

    def test_user_code_is_written_to_a_file_not_inlined(self):
        """آزمون: «user code is written to a file not inlined»"""
        j = self.job(composition="User", props={}, user_js="window.__NM_USER_FACTORY=function(){};")
        mj.run(j, self.agent)
        spec = self.renders[-1]
        self.assertEqual(spec["composition"], "User")
        self.assertTrue(spec["user_js"].endswith("user.js"))

    def test_gpu_failure_retries_on_software(self):
        """آزمون: «gpu failure retries on software»"""
        mj.install(self.agent)
        mj._STATE["gl"] = "angle"
        self.fail_gl = {"angle"}
        self.renders.clear()
        j = self.job()
        meta = mj.run(j, self.agent)
        self.assertEqual(meta["gl"], "swangle")
        self.assertEqual([r["gl"] for r in self.renders], ["angle", "swangle"])
        self.assertEqual(meta["device"], "cpu")

    def test_gpu_render_reports_the_card(self):
        """آزمون: «gpu render reports the card»"""
        mj.install(self.agent)
        mj._STATE["gl"] = "angle"
        meta = mj.run(self.job(), self.agent)
        self.assertEqual((meta["gl"], meta["device"]), ("angle", "gpu"))
        with open(self.job().out("motion-render.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["device"], "gpu")

    def test_invalid_payload_is_a_final_error(self):
        """آزمون: «invalid payload is a final error»"""
        j = self.job(cmd="calc")
        with self.assertRaises(JobError) as cm:
            mj.run(j, self.agent)
        self.assertFalse(cm.exception.retryable)

    def test_install_failure_makes_the_job_fail_with_a_reason(self):
        """آزمون: «install failure makes the job fail with a reason»"""
        self.site.fail.add("node.zip")
        with self.assertRaises(JobError) as cm:
            mj.run(self.job(), self.agent)
        self.assertIn("node.zip", str(cm.exception))

    def test_cancel(self):
        """آزمون: «cancel»"""
        mj.install(self.agent)
        j = self.job()
        j.cancelled = True
        with self.assertRaises(JobError) as cm:
            mj.run(j, self.agent)
        self.assertFalse(cm.exception.retryable)

    def test_still(self):
        """آزمون: «still»"""
        j = self.job(still=12)
        meta = mj.run(j, self.agent)
        self.assertEqual(meta["primary"], "out.png")


class AudioMux(Run):
    """آزمون‌های موشن ۲: سایت میکسِ نهایی (گفتار + موسیقی + افکت) را می‌سازد و گره آن را زیرِ تصویر می‌گذارد.

    Motion studio v2: the site builds the finished mix (voice + music + effects, -14 LUFS); the node lays it under the picture itself."""

    def put_audio(self, j, name="mix.m4a", data=b"A" * 4000):
        """تابعِ کمکیِ آزمون: قراردادنِ «audio»"""
        with open(os.path.join(j.inputs, name), "wb") as fh:
            fh.write(data)

    def test_validate_accepts_only_a_plain_audio_file_name(self):
        """آزمون: «validate accepts only a plain audio file name»"""
        ok = mj.validate_payload({"composition": "Template", "props": {}, "audio": {"file": "mix.m4a"}})
        self.assertEqual(ok["audio"], {"file": "mix.m4a"})
        for bad in ({"file": "../mix.m4a"}, {"file": "a/b.m4a"}, {"file": "mix.exe"}, {"file": ""}, {}, "mix.m4a", {"file": 5}, {"file": "x" * 80 + ".m4a"}):
            with self.assertRaises(mj.MotionError) as cm:
                mj.validate_payload({"composition": "Template", "props": {}, "audio": bad})
            self.assertFalse(cm.exception.retryable)

    def test_the_node_lays_the_mix_under_the_picture_with_the_packs_ffmpeg(self):
        """آزمون: «the node lays the mix under the picture with the packs ffmpeg»"""
        j = self.job(audio={"file": "mix.m4a"})
        self.put_audio(j)
        ran = []

        class R:
            """کلاسِ «R»"""
            returncode = 0
            stderr = b""

        def mux_run(cmd):
            """تابعِ کمکیِ آزمون: اجرایِ «mux»"""
            ran.append(cmd)
            with open(cmd[-1], "wb") as fh:                 # the muxed file the real ffmpeg would write
                fh.write(b"M" * 3000)
            return R()

        mj.HOOKS["ffmpeg"] = "ffmpeg-in-the-pack"
        mj.HOOKS["mux_run"] = mux_run
        meta = mj.run(j, self.agent)
        self.assertEqual(meta["audio"], "muxed")
        cmd = ran[0]
        self.assertEqual(cmd[0], "ffmpeg-in-the-pack")
        self.assertIn("-c:v", cmd)
        self.assertEqual(cmd[cmd.index("-c:v") + 1], "copy")                  # the picture is never re-encoded
        self.assertEqual(cmd[cmd.index("-c:a") + 1], "copy")                  # m4a stays AAC
        self.assertIn("-shortest", cmd)
        self.assertEqual(os.path.getsize(j.out("out.mp4")), 3000)
        self.assertFalse(os.path.exists(j.out("out.mp4") + ".av.mp4"))
        self.assertTrue(any("صدا" in m for _p, m in j.calls))

    def test_a_node_without_ffmpeg_still_returns_the_silent_video_and_says_why(self):
        """آزمون: «a node without ffmpeg still returns the silent video and says why»"""
        j = self.job(audio={"file": "mix.m4a"})
        self.put_audio(j)
        mj.HOOKS["ffmpeg"] = ""
        saved = mj.find_ffmpeg
        mj.find_ffmpeg = lambda p=None: None
        try:
            meta = mj.run(j, self.agent)
        finally:
            mj.find_ffmpeg = saved
        self.assertIn("no ffmpeg", meta["audio"])
        self.assertEqual(os.path.getsize(j.out("out.mp4")), 2000)             # the site lays the sound under it (apps/motion/services.py)

    def test_a_failing_mux_is_not_a_failed_job(self):
        """آزمون: «a failing mux is not a failed job»"""
        j = self.job(audio={"file": "mix.m4a"})
        self.put_audio(j)

        class R:
            """کلاسِ «R»"""
            returncode = 1
            stderr = b"Invalid data found"

        mj.HOOKS["ffmpeg"] = "ffmpeg"
        mj.HOOKS["mux_run"] = lambda cmd: R()
        meta = mj.run(j, self.agent)
        self.assertTrue(meta["audio"].startswith("ffmpeg failed"))
        self.assertEqual(os.path.getsize(j.out("out.mp4")), 2000)

    def test_a_missing_audio_input_is_reported(self):
        """آزمون: «a missing audio input is reported»"""
        j = self.job(audio={"file": "mix.m4a"})
        meta = mj.run(j, self.agent)
        self.assertIn("missing", meta["audio"])

    def test_no_audio_key_means_no_mux(self):
        """آزمون: «no audio key means no mux»"""
        j = self.job()
        meta = mj.run(j, self.agent)
        self.assertEqual(meta["audio"], "")

    def test_the_heartbeat_advertises_the_audio_feature(self):
        """آزمون: «the heartbeat advertises the audio feature»"""
        mj._AGENT["mod"] = self.agent
        out = mj.caps(self.agent)
        self.assertIn("audio_mux", out["motion"]["features"])

    def test_ffmpeg_is_found_inside_the_pack(self):
        """آزمون: «ffmpeg is found inside the pack»"""
        p = mj.paths(self.agent)
        d = os.path.join(p["pack_dir"], "node_modules", "@remotion", "compositor-win32-x64-msvc")
        os.makedirs(d)
        with open(os.path.join(d, "ffmpeg.exe"), "w") as fh:
            fh.write("x")
        self.assertTrue(mj.find_ffmpeg(p).endswith("ffmpeg.exe"))

    def test_the_conventional_mix_file_is_laid_under_the_picture_without_any_payload_key(self):
        """آزمون: «the conventional mix file is laid under the picture without any payload key»"""
        j = self.job()                                    # a production job: no "audio" key (an old agent would refuse an unknown key), just the input file
        self.put_audio(j)
        ran = []

        class R:
            """کلاسِ «R»"""
            returncode = 0
            stderr = b""

        def mux_run(cmd):
            """تابعِ کمکیِ آزمون: اجرایِ «mux»"""
            ran.append(cmd)
            with open(cmd[-1], "wb") as fh:
                fh.write(b"M" * 3000)
            return R()

        mj.HOOKS["ffmpeg"] = "ffmpeg"
        mj.HOOKS["mux_run"] = mux_run
        meta = mj.run(j, self.agent)
        self.assertEqual(meta["audio"], "muxed")
        self.assertEqual(len(ran), 1)


class StyleDefGuard(Run):
    """The user's own styles («سبکِ تازه») ride inside the spec as `style_def`. A pack whose engine predates that would silently draw the default
    style (a "successful" render with the wrong look), so the node refuses such a job, fetches the newest pack once, and only then renders."""

    STYLE_SPEC = {"style": "u1-mine", "style_def": {"id": "u1-mine", "palette": {}}, "scenes": []}

    def job_with_style(self):
        """تابعِ کمکیِ آزمون: تابعِ «job with style»"""
        return self.job(props={"spec": dict(self.STYLE_SPEC)})

    def test_needed_features_reads_only_the_spec(self):
        """آزمون: «needed features reads only the spec»"""
        self.assertEqual(mj.needed_features({"props": {"spec": {"style": "flat-vector"}}}), set())
        self.assertEqual(mj.needed_features({"props": {"spec": dict(self.STYLE_SPEC)}}), {"style_def"})
        self.assertEqual(mj.needed_features({"props": {}}), set())
        self.assertEqual(mj.needed_features({"props": {"spec": "x"}}), set())
        self.assertEqual(mj.needed_features(None), set())
        self.assertEqual(mj.needed_features({"props": {"spec": {"style_def": {}}}}), set())            # an empty definition is no definition

    def test_pack_features_come_from_the_file_in_the_installed_pack(self):
        """آزمون: «pack features come from the file in the installed pack»"""
        mj.install(self.agent)
        self.assertEqual(mj.pack_features(mj.paths(self.agent)), set())                                   # the v1 pack has no FEATURES: an old engine
        self.site.publish("v2", features=["style_def", "other"])
        mj._STATE.update({"state": "checking", "pack_version": ""})
        mj.install(self.agent)
        self.assertEqual(mj.pack_features(mj.paths(self.agent)), {"style_def", "other"})

    def test_the_heartbeat_advertises_the_engine_features(self):
        """آزمون: «the heartbeat advertises the engine features»"""
        self.site.publish("v1", features=["style_def"])
        mj.install(self.agent)
        c = mj.caps(self.agent)
        self.assertIn("style_def", c["motion"]["features"])
        self.assertIn("audio_mux", c["motion"]["features"])

    def test_an_old_pack_refuses_a_custom_style_job_with_a_retryable_reason(self):
        """آزمون: «an old pack refuses a custom style job with a retryable reason»"""
        mj.install(self.agent)                                                                             # v1 without FEATURES; the site has nothing newer
        self.renders.clear()
        with self.assertRaises(JobError) as cm:
            mj.run(self.job_with_style(), self.agent)
        self.assertTrue(cm.exception.retryable)
        self.assertIn("style_def", str(cm.exception))
        self.assertEqual(self.renders, [], "nothing may be drawn with an engine that ignores the style")

    def test_the_node_fetches_the_newer_pack_once_for_the_waiting_job_and_then_renders(self):
        """آزمون: «the node fetches the newer pack once for the waiting job and then renders»"""
        mj.install(self.agent)
        self.site.publish("v2", features=["style_def"])
        self.site.calls.clear()
        self.renders.clear()
        j = self.job_with_style()
        meta = mj.run(j, self.agent)
        self.assertEqual(meta["primary"], "out.mp4")
        self.assertIn("pack-v2.zip", self.site.calls)
        self.assertEqual(self.site.calls.count("pack-v2.zip"), 1)
        self.assertEqual(meta["pack"], "v2")
        self.assertEqual(meta["pack_features"], ["style_def"])
        self.assertEqual(self.renders[-1]["props"]["spec"]["style_def"]["id"], "u1-mine")
        self.assertEqual(mj.snapshot()["state"], "ready")

    def test_an_up_to_date_pack_renders_without_any_download(self):
        """آزمون: «an up to date pack renders without any download»"""
        self.site.publish("v1", features=["style_def"])
        mj.install(self.agent)
        self.site.calls.clear()
        mj.run(self.job_with_style(), self.agent)
        self.assertEqual(self.site.calls, [])

    def test_a_catalogue_style_never_waits_for_a_new_pack(self):
        """آزمون: «a catalogue style never waits for a new pack»"""
        mj.install(self.agent)                                                                             # an old pack is fine for the 96 built-in styles
        self.site.publish("v2", features=["style_def"])
        self.site.calls.clear()
        meta = mj.run(self.job(), self.agent)
        self.assertEqual(meta["pack"], "v1")
        self.assertEqual(self.site.calls, [])

    def test_never_swaps_the_pack_under_another_running_render(self):
        """آزمون: «never swaps the pack under another running render»"""
        mj.install(self.agent)
        self.site.publish("v2", features=["style_def"])
        mj._JOBS["n"] = 2                                                                                  # this job + one more: the second render runs from the same files
        self.assertFalse(mj._refresh_pack(self.agent))
        self.assertEqual(mj.snapshot()["pack_version"], "v1")


if __name__ == "__main__":
    unittest.main()
