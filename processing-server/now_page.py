# -*- coding: utf-8 -*-
"""now_page.py — صفحهٔ محلیِ «الان چه کاری انجام می‌شود» + کنترل‌ها، درونِ خودِ عاملِ NM (۲٫۴۵).

http://127.0.0.1:8799/  (فقط 127.0.0.1؛ پورت: NM_NOW_PORT؛ خاموش: NM_NOW_PAGE=0). عامل هرگز پنجره‌ای باز نمی‌کند؛
میان‌برِ «الان چه کاری انجام می‌شود» روی دسکتاپ و منوی شروع را autostart.ensure_now_shortcut می‌سازد.

سه بخش:
  ۱) Control — وضعِ کنترل‌ها روی همین کامپیوتر: مکثِ کلِ سرور (حالتِ بازی، ماندگار در control/node-pause.json)، مکث/ادامه/لغو/
     برگرداندنِ هر کار (دروازهٔ Job.progress)، مکثِ دانلودها، و دفترِ کنترل‌ها (control/actions.jsonl: زمان، چه کسی، از کجا، نتیجه).
  ۲) Now — جمع‌آوری فقط وقتی کسی صفحه را باز دارد (آخرین درخواست < ۶۰ ثانیه) یا پنلِ سایت نگاه می‌کند: کارهای در حالِ اجرا
     (از حافظهٔ خودِ عامل + «برای چه» از سایت)، صفِ انتظار با دلیل، کارهای تمام‌شده، دانلودها/نصب‌ها، کارتِ گرافیک/پردازنده/رم/دیسک/خط،
     مدل‌های بارشدهٔ Ollama/ComfyUI، برنامه‌ها با توضیح، اتصال‌های راه‌دور (با «دستیارِ مدیریتیِ NM» = node_helper.py کامل‌تر).
  ۳) سرورِ HTTP ِ محلی با محافظِ Host/Origin و توکنِ CSRF؛ و همگام‌سازی با پنل (POST /api/v1/compute/node/now/): عکسِ فشرده
     می‌رود، کنترل‌های کارکنانِ پنل برمی‌گردند و نتیجه‌شان دورِ بعد گزارش می‌شود.
هیچ رازی (توکن، رمز، کلید) نشان داده نمی‌شود: هر متنِ بیرونی از now_info.mask می‌گذرد.
"""
import collections
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import now_files
import now_info as NI  # noqa: E402

try:
    import node_helper as NH  # noqa: E402
except Exception:  # noqa: BLE001 - صفحه بی‌دستیار هم کار می‌کند
    NH = None

IS_WIN = sys.platform.startswith("win")
NOWIN = 0x08000000
PORT = int(os.environ.get("NM_NOW_PORT") or 8799)
ENABLED = str(os.environ.get("NM_NOW_PAGE", "1")).strip().lower() not in ("0", "off", "false", "no")
VIEW_S = 60                       # صفحه پس از این‌قدر ثانیه بی‌درخواست «بسته» حساب می‌شود ⇒ جمع‌آوری می‌ایستد
COLLECT_EVERY_S = 4
SERVER_EVERY_S = 15
PANEL_SLOW_S = 60                 # همگام‌سازی با پنل وقتی کسی نگاه نمی‌کند (فقط دادهٔ درونِ حافظه؛ بی PowerShell)
PANEL_FAST_S = 15
PANEL_MAX_BYTES = 8000
HELPER_WAIT_S = 25
A = None                          # ماژولِ agent (register آن را می‌گذارد)
NOW = None                        # نمونهٔ Now


def _instai():
    """ماژولِ همسایگیِ InstAI، اگر در این نسخه باشد و کارِ کارگر را بلد باشد."""
    try:
        import instai_jobs

        return instai_jobs if hasattr(instai_jobs, "worker_now") else None
    except Exception:  # noqa: BLE001
        return None


def _hold_instai(st):
    """مکثِ کلِ سرور کارگرِ InstAI را هم نگه می‌دارد (همان کارت است)؛ «ادامه» هر دو را. ورودی: وضعِ مکث یا None."""
    IJ = _instai()
    if IJ is None:
        return
    try:
        if st:
            IJ.hold_worker(st.get("until") or 0, st.get("by") or "", st.get("requeue", True))
        else:
            IJ.release_worker()
    except Exception as e:  # noqa: BLE001
        print("[now] InstAI worker: %s" % e, flush=True)


class Requeued(Exception):
    """کار به خواستِ مالکِ سرورِ پردازش رها و به صف برگردانده می‌شود (run_job آن را می‌گیرد)."""


def _now():
    """ساعتِ فعلی (ثانیه)؛ جدا تا آزمون‌ها بتوانند عوضش کنند.

    خروجی: float.
    """
    return time.time()


# ───────────────────────────── ۱) کنترل‌ها

