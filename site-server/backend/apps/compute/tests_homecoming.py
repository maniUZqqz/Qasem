"""آزمون‌های «نتیجه بی‌حضورِ کاربر به خانه می‌آید» (compute.homecoming)."""
from __future__ import annotations

from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.multiangle.models import MultiAngleRun
from apps.stores.models import Store

from . import homecoming
from .models import ComputeJob


class HomecomingTests(TestCase):
    """مشتری صفحه را بسته؛ نتیجه باید خودش بیاید."""

    def setUp(self):
        """یک فروشگاه."""
        user = get_user_model().objects.create_user("home", password="x")
        self.store = Store.objects.create(owner=user, name="فروشگاه")

    def run_with(self, state):
        """یک اجرای چندزاویه با کارِ پردازش در وضعِ خواسته‌شده. ورودی: وضعِ کار؛ خروجی: اجرا."""
        job = ComputeJob.objects.create(kind="multiangle.move", state=state, store=self.store)
        return MultiAngleRun.objects.create(store=self.store, mode="move25d", state="QUEUED", job_uid=str(job.uid))

    def test_only_finished_jobs_are_brought_home(self):
        """کارِ تمام‌شده آورده می‌شود؛ کارِ در صف دست نمی‌خورد."""
        done, _waiting = self.run_with("COMPLETED"), self.run_with("QUEUED")
        with mock.patch("apps.multiangle.services.refresh") as refresh:
            out = homecoming.tick()
        self.assertEqual([c.args[0].pk for c in refresh.call_args_list], [done.pk])
        self.assertEqual(out, {"multiangle": 1})

    def test_failed_job_is_reported_without_a_visitor(self):
        """کارِ ناموفق هم بی‌بازکردنِ صفحه «ناموفق» می‌شود، نه «در صف»."""
        run = self.run_with("FAILED")
        homecoming.tick()
        run.refresh_from_db()
        self.assertEqual(run.state, "FAILED")

    def test_one_broken_row_does_not_stop_the_rest(self):
        """خطای یک ردیف بقیه را متوقف نمی‌کند."""
        self.run_with("COMPLETED"), self.run_with("COMPLETED")
        with mock.patch("apps.multiangle.services.refresh", side_effect=[RuntimeError("x"), None]) as refresh, self.assertLogs(homecoming.logger, "ERROR"):
            self.assertEqual(homecoming.tick(), {"multiangle": 1})
        self.assertEqual(refresh.call_count, 2)

    def test_a_fetch_cut_by_a_restart_is_tried_again(self):
        """«در حالِ آوردن» که سایت وسطش از نو شروع شده دوباره برداشته می‌شود؛ آوردنِ تازه نه."""
        old, fresh = self.run_with("COMPLETED"), self.run_with("COMPLETED")
        MultiAngleRun.objects.filter(pk=old.pk).update(state="INGEST", updated_at=timezone.now() - timedelta(hours=1))
        MultiAngleRun.objects.filter(pk=fresh.pk).update(state="INGEST", updated_at=timezone.now())
        with mock.patch("apps.multiangle.services.refresh") as refresh:
            homecoming.tick()
        self.assertEqual([c.args[0].pk for c in refresh.call_args_list], [old.pk])

    def test_a_motion_film_whose_follower_died_is_delivered(self):
        """آزمون: ویدیو رسیده ولی پیگیر با نصبِ نسخهٔ تازه مرده ⇒ رندر بسته می‌شود؛ کارِ تازه‌تمام‌شده به پیگیرِ زندهٔ خودش واگذار است؛ کارِ در جریان دست نمی‌خورد."""
        from apps.motion.models import MotionRender

        def render(state, ago):
            job = ComputeJob.objects.create(kind="motion.render", state=state, store=self.store, finished_at=timezone.now() - timedelta(minutes=ago) if ago is not None else None)
            return MotionRender.objects.create(store=self.store, mode="template", target="node", state="RENDERING", job_uid=str(job.uid))
        dead, _alive, _busy = render("COMPLETED", 10), render("COMPLETED", 0), render("RUNNING", None)
        with mock.patch("apps.motion.services.refresh") as refresh:
            self.assertEqual(homecoming.tick(), {"motion": 1})
        self.assertEqual([c.args[0].pk for c in refresh.call_args_list], [dead.pk])

    def test_every_source_lists_without_error(self):
        """همهٔ بخش‌ها با پایگاهِ خالی کار می‌کنند (نامِ مدل و فیلدها درست است) و زمان‌بندی ثبت شده."""
        from django.conf import settings

        for name, source in homecoming.SOURCES.items():
            self.assertEqual(list(source()), [], name)
        self.assertEqual(settings.CELERY_BEAT_SCHEDULE["compute-bring-home"]["task"], "apps.compute.tasks.bring_home")
