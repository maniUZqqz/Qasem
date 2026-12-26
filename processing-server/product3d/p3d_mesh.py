# -*- coding: utf-8 -*-
"""ریاضیِ مش و سیلوئت برای «مدل سه‌بعدی از عکس محصول» — فقط numpy (هم در پایتونِ سرورِ پردازش و هم در پایتونِ داخلِ Blender کار می‌کند).

چه می‌کند:
  • خواندن/نوشتنِ ساده‌ترین قالبِ مش (PLY دودویی با رنگِ رأس) بی‌هیچ کتابخانهٔ بیرونی؛
  • جهت‌یابیِ مدلِ هوش مصنوعی: هر موتورِ تصویر←سه‌بعدی مدل را با جهتِ «بالا» و «جلو»ی دلخواهِ خودش می‌دهد؛ ما از بینِ ۲۴ چرخشِ مکعب
    (۶ محورِ بالا × ۴ چرخشِ افقی) آن را برمی‌گزینیم که سیلوئتِ مدل از جلو بیشترین هم‌پوشانی (IoU) را با سیلوئتِ عکس دارد؛
  • پیدا کردنِ زاویهٔ هر عکسِ اضافه (yaw) با جاروبِ ۱۵ درجه‌ای؛
  • نقشهٔ تصویرکردنِ عکس روی مدل (UV ِ متعامد) برای پختنِ بافت؛
  • سنجه‌های کیفیت که فقط به آرایه نیاز دارند (توپولوژی، پوششِ UV).

قراردادِ مختصات: Z بالا، دوربینِ «جلو» در −Y می‌ایستد و به +Y نگاه می‌کند؛ تصویرِ جلو = (X راست، Z بالا).
Mesh + silhouette math for the product-photo-to-3D pipeline. numpy only (also runs inside Blender's Python).
"""
import math
import struct

import numpy as np

# ────────────────────────────────────────────────────────── ورودی/خروجیِ PLY

_PLY_TYPES = {"char": ("b", 1), "uchar": ("B", 1), "short": ("h", 2), "ushort": ("H", 2), "int": ("i", 4), "uint": ("I", 4),
              "float": ("f", 4), "double": ("d", 8), "int8": ("b", 1), "uint8": ("B", 1), "int16": ("h", 2), "uint16": ("H", 2),
              "int32": ("i", 4), "uint32": ("I", 4), "float32": ("f", 4), "float64": ("d", 8)}


def write_ply(path, verts, faces, colors=None):
    """مش را در PLY دودویی (little-endian) می‌نویسد.

    ورودی: path؛ verts (N×3 float)، faces (M×3 int)، colors (N×3 uint8، اختیاری).
    اثر جانبی: نوشتنِ فایل.
    """
    v = np.asarray(verts, dtype="<f4").reshape(-1, 3)
    f = np.asarray(faces, dtype="<i4").reshape(-1, 3)
    head = ["ply", "format binary_little_endian 1.0", "element vertex %d" % len(v), "property float x", "property float y", "property float z"]
    if colors is not None:
        c = np.asarray(colors)
        if c.dtype != np.uint8:
            c = np.clip(np.rint(c * (255.0 if c.max() <= 1.0 else 1.0)), 0, 255).astype(np.uint8)
        c = c.reshape(-1, c.shape[-1])[:, :3]
        head += ["property uchar red", "property uchar green", "property uchar blue"]
    head += ["element face %d" % len(f), "property list uchar int vertex_indices", "end_header"]
    with open(path, "wb") as fh:
        fh.write(("\n".join(head) + "\n").encode("ascii"))
        if colors is not None:
            rec = np.empty(len(v), dtype=[("p", "<f4", 3), ("c", "u1", 3)])
            rec["p"], rec["c"] = v, c
            fh.write(rec.tobytes())
        else:
            fh.write(v.tobytes())
        rec = np.empty(len(f), dtype=[("n", "u1"), ("i", "<i4", 3)])
        rec["n"], rec["i"] = 3, f
        fh.write(rec.tobytes())