class Control:
    """وضعِ کنترل‌های محلی: مکثِ کلی، دروازهٔ کارها، مکثِ دانلود و دفترِ کنترل‌ها.

    متدها: paused, set_pause, clear_pause, job_started, job_ended, on_progress, gate, mark_job, log_action, actions.
    همهٔ وضع‌های ماندگار در <data>/control/ است.
    """

    def __init__(self, data, clock=_now, sleep=time.sleep):
        """سازنده: پوشهٔ کنترل را می‌سازد و مکثِ ماندگار را می‌خواند.

        ورودی: data (پوشهٔ دادهٔ عامل)، clock، sleep (برای آزمون).
        """
        self.data = data
        self.cdir = os.path.join(data, "control")
        os.makedirs(self.cdir, exist_ok=True)
        self.clock = clock
        self.sleep = sleep
        self.lock = threading.RLock()
        self.jobs = {}                                  # uid -> {job, kind, lane, started, hist, message, live, paused_until, want}
        self.recent = collections.deque(maxlen=20)      # کارهای تمام‌شدهٔ همین اجرای عامل
        self.on_pause = None                            # هنگامِ مکثِ کلی با وضعِ مکث، و هنگامِ ادامه با None صدا زده می‌شود (کارگرِ InstAI)

    # ---- مکثِ کلی (حالتِ بازی)
    def _pause_path(self):
        """مسیرِ فایلِ مکثِ کلی.

        خروجی: str.
        """
        return os.path.join(self.cdir, "node-pause.json")

    def paused(self):
        """مکثِ کلیِ فعلی یا None؛ مکثی که زمانش گذشته خودکار برداشته می‌شود.

        خروجی: dict | None.
        """
        try:
            with open(self._pause_path(), encoding="utf-8") as fh:
                st = json.load(fh)
        except (OSError, ValueError):
            return None
        until = float(st.get("until") or 0)
        if until and self.clock() >= until:
            self.clear_pause("پایانِ زمانِ مکث", source="timer")
            return None
        return st

    def set_pause(self, minutes, who, requeue=True, why=""):
        """مکثِ کلی: کارِ تازه برداشته نمی‌شود؛ کارهای در حالِ اجرا (اگر requeue) به صف برمی‌گردند.

        ورودی: minutes (۰ = تا ادامهٔ دستی)، who، requeue، why (دلیل به زبانِ ساده؛ همان روی صفحه دیده می‌شود)؛ خروجی: dict ِ وضع؛ اثر جانبی: نوشتنِ فایل.
        """
        st = {"at": self.clock(), "until": (self.clock() + minutes * 60) if minutes else 0, "by": who, "requeue": bool(requeue)}
        if why:
            st["why"] = str(why)[:200]
        _write_json(self._pause_path(), st)
        if self.on_pause is not None:
            self.on_pause(st)                          # کارگرِ InstAI روی همین کارت هم می‌ایستد
        if requeue:
            with self.lock:
                for info in self.jobs.values():
                    info["want"] = "requeue"
        return st

    def clear_pause(self, who, source="local"):
        """پایانِ مکثِ کلی.

        ورودی: who، source؛ خروجی: bool (مکثی بود یا نه)؛ اثر جانبی: حذفِ فایل + ثبت در دفتر.
        """
        try:
            os.remove(self._pause_path())
        except OSError:
            return False
        if self.on_pause is not None:
            self.on_pause(None)
        self.log_action({"action": "node.resume", "who": who, "source": source, "ok": True, "text": "سرورِ پردازش دوباره کار برمی‌دارد."})
        return True

    # ---- کارها
    def job_started(self, job, lane="main"):
        """کارِ تازه‌ای شروع شد: در فهرستِ «در حالِ اجرا» ثبت می‌شود.

        ورودی: job (agent.Job)، lane.
        """
        with self.lock:
            self.jobs[job.uid] = {"job": job, "uid": job.uid, "kind": job.kind, "lane": lane, "started": self.clock(),
                                  "hist": [], "fraction": 0.0, "message": "", "live": {}, "paused_until": None, "want": None}
            if (self.paused() or {}).get("requeue"):
                self.jobs[job.uid]["want"] = "requeue"

    def job_delivering(self, job):
        """کار روی کارت تمام شده و فقط فایلش به سایت می‌رود (عامل ۲٫۵۴): راهرویش «send» می‌شود و پیامش همین را می‌گوید؛
        کارِ بعدی هم‌زمان روی کارت شروع می‌شود.

        ورودی: job.
        """
        with self.lock:
            info = self.jobs.get(job.uid)
            if info is not None:
                info["lane"] = "send"
                info["fraction"] = max(info.get("fraction") or 0.0, 0.99)
                info["message"] = "ساخته شد؛ فایل در حالِ ارسال به سایت است"      # agent.DELIVERING_TEXT

    def job_ended(self, job, outcome, error=""):
        """کار تمام شد (done / failed / cancelled / requeued / lost): به «تمام‌شده‌های اخیر» می‌رود.

        ورودی: job، outcome، error.
        """
        with self.lock:
            info = self.jobs.pop(job.uid, None) or {}
            started = info.get("started") or self.clock()
            self.recent.appendleft({"uid": job.uid, "kind": job.kind, "kind_fa": NI.job_fa(job.kind, getattr(job, "payload", {})), "outcome": outcome,
                                    "error": NI.mask(error, 200), "seconds": round(self.clock() - started), "at": self.clock(),
                                    "purpose": NI.local_purpose(job.kind, getattr(job, "payload", {}))})

    def on_progress(self, job, fraction, message="", meta=None):
        """هر گزارشِ پیشرفتِ کار از این‌جا می‌گذرد: تاریخچه برای ETA، و دروازهٔ مکث/لغو/برگرداندن.

        ورودی: job، fraction، message، meta؛ خطا: Requeued (کار باید رها شود).
        """
        with self.lock:
            info = self.jobs.get(job.uid)
            if info is not None:
                try:
                    f = float(fraction)
                except (TypeError, ValueError):
                    f = None
                if f is not None:
                    info["fraction"] = f
                    info["hist"] = (info["hist"] + [(self.clock(), f)])[-40:]
                if message:
                    info["message"] = NI.mask(message, 160)
                if isinstance(meta, dict):
                    info["live"] = {k: meta[k] for k in ("done", "total", "speed", "phase", "bytes_done", "bytes_total") if k in meta}
        self.gate(job)

    def gate(self, job):
        """دروازه: لغو ⇒ job.cancelled؛ برگرداندن ⇒ Requeued؛ مکث ⇒ همین‌جا صبر (هر ۶۰ ثانیه یک «زنده‌ام» به سایت تا مهلتِ کار نسوزد).

        ورودی: job؛ خطا: Requeued؛ اثر جانبی: انتظار.
        """
        last_keep = self.clock()
        while True:
            with self.lock:
                info = self.jobs.get(job.uid)
                if info is None:
                    return
                want, until, frac = info.get("want"), info.get("paused_until"), info.get("fraction") or 0.0
                if until and self.clock() >= until:
                    info["paused_until"] = None
                    until = None
            if want == "cancel":
                job.cancelled = True
                return
            if want == "requeue":
                raise Requeued()
            if not until:
                return
            if self.clock() - last_keep >= 60:
                last_keep = self.clock()
                try:
                    r = job.site.post("/api/v1/compute/jobs/%s/progress/" % job.uid,
                                      {"progress": frac, "message": "مکث به خواستِ مالکِ سرورِ پردازش"})
                    if isinstance(r, dict) and r.get("cancel"):
                        job.cancelled = True
                        return
                except Exception:  # noqa: BLE001 - خطِ بد مکث را نمی‌شکند
                    pass
            self.sleep(1.0)

    def mark_job(self, uid, want=None, pause_minutes=None):
        """فرمانِ مالک برای یک کار: want = cancel/requeue، یا مکث (دقیقه) / ادامه (pause_minutes=0).

        ورودی: uid (کامل یا ۸ حرفِ اول)، want، pause_minutes؛ خروجی: info یا None.
        """
        with self.lock:
            info = self.jobs.get(uid) or next((v for k, v in self.jobs.items() if k.startswith(uid)), None)
            if info is None:
                return None
            if want:
                info["want"] = want
                info["paused_until"] = None
            if pause_minutes is not None:
                info["paused_until"] = (self.clock() + pause_minutes * 60) if pause_minutes else None
            return info

    # ---- دانلودها
    def downloads_held(self):
        """دانلودهای مدل به خواستِ مالک مکث‌اند؟ (ماندگار).

        خروجی: dict | None.
        """
        return _read_json(os.path.join(self.cdir, "downloads-held.json"))

    def set_downloads_held(self, who, held):
        """مکث/ادامهٔ ماندگارِ دانلودها.

        ورودی: who، held (bool)؛ اثر جانبی: نوشتن/حذفِ فایل.
        """
        p = os.path.join(self.cdir, "downloads-held.json")
        if held:
            _write_json(p, {"at": self.clock(), "by": who})
        else:
            try:
                os.remove(p)
            except OSError:
                pass

    # ---- دفترِ کنترل‌ها
    def log_action(self, entry):
        """یک کنترل را با زمان و «چه کسی» در control/actions.jsonl می‌نویسد (۵۰۰ خطِ آخر می‌ماند).

        ورودی: entry = {action, who, source, ok, text, args?}؛ اثر جانبی: نوشتنِ فایل.
        """
        e = {"at": self.clock(), **{k: (NI.mask(v, 300) if isinstance(v, str) else v) for k, v in entry.items()}}
        p = os.path.join(self.cdir, "actions.jsonl")
        try:
            with open(p, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(e, ensure_ascii=False, default=str) + "\n")
            if os.path.getsize(p) > 400 * 1024:
                with open(p, encoding="utf-8") as fh:
                    lines = fh.readlines()[-500:]
                with open(p, "w", encoding="utf-8") as fh:
                    fh.writelines(lines)
        except OSError:
            pass
        return e

    def actions(self, n=30):
        """آخرین کنترل‌ها (تازه‌ترین اول).

        ورودی: n؛ خروجی: list.
        """
        try:
            with open(os.path.join(self.cdir, "actions.jsonl"), encoding="utf-8") as fh:
                lines = fh.readlines()[-n:]
        except OSError:
            return []
        out = []
        for line in reversed(lines):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
        return out


def _write_json(path, obj):
    """نوشتنِ اتمیِ JSON.

    ورودی: path، obj.
    """
    tmp = "%s.%s.tmp" % (path, uuid.uuid4().hex[:6])
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, default=str)
    os.replace(tmp, path)


def _read_json(path, default=None):
    """خواندنِ JSON؛ نبود/خراب ⇒ default.

    ورودی: path، default؛ خروجی: مقدار.
    """
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _cmd(cmd, timeout=15):
    """اجرای بی‌پنجرهٔ یک فرمان؛ خروجی متن یا «».

    ورودی: cmd، timeout؛ خروجی: str.
    """
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout,
                              creationflags=NOWIN if IS_WIN else 0).stdout.decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return ""


def _http_json(url, method="GET", body=None, timeout=2.0):
    """یک درخواستِ کوچکِ محلی (Ollama/ComfyUI)؛ خطا ⇒ None.

    ورودی: url، method، body، timeout؛ خروجی: dict | None.
    """
    import urllib.request
    try:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        return json.loads(raw.decode("utf-8")) if raw.strip() else {}
    except Exception:  # noqa: BLE001
        return None


# ───────────────────────────── ۲) جمع‌آوری

