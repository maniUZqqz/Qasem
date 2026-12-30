"""آزمون‌های اجرای سقف‌های پلن: محصول، انتشار، کارمندِ فروش؛ کارکنان و دسترسیِ همیشگی آزاد."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.campaigns.models import Campaign
from apps.products.models import Product
from apps.stores.models import Store

from . import services
from .models import Plan, Subscription


class PlanLimitTests(APITestCase):
    """سقف‌هایی که به مشتری نشان داده می‌شوند واقعاً اعمال می‌شوند."""

    def setUp(self):
        """فروشگاهِ آزمایشی با سقفِ دو محصول و بدونِ انتشار."""
        Plan.objects.create(slug="trial", name="آزمایشی", is_trial=True, trial_days=14, is_public=False,
                            max_products=2, allows_publishing=False)
        self.owner = User.objects.create_user("o", password="x")
        self.store = Store.objects.create(owner=self.owner, name="ف")
        self.client.force_authenticate(self.owner)

    def _add(self, name):
        """یک محصول از راهِ API."""
        return self.client.post("/api/v1/products/", {"store": self.store.id, "name": name, "price": 10}, format="json")

    def test_product_limit_blocks_only_new_products(self):
        """سومی ۴۰۲ می‌گیرد؛ دو تای قبلی می‌مانند و ویرایش می‌شوند."""
        first = self._add("a")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(self._add("b").status_code, 201)
        third = self._add("c")
        self.assertEqual(third.status_code, 402)
        self.assertIn("پلن و مصرف", third.data["error"]["message"])
        edit = self.client.patch(f"/api/v1/products/{first.data['id']}/", {"name": "a2"}, format="json")
        self.assertEqual(edit.status_code, 200)
        self.assertEqual(Product.objects.filter(store=self.store).count(), 2)

    def test_staff_and_permanent_access_have_no_limit(self):
        """کارکنان و فروشگاهِ با دسترسیِ همیشگی محدود نمی‌شوند."""
        services.grant_complimentary(self.store)
        for name in "abc":
            self.assertEqual(self._add(name).status_code, 201)
        Subscription.objects.filter(store=self.store).update(complimentary=False, plan=Plan.objects.get(slug="trial"))
        self.owner.is_staff = True
        self.owner.save()
        self.assertEqual(self._add("d").status_code, 201)

    def test_publishing_and_agent_follow_the_plan(self):
        """انتشار در آزمایشی بسته است؛ کارمندِ فروش با تمام شدنِ دوره بسته می‌شود."""
        product = Product.objects.create(store=self.store, name="p", price=1)
        campaign = Campaign.objects.create(store=self.store, product=product, name="k", approval_state=Campaign.ApprovalState.APPROVED)
        for url, body in (("publish", {"platforms": ["instagram"]}), ("schedule", {"when": "2030-01-01T10:00:00Z"})):
            response = self.client.post(f"/api/v1/campaigns/{campaign.id}/{url}/", body, format="json")
            self.assertEqual(response.status_code, 402, f"{url}: {response.data}")
        self.assertTrue(services.feature_allowed(self.store, "sales_agent"))
        Subscription.objects.filter(store=self.store).update(period_end=timezone.now() - timedelta(days=1))
        chat = self.client.post(f"/api/v1/stores/{self.store.id}/chat/", {"message": "سلام"}, format="json")
        self.assertEqual(chat.status_code, 402, getattr(chat, "data", None))
