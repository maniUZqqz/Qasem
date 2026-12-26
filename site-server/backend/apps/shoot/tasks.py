"""کارهای Celery ِ فیلم‌برداریِ هدایت‌شده (صفِ «ai»: صدای گوینده و حذفِ پس‌زمینه منتظرِ سرورِ پردازش می‌مانند و نباید چهار نخِ صفِ معمولی را ببندند)."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: analyze_task، voice_task، render_video_task، render_poster_task
# وابسته به: shoot.models، shoot.render، shoot.services، shoot.voice
# توسط: shoot.views
# آزمون‌ها: shoot.tests
from __future__ import annotations

import logging

from celery import shared_task

from .models import ShootOutput, ShootSession

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True, soft_time_limit=300)
def analyze_task(session_id: int) -> None:
    """تسکِ Celery: طرحِ جلسهٔ فیلم‌برداری را با تحلیلِ محصول می‌سازد (services.run_analysis).
    ورودی: session_id: int.
    مدل‌ها: ShootSession؛ فراخوانی‌ها: shared_task، services.run_analysis.
    """
    from . import services

    session = ShootSession.objects.filter(pk=session_id).select_related("product", "store").first()
    if session is not None:
        services.run_analysis(session)


@shared_task(ignore_result=True, soft_time_limit=900)
def voice_task(session_id: int) -> None:
    """تسکِ Celery: کارِ «صدا»ی جلسهٔ فیلم‌برداری (shoot.voice) را اجرا می‌کند.
    ورودی: session_id: int.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: ShootSession؛ فراخوانی‌ها: shared_task، voice.build_cues،
    logger.exception.
    """
    from . import voice

    session = ShootSession.objects.filter(pk=session_id).select_related("store").first()
    if session is None:
        return
    try:
        result = voice.build_cues(session)
    except Exception as exc:  # noqa: BLE001
        logger.exception("shoot: voice cues for session %s failed", session_id)
        result = {"state": "FAILED", "clips": {}, "error": str(exc)[:300]}
    ShootSession.objects.filter(pk=session_id).update(voice=result)


def _run_output(output_id: int, user_id, kind: str) -> None:
    """خروجیِ جلسه (ویدیو یا پوستر) را رندر می‌کند و وضع و پیشرفتش را در ShootOutput می‌نویسد.
    ورودی: output_id: int، user_id، kind: str.
    مدل‌ها: ShootOutput؛ فراخوانی‌ها: services.set_output، fn، logger.exception، get_user_model.
    """
    from django.contrib.auth import get_user_model

    from . import render, services

    output = ShootOutput.objects.filter(pk=output_id).select_related("session", "session__store",
                                                                      "session__product").first()
    if output is None or output.state not in (ShootOutput.State.QUEUED, ShootOutput.State.RUNNING):
        return
    user = get_user_model().objects.filter(pk=user_id).first() if user_id else None
    services.set_output(output, state=ShootOutput.State.RUNNING, progress=0.02, message="شروع شد")

    def progress(frac: float, message: str) -> None:
        """پیشرفتِ رندر (۰ تا ۰٫۹۹) و پیام را در خروجی ذخیره می‌کند.
        ورودی: frac: float، message: str.
        کار: services.set_output (output, progress=round (min (0.99, max (0.0, frac)), 3),
        message=message[:300])
        """
        services.set_output(output, progress=round(min(0.99, max(0.0, frac)), 3), message=message[:300])

    try:
        fn = render.render_video if kind == ShootOutput.Kind.VIDEO else render.render_poster
        result = fn(output, user, progress)
    except Exception as exc:  # noqa: BLE001
        logger.exception("shoot: output %s failed", output_id)
        services.set_output(output, state=ShootOutput.State.FAILED, message="ناموفق", error=str(exc)[:3000])
        return
    services.set_output(output, state=ShootOutput.State.READY, progress=1.0, message="آماده",
                        file=result["file"], thumb=result["thumb"], stats=result["stats"])


@shared_task(ignore_result=True, soft_time_limit=1800)
def render_video_task(output_id: int, user_id=None) -> None:
    """تسکِ Celery: خروجیِ ویدیوییِ جلسه را رندر می‌کند.
    ورودی: output_id: int، user_id = None.
    کار: _run_output (output_id, user_id, ShootOutput.Kind.VIDEO)
    """
    _run_output(output_id, user_id, ShootOutput.Kind.VIDEO)


@shared_task(ignore_result=True, soft_time_limit=1800)
def render_poster_task(output_id: int, user_id=None) -> None:
    """تسکِ Celery: خروجیِ پوسترِ جلسه را رندر می‌کند.
    ورودی: output_id: int، user_id = None.
    کار: _run_output (output_id, user_id, ShootOutput.Kind.POSTER)
    """
    _run_output(output_id, user_id, ShootOutput.Kind.POSTER)
