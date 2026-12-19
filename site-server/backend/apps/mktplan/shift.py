"""«جابه‌جاییِ تاریخِ برنامه»: تقویمِ یک برنامه را از یک تاریخِ دلخواه شروع کن، بی‌آن‌که محتوای پذیرفته‌شده یا ساخته‌شده دور ریخته شود.

چرا (۱۲/۰۵): برنامهٔ ABAone از ۱۴۰۵/۰۹/۱۳ شروع شده بود ولی مالک از ۰۹/۱۶ شروع می‌کند، و برنامهٔ دوهفتهٔ چغر (۱۱/۱۹ تا ۱۲/۰۲) تمام شده بود و همهٔ «موعدِ پیشنهادیِ انتشار»ها گذشته بود.
``planner.ensure_plan(restart=True)`` فقط «فردا» را می‌شناسد؛ این‌جا هر تاریخ، فقط تقویم عوض می‌شود:

* ``plan.start_date`` ⇒ تاریخِ تازه؛ ``item.meta.date`` و ``item.scheduled_for`` (ساعتِ پیشنهادیِ همان کار می‌ماند) برای هر کارِ منتشرنشده؛
* موعدِ کارِ بوردِ کمپینِ وصل‌شده (``CampaignTask.due_at``) و خطِ «موعدِ پیشنهادیِ انتشار …» در متنِ کارت و کارِ کمپین؛
* کارِ «منتشر شد/انجام شد» (``decision=done``) تاریخش تاریخچه است و دست نمی‌خورد؛
* هیچ تولیدکننده‌ای دوباره اجرا نمی‌شود؛ پیوندها (ساخته‌ها، کارهای پذیرفته‌شدهٔ دورهای قبل، رندرها) و متن‌ها دست‌نخورده می‌مانند.

خروجی همیشه یک خلاصهٔ فارسیِ قابلِ‌نمایش است. هیچ‌چیز منتشر یا فرستاده نمی‌شود.
"""
from __future__ import annotations

import datetime as dt

from django.db import transaction

from apps.common import fatext

from . import clock, refs
from .models import MarketingPlan, PlanItem


class ShiftError(ValueError):
    """تاریخِ شروعِ نامعتبر (گذشته، یا بیش از یک سال بعد)؛ متنِ فارسی برای کاربر."""


def validate_start(new_start: dt.date, *, today: dt.date | None = None) -> None:
    """تاریخِ شروع نباید گذشته باشد و نباید بیش از ۳۶۶ روز بعد باشد؛ نامعتبر ⇒ ``ShiftError``."""
    today = today or clock.today_tehran()
    if new_start < today:
        raise ShiftError(f"تاریخِ شروع ({clock.jalali(new_start)}) گذشته است؛ امروز یا بعد از آن را انتخاب کنید.")
    if new_start > today + dt.timedelta(days=366):
        raise ShiftError("تاریخِ شروع بیش از یک سال بعد است.")


def _new_when(item: PlanItem, date: dt.date) -> dt.datetime:
    """زمانِ تازهٔ کار: همان ساعتِ پیشنهادیِ پیشین (به وقتِ تهران) در روزِ تازه؛ بدونِ زمانِ قبلی ⇒ ساعتِ پیش‌فرضِ نوعِ کار."""
    old = item.scheduled_for
    if old is None:
        return clock.when_for(item.kind, date)
    local = old.astimezone(clock.TEHRAN)
    return clock.at(date, local.hour, local.minute)


def _retime_text(text: str, when: dt.datetime) -> str:
    """خطِ «موعدِ پیشنهادیِ انتشار …» در متن را با موعدِ تازه عوض می‌کند (بی‌آن خط، متن همان می‌ماند)."""
    return clock.retime_detail(text or "", when)


