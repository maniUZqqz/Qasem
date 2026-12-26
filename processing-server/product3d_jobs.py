#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""سمتِ سرورِ پردازشِ «مدل سه‌بعدی از عکس محصول»: انواعِ کار، گزارشِ توانایی در heartbeat و نگهداریِ دارایی‌ها روی همین رایانه.

انواعِ کار (همه این‌جا ثبت می‌شوند؛ پیکسل‌ها و مش را processing/product3d/p3d_pipeline.py در فرایندِ جدا می‌سازد):

    product3d.build     عکس‌ها ← حذفِ پس‌زمینه ← موتورِ تصویر←سه‌بعدی (TripoSR یا Hunyuan3D-2 mini) ← جهت‌یابی ← Blender (پاک‌سازی، اندازهٔ واقعی،
                        LOD، UV، پختِ بافت، خروجی‌ها، استودیو) ← رندر + ویدیوی چرخان ← QC. payload: {run، key، engine، quality، photos، dims_cm، material،
                        formats، accept_territory، site_budget_mb، web_names}
    product3d.fetch     فایل‌هایی از دارایی‌های یک مدل را برای سایت بفرست (آپلودِ ازسرگیر). payload: {key، names}
    product3d.drop      داراییِ یک مدل را از این رایانه پاک کن. payload: {key}
    product3d.selftest  آزمونِ پذیرشِ گره: یک بطریِ ساختگی از همهٔ لوله (Blender، خروجی‌ها، رندر، QC) می‌گذرد → selftest.json

**دارایی‌ها روی همین رایانه می‌مانند** (`<data>/assets/product3d/<key>/`): دیسکِ سایت کم است. سایت فقط «بستهٔ وب» (GLB/USDZ سبک، پوستر، زاویه‌ها،
ویدیوی کوتاه، گزارش) را به‌عنوانِ خروجیِ کار می‌گیرد؛ بقیه (.blend .fbx، OBJ zip، GLB پرجزئیات، GIF، ویدیوی کامل) را با کارِ `product3d.fetch` فقط
وقتی کاربر بخواهد. اگر آپلودِ یک فایلِ بزرگ به سایت نشد (دیسکِ سایت پر) کار شکست نمی‌خورد؛ فایل می‌ماند و گزارش «روی گره» می‌گوید.

نصبِ خودکار (بدونِ دخالتِ دستی): requirements.d/product3d.json (محیطِ venvs/product3d با torch CUDA، Blender، IS-Net، TripoSR) و
requirements.d/product3d-hunyuan.json (موتورِ جایگزین؛ اختیاری) — bootstrap.py آن‌ها را نصب می‌کند و «product3d.build» را تا آماده‌شدن در صفِ سایت نگه می‌دارد.
heartbeat:  caps["product3d"]=True، caps["product3d_version"]، caps["product3d_ready"]={build، engines{triposr،hunyuan}، blender، detail}.

نکتهٔ حافظهٔ کارت: Ollama، ComfyUI، موتورِ صوتیِ GPU و برنامه‌های gpu-peers.json مدل‌هایشان را روی کارت نگه می‌دارند؛ پیش از ساخت همه از راهِ
MANAGER ِ عامل آزاد می‌شوند و تا برگشتنِ حافظه صبر می‌شود (تابعِ free_vram؛ بی‌خطر؛ بعداً خودشان دوباره بار می‌کنند).

The module hooks itself in with one call from agent.py: `product3d_jobs.register(agent_module, HANDLERS)`.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