def read_ply(path):
    """PLY (دودویی یا ASCII؛ مثلثی) را می‌خواند. خروجی: dict(verts، faces، colors|None). ورودی: path."""
    with open(path, "rb") as fh:
        data = fh.read()
    end = data.index(b"end_header") + len(b"end_header")
    while data[end:end + 1] in (b"\r", b"\n"):
        end += 1
        if data[end - 1:end] == b"\n":
            break
    header = data[:end].decode("ascii", "replace").splitlines()
    fmt, elems, cur = "ascii", [], None
    for line in header:
        w = line.split()
        if not w:
            continue
        if w[0] == "format":
            fmt = w[1]
        elif w[0] == "element":
            cur = {"name": w[1], "n": int(w[2]), "props": []}
            elems.append(cur)
        elif w[0] == "property" and cur is not None:
            if w[1] == "list":
                cur["props"].append(("list", w[4], w[2], w[3]))
            else:
                cur["props"].append(("scalar", w[2], w[1]))
    body = data[end:]
    verts = faces = colors = None
    if fmt.startswith("binary"):
        endian = "<" if "little" in fmt else ">"
        pos = 0
        for el in elems:
            if el["name"] == "vertex":
                dt = np.dtype([(p[1], endian + _PLY_TYPES[p[2]][0]) for p in el["props"]])
                arr = np.frombuffer(body, dtype=dt, count=el["n"], offset=pos)
                pos += dt.itemsize * el["n"]
                verts = np.stack([arr["x"], arr["y"], arr["z"]], axis=1).astype(np.float32)
                if "red" in dt.names:
                    colors = np.stack([arr["red"], arr["green"], arr["blue"]], axis=1).astype(np.uint8)
            elif el["name"] == "face":
                lp = el["props"][0]
                ct, it = endian + _PLY_TYPES[lp[2]][0], endian + _PLY_TYPES[lp[3]][0]
                csz, isz = _PLY_TYPES[lp[2]][1], _PLY_TYPES[lp[3]][1]
                tri = []
                if len(el["props"]) == 1:
                    cnt = np.frombuffer(body, dtype=ct, count=1, offset=pos)[0]
                    if cnt == 3:                                       # همهٔ وجه‌ها مثلث‌اند: خواندنِ یک‌جا
                        rec = np.dtype([("n", ct), ("i", it, 3)])
                        arr = np.frombuffer(body, dtype=rec, count=el["n"], offset=pos)
                        if (arr["n"] == 3).all():
                            tri = arr["i"].astype(np.int64)
                            pos += rec.itemsize * el["n"]
                if not len(tri):
                    out = []
                    for _ in range(el["n"]):
                        n = int(np.frombuffer(body, dtype=ct, count=1, offset=pos)[0])
                        pos += csz
                        idx = np.frombuffer(body, dtype=it, count=n, offset=pos)
                        pos += isz * n
                        for k in range(1, n - 1):
                            out.append((idx[0], idx[k], idx[k + 1]))
                    tri = np.asarray(out, dtype=np.int64).reshape(-1, 3)
                faces = np.asarray(tri, dtype=np.int64).reshape(-1, 3)
            else:
                size = 0
                for p in el["props"]:
                    size += _PLY_TYPES[p[2]][1]
                pos += size * el["n"]
    else:
        lines = body.decode("ascii", "replace").splitlines()
        pos = 0
        for el in elems:
            rows = lines[pos:pos + el["n"]]
            pos += el["n"]
            if el["name"] == "vertex":
                names = [p[1] for p in el["props"]]
                arr = np.array([[float(x) for x in r.split()] for r in rows], dtype=np.float64)
                verts = arr[:, [names.index("x"), names.index("y"), names.index("z")]].astype(np.float32)
                if "red" in names:
                    colors = arr[:, [names.index("red"), names.index("green"), names.index("blue")]].astype(np.uint8)
            elif el["name"] == "face":
                tri = []
                for r in rows:
                    w = [int(x) for x in r.split()]
                    for k in range(2, w[0]):
                        tri.append((w[1], w[k], w[k + 1]))
                faces = np.asarray(tri, dtype=np.int64).reshape(-1, 3)
    return {"verts": verts, "faces": faces if faces is not None else np.zeros((0, 3), dtype=np.int64), "colors": colors}


# ────────────────────────────────────────────────────────── هندسه

