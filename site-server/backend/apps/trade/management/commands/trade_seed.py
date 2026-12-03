"""دستورِ `manage.py trade_seed`: دادهٔ مرجع و محتوای آموزشیِ بخشِ تجارت را (دوباره‌اجراپذیر) می‌ریزد.

بدونِ گزینه فقط ردیف‌های نبوده را می‌سازد؛ `--refresh` متنِ ردیف‌های موجود را هم از نو می‌نویسد (ویرایش‌های ادمین را بازنویسی می‌کند).
"""
from __future__ import annotations

from django.apps import apps
from django.core.management.base import BaseCommand

from apps.trade.seed_learn import seed_all


class Command(BaseCommand):
    """ریختنِ دادهٔ مرجع و آموزشی."""

    help = "دادهٔ مرجعِ تجارت (کشور، ارز، اینکوترمز، کانتینر، پارامترهای قانونی، HS) و محتوای آموزشی را می‌ریزد."

    def add_arguments(self, parser):
        """گزینهٔ --refresh."""
        parser.add_argument("--refresh", action="store_true", help="متنِ ردیف‌های موجود را هم دوباره بنویس (ویرایش‌های ادمین از بین می‌رود).")

    def handle(self, *args, **opts):
        """seed_all را روی مدل‌های واقعی اجرا و شمارش را چاپ می‌کند."""
        out = seed_all(lambda name: apps.get_model("trade", name), refresh=opts["refresh"])
        for k, v in out.items():
            self.stdout.write(f"{k}: {v}")
        self.stdout.write(self.style.SUCCESS("تمام شد."))
