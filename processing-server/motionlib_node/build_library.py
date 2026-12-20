"""ساختِ کتابخانهٔ حرکت و مدل از منبع‌های دریافت‌شده (روی سرورِ پردازش) — اجرای یک‌باره و ازسرگیر.

ورودی: <root>/src (خروجیِ fetch_sources.py) + کلیپ‌های دست‌کلیدیِ NM Original (motionlib_core.author).
خروجی: <root>/pack/  شاملِ  clips/<id>.nmclip  ·  thumbs/<id>.jpg  ·  models/<slug>/model.glb + meta.json  ·  catalog.json.
هر کلیپ: بازهدف‌گیری به NM-H22 ⇒ ۳۰fps ⇒ هموارسازی ⇒ جهتِ شروع ⇒ زمین ⇒ رفعِ لغزشِ پا (IK) ⇒ (برای حرکت‌های چرخه‌ای) حلقه‌کردن ⇒ آمار.
مجوز و ارجاعِ هر کلیپ در catalog.json می‌آید و در پنل نشان داده می‌شود.

    python build_library.py [--only cmu,100style,ual,quaternius,author,models] [--limit N]
"""
import json
import os
import re
import shutil
import sys
import time
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from motionlib_core import author, bvh, clean, gltf, packfmt, pipeline, retarget, stickfig  # noqa: E402
from motionlib_core import skeleton as S  # noqa: E402

ROOT = os.environ.get("NM_MOTIONLIB_ROOT", r"C:\NM-Server\node-data\motionlib")
SRC = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "pack")
FPS = 30.0

CAT_FA = {"idle": "ایستاده", "walk": "راه رفتن", "run": "دویدن", "jump": "پریدن", "gesture": "اشاره و تعارف", "talk": "سخن‌گفتن",
          "present": "معرفی محصول", "emotion": "احساسات", "dance": "رقص", "sit": "نشستن", "sports": "ورزش", "daily": "کارهای روزمره",
          "style": "سبک‌های راه رفتن", "action": "اکشن", "other": "سایر"}
TR = [("direct traffic", "راهنمایی ترافیک"), ("explain with hand gestures", "توضیح با حرکات دست"), ("conversation", "گفت‌وگو"),
      ("walk", "راه رفتن"), ("run/jog", "دویدن"), ("jog", "دویدن آرام"), ("run", "دویدن"), ("jump", "پریدن"), ("hop", "لی‌لی"), ("wave", "دست تکان دادن"),
      ("point", "اشاره"), ("laugh", "خندیدن"), ("happy", "شاد"), ("sad", "غمگین"), ("angry", "عصبانی"), ("arguing", "جر و بحث"), ("dance", "رقص"),
      ("salsa", "سالسا"), ("charleston", "چارلستون"), ("sit", "نشستن"), ("stand up", "برخاستن"), ("stand", "ایستادن"), ("drink", "نوشیدن"),
      ("phone", "تلفن"), ("stretch", "کش‌وقوس"), ("kick", "لگد"), ("punch", "مشت"), ("basketball", "بسکتبال"), ("soccer", "فوتبال"),
      ("golf", "گلف"), ("throw", "پرتاب"), ("thinker", "متفکر"), ("bend", "خم‌شدن"), ("suitcase", "چمدان"), ("wait for bus", "انتظار برای اتوبوس"),
      ("look around", "نگاه به اطراف"), ("swim", "شنا"), ("skate", "اسکیت")]

CMU_ATTR = ("The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217. "
            "BVH conversion by Bruce Hahne (cgspeed.com).")
S100_ATTR = "100STYLE dataset — Ian Mason, Sebastian Starke, Taku Komura (2022), CC BY 4.0, https://doi.org/10.5281/zenodo.8127870"
Q_ATTR = "Quaternius (quaternius.com) — CC0 1.0 Universal (public domain dedication)"

