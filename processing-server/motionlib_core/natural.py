"""لایهٔ «طبیعی‌ساز» — آنچه حرکتِ شخصیت را زنده می‌کند، روی کلیپ‌های NM-H22.

  * ``crossfade`` / ``sequence``  — چسباندنِ کلیپ‌ها با هم‌آمیزی (slerp) و هم‌ترازیِ جهت و جای ریشه؛ بی‌پرش.
  * ``breathing`` / ``micro_motion`` / ``weight_shift`` — نفس، ریزحرکتِ سر و دست‌ها و جابه‌جاییِ وزن (قطعی با seed).
  * ``look_at``  — نگاهِ سر و گردن به یک نقطه (با سقفِ زاویه و سهمِ گردن/سر).
  * ``visemes_to_morphs`` — قلابِ لب‌خوانی: نشانه‌های Rhubarb (A–H، X) ⇒ منحنیِ وزنِ دهان (نام‌های VRM: aa/ih/ou/ee/oh).
  * ``plant_feet`` (در author) و ``clean.lock_feet`` — پا روی زمین.
همهٔ توابع آرایه‌های (rot: f×22×4، root: f×3) می‌گیرند و آرایهٔ تازه برمی‌گردانند.

نمادهای اصلی: crossfade، sequence، breathing، micro_motion، weight_shift، apply_layers، look_at، visemes_to_morphs، RHUBARB_TO_VRM.
"""
from __future__ import annotations

import numpy as np

from . import quat as Q
from . import skeleton as S


def _yaw_of(rot_hips):
    """زاویهٔ چرخشِ افقیِ لگن (رادیان) از بردارِ «جلو»ی آن."""
    f = Q.rotate(rot_hips, np.array([0.0, 0.0, 1.0]))
    return float(np.arctan2(f[0], f[2]))


def crossfade(a_rot, a_root, b_rot, b_root, n_blend=8):
    """کلیپ b را به انتهای a می‌چسباند، با هم‌آمیزیِ n_blend فریم.

    b از نظرِ جهت و جای ریشه به انتهای a هم‌تراز می‌شود (b باید «رو به +Z و از مبدأ» شروع شود یا نه؛ هر دو درست‌اند).
    خروجی: (rot، root) به درازای len(a)+len(b)−n_blend.
    """
    a_rot, a_root = np.asarray(a_rot), np.asarray(a_root)
    b_rot, b_root = np.array(b_rot, dtype=np.float64), np.array(b_root, dtype=np.float64)
    n = int(min(n_blend, len(a_rot) - 1, len(b_rot) - 1))
    if n <= 0:
        return np.concatenate([a_rot, b_rot]), np.concatenate([a_root, b_root])
    # هم‌ترازیِ جهت: b را حولِ Y می‌چرخانیم تا لگنِ b[0] هم‌جهتِ لگنِ a[-1] شود؛ ریشهٔ b از جای ریشهٔ a[-1] ادامه می‌یابد
    dyaw = _yaw_of(a_rot[-1, 0]) - _yaw_of(b_rot[0, 0])
    qy = Q.from_axis_angle(np.array([0.0, 1.0, 0.0]), dyaw)
    b_rot[:, 0] = Q.mul(qy, b_rot[:, 0])
    rel = Q.rotate(qy, b_root - b_root[0])
    b_root = np.array([a_root[-1][0], b_root[0][1], a_root[-1][2]]) + rel
    w = np.linspace(0, 1, n + 2)[1:-1]
    w = (w * w * (3 - 2 * w))[:, None]
    blend_rot = Q.slerp(a_rot[-n:], b_rot[:n], np.broadcast_to(w, (n, 1)))
    blend_root = a_root[-n:] * (1 - w) + b_root[:n] * w
    rot = np.concatenate([a_rot[:-n], blend_rot, b_rot[n:]])
    root = np.concatenate([a_root[:-n], blend_root, b_root[n:]])
    return rot, root


def sequence(clips, n_blend=8):
    """چند کلیپ (فهرستِ (rot، root)) را پشتِ هم با crossfade می‌چسباند. خروجی: (rot، root)."""
    rot, root = clips[0]
    for r, p in clips[1:]:
        rot, root = crossfade(rot, root, r, p, n_blend)
    return rot, root


