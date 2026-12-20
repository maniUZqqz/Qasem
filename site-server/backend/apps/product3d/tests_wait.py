# -*- coding: utf-8 -*-
"""«مدل سه‌بعدی از عکس محصول»: کارِ ساخت بی‌پایان در صف نمی‌ماند — سقفِ انتظارِ یک‌هفته‌ای (BUILD_MAX_WAIT_S) و پیامِ فارسیِ روشن پس از تمام شدنِ مهلت.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: WaitLimitTests
# وابسته به: compute.services، compute.models، product3d.services، product3d.tests (Base)
from datetime import timedelta

from django.utils import timezone

from apps.compute import services as SV
from apps.compute.models import ComputeJob

from . import services
from .models import Product3D
from .tests import INSTALLING_CAPS, Base


class WaitLimitTests(Base):
    """گرهٔ در حالِ نصب: کار در صف می‌ماند تا مهلت؛ بعد ناموفق با متنِ فارسی و دکمهٔ «دوباره بساز» ممکن است."""

    caps = INSTALLING_CAPS

    def test_build_job_carries_a_one_week_limit_and_fails_clearly_after_it(self):
        """کار max_wait_s = یک هفته دارد؛ پس از گذشتِ مهلت compute آن را ناموفق می‌کند و مدل پیامِ فارسیِ «یک هفته…» می‌گیرد."""
        r = self.make()
        self.assertEqual(r.status_code, 201, r.content)
        run = Product3D.objects.get(pk=r.json()["id"])
        job = ComputeJob.objects.get(uid=run.job_uid)
        self.assertEqual(job.max_wait_s, services.BUILD_MAX_WAIT_S)
        self.assertEqual(services.BUILD_MAX_WAIT_S, 7 * 24 * 3600)
        ComputeJob.objects.filter(pk=job.pk).update(queued_at=timezone.now() - timedelta(days=8), created_at=timezone.now() - timedelta(days=8))
        self.assertGreaterEqual(SV.expire_overdue(force=True), 1)
        services.refresh(run)
        run.refresh_from_db()
        self.assertEqual(run.state, Product3D.State.FAILED)
        self.assertIn("یک هفته", run.error)
        self.assertIn("دوباره بساز", run.error)
        # موتورِ جایگزین روی هیچ گره‌ای آماده نیست ⇒ «دوباره با Hunyuan» پیشنهاد نمی‌شود و متنِ انتظار هست؛ «دوباره بساز» (همان موتور) همیشه ممکن است
        d = services.run_dict(run)
        self.assertFalse(d["can_retry_alt"])
        self.assertIn("Hunyuan3D", d["alt_wait"])
        self.node.capabilities = dict(INSTALLING_CAPS, product3d_ready=dict(INSTALLING_CAPS["product3d_ready"], engines={"triposr": True, "hunyuan": True}))
        self.node.save()
        self.assertTrue(services.run_dict(run)["can_retry_alt"])