CYCLIC = {"walk", "run", "idle", "style"}


def fa_of(desc):
    """ترجمهٔ جزئیِ توضیحِ انگلیسیِ CMU به فارسی (واژه‌های شناخته‌شده)؛ نشناخته ⇒ همان انگلیسی."""
    d = desc.lower()
    parts = []
    for en, fa in TR:
        if en in d and fa not in parts:
            parts.append(fa)
            d = d.replace(en, " ")
    return " و ".join(parts[:3]) if parts else desc[:40]


def finish(rot, root, fps_in, cat, max_sec=20.0, try_loop=False, min_loop=0.8):
    """زنجیرهٔ پاک‌سازیِ مشترک (motionlib_core.pipeline.finish) ⇒ (rot، root، آمار، loopable)."""
    return pipeline.finish(rot, root, fps_in, max_sec=max_sec, try_loop=try_loop, min_loop=min_loop)


def save_clip(out, cid, rot, root, meta_pub):
    """کلیپ و بندانگشتی را می‌نویسد و ردیفِ کاتالوگ را برمی‌گرداند."""
    os.makedirs(os.path.join(out, "clips"), exist_ok=True)
    os.makedirs(os.path.join(out, "thumbs"), exist_ok=True)
    size = packfmt.save_gz(os.path.join(out, "clips", cid + ".nmclip"), rot, root, FPS, {"id": cid, "loop": meta_pub.get("loopable", False)})
    try:
        im = stickfig.contact_sheet(rot, root, n=5, size=96, side=False)
        im.convert("RGB").save(os.path.join(out, "thumbs", cid + ".jpg"), quality=70)
    except Exception:  # noqa: BLE001
        pass
    row = dict(meta_pub)
    row["id"] = cid
    row["bytes"] = size
    return row


def from_bvh(path, rest_frame, skip, overrides=None):
    """BVH ⇒ (rot، root، fps_in)."""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        src = bvh.parse(fh.read())
    r = retarget.to_nmh22(src, rest_frame=rest_frame, skip_frames=skip, overrides=overrides)
    return r["rot"], r["root"], r["fps"]


def do_cmu(out, limit):
    """کلیپ‌های CMU."""
    d = os.path.join(SRC, "cmu")
    sel = json.load(open(os.path.join(d, "selection.json"), encoding="utf-8"))
    rows, fails = [], []
    for it in sel[:limit]:
        cid_raw = it["id"]
        p = os.path.join(d, cid_raw + ".bvh")
        if not os.path.isfile(p):
            continue
        try:
            cat = it["cat"]
            rot, root, fps_in = from_bvh(p, 0, 1)
            rot, root, st, loop = finish(rot, root, fps_in, cat, max_sec=18.0, try_loop=cat in CYCLIC, min_loop=0.9)
            meta = {"name_en": "%s — CMU %s" % (it["desc"], cid_raw), "name_fa": "%s: %s (CMU %s)" % (CAT_FA.get(cat, cat), fa_of(it["desc"]), cid_raw),
                    "category": cat, "tags": sorted(set([cat, CAT_FA.get(cat, cat)] + re.findall(r"[a-z]{4,}", it["desc"].lower())[:4])),
                    "source": "cmu", "source_ref": cid_raw, "licence": "CMU-free-use", "attribution": CMU_ATTR, "loopable": loop, "kind": "mocap",
                    "orig_desc": it["desc"], **st}
            rows.append(save_clip(out, "cmu_" + cid_raw, rot, root, meta))
        except Exception as e:  # noqa: BLE001
            fails.append((cid_raw, str(e)[:120]))
    return rows, fails


