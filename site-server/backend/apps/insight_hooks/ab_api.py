# -*- coding: utf-8 -*-
"""API پنل برای «آزمایش A/B» (فقط کارکنان) روی بستهٔ nm_insight ۱٫۱٫۱.

چه می‌کند: ساخت/ویرایش/حذفِ آزمایش، شروع و توقف، و گزارشِ نتیجه با جملهٔ فارسیِ «هنوز کافی نیست / برنده: …». همهٔ منطق (اعتبارسنجی، تغییرهای مجاز،
آزمونِ معناداری، جملهٔ نتیجه) در `nm_insight.experiments` است؛ اینجا فقط پوستهٔ DRF و دسترسی است. بازدیدکننده‌ها نسخه را از راهِ ردیاب
(`/insight/t.js` ⇒ `POST /insight/x`) می‌گیرند؛ این فایل چیزی به بازدیدکننده نمی‌دهد.

مسیرها (زیرِ `/api/v1/insight/ab/`، فقط `is_staff`): `meta/`، `experiments/` (GET فهرست، POST ساخت)، `experiments/<id>/` (GET، PATCH، DELETE)،
`experiments/<id>/start/`، `experiments/<id>/stop/`، `experiments/<id>/report/`. خطای اعتبارسنجی ⇒ ۴۰۰ با `{"detail": "<پیامِ فارسی>"}`.
اگر بستهٔ nm_insight نصب نباشد همه ۵۰۳ با پیامِ فارسی می‌دهند.

یک مسیرِ عمومی هم هست: `hold/`. سایتِ عمومی (website، جدا از جنگو و با صفحه‌های کش‌شده) متنِ کوتاهِ «این المان زیرِ آزمایش است، تا نسخهٔ بازدیدکننده نیامده نشانش نده»
را از آن می‌گیرد و در `<head>` می‌گذارد تا متنِ اصلی جلوی چشمِ بازدیدکننده عوض نشود. `tell_website()` بعد از هر شروع/توقف/ویرایش سایت را خبر می‌کند.

چه کسی صدا می‌زند: `urls.py` (از `config/urls.py`)؛ فرانت: `frontend/src/features/marketing/ab/`.
"""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

NOT_READY = "بستهٔ آزمایش A/B (nm_insight) روی این سرور نصب یا روشن نیست."


def _package():
    """ماژول‌های `experiments` و `models` بسته؛ خروجی: (experiments, models) یا (None, None) اگر نصب نیست."""
    try:
        from nm_insight import experiments, models

        return experiments, models
    except Exception:  # noqa: BLE001 - بسته نصب نیست یا خراب است: ۵۰۳ فارسی می‌دهیم
        return None, None


def _not_ready() -> Response:
    """پاسخِ ۵۰۳ برای وقتی بسته نصب نیست."""
    return Response({"detail": NOT_READY}, status=status.HTTP_503_SERVICE_UNAVAILABLE)


def _bad(message: str) -> Response:
    """پاسخِ ۴۰۰ با پیامِ فارسی در `detail`."""
    return Response({"detail": message}, status=status.HTTP_400_BAD_REQUEST)


HELD_KEY = "insight-ab-held"   # آخرین فهرستی که به سایت خبر داده شد (برای این‌که ذخیرهٔ پیش‌نویس‌ها سایت را بی‌خود تازه نکند)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def hold(request):
    """GET /api/v1/insight/ab/hold/ ⇐ {"js": "…"}: متنِ `<head>` برای نگه داشتنِ المان‌های زیرِ آزمایش از اولین رسمِ صفحه؛ بی‌آزمایش یا بی‌بسته رشتهٔ خالی.

    عمومی است، چون همان چیزی است که `/insight/t.js` به هر بازدیدکننده می‌دهد (مسیرِ صفحه و انتخابگرِ المان؛ نه نامِ آزمایش و نه نسخه‌ها).
    """
    ex, _ = _package()
    script = getattr(ex, "hold_script", None)      # بستهٔ پیش از ۱٫۲٫۵ این را ندارد
    return Response({"js": script() if script else ""})


def tell_website(**_kwargs) -> bool:
    """گیرندهٔ `nm_insight.experiments.changed`: اگر فهرستِ المان‌های زیرِ آزمایش واقعاً عوض شده، کشِ صفحه‌های سایتِ عمومی را تازه می‌کند.

    خروجی: True اگر سایت خبر شد. اثرِ جانبی: یک کلید در کش و (بعد از commit، در رشتهٔ پس‌زمینه) یک درخواست به سایت (apps/cms/revalidate.py).
    """
    from django.core.cache import cache

    from apps.cms import revalidate

    ex, _ = _package()
    if ex is None:
        return False
    held = ex.held_elements()
    if cache.get(HELD_KEY, []) == held:
        return False
    cache.set(HELD_KEY, held, None)
    revalidate.ping("ab")
    return True


def connect() -> None:
    """`tell_website` را به سیگنالِ بسته وصل می‌کند (idempotent؛ بستهٔ پیش از ۱٫۲٫۵ سیگنال ندارد و هیچ کاری نمی‌شود). از `AppConfig.ready()` صدا زده می‌شود."""
    ex, _ = _package()
    signal = getattr(ex, "changed", None)
    if signal is not None:
        signal.connect(tell_website, dispatch_uid="insight_hooks_ab_hold")


