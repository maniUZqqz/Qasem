"""بررسیِ «انسان‌نما بودنِ» شکلِ یک مش پیش از اسکلت‌گذاریِ خودکار (پایتونِ خالص + numpy، بدونِ Blender).

چرا؟ اسکلت‌گذاریِ خودکار (blender_ops.autorig) اسکلتِ NM-H22 را از روی جعبهٔ مرزی می‌چیند و هر مشی را — حتی مکعب — «اسکلت‌دار»
می‌کند؛ سپس نگاشتِ استخوان‌ها طبیعتاً «humanoid_ok» می‌دهد. این ماژول پیش از آن، از روی توزیعِ رأس‌ها چند نشانهٔ سادهٔ بدنِ ایستاده را
می‌سنجد و اگر شکل انسان‌نما نباشد اسکلت‌گذاری انجام نمی‌شود و به کاربر گفته می‌شود.

نشانه‌ها (همه نسبت به قد H؛ محورِ بالا = Z مثلِ Blender):
  * تعدادِ مثلث ≥ MIN_TRIS (مکعب ۱۲ مثلث دارد).
  * ایستاده: H ≥ ۰٫۷ × پهنای افقیِ بزرگ‌تر.
  * تخت نیست در افق: نسبتِ عمق به پهنا ≤ MAX_DEPTH_RATIO (مکعب/استوانه/بطری ≈ ۱).
  * سر باریک‌تر از تنه/بازوهاست: پهنای ۱۰٪ بالایی ≤ HEAD_RATIO × پهنای برشِ شانه/بازو (۵۵ تا ۸۰٪ قد).
این‌ها برای ژستِ T و A و دست‌های پایین برقرارند و برای جعبه، استوانه، بطری و مکعبِ کشیده نه. بررسی محافظه‌کارانه نیست: هدف فقط رد کردنِ
شیءهای آشکارا غیرانسانی است، نه تشخیصِ دقیقِ بدن.

نمادهای اصلی: humanoid_shape، MIN_TRIS، MAX_DEPTH_RATIO، HEAD_RATIO.
"""
from __future__ import annotations

import numpy as np

MIN_TRIS = 200
MAX_DEPTH_RATIO = 0.8
HEAD_RATIO = 0.75
MIN_VERTS = 60


def _extent(a):
    """گسترهٔ یک آرایهٔ یک‌بعدی (۰ اگر خالی)."""
    return float(a.max() - a.min()) if a.size else 0.0


def humanoid_shape(verts, triangles: int) -> dict:
    """آیا شکلِ رأس‌ها شبیهِ یک انسانِ ایستاده است؟

    ورودی: verts آرایهٔ (N، ۳) مختصاتِ جهانی (Z بالا)، triangles تعدادِ مثلث‌ها.
    خروجی: {ok: bool، reasons: [دلیل‌های فارسیِ رد]، metrics: {…}} — بی‌اثرِ جانبی، هرگز خطا نمی‌دهد (ورودیِ خراب ⇒ ok=False).
    """
    reasons: list[str] = []
    try:
        v = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
    except (ValueError, TypeError):
        return {"ok": False, "reasons": ["رأس‌های مدل خوانده نشد."], "metrics": {}}
    v = v[np.all(np.isfinite(v), axis=1)]
    m: dict = {"triangles": int(triangles), "vertices": int(len(v))}
    if int(triangles) < MIN_TRIS or len(v) < MIN_VERTS:
        reasons.append("مدل خیلی ساده است (%d مثلث)؛ یک بدنِ انسان‌نما دست‌کم %d مثلث دارد." % (int(triangles), MIN_TRIS))
        return {"ok": False, "reasons": reasons, "metrics": m}
    lo, hi = v.min(axis=0), v.max(axis=0)
    ext = hi - lo
    H = float(ext[2])
    wide_axis = 0 if ext[0] >= ext[1] else 1
    W, D = float(ext[wide_axis]), float(ext[1 - wide_axis])
    if H <= 1e-6 or W <= 1e-6:
        return {"ok": False, "reasons": ["اندازهٔ مدل نامعتبر است."], "metrics": m}
    z = (v[:, 2] - lo[2]) / H
    top = v[z >= 0.9][:, wide_axis]
    mid = v[(z >= 0.55) & (z <= 0.8)][:, wide_axis]
    head_w, mid_w = _extent(top), _extent(mid)
    m.update({"height": round(H, 4), "width": round(W, 4), "depth": round(D, 4), "upright": round(H / W, 3), "depth_ratio": round(D / W, 3),
              "head_ratio": round(head_w / mid_w, 3) if mid_w > 1e-9 else None})
    if H < 0.7 * W:
        reasons.append("مدل ایستاده نیست (قد از پهنا خیلی کمتر است).")
    if D / W > MAX_DEPTH_RATIO:
        reasons.append("مقطعِ افقیِ مدل تقریباً گرد/مربع است (مثلِ جعبه یا بطری)، نه مثلِ بدن.")
    if mid_w <= 1e-9 or head_w / mid_w > HEAD_RATIO:
        reasons.append("بالای مدل باریک‌تر از شانه‌ها نیست (سرِ جدا دیده نشد).")
    return {"ok": not reasons, "reasons": reasons, "metrics": m}
