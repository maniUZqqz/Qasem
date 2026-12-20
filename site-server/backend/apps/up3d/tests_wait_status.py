"""آزمونِ وضعیتِ یکسانِ «چرا منتظر است» در صفحهٔ کارِ سه‌بعدی (nmpolish، ۱۴۰۵/۰۹/۲۸).

ماجرا: صفحهٔ /panel/tools/3d/jobs/153 هم‌زمان می‌گفت «در صفِ سرورِ پردازش است و خودکار اجرا می‌شود» و «منتظرِ کارگر — کسی مناسب نیست»، با متن‌های
انگلیسی و رقمِ لاتین («standard»، «413 فریم، 720x1280»، «150.5 MB of 380.2 MB (39%) 17 KB/s»). حالا `waiting_info` یک `status` ِ فارسی می‌دهد که برای
مسیرِ سرورِ پردازش عیناً همان `compute.install_wait.status_fa` است، و پیام‌ها/لاگِ کار رقمِ فارسی و نامِ فارسیِ کیفیت دارند.
همهٔ داده‌ها ساختگی‌اند (نامِ گره‌ها و نشانی‌ها واقعی نیستند).
"""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: DetailFaTests، WaitStatusTests
# وابسته به: compute.install_wait، compute.models، up3d.services، up3d.api، up3d.models
from datetime import timedelta
import re

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.compute import install_wait as IW
from apps.compute.models import ComputeNode

from . import services as SV
from .models import Job, Worker

#: بخشِ فارسیِ متن نباید حرفِ لاتین داشته باشد جز این نام‌ها (نامِ گره/ابزار)
ALLOWED_LATIN = re.compile(r"GPU-NODE-\d|server-cpu|Blender[\w .()-]*|LTS|CPU|GPU|OptiX|CUDA|Cycles|\(\S*p\)")

DL = "150.5 MB of 380.2 MB (39%) 17 KB/s"


def boot(state, detail=DL, error=""):
    """گزارشِ bootstrapِ ساختگیِ گره با Blenderِ ناتمام (همان شکلِ گزارشِ واقعی). ورودی: state، detail، error؛ خروجی: dict."""
    return {"blocked_kinds": {"up3d.render": "blender-3d: %s" % state}, "features": {"blender-3d": {
        "title": "رندرِ ویدیوی سه‌بعدی روی کارت گرافیک", "state": state, "kinds": ["up3d.render"], "items": [
            {"id": "blender", "type": "archive", "title": "Blender 4.5.14 LTS (win-x64)", "state": state, "progress": 0.39,
             "detail": detail, "error": error}]}}}


def latin_left(text):
    """حرف‌های لاتینی که پس از حذفِ نام‌های مجاز در متن می‌مانند. ورودی: str؛ خروجی: str."""
    return re.sub(r"[^A-Za-z]", "", ALLOWED_LATIN.sub("", text))


class DetailFaTests(SimpleTestCase):
    """detail_fa: پیشرفتِ دانلود فارسی می‌شود و متنِ فنیِ انگلیسیِ ناشناخته به پنل نمی‌رود."""

    def test_download_progress_is_persian(self):
        """آزمون: «150.5 MB of 380.2 MB (39%) 17 KB/s» ⇒ رقمِ فارسی، واحدِ فارسی، بی حرفِ لاتین."""
        t = IW.detail_fa(DL)
        self.assertEqual(t, "۱۵۰٫۵ از ۳۸۰٫۲ مگابایت دانلود شده (۳۹٪)، ۱۷ کیلوبایت در ثانیه")
        self.assertEqual(IW.detail_fa("0 B of 1.2 GB"), "۰ بایت از ۱٫۲ گیگابایت دانلود شده")

    def test_known_and_unknown_details(self):
        """آزمون: جملهٔ آشنا فارسی می‌شود؛ متنِ انگلیسیِ ناشناخته ⇒ «»."""
        self.assertIn("ناموفق", IW.detail_fa("failed (try 2)"))
        self.assertIn("۲", IW.detail_fa("failed (try 2)"))
        self.assertEqual(IW.detail_fa("Traceback: something odd"), "")
        self.assertEqual(IW.detail_fa(None), "")

    def test_waiting_sentence_has_no_english_detail(self):
        """آزمون: جملهٔ «منتظرِ پیش‌نیاز» جزئیاتِ پیشرفت را فارسی نشان می‌دهد."""
        b = {"feature": "blender-3d", "title": "Blender", "state": "waiting", "detail": DL, "node": "GPU-NODE-1", "progress": 0.39}
        s = IW.sentence(b)
        self.assertIn("۱۵۰٫۵", s)
        self.assertNotIn("MB", s)


