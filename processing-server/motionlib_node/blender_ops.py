"""عملیاتِ Blender بی‌سر برای «کتابخانهٔ حرکت و مدل» — روی سرورِ پردازش (و برای کارهای کوچک روی سایت).

اجرا:  blender --background --factory-startup --disable-autoexec --python blender_ops.py -- <job.json>
job.json = {"op": ..., "inputs": {نام: مسیر}, "out": پوشهٔ خروجی, "payload": {...}, "limits": {...}}
عملیات:
  selftest       نسخهٔ Blender و افزونه‌های ورودی/خروجی
  ingest_model   مدل (glb/gltf/vrm/fbx/obj/blend) ⇒ وارسی، اسکلت‌گذاریِ خودکار (اگر بی‌اسکلت)، GLBِ نرمال + پیش‌نمایشِ سبک + بندانگشتی + گزارش
  ingest_motion  فایلِ حرکت (fbx/blend) ⇒ کلیپ‌های NM-H22 (هر Action یک کلیپ)
  import_blend   .blend ⇒ مدل‌ها + حرکت‌ها
  export         مدل + کلیپ‌ها ⇒ blend/glb/fbx/roblox (+ بازخوانیِ اعتبارسنج)
  preview        فریم‌های پیش‌نمایشِ یک کلیپ روی یک مدل (PNG؛ مونتاژِ ویدیو با ffmpeg در motionlib_jobs.py)
  thumb          بندانگشتیِ JPEG ِ یک مدلِ GLB (برای مدل‌های کتابخانه؛ کارِ کوچک، روی سایت هم با Blenderِ vendored)
همیشه out/report.json نوشته می‌شود (در خطا: {"error": …}). ریاضیاتِ بازهدف‌گیری از motionlib_core (مشترک با سایت) می‌آید.
امنیت: فایلِ کاربر فقط داده است؛ --disable-autoexec و --factory-startup اسکریپتِ داخلِ blend را اجرا نمی‌کنند.
"""
import json
import math
import os
import re
import shutil
import sys
import traceback

import bpy
import mathutils
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from motionlib_core import bodyshape  # noqa: E402
from motionlib_core.naming import blender_name  # noqa: E402  (نامِ فارسیِ Action حفظ می‌شود)
from motionlib_core import bvh as BVH  # noqa: E402
from motionlib_core import clean, geomcheck, gltf as GLTF, packfmt, pipeline, roblox  # noqa: E402
from motionlib_core import quat as Q  # noqa: E402
from motionlib_core import retarget as R  # noqa: E402
from motionlib_core import skeleton as S  # noqa: E402

PREVIEW_TRIS = 15000
PREVIEW_TEX = 512
NOTES = []


def log(*a):
    """چاپِ لاگ (به stdout؛ motionlib_jobs.py آن را می‌خواند)."""
    print("[motionlib]", *a, flush=True)


# ───────────────────────── ابزارهای پایه

def mq(q):
    """mathutils.Quaternion (w,x,y,z) ⇒ آرایهٔ (x,y,z,w) هستهٔ ما."""
    return np.array([q.x, q.y, q.z, q.w], dtype=np.float64)


def rot_of(m):
    """چرخشِ خالصِ یک ماتریسِ ۴×۴ (مقیاس حذف می‌شود؛ ماتریس‌های مقیاس‌دار مثلِ ریشهٔ ×۱۰۰ی خروجیِ FBX2glTF هم درست کار می‌کنند). خروجی: mathutils.Quaternion."""
    return m.to_3x3().normalized().to_quaternion()


def to_mq(a):
    """آرایهٔ (x,y,z,w) ⇒ mathutils.Quaternion."""
    return mathutils.Quaternion((float(a[3]), float(a[0]), float(a[1]), float(a[2])))