def pick_window(rot, root, fps, seconds):
    """پنجرهٔ مستقیم‌ترین و پایدارترین بخش (کمترین تغییرِ جهت): (شروع، پایان) به فریم."""
    n = rot.shape[0]
    w = int(seconds * fps)
    if n <= w:
        return 0, n - 1
    _, g = S.fk(rot[::5], root[::5])
    hips = rot[:, 0]
    fwd = Q_rotate(hips)
    yaw = np.unwrap(np.arctan2(fwd[:, 0], fwd[:, 2]))
    best, bi = 1e9, 0
    for i in range(int(2 * fps), n - w, int(fps / 2)):
        d = abs(yaw[i + w] - yaw[i]) + 0.4 * np.abs(np.diff(yaw[i:i + w:5])).sum()
        if d < best:
            best, bi = d, i
    return bi, bi + w


def Q_rotate(q):
    """بردارِ «جلو» (0,0,1) چرخانده با q (n,4)."""
    from motionlib_core import quat as Q
    return Q.rotate(q, np.array([0.0, 0.0, 1.0]))


STYLES = {"Neutral": ("خنثی", "neutral"), "Happy": ("شاد", "emotion"), "Proud": ("با غرور", "emotion"), "Depressed": ("غمگین", "emotion"),
          "Angry": ("عصبانی", "emotion"), "Tired": ("خسته", "emotion"), "Elated": ("سرخوش", "emotion"), "Hurried": ("عجول", "emotion"),
          "Jaunty": ("بشاش", "emotion"), "Sneaky": ("دزدکی", "style"), "Old": ("پیر", "style"), "Strutting": ("با فیس و افاده", "style"),
          "Heavyset": ("درشت‌هیکل", "style"), "Childlike": ("کودکانه", "style"), "Robot": ("رباتی", "style"), "Zombie": ("زامبی", "style"),
          "Rushed": ("با عجله", "emotion"), "HandsInPockets": ("دست‌ها در جیب", "style"), "ArmsFolded": ("دست به سینه", "style"),
          "Akimbo": ("دست به کمر", "style"), "GracefulArms": ("با دست‌های برازنده", "style"), "Phone": ("با گوشی", "style")}
FT = {"FW": ("walk", "راه رفتن به جلو", "Forward walk", 7.0), "FR": ("run", "دویدن به جلو", "Forward run", 5.0), "ID": ("idle", "ایستاده", "Idle", 8.0)}


def do_100style(out, limit):
    """کلیپ‌های 100STYLE."""
    d = os.path.join(SRC, "100style")
    rows, fails = [], []
    files = sorted(f for f in os.listdir(d) if f.endswith(".bvh"))[:limit]
    for f in files:
        m = re.match(r"([A-Za-z]+)_(FW|FR|ID)\.bvh$", f)
        if not m or m.group(1) not in STYLES:
            continue
        style, ft = m.group(1), m.group(2)
        cat0, fa_ft, en_ft, secs = FT[ft]
        try:
            rot, root, fps_in = from_bvh(os.path.join(d, f), None, 0)
            r30, p30 = clean.resample(rot, root, fps_in, FPS)
            s, e = pick_window(r30, p30, FPS, secs + 2.0)
            rot, root = r30[s:e + 1], p30[s:e + 1]
            fa_style, sk = STYLES[style]
            rot, root, st, loop = finish(rot, root, FPS, cat0, max_sec=secs + 2, try_loop=True, min_loop=1.0)
            cat = "emotion" if sk == "emotion" and cat0 != "idle" else ("style" if sk == "style" else cat0)
            if cat0 == "idle":
                cat = "idle"
            meta = {"name_en": "%s — %s style" % (en_ft, style), "name_fa": "%s — سبکِ %s" % (fa_ft, fa_style), "category": cat,
                    "tags": sorted({cat0, cat, "سبک", fa_style, style.lower(), CAT_FA.get(cat, cat)}), "source": "100style", "source_ref": f[:-4],
                    "licence": "CC-BY-4.0", "attribution": S100_ATTR, "loopable": loop, "kind": "mocap", "style": style, **st}
            rows.append(save_clip(out, "style_%s_%s" % (style.lower(), ft.lower()), rot, root, meta))
        except Exception as e:  # noqa: BLE001
            fails.append((f, str(e)[:120]))
    return rows, fails


