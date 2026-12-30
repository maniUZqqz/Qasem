#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""یک دانلودکننده برای هر مدلی که این نود می‌تواند اجرا کند.

UpMarket processing node - ONE downloader for every model this node can run.

Reads every manifest in downloads\\*.json (voice.json, video.json, ...) and fetches what is missing:
model files (resumable, size + sha256 verified), Hugging Face snapshots, code at a pinned commit, Python
packages into their own virtual environments, and Python itself when a manifest needs a version that is not
installed. Re-runnable: whatever is already complete is skipped; partial downloads continue where they stopped.
Nothing you put on this computer is ever deleted (a file that fails verification is renamed, not removed).

    Download-Models.bat                    everything (asks once before starting)
    Download-Models.bat --list             what would be downloaded, with sizes and what is already here
    Download-Models.bat --check            test every link (no download) and print reachability + total size
    Download-Models.bat --only voice       one group (or package / item id); comma separated, repeatable
    Download-Models.bat --skip acestep     leave out a package or item id
    Download-Models.bat --all              also the optional packages (4-step video LoRA, fast video model)
    Download-Models.bat --status           what is installed / missing per package, as JSON (no network)

Nothing is downloaded twice: a model ComfyUI can already load (its models\\ folder, the folders in
extra_model_paths.yaml, ComfyUI Desktop's own folder) counts as installed; a file two items share is fetched once
and linked; all virtual environments share one pip cache (pip-cache\\). The agent (agent.py) runs this in the
background and shows the progress in the panel (--status-file); only one run at a time (logs\\download.lock).
    Download-Models.bat --hf-mirror https://hf-mirror.com     Hugging Face mirror (also: HF_ENDPOINT)
    Download-Models.bat --pip-mirror https://mirror-pypi.runflare.com/simple   extra pip index to try
    Download-Models.bat --yes              do not ask before starting

1.2: everything is written into the node's DATA folder (nm_data.py: %USERPROFILE%\\NMarketing-data unless chosen
otherwise), not into this code folder, so a new copy of the code downloads nothing again; the downloads of older
copies are moved there first. Python packages are installed in two steps that never mix their sources: the CUDA
build of torch / torchaudio / torchvision from a PyTorch source only (--no-deps), then everything else from ONE PyPI
mirror only (no PyTorch extra index: that one lists numpy etc. with links to files.pythonhosted.org, which some
networks cannot resolve). Every source is checked first (name resolves, the package is listed, one of its files
answers); sources that fail are skipped, and a failed item is tried again on the next start.

1.3: a download no longer gives up after a minute: every round tries each source once, then waits 3, 6, 12, 24, 48, 60 s
and goes on until 30 minutes pass without one new byte (NM_STALL_S=seconds changes that); it always resumes (HTTP Range)
and checks size + sha256 at the end.

1.4 (model catalog): the manifests may describe a package with `package_info` (Persian title, display group, licence class, VRAM
fit, features, `needs`, `auto`); `--only <package>` also fetches what the package `needs` (e.g. every FLUX model needs flux-common);
an item may list `aliases` (other file names of the same model: a ComfyUI that already has "FLUX.1 [dev] FP8.safetensors" counts
as having flux-dev; for a git item: other folder names under custom_nodes); packages whose licence class is not "open" are
optional and are never taken by --all; `--catalog` prints the whole catalog as JSON and `--status` reports the free disk.

Python 3.8+ standard library only. Console text is English on purpose (the Windows console garbles Persian).
Log: logs\\download-models.log in the data folder
"""
import argparse
import fnmatch
import glob
import hashlib
import html
import http.client
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

VERSION = "1.4"
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import nm_data  # noqa: E402

#: the data folder (models, venvs, python312, pip-cache ...); NM_HOME still overrides it as before
NM_HOME = os.environ.get("NM_HOME") or nm_data.data_root(HERE)
MANIFEST_DIR = os.path.join(HERE, "downloads")           # the manifests ship with the code
LOGS = os.path.join(NM_HOME, "logs")
LOG_PATH = os.path.join(LOGS, "download-models.log")
STATE_PATH = os.path.join(LOGS, "download-state.json")
LOCAL_CFG = os.path.join(NM_HOME, "downloads-local.json")
CACHE_DIR = os.path.join(NM_HOME, "downloads-cache")
HF_DEFAULT = "https://huggingface.co"
HF_FALLBACK = "https://hf-mirror.com"
CODELOAD = "https://codeload.github.com"
UA = "UpMarket-node-downloader/%s (+python %s)" % (VERSION, sys.version.split()[0])
IS_WIN = sys.platform.startswith("win")
KIND_ORDER = {"python": 0, "git": 1, "file": 2, "hf_snapshot": 2, "pip": 3}
SAFETY_MARGIN = 2 * 1024 ** 3


# ───────────────────────────────────────────── output

class Log:
    """لاگِ فایلیِ دانلود.

    متدها: open, write.
    """
    fh = None

    @classmethod
    def open(cls):
        """بازکردن (متدِ «open»)

        اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
        """
        try:
            os.makedirs(LOGS, exist_ok=True)
            cls.fh = open(LOG_PATH, "a", encoding="utf-8", errors="replace")
            cls.fh.write("\n===== %s download_models %s =====\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), VERSION))
        except OSError:
            cls.fh = None

    @classmethod
    def write(cls, line):
        """نوشتن (متدِ «write»)

        ورودی: line.
        """
        if cls.fh:
            try:
                cls.fh.write("%s  %s\n" % (time.strftime("%H:%M:%S"), line))
                cls.fh.flush()
            except OSError:
                pass


def say(msg=""):
    """یک پیام را (در صورتِ امکان) چاپ می‌کند؛ خطای چاپ نادیده گرفته می‌شود.

    ورودی: msg=''.
    """
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        print(msg.encode("ascii", "replace").decode("ascii"), flush=True)
    Log.write(msg)


def human(n):
    """اندازهٔ بایت را به متنِ خوانا (KB/MB/GB) برمی‌گرداند؛ None ⇒ «?».

    ورودی: n؛ خروجی: مقدار | str.
    """
    if n is None:
        return "?"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return ("%.0f %s" if unit in ("B", "KB") else "%.2f %s") % (n, unit)
        n /= 1024.0
    return "%.2f TB" % n


class Progress:
    """نمایشِ پیشرفتِ دانلود.

    متدها: add, show.
    """
    def __init__(self, label, total, start=0):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: label, total, start=0.
        """
        self.label, self.total, self.done = label, total, start
        self.t0, self.last, self.base = time.time(), 0.0, start
        STATUS.resume(start)
        self.tty = sys.stdout.isatty()

    def add(self, n):
        """افزودن (متدِ «add»)

        ورودی: n.
        فراخوانی می‌کند: self.show.
        """
        self.done += n
        STATUS.progress(self.done, self.total)
        now = time.time()
        if now - self.last >= (0.5 if self.tty else 15):
            self.last = now
            self.show()

    def show(self, end=False):
        """نمایش (متدِ «show»)

        ورودی: end=False.
        فراخوانی می‌کند: human.
        """
        speed = (self.done - self.base) / max(0.001, time.time() - self.t0)
        if self.total:
            pct = 100.0 * self.done / self.total
            eta = (self.total - self.done) / speed if speed > 0 else 0
            text = "  %5.1f%%  %s / %s  %s/s  ETA %dm%02ds" % (pct, human(self.done), human(self.total), human(speed),
                                                                eta // 60, eta % 60)
        else:
            text = "  %s  %s/s" % (human(self.done), human(speed))
        if self.tty:
            sys.stdout.write("\r" + text.ljust(78) + ("\n" if end else ""))
            sys.stdout.flush()
        else:
            print(text, flush=True)


# ───────────────────────────────────────────── live status (for the agent and the panel)

class Status:
    """--status-file: what this run is doing, rewritten every few seconds (the agent sends it to the panel)."""

    def __init__(self):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.path = None
        self.data = {}
        self.last = 0.0
        self.base = 0
        self.first = None

    def start(self, path, packages, items_total, bytes_total):
        """شروع (متدِ «start»)

        ورودی: path, packages, items_total, bytes_total.
        فراخوانی می‌کند: self.write.
        """
        self.path = path
        self.data = {"state": "running", "pid": os.getpid(), "started": time.time(), "packages": packages,
                     "items_total": items_total, "items_done": 0, "bytes_total": bytes_total, "bytes_done": 0,
                     "current": None, "failed": [], "message": ""}
        self.write(force=True)

    def item(self, item, total):
        """آیتمِ در حالِ دانلود (و اندازهٔ کل) را در فایلِ وضعیت ثبت می‌کند.

        ورودی: item, total.
        فراخوانی می‌کند: self.write.
        """
        if not self.path:
            return
        self.data["current"] = {"id": item["id"], "package": item.get("package") or "", "kind": item["kind"],
                                "title": item.get("title") or "", "done": 0, "total": total}
        self.base = self.data["bytes_done"]
        self.first = None                                   # تا اولین Progress این آیتم، نامعلوم
        self.write(force=True)

    def resume(self, start):
        """بایت‌هایی که از دفعهٔ قبل روی دیسک بود (`start`)؛ «کلِ» این بار آن‌ها را ندارد، پس «انجام‌شده» هم نباید داشته باشد.

        فقط اولین بارِ هر آیتم حساب است: قطع و وصلِ وسطِ همین دانلود «از قبل» نیست.
        """
        if self.first is None:
            self.first = start

    def progress(self, done, total):
        """پیشرفتِ آیتمِ جاری (انجام‌شده از کل) را در فایلِ وضعیت به‌روز می‌کند.

        ورودی: done, total.
        فراخوانی می‌کند: self.write.
        """
        if not self.path or not self.data.get("current"):
            return
        cur = self.data["current"]
        cur["done"], cur["total"] = done, total
        # از نو شمردن (نه جمعِ تکه‌ها): قطع و وصلِ دانلود همان بایت‌ها را دوباره نمی‌شمارد
        self.data["bytes_done"] = self.base + max(0, done - (self.first or 0))
        self.write()

    def item_done(self, item, status, reason=""):
        """پایانِ یک آیتم را با وضع و دلیل در فایلِ وضعیت ثبت می‌کند.

        ورودی: item, status, reason=''.
        فراخوانی می‌کند: self.write.
        """
        if not self.path:
            return
        self.data["items_done"] += 1
        if status == "FAILED":
            self.data["failed"].append({"id": item["id"], "package": item.get("package") or "", "reason": reason[:300]})
        self.data["current"] = None
        self.write(force=True)

    def finish(self, state, message=""):
        """پایان (متدِ «finish»)

        ورودی: state, message=''.
        فراخوانی می‌کند: self.write.
        """
        if not self.path:
            return
        self.data.update(state=state, message=message, current=None, finished=time.time())
        self.write(force=True)

    def write(self, force=False):
        """نوشتن (متدِ «write»)

        ورودی: force=False.
        اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
        """
        if not self.path or (not force and time.time() - self.last < 2):
            return
        self.last = time.time()
        self.data["updated"] = self.last
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh)
            os.replace(tmp, self.path)
        except OSError:
            pass


STATUS = Status()


def pid_alive(pid):
    """بررسیِ زنده‌بودنِ یک پردازه با شناسه.

    ورودی: pid؛ خروجی: bool | bool(…) | bool.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    """
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if IS_WIN:
        import ctypes

        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
        k32.CloseHandle(handle)
        return bool(ok) and code.value == 259
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def lock_path():
    """قفل‌کردنِ «path»

    خروجی: os.path.join(…).
    فراخوانی‌شده از: همین فایل: take_lock, drop_lock, main؛ آزمون‌ها.
    """
    return os.path.join(LOGS, "download.lock")


def take_lock():
    """One download at a time (the agent's background run and a double-clicked Download-Models.bat)."""
    path = lock_path()
    try:
        other = json.load(open(path, encoding="utf-8")).get("pid")
    except (OSError, ValueError):
        other = None
    if other and int(other) != os.getpid() and pid_alive(other):
        return other
    os.makedirs(LOGS, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"pid": os.getpid(), "since": time.time()}, fh)
    return None


def drop_lock():
    """حذفِ «lock»

    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: lock_path.
    فراخوانی‌شده از: همین فایل: main.
    """
    try:
        if json.load(open(lock_path(), encoding="utf-8")).get("pid") == os.getpid():
            os.remove(lock_path())
    except (OSError, ValueError):
        pass


def link_or_copy(src, dest):
    """The same file for a second item: a hard link (no extra disk) or, across drives, a copy."""
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    tmp = dest + ".part"
    if os.path.exists(tmp):
        os.remove(tmp)
    try:
        os.link(src, tmp)
    except OSError:
        shutil.copyfile(src, tmp)
    os.replace(tmp, dest)


