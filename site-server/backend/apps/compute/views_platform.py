# -*- coding: utf-8 -*-
"""«آزمونِ خودکارِ سرورِ پردازش» و خودکارهای گره (۱۴۰۵/۰۸/۲۱) — فقط کارکنان.

    GET  /api/v1/compute/selftests/                   همهٔ گره‌ها: آخرین اجرا + فهرستِ آزمون‌ها + خودکارها + پیشرفتِ کلی
    POST /api/v1/compute/selftests/run/               {node, deep?, only?}  ⇒ اجرای تازه («آزمونِ کامل»)
    GET  /api/v1/compute/selftests/<id>/              یک اجرا با همهٔ نتیجه‌ها
    POST /api/v1/compute/selftests/<id>/rerun/        {key}  ⇒ «دوباره» برای یک آزمون
    GET  /api/v1/compute/selftests/history/?node=     اجراهای اخیر
    GET  /api/v1/compute/progress/                    پیشرفتِ کلیِ صف به تفکیکِ نوعِ کار
    POST /api/v1/compute/nodes/<pk>/bootstrap/        «تلاش دوباره» برای نصبِ نیازمندی‌ها (دستورِ bootstrap)
    POST /api/v1/compute/nodes/<pk>/autostart/        {enabled}  ⇒ شروعِ خودکارِ برنامه هنگامِ روشن شدنِ کامپیوتر
    GET/POST /api/v1/compute/owner-steps/              کارهایی که فقط مالک می‌تواند بکند (وضعیتِ زنده + تیکِ تصمیم‌ها)
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: catalog، node_block، overview، run_detail، history، start، rerun، progress و 3 مورد دیگر
# وابسته به: compute.autopilot، compute.bootstrap_fa، compute.commands، compute.models، compute.owner_steps،
# compute.sched، compute.selftests و 1 مورد دیگر
# توسط: compute.urls
# آزمون‌ها: compute.tests_bootstrap_fa
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import exceptions, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import autopilot, bootstrap_fa, sched
from . import commands as C
from .models import ComputeNode, ComputeSettings, SelfTestRun
from .selftests import REGISTRY, load_all, runner, tests


def _data(request) -> dict:
    """بدنهٔ JSONِ درخواست را به‌شکلِ dict برمی‌گرداند (چیزِ دیگر ⇒ {}).
    ورودی: request؛ خروجی: dict.
    برمی‌گرداند: request.data if isinstance (request.data, dict) else {}
    """
    return request.data if isinstance(request.data, dict) else {}


def catalog() -> list[dict]:
    """فهرستِ آزمون‌های خودکارِ ثبت‌شده (کلید، برچسب، گروه، نوع، عمیق‌بودن) را برای پاسخ به dict تبدیل می‌کند.
    خروجی: list[dict].
    """
    return [{"key": t.key, "label": t.label, "group": t.group, "kind": t.kind, "deep": t.deep, "optional": t.optional,
             "final": t.final, "describe": t.describe, "after": list(t.after)} for t in tests(deep=True)]


def node_block(node: ComputeNode) -> dict:
    """بلوکِ «آزمونِ خودکار» یک گره برای پنل: آخرین اجرا + توانمندی‌ها + وضعِ راه‌اندازیِ اولیه (bootstrap).
    ورودی: node: ComputeNode؛ خروجی: dict.
    فراخوانی‌ها: runner.latest_run، autopilot.status_of، runner.run_json.
    """
    run = runner.latest_run(node)
    caps = node.capabilities or {}
    boot = caps.get("bootstrap") or {}
    return {"id": node.pk, "name": node.name, "online": node.online, "enabled": node.enabled, "agent": caps.get("agent"),
            "gpu": caps.get("gpu") or "", "gpu_info": caps.get("gpu_info") or {}, "last_seen": node.last_seen,
            "run": runner.run_json(run) if run else None, "running": bool(run and run.state == SelfTestRun.State.RUNNING),
            "auto": autopilot.status_of(node), "bootstrap": bootstrap_fa.translate(boot), "autostart": caps.get("autostart") or {},
            "autostart_wanted": (node.desired or {}).get("autostart", True) is not False, "outbox": caps.get("outbox") or {},
            "net": caps.get("net") or {}, "lanes": caps.get("lanes") or {}, "can_bootstrap": "bootstrap" in (caps.get("commands") or [])}


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def overview(request):
    """نمای API (تابعی) — متدها: GET: نمای کلی. مسیر: /api/v1/compute/selftests/.
    ورودی: request؛ خروجی: Response.
    مدل‌ها: ComputeNode؛ فراخوانی‌ها: api_view، permission_classes، load_all، Response، catalog،
    sched.progress_by_kind.
    """
    load_all()
    cfg = ComputeSettings.get()
    return Response({
        "nodes": [node_block(n) for n in ComputeNode.objects.filter(enabled=True)], "catalog": catalog(),
        "settings": {"auto_update": cfg.auto_update, "auto_selftest": cfg.auto_selftest, "nightly_selftest": cfg.nightly_selftest,
                     "nightly_time": cfg.nightly_time, "requeue_after_pass": cfg.requeue_after_pass, "short_burst": cfg.short_burst},
        "progress": sched.progress_by_kind()})


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def run_detail(request, pk):
    """نمای API (تابعی) — متدها: GET: اجرای جزئیات. مسیر: /api/v1/compute/selftests/<int:pk>/.
    ورودی: request، pk؛ خروجی: Response.
    """
    run = get_object_or_404(SelfTestRun, pk=pk)
    return Response(runner.run_json(run))


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def history(request):
    """نمای API (تابعی) — متدها: GET: تاریخچه. مسیر: /api/v1/compute/selftests/history/.
    ورودی: request؛ خروجی: Response.
    مدل‌ها: SelfTestRun؛ فراخوانی‌ها: api_view، permission_classes، Response، runner.run_json.
    """
    qs = SelfTestRun.objects.select_related("node").order_by("-created_at")
    node = request.query_params.get("node")
    if node and node.isdigit():
        qs = qs.filter(node_id=int(node))
    return Response({"runs": [runner.run_json(r, with_results=False) for r in qs[:30]]})


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def start(request):
    """نمای API (تابعی) — متدها: POST: شروع. مسیر: /api/v1/compute/selftests/run/.
    ورودی: request؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، _data، get_object_or_404، runner.active_run،
    runner.start_run.
    """
    d = _data(request)
    node = get_object_or_404(ComputeNode, pk=d.get("node"))
    if not node.online:
        return Response({"error": "سرورِ پردازش خاموش است؛ آزمون فقط روی سرورِ روشن اجرا می‌شود."}, status=status.HTTP_409_CONFLICT)
    existing = runner.active_run(node)
    only = [str(k) for k in d.get("only") or [] if str(k) in REGISTRY] or None
    run = runner.start_run(node, "deep" if d.get("deep") else "manual", getattr(request.user, "username", "") or "", deep=bool(d.get("deep")), only=only,
                           step=False)      # کارها را tick ِ دقیقه‌ای می‌سازد؛ وگرنه جوابِ دکمه از یک دقیقه می‌گذشت و پنل خطا می‌دید
    return Response({**runner.run_json(run), "already_running": existing is not None}, status=status.HTTP_202_ACCEPTED)


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def rerun(request, pk):
    """نمای API (تابعی) — متدها: POST: اجرای دوباره‌ی. مسیر:
    /api/v1/compute/selftests/<int:pk>/rerun/.
    ورودی: request، pk؛ خروجی: Response.
    خطا: exceptions.NotFound؛ فراخوانی‌ها: api_view، permission_classes، get_object_or_404،
    run.refresh_from_db، Response، runner.rerun.
    """
    run = get_object_or_404(SelfTestRun, pk=pk)
    key = str(_data(request).get("key") or "")
    if not run.node.online:
        return Response({"error": "سرورِ پردازش خاموش است."}, status=status.HTTP_409_CONFLICT)
    if runner.rerun(run, key, step=False) is None:
        raise exceptions.NotFound("آزمونی با این کلید در این اجرا نیست.")
    run.refresh_from_db()
    return Response(runner.run_json(run))


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def progress(request):
    """نمای API (تابعی) — متدها: GET: پیشرفت. مسیر: /api/v1/compute/jobs/<uuid:uid>/progress/،
    /api/v1/compute/progress/.
    ورودی: request؛ خروجی: Response.
    برمی‌گرداند: Response (sched.progress_by_kind ())
    """
    return Response(sched.progress_by_kind())


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def node_bootstrap_retry(request, pk):
    """نمای API (تابعی) — متدها: POST: تلاشِ دوبارهٔ راه‌اندازی اولیهٔ گره. مسیر:
    /api/v1/compute/nodes/<int:pk>/bootstrap/.
    ورودی: request، pk؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، get_object_or_404، Response، C.request.
    """
    node = get_object_or_404(ComputeNode, pk=pk)
    try:
        last = C.request(node, "bootstrap", getattr(request.user, "username", "") or "")
    except C.CommandError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_409_CONFLICT)
    return Response({"queued": True, "last": last}, status=status.HTTP_202_ACCEPTED)


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def node_autostart(request, pk):
    """نمای API (تابعی) — متدها: POST: شروعِ خودکارِ گره. مسیر:
    /api/v1/compute/nodes/<int:pk>/autostart/.
    ورودی: request، pk؛ خروجی: Response.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: api_view، permission_classes، get_object_or_404،
    node.save، Response، _data.
    """
    node = get_object_or_404(ComputeNode, pk=pk)
    enabled = bool(_data(request).get("enabled", True))
    desired = dict(node.desired or {})
    desired["autostart"] = enabled
    node.desired = desired
    node.save(update_fields=["desired"])
    return Response({"autostart_wanted": enabled})


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAdminUser])
def owner_steps(request):
    """«کارهایی که فقط خودِ مالک می‌تواند بکند» با وضعیتِ زنده (owner_steps.py). POST {key, done}: تیکِ «انجام شد» برای کارهای تصمیمی."""
    from . import owner_steps as OS

    if request.method == "POST":
        d = _data(request)
        try:
            OS.set_mark(str(d.get("key") or ""), bool(d.get("done")))
        except KeyError:
            return Response({"error": {"code": "not_found", "message": "این مورد پیدا نشد."}}, status=status.HTTP_404_NOT_FOUND)
    return Response(OS.build())
