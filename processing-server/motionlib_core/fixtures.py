"""دادهٔ آزمونیِ ساختگی (بدونِ هیچ دادهٔ واقعی/مجوزدار): BVH و GLB/VRM با اسکلتِ NM-H22 — برای آزمون‌ها و مستندات.

  * ``make_source``  — ``bvh.Source`` با محورِ Z-up یا Y-up، ژستِ T یا A، نامِ ساده یا Mixamo و حرکتِ نرمِ ساختگی.
  * ``make_bvh``     — همان به‌صورتِ متنِ BVH.
  * ``make_glb``     — GLBِ کوچک با اسکلتِ NM-H22 (و اختیاری انیمیشن)؛ ``make_vrm_glb`` با افزونهٔ VRM.
"""
from __future__ import annotations

import json
import struct

import numpy as np

from . import bvh
from . import quat as Q
from . import skeleton as S


def make_source(zup=False, apose=False, names="plain", scale=1.0, nframes=30, fps=30.0, seed=1, amp=25.0):
    """منبعِ ساختگی با اسکلتِ NM-H22 ولی محور/نام/ژستِ استراحتِ دلخواه. خروجی: (Source، rot اصلیِ NM-H22 (f,22,4))."""
    rng = np.random.default_rng(seed)
    M = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float) if zup else np.eye(3)
    off = S.REST_OFFSET.copy()
    if apose:
        for side in ("left", "right"):
            for b in (side + "UpperArm", side + "LowerArm", side + "Hand"):
                i = S.INDEX[b]
                a = np.radians(40)
                v = off[i]
                off[i] = np.array([v[0] * np.cos(a), -abs(v[0]) * np.sin(a), 0.0])
    off = (off @ M.T) * scale
    mx = {"mixamo": lambda b: "mixamorig:" + b[0].upper() + b[1:], "plain": lambda b: b}[names]
    t = np.linspace(0, 2 * np.pi, nframes)[:, None]
    ph = rng.uniform(0, 6.28, (1, S.NB))
    ang = amp * np.sin(t + ph) * rng.uniform(0.3, 1.0, (1, S.NB))
    rot = Q.from_euler_xyz(ang, 0.6 * ang[:, ::-1], 0.4 * ang)
    qM = Q.from_matrix(M)
    rot_src = Q.mul(Q.mul(qM, rot), Q.conj(qM))
    root = (np.array([0, 0.95, 0]) + 0.05 * np.sin(t) * np.array([1, 0.4, 1])) @ M.T * scale
    ends = {S.INDEX[k]: (np.array(v) @ M.T) * scale for k, v in S.END_OFFSET.items()}
    src = bvh.Source(names=[mx(b) for b in S.BONES], parent=list(S.PARENT), offset=off, ends=ends, rot=rot_src, root_pos=root, fps=fps)
    return src, rot


def make_bvh(**kw):
    """متنِ BVHِ ساختگی (آرگومان‌ها مثلِ make_source). خروجی: str."""
    src, _ = make_source(**kw)
    return bvh.write_source(src)


def _pad4(b: bytes, fill=b"\x00") -> bytes:
    """تا مضربِ ۴ بایت پر می‌کند."""
    return b + fill * (-len(b) % 4)


