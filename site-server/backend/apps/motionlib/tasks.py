"""تسک‌های Celeryِ «کتابخانهٔ حرکت و مدل»: همگام‌سازیِ نتیجهٔ کارهای گره (هر دقیقه)."""
from __future__ import annotations

from celery import shared_task


@shared_task(name="apps.motionlib.tasks.sync")
def sync() -> int:
    """نتیجهٔ کارهای در جریانِ motionlib را از compute وارد دیتابیس می‌کند. خروجی: تعدادِ کارهایی که وضعیتشان عوض شد."""
    from . import nodejobs
    return nodejobs.sync_pending()
