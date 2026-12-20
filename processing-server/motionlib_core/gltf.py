"""خواندنِ امنِ glTF / GLB / VRM (بدونِ اجرای هیچ کد) — اسکلت، انیمیشن، آمارِ مدل و مجوزِ VRM.

برای دو کار: (۱) وارسیِ مدل‌های بارگذاری‌شده (تعدادِ مثلث، استخوان، بافت، مجوز) و (۲) استخراجِ اسکلت و کلیپ‌های یک فایل
تا مثلِ BVH بازهدف‌گیری شوند. بارکنندهٔ ما فقط JSON و باینریِ GLB را می‌خواند؛ مراجعِ بیرونی (uri به فایل/اینترنت) رد می‌شوند.

نمادهای اصلی: GltfError، Gltf، load_bytes، summary، skeleton_nodes، rig_and_source، clips، humanoid_map، vrm_meta،
MAX_BYTES، MAX_NODES.
"""
from __future__ import annotations

import base64
import json
import struct

import numpy as np

from . import bvh
from . import quat as Q
from . import retarget as R

MAX_BYTES = 120 * 1024 * 1024
MAX_JSON = 24 * 1024 * 1024
MAX_NODES = 6000
GLB_MAGIC = 0x46546C67


class GltfError(ValueError):
    """فایلِ glTF/GLB نامعتبر یا ناامن (پیامِ فارسی)."""


class Gltf:
    """محتوای بازشدهٔ یک glTF: json، بافرها (bytes)، و دسترسی به accessorها به‌صورتِ آرایهٔ numpy."""

    def __init__(self, js, buffers):
        """js: دیکشنریِ JSON؛ buffers: فهرستِ bytes برای هر buffer."""
        self.js = js
        self.buffers = buffers

    def accessor(self, idx):
        """accessor ⇒ آرایهٔ numpy (n, comps) با float64 (یا عددِ صحیح برای اندیس‌ها). فقط بدونِ sparse."""
        acc = self.js["accessors"][idx]
        comp = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[acc["componentType"]]
        ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16, "MAT3": 9, "MAT2": 4}[acc["type"]]
        n = acc["count"]
        if "bufferView" not in acc:
            return np.zeros((n, ncomp))
        bv = self.js["bufferViews"][acc["bufferView"]]
        buf = self.buffers[bv["buffer"]]
        off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        item = np.dtype(comp).itemsize * ncomp
        stride = bv.get("byteStride") or item
        if off + stride * (n - 1) + item > len(buf):
            raise GltfError("accessor خارج از بافر است.")
        if stride == item:
            arr = np.frombuffer(buf, dtype=comp, count=n * ncomp, offset=off).reshape(n, ncomp)
        else:
            arr = np.empty((n, ncomp), dtype=comp)
            for i in range(n):
                arr[i] = np.frombuffer(buf, dtype=comp, count=ncomp, offset=off + i * stride)
        if acc.get("normalized") and comp != np.float32:
            arr = arr.astype(np.float64) / float(np.iinfo(comp).max)
        return arr.astype(np.float64) if comp == np.float32 or acc.get("normalized") else arr


def load_bytes(data):
    """بایت‌های .glb یا .gltf(JSON) ⇒ Gltf. خطا: GltfError (حجم، ساختار، مراجعِ بیرونی)."""
    if len(data) > MAX_BYTES:
        raise GltfError("فایل بیش از حدِ مجاز بزرگ است.")
    buffers = []
    if len(data) >= 12 and struct.unpack("<I", data[:4])[0] == GLB_MAGIC:
        ver, length = struct.unpack("<II", data[4:12])
        if ver != 2 or length > len(data):
            raise GltfError("GLB نامعتبر (نسخه یا طول).")
        pos = 12
        js = None
        binchunk = b""
        while pos + 8 <= length:
            clen, ctype = struct.unpack("<II", data[pos:pos + 8])
            body = data[pos + 8:pos + 8 + clen]
            if len(body) < clen:
                raise GltfError("GLB ناقص است.")
            if ctype == 0x4E4F534A:
                if clen > MAX_JSON:
                    raise GltfError("بخشِ JSON بیش از حد بزرگ است.")
                js = json.loads(body.decode("utf-8"))
            elif ctype == 0x004E4942 and not binchunk:
                binchunk = body
            pos += 8 + clen + (-clen % 4)
        if js is None:
            raise GltfError("GLB بدونِ JSON است.")
        buffers = [binchunk]
        for i, b in enumerate(js.get("buffers", [])):
            if i == 0 and "uri" not in b:
                continue
            buffers.append(_uri_bytes(b.get("uri", "")))
        buffers = buffers[:max(len(js.get("buffers", [])), 1)]
    else:
        try:
            js = json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            raise GltfError("فایل نه GLB است نه glTF.") from e
        for b in js.get("buffers", []):
            buffers.append(_uri_bytes(b.get("uri", "")))
    if not isinstance(js, dict) or js.get("asset", {}).get("version", "2.0")[:1] != "2":
        raise GltfError("فقط glTF نسخهٔ ۲ پشتیبانی می‌شود.")
    if len(js.get("nodes", [])) > MAX_NODES:
        raise GltfError("تعدادِ گره‌ها بیش از حد است.")
    for img in js.get("images", []):
        u = img.get("uri", "")
        if u and not u.startswith("data:"):
            raise GltfError("تصویرِ بیرونی (uri) پذیرفته نمی‌شود؛ مدل را به‌صورتِ GLB یکپارچه بسازید.")
    return Gltf(js, buffers)


