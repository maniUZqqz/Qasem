"""تقویمِ زندهٔ برنامه‌های بازاریابی (۱۲/۱۳): برنامهٔ فعال هرگز کارِ منتظرِ تاریخ‌گذشته ندارد و برنامه‌های یک فروشگاه روی هم نمی‌افتند.

چرا: برنامه‌های ABAone از ۱۲/۰۷ و دورِ ۲ِ چغر از ۱۲/۰۸ شروع شده بودند و تا ۱۲/۱۳ مالک هنوز هیچ کاری را تأیید نکرده بود؛ کارهای روزِ ۱ تا ۶ همه
«موعدِ گذشته» بودند (``mktplan_verify`` ⇐ ``dates`` FAIL) و دو برنامهٔ ABAone (عمومی و «خط‌های محصول») ۷۰ کار را روی همان دو هفته می‌گذاشتند.
پیش‌تر هر دو «کارِ مالک» بود (دکمهٔ «برنامه را از این روز شروع کن» و «هم‌آهنگ‌کردن»)؛ حالا خودِ برنامه با سرعتِ مالک جلو می‌رود:

* ``catch_up(plan)`` — اگر اولین کارِ منتظر (بی‌تصمیم یا «تأییدشده ولی منتشرنشده») تاریخِ گذشته دارد، تقویمِ همهٔ کارهای منتشرنشده با همان فاصله‌ها
  جلو می‌رود تا آن کار «امروز» باشد (``shift.shift_plan``: متن و ساخته‌ها دست‌نخورده، کارِ «منتشر شد» سرِ جایش، موعدِ کارِ کمپینِ وصل هم جابه‌جا).
* ``settle_store(store_id)`` — بعد از آن، برنامه‌های بایگانی‌نشدهٔ یک فروشگاه به ترتیبِ ``ORDER`` («دو هفته» اول، «خط‌های محصول» بعد) پشتِ سرِ هم
  چیده می‌شوند: هر برنامه بعد از روزِ آخرِ برنامهٔ قبلی شروع می‌شود (همان قاعدهٔ «هم‌آهنگ‌کردن»).
* ``settle_all()`` — همهٔ فروشگاه‌هایی که برنامهٔ فعال دارند؛ از تیکِ پس‌زمینه (``runner.tick``) و گامِ ``calendar`` در ``mktplan_repair`` صدا زده می‌شود.

دورِ بایگانی‌شده (``summary.archived``) تاریخچه است و دست نمی‌خورد. هیچ‌چیز منتشر یا فرستاده نمی‌شود؛ هر جابه‌جایی در ``summary.shifts`` با «خودکار» ثبت می‌شود.
اجرای دوباره بی‌اثر است.
"""
from __future__ import annotations

import datetime as dt
import logging

from . import clock, shift as shift_mod
from .models import MarketingPlan

logger = logging.getLogger(__name__)

#: ترتیبِ برنامه‌های یک فروشگاه در تقویم: برنامهٔ عمومیِ دو هفته اول، «خط‌های محصول» بعد؛ کلیدِ ناشناخته آخر
ORDER = ("starter", "lines")
#: تصمیم‌هایی که کار را از «منتظر» بیرون می‌برند (تاریخشان تاریخچه است)
_CLOSED = ("done", "skipped")


def is_archived(plan: MarketingPlan) -> bool:
    """آیا برنامه دورِ بایگانی‌شده است (``planner.start_next_cycle``)؟ ورودی: plan؛ خروجی: bool."""
    return bool((plan.summary or {}).get("archived"))


def active_plans(store_id: int) -> list[MarketingPlan]:
    """برنامه‌های بایگانی‌نشدهٔ یک فروشگاه به ترتیبِ تقویم (``ORDER``، بعد تاریخِ شروع و شناسه). ورودی: store_id؛ خروجی: list. مدل‌ها ⇐ خواندن."""
    rows = [p for p in MarketingPlan.objects.filter(store_id=store_id).order_by("start_date", "id") if not is_archived(p)]
    rank = {k: i for i, k in enumerate(ORDER)}
    return sorted(rows, key=lambda p: (rank.get(p.key, len(ORDER)), p.start_date, p.pk))


def end_of(plan: MarketingPlan) -> dt.date:
    """روزِ آخرِ برنامه (شروع + روزها − ۱). ورودی: plan؛ خروجی: date."""
    return plan.start_date + dt.timedelta(days=max(1, plan.days) - 1)


def _item_date(plan: MarketingPlan, item) -> dt.date:
    """تاریخِ یک کار: ``meta.date`` (اگر معتبر است) وگرنه از روزِ کار در تقویمِ برنامه. ورودی: plan، item؛ خروجی: date."""
    iso = str((item.meta or {}).get("date") or "")[:10]
    try:
        return dt.date.fromisoformat(iso)
    except ValueError:
        return clock.day_date(plan.start_date, item.day)


def stale_pending(plan: MarketingPlan, today: dt.date | None = None) -> list:
    """کارهای «منتظر»ِ تاریخ‌گذشته (تصمیمشان «منتشر شد»/«رد شد» نیست و ``meta.date`` یا ``scheduled_for`` پیش از امروز است). ورودی: plan، today؛ خروجی: list[PlanItem]."""
    today = today or clock.today_tehran()
    out = []
    for it in plan.items.exclude(decision__in=_CLOSED):
        late = _item_date(plan, it) < today or (it.scheduled_for is not None and it.scheduled_for.astimezone(clock.TEHRAN).date() < today)
        if late:
            out.append(it)
    return out


