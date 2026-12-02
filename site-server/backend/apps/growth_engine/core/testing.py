"""کمک‌های مشترکِ آزمون برای همهٔ ماژول‌های تستِ موتورِ رشد.

Test helpers shared by every Growth Engine test module."""
from unittest import mock

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient


class NoNetworkMixin:
    """Fails the test if anything opens a real network connection (nothing may leave the machine)."""

    def setUp(self):  # noqa: N802
        """آماده‌سازیِ دادهٔ آزمون پیش از هر تست"""
        super().setUp()
        patcher = mock.patch("socket.socket.connect", side_effect=AssertionError("a test tried to open a network connection"))
        patcher.start()
        self.addCleanup(patcher.stop)


def make_staff(username="ge-staff", **extra):
    """تابعِ کمکیِ آزمون: ساختنِ «staff»"""
    return get_user_model().objects.create_user(username, f"{username}@example.com", "pw", is_staff=True, **extra)


def make_plain_user(username="ge-user"):
    """تابعِ کمکیِ آزمون: ساختنِ «plain user»"""
    return get_user_model().objects.create_user(username, f"{username}@example.com", "pw")


def client_for(user=None) -> APIClient:
    """تابعِ کمکیِ آزمون: تابعِ «client for»"""
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


class TempMediaMixin:
    """Uploads go to a throw-away MEDIA_ROOT that is deleted after each test."""

    def setUp(self):  # noqa: N802
        """آماده‌سازیِ دادهٔ آزمون پیش از هر تست"""
        import shutil
        import tempfile

        from django.test import override_settings

        super().setUp()
        tmp = tempfile.mkdtemp(prefix="ge-test-media-")
        override = override_settings(MEDIA_ROOT=tmp)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
