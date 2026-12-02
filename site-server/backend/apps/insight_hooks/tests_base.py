# -*- coding: utf-8 -*-
"""پایهٔ مشترکِ آزمون‌های اتصالِ NM به «کنترل بازدید و بازخورد مارکتینگ».

چه می‌کند: `InsightCase` پیش از هر آزمون nm_insight را روشن می‌کند (در اجرای عادیِ آزمون‌های NM middleware و رویدادها خاموش‌اند
تا هزاران آزمونِ دیگر دست‌نخورده بمانند؛ `NM_INSIGHT_TEST_ON=1` همه را روشن می‌کند)، صفِ ردیس را با صفِ حافظه عوض می‌کند (آزمون هرگز به ردیس وابسته نیست) و ابزارِ `flush()` می‌دهد تا
رکوردهای صف را همان لحظه در دیتابیسِ آزمون بنویسد و بتوان رویدادها را خواند.

اگر بستهٔ nm_insight نصب نباشد (مثلاً یک سیستمِ توسعهٔ بی‌بسته) همهٔ این آزمون‌ها `skip` می‌شوند.
"""
from __future__ import annotations

import importlib.util
from unittest import skipUnless

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings

HAVE_PACKAGE = importlib.util.find_spec("nm_insight") is not None
INSIGHT_MIDDLEWARE = "nm_insight.middleware.InsightMiddleware"
UA_DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"


def needs_package(cls):
    """دکوراتورِ کلاسِ آزمون: اگر nm_insight نصب نیست آزمون‌های کلاس رد می‌شوند. خروجی: همان کلاس."""
    return skipUnless(HAVE_PACKAGE, "بستهٔ nm_insight نصب نیست")(cls)


def reset_package_state():
    """حافظه‌های درون‌فرایندیِ nm_insight (تنظیمات، صف، کش‌ها) را پاک می‌کند تا آزمون‌ها به هم نشت نکنند."""
    from nm_insight import experiments, flusher, geoip, runtime, store, views

    store.reset_store()
    runtime.reset()
    experiments.reset_cache()
    views._LINK_CACHE.clear()
    geoip.reset()
    flusher.reset_caches()
    cache.clear()


@needs_package
class InsightCase(TestCase):
    """کلاسِ پایه: nm_insight روشن، صفِ حافظه‌ای، اتصالِ NM فعال (`NM_INSIGHT_ACTIVE`)."""

    insight_overrides: dict = {}

    def setUp(self):
        """nm_insight را برای همین آزمون روشن می‌کند (override_settings) و حافظه‌هایش را خالی می‌کند."""
        super().setUp()
        cfg = dict(getattr(settings, "NM_INSIGHT", {}) or {})
        cfg.update({"ENABLED": True, "REDIS_URL": None, "FLUSH_THREAD": False, "SAMPLE_RATE": 1.0})
        cfg.update(self.insight_overrides)
        middleware = list(settings.MIDDLEWARE)
        if INSIGHT_MIDDLEWARE not in middleware:      # در اجرای آزمون‌ها پیش‌فرض نیست (settings.py)؛ کلاینت‌های آزمون بعد از این override ساخته می‌شوند
            middleware.append(INSIGHT_MIDDLEWARE)
        override = override_settings(NM_INSIGHT=cfg, NM_INSIGHT_ACTIVE=True, MIDDLEWARE=middleware)
        override.enable()
        self.addCleanup(override.disable)
        reset_package_state()
        self.addCleanup(reset_package_state)

    def flush(self) -> dict:
        """صفِ رکوردها را همین حالا در دیتابیس می‌نویسد (کارِ فلاشر). خروجی: دیکشنریِ نتیجهٔ `flusher.flush()`."""
        from nm_insight import flusher

        return flusher.flush()

    def events(self, **filters):
        """رویدادهای ذخیره‌شده (پس از `flush`) با فیلتر، قدیمی‌ترین اول. خروجی: QuerySet از nm_insight.models.Event."""
        from nm_insight.models import Event

        return Event.objects.filter(**filters).order_by("id")
