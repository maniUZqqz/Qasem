#!/usr/bin/env python3
"""ساختِ دادهٔ «طلایی» برای آزمونِ ریاضیِ مرورگر (frontend/tests/motionlib-runtime.test.ts): خروجیِ مرجعِ پایتون (motionlib_core) برای دو مدلِ ساختگی.

    python frontend/tests/fixtures/gen_motionlib_golden.py            (از ریشهٔ مخزن؛ فقط numpy لازم است)
مدلِ A: Z-up، ژستِ A، نامِ Mixamo، سانتی‌متر. مدلِ B: همان با پای چپِ «جداشده» (زیرِ ریشه، مثلِ پای IKِ Quaternius).
"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "processing"))
from motionlib_core import author, bvh, fixtures, packfmt, retarget  # noqa: E402
from motionlib_core import skeleton as S  # noqa: E402


def rig_json(rig):
    """Rig ⇒ لیستِ ساده."""
    return {"names": rig.names, "parent": [int(p) for p in rig.parent], "pos": rig.pos.tolist(), "rot": rig.rot.tolist(),
            "ends": {str(k): v.tolist() for k, v in rig.ends.items()}}


def model_a():
    """مدلِ زنجیره‌ایِ کامل."""
    src, _ = fixtures.make_source(zup=True, apose=True, names="mixamo", scale=100.0, nframes=2)
    return src


def model_b():
    """مدلِ با پای چپِ جداشده."""
    base, _ = fixtures.make_source(zup=True, apose=True, names="plain", scale=100.0, nframes=2)
    fi = S.INDEX["leftFoot"]
    parent = list(base.parent)
    parent[fi] = -1
    off = base.offset.copy()
    _, gp = base.fk()
    off[fi] = gp[0, fi]
    keep = [i for i in range(22) if i != S.INDEX["leftToes"]]
    remap = {old: new for new, old in enumerate(keep)}
    return bvh.Source(names=[base.names[i] for i in keep], parent=[(-1 if parent[i] < 0 else remap[parent[i]]) for i in keep], offset=off[keep], ends={},
                      rot=base.rot[:, keep], root_pos=base.root_pos, fps=30.0)


def case(src, clip_id, frames):
    """یک مورد: مدل، نگاشت، کلیپ (به‌صورتِ NM-Clip) و خروجیِ مرجع."""
    rig, _ = retarget.rig_from_bvh(src)
    roles = retarget.auto_map(rig)
    rot, root, _c = author.make(clip_id)
    blob = packfmt.pack_dict(rot, root, 30.0, {"loop": False})
    # مرجع: همان کلیپِ «کوانتیزه‌شده» (int16) تا با unpackClip یکی باشد
    qrot, qroot, fps, _ = packfmt.unpack_dict(blob)
    out = []
    for f in frames:
        res = retarget.from_nmh22(qrot[f:f + 1], qroot[f:f + 1], rig, roles)
        locs = retarget.solve_locations(rig, roles, res)
        out.append({"frame": f, "G": res["global_rot"][0].tolist(), "hips": res["hips_pos"][0].tolist(), "joint": {str(k): v[0].tolist() for k, v in res["joint_pos"].items()},
                    "locs": {str(k): v[0].tolist() for k, v in locs.items()}, "scale": res["scale"]})
    det = sorted(retarget.detached_bones(rig, roles))
    return {"rig": rig_json(rig), "roles": {k: int(v) for k, v in roles.items()}, "clip": blob, "expect": out, "detached": det}


def main():
    """نوشتنِ JSON."""
    d = {"A": case(model_a(), "wave_hello", [0, 30, 60]), "B": case(model_b(), "talk_open_palms", [0, 45, 90])}
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "motionlib-golden.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    print("wrote", p, os.path.getsize(p) // 1024, "KB; detached in B:", d["B"]["detached"])


if __name__ == "__main__":
    main()
