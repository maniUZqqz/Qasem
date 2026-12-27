#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pair.py - «سیستمِ دومِ پردازش»: هرچه روی سیستمِ اول نصب است روی سیستمِ دوم هم می‌آید و فعال می‌شود.

این فایل دو نقش دارد:
    سیستمِ اول (main)   : `serve` فهرستِ برنامه‌ها و مدل‌ها را می‌سازد و فقط‌خواندنی در شبکهٔ داخلی می‌دهد (TLS + رمزِ مشترک).
                           `fill DIR` همان چیزها را روی هاردِ اکسترنال می‌ریزد (وقتی دو سیستم در یک شبکه نیستند).
    سیستمِ دوم (second) : `clone` سیستمِ اول (یا هارد) را پیدا می‌کند، فقط کم‌ها را می‌آورد، درستیِ هر فایل را با sha256
                           می‌سنجد، سرِ جایش می‌گذارد و در پایان برنامه‌ها را راه می‌اندازد. `sync` همان است، بی‌صدا و هر شب.

قاعده‌ها (نشکنید):
    * هیچ فایلِ موجودی پاک نمی‌شود. نسخهٔ قبلیِ هر چیزی که عوض شود به پوشهٔ «.pair-old» کنارِ خودش می‌رود.
    * شناسهٔ سیستمِ اول (node.json، کلیدهای اتصال، رمزها) هرگز فرستاده نمی‌شود؛ هر سیستم با نامِ خودش در سایت ثبت است.
    * روی C: دستِ‌کم ۴۰ گیگ خالی می‌ماند؛ اگر جا نبود، روی درایوِ بزرگ‌تر می‌رود و جایش یک «میان‌بُرِ پوشه» (junction) می‌ماند.
    * قطعِ برق یا شبکه: از همان‌جا ادامه می‌دهد (بلوک‌های ۸ مگابایتی، فهرستِ بلوک‌های رسیده کنارِ فایل).

