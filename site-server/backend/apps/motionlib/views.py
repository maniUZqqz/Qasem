"""API ِ «کتابخانهٔ حرکت و مدل» (همه زیرِ ``/api/v1/``).

خواندنِ کتابخانه (کاربرِ واردشده یا کلیدِ API با X-Api-Key — برای InstAI و سیستمِ خودِ فروشگاه):
  GET motionlib/                          نمای کلی (شمارها، دسته‌ها، سقف‌ها، مجوزها، وضعیتِ سرورِ پردازش)
  GET motionlib/clips/  ·  <slug>/        جست‌وجو و جزئیات (q، category، tag، loop، kind، source، licence، min_dur، max_dur، scope، sort)
  GET motionlib/clips/<slug>/data/        خودِ کلیپ (NM-Clip: چرخشِ ۲۲ استخوان) برای پخش
  GET motionlib/clips/<slug>/pose2d/      ژستِ دوبعدیِ عروسک (شخصیتِ برند/ماسکوت/InstAI) ?yaw=0&fps=12
  GET motionlib/clips/<slug>/bvh/         همان کلیپ به‌صورتِ BVH
  GET motionlib/models/  ·  <slug>/  ·  <slug>/glb/
  POST motionlib/compose/                 چند کلیپ + هم‌آمیزی + لایه‌های زنده‌ساز ⇒ یک کلیپ (ذخیره نمی‌شود)
  POST motionlib/visemes/                 نشانه‌های لب ⇒ منحنیِ وزنِ دهان
  GET motionlib/sources/ · howto/ · builder/
  GET motionlib/files/<نوع>/<slug>/<نام>  بندانگشتی/پیش‌نمایش (عمومی؛ برای <img src>)
نوشتن (فقط اعضای فروشگاه با دسترسیِ «محتوا»): زیرِ stores/<id>/motionlib/ — کلیپ‌ها، مدل‌ها، سازنده، نوارهای زمانی، .blend، خروجی، کارها.
  PATCH stores/<id>/motionlib/models/<slug>/  {name_fa، visibility، build_params، is_brand} — is_brand = «شخصیتِ برندِ فروشگاه» (یکی در هر فروشگاه)
خطا همیشه {"error": {"code", "message"}} با پیامِ فارسی.
"""
from __future__ import annotations

import gzip
import mimetypes
import os

from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from apps.stores import access

from . import builder, catalog, core, exporters, ingest, nodejobs, sources, storage, up3d_bridge
from .models import CATEGORIES, AssetJob, CharacterModel, MotionClip, MotionTimeline


def _err(message: str, code: str = "motionlib", http=status.HTTP_400_BAD_REQUEST):
    """پاسخِ خطای هم‌شکل: {"error": {code, message}}."""
    return Response({"error": {"code": code, "message": message}}, status=http)


class LibraryView(APIView):
    """پایهٔ نماهای خواندنیِ کتابخانه: کاربرِ واردشده یا کلیدِ API (دامنهٔ motionlib یا بدونِ محدودیت)."""
    permission_classes = [IsAuthenticated]

    def get_authenticators(self):
        """احرازگرها: کلیدِ API (X-Api-Key) + احرازگرهای پیش‌فرضِ پنل (JWT)."""
        from apps.api_platform.auth import APIKeyAuthentication
        return [APIKeyAuthentication()] + [c() for c in api_settings.DEFAULT_AUTHENTICATION_CLASSES]

    def initial(self, request, *args, **kwargs):
        """کلیدِ APIای که دامنهٔ motionlib ندارد رد می‌شود."""
        super().initial(request, *args, **kwargs)
        key = getattr(request.user, "api_key", None)
        if key is not None and getattr(key, "scopes", None) and "motionlib" not in key.scopes:
            raise PermissionDenied("این کلیدِ API دامنهٔ «motionlib» را ندارد.")


def _page(request, qs, ser, default=60):
    """صفحه‌بندی ساده: limit/offset ⇒ (فهرست، شمارِ کل)."""
    try:
        limit = max(1, min(200, int(request.query_params.get("limit", default))))
        offset = max(0, int(request.query_params.get("offset", 0)))
    except ValueError:
        limit, offset = default, 0
    total = qs.count()
    return [ser(x) for x in qs[offset:offset + limit]], total


def _node_status() -> dict:
    """وضعیتِ سرورِ پردازش برای کارهای motionlib (آنلاین بودن و پشتیبانیِ عامل)."""
    try:
        from apps.compute import services as SV
        nodes = SV.online_nodes()
        ok = [n for n in nodes if "motionlib.export" in ((n.capabilities or {}).get("kinds") or [])]
        text = "آماده" if ok else ("آنلاین ولی بدونِ ماژولِ کتابخانهٔ حرکت" if nodes else "خاموش — کارها در صف می‌مانند")
        return {"online": len(nodes), "ready": len(ok), "text": text}
    except Exception:  # noqa: BLE001
        return {"online": 0, "ready": 0, "text": "نامعلوم"}


