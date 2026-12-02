"""شخصیتِ برند — API پنل (همه زیرِ ``stores/<id>/brand-character/``؛ دسترسی = همان «محتوا»: خواندن برای اعضا، نوشتن برای مالک/مدیر/بازاریابی/مدیر محتوا).

    GET    /                                  ⇐ نمای کلی: شخصیتِ گفتار، شخصیت‌های دیداری، گزینه‌ها، کاربردها
    persona/  GET · PUT · draft/ (جادوگر) · lock/ · unlock/ · active/ · versions/ · restore/ · prompt/
    characters/  GET · POST (نقش/سبک/سند یا از ماسکوت)   <id>/  GET · PATCH · DELETE
        lock/ unlock/ primary/ publish-mascot/ check/ versions/ restore/  — preview/ svg/ render/ sticker/ sheet/ sheet-pdf/ svg-file/ export/ — renders/ …
        ai-render/ ai-jobs/  (کارِ ComfyUI روی سرورِ پردازش؛ در صفِ ماندگار)
    concepts/ (توضیحِ فارسی ⇒ ایده‌ها) · concepts/<id>/choose/
    templates/ · templates/<tid>/render/ · usage/ · use/{motion,thumbnail,site-hero,director,inbox}/ · node/
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: Base، OverviewView، NodeView، PersonaView، PersonaDraftView، PersonaLockView، PersonaUnlockView،
# PersonaActiveView و 19 مورد دیگر
# وابسته به: brandchar.ai_render، brandchar.concepts، brandchar.engine، brandchar.engine.doc، brandchar.engine.render،
# brandchar.models، brandchar.persona و 17 مورد دیگر
# توسط: brandchar.concepts، brandchar.urls
from __future__ import annotations

import logging

from django.http import FileResponse, Http404, HttpResponse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.mascot import services as MS
from apps.photoedit import services as photo
from apps.stores import access

from . import ai_render, concepts, persona as P, persona_ai, persona_store, services, templates, usage
from .engine import doc as D
from .models import BrandCharacter, CharacterAIJob, CharacterConcept, CharacterRender

logger = logging.getLogger(__name__)


def _err(message: str, code: str = "brandchar", http=status.HTTP_400_BAD_REQUEST, **extra):
    """پاسخِ خطای هم‌شکل می‌سازد: {"error": {code, message, ...}} با کدِ HTTP داده‌شده (پیش‌فرض ۴۰۰).
    ورودی: message: str، code: str = «brandchar»، http = …، **extra؛ خروجی: Response.
    برمی‌گرداند: Response ({'error': {'code': code, 'message': message, **extra}}, status=http)
    """
    return Response({"error": {"code": code, "message": message, **extra}}, status=http)


def _store(request, store_id, write: bool = True):
    """فروشگاهِ درخواست را با بررسیِ دسترسیِ «محتوا» برمی‌دارد (write=False یعنی فقط خواندن)؛ بدونِ
    دسترسی خطا می‌دهد.
    ورودی: request، store_id، write: bool = True؛ خروجی: نتیجهٔ get_store.
    برمی‌گرداند: access.get_store (request.user, store_id, access.CONTENT, write=write)
    """
    return access.get_store(request.user, store_id, access.CONTENT, write=write)


def _char(store, pk) -> BrandCharacter | None:
    """شخصیتِ برندِ شمارهٔ pk را فقط در همین فروشگاه پیدا می‌کند؛ نبود ⇒ None.
    ورودی: store، pk؛ خروجی: BrandCharacter | None.
    برمی‌گرداند: BrandCharacter.objects.filter (store=store, pk=pk).select_related
    ('store').first ()
    """
    return BrandCharacter.objects.filter(store=store, pk=pk).select_related("store").first()


def _nf():
    """پاسخِ استانداردِ ۴۰۴ «پیدا نشد» برای نماهای این اپ.
    خروجی: نتیجهٔ _err.
    برمی‌گرداند: _err ('پیدا نشد.', 'not_found', status.HTTP_404_NOT_FOUND)
    """
    return _err("پیدا نشد.", "not_found", status.HTTP_404_NOT_FOUND)


def _body(request) -> dict:
    """بدنهٔ JSONِ درخواست را به‌شکلِ dict برمی‌گرداند (چیزِ دیگر ⇒ {}).
    ورودی: request؛ خروجی: dict.
    برمی‌گرداند: request.data if isinstance (request.data, dict) else {}
    """
    return request.data if isinstance(request.data, dict) else {}


def _run(fn, *args, **kw):
    """خطای کاربر ⇒ ۴۰۰؛ ادعا ⇒ ۴۲۲ با فهرستِ ادعاها."""
    try:
        return fn(*args, **kw), None
    except services.ClaimsError as exc:
        return None, _err(str(exc), "claims", status.HTTP_422_UNPROCESSABLE_ENTITY, found=exc.found)
    except (services.CharError, persona_store.PersonaError, ai_render.AIRenderError, MS.MascotError, photo.PhotoError) as exc:
        return None, _err(str(exc))


def _render_response(out):
    """نتیجهٔ رندر (ردیف، از-کَش) را پاسخ می‌کند: از کَش ⇒ ۲۰۰، رندرِ تازه ⇒ کدِ «ایجاد شد».
    ورودی: out؛ خروجی: Response.
    """
    row, cached = out
    return Response(services.render_dict(row, cached=cached), status=status.HTTP_200_OK if cached else status.HTTP_201_CREATED)


class Base(APIView):
    """نمای API «پایه»؛ دسترسی: IsAuthenticated."""
    permission_classes = [IsAuthenticated]


# ───────────────────────────── نمای کلی

class OverviewView(Base):
    """کلاسِ «نمای نمای کلی» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id):
        """GET: نمای کلیِ شخصیتِ برندِ فروشگاه (وضعِ پرسونا، شخصیت‌ها، آمارِ کار).
        ورودی: request، store_id؛ خروجی: Response.
        برمی‌گرداند: Response (services.overview (_store (request, store_id, write=False)))
        """
        return Response(services.overview(_store(request, store_id, write=False)))


