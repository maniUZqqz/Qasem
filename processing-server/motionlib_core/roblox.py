"""رُبلاکس: نگاشتِ NM-H22 ⇒ R15، محدودیت‌های وارد کردن و اعتبارسنجیِ مدل.

R15 پانزده قطعه دارد (Head، UpperTorso، LowerTorso، بازوها/ساعدها/دست‌ها، رانها/ساق‌ها/پاها) و «ترقوه»، «گردن» و «پنجه» ندارد؛ پس
چند استخوانِ NM-H22 با ضربِ چرخش‌های محلی در هم ادغام می‌شوند. ریشهٔ R15 («HumanoidRootPart» و حرکتِ LowerTorso) جدا ست.
یکا: ۱ استاد (stud) = ۰٫۲۸ متر؛ برای آواتارِ انسان‌نما قدِ ≈ ۵٫۵ استاد (``DEFAULT_HEIGHT_STUDS``) پیشنهاد می‌شود.

⚠ مقدارهای حدّ (مثلاً ۲۱٬۸۴۴ مثلث برای یک MeshPart) بر پایهٔ مستنداتِ رُبلاکس‌اند و ممکن است عوض شوند؛ همه در ``LIMITS`` تعریف شده‌اند
و آزمونِ نهاییِ ورود در Roblox Studio باید دستی انجام شود (این سرور Studio ندارد).

نمادهای اصلی: R15_BONES، R15_PARENT، nmh22_to_r15، LIMITS، check_limits، STUD_M، DEFAULT_HEIGHT_STUDS.
"""
from __future__ import annotations

import numpy as np

from . import quat as Q
from . import skeleton as S

STUD_M = 0.28
DEFAULT_HEIGHT_STUDS = 5.5

R15_BONES = ["LowerTorso", "UpperTorso", "Head", "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm", "RightLowerArm", "RightHand",
             "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "RightUpperLeg", "RightLowerLeg", "RightFoot"]
R15_PARENT = {"LowerTorso": None, "UpperTorso": "LowerTorso", "Head": "UpperTorso", "LeftUpperArm": "UpperTorso", "LeftLowerArm": "LeftUpperArm",
              "LeftHand": "LeftLowerArm", "RightUpperArm": "UpperTorso", "RightLowerArm": "RightUpperArm", "RightHand": "RightLowerArm",
              "LeftUpperLeg": "LowerTorso", "LeftLowerLeg": "LeftUpperLeg", "LeftFoot": "LeftLowerLeg", "RightUpperLeg": "LowerTorso",
              "RightLowerLeg": "RightUpperLeg", "RightFoot": "RightLowerLeg"}
#: هر استخوانِ R15 ⇐ زنجیرهٔ NM-H22 که ضرب می‌شود (از والد به فرزند)
R15_FROM_NMH22 = {"LowerTorso": ["hips"], "UpperTorso": ["spine", "chest", "upperChest"], "Head": ["neck", "head"],
                  "LeftUpperArm": ["leftShoulder", "leftUpperArm"], "LeftLowerArm": ["leftLowerArm"], "LeftHand": ["leftHand"],
                  "RightUpperArm": ["rightShoulder", "rightUpperArm"], "RightLowerArm": ["rightLowerArm"], "RightHand": ["rightHand"],
                  "LeftUpperLeg": ["leftUpperLeg"], "LeftLowerLeg": ["leftLowerLeg"], "LeftFoot": ["leftFoot"],
                  "RightUpperLeg": ["rightUpperLeg"], "RightLowerLeg": ["rightLowerLeg"], "RightFoot": ["rightFoot"]}

LIMITS = {
    "mesh_triangles": 21844,        # حدِّ بارگذاریِ یک MeshPart
    "avatar_body_triangles": 10000,   # پیشنهادِ بدنهٔ کاملِ آواتار (بودجهٔ عملی)
    "bones_per_vertex": 4,
    "texture_px": 1024,
    "max_bones": 60,
    "vertices": 65535,
}


def nmh22_to_r15(rot, root, height_studs=DEFAULT_HEIGHT_STUDS):
    """چرخش‌های NM-H22 را به R15 تبدیل می‌کند.

    ورودی: rot (f,22,4)، root (f,3) متر؛ height_studs قدِ مقصد به استاد.
    خروجی: dict(rot={نامِ استخوانِ R15: (f,4)}، root_studs=(f,3) جابه‌جاییِ LowerTorso نسبت به جای استراحت، به استاد، scale).
    """
    out = {}
    for name, chain in R15_FROM_NMH22.items():
        q = rot[:, S.INDEX[chain[0]]]
        for c in chain[1:]:
            q = Q.mul(q, rot[:, S.INDEX[c]])
        out[name] = q
    k = height_studs / S.HEIGHT
    rest = np.array([0.0, S.HIPS_HEIGHT, 0.0])
    return {"rot": out, "root_studs": (np.asarray(root) - rest) * k, "scale": k}


def check_limits(stats, height_m=None):
    """مدل (stats از gltf.summary یا Blender) را با حدِّ رُبلاکس می‌سنجد. خروجی: فهرستِ پیام‌های فارسی (خالی = مشکلی نیست)."""
    msgs = []
    tris = int(stats.get("triangles", 0))
    if tris > LIMITS["mesh_triangles"]:
        msgs.append("تعدادِ مثلث‌ها (%d) از حدِّ یک MeshPart (%d) بیشتر است؛ مدل را سبک‌تر (Decimate) یا به چند قطعه تقسیم کنید." % (tris, LIMITS["mesh_triangles"]))
    elif tris > LIMITS["avatar_body_triangles"]:
        msgs.append("تعدادِ مثلث‌ها (%d) برای آواتارِ کامل زیاد است (پیشنهاد ≤ %d)؛ برای MeshPart تکی مجاز است." % (tris, LIMITS["avatar_body_triangles"]))
    if int(stats.get("bones", 0)) > LIMITS["max_bones"]:
        msgs.append("تعدادِ استخوان‌ها (%d) از %d بیشتر است." % (stats["bones"], LIMITS["max_bones"]))
    if int(stats.get("max_texture_px", 0)) > LIMITS["texture_px"]:
        msgs.append("بزرگ‌ترین بافت %dpx است؛ برای رُبلاکس تا %dpx کوچک می‌شود." % (stats["max_texture_px"], LIMITS["texture_px"]))
    if int(stats.get("vertices", 0)) > LIMITS["vertices"]:
        msgs.append("تعدادِ رأس‌ها از %d بیشتر است." % LIMITS["vertices"])
    if height_m is not None and not (1.0 <= height_m <= 2.4):
        msgs.append("قدِ شخصیت (%.2f متر) غیرعادی است؛ پیش از خروجی مقیاس را درست کنید." % height_m)
    return msgs
