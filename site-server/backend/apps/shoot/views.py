"""API ِ «فیلم‌برداریِ هدایت‌شده» (پنل › محتوا) و «عکس‌برداری با دوربین» (تعریفِ محصول).

    GET    stores/<id>/shoot/                                   محصول‌ها، جلسه‌ها، موسیقی‌ها، توانایی‌ها
    POST   stores/<id>/shoot/sessions/                          {product, purpose: photos|ad, analyze}
    GET|PATCH|DELETE stores/<id>/shoot/sessions/<pk>/           PATCH {plan}
    POST   stores/<id>/shoot/sessions/<pk>/analyze/             تحلیلِ دوباره (هوش مصنوعی ⇐ الگو)
    POST   stores/<id>/shoot/sessions/<pk>/voice/               ساختِ صدای راهنما
    GET    stores/<id>/shoot/sessions/<pk>/upload/?upload_id=   چقدر رسیده (ادامهٔ آپلود)
    POST   stores/<id>/shoot/sessions/<pk>/upload/              multipart: chunk + upload_id, offset, total, kind, shot, name, mode
    PATCH|DELETE stores/<id>/shoot/sessions/<pk>/takes/<tid>/   PATCH {accepted}
    POST   stores/<id>/shoot/sessions/<pk>/save-photos/         بهترین عکسِ هر زاویه ⇐ عکس‌های محصول (به ترتیب)
    POST   stores/<id>/shoot/sessions/<pk>/outputs/             {kind: video|poster, aspects, template, options}
    DELETE stores/<id>/shoot/sessions/<pk>/outputs/<oid>/
    POST   stores/<id>/shoot/sessions/<pk>/outputs/<oid>/<product|content|editor>/
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: OverviewView، SessionListView، SessionView، SessionActionView، UploadView، TakeView، OutputListView،
# OutputView
# وابسته به: ai.models، jobs.services، photoedit، photoedit.services، shoot.media، shoot.models، shoot.plan و 6 مورد
# دیگر
# توسط: shoot.urls
from __future__ import annotations

import logging

from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.products.pricing import price_note_for, product_is_inquiry
from apps.stores import access

from . import media, poster, render, services
from . import plan as planmod
from .models import ShootOutput, ShootSession, ShootTake
from .tasks import analyze_task, render_poster_task, render_video_task, voice_task

logger = logging.getLogger(__name__)


def _err(message: str, code: str = "shoot", http=status.HTTP_400_BAD_REQUEST, **extra):
    """پاسخِ خطای هم‌شکل: {"error": {code, message, ...}} با کدِ HTTP (پیش‌فرض ۴۰۰).
    ورودی: message: str، code: str = «shoot»، http = …، **extra؛ خروجی: Response.
    برمی‌گرداند: Response ({'error': {'code': code, 'message': message}, **extra}, status=http)
    """
    return Response({"error": {"code": code, "message": message}, **extra}, status=http)


def _shoot_err(exc: services.ShootError):
    """خطای ShootError را به پاسخِ خطای همین اپ (پیام، کد، وضعیتِ HTTP و فیلدهای اضافه) تبدیل می‌کند.
    ورودی: exc: services.ShootError؛ خروجی: نتیجهٔ _err.
    برمی‌گرداند: _err (str (exc), exc.code, exc.status, **exc.extra)
    """
    return _err(str(exc), exc.code, exc.status, **exc.extra)


def _dispatch(task, *args) -> None:
    """تسک را اجرا می‌کند اگر Celery/بروکر در دسترس است؛ وگرنه کاری نمی‌کند (حالتِ eager برای آزمون
    خودش اجرا می‌شود).
    ورودی: task، *args.
    اثر: صف‌کردنِ تسکِ Celery: task؛ فراخوانی‌ها: task، broker_reachable، eager_mode،
    task.delay، logger.warning.
    """
    from apps.jobs.services import broker_reachable, eager_mode

    if not eager_mode() and broker_reachable():
        try:
            task.delay(*args)
            return
        except Exception:  # noqa: BLE001
            logger.warning("shoot: celery dispatch of %s failed; running inline", task.name)
    task(*args)


def _perm(purpose: str) -> str:
    """دسترسیِ لازم برای یک نوعِ جلسه: «عکس‌برداری» ⇒ دسترسیِ محصولات، بقیه ⇒ دسترسیِ محتوا.
    ورودی: purpose: str؛ خروجی: str.
    برمی‌گرداند: access.PRODUCTS if purpose == ShootSession.Purpose.PHOTOS else access.CONTENT
    """
    return access.PRODUCTS if purpose == ShootSession.Purpose.PHOTOS else access.CONTENT


def _session(request, store_id, pk, *, write: bool):
    """جلسهٔ فیلم‌برداریِ pk را در فروشگاه (با دسترسیِ مناسبِ نوعش) برمی‌گرداند؛ برمی‌گرداند (جلسه، پاسخِ خطا).
    ورودی: request، store_id، pk، write: bool؛ خروجی: tuple (2 مقدار).
    مدل‌ها: ShootSession؛ فراخوانی‌ها: access.get_store، access.can، _err، _perm.
    """
    store = access.get_store(request.user, store_id, None, write=False)
    session = ShootSession.objects.filter(store=store, pk=pk).select_related("product", "store").first()
    if session is None:
        return None, _err("جلسه پیدا نشد.", "not_found", status.HTTP_404_NOT_FOUND)
    if not access.can(request.user, store, _perm(session.purpose), write=write):
        return None, _err("نقشِ شما در این فروشگاه اجازهٔ این کار را ندارد.", "forbidden", status.HTTP_403_FORBIDDEN)
    return session, None


def _bool(v, default=False) -> bool:
    """مقدارِ ورودی را بولی می‌کند: None ⇒ default؛ بولِ واقعی همان؛ رشته‌های «1/true/yes/on» ⇒ True.
    ورودی: v، default = False؛ خروجی: bool.
    """
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    return str(v).lower() in ("1", "true", "yes", "on")


def _texts(raw) -> dict:
    """متن‌های پوستر (title، price، old_price، cta) را از ورودی برمی‌دارد و هر کدام را به سقفِ
    نویسهٔ خودش کوتاه می‌کند.
    ورودی: raw؛ خروجی: dict.
    """
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for key, limit in (("title", 60), ("price", 40), ("old_price", 40), ("cta", 40)):
        if key in raw:
            out[key] = str(raw.get(key) or "").strip()[:limit]
    if isinstance(raw.get("features"), list):
        out["features"] = [str(f).strip()[:60] for f in raw["features"] if str(f).strip()][:5]
    return out


class OverviewView(APIView):
    """نمای API «نمای کلی»؛ مسیر: /api/v1/stores/<int:store_id>/shoot/؛ متدها: GET؛ دسترسی:
    IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/shoot/.
        خروجی: Response.
        مدل‌ها: ShootSession، AudioAsset؛ فراخوانی‌ها: access.get_store، Response،
        photo_services.node_status، services.media_free_note، services.session_dict،
        media.capabilities.
        """
        from apps.ai.models import AudioAsset
        from apps.photoedit import services as photo_services

        store = access.get_store(request.user, store_id, None, write=False)
        sessions = ShootSession.objects.filter(store=store).select_related("product")[:30]
        products = []
        for p in store.products.prefetch_related("images").order_by("-created_at")[:200]:
            first = next(iter(p.images.all()), None)
            inquiry = product_is_inquiry(p)  # «استعلام قیمت»: به‌جای «0.00» null + پرچم (apps.products.pricing)
            products.append({"id": p.pk, "name": p.name, "price": None if inquiry else str(p.price),
                             "price_inquiry": inquiry, "price_note": price_note_for(p),
                             "thumb": first.image.url if first else None, "images": len(p.images.all())})
        music = [{"id": a.pk, "title": a.title or a.text[:40] or f"موسیقی {a.pk}", "seconds": round(a.duration, 1),
                  "saved": a.saved}
                 for a in AudioAsset.objects.filter(store=store, kind=AudioAsset.Kind.MUSIC,
                                                    status=AudioAsset.Status.READY).order_by("-saved", "-created_at")[:50]]
        try:
            node = photo_services.node_status()
        except Exception:  # noqa: BLE001
            node = {"online": False, "nodes": []}
        return Response({
            "sessions": [services.session_dict(s, full=False) for s in sessions],
            "products": products, "music": music,
            "capabilities": media.capabilities() | {"node_online": node["online"]},
            "templates": [{"key": k, "title": v} for k, v in poster.TEMPLATES.items()],
            "aspects": {"video": ["9:16", "1:1"], "poster": ["1:1", "4:5", "9:16"]},
            "transitions": [{"key": "none", "title": "برشِ ساده روی ضربِ آهنگ (پیشنهادِ ما)"}, {"key": "fade", "title": "محوِ نرم"},
                            {"key": "slide", "title": "کشویی"}, {"key": "zoom", "title": "زوم"}],
            "outros": [{"key": render.FILM_CARD, "title": "روی خودِ فیلم (پیشنهادِ ما)"}, *({"key": k, "title": f"طرحِ پوستر: {v}"} for k, v in poster.TEMPLATES.items())],
            "angles": [{"key": k, "title": v["title"]} for k, v in planmod.ANGLES.items()],
            "moves": [{"key": k, "title": v["title"]} for k, v in planmod.MOVES.items()],
            "categories": [{"key": k, "title": v} for k, v in planmod.CATEGORIES.items()],
            "disk": services.media_free_note(),
        })


class SessionListView(APIView):
    """نمای API «نشست (فهرست)»؛ مسیر: /api/v1/stores/<int:store_id>/shoot/sessions/؛ متدها: POST؛
    دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/shoot/sessions/.
        خروجی: نتیجهٔ _err | Response.
        مدل‌ها: ShootSession؛ فراخوانی‌ها: _perm، access.get_store، _bool،
        services.create_session، Response، _dispatch.
        """
        purpose = str(request.data.get("purpose") or "ad")
        perm = _perm(purpose)
        store = access.get_store(request.user, store_id, perm, write=True)
        try:
            product = store.products.get(pk=int(request.data.get("product")))
        except (TypeError, ValueError, store.products.model.DoesNotExist):
            return _err("محصول را انتخاب کنید.", "no_product")
        reuse = _bool(request.data.get("reuse"))
        if reuse:
            # دکمهٔ «عکس‌برداری با دوربین»: جلسهٔ عکسِ نیمه‌کارهٔ همین محصول ادامه پیدا می‌کند
            old = ShootSession.objects.filter(store=store, product=product, purpose=purpose).first()
            if old is not None:
                return Response(services.session_dict(old))
        analyze = _bool(request.data.get("analyze"), True)
        session = services.create_session(store, product, request.user, purpose=purpose, analyze=analyze)
        if analyze:
            _dispatch(analyze_task, session.pk)
            session.refresh_from_db()
        return Response(services.session_dict(session), status=status.HTTP_201_CREATED)


class SessionView(APIView):
    """نمای API «نشست»؛ مسیر: /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/؛ متدها: GET،
    PATCH، DELETE؛ دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def get(self, request, store_id, pk):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/.
        خروجی: مقدارِ err | Response.
        فراخوانی‌ها: _session، Response، services.session_dict.
        """
        session, err = _session(request, store_id, pk, write=False)
        if err:
            return err
        return Response(services.session_dict(session))

    def patch(self, request, store_id, pk):
        """پاسخ به درخواستِ PATCH — /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/.
        خروجی: مقدارِ err | نتیجهٔ _err | Response.
        فراخوانی‌ها: _session، services.save_plan، Response، _err، services.session_dict.
        """
        session, err = _session(request, store_id, pk, write=True)
        if err:
            return err
        if "plan" not in request.data:
            return _err("برنامه فرستاده نشد.", "no_plan")
        problems = services.save_plan(session, request.data["plan"])
        return Response(services.session_dict(session) | {"problems": problems})

    def delete(self, request, store_id, pk):
        """پاسخ به درخواستِ DELETE — /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/.
        خروجی: مقدارِ err | Response.
        فراخوانی‌ها: _session، services.delete_session، Response.
        """
        session, err = _session(request, store_id, pk, write=True)
        if err:
            return err
        services.delete_session(session)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SessionActionView(APIView):
    """نمای API «کنشِ نشست»؛ مسیر:
    /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/<str:action>/؛ متدها: POST؛ دسترسی:
    IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, store_id, pk, action):
        """پاسخ به درخواستِ POST —
        /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/<str:action>/.
        خروجی: مقدارِ err | Response | نتیجهٔ _err.
        اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: _session، session.refresh_from_db، Response،
        session.save، _dispatch، services.session_dict.
        """
        session, err = _session(request, store_id, pk, write=True)
        if err:
            return err
        if action == "analyze":
            session.state, session.message = ShootSession.State.ANALYZING, "در حالِ تحلیلِ محصول…"
            session.save(update_fields=["state", "message", "updated_at"])
            _dispatch(analyze_task, session.pk)
        elif action == "voice":
            session.voice = {"state": "RUNNING", "clips": (session.voice or {}).get("clips") or {}}
            session.save(update_fields=["voice", "updated_at"])
            _dispatch(voice_task, session.pk)
        elif action == "save-photos":
            made = services.save_photos_to_product(session)
            return Response({"created": made, "session": services.session_dict(session)})
        else:
            return _err("کارِ ناشناخته.", "bad_action", status.HTTP_404_NOT_FOUND)
        session.refresh_from_db()
        return Response(services.session_dict(session))


