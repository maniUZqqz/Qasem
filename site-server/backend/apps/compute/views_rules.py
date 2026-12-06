# -*- coding: utf-8 -*-
"""API ِ «برنامهٔ زمانیِ پردازش» (فقط کارکنان): کارهای سنگین کِی اجازهٔ اجرا دارند.

    GET    /api/v1/compute/schedule/?store=<id>            گزارشِ کامل: برای هر دسته قاعده، «چه می‌شود و کِی»، شمارِ کارهای منتظر
    PUT    /api/v1/compute/schedule/rules/                 {store?, category, mode, night_start?, night_end?, run_at?, after?} ذخیره
    DELETE /api/v1/compute/schedule/rules/?store=&category=   بازنویسیِ فروشگاه را برمی‌دارد / پیش‌فرض را به پیش‌فرضِ داخلی برمی‌گرداند
    POST   /api/v1/compute/schedule/preview/               همان بدنهٔ PUT ⇒ «اگر ذخیره کنید چه می‌شود» (بدونِ ذخیره)
    POST   /api/v1/compute/schedule/release/               {category, store?} ⇒ «الان اجرا کن» برای کارهای منتظرِ قاعده

`store` خالی/`default` = پیش‌فرضِ همهٔ فروشگاه‌ها. ساعت‌ها به وقتِ تهران‌اند. منطق در rules.py است.
"""
# ── نقشهٔ فایل ──
# اجزای اصلی: schedule_report، schedule_rule، schedule_preview، schedule_release
# وابسته به: compute.rules، stores.models
# توسط: compute.urls
# آزمون‌ها: compute.tests_rules
from __future__ import annotations

from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from . import rules


def _store(raw):
    """«store» از query/body ⇒ شیءِ Store یا None (= پیش‌فرضِ سراسری). شناسهٔ نادرست ⇒ ۴۰۰ فارسی."""
    text = str(raw if raw is not None else "").strip().lower()
    if text in ("", "default", "null", "none", "0"):
        return None
    from apps.stores.models import Store

    store = Store.objects.filter(pk=int(text)).first() if text.isdigit() else None
    if store is None:
        raise ValidationError("فروشگاه پیدا نشد.")
    return store


def _stores_list() -> list:
    """فهرستِ فروشگاه‌ها برای انتخابگرِ «برای کدام فروشگاه»، با تعدادِ بازنویسی‌هایشان."""
    from django.db.models import Count

    from apps.stores.models import Store

    rows = Store.objects.annotate(n=Count("processing_rules")).order_by("name")[:500]
    return [{"id": s.pk, "name": s.name, "overrides": s.n} for s in rows]


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def schedule_report(request):
    """نمای API (تابعی) — متدها: GET: گزارشِ «برنامهٔ زمانیِ پردازش». مسیر: /api/v1/compute/schedule/.
    ورودی: query `store`؛ خروجی: Response (rules.report + فهرستِ فروشگاه‌ها).
    """
    store = _store(request.query_params.get("store"))
    doc = rules.report(store.pk if store else None)
    doc["scope"]["store_name"] = store.name if store else None
    doc["stores"] = _stores_list()
    return Response(doc)


@api_view(["PUT", "POST", "DELETE"])
@permission_classes([permissions.IsAdminUser])
def schedule_rule(request):
    """نمای API (تابعی) — متدها: PUT/POST: ذخیرهٔ یک قاعده؛ DELETE: برداشتنِ بازنویسی. مسیر: /api/v1/compute/schedule/rules/.
    ورودی PUT: {store?, category, mode, …}؛ DELETE: query `store`، `category`. خروجی: Response (گزارشِ تازهٔ همان دامنه).
    """
    src = request.query_params if request.method == "DELETE" else (request.data if isinstance(request.data, dict) else {})
    store = _store(src.get("store"))
    category = str(src.get("category") or "").strip()
    if request.method == "DELETE":
        if category not in rules.CATEGORIES:
            raise ValidationError("دستهٔ کار شناخته نیست.")
        rules.delete_rule(category, store)
    else:
        rules.save_rule(category, src, store=store, user=request.user)
    doc = rules.report(store.pk if store else None)
    doc["scope"]["store_name"] = store.name if store else None
    return Response(doc)


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def schedule_preview(request):
    """نمای API (تابعی) — متدها: POST: «اگر این قاعده را ذخیره کنید چه می‌شود؟» بدونِ نوشتن. مسیر: /api/v1/compute/schedule/preview/.
    ورودی: {category, mode, …}؛ خروجی: Response({rule, decision}).
    """
    data = request.data if isinstance(request.data, dict) else {}
    return Response(rules.preview(str(data.get("category") or ""), data))


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def schedule_release(request):
    """نمای API (تابعی) — متدها: POST: «الان اجرا کن» برای کارهای منتظرِ قاعدهٔ یک دسته. مسیر: /api/v1/compute/schedule/release/.
    ورودی: {category, store?}؛ خروجی: Response({released: تعداد، message}). قاعده عوض نمی‌شود؛ فقط همین کارها آزاد می‌شوند.
    """
    data = request.data if isinstance(request.data, dict) else {}
    store = _store(data.get("store"))
    category = str(data.get("category") or "").strip()
    n = rules.release(category, store.pk if store else None)
    msg = f"{rules.SCH.fa(n)} کار از برنامهٔ زمانی آزاد شد و با اولین فرصت اجرا می‌شود." if n else "کاری منتظرِ برنامهٔ زمانی نبود."
    return Response({"released": n, "message": msg}, status=status.HTTP_200_OK)