def cube_rotations():
    """۲۴ ماتریسِ چرخشِ مکعب (جایگشتِ محورها با علامت، دترمینان +۱). خروجی: آرایهٔ 24×3×3."""
    mats = []
    for perm in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
        for signs in ((1, 1, 1), (1, 1, -1), (1, -1, 1), (1, -1, -1), (-1, 1, 1), (-1, 1, -1), (-1, -1, 1), (-1, -1, -1)):
            m = np.zeros((3, 3))
            for r in range(3):
                m[r, perm[r]] = signs[r]
            if abs(np.linalg.det(m) - 1.0) < 1e-6:
                mats.append(m)
    return np.asarray(mats)


def rot_z(deg):
    """ماتریسِ چرخش حولِ محورِ Z به اندازهٔ deg درجه (خلافِ ساعت). ورودی: deg. خروجی: 3×3."""
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def bbox(verts):
    """جعبهٔ مرزیِ مش: (min[3]، max[3]). ورودی: verts N×3."""
    v = np.asarray(verts, dtype=np.float64)
    return v.min(axis=0), v.max(axis=0)


def sample_surface(verts, faces, count=120000, seed=1):
    """نقطه‌های هم‌چگال روی سطحِ مش (انتخابِ وجه به نسبتِ مساحت + مختصاتِ باری‌سنتریکِ تصادفی). خروجی: N×3.

    اگر مش وجه ندارد همان رأس‌ها برمی‌گردند.
    """
    v = np.asarray(verts, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64)
    if len(f) == 0:
        return v.copy()
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    tot = area.sum()
    if tot <= 0:
        return v.copy()
    rng = np.random.RandomState(seed)
    pick = rng.choice(len(f), size=int(count), p=area / tot)
    r1, r2 = rng.rand(len(pick), 1), rng.rand(len(pick), 1)
    flip = (r1 + r2) > 1.0
    r1, r2 = np.where(flip, 1.0 - r1, r1), np.where(flip, 1.0 - r2, r2)
    return a[pick] + r1 * (b[pick] - a[pick]) + r2 * (c[pick] - a[pick])


# ────────────────────────────────────────────────────────── سیلوئت

def _dilate(mask, n=1):
    """گسترش (dilation) دودویی با پنجرهٔ ۳×۳ به تعدادِ n بار — فقط numpy. ورودی: mask بولی. خروجی: mask."""
    m = mask.copy()
    for _ in range(n):
        p = np.pad(m, 1)
        m = (p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | p[:-2, :-2] | p[:-2, 2:] | p[2:, :-2] | p[2:, 2:])
    return m


def _erode(mask, n=1):
    """فرسایش (erosion) دودویی با پنجرهٔ ۳×۳ به تعدادِ n بار. ورودی: mask. خروجی: mask."""
    return ~_dilate(~mask, n)


def points_to_mask(xy, size=256, pad=0.04, grow=2):
    """نقطه‌های دوبعدی را به ماسکِ بولی تبدیل می‌کند: پاشیدن، بستنِ سوراخ‌های ریز (dilate+erode)، پرکردنِ درونِ ماسک.

    ورودی: xy (N×2: X راست، Y بالا)، size (ضلعِ بوم)، pad (حاشیهٔ نسبی)، grow (شعاعِ بستن).
    خروجی: ماسکِ بولی size×size؛ بالا = Y بزرگ‌تر (ردیفِ ۰ = بالا).
    """
    xy = np.asarray(xy, dtype=np.float64)
    lo, hi = xy.min(axis=0), xy.max(axis=0)
    span = float(max(hi[0] - lo[0], hi[1] - lo[1], 1e-9))
    mid = (lo + hi) / 2.0
    scale = (size * (1.0 - 2 * pad)) / span
    px = np.clip(((xy[:, 0] - mid[0]) * scale + size / 2.0).astype(np.int64), 0, size - 1)
    py = np.clip((size / 2.0 - (xy[:, 1] - mid[1]) * scale).astype(np.int64), 0, size - 1)
    m = np.zeros((size, size), dtype=bool)
    m[py, px] = True
    m = _erode(_dilate(m, grow), max(0, grow - 1))
    return fill_holes(m)


def fill_holes(mask):
    """سوراخ‌های داخلیِ ماسک را پر می‌کند (پس‌زمینهٔ متصل به لبه باقی می‌ماند). ورودی/خروجی: ماسکِ بولی."""
    h, w = mask.shape
    bg = np.zeros((h, w), dtype=bool)
    seed = np.zeros((h, w), dtype=bool)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    seed &= ~mask
    cur = seed
    for _ in range(h + w):
        nxt = _dilate(cur, 1) & ~mask
        nxt |= cur
        if (nxt == cur).all():
            break
        cur = nxt
    bg = cur
    return ~bg


