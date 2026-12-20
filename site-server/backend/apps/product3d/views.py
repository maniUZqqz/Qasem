"""API ِ «مدل سه‌بعدی از عکس محصول» (پنل › فروشگاه).

    GET    stores/<id>/product3d/                         مدل‌ها (+ ‎?product=<id>‎) + گزینه‌ها + وضعیتِ سرورِ پردازش
    GET    stores/<id>/product3d/status/                  فقط وضعیتِ سرورِ پردازش
    POST   stores/<id>/product3d/models/                  multipart: photos[] و/یا refs (JSON) و/یا product_id + انتخاب‌ها ⇒ مدلِ تازه
    GET    stores/<id>/product3d/models/<pk>/             یک مدل (وضعیتِ کارِ گره را تازه می‌کند؛ کارِ تمام‌شده را به سایت می‌آورد)
    DELETE stores/<id>/product3d/models/<pk>/             حذفِ مدل (فایل‌های سایت + دارایی‌های سرورِ پردازش)
    POST   stores/<id>/product3d/models/<pk>/<action>/    cancel | retry | pull | library | up3d (فقط مدیرِ سامانه) | public | unpublish
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: OverviewView، StatusView، ModelListView، ModelView، ModelActionView
# وابسته به: product3d.models، product3d.services، stores، stores.access
# توسط: product3d.urls
# آزمون‌ها: product3d.tests
from __future__ import annotations

import json
import logging

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.stores import access

from . import services
from .models import Product3D, Product3DPull

logger = logging.getLogger(__name__)


def _err(message: str, code: str = "product3d", http=status.HTTP_400_BAD_REQUEST):
    """پاسخِ خطای هم‌شکل: {"error": {code, message}}. ورودی: پیام، کد، کدِ HTTP. خروجی: Response."""
    return Response({"error": {"code": code, "message": message}}, status=http)


def _rd(run, request) -> dict:
    """run_dict ِ جزئیات با دسترسی‌های همین کاربر (مثلاً can_up3d). ورودی: run، request. خروجی: dict."""
    return services.run_dict(run, user=request.user)


def _data(request) -> dict:
    """بدنهٔ درخواست را به dict ساده تبدیل می‌کند (multipart: فیلدهای JSON-شده مثل refs و dims_cm هم خوانده می‌شوند). ورودی: request. خروجی: dict."""
    raw = request.data
    out = {}
    for key in raw.keys():
        val = raw.get(key)
        if key in ("refs", "dims_cm", "formats", "extra_refs") and isinstance(val, str):
            try:
                val = json.loads(val)
            except ValueError:
                val = [v for v in val.split(",") if v] if key != "dims_cm" else {}
        out[key] = val
    return out


class OverviewView(APIView):
    """فهرستِ مدل‌های فروشگاه + گزینه‌ها + وضعیتِ سرورِ پردازش؛ GET؛ IsAuthenticated."""
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به GET: مدل‌ها (۴۰ تای اخیر، با تازه‌سازیِ مدل‌های فعال)، presets، status. خروجی: Response."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        qs = Product3D.objects.filter(store=store)
        if request.query_params.get("product", "").isdigit():
            qs = qs.filter(product_id=int(request.query_params["product"]))
        runs = list(qs.order_by("-created_at")[:40])
        for run in runs:
            if run.active:
                try:
                    services.refresh(run)
                except Exception:  # noqa: BLE001 — یک مدلِ خراب صفحه را خالی نکند
                    logger.exception("product3d refresh failed for %s", run.pk)
        return Response({"models": [services.run_dict(r, detail=False) for r in runs], "presets": services.presets(), "status": services.status()})


class StatusView(APIView):
    """فقط وضعیتِ سرورِ پردازش (برای پرس‌وجوی دوره‌ای)؛ GET."""
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به GET. خروجی: Response (services.status)."""
        access.get_store(request.user, store_id, access.CONTENT, write=False)
        return Response(services.status())


