"""نماهای «برنامهٔ گوشی»: تازه‌ترین نسخه، دانلود و QR (برای همه) و گذاشتن/ویرایشِ نسخه (فقط کارمند از پنل).

مسیرها در urls.py زیرِ /api/v1/mobile/app/ و /api/v1/mobile/admin/app/؛ منطق در app_release.py.
"""
from __future__ import annotations

import os

from django.db.models import F
from django.http import HttpResponse, HttpResponseRedirect
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.design_studio import qr

from . import app_release
from .base import MobileAPIView, MobileError, _FixedRateThrottle, client_ip, log_action
from .models import AppRelease
from .views_admin import PanelView


class AppThrottle(_FixedRateThrottle):
    """محدودیتِ نرخِ پرسشِ نسخه و دانلود، برای هر نشانیِ اینترنتی."""
    scope = "mobile_app"
    rate_text = "60/min"

    def get_cache_key(self, request, view):
        """کلیدِ شمارش: نشانیِ IP."""
        return self.cache_format % {"scope": self.scope, "ident": client_ip(request) or "?"}


class PublicAppView(MobileAPIView):
    """پایهٔ نماهای عمومیِ برنامه (بی ورود)."""
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AppThrottle]


class AppLatestView(PublicAppView):
    """GET app/latest/?build=12 ⇒ تازه‌ترین نسخه و این‌که برای این گوشی به‌روزرسانی هست یا نه."""

    def get(self, request):
        """نسخهٔ گوشی اختیاری است؛ عددِ نادرست نادیده گرفته می‌شود."""
        raw = str(request.query_params.get("build") or "")
        build = int(raw) if raw.isascii() and raw.isdigit() and len(raw) < 10 else None
        return Response(app_release.payload(app_release.latest(), build), headers={"Cache-Control": "no-store"})


class AppDownloadView(PublicAppView):
    """GET app/download/ ⇒ فرستادن به فایلِ تازه‌ترین نسخه (خودِ فایل را وب‌سرور می‌دهد)."""

    def get(self, request):
        """یک دانلود می‌شمارد و به نشانیِ فایل می‌فرستد."""
        row = app_release.latest()
        if row is None:
            raise MobileError("no_release", "هنوز نسخه‌ای از برنامهٔ گوشی گذاشته نشده است.", 404)
        AppRelease.objects.filter(pk=row.pk).update(downloads=F("downloads") + 1)
        answer = HttpResponseRedirect(row.file.url)
        answer["Cache-Control"] = "no-store"
        return answer


def page_url(request) -> str:
    """نشانیِ صفحهٔ «برنامهٔ گوشی» روی همین سرور."""
    return (os.getenv("PUBLIC_BASE_URL") or request.build_absolute_uri("/")).rstrip("/") + "/app"


class AppQrView(PublicAppView):
    """GET app/qr.svg ⇒ QRِ صفحهٔ برنامه؛ با دوربینِ گوشی خوانده می‌شود."""

    def get(self, request):
        """نبودِ کتابخانهٔ QR ⇒ ۴۰۴ با جملهٔ فارسی (صفحه بی‌QR هم کار می‌کند)."""
        m = qr.matrix(page_url(request), border=3)
        if not m:
            raise MobileError("no_qr", "ساختِ QR روی این سرور آماده نیست.", 404)
        dots = "".join(f"M{x} {y}h1v1h-1z" for y, line in enumerate(m) for x, dark in enumerate(line) if dark)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {len(m)} {len(m)}" shape-rendering="crispEdges">'
               f'<rect width="100%" height="100%" fill="#fff"/><path d="{dots}" fill="#111"/></svg>')
        return HttpResponse(svg, content_type="image/svg+xml", headers={"Cache-Control": "max-age=3600"})


class AdminAppView(PanelView):
    """پنل: GET فهرستِ نسخه‌ها؛ POST گذاشتنِ نسخهٔ تازه (فایلِ ``file``، ``notes``، ``required``)."""
    parser_classes = [MultiPartParser, JSONParser]

    def get(self, request):
        """نسخه‌ها، تازه‌ترین اول، با نشانیِ صفحهٔ دانلود."""
        rows = AppRelease.objects.select_related("uploaded_by").order_by("-build")[:20]
        return Response({"page_url": page_url(request), "results": [app_release.admin_row(r) for r in rows]})

    def post(self, request):
        """فایل سنجیده و منتشر می‌شود؛ ``required=1`` یعنی همهٔ نسخه‌های قبلی باید به‌روز شوند."""
        up = request.FILES.get("file")
        if up is None:
            raise MobileError("no_file", "فایلِ برنامه (APK) را انتخاب کنید.")
        required = str(request.data.get("required") or "").lower() in ("1", "true", "on")
        try:
            row = app_release.publish(up, notes=str(request.data.get("notes") or ""), user=request.user)
        except app_release.ReleaseError as exc:
            raise MobileError(exc.code, exc.message) from exc
        if required:
            row.min_build = row.build
            row.save(update_fields=["min_build"])
        log_action(request, "app.release", str(row.build), {"version": row.version, "required": required}, message=f"نسخهٔ {row.version} برنامهٔ گوشی گذاشته شد")
        return Response(app_release.admin_row(row), status=201)


class AdminAppDetailView(PanelView):
    """پنل: PATCH روشن/خاموش کردن یا ویرایشِ «چه چیزی تازه است» ِ یک نسخه."""

    def patch(self, request, pk):
        """نسخهٔ خاموش دیگر به گوشی‌ها پیشنهاد نمی‌شود (اگر ایرادی داشت)."""
        row = AppRelease.objects.filter(pk=pk).first()
        if row is None:
            raise MobileError("not_found", "این نسخه پیدا نشد.", 404)
        if "is_active" in request.data:
            row.is_active = bool(request.data["is_active"])
        if "notes" in request.data:
            row.notes = str(request.data["notes"] or "").strip()[:4000]
        row.save(update_fields=["is_active", "notes"])
        log_action(request, "app.release.edit", str(row.build), {"is_active": row.is_active})
        return Response(app_release.admin_row(row))