def normalize_mask(mask, size=160, fill=0.30):
    """ماسک را «هم‌مساحت و هم‌مرکز» می‌کند تا دو سیلوئتِ با مقیاس و جای متفاوت قابلِ مقایسه شوند.

    مساحتِ ماسک پس از نگاشت برابرِ fill×(مساحتِ بوم) می‌شود و مرکزِ ثقلش وسطِ بوم می‌افتد؛ نسبتِ ابعاد حفظ می‌شود.
    ورودی: ماسکِ بولی با هر اندازه. خروجی: ماسکِ بولی size×size (یا همه‌False اگر ماسک خالی است).
    """
    m = np.asarray(mask, dtype=bool)
    out = np.zeros((size, size), dtype=bool)
    ys, xs = np.nonzero(m)
    if len(xs) < 4:
        return out
    area = float(len(xs))
    cx, cy = xs.mean(), ys.mean()
    s = math.sqrt(fill * size * size / area)                          # پیکسلِ خروجی به‌ازای هر پیکسلِ ورودی
    gy, gx = np.mgrid[0:size, 0:size]
    sx = ((gx + 0.5 - size / 2.0) / s + cx).astype(np.int64)
    sy = ((gy + 0.5 - size / 2.0) / s + cy).astype(np.int64)
    ok = (sx >= 0) & (sx < m.shape[1]) & (sy >= 0) & (sy < m.shape[0])
    out[ok] = m[sy[ok], sx[ok]]
    return out


def iou(a, b):
    """هم‌پوشانیِ دو ماسکِ بولیِ هم‌اندازه (اشتراک ÷ اجتماع). ورودی: a, b. خروجی: عددِ ۰..۱."""
    a = np.asarray(a, dtype=bool)
    b = np.asarray(b, dtype=bool)
    u = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / u) if u else 0.0


def front_mask(points, size=256):
    """ماسکِ سیلوئتِ مدل از جلو (نگاه از −Y به +Y): تصویرِ (X، Z). ورودی: points N×3. خروجی: ماسکِ بولی."""
    p = np.asarray(points, dtype=np.float64)
    return points_to_mask(np.stack([p[:, 0], p[:, 2]], axis=1), size=size)


def photo_mask(alpha, thresh=0.5):
    """ماسکِ سیلوئتِ عکسِ بریده‌شده از کانالِ آلفا (آرایهٔ 0..1 یا 0..255) + پرکردنِ سوراخ‌ها. خروجی: ماسکِ بولی."""
    a = np.asarray(alpha, dtype=np.float64)
    if a.max() > 1.5:
        a = a / 255.0
    return fill_holes(a > thresh)


def best_orientation(points, pmask, size=256, prefer_up=2):
    """از بینِ ۲۴ چرخشِ مکعب، چرخشی را برمی‌گزیند که سیلوئتِ جلوی مدل بیشترین IoU را با عکس بدهد.

    ورودی: points (N×3، حولِ مبدأ)، pmask (ماسکِ عکس)، prefer_up (محورِ «بالا»ی بومیِ موتور؛ در تساوی ترجیح داده می‌شود).
    خروجی: (R 3×3، iou، فهرستِ همهٔ ۲۴ امتیاز).
    """
    p = np.asarray(points, dtype=np.float64)
    target = normalize_mask(pmask)
    scores = []
    rots = cube_rotations()
    for k, R in enumerate(rots):
        q = p @ R.T
        scores.append(iou(normalize_mask(front_mask(q, size)), target))
    best = max(range(len(rots)), key=lambda i: (round(scores[i], 3), 1 if abs(rots[i][2, prefer_up]) == 1 else 0))
    return rots[best], scores[best], scores