class Now:
    """جمع‌آوریِ وضعیت برای صفحه و پنل + اجرای کنترل‌ها.

    متدها: touch_view, viewing, state, collect, compact, perform, sync, helper_alive.
    `snap_provider` (برای آزمون) جای PowerShell/دستیار را می‌گیرد.
    """

    def __init__(self, agent, control, snap_provider=None):
        """سازنده.

        ورودی: agent (ماژولِ عامل یا شیءِ ساختگی در آزمون)، control (Control)، snap_provider (اختیاری).
        """
        self.A = agent
        self.ctl = control
        self.snap_provider = snap_provider
        self.lock = threading.Lock()
        self.last_view = 0.0
        self.view_marked = 0.0
        self.st = {}
        self.st_at = 0.0
        self.prev_net = None
        self.prev_files = {}
        self.files_at = 0.0
        self.files = []
        self.server = {"at": 0.0, "data": None, "err": ""}
        self.last_limited = {"at": 0.0, "snap": {}}
        self.panel = {"at": 0.0, "watch": False, "done": [], "every": PANEL_SLOW_S}
        self.csrf = secrets.token_urlsafe(24)
        self.files_map = now_files.Files(getattr(agent, "DATA", "") or "", HERE)
        self.host_ip = {}

    # ---- نگاه کردن
    def touch_view(self):
        """کسی صفحه را باز دارد: جمع‌آوری روشن و فایلِ control/viewing (برای دستیار) تازه می‌شود.

        اثر جانبی: نوشتنِ فایلِ کوچک (حداکثر هر ۲۰ ثانیه).
        """
        self.last_view = _now()
        if _now() - self.view_marked > 20:
            self.view_marked = _now()
            try:
                with open(os.path.join(self.ctl.cdir, "viewing"), "w") as fh:
                    fh.write(str(int(_now())))
            except OSError:
                pass

    def viewing(self):
        """صفحهٔ محلی در ۶۰ ثانیهٔ اخیر خوانده شده؟

        خروجی: bool.
        """
        return _now() - self.last_view < VIEW_S

    def helper_alive(self):
        """دستیارِ مدیریتی (SYSTEM) زنده است؟ (فایلِ helper-alive در ۳۰ ثانیهٔ اخیر).

        خروجی: bool.
        """
        p = os.path.join(self.ctl.cdir, "helper-alive")
        try:
            return _now() - os.path.getmtime(p) < 30
        except OSError:
            return False

    # ---- عکسِ سیستم
    def system_snap(self):
        """فرایندها/اتصال‌ها/رخدادها: از دستیار اگر تازه است، وگرنه جمع‌آوریِ محدود (کاربرِ عادی) با PowerShell.

        خروجی: dict.
        """
        if self.snap_provider is not None:
            return self.snap_provider()
        hs = _read_json(os.path.join(self.ctl.cdir, "helper-snap.json"))
        if isinstance(hs, dict) and _now() - float(hs.get("at") or 0) < 15:
            return hs
        if not IS_WIN or NH is None:
            return {"procs": [], "conns": [], "ssh_events": [], "privileged": False}
        if _now() - self.last_limited["at"] >= COLLECT_EVERY_S:
            self.last_limited = {"at": _now(), "snap": NH.collect(privileged=False)}
        return self.last_limited["snap"]

    def gpu(self):
        """کارتِ گرافیک با nvidia-smi: نام، مصرف، VRAM، دما، توان و VRAM ِ هر برنامه.

        خروجی: dict ({} اگر کارتِ NVIDIA نیست).
        """
        g = {}
        out = _cmd(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                    "--format=csv,noheader,nounits"], 10)
        if out.strip():
            f = [x.strip() for x in out.strip().splitlines()[0].split(",")]
            try:
                g = {"name": f[0], "util": int(float(f[1])), "mem_used": int(float(f[2])), "mem_total": int(float(f[3])),
                     "temp": int(float(f[4])), "power": float(f[5]) if f[5] not in ("[N/A]", "") else None}
            except (ValueError, IndexError):
                g = {"name": f[0] if f else ""}
        apps = []
        for line in _cmd(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader,nounits"], 10).strip().splitlines():
            f = [x.strip() for x in line.split(",")]
            if len(f) >= 3:
                try:
                    apps.append({"pid": int(f[0]), "name": os.path.basename(f[1]), "mem": int(float(f[2]))})
                except ValueError:
                    pass
        g["apps"] = apps
        return g

    def models(self):
        """مدل‌های بارشده: Ollama (/api/ps: نام، VRAM، تا کی می‌ماند) و ComfyUI (/queue، /system_stats).

        خروجی: dict.
        """
        url = self._service_url("ollama", "http://127.0.0.1:11434")
        ps = _http_json(url + "/api/ps", timeout=1.5)
        oll = {"up": ps is not None, "loaded": [{"name": NI.mask(m.get("name"), 60), "vram": m.get("size_vram"), "until": m.get("expires_at")}
                                             for m in (ps or {}).get("models", [])]}
        curl = self._service_url("comfyui", "http://127.0.0.1:8188")
        q = _http_json(curl + "/queue", timeout=1.5)
        comfy = {"up": q is not None, "running": len((q or {}).get("queue_running", []) or []), "pending": len((q or {}).get("queue_pending", []) or [])}
        if q is not None:
            ss = _http_json(curl + "/system_stats", timeout=1.5) or {}
            dev = ((ss.get("devices") or [{}])[0]) if isinstance(ss, dict) else {}
            if dev.get("vram_total"):
                comfy["vram_used"] = int(dev.get("vram_total", 0)) - int(dev.get("vram_free", 0))
        return {"ollama": oll, "comfyui": comfy}

    def _service_url(self, key, default):
        """نشانیِ سرویسِ محلی از تنظیماتِ عامل (یا پیش‌فرض).

        ورودی: key، default؛ خروجی: str.
        """
        try:
            return self.A.service_url(key).rstrip("/")
        except Exception:  # noqa: BLE001
            return default

    def disks(self):
        """جای آزادِ دیسک‌ها (ویندوز: C تا H؛ جای دیگر: /).

        خروجی: [{drive, free, total}].
        """
        out = []
        for root in (["%s:\\" % L for L in "CDEFGH"] if IS_WIN else ["/"]):
            try:
                u = shutil.disk_usage(root)
                out.append({"drive": root.rstrip(":\\") or "/", "free": u.free, "total": u.total})
            except OSError:
                pass
        return out

    def download_dirs(self):
        """پوشه‌هایی که فایلِ نیمه‌کاره (.part) در آن‌ها دنبال می‌شود: پوشه‌های دادهٔ عامل + NM_NOW_DL_DIRS + C:\\NM-Server\\{dl,tmp,backups}.

        خروجی: [مسیر].
        """
        data = getattr(self.A, "DATA", "") or ""
        dirs = [os.path.join(data, x) for x in ("models", "downloads", "pip-wheels", "updates", "vendor", "work")]
        dirs += [d for d in str(os.environ.get("NM_NOW_DL_DIRS") or "").split(";") if d.strip()]
        if IS_WIN:
            dirs += [os.path.join(r"C:\NM-Server", x) for x in ("dl", "tmp", "backups", "voicech", "product3d")]
        return [d for d in dirs if os.path.isdir(d)]

    def partial_files(self):
        """فایل‌هایی که همین حالا دانلود می‌شوند (.part/.partial/… که در ۳ دقیقهٔ اخیر بزرگ شده‌اند) با سرعت؛ هر ۱۰ ثانیه، حداکثر ۱٫۵ ثانیه کار.

        خروجی: [{name, what, size, total, speed, eta_s}].
        """
        if _now() - self.files_at < 10:
            return self.files
        t0 = _now()
        rx = re.compile(r"\.(part|partial|incomplete|download|crdownload)$", re.I)
        found = {}
        for d in self.download_dirs():
            base = d.rstrip("\\/").count(os.sep)
            for root, dirs, files in os.walk(d):
                if root.count(os.sep) - base >= 4 or _now() - t0 > 1.5:
                    dirs[:] = []
                dirs[:] = [x for x in dirs if x.lower() not in ("venv", "venvs", "site-packages", "__pycache__", "node_modules", ".git")]
                for fn in files:
                    if not rx.search(fn):
                        continue
                    p = os.path.join(root, fn)
                    try:
                        s = os.stat(p)
                    except OSError:
                        continue
                    if _now() - s.st_mtime > 180:
                        continue
                    total = None
                    for sp in (re.sub(r"\.part$", ".state", p), p + ".state"):
                        sj = _read_json(sp) if sp != p and os.path.exists(sp) else None
                        if isinstance(sj, dict):
                            total = sj.get("size") or sj.get("total") or sj.get("length")
                    found[p] = {"name": NI.mask(fn, 80), "what": NI.what_file(p), "size": s.st_size, "total": total}
        t = _now()
        for p, f in found.items():
            prev = self.prev_files.get(p)
            if prev and t > prev[1]:
                f["speed"] = max(0.0, (f["size"] - prev[0]) / (t - prev[1]))
                if f.get("total") and f["speed"] > 0:
                    f["eta_s"] = max(0, (int(f["total"]) - f["size"]) / f["speed"])
        self.prev_files = {p: (f["size"], t) for p, f in found.items()}
        self.files_at = t
        self.files = sorted(found.values(), key=lambda f: -(f.get("speed") or 0))[:20]
        return self.files

    # ---- بخش‌ها
    def jobs_running(self, gpu=None, programs=None):
        """کارهای در حالِ اجرای همین عامل با پیشرفت، ETA، مکث، و «برای چه» (از سایت اگر رسیده).

        ورودی: gpu، programs (برای VRAM ِ سرویسِ کار)؛ خروجی: list.
        """
        server_rows = {r.get("uid"): r for r in ((self.server.get("data") or {}).get("running") or [])}
        vram = {}
        for p in programs or []:
            if p.get("gpu_mem"):
                vram[p["title"]] = vram.get(p["title"], 0) + p["gpu_mem"]
        out = []
        with self.ctl.lock:
            infos = list(self.ctl.jobs.values())
        for info in infos:
            job = info["job"]
            sr = server_rows.get(job.uid) or {}
            svc = NI.kind_service(info["kind"])
            svc_vram = sum(v for k, v in vram.items() if svc and svc.lower()[:5] in k.lower().replace(" ", ""))
            out.append({
                "uid": job.uid, "short": job.uid[:8], "kind": info["kind"], "kind_fa": NI.job_fa(info["kind"], getattr(job, "payload", {})),
                "purpose": sr.get("purpose_fa") or NI.local_purpose(info["kind"], getattr(job, "payload", {})),
                "store": sr.get("store") or "", "title": sr.get("title") or "", "lane": info.get("lane"),
                "started": info["started"], "progress": info.get("fraction") or 0.0, "message": info.get("message") or "",
                "eta_s": NI.eta_seconds(info.get("hist")), "live": info.get("live") or {}, "service": svc,
                "vram_mb": svc_vram or None, "paused": bool(info.get("paused_until")), "paused_until": info.get("paused_until"),
                "want": info.get("want"), "attempt": sr.get("attempts"),
            })
        return out

    def instai(self):
        """کارگرِ InstAI روی همین کارت: {alive, state, task, recent, paused, server, version} یا None (این رایانه با سایتِ InstAI جفت نیست)."""
        IJ = _instai()
        if IJ is None:
            return None
        try:
            svc = IJ.get_service()
            w = IJ.worker_now(svc.folder or svc.remembered())
        except Exception:  # noqa: BLE001 - یک بخشِ صفحه هرگز بقیه را نمی‌اندازد
            return None
        if not w:
            return None
        t = w.get("task") or None
        return {"alive": bool(w.get("alive")), "state": w.get("state") or "off", "online": bool(w.get("online")), "server": NI.mask(w.get("server"), 80),
                "version": NI.mask(w.get("version"), 20), "note": NI.mask(w.get("note"), 160), "paused": w.get("paused"),
                "task": {"title": NI.mask(t.get("title"), 80), "text": NI.mask(t.get("text_fa") or t.get("text"), 160), "progress": t.get("progress") or 0.0,
                         "started": t.get("started")} if isinstance(t, dict) else None,
                "recent": [{"title": NI.mask(r.get("title"), 80), "at": r.get("at"), "seconds": r.get("seconds"), "outcome": r.get("outcome"), "error": NI.mask(r.get("error"), 160)}
                           for r in (w.get("recent") or [])[:12] if isinstance(r, dict)]}

    def downloads(self):
        """دانلودها و نصب‌ها: دانلودِ مدل‌های NM (DownloadManager)، دانلودِ مدلِ Ollama (کارِ ollama.pull)، نصب‌های خودکار (bootstrap)، فایل‌های نیمه‌کاره.

        خروجی: list ِ {key, what, why, bytes, total, speed, eta_s, state, held, can_pause}.
        """
        out = []
        held = bool(self.ctl.downloads_held())
        dm = getattr(self.A, "DOWNLOADS", None)
        if dm is not None:
            try:
                running = dm.running()
                pr = dm.progress() if running else None
                if running or held or dm.waiting():
                    cur = (pr or {}).get("current") or {}
                    out.append({"key": "models", "what": "دانلودِ مدل‌های NM" + (" — «%s»" % NI.mask(cur.get("id"), 60) if cur.get("id") else ""),
                                "why": "مدل‌هایی که قابلیت‌های روشنِ پنل لازم دارند (%s)" % "، ".join(NI.mask(x, 30) for x in ((pr or {}).get("packages") or [])[:4]) if pr else "مدل‌هایی که قابلیت‌های روشنِ پنل لازم دارند",
                                "bytes": (pr or {}).get("bytes_done"), "total": (pr or {}).get("bytes_total"),
                                "state": "held" if held else ("running" if running else "waiting"), "held": held, "can_pause": True})
            except Exception:  # noqa: BLE001
                pass
        with self.ctl.lock:
            infos = list(self.ctl.jobs.values())
        for info in infos:
            if info["kind"] == "ollama.pull":
                lv = info.get("live") or {}
                tag = NI.mask((getattr(info["job"], "payload", {}) or {}).get("tag") or "", 60)
                out.append({"key": "job:" + info["uid"], "uid": info["uid"], "what": "دانلودِ مدلِ هوشِ مصنوعی «%s»" % tag,
                            "why": "برای نوشتنِ متن/تحلیلِ تصویر در سایت", "bytes": lv.get("done") or lv.get("bytes_done"),
                            "total": lv.get("total") or lv.get("bytes_total"), "speed": lv.get("speed"),
                            "state": "held" if info.get("paused_until") else "running", "held": bool(info.get("paused_until")), "can_pause": True})
        bs = getattr(self.A, "BOOTSTRAP", None)
        if bs is not None:
            try:
                st = bs.status()
                for fkey, f in (st.get("features") or {}).items():
                    for it in f.get("items") or []:
                        if it.get("state") == "installing":
                            out.append({"key": "boot:%s:%s" % (fkey, it.get("id")), "what": "نصبِ «%s»" % NI.mask(it.get("title"), 80),
                                        "why": "پیش‌نیازِ «%s» (نصبِ خودکار)" % NI.mask(f.get("title"), 80), "progress": it.get("progress"),
                                        "state": "running", "held": False, "can_pause": False, "detail": NI.mask(it.get("detail"), 120)})
            except Exception:  # noqa: BLE001
                pass
        for f in self.partial_files():
            out.append({"key": "file:" + f["name"], "what": "دانلودِ " + (f.get("what") or f["name"]), "why": "فایل: " + f["name"],
                        "bytes": f.get("size"), "total": f.get("total"), "speed": f.get("speed"), "eta_s": f.get("eta_s"),
                        "state": "running", "held": False, "can_pause": False})
        for d in out:
            if d.get("speed") and d.get("total") and d.get("bytes") is not None and not d.get("eta_s"):
                d["eta_s"] = max(0, (float(d["total"]) - float(d["bytes"])) / float(d["speed"]))
        return out

    def programs(self, snap, gpu):
        """برنامه‌های شناخته‌شدهٔ در حالِ اجرا با توضیح؛ آن‌هایی که NM اجرا کرده «بستنی» هستند.

        ورودی: snap، gpu؛ خروجی: list.
        """
        procs = snap.get("procs") or []
        mine = NI.descendants(procs, os.getpid())
        mgr = getattr(self.A, "MANAGER", None)
        keyed = {}
        if mgr is not None:
            for k, p in list(getattr(mgr, "procs", {}).items()):
                if p is not None and p.poll() is None:
                    keyed[p.pid] = k
                    mine.add(p.pid)
        rows = NI.classify_processes(procs, (gpu or {}).get("apps"), mine)
        for r in rows:
            r["key"] = keyed.get(r["pid"], "")
            r["can_stop"] = bool(r["by_node"]) and r["pid"] != os.getpid()
        return rows

    def autopilot(self):
        """کارهای خودگردانِ اختیاری (C:\\NM-Server\\autopilot یا NM_AUTOPILOT_DIR) اگر روی این کامپیوتر هست.

        خروجی: dict | None.
        """
        ap = os.environ.get("NM_AUTOPILOT_DIR") or (r"C:\NM-Server\autopilot" if IS_WIN else "")
        if not ap or not os.path.isfile(os.path.join(ap, "jobs.json")):
            return None
        return NI.autopilot_rows(_read_json(os.path.join(ap, "jobs.json"), {}), _read_json(os.path.join(ap, "state.json"), {}),
                                 os.path.exists(os.path.join(ap, "paused.txt")))

    def site_host_ips(self):
        """نشانی‌های IP ِ سایتِ NM و رله (برای شناختنِ «جریانِ رله/پراکسی» در اتصال‌ها).

        خروجی: (ip ِ سایت، [ip های رله]).
        """
        hosts = []
        try:
            hosts.append(urlparse(self.A.CONFIG.get("site") or "").hostname or "")
        except Exception:  # noqa: BLE001
            hosts.append("")
        relay = [h for h in str(os.environ.get("NM_RELAY_HOSTS") or "").split(",") if h.strip()]
        if IS_WIN:                     # رلهٔ پیوند (اگر این کامپیوتر دارد): فقط نامِ میزبان خوانده می‌شود، نه رمز
            try:
                with open(r"C:\NM-Server\link\relay.url", encoding="utf-8-sig") as fh:
                    relay.append(urlparse(fh.read().strip()).hostname or "")
            except OSError:
                pass
        ips = []
        for h in hosts + relay:
            if not h:
                ips.append("")
                continue
            if h not in self.host_ip:
                try:
                    self.host_ip[h] = socket.gethostbyname(h)
                except OSError:
                    self.host_ip[h] = h
            ips.append(self.host_ip[h])
        return (ips[0] if ips else ""), [x for x in ips[1:] if x]

    def remote(self, snap):
        """اتصال‌های راه‌دورِ همین حالا + اخیر + زمان‌سنج‌های بستن/مکث + وضعِ دستیار.

        ورودی: snap؛ خروجی: dict.
        """
        site_ip, relay_ips = self.site_host_ips()
        items = NI.remote_items(snap, site_ip, relay_ips)
        timers = {"remote_block": _read_json(os.path.join(self.ctl.cdir, "remote-block.json")),
                  "link_pause": _read_json(os.path.join(self.ctl.cdir, "link-pause.json"))}
        for k, v in list(timers.items()):
            if isinstance(v, dict):
                timers[k] = {"until": v.get("until"), "by": NI.mask(v.get("by"), 80), "at": v.get("at")}
        return {"items": items, "recent": NI.recent_remote(snap), "timers": timers, "helper": self.helper_alive(),
                "privileged": bool(snap.get("privileged")), "is_windows": IS_WIN}

    #: فقط وقتی سایت جواب نمی‌دهد: آیا جای دیگری جواب می‌دهد؟ (تنها یک اتصالِ خالی به سرورِ نامِ دامنه؛ هیچ داده‌ای فرستاده نمی‌شود)
    NET_PROBES = (("217.218.127.127", 53), ("1.1.1.1", 443), ("8.8.8.8", 53))

    def net_ok(self):
        """اینترنتِ همین کامپیوتر کار می‌کند؟ یعنی دست‌کم یکی از NET_PROBES وصل می‌شود.

        خروجی: bool.
        """
        for addr in self.NET_PROBES:
            try:
                socket.create_connection(addr, timeout=1.5).close()
                return True
            except OSError:
                continue
        return False

    def server_down(self):
        """راهِ سایت بسته است: دلیل، شروعِ قطعی و تعدادِ نتیجه‌های منتظر را در کش می‌گذارد (متن: now_info.link_text)."""
        con, box = getattr(self.A, "CONNECT", None), getattr(self.A, "OUTBOX", None)
        since = getattr(con, "down_since", None) or self.server.get("since") or _now()
        try:
            unsent = box.count() if box is not None else 0
        except Exception:  # noqa: BLE001 - شمارشِ صندوق نباید صفحه را خراب کند
            unsent = 0
        net = self.net_ok()
        self.server.update(since=since, net=net, unsent=unsent, err=NI.link_text(net, since, unsent, _now()))

    def server_queue(self):
        """صفِ همین سرور از دیدِ سایت (GET /api/v1/compute/node/now/ با توکنِ گره)، هر ۱۵ ثانیه.

        خروجی: dict ِ کش {at, data, err}.
        """
        if _now() - self.server["at"] < SERVER_EVERY_S:
            return self.server
        self.server["at"] = _now()
        site = getattr(self.A, "SITE_FOR_NOW", None)
        if site is None:
            self.server["err"] = "هنوز به سایت وصل نشده"
            return self.server
        try:
            # راهِ بسته صفحه را ۲۰ ثانیه منتظر نمی‌گذارد: بعد از اولین شکست مهلت کوتاه می‌شود
            d = site.get_json("/api/v1/compute/node/now/", timeout=20 if not self.server.get("since") else 5)
            if isinstance(d, dict):
                self.server.update(data=d, err="", got=_now(), since=None, net=None, unsent=0)
        except Exception as e:  # noqa: BLE001
            code = re.search(r"HTTP (\d{3})", str(e))
            if code and code.group(1) == "404":
                self.server.update(err="سایت هنوز این بخش را ندارد (نسخهٔ قدیمی)", since=None, net=None)
            elif code:               # سایت جواب داد، ولی با خطا: راه باز است
                self.server.update(err="سایت جواب داد ولی با خطا (کدِ %s)؛ خودش دوباره امتحان می‌شود." % NI.fa(code.group(1)), since=None, net=None)
            else:
                self.server_down()
        return self.server

    def collect(self):
        """کلِ وضعیتِ صفحه را می‌سازد (فقط وقتی کسی نگاه می‌کند صدا زده می‌شود).

        خروجی: dict (همان JSON ِ /api/now).
        """
        t = _now()
        snap = self.system_snap() or {}
        gpu = self.gpu()
        line = {}
        if snap.get("net_rx") is not None:
            if self.prev_net and t > self.prev_net[2]:
                line = {"down": max(0, (snap["net_rx"] - self.prev_net[0]) / (t - self.prev_net[2])),
                        "up": max(0, (snap.get("net_tx", 0) - self.prev_net[1]) / (t - self.prev_net[2]))}
            self.prev_net = (snap["net_rx"], snap.get("net_tx", 0), t)
        self.server_queue()
        programs = self.programs(snap, gpu)
        pause = self.ctl.paused()
        cfg = getattr(self.A, "CONFIG", {}) or {}
        sd = self.server.get("data") or {}
        st = {
            "at": t, "port": PORT,
            "node": {"name": NI.mask(cfg.get("name") or socket.gethostname(), 60), "version": getattr(self.A, "VERSION", "?"),
                     "paused": pause, "boot": snap.get("boot"), "console_user": NI.mask(snap.get("console_user"), 60),
                     "helper": self.helper_alive(), "pid": os.getpid()},
            "jobs": {"running": self.jobs_running(gpu, programs), "waiting": sd.get("waiting") or [],
                     "recent": list(self.ctl.recent), "server_recent": sd.get("recent") or [], "counts": sd.get("counts") or {}},
            "downloads": self.downloads(),
            "instai": self.instai(),
            "system": {"cpu": snap.get("cpu"), "mem_total": snap.get("mem_total"), "mem_free": snap.get("mem_free"), "gpu": gpu,
                       "disks": self.disks(), "line": line},
            "models": self.models(),
            "programs": programs,
            "remote": self.remote(snap),
            "autopilot": self.autopilot(),
            "server": {"ok": bool(sd) and not self.server.get("err"), "err": self.server.get("err"), "at": self.server.get("got"),
                       "since": self.server.get("since"), "net": self.server.get("net"), "unsent": self.server.get("unsent") or 0},
            "actions": self.ctl.actions(30),
            "catalog": {k: {"title": v[0], "effect": v[1]} for k, v in NI.ACTIONS.items()},
            "limits": {"max": NI.MAX_MINUTES, "default": NI.DEFAULT_MINUTES},
        }
        if snap.get("error"):
            st["system"]["error"] = snap["error"]
        st["diagnosis"] = NI.diagnose(st)
        with self.lock:
            self.st, self.st_at = st, t
        return st

    def state(self, max_age=COLLECT_EVERY_S):
        """آخرین وضعیت؛ اگر کهنه‌تر از max_age است دوباره جمع می‌شود.

        ورودی: max_age؛ خروجی: dict.
        """
        if _now() - self.st_at > max_age:
            try:
                return self.collect()
            except Exception as e:  # noqa: BLE001
                return {"at": _now(), "error": NI.mask(e, 300), "node": {}, "jobs": {}, "catalog": {}}
        return self.st

    # ---- کنترل‌ها
    def helper_call(self, action, args, who, wait_s=HELPER_WAIT_S):
        """یک کنترلِ نیازمندِ دسترسیِ سیستم را به دستیار می‌سپارد و تا wait_s ثانیه منتظرِ جواب می‌ماند.

        ورودی: action، args، who؛ خروجی: (ok, متن).
        """
        if not self.helper_alive():
            return False, ("این کنترل به «دستیارِ مدیریتیِ NM» نیاز دارد که روی این کامپیوتر روشن نیست. یک بار Setup-Services.bat را "
                           "با تأییدِ مدیر اجرا کنید (یا: python node_helper.py --install).")
        rid = uuid.uuid4().hex[:16]
        self.touch_view()
        _write_json(os.path.join(self.ctl.cdir, "helper-in", rid + ".json"),
                    {"id": rid, "action": action, "args": args, "who": who, "at": _now()})
        out = os.path.join(self.ctl.cdir, "helper-out", rid + ".json")
        end = _now() + wait_s
        while _now() < end:
            r = _read_json(out)
            if isinstance(r, dict):
                try:
                    os.remove(out)
                except OSError:
                    pass
                return bool(r.get("ok")), str(r.get("text") or "")
            time.sleep(0.3)
        return False, "دستیار در %s ثانیه جواب نداد؛ کمی بعد دوباره نگاه کنید." % NI.fa(wait_s)

    def perform(self, action, args, who, source="local"):
        """اجرای یک کنترل (از صفحهٔ محلی یا پنل) با ثبت در دفتر.

        ورودی: action، args، who، source (local/panel)؛ خروجی: (ok, متنِ فارسی).
        """
        ok, clean = NI.check_action(action, args)
        if not ok:
            self.ctl.log_action({"action": action, "who": who, "source": source, "ok": False, "text": clean})
            return False, clean
        try:
            ok, text = self._perform(action, clean, who)
        except Exception as e:  # noqa: BLE001
            ok, text = False, "خطا: %s" % NI.mask(e, 200)
        self.ctl.log_action({"action": action, "title": NI.ACTIONS[action][0], "who": who, "source": source, "ok": ok, "text": text,
                             "args": {k: v for k, v in clean.items() if k != "i_understand"}})
        self.st_at = 0.0
        return ok, text

    def _perform(self, action, a, who):
        """بدنهٔ کنترل‌ها (پس از سنجش).

        ورودی: action، a (args ِ پاک)، who؛ خروجی: (ok, متن).
        """
        A = self.A
        mgr = getattr(A, "MANAGER", None)
        if action == "diagnose":
            d = NI.diagnose(self.state(0))
            return True, " | ".join(x["text"] for x in d)
        if action == "node.pause":
            st = self.ctl.set_pause(a["minutes"], who, a.get("requeue", True))
            self.ctl.set_downloads_held(who, True)
            dm = getattr(A, "DOWNLOADS", None)
            if dm is not None and hasattr(dm, "hold"):
                dm.hold("the node is paused on the now page")
            freed = self.free_gpu(mgr)
            until = ("تا %s" % time.strftime("%H:%M", time.localtime(st["until"]))) if st["until"] else "تا وقتی «ادامه» بزنید"
            return True, "سرورِ پردازش مکث شد (%s). %s" % (until, freed)
        if action == "node.resume":
            was = self.ctl.clear_pause(who)
            self.ctl.set_downloads_held(who, False)
            dm = getattr(A, "DOWNLOADS", None)
            if dm is not None and hasattr(dm, "release"):
                dm.release()
            return True, "سرورِ پردازش دوباره کار برمی‌دارد." if was else "سرور مکث نبود."
        if action in ("instai.pause", "instai.resume"):
            IJ = _instai()
            if IJ is None or not self.instai():
                return False, "این کامپیوتر با سایتِ InstAI جفت نیست."
            if action == "instai.resume":
                return bool(IJ.release_worker()), "InstAI دوباره کار برمی‌دارد."
            ok = IJ.hold_worker(_now() + a["minutes"] * 60 if a["minutes"] else 0, who, a.get("requeue", True))
            return bool(ok), "InstAI مکث شد؛ کارش به صفِ سایت برمی‌گردد و با «ادامه» از سر گرفته می‌شود." if ok else "فرمان نوشته نشد."
        if action.startswith("job."):
            info = self.ctl.mark_job(a["uid"], want={"job.cancel": "cancel", "job.requeue": "requeue"}.get(action),
                                     pause_minutes=a.get("minutes") if action == "job.pause" else (0 if action == "job.resume" else None))
            if info is None:
                return False, "این کار دیگر روی این سرور در حالِ اجرا نیست."
            if action == "job.cancel" and info["kind"].startswith(("comfy.", "brandchar.")):
                _http_json(self._service_url("comfyui", "http://127.0.0.1:8188") + "/interrupt", "POST", {}, timeout=5)
            return True, {"job.pause": "کار در گامِ بعدیِ پیشرفت مکث می‌کند (حداکثر %s دقیقه)." % NI.fa(a.get("minutes") or 30),
                          "job.resume": "کار ادامه پیدا می‌کند.", "job.cancel": "کار در گامِ بعدی لغو می‌شود.",
                          "job.requeue": "کار در گامِ بعدی رها می‌شود و به صف برمی‌گردد."}[action]
        if action == "download.pause":
            self.ctl.set_downloads_held(who, True)
            dm = getattr(A, "DOWNLOADS", None)
            if dm is not None and hasattr(dm, "hold"):
                dm.hold("paused on the now page")
            with self.ctl.lock:
                for info in self.ctl.jobs.values():
                    if info["kind"] == "ollama.pull":
                        info["paused_until"] = _now() + 30 * 60
            return True, "دانلودِ مدل‌ها مکث شد؛ فایل‌های نیمه‌کاره می‌مانند."
        if action == "download.resume":
            self.ctl.set_downloads_held(who, False)
            dm = getattr(A, "DOWNLOADS", None)
            if dm is not None and hasattr(dm, "release"):
                dm.release()
            with self.ctl.lock:
                for info in self.ctl.jobs.values():
                    if info["kind"] == "ollama.pull":
                        info["paused_until"] = None
            return True, "دانلودِ مدل‌ها ادامه پیدا می‌کند."
        if action == "program.stop":
            return self.stop_program(a, mgr)
        if action == "model.unload":
            if mgr is None:
                return False, "مدیرِ سرویس‌ها در دسترس نیست."
            svc = a.get("service") or "ollama"
            if svc == "comfyui":
                return (bool(mgr.free_comfy()), "حافظهٔ ComfyUI خالی شد.")
            if a.get("model"):
                r = _http_json(self._service_url("ollama", "http://127.0.0.1:11434") + "/api/generate", "POST",
                               {"model": a["model"], "keep_alive": 0}, timeout=30)
                return (r is not None, "مدلِ «%s» از حافظهٔ کارتِ گرافیک بیرون رفت." % a["model"] if r is not None else "Ollama جواب نداد.")
            return (bool(mgr.unload_ollama()), "مدل‌های Ollama از حافظهٔ کارتِ گرافیک بیرون رفتند.")
        if action in NI.HELPER_ACTIONS:
            return self.helper_call(action, a, who)
        return False, "ناشناخته"

    def free_gpu(self, mgr):
        """حالتِ بازی: صدا، Ollama و ComfyUI حافظهٔ کارتِ گرافیک را پس می‌دهند؛ سرویس‌هایی که NM اجرا کرده بسته می‌شوند.

        ورودی: mgr (ServiceManager)؛ خروجی: متنِ فارسی.
        """
        if mgr is None:
            return ""
        done = []
        for fn, label in ((getattr(mgr, "stop_audio", None), "صدا"), (getattr(mgr, "unload_ollama", None), "Ollama"),
                          (getattr(mgr, "free_comfy", None), "ComfyUI")):
            try:
                if fn is not None:
                    fn()
                    done.append(label)
            except Exception:  # noqa: BLE001
                pass
        for key in list(getattr(mgr, "procs", {}) or {}):
            try:
                if mgr.stop(key):
                    done.append(key)
            except Exception:  # noqa: BLE001
                pass
        return ("کارتِ گرافیک آزاد شد (%s)." % "، ".join(dict.fromkeys(done))) if done else ""

    def stop_program(self, a, mgr):
        """بستنِ برنامه‌ای که NM اجرا کرده: با کلیدِ سرویس (ServiceManager) یا pid ِ یکی از نوادگانِ عامل (هرگز خودِ عامل).

        ورودی: a {key|pid}، mgr؛ خروجی: (ok, متن)؛ اثر جانبی: بستنِ فرایند.
        """
        if a.get("key"):
            if a["key"] == "downloads":
                return self._perform("download.pause", {}, "?")
            if mgr is None or a["key"] not in (getattr(mgr, "procs", {}) or {}):
                return False, "این برنامه را NM اجرا نکرده یا دیگر باز نیست."
            return (bool(mgr.stop(a["key"])), "«%s» بسته شد؛ اگر کاری لازمش داشته باشد NM دوباره بازش می‌کند." % a["key"])
        pid = int(a["pid"])
        snap = self.system_snap() or {}
        mine = NI.descendants(snap.get("procs") or [], os.getpid())
        if pid == os.getpid() or pid not in mine:
            return False, "فقط برنامه‌هایی که NM اجرا کرده از این‌جا بسته می‌شوند."
        if IS_WIN:
            _cmd(["taskkill", "/T", "/F", "/PID", str(pid)], 30)
        else:
            try:
                os.kill(pid, 15)
            except OSError as e:
                return False, str(e)
        return True, "برنامه (شمارهٔ %s) بسته شد." % NI.fa(pid)

    # ---- پنلِ سایت
    def compact(self):
        """عکسِ فشرده برای کارتِ «الان» ِ پنل (حداکثر ~۸ کیلوبایت): کارها، دانلودها، مکث‌ها، و اگر تازه است سیستم/مدل‌ها/اتصال‌ها.

        خروجی: dict.
        """
        fresh = _now() - self.st_at < 30 and self.st
        st = self.st if fresh else {}
        run = self.jobs_running()
        d = {"at": _now(), "version": getattr(self.A, "VERSION", "?"), "paused": self.ctl.paused(),
             "running": [{k: r.get(k) for k in ("uid", "short", "kind", "kind_fa", "purpose", "progress", "message", "eta_s", "paused", "started", "want")}
                         for r in run],
             "downloads": [{k: x.get(k) for k in ("key", "uid", "what", "why", "bytes", "total", "speed", "eta_s", "state", "held", "can_pause")}
                           for x in self.downloads()[:6]] if fresh else [],
             "downloads_held": bool(self.ctl.downloads_held()),
             "recent": list(self.ctl.recent)[:8], "actions": self.ctl.actions(8), "helper": self.helper_alive(), "fresh": bool(fresh)}
        if fresh:
            sysm = st.get("system") or {}
            g = sysm.get("gpu") or {}
            d["system"] = {"cpu": sysm.get("cpu"), "mem_total": sysm.get("mem_total"), "mem_free": sysm.get("mem_free"),
                           "gpu": {k: g.get(k) for k in ("name", "util", "mem_used", "mem_total", "temp")}, "line": sysm.get("line"),
                           "disks": sysm.get("disks")}
            d["models"] = st.get("models")
            ia = st.get("instai") or None                  # همان ردیفِ InstAI ِ کنسول، برای پنلِ سایت
            if ia:
                t = ia.get("task") or None
                d["instai"] = {**{k: ia.get(k) for k in ("alive", "online", "server", "version", "paused")},
                               "task": {k: str(t.get(k) or "")[:160] if k in ("title", "text") else t.get(k) for k in ("title", "text", "progress", "started")} if t else None}
            d["programs"] = [{k: p.get(k) for k in ("pid", "key", "title", "why", "by_node", "can_stop", "gpu_mem")} for p in (st.get("programs") or [])[:12]]
            rm = st.get("remote") or {}
            d["remote"] = {"items": [{k: i.get(k) for k in ("id", "kind", "title", "meaning", "from", "user", "key", "since", "can_disconnect")}
                                     for i in (rm.get("items") or [])[:10]], "timers": rm.get("timers"), "helper": rm.get("helper")}
            ap = st.get("autopilot") or None
            if ap:
                d["autopilot"] = {"paused_all": ap.get("paused_all"), "jobs": [{k: j.get(k) for k in ("name", "title", "state_fa", "can_pause", "can_resume")}
                                                                             for j in ap.get("jobs") or []][:15]}
            d["diagnosis"] = st.get("diagnosis")
        for drop in ("autopilot", "programs", "actions", "recent", "remote", "diagnosis", "downloads"):
            if len(json.dumps(d, ensure_ascii=False, default=str).encode("utf-8")) <= PANEL_MAX_BYTES:
                break
            d.pop(drop, None)
        return d

    def sync(self, site, force=False):
        """همگام‌سازی با پنل (از حلقهٔ اصلیِ عامل): عکسِ فشرده + نتیجهٔ کنترل‌های قبلی می‌رود؛ کنترل‌های تازهٔ کارکنان برمی‌گردد و
        هر کدام در یک رشتهٔ جدا اجرا می‌شود (حلقهٔ اصلی منتظر نمی‌ماند). سایتِ قدیمی (۴۰۴) ⇒ هر ۳۰ دقیقه یک بار امتحان.

        ورودی: site (agent.Site)، force؛ اثر جانبی: درخواستِ شبکه.
        """
        if not force and _now() - self.panel["at"] < self.panel["every"]:
            return
        self.panel["at"] = _now()
        if self.panel.get("watch") and not self.viewing():
            try:                                   # پنل نگاه می‌کند: یک جمع‌آوریِ سبک تا کارت «زنده» باشد
                self.touch_view()
                self.collect()
            except Exception:  # noqa: BLE001
                pass
        done, self.panel["done"] = self.panel["done"], []
        try:
            r = site.post("/api/v1/compute/node/now/", {"snapshot": self.compact(), "done": done}, timeout=30)
        except Exception as e:  # noqa: BLE001
            if "404" in str(e):
                self.panel["every"] = 1800
            else:
                self.panel["done"] = done + self.panel["done"]          # دورِ بعد دوباره
            return
        if not isinstance(r, dict):
            return
        self.panel["watch"] = bool(r.get("watch"))
        self.panel["every"] = PANEL_FAST_S if self.panel["watch"] or self.ctl.jobs else PANEL_SLOW_S
        for act in (r.get("actions") or [])[:5]:
            threading.Thread(target=self._panel_act, args=(act,), daemon=True, name="now-panel-act").start()

    def _panel_act(self, act):
        """یک کنترلِ پنل را اجرا و نتیجه را برای همگام‌سازیِ بعدی نگه می‌دارد.

        ورودی: act = {id, action, args, by}.
        """
        who = "%s (پنلِ سایت)" % NI.mask(act.get("by") or "کارمند", 60)
        ok, text = self.perform(str(act.get("action") or ""), act.get("args") or {}, who, source="panel")
        self.panel["done"].append({"id": act.get("id"), "ok": ok, "text": text, "at": _now()})
        self.panel["at"] = 0.0                     # نتیجه زود برسد


# ───────────────────────────── ۳) سرورِ HTTP ِ محلی

def page_html(csrf):
    """صفحهٔ HTML با توکنِ CSRF ِ همین اجرا.

    ورودی: csrf؛ خروجی: bytes.
    """
    with open(os.path.join(HERE, "now_page.html"), encoding="utf-8") as fh:
        return fh.read().replace("__NM_CSRF__", csrf).encode("utf-8")


def allowed_host(host, port=None):
    """محافظِ «DNS rebinding»: فقط Host = 127.0.0.1:پورت یا localhost:پورت پذیرفته می‌شود.

    ورودی: host (سرآیند)، port؛ خروجی: bool.
    """
    port = port or PORT
    return (host or "").strip().lower() in ("127.0.0.1:%d" % port, "localhost:%d" % port)


def allowed_origin(origin, port=None):
    """Origin ِ درخواستِ نوشتنی باید همین صفحه باشد (نبودنش فقط برای ابزارهای بی‌مرورگر پذیرفته است).

    ورودی: origin، port؛ خروجی: bool.
    """
    port = port or PORT
    if not origin:
        return True
    return origin.strip().lower() in ("http://127.0.0.1:%d" % port, "http://localhost:%d" % port)


class Handler(BaseHTTPRequestHandler):
    """پاسخ‌گوی HTTP ِ صفحه: GET / (صفحه)، GET /api/now (وضعیت)، POST /api/act (کنترل با CSRF).

    هر پاسخ no-store است؛ هیچ درخواستی از بیرونِ 127.0.0.1 نمی‌رسد چون سرور فقط روی 127.0.0.1 گوش می‌دهد.
    """
    server_version = "NM-now"
    sys_version = ""

    def log_message(self, *a):
        """لاگِ پیش‌فرضِ کنسول خاموش (پنجره/کنسولِ عامل شلوغ نشود)."""

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        """فرستادنِ پاسخ با سرآیندهای امن.

        ورودی: code، body (bytes)، ctype.
        """
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
                                                    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        """پاسخِ JSON.

        ورودی: code، obj.
        """
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"))

    def do_GET(self):  # noqa: N802
        """GET: صفحه یا وضعیت.

        اثر جانبی: touch_view (جمع‌آوری روشن).
        """
        port = self.server.server_address[1]
        if not allowed_host(self.headers.get("Host"), port):
            return self._json(403, {"error": "forbidden host"})
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            NOW.touch_view()
            return self._send(200, page_html(NOW.csrf), "text/html; charset=utf-8")
        if path == "/api/now":
            NOW.touch_view()
            return self._json(200, NOW.state())
        if path == "/api/files":                          # پوشه‌ها و فایل‌های بزرگ (agent 2.51)
            NOW.touch_view()
            return self._json(200, NOW.files_map.get())
        if path == "/favicon.ico":
            return self._send(204, b"", "text/plain")
        return self._json(404, {"error": "not found"})

    def do_POST(self):  # noqa: N802
        """POST /api/act: کنترل؛ Host، Origin، نوعِ محتوا و توکنِ CSRF سنجیده می‌شوند.

        بدنه: {action, args}؛ خروجی: {ok, text}.
        """
        port = self.server.server_address[1]
        if not allowed_host(self.headers.get("Host"), port) or not allowed_origin(self.headers.get("Origin"), port):
            return self._json(403, {"ok": False, "text": "درخواست از این صفحه نیست."})
        if self.path.split("?", 1)[0] != "/api/act":
            return self._json(404, {"ok": False})
        if not secrets.compare_digest(self.headers.get("X-NM-CSRF") or "", NOW.csrf):
            return self._json(403, {"ok": False, "text": "صفحه کهنه است؛ یک بار تازه‌سازی کنید."})
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self._json(415, {"ok": False})
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 8192)
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return self._json(400, {"ok": False, "text": "درخواستِ نامعتبر"})
        NOW.touch_view()
        user = (NOW.st.get("node") or {}).get("console_user") or os.environ.get("USERNAME") or os.environ.get("USER") or "?"
        ok, text = NOW.perform(str(body.get("action") or ""), body.get("args") or {}, "%s (روی همین کامپیوتر)" % NI.mask(user, 60))
        return self._json(200, {"ok": ok, "text": text})


