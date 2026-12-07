"""آزمون‌های «sweep3» بخشِ تجارت: پرکردنِ بازاجراپذیرِ تاریخِ برنامهٔ نقطه‌های مسیرِ محموله‌های موجود از ETD/ETA
(`services.backfill_milestone_plans` و `manage.py trade_backfill_milestones`).

هر آزمون یک رفتارِ مشخص را می‌سنجد؛ به شبکه یا سرویسِ بیرونی وصل نمی‌شود و فقط دیتابیسِ آزمون را می‌خواند/می‌نویسد.
"""
from __future__ import annotations

import datetime as dt
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError

from . import services
from .models_core import ShipmentMilestone
from .tests_base import TradeCase


class BackfillMilestonesTests(TradeCase):
    """`backfill_milestone_plans`: محمولهٔ قدیمی (بی‌تاریخِ برنامه) پر می‌شود، تاریخِ دستی می‌ماند، اجرای دوباره بی‌اثر است."""

    def old_shipment(self, store=None, owner=None, mode="sea", etd=dt.date(2026, 12, 25), eta=dt.date(2026, 12, 31)):
        """محمولهٔ «قدیمی» می‌سازد: پس از ساخت، تاریخِ برنامهٔ همهٔ نقطه‌ها را پاک می‌کند (مثلِ محموله‌های پیش از `sync_milestone_plan`)."""
        store = store or self.store
        if store is self.store:
            deal = self.make_deal("import", transport_mode=mode)
        else:
            deal = services.create_deal(store, owner, direction="import", title="پروندهٔ فروشگاهِ دیگر", currency=self.usd, incoterm=self.fob,
                                        payment_method="advance", transport_mode=mode)
        sh = services.create_shipment(store, deal, etd=etd, eta=eta)
        ShipmentMilestone.objects.filter(shipment=sh).update(planned_on=None)
        return sh

    def planned(self, sh) -> dict:
        """نگاشتِ کلیدِ نقطه ⇒ تاریخِ برنامه برای یک محموله."""
        return {m.key: m.planned_on for m in ShipmentMilestone.objects.filter(shipment=sh)}

    def test_fills_departed_and_arrived_from_etd_eta(self):
        """محمولهٔ قدیمی: «حرکت» از ETD و «رسیدن» از ETA پر می‌شود؛ بقیهٔ نقطه‌ها حدس زده نمی‌شوند."""
        sh = self.old_shipment()
        out = services.backfill_milestone_plans()
        by = self.planned(sh)
        self.assertEqual(by["departed"], dt.date(2026, 12, 25))
        self.assertEqual(by["arrived"], dt.date(2026, 12, 31))
        self.assertIsNone(by["booking"])
        self.assertIsNone(by["delivered"])
        self.assertEqual((out["shipments"], out["shipments_changed"], out["milestones_filled"]), (1, 1, 2))

    def test_dry_run_counts_but_writes_nothing(self):
        """`dry_run=True` همان شمارش را می‌دهد ولی هیچ تاریخی نمی‌نویسد."""
        sh = self.old_shipment()
        out = services.backfill_milestone_plans(dry_run=True)
        self.assertEqual(out["milestones_filled"], 2)
        self.assertTrue(all(v is None for v in self.planned(sh).values()))

    def test_second_run_changes_nothing(self):
        """بازاجراپذیر: اجرای دوم هیچ نقطه‌ای را عوض نمی‌کند."""
        self.old_shipment()
        services.backfill_milestone_plans()
        again = services.backfill_milestone_plans()
        self.assertEqual((again["shipments_changed"], again["milestones_filled"]), (0, 0))

    def test_manual_date_is_never_overwritten(self):
        """تاریخی که کاربر دستی نوشته (حتی اگر با ETA فرق کند) می‌ماند و در «تاریخِ دستیِ نگه‌داشته‌شده» شمرده می‌شود؛ تاریخِ خالیِ دیگر پر می‌شود."""
        sh = self.old_shipment()
        ShipmentMilestone.objects.filter(shipment=sh, key="arrived").update(planned_on=dt.date(2027, 1, 15))
        out = services.backfill_milestone_plans()
        by = self.planned(sh)
        self.assertEqual(by["arrived"], dt.date(2027, 1, 15))
        self.assertEqual(by["departed"], dt.date(2026, 12, 25))
        self.assertEqual((out["milestones_filled"], out["manual_kept"]), (1, 1))

    def test_missing_etd_eta_leaves_dates_empty(self):
        """محمولهٔ بدونِ ETD/ETA چیزی برای پرکردن ندارد."""
        sh = self.old_shipment(etd=None, eta=None)
        out = services.backfill_milestone_plans()
        self.assertTrue(all(v is None for v in self.planned(sh).values()))
        self.assertEqual((out["shipments_changed"], out["milestones_filled"]), (0, 0))

    def test_courier_mode_uses_in_transit_and_delivered(self):
        """حملِ پیک: «در راه» از ETD و «تحویل» از ETA (همان نگاشتِ `MILESTONE_PLAN_FIELD`)."""
        sh = self.old_shipment(mode="courier", etd=dt.date(2026, 12, 6), eta=dt.date(2026, 12, 9))
        services.backfill_milestone_plans()
        by = self.planned(sh)
        self.assertEqual((by.get("in_transit"), by.get("delivered")), (dt.date(2026, 12, 6), dt.date(2026, 12, 9)))

    def test_store_filter_leaves_other_store_alone(self):
        """با `store=` فقط محموله‌های همان فروشگاه پر می‌شوند."""
        mine = self.old_shipment()
        other = self.old_shipment(store=self.other_store, owner=self.other_owner)
        services.backfill_milestone_plans(store=self.store)
        self.assertEqual(self.planned(mine)["departed"], dt.date(2026, 12, 25))
        self.assertIsNone(self.planned(other)["departed"])

    def test_management_command(self):
        """فرمان: `--dry-run` چیزی نمی‌نویسد، اجرای واقعی می‌نویسد، فروشگاهِ ناموجود خطای فرمان است."""
        sh = self.old_shipment()
        out = StringIO()
        call_command("trade_backfill_milestones", "--dry-run", stdout=out)
        self.assertIn("[آزمایشی]", out.getvalue())
        self.assertIsNone(self.planned(sh)["departed"])
        out = StringIO()
        call_command("trade_backfill_milestones", stdout=out)
        self.assertEqual(self.planned(sh)["departed"], dt.date(2026, 12, 25))
        self.assertIn("نقطه‌های پرشده: 2", out.getvalue())
        with self.assertRaises(CommandError):
            call_command("trade_backfill_milestones", "--store", "999999", stdout=StringIO())
