"""پل به «ویدیوی سه‌بعدی» (up3d): کلیپ‌های کتابخانه ⇒ بستهٔ دارایی (asset pack) از نوعِ «motion» با فایلِ BVH.

موتورِ up3d از قبل «کلیپ» (BVH/FBX) را روی هر بازیگرِ MPFB بازهدف‌گیری می‌کند (clips.py)؛ این ماژول فقط کلیپ‌های NM-H22 را به BVH
(نقشهٔ استخوانِ engine/rigs/nmh22.json) می‌نویسد و manifest می‌سازد تا در انتخابگرِ حرکتِ ویرایشگر/پروژه‌های up3d دیده شوند
و روی گره هم (processing/engine) همان‌ها رندر شوند. مجوز و ذکرِ منبع در manifest.license و توضیح می‌آید.
نصب: data/asset-packs/motionlib/motions/<id>/{manifest.json، <id>.bvh} + pack.json؛ سپس stamp تازه می‌شود تا دفترِ دارایی‌ها دوباره بخواند.

نمادهای اصلی: PACK_ID، sync_pack، remove_pack، manifest_for، natural_slugs، DEFAULT_CATEGORIES.
"""
from __future__ import annotations

import json
import os
import shutil

from . import core, storage
from .models import MotionClip

PACK_ID = "motionlib"
DEFAULT_CATEGORIES = ("gesture", "talk", "present", "idle", "emotion", "walk", "daily")
UP3D_CAT = {"gesture": "gesture", "talk": "gesture", "present": "gesture", "idle": "base", "emotion": "gesture", "walk": "locomotion", "run": "locomotion",
            "daily": "gesture", "dance": "gesture", "sports": "gesture"}
CHANNELS = {"walk": ["spine", "neck", "arms", "legs", "root"], "run": ["spine", "neck", "arms", "legs", "root"]}


def natural_slugs() -> set:
    """شناسهٔ کلیپ‌هایی که قالب‌های up3d جایگزینِ طبیعیِ حرکت‌های رویه‌ای می‌گیرند (up3d.templates.NATURAL_FOR). خروجی: set."""
    try:
        from up3d.templates import NATURAL_FOR
    except Exception:  # noqa: BLE001 — موتورِ up3d نصب نیست
        return set()
    return {slug for cands in NATURAL_FOR.values() for slug in cands}


def _packs_dir() -> str:
    """پوشهٔ بسته‌های up3d (از خودِ ماژولِ up3d.packs)."""
    from up3d import packs
    return packs.packs_dir()


def manifest_for(c: MotionClip) -> dict:
    """manifest ِ up3d برای یک کلیپ. مدت از خودِ کلیپ؛ مجوز و ذکرِ منبع در license و description."""
    d = round(max(0.8, min(30.0, c.duration)), 2)
    cat = UP3D_CAT.get(c.category, "gesture")
    return {
        "id": c.slug, "kind": "motion", "version": 1,
        "name": {"fa": c.name_fa, "en": c.name_en or c.name_fa},
        "description": {"fa": "از کتابخانهٔ حرکت NM — %s. %s" % (c.category, c.attribution), "en": c.attribution or "NM motion library"},
        # کلیپِ حلقه‌شدنی (ایستادن، حرف‌زدن) تا ۳۰ ثانیه تکرار می‌شود تا جایگزینِ «idle» ِ قالب‌ها با گفتارِ بلند هم کوتاه نیاید
        "category": cat, "duration": {"min": round(d * 0.6, 2) if d > 1.4 else d, "default": d,
                                      "max": 30.0 if c.loopable else round(min(60.0, d * 1.6), 2)},
        "source": {"type": "clip", "file": c.slug + ".bvh", "rig": "auto", "channels": CHANNELS.get(c.category, ["spine", "neck", "arms"]),
                   "loop": bool(c.loopable), "speed": 1.0},
        "pose": {"start": "stand", "end": "stand"}, "hands": {"uses": "none"},
        "license": "%s — %s" % (c.licence, (c.attribution or "")[:300]), "order": 200,
    }


def sync_pack(categories=DEFAULT_CATEGORIES, limit: int = 80, max_seconds: float = 12.0, log=print) -> dict:
    """کلیپ‌های آمادهٔ کتابخانه (global) را به بستهٔ up3d می‌نویسد (idempotent) و دفترِ up3d را تازه می‌کند.

    خروجی: {written، removed، pack_dir}.
    """
    root = os.path.join(_packs_dir(), PACK_ID)
    mdir = os.path.join(root, "motions")
    os.makedirs(mdir, exist_ok=True)
    qs = list(MotionClip.objects.filter(visibility="global", status="ready", category__in=list(categories), duration__lte=max_seconds).order_by("category", "name_fa")[:limit])
    have = {c.slug for c in qs}
    # کلیپ‌هایی که قالب‌های up3d به‌عنوانِ حرکتِ طبیعیِ پیش‌فرض می‌خواهند (templates.NATURAL_FOR) همیشه در بسته باشند
    qs += [c for c in MotionClip.objects.filter(visibility="global", status="ready", slug__in=sorted(natural_slugs())) if c.slug not in have]
    want = set()
    for c in qs:
        blob = storage.read_bytes(c.file)
        if not blob:
            continue
        rot, root_t, fps, _ = core.packfmt.from_bytes_gz(blob)
        d = os.path.join(mdir, c.slug)
        os.makedirs(d, exist_ok=True)
        core.bvh.write_nmh22(os.path.join(d, c.slug + ".bvh"), rot, root_t, fps)
        with open(os.path.join(d, "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(manifest_for(c), fh, ensure_ascii=False, indent=1)
        want.add(c.slug)
    removed = 0
    for name in os.listdir(mdir):
        if name not in want:
            shutil.rmtree(os.path.join(mdir, name), ignore_errors=True)
            removed += 1
    with open(os.path.join(root, "pack.json"), "w", encoding="utf-8") as fh:
        json.dump({"id": PACK_ID, "name": "کتابخانهٔ حرکت NM", "description": "حرکت‌های طبیعی با مجوزِ تجاریِ آزاد (CMU، 100STYLE، Quaternius CC0، NM Original)",
                   "enabled": True}, fh, ensure_ascii=False, indent=1)
    from up3d import packs
    packs.touch_stamp()
    log("motionlib→up3d: %d motions written, %d removed" % (len(want), removed))
    return {"written": len(want), "removed": removed, "pack_dir": root}


def remove_pack() -> bool:
    """بستهٔ motionlib را از up3d برمی‌دارد. خروجی: bool (بود/نبود)."""
    root = os.path.join(_packs_dir(), PACK_ID)
    if not os.path.isdir(root):
        return False
    shutil.rmtree(root, ignore_errors=True)
    from up3d import packs
    packs.touch_stamp()
    return True