Two processing PCs with the same programs, models and versions. Standard library only, Python 3.10+.
Docs: README-fa.md next to this file. Tests: tests/test_pair.py.
"""
import argparse
import datetime
import fnmatch
import hashlib
import http.client
import http.server
import json
import os
import re
import shutil
import socket
import sqlite3
import ssl
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
import zlib
from concurrent.futures import ThreadPoolExecutor

PORT = 8797                      # TCP: the read-only share; UDP: «are you there?»
BLOCK = 8 << 20                  # one resumable piece of a large file
SMALL = 4 << 20                  # files below this travel in bundles
GB = 1 << 30
HERE = os.path.dirname(os.path.abspath(__file__))
IS_WIN = os.name == "nt"
NOWIN = 0x08000000 if IS_WIN else 0
KEEP_FREE_SYSTEM = 40 * GB       # what must stay free on C: (owner's rule)
KEEP_FREE_OTHER = 6 * GB
NET_ERRORS = (OSError, http.client.HTTPException, ssl.SSLError, EOFError, struct.error, zlib.error)


# ───────────────────────────────────────────── small helpers
def lp(p):
    """مسیرِ بلندِ ویندوز (بیش از ۲۶۰ حرف) را قابلِ باز کردن می‌کند. Long-path form of an absolute path on Windows."""
    if not IS_WIN or p.startswith("\\\\"):
        return p
    return "\\\\?\\" + os.path.abspath(p)


def rj(path, default=None):
    """JSON را می‌خواند؛ نبود یا خراب بود ⇒ default."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def wj(path, obj):
    """JSON را یکجا (بدونِ حالتِ نیمه‌نوشته) می‌نویسد."""
    tmp = "%s.%d.tmp" % (path, threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    for i in range(20):                       # the window may be reading the old file this very moment
        try:
            os.replace(tmp, path)
            return
        except OSError:
            time.sleep(0.05)


def sha_file(path, stop=None):
    """sha256 ِ یک فایل (پیوسته، بی پر کردنِ حافظه)."""
    h = hashlib.sha256()
    with open(lp(path), "rb", buffering=0) as f:
        while True:
            b = f.read(4 << 20)
            if not b:
                return h.hexdigest()
            h.update(b)
            if stop and stop():
                raise InterruptedError


def human(n):
    """اندازه برای آدم: «۳٫۴ گیگابایت»."""
    if n >= GB:
        return fa("%.1f" % (n / GB)) + " گیگابایت"
    return fa("%d" % max(1, round(n / (1 << 20)))) + " مگابایت"


def fa(s):
    """رقم‌های فارسی."""
    return str(s).translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫"))


def free(path):
    """جای خالیِ درایوِ این مسیر (نزدیک‌ترین پوشهٔ موجود)."""
    p = os.path.abspath(path)
    while not os.path.isdir(p):
        q = os.path.dirname(p)
        if q == p:
            return 0
        p = q
    return shutil.disk_usage(p).free


def is_link(p):
    """آیا p یک junction یا symlink است؟"""
    try:
        return os.path.islink(p) or bool(IS_WIN and os.lstat(lp(p)).st_file_attributes & 0x400)
    except OSError:
        return False


def junction(link, target):
    """پوشهٔ link را میان‌بُرِ target می‌کند (روی ویندوز junction؛ نیازی به کپی یا جای اضافه ندارد)."""
    os.makedirs(target, exist_ok=True)
    os.makedirs(os.path.dirname(link), exist_ok=True)
    if IS_WIN:
        r = subprocess.run(["cmd", "/d", "/c", "mklink", "/J", link, target], capture_output=True, creationflags=NOWIN)
        if r.returncode:
            raise OSError("mklink /J %s -> %s failed: %s" % (link, target, r.stderr.decode("oem", "replace").strip()))
    else:
        os.symlink(target, link, target_is_directory=True)


# ───────────────────────────────────────────── what is shared (the first PC)
SKIP_DIRS = {"__pycache__", ".pair-new", ".pair-old"}
SKIP_FILES = ("*.pyc", "*.pair-part", "*.pair-map", "*.pair-new", "*.bak-*", "*.log", "agent.lock")

#: نامِ فارسیِ بخش‌ها برای پنجره؛ هرچه این‌جا نباشد با نامِ پوشه نشان داده می‌شود
FA = {
    "venvs/asr": "برنامهٔ گفتار به متن", "venvs/matting": "برنامهٔ حذفِ پس‌زمینه", "venvs/multiangle": "برنامهٔ عکسِ چندزاویه",
    "venvs/crawl": "برنامهٔ خواندنِ سایت‌ها", "venvs/crawl21": "برنامهٔ خواندنِ سایت‌ها ۲", "venvs/pron": "برنامهٔ تلفظ",
    "venvs/product3d": "برنامهٔ سه‌بعدیِ محصول", "venvs/moss-tts": "برنامهٔ صدای فارسی", "venvs/acestep": "برنامهٔ ساختِ موسیقی",
    "models/product3d": "مدلِ سه‌بعدیِ محصول", "models/photo-matting": "مدلِ حذفِ پس‌زمینه", "models/multiangle": "مدلِ عکسِ چندزاویه",
    "models/video-matting": "مدلِ حذفِ پس‌زمینهٔ ویدیو", "models/moss-tts": "مدلِ صدای فارسی", "models/moss-sfx": "مدلِ افکتِ صدا",
    "models/acestep": "مدلِ موسیقی", "models/faster-whisper-large-v3-turbo": "مدلِ گفتار به متن (بزرگ)",
    "models/faster-whisper-small": "مدلِ گفتار به متن (سبک)", "models/depth-anything-v2-small": "مدلِ عمقِ تصویر",
    "vendor/blender": "بلندر", "vendor/blender-user": "افزونه‌های بلندر", "vendor/node": "نود جی‌اس",
}
#: ترتیبِ آوردن: اول چیزهایی که سیستمِ دوم معمولاً ندارد، آخر چیزهای بزرگی که شاید خودش دارد
PRIO = {"venvs/product3d": 22, "models/product3d": 23, "venvs/moss-tts": 50, "models/moss-tts": 51, "models/moss-sfx": 52,
        "venvs/acestep": 53, "models/acestep": 54}


def components(roots):
    """فهرستِ بخش‌هایی که از سیستمِ اول برداشته می‌شود.

    هر بخش: key، fa (نامِ فارسی)، src (مسیرِ این‌جا)، dst (الگوی مسیر در سیستمِ دوم: {NM} {DATA} {COMFY} {OLLAMA} {OLLAPP} {PF})،
    mode، only/skip (الگوی نامِ نسبی)، prio.
    mode:  mirror    = یک واحدِ کامل (محیطِ پایتون، بلندر…)؛ دقیقاً مثلِ این‌جا می‌شود، یکجا جابه‌جا می‌شود
           add       = فایل‌های کم یا متفاوت اضافه می‌شوند؛ چیزِ اضافیِ آن‌جا می‌ماند (مدل‌ها)
           keep      = فقط فایل‌هایی که آن‌جا نیست (ابزارها: تنظیمِ خودِ آن سیستم عوض نمی‌شود)
           ifmissing = فقط وقتی خودِ پوشه آن‌جا نیست (پایتون، ComfyUI)
    """
    NM, DATA, COMFY, OLLAMA, OLLAPP, PF = (roots[k] for k in ("NM", "DATA", "COMFY", "OLLAMA", "OLLAPP", "PF"))
    out = []

    def add(key, name, src, dst, prio, mode="mirror", only=None, skip=(), flat=False, files=None):
        if src and os.path.isdir(src):
            out.append(dict(key=key, fa=name, src=src, dst=dst, prio=prio, mode=mode, only=only, skip=list(skip), flat=flat, files=files))

    j = os.path.join
    add("python312", "پایتون", j(PF, "Python312"), "{PF}/Python312", 0, "ifmissing")
    add("dotnet", "دات‌نت", j(PF, "dotnet"), "{PF}/dotnet", 1, "ifmissing")
    add("vcredist", "کتابخانهٔ ویژوال‌سی", roots.get("VCREDIST"), "{NM}/pair/setup", 1, "add", only=["*.exe"])
    add("nm-files", "راهنماها و دکمه‌ها", NM, "{NM}", 1, "keep", flat=True, only=["*.md", "*.bat", "README*.txt"])
    add("nm-tools", "ابزارهای سرور", j(NM, "tools"), "{NM}/tools", 1, "keep",
        only=["shim/*", "register-task.ps1", "run-logged.cmd", "nm_boot_check.py", "pget.py", "curate-ollama.ps1", "import-gguf.ps1"])
    add("nm-autopilot", "ادامهٔ خودکارِ کارها", j(NM, "autopilot"), "{NM}/autopilot", 1, "keep", flat=True, only=["autopilot.ps1", "add-job.ps1", "register-autopilot.ps1"])
    add("nm-deploy", "ابزارِ انتشارِ نسخه‌ها", j(NM, "deploy"), "{NM}/deploy", 1, "add", flat=True, only=["*.ps1", "qtool.py"])
    add("nm-git", "گیت و سرورِ کد", j(NM, "standby", "dl2"), "{NM}/standby/dl2", 2, "add", flat=True, only=["Git-64-bit.exe", "gitea-windows-amd64.exe"])
    add("nm-gitsetup", "نصبِ سرورِ کد", j(NM, "standby"), "{NM}/standby", 2, "add", flat=True, only=["gitea-install.ps1", "README-git-fa.template.txt"])
    add("nm-remote", "ریموت", j(NM, "remote"), "{NM}/remote", 2, "keep")
    add("node-code", "برنامهٔ پردازش", j(NM, "node"), "{NM}/node", 2, "ifmissing", skip=["START-local.bat*", "node.json", ".nm-moved-to-data.json"])
    add("instai", "InstAI", j(NM, "instai"), "{NM}/instai", 3, "ifmissing", skip=["data/*", ".env", "db.sqlite3*"])
    for group, base in (("venvs", 20), ("vendor", 24), ("models", 30)):
        d = j(DATA, group)
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if os.path.isdir(j(d, n)) and n not in SKIP_DIRS and not n.startswith("."):
                key = group + "/" + n
                add(key, FA.get(key, n), j(d, n), "{DATA}/%s" % key, PRIO.get(key, base), "add" if group == "models" else "mirror")
    for n, name in (("tools", "ویرایشگرِ عکس، ویدیو و صدا"), ("motion", "موتورِ موشن"), ("motionlib", "کتابخانهٔ حرکت"),
                    ("assets", "فایل‌های کمکی"), ("product3d", "تنظیمِ سه‌بعدی"), ("up3d", "موتورِ صحنهٔ سه‌بعدی")):
        add("data/" + n, name, j(DATA, n), "{DATA}/" + n, 25, "add" if n in ("tools", "assets") else "keep")
    add("abagram", "برنامهٔ اباگرام", j(DATA, "abagram", "venv"), "{DATA}/abagram/venv", 26, "mirror")
    # Ollama: one component per model = its manifest + the blobs it names (a blob shared by two models is sent once)
    mroot = j(OLLAMA, "manifests")
    for dp, _, fs in os.walk(mroot):
        for f in sorted(fs):
            man = rj(j(dp, f)) or {}
            digs = [x.get("digest", "") for x in [man.get("config") or {}] + (man.get("layers") or [])]
            blobs = ["blobs/" + d.replace(":", "-") for d in digs if d]
            if not blobs or any(not os.path.isfile(j(OLLAMA, b)) for b in blobs):
                continue
            rel = os.path.relpath(j(dp, f), OLLAMA).replace("\\", "/")
            nm = "/".join(rel.split("/")[-2:])
            add("ollama/" + nm, "مدلِ زبان " + nm.replace("/", ":"), OLLAMA, "{OLLAMA}", 31 if nm.startswith("gemma3/") else 60, "add", files=blobs + [rel])
    add("ollama-app", "برنامهٔ Ollama", OLLAPP, "{OLLAPP}", 27, "ifmissing")
    add("comfy-app", "برنامهٔ ComfyUI", COMFY, "{COMFY}", 40, "ifmissing",
        skip=["ComfyUI/models/*", "ComfyUI/output/*", "ComfyUI/input/*", "ComfyUI/temp/*", "ComfyUI/user/*", "ComfyUI/.git/*"])
    add("comfy-nodes", "افزونه‌های ComfyUI", j(COMFY, "ComfyUI", "custom_nodes") if COMFY else None, "{COMFY}/ComfyUI/custom_nodes", 41, "keep")
    add("comfy-models", "مدل‌های عکس و ویدیو", j(COMFY, "ComfyUI", "models") if COMFY else None, "{COMFY}/ComfyUI/models", 70, "add")
    out.sort(key=lambda c: (c["prio"], c["key"]))
    return out


def listing(comp):
    """[(rel, size, mtime)] ِ فایل‌های یک بخش (پوشه‌های junction دنبال می‌شوند، حلقه نه)."""
    src, out = comp["src"], []
    if comp.get("files"):
        for rel in comp["files"]:
            st = os.stat(lp(os.path.join(src, rel)))
            out.append((rel, st.st_size, int(st.st_mtime)))
        return out
    only, skip, seen, stack = comp.get("only"), comp.get("skip") or [], set(), [""]
    while stack:
        d = stack.pop()
        full = os.path.join(src, d) if d else src
        if is_link(full):
            r = os.path.realpath(full)
            if r in seen:
                continue
            seen.add(r)
        try:
            it = list(os.scandir(lp(full)))
        except OSError:
            continue
        for e in it:
            rel = (d + "/" + e.name) if d else e.name
            if any(fnmatch.fnmatch(rel, s) or fnmatch.fnmatch(rel + "/", s) for s in skip):
                continue
            try:
                if e.is_dir():
                    if e.name not in SKIP_DIRS and not comp.get("flat"):
                        stack.append(rel)
                    continue
                if any(fnmatch.fnmatch(e.name, s) for s in SKIP_FILES) or (only and not any(fnmatch.fnmatch(rel, s) for s in only)):
                    continue
                st = e.stat()
            except OSError:
                continue
            out.append((rel, st.st_size, int(st.st_mtime)))
    return out


class HashDB:
    """یادداشتِ sha256 ِ فایل‌ها تا هر بار دوباره حساب نشوند (کلید: مسیر + اندازه + زمان)."""

    def __init__(self, path):
        self.lock = threading.Lock()
        self.c = sqlite3.connect(path, check_same_thread=False, isolation_level=None, timeout=30)   # every note is kept at once
        self.c.execute("pragma journal_mode=wal")
        self.c.execute("pragma synchronous=off")
        self.c.execute("create table if not exists f(path text primary key, size int, mtime int, sha text)")

    def get(self, path, size, mtime):
        with self.lock:
            r = self.c.execute("select sha from f where path=? and size=? and mtime=?", (path, size, mtime)).fetchone()
        return r[0] if r else None

    def put(self, path, size, mtime, sha):
        with self.lock:
            self.c.execute("insert or replace into f values(?,?,?,?)", (path, size, mtime, sha))

    def sha(self, path, size=None, mtime=None):
        """sha ِ فایل؛ اگر یادداشت نشده حساب و یادداشت می‌کند."""
        if size is None:
            st = os.stat(lp(path))
            size, mtime = st.st_size, int(st.st_mtime)
        s = self.get(path, size, mtime)
        if not s:
            s = sha_file(path)
            self.put(path, size, mtime, s)
        return s


def full_manifest(comp, db):
    """فهرستِ کاملِ یک بخش با sha256: [[rel, size, mtime, sha], …]. نامِ blob ِ Ollama خودش sha است."""
    out = []
    for rel, size, mt in listing(comp):
        m = re.search(r"blobs/sha256-([0-9a-f]{64})$", rel)
        try:
            out.append([rel, size, mt, m.group(1) if m else db.sha(os.path.join(comp["src"], rel), size, mt)])
        except OSError:
            continue                          # vanished or locked between the listing and the read
    return out


# ───────────────────────────────────────────── the share (runs on the first PC)
def near(ip):
    """Is this address on our own side? فقط شبکهٔ داخلی، کابلِ مستقیم (169.254) و تیل‌اسکیل (100.64/10)؛ نه اینترنت."""
    import ipaddress
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_private or a.is_link_local or a.is_loopback or a in ipaddress.ip_network("100.64.0.0/10")


class Share:
    """سرویسِ فقط‌خواندنیِ سیستمِ اول: فهرست‌ها را در پس‌زمینه می‌سازد و فایل‌ها را به دارندهٔ رمز می‌دهد."""

    def __init__(self, cfg, state_dir):
        self.cfg, self.man, self.idx = cfg, {}, {}
        self.db = HashDB(os.path.join(state_dir, "index.db"))
        self.comps = []
        self.lock = threading.Lock()

    def index(self):
        """همهٔ بخش‌ها را (دوباره) فهرست می‌کند؛ هر بخش همین که آماده شد قابلِ گرفتن است."""
        comps = components(self.cfg["roots"])
        with self.lock:
            self.comps = comps
        for c in comps:
            try:
                m = full_manifest(c, self.db)
            except Exception as e:
                print("index %s: %s" % (c["key"], e), flush=True)
                continue
            with self.lock:
                self.man[c["key"]] = m
                self.idx[c["key"]] = (c, {r[0]: r for r in m})
            print("%s ready %s: %d files %.2f GB" % (time.strftime("%H:%M:%S"), c["key"], len(m), sum(r[1] for r in m) / GB), flush=True)
        print("INDEX-DONE", flush=True)

    def index_loop(self):
        while True:
            self.index()
            time.sleep(6 * 3600)

    def hello(self):
        with self.lock:
            return {"name": self.cfg["name"], "version": 1, "comps": [
                {k: c[k] for k in ("key", "fa", "dst", "prio", "mode")} | {"ready": c["key"] in self.man,
                 "bytes": sum(r[1] for r in self.man.get(c["key"], ())), "files": len(self.man.get(c["key"], ()))} for c in self.comps]}

    def serve(self, port, bind="0.0.0.0", index=True):
        share = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            timeout = 120

            def log_message(self, *a):
                pass

            def reply(self, code, body=b"", ctype="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def ok(self):
                import hmac
                if hmac.compare_digest(self.headers.get("X-Pair", ""), share.cfg["token"]):
                    return True
                self.close_connection = True
                self.reply(403)
                return False

            def do_GET(self):
                if not self.ok():
                    return
                u = urllib.parse.urlsplit(self.path)
                q = dict(urllib.parse.parse_qsl(u.query))
                if u.path == "/hello":
                    return self.reply(200, json.dumps(share.hello(), ensure_ascii=False).encode())
                with share.lock:
                    m, ix = share.man.get(q.get("k")), share.idx.get(q.get("k"))
                if m is None:
                    return self.reply(503)
                if u.path == "/manifest":
                    return self.reply(200, zlib.compress(json.dumps(m, ensure_ascii=False).encode(), 3), "application/x-zlib")
                if u.path == "/file":
                    c, by = ix
                    r = by.get(q.get("f"))
                    if not r:
                        return self.reply(404)
                    off, n = int(q["o"]), int(q["n"])
                    try:
                        with open(lp(os.path.join(c["src"], r[0])), "rb") as f:
                            f.seek(off)
                            data = f.read(min(n, BLOCK))
                    except OSError:
                        return self.reply(410)
                    return self.reply(200, data, "application/octet-stream")
                self.reply(404)

            def do_POST(self):                      # /bundle: many small files in one answer
                n = int(self.headers.get("Content-Length") or 0)
                if not self.ok() or n > 8 << 20:
                    return
                q = json.loads(self.rfile.read(n))
                with share.lock:
                    ix = share.idx.get(q.get("k"))
                if ix is None:
                    return self.reply(503)
                self.reply(200, pack_bundle(ix[0]["src"], [r for r in q["f"] if r in ix[1]]), "application/octet-stream")

        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(os.path.join(HERE, "cert.pem"), os.path.join(HERE, "key.pem"))

        class S(http.server.ThreadingHTTPServer):
            daemon_threads = True
            request_queue_size = 64

            def verify_request(self, request, client_address):     # only the local network / cable / Tailscale; never the internet
                return near(client_address[0])

            def finish_request(self, request, client_address):     # the TLS handshake happens in the client's own thread
                request.settimeout(120)
                request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                s = ctx.wrap_socket(request, server_side=True)
                try:
                    self.RequestHandlerClass(s, client_address, self)
                finally:
                    try:
                        s.close()
                    except OSError:
                        pass

            def handle_error(self, request, client_address):
                pass

        self.httpd = S((bind, port), H)
        threading.Thread(target=self.answer_udp, args=(bind, port), daemon=True).start()
        if index:
            threading.Thread(target=self.index_loop, daemon=True).start()
        print("share on %s:%d" % (bind, port), flush=True)
        self.httpd.serve_forever()

    def answer_udp(self, bind, port):
        """به پرسشِ «سیستمِ اول کجاست؟» در شبکهٔ داخلی جواب می‌دهد (بی هیچ داده‌ای؛ شناسایی با TLS انجام می‌شود)."""
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind((bind, port))
        while True:
            try:
                d, a = s.recvfrom(64)
                if d.startswith(b"NM-PAIR?"):
                    s.sendto(b"NM-PAIR!", a)
            except OSError:
                time.sleep(1)


def pack_bundle(src, rels):
    """چند فایلِ کوچک پشتِ سرِ هم: [طولِ سرآیند ۴ بایت][JSON: f,s,z][داده]. s = اندازهٔ واقعی یا -1 اگر خوانده نشد."""
    out = []
    for rel in rels:
        try:
            with open(lp(os.path.join(src, rel)), "rb") as f:
                b = f.read()
            size = len(b)
        except OSError:
            b, size = b"", -1
        z = zlib.compress(b, 1) if size > 512 else b
        comp = len(z) < size * 0.92
        d = z if comp else b
        h = json.dumps({"f": rel, "s": size, "n": len(d), "z": comp}, ensure_ascii=False).encode()
        out += [struct.pack(">I", len(h)), h, d]
    return b"".join(out)


def unpack_bundle(buf):
    """وارونِ pack_bundle ⇒ (rel, bytes یا None)."""
    i = 0
    while i < len(buf):
        n = struct.unpack(">I", buf[i:i + 4])[0]
        h = json.loads(buf[i + 4:i + 4 + n])
        i += 4 + n
        d = buf[i:i + h["n"]]
        if len(d) != h["n"]:
            raise EOFError("short bundle")
        i += h["n"]
        yield h["f"], (None if h["s"] < 0 else zlib.decompress(d) if h["z"] else d)


# ───────────────────────────────────────────── where things come from (the second PC)
class NetSource:
    """سیستمِ اول در شبکه (کابل، وای‌فای یا Tailscale)."""

    def __init__(self, host, port, token, cert):
        self.host, self.port, self.token = host, port, token
        self.ctx = ssl.create_default_context(cafile=cert)          # only OUR certificate is accepted
        self.ctx.check_hostname = False
        self.tl = threading.local()
        self.where = "شبکه (%s)" % host

    def req(self, method, path, body=None, timeout=60):
        c = getattr(self.tl, "c", None)
        for attempt in (0, 1):
            if c is None:
                c = http.client.HTTPSConnection(self.host, self.port, context=self.ctx, timeout=timeout)
            try:
                c.request(method, path, body, {"X-Pair": self.token})
                r = c.getresponse()
                data = r.read()
                self.tl.c = c
                return r.status, data
            except NET_ERRORS:
                c.close()
                c = self.tl.c = None
                if attempt:
                    raise

    def hello(self, timeout=8):
        s, d = self.req("GET", "/hello", timeout=timeout)
        if s != 200:
            raise OSError("hello %s" % s)
        self.tl.c = None                                            # the next call gets the normal timeout
        return json.loads(d)

    def manifest(self, key):
        s, d = self.req("GET", "/manifest?" + urllib.parse.urlencode({"k": key}), timeout=120)
        if s == 503:
            return None
        if s != 200:
            raise OSError("manifest %s" % s)
        return json.loads(zlib.decompress(d))

    def block(self, key, row, off, n):
        s, d = self.req("GET", "/file?" + urllib.parse.urlencode({"k": key, "f": row[0], "o": off, "n": n}))
        if s != 200:
            raise LookupError("file %s" % s) if s in (404, 410) else OSError("file %s" % s)
        if len(d) != n:
            raise LookupError("the file changed on the first PC")
        return d

    def small(self, key, rows):
        s, d = self.req("POST", "/bundle", json.dumps({"k": key, "f": [r[0] for r in rows]}, ensure_ascii=False).encode())
        if s != 200:
            raise OSError("bundle %s" % s)
        return unpack_bundle(d)


CHUNK = 2 << 30                  # objects on the external disk are cut into 2 GB parts, so a FAT32 disk works too


class DiskSource:
    """هاردِ اکسترنالی که با `fill` پر شده: index.json + objects/<sha>.<n> (فایل‌های بزرگ) + small/<بخش>.pack (فایل‌های کوچک)."""

    def __init__(self, d):
        self.d = d
        self.ix = rj(os.path.join(d, "index.json"))
        if not self.ix:
            raise OSError("no index.json in " + d)
        self.where = "هاردِ اکسترنال (%s)" % os.path.splitdrive(d)[0]
        self.packs = {}
        self.lock = threading.Lock()

    def hello(self, timeout=0):
        self.ix = rj(os.path.join(self.d, "index.json")) or self.ix
        if not os.path.isfile(os.path.join(self.d, "index.json")):
            raise OSError("disk unplugged")
        return {"name": self.ix["name"], "version": 1, "comps": self.ix["comps"]}

    def manifest(self, key):
        p = os.path.join(self.d, "manifests", key.replace("/", "~") + ".json")
        m = rj(p)
        if m is None and not os.path.isdir(self.d):
            raise OSError("disk unplugged")
        return m

    def block(self, key, row, off, n):
        i, o = divmod(off, CHUNK)
        with open(os.path.join(self.d, "objects", "%s.%d" % (row[3], i)), "rb") as f:
            f.seek(o)
            d = f.read(n)
        if len(d) != n:
            raise OSError("short read from the disk")
        return d

    def small(self, key, rows):
        base = os.path.join(self.d, "small", key.replace("/", "~"))
        with self.lock:
            if key not in self.packs:
                self.packs[key] = rj(base + ".json") or {}
            ix = self.packs[key]
        with open(base + ".pack", "rb") as f:
            for r in rows:
                off, n, z = ix[r[3]]
                f.seek(off)
                b = f.read(n)
                yield r[0], zlib.decompress(b) if z else b


def fill(cfg, dest, say=print, stop=None, share=None):
    """همهٔ بخش‌ها را به ترتیبِ اهمیت روی هاردِ اکسترنال می‌ریزد. دوباره اجرا شود، فقط کم‌ها را می‌ریزد.

    جا که کم بیاید، بخش‌های آخرِ فهرست (چیزهای بزرگی که سیستمِ دوم شاید خودش دارد) جا می‌مانند و نامشان گفته می‌شود.
    """
    d = os.path.join(dest, "NM-Pair-Data")
    for s in ("objects", "small", "manifests"):
        os.makedirs(os.path.join(d, s), exist_ok=True)
    db = share.db if share else HashDB(os.path.join(HERE, "index.db"))
    done, left = [], []
    comps = components(cfg["roots"])
    total = 0
    for n, c in enumerate(comps):
        say({"state": "run", "msg": "در حالِ ریختنِ «%s» روی هارد" % c["fa"], "n": n, "of": len(comps), "done_bytes": total})
        man = full_manifest(c, db)
        big = [r for r in man if r[1] >= SMALL]
        lack = {r[3]: r for r in big if not all(os.path.isfile(os.path.join(d, "objects", "%s.%d" % (r[3], i))) and
                os.path.getsize(os.path.join(d, "objects", "%s.%d" % (r[3], i))) == min(CHUNK, r[1] - i * CHUNK) for i in range((r[1] + CHUNK - 1) // CHUNK))}
        small = [r for r in man if r[1] < SMALL]
        need = sum(r[1] for r in lack.values()) + sum(r[1] for r in small)
        if shutil.disk_usage(d).free < need + (300 << 20):
            left.append(c["fa"])
            continue
        for sha, r in lack.items():
            h, i = hashlib.sha256(), 0
            with open(lp(os.path.join(c["src"], r[0])), "rb") as f:
                pos = 0
                while pos < r[1]:
                    p = os.path.join(d, "objects", "%s.%d" % (sha, i))
                    with open(p + ".tmp", "wb") as o:
                        left_n = min(CHUNK, r[1] - pos)
                        while left_n:
                            b = f.read(min(BLOCK, left_n))
                            if not b:
                                raise EOFError(r[0])
                            h.update(b)
                            o.write(b)
                            left_n -= len(b)
                            pos += len(b)
                            total += len(b)
                            say({"state": "run", "msg": "در حالِ ریختنِ «%s» روی هارد" % c["fa"], "n": n, "of": len(comps), "done_bytes": total})
                            if stop and stop():
                                return done, left
                    os.replace(p + ".tmp", p)
                    i += 1
            if h.hexdigest() != sha:
                raise OSError("%s changed while it was copied - run again" % r[0])
        base = os.path.join(d, "small", c["key"].replace("/", "~"))
        ix, off = {}, 0
        with open(base + ".pack.tmp", "wb") as o:
            for r in small:
                if r[3] in ix:
                    continue
                with open(lp(os.path.join(c["src"], r[0])), "rb") as f:
                    b = f.read()
                z = zlib.compress(b, 1) if len(b) > 512 else b
                use = len(z) < len(b) * 0.92
                o.write(z if use else b)
                n2 = len(z if use else b)
                ix[r[3]] = [off, n2, use]
                off += n2
        os.replace(base + ".pack.tmp", base + ".pack")
        wj(base + ".json", ix)
        wj(os.path.join(d, "manifests", c["key"].replace("/", "~") + ".json"), man)
        done.append({k: c[k] for k in ("key", "fa", "dst", "prio", "mode")} | {"ready": True, "bytes": sum(r[1] for r in man), "files": len(man)})
        wj(os.path.join(d, "index.json"), {"name": cfg["name"], "at": time.time(), "comps": done})
    return done, left


def local_ips():
    """نشانی‌های IPv4 ِ این سیستم (با 169.254 ِ کابلِ مستقیم)."""
    try:
        r = {a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    except OSError:
        r = set()
    return [i for i in r if not i.startswith("127.")]


def find_first_pc(cfg, cert, say=None):
    """سیستمِ اول را در شبکه پیدا می‌کند: نشانی‌های قبلی، نامِ سیستم، پرسشِ همگانی روی هر کارتِ شبکه، و گشتنِ شبکهٔ خانه."""
    port, cand = cfg.get("port", PORT), []

    def push(h):
        if h and h not in cand:
            cand.append(h)

    for ip in local_ips() or ["0.0.0.0"]:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.bind((ip, 0))
            s.settimeout(1.5)
            for _ in range(2):
                s.sendto(b"NM-PAIR?", ("255.255.255.255", port))
            t = time.time()
            while time.time() - t < 1.5:
                d, a = s.recvfrom(64)
                if d == b"NM-PAIR!":
                    push(a[0])
        except OSError:
            pass
        finally:
            s.close()
    for h in cfg.get("hosts", []):
        push(h)
    push(cfg.get("name"))
    r = try_hosts(cand, cfg, cert)
    if r:
        return r
    nets = {i.rsplit(".", 1)[0] for i in local_ips() if not i.startswith(("169.254.", "100."))}
    ips = ["%s.%d" % (n, k) for n in nets for k in range(1, 255)]

    def probe(ip):
        try:
            socket.create_connection((ip, port), 0.6).close()
            return ip
        except OSError:
            return None
    with ThreadPoolExecutor(64) as ex:
        up = [i for i in ex.map(probe, ips) if i]
    return try_hosts(up, cfg, cert)


def try_hosts(hosts, cfg, cert):
    """اولین نشانی‌ای که گواهی و رمزش درست است."""
    for h in hosts:
        try:
            socket.create_connection((h, cfg.get("port", PORT)), 3).close()
            s = NetSource(h, cfg.get("port", PORT), cfg["token"], cert)
            if s.hello()["name"] == cfg["name"]:
                return s
        except (OSError, http.client.HTTPException, ValueError, KeyError):
            continue
    return None


def find_disk(extra=()):
    """پوشهٔ NM-Pair-Data کنارِ فایلِ راه‌انداز یا در ریشهٔ هر درایو."""
    def roots():
        yield from (x for x in extra if x)
        if IS_WIN:                              # removable and fixed disks only: a mapped network drive that is away would hang
            import ctypes
            yield from ("%s:\\" % c for c in "DEFGHIJKLMNOPQRSTUVWXYZ" if ctypes.windll.kernel32.GetDriveTypeW("%s:\\" % c) in (2, 3))
    for r in roots():
        d = os.path.join(r, "NM-Pair-Data")
        if os.path.isfile(os.path.join(d, "index.json")):
            try:
                return DiskSource(d)
            except OSError:
                continue
    return None


# ───────────────────────────────────────────── the second PC
class Clone:
    """کم‌ها را می‌آورد و سرِ جایشان می‌گذارد. roots = جای هر چیز در این سیستم (detect_roots)."""

    def __init__(self, cfg, roots, state_dir, sources, workers=4, stores=None, keep_free=None):
        self.cfg, self.roots, self.dir, self.find = cfg, roots, state_dir, sources
        self.workers, self.stores, self.keep = workers, stores, keep_free
        self.db = HashDB(os.path.join(state_dir, "local.db"))
        self.src = None
        self.rlock, self.slock = threading.Lock(), threading.Lock()
        self.total = self.done = 0
        self.speed, self.t0, self.b0 = 0.0, time.time(), 0
        self.comps, self.pending, self.errors = {}, [], []
        self.msg, self.state = "", "run"
        self.pool_by_size = None
        self.last_write = 0
        self.wait = 15                        # seconds between two looks while the first PC still makes its lists
        self.promised = {}                    # bytes already promised to the parts planned so far, per drive

    # ---- status for the window
    def say(self, msg=None, force=False):
        """وضعیت را برای پنجرهٔ فارسی می‌نویسد (حداکثر هر نیم ثانیه یک بار)."""
        now = time.time()
        with self.slock:
            if msg:
                self.msg = msg
            if not force and now - self.last_write < 0.5:
                return
            self.last_write = now
            if now - self.t0 >= 3:
                v = (self.done - self.b0) / (now - self.t0)
                self.speed = v if not self.speed else self.speed * 0.6 + v * 0.4
                self.t0, self.b0 = now, self.done
            left = max(0, self.total - self.done)
            st = {"state": self.state, "msg": self.msg, "route": self.src.where if self.src else "", "done_bytes": self.done,
                  "total_bytes": self.total, "speed": self.speed, "eta": left / self.speed if self.speed > 1000 else None,
                  "comps": [dict(key=k, **v) for k, v in self.comps.items()], "errors": self.errors[-20:], "at": now}
        wj(os.path.join(self.dir, "status.json"), st)

    def mark(self, key, **kw):
        with self.slock:
            self.comps.setdefault(key, {}).update(kw)

    # ---- the source, with patience
    def source(self):
        """منبع؛ اگر قطع باشد صبر می‌کند تا دوباره پیدا شود (برق، کابل یا هارد)."""
        with self.rlock:
            n = 0
            while self.src is None:
                if n:
                    self.say("سیستمِ اول پیدا نشد. روشن بودنِ آن و وصل بودنِ هر دو به یک مودم یا یک کابل را ببینید؛ یا هاردِ پرشده را وصل کنید. خودم دوباره می‌گردم.", True)
                    time.sleep(min(20, 4 * n))
                else:
                    self.say("در حالِ پیدا کردنِ سیستمِ اول…", True)
                self.src = self.find()
                n += 1
            return self.src

    def tries(self, fn):
        """fn(source) را با تلاشِ دوباره اجرا می‌کند؛ قطعی هیچ چیزی را از اول شروع نمی‌کند."""
        bad = 0
        while True:
            s = self.source()
            try:
                return fn(s)
            except LookupError:
                raise
            except NET_ERRORS as e:
                bad += 1
                time.sleep(min(10, bad))
                if bad >= 2:
                    with self.rlock:
                        if self.src is s:
                            self.src = None
                            self.say("ارتباط قطع شد؛ از همان‌جا ادامه می‌دهم…", True)
                self.note(e)

    def note(self, e):
        with open(os.path.join(self.dir, "clone.log"), "a", encoding="utf-8") as f:
            f.write("%s %s: %s\n" % (time.strftime("%F %T"), type(e).__name__, str(e)[:300]))

    def logline(self, t):
        with open(os.path.join(self.dir, "clone.log"), "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%F %T"), t))

    # ---- where it goes
    def path(self, dst):
        p = dst
        for k, v in self.roots.items():
            p = p.replace("{%s}" % k, v or "")
        return os.path.normpath(p)

    def room(self, path, need):
        """آیا need بایت روی درایوِ این مسیر جا می‌شود و حدِ خالی‌ماندن هم رعایت می‌شود؟"""
        dr = os.path.splitdrive(os.path.abspath(path))[0].upper()
        f = free(path) - self.promised.get(dr, 0)
        if self.keep is not None:
            return f - need >= self.keep
        if dr == os.environ.get("SystemDrive", "C:").upper():
            return f - need >= (KEEP_FREE_SYSTEM if need > (300 << 20) else 10 * GB)
        return f - need >= KEEP_FREE_OTHER

    def promise(self, path, n):
        dr = os.path.splitdrive(os.path.abspath(path))[0].upper()
        self.promised[dr] = self.promised.get(dr, 0) + n

    def other_store(self, need):
        """پوشهٔ انبار روی درایوی که بیشترین جا را دارد (یا None)."""
        c = self.stores
        if c is None:
            c = [r + "NM-Server-store" for r in fixed_drives()]
        c = [p for p in c if self.room(p, need)]
        return max(c, key=free) if c else None

    # ---- what is missing
    def local_big(self):
        """فایل‌های بزرگی که این سیستم از قبل دارد، بر پایهٔ اندازه؛ تا مدلِ تکراری دوباره گرفته نشود."""
        if self.pool_by_size is None:
            self.pool_by_size = {}
            self.say("در حالِ دیدنِ چیزهایی که همین سیستم از قبل دارد…", True)
            seen = set()
            for r in {self.roots.get("DATA"), self.roots.get("OLLAMA"), self.roots.get("COMFY"), *self.cfg.get("look_in", [])}:
                if not r or not os.path.isdir(r):
                    continue
                for rel, size, mt in listing({"src": r}):
                    if size >= SMALL:
                        p = os.path.join(r, rel)
                        rp = os.path.realpath(p)
                        if rp not in seen:
                            seen.add(rp)
                            self.pool_by_size.setdefault(size, []).append((rp, mt))
        return self.pool_by_size

    def twin(self, row):
        """فایلی در همین سیستم با همین محتوا (یا None)."""
        for p, mt in self.local_big().get(row[1], ()):
            m = re.search(r"sha256-([0-9a-f]{64})$", p)
            try:
                if (m.group(1) if m else self.db.sha(p, row[1], mt)) == row[3]:
                    return p
            except OSError:
                continue
        return None

    def same(self, path, row):
        """آیا path همین فایل است؟ (اندازه، بعد sha؛ نامِ blob خودش sha است)"""
        try:
            st = os.stat(lp(path))
        except OSError:
            return False
        if st.st_size != row[1]:
            return False
        if re.search(r"blobs[\\/]sha256-%s$" % row[3], path):
            return True
        try:
            return self.db.sha(path, st.st_size, int(st.st_mtime)) == row[3]
        except OSError:
            return False

    def plan(self, c, man):
        """برای یک بخش تصمیم می‌گیرد چه بیاید و کجا بنشیند. برمی‌گرداند: dict ِ برنامه یا None اگر کاری نیست."""
        dst = self.path(c["dst"])
        have = os.path.isdir(dst) and bool(os.listdir(dst))
        if c["mode"] == "ifmissing" and have:
            self.mark(c["key"], fa=c["fa"], state="have")
            return None
        real = os.path.realpath(dst) if os.path.isdir(dst) else dst
        miss, keepf = [], []
        for r in man:
            p = os.path.join(real, r[0])
            if not have:
                miss.append(r)
            elif c["mode"] == "keep":
                if not os.path.lexists(lp(p)):
                    miss.append(r)
            elif self.same(p, r):
                keepf.append(r)
            else:
                miss.append(r)
        if not miss:
            self.mark(c["key"], fa=c["fa"], state="have")
            return None
        whole = c["mode"] == "mirror" or not have            # built aside, then moved into place in one step
        need = sum(r[1] for r in miss)
        plan = dict(c=c, dst=dst, miss=miss, keep=keepf, whole=whole, need=need, link=None, over=None, have=have)
        if self.room(real, need):
            plan["real"] = real
            self.promise(real, need)
        else:
            st = self.other_store(need)
            if not st:
                self.mark(c["key"], fa=c["fa"], state="noroom", bytes=need)
                self.errors.append("برای «%s» جا نیست (%s لازم است)." % (c["fa"], human(need)))
                return None
            self.promise(st, need)
            if whole:
                plan["real"], plan["link"] = os.path.join(st, c["key"].replace("/", os.sep)), dst
                plan["keep"], plan["miss"] = [], miss + keepf
                plan["need"] = sum(r[1] for r in plan["miss"])
            else:
                plan["real"], plan["over"] = real, os.path.join(st, c["key"].replace("/", os.sep))
        self.mark(c["key"], fa=c["fa"], state="wait", bytes=plan["need"])
        self.total += plan["need"]
        return plan

    # ---- bringing it
    def run_plan(self, p):
        """یک بخش را می‌آورد. فایل‌های تازه مستقیم می‌نشینند؛ چیزی که جای فایلِ موجود را می‌گیرد کنارِ آن می‌ماند تا مرحلهٔ جابه‌جایی."""
        c, key = p["c"], p["c"]["key"]
        self.mark(key, state="run")
        if p["whole"]:
            base = os.path.join(os.path.dirname(p["real"]), ".pair-new", os.path.basename(p["real"]))
        else:
            base = p["real"]
        p["base"] = base
        os.makedirs(lp(base), exist_ok=True)
        jobs, swaps, small = [], [], []
        for r in p["keep"]:                                   # same content already here: a hard link, no copy, no transfer
            t = os.path.join(base, r[0])
            if p["whole"] and not os.path.exists(lp(t)):
                self.link_or_copy(os.path.join(os.path.realpath(p["dst"]), r[0]), t)
        for r in p["miss"]:
            final = os.path.join(base, r[0])
            t = final
            if not p["whole"] and os.path.lexists(lp(final)):
                t = final + ".pair-new"
                swaps.append((t, final))
            elif p["over"] and r[1] >= (256 << 20):
                t = os.path.join(p["over"], r[0])
                swaps.append((t, final, "link"))
            if self.got(t, r):
                self.add_done(r[1])
                continue
            os.makedirs(lp(os.path.dirname(t)), exist_ok=True)
            if r[1] < SMALL:
                small.append((r, t))
                continue
            tw = self.twin(r)
            if tw:
                self.link_or_copy(tw, t)
                self.add_done(r[1])
                continue
            jobs.append((r, t))
        lost = self.big_files(c, jobs) + self.small_files(c, small)
        if lost:                                              # changed on the first PC while we were reading: next round takes them
            self.logline("%s: %d files changed meanwhile, e.g. %s" % (key, len(lost), lost[0]))
            p["lost"] = lost
            if p["whole"] and len(lost) > max(3, len(p["miss"]) // 200):
                self.mark(key, state="again")
                return
        p["swaps"] = swaps
        if p["whole"] and not p["have"]:
            self.put_in_place(p)
            self.mark(key, state="done")
        elif p["whole"] or swaps:
            self.mark(key, state="ready")                     # exchanged later, while the node is stopped
            self.pending.append(p)
        else:
            self.mark(key, state="done")

    def got(self, t, r):
        """فایلِ نیمه‌راهِ دورِ قبل: اندازه درست و نشانهٔ نیمه‌کاره نیست ⇒ همان خوب است."""
        try:
            return os.path.getsize(lp(t)) == r[1] and not os.path.exists(lp(t + ".pair-map"))
        except OSError:
            return False

    def link_or_copy(self, a, b):
        os.makedirs(lp(os.path.dirname(b)), exist_ok=True)
        try:
            os.link(lp(a), lp(b))
        except OSError:
            shutil.copy2(lp(a), lp(b + ".pair-part"))
            os.replace(lp(b + ".pair-part"), lp(b))

    def add_done(self, n):
        with self.slock:
            self.done += n
        self.say()

    def small_files(self, c, rows):
        """فایل‌های کوچک، دسته‌دسته (هر دسته تا ۸ مگابایت یا ۴۰۰ فایل)."""
        packs, cur, n = [], [], 0
        for it in rows:
            cur.append(it)
            n += it[0][1]
            if n >= BLOCK or len(cur) >= 400:
                packs.append(cur)
                cur, n = [], 0
        if cur:
            packs.append(cur)
        lost = []

        def one(pack):
            to = {r[0]: (r, t) for r, t in pack}

            def get(s):
                return list(s.small(c["key"], [r for r, _ in pack]))
            for rel, data in self.tries(get):
                r, t = to[rel]
                if data is None or len(data) != r[1] or hashlib.sha256(data).hexdigest() != r[3]:
                    lost.append(rel)
                    continue
                with open(lp(t + ".pair-part"), "wb") as f:
                    f.write(data)
                os.replace(lp(t + ".pair-part"), lp(t))
                os.utime(lp(t), (r[2], r[2]))
                self.add_done(r[1])
        with ThreadPoolExecutor(self.workers) as ex:
            for f in [ex.submit(one, p) for p in packs]:
                f.result()
        return lost

    def big_files(self, c, jobs):
        """فایل‌های بزرگ، بلوک‌به‌بلوک و هم‌زمان؛ بعد sha256 ِ کلِ فایل. خراب بود ⇒ دوباره (تا ۳ بار)."""
        lost = []
        for r, t in jobs:
            for attempt in range(3):
                try:
                    self.one_big(c, r, t)
                    break
                except LookupError:
                    lost.append(r[0])
                    break
                except ValueError as e:                       # wrong checksum
                    self.note(e)
            else:
                lost.append(r[0])
        return lost

    def one_big(self, c, r, t):
        part, mp = t + ".pair-part", t + ".pair-map"
        n = (r[1] + BLOCK - 1) // BLOCK
        m = rj(lp(mp)) or {}
        have = set(m.get("b", [])) if m.get("sha") == r[3] and os.path.exists(lp(part)) else set()
        if not have:
            with open(lp(part), "wb") as f:
                f.truncate(r[1])
        self.add_done(sum(min(BLOCK, r[1] - i * BLOCK) for i in have))
        lock, last = threading.Lock(), [time.time()]

        def one(i):
            off = i * BLOCK
            ln = min(BLOCK, r[1] - off)
            d = self.tries(lambda s: s.block(c["key"], r, off, ln))
            with lock:
                f.seek(off)
                f.write(d)
                have.add(i)
                if time.time() - last[0] > 5:
                    f.flush()
                    os.fsync(f.fileno())
                    wj(mp, {"sha": r[3], "b": sorted(have)})
                    last[0] = time.time()
            self.add_done(ln)
        with open(lp(part), "r+b") as f:
            with ThreadPoolExecutor(self.workers) as ex:
                try:
                    for x in [ex.submit(one, i) for i in range(n) if i not in have]:
                        x.result()
                except BaseException:
                    ex.shutdown(wait=True, cancel_futures=True)
                    raise
            f.flush()
            os.fsync(f.fileno())
        if sha_file(part) != r[3]:
            with self.slock:
                self.done -= r[1]
            if os.path.exists(lp(mp)):
                os.remove(lp(mp))
            os.remove(lp(part))
            raise ValueError("checksum of %s is wrong, taking it again" % r[0])
        os.replace(lp(part), lp(t))
        if os.path.exists(lp(mp)):
            os.remove(lp(mp))
        os.utime(lp(t), (r[2], r[2]))
        self.db.put(t, r[1], r[2], r[3])

    # ---- into place
    def aside(self, path):
        """نسخهٔ قبلی را به «.pair-old» کنارِ خودش می‌برد (پاک نمی‌شود)."""
        d = os.path.join(os.path.dirname(path), ".pair-old")
        os.makedirs(d, exist_ok=True)
        q = os.path.join(d, "%s-%s" % (os.path.basename(path), datetime.datetime.now().strftime("%m%d-%H%M%S")))
        os.rename(lp(path), lp(q))
        return q

    def put_in_place(self, p):
        """پوشهٔ تازه را یکجا سرِ جایش می‌گذارد؛ قبلی کنار می‌رود. اگر روی درایوِ دیگر است، جایش junction می‌شود."""
        real, dst = p["real"], p["dst"]
        if os.path.lexists(real) and os.path.isdir(real) and os.listdir(real):
            self.aside(real)
        elif os.path.isdir(real):
            os.rmdir(real)
        os.makedirs(os.path.dirname(real), exist_ok=True)
        os.rename(lp(p["base"]), lp(real))
        if p["link"]:
            if os.path.lexists(dst):
                if is_link(dst):
                    os.rmdir(dst) if IS_WIN else os.unlink(dst)
                elif os.listdir(dst):
                    self.aside(dst)
                else:
                    os.rmdir(dst)
            junction(dst, real)

    def exchange(self):
        """چیزهایی را که جای نسخهٔ موجود را می‌گیرند عوض می‌کند (در این لحظه برنامهٔ پردازش خاموش است)."""
        rest = []
        for p in self.pending:
            try:
                if p["whole"]:
                    self.put_in_place(p)
                else:
                    for s in p["swaps"]:
                        if len(s) == 3:                        # a big file kept on the other drive
                            if os.path.lexists(lp(s[1])):
                                self.aside(s[1])
                            os.symlink(s[0], s[1])
                        elif os.path.exists(lp(s[0])):
                            self.aside(s[1])
                            os.replace(lp(s[0]), lp(s[1]))
                self.mark(p["c"]["key"], state="done")
            except OSError as e:
                self.note(e)
                rest.append(p)
                self.mark(p["c"]["key"], state="busy")
                self.errors.append("«%s» در حالِ استفاده بود و هنوز عوض نشد؛ خودکار دوباره امتحان می‌شود." % p["c"]["fa"])
        self.pending = rest
        self.say(force=True)

    def fetch_all(self):
        """همهٔ بخش‌ها: اول برنامه‌ریزی (حجمِ کل معلوم شود)، بعد آوردن؛ بخش‌هایی که هنوز آماده نشده‌اند در دورِ بعد."""
        finished = set()
        while True:
            hello = self.tries(lambda s: s.hello())
            plans, waiting = [], 0
            for c in sorted(hello["comps"], key=lambda c: (c["prio"], c["key"])):
                if c["key"] in finished or c["key"] in self.cfg.get("skip", []):
                    continue
                if not c.get("ready"):
                    waiting += 1
                    self.mark(c["key"], fa=c["fa"], state="prep")
                    continue
                self.say("در حالِ سنجیدنِ «%s»…" % c["fa"])
                man = self.tries(lambda s: s.manifest(c["key"]))
                if man is None:
                    waiting += 1
                    continue
                finished.add(c["key"])
                p = self.plan(c, man)
                if p:
                    plans.append(p)
                self.say()
            for p in plans:
                self.say("در حالِ آوردنِ «%s»" % p["c"]["fa"], True)
                self.run_plan(p)
            if not waiting:
                return
            if not plans:
                self.say("سیستمِ اول هنوز فهرستِ بخش‌های بعدی را آماده می‌کند…", True)
                time.sleep(self.wait)


def fixed_drives():
    """درایوهای ثابتِ NTFS (نه فلش و نه هاردِ اکسترنالِ در حالِ انتقال)."""
    if not IS_WIN:
        return []
    import ctypes
    k, out = ctypes.windll.kernel32, []
    for c in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        r = c + ":\\"
        if k.GetDriveTypeW(r) == 3:
            fs = ctypes.create_unicode_buffer(32)
            k.GetVolumeInformationW(r, None, 0, None, None, None, fs, 32)
            if fs.value.upper() == "NTFS" and not os.path.isdir(os.path.join(r, "NM-Pair-Data")):
                out.append(r)
    return out


# ───────────────────────────────────────────── this computer: what is already here
def task_command(name):
    """متنِ فرمانِ یک وظیفهٔ زمان‌بندی‌شده (یا رشتهٔ خالی)."""
    if not IS_WIN:
        return ""
    r = subprocess.run(["schtasks", "/query", "/tn", name, "/xml"], capture_output=True, creationflags=NOWIN)
    b = r.stdout
    t = b.decode("utf-16", "ignore") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("utf-8", "ignore")
    return t.replace("&quot;", '"').replace("&amp;", "&") if r.returncode == 0 else ""


def detect_roots(user_home, nm="C:\\NM-Server"):
    """جای هر چیز در این سیستم. اگر برنامهٔ پردازش از قبل نصب است همان‌جا می‌ماند و فقط به آن اضافه می‌شود.

    برمی‌گرداند (roots, info)؛ info: fresh = تازه‌نصب؛ code/data = جای واقعیِ برنامه و داده.
    """
    j = os.path.join
    info = {"fresh": True, "code": j(nm, "node"), "data": j(nm, "node-data")}
    m = re.search(r'"?([A-Za-z]:\\[^"<>]*?)\\START\.bat"?', task_command("NM-Node"))
    code = m.group(1) if m else None
    data = None
    for f in ([j(code, "nm-data.txt")] if code else []) + [j(user_home, "AppData", "Local", "NMarketing", "data-root.txt")]:
        try:
            v = open(f, encoding="utf-8-sig").read().strip().splitlines()[0].strip()
            v = v if os.path.isabs(v) else os.path.normpath(j(os.path.dirname(f), v))
            if os.path.isdir(v):
                data = v
                break
        except (OSError, IndexError):
            pass
    for d in (data, j(nm, "node-data"), j(user_home, "NMarketing-data")):
        if d and os.path.isfile(j(d, "node.json")):
            info.update(fresh=False, data=os.path.realpath(d))
            break
    if code and os.path.isfile(j(code, "agent.py")):
        info["code"] = os.path.realpath(code)
    env = {}
    for k, v in re.findall(r'(?im)^\s*set\s+"?([A-Z_]+)=([^"\r\n]*)', _text(j(info["code"], "START-local.bat"))):
        env[k.upper()] = v.strip()
    comfy = None
    svc = _text(j(info["data"], "services.json")).replace("\\\\", "\\")
    cand = [env.get("NM_COMFYUI_DIR"), os.path.dirname(env.get("NM_COMFY_DIR") or "")] + \
        re.findall(r'([A-Za-z]:\\[^"<>|]*?ComfyUI_windows_portable)', svc) + ["C:\\ComfyUI"]
    for d in cand + _find_comfy(user_home):
        if d and os.path.isfile(j(d, "ComfyUI", "main.py")):
            comfy = os.path.realpath(d)
            break
    info["comfy_here"] = bool(comfy)
    oll = env.get("OLLAMA_MODELS") or os.environ.get("OLLAMA_MODELS")
    home = j(user_home, ".ollama", "models")
    if not oll or not os.path.isdir(oll):
        oll = home if os.path.isdir(j(home, "blobs")) else j(nm, "ollama-models")
    info["ollama_own"] = os.path.normcase(oll) != os.path.normcase(home)
    if not comfy:
        big = max(fixed_drives() or ["C:\\"], key=free)
        comfy = j(big, "NM-Server-store", "ComfyUI_windows_portable")
    roots = {"NM": nm, "DATA": j(nm, "node-data"), "COMFY": comfy, "OLLAMA": oll,
             "OLLAPP": j(user_home, "AppData", "Local", "Programs", "Ollama"), "PF": os.environ.get("ProgramFiles", "C:\\Program Files")}
    return roots, info


def _text(p):
    try:
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _find_comfy(home):
    """پوشهٔ ComfyUI_windows_portable در جاهای معمول (تا سه پوشه پایین‌تر)."""
    out = []
    for base in [os.path.join(home, "Desktop"), os.path.join(home, "Downloads")] + fixed_drives():
        for depth in range(3):
            import glob
            out += glob.glob(os.path.join(base, *["*"] * depth, "ComfyUI_windows_portable"))
    return out


def standard_paths(info, nm="C:\\NM-Server"):
    """اگر برنامه یا داده جای دیگری است، مسیرِ استاندارد C:\\NM-Server\\node و node-data به آن اشاره می‌کند (junction).

    چرا: محیط‌های پایتون و اسکریپت‌های سیستمِ اول با همین مسیرها ساخته شده‌اند؛ با این کار بی‌تغییر کار می‌کنند.
    """
    for name, real in (("node-data", info["data"]), ("node", info["code"])):
        p = os.path.join(nm, name)
        if os.path.normcase(os.path.abspath(real)) != os.path.normcase(p) and os.path.isdir(real) and not os.path.lexists(p):
            junction(p, real)


# ───────────────────────────────────────────── commands
def ps1(name, args, log):
    """یک اسکریپتِ همراه را پنهان اجرا می‌کند و خط‌های «OK|…» و «NO|…» را برمی‌گرداند."""
    a = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, name)] + args
    r = subprocess.run(a, capture_output=True, creationflags=NOWIN)
    t = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    with open(log, "a", encoding="utf-8") as f:
        f.write(t + "\n")
    return [ln.strip().split("|", 2) for ln in t.splitlines() if re.match(r"\s*(OK|NO)\|", ln)]


def cmd_clone(a, quiet=False):
    """سیستمِ دوم: آوردن + جابه‌جایی + راه‌اندازی. با قطعِ برق، وظیفهٔ NM-Pair-Clone بعد از روشن شدن ادامه‌اش می‌دهد."""
    cfg = rj(os.path.join(HERE, "pair.json"))
    user = rj(os.path.join(HERE, "user.json")) or {"user": os.environ.get("USERNAME"), "home": os.path.expanduser("~"), "kit": ""}
    if os.environ.get("COMPUTERNAME", "").upper() == cfg["name"].upper():
        print("this is the first PC")
        return 2
    roots, info = detect_roots(user["home"])
    standard_paths(info)
    cert = os.path.join(HERE, "cert.pem")
    c = Clone(cfg, roots, HERE, lambda: find_disk([user.get("kit")]) or find_first_pc(cfg, cert))
    if quiet:                                                   # nightly: nobody waits for it, so it gives up when the first PC is not there
        c.src = find_first_pc(cfg, cert)
        if not c.src:
            return 0
    wj(os.path.join(HERE, "roots.json"), {"roots": roots, "info": info})
    c.logline("start roots=%s info=%s" % (roots, info))
    c.fetch_all()
    log = os.path.join(HERE, "activate.log")
    args = ["-User", user["user"], "-UserHome", user["home"], "-Code", os.path.join(roots["NM"], "node"), "-Data", roots["DATA"],
            "-Comfy", roots["COMFY"], "-Ollama", roots["OLLAMA"], "-OllamaOwn", str(int(info["ollama_own"])), "-Fresh", str(int(info["fresh"]))]
    if not quiet or c.pending:
        c.say("در حالِ جابه‌جاییِ نسخه‌ها؛ برنامهٔ پردازش چند لحظه می‌ایستد…", True)
        ps1("activate.ps1", ["-Phase", "stop"] + args, log)
        c.exchange()
    c.say("در حالِ راه‌اندازیِ برنامه‌ها…", True)
    res = ps1("activate.ps1", ["-Phase", "sync" if quiet else "start"] + args, log)
    for s, _, t in [x + [""] * (3 - len(x)) for x in res]:
        c.comps["step:" + t] = {"fa": t, "state": "done" if s == "OK" else "fail"}
        if s != "OK":
            c.errors.append(t)
    c.state = "done" if not c.errors else "done-notes"
    c.say("تمام شد. این سیستم آماده است و از همین حالا کار می‌گیرد." if not c.errors else
          "کار تمام شد، ولی چند مورد مانده که پایین نوشته شده است.", True)
    wj(os.path.join(HERE, "last.json"), {"at": time.time(), "errors": c.errors})
    return 0


def cmd_fill(a):
    """سیستمِ اول: پر کردنِ هاردِ اکسترنال (وضعیت در fill-status.json برای پنجره)."""
    cfg = rj(os.path.join(HERE, "pair.json"))
    last = [0.0]

    def say(d):
        if time.time() - last[0] > 0.7:
            last[0] = time.time()
            wj(os.path.join(HERE, "fill-status.json"), d)
    try:
        done, left = fill(cfg, a.dir, say)
        m = "هارد آماده است. آن را با همین فایل به سیستمِ دوم ببرید." + (" این‌ها جا نشد: " + "، ".join(left) if left else "")
        wj(os.path.join(HERE, "fill-status.json"), {"state": "done", "msg": m, "done_bytes": sum(c["bytes"] for c in done), "left": left})
    except Exception as e:
        wj(os.path.join(HERE, "fill-status.json"), {"state": "error", "msg": "ریختن روی هارد نیمه‌کاره ماند: %s. دوباره بزنید؛ از همان‌جا ادامه می‌دهد." % e})
        raise


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("serve")
    s.add_parser("clone")
    s.add_parser("sync")
    s.add_parser("find")
    s.add_parser("roots")
    x = s.add_parser("fill")
    x.add_argument("dir")
    a = p.parse_args()
    if a.cmd == "serve":
        cfg = rj(os.path.join(HERE, "pair.json"))
        Share(cfg, HERE).serve(cfg.get("port", PORT))
    elif a.cmd == "fill":
        cmd_fill(a)
    elif a.cmd == "find":
        r = find_first_pc(rj(os.path.join(HERE, "pair.json")), os.path.join(HERE, "cert.pem"))
        print(r.where if r else "not found")
    elif a.cmd == "roots":
        u = rj(os.path.join(HERE, "user.json")) or {"home": os.path.expanduser("~")}
        print(json.dumps(detect_roots(u["home"]), ensure_ascii=False, indent=1))
    else:
        try:
            sys.exit(cmd_clone(a, quiet=a.cmd == "sync"))
        except Exception as e:
            import traceback
            with open(os.path.join(HERE, "clone.log"), "a", encoding="utf-8") as f:
                f.write(traceback.format_exc())
            st = rj(os.path.join(HERE, "status.json")) or {}
            st.update(state="error", msg="کار متوقف شد: %s. فایلِ راه‌انداز را دوباره بزنید؛ از همان‌جا ادامه می‌دهد." % str(e)[:200])
            wj(os.path.join(HERE, "status.json"), st)
            sys.exit(1)


if __name__ == "__main__":
    main()