class NodeView(Base):
    """کلاسِ «نمای گره» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id):
        """GET: وضعیتِ سرورِ پردازش (گرهٔ رندرِ هوش‌مصنوعی) برای این بخش.
        ورودی: request، store_id؛ خروجی: Response.
        """
        _store(request, store_id, write=False)
        return Response(ai_render.node_status())


# ───────────────────────────── شخصیتِ گفتار

class PersonaView(Base):
    """کلاسِ «نمای شخصیتِ برند» (زیرکلاسِ Base)؛ متدهای عمومی: get، put."""
    def get(self, request, store_id):
        """GET: پرسونای برند (لحن، ارزش‌ها) به‌همراهِ فهرستِ آرکی‌تایپ‌های قابلِ انتخاب.
        ورودی: request، store_id؛ خروجی: Response.
        فراخوانی‌ها: _store، Response، persona_store.public، _voices.
        """
        store = _store(request, store_id, write=False)
        return Response({**persona_store.public(persona_store.get(store)), "archetypes": [{"key": k, "fa": v["fa"], "en": v["en"], "about": v["about"], "tone": dict(zip(P.TONE_KEYS, v["tone"])),
                                                                                           "values": v["values"]} for k, v in P.ARCHETYPES.items()],
                         "sliders": [{"key": k, "label": v[0], "low": v[1], "high": v[2]} for k, v in P.TONE_SLIDERS.items()],
                         "emoji_policies": [{"key": k, "fa": v} for k, v in P.EMOJI_POLICIES.items()], "address": [{"key": k, "fa": v} for k, v in P.ADDRESS.items()],
                         "situations": [{"key": k, "fa": v} for k, v in P.SITUATION_FA.items()], "limits": P.LIMITS, "voices": _voices(store)})

    def put(self, request, store_id):
        """PUT: ذخیرهٔ پرسونای برند (یک نسخهٔ تازه) از دادهٔ بدنه؛ دادهٔ نامعتبر ⇒ پاسخِ خطا.
        ورودی: request، store_id؛ خروجی: bool.
        فراخوانی‌ها: _store، _body، _run، Response، persona_store.public.
        """
        store = _store(request, store_id)
        d = _body(request)
        row, err = _run(persona_store.save, store, request.user, d.get("data") if isinstance(d.get("data"), dict) else d, source=str(d.get("source") or "manual"),
                        active=d.get("active") if isinstance(d.get("active"), bool) else None, note=str(d.get("note") or ""))
        return err or Response(persona_store.public(row))


def _voices(store) -> list[dict]:
    """گوینده‌های موجود برای انتخابِ صدا: همان فهرستِ صفحهٔ «گفتار» (MOSS فارسی، صداهای کلون‌شدهٔ همین فروشگاه، Piper) + دو صدای پیش‌فرض (فرید و دلارا)؛ فقط آن‌هایی که الان آماده‌اند
    با برچسبِ گروه. هر شکستی ⇒ همان دو صدای پیش‌فرض (صفحه هرگز به‌خاطرِ صدا نمی‌ایستد)."""
    out: list[dict] = []
    try:
        from services.audio import profile as AP

        for key, v in AP.PERSIAN_VOICES.items():
            out.append({"id": v["id"], "name": v["label"], "gender": key, "group": "صدای پیش‌فرض", "available": True})
    except Exception:  # noqa: BLE001
        pass
    try:
        from services.audio import studio

        for v in studio.voices(store):
            out.append({"id": v.get("id"), "name": v.get("name"), "gender": v.get("gender", ""), "group": v.get("group", ""), "available": bool(v.get("available", True)), "why": v.get("why", "")})
    except Exception:  # noqa: BLE001
        logger.debug("brandchar: studio voices unavailable", exc_info=True)
    return [v for v in out if v.get("id")]


class PersonaDraftView(Base):
    """کلاسِ «نمای پیش‌نویسِ شخصیتِ برند» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id):
        """POST: از «شرحِ کوتاهِ» برند پیش‌نویسِ پرسونا می‌سازد (با هوش‌مصنوعی اگر use_ai).
        ورودی: request، store_id؛ خروجی: Response.
        اثر: افزودن به صفِ پردازش (compute)؛ فراخوانی‌ها: _store، _body، persona_ai.draft،
        persona_ai.public، Response، deferred.defer.
        """
        store = _store(request, store_id)
        d = _body(request)
        brief = str(d.get("brief") or "")
        out = persona_ai.draft(store, brief=brief, use_ai=bool(d.get("use_ai", True)))
        data = persona_ai.public(out)
        if d.get("use_ai", True) and not out["ai"].get("used") and out["ai"].get("parkable"):
            from apps.compute import deferred

            queued = deferred.defer("brandchar.persona", store, {"brief": brief}, user=request.user, reason=out["ai"].get("reason") or "")
            if queued:                                   # «در صف تا روشن شدنِ سرورِ پردازش»: پیش‌نویسِ قاعده‌محور همین حالا هست، نسخهٔ هوش مصنوعی خودش می‌رسد
                data["queued"] = queued
                data["notes"] = [n.replace("بعداً دوباره امتحان کنید.", "این درخواست «در صف تا روشن شدنِ سرورِ پردازش» ماند و نسخهٔ هوش مصنوعی خودکار می‌رسد.") for n in data["notes"]]
        return Response(data)


