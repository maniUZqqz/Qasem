#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""کتابخانهٔ حرکت و مدل روی گرهٔ پردازش: کارهای motionlib.* با Blender بی‌سر.

Motion + model library on the GPU node (agent 2.28): compute jobs `motionlib.ingest_model`, `motionlib.ingest_motion`,
`motionlib.import_blend`, `motionlib.export` and `motionlib.preview`. Each runs motionlib_node/blender_ops.py inside headless Blender
(the same Blender 4.5 LTS the 3D engine uses: <data>/vendor/blender). Heavy assets stay on this computer (<data>/motionlib/store);
only small results (report.json, a light preview GLB, a thumbnail, NM-Clip files, the exported files) go back to the site.

Stdlib only (the agent is stdlib Python; numpy comes with Blender's own Python). A missing Blender does not stop the agent: caps.motionlib.ready
says False and the site keeps motionlib jobs queued (durable) until it is installed (requirements.d/blender-3d.json installs it).
register() is called from one guarded line in agent.py.

    python motionlib_jobs.py --check      exit 0 when this node can run motionlib jobs (Blender found); used by requirements.d
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

VERSION = "1.1"        # 1.1: خروجی از نظرِ پارگیِ پوست، تک‌تکِ استخوان‌ها و رنگ هم سنجیده می‌شود (سایت کارِ export را به نسخهٔ کمتر نمی‌دهد)
KINDS = ("motionlib.ingest_model", "motionlib.ingest_motion", "motionlib.import_blend", "motionlib.export", "motionlib.preview")
TIMEOUT = {"motionlib.ingest_model": 1500, "motionlib.ingest_motion": 1500, "motionlib.import_blend": 1800, "motionlib.export": 2400, "motionlib.preview": 1200}


def _runner():
    """ماژولِ runner (واردسازیِ تنبل)."""
    from motionlib_node import runner
    return runner


def _data(agent):
    """پوشهٔ دادهٔ گره (agent.DATA) یا NM_DATA."""
    return getattr(agent, "DATA", None) or os.environ.get("NM_DATA") or os.path.join(os.path.expanduser("~"), "NMarketing-data")


def _blender(agent):
    """مسیرِ Blender (agent.blender_path() یا جست‌وجوی خودِ runner)."""
    exe = None
    try:
        exe = agent.blender_path()
    except Exception:  # noqa: BLE001
        exe = None
    return exe or _runner().find_blender(_data(agent))


def _ffmpeg(agent):
    """مسیرِ ffmpeg (بهترین ffmpegِ گره یا PATH)."""
    try:
        if getattr(agent, "gpu", None) is not None:
            f = agent.gpu.best_ffmpeg(_data(agent))[0]
            if f:
                return f
    except Exception:  # noqa: BLE001
        pass
    return _runner().find_ffmpeg(_data(agent))


def _node_dir(agent, payload, *parts):
    """جای دائمیِ دارایی‌های سنگین روی گره: <data>/motionlib/store/<فروشگاه>/…"""
    return os.path.join(_data(agent), "motionlib", "store", str(payload.get("store", "0")), *parts)


def _inputs(job):
    """همهٔ فایل‌های ورودیِ کار ⇒ {نام: مسیر}."""
    d = getattr(job, "inputs", None)
    if not d or not os.path.isdir(d):
        return {}
    return {n: os.path.join(d, n) for n in os.listdir(d) if os.path.isfile(os.path.join(d, n))}


def _report_or_raise(rep, what):
    """اگر Blender خطا نوشته بود آن را به‌صورتِ RuntimeError پرتاب می‌کند."""
    if isinstance(rep, dict) and rep.get("error"):
        raise RuntimeError("%s: %s" % (what, rep["error"]))
    return rep


def run(job, agent):
    """کارِ motionlib.* را اجرا می‌کند. خروجی: dict(primary، …) که عامل به سایت می‌فرستد. خطا: RuntimeError."""
    exe = _blender(agent)
    if not exe:
        raise RuntimeError("Blender روی این گره نصب نیست (requirements.d/blender-3d.json را نصب کنید).")
    rn = _runner()
    op = job.kind.split(".", 1)[1]
    p = job.payload or {}
    work = tempfile.mkdtemp(prefix="motionlib-", dir=os.path.join(_data(agent), "work") if os.path.isdir(os.path.join(_data(agent), "work")) else None)
    job.progress(0.05, "motionlib: %s" % op)
    try:
        ins = _inputs(job)
        out = job.outputs
        os.makedirs(out, exist_ok=True)
        timeout = TIMEOUT.get(job.kind, 1500)
        if op == "ingest_model":
            ext = p.get("ext", ".glb")
            src = ins.get("model" + ext) or next(iter(ins.values()), None)
            if not src:
                raise RuntimeError("فایلِ مدل در بستهٔ کار نیست.")
            nd = _node_dir(agent, p, "models", str(p.get("model", "m")))
            rep, _ = rn.run_op(exe, "ingest_model", work, out, {"model": src}, p, node_dir=nd, limits=p.get("limits"), timeout=timeout)
            _report_or_raise(rep, "وارسیِ مدل")
            job.progress(0.95, "مدل وارسی شد")
            return {"primary": "report.json", "engine": "blender", "node_ref": rep.get("node_ref"), "rig_status": rep.get("rig_status")}
        if op in ("ingest_motion", "import_blend"):
            src = next(iter(ins.values()), None)
            if not src:
                raise RuntimeError("فایلِ حرکت در بستهٔ کار نیست.")
            nd = _node_dir(agent, p, "models", "blend-" + job.uid[:8])
            rep, _ = rn.run_op(exe, op, work, out, {"file": src}, p, node_dir=nd, timeout=timeout)
            _report_or_raise(rep, "وارد کردنِ حرکت")
            return {"primary": "clips.json", "engine": "blender", "clips": rep.get("clips"), "models": rep.get("models")}
        if op == "export":
            rep, _ = rn.run_op(exe, "export", work, out, ins, p, timeout=timeout)
            _report_or_raise(rep, "خروجی")
            if rep.get("failed") and not rep.get("formats"):
                # همهٔ خروجی‌ها در بازخوانی خراب بودند: کار «ناموفق» است، نه «انجام شد» با فهرستِ خالی
                raise RuntimeError("خروجی: " + " ".join(rep.get("warnings") or ["بازخوانیِ خروجی‌ها ناموفق بود."])[:600])
            if not rep.get("ok", True):
                job.progress(0.98, "خروجی ساخته شد ولی بازخوانی هشدار داد")
            return {"primary": "report.json", "engine": "blender", "ok": rep.get("ok"), "formats": rep.get("formats")}
        if op == "preview":
            rep, _ = rn.run_op(exe, "preview", work, out, ins, p, timeout=timeout)
            _report_or_raise(rep, "پیش‌نمایش")
            if not os.path.isfile(os.path.join(out, "preview.mp4")):
                raise RuntimeError("پیش‌نمایشِ ویدیویی ساخته نشد: %s" % (rep.get("failed") or ""))
            return {"primary": "preview.mp4", "engine": "blender"}
        raise RuntimeError("نوعِ کارِ ناشناخته: " + job.kind)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def caps(agent):
    """حقیقت‌های heartbeat: آیا این گره می‌تواند کارهای motionlib را بگیرد و Blender کجاست."""
    exe = _blender(agent)
    return {"motionlib": {"version": VERSION, "ready": bool(exe), "blender": bool(exe), "ffmpeg": bool(_ffmpeg(agent))}}


def register(agent, handlers):
    """از agent.py صدا زده می‌شود: کارگردان‌ها و capsِ heartbeat را اضافه می‌کند. ماژولِ خراب هرگز عامل را متوقف نمی‌کند."""
    for k in KINDS:
        handlers[k] = lambda job, _a=agent: run(job, _a)
    orig = agent.Capabilities.probe
    if not getattr(orig, "_motionlib", False):
        def probe(self):
            """سنجش (متدِ «probe»): capsِ پایه + caps.motionlib."""
            out = orig(self)
            try:
                out.update(caps(agent))
            except Exception as e:  # noqa: BLE001 - heartbeat must go out
                out["motionlib"] = {"version": VERSION, "ready": False, "error": str(e)[:160]}
            return out

        # نشانه‌های پوشش‌های قبلی (abagram و ...) روی تابعِ تازه بماند؛ هر ماژول با همین نشانه می‌فهمد یک بار ثبت شده
        probe.__dict__.update(getattr(orig, "__dict__", {}))
        probe._motionlib = True
        agent.Capabilities.probe = probe
    return True


def check():
    """بررسی (متدِ «check»): ۰ اگر Blender پیدا شد."""
    exe = _runner().find_blender(os.environ.get("NM_DATA"))
    if not exe:
        print("Blender not found (UP3D_BLENDER / <data>/vendor/blender)")
        return 1
    print("motionlib ready: Blender at", exe)
    return 0


if __name__ == "__main__":
    sys.exit(check() if "--check" in sys.argv else 0)
