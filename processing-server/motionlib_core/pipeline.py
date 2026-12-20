"""زنجیرهٔ استانداردِ تمیزکردنِ حرکت — یک جا برای کتابخانهٔ داخلی، بارگذاریِ کاربر و حرکت‌ساز.

ورودی: چرخش‌ها و ریشه روی NM-H22 با هر نرخِ فریم. مراحل: نمونه‌برداری به ۳۰fps ⇒ هموارسازی ⇒ جهتِ شروع (+Z) ⇒ زمین ⇒
رفعِ لغزشِ پا (IK) ⇒ (اختیاری) حلقه‌کردن ⇒ آمار.

نمادهای اصلی: finish، import_source، MAX_SECONDS، FPS.
"""
from __future__ import annotations

import numpy as np

from . import clean

FPS = 30.0
MAX_SECONDS = 60.0


class ClipRejected(ValueError):
    """کلیپ پس از پردازش بی‌معنی است (قدِ غیرعادی، NaN، بسیار کوتاه). پیامِ فارسی."""


def finish(rot, root, fps_in, max_sec=20.0, try_loop=False, min_loop=0.8, lock=True, smooth_sigma=0.8, loop_threshold=0.05):
    """زنجیرهٔ پاک‌سازی را اجرا می‌کند.

    ورودی: rot (f,22,4)، root (f,3)، fps_in؛ max_sec سقفِ مدت؛ try_loop جست‌وجوی نقطهٔ حلقه؛ lock رفعِ لغزشِ پا.
    خروجی: (rot، root، stats dict، loopable). خطا: ClipRejected.
    """
    if not np.isfinite(rot).all() or not np.isfinite(root).all():
        raise ClipRejected("دادهٔ حرکت نامعتبر است (NaN).")
    if rot.shape[0] < 4:
        raise ClipRejected("حرکت بسیار کوتاه است.")
    rot, root = clean.resample(rot, root, fps_in, FPS)
    if smooth_sigma > 0:
        rot, root = clean.smooth(rot, root, smooth_sigma)
    rot, root = clean.normalize_heading(rot, root)
    rot, root, _ = clean.ground_fit(rot, root)
    rep = {"slide_before_cm": 0.0, "slide_after_cm": 0.0}
    if lock:
        rot, rep = clean.lock_feet(rot, root, FPS)
        rot, root, _ = clean.ground_fit(rot, root)
    n = int(min(max_sec, MAX_SECONDS) * FPS)
    if rot.shape[0] > n:
        rot, root = clean.trim(rot, root, 0, n - 1)
    loop, drift, score = False, None, None
    if try_loop:
        res = clean.find_loop(rot, root, FPS, min_seconds=min_loop)
        if res and res[2] < loop_threshold:
            s, e, score = res
            rot, root, drift = clean.make_loop(rot, root, s, e, blend=6)
            loop = True
    st = clean.clip_stats(rot, root, FPS, loopable=loop, drift=drift)
    st["foot_slide_cm"] = rep["slide_after_cm"]
    st["foot_slide_before_cm"] = rep["slide_before_cm"]
    if score is not None:
        st["loop_score"] = round(float(score), 4)
    if st["height"] < 0.6 or st["height"] > 2.3:        # نشسته/خمیده تا ≈۰٫۹ متر هم طبیعی است
        raise ClipRejected("قدِ شخصیت پس از بازهدف‌گیری غیرعادی است (%.2f متر)." % st["height"])
    return rot, root, st, loop
