# -*- coding: utf-8 -*-
"""آزمون‌های رویدادهای کسب‌وکارِ NM در «کنترل بازدید» — ثبت‌نام، ورود، فروشگاه، پلن، پرداخت، قابلیت، پرداختِ ناتمام.

اجرا: `python manage.py test apps.insight_hooks.tests_events`

هر آزمون جریانِ واقعیِ NM را (از راهِ API یا سرویس) اجرا می‌کند، صفِ nm_insight را به دیتابیسِ آزمون می‌نویسد (`flush`) و
رویدادِ ساخته‌شده را می‌خواند. ردیس لازم نیست (صفِ حافظه‌ای).
"""
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billing.models import Plan
from apps.billing.payment_models import Payment
from apps.billing.payment_services import confirm_manual, start_payment, verify_payment
from apps.jobs.models import Job
from apps.stores.models import Store

from . import events
from .tasks import flush_gently, rearm_unpaid_payments
from .tests_base import UA_DESKTOP, InsightCase

PAYMENT = {"SANDBOX": True, "PERIOD_DAYS": 30, "GRACE_DAYS": 3, "CALLBACK_BASE": "http://testserver", "PANEL_URL": "http://panel",
           "MANUAL_ACCOUNT_INFO": "IR-TEST", "ZARINPAL_MERCHANT_ID": ""}


def web_client():
    """کلاینتِ API با مرورگرِ دسکتاپِ معمولی (UA ِ ربات نباشد تا از گزارش‌ها حذف نشود)."""
    client = APIClient()
    client.credentials(HTTP_USER_AGENT=UA_DESKTOP, HTTP_ACCEPT="application/json")
    return client


