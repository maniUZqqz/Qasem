"""مقایسهٔ هندسیِ خروجی با مدلِ منبع: رأس‌های پوست‌دار (skinned) پس از بازخوانیِ فایل باید همان‌جا باشند که در مدلِ منبع‌اند.

چرا: پیش‌تر اعتبارسنج فقط نامِ استخوان، تعدادِ مثلث و «قد» را می‌دید و خروجیِ رُبلاکسی که مش و اسکلتش در دو فضای جدا بودند
(خوابیده و هنگامِ پخش ×۱۰۰ بزرگ‌تر) «درست» اعلام می‌شد. این‌جا خودِ مختصاتِ رأس‌ها در ژستِ استراحت و در چند فریمِ حرکت سنجیده می‌شود.

ترتیبِ رأس‌ها در قالب‌ها فرق دارد (glTF رأس‌ها را سرِ درزها دو تا می‌کند)، پس اول در ژستِ استراحت هر رأسِ منبع به رأس‌های هم‌جای خروجی جفت
می‌شود و همان جفت‌ها در فریم‌های حرکت مقایسه می‌شوند. فقط numpy؛ بی Blender هم آزموده می‌شود.

نمادهای اصلی: TOL، TOL_R15_SOURCE، compare، fail_text.
"""
from __future__ import annotations

import numpy as np

#: حدِ خطا بر حسبِ درصدِ قدِ مدل — بازخوانیِ همان اسکلت باید عملاً بی‌خطا باشد
TOL = {"rest_max": 1.0, "pose_p95": 1.0, "pose_max": 3.0}
#: حدِ خطای R15 در برابرِ مدلِ منبع هنگامِ حرکت: R15 ترقوه/گردن/پنجه و سه مهرهٔ جدا ندارد (کلِ بالاتنه از کمر خم می‌شود) و رانها را در فاصلهٔ
#: خودِ مدل نگه می‌دارد؛ پس چند درصد اختلاف ذاتی است. ژستِ استراحت باز هم باید دقیق باشد. مقدارها از ۶ مدلِ کتابخانه × چند حرکتِ واقعی.
TOL_R15_SOURCE = {"rest_max": 1.0, "pose_p95": 25.0, "pose_max": 30.0}


def _pick(n, k):
    """حداکثر k نمایهٔ یکنواخت از ۰…n−۱. خروجی: آرایهٔ int."""
    return np.unique(np.linspace(0, n - 1, min(n, k)).astype(np.int64))


def _nearest(a, b, chunk=64):
    """فاصلهٔ هر نقطهٔ a تا نزدیک‌ترین نقطهٔ b (تکه‌تکه تا حافظه کم بماند). خروجی: آرایهٔ (len(a),)."""
    out = np.empty(len(a))
    b = b.astype(np.float32)
    for s in range(0, len(a), chunk):
        d = a[s:s + chunk, None, :].astype(np.float32) - b[None]
        out[s:s + chunk] = np.sqrt((d * d).sum(-1).min(1))
    return out


def compare(ref, got, tol=None, samples=1200, max_pairs=24):
    """رأس‌های خروجی را با منبع می‌سنجد.

    ورودی: ref و got = {"rest": (N،۳)، "poses": [(N،۳) …]} در یک فضا و یک مقیاس (ترتیب و تعدادِ رأسِ دو طرف می‌تواند فرق کند)؛
    ref["skip"] (اختیاری، بولی N) رأس‌هایی که فقط در ژستِ استراحت سنجیده می‌شوند. tol حدِ خطا (درصدِ قد؛ پیش‌فرض TOL). خروجی: dict(ok، rest_max_pct، pose_p95_pct، pose_max_pct، size_ref، size_got، reasons). بی اثرِ جانبی.
    """
    tol = dict(TOL, **(tol or {}))
    R, G = np.asarray(ref["rest"], dtype=np.float64), np.asarray(got["rest"], dtype=np.float64)
    out = {"ok": False, "reasons": [], "tolerance": tol}
    if not len(R) or not len(G):
        out["reasons"].append("empty")
        return out
    size = R.max(0) - R.min(0)
    H = max(float(size[2]), 1e-9)
    out["size_ref"] = [round(float(x), 3) for x in size]
    out["size_got"] = [round(float(x), 3) for x in G.max(0) - G.min(0)]
    if not (np.isfinite(R).all() and np.isfinite(G).all()):
        out["reasons"].append("not_finite")
        return out
    ri, gi = _pick(len(R), samples), _pick(len(G), samples)
    out["rest_max_pct"] = round(100.0 * float(max(_nearest(R[ri], G).max(), _nearest(G[gi], R).max())) / H, 3)
    if out["rest_max_pct"] > tol["rest_max"]:
        out["reasons"].append("rest")
    if len(ref["poses"]) != len(got["poses"]):
        out["reasons"].append("missing_motion")
    # جفت‌کردن در ژستِ استراحت؛ رأس‌های هم‌جا (درزِ UV یا دو لایهٔ لباس) همه نامزدند و بهترینشان حساب می‌شود
    pairs = []
    G32 = G.astype(np.float32)
    skip = ref.get("skip")
    pi = [i for i in ri if skip is None or not skip[i]]
    for i in pi:
        d = np.sqrt(((G32 - R[i].astype(np.float32)) ** 2).sum(1))
        c = np.nonzero(d <= d.min() + 1e-3 * H)[0]
        pairs.append(c[np.argsort(d[c], kind="stable")][:max_pairs])
    errs = []
    for a, b in zip(ref["poses"], got["poses"]):
        a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
        if len(a) != len(R) or len(b) != len(G):
            out["reasons"].append("vertex_count")
            return out
        errs.append([float(np.linalg.norm(b[c] - a[i], axis=1).min()) for i, c in zip(pi, pairs)])
    if errs and pi:
        e = 100.0 * np.asarray(errs) / H
        if not np.isfinite(e).all():
            out["reasons"].append("not_finite")
            return out
        out["pose_p95_pct"] = round(float(np.percentile(e, 95, axis=1).max()), 3)      # بدترین فریم، نه میانگینِ فریم‌ها
        out["pose_max_pct"] = round(float(e.max()), 3)
        out["frames_checked"] = len(errs)
        if out["pose_p95_pct"] > tol["pose_p95"] or out["pose_max_pct"] > tol["pose_max"]:
            out["reasons"].append("pose")
    out["ok"] = not out["reasons"]
    return out


def fail_text(name, geo):
    """متنِ فارسیِ خطای هندسه برای کاربر. ورودی: نامِ فایل، خروجیِ compare. خروجی: str."""
    why = {"rest": "شکل/اندازه/جهتِ مدل در ژستِ استراحت با مدلِ منبع نمی‌خواند", "pose": "هنگامِ پخشِ حرکت، پوست از مدلِ منبع دور می‌شود",
           "missing_motion": "همهٔ حرکت‌ها در فایل پیدا نشد", "empty": "فایل مش ندارد", "not_finite": "مختصاتِ نامعتبر دارد", "vertex_count": "تعدادِ رأس‌ها ثابت نیست"}
    parts = [why.get(r, r) for r in geo.get("reasons", [])] or ["بازخوانی ناموفق بود"]
    return "خروجیِ «%s» خراب بود و تحویل داده نشد: %s." % (name, "؛ ".join(parts))
