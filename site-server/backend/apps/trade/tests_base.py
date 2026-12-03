"""پایهٔ مشترکِ آزمون‌های بخشِ تجارت: ساختِ فروشگاه، نقش‌ها، کلاینتِ API و دادهٔ مرجع.

دادهٔ مرجع (اینکوترمز، ارز، کشور، کانتینر، پارامتر) را مهاجرتِ `0002_seed` در دیتابیسِ آزمون می‌ریزد؛ اگر به هر دلیل نبود (مثلاً
اجرا با `--nomigrations`) `ensure_ref()` همان seederها را اجرا می‌کند. هیچ آزمونی به شبکه یا سرویسِ بیرونی وصل نمی‌شود.
"""
from __future__ import annotations

from decimal import Decimal

from django.apps import apps as django_apps
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from apps.stores.models import Membership, Store

from . import seed_ref, services
from .models_ref import ContainerType, Country, Currency, Incoterm, RegParam


def _get(name):
    """مدلِ واقعیِ اپِ trade با نام."""
    return django_apps.get_model("trade", name)


def ensure_ref() -> None:
    """اگر دادهٔ مرجعِ پایه در دیتابیس نیست، آن را می‌ریزد (idempotent)؛ HS و آموزش را نمی‌ریزد."""
    if Incoterm.objects.count() < 11:
        seed_ref.seed_countries(_get)
        seed_ref.seed_currencies(_get)
        seed_ref.seed_incoterms(_get)
        seed_ref.seed_containers(_get)
        seed_ref.seed_params(_get)
    assert Incoterm.objects.count() == 11 and Currency.objects.filter(code="USD").exists() and ContainerType.objects.exists() and RegParam.objects.exists()


class TradeCase(TestCase):
    """پایهٔ آزمون‌های DB: دو فروشگاهِ جدا (برای آزمونِ جداسازی)، کاربرانِ هر نقش و میانبرهای ساختِ پرونده."""

    def setUp(self):
        """فروشگاهِ اصلی با مالک/مدیر/بیننده/پشتیبان؛ فروشگاهِ دیگر با مالکِ خودش."""
        ensure_ref()
        self.owner = User.objects.create_user("trade-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="شرکتِ بازرگانیِ آزمون")
        self.admin = self._member("trade-admin", Membership.Role.ADMIN)
        self.viewer = self._member("trade-viewer", Membership.Role.VIEWER)
        self.support = self._member("trade-support", Membership.Role.SUPPORT)
        self.other_owner = User.objects.create_user("trade-other", password="x")
        self.other_store = Store.objects.create(owner=self.other_owner, name="فروشگاهِ دیگر")
        self.usd = Currency.objects.get(code="USD")
        self.fob = Incoterm.objects.get(code="FOB")
        self.cfr = Incoterm.objects.get(code="CFR")
        self.az = Country.objects.get(iso2="AZ")

    def _member(self, username: str, role: str) -> User:
        """کاربری با نقشِ داده‌شده در فروشگاهِ اصلی."""
        user = User.objects.create_user(username, password="x")
        Membership.objects.create(store=self.store, user=user, role=role)
        return user

    def api(self, user) -> APIClient:
        """کلاینتِ API واردشده با `user` (نامش `api` است چون `self.client` را جنگو برای کلاینتِ آزمونِ خودش نگه می‌دارد)."""
        c = APIClient()
        c.force_authenticate(user)
        return c

    def url(self, path: str, store=None) -> str:
        """نشانیِ API فروشگاهی: `/api/v1/stores/<id>/trade/<path>`."""
        return f"/api/v1/stores/{(store or self.store).id}/trade/{path}"

    def make_deal(self, direction: str = "export", **fields):
        """پرونده را از راهِ سرویس می‌سازد (با برنامهٔ مرحله‌ها)."""
        fields.setdefault("title", "پروندهٔ آزمون")
        fields.setdefault("currency", self.usd)
        fields.setdefault("incoterm", self.cfr if direction == "export" else self.fob)
        fields.setdefault("payment_method", "advance")
        return services.create_deal(self.store, self.owner, direction=direction, **fields)

    def add_line(self, deal, qty="100", unit_price="2.5", desc="Drip pipe 16mm", **extra):
        """یک سطرِ کالا به پرونده می‌افزاید و جمع را به‌روز می‌کند."""
        from .models_core import DealLine

        line = DealLine.objects.create(deal=deal, order=deal.lines.count() + 1, description_en=desc, description_fa="لولهٔ قطره‌ای", hs_code="3917",
                                       qty=Decimal(qty), unit="m", unit_price=Decimal(unit_price), **extra)
        services.recalc_totals(deal)
        return line