class UploadView(APIView):
    """نمای API «آپلود»؛ مسیر: /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/upload/؛
    متدها: GET، POST؛ دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, store_id, pk):
        """پاسخ به درخواستِ GET — /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/upload/.
        خروجی: مقدارِ err | Response | نتیجهٔ _shoot_err.
        فراخوانی‌ها: _session، Response، _shoot_err، services.received.
        """
        session, err = _session(request, store_id, pk, write=True)
        if err:
            return err
        try:
            return Response({"received": services.received(session, request.query_params.get("upload_id", ""))})
        except services.ShootError as exc:
            return _shoot_err(exc)

    def post(self, request, store_id, pk):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/upload/.
        خروجی: مقدارِ err | نتیجهٔ _err | Response | ….
        فراخوانی‌ها: _session، Response، _err، services.receive_chunk، services.finalize،
        _shoot_err.
        """
        session, err = _session(request, store_id, pk, write=True)
        if err:
            return err
        d = request.data
        kind = str(d.get("kind") or "")
        if kind not in ShootTake.Kind.values:
            return _err("نوعِ برداشت باید photo یا video باشد.", "bad_kind")
        try:
            offset, total = int(d.get("offset", 0)), int(d.get("total", 0))
        except (TypeError, ValueError):
            return _err("اندازه‌ها درست نیست.", "bad_size")
        upload_id = str(d.get("upload_id") or "")
        try:
            size = services.receive_chunk(session, upload_id=upload_id, offset=offset, total=total, kind=kind,
                                          chunk=request.FILES.get("chunk"))
            if size < total:
                return Response({"received": size})
            take = services.finalize(session, upload_id=upload_id, shot_key=str(d.get("shot") or ""), kind=kind,
                                     name=str(d.get("name") or ""), mode=str(d.get("mode") or "upload"),
                                     vision=_bool(d.get("vision"), True))
        except services.ShootError as exc:
            return _shoot_err(exc)
        return Response({"received": size, "take": services.take_dict(take)}, status=status.HTTP_201_CREATED)


