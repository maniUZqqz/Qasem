"""دستورِ `manage.py trade_backfill_milestones`: «تاریخِ برنامه»ی نقطه‌های حرکت/رسیدنِ محموله‌های موجود را از ETD/ETA پر می‌کند (بازاجراپذیر).

    python manage.py trade_backfill_milestones --dry-run      # فقط می‌شمارد، چیزی نمی‌نویسد
    python manage.py trade_backfill_milestones                # می‌نویسد
    python manage.py trade_backfill_milestones --store 39     # فقط یک فروشگاه

چرا: `sync_milestone_plan` فقط هنگامِ ساخت/ویرایشِ محموله اجرا می‌شود، پس محموله‌های پیش از آن (مثلاً «SH-TRE-1405-0001-1») تاریخِ برنامهٔ خالی داشتند. قاعده همان
قاعدهٔ همیشگی است: فقط نقطه‌ای که تاریخِ برنامه‌اش **خالی** است پر می‌شود؛ تاریخی که کاربر دستی نوشته (حتی اگر با ETD/ETA فرق کند) هرگز دست نمی‌خورد؛ اجرای دوباره چیزی
را عوض نمی‌کند. منطق در ``apps.trade.services.backfill_milestone_plans`` است.
"""
from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from apps.stores.models import Store
from apps.trade import services


class Command(BaseCommand):
    """پرکردنِ تاریخِ برنامهٔ نقطه‌های مسیرِ محموله‌های موجود از ETD/ETA."""

    help = "تاریخِ برنامهٔ نقطه‌های «حرکت/رسیدن»ِ محموله‌های موجود را از ETD/ETA پر می‌کند؛ تاریخِ دستی را دست نمی‌زند و بازاجراپذیر است."

    def add_arguments(self, parser):
        """گزینه‌ها: --dry-run (فقط شمارش) و --store (یک فروشگاه)."""
        parser.add_argument("--dry-run", action="store_true", help="فقط بشمار؛ چیزی ننویس")
        parser.add_argument("--store", type=int, default=None, help="فقط محموله‌های همین فروشگاه")

    def handle(self, *args, **opts):
        """سرویس را اجرا و شمارش‌ها را (فارسی) چاپ می‌کند؛ فروشگاهِ ناموجود ⇒ خطای فرمان."""
        store = None
        if opts["store"] is not None:
            store = Store.objects.filter(pk=opts["store"]).first()
            if store is None:
                raise CommandError(f"فروشگاه {opts['store']} پیدا نشد.")
        dry = bool(opts["dry_run"])
        out = services.backfill_milestone_plans(store=store, dry_run=dry)
        self.stdout.write(
            f"{'[آزمایشی] ' if dry else ''}محموله‌های بررسی‌شده: {out['shipments']}؛ محموله‌های دارای تغییر: {out['shipments_changed']}؛ "
            f"نقطه‌های {'قابلِ پر شدن' if dry else 'پرشده'}: {out['milestones_filled']}؛ تاریخِ دستیِ نگه‌داشته‌شده: {out['manual_kept']}."
        )