class PersonaLockView(Base):
    """کلاسِ «نمای قفلِ شخصیتِ برند» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id):
        """POST: پرسونا را قفل می‌کند (با یادداشتِ اختیاری) تا در تولیدِ محتوا ثابت بماند.
        ورودی: request، store_id؛ خروجی: bool.
        """
        store = _store(request, store_id)
        row, err = _run(persona_store.lock, store, request.user, str(_body(request).get("note") or ""))
        return err or Response(persona_store.public(row))


class PersonaUnlockView(Base):
    """کلاسِ «نمای باز کردن قفلِ شخصیتِ برند» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id):
        """POST: قفلِ پرسونا را برمی‌دارد.
        ورودی: request، store_id؛ خروجی: Response.
        """
        store = _store(request, store_id)
        return Response(persona_store.public(persona_store.unlock(store)))


class PersonaActiveView(Base):
    """کلاسِ «نمای فعالِ شخصیتِ برند» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id):
        """POST: پرسونا را فعال/غیرفعال می‌کند (فیلدِ active در بدنه).
        ورودی: request، store_id؛ خروجی: bool.
        """
        store = _store(request, store_id)
        row, err = _run(persona_store.set_active, store, bool(_body(request).get("active")))
        return err or Response(persona_store.public(row))


class PersonaVersionsView(Base):
    """کلاسِ «نمای نسخه‌های شخصیتِ برند» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id):
        """GET: فهرستِ نسخه‌های ذخیره‌شدهٔ پرسونا.
        ورودی: request، store_id؛ خروجی: Response.
        برمی‌گرداند: Response ({'items': persona_store.versions (_store (request, store_id,
        write=False))})
        """
        return Response({"items": persona_store.versions(_store(request, store_id, write=False))})


class PersonaRestoreView(Base):
    """کلاسِ «نمای بازیابیِ شخصیتِ برند» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id):
        """POST: پرسونا را به یکی از نسخه‌های قبلی (ver) برمی‌گرداند.
        ورودی: request، store_id؛ خروجی: نتیجهٔ _err | bool.
        فراخوانی‌ها: _store، _run، Response، _err، persona_store.public، _body.
        """
        store = _store(request, store_id)
        try:
            ver = int(_body(request).get("version"))
        except (TypeError, ValueError):
            return _err("شمارهٔ نسخه درست نیست.")
        row, err = _run(persona_store.restore, store, request.user, ver)
        return err or Response(persona_store.public(row))


class PersonaPromptView(Base):
    """کلاسِ «نمای پرامپتِ شخصیتِ برند» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id):
        """GET: پیش‌نمایشِ متنِ پرامپتی که پرسونا برای یک نوعِ خروجی (kind؛ پیش‌فرض caption) می‌سازد.
        ورودی: request، store_id؛ خروجی: Response.
        """
        store = _store(request, store_id, write=False)
        kind = request.query_params.get("kind") or "caption"
        return Response(persona_store.prompt_preview(store, kind))