# ───────────────────────────────────────────── state (what was verified already)

class State:
    """وضعیتِ ذخیره‌شدهٔ قلم‌های بررسی‌شده (verified).

    متدها: verified, mark, save.
    """
    def __init__(self, path=None):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: path=None.
        """
        self.path = path or STATE_PATH
        try:
            self.data = json.load(open(self.path, encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def verified(self, dest, size, sha):
        """آیا فایلِ dest با این اندازه و هش قبلاً تأیید شده است؟

        ورودی: dest, size, sha؛ خروجی: bool(…) | bool | bool.
        """
        rec = self.data.get(os.path.normcase(os.path.abspath(dest)))
        try:
            st = os.stat(dest)
        except OSError:
            return False
        return bool(rec) and rec.get("size") == st.st_size == size and rec.get("mtime") == int(st.st_mtime) \
            and (not sha or rec.get("sha256") == sha)

    def mark(self, dest, sha):
        """علامت‌گذاری (متدِ «mark»)

        ورودی: dest, sha.
        اثر جانبی: نوشتن در دیتابیس.
        فراخوانی می‌کند: self.save.
        """
        st = os.stat(dest)
        self.data[os.path.normcase(os.path.abspath(dest))] = {"size": st.st_size, "mtime": int(st.st_mtime),
                                                               "sha256": sha or ""}
        self.save()

    def save(self):
        """ذخیره (متدِ «save»)

        اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
        """
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            json.dump(self.data, open(tmp, "w", encoding="utf-8"), indent=0)
            os.replace(tmp, self.path)
        except OSError:
            pass


# ───────────────────────────────────────────── errors

class Fail(Exception):
    """An item could not be completed. `hint` says what the owner can do about it."""

    def __init__(self, reason, hint=""):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: reason, hint=''.
        """
        super().__init__(reason)
        self.reason, self.hint = reason, hint


class Unresolved(Fail):
    """خطای پوشهٔ/منبعِ حل‌نشده."""
    pass


# ───────────────────────────────────────────── local configuration + placeholders