def collector_loop():
    """رشتهٔ جمع‌آوری: فقط وقتی صفحه باز است هر ۴ ثانیه؛ وگرنه هر ثانیه فقط یک مقایسهٔ ساعت (هزینهٔ صفر)."""
    while True:
        try:
            if NOW.viewing():
                NOW.collect()
                time.sleep(COLLECT_EVERY_S)
                continue
        except Exception:  # noqa: BLE001
            time.sleep(COLLECT_EVERY_S)
            continue
        time.sleep(1.0)


def panel_loop(site, sleep=time.sleep):
    """رشتهٔ همگام‌سازی با کارتِ «الان» ِ پنل: هر ۵ ثانیه می‌پرسد «وقتش شده؟» (فاصلهٔ واقعی ۱۵ یا ۶۰ ثانیه، Now.sync).

    ورودی: site، sleep؛ هرگز خطا بیرون نمی‌دهد.
    """
    while True:
        try:
            NOW.sync(site)
        except Exception:  # noqa: BLE001
            pass
        sleep(5.0)


def serve(port=None, host="127.0.0.1"):
    """سرورِ HTTP را فقط روی 127.0.0.1 بالا می‌آورد (رشتهٔ پس‌زمینه).

    ورودی: port، host (همیشه 127.0.0.1 — پارامتر فقط برای آزمونِ «جای دیگر پذیرفته نمی‌شود»)؛ خروجی: ThreadingHTTPServer.
    خطا: ValueError اگر host حلقهٔ محلی نباشد.
    """
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("the now page listens on 127.0.0.1 only")
    srv = ThreadingHTTPServer(("127.0.0.1", PORT if port is None else port), Handler)   # 0 = هر پورتِ آزاد (آزمون‌ها)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True, name="now-page-http").start()
    return srv


