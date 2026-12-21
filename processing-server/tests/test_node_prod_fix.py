"""آزمون‌های عاملِ ۲٫۴۷ (رفعِ کمبودهای سخت‌سازیِ تولید، ۱۴۰۵/۰۹/۳۰).

* صندوقِ خروجی: «HTTP 507» (دیسکِ سایت پر) نتیجه را نگه می‌دارد و بقیهٔ ورودی‌ها را معطل نمی‌کند؛
* node_ready.weights_complete: وزنِ ناقص (کوچک یا با .part) یعنی آماده نیست؛
* agent.audio_jobs_ready: در حالِ دانلود یا وزنِ ناقص ⇒ False (مسیریابیِ پیش‌دستانه).
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests"))
import node_ready  # noqa: E402
import outbox as ob  # noqa: E402
from test_outbox import FakeAgent, FakeSite, SiteError  # noqa: E402


class DiskFullSite(FakeSite):
    """سایتِ ساختگی که برای یک کارِ مشخص با «HTTP 507» (دیسکِ سایت پر) جواب می‌دهد."""

    def __init__(self, full_uid):
        """سازنده: full_uid = کاری که سایت جای نتیجه‌اش را ندارد."""
        super().__init__()
        self.full_uid = full_uid

    def post(self, path, data=None, timeout=60):
        """پایانِ کار؛ برای کارِ «پر» خطای ۵۰۷. ورودی: path، data؛ خروجی: dict."""
        if self.full_uid in path:
            raise SiteError("POST x -> HTTP 507 Insufficient Storage")
        return super().post(path, data, timeout)


class OutboxDiskFullTests(unittest.TestCase):
    """صندوقِ خروجی و دیسکِ پرِ سایت."""

    def setUp(self):
        """صندوقِ موقت با دو ورودیِ بی‌فایل."""
        self.tmp = tempfile.mkdtemp()
        self.agent = FakeAgent()
        self.box = ob.Outbox(os.path.join(self.tmp, "outbox"), self.agent)
        self.box.stash("aaa-full", "voice.music", True, "", {})
        self.box.stash("bbb-ok", "echo", True, "", {})

    def tearDown(self):
        """پاک کردنِ پوشهٔ موقت."""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_507_keeps_the_entry_and_reports_wait(self):
        """آزمون: ۵۰۷ ⇒ «wait» و ورودی می‌ماند (دور ریخته نمی‌شود)."""
        site = DiskFullSite("aaa-full")
        self.assertEqual(self.box.deliver(site, "aaa-full"), "wait")
        self.assertIn("aaa-full", self.box.pending())

    def test_flush_goes_on_with_the_other_entries(self):
        """آزمون: flush پشتِ ورودیِ ۵۰۷ نمی‌ایستد؛ ورودیِ بعدی تحویل می‌شود."""
        site = DiskFullSite("aaa-full")
        done, left = self.box.flush(site)
        self.assertEqual((done, left), (1, 1))
        self.assertEqual(self.box.pending(), ["aaa-full"])

    def test_a_dead_line_still_stops_the_flush(self):
        """آزمون: قطعیِ خط (غیر از ۵۰۷) مثلِ قبل flush را متوقف می‌کند."""
        site = FakeSite()
        site.down = 5
        done, left = self.box.flush(site)
        self.assertEqual((done, left), (0, 2))


class WeightsCompleteTests(unittest.TestCase):
    """node_ready.weights_complete."""

    def setUp(self):
        """پوشهٔ موقت."""
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        """پاک کردنِ پوشهٔ موقت."""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def f(self, name, size):
        """فایلی با اندازهٔ size می‌سازد. ورودی: name، size؛ خروجی: مسیر."""
        p = os.path.join(self.tmp, name)
        with open(p, "wb") as fh:
            fh.truncate(size)
        return p

    def test_cases(self):
        """آزمون: کامل ⇒ True؛ کوچک، با .part یا نبود ⇒ False؛ فایلِ غیرِ وزن فقط باید باشد."""
        good = self.f("model.safetensors", 2 << 20)
        code = self.f("api_server.py", 10)
        self.assertTrue(node_ready.weights_complete([good, code]))
        small = self.f("vae.safetensors", 100)
        self.assertFalse(node_ready.weights_complete([good, small]))
        self.f("model.safetensors.part", 5)
        self.assertFalse(node_ready.weights_complete([good]))
        self.assertFalse(node_ready.weights_complete([os.path.join(self.tmp, "missing.py")]))
        self.assertTrue(node_ready.weights_complete([]))


class AudioJobsReadyTests(unittest.TestCase):
    """agent.audio_jobs_ready (caps.audio_jobs_ready)."""

    @classmethod
    def setUpClass(cls):
        """agent را یک بار وارد می‌کند (مثلِ test_node_prod)."""
        sys.path.insert(0, os.path.join(HERE, "audio"))
        import agent

        cls.agent = agent

    def test_downloading_or_incomplete_is_not_ready(self):
        """آزمون: نصب‌شده ولی در حالِ دانلود ⇒ False؛ وزنِ ناقص ⇒ False؛ همه خوب ⇒ True؛ نصب‌نشده ⇒ False."""
        a = self.agent
        with mock.patch.object(a, "audio_installed", return_value=True), \
                mock.patch.object(a.DOWNLOADS, "downloading", return_value=True):
            self.assertFalse(a.audio_jobs_ready("music"))
        with mock.patch.object(a, "audio_installed", return_value=True), \
                mock.patch.object(a.DOWNLOADS, "downloading", return_value=False), \
                mock.patch.object(a.node_ready, "weights_complete", return_value=False):
            self.assertFalse(a.audio_jobs_ready("music"))
        with mock.patch.object(a, "audio_installed", return_value=True), \
                mock.patch.object(a.DOWNLOADS, "downloading", return_value=False), \
                mock.patch.object(a.node_ready, "weights_complete", return_value=True):
            self.assertTrue(a.audio_jobs_ready("music"))
        with mock.patch.object(a, "audio_installed", return_value=False):
            self.assertFalse(a.audio_jobs_ready("music"))


if __name__ == "__main__":
    unittest.main()
