"""کارِ دوره‌ای «مدل سه‌بعدی از عکس» (beat هر ۳ دقیقه): مدل‌های فعال را هم‌گام می‌کند (نتیجه بی‌حضورِ کاربر هم به سایت بیاید) و درخواست‌های دریافتِ
منقضی را پاک می‌کند."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: sweep
# وابسته به: product3d.services
# آزمون‌ها: product3d.tests
import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="apps.product3d.tasks.sweep", ignore_result=True)
def sweep():
    """تسکِ Celery: نگهبانِ مدل‌ها و درخواست‌های دریافت. زمان‌بندی (beat): هر ۳ دقیقه. خروجی: dict آمار یا {error}."""
    from . import services

    try:
        return services.sweep()
    except Exception as exc:  # noqa: BLE001 — یک خطا نباید beat را بخواباند
        logger.warning("product3d sweep failed: %s", exc)
        return {"error": str(exc)[:200]}
