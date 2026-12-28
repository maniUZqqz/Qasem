"""آزمونِ کارِ لب‌خوانیِ گره با موتورِ ساختگی: فهرستِ کمبودها، خطِ فرمان، صحنهٔ بی‌صورت، خطای همهٔ صحنه‌ها، و قاعدهٔ دانلود."""
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import lipsync_jobs as J  # noqa: E402

ENGINE = '''import json, sys
rows = []
for i, a in enumerate(sys.argv):
    if a == "--pair":
        video, audio, out = sys.argv[i + 1:i + 4]
        print("NMPROGRESS 0.5 1/1 x", flush=True)
        if "noface" in video: rows.append({"frames": 10, "faces": 0})
        elif "bad" in video: rows.append({"error": "boom"})
        else:
            open(out, "wb").write(b"mp4"); rows.append({"frames": 10, "faces": 10})
print("NMRESULT " + json.dumps(rows))
'''


class Err(Exception):
    def __init__(self, text, retryable=True):
        super().__init__(text)
        self.retryable = retryable


class Lipsync(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.agent = types.SimpleNamespace(DATA=self.d.name, JobError=Err, Cancelled=KeyboardInterrupt, MANAGER=None)
        import edit_render
        found = mock.patch.object(edit_render, "ffmpeg_exe", return_value="C:/kit/ffmpeg.exe")
        self.ffmpeg = found.start()
        self.addCleanup(found.stop)
        self.engine = os.path.join(self.d.name, "engine.py")
        with open(self.engine, "w", encoding="utf-8") as f:
            f.write(ENGINE)

    def job(self, *videos, **more):
        for v in videos:
            for name in (v, v + ".wav"):
                open(os.path.join(self.d.name, name), "wb").close()
        return types.SimpleNamespace(payload={"pairs": [[v, v + ".wav"] for v in videos], **more}, dir=self.d.name, cancelled=False, timeout_s=600,
                                     input_path=lambda n: os.path.join(self.d.name, n) if os.path.isfile(os.path.join(self.d.name, n)) else None,
                                     out=lambda n: os.path.join(self.d.name, n), progress=lambda *a: None)

    def run_it(self, job):
        with mock.patch.object(J, "missing", return_value=[]), mock.patch.object(J, "ENGINE", self.engine), \
                mock.patch.object(J, "python_of", return_value=sys.executable), mock.patch.object(J, "_free_card", return_value=[]):
            return J.run(job, self.agent)

    def test_a_scene_without_a_face_is_not_an_error(self):
        got = self.run_it(self.job("noface.mp4", "a.mp4"))
        self.assertEqual([r["file"] for r in got["scenes"]], ["", "lips_1.mp4"])
        self.assertEqual(got["primary"], "lips_1.mp4")

    def test_one_broken_scene_does_not_stop_the_others_but_all_broken_is_an_error(self):
        self.assertEqual([bool(r.get("error")) for r in self.run_it(self.job("bad.mp4", "a.mp4"))["scenes"]], [True, False])
        with self.assertRaisesRegex(Err, "boom"):
            self.run_it(self.job("bad.mp4"))

    def test_a_missing_model_says_downloading_and_keeps_the_job(self):
        with self.assertRaisesRegex(Err, "^DOWNLOADING") as c:
            J.run(self.job("a.mp4"), self.agent)
        self.assertTrue(c.exception.retryable)
        self.assertEqual(J.missing(self.d.name), ["latentsync_unet", "whisper/tiny.pt", "vae", "venvs/lipsync"])

    def test_the_engine_gets_the_ffmpeg_of_this_computer(self):
        """نامِ خالیِ «ffmpeg» روی سیستمی که آن را در PATH ندارد همهٔ لب‌خوانی‌ها را می‌انداخت (سیستمِ پردازش، ۱۴۰۵/۱۰/۰۷)."""
        with open(self.engine, "w", encoding="utf-8") as f:
            f.write("import json, sys; print('NMRESULT ' + json.dumps([{'faces': 0, 'ff': sys.argv[sys.argv.index('--ffmpeg') + 1]}]))")
        self.assertEqual(self.run_it(self.job("a.mp4"))["scenes"][0]["ff"], "C:/kit/ffmpeg.exe")
        self.ffmpeg.return_value = None
        with self.assertRaisesRegex(Err, "ffmpeg") as c:
            self.run_it(self.job("a.mp4"))
        self.assertFalse(c.exception.retryable)

    def test_numbers_stay_in_range(self):
        cmd = J.command("py", "D", [("v", "a")], ["o"], {"steps": 900, "guidance": "x"}, "ff")
        self.assertEqual(cmd[cmd.index("--steps") + 1], "50")
        self.assertEqual(cmd[cmd.index("--guidance") + 1], "2.0")

    def test_the_selftest_needs_no_video_and_fails_loudly(self):
        """آزمونِ خودکار: بی ویدیو `--selftest` می‌رود، گزارش در selftest.json می‌ماند و نتیجهٔ بد خطا می‌شود."""
        self.assertEqual(J.command("py", "D", [], [], {}, "ff")[-1], "--selftest")
        for ok in (True, False):
            with open(self.engine, "w", encoding="utf-8") as f:
                f.write("import json; print('NMRESULT ' + json.dumps([{'ok': %s, 'checks': [], 'vram_gb': 6.1}]))" % ok)
            job = self.job()
            job.payload = {"selftest": True}
            if ok:
                self.assertEqual(self.run_it(job)["vram_gb"], 6.1)
                with open(os.path.join(self.d.name, "selftest.json"), encoding="utf-8") as f:
                    self.assertTrue(json.load(f)["ok"])
            else:
                with self.assertRaisesRegex(Err, "selftest failed"):
                    self.run_it(job)

    def test_the_models_never_start_by_themselves(self):
        """قاعدهٔ «دستی»: نصبِ نخست هم باید منتظر بماند (سیستمِ دوم با اینترنتِ گوشی کار می‌کند)."""
        with open(os.path.join(HERE, "requirements.d", "lipsync.json"), encoding="utf-8") as f:
            spec = json.load(f)
        self.assertTrue(spec["respect_window"])
        self.assertTrue(all(i.get("big") for i in spec["items"] if i["type"] in ("pip", "files")))


if __name__ == "__main__":
    unittest.main()
