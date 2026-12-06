"""آزمون‌های «common» — موضوع: api errors (3 آزمون در 2 کلاس).
کلاس‌ها: StockTextTests، MissingAssetApiTests.
اجرا: `python manage.py test apps.common.tests_api_errors`
"""

from django.contrib.auth.models import User
from django.http import Http404
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from . import api_errors


class StockTextTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Stock Text Tests» (پایه: SimpleTestCase)."""

    def test_the_stock_english_404_texts_are_matched(self):
        """آزمون: the stock english 404 texts are matched."""
        for text in ["No AudioAsset matches the given query.", "Not found.", "No Product matches the given query"]:
            self.assertTrue(api_errors._STOCK_404.match(text), text)

    def test_a_views_own_persian_text_is_not_touched(self):
        """آزمون: a views own persian text is not touched."""
        self.assertFalse(api_errors._STOCK_404.match("فایلِ این صدا آماده نیست."))


class MissingAssetApiTests(TestCase):
    """مجموعهٔ آزمون‌های «Missing Asset Api Tests» (پایه: TestCase)."""

    def test_a_missing_audio_take_says_so_in_persian(self):
        """آزمون: a missing audio take says so in persian. وضعیتِ مورد انتظار: 404."""
        from apps.stores.models import Store

        owner = User.objects.create_user("err-owner", password="x")
        store = Store.objects.create(owner=owner, name="فروشگاه")
        api = APIClient()
        api.force_authenticate(owner)
        r = api.post(f"/api/v1/stores/{store.pk}/audio/assets/99999/retry/")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.data["detail"], api_errors.NOT_FOUND_FA)
        self.assertEqual(r.data["error"]["code"], "not_found")
        self.assertNotIn("matches the given query", str(r.data))


class IntOverflowTests(TestCase):
    """عددِ صحیحِ بسیار بزرگ در ورودیِ API ۴۰۰ فارسی است، نه ۵۰۰ (دورِ ششم: ``/jobs/?store=99999999999999999999`` پیش‌تر OverflowError می‌داد)."""

    def test_handler_maps_only_the_sql_int_overflow(self):
        """``OverflowError`` ِ «too large» ⇒ ۴۰۰ با کدِ number_too_big؛ OverflowError ِ بی‌ربط و استثناهای دیگر دست‌نخورده می‌مانند (None ⇒ ۵۰۰)."""
        r = api_errors.exception_handler(OverflowError("Python int too large to convert to SQLite INTEGER"), {})
        self.assertEqual((r.status_code, r.data["error"]["code"]), (400, "number_too_big"))
        self.assertEqual(r.data["detail"], api_errors.NUMBER_TOO_BIG_FA)
        self.assertIsNone(api_errors.exception_handler(OverflowError("math range error"), {}))
        self.assertIsNone(api_errors.exception_handler(RuntimeError("boom"), {}))
        self.assertFalse(api_errors._is_int_overflow(ValueError("too large")))

    def test_jobs_list_with_huge_store_or_script_id_is_not_a_500(self):
        """فهرستِ کارها با ``?store=`` و ``?product_id=`` ِ بزرگ: ۴۰۰ یا فهرستِ خالی؛ هرگز ۵۰۰ و هرگز کارِ فروشگاهِ دیگر."""
        owner = User.objects.create_user("ovf-owner", password="x")
        api = APIClient()
        api.raise_request_exception = False
        api.force_authenticate(owner)
        for q in ("store=99999999999999999999", "store=" + "9" * 400, "product_id=99999999999999999999", "script_id=" + "9" * 30, "store=abc", "store=1e5"):
            r = api.get(f"/api/v1/jobs/?{q}")
            self.assertIn(r.status_code, (200, 400), (q, r.status_code))
            if r.status_code == 400:
                self.assertEqual(r.json()["error"]["code"], "number_too_big", q)

    def test_site_import_with_huge_store_id_is_not_a_500(self):
        """``POST /site-import/`` با ``store_id`` ِ بسیار بزرگ ⇒ ۴۰۴ یا ۴۰۰ (نه ۵۰۰)؛ هیچ ورودی ساخته نمی‌شود."""
        from apps.site_import.models import SiteImport

        owner = User.objects.create_user("ovf-import", password="x")
        api = APIClient()
        api.raise_request_exception = False
        api.force_authenticate(owner)
        for sid in ("99999999999999999999", 10 ** 30, "9" * 500, -5, "abc", [1]):
            r = api.post("/api/v1/site-import/", {"url": "https://example.com/", "store_id": sid}, format="json")
            self.assertIn(r.status_code, (400, 404), (sid, r.status_code))
        self.assertEqual(SiteImport.objects.count(), 0)