class SignupLoginTests(InsightCase):
    """ثبت‌نام و ورود (با request): رویداد می‌سازند و بازدیدکنندهٔ ناشناس را به کاربر وصل می‌کنند."""

    def test_register_queues_signup_and_links_visitor_to_user(self):
        """ثبت‌نام از راهِ API ⇒ رویدادِ signup و وصل‌شدنِ همان بازدیدکننده به کاربرِ تازه."""
        client = web_client()
        resp = client.post("/api/v1/auth/register/", {"username": "sara", "email": "sara@example.com", "password": "Aa123456!x"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        user = User.objects.get(username="sara")
        self.flush()
        ev = self.events(type="signup").get()
        self.assertEqual(ev.user_id, user.pk)
        self.assertEqual(ev.name, "ثبت‌نام")
        from nm_insight.models import Visitor

        self.assertEqual(Visitor.objects.get(pk=ev.visitor_id).user_id, user.pk)

    def test_failed_register_records_no_signup(self):
        """ثبت‌نامِ ناموفق (ایمیل تکراری) رویدادِ signup نمی‌سازد."""
        User.objects.create_user("old", email="dup@example.com", password="x")
        resp = web_client().post("/api/v1/auth/register/", {"username": "new", "email": "dup@example.com", "password": "Aa123456!x"}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.flush()
        self.assertFalse(self.events(type="signup").exists())

    def test_login_queues_login_event_for_that_user(self):
        """ورودِ موفقِ JWT ⇒ رویدادِ login برای همان کاربر؛ ورودِ ناموفق ⇒ هیچ."""
        user = User.objects.create_user("ali", email="ali@example.com", password="pw-12345")
        client = web_client()
        bad = client.post("/api/v1/auth/login/", {"username": "ali", "password": "wrong"}, format="json")
        self.assertEqual(bad.status_code, 401)
        ok = client.post("/api/v1/auth/login/", {"username": "ali", "password": "pw-12345"}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertIn("access", ok.json())
        self.flush()
        logins = list(self.events(type="login"))
        self.assertEqual(len(logins), 1)
        self.assertEqual(logins[0].user_id, user.pk)

    def test_events_do_not_break_the_flow_when_insight_fails(self):
        """اگر ثبتِ رویداد خراب شود، ثبت‌نام و ورود باز هم موفق‌اند (آمار هرگز کارِ مشتری را نمی‌شکند)."""
        from unittest.mock import patch

        with patch("nm_insight.tracking.track", side_effect=RuntimeError("boom")):
            client = web_client()
            r1 = client.post("/api/v1/auth/register/", {"username": "zed", "email": "zed@example.com", "password": "Aa123456!x"}, format="json")
            r2 = client.post("/api/v1/auth/login/", {"username": "zed", "password": "Aa123456!x"}, format="json")
        self.assertEqual((r1.status_code, r2.status_code), (201, 200))

    def test_nothing_recorded_when_switched_off_in_admin(self):
        """کلیدِ اصلیِ ادمین («ثبت بازدیدها فعال باشد») خاموش ⇒ هیچ رویدادی در صف نمی‌ماند."""
        from nm_insight.models import InsightSettings

        InsightSettings.objects.update_or_create(pk=1, defaults={"enabled": False})
        from nm_insight import runtime

        runtime.reset()
        web_client().post("/api/v1/auth/register/", {"username": "off", "email": "off@example.com", "password": "Aa123456!x"}, format="json")
        self.flush()
        self.assertFalse(self.events().exists())


@override_settings(DEBUG=True, UPMARKET_PAYMENT=PAYMENT)
class StoreAndBillingEventTests(InsightCase):
    """ساختِ فروشگاه، انتخابِ پلن، شروعِ پرداخت و خرید."""

    def setUp(self):
        """یک کاربرِ واردشده و دو پلن (رایگان و پولی)."""
        super().setUp()
        self.user = User.objects.create_user("shop", email="shop@example.com", password="pw-12345")
        # پلنِ آزمایشی پیش از ساختِ فروشگاه (سیگنالِ billing اشتراکِ آزمایشی را با آن می‌سازد)
        Plan.objects.create(slug="trial", name="آزمایشی", price_toman=0, is_trial=True, trial_days=14, video_seconds=15, images=5,
                            captions=5, is_public=False, allows_publishing=False, max_products=10)
        self.plan = Plan.objects.create(slug="pro", name="حرفه‌ای", price_toman=1_490_000, is_public=True)
        self.free = Plan.objects.create(slug="free", name="رایگان", price_toman=0, is_public=True)
        self.client_ = web_client()
        self.client_.force_authenticate(self.user)

    def test_store_created_event_after_commit(self):
        """ساختِ فروشگاه از راهِ API ⇒ رویدادِ «ساخت فروشگاه» برای مالک (بعد از commit)."""
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client_.post("/api/v1/stores/", {"name": "فروشگاه من"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.flush()
        ev = self.events(type="custom", name=events.EVENT_STORE_CREATED).get()
        self.assertEqual(ev.user_id, self.user.pk)
        self.assertEqual(ev.props.get("store_id"), resp.json()["id"])

    def test_store_created_right_after_signup_stays_on_the_same_visitor(self):
        """ثبت‌نام و ساختِ فروشگاه در همان دستهٔ فلاشر (چند ثانیه فاصله): هر دو رویداد به یک بازدیدکننده می‌چسبند، نه دو نفر."""
        client = web_client()
        client.post("/api/v1/auth/register/", {"username": "fast", "email": "fast@example.com", "password": "Aa123456!x"}, format="json")
        token = client.post("/api/v1/auth/login/", {"username": "fast", "password": "Aa123456!x"}, format="json").json()["access"]
        client.credentials(HTTP_USER_AGENT=UA_DESKTOP, HTTP_ACCEPT="application/json", HTTP_AUTHORIZATION="Bearer " + token)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(client.post("/api/v1/stores/", {"name": "فروشگاهِ سریع"}, format="json").status_code, 201)
        self.flush()                                   # یک بار برای همه
        signup = self.events(type="signup").get()
        made = self.events(type="custom", name=events.EVENT_STORE_CREATED).get()
        self.assertEqual(made.visitor_id, signup.visitor_id)
        from nm_insight.models import Visitor

        self.assertEqual(Visitor.objects.count(), 1)

    def test_store_event_not_sent_if_transaction_rolls_back(self):
        """تراکنشِ برگشت‌خورده رویدادِ دروغ نمی‌سازد (on_commit اجرا نمی‌شود)."""
        Store.objects.create(owner=self.user, name="x")        # بدونِ captureOnCommitCallbacks: callback اجرا نمی‌شود
        self.flush()
        self.assertFalse(self.events(name=events.EVENT_STORE_CREATED).exists())

    def test_choosing_paid_plan_is_add_to_cart_free_plan_is_not(self):
        """انتخابِ پلنِ پولی ⇒ add_to_cart با مبلغ؛ پلنِ رایگان ⇒ هیچ."""
        store = Store.objects.create(owner=self.user, name="فروشگاه")
        r_free = self.client_.post("/api/v1/stores/%d/subscription/" % store.pk, {"plan": "free"}, format="json")
        r_paid = self.client_.post("/api/v1/stores/%d/subscription/" % store.pk, {"plan": "pro"}, format="json")
        self.assertEqual((r_free.status_code, r_paid.status_code), (200, 200), (r_free.content, r_paid.content))
        self.flush()
        carts = list(self.events(type="add_to_cart"))
        self.assertEqual(len(carts), 1)
        self.assertEqual(int(carts[0].value), 1_490_000)
        self.assertEqual(carts[0].props.get("plan"), "pro")

    def test_start_payment_is_checkout_and_paid_is_purchase(self):
        """شروعِ پرداخت ⇒ checkout؛ تأییدِ درگاه ⇒ purchase با مبلغِ تومان (یک‌بار، حتی با callbackِ تکراری)."""
        store = Store.objects.create(owner=self.user, name="فروشگاه")
        resp = self.client_.post("/api/v1/stores/%d/payments/" % store.pk, {"plan": "pro", "provider": "sandbox"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        payment = Payment.objects.get(store=store)
        with self.captureOnCommitCallbacks(execute=True):
            verify_payment(token=payment.token)
            verify_payment(token=payment.token)          # callbackِ تکراری
        self.flush()
        self.assertEqual(self.events(type="checkout").count(), 1)
        buys = list(self.events(type="purchase"))
        self.assertEqual(len(buys), 1)
        self.assertEqual(int(buys[0].value), 1_490_000)
        self.assertEqual(buys[0].user_id, self.user.pk)
        self.assertEqual(buys[0].props.get("plan"), "pro")

    def test_manual_transfer_confirmation_is_a_purchase_too(self):
        """حوالهٔ بانکیِ تأییدشده توسطِ کارمند هم «خرید» حساب می‌شود."""
        store = Store.objects.create(owner=self.user, name="فروشگاه")
        payment, _ = start_payment(store=store, plan=self.plan, provider_key="manual", callback_url="http://testserver/cb", actor=self.user)
        staff = User.objects.create_user("boss", password="x", is_staff=True)
        with self.captureOnCommitCallbacks(execute=True):
            confirm_manual(payment, actor=staff, reference="123")
        self.flush()
        self.assertEqual(self.events(type="purchase").count(), 1)

    def test_failed_payment_is_not_a_purchase(self):
        """پرداختِ ناموفق (مبلغ نخواند) خرید نمی‌سازد."""
        from unittest.mock import patch

        from apps.billing.payments.base import VerifyResult

        store = Store.objects.create(owner=self.user, name="فروشگاه")
        payment, _ = start_payment(store=store, plan=self.plan, provider_key="sandbox", callback_url="http://testserver/cb", actor=self.user)
        failed = VerifyResult(paid=False, reference="", amount=0, raw={}, message="نشد")
        with patch("apps.billing.payments.sandbox.SandboxProvider.verify", return_value=failed):
            with self.captureOnCommitCallbacks(execute=True):
                verify_payment(token=payment.token)
        self.flush()
        self.assertFalse(self.events(type="purchase").exists())

    def test_user_facing_job_is_feature_usage_but_sub_jobs_are_not(self):
        """ساختِ کارِ تصویر ⇒ «استفاده: تولید تصویر»؛ پلانِ ویدیو (زیرکار) رویداد نمی‌سازد."""
        store = Store.objects.create(owner=self.user, name="فروشگاه")
        with self.captureOnCommitCallbacks(execute=True):
            Job.objects.create(store=store, type=Job.Type.IMAGE_GENERATION)
            Job.objects.create(store=store, type=Job.Type.VIDEO_SEGMENT)
        self.flush()
        uses = list(self.events(type="custom", name__startswith=events.EVENT_FEATURE_PREFIX))
        self.assertEqual(len(uses), 1)
        self.assertIn("تولید تصویر", uses[0].name)
        self.assertEqual(uses[0].props.get("feature"), "image_generation")
        self.assertEqual(uses[0].user_id, self.user.pk)


@override_settings(DEBUG=True, UPMARKET_PAYMENT=PAYMENT)
class UnpaidPaymentRearmTests(InsightCase):
    """تسکِ «پرداختِ ناتمام ⇒ سبدِ رهاشده» (برای یادآوری)."""

    def setUp(self):
        """کاربر، فروشگاه، پلنِ پولی و یک پرداختِ در انتظار."""
        super().setUp()
        self.user = User.objects.create_user("buyer", email="b@example.com", password="x")
        self.store = Store.objects.create(owner=self.user, name="فروشگاه")
        self.plan = Plan.objects.create(slug="pro", name="حرفه‌ای", price_toman=1_000_000, is_public=True)
        self.payment, _ = start_payment(store=self.store, plan=self.plan, provider_key="sandbox", callback_url="http://testserver/cb", actor=self.user)

    def _age(self, minutes):
        """پرداخت را `minutes` دقیقه کهنه می‌کند (created_at ِ عقب‌تر)."""
        Payment.objects.filter(pk=self.payment.pk).update(created_at=timezone.now() - timedelta(minutes=minutes))

    def test_fresh_payment_is_left_alone(self):
        """پرداختِ تازه (کمتر از ۳۰ دقیقه) هنوز «رها» نیست."""
        self._age(5)
        self.assertEqual(rearm_unpaid_payments(), 0)

    def test_old_unpaid_payment_becomes_cart_once(self):
        """پرداختِ ۴۰ دقیقه‌ایِ تأییدنشده یک‌بار add_to_cart می‌شود؛ اجرای دوم تکرارش نمی‌کند."""
        self._age(40)
        self.assertEqual(rearm_unpaid_payments(), 1)
        self.flush()
        self.assertEqual(rearm_unpaid_payments(), 0)
        cart = self.events(type="add_to_cart").get()
        self.assertEqual(cart.name, "%s%d" % (events.EVENT_UNPAID_PREFIX, self.payment.pk))
        self.assertEqual(cart.user_id, self.user.pk)
        self.assertTrue(cart.props.get("unpaid"))

    def test_paid_or_superseded_payment_is_skipped(self):
        """اگر بعدش پرداختِ موفق برای همان فروشگاه بوده باشد، رها حساب نمی‌شود."""
        self._age(40)
        second, _ = start_payment(store=self.store, plan=self.plan, provider_key="sandbox", callback_url="http://testserver/cb", actor=self.user)
        verify_payment(token=second.token)
        self.assertEqual(rearm_unpaid_payments(), 0)

    def test_too_old_payment_is_ignored(self):
        """پرداختِ بیش از ۴۸ ساعت قدیمی دیگر یادآوری نمی‌شود."""
        self._age(60 * 50)
        self.assertEqual(rearm_unpaid_payments(), 0)

    def test_task_is_noop_when_insight_is_off(self):
        """اتصال خاموش ⇒ تسک هیچ‌کاری نمی‌کند."""
        self._age(40)
        with override_settings(NM_INSIGHT_ACTIVE=False):
            self.assertEqual(rearm_unpaid_payments(), 0)


class GentleFlushTests(InsightCase):
    """فلاشرِ آرام: دسته‌های کوچک، همهٔ رکوردها را می‌نویسد و قفلِ نوشتن را طولانی نگه نمی‌دارد."""

    def _queue(self, n):
        """n رویدادِ سفارشیِ ساختگی (هر کدام یک بازدیدکنندهٔ جدا) در صف می‌گذارد."""
        from nm_insight.tracking import track_user

        for i in range(n):
            track_user(1000 + i, "custom", name="نمونه %d" % i)

    def test_writes_everything_in_small_batches(self):
        """۱۳۰ رکورد با دستهٔ ۵۰ ⇒ ۳ دسته (۵۰ + ۵۰ + ۳۰) و همه در دیتابیس."""
        self._queue(130)
        res = flush_gently(batch=50, pause=0, budget_seconds=30)
        self.assertEqual(res["flushed"], 130)
        self.assertEqual(res["events"], 130)
        self.assertEqual(res["batches"], 3)
        self.assertEqual(self.events(type="custom").count(), 130)

    def test_budget_leaves_the_rest_for_the_next_run(self):
        """اگر بودجهٔ زمانی تمام شود باقیِ صف برای اجرای بعدی می‌ماند (چیزی گم نمی‌شود)."""
        self._queue(120)
        first = flush_gently(batch=50, pause=0, budget_seconds=0)
        self.assertEqual(first["flushed"], 0)
        again = flush_gently(batch=50, pause=0, budget_seconds=30)
        self.assertEqual(again["flushed"], 120)

    def test_noop_when_off_or_empty(self):
        """صفِ خالی ⇒ یک دستهٔ خالی؛ اتصالِ خاموش ⇒ هیچ."""
        self.assertEqual(flush_gently(pause=0)["flushed"], 0)
        self._queue(3)
        with override_settings(NM_INSIGHT_ACTIVE=False):
            self.assertEqual(flush_gently(pause=0), {})
        self.assertEqual(self.events().count(), 0)
