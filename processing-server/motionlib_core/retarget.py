"""بازهدف‌گیری (retarget) میانِ هر اسکلتِ انسان‌نما و اسکلتِ مشترکِ NM-H22 (و برعکس).

ایده (بی‌نیاز به هم‌نام بودنِ استخوان‌ها یا هم‌شکل بودنِ ژستِ استراحت: T / A):
  ۱. نگاشتِ نقش‌ها (hips، spine، arm.L.upper …) خودکار از نام و توپولوژی (``auto_map``).
  ۲. «قابِ بدن» از هندسهٔ استراحت (بالا = لگن⇒گردن، چپ = پای/دستِ چپ منهای راست، جلو = چپ×بالا) ⇒ ماتریسِ W که هر
     قراردادِ محوری (Z-up، Y-up، رو به −Y …) را به قراردادِ NM-H22 (Y بالا، رو به +Z، چپ = +X) می‌برد.
  ۳. برای هر استخوان یک «قابِ استخوان» F از جهتِ استراحتش (+ یک بردارِ مرجع برای رول) ساخته می‌شود.
  ۴. چرخشِ جهانیِ استخوانِ مقصد:  G_B = D · F_A · F_B⁻¹ · R_B   که  D = G_A · R_A⁻¹  «تغییرِ جهانی نسبت به استراحت» است.
     (R = چرخشِ جهانیِ استراحت.) نتیجه: جهتِ استخوانِ مقصد = D × جهتِ استخوانِ مبدأ؛ در حالتِ استراحتِ مبدأ، مقصد
     همان ژستِ مبدأ را می‌گیرد، حتی اگر مقصد T باشد و مبدأ A.
  ۵. چرخشِ محلی = وارونِ جهانیِ والد × جهانیِ خود؛ استخوانِ نگاشت‌نشده با والدش حرکت می‌کند.
  ۶. جابه‌جاییِ لگن با نسبتِ طولِ پا مقیاس می‌شود.

نمادهای اصلی: MapError، Rig، auto_map، rig_from_bvh، to_nmh22، from_nmh22، canonical_frame، locals_from_globals.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from . import quat as Q
from . import skeleton as S


class MapError(ValueError):
    """نگاشتِ استخوان‌ها شدنی نیست (مثلاً پا یا دست پیدا نشد). پیامِ فارسی برای کاربر."""


@dataclass
class Rig:
    """توصیفِ یک اسکلت در حالتِ استراحت (در فضای جهانیِ خودش).

    names، parent (−۱ ریشه)، pos (n,3) جای مفصل‌ها، rot (n,4) چرخشِ جهانیِ استراحت،
    ends {نمایه: بردارِ جهانیِ انتهای استخوان (End Site)}.
    """
    names: list
    parent: list
    pos: np.ndarray
    rot: np.ndarray
    ends: dict = field(default_factory=dict)

    def children(self):
        """فهرستِ فرزندانِ هر مفصل."""
        ch = [[] for _ in self.names]
        for i, p in enumerate(self.parent):
            if p >= 0:
                ch[p].append(i)
        return ch

    def ancestors(self, i):
        """زنجیرهٔ والدها از نزدیک‌ترین تا ریشه."""
        out = []
        p = self.parent[i]
        while p >= 0:
            out.append(p)
            p = self.parent[p]
        return out

    def depth(self, i):
        """عمقِ مفصل در درخت."""
        return len(self.ancestors(i))


# ───────────────────────── نگاشتِ خودکارِ نقش‌ها

_FINGER = ("index", "middle", "ring", "pinky", "pinkie", "thumb", "finger", "fingers", "lthumb", "rthumb")


def _tokens(name):
    """نام را به توکن‌های کوچک می‌شکند: «LeftUpLeg»، «upperarm_l»، «mixamorig:RightHand» ⇒ ['left','up','leg'] …"""
    s = re.sub(r"^(mixamorig|bip0*1|cc_base|def|org|mch)[:_\-\. ]?", "", name, flags=re.I)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"[^A-Za-z0-9]+", " ", s)
    return [t.lower() for t in s.split() if t]


def _side(name):
    """سمتِ استخوان از نام: 'L'، 'R' یا None."""
    t = _tokens(name)
    if any(x in ("left", "l") for x in t):
        return "L"
    if any(x in ("right", "r") for x in t):
        return "R"
    if len(name) > 2 and name[0] in "LR" and name[1].isupper():
        return name[0]
    return None


def _has(name, *words):
    """آیا توکن‌های نام شاملِ یکی از واژه‌هاست؟ (برای واژه‌های چندتکه مثلِ toebase هم با زیررشته)."""
    t = _tokens(name)
    j = "".join(t)
    return any(w in t or (len(w) > 3 and w in j) for w in words)


def _is_finger(name):
    """آیا نامِ انگشت است؟"""
    j = "".join(_tokens(name))
    return any(w in j for w in _FINGER)


def _pick(rig, cond):
    """شاخه‌ترین (کم‌عمق‌ترین) مفصلی که شرط را دارد؛ وگرنه None."""
    c = [i for i in range(len(rig.names)) if cond(rig.names[i], i)]
    if not c:
        return None
    return min(c, key=lambda i: (rig.depth(i), i))


def auto_map(rig, overrides=None):
    """نقش‌های NM-H22 ⇒ نمایهٔ مفصلِ منبع. خطا: MapError.

    ورودی: rig؛ overrides: {نامِ استخوانِ NM-H22: نامِ مفصلِ منبع} (برایِ نقشهٔ دستیِ کاربر).
    خروجی: dict ‌{'hips': 0, 'spine': 1, …} فقط برای نقش‌های پیدا شده. حداقل: hips، سر/گردن، دو دست، دو پا.
    """
    n = len(rig.names)
    ch = rig.children()
    roles = {}
    by_name = {nm: i for i, nm in enumerate(rig.names)}
    if overrides:
        for k, v in overrides.items():
            if k in S.INDEX and v in by_name:
                roles[k] = by_name[v]

    # لگن: نامِ hips/pelvis بی‌سمت؛ وگرنه نخستین مفصلی که ≥۳ فرزند دارد
    if "hips" not in roles:
        hip = _pick(rig, lambda nm, i: _side(nm) is None and _has(nm, "hips", "pelvis") and not _has(nm, "joint", "end"))
        if hip is None:
            hip = next((i for i in range(n) if len(ch[i]) >= 3), None)
        if hip is None:
            hip = 0
        roles["hips"] = hip
    hips = roles["hips"]

    def under_hips(i):
        """آیا مفصل زیرِ درختِ لگن است؟"""
        return i == hips or hips in rig.ancestors(i)

    # دست‌ها و پاها (گره‌های IK/هدف کنار گذاشته می‌شوند؛ پای جداشده از زنجیره هم مجاز است — چرخشِ جهانی کافی است)
    def usable(nm):
        """نامِ استخوانِ تغییرپذیر (نه IK/pole/target/کنترل)."""
        return not _has(nm, "pole", "target", "ik", "ctrl", "control", "helper") and not nm.lower().endswith("_end")

    for side, sname in (("L", "left"), ("R", "right")):
        if sname + "Hand" not in roles:
            hand = _pick(rig, lambda nm, i, sd=side: _side(nm) == sd and _has(nm, "hand", "wrist", "palm", "fist") and not _is_finger(nm)
                         and not _has(nm, "middlehand") and usable(nm))
            if hand is not None:
                roles[sname + "Hand"] = hand
        if sname + "Foot" not in roles:
            cands = [i for i in range(n) if _side(rig.names[i]) == side and _has(rig.names[i], "foot", "ankle") and not _has(rig.names[i], "toe", "ball")
                     and usable(rig.names[i])]
            inchain = [i for i in cands if under_hips(i) and rig.depth(i) > rig.depth(hips) + 2]
            pick = inchain or cands
            if pick:
                roles[sname + "Foot"] = min(pick, key=lambda i: (-(i in inchain), rig.depth(i), i))
    for side, sname in (("L", "left"), ("R", "right")):
        if sname + "Hand" not in roles:     # مدل‌های بی‌استخوانِ مچ (انگشت‌ها مستقیم به ساعد): ساعد را از نام می‌یابیم
            low = _pick(rig, lambda nm, i, sd=side: _side(nm) == sd and _has(nm, "lowerarm", "forearm", "elbow") and usable(nm))
            if low is not None and rig.parent[low] >= 0:
                roles[sname + "LowerArm"] = low
                roles[sname + "UpperArm"] = rig.parent[low]
    missing = [k for k in ("leftHand", "rightHand", "leftFoot", "rightFoot") if k not in roles and not (k.endswith("Hand") and k[:-4] + "LowerArm" in roles)]
    if missing:
        raise MapError("استخوان‌های لازم پیدا نشد: %s — این مدل/حرکت انسان‌نما به نظر نمی‌رسد یا نام‌ها نامعمول‌اند (نگاشتِ دستی لازم است)." % "، ".join(missing))

    # زنجیرهٔ بازو و پا از روی توپولوژی (و برای پای جداشده از روی نام)
    for sname in ("left", "right"):
        if sname + "Hand" in roles:
            h = roles[sname + "Hand"]
            low = rig.parent[h]
            up = rig.parent[low] if low >= 0 else -1
            if low < 0 or up < 0:
                raise MapError("زنجیرهٔ بازو کوتاه است.")
            roles.setdefault(sname + "LowerArm", low)
            roles.setdefault(sname + "UpperArm", up)
        f = roles[sname + "Foot"]
        lowl = rig.parent[f]
        if lowl >= 0 and (_has(rig.names[lowl], "leg", "calf", "shin", "knee")) and rig.parent[lowl] >= 0:
            upl = rig.parent[lowl]
        else:
            # پایِ جداشده (IK): ران و ساق را از روی نام و سمت می‌یابیم
            sd = "L" if sname == "left" else "R"
            upl = _pick(rig, lambda nm, i, sd=sd: _side(nm) == sd and _has(nm, "upperleg", "thigh", "upleg", "hip") and usable(nm) and i != hips)
            lowl = next((c for c in ch[upl] if _has(rig.names[c], "leg", "calf", "shin")), None) if upl is not None else None
            if upl is None or lowl is None:
                raise MapError("زنجیرهٔ پا پیدا نشد.")
        roles.setdefault(sname + "LowerLeg", lowl)
        roles.setdefault(sname + "UpperLeg", upl)
        toe = _pick(rig, lambda nm, i, ff=f: rig.parent[i] == ff and _has(nm, "toe", "ball", "toebase") and not _has(nm, "end"))
        if toe is None:
            toe = next((c for c in ch[f] if not ch[c] or _has(rig.names[c], "toe", "ball")), None)
        if toe is not None and not _has(rig.names[toe], "end"):
            roles.setdefault(sname + "Toes", toe)

    # گردن و سر
    if "head" not in roles:
        head = _pick(rig, lambda nm, i: under_hips(i) and _has(nm, "head") and not _has(nm, "end", "top", "site") and _side(nm) is None)
        if head is None:
            raise MapError("استخوانِ سر پیدا نشد.")
        roles["head"] = head
    head = roles["head"]
    if "neck" not in roles:
        neck = _pick(rig, lambda nm, i: under_hips(i) and _has(nm, "neck") and _side(nm) is None and i in rig.ancestors(head))
        if neck is None:
            neck = rig.parent[head]
        roles["neck"] = neck
    neck = roles["neck"]

    # ستون فقرات: مفصل‌های میانِ لگن و گردن
    path = []
    p = rig.parent[neck]
    while p >= 0 and p != hips:
        path.append(p)
        p = rig.parent[p]
    path.reverse()
    if p != hips:
        raise MapError("مسیرِ ستون فقرات از لگن تا گردن پیدا نشد.")
    if len(path) >= 1:
        roles.setdefault("spine", path[0])
    if len(path) == 2:
        roles.setdefault("chest", path[1])
    if len(path) >= 3:
        roles.setdefault("chest", path[1])
        roles.setdefault("upperChest", path[-1])
    spine_set = set(path) | {hips}

    # شانه (ترقوه): والدِ بازوی بالا اگر روی ستون نباشد
    for sname in ("left", "right"):
        up = roles[sname + "UpperArm"]
        par = rig.parent[up]
        if par >= 0 and par not in spine_set and par != neck:
            roles.setdefault(sname + "Shoulder", par)
    return roles


# ───────────────────────── قابِ بدن و قابِ استخوان

def canonical_frame(rig, roles):
    """ماتریسِ W (۳×۳) که فضای جهانیِ rig را به فضای NM-H22 می‌برد (X چپِ شخصیت، Y بالا، Z جلو).

    بالا = (سر یا گردن) − لگن؛ چپ = میانگینِ (پا/دستِ چپ − راست)؛ جلو = چپ × بالا. خروجی: (3,3) با W @ v.
    """
    P = rig.pos
    top = roles.get("neck", roles["head"])
    up = P[top] - P[roles["hips"]]
    up = up / max(np.linalg.norm(up), 1e-9)
    side = (P[roles["leftUpperLeg"]] - P[roles["rightUpperLeg"]]) + (P[roles["leftUpperArm"]] - P[roles["rightUpperArm"]])
    side = side - np.dot(side, up) * up
    if np.linalg.norm(side) < 1e-9:
        raise MapError("چپ و راستِ بدن از هندسه پیدا نشد.")
    side = side / np.linalg.norm(side)
    fwd = np.cross(side, up)
    return np.stack([side, up, fwd], axis=0)          # سطرها = محورهای NM-H22 در فضای rig ⇒ W @ v


_FOOT_BONES = ("leftFoot", "rightFoot", "leftToes", "rightToes")


def _ref_for(b):
    """بردارِ مرجعِ رول برای استخوانِ NM-H22 با نمایهٔ b: برای پا و پنجه «بالا (+Y)»، برای بقیه «جلو (+Z)».

    «جلو» برای بازوها هم درست است: چه T باشد (افقی) چه آویزان (A) عمود بر استخوان است و چرخشِ T↔A حولِ همان محورِ Z رخ می‌دهد؛
    پس رولِ مبدأ و مقصد حتی با ژستِ استراحتِ متفاوت سازگار می‌ماند."""
    return np.array([0.0, 1.0, 0.0]) if S.BONES[b] in _FOOT_BONES else np.array([0.0, 0.0, 1.0])


def _frame(d, b):
    """قابِ استخوانِ b (۳×۳) از جهتِ d در فضای NM-H22: ستونِ اول = d، دوم = مرجعِ عمود، سوم = حاصل‌ضرب."""
    return Q.from_frame(d, _ref_for(b))


def _bone_dirs(rig_pos_c, rig_ends_c, roles, rig=None):
    """جهتِ یکهٔ هر استخوانِ نقش‌دار در فضای NM-H22 (یا None وقتی معلوم نیست). خروجی: {نمایهٔ NM-H22: بردار}.

    اگر فرزندِ جهت‌دهنده نگاشت نشده باشد (مثلاً مدلِ بی‌مچ) و rig داده شود، میانگینِ جای فرزندان (غیر IK) به‌کار می‌رود."""
    out = {}
    for name, j in roles.items():
        b = S.INDEX[name]
        child = S._DIR_CHILD.get(name)
        v = None
        if child is not None and child in roles:
            v = rig_pos_c[roles[child]] - rig_pos_c[j]
        elif child is not None and rig is not None and name.endswith(("LowerArm", "LowerLeg")):
            kids = [c for c in rig.children()[j] if not _has(rig.names[c], "pole", "target", "ik") and not rig.names[c].lower().endswith("_end")]
            if kids:
                v = np.mean([rig_pos_c[c] for c in kids], axis=0) - rig_pos_c[j]
        elif name in S.END_OFFSET and j in rig_ends_c:
            v = rig_ends_c[j]
        if v is not None and np.linalg.norm(v) > 1e-9:
            out[b] = v / np.linalg.norm(v)
    return out


def _canon_rig(rig, roles):
    """rig را به فضای NM-H22 می‌برد. خروجی: (W، qW، pos_c، rot_c، ends_c)."""
    W = canonical_frame(rig, roles)
    qW = Q.from_matrix(W)
    pos_c = rig.pos @ W.T
    rot_c = Q.mul(Q.mul(qW, rig.rot), Q.conj(qW))
    ends_c = {k: W @ v for k, v in rig.ends.items()}
    return W, qW, pos_c, rot_c, ends_c


def _K(rig_dirs, roles_idx, target_dirs):
    """ثابتِ هر استخوان:  K = F_A · F_B⁻¹  (به‌صورتِ چهارگان)؛ استخوانِ بی‌جهت ⇒ همانی."""
    K = {}
    for b, d_a in rig_dirs.items():
        d_b = target_dirs.get(b)
        if d_b is None:
            continue
        FA = _frame(d_a, b)
        FB = _frame(d_b, b)
        K[b] = Q.from_matrix(FA @ FB.T)
    return K


# ───────────────────────── مبدأ ⇒ NM-H22

def rig_from_bvh(src, rest_frame=None):
    """Source (bvh.parse) ⇒ (Rig در حالتِ استراحت، چرخش‌های محلیِ استراحت).

    rest_frame: نمایهٔ فریمی که ژستِ استراحت است (برای BVHهای CMU که فریمِ ۰ ژستِ T است: ۰)؛ None ⇒ ژستِ استراحتِ خودِ فایل (BVH: چرخشِ صفر؛ glTF: چرخشِ گره‌ها).
    """
    rest_local = src.rot[rest_frame].copy() if rest_frame is not None else np.array(src.rest_rot, dtype=np.float64)
    root0 = src.root_pos[rest_frame] if rest_frame is not None else np.zeros(3)
    g, p = src.fk(rot=rest_local[None], root_pos=root0[None])
    ends = {}
    for j, off in src.ends.items():
        ends[j] = Q.rotate(g[0, j], np.asarray(off))
    return Rig(list(src.names), list(src.parent), p[0], g[0], ends), rest_local


def to_nmh22(src, rest_frame=None, skip_frames=0, roles=None, overrides=None):
    """حرکتِ یک Source (BVH) را روی NM-H22 بازهدف‌گیری می‌کند.

    ورودی: src؛ rest_frame؛ skip_frames (فریم‌های اولِ دورریختنی، مثلاً ژستِ T اضافه‌شده)؛ roles/overrides.
    خروجی: dict(rot (f,22,4) محلی، root (f,3) متر با شروع از مبدأ، fps، roles، scale، unit_ratio).
    خطا: MapError.
    """
    rig, rest_local = rig_from_bvh(src, rest_frame)
    roles = roles or auto_map(rig, overrides)
    W, qW, pos_c, rot_c, ends_c = _canon_rig(rig, roles)
    dirs_a = _bone_dirs(pos_c, ends_c, roles, rig)
    # جهتِ استخوان‌های بی‌جهتِ منبع: از خودِ NM-H22 (فرض: هم‌راستا)
    dirs_b = {b: S.REST_DIR[b] for b in dirs_a}
    K = _K(dirs_a, roles, dirs_b)
    ginv_rest = Q.conj(rot_c)
    gr, gp = src.fk()
    gr = gr[skip_frames:]
    gp_root = gp[skip_frames:, roles["hips"]]
    f = gr.shape[0]
    Gd = Q.identity((f, S.NB))
    for b in range(S.NB):
        name = S.BONES[b]
        par = S.PARENT[b]
        if name in roles:
            j = roles[name]
            Gc = Q.mul(Q.mul(qW, gr[:, j]), Q.conj(qW))
            D = Q.mul(Gc, ginv_rest[j])
            k = K.get(b)
            Gd[:, b] = Q.mul(D, k) if k is not None else D
        elif par >= 0:
            Gd[:, b] = Gd[:, par]
    local = Q.identity((f, S.NB))
    for b in range(S.NB):
        par = S.PARENT[b]
        local[:, b] = Gd[:, b] if par < 0 else Q.mul(Q.conj(Gd[:, par]), Gd[:, b])
    local = Q.hemisphere(local)
    # مقیاس و جابه‌جایی
    leg_a = _leg_length(pos_c, roles)
    scale = S.LEG_LENGTH / max(leg_a, 1e-9)
    p0 = gp_root[0]
    root = np.array([0.0, S.HIPS_HEIGHT, 0.0]) + scale * ((gp_root - p0) @ W.T)
    return {"rot": local, "root": root, "fps": float(src.fps), "roles": {S.BONES[S.INDEX[k]]: int(v) for k, v in roles.items()},
            "scale": float(scale)}


def _leg_length(pos_c, roles):
    """طولِ پا (ران + ساق) میانگینِ دو سمت، به یکای منبع."""
    ls = []
    for s in ("left", "right"):
        if s + "UpperLeg" in roles and s + "LowerLeg" in roles and s + "Foot" in roles:
            a, b, c = (pos_c[roles[s + "UpperLeg"]], pos_c[roles[s + "LowerLeg"]], pos_c[roles[s + "Foot"]])
            ls.append(np.linalg.norm(b - a) + np.linalg.norm(c - b))
    return float(np.mean(ls)) if ls else S.LEG_LENGTH


# ───────────────────────── NM-H22 ⇒ مدل

def from_nmh22(rot, root, rig, roles):
    """کلیپِ NM-H22 را روی یک مدل (rig + نگاشتِ نقش‌ها) اعمال می‌کند.

    ورودی: rot (f,22,4)، root (f,3)؛ rig (حالتِ استراحتِ مدل در فضای جهانیِ خودش)؛ roles از auto_map.
    خروجی: dict(global_rot (f, n, 4) چرخشِ جهانیِ هر استخوانِ مدل در فضای جهانیِ مدل (نگاشت‌نشده‌ها با والدشان می‌آیند)،
    hips_pos (f,3) جای لگن در فضای مدل، scale).
    """
    W, qW, pos_c, rot_c, ends_c = _canon_rig(rig, roles)
    dirs_m = _bone_dirs(pos_c, ends_c, roles, rig)
    dirs_c = {b: S.REST_DIR[b] for b in dirs_m}
    # G_B = D · F_A · F_B⁻¹ · R_B  با A = NM-H22 (R=I) و B = مدل
    K = {b: Q.from_matrix(_frame(dirs_c[b], b) @ _frame(dirs_m[b], b).T) for b in dirs_m}
    grot_c, gpos_c = S.fk(rot, root)
    f = rot.shape[0]
    n = len(rig.names)
    G = np.broadcast_to(rig.rot, (f, n, 4)).copy()       # فضای جهانیِ مدل؛ پیش‌فرض = استراحت
    qWi = Q.conj(qW)
    for name, j in roles.items():
        b = S.INDEX[name]
        D = grot_c[:, b]                                  # NM-H22: استراحت = همانی ⇒ D = G
        k = K.get(b, Q.identity(()))
        Gc = Q.mul(Q.mul(D, k), rot_c[j])                 # در فضای NM-H22
        G[:, j] = Q.mul(Q.mul(qWi, Gc), qW)               # برگشت به فضای جهانیِ مدل
    # استخوان‌های نگاشت‌نشده (انگشت، چشم، لباس…) با والدشان حرکت می‌کنند:  G(b) = G(p) · R(p)⁻¹ · R(b)
    mapped = set(roles.values())
    order = sorted(range(n), key=lambda i: rig.depth(i))
    for i in order:
        p_ = rig.parent[i]
        if i not in mapped and p_ >= 0:
            G[:, i] = Q.mul(Q.mul(G[:, p_], Q.conj(rig.rot[p_])), rig.rot[i])
    scale = _leg_length(pos_c, roles) / S.LEG_LENGTH
    hips_c = pos_c[roles["hips"]] + scale * (gpos_c[:, S.INDEX["hips"]] - np.array([0.0, S.HIPS_HEIGHT, 0.0]))
    hips_pos = hips_c @ W                                 # W⁻¹ = Wᵀ
    # جای مطلوبِ مفصل‌های نگاشت‌شده (برای استخوان‌های «جداشده» مثلِ پای IK که زیرِ ساق نیستند)
    joint_pos = {}
    for name, j in roles.items():
        b = S.INDEX[name]
        joint_pos[j] = hips_pos + scale * ((gpos_c[:, b] - gpos_c[:, S.INDEX["hips"]]) @ W)
    return {"global_rot": G, "hips_pos": hips_pos, "scale": float(scale), "joint_pos": joint_pos}


def locals_from_globals(rig, G):
    """چرخشِ جهانی ⇒ چرخشِ محلیِ هر گره (برای glTF/three.js که چرخشِ محلیِ گره را جایگزین می‌کنند).

    ورودی: rig (والدها)، G (f, n, 4). خروجی: (f, n, 4). والد باید پیش از فرزند بیاید (ترتیبِ ترتیبی).
    """
    out = np.empty_like(G)
    for i in range(len(rig.names)):
        p = rig.parent[i]
        out[:, i] = G[:, i] if p < 0 else Q.mul(Q.conj(G[:, p]), G[:, i])
    return out


def _nearest_mapped_ancestor(rig, i, mapped):
    """نزدیک‌ترین جدِ (والدِ دور) استخوانِ i که نگاشت شده است؛ None اگر نباشد."""
    p = rig.parent[i]
    while p >= 0:
        if p in mapped:
            return p
        p = rig.parent[p]
    return None


def detached_bones(rig, roles):
    """استخوان‌های نگاشت‌شده‌ای که در مدل زیرِ والدِ NM-H22 شان نیستند (مثلِ پای IK زیرِ ریشه): باید جابه‌جایی (location) بگیرند.

    خروجی: مجموعهٔ نمایه‌ها. لگن در این مجموعه نیست (جابه‌جاییِ ریشه جدا حل می‌شود).
    """
    mapped = set(roles.values())
    out = set()
    for name, j in roles.items():
        b = S.INDEX[name]
        pb = S.PARENT[b]
        exp = None
        while pb >= 0:
            if S.BONES[pb] in roles:
                exp = roles[S.BONES[pb]]
                break
            pb = S.PARENT[pb]
        act = _nearest_mapped_ancestor(rig, j, mapped)
        if name != "hips" and exp != act:
            out.add(j)
    return out


def solve_locations(rig, roles, res):
    """جابه‌جاییِ محلیِ استخوان‌ها (قابِ استراحتِ خود استخوان، نسبت به ژستِ والد) برای لگن و استخوان‌های جداشده.

    ورودی: rig، roles، res = خروجیِ from_nmh22 (global_rot، hips_pos، joint_pos). خروجی: dict {نمایه: (f,3)} — در واحدِ فضای جهانیِ مدل.
    فرمول: loc = (G_p·R_p⁻¹·R_b)⁻¹ · (p_مطلوب − (p_p + G_p·R_p⁻¹·(h_b − h_p))).
    """
    G = res["global_rot"]
    f, n = G.shape[0], len(rig.names)
    solve = set(detached_bones(rig, roles)) | {roles["hips"]}
    pos = np.zeros((f, n, 3))
    locs = {}
    for i in sorted(range(n), key=lambda k: rig.depth(k)):
        p = rig.parent[i]
        if p < 0:
            base = np.broadcast_to(rig.pos[i], (f, 3))
            frame = np.broadcast_to(rig.rot[i], (f, 4))
        else:
            d = Q.mul(G[:, p], Q.conj(rig.rot[p]))
            base = pos[:, p] + Q.rotate(d, rig.pos[i] - rig.pos[p])
            frame = Q.mul(d, rig.rot[i])
        if i in solve:
            want = res["hips_pos"] if i == roles["hips"] else res["joint_pos"][i]
            locs[i] = Q.rotate(Q.conj(frame), want - base)
            pos[:, i] = want
        else:
            pos[:, i] = base
    return locs