@transaction.atomic
def shift_plan(plan: MarketingPlan, new_start: dt.date, *, user=None, today: dt.date | None = None, allow_past: bool = False) -> dict:
    """تقویمِ ``plan`` را طوری می‌برد که روزِ ۱ آن ``new_start`` باشد.

    ورودی: plan، new_start (تاریخِ میلادی)، allow_past (برای ابزارهای نگهداری؛ API هرگز نمی‌دهد). خروجی:
    ``{"from", "to", "delta_days", "items", "kept", "tasks", "message"}``. اجرای دوبارهٔ همان تاریخ بی‌اثر است (``items = 0``).
    هر کار با ``retime_item`` جابه‌جا می‌شود (۱۲/۱۳: همان تابع برای ``pace.catch_up``).
    """
    if not allow_past:
        validate_start(new_start, today=today)
    old_start = plan.start_date
    delta = (new_start - old_start).days
    rep = {"from": old_start.isoformat(), "to": new_start.isoformat(), "delta_days": delta, "items": 0, "kept": 0, "tasks": 0}
    if delta == 0:
        rep["message"] = "تاریخِ شروع همان بود؛ تغییری نکرد."
        return rep
    plan.start_date = new_start
    summary = dict(plan.summary or {})
    history = list(summary.get("shifts") or [])[-9:]
    history.append({"at": dt.datetime.now(dt.timezone.utc).isoformat(), "from": old_start.isoformat(), "to": new_start.isoformat(),
                    "by": getattr(user, "username", "") if getattr(user, "is_authenticated", False) else "خودکار"})
    summary["shifts"] = history
    plan.summary = summary
    plan.save(update_fields=["start_date", "summary", "updated_at"])
    for item in plan.items.all().order_by("day", "order", "id"):
        if item.decision == "done":                       # منتشر شده؛ تاریخش تاریخچه است
            rep["kept"] += 1
            continue
        rep["tasks"] += retime_item(item, clock.day_date(new_start, item.day))
        rep["items"] += 1
    rep["message"] = (f"تقویمِ برنامه از {clock.jalali(old_start)} به {clock.jalali(new_start)} رفت؛ {fatext.fa_digits(str(rep['items']))} کار جابه‌جا شد"
                      + (f"، {fatext.fa_digits(str(rep['kept']))} کارِ منتشرشده سرِ جایش ماند" if rep["kept"] else "") + "؛ محتوا و ساخته‌ها دست‌نخورده است.")
    return rep


def retime_item(item: PlanItem, date: dt.date) -> int:
    """یک کار را به روزِ ``date`` می‌برد (همان ساعتِ پیشنهادی): ``meta.date``، ``scheduled_for``، خطِ «موعدِ پیشنهادیِ انتشار» در متن، و موعد/متنِ کارِ کمپینِ
    وصل‌شدهٔ هنوز‌باز. ⇒ شمارِ کارهای کمپینِ عوض‌شده. ورودی: item، date. اثر جانبی: ذخیرهٔ کار و کارِ کمپین.
    فراخوانی‌شده از: ``shift_plan`` (همهٔ کارهای منتشرنشده) و ``pace.catch_up`` (۱۲/۱۳: کارِ تاریخ‌گذشته‌ای که تقویمِ برنامه پیش‌تر جلو رفته بود)."""
    from apps.campaigns.tasks_board import CampaignTask

    when = _new_when(item, date)
    meta = {**(item.meta or {}), "date": date.isoformat()}
    meta.pop("retime", None)
    item.meta, item.scheduled_for = meta, when
    if item.draft:
        item.draft = _retime_text(item.draft, when)
    item.save(update_fields=["meta", "scheduled_for", "draft", "updated_at"])
    n = 0
    for r in refs.of_type(item, "campaign_task"):
        task = CampaignTask.objects.filter(pk=r["id"]).first()
        if task is None or task.state in (CampaignTask.State.DONE, CampaignTask.State.DROPPED):
            continue
        detail = _retime_text(task.detail, when)
        if task.due_at != when or detail != task.detail:
            task.due_at, task.detail = when, detail
            task.save(update_fields=["due_at", "detail", "updated_at"])
            n += 1
    return n


def suggested_next_start(plan: MarketingPlan, today: dt.date | None = None) -> dt.date:
    """شروعِ پیشنهادیِ دورهٔ بعد: برنامه تمام شده ⇒ فردا؛ هنوز در جریان ⇒ بعد از روزِ آخرش. هیچ‌وقت گذشته نیست."""
    today = today or clock.today_tehran()
    end = plan.start_date + dt.timedelta(days=max(1, plan.days) - 1)
    return max(today + dt.timedelta(days=1), end + dt.timedelta(days=1)) if end >= today else today + dt.timedelta(days=1)
