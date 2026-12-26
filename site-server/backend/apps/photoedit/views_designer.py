"""API ِ «طراحِ خودکار» (نیمه‌خودکار با دستور) — کنارِ API ِ ادیتورِ عکس.

    GET    stores/<id>/photo-editor/designer/                    الگوها، قاب‌ها، حال‌وهواها، کاتالوگِ ابزارها، وضعیتِ هوش مصنوعی
    POST   stores/<id>/photo-editor/designer/analyze/            {asset} ⇐ تحلیلِ قطعی (پالت، سوژه، جاهای آرام) — فوری
    GET    stores/<id>/photo-editor/designer/designs/?asset=ID   طراحی‌های اخیرِ این عکس
    POST   stores/<id>/photo-editor/designer/designs/            {asset, prompt?, recipe?, format?, mood?, quality?, copy?, variants?, use_ai?} ⇐ 201 {design}
    GET|DELETE  stores/<id>/photo-editor/designer/designs/<pk>/  وضعیت و پیشنهادها / حذف
    POST   stores/<id>/photo-editor/designer/designs/<pk>/rerender/   {variant, plan} ⇐ ساختِ دوبارهٔ یک پیشنهاد با مرحله‌های ویرایش‌شده (بی هوش مصنوعی)
    POST   stores/<id>/photo-editor/designer/designs/<pk>/apply/      {variant} ⇐ پروژهٔ قابل‌ویرایش + نسخهٔ ساخته‌شده
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: DesignerInfoView، DesignerAnalyzeView، DesignListView، DesignView، DesignRerenderView، DesignApplyView،
# SettingsView، BatchListView، ai_status و 2 مورد دیگر
# وابسته به: photoedit.batch، photoedit.brand، photoedit.designer، photoedit.designer.analyze،
# photoedit.designer.colorx، photoedit.designer.engine، photoedit.designer.grid و 11 مورد دیگر
# توسط: photoedit.urls
# آزمون‌ها: photoedit.tests_designer
from __future__ import annotations

import logging
import shutil
from datetime import timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.stores import access

from django.http import HttpResponse

from . import batch as batch_mod, brand as brand_mod, fontreg, services, smart
from .designer import analyze, colorx, engine, grid, recipes, render, toolspec
from .models import PhotoAsset, PhotoDesign, PhotoDesignBatch
from .tasks import run_batch_task, run_design_task, start_edit_task
from .views import _dispatch, _err, _not_found

logger = logging.getLogger(__name__)

STALE_QUEUED = timedelta(seconds=90)
STALE_RUNNING = timedelta(minutes=25)


def ai_status(store) -> dict:
    """«هوش مصنوعی از کجا صدا زده می‌شود» (راست و کوتاه؛ برای نوارِ بالای پنل). جواب‌دادنش را فقط خودِ اجرا نشان می‌دهد."""
    try:
        dec = smart.decide_path(store)
    except Exception:  # noqa: BLE001
        dec = {"path": "site", "first": "local", "node_online": False, "reason": ""}
    return {"path": dec["path"], "first": dec["first"], "node_online": bool(dec["node_online"]), "reason": dec.get("reason", "")}


def _nudge(d: PhotoDesign) -> None:
    """طراحیِ خودکار را برای پردازش سریع هل می‌دهد (تسک در صف)؛ خطا ⇒ نادیده.
    ورودی: d: PhotoDesign.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: d.save، _dispatch، logger.exception.
    """
    try:
        now = timezone.now()
        if d.state == PhotoDesign.State.QUEUED and d.updated_at < now - STALE_QUEUED:
            d.save(update_fields=["updated_at"])
            _dispatch(run_design_task, d.pk)
        elif d.state == PhotoDesign.State.RUNNING and d.updated_at < now - STALE_RUNNING:
            d.state = PhotoDesign.State.FAILED
            d.error = "طراحی نیمه‌کاره ماند (قطعِ سرور). دوباره امتحان کنید."
            d.message = "ناموفق"
            d.save(update_fields=["state", "error", "message", "updated_at"])
    except Exception:  # noqa: BLE001
        logger.exception("photoedit.designer: nudge of design %s failed", d.pk)


class DesignerInfoView(APIView):
    """نمای API «اطلاعاتِ طراح»؛ مسیر: /api/v1/stores/<int:store_id>/photo-editor/designer/؛ متدها:
    GET؛ دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/photo-editor/designer/.
        خروجی: Response.
        فراخوانی‌ها: access.get_store، Response، recipes.ui_list، toolspec.ui_catalog،
        services.fonts_list، ai_status.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        return Response({
            "recipes": recipes.ui_list(),
            "formats": [{"key": k, "title": grid.FORMAT_FA[k]} for k in grid.FORMAT_KEYS],
            "moods": [{"key": k, "title": colorx.MOOD_FA[k]} for k in colorx.MOODS],
            "quality": [{"key": "fast", "title": "سریع", "help": "بدونِ نقدِ هوش مصنوعی"}, {"key": "normal", "title": "معمولی", "help": "یک دورِ نقد و اصلاح"},
                        {"key": "best", "title": "دقیق", "help": "تا دو دورِ نقد و اصلاح (کندتر)"}],
            "tools": toolspec.ui_catalog(),
            "slots": [{"key": k, "title": grid.SLOT_FA.get(k, k)} for k in [*toolspec.SLOTS, "free"]],      # «free» فقط در ابزارهایی که خودشان این گزینه را دارند دیده می‌شود
            "fonts": services.fonts_list(),
            "ai": ai_status(store),
            "has_logo": services._store_logo(store) is not None,
            "limits": {"variants": 3, "prompt": 600, "batch": batch_mod.MAX_PHOTOS, "batch_ai": batch_mod.MAX_PHOTOS_AI},
            "settings": brand_mod.public(store),
        })


