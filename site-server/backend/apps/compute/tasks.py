"""تسک‌های Celeryِ اپِ compute.

maintenance — هر دقیقه از beat (config/settings.py ⇒
CELERY_BEAT_SCHEDULE["compute-maintenance"]) اجرا می‌شود و به‌ترتیب: کارهای گرهٔ خاموش‌شده را
دوباره در صف می‌گذارد، خودکارها (autopilot)، بیدارکردنِ کارهای «پارک‌شده» و درخواست‌های
به‌تعویق‌افتادهٔ هوش مصنوعی، خودترمیمی (heal)، آزمونِ دوبارهٔ قرمزها، نگه‌داریِ آمارِ گزارش و
پاک‌سازیِ فایل‌های کارهای تمام‌شده (retention). هر گام در try جداست تا خطای یکی بقیه را
نخواباند.
run_deferred — یک درخواستِ هوش مصنوعیِ صف‌دار را اجرا می‌کند (از maintenance فرستاده می‌شود).

نقشهٔ فایل (خودکار):
اجزای اصلی: maintenance، run_deferred
وابسته به: compute.autopilot، compute.deferred، compute.heal، compute.ops_status، compute.park،
compute.report، compute.retention و 1 مورد دیگر
توسط: compute.deferred، compute.tonight
آزمون‌ها: compute.tests_deferred، compute.tests_platform، compute.tests_report،
compute.tests_retention
"""

from celery import shared_task


@shared_task(name="apps.compute.tasks.maintenance")
def maintenance():
    """کارهای گره‌های خاموش‌شده را دوباره در صف می‌گذارد (هر دقیقه از beat)."""
    from . import park, services

    out = {"requeued": services.requeue_stale()}
    try:
        from . import autopilot
        out["autopilot"] = autopilot.tick()   # به‌روزرسانیِ خودکارِ گره‌های بی‌کار، آزمونِ شبانه، جلو بردنِ آزمون‌های در جریان
    except Exception as exc:  # noqa: BLE001 — خودکارها نباید requeue را بخواباند
        out["autopilot_error"] = str(exc)[:200]
    try:
        out["woken"] = park.wake_parked()      # کارهای Celeryِ منتظرِ سرورِ پردازش (صفِ ماندگار)
    except Exception as exc:  # noqa: BLE001 — یک خطا نباید requeue را بخواباند
        out["wake_error"] = str(exc)[:200]
    try:
        from . import deferred
        out["deferred"] = deferred.wake()      # درخواست‌های هوش مصنوعی که «در صفِ سرورِ پردازش» ماندند (deferred.py)
    except Exception as exc:  # noqa: BLE001
        out["deferred_error"] = str(exc)[:200]
    try:
        from . import heal
        out["heal"] = heal.tick()            # کارهایی که یک بار خواسته شده بودند ولی گم شدند (مثلاً «هوش محصول» ِ ری‌استارت‌خورده) دوباره صف می‌شوند
    except Exception as exc:  # noqa: BLE001
        out["heal_error"] = str(exc)[:200]
    try:
        from . import ops_status
        out["tests_rerun"] = ops_status.maybe_rerun_red()   # قرمزِ «نسخهٔ قدیمی» در گزارشِ شبانه ⇒ همان اپ‌ها یک بار دوباره آزموده می‌شوند
    except Exception as exc:  # noqa: BLE001
        out["tests_rerun_error"] = str(exc)[:200]
    try:
        from . import report
        out["report"] = report.maintain()     # بستنِ نوبت‌های ساکت، فشرده‌سازی و پاکسازیِ آمارِ گزارش (هر ۱۰ دقیقه، کران‌دار)
    except Exception as exc:  # noqa: BLE001 — آمار نباید requeue را بخواباند
        out["report_error"] = str(exc)[:200]
    try:
        from . import retention
        out["retention"] = retention.maintain()   # پاک‌کردنِ ورودی/بسته/خروجیِ کارهای تمام‌شده و پوشه‌های یتیم (کران‌دار، هر ۵ دقیقه)
    except Exception as exc:  # noqa: BLE001 — نگه‌داریِ فایل‌ها نباید requeue را بخواباند
        out["retention_error"] = str(exc)[:200]
    return out


@shared_task(name="apps.compute.tasks.run_deferred")
def run_deferred(uid):
    """یک درخواستِ هوش مصنوعیِ صف‌دار را اجرا می‌کند (deferred.run)؛ هر دقیقه حداکثر یکی از maintenance فرستاده می‌شود."""
    from . import deferred

    return deferred.run(uid)


@shared_task(name="apps.compute.tasks.bring_home", ignore_result=True)
def bring_home():
    """تسکِ Celery (beat، هر ۲ دقیقه): نتیجهٔ تمام‌شدهٔ بخش‌هایی که خودشان پیگیری ندارند را به فروشگاه می‌آورد. خروجی: {بخش: تعداد}."""
    from . import homecoming

    return homecoming.tick()