# ───────────────────────────── شخصیت‌های دیداری

class CharactersView(Base):
    """کلاسِ «نمای شخصیت‌ها» (زیرکلاسِ Base)؛ متدهای عمومی: get، post."""
    def get(self, request, store_id):
        """GET: فهرستِ شخصیت‌های برندِ فروشگاه.
        ورودی: request، store_id؛ خروجی: Response.
        """
        store = _store(request, store_id, write=False)
        return Response({"items": [services.character_dict(c) for c in BrandCharacter.objects.filter(store=store)]})

    def post(self, request, store_id):
        """POST: شخصیتِ تازه می‌سازد (خالی، یا از روی مسکات اگر from_mascot داده شود) ⇒ ۲۰۱.
        ورودی: request، store_id؛ خروجی: نتیجهٔ _nf | bool.
        مدل‌ها: Mascot؛ فراخوانی‌ها: _store، _body، _run، Response، _nf،
        services.character_dict.
        """
        store = _store(request, store_id)
        d = _body(request)
        if d.get("from_mascot"):
            from apps.mascot.models import Mascot

            m = Mascot.objects.filter(store=store, pk=d["from_mascot"]).first()
            if m is None:
                return _nf()
            c, err = _run(services.from_mascot, store, request.user, m)
        else:
            brand = d.get("brand_colours") if isinstance(d.get("brand_colours"), list) else None
            c, err = _run(services.create, store, request.user, role=str(d.get("role") or "coach"), name=str(d.get("name") or ""), style=str(d.get("style") or "flat"),
                          use_logo=bool(d.get("use_logo", True)), brand=brand, doc=d.get("doc") if isinstance(d.get("doc"), dict) else None)
        return err or Response(services.character_dict(c), status=status.HTTP_201_CREATED)


class CharacterView(Base):
    """کلاسِ «نمای شخصیت» (زیرکلاسِ Base)؛ متدهای عمومی: get، patch، delete."""
    def get(self, request, store_id, pk):
        """GET: جزئیاتِ یک شخصیت؛ نبود ⇒ ۴۰۴.
        ورودی: request، store_id، pk.
        """
        c = _char(_store(request, store_id, write=False), pk)
        return Response(services.character_dict(c)) if c else _nf()

    def patch(self, request, store_id, pk):
        """PATCH: ویرایشِ بخشیِ شخصیت (services.update) و برگرداندنِ شخصیتِ به‌روز.
        ورودی: request، store_id، pk؛ خروجی: نتیجهٔ _nf | bool.
        فراخوانی‌ها: _char، _run، _store، _nf، _body، Response.
        """
        c = _char(_store(request, store_id), pk)
        if c is None:
            return _nf()
        out, err = _run(services.update, c, _body(request))
        return err or Response(services.character_dict(out))

    def delete(self, request, store_id, pk):
        """DELETE: حذفِ شخصیت ⇒ ۲۰۴.
        ورودی: request، store_id، pk؛ خروجی: نتیجهٔ _nf | Response.
        فراخوانی‌ها: _char، services.delete، Response، _store، _nf.
        """
        c = _char(_store(request, store_id), pk)
        if c is None:
            return _nf()
        services.delete(c)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _action(fn, *, write: bool = True, user: bool = False, body: bool = False, response=None):
    """یک نمای POST روی یک شخصیت: ``fn(c[, user][, body])``."""
    class V(Base):
        """کلاسِ «v» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
        def post(self, request, store_id, pk):
            """POST ِ مشترکِ «کنش‌های شخصیت»: شخصیت را پیدا می‌کند و تابعِ fn را (با کاربر/بدنه در
            صورتِ نیاز) روی آن اجرا می‌کند.
            ورودی: request، store_id، pk؛ خروجی: نتیجهٔ _nf | مقدارِ err.
            فراخوانی‌ها: _char، _run، _store، _nf، response، Response.
            """
            c = _char(_store(request, store_id, write=write), pk)
            if c is None:
                return _nf()
            args = [c] + ([request.user] if user else []) + ([_body(request)] if body else [])
            out, err = _run(fn, *args)
            if err:
                return err
            return response(out) if response else Response(out)

    return V


def _char_resp(c):
    """شخصیت را به پاسخِ JSON تبدیل می‌کند.
    ورودی: c؛ خروجی: Response.
    برمی‌گرداند: Response (services.character_dict (c))
    """
    return Response(services.character_dict(c))


LockView = _action(lambda c, u: services.lock(c, u), user=True, response=_char_resp)
UnlockView = _action(services.unlock, response=_char_resp)
PrimaryView = _action(services.set_primary, response=_char_resp)
CheckView = _action(services.run_check)


def _cover(c, user):
    """اگر شخصیت جلد ندارد یکی برایش می‌سازد (ensure_cover) و همان شخصیت را برمی‌گرداند.
    ورودی: c، user؛ خروجی: مقدارِ c.
    """
    services.ensure_cover(c, user)
    return c


CoverView = _action(_cover, user=True, response=_char_resp)
PreviewView = _action(services.preview, write=False, body=True)
SvgView = _action(services.figure_svg, write=False, body=True)
RenderView = _action(services.render_shot, user=True, body=True, response=_render_response)
StickerView = _action(services.render_sticker, user=True, body=True, response=_render_response)
SheetView = _action(services.render_sheet, user=True, response=_render_response)
SheetPdfView = _action(services.render_pdf, user=True, response=_render_response)
SvgFileView = _action(services.render_svg, user=True, body=True, response=_render_response)
PublishMascotView = _action(lambda c: {"mascot": services.publish_mascot(c)})


class RestoreView(Base):
    """کلاسِ «نمای بازیابی» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id, pk):
        """POST: شخصیت را به نسخهٔ ver برمی‌گرداند.
        ورودی: request، store_id، pk؛ خروجی: نتیجهٔ _nf | نتیجهٔ _err | bool.
        فراخوانی‌ها: _char، _run، _store، _nf، _char_resp، _err.
        """
        c = _char(_store(request, store_id), pk)
        if c is None:
            return _nf()
        try:
            ver = int(_body(request).get("version"))
        except (TypeError, ValueError):
            return _err("شمارهٔ نسخه درست نیست.")
        out, err = _run(services.restore, c, ver)
        return err or _char_resp(out)