VERSION = "1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
P3D = os.path.join(HERE, "product3d")
PIPELINE = os.path.join(P3D, "p3d_pipeline.py")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0
KINDS = ("product3d.build", "product3d.fetch", "product3d.drop", "product3d.selftest")
#: فایل‌های بزرگ‌تر از این با آپلودِ ازسرگیر فرستاده می‌شوند؛ کوچک‌ترها با خروجیِ عادیِ کار
BIG_OUTPUT = 4 * 1024 * 1024
#: بیشترین تعدادِ مدل‌هایی که روی این گره نگه داشته می‌شوند (قدیمی‌ترها پاک می‌شوند)
KEEP_MODELS = 60
_RUN_LOCK = threading.Lock()
TERRITORY_ENGINES = ("hunyuan",)
#: حافظهٔ آزادِ لازم برای ساخت (مگابایت؛ TripoSR حدودِ ۶ گیگ)؛ کمتر از این پس از آزادسازیِ معمول ⇒ ComfyUI ِ بیکار بسته می‌شود (NM_P3D_NEED_MB)
NEED_FREE_MB = int(os.environ.get("NM_P3D_NEED_MB") or 6500)
ENGINE_FILES = {
    "triposr": (("models", "product3d", "triposr", "model.ckpt"), 1677246742),
    "hunyuan": (("models", "product3d", "hunyuan", "tencent", "Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini", "model.fp16.safetensors"), 3819958234),
}


def enabled():
    """آیا «مدل سه‌بعدی از عکس» روی این گره روشن است؟ (NM_PRODUCT3D؛ پیش‌فرض روشن). خروجی: bool."""
    return (os.environ.get("NM_PRODUCT3D") or "1").strip().lower() not in ("0", "off", "no", "false")


def _log(agent, msg):
    """لاگِ عامل با پیشوندِ product3d. ورودی: agent، پیام."""
    (getattr(agent, "log", None) or print)("product3d: %s" % msg)


# ───────────────────────────────────────────── جاها و آمادگی

def assets_root(data_root):
    """پوشهٔ دارایی‌های مدل‌ها در دادهٔ گره (`<data>/assets/product3d`). ورودی: ریشهٔ داده. خروجی: مسیر."""
    return os.path.join(data_root, "assets", "product3d")


def safe_key(key):
    """کلیدِ دارایی را به نامِ پوشهٔ امن (حروف/عدد/خط‌تیره) محدود می‌کند؛ نامعتبر ⇒ ''. ورودی: key. خروجی: str."""
    key = str(key or "")
    return key if key and all(c.isalnum() or c in "-_" for c in key) and len(key) <= 80 else ""


def venv_python(data_root):
    """پایتونِ محیطِ venvs/product3d (ویندوز/لینوکس)؛ نبود ⇒ ''. ورودی: ریشهٔ داده. خروجی: مسیر."""
    for rel in (("Scripts", "python.exe"), ("bin", "python")):
        p = os.path.join(data_root, "venvs", "product3d", *rel)
        if os.path.isfile(p):
            return p
    return ""


def _file_ok(data_root, spec):
    """آیا فایلِ مدل با اندازهٔ درست هست؟ ورودی: ریشه، (مسیرِ نسبی، اندازه). خروجی: bool."""
    rel, size = spec
    try:
        return os.path.getsize(os.path.join(data_root, *rel)) == size
    except OSError:
        return False


def engine_ready(data_root, engine):
    """آیا موتورِ engine این‌جا آماده است؟ (پایتونِ محیط + وزن‌ها + کدِ وصله‌شده؛ سنجشِ ارزان، بدونِ import ِ torch). ورودی: ریشه، موتور. خروجی: bool."""
    if not venv_python(data_root) or engine not in ENGINE_FILES or not _file_ok(data_root, ENGINE_FILES[engine]):
        return False
    if engine == "triposr":
        return (os.path.isfile(os.path.join(data_root, "vendor", "triposr", "tsr", "system.py"))
                and os.path.isfile(os.path.join(data_root, "models", "product3d", "triposr", "config.local.yaml")))
    return os.path.isfile(os.path.join(data_root, "vendor", "hunyuan3d", "hy3dgen", "shapegen", "pipelines.py"))


