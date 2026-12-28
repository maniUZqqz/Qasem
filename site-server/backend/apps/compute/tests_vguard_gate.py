"""کارِ vguard.scan در صفِ سایت: فقط نودِ آماده آن را می‌گیرد، و برچسبِ فارسی دارد."""
from django.test import TestCase
from django.utils import timezone

from . import queue as QV, services as SV
from .models import ComputeJob, ComputeNode, capability_for


def node(name, **caps):
    """نودِ ساختگیِ آنلاین."""
    return ComputeNode.objects.create(name=name, capabilities=caps, last_seen=timezone.now())


class VguardGate(TestCase):
    def test_capability_and_labels(self):
        self.assertEqual(capability_for("vguard.scan"), "any")
        for kind in ("vguard.scan", "vguard.selftest"):
            self.assertIn(kind, QV.KIND_LABELS)

    def test_only_a_ready_node_takes_it(self):
        job = ComputeJob(kind="vguard.scan", payload={})
        old = node("old", agent="2.59", kinds=["echo"])
        installing = node("installing", agent="2.60", kinds=["vguard.scan"], vguard_ready=False)
        ready = node("ready", agent="2.60", kinds=["vguard.scan"], vguard_ready=True)
        self.assertTrue(SV.job_blocked(old, job))
        self.assertTrue(SV.job_blocked(installing, job))
        self.assertFalse(SV.job_blocked(ready, job))
        self.assertTrue(ComputeJob.objects.filter(SV._kinds_q(ready)).count() == 0)

    def test_the_site_sees_availability(self):
        from services.video import autofix

        self.assertFalse(autofix.available())
        node("ready", kinds=["vguard.scan"], vguard_ready=True)
        self.assertTrue(autofix.available())
