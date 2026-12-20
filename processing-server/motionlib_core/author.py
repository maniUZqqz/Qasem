"""ساختنِ کلیپِ دست‌کلیدی (keyframed) روی NM-H22 با پارامترهای انسانی — «ژست‌ساز».

به‌جای نوشتنِ چهارگان، هر ژست مجموعه‌ای از پارامترهای قابلِ‌فهم است (بالا‌آمدنِ بازو، خمِ آرنج، چرخشِ سر …، همه درجه).
زمان‌بندی با کلیدهای (ثانیه، {پارامتر: مقدار}) و منحنیِ Catmull-Rom (نرم و بدونِ ایستادنِ ناگهانی) است؛ پاها با IKِ دو استخوانی
روی زمین می‌مانند (وقتی لگن پایین می‌رود یا وزن جابه‌جا می‌شود). لایهٔ «زنده‌سازی» (نفس، ریزحرکت، جابه‌جاییِ وزن)
در natural.py اضافه می‌شود. این ماژول کتابخانهٔ کلیپ‌های «NM Original» را هم تعریف می‌کند (``LIBRARY``).

راهنمای پارامترها (درجه؛ سمتِ _L/_R برای چپ/راستِ شخصیت):
  arm_elev   زاویه از افق: ۰ = T، −۹۰ = آویزان، +۹۰ = رو به بالا
  arm_swing  ۰ = در صفحهٔ بدن، +۹۰ = رو به جلو، −۹۰ = رو به عقب
  arm_twist  چرخشِ بازو حولِ محورِ خودش (+ = کفِ دست رو به بالا/جلو)
  elbow      خمِ آرنج (۰ = صاف، +۱۴۰ = کاملاً خم؛ دست رو به جلو)
  hand_pitch/hand_yaw/hand_roll   مچ
  shrug      بالا/پایین‌بردنِ شانه (+ = بالا)
  sp_pitch/sp_yaw/sp_roll         ستون فقرات (کل؛ بینِ سه مهره پخش می‌شود)  (+pitch = خم به جلو)
  head_pitch/head_yaw/head_roll   سر و گردن (+pitch = پایین، +yaw = به چپِ شخصیت)
  hip_dx/hip_dy/hip_dz            جابه‌جاییِ لگن (متر)   hips_yaw/hips_roll  چرخشِ لگن (درجه)
  leg_flex_L/R  خمِ ران به جلو   knee_L/R  خمِ زانو   leg_abd_L/R  بازشدنِ پا   ankle_L/R  مچِ پا
"""
from __future__ import annotations

import numpy as np

from . import clean
from . import quat as Q
from . import skeleton as S

FPS = 30.0
SIDES = (("L", "left", 1.0), ("R", "right", -1.0))

#: ایستادنِ آسوده (مقدارِ پیش‌فرضِ هر پارامتر وقتی کلیدی ندارد)
DEFAULTS = {
    "arm_elev": -76.0, "arm_swing": 6.0, "arm_twist": 8.0, "elbow": 16.0, "hand_pitch": 0.0, "hand_yaw": 0.0, "hand_roll": 0.0, "shrug": 0.0,
    "sp_pitch": 0.0, "sp_yaw": 0.0, "sp_roll": 0.0, "head_pitch": 0.0, "head_yaw": 0.0, "head_roll": 0.0,
    "hip_dx": 0.0, "hip_dy": 0.0, "hip_dz": 0.0, "hips_yaw": 0.0, "hips_roll": 0.0, "hips_pitch": 0.0,
    "leg_flex": 0.0, "knee": 0.0, "leg_abd": 2.0, "ankle": 0.0,
}
SIDED = ("arm_elev", "arm_swing", "arm_twist", "elbow", "hand_pitch", "hand_yaw", "hand_roll", "shrug", "leg_flex", "knee", "leg_abd", "ankle")


def defaults():
    """مقدارهای پیش‌فرضِ همهٔ پارامترها (کلیدهای سمت‌دار با پسوندِ _L/_R)."""
    d = {}
    for k, v in DEFAULTS.items():
        if k in SIDED:
            d[k + "_L"] = v
            d[k + "_R"] = v
        else:
            d[k] = v
    return d


PARAMS = list(defaults().keys())


def _rx(deg):
    """چرخش حولِ X."""
    return Q.from_axis_angle(np.broadcast_to([1.0, 0, 0], np.shape(deg) + (3,)), np.radians(deg))


def _ry(deg):
    """چرخش حولِ Y."""
    return Q.from_axis_angle(np.broadcast_to([0.0, 1, 0], np.shape(deg) + (3,)), np.radians(deg))


def _rz(deg):
    """چرخش حولِ Z."""
    return Q.from_axis_angle(np.broadcast_to([0.0, 0, 1], np.shape(deg) + (3,)), np.radians(deg))


