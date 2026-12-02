"""«عملیاتِ سرور» برای پنل (فقط کارکنان): آخرین بکاپ + آزمون‌های شبانهٔ سایت. GET /api/v1/compute/ops/"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: ops
# وابسته به: compute.ops_status
# توسط: compute.urls
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import ops_status


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def ops(request):
    """نمای API (تابعی) — متدها: GET: عملیات. مسیر: /api/v1/compute/ops/.
    ورودی: request؛ خروجی: Response.
    برمی‌گرداند: Response (ops_status.ops_status ())
    """
    return Response(ops_status.ops_status())
