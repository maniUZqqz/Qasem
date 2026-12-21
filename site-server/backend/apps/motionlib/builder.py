"""سازندهٔ شخصیت و «حرکت‌ساز» (نوارِ زمانی).

سازندهٔ شخصیت: بدنهٔ آماده (مدلِ کتابخانه با موادِ نام‌دار) + رنگ‌های بدن/مو/چشم/لباس + پیش‌تنظیمِ لباس + قدِ کلی (مقیاسِ یکنواخت).
  پارامترها در ``CharacterModel.build_params`` می‌مانند؛ مدلِ ساخته‌شده فایلِ جدا ندارد (GLBِ بدنه) و در پنل (three.js) و در
  خروجی (Blender روی گره) همان پارامترها اعمال می‌شود.
حرکت‌ساز: نوارِ زمانی از کلیپ‌ها (برش، سرعت، قرینه، هم‌آمیزی) و کلیدهای ژست (پارامترهای انسانی)، لایه‌های زنده‌ساز (نفس، ریزحرکت)،
  نگاهِ سر، حلقه‌کردن ⇒ «ساخت» یک کلیپِ تازهٔ NM-H22 می‌دهد که مثلِ هر کلیپ دیگر قابلِ استفاده و خروجی است.
  مجوز و ذکرِ منبعِ کلیپ‌های استفاده‌شده حفظ می‌شود (CC BY ⇒ ذکرِ نام در کلیپِ ساخته‌شده هم می‌ماند).

نمادهای اصلی: BUILDER_BASES، PRESETS، validate_build، create_built_model، validate_timeline، bake_timeline، merged_licence، licence_strictness، TimelineError.
"""
from __future__ import annotations

import re

import numpy as np

from . import core, ingest, storage
from .models import VIS_PRIVATE, CharacterModel, MotionClip

COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
#: نقش ⇐ الگوی نامِ ماده (بزرگی/کوچکی مهم نیست)
MATERIAL_ROLES = {"skin": r"^skin(_darker)?$", "hair": r"^(hair|hairbase)$", "eyes": r"^eyes?$", "top": r"^(shirt|suit|dress|jacket|lightjacket|tanktop|white)$",
                  "bottom": r"^pants$", "shoes": r"^(shoes|socks|black)$", "accent": r"^(tie|details|tietexture)$"}
BUILDER_BASES = ["man", "woman_casual", "woman_tank_top", "business_man", "man_in_suit", "woman"]
PRESETS = {
    "casual_blue": {"label": "غیررسمی آبی", "colors": {"top": "#3b6ea8", "bottom": "#2b2f3a", "shoes": "#1c1c1c", "accent": "#e0e0e0"}},
    "elegant_black": {"label": "رسمی مشکی", "colors": {"top": "#1a1a1a", "bottom": "#151515", "shoes": "#0d0d0d", "accent": "#8a1c2b"}},
    "fresh_green": {"label": "سبزِ شاداب", "colors": {"top": "#3fa56b", "bottom": "#e8e2d0", "shoes": "#ffffff", "accent": "#f2c94c"}},
    "warm_orange": {"label": "نارنجیِ گرم", "colors": {"top": "#e07a2e", "bottom": "#3a2a20", "shoes": "#2a1f18", "accent": "#fff1d6"}},
    "brand_purple": {"label": "بنفشِ برند", "colors": {"top": "#6d4aff", "bottom": "#1e1b3a", "shoes": "#ffffff", "accent": "#ffd166"}},
}
SKIN_TONES = ["#f1c9a5", "#e0ac84", "#c68642", "#8d5524", "#5c3a1e"]
LIMITS = {"height_scale": (0.85, 1.15)}


class BuildError(ValueError):
    """پارامترِ نامعتبرِ سازنده (پیامِ فارسی)."""


