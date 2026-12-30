"""آزمونِ پس دادنِ حافظه (apps/common/memory.py) و وصل بودنش به صفِ Celery."""
import sys
from unittest import mock, skipUnless

from django.test import SimpleTestCase

from apps.common import memory


class MemoryTests(SimpleTestCase):
    """`trim` و `limit_arenas` هرگز خطا نمی‌دهند و فقط روی لینوکس کار می‌کنند."""

    def setUp(self):
        """هر آزمون با ساعتِ صفر شروع می‌شود."""
        memory._last = 0.0

    def test_other_systems_are_left_alone(self):
        """روی ویندوز و مک کاری نمی‌کند و خطا هم نمی‌دهد."""
        with mock.patch.object(memory.sys, "platform", "win32"):
            self.assertFalse(memory.trim(force=True))
            self.assertFalse(memory.limit_arenas())

    @skipUnless(sys.platform.startswith("linux"), "glibc")
    def test_not_more_than_once_a_minute(self):
        """بارِ اول انجام می‌شود، بلافاصله بعدش نه؛ با force همیشه."""
        self.assertTrue(memory.trim(force=True))
        self.assertFalse(memory.trim())
        self.assertTrue(memory.trim(force=True))

    @skipUnless(sys.platform.startswith("linux"), "glibc")
    def test_freed_memory_goes_back(self):
        """حافظهٔ ۳۰ مگابایتیِ آزادشده دستِ کم نصفش به سیستم برمی‌گردد، حتی وقتی تکه‌های کوچک مانده باشد."""
        def rss():
            with open("/proc/self/status", encoding="ascii") as f:
                return int(next(line for line in f if line.startswith("VmRSS")).split()[1])

        rows = [bytes(900) for _ in range(35000)]
        keep, full = rows[::700], rss()
        del rows
        memory.trim(force=True)
        self.assertLess(rss(), full - 15000)
        self.assertEqual(len(keep), 50)

    def test_the_website_gives_memory_back_after_a_page(self):
        """پروسهٔ سایت بعد از پاسخ‌ها صدا می‌زند، کم‌تر از صف، و خودِ wsgi آن را روشن می‌کند."""
        from pathlib import Path

        from django.core.signals import request_finished

        self.addCleanup(request_finished.disconnect, memory._after_request, dispatch_uid="memory.web")
        with mock.patch.object(memory, "limit_arenas") as few, mock.patch.object(memory, "trim") as trim:
            memory.web()
            memory.web()
            request_finished.send(sender=self.__class__)
        self.assertEqual(few.call_count, 2)
        trim.assert_called_once_with(every=memory.WEB_EVERY)
        self.assertIn("memory.web()", (Path(__file__).resolve().parents[2] / "config" / "wsgi.py").read_text(encoding="utf-8"))

    def test_the_queue_calls_it(self):
        """بعد از هر تسک صدا زده می‌شود و شروعِ worker انبارها را کم می‌کند."""
        from config import celery as nm

        with mock.patch.object(nm.memory, "trim") as trim, mock.patch.object(nm.memory, "limit_arenas") as few:
            nm._give_memory_back(task_id="x")
            nm._few_arenas(sender="w")
        trim.assert_called_once_with()
        few.assert_called_once_with()
