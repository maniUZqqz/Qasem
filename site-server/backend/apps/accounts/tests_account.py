"""آزمون‌های حساب کاربری، خروج از دستگاه‌ها، درخواستِ بستن و خبر شدنِ کارکنان."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.customers.models import Notification

from .models import AccountState


def old_tokens(user):
    """توکن‌هایی که پنج دقیقه پیش (روی دستگاهِ دیگر) صادر شده‌اند."""
    refresh = RefreshToken.for_user(user)
    refresh.set_iat(at_time=timezone.now() - timedelta(minutes=5))
    return str(refresh.access_token), str(refresh)


class AccountTests(APITestCase):
    """صفحهٔ «حساب من»."""

    def setUp(self):
        """کاربر و یک کارمند."""
        self.user = User.objects.create_user("u", email="u@example.com", password="old-pass")
        self.staff = User.objects.create_user("boss", email="boss@example.com", password="x", is_staff=True)

    def _as(self, access):
        """درخواست‌ها با این توکن."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    def test_password_change_logs_out_other_devices(self):
        """رمزِ قدیم لازم است؛ توکنِ دستگاهِ دیگر (و تازه‌سازی‌اش) رد و توکنِ تازه پذیرفته می‌شود."""
        access, refresh = old_tokens(self.user)
        self._as(access)
        bad = self.client.post("/api/v1/auth/password/", {"old_password": "no", "new_password": "n"})
        self.assertEqual(bad.status_code, 400)
        good = self.client.post("/api/v1/auth/password/", {"old_password": "old-pass", "new_password": "new-pass"})
        self.assertEqual(good.status_code, 200, good.data)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        self.client.credentials()
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": refresh}).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": good.data["refresh"]}).status_code, 200)
        self._as(good.data["access"])
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 200)

    def test_name_and_email(self):
        """نام آزاد است؛ ایمیل رمز می‌خواهد و نباید تکراری باشد."""
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.patch("/api/v1/auth/me/", {"first_name": "مانی"}).data["first_name"], "مانی")
        self.assertEqual(self.client.patch("/api/v1/auth/me/", {"email": "n@example.com"}).status_code, 400)
        taken = self.client.patch("/api/v1/auth/me/", {"email": "boss@example.com", "password": "old-pass"})
        self.assertEqual(taken.status_code, 400)
        done = self.client.patch("/api/v1/auth/me/", {"email": "n@example.com", "password": "old-pass"})
        self.assertEqual(done.data["email"], "n@example.com")

    @override_settings(EMAIL_HOST="smtp.test", EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_close_request_is_recorded_and_staff_told(self):
        """درخواست فقط ثبت می‌شود، کارمند یک بار خبر می‌شود و حساب فعال می‌ماند."""
        self.client.force_authenticate(self.user)
        for _ in range(2):
            response = self.client.post("/api/v1/auth/close-request/", {"password": "old-pass", "reason": "r"})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(Notification.objects.filter(recipient=self.staff).count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(User.objects.get(pk=self.user.pk).is_active)
        self.client.delete("/api/v1/auth/close-request/")
        self.assertIsNone(AccountState.objects.get(user=self.user).closure_requested_at)

    @override_settings(EMAIL_HOST="smtp.test", EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_contact_form_reaches_staff(self):
        """پیامِ فرمِ تماس اعلان و ایمیل می‌سازد و کارمند آن را در زنگِ پنل می‌بیند."""
        response = self.client.post("/api/v1/leads/", {"name": "ali", "email": "a@example.com", "message": "سلام، سؤال دارم"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(mail.outbox[0].to, ["boss@example.com"])
        self.client.force_authenticate(self.staff)
        bell = self.client.get("/api/v1/notifications/?unread=true").data
        self.assertEqual(bell["unread_count"], 1)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get("/api/v1/notifications/").data["unread_count"], 0)


class PersianErrorTests(APITestCase):
    """خطاهای ثبت‌نام و ورود باید فارسی باشند."""

    def _no_english(self, data):
        """هیچ متنِ خطایی واژهٔ انگلیسی نداشته باشد (کلیدِ خانه‌ها مهم نیست)."""
        values = data.values() if isinstance(data, dict) else data
        for value in values:
            if isinstance(value, (dict, list)):
                self._no_english(value)
            else:
                self.assertNotRegex(str(value), r"[A-Za-z]{3,}")

    def test_register_and_login_errors(self):
        """خالی، ایمیلِ نادرست، نامِ تکراری و رمزِ اشتباه."""
        User.objects.create_user("taken", email="t@example.com", password="x")
        for body in ({}, {"username": "", "email": "", "password": ""},
                     {"username": "taken", "email": "bad", "password": "abc"},
                     {"username": "a b!", "email": "n@example.com", "password": "abc"}):
            res = self.client.post("/api/v1/auth/register/", body, format="json")
            self.assertEqual(res.status_code, 400, body)
            self._no_english(res.json())
        for body in ({}, {"username": "taken", "password": "wrong"}):
            res = self.client.post("/api/v1/auth/login/", body, format="json")
            self.assertIn(res.status_code, (400, 401), body)
            data = res.json()
            data.pop("code", None)
            self._no_english(data)