def _uri_bytes(uri):
    """فقط data-URI (base64) پذیرفته می‌شود؛ هر مرجعِ فایل/اینترنتی رد می‌شود."""
    if not uri.startswith("data:"):
        raise GltfError("بافرِ بیرونی (uri) پذیرفته نمی‌شود؛ مدل را به‌صورتِ GLB یکپارچه بسازید.")
    try:
        return base64.b64decode(uri.split(",", 1)[1])
    except Exception as e:  # noqa: BLE001
        raise GltfError("data-URI خراب است.") from e


def _tri_count(g):
    """مجموعِ مثلث‌های همهٔ مش‌ها (فقط primitive حالتِ ۴ = مثلث‌ها)."""
    total = 0
    for m in g.js.get("meshes", []):
        for p in m.get("primitives", []):
            if p.get("mode", 4) != 4:
                continue
            if "indices" in p:
                total += g.js["accessors"][p["indices"]]["count"] // 3
            else:
                total += g.js["accessors"][p["attributes"]["POSITION"]]["count"] // 3
    return int(total)


def _vert_count(g):
    """مجموعِ رأس‌های همهٔ primitiveها."""
    return int(sum(g.js["accessors"][p["attributes"]["POSITION"]]["count"] for m in g.js.get("meshes", []) for p in m.get("primitives", [])
                  if "POSITION" in p.get("attributes", {})))


def vrm_meta(g):
    """فراداده/مجوزِ VRM (نسخهٔ ۰ یا ۱)؛ None اگر VRM نیست. خروجی: dict(version, name, author, license, commercial, avatar_permission…)."""
    ext = g.js.get("extensions", {})
    if "VRMC_vrm" in ext:
        m = ext["VRMC_vrm"].get("meta", {})
        return {"version": "1.0", "name": m.get("name"), "author": ", ".join(m.get("authors", []) or []),
                "license_url": m.get("licenseUrl"), "commercial": m.get("commercialUsage"),
                "avatar_permission": m.get("avatarPermission"), "credit": m.get("creditNotation"),
                "redistribution": m.get("allowRedistribution"), "modification": m.get("modification")}
    if "VRM" in ext:
        m = ext["VRM"].get("meta", {})
        return {"version": "0.x", "name": m.get("title"), "author": m.get("author"), "license_url": m.get("otherLicenseUrl"),
                "license_name": m.get("licenseName"), "commercial": m.get("commercialUssageName"),
                "avatar_permission": m.get("allowedUserName"), "credit": None, "redistribution": None, "modification": None}
    return None


def humanoid_map(g):
    """نگاشتِ استخوان‌های VRM (نام‌ها = نام‌های NM-H22) ⇒ شمارهٔ گره؛ {} اگر VRM نیست."""
    ext = g.js.get("extensions", {})
    out = {}
    if "VRMC_vrm" in ext:
        for k, v in (ext["VRMC_vrm"].get("humanoid", {}).get("humanBones", {}) or {}).items():
            if isinstance(v, dict) and "node" in v:
                out[k] = int(v["node"])
    elif "VRM" in ext:
        for hb in ext["VRM"].get("humanoid", {}).get("humanBones", []) or []:
            if "bone" in hb and "node" in hb:
                out[hb["bone"]] = int(hb["node"])
    return out


