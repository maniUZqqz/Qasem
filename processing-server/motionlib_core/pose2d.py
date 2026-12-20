"""حرکتِ سه‌بعدی ⇒ ژستِ دوبعدیِ «عروسک» (شخصیتِ برند / ماسکوت / InstAI).

عروسکِ دوبعدی (mascot.engine.poses و puppetِ InstAI) ژستش مجموعه‌ای از زاویه‌های درجهٔ ساعت‌گردِ صفحه است برای شخصیتِ رو به راست:
body، head، arm_l/r، forearm_l/r، leg_l/r، shin_l/r؛ عضوِ آویزان = ۰ و زاویهٔ منفی آن را به جلو (راست) می‌برد؛ ساعد/ساق نسبت به
والدشان؛ سر و بازوها نسبت به بدن؛ پاها (ریشه) مطلق. این ماژول از FK ِ کلیپ همین زاویه‌ها را می‌سازد تا هر حرکتِ کتابخانه
(راه‌رفتن، سلام، اشاره…) روی همان عروسک پخش شود؛ نتیجه طبیعی است چون از داده‌ی واقعیِ حرکت می‌آید نه از دو ژستِ دستی.

نمادهای اصلی: frame_pose، sequence_poses، PX_PER_METER، PART_NAMES.
"""
from __future__ import annotations

import numpy as np

from . import quat as Q
from . import skeleton as S

PX_PER_METER = 460.0      # بومِ ۶۰۰×۹۰۰ ماسکوت: قدِ ≈ ۱٫۷۳ متر ⇒ ≈ ۸۰۰ پیکسل
PART_NAMES = ("body", "head", "arm_l", "forearm_l", "arm_r", "forearm_r", "leg_l", "shin_l", "leg_r", "shin_r")


def _ang(v, yaw):
    """زاویهٔ ساعت‌گردِ جهتِ v (n,3) از «پایین» روی صفحهٔ نما. yaw: چرخشِ نما حولِ Y (۰ = نیم‌رخ، شخصیت رو به راستِ تصویر)."""
    q = Q.from_axis_angle(np.broadcast_to([0.0, 1, 0], v.shape), np.radians(yaw))
    w = Q.rotate(q, v)
    sx, up = w[:, 2], w[:, 1]
    return np.degrees(np.arctan2(-sx, -up))


def _wrap(a):
    """زاویه را به (−۱۸۰، ۱۸۰] می‌برد."""
    return (a + 180.0) % 360.0 - 180.0


def frame_pose(rot, root, yaw=0.0, px=PX_PER_METER):
    """ژستِ دوبعدیِ همهٔ فریم‌ها: فهرستِ dict (برای هر فریم) {part: {rot, dx?, dy?}}؛ زاویه‌ها درجه، dx/dy پیکسل.

    ورودی: rot (f,22,4)، root (f,3)؛ yaw: زاویهٔ نما (۰ = نیم‌رخ)؛ px = پیکسل بر متر. dy>0 = پایین‌آمدنِ بدن (مثلِ ژست‌های ماسکوت).
    """
    _, g = S.fk(rot, root)
    ix = S.INDEX
    # تنه و سر «رو به بالا»ند؛ زاویه‌شان نسبت به بالا (۱۸۰ − زاویه از پایین)، به‌طوری‌که خمِ رو به جلو (راست) مثبت نباشد: ساعت‌گرد از بالا = رو به راست
    body = _wrap(_ang(g[:, ix["neck"]] - g[:, ix["hips"]], yaw) - 180.0)
    head_abs = _wrap(_ang(g[:, ix["head"]] - g[:, ix["neck"]], yaw) - 180.0)
    parts = {"body": body, "head": _wrap(head_abs - body)}
    for s, side in (("l", "left"), ("r", "right")):
        a = _ang(g[:, ix[side + "LowerArm"]] - g[:, ix[side + "UpperArm"]], yaw)
        fa = _ang(g[:, ix[side + "Hand"]] - g[:, ix[side + "LowerArm"]], yaw)
        lg = _ang(g[:, ix[side + "LowerLeg"]] - g[:, ix[side + "UpperLeg"]], yaw)
        sh = _ang(g[:, ix[side + "Foot"]] - g[:, ix[side + "LowerLeg"]], yaw)
        parts["arm_" + s] = _wrap(a - body)
        parts["forearm_" + s] = _wrap(fa - a)
        parts["leg_" + s] = lg
        parts["shin_" + s] = _wrap(sh - lg)
    dy = -(root[:, 1] - S.HIPS_HEIGHT) * px
    q = Q.from_axis_angle(np.broadcast_to([0.0, 1, 0], root.shape), np.radians(yaw))
    r = Q.rotate(q, root - np.array([0.0, 0.0, 0.0]))
    dx = (r[:, 2] - r[0, 2]) * px * 0.0 + 0.0           # حرکتِ رو به جلو درجا؛ فقط انحرافِ لگن نسبت به پاها مهم است
    out = []
    for i in range(rot.shape[0]):
        d = {k: {"rot": round(float(v[i]), 2)} for k, v in parts.items()}
        d["body"]["dy"] = round(float(dy[i]), 1)
        d["body"]["dx"] = round(float(dx[i]), 1)
        for leg in ("leg_l", "leg_r"):
            d[leg]["dy"] = round(float(dy[i]), 1)
        out.append(d)
    return out


def sequence_poses(rot, root, fps, fps_out=12.0, yaw=0.0, px=PX_PER_METER):
    """ژست‌های دوبعدی با نرخِ fps_out (کم‌کردنِ نرخ برای عروسک). خروجی: [{t، pose}]."""
    from . import clean
    r, p = clean.resample(rot, root, fps, fps_out)
    poses = frame_pose(r, p, yaw, px)
    return [{"t": round(i / fps_out, 4), "pose": poses[i]} for i in range(len(poses))]