def caps(agent=None):
    """کلیدهای heartbeat: product3d، product3d_version، product3d_ready. ورودی: agent. خروجی: dict."""
    data = getattr(agent, "DATA", "") or ""
    blender = ""
    try:
        blender = agent.blender_path() or ""
    except Exception:  # noqa: BLE001
        blender = ""
    engines = {e: engine_ready(data, e) for e in ENGINE_FILES} if data else {}
    isnet = os.path.isfile(os.path.join(data, "models", "photo-matting", "isnet-general-use.onnx")) if data else False
    build = bool(blender and engines.get("triposr") and isnet)
    detail = ""
    if not build:
        missing = [n for n, ok in (("Blender", bool(blender)), ("TripoSR", engines.get("triposr")), ("IS-Net", isnet)) if not ok]
        detail = "نصبِ خودکارِ %s در حال انجام است" % "، ".join(missing)
    return {"product3d": True, "product3d_version": VERSION,
            "product3d_ready": {"build": build, "engines": engines, "blender": bool(blender), "isnet": isnet, "detail": detail}}


# ───────────────────────────────────────────── حافظهٔ کارت

def _ollama_unload_direct(agent):
    """بی‌مدیرِ خدمت‌ها (آزمون یا عاملِ کهنه): مدل‌های Ollama را مستقیم با keep_alive=0 بیرون می‌کشد. ورودی: agent. خروجی: تعدادِ مدلِ آزادشده."""
    n = 0
    base = os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434"
    if not base.startswith("http"):
        base = "http://" + base
    try:
        with urllib.request.urlopen(base.rstrip("/") + "/api/ps", timeout=4) as r:
            loaded = (json.loads(r.read().decode("utf-8")) or {}).get("models") or []
        for m in loaded:
            body = json.dumps({"model": m.get("name") or m.get("model"), "keep_alive": 0}).encode("utf-8")
            req = urllib.request.Request(base.rstrip("/") + "/api/generate", data=body, headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=20).read()
            n += 1
        if n:
            time.sleep(2.0)
    except Exception as exc:  # noqa: BLE001 - Ollama نبود یا جواب نداد؛ مشکلی نیست
        _log(agent, "no Ollama models to unload (%s)" % str(exc)[:80])
    return n


def free_vram(agent):
    """پیش از ساخت حافظهٔ کارت را آزاد می‌کند، مثلِ up3d: موتورِ صوتیِ GPU، مدل‌های Ollama، مدل‌های ComfyUI (POST /free) و برنامه‌های همسایهٔ
    gpu-peers.json (InstAI و …)، سپس صبر تا حافظه واقعاً برگردد (hand_over_vram). بی‌MANAGER فقط Ollama مستقیم آزاد می‌شود.

    ورودی: agent (ماژولِ عامل). خروجی: list[str] نامِ کارهایی که انجام شد (برای result.json؛ خطاها نادیده و در گزارشِ گره نوشته می‌شوند).
    """
    m = getattr(agent, "MANAGER", None)
    if m is None:
        return ["ollama:%d" % _ollama_unload_direct(agent)]
    done = []
    for name in ("stop_audio", "unload_ollama", "free_comfy"):
        try:
            getattr(m, name)()
            done.append(name)
        except Exception as exc:  # noqa: BLE001 - یک موتورِ خاموش حافظه‌ای نگه نمی‌دارد
            _log(agent, "%s failed: %s" % (name, str(exc)[:120]))
    try:
        m.hand_over_vram("comfyui", "product3d.build")    # برنامه‌های همسایه (gpu-peers.json) + صبر تا حافظه برگردد
        done.append("peers")
    except Exception as exc:  # noqa: BLE001
        _log(agent, "VRAM hand-over failed: %s" % str(exc)[:120])
    if _stop_idle_comfy(agent, m):
        done.append("stop_comfy")
    return done


def _comfy_idle(agent):
    """آیا صفِ ComfyUI خالی است (نه در حالِ اجرا، نه منتظر)؟ ComfyUI ِ خاموش یا بی‌پاسخ ⇒ False (دست نمی‌زنیم).

    ورودی: agent. خروجی: bool. فراخوانی‌شده از: _stop_idle_comfy.
    """
    try:
        base = agent.service_url("comfyui") if hasattr(agent, "service_url") else "http://127.0.0.1:8188"
        with urllib.request.urlopen(base.rstrip("/") + "/queue", timeout=10) as r:
            q = json.loads(r.read().decode("utf-8") or "{}")
        return not (q.get("queue_running") or q.get("queue_pending"))
    except Exception:  # noqa: BLE001
        return False


