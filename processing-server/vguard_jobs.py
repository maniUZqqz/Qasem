#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""سمتِ نودِ «نگهبانِ همهٔ فریم‌ها»: نوعِ کارِ ``vguard.scan`` (و ``vguard.selftest``)، اعلامِ آمادگی و نصبِ خودکارِ مدل‌ها.

چه می‌کند: کلیپ‌ها را به ``vguard_engine.py`` می‌دهد (پایتونِ محیطِ multiangle: numpy + OpenCV + onnxruntime؛ محیطِ تازه‌ای
ساخته نمی‌شود) و مشاهده‌های فریم‌به‌فریم را برمی‌گرداند. حکم و قانون در سایت است (services/video/guard_core.py).
ورودیِ ``vguard.scan``: payload ``{"videos": ["a.mp4", ...]}`` (حداکثر ۴) و همان فایل‌ها؛ خروجی: ``observations_<i>.json``.
با ``payload.unbrand`` نشانِ برندی که مدل روی لباس کشیده در ``clean_<i>.mp4`` پاک می‌شود (``brandmark.py``)؛ ``payload.own`` نامِ عکسِ کالای مشتری است.
که صدا می‌زند: agent.py (``vguard_jobs.register``). مدل‌ها: downloads/vguard.json (~۲۱۰ مگابایت، Apache-2.0)؛
شمارندهٔ دست (بستهٔ جدا، ۲۰۴ مگابایت) اختیاری است: تا نیاید نگهبان مثلِ قبل کار می‌کند و فقط دستِ سوم را نمی‌بیند.
ضربانِ نود: ``caps["vguard_ready"]`` تا True نشود سایت کار را به این نود نمی‌دهد و خطِ تولید مثلِ قبل کار می‌کند.
اجرا روی CPU است تا با ComfyUI سرِ حافظهٔ کارت دعوا نکند (``NM_VGUARD_PROVIDER=dml`` برای کارت)، ``NM_VGUARD=0`` خاموشش می‌کند.
"""
import json
import os
import subprocess
import sys
import threading
import time

import multiangle_jobs

VERSION = "1.1"
HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "vguard_engine.py")
KIND_SCAN = "vguard.scan"
KIND_SELFTEST = "vguard.selftest"
KINDS = (KIND_SCAN, KIND_SELFTEST)
PKG = "vguard-models"
MAX_VIDEOS = 4
#: (زیرپوشه، فایل، اندازهٔ دقیق) - همان‌ها که downloads/vguard.json و multiangle.json می‌آورند
FILES = (
    ("vguard", "object_detection_yolox_2022nov.onnx", 35858002),
    ("vguard", "dw-ll_ucoco_384.onnx", 134399116),
    ("vguard", "face_recognition_sface_2021dec.onnx", 38696353),
    ("multiangle", "face_detection_yunet_2023mar.onnx", 232589),
)
#: شمارندهٔ دست (Grounding DINO tiny)؛ نبودنش نگهبان را از کار نمی‌اندازد (``vguard_engine.HANDS_FILE``)
PKG_HANDS = "vguard-hands"
HANDS = ("vguard", "grounding_dino_tiny_uint8.onnx", 203824675)
_INSTALL = {"note": ""}


def enabled():
    """آیا این قابلیت روی این نود روشن است؟ (NM_VGUARD، پیش‌فرض روشن)."""
    return (os.environ.get("NM_VGUARD") or "1").strip().lower() not in ("0", "off", "no", "false")


def missing_files(data_root, files=FILES):
    """فایل‌های مدلی که هنوز کامل نیستند."""
    out = []
    for sub, name, size in files:
        try:
            have = os.path.getsize(os.path.join(data_root, "models", sub, name))
        except OSError:
            have = -1
        if have < 0 or (size and have != size):
            out.append(name)
    return out


def ready(agent):
    """آیا همین الان می‌شود یک کلیپ را وارسی کرد؟ (پایتونِ مناسب + همهٔ مدل‌ها)."""
    if not enabled() or missing_files(getattr(agent, "DATA", "")):
        return False
    return multiangle_jobs.find_python(agent)[0] is not None


def ensure_installed(agent):
    """مدل‌های غایب را از مدیرِ دانلودِ نود می‌خواهد؛ وقتی همه هست کاری نمی‌کند.

    همیشه زیرِ قاعدهٔ دانلودِ سایت: «فقط دستی» یا بیرون از بازه ⇒ چیزی شروع نمی‌شود (دانلودِ دستی از پنل جداست)."""
    dl = getattr(agent, "DOWNLOADS", None)
    data = getattr(agent, "DATA", "")
    wanted = ([PKG] if missing_files(data) else []) + ([PKG_HANDS] if missing_files(data, (HANDS,)) else [])
    if dl is None or not dl.available() or not wanted:
        return "ok"
    allowed = getattr(agent, "download_allowed", None)
    if allowed is None or not allowed():
        _INSTALL["note"] = "waiting for the site's download rule"
        return _INSTALL["note"]
    _INSTALL["note"] = str(dl.start(wanted, "vguard: automatic install"))
    return _INSTALL["note"]


def _installer(agent):
    """نخِ پس‌زمینه: پس از اولین پاسخِ سایت، هر ۱۵ دقیقه نصب را کامل می‌کند."""
    time.sleep(40)
    while True:
        try:
            if multiangle_jobs.may_install_now(agent):
                ensure_installed(agent)
        except Exception as exc:  # noqa: BLE001 - یک قابلیتِ اختیاری هرگز نود را متوقف نمی‌کند
            print("vguard: automatic install failed: %s" % exc, flush=True)
        time.sleep(900)


def _ffmpeg(agent):
    """ffmpeg ِ همین رایانه یا متنِ خالی (آن وقت نشانِ برند پاک نمی‌شود و سنجش مثلِ قبل می‌ماند)."""
    try:
        import edit_render

        return edit_render.ffmpeg_exe(agent) or ""
    except Exception as exc:  # noqa: BLE001 - وارسیِ اضافه است
        print("vguard: ffmpeg lookup failed: %s" % exc, flush=True)
        return ""


def _engine(job, agent, videos, outs, extra=()):
    """موتور را اجرا می‌کند، پیشرفت را می‌رساند و با لغو/مهلت می‌کشد ⇒ خلاصهٔ NMRESULT. ``extra``: گزینه‌های بیشترِ خطِ فرمان."""
    py = multiangle_jobs.find_python(agent)[0]
    if py is None or missing_files(agent.DATA):
        raise agent.JobError("DOWNLOADING: the whole-frame video guard is still being installed on this node | "
                             "نگهبانِ فریم‌ها هنوز نصب نشده است")
    cmd = [py, "-X", "utf8", ENGINE, "--models", os.path.join(agent.DATA, "models"),
           "--provider", "dml" if os.environ.get("NM_VGUARD_PROVIDER") == "dml" else "cpu",
           "--video"] + videos + ["--out"] + outs + list(extra)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=job.dir,
                            env=dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1"),
                            creationflags=multiangle_jobs.NO_WINDOW)
    lines = []
    reader = threading.Thread(target=multiangle_jobs._drain, args=(proc.stdout, lines), daemon=True)
    reader.start()
    deadline = time.time() + max(120, int(job.timeout_s or 900) - 20)
    try:
        while proc.poll() is None:
            time.sleep(1.0)
            if job.cancelled:
                raise agent.Cancelled()
            if time.time() > deadline:
                raise agent.JobError("vguard: the engine ran out of time", retryable=False)
            tail = next((x for x in reversed(lines) if x.startswith("NMPROGRESS ")), "")
            if tail:
                parts = (tail.split(" ", 3) + ["", ""])[:4]
                job.progress(float(parts[1]), "vguard " + parts[3])
        reader.join(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()
    result = next((x[9:] for x in reversed(lines) if x.startswith("NMRESULT ")), "")
    if proc.returncode != 0 or not result:
        raise agent.JobError("vguard engine failed: %s" % " | ".join(lines[-4:])[:400])
    return json.loads(result)


def run_scan(job, agent):
    """کارِ vguard.scan: هر کلیپ ⇒ observations_<i>.json."""
    names = [str(n) for n in (job.payload.get("videos") or [])]
    if not names or len(names) > MAX_VIDEOS:
        raise agent.JobError("1..%d videos are required" % MAX_VIDEOS, retryable=False)
    videos = []
    for name in names:
        path = job.input_path(name)
        if not path:
            raise agent.JobError("input file %s is not in the job package" % name, retryable=False)
        videos.append(path)
    outs = [job.out("observations_%d.json" % i) for i in range(len(names))]
    ff = _ffmpeg(agent) if job.payload.get("unbrand") else ""
    own = job.input_path(str(job.payload.get("own") or "")) if ff else None
    extra = (["--ffmpeg", ff] + (["--own", own] if own else []) + ["--clean"] + [job.out("clean_%d.mp4" % i) for i in range(len(names))]) if ff else []
    info = _engine(job, agent, videos, outs, extra)
    return {"primary": "observations_0.json", "engine": "vguard", "videos": len(names), "frames": info.get("frames"),
            "provider": info.get("provider")}


def run_selftest(job, agent):
    """کلیپِ ساختگی را وارسی می‌کند تا معلوم شود مدل‌ها واقعاً بار می‌شوند؛ خروجی: selftest.json."""
    py = multiangle_jobs.find_python(agent)[0]
    if py is None:
        raise agent.JobError("DOWNLOADING: no Python with OpenCV yet")
    video = os.path.join(job.dir, "selftest.avi")
    make = ("import cv2,numpy as np,sys\n"
            "w=cv2.VideoWriter(sys.argv[1],cv2.VideoWriter_fourcc(*'MJPG'),16,(320,480))\n"
            "for i in range(12):\n"
            "    f=np.full((480,320,3),60,np.uint8); cv2.rectangle(f,(40+i*4,120),(160+i*4,400),(200,180,160),-1); w.write(f)\n"
            "w.release()\n")
    subprocess.run([py, "-c", make, video], check=True, timeout=120, creationflags=multiangle_jobs.NO_WINDOW)
    out = job.out("observations_0.json")
    info = _engine(job, agent, [video], [out])
    ok = info.get("frames") == 12
    with open(job.out("selftest.json"), "w", encoding="utf-8") as fh:
        json.dump({"ok": ok, "info": info}, fh)
    if not ok:
        raise agent.JobError("vguard selftest: 12 frames expected, got %s" % info.get("frames"))
    return {"primary": "selftest.json", "engine": "vguard"}


def register(agent, handlers):
    """agent.py یک بار صدا می‌زند: handlerها، کلیدِ ضربان و نصبِ خودکار."""
    if not enabled():
        return False
    handlers[KIND_SCAN] = lambda job: run_scan(job, agent)
    handlers[KIND_SELFTEST] = lambda job: run_selftest(job, agent)
    orig = agent.Capabilities.probe
    if not getattr(orig, "_vguard", False):
        def probe(self):
            """ضربان + vguard / vguard_ready."""
            out = orig(self)
            try:
                out.update({"vguard": True, "vguard_version": VERSION, "vguard_ready": ready(agent),
                            "vguard_hands": not missing_files(getattr(agent, "DATA", ""), (HANDS,))})
            except Exception as exc:  # noqa: BLE001 - ضربان باید برود
                out["vguard"] = False
                print("vguard: capabilities could not be read: %s" % exc, flush=True)
            return out

        probe.__dict__.update(getattr(orig, "__dict__", {}))
        probe._vguard = True
        agent.Capabilities.probe = probe
    if "unittest" not in sys.modules:
        threading.Thread(target=_installer, args=(agent,), daemon=True, name="vguard-install").start()
    return True
