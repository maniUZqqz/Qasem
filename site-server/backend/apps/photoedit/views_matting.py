"""حذفِ پس‌زمینه با چند مدل (دورِ ۸) — API پنل. منطق در ``matting_nodes``.

    GET  stores/<id>/photo-editor/matting/                       ⇐ وضعیتِ مدل‌ها (روی سایت / روی سرورِ پردازش)
    POST stores/<id>/photo-editor/matting/run/                   {asset, models:[…]} ⇐ {jobs:[…], skipped:[…]}
    GET  stores/<id>/photo-editor/matting/jobs/?uids=a,b         ⇐ وضعیتِ کارها
    GET  stores/<id>/photo-editor/matting/jobs/<uid>/cutout.png  ⇐ تصویرِ بریده (فقط مالکِ فروشگاه)
    GET  stores/<id>/photo-editor/matting/site/<asset>/          ⇐ نتیجهٔ RVM ِ سایت
    POST stores/<id>/photo-editor/matting/apply/                 {asset, model, uid?} ⇐ عکسِ تازه در کتابخانه
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: MattingStatusView، MattingRunView، MattingJobsView، MattingCutoutView، MattingSiteResultView،
# MattingApplyView، PsdImportView
# وابسته به: compute.models، photoedit.matting_nodes، photoedit.models، photoedit.psd_import، photoedit.psd_read،
# photoedit.services، photoedit.views و 2 مورد دیگر
# توسط: photoedit.urls
from __future__ import annotations

from django.http import FileResponse, Http404
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.stores import access

from . import matting_nodes as mn
from . import services
from .models import PhotoAsset
from .views import _asset, _err, _not_found


def _jobs(store, uids):
    """کارهای ComputeJob ِ حذفِ پس‌زمینهٔ این فروشگاه را با شناسه‌های uid برمی‌گرداند.
    ورودی: store، uids؛ خروجی: نتیجهٔ list.
    """
    from apps.compute.models import ComputeJob

    return list(ComputeJob.objects.filter(uid__in=uids, store=store, kind=mn.JOB_KIND).select_related("node"))


class MattingStatusView(APIView):
    """نمای API «وضعیتِ جداسازی پس‌زمینه»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/matting/؛ متدها: GET؛ دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/photo-editor/matting/.
        خروجی: Response.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        return Response(mn.status(store))


class MattingRunView(APIView):
    """نمای API «اجرای جداسازی پس‌زمینه»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/matting/run/؛ متدها: POST؛ دسترسی:
    IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/photo-editor/matting/run/.
        خروجی: نتیجهٔ _not_found | نتیجهٔ _err | Response.
        فراخوانی‌ها: access.get_store، _asset، Response، _not_found، _err، mn.request.
        """
        store = access.get_store(request.user, store_id, access.CONTENT)
        asset = _asset(store, request.data.get("asset"))
        if asset is None:
            return _not_found()
        models = request.data.get("models")
        if models is None and request.data.get("model"):
            models = [request.data.get("model")]
        if not isinstance(models, list) or not models or len(models) > 4:
            return _err("دست‌کم یک مدل را انتخاب کنید.")
        return Response(mn.request(store, request.user, asset, [str(m) for m in models]), status=status.HTTP_201_CREATED)


