"""ریاضیِ چهارگان (quaternion) و ماتریسِ چرخش — فقط numpy؛ ترتیبِ مؤلفه‌ها (x, y, z, w).

همهٔ توابع روی آرایه‌های دلخواه (…, 4) کار می‌کنند (برداری)، پس یک کلیپِ کامل (فریم × استخوان × ۴) یک‌جا حساب می‌شود.
چرخش‌ها راست‌دست‌اند؛ بردارها ستونی. هیچ وابستگی به Django یا Blender ندارد؛ هم روی سرورِ سایت و هم روی گرهٔ پردازش
(و داخلِ پایتونِ Blender) اجرا می‌شود.

نمادهای اصلی: identity، mul، conj، rotate، normalize، slerp، from_axis_angle، from_euler_xyz، to_matrix،
from_matrix، from_two_vectors، from_frame، hemisphere، angle_between، log_vec.
"""
from __future__ import annotations

import numpy as np

EPS = 1e-9


def identity(shape=()):
    """چهارگانِ همانی (بی‌چرخش) با شکلِ دلخواه.

    ورودی: shape — شکلِ پیشوند (مثلاً (فریم، استخوان)).
    خروجی: آرایهٔ شکلِ (*shape, 4) با w=1.
    """
    q = np.zeros(tuple(shape) + (4,), dtype=np.float64)
    q[..., 3] = 1.0
    return q


def normalize(q):
    """یکه‌کردنِ چهارگان‌ها (طولِ صفر ⇒ همانی). ورودی/خروجی: آرایهٔ (…, 4)."""
    q = np.asarray(q, dtype=np.float64)
    n = np.linalg.norm(q, axis=-1, keepdims=True)
    out = np.where(n > EPS, q / np.maximum(n, EPS), np.array([0.0, 0.0, 0.0, 1.0]))
    return out


def conj(q):
    """چهارگانِ مزدوج (= وارونِ چرخشِ یکه). ورودی/خروجی: (…, 4)."""
    q = np.asarray(q, dtype=np.float64)
    return q * np.array([-1.0, -1.0, -1.0, 1.0])