class TakeView(APIView):
    """نمای API «برداشتن»؛ مسیر:
    /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/takes/<int:tid>/؛ متدها: PATCH،
    DELETE؛ دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def _take(self, request, store_id, pk, tid):
        """گرفتنِ یک «تیک» (take) از جلسه: برمی‌گرداند (جلسه، تیک، پاسخِ خطا)؛ بدونِ دسترسیِ
        نوشتن/نبودِ تیک ⇒ خطا.
        ورودی: request، store_id، pk، tid؛ خروجی: tuple (2 مقدار).
        فراخوانی‌ها: _session، _err.
        """
        session, err = _session(request, store_id, pk, write=True)
        if err:
            return None, err
        take = session.takes.filter(pk=tid).first()
        if take is None:
            return None, _err("برداشت پیدا نشد.", "not_found", status.HTTP_404_NOT_FOUND)
        return take, None

    def patch(self, request, store_id, pk, tid):
        """پاسخ به درخواستِ PATCH —
        /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/takes/<int:tid>/.
        خروجی: مقدارِ err | Response.
        اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: self._take، Response، _bool، take.save،
        services.take_dict.
        """
        take, err = self._take(request, store_id, pk, tid)
        if err:
            return err
        if "accepted" in request.data:
            take.accepted = _bool(request.data.get("accepted"))
            take.save(update_fields=["accepted", "updated_at"])
        return Response(services.take_dict(take))

    def delete(self, request, store_id, pk, tid):
        """پاسخ به درخواستِ DELETE —
        /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/takes/<int:tid>/.
        خروجی: مقدارِ err | Response.
        فراخوانی‌ها: self._take، services.delete_take، Response.
        """
        take, err = self._take(request, store_id, pk, tid)
        if err:
            return err
        services.delete_take(take)
        return Response(status=status.HTTP_204_NO_CONTENT)


class OutputListView(APIView):
    """نمای API «خروجی (فهرست)»؛ مسیر:
    /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/؛ متدها: POST؛ دسترسی:
    IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def post(self, request, store_id, pk):
        """پاسخ به درخواستِ POST — /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/.
        خروجی: مقدارِ err | نتیجهٔ _err | Response.
        فراخوانی‌ها: _session، session.refresh_from_db، Response، _err، services.new_output،
        _dispatch.
        """
        session, err = _session(request, store_id, pk, write=True)
        if err:
            return err
        d = request.data
        kind = str(d.get("kind") or "")
        raw = d.get("options") if isinstance(d.get("options"), dict) else {}
        template = str(d.get("template") or (render.FILM_CARD if kind == "video" else "clean"))
        if template not in poster.TEMPLATES and not (kind == "video" and template == render.FILM_CARD):
            template = render.FILM_CARD if kind == "video" else "clean"
        if kind == ShootOutput.Kind.VIDEO:
            allowed = ("9:16", "1:1")
            music = raw.get("music")
            try:
                music = int(music) if music not in (None, "", 0, "0") else None
            except (TypeError, ValueError):
                music = None
            try:
                level = max(-40.0, min(-10.0, float(raw.get("music_level_db", -24))))
            except (TypeError, ValueError):
                level = -24.0
            options = {
                "stabilize": _bool(raw.get("stabilize"), True),
                "transition": raw.get("transition") if raw.get("transition") in render.TRANSITIONS else "none",
                "music": music, "music_level_db": level,
                "voiceover": _bool(raw.get("voiceover"), False),
                "voiceover_text": str(raw.get("voiceover_text") or "").strip()[:600],
                "template": template, "logo": _bool(raw.get("logo"), True), "texts": _texts(raw.get("texts")),
            }
            task = render_video_task
        elif kind == ShootOutput.Kind.POSTER:
            allowed = ("1:1", "4:5", "9:16")
            take = raw.get("take")
            try:
                take = int(take) if take not in (None, "", 0, "0") else None
            except (TypeError, ValueError):
                take = None
            options = {"cutout": _bool(raw.get("cutout"), True), "take": take,
                       "logo": _bool(raw.get("logo"), True), "texts": _texts(raw.get("texts"))}
            task = render_poster_task
        else:
            return _err("نوعِ خروجی باید video یا poster باشد.", "bad_kind")
        aspects = [a for a in (d.get("aspects") or [allowed[0]]) if a in allowed]
        if not aspects:
            return _err("دست‌کم یک اندازه انتخاب کنید.", "no_aspect")
        if not session.takes.filter(accepted=True).exists():
            return _err("هنوز هیچ برداشتِ پذیرفته‌ای نیست؛ اول عکس یا فیلم بگیرید.", "no_takes")
        made = []
        for aspect in dict.fromkeys(aspects):
            out = services.new_output(session, kind=kind, aspect=aspect, template=template, options=options)
            made.append(out)
        for out in made:
            _dispatch(task, out.pk, request.user.pk)
        session.refresh_from_db()
        return Response(services.session_dict(session), status=status.HTTP_201_CREATED)


