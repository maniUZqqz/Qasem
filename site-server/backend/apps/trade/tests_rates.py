"""آزمونِ دریافتِ اختیاریِ نرخِ ارز (`rates.py`): پیش‌فرض خاموش، فقط نشانیِ عمومی، قالب‌های پاسخ و ذخیره.

هیچ آزمونی به شبکه وصل نمی‌شود: نشانی‌ها آی‌پیِ مستقیم‌اند (برای بررسیِ «عمومی/خصوصی» نیازی به DNS نیست) و
پاسخ از راهِ پارامترِ `http_get` تزریق می‌شود.
"""
from __future__ import annotations

from decimal import Decimal

from django.utils import timezone

from . import params, rates
from .models_core import ExchangeRate
from .services import TradeError
from .tests_base import TradeCase

PUBLIC_URL = "http://93.184.216.34/rates.json"  # آی‌پیِ عمومیِ نمونه؛ فقط برای سنجشِ «عمومی بودن»، هیچ تماسی گرفته نمی‌شود


class RatesFetchTests(TradeCase):
    """دریافتِ اختیاریِ نرخ."""

    def enable(self, url=PUBLIC_URL):
        """دریافتِ نرخ را برای فروشگاهِ آزمون روشن می‌کند."""
        s = params.get_settings(self.store)
        s.rates_url, s.rates_enabled = url, True
        s.save()

    def test_disabled_by_default_api_and_service(self):
        """تا مدیر روشن نکرده، هم سرویس و هم API با کدِ `rates_disabled` رد می‌کنند."""
        with self.assertRaises(TradeError) as cm:
            rates.fetch_rates(self.store, self.owner, http_get=lambda u, t: self.fail("نباید تماس گرفته شود"))
        self.assertEqual(cm.exception.code, "rates_disabled")
        r = self.api(self.owner).post(self.url("rates/fetch/"), {}, format="json")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "rates_disabled"))

    def test_viewer_cannot_fetch(self):
        """بیننده اجازهٔ نوشتن ندارد، پس دریافتِ نرخ برایش ۴۰۳ است."""
        self.enable()
        self.assertEqual(self.api(self.viewer).post(self.url("rates/fetch/"), {}, format="json").status_code, 403)

    def test_private_and_bad_urls_rejected(self):
        """نشانیِ محلی، شبکهٔ خصوصی، لینک‌لوکال و پروتکلِ غیرِ http رد می‌شود (SSRF)."""
        for url, code in (("http://127.0.0.1/r.json", "private_url"), ("http://10.0.0.5/r.json", "private_url"), ("http://192.168.1.10/r.json", "private_url"),
                          ("http://169.254.169.254/latest", "private_url"), ("ftp://93.184.216.34/r", "bad_url"), ("", "bad_url")):
            with self.assertRaises(TradeError, msg=url) as cm:
                rates.check_public_url(url)
            self.assertEqual(cm.exception.code, code, url)
        self.assertEqual(rates.check_public_url(PUBLIC_URL), PUBLIC_URL)
        self.enable("http://127.0.0.1/r.json")
        with self.assertRaises(TradeError) as cm:
            rates.fetch_rates(self.store, self.owner, http_get=lambda u, t: self.fail("نباید تماس گرفته شود"))
        self.assertEqual(cm.exception.code, "private_url")

    def test_parse_both_formats_and_unknown(self):
        """قالبِ {rates:{کد:نرخ}} و فهرستِ [{code, rate}] پذیرفته می‌شود؛ هر چیزِ دیگر ⇒ `bad_format`."""
        pairs, meta = rates.parse_rates({"as_of": "2026-12-03T10:00:00", "kind": "free", "source": "نمونه", "rates": {"usd": 600000, "EUR": "650000.5"}})
        self.assertEqual(pairs, [("USD", Decimal("600000")), ("EUR", Decimal("650000.5"))])
        self.assertEqual((meta["kind"], meta["source"]), ("free", "نمونه"))
        pairs, meta = rates.parse_rates([{"code": "aed", "rate": 163000}])
        self.assertEqual((pairs, meta), ([("AED", Decimal("163000"))], {}))
        with self.assertRaises(TradeError) as cm:
            rates.parse_rates({"hello": 1})
        self.assertEqual(cm.exception.code, "bad_format")

    def test_fetch_saves_valid_rates_only(self):
        """ارزِ ناشناخته، نرخِ صفر/منفی و IRR ذخیره نمی‌شوند؛ منبع، نوع و زمانِ پاسخ حفظ می‌شود."""
        self.enable()
        calls = []

        def fake_get(url, timeout):
            """پاسخِ ساختگی؛ نشانی و مهلت را ثبت می‌کند."""
            calls.append((url, timeout))
            return {"as_of": "2026-12-03T10:00:00", "kind": "free", "source": "پاسخِ آزمایشی",
                    "rates": {"USD": 600000, "EUR": 650000, "XXX": 5, "AED": 0, "IRR": 1, "CNY": -3}}

        out = rates.fetch_rates(self.store, self.owner, http_get=fake_get)
        self.assertEqual(calls, [(PUBLIC_URL, 10)])
        self.assertEqual((out["saved"], out["source"]), (2, "پاسخِ آزمایشی"))
        rows = {r.currency.code: r for r in ExchangeRate.objects.filter(store=self.store)}
        self.assertEqual(set(rows), {"USD", "EUR"})
        self.assertEqual(rows["USD"].rate_irr, Decimal("600000"))
        self.assertEqual((rows["USD"].kind, rows["USD"].source), ("free", "پاسخِ آزمایشی"))
        self.assertTrue(timezone.is_aware(rows["USD"].as_of))
        self.assertEqual(rows["USD"].as_of.year, 2026)
        self.assertEqual(ExchangeRate.objects.filter(store=self.other_store).count(), 0)

    def test_unknown_kind_falls_back_to_manual_and_failures_wrapped(self):
        """نوعِ ناشناخته «دستی» ثبت می‌شود؛ خطای شبکه/JSON به `fetch_failed` تبدیل می‌شود (بدونِ نشتِ جزئیات)."""
        self.enable()
        rates.fetch_rates(self.store, self.owner, http_get=lambda u, t: {"kind": "weird", "rates": {"USD": 1}})
        self.assertEqual(ExchangeRate.objects.get(store=self.store).kind, "manual")

        def boom(url, timeout):
            """شبکهٔ خراب."""
            raise ConnectionError("secret-internal-detail")

        with self.assertRaises(TradeError) as cm:
            rates.fetch_rates(self.store, self.owner, http_get=boom)
        self.assertEqual(cm.exception.code, "fetch_failed")
        self.assertNotIn("secret-internal-detail", cm.exception.message)
        with self.assertRaises(TradeError) as cm:
            rates.fetch_rates(self.store, self.owner, http_get=lambda u, t: {"rates": {"USD": "abc"}})
        self.assertEqual(cm.exception.code, "fetch_failed")