def best_yaw(points, pmask, step=15, size=256):
    """زاویهٔ چرخشِ افقی (حولِ Z) را می‌یابد که سیلوئتِ مدل با این عکس بیشتر بخواند.

    ورودی: points (مدلِ جهت‌دار)، pmask، step (درجه). خروجی: (yaw درجه، iou).
    """
    p = np.asarray(points, dtype=np.float64)
    target = normalize_mask(pmask)
    best, best_s = 0.0, -1.0
    for yaw in range(0, 360, int(step)):
        q = p @ rot_z(-yaw).T
        s = iou(normalize_mask(front_mask(q, size)), target)
        if s > best_s + 1e-9:
            best, best_s = float(yaw), s
    return best, max(0.0, best_s)


def projection_params(points, pmask, yaw=0.0, size=256):
    """پارامترهای نگاشتِ متعامد از مدل به عکس: مقیاس و جابه‌جاییِ هم‌مساحت/هم‌مرکز.

    ورودی: points (مدلِ جهت‌دار)، pmask (ماسکِ عکس)، yaw (درجه).
    خروجی: dict: yaw، s (پیکسلِ عکس بر واحدِ مدل)، mx/mz (مرکزِ ثقلِ سیلوئتِ مدل)، px/py (مرکزِ ثقلِ عکس به پیکسل)، w/h (اندازهٔ عکس).
    """
    p = np.asarray(points, dtype=np.float64) @ rot_z(-yaw).T
    lo, hi = p[:, [0, 2]].min(axis=0), p[:, [0, 2]].max(axis=0)
    mm = points_to_mask(p[:, [0, 2]], size=size)
    ys, xs = np.nonzero(mm)
    span = float(max(hi[0] - lo[0], hi[1] - lo[1], 1e-9))
    ppu = (size * (1.0 - 2 * 0.04)) / span                               # پیکسلِ بوم بر واحدِ مدل
    mid = (lo + hi) / 2.0
    # مرکزِ ثقل و مساحتِ سیلوئتِ مدل در واحدِ مدل
    mx = (xs.mean() + 0.5 - size / 2.0) / ppu + mid[0]
    mz = (size / 2.0 - (ys.mean() + 0.5)) / ppu + mid[1]
    area_model = float(len(xs)) / (ppu * ppu)
    pm = np.asarray(pmask, dtype=bool)
    pys, pxs = np.nonzero(pm)
    area_px = float(len(pxs))
    s = math.sqrt(area_px / max(area_model, 1e-12))
    return {"yaw": float(yaw), "s": s, "mx": float(mx), "mz": float(mz), "px": float(pxs.mean() + 0.5), "py": float(pys.mean() + 0.5),
            "w": int(pm.shape[1]), "h": int(pm.shape[0])}


def project_uv(verts, prm):
    """UV ِ هر رأس روی عکسِ prm (متعامد، با چرخشِ yaw). ورودی: verts N×3، prm از projection_params. خروجی: N×2 (u، v؛ مبدأ پایین-چپ)."""
    p = np.asarray(verts, dtype=np.float64) @ rot_z(-prm["yaw"]).T
    px = prm["px"] + prm["s"] * (p[:, 0] - prm["mx"])
    py = prm["py"] - prm["s"] * (p[:, 2] - prm["mz"])
    return np.stack([px / prm["w"], 1.0 - py / prm["h"]], axis=1)


def view_weights(normals, yaw, power=2.0, floor=0.0):
    """وزنِ هر رأس برای عکسِ زاویهٔ yaw: cos بینِ نرمال و جهتِ دوربین (به توان power)، منفی ⇒ ۰.

    دوربینِ yaw=0 در −Y است؛ با چرخشِ yaw حولِ Z می‌گردد. ورودی: normals N×3 (واحد)، yaw (درجه). خروجی: N.
    """
    cam = rot_z(yaw) @ np.array([0.0, -1.0, 0.0])
    d = np.asarray(normals, dtype=np.float64) @ cam
    return np.maximum(d, floor) ** power


GRAZING = (0.12, 0.32)      # کسینوسِ زاویه: زیرِ اولی عکس اصلاً به کار نمی‌رود (روی سطحِ تقریباً کنارِ دید، عکس کش می‌آید)، بالای دومی کامل
PAINT_SEEN = 0.30           # رأسی که دستِ‌کم این‌قدر رو به دوربین است «دیده‌شده» حساب می‌شود و رنگش را به همسایه‌های نادیده می‌دهد


