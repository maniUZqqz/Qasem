# make.py : آدمِ سه‌بعدیِ خودمان را در حالتِ درستِ هر حرکتِ ورزشی می‌گذارد و یک عکسِ ساده می‌گیرد (راهنمای تن برای مدلِ عکس).
# ورودی: poses.json (نام ⇐ حالت؛ شماره‌ها به ترتیبِ `services/ai/prompts/moves.py`)، man.json (آدمک)؛ خروجی: یک PNG ِ ۵۱۲×۸۹۶ برای هر نام.
#   UP3D_ROOT=<up3d-engine> blender -b --factory-startup --python make.py -- poses.json OUT_DIR [name,name]
# بعد هر PNG با کیفیتِ ۹۰ به `backend/services/ai/prompts/move_guides/<نام بی شماره>.jpg` می‌رود (در InstAI: `instai/agents/move_guides/`).
# جهت‌ها در دستگاهِ خودِ آدم است: F جلو، B عقب، L چپِ آدم، R راستِ آدم، U بالا، D پایین؛ هر عضو یک بردار [چپ, جلو, بالا] می‌گیرد.
import json, math, os, sys
import bpy
from mathutils import Matrix, Vector
argv = sys.argv[sys.argv.index("--") + 1:]
ROOT = os.environ["UP3D_ROOT"]
sys.path[:0] = [os.path.join(ROOT, "engine"), ROOT]
from up3d_engine import characters, rig as rigmod
POSES = json.load(open(argv[0], encoding="utf-8")); OUT = argv[1]; os.makedirs(OUT, exist_ok=True)
ONLY = set(argv[2].split(",")) if len(argv) > 2 and argv[2] not in ("", "all") else None
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
SC = bpy.context.scene
coll = bpy.data.collections.new("actor"); SC.collection.children.link(coll)
spec = json.load(open(os.path.join(os.path.dirname(os.path.abspath(argv[0])), "man.json"), encoding="utf-8")); spec["params"] = {}
built = characters.build(spec, "p", coll, {"subdiv": 0, "face": False, "procedural_eyes": False})
ARM = built["armature"]; ROLES = rigmod.resolve_rigmap([b.name for b in ARM.data.bones], built["rigmap"])["roles"]
PB = ARM.pose.bones; ARM.location = (0, 0, 0); ARM.rotation_mode = "XYZ"

def V(v):                                  # [چپ, جلو, بالا] ⇐ جهانِ MakeHuman (چپِ آدم +X، جلو -Y)
    return Vector((v[0], -v[1], v[2])).normalized()

def upd(): bpy.context.view_layer.update()

def aim(name, d):
    pb = PB[name]; upd(); M = pb.matrix.copy(); h = M.to_translation()
    cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized(); q = cur.rotation_difference(d)
    pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ M; upd()

def turn(name, axis, deg):                 # چرخش دورِ محورِ جهان از سرِ استخوان
    pb = PB[name]; upd(); M = pb.matrix.copy(); h = M.to_translation()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ Matrix.Translation(-h) @ M; upd()

def at(part):                              # جای یک عضو در همین حالت: foot/toe/knee/hip/elbow/hand/shoulder + .L/.R ، neck ، chest
    upd(); k, _, s = part.partition(".")
    if k == "neck": return PB[ROLES["neck"][0]].matrix.to_translation()
    if k == "chest": return PB[ROLES["spine"][-1]].matrix.to_translation()
    a, l = ROLES["arm." + s], ROLES["leg." + s]
    b, end = {"foot": (l["foot"], 0), "toe": (l["foot"], 1), "knee": (l["lower"], 0), "hip": (l["upper"], 0), "elbow": (a["fore"], 0), "hand": (a["hand"], 1), "shoulder": (a["upper"], 0)}[k]
    return PB[b].tail.copy() if end else PB[b].head.copy()

def reach(s, r):                           # مچِ دست به نقطهٔ خواسته می‌رسد؛ pole = طرفی که آرنج می‌رود
    a = ROLES["arm." + s]; B = ARM.data.bones
    S = at("shoulder." + s); off = r.get("off", [0, 0, 0]); T = at(r["part"]) + Vector((off[0], -off[1], off[2]))
    A = (B[a["fore"]].head_local - B[a["upper"]].head_local).length; F = (B[a["hand"]].head_local - B[a["fore"]].head_local).length
    d = T - S; D = min(max(d.length, abs(A - F) + 0.01), (A + F) * 0.995); u = d.normalized(); pole = V(r.get("pole", [0, 0, -1])); pole = (pole - u * pole.dot(u)).normalized()
    c = (A * A + D * D - F * F) / (2 * A * D); E = S + u * (A * c) + pole * (A * math.sqrt(max(0, 1 - c * c)))
    aim(a["upper"], (E - S).normalized()); aim(a["fore"], (S + u * D - at("elbow." + s)).normalized())
    aim(a["hand"], V(r["hand"]) if r.get("hand") else (S + u * D - at("elbow." + s)).normalized())

