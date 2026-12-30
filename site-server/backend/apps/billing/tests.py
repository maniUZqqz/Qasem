"""آزمون‌های «billing» — موضوع: عمومی (19 آزمون در 2 کلاس).
کلاس‌ها: QuotaTests، BillingAPITests.
اجرا: `python manage.py test apps.billing.tests`
"""

from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.products.models import Product
from apps.stores.models import Store

from . import guards, services
from .models import Plan, Subscription, Usage


def make_plans():
    """ابزارِ کمکیِ آزمون: make plans."""
    trial = Plan.objects.create(
        slug="trial", name="آزمایشی", price_toman=0, is_trial=True, trial_days=14,
        video_seconds=15, images=5, captions=5, is_public=False,
        allows_publishing=False, max_products=10,
    )
    pro = Plan.objects.create(
        slug="pro", name="حرفه‌ای", price_toman=1_490_000,
        video_seconds=45, images=15, captions=15, sort_order=2,
    )
    return trial, pro


class QuotaTests(APITestCase):
    """مجموعهٔ آزمون‌های «Quota Tests» (پایه: APITestCase)."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (ساختِ دادهٔ لازم پیش از اجرای هر متد)."""
        self.user = get_user_model().objects.create_user("owner", password="x")
        self.trial, self.pro = make_plans()   # before the store: the trial
        self.store = Store.objects.create(owner=self.user, name="فروشگاه")  # signal starts it

    # ---------------------------------------------------------- allocation

    def test_first_use_starts_a_trial(self):
        """آزمون: first use starts a trial."""
        sub = services.subscription_for(self.store)
        self.assertEqual(sub.plan, self.trial)
        self.assertEqual(sub.status, Subscription.Status.TRIALING)
        self.assertEqual(services.remaining(sub, Usage.Metric.IMAGES), 5)

    def test_no_trial_plan_blocks_instead_of_letting_through(self):
        """آزمون: no trial plan blocks instead of letting through. خطای مورد انتظار: services.NoSubscription."""
        # a store that somehow has no subscription, on an install with no
        # trial plan configured, must be blocked — never silently allowed
        Subscription.objects.filter(store=self.store).delete()
        Plan.objects.filter(is_trial=True).delete()
        with self.assertRaises(services.NoSubscription):
            services.subscription_for(self.store)

    # ------------------------------------------------------------ counting

    def test_reserve_reduces_remaining(self):
        """آزمون: reserve reduces remaining."""
        services.reserve(self.store, Usage.Metric.IMAGES, 2)
        sub = services.subscription_for(self.store)
        self.assertEqual(services.remaining(sub, Usage.Metric.IMAGES), 3)

    def test_reserve_beyond_allowance_raises(self):
        """آزمون: reserve beyond allowance raises. خطای مورد انتظار: services.QuotaExceeded."""
        services.reserve(self.store, Usage.Metric.IMAGES, 5)
        with self.assertRaises(services.QuotaExceeded):
            services.reserve(self.store, Usage.Metric.IMAGES, 1)

    def test_released_reservation_returns_the_allowance(self):
        """آزمون: released reservation returns the allowance."""
        row = services.reserve(self.store, Usage.Metric.IMAGES, 5)
        services.release(row, "رندر شکست خورد")
        sub = services.subscription_for(self.store)
        self.assertEqual(services.remaining(sub, Usage.Metric.IMAGES), 5)

    def test_committed_usage_stays_spent(self):
        """آزمون: committed usage stays spent."""
        row = services.reserve(self.store, Usage.Metric.IMAGES, 3)
        services.commit(row)
        services.release(row, "دیر رسید")  # must not undo a committed row
        sub = services.subscription_for(self.store)
        self.assertEqual(services.remaining(sub, Usage.Metric.IMAGES), 2)

    def test_context_manager_commits_on_success(self):
        """آزمون: context manager commits on success."""
        with services.reserved(self.store, Usage.Metric.CAPTIONS, 2):
            pass
        sub = services.subscription_for(self.store)
        self.assertEqual(services.remaining(sub, Usage.Metric.CAPTIONS), 3)

    def test_context_manager_releases_on_failure(self):
        """آزمون: context manager releases on failure. خطای مورد انتظار: ValueError."""
        with self.assertRaises(ValueError):
            with services.reserved(self.store, Usage.Metric.CAPTIONS, 2):
                raise ValueError("boom")
        sub = services.subscription_for(self.store)
        self.assertEqual(services.remaining(sub, Usage.Metric.CAPTIONS), 5)

    # -------------------------------------------------------------- period

    def test_usage_is_scoped_to_its_period(self):
        """آزمون: usage is scoped to its period."""
        services.reserve(self.store, Usage.Metric.IMAGES, 5)
        sub = services.subscription_for(self.store)
        sub.status = Subscription.Status.ACTIVE
        sub.save(update_fields=["status"])
        sub.roll_period()
        sub.status = Subscription.Status.ACTIVE  # roll_period only demotes trials
        sub.save(update_fields=["status"])
        self.assertEqual(services.remaining(sub, Usage.Metric.IMAGES), 5)

    def test_bonus_adds_to_the_allowance(self):
        """آزمون: bonus adds to the allowance."""
        sub = services.subscription_for(self.store)
        sub.bonus_images = 3
        sub.save(update_fields=["bonus_images"])
        self.assertEqual(services.remaining(sub, Usage.Metric.IMAGES), 8)

    def test_expired_subscription_is_not_usable(self):
        """آزمون: expired subscription is not usable. خطای مورد انتظار: services.NoSubscription."""
        sub = services.subscription_for(self.store)
        sub.status = Subscription.Status.EXPIRED
        sub.period_end = timezone.now() - timedelta(days=1)
        sub.save(update_fields=["status", "period_end"])
        with self.assertRaises(services.NoSubscription):
            services.subscription_for(self.store)

    # --------------------------------------------------------------- gates

    def test_guard_allows_within_quota(self):
        """آزمون: guard allows within quota."""
        self.assertIsNone(guards.check(self.store, guards.IMAGES, 5))

    def test_guard_returns_402_over_quota(self):
        """آزمون: guard returns 402 over quota. وضعیتِ مورد انتظار: 402."""
        response = guards.check(self.store, guards.IMAGES, 6)
        self.assertEqual(response.status_code, 402)
        self.assertEqual(response.data["error"]["code"], "quota_exceeded")
        self.assertEqual(response.data["error"]["remaining"], 5)

    def test_feature_gate_follows_the_plan(self):
        """آزمون: feature gate follows the plan."""
        self.assertIsNotNone(
            guards.check_feature(self.store, "publishing", "انتشار در پلن شما نیست.")
        )
        sub = services.subscription_for(self.store)
        sub.plan = self.pro
        sub.save(update_fields=["plan"])
        self.assertIsNone(
            guards.check_feature(self.store, "publishing", "انتشار در پلن شما نیست.")
        )

    def test_product_limit_is_enforced(self):
        """آزمون: product limit is enforced. خطای مورد انتظار: services.QuotaExceeded."""
        for i in range(10):
            Product.objects.create(store=self.store, name=f"کالا {i}")
        with self.assertRaises(services.QuotaExceeded):
            services.check_product_limit(self.store)