def gltf_clips(path, trusted=True):
    """فایل glTF/GLB ⇒ (g، فهرستِ (نام، Source))."""
    data = gltf.inline_gltf(path) if path.endswith(".gltf") else open(path, "rb").read()
    g = gltf.load_bytes(data)
    return g, gltf.clips(g, fps=FPS)


UAL_SKIP = ("Pistol", "Hit_", "Death", "Spell", "Sword", "Swim", "Driving", "Fixing", "A_TPose")
UAL_CAT = {"Idle_Talking": "talk", "Sitting_Talking": "talk", "Idle_Loop": "idle", "Idle_Torch": "idle", "Walk": "walk", "Jog": "run", "Sprint": "run",
           "Dance": "dance", "Jump": "jump", "Crouch": "action", "Sitting": "sit", "Interact": "gesture", "PickUp": "daily", "Punch": "sports",
           "Push": "daily", "Roll": "action"}
UAL_FA = {"Idle_Talking_Loop": "حرف‌زدن ایستاده", "Sitting_Talking_Loop": "حرف‌زدن نشسته", "Idle_Loop": "ایستادن", "Idle_Torch_Loop": "ایستادن با چراغ‌قوه",
          "Walk_Formal_Loop": "راه رفتنِ رسمی", "Walk_Loop": "راه رفتن", "Jog_Fwd_Loop": "دویدن آرام", "Sprint_Loop": "دویدنِ تند", "Dance_Loop": "رقص",
          "Jump_Loop": "پرش", "Jump_Start": "شروعِ پرش", "Jump_Land": "فرود", "Crouch_Fwd_Loop": "خزیدن به جلو", "Crouch_Idle_Loop": "خمیده ایستادن",
          "Sitting_Idle_Loop": "نشستن", "Sitting_Enter": "نشستن (ورود)", "Sitting_Exit": "برخاستن", "Interact": "تعامل با شیء", "PickUp_Table": "برداشتن از میز",
          "Punch_Cross": "مشت", "Punch_Jab": "مشتِ سریع", "Punch_Enter": "آماده‌شدن برای مشت", "Push_Loop": "هل‌دادن", "Roll": "غلت", "Roll_RM": "غلت"}


def do_ual(out, limit):
    """کلیپ‌های Quaternius Universal Animation Library (CC0)."""
    p = os.path.join(SRC, "ual", "AnimationLibrary_Godot_Standard.gltf")
    rows, fails = [], []
    g, cl = gltf_clips(p)
    for name, src in cl[:limit]:
        if any(name.startswith(k) for k in UAL_SKIP):
            continue
        try:
            rig, _ = retarget.rig_from_bvh(src)
            r = retarget.to_nmh22(src)
            cat = next((v for k, v in UAL_CAT.items() if name.startswith(k)), "other")
            loop_hint = name.endswith("_Loop")
            rot, root, st, loop = finish(r["rot"], r["root"], r["fps"], cat, max_sec=12.0, try_loop=False)
            if loop_hint:
                loop = True
                st = clean.clip_stats(rot, root, FPS, loopable=True)
            fa = UAL_FA.get(name, name.replace("_", " "))
            meta = {"name_en": name.replace("_", " ") + " (Quaternius UAL)", "name_fa": "%s: %s" % (CAT_FA.get(cat, cat), fa), "category": cat,
                    "tags": sorted({cat, CAT_FA.get(cat, cat), "quaternius"}), "source": "quaternius_ual", "source_ref": name, "licence": "CC0-1.0",
                    "attribution": Q_ATTR + " — Universal Animation Library (Standard)", "loopable": loop, "kind": "keyframed", **st}
            rows.append(save_clip(out, "ual_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_"), rot, root, meta))
        except Exception as e:  # noqa: BLE001
            fails.append((name, str(e)[:120]))
    return rows, fails


