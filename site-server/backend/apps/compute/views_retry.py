"""«پردازشِ دوباره» در «صفِ پردازش» (فقط کارکنان).

    POST /api/v1/compute/queue/retry-failed/          {state: "FAILED"|"CANCELLED", kind?}  ⇒ همهٔ ردیف‌های همان فیلتر
    GET  /api/v1/compute/store-jobs/?state=bad|failed|cancelled&days=7&limit=50  ⇒ کارهای فروشگاه‌ها که ناموفق/لغو شدند
    POST /api/v1/compute/store-jobs/<id>/retry/                                   ⇒ یکی
    POST /api/v1/compute/store-jobs/retry-all/        {state: "failed"|"cancelled", days?} ⇒ همه

منطق: apps.compute.queue (ردیف‌های صف) و apps.jobs.retry (کارهای فروشگاه).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: queue_retry_failed، store_jobs، store_job_retry، store_jobs_retry_all
# وابسته به: compute.queue، jobs، jobs.models، jobs.retry
# توسط: compute.urls
from __future__ import annotations

from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import queue as QV


def _data(request) -> dict:
    """بدنهٔ JSONِ درخواست را به‌شکلِ dict برمی‌گرداند (چیزِ دیگر ⇒ {}).
    ورودی: request؛ خروجی: dict.
    برمی‌گرداند: request.data if isinstance (request.data, dict) else {}
    """
    return request.data if isinstance(request.data, dict) else {}


def _int(value, default: int, lo: int, hi: int) -> int:
    """مقدار را عددِ صحیح می‌کند و در بازهٔ [lo, hi] نگه می‌دارد؛ ناخوانا ⇒ default.
    ورودی: value، default: int، lo: int، hi: int؛ خروجی: int.
    """
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def queue_retry_failed(request):
    """نمای API (تابعی) — متدها: POST: تلاشِ دوبارهٔ صف ناموفق. مسیر:
    /api/v1/compute/queue/retry-failed/.
    ورودی: request؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، _data، QV.retry_many، Response.
    """
    d = _data(request)
    state = str(d.get("state") or "FAILED").upper()
    out = QV.retry_many(state=state, kind=str(d.get("kind") or "").strip()[:40])
    return Response(out)


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def store_jobs(request):
    """نمای API (تابعی) — متدها: GET: کار‌های فروشگاه. مسیر: /api/v1/compute/store-jobs/.
    ورودی: request؛ خروجی: Response.
    """
    qp = request.query_params
    return Response(QV.store_jobs(state=(qp.get("state") or "bad").strip().lower(), days=_int(qp.get("days"), 7, 1, 90),
                                  limit=_int(qp.get("limit"), 50, 1, 200)))


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def store_job_retry(request, pk: int):
    """نمای API (تابعی) — متدها: POST: تلاشِ دوبارهٔ کارِ فروشگاه. مسیر:
    /api/v1/compute/store-jobs/<int:pk>/retry/.
    ورودی: request، pk: int؛ خروجی: Response.
    مدل‌ها: Job؛ فراخوانی‌ها: api_view، permission_classes، get_object_or_404، Response،
    JR.retry، QV.store_job_row.
    """
    from apps.jobs import retry as JR
    from apps.jobs.models import Job

    job = get_object_or_404(Job.objects.select_related("store"), pk=pk)
    try:
        job = JR.retry(job, actor=request.user)
    except JR.RetryError as exc:
        return Response({"error": exc.message}, status=exc.status)
    return Response({**QV.store_job_row(job), "notice": "کار دوباره در صف گذاشته شد."})


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def store_jobs_retry_all(request):
    """نمای API (تابعی) — متدها: POST: all تلاشِ دوبارهٔ کار‌های فروشگاه. مسیر:
    /api/v1/compute/store-jobs/retry-all/.
    ورودی: request؛ خروجی: Response.
    مدل‌ها: Job؛ فراخوانی‌ها: api_view، permission_classes، _data، Response، JR.retry_many،
    _int.
    """
    from apps.jobs import retry as JR
    from apps.jobs.models import Job

    d = _data(request)
    state = {"failed": "FAILED", "cancelled": "CANCELLED"}.get(str(d.get("state") or "failed").lower(), "FAILED")
    since = timezone.now() - timedelta(days=_int(d.get("days"), 7, 1, 90))
    qs = Job.objects.filter(state=state, updated_at__gte=since).order_by("updated_at")
    return Response(JR.retry_many(qs, actor=request.user, limit=100))