def _arm_quat(sg, elev, swing, twist):
    """چرخشِ بازوی بالا: جهتِ بازو از (elev، swing) + پیچ حولِ خودِ بازو.

    sg = +۱ برای چپ (+X)، −۱ برای راست. جهتِ هدف d = (sg·cos(e)cos(s), sin(e), cos(e)sin(s)).
    """
    e, s = np.radians(elev), np.radians(swing)
    d = np.stack([sg * np.cos(e) * np.cos(s), np.sin(e), np.cos(e) * np.sin(s)], axis=-1)
    base = np.broadcast_to(np.array([sg, 0.0, 0.0]), d.shape)
    q = Q.from_two_vectors(base, d)
    tw = Q.from_axis_angle(d, np.radians(twist) * sg)
    return Q.mul(tw, q)


def pose_to_rot(P):
    """پارامترها ⇒ چرخشِ محلیِ ۲۲ استخوان.

    ورودی: P: dict نامِ پارامتر ⇒ آرایهٔ (n,) (همه هم‌طول). خروجی: (rot (n,22,4)، root_offset (n,3) متر).
    """
    n = len(next(iter(P.values())))
    rot = Q.identity((n, S.NB))
    g = lambda k: np.asarray(P[k], dtype=np.float64)       # noqa: E731
    # لگن
    rot[:, S.INDEX["hips"]] = Q.mul(_ry(g("hips_yaw")), Q.mul(_rz(g("hips_roll")), _rx(g("hips_pitch"))))
    # ستون فقرات (۳ مهره)
    for name, w in (("spine", 0.3), ("chest", 0.35), ("upperChest", 0.35)):
        rot[:, S.INDEX[name]] = Q.mul(_ry(g("sp_yaw") * w), Q.mul(_rz(g("sp_roll") * w), _rx(g("sp_pitch") * w)))
    # گردن و سر
    for name, w in (("neck", 0.4), ("head", 0.6)):
        rot[:, S.INDEX[name]] = Q.mul(_ry(g("head_yaw") * w), Q.mul(_rz(g("head_roll") * w), _rx(g("head_pitch") * w)))
    for suf, side, sg in SIDES:
        k = lambda p: g(p + "_" + suf)                    # noqa: E731
        rot[:, S.INDEX[side + "Shoulder"]] = _rz(sg * k("shrug"))          # شانه بالا ⇒ چرخش حولِ Z (چپ مثبت، راست منفی)
        rot[:, S.INDEX[side + "UpperArm"]] = _arm_quat(sg, k("arm_elev"), k("arm_swing"), k("arm_twist"))
        rot[:, S.INDEX[side + "LowerArm"]] = _ry(-sg * k("elbow"))
        rot[:, S.INDEX[side + "Hand"]] = Q.mul(_ry(k("hand_yaw")), Q.mul(_rz(k("hand_pitch") * sg), _rx(k("hand_roll"))))
        rot[:, S.INDEX[side + "UpperLeg"]] = Q.mul(_rz(-sg * k("leg_abd")), _rx(-k("leg_flex")))
        rot[:, S.INDEX[side + "LowerLeg"]] = _rx(k("knee"))
        rot[:, S.INDEX[side + "Foot"]] = _rx(-k("ankle"))
    root = np.stack([g("hip_dx"), g("hip_dy"), g("hip_dz")], axis=-1)
    return rot, root


def _catmull(times, values, t):
    """درون‌یابیِ Catmull-Rom (یکنواخت) روی کلیدهای (times، values) در زمان‌های t؛ بیرونِ بازه ثابت."""
    times = np.asarray(times, dtype=np.float64)
    values = np.asarray(values, dtype=np.float64)
    if len(times) == 1:
        return np.full_like(t, values[0], dtype=np.float64)
    out = np.empty_like(t, dtype=np.float64)
    idx = np.clip(np.searchsorted(times, t, side="right") - 1, 0, len(times) - 2)
    t0, t1 = times[idx], times[idx + 1]
    u = np.clip((t - t0) / np.maximum(t1 - t0, 1e-9), 0.0, 1.0)
    p1, p2 = values[idx], values[idx + 1]
    p0 = values[np.maximum(idx - 1, 0)]
    p3 = values[np.minimum(idx + 2, len(times) - 1)]
    # مماس‌های وابسته به فاصلهٔ زمانی (جلوگیری از اورشوتِ شدید در کلیدهای نزدیک)
    d1 = (p2 - p0) * 0.5
    d2 = (p3 - p1) * 0.5
    u2, u3 = u * u, u * u * u
    out = (2 * u3 - 3 * u2 + 1) * p1 + (u3 - 2 * u2 + u) * d1 + (-2 * u3 + 3 * u2) * p2 + (u3 - u2) * d2
    return out


