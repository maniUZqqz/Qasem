"""``GET /api/v1/jobs/?store=<id>``: فقط کارهای همان فروشگاه (پیش‌تر پارامتر نادیده گرفته می‌شد و «صفِ تولید» ِ هر فروشگاه کارهای فروشگاهِ دیگرِ کاربر را هم نشان می‌داد)."""
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from apps.stores.models import Store

from .models import Job


def ids(response) -> set[int]:
    """شناسهٔ کارهای پاسخ (با صفحه‌بندی یا بی‌آن)."""
    data = response.json()
    rows = data["results"] if isinstance(data, dict) else data
    return {r["id"] for r in rows}


class JobStoreFilterTests(TestCase):
    """فیلترِ ``store`` در فهرستِ کارها."""

    def setUp(self):
        """یک کاربر با دو فروشگاه و کارِ هر کدام + فروشگاه و کارِ یک غریبه."""
        self.user = User.objects.create_user("jobs-owner", password="x")
        self.a = Store.objects.create(owner=self.user, name="الف")
        self.b = Store.objects.create(owner=self.user, name="ب")
        stranger = User.objects.create_user("jobs-stranger", password="x")
        self.other = Store.objects.create(owner=stranger, name="غریبه")
        self.ja = Job.objects.create(store=self.a, type=Job.Type.CAPTION_GENERATION)
        self.jb = Job.objects.create(store=self.b, type=Job.Type.CAPTION_GENERATION)
        self.jo = Job.objects.create(store=self.other, type=Job.Type.CAPTION_GENERATION)
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_without_store_param_all_own_stores_jobs_come_back(self):
        """بدونِ پارامتر همان رفتارِ پیشین: کارهای هر دو فروشگاهِ خودِ کاربر، نه غریبه."""
        self.assertEqual(ids(self.client.get("/api/v1/jobs/")), {self.ja.pk, self.jb.pk})

    def test_store_param_limits_to_that_store(self):
        """``?store=`` فقط کارهای همان فروشگاه."""
        self.assertEqual(ids(self.client.get(f"/api/v1/jobs/?store={self.a.pk}")), {self.ja.pk})
        self.assertEqual(ids(self.client.get(f"/api/v1/jobs/?store={self.b.pk}")), {self.jb.pk})

    def test_foreign_or_garbage_store_gives_an_empty_list_not_a_leak_or_error(self):
        """فروشگاهِ دیگران، ناموجود یا غیرِ عددی ⇒ فهرستِ خالی (۲۰۰)؛ هرگز کارِ غریبه."""
        for raw in (self.other.pk, 999999, "abc", "1;drop"):
            r = self.client.get(f"/api/v1/jobs/?store={raw}")
            self.assertEqual(r.status_code, 200, raw)
            self.assertEqual(ids(r), set(), raw)