QCLIPS = [("astronaut", "Wave", "gesture", "دست تکان دادن", False), ("astronaut", "Yes", "emotion", "بله (تکان‌دادنِ سر)", False),
          ("astronaut", "No", "emotion", "نه (تکان‌دادنِ سر)", False), ("business_man", "Interact", "gesture", "تعامل", False),
          ("man", "Man_Clapping", "gesture", "کف‌زدن", True), ("woman", "Female_Clapping", "gesture", "کف‌زدن (زن)", True)]


def do_quaternius(out, limit):
    """چند کلیپِ گزیده از GLB شخصیت‌های Quaternius (CC0)."""
    rows, fails = [], []
    cache = {}
    for key, anim, cat, fa, loop_hint in QCLIPS[:limit]:
        try:
            if key not in cache:
                cache[key] = gltf_clips(os.path.join(SRC, "models", key + ".glb"))[1]
            src = next(s for n, s in cache[key] if n.split("|")[-1] == anim)
            r = retarget.to_nmh22(src)
            rot, root, st, loop = finish(r["rot"], r["root"], r["fps"], cat, max_sec=8.0)
            if loop_hint:
                loop = True
                st = clean.clip_stats(rot, root, FPS, loopable=True)
            meta = {"name_en": "%s (Quaternius)" % anim, "name_fa": "%s: %s" % (CAT_FA.get(cat, cat), fa), "category": cat,
                    "tags": sorted({cat, CAT_FA.get(cat, cat), "quaternius"}), "source": "quaternius_chars", "source_ref": "%s/%s" % (key, anim),
                    "licence": "CC0-1.0", "attribution": Q_ATTR, "loopable": loop, "kind": "keyframed", **st}
            rows.append(save_clip(out, "q_%s_%s" % (key, anim.lower()), rot, root, meta))
        except Exception as e:  # noqa: BLE001
            fails.append((key + "/" + anim, str(e)[:120]))
    return rows, fails


def do_author(out, limit):
    """کلیپ‌های دست‌کلیدیِ NM Original."""
    from motionlib_core import natural
    rows, fails = [], []
    for cid in list(author.LIBRARY)[:limit]:
        try:
            rot, root, c = author.make(cid)
            rot, root = natural.apply_layers(rot, root, FPS, breathing_on=True, micro=0.6, shift=False, seed=hash(cid) % 1000)
            rot, root, _ = clean.ground_fit(rot, root)
            st = clean.clip_stats(rot, root, FPS, loopable=c["loop"])
            meta = {"name_en": c["name_en"], "name_fa": c["name_fa"], "category": c["category"], "tags": sorted(set(c["tags"] + [CAT_FA.get(c["category"], "")])),
                    "source": "nm_original", "source_ref": cid, "licence": "NM-Original", "attribution": "NM — دست‌کلیدیِ اختصاصی (NM Original)",
                    "loopable": bool(c["loop"]), "kind": "keyframed", **st}
            rows.append(save_clip(out, "nm_" + cid, rot, root, meta))
        except Exception as e:  # noqa: BLE001
            fails.append((cid, str(e)[:120] + traceback.format_exc()[-200:]))
    return rows, fails


MODELS_FA = {"business_man": "مرد کسب‌وکار", "man_in_suit": "مرد با کت‌وشلوار", "woman_in_dress": "زن با لباس مجلسی", "woman_casual": "زن (غیررسمی)",
             "casual_character": "شخصیتِ غیررسمی", "adventurer": "ماجراجو", "woman": "زن", "man": "مرد", "worker": "کارمند", "anne": "آنه (چیبی)",
             "woman_tank_top": "زن با تاپ", "astronaut": "فضانورد"}


