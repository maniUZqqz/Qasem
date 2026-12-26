"""نتیجهٔ سرورِ پردازش بی‌حضورِ کاربر به فروشگاه می‌آید.

چند بخش (چندزاویه، رندرِ هوشمندِ شخصیت، ویدیوی ارائه) نتیجه را فقط وقتی برمی‌داشتند که کسی صفحه‌شان را باز می‌کرد. مشتری که صفحه را می‌بست، ویدیوی
تمام‌شده‌اش «در صف» می‌ماند و اگر کارِ پردازش در پاک‌سازی حذف می‌شد نتیجه از دست می‌رفت (آزمونِ دو فروشگاه، ۱۴۰۵/۱۰/۰۵: چهار حرکتِ دوربین ساعت‌ها چنین بود).
هر دو دقیقه (beat: ``apps.compute.tasks.bring_home``) ردیف‌های بازِ این بخش‌ها با کارشان سنجیده می‌شوند و اگر کار پایان یافته، همان ``refresh`` ِ خودِ بخش صدا زده می‌شود.

بخش‌هایی که خودشان دنبالِ نتیجه می‌روند این‌جا نیستند: عکس (poll_edit_task)، تامنیل، بازسازیِ ویدیو، موشن، مدلِ سه‌بعدی (sweep)، کتابخانهٔ حرکت.
بخشِ تازه: یک تابع بنویسید که (شناسهٔ کار، تابعِ بی‌ورودیِ تازه‌کردن) بدهد و به ``SOURCES`` اضافه کنید.
"""
from __future__ import annotations

import logging
from datetime import timedelta
from functools import partial

from django.utils import timezone

logger = logging.getLogger(__name__)

#: از هر بخش در هر نوبت
LIMIT = 30
#: «در حالِ آوردن» که این‌قدر طول کشیده یعنی سایت وسطش از نو شروع شده
STUCK = timedelta(minutes=20)


def _multiangle():
    """اجراهای بازِ چندزاویه (دوربینِ مجازی و حرکتِ لایه‌ای). خروجی: (uid، تازه‌کردن)."""
    from apps.multiangle import services
    from apps.multiangle.models import MultiAngleRun as Run

    Run.objects.filter(state=Run.State.INGEST, updated_at__lt=timezone.now() - STUCK).update(state=Run.State.RUNNING, updated_at=timezone.now())
    for run in Run.objects.filter(state__in=(Run.State.QUEUED, Run.State.RUNNING)).order_by("pk")[:LIMIT]:
        yield run.job_uid, partial(services.refresh, run)


def _brandchar():
    """رندرهای هوشمندِ بازِ شخصیتِ برند. خروجی: (uid، تازه‌کردن)."""
    from apps.brandchar import ai_render
    from apps.brandchar.models import CharacterAIJob as Row

    for row in Row.objects.filter(state__in=(Row.State.QUEUED, Row.State.RUNNING)).order_by("pk")[:LIMIT]:
        yield row.compute_uid, partial(ai_render.refresh, row)


def _deck_video():
    """ویدیوهای بازِ ارائه و کاتالوگ. خروجی: (uid، تازه‌کردن)."""
    from apps.design_studio import bridges
    from apps.design_studio.models import DesignExport as Row

    for row in Row.objects.filter(kind="mp4", state__in=Row.ACTIVE).order_by("pk")[:LIMIT]:
        yield (row.info or {}).get("job"), partial(bridges.refresh_video, row)


SOURCES = {"multiangle": _multiangle, "brandchar": _brandchar, "deck_video": _deck_video}


def tick() -> dict:
    """یک نوبت: برای هر ردیفِ باز که کارش پایان یافته (یا گم شده) ``refresh`` ِ همان بخش. خروجی: {بخش: تعداد}. خطای یک ردیف بقیه را متوقف نمی‌کند."""
    from .models import ComputeJob

    out: dict[str, int] = {}
    for name, source in SOURCES.items():
        try:
            rows = list(source())
        except Exception:  # noqa: BLE001 — یک بخشِ خراب بقیه را نخواباند
            logger.exception("homecoming: %s could not be listed", name)
            continue
        uids = [str(u) for u, _fn in rows if u]
        still = set(str(u) for u in ComputeJob.objects.filter(uid__in=uids).exclude(state__in=[ComputeJob.State.COMPLETED, ComputeJob.State.FAILED, ComputeJob.State.CANCELLED])
                    .values_list("uid", flat=True))
        for uid, refresh in rows:
            if uid and str(uid) in still:
                continue
            try:
                refresh()
                out[name] = out.get(name, 0) + 1
            except Exception:  # noqa: BLE001
                logger.exception("homecoming: %s job %s could not be brought home", name, uid)
    return out
