# -*- coding: utf-8 -*-
"""«الان چه کاری انجام می‌شود» — نماها (منطق در now.py).

    GET  /api/v1/compute/node/now/                     (توکنِ گره) صفِ همین گره با «برای چه» — برای صفحهٔ محلیِ 127.0.0.1
    POST /api/v1/compute/node/now/                     (توکنِ گره) {snapshot, done} ⇒ {actions, watch} — همگام‌سازیِ کارتِ پنل
    POST /api/v1/compute/node/jobs/<uid>/requeue/      (توکنِ گره) {delay_s} — کارِ خودش را بی‌شمارشِ تلاش به صف برمی‌گرداند
    GET  /api/v1/compute/nodes/<pk>/now/               (کارمند) کارتِ «الان» (عکسِ گره، کنترل‌ها، صف)
    POST /api/v1/compute/nodes/<pk>/now/               (کارمند) {action, args} — همان کنترل‌های صفحهٔ محلی؛ با همگام‌سازیِ بعدی اجرا می‌شود
"""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import exceptions, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import now as N
from .api import _node, node_api
from .models import ComputeJob, ComputeNode


@node_api("GET", "POST")
def node_now(request):
    """نمای گره: GET ⇒ صفِ همین گره (فقط کارهای خودش و منتظرهایی که خودش می‌تواند بگیرد)؛ POST ⇒ ذخیرهٔ عکسِ فشرده + گرفتنِ کنترل‌های پنل.

    ورودی: request؛ خروجی: Response.
    """
    node = _node(request)
    if request.method == "GET":
        return Response(N.node_queue(node))
    d = request.data if isinstance(request.data, dict) else {}
    return Response(N.store_snapshot(node, d.get("snapshot"), d.get("done")))


@node_api("POST")
def node_requeue(request, uid):
    """نمای گره: «برگرداندن به صف» ِ کارِ خودِ گره (مالکِ گره خواسته)؛ کارِ گرهٔ دیگر ⇒ ۴۰۳.

    ورودی: request، uid؛ خروجی: Response {ok, state}.
    """
    node = _node(request)
    job = get_object_or_404(ComputeJob, uid=uid)
    if job.node_id != node.pk:
        raise exceptions.PermissionDenied("این کار مالِ سرورِ پردازشِ دیگری است.")
    d = request.data if isinstance(request.data, dict) else {}
    try:
        delay = int(d.get("delay_s", 120))
    except (TypeError, ValueError):
        delay = 120
    ok = N.requeue_by_node(job, node, delay)
    job.refresh_from_db()
    return Response({"ok": ok, "state": job.state})


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAdminUser])
def staff_now(request, pk):
    """نمای کارکنان: GET ⇒ کارتِ «الان» ِ گره؛ POST {action, args} ⇒ صف کردنِ کنترل برای گره (۴۰۹ اگر نامعتبر/شلوغ).

    ورودی: request، pk؛ خروجی: Response.
    """
    node = get_object_or_404(ComputeNode, pk=pk)
    if request.method == "GET":
        return Response(N.panel_view(node))
    d = request.data if isinstance(request.data, dict) else {}
    try:
        row = N.request_action(node, str(d.get("action") or ""), d.get("args") or {}, getattr(request.user, "username", "") or "")
    except N.NowError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_409_CONFLICT)
    return Response({"queued": True, "action": row}, status=status.HTTP_202_ACCEPTED)