class OverviewView(LibraryView):
    """GET motionlib/ — نمای کلی."""

    def get(self, request):
        """شمارها، دسته‌ها، سقف‌ها و منبع‌ها."""
        u = request.user
        return Response({
            "clips": MotionClip.objects.filter(catalog.visible_q(u), status="ready").count(),
            "library_clips": MotionClip.objects.filter(visibility="global", status="ready").count(),
            "models": CharacterModel.objects.filter(catalog.visible_q(u), status="ready").count(),
            "categories": catalog.category_counts(u), "limits": ingest.LIMITS, "node": _node_status(), "formats": exporters.FORMATS,
            "skeleton": {"name": core.skeleton.NAME, "bones": core.skeleton.BONES}, "upload_notice": sources.USER_UPLOAD_NOTICE,
            "core_version": core.VERSION,
        })


class ClipsView(LibraryView):
    """GET motionlib/clips/ — جست‌وجو."""

    def get(self, request):
        """فهرستِ کلیپ‌های قابلِ‌دیدن."""
        qs = catalog.search_clips(request.user, request.query_params, request.query_params.get("store"))
        rows, total = _page(request, qs, lambda c: catalog.clip_json(c, request.user))
        return Response({"count": total, "results": rows})


def _clip_or_404(request, slug) -> MotionClip:
    """کلیپِ قابلِ‌دیدن با شناسه یا 404."""
    c = MotionClip.objects.filter(catalog.visible_q(request.user), slug=slug).first()
    if c is None:
        raise Http404("حرکت پیدا نشد.")
    return c


def _clip_blob(c: MotionClip) -> bytes:
    """فایلِ فشردهٔ کلیپ یا 404."""
    blob = storage.read_bytes(c.file) if c.file else None
    if not blob:
        raise Http404("فایلِ حرکت پیدا نشد.")
    return blob


class ClipView(LibraryView):
    """GET motionlib/clips/<slug>/ — جزئیات."""

    def get(self, request, slug):
        """جزئیاتِ یک کلیپ."""
        return Response(catalog.clip_json(_clip_or_404(request, slug), request.user, detail=True))


class ClipDataView(LibraryView):
    """GET motionlib/clips/<slug>/data/ — NM-Clip (JSON) برای پخش."""

    def get(self, request, slug):
        """دادهٔ کلیپ (JSON)."""
        blob = _clip_blob(_clip_or_404(request, slug))
        raw = gzip.decompress(blob) if blob[:2] == b"\x1f\x8b" else blob
        resp = HttpResponse(raw, content_type="application/json")
        resp["Cache-Control"] = "private, max-age=3600"
        return resp


class ClipPose2dView(LibraryView):
    """GET motionlib/clips/<slug>/pose2d/ — ژستِ دوبعدیِ عروسک."""

    def get(self, request, slug):
        """پارامترها: yaw (درجه، ۰ = نیم‌رخ)، fps (۲–۳۰)، px (پیکسل بر متر)."""
        c = _clip_or_404(request, slug)
        blob = _clip_blob(c)
        try:
            yaw = float(request.query_params.get("yaw", 0))
            fps = min(30.0, max(2.0, float(request.query_params.get("fps", 12))))
            px = float(request.query_params.get("px", core.pose2d.PX_PER_METER))
        except ValueError:
            return _err("پارامتر نامعتبر است.")
        rot, root, in_fps, _ = core.packfmt.from_bytes_gz(blob)
        seq = core.pose2d.sequence_poses(rot, root, in_fps, fps, yaw=yaw, px=px)
        return Response({
            "slug": c.slug, "fps": fps, "duration": c.duration, "loopable": c.loopable, "parts": list(core.pose2d.PART_NAMES), "px_per_meter": px,
            "root_speed_px": round(float((c.root_motion or {}).get("speed") or 0.0) * px, 1), "in_place": bool((c.root_motion or {}).get("in_place", True)),
            "convention": "زاویه‌ها درجهٔ ساعت‌گردِ صفحه؛ شخصیت رو به راست؛ آویزان = ۰؛ منفی = به جلو. arm/head نسبت به body، forearm نسبت به arm، shin نسبت به leg.",
            "licence": c.licence, "attribution": c.attribution, "keyframes": seq})


