"""اسکلتِ مشترکِ «NM-H22» — ۲۲ استخوانِ انسان‌نما با نامِ استانداردِ VRM Humanoid.

همهٔ کلیپ‌های کتابخانه روی همین اسکلت نگه‌داری می‌شوند؛ هر منبع (BVH، glTF، FBX، Blender) به آن «بازهدف‌گیری» می‌شود و
هر مدل (VRM، Mixamo‌مانند، R15 رُبلاکس…) از آن بازهدف‌گیری می‌شود. قرارداد (همانِ VRM «normalized humanoid»):

  * حالتِ استراحت = ژستِ T؛ همهٔ چرخش‌های محلیِ استراحت «همانی»اند؛ پس چرخشِ ذخیره‌شدهٔ هر استخوان یعنی
    «چقدر از ژستِ T دور شده».
  * یکاها متر؛ Y بالا؛ شخصیت رو به +Z؛ چپِ شخصیت +X (راست‌دست: X×Y=Z)؛ قدِ استاندارد ≈ ۱٫۷ متر.
  * ریشه = hips؛ تنها استخوانی که جابه‌جایی (translation) دارد.

نمادهای اصلی: BONES، INDEX، PARENT، REST_OFFSET، REST_DIR، END_OFFSET، fk، rest_positions، mirror_name،
mirror_clip_arrays، HIPS_HEIGHT، ANKLE_HEIGHT.
"""
from __future__ import annotations

import numpy as np

from . import quat as Q

NAME = "nmh22"

#: ترتیبِ ثابتِ استخوان‌ها (والد همیشه پیش از فرزند می‌آید)
BONES = [
    "hips", "spine", "chest", "upperChest", "neck", "head",
    "leftShoulder", "leftUpperArm", "leftLowerArm", "leftHand",
    "rightShoulder", "rightUpperArm", "rightLowerArm", "rightHand",
    "leftUpperLeg", "leftLowerLeg", "leftFoot", "leftToes",
    "rightUpperLeg", "rightLowerLeg", "rightFoot", "rightToes",
]
INDEX = {n: i for i, n in enumerate(BONES)}
NB = len(BONES)

_PARENT_NAMES = {
    "hips": None, "spine": "hips", "chest": "spine", "upperChest": "chest", "neck": "upperChest", "head": "neck",
    "leftShoulder": "upperChest", "leftUpperArm": "leftShoulder", "leftLowerArm": "leftUpperArm", "leftHand": "leftLowerArm",
    "rightShoulder": "upperChest", "rightUpperArm": "rightShoulder", "rightLowerArm": "rightUpperArm", "rightHand": "rightLowerArm",
    "leftUpperLeg": "hips", "leftLowerLeg": "leftUpperLeg", "leftFoot": "leftLowerLeg", "leftToes": "leftFoot",
    "rightUpperLeg": "hips", "rightLowerLeg": "rightUpperLeg", "rightFoot": "rightLowerLeg", "rightToes": "rightFoot",
}
#: PARENT[i] = نمایهٔ والد (−۱ برای ریشه)
PARENT = [(-1 if _PARENT_NAMES[n] is None else INDEX[_PARENT_NAMES[n]]) for n in BONES]

HIPS_HEIGHT = 0.95      # ارتفاعِ لگن در ژستِ T (متر)
ANKLE_HEIGHT = 0.07     # ارتفاعِ قوزک از زمین در ژستِ T

# جابه‌جاییِ استراحتِ هر استخوان نسبت به والد (متر). چپ = +X.
_REST = {
    "hips": (0.0, HIPS_HEIGHT, 0.0),
    "spine": (0.0, 0.10, 0.0), "chest": (0.0, 0.12, 0.0), "upperChest": (0.0, 0.12, 0.0),
    "neck": (0.0, 0.14, 0.0), "head": (0.0, 0.10, 0.0),
    "leftShoulder": (0.03, 0.10, 0.0), "leftUpperArm": (0.12, 0.0, 0.0),
    "leftLowerArm": (0.28, 0.0, 0.0), "leftHand": (0.26, 0.0, 0.0),
    "rightShoulder": (-0.03, 0.10, 0.0), "rightUpperArm": (-0.12, 0.0, 0.0),
    "rightLowerArm": (-0.28, 0.0, 0.0), "rightHand": (-0.26, 0.0, 0.0),
    "leftUpperLeg": (0.09, -0.04, 0.0), "leftLowerLeg": (0.0, -0.42, 0.0),
    "leftFoot": (0.0, -0.42, 0.0), "leftToes": (0.0, -0.04, 0.14),
    "rightUpperLeg": (-0.09, -0.04, 0.0), "rightLowerLeg": (0.0, -0.42, 0.0),
    "rightFoot": (0.0, -0.42, 0.0), "rightToes": (0.0, -0.04, 0.14),
}
REST_OFFSET = np.array([_REST[n] for n in BONES], dtype=np.float64)

