"""آزمونِ صف‌ها: کاری که منتظرِ سرورِ پردازش می‌ماند هرگز نخِ صفِ سریعِ سایت را نمی‌گیرد.
اجرا: `python manage.py test apps.compute.tests_routes`
"""
from django.test import SimpleTestCase


class QueueRouteTests(SimpleTestCase):
    """مسیرِ صفِ کارهای celery (`CELERY_TASK_ROUTES` در config/settings.py)."""

    def _queue(self, name):
        """نامِ صفی که این کار واقعاً به آن می‌رود."""
        from config.celery import app

        queue = app.amqp.router.route({}, name, (), {}).get("queue")
        return getattr(queue, "name", queue) or "celery"

    def test_waiting_tasks_go_to_the_node_worker(self):
        """آزمون: زیرنویس، گفتار به متن، پاسخِ مشتری و کارگردان در صفِ ai هستند."""
        for name in ("apps.content.tasks_editing.captions_task", "apps.content.tasks_editing.transcribe_upload_task",
                     "apps.content.tasks_director.director_task", "apps.customers.tasks.answer_inbound", "inbox.answer_later"):
            self.assertEqual(self._queue(name), "ai", name)

    def test_quick_site_work_stays_quick(self):
        """آزمون: بریدن، رندرِ تدوین و کارهای دقیقه‌ای در صفِ celery می‌مانند."""
        for name in ("apps.content.tasks_editing.edit_video_task", "apps.content.tasks_editing.render_project_task", "apps.compute.tasks.maintenance"):
            self.assertEqual(self._queue(name), "celery", name)

    def test_every_routed_name_is_a_real_task(self):
        """آزمون: نامِ اشتباه در فهرستِ مسیرها بی‌صدا به صفِ celery برمی‌گشت."""
        from django.conf import settings

        from config.celery import app

        app.loader.import_default_modules()
        names = [n for n in settings.CELERY_TASK_ROUTES if not n.endswith("*")]
        self.assertEqual([n for n in names if n not in app.tasks], [])