class VersionsView(Base):
    """کلاسِ «نمای نسخه‌ها» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id, pk):
        """GET: تاریخچهٔ نسخه‌های شخصیت.
        ورودی: request، store_id، pk.
        """
        c = _char(_store(request, store_id, write=False), pk)
        return Response({"items": services.versions(c)}) if c else _nf()


class ExportView(Base):
    """کلاسِ «نمای خروجی» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id, pk):
        """POST: بستهٔ خروجیِ شخصیت (export pack) را می‌سازد و برمی‌گرداند.
        ورودی: request، store_id، pk؛ خروجی: نتیجهٔ _nf | مقدارِ err | مقدارِ resp.
        فراخوانی‌ها: _char، _run، HttpResponse، _store، _nf.
        """
        c = _char(_store(request, store_id), pk)
        if c is None:
            return _nf()
        data, err = _run(services.export_pack, c, request.user)
        if err:
            return err
        resp = HttpResponse(data, content_type="application/zip")
        resp["Content-Disposition"] = f'attachment; filename="brand-character-{c.pk}.zip"'
        return resp


class RendersView(Base):
    """کلاسِ «نمای رندرها» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id, pk):
        """GET: فهرستِ رندرهای یک شخصیت (با فیلترِ اختیاریِ kind).
        ورودی: request، store_id، pk؛ خروجی: نتیجهٔ _nf | Response.
        فراخوانی‌ها: _char، Response، _store، _nf، services.render_dict.
        """
        c = _char(_store(request, store_id, write=False), pk)
        if c is None:
            return _nf()
        qs = c.renders.select_related("asset")
        kind = request.query_params.get("kind")
        if kind in ("shot", "sticker", "sheet", "svg", "pdf", "ai", "template"):
            qs = qs.filter(kind=kind)
        try:
            limit = max(1, min(120, int(request.query_params.get("limit") or 48)))
        except ValueError:
            limit = 48
        return Response({"items": [services.render_dict(r) for r in qs[:limit]]})


def _render(store, pk, rid) -> CharacterRender | None:
    """رندرِ شمارهٔ rid از شخصیتِ pk را فقط در همین فروشگاه پیدا می‌کند؛ نبود ⇒ None.
    ورودی: store، pk، rid؛ خروجی: CharacterRender | None.
    """
    return CharacterRender.objects.filter(store=store, character_id=pk, pk=rid).select_related("asset", "character").first()


class RenderItemView(Base):
    """کلاسِ «نمای موردِ رندر» (زیرکلاسِ Base)؛ متدهای عمومی: get، delete."""
    def get(self, request, store_id, pk, rid):
        """GET: جزئیاتِ یک رندر؛ نبود ⇒ ۴۰۴.
        ورودی: request، store_id، pk، rid.
        """
        r = _render(_store(request, store_id, write=False), pk, rid)
        return Response(services.render_dict(r)) if r else _nf()

    def delete(self, request, store_id, pk, rid):
        """DELETE: حذفِ یک رندر ⇒ ۲۰۴.
        ورودی: request، store_id، pk، rid؛ خروجی: نتیجهٔ _nf | Response.
        فراخوانی‌ها: _render، r.delete، Response، _store، _nf.
        """
        r = _render(_store(request, store_id), pk, rid)
        if r is None:
            return _nf()
        r.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RenderDownloadView(Base):
    """کلاسِ «نمای دانلودِ رندر» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id, pk, rid):
        """GET: فایلِ خروجیِ رندر را برای دانلود می‌فرستد (فایلِ خودِ رندر یا دارایی‌اش).
        ورودی: request، store_id، pk، rid؛ خروجی: مقدارِ resp | Response.
        خطا: Http404؛ فراخوانی‌ها: _render، photo.abs_path، FileResponse، _store، Http404،
        services.read_file.
        """
        r = _render(_store(request, store_id, write=False), pk, rid)
        if r is None:
            raise Http404()
        if r.file:
            data = services.read_file(r)
            if data is None:
                raise Http404()
            ctype = "application/pdf" if r.file.endswith(".pdf") else "image/svg+xml"
            resp = HttpResponse(data, content_type=ctype)
            resp["Content-Disposition"] = f'attachment; filename="brand-character-{r.kind}-{r.pk}.{r.file.rsplit(".", 1)[-1]}"'
            return resp
        if r.asset is None:
            raise Http404()
        p = photo.abs_path(r.asset.original)
        if not p.is_file():
            raise Http404()
        return FileResponse(open(p, "rb"), content_type="image/png", as_attachment=True, filename=f"brand-character-{r.kind}-{r.pk}.png")


