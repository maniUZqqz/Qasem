"""نامِ فارسیِ برند (``apps/stores/brand.py`` + ``Store.brand_name_fa``): انتخابِ نمایشی، سریالایزر و پرکردنِ اولیهٔ مهاجرت."""
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from . import brand
from .models import Store, StoreProfile


def make(name: str, pron: dict | None = None, fa: str = "") -> Store:
    """فروشگاهِ ساختگی با نام، تلفظ و نامِ فارسیِ دلخواه."""
    owner = User.objects.create_user(f"br-{User.objects.count()}", password="x")
    s = Store.objects.create(owner=owner, name=name, brand_name_fa=fa)
    StoreProfile.objects.update_or_create(store=s, defaults={"pronunciations": pron or {}})
    return Store.objects.get(pk=s.pk)                                        # نمونهٔ تازه: پروفایلِ کَش‌شدهٔ سیگنال نباید جلوی دادهٔ تازه را بگیرد


class BrandDisplayNameTests(TestCase):
    """ترتیبِ انتخاب: صریح ⇒ تلفظِ سادهٔ نامِ لاتین ⇒ خودِ نام."""

    def test_precedence(self):
        """نامِ لاتین با تلفظِ ساده ⇒ فارسی؛ تلفظِ دارای اعراب/فاصله نه؛ فارسی‌نام همان؛ صریح بر همه مقدم."""
        self.assertEqual(brand.display_name(make("ABAone", {"ABAone": "اباوان"})), "اباوان")
        self.assertEqual(brand.display_name(make("Chagher", {"Chagher": "چَغَر"})), "Chagher")
        self.assertEqual(brand.display_name(make("چغر", {"Chagher": "چغر"})), "چغر")
        self.assertEqual(brand.display_name(make("ABAone", {"ABAone": "اباوان"}, fa="آباوان")), "آباوان")
        self.assertEqual(brand.display_name(None), "")
        self.assertEqual(brand.hashtag_names(make("ABAone", {"ABAone": "اباوان"})), ["اباوان", "ABAone"])

    def test_latin_name_detection(self):
        """فقط نامِ دارای حرفِ لاتین و بدونِ حرفِ فارسی لاتین‌نام است."""
        self.assertTrue(brand.is_latin_name("ABAone"))
        self.assertFalse(brand.is_latin_name("چغر Chagher"))
        self.assertFalse(brand.is_latin_name("۱۲۳"))

    def test_serializer_and_patch_expose_the_field(self):
        """GET/PATCH /stores/<id>/ فیلدِ brand_name_fa را می‌خواند و می‌نویسد."""
        s = make("ABAone")
        c = APIClient()
        c.force_authenticate(s.owner)
        r = c.patch(f"/api/v1/stores/{s.pk}/", {"brand_name_fa": "اباوان"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["brand_name_fa"], "اباوان")
        self.assertEqual(c.get(f"/api/v1/stores/{s.pk}/").data["brand_name_fa"], "اباوان")

    def test_migration_backfill_rule(self):
        """قاعدهٔ پرکردنِ اولیهٔ مهاجرت: فقط نامِ لاتین با تلفظِ ساده؛ هیچ ردیفِ پُری عوض نمی‌شود."""
        import importlib

        from django.apps import apps as django_apps

        mig = importlib.import_module("apps.stores.migrations.0013_store_brand_name_fa")
        a, b, c = make("ABAone", {"ABAone": "اباوان"}), make("Zed", {"Zed": "زد زد"}), make("ABAtwo", {"ABAtwo": "اباتو"}, fa="کاربر")
        mig.backfill(django_apps, None)
        a.refresh_from_db(), b.refresh_from_db(), c.refresh_from_db()
        self.assertEqual((a.brand_name_fa, b.brand_name_fa, c.brand_name_fa), ("اباوان", "", "کاربر"))
