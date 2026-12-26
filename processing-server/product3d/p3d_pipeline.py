#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""لولهٔ کاملِ «عکس محصول ← مدلِ سه‌بعدی» روی سرورِ پردازش (فرایندِ مستقل؛ با پایتونِ محیطِ venvs/product3d).

    python p3d_pipeline.py <job.json>

job.json: {data، blender، work، out، photos [مسیر]، engine، quality، dims_cm، material، lods، formats، render، tex ...}.
گام‌ها: ۱) آماده‌سازیِ عکس‌ها (حذفِ پس‌زمینه) ۲) موتورِ تصویر←سه‌بعدی (p3d_infer، فرایندِ جدا) ۳) جهت‌یابی با سیلوئت ۴) Blender build
۵) Blender render + encode (+ GIF) ۶) QC و حکمِ فارسی ۷) بسته‌بندی (OBJ zip، پوستر، result.json).

خروجی روی stdout: «NMPROGRESS <کسر> <پیام>» و در پایان «NMRESULT {json}» یا «NMERROR {json}» (همان قراردادِ سایرِ موتورهای سرورِ پردازش).
نتیجهٔ کامل در <out>/result.json هم نوشته می‌شود.

Whole product-photo-to-3D pipeline as one process (called by product3d_jobs.py). stdout protocol: NMPROGRESS / NMRESULT / NMERROR.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p3d_mesh as M  # noqa: E402
import p3d_prep  # noqa: E402
import p3d_qc  # noqa: E402

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0
VERSION = "1.1"

#: کیفیتِ رندر: {size تصویر، samples، turntable_frames، turntable_size، turntable_samples}
RENDER_PRESETS = {
    "draft": {"size": 640, "samples": 12, "turntable_frames": 36, "turntable_size": 480, "turntable_samples": 8},
    "standard": {"size": 1080, "samples": 32, "turntable_frames": 72, "turntable_size": 720, "turntable_samples": 16},
    "high": {"size": 1440, "samples": 64, "turntable_frames": 96, "turntable_size": 1080, "turntable_samples": 32},
}
#: کیفیتِ مدل: LOD ها و اندازهٔ بافت
MODEL_PRESETS = {
    "draft": {"lods": {"web": 8000, "high": 40000}, "tex": {"web": 1024, "high": 1024}},
    "standard": {"lods": {"web": 20000, "high": 100000}, "tex": {"web": 1024, "high": 2048}},
    "high": {"lods": {"web": 30000, "high": 200000}, "tex": {"web": 2048, "high": 4096}},
}
#: برچسبِ فایل‌ها (نقش) برای پنل
ROLES = {"web.glb": "web_glb", "web.usdz": "web_usdz", "model_high.glb": "high_glb", "model.fbx": "fbx", "model_obj.zip": "obj", "model.blend": "blend",
         "turntable.mp4": "turntable", "turntable.gif": "gif", "hero_alpha.png": "hero", "poster.jpg": "poster", "result.json": "report"}


def say(frac, msg):
    """پیشرفت را چاپ می‌کند. ورودی: کسر، پیام."""
    print("NMPROGRESS %.3f %s" % (frac, msg), flush=True)


class StepError(Exception):
    """خطای یک گامِ لوله (با کد و پیام برای پنل)."""

    def __init__(self, code, message):
        """ورودی: code (کوتاه)، message (متنِ قابل‌نمایش)."""
        super().__init__(message)
        self.code, self.message = code, message