def validate_build(p: dict, library_slugs=None) -> dict:
    """پارامترهای سازنده را وارسی و پاک‌سازی می‌کند. خروجی: dict پاک. خطا: BuildError."""
    p = p or {}
    base = p.get("base")
    avail = library_slugs if library_slugs is not None else set(BUILDER_BASES)
    if base not in avail:
        raise BuildError("بدنهٔ انتخابی در دسترس نیست.")
    out = {"base": base, "height_scale": 1.0, "colors": {}, "preset": p.get("preset") or ""}
    for k, (lo, hi) in LIMITS.items():
        try:
            v = float(p.get(k, 1.0))
        except (TypeError, ValueError):
            raise BuildError("مقدارِ %s عدد نیست." % k)
        out[k] = round(min(hi, max(lo, v)), 3)
    if out["preset"] and out["preset"] not in PRESETS:
        raise BuildError("پیش‌تنظیمِ لباس ناشناخته است.")
    colors = dict(PRESETS[out["preset"]]["colors"]) if out["preset"] else {}
    for role, col in (p.get("colors") or {}).items():
        if role not in MATERIAL_ROLES:
            raise BuildError("نقشِ رنگِ ناشناخته: %s" % role)
        if not COLOR_RE.match(str(col)):
            raise BuildError("رنگِ %s باید به شکلِ #RRGGBB باشد." % role)
        colors[role] = str(col).lower()
    out["colors"] = colors
    return out


def create_built_model(store, user, name: str, params: dict, visibility=VIS_PRIVATE) -> CharacterModel:
    """مدلِ ساخته‌شده با سازنده. خطا: BuildError / IngestError."""
    slugs = set(CharacterModel.objects.filter(kind="library", slug__in=BUILDER_BASES, status="ready").values_list("slug", flat=True))
    clean_p = validate_build(params, slugs)
    base = CharacterModel.objects.get(slug=clean_p["base"])
    ingest._check_quota(store, CharacterModel)
    m = CharacterModel.objects.create(
        slug=ingest._new_slug("b%s" % store.pk, name or "ساخته"), store=store, owner=user, visibility=visibility, name_fa=(name or "شخصیتِ ساخته‌شده")[:160],
        name_en=(name or "Built character")[:160], kind="built", format="glb", licence=base.licence, attribution=base.attribution + " — ساخته‌شده با سازندهٔ شخصیت", source=base.source,
        source_url=base.source_url, triangles=base.triangles, bones=base.bones, materials=base.materials, textures=base.textures, height_m=round(base.height_m * clean_p["height_scale"], 3),
        bone_map=base.bone_map, rig_status="humanoid_ok", report=dict(base.report or {}), build_params=clean_p, base=base, glb=base.glb, thumb=base.thumb, size_bytes=base.size_bytes,
        node_ref=base.node_ref, status="ready")
    return m


# ───────────────────────── حرکت‌ساز

MAX_ITEMS = 40
MAX_TOTAL_SECONDS = 120.0
MAX_KEYS = 100
#: ترتیبِ سخت‌گیری، از سخت‌گیرانه‌ترین به آزادترین. ترکیب همیشه برچسبِ سخت‌گیرانه‌ترین جزء را می‌گیرد؛ مجوزِ ناشناخته
#: هم‌ارزِ «بارگذاریِ کاربر» (سخت‌گیرانه‌ترین) شمرده می‌شود تا هرگز چیزی به‌اشتباه «مالکیتِ عمومی» برچسب نخورد.
#: (پیش‌تر ترتیب برعکس بود و ترکیبِ CC0 با NM-Original یا فایلِ کاربر «CC0» برچسب می‌خورد.)
LICENCE_RANK = ["user-upload", "brand", "CC-BY-4.0", "CMU-free-use", "NM-Original", "CC0-1.0"]


class TimelineError(ValueError):
    """سندِ نامعتبرِ حرکت‌ساز (پیامِ فارسی)."""


