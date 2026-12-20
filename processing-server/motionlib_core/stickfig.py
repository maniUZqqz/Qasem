"""رندرِ ساده و سریعِ «آدمِ خطی» از کلیپِ NM-H22 با Pillow — برای بازبینیِ دیداری، تصویرِ بندانگشتیِ پشتیبان و تست‌ها.

بدونِ Blender و GPU کار می‌کند. نمای روبه‌رو و نیم‌رخ کنارِ هم؛ ``contact_sheet`` چند فریمِ یک کلیپ را در یک تصویر می‌چیند.

نمادهای اصلی: draw_frame، contact_sheet، BONE_LINES.
"""
from __future__ import annotations

import numpy as np

from . import skeleton as S

#: خط‌های بدنِ آدمِ خطی (جفتِ نامِ مفصل ⇒ مفصل)
BONE_LINES = [("hips", "spine"), ("spine", "chest"), ("chest", "upperChest"), ("upperChest", "neck"), ("neck", "head"),
              ("upperChest", "leftShoulder"), ("leftShoulder", "leftUpperArm"), ("leftUpperArm", "leftLowerArm"), ("leftLowerArm", "leftHand"),
              ("upperChest", "rightShoulder"), ("rightShoulder", "rightUpperArm"), ("rightUpperArm", "rightLowerArm"), ("rightLowerArm", "rightHand"),
              ("hips", "leftUpperLeg"), ("leftUpperLeg", "leftLowerLeg"), ("leftLowerLeg", "leftFoot"), ("leftFoot", "leftToes"),
              ("hips", "rightUpperLeg"), ("rightUpperLeg", "rightLowerLeg"), ("rightLowerLeg", "rightFoot"), ("rightFoot", "rightToes")]


def draw_frame(draw, gpos, ox, oy, scale, view="front", color=(30, 30, 30)):
    """یک فریم را روی draw (ImageDraw) می‌کشد. ox، oy = جای کفِ پا در تصویر؛ scale = پیکسل بر متر؛ view: front | side."""
    def pt(i):
        """جای مفصل i در تصویر."""
        p = gpos[S.INDEX[i] if isinstance(i, str) else i]
        x = p[0] if view == "front" else p[2]        # روبه‌رو: چپِ شخصیت سمتِ راستِ تصویر (دوربین روی +Z)
        return (ox + x * scale, oy - p[1] * scale)
    for a, b in BONE_LINES:
        col = (200, 60, 60) if a.startswith("left") or b.startswith("left") else ((60, 90, 200) if a.startswith("right") or b.startswith("right") else color)
        draw.line([pt(a), pt(b)], fill=col, width=3)
    hx, hy = pt("head")
    r = 0.09 * scale
    draw.ellipse([hx - r, hy - 2 * r, hx + r, hy], outline=color, width=2)


def contact_sheet(rot, root, n=8, size=150, title=None, side=True):
    """چند فریمِ یکنواخت از کلیپ را (روبه‌رو و نیم‌رخ) در یک تصویرِ PIL می‌چیند. خروجی: PIL.Image."""
    from PIL import Image, ImageDraw
    f = rot.shape[0]
    idx = np.linspace(0, f - 1, n).astype(int)
    _, gpos = S.fk(rot, root)
    rows = 2 if side else 1
    W, H = size * n, size * rows + (18 if title else 0)
    img = Image.new("RGB", (W, H), (250, 250, 250))
    d = ImageDraw.Draw(img)
    top = 18 if title else 0
    if title:
        d.text((4, 2), title, fill=(0, 0, 0))
    sc = size * 0.50 / 1.0
    for k, i in enumerate(idx):
        # مرکزِ افقیِ جابه‌جاییِ ریشه را حذف می‌کنیم تا همه در کادر بمانند
        g = gpos[i].copy()
        g[:, 0] -= g[0, 0]
        g[:, 2] -= g[0, 2]
        draw_frame(d, g, k * size + size / 2, top + size - 8, sc, "front")
        if side:
            draw_frame(d, g, k * size + size / 2, top + 2 * size - 8, sc, "side")
        d.line([(k * size, top), (k * size, H)], fill=(225, 225, 225))
    return img
