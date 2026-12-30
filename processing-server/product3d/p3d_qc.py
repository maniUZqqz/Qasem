# -*- coding: utf-8 -*-
"""کنترلِ کیفیتِ مدلِ سه‌بعدیِ ساخته‌شده از عکس: سنجه‌ها، امتیازِ ۰..۱۰۰، «حکمِ فارسی» و پیشنهادهای بهبود.

ورودی: نتیجهٔ مرحلهٔ build (آمارِ مش و بافت)، مشِ نهایی (qc_mesh.npz)، ماسکِ عکس‌ها، کیفیتِ عکس‌ها (p3d_prep)، فهرستِ فایل‌ها.
خروجی: dict با
  metrics   سنجه‌های عددی (سیلوئت IoU، آب‌بندی، پوششِ بافت، سهمِ سوراخ‌های بافت، اندازه‌ها، اختلافِ رنگِ مدل با عکس ...)
  score     عددِ ۰..۱۰۰       verdict  یکی از excellent/good/fair/poor/failed (failed = مدل خراب است؛ سایت ساخت را «ناموفق» ثبت می‌کند)      verdict_fa  حکمِ فارسی
  issues    [{code, level (info|warn|bad), text}]  (متنِ فارسی)
  actions   [{action, text}]   action ∈ retry_alt، add_photos، new_photo، give_dims، retry_same

متن‌های فارسیِ پنل همین‌جا ساخته می‌شوند تا هم پنل و هم صفحهٔ عمومی یک زبان بشنوند.
QC of a generated product model: metrics, a 0-100 score, a Persian verdict and suggested next steps. numpy only.
"""
import os

import numpy as np

import p3d_mesh as M

VERDICT_FA = {
    "excellent": "عالی — آمادهٔ انتشار",
    "good": "خوب — قابل‌استفاده؛ یک نگاهِ سریع بیندازید",
    "fair": "قابل‌قبول — پیش از انتشار بازبینی کنید",
    "poor": "ضعیف — پیشنهاد می‌شود دوباره بسازید",
    "failed": "ناموفق — مدل خراب است و نباید منتشر شود",
}
#: ساختِ پیش‌نویس هر امتیازی بگیرد همین را می‌گوید: بافت و شکلش سبک است و «خوب، قابل‌استفاده» مشتری را گمراه می‌کرد (۱۴۰۵/۱۰/۰۹، آب‌پاشِ اباوان)
DRAFT_FA = "پیش‌نویس — فقط برای دیدنِ شکلِ کلی؛ برای سایت با کیفیتِ «استاندارد» بسازید"

#: مشکلِ عکس ← (سطح، متنِ فارسی)
PHOTO_ISSUES = {
    "low_res": ("warn", "وضوحِ عکس پایین است (محصول کمتر از ۲۵۶ پیکسل پهنا/بلندا دارد)؛ عکسِ بزرگ‌تر جزئیاتِ بهتری می‌دهد."),
    "truncated": ("warn", "بخشی از محصول از کادرِ عکس بیرون زده؛ مدل در آن قسمت حدسی ساخته می‌شود. عکسی بگیرید که کلِ محصول در کادر باشد."),
    "tiny_subject": ("warn", "محصول در عکس خیلی کوچک است؛ نزدیک‌تر عکس بگیرید."),
    "multiple_objects": ("warn", "در عکس چند جسمِ جدا دیده می‌شود؛ فقط بزرگ‌ترین‌شان مدل شد. عکسِ تک‌محصول بهتر است."),
    "blurry": ("warn", "عکس تار است؛ عکسِ شارپ‌تر بافتِ بهتری می‌دهد."),
    "bg_uncertain": ("warn", "جداکردنِ محصول از پس‌زمینه قطعی نبود؛ با پس‌زمینهٔ ساده و یکدست عکس بگیرید."),
    "empty": ("bad", "در عکس محصولی پیدا نشد."),
}


def silhouette_checks(qc_npz, photos):
    """سیلوئتِ مدلِ نهایی را با عکس‌ها می‌سنجد.

    ورودی: qc_npz (مسیرِ فایل با verts/faces)، photos: فهرستِ {index، mask (بولی)، trusted، yaw (اگر عکسِ کمکی)}.
    خروجی: dict: primary_iou، others [{index، yaw، iou}].
    """
    d = np.load(qc_npz)
    v, f = d["verts"].astype(np.float64), d["faces"].astype(np.int64)
    pts = M.sample_surface(v, f, 100000)
    pts = pts - (pts.min(axis=0) + pts.max(axis=0)) / 2.0
    out = {"primary_iou": 0.0, "others": []}
    for ph in photos:
        mask = ph["mask"]
        if ph.get("primary"):
            out["primary_iou"] = round(M.iou(M.normalize_mask(M.front_mask(pts)), M.normalize_mask(mask)), 4)
        else:
            yaw, s = M.best_yaw(pts, mask, step=15)
            out["others"].append({"index": ph["index"], "yaw": yaw, "iou": round(s, 4)})
    return out


