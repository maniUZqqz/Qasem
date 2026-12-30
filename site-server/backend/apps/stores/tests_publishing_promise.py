"""آزمونِ قولِ انتشار: آنچه صفحهٔ «اتصال شبکه‌ها» و خطای انتشار می‌گویند با رفتارِ واقعی یکی است.
اجرا: `python manage.py test apps.stores.tests_publishing_promise`
"""
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from services.publishing import n8n

from .models import Store, StoreProfile

NOTHING_SHARED = {"NOVINHUB_TOKEN": "", "NOVINHUB_BASE_URL": "", "N8N_WEBHOOK_URL": "", "N8N_WEBHOOK_TOKEN": ""}


@override_settings(UPMARKET_PUBLISHING=NOTHING_SHARED)
class PublishingPromiseTests(TestCase):
    """متن‌های انتشار و فهرستِ حساب‌ها."""

    def setUp(self):
        """یک فروشگاه با صاحبِ واردشده."""
        owner = User.objects.create_user("promise-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="فروشگاه")
        self.url = f"/api/v1/stores/{self.store.pk}/connections/"
        self.client = APIClient()
        self.client.force_authenticate(owner)

    def test_note_says_manual_without_token_and_needs_an_account(self):
        """بی توکن: «خودتان منتشر می‌کنید»؛ با توکنِ بی‌حساب: قولِ انتشار داده نمی‌شود."""
        self.assertIn("خودتان دانلود", self.client.get(self.url).json()["shared_token_note"])
        note = self.client.patch(self.url, {"novinhub_token": "t"}, format="json").json()["shared_token_note"]
        self.assertIn("حسابی انتخاب نشده", note)

    def test_accounts_need_the_shops_own_token(self):
        """با توکنِ مشترک یا بی توکن، حساب‌های کسی نشان داده نمی‌شود."""
        res = self.client.get(self.url + "accounts/")
        self.assertEqual(res.status_code, 400)

    def test_accounts_are_listed_with_names(self):
        """حساب‌ها با نام و شناسه برمی‌گردند."""
        StoreProfile.objects.update_or_create(store=self.store, defaults={"novinhub_token": "t"})
        with mock.patch("services.publishing.novinhub.accounts", return_value=[{"id": 7, "username": "shop"}]):
            res = self.client.get(self.url + "accounts/")
        self.assertEqual(res.json()["accounts"], [{"id": "7", "name": "shop"}])

    def test_unconnected_network_error_is_plain_persian(self):
        """خطای «وصل نیست» نامِ متغیرِ تنظیمات یا فایل ندارد."""
        with self.assertRaises(n8n.PublishError) as caught:
            n8n.send_to_n8n({})
        self.assertNotIn(".env", str(caught.exception))
        self.assertNotIn("N8N", str(caught.exception))