def cloth_colors():                        # تی‌شرتِ آستین‌کوتاه، شلوارِ تیره، کفشِ سفید: دست‌ها با رنگِ پوست از زمینه جدا می‌شود
    mats = {}
    for n, c in (("tee", (0.16, 0.18, 0.21, 1)), ("pants", (0.015, 0.015, 0.02, 1)), ("arm", (0.52, 0.29, 0.19, 1)), ("shoe", (0.05, 0.06, 0.1, 1))):
        m = mats[n] = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = c; b.inputs["Roughness"].default_value = 0.85
        if n in ("tee", "pants"):          # چینِ پارچه؛ پارچهٔ تخت در عکسِ نهایی نقاشی می‌شود
            N, L = m.node_tree.nodes, m.node_tree.links; tex, bump = N.new("ShaderNodeTexNoise"), N.new("ShaderNodeBump")
            tex.inputs["Scale"].default_value, tex.inputs["Detail"].default_value, tex.inputs["Distortion"].default_value = 7, 5, 1.6
            bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.75, 0.03
            L.new(tex.outputs["Fac"], bump.inputs["Height"]); L.new(bump.outputs["Normal"], b.inputs["Normal"])
    B = ARM.data.bones; hip = B[ROLES["leg.L"]["upper"]].head_local.z
    arms = [(B[ROLES["arm." + s]["upper"]].head_local.copy(), B[ROLES["arm." + s]["fore"]].head_local.copy()) for s in "LR"]
    def bare(c):
        for a, e in arms:
            d = e - a; t = (c - a).dot(d) / d.length_squared
            if t > 0.62 and (c.x > 0) == (a.x > 0) and (c - a - d * t).length < 0.27 and abs(c.x) > abs(a.x) + 0.04: return True
        return False
    print("MESHES", [o.name for o in built["meshes"]])
    for o in built["meshes"]:
        if "suit" in o.name:
            o.data.materials.clear(); [o.data.materials.append(mats[n]) for n in ("tee", "pants", "arm")]
            for p in o.data.polygons:
                c = o.matrix_world @ p.center; p.material_index = 2 if bare(c) else 1 if c.z < hip + 0.10 else 0
        elif "shoe" in o.name:            # ساقِ جورابِ همان مش، هم‌رنگِ شلوار
            o.data.materials.clear(); [o.data.materials.append(mats[n]) for n in ("shoe", "pants")]
            for p in o.data.polygons: p.material_index = 1 if (o.matrix_world @ p.center).z > 0.11 else 0
cloth_colors()

def low():                                 # پایین‌ترین نقطهٔ بدن و لباس در همین حالت
    dg = bpy.context.evaluated_depsgraph_get(); z = 9; pts = []
    for o in built["meshes"]:
        e = o.evaluated_get(dg); me = e.to_mesh(); W = e.matrix_world
        pts += [W @ me.vertices[i].co for i in range(0, len(me.vertices), 7)]; e.to_mesh_clear()
    return min(p.z for p in pts), pts

