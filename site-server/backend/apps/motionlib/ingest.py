"""بارگذاریِ حرکت و مدل توسطِ کاربر — وارسیِ امن، بازهدف‌گیری و ذخیره.

حرکت:  .bvh و .glb/.gltf (انیمیشن‌های داخلِ فایل) روی خودِ سایت (پایتونِ خالص) پردازش می‌شوند؛ .fbx و .blend
       (و هر چیزِ بزرگ) به سرورِ پردازش (Blender بی‌سر) سپرده می‌شوند و اگر خاموش باشد ماندگار در صف می‌مانند.
مدل:   .glb/.vrm کوچک روی سایت وارسی می‌شود (اسکلت، مثلث، بافت، مجوزِ VRM)؛ بقیه (fbx/obj/blend/بزرگ/بی‌اسکلت) روی گره.
امنیت: فقط JSON/باینریِ glTF خوانده می‌شود، مراجعِ بیرونی رد می‌شوند؛ BVH فقط عدد؛ .blend با --disable-autoexec و --factory-startup باز می‌شود.
سقف‌ها در ``LIMITS`` (قابلِ تغییر با settings.NM_MOTIONLIB_LIMITS).

نمادهای اصلی: LIMITS، IngestError، ingest_motion، ingest_model، analyse_model_bytes، store_clip، clip_label، normalized_height.
"""
from __future__ import annotations

import os
import re
import secrets
import uuid

from django.conf import settings
from django.db import transaction

from . import core, nodejobs, sources, storage
from .models import VIS_PRIVATE, CharacterModel, MotionClip

LIMITS = {
    "motion_bytes": 20 * 1024 * 1024, "model_bytes": 60 * 1024 * 1024, "native_model_bytes": 8 * 1024 * 1024,
    "triangles": 300_000, "bones": 300, "textures": 40, "clips_per_file": 12,
    "clips_per_store": 300, "models_per_store": 40,
}
LIMITS.update(getattr(settings, "NM_MOTIONLIB_LIMITS", {}) or {})

MOTION_EXT = (".bvh", ".glb", ".gltf", ".fbx", ".blend")
NODE_MOTION_EXT = (".fbx", ".blend")
MODEL_EXT = (".glb", ".gltf", ".vrm", ".fbx", ".obj", ".blend")


class IngestError(ValueError):
    """خطای قابلِ نمایش به کاربر (پیامِ فارسی)."""


def _ext(filename: str) -> str:
    """پسوندِ کوچکِ فایل."""
    return os.path.splitext(filename or "")[1].lower()


def _new_slug(prefix: str, name: str) -> str:
    """شناسهٔ یکتا و نادرست‌حدس‌پذیر: <prefix>-<۸ هگز>-<نامِ ASCII>."""
    return "%s-%s-%s" % (prefix, secrets.token_hex(4), storage.safe_slug(name, "item"))[:78]


def action_short_name(action: str) -> str:
    """نامِ کوتاهِ یک action/انیمیشن: پیشوندهای «Armature|…|» حذف (Blender/FBX آن‌ها را می‌افزایند). ورودی/خروجی: متن."""
    return (action or "").split("|")[-1].strip()


def clip_label(user_name: str, action: str, count: int) -> str:
    """نامِ کلیپِ ساخته‌شده از یک فایل.

    ورودی: نامی که کاربر نوشت (ممکن است خالی باشد)، نامِ action در فایل، تعدادِ کلیپ‌های فایل.
    خروجی: اگر کاربر نام داده و فایل یک حرکت دارد ⇒ همان نام؛ چند حرکت ⇒ «نام — نامِ کوتاهِ action»؛ بی‌نام ⇒ نامِ کوتاهِ action یا «حرکت».
    (پیش‌تر برای FBX نامِ کاربر نادیده گرفته می‌شد و «HumanArmature|HumanArmature|Relaxed idle» می‌آمد.)"""
    user_name = (user_name or "").strip()
    short = action_short_name(action)
    if user_name:
        label = user_name if count <= 1 or not short else "%s — %s" % (user_name, short)
    else:
        label = short or "حرکت"
    return label[:160]


