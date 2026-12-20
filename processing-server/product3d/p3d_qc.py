# -*- coding: utf-8 -*-
"""کنترلِ کیفیتِ مدلِ سه‌بعدیِ ساخته‌شده از عکس: سنجه‌ها، امتیازِ ۰..۱۰۰، «حکمِ فارسی» و پیشنهادهای بهبود.

ورودی: نتیجهٔ مرحلهٔ build (آمارِ مش و بافت)، مشِ نهایی (qc_mesh.npz)، ماسکِ عکس‌ها، کیفیتِ عکس‌ها (p3d_prep)، فهرستِ فایل‌ها.
خروجی: dict با
  metrics   سنجه‌های عددی (سیلوئت IoU، آب‌بندی، پوششِ بافت، سهمِ سوراخ‌های بافت، اندازه‌ها ...)
  score     عددِ ۰..۱۰۰       verdict  یکی از excellent/good/fair/poor      verdict_fa  حکمِ فارسی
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
}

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


#: سقفِ حکم (آموخته از آزمونِ واقعیِ ۱۴۰۵/۰۹/۲۸ روی عکس‌های ABAone و چغر): مدلی که سیلوئتش از روبه‌رو کمتر از این با عکس
#: می‌خواند هرچقدر هم بقیهٔ سنجه‌ها خوب باشد «خوب/عالی» نمی‌گیرد (زانوییِ ABAone: هم‌پوشانیِ ۶۹٪ ولی امتیازِ ۷۸ و تکه‌های شکسته).
CAP_POOR_IOU = 0.62
CAP_FAIR_IOU = 0.75
#: سهمِ بافتِ پخته‌نشده (لکهٔ سیاه) که بیش از آن حکم حداکثر «قابل‌قبول» است (شیر توپیِ ABAone: ۲۱٪ ولی «خوب»).
CAP_FAIR_MISS = 0.15
_RANK = {"poor": 0, "fair": 1, "good": 2, "excellent": 3}
_TOP = {"poor": 44.9, "fair": 64.9}


def cap_verdict(verdict, score, iou, miss):
    """حکم را با سقف‌های سخت محدود می‌کند تا عددِ میانگین عیبِ آشکار را نپوشاند.

    ورودی: verdict (حکمِ حاصل از امتیاز)، score (۰..۱۰۰)، iou (هم‌پوشانیِ سیلوئتِ روبه‌رو)، miss (سهمِ بافتِ پخته‌نشده).
    خروجی: (verdict، score، capped) — score در صورتِ سقف‌خوردن به بالاترین عددِ همان حکم بریده می‌شود تا عدد و حکم با هم بخوانند؛
    capped فهرستِ دلیل‌ها («silhouette»، «texture_holes») یا فهرستِ خالی. بی اثرِ جانبی.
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
    if _RANK[verdict] <= _RANK[cap]:
        return verdict, score, []
    return cap, round(min(score, _TOP[cap]), 1), why


def _clamp01(x):
    """x را به بازهٔ [0,1] می‌برد. ورودی: عدد. خروجی: عدد."""
    return float(max(0.0, min(1.0, x)))


def build_qc(build, sil, prep_rows, primary, engine, files, dims_given, orient=None, validation=None):
    """حکمِ نهاییِ کیفیت. ورودی‌ها: build (نتیجهٔ مرحلهٔ Blender)، sil (silhouette_checks)، prep_rows (p3d_prep.prepare)، primary (ایندکسِ عکسِ اصلی)،
    engine (triposr|hunyuan)، files (نام‌ها ← dict)، dims_given (آیا اندازهٔ واقعی داده شد)، orient (نتیجهٔ جهت‌یابی)،
    validation (نتیجهٔ مرحلهٔ validate: ورودِ دوبارهٔ خروجی‌ها در Blender).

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

    # ── اندازه
    sc = build.get("scale") or {}
    scale_part = 1.0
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
    photo_part = _clamp01(float(ph.get("score", 0.0)))
    for o in sil.get("others", []):
        if o["iou"] < 0.6:
            issues.append({"code": "extra_photo_mismatch", "level": "warn", "text": "عکسِ %d با مدل نمی‌خواند (هم‌پوشانی %d٪) و در بافت به کار نرفت." % (o["index"] + 1, round(o["iou"] * 100))})
    if len(prep_rows) == 1:
        actions.append({"action": "add_photos", "text": "عکسِ دیگری از زاویهٔ متفاوت (پشت یا کنار) اضافه کنید تا بافتِ پشتِ محصول هم از عکس بیاید."})

    score = 100.0 * (0.35 * shape + 0.15 * wt + 0.25 * tex + 0.05 * export_ok + 0.05 * scale_part + 0.15 * photo_part)
    score = round(score, 1)
    verdict = "excellent" if score >= 80 else "good" if score >= 65 else "fair" if score >= 45 else "poor"
    verdict, score, capped = cap_verdict(verdict, score, iou, miss)
    if verdict in ("fair", "poor") or iou < CAP_FAIR_IOU:
        alt = "hunyuan" if engine == "triposr" else "triposr"
        actions.insert(0, {"action": "retry_alt", "text": "دوباره با مدلِ جایگزین (%s) بسازید." % ("Hunyuan3D-2" if alt == "hunyuan" else "TripoSR")})
    if verdict == "poor" or any(p in ph.get("problems", []) for p in ("low_res", "blurry", "truncated", "tiny_subject")):
        actions.append({"action": "new_photo", "text": "یک عکسِ شارپ‌تر و کامل‌تر (محصول وسطِ کادر، پس‌زمینهٔ ساده) بگذارید."})
    metrics = {"silhouette_iou": iou, "watertight": bool(topo.get("boundary", 0) == 0 and topo.get("nonmanifold", 0) == 0),
               "boundary_edges": topo.get("boundary", 0), "nonmanifold_edges": topo.get("nonmanifold", 0),
               "uv_coverage": cover, "texture_miss_ratio": miss, "texture_std": std, "tris": {k: v.get("tris") for k, v in lods.items()},
               "scale_estimated": bool(not dims_given), "photo_score": round(photo_part, 3), "extra_photos": sil.get("others", []),
               "parts": topo.get("parts"), "size_cm": sc.get("size_cm"), "exports_ok": round(export_ok, 3), "verdict_capped_by": capped}
    if orient:
        metrics["orientation_iou"] = orient.get("iou")
    return {"metrics": metrics, "score": score, "verdict": verdict, "verdict_fa": VERDICT_FA[verdict], "issues": issues, "actions": actions}