def reset_scene():
    """صحنهٔ خالی (کارخانه بدونِ شیء)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_any(path, ext):
    """فایل را وارد صحنه می‌کند (فقط قالب‌های پشتیبانی‌شده). خطا: RuntimeError."""
    ext = ext.lower().lstrip(".")
    if ext in ("glb", "gltf", "vrm"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == "fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == "obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == "blend":
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    else:
        raise RuntimeError("قالبِ ناشناخته: " + ext)
    strip_import_helpers()


def strip_import_helpers():
    """شیءهای کمکیِ واردکنندهٔ glTF (شکلِ نمایشِ استخوان‌ها در مجموعهٔ glTF_not_exported) را پاک می‌کند تا جزوِ مدل شمرده/خروجی نشوند."""
    for col in list(bpy.data.collections):
        if col.name.startswith("glTF_not_exported"):
            for o in list(col.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(col)
    bpy.context.view_layer.update()        # ماتریس‌های جهانی در حالتِ بی‌سر تا به‌روزرسانی کهنه‌اند؛ بدونِ این، ژستِ بازهدف‌گیری‌شده اشتباه می‌شود


def clear_animations():
    """همهٔ انیمیشن‌های موجودِ صحنه (اکشن‌ها، مسیرهای NLA، animation_data) را پاک می‌کند.

    واردکنندهٔ glTF انیمیشن‌های داخلِ فایل را به‌صورتِ NLA روی آرماتور می‌گذارد؛ اگر پاک نشوند با حرکتِ بازهدف‌گیری‌شدهٔ ما ترکیب می‌شوند
    و ژست را خراب می‌کنند و در خروجی هم می‌مانند."""
    for o in bpy.data.objects:
        if o.animation_data:
            o.animation_data_clear()
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    for o in armatures():
        # واردکنندهٔ glTF ژستِ پیش‌فرضِ گره‌ها را (که با ژستِ bind فرق دارد) روی استخوان‌ها می‌گذارد؛ ژستِ استراحت = همانی
        o.data.pose_position = "POSE"
        for pb in o.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()


def meshes():
    """همهٔ شیءهای مش (بدونِ شیءهای کمکیِ مخفی)."""
    return [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render and not o.name.startswith("Icosphere")]


def armatures():
    """همهٔ آرماتورها."""
    return [o for o in bpy.data.objects if o.type == "ARMATURE"]


def bone_shape_objects():
    """شیءهایی که «شکلِ نمایشِ استخوان» (custom_shape) هستند؛ جزوِ مدل نیستند و نباید خروجی بگیرند."""
    out = set()
    for a in armatures():
        for pb in a.pose.bones:
            if pb.custom_shape is not None:
                out.add(pb.custom_shape)
    return out


def strip_stray_objects():
    """پیش از خروجی، شیءهای کمکیِ بی‌مصرف را پاک می‌کند تا در Blender/رُبلاکس قطعهٔ اضافه نشوند.

    پاک می‌شوند: مش‌های شکلِ استخوان (custom_shape، مثلِ «Icosphere» ِ واردکنندهٔ glTF)، مش‌های مخفی/کمکی که meshes() نمی‌شمارد،
    و Emptyهای بی‌فرزند (برگ‌های «…_end» و «RootNode» که پس از ساختِ اسکلتِ R15 تنها ماندند). خروجی: تعدادِ شیءهای پاک‌شده."""
    keep = set(meshes())
    doomed = set(bone_shape_objects())
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in keep and o.parent is None and not any(md.type == "ARMATURE" for md in o.modifiers):
            doomed.add(o)               # مشِ کمکیِ بی‌والد و بی‌پوست؛ مشِ پوست‌دارِ کاربر (حتی با نامِ Icosphere) دست نمی‌خورد
        elif o.type == "EMPTY" and not o.children:
            doomed.add(o)
    for a in armatures():
        for pb in a.pose.bones:
            if pb.custom_shape in doomed:
                pb.custom_shape = None
    n = 0
    for o in list(doomed):
        try:
            bpy.data.objects.remove(o, do_unlink=True)
            n += 1
        except Exception:  # noqa: BLE001
            pass
    bpy.context.view_layer.update()
    return n


def world_vertices(objs):
    """مختصاتِ جهانیِ همهٔ رأس‌های مش‌ها ⇒ آرایهٔ numpy (N، ۳)."""
    chunks = []
    for o in objs:
        me = o.data
        n = len(me.vertices)
        if not n:
            continue
        co = np.empty(n * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(o.matrix_world, dtype=np.float64)
        chunks.append(co @ M[:3, :3].T + M[:3, 3])
    return np.concatenate(chunks) if chunks else np.zeros((0, 3))


def tri_count(objs):
    """مجموعِ مثلث‌های مش‌ها (بدونِ اعمالِ مادیفایرها)."""
    n = 0
    for o in objs:
        me = o.data
        me.calc_loop_triangles()
        n += len(me.loop_triangles)
    return n


def max_texture_px():
    """بزرگ‌ترین بعدِ بافت‌های بارگذاری‌شده."""
    return max([max(i.size[0], i.size[1]) for i in bpy.data.images if i.size[0] > 0] or [0])


def world_bounds(objs):
    """جعبهٔ مرزیِ جهانیِ شیءها: (min، max) به‌صورتِ mathutils.Vector."""
    pts = []
    for o in objs:
        for c in o.bound_box:
            pts.append(o.matrix_world @ mathutils.Vector(c))
    if not pts:
        return mathutils.Vector((0, 0, 0)), mathutils.Vector((0, 0, 0))
    return (mathutils.Vector((min(p[i] for p in pts) for i in range(3))), mathutils.Vector((max(p[i] for p in pts) for i in range(3))))


def rest_height():
    """قدِ مش‌ها در ژستِ استراحت (آرماتورها موقتاً روی REST) — معیارِ مستقل از اکشنِ فعال. خروجی: float (متر/واحد)."""
    saved = []
    for a in armatures():
        saved.append((a, a.data.pose_position))
        a.data.pose_position = "REST"
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    zs = []
    for o in meshes():
        eo = o.evaluated_get(dg)
        zs += [(eo.matrix_world @ mathutils.Vector(c)).z for c in eo.bound_box]
    for a, pp in saved:
        a.data.pose_position = pp
    return round(float(max(zs) - min(zs)), 3) if zs else 0.0


def rig_from_armature(arm):
    """آرماتور ⇒ (Rig هسته در فضای جهانی، فهرستِ استخوان‌ها به ترتیبِ والد-پیش‌ازفرزند)."""
    bones = sorted(arm.data.bones, key=lambda b: len(b.parent_recursive))
    idx = {b.name: i for i, b in enumerate(bones)}
    mw = arm.matrix_world
    ro = rot_of(mw)
    pos = np.array([list(mw @ b.head_local) for b in bones], dtype=np.float64)
    rot = np.array([mq(ro @ b.matrix_local.to_quaternion()) for b in bones], dtype=np.float64)
    parent = [idx[b.parent.name] if b.parent else -1 for b in bones]
    ends = {}
    has_child = set(p for p in parent if p >= 0)
    for i, b in enumerate(bones):
        if i not in has_child:
            ends[i] = np.array(list(mw.to_3x3() @ (b.tail_local - b.head_local)), dtype=np.float64)
    return R.Rig([b.name for b in bones], parent, pos, rot, ends), bones


def roles_for(rig, bone_map=None):
    """نگاشتِ نقش‌ها: ابتدا bone_map داده‌شده (نامِ NM-H22 ⇒ نامِ استخوان) اگر کامل بود، وگرنه auto_map."""
    names = {n: i for i, n in enumerate(rig.names)}
    if bone_map and all(v in names for v in bone_map.values()) and len(bone_map) >= 15:
        return {k: names[v] for k, v in bone_map.items() if k in S.INDEX}
    return R.auto_map(rig, bone_map or None)


# ───────────────────────── پایش و آمار

def analyse(limits=None):
    """آمارِ صحنهٔ وارد‌شده + نگاشتِ اسکلت. خروجی: dict(summary، armature، bone_map، humanoid، height_m، rig_status، warnings)."""
    ms, ams = meshes(), armatures()
    lo, hi = world_bounds(ms)
    dims = hi - lo
    out = {"summary": {"triangles": tri_count(ms), "vertices": sum(len(o.data.vertices) for o in ms), "meshes": len(ms), "materials": len(bpy.data.materials),
                       "textures": len(bpy.data.images), "bones": sum(len(a.data.bones) for a in ams), "animations": len(bpy.data.actions)},
           "armature": None, "bone_map": None, "humanoid": None, "height_m": round(float(dims.z), 3), "rig_status": "no_rig", "warnings": [], "max_texture_px": max_texture_px()}
    if not ams:
        out["warnings"].append("مدل اسکلت ندارد.")
        out["rig_status"] = "needs_rig"
        return out
    arm = max(ams, key=lambda a: len(a.data.bones))
    out["armature"] = arm.name
    rig, _ = rig_from_armature(arm)
    try:
        roles = R.auto_map(rig)
        W = R.canonical_frame(rig, roles)
        h = float(((rig.pos[roles["head"]] - rig.pos[roles["leftFoot"]]) @ W.T)[1])
        out["bone_map"] = {k: rig.names[v] for k, v in roles.items()}
        out["humanoid"] = {"mapped": len(roles), "missing": [b for b in S.BONES if b not in roles]}
        out["rig_status"] = "humanoid_ok"
        out["height_m"] = round(h * 1.1, 3) if h > 0 else out["height_m"]
    except R.MapError as e:
        out["rig_status"] = "needs_rig"
        out["warnings"].append(str(e))
    return out


# ───────────────────────── اسکلت‌گذاریِ خودکار

def autorig():
    """مدلِ انسان‌نمای بی‌اسکلت (ژستِ T، رو به −Y، Z بالا) را با اسکلتِ NM-H22 و وزنِ خودکار اسکلت‌گذاری می‌کند.

    اسکلت از روی نسبت‌های بدن در جعبهٔ مرزی چیده می‌شود (قد ⇒ مقیاس)؛ برای مش‌های تمیزِ ایستاده در ژستِ T مناسب است.
    خروجی: (arm_obj، روش) — روش: 'heat' | 'envelope'. خطا: RuntimeError.
    """
    ms = meshes()
    if not ms:
        raise RuntimeError("مش برای اسکلت‌گذاری نیست.")
    lo, hi = world_bounds(ms)
    H = hi.z - lo.z
    if H < 0.2:
        raise RuntimeError("اندازهٔ مدل نامعتبر است.")
    s = H / S.HEIGHT
    cx, cy = (lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0

    def P(v):
        """مختصاتِ NM-H22 (x چپ، y بالا، z جلو) ⇒ مختصاتِ Blender (x، −z، y)."""
        return mathutils.Vector((cx + s * v[0], cy - s * v[2], lo.z + s * v[1]))

    bpy.ops.object.select_all(action="DESELECT")
    arm_data = bpy.data.armatures.new("NMH22")
    arm = bpy.data.objects.new("NMH22", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for i, name in enumerate(S.BONES):
        b = arm_data.edit_bones.new(name)
        b.head = P(S.REST_POS[i])
        child = S._DIR_CHILD.get(name)
        tail = S.REST_POS[S.INDEX[child]] if child else S.REST_POS[i] + np.array(S.END_OFFSET.get(name, (0.0, 0.05, 0.0)))
        b.tail = P(tail)
        if (b.tail - b.head).length < 1e-4:
            b.tail = b.head + mathutils.Vector((0, 0, 0.03))
        eb[name] = b
    for i, name in enumerate(S.BONES):
        if S.PARENT[i] >= 0:
            eb[name].parent = eb[S.BONES[S.PARENT[i]]]
    bpy.ops.object.mode_set(mode="OBJECT")
    method = "heat"
    bpy.ops.object.select_all(action="DESELECT")
    for m in ms:
        m.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        if not any(len(m.vertex_groups) for m in ms):
            raise RuntimeError("no weights")
    except Exception:  # noqa: BLE001 — حرارتِ استخوان روی مش‌های ناتمیز شکست می‌خورد
        method = "envelope"
        bpy.ops.object.select_all(action="DESELECT")
        for m in ms:
            m.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type="ARMATURE_ENVELOPE")
    return arm, method


# ───────────────────────── خروجی/پیش‌نمایشِ سبک

def decimate_for_preview(target=PREVIEW_TRIS):
    """مش‌ها را تا حدِ target مثلث سبک می‌کند (Decimate) و بافت‌ها را کوچک می‌کند؛ مش‌های دارای shape-key دست نمی‌خورند."""
    ms = meshes()
    total = tri_count(ms)
    if total > target:
        ratio = max(0.05, target / float(total))
        for o in ms:
            if o.data.shape_keys:
                continue
            bpy.context.view_layer.objects.active = o
            m = o.modifiers.new("PV_DEC", "DECIMATE")
            m.ratio = ratio
            try:
                bpy.ops.object.modifier_move_to_index(modifier="PV_DEC", index=0)
                bpy.ops.object.modifier_apply(modifier="PV_DEC")
            except Exception:  # noqa: BLE001
                o.modifiers.remove(m)
    for img in bpy.data.images:
        try:
            if img.size[0] > PREVIEW_TEX or img.size[1] > PREVIEW_TEX:
                k = PREVIEW_TEX / float(max(img.size))
                img.scale(max(1, int(img.size[0] * k)), max(1, int(img.size[1] * k)))
        except Exception:  # noqa: BLE001
            pass


def export_glb(path, animations=False, preview=False, nla=False):
    """GLB می‌نویسد (با سازگاریِ نسخه‌های Blender)."""
    kw = dict(filepath=path, export_format="GLB", export_apply=False, export_yup=True, export_image_format="JPEG" if preview else "AUTO",
              export_animations=animations)
    if animations:
        kw["export_animation_mode"] = "NLA_TRACKS" if nla else "ACTIONS"
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError:
        for k in ("export_animation_mode", "export_image_format"):
            kw.pop(k, None)
        bpy.ops.export_scene.gltf(**kw)


_ENGINE = {"name": None}


def setup_view(size=256, face_dir=None):
    """دوربین، نور و پس‌زمینه را (یک بار) برای قابِ روبه‌رو/سه‌چهارمِ شخصیت می‌سازد. خروجی: bool (مش بود)."""
    ms = meshes()
    if not ms:
        return False
    lo, hi = world_bounds(ms)
    c = (lo + hi) / 2.0
    h = max(hi.z - lo.z, 0.1)
    scene = bpy.context.scene
    fd = mathutils.Vector(face_dir) if face_dir is not None else mathutils.Vector((0, -1, 0))
    fd.z = 0
    fd = fd.normalized() if fd.length > 1e-6 else mathutils.Vector((0, -1, 0))
    d = mathutils.Matrix.Rotation(math.radians(25), 3, "Z") @ fd
    cam_data = bpy.data.cameras.new("pv_cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("pv_cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = c + d * (h * 1.9)
    cam.location.z = lo.z + h * 0.55
    direction = mathutils.Vector((c.x, c.y, lo.z + h * 0.5)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    sun = bpy.data.objects.new("pv_sun", bpy.data.lights.new("pv_sun", "SUN"))
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(sun)
    scene.world = bpy.data.worlds.new("pv_world")
    scene.world.color = (0.92, 0.92, 0.94)
    scene.render.resolution_x = scene.render.resolution_y = size
    return True


def render_still(path, fmt="JPEG"):
    """یک تصویر رندر می‌کند: Workbench و در صورتِ شکست Cycles (CPU)؛ موتورِ موفق به‌خاطر سپرده می‌شود. خروجی: bool."""
    scene = bpy.context.scene
    scene.render.image_settings.file_format = fmt
    scene.render.filepath = path
    engines = [_ENGINE["name"]] if _ENGINE["name"] else ["BLENDER_WORKBENCH", "CYCLES"]
    for engine in engines:
        try:
            scene.render.engine = engine
            if engine == "BLENDER_WORKBENCH":
                scene.display.shading.light = "STUDIO"
                scene.display.shading.color_type = "MATERIAL"
            else:
                scene.cycles.samples = 10
                scene.cycles.device = "CPU"
                scene.world.use_nodes = True
            bpy.ops.render.render(write_still=True)
            if os.path.isfile(path):
                _ENGINE["name"] = engine
                return True
        except Exception as e:  # noqa: BLE001
            log("render with", engine, "failed:", str(e)[:120])
    return False


def render_thumb(path, size=256, face_dir=None):
    """بندانگشتیِ JPEG از مدل. خروجی: bool."""
    return setup_view(size, face_dir) and render_still(path, "JPEG")


def face_dir_of(arm):
    """جهتِ «جلو»ی شخصیت در فضای جهانی (از قابِ بدن)؛ None اگر معلوم نشد."""
    try:
        rig, _ = rig_from_armature(arm)
        roles = R.auto_map(rig)
        W = R.canonical_frame(rig, roles)
        return tuple(W[2])
    except Exception:  # noqa: BLE001
        return None


# ───────────────────────── ingest_model

def op_ingest_model(job):
    """مدلِ بارگذاری‌شده را وارسی/اسکلت‌گذاری و خروجی‌ها را می‌سازد. خروجی: report dict."""
    out = job["out"]
    ext = job["payload"].get("ext", ".glb")
    src = next(iter(job["inputs"].values()))
    reset_scene()
    import_any(src, ext)
    lim = job.get("limits") or {}
    if tri_count(meshes()) > lim.get("triangles", 300000):
        raise RuntimeError("تعدادِ مثلث‌ها از حدِ مجاز بیشتر است.")
    rep = analyse(lim)
    rep["autorigged"] = False
    if rep["rig_status"] != "humanoid_ok" and job["payload"].get("autorig", True) and not armatures():
        # اول شکل: اسکلتِ انسان فقط روی مشِ انسان‌نما (پیش‌تر روی مکعب هم گذاشته می‌شد و «humanoid_ok» برمی‌گشت)
        shape = bodyshape.humanoid_shape(world_vertices(meshes()), tri_count(meshes()))
        if not shape["ok"]:
            rep["rig_status"] = "not_humanoid"
            rep["shape_check"] = shape
            rep["warnings"].append("شکلِ این مدل انسان‌نما نیست؛ اسکلتِ انسان رویش گذاشته نشد. " + " ".join(shape["reasons"]))
        else:
            try:
                arm, method = autorig()
                rep = analyse(lim)
                rep["autorigged"] = method
                rep["shape_check"] = shape
                rep["warnings"].append("اسکلت به‌صورتِ خودکار (%s) ساخته شد؛ کیفیتِ وزن‌دهی را بررسی کنید." % ("حرارتِ استخوان" if method == "heat" else "پوشش"))
            except Exception as e:  # noqa: BLE001
                rep["shape_check"] = shape
                rep["warnings"].append("اسکلت‌گذاریِ خودکار ممکن نشد: %s" % str(e)[:140])
    arm = bpy.data.objects.get(rep["armature"]) if rep.get("armature") else (armatures() or [None])[0]
    fd = face_dir_of(arm) if arm else None
    full = os.path.join(job.get("node_dir") or out, "model.glb")
    os.makedirs(os.path.dirname(full), exist_ok=True)
    strip_stray_objects()
    export_glb(full, animations=False)
    rep["node_ref"] = full
    decimate_for_preview()
    export_glb(os.path.join(out, "preview.glb"), preview=True)
    rep["preview_tris"] = tri_count(meshes())
    render_thumb(os.path.join(out, "thumb.jpg"), 256, fd)
    return rep


# ───────────────────────── ingest_motion / import_blend

def sample_action(arm, action, fps_scene):
    """یک Action را فریم‌به‌فریم نمونه می‌گیرد و Source (قالبِ BVH) می‌سازد. خروجی: (Source، تعدادِ فریم)."""
    rig, bones = rig_from_armature(arm)
    nb = len(bones)
    f0, f1 = int(action.frame_range[0]), int(action.frame_range[1])
    frames = list(range(f0, f1 + 1))
    if len(frames) < 2:
        return None
    if len(frames) > 20000:
        frames = frames[:20000]
    arm.animation_data_create()
    arm.animation_data.action = action
    sc = bpy.context.scene
    G = np.empty((len(frames), nb, 4))
    head = np.empty((len(frames), nb, 3))
    for fi, f in enumerate(frames):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        for i, b in enumerate(bones):
            pb = arm.pose.bones[b.name]
            m = arm.matrix_world @ pb.matrix
            G[fi, i] = mq(rot_of(m))
            head[fi, i] = list(m.translation)
    G = Q.hemisphere(G)
    parent = rig.parent
    rest_local = np.empty((nb, 4))
    offset = np.zeros((nb, 3))
    rot = np.empty_like(G)
    trans = np.zeros((len(frames), nb, 3))
    for i in range(nb):
        p = parent[i]
        if p < 0:
            rest_local[i] = rig.rot[i]
            offset[i] = rig.pos[i]
            rot[:, i] = G[:, i]
            trans[:, i] = head[:, i]
        else:
            rest_local[i] = Q.mul(Q.conj(rig.rot[p]), rig.rot[i])
            offset[i] = Q.rotate(Q.conj(rig.rot[p]), rig.pos[i] - rig.pos[p])
            rot[:, i] = Q.mul(Q.conj(G[:, p]), G[:, i])
            trans[:, i] = Q.rotate(Q.conj(G[:, p]), head[:, i] - head[:, p])
    src = BVH.Source(names=list(rig.names), parent=list(parent), offset=offset, ends={k: v for k, v in rig.ends.items()}, rot=rot, root_pos=np.zeros((len(frames), 3)),
                     fps=float(fps_scene), rest_rot=rest_local, trans=trans)
    arm.animation_data.action = None
    return src, rig


def clips_from_scene(job, prefix_node=False):
    """همهٔ Actionهای صحنه ⇒ کلیپ‌های NM-H22 (پاک‌سازی با pipeline.finish). خروجی: (فهرستِ ردیف‌ها، رد‌شده‌ها)."""
    out = job["out"]
    sc = bpy.context.scene
    fps = sc.render.fps / (sc.render.fps_base or 1.0)
    ams = armatures()
    rows, skipped = [], []
    if not ams:
        return rows, ["هیچ آرماتوری در فایل نیست."]
    arm = max(ams, key=lambda a: len(a.data.bones))
    acts = [a for a in bpy.data.actions if a.frame_range[1] - a.frame_range[0] >= 1][:12]
    if not acts:
        return rows, ["هیچ انیمیشنی (Action) در فایل نیست."]
    for k, act in enumerate(acts):
        try:
            res = sample_action(arm, act, fps)
            if res is None:
                skipped.append("%s: بسیار کوتاه" % act.name)
                continue
            src, _rig = res
            r = R.to_nmh22(src)
            rot, root, st, loop = pipeline.finish(r["rot"], r["root"], r["fps"], max_sec=30.0, try_loop=bool(job["payload"].get("loop")))
            fn = "clip_%02d.nmclip" % k
            packfmt.save_gz(os.path.join(out, fn), rot, root, 30.0, {"loop": loop, "name": act.name})
            rows.append({"file": fn, "name": act.name, "stats": {"height": st["height"], "root_motion": st["root_motion"], "foot_contact": st["foot_contact"],
                                                                  "foot_slide_cm": st["foot_slide_cm"]}, "loop": loop})
        except Exception as e:  # noqa: BLE001
            skipped.append("%s: %s" % (act.name, str(e)[:100]))
    return rows, skipped


def op_ingest_motion(job):
    """FBX/blend ⇒ کلیپ‌ها."""
    ext = job["payload"].get("ext", ".fbx")
    src = next(iter(job["inputs"].values()))
    reset_scene()
    import_any(src, ext)
    rows, skipped = clips_from_scene(job)
    with open(os.path.join(job["out"], "clips.json"), "w", encoding="utf-8") as fh:
        json.dump({"clips": rows, "skipped": skipped}, fh, ensure_ascii=False)
    return {"clips": len(rows), "skipped": skipped}


def op_import_blend(job):
    """.blend ⇒ مدل(ها) + حرکت‌ها."""
    src = next(iter(job["inputs"].values()))
    reset_scene()
    import_any(src, ".blend")
    rows, skipped = clips_from_scene(job)
    with open(os.path.join(job["out"], "clips.json"), "w", encoding="utf-8") as fh:
        json.dump({"clips": rows, "skipped": skipped}, fh, ensure_ascii=False)
    models = []
    rep = analyse(job.get("limits"))
    if meshes():
        # انیمیشن را از آرماتور بردار تا GLBِ مدل بی‌انیمیشن شود
        for a in armatures():
            if a.animation_data:
                a.animation_data.action = None
        nm = job["payload"].get("name") or "model"
        node_full = os.path.join(job.get("node_dir") or job["out"], "model.glb")
        os.makedirs(os.path.dirname(node_full), exist_ok=True)
        export_glb(node_full, animations=False)
        decimate_for_preview()
        export_glb(os.path.join(job["out"], "model_00.glb"), preview=True)
        models.append({"file": "model_00.glb", "name": nm, "triangles": rep["summary"]["triangles"], "bones": rep["summary"]["bones"], "materials": rep["summary"]["materials"],
                       "height_m": rep["height_m"], "bone_map": rep["bone_map"], "rig_status": rep["rig_status"], "warnings": rep["warnings"], "node_ref": node_full})
    with open(os.path.join(job["out"], "models.json"), "w", encoding="utf-8") as fh:
        json.dump({"models": models}, fh, ensure_ascii=False)
    return {"clips": len(rows), "models": len(models), "skipped": skipped}


# ───────────────────────── اعمالِ کلیپ روی آرماتور (مشترکِ export و preview)

def pose_error(arm, rig, roles, rot, root, act, fps_scene, samples=3):
    """بازهدف‌گیری را در خودِ Blender راستی‌آزمایی می‌کند: جهتِ ران/ساق/بازو/ساعد در ژستِ ارزیابی‌شده با جهتِ کلیپِ NM-H22 (به فضای مدل برده‌شده) مقایسه می‌شود.

    خروجی: dict(max_deg، mean_deg، frames) — خطای بیشینه بر حسبِ درجه روی چند فریمِ نمونه."""
    W = R.canonical_frame(rig, roles)
    grot, gpos = S.fk(rot, root)
    pairs = [("leftUpperArm", "leftLowerArm"), ("leftLowerArm", "leftHand"), ("rightUpperArm", "rightLowerArm"), ("rightLowerArm", "rightHand"),
             ("leftUpperLeg", "leftLowerLeg"), ("leftLowerLeg", "leftFoot"), ("rightUpperLeg", "rightLowerLeg"), ("rightLowerLeg", "rightFoot")]
    pairs = [(a, b) for a, b in pairs if a in roles and b in roles]
    n = rot.shape[0]
    idxs = sorted(set(int(round(x)) for x in np.linspace(0, n - 1, samples)))
    arm.animation_data_create()
    arm.animation_data.action = act
    sc = bpy.context.scene
    ratio = fps_scene / 30.0
    errs = []
    per = {}
    for fi in idxs:
        sc.frame_set(1 + int(round(fi * ratio)))
        bpy.context.view_layer.update()
        for a, b in pairs:
            pa = arm.matrix_world @ arm.pose.bones[rig.names[roles[a]]].head
            pb_ = arm.matrix_world @ arm.pose.bones[rig.names[roles[b]]].head
            v = np.array(list(pb_ - pa))
            e = gpos[fi, S.INDEX[b]] - gpos[fi, S.INDEX[a]]
            e_world = W.T @ e
            if np.linalg.norm(v) < 1e-9 or np.linalg.norm(e_world) < 1e-9:
                continue
            c = float(np.dot(v, e_world) / (np.linalg.norm(v) * np.linalg.norm(e_world)))
            ang = math.degrees(math.acos(max(-1.0, min(1.0, c))))
            errs.append(ang)
            per[a + ">" + b] = round(max(per.get(a + ">" + b, 0.0), ang), 2)
    arm.animation_data.action = None
    return {"max_deg": round(max(errs), 3) if errs else None, "mean_deg": round(sum(errs) / len(errs), 3) if errs else None, "frames": idxs, "pairs": len(pairs),
            "per_pair": per}


def apply_clip(arm, rig, roles, rot, root, name, fps_scene, ascii_only=False):
    """کلیپِ NM-H22 را با بازهدف‌گیری روی آرماتور می‌نشاند و یک Action با نامِ name (فارسی حفظ می‌شود؛ ascii_only برای رُبلاکس) می‌سازد. خروجی: Action."""
    r30, p30 = clean.resample(rot, root, 30.0, fps_scene) if abs(fps_scene - 30.0) > 1e-6 else (rot, root)
    res = R.from_nmh22(r30, p30, rig, roles)
    Gw = res["global_rot"]
    n = Gw.shape[0]
    nb = len(rig.names)
    P = np.empty_like(Gw)
    for i in range(nb):
        p = rig.parent[i]
        Rb = rig.rot[i]
        if p < 0:
            P[:, i] = Q.mul(Q.conj(Rb), Gw[:, i])
        else:
            P[:, i] = Q.mul(Q.mul(Q.mul(Q.conj(Rb), rig.rot[p]), Q.conj(Gw[:, p])), Gw[:, i])
    hips_i = roles["hips"]
    locs = R.solve_locations(rig, roles, res)         # لگن + استخوان‌های جداشده (پای IK) — در فضای جهانی
    sc = arm.matrix_world.to_scale()[0] or 1.0
    arm.animation_data_create()
    act = bpy.data.actions.new(blender_name(name, "motion", ascii_only=ascii_only))
    arm.animation_data.action = act
    bpy.context.scene.render.fps = int(round(fps_scene))
    moved = sorted(set(roles.values()))
    for i in moved:
        pb = arm.pose.bones[rig.names[i]]
        pb.rotation_mode = "QUATERNION"
    for fi in range(n):
        for i in moved:
            pb = arm.pose.bones[rig.names[i]]
            pb.rotation_quaternion = to_mq(P[fi, i])
            pb.keyframe_insert("rotation_quaternion", frame=fi + 1, group=pb.name)
        for i, lc in locs.items():
            pbh = arm.pose.bones[rig.names[i]]
            pbh.location = mathutils.Vector((lc[fi] / sc).tolist())
            pbh.keyframe_insert("location", frame=fi + 1, group=pbh.name)
    act.use_fake_user = True
    for i in moved:
        pb = arm.pose.bones[rig.names[i]]
        pb.rotation_quaternion = (1, 0, 0, 0)
    for i in locs:
        arm.pose.bones[rig.names[i]].location = (0, 0, 0)
    arm.animation_data.action = None
    return act


def push_nla(arm, actions):
    """هر Action را در یک مسیرِ NLAِ جدا می‌گذارد تا خروجی‌گیرها هر کدام را انیمیشنِ جدا ببینند."""
    arm.animation_data_create()
    for act in actions:
        tr = arm.animation_data.nla_tracks.new()
        tr.name = act.name
        tr.strips.new(act.name, 1, act)


def orphan_bones(rig, roles):
    """استخوان‌های «بالادستِ لگن» یا بیرون از بدن (مثلِ Root و Body در مدل‌های Quaternius) که در NM-H22 نقشی ندارند و هیچ جدِ نقش‌داری هم ندارند. خروجی: فهرستِ نام."""
    mapped = set(roles.values())
    return [n for i, n in enumerate(rig.names) if i not in mapped and R._nearest_mapped_ancestor(rig, i, mapped) is None]


def merge_orphan_weights(bone_map=None):
    """پوستِ وصل به استخوان‌های بالادستِ لگن را به خودِ لگن می‌دهد تا همراهِ بدن برود.

    حرکتِ ریشه روی استخوانِ لگن کلید می‌خورد؛ در مدل‌هایی که بخشی از شلوار/کمر به والدِ لگن (Body) وزن دارد آن رأس‌ها در مبدأ جا می‌ماندند و با راه‌رفتن
    یک نیزهٔ کشیده از لگن تا مبدأ درست می‌شد. ژستِ استراحت عوض نمی‌شود. ورودی: bone_map ِ مدل. خروجی: تعدادِ رأس‌های جابه‌جاشده.
    اثرِ جانبی: گروه‌های رأس و قطعه‌های صلبِ آویزان به همان استخوان‌ها عوض می‌شوند."""
    ams = armatures()
    if not ams:
        return 0
    arm = max(ams, key=lambda a: len(a.data.bones))
    rig, _ = rig_from_armature(arm)
    try:
        roles = roles_for(rig, bone_map)
    except R.MapError:
        return 0
    names, hips, n = set(orphan_bones(rig, roles)), rig.names[roles["hips"]], 0
    for o in meshes():
        if o.parent_type == "BONE" and o.parent is arm and o.parent_bone in names:
            mw = o.matrix_world.copy()
            o.parent_bone = hips
            bpy.context.view_layer.update()
            o.matrix_world = mw
        idx = {g.index for g in o.vertex_groups if g.name in names}
        if not idx:
            continue
        add = [(v.index, sum(g.weight for g in v.groups if g.group in idx)) for v in o.data.vertices]
        target = o.vertex_groups.get(hips) or o.vertex_groups.new(name=hips)
        for vi, w in add:
            if w > 0.0:
                target.add([vi], w, "ADD")
                n += 1
        for g in [g for g in o.vertex_groups if g.name in names]:
            o.vertex_groups.remove(g)
    bpy.context.view_layer.update()
    return n


def flat_color(sock, me_colors, depth=0):
    """رنگِ یک ورودیِ شیدر را به «ضریب × بافت» ساده می‌کند. ورودی: سوکت، me_colors {نامِ لایه یا "": میانگینِ رنگِ رأس}. خروجی: ((r،g،b)، تصویر یا None) یا None (ناشناخته)."""
    if not sock.is_linked:
        return tuple(sock.default_value)[:3], None
    nd = sock.links[0].from_node
    if nd.type == "TEX_IMAGE":
        return (1.0, 1.0, 1.0), nd.image
    if nd.type in ("VERTEX_COLOR", "ATTRIBUTE"):
        name = getattr(nd, "layer_name", "") or getattr(nd, "attribute_name", "")
        return me_colors.get(name, me_colors.get("", (1.0, 1.0, 1.0))), None
    if nd.type in ("MIX", "MIX_RGB") and nd.blend_type == "MULTIPLY" and depth < 4:
        ins = [s for s in nd.inputs if s.enabled]
        cols = [s for s in ins if s.type == "RGBA"]
        fac = next((s for s in ins if s.type == "VALUE"), None)
        if len(cols) != 2 or fac is None or fac.is_linked or abs(fac.default_value - 1.0) > 1e-3:
            return None
        a, b = (flat_color(s, me_colors, depth + 1) for s in cols)
        if a is None or b is None or (a[1] and b[1]):
            return None
        return tuple(x * y for x, y in zip(a[0], b[0])), a[1] or b[1]
    return None


def mean_vertex_colors(mat):
    """میانگینِ رنگِ رأسِ گوشه‌هایی که مادهٔ mat را دارند. خروجی: {نامِ لایه: (r،g،b)}؛ کلیدِ "" لایهٔ اول است؛ بی لایه ⇒ {}."""
    acc = {}
    for o in meshes():
        slots = [i for i, s in enumerate(o.material_slots) if s.material is mat]
        me = o.data
        if not slots or not me.color_attributes:
            continue
        faces = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("material_index", faces)
        total = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("loop_total", total)
        pick = np.repeat(np.isin(faces, slots), total)
        for k, at in enumerate(me.color_attributes):
            c = np.empty(len(at.data) * 4, dtype=np.float32)
            at.data.foreach_get("color", c)
            c = c.reshape(-1, 4)[:, :3]
            if at.domain == "POINT":
                vi = np.empty(len(me.loops), dtype=np.int32)
                me.loops.foreach_get("vertex_index", vi)
                c = c[vi]
            for key in ([at.name, ""] if k == 0 else [at.name]):
                acc.setdefault(key, []).append(c[pick])
    return {k: tuple(float(x) for x in np.concatenate(v).mean(0)) for k, v in acc.items() if sum(len(x) for x in v)}


def principled_nodes():
    """(ماده، گرهِ Principled) برای همهٔ موادِ به‌کاررفته روی مش‌ها."""
    used = {s.material for o in meshes() for s in o.material_slots if s.material}
    return [(m, nd) for m in sorted(used, key=lambda x: x.name) if m.use_nodes for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"]


def material_colors():
    """رنگِ پایهٔ سادهٔ هر ماده در صحنه، برای مقایسهٔ منبع و فایل. خروجی: {نام: (r، g، b، بافت دارد؟)}؛ مادهٔ ناشناخته نمی‌آید."""
    out = {}
    for m, nd in principled_nodes():
        c = flat_color(nd.inputs["Base Color"], mean_vertex_colors(m))
        if c:
            out[m.name] = tuple(round(x, 4) for x in c[0]) + (c[1] is not None,)
    return out


def tinted_image(img, rgb):
    """کپیِ یک بافت ضرب‌در رنگِ خطیِ rgb (برای FBX که ضریبِ رنگِ روی بافت ندارد). خروجی: Image ِ بسته‌بندی‌شده."""
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    c = px[:, :3]
    if img.colorspace_settings.name == "sRGB":
        c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * np.array(rgb, dtype=np.float32)
        c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 0.0) ** (1 / 2.4) - 0.055)
    else:
        c = c * np.array(rgb, dtype=np.float32)
    px[:, :3] = np.clip(c, 0.0, 1.0)
    new = bpy.data.images.new(img.name + "_tint", w, h, alpha=True)
    new.colorspace_settings.name = img.colorspace_settings.name
    new.pixels.foreach_set(px.ravel())
    new.pack()
    return new


def simplify_materials_for_fbx():
    """رنگِ پایهٔ هر ماده را به چیزی که FBX می‌فهمد (یک رنگ یا یک بافت) تبدیل می‌کند.

    FBX گرهِ «ضرب» ندارد: کت‌وشلوارِ business_man (رنگِ رأس × رنگِ ماده) در فایل خاکستریِ پیش‌فرض می‌شد. اثرِ جانبی: گره‌های صحنهٔ فعلی عوض می‌شوند
    (پس فقط درست پیش از نوشتنِ FBX). خروجی: نامِ موادِ عوض‌شده."""
    done = []
    for m, nd in principled_nodes():
        sock = nd.inputs["Base Color"]
        if not sock.is_linked or sock.links[0].from_node.type == "TEX_IMAGE":
            continue
        c = flat_color(sock, mean_vertex_colors(m))
        if c is None:
            NOTES.append("رنگِ مادهٔ «%s» در FBX ساده نشد؛ برای رنگِ کامل فایلِ GLB را به کار ببرید." % m.name)
            continue
        rgb, img = c
        tree = m.node_tree
        tree.links.remove(sock.links[0])
        sock.default_value = (*rgb, 1.0)
        if img is not None:
            tex = tree.nodes.new("ShaderNodeTexImage")
            tex.image = img if max(abs(x - 1.0) for x in rgb) < 0.01 else tinted_image(img, rgb)
            tree.links.new(tex.outputs["Color"], sock)
        done.append(m.name)
    return done


def normalize_units():
    """مدل‌هایی که واحدشان متر نیست (قدِ تخمینی > ۲٫۶ یا < ۰٫۵) تا ≈ ۱٫۷۵ متر مقیاس می‌شوند (مقیاسِ شیء روی آرماتور و مش‌های بی‌والد).

    خروجی: ضریبِ اعمال‌شده یا None. ریاضیِ بازهدف‌گیری به واحد حساس نیست؛ این فقط برای قابل‌استفاده‌بودنِ فایلِ خروجی در Blender است."""
    ams = armatures()
    if not ams:
        return None
    arm = max(ams, key=lambda a: len(a.data.bones))
    rig, _ = rig_from_armature(arm)
    try:
        roles = R.auto_map(rig)
        W = R.canonical_frame(rig, roles)
        h = float(((rig.pos[roles["head"]] - rig.pos[roles["leftFoot"]]) @ W.T)[1]) * 1.1
    except R.MapError:
        return None
    if 0.5 <= h <= 2.6 or h <= 0:
        return None
    k = 1.75 / h
    top = arm
    while top.parent is not None:          # واردکنندهٔ glTF آرماتور را زیرِ یک Empty ریشه می‌گذارد؛ ریشه را مقیاس می‌دهیم تا همه با هم بروند
        top = top.parent
    top.scale = tuple(x * k for x in top.scale)
    for o in meshes():
        t = o
        while t.parent is not None:
            t = t.parent
        if t is not top:
            t.scale = tuple(x * k for x in t.scale)
    bpy.context.view_layer.update()
    NOTES.append("مقیاسِ مدل برای واحدِ متر اصلاح شد (×%.4g)." % k)
    return k


def apply_builder(params):
    """پارامترهای سازندهٔ شخصیت: رنگِ مواد (به نقش) و مقیاسِ قد (یکنواخت روی آرماتور)."""
    if not params:
        return
    roles = {"skin": r"^skin(_darker)?$", "hair": r"^(hair|hairbase)$", "eyes": r"^eyes?$", "top": r"^(shirt|suit|dress|jacket|lightjacket|tanktop|white)$",
             "bottom": r"^pants$", "shoes": r"^(shoes|socks|black)$", "accent": r"^(tie|details|tietexture)$"}
    for role, col in (params.get("colors") or {}).items():
        rgb = [int(col[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
        lin = [(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in rgb]
        for mat in bpy.data.materials:
            if re.match(roles.get(role, "$^"), mat.name.split(".")[0].lower()):
                mat.diffuse_color = (*lin, 1.0)
                if mat.use_nodes:
                    for nd in mat.node_tree.nodes:
                        if nd.type == "BSDF_PRINCIPLED":
                            nd.inputs["Base Color"].default_value = (*lin, 1.0)
    hs = float(params.get("height_scale", 1.0) or 1.0)
    if abs(hs - 1.0) > 1e-4:
        for a in armatures():
            a.scale = (hs, hs, hs)
        bpy.context.view_layer.update()


# ───────────────────────── رُبلاکس (R15)

def bake_world(o):
    """جای جهانیِ مش را در خودِ رأس‌ها می‌پزد و مش را بی‌والد و با ماتریسِ همانی می‌گذارد (شکلِ دیده‌شده عوض نمی‌شود).

    لازم است چون در مدل‌های FBX2glTF آرماتور چرخش و مقیاسِ ×۱۰۰ دارد و مش آن را از والد می‌گیرد: «o.parent = None» به‌تنهایی این تبدیل را دور
    می‌ریخت و مش (خوابیده و ۱۰۰ برابر کوچک‌تر) از اسکلتِ R15 که در فضای جهانی ساخته می‌شود جدا می‌افتاد. اثرِ جانبی: دادهٔ مش عوض می‌شود."""
    mw = o.matrix_world.copy()
    if o.data.users > 1:
        o.data = o.data.copy()
    o.parent = None
    o.matrix_parent_inverse = mathutils.Matrix.Identity(4)
    o.data.transform(mw, shape_keys=True)
    if mw.determinant() < 0:
        o.data.flip_normals()
    o.matrix_world = mathutils.Matrix.Identity(4)


def to_r15():
    """مدلِ فعلی را به اسکلتِ سازگار با R15 تبدیل می‌کند: وزن‌ها در ۱۵ گروه ادغام، آرماتورِ ۱۵استخوانی با جای مفصل‌های خودِ مدل.

    خروجی: (arm_r15، rig_r15، roles_r15 {نامِ NM-H22: نمایه}، گزارش). خطا: RuntimeError.
    """
    old = max(armatures(), key=lambda a: len(a.data.bones))
    rig, _ = rig_from_armature(old)
    roles = R.auto_map(rig)
    pos = {n: rig.pos[roles[n]] for n in roles}
    # نگاشتِ استخوان‌های قدیمی ⇒ R15 (تنه/گردن ادغام، فرزندانِ نگاشت‌نشده به نزدیک‌ترین جدِ نگاشته)
    target_of_role = {"hips": "LowerTorso", "spine": "UpperTorso", "chest": "UpperTorso", "upperChest": "UpperTorso", "neck": "Head", "head": "Head",
                      "leftShoulder": "UpperTorso", "rightShoulder": "UpperTorso"}
    for side, sname in (("Left", "left"), ("Right", "right")):
        for part, r in (("UpperArm", "UpperArm"), ("LowerArm", "LowerArm"), ("Hand", "Hand"), ("UpperLeg", "UpperLeg"), ("LowerLeg", "LowerLeg"), ("Foot", "Foot")):
            target_of_role[sname + part] = side + r
        target_of_role[sname + "Toes"] = side + "Foot"
    role_of_idx = {v: k for k, v in roles.items()}
    old_target = {}
    for i, nm in enumerate(rig.names):
        j, tgt = i, None
        while j >= 0:
            if j in role_of_idx and role_of_idx[j] in target_of_role:
                tgt = target_of_role[role_of_idx[j]]
                break
            j = rig.parent[j]
        old_target[nm] = tgt or "LowerTorso"
    # جای مفصل‌ها (استاد یا متر؛ مقیاس بعداً)
    def at(role, fallback=None):
        """جای نقشِ role (یا fallback)."""
        return pos[role] if role in pos else pos[fallback]

    def hand(sname):
        """جای مچ؛ اگر دست در نگاشت نیست (astronaut)، اولین استخوانِ زیرِ ساعد یا نوکِ آن، تا استخوانِ ساعد بی‌طول نماند."""
        if sname + "Hand" in pos:
            return pos[sname + "Hand"]
        j = roles[sname + "LowerArm"]
        cand = [rig.pos[i] for i, p in enumerate(rig.parent) if p == j] + ([rig.pos[j] + rig.ends[j]] if j in rig.ends else [])
        far = max(cand, key=lambda p: float(np.linalg.norm(p - rig.pos[j])), default=rig.pos[j])
        return far if np.linalg.norm(far - rig.pos[j]) > 1e-3 else rig.pos[j] + (rig.pos[j] - pos[sname + "UpperArm"]) * 0.8

    heads = {"LowerTorso": at("hips"), "UpperTorso": at("spine", "hips"), "Head": at("neck", "head")}
    for side, sname in (("Left", "left"), ("Right", "right")):
        heads[side + "UpperArm"] = at(sname + "UpperArm")
        heads[side + "LowerArm"] = at(sname + "LowerArm")
        heads[side + "Hand"] = hand(sname)
        heads[side + "UpperLeg"] = at(sname + "UpperLeg")
        heads[side + "LowerLeg"] = at(sname + "LowerLeg")
        heads[side + "Foot"] = at(sname + "Foot")
    top_head = pos["head"] + (pos["head"] - pos["neck"]) * 0.9 if "neck" in pos else pos["head"] + np.array([0.0, 0.0, 0.2])
    toes = {}
    for side, sname in (("Left", "left"), ("Right", "right")):
        toes[side] = at(sname + "Toes", sname + "Foot") if (sname + "Toes") in pos else pos[sname + "Foot"] + np.array([0, -0.12, -0.03])
    tails = {"LowerTorso": heads["UpperTorso"], "UpperTorso": heads["Head"], "Head": np.array(top_head)}
    for side in ("Left", "Right"):
        tails[side + "UpperArm"] = heads[side + "LowerArm"]
        tails[side + "LowerArm"] = heads[side + "Hand"]
        tails[side + "Hand"] = heads[side + "Hand"] + (heads[side + "Hand"] - heads[side + "LowerArm"]) * 0.35
        tails[side + "UpperLeg"] = heads[side + "LowerLeg"]
        tails[side + "LowerLeg"] = heads[side + "Foot"]
        tails[side + "Foot"] = np.array(toes[side])
    # وزن‌ها: ادغام گروه‌ها
    bpy.context.view_layer.update()
    for o in meshes():
        rigid = old_target.get(o.parent_bone) if o.parent is old and o.parent_type == "BONE" else None      # قطعهٔ صلبِ آویزان به یک استخوان (کلاه، ابزار)
        vg_name = {vg.index: vg.name for vg in o.vertex_groups}
        acc = [dict() for _ in o.data.vertices]
        for v in o.data.vertices:
            for g in v.groups:
                tgt = old_target.get(vg_name.get(g.group), None)
                if tgt:
                    acc[v.index][tgt] = acc[v.index].get(tgt, 0.0) + g.weight
        for vg in list(o.vertex_groups):
            o.vertex_groups.remove(vg)
        groups = {n: o.vertex_groups.new(name=n) for n in roblox.R15_BONES}
        for vi, d in enumerate(acc):
            tot = sum(d.values())
            if tot <= 1e-6:
                groups[rigid or "LowerTorso"].add([vi], 1.0, "REPLACE")          # رأسِ بی‌وزن از اسکلت جا می‌ماند
                continue
            for nme, w in sorted(d.items(), key=lambda kv: -kv[1])[:4]:
                groups[nme].add([vi], w / tot, "REPLACE")
        for m in list(o.modifiers):
            if m.type == "ARMATURE":
                o.modifiers.remove(m)
        bake_world(o)
    # آرماتورِ تازه
    bpy.ops.object.select_all(action="DESELECT")
    ad = bpy.data.armatures.new("R15")
    arm = bpy.data.objects.new("R15Rig", ad)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for nme in roblox.R15_BONES:
        b = ad.edit_bones.new(nme)
        b.head = mathutils.Vector(list(heads[nme]))
        b.tail = mathutils.Vector(list(tails[nme]))
        if (b.tail - b.head).length < 1e-4:
            b.tail = b.head + mathutils.Vector((0, 0, 0.03))
        eb[nme] = b
    for nme, par in roblox.R15_PARENT.items():
        if par:
            eb[nme].parent = eb[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in meshes():
        md = o.modifiers.new("R15", "ARMATURE")
        md.object = arm
        o.parent = arm
        o.matrix_parent_inverse = arm.matrix_world.inverted()
    # حذفِ آرماتورِ قدیمی
    bpy.data.objects.remove(old, do_unlink=True)
    rig2, bones2 = rig_from_armature(arm)
    nm_idx = {n: i for i, n in enumerate(rig2.names)}
    # بالاتنه نقشِ بالاترین مهرهٔ خودِ مدل را می‌گیرد؛ مدلی که upperChest ندارد (man) با upperChest تا ۱۰ درجه از منبع دور می‌شد
    top = next((r for r in ("upperChest", "chest", "spine") if r in roles), "upperChest")
    roles2 = {"hips": nm_idx["LowerTorso"], top: nm_idx["UpperTorso"], "head": nm_idx["Head"]}
    for side, sname in (("Left", "left"), ("Right", "right")):
        for part in ("UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot"):
            roles2[sname + part] = nm_idx[side + part]
    return arm, rig2, roles2


def scale_scene_to_studs(arm, height_studs):
    """مقیاسِ کلِ صحنه تا قدِ آرماتور = height_studs (۱ واحدِ Blender = ۱ استاد). مش‌ها از والد جدا، مقیاس اعمال و دوباره وصل می‌شوند."""
    ms = meshes()
    z = world_vertices(ms)[:, 2]          # از خودِ رأس‌ها؛ bound_box پس از تغییرِ دادهٔ مش تا به‌روزرسانی کهنه است
    k = height_studs / max(float(z.max() - z.min()), 1e-6)
    bpy.ops.object.select_all(action="DESELECT")
    for o in ms:
        o.parent = None
        o.matrix_world = mathutils.Matrix.Scale(k, 4) @ o.matrix_world
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    arm.matrix_world = mathutils.Matrix.Scale(k, 4) @ arm.matrix_world
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for o in ms:
        o.parent = arm
        o.matrix_parent_inverse = arm.matrix_world.inverted()
    bpy.context.view_layer.update()
    return k


# ───────────────────────── export

def load_clips(job):
    """کلیپ‌های NM-Clip ورودی ⇒ [(نام، rot، root، loop)]."""
    out = []
    for c in job["payload"].get("clips", []):
        p = job["inputs"].get(c["file"])
        if not p:
            continue
        rot, root, fps, meta = packfmt.load_gz(p)
        out.append((c.get("name") or c.get("slug") or "motion", rot, root, bool(c.get("loop"))))
    return out


def glb_file_stats(path):
    """شمارشِ مستقیم از JSON ِ فایلِ GLB (بی‌Blender): {file_mesh_nodes، file_triangles، file_empty_roots}.

    file_empty_roots = گره‌های ریشهٔ صحنه که نه مش دارند نه فرزند (قطعهٔ اضافه در رُبلاکس). خطای خواندن ⇒ {file_error}."""
    try:
        with open(path, "rb") as fh:
            g = GLTF.load_bytes(fh.read())
        js = g.js
        nodes = js.get("nodes", [])
        scene = (js.get("scenes") or [{}])[js.get("scene", 0) or 0]
        roots = scene.get("nodes", [])
        return {"file_mesh_nodes": sum(1 for n in nodes if "mesh" in n), "file_triangles": int(GLTF.summary(g)["triangles"]),
                "file_empty_roots": [nodes[i].get("name", str(i)) for i in roots if i < len(nodes) and "mesh" not in nodes[i] and not nodes[i].get("children")]}
    except Exception as e:  # noqa: BLE001
        return {"file_error": str(e)[:160]}


def deformed_vertices():
    """رأس‌های جهانیِ همهٔ مش‌ها پس از اعمالِ پوست (skinning) در وضعیتِ فعلیِ صحنه، به ترتیبِ ثابتِ نامِ شیء. خروجی: آرایهٔ (N، ۳)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    chunks = []
    for o in sorted(meshes(), key=lambda x: x.name):
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        co = np.empty(len(me.vertices) * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        M = np.array(eo.matrix_world, dtype=np.float64)
        chunks.append(co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
        eo.to_mesh_clear()
    return np.concatenate(chunks) if chunks else np.zeros((0, 3))


def rest_vertices():
    """رأس‌های پوست‌دار با آرماتورها در ژستِ استراحت. خروجی: آرایهٔ (N، ۳)."""
    saved = [(a, a.data.pose_position) for a in armatures()]
    for a, _pp in saved:
        a.data.pose_position = "REST"
    v = deformed_vertices()
    for a, pp in saved:
        a.data.pose_position = pp
    bpy.context.view_layer.update()
    return v


def use_action(arm, act):
    """act را تنها حرکتِ فعالِ arm می‌کند (مسیرهای NLA پاک؛ در Blender ≥ ۴٫۴ شیارِ مناسبِ اکشن هم انتخاب می‌شود)."""
    ad = arm.animation_data_create()
    for tr in list(ad.nla_tracks):
        ad.nla_tracks.remove(tr)
    ad.action = act
    if act is not None and getattr(ad, "action_slot", True) is None and len(ad.action_suitable_slots):
        ad.action_slot = ad.action_suitable_slots[0]


#: جای فریم‌های نمونه در طولِ هر حرکت، و حداکثر حرکتی که هندسه‌اش سنجیده می‌شود (زمانِ کار)
CHECK_AT = (0.0, 0.35, 0.7, 1.0)
CHECK_CLIPS = 4


def deformed_edges():
    """یال‌های همهٔ مش‌ها با نمایهٔ رأس به همان ترتیبِ deformed_vertices. خروجی: آرایهٔ (E، ۲)."""
    dg, base, chunks = bpy.context.evaluated_depsgraph_get(), 0, []
    for o in sorted(meshes(), key=lambda x: x.name):
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        e = np.empty(len(me.edges) * 2, dtype=np.int64)
        me.edges.foreach_get("vertices", e)
        chunks.append(e.reshape(-1, 2) + base)
        base += len(me.vertices)
        eo.to_mesh_clear()
    return np.concatenate(chunks) if chunks else np.zeros((0, 2), dtype=np.int64)


#: تعدادِ فریمِ نمونه برای سنجشِ چرخشِ استخوان‌ها (ارزان است؛ مش محاسبه نمی‌شود)
BONE_FRAMES = 16


def sample_bones(arm, act, bone_of):
    """چرخشِ جهانیِ استخوان‌ها در BONE_FRAMES فریمِ یک Action. ورودی: bone_of {نقش: نامِ استخوان}. خروجی: {نقش: آرایهٔ (f،۴)} (استخوانِ ناموجود نمی‌آید)."""
    use_action(arm, act)
    f0, f1 = act.frame_range
    have = {r: arm.pose.bones[n] for r, n in bone_of.items() if n in arm.pose.bones}
    rest = {r: rot_of(arm.matrix_world @ pb.bone.matrix_local).inverted() for r, pb in have.items()}
    out = {r: [] for r in have}
    for t in np.linspace(0.0, 1.0, BONE_FRAMES):
        bpy.context.scene.frame_set(int(round(f0)) + int(round(t * (f1 - f0))))
        bpy.context.view_layer.update()
        for r, pb in have.items():
            out[r].append(mq(rot_of(arm.matrix_world @ pb.matrix) @ rest[r]))
    use_action(arm, None)
    return {r: np.array(v) for r, v in out.items()}


def sample_poses(arm, act):
    """رأس‌های پوست‌دار در فریم‌های CHECK_AT ِ یک Action. خروجی: فهرستِ آرایه‌ها. اثرِ جانبی: حرکتِ فعال را برمی‌دارد."""
    use_action(arm, act)
    f0, f1 = act.frame_range
    out = []
    for t in CHECK_AT:
        bpy.context.scene.frame_set(int(round(f0)) + int(round(t * (f1 - f0))))
        out.append(deformed_vertices())
    use_action(arm, None)
    return out


def reset_pose(arm):
    """ژستِ مانده از آخرین فریمِ آزموده را پاک می‌کند (ژستِ استراحت، فریمِ ۱).

    اگر نماند، قطعه‌های صلبِ آویزان به استخوان (کلاه، ابزارِ دست) در GLB نسبت به ژستِ مانده نوشته می‌شوند و جابه‌جا می‌افتند."""
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()


def geometry_snapshot(arm, acts):
    """هندسهٔ صحنه برای مقایسه: {"rest"، "clips": [ژست‌های نمونه‌ی هر حرکت]، "frames": طولِ هر حرکت}."""
    acts = acts[:CHECK_CLIPS]
    snap = {"rest": rest_vertices(), "clips": [sample_poses(arm, a) for a in acts], "frames": [float(a.frame_range[1] - a.frame_range[0]) for a in acts]}
    reset_pose(arm)
    return snap


def scaled_snapshot(snap, k):
    """همان snapshot با ضریبِ مقیاسِ یکنواختِ k دورِ مبدأ (متر ⇒ استاد)."""
    return dict(snap, rest=snap["rest"] * k, clips=[[p * k for p in c] for c in snap["clips"]])


def source_snapshot(model_path, pl, opts, clips, fps):
    """مرجعِ مستقل: مدلِ منبع را از نو باز می‌کند، حرکت‌ها را روی اسکلتِ خودش می‌نشاند و هندسه‌اش را برمی‌گرداند (بی هیچ گامِ خروجی‌گیری).

    خروجی: geometry_snapshot. اثرِ جانبی: صحنهٔ فعلی پاک می‌شود."""
    load_source(model_path, pl, opts)
    arm = max(armatures(), key=lambda a: len(a.data.bones))
    rig, _ = rig_from_armature(arm)
    roles = roles_for(rig, pl.get("bone_map"))
    acts = [apply_clip(arm, rig, roles, rot, root, name, fps) for name, rot, root, _loop in clips[:CHECK_CLIPS]]
    snap = geometry_snapshot(arm, acts)
    snap["bone_of"] = {r: rig.names[i] for r, i in roles.items()}
    snap["bones"] = [sample_bones(arm, a, snap["bone_of"]) for a in acts]
    snap["colors"] = material_colors()
    snap["parts"] = r15_parts(rig, roles)
    if len(snap["parts"]) != len(snap["rest"]):
        snap["parts"] = None
    reset_pose(arm)
    return snap


#: نقشِ NM-H22 ⇒ قطعهٔ R15 (ترقوه و سه مهره در UpperTorso، گردن در Head، پنجه در Foot)
R15_OF_ROLE = {r: n for n, chain in roblox.R15_FROM_NMH22.items() for r in chain}
R15_OF_ROLE.update(leftShoulder="UpperTorso", rightShoulder="UpperTorso", leftToes="LeftFoot", rightToes="RightFoot")


def r15_owner(rig, roles):
    """قطعهٔ R15 ِ هر استخوانِ مدل: قطعهٔ نزدیک‌ترین جدِ نقش‌دار؛ بی‌جد ⇒ LowerTorso. خروجی: {نامِ استخوان: نامِ قطعه}."""
    role_of = {i: r for r, i in roles.items() if r in R15_OF_ROLE}
    out = {}
    for i, name in enumerate(rig.names):
        j = i
        while j >= 0 and j not in role_of:
            j = rig.parent[j]
        out[name] = R15_OF_ROLE[role_of[j]] if j >= 0 else "LowerTorso"
    return out


def r15_parts(rig, roles, least=0.9):
    """قطعهٔ R15 ِ هر رأس، فقط برای رأس‌هایی که دست‌کم least وزنشان به یک قطعه است (مرزِ مفصل‌ها در R15 کمی فرق دارد). خروجی: آرایهٔ نام ("" = مرزی) به ترتیبِ deformed_vertices."""
    owner, out = r15_owner(rig, roles), []
    for o in sorted(meshes(), key=lambda x: x.name):
        names = {g.index: owner.get(g.name) for g in o.vertex_groups}
        rigid = owner.get(o.parent_bone) if o.parent_type == "BONE" else None
        for v in o.data.vertices:
            acc = {}
            for g in v.groups:
                if names.get(g.group):
                    acc[names[g.group]] = acc.get(names[g.group], 0.0) + g.weight
            tot = sum(acc.values())
            best = max(acc, key=acc.get) if acc else rigid
            out.append(best if best and (not acc or (tot > 0 and acc[best] / tot >= least)) else "")
    return np.array(out, dtype=object).astype(str)


def match_action(name, acts):
    """اکشن‌های خواندهٔ فایل که می‌توانند حرکتِ name باشند (FBX نام را با پیشوندِ آرماتور می‌آورد و می‌بُرد). خروجی: فهرست (بی‌تطبیق ⇒ همه)."""
    exact = [a for a in acts if a.name == name or a.name.split("|")[-1] == name]
    part = [a for a in acts if len(a.name.split("|")[-1]) >= 3 and name.startswith(a.name.split("|")[-1].strip())]
    return exact or part or list(acts)


def check_geometry(expect):
    """هندسهٔ صحنهٔ بازخوانده را با مرجع‌های expect["refs"] می‌سنجد.

    ورودی: expect = {"refs": [(نام، snapshot، حدِ خطا)]، "names": نامِ اکشن‌ها هنگامِ خروجی، "source": snapshot ِ منبع، "bone_of": {نقش: استخوانِ فایل}}.
    جز مقایسه با مرجع‌ها، پارگیِ پوست (بی مرجع)، چرخشِ تک‌تکِ استخوان‌ها و رنگِ مواد هم سنجیده می‌شود. خروجی: dict(ok، reasons، <نامِ مرجع>: سنجه‌ها)."""
    arm = max(armatures(), key=lambda a: len(a.data.bones))
    acts = list(bpy.data.actions)
    for a in armatures():
        a.data.pose_position = "POSE"
    rest = rest_vertices()
    first = expect["refs"][0][1]
    edges = deformed_edges()
    picked, lengths, bones = [], [], []
    for i, name in enumerate(expect["names"][:len(first["clips"])]):
        best = None
        for act in match_action(name, acts):
            length = float(act.frame_range[1] - act.frame_range[0])
            if abs(length - first["frames"][i]) > 1.5:           # حرکتِ کوتاه/بلندشده همان حرکت نیست
                continue
            poses = sample_poses(arm, act)
            g = geomcheck.compare({"rest": first["rest"], "poses": first["clips"][i]}, {"rest": rest, "poses": poses}, expect["refs"][0][2], samples=200)
            key = (g.get("pose_p95_pct", 1e9), g.get("pose_max_pct", 1e9))
            if best is None or key < best[0]:
                best = (key, poses, length, act)
        if best:
            picked.append((i, best[1]))
            lengths.append(best[2])
            bones.append(sample_bones(arm, best[3], expect.get("bone_of") or {}))
    out = {"ok": True, "reasons": [], "motions_checked": len(picked), "frames": lengths}
    for label, snap, tol in expect["refs"]:
        ref = [p for i, _g in picked for p in snap["clips"][i]]
        g = geomcheck.compare({"rest": snap["rest"], "poses": ref, "parts": snap.get("parts")}, {"rest": rest, "poses": [p for _i, ps in picked for p in ps]}, tol)
        if len(picked) < len(first["clips"]):
            g["ok"] = False
            g["reasons"].append("missing_motion")
        out[label] = g
        out["ok"] = out["ok"] and g["ok"]
        out["reasons"] += [x for x in g["reasons"] if x not in out["reasons"]]
    extra = {"torn": geomcheck.torn(rest, [p for _i, ps in picked for p in ps], edges)}
    src = expect.get("source")
    if src:
        want = [{r: v for r, v in src["bones"][i].items() if r in expect["bone_of"]} for i, _g in picked]
        extra["bones"] = geomcheck.compare_bones(want, bones)
        extra["colors"] = geomcheck.compare_colors(src["colors"], material_colors())
    for label, g in extra.items():
        out[label] = g
        out["ok"] = out["ok"] and g["ok"]
        out["reasons"] += [x for x in g["reasons"] if x not in out["reasons"]]
    return out


def place_bone_props(path):
    """قطعه‌های صلبِ آویزان به استخوان را پس از بازخوانیِ GLB سرِ جایی می‌گذارد که خودِ فایل می‌گوید.

    واردکنندهٔ glTF ِ Blender طولِ استخوان‌های خیلی کوتاه (۰٫۰۰۰۱) را عوض می‌کند و قطعهٔ آویزان را جابه‌جا نشان می‌دهد، با این‌که تبدیلِ گره‌ها در فایل
    درست است؛ بی این گام فایلِ سالم رد می‌شد. اگر خودِ فایل غلط باشد این‌جا هم غلط می‌ماند و مقایسه آن را می‌گیرد. اثرِ جانبی: matrix_world ِ قطعه‌ها."""
    props = [o for o in meshes() if o.parent_type == "BONE"]
    if not props:
        return
    with open(path, "rb") as fh:
        nodes = GLTF.load_bytes(fh.read()).js.get("nodes", [])
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}

    def local(n):
        """ماتریسِ محلیِ یک گرهِ glTF."""
        if "matrix" in n:
            m = n["matrix"]
            return mathutils.Matrix([m[r::4] for r in range(4)])
        x, y, z, w = n.get("rotation", (0, 0, 0, 1))
        return mathutils.Matrix.LocRotScale(mathutils.Vector(n.get("translation", (0, 0, 0))), mathutils.Quaternion((w, x, y, z)), mathutils.Vector(n.get("scale", (1, 1, 1))))

    up = mathutils.Matrix.Rotation(math.radians(90), 4, "X")           # محورهای glTF (Y بالا) ⇒ Blender (Z بالا)
    saved = [(a, a.data.pose_position) for a in armatures()]
    for a, _pp in saved:
        a.data.pose_position = "REST"                                   # خروجی در ژستِ استراحت نوشته شده (reset_pose)
    bpy.context.view_layer.update()
    for o in props:
        i = next((k for k, n in enumerate(nodes) if "mesh" in n and n.get("name") == o.name), None)
        if i is None:
            continue
        M = local(nodes[i])
        while i in parent:
            i = parent[i]
            M = local(nodes[i]) @ M
        o.matrix_world = up @ M @ up.inverted()
        bpy.context.view_layer.update()
    for a, pp in saved:
        a.data.pose_position = pp
    bpy.context.view_layer.update()


def validate_reimport(path, fmt, expect):
    """خروجی را در یک Blender تازه دوباره می‌خواند و بررسی می‌کند: اسکلت، حرکت‌ها، مثلث‌ها و جای رأس‌های پوست‌دار در برابرِ مدلِ منبع.

    ورودی: expect = {clips، bone_names، refs، names، fps}؛ refs برای check_geometry (بی آن هندسه سنجیده نمی‌شود). خروجی: dict(format، ok، detail)."""
    try:
        reset_scene()
        bpy.context.scene.render.fps = int(expect.get("fps") or 30)      # glTF زمان را به ثانیه نگه می‌دارد؛ فریم‌ها با همین نرخ برمی‌گردند
        if fmt == "blend":
            bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
        elif fmt in ("glb", "gltf"):
            bpy.ops.import_scene.gltf(filepath=path)
        else:
            bpy.ops.import_scene.fbx(filepath=path)
        strip_import_helpers()
        ams = armatures()
        acts = [a for a in bpy.data.actions]
        det = {"armatures": len(ams), "bones": sum(len(a.data.bones) for a in ams), "actions": len(acts), "triangles": tri_count(meshes())}
        ok = bool(ams) and len(acts) >= expect["clips"] and det["triangles"] > 0
        det["action_names"] = [a.name for a in acts][:20]
        if fmt in ("glb", "gltf"):
            fs = glb_file_stats(path)           # مستقل از واردکنندهٔ Blender (که خودش «Icosphere» ِ شکلِ استخوان را می‌سازد)
            det.update(fs)
            det["triangles_match"] = fs.get("file_triangles") == det["triangles"]
            ok = ok and not fs.get("file_empty_roots")
        if expect.get("bone_names"):
            names = set(b.name for a in ams for b in a.data.bones)
            miss = [n for n in expect["bone_names"] if n not in names]
            det["missing_bones"] = miss
            ok = ok and not miss
        if ams:
            det["height"] = rest_height()
        if ams and expect.get("refs"):
            if fmt in ("glb", "gltf"):
                place_bone_props(path)
            det["geometry"] = check_geometry(expect)
            ok = ok and det["geometry"]["ok"]
        return {"format": fmt, "ok": ok, "detail": det}
    except Exception as e:  # noqa: BLE001
        log("reimport failed:", traceback.format_exc()[-800:])
        return {"format": fmt, "ok": False, "detail": {"error": str(e)[:200]}}


def export_fbx(path, roblox_mode=False):
    """FBX می‌نویسد (اکشن‌های نام‌دار)."""
    kw = dict(filepath=path, use_selection=False, object_types={"ARMATURE", "MESH"}, bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
              bake_anim_simplify_factor=0.0, add_leaf_bones=False, mesh_smooth_type="FACE", path_mode="COPY", embed_textures=True)
    if roblox_mode:
        kw.update(apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", use_armature_deform_only=False)
    try:
        bpy.ops.export_scene.fbx(**kw)
    except TypeError:
        for k in ("embed_textures", "apply_scale_options", "use_armature_deform_only"):
            kw.pop(k, None)
        bpy.ops.export_scene.fbx(**kw)


def load_source(model_path, pl, opts, builder=True):
    """مدلِ منبع را در صحنهٔ خالی باز و برای نشاندنِ حرکت آماده می‌کند (پاک‌کردنِ انیمیشن، پارامترهای سازنده، واحدِ متر). اثرِ جانبی: صحنه نو می‌شود."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=model_path)
    strip_import_helpers()
    clear_animations()
    if builder and opts.get("apply_builder", True) and pl.get("build_params"):
        apply_builder(pl["build_params"])
    normalize_units()
    merge_orphan_weights(pl.get("bone_map"))


def drop_broken(reps, out):
    """فایل‌هایی را که بازخوانی نشدند یا هندسه‌شان با منبع نمی‌خواند از خروجی برمی‌دارد تا فایلِ خراب به دستِ کاربر نرسد.

    ورودی: reps (گزارشِ op_export با checks ِ نهایی)، پوشهٔ خروجی. اثرِ جانبی: حذفِ فایل، reps["failed"]، هشدارِ فارسی؛ checks دست نمی‌خورد."""
    reps["failed"] = []
    for c in reps["checks"]:
        geo = c["detail"].get("geometry")
        if not (c["detail"].get("error") or (geo and not geo["ok"])):
            continue
        reps["failed"].append(c["file"])
        reps["warnings"].append(geomcheck.fail_text(c["file"], geo or {}))
        reps["formats"] = {k: v for k, v in reps["formats"].items() if v != c["file"]}
        p = os.path.join(out, c["file"])
        if os.path.isfile(p):
            os.remove(p)


def op_export(job):
    """مدل + کلیپ‌ها ⇒ فایل‌های خروجی + report.json (با بازخوانی)."""
    pl = job["payload"]
    out = job["out"]
    fmts = pl.get("formats") or ["glb"]
    opts = pl.get("options") or {}
    fps = int(opts.get("fps", 30))
    model_path = job["inputs"].get("model.glb") or pl.get("model_ref")
    if not model_path or not os.path.isfile(model_path):
        raise RuntimeError("فایلِ مدل روی گره پیدا نشد (model_ref).")
    clips = load_clips(job)
    if not clips:
        raise RuntimeError("هیچ حرکتی برای خروجی داده نشد.")
    base = re.sub(r"[^A-Za-z0-9_\-]+", "_", pl.get("model", "model"))[:40]
    reps = {"formats": {}, "checks": [], "warnings": [], "clips": [c[0] for c in clips]}
    src = source_snapshot(model_path, pl, opts, clips, fps)
    for fmt in fmts:
        load_source(model_path, pl, opts, builder=(fmt != "roblox"))       # قدِ رُبلاکس با height_studs تعیین می‌شود
        ams = armatures()
        if not ams:
            raise RuntimeError("مدل اسکلت ندارد.")
        arm = max(ams, key=lambda a: len(a.data.bones))
        stats = analyse()
        rig, _ = rig_from_armature(arm)
        bone_names = None
        if fmt == "roblox":
            arm, rig, roles = to_r15()
            studs = float(opts.get("height_studs", 5.5))
            k = scale_scene_to_studs(arm, studs)
            rig, _ = rig_from_armature(arm)
            bone_names = list(roblox.R15_BONES)
            lims = roblox.check_limits({"triangles": tri_count(meshes()), "bones": len(arm.data.bones), "max_texture_px": max_texture_px(),
                                        "vertices": sum(len(o.data.vertices) for o in meshes())})
            reps["warnings"] += lims
            reps["roblox"] = {"scale_studs_per_unit": round(k, 4), "height_studs": studs, "bones": len(arm.data.bones), "limit_messages": lims,
                              "triangles": tri_count(meshes())}
        else:
            roles = roles_for(rig, pl.get("bone_map"))
        acts = []
        for ci, (name, rot, root, loop) in enumerate(clips):
            # رُبلاکس: نامِ ASCII (Motion_01_…) برای سازگاریِ واردکنندهٔ Studio؛ نامِ فارسی در report.roblox.action_names
            acts.append(apply_clip(arm, rig, roles, rot, root, name, fps, ascii_only=(fmt == "roblox")))
            if fmt == "roblox" and not re.search(r"[A-Za-z0-9]", blender_name(name, "", ascii_only=True)):
                acts[-1].name = "Motion_%02d" % (ci + 1)
        if fmt == "roblox":
            reps["roblox"]["action_names"] = {a.name: c[0] for a, c in zip(acts, clips)}
        try:
            pe = pose_error(arm, rig, roles, clips[0][1], clips[0][2], acts[0], fps)
            reps.setdefault("pose_check", {})[fmt] = pe
            if pe["max_deg"] is not None and pe["max_deg"] > 4.0:
                reps["warnings"].append("خطای ژستِ بازهدف‌گیری در «%s» برابر %.1f درجه است." % (fmt, pe["max_deg"]))
        except Exception as e:  # noqa: BLE001
            reps.setdefault("pose_check", {})[fmt] = {"error": str(e)[:160]}
        reset_pose(arm)
        reps.setdefault("stray_removed", {})[fmt] = strip_stray_objects()
        if fmt == "roblox":
            # دو مرجع: خودِ صحنهٔ R15 پیش از نوشتن (خطای نوشتن/خواندن ≈ ۰) و مدلِ منبعِ هم‌قد (خطای تبدیل به R15)
            z = src["rest"][:, 2]
            refs = [("scene", geometry_snapshot(arm, acts), None),
                    ("source", scaled_snapshot(src, studs / max(float(z.max() - z.min()), 1e-9)), geomcheck.TOL_R15_SOURCE)]
        else:
            refs = [("source", src, None)]
        bone_of = {r: rig.names[i] for r, i in roles.items()}
        bpy.context.scene.frame_start = 1
        bpy.context.scene.frame_end = int(max(a.frame_range[1] for a in acts))
        targets = ["blend", "glb", "fbx"] if fmt == "roblox" else [fmt]
        for t in targets:
            if fmt == "roblox" and t == "blend":
                continue
            if t == "blend":
                p = os.path.join(out, base + ".blend")
                bpy.ops.wm.save_as_mainfile(filepath=p, compress=True)
            elif t == "glb":
                push_nla(arm, acts)
                p = os.path.join(out, base + ("_roblox" if fmt == "roblox" else "") + ".glb")
                export_glb(p, animations=True, nla=True)
                for tr in list(arm.animation_data.nla_tracks):
                    arm.animation_data.nla_tracks.remove(tr)
            else:
                p = os.path.join(out, base + ("_roblox" if fmt == "roblox" else "") + ".fbx")
                simplify_materials_for_fbx()
                export_fbx(p, roblox_mode=(fmt == "roblox"))
            reps["formats"][t if fmt != "roblox" else "roblox_" + t] = os.path.basename(p)
            reps["checks"].append(("pending", p, t, {"clips": len(clips), "bone_names": bone_names, "refs": refs, "names": [a.name for a in acts], "fps": fps,
                                                    "source": src, "bone_of": bone_of}))
    reps["warnings"] += [w for w in NOTES if w not in reps["warnings"]]
    final = []
    for _, p, t, exp in reps["checks"]:
        final.append(dict(validate_reimport(p, t, exp), file=os.path.basename(p)))
    reps["checks"] = final
    reps["ok"] = all(c["ok"] for c in final)
    drop_broken(reps, out)
    return reps


# ───────────────────────── preview

def render_animation(path, nf, fps=12):
    """فریم‌های ۱…nf را مستقیم به mp4 (H264) رندر می‌کند — با ffmpegِ خودِ Blender (بی‌نیاز به ffmpegِ بیرونی)."""
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, nf
    sc.render.fps = fps
    sc.render.image_settings.file_format = "FFMPEG"
    sc.render.ffmpeg.format = "MPEG4"
    sc.render.ffmpeg.codec = "H264"
    sc.render.ffmpeg.constant_rate_factor = "MEDIUM"
    sc.render.filepath = path
    bpy.ops.render.render(animation=True)
    return os.path.isfile(path) or os.path.isfile(path + ".mp4")


def op_preview(job):
    """پیش‌نمایشِ mp4 (۱۲fps، ۳۲۰px، حداکثر ۴ ثانیه) یک یا چند کلیپ روی یک مدل، با بندانگشتیِ JPEG.

    payload.clips: فهرستِ {file، id}؛ ورودی model.glb؛ خروجی: <id>.mp4 و <id>.jpg در out (اگر فقط یک کلیپ: preview.mp4/thumb.jpg).
    """
    pl = job["payload"]
    out = job["out"]
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=job["inputs"]["model.glb"])
    strip_import_helpers()
    clear_animations()
    normalize_units()
    merge_orphan_weights(pl.get("bone_map"))
    arm = max(armatures(), key=lambda a: len(a.data.bones))
    rig, _ = rig_from_armature(arm)
    roles = roles_for(rig, pl.get("bone_map"))
    fd = face_dir_of(arm)
    setup_view(320, fd)
    todo = pl.get("clips") or [{"file": "clip.nmclip", "id": "preview"}]
    done, failed = [], []
    # موتورِ رندر یک بار انتخاب می‌شود (Workbench یا Cycles)
    probe = os.path.join(out, "_probe.jpg")
    render_still(probe, "JPEG")
    if os.path.isfile(probe):
        os.remove(probe)
    for it in todo:
        try:
            path = job["inputs"].get(it["file"]) or it["file"]
            rot, root, fps, meta = packfmt.load_gz(path)
            n = min(rot.shape[0], int(4 * fps))
            rot, root = rot[:n], root[:n].copy()
            root[:, [0, 2]] = root[0, [0, 2]]          # درجا (دوربین ثابت)
            act = apply_clip(arm, rig, roles, rot, root, it["id"], 12.0)
            arm.animation_data.action = act
            nf = int(act.frame_range[1])
            cid = it["id"]
            mp4 = os.path.join(out, ("preview" if len(todo) == 1 else cid) + ".mp4")
            if not render_animation(mp4, nf):
                raise RuntimeError("render failed")
            if os.path.isfile(mp4 + ".mp4") and not os.path.isfile(mp4):
                os.replace(mp4 + ".mp4", mp4)
            bpy.context.scene.frame_set(1 + nf // 3)
            bpy.context.view_layer.update()
            render_still(os.path.join(out, ("thumb" if len(todo) == 1 else cid) + ".jpg"), "JPEG")
            done.append(cid)
            arm.animation_data.action = None
            bpy.data.actions.remove(act)
            for pb in arm.pose.bones:
                pb.rotation_quaternion = (1, 0, 0, 0)
                pb.location = (0, 0, 0)
            sc = bpy.context.scene
            sc.render.image_settings.file_format = "JPEG"
        except Exception as e:  # noqa: BLE001
            failed.append("%s: %s" % (it.get("id"), str(e)[:100]))
    return {"done": done, "failed": failed, "fps": 12, "engine": _ENGINE["name"]}


def op_thumb(job):
    """بندانگشتیِ ۲۵۶×۲۵۶ ِ یک مدل (ورودی: model.glb) در ژستِ استراحت ⇒ out/thumb.jpg. خروجی: {ok، engine}."""
    src = job["inputs"].get("model.glb")
    if not src or not os.path.isfile(src):
        raise RuntimeError("model.glb داده نشد.")
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=src)
    strip_import_helpers()
    clear_animations()
    strip_stray_objects()
    arm = (armatures() or [None])[0]
    fd = face_dir_of(arm) if arm else None
    size = int((job.get("payload") or {}).get("size", 256))
    ok = render_thumb(os.path.join(job["out"], "thumb.jpg"), max(64, min(512, size)), fd)
    return {"ok": bool(ok), "engine": _ENGINE["name"]}


def op_selftest(job):
    """گزارشِ نسخه‌ها و افزونه‌ها."""
    return {"blender": bpy.app.version_string, "numpy": np.__version__, "gltf_importer": hasattr(bpy.ops.import_scene, "gltf"),
            "fbx_importer": hasattr(bpy.ops.import_scene, "fbx"), "gltf_exporter": hasattr(bpy.ops.export_scene, "gltf"),
            "fbx_exporter": hasattr(bpy.ops.export_scene, "fbx"), "core": __import__("motionlib_core").VERSION}


OPS = {"selftest": op_selftest, "ingest_model": op_ingest_model, "ingest_motion": op_ingest_motion, "import_blend": op_import_blend,
       "export": op_export, "preview": op_preview, "thumb": op_thumb}


def main():
    """نقطهٔ ورود: job.json را می‌خواند، عملیات را اجرا می‌کند و report.json را همیشه می‌نویسد."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        print("usage: blender -b --python blender_ops.py -- job.json")
        sys.exit(2)
    with open(argv[0], encoding="utf-8") as fh:
        job = json.load(fh)
    os.makedirs(job["out"], exist_ok=True)
    rpt = {}
    try:
        rpt = OPS[job["op"]](job) or {}
    except Exception as e:  # noqa: BLE001
        rpt = {"error": str(e)[:300], "trace": traceback.format_exc()[-1500:]}
        log("FAILED:", e)
    with open(os.path.join(job["out"], "report.json"), "w", encoding="utf-8") as fh:
        json.dump(rpt, fh, ensure_ascii=False, indent=1, default=str)
    print("MOTIONLIB_DONE")


if __name__ == "__main__":
    main()
