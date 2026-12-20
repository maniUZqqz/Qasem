# -*- coding: utf-8 -*-
"""دادهٔ ساختگی برای آزمونِ «مدل سه‌بعدی از عکس محصول» — بدونِ هیچ مدلِ هوش مصنوعی و عکسِ واقعی.

یک «بطری» با پروفیلِ چرخشی (مش با رنگِ رأس، یک تکهٔ شناور، یک سوراخِ کوچک و کمی نویز) و عکسِ بریدهٔ هم‌شکلش (با راه‌راهِ رنگی تا
تصویرکردنِ عکس روی مدل دیده شود). برای: آزمون‌های واحد، آزمونِ خودکارِ سرورِ پردازش (product3d.selftest) و آزمونِ Blender روی سایت.

Synthetic bottle mesh + matching cut-out photo for unit tests and the node selftest. numpy (+ Pillow for the photo).
"""
import json
import math
import os

import numpy as np

import p3d_mesh as M


def bottle_profile(t):
    """شعاعِ بطری در ارتفاعِ نسبیِ t (۰..۱): بدنهٔ استوانه‌ای، شانهٔ گرد و گردنِ باریک. ورودی: t (آرایه). خروجی: شعاع (آرایه)."""
    body = 0.5
    neck = 0.17
    r = np.where(t < 0.62, body, np.where(t < 0.8, neck + (body - neck) * (0.5 + 0.5 * np.cos((t - 0.62) / 0.18 * math.pi)), neck))
    cap = np.where(t > 0.93, 0.2, 0.0)
    r = np.where(t > 0.93, 0.2, r)
    r = np.where(t < 0.03, body * (0.6 + 0.4 * t / 0.03), r)
    return r + cap * 0.0


def make_bottle(n_theta=64, n_z=60, height=2.0, noise=0.004, seed=5, floater=True, hole=True):
    """مشِ بطری (Z بالا، جلوی مدل در −Y) با رنگِ رأس. خروجی: (verts N×3 float32، faces M×3 int32، colors N×3 uint8).

    floater: یک کرهٔ کوچکِ جدا کنارش؛ hole: چند وجهِ حذف‌شده روی بدنه؛ noise: نویزِ رأس.
    """
    rng = np.random.RandomState(seed)
    th = np.linspace(0, 2 * math.pi, n_theta, endpoint=False)
    zs = np.linspace(0, 1, n_z)
    r = bottle_profile(zs)
    verts, cols = [], []
    for z, rr in zip(zs, r):
        for t in th:
            verts.append((rr * math.cos(t), rr * math.sin(t), z * height - height / 2))
            stripe = 0.5 + 0.5 * math.sin(t * 3.0 + z * 6.0)
            cols.append((int(40 + 180 * stripe), int(90 + 80 * z), int(200 - 150 * stripe)))
    faces = []
    for k in range(n_z - 1):
        for i in range(n_theta):
            j = (i + 1) % n_theta
            a, b, c, d = k * n_theta + i, k * n_theta + j, (k + 1) * n_theta + i, (k + 1) * n_theta + j
            faces += [(a, b, c), (b, d, c)]
    v = np.array(verts, dtype=np.float64)
    nv = len(v)
    # سرپوشِ پایین و بالا
    for k, zc in ((0, -height / 2), (n_z - 1, height / 2 - 0.0)):
        c = len(v)
        v = np.vstack([v, [0.0, 0.0, zc]])
        cols.append((120, 120, 120))
        for i in range(n_theta):
            j = (i + 1) % n_theta
            a, b = k * n_theta + i, k * n_theta + j
            faces.append((c, b, a) if k == 0 else (c, a, b))
    f = np.array(faces, dtype=np.int64)
    v += rng.randn(*v.shape) * noise
    if hole:
        keep = np.ones(len(f), dtype=bool)
        keep[len(f) // 2:len(f) // 2 + 6] = False
        f = f[keep]
    if floater:
        s = np.array([(math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)) for a in np.linspace(0.1, 3.0, 8) for b in np.linspace(0, 6.2, 10)]) * 0.08
        sf = []
        w = 10
        for a in range(7):
            for b in range(w - 1):
                p = a * w + b
                sf += [(p, p + 1, p + w), (p + 1, p + w + 1, p + w)]
        base = len(v)
        v = np.vstack([v, s + [1.4, 0.0, 0.2]])
        cols += [(255, 255, 0)] * len(s)
        f = np.vstack([f, np.array(sf) + base])
    return v.astype(np.float32), f.astype(np.int32), np.array(cols, dtype=np.uint8)


def make_photo(path, verts=None, faces=None, size=512, with_alpha=True):
    """عکسِ بریدهٔ بطری (RGBA) از روی سیلوئتِ مشِ بی‌نویز، با راه‌راهِ عمودیِ رنگی. ورودی: path، (اختیاری) مش. خروجی: dict(mask، path).

    اگر with_alpha=False پس‌زمینهٔ سفیدِ کدر می‌گذارد (برای آزمونِ حذفِ پس‌زمینه).
    """
    from PIL import Image
    if verts is None:
        verts, faces, _c = make_bottle(noise=0.0, floater=False, hole=False)
    pts = M.sample_surface(verts, faces, 150000)
    mask = M.front_mask(pts, size)
    h = w = size
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.zeros((h, w, 4), dtype=np.uint8)
    img[..., 0] = (120 + 110 * np.sin(xx / 14.0)).astype(np.uint8)
    img[..., 1] = (110 + 80 * yy / h).astype(np.uint8)
    img[..., 2] = (190 - 120 * np.abs(np.sin(xx / 14.0))).astype(np.uint8)
    if with_alpha:
        img[..., 3] = np.where(mask, 255, 0).astype(np.uint8)
    else:
        img[~mask] = (255, 255, 255, 255)
        img[..., 3] = 255
    Image.fromarray(img).save(path, "PNG")
    return {"mask": mask, "path": path}


def make_job(work, formats=("glb", "fbx", "usdz", "obj", "blend"), lods=None, tex=128, size=64):
    """یک job.json ِ کاملِ مرحلهٔ build با مش و عکسِ ساختگی در پوشهٔ work می‌سازد. خروجی: (مسیرِ job.json، dict job).

    tex/size کوچک‌اند تا آزمون روی CPU سریع باشد.
    """
    os.makedirs(work, exist_ok=True)
    v, f, c = make_bottle()
    mesh = os.path.join(work, "oriented.ply")
    M.write_ply(mesh, v, f, c)
    photo = os.path.join(work, "cut_0.png")
    clean_v, clean_f, _ = make_bottle(noise=0.0, floater=False, hole=False)
    ph = make_photo(photo, clean_v, clean_f)
    pts = M.sample_surface(clean_v, clean_f, 100000)
    prm = M.projection_params(pts, ph["mask"], 0.0)
    job = {"mesh": mesh, "work": work, "out": os.path.join(work, "out"), "frames": os.path.join(work, "frames"),
           "photos": [{"cut": photo, "prm": prm, "yaw": 0.0, "weight": 1.0}],
           "dims_cm": {"height": 22.0}, "material": "plastic", "lods": lods or {"web": 1500, "high": 4000},
           "tex": {"web": tex, "high": tex}, "smooth": 1, "formats": list(formats), "fallback_color": [120, 130, 160],
           "bake_samples": 2, "source_tris": 9000,
           "render": {"samples": 6, "size": size, "turntable_frames": 6, "turntable_size": size, "turntable_samples": 4}}
    path = os.path.join(work, "job_build.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(job, fh)
    return path, job