def catch_up(plan: MarketingPlan, today: dt.date | None = None) -> dict | None:
    """اگر کارِ منتظرِ برنامه تاریخِ گذشته دارد، تقویمِ کارهای منتشرنشده جلو می‌رود تا اولین کارِ منتظر «امروز» باشد. ⇒ گزارشِ ``shift_plan`` یا None (لازم نبود).

    ورودی: plan، today (پیش‌فرض: امروزِ تهران). روزِ تازهٔ شروع از کوچک‌ترین «روزِ» کارهای منتظر حساب می‌شود (همان که ``shift_plan`` تاریخ را از آن می‌سازد)،
    پس فاصلهٔ کارها همان می‌ماند. اگر شروعِ برنامه از قبل جلوتر است (تاریخِ چند کار با روزشان نمی‌خواند)، فقط همان کارها با ``shift.retime_item`` دوباره تاریخ می‌خورند.
    برنامهٔ بایگانی‌شده و برنامهٔ بی‌کارِ منتظرِ گذشته دست نمی‌خورد. اثر جانبی: ``shift.shift_plan``/``retime_item`` (نوشتن در دیتابیس)."""
    if is_archived(plan):
        return None
    today = today or clock.today_tehran()
    if not stale_pending(plan, today):
        return None
    stale = stale_pending(plan, today)
    first_day = min(plan.items.exclude(decision__in=_CLOSED).values_list("day", flat=True))
    new_start = today - dt.timedelta(days=max(1, int(first_day)) - 1)
    if new_start <= plan.start_date:
        # شروعِ برنامه پیش‌تر جلو رفته ولی تاریخِ چند کار با روزشان نمی‌خواند (مثلاً اجرای هم‌زمانی تاریخِ کهنه را دوباره ذخیره کرد): همان کارها دوباره تاریخ می‌خورند
        for it in stale:
            shift_mod.retime_item(it, clock.day_date(plan.start_date, it.day))
        logger.info("mktplan: plan %s re-dated %s stale item(s)", plan.pk, len(stale))
        return {"from": plan.start_date.isoformat(), "to": plan.start_date.isoformat(), "delta_days": 0, "items": len(stale), "kept": 0, "tasks": 0,
                "message": "تاریخِ کارهای جامانده با تقویمِ برنامه یکی شد."}
    rep = shift_mod.shift_plan(plan, new_start, allow_past=True)
    logger.info("mktplan: plan %s caught up %s -> %s", plan.pk, rep.get("from"), rep.get("to"))
    return rep


def settle_store(store_id: int, today: dt.date | None = None) -> dict:
    """تقویمِ همهٔ برنامه‌های فعالِ یک فروشگاه را درست می‌کند: اول ``catch_up`` هر برنامه، بعد چیدنِ پشتِ سرِ هم (بی‌هم‌پوشانی، به ترتیبِ ``ORDER``).

    ورودی: store_id، today. خروجی: {caught_up: [شناسهٔ برنامه]، aligned: [شناسهٔ برنامه]}. اثر جانبی: ``shift.shift_plan`` برای برنامه‌هایی که لازم است."""
    today = today or clock.today_tehran()
    out = {"caught_up": [], "aligned": []}
    plans = active_plans(store_id)
    for p in plans:
        if catch_up(p, today):
            out["caught_up"].append(p.pk)
    prev_end: dt.date | None = None
    for p in active_plans(store_id):
        if prev_end is not None and p.start_date <= prev_end:
            shift_mod.shift_plan(p, prev_end + dt.timedelta(days=1), allow_past=True)
            p.refresh_from_db()
            out["aligned"].append(p.pk)
            logger.info("mktplan: plan %s moved after the previous plan (%s)", p.pk, p.start_date)
        prev_end = end_of(p) if prev_end is None else max(prev_end, end_of(p))
    return out


def settle_all(store_ids: list[int] | None = None, today: dt.date | None = None) -> dict:
    """``settle_store`` برای همهٔ فروشگاه‌هایی که برنامهٔ بایگانی‌نشده دارند (یا فقط ``store_ids``). ⇒ {store_id: گزارش} فقط برای فروشگاه‌های عوض‌شده.
    خطای یک فروشگاه بقیه را نمی‌خواباند (در لاگ). فراخوانی‌شده از: runner.tick، repair.fix_calendar."""
    ids = store_ids if store_ids is not None else sorted(set(MarketingPlan.objects.values_list("store_id", flat=True)))
    out: dict = {}
    for sid in ids:
        try:
            rep = settle_store(sid, today)
        except Exception:  # noqa: BLE001
            logger.exception("mktplan: calendar settle failed for store %s", sid)
            continue
        if rep["caught_up"] or rep["aligned"]:
            out[sid] = rep
    return out


def overlaps(store_id: int) -> list[tuple[MarketingPlan, MarketingPlan, int]]:
    """جفت‌برنامه‌های فعالِ هم‌پوشانِ یک فروشگاه ⇒ [(الف، ب، شمارِ روزِ مشترک)]؛ برای ``mktplan_verify`` (بررسیِ ``overlap``). مدل‌ها ⇐ فقط خواندن."""
    plans = active_plans(store_id)
    out = []
    for i, a in enumerate(plans):
        for b in plans[i + 1:]:
            lo, hi = max(a.start_date, b.start_date), min(end_of(a), end_of(b))
            if lo <= hi:
                out.append((a, b, (hi - lo).days + 1))
    return out