def mul(a, b):
    """ضربِ هامیلتون a∘b (اول b سپس a روی بردار). ورودی: دو آرایهٔ سازگارِ (…, 4)؛ خروجی: (…, 4)."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    ax, ay, az, aw = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bx, by, bz, bw = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ], axis=-1)


def rotate(q, v):
    """چرخاندنِ بردار(ها)ی v با چهارگان(ها)ی q. ورودی: q (…, 4)، v (…, 3)؛ خروجی: (…, 3)."""
    q = np.asarray(q, dtype=np.float64)
    v = np.asarray(v, dtype=np.float64)
    qv = q[..., :3]
    w = q[..., 3:4]
    t = 2.0 * np.cross(qv, v)
    return v + w * t + np.cross(qv, t)


def from_axis_angle(axis, angle):
    """چهارگان از محورِ یکه و زاویه (رادیان). ورودی: axis (…, 3)، angle (…)؛ خروجی (…, 4)."""
    axis = np.asarray(axis, dtype=np.float64)
    angle = np.asarray(angle, dtype=np.float64)
    n = np.linalg.norm(axis, axis=-1, keepdims=True)
    axis = axis / np.maximum(n, EPS)
    angle = np.broadcast_to(angle, axis.shape[:-1])
    h = angle[..., None] * 0.5
    return np.concatenate([axis * np.sin(h), np.cos(h)], axis=-1)


def from_euler_xyz(deg_x=0.0, deg_y=0.0, deg_z=0.0):
    """چهارگان از سه زاویهٔ درجه‌ای با ترتیبِ اعمالِ X سپس Y سپس Z (R = Rz·Ry·Rx، محورهای ثابتِ جهان).

    ورودی: زاویه‌ها (عدد یا آرایه)؛ خروجی: (…, 4). برای نوشتنِ دستیِ ژست‌ها در author.py.
    """
    x = np.radians(np.asarray(deg_x, dtype=np.float64))
    y = np.radians(np.asarray(deg_y, dtype=np.float64))
    z = np.radians(np.asarray(deg_z, dtype=np.float64))
    x, y, z = np.broadcast_arrays(x, y, z)
    zero = np.zeros_like(x)
    qx = from_axis_angle(np.stack([np.ones_like(x), zero, zero], -1), x)
    qy = from_axis_angle(np.stack([zero, np.ones_like(x), zero], -1), y)
    qz = from_axis_angle(np.stack([zero, zero, np.ones_like(x)], -1), z)
    return mul(qz, mul(qy, qx))


def hemisphere(q, ref=None):
    """علامتِ چهارگان‌ها را طوری می‌گذارد که در یک نیم‌کره باشند (q و −q یک چرخش‌اند).

    ورودی: q (…, 4)؛ ref (…, 4) اختیاری — اگر نبود، به‌ترتیبِ محورِ اولِ آرایه (زمان) پیوسته می‌شود.
    خروجی: (…, 4).
    """
    q = np.array(q, dtype=np.float64)
    if ref is not None:
        s = np.sign(np.sum(q * np.asarray(ref), axis=-1, keepdims=True))
        s[s == 0] = 1.0
        return q * s
    for i in range(1, q.shape[0]):
        d = np.sum(q[i] * q[i - 1], axis=-1, keepdims=True)
        q[i] = np.where(d < 0, -q[i], q[i])
    return q


def slerp(a, b, t):
    """درون‌یابیِ کروی میانِ a و b با وزنِ t∈[0,1] (کوتاه‌ترین مسیر؛ برای زاویه‌های بسیار کوچک nlerp).

    ورودی: a, b (…, 4)، t عدد یا آرایهٔ سازگار؛ خروجی (…, 4).
    """
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    t = np.asarray(t, dtype=np.float64)
    if t.ndim == a.ndim - 1 or t.ndim == 0:
        t = t[..., None]
    d = np.sum(a * b, axis=-1, keepdims=True)
    b = np.where(d < 0, -b, b)
    d = np.abs(d)
    d = np.clip(d, -1.0, 1.0)
    theta = np.arccos(d)
    sin = np.sin(theta)
    small = sin < 1e-6
    w1 = np.where(small, 1.0 - t, np.sin((1.0 - t) * theta) / np.maximum(sin, EPS))
    w2 = np.where(small, t, np.sin(t * theta) / np.maximum(sin, EPS))
    return normalize(a * w1 + b * w2)


def to_matrix(q):
    """چهارگان(ها) ⇒ ماتریسِ چرخشِ ۳×۳. ورودی (…, 4)؛ خروجی (…, 3, 3)."""
    q = normalize(q)
    x, y, z, w = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    m = np.empty(q.shape[:-1] + (3, 3), dtype=np.float64)
    m[..., 0, 0] = 1 - 2 * (y * y + z * z)
    m[..., 0, 1] = 2 * (x * y - z * w)
    m[..., 0, 2] = 2 * (x * z + y * w)
    m[..., 1, 0] = 2 * (x * y + z * w)
    m[..., 1, 1] = 1 - 2 * (x * x + z * z)
    m[..., 1, 2] = 2 * (y * z - x * w)
    m[..., 2, 0] = 2 * (x * z - y * w)
    m[..., 2, 1] = 2 * (y * z + x * w)
    m[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return m


def from_matrix(m):
    """ماتریسِ چرخشِ ۳×۳ (یا دسته‌ای) ⇒ چهارگانِ یکه (روشِ Shepperd، پایدار). خروجی (…, 4)، w ≥ 0."""
    m = np.asarray(m, dtype=np.float64)
    shape = m.shape[:-2]
    m = m.reshape(-1, 3, 3)
    out = np.empty((m.shape[0], 4), dtype=np.float64)
    for i in range(m.shape[0]):
        a = m[i]
        tr = a[0, 0] + a[1, 1] + a[2, 2]
        if tr > 0:
            s = np.sqrt(tr + 1.0) * 2
            q = [(a[2, 1] - a[1, 2]) / s, (a[0, 2] - a[2, 0]) / s, (a[1, 0] - a[0, 1]) / s, 0.25 * s]
        elif a[0, 0] > a[1, 1] and a[0, 0] > a[2, 2]:
            s = np.sqrt(1.0 + a[0, 0] - a[1, 1] - a[2, 2]) * 2
            q = [0.25 * s, (a[0, 1] + a[1, 0]) / s, (a[0, 2] + a[2, 0]) / s, (a[2, 1] - a[1, 2]) / s]
        elif a[1, 1] > a[2, 2]:
            s = np.sqrt(1.0 + a[1, 1] - a[0, 0] - a[2, 2]) * 2
            q = [(a[0, 1] + a[1, 0]) / s, 0.25 * s, (a[1, 2] + a[2, 1]) / s, (a[0, 2] - a[2, 0]) / s]
        else:
            s = np.sqrt(1.0 + a[2, 2] - a[0, 0] - a[1, 1]) * 2
            q = [(a[0, 2] + a[2, 0]) / s, (a[1, 2] + a[2, 1]) / s, 0.25 * s, (a[1, 0] - a[0, 1]) / s]
        q = np.array(q)
        out[i] = q / np.linalg.norm(q)
    out = np.where(out[:, 3:4] < 0, -out, out)
    return out.reshape(shape + (4,))


def from_two_vectors(a, b):
    """کوتاه‌ترین چرخش که بردارِ a را روی جهتِ b می‌برد (بردارها نیازی به یکه بودن ندارند).

    ورودی: a, b (…, 3)؛ خروجی: (…, 4). برای بردارهای پادموازی یک محورِ عمودِ دلخواه می‌گیرد.
    """
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    a = a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), EPS)
    b = b / np.maximum(np.linalg.norm(b, axis=-1, keepdims=True), EPS)
    d = np.sum(a * b, axis=-1, keepdims=True)
    c = np.cross(a, b)
    q = np.concatenate([c, 1.0 + d], axis=-1)
    anti = (d[..., 0] < -1 + 1e-9)
    if np.any(anti):
        # پادموازی: محورِ عمودی را از کم‌ترین مؤلفهٔ a می‌سازیم
        ax = np.zeros_like(a)
        idx = np.argmin(np.abs(a), axis=-1)
        np.put_along_axis(ax, idx[..., None], 1.0, axis=-1)
        perp = np.cross(a, ax)
        perp = perp / np.maximum(np.linalg.norm(perp, axis=-1, keepdims=True), EPS)
        flip = np.concatenate([perp, np.zeros_like(d)], axis=-1)
        q = np.where(anti[..., None], flip, q)
    return normalize(q)


def from_frame(forward, up_hint):
    """چرخشی که محورِ X را روی «forward» و محورِ Y را تا حدِ امکان روی «up_hint» می‌برد (قابِ استخوان).

    ستونِ اول = forward، ستونِ دوم = مؤلفهٔ عمودِ up_hint، ستونِ سوم = حاصل‌ضرب. اگر up_hint موازیِ forward باشد
    یک محورِ دلخواهِ عمود برمی‌گزیند. ورودی: دو بردارِ (…, 3)؛ خروجی: ماتریسِ (…, 3, 3).
    """
    f = np.asarray(forward, dtype=np.float64)
    u = np.asarray(up_hint, dtype=np.float64)
    f = f / np.maximum(np.linalg.norm(f, axis=-1, keepdims=True), EPS)
    u = u - np.sum(u * f, axis=-1, keepdims=True) * f
    n = np.linalg.norm(u, axis=-1, keepdims=True)
    bad = n[..., 0] < 1e-6
    if np.any(bad):
        alt = np.zeros_like(f)
        idx = np.argmin(np.abs(f), axis=-1)
        np.put_along_axis(alt, idx[..., None], 1.0, axis=-1)
        alt = alt - np.sum(alt * f, axis=-1, keepdims=True) * f
        u = np.where(bad[..., None], alt, u)
        n = np.linalg.norm(u, axis=-1, keepdims=True)
    u = u / np.maximum(n, EPS)
    s = np.cross(u, f)
    return np.stack([f, u, s], axis=-1)


def angle_between(a, b):
    """زاویهٔ (رادیان) میانِ دو چرخشِ یکه (کوتاه‌ترین). ورودی: (…, 4) دوتا؛ خروجی (…)."""
    d = np.abs(np.sum(normalize(a) * normalize(b), axis=-1))
    return 2.0 * np.arccos(np.clip(d, -1.0, 1.0))


def log_vec(q):
    """بردارِ چرخش (محور×زاویه، رادیان) از چهارگان — برای فیلتر و اندازه‌گیریِ فاصله. ورودی (…, 4)؛ خروجی (…, 3)."""
    q = normalize(q)
    q = np.where(q[..., 3:4] < 0, -q, q)
    v = q[..., :3]
    s = np.linalg.norm(v, axis=-1, keepdims=True)
    ang = 2.0 * np.arctan2(s, q[..., 3:4])
    return np.where(s > 1e-9, v / np.maximum(s, 1e-9) * ang, 2.0 * v)


def exp_vec(v):
    """وارونِ log_vec: بردارِ چرخش ⇒ چهارگان. ورودی (…, 3)؛ خروجی (…, 4)."""
    v = np.asarray(v, dtype=np.float64)
    ang = np.linalg.norm(v, axis=-1, keepdims=True)
    axis = np.where(ang > 1e-9, v / np.maximum(ang, 1e-9), np.array([1.0, 0.0, 0.0]))
    h = ang * 0.5
    return np.concatenate([axis * np.sin(h), np.cos(h)], axis=-1)