class ExistingStoreTests(APITestCase):
    """روشن شدنِ فروشِ اشتراک برای فروشگاه‌های موجود هیچ چیزی را عوض نمی‌کند."""

    def setUp(self):
        """یک فروشگاه پیش از هر پلن (مثلِ سرورِ زنده) با محصولاتی بیش از سقفِ آزمایشی."""
        from django.core.management import call_command

        self.seed = lambda *a: call_command("seed_plans", *a, verbosity=0, stdout=StringIO())
        self.user = get_user_model().objects.create_user("old", password="x")
        self.store = Store.objects.create(owner=self.user, name="قدیمی")
        for i in range(15):
            Product.objects.create(store=self.store, name=f"p{i}", price=1)

    def test_old_store_gets_permanent_access(self):
        """فروشگاهِ پیشین دسترسیِ بی‌سقف و بی‌شمارشِ معکوس می‌گیرد؛ فروشگاهِ تازه آزمایشی."""
        self.seed()
        sub = Subscription.objects.get(store=self.store)
        self.assertTrue(sub.complimentary and sub.is_usable)
        services.reserve(self.store, Usage.Metric.IMAGES, 1000)
        services.check_product_limit(self.store)
        self.assertTrue(services.feature_allowed(self.store, "publishing"))
        snap = services.snapshot(self.store)
        self.assertTrue(snap["complimentary"])
        self.assertIsNone(snap["subscription"])
        fresh = Store.objects.create(owner=self.user, name="تازه")
        self.assertEqual(fresh.subscription.plan.slug, "trial")

    def test_access_survives_years_and_reruns(self):
        """اجرای دوباره قیمتِ ویرایش‌شده را نگه می‌دارد و چیزی را دوباره نمی‌دهد."""
        self.seed()
        Plan.objects.filter(slug="pro").update(price_toman=999)
        fresh = Store.objects.create(owner=self.user, name="تازه")
        self.seed()
        self.assertEqual(Plan.objects.get(slug="pro").price_toman, 999)
        self.assertFalse(Subscription.objects.get(store=fresh).complimentary)
        self.assertEqual(Subscription.objects.filter(complimentary=True).count(), 1)
        sub = Subscription.objects.get(store=self.store)
        self.assertGreater(sub.period_end, timezone.now() + timedelta(days=3650))
        self.seed("--reset")
        self.assertEqual(Plan.objects.get(slug="pro").price_toman, 1_490_000)

    def test_paid_period_ends_instead_of_rolling_for_ever(self):
        """اشتراکِ پولی پس از دوره و مهلت منقضی می‌شود؛ قبلاً خودبه‌خود تمدید می‌شد."""
        self.seed()
        fresh = Store.objects.create(owner=self.user, name="تازه")
        past = timezone.now() - timedelta(days=10)
        Subscription.objects.filter(store=fresh).update(
            plan=Plan.objects.get(slug="pro"), status=Subscription.Status.ACTIVE,
            period_start=past - timedelta(days=30), period_end=past)
        with self.assertRaises(services.NoSubscription):
            services.subscription_for(fresh)
        self.assertEqual(Subscription.objects.get(store=fresh).status, Subscription.Status.EXPIRED)
        snap = services.snapshot(fresh)
        self.assertTrue(snap["blocked"])
        self.assertEqual(snap["subscription"]["plan_slug"], "pro")


