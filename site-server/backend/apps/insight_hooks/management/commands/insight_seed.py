# -*- coding: utf-8 -*-
"""`manage.py insight_seed` — قیف‌ها، قانون‌های هشدار و قانونِ یادآوریِ پیش‌فرضِ NM را (اگر نیستند) می‌سازد.

بعد از `migrate` خودکار هم انجام می‌شود؛ این فرمان برای وقتی است که مالک چیزی پاک کرده یا نصبِ تازه است. بی‌خطر و تکرارپذیر.
"""
from django.core.management.base import BaseCommand

from apps.insight_hooks import seed


class Command(BaseCommand):
    """فرمانِ ساختِ ردیف‌های پیش‌فرضِ کنترل بازدید."""

    help = "ساختِ قیف‌ها و قانون‌های پیش‌فرضِ «کنترل بازدید و بازخورد مارکتینگ» (idempotent)."

    def handle(self, *args, **options):
        """`seed.seed_defaults()` را صدا می‌زند و شمارِ ساخته‌ها را چاپ می‌کند؛ اگر بسته/جدول‌ها نیست پیام می‌دهد."""
        made = seed.seed_defaults()
        if not made:
            self.stdout.write("هیچ‌چیز ساخته نشد: nm_insight نصب نیست یا migrate ِ آن اجرا نشده (python manage.py migrate nm_insight).")
            return
        self.stdout.write("ساخته شد: %d قیف، %d قانونِ هشدار، %d قانونِ یادآوری، %d ردیفِ تنظیمات." % (
            made["funnels"], made["alerts"], made["reminders"], made["settings"]))
