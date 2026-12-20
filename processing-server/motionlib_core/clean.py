"""پاک‌سازیِ حرکت روی NM-H22: نمونه‌برداریِ مجدد، فیلترِ لرزش، برش، جهتِ شروع، زمین، پایِ لغزنده (IK)، حلقه‌کردن و آمار.

همهٔ توابع آرایه‌های (rot: فریم×۲۲×۴، root: فریم×۳) می‌گیرند و آرایهٔ تازه برمی‌گردانند (ورودی را تغییر نمی‌دهند).

نمادهای اصلی: resample، smooth، trim، mirror، normalize_heading، ground_fit، foot_contacts، lock_feet، find_loop،
make_loop، remove_drift، clip_stats، speed_change.
"""
from __future__ import annotations

import numpy as np

from . import quat as Q
from . import skeleton as S

TOE_HEIGHT = float(S.REST_POS[S.INDEX["leftToes"]][1])


def resample(rot, root, fps_in, fps_out, antialias=True):
    """نمونه‌برداریِ مجدد با slerp (مثلاً ۱۲۰ ⇒ ۳۰ فریم/ثانیه). هنگامِ کاهشِ نرخ ابتدا کمی هموار می‌شود تا لرزش جمع نشود.

    ورودی: rot (f,22,4)، root (f,3)، fps_in، fps_out. خروجی: (rot، root) با نرخِ fps_out و همان مدت.
    """
    rot = np.asarray(rot, dtype=np.float64)
    root = np.asarray(root, dtype=np.float64)
    f = rot.shape[0]
    if abs(fps_in - fps_out) < 1e-6:
        return rot.copy(), root.copy()
    if antialias and fps_out < fps_in:
        rot, root = smooth(rot, root, 0.45 * fps_in / fps_out)
    dur = (f - 1) / fps_in
    n = int(round(dur * fps_out)) + 1
    u = np.arange(n) * (fps_in / fps_out)
    u = np.clip(u, 0, f - 1)
    i0 = np.floor(u).astype(int)
    i1 = np.minimum(i0 + 1, f - 1)
    a = (u - i0)
    r = Q.slerp(rot[i0], rot[i1], a[:, None])
    p = root[i0] * (1 - a)[:, None] + root[i1] * a[:, None]
    return r, p