def visibility(verts, faces, prm, size=320, tol=0.025, samples=900000):
    """کدام رأس‌ها از زاویهٔ این عکس پشتِ چیزِ دیگری نیستند؟ (نقشهٔ عمقِ متعامد.)

    بی این، عکس از روی سطحِ جلو رد می‌شد و روی سطحِ پشتِ آن هم می‌افتاد: نوشتهٔ روی شیرِ ABAone دو بار دیده می‌شد (۱۴۰۵/۱۰/۰۵).
    ورودی: verts N×3، faces M×3، prm از projection_params، size (خانه‌های نقشه)، tol (کسری از بزرگ‌ترین بُعد که هنوز «همان سطح» است).
    خروجی: N بولی (True = دیده می‌شود). بی اثرِ جانبی.
    """
    R = rot_z(-prm["yaw"]).T
    v = np.asarray(verts, dtype=np.float64) @ R
    if len(np.asarray(faces)) == 0:
        return np.ones(len(v), dtype=bool)
    pts = np.concatenate([sample_surface(v, faces, samples), v])
    lo, hi = v.min(axis=0), v.max(axis=0)
    span = float(max((hi - lo).max(), 1e-9))
    cell = float(max(hi[0] - lo[0], hi[2] - lo[2], 1e-9)) / (size - 1)

    def cells(p):
        """شمارهٔ خانهٔ هر نقطه روی نقشهٔ عمق. ورودی: K×3؛ خروجی: K عددِ صحیح."""
        return np.rint((p[:, 0] - lo[0]) / cell).astype(np.int64) * (size + 1) + np.rint((p[:, 2] - lo[2]) / cell).astype(np.int64)

    near = np.full((size + 1) * (size + 1), np.inf)
    np.minimum.at(near, cells(pts), pts[:, 1])                       # دوربین در −Y است: y کوچک‌تر = نزدیک‌تر
    return v[:, 1] <= near[cells(v)] + tol * span


def photo_weights(verts, normals, faces, prm):
    """وزنِ یک عکس روی هر رأس: رو به دوربین بودن × دیده‌شدن؛ سطح‌های تقریباً کنارِ دید حذف. ورودی: رأس‌ها، نرمال‌ها، وجه‌ها، prm. خروجی: N (۰..۱)."""
    cos = view_weights(normals, prm["yaw"], power=1.0)
    ease = np.clip((cos - GRAZING[0]) / (GRAZING[1] - GRAZING[0]), 0.0, 1.0)
    return cos * cos * ease * visibility(verts, faces, prm)


