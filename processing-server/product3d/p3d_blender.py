# -*- coding: utf-8 -*-
"""مرحلهٔ Blender (بی‌سر، headless) برای «مدل سه‌بعدی از عکس محصول»: پاک‌سازی، مقیاس، LOD، UV، پختنِ بافت، خروجی‌ها، صحنهٔ استودیو، رندر.

اجرا (فقط توسطِ p3d_pipeline؛ دستی هم می‌شود):
    blender -b --factory-startup -P p3d_blender.py -- <stage> <job.json>

چهار مرحله، هر کدام یک فرایندِ Blenderِ تازه (حافظه آزاد می‌شود و هر مرحله جدا قابلِ تکرار است):
  build   مش ورودیِ هوش مصنوعی (PLY جهت‌یافته) ← پاک‌سازی (تکه‌های شناور، سوراخ‌ها، نرمال‌ها، هموارسازی) ← مقیاس به اندازهٔ واقعی ←
          LOD ها (decimate) ← UV ← پختنِ بافتِ آلبیدو (رنگِ رأس + عکس‌های تصویرشده) و نرمال‌مپ از مشِ پرجزئیات روی LOD ← متریالِ PBR ←
          خروجی‌های .glb .fbx .usdz .obj و .blend ← build.json + qc_mesh.npz
  render  .blend ← صحنهٔ استودیو ← ۴ زاویه (JPG) + قهرمان با آلفا (PNG) + فریم‌های چرخان (PNG)
  encode  فریم‌های PNG ← MP4 (H.264) با ویرایشگرِ توالیِ خودِ Blender (بی‌نیاز به ffmpeg بیرونی)
  validate هر خروجی (glb، fbx، usdz، obj، blend) را در صحنهٔ تازه دوباره وارد می‌کند و ابعاد/مثلث/متریال/UV را می‌سنجد

هر مرحله خطِ «P3D_PROGRESS <کسر> <پیام>» و در پایان «P3D_RESULT {json}» یا «P3D_ERROR {json}» چاپ می‌کند.

Blender stage script of the product-photo-to-3D pipeline: cleanup, real-world scale, LODs, UVs, texture bake, exports, studio scene, renders.
Blender 4.2-4.5 (tested on 4.5 LTS). numpy comes with Blender.
"""
import json
import math
import os
import sys
import time
import traceback

import bpy
import bmesh
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import p3d_mesh as M  # noqa: E402

#: پیش‌تنظیمِ متریالِ فیزیکی: (زبری، فلزی‌بودن، شفافیت)
MATERIALS = {
    "plastic": (0.45, 0.0, 0.0), "metal": (0.30, 1.0, 0.0), "rubber": (0.85, 0.0, 0.0), "wood": (0.60, 0.0, 0.0),
    "fabric": (0.90, 0.0, 0.0), "glass": (0.06, 0.0, 0.85), "ceramic": (0.20, 0.0, 0.0), "paper": (0.90, 0.0, 0.0),
    "leather": (0.55, 0.0, 0.0), "foam": (0.80, 0.0, 0.0),
}
#: کمینهٔ بُعدِ پیش‌فرض وقتی اندازهٔ واقعی نداریم: بلندترین ضلع این‌قدر متر می‌شود (برآوردی؛ QC هشدار می‌دهد)
DEFAULT_LONGEST_M = 0.20


# ────────────────────────────────────────────────────────── ابزارهای عمومی

def progress(frac, msg):
    """پیشرفتِ مرحله را برای فرایندِ والد چاپ می‌کند (P3D_PROGRESS). ورودی: frac ۰..۱، msg."""
    print("P3D_PROGRESS %.3f %s" % (max(0.0, min(1.0, frac)), msg), flush=True)


def enable_io_addons():
    """افزونه‌های ورودی/خروجیِ glTF و FBX را روشن می‌کند (بعضی نسخه‌ها پیش‌فرض خاموش‌اند). اثر جانبی: فعال‌سازیِ افزونه."""
    import addon_utils
    for name in ("io_scene_gltf2", "io_scene_fbx"):
        try:
            addon_utils.enable(name, default_set=False, persistent=False)
        except Exception:  # noqa: BLE001 - اگر نبود، خروجیِ همان قالب خطا می‌دهد و بقیه ادامه می‌یابند
            pass