def do_models(out):
    """مدل‌های کتابخانه: بررسی، نگاشتِ استخوان‌ها، کپیِ GLB و فراداده."""
    rows, fails = [], []
    rep = json.load(open(os.path.join(SRC, "fetch.json"), encoding="utf-8")).get("models", [])
    info = {m["key"]: m for m in rep if isinstance(m, dict)}
    for f in sorted(os.listdir(os.path.join(SRC, "models"))):
        if not f.endswith(".glb"):
            continue
        key = f[:-4]
        try:
            data = open(os.path.join(SRC, "models", f), "rb").read()
            g = gltf.load_bytes(data)
            sm = gltf.summary(g)
            src, nodes = gltf.rig_and_source(g)
            rig, _ = retarget.rig_from_bvh(src)
            roles = retarget.auto_map(rig)
            W = retarget.canonical_frame(rig, roles)
            height = float(((rig.pos[roles["head"]] - rig.pos[roles["leftFoot"]]) @ W.T)[1]) * (1.0)
            scale = S.HEIGHT / max(height * 1.12, 1e-6)
            d = os.path.join(out, "models", key)
            os.makedirs(d, exist_ok=True)
            shutil.copyfile(os.path.join(SRC, "models", f), os.path.join(d, "model.glb"))
            bone_map = {k: rig.names[v] for k, v in roles.items()}
            meta = {"slug": key, "name_fa": MODELS_FA.get(key, key), "name_en": info.get(key, {}).get("name", key), "kind": "library", "format": "glb",
                    "licence": "CC0-1.0", "attribution": "%s — Quaternius, CC0 1.0 — %s" % (info.get(key, {}).get("name", key), info.get(key, {}).get("page", "")),
                    "source": "quaternius_chars", "source_url": info.get(key, {}).get("page", ""), "triangles": sm["triangles"], "bones": sm["bones"],
                    "materials": sm["materials"], "textures": sm["textures"], "morph_targets": sm["morph_targets"], "bone_map": bone_map,
                    "humanoid": {"mapped": len(roles), "missing": [b for b in S.BONES if b not in roles]}, "height_m": round(height, 3),
                    "bytes": len(data), "rig_status": "humanoid_ok"}
            json.dump(meta, open(os.path.join(d, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            rows.append(meta)
        except Exception as e:  # noqa: BLE001
            fails.append((key, str(e)[:150]))
    return rows, fails


def main():
    """نقطهٔ ورود: ساختِ pack/ و catalog.json."""
    only = None
    limit = 10 ** 6
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1].split(",")
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    os.makedirs(OUT, exist_ok=True)
    cat_path = os.path.join(OUT, "catalog.json")
    catalog = json.load(open(cat_path, encoding="utf-8")) if os.path.isfile(cat_path) else {"clips": [], "models": [], "fails": {}}
    steps = [("author", lambda: do_author(OUT, limit)), ("ual", lambda: do_ual(OUT, limit)), ("quaternius", lambda: do_quaternius(OUT, limit)),
             ("cmu", lambda: do_cmu(OUT, limit)), ("100style", lambda: do_100style(OUT, limit)), ("models", lambda: do_models(OUT))]
    for key, fn in steps:
        if only and key not in only:
            continue
        t0 = time.time()
        rows, fails = fn()
        if key == "models":
            catalog["models"] = rows
        else:
            src_ids = {r["source"] for r in rows}
            catalog["clips"] = [c for c in catalog["clips"] if c["source"] not in src_ids and not (key == "author" and c["source"] == "nm_original")] + rows
        catalog["fails"][key] = fails
        print("%s: %d ok, %d failed (%.0fs)" % (key, len(rows), len(fails), time.time() - t0), flush=True)
        for f in fails[:8]:
            print("   FAIL", f, flush=True)
        json.dump(catalog, open(cat_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("TOTAL clips", len(catalog["clips"]), "models", len(catalog["models"]))
    print("DONE")


if __name__ == "__main__":
    main()