def validate_timeline(doc: dict) -> dict:
    """سندِ نوارِ زمانی را وارسی و پاک‌سازی می‌کند. خروجی: dict پاک. خطا: TimelineError."""
    if not isinstance(doc, dict):
        raise TimelineError("سند نامعتبر است.")
    items = doc.get("items") or []
    if not isinstance(items, list) or not items:
        raise TimelineError("حداقل یک قطعه (کلیپ یا ژست) لازم است.")
    if len(items) > MAX_ITEMS:
        raise TimelineError("حداکثر %d قطعه مجاز است." % MAX_ITEMS)
    out_items, total = [], 0.0
    for it in items:
        if not isinstance(it, dict):
            raise TimelineError("قطعهٔ نامعتبر.")
        typ = it.get("type") or ("keys" if "keys" in it else "clip")
        blend = float(min(1.5, max(0.0, float(it.get("blend", 0.25)))))
        if typ == "clip":
            slug = str(it.get("clip") or "")
            if not slug:
                raise TimelineError("کلیپ انتخاب نشده است.")
            trim = it.get("trim")
            if trim is not None:
                if not (isinstance(trim, (list, tuple)) and len(trim) == 2 and 0 <= float(trim[0]) < float(trim[1])):
                    raise TimelineError("بازهٔ برش نامعتبر است.")
                trim = [float(trim[0]), float(trim[1])]
            speed = float(min(3.0, max(0.25, float(it.get("speed", 1.0)))))
            out_items.append({"type": "clip", "clip": slug, "trim": trim, "speed": speed, "mirror": bool(it.get("mirror")), "blend": blend, "repeat": int(min(8, max(1, int(it.get("repeat", 1)))))})
        elif typ == "keys":
            keys = it.get("keys") or []
            if not keys or len(keys) > MAX_KEYS:
                raise TimelineError("کلیدهای ژست نامعتبرند.")
            dur = float(min(30.0, max(0.5, float(it.get("duration", 2.0)))))
            ck = []
            for t, params in keys:
                if not isinstance(params, dict):
                    raise TimelineError("کلیدِ ژست نامعتبر است.")
                for k, v in params.items():
                    if k not in core.author.PARAMS and (k + "_L") not in core.author.PARAMS:
                        raise TimelineError("پارامترِ ژستِ ناشناخته: %s" % k)
                    float(v)
                if not (0 <= float(t) <= dur):
                    raise TimelineError("زمانِ کلید بیرون از مدتِ قطعه است.")
                ck.append([float(t), {k: float(v) for k, v in params.items()}])
            out_items.append({"type": "keys", "keys": ck, "duration": dur, "blend": blend})
        else:
            raise TimelineError("نوعِ قطعه نامعتبر است.")
    layers = doc.get("layers") or {}
    out = {"fps": 30, "items": out_items, "loop": bool(doc.get("loop")),
           "layers": {"breathing": bool(layers.get("breathing", True)), "micro": float(min(2.0, max(0.0, float(layers.get("micro", 0.5))))),
                      "shift": bool(layers.get("shift", False))},
           "look_at": doc.get("look_at") if isinstance(doc.get("look_at"), (list, tuple)) and len(doc.get("look_at")) == 3 else None}
    return out


def _clip_arrays(c: MotionClip):
    """(rot، root، fps) از فایلِ کلیپ. خطا: TimelineError."""
    blob = storage.read_bytes(c.file)
    if not blob:
        raise TimelineError("فایلِ کلیپِ «%s» پیدا نشد." % c.name_fa)
    rot, root, fps, _meta = core.packfmt.from_bytes_gz(blob)
    return rot, root, fps


