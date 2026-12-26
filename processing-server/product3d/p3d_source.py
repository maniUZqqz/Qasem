# -*- coding: utf-8 -*-
"""پیش‌بررسیِ عکسِ منبع: آیا این تصویر اصلاً «عکسِ یک جسمِ توپُر» است؟ (خط‌نگاری/نقشه، تصویرِ خالی، محصولِ خیلی کوچک)

چرا: نقشهٔ خطیِ سیاه‌وسفیدِ یک شیر به موتور داده شد، نتیجه یک صفحهٔ توریِ تخت بود و کنترلِ کیفیت آن را «قابل‌قبول» دانست. موتورِ تصویر⇐سه‌بعدی
از سایه‌روشن عمق می‌فهمد؛ خط‌نگاری سایه ندارد. سایت همین ماژول را پیش از صف صدا می‌زند (پاسخِ فوری) و سرورِ پردازش پیش از اجرای موتور.

سنجه‌ها روی نسخهٔ ≤ ۵۱۲ پیکسلی:
  ink_survival  سهمی از «غیرِ کاغذ» که پس از چند پیکسل سایش می‌ماند (خطِ نازک ≈ ۰؛ جسمِ توپُر نزدیکِ ۱)
  hollow        سهمِ «کاغذ» درونِ محیطِ شکل (نقشهٔ خطی تقریباً توخالی است)
  thin          سهمی از کلِ شکل (با درونش) که با سایش از بین می‌رود (سیم، زنجیر، خط‌های باز)
  flat_ink      پراکندگیِ روشناییِ درونِ جوهر (خطِ ضخیمِ کشیده ≈ ۰؛ عکسِ حلقه یا قابِ واقعی سایه و برق دارد)
کاغذی که نورِ یکنواخت ندارد (عکسِ موبایل از نقشه) اول با یک رویهٔ درجهٔ دو هموار می‌شود (_flatten) و بعد همین سنجه‌ها روی آن می‌آید.
خروجیِ check: {"level": "ok"|"warn"|"refuse"، "code"، "text" (فارسی)، "metrics"}.

Source photo pre-check for image-to-3D (numpy + Pillow only; shared by the site and the node).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import p3d_mesh as M  # noqa: E402

SIDE = 512
#: کوتاه‌ترین ضلعِ محصول (پیکسلِ عکسِ اصلی) که کمتر از آن ساخت رد می‌شود؛ ۲۵۶ (p3d_prep.MIN_SUBJECT_PX) فقط هشدار است
MIN_REFUSE_PX = 96
#: اختلافِ رنگ با کاغذ (۰..۲۵۵) که از آن به بعد «غیرِ کاغذ» است
INK_DIFF = 28
#: سایه‌روشنِ کم‌رنگِ محصولِ سفید روی زمینهٔ سفید: اختلاف از این بیشتر و از INK_DIFF کمتر (نوفهٔ JPEG کمتر از این است)
SOFT_DIFF = 8
#: خطِ ضخیم: جوهری که با سایشِ این سهم از بلندای شکل تقریباً تمام می‌شود، هنوز خط است نه جسم
THICK_LINE = 0.028
#: پراکندگیِ روشناییِ (۰..۲۵۵) درونِ جوهر که کمتر از آن یعنی رنگِ یکدستِ چاپی/کشیده، نه عکس
FLAT_INK = 4.0

TEXTS = {
    "line_drawing": "این تصویر خط‌نگاری یا نقشهٔ فنی است، نه عکسِ محصول. مدلِ سه‌بعدی از سایه‌روشنِ عکس ساخته می‌شود و از خط‌های نازک فقط یک شکلِ تخت و سیم‌مانند "
                    "درمی‌آید. یک عکسِ واقعیِ محصول با پس‌زمینهٔ ساده بگذارید.",
    "maybe_drawing": "این تصویر بیشتر به طراحی یا نقشه می‌ماند تا عکس؛ نتیجه ممکن است تخت شود. اگر عکسِ واقعیِ محصول را دارید آن را بگذارید.",
    "no_solid_object": "در این تصویر جسمِ توپُری دیده نمی‌شود (فقط خط‌ها یا قطعه‌های خیلی نازک)؛ مدلِ سه‌بعدی از سیم، زنجیر و توری خوب درنمی‌آید.",
    "low_contrast": "محصول تقریباً هم‌رنگِ پس‌زمینه است و لبه‌هایش به‌سختی دیده می‌شود؛ عکس با پس‌زمینهٔ تیره‌تر یا رنگی مدلِ بهتری می‌دهد.",
    "empty": "در این تصویر محصولی پیدا نشد (تصویر یکدست است). عکسی بگذارید که محصول وسطِ کادر و کامل دیده شود.",
    "too_small": "محصول در این تصویر خیلی کوچک است (ضلعِ کوتاه کمتر از %d پیکسل)؛ عکسِ بزرگ‌تر یا نزدیک‌تر بگذارید." % MIN_REFUSE_PX,
}


def _result(level, code, metrics):
    """خروجیِ یکدستِ check. ورودی: سطح، کد، سنجه‌ها. خروجی: dict."""
    return {"level": level, "code": code, "text": TEXTS.get(code, ""), "metrics": metrics}


def _on_paper(im):
    """تصویر را روی کاغذِ یکدست می‌برد: عکسِ شفاف روی سفید (یا سیاه اگر خودش روشن است) می‌نشیند. ورودی: Image. خروجی: (rgb float32، آیا آلفا داشت)."""
    a = np.asarray(im.convert("RGBA"), dtype=np.float32)
    al = a[..., 3:] / 255.0
    cut = float((al < 0.03).mean()) > 0.02
    if not cut:
        return a[..., :3], False
    op = al[..., 0] > 0.5
    lum = float(np.median(a[..., :3][op].mean(axis=1))) if op.any() else 0.0
    return a[..., :3] * al + (0.0 if lum > 200 else 255.0) * (1.0 - al), True


def _flatten(rgb):
    """نورِ نایکنواختِ کاغذ را برمی‌دارد: یک رویهٔ درجهٔ دو روی پیکسل‌های زمینه می‌نشاند و تصویر را نسبت به آن روی سفید می‌برد.

    ورودی: rgb float32. خروجی: (rgb ِ هموارشده یا None اگر زمینه یک کاغذِ آرام نبود، سهمِ پیکسل‌هایی که روی رویه می‌نشینند). بی اثرِ جانبی."""
    h, w = rgb.shape[:2]
    a = np.asarray(Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3)), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    x, y = (xx.ravel() / w - 0.5).astype(np.float32), (yy.ravel() / h - 0.5).astype(np.float32)
    A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=1)
    px, lum = a.reshape(-1, 3), a.reshape(-1, 3).mean(axis=1)
    # شروع از حاشیه (زمینه)، بعد هر چه روی همان رویه می‌نشیند
    pick = (np.abs(x) > 0.44) | (np.abs(y) > 0.44)
    pick &= lum > np.percentile(lum[pick], 25)
    for _ in range(6):
        if int(pick.sum()) < 200:
            return None, 0.0
        idx = np.nonzero(pick)[0][:: max(1, int(pick.sum()) // 20000)]
        c, *_rest = np.linalg.lstsq(A[idx], lum[idx], rcond=None)
        pick = np.abs(lum - A @ c) < 14.0
    share = float(pick.mean())
    idx = np.nonzero(pick)[0][:: max(1, int(pick.sum()) // 20000)]
    if share < 0.35 or not len(idx):
        return None, share
    C, *_rest = np.linalg.lstsq(A[idx], px[idx], rcond=None)
    surf = np.maximum(A @ C, 40.0)
    return np.clip(px / surf * 235.0, 0, 255).reshape(h, w, 3).astype(np.float32), share


def check(im):
    """تصویر را وارسی می‌کند. ورودی: Image (هر حالت). خروجی: dict(level، code، text، metrics). بی اثرِ جانبی."""
    w0, h0 = im.size
    if min(w0, h0) < MIN_REFUSE_PX:                      # پیش از هر چیز: خودِ فایل کوچک است (تصویرِ یکدستِ ۶۰ پیکسلی هم «کوچک» است، نه «خالی»)
        return _result("refuse", "too_small", {"image_px": [w0, h0]})
    s = min(1.0, SIDE / float(max(w0, h0)))
    small = im.convert("RGBA").resize((max(8, int(w0 * s)), max(8, int(h0 * s))), Image.LANCZOS) if s < 1.0 else im
    rgb, cut = _on_paper(small)
    h, w = rgb.shape[:2]

    def paper_of(a):
        """رنگِ زمینه و سهمی از حاشیهٔ کادر که همان رنگ است. ورودی: rgb. خروجی: (رنگ، سهم)."""
        border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]], axis=0)
        p = np.median(border, axis=0)
        return p, float((np.abs(border - p).max(axis=1) <= INK_DIFF).mean())

    paper, uniform = paper_of(rgb)
    first, lit = uniform, False
    if uniform < 0.97 and not cut:
        flat, share = _flatten(rgb)
        if flat is not None:
            p2, u2 = paper_of(flat)
            if u2 >= 0.80 and u2 > uniform:
                rgb, paper, uniform, lit = flat, p2, u2, True
    diff = np.abs(rgb - paper).max(axis=2)
    ink = diff > INK_DIFF
    met = {"paper_uniform": round(first, 3), "own_alpha": bool(cut), "uneven_light": lit}
    if uniform < 0.80:
        return _result("ok", "", met)                    # پس‌زمینهٔ واقعی: خط‌نگاری روی کاغذ نیست؛ بقیه با حذفِ پس‌زمینه سنجیده می‌شود
    n = int(ink.sum())
    # محصولِ سفید روی سفید: سایهٔ ملایمش ناحیه‌ای پهن درونِ کادر است؛ خط‌نگاری چنین ناحیه‌ای ندارد و طیفِ رنگیِ پس‌زمینه به لبه‌های کادر می‌رسد
    soft = M._erode((diff > SOFT_DIFF) & ~M._dilate(ink, 2), 1)
    edge = np.concatenate([soft[1], soft[-2], soft[:, 1], soft[:, -2]])
    shaded = float(edge.mean()) < 0.10 and int(soft.sum()) > max(0.02 * h * w, 0.5 * n)
    met["soft_shading"] = round(float(soft.mean()), 3)
    if n < 60:
        if shaded or (lit and first < 0.80):             # زمینهٔ سایه‌دار: شاید محصول هم‌رنگِ زمینه باشد؛ رد نمی‌شود
            return _result("warn", "low_contrast", met)
        return _result("refuse", "empty", met)
    ys, xs = np.nonzero(ink)
    # جعبهٔ محکم (صدکِ ۱ تا ۹۹) تا یک لکهٔ دور اندازه را بزرگ نشان ندهد
    x0, x1, y0, y1 = (float(v) for v in (*np.percentile(xs, (0.5, 99.5)), *np.percentile(ys, (0.5, 99.5))))
    long_side = max(x1 - x0, y1 - y0) + 1.0
    met["subject_px"] = [int(round((x1 - x0 + 1) / s)), int(round((y1 - y0 + 1) / s))]
    if min(met["subject_px"]) < MIN_REFUSE_PX:
        return _result("warn" if lit and first < 0.80 else "refuse", "too_small", met)
    r = max(1, int(round(long_side * 0.006)))            # نیم‌ضخامتِ خطِ معمول
    shape = M.fill_holes(ink)
    met["ink_survival"] = round(float(M._erode(ink, r).sum()) / n, 3)
    met["hollow"] = round(1.0 - n / float(max(1, shape.sum())), 3)
    met["thin"] = round(1.0 - float(M._erode(shape, r).sum()) / float(max(1, shape.sum())), 3)
    px = rgb[ink]
    met["ink_chroma"] = round(float(np.median(px.max(axis=1) - px.min(axis=1))), 1)
    lines = met["ink_survival"] < 0.30
    if lines and (met["hollow"] > 0.45 or met["thin"] > 0.70):
        if shaded:
            return _result("warn", "low_contrast", met)
        if met["ink_chroma"] < 40:
            return _result("refuse", "line_drawing", met)
        return _result("warn", "no_solid_object", met)
    if met["thin"] > 0.70:
        return _result("warn", "no_solid_object", met)
    # خطِ ضخیم: با سایشِ معمول زنده می‌ماند، ولی توخالی است، هیچ جایش پهن نیست و درونش یک رنگِ یکدست است
    met["thick_survival"] = round(float(M._erode(ink, max(r + 1, int(round(long_side * THICK_LINE)))).sum()) / n, 3)
    if met["hollow"] > 0.45 and met["thick_survival"] < 0.05 and not shaded:
        core = M._erode(ink, 2)
        inner = rgb[core].mean(axis=1) if int(core.sum()) > 50 else np.zeros(1)
        met["flat_ink"] = round(float(np.percentile(inner, 90) - np.percentile(inner, 10)) / 2.0, 1)
        if met["flat_ink"] < FLAT_INK * (3.0 if lit else 1.0) and met["ink_chroma"] < 40:
            return _result("warn", "maybe_drawing", met)
    if met["ink_survival"] < 0.50 and met["hollow"] > 0.45 and not shaded:
        return _result("warn", "maybe_drawing" if met["ink_chroma"] < 40 else "no_solid_object", met)
    return _result("ok", "", met)


def check_file(path):
    """check روی فایلِ تصویر (با چرخشِ EXIF). ورودی: مسیر. خروجی: dict؛ فایلِ ناخوانا استثنا می‌دهد."""
    with Image.open(path) as im:
        return check(ImageOps.exif_transpose(im))
