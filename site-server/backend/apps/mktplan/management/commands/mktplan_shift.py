"""تقویمِ یک برنامهٔ بازاریابی را از تاریخِ دلخواه شروع می‌کند، بی‌آن‌که محتوا یا ساخته‌ها دور ریخته شود (``apps/mktplan/shift.py``).

    python manage.py mktplan_shift --store 39 --plan starter --start 2026-12-07
    python manage.py mktplan_shift --store 39 --plan lines   --start 2026-12-07
    python manage.py mktplan_shift --store 34 --plan starter --next          # دورِ بعدِ تازه (برنامهٔ فعلی بایگانی می‌شود؛ کارهای پذیرفته‌شده فقط مرجع‌اند)
    python manage.py mktplan_shift --store 39 --plan starter --start 2026-12-07 --dry-run

``--next`` دیگر برنامهٔ قدیمی را تاریخ نمی‌زند (۱۲/۰۷: همان کارهای پذیرفته‌شده دوباره زمان‌بندی می‌شد)؛ برنامهٔ دوهفته‌ایِ تازه می‌سازد (``planner.start_next_cycle``).
``--start`` فقط تقویم را جابه‌جا می‌کند: ``meta.date``، ``scheduled_for`` (ساعتِ پیشنهادی می‌ماند)، موعدِ کارِ بوردِ کمپین و خطِ «موعدِ پیشنهادیِ انتشار»؛ کارِ «منتشر شد» سرِ جایش؛ پیوندها و متن‌ها
دست‌نخورده. تاریخِ گذشته رد می‌شود. هیچ‌چیز منتشر یا فرستاده نمی‌شود.
"""
from __future__ import annotations

import datetime as dt
import json

from django.core.management.base import BaseCommand, CommandError

from apps.mktplan import planner, shift
from apps.mktplan.models import MarketingPlan
from apps.stores.models import Store


class Command(BaseCommand):
    """دستورِ manage.py mktplan_shift: جابه‌جاییِ تاریخِ برنامه (بی‌دورریختنِ محتوا)."""
    help = "تقویمِ برنامهٔ بازاریابی را از تاریخِ دلخواه شروع می‌کند (محتوا و ساخته‌ها دست‌نخورده)"

    def add_arguments(self, parser):
        """گزینه‌ها: --store، --plan (starter|lines)، --start (سال-ماه-روز میلادی) یا --next، --dry-run."""
        parser.add_argument("--store", type=int, required=True, help="شناسهٔ فروشگاه")
        parser.add_argument("--plan", default="starter", choices=("starter", "lines"), help="کلیدِ برنامه")
        parser.add_argument("--start", default="", help="تاریخِ شروعِ تازه، مثلاً 2026-12-07")
        parser.add_argument("--next", action="store_true", help="شروعِ پیشنهادیِ دورهٔ بعد (فردا، یا بعد از روزِ آخرِ برنامه)")
        parser.add_argument("--dry-run", action="store_true", help="فقط بگو چه می‌شد؛ چیزی نوشته نشود")

    def handle(self, *args, **o):
        """برنامه را پیدا و جابه‌جا می‌کند؛ گزارشِ JSON چاپ می‌شود. تاریخِ نامعتبر/گذشته یا برنامهٔ ناموجود ⇒ CommandError.

        ورودی: --store، --plan، --start | --next، --dry-run. مدل‌ها ⇐ MarketingPlan، PlanItem، CampaignTask (نوشتنِ تاریخ‌ها)."""
        store = Store.objects.filter(pk=o["store"]).first()
        plan = MarketingPlan.objects.filter(store=store, key=o["plan"]).first() if store else None
        if plan is None:
            raise CommandError("برنامه پیدا نشد.")
        if o["next"]:
            if o["dry_run"]:
                self.stdout.write(json.dumps({"dry_run": True, "new_cycle": True, "start": planner.preview_next_start(plan).isoformat(),
                                              "adopted": len(planner._adopted_summary(plan))}, ensure_ascii=False))
                return
            try:
                new_plan, info = planner.start_next_cycle(store, None, key=o["plan"])
            except shift.ShiftError as exc:
                raise CommandError(str(exc)) from exc
            self.stdout.write(json.dumps({"new_cycle": True, "plan_id": new_plan.pk, **info}, ensure_ascii=False))
            return
        else:
            try:
                start = dt.date.fromisoformat(o["start"])
            except ValueError as exc:
                raise CommandError("--start باید سال-ماه-روز باشد (یا --next بدهید).") from exc
        try:
            shift.validate_start(start)
        except shift.ShiftError as exc:
            raise CommandError(str(exc)) from exc
        if o["dry_run"]:
            self.stdout.write(json.dumps({"dry_run": True, "from": plan.start_date.isoformat(), "to": start.isoformat()}, ensure_ascii=False))
            return
        rep = shift.shift_plan(plan, start)
        self.stdout.write(json.dumps(rep, ensure_ascii=False))