def _stop_idle_comfy(agent, m):
    """ComfyUI با cudaMallocAsync پس از /free حافظه را پس نمی‌دهد (روی RTX 3060 ِ گره ۱۱ از ۱۲ گیگ ماند). اگر پس از آزادسازیِ معمول
    کمتر از NEED_FREE_MB آزاد است و ComfyUI را خودِ عامل روشن کرده و بیکار است، بسته می‌شود؛ کارِ بعدیِ ComfyUI آن را دوباره روشن می‌کند.

    ورودی: agent (ماژولِ عامل)، m (MANAGER). خروجی: bool (بسته شد یا نه). اثر جانبی: بستنِ فرایندِ ComfyUI و ۳۰ ثانیه صبر برای برگشتِ حافظه.
    """
    vram = getattr(agent, "vram_mb", None)
    if vram is None:
        return False
    try:
        used, total = vram()
        if not total or used is None or total - used >= NEED_FREE_MB:
            return False
        if not (m.running("comfyui") and _comfy_idle(agent) and m.stop("comfyui")):
            return False
        _log(agent, "ComfyUI kept %d MB after /free - stopped it for the 3D build (it starts again with the next ComfyUI job)" % used)
        for _ in range(15):
            time.sleep(2)
            used, total = vram()
            if used is not None and total - used >= NEED_FREE_MB:
                break
        return True
    except Exception as exc:  # noqa: BLE001 - آزادسازی بهترین‌تلاش است
        _log(agent, "stopping ComfyUI failed: %s" % str(exc)[:120])
        return False


# ───────────────────────────────────────────── نگهداریِ دارایی‌ها

def trim_assets(data_root, keep=KEEP_MODELS, protect=""):
    """اگر بیش از keep پوشهٔ مدل هست قدیمی‌ترها را پاک می‌کند (protect دست نمی‌خورد). ورودی: ریشهٔ داده، keep، protect. خروجی: تعدادِ پاک‌شده."""
    root = assets_root(data_root)
    try:
        dirs = [(os.path.getmtime(os.path.join(root, d)), d) for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))]
    except OSError:
        return 0
    dirs.sort(reverse=True)
    gone = 0
    for _t, d in dirs[keep:]:
        if d != protect:
            shutil.rmtree(os.path.join(root, d), ignore_errors=True)
            gone += 1
    return gone


def _deliver_small_or_big(job, agent, path, name, say):
    """یک فایل را به سایت می‌فرستد: کوچک ⇒ خروجیِ عادیِ کار؛ بزرگ ⇒ آپلودِ ازسرگیر. ورودی: job، agent، مسیر، نام، say. خروجی: None یا dict{bytes، sha256} برای بزرگ‌ها. خطا: استثنا (فراخوان می‌گیرد)."""
    if os.path.getsize(path) < BIG_OUTPUT:
        shutil.copyfile(path, job.out(name))
        return None
    import edit_render

    up = edit_render.upload_resumable(job, agent, path, name, lambda msg, frac: say(min(0.99, frac), "product3d|upload"))
    return {"bytes": up["bytes"], "sha256": up["sha256"]}


# ───────────────────────────────────────────── انواعِ کار

def _pipeline_job(job, agent, payload, out_dir, work_dir, selftest=False):
    """job.json ِ لولهٔ ساخت را از payload می‌سازد. ورودی: job، agent، payload، پوشهٔ خروجی، پوشهٔ کار، selftest. خروجی: dict."""
    data = agent.DATA
    photos = [job.input_path(n) for n in (payload.get("photos") or []) if job.input_path(n)]
    j = {"data": data, "blender": agent.blender_path(), "work": work_dir, "out": out_dir, "photos": photos, "engine": payload.get("engine") or "triposr",
         "quality": payload.get("quality") or "standard", "dims_cm": payload.get("dims_cm") or None, "material": payload.get("material") or "plastic",
         "formats": payload.get("formats") or ["glb", "fbx", "usdz", "obj", "blend"], "seed": int(payload.get("seed") or 0), "python": venv_python(data)}
    if selftest:
        j.update({"engine": "synthetic", "quality": "draft", "lods": {"web": 1500, "high": 4000}, "tex": {"web": 256, "high": 256}, "bake_samples": 2,
                  "render": {"samples": 6, "size": 256, "turntable_frames": 8, "turntable_size": 128, "turntable_samples": 4}, "dims_cm": {"height": 22}})
    return j