def load_local():
    """بارگذاریِ «local»

    خروجی: dict | json.load(…).
    """
    try:
        return json.load(open(LOCAL_CFG, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_local(data):
    """ذخیرهٔ «local»

    ورودی: data.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: say.
    """
    try:
        json.dump(data, open(LOCAL_CFG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except OSError as e:
        say("WARNING: could not save %s: %s" % (LOCAL_CFG, e))


def python_version_of(exe, timeout=30):
    """نسخهٔ پایتونِ exe را می‌خواند؛ خطا ⇒ None.

    ورودی: exe, timeout=30؛ خروجی: tuple(2).
    اثر جانبی: اجرای فرایندِ خارجی.
    فراخوانی‌شده از: همین فایل: find_python, resolve_python.
    """
    try:
        out = subprocess.run([exe, "-c", "import sys;print('%d.%d' % sys.version_info[:2]);print(sys.executable)"],
                             capture_output=True, text=True, timeout=timeout)
        lines = out.stdout.strip().splitlines()
        if out.returncode == 0 and len(lines) >= 2:
            return lines[0].strip(), lines[1].strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None, None


def wanted_versions(spec):
    """'3.12' / '3.10-3.12' / ['3.11', '3.12'] -> ['3.12', ...] best first."""
    if not spec:
        spec = "3.10-3.12"
    if isinstance(spec, (list, tuple)):
        vs = [str(v) for v in spec]
    elif "-" in str(spec):
        lo, hi = str(spec).split("-", 1)
        lo_minor, hi_minor = int(lo.split(".")[1]), int(hi.split(".")[1])
        vs = ["3.%d" % m for m in range(lo_minor, hi_minor + 1)]
    else:
        vs = [str(spec)]
    return sorted(set(vs), key=lambda v: -int(v.split(".")[1]))


def find_python(spec):
    """A real (non Store-stub) Python of one of the wanted versions -> path or None."""
    versions = wanted_versions(spec)
    cands = []
    for v in versions:
        tag = v.replace(".", "")
        cands.append(os.path.join(NM_HOME, "python%s" % tag, "python.exe" if IS_WIN else "bin/python3"))
        if IS_WIN:
            local = os.environ.get("LOCALAPPDATA", "")
            cands += [os.path.join(local, "Programs", "Python", "Python%s" % tag, "python.exe"),
                      os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Python%s" % tag, "python.exe"),
                      r"C:\Python%s\python.exe" % tag]
        else:
            cands += ["/usr/bin/python%s" % v, "/usr/local/bin/python%s" % v]
    if IS_WIN and shutil.which("py"):
        for v in versions:
            try:
                out = subprocess.run(["py", "-%s" % v, "-c", "import sys;print(sys.executable)"], capture_output=True,
                                     text=True, timeout=30)
                if out.returncode == 0 and out.stdout.strip():
                    cands.append(out.stdout.strip().splitlines()[-1])
            except (OSError, subprocess.SubprocessError):
                pass
    for name in ["python%s" % v for v in versions] + ["python3", "python"]:
        p = shutil.which(name)
        if p:
            cands.append(p)
    seen = set()
    for c in cands:
        if not c or c in seen or not os.path.isfile(c) or "WindowsApps" in c:
            continue
        seen.add(c)
        ver, exe = python_version_of(c)
        if ver in versions:
            return exe or c
    return None


class Context:
    """Expands {NM_HOME} {MODELS} {HF} {SITE} {COMFYUI} {COMFYUI_PYTHON} {VENV:name} - lazily, so a voice-only run
    never asks where ComfyUI is."""

    def __init__(self, hf=None, interactive=True, check=False):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: hf=None, interactive=True, check=False.
        فراخوانی می‌کند: load_local.
        """
        self.hf = (hf or os.environ.get("HF_ENDPOINT") or HF_DEFAULT).rstrip("/")
        self.interactive = interactive and sys.stdin is not None and sys.stdin.isatty()
        self.check = check
        self.local = load_local()
        self._comfy = None
        self._comfy_index = None
        #: sha256 -> a complete, verified file this run already has (so a second item links it)
        self.known = {}

    # ---- simple ones
    def site(self):
        """نشانیِ سایتِ NM را از node.json یا تنظیمات برمی‌گرداند.

        خروجی: v | v.rstrip(…).
        خطا: Unresolved.
        """
        for path in (os.path.join(NM_HOME, "node.json"), os.path.join(NM_HOME, "site.json"), os.path.join(HERE, "site.json")):
            try:
                v = json.load(open(path, encoding="utf-8")).get("site")
                if v:
                    return v.rstrip("/")
            except (OSError, ValueError):
                pass
        v = os.environ.get("NM_SITE", "").rstrip("/")
        if v:
            return v
        raise Unresolved("{SITE}: no site URL in node.json / site.json", "run START.bat once so the node knows its site")

    def hf_endpoints(self):
        """نشانیِ آینه‌های HuggingFace را به ترتیبِ تلاش برمی‌گرداند.

        خروجی: out.
        """
        out = [self.hf]
        if self.hf.rstrip("/") != HF_FALLBACK:
            out.append(HF_FALLBACK)
        if self.hf.rstrip("/") != HF_DEFAULT and HF_DEFAULT not in out:
            out.insert(1, HF_DEFAULT)
        return out

    # ---- ComfyUI
    def _ask(self, question, key, validate):
        """پرسیدن (متدِ «ask»)

        ورودی: question, key, validate؛ خروجی: None | ans.
        فراخوانی می‌کند: say, save_local.
        فراخوانی‌شده از: متدهای همین کلاس: comfyui, comfyui_python.
        """
        if not self.interactive or self.check:
            return None
        for _ in range(3):
            try:
                ans = input(question).strip().strip('"')
            except EOFError:
                return None
            if not ans:
                return None
            if validate(ans):
                self.local[key] = ans
                save_local(self.local)
                return ans
            say("  not valid: %s" % ans)
        return None

    @staticmethod
    def _is_comfy(root):
        """بررسیِ اینکه «comfy» (خروجی True/False)

        ورودی: root؛ خروجی: bool(…) | os.path.isdir(…).
        فراخوانی‌شده از: متدهای همین کلاس: comfyui.
        """
        return bool(root) and os.path.isdir(os.path.join(root, "custom_nodes"))

    def comfyui(self):
        """مسیرِ پوشهٔ ComfyUI را می‌یابد یا از کاربر می‌پرسد؛ نیافتن ⇒ Unresolved.

        خروجی: self._comfy.
        خطا: Unresolved.
        فراخوانی می‌کند: self._ask, self._is_comfy.
        """
        if self._comfy:
            return self._comfy
        cands = [os.environ.get("NM_COMFY_DIR", ""), self.local.get("comfyui", "")]
        bat = os.environ.get("NM_COMFY_BAT", "")
        if not bat:
            try:
                bat = (json.load(open(os.path.join(NM_HOME, "services.json"), encoding="utf-8")).get("comfyui") or {}).get("start") or ""
            except (OSError, ValueError):
                bat = ""
        bat = bat.strip()
        if bat.startswith('"'):
            bat = bat[1:].split('"', 1)[0]
        if bat and "${" not in bat:
            base = os.path.dirname(bat)
            if bat.lower().endswith("comfyui.exe"):
                try:
                    cfgp = os.path.join(os.environ.get("APPDATA", ""), "ComfyUI", "config.json")
                    cands.append(json.load(open(cfgp, encoding="utf-8")).get("basePath", ""))
                except (OSError, ValueError):
                    pass
            cands += [os.path.join(base, "ComfyUI"), base]
        for c in cands:
            c = (c or "").strip().strip('"')
            if self._is_comfy(c):
                self._comfy = os.path.abspath(c)
                return self._comfy
        got = self._ask("ComfyUI folder (the one that contains 'custom_nodes'): ", "comfyui", self._is_comfy)
        if got:
            self._comfy = os.path.abspath(got)
            return self._comfy
        raise Unresolved("{COMFYUI}: ComfyUI folder not found",
                         "set NM_COMFY_DIR to your ComfyUI folder (the one with custom_nodes) or run this once in a console window")

    def comfy_model_roots(self):
        """Every folder ComfyUI loads models from: its models\\, the folders in extra_model_paths.yaml (portable /
        manual install) and in ComfyUI Desktop's extra_models_config.yaml, and Desktop's own basePath\\models."""
        roots, yamls = [], []
        try:
            comfy = self.comfyui()
        except Unresolved:
            comfy = None
        if comfy:
            roots.append(os.path.join(comfy, "models"))
            yamls.append(os.path.join(comfy, "extra_model_paths.yaml"))
        appdata = os.environ.get("APPDATA", "")
        if appdata:
            yamls.append(os.path.join(appdata, "ComfyUI", "extra_models_config.yaml"))
            try:
                base = json.load(open(os.path.join(appdata, "ComfyUI", "config.json"), encoding="utf-8")).get("basePath")
            except (OSError, ValueError):
                base = None
            if base:
                roots.append(os.path.join(base, "models"))
        for y in yamls:
            roots += parse_extra_model_paths(y)
        seen, out = set(), []
        for r in roots:
            key = os.path.normcase(os.path.abspath(r))
            if key not in seen and os.path.isdir(r):
                seen.add(key)
                out.append(r)
        return out

    def comfy_has(self, item):
        """A model file ComfyUI already has under ANY models\\ subfolder (unet or diffusion_models, a subfolder of
        its own, another name of the same folder) counts as installed: ComfyUI finds it by its file name, so it is
        never downloaded a second time. Returns that path or None."""
        dest = item.get("dest") or ""
        if item.get("kind") != "file" or not dest.startswith("{COMFYUI}") or "models" not in dest.replace("/", "\\").split("\\"):
            return None
        if self._comfy_index is None:
            self._comfy_index = {}
            for root in self.comfy_model_roots():
                for d, _dirs, files in os.walk(root, followlinks=True):
                    for f in files:
                        p = os.path.join(d, f)
                        try:
                            if os.path.getsize(p) > 0:
                                self._comfy_index.setdefault(f.lower(), p)
                        except OSError:
                            pass
        names = [dest.replace("/", "\\").rsplit("\\", 1)[-1].lower()] + [str(a).lower() for a in item.get("aliases") or []]
        for name in names:
            found = self._comfy_index.get(name)
            if found:
                return found
        return None

    def comfyui_python(self):
        """پایتونِ ComfyUI را (از تنظیماتِ محلی یا پیش‌فرض) برمی‌گرداند.

        خروجی: got | c | مقدار.
        خطا: Unresolved.
        فراخوانی می‌کند: self.comfyui, self._ask.
        """
        if self.local.get("comfyui_python") and os.path.isfile(self.local["comfyui_python"]):
            return self.local["comfyui_python"]
        root = self.comfyui()
        sub = ("Scripts", "python.exe") if IS_WIN else ("bin", "python")
        cands = [os.path.join(os.path.dirname(root), "python_embeded", "python.exe"),
                 os.path.join(root, "python_embeded", "python.exe"),
                 os.path.join(root, "venv", *sub), os.path.join(root, ".venv", *sub)]
        for c in cands:
            if os.path.isfile(c):
                return c
        got = self._ask("ComfyUI's python.exe (python_embeded\\python.exe or its venv): ", "comfyui_python", os.path.isfile)
        if got:
            return got
        raise Unresolved("{COMFYUI_PYTHON}: ComfyUI's own python was not found",
                         "put its path in %s as \"comfyui_python\"" % os.path.basename(LOCAL_CFG))

    # ---- expansion
    def venv_dir(self, name):
        """پوشهٔ محیطِ مجازیِ name را برمی‌گرداند.

        ورودی: name؛ خروجی: os.path.join(…).
        """
        return os.path.join(NM_HOME, "venvs", name)

    def expand(self, value):
        """متغیرهای ${…} رشته را گسترش می‌دهد؛ غیرِ رشته همان‌طور می‌ماند.

        ورودی: value؛ خروجی: out | value.
        فراخوانی می‌کند: self.site, self.comfyui_python, self.comfyui, self.venv_dir.
        """
        if not isinstance(value, str):
            return value
        out = value.replace("{NM_HOME}", NM_HOME).replace("{MODELS}", os.path.join(NM_HOME, "models"))
        if "{HF}" in out:
            out = out.replace("{HF}", self.hf)
        if "{SITE}" in out:
            out = out.replace("{SITE}", self.site())
        if "{COMFYUI_PYTHON}" in out:
            out = out.replace("{COMFYUI_PYTHON}", self.comfyui_python())
        if "{COMFYUI}" in out:
            out = out.replace("{COMFYUI}", self.comfyui())
        out = re.sub(r"\{VENV:([A-Za-z0-9_.-]+)\}", lambda m: self.venv_dir(m.group(1)), out)
        if not IS_WIN:
            out = out.replace("\\", "/")
        return out

    def url_variants(self, url):
        """A {HF} URL is tried on the configured endpoint first, then on the mirror (and the main site)."""
        if url.startswith("{HF}"):
            rest = url[len("{HF}"):]
            return [ep + rest for ep in self.hf_endpoints()]
        return [self.expand(url)]


# ───────────────────────────────────────────── HTTP

def parse_extra_model_paths(path):
    """The model folders listed in a ComfyUI extra_model_paths.yaml (no YAML library on the node):
    sections with base_path + "kind: folder" lines and multi-line "kind: |" lists. Relative paths are relative to
    base_path (or to the yaml's folder)."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return []
    sections, cur, block = [], None, None
    for raw in lines:
        line = raw.split(" #", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        text = line.strip()
        if indent == 0:
            cur, block = {"base": None, "paths": []}, None
            sections.append(cur)
            continue
        if cur is None:
            continue
        if block is not None and indent > block:
            cur["paths"].append(text.strip("'\""))
            continue
        block = None
        key, sep, val = text.partition(":")
        if not sep:
            continue
        key, val = key.strip(), val.strip().strip("'\"")
        if key == "base_path":
            cur["base"] = val
        elif key in ("is_default", "download_model_base"):
            continue
        elif val in ("|", ">", "|-", ">-", "|+"):
            block = indent
        elif val:
            cur["paths"].append(val)
    here = os.path.dirname(os.path.abspath(path))
    out = []
    for sec in sections:
        base = os.path.expandvars(os.path.expanduser(sec["base"])) if sec["base"] else None
        if base and not os.path.isabs(base):
            base = os.path.join(here, base)
        for p in sec["paths"]:
            p = os.path.expandvars(os.path.expanduser(p))
            out.append(os.path.normpath(p if os.path.isabs(p) else os.path.join(base or here, p)))
    return out


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Python < 3.11 does not follow HTTP 308 (hf-mirror.com answers with it); treat it like 307."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """درخواستِ «redirect»

        ورودی: req, fp, code, msg, headers, newurl؛ خروجی: super().redirect_request(…).
        """
        return super().redirect_request(req, fp, 307 if code == 308 else code, msg, headers, newurl)

    def http_error_308(self, req, fp, code, msg, headers):
        """ریدایرکتِ ۳۰۸ را مثلِ ۳۰۲ دنبال می‌کند (urllib آن را نمی‌شناسد).

        ورودی: req, fp, code, msg, headers؛ خروجی: self.http_error_302(…).
        """
        return self.http_error_302(req, fp, code, msg, headers)


_OPENER = urllib.request.build_opener(_Redirects)


def request(url, method="GET", headers=None, timeout=60):
    """درخواست (متدِ «request»)

    ورودی: url, method='GET', headers=None, timeout=60؛ خروجی: _OPENER.open(…).
    اثر جانبی: درخواستِ شبکه (HTTP).
    """
    h = {"User-Agent": UA}
    h.update(headers or {})
    return _OPENER.open(urllib.request.Request(url, headers=h, method=method), timeout=timeout)


def probe(url, timeout=30):
    """(ok, total_size_or_None, detail) using a 1-byte Range GET (works where HEAD is refused)."""
    try:
        with request(url, headers={"Range": "bytes=0-0"}, timeout=timeout) as r:
            total = None
            cr = r.headers.get("Content-Range") or ""
            if "/" in cr and cr.rsplit("/", 1)[1].strip().isdigit():
                total = int(cr.rsplit("/", 1)[1])
            elif r.status == 200 and (r.headers.get("Content-Length") or "").isdigit():
                total = int(r.headers["Content-Length"])
            return True, total, "HTTP %s" % r.status
    except urllib.error.HTTPError as e:
        if e.code == 416 and (e.headers.get("Content-Range") or "").strip().endswith("/0"):
            return True, 0, "HTTP 416 (empty file)"
        return False, None, "HTTP %s" % e.code
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        return False, None, str(getattr(e, "reason", e))[:120]


def sha256_file(path, label=""):
    """هشِ SHA-256 فایل را حساب می‌کند (با نمایشِ پیشرفت اگر label باشد).

    ورودی: path, label=''؛ خروجی: h.hexdigest(…).
    فراخوانی می‌کند: say, human.
    """
    h = hashlib.sha256()
    size = os.path.getsize(path)
    prog = Progress(label, size) if size > 512 * 1024 ** 2 else None
    if prog:
        say("  verifying sha256 of %s (%s) ..." % (os.path.basename(path), human(size)))
    with open(path, "rb") as fh:
        while True:
            b = fh.read(4 << 20)
            if not b:
                break
            h.update(b)
            if prog:
                prog.add(len(b))
    if prog:
        prog.show(end=True)
    return h.hexdigest()


def _set_aside(path, why):
    """Never delete: a file that is not what the manifest says is renamed next to itself."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = "%s.%s-%s" % (path, why, stamp)
    os.replace(path, target)
    say("  kept the old file as %s" % os.path.basename(target))
    return target


class _WrongFile(Exception):
    """استثناءِ «_WrongFile»"""
    pass


STALL_S = int(os.environ.get("NM_STALL_S") or 1800)      # seconds without a new byte before a download is given up
BACKOFF_S = (3, 6, 12, 24, 48, 60)


def fetch(urls, dest, size=None, sha256=None, label="", state=None, attempts=None, stall=None):
    """Download to dest via dest.part, resuming with HTTP Range; tries every URL in turn, again and again with growing
    waits until `stall` seconds pass without a single new byte (`attempts` is kept for old callers). Raises Fail."""
    sha256 = (sha256 or "").lower() or None
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    if os.path.isfile(dest):
        have = os.path.getsize(dest)
        if size is None or have == size:
            if not sha256 or (state and state.verified(dest, size, sha256)):
                return "skipped"
            if sha256_file(dest, label) == sha256:
                if state:
                    state.mark(dest, sha256)
                return "skipped"
            say("  %s is complete in size but its sha256 does not match" % os.path.basename(dest))
            _set_aside(dest, "bad")
        elif have < size and not os.path.exists(dest + ".part"):
            os.replace(dest, dest + ".part")          # an interrupted copy: continue it (sha256 decides at the end)
        else:
            _set_aside(dest, "old")
    part = dest + ".part"
    if size is None and os.path.exists(part):
        os.remove(part)                               # our own partial of a file of unknown size: start over
    complete = size == 0
    if complete:
        open(part, "wb").close()
    errors = []
    dead = set()                                      # URLs that cannot work (401/403/404/410, another file there)

    def attempt_once(url):
        """One connection to one URL: "done" (the file is complete), "dead" (this URL will not work), "retry"."""
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if size is not None and have > size:
            open(part, "wb").close()
            have = 0
        if size is not None and have == size:
            return "done"
        headers = {"Range": "bytes=%d-" % have} if have else {}
        try:
            with request(url, headers=headers, timeout=60) as r:
                if have and r.status != 206:          # the server ignored Range: start over
                    have = 0
                total = size
                cr = r.headers.get("Content-Range") or ""
                if "/" in cr and cr.rsplit("/", 1)[1].strip().isdigit():
                    total = int(cr.rsplit("/", 1)[1])
                elif r.status == 200 and (r.headers.get("Content-Length") or "").isdigit():
                    total = int(r.headers["Content-Length"])
                if size is not None and total is not None and total != size:
                    raise _WrongFile("%s: serves %s, the manifest says %s" % (_host(url), human(total), human(size)))
                prog = Progress(label, total, have)
                with open(part, "ab" if have else "wb") as fh:
                    while True:
                        b = r.read1(1 << 20) if hasattr(r, "read1") else r.read(1 << 20)      # هرچه رسید همان لحظه روی دیسک (خطِ ضعیف)
                        if not b:
                            break
                        fh.write(b)
                        prog.add(len(b))
                prog.show(end=True)
            done = os.path.getsize(part)
            if size is None or done == size:
                return "done"
            raise OSError("connection closed at %s of %s" % (human(done), human(size)))
        except _WrongFile as e:
            errors.append(str(e))
            return "dead"                             # a different file there
        except urllib.error.HTTPError as e:
            if e.code == 416 and size is not None and have == size:
                return "done"
            if e.code == 416:
                open(part, "wb").close()
            errors.append("%s: HTTP %s" % (_host(url), e.code))
            return "dead" if e.code in (401, 403, 404, 410) else "retry"
        except (urllib.error.URLError, socket.timeout, OSError, http.client.HTTPException) as e:
            errors.append("%s: %s" % (_host(url), str(getattr(e, "reason", e))[:100]))
            return "retry"

    # Every round tries each URL that still may work once (so a blocked primary host does not hold up its mirror), then
    # waits 3, 6, 12, 24, 48, 60 ... s. It gives up only after `stall` seconds in which not one new byte arrived
    # (default 30 minutes: a line that is down for a while must not fail a 20 GB download); what is received is kept.
    stall = STALL_S if stall is None else stall
    fails, waited, last_progress = 0, 0.0, time.time()
    while not complete and len(dead) < len(urls):
        before = os.path.getsize(part) if os.path.exists(part) else 0
        for url in urls:
            if url in dead:
                continue
            res = attempt_once(url)
            if res == "done":
                complete = True
                break
            if res == "dead":
                dead.add(url)
        if complete or len(dead) >= len(urls):
            break
        if (os.path.getsize(part) if os.path.exists(part) else 0) > before:
            fails, waited, last_progress = 0, 0.0, time.time()
        if max(time.time() - last_progress, waited) >= stall:
            break
        wait = min(BACKOFF_S[min(fails, len(BACKOFF_S) - 1)], max(1.0, stall - waited))
        say("  retry in %ds (%s); gives up after %d min without progress" % (wait, errors[-1] if errors else "?",
                                                                            max(1, int(stall // 60))))
        fails += 1
        waited += wait
        time.sleep(wait)
    if not complete:
        have = os.path.getsize(part) if os.path.exists(part) else 0
        raise Fail("download incomplete (%s%s): %s" % (human(have), (" of %s" % human(size)) if size else "",
                                                       "; ".join(errors[-3:]) or "?"),
                   "run Download-Models.bat again (it continues where it stopped); behind a filter try "
                   "--hf-mirror https://hf-mirror.com or a VPN")
    if sha256:
        got = sha256_file(part, label)
        if got != sha256:
            bad = _set_aside(part, "bad")
            raise Fail("sha256 mismatch (got %s..., expected %s...); saved as %s" % (got[:12], sha256[:12],
                                                                                      os.path.basename(bad)),
                       "run again to download it once more")
    os.replace(part, dest)
    if state:
        state.mark(dest, sha256)
    return "downloaded"


def _host(url):
    """میزبانِ نشانی را برمی‌گرداند؛ خطا ⇒ رشتهٔ خالی.

    ورودی: url؛ خروجی: مقدار | urllib.parse.urlparse(url).hos… | مقدار.
    اثر جانبی: درخواستِ شبکه (HTTP).
    """
    try:
        return urllib.parse.urlparse(url).hostname or url[:40]
    except ValueError:
        return url[:40]


# ───────────────────────────────────────────── item handlers

def run_cmd(cmd, label="", env=None, cwd=None):
    """Run a command with its output on the console and in the log; returns the exit code."""
    say("  > %s" % " ".join('"%s"' % c if " " in str(c) else str(c) for c in cmd))
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, cwd=cwd,
                             text=True, encoding="utf-8", errors="replace")
    except OSError as e:
        say("  could not start: %s" % e)
        return 127
    for line in p.stdout:
        line = line.rstrip()
        if line:
            say("    " + line[:300])
    return p.wait()


def same_key(item):
    """کلیدِ «same»

    ورودی: item؛ خروجی: lower(…) | None.
    فراخوانی‌شده از: همین فایل: do_file, main.
    """
    return (item.get("sha256") or "").lower() or None


def do_file(item, ctx, state):
    """یک قلمِ «فایل» را دانلود می‌کند (یا اگر ComfyUI دارد پیوند/کپی می‌کند).

    ورودی: item, ctx, state؛ خروجی: res | str.
    فراخوانی می‌کند: same_key, fetch, say, link_or_copy.
    فراخوانی‌شده از: آزمون‌ها.
    """
    have = ctx.comfy_has(item)
    if have:
        say("  ComfyUI already has it: %s" % have)
        return "skipped"
    dest = ctx.expand(item["dest"])
    key = same_key(item)
    twin = ctx.known.get(key) if key else None
    if twin and os.path.normcase(os.path.abspath(twin)) != os.path.normcase(os.path.abspath(dest)) \
            and os.path.isfile(twin) and os.path.getsize(twin) == item.get("size") \
            and not (os.path.isfile(dest) and os.path.getsize(dest) == item.get("size")):
        link_or_copy(twin, dest)
        state.mark(dest, key)
        say("  same file as %s - linked, not downloaded again" % twin)
        return "linked"
    urls = []
    for u in item.get("urls") or ([item["url"]] if item.get("url") else []):
        urls += ctx.url_variants(u)
    urls = list(dict.fromkeys(urls))
    res = fetch(urls, dest, item.get("size"), item.get("sha256"), item["id"], state)
    if key:
        ctx.known[key] = dest
    return res


def hf_listing(ctx, repo, revision):
    """فهرستِ فایل‌های یک مخزنِ HuggingFace را از آینه‌ها می‌گیرد؛ خطاها جمع می‌شوند.

    ورودی: ctx, repo, revision؛ خروجی: tuple(2).
    خطا: Fail.
    فراخوانی می‌کند: request, _host.
    فراخوانی‌شده از: همین فایل: snapshot_files.
    """
    errs = []
    for ep in ctx.hf_endpoints():
        url = "%s/api/models/%s/revision/%s?blobs=true" % (ep, repo, revision)
        try:
            with request(url, timeout=60) as r:
                data = json.loads(r.read().decode("utf-8"))
            return ep, data
        except (urllib.error.URLError, socket.timeout, OSError, ValueError) as e:
            errs.append("%s: %s" % (_host(url), str(getattr(e, "reason", e))[:80]))
    raise Fail("file list of %s@%s not reachable (%s)" % (repo, revision[:10], "; ".join(errs)),
               "check the internet connection or pass --hf-mirror https://hf-mirror.com")


def snapshot_files(item, ctx, state=None):
    """فهرستِ فایل‌های یک snapshot از HuggingFace را برای دانلود می‌سازد؛ خطا ⇒ Fail.

    ورودی: item, ctx, state=None؛ خروجی: out.
    اثر جانبی: نوشتن در دیتابیس.
    خطا: Fail.
    فراخوانی می‌کند: hf_listing.
    فراخوانی‌شده از: همین فایل: do_snapshot, cmd_check.
    """
    key = "snapshot:%s@%s" % (item["repo"], item["revision"])
    cached = state.data.get(key) if state else None
    if cached:
        data = cached                                  # a pinned revision never changes: no need to ask again
    else:
        _ep, data = hf_listing(ctx, item["repo"], item["revision"])
        if state:
            state.data[key] = {"siblings": data.get("siblings") or []}
            state.save()
    pats = item.get("files") or ["*"]
    out = []
    for s in data.get("siblings") or []:
        path = s["rfilename"]
        if path == ".gitattributes" or not any(fnmatch.fnmatch(path, p) for p in pats):
            continue
        lfs = s.get("lfs") or {}
        out.append({"path": path, "size": int(lfs.get("size") or s.get("size") or 0) if (lfs or s.get("size") is not None) else None,
                    "sha256": lfs.get("sha256")})
    if not out:
        raise Fail("no file of %s matches %s" % (item["repo"], pats), "fix the 'files' patterns in the manifest")
    return out


def do_snapshot(item, ctx, state):
    """انجامِ «snapshot»

    ورودی: item, ctx, state؛ خروجی: str.
    اثر جانبی: درخواستِ شبکه (HTTP).
    فراخوانی می‌کند: snapshot_files, fetch.
    فراخوانی‌شده از: آزمون‌ها.
    """
    dest = ctx.expand(item["dest"])
    results = []
    for f in snapshot_files(item, ctx, state):
        urls = ["%s/%s/resolve/%s/%s" % (ep, item["repo"], item["revision"], urllib.parse.quote(f["path"]))
                for ep in ctx.hf_endpoints()]
        results.append(fetch(urls, os.path.join(dest, *f["path"].split("/")), f["size"], f["sha256"],
                             "%s/%s" % (item["id"], f["path"]), state))
    return "downloaded" if "downloaded" in results else "skipped"


def _github(url):
    """نشانیِ GitHub را به (مالک، مخزن) می‌شکند؛ نامرتبط ⇒ None.

    ورودی: url؛ خروجی: tuple(2).
    فراخوانی‌شده از: همین فایل: do_git, cmd_check.
    """
    m = re.match(r"https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", url or "")
    return (m.group(1), m.group(2)) if m else (None, None)


def git_alias_dir(item, dest):
    """A custom node the owner installed by hand under another folder name (item "aliases"): that counts as installed."""
    parent = os.path.dirname(dest)
    names = {str(a).lower() for a in item.get("aliases") or []}
    if not names or not os.path.isdir(parent):
        return None
    for entry in os.listdir(parent):
        if entry.lower() in names and os.path.isdir(os.path.join(parent, entry)) and os.listdir(os.path.join(parent, entry)):
            return os.path.join(parent, entry)
    return None


def do_git(item, ctx, state):
    """یک قلمِ git (مثل custom node) را کلون/به‌روز می‌کند و نتیجه را برمی‌گرداند؛ شکست ⇒ Fail.

    ورودی: item, ctx, state؛ خروجی: str.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه، اجرای فرایندِ خارجی.
    خطا: Fail.
    فراخوانی می‌کند: git_alias_dir, _github, fetch, say, _set_aside, run_cmd.
    فراخوانی‌شده از: آزمون‌ها.
    """
    dest = ctx.expand(item["dest"])
    ref = item["ref"]
    other = git_alias_dir(item, dest)
    if other and not os.path.isfile(os.path.join(dest, ".nm-ref")):
        say("  already installed as %s" % other)
        return "skipped"
    marker = os.path.join(dest, ".nm-ref")
    if os.path.isfile(marker) and open(marker, encoding="utf-8").read().strip() == ref:
        return "skipped"
    git = shutil.which("git")
    if os.path.isdir(os.path.join(dest, ".git")) and git:
        head = subprocess.run([git, "-C", dest, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if head == ref:
            open(marker, "w", encoding="utf-8").write(ref)
            return "skipped"
        if run_cmd([git, "-C", dest, "fetch", "--depth", "1", "origin", ref]) == 0 and \
                run_cmd([git, "-C", dest, "checkout", "FETCH_HEAD"]) == 0:
            open(marker, "w", encoding="utf-8").write(ref)
            return "downloaded"
        raise Fail("%s is a git checkout that could not be moved to %s (local changes?)" % (dest, ref[:10]),
                   "commit or move your changes in that folder, or delete the folder yourself and run again")
    if os.path.isdir(dest) and os.listdir(dest) and not os.path.isfile(marker):
        raise Fail("%s exists and was not created by this downloader" % dest,
                   "move that folder away (nothing is deleted automatically) and run again")
    if git and not os.path.exists(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        tmp = dest + ".partial-git"
        if os.path.isdir(tmp):
            _set_aside(tmp, "old")
        ok = run_cmd([git, "init", "-q", tmp]) == 0 and run_cmd([git, "-C", tmp, "remote", "add", "origin", item["url"]]) == 0 \
            and run_cmd([git, "-C", tmp, "fetch", "--depth", "1", "origin", ref]) == 0 \
            and run_cmd([git, "-C", tmp, "checkout", "-q", "FETCH_HEAD"]) == 0
        if ok:
            os.replace(tmp, dest)
            open(marker, "w", encoding="utf-8").write(ref)
            return "downloaded"
        say("  git failed; trying the zip of that commit instead")
    owner, repo = _github(item["url"])
    zips = list(item.get("zip_urls") or [])
    if owner:
        zips.insert(0, "%s/%s/%s/zip/%s" % (CODELOAD, owner, repo, ref))
    if not zips:
        raise Fail("git is not installed and there is no zip URL for %s" % item["url"],
                   "install Git for Windows (https://git-scm.com) and run again")
    os.makedirs(CACHE_DIR, exist_ok=True)
    zpath = os.path.join(CACHE_DIR, "%s-%s.zip" % (repo or item["id"], ref[:12]))
    fetch(zips, zpath, None, item.get("zip_sha256"), item["id"] + " (zip)", None)
    try:
        with zipfile.ZipFile(zpath) as z:
            names = z.namelist()
            top = names[0].split("/", 1)[0] + "/" if names and all(n.startswith(names[0].split("/", 1)[0] + "/") for n in names) else ""
            os.makedirs(dest, exist_ok=True)
            for n in names:
                rel = n[len(top):] if top and n.startswith(top) else n
                if not rel or rel.endswith("/"):
                    continue
                target = os.path.abspath(os.path.join(dest, *rel.split("/")))
                if not target.startswith(os.path.abspath(dest)):
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(n) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out)
    except zipfile.BadZipFile as e:
        _set_aside(zpath, "bad")
        raise Fail("the code archive is damaged: %s" % e, "run again")
    open(marker, "w", encoding="utf-8").write(ref)
    return "downloaded"


def do_python(item, ctx, state):
    """پایتونِ مستقل را دانلود و نصب می‌کند.

    ورودی: item, ctx, state؛ خروجی: str.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه، درخواستِ شبکه (HTTP).
    خطا: Fail.
    فراخوانی می‌کند: find_python, fetch, say, run_cmd.
    """
    version = str(item.get("version") or "3.12")
    found = find_python(version)
    if found:
        say("  Python %s found: %s" % (version, found))
        return "skipped"
    if not IS_WIN:
        raise Fail("Python %s is not installed" % version, "install python%s with your package manager" % version)
    os.makedirs(CACHE_DIR, exist_ok=True)
    urls = [ctx.expand(u) for u in item.get("urls") or [item.get("url")]]
    installer = os.path.join(CACHE_DIR, os.path.basename(urllib.parse.urlparse(urls[0]).path))
    fetch(urls, installer, item.get("size"), item.get("sha256"), item["id"], state)
    target = ctx.expand(item.get("dest") or "{NM_HOME}\\python%s" % version.replace(".", ""))
    say("  installing Python %s (per user, no PATH change) into %s ..." % (version, target))
    code = run_cmd([installer, "/quiet", "InstallAllUsers=0", "PrependPath=0", "Include_launcher=0", "Include_test=0",
                    "Include_doc=0", "Include_tcltk=0", "Shortcuts=0", "AssociateFiles=0", "TargetDir=%s" % target])
    exe = os.path.join(target, "python.exe")
    if code != 0 or not os.path.isfile(exe):
        raise Fail("the Python installer ended with code %s" % code,
                   "run %s yourself (tick 'Add to PATH' is not needed), then run Download-Models.bat again" % installer)
    return "downloaded"


def pip_marker(item, py):
    """نشانگرِ نصبِ pip را از مشخصهٔ آیتم و پایتون می‌سازد.

    ورودی: item, py؛ خروجی: tuple(2).
    فراخوانی‌شده از: همین فایل: do_pip, remaining_bytes.
    """
    spec = json.dumps({k: item.get(k) for k in ("packages", "requirements", "no_deps")}, sort_keys=True)
    key = hashlib.sha1(spec.encode()).hexdigest()[:16]
    root = os.path.dirname(os.path.dirname(py)) if os.path.basename(os.path.dirname(py)).lower() in ("scripts", "bin") \
        else os.path.dirname(py)
    return os.path.join(root, ".nm-pip-%s.json" % re.sub(r"[^A-Za-z0-9_.-]", "_", item["id"])), key


def resolve_python(item, ctx):
    """The interpreter pip runs in; a {VENV:name} is created on demand with a matching base Python."""
    raw = item.get("python") or "{VENV:%s}" % item["id"]
    m = re.fullmatch(r"\{VENV:([A-Za-z0-9_.-]+)\}", raw.strip())
    if not m:
        py = ctx.expand(raw)
        if not os.path.isfile(py):
            raise Fail("python not found: %s" % py, "fix 'python' in the manifest")
        return py
    venv = ctx.venv_dir(m.group(1))
    py = os.path.join(venv, "Scripts", "python.exe") if IS_WIN else os.path.join(venv, "bin", "python")
    if os.path.isfile(py):
        ver, _ = python_version_of(py)
        if ver in wanted_versions(item.get("python_version")):
            return py
        raise Fail("%s was made with Python %s, this item needs %s" % (venv, ver, item.get("python_version")),
                   "rename or remove that venv folder yourself, then run again")
    base = find_python(item.get("python_version"))
    if not base:
        raise Fail("no Python %s found to create %s" % (item.get("python_version") or "3.10-3.12", venv),
                   "let the 'python312' item install it (do not --skip python) or install Python %s from python.org"
                   % (item.get("python_version") or "3.12"))
    say("  creating virtual environment %s (Python from %s)" % (venv, base))
    if run_cmd([base, "-m", "venv", venv]) != 0 or not os.path.isfile(py):
        raise Fail("python -m venv failed for %s" % venv, "see the log above")
    return py                       # the pip that comes with Python 3.12 is recent enough; no upgrade (one less source)


# ---- pip in two steps that never mix their sources (1.2)
#
# Why: download.pytorch.org also lists numpy, sympy, filelock ... but links them to files.pythonhosted.org. With it as
# an extra index pip may take numpy from there - and on a network that cannot resolve files.pythonhosted.org the whole
# install fails although the PyPI mirror has the very same file (seen 1405/08/03, numpy==2.1.0).
# So: 1) the CUDA build of torch / torchaudio / torchvision from ONE PyTorch source, --no-deps; 2) everything else
# (and torch's own dependencies) from ONE PyPI index, with the torch pins repeated so pip keeps the CUDA build.
# Before each step the source is checked (name resolves, the package is listed, a file answers); bad ones are skipped.

TORCH_FAMILY = ("torch", "torchaudio", "torchvision")
DEFAULT_PYPI = ["https://pypi.org/simple"]
INDEX_OPTIONS = ("--index-url", "-i", "--extra-index-url", "--find-links", "-f", "--no-index", "--trusted-host")
_DNS = {}
_PROBES = {}
_PAGES = {}


def norm_name(name):
    """یکدست‌سازیِ «name»

    ورودی: name؛ خروجی: lower(…).
    فراخوانی‌شده از: همین فایل: req_name, exact_pin, file_matches, _probe….
    """
    return re.sub(r"[-_.]+", "-", str(name)).lower()


def req_name(spec):
    """نامِ «req»

    ورودی: spec؛ خروجی: norm_name(…).
    فراخوانی می‌کند: norm_name.
    فراخوانی‌شده از: همین فایل: exact_pin, split_requirements.
    """
    m = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9_.\-]*)", spec or "")
    return norm_name(m.group(1)) if m else None


def exact_pin(spec):
    """'torch==2.9.1+cu128' -> ('torch', '2.9.1+cu128'); anything else -> (name, None)."""
    m = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9_.\-]*)(?:\[[^\]]*\])?\s*==\s*([^\s,;]+)\s*$", spec or "")
    return (norm_name(m.group(1)), m.group(2)) if m else (req_name(spec), None)


def marker_env(item):
    """متغیرهای محیطِ شرطِ نشانگر (پلتفرم، نسخهٔ پایتون…) را می‌سازد.

    ورودی: item؛ خروجی: dict(sys_platform, platform_system, platform_machine, os_name,
    python_version).
    فراخوانی می‌کند: wanted_versions.
    فراخوانی‌شده از: همین فایل: split_requirements.
    """
    return {"sys_platform": "win32" if IS_WIN else sys.platform, "platform_system": platform.system(),
            "platform_machine": platform.machine() or ("AMD64" if IS_WIN else "x86_64"), "os_name": os.name,
            "python_version": wanted_versions(item.get("python_version"))[0]}


def torch_sources(item):
    """Where the CUDA torch family comes from, in order: the item's PyTorch indexes, then flat find-links pages."""
    idx = list(item.get("torch_index_urls") or (list(item.get("extra_index_urls") or [])
                                                 + list(item.get("mirror_extra_index_urls") or [])))
    flinks = list(item.get("torch_find_links") or item.get("find_links_mirrors") or [])
    return [("index", u.rstrip("/")) for u in dict.fromkeys(idx)] + [("find-links", u) for u in dict.fromkeys(flinks)]


def pypi_sources(item, mirrors=()):
    """نشانی‌های PyPI را (آینه‌ها و اصلی) بدونِ تکرار برمی‌گرداند.

    ورودی: item, mirrors=()؛ خروجی: list(…).
    فراخوانی‌شده از: همین فایل: do_pip, check_pip_item؛ آزمون‌ها.
    """
    return list(dict.fromkeys(u.rstrip("/") for u in list(item.get("index_urls") or DEFAULT_PYPI) + list(mirrors)))


def split_requirements(item, ctx):
    """(torch_specs, other_args). Requirements files are copied without their index options (the sources are chosen
    here, never by the file) and without the torch lines; markers are evaluated for this node. Without a PyTorch
    source in the manifest nothing is split (torch then comes from the PyPI index like everything else)."""
    split = bool(torch_sources(item))
    env = marker_env(item)
    torch, other = [], []
    for r in item.get("requirements") or []:
        path = ctx.expand(r)
        if not os.path.isfile(path):
            raise Fail("requirements file missing: %s" % path, "the code item it belongs to has to succeed first")
        base = os.path.dirname(os.path.abspath(path))
        kept = []
        for raw in open(path, encoding="utf-8", errors="replace").read().splitlines():
            line = "" if raw.lstrip().startswith("#") else re.split(r"\s+#", raw, 1)[0].strip()
            if not line:
                continue
            if line.startswith("-"):
                m = re.match(r"^(-{1,2}[A-Za-z-]+)(?:[ =]\s*(.*))?$", line)
                opt, arg = (m.group(1), (m.group(2) or "").strip()) if m else (line, "")
                if opt in INDEX_OPTIONS:
                    continue                                   # e.g. --extra-index-url https://download.pytorch.org/...
                if opt in ("-r", "--requirement", "-c", "--constraint", "-e", "--editable") and arg \
                        and not re.match(r"^[A-Za-z+]+://", arg) and not os.path.isabs(arg):
                    arg = os.path.join(base, arg)
                kept.append(("%s %s" % (opt, arg)).strip())
                continue
            req, _sep, marker = line.partition(";")
            if split and req_name(req) in TORCH_FAMILY and "@" not in req:
                if not marker.strip() or marker_ok(marker, env):
                    torch.append(re.sub(r"\s+", "", req))
                continue
            kept.append(line)
        os.makedirs(CACHE_DIR, exist_ok=True)
        filtered = os.path.join(CACHE_DIR, "requirements-%s.txt" % re.sub(r"[^A-Za-z0-9_.-]", "_", item["id"]))
        with open(filtered, "w", encoding="utf-8") as fh:
            fh.write("# %s without index options and torch lines (download_models.py %s)\n" % (path, VERSION))
            fh.write("\n".join(kept) + "\n")
        other += ["-r", filtered]
    for p in item.get("packages") or []:
        p = ctx.expand(p)
        if split and req_name(p) in TORCH_FAMILY and not os.path.exists(p):
            torch.append(re.sub(r"\s+", "", p))
        else:
            other.append(p)
    return torch, other


def pins_of(args):
    """Exact pins among pip arguments, also inside the (filtered) requirements files."""
    out, it = [], iter(args)
    for a in it:
        if a in ("-r", "--requirement"):
            try:
                lines = open(next(it), encoding="utf-8", errors="replace").read().splitlines()
            except (OSError, StopIteration):
                continue
            out += [exact_pin(ln.split(";")[0]) for ln in lines if ln.strip() and not ln.startswith(("#", "-"))]
        elif not a.startswith("-"):
            out.append(exact_pin(a))
    return [(n, v) for n, v in out if n and v]


def resolves(host, timeout=8.0):
    """(ok, why): does this name resolve here? (getaddrinfo has no timeout of its own)"""
    if host in _DNS:
        return _DNS[host]
    box = {}

    def run():
        """اجرای (متدِ «run»)"""
        try:
            socket.getaddrinfo(host, 443)
            box["ok"] = True
        except OSError as e:
            box["err"] = str(e)
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(timeout)
    _DNS[host] = (bool(box.get("ok")), box.get("err") or ("no answer in %ds" % timeout))
    return _DNS[host]


def page_links(url, timeout=60):
    """پیوندهای یک صفحهٔ فهرست را (با کش) برمی‌گرداند.

    ورودی: url, timeout=60؛ خروجی: مقدار.
    اثر جانبی: درخواستِ شبکه (HTTP).
    فراخوانی می‌کند: request.
    فراخوانی‌شده از: همین فایل: _probe, _listed.
    """
    if url not in _PAGES:
        with request(url, timeout=timeout) as r:
            final, body = r.geturl(), r.read().decode("utf-8", "replace")
        _PAGES[url] = [urllib.parse.urljoin(final, html.unescape(m.group(1)))
                       for m in re.finditer(r"href\s*=\s*[\"']([^\"']+)[\"']", body, re.I)]
    return _PAGES[url]


def file_name(url):
    """نامِ «file»

    ورودی: url؛ خروجی: urllib.parse.unquote(…).
    اثر جانبی: درخواستِ شبکه (HTTP).
    فراخوانی‌شده از: همین فایل: _probe, _listed.
    """
    return urllib.parse.unquote(url.split("#", 1)[0].split("?", 1)[0].rsplit("/", 1)[-1])


def file_matches(fname, name, version=None):
    """numpy-2.1.0-cp312-cp312-win_amd64.whl / torch-2.9.1+cu128-... / descript-audiotools-0.7.2.tar.gz"""
    f, want = norm_name(fname), norm_name(name + "-" + (version or ""))
    if not f.startswith(want):
        return False
    rest = f[len(want):]
    return (not version and bool(rest)) or rest == "" or rest.startswith("-")


def probe_source(kind, url, wants):
    """Can pip really install from this source? wants = [(name, version or None), ...]. The host must resolve, each
    wanted file must be listed (package page, or the flat find-links page) and the host the files live on must
    resolve and answer (one byte). (ok, detail); remembered for the run."""
    key = (kind, url, tuple(wants))
    if key not in _PROBES:
        _PROBES[key] = _probe(kind, url, wants)
    return _PROBES[key]


def _probe(kind, url, wants):
    """مبدأ دانلود (آینه) را می‌سنجد: دسترسی و وجودِ فایل‌های مورد نیاز.

    ورودی: kind, url, wants؛ خروجی: tuple(2).
    فراخوانی می‌کند: _host, resolves, probe, norm_name, page_links, file_matches….
    """
    host = _host(url)
    ok, why = resolves(host)
    if not ok:
        return False, "%s does not resolve (%s)" % (host, why)
    sample = None
    for name, ver in wants or [("six", None)]:
        page = url if kind == "find-links" else "%s/%s/" % (url.rstrip("/"), norm_name(name))
        try:
            files = [u for u in page_links(page) if file_matches(file_name(u), name, ver)]
        except urllib.error.HTTPError as e:
            return False, "%s answers HTTP %s for %s" % (host, e.code, name)
        except (urllib.error.URLError, socket.timeout, OSError, http.client.HTTPException, ValueError) as e:
            return False, "%s not reachable (%s)" % (host, str(getattr(e, "reason", e))[:80])
        if not files:
            return False, "%s does not list %s%s" % (host, name, ("==" + ver) if ver else "")
        sample = files[-1]
    fhost = _host(sample)
    ok, why = resolves(fhost)
    if not ok:
        return False, "its files are on %s, which does not resolve here (%s)" % (fhost, why)
    good, _size, detail = probe(sample, timeout=25)
    if not good:
        return False, "its files on %s do not answer (%s)" % (fhost, detail)
    return True, "ok (files on %s)" % fhost


def pip_env():
    """Our sources only: no pip.ini / PIP_INDEX_URL of this computer can add another index; one shared cache."""
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in ("PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PIP_FIND_LINKS", "PIP_NO_INDEX",
                                "PIP_TRUSTED_HOST", "PIP_CONFIG_FILE", "PIP_REQUIRE_VIRTUALENV")}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONIOENCODING="utf-8",
               PIP_NO_INPUT="1", PIP_CACHE_DIR=os.path.join(NM_HOME, "pip-cache"))
    return env


def pip_base(py):
    """پیشوندِ فرمانِ «pip install» را برای پایتونِ py می‌سازد.

    ورودی: py؛ خروجی: list.
    فراخوانی‌شده از: همین فایل: pip_phase.
    """
    return [py, "-m", "pip", "install", "--disable-pip-version-check", "--timeout", "60", "--retries", "3",
            "--progress-bar", "off"]


def installed_version(py, name, env=None):
    """نسخهٔ نصب‌شدهٔ بستهٔ name را در پایتونِ py می‌پرسد؛ نبود ⇒ None.

    ورودی: py, name, env=None؛ خروجی: None | out.stdout.strip(…).
    اثر جانبی: اجرای فرایندِ خارجی.
    فراخوانی‌شده از: همین فایل: do_pip.
    """
    try:
        out = subprocess.run([py, "-c", "import importlib.metadata as m, sys; print(m.version(sys.argv[1]))", name],
                             capture_output=True, text=True, timeout=120, env=env)
        return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


RETRY_HINT = ("nothing to do by hand: the next START.bat tries again by itself (or run Download-Models.bat). If every "
              "source is blocked on this line, add a reachable PyPI mirror with --pip-mirror <index url>")


def pip_phase(label, sources, py, args, wants, env):
    """Run pip with ONE source at a time (the first that passes the check); returns the source used."""
    tried = []
    for kind, url in sources:
        ok, why = probe_source(kind, url, wants)
        if not ok:
            say("  skip %s for %s: %s" % (_host(url), label, why))
            tried.append("%s: %s" % (_host(url), why))
            continue
        src = ["--index-url", url] if kind == "index" else ["--no-index", "--find-links", url]
        say("  pip %s via %s only" % (label, _host(url)))
        code = run_cmd(pip_base(py) + src + args, env=env)
        if code == 0:
            return url
        tried.append("%s: pip exit code %s" % (_host(url), code))
        say("  pip failed with code %s; trying the next source" % code)
    raise Fail("%s: no package source worked (%s)" % (label, "; ".join(tried) or "none listed"), RETRY_HINT)


def do_pip(item, ctx, state, mirrors=()):
    """بسته‌های pip را با ترتیبِ آینه‌ها نصب می‌کند؛ شکست ⇒ Fail.

    ورودی: item, ctx, state, mirrors=()؛ خروجی: str.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    خطا: Fail.
    فراخوانی می‌کند: resolve_python, pip_marker, split_requirements, pip_env, pip_phase, exact_pin….
    فراخوانی‌شده از: آزمون‌ها.
    """
    py = resolve_python(item, ctx)
    marker, key = pip_marker(item, py)
    try:
        if json.load(open(marker, encoding="utf-8")).get("spec") == key:
            return "skipped"
    except (OSError, ValueError):
        pass
    torch, rest = split_requirements(item, ctx)
    if not torch and not rest:
        return "skipped"
    env = pip_env()                                       # one cache: the same wheel is fetched once
    done = {"spec": key}
    if torch:
        done["torch_source"] = pip_phase("torch (CUDA build)", torch_sources(item), py, ["--no-deps"] + torch,
                                         [exact_pin(t) for t in torch], env)
    done["index"] = pip_phase("packages", [("index", u) for u in pypi_sources(item, mirrors)], py,
                              (["--no-deps"] if item.get("no_deps") else []) + torch + rest, pins_of(rest)[:1], env)
    for t in torch:
        name, ver = exact_pin(t)
        have = installed_version(py, name, env) if ver else None
        if ver and have and have != ver:
            raise Fail("%s %s is installed, not the CUDA build %s" % (name, have, ver),
                       "run Download-Models.bat again; if it repeats, delete %s yourself"
                       % os.path.dirname(os.path.dirname(py)))
    done["at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    json.dump(done, open(marker, "w", encoding="utf-8"))
    return "downloaded"


HANDLERS = {"file": do_file, "hf_snapshot": do_snapshot, "git": do_git, "python": do_python, "pip": do_pip}


# ───────────────────────────────────────────── manifests

def load_manifests(directory=None):
    """مانیفست‌های مدل (JSON) را از پوشه می‌خواند و گروه‌بندی می‌کند؛ مانیفستِ بدونِ items رد می‌شود.

    ورودی: directory=None؛ خروجی: groups.
    فراخوانی می‌کند: say.
    فراخوانی‌شده از: همین فایل: main؛ آزمون‌ها.
    """
    directory = directory or MANIFEST_DIR
    groups = []
    for path in sorted(glob.glob(os.path.join(directory, "*.json"))):
        try:
            doc = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError) as e:
            say("WARNING: %s is not valid JSON (%s) - skipped" % (os.path.basename(path), e))
            continue
        if not isinstance(doc, dict) or not isinstance(doc.get("items"), list):
            say("WARNING: %s has no 'items' list - skipped" % os.path.basename(path))
            continue
        doc.setdefault("group", os.path.splitext(os.path.basename(path))[0])
        doc["_file"] = os.path.basename(path)
        bad = [i for i in doc["items"] if not isinstance(i, dict) or i.get("kind") not in HANDLERS or not i.get("id")]
        for i in bad:
            say("WARNING: %s: item %s has an unknown kind - skipped" % (doc["_file"], (i or {}).get("id") if isinstance(i, dict) else i))
        doc["items"] = [i for i in doc["items"] if i not in bad]
        info = doc.get("package_info") if isinstance(doc.get("package_info"), dict) else {}
        for i in doc["items"]:
            row = info.get(i.get("package") or i["id"])
            klass = str((row or {}).get("license_class") or "open") if isinstance(row, dict) else "open"
            i["_class"] = klass if klass in LICENSE_CLASSES else "noncommercial"     # an unknown class is the cautious one
            i["_retired"] = bool(isinstance(row, dict) and row.get("retired"))     # no engine uses it: only when named
            if i["_class"] != "open" or i["_retired"]:
                i["optional"] = True                                               # never part of the default set
        groups.append(doc)
    return groups


LICENSE_CLASSES = ("open", "restricted", "noncommercial")


def package_info(groups):
    """{package: info} from the manifests' package_info (plus size, kind, display group): what the panel and the node's
    automatic mode need to know about a package. A package without package_info still gets a row."""
    out = {}
    for g in groups:
        infos = g.get("package_info") if isinstance(g.get("package_info"), dict) else {}
        titles = g.get("packages") if isinstance(g.get("packages"), dict) else {}
        for it in g["items"]:
            pk = it.get("package") or it["id"]
            row = out.get(pk)
            if row is None:
                src = infos.get(pk) if isinstance(infos.get(pk), dict) else {}
                klass = it.get("_class") or "open"
                row = out[pk] = {"package": pk, "group": g["group"], "file": g["_file"], "display": src.get("display") or "",
                                 "title_fa": src.get("title_fa") or "", "note_fa": src.get("note_fa") or "",
                                 "title_en": titles.get(pk, ""), "license": src.get("license") or "", "license_class": klass,
                                 "vram": src.get("vram") if isinstance(src.get("vram"), dict) else {},
                                 "features": list(src.get("features") or []), "needs": list(src.get("needs") or []),
                                 "auto": bool(src.get("auto")) and klass == "open" and not src.get("retired"),
                                 "retired": bool(src.get("retired")),
                                 "priority": int(src.get("priority") or 50), "needs_restart": bool(src.get("needs_restart")),
                                 "provenance": src.get("provenance") or "", "optional": True, "size": 0, "items": 0,
                                 "kinds": [], "sources": []}
            row["items"] += 1
            row["size"] += int(it.get("size") or 0)
            row["optional"] = row["optional"] and bool(it.get("optional"))
            if it["kind"] not in row["kinds"]:
                row["kinds"].append(it["kind"])
            src_url = it.get("source") or it.get("url") or ""
            if src_url and src_url not in row["sources"]:
                row["sources"].append(src_url)
    return out


def expand_needs(infos, tokens):
    """The named packages plus, transitively, the packages they `needs` (every FLUX model needs flux-common ...)."""
    out = list(tokens)
    seen = set(out)
    queue = list(out)
    while queue:
        cur = queue.pop(0)
        for dep in (infos.get(cur) or {}).get("needs") or []:
            if dep not in seen:
                seen.add(dep)
                out.append(dep)
                queue.append(dep)
    return out


def _tokens(values):
    """توکن‌های جداشده با کاما را به فهرستِ تمیز تبدیل می‌کند.

    ورودی: values؛ خروجی: out.
    """
    out = []
    for v in values or []:
        out += [t.strip() for t in str(v).split(",") if t.strip()]
    return out


def selected(item, group, only, skip, everything=False):
    """آیا آیتم با انتخاب‌های only/skip (یا همه) انتخاب شده است؟

    ورودی: item, group, only, skip, everything=False؛ خروجی: bool | any(…) | any(…) | bool.
    فراخوانی‌شده از: همین فایل: plan؛ آزمون‌ها.
    """
    keys = {group, item.get("package") or "", item["id"]}

    def hit(tok):
        """آیا توکنِ tok به آیتم می‌خورد (کلید یا پیشوندِ شناسه)؟

        ورودی: tok؛ خروجی: bool | item['id'].startswith(…).
        """
        return tok in keys or item["id"].startswith(tok + ":") or item["id"].startswith(tok + "/")
    if any(hit(t) for t in skip):
        return False
    if item.get("optional") and (not everything or item.get("_class", "open") != "open" or item.get("_retired")):
        # an optional item comes only when named by its package / id (a group name alone is not enough); one whose licence
        # is not open (non-commercial, conditions) comes only when named, never through --all
        named = {item.get("package") or "", item["id"]}
        return any(t in named or item["id"].startswith(t + ":") for t in only)
    return not only or any(hit(t) for t in only)


def plan(groups, only, skip, everything=False):
    """برنامهٔ دانلود را از گروه‌ها و انتخاب‌ها می‌سازد: فهرستِ ردیف‌های (آیتم، وضع).

    ورودی: groups, only, skip, everything=False؛ خروجی: rows.
    فراخوانی می‌کند: expand_needs, package_info, selected.
    """
    rows = []
    if only:
        only = expand_needs(package_info(groups), only)
    for g in groups:
        for it in g["items"]:
            if selected(it, g["group"], only, skip, everything):
                rows.append((g, it))
    rows.sort(key=lambda r: KIND_ORDER.get(r[1]["kind"], 9))
    return rows


# ───────────────────────────────────────────── sizes, disk

def _existing_parent(path):
    """نزدیک‌ترین پوشهٔ موجودِ والدِ مسیر را برمی‌گرداند.

    ورودی: path؛ خروجی: p.
    فراخوانی‌شده از: همین فایل: disk_report, disk_info.
    """
    p = os.path.abspath(path)
    while not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return p


def drive_of(path):
    """درایو/نقطهٔ نصبِ مسیر را برمی‌گرداند.

    ورودی: path؛ خروجی: best | upper(…) | p.
    فراخوانی می‌کند: _mounts.
    فراخوانی‌شده از: همین فایل: disk_report.
    """
    p = os.path.abspath(path)
    if IS_WIN:
        return os.path.splitdrive(p)[0].upper() or p
    best = "/"
    for mount in sorted({m for m in _mounts()}, key=len):
        if p == mount or p.startswith(mount.rstrip("/") + "/"):
            best = mount
    return best


def _mounts():
    """نقطه‌های نصبِ دیسک‌ها را (برای محاسبهٔ فضای آزاد) می‌خواند؛ خطا ⇒ خالی.

    خروجی: list | مقدار.
    فراخوانی‌شده از: همین فایل: drive_of.
    """
    try:
        return [line.split()[1] for line in open("/proc/mounts") if line.startswith("/")] + ["/"]
    except OSError:
        return ["/"]


def remaining_bytes(item, ctx):
    """(download_bytes, disk_bytes, where) still needed for this item - best effort, never raises."""
    kind = item["kind"]
    try:
        if kind == "file":
            if ctx.comfy_has(item):
                return 0, 0, NM_HOME
            dest = ctx.expand(item["dest"])
            size = item.get("size") or 0
            if os.path.isfile(dest) and os.path.getsize(dest) == size:
                return 0, 0, dest
            have = os.path.getsize(dest + ".part") if os.path.exists(dest + ".part") else 0
            return max(0, size - have), max(0, size - have), dest
        if kind == "git":
            dest = ctx.expand(item["dest"])
            done = os.path.isfile(os.path.join(dest, ".nm-ref")) or bool(git_alias_dir(item, dest))
            return (0, 0, dest) if done else (item.get("size") or 0, (item.get("size") or 0) * 2, dest)
        if kind == "python":
            if find_python(item.get("version")):
                return 0, 0, NM_HOME
            return item.get("size") or 0, 200 * 1024 ** 2, ctx.expand(item.get("dest") or NM_HOME)
        if kind == "pip":
            raw = item.get("python") or ""
            m = re.fullmatch(r"\{VENV:([A-Za-z0-9_.-]+)\}", raw.strip())
            where = ctx.venv_dir(m.group(1)) if m else NM_HOME
            py = os.path.join(where, "Scripts" if IS_WIN else "bin", "python.exe" if IS_WIN else "python")
            if m and os.path.isfile(py):
                marker, key = pip_marker(item, py)
                try:
                    if json.load(open(marker, encoding="utf-8")).get("spec") == key:
                        return 0, 0, where
                except (OSError, ValueError):
                    pass
            return (item.get("estimate_mb") or 0) * 1024 ** 2, (item.get("install_mb") or 0) * 1024 ** 2, where
        if kind == "hf_snapshot":
            return item.get("size") or 0, item.get("size") or 0, ctx.expand(item["dest"])
    except Unresolved:
        return item.get("size") or 0, item.get("size") or 0, NM_HOME
    return 0, 0, NM_HOME


def disk_report(rows, ctx):
    """فضای لازم و موجودِ دیسک را بر اساسِ قلم‌های باقی‌مانده گزارش می‌کند.

    ورودی: rows, ctx؛ خروجی: tuple(2).
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: _no_comfy, remaining_bytes, drive_of, say, _existing_parent, human.
    فراخوانی‌شده از: همین فایل: main.
    """
    need, total_dl = {}, 0
    for _g, it in rows:
        if _no_comfy(it, ctx):
            continue
        dl, disk, where = remaining_bytes(it, ctx)
        total_dl += dl
        d = drive_of(where)
        need.setdefault(d, [0, where])
        need[d][0] += disk
        if it["kind"] == "pip" and dl:
            cache = os.path.join(NM_HOME, "pip-cache")
            c = drive_of(cache)
            need.setdefault(c, [0, cache])
            need[c][0] += dl
    short = []
    for d, (bytes_needed, where) in sorted(need.items()):
        free = shutil.disk_usage(_existing_parent(where)).free
        ok = free - bytes_needed >= SAFETY_MARGIN
        say("  disk %-6s needs %10s   free %10s   %s" % (d, human(bytes_needed), human(free), "ok" if ok else "NOT ENOUGH"))
        if not ok:
            short.append((d, bytes_needed, free))
    return total_dl, short


# ───────────────────────────────────────────── --list / --check

def status_of(item, ctx):
    """'have' / 'have (ComfyUI)' / 'partial' / 'download' - what this computer still needs for the item."""
    if ctx.comfy_has(item):
        return "have (ComfyUI)"
    return _status_of(item, ctx)


def _no_comfy(item, ctx):
    """A ComfyUI model file on a computer where ComfyUI was not found: it is never downloaded anywhere."""
    if not str(item.get("dest") or "").startswith("{COMFYUI}"):
        return False
    try:
        ctx.comfyui()
        return False
    except Unresolved:
        return True


def _status_of(item, ctx):
    """وضعیتِ یک آیتم را (نصب‌شده، ناقص، …) برای ctx می‌سنجد.

    ورودی: item, ctx؛ خروجی: str.
    فراخوانی می‌کند: _no_comfy, remaining_bytes.
    فراخوانی‌شده از: همین فایل: status_of.
    """
    if _no_comfy(item, ctx):
        return "no ComfyUI"
    try:
        dl, _disk, _w = remaining_bytes(item, ctx)
    except Exception:  # noqa: BLE001
        return "?"
    if dl == 0:
        return "have"
    if item["kind"] == "file":
        try:
            dest = ctx.expand(item["dest"])
        except Unresolved:
            return "download"
        if os.path.exists(dest + ".part"):
            return "partial"
    return "download"


def package_status(groups, ctx):
    """Per package: how much is on this computer and how much would still be downloaded - offline and fast
    (sizes and markers only, no hashing). What the agent reports to the panel."""
    out = {}
    infos = package_info(groups)
    for g in groups:
        titles = g.get("packages") or {}
        for it in g["items"]:
            pk = it.get("package") or it["id"]
            meta = infos.get(pk) or {}
            row = out.setdefault(pk, {"group": g["group"], "title": titles.get(pk, ""), "optional": False, "items": 0,
                                      "missing": 0, "bytes_missing": 0, "bytes_total": 0, "have_in_comfyui": 0,
                                      "license_class": meta.get("license_class") or "open", "auto": bool(meta.get("auto")),
                                      "needs": list(meta.get("needs") or []), "priority": int(meta.get("priority") or 50),
                                      "needs_restart": bool(meta.get("needs_restart"))})
            row["optional"] = row["optional"] or bool(it.get("optional"))
            size = it.get("size") if it["kind"] != "pip" else (it.get("estimate_mb") or 0) * 1024 ** 2
            row["items"] += 1
            row["bytes_total"] += size or 0
            st = status_of(it, ctx)
            if st == "have (ComfyUI)":
                row["have_in_comfyui"] += 1
            elif st not in ("have",):
                row["missing"] += 1
                try:
                    dl, _d, _w = remaining_bytes(it, ctx)
                except Exception:  # noqa: BLE001
                    dl = size or 0
                row["bytes_missing"] += dl
    for row in out.values():
        row["installed"] = row["missing"] == 0
    return out


def disk_info(ctx):
    """Free bytes where the models go: the data folder and (when ComfyUI is found) the drive of ComfyUI. Never raises."""
    out = {"data_free": None, "comfy_free": None}
    try:
        out["data_free"] = shutil.disk_usage(_existing_parent(NM_HOME)).free
    except OSError:
        pass
    try:
        out["comfy_free"] = shutil.disk_usage(_existing_parent(ctx.comfyui())).free
    except (OSError, Unresolved):
        pass
    return out


def _licence_tag(meta):
    """برچسب‌زدنِ «licence»

    ورودی: meta؛ خروجی: {'open': 'open licence', 'restricted': '…(…).
    فراخوانی‌شده از: همین فایل: cmd_list.
    """
    return {"open": "open licence", "restricted": "LICENCE CONDITIONS", "noncommercial": "NON-COMMERCIAL"}.get(meta.get("license_class"), "?")


def cmd_list(groups, rows, ctx):
    """What would be downloaded now (the rows), and every optional package with its licence, VRAM fit and state - so the
    whole catalog is visible; `--only <package> --list` shows the files of one package."""
    total = 0
    chosen = {id(it) for _g, it in rows}
    for g in groups:
        mine = [it for gg, it in rows if gg is g]
        extra = [it for it in g["items"] if it.get("optional") and id(it) not in chosen]
        if not mine and not extra:
            continue
        say("")
        say("[%s] %s  (%s)" % (g["group"], g.get("title", ""), g["_file"]))
        if g.get("license_note"):
            say("  licence: %s" % g["license_note"])
        infos = package_info([g])
        shown = set()
        for it in mine:
            pk = it.get("package") or it["id"]
            meta = infos.get(pk) or {}
            if pk not in shown and meta.get("title_en"):
                shown.add(pk)
                fit = (meta.get("vram") or {}).get("fit")
                say("  [%s] %s  (%s%s%s%s)" % (pk, meta["title_en"][:96], _licence_tag(meta),
                                                 ", " + meta["license"] if meta.get("license") else "",
                                                 ", 12 GB card: %s" % fit if fit else "",
                                                 ", needs: %s" % ",".join(meta["needs"]) if meta.get("needs") else ""))
            st = status_of(it, ctx)
            size = it.get("size") if it["kind"] != "pip" else (it.get("estimate_mb") or 0) * 1024 ** 2
            if not st.startswith("have") and st != "no ComfyUI":
                total += size or 0
            say("  %-15s %-11s %10s  %s" % ("already have" if st == "have" else "skip: no ComfyUI" if st == "no ComfyUI"
                                           else st if st != "download" else "will download",
                                           it["kind"], human(size) if size else "-", it["id"]))
        by_pkg = {}
        for it in extra:
            by_pkg.setdefault(it.get("package") or it["id"], []).append(it)
        if by_pkg:
            say("  optional (not downloaded unless asked: --only <package>):")
        for pk, items in sorted(by_pkg.items(), key=lambda kv: ((infos.get(kv[0]) or {}).get("priority", 50), kv[0])):
            meta = infos.get(pk) or {}
            size = sum(i.get("size") or (i.get("estimate_mb") or 0) * 1024 ** 2 for i in items)
            states = [status_of(i, ctx) for i in items]
            state = "installed" if all(x.startswith("have") for x in states) else \
                    "partial" if any(x == "partial" for x in states) else \
                    "no ComfyUI" if all(x == "no ComfyUI" for x in states) else "not installed"
            fit = (meta.get("vram") or {}).get("fit")
            say("    %-24s %10s  %-13s %-15s %s%s%s" % (
                pk, human(size), state, _licence_tag(meta), (meta.get("license") or "")[:34],
                ("  12GB:%s" % fit) if fit else "", ("  needs:%s" % ",".join(meta["needs"])) if meta.get("needs") else ""))
    say("")
    say("Still to download: about %s" % human(total))


def marker_ok(marker, env):
    """Evaluates a requirement marker (sys_platform == 'win32' and python_version == '3.11' ...) for the node."""
    def comp(m):
        """یک شرطِ نشانگر (var op val) را ارزیابی می‌کند.

        ورودی: m؛ خروجی: str(…).
        """
        var, op, val = m.group(1), m.group(2), m.group(3)
        have = env.get(var, "")
        return str(have == val if op == "==" else have != val)
    expr = re.sub(r"(\w+)\s*(==|!=)\s*['\"]([^'\"]*)['\"]", comp, marker)
    if not re.fullmatch(r"[\s()]*((True|False|and|or|not)[\s()]*)+", expr):
        return True                                    # a marker we do not understand: check the package anyway
    try:
        return bool(eval(expr, {"__builtins__": {}}, {}))  # noqa: S307 - only True/False/and/or/not remain
    except SyntaxError:
        return True


def _listed(kind, url, name, ver):
    """None = the source is not reachable; else True / False."""
    page = url if kind == "find-links" else "%s/%s/" % (url.rstrip("/"), norm_name(name))
    try:
        return any(file_matches(file_name(u), name, ver) for u in page_links(page))
    except urllib.error.HTTPError as e:
        return False if e.code == 404 else None
    except (urllib.error.URLError, socket.timeout, OSError, http.client.HTTPException, ValueError):
        return None


def check_pip_item(item, ctx, mirrors):
    """The two steps as do_pip runs them: the torch family on the PyTorch sources, everything else on the PyPI
    indexes - each source checked (resolves, lists every pinned package, its file host answers)."""
    lines = []
    try:
        torch, rest = split_requirements(item, ctx)
    except (Fail, Unresolved) as e:
        lines.append("    requirements: not downloaded yet (read after its code item): %s" % e.reason)
        torch, rest = [], [ctx.expand(p) for p in item.get("packages") or [] if "{" not in p or "{VENV" in p]
    rest_pins = [(n, v) for n, v in pins_of(rest)]
    rest_pins += [exact_pin(a) for a in rest if not a.startswith("-") and exact_pin(a)[1] is None
                  and os.sep not in a and "/" not in a and "\\" not in a and not os.path.exists(a)]
    ok_all = True
    steps = []
    if torch:
        steps.append(("torch", torch_sources(item), [exact_pin(t) for t in torch]))
    steps.append(("pypi", [("index", u) for u in pypi_sources(item, mirrors)], rest_pins))
    for label, sources, wants in steps:
        if not wants:
            continue
        good = False
        for kind, url in sources:
            ok, why = probe_source(kind, url, [w for w in wants if w[1]][:1] or wants[:1])
            if not ok:
                lines.append("    %-5s %-34s skipped: %s" % (label, _host(url), why))
                continue
            missing = []
            for name, ver in wants:
                hit = _listed(kind, url, name, ver)
                if not hit:
                    missing.append("%s%s%s%s" % (name, "==" if ver else "", ver or "", "" if hit is not None else " (?)"))
            verdict = "all %d packages listed" % len(wants) if not missing else "missing: %s" % ", ".join(missing[:6])
            lines.append("    %-5s %-34s %s" % (label, _host(url) + (" (find-links)" if kind == "find-links" else ""), verdict))
            if not missing:
                good = True
                break
        ok_all = ok_all and good
    return ok_all, lines


def cmd_check(groups, rows, ctx, mirrors):
    """زیرفرمانِ check: وجود و صحتِ مدل‌های فهرست‌شده را بررسی و ناقص‌ها را برمی‌گرداند.

    ورودی: groups, rows, ctx, mirrors؛ خروجی: bad.
    فراخوانی می‌کند: say, human, probe, snapshot_files, _github, _host….
    فراخوانی‌شده از: همین فایل: main.
    """
    say("")
    say("Checking every source (nothing is downloaded) ...")
    total, bad = 0, 0
    hosts = {}
    for g, it in rows:
        kind = it["kind"]
        try:
            if kind == "file":
                urls = []
                for u in it.get("urls") or [it.get("url")]:
                    urls += ctx.url_variants(u)
                results = []
                for u in dict.fromkeys(urls):
                    ok, size, detail = probe(u)
                    results.append((u, ok, size, detail))
                    hosts.setdefault(_host(u), [0, 0])[0 if ok else 1] += 1
                good = [r for r in results if r[1]]
                size_ok = any(r[2] == it.get("size") for r in good) or it.get("size") is None
                total += it.get("size") or 0
                state = "OK  " if good and size_ok else "FAIL"
                if not (good and size_ok):
                    bad += 1
                say("%s %10s  %s  [%s]" % (state, human(it.get("size")), it["id"],
                                            ", ".join("%s %s%s" % (_host(u), "ok" if ok else detail,
                                                                   "" if not ok or sz == it.get("size") else " size %s" % human(sz))
                                                      for u, ok, sz, detail in results)))
            elif kind == "hf_snapshot":
                files = snapshot_files(it, ctx)
                size = sum(f["size"] or 0 for f in files)
                total += size
                say("OK   %10s  %s  [%d files listed]" % (human(size), it["id"], len(files)))
            elif kind == "git":
                owner, repo = _github(it["url"])
                url = "%s/%s/%s/zip/%s" % (CODELOAD, owner, repo, it["ref"]) if owner else it["url"]
                ok, _size, detail = probe("https://api.github.com/repos/%s/%s/commits/%s" % (owner, repo, it["ref"])) \
                    if owner else probe(url)
                ok2, _s2, d2 = probe(url)
                total += it.get("size") or 0
                if not (ok or ok2):
                    bad += 1
                say("%s %10s  %s  [commit %s: %s, zip: %s]" % ("OK  " if ok or ok2 else "FAIL", human(it.get("size")),
                                                             it["id"], it["ref"][:10], "ok" if ok else detail,
                                                             "ok" if ok2 else d2))
            elif kind == "python":
                urls = [ctx.expand(u) for u in it.get("urls") or [it.get("url")]]
                ok, size, detail = probe(urls[0])
                total += it.get("size") or 0
                have = find_python(it.get("version"))
                if not ok and not have:
                    bad += 1
                say("%s %10s  %s  [%s; %s]" % ("OK  " if ok or have else "FAIL", human(it.get("size")), it["id"],
                                               "installer reachable" if ok else detail,
                                               ("already installed: " + have) if have else "not installed here"))
            elif kind == "pip":
                ok, lines = check_pip_item(it, ctx, mirrors)
                total += (it.get("estimate_mb") or 0) * 1024 ** 2
                if not ok:
                    bad += 1
                say("%s %10s  %s  [pip, %s]" % ("OK  " if ok else "FAIL", human((it.get("estimate_mb") or 0) * 1024 ** 2),
                                                it["id"], it.get("python")))
                for line in lines:
                    say(line)
        except Unresolved as e:
            say("SKIP %10s  %s  [%s - %s]" % (human(it.get("size")), it["id"], e.reason, e.hint))
        except Fail as e:
            bad += 1
            say("FAIL %10s  %s  [%s]" % (human(it.get("size")), it["id"], e.reason))
    say("")
    for h, (ok, ko) in sorted(hosts.items()):
        say("  host %-28s reachable for %d file(s)%s" % (h, ok, (", failed for %d" % ko) if ko else ""))
    say("Total to download (everything listed): %s; problems: %d" % (human(total), bad))
    return bad


# ───────────────────────────────────────────── main

def main(argv=None):
    """نقطهٔ ورودیِ دانلودِ مدل‌ها: مانیفست‌ها را می‌خواند، برنامه می‌ریزد، فضای دیسک را می‌سنجد و
    دانلود/بررسی می‌کند.

    ورودی: argv=None؛ خروجی: int.
    فراخوانی می‌کند: say, load_manifests, plan, disk_report, take_lock, _tokens….
    """
    ap = argparse.ArgumentParser(description="Download every model listed in downloads\\*.json")
    ap.add_argument("--list", action="store_true", help="show what would be downloaded")
    ap.add_argument("--check", action="store_true", help="test every link, download nothing")
    ap.add_argument("--only", action="append", default=[], help="group / package / item id (comma separated)")
    ap.add_argument("--skip", action="append", default=[], help="package / item id to leave out")
    ap.add_argument("--all", action="store_true", help="also the optional packages")
    ap.add_argument("--hf-mirror", default=None, help="Hugging Face endpoint, e.g. https://hf-mirror.com")
    ap.add_argument("--pip-mirror", action="append", default=[], help="extra pip index to try after the official ones")
    ap.add_argument("--yes", "-y", action="store_true", help="do not ask before starting")
    ap.add_argument("--force", action="store_true", help="start even when the disk check says there is not enough space")
    ap.add_argument("--status", action="store_true", help="JSON: installed / missing per package (no network)")
    ap.add_argument("--catalog", action="store_true", help="JSON: every package with licence, size, VRAM fit, needs, features (no network)")
    ap.add_argument("--status-file", default=None, help="keep a JSON progress file up to date (used by the agent)")
    ap.add_argument("--manifests", default=None, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.status:
        groups = load_manifests(args.manifests)
        ctx = Context(hf=args.hf_mirror, interactive=False, check=True)
        try:
            other = json.load(open(lock_path(), encoding="utf-8")).get("pid")
        except (OSError, ValueError):
            other = None
        print(json.dumps({"version": VERSION, "packages": package_status(groups, ctx),
                          "running": bool(other and pid_alive(other)), "home": NM_HOME, "disk": disk_info(ctx)}))
        return 0
    if args.catalog:
        groups = load_manifests(args.manifests)
        print(json.dumps({"version": VERSION, "packages": package_info(groups)}, ensure_ascii=False))
        return 0
    if not args.check and not os.environ.get("NM_NO_MIGRATE") and \
            os.path.normcase(os.path.abspath(NM_HOME)) == os.path.normcase(os.path.abspath(nm_data.data_root(HERE))):
        try:   # the downloads of older copies of the code are moved here before anything is downloaded again
            nm_data.prepare(HERE, out=print)
        except Exception as e:  # noqa: BLE001 - never stop a download because of it
            print("note: older copies were not checked (%s)" % e)
    Log.open()
    say("UpMarket model downloader %s - data folder %s" % (VERSION, NM_HOME))
    groups = load_manifests(args.manifests)
    if not groups:
        say("No manifests in %s - nothing to do." % (args.manifests or MANIFEST_DIR))
        return 1
    only, skip = _tokens(args.only), _tokens(args.skip)
    rows = plan(groups, only, skip, args.all)
    say("Manifests: %s" % ", ".join("%s (%d items)" % (g["_file"], len(g["items"])) for g in groups))
    if not rows:
        say("Nothing selected (check --only / --skip).")
        return 1
    ctx = Context(hf=args.hf_mirror, interactive=not args.yes, check=args.check)
    mirrors = [m.rstrip("/") for m in args.pip_mirror]
    if args.list:
        cmd_list(groups, rows, ctx)
        return 0
    if args.check:
        return 0 if cmd_check(groups, rows, ctx, mirrors) == 0 else 2
    say("")
    say("Disk space:")
    total_dl, short = disk_report(rows, ctx)
    say("To download now: about %s (%d items selected)" % (human(total_dl), len(rows)))
    if short and not args.force:
        say("")
        say("NOT ENOUGH DISK SPACE on %s. Free some space (or use --skip <package>) and run again;" % ", ".join(d for d, _n, _f in short))
        say("--force starts anyway.")
        return 3
    if not args.yes and sys.stdin is not None and sys.stdin.isatty():
        try:
            if input("Start now? [Y/n] ").strip().lower() in ("n", "no"):
                return 0
        except EOFError:
            pass
    other = take_lock()
    if other:
        say("Another download is already running (process %s) - its progress is shown in the panel" % other)
        say("(Processing servers > voice models). Nothing was started twice.")
        return 4
    state = State()
    results = []
    t0 = time.time()
    for _g, it in rows:                       # files this computer already has, verified: a twin item links them
        if it["kind"] == "file" and same_key(it):
            try:
                dest = ctx.expand(it["dest"])
            except Unresolved:
                continue
            if state.verified(dest, it.get("size"), same_key(it)):
                ctx.known.setdefault(same_key(it), dest)
    if args.status_file:
        STATUS.start(args.status_file, sorted({it.get("package") or it["id"] for _g, it in rows}), len(rows), total_dl)
    try:
        for n, (g, it) in enumerate(rows, 1):
            say("")
            try:
                left, _disk, _w = remaining_bytes(it, ctx)
            except Exception:  # noqa: BLE001
                left = 0
            STATUS.item(it, left)
            say("[%d/%d] %s  (%s, %s)" % (n, len(rows), it["id"], g["group"], it["kind"]))
            if it.get("title") and (n == 1 or rows[n - 2][1].get("title") != it.get("title")):
                say("  %s" % it["title"])
            try:
                handler = HANDLERS[it["kind"]]
                res = handler(it, ctx, state, mirrors) if it["kind"] == "pip" else handler(it, ctx, state)
                results.append((it, "OK" if res in ("downloaded", "linked") else "SKIPPED",
                                "" if res in ("downloaded", "linked") else "already complete", ""))
                say("  %s" % {"downloaded": "done", "linked": "done (linked)"}.get(res, "already complete - skipped"))
                STATUS.item_done(it, "OK")
            except Fail as e:
                results.append((it, "FAILED", e.reason, e.hint))
                say("  FAILED: %s" % e.reason)
                if e.hint:
                    say("  what to do: %s" % e.hint)
                STATUS.item_done(it, "FAILED", e.reason)
            except Exception as e:  # noqa: BLE001 - one broken item must not stop the others
                results.append((it, "FAILED", "%s: %s" % (type(e).__name__, e), "see logs\\download-models.log"))
                say("  FAILED: %s: %s" % (type(e).__name__, e))
                STATUS.item_done(it, "FAILED", "%s: %s" % (type(e).__name__, e))
    except KeyboardInterrupt:
        say("")
        say("Stopped. Partial files are kept - run Download-Models.bat again to continue.")
        STATUS.finish("stopped", "stopped by the user")
        drop_lock()
        return 130
    finally:
        drop_lock()
    say("")
    say("=" * 78)
    say("Summary (%d min):" % ((time.time() - t0) // 60))
    counts = {"OK": 0, "SKIPPED": 0, "FAILED": 0}
    for it, status, reason, hint in results:
        counts[status] += 1
        if status == "FAILED":
            say("  FAILED   %s" % it["id"])
            say("           why : %s" % reason)
            if hint:
                say("           do  : %s" % hint)
    say("  OK (downloaded/installed): %d   skipped (already complete): %d   FAILED: %d" % (
        counts["OK"], counts["SKIPPED"], counts["FAILED"]))
    if counts["FAILED"]:
        say("Run Download-Models.bat again after fixing the above; finished items are not downloaded twice.")
    else:
        say("Everything is in place. Restart START.bat so the node reports the new models to the site.")
    say("Log: %s" % LOG_PATH)
    STATUS.finish("failed" if counts["FAILED"] else "done",
                  "%d failed" % counts["FAILED"] if counts["FAILED"] else "everything is in place")
    return 2 if counts["FAILED"] else 0


if __name__ == "__main__":
    sys.exit(main())