def fresh_scene():
    """صحنهٔ خالیِ تازه (بدونِ مکعبِ پیش‌فرض)، واحد: متر. اثر جانبی: پاک‌کردنِ همهٔ دادهٔ Blender."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def select_only(obj):
    """فقط obj را انتخاب و فعال می‌کند. ورودی: obj."""
    for o in bpy.context.view_layer.objects:
        if o is not None:
            o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def mesh_arrays(obj, world=False):
    """رأس‌ها (N×3 float64) و وجه‌های مثلثیِ مشِ obj را برمی‌گرداند. ورودی: obj، world (اعمالِ ماتریسِ جهان). خروجی: (verts، faces)."""
    me = obj.data
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    if world:
        m = np.array(obj.matrix_world)
        v = v @ m[:3, :3].T + m[:3, 3]
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", t)
    return v, t.reshape(-1, 3)


def tri_count(obj):
    """تعدادِ مثلث‌های obj (پس از triangulate). ورودی: obj. خروجی: int."""
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


# ────────────────────────────────────────────────────────── ورودی و پاک‌سازی

def import_mesh(path):
    """مشِ ورودی (PLY/OBJ/GLB) را وارد می‌کند و اگر چند شیء بود یکی می‌کند. ورودی: path. خروجی: شیء."""
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    else:
        raise RuntimeError("unsupported mesh format %s" % ext)
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if not new:
        raise RuntimeError("the mesh file holds no mesh")
    if len(new) > 1:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in new:
            o.select_set(True)
        bpy.context.view_layer.objects.active = new[0]
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active if len(new) > 1 else new[0]
    obj.name = "NM_source"
    select_only(obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def drop_floaters(obj, keep_ratio=0.03):
    """تکه‌های جدا و کوچک (شناورها و ذرّه‌های نویز) را حذف می‌کند: هر تکه‌ای که کمتر از keep_ratio بزرگ‌ترین تکه وجه دارد. خروجی: (تکه‌های حذف‌شده، تکه‌های مانده)."""
    v, f = mesh_arrays(obj)
    lab = M.component_labels(f, len(v))
    fl = lab[f[:, 0]]
    ids, cnt = np.unique(fl, return_counts=True)
    if len(ids) <= 1:
        return 0, int(len(ids))
    big = cnt.max()
    keep = set(ids[cnt >= keep_ratio * big].tolist())
    kill = [i for i in range(len(v)) if lab[i] not in keep]
    if not kill:
        return 0, len(keep)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in kill], context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    return len(ids) - len(keep), len(keep)


def clean_mesh(obj, diag, max_hole_edges=24, smooth_iter=2):
    """پاک‌سازیِ مش با bmesh: جوشِ رأس‌های نزدیک، وجهِ تباهیده، پرکردنِ سوراخ‌های کوچک، نرمال‌های رو به بیرون، هموارسازیِ ملایم.

    ورودی: obj، diag (قطرِ جعبهٔ مرزی)، max_hole_edges (بزرگ‌ترین سوراخ، برحسبِ لبه)، smooth_iter (دفعاتِ هموارسازی؛ ۰ = هیچ).
    خروجی: dict آمارِ پاک‌سازی. اثر جانبی: تغییرِ مشِ obj.
    """
    st = {}
    st["floaters_removed"], st["parts_kept"] = drop_floaters(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    n0 = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=diag * 1e-5)
    st["verts_merged"] = n0 - len(bm.verts)
    bmesh.ops.dissolve_degenerate(bm, dist=diag * 1e-6, edges=bm.edges)
    bm.edges.ensure_lookup_table()
    bad = [e for e in bm.edges if len(e.link_faces) == 0]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context="EDGES")
    boundary = [e for e in bm.edges if e.is_boundary]
    st["boundary_before"] = len(boundary)
    if boundary:
        try:
            res = bmesh.ops.holes_fill(bm, edges=boundary, sides=int(max_hole_edges))
            st["holes_filled"] = len(res.get("faces", []))
        except Exception:  # noqa: BLE001 - پرنشدنِ سوراخ نباید کارِ کل را بخواباند
            st["holes_filled"] = 0
    else:
        st["holes_filled"] = 0
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for _ in range(int(smooth_iter)):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    st["boundary_after"] = len([e for e in bm.edges if e.is_boundary])
    st["nonmanifold_after"] = len([e for e in bm.edges if not e.is_manifold and not e.is_boundary])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return st


def srgb_to_linear(c):
    """یک مؤلفهٔ رنگِ sRGB (۰..۱) ⇐ خطی. گره‌های Blender رنگِ خطی می‌خواهند؛ رنگِ عکس sRGB است: مشکیِ ۴۶/۲۵۵ اگر تبدیل نشود خاکستریِ ۱۱۸ دیده می‌شود."""
    c = min(max(float(c), 0.0), 1.0)
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def point_colors(obj):
    """رنگِ خطیِ رأس‌ها (N×4 float32) از ویژگیِ «Col»، یا None اگر رنگِ رأسی ندارد. ورودی: شیء. بی اثرِ جانبی."""
    at = obj.data.color_attributes.get("Col")
    if at is None or at.domain != "POINT" or len(at.data) != len(obj.data.vertices):
        return None
    c = np.empty(len(at.data) * 4, dtype=np.float32)
    at.data.foreach_get("color", c)
    return c.reshape(-1, 4)


def carry_colors(obj, old_verts, old_colors):
    """رنگِ مشِ قبلی را روی مشِ بازسازی‌شده می‌گذارد (هر رأسِ تازه رنگِ نزدیک‌ترین رأسِ قبلی). ورودی: شیء، رأس‌ها و رنگ‌های قبلی. خروجی: True.

    پیش‌تر رنگ با بازسازی دور ریخته می‌شد و پهلو و پشتِ مدل یک رنگِ یکدستِ اشتباه می‌گرفت (آبپاشِ مشکیِ ABAone با هالهٔ سفید، ۱۴۰۵/۱۰/۰۵)."""
    from mathutils import kdtree
    tree = kdtree.KDTree(len(old_verts))
    for i, p in enumerate(old_verts):
        tree.insert(p, i)
    tree.balance()
    new, _f = mesh_arrays(obj)
    near = np.fromiter((tree.find(p)[1] for p in new), dtype=np.int64, count=len(new))
    for a in list(obj.data.color_attributes):
        obj.data.color_attributes.remove(a)
    at = obj.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    at.data.foreach_set("color", old_colors[near].astype(np.float32).ravel())
    return True


def remesh_voxel(obj, diag, divisions=220):
    """بازسازیِ یکدستِ مش با Remesh (voxel): مشِ خراب (لبهٔ ناجور، تکه‌تکه) را به یک سطحِ بستهٔ تمیز تبدیل می‌کند. رنگِ رأس‌ها از بین می‌رود
    (carry_colors برشان می‌گرداند). ورودی: شیء، قطرِ جعبه، تعدادِ تقسیم. خروجی: اندازهٔ voxel. اثر جانبی: تغییرِ مشِ شیء."""
    voxel = max(diag / float(divisions), 1e-6)
    md = obj.modifiers.new("nm_remesh", "REMESH")
    md.mode = "VOXEL"
    md.voxel_size = voxel
    md.use_smooth_shade = True
    select_only(obj)
    bpy.ops.object.modifier_apply(modifier=md.name)
    return voxel


def attach_projection(obj, photos, fallback_rgb):
    """برای هر عکسِ قابل‌اعتماد دو ویژگیِ رأسی می‌گذارد: puv_i (UV ِ تصویر) و pw_i (وزنِ نرمال‌شدهٔ دید؛ جای نادیده صفر).

    وزن‌ها در numpy حساب می‌شوند تا گرافِ گره‌ها در Blender ساده بماند:  رنگ = Σ a_i·رنگِ_i + (۱ − Σ a_i)·پایه، با a_i = pw_i·شفافیتِ عکس.
    ورودی: obj، photos (فهرستِ {cut, prm, yaw})، fallback_rgb (رنگِ پایه اگر رأس‌رنگ نیست). اثر جانبی: ساختنِ attribute ها. خروجی: تعدادِ عکس‌های استفاده‌شده.
    """
    me = obj.data
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    nrm = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertex_normals.foreach_get("vector", nrm)
    nrm = nrm.reshape(-1, 3)
    ws = []
    faces = mesh_arrays(obj)[1]
    for i, ph in enumerate(photos):
        uv = M.project_uv(v, ph["prm"])
        w = M.photo_weights(v, nrm, faces, ph["prm"]) * float(ph.get("weight", 1.0))
        ws.append(w)
        a = me.attributes.new("puv_%d" % i, "FLOAT2", "POINT")
        a.data.foreach_set("vector", uv.astype(np.float32).ravel())
    base = 0.06 if photos else 1.0
    tot = base + (np.sum(ws, axis=0) if ws else 0.0)
    for i, w in enumerate(ws):
        a = me.attributes.new("pw_%d" % i, "FLOAT", "POINT")
        a.data.foreach_set("value", (w / tot).astype(np.float32))
    return len(photos)


# ────────────────────────────────────────────────────────── گره‌های متریال

def _node(nt, kind, x, y, **props):
    """یک گره به درختِ متریال اضافه می‌کند. ورودی: nt، نوعِ گره، مختصاتِ نمایشی، ویژگی‌ها. خروجی: گره."""
    n = nt.nodes.new(kind)
    n.location = (x, y)
    for k, val in props.items():
        setattr(n, k, val)
    return n


def make_bake_source_material(name, photos, has_vcol, fallback_rgb):
    """متریالِ منبعِ پخت (Emission): رنگِ پایه (رأس‌رنگ یا ثابت) + عکس‌های تصویرشده با وزنِ هر رأس.

    ورودی: name، photos (فهرستِ {cut})، has_vcol (آیا ویژگیِ رنگ 'Col' دارد)، fallback_rgb (۰..۱). خروجی: Material.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = _node(nt, "ShaderNodeOutputMaterial", 1200, 0)
    em = _node(nt, "ShaderNodeEmission", 1000, 0)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    if has_vcol:
        base = _node(nt, "ShaderNodeAttribute", -200, 400, attribute_type="GEOMETRY", attribute_name="Col")
        base_col = base.outputs["Color"]
    else:
        rgb = _node(nt, "ShaderNodeRGB", -200, 400)
        rgb.outputs[0].default_value = (fallback_rgb[0], fallback_rgb[1], fallback_rgb[2], 1.0)
        base_col = rgb.outputs[0]
    acc = _node(nt, "ShaderNodeVectorMath", 100, 300, operation="SCALE")
    nt.links.new(base_col, acc.inputs[0])
    acc.inputs["Scale"].default_value = 1.0
    cur = acc.outputs["Vector"]
    # سهمِ پایه = ۱ منهای سهمی که عکس‌ها واقعاً پر کردند. با وزنِ ثابتِ پیشین (pw_base)، هرجا رأس بیرونِ لبهٔ عکس می‌افتاد رنگ تقریباً سیاه می‌شد
    # (لبهٔ دستهٔ زردِ شیر، ۱۴۰۵/۱۰/۰۵).
    left = _node(nt, "ShaderNodeMath", -60, 260, operation="SUBTRACT", use_clamp=True) if photos else None
    covered = None
    for i, ph in enumerate(photos):
        y = 100 - i * 320
        uv = _node(nt, "ShaderNodeAttribute", -400, y, attribute_type="GEOMETRY", attribute_name="puv_%d" % i)
        tex = _node(nt, "ShaderNodeTexImage", -150, y, interpolation="Cubic", extension="CLIP")
        tex.image = bpy.data.images.load(ph["cut"], check_existing=True)
        tex.image.alpha_mode = "STRAIGHT"
        nt.links.new(uv.outputs["Vector"], tex.inputs["Vector"])
        w = _node(nt, "ShaderNodeAttribute", -150, y - 160, attribute_type="GEOMETRY", attribute_name="pw_%d" % i)
        wa = _node(nt, "ShaderNodeMath", 100, y - 160, operation="MULTIPLY")
        nt.links.new(w.outputs["Fac"], wa.inputs[0])
        nt.links.new(tex.outputs["Alpha"], wa.inputs[1])
        if covered is None:
            covered = wa.outputs["Value"]
        else:
            plus = _node(nt, "ShaderNodeMath", 220, y - 160, operation="ADD")
            nt.links.new(covered, plus.inputs[0])
            nt.links.new(wa.outputs["Value"], plus.inputs[1])
            covered = plus.outputs["Value"]
        sc = _node(nt, "ShaderNodeVectorMath", 350, y, operation="SCALE")
        nt.links.new(tex.outputs["Color"], sc.inputs[0])
        nt.links.new(wa.outputs["Value"], sc.inputs["Scale"])
        add = _node(nt, "ShaderNodeVectorMath", 600 + i * 40, 300 - i * 20, operation="ADD")
        nt.links.new(cur, add.inputs[0])
        nt.links.new(sc.outputs["Vector"], add.inputs[1])
        cur = add.outputs["Vector"]
    if left is not None:
        left.inputs[0].default_value = 1.0
        nt.links.new(covered, left.inputs[1])
        nt.links.new(left.outputs["Value"], acc.inputs["Scale"])
    nt.links.new(cur, em.inputs["Color"])
    return mat