def summary(g):
    """آمارِ مدل برای وارسی: مثلث، رأس، مواد، بافت، پوست‌ها، استخوان‌ها، انیمیشن‌ها، افزونه‌ها، بزرگ‌ترین بافت، VRM."""
    js = g.js
    skins = js.get("skins", [])
    joints = set()
    for s in skins:
        joints.update(s.get("joints", []))
    names = [js["nodes"][j].get("name", "node%d" % j) for j in sorted(joints)] if joints else []
    return {
        "triangles": _tri_count(g), "vertices": _vert_count(g), "meshes": len(js.get("meshes", [])),
        "materials": len(js.get("materials", [])), "textures": len(js.get("textures", [])), "images": len(js.get("images", [])),
        "skins": len(skins), "bones": len(joints), "bone_names": names[:200], "animations": len(js.get("animations", [])),
        "animation_names": [a.get("name", "anim%d" % i) for i, a in enumerate(js.get("animations", []))],
        "extensions": sorted(js.get("extensionsUsed", [])), "morph_targets": sum(len(p.get("targets", [])) for m in js.get("meshes", [])
                                                                                  for p in m.get("primitives", [])),
        "vrm": vrm_meta(g), "generator": js.get("asset", {}).get("generator"),
    }


def _node_parent(js):
    """گره ⇒ والد (از روی فهرستِ children)."""
    par = {}
    for i, n in enumerate(js.get("nodes", [])):
        for c in n.get("children", []):
            par[c] = i
    return par


def skeleton_nodes(g, skin=0):
    """گره‌های اسکلت (مفصل‌های پوست + همهٔ اجدادشان تا ریشه) به ترتیبِ والد-پیش-از-فرزند. خروجی: list[int] گره."""
    js = g.js
    skins = js.get("skins", [])
    if not skins:
        raise GltfError("این مدل اسکلت (skin) ندارد.")
    par = _node_parent(js)
    keep = set(skins[min(skin, len(skins) - 1)].get("joints", []))
    for j in list(keep):
        p = par.get(j)
        while p is not None:
            keep.add(p)
            p = par.get(p)
    order, seen = [], set()

    def visit(i):
        """پیمایشِ پیش‌ترتیب برای حفظِ ترتیبِ والد پیش از فرزند."""
        if i in seen or i not in keep:
            return
        seen.add(i)
        order.append(i)
        for c in js["nodes"][i].get("children", []):
            visit(c)

    for i in sorted(keep):
        if i not in par or par[i] not in keep:
            visit(i)
    return order


def _trs(node):
    """گره ⇒ (t, q, s) محلی؛ اگر ماتریس داده شده باشد تجزیه می‌شود."""
    if "matrix" in node:
        m = np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
        t = m[:3, 3]
        sx, sy, sz = (np.linalg.norm(m[:3, c]) for c in range(3))
        rm = m[:3, :3] / np.array([max(sx, 1e-12), max(sy, 1e-12), max(sz, 1e-12)])
        return t, Q.from_matrix(rm), np.array([sx, sy, sz])
    return (np.array(node.get("translation", [0, 0, 0]), dtype=np.float64), np.array(node.get("rotation", [0, 0, 0, 1]), dtype=np.float64),
            np.array(node.get("scale", [1, 1, 1]), dtype=np.float64))