class BillingAPITests(APITestCase):
    """مجموعهٔ آزمون‌های «Billing APITests» (پایه: APITestCase)."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (ساختِ دادهٔ لازم پیش از اجرای هر متد)."""
        self.user = get_user_model().objects.create_user("owner", password="x")
        self.other = get_user_model().objects.create_user("other", password="x")
        self.trial, self.pro = make_plans()   # before the store: the trial
        self.store = Store.objects.create(owner=self.user, name="فروشگاه")  # signal starts it

    def test_plans_are_public(self):
        """آزمون: plans are public. فراخوانی: GET /api/v1/plans/. وضعیتِ مورد انتظار: 200."""
        response = self.client.get("/api/v1/plans/")
        self.assertEqual(response.status_code, 200)
        slugs = {row["slug"] for row in response.data}
        self.assertIn("pro", slugs)
        self.assertNotIn("trial", slugs)  # is_public=False

    def test_usage_snapshot_shows_every_meter(self):
        """آزمون: usage snapshot shows every meter. وضعیتِ مورد انتظار: 200."""
        self.client.force_authenticate(user=self.user)
        response = self.client.get(f"/api/v1/stores/{self.store.id}/usage/")
        self.assertEqual(response.status_code, 200)
        metrics = {row["metric"]: row for row in response.data["metrics"]}
        self.assertEqual(metrics["IMAGES"]["allowed"], 5)
        self.assertEqual(metrics["IMAGES"]["used"], 0)

    def test_another_owner_cannot_read_usage(self):
        """آزمون: another owner cannot read usage. وضعیتِ مورد انتظار: 404."""
        self.client.force_authenticate(user=self.other)
        response = self.client.get(f"/api/v1/stores/{self.store.id}/usage/")
        self.assertEqual(response.status_code, 404)

    def test_choosing_a_paid_plan_does_not_grant_it_for_free(self):
        """انتخابِ پلنِ پولی آن را رایگان نمی‌دهد: آزمایشی همان می‌ماند و فقط «خواسته‌شده» ثبت می‌شود."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            f"/api/v1/stores/{self.store.id}/subscription/", {"plan": "pro"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Subscription.Status.TRIALING)
        # the paid allowance stays shut until a payment moves it to ACTIVE
        sub = services.subscription_for(self.store)
        self.assertEqual(sub.plan.slug, "trial")
        self.assertEqual(sub.wanted_plan.slug, "pro")