def make_target_material(name, image, normal_image=None, normal_strength=0.5):
    """متریالِ هدفِ پخت: یک گرهٔ تصویرِ فعال (جایی که پخت می‌نویسد) + Principled. ورودی: نام، تصویرِ آلبیدو، تصویرِ نرمال (اختیاری)،
    قدرتِ نرمال‌مپ (۰.۵ پیش‌فرض: مشِ هوش مصنوعی کمی نویز دارد و نرمال‌مپِ تمام‌قدرت «پوستِ پرتقالی» می‌شود). خروجی: (Material، گرهٔ آلبیدو، گرهٔ نرمال|None)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = _node(nt, "ShaderNodeTexImage", -500, 300)
    tex.image = image
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    ntex = None
    if normal_image is not None:
        ntex = _node(nt, "ShaderNodeTexImage", -800, -100)
        ntex.image = normal_image
        normal_image.colorspace_settings.name = "Non-Color"
        nm = _node(nt, "ShaderNodeNormalMap", -400, -100)
        nm.inputs["Strength"].default_value = float(normal_strength)
        nt.links.new(ntex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    nt.nodes.active = tex
    return mat, tex, ntex


def apply_physical(mat, preset):
    """زبری/فلزی/شفافیتِ متریالِ Principled را از پیش‌تنظیمِ فیزیکی می‌گذارد. ورودی: mat، نامِ پیش‌تنظیم."""
    rough, metal, trans = MATERIALS.get(preset, MATERIALS["plastic"])
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    for key in ("Transmission Weight", "Transmission"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = trans
            break
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.45


# ────────────────────────────────────────────────────────── LOD و پخت

def decimated_copy(src, name, target_tris):
    """رونوشتی از src با تقریباً target_tris مثلث (decimate collapse) می‌سازد. ورودی: شیء، نام، هدفِ مثلث. خروجی: شیء تازه."""
    cur = tri_count(src)
    obj = src.copy()
    obj.data = src.data.copy()
    obj.name = name
    bpy.context.collection.objects.link(obj)
    # ویژگی‌های کمکیِ تصویرکردن روی LOD لازم نیست (منبعِ پخت همان src است)
    for key in [a.name for a in obj.data.attributes if a.name.startswith(("puv_", "pw_"))]:
        obj.data.attributes.remove(obj.data.attributes[key])
    if cur > target_tris:
        md = obj.modifiers.new("nm_decimate", "DECIMATE")
        md.decimate_type = "COLLAPSE"
        md.ratio = max(0.001, min(1.0, float(target_tris) / float(cur)))
        md.use_collapse_triangulate = True
        select_only(obj)
        bpy.ops.object.modifier_apply(modifier=md.name)
    return obj


def unwrap(obj, angle_deg=66.0, margin=0.004):
    """UV را با smart_project می‌سازد (نقشهٔ فعال «UVMap»). ورودی: شیء. اثر جانبی: ساختنِ UV."""
    select_only(obj)
    me = obj.data
    for uvl in list(me.uv_layers):
        me.uv_layers.remove(uvl)
    me.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle_deg), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def pick_device(sc):
    """Cycles را روی کارت گرافیک (OPTIX/CUDA) می‌گذارد اگر بود، وگرنه CPU. ورودی: scene. خروجی: نامِ دستگاه."""
    try:
        cp = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = kind
                cp.get_devices()
                gpus = [d for d in cp.devices if d.type == kind]
                if gpus:
                    for d in cp.devices:
                        d.use = d.type == kind
                    sc.cycles.device = "GPU"
                    return kind
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        pass
    sc.cycles.device = "CPU"
    return "CPU"


def bake_pass(sc, target, source, kind, size, extrusion, samples):
    """یک پختِ «انتخاب‌شده به فعال» از source روی target. ورودی: scene، هدف، منبع، نوعِ پخت (EMIT/NORMAL)، اندازه، گسترشِ قفس، نمونه. اثر جانبی: نوشتن در تصویرِ هدفِ فعال."""
    sc.render.engine = "CYCLES"
    sc.cycles.samples = int(samples)
    sc.cycles.use_denoising = False
    sc.render.bake.use_selected_to_active = True
    sc.render.bake.cage_extrusion = float(extrusion)
    sc.render.bake.max_ray_distance = float(extrusion) * 2.0
    sc.render.bake.margin = 16
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True
    if kind == "NORMAL":
        sc.render.bake.normal_space = "TANGENT"
    for o in bpy.context.view_layer.objects:
        if o is not None:
            o.select_set(False)
    source.select_set(True)
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.bake(type=kind)


def save_image(img, path, fmt="PNG", quality=90):
    """تصویرِ داخلی را روی دیسک ذخیره می‌کند (و مسیرش را به آن فایل وصل می‌کند). ورودی: تصویر، مسیر، قالب، کیفیت."""
    sc = bpy.context.scene
    s = sc.render.image_settings
    old = (s.file_format, s.quality, s.color_mode)
    s.file_format = fmt
    s.color_mode = "RGB"
    if fmt == "JPEG":
        s.quality = int(quality)
    img.save_render(path, scene=sc)
    s.file_format, s.quality, s.color_mode = old
    img.filepath_raw = path
    img.source = "FILE"


def image_stats(img, island_mask):
    """آمارِ بافتِ پخته‌شده داخلِ جزیره‌های UV: میانگین، انحرافِ معیار، سهمِ «سیاهِ بی‌برخورد» (پرتی که به منبع نخورده). ورودی: تصویر، ماسکِ جزیره‌ها."""
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[..., :3]
    if island_mask.shape != (h, w):
        ys = (np.arange(h) * island_mask.shape[0] // h)
        xs = (np.arange(w) * island_mask.shape[1] // w)
        island_mask = island_mask[np.ix_(ys, xs)]
    sel = px[island_mask]
    if len(sel) < 10:
        return {"mean": [0, 0, 0], "std": 0.0, "miss_ratio": 1.0, "island_ratio": 0.0}
    lum = sel.mean(axis=1)
    return {"mean": [round(float(x), 4) for x in sel.mean(axis=0)], "std": round(float(sel.std()), 4),
            "miss_ratio": round(float((lum < 0.004).mean()), 4), "island_ratio": round(float(island_mask.mean()), 4)}


def uv_triangles(obj):
    """مثلث‌های UV ِ شیء (T×3×2). ورودی: obj. خروجی: آرایه."""
    me = obj.data
    me.calc_loop_triangles()
    uvl = me.uv_layers.active
    n = len(me.loops)
    uv = np.empty(n * 2, dtype=np.float32)
    uvl.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    lt = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("loops", lt)
    return uv[lt.reshape(-1, 3)]


# ────────────────────────────────────────────────────────── خروجی‌ها

def ensure_dir(p):
    """پوشه را (در صورتِ نبود) می‌سازد. ورودی: مسیر. خروجی: همان مسیر."""
    os.makedirs(p, exist_ok=True)
    return p


def op_props(op):
    """نامِ پارامترهای یک عملگرِ bpy.ops (برای سازگاریِ نسخه‌ها). ورودی: عملگر. خروجی: مجموعهٔ نام‌ها."""
    try:
        return set(op.get_rna_type().properties.keys())
    except Exception:  # noqa: BLE001
        return set()


def call_op(op, **kw):
    """عملگر را فقط با پارامترهایی که این نسخهٔ Blender دارد صدا می‌زند. ورودی: عملگر، پارامترها. خروجی: نتیجهٔ عملگر."""
    ok = op_props(op)
    return op(**{k: v for k, v in kw.items() if not ok or k in ok})


def export_glb(path, obj, image_format="AUTO", quality=88):
    """فقط obj را به GLB خروجی می‌دهد (Y بالا؛ متریالِ PBR). ورودی: مسیر، شیء، قالبِ تصویر (AUTO/JPEG/WEBP)، کیفیتِ JPEG."""
    select_only(obj)
    call_op(bpy.ops.export_scene.gltf, filepath=path, use_selection=True, export_format="GLB", export_image_format=image_format,
            export_jpeg_quality=int(quality), export_materials="EXPORT", export_yup=True, export_apply=False, export_cameras=False,
            export_lights=False, export_extras=False, export_animations=False)


def export_fbx(path, obj):
    """فقط obj را به FBX می‌دهد (بافت‌ها داخلِ فایل). ورودی: مسیر، شیء."""
    select_only(obj)
    call_op(bpy.ops.export_scene.fbx, filepath=path, use_selection=True, object_types={"MESH"}, path_mode="COPY", embed_textures=True,
            axis_forward="-Z", axis_up="Y", apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False,
            mesh_smooth_type="FACE")


def export_obj(path, obj):
    """فقط obj را به OBJ + MTL + بافت‌های کنارش می‌دهد. ورودی: مسیر، شیء."""
    select_only(obj)
    call_op(bpy.ops.wm.obj_export, filepath=path, export_selected_objects=True, export_materials=True, path_mode="COPY",
            forward_axis="NEGATIVE_Z", up_axis="Y", export_uv=True, export_normals=True, export_triangulated_mesh=False)


def export_usdz(path, obj):
    """فقط obj را به USDZ می‌دهد (متریالِ UsdPreviewSurface برای AR روی iPhone؛ Y بالا، متر). ورودی: مسیر، شیء."""
    select_only(obj)
    call_op(bpy.ops.wm.usd_export, filepath=path, selected_objects_only=True, export_materials=True, generate_preview_surface=True,
            export_textures=True, export_textures_mode="NEW", overwrite_textures=True, relative_paths=True, export_uvmaps=True,
            export_normals=True, convert_orientation=True, export_global_forward_selection="NEGATIVE_Z", export_global_up_selection="Y",
            root_prim_path="/Model", export_animation=False, export_hair=False, export_lights=False, export_cameras=False)


# ────────────────────────────────────────────────────────── مرحلهٔ build

def no_backup_saves():
    """از ساختنِ فایل‌های پشتیبانِ «.blend1» هنگامِ ذخیره جلوگیری می‌کند. اثر جانبی: تنظیمِ ترجیحاتِ همین فرایند."""
    try:
        bpy.context.preferences.filepaths.save_version = 0
    except Exception:  # noqa: BLE001
        pass


def stage_build(job):
    """مرحلهٔ ساخت. ورودی: job (dict). خروجی: dict نتیجه (آمار، فهرستِ فایل‌ها، زمان‌ها)."""
    t_all = time.time()
    out = ensure_dir(job["out"])
    work = ensure_dir(job["work"])
    sc = fresh_scene()
    enable_io_addons()
    no_backup_saves()
    res = {"stage": "build", "files": {}, "lods": {}, "timings": {}}
    progress(0.02, "import")
    src = import_mesh(job["mesh"])
    has_vcol = len(src.data.color_attributes) > 0
    if has_vcol and src.data.color_attributes[0].name != "Col":
        # نامِ رنگ را یکسان می‌کنیم تا گره‌ها همیشه 'Col' را بخوانند
        src.data.color_attributes[0].name = "Col"
    v0, f0 = mesh_arrays(src)
    lo, hi = M.bbox(v0)
    diag = float(np.linalg.norm(hi - lo))
    res["input"] = {"verts": int(len(v0)), "tris": int(len(f0)), "has_vertex_colors": bool(has_vcol), "bbox": [round(float(x), 5) for x in (hi - lo)]}
    res["topology_before"] = M.topology_stats(f0, len(v0))

    progress(0.08, "cleanup")
    t = time.time()
    res["cleanup"] = clean_mesh(src, diag, smooth_iter=int(job.get("smooth", 2)))
    res["timings"]["cleanup"] = round(time.time() - t, 2)
    v1, f1 = mesh_arrays(src)
    res["topology_after"] = M.topology_stats(f1, len(v1))
    # مشِ هنوز خراب (لبهٔ ناجور) یا خواستهٔ صریح ⇐ بازسازیِ voxel؛ رنگِ رأس‌ها از مشِ قبلی منتقل می‌شود
    mode = str(job.get("remesh", "auto"))
    if mode == "voxel" or (mode == "auto" and res["topology_after"]["nonmanifold"] > 0):
        old_colors = point_colors(src) if has_vcol else None
        vox = remesh_voxel(src, diag)
        has_vcol = old_colors is not None and len(src.data.vertices) > 0 and carry_colors(src, v1, old_colors)
        v1, f1 = mesh_arrays(src)
        res["remesh"] = {"applied": True, "voxel_m": round(vox, 6), "tris": int(len(f1)), "colors_kept": bool(has_vcol)}
        res["topology_after"] = M.topology_stats(f1, len(v1))
        res["cleaned_tris"] = int(len(f1))
    else:
        res["remesh"] = {"applied": False}
        res["cleaned_tris"] = int(len(f1))

    photos = list(job.get("photos") or [])
    fb = [srgb_to_linear(c / 255.0) for c in (job.get("fallback_color") or [150, 150, 150])]
    attach_projection(src, photos, fb)

    progress(0.14, "scale")
    # اندازهٔ واقعی (متر). محورها: X = پهنا، Y = ژرفا، Z = بلندا
    lo, hi = M.bbox(v1)
    ext = hi - lo
    dims = job.get("dims_cm") or {}
    want = {"x": dims.get("width"), "y": dims.get("depth"), "z": dims.get("height")}
    scale, basis, estimated = None, "", True
    for ax, key, label in ((2, "z", "height"), (0, "x", "width"), (1, "y", "depth")):
        if want[key] and float(want[key]) > 0 and ext[ax] > 1e-9:
            scale, basis, estimated = float(want[key]) / 100.0 / float(ext[ax]), label, False
            break
    if scale is None:
        scale = DEFAULT_LONGEST_M / float(max(ext))
        basis = "longest_side_default"
    dev = {}
    for ax, key, label in ((2, "z", "height"), (0, "x", "width"), (1, "y", "depth")):
        if want[key] and float(want[key]) > 0:
            got = float(ext[ax]) * scale * 100.0
            dev[label] = {"wanted_cm": float(want[key]), "got_cm": round(got, 2), "deviation": round(abs(got - float(want[key])) / float(want[key]), 3)}
    import mathutils
    src.data.transform(mathutils.Matrix.Translation((-(lo[0] + hi[0]) / 2.0, -(lo[1] + hi[1]) / 2.0, -lo[2])))
    src.data.transform(mathutils.Matrix.Scale(scale, 4))
    src.data.update()
    res["scale"] = {"factor": scale, "basis": basis, "estimated": estimated, "deviation": dev,
                    "size_cm": [round(float(e) * scale * 100.0, 2) for e in ext]}
    v2, f2 = mesh_arrays(src)
    diag2 = float(np.linalg.norm(np.array(M.bbox(v2)[1]) - np.array(M.bbox(v2)[0])))

    progress(0.2, "lods")
    # منبعِ پخت: حداکثر ۳۰۰هزار مثلث (بیشتر از این پخت کند می‌شود و فایده‌ای ندارد)
    bake_src = src
    if tri_count(src) > int(job.get("source_tris", 300000)):
        bake_src = decimated_copy(src, "NM_bake_source", int(job.get("source_tris", 300000)))
    res["bake_source_tris"] = tri_count(bake_src)
    ensure_projection_on(bake_src, src, photos, fb, scale, (lo, hi))
    mat_src = make_bake_source_material("NM_BakeSrc", photos, has_vcol, fb)
    bake_src.data.materials.clear()
    bake_src.data.materials.append(mat_src)

    cfg = job.get("lods") or {"web": 20000, "high": 100000}
    texs = job.get("tex") or {"web": 2048, "high": 2048}
    sc.render.engine = "CYCLES"
    dev_name = pick_device(sc)
    res["bake_device"] = dev_name
    lod_objs = {}
    ext_cage = max(diag2 * 0.015, 1e-4)
    order = [k for k in ("high", "web", "mobile") if k in cfg]
    for li, lod in enumerate(order):
        base_p = 0.24 + 0.46 * li / max(1, len(order))
        span = 0.46 / max(1, len(order))
        t = time.time()
        progress(base_p, "lod:%s" % lod)
        o = decimated_copy(bake_src, "NM_" + lod, int(cfg[lod]))
        unwrap(o)
        o.data.materials.clear()
        size = int(texs.get(lod, 2048))
        img = bpy.data.images.new("albedo_" + lod, size, size, alpha=False)
        img.colorspace_settings.name = "sRGB"
        nimg = bpy.data.images.new("normal_" + lod, size, size, alpha=False)
        nimg.colorspace_settings.name = "Non-Color"
        mat, tex_node, ntex_node = make_target_material("NM_mat_" + lod, img, nimg, float(job.get("normal_strength", 0.5)))
        o.data.materials.append(mat)
        progress(base_p + 0.3 * span, "bake-albedo:%s" % lod)
        mat.node_tree.nodes.active = tex_node
        bake_pass(sc, o, bake_src, "EMIT", size, ext_cage, job.get("bake_samples", 4))
        progress(base_p + 0.65 * span, "bake-normal:%s" % lod)
        mat.node_tree.nodes.active = ntex_node
        bake_pass(sc, o, bake_src, "NORMAL", size, ext_cage, job.get("bake_samples", 4))
        mat.node_tree.nodes.active = tex_node
        save_image(img, os.path.join(work, "albedo_%s.png" % lod), "PNG")
        save_image(nimg, os.path.join(work, "normal_%s.png" % lod), "PNG")
        apply_physical(mat, job.get("material") or "plastic")
        select_only(o)
        try:
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(float(job.get("smooth_angle", 50))))
        except Exception:  # noqa: BLE001
            bpy.ops.object.shade_smooth()
        uvt = uv_triangles(o)
        mask = M.uv_island_mask(uvt)
        st = image_stats(img, mask)
        st["uv_coverage"] = round(M.uv_coverage(uvt), 4)
        st["tris"] = tri_count(o)
        st["texture"] = size
        res["lods"][lod] = st
        res["timings"]["lod_" + lod] = round(time.time() - t, 2)
        lod_objs[lod] = o
        progress(base_p + span, "lod-done:%s" % lod)

    # شیءِ منبع دیگر لازم نیست
    for nm in {bake_src.name, src.name}:
        ob = bpy.data.objects.get(nm)
        if ob is not None:
            bpy.data.objects.remove(ob, do_unlink=True)
    bpy.context.view_layer.update()

    progress(0.72, "export")
    t = time.time()
    fmts = set(job.get("formats") or ["glb", "fbx", "usdz", "obj", "blend"])
    web = lod_objs.get("web") or next(iter(lod_objs.values()))
    high = lod_objs.get("high") or web
    jq = int(job.get("jpeg_quality", 88))
    errors = {}

    def attempt(name, fn):
        """یک خروجی را امتحان می‌کند؛ خطا را ثبت می‌کند و ادامه می‌دهد. ورودی: نام، تابع."""
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            errors[name] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
    if "glb" in fmts:
        attempt("web.glb", lambda: export_glb(os.path.join(out, "web.glb"), web, "JPEG", jq))
        if high is not web:
            attempt("model_high.glb", lambda: export_glb(os.path.join(out, "model_high.glb"), high, "AUTO"))
    if "usdz" in fmts:
        attempt("web.usdz", lambda: export_usdz(os.path.join(out, "web.usdz"), web))
    if "fbx" in fmts:
        attempt("model.fbx", lambda: export_fbx(os.path.join(out, "model.fbx"), high))
    if "obj" in fmts:
        objdir = ensure_dir(os.path.join(work, "obj_pack"))
        attempt("model.obj", lambda: export_obj(os.path.join(objdir, "model.obj"), high))
    res["timings"]["export"] = round(time.time() - t, 2)
    res["export_errors"] = errors

    # برای رندر: «high» دیده می‌شود، «web» پنهان
    for lod, o in lod_objs.items():
        o.hide_render = lod != "high" and "high" in lod_objs
        o.hide_viewport = o.hide_render
    for img in bpy.data.images:
        if img.name.startswith(("albedo_", "normal_")):
            img.pack()
    if "blend" in fmts:
        progress(0.9, "save-blend")
        attempt("model.blend", lambda: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "model.blend"), compress=True))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "build.blend"), compress=False)

    # نمونهٔ نقطه از مدلِ نهایی (برای سنجشِ سیلوئت) — در مختصاتِ Z-بالا، متر
    vv, ff = mesh_arrays(high, world=True)
    np.savez_compressed(os.path.join(work, "qc_mesh.npz"), verts=vv.astype(np.float32), faces=ff.astype(np.int32))
    res["final_bbox_m"] = [round(float(x), 5) for x in (np.max(vv, axis=0) - np.min(vv, axis=0))]
    res["timings"]["total"] = round(time.time() - t_all, 2)
    return res


def ensure_projection_on(target, source, photos, fallback, scale, box):
    """ویژگی‌های تصویرکردن (puv_i/pw_i) را روی منبعِ پخت می‌گذارد.

    اگر target همان source است، ویژگی‌ها از قبل (قبل از مقیاس) ساخته شده‌اند و کاری لازم نیست؛ وگرنه برای رأس‌های target دوباره حساب می‌شوند
    (رأس‌ها در مختصاتِ مقیاس‌شده‌اند؛ پیش از تصویرکردن به مختصاتِ اصلی برمی‌گردند). ورودی: مقصد، منبع، عکس‌ها، رنگِ پایه، ضریبِ مقیاس، جعبهٔ اصلی.
    """
    if target is source:
        return
    lo, hi = box
    me = target.data
    v = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3) / scale
    v[:, 0] += (lo[0] + hi[0]) / 2.0
    v[:, 1] += (lo[1] + hi[1]) / 2.0
    v[:, 2] += lo[2]
    nrm = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertex_normals.foreach_get("vector", nrm)
    nrm = nrm.reshape(-1, 3)
    ws = []
    faces = mesh_arrays(target)[1]
    for i, ph in enumerate(photos):
        uv = M.project_uv(v, ph["prm"])
        ws.append(M.photo_weights(v, nrm, faces, ph["prm"]) * float(ph.get("weight", 1.0)))
        a = me.attributes.new("puv_%d" % i, "FLOAT2", "POINT")
        a.data.foreach_set("vector", uv.astype(np.float32).ravel())
    base = 0.06 if photos else 1.0
    tot = base + (np.sum(ws, axis=0) if ws else 0.0)
    for i, w in enumerate(ws):
        a = me.attributes.new("pw_%d" % i, "FLOAT", "POINT")
        a.data.foreach_set("value", (w / tot).astype(np.float32))


# ────────────────────────────────────────────────────────── مرحلهٔ render

def studio_world(sc, strength=0.45):
    """جهانِ استودیو: نورِ محیطیِ سفیدِ گرم با شدتِ ملایم (پس‌زمینه شفاف رندر می‌شود و بعداً روی گرادیانِ استودیو می‌نشیند). ورودی: scene، شدت."""
    w = bpy.data.worlds.new("NM_studio")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.92, 0.92, 0.9, 1.0)
    bg.inputs["Strength"].default_value = strength
    sc.world = w


#: نگاشتِ رنگِ رندرهای محصول، به ترتیبِ ترجیح. پیش‌فرضِ Blender 4 (AgX) رنگ‌های اشباع را کم‌رنگ می‌کند (آزمونِ واقعیِ ۱۴۰۵/۰۹/۲۸:
#: فوم‌رولرِ زردِ چغر کِرِم شد)؛ «Khronos PBR Neutral» دقیقاً برای عکسِ فروشگاهیِ محصول ساخته شده و رنگِ پایه را همان‌طور نشان می‌دهد.
VIEW_TRANSFORMS = ("Khronos PBR Neutral", "Standard")
#: نوردهیِ دوربین (EV). چراغ‌های استودیو حدودِ پنج برابرِ «نورِ برابر با عکس» است: بی این عدد خاکستریِ میانه سفید و هر کالای مشکی
#: نقره‌ای/کروم دیده می‌شد (درپوش و آبپاشِ ABAone، ۱۴۰۵/۱۰/۰۵). با این مقدار روشنیِ رندر با روشنیِ عکس یکی است؛ اگر عوضش کردید منحنیِ
#: RENDER_L_CURVE در p3d_qc.py را هم دوباره بسنجید.
STUDIO_EXPOSURE = -2.2


def product_color_management(sc, exposure=None):
    """نگاشتِ رنگِ صحنه را برای عکسِ محصول تنظیم می‌کند (رنگِ واقعیِ کالا، نه نگاشتِ سینمایی).

    ورودی: scene، exposure (EV؛ None = STUDIO_EXPOSURE). خروجی: نامِ نگاشتِ انتخاب‌شده (یا نامِ فعلی اگر هیچ‌کدام در این نسخهٔ Blender نبود).
    اثر جانبی: view_transform، look=None، exposure و gamma=1 روی scene.
    """
    vs = sc.view_settings
    for name in VIEW_TRANSFORMS:
        try:
            vs.view_transform = name
            break
        except Exception:  # noqa: BLE001 - نسخهٔ قدیمی‌ترِ Blender این نگاشت را ندارد
            continue
    try:
        vs.look = "None"
    except Exception:  # noqa: BLE001
        pass
    vs.exposure = float(STUDIO_EXPOSURE if exposure is None else exposure)
    vs.gamma = 1.0
    return vs.view_transform


def add_area_light(name, loc, target, power, size):
    """چراغِ ناحیه‌ای که به target نگاه می‌کند. ورودی: نام، مکان، هدف، توان (وات)، اندازه. خروجی: شیءِ چراغ."""
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = power
    ld.size = size
    ob = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    c = ob.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    return ob


def build_studio(sc, model, size_m, height_m):
    """صحنهٔ استودیو: کفِ دریافت‌کنندهٔ سایه (فیلمِ شفاف)، سه‌چراغ (کلید/پر/لبه)، دوربین. ورودی: scene، مدل، بزرگ‌ترین ضلع، بلندا. خروجی: (دوربین، هدف)."""
    r = max(size_m, 1e-3) * 0.5 * 1.8
    tgt = bpy.data.objects.new("NM_target", None)
    bpy.context.collection.objects.link(tgt)
    tgt.location = (0, 0, height_m * 0.5)
    # کف
    bpy.ops.mesh.primitive_plane_add(size=max(size_m, 0.05) * 12, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "NM_floor"
    fm = bpy.data.materials.new("NM_floor_mat")
    fm.use_nodes = True
    bsdf = fm.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.9, 0.9, 0.88, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.9
    floor.data.materials.append(fm)
    floor.is_shadow_catcher = True
    sc.render.film_transparent = True
    d = r * 3.2
    P = 34.0 * (d / 0.6) ** 2
    add_area_light("NM_key", (-d * 0.8, -d * 0.9, d * 0.9 + height_m * 0.4), tgt, P, r * 2.2)
    add_area_light("NM_fill", (d * 1.0, -d * 0.6, d * 0.45 + height_m * 0.3), tgt, P * 0.35, r * 3.0)
    add_area_light("NM_rim", (0.3 * d, d * 1.1, d * 0.8 + height_m * 0.5), tgt, P * 0.7, r * 1.6)
    cd = bpy.data.cameras.new("NM_cam")
    cd.lens = 85.0
    cd.sensor_width = 36.0
    cam = bpy.data.objects.new("NM_cam", cd)
    bpy.context.collection.objects.link(cam)
    c = cam.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    sc.camera = cam
    return cam, tgt


def place_camera(cam, tgt, size_m, height_m, yaw_deg, elev_deg, fov_fit=1.22):
    """دوربین را روی کره‌ای دورِ مدل می‌گذارد تا کادر پر شود. ورودی: دوربین، هدف، بزرگ‌ترین ضلع، بلندا، زاویهٔ افقی/ارتفاعی (درجه)، ضریبِ حاشیه."""
    rad = 0.5 * math.sqrt(size_m ** 2 + height_m ** 2)
    fov = 2.0 * math.atan(18.0 / cam.data.lens)
    dist = rad / math.sin(fov / 2.0) * fov_fit
    az, el = math.radians(yaw_deg), math.radians(elev_deg)
    cx = tgt.location.x + dist * math.sin(az) * math.cos(el)
    cy = tgt.location.y - dist * math.cos(az) * math.cos(el)
    cz = tgt.location.z + dist * math.sin(el)
    cam.location = (cx, cy, cz)
    bpy.context.view_layer.update()


def render_still(sc, path, fmt="JPEG", quality=92):
    """یک تصویرِ ثابت می‌گیرد و در path می‌نویسد. ورودی: scene، مسیر، قالب، کیفیت."""
    sc.render.image_settings.file_format = fmt
    sc.render.image_settings.color_mode = "RGBA" if fmt == "PNG" else "RGB"
    if fmt == "JPEG":
        sc.render.image_settings.quality = int(quality)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def stage_render(job):
    """مرحلهٔ رندر: چهار زاویه، قهرمانِ شفاف و فریم‌های چرخان. ورودی: job. خروجی: dict (فایل‌ها، زمان)."""
    t_all = time.time()
    out = ensure_dir(job["out"])
    frames = ensure_dir(job["frames"])
    enable_io_addons()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(job["work"], "build.blend"))
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    dev = pick_device(sc)
    q = job.get("render") or {}
    sc.cycles.samples = int(q.get("samples", 24))
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:  # noqa: BLE001
        pass
    # سرعتِ رندر روی کارت: پاک‌کنندهٔ نویز (OIDN) هم روی GPU و داده/BVH بینِ فریم‌های چرخان نگه داشته شود (هر فریم صحنه از نو ساخته نشود)
    try:
        sc.cycles.denoising_use_gpu = dev in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL")
    except Exception:  # noqa: BLE001 - نسخهٔ قدیمی‌ترِ Blender این گزینه را ندارد
        pass
    try:
        sc.render.use_persistent_data = True
    except Exception:  # noqa: BLE001
        pass
    studio_world(sc)
    view = product_color_management(sc, q.get("exposure"))
    objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]
    if not objs:
        raise RuntimeError("no visible model in build.blend")
    model = objs[0]
    v, _f = mesh_arrays(model, world=True)
    lo, hi = M.bbox(v)
    size_m = float(max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]))
    height_m = float(hi[2] - lo[2])
    res = {"stage": "render", "device": dev, "view_transform": view, "files": [], "timings": {}}
    S = int(q.get("size", 1024))
    sc.render.resolution_x = sc.render.resolution_y = S
    sc.render.resolution_percentage = 100
    cam, tgt = build_studio(sc, model, size_m, height_m)
    angles = [("front", 0.0, 8.0), ("left34", -35.0, 16.0), ("right34", 35.0, 16.0), ("top", 0.0, 55.0)]
    for i, (key, yaw, el) in enumerate(angles):
        progress(0.05 + 0.4 * i / len(angles), "angle:%s" % key)
        place_camera(cam, tgt, size_m, height_m, yaw, el)
        p = os.path.join(out, "angle_%s.png" % key)
        render_still(sc, p, "PNG")
        res["files"].append(os.path.basename(p))
    # قهرمانِ شفاف (سایه‌گیر): برای پوستر و ریل
    progress(0.5, "hero")
    place_camera(cam, tgt, size_m, height_m, -30.0, 14.0)
    render_still(sc, os.path.join(out, "hero_alpha.png"), "PNG")
    res["files"].append("hero_alpha.png")
    # چرخان
    n = int(q.get("turntable_frames", 72))
    if n > 0:
        T = int(q.get("turntable_size", 720))
        sc.render.resolution_x = sc.render.resolution_y = T
        sc.cycles.samples = int(q.get("turntable_samples", max(8, int(q.get("samples", 24)) // 2)))
        place_camera(cam, tgt, size_m, height_m, 0.0, 12.0)
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        piv = bpy.data.objects.new("NM_turn", None)
        bpy.context.collection.objects.link(piv)
        for o in objs:
            o.parent = piv
        t0 = time.time()
        for i in range(n):
            piv.rotation_euler[2] = 2.0 * math.pi * i / n
            bpy.context.view_layer.update()
            sc.render.filepath = os.path.join(frames, "f%04d.png" % (i + 1))
            bpy.ops.render.render(write_still=True)
            if i % 4 == 0:
                progress(0.55 + 0.43 * i / n, "turntable:%d/%d" % (i + 1, n))
        res["timings"]["turntable"] = round(time.time() - t0, 1)
        res["frames"] = n
    res["timings"]["total"] = round(time.time() - t_all, 1)
    return res


# ────────────────────────────────────────────────────────── مرحلهٔ encode

def stage_encode(job):
    """فریم‌های PNG را با ویرایشگرِ توالیِ Blender به MP4 (H.264) تبدیل می‌کند. ورودی: job {frames، out، fps، size}. خروجی: dict."""
    sc = fresh_scene()
    frames = sorted(f for f in os.listdir(job["frames"]) if f.lower().endswith(".png"))
    if not frames:
        raise RuntimeError("no frames to encode")
    sc.sequence_editor_create()
    seqs = getattr(sc.sequence_editor, "strips", None) or sc.sequence_editor.sequences
    first = os.path.join(job["frames"], frames[0])
    strip = seqs.new_image("turn", first, channel=1, frame_start=1)
    for name in frames[1:]:
        strip.elements.append(name)
    sc.frame_start, sc.frame_end = 1, len(frames)
    S = int(job.get("size", 720))
    sc.render.resolution_x = sc.render.resolution_y = S - (S % 2)
    sc.render.resolution_percentage = 100
    sc.render.fps = int(job.get("fps", 24))
    sc.render.use_sequencer = True
    s = sc.render.image_settings
    s.file_format = "FFMPEG"
    sc.render.ffmpeg.format = "MPEG4"
    sc.render.ffmpeg.codec = "H264"
    sc.render.ffmpeg.constant_rate_factor = job.get("crf", "MEDIUM")
    sc.render.ffmpeg.ffmpeg_preset = "GOOD"
    sc.render.ffmpeg.audio_codec = "NONE"
    sc.render.filepath = job["out"]
    bpy.ops.render.render(animation=True)
    final = job["out"]
    if not os.path.isfile(final):                      # Blender پسوند را می‌افزاید (.mp4 ← در برخی نسخه‌ها با شمارهٔ فریم)
        cands = [f for f in os.listdir(os.path.dirname(final)) if f.startswith(os.path.splitext(os.path.basename(final))[0]) and f.endswith(".mp4")]
        if cands:
            os.replace(os.path.join(os.path.dirname(final), cands[0]), final)
    return {"stage": "encode", "frames": len(frames), "bytes": os.path.getsize(final) if os.path.isfile(final) else 0}



# ────────────────────────────────────────────────────────── مرحلهٔ validate

def scene_stats():
    """آمارِ صحنهٔ فعلی پس از ورود: تعدادِ شیءِ مش، رأس، مثلث، ابعادِ جهانی (متر)، متریال، بافت و UV. خروجی: dict."""
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    verts = tris = uvs = 0
    mats, textures = set(), set()
    lo = np.array([1e18] * 3)
    hi = np.array([-1e18] * 3)
    for o in objs:
        me = o.data
        me.calc_loop_triangles()
        verts += len(me.vertices)
        tris += len(me.loop_triangles)
        uvs += len(me.uv_layers)
        v, _f = mesh_arrays(o, world=True)
        if len(v):
            lo, hi = np.minimum(lo, v.min(axis=0)), np.maximum(hi, v.max(axis=0))
        for s in o.material_slots:
            if s.material:
                mats.add(s.material.name)
                if s.material.use_nodes:
                    for n in s.material.node_tree.nodes:
                        if n.type == "TEX_IMAGE" and n.image is not None:
                            textures.add(n.image.name)
    dims = [round(float(x), 5) for x in (hi - lo)] if objs else [0.0, 0.0, 0.0]
    return {"meshes": len(objs), "verts": verts, "tris": tris, "uv_layers": uvs, "materials": len(mats), "textures": len(textures), "dims_m": dims}


def stage_validate(job):
    """«اعتبارسنجی با ورودِ دوباره»: هر فایلِ خروجی را در صحنهٔ خالیِ تازه وارد می‌کند و آمار می‌گیرد؛ با اندازهٔ مورد انتظار می‌سنجد.

    ورودی: job {files: {نام: مسیر}، expect: {size_m: [x،y،z]|None، tris_min}}. خروجی: dict {name: {ok، stats، problems}}.
    """
    enable_io_addons()
    out = {}
    exp = job.get("expect") or {}
    for name, path in (job.get("files") or {}).items():
        fresh_scene()
        enable_io_addons()
        rec = {"ok": False, "problems": [], "stats": None}
        try:
            ext = os.path.splitext(path)[1].lower()
            if ext in (".glb", ".gltf"):
                bpy.ops.import_scene.gltf(filepath=path)
            elif ext == ".fbx":
                bpy.ops.import_scene.fbx(filepath=path)
            elif ext == ".obj":
                bpy.ops.wm.obj_import(filepath=path)
            elif ext in (".usd", ".usdz", ".usda", ".usdc"):
                bpy.ops.wm.usd_import(filepath=path)
            elif ext == ".blend":
                bpy.ops.wm.open_mainfile(filepath=path)
            else:
                raise RuntimeError("unknown format %s" % ext)
            st = scene_stats()
            rec["stats"] = st
            if st["meshes"] < 1 or st["tris"] < int(exp.get("tris_min", 100)):
                rec["problems"].append("empty_or_tiny")
            if ext != ".blend" and st["materials"] < 1:
                rec["problems"].append("no_material")
            if ext != ".blend" and st["uv_layers"] < 1:
                rec["problems"].append("no_uv")
            size = exp.get("size_m")
            if size and ext != ".blend" and st["meshes"]:
                got = sorted(st["dims_m"])
                want = sorted(float(x) for x in size)
                for g, w in zip(got, want):
                    if w > 1e-6 and abs(g - w) / w > 0.08:
                        rec["problems"].append("size_mismatch")
                        break
            rec["ok"] = not rec["problems"]
        except Exception as exc:  # noqa: BLE001
            rec["problems"].append("import_failed: %s" % str(exc)[:160])
        out[name] = rec
    return {"stage": "validate", "files": out, "ok": all(r["ok"] for r in out.values())}


# ────────────────────────────────────────────────────────── نقطهٔ ورود

def main():
    """نقطهٔ ورود: آرگومان‌های پس از «--»: <stage> <job.json>. چاپِ P3D_RESULT یا P3D_ERROR؛ کدِ خروجیِ غیرصفر در خطا."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) < 2:
        print("P3D_ERROR " + json.dumps({"code": "usage", "message": "stage and job.json are required"}))
        sys.exit(2)
    stage, path = argv[0], argv[1]
    with open(path, encoding="utf-8") as fh:
        job = json.load(fh)
    try:
        fn = {"build": stage_build, "render": stage_render, "encode": stage_encode, "validate": stage_validate}[stage]
        res = fn(job)
        print("P3D_RESULT " + json.dumps(res, ensure_ascii=False), flush=True)
    except Exception as exc:  # noqa: BLE001
        print("P3D_ERROR " + json.dumps({"code": stage, "message": "%s: %s" % (type(exc).__name__, exc), "trace": traceback.format_exc()[-1500:]}), flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
