# -*- coding: utf-8 -*-
"""نگهبانِ ادمینِ جنگو: هر جدولی که در /admin/ دیده می‌شود نامِ فارسی دارد.

چرا: ادمین دستِ صاحبِ سیستم است؛ مدلی که `verbose_name` ندارد با نامِ خامِ انگلیسی («motion assets»، «canned replys») وسطِ فهرستِ فارسی می‌نشیند.
وقتی مدلِ تازه‌ای در ادمین ثبت می‌شود، `verbose_name` و `verbose_name_plural` ِ فارسی بدهید (و مهاجرتش را بسازید).
"""
import re

from django.contrib import admin
from django.test import SimpleTestCase
from django.utils import translation

PERSIAN = re.compile("[\u0600-\u06ff]")


class AdminNamesTests(SimpleTestCase):
    """نامِ جدول‌ها و گروه‌ها در فهرستِ ادمین."""

    def test_every_table_in_the_admin_has_a_persian_name(self):
        """هم نامِ تکی و هم نامِ جمع؛ و نامِ اپِ هر جدول."""
        with translation.override("fa"):
            bare = sorted({f"{m._meta.label}: {name}" for m in admin.site._registry
                           for name in (str(m._meta.verbose_name), str(m._meta.verbose_name_plural), str(m._meta.app_config.verbose_name))
                           if not PERSIAN.search(name)})
        self.assertEqual(bare, [])