class WaitStatusTests(TestCase):
    """waiting_info/job_json: یک وضعیتِ فارسیِ یکسان برای هر نوعِ کار؛ مسیرِ سرورِ پردازش = همان install_wait.status_fa."""

    def setUp(self):
        """آماده‌سازی: کاربرِ کارمند، کارگرِ CPU ِ آنلاین و یک گرهٔ GPU ِ خاموش با Blenderِ نیمه‌دانلود (ساختگی)."""
        User = get_user_model()
        self.staff = User.objects.create_user(username="staff-wait", password="x", is_staff=True)
        self.client = APIClient()
        self.client.force_authenticate(user=self.staff)
        now = timezone.now()
        Worker.objects.create(name="server-cpu", last_seen=now, capabilities={"gpu": None, "cpu_count": 2, "version": "1.3.0", "mpfb": True})
        self.node = ComputeNode.objects.create(name="GPU-NODE-1", last_seen=now - timedelta(hours=4), capabilities={
            "gpu": "RTX 3060", "agent": "2.39", "kinds": ["echo", "up3d.render"], "bootstrap": boot("installing")})

    def _job(self, kind="render", profile="standard", **params):
        """کارِ بی‌کارگرِ ساختگی (owner=worker، SCENE_BUILDING). خروجی: Job."""
        return Job.objects.create(kind=kind, profile=profile, owner="worker", state="SCENE_BUILDING", params=params,
                                  frames_total=413, message="منتظرِ کارگر (413 فریم، 720x1280) — کیفیتِ «standard» کارگرِ GPU می‌خواهد")

    def test_node_queue_status_is_install_wait_status(self):
        """آزمون: گرهٔ صف‌دار خاموش ⇒ status عیناً install_wait.status_fa، فارسی، بی «کسی مناسب نیست»."""
        w = SV.waiting_info(self._job())
        self.assertEqual(w["status"], IW.status_fa("up3d.render"))
        self.assertTrue(w["status"].startswith("در صف — منتظرِ روشن شدنِ سرورِ پردازش"))
        self.assertIn("آخرین گزارشِ سرور", w["status"])
        self.assertEqual(w["tone"], "info")
        self.assertNotIn("کسی مناسب نیست", w["status"])
        self.assertEqual(latin_left(w["status"]), "", w["status"])

    def test_online_node_installing_and_failed(self):
        """آزمون: گرهٔ روشن در حالِ نصب ⇒ درصدِ فارسی؛ نصبِ ناموفق ⇒ علتِ فارسی؛ هر دو برابرِ status_fa."""
        ComputeNode.objects.filter(pk=self.node.pk).update(last_seen=timezone.now())
        w = SV.waiting_info(self._job())
        self.assertEqual(w["status"], IW.status_fa("up3d.render"))
        self.assertIn("۳۹٪", w["status"])
        caps = dict(self.node.capabilities)
        caps["bootstrap"] = boot("failed", detail="failed (try 2)", error="download failed: no progress for 15 minutes")
        ComputeNode.objects.filter(pk=self.node.pk).update(capabilities=caps)
        w = SV.waiting_info(self._job())
        self.assertIn("ناموفق بود", w["status"])
        self.assertIn("اینترنت", w["status"])
        self.assertEqual(latin_left(w["status"]), "", w["status"])

    def test_node_install_text_is_persian(self):
        """آزمون: متنِ نصبِ گره در gpu_nodes (سطرهای هشدار) رقم/واحدِ فارسی دارد، نه «MB of»."""
        st = SV.node_install_state(ComputeNode.objects.get(pk=self.node.pk))
        self.assertIn("۱۵۰٫۵ از ۳۸۰٫۲ مگابایت", st["text"])
        self.assertNotIn("MB", st["text"])

    def test_every_kind_gets_one_persian_status(self):
        """آزمون: render/export/contact/thumbnail و همهٔ حالت‌ها (بی گره، کارگرِ آماده) یک status ِ فارسی با badge و tone دارند."""
        ComputeNode.objects.all().delete()
        for kind in ("render", "export", "contact", "thumbnail"):
            for profile in ("standard", "preview"):
                w = SV.waiting_info(self._job(kind=kind, profile=profile))
                self.assertTrue(w["status"], (kind, profile))
                self.assertIn(w["tone"], ("info", "warn"))
                self.assertTrue(w["badge"])
                self.assertNotIn("کسی مناسب نیست", w["status"])
                self.assertEqual(latin_left(w["status"]), "", w["status"])
        gpu = SV.waiting_info(self._job(profile="standard"))
        if gpu["needs_gpu"]:
            self.assertIn("استاندارد", gpu["status"])
            self.assertEqual(gpu["tone"], "warn")

    def test_job_api_carries_status_and_persian_profile(self):
        """آزمون: API ِ کار status/badge و profile_label ِ فارسی را می‌دهد."""
        j = self._job()
        d = self.client.get("/api/v1/up3d/jobs/%d/" % j.pk).json()
        self.assertEqual(d["waiting"]["status"], IW.status_fa("up3d.render"))
        self.assertEqual(d["waiting"]["badge"], "در صفِ سرورِ پردازش")
        self.assertTrue(d["profile_label"].startswith("استاندارد"))
        self.assertNotRegex(d["profile_label"], r"[0-9]")

    def test_profile_title_and_digits(self):
        """آزمون: نامِ فارسیِ کیفیت با رقمِ فارسی؛ شناسهٔ ناشناخته همان می‌ماند."""
        self.assertEqual(SV.profile_title("standard"), "استاندارد (۷۲۰p)")
        self.assertEqual(SV.profile_title("no-such"), "no-such")
        self.assertEqual(SV.fa_num("413 x 720"), "۴۱۳ x ۷۲۰")
