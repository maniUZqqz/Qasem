"""خواندن و نوشتنِ BVH (Biovision Hierarchy) — بدونِ هیچ وابستگی جز numpy.

خواندن: ``parse(text)`` ⇒ ``Source`` (اسکلتِ منبع + چرخشِ محلیِ هر مفصل در هر فریم + جابه‌جاییِ ریشه).
نوشتن: ``write_nmh22(...)`` یک کلیپِ NM-H22 را به BVH می‌نویسد (برای Blender / موتورِ ۳بعدیِ up3d).
ورودیِ نامعتبر (BVH خراب، بزرگِ بی‌اندازه) با ``BvhError`` رد می‌شود؛ پارسر هرگز چیزی اجرا نمی‌کند.

نمادهای اصلی: BvhError، Source، parse، write_nmh22، MAX_BYTES، MAX_FRAMES.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from . import quat as Q

MAX_BYTES = 80 * 1024 * 1024
MAX_FRAMES = 200_000
MAX_JOINTS = 400


class BvhError(ValueError):
    """خطای قالبِ BVH (پیامِ فارسیِ قابلِ نمایش به کاربر)."""


@dataclass
class Source:
    """اسکلتِ منبع + حرکت.

    names: نامِ مفصل‌ها؛ parent: نمایهٔ والد (−۱ ریشه)؛ offset: جابه‌جاییِ استراحتِ هر مفصل (n,3)؛
    ends: {نمایهٔ مفصل: End Site offset}؛ rot: چرخشِ محلیِ هر فریم (frames, n, 4)؛
    root_pos: جابه‌جاییِ ریشه (frames, 3)؛ fps: نرخِ فریم؛ rest_rot: چرخشِ محلیِ «ژستِ استراحت» (n,4) — پیش‌فرض
    همانی؛ برای BVHهایی مثلِ CMU که فریمِ ۰ ژستِ T است با use_frame_as_rest تنظیم می‌شود.
    """
    names: list
    parent: list
    offset: np.ndarray
    ends: dict
    rot: np.ndarray
    root_pos: np.ndarray
    fps: float
    rest_rot: np.ndarray = field(default=None)
    unit: float = 1.0
    trans: np.ndarray = field(default=None)       # (frames, n, 3) جابه‌جاییِ محلیِ هر مفصل در هر فریم (اختیاری؛ برای glTF که لگن جابه‌جایی دارد)

    def __post_init__(self):
        """اگر ژستِ استراحت داده نشده، همانی می‌گذارد."""
        if self.rest_rot is None:
            self.rest_rot = Q.identity((len(self.names),))

    @property
    def n_frames(self):
        """تعدادِ فریم‌ها."""
        return self.rot.shape[0]

    def index(self):
        """نگاشتِ نام ⇒ نمایه."""
        return {n: i for i, n in enumerate(self.names)}

    def children(self):
        """فهرستِ فرزندانِ هر مفصل (list از list)."""
        ch = [[] for _ in self.names]
        for i, p in enumerate(self.parent):
            if p >= 0:
                ch[p].append(i)
        return ch

    def fk(self, rot=None, root_pos=None):
        """سینماتیکِ مستقیم. ورودی: rot (f,n,4) و root_pos (f,3) (پیش‌فرض: حرکتِ خودِ منبع).

        خروجی: (global_rot (f,n,4)، global_pos (f,n,3)) به یکای فایل.
        """
        rot = self.rot if rot is None else rot
        root_pos = self.root_pos if root_pos is None else root_pos
        f, n = rot.shape[0], len(self.names)
        grot = np.empty((f, n, 4))
        gpos = np.empty((f, n, 3))
        for i in range(n):
            p = self.parent[i]
            off = self.trans[:, i] if (self.trans is not None and self.trans.shape[0] == f) else np.broadcast_to(self.offset[i], (f, 3))
            if p < 0:
                grot[:, i] = rot[:, i]
                gpos[:, i] = root_pos + off
            else:
                grot[:, i] = Q.mul(grot[:, p], rot[:, i])
                gpos[:, i] = gpos[:, p] + Q.rotate(grot[:, p], off)
        return grot, gpos


_AXIS = {"Xrotation": np.array([1.0, 0, 0]), "Yrotation": np.array([0, 1.0, 0]), "Zrotation": np.array([0, 0, 1.0])}


def _tokens(text):
    """متنِ BVH را به توکن‌های جداشده با فاصله می‌شکند (آکولادها جدا می‌مانند)."""
    return text.replace("{", " { ").replace("}", " } ").split()


def parse(text, name_clean=True):
    """متنِ BVH را می‌خواند. ورودی: text: str؛ خروجی: Source.

    خطا: BvhError با پیامِ فارسی (نبودنِ HIERARCHY/MOTION، ناهمخوانیِ تعدادِ ستون‌ها، اندازهٔ بیش‌ازحد، عددِ نامعتبر).
    name_clean: پیشوندِ «mixamorig:» و فاصله‌ها از نامِ مفصل‌ها حذف می‌شود.
    """
    if len(text) > MAX_BYTES:
        raise BvhError("فایلِ BVH بیش از حدِ مجاز بزرگ است.")
    tok = _tokens(text)
    if not tok or tok[0].upper() != "HIERARCHY":
        raise BvhError("فایل BVH نیست (HIERARCHY پیدا نشد).")
    pos = 1
    names, parent, offset, chans, ends = [], [], [], [], {}
    stack = []
    n_tok = len(tok)

    def need(k):
        """مطمئن می‌شود k توکنِ دیگر مانده است."""
        if pos + k > n_tok:
            raise BvhError("BVH ناقص است (پایانِ زودهنگام).")

    while pos < n_tok and tok[pos].upper() != "MOTION":
        t = tok[pos]
        up = t.upper()
        if up in ("ROOT", "JOINT"):
            need(2)
            nm = tok[pos + 1]
            names.append(nm)
            parent.append(stack[-1] if stack else -1)
            offset.append([0.0, 0.0, 0.0])
            chans.append([])
            stack.append(len(names) - 1)
            if len(names) > MAX_JOINTS:
                raise BvhError("تعدادِ مفصل‌ها بیش از حد است.")
            pos += 2
        elif up == "END":
            need(2)
            pos += 2          # «End Site»
            ends_pending = True
            # بعدِ { OFFSET x y z }
            if tok[pos] != "{" or tok[pos + 1].upper() != "OFFSET":
                raise BvhError("ساختارِ End Site نامعتبر است.")
            try:
                ends[stack[-1]] = [float(tok[pos + 2]), float(tok[pos + 3]), float(tok[pos + 4])]
            except (ValueError, IndexError):
                raise BvhError("عددِ نامعتبر در End Site.")
            pos += 5
            if pos < n_tok and tok[pos] == "}":
                pos += 1
            del ends_pending
        elif up == "OFFSET":
            need(4)
            try:
                offset[stack[-1]] = [float(tok[pos + 1]), float(tok[pos + 2]), float(tok[pos + 3])]
            except (ValueError, IndexError):
                raise BvhError("عددِ نامعتبر در OFFSET.")
            pos += 4
        elif up == "CHANNELS":
            need(2)
            try:
                k = int(tok[pos + 1])
            except ValueError:
                raise BvhError("CHANNELS نامعتبر.")
            need(2 + k)
            chans[stack[-1]] = tok[pos + 2:pos + 2 + k]
            pos += 2 + k
        elif t == "{":
            pos += 1
        elif t == "}":
            if stack:
                stack.pop()
            pos += 1
        else:
            pos += 1
    if not names or pos >= n_tok:
        raise BvhError("BVH بدونِ مفصل یا بدونِ MOTION است.")
    pos += 1                              # MOTION
    need(3)
    if tok[pos].lower() != "frames:":
        raise BvhError("«Frames:» پیدا نشد.")
    try:
        nf = int(tok[pos + 1])
    except ValueError:
        raise BvhError("تعدادِ فریم نامعتبر.")
    if nf <= 0 or nf > MAX_FRAMES:
        raise BvhError("تعدادِ فریمِ BVH خارج از حدِ مجاز است.")
    pos += 2
    if tok[pos].lower() != "frame" or tok[pos + 1].lower() != "time:":
        raise BvhError("«Frame Time:» پیدا نشد.")
    try:
        ft = float(tok[pos + 2])
    except ValueError:
        raise BvhError("Frame Time نامعتبر.")
    if ft <= 0:
        raise BvhError("Frame Time باید مثبت باشد.")
    pos += 3
    ncol = sum(len(c) for c in chans)
    data = tok[pos:pos + nf * ncol]
    if len(data) < nf * ncol:
        # بعضی فایل‌ها فریمِ آخر را ناقص دارند؛ فریم‌های کامل را نگه می‌داریم
        nf = len(data) // max(ncol, 1)
        data = data[:nf * ncol]
        if nf < 2:
            raise BvhError("دادهٔ حرکتِ BVH ناقص است.")
    try:
        arr = np.asarray(data, dtype=np.float64).reshape(nf, ncol)
    except ValueError:
        raise BvhError("دادهٔ حرکتِ BVH عددِ نامعتبر دارد.")
    nj = len(names)
    rot = Q.identity((nf, nj))
    root_pos = np.zeros((nf, 3))
    col = 0
    for j in range(nj):
        qj = Q.identity((nf,))
        has_pos = np.zeros(3)
        pj = np.zeros((nf, 3))
        for c in chans[j]:
            cn = c if c in _AXIS or c.endswith("position") else c
            v = arr[:, col]
            col += 1
            if cn in _AXIS:
                qj = Q.mul(qj, Q.from_axis_angle(np.broadcast_to(_AXIS[cn], (nf, 3)), np.radians(v)))
            elif cn.endswith("position"):
                ax = "XYZ".index(cn[0].upper())
                pj[:, ax] = v
                has_pos[ax] = 1
        rot[:, j] = qj
        if parent[j] < 0:
            root_pos = pj + np.array(offset[0]) * 0
    nm = []
    for s in names:
        if name_clean:
            s = re.sub(r"^(mixamorig[:_]?)", "", s)
        nm.append(s)
    return Source(names=nm, parent=parent, offset=np.array(offset, dtype=np.float64), ends={k: np.array(v) for k, v in ends.items()},
                  rot=rot, root_pos=root_pos, fps=1.0 / ft)


def write_nmh22(path_or_none, rot, root, fps, names=None):
    """کلیپِ NM-H22 را به متنِ BVH می‌نویسد (ژستِ T، ترتیبِ کانال ZXY، جابه‌جایی به سانتی‌متر).

    ورودی: rot (f,22,4)، root (f,3) متر، fps؛ names اختیاری (فهرستِ نامِ ۲۲ استخوان).
    اگر path_or_none داده شود فایل هم نوشته می‌شود. خروجی: متنِ BVH.
    """
    from . import skeleton as S
    names = names or S.BONES
    rot = np.asarray(rot)
    nf = rot.shape[0]
    lines = ["HIERARCHY"]
    cm = 100.0

    def emit(i, depth):
        """یک مفصل و فرزندانش را بازگشتی می‌نویسد."""
        ind = "\t" * depth
        off = S.REST_OFFSET[i] * cm if depth else np.zeros(3)     # ریشه: OFFSET صفر، جای لگن در کانال‌ها (بی‌ابهام برای همهٔ بارکننده‌ها)
        kind = "ROOT" if depth == 0 else "JOINT"
        lines.append("%s%s %s" % (ind, kind, names[i]))
        lines.append("%s{" % ind)
        lines.append("%s\tOFFSET %.5f %.5f %.5f" % (ind, off[0], off[1], off[2]))
        if depth == 0:
            lines.append("%s\tCHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation" % ind)
        else:
            lines.append("%s\tCHANNELS 3 Zrotation Xrotation Yrotation" % ind)
        kids = [j for j in range(S.NB) if S.PARENT[j] == i]
        for k in kids:
            emit(k, depth + 1)
        if not kids:
            e = np.array(S.END_OFFSET.get(S.BONES[i], (0, 0.05, 0))) * cm
            lines.append("%s\tEnd Site" % ind)
            lines.append("%s\t{" % ind)
            lines.append("%s\t\tOFFSET %.5f %.5f %.5f" % (ind, e[0], e[1], e[2]))
            lines.append("%s\t}" % ind)
        lines.append("%s}" % ind)

    emit(0, 0)
    lines.append("MOTION")
    lines.append("Frames: %d" % nf)
    lines.append("Frame Time: %.8f" % (1.0 / fps))
    eul = _to_zxy_degrees(rot)
    root = np.asarray(root) * cm
    for f in range(nf):
        row = ["%.5f %.5f %.5f" % tuple(root[f])]
        for j in range(S.NB):
            z, x, y = eul[f, j]
            row.append("%.4f %.4f %.4f" % (z, x, y))
        lines.append(" ".join(row))
    text = "\n".join(lines) + "\n"
    if path_or_none:
        with open(path_or_none, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    return text


def _to_zxy_degrees(q):
    """چهارگان‌ها ⇒ زاویه‌های (Z, X, Y) درجه با R = Rz·Rx·Ry (ترتیبِ کانالِ «Zrotation Xrotation Yrotation»)."""
    m = Q.to_matrix(q)
    # R = Rz(z) Rx(x) Ry(y):  m[2,1] = sin(x)؛ m[0,1]/m[1,1] ⇒ z؛ m[2,0]/m[2,2] ⇒ y
    sx = np.clip(m[..., 2, 1], -1.0, 1.0)
    x = np.arcsin(sx)
    cx = np.cos(x)
    gimbal = np.abs(cx) < 1e-6
    z = np.where(gimbal, np.arctan2(-m[..., 0, 1], m[..., 0, 0]), np.arctan2(-m[..., 0, 1], m[..., 1, 1]))
    y = np.where(gimbal, 0.0, np.arctan2(-m[..., 2, 0], m[..., 2, 2]))
    return np.degrees(np.stack([z, x, y], axis=-1))


def write_source(src, path_or_none=None):
    """یک ``Source`` را (با ژستِ صفرِ BVH، کانال‌های ZXY) به متنِ BVH می‌نویسد — برای آزمون‌ها و خروجیِ عمومی.

    فرض: rest_rot همانی است (ژستِ استراحتِ BVH = ژستِ صفر). خروجی: متن؛ اگر path_or_none داده شود فایل هم نوشته می‌شود.
    """
    n = len(src.names)
    kids = src.children()
    lines = ["HIERARCHY"]

    def emit(i, depth):
        """مفصل و فرزندانش را بازگشتی می‌نویسد."""
        ind = "\t" * depth
        lines.append("%s%s %s" % (ind, "ROOT" if depth == 0 else "JOINT", src.names[i]))
        lines.append("%s{" % ind)
        off = src.offset[i] if depth else np.zeros(3)
        lines.append("%s\tOFFSET %.6f %.6f %.6f" % (ind, off[0], off[1], off[2]))
        lines.append("%s\tCHANNELS %s" % (ind, "6 Xposition Yposition Zposition Zrotation Xrotation Yrotation" if depth == 0 else "3 Zrotation Xrotation Yrotation"))
        for c in kids[i]:
            emit(c, depth + 1)
        if not kids[i]:
            e = src.ends.get(i, np.array([0.0, 0.1, 0.0]))
            lines.extend(["%s\tEnd Site" % ind, "%s\t{" % ind, "%s\t\tOFFSET %.6f %.6f %.6f" % (ind, e[0], e[1], e[2]), "%s\t}" % ind])
        lines.append("%s}" % ind)

    roots = [i for i in range(n) if src.parent[i] < 0]
    emit(roots[0], 0)
    f = src.n_frames
    lines.extend(["MOTION", "Frames: %d" % f, "Frame Time: %.8f" % (1.0 / src.fps)])
    eul = _to_zxy_degrees(src.rot)
    order = []

    def walk(i):
        """ترتیبِ پیش‌ترتیبِ مفصل‌ها (همان ترتیبِ HIERARCHY)."""
        order.append(i)
        for c in kids[i]:
            walk(c)

    walk(roots[0])
    for t in range(f):
        row = ["%.5f %.5f %.5f" % tuple(src.root_pos[t] + src.offset[roots[0]])]
        for i in order:
            z, x, y = eul[t, i]
            row.append("%.4f %.4f %.4f" % (z, x, y))
        lines.append(" ".join(row))
    text = "\n".join(lines) + "\n"
    if path_or_none:
        with open(path_or_none, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    return text
