# -*- coding: utf-8 -*-
"""آماده‌سازیِ عکس‌های محصول برای تبدیل به مدلِ سه‌بعدی: چرخشِ EXIF، حذفِ پس‌زمینه، بریدنِ تمیز، امتیازدهی.

ورودی: ۱..N عکس (JPEG/PNG/WebP). خروجی برای هر عکس: یک PNG ِ بریده‌شدهٔ مربعی با آلفا (cut_<i>.png) + ماسک + امتیازِ کیفیت و فهرستِ
«مشکل»ها (کدهای انگلیسی؛ متنِ فارسی را p3d_qc می‌سازد).

حذفِ پس‌زمینه: اگر عکس خودش آلفا دارد (مثلِ عکس‌های بریدهٔ فروشگاه) همان به کار می‌رود؛ وگرنه IS-Net (onnxruntime؛ روی کارت گرافیک یا CPU)
از راهِ photo_matting.Matter که سرورِ پردازش از قبل دارد؛ و اگر آن در دسترس نبود یک روشِ کلاسیکِ بی‌مدل (فاصلهٔ رنگ از حاشیه + پرکردنِ سیلاب).

Photo preparation for image-to-3D: EXIF rotate, background removal (own alpha > IS-Net > classic), clean square cut-out, quality score.
Needs numpy + Pillow (+ onnxruntime optional).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import p3d_source  # noqa: E402

MAX_SIDE = 1536
CUT_SIDE = 1024
#: کوچک‌ترین ضلعِ سوژه (پیکسل) برای «وضوحِ کافی»
MIN_SUBJECT_PX = 256


def load_photo(path, max_side=MAX_SIDE):
    """عکس را با چرخشِ EXIF باز می‌کند، به RGBA می‌برد و ضلعِ بلندش را تا max_side کوچک می‌کند. ورودی: path. خروجی: Image RGBA."""
    im = ImageOps.exif_transpose(Image.open(path))
    im = im.convert("RGBA")
    if max(im.size) > max_side:
        s = max_side / float(max(im.size))
        im = im.resize((max(1, int(im.size[0] * s)), max(1, int(im.size[1] * s))), Image.LANCZOS)
    return im


def has_cutout(alpha):
    """آیا عکس خودش بریده‌شده (آلفای معنادار) است؟ یعنی حداقل ۲٪ پیکسلِ شفاف و ۲٪ کدر. ورودی: آلفا (uint8). خروجی: bool."""
    a = np.asarray(alpha)
    transparent = float((a < 8).mean())
    opaque = float((a > 247).mean())
    return transparent > 0.02 and opaque > 0.02


def classic_alpha(rgb):
    """حذفِ پس‌زمینهٔ بی‌مدل: رنگِ حاشیه = پس‌زمینه؛ پیکسل‌های نزدیک به آن که از لبه به آن‌ها می‌رسیم پس‌زمینه‌اند. ورودی: rgb (H×W×3 uint8). خروجی: آلفا uint8."""
    h, w = rgb.shape[:2]
    s = 384.0 / max(h, w)
    small = np.asarray(Image.fromarray(rgb).resize((max(8, int(w * s)), max(8, int(h * s))), Image.BILINEAR), dtype=np.float32)
    sh, sw = small.shape[:2]
    border = np.concatenate([small[0, :], small[-1, :], small[:, 0], small[:, -1]], axis=0)
    bg = np.median(border, axis=0)
    spread = float(np.median(np.linalg.norm(border - bg, axis=1)))
    thr = max(22.0, 3.0 * spread + 10.0)
    dist = np.linalg.norm(small - bg, axis=2)
    near = dist < thr
    sys.path.insert(0, HERE)
    import p3d_mesh as M
    seed = np.zeros((sh, sw), dtype=bool)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    cur = seed & near
    for _ in range(sh + sw):
        nxt = (M._dilate(cur, 1) & near) | cur
        if (nxt == cur).all():
            break
        cur = nxt
    fg = ~cur
    fg = M.fill_holes(fg)
    fg = M._erode(M._dilate(fg, 1), 1)
    a = Image.fromarray((fg * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.2))
    return np.asarray(a, dtype=np.uint8)


def model_alpha(rgb, model_file, provider="auto"):
    """حذفِ پس‌زمینه با IS-Net از راهِ photo_matting.Matter. ورودی: rgb، مسیرِ فایلِ onnx. خروجی: آلفا uint8؛ در نبودِ onnxruntime استثنا."""
    sys.path.insert(0, os.path.dirname(HERE))
    import photo_matting
    matter = photo_matting.Matter("isnet", model_file, provider=provider)
    a = matter.predict(rgb)
    return (np.clip(a, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def keep_main_object(alpha):
    """فقط بزرگ‌ترین تکهٔ متصلِ آلفا را نگه می‌دارد (به‌علاوهٔ تکه‌های ≥۴۰٪ آن). خروجی: (آلفای تازه، نسبتِ تکهٔ دوم به اولی).

    اگر scipy نبود بدونِ تغییر برمی‌گرداند.
    """
    try:
        from scipy import ndimage
    except ImportError:
        return alpha, 0.0
    m = alpha > 127
    lab, n = ndimage.label(m)
    if n <= 1:
        return alpha, 0.0
    sizes = np.bincount(lab.ravel())[1:]
    order = np.argsort(sizes)[::-1]
    biggest = float(sizes[order[0]])
    keep = [int(order[0]) + 1] + [int(i) + 1 for i in order[1:] if sizes[i] >= 0.4 * biggest]
    ratio = float(sizes[order[1]] / biggest) if n > 1 else 0.0
    mask = np.isin(lab, keep)
    mask = ndimage.binary_dilation(mask, iterations=2)
    return np.where(mask, alpha, 0).astype(np.uint8), ratio


def sharpness(gray, mask):
    """معیارِ تیزی: واریانسِ لاپلاسین روی پیکسل‌های سوژه، نرمال‌شده به ۰..۱ (≈۲۰۰ = تیز). ورودی: خاکستری float، ماسک. خروجی: ۰..۱."""
    g = np.asarray(gray, dtype=np.float32)
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:])
    m = mask[1:-1, 1:-1]
    if m.sum() < 50:
        return 0.0
    return float(min(1.0, lap[m].var() / 200.0))


def analyse(rgba, had_alpha, second_ratio):
    """امتیازِ کیفیتِ یک عکسِ بریده‌شده و فهرستِ مشکل‌ها. ورودی: rgba (uint8)، آیا آلفای خودش را داشت، نسبتِ تکهٔ دوم.

    خروجی: dict(score ۰..۱، problems [کد]، subject_px [w،h]، coverage).
    """
    a = rgba[..., 3]
    m = a > 127
    h, w = m.shape
    ys, xs = np.nonzero(m)
    problems = []
    if len(xs) < 100:
        return {"score": 0.0, "problems": ["empty"], "subject_px": [0, 0], "coverage": 0.0}
    sw, sh = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
    coverage = float(m.mean())
    if min(sw, sh) < MIN_SUBJECT_PX:
        problems.append("low_res")
    touches = bool(m[0, :].any() or m[-1, :].any() or m[:, 0].any() or m[:, -1].any())
    if touches and not had_alpha:
        problems.append("truncated")
    if coverage < 0.08:
        problems.append("tiny_subject")
    if second_ratio >= 0.4:
        problems.append("multiple_objects")
    gray = np.asarray(Image.fromarray(rgba[..., :3]).convert("L"), dtype=np.float32)
    sharp = sharpness(gray, m)
    if sharp < 0.05:
        problems.append("blurry")
    soft = float(((a > 20) & (a < 235)).sum() / max(1, m.sum()))
    if soft > 0.25:
        problems.append("bg_uncertain")
    res = min(1.0, min(sw, sh) / 640.0)
    score = 0.35 * res + 0.2 * min(1.0, coverage / 0.35) + 0.25 * sharp + 0.2 * (0.0 if touches else 1.0)
    score -= 0.15 * len([p for p in problems if p in ("multiple_objects", "bg_uncertain")])
    return {"score": float(max(0.0, min(1.0, score))), "problems": problems, "subject_px": [sw, sh], "coverage": coverage}


def crop_square(rgba, margin=0.06, side=CUT_SIDE):
    """تصویرِ بریده را تا جعبهٔ سوژه می‌بُرد، با حاشیه مربع می‌کند و به side×side می‌رساند. ورودی: rgba. خروجی: (Image RGBA، جعبه [x0,y0,x1,y1] روی عکسِ اصلی)."""
    a = rgba[..., 3] > 20
    ys, xs = np.nonzero(a)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    cw, ch = x1 - x0, y1 - y0
    size = int(max(cw, ch) * (1.0 + 2 * margin))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    src = Image.fromarray(rgba[y0:y1, x0:x1])
    canvas.paste(src, ((size - cw) // 2, (size - ch) // 2))
    if size != side:
        canvas = canvas.resize((side, side), Image.LANCZOS)
    return canvas, [x0, y0, x1, y1]


def prepare(paths, out_dir, model_file=None, provider="auto", log=print):
    """همهٔ عکس‌ها را آماده می‌کند. ورودی: paths (فهرستِ مسیر)، out_dir، model_file (IS-Net یا None)، log.

    خروجی: فهرستِ dict به ترتیبِ ورودی: index، name، cut (مسیرِ PNG)، had_alpha، method، score، problems، subject_px، coverage،
    source (پیش‌بررسیِ p3d_source: level، code، text، metrics).
    اثر جانبی: نوشتنِ cut_<i>.png در out_dir.
    """
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for i, path in enumerate(paths):
        im = load_photo(path)
        source = p3d_source.check(im)
        arr = np.asarray(im)
        had = has_cutout(arr[..., 3])
        method = "own-alpha"
        if not had:
            rgb = np.ascontiguousarray(arr[..., :3])
            alpha = None
            if model_file and os.path.isfile(model_file):
                try:
                    alpha = model_alpha(rgb, model_file, provider)
                    method = "isnet"
                except Exception as exc:  # noqa: BLE001 - بدونِ onnxruntime/مدل: روشِ کلاسیک
                    log("prep: IS-Net unavailable (%s); using the classic cut-out" % str(exc)[:120])
            if alpha is None:
                alpha = classic_alpha(rgb)
                method = "classic"
            arr = np.dstack([rgb, alpha])
        alpha, second = keep_main_object(arr[..., 3])
        arr = np.dstack([arr[..., :3], alpha])
        info = analyse(arr, had, second)
        if not (arr[..., 3] > 20).any():
            canvas, box = Image.new("RGBA", (CUT_SIDE, CUT_SIDE), (0, 0, 0, 0)), [0, 0, 0, 0]          # تصویرِ خالی: امتیازِ ۰ و پیامِ فارسی، نه استثنا
        else:
            canvas, box = crop_square(arr)
        cut = os.path.join(out_dir, "cut_%d.png" % i)
        canvas.save(cut, "PNG")
        info.update({"index": i, "name": os.path.basename(paths[i]), "cut": cut, "had_alpha": had, "method": method, "bbox": box, "source": source})
        rows.append(info)
        log("prep: photo %d %s -> %s score=%.2f problems=%s source=%s %s" % (i, os.path.basename(paths[i]), method, info["score"], info["problems"], source["level"], source["code"]))
    return rows


def refused(row):
    """آیا پیش‌بررسی این عکس را رد کرده (خط‌نگاری، خالی، خیلی کوچک)؟ ورودی: یک ردیفِ prepare. خروجی: bool."""
    return (row.get("source") or {}).get("level") == "refuse"


def primary_index(rows):
    """بهترین عکس برای ساختنِ مدل: اول عکس‌های ردنشده، سپس بیشترین امتیاز؛ در تساوی اولی. ورودی: خروجیِ prepare. خروجی: ایندکس."""
    return max(range(len(rows)), key=lambda i: (not refused(rows[i]), round(rows[i]["score"], 3), -i))