# ───────────────────────────── ایده و هوش مصنوعی

class ConceptsView(Base):
    """کلاسِ «نمای مفهوم‌ها» (زیرکلاسِ Base)؛ متدهای عمومی: get، post."""
    def get(self, request, store_id):
        """GET: فهرستِ ایده‌های شخصیت (concept) که برای این فروشگاه ساخته شده.
        ورودی: request، store_id؛ خروجی: Response.
        """
        store = _store(request, store_id, write=False)
        return Response({"items": [_concept_dict(c) for c in CharacterConcept.objects.filter(store=store)[:12]]})

    def post(self, request, store_id):
        """POST: از «توضیحِ» کاربر (دست‌کم ۳ حرف) چند گزینهٔ ایدهٔ شخصیت می‌سازد.
        ورودی: request، store_id؛ خروجی: نتیجهٔ _err | Response.
        اثر: نوشتن در دیتابیس؛ افزودن به صفِ پردازش (compute)؛ مدل‌ها: CharacterConcept؛
        فراخوانی‌ها: _store، _body، concepts.generate، create، _concept_dict، Response.
        """
        store = _store(request, store_id)
        d = _body(request)
        desc = str(d.get("description") or "").strip()
        if len(desc) < 3:
            return _err("شخصیت را با چند کلمه توصیف کنید؛ مثلاً «مربیِ خندانِ موبلند با هدبندِ فیروزه‌ای و دمبل».")
        logo = services.store_logo(store) is not None
        out = concepts.generate(store, desc, logo=logo, use_ai=bool(d.get("use_ai", True)))
        row = CharacterConcept.objects.create(store=store, created_by=request.user, description=desc[:600], options=out["options"], source=out["source"], note=out["note"][:240])
        data = _concept_dict(row, store=store, previews=True)
        if d.get("use_ai", True) and out.get("parkable"):
            from apps.compute import deferred

            queued = deferred.defer("brandchar.concepts", store, {"description": desc, "logo": logo}, user=request.user, reason=out.get("note") or "")
            if queued:
                data["queued"] = queued
        return Response(data, status=status.HTTP_201_CREATED)


def _concept_dict(row: CharacterConcept, *, store=None, previews: bool = False) -> dict:
    """یک ردیفِ ایده (CharacterConcept) را برای API به dict تبدیل می‌کند (گزینه‌ها با
    عنوان/دلیل/ویژگی)؛ با previews=True پیش‌نمایشِ هر گزینه هم می‌آید.
    ورودی: row: CharacterConcept، store = None، previews: bool = False؛ خروجی: dict.
    فراخوانی‌ها: _concept_preview.
    """
    opts = []
    for i, o in enumerate(row.options or []):
        item = {"index": i, "title": o.get("title"), "why": o.get("why"), "source": o.get("source"), "doc": o.get("doc")}
        prop = str((o.get("doc") or {}).get("prop") or "none")
        item["prop"] = prop
        item["prop_fa"] = D.CHOICE_LABELS_FA.get("prop", {}).get(prop, prop) if prop != "none" else ""
        if previews:
            item["preview"] = _concept_preview(row.store, o.get("doc") or {})
        opts.append(item)
    return {"id": row.pk, "description": row.description, "options": opts, "source": row.source, "note": row.note, "chosen": row.chosen, "character": row.character_id, "created_at": row.created_at}