class ClipBvhView(LibraryView):
    """GET motionlib/clips/<slug>/bvh/ — خروجیِ BVH."""

    def get(self, request, slug):
        """کلیپ به BVH با اسکلتِ NM-H22 (نامِ استخوان‌ها = VRM)."""
        c = _clip_or_404(request, slug)
        rot, root, fps, _ = core.packfmt.from_bytes_gz(_clip_blob(c))
        resp = HttpResponse(core.bvh.write_nmh22(None, rot, root, fps), content_type="text/plain; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="%s.bvh"' % c.slug
        return resp


def _model_or_404(request, slug) -> CharacterModel:
    """مدلِ قابلِ‌دیدن یا 404."""
    m = CharacterModel.objects.filter(catalog.visible_q(request.user), slug=slug).first()
    if m is None:
        raise Http404("مدل پیدا نشد.")
    return m


class ModelsView(LibraryView):
    """GET motionlib/models/ — فهرستِ مدل‌ها."""

    def get(self, request):
        """مدل‌های قابلِ‌دیدن (و همگام‌سازیِ کارهای در جریان)."""
        nodejobs.sync_pending(10)
        qs = catalog.search_models(request.user, request.query_params, request.query_params.get("store"))
        rows, total = _page(request, qs, lambda m: catalog.model_json(m, request.user), default=100)
        return Response({"count": total, "results": rows})


class ModelView(LibraryView):
    """GET motionlib/models/<slug>/ — جزئیات."""

    def get(self, request, slug):
        """جزئیاتِ مدل (با گزارشِ وارسی و نگاشتِ استخوان‌ها)."""
        nodejobs.sync_pending(10)
        return Response(catalog.model_json(_model_or_404(request, slug), request.user, detail=True))


class ModelGlbView(LibraryView):
    """GET motionlib/models/<slug>/glb/ — فایلِ GLBِ پیش‌نمایش."""

    def get(self, request, slug):
        """GLB را برمی‌گرداند (با احرازِ هویت؛ برای بارگذاریِ three.js با axios)."""
        m = _model_or_404(request, slug)
        p = storage.path(m.glb) if m.glb else None
        if not p or not p.is_file():
            raise Http404("فایلِ مدل پیدا نشد.")
        resp = FileResponse(open(p, "rb"), content_type="model/gltf-binary")
        resp["Cache-Control"] = "private, max-age=3600"
        return resp


class PublicFilesThrottle(AnonRateThrottle):
    """سقفِ درخواستِ بندانگشتی/پیش‌نمایشِ عمومی: هر IP تا ۹۰۰ در دقیقه.

    چرا جدا: صفحهٔ کتابخانه یک‌جا تا ۲۰۰ کارت (هر کدام یک <img>) نشان می‌دهد و سقفِ عمومیِ «anon» (۳۰ در دقیقه)
    بیشترِ بندانگشتی‌ها را با 429 رد می‌کرد. فایل‌ها کوچک و با Cache-Control یک‌روزه‌اند، پس این سقف بارِ سرور را بالا نمی‌برد.
    مقدار با THROTTLE_MOTIONLIB_FILES در .env عوض می‌شود.
    """
    scope = "motionlib_files"
    rate = os.getenv("THROTTLE_MOTIONLIB_FILES", "900/minute")


class PublicFileView(APIView):
    """GET motionlib/files/<نوع>/<slug>/<نام> — بندانگشتی و پیش‌نمایش (عمومی؛ برای <img src>/<video src>)."""
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [PublicFilesThrottle]

    def get(self, request, kind, slug, name):
        """نوع: thumb | preview | mthumb. نشانیِ مالِ خصوصی/فروشگاه با slugِ نادرست‌حدس‌پذیر (۸ هگزِ تصادفی) محافظت می‌شود."""
        rel = None
        if kind in ("thumb", "preview"):
            obj = MotionClip.objects.filter(slug=slug).first()
            rel = (obj.thumb if kind == "thumb" else obj.preview) if obj else None
        elif kind == "mthumb":
            obj = CharacterModel.objects.filter(slug=slug).first()
            rel = obj.thumb if obj else None
        if not rel:
            raise Http404()
        p = storage.path(rel)
        if not p.is_file():
            raise Http404()
        resp = FileResponse(open(p, "rb"), content_type=mimetypes.guess_type(str(p))[0] or "application/octet-stream")
        resp["Cache-Control"] = "public, max-age=86400"
        return resp


class SourcesView(LibraryView):
    """GET motionlib/sources/ — منابع و مجوزها (و آنچه نیامده است)."""

    def get(self, request):
        """منابع، مجوزها و فهرستِ «نیامده: مجوز»."""
        return Response(sources.public_sources())


class HowtoView(LibraryView):
    """GET motionlib/howto/ — راهنمای فارسیِ Blender و رُبلاکس."""

    def get(self, request):
        """راهنما + حدّ‌های رُبلاکس."""
        return Response({"howto": exporters.howto(), "roblox_limits": core.roblox.LIMITS, "formats": exporters.FORMATS})


class BuilderInfoView(LibraryView):
    """GET motionlib/builder/ — اطلاعاتِ سازندهٔ شخصیت و حرکت‌ساز."""

    def get(self, request):
        """بدنه‌ها، پیش‌تنظیم‌ها، رنگ‌های پوست، نقشِ موادِ نام‌دار و پارامترهای ژست."""
        bases = CharacterModel.objects.filter(kind="library", slug__in=builder.BUILDER_BASES, status="ready")
        return Response({
            "bases": [catalog.model_json(m, request.user) for m in bases], "presets": builder.PRESETS, "skin_tones": builder.SKIN_TONES,
            "material_roles": builder.MATERIAL_ROLES, "limits": builder.LIMITS,
            "pose_params": [{"key": k, "default": v} for k, v in core.author.defaults().items()],
            "timeline_limits": {"items": builder.MAX_ITEMS, "seconds": builder.MAX_TOTAL_SECONDS, "keys": builder.MAX_KEYS}})


class ComposeView(LibraryView):
    """POST motionlib/compose/ — نوارِ زمانی (کلیپ‌ها + ژست‌های کلیدی) را با هم‌آمیزی و لایه‌های زنده‌ساز می‌چسباند (ذخیره نمی‌شود)."""

    def post(self, request):
        """بدنه: {items: [{clip، blend، trim، speed، mirror}| {type: keys، …}]، layers، look_at، loop}. خروجی: NM-Clip (JSON)."""
        try:
            rot, root, _d, _used = builder.render_timeline({"items": request.data.get("items"), "layers": request.data.get("layers"),
                                                            "look_at": request.data.get("look_at"), "loop": request.data.get("loop")},
                                                           catalog.visible_q(request.user))
        except builder.TimelineError as e:
            return _err(str(e))
        return Response(core.packfmt.pack_dict(rot, root, 30.0, {"composed": True}))


class VisemesView(LibraryView):
    """POST motionlib/visemes/ — قلابِ لب‌خوانی."""

    def post(self, request):
        """بدنه: {cues: [[شروع، پایان، شکل]…]، fps، frames}. خروجی: {aa، ih، ou، ee، oh: [وزن…]}."""
        cues = request.data.get("cues") or []
        try:
            fps = float(request.data.get("fps", 30))
            n = int(request.data.get("frames") or (max((float(c[1]) for c in cues), default=0.0) * fps + 1))
            cues = [(float(a), float(b), str(s)) for a, b, s in cues]
        except (TypeError, ValueError, IndexError, KeyError):        # نشانهٔ ناقص (مثلاً [["x"]]) ⇒ ۴۰۰ نه ۵۰۰
            return _err("نشانه‌های لب نامعتبر است.")
        if not (1 <= n <= 20000) or not (1 <= fps <= 120):
            return _err("تعدادِ فریم یا نرخ نامعتبر است.")
        out = core.natural.visemes_to_morphs(cues, fps, n)
        return Response({"fps": fps, "frames": n, "morphs": {k: [round(float(x), 3) for x in v] for k, v in out.items()}})


# ───────────────────────── نوشتن (فروشگاه)

class StoreView(APIView):
    """پایهٔ نماهای نوشتنیِ فروشگاه: اعضای فروشگاه با دسترسیِ «محتوا»؛ خواندن برای همهٔ اعضا."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def store(self, request, store_id, write=True):
        """فروشگاه (۴۰۴/۴۰۳ خودکار)."""
        return access.get_store(request.user, int(store_id), access.CONTENT, write=write)


def _job_json(j: AssetJob | None) -> dict | None:
    """ردیفِ API کار."""
    if j is None:
        return None
    return {"id": j.pk, "kind": j.kind, "status": j.status, "message": j.message, "error": j.error, "result": j.result, "model": j.model.slug if j.model else None,
            "clip": j.clip.slug if j.clip else None, "created_at": j.created_at.isoformat(), "finished_at": j.finished_at.isoformat() if j.finished_at else None}


def _can_edit(user, obj, store) -> bool:
    """سازنده یا مدیرِ فروشگاه (تنظیمات) یا کارمند می‌تواند ویرایش کند."""
    return bool(obj.owner_id == user.pk or access.can(user, store, access.SETTINGS, write=True) or user.is_staff)


def _vis_of(request) -> str:
    """دیدپذیریِ درخواست: فقط private یا store (global فقط با ابزارِ مدیریتی)."""
    v = request.data.get("visibility") or "private"
    return v if v in ("private", "store") else "private"


class StoreClipsView(StoreView):
    """GET/POST stores/<id>/motionlib/clips/ — حرکت‌های فروشگاه و بارگذاری."""

    def get(self, request, store_id):
        """فهرستِ حرکت‌های این فروشگاه که کاربر می‌بیند."""
        store = self.store(request, store_id, write=False)
        nodejobs.sync_pending(10)
        qs = MotionClip.objects.filter(catalog.visible_q(request.user, store.pk), store=store).order_by("-id")
        rows, total = _page(request, qs, lambda c: catalog.clip_json(c, request.user, detail=True))
        return Response({"count": total, "results": rows})

    def post(self, request, store_id):
        """بارگذاریِ حرکت: multipart با file، name، category، visibility (private|store)، rest (zero|first)، loop."""
        store = self.store(request, store_id)
        f = request.FILES.get("file")
        if f is None:
            return _err("فایل داده نشد.")
        if request.data.get("visibility") not in (None, "", "private", "store"):
            return _err("دیدپذیری نامعتبر است.")
        try:
            r = ingest.ingest_motion(f.read(), f.name, store=store, user=request.user, name=request.data.get("name", ""),
                                     category=request.data.get("category") or "other", visibility=_vis_of(request), rest=request.data.get("rest") or "zero",
                                     loop=str(request.data.get("loop")) in ("1", "true", "True"))
        except ingest.IngestError as e:
            return _err(str(e), "ingest")
        return Response({"clips": [catalog.clip_json(c, request.user, detail=True) for c in r["clips"]], "job": _job_json(r["job"]), "message": r["message"]},
                        status=status.HTTP_201_CREATED if r["clips"] else status.HTTP_202_ACCEPTED)


class StoreClipView(StoreView):
    """GET/PATCH/DELETE stores/<id>/motionlib/clips/<slug>/."""

    def _get(self, store, slug) -> MotionClip:
        """کلیپِ این فروشگاه."""
        c = MotionClip.objects.filter(store=store, slug=slug).first()
        if c is None:
            raise Http404("حرکت پیدا نشد.")
        return c

    def get(self, request, store_id, slug):
        """جزئیات."""
        store = self.store(request, store_id, write=False)
        c = MotionClip.objects.filter(catalog.visible_q(request.user, store.pk), store=store, slug=slug).first()
        if c is None:
            raise Http404("حرکت پیدا نشد.")
        return Response(catalog.clip_json(c, request.user, detail=True))

    def patch(self, request, store_id, slug):
        """ویرایش: name_fa، category، tags، visibility (private|store)."""
        store = self.store(request, store_id)
        c = self._get(store, slug)
        if not _can_edit(request.user, c, store):
            return _err("فقط سازنده یا مدیرِ فروشگاه می‌تواند ویرایش کند.", "forbidden", 403)
        d = request.data
        if "name_fa" in d:
            c.name_fa = str(d["name_fa"])[:160]
            c.name_en = c.name_en or c.name_fa
        if d.get("category") in dict(CATEGORIES):
            c.category = d["category"]
        if isinstance(d.get("tags"), list):
            c.tags = [str(t)[:30] for t in d["tags"]][:20]
        if d.get("visibility") in ("private", "store"):
            c.visibility = d["visibility"]
        c.save()
        return Response(catalog.clip_json(c, request.user, detail=True))

    def delete(self, request, store_id, slug):
        """حذف."""
        store = self.store(request, store_id)
        c = self._get(store, slug)
        if not _can_edit(request.user, c, store):
            return _err("فقط سازنده یا مدیرِ فروشگاه می‌تواند حذف کند.", "forbidden", 403)
        ingest.delete_clip(c)
        return Response(status=204)


class StoreModelsView(StoreView):
    """GET/POST stores/<id>/motionlib/models/ — مدل‌های فروشگاه و بارگذاری."""

    def get(self, request, store_id):
        """مدل‌های این فروشگاه."""
        store = self.store(request, store_id, write=False)
        nodejobs.sync_pending(10)
        qs = CharacterModel.objects.filter(catalog.visible_q(request.user, store.pk), store=store).order_by("-is_brand", "-id")
        rows, total = _page(request, qs, lambda m: catalog.model_json(m, request.user, detail=True), default=100)
        return Response({"count": total, "results": rows})

    def post(self, request, store_id):
        """بارگذاریِ مدل: multipart با file، name، visibility، autorig."""
        store = self.store(request, store_id)
        f = request.FILES.get("file")
        if f is None:
            return _err("فایل داده نشد.")
        if request.data.get("visibility") not in (None, "", "private", "store"):
            return _err("دیدپذیری نامعتبر است.")
        try:
            r = ingest.ingest_model(f.read(), f.name, store=store, user=request.user, name=request.data.get("name", ""), visibility=_vis_of(request),
                                    autorig=str(request.data.get("autorig", "1")) not in ("0", "false", "False"))
        except ingest.IngestError as e:
            return _err(str(e), "ingest")
        return Response({"model": catalog.model_json(r["model"], request.user, detail=True), "job": _job_json(r["job"]), "message": r["message"]}, status=201)


class StoreModelView(StoreView):
    """GET/PATCH/DELETE stores/<id>/motionlib/models/<slug>/."""

    def _get(self, store, slug) -> CharacterModel:
        """مدلِ این فروشگاه."""
        m = CharacterModel.objects.filter(store=store, slug=slug).first()
        if m is None:
            raise Http404("مدل پیدا نشد.")
        return m

    def get(self, request, store_id, slug):
        """جزئیات."""
        store = self.store(request, store_id, write=False)
        return Response(catalog.model_json(self._get(store, slug), request.user, detail=True))

    def patch(self, request, store_id, slug):
        """ویرایش: name_fa، visibility، build_params (برای ساخته‌شده‌ها)، is_brand («شخصیتِ برندِ فروشگاه»؛ فقط مدلِ آماده با اسکلتِ انسان‌نما؛
        یکی در هر فروشگاه: نشانِ قبلی برداشته می‌شود)."""
        store = self.store(request, store_id)
        m = self._get(store, slug)
        if not _can_edit(request.user, m, store):
            return _err("فقط سازنده یا مدیرِ فروشگاه می‌تواند ویرایش کند.", "forbidden", 403)
        d = request.data
        if "name_fa" in d:
            m.name_fa = str(d["name_fa"])[:160]
        if d.get("visibility") in ("private", "store"):
            m.visibility = d["visibility"]
        if m.kind == "built" and isinstance(d.get("build_params"), dict):
            try:
                slugs = set(CharacterModel.objects.filter(kind="library", slug__in=builder.BUILDER_BASES).values_list("slug", flat=True))
                m.build_params = builder.validate_build(dict(d["build_params"], base=(m.build_params or {}).get("base")), slugs)
                m.height_m = round((m.base.height_m if m.base else m.height_m) * m.build_params["height_scale"], 3)
            except builder.BuildError as e:
                return _err(str(e))
        if "is_brand" in d:
            want = str(d["is_brand"]).lower() in ("1", "true", "yes")
            if want and (m.status != "ready" or m.rig_status != "humanoid_ok"):
                return _err("فقط مدلِ آماده با اسکلتِ انسان‌نما می‌تواند شخصیتِ برند باشد.")
            if want:
                CharacterModel.objects.filter(store=store, is_brand=True).exclude(pk=m.pk).update(is_brand=False)
            m.is_brand = want
        m.save()
        return Response(catalog.model_json(m, request.user, detail=True))

    def delete(self, request, store_id, slug):
        """حذف (فایلِ بدنهٔ مشترکِ مدل‌های ساخته‌شده پاک نمی‌شود)."""
        store = self.store(request, store_id)
        m = self._get(store, slug)
        if not _can_edit(request.user, m, store):
            return _err("فقط سازنده یا مدیرِ فروشگاه می‌تواند حذف کند.", "forbidden", 403)
        if m.kind == "built":
            m.delete()
        else:
            ingest.delete_model(m)
        return Response(status=204)


class StoreBuildCharacterView(StoreView):
    """POST stores/<id>/motionlib/models/build/ — سازندهٔ شخصیت."""

    def post(self, request, store_id):
        """بدنه: {name، params: {base، height_scale، preset، colors}، visibility}."""
        store = self.store(request, store_id)
        try:
            m = builder.create_built_model(store, request.user, str(request.data.get("name") or "")[:100], request.data.get("params") or {},
                                           visibility=_vis_of(request))
        except (builder.BuildError, ingest.IngestError) as e:
            return _err(str(e), "build")
        return Response(catalog.model_json(m, request.user, detail=True), status=201)


def _tl_json(t: MotionTimeline) -> dict:
    """ردیفِ API نوارِ زمانی."""
    return {"id": t.pk, "name": t.name, "doc": t.doc, "visibility": t.visibility, "baked_clip": t.baked_clip.slug if t.baked_clip else None,
            "updated_at": t.updated_at.isoformat()}


class StoreTimelinesView(StoreView):
    """GET/POST stores/<id>/motionlib/timelines/ — نوارهای زمانیِ حرکت‌ساز."""

    def get(self, request, store_id):
        """فهرست: نوارهای «تیم» + نوارهای خصوصیِ خودِ کاربر."""
        store = self.store(request, store_id, write=False)
        qs = MotionTimeline.objects.filter(store=store).filter(Q(visibility="store") | Q(owner_id=request.user.pk))  # owner = سازندهٔ نوارِ خصوصی، نه مالکِ فروشگاه؛ دسترسیِ فروشگاه را self.store() از apps.stores.access سنجیده است
        return Response({"results": [_tl_json(t) for t in qs]})

    def post(self, request, store_id):
        """ساختِ نوارِ زمانی: {name، doc، visibility}."""
        store = self.store(request, store_id)
        try:
            doc = builder.validate_timeline(request.data.get("doc") or {})
        except builder.TimelineError as e:
            return _err(str(e))
        t = MotionTimeline.objects.create(store=store, owner_id=request.user.pk, name=str(request.data.get("name") or "حرکتِ تازه")[:120], doc=doc,
                                          visibility=_vis_of(request))
        return Response(_tl_json(t), status=201)


class StoreTimelineView(StoreView):
    """GET/PUT/DELETE stores/<id>/motionlib/timelines/<pk>/ و POST .../ (ساخت = bake)."""

    def _get(self, request, store_id, pk, write):
        """نوار با بررسیِ دیدپذیری."""
        store = self.store(request, store_id, write=write)
        t = MotionTimeline.objects.filter(store=store, pk=pk).first()
        if t is None or (t.visibility == "private" and t.owner_id != request.user.pk and not request.user.is_staff):
            raise Http404("پیدا نشد.")
        return store, t

    def get(self, request, store_id, pk):
        """جزئیات."""
        return Response(_tl_json(self._get(request, store_id, pk, False)[1]))

    def put(self, request, store_id, pk):
        """ذخیره: {name، doc، visibility}."""
        store, t = self._get(request, store_id, pk, True)
        if t.owner_id != request.user.pk and not access.can(request.user, store, access.SETTINGS, write=True):
            return _err("فقط سازنده یا مدیر می‌تواند ویرایش کند.", "forbidden", 403)
        try:
            if "doc" in request.data:
                t.doc = builder.validate_timeline(request.data["doc"])
        except builder.TimelineError as e:
            return _err(str(e))
        if "name" in request.data:
            t.name = str(request.data["name"])[:120]
        if request.data.get("visibility") in ("private", "store"):
            t.visibility = request.data["visibility"]
        t.save()
        return Response(_tl_json(t))

    def delete(self, request, store_id, pk):
        """حذف."""
        store, t = self._get(request, store_id, pk, True)
        if t.owner_id != request.user.pk and not access.can(request.user, store, access.SETTINGS, write=True):
            return _err("فقط سازنده یا مدیر می‌تواند حذف کند.", "forbidden", 403)
        t.delete()
        return Response(status=204)

    def post(self, request, store_id, pk):
        """«ساخت»: نوار را به کلیپ می‌پزد. بدنه: {name?، category?}."""
        store, t = self._get(request, store_id, pk, True)
        try:
            clip = builder.bake_timeline(t.doc, store=store, user=request.user, name=str(request.data.get("name") or t.name)[:100],
                                         category=request.data.get("category") or "other", visibility=t.visibility,
                                         visible_clip_q=catalog.visible_q(request.user, store.pk))
        except (builder.TimelineError, ingest.IngestError) as e:
            return _err(str(e), "bake")
        t.baked_clip = clip
        t.save(update_fields=["baked_clip"])
        return Response({"clip": catalog.clip_json(clip, request.user, detail=True), "timeline": _tl_json(t)}, status=201)


class StoreBakeView(StoreView):
    """POST stores/<id>/motionlib/bake/ — پختنِ مستقیمِ یک سند (بی‌ذخیرهٔ نوار)."""

    def post(self, request, store_id):
        """بدنه: {doc، name، category، visibility}."""
        store = self.store(request, store_id)
        try:
            clip = builder.bake_timeline(request.data.get("doc") or {}, store=store, user=request.user, name=str(request.data.get("name") or "حرکتِ ساخته‌شده")[:100],
                                         category=request.data.get("category") or "other", visibility=_vis_of(request),
                                         visible_clip_q=catalog.visible_q(request.user, store.pk))
        except (builder.TimelineError, ingest.IngestError) as e:
            return _err(str(e), "bake")
        return Response(catalog.clip_json(clip, request.user, detail=True), status=201)


class StoreBlendImportView(StoreView):
    """POST stores/<id>/motionlib/blend/ — وارد کردن از Blender (.blend): مدل‌ها و حرکت‌ها."""

    def post(self, request, store_id):
        """multipart: file (.blend)، name، visibility. کار روی سرورِ پردازش (Blender بی‌سر) انجام می‌شود."""
        store = self.store(request, store_id)
        f = request.FILES.get("file")
        if f is None or not f.name.lower().endswith(".blend"):
            return _err("یک فایلِ .blend بدهید.")
        if f.size > ingest.LIMITS["model_bytes"]:
            return _err("فایل از %d مگابایت بزرگ‌تر است." % (ingest.LIMITS["model_bytes"] // 1048576))
        job = nodejobs.submit_blend(store, request.user, f.read(), f.name, name=str(request.data.get("name") or f.name.rsplit(".", 1)[0])[:100],
                                    visibility=_vis_of(request))
        return Response({"job": _job_json(job), "message": "فایل برای پردازش به سرورِ پردازش سپرده شد."}, status=202)


class StoreExportsView(StoreView):
    """POST stores/<id>/motionlib/exports/ — خروجی به Blender/رُبلاکس."""

    def post(self, request, store_id):
        """بدنه: {model: slug، clips: [slug…]، formats: [blend|glb|fbx|roblox]، options}."""
        store = self.store(request, store_id)
        m = CharacterModel.objects.filter(catalog.visible_q(request.user, store.pk), slug=request.data.get("model")).first()
        if m is None:
            return _err("مدل پیدا نشد.")
        try:
            job = exporters.request_export(store, request.user, m, list(request.data.get("clips") or []), list(request.data.get("formats") or []),
                                           request.data.get("options") or {})
        except exporters.ExportError as e:
            return _err(str(e), "export")
        return Response(_job_json(job), status=202)


class StoreJobsView(StoreView):
    """GET stores/<id>/motionlib/jobs/ — کارهای فروشگاه."""

    def get(self, request, store_id):
        """آخرین کارها (با همگام‌سازی)."""
        store = self.store(request, store_id, write=False)
        nodejobs.sync_pending(10)
        qs = AssetJob.objects.filter(store=store).order_by("-id")[:40]
        return Response({"results": [_job_json(j) for j in qs], "node": _node_status()})


class StoreJobView(StoreView):
    """GET stores/<id>/motionlib/jobs/<pk>/."""

    def get(self, request, store_id, pk):
        """وضعیتِ یک کار."""
        store = self.store(request, store_id, write=False)
        j = AssetJob.objects.filter(store=store, pk=pk).first()
        if j is None:
            raise Http404("کار پیدا نشد.")
        nodejobs.sync_job(j)
        return Response(_job_json(j))


class JobDownloadView(APIView):
    """GET motionlib/jobs/<pk>/download/<name>/ — دانلودِ خروجیِ کار (فقط اعضای همان فروشگاه)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, name):
        """فایلِ خروجی را از پوشهٔ کارِ compute می‌دهد."""
        j = AssetJob.objects.filter(pk=pk, kind="export").first()
        if j is None or j.store is None:
            raise Http404()
        access.get_store(request.user, j.store_id, access.CONTENT, write=False)
        if j.status != "done" or name not in (j.result or {}).get("files", []):
            raise Http404()
        from apps.compute import services as SV
        from apps.compute.models import ComputeJob
        cj = ComputeJob.objects.filter(uid=j.uid).first()
        p = SV.output_path(cj, name) if cj else None
        if not p or not p.is_file():
            raise Http404("فایلِ خروجی دیگر روی سایت نیست؛ دوباره بسازید.")
        return FileResponse(open(p, "rb"), as_attachment=True, filename=name)


class StorePreviewView(StoreView):
    """POST stores/<id>/motionlib/preview/ — ساختِ پیش‌نمایشِ ویدیوییِ یک کلیپ (گره)."""

    def post(self, request, store_id):
        """بدنه: {clip، model?}."""
        store = self.store(request, store_id)
        c = MotionClip.objects.filter(catalog.visible_q(request.user, store.pk), slug=request.data.get("clip")).first()
        m = CharacterModel.objects.filter(catalog.visible_q(request.user, store.pk), slug=request.data.get("model") or "man", status="ready").exclude(glb="").first()
        if c is None or m is None:
            return _err("کلیپ یا مدل پیدا نشد.")
        try:
            job = nodejobs.submit_preview(c, m)
        except ValueError as e:
            return _err(str(e))
        return Response(_job_json(job), status=202)


class Up3dSyncView(APIView):
    """POST motionlib/up3d/sync/ — کلیپ‌های کتابخانه را به بستهٔ up3d می‌نویسد (فقط کارکنان)."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """خروجی: {written، removed}."""
        if not request.user.is_staff:
            return _err("فقط کارکنان.", "forbidden", 403)
        return Response(up3d_bridge.sync_pack(log=lambda *_: None))
