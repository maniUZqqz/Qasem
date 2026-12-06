"""آزمون‌های «پاک‌سازیِ منوی پنل» (۱۴۰۵/۰۹/۱۵): صفحهٔ یک‌شبهٔ «امشب» از منو رفته و به زبانهٔ «برنامهٔ زمانیِ پردازش» تبدیل شده؛
«راهنمای آزمونِ بخش‌ها» ابزارِ کارکنان است؛ نامِ ماشین یا فروشگاهِ مشخص در متنِ عمومیِ منو نیست.
اجرا: `python manage.py test apps.panel.tests_menu`
"""
# ── نقشهٔ فایل ──
# اجزای اصلی: MenuCleanupTests
# وابسته به: panel.registry، panel.models، panel.migrations.0002_retire_tonight_page
# آزمون‌شونده: panel.registry (RETIRED_PAGES، STAFF_ONLY_PAGES، compute_schedule)، migration ِ 0002
import importlib
from pathlib import Path

from django.apps import apps as django_apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from . import registry
from .models import PanelPage


def _keys() -> set:
    """کلیدِ همهٔ صفحه‌های دفترِ پنل در registry.py."""
    return {p[0] for _sk, _t, _s, _d, pages in registry.SECTIONS for p in pages}


class MenuCleanupTests(TestCase):
    """دفترِ پنل بعد از پاک‌سازی: «امشب» نیست، «برنامهٔ زمانی» هست، «راهنمای آزمون» فقط کارکنان."""

    def setUp(self):
        """دفتر را seed می‌کند و یک کاربرِ عادی و یک کارمند می‌سازد."""
        registry.seed()
        U = get_user_model()
        self.user = U.objects.create_user("u", "u@x.io", "pw")
        self.staff = U.objects.create_user("s", "s@x.io", "pw", is_staff=True)

    def _flags(self, user) -> dict:
        """پرچم‌های صفحه‌های پنل برای یک کاربر (GET /api/v1/panel/flags/)."""
        c = APIClient()
        c.force_authenticate(user)
        return c.get("/api/v1/panel/flags/").data["pages"]

    def test_the_one_night_page_is_gone_and_the_schedule_tab_is_there(self):
        """«compute_tonight» از دفتر رفته و ردیفش seed نمی‌شود؛ «compute_schedule» در بخشِ ابزارها و فقط‌کارکنان ساخته می‌شود."""
        self.assertNotIn("compute_tonight", _keys())
        self.assertIn("compute_tonight", registry.RETIRED_PAGES)
        self.assertFalse(PanelPage.objects.filter(key="compute_tonight").exists())
        page = PanelPage.objects.get(key="compute_schedule")
        self.assertEqual((page.section.key, page.path, page.staff_only), ("tools", "/tools/compute/schedule", True))
        self.assertFalse(self._flags(self.user)["compute_schedule"])
        self.assertTrue(self._flags(self.staff)["compute_schedule"])

    def test_the_test_guide_is_a_staff_tool(self):
        """«راهنمای آزمونِ بخش‌ها» برای کاربرِ عادی خاموش و برای کارمند روشن است (مسیرش سرِ جایش می‌ماند)."""
        self.assertIn("test_guide", registry.STAFF_ONLY_PAGES)
        self.assertTrue(PanelPage.objects.get(key="test_guide").staff_only)
        self.assertFalse(self._flags(self.user)["test_guide"])
        self.assertTrue(self._flags(self.staff)["test_guide"])
        self.assertEqual(PanelPage.objects.get(key="test_guide").path, "/stores/:id/test-guide")

    def test_the_data_migration_cleans_an_existing_install(self):
        """نصبِ موجود: ردیفِ «امشب» پاک و «راهنمای آزمون» فقط‌کارکنان می‌شود؛ دوباره اجرا هم بی‌خطاست (و ردیفی که نیست نادیده است)."""
        tools = PanelPage.objects.get(key="compute").section
        PanelPage.objects.create(key="compute_tonight", section=tools, title="امشب", path="/tools/compute/tonight", staff_only=True)
        PanelPage.objects.filter(key="test_guide").update(staff_only=False)
        mig = importlib.import_module("apps.panel.migrations.0002_retire_tonight_page")
        mig.retire_and_restrict(django_apps, None)
        mig.retire_and_restrict(django_apps, None)
        self.assertFalse(PanelPage.objects.filter(key="compute_tonight").exists())
        self.assertTrue(PanelPage.objects.get(key="test_guide").staff_only)
        registry.seed()
        self.assertFalse(PanelPage.objects.filter(key="compute_tonight").exists(), "seed صفحهٔ برداشته‌شده را برنمی‌گرداند")

    def test_no_machine_or_owner_names_in_the_public_menu_texts(self):
        """عنوان و توضیحِ دفتر نامِ ماشین‌های مالک را ندارد و واژهٔ «امشب» برچسبِ هیچ صفحه‌ای نیست."""
        blob = " ".join(str(x) for _sk, t, _s, d, pages in registry.SECTIONS for x in (t, d, *[v for p in pages for v in p[:4]]))
        for bad in ("DESKTOP-", "EAFBTGQ", "D1292JE"):
            self.assertNotIn(bad, blob)
        for _sk, _t, _s, _d, pages in registry.SECTIONS:
            for key, title, *_rest in pages:
                self.assertNotIn("امشب", title, key)

    def test_frontend_registry_matches_for_the_changed_keys(self):
        """registry.ts هم «compute_tonight» را ندارد و «compute_schedule» را به‌صورتِ زبانه (menu: false) و فقط‌کارکنان دارد."""
        path = Path(settings.BASE_DIR).parent / "frontend" / "src" / "features" / "panel" / "registry.ts"
        if not path.is_file():
            self.skipTest("frontend/src/features/panel/registry.ts در این نسخه نیست")
        text = path.read_text(encoding="utf-8")
        self.assertNotIn("compute_tonight", text)
        line = next(ln for ln in text.splitlines() if 'key: "compute_schedule"' in ln)
        self.assertIn("menu: false", line)
        self.assertIn("staffOnly: true", line)
        guide = next(ln for ln in text.splitlines() if 'key: "test_guide"' in ln)
        self.assertIn("staffOnly: true", guide)