def sha256_file(path):
    """SHA-256 ِ فایل (خواندنِ تکه‌تکه). ورودی: مسیر. خروجی: رشتهٔ هگز."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_proc(cmd, tag, on_progress, timeout, env=None, cwd=None):
    """یک زیرفرایند را اجرا و خطوطِ پروتکل (NMPROGRESS/NMRESULT/NMERROR یا P3D_*) را دنبال می‌کند.

    ورودی: cmd، tag (نامِ گام برای خطا)، on_progress(frac,msg)، timeout (ثانیه)، env، cwd. خروجی: dict نتیجه.
    خطا: StepError.
    """
    e = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    e.update(env or {})
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=e, cwd=cwd, creationflags=NO_WINDOW)
    result, error, tail = None, None, []
    t0 = time.time()
    try:
        for raw in iter(p.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            if line.startswith(("NMPROGRESS ", "P3D_PROGRESS ")):
                parts = line.split(" ", 2)
                try:
                    on_progress(float(parts[1]), parts[2] if len(parts) > 2 else "")
                except (ValueError, IndexError):
                    pass
            elif line.startswith(("NMRESULT ", "P3D_RESULT ")):
                try:
                    result = json.loads(line.split(" ", 1)[1])
                except ValueError:
                    result = None
            elif line.startswith(("NMERROR ", "P3D_ERROR ")):
                try:
                    error = json.loads(line.split(" ", 1)[1])
                except ValueError:
                    error = {"code": tag, "message": line}
            elif line.strip():
                tail.append(line)
                del tail[:-40]
            if time.time() - t0 > timeout:
                p.kill()
                raise StepError("timeout", "step %s ran out of time (%d s)" % (tag, timeout))
        p.wait(timeout=60)
    finally:
        if p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass
    if error:
        raise StepError(str(error.get("code") or tag), str(error.get("message") or "failed")[:600])
    if result is None:
        raise StepError(tag, "step %s ended without an answer (exit %s): %s" % (tag, p.returncode, " | ".join(tail[-5:])[-500:]))
    return result


def orient(raw_ply, out_ply, rows, primary, log):
    """مشِ خامِ موتور را جهت می‌دهد: مرکزی‌کردن، انتخابِ بهترین چرخشِ مکعب با سیلوئتِ عکسِ اصلی، تعیینِ yaw ِ عکس‌های اضافه.

    ورودی: raw_ply، out_ply، rows (خروجیِ prepare)، primary (ایندکس)، log. خروجی: dict: iou، photos [{cut، prm، yaw، weight، index، iou}]، rotation.
    اثر جانبی: نوشتنِ out_ply.
    """
    mesh = M.read_ply(raw_ply)
    v, f = mesh["verts"].astype(np.float64), mesh["faces"]
    c = (v.min(axis=0) + v.max(axis=0)) / 2.0
    v = v - c
    pts = M.sample_surface(v, f, 120000)
    from PIL import Image
    masks = {}
    for r in rows:
        a = np.asarray(Image.open(r["cut"]).convert("RGBA"))[..., 3]
        masks[r["index"]] = M.photo_mask(a)
    R, score, _all = M.best_orientation(pts, masks[primary])
    v = v @ R.T
    pts = pts @ R.T
    c2 = (v.min(axis=0) + v.max(axis=0)) / 2.0
    v = v - c2
    pts = pts - c2
    out = {"iou": round(float(score), 4), "rotation": R.tolist(), "photos": []}
    prm0 = M.projection_params(pts, masks[primary], 0.0)
    out["photos"].append({"index": primary, "cut": rows[primary]["cut"], "prm": prm0, "yaw": 0.0, "weight": 1.0, "iou": out["iou"], "trusted": True})
    for r in rows:
        if r["index"] == primary:
            continue
        yaw, s = M.best_yaw(pts, masks[r["index"]], step=15)
        trusted = s >= 0.6 and not p3d_prep.refused(r)
        prm = M.projection_params(pts, masks[r["index"]], yaw)
        out["photos"].append({"index": r["index"], "cut": r["cut"], "prm": prm, "yaw": yaw, "weight": 1.0, "iou": round(s, 4), "trusted": bool(trusted)})
        log("orient: extra photo %d -> yaw %d iou %.2f %s" % (r["index"], yaw, s, "" if trusted else "(not used)"))
    colors, out["painted"] = mesh["colors"], False
    if colors is None:                       # موتور فقط شکل داده: پشت و پهلو از رنگِ همان قطعهٔ دیده‌شده پر می‌شود، نه یک رنگِ ثابت
        try:
            colors = M.paint_from_photos(v, f, [{"rgba": np.asarray(Image.open(p["cut"]).convert("RGBA")), "prm": p["prm"], "weight": p["weight"]}
                                                for p in out["photos"] if p["trusted"]])
            out["painted"] = colors is not None
        except Exception as exc:  # noqa: BLE001 — رنگِ بهتر نباید جلوی ساختِ مدل را بگیرد
            log("paint failed (one colour for the unseen sides): %s: %s" % (type(exc).__name__, exc))
            colors = None
    M.write_ply(out_ply, v.astype(np.float32), f, colors)
    out["masks"] = {int(k): m for k, m in masks.items()}
    log("orient: primary iou %.3f" % score)
    return out


def make_gif(frames_dir, out_gif, size=480, step=2):
    """فریم‌های چرخان را به GIF (حلقه‌ای) تبدیل می‌کند. ورودی: پوشهٔ فریم، مسیرِ GIF، اندازه، گامِ نمونه‌برداری. خروجی: تعدادِ فریمِ GIF."""
    from PIL import Image
    names = sorted(n for n in os.listdir(frames_dir) if n.lower().endswith(".png"))[::max(1, step)]
    ims = []
    for n in names:
        im = Image.open(os.path.join(frames_dir, n)).convert("RGB")
        im = im.resize((size, size), Image.LANCZOS).quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        ims.append(im)
    if not ims:
        return 0
    ims[0].save(out_gif, save_all=True, append_images=ims[1:], duration=int(1000 / 24 * max(1, step)), loop=0, optimize=True, disposal=2)
    return len(ims)


def studio_backdrop(size):
    """پس‌زمینهٔ استودیو: گرادیانِ نرمِ عمودیِ سفید-خاکستریِ گرم + محوشدگیِ گوشه‌ها. ورودی: اندازه. خروجی: Image RGBA."""
    from PIL import Image
    y = np.linspace(0.0, 1.0, size)[:, None]
    x = np.linspace(-1.0, 1.0, size)[None, :]
    top, bot = np.array([0.975, 0.972, 0.965]), np.array([0.83, 0.825, 0.815])
    g = top[None, None, :] * (1 - y[..., None]) + bot[None, None, :] * y[..., None]
    vig = 1.0 - 0.10 * np.clip(x ** 2 + (y * 2 - 1) ** 2 - 0.35, 0, 1)
    arr = np.clip(g * vig[..., None] * 255.0, 0, 255).astype(np.uint8)
    arr = np.broadcast_to(arr, (size, size, 3))
    return Image.fromarray(np.dstack([arr, np.full((size, size), 255, dtype=np.uint8)]))


def compose_over_studio(rgba_path, out_path, size=None, fmt="JPEG"):
    """تصویرِ RGBA ِ رندر را روی پس‌زمینهٔ استودیو می‌نشاند و با قالبِ fmt ذخیره می‌کند. ورودی: مسیرِ RGBA، مسیرِ خروجی، اندازه، قالب."""
    from PIL import Image
    im = Image.open(rgba_path).convert("RGBA")
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.LANCZOS)
    bg = studio_backdrop(im.size[0])
    bg.alpha_composite(im)
    if fmt == "JPEG":
        bg.convert("RGB").save(out_path, "JPEG", quality=92, subsampling=0)
    else:
        bg.convert("RGB").save(out_path, fmt)


def zip_obj(pack_dir, out_zip):
    """OBJ + MTL + بافت‌ها را در یک zip می‌گذارد. ورودی: پوشهٔ بسته، مسیرِ zip. خروجی: تعدادِ فایل."""
    n = 0
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(os.listdir(pack_dir)):
            z.write(os.path.join(pack_dir, name), name)
            n += 1
    return n


def file_table(out_dir, names):
    """جدولِ فایل‌ها: {نام: {bytes، sha256، role}} برای نام‌هایی که واقعاً در out_dir هستند. ورودی: پوشه، فهرستِ نام."""
    t = {}
    for n in names:
        p = os.path.join(out_dir, n)
        if os.path.isfile(p):
            t[n] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p), "role": ROLES.get(n) or ("angle" if n.startswith("angle_") else "cutout" if n.startswith("cut_") else "other")}
    return t


def run(job, log=print):
    """اجرای کاملِ لوله. ورودی: job (dict)، log. خروجی: dict نتیجه (همان که در result.json می‌رود). خطا: StepError."""
    t_all = time.time()
    data, blender = job["data"], job["blender"]
    work, out = job["work"], job["out"]
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    quality = job.get("quality") or "standard"
    rq = RENDER_PRESETS.get(job.get("render_quality") or quality, RENDER_PRESETS["standard"])
    mq = MODEL_PRESETS.get(quality, MODEL_PRESETS["standard"])
    engine = job.get("engine") or "triposr"
    timings = {}
    res = {"version": VERSION, "engine": engine, "quality": quality}

    # ── ۱) عکس‌ها
    say(0.02, "prep")
    t = time.time()
    isnet = os.path.join(data, "models", "photo-matting", "isnet-general-use.onnx")
    rows = p3d_prep.prepare(job["photos"], os.path.join(work, "cut"), model_file=isnet if os.path.isfile(isnet) else None, log=log)
    primary = p3d_prep.primary_index(rows)
    if p3d_prep.refused(rows[primary]):                 # همهٔ عکس‌ها نامناسب‌اند: پیش از گرفتنِ کارت گرافیک با دلیلِ فارسی رد می‌شود
        raise StepError("bad_source", rows[primary]["source"]["text"])
    if rows[primary]["score"] <= 0.0:
        raise StepError("no_subject", "در عکس‌ها محصولی پیدا نشد.")
    timings["prep"] = round(time.time() - t, 1)
    res["photos"] = [{k: v for k, v in r.items() if k != "cut"} for r in rows]
    res["primary_photo"] = primary

    # ── ۲) موتورِ هوش مصنوعی
    say(0.08, "infer")
    t = time.time()
    raw = os.path.join(work, "raw.ply")
    py = job.get("python") or sys.executable
    infer = run_proc([py, os.path.join(HERE, "p3d_infer.py"), "--engine", engine, "--image", rows[primary]["cut"], "--out", raw, "--data", data,
                      "--quality", quality, "--seed", str(job.get("seed", 0))], "infer", lambda f, m: say(0.08 + 0.3 * f, "infer|" + m), int(job.get("infer_timeout", 1500)))
    timings["infer"] = round(time.time() - t, 1)
    res["infer"] = infer

    # ── ۳) جهت‌یابی
    say(0.4, "orient")
    t = time.time()
    oriented = os.path.join(work, "oriented.ply")
    ori = orient(raw, oriented, rows, primary, log)
    timings["orient"] = round(time.time() - t, 1)
    res["orientation"] = {"iou": ori["iou"], "painted": ori["painted"], "photos": [{k: v for k, v in p.items() if k not in ("prm", "cut")} for p in ori["photos"]]}

    # ── ۴) Blender build
    say(0.44, "build")
    t = time.time()
    trusted = [p for p in ori["photos"] if p["trusted"]]
    from PIL import Image
    mean_rgb = []
    for p in trusted[:1]:
        a = np.asarray(Image.open(p["cut"]).convert("RGBA")).astype(np.float64)
        m = a[..., 3] > 127
        mean_rgb = [float(x) for x in np.median(a[..., :3][m], axis=0)] if m.any() else [150, 150, 150]       # رنگِ غالب، نه میانگینِ مشکی و زرد
    bjob = {"mesh": oriented, "work": work, "out": out, "frames": os.path.join(work, "frames"), "photos": [{"cut": p["cut"], "prm": p["prm"], "yaw": p["yaw"], "weight": p["weight"]} for p in trusted],
            "dims_cm": job.get("dims_cm") or None, "material": job.get("material") or "plastic", "lods": job.get("lods") or mq["lods"], "tex": job.get("tex") or mq["tex"],
            "smooth": job.get("smooth", 3 if engine == "triposr" else 1), "normal_strength": job.get("normal_strength", 0.5), "smooth_angle": job.get("smooth_angle", 50), "formats": job.get("formats") or ["glb", "fbx", "usdz", "obj", "blend"],
            "fallback_color": mean_rgb or [150, 150, 150], "bake_samples": job.get("bake_samples", 4), "source_tris": job.get("source_tris", 300000),
            "render": dict(rq, **(job.get("render") or {}))}
    bpath = os.path.join(work, "job_build.json")
    with open(bpath, "w", encoding="utf-8") as fh:
        json.dump(bjob, fh)
    base_cmd = [blender, "-b", "--factory-startup"]
    if job.get("blender_threads"):
        base_cmd += ["-t", str(int(job["blender_threads"]))]
    build = run_proc(base_cmd + ["-P", os.path.join(HERE, "p3d_blender.py"), "--", "build", bpath], "build", lambda f, m: say(0.44 + 0.3 * f, "build|" + m), int(job.get("build_timeout", 2400)))
    timings["build"] = round(time.time() - t, 1)
    res["build"] = {k: v for k, v in build.items() if k not in ("files",)}
    if (build.get("export_errors") or {}) and "model.blend" in build["export_errors"] and len(build["export_errors"]) >= 4:
        raise StepError("export", "خروجی‌ها ساخته نشدند: %s" % json.dumps(build["export_errors"], ensure_ascii=False)[:300])

    # ── ۴.۵) اعتبارسنجیِ خروجی‌ها با ورودِ دوباره در Blender (قالب‌های وب و تبادل)
    validation = None
    try:
        size_m = [float(x) / 100.0 for x in (build.get("scale") or {}).get("size_cm") or []] or None
        vfiles = {n: os.path.join(out, n) for n in ("web.glb", "web.usdz", "model.fbx", "model.blend", "model_high.glb") if os.path.isfile(os.path.join(out, n))}
        objp = os.path.join(work, "obj_pack", "model.obj")
        if os.path.isfile(objp):
            vfiles["model.obj"] = objp
        if vfiles:
            vpath = os.path.join(work, "job_validate.json")
            with open(vpath, "w", encoding="utf-8") as fh:
                json.dump({"files": vfiles, "expect": {"size_m": size_m, "tris_min": 100}}, fh)
            validation = run_proc(base_cmd + ["-P", os.path.join(HERE, "p3d_blender.py"), "--", "validate", vpath], "validate", lambda f, m: None, 900)
    except StepError as exc:
        log("validate failed (continuing): %s" % exc.message)
    res["validation"] = validation

    # ── ۵) رندر و ویدیو
    names = []
    if job.get("render_enabled", True):
        say(0.74, "render")
        t = time.time()
        rj = dict(bjob)
        rj["frames"] = os.path.join(work, "frames")
        shutil.rmtree(rj["frames"], ignore_errors=True)
        rpath = os.path.join(work, "job_render.json")
        with open(rpath, "w", encoding="utf-8") as fh:
            json.dump(rj, fh)
        rend = run_proc(base_cmd + ["-P", os.path.join(HERE, "p3d_blender.py"), "--", "render", rpath], "render", lambda f, m: say(0.74 + 0.16 * f, "render|" + m), int(job.get("render_timeout", 3000)))
        timings["render"] = round(time.time() - t, 1)
        res["render"] = rend
        for key in ("front", "left34", "right34", "top"):
            src = os.path.join(out, "angle_%s.png" % key)
            if os.path.isfile(src):
                compose_over_studio(src, os.path.join(out, "angle_%s.jpg" % key))
        if rend.get("frames"):
            say(0.9, "encode")
            bgdir = os.path.join(work, "frames_bg")
            shutil.rmtree(bgdir, ignore_errors=True)
            os.makedirs(bgdir)
            for n in sorted(os.listdir(rj["frames"])):
                if n.lower().endswith(".png"):
                    compose_over_studio(os.path.join(rj["frames"], n), os.path.join(bgdir, n), fmt="PNG")
            rj["frames"] = bgdir
            ej = {"frames": rj["frames"], "out": os.path.join(out, "turntable.mp4"), "fps": 24, "size": rq["turntable_size"]}
            epath = os.path.join(work, "job_encode.json")
            with open(epath, "w", encoding="utf-8") as fh:
                json.dump(ej, fh)
            try:
                run_proc(base_cmd + ["-P", os.path.join(HERE, "p3d_blender.py"), "--", "encode", epath], "encode", lambda f, m: None, 600)
            except StepError as exc:
                log("encode failed (continuing without the MP4): %s" % exc.message)
            if job.get("gif", True):
                try:
                    make_gif(rj["frames"], os.path.join(out, "turntable.gif"))
                except Exception as exc:  # noqa: BLE001
                    log("gif failed: %s" % exc)
        names += [n for n in os.listdir(out) if n.startswith("angle_") or n in ("hero_alpha.png",)]

    # ── ۶) QC
    say(0.93, "qc")
    t = time.time()
    pm = []
    for r in rows:
        pm.append({"index": r["index"], "primary": r["index"] == primary, "mask": ori["masks"][r["index"]]})
    sil = p3d_qc.silhouette_checks(os.path.join(work, "qc_mesh.npz"), pm)
    solid = p3d_qc.mesh_checks(os.path.join(work, "qc_mesh.npz"))
    log("qc: mesh %s" % json.dumps(solid))
    # ── ۷) بسته‌بندی
    pack = os.path.join(work, "obj_pack")
    if os.path.isdir(pack) and os.listdir(pack):
        zip_obj(pack, os.path.join(out, "model_obj.zip"))
    for r in rows:
        shutil.copyfile(r["cut"], os.path.join(out, "cut_%d.png" % r["index"]))
    poster = os.path.join(out, "angle_front.jpg")
    if os.path.isfile(poster):
        Image.open(poster).convert("RGB").resize((640, 640), Image.LANCZOS).save(os.path.join(out, "poster.jpg"), quality=86)
    all_names = sorted(n for n in os.listdir(out) if os.path.isfile(os.path.join(out, n)) and n != "result.json")
    # رنگِ مدل در برابرِ عکس: عکسِ بریدهٔ اصلی و رندرِ شفافِ روبه‌رو (اگر رندر خاموش بود سنجیده نمی‌شود)
    color = p3d_qc.color_check(rows[primary]["cut"] if rows else None, os.path.join(out, "angle_front.png"))
    if color:
        log("qc: colour photo L%.0f model L%.0f dE %.1f" % (color["photo_lab"][0], color["model_lab"][0], color["delta_e"]))
    qc = p3d_qc.build_qc(build, sil, rows, primary, engine, all_names, bool(job.get("dims_cm")), ori, validation, color, solid, quality=quality)
    timings["qc"] = round(time.time() - t, 1)
    timings["total"] = round(time.time() - t_all, 1)
    res["qc"] = qc
    res["timings"] = timings
    res["files"] = file_table(out, all_names)
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    res["files"].update(file_table(out, ["result.json"]))
    say(1.0, "done")
    return res


def main(argv=None):
    """نقطهٔ ورودِ خط فرمان: python p3d_pipeline.py <job.json>. چاپِ NMRESULT/NMERROR. کدِ خروج: ۰ درست، ۱ خطا."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: p3d_pipeline.py <job.json>")
        return 2
    with open(args[0], encoding="utf-8") as fh:
        job = json.load(fh)
    try:
        res = run(job, log=lambda m: print("LOG " + str(m)[:300], flush=True))
        print("NMRESULT " + json.dumps(res, ensure_ascii=False), flush=True)
        return 0
    except StepError as exc:
        print("NMERROR " + json.dumps({"code": exc.code, "message": exc.message}, ensure_ascii=False), flush=True)
        return 1
    except Exception as exc:  # noqa: BLE001
        import traceback
        print("NMERROR " + json.dumps({"code": "pipeline", "message": "%s: %s" % (type(exc).__name__, exc), "trace": traceback.format_exc()[-1200:]}), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
