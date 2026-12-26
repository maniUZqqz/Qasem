"""دو سیستمِ پردازش و قطعِ برق (پرسشِ مالک، ۱۴۰۵/۱۰/۰۵): «برق رفت، آن که برق دارد کار کند و برق آمد چیزی از دست نرود».

همان سناریوی واقعی با دو گرهٔ ساختگی: تقسیمِ کار، افتادنِ یکی وسطِ کار، برداشتنِ همان کار توسطِ دیگری، برگشتنِ سیستمِ اول و خاموشیِ هر دو.
"""
import tempfile
from datetime import timedelta
from pathlib import Path

from django.test import TestCase, override_settings
from django.utils import timezone

from . import services as SV
from .models import ComputeJob, ComputeNode
from .tests_queue import OLD, node

TMP = tempfile.mkdtemp(prefix="nm-compute-two-pcs-")


def power(n, on):
    """برقِ یک سیستم: روشن ⇒ همین حالا ضربان داد؛ خاموش ⇒ نیم ساعت است خبری نیست و کارهایش هم ساکت‌اند."""
    ComputeNode.objects.filter(pk=n.pk).update(last_seen=timezone.now() if on else OLD())
    if not on:
        ComputeJob.objects.filter(node=n).update(heartbeat_at=timezone.now() - timedelta(minutes=30))
    n.refresh_from_db()


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True)
class TwoPcPowerTests(TestCase):
    """هیچ کاری با رفتن و آمدنِ برق گم، دوباره‌کاری یا «ناموفق» نمی‌شود."""

    def setUp(self):
        """دو سیستمِ روشن با توانِ یکسان."""
        self.a, self.b = node("pc-a", online=True), node("pc-b", online=True)

    def test_both_pcs_share_the_work(self):
        """هر سیستم کارِ خودش را می‌گیرد؛ یک کار هرگز به هر دو داده نمی‌شود."""
        jobs = {SV.enqueue_durable("photo.edit", {"n": i}).pk for i in range(4)}
        got = [SV.claim(n).pk for n in (self.a, self.b, self.a, self.b)]
        self.assertEqual(set(got), jobs)
        self.assertIsNone(SV.claim(self.a))

    def test_the_pc_with_power_finishes_the_job_of_the_pc_without(self):
        """برقِ pc-a وسطِ کار می‌رود ⇒ pc-b همان کار را برمی‌دارد و تمام می‌کند؛ تلاشی نمی‌سوزد. pc-a برگشت ⇒ نتیجهٔ دیرِ آن کارِ تمام‌شده را خراب نمی‌کند."""
        job = SV.enqueue_durable("photo.edit", {"x": 1})
        self.assertEqual(SV.claim(self.a).pk, job.pk)
        power(self.a, False)
        self.assertEqual(SV.claim(self.b).pk, job.pk)
        job.refresh_from_db()
        self.assertEqual((job.node_id, job.attempts, job.lost_count), (self.b.pk, 1, 1))
        power(self.a, True)
        self.assertFalse(SV.adopt_orphan(job, self.a))                 # کار دستِ pc-b است
        self.assertIsNone(SV.claim(self.a))
        (SV.job_root(job) / "outputs").mkdir(parents=True, exist_ok=True)
        SV.finish(job, self.b, True)
        job.refresh_from_db()
        self.assertEqual(job.state, "COMPLETED")
        self.assertFalse(SV.adopt_orphan(job, self.a))

    def test_a_job_only_one_pc_can_do_waits_for_that_pc(self):
        """سیستمِ روشن برنامهٔ لازم را ندارد ⇒ کار نه ناموفق می‌شود نه به آن داده؛ با آمدنِ برقِ سیستمِ توانا ادامه می‌یابد."""
        ComputeNode.objects.filter(pk=self.b.pk).update(capabilities={"photo": True, "ollama": True})
        self.b.refresh_from_db()
        job = SV.enqueue_durable("comfy.graph", {"graph": {"1": {}}})
        SV.claim(self.a)
        power(self.a, False)
        self.assertIsNone(SV.claim(self.b))
        job.refresh_from_db()
        self.assertEqual(job.state, "QUEUED")
        power(self.a, True)
        self.assertEqual(SV.claim(self.a).pk, job.pk)

    def test_both_off_for_days_then_everything_runs(self):
        """هر دو خاموش: کارها (حتی پس از پنج روز) در صف می‌مانند و با اولین سیستمی که روشن شد به همان ترتیب اجرا می‌شوند."""
        jobs = [SV.enqueue_durable("photo.edit", {"n": i}).pk for i in range(3)]
        self.assertEqual(SV.claim(self.a).pk, jobs[0])
        power(self.a, False)
        power(self.b, False)
        ComputeJob.objects.filter(pk__in=jobs).update(created_at=timezone.now() - timedelta(days=5), job_ref=77)      # کارِ واقعی صاحب دارد
        SV.requeue_stale()
        SV.expire_overdue(force=True)
        self.assertEqual(set(ComputeJob.objects.values_list("state", flat=True)), {"QUEUED"})
        power(self.b, True)
        self.assertEqual({SV.claim(self.b).pk for _ in jobs}, set(jobs))