class DesignerAnalyzeView(APIView):
    """نمای API «تحلیلِ طراح»؛ مسیر: /api/v1/stores/<int:store_id>/photo-editor/designer/analyze/؛
    متدها: POST؛ دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/photo-editor/designer/analyze/.
        خروجی: نتیجهٔ _not_found | نتیجهٔ _err | Response.
        مدل‌ها: PhotoAsset؛ فراخوانی‌ها: access.get_store، analyze.public، analyze.describe_fa،
        Response، _not_found، analyze.analyze.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        a = PhotoAsset.objects.filter(pk=request.data.get("asset") or 0, store=store).select_related("store").first()
        if a is None:
            return _not_found()
        try:
            an = analyze.analyze(render.source_image(a), fmt="orig", facts=a.facts, findings=a.findings)
        except services.PhotoError as exc:
            return _err(str(exc))
        pub = analyze.public(an)
        pub["description"] = analyze.describe_fa(an)
        pub["suggested_recipe"] = recipes.infer_recipe(request.data.get("prompt") or "") or ("product_ad" if pub["background"]["plain"] else "caption")
        return Response({"analysis": pub})


class DesignListView(APIView):
    """نمای API «طراحی (فهرست)»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/designer/designs/؛ متدها: GET، POST؛ دسترسی:
    IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/photo-editor/designer/designs/.
        خروجی: Response.
        مدل‌ها: PhotoDesign؛ فراخوانی‌ها: access.get_store، Response، _nudge،
        engine.design_dict.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        qs = PhotoDesign.objects.filter(store=store, batch__isnull=True).select_related("asset")
        aid = request.query_params.get("asset")
        if aid and str(aid).isdigit():
            qs = qs.filter(asset_id=int(aid))
        out = []
        for d in qs[:12]:
            _nudge(d)
            out.append(engine.design_dict(d, full=False))
        return Response({"designs": out})

    def post(self, request, store_id):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/photo-editor/designer/designs/.
        خروجی: نتیجهٔ _not_found | نتیجهٔ _err | Response.
        مدل‌ها: PhotoAsset؛ فراخوانی‌ها: access.get_store، _dispatch، d.refresh_from_db،
        Response، _not_found، engine.create.
        """
        store = access.get_store(request.user, store_id, access.CONTENT)
        a = PhotoAsset.objects.filter(pk=request.data.get("asset") or 0, store=store).select_related("store").first()
        if a is None:
            return _not_found()
        try:
            d = engine.create(store, request.user, a, request.data if hasattr(request.data, "get") else {})
        except engine.DesignError as exc:
            return _err(str(exc))
        _dispatch(run_design_task, d.pk)
        d.refresh_from_db()
        return Response({"design": engine.design_dict(d)}, status=status.HTTP_201_CREATED)


class DesignView(APIView):
    """نمای API «طراحی»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/؛ متدها: GET، DELETE؛
    دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def _get(self, request, store_id, pk, write=False):
        """طراحیِ خودکارِ pk را فقط در همین فروشگاه برمی‌دارد (با دسترسیِ «محتوا»).
        ورودی: request، store_id، pk، write = False؛ خروجی: نتیجهٔ first.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=write)
        return PhotoDesign.objects.filter(pk=pk, store=store).select_related("asset", "asset__store", "store").first()

    def get(self, request, store_id, pk):
        """پاسخ به درخواستِ GET —
        /api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/.
        خروجی: نتیجهٔ _not_found | Response.
        فراخوانی‌ها: self._get، _nudge، d.refresh_from_db، Response، _not_found،
        engine.design_dict.
        """
        d = self._get(request, store_id, pk)
        if d is None:
            return _not_found()
        _nudge(d)
        d.refresh_from_db()
        return Response({"design": engine.design_dict(d)})

    def delete(self, request, store_id, pk):
        """پاسخ به درخواستِ DELETE —
        /api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/.
        خروجی: نتیجهٔ _not_found | Response.
        اثر: نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: self._get، shutil.rmtree، d.delete، Response،
        _not_found، services.abs_path.
        """
        d = self._get(request, store_id, pk, write=True)
        if d is None:
            return _not_found()
        shutil.rmtree(services.abs_path(d.dir_rel), ignore_errors=True)
        d.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DesignRerenderView(APIView):
    """نمای API «رندر دوبارهٔ طراحی»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/rerender/؛ متدها: POST؛
    دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk):
        """پاسخ به درخواستِ POST —
        /api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/rerender/.
        خروجی: نتیجهٔ _not_found | نتیجهٔ _err | Response.
        مدل‌ها: PhotoDesign؛ فراخوانی‌ها: access.get_store، Response، _not_found، _err،
        engine.rerender، engine.variant_dict.
        """
        store = access.get_store(request.user, store_id, access.CONTENT)
        d = PhotoDesign.objects.filter(pk=pk, store=store).select_related("asset", "asset__store", "store").first()
        if d is None:
            return _not_found()
        if d.state != PhotoDesign.State.READY:
            return _err("طراحی هنوز آماده نیست.")
        try:
            idx = int(request.data.get("variant"))
        except (TypeError, ValueError):
            return _err("شمارهٔ پیشنهاد را بدهید.")
        try:
            nv = engine.rerender(d, idx, request.data.get("plan"), request.user)
        except (engine.DesignError, toolspec.PlanError) as exc:
            return _err(str(exc))
        except services.PhotoError as exc:
            return _err(str(exc))
        return Response({"variant": engine.variant_dict(nv)})


