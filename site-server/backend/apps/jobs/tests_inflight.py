"""آزمونِ «کارِ نیمه‌کاره پس از نصبِ نسخه»: برگه نوشته و پاک می‌شود، کارگرِ برگشته کار را دوباره می‌فرستد و دور نمی‌زند."""
import tempfile
from types import SimpleNamespace

from django.test import SimpleTestCase, override_settings

from apps.jobs import inflight as F
from apps.jobs import retry as R

NAME = "apps.motion.tasks.prepare_render_task"


class InflightTests(SimpleTestCase):
    """گروهِ آزمون‌های «برگهٔ کار» — 4 آزمون."""

    def setUp(self):
        """پوشهٔ دادهٔ موقت و گیرندهٔ ساختگیِ صف."""
        ctx = override_settings(NM_DATA_DIR=tempfile.mkdtemp())
        ctx.enable()
        self.addCleanup(ctx.disable)
        self.sent = []
        self.send = lambda *a: self.sent.append(a)

    def test_an_interrupted_task_is_sent_again_and_a_finished_one_is_not(self):
        """آزمون: از دو تسک فقط آن که تمام نشده برمی‌گردد؛ کارگرِ دیگر به آن کاری ندارد."""
        F.note("node@a", NAME, (93,), {})
        F.note("node@a", NAME, (94,), {})
        F.done("node@a", NAME, (94,), {})
        self.assertEqual(F.resume("celery@a", self.send), 0)
        self.assertEqual(F.resume("node@a", self.send), 1)
        self.assertEqual(self.sent, [(NAME, [93], {})])

    def test_a_task_that_kills_the_worker_is_given_up(self):
        """آزمون: کاری که هر بار کارگر را می‌اندازد بعد از سقف دیگر فرستاده نمی‌شود."""
        for _ in range(F.MAX_AGAIN + 1):
            F.note("w", NAME, (1,), {})
            F.resume("w", self.send)
        self.assertEqual(len(self.sent), F.MAX_AGAIN)

    def test_other_tasks_leave_no_sheet(self):
        """آزمون: تسکِ بیرون از فهرست برگه ندارد."""
        F.note("w", "inbox.broadcast_tick", (), {})
        self.assertEqual(F.resume("w", self.send), 0)

    def test_the_celery_signals_keep_the_sheet(self):
        """آزمون: سیگنالِ پیش از تسک برگه را می‌نویسد و سیگنالِ پس از آن برمی‌دارد؛ همهٔ نام‌های فهرست تسکِ واقعی‌اند."""
        from config.celery import app

        app.loader.import_default_modules()
        self.assertEqual([n for n in F.SAFE if n not in app.tasks], [])
        task = SimpleNamespace(name=NAME, request=SimpleNamespace(hostname="node@b"), run=lambda render_id: None)
        R.on_task_prerun(task=task, args=(7,), kwargs={})
        self.assertEqual(len(list(F._folder("node@b").glob("*.json"))), 1)
        R.on_task_postrun(task=task, args=(7,), kwargs={})
        self.assertEqual(len(list(F._folder("node@b").glob("*.json"))), 0)