def _concept_preview(store, doc: dict) -> str:
    """کوچک‌ترین پیش‌نمایش (PNG شفافِ ۲۸۰ پیکسل، base64) برای کارتِ ایده."""
    import base64
    import io

    from .engine import render as R

    logo = services.store_logo(store) if doc.get("logo") == "chest" else None
    pose = concepts.preview_pose(doc)
    with services._slots:
        img, _ = R.sticker(doc, pose=pose, expression="happy", logo=logo, height_px=420)
    img.thumbnail((280, 340))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


class ConceptChooseView(Base):
    """کلاسِ «نمای انتخابِ مفهوم» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id, cid):
        """POST: یکی از گزینه‌های یک ایده را برمی‌گزیند.
        ورودی: request، store_id، cid؛ خروجی: نتیجهٔ _nf | نتیجهٔ _err | مقدارِ err | ….
        اثر: نوشتن در دیتابیس؛ مدل‌ها: CharacterConcept؛ فراخوانی‌ها: _store، _body، _run،
        row.save، services.ensure_cover، Response.
        """
        store = _store(request, store_id)
        row = CharacterConcept.objects.filter(store=store, pk=cid).first()
        if row is None:
            return _nf()
        d = _body(request)
        try:
            idx = int(d.get("index"))
            opt = row.options[idx]
        except (TypeError, ValueError, IndexError):
            return _err("ایده‌ای که انتخاب کردید پیدا نشد.")
        c, err = _run(services.create, store, request.user, role=str(opt.get("role") or "coach"), name=str(d.get("name") or opt.get("title") or ""), doc=opt["doc"],
                      concept={"title": opt.get("title"), "description": row.description, "source": opt.get("source")})
        if err:
            return err
        row.chosen, row.character = idx, c
        row.save(update_fields=["chosen", "character", "updated_at"])
        sheet, err = _run(services.render_sheet, c, request.user)
        services.ensure_cover(c, request.user)
        out = {"character": services.character_dict(c)}
        if not err:
            out["sheet"] = services.render_dict(sheet[0], cached=sheet[1])
        return Response(out, status=status.HTTP_201_CREATED)


class AIRenderView(Base):
    """کلاسِ «نمای رندرِ هوش مصنوعی» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id, pk):
        """POST: رندرِ هوش‌مصنوعیِ شخصیت را شروع می‌کند (mode، look، ...) و کارِ ساخته‌شده را برمی‌گرداند.
        ورودی: request، store_id، pk؛ خروجی: نتیجهٔ _nf | bool.
        فراخوانی‌ها: _char، _body، _run، _store، _nf، Response.
        """
        c = _char(_store(request, store_id), pk)
        if c is None:
            return _nf()
        d = _body(request)
        row, err = _run(ai_render.start, c, request.user, mode=str(d.get("mode") or "illustrated"), look=str(d.get("look") or ""), extra=str(d.get("extra") or ""), pose=str(d.get("pose") or "stand"),
                        expression=str(d.get("expression") or "happy"))
        return err or Response(ai_render.job_dict(row), status=status.HTTP_201_CREATED)


class AIJobsView(Base):
    """کلاسِ «نمای کار‌های هوش مصنوعی» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id, pk):
        """GET: کارهای رندرِ هوش‌مصنوعیِ یک شخصیت (با تازه‌کردنِ وضعِ هر کار) به‌همراهِ وضعِ گره.
        ورودی: request، store_id، pk؛ خروجی: نتیجهٔ _nf | Response.
        مدل‌ها: CharacterAIJob؛ فراخوانی‌ها: _char، Response، _store، _nf، ai_render.refresh،
        ai_render.node_status.
        """
        c = _char(_store(request, store_id, write=False), pk)
        if c is None:
            return _nf()
        rows = [ai_render.refresh(r) for r in CharacterAIJob.objects.filter(character=c).select_related("asset", "sticker_asset")[:20]]
        return Response({"items": [ai_render.job_dict(r) for r in rows], "node": ai_render.node_status(), "modes": ai_render.modes_public()})


# ───────────────────────────── قالب‌ها و کاربردها

class TemplatesView(Base):
    """کلاسِ «نمای قالب‌ها» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id):
        """GET: قالب‌های آمادهٔ خروجی برای شخصیتِ اصلیِ فروشگاه (با دادهٔ پرسونا).
        ورودی: request، store_id؛ خروجی: Response.
        فراخوانی‌ها: _store، services.primary، Response، templates.listing،
        services.persona_data.
        """
        store = _store(request, store_id, write=False)
        c = services.primary(store)
        if c is None:
            return Response({"items": [], "character": None})
        return Response({"items": templates.listing(c, services.persona_data(store)), "character": c.pk})