class MattingJobsView(APIView):
    """نمای API «کار‌های جداسازی پس‌زمینه»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/matting/jobs/؛ متدها: GET؛ دسترسی:
    IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/photo-editor/matting/jobs/.
        خروجی: Response.
        فراخوانی‌ها: access.get_store، Response، _jobs، mn.status، mn.job_state.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        uids = [u for u in str(request.query_params.get("uids") or "").split(",") if u.strip()][:8]
        try:
            rows = _jobs(store, uids)
        except Exception:  # noqa: BLE001 — uid نامعتبر
            rows = []
        return Response({"jobs": [{"uid": str(j.uid)} | mn.job_state(j) for j in rows], "node_online": mn.status(store)["node_online"]})


class MattingCutoutView(APIView):
    """نمای API «برش‌خوردهٔ جداسازی پس‌زمینه»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/matting/jobs/<uuid:uid>/cutout.png؛ متدها: GET؛
    دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id, uid):
        """پاسخ به درخواستِ GET —
        /api/v1/stores/<int:store_id>/photo-editor/matting/jobs/<uuid:uid>/cutout.png.
        خروجی: مقدارِ resp.
        خطا: Http404؛ فراخوانی‌ها: access.get_store، FileResponse، _jobs، mn.result_file،
        Http404.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        try:
            jobs = _jobs(store, [str(uid)])
        except Exception:  # noqa: BLE001
            jobs = []
        p = mn.result_file(jobs[0]) if jobs else None
        if p is None:
            raise Http404()
        resp = FileResponse(open(p, "rb"), content_type="image/png")
        resp["Cache-Control"] = "private, max-age=3600"
        return resp


class MattingSiteResultView(APIView):
    """نمای API «نتیجهٔ سایتِ جداسازی پس‌زمینه»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/matting/site/<int:asset_id>/؛ متدها: GET؛ دسترسی:
    IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id, asset_id):
        """پاسخ به درخواستِ GET —
        /api/v1/stores/<int:store_id>/photo-editor/matting/site/<int:asset_id>/.
        خروجی: مقدارِ resp.
        خطا: Http404؛ فراخوانی‌ها: access.get_store، _asset، FileResponse، mn._site_path،
        Http404.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        asset = _asset(store, asset_id)
        p = mn._site_path(asset) if asset else None
        if p is None or not p.is_file():
            raise Http404()
        resp = FileResponse(open(p, "rb"), content_type="image/png")
        resp["Cache-Control"] = "private, no-cache"
        return resp


class MattingApplyView(APIView):
    """نتیجهٔ یک مدل را به‌عنوانِ عکسِ تازه (پس‌زمینهٔ شفاف) در کتابخانه می‌گذارد."""
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/photo-editor/matting/apply/.
        خروجی: نتیجهٔ _not_found | نتیجهٔ _err | Response.
        فراخوانی‌ها: access.get_store، _asset، Response، _not_found، mn._site_path، _err.
        """
        store = access.get_store(request.user, store_id, access.CONTENT)
        asset = _asset(store, request.data.get("asset"))
        if asset is None:
            return _not_found()
        model = str(request.data.get("model") or "")
        if model == "rvm":
            path = mn._site_path(asset)
        else:
            jobs = _jobs(store, [str(request.data.get("uid") or "")]) if request.data.get("uid") else []
            path = mn.result_file(jobs[0]) if jobs else None
        if path is None or not path.is_file():
            return _err("این نتیجه هنوز آماده نیست.")
        try:
            new: PhotoAsset = mn.import_result(store, request.user, asset, path, model or "؟")
        except services.PhotoError as exc:
            return _err(str(exc))
        return Response({"asset": services.asset_dict(new)}, status=status.HTTP_201_CREATED)


class PsdImportView(APIView):
    """POST stores/<id>/photo-editor/psd/import/ (multipart: file) ⇐ {asset, project, layers, notes} — «بازکردنِ فایلِ لایه‌دار (PSD)» (دورِ ۸)."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, store_id):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/photo-editor/psd/import/.
        خروجی: نتیجهٔ _err | Response.
        فراخوانی‌ها: access.get_store، Response، _err، psd_import.import_psd،
        services.asset_dict.
        """
        from . import psd_import
        from .psd_read import PsdReadError

        store = access.get_store(request.user, store_id, access.CONTENT)
        f = request.FILES.get("file")
        if f is None:
            return _err("فایلِ PSD را بفرستید (فیلدِ file).")
        if f.size > 150 * 1024 * 1024:
            return _err("فایلِ PSD بیشتر از ۱۵۰ مگابایت است.")
        try:
            out = psd_import.import_psd(store, request.user, f.read(), (f.name or "").rsplit(".", 1)[0])
        except PsdReadError as exc:
            return _err(str(exc))
        except services.PhotoError as exc:
            return _err(str(exc))
        proj = out["project"]
        return Response({"asset": services.asset_dict(out["asset"]), "project": proj.pk if proj else None, "layers": out["layers"], "notes": out["notes"]},
                        status=status.HTTP_201_CREATED)