def build(keys, duration, fps=FPS, loop=False, base=None, plant=True):
    """از کلیدهای پارامتری یک کلیپ می‌سازد.

    keys: فهرستِ (ثانیه، {پارامتر: مقدار}) — پارامترِ بی‌کلید در هر لحظه مقدارِ پایه را دارد؛ هر پارامتر منحنیِ خودش را دارد.
    duration: مدتِ کلیپ (ثانیه)؛ loop=True ⇒ فریمِ آخر تکرارِ فریمِ اول نمی‌شود (n = duration·fps).
    base: پارامترهای پایه (پیش‌فرض: ایستادنِ آسوده)؛ plant: پاها با IK روی زمین بمانند.
    خروجی: (rot (n,22,4)، root (n,3)).
    """
    base = dict(defaults(), **(base or {}))
    n = int(round(duration * fps)) + (0 if loop else 1)
    t = np.arange(n) / fps
    per = {k: [] for k in PARAMS}
    for tk, d in sorted(keys, key=lambda kv: kv[0]):
        for k, v in d.items():
            kk = [k] if k in base else [k + "_L", k + "_R"]
            for x in kk:
                if x not in base:
                    raise KeyError("پارامترِ ناشناخته: %s" % k)
                per[x].append((tk, v))
    P = {}
    for k in PARAMS:
        ks = per[k]
        if not ks:
            P[k] = np.full(n, base[k], dtype=np.float64)
            continue
        times = [x[0] for x in ks]
        vals = [x[1] for x in ks]
        if loop:
            period = duration
            tt = [x + o for o in (-period, 0.0, period) for x in times]
            vv = list(vals) * 3
            P[k] = _catmull(tt, vv, t)
        else:
            if times[0] > 0:
                times, vals = [0.0] + times, [base[k]] + vals
            if times[-1] < duration:
                times, vals = times + [duration], vals + [base[k]]
            P[k] = _catmull(times, vals, t)
    rot, off = pose_to_rot(P)
    root = np.array([0.0, S.HIPS_HEIGHT, 0.0]) + off
    if plant:
        rot = plant_feet(rot, root)
    return rot, root


def plant_feet(rot, root, ankle_targets=None):
    """پاها را با IKِ دو استخوانی روی نقطهٔ استراحتِ زمین نگه می‌دارد (لگن پایین/جابه‌جا شود پا نمی‌لغزد).

    ankle_targets: (چپ، راست) هر کدام (n,3) یا None (= جای قوزک در ژستِ T). خروجی: rot اصلاح‌شده.
    """
    rot = np.array(rot, dtype=np.float64)
    grot, gpos = S.fk(rot, root)
    for side in ("left", "right"):
        iu, il, ifo = (S.INDEX[side + "UpperLeg"], S.INDEX[side + "LowerLeg"], S.INDEX[side + "Foot"])
        rest = S.REST_POS[ifo]
        for i in range(rot.shape[0]):
            p0, p1, p2 = gpos[i, iu], gpos[i, il], gpos[i, ifo]
            tgt = rest.copy() if ankle_targets is None else np.asarray(ankle_targets[0 if side == "left" else 1])[i]
            if np.linalg.norm(tgt - p2) < 1e-4:
                continue
            p1n, p2n = clean._two_bone(p0, p1, p2, tgt, np.array([0.0, 0.0, 1.0]) * 0.5 + (p1 - p0) * 0.5)
            gu, gl, gf = grot[i, iu], grot[i, il], grot[i, ifo]
            s1 = Q.from_two_vectors(p1 - p0, p1n - p0)
            gu2 = Q.mul(s1, gu)
            s2 = Q.from_two_vectors(Q.rotate(s1, p2 - p1), p2n - p1n)
            gl2 = Q.mul(s2, Q.mul(s1, gl))
            par = grot[i, S.PARENT[iu]]
            rot[i, iu] = Q.mul(Q.conj(par), gu2)
            rot[i, il] = Q.mul(Q.conj(gu2), gl2)
            rot[i, ifo] = Q.mul(Q.conj(gl2), gf)
    return Q.normalize(rot)


# ───────────────────────── کتابخانهٔ «NM Original»

def _both(d_l, mirror=True):
    """کمک: پارامترهای چپ را برای راست هم قرینه می‌کند (فقط پارامترهای سمت‌دار؛ بقیه دست‌نخورده)."""
    out = dict(d_l)
    if mirror:
        for k, v in d_l.items():
            if k.endswith("_L"):
                out[k[:-2] + "_R"] = v
    return out