class OutputView(APIView):
    """نمای API «خروجی»؛ مسیر:
    /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/<int:oid>/،
    /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/<int:oid>/<str:action>/؛
    متدها: DELETE، POST؛ دسترسی: IsAuthenticated.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def _output(self, request, store_id, pk, oid):
        """گرفتنِ یک خروجی از جلسه: برمی‌گرداند (جلسه، خروجی، پاسخِ خطا)؛ بدونِ دسترسیِ نوشتن/نبودِ خروجی ⇒ خطا.
        ورودی: request، store_id، pk، oid؛ خروجی: tuple (2 مقدار).
        فراخوانی‌ها: _session، _err.
        """
        session, err = _session(request, store_id, pk, write=True)
        if err:
            return None, err
        out = session.outputs.filter(pk=oid).first()
        if out is None:
            return None, _err("خروجی پیدا نشد.", "not_found", status.HTTP_404_NOT_FOUND)
        return out, None

    def delete(self, request, store_id, pk, oid):
        """پاسخ به درخواستِ DELETE —
        /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/<int:oid>/.
        خروجی: مقدارِ err | Response.
        فراخوانی‌ها: self._output، services.delete_output، Response.
        """
        out, err = self._output(request, store_id, pk, oid)
        if err:
            return err
        services.delete_output(out)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def post(self, request, store_id, pk, oid, action):
        """پاسخ به درخواستِ POST —
        /api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/<int:oid>/.
        خروجی: مقدارِ err | نتیجهٔ _err | نتیجهٔ _shoot_err | ….
        فراخوانی‌ها: self._output، out.refresh_from_db، Response، services.output_to_product،
        _shoot_err، services.output_dict.
        """
        out, err = self._output(request, store_id, pk, oid)
        if err:
            return err
        try:
            if action == "product":
                result = services.output_to_product(out)
            elif action == "content":
                result = services.output_to_content(out)
            elif action == "editor":
                result = services.output_to_editor(out)
            else:
                return _err("کارِ ناشناخته.", "bad_action", status.HTTP_404_NOT_FOUND)
        except services.ShootError as exc:
            return _shoot_err(exc)
        out.refresh_from_db()
        return Response({"result": result, "output": services.output_dict(out)})