def make_glb(animated=False, skin=True, names="nmh22", extensions=None, uri=None) -> bytes:
    """GLBِ کوچک: یک مثلثِ اسکین‌شده روی اسکلتِ NM-H22 (گره‌ها = استخوان‌ها). خروجی: bytes.

    animated: یک انیمیشنِ ۱ ثانیه‌ای (چرخشِ بازوی راست و لگن)؛ skin=False ⇒ بدونِ اسکلت؛ uri: یک مرجعِ بیرونی برای آزمونِ رد‌شدن."""
    nb = S.NB
    nodes = []
    for i, b in enumerate(S.BONES):
        nd = {"name": b if names == "nmh22" else "bone%d" % i, "translation": [float(x) for x in S.REST_OFFSET[i]]}
        kids = [j for j in range(nb) if S.PARENT[j] == i]
        if kids:
            nd["children"] = kids
        nodes.append(nd)
    chunks = []
    views = []
    accs = []

    def add(data: bytes, comp, typ, count, target=None, **extra):
        """یک accessor/bufferView می‌افزاید و نمایهٔ accessor را می‌دهد."""
        off = sum(len(c) for c in chunks)
        d = _pad4(data)
        chunks.append(d)
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data)})
        a = {"bufferView": len(views) - 1, "componentType": comp, "count": count, "type": typ}
        a.update(extra)
        accs.append(a)
        return len(accs) - 1

    pos = np.array([[0, 0, 0], [0.1, 0, 0], [0, 0.1, 0]], dtype="<f4")
    a_pos = add(pos.tobytes(), 5126, "VEC3", 3, min=[0, 0, 0], max=[0.1, 0.1, 0])
    prim = {"attributes": {"POSITION": a_pos}, "mode": 4}
    js = {"asset": {"version": "2.0", "generator": "motionlib-fixture"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": nodes}
    if skin:
        joints = np.zeros((3, 4), dtype="<u2")
        weights = np.zeros((3, 4), dtype="<f4")
        weights[:, 0] = 1.0
        a_j = add(joints.tobytes(), 5123, "VEC4", 3)
        a_w = add(weights.tobytes(), 5126, "VEC4", 3)
        ibm = np.tile(np.eye(4, dtype="<f4").T, (nb, 1, 1))
        a_i = add(ibm.tobytes(), 5126, "MAT4", nb)
        prim["attributes"].update({"JOINTS_0": a_j, "WEIGHTS_0": a_w})
        js["skins"] = [{"joints": list(range(nb)), "inverseBindMatrices": a_i}]
        nodes.append({"name": "Body", "mesh": 0, "skin": 0})
        js["scenes"][0]["nodes"].append(len(nodes) - 1)
    else:
        nodes.append({"name": "Body", "mesh": 0})
        js["scenes"][0]["nodes"].append(len(nodes) - 1)
    js["meshes"] = [{"name": "Body", "primitives": [prim]}]
    js["materials"] = [{"name": "Skin", "pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.6, 0.5, 1.0]}}]
    prim["material"] = 0
    if animated:
        times = np.array([0.0, 0.5, 1.0], dtype="<f4")
        a_t = add(times.tobytes(), 5126, "SCALAR", 3, min=[0.0], max=[1.0])
        q = np.array([[0, 0, 0, 1], list(Q.from_euler_xyz(0, 0, -70)), [0, 0, 0, 1]], dtype="<f4")
        a_q = add(q.tobytes(), 5126, "VEC4", 3)
        tr = np.array([[0, 0.95, 0], [0, 0.97, 0.1], [0, 0.95, 0]], dtype="<f4")
        a_tr = add(tr.tobytes(), 5126, "VEC3", 3)
        js["animations"] = [{"name": "Test_Wave", "samplers": [{"input": a_t, "output": a_q, "interpolation": "LINEAR"}, {"input": a_t, "output": a_tr, "interpolation": "LINEAR"}],
                             "channels": [{"sampler": 0, "target": {"node": S.INDEX["rightUpperArm"], "path": "rotation"}},
                                          {"sampler": 1, "target": {"node": S.INDEX["hips"], "path": "translation"}}]}]
    js["accessors"] = accs
    js["bufferViews"] = views
    binblob = b"".join(chunks)
    js["buffers"] = [{"byteLength": len(binblob)}]
    if uri:
        js["buffers"] = [{"byteLength": len(binblob), "uri": uri}]
    if extensions:
        js.update(extensions)
    jb = _pad4(json.dumps(js).encode("utf-8"), b" ")
    total = 12 + 8 + len(jb) + 8 + len(binblob)
    return struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(jb), 0x4E4F534A) + jb + struct.pack("<II", len(binblob), 0x004E4942) + binblob


def make_vrm_glb(commercial="Allow", version="0.x", name="Fixture VRM") -> bytes:
    """GLB با افزونهٔ VRM (فقط فراداده و نگاشتِ انسان‌نما) برای آزمونِ مجوزِ VRM."""
    hb0 = [{"bone": b, "node": i} for i, b in enumerate(S.BONES)]
    if version == "0.x":
        ext = {"extensions": {"VRM": {"meta": {"title": name, "author": "Tester", "licenseName": "Other", "commercialUssageName": commercial,
                                               "allowedUserName": "Everyone"}, "humanoid": {"humanBones": hb0}}}, "extensionsUsed": ["VRM"]}
    else:
        ext = {"extensions": {"VRMC_vrm": {"meta": {"name": name, "authors": ["Tester"], "commercialUsage": commercial, "avatarPermission": "everyone"},
                                           "humanoid": {"humanBones": {b: {"node": i} for i, b in enumerate(S.BONES)}}}}, "extensionsUsed": ["VRMC_vrm"]}
    return make_glb(extensions=ext)