def box(name, size, loc, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.active_object; o.scale = size; o.name = name
    m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1); o.data.materials.append(m); return o

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); SC.collection.objects.link(cam); SC.camera = cam; cam.data.lens = 50
for loc, e, s in (((-2.5, -3, 3.5), 260, 2.5), ((3, -1.5, 2.2), 110, 2), ((0, 3, 3), 120, 2)):
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e; l.data.size = s; l.location = loc; SC.collection.objects.link(l)
    l.rotation_euler = (Vector((0, 0, 0.9)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
w = bpy.data.worlds.new("w"); SC.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.77, 0.8, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
SC.render.engine = "BLENDER_EEVEE_NEXT"; SC.render.resolution_x, SC.render.resolution_y = 512, 896; SC.eevee.taa_render_samples = 24
try: SC.view_settings.view_transform = "Standard"
except Exception: pass
def planks(m, a, b, scale=1.0, vertical=False):   # رگه و درزِ چوب
    N, L = m.node_tree.nodes, m.node_tree.links; tc, mp, br, no, mx = (N.new("ShaderNode" + k) for k in ("TexCoord", "Mapping", "TexBrick", "TexNoise", "MixRGB"))
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value, br.inputs["Mortar"].default_value = (*a, 1), (*b, 1), (*[x * 0.72 for x in a], 1)
    br.inputs["Scale"].default_value, br.inputs["Mortar Size"].default_value, br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = scale, 0.0022, 1.4, 0.13
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 3, 8; mp.inputs["Scale"].default_value = (1, 1, 1)
    st = N.new("ShaderNodeMapping"); st.inputs["Scale"].default_value = (0.6, 0.6, 14) if not vertical else (14, 14, 0.8)
    if not vertical: st.inputs["Scale"].default_value = (0.8, 16, 1)
    L.new(tc.outputs["Object"], mp.inputs["Vector"]); L.new(mp.outputs["Vector"], br.inputs["Vector"]); L.new(tc.outputs["Object"], st.inputs["Vector"]); L.new(st.outputs["Vector"], no.inputs["Vector"])
    mx.blend_type = "MULTIPLY"; mx.inputs["Fac"].default_value = 0.45; L.new(br.outputs["Color"], mx.inputs["Color1"]); L.new(no.outputs["Fac"], mx.inputs["Color2"])
    B = N["Principled BSDF"]; L.new(mx.outputs["Color"], B.inputs["Base Color"]); B.inputs["Roughness"].default_value = 0.38

def solid(name, size, loc, color):          # جعبه با اندازهٔ واقعی (نقشِ چوب کشیده نشود)
    o = box(name, size, loc, color); bpy.context.view_layer.update(); o.data.transform(Matrix.Diagonal((*size, 1))); o.scale = (1, 1, 1); return o

floor = solid("floor", (14, 14, 0.02), (0, 0, -0.012), (0.55, 0.5, 0.45)); planks(floor.data.materials[0], (0.50, 0.33, 0.19), (0.40, 0.25, 0.14))

def view(m, seed):                          # بیرونِ پنجره: درخت‌های محو و آسمانِ روشن (سبزیِ تخت در عکسِ نهایی همان‌طور تخت می‌ماند)
    N, L = m.node_tree.nodes, m.node_tree.links; tc, no, sx, ad, rp, em = (N.new("ShaderNode" + k) for k in ("TexCoord", "TexNoise", "SeparateXYZ", "Math", "ValToRGB", "Emission"))
    mp = N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (seed * 3, 0, seed); no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 2.6, 1.5
    L.new(tc.outputs["Object"], mp.inputs["Vector"]); L.new(mp.outputs["Vector"], no.inputs["Vector"]); L.new(tc.outputs["Object"], sx.inputs["Vector"])
    ad.operation = "MULTIPLY_ADD"; ad.inputs[1].default_value = 0.34; L.new(sx.outputs["Z"], ad.inputs[0]); L.new(no.outputs["Fac"], ad.inputs[2]); L.new(ad.outputs[0], rp.inputs["Fac"])
    e = rp.color_ramp.elements; e[0].position, e[0].color = 0.22, (0.10, 0.16, 0.07, 1); e[1].position, e[1].color = 0.78, (0.95, 0.98, 1.0, 1)
    k = e.new(0.42); k.color = (0.28, 0.38, 0.19, 1); k = e.new(0.58); k.color = (0.70, 0.78, 0.66, 1)
    L.new(rp.outputs["Color"], em.inputs["Color"]); em.inputs["Strength"].default_value = 1.05; L.new(em.outputs[0], N["Material Output"].inputs["Surface"])

def room(c, az, h, back):                   # دیوارِ روشن با پنجره‌های بزرگ پشتِ آدم، رو به دوربین
    out = []; turnz = Matrix.Translation(Vector((c.x, c.y, 0))) @ Matrix.Rotation(az, 4, "Z")
    def put(name, size, loc, color, glow=0):
        o = solid(name, size, (0, 0, 0), color); o.matrix_world = turnz @ Matrix.Translation(Vector(loc))
        if glow: b = o.data.materials[0].node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = glow
        out.append(o); return o
    put("wall", (14, 0.1, 4), (0, back, 2), (0.62, 0.59, 0.54)); put("base", (14, 0.04, 0.1), (0, back - 0.07, 0.05), (0.8, 0.79, 0.76))
    for x in (-3.3, -1.15, 1.15, 3.3):
        view(put("glass", (1.5, 0.02, 1.9), (x, back - 0.055, 1.75), (0.8, 0.9, 1.0)).data.materials[0], x)
        for dx in (-0.76, 0, 0.76): put("frame", (0.05, 0.06, 2.0), (x + dx, back - 0.09, 1.75), (0.16, 0.16, 0.17))
        for z in (0.78, 1.95, 2.72): put("frame", (1.57, 0.06, 0.05), (x, back - 0.09, z), (0.16, 0.16, 0.17))
    return out

def mat(c, long, across):                   # زیراندازِ ورزش زیرِ حرکتِ روی زمین
    o = solid("mat", (0.72, max(1.8, long + 0.25), 0.014), (c.x, c.y, -0.0045), (0.07, 0.16, 0.19)); return [o]

for name, P in POSES.items():
    if ONLY and name not in ONLY: continue
    for pb in PB: pb.matrix_basis = Matrix.Identity(4)
    ARM.location = (0, 0, 0); upd()
    extra = []
    for ax, deg in (P.get("root") or []): turn(ROLES["hips"], {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[ax], deg)
    sp = ROLES["spine"]
    for ax, deg in (P.get("spine") or []):
        for b in sp: turn(b, {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[ax], deg / len(sp))
    for s in "LR":
        a, l = ROLES["arm." + s], ROLES["leg." + s]
        if f"foot.{s}" not in P: P[f"foot.{s}"] = "flat"
        for key, bone in (("thigh", l["upper"]), ("shin", l["lower"]), ("foot", l["foot"]), ("clav", a["clavicle"]), ("arm", a["upper"]), ("fore", a["fore"]), ("hand", a["hand"])):
            if P.get(f"{key}.{s}") == "flat":
                b = ARM.data.bones[bone]; aim(bone, (b.tail_local - b.head_local).normalized())
            elif P.get(f"{key}.{s}"): aim(bone, V(P[f"{key}.{s}"]))
            elif key == "hand" and P.get(f"fore.{s}"): aim(bone, V(P[f"fore.{s}"]))
    for s, r in (P.get("reach") or []): reach(s, r)
    for ax, deg in (P.get("head") or []):
        for b in [*ROLES["neck"], ROLES["head"]]: turn(b, {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[ax], deg / (len(ROLES["neck"]) + 1))
    if P.get("fist"):                       # انگشت‌ها جمع می‌شود (گرفتنِ پا، آرنج)
        for s in P["fist"]:
            for fn, chain in (ROLES.get("fingers." + s) or {}).items():
                if fn != "thumb":
                    for b in chain: PB[b].rotation_mode = "XYZ"; PB[b].rotation_euler.x += math.radians(38)
    z, pts = low(); ARM.location.z -= z; upd()
    for p in pts: p.z -= z
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), 0)); hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    for b in P.get("boxes") or []:          # [پهنا, ژرفا, بلندی, چپ, جلو, بالا, رنگ]؛ «edge» = چسبیده به لبهٔ بدن، «beside» = چسبیده به ساعدِ همان طرف
        loc = [b["at"][0], -b["at"][1], b["at"][2]]
        if b.get("edge") == "front": loc[1] = lo.y - b["size"][1] / 2 + b.get("in", 0)
        if b.get("edge") == "back": loc[1] = hi.y + b["size"][1] / 2 - b.get("in", 0)
        if b.get("beside"):                 # ستونی که ساعدِ همین طرف (R یا L) به رویهٔ داخلی‌اش تکیه دارد
            e, k = at("elbow." + b["beside"]), at("hand." + b["beside"]); side = -1 if b["beside"] == "R" else 1
            loc[0] = (min if side < 0 else max)(e.x, k.x) + side * (0.035 + b["size"][0] / 2); loc[1] = (e.y + k.y) / 2
        o = solid("prop", b["size"], loc, b.get("color", (0.8, 0.78, 0.74))); extra.append(o)
        if b.get("color") and b["color"][0] > b["color"][2] * 1.3: planks(o.data.materials[0], tuple(x * 0.75 for x in b["color"]), tuple(x * 0.6 for x in b["color"]), vertical=True)
    c = (lo + hi) / 2; h = hi.z; az = math.radians(P.get("view", 0)); half = max(h * 0.56, 0.45)
    wide = max((Vector((p.x, p.y, 0)) - Vector((c.x, c.y, 0))).dot(Vector((math.cos(az), math.sin(az), 0))) for p in pts)
    narrow = min((Vector((p.x, p.y, 0)) - Vector((c.x, c.y, 0))).dot(Vector((math.cos(az), math.sin(az), 0))) for p in pts)
    half = max(half, max(wide, -narrow) * 1.12 * 896 / 512)
    half = P.get("half", half)            # نمای نزدیک («گوینده»): نیمِ بلندیِ کادر به متر، با «aim» بلندیِ مرکزِ کادر
    if P.get("room", True): extra += room(c, az, h, P.get("back", 2.6))
    if P.get("mat", h < 1.05): extra += mat(c, hi.y - lo.y, hi.x - lo.x)
    dist = half / math.tan(cam.data.angle_y / 2 if cam.data.sensor_fit == "VERTICAL" else math.atan(18 / 50 * 1)); aimz = P.get("aim", h * 0.5)
    cam.location = (c.x + math.sin(az) * dist, c.y - math.cos(az) * dist, aimz + P.get("up", 0.25)); cam.rotation_euler = (Vector((c.x, c.y, aimz)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    SC.render.filepath = os.path.join(OUT, name + ".png"); bpy.ops.render.render(write_still=True); print("POSE", name, round(h, 2), flush=True)
    for o in extra: bpy.data.objects.remove(o, do_unlink=True)
print("POSEEND")