#: مشِ خراب (نه «ضعیف»): حدها از مدل‌های واقعیِ گره ۴۲ (بنگرید به docs/product3d/README-fa.md، «حکمِ ناموفق»)
FAIL_IOU = 0.45             # سیلوئت تقریباً هیچ ربطی به عکس ندارد
FLAT_RATIO = 0.10           # کوچک‌ترین بُعد / بزرگ‌ترین بُعد: صفحهٔ تخت ...
FLAT_MID = 0.25             # ... و هم‌زمان کوچک‌ترین / میانی (میله و لوله هم دو بُعدِ کوچک دارند ولی تخت نیستند)
WIRE_WALL = 0.015           # ضخامتِ میانگینِ جسم (۲V/A) / بزرگ‌ترین بُعد: سیم/توری
SHEET_WALL = 0.030          # تخت و هم‌زمان نازک
SHEET_FILL = 0.40           # حجم/حجمِ جعبه: ورقِ توپُر (کارت، برچسب) بالای این است و توری یا قابِ سیمی خیلی پایین‌تر
FAIL_DIMS = 0.75            # اختلافِ یک بُعد با اندازهٔ واردشده
POOR_DIMS = 0.50
#: سهمِ سطحِ تکه‌های جداافتاده (بیرون از جعبهٔ تکهٔ اصلی) که حکم را پایین می‌آورد
DETACHED_FAIR = 0.01
DETACHED_POOR = 0.05


def mesh_checks(qc_npz):
    """جسمِ نهایی را از نظرِ «توپُر بودن» می‌سنجد (وضوحِ شکل را silhouette_checks می‌سنجد).

    ورودی: مسیرِ qc_mesh.npz (verts، faces). خروجی: dict(flat = کوچک‌ترین/بزرگ‌ترین بُعد، flat_mid = کوچک‌ترین/بُعدِ میانی، wall = ضخامتِ میانگین ۲V/A نسبت به بزرگ‌ترین بُعد،
    fill = حجم/حجمِ جعبه، parts، detached = سهمِ سطحِ تکه‌هایی که از تکهٔ اصلی بیرون زده‌اند). پوستهٔ درونیِ جسمِ توخالی «جداافتاده» حساب نمی‌شود.
    """
    d = np.load(qc_npz)
    v, f = d["verts"].astype(np.float64), d["faces"].astype(np.int64)
    if not len(f):
        return {"flat": 0.0, "flat_mid": 0.0, "wall": 0.0, "fill": 0.0, "parts": 0, "detached": 0.0}
    ext = np.maximum(v[f].reshape(-1, 3).max(axis=0) - v[f].reshape(-1, 3).min(axis=0), 1e-12)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    cr = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(cr, axis=1)
    o = v.mean(axis=0)
    vol = abs(float(np.einsum("ij,ij->i", a - o, cr).sum()) / 6.0)
    total = max(float(area.sum()), 1e-12)
    lab = M.component_labels(f, len(v))[f[:, 0]]
    ids, inv = np.unique(lab, return_inverse=True)
    share = np.bincount(inv, weights=area) / total
    main = int(np.argmax(share))
    lo, hi = v[f[inv == main]].reshape(-1, 3).min(axis=0), v[f[inv == main]].reshape(-1, 3).max(axis=0)
    tol = 0.01 * float(ext.max())
    detached = 0.0
    for i in range(len(ids)):
        if i == main or share[i] < 0.002:
            continue
        p = v[f[inv == i]].reshape(-1, 3)
        if (p.min(axis=0) < lo - tol).any() or (p.max(axis=0) > hi + tol).any():
            detached += float(share[i])
    return {"flat": round(float(ext.min() / ext.max()), 4), "flat_mid": round(float(ext.min() / np.median(ext)), 4), "wall": round(2.0 * vol / total / float(ext.max()), 4), "fill": round(vol / float(ext.prod()), 4),
            "parts": int(len(ids)), "detached": round(detached, 4)}


