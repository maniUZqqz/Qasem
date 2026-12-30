"""نتیجهٔ سرورِ پردازش بی‌حضورِ کاربر به فروشگاه می‌آید.

چند بخش (چندزاویه، رندرِ هوشمندِ شخصیت، ویدیوی ارائه) نتیجه را فقط وقتی برمی‌داشتند که کسی صفحه‌شان را باز می‌کرد. مشتری که صفحه را می‌بست، ویدیوی
تمام‌شده‌اش «در صف» می‌ماند و اگر کارِ پردازش در پاک‌سازی حذف می‌شد نتیجه از دست می‌رفت (آزمونِ دو فروشگاه، ۱۴۰۵/۱۰/۰۵: چهار حرکتِ دوربین ساعت‌ها چنین بود).
هر دو دقیقه (beat: ``apps.compute.tasks.bring_home``) ردیف‌های بازِ این بخش‌ها با کارشان سنجیده می‌شوند و اگر کار پایان یافته، همان ``refresh`` ِ خودِ بخش صدا زده می‌شود.

موشن، عکس، بازسازیِ ویدیو و تامنیل پیگیرِ خودشان را دارند (تسکی که هر چند ثانیه خودش را دوباره در صف می‌گذارد)، ولی راه‌اندازیِ دوبارهٔ کارگرِ صف آن
زنجیره را پاره می‌کند: ۱۴۰۵/۱۰/۱۰ ویدیوی موشنِ ۱۰۸ کامل رسیده بود و مشتری بعد از نصبِ نسخهٔ تازه فقط «در حالِ رندر» می‌دید. پس این‌ها هم هستند، ولی فقط اگر کار
دست‌کم ``LATE`` پیش پایان یافته باشد تا با پیگیرِ زنده قاطی نشود (``CHAINED``). مدلِ سه‌بعدی (sweep) و کتابخانهٔ حرکت نگهبانِ خودشان را دارند.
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
#: پیگیرِ زنده هر ۶ تا ۳۰ ثانیه می‌پرسد؛ کاری که سه دقیقه پیش تمام شده و هنوز برداشته نشده یعنی پیگیرش مرده است
LATE = timedelta(minutes=3)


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


def _motion():
    """رندرهای بازِ استودیوی موشن روی گره. خروجی: (uid، تازه‌کردن)."""
    from apps.motion import services
    from apps.motion.models import MotionRender as Row

    for row in Row.objects.filter(state__in=Row.ACTIVE, target=Row.Target.NODE).exclude(job_uid="").select_related("store").order_by("pk")[:LIMIT]:
        yield row.job_uid, partial(services.refresh, row)


def _photo():
    """ویرایش‌های عکس که روی گره‌اند. خروجی: (uid، پیگیری: مرحلهٔ بعد هم با همان راه می‌افتد)."""
    from apps.photoedit import tasks
    from apps.photoedit.models import PhotoEdit as Row

    for row in Row.objects.filter(state=Row.State.NODE).exclude(compute_job="").order_by("pk")[:LIMIT]:
        yield row.compute_job, partial(tasks.poll_edit_task, row.pk)


def _regen():
    """تکه‌های ویدیو که از نو ساخته می‌شوند. خروجی: (uid، پیگیری: چسباندن هم با همان راه می‌افتد)."""
    from apps.regen import tasks
    from apps.regen.models import RegenVersion as Row

    for row in Row.objects.filter(state=Row.State.GENERATING).exclude(compute_job="").order_by("pk")[:LIMIT]:
        yield row.compute_job, partial(tasks.poll_version_task, row.pk)


def _thumbs():
    """تامنیل‌هایی که منتظرِ پس‌زمینه‌اند و سه دقیقه است تکان نخورده‌اند (شناسه‌شان مالِ دارایی است، نه کار). خروجی: ("", تازه‌کردن)."""
    from apps.thumbs import services
    from apps.thumbs.models import Thumbnail as Row

    for row in Row.objects.filter(state=Row.State.WAITING_BG, updated_at__lt=timezone.now() - LATE).select_related("store").order_by("pk")[:LIMIT]:
        yield "", partial(services.refresh, row)


SOURCES = {"multiangle": _multiangle, "brandchar": _brandchar, "deck_video": _deck_video, "motion": _motion, "photo": _photo, "regen": _regen, "thumbs": _thumbs}
#: بخش‌هایی که پیگیرِ خودشان را هم دارند
CHAINED = ("motion", "photo", "regen")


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
        jobs = ComputeJob.objects.filter(uid__in=uids)
        still = set(str(u) for u in jobs.exclude(state__in=[ComputeJob.State.COMPLETED, ComputeJob.State.FAILED, ComputeJob.State.CANCELLED]).values_list("uid", flat=True))
        if name in CHAINED:
            still |= set(str(u) for u in jobs.filter(finished_at__gt=timezone.now() - LATE).values_list("uid", flat=True))
        for uid, refresh in rows:
            if uid and str(uid) in still:
                continue
            try:
                refresh()
                out[name] = out.get(name, 0) + 1
            except Exception:  # noqa: BLE001
                logger.exception("homecoming: %s job %s could not be brought home", name, uid)
    return out