def _gauss_kernel(sigma):
    """هستهٔ گاوسی با شعاعِ ۳σ (نرمال‌شده)."""
    r = max(1, int(np.ceil(3 * sigma)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    return k / k.sum(), r


def smooth(rot, root, sigma):
    """فیلترِ گاوسیِ بدونِ تأخیر (zero-phase) روی چرخش‌ها (روی مؤلفه‌های هم‌نیم‌کرهٔ چهارگان + یکه‌سازی) و جابه‌جاییِ ریشه.

    ورودی: sigma بر حسبِ فریم (≤ 0.05 یعنی بدونِ تغییر). لبه‌ها بازتابی‌اند. خروجی: (rot، root).
    """
    rot = Q.hemisphere(np.asarray(rot, dtype=np.float64))
    root = np.asarray(root, dtype=np.float64)
    if sigma <= 0.05 or rot.shape[0] < 3:
        return rot.copy(), root.copy()
    k, r = _gauss_kernel(sigma)
    f = rot.shape[0]
    r = min(r, f - 1)
    k, _ = _gauss_kernel(sigma)
    k = k[len(k) // 2 - r: len(k) // 2 + r + 1]
    k = k / k.sum()

    def conv(a):
        """کانولوشنِ محورِ زمان با لبهٔ بازتابی."""
        pad = np.concatenate([a[1:r + 1][::-1], a, a[-r - 1:-1][::-1]], axis=0)
        out = np.zeros_like(a)
        for i, w in enumerate(k):
            out += w * pad[i:i + f]
        return out

    return Q.normalize(conv(rot)), conv(root)


def trim(rot, root, start, end):
    """برشِ فریمِ [start, end] (شاملِ هر دو) و جابه‌جاییِ ریشه به‌طوری‌که افقی از مبدأ شروع شود."""
    r = np.asarray(rot)[start:end + 1].copy()
    p = np.asarray(root)[start:end + 1].copy()
    p[:, [0, 2]] -= p[0, [0, 2]]
    return r, p


def mirror(rot, root):
    """قرینهٔ چپ↔راستِ کلیپ (شمایلِ «دستِ چپ» ⇒ «دستِ راست»)."""
    return S.mirror_arrays(rot, root)


def speed_change(rot, root, fps, speed):
    """تغییرِ سرعتِ پخش (speed>1 تندتر). خروجی: (rot، root، fps) — نرخِ فریم همان می‌ماند و نمونه‌ها بازچینی می‌شوند."""
    f = rot.shape[0]
    n = max(2, int(round((f - 1) / speed)) + 1)
    u = np.clip(np.arange(n) * speed, 0, f - 1)
    i0 = np.floor(u).astype(int)
    i1 = np.minimum(i0 + 1, f - 1)
    a = u - i0
    return Q.slerp(rot[i0], rot[i1], a[:, None]), root[i0] * (1 - a)[:, None] + root[i1] * a[:, None], fps


def normalize_heading(rot, root):
    """جهتِ شروع را رو به +Z می‌کند و ریشه را از مبدأ (افقی) شروع می‌کند.

    جهتِ لگن در فریمِ اول از بردارِ «جلو»ی لگن روی صفحهٔ افقی به‌دست می‌آید. خروجی: (rot، root).
    """
    rot = np.array(rot, dtype=np.float64)
    root = np.array(root, dtype=np.float64)
    fwd = Q.rotate(rot[0, 0], np.array([0.0, 0.0, 1.0]))
    yaw = np.arctan2(fwd[0], fwd[2])
    qy = Q.from_axis_angle(np.array([0.0, 1.0, 0.0]), -yaw)
    rot[:, 0] = Q.mul(qy, rot[:, 0])
    root[:, [0, 2]] -= root[0, [0, 2]]
    root = Q.rotate(qy, root)
    return rot, root


def _foot_data(rot, root):
    """جای قوزک و پنجهٔ هر دو پا. خروجی: (gpos (f,22,3)، grot (f,22,4))."""
    grot, gpos = S.fk(rot, root)
    return gpos, grot


def ground_fit(rot, root, percentile=2.0):
    """کلیپ را طوری بالا/پایین می‌برد که پایین‌ترینِ پا (صدکِ کم) روی زمین (y=۰) باشد. خروجی: (rot، root، offset)."""
    gpos, _ = _foot_data(rot, root)
    h = []
    for side in ("left", "right"):
        a = gpos[:, S.INDEX[side + "Foot"], 1] - S.ANKLE_HEIGHT
        t = gpos[:, S.INDEX[side + "Toes"], 1] - TOE_HEIGHT
        h.append(np.minimum(a, t))
    low = np.percentile(np.minimum(h[0], h[1]), percentile)
    p = np.array(root, dtype=np.float64)
    p[:, 1] -= low
    return np.array(rot, dtype=np.float64), p, float(low)


def foot_contacts(rot, root, fps, height=0.055, speed=0.55, min_len=3):
    """تماسِ پاها با زمین: دو آرایهٔ بولی (چپ، راست) به درازای فریم.

    پا در تماس است وقتی کم‌ارتفاع‌ترین نقطه‌اش (قوزک/پنجه) کمتر از height بالای زمین و سرعتِ افقیِ قوزک کمتر از speed (m/s) باشد؛
    تکه‌های کوتاه‌تر از min_len فریم حذف و شکاف‌های یک‌فریمی پر می‌شود.
    """
    gpos, _ = _foot_data(rot, root)
    out = []
    for side in ("left", "right"):
        ank = gpos[:, S.INDEX[side + "Foot"]]
        toe = gpos[:, S.INDEX[side + "Toes"]]
        low = np.minimum(ank[:, 1] - S.ANKLE_HEIGHT, toe[:, 1] - TOE_HEIGHT)
        vel = np.zeros(len(ank))
        if len(ank) > 1:
            d = np.diff(ank[:, [0, 2]], axis=0) * fps
            vel[1:] = np.linalg.norm(d, axis=1)
            vel[0] = vel[1]
            vel = np.convolve(vel, np.ones(3) / 3, mode="same")
        c = (low < height) & (vel < speed)
        out.append(_clean_bool(c, min_len))
    return out[0], out[1]


def _clean_bool(c, min_len):
    """شکاف‌های یک‌فریمی را پر و تکه‌های True کوتاه‌تر از min_len را حذف می‌کند."""
    c = c.copy()
    for i in range(1, len(c) - 1):
        if not c[i] and c[i - 1] and c[i + 1]:
            c[i] = True
    i = 0
    while i < len(c):
        if c[i]:
            j = i
            while j < len(c) and c[j]:
                j += 1
            if j - i < min_len:
                c[i:j] = False
            i = j
        else:
            i += 1
    return c


def _segments(c):
    """بولی ⇒ فهرستِ (شروع، پایانِ انحصاری) تکه‌های True."""
    out, i = [], 0
    while i < len(c):
        if c[i]:
            j = i
            while j < len(c) and c[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def _two_bone(p0, p1, p2, target, pole_hint):
    """IKِ تحلیلیِ دو استخوانی: مفصل‌های (p0،p1،p2) را طوری می‌چرخاند که p2 به target برسد. خروجی: (p1_new، p2_new)."""
    l1 = np.linalg.norm(p1 - p0)
    l2 = np.linalg.norm(p2 - p1)
    d = target - p0
    dist = np.linalg.norm(d)
    u = d / max(dist, 1e-9)
    dist = float(np.clip(dist, abs(l1 - l2) + 1e-4, l1 + l2 - 1e-4))
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = np.sqrt(max(l1 * l1 - a * a, 0.0))
    pole = pole_hint - np.dot(pole_hint, u) * u
    if np.linalg.norm(pole) < 1e-6:
        pole = np.array([0.0, 0.0, 1.0]) - u[2] * u
    pole = pole / max(np.linalg.norm(pole), 1e-9)
    p1n = p0 + a * u + h * pole
    return p1n, p0 + dist * u


def lock_feet(rot, root, fps, contacts=None, ramp=3):
    """لغزشِ پا را برطرف می‌کند: در بازهٔ تماس، قوزک روی نقطهٔ افقیِ ثابت می‌ماند (با IKِ دو استخوانیِ پا).

    ورودی: rot، root، fps؛ contacts=(چپ، راست) یا خودکار؛ ramp = تعدادِ فریمِ ورود/خروجِ نرم.
    خروجی: (rot_new، report) — report شاملِ لغزشِ میانگین پیش/پس بر حسبِ سانتی‌متر در هر فریمِ تماس.
    """
    rot = np.array(rot, dtype=np.float64)
    cl, cr = contacts if contacts is not None else foot_contacts(rot, root, fps)
    grot, gpos = S.fk(rot, root)
    before = _slide(gpos, (cl, cr), fps)
    for side, c in (("left", cl), ("right", cr)):
        iu, il, ifo = (S.INDEX[side + "UpperLeg"], S.INDEX[side + "LowerLeg"], S.INDEX[side + "Foot"])
        for a, b in _segments(c):
            mid = gpos[a:b, ifo]
            tx, tz = float(np.median(mid[:, 0])), float(np.median(mid[:, 2]))
            for i in range(a, b):
                w = min(1.0, (i - a + 1) / (ramp + 1), (b - i) / (ramp + 1))
                p0, p1, p2 = gpos[i, iu], gpos[i, il], gpos[i, ifo]
                target = np.array([p2[0] * (1 - w) + tx * w, p2[1], p2[2] * (1 - w) + tz * w])
                p1n, p2n = _two_bone(p0, p1, p2, target, p1 - p0)
                gu, gl, gf = grot[i, iu], grot[i, il], grot[i, ifo]
                s1 = Q.from_two_vectors(p1 - p0, p1n - p0)
                gu2 = Q.mul(s1, gu)
                d2_after = Q.rotate(s1, p2 - p1)
                s2 = Q.from_two_vectors(d2_after, p2n - p1n)
                gl2 = Q.mul(s2, Q.mul(s1, gl))
                par = grot[i, S.PARENT[iu]]
                rot[i, iu] = Q.mul(Q.conj(par), gu2)
                rot[i, il] = Q.mul(Q.conj(gu2), gl2)
                rot[i, ifo] = Q.mul(Q.conj(gl2), gf)
    rot = Q.normalize(rot)
    g2, p2_ = S.fk(rot, root)
    after = _slide(p2_, (cl, cr), fps)
    return rot, {"slide_before_cm": round(before * 100, 3), "slide_after_cm": round(after * 100, 3),
                 "contact_frames": int(cl.sum() + cr.sum())}


def _slide(gpos, contacts, fps):
    """میانگینِ جابه‌جاییِ افقیِ قوزک در فریم‌های تماس (متر بر فریم)، برای سنجشِ لغزش."""
    tot, cnt = 0.0, 0
    for side, c in zip(("left", "right"), contacts):
        ank = gpos[:, S.INDEX[side + "Foot"]][:, [0, 2]]
        d = np.linalg.norm(np.diff(ank, axis=0), axis=1)
        m = c[1:] & c[:-1]
        tot += float(d[m].sum())
        cnt += int(m.sum())
    return tot / cnt if cnt else 0.0


def _descriptor(rot, root):
    """توصیفگرِ ژستِ هر فریم برای یافتنِ نقطهٔ حلقه: جای مفصل‌های کلیدی نسبت به لگن (بدونِ جابه‌جاییِ کلی)."""
    _, gpos = S.fk(rot, root)
    keys = [S.INDEX[n] for n in ("head", "leftHand", "rightHand", "leftFoot", "rightFoot", "leftLowerArm", "rightLowerArm",
                                 "leftLowerLeg", "rightLowerLeg")]
    rel = gpos[:, keys] - gpos[:, [0]]
    return rel.reshape(rot.shape[0], -1)


def find_loop(rot, root, fps, min_seconds=0.8, window=5):
    """بهترین بازهٔ حلقه (s, e) را می‌یابد: ژست و سرعتِ فریمِ s و e بیشترین شباهت را داشته باشند.

    ورودی: rot، root، fps. خروجی: (s, e, score) — score = فاصلهٔ میانگین بر حسبِ متر (کمتر بهتر). s ≥ window تا برای
    هم‌آمیزی فریمِ پیش از شروع باشد.
    """
    d = _descriptor(rot, root)
    f = d.shape[0]
    w = window
    min_len = max(int(min_seconds * fps), w + 2)
    if f < min_len + 2 * w + 2:
        return None
    best = (None, None, 1e9)
    vel = np.vstack([d[1:] - d[:-1], np.zeros((1, d.shape[1]))])
    feat = np.concatenate([d, vel * fps * 0.15], axis=1)
    s_hi = int(f * 0.4)
    s_range = np.arange(w, max(w + 1, s_hi))
    e_range = np.arange(max(min_len + w, int(f * 0.55)), f - w)
    if len(e_range) == 0:
        return None
    for s in s_range:
        a = feat[s - 0:s + w]
        for_e = e_range[e_range - s >= min_len]
        if len(for_e) == 0:
            continue
        idx = for_e[:, None] + np.arange(w)[None, :]
        diff = feat[idx] - a[None]                    # (E, w, D)
        sc = np.sqrt((diff ** 2).sum(-1)).mean(1)
        k = int(np.argmin(sc))
        if sc[k] < best[2]:
            best = (int(s), int(for_e[k]), float(sc[k]))
    if best[0] is None:
        return None
    return best


def remove_drift(root, s=0, e=None):
    """رانشِ خطیِ افقیِ ریشه را از بازهٔ [s, e] برمی‌دارد (برای کلیپِ درجا). خروجی: (root_new، drift (3,)) — drift = جابه‌جاییِ کل."""
    p = np.array(root, dtype=np.float64)
    e = len(p) - 1 if e is None else e
    drift = p[e] - p[s]
    t = np.linspace(0, 1, e - s + 1)[:, None]
    p[s:e + 1, [0, 2]] -= (drift[[0, 2]] * t)
    return p, drift


def make_loop(rot, root, s, e, blend=6):
    """بازهٔ [s, e) را حلقه می‌کند: آخرین blend فریم به فریم‌های پیش از s هم‌آمیخته می‌شود.

    ورودی: s ≥ blend. خروجی: (rot، root، drift (3,)) با n = e − s فریم؛ رانشِ ریشه برداشته شده و در drift می‌ماند.
    """
    rot = np.asarray(rot, dtype=np.float64)
    root = np.asarray(root, dtype=np.float64)
    b = min(blend, s, e - s - 1)
    r = rot[s:e].copy()
    p, drift = remove_drift(root[s:e + 1], 0, e - s)
    p = p[:e - s].copy()
    pre_r = rot[s - b:s]
    pre_p = p[0] + (root[s - b:s] - root[s])      # فریم‌های پیش از s نسبت به s
    n = e - s
    for k in range(b):
        w = (k + 1) / b
        w = w * w * (3 - 2 * w)
        i = n - b + k
        r[i] = Q.slerp(r[i], pre_r[k], w)
        p[i] = p[i] * (1 - w) + pre_p[k] * w
    p[:, [0, 2]] -= p[0, [0, 2]]
    return r, p, drift


def clip_stats(rot, root, fps, loopable=False, drift=None):
    """آمارِ کلیپ برای فراداده: مدت، فریم، حرکتِ ریشه، تماسِ پا، لغزش و کیفیتِ حلقه."""
    f = rot.shape[0]
    cl, cr = foot_contacts(rot, root, fps)
    d = np.asarray(drift if drift is not None else root[-1] - root[0], dtype=float)
    dur = (f - 1) / fps if not loopable else f / fps
    _, gpos = S.fk(rot, root)
    out = {
        "frames": int(f), "fps": float(fps), "duration": round(float(dur), 3),
        "root_motion": {"distance": round(float(np.linalg.norm(d[[0, 2]])), 3), "speed": round(float(np.linalg.norm(d[[0, 2]]) / max(dur, 1e-6)), 3),
                        "dy": round(float(d[1]), 3), "in_place": bool(np.linalg.norm(d[[0, 2]]) < 0.15)},
        "foot_contact": {"left": round(float(cl.mean()), 3), "right": round(float(cr.mean()), 3)},
        "height": round(float(gpos[:, S.INDEX["head"], 1].max()), 3),
    }
    if loopable:
        a, b = _descriptor(rot[:1], root[:1]), _descriptor(rot[-1:], root[-1:])
        out["loop_error_cm"] = round(float(np.linalg.norm(a - b) * 100.0 / np.sqrt(a.shape[1] // 3)), 3)
    return out