class TemplateRenderView(Base):
    """کلاسِ «نمای رندرِ قالب» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
    def post(self, request, store_id, tid):
        """POST: یک قالب را با شخصیتِ انتخابی رندر می‌کند (شخصیتِ نیامده ⇒ شخصیتِ اصلی).
        ورودی: request، store_id، tid؛ خروجی: نتیجهٔ _err | نتیجهٔ _nf | bool.
        مدل‌ها: BrandCharacter؛ فراخوانی‌ها: _store، _body، _run، services.primary، _err، _nf.
        """
        store = _store(request, store_id)
        d = _body(request)
        c = BrandCharacter.objects.filter(store=store, pk=d.get("character")).first() if d.get("character") else services.primary(store)
        if c is None:
            return _err("اول یک شخصیتِ دیداری بسازید.")
        if tid not in templates.BY_ID:
            return _nf()
        out, err = _run(templates.render, c, request.user, tid, d)
        return err or _render_response(out)


class UsageView(Base):
    """کلاسِ «نمای مصرف» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id):
        """GET: خلاصهٔ مصرفِ شخصیت در محتوا + فهرستِ استفاده‌های اخیر.
        ورودی: request، store_id؛ خروجی: Response.
        """
        store = _store(request, store_id, write=False)
        return Response({**usage.summary(store), "recent": usage.recent(store)})


def _use(fn):
    """ساختِ نمای POST برای یک «کنشِ استفاده» از شخصیت: fn را در کلاسِ V می‌پیچد و آن را برمی‌گرداند.
    ورودی: fn؛ خروجی: مقدارِ V.
    مدل‌ها: BrandCharacter؛ فراخوانی‌ها: _store، _body، _run، services.primary، _err، Response.
    """
    class V(Base):
        """کلاسِ «v» (زیرکلاسِ Base)؛ متدهای عمومی: post."""
        def post(self, request, store_id):
            """POST: شخصیتِ انتخابی (یا اصلی) را به fn می‌دهد تا خروجی بسازد؛ شخصیتِ نامعتبر ⇒ خطا.
            ورودی: request، store_id؛ خروجی: نتیجهٔ _err | bool.
            مدل‌ها: BrandCharacter؛ فراخوانی‌ها: _store، _body، _run، services.primary، _err،
            Response.
            """
            store = _store(request, store_id)
            d = _body(request)
            c = BrandCharacter.objects.filter(store=store, pk=d.get("character")).first() if d.get("character") else services.primary(store)
            if c is None:
                return _err("اول یک شخصیتِ دیداری بسازید.")
            out, err = _run(fn, c, request.user, d)
            return err or Response(out)

    return V


UseMotionView = _use(lambda c, u, d: usage.motion_scene(c, u, action=str(d.get("action") or "wave"), text=str(d.get("text") or ""), enter=str(d.get("enter") or "left"),
                                                        side=str(d.get("side") or "right"), duration=float(d.get("duration") or 6)))
UseThumbnailView = _use(lambda c, u, d: usage.thumbnail_subject(c, u, pose=str(d.get("pose") or "thumbs_up"), expression=str(d.get("expression") or "happy")))
UseSiteHeroView = _use(lambda c, u, d: usage.site_hero(c, u, project_slug=str(d.get("project_slug") or ""), pose=str(d.get("pose") or "wave")))
UseDirectorView = _use(lambda c, u, d: usage.director_overlay(c, u))


class UseInboxView(Base):
    """کلاسِ «نمای صندوق ورودیِ استفاده از» (زیرکلاسِ Base)؛ متدهای عمومی: get."""
    def get(self, request, store_id):
        """GET: کارتِ «استفاده از شخصیت» برای صندوقِ ورودیِ یکپارچه.
        ورودی: request، store_id؛ خروجی: Response.
        فراخوانی‌ها: Response، access.get_store، usage.inbox_card، _store.
        """
        try:
            store = access.get_store(request.user, store_id, access.CONVERSATIONS, write=False)
        except Exception:  # noqa: BLE001 — اگر دسترسیِ گفت‌وگو نداشت، دسترسیِ محتوا هم کافی است
            store = _store(request, store_id, write=False)
        return Response(usage.inbox_card(store, request.user))
