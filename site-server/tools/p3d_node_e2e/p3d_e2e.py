# -*- coding: utf-8 -*-
"""آزمونِ سرتاسریِ واقعیِ «مدل سه‌بعدی از عکس محصول» روی سرورِ پردازش (RTX 3060) — مقایسهٔ TripoSR و Hunyuan3D-2 mini روی عکس‌های واقعیِ محصول.

کارِ خودکارِ p3d-e2e در NM-Autopilot این فایل را با پایتونِ venvs/product3d اجرا می‌کند (هر ۱۰ دقیقه تا وقتی e2e.done نوشته شود).
ورودی: پوشهٔ کیت (همین پوشه): code/ (کپیِ processing/product3d و photo_matting.py)، photos/ و photos.json ({file، label، dims_cm}).
خروجی: results/<عکس>-<موتور>/ (result.json، poster.jpg، angle_*.jpg)، summary.json، compare.jpg، و در پایان e2e.done.
دور (round): هر دور کیتِ جدا در پوشهٔ جدا دارد (C:/NM-Server/product3d-e2e[-<دور>])؛ فایلِ اختیاریِ e2e.json در کیت با {"engines": [...]}
موتورهای همین دور را تعیین می‌کند و تا همهٔ آن‌ها نصب نشده‌اند دور منتظر می‌ماند (مثلاً دورِ hy منتظرِ وزن‌های Hunyuan3D-2 mini).
اثرِ جانبی: کارتِ گرافیک را از مدل‌های Ollama/ComfyUI آزاد می‌کند (بی‌خطر؛ خودشان دوباره بار می‌کنند). هیچ دانلودی نمی‌کند؛ اگر وزن‌ها یا حافظهٔ کارت
آماده نباشند بی‌نوشتنِ e2e.done بیرون می‌رود تا دورِ بعدیِ Autopilot دوباره امتحان کند.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

KIT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(__file__))
CODE = os.path.join(KIT, "code")
PIPE = os.path.join(CODE, "product3d", "p3d_pipeline.py")
RES = os.path.join(KIT, "results")


def log(msg):
    """یک خطِ زمان‌دار در خروجی (e2e.log). ورودی: پیام. خروجی: ندارد."""
    print(time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg), flush=True)


def data_root():
    """ریشهٔ دادهٔ سرورِ پردازش (node-data) را پیدا می‌کند. خروجی: مسیر یا ''."""
    for d in (os.environ.get("NM_DATA_DIR", ""), r"C:\NM-Server\node-data", r"C:\NM-Server\data", r"C:\NM-Server\processing\data"):
        if d and os.path.isdir(os.path.join(d, "venvs", "product3d")):
            return d
    return ""


def free_vram():
    """مدل‌های Ollama (keep_alive=0) و ComfyUI (/free) را از کارت بیرون می‌کند؛ خطا نادیده. خروجی: ندارد."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=5) as r:
            for m in json.load(r).get("models") or []:
                body = json.dumps({"model": m.get("name"), "keep_alive": 0}).encode()
                urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate", body, {"Content-Type": "application/json"}), timeout=30).read()
                log("ollama unload %s" % m.get("name"))
    except Exception as exc:  # noqa: BLE001 - Ollama نیست یا خاموش است
        log("ollama: %s" % exc)
    try:
        body = json.dumps({"unload_models": True, "free_memory": True}).encode()
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8188/free", body, {"Content-Type": "application/json"}), timeout=10).read()
        log("comfy /free ok")
    except Exception as exc:  # noqa: BLE001
        log("comfy: %s" % exc)