class SizeHintsView(APIView):
    """اندازه‌های واقعیِ پیشنهادی از مشخصاتِ یک محصول (برای پر کردنِ «اندازهٔ واقعی» در فرم)؛ GET ?product=<id>."""
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به GET. ورودی: product (شناسهٔ محصولِ همین فروشگاه). خروجی: Response {hints، auto}؛ محصولِ ناموجود ⇒ ۴۰۴."""
        from apps.products.models import Product

        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        pid = request.query_params.get("product", "")
        product = Product.objects.filter(pk=int(pid), store=store).first() if pid.isdigit() else None
        if product is None:
            return _err("محصول پیدا نشد.", "not_found", status.HTTP_404_NOT_FOUND)
        return Response({"hints": services.size_hints(product), "auto": services.auto_dims(product)})


class ModelListView(APIView):
    """ساختنِ مدلِ تازه؛ POST (multipart یا JSON)."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, store_id):
        """پاسخ به POST: photos[] (فایل‌ها)، refs، product_id، title، engine، quality، dims_cm، material، accept_territory. خروجی: Response (۲۰۱)."""
        store = access.get_store(request.user, store_id, access.CONTENT)
        try:
            run = services.create(store, request.user, _data(request), request.FILES.getlist("photos"))
        except services.Product3DError as exc:
            return _err(str(exc), exc.code, exc.status)
        return Response(_rd(run, request), status=status.HTTP_201_CREATED)


class ModelView(APIView):
    """یک مدل: GET (تازه‌سازی) و DELETE."""
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id, pk):
        """پاسخ به GET: مدل با جزئیات (و تازه‌سازیِ درخواست‌های دریافتِ فعال). خروجی: Response."""
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        run = get_object_or_404(Product3D, pk=pk, store=store)
        try:
            services.refresh(run)
            for pl in run.pulls.filter(state__in=Product3DPull.ACTIVE):
                services.refresh_pull(pl)
        except Exception:  # noqa: BLE001
            logger.exception("product3d refresh failed for %s", run.pk)
        run.refresh_from_db()
        return Response(_rd(run, request))

    def delete(self, request, store_id, pk):
        """پاسخ به DELETE: حذفِ مدل و فایل‌هایش. خروجی: Response (۲۰۴)."""
        store = access.get_store(request.user, store_id, access.CONTENT)
        run = get_object_or_404(Product3D, pk=pk, store=store)
        services.delete_run(run)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ModelActionView(APIView):
    """کارهای یک مدل: cancel، retry، pull، library، up3d، public، unpublish؛ POST."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, store_id, pk, action):
        """پاسخ به POST /<action>/ . retry: {engine?، accept_territory?، quality?} + photos[]/extra_refs برای «عکسِ بیشتر»؛ pull: {names: []}. خروجی: Response."""
        store = access.get_store(request.user, store_id, access.CONTENT)
        run = get_object_or_404(Product3D, pk=pk, store=store)
        data = _data(request)
        try:
            if action == "cancel":
                return Response(_rd(services.cancel(run), request))
            if action == "retry":
                new = services.retry(run, request.user, engine=data.get("engine") or None, accept_territory=str(data.get("accept_territory")).lower() in ("1", "true", "yes", "on"),
                                     extra_uploads=request.FILES.getlist("photos"), extra_refs=data.get("extra_refs") or [], quality=data.get("quality") or None)
                return Response(_rd(new, request), status=status.HTTP_201_CREATED)
            if action == "pull":
                names = data.get("names") or []
                if isinstance(names, str):
                    names = [n for n in names.split(",") if n]
                return Response(services.pull_dict(services.request_pull(run, list(names))), status=status.HTTP_201_CREATED)
            if action == "library":
                return Response(services.add_to_library(run, request.user))
            if action == "up3d":
                if not services.can_use_up3d(request.user):
                    return _err("گذاشتنِ مدل در «ویدیوی سه‌بعدی» فعلاً فقط برای مدیرِ سامانه است؛ ابزارِ ویدیوی سه‌بعدی هنوز برای هر فروشگاه جدا نشده. "
                                "از زاویه‌ها و ویدیوی چرخان در پوستر و ریل استفاده کنید.", "up3d_admin_only", status.HTTP_403_FORBIDDEN)
                res = services.register_up3d_prop(run)
                return Response({"asset_id": res["asset_id"], "pack": res["pack"]})
            if action in ("public", "unpublish"):
                return Response(_rd(services.set_public(run, action == "public"), request))
        except services.Product3DError as exc:
            return _err(str(exc), exc.code, exc.status)
        return _err("کارِ نامعتبر است.", "bad_action", status.HTTP_404_NOT_FOUND)
