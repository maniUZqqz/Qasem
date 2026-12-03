"""کارِ پس‌زمینهٔ «ورودِ فروشگاه از سایت» (Celery): خزش و ساخت چند دقیقه طول می‌کشد و نباید درخواستِ وب را نگه دارد."""
from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="apps.site_import.tasks.run_import_task", queue="ai", soft_time_limit=3 * 3600, time_limit=3 * 3600 + 300)
def run_import_task(import_id: int) -> dict:
    """رکوردِ SiteImport ِ شناسهٔ import_id را اجرا می‌کند (خزش ⇒ ساخت). خروجی: {state, store_id}؛ خطا در خودِ رکورد می‌ماند."""
    from . import services
    from .lean import ImportOptions
    from .models import SiteImport

    rec = SiteImport.objects.select_related("owner", "store").filter(pk=import_id).first()
    if rec is None:
        return {"error": "not found"}
    if rec.state not in (SiteImport.State.PENDING, SiteImport.State.CRAWLING, SiteImport.State.BUILDING):
        return {"state": rec.state, "store_id": rec.store_id}        # کارِ دوباره‌تحویل‌شدهٔ ورودی که پیش‌تر بسته (ناموفق/تمام) شده؛ دوباره اجرا نمی‌شود
    o = rec.options or {}
    try:
        services.run_import(rec.url, owner=rec.owner, store=rec.store, languages=rec.languages or None, max_pages=int(o.get("max_pages") or services.API_MAX_PAGES),
                            delay=max(1.0, float(o.get("delay") or 1.0)), brief=o.get("brief") or {}, name=o.get("name") or "", download_images=bool(o.get("download_images", True)),
                            guard=True, record=rec, options=ImportOptions.from_dict(o.get("lean")))
    except Exception as exc:  # noqa: BLE001 — خطا در رکورد ثبت شده؛ Celery نباید دوباره امتحان کند
        logger.warning("site_import task failed: %s", exc)
    rec.refresh_from_db()
    return {"state": rec.state, "store_id": rec.store_id}
