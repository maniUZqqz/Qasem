"""آزمون‌های «stores» — موضوع: عمومی (5 آزمون در 1 کلاس).
کلاس‌ها: StoreTenancyTests.
اجرا: `python manage.py test apps.stores.tests`
"""

from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from .models import Store


class StoreTenancyTests(APITestCase):
    """مجموعهٔ آزمون‌های «Store Tenancy Tests» (پایه: APITestCase)."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (ساختِ دادهٔ لازم پیش از اجرای هر متد)."""
        self.alice = User.objects.create_user("alice", password="Str0ngPass!x")
        self.bob = User.objects.create_user("bob", password="Str0ngPass!x")
        self.alice_store = Store.objects.create(owner=self.alice, name="Alice Shop")
        self.bob_store = Store.objects.create(owner=self.bob, name="Bob Shop")

    def auth(self, user):
        """ابزارِ کمکیِ آزمون: auth."""
        self.client.force_authenticate(user=user)

    def test_owner_sees_only_own_stores(self):
        """آزمون: owner sees only own stores. فراخوانی: GET /api/v1/stores/. وضعیتِ مورد انتظار: 200."""
        self.auth(self.alice)
        resp = self.client.get("/api/v1/stores/")
        self.assertEqual(resp.status_code, 200)
        names = [s["name"] for s in resp.data["results"]]
        self.assertEqual(names, ["Alice Shop"])

    def test_cannot_access_other_users_store(self):
        """آزمون: cannot access other users store. وضعیتِ مورد انتظار: 404."""
        self.auth(self.alice)
        resp = self.client.get(f"/api/v1/stores/{self.bob_store.id}/")
        self.assertEqual(resp.status_code, 404)
        resp = self.client.patch(f"/api/v1/stores/{self.bob_store.id}/", {"name": "hacked"})
        self.assertEqual(resp.status_code, 404)

    def test_create_store_sets_owner_and_profile(self):
        """آزمون: create store sets owner and profile. فراخوانی: POST /api/v1/stores/. وضعیتِ مورد انتظار: 201."""
        self.auth(self.alice)
        resp = self.client.post(
            "/api/v1/stores/", {"name": "کیف چرم آلیس", "business_type": "پوشاک"}
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        store = Store.objects.get(id=resp.data["id"])
        self.assertEqual(store.owner, self.alice)
        self.assertTrue(store.slug)
        self.assertIsNotNone(store.profile)

    def test_profile_update(self):
        """آزمون: profile update. وضعیتِ مورد انتظار: 200."""
        self.auth(self.alice)
        url = f"/api/v1/stores/{self.alice_store.id}/profile/"
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        resp = self.client.patch(url, {"tone": "صمیمی", "shipping_policy": "ارسال ۳ روزه"})
        self.assertEqual(resp.status_code, 200, resp.content)
        self.alice_store.profile.refresh_from_db()
        self.assertEqual(self.alice_store.profile.tone, "صمیمی")

    def test_unauthenticated_rejected(self):
        """آزمون: unauthenticated rejected. فراخوانی: GET /api/v1/stores/. وضعیتِ مورد انتظار: 401."""
        resp = self.client.get("/api/v1/stores/")
        self.assertEqual(resp.status_code, 401)