def _sites() -> list[dict]:
    """سایت‌های منتشرشدهٔ زنده برای انتخابِ «صفحه»: [{key, name, page_path}] (مسیرِ ردیاب برای هر سایت با پیشوندِ `/sites/<کلید>/` است)."""
    try:
        from apps.projects.models import PublishedSite

        rows = PublishedSite.objects.filter(state=PublishedSite.LIVE).select_related("project").order_by("key")[:100]
        return [{"key": s.key, "name": getattr(s.project, "name", "") or s.key, "page_path": "/sites/%s/" % s.key} for s in rows]
    except Exception:  # noqa: BLE001 - فهرستِ سایت‌ها اختیاری است
        return []


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def meta(request):
    """GET /api/v1/insight/ab/meta/ ⇐ گزینه‌های فرم: رویدادهای هدف، سایت‌های منتشرشده، کمینهٔ داده و کلیدهای مجازِ تغییر."""
    ex, models = _package()
    if ex is None:
        return _not_ready()
    return Response({
        "goal_events": [{"key": k, "label": label} for k, label in models.EVENT_TYPES if k not in ("api_call", "link_click")],
        "sites": _sites(),
        "min_per_arm": ex.MIN_PER_ARM,
        "change_keys": list(ex.CHANGE_KEYS),
        "max_variants": 6,
    })


def _form(data) -> dict:
    """بدنهٔ درخواست را به دیکشنریِ `save_experiment` تبدیل می‌کند (فقط کلیدهای شناخته‌شده؛ بقیه نادیده)."""
    keys = ("name", "key", "description", "page_path", "element", "goal_event_type", "goal_event_name", "goal_path", "variants")
    return {k: data.get(k) for k in keys if k in data}


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAdminUser])
def experiments_list(request):
    """GET ⇐ فهرستِ آزمایش‌ها (تازه‌ترین اول)؛ POST ⇐ ساختِ آزمایشِ پیش‌نویس (شروعش جداست)."""
    ex, models = _package()
    if ex is None:
        return _not_ready()
    if request.method == "GET":
        rows = models.Experiment.objects.prefetch_related("variants").order_by("-created_at")[:200]
        return Response([ex.describe(e) for e in rows])
    try:
        exp = ex.save_experiment(_form(request.data))
    except ex.ExperimentError as e:
        return _bad(str(e))
    return Response(ex.describe(exp), status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([permissions.IsAdminUser])
def experiment_detail(request, pk: int):
    """GET ⇐ یک آزمایش؛ PATCH ⇐ ویرایش (نسخه‌ها فقط وقتی آزمایش در حال اجرا نیست)؛ DELETE ⇐ حذف (آزمایشِ در حال اجرا اول باید متوقف شود)."""
    ex, models = _package()
    if ex is None:
        return _not_ready()
    exp = get_object_or_404(models.Experiment.objects.prefetch_related("variants"), pk=pk)
    if request.method == "GET":
        return Response(ex.describe(exp))
    if request.method == "DELETE":
        if exp.status == "running":
            return _bad("آزمایشِ در حال اجرا را اول متوقف کنید.")
        exp.delete()
        ex.reset_cache()
        return Response(status=status.HTTP_204_NO_CONTENT)
    base = {"name": exp.name, "description": exp.description, "page_path": exp.page_path, "element": exp.element,
            "goal_event_type": exp.goal_event_type, "goal_event_name": exp.goal_event_name, "goal_path": exp.goal_path}
    base.update(_form(request.data))
    base.pop("key", None)                      # کلیدِ آزمایش پس از ساخت عوض نمی‌شود (رویدادهای ثبت‌شده با آن می‌آیند)
    try:
        exp = ex.save_experiment(base, exp)
    except ex.ExperimentError as e:
        return _bad(str(e))
    return Response(ex.describe(exp))


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def experiment_start(request, pk: int):
    """POST ⇐ شروعِ آزمایش (از همین لحظه شمارش می‌شود)."""
    ex, models = _package()
    if ex is None:
        return _not_ready()
    exp = get_object_or_404(models.Experiment, pk=pk)
    try:
        ex.start(exp)
    except ex.ExperimentError as e:
        return _bad(str(e))
    return Response(ex.describe(exp))


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def experiment_stop(request, pk: int):
    """POST ⇐ توقفِ آزمایش (دیگر نسخه‌ای سرو نمی‌شود؛ نتیجه می‌ماند)."""
    ex, models = _package()
    if ex is None:
        return _not_ready()
    exp = get_object_or_404(models.Experiment, pk=pk)
    ex.stop(exp)
    return Response(ex.describe(exp))


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def experiment_report(request, pk: int):
    """GET ⇐ نتیجه: به‌ازای هر نسخه بازدیدکننده، تبدیل، نرخ، بهبود، p-value و جملهٔ فارسیِ «هنوز کافی نیست / برنده: …» (`verdict`)."""
    ex, models = _package()
    if ex is None:
        return _not_ready()
    exp = get_object_or_404(models.Experiment.objects.prefetch_related("variants"), pk=pk)
    rep = ex.report(exp)
    for r in rep["rows"]:                      # بی‌نهایت/NaN در JSON نیست؛ بهبودِ نامعلوم = null
        if r.get("uplift") is not None and (r["uplift"] != r["uplift"] or abs(r["uplift"]) == float("inf")):
            r["uplift"] = None
    return Response(rep)
