"""کارِ ساخته‌شده بعد از قطع و وصل دوباره ساخته نمی‌شود (``services/comfyui/steady.py`` و ``enqueue(reuse_job_ref=…)``)."""
from types import SimpleNamespace
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.compute import services as compute
from apps.compute.models import ComputeJob
from apps.jobs import retry
from apps.jobs.models import Job
from apps.stores.models import Store
from services.comfyui import steady


class SteadySeedTests(TestCase):
    """دو سفارش، یک گراف، یک قطع و وصل."""

    def setUp(self):
        owner = get_user_model().objects.create_user("steady", password="x-steady-1")
        self.store = Store.objects.create(owner=owner, name="فروشگاه")
        self.one, self.two = (Job.objects.create(store=self.store, type=Job.Type.VIDEO_GENERATION) for _ in range(2))
        self.addCleanup(setattr, retry._local, "job_id", None)

    def _in(self, job):
        retry._local.job_id = getattr(job, "pk", None)

    def _again(self, job, auto):
        """همان کار ناموفق و دوباره فرستاده می‌شود؛ ``auto`` خالی = آدم."""
        Job.objects.filter(pk=job.pk).update(state=Job.State.FAILED, context={**(Job.objects.get(pk=job.pk).context or {}), "_task": {"name": "t", "args": [job.pk], "kwargs": {}}})
        with mock.patch.object(retry, "_resolve", return_value=mock.Mock(apply_async=mock.Mock(return_value=SimpleNamespace(id="x")))), mock.patch.object(retry, "_queue_problem", return_value=""):
            retry.retry(Job.objects.get(pk=job.pk), auto=auto)

    def test_the_same_order_draws_the_same_number(self):
        self._in(self.one)
        first = steady.seed("clip", 1)
        self.assertEqual(first, steady.seed("clip", 1))                          # Celery همان کار را از نو اجرا کرد
        self.assertNotEqual(first, steady.seed("clip", 2))                       # نمای بعدی یا تلاشِ بعدی
        self.assertTrue(1 <= first < 2**31)
        self._again(self.one, "planned")
        self._in(self.one)
        self.assertEqual(first, steady.seed("clip", 1))                          # نصبِ نسخه: همان عدد، همان کلیپ
        self._again(self.one, "")
        self._in(self.one)
        self.assertNotEqual(first, steady.seed("clip", 1))                       # کاربر «دوباره» زد
        self._in(self.two)
        self.assertNotEqual(first, steady.seed("clip", 1))
        self._in(None)
        self.assertNotEqual(steady.seed("clip", 1), steady.seed("clip", 1))      # بیرون از کار: تصادفی

    def test_a_scene_sent_back_gets_a_new_number(self):
        rows = [(0, {}), (1, {"attempts": [{}]})]
        scene = lambda row: SimpleNamespace(index=2, script=SimpleNamespace(id=9, segments=SimpleNamespace(      # noqa: E731
            filter=lambda **_k: SimpleNamespace(values_list=lambda *_a: SimpleNamespace(first=lambda: row)))))
        self._in(self.one)
        self.assertEqual(steady.of_scene(scene(rows[0]), "clip", 1), steady.of_scene(scene(rows[0]), "clip", 1))
        self.assertNotEqual(steady.of_scene(scene(rows[0]), "clip", 1), steady.of_scene(scene(rows[1]), "clip", 1))
        self.assertTrue(steady.of_scene(SimpleNamespace(index=1), "clip"))       # صحنهٔ بی‌دیتابیس

    def _order(self, job, **graph):
        self._in(job)
        return compute.enqueue("comfy.graph", {"graph": graph or {"1": {}}}, {}, require_online=False, origin="comfyui", reuse_job_ref=steady.job())

    def test_the_running_work_of_this_order_is_joined_not_ordered_twice(self):
        first = self._order(self.one)
        ComputeJob.objects.filter(pk=first.pk).update(state=ComputeJob.State.RUNNING)
        self.assertEqual(self._order(self.one).pk, first.pk)
        self.assertNotEqual(self._order(self.one, other={}).pk, first.pk)
        self.assertNotEqual(self._order(self.two).pk, first.pk)                  # لغوِ این یکی نباید آن یکی را ببُرد
        ComputeJob.objects.filter(pk=first.pk).update(state=ComputeJob.State.CANCELLED)
        self.assertNotEqual(self._order(self.one).pk, first.pk)

    def test_comfyui_orders_carry_the_order_number(self):
        from services.comfyui.remote import RemoteTransport

        self._in(self.one)
        client = RemoteTransport.__new__(RemoteTransport)
        client._uploads, client._jobs, client.node, client.client = {}, {}, "", SimpleNamespace(timeout=60)
        with mock.patch.object(compute, "enqueue", return_value=SimpleNamespace(uid="u", state="QUEUED")) as call:
            client.submit({"1": {}})
        self.assertEqual(call.call_args.kwargs["reuse_job_ref"], self.one.pk)