def comfy_idle():
    """آیا صفِ ComfyUI (127.0.0.1:8188) خالی است؟ بی‌پاسخ ⇒ False. خروجی: bool."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:8188/queue", timeout=10) as r:
            q = json.load(r)
        return not (q.get("queue_running") or q.get("queue_pending"))
    except Exception:  # noqa: BLE001
        return False


def stop_idle_comfy():
    """ComfyUI ِ بیکار که پس از /free حافظه را نگه داشته (cudaMallocAsync) بسته می‌شود؛ عاملِ NM با کارِ بعدیِ ComfyUI دوباره روشنش می‌کند.
    PID از صاحبِ درگاهِ 8188 (netstat) پیدا می‌شود. خروجی: bool (بسته شد یا نه). اثر جانبی: taskkill.
    """
    if not comfy_idle():
        return False
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=30).stdout
        pids = {ln.split()[-1] for ln in out.splitlines() if ":8188 " in ln and "LISTENING" in ln}
        for pid in pids:
            subprocess.run(["taskkill", "/T", "/F", "/PID", pid], capture_output=True, timeout=30)
            log("ComfyUI pid %s stopped (it kept the card after /free; the NM agent starts it again on demand)" % pid)
        return bool(pids)
    except Exception as exc:  # noqa: BLE001
        log("stop comfy: %s" % exc)
        return False


def vram_free_mb():
    """حافظهٔ آزادِ کارت (مگابایت) از nvidia-smi؛ نامعلوم ⇒ -1."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=30).stdout
        return int(out.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return -1


def engines(data):
    """موتورهای آماده را برمی‌گرداند: triposr همیشه (اگر وزنش هست)، hunyuan فقط اگر کد و وزنش نصب شده. خروجی: list."""
    out = []
    if os.path.isfile(os.path.join(data, "models", "product3d", "triposr", "model.ckpt")):
        out.append("triposr")
    hy = os.path.join(data, "models", "product3d", "hunyuan")
    if os.path.isdir(os.path.join(data, "vendor", "hunyuan3d")) and os.path.isdir(hy) and any(f.endswith((".safetensors", ".ckpt")) for _r, _d, fs in os.walk(hy) for f in fs):
        out.append("hunyuan")
    return out


def wanted_engines():
    """موتورهای خواسته‌شدهٔ این دور از KIT/e2e.json ({"engines": [...]}). خروجی: list (خالی = همهٔ موتورهای آماده، با TripoSR ِ اجباری)."""
    try:
        with open(os.path.join(KIT, "e2e.json"), encoding="utf-8") as fh:
            return [str(e) for e in (json.load(fh).get("engines") or []) if e]
    except (OSError, ValueError):
        return []


def pick_engines(ready, wanted):
    """موتورهای اجرای این دور. ورودی: ready (نصب‌شده‌ها)، wanted (خواسته‌شده‌ها یا خالی).
    خروجی: (engines، missing) — missing موتورهای خواسته‌شدهٔ هنوز نصب‌نشده (دور منتظر می‌ماند)؛ بی wanted: TripoSR لازم است.
    """
    if wanted:
        missing = [e for e in wanted if e not in ready]
        return ([] if missing else list(wanted)), missing
    if "triposr" not in ready:
        return [], ["triposr"]
    return list(ready), []


def run_one(data, photo, engine):
    """یک ساختِ کامل (عکس × موتور) با p3d_pipeline. ورودی: ریشهٔ داده، ردیفِ photos.json، موتور. خروجی: dict خلاصه."""
    key = "%s-%s" % (os.path.splitext(photo["file"])[0], engine)
    out = os.path.join(RES, key)
    work = os.path.join(KIT, "work", key)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    py = os.path.join(data, "venvs", "product3d", "Scripts", "python.exe")
    job = {"data": data, "blender": os.path.join(data, "vendor", "blender", "blender.exe"), "work": work, "out": out,
           "photos": [os.path.join(KIT, "photos", photo["file"])], "engine": engine, "quality": "standard", "dims_cm": photo.get("dims_cm"),
           "material": photo.get("material") or "plastic", "formats": ["glb", "fbx", "usdz", "obj", "blend"], "seed": 0, "python": py}
    jp = os.path.join(work, "job.json")
    with open(jp, "w", encoding="utf-8") as fh:
        json.dump(job, fh)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1", PYTHONPATH=CODE)
    t = time.time()
    res, err, tail = None, None, []
    try:
        p = subprocess.run([py, PIPE, jp], capture_output=True, timeout=3600, env=env, cwd=work, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for line in p.stdout.decode("utf-8", "replace").splitlines():
            if line.startswith("NMRESULT "):
                res = json.loads(line[9:])
            elif line.startswith("NMERROR "):
                err = json.loads(line[8:])
            tail.append(line[:300])
    except subprocess.TimeoutExpired:
        err = {"code": "timeout", "message": "بیش از یک ساعت"}
    with open(os.path.join(out, "run.log"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(tail[-400:]))
    row = {"key": key, "photo": photo["file"], "label": photo.get("label"), "engine": engine, "wall_s": round(time.time() - t, 1)}
    if res:
        with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
        qc = res.get("qc") or {}
        row.update({"ok": True, "qc_score": qc.get("score"), "verdict": qc.get("verdict") or qc.get("verdict_fa"), "issues": qc.get("issues"),
                    "iou": (res.get("orientation") or {}).get("iou"), "timings": res.get("timings"), "files": sorted(os.listdir(out))})
    else:
        row.update({"ok": False, "error": err or {"code": "no-result", "message": "\n".join(tail[-5:])}})
    shutil.rmtree(work, ignore_errors=True)
    log("%s -> %s" % (key, json.dumps({k: row.get(k) for k in ("ok", "qc_score", "verdict", "iou", "wall_s")}, ensure_ascii=False)))
    return row


def sheet(rows):
    """برگهٔ مقایسه: هر ردیف = عکس + پوسترِ هر موتور. ورودی: ردیف‌های خلاصه. خروجی: مسیرِ compare.jpg یا ''."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return ""
    photos = []
    for r in rows:
        if r["photo"] not in photos:
            photos.append(r["photo"])
    engs = sorted({r["engine"] for r in rows})
    S = 320
    im = Image.new("RGB", (S * (1 + len(engs)), S * len(photos)), "white")
    dr = ImageDraw.Draw(im)
    for i, ph in enumerate(photos):
        src = Image.open(os.path.join(KIT, "photos", ph)).convert("RGB")
        src.thumbnail((S, S))
        im.paste(src, (0, i * S))
        for j, e in enumerate(engs):
            r = next((x for x in rows if x["photo"] == ph and x["engine"] == e), None)
            pp = os.path.join(RES, "%s-%s" % (os.path.splitext(ph)[0], e), "poster.jpg")
            if os.path.isfile(pp):
                t = Image.open(pp).convert("RGB")
                t.thumbnail((S, S))
                im.paste(t, ((j + 1) * S, i * S))
            dr.text(((j + 1) * S + 6, i * S + 6), "%s qc=%s iou=%s" % (e, r and r.get("qc_score"), r and r.get("iou")), fill=(200, 0, 0))
    p = os.path.join(KIT, "compare.jpg")
    im.save(p, quality=85)
    return p


def main():
    """اجرای همهٔ عکس‌ها × موتورهای این دور و نوشتنِ summary.json/compare.jpg/e2e.done (فقط وقتی هر موتور دستِ کم یک ساختِ موفق داشت).
    کدِ خروج همیشه ۰ (Autopilot دوباره امتحان می‌کند)."""
    data = data_root()
    if not data:
        log("node-data/venvs/product3d not found - waiting")
        return 0
    ready = engines(data)
    engs, missing = pick_engines(ready, wanted_engines())
    if missing:
        if missing == ["triposr"]:
            log("TripoSR weights not installed yet - waiting (engines=%s)" % ready)
        else:
            log("engines not installed yet: %s - waiting (ready=%s)" % (",".join(missing), ready))
        return 0
    free_vram()
    time.sleep(5)
    fm = vram_free_mb()
    if 0 <= fm < 6500 and stop_idle_comfy():
        time.sleep(20)
        fm = vram_free_mb()
    if 0 <= fm < 6500:
        log("GPU busy (free %d MB) - try again next tick" % fm)
        return 0
    with open(os.path.join(KIT, "photos.json"), encoding="utf-8") as fh:
        photos = json.load(fh)
    os.makedirs(RES, exist_ok=True)
    rows = []
    for ph in photos:
        for e in engs:
            rows.append(run_one(data, ph, e))
    summary = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "engines": engs, "vram_free_mb_at_start": fm, "rows": rows}
    with open(os.path.join(KIT, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)
    sheet(rows)
    if all(any(r.get("ok") for r in rows if r["engine"] == e) for e in engs):
        with open(os.path.join(KIT, "e2e.done"), "w") as fh:
            fh.write(summary["at"])
        log("E2E DONE")
    else:
        log("E2E: an engine had no successful run - will retry next tick")
    return 0


if __name__ == "__main__":
    sys.exit(main())
