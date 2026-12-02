"""آزمون‌های «panel» — موضوع: عمومی (4 آزمون در 1 کلاس).
کلاس‌ها: PanelFlagsTests.
اجرا: `python manage.py test apps.panel.tests`
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from . import registry
from .models import PanelFeature, PanelPage, PanelSection


class PanelFlagsTests(TestCase):
    """مجموعهٔ آزمون‌های «Panel Flags Tests» (پایه: TestCase)."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (ساختِ دادهٔ لازم پیش از اجرای هر متد)."""
        registry.seed()
        U = get_user_model()
        self.user = U.objects.create_user("u", "u@x.io", "pw")
        self.staff = U.objects.create_user("s", "s@x.io", "pw", is_staff=True)

    def test_seed_is_idempotent_and_keeps_state(self):
        """آزمون: seed is idempotent and keeps state."""
        n = PanelPage.objects.count()
        PanelPage.objects.filter(key="analytics").update(enabled=False)
        registry.seed()
        self.assertEqual(PanelPage.objects.count(), n)
        self.assertFalse(PanelPage.objects.get(key="analytics").enabled)

    def test_flags_shape_and_cascade(self):
        """آزمون: flags shape and cascade. فراخوانی: GET /api/v1/panel/flags/."""
        PanelPage.objects.filter(key="studio").update(enabled=False)
        PanelSection.objects.filter(key="market").update(enabled=False)
        c = APIClient()
        c.force_authenticate(self.user)
        data = c.get("/api/v1/panel/flags/").data
        self.assertFalse(data["pages"]["studio"])
        self.assertFalse(data["features"]["studio.video"], "قابلیتِ صفحهٔ خاموش هم خاموش است")
        self.assertFalse(data["pages"]["competitors"], "صفحهٔ دستهٔ خاموش هم خاموش است")
        self.assertTrue(data["pages"]["analytics"])
        self.assertFalse(data["pages"]["crm"], "صفحهٔ کارکنان برای کاربرِ عادی خاموش است")
        c.force_authenticate(self.staff)
        self.assertTrue(c.get("/api/v1/panel/flags/").data["pages"]["crm"])

    def test_anonymous_rejected(self):
        """آزمون: anonymous rejected."""
        self.assertIn(APIClient().get("/api/v1/panel/flags/").status_code, (401, 403))

    def test_feature_toggle(self):
        """آزمون: feature toggle. فراخوانی: GET /api/v1/panel/flags/."""
        PanelFeature.objects.filter(key="products.onboarding").update(enabled=False)
        c = APIClient()
        c.force_authenticate(self.user)
        data = c.get("/api/v1/panel/flags/").data
        self.assertFalse(data["features"]["products.onboarding"])
        self.assertTrue(data["pages"]["products"])
