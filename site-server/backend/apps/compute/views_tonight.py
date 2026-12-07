# -*- coding: utf-8 -*-
"""پیشرفتِ روشن‌شدنِ سرورِ پردازش (مسیرِ اصلی `/startup/`؛ نامِ قدیمیِ «امشب» یعنی `/tonight/` فقط نامِ دیگرِ همان است) + «درخواست‌های هوش مصنوعیِ صف‌دار».

    GET  /api/v1/compute/startup/?node=            گزارشِ زنده (tonight.py): همهٔ سرورهای فعال در `nodes`، و گزارشِ همان که خواسته شد (بی‌انتخاب: روشن‌ترین)؛ فقط کارکنان
    POST /api/v1/compute/startup/retry/            {what: update|bootstrap|selftest|requeue|kick, node?}
    (نامِ قدیمیِ همین دو: /compute/tonight/ و /compute/tonight/retry/؛ اسکریپت‌های استقرار و شبیه‌سازیِ گره هنوز آن‌ها را صدا می‌زنند)
    GET  /api/v1/compute/deferred/<uid>/           وضعیت/نتیجهٔ یک درخواستِ صف‌دار (صاحبِ فروشگاه یا کارمند)
    POST /api/v1/compute/deferred/<uid>/cancel/    لغو
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: tonight_report، tonight_retry، deferred_status، deferred_cancel
# وابسته به: compute.deferred، compute.tonight، stores، stores.access
# توسط: compute.urls
from __future__ import annotations

from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import deferred, tonight


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def tonight_report(request):
    """نمای API (تابعی) — متدها: GET: گزارشِ پیشرفتِ روشن‌شدن. مسیر: /api/v1/compute/startup/ (و نامِ قدیمیِ /tonight/).
    ورودی: request؛ خروجی: Response.
    """
    pk = request.query_params.get("node")
    return Response(tonight.build(int(pk) if pk and pk.isdigit() else None))


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def tonight_retry(request):
    """نمای API (تابعی) — متدها: POST: تلاشِ دوبارهٔ پیشرفتِ روشن‌شدن. مسیر: /api/v1/compute/startup/retry/ (و نامِ قدیمیِ /tonight/retry/).
    ورودی: request؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، tonight.retry، Response.
    """
    d = request.data if isinstance(request.data, dict) else {}
    pk = d.get("node")
    what = str(d.get("what") or "")
    if what not in tonight.RETRY:
        return Response({"ok": False, "message": "کارِ ناشناخته."}, status=status.HTTP_400_BAD_REQUEST)
    out = tonight.retry(what, int(pk) if str(pk or "").isdigit() else None, getattr(request.user, "username", "") or "")
    return Response(out, status=status.HTTP_200_OK)             # {ok: false, message} هم ۲۰۰ است: پیامِ فارسی را صفحه نشان می‌دهد


def _allowed(request, uid) -> bool:
    """آیا این کاربر به کارِ صف‌دارِ uid دسترسی دارد؟ (صاحبِ درخواست یا کارکنان).
    ورودی: request، uid؛ خروجی: bool.
    فراخوانی‌ها: deferred.owner_of، access.get_store.
    """
    found, sid = deferred.owner_of(uid)
    if not found:
        return False
    if request.user.is_staff:
        return True
    if sid is None:
        return False                       # درخواستِ سطحِ پلتفرم: فقط کارکنان
    try:
        from apps.stores import access

        access.get_store(request.user, sid, access.CONTENT, write=False)
        return True
    except Exception:  # noqa: BLE001 - not a member of this store
        return False


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def deferred_status(request, uid):
    """نمای API (تابعی) — متدها: GET: وضعیتِ به‌تعویق‌افتاده. مسیر:
    /api/v1/compute/deferred/<uuid:uid>/.
    ورودی: request، uid؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، deferred.status، Response، _allowed.
    """
    if not _allowed(request, uid):
        return Response({"error": {"code": "not_found", "message": "پیدا نشد."}}, status=status.HTTP_404_NOT_FOUND)
    doc = deferred.status(uid)
    if doc is None:
        return Response({"error": {"code": "not_found", "message": "این درخواست دیگر در صف نیست."}}, status=status.HTTP_404_NOT_FOUND)
    return Response(doc)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def deferred_cancel(request, uid):
    """نمای API (تابعی) — متدها: POST: لغوی به‌تعویق‌افتاده. مسیر:
    /api/v1/compute/deferred/<uuid:uid>/cancel/.
    ورودی: request، uid؛ خروجی: Response.
    """
    if not _allowed(request, uid):
        return Response({"error": {"code": "not_found", "message": "پیدا نشد."}}, status=status.HTTP_404_NOT_FOUND)
    return Response({"cancelled": deferred.cancel(uid)})
