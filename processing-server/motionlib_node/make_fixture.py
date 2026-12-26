"""سازندهٔ «مدلِ آزمایشیِ ساختگی» برای آزمون‌ها — داخلِ Blender اجرا می‌شود (هیچ دادهٔ واقعی یا مجوزداری ندارد).

blender -b --factory-startup --python make_fixture.py -- <پوشهٔ خروجی>
می‌سازد:
  fixture_unrigged.glb  آدمکِ بی‌اسکلتِ ژستِ T از چند مشِ ساده (تنه، سر، دست‌ها، پاها) — برای آزمونِ اسکلت‌گذاریِ خودکار
  fixture_rigged.glb    همان آدمک با اسکلتِ NM-H22 (autorig) — برای آزمونِ خروجی
  fixture_scaled.glb    همان مدلِ اسکلت‌دار با آرماتورِ ×۱۰۰ و چرخیده (شکلِ خروجیِ FBX2glTF) — برای آزمونِ خروجیِ رُبلاکس
  fixture_orphan.glb    همان مدلِ ×۱۰۰ که بخشی از لگنش به استخوانِ «Body» (والدِ لگن) وزن دارد و رنگش «رنگِ رأس × ضریب» است (شکلِ مدل‌های Quaternius)
قد ≈ ۱٫۷ متر، رو به −Y، Z بالا، دست‌ها در امتدادِ X (چپِ شخصیت = +X).
"""
import math
import os
import sys

import bpy
import mathutils

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def part(kind, loc, scale, rot=(0, 0, 0), name="part"):
    """یک مشِ ساده می‌سازد (cube/cylinder/sphere) و برمی‌گرداند."""
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=16, ring_count=8, location=loc, rotation=rot)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=2, vertices=12, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cube_add(size=2, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = scale
    o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


def build_humanoid():
    """آدمکِ ساده؛ همهٔ پارت‌ها در یک مش ادغام می‌شوند. خروجی: شیء."""
    parts = [
        part("cube", (0, 0, 1.12), (0.17, 0.10, 0.28), name="torso"),
        part("cube", (0, 0, 0.88), (0.15, 0.09, 0.12), name="pelvis"),
        part("sphere", (0, 0, 1.62), (0.11, 0.11, 0.12), name="head"),
        part("cyl", (0, 0, 1.45), (0.05, 0.05, 0.07), name="neck"),
        part("cyl", (0.33, 0, 1.40), (0.045, 0.045, 0.30), rot=(0, 1.5708, 0), name="armL"),
        part("cyl", (-0.33, 0, 1.40), (0.045, 0.045, 0.30), rot=(0, 1.5708, 0), name="armR"),
        part("cyl", (0.80 - 0.1, 0, 1.40), (0.04, 0.04, 0.27), rot=(0, 1.5708, 0), name="foreL"),
        part("cyl", (-0.80 + 0.1, 0, 1.40), (0.04, 0.04, 0.27), rot=(0, 1.5708, 0), name="foreR"),
        part("cyl", (0.09, 0, 0.62), (0.065, 0.065, 0.24), name="thighL"),
        part("cyl", (-0.09, 0, 0.62), (0.065, 0.065, 0.24), name="thighR"),
        part("cyl", (0.09, 0, 0.22), (0.05, 0.05, 0.22), name="shinL"),
        part("cyl", (-0.09, 0, 0.22), (0.05, 0.05, 0.22), name="shinR"),
        part("cube", (0.09, -0.06, 0.04), (0.05, 0.11, 0.04), name="footL"),
        part("cube", (-0.09, -0.06, 0.04), (0.05, 0.11, 0.04), name="footR"),
    ]
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    body = bpy.context.active_object
    body.name = "FixtureBody"
    mat = bpy.data.materials.new("Skin")
    mat.diffuse_color = (0.8, 0.6, 0.45, 1.0)
    body.data.materials.append(mat)
    return body


def add_orphan_bone(arm, ops):
    """استخوانِ Body را والدِ لگن می‌کند، وزنِ نیمهٔ پایینیِ لگن را به آن می‌دهد و مادهٔ رنگِ «رنگِ رأس × ضریب» می‌سازد. اثرِ جانبی: صحنه عوض می‌شود."""
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    hips = eb["hips"]
    body = eb.new("Body")
    body.head, body.tail = hips.head.copy(), hips.head + (hips.tail - hips.head) * 0.5
    hips.parent = body
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in ops.meshes():
        h, b = o.vertex_groups["hips"], o.vertex_groups.new(name="Body")
        for v in o.data.vertices:
            w = sum(g.weight for g in v.groups if g.group == h.index)
            if w > 0.2 and (o.matrix_world @ v.co).z < 0.9:
                b.add([v.index], w, "REPLACE")
                h.remove([v.index])
        col = o.data.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
        for d in col.data:
            d.color = (1.0, 1.0, 1.0, 1.0)
        mat = o.data.materials[0]
        mat.use_nodes = True
        tree = mat.node_tree
        mix = tree.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        vc = tree.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Color"
        tree.links.new(vc.outputs["Color"], mix.inputs[6])
        mix.inputs[7].default_value = (0.02, 0.05, 0.2, 1.0)
        bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        tree.links.new(mix.outputs[2], bsdf.inputs["Base Color"])


def main():
    """نقطهٔ ورود."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["."]
    out = argv[0]
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_humanoid()
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, "fixture_unrigged.glb"), export_format="GLB")
    import blender_ops as ops
    arm, method = ops.autorig()
    print("autorig method:", method)
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, "fixture_rigged.glb"), export_format="GLB")
    # همان مدل به شکلِ خروجیِ FBX2glTF (مدل‌های Quaternius): دادهٔ مش و اسکلت ۱۰۰ برابر کوچک و خوابیده، و تبدیلِ جبرانی روی خودِ آرماتور
    m = mathutils.Matrix.Rotation(math.radians(90), 4, "X") @ mathutils.Matrix.Scale(100.0, 4)
    for o in ops.meshes():
        world = o.matrix_world.copy()
        o.data.transform(m.inverted() @ world)
        o.parent = arm
        o.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        o.matrix_basis = mathutils.Matrix.Identity(4)
    arm.data.transform(m.inverted() @ arm.matrix_world)
    arm.matrix_world = m
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, "fixture_scaled.glb"), export_format="GLB")
    add_orphan_bone(arm, ops)
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, "fixture_orphan.glb"), export_format="GLB")
    print("FIXTURE_DONE", method)


if __name__ == "__main__":
    main()