def solid_verdict(solid, iou, dims_dev, dims_flat, source_code=""):
    """از سنجه‌های جسم حکمِ سخت می‌گیرد (میانگینِ امتیازها نباید مدلِ خراب را «قابل‌قبول» کند).

    ورودی: solid (mesh_checks یا None)، iou، dims_dev (بیشترین اختلاف با اندازهٔ واردشده، ۰ اگر داده نشد)، dims_flat (خودِ محصول طبقِ اندازه‌ها تخت است؟
    None = نامعلوم)، source_code (کدِ هشدارِ پیش‌بررسیِ عکس). خروجی: (سقفِ حکم یا None، [{code، level، text}]). بی اثرِ جانبی.
    """
    rows, cap = [], None

    def add(limit, code, text):
        """یک مشکل را ثبت و سقف را (در صورتِ سخت‌تر بودن) پایین می‌آورد."""
        nonlocal cap
        rows.append({"code": code, "level": "bad" if limit != "fair" else "warn", "text": text})
        if cap is None or _RANK[limit] < _RANK[cap]:
            cap = limit

    if iou < FAIL_IOU:
        add("failed", "shape_unrelated", "مدل از روبه‌رو تقریباً هیچ شباهتی به عکس ندارد (هم‌پوشانی %d٪)." % round(iou * 100))
    if dims_dev > FAIL_DIMS:
        add("failed", "dims_broken", "یکی از ابعادِ مدل %d٪ با اندازهٔ واردشده فرق دارد؛ یا مدل له شده یا اندازه‌ها اشتباه وارد شده‌اند." % round(dims_dev * 100))
    elif dims_dev > POOR_DIMS:
        add("poor", "dims_far", "یکی از ابعادِ مدل %d٪ با اندازهٔ واردشده فرق دارد." % round(dims_dev * 100))
    if solid:
        wall = solid["wall"]
        flat = solid["flat"] < FLAT_RATIO and solid["flat_mid"] < FLAT_MID and not dims_flat
        # کارت و ورقِ واقعاً نازک (اندازه‌ها می‌گویند) همین ضخامت را دارد؛ فقط اگر جعبه‌اش پُر نباشد سیم/توری است
        if wall < WIRE_WALL and not (dims_flat and solid["fill"] >= SHEET_FILL):
            add("failed", "wire_mesh", "مدل جسمِ توپُر نیست؛ فقط لایه یا رشته‌های بسیار نازک ساخته شده است.")
        elif flat and wall < SHEET_WALL:
            add("failed", "flat_mesh", "مدل یک صفحهٔ تخت و نازک شده و عمقِ محصول ساخته نشده است.")
        elif flat:
            add("fair", "flat_shape", "مدل خیلی تخت است؛ اگر محصول در واقع عمق دارد، عکسی از زاویهٔ سه‌چهارم بگذارید.")
        if source_code == "maybe_drawing" and solid["flat"] < 0.2 and solid["flat_mid"] < FLAT_MID:
            add("failed", "flat_from_drawing", "عکسِ منبع به طراحی می‌ماند و مدل هم تخت درآمده است.")
        if solid["detached"] >= DETACHED_FAIR:
            add("poor" if solid["detached"] >= DETACHED_POOR else "fair", "detached_part",
                "بخشی از مدل (%d٪ سطح) از بدنهٔ اصلی جدا افتاده و در هوا مانده است." % max(1, round(solid["detached"] * 100)))
    return cap, rows


