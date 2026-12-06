"""طوفانِ تکرارِ هوش مصنوعی (۱۲/۰۵): مدلِ «شبح»، مدارِ بلندِ اعتبار، حالتِ پس‌زمینه (صف و اولویت) و استفادهٔ دوباره از کارِ در صف."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.compute import services as compute
from apps.compute.models import ComputeJob
from services.ai import background, priority


class GhostModelAndBreakerTests(TestCase):
    """«does not support generate» = مدل نیست؛ اعتبارِ تمام‌شده مدتِ بلندتری کنار می‌ماند."""

    def test_ghost_model_is_classified_as_not_installed(self):
        """خطای HTTP 400 «gemma3:12b does not support generate» ⇒ no_model (زنجیرِ مدل‌ها به مدلِ بعدی می‌رود)، نه «error»."""
        f = priority.classify(RuntimeError('HTTP 400: "gemma3:12b" does not support generate'), priority.LOCAL, "gemma3:12b")
        self.assertEqual(f.kind, "no_model")

    def test_no_credit_opens_the_breaker_for_an_hour(self):
        """۴۰۲ ⇒ مدارِ متیس دست‌کم ۶۰ دقیقه باز؛ شکستِ معمولی (timeout) همان ۵ دقیقه."""
        priority.trip(priority.METIS, priority.classify(RuntimeError("HTTP 402 insufficient credit"), priority.METIS), "m", minutes=5)
        info = priority.open_failure(priority.METIS, "m")
        self.assertIsNotNone(info)
        self.assertGreater(info["until"], timezone.now() + timedelta(minutes=55))
        priority.reset()
        priority.trip(priority.METIS, priority.classify(RuntimeError("timed out"), priority.METIS), "m", minutes=5)
        self.assertLess(priority.open_failure(priority.METIS, "m")["until"], timezone.now() + timedelta(minutes=6))


class BackgroundModeTests(TestCase):
    """پس‌زمینه: اولویتِ کمتر از تعاملی، مهلتِ صفِ بلند؛ و ``enqueue(reuse_inflight=True)`` کارِ در صفِ یکسان را دوباره صف نمی‌کند."""

    def test_priority_and_claim_timeout(self):
        """بیرون از background() ⇒ ۵۰؛ داخلش ⇒ ۸۰ و مهلتِ صف ۱۸۰۰ ثانیه."""
        self.assertEqual(background.job_priority(), background.JOB_PRIORITY_INTERACTIVE)
        self.assertFalse(background.is_background())
        with background.background():
            self.assertTrue(background.is_background())
            self.assertEqual(background.job_priority(), background.JOB_PRIORITY_BACKGROUND)
            self.assertGreater(background.job_priority(), background.JOB_PRIORITY_INTERACTIVE)
        self.assertEqual(background.claim_timeout(), 1800)

    def test_background_worker_thread_sees_the_mode(self):
        """رشتهٔ کارگرِ run_bounded حالتِ پس‌زمینه را می‌بیند (contextvar کپی می‌شود)."""
        from apps.ideabank import ai as idea_ai

        with background.background():
            seen = idea_ai.run_bounded(("t", 1), lambda: background.is_background(), timeout=5)
        self.assertTrue(seen)

    def test_reuse_inflight_returns_the_queued_job(self):
        """همان درخواست (هم‌ارز) در صف ⇒ همان کار برمی‌گردد؛ بدونِ reuse_inflight کارِ دوم ساخته می‌شود."""
        kw = dict(origin="ollama", require_online=False, dedupe=False)
        a = compute.enqueue("ollama.generate", {"model": "m", "prompt": "p"}, priority=80, **kw)
        b = compute.enqueue("ollama.generate", {"model": "m", "prompt": "p"}, priority=80, reuse_inflight=True, **kw)
        self.assertEqual(a.pk, b.pk)
        c = compute.enqueue("ollama.generate", {"model": "m", "prompt": "p"}, priority=50, **kw)
        self.assertNotEqual(a.pk, c.pk)
        self.assertEqual(ComputeJob.objects.filter(kind="ollama.generate").count(), 2)