class DesignApplyView(APIView):
    """نمای API «اعمالِ طراحی»؛ مسیر:
    /api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/apply/؛ متدها: POST؛
    دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk):
        """پاسخ به درخواستِ POST —
        /api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/apply/.
        خروجی: نتیجهٔ _not_found | نتیجهٔ _err | Response.
        مدل‌ها: PhotoDesign؛ فراخوانی‌ها: access.get_store، _dispatch، edit.refresh_from_db،
        Response، _not_found، engine.apply.
        """
        store = access.get_store(request.user, store_id, access.CONTENT)
        d = PhotoDesign.objects.filter(pk=pk, store=store).select_related("asset", "asset__store", "store").first()
        if d is None:
            return _not_found()
        try:
            idx = int(request.data.get("variant"))
        except (TypeError, ValueError):
            return _err("شمارهٔ پیشنهاد را بدهید.")
        try:
            project, edit = engine.apply(d, idx, request.user)
        except (engine.DesignError, services.PhotoError) as exc:
            return _err(str(exc))
        _dispatch(start_edit_task, edit.pk)
        edit.refresh_from_db()
        return Response({"project": project.pk, "edit": services.edit_dict(edit), "design": engine.design_dict(d, full=False)},
                        status=status.HTTP_201_CREATED)


# ───────────────────────────── تنظیماتِ فروشگاه (پیش‌فرضِ هوش مصنوعی + سبکِ برند) — نوبت ۴

class SettingsView(APIView):
    """GET|PUT stores/<id>/photo-editor/settings/ — {ai_assist?, brand?} ⇐ {ai_assist, brand, brand_set, ai_cost, positions}."""
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/photo-editor/settings/.
        خروجی: Response.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        return Response(brand_mod.public(store))

    def put(self, request, store_id):
        """پاسخ به درخواستِ PUT — /api/v1/stores/<int:store_id>/photo-editor/settings/.
        خروجی: نتیجهٔ _err | Response.
        اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: access.get_store، Response، _err، brand_mod.save.
        """
        store = access.get_store(request.user, store_id, access.CONTENT)
        data = request.data if hasattr(request.data, "get") else {}
        if "ai_assist" in data and not isinstance(data.get("ai_assist"), bool):
            return _err("«کمکِ هوش مصنوعی» باید روشن یا خاموش باشد.")
        if "smart_offline" in data and data.get("smart_offline") not in brand_mod.SMART_OFFLINE_CHOICES:
            return _err("انتخابِ «وقتی سرورِ پردازش خاموش است» باید ask، site یا queue باشد.")
        if "matting_model" in data and data.get("matting_model") not in brand_mod.MATTING_MODELS:
            return _err("مدلِ حذفِ پس‌زمینه ناشناخته است.")
        return Response(brand_mod.save(store, data))


# ───────────────────────────── طراحیِ گروهی — نوبت ۴

def _batch(request, store_id, pk, write=False):
    """دستهٔ طراحیِ pk را فقط در همین فروشگاه برمی‌دارد (با دسترسیِ «محتوا»).
    ورودی: request، store_id، pk، write = False؛ خروجی: نتیجهٔ first.
    """
    store = access.get_store(request.user, store_id, access.CONTENT, write=write)
    return PhotoDesignBatch.objects.filter(pk=pk, store=store).select_related("store").first()


class BatchListView(APIView):
    """GET (۱۰ گروهِ اخیر) | POST {assets:[…], prompt?, recipe?, format?, mood?, copy?, use_ai?, use_brand?, brand?, title?} ⇐ 201."""
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/photo-editor/designer/batches/.
        خروجی: Response.
        مدل‌ها: PhotoDesignBatch؛ فراخوانی‌ها: access.get_store، Response.
        """
        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        rows = PhotoDesignBatch.objects.filter(store=store)[:10]
        return Response({"batches": [{"id": b.pk, "title": b.title, "state": b.state, "progress": b.progress, "done": b.done, "total": len(b.assets),
                                      "message": b.message, "created": b.created_at.isoformat()} for b in rows]})

    def post(self, request, store_id):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/photo-editor/designer/batches/.
        خروجی: نتیجهٔ _err | Response.
        فراخوانی‌ها: access.get_store، _dispatch، b.refresh_from_db، Response، batch_mod.create،
        _err.
        """
        store = access.get_store(request.user, store_id, access.CONTENT)
        try:
            b = batch_mod.create(store, request.user, request.data if hasattr(request.data, "get") else {})
        except (batch_mod.BatchError, engine.DesignError) as exc:
            return _err(str(exc))
        _dispatch(run_batch_task, b.pk)
        b.refresh_from_db()
        return Response({"batch": batch_mod.public(b)}, status=status.HTTP_201_CREATED)


class BatchView(APIView):
    """GET وضعیت + همهٔ عکس‌ها | POST {action:"cancel"} | DELETE (طراحی‌ها و فایل‌ها هم پاک می‌شوند)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id, pk):
        """پاسخ به درخواستِ GET —
        /api/v1/stores/<int:store_id>/photo-editor/designer/batches/<int:pk>/.
        خروجی: نتیجهٔ _not_found | Response.
        اثر: نوشتن در دیتابیس؛ مدل‌ها: PhotoDesignBatch؛ فراخوانی‌ها: _batch، b.refresh_from_db،
        Response، _not_found، _dispatch، batch_mod.public.
        """
        b = _batch(request, store_id, pk)
        if b is None:
            return _not_found()
        # کارِ مانده در صف (Celery نبود/ری‌استارت شد) ⇒ دوباره بفرست
        if b.state == PhotoDesignBatch.State.QUEUED and b.updated_at < timezone.now() - STALE_QUEUED:
            PhotoDesignBatch.objects.filter(pk=b.pk).update(updated_at=timezone.now())
            _dispatch(run_batch_task, b.pk)
        elif b.state == PhotoDesignBatch.State.RUNNING and b.updated_at < timezone.now() - STALE_RUNNING:
            PhotoDesignBatch.objects.filter(pk=b.pk).update(state=PhotoDesignBatch.State.FAILED, message="نیمه‌کاره ماند (قطعِ سرور)", updated_at=timezone.now())
        b.refresh_from_db()
        return Response({"batch": batch_mod.public(b)})

    def post(self, request, store_id, pk):
        """پاسخ به درخواستِ POST —
        /api/v1/stores/<int:store_id>/photo-editor/designer/batches/<int:pk>/.
        خروجی: نتیجهٔ _not_found | Response | نتیجهٔ _err.
        فراخوانی‌ها: _batch، _err، _not_found، batch_mod.cancel، b.refresh_from_db، Response.
        """
        b = _batch(request, store_id, pk, write=True)
        if b is None:
            return _not_found()
        if request.data.get("action") == "cancel":
            batch_mod.cancel(b)
            b.refresh_from_db()
            return Response({"batch": batch_mod.public(b)})
        return _err("کارِ ناشناخته.")

    def delete(self, request, store_id, pk):
        """پاسخ به درخواستِ DELETE —
        /api/v1/stores/<int:store_id>/photo-editor/designer/batches/<int:pk>/.
        خروجی: نتیجهٔ _not_found | Response.
        اثر: نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: _batch، b.delete، Response، _not_found،
        shutil.rmtree، services.abs_path.
        """
        b = _batch(request, store_id, pk, write=True)
        if b is None:
            return _not_found()
        for d in b.designs.all():
            shutil.rmtree(services.abs_path(d.dir_rel), ignore_errors=True)
        b.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class BatchZipView(APIView):
    """GET ?assets=1,2 (اختیاری: فقط همین عکس‌ها) ⇐ zip ِ خروجیِ نهایی."""
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id, pk):
        """پاسخ به درخواستِ GET —
        /api/v1/stores/<int:store_id>/photo-editor/batches/<str:batch>/zip/.
        خروجی: نتیجهٔ _not_found | نتیجهٔ _err | مقدارِ resp.
        فراخوانی‌ها: _batch، HttpResponse، _not_found، _err، batch_mod.zip_bytes.
        """
        b = _batch(request, store_id, pk)
        if b is None:
            return _not_found()
        if b.active:
            return _err("طراحیِ گروهی هنوز تمام نشده.")
        only = None
        raw = request.query_params.get("assets")
        if raw:
            only = [int(x) for x in raw.split(",") if x.strip().isdigit()]
        try:
            data, n = batch_mod.zip_bytes(b, only)
        except services.PhotoError as exc:
            return _err(str(exc))
        if not n:
            return _err("طراحیِ آماده‌ای برای خروجی نیست.")
        resp = HttpResponse(data, content_type="application/zip")
        resp["Content-Disposition"] = f'attachment; filename="batch-{b.pk}.zip"'
        resp["Cache-Control"] = "no-store"
        return resp