def normalized_height(raw: float) -> tuple:
    """قدِ مدل به متر با همان قاعدهٔ خروجیِ Blender (blender_ops.normalize_units): قدِ کمتر از ۰٫۵ یا بیشتر از ۲٫۶ واحد ⇒ واحد متر نیست
    و به ≈۱٫۷۵ متر مقیاس می‌شود. ورودی: قدِ خام (واحدِ فایل). خروجی: (قد به متر، ضریبِ مقیاس)."""
    try:
        raw = float(raw or 0.0)
    except (TypeError, ValueError):
        return 0.0, 1.0
    if raw <= 0:
        return 0.0, 1.0
    if raw > 2.6 or raw < 0.5:
        return 1.75, round(1.75 / raw, 4)
    return round(raw, 3), 1.0


def _check_quota(store, model) -> None:
    """سقفِ تعدادِ دارایی‌های هر فروشگاه."""
    key, limit = ("clips_per_store", LIMITS["clips_per_store"]) if model is MotionClip else ("models_per_store", LIMITS["models_per_store"])
    if model.objects.filter(store=store).count() >= limit:
        raise IngestError("سقفِ تعدادِ %s فروشگاه (%d) پر شده است؛ چند مورد را پاک کنید." % ("حرکت‌های" if model is MotionClip else "مدل‌های", limit))


def store_clip(rot, root, fps_in, *, store, user, name, category="other", tags=None, kind="user", source="user", source_ref="", licence="user-upload",
               attribution="", visibility=VIS_PRIVATE, try_loop=False, node_ref="", max_sec=30.0, lock=True) -> MotionClip:
    """آرایه‌های NM-H22 را پاک‌سازی می‌کند و به‌صورتِ کلیپِ فروشگاه ذخیره می‌کند (فایلِ NM-Clip + بندانگشتی).

    خطا: IngestError (کلیپِ نامعتبر). خروجی: MotionClip.
    """
    from motionlib_core import pipeline
    try:
        rot, root, st, loop = pipeline.finish(rot, root, fps_in, max_sec=max_sec, try_loop=try_loop, lock=lock)
    except pipeline.ClipRejected as e:
        raise IngestError(str(e)) from e
    slug = _new_slug("u%s" % (store.pk if store else "x"), name)
    rel = "clips/%s.nmclip" % slug
    size = storage.write_bytes(rel, core.packfmt.to_bytes_gz(rot, root, pipeline.FPS, {"id": slug, "loop": loop}))
    thumb = ""
    try:
        im = core.stickfig.contact_sheet(rot, root, n=5, size=96, side=False).convert("RGB")
        import io
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=70)
        thumb = "thumbs/%s.jpg" % slug
        storage.write_bytes(thumb, buf.getvalue())
    except Exception:  # noqa: BLE001 — بندانگشتی اختیاری است
        thumb = ""
    return MotionClip.objects.create(
        slug=slug, store=store, owner=user, visibility=visibility, name_fa=name[:160], name_en=name[:160], category=category, tags=tags or [], kind=kind,
        source=source, source_ref=source_ref[:120], licence=licence, attribution=attribution, duration=st["duration"], fps=pipeline.FPS, frames=st["frames"],
        loopable=bool(loop), root_motion=st["root_motion"], foot_contact=st["foot_contact"], stats={k: st[k] for k in st if k in ("height", "foot_slide_cm", "foot_slide_before_cm", "loop_error_cm", "loop_score")},
        file=rel, thumb=thumb, size_bytes=size, node_ref=node_ref, status="ready")