def vertex_normals(verts, faces):
    """نرمالِ رأس‌ها (میانگینِ وزن‌دار با مساحتِ وجه‌ها). ورودی: verts، faces. خروجی: N×3 واحد."""
    v, f = np.asarray(verts, dtype=np.float64), np.asarray(faces, dtype=np.int64)
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    out = np.stack([np.bincount(f.ravel(), weights=np.repeat(n[:, k], 3), minlength=len(v)) for k in range(3)], axis=1)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def sample_photo(rgba, uv):
    """رنگ و شفافیتِ عکس در UV های داده‌شده (نزدیک‌ترین پیکسل). ورودی: H×W×4 uint8، uv N×2 (مبدأ پایین-چپ). خروجی: (N×3 float ِ ۰..۲۵۵، N بولیِ «روی خودِ محصول»)."""
    a = np.asarray(rgba)
    h, w = a.shape[:2]
    x = np.rint(uv[:, 0] * w - 0.5).astype(np.int64)
    y = np.rint((1.0 - uv[:, 1]) * h - 0.5).astype(np.int64)
    inside = (x >= 0) & (x < w) & (y >= 0) & (y < h)
    solid = _erode(a[..., 3] > 200, max(1, min(h, w) // 256))          # لبهٔ برش رنگِ زمینه دارد؛ یک نوارِ باریک کنار می‌رود
    xi, yi = np.clip(x, 0, w - 1), np.clip(y, 0, h - 1)
    return a[yi, xi, :3].astype(np.float64), inside & solid[yi, xi]


def paint_from_photos(verts, faces, photos, seeds=7000, near=15, grid=88, seed=5):
    """رنگِ رأسِ مدلی که خودش رنگ ندارد (Hunyuan فقط شکل می‌دهد)، از روی عکس‌ها.

    رأسِ دیده‌شده رنگِ عکس را می‌گیرد؛ رأسِ نادیده (پشت، پهلو، زیرِ لبه) میانهٔ رنگِ نزدیک‌ترین نقطه‌های دیده‌شده را. پس پشتِ دستهٔ زرد زرد می‌ماند و
    پشتِ بدنهٔ مشکی مشکی؛ پیش‌تر همهٔ نادیده‌ها یک رنگِ ثابت می‌گرفتند. میانه (نه میانگین) نوشته و لکهٔ کوچک را پشتِ کار پخش نمی‌کند.
    ورودی: verts N×3، faces M×3، photos (فهرستِ {rgba، prm، weight؟})، seeds (تعدادِ نقطهٔ رنگ)، near (همسایه)، grid (ریزیِ محاسبه).
    خروجی: N×3 uint8 یا None (هیچ جا دیده نشد). بی اثرِ جانبی.
    """
    v = np.asarray(verts, dtype=np.float64)
    if not photos or not len(v):
        return None
    nrm = vertex_normals(v, faces)
    acc, tot = np.zeros((len(v), 3)), np.zeros(len(v))
    for ph in photos:
        w = photo_weights(v, nrm, faces, ph["prm"]) * float(ph.get("weight", 1.0))
        rgb, on = sample_photo(ph["rgba"], project_uv(v, ph["prm"]))
        w = np.where(on & (w >= PAINT_SEEN ** 2), w, 0.0)
        acc += rgb * w[:, None]
        tot += w
    seen = np.nonzero(tot > 0)[0]
    if len(seen) < 50:
        return None
    out = np.zeros((len(v), 3))
    out[seen] = acc[seen] / tot[seen, None]
    hidden = np.nonzero(tot <= 0)[0]
    if len(hidden):
        rng = np.random.RandomState(seed)
        src = seen if len(seen) <= seeds else rng.choice(seen, seeds, replace=False)
        sp, sc = v[src].astype(np.float32), out[src]
        lo, span = v.min(axis=0), float(max((v.max(axis=0) - v.min(axis=0)).max(), 1e-9))
        # نقطه‌های نادیده در خانه‌های ریز جمع می‌شوند تا به‌جای صدها هزار جست‌وجو چند ده هزار جست‌وجو باشد
        key = np.floor((v[hidden] - lo) / span * grid).astype(np.int64)
        uniq, inv = np.unique(key[:, 0] * 1000003 + key[:, 1] * 1009 + key[:, 2], return_inverse=True)
        inv = inv.ravel()
        cnt = np.bincount(inv, minlength=len(uniq)).astype(np.float64)
        cen = np.stack([np.bincount(inv, weights=v[hidden][:, k], minlength=len(uniq)) / cnt for k in range(3)], axis=1).astype(np.float32)
        k = min(near, len(src))
        col = np.empty((len(cen), 3))
        s2 = (sp * sp).sum(axis=1)
        for i in range(0, len(cen), 2000):
            c = cen[i:i + 2000]
            d = (c * c).sum(axis=1)[:, None] + s2[None, :] - 2.0 * (c @ sp.T)
            idx = np.argpartition(d, k - 1, axis=1)[:, :k]
            col[i:i + 2000] = np.median(sc[idx], axis=1)
        out[hidden] = col[inv]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


# ────────────────────────────────────────────────────────── سنجه‌های توپولوژی

def topology_stats(faces, nverts=None):
    """آمارِ توپولوژیِ مش از آرایهٔ وجه‌ها: لبه‌های مرزی (یک‌وجهی)، لبه‌های ناجور (بیش از دو وجه)، تعدادِ تکه‌های جدا، وجهِ تباهیده.

    ورودی: faces M×3 int. خروجی: dict(faces، edges، boundary، nonmanifold، parts، watertight_ratio).
    """
    f = np.asarray(faces, dtype=np.int64).reshape(-1, 3)
    if len(f) == 0:
        return {"faces": 0, "edges": 0, "boundary": 0, "nonmanifold": 0, "parts": 0, "watertight_ratio": 0.0}
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], axis=0)
    e.sort(axis=1)
    base = int(f.max()) + 1
    key = e[:, 0] * base + e[:, 1]
    uniq, cnt = np.unique(key, return_counts=True)
    boundary = int((cnt == 1).sum())
    nonman = int((cnt > 2).sum())
    n = base if nverts is None else int(nverts)
    parent = np.arange(n)

    def find(i):
        """یافتنِ ریشهٔ مجموعه (union-find با فشرده‌سازیِ مسیر). ورودی: i. خروجی: ریشه."""
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    used = np.unique(f)
    for a, b in zip((uniq // base).tolist(), (uniq % base).tolist()):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots = {find(i) for i in used.tolist()}
    return {"faces": int(len(f)), "edges": int(len(cnt)), "boundary": boundary, "nonmanifold": nonman, "parts": int(len(roots)),
            "watertight_ratio": float(1.0 - boundary / max(1, len(cnt)))}


def component_labels(faces, nverts):
    """برچسبِ «تکهٔ متصل» برای هر رأس (کوچک‌ترین ایندکسِ رأس در تکه) — برداری با پرشِ اشاره‌گر، بی‌حلقهٔ پایتونی.

    ورودی: faces M×3، nverts (شمارِ رأس‌ها). خروجی: آرایهٔ nverts؛ رأس‌های بی‌وجه برچسبِ خودشان را دارند.
    """
    f = np.asarray(faces, dtype=np.int64).reshape(-1, 3)
    label = np.arange(int(nverts), dtype=np.int64)
    if len(f) == 0:
        return label
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], axis=0)
    a, b = e[:, 0], e[:, 1]
    for _ in range(200):
        m = np.minimum(label[a], label[b])
        new = label.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]
        if (new == label).all():
            break
        label = new
    return label


