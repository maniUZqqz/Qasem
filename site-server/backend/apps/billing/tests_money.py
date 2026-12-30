"""آزمون‌های «پول و حساب»: آزمایشی با ?plan=، درگاهِ آزمایشی، رسیدِ واریز از سرتاسر، فاکتور و خبرها."""
import io

from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image
from rest_framework.test import APITestCase

from apps.customers.models import Notification
from apps.stores.models import Store

from .models import Plan, Subscription
from .payment_models import Payment
from .payments import available_providers, default_provider_key

PAY = {
    "PERIOD_DAYS": 30, "GRACE_DAYS": 3, "CALLBACK_BASE": "http://testserver", "PANEL_URL": "http://panel",
    "MANUAL_ACCOUNT_INFO": "IR-TEST-ACCOUNT", "ZARINPAL_MERCHANT_ID": "",
}


def picture(name="r.png"):
    """یک عکسِ واقعیِ کوچک به‌عنوانِ رسید."""
    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@override_settings(UPMARKET_PAYMENT=PAY, EMAIL_HOST="smtp.test",
                   EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ManualPaymentTests(APITestCase):
    """مسیرِ کاملِ کارت‌به‌کارت از ثبت‌نام تا فعال شدن."""

    def setUp(self):
        """دو پلن، یک مالک، یک کارمند و یک غریبه."""
        Plan.objects.create(slug="trial", name="آزمایشی", is_trial=True, trial_days=14, images=5, is_public=False)
        self.pro = Plan.objects.create(slug="pro", name="حرفه‌ای", price_toman=1_490_000, images=15)
        self.owner = User.objects.create_user("owner", email="owner@example.com", password="x")
        self.staff = User.objects.create_user("boss", email="boss@example.com", password="x", is_staff=True, is_superuser=True)
        self.other = User.objects.create_user("other", password="x")
        self.store = Store.objects.create(owner=self.owner, name="فروشگاه")
        self.client.force_authenticate(self.owner)
        self.base = f"/api/v1/stores/{self.store.id}"

    def _pay(self):
        """شروعِ پرداختِ دستی و برگرداندنِ ردیفش."""
        response = self.client.post(f"{self.base}/payments/", {"plan": "pro", "provider": "manual"})
        self.assertEqual(response.status_code, 201, response.data)
        return Payment.objects.get(pk=response.data["payment_id"])

    def _send(self, payment, upload=None, tracking="۱۲۳۴۵۶"):
        """فرستادنِ رسید."""
        data = {"tracking_number": tracking}
        if upload is not False:
            data["receipt"] = upload or picture()
        return self.client.post(f"{self.base}/payments/{payment.pk}/receipt/", data, format="multipart")

    def test_plan_from_signup_link_keeps_the_trial(self):
        """?plan=pro فقط «خواسته» می‌شود؛ آزمایشی و روزهایش می‌مانند."""
        response = self.client.post(f"{self.base}/subscription/", {"plan": "pro"})
        self.assertEqual(response.data["status"], "TRIALING")
        snap = self.client.get(f"{self.base}/usage/").data
        self.assertFalse(snap["blocked"])
        self.assertTrue(snap["subscription"]["is_trial"])
        self.assertEqual(snap["subscription"]["wanted_plan"]["slug"], "pro")
        self.assertGreaterEqual(snap["subscription"]["days_left"], 13)

    def test_receipt_to_active_subscription_and_invoice(self):
        """رسید ⇐ در حالِ بررسی ⇐ تأییدِ کارمند در مدیریت ⇐ پلن فعال، روزهای آزمایشی حفظ، فاکتور و خبر."""
        payment = self._pay()
        self.assertEqual(self._pay().pk, payment.pk)          # دکمهٔ دوباره فاکتورِ دوم نمی‌سازد
        response = self._send(payment)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["review_state"], "in_review")
        payment.refresh_from_db()
        self.assertEqual(payment.tracking_number, "123456")
        self.assertTrue(Notification.objects.filter(recipient=self.staff).exists())
        self.assertEqual(mail.outbox[-1].to, ["boss@example.com"])

        self.client.force_authenticate(None)
        self.client.force_login(self.staff)
        change = reverse("admin:billing_payment_change", args=[payment.pk])
        self.assertContains(self.client.get(change), "دیدن رسید")
        self.assertEqual(self.client.get(reverse("admin:billing_payment_receipt", args=[payment.pk])).status_code, 200)
        self.client.post(change, {"decision": "approve", "reject_reason": ""})
        self.client.logout()

        sub = Subscription.objects.get(store=self.store)
        self.assertEqual((sub.status, sub.plan.slug), ("ACTIVE", "pro"))
        self.assertGreaterEqual(sub.days_left, 42)
        self.assertEqual(mail.outbox[-1].to, ["owner@example.com"])
        self.client.force_authenticate(self.owner)
        history = self.client.get(f"{self.base}/billing/").data["payments"][0]
        self.assertEqual(history["review_state"], "approved")
        invoice = self.client.get(f"{self.base}/invoices/{history['invoice_number']}/")
        self.assertEqual(invoice.status_code, 200)
        self.assertTrue(invoice.data["paid"])
        self.assertEqual(invoice.data["amount_toman"], 1_490_000)
        bell = self.client.get("/api/v1/notifications/?unread=true").data
        self.assertIn("BILLING", [n["type"] for n in bell["results"]])

    def test_rejection_shows_reason_and_allows_a_new_receipt(self):
        """رد با دلیل به مشتری می‌رسد و رسیدِ تازه دوباره بررسی می‌شود."""
        from .payment_services import reject_manual

        payment = self._pay()
        self._send(payment)
        reject_manual(payment, actor=self.staff, reason="مبلغ کمتر است")
        row = self.client.get(f"{self.base}/billing/").data["payments"][0]
        self.assertEqual((row["review_state"], row["reject_reason"]), ("rejected", "مبلغ کمتر است"))
        self.assertEqual(Subscription.objects.get(store=self.store).status, "TRIALING")
        self.assertEqual(self._send(payment).data["review_state"], "in_review")

    def test_bad_files_and_strangers_are_refused(self):
        """فایلِ غیرِ عکس/PDF، فایلِ بزرگ و نبودنِ شمارهٔ پیگیری رد می‌شود؛ غریبه چیزی نمی‌بیند."""
        payment = self._pay()
        fake = SimpleUploadedFile("r.png", b"<html>x</html>", content_type="image/png")
        self.assertEqual(self._send(payment, fake).status_code, 400)
        self.assertEqual(self._send(payment, False).status_code, 400)
        self.assertEqual(self._send(payment, tracking="").status_code, 400)
        with override_settings(RECEIPT_MAX_MB=0):
            self.assertEqual(self._send(payment).status_code, 400)
        pdf = SimpleUploadedFile("r.pdf", b"%PDF-1.4 x", content_type="application/pdf")
        self.assertEqual(self._send(payment, pdf).status_code, 200)
        url = f"{self.base}/payments/{payment.pk}/receipt/"
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self._send(payment).status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(url).status_code, 401)
        payment.refresh_from_db()
        self.assertNotIn("media", payment.receipt.path.replace("\\", "/").split("billing-receipts")[0].rsplit("/", 2)[-2])

    def test_visiting_the_callback_cannot_spoil_a_transfer(self):
        """بازدیدِ callback با شمارهٔ فاکتور واریزِ دستی را ناموفق نمی‌کند."""
        payment = self._pay()
        self.client.get(f"/api/v1/payments/callback/?Authority={payment.token}")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)


class SandboxSwitchTests(APITestCase):
    """درگاهِ آزمایشی فقط با تنظیمِ صریح."""

    @override_settings(DEBUG=True, UPMARKET_PAYMENT={"MANUAL_ACCOUNT_INFO": ""})
    def test_debug_alone_offers_nothing(self):
        """DEBUG روشن به‌تنهایی درگاهِ آزمایشی نمی‌آورد."""
        self.assertEqual([p.key for p in available_providers()], [])

    @override_settings(UPMARKET_PAYMENT={"SANDBOX": True, "MANUAL_ACCOUNT_INFO": "IR", "DEFAULT_PROVIDER": "sandbox"})
    def test_sandbox_never_beats_a_real_provider(self):
        """حتی روشن و انتخاب‌شده، بر واریزِ واقعی مقدم نیست."""
        self.assertEqual(default_provider_key(), "manual")