#: انتهای استخوان‌های بی‌فرزند (نقطهٔ پایانِ استخوان، برای جهتِ استخوان)
END_OFFSET = {
    "head": (0.0, 0.20, 0.0), "leftHand": (0.09, 0.0, 0.0), "rightHand": (-0.09, 0.0, 0.0),
    "leftToes": (0.0, 0.0, 0.07), "rightToes": (0.0, 0.0, 0.07),
}

#: استخوانِ «جهت‌دهنده»: جهتِ استخوان از خودش به این فرزند است (None ⇒ از END_OFFSET)
_DIR_CHILD = {
    "hips": "spine", "spine": "chest", "chest": "upperChest", "upperChest": "neck", "neck": "head",
    "leftShoulder": "leftUpperArm", "leftUpperArm": "leftLowerArm", "leftLowerArm": "leftHand",
    "rightShoulder": "rightUpperArm", "rightUpperArm": "rightLowerArm", "rightLowerArm": "rightHand",
    "leftUpperLeg": "leftLowerLeg", "leftLowerLeg": "leftFoot", "leftFoot": "leftToes",
    "rightUpperLeg": "rightLowerLeg", "rightLowerLeg": "rightFoot", "rightFoot": "rightToes",
}


def rest_positions():
    """جای مفصل‌ها در ژستِ استراحت (جهانی، متر). خروجی: آرایهٔ (22, 3)."""
    pos = np.zeros((NB, 3))
    for i in range(NB):
        p = PARENT[i]
        pos[i] = REST_OFFSET[i] + (pos[p] if p >= 0 else 0.0)
    return pos


REST_POS = rest_positions()


def _bone_dir(name):
    """جهتِ یکهٔ استخوان در استراحت (از مفصلِ خودش به فرزندِ جهت‌دهنده یا به نقطهٔ پایانی)."""
    i = INDEX[name]
    child = _DIR_CHILD.get(name)
    v = (REST_POS[INDEX[child]] - REST_POS[i]) if child else np.array(END_OFFSET[name])
    return v / np.linalg.norm(v)


#: REST_DIR[i] = جهتِ یکهٔ استخوانِ i در استراحت
REST_DIR = np.array([_bone_dir(n) for n in BONES])

#: طولِ استخوان‌ها (به فرزندِ جهت‌دهنده یا END_OFFSET) برای IK و مقیاس
BONE_LEN = np.array([
    (np.linalg.norm(REST_POS[INDEX[_DIR_CHILD[n]]] - REST_POS[INDEX[n]]) if n in _DIR_CHILD else np.linalg.norm(END_OFFSET[n]))
    for n in BONES])

LEG_LENGTH = float(BONE_LEN[INDEX["leftUpperLeg"]] + BONE_LEN[INDEX["leftLowerLeg"]])
HEIGHT = float(REST_POS[INDEX["head"]][1] + END_OFFSET["head"][1])


def mirror_name(name):
    """نامِ استخوانِ قرینه (left↔right). ورودی: str؛ خروجی: str."""
    if name.startswith("left"):
        return "right" + name[4:]
    if name.startswith("right"):
        return "left" + name[5:]
    return name


MIRROR_INDEX = np.array([INDEX[mirror_name(n)] for n in BONES])


def fk(rot, root=None):
    """سینماتیکِ مستقیم روی اسکلتِ NM-H22.

    ورودی: rot (فریم، ۲۲، ۴) چرخشِ محلیِ هر استخوان؛ root (فریم، ۳) جابه‌جاییِ لگن (متر؛ پیش‌فرض = جای استراحت).
    خروجی: (global_rot (فریم، ۲۲، ۴)، global_pos (فریم، ۲۲، ۳)).
    """
    rot = np.asarray(rot, dtype=np.float64)
    n = rot.shape[0]
    grot = np.empty_like(rot)
    gpos = np.empty((n, NB, 3))
    for i in range(NB):
        p = PARENT[i]
        if p < 0:
            grot[:, i] = rot[:, i]
            gpos[:, i] = (np.asarray(root) if root is not None else REST_OFFSET[i])
        else:
            grot[:, i] = Q.mul(grot[:, p], rot[:, i])
            gpos[:, i] = gpos[:, p] + Q.rotate(grot[:, p], np.broadcast_to(REST_OFFSET[i], (n, 3)))
    return grot, gpos


def rest_rotations(n=1):
    """چرخش‌های محلیِ ژستِ T (همه همانی). خروجی: (n, 22, 4)."""
    return Q.identity((n, NB))


def mirror_arrays(rot, root):
    """قرینه‌سازیِ چپ↔راستِ یک کلیپ (صفحهٔ x=0).

    در اسکلتی که استراحتش حولِ x=0 متقارن است، قرینه‌سازی = جابه‌جاییِ استخوان‌های چپ/راست و
    (qx, qy, qz, qw) ⇒ (qx, −qy, −qz, qw) و x ریشه ⇒ −x. ورودی: rot (n,22,4)، root (n,3)؛ خروجی: دوتایی همان شکل‌ها.
    """
    rot = np.asarray(rot)[:, MIRROR_INDEX].copy()
    rot[..., 1] *= -1.0
    rot[..., 2] *= -1.0
    root = np.asarray(root).copy()
    root[:, 0] *= -1.0
    return rot, root