def _run_pipeline(job, agent, jd, say):
    """p3d_pipeline.py را در فرایندِ جدا اجرا و NMPROGRESS/NMRESULT را دنبال می‌کند. ورودی: job، agent، job.json (dict)، say(frac،msg). خروجی: dict نتیجه. خطا: agent.JobError."""
    jpath = os.path.join(job.dir, "p3d-job.json")
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(jd, fh)
    py = jd["python"] or sys.executable
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    proc = subprocess.Popen([py, PIPELINE, jpath], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, cwd=job.dir,
                            creationflags=NO_WINDOW)
    result, error, tail = None, None, []
    deadline = time.time() + max(300, int(job.timeout_s) - 60)
    last = 0.0
    try:
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("NMPROGRESS "):
                _t, frac, msg = (line.split(" ", 2) + ["", ""])[:3]
                now = time.time()
                if now - last >= 2.0:
                    last = now
                    try:
                        say(float(frac), "product3d|%s" % msg.strip())
                    except ValueError:
                        pass
            elif line.startswith("NMRESULT "):
                try:
                    result = json.loads(line[9:])
                except ValueError:
                    result = None
            elif line.startswith("NMERROR "):
                try:
                    error = json.loads(line[8:])
                except ValueError:
                    error = {"code": "pipeline", "message": line[8:]}
            elif line:
                tail.append(line)
                del tail[:-30]
            if time.time() > deadline:
                proc.kill()
                raise agent.JobError("product3d: the pipeline ran out of time", retryable=False)
        proc.wait(timeout=60)
    finally:
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            with open(os.path.join(job.dir, "product3d-pipeline.log"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(tail))
        except OSError:
            pass
    if error:
        code = str(error.get("code") or "pipeline")
        raise agent.JobError("%s [%s]" % (error.get("message") or "the pipeline failed", code), retryable=code in ("memory", "engine", "infer", "build", "render"))
    if result is None:
        raise agent.JobError("product3d: the pipeline stopped without an answer (exit %s). %s" % (proc.returncode, " | ".join(tail[-4:])[-500:]), retryable=True)
    return result


def run_build(job, agent):
    """product3d.build: لوله را اجرا می‌کند، همه‌چیز را در دارایی‌های گره نگه می‌دارد و بستهٔ وب را برای سایت می‌فرستد. ورودی: job، agent. خروجی: meta (primary، big، delivered، ...)."""
    p = job.payload or {}
    engine = p.get("engine") or "triposr"
    key = safe_key(p.get("key"))
    if not key:
        raise agent.JobError("product3d: the asset key is missing or invalid", retryable=False)
    if engine in TERRITORY_ENGINES and not p.get("accept_territory"):
        raise agent.JobError("product3d: engine %s needs the territory confirmation (licence) [territory]" % engine, retryable=False)
    data = agent.DATA
    if not engine_ready(data, engine):
        raise agent.JobError("DOWNLOADING: the %s engine is still being installed on this node | هنوز نصب نشده" % engine, retryable=True)
    if not agent.blender_path():
        raise agent.JobError("DOWNLOADING: Blender is still being installed on this node | Blender هنوز نصب نشده", retryable=True)
    if not (job.payload or {}).get("photos"):
        raise agent.JobError("product3d: no photos in the job", retryable=False)

    def say(frac, msg):
        """پیشرفتِ کسری را به بازهٔ ۲٪..۹۷٪ کار نگاشت می‌کند. ورودی: کسر، پیام."""
        job.progress(max(0.02, min(0.97, 0.02 + 0.95 * frac)), msg)

    out_dir = os.path.join(assets_root(data), key)
    shutil.rmtree(out_dir, ignore_errors=True)
    os.makedirs(out_dir, exist_ok=True)
    work = os.path.join(job.dir, "p3d-work")
    shutil.rmtree(work, ignore_errors=True)
    t0 = time.time()
    say(0.0, "product3d|prep")
    with _RUN_LOCK:
        freed = free_vram(agent)
        res = _run_pipeline(job, agent, _pipeline_job(job, agent, p, out_dir, work), say)
    trim_assets(data, protect=key)
    shutil.rmtree(work, ignore_errors=True)
    res.setdefault("node", {})["vram_freed"] = freed
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    # بستهٔ وب: result.json همیشه؛ بقیه تا سقفِ سهمیه (مگابایت) که سایت می‌دهد
    budget = int(p.get("site_budget_mb") or 0) * 1024 * 1024
    names = [n for n in (p.get("web_names") or []) if n != "result.json"]
    delivered, big, skipped = [], {}, {}
    shutil.copyfile(os.path.join(out_dir, "result.json"), job.out("result.json"))
    delivered.append("result.json")
    used = 0
    for name in names:
        path = os.path.join(out_dir, name)
        if not os.path.isfile(path):
            continue
        size = os.path.getsize(path)
        if used + size > budget:
            skipped[name] = "budget"
            continue
        try:
            say(0.97, "product3d|upload")
            info = _deliver_small_or_big(job, agent, path, name, say)
            if info:
                big[name] = info
            delivered.append(name)
            used += size
        except Exception as exc:  # noqa: BLE001 - یک فایلِ نرسیده کارِ ساخت را بی‌اثر نمی‌کند؛ روی گره می‌ماند
            skipped[name] = "upload: %s" % str(exc)[:120]
            _log(agent, "could not send %s to the site (%s); it stays on this node" % (name, exc))
    return {"primary": "result.json", "engine": "product3d", "version": VERSION, "big": big, "delivered": delivered, "skipped": skipped,
            "assets_kept": True, "asset_key": key, "engine_used": engine, "seconds_total": round(time.time() - t0, 1),
            "score": (res.get("qc") or {}).get("score"), "verdict": (res.get("qc") or {}).get("verdict")}


def run_fetch(job, agent):
    """product3d.fetch: فایل‌های خواسته‌شده را از دارایی‌های گره برای سایت می‌فرستد. ورودی: job، agent. خروجی: meta {big، delivered، missing}."""
    p = job.payload or {}
    key = safe_key(p.get("key"))
    root = os.path.join(assets_root(agent.DATA), key) if key else ""
    if not root or not os.path.isdir(root):
        raise agent.JobError("product3d: the model files are no longer on this node (cleaned up) | فایل‌های مدل دیگر روی این سرور نیست", retryable=False)
    delivered, big, missing = [], {}, []
    names = [os.path.basename(n) for n in (p.get("names") or [])]
    for i, name in enumerate(names):
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            missing.append(name)
            continue
        job.progress(0.05 + 0.9 * i / max(1, len(names)), "product3d|upload")
        info = _deliver_small_or_big(job, agent, path, name, lambda frac, msg: job.progress(min(0.97, frac), msg))
        if info:
            big[name] = info
        delivered.append(name)
    if not delivered:
        raise agent.JobError("product3d: none of the requested files exists on this node", retryable=False)
    return {"primary": delivered[0], "engine": "product3d", "big": big, "delivered": delivered, "missing": missing}


def run_drop(job, agent):
    """product3d.drop: پوشهٔ داراییِ یک مدل را از گره پاک می‌کند. ورودی: job، agent. خروجی: meta."""
    key = safe_key((job.payload or {}).get("key"))
    root = os.path.join(assets_root(agent.DATA), key) if key else ""
    existed = bool(root) and os.path.isdir(root)
    if existed:
        shutil.rmtree(root, ignore_errors=True)
    with open(job.out("drop.json"), "w", encoding="utf-8") as fh:
        json.dump({"key": key, "removed": existed}, fh)
    return {"primary": "drop.json", "engine": "product3d", "removed": existed}


def run_selftest(job, agent):
    """product3d.selftest: بطریِ ساختگی از همهٔ لوله (Blender، خروجی‌ها، رندر، QC) می‌گذرد؛ selftest.json {ok، checks}. ورودی: job، agent. خروجی: meta."""
    data = agent.DATA
    checks = []

    def chk(name, ok, detail=""):
        """یک سنجش را ثبت می‌کند. ورودی: نام، نتیجه، توضیح."""
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:200]})

    chk("blender", bool(agent.blender_path()), agent.blender_path() or "not found")
    chk("python", bool(venv_python(data)), venv_python(data) or "venv missing")
    for e in ENGINE_FILES:
        chk("engine_" + e, engine_ready(data, e), "")
    out_dir = os.path.join(job.dir, "selftest-out")
    shutil.rmtree(out_dir, ignore_errors=True)
    work = os.path.join(job.dir, "selftest-work")
    res = {}
    if agent.blender_path() and venv_python(data):
        os.makedirs(job.inputs, exist_ok=True)
        photo = os.path.join(job.inputs, "selftest.png")
        subprocess.run([venv_python(data), os.path.join(P3D, "p3d_selftest.py"), "--make-photo", photo], check=False, timeout=120, creationflags=NO_WINDOW,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        chk("synthetic_photo", os.path.isfile(photo), photo)
        jd = _pipeline_job(job, agent, {"photos": ["selftest.png"]}, out_dir, work, selftest=True)
        try:
            res = _run_pipeline(job, agent, jd, lambda frac, msg: job.progress(max(0.02, min(0.95, frac)), msg))
            for name in ("web.glb", "web.usdz", "model.fbx", "model_obj.zip", "model.blend", "turntable.mp4", "angle_front.jpg", "result.json"):
                chk("file_" + name, os.path.isfile(os.path.join(out_dir, name)), "")
            qc = res.get("qc") or {}
            chk("qc", qc.get("score") is not None, "score %s" % qc.get("score"))
        except Exception as exc:  # noqa: BLE001
            chk("pipeline", False, str(exc)[:200])
    ok = all(c["ok"] for c in checks if c["name"] not in ("engine_hunyuan",))
    with open(job.out("selftest.json"), "w", encoding="utf-8") as fh:
        json.dump({"ok": ok, "checks": checks, "version": VERSION, "timings": (res or {}).get("timings")}, fh, ensure_ascii=False, indent=1)
    shutil.rmtree(out_dir, ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)
    return {"primary": "selftest.json", "engine": "product3d", "ok": ok, "checks": checks}


# ───────────────────────────────────────────── وصل‌شدن به عامل

def run(job, agent):
    """مدیرِ همهٔ انواعِ product3d.* (ثبت‌شده با register). ورودی: job، agent. خروجی: meta."""
    if not enabled():
        raise agent.JobError("product3d is switched off on this node (NM_PRODUCT3D=0)", retryable=False)
    fn = {"product3d.build": run_build, "product3d.fetch": run_fetch, "product3d.drop": run_drop, "product3d.selftest": run_selftest}[job.kind]
    return fn(job, agent)


def register(agent, handlers):
    """یک بار از agent.py صدا زده می‌شود: handler ها را می‌افزاید و کلیدهای این قابلیت را به هر heartbeat اضافه می‌کند. ورودی: agent، handlers. خروجی: bool."""
    if not enabled():
        return False
    for kind in KINDS:
        handlers[kind] = (lambda job, _a=agent: run(job, _a))
    orig = agent.Capabilities.probe
    if not getattr(orig, "_product3d", False):
        def probe(self):
            """سنجشِ توانایی‌های گره + کلیدهای product3d. خروجی: dict."""
            out = orig(self)
            try:
                out.update(caps(agent))
            except Exception as e:  # noqa: BLE001 - heartbeat هرگز نباید به‌خاطرِ این بخوابد
                out["product3d"] = False
                _log(agent, "capabilities could not be read: %s" % e)
            return out

        # نشانه‌های پوشش‌های قبلی (abagram و ...) روی تابعِ تازه بماند؛ هر ماژول با همین نشانه می‌فهمد یک بار ثبت شده
        probe.__dict__.update(getattr(orig, "__dict__", {}))
        probe._product3d = True
        agent.Capabilities.probe = probe
    return True