def render_timeline(doc: dict, visible_clip_q=None):
    """سندِ نوارِ زمانی ⇒ آرایه‌های NM-H22 (بدونِ ذخیره). خروجی: (rot، root، سندِ پاک، فهرستِ کلیپ‌های استفاده‌شده). خطا: TimelineError.

    visible_clip_q: Qِ دیدپذیریِ کاربر (کلیپی که نمی‌بیند نمی‌تواند استفاده کند)."""
    d = validate_timeline(doc)
    pieces, used = [], []
    total = 0.0
    for it in d["items"]:
        if it["type"] == "clip":
            qs = MotionClip.objects.filter(slug=it["clip"], status="ready")
            if visible_clip_q is not None:
                qs = qs.filter(visible_clip_q)
            c = qs.first()
            if c is None:
                raise TimelineError("کلیپِ «%s» در دسترس نیست." % it["clip"])
            used.append(c)
            rot, root, fps = _clip_arrays(c)
            if it["trim"]:
                a, b = int(it["trim"][0] * fps), min(rot.shape[0] - 1, int(it["trim"][1] * fps))
                if b - a < 3:
                    raise TimelineError("بازهٔ برش بسیار کوتاه است.")
                rot, root = core.clean.trim(rot, root, a, b)
            if abs(it["speed"] - 1.0) > 1e-3:
                rot, root, fps = core.clean.speed_change(rot, root, fps, it["speed"])
            if it["mirror"]:
                rot, root = core.clean.mirror(rot, root)
            for _ in range(it["repeat"] - 1):
                rot, root = core.natural.crossfade(rot, root, rot, root, 6)
            if abs(fps - 30.0) > 1e-3:
                rot, root = core.clean.resample(rot, root, fps, 30.0)
        else:
            rot, root = core.author.build([(t, p) for t, p in it["keys"]], it["duration"], fps=30.0)
        total += rot.shape[0] / 30.0
        if total > MAX_TOTAL_SECONDS:
            raise TimelineError("مدتِ کلِ حرکت از %d ثانیه بیشتر است." % MAX_TOTAL_SECONDS)
        pieces.append((rot, root, it["blend"]))
    rot, root = pieces[0][0], pieces[0][1]
    for r, p, blend in pieces[1:]:
        rot, root = core.natural.crossfade(rot, root, r, p, max(2, int(blend * 30)))
    lay = d["layers"]
    if lay["breathing"] or lay["micro"] > 0 or lay["shift"]:
        rot, root = core.natural.apply_layers(rot, root, 30.0, breathing_on=lay["breathing"], micro=lay["micro"], shift=lay["shift"], seed=len(pieces))
    if d["look_at"]:
        rot = core.natural.look_at(rot, root, np.array(d["look_at"], dtype=float))
    if d["loop"] and rot.shape[0] > 12:
        b = min(10, rot.shape[0] // 4)
        w = np.linspace(0, 1, b + 2)[1:-1]
        w = (w * w * (3 - 2 * w))[:, None]
        rot = rot.copy()
        rot[-b:] = core.quat.slerp(rot[-b:], np.broadcast_to(rot[0], rot[-b:].shape), np.broadcast_to(w, (b, 1)))
    return rot, root, d, used


def licence_strictness(licence: str) -> int:
    """جایگاهِ سخت‌گیریِ یک مجوز در LICENCE_RANK (۰ = سخت‌گیرانه‌ترین). مجوزِ ناشناخته ⇒ ۰ (مثلِ بارگذاریِ کاربر)."""
    return LICENCE_RANK.index(licence) if licence in LICENCE_RANK else 0


def merged_licence(used) -> tuple:
    """مجوز و ذکرِ منبعِ ترکیبِ چند کلیپ.

    ورودی: کلیپ‌های استفاده‌شده (هر شیء با licence و attribution). خروجی: (licence، attribution).
    licence = سخت‌گیرانه‌ترین مجوزِ اجزا (LICENCE_RANK)؛ فهرستِ خالی ⇒ «user-upload» (فقط ژست‌های کلیدیِ خودِ کاربر؛ مالکش سازنده است).
    attribution = همهٔ ذکرِ منبع‌های یکتا، از جمله هشدارِ «بارگذاریِ کاربر» (عمداً حذف نمی‌شود: مجوزِ آن جزء با بارگذارنده است).
    """
    used = list(used)
    lic = min((c.licence for c in used), key=licence_strictness, default="user-upload")
    if lic not in LICENCE_RANK:
        lic = "user-upload"
    attribs = []
    for c in used:
        a = (c.attribution or "").strip()
        if a and a not in attribs:
            attribs.append(a)
    return lic, (" | ".join(attribs) if attribs else "ساخته‌شده با حرکت‌سازِ NM")


def bake_timeline(doc: dict, *, store, user, name: str, category="other", visibility=VIS_PRIVATE, visible_clip_q=None) -> MotionClip:
    """نوارِ زمانی را به یک کلیپِ NM-H22 می‌پزد و ذخیره می‌کند. خطا: TimelineError / IngestError."""
    rot, root, d, used = render_timeline(doc, visible_clip_q)
    lic, attribution = merged_licence(used)
    src_lics = sorted({c.licence for c in used}, key=licence_strictness)
    clip = ingest.store_clip(rot, root, 30.0, store=store, user=user, name=name, category=category, kind="built", source="builder", licence=lic,
                             attribution=attribution, visibility=visibility, try_loop=False, max_sec=MAX_TOTAL_SECONDS, lock=False)
    clip.loopable = bool(d["loop"]) or clip.loopable
    clip.stats = dict(clip.stats or {}, source_licences=src_lics)       # مجوزِ همهٔ اجزا برای شفافیت (برچسب = سخت‌گیرانه‌ترین)
    clip.save(update_fields=["loopable", "stats"])
    return clip