def uv_coverage(uv_tris, size=512, samples=400000, seed=3):
    """چه کسری از مربعِ بافت (۰..۱) را جزیره‌های UV می‌پوشانند؟ با نمونه‌برداریِ نقطه در مثلث‌های UV و پاشیدن.

    ورودی: uv_tris (T×3×2، مختصاتِ ۰..۱). خروجی: کسر. (جزیره‌های روی هم افتاده یک بار حساب می‌شوند.)
    """
    t = np.asarray(uv_tris, dtype=np.float64).reshape(-1, 3, 2)
    if len(t) == 0:
        return 0.0
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    area = 0.5 * np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]))
    if area.sum() <= 0:
        return 0.0
    rng = np.random.RandomState(seed)
    pick = rng.choice(len(t), size=int(samples), p=area / area.sum())
    r1, r2 = rng.rand(len(pick), 1), rng.rand(len(pick), 1)
    flip = (r1 + r2) > 1.0
    r1, r2 = np.where(flip, 1.0 - r1, r1), np.where(flip, 1.0 - r2, r2)
    p = a[pick] + r1 * (b[pick] - a[pick]) + r2 * (c[pick] - a[pick])
    ix = np.clip((p[:, 0] * size).astype(np.int64), 0, size - 1)
    iy = np.clip((p[:, 1] * size).astype(np.int64), 0, size - 1)
    m = np.zeros((size, size), dtype=bool)
    m[iy, ix] = True
    return float(_dilate(m, 1).mean())


def uv_island_mask(uv_tris, size=512, samples=600000, seed=3):
    """ماسکِ بولیِ جزیره‌های UV (برای سنجشِ کیفیتِ بافتِ پخته‌شده فقط داخلِ جزیره‌ها). خروجی: ماسک size×size (ردیفِ ۰ = v پایین)."""
    t = np.asarray(uv_tris, dtype=np.float64).reshape(-1, 3, 2)
    m = np.zeros((size, size), dtype=bool)
    if len(t) == 0:
        return m
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    area = 0.5 * np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]))
    if area.sum() <= 0:
        return m
    rng = np.random.RandomState(seed)
    pick = rng.choice(len(t), size=int(samples), p=area / area.sum())
    r1, r2 = rng.rand(len(pick), 1), rng.rand(len(pick), 1)
    flip = (r1 + r2) > 1.0
    r1, r2 = np.where(flip, 1.0 - r1, r1), np.where(flip, 1.0 - r2, r2)
    p = a[pick] + r1 * (b[pick] - a[pick]) + r2 * (c[pick] - a[pick])
    m[np.clip((p[:, 1] * size).astype(np.int64), 0, size - 1), np.clip((p[:, 0] * size).astype(np.int64), 0, size - 1)] = True
    return _erode(_dilate(m, 2), 1)
