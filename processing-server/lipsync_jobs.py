#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""سمتِ گرهِ لب‌خوانی: نوعِ کارِ ``lipsync.video``، آزاد کردنِ کارت پیش از کار، و اعلامِ آمادگی به سایت.

ورودی:  payload ``{"pairs": [["scene1.mp4", "scene1.wav"], …], "steps": 20, "guidance": 2.0, "seed": 1247}`` + همان فایل‌ها (تا ۱۲ صحنه)
خروجی:  ``lips_<i>.mp4`` برای هر صحنه‌ای که صورت داشت، و meta ``{"scenes": [گزارشِ هر صحنه]}``؛ صحنهٔ بی‌صورت فایل ندارد و خطا هم نیست.
که صدا می‌زند: agent.py (``lipsync_jobs.register``)؛ سایت: ``services/video/lipsync.py``. موتور: ``lipsync_engine.py``.
نصب:    ``requirements.d/lipsync.json`` (محیطِ venvs/lipsync که torch را از venvs/moss-sfx می‌گیرد + مدلِ ۵٫۵ گیگی).
ضربان:  ``caps["lipsync_ready"]`` تا True نشود سایت کار را نمی‌فرستد. خاموش کردن: ``NM_LIPSYNC=0``.
"""
import json
import os
import subprocess
import sys
import threading
import time

VERSION = "1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "lipsync_engine.py")
KIND = "lipsync.video"
#: فایل‌هایی از بستهٔ کد که موتور بی آن‌ها بار نمی‌شود
NET_FILES = ("lipsync_engine.py", "lipsync_net/latentsync/unet.py", "lipsync_net/latentsync/mel_filters.npz", "lipsync_net/latentsync/mask.png")
MAX_PAIRS = 12
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_LOCK = threading.Lock()


def enabled():
    """آیا این قابلیت روی این گره روشن است؟ (NM_LIPSYNC، پیش‌فرض روشن)."""
    return (os.environ.get("NM_LIPSYNC") or "1").strip().lower() not in ("0", "off", "no", "false")


def models_dir(data):
    """پوشهٔ مدلِ لب‌خوانی."""
    return os.path.join(data, "models", "latentsync-1.5")


def python_of(data):
    """پایتونِ محیطِ لب‌خوانی یا None."""
    for tail in (("Scripts", "python.exe"), ("bin", "python")):
        p = os.path.join(data, "venvs", "lipsync", *tail)
        if os.path.isfile(p):
            return p
    return None


def missing(data):
    """چیزهایی که هنوز نصب نیست (فهرستِ نام)؛ وزنِ نیم‌دقت یا فایلِ اصلی، هر کدام باشد کافی است."""
    m, out = models_dir(data), []

    def size(*parts):
        try:
            return os.path.getsize(os.path.join(m, *parts))
        except OSError:
            return 0

    if size("latentsync_unet_fp16.safetensors") < 2_000_000_000 and size("latentsync_unet.pt") != 5072348184:
        out.append("latentsync_unet")
    if size("whisper", "tiny.pt") != 75572083:
        out.append("whisper/tiny.pt")
    if size("vae", "diffusion_pytorch_model.safetensors") != 334643276 or not size("vae", "config.json"):
        out.append("vae")
    if python_of(data) is None:
        out.append("venvs/lipsync")
    if not all(os.path.isfile(os.path.join(HERE, *rel.split("/"))) for rel in NET_FILES):
        out.append("lipsync_net")                # کدِ شبکه با بستهٔ گره نیامده؛ آماده نیست، حتی اگر مدل نصب باشد
    return out


def _free_card(agent):
    """کارت را از مدل‌های بیکار خالی می‌کند (همان راهِ مدلِ سه‌بعدی: صدا، متن، ComfyUI)."""
    try:
        import product3d_jobs
        return product3d_jobs.free_vram(agent)
    except Exception as exc:  # noqa: BLE001 - خالی نشد؛ موتور خودش با کمبودِ حافظه خطا می‌دهد و کار دوباره می‌آید
        print("lipsync: the card could not be freed: %s" % exc, flush=True)
        return []


def ffmpeg_of(agent):
    """ffmpeg ِ همین رایانه (بستهٔ ویدیو یا نصبِ مالک)؛ بیشترِ سیستم‌ها آن را در PATH ندارند. نبود ⇒ خطای روشن.

    تا ۲٫۶۰ نامِ خالیِ «ffmpeg» به موتور می‌رفت و همهٔ لب‌خوانی‌های سایت با WinError 2 می‌ماند؛ خودآزما هم ffmpeg را صدا نمی‌زد و سبز بود (۱۴۰۵/۱۰/۰۷)."""
    try:
        import edit_render
        found = edit_render.ffmpeg_exe(agent)
    except Exception as exc:  # noqa: BLE001 - پیدا نکردن با همان پیامِ پایین گفته می‌شود
        print("lipsync: ffmpeg lookup failed: %s" % exc, flush=True)
        found = None
    if not found:
        raise agent.JobError("ffmpeg is not installed on this node (the video kit brings it) | ffmpeg روی این سیستم نیست", retryable=False)
    return found


def command(py, data, pairs, outs, payload, ffmpeg):
    """خطِ فرمانِ موتور؛ عددها در بازهٔ درست نگه داشته می‌شوند."""
    def num(key, low, high, default):
        try:
            return min(high, max(low, float(payload.get(key, default))))
        except (TypeError, ValueError):
            return default

    cmd = [py, "-X", "utf8", "-u", ENGINE, "--models", models_dir(data), "--ffmpeg", ffmpeg,
           "--steps", str(int(num("steps", 8, 50, 20))), "--guidance", str(num("guidance", 1.0, 3.0, 2.0)),
           "--seed", str(int(num("seed", 0, 2 ** 31, 1247)))]
    for (video, audio), out in zip(pairs, outs):
        cmd += ["--pair", video, audio, out]
    return cmd if pairs else cmd + ["--selftest"]


def run(job, agent):
    """کارِ lipsync.video: همهٔ صحنه‌ها با یک بار بار شدنِ مدل."""
    if job.payload.get("selftest"):
        return run_selftest(job, agent)
    names = job.payload.get("pairs") or []
    if not names or len(names) > MAX_PAIRS or any(len(p) != 2 for p in names):
        raise agent.JobError("lipsync: 1..%d [video, audio] pairs are required" % MAX_PAIRS, retryable=False)
    pairs = []
    for video, audio in names:
        got = [job.input_path(str(video)), job.input_path(str(audio))]
        if not all(got):
            raise agent.JobError("lipsync: input file %s is not in the job package" % (video if not got[0] else audio), retryable=False)
        pairs.append(got)
    lack = missing(agent.DATA)
    if lack:
        raise agent.JobError("DOWNLOADING: lip-sync is still being installed on this node (%s) | لب‌خوانی هنوز نصب نشده است" % ", ".join(lack))
    outs = [job.out("lips_%d.mp4" % i) for i in range(len(pairs))]
    with _LOCK:
        _free_card(agent)
        rows = _engine(job, agent, command(python_of(agent.DATA), agent.DATA, pairs, outs, job.payload, ffmpeg_of(agent)))
    for i, row in enumerate(rows):
        row["file"] = os.path.basename(outs[i]) if row.get("faces") and os.path.isfile(outs[i]) else ""
    if rows and all(r.get("error") for r in rows):
        raise agent.JobError("lipsync engine failed: %s" % rows[0]["error"])
    first = next((r["file"] for r in rows if r["file"]), "")
    return {"primary": first, "engine": "latentsync-1.5", "scenes": rows}


def run_selftest(job, agent):
    """`{"selftest": true}`: مدل بی ویدیو یک بار روی کارت کار می‌کند ⇒ selftest.json (همان شکلِ آزمونِ چندزاویه)."""
    lack = missing(agent.DATA)
    if lack:
        raise agent.JobError("DOWNLOADING: lip-sync is still being installed on this node (%s) | لب‌خوانی هنوز نصب نشده است" % ", ".join(lack))
    with _LOCK:
        _free_card(agent)
        row = _engine(job, agent, command(python_of(agent.DATA), agent.DATA, [], [], job.payload, ffmpeg_of(agent)))[0]
    with open(job.out("selftest.json"), "w", encoding="utf-8") as fh:
        json.dump(row, fh)
    if not row.get("ok"):
        raise agent.JobError("lipsync selftest failed: %s" % json.dumps(row)[:300])
    return {"primary": "selftest.json", "engine": "latentsync-1.5", "device": "cuda", "vram_gb": row.get("vram_gb")}


def _engine(job, agent, cmd):
    """موتور را اجرا می‌کند، پیشرفت را می‌رساند، با لغو یا پایانِ مهلت می‌بندد ⇒ گزارشِ صحنه‌ها."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=job.dir,
                            env=dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", HF_HUB_OFFLINE="1", GLOG_minloglevel="2"),
                            creationflags=NO_WINDOW)
    lines = []

    def drain():
        for raw in iter(proc.stdout.readline, b""):
            lines.append(raw.decode("utf-8", "replace").rstrip())
            del lines[:-400]

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    deadline = time.time() + max(300, int(job.timeout_s or 1800) - 20)
    try:
        while proc.poll() is None:
            time.sleep(1.0)
            if job.cancelled:
                raise agent.Cancelled()
            if time.time() > deadline:
                raise agent.JobError("lipsync: the engine ran out of time", retryable=False)
            tail = next((x for x in reversed(lines) if x.startswith("NMPROGRESS ")), "")
            if tail:
                parts = (tail.split(" ", 2) + [""])[:3]
                job.progress(float(parts[1]), "lipsync " + parts[2])
        reader.join(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()
    result = next((x[9:] for x in reversed(lines) if x.startswith("NMRESULT ")), "")
    if proc.returncode or not result:
        raise agent.JobError("lipsync engine failed: %s" % " | ".join(lines[-4:])[:400])
    return json.loads(result)


def register(agent, handlers):
    """agent.py یک بار صدا می‌زند: handler و کلیدهای ضربان (lipsync، lipsync_ready)."""
    if not enabled():
        return False
    handlers[KIND] = lambda job: run(job, agent)
    orig = agent.Capabilities.probe
    if not getattr(orig, "_lipsync", False):
        def probe(self):
            """ضربان + lipsync / lipsync_ready."""
            out = orig(self)
            try:
                out.update({"lipsync": True, "lipsync_version": VERSION, "lipsync_ready": not missing(agent.DATA)})
            except Exception as exc:  # noqa: BLE001 - ضربان باید برود
                out["lipsync"] = False
                print("lipsync: capabilities could not be read: %s" % exc, flush=True)
            return out

        probe.__dict__.update(getattr(orig, "__dict__", {}))
        probe._lipsync = True
        agent.Capabilities.probe = probe
    return True
