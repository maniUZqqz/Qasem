"""آزمونِ دودیِ ادمینِ فارسیِ تجارت: هر مدلِ ثبت‌شده صفحهٔ فهرست و «افزودن» دارد و بدونِ خطا باز می‌شود.

هدف گرفتنِ خطاهای تعریفِ ادمین (ستونِ ناموجود در `list_display`، `search_fields` یا inlineِ نادرست) است که
فقط هنگامِ باز شدنِ صفحه دیده می‌شوند. صفحهٔ ویرایشِ یک پرونده (با inlineهای خط و مرحله) و یک واژه هم سنجیده می‌شود.
"""
from __future__ import annotations

from django.contrib import admin
from django.contrib.auth.models import User
from django.urls import reverse

from .models import GlossaryTerm, Incoterm, RegParam
from .tests_base import TradeCase


class TradeAdminSmokeTests(TradeCase):
    """باز شدنِ صفحه‌های ادمین برای ابرکاربر."""

    def setUp(self):
        """ابرکاربر و ورودِ آزمایشی."""
        super().setUp()
        self.root = User.objects.create_superuser("trade-root", password="x")
        self.client.force_login(self.root)

    def trade_models(self):
        """مدل‌های اپِ trade که در ادمین ثبت شده‌اند."""
        return [m for m in admin.site._registry if m._meta.app_label == "trade"]

    def test_every_registered_model_changelist_and_add_open(self):
        """فهرست و فرمِ افزودنِ همهٔ مدل‌های ثبت‌شده ۲۰۰ می‌دهد (و دست‌کم ۳۰ مدل ثبت شده است)."""
        models = self.trade_models()
        self.assertGreaterEqual(len(models), 30)
        for m in models:
            info = (m._meta.app_label, m._meta.model_name)
            r = self.client.get(reverse("admin:%s_%s_changelist" % info))
            self.assertEqual(r.status_code, 200, f"changelist {info}")
            if admin.site._registry[m].has_add_permission(_FakeReq(self.root)):
                r = self.client.get(reverse("admin:%s_%s_add" % info))
                self.assertEqual(r.status_code, 200, f"add {info}")

    def test_change_pages_for_reference_and_content_rows(self):
        """صفحهٔ ویرایشِ یک اینکوترمز، یک پارامترِ مقرراتی و یک واژه باز می‌شود و جست‌وجو کار می‌کند."""
        for obj in (Incoterm.objects.get(code="FOB"), RegParam.objects.first(), GlossaryTerm.objects.first()):
            info = (obj._meta.app_label, obj._meta.model_name)
            r = self.client.get(reverse("admin:%s_%s_change" % info, args=[obj.pk]))
            self.assertEqual(r.status_code, 200, f"change {info}")
            r = self.client.get(reverse("admin:%s_%s_changelist" % info) + "?q=a")
            self.assertEqual(r.status_code, 200, f"search {info}")

    def test_deal_change_page_with_inlines(self):
        """صفحهٔ ویرایشِ پرونده با inlineهای خط و مرحله باز می‌شود."""
        deal = self.make_deal("import")
        r = self.client.get(reverse("admin:trade_deal_change", args=[deal.pk]))
        self.assertEqual(r.status_code, 200)
        r = self.client.get(reverse("admin:trade_deal_changelist") + "?q=" + deal.number)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, deal.number)


class _FakeReq:
    """درخواستِ ساختگیِ کمینه (فقط `user`) برای پرسیدنِ مجوزِ افزودن از ModelAdmin."""

    def __init__(self, user):
        """کاربر را نگه می‌دارد."""
        self.user = user