def ingest_motion(data: bytes, filename: str, *, store, user, name: str = "", category: str = "other", visibility: str = VIS_PRIVATE,
                  rest: str = "zero", loop: bool = False, licence_note: str = "") -> dict:
    """حرکتِ بارگذاری‌شده را وارد می‌کند.

    خروجی: {"clips": [MotionClip…], "job": AssetJob|None, "message": str}. خطا: IngestError.
    rest: 'zero' (ژستِ صفرِ BVH) | 'first' (فریمِ اول ژستِ T است؛ مثلِ BVHهای CMU).
    """
    ext = _ext(filename)
    if ext not in MOTION_EXT:
        raise IngestError("قالبِ حرکت پشتیبانی نمی‌شود؛ BVH، GLB/glTF، FBX یا blend بفرستید.")
    if len(data) > LIMITS["motion_bytes"]:
        raise IngestError("فایلِ حرکت بزرگ‌تر از %d مگابایت است." % (LIMITS["motion_bytes"] // 1048576))
    _check_quota(store, MotionClip)
    base = (name or os.path.splitext(os.path.basename(filename))[0] or "حرکت")[:100]
    attribution = "بارگذاریِ کاربر — %s" % (licence_note or sources.USER_UPLOAD_NOTICE)
    if ext in NODE_MOTION_EXT:
        job = nodejobs.submit_motion(store, user, data, filename, name=base, category=category, visibility=visibility, loop=loop)
        return {"clips": [], "job": job, "message": "فایل برای پردازش به سرورِ پردازش سپرده شد؛ اگر روشن نباشد در صف می‌ماند و خودکار انجام می‌شود."}
    made = []
    try:
        if ext == ".bvh":
            try:
                src = core.bvh.parse(data.decode("utf-8", "replace"))
            except core.bvh.BvhError as e:
                raise IngestError(str(e)) from e
            try:
                r = core.retarget.to_nmh22(src, rest_frame=0 if rest == "first" else None, skip_frames=1 if rest == "first" else 0)
            except core.retarget.MapError as e:
                raise IngestError(str(e)) from e
            made.append(store_clip(r["rot"], r["root"], r["fps"], store=store, user=user, name=base, category=category, visibility=visibility,
                                   try_loop=loop, attribution=attribution, source_ref=os.path.basename(filename)))
        else:
            try:
                g = core.gltf.load_bytes(data)
                items = core.gltf.clips(g, fps=30.0)
            except core.gltf.GltfError as e:
                raise IngestError(str(e)) from e
            if not items:
                raise IngestError("این فایل انیمیشن ندارد.")
            for nm, src in items[:LIMITS["clips_per_file"]]:
                try:
                    r = core.retarget.to_nmh22(src)
                    label = clip_label(base, nm, len(items))
                    made.append(store_clip(r["rot"], r["root"], r["fps"], store=store, user=user, name=label, category=category, visibility=visibility,
                                           try_loop=loop, attribution=attribution, source_ref=nm[:100]))
                except (core.retarget.MapError, IngestError):
                    continue
            if not made:
                raise IngestError("اسکلتِ این فایل انسان‌نما به نظر نمی‌رسد (نگاشتِ استخوان‌ها شدنی نبود).")
    except IngestError:
        raise
    except Exception as e:  # noqa: BLE001 — فایلِ خراب نباید ۵۰۰ بدهد
        raise IngestError("خواندنِ فایل ناموفق بود: %s" % str(e)[:120]) from e
    return {"clips": made, "job": None, "message": "%d حرکت ساخته شد." % len(made)}


def analyse_model_bytes(data: bytes, ext: str) -> dict:
    """وارسیِ بومیِ GLB/VRM/glTF: آمار، نگاشتِ استخوان‌ها، مجوزِ VRM و هشدارها (بدونِ اجرای کد).

    خروجی: dict(summary، bone_map|None، humanoid، vrm، warnings، height_m، rig_status). خطا: IngestError.
    """
    try:
        g = core.gltf.load_bytes(data)
        sm = core.gltf.summary(g)
    except core.gltf.GltfError as e:
        raise IngestError(str(e)) from e
    warnings = []
    if sm["triangles"] > LIMITS["triangles"]:
        raise IngestError("مدل بیش از %d مثلث دارد (%d)؛ سبک‌ترش کنید." % (LIMITS["triangles"], sm["triangles"]))
    if sm["bones"] > LIMITS["bones"]:
        raise IngestError("مدل بیش از %d استخوان دارد." % LIMITS["bones"])
    if sm["textures"] > LIMITS["textures"]:
        raise IngestError("تعدادِ بافت‌ها بیش از %d است." % LIMITS["textures"])
    out = {"summary": sm, "bone_map": None, "humanoid": None, "vrm": sm.get("vrm"), "warnings": warnings, "height_m": 0.0, "rig_status": "no_rig"}
    if sm["skins"] == 0:
        warnings.append("مدل اسکلت (skin) ندارد؛ برای حرکت‌دادن باید اسکلت‌گذاری شود (روی سرورِ پردازش، خودکار).")
        out["rig_status"] = "needs_rig"
        return out
    try:
        src, nodes = core.gltf.rig_and_source(g)
        rig, _ = core.retarget.rig_from_bvh(src)
        vrm_map = core.gltf.humanoid_map(g)
        overrides = {k: g.js["nodes"][v].get("name") for k, v in vrm_map.items() if v < len(g.js["nodes"]) and g.js["nodes"][v].get("name") in src.names}
        roles = core.retarget.auto_map(rig, overrides)
        W = core.retarget.canonical_frame(rig, roles)
        h = float(((rig.pos[roles["head"]] - rig.pos[roles["leftFoot"]]) @ W.T)[1])
        out["bone_map"] = {k: rig.names[v] for k, v in roles.items()}
        out["humanoid"] = {"mapped": len(roles), "missing": [b for b in core.skeleton.BONES if b not in roles]}
        out["height_m"] = normalized_height(h * 1.1)[0]
        out["rig_status"] = "humanoid_ok"
    except core.retarget.MapError as e:
        out["rig_status"] = "needs_rig"
        warnings.append(str(e))
    except Exception as e:  # noqa: BLE001
        out["rig_status"] = "needs_rig"
        warnings.append("اسکلت بررسی نشد: %s" % str(e)[:100])
    if sm["vrm"]:
        c = (sm["vrm"].get("commercial") or "")
        if str(c).lower() in ("disallow", "personalnonprofit"):
            warnings.append("مجوزِ VRM استفادهٔ تجاری را محدود کرده است (%s)؛ پیش از استفاده در محصول بررسی کنید." % c)
        if sm["vrm"].get("avatar_permission") in ("onlyAuthor", "onlyAuthorized", "OnlyAuthor", "ExplicitlyLicensedPerson"):
            warnings.append("مجوزِ VRM فقط به نویسنده یا افرادِ مجاز اجازهٔ استفاده می‌دهد.")
    return out


def ingest_model(data: bytes, filename: str, *, store, user, name: str = "", visibility: str = VIS_PRIVATE, autorig: bool = True,
                 licence_note: str = "") -> dict:
    """مدلِ بارگذاری‌شده را وارد می‌کند. خروجی: {"model": CharacterModel، "job": AssetJob|None، "message"}. خطا: IngestError."""
    ext = _ext(filename)
    if ext not in MODEL_EXT:
        raise IngestError("قالبِ مدل پشتیبانی نمی‌شود؛ GLB/glTF، VRM، FBX، OBJ یا blend بفرستید.")
    if len(data) > LIMITS["model_bytes"]:
        raise IngestError("فایلِ مدل بزرگ‌تر از %d مگابایت است." % (LIMITS["model_bytes"] // 1048576))
    _check_quota(store, CharacterModel)
    base = (name or os.path.splitext(os.path.basename(filename))[0] or "مدل")[:100]
    slug = _new_slug("m%s" % store.pk, base)
    native = ext in (".glb", ".gltf", ".vrm") and len(data) <= LIMITS["native_model_bytes"]
    analysis = None
    if ext in (".glb", ".gltf", ".vrm"):
        analysis = analyse_model_bytes(data, ext)
    attribution = "بارگذاریِ کاربر — %s" % (licence_note or sources.USER_UPLOAD_NOTICE)
    vrm = (analysis or {}).get("vrm")
    if vrm:
        attribution = "VRM: %s — %s %s" % (vrm.get("name") or base, vrm.get("author") or "", vrm.get("license_url") or vrm.get("license_name") or "")
    needs_node = (not native) or (analysis and analysis["rig_status"] != "humanoid_ok") or ext not in (".glb", ".gltf", ".vrm")
    with transaction.atomic():
        m = CharacterModel.objects.create(
            slug=slug, store=store, owner=user, visibility=visibility, name_fa=base, name_en=base, kind="uploaded", format=ext.lstrip("."), licence="user-upload",
            attribution=attribution.strip(), source="user", status="processing", rig_status="processing", node_ref="")
    if analysis:
        sm = analysis["summary"]
        m.triangles, m.bones, m.materials, m.textures, m.morph_targets = sm["triangles"], sm["bones"], sm["materials"], sm["textures"], sm["morph_targets"]
        m.bone_map = analysis["bone_map"] or {}
        m.height_m = analysis["height_m"]
        m.report = {"humanoid": analysis["humanoid"], "warnings": analysis["warnings"], "vrm": vrm, "summary": {k: sm[k] for k in ("triangles", "vertices", "bones", "materials", "textures", "animations", "extensions")}}
        m.rig_status = analysis["rig_status"]
    if native and analysis and analysis["rig_status"] == "humanoid_ok":
        m.glb = "models/%s/model.glb" % slug
        m.size_bytes = storage.write_bytes(m.glb, data)
        m.status = "ready"
        m.save()
    else:
        m.save()
    job = None
    if needs_node:
        job = nodejobs.submit_model(m, store, user, data, filename, autorig=autorig)
        if m.status != "ready":
            m.status = "processing"
            m.save(update_fields=["status"])
    msg = "مدل آماده است." if m.status == "ready" else "مدل برای وارسی/اسکلت‌گذاری به سرورِ پردازش سپرده شد؛ اگر خاموش باشد در صف می‌ماند."
    return {"model": m, "job": job, "message": msg}


def delete_clip(c: MotionClip) -> None:
    """کلیپ و فایل‌هایش را پاک می‌کند."""
    for rel in (c.file, c.thumb, c.preview):
        if rel:
            storage.remove(rel)
    c.delete()


def delete_model(m: CharacterModel) -> None:
    """مدل و فایل‌هایش را پاک می‌کند؛ پوشهٔ خودِ مدل (models/<slug>/) هم اگر خالی بماند حذف می‌شود (پیش‌تر پوشهٔ خالی می‌ماند)."""
    for rel in (m.glb, m.thumb):
        if rel:
            storage.remove(rel)
    storage.remove_empty_dir("models/%s" % m.slug)
    m.delete()


def store_prepared_clip(blob: bytes, stats: dict, *, store, user, name, category="other", visibility=VIS_PRIVATE, node_ref="", licence_note="") -> MotionClip:
    """کلیپِ آماده‌شده روی گره (NM-Clip فشرده) را بدونِ پردازشِ دوباره ذخیره می‌کند؛ پیش از ذخیره اعتبارسنجی می‌شود.

    خطا: IngestError (کلیپِ خراب یا ناسازگار).
    """
    try:
        rot, root, fps, meta = core.packfmt.from_bytes_gz(blob)
    except core.packfmt.PackError as e:
        raise IngestError(str(e)) from e
    _check_quota(store, MotionClip)
    label = (stats.get("name") or name)[:160]
    slug = _new_slug("u%s" % (store.pk if store else "x"), label)
    rel = "clips/%s.nmclip" % slug
    size = storage.write_bytes(rel, blob)
    thumb = ""
    try:
        import io
        buf = io.BytesIO()
        core.stickfig.contact_sheet(rot, root, n=5, size=96, side=False).convert("RGB").save(buf, "JPEG", quality=70)
        thumb = "thumbs/%s.jpg" % slug
        storage.write_bytes(thumb, buf.getvalue())
    except Exception:  # noqa: BLE001
        thumb = ""
    st = stats.get("stats") or {}
    return MotionClip.objects.create(
        slug=slug, store=store, owner=user, visibility=visibility, name_fa=label, name_en=label, category=category if category else "other", tags=[], kind="user",
        source="user", source_ref=(stats.get("name") or "")[:120], licence="user-upload", attribution="بارگذاریِ کاربر — %s" % (licence_note or sources.USER_UPLOAD_NOTICE),
        duration=round((rot.shape[0] - 1) / fps, 3), fps=fps, frames=int(rot.shape[0]), loopable=bool(meta.get("loop")),
        root_motion=st.get("root_motion", {}), foot_contact=st.get("foot_contact", {}), stats={k: st[k] for k in st if k in ("height", "foot_slide_cm")},
        file=rel, thumb=thumb, size_bytes=size, node_ref=node_ref, status="ready")


def store_model_from_node(glb: bytes, info: dict, *, store, user, visibility=VIS_PRIVATE) -> CharacterModel:
    """مدلِ برگشتی از import_blend (GLB سبک + فراداده) را ذخیره می‌کند."""
    _check_quota(store, CharacterModel)
    name = (info.get("name") or "مدل")[:100]
    slug = _new_slug("m%s" % store.pk, name)
    rel = "models/%s/model.glb" % slug
    size = storage.write_bytes(rel, glb)
    return CharacterModel.objects.create(
        slug=slug, store=store, owner=user, visibility=visibility, name_fa=name, name_en=name, kind="uploaded", format="blend", licence="user-upload",
        attribution="بارگذاریِ کاربر (.blend) — %s" % sources.USER_UPLOAD_NOTICE, source="user", triangles=int(info.get("triangles", 0)),
        bones=int(info.get("bones", 0)), materials=int(info.get("materials", 0)), height_m=float(info.get("height_m", 0) or 0), bone_map=info.get("bone_map") or {},
        rig_status=info.get("rig_status", "humanoid_ok" if info.get("bone_map") else "no_rig"), report={"warnings": info.get("warnings", [])}, glb=rel, size_bytes=size,
        node_ref=info.get("node_ref", ""), status="ready")