def rig_and_source(g, skin=0, anim=None, fps=30.0):
    """اسکلتِ مدل و (اختیاری) یک انیمیشنِ آن را به شکلِ ``bvh.Source`` برمی‌گرداند تا با ``retarget`` استفاده شود.

    ورودی: g، skin، anim (شمارهٔ انیمیشن یا None برای فقط استراحت)، fps.
    خروجی: (src، nodes) — src.rest_rot = چرخشِ محلیِ استراحت؛ src.rot = چرخشِ محلیِ هر فریم؛ nodes = گرهٔ glTF هر مفصل.
    مقیاسِ اجدادِ بی‌یکنواخت پشتیبانی نمی‌شود؛ مقیاسِ هم‌اندازه در offset پخته می‌شود.
    """
    js = g.js
    nodes = skeleton_nodes(g, skin)
    idx = {n: i for i, n in enumerate(nodes)}
    par = _node_parent(js)
    names, parent, offset, rest = [], [], [], []
    cum_scale = {}
    used = set()
    for n in nodes:
        t, q, s = _trs(js["nodes"][n])
        p = par.get(n)
        ps = cum_scale.get(p, 1.0) if p in idx else 1.0
        nm = js["nodes"][n].get("name") or "node%d" % n
        if nm in used:
            nm = "%s_%d" % (nm, n)
        used.add(nm)
        names.append(nm)
        parent.append(idx[p] if p in idx else -1)
        offset.append(t * ps)
        rest.append(q)
        cum_scale[n] = ps * float(np.mean(np.abs(s)))
    offset = np.array(offset)
    rest = np.array(rest)
    f = 1
    rot = rest[None].copy()
    root_pos = np.zeros((1, 3))
    trans = None
    if anim is not None:
        a = js["animations"][anim]
        dur = 0.0
        samp = {}
        for ch in a.get("channels", []):
            tgt = ch["target"]
            if tgt.get("node") not in idx or tgt.get("path") not in ("rotation", "translation"):
                continue
            s = a["samplers"][ch["sampler"]]
            tin = g.accessor(s["input"])[:, 0]
            out = g.accessor(s["output"])
            if s.get("interpolation") == "CUBICSPLINE":
                out = out[1::3]
            samp[(tgt["node"], tgt["path"])] = (tin, out, s.get("interpolation", "LINEAR"))
            dur = max(dur, float(tin[-1]))
        f = max(2, int(round(dur * fps)) + 1)
        times = np.arange(f) / fps
        rot = np.broadcast_to(rest, (f,) + rest.shape).copy()
        root_pos = np.zeros((f, 3))
        for (n, path), (tin, out, mode) in samp.items():
            if path == "rotation":
                rot[:, idx[n]] = _sample_q(tin, out, times, mode)
        # جابه‌جاییِ لگن: کانالِ translationِ مفصلِ لگن (در محورِ والدش) × مقیاسِ اجداد
        hips_j = _hips_guess(names, parent)
        trans = np.broadcast_to(offset[:, None, :].transpose(1, 0, 2), (f,) + offset.shape).copy()
        key = (nodes[hips_j], "translation")
        if key in samp:
            tin, out, mode = samp[key]
            ps = cum_scale.get(par.get(nodes[hips_j]), 1.0) if par.get(nodes[hips_j]) in idx else 1.0
            trans[:, hips_j] = np.stack([np.interp(times, tin, out[:, k]) for k in range(3)], axis=1) * ps
    ends = {}
    src = bvh.Source(names=names, parent=parent, offset=offset, ends=ends, rot=rot, root_pos=root_pos, fps=float(fps), rest_rot=rest, trans=trans)
    return src, nodes


def _hips_guess(names, parent):
    """مفصلِ لگن: نامی با hips/pelvis، وگرنه نخستین مفصلی که ≥۳ فرزند دارد، وگرنه صفر."""
    low = [n.lower() for n in names]
    for i, n in enumerate(low):
        if "hips" in n or "pelvis" in n:
            return i
    ch = [0] * len(names)
    for p in parent:
        if p >= 0:
            ch[p] += 1
    return next((i for i, c in enumerate(ch) if c >= 3), 0)


def _sample_q(tin, out, times, mode):
    """نمونه‌برداریِ کانالِ چرخش در زمان‌های times (slerp یا پله‌ای)."""
    out = Q.hemisphere(out)
    idx = np.searchsorted(tin, times, side="right") - 1
    idx = np.clip(idx, 0, len(tin) - 1)
    nxt = np.minimum(idx + 1, len(tin) - 1)
    if mode == "STEP":
        return out[idx]
    span = np.maximum(tin[nxt] - tin[idx], 1e-9)
    a = np.clip((times - tin[idx]) / span, 0, 1)
    a = np.where(nxt == idx, 0.0, a)
    return Q.slerp(out[idx], out[nxt], a[:, None])


def clips(g, fps=30.0, skin=0):
    """همهٔ انیمیشن‌های فایل ⇒ فهرستِ (نام، Source). فایلِ بی‌انیمیشن ⇒ []."""
    out = []
    for i, a in enumerate(g.js.get("animations", [])):
        src, _ = rig_and_source(g, skin=skin, anim=i, fps=fps)
        out.append((a.get("name") or "anim%d" % i, src))
    return out


def inline_gltf(path):
    """فقط برای منبع‌های **مورد اعتماد و محلی** (کتابخانهٔ داخلی): یک .gltf با .bin کناری را به بایت‌های glTF با بافرِ درون‌خط تبدیل می‌کند.

    بارگذاریِ کاربر هرگز از این تابع نمی‌گذرد (آن‌ها باید GLB یکپارچه یا data-URI باشند). خروجی: bytes (JSON).
    """
    import os
    with open(path, "rb") as fh:
        js = json.loads(fh.read().decode("utf-8"))
    base = os.path.dirname(os.path.abspath(path))
    for b in js.get("buffers", []):
        u = b.get("uri", "")
        if u and not u.startswith("data:"):
            full = os.path.abspath(os.path.join(base, u))
            if not full.startswith(base):
                raise GltfError("مسیرِ بافر بیرون از پوشه است.")
            with open(full, "rb") as fh:
                b["uri"] = "data:application/octet-stream;base64," + base64.b64encode(fh.read()).decode("ascii")
    return json.dumps(js).encode("utf-8")
