"""پاک‌کردنِ کلیشهٔ بی‌ربط از ایده‌های ذخیره‌شدهٔ فروشگاه‌ها (مثلِ «بدونِ ادعای علمی یا پزشکی» در فروشگاهِ آبیاری).

    python manage.py ideabank_clean                 # همهٔ فروشگاه‌ها
    python manage.py ideabank_clean --store 39      # یک فروشگاه
    python manage.py ideabank_clean --dry-run       # فقط بشمار، ننویس

قاعده همان ``fill.strip_irrelevant`` است که هر راهِ ساختنِ ایده (فرمول، هوش مصنوعی، کاربر، کپی) هم می‌گذراند؛ فروشگاهِ حوزهٔ سلامت/ورزش دست‌نخورده می‌ماند.
اجرای دوباره بی‌اثر است؛ هیچ‌چیز منتشر یا فرستاده نمی‌شود.
"""
from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.ideabank import fill
from apps.ideabank.models import StoreIdea
from apps.stores.models import Store


class Command(BaseCommand):
    """دستورِ manage.py ideabank_clean: کلیشهٔ بی‌ربطِ حوزه را از متنِ ایده‌های ذخیره‌شده برمی‌دارد."""
    help = "برداشتنِ جمله‌های کلیشه‌ایِ بی‌ربط به حوزهٔ فروشگاه از ایده‌های ذخیره‌شده (idempotent)"

    def add_arguments(self, parser):
        """گزینه‌ها: --store (شناسه؛ پیش‌فرض همه)، --dry-run (فقط بشمار).

        ورودی: parser.
        """
        parser.add_argument("--store", type=int, default=0, help="شناسهٔ فروشگاه؛ ۰ = همه")
        parser.add_argument("--dry-run", action="store_true", help="فقط بشمار؛ چیزی ننویس")

    def handle(self, *args, **o):
        """ایده‌های فروشگاه(ها) را می‌خواند و برای فروشگاهِ غیرِ سلامت متنِ کلیشه‌دار را بازنویسی می‌کند؛ شمارِ هر فروشگاه را چاپ می‌کند.

        ورودی: *args, **o. مدل‌ها ⇐ خواندن/نوشتن: StoreIdea؛ خواندن: Store. اثر جانبی: نوشتن در دیتابیس (مگر --dry-run).
        """
        stores = Store.objects.filter(pk=o["store"]) if o["store"] else Store.objects.all()
        total = 0
        for store in stores.order_by("pk"):
            if fill.is_health_domain(store):
                continue
            n = 0
            for row in StoreIdea.objects.filter(store=store).order_by("pk"):
                cleaned = fill.clean_idea(row.data or {}, health=False)
                if cleaned != (row.data or {}):
                    n += 1
                    self.stdout.write(f"  فروشگاه {store.pk} · ایدهٔ {row.pk} ({row.key}): کلیشهٔ بی‌ربط برداشته شد.")
                    if not o["dry_run"]:
                        row.data = cleaned
                        row.save()
            total += n
        self.stdout.write(f"{'(آزمایشی) ' if o['dry_run'] else ''}{total} ایده پاک شد.")