def _noise(n, fps, seed, freqs=(0.11, 0.27, 0.53), amps=(1.0, 0.6, 0.3)):
    """نویزِ نرمِ قطعی در بازهٔ ≈[−۱،۱] از جمعِ چند سینوس با فازِ تصادفیِ وابسته به seed. خروجی (n,)."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / fps
    out = np.zeros(n)
    for f, a in zip(freqs, amps):
        out += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi))
    return out / sum(amps)


def breathing(n, fps, rate_hz=0.24, amp_deg=1.1, seed=0):
    """آفستِ چرخشِ «نفس» برای ستون فقرات و شانه‌ها. خروجی: (n,22,4) آفست‌ها (همانی برای بقیهٔ استخوان‌ها)."""
    t = np.arange(n) / fps
    ph = np.random.default_rng(seed).uniform(0, 2 * np.pi)
    b = np.sin(2 * np.pi * rate_hz * t + ph) * (1 + 0.08 * _noise(n, fps, seed + 1))
    off = Q.identity((n, S.NB))
    for name, w in (("spine", 0.5), ("chest", 1.0), ("upperChest", 0.8)):
        off[:, S.INDEX[name]] = Q.from_axis_angle(np.broadcast_to([1.0, 0, 0], (n, 3)), np.radians(-amp_deg * w * b))
    for side, sg in (("left", 1.0), ("right", -1.0)):
        off[:, S.INDEX[side + "Shoulder"]] = Q.from_axis_angle(np.broadcast_to([0.0, 0, 1], (n, 3)), np.radians(sg * 0.5 * amp_deg * b))
    return off


def micro_motion(n, fps, seed=0, strength=1.0):
    """ریزحرکتِ سر، گردن، ستون و دست‌ها (چند دهمِ درجه). خروجی: (n,22,4) آفست‌ها."""
    off = Q.identity((n, S.NB))
    spec = {"head": (1.2, 1.6, 0.5), "neck": (0.5, 0.7, 0.3), "chest": (0.4, 0.5, 0.4), "leftUpperArm": (0.7, 0.3, 0.7),
            "rightUpperArm": (0.7, 0.3, 0.7), "leftLowerArm": (0.8, 0.0, 0.3), "rightLowerArm": (0.8, 0.0, 0.3), "leftHand": (1.0, 0.8, 1.0),
            "rightHand": (1.0, 0.8, 1.0)}
    for k, (name, (ax, ay, az)) in enumerate(spec.items()):
        s0 = seed * 97 + k * 13
        e = Q.from_euler_xyz(strength * ax * _noise(n, fps, s0), strength * ay * _noise(n, fps, s0 + 1), strength * az * _noise(n, fps, s0 + 2))
        off[:, S.INDEX[name]] = e
    return off


def weight_shift(n, fps, seed=0, amp=0.012):
    """جابه‌جاییِ وزنِ آرامِ لگن: (root_offset (n,3) متر، hips_roll (n,4)). پاها را بعداً plant_feet می‌چسباند."""
    sway = _noise(n, fps, seed + 5, freqs=(0.07, 0.19), amps=(1.0, 0.4))
    off = np.zeros((n, 3))
    off[:, 0] = amp * sway
    off[:, 1] = -0.4 * amp * np.abs(sway)
    q = Q.from_axis_angle(np.broadcast_to([0.0, 0, 1], (n, 3)), np.radians(-3.0 * sway))
    return off, q


def apply_layers(rot, root, fps, breathing_on=True, micro=1.0, shift=False, seed=0, breath_amp=1.1):
    """لایه‌های زنده‌ساز را روی کلیپ می‌نشاند. خروجی: (rot، root).

    micro = قدرتِ ریزحرکت (۰ = خاموش). shift=True ⇒ جابه‌جاییِ وزن (و پاها با IK روی زمین می‌مانند).
    """
    rot = np.array(rot, dtype=np.float64)
    root = np.array(root, dtype=np.float64)
    n = rot.shape[0]
    if breathing_on:
        rot = Q.mul(rot, breathing(n, fps, amp_deg=breath_amp, seed=seed))
    if micro > 0:
        rot = Q.mul(rot, micro_motion(n, fps, seed=seed, strength=micro))
    if shift:
        off, q = weight_shift(n, fps, seed)
        rot[:, 0] = Q.mul(rot[:, 0], q)
        root = root + off
        from . import author
        rot = author.plant_feet(rot, root)
    return Q.normalize(rot), root


def look_at(rot, root, target, weight=1.0, max_yaw=70.0, max_pitch=35.0):
    """سر و گردن را به سمتِ target (نقطهٔ جهانی (3,) یا (f,3)) می‌چرخاند.

    weight ∈ [0,1] شدتِ اثر (می‌تواند آرایهٔ (f,) باشد تا نگاه نرم شروع/تمام شود). سقفِ زاویه‌ها درجه؛ ۴۰٪ سهمِ گردن و ۶۰٪ سر.
    خروجی: rot تازه.
    """
    rot = np.array(rot, dtype=np.float64)
    f = rot.shape[0]
    grot, gpos = S.fk(rot, root)
    tgt = np.broadcast_to(np.asarray(target, dtype=np.float64), (f, 3))
    w = np.broadcast_to(np.asarray(weight, dtype=np.float64), (f,))
    i_uc, i_nk, i_hd = S.INDEX["upperChest"], S.INDEX["neck"], S.INDEX["head"]
    head_pos = gpos[:, i_hd]
    d = tgt - head_pos
    # جهتِ هدف در قابِ بالاتنه
    dl = Q.rotate(Q.conj(grot[:, i_uc]), d)
    yaw = np.degrees(np.arctan2(dl[:, 0], dl[:, 2]))
    pitch = np.degrees(np.arctan2(-dl[:, 1], np.hypot(dl[:, 0], dl[:, 2])))
    yaw = np.clip(yaw, -max_yaw, max_yaw) * w
    pitch = np.clip(pitch, -max_pitch, max_pitch) * w
    for name, k in (("neck", 0.4), ("head", 0.6)):
        i = S.INDEX[name]
        # چرخشِ سر نسبت به ژستِ فعلی را جایگزین می‌کنیم (کلیپ‌های نشسته/ایستاده سرِ تقریباً صاف دارند)
        add = Q.mul(Q.from_axis_angle(np.broadcast_to([0.0, 1, 0], (f, 3)), np.radians(yaw * k)),
                    Q.from_axis_angle(np.broadcast_to([1.0, 0, 0], (f, 3)), np.radians(pitch * k)))
        rot[:, i] = Q.mul(add, rot[:, i])
    return Q.normalize(rot)


#: شکل‌های دهانِ Rhubarb ⇒ (نامِ بیان در VRM، وزن)
RHUBARB_TO_VRM = {"A": ("aa", 0.0), "B": ("ih", 0.30), "C": ("ee", 0.60), "D": ("aa", 1.00), "E": ("oh", 0.70),
                  "F": ("ou", 0.85), "G": ("ih", 0.25), "H": ("ee", 0.35), "X": ("aa", 0.0)}
VISEMES = ("aa", "ih", "ou", "ee", "oh")


def visemes_to_morphs(cues, fps, n, attack=0.05, release=0.08, mapping=None):
    """نشانه‌های لب (فهرستِ (شروع، پایان، شکل) به ثانیه) ⇒ منحنیِ وزنِ هر بیانِ دهان.

    خروجی: dict {aa: (n,), ih: (n,), ou: (n,), ee: (n,), oh: (n,)} با مقدارِ ۰..۱؛ برای blendshape/morph مدل
    (VRM: aa/ih/ou/ee/oh). حمله/رهاسازی (ثانیه) انتقال‌ها را نرم می‌کند.
    """
    mapping = mapping or RHUBARB_TO_VRM
    t = np.arange(n) / fps
    out = {v: np.zeros(n) for v in VISEMES}
    for a, b, shape in cues:
        key, wt = mapping.get(str(shape).upper(), mapping["X"])
        m = (t >= a) & (t < b)
        out[key][m] = np.maximum(out[key][m], wt)
    for k in out:
        v = out[k]
        y = np.zeros_like(v)
        for i in range(n):
            prev = y[i - 1] if i else 0.0
            tau = attack if v[i] > prev else release
            alpha = 1.0 - np.exp(-1.0 / (fps * max(tau, 1e-3)))
            y[i] = prev + (v[i] - prev) * alpha
        out[k] = y
    return out