def _srgb_to_lab(rgb):
    """رنگ‌های sRGB (۰..۲۵۵، آرایهٔ [N,3]) ⇐ Lab (D65). ورودی: آرایهٔ numpy. خروجی: آرایهٔ [N,3] float (L در ۰..۱۰۰)."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = c @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116.0)
    return np.stack([116.0 * f[:, 1] - 16.0, 500.0 * (f[:, 0] - f[:, 1]), 200.0 * (f[:, 1] - f[:, 2])], axis=1)


def _fg_lab(rgba, min_alpha=200, with_p90=False):
    """میانهٔ رنگِ Lab ِ پیکسل‌های مات (آلفا ≥ min_alpha) یک تصویرِ RGBA؛ کمتر از ۲۰۰ پیکسل ⇒ None.

    ورودی: آرایهٔ [H,W,4] uint8؛ with_p90 ⇒ صدکِ ۹۰ ِ روشنی (L) هم برمی‌گردد (برای سنجشِ براقیِ رندر).
    خروجی: (L، a، b) یا (L، a، b، L90) یا None. میانه (نه میانگین) تا برق و سایه‌های کوچک حکم را عوض نکنند.
    """
    a = np.asarray(rgba)
    if a.ndim != 3 or a.shape[2] < 4:
        return None
    px = a[..., :3][a[..., 3] >= min_alpha]
    if len(px) < 200:
        return None
    if len(px) > 60000:
        px = px[np.linspace(0, len(px) - 1, 60000).astype(np.int64)]
    lab = _srgb_to_lab(px)
    med = tuple(float(x) for x in np.median(lab, axis=0))
    return med + (float(np.percentile(lab[:, 0], 90)),) if with_p90 else med


#: رنگِ رندرِ استودیو در برابرِ رنگِ واقعیِ کالا. تا ۴٫۴۶ نورِ استودیو حدودِ ۵ برابر زیاد بود و همین منحنی همان خطا را «طبیعی» می‌شمرد (L ِ ۴۴ ⇐ ۸۶٫۵؛
#: درپوش و آبپاشِ مشکیِ ABAone نقره‌ای درآمدند و «عالی» گرفتند). با STUDIO_EXPOSURE در p3d_blender.py رندر رنگِ خودِ کالا را نشان می‌دهد. اندازه‌گیریِ
#: ۲۰۲۶-۱۲-۲۶ روی گرهٔ ۴۲ (درپوش با هشت رنگِ یکنواختِ معلوم، و دو محصولِ واقعیِ مشکی): L ِ ۳⇐۸، ۱۸٫۵⇐۲۱، ۳۰⇐۲۹، ۵۴⇐۵۴، ۷۶⇐۷۶٫۵، ۸۱⇐۸۲، ۹۶٫۵⇐۹۴٫۵ و
#: اشباع بی‌تغییر (زرد، قرمز، آبی ±۳). اگر نورِ استودیو عوض شد این اعداد باید از نو سنجیده شوند.
RENDER_L_CURVE = ((0.0, 5.0), (3.4, 8.0), (18.5, 21.0), (30.0, 29.0), (54.0, 53.8), (76.0, 76.5), (81.0, 82.0), (96.5, 94.5), (100.0, 96.0))
RENDER_CHROMA = 1.0
#: آستانه‌های اختلافِ رنگ با «رنگِ مورد انتظارِ رندر» (ΔE76). درپوشِ مشکی با نورِ درست ۳، همان درپوشِ نقره‌ای‌شدهٔ قدیم ۳۳، مدلِ سفید برای کالای مشکی ≈ ۸۰.
COLOR_WARN_DE = 15.0
COLOR_BAD_DE = 25.0
#: براقیِ رندر: صدکِ ۹۰ ِ روشنیِ رندر منهای روشنیِ مورد انتظار برای صدکِ ۹۰ ِ عکس. درپوشِ مشکیِ مات ۱۳، آبپاش ۶؛ همان درپوش وقتی «کروم» درآمده بود ۵۵.
#: بالاتر از این ⇒ هشدارِ «براق‌تر/فلزی‌تر از عکس» و حکمِ حداکثر «خوب».
SHINE_WARN = 28.0


def expected_render_lab(photo_lab):
    """رنگِ Lab ای که رندرِ استودیو برای کالایی با این رنگِ عکس باید نشان دهد (منحنیِ RENDER_L_CURVE و ضریبِ RENDER_CHROMA).

    ورودی: (L، a، b) ِ عکس. خروجی: (L، a، b) ِ مورد انتظار. بی اثرِ جانبی.
    """
    L, a, b = (float(x) for x in photo_lab)
    xs = [p[0] for p in RENDER_L_CURVE]
    ys = [p[1] for p in RENDER_L_CURVE]
    return float(np.interp(L, xs, ys)), a * RENDER_CHROMA, b * RENDER_CHROMA


def color_check(photo_cut_png, render_png):
    """رنگِ مدل را با عکس می‌سنجد: عکسِ بریدهٔ اصلی (cut ِ شفاف) در برابرِ رندرِ شفافِ روبه‌رو (angle_front.png).

    ورودی: دو مسیرِ PNG. خروجی: dict {photo_lab، model_lab، expected_lab، delta_e (با رنگِ مورد انتظارِ رندر)، raw_delta_e (عکس با رندر)،
    delta_l} یا None (فایل نبود/پیکسل کم بود). بی اثرِ جانبی.
    """
    try:
        from PIL import Image
        if not (photo_cut_png and render_png and os.path.isfile(photo_cut_png) and os.path.isfile(render_png)):
            return None
        p = _fg_lab(np.asarray(Image.open(photo_cut_png).convert("RGBA")), with_p90=True)
        m = _fg_lab(np.asarray(Image.open(render_png).convert("RGBA")), with_p90=True)
    except Exception:  # noqa: BLE001 — نبودِ سنجهٔ رنگ نباید ساخت را خراب کند
        return None
    if p is None or m is None:
        return None
    p, p90, m, m90 = p[:3], p[3], m[:3], m[3]
    e = expected_render_lab(p)
    de = float(np.sqrt(sum((x - y) ** 2 for x, y in zip(e, m))))
    raw = float(np.sqrt(sum((x - y) ** 2 for x, y in zip(p, m))))
    shine = m90 - expected_render_lab((p90, 0.0, 0.0))[0]
    return {"photo_lab": [round(x, 1) for x in p], "model_lab": [round(x, 1) for x in m], "expected_lab": [round(x, 1) for x in e],
            "delta_e": round(de, 1), "raw_delta_e": round(raw, 1), "delta_l": round(m[0] - e[0], 1),
            "photo_l90": round(p90, 1), "model_l90": round(m90, 1), "shine": round(shine, 1)}


def _tone_fa(lab):
    """توصیفِ فارسیِ کوتاهِ روشنی/رنگ از Lab (مثلاً «تیره/مشکی»، «خاکستری»، «روشن/سفید»، «رنگی»). ورودی: (L، a، b). خروجی: str."""
    L, a, b = lab
    chroma = (a * a + b * b) ** 0.5
    if chroma > 20:
        return "رنگی"
    if L < 30:
        return "تیره/مشکی"
    if L < 70:
        return "خاکستری"
    return "روشن/سفید"


#: سقفِ حکم (آموخته از آزمونِ واقعیِ ۱۴۰۵/۰۹/۲۸ روی عکس‌های ABAone و چغر): مدلی که سیلوئتش از روبه‌رو کمتر از این با عکس
#: می‌خواند هرچقدر هم بقیهٔ سنجه‌ها خوب باشد «خوب/عالی» نمی‌گیرد (زانوییِ ABAone: هم‌پوشانیِ ۶۹٪ ولی امتیازِ ۷۸ و تکه‌های شکسته).
CAP_POOR_IOU = 0.62
CAP_FAIR_IOU = 0.75
#: سهمِ بافتِ پخته‌نشده (لکهٔ سیاه) که بیش از آن حکم حداکثر «قابل‌قبول» است (شیر توپیِ ABAone: ۲۱٪ ولی «خوب»).
CAP_FAIR_MISS = 0.15
_RANK = {"failed": -1, "poor": 0, "fair": 1, "good": 2, "excellent": 3}
_TOP = {"failed": 19.9, "poor": 44.9, "fair": 64.9, "good": 79.9}


def cap_verdict(verdict, score, iou, miss, color_de=None, shine=None):
    """حکم را با سقف‌های سخت محدود می‌کند تا عددِ میانگین عیبِ آشکار را نپوشاند.

    ورودی: verdict (حکمِ حاصل از امتیاز)، score (۰..۱۰۰)، iou (هم‌پوشانیِ سیلوئتِ روبه‌رو)، miss (سهمِ بافتِ پخته‌نشده)،
    color_de (اختلافِ رنگِ مدل با رنگِ مورد انتظارِ رندر، ΔE؛ None = سنجیده نشد). رنگِ خیلی متفاوت ⇒ حداکثر «قابل‌قبول»، متفاوت ⇒ حداکثر «خوب».
    shine (براقیِ رندر نسبت به عکس؛ None = سنجیده نشد): بیش از SHINE_WARN ⇒ حداکثر «خوب».
    خروجی: (verdict، score، capped) — score در صورتِ سقف‌خوردن به بالاترین عددِ همان حکم بریده می‌شود تا عدد و حکم با هم بخوانند؛
    capped فهرستِ دلیل‌ها («silhouette»، «texture_holes»، «color»، «shine») یا فهرستِ خالی. بی اثرِ جانبی.
    """
    cap, why = "excellent", []
    if iou < CAP_POOR_IOU:
        cap, why = "poor", ["silhouette"]
    elif iou < CAP_FAIR_IOU:
        cap, why = "fair", ["silhouette"]
    if miss > CAP_FAIR_MISS and _RANK[cap] > _RANK["fair"]:
        cap = "fair"
    if miss > CAP_FAIR_MISS:
        why.append("texture_holes")
    if color_de is not None and color_de > COLOR_WARN_DE:
        limit = "fair" if color_de > COLOR_BAD_DE else "good"
        if _RANK[cap] > _RANK[limit]:
            cap = limit
        why.append("color")
    if shine is not None and shine > SHINE_WARN:
        if _RANK[cap] > _RANK["good"]:
            cap = "good"
        why.append("shine")
    if _RANK[verdict] <= _RANK[cap]:
        return verdict, score, []
    return cap, round(min(score, _TOP[cap]), 1), why


def _clamp01(x):
    """x را به بازهٔ [0,1] می‌برد. ورودی: عدد. خروجی: عدد."""
    return float(max(0.0, min(1.0, x)))


def build_qc(build, sil, prep_rows, primary, engine, files, dims_given, orient=None, validation=None, color=None, solid=None, quality="standard"):
    """حکمِ نهاییِ کیفیت. ورودی‌ها: build (نتیجهٔ مرحلهٔ Blender)، sil (silhouette_checks)، prep_rows (p3d_prep.prepare)، primary (ایندکسِ عکسِ اصلی)،
    engine (triposr|hunyuan)، files (نام‌ها ← dict)، dims_given (آیا اندازهٔ واقعی داده شد)، orient (نتیجهٔ جهت‌یابی)،
    validation (نتیجهٔ مرحلهٔ validate: ورودِ دوبارهٔ خروجی‌ها در Blender)، color (نتیجهٔ color_check: رنگِ مدل در برابرِ عکس؛ None = سنجیده نشد)،
    solid (نتیجهٔ mesh_checks: تختی، ضخامت، تکهٔ جداافتاده؛ None = سنجیده نشد)، quality (draft|standard|high).
    «عالی — آمادهٔ انتشار» فقط وقتی داده می‌شود که هیچ هشداری نباشد و ساخت «پیش‌نویس» نباشد (آب‌پاشِ ABAone، ۱۴۰۵/۱۰/۰۵: پیش‌نویسِ
    بدنه‌ذوب‌شده با هم‌پوشانیِ ۷۷٪ و هشدارِ شکل، نمرهٔ ۸۱ و «آمادهٔ انتشار» گرفته بود).

    خروجی: dict (metrics، score، verdict، verdict_fa، issues، actions).
    """
    issues, actions = [], []
    lods = build.get("lods") or {}
    hi = lods.get("high") or next(iter(lods.values()), {})
    topo = build.get("topology_after") or {}
    cl = build.get("cleanup") or {}
    iou = float(sil.get("primary_iou") or 0.0)

    # ── شکل
    shape = _clamp01((iou - 0.55) / (0.90 - 0.55))
    if iou < 0.62:
        issues.append({"code": "silhouette_low", "level": "bad", "text": "شکلِ مدل از روبه‌رو با عکس خیلی فرق دارد (هم‌پوشانی %d٪)." % round(iou * 100)})
    elif iou < 0.78:
        issues.append({"code": "silhouette_mid", "level": "warn", "text": "شکلِ مدل با عکس نسبتاً می‌خواند (هم‌پوشانی %d٪)؛ جزئیاتِ ظریف ممکن است فرق کند." % round(iou * 100)})

    # ── آب‌بندی (مش بسته، بی‌سوراخ)
    wt = 1.0 if (topo.get("boundary", 0) == 0 and topo.get("nonmanifold", 0) == 0) else _clamp01(1.0 - 4.0 * (1.0 - float(topo.get("watertight_ratio", 0))))
    if topo.get("boundary", 0) or topo.get("nonmanifold", 0):
        issues.append({"code": "not_watertight", "level": "warn", "text": "مش کاملاً بسته نیست (%d لبهٔ باز، %d لبهٔ ناجور)؛ برای چاپِ سه‌بعدی باید اصلاح شود." % (topo.get("boundary", 0), topo.get("nonmanifold", 0))})
    if cl.get("floaters_removed"):
        issues.append({"code": "floaters", "level": "info", "text": "%d تکهٔ شناورِ اضافی حذف شد." % cl["floaters_removed"]})
    if (build.get("remesh") or {}).get("applied"):
        issues.append({"code": "remeshed", "level": "info", "text": "مشِ هوش مصنوعی ناجور بود و یکدست بازسازی شد (رنگِ رأس‌ها کنار رفت و بافت از عکس آمد)."})
    if cl.get("holes_filled"):
        issues.append({"code": "holes_filled", "level": "info", "text": "%d سوراخِ کوچک پر شد." % cl["holes_filled"]})

    # ── بافت
    miss = float(hi.get("miss_ratio", 1.0))
    std = float(hi.get("std", 0.0))
    cover = float(hi.get("uv_coverage", 0.0))
    tex = _clamp01(1.0 - miss * 6.0) * (0.5 + 0.5 * _clamp01(std / 0.05)) * (0.6 + 0.4 * _clamp01(cover / 0.45))
    if miss > 0.05:
        issues.append({"code": "texture_holes", "level": "warn", "text": "در %d٪ از بافت رنگی پخته نشده (لکه‌های سیاه)؛ معمولاً از مشِ ناقص می‌آید." % round(miss * 100)})
    if std < 0.02:
        issues.append({"code": "flat_texture", "level": "warn", "text": "بافت تقریباً یک‌رنگ است؛ شاید عکس طراحی/خط‌کشی یا بسیار ساده بود."})

    # ── رنگ (مدل در برابرِ عکس): بی‌آن «عالی» به مدلی داده می‌شد که شکلش درست ولی رنگش آشکارا غلط بود (درپوشِ مشکی ⇐ خاکستریِ روشن)
    color_part = 1.0
    de = shine = None
    if color:
        de = float(color.get("delta_e") or 0.0)
        shine = color.get("shine")
        color_part = _clamp01(1.0 - max(0.0, de - 6.0) / 30.0)
        if shine is not None:
            color_part = min(color_part, _clamp01(1.0 - max(0.0, float(shine) - 10.0) / 30.0))
        if de > COLOR_WARN_DE:
            issues.append({"code": "color_mismatch", "level": "bad" if de > COLOR_BAD_DE else "warn",
                           "text": "رنگِ مدل با عکس فرق دارد: محصول در عکس %s است ولی مدل %s دیده می‌شود (اختلافِ رنگ %d)." % (
                               _tone_fa(color["photo_lab"]), _tone_fa(color["model_lab"]), round(de))})
            actions.append({"action": "retry_same", "text": "متریالِ درست (مثلاً «پلاستیک») را انتخاب کنید و دوباره بسازید؛ اگر باز هم رنگ فرق داشت، عکسی با نورِ یکنواخت‌تر بگذارید."})
        elif shine is not None and float(shine) > SHINE_WARN:
            issues.append({"code": "shiny_render", "level": "warn",
                           "text": "مدل براق‌تر و روشن‌تر از عکس دیده می‌شود (بازتاب‌های فلزی‌مانند روی محصولی که در عکس %s است)." % _tone_fa(color["photo_lab"])})
            actions.append({"action": "retry_same", "text": "اگر محصول مات است، جنس را «پلاستیک» یا «لاستیک» بگذارید و دوباره بسازید؛ پیش از انتشار پوستر را با عکس مقایسه کنید."})
    # ── اندازه
    sc = build.get("scale") or {}
    scale_part, worst = 1.0, 0.0
    if not dims_given:
        scale_part = 0.55
        issues.append({"code": "scale_estimated", "level": "info", "text": "اندازهٔ واقعیِ محصول داده نشد؛ اندازهٔ مدل برآوردی است (بلندترین ضلع ≈ ۲۰ سانتی‌متر). برای نمایشِ درستِ AR اندازه را وارد کنید."})
        actions.append({"action": "give_dims", "text": "اندازهٔ واقعی (پهنا، بلندا، ژرفا) را وارد کنید تا مدل در AR درست‌اندازه دیده شود."})
    else:
        worst = max([x["deviation"] for x in (sc.get("deviation") or {}).values()] or [0.0])
        if worst > 0.15:
            scale_part = _clamp01(1.0 - worst)
            issues.append({"code": "proportions", "level": "warn", "text": "نسبتِ ابعادِ مدل با اندازه‌های واردشده تا %d٪ فرق دارد (مدل یکنواخت مقیاس شد)." % round(worst * 100)})

    # ── خروجی‌ها (ورودِ دوباره در Blender)
    export_ok = 1.0
    if validation and validation.get("files"):
        bad = {n: r for n, r in validation["files"].items() if not r.get("ok")}
        export_ok = 1.0 - len(bad) / max(1, len(validation["files"]))
        for n, r in bad.items():
            issues.append({"code": "export_" + n.split(".")[0], "level": "warn", "text": "خروجیِ «%s» پس از ورودِ دوباره مشکل دارد (%s)." % (n, "، ".join(r.get("problems") or ["نامعلوم"]))})

    # ── عکس‌ها
    ph = prep_rows[primary] if prep_rows else {"score": 0.0, "problems": []}
    for code in ph.get("problems", []):
        lvl, txt = PHOTO_ISSUES.get(code, ("info", code))
        issues.append({"code": "photo_" + code, "level": lvl, "text": txt})
    source = ph.get("source") or {}
    if source.get("level") == "warn" and source.get("text"):
        issues.append({"code": "source_" + source["code"], "level": "warn", "text": source["text"]})
    photo_part = _clamp01(float(ph.get("score", 0.0)))
    for o in sil.get("others", []):
        if o["iou"] < 0.6:
            issues.append({"code": "extra_photo_mismatch", "level": "warn", "text": "عکسِ %d با مدل نمی‌خواند (هم‌پوشانی %d٪) و در بافت به کار نرفت." % (o["index"] + 1, round(o["iou"] * 100))})
    if len(prep_rows) == 1:
        actions.append({"action": "add_photos", "text": "عکسِ دیگری از زاویهٔ متفاوت (پشت یا کنار) اضافه کنید تا بافتِ پشتِ محصول هم از عکس بیاید."})

    # وزنِ رنگ (۰٫۱) از بافت (۰٫۲۵ ⇐ ۰٫۲) و عکس (۰٫۱۵ ⇐ ۰٫۱) برداشته شد؛ بی‌سنجهٔ رنگ (color=None) همان فرمولِ قبلی است.
    if color:
        score = 100.0 * (0.35 * shape + 0.15 * wt + 0.20 * tex + 0.05 * export_ok + 0.05 * scale_part + 0.10 * photo_part + 0.10 * color_part)
    else:
        score = 100.0 * (0.35 * shape + 0.15 * wt + 0.25 * tex + 0.05 * export_ok + 0.05 * scale_part + 0.15 * photo_part)
    score = round(score, 1)
    verdict = "excellent" if score >= 80 else "good" if score >= 65 else "fair" if score >= 45 else "poor"
    verdict, score, capped = cap_verdict(verdict, score, iou, miss, de, float(shine) if shine is not None else None)
    want = sorted(float(x["wanted_cm"]) for x in (sc.get("deviation") or {}).values() if x.get("wanted_cm"))
    hard, hard_rows = solid_verdict(solid, iou, worst, (want[0] / want[-1] < 0.15) if len(want) == 3 else None, source.get("code", ""))
    issues = hard_rows + issues
    if hard and _RANK[verdict] > _RANK[hard]:
        verdict, score = hard, round(min(score, _TOP[hard]), 1)
    if hard:
        capped = capped + [r["code"] for r in hard_rows]
    if quality == "draft":
        issues.insert(0, {"code": "draft_quality", "level": "info",
                          "text": "این ساختِ پیش‌نویس است و فقط برای دیدنِ شکلِ کلی است؛ برای گذاشتن در سایت با کیفیتِ «استاندارد» یا «بالا» دوباره بسازید."})
    if verdict == "excellent":
        soft = [r["code"] for r in issues if r["level"] in ("warn", "bad")] + (["draft"] if quality == "draft" else [])
        if soft:
            verdict, score, capped = "good", round(min(score, _TOP["good"]), 1), capped + soft
    if verdict in ("fair", "poor", "failed") or iou < CAP_FAIR_IOU:
        alt = "hunyuan" if engine == "triposr" else "triposr"
        actions.insert(0, {"action": "retry_alt", "text": "دوباره با مدلِ جایگزین (%s) بسازید." % ("Hunyuan3D-2" if alt == "hunyuan" else "TripoSR")})
    if verdict in ("poor", "failed") or any(p in ph.get("problems", []) for p in ("low_res", "blurry", "truncated", "tiny_subject")):
        actions.append({"action": "new_photo", "text": "یک عکسِ شارپ‌تر و کامل‌تر (محصول وسطِ کادر، پس‌زمینهٔ ساده) بگذارید."})
    metrics = {"silhouette_iou": iou, "watertight": bool(topo.get("boundary", 0) == 0 and topo.get("nonmanifold", 0) == 0),
               "boundary_edges": topo.get("boundary", 0), "nonmanifold_edges": topo.get("nonmanifold", 0),
               "uv_coverage": cover, "texture_miss_ratio": miss, "texture_std": std, "tris": {k: v.get("tris") for k, v in lods.items()},
               "scale_estimated": bool(not dims_given), "photo_score": round(photo_part, 3), "extra_photos": sil.get("others", []),
               "parts": topo.get("parts"), "size_cm": sc.get("size_cm"), "exports_ok": round(export_ok, 3), "verdict_capped_by": capped}
    if solid:
        metrics["solid"] = solid
    if source:
        metrics["source_check"] = {k: source.get(k) for k in ("level", "code")}
    if orient:
        metrics["orientation_iou"] = orient.get("iou")
    if color:
        metrics["color"] = color
    return {"metrics": metrics, "score": score, "verdict": verdict, "verdict_fa": DRAFT_FA if quality == "draft" and verdict in ("good", "fair") else VERDICT_FA[verdict], "issues": issues, "actions": actions}