def _clips():
    """تعریفِ کلیپ‌های دست‌کلیدی: {id: dict(name_fa، name_en، category، tags، duration، loop، keys)}."""
    C = {}

    def add(cid, fa, en, cat, tags, dur, loop, keys, **kw):
        """ثبتِ یک کلیپ در C."""
        C[cid] = dict(name_fa=fa, name_en=en, category=cat, tags=tags, duration=dur, loop=loop, keys=keys, **kw)

    R_HIP = {"arm_elev_L": -78, "arm_elev_R": -78}
    # ── ایستادن‌ها
    add("idle_neutral", "ایستادنِ آسوده", "Relaxed idle", "idle", ["ایستاده", "آسوده", "حلقه"], 6.0, True, [
        (0.0, {"head_yaw": 2, "hip_dx": 0.012, "hips_roll": 1.2, "sp_roll": -0.8}), (1.5, {"head_yaw": -1, "head_pitch": 1.5}),
        (3.0, {"head_yaw": -3, "hip_dx": -0.012, "hips_roll": -1.2, "sp_roll": 0.8}), (4.5, {"head_yaw": 0, "head_pitch": -1}),
    ])
    add("idle_hands_front", "ایستادنِ مجری (دست‌ها جلو)", "Presenter idle, hands together", "idle", ["مجری", "ایستاده", "حلقه"], 6.0, True, [
        (0.0, _both({"arm_elev_L": -55, "arm_swing_L": 24, "elbow_L": 92, "arm_twist_L": 24, "hand_roll_L": 10, "head_yaw": 1})),
        (2.0, _both({"arm_elev_L": -53, "arm_swing_L": 26, "elbow_L": 96, "arm_twist_L": 26, "head_yaw": -1, "head_pitch": 2})),
        (4.0, _both({"arm_elev_L": -56, "arm_swing_L": 22, "elbow_L": 90, "arm_twist_L": 22, "head_yaw": 2, "head_pitch": 0})),
    ])
    add("idle_confident", "ایستادنِ مطمئن (دست به کمر)", "Confident idle, hands on hips", "idle", ["مطمئن", "دست به کمر", "حلقه"], 6.0, True, [
        (0.0, _both({"arm_elev_L": -42, "arm_swing_L": -14, "elbow_L": 100, "arm_twist_L": 80, "hand_yaw_L": 10, "head_pitch": -2, "sp_pitch": -1.5})),
        (3.0, _both({"arm_elev_L": -40, "arm_swing_L": -12, "elbow_L": 102, "arm_twist_L": 82, "head_pitch": -1, "head_yaw": 4})),
    ])
    add("idle_arms_crossed", "ایستادن با دست به سینه", "Arms crossed idle", "idle", ["دست به سینه", "حلقه"], 6.0, True, [
        (0.0, {"arm_elev_L": -48, "arm_swing_L": 62, "elbow_L": 128, "arm_twist_L": 40, "arm_elev_R": -44, "arm_swing_R": 70, "elbow_R": 128,
               "arm_twist_R": 40, "head_yaw": 3}),
        (3.0, {"arm_elev_L": -47, "arm_swing_L": 60, "elbow_L": 130, "arm_twist_L": 38, "arm_elev_R": -43, "arm_swing_R": 68, "elbow_R": 130,
               "arm_twist_R": 38, "head_yaw": -3, "head_pitch": 2}),
    ])
    add("look_around", "نگاه به اطراف", "Look around", "idle", ["نگاه", "اطراف"], 5.0, True, [
        (0.0, {"head_yaw": 0}), (1.0, {"head_yaw": 32, "sp_yaw": 5, "head_pitch": -2}), (2.0, {"head_yaw": 32, "sp_yaw": 5}),
        (3.0, {"head_yaw": -34, "sp_yaw": -6, "head_pitch": -2}), (4.0, {"head_yaw": -34, "sp_yaw": -6}),
    ])
    # ── سخن‌گفتن (حلقه‌های مجری)
    talk_base = {"arm_elev_L": -60, "arm_swing_L": 20, "elbow_L": 72, "arm_twist_L": -16}
    add("talk_open_palms", "سخن‌گفتن — کفِ دستِ باز", "Talking, open palms", "talk", ["مجری", "سخن", "حلقه", "دست‌های باز"], 6.0, True, [
        (0.0, _both(talk_base)),
        (0.9, _both({"arm_elev_L": -40, "arm_swing_L": 30, "elbow_L": 64, "arm_twist_L": -30, "hand_roll_L": -12, "head_pitch": 3, "sp_pitch": 2})),
        (1.6, _both({"arm_elev_L": -54, "arm_swing_L": 24, "elbow_L": 70, "arm_twist_L": -20, "head_yaw": 4})),
        (3.0, {**talk_base, "arm_elev_R": -38, "arm_swing_R": 30, "elbow_R": 64, "arm_twist_R": -32, "arm_elev_L": -58, "head_yaw": -4, "head_pitch": 2}),
        (3.8, _both({"arm_elev_L": -58, "arm_swing_L": 22, "elbow_L": 70, "arm_twist_L": -18, "head_yaw": -2})),
        (4.8, _both({"arm_elev_L": -40, "arm_swing_L": 30, "elbow_L": 64, "arm_twist_L": -28, "head_pitch": 3, "sp_pitch": 2})),
    ])
    add("talk_beat", "سخن‌گفتن — تکیهٔ ضربه‌ای", "Talking, beat gestures", "talk", ["مجری", "سخن", "تکیه", "حلقه"], 5.0, True, [
        (0.0, {"arm_elev_R": -52, "arm_swing_R": 40, "elbow_R": 82, "arm_twist_R": 28, "arm_elev_L": -60, "arm_swing_L": 24, "elbow_L": 52}),
        (0.6, {"arm_elev_R": -28, "arm_swing_R": 52, "elbow_R": 98, "arm_twist_R": 34, "head_pitch": 4, "sp_pitch": 2.5}),
        (0.85, {"arm_elev_R": -46, "arm_swing_R": 44, "elbow_R": 84, "arm_twist_R": 30, "head_pitch": 0}),
        (2.2, {"arm_elev_R": -30, "arm_swing_R": 54, "elbow_R": 100, "arm_twist_R": 36, "head_pitch": 4, "head_yaw": 4, "sp_pitch": 2.5}),
        (2.5, {"arm_elev_R": -48, "arm_swing_R": 42, "elbow_R": 82, "arm_twist_R": 30, "head_pitch": 0}),
        (3.6, {"arm_elev_R": -26, "arm_swing_R": 56, "elbow_R": 102, "arm_twist_R": 38, "arm_elev_L": -48, "arm_swing_L": 38, "elbow_L": 80,
               "head_pitch": 5, "sp_pitch": 3}),
        (4.0, {"arm_elev_R": -50, "arm_swing_R": 40, "elbow_R": 80, "arm_twist_R": 28, "arm_elev_L": -58, "arm_swing_L": 26, "elbow_L": 54, "head_pitch": 0}),
    ])
    add("talk_explain", "سخن‌گفتن — توضیح با دو دست", "Talking, explaining", "talk", ["مجری", "توضیح", "حلقه"], 6.0, True, [
        (0.0, _both({"arm_elev_L": -54, "arm_swing_L": 36, "elbow_L": 80, "arm_twist_L": 20})),
        (1.2, _both({"arm_elev_L": -24, "arm_swing_L": 58, "elbow_L": 70, "arm_twist_L": 52, "hand_pitch_L": 6, "sp_pitch": 3, "head_pitch": 3})),
        (2.2, _both({"arm_elev_L": -20, "arm_swing_L": 52, "elbow_L": 64, "arm_twist_L": 56, "sp_pitch": 2, "head_yaw": 4})),
        (3.4, _both({"arm_elev_L": -50, "arm_swing_L": 40, "elbow_L": 84, "arm_twist_L": 24, "head_yaw": -3})),
        (4.6, _both({"arm_elev_L": -34, "arm_swing_L": 46, "elbow_L": 100, "arm_twist_L": 40, "sp_pitch": 2, "head_pitch": 2})),
    ])
    # ── اشاره‌ها و تعارف
    add("wave_hello", "دست تکان دادن (سلام)", "Wave hello", "gesture", ["سلام", "دست تکان", "تعارف"], 3.1, False, [
        (0.0, {}), (0.65, {"arm_elev_R": 38, "arm_swing_R": 14, "elbow_R": 70, "arm_twist_R": 80, "head_roll": 4, "head_pitch": -3}),
        (0.95, {"arm_elev_R": 56, "arm_swing_R": 12, "elbow_R": 96, "arm_twist_R": 84, "hand_yaw_R": 18, "head_roll": 5}),
        (1.2, {"arm_elev_R": 56, "arm_swing_R": 12, "elbow_R": 70, "arm_twist_R": 84, "hand_yaw_R": -18}),
        (1.45, {"arm_elev_R": 56, "arm_swing_R": 12, "elbow_R": 96, "arm_twist_R": 84, "hand_yaw_R": 18}),
        (1.7, {"arm_elev_R": 56, "arm_swing_R": 12, "elbow_R": 70, "arm_twist_R": 84, "hand_yaw_R": -18}),
        (1.95, {"arm_elev_R": 54, "arm_swing_R": 12, "elbow_R": 92, "arm_twist_R": 84, "hand_yaw_R": 12}),
        (2.65, {"arm_elev_R": 0, "arm_swing_R": 20, "elbow_R": 50, "arm_twist_R": 30}),
    ])
    add("wave_both", "دست تکان دادنِ دو دست", "Wave with both hands", "gesture", ["سلام", "دو دست", "شاد"], 2.8, False, [
        (0.0, {}), (0.5, _both({"arm_elev_L": 46, "arm_swing_L": 10, "elbow_L": 80, "arm_twist_L": 80, "head_pitch": -4, "sp_pitch": -2})),
        (0.9, _both({"arm_elev_L": 60, "arm_swing_L": 8, "elbow_L": 100, "arm_twist_L": 84, "hand_yaw_L": 16})),
        (1.2, _both({"arm_elev_L": 60, "elbow_L": 70, "hand_yaw_L": -16})), (1.5, _both({"arm_elev_L": 60, "elbow_L": 100, "hand_yaw_L": 16})),
        (1.8, _both({"arm_elev_L": 58, "elbow_L": 72, "hand_yaw_L": -16})), (2.4, _both({"arm_elev_L": -20, "elbow_L": 40})),
    ])
    add("point_forward", "اشاره به جلو (دوربین)", "Point forward", "gesture", ["اشاره", "جلو"], 2.6, False, [
        (0.0, {}), (0.5, {"arm_elev_R": -10, "arm_swing_R": 74, "elbow_R": 30, "arm_twist_R": 10, "head_pitch": 2, "sp_pitch": 3}),
        (0.8, {"arm_elev_R": 6, "arm_swing_R": 84, "elbow_R": 8, "arm_twist_R": 0, "sp_pitch": 4, "head_pitch": 1}),
        (1.9, {"arm_elev_R": 6, "arm_swing_R": 84, "elbow_R": 8, "arm_twist_R": 0, "sp_pitch": 4}),
        (2.4, {"arm_elev_R": -60, "arm_swing_R": 20, "elbow_R": 30}),
    ])
    add("point_side_left", "اشاره به سمتِ چپ (کنارِ مجری)", "Point to the side", "gesture", ["اشاره", "کنار"], 2.6, False, [
        (0.0, {}), (0.6, {"arm_elev_L": 0, "arm_swing_L": 18, "elbow_L": 14, "arm_twist_L": 34, "head_yaw": 24, "sp_yaw": 8}),
        (1.8, {"arm_elev_L": 4, "arm_swing_L": 16, "elbow_L": 10, "arm_twist_L": 34, "head_yaw": 24, "sp_yaw": 8}),
        (2.4, {"arm_elev_L": -60, "elbow_L": 30}),
    ])
    add("point_up", "اشاره به بالا", "Point up", "gesture", ["اشاره", "نکته"], 2.6, False, [
        (0.0, {}), (0.6, {"arm_elev_R": 40, "arm_swing_R": 20, "elbow_R": 70, "arm_twist_R": 40, "head_pitch": -6}),
        (0.9, {"arm_elev_R": 78, "arm_swing_R": 18, "elbow_R": 20, "arm_twist_R": 20, "head_pitch": -6, "sp_pitch": -3}),
        (1.9, {"arm_elev_R": 78, "arm_swing_R": 18, "elbow_R": 20, "arm_twist_R": 20, "head_pitch": -4}),
        (2.4, {"arm_elev_R": -50, "elbow_R": 40}),
    ])
    add("present_left", "معرفی با کفِ دست (به چپ)", "Present with open palm (left)", "present", ["معرفی محصول", "کفِ دست", "کنار"], 3.0, False, [
        (0.0, {}), (0.7, {"arm_elev_L": -26, "arm_swing_L": 34, "elbow_L": 62, "arm_twist_L": -30, "hand_roll_L": -12, "head_yaw": 14, "sp_yaw": 6}),
        (1.2, {"arm_elev_L": -8, "arm_swing_L": 26, "elbow_L": 36, "arm_twist_L": -28, "hand_roll_L": -8, "head_yaw": 18, "sp_yaw": 10}),
        (2.2, {"arm_elev_L": -10, "arm_swing_L": 26, "elbow_L": 38, "arm_twist_L": -28, "head_yaw": 18, "sp_yaw": 10}),
        (2.8, {"arm_elev_L": -60, "elbow_L": 30}),
    ])
    add("present_right", "معرفی با کفِ دست (به راست)", "Present with open palm (right)", "present", ["معرفی محصول", "کفِ دست", "کنار"], 3.0, False, [
        (0.0, {}), (0.7, {"arm_elev_R": -26, "arm_swing_R": 34, "elbow_R": 62, "arm_twist_R": -30, "hand_roll_R": -12, "head_yaw": -14, "sp_yaw": -6}),
        (1.2, {"arm_elev_R": -8, "arm_swing_R": 26, "elbow_R": 36, "arm_twist_R": -28, "hand_roll_R": -8, "head_yaw": -18, "sp_yaw": -10}),
        (2.2, {"arm_elev_R": -10, "arm_swing_R": 26, "elbow_R": 38, "arm_twist_R": -28, "head_yaw": -18, "sp_yaw": -10}),
        (2.8, {"arm_elev_R": -60, "elbow_R": 30}),
    ])
    add("present_hold_item", "نگه‌داشتنِ محصول جلوی سینه", "Hold product at chest", "present", ["معرفی محصول", "نگه‌داشتن", "دو دست"], 3.4, False, [
        (0.0, {}), (0.9, _both({"arm_elev_L": -40, "arm_swing_L": 22, "elbow_L": 92, "arm_twist_L": 14, "hand_pitch_L": 8, "head_pitch": 5, "sp_pitch": 3})),
        (2.6, _both({"arm_elev_L": -38, "arm_swing_L": 24, "elbow_L": 90, "arm_twist_L": 16, "head_pitch": 3, "head_yaw": 3, "sp_pitch": 2})),
        (3.2, {}),
    ])
    add("present_show_item", "بالا بردنِ محصول برای نشان‌دادن", "Raise product to show", "present", ["معرفی محصول", "نشان‌دادن", "دو دست"], 3.6, False, [
        (0.0, {}), (0.8, _both({"arm_elev_L": -40, "arm_swing_L": 22, "elbow_L": 96, "arm_twist_L": 14, "head_pitch": 4})),
        (1.6, _both({"arm_elev_L": 2, "arm_swing_L": 30, "elbow_L": 70, "arm_twist_L": 12, "sp_pitch": -2, "head_pitch": -2})),
        (2.8, _both({"arm_elev_L": 4, "arm_swing_L": 30, "elbow_L": 68, "arm_twist_L": 12, "head_yaw": 3})),
        (3.4, {}),
    ])
    add("welcome_open_arms", "خوش‌آمدگویی با بازوان باز", "Welcome, open arms", "gesture", ["خوش‌آمد", "بازوان باز", "تعارف"], 3.4, False, [
        (0.0, {}), (0.9, _both({"arm_elev_L": 14, "arm_swing_L": 16, "elbow_L": 40, "arm_twist_L": -28, "sp_pitch": -3, "head_pitch": -3})),
        (2.6, _both({"arm_elev_L": 18, "arm_swing_L": 16, "elbow_L": 36, "arm_twist_L": -28, "sp_pitch": -3, "head_yaw": 3})), (3.2, {}),
    ])
    add("hand_on_chest", "دست روی سینه (صمیمیت/تشکر)", "Hand on chest", "gesture", ["تشکر", "صمیمی", "دست روی سینه"], 3.2, False, [
        (0.0, {}), (0.8, {"arm_elev_R": -40, "arm_swing_R": 66, "elbow_R": 118, "arm_twist_R": 40, "head_pitch": 6, "head_roll": -4, "sp_pitch": 3}),
        (2.4, {"arm_elev_R": -38, "arm_swing_R": 68, "elbow_R": 120, "arm_twist_R": 40, "head_pitch": 8, "head_roll": -4, "sp_pitch": 4}), (3.0, {}),
    ])
    add("thumbs_up", "شستِ بالا", "Thumbs up", "gesture", ["تأیید", "عالی"], 2.6, False, [
        (0.0, {}), (0.6, {"arm_elev_R": -26, "arm_swing_R": 34, "elbow_R": 92, "arm_twist_R": -8, "hand_roll_R": 60, "head_pitch": -2}),
        (1.8, {"arm_elev_R": -24, "arm_swing_R": 36, "elbow_R": 90, "arm_twist_R": -8, "hand_roll_R": 60, "head_pitch": 2, "head_roll": 3}), (2.4, {}),
    ])
    add("stop_hand", "ایست (کفِ دستِ رو به جلو)", "Stop hand", "gesture", ["ایست", "هشدار"], 2.6, False, [
        (0.0, {}), (0.5, {"arm_elev_R": 8, "arm_swing_R": 70, "elbow_R": 80, "arm_twist_R": 90, "hand_pitch_R": -10}),
        (1.8, {"arm_elev_R": 10, "arm_swing_R": 70, "elbow_R": 76, "arm_twist_R": 90, "head_pitch": 2}), (2.4, {}),
    ])
    add("come_here", "دعوت (بیا جلو)", "Beckon", "gesture", ["دعوت", "بیا"], 3.0, False, [
        (0.0, {}), (0.5, {"arm_elev_R": -8, "arm_swing_R": 60, "elbow_R": 40, "arm_twist_R": -30}),
        (0.9, {"arm_elev_R": -8, "arm_swing_R": 60, "elbow_R": 78, "arm_twist_R": -30, "hand_pitch_R": 30}),
        (1.3, {"arm_elev_R": -8, "arm_swing_R": 60, "elbow_R": 40, "arm_twist_R": -30}), (1.7, {"arm_elev_R": -8, "arm_swing_R": 60, "elbow_R": 78, "arm_twist_R": -30}),
        (2.6, {}),
    ])
    add("nod_yes", "تکان‌دادنِ سر (بله)", "Nod yes", "emotion", ["بله", "تأیید"], 2.0, False, [
        (0.0, {}), (0.3, {"head_pitch": 14}), (0.6, {"head_pitch": -3}), (0.9, {"head_pitch": 12}), (1.2, {"head_pitch": -2}), (1.8, {}),
    ])
    add("shake_no", "تکان‌دادنِ سر (نه)", "Shake no", "emotion", ["نه", "رد"], 2.2, False, [
        (0.0, {}), (0.3, {"head_yaw": 18}), (0.6, {"head_yaw": -18}), (0.9, {"head_yaw": 16}), (1.2, {"head_yaw": -14}), (1.5, {"head_yaw": 4}), (2.0, {}),
    ])
    add("shrug", "بالا انداختنِ شانه (نمی‌دانم)", "Shrug", "emotion", ["نمی‌دانم", "شانه"], 2.8, False, [
        (0.0, {}), (0.5, _both({"shrug_L": 18, "arm_elev_L": -55, "elbow_L": 80, "arm_twist_L": -34, "arm_swing_L": 14, "head_roll": 6, "head_pitch": 2})),
        (1.8, _both({"shrug_L": 16, "arm_elev_L": -55, "elbow_L": 82, "arm_twist_L": -36, "arm_swing_L": 14, "head_roll": 5})), (2.5, {}),
    ])
    add("think_chin", "فکرکردن (دست روی چانه)", "Thinking, hand on chin", "emotion", ["فکر", "چانه"], 4.0, True, [
        (0.0, {"arm_elev_R": -30, "arm_swing_R": 70, "elbow_R": 132, "arm_twist_R": 30, "head_roll": -5, "head_pitch": 4, "head_yaw": 6,
               "arm_elev_L": -40, "arm_swing_L": 40, "elbow_L": 100, "arm_twist_L": 30}),
        (2.0, {"arm_elev_R": -28, "arm_swing_R": 72, "elbow_R": 136, "arm_twist_R": 30, "head_roll": -6, "head_pitch": 6, "head_yaw": 10,
               "arm_elev_L": -40, "arm_swing_L": 42, "elbow_L": 102, "arm_twist_L": 30}),
    ])
    add("bow_greet", "تعظیم/احترام", "Polite bow", "gesture", ["احترام", "تعظیم", "سلام"], 3.0, False, [
        (0.0, {}), (0.4, _both({"arm_swing_L": 20, "elbow_L": 30, "arm_elev_L": -60})),
        (1.1, {**_both({"arm_swing_L": 24, "elbow_L": 36, "arm_elev_L": -58}), "sp_pitch": 28, "head_pitch": 12, "hip_dz": 0.04}),
        (1.6, {**_both({"arm_swing_L": 24, "elbow_L": 36, "arm_elev_L": -58}), "sp_pitch": 28, "head_pitch": 12, "hip_dz": 0.04}), (2.6, {}),
    ])
    add("clap", "کف‌زدن", "Clap", "gesture", ["تشویق", "کف"], 3.0, True, [
        (0.0, _both({"arm_elev_L": -36, "arm_swing_L": 30, "elbow_L": 96, "arm_twist_L": 38, "hand_yaw_L": 12, "head_pitch": 3})),
        (0.25, _both({"arm_elev_L": -40, "arm_swing_L": 38, "elbow_L": 102, "arm_twist_L": 44, "hand_yaw_L": -4})),
        (0.5, _both({"arm_elev_L": -36, "arm_swing_L": 30, "elbow_L": 96, "arm_twist_L": 38, "hand_yaw_L": 12})),
        (0.75, _both({"arm_elev_L": -40, "arm_swing_L": 38, "elbow_L": 102, "arm_twist_L": 44, "hand_yaw_L": -4})),
    ])
    add("cheer_arms_up", "شادیِ پیروزی (دست‌ها بالا)", "Cheer, arms up", "emotion", ["شادی", "پیروزی", "جشن"], 3.0, False, [
        (0.0, {}), (0.5, {**_both({"arm_elev_L": 20, "arm_swing_L": 14, "elbow_L": 50}), "sp_pitch": -4, "head_pitch": -8, "hip_dy": -0.05}),
        (0.9, {**_both({"arm_elev_L": 74, "arm_swing_L": 10, "elbow_L": 12, "arm_twist_L": 40}), "sp_pitch": -6, "head_pitch": -10, "hip_dy": 0.03}),
        (2.0, {**_both({"arm_elev_L": 72, "arm_swing_L": 10, "elbow_L": 14, "arm_twist_L": 40}), "sp_pitch": -5, "head_pitch": -8}), (2.7, {}),
    ])
    add("sad_slump", "غم/بی‌حالی", "Sad slump", "emotion", ["غم", "خسته", "حلقه"], 5.0, True, [
        (0.0, {"sp_pitch": 12, "head_pitch": 16, "arm_elev_L": -84, "arm_elev_R": -84, "arm_swing_L": 2, "arm_swing_R": 2, "hip_dy": -0.015, "shrug_L": -6, "shrug_R": -6}),
        (2.5, {"sp_pitch": 14, "head_pitch": 20, "head_yaw": -4, "arm_elev_L": -84, "arm_elev_R": -84, "hip_dy": -0.02, "shrug_L": -6, "shrug_R": -6}),
    ])
    add("excited_bounce", "هیجانِ شاد (جست‌وخیز)", "Excited bounce", "emotion", ["هیجان", "شادی", "حلقه"], 2.0, True, [
        (0.0, {**_both({"arm_elev_L": -50, "elbow_L": 70, "arm_swing_L": 36, "arm_twist_L": 30}), "hip_dy": -0.03, "sp_pitch": 3}),
        (0.5, {**_both({"arm_elev_L": -40, "elbow_L": 74, "arm_swing_L": 40, "arm_twist_L": 30}), "hip_dy": 0.015, "sp_pitch": -2, "head_pitch": -3}),
        (1.0, {**_both({"arm_elev_L": -50, "elbow_L": 70, "arm_swing_L": 36, "arm_twist_L": 30}), "hip_dy": -0.03, "sp_pitch": 3}),
        (1.5, {**_both({"arm_elev_L": -40, "elbow_L": 74, "arm_swing_L": 40, "arm_twist_L": 30}), "hip_dy": 0.015, "sp_pitch": -2, "head_pitch": -3}),
    ])
    return C


LIBRARY = _clips()
LICENSE = "NM-Original"


def make(cid, fps=FPS):
    """کلیپِ تعریف‌شده را می‌سازد. خروجی: (rot (n,22,4)، root (n,3)، تعریف dict)."""
    c = LIBRARY[cid]
    rot, root = build(c["keys"], c["duration"], fps=fps, loop=c["loop"])
    return rot, root, c