def register(agent, site=None):
    """عامل این را پس از آماده شدنِ MANAGER صدا می‌زند: کنترل‌ها، جمع‌آوری و سرورِ محلی (اگر خاموش نشده).

    ورودی: agent (ماژولِ agent)، site (agent.Site برای صفِ سایت)؛ خروجی: Now یا None.
    اثر جانبی: رشته‌ها، سرورِ 127.0.0.1، میان‌بر (یک بار در هر نسخه).
    """
    global A, NOW
    A = agent
    agent.SITE_FOR_NOW = site
    ctl = Control(agent.DATA)
    ctl.on_pause = _hold_instai                  # مکث و ادامهٔ کلِ سرور کارگرِ InstAI را هم شامل می‌شود
    NOW = Now(agent, ctl)
    if ctl.downloads_held():
        dm = getattr(agent, "DOWNLOADS", None)
        if dm is not None and hasattr(dm, "hold"):
            dm.hold("paused on the now page (kept over a restart)")
    if site is not None:
        threading.Thread(target=panel_loop, args=(site,), daemon=True, name="now-panel-sync").start()
    if not ENABLED:
        return NOW
    threading.Thread(target=collector_loop, daemon=True, name="now-page-collect").start()
    try:
        serve()
        agent.log("«الان چه کاری انجام می‌شود»: http://127.0.0.1:%d/ (فقط روی همین کامپیوتر)" % PORT)
    except OSError as e:
        agent.warn("the now page could not listen on 127.0.0.1:%d (%s) - another copy (the old NodeNow task?) holds the port" % (PORT, e))
    try:
        import autostart
        if hasattr(autostart, "ensure_now_shortcut"):
            autostart.ensure_now_shortcut(agent.DATA, PORT, getattr(agent, "VERSION", ""))
        if hasattr(autostart, "ensure_now_open"):
            autostart.ensure_now_open(agent.DATA, PORT, HERE)
    except Exception as e:  # noqa: BLE001
        agent.warn("now page shortcut: %s" % e)
    return NOW
