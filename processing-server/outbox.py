#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صندوقِ خروجی: نتیجهٔ تمام‌شده هرگز به‌خاطرِ در دسترس نبودنِ لحظه‌ایِ سایت گم نمی‌شود.

A result that is finished is never lost because the site was briefly unreachable (agent 2.11). Python 3.8+ stdlib only.

The log the owner pasted (11/11 10:52): `WARNING: site unreachable (...) [WinError 10060] - retrying in 5s` and
`[log shipping failed: site unreachable ...]`. Before 2.11 the agent asked again for about five minutes and then dropped the
finished job (the site put it back in the queue after the lease and the work was done twice). Now:

  * the outputs of a finished job and its report are first put in <data>/outbox/<uid>/ (a move on the same drive - instant);
  * `Outbox.deliver()` sends them: small files in the multipart upload, big ones in resumable 8 MB chunks (PUT ...?offset=N, the
    site says how much it already has, so a break continues from there), then the `finish` call. What reached the site is
    remembered in manifest.json, so a second try never repeats a finished file;
  * if the site is unreachable the result simply stays in the outbox and a background `Flusher` retries with growing waits
    (15 s -> 5 min) until it is delivered; the site accepts the result of a job it had put back in the queue as long as nobody
    else took it (apps.compute.api, `last_node_name`);
  * a refusal (the job belongs to somebody else now, HTTP 4xx) removes the entry with a log line - never an endless retry;
  * log lines that could not be shipped are spooled to <data>/logs/unsent.jsonl and shipped first when the link is back.

`Connectivity` turns a flood of "site unreachable ... retrying" lines into one line when the link drops, a reminder every
minute and one line when it returns (with how long it was down); its waits grow 5 -> 60 s with a little jitter.
"""
import hashlib
import json
import os
import random
import shutil
import threading
import time
import urllib.parse

try:
    import packing
except ImportError:                      # نیمه‌به‌روز: بی بسته‌بندی، مثلِ قبل
    packing = None

VERSION = "1.0"
SMALL_FILE = 4 << 20                      # up to here a file travels in the multipart upload, above it in resumable chunks
CHUNK = 4 << 20
#: کندترین خطی که هنوز ارسالش را صبر می‌کنیم (بایت در ثانیه)؛ کندتر از این یعنی خط قطع است و فایل باید از نو فرستاده شود
SLOWEST = 30_000
#: کوچک‌ترین تکه برای خطی که پشتِ هم قطع می‌شود؛ و این‌که یک ارسال چند قطعیِ پشتِ هم را همان‌جا تاب می‌آورد
SMALLEST = 64 << 10
BREAKS = 6
KEEP_S = 3 * 86400                        # an undeliverable entry is dropped after three days
FLUSH_WAITS = (15, 30, 60, 120, 300)
SPOOL_MAX_LINES = 2000


def _jwrite(path, obj):
    """JSON را اتمیک (ابتدا .tmp، سپس جایگزینی) در path می‌نویسد.

    ورودی: path, obj.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    """
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False)
    os.replace(tmp, path)


def _jread(path, default=None):
    """JSON فایل را می‌خواند؛ نبود یا خرابی ⇒ default.

    ورودی: path, default=None؛ خروجی: default | json.load(…).
    """
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def sha256_file(path, chunk=1 << 20):
    """هشِ SHA-256 فایل را (تکه‌تکه) برمی‌گرداند.

    ورودی: path, chunk=1 << 20؛ خروجی: h.hexdigest(…).
    """
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def send_timeout(size):
    """مهلتِ یک ارسال از روی حجمش: یک دقیقه به‌اضافهٔ زمانِ کندترین خطِ پذیرفتنی. ورودی: حجم (بایت)؛ خروجی: ثانیه.

    چرا: مهلتِ ثابتِ ۳۰ دقیقه‌ای. وای‌فای وسطِ ارسال قطع شد، سایت فایل را گرفته بود ولی جوابش نرسید و عامل با خطِ سالم هم منتظرِ همان جواب ماند (۱۴۰۵/۱۰/۰۶)."""
    return 60 + int(size) // SLOWEST


class Pace:
    """اندازهٔ تکه‌ای که همین خط از پسش برمی‌آید: هر قطعی یک‌چهارم، هر رسیدنِ کامل دو برابر (همتای InstAI ``remote/agent.Pace``).

    ۱۴۰۵/۱۰/۰۹: خطی که ۴۰٪ بسته‌هایش گم می‌شد صدای ۳۰۰ کیلوبایتی را نُه بار از اول فرستاد و هیچ‌وقت نرساند؛ تکهٔ ۶۴ کیلوبایتی
    از همان خط رد می‌شود و تکه‌ای که رسیده دوباره فرستاده نمی‌شود."""

    def __init__(self):
        """با تکهٔ بزرگ شروع می‌شود؛ خطِ سالم هیچ فرقی نمی‌بیند."""
        self.size = CHUNK
        self.weak = False
        self.rate = 0.0

    def good(self, sent, seconds=0.0):
        """این تکه رسید. ورودی: چند بایت بود و چند ثانیه طول کشید."""
        if seconds > 0 and sent >= 32768:
            now = sent / seconds
            self.rate = now if not self.rate else 0.5 * self.rate + 0.5 * now
        if sent >= self.size:
            self.size = min(CHUNK, self.size * 2)
        if self.size >= CHUNK:
            self.weak = False

    @property
    def slow(self):
        """خط تنگ است (قطع می‌شود یا کمتر از ``packing.SLOW_RATE`` می‌برد)؟ آن‌وقت عکس کوچک‌شده می‌رود."""
        return self.weak or bool(packing and 0 < self.rate < packing.SLOW_RATE)

    def bad(self):
        """خط وسطِ ارسال قطع شد."""
        self.weak = True
        self.size = max(min(SMALLEST, CHUNK), self.size // 4)

    def timeout(self, size):
        """مهلتِ یک تکه: کوتاه برای تکهٔ کوچک، تا قطعیِ بی‌صدا زود فهمیده شود. خروجی: ثانیه."""
        return min(send_timeout(size), 20 + int(size) // 3000)


class Connectivity:
    """The state of the link to the site: when it dropped, how long to wait, when to say something."""

    def __init__(self, now=time.time, rnd=random.random):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: now=time.time, rnd=random.random.
        """
        self.now = now
        self.rnd = rnd
        self.down_since = None
        self.fails = 0
        self.last_said = 0.0
        self.last_error = ""

    def fail(self, err):
        """Returns (seconds to wait, message or None). The message is for the log: the first failure, then once a minute."""
        t = self.now()
        self.fails += 1
        self.last_error = str(err)[:200]
        if self.down_since is None:
            self.down_since = t
        wait = min(60.0, 5.0 * (2 ** min(self.fails - 1, 4)))
        wait *= 0.85 + 0.3 * self.rnd()
        msg = None
        if self.fails == 1:
            msg = "the site is unreachable (%s) - the node keeps working and retries (next try in %ds)" % (self.last_error, wait)
            self.last_said = t
        elif t - self.last_said >= 60:
            msg = "the site is still unreachable after %d min (%s) - retrying every %ds" % (
                int((t - self.down_since) // 60), self.last_error, wait)
            self.last_said = t
        return wait, msg

    def ok(self):
        """Call after any success. Returns how many seconds the link was down (None if it was not)."""
        if self.down_since is None:
            return None
        down = self.now() - self.down_since
        self.down_since, self.fails, self.last_said = None, 0, 0.0
        return down

    @property
    def offline(self):
        """ویژگیِ محاسبه‌شدهٔ «offline» (بدونِ پرانتز خوانده می‌شود)

        خروجی: bool.
        """
        return self.down_since is not None


class LogSpool:
    """Warning/error lines that could not be shipped wait in a file (they survive a restart) and go first next time."""

    def __init__(self, path, max_lines=SPOOL_MAX_LINES):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: path, max_lines=SPOOL_MAX_LINES.
        """
        self.path = path
        self.max_lines = max_lines
        self.lock = threading.Lock()

    def add(self, lines):
        """افزودن (متدِ «add»)

        ورودی: lines.
        اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
        فراخوانی می‌کند: self.read_all.
        """
        if not lines:
            return
        with self.lock:
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                old = self.read_all()
                allv = (old + list(lines))[-self.max_lines:]
                tmp = self.path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    for ln in allv:
                        fh.write(json.dumps(ln, ensure_ascii=False) + "\n")
                os.replace(tmp, self.path)
            except OSError:
                pass

    def read_all(self):
        """خواندنِ «all»

        خروجی: out.
        """
        out = []
        try:
            with open(self.path, encoding="utf-8") as fh:
                for ln in fh:
                    try:
                        out.append(json.loads(ln))
                    except ValueError:
                        continue
        except OSError:
            pass
        return out

    def drain(self, send, batch=100):
        """Send the spooled lines with send(list) (raises when the site is unreachable); returns how many were shipped."""
        with self.lock:
            lines = self.read_all()
        if not lines:
            return 0
        sent = 0
        while sent < len(lines):
            send(lines[sent:sent + batch])
            sent += batch
        with self.lock:
            now_lines = self.read_all()
            rest = now_lines[len(lines):] if len(now_lines) >= len(lines) else []
            try:
                if rest:
                    tmp = self.path + ".tmp"
                    with open(tmp, "w", encoding="utf-8") as fh:
                        for ln in rest:
                            fh.write(json.dumps(ln, ensure_ascii=False) + "\n")
                    os.replace(tmp, self.path)
                else:
                    os.remove(self.path)
            except OSError:
                pass
        return len(lines)


class Delivered(Exception):
    """استثناءِ «Delivered»"""
    pass


class Outbox:
    """<root>/<uid>/manifest.json + outputs/. `agent` supplies SiteError, JobLost, log, warn (a module or a stand-in)."""

    def __init__(self, root, agent):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: root, agent.
        """
        self.root = root
        self.agent = agent
        self.lock = threading.Lock()
        self.busy = set()
        self.pace = Pace()
        self.known = packing.Known(os.path.join(os.path.dirname(os.path.abspath(root)), "known")) if packing else None      # what this PC made or got
        self.sleep = time.sleep

    # ---- writing
    def entry_dir(self, uid):
        """پوشهٔ ورودیِ صندوقِ خروجی برای شناسهٔ uid.

        ورودی: uid؛ خروجی: os.path.join(…).
        """
        return os.path.join(self.root, uid)

    def stash(self, uid, kind, ok, error, meta, outputs_dir=None):
        """Put the end of a job in the outbox (moves `outputs_dir` in). Returns the entry folder."""
        d = self.entry_dir(uid)
        os.makedirs(d, exist_ok=True)
        files = []
        out = os.path.join(d, "outputs")
        if outputs_dir and os.path.isdir(outputs_dir):
            if os.path.isdir(out):
                shutil.rmtree(out, ignore_errors=True)
            try:
                os.replace(outputs_dir, out)
            except OSError:
                shutil.copytree(outputs_dir, out)
            for name in sorted(os.listdir(out)):
                p = os.path.join(out, name)
                if os.path.isfile(p):
                    files.append({"name": name, "size": os.path.getsize(p)})
        _jwrite(os.path.join(d, "manifest.json"), {"uid": uid, "kind": kind, "ok": bool(ok), "error": error or "", "meta": meta or {},
                                                   "files": files, "uploaded": [], "created": time.time(), "tries": 0})
        return d

    def pending(self):
        """ورودی‌های ارسال‌نشدهٔ صندوقِ خروجی را (مرتب) برمی‌گرداند؛ خطا ⇒ خالی.

        خروجی: list.
        """
        try:
            names = sorted(os.listdir(self.root))
        except OSError:
            return []
        return [n for n in names if os.path.isfile(os.path.join(self.root, n, "manifest.json"))]

    def count(self):
        """شمارش (متدِ «count»)

        خروجی: len(…).
        فراخوانی می‌کند: self.pending.
        """
        return len(self.pending())

    def has(self, uid):
        """آیا نتیجهٔ تمام‌شدهٔ این کار همین‌جاست و فقط فرستادنش مانده؟ (چنین کاری هرگز دوباره ساخته نمی‌شود)

        ورودی: uid؛ خروجی: bool.
        """
        return bool(uid) and bool((_jread(os.path.join(self.entry_dir(uid), "manifest.json")) or {}).get("ok"))

    def _left(self, uid):
        """چند بایت از این نتیجه هنوز نرفته: نتیجهٔ کوچک (متن، صدا) پشتِ فیلمِ بزرگ نمی‌ماند.

        ورودی: uid؛ خروجی: int.
        """
        m = _jread(os.path.join(self.entry_dir(uid), "manifest.json")) or {}
        gone = set(m.get("uploaded") or [])
        return sum(int(f.get("size") or 0) for f in m.get("files") or [] if f.get("name") not in gone)

    # ---- sending
    def _upload_chunks(self, site, uid, name, path, say=None, breaks=1):
        """فایلِ خروجی را تکه‌تکه با sha256 به سرور می‌فرستد (HTTP) و بعد از هر قطعی از همان‌جا که سایت دارد ادامه می‌دهد.

        ورودی: site, uid, name, path, say=None, breaks=1 (چندمین قطعیِ پشتِ هم کار را به دورِ بعد می‌سپارد؛ هر تکهٔ رسیده از نو می‌شمارد).
        اثر جانبی: درخواستِ شبکه (HTTP).
        فراخوانی می‌کند: sha256_file.
        فراخوانی‌شده از: متدهای همین کلاس: deliver.
        """
        base = "/api/v1/compute/jobs/%s/chunks/%s/" % (uid, urllib.parse.quote(name))
        whole, own = os.path.getsize(path), path
        path, packed = self._packed(site, base, path)
        total = os.path.getsize(path)
        sha = sha256_file(path)
        offset, broken, spoke = None, 0, False
        with open(path, "rb") as fh:
            while True:
                try:
                    if offset is None:                     # at the start and after every break: what has really arrived?
                        r = site.get_json(base, timeout=30) or {}
                        spoke = True
                        if r.get("complete") and (packed or int(r.get("final_size") or 0) == whole):
                            return                         # everything had arrived, only the answer was lost
                        offset = int(r.get("size") or 0)
                        offset = offset if 0 <= offset <= total else 0
                    fh.seek(offset)
                    chunk = fh.read(self.pace.size)
                    q = urllib.parse.urlencode(dict({"offset": offset, "total": total, "sha256": sha}, **({"pack": packed} if packed else {})))
                    t0 = time.monotonic()
                    r = site._req("PUT", base + "?" + q, chunk, {"Content-Type": "application/octet-stream"}, timeout=self.pace.timeout(len(chunk)))
                except self.agent.JobLost:
                    raise
                except self.agent.SiteError as e:
                    if "HTTP 409" in str(e):               # the site has a different amount: ask again and continue from there
                        offset = None
                        continue
                    if "HTTP 422" in str(e):               # checksum: the site threw the part away, start again
                        offset = 0
                        continue
                    if "HTTP " in str(e):
                        raise
                    self.pace.bad()
                    broken, offset = broken + 1, None
                    if broken >= breaks or not spoke:      # not one answer yet: the line is down, not weak
                        raise
                    self.sleep(min(20, 2 * broken))
                    continue
                broken = 0
                self.pace.good(len(chunk), time.monotonic() - t0)
                offset = int((r or {}).get("size") or offset + len(chunk))
                if say:
                    say("upload %s %d%%" % (name, int(100 * offset / max(1, total))))
                if (r or {}).get("complete") or offset >= total:
                    if not packed or (r or {}).get("sha256"):
                        self._keep(own, r["sha256"] if packed else None)
                    return

    def _keep(self, path, sha=None):
        """نسخه‌ای از نتیجهٔ رسیده را نگه می‌دارد، چون ورودیِ کارِ بعدی خیلی وقت‌ها همین است (عکس ⇐ کلیپ). ``sha``: چکیدهٔ نسخهٔ سایت."""
        if self.known and os.path.getsize(path) >= packing.MIN_BYTES:
            self.known.keep(path, sha)

    def _packed(self, site, base, path):
        """روی خطِ تنگ عکسِ PNG را کوچک می‌کند، اگر سایت بلد است دوباره بازش کند (``packs`` در جوابِ «چقدر رسیده؟»).

        ورودی: سایت، نشانیِ خروجی، فایل؛ خروجی: (فایلی که باید برود، نامِ بسته‌بندی یا ''). فایلِ کوچک کنارِ نتیجه می‌ماند تا بعد از قطعی همان ادامه یابد."""
        if packing is None or not self.pace.slow or not path.lower().endswith(".png"):
            return path, ""
        small = os.path.join(os.path.dirname(os.path.dirname(path)), "packed", os.path.basename(path) + "." + packing.KIND)
        if not os.path.isfile(small):
            if packing.KIND not in ((site.get_json(base, timeout=30) or {}).get("packs") or []):
                return path, ""
            os.makedirs(os.path.dirname(small), exist_ok=True)
            if not packing.pack(path, small):
                return path, ""
        return small, packing.KIND

    def deliver(self, site, uid, say=None):
        """Try to send one entry. Returns 'done' | 'retry' | 'dropped' | 'wait' (2.47: HTTP 507, the site's disk is full - kept,
        the next entries are still tried) | 'busy' (another thread is sending it right now). Never raises for network trouble."""
        a = self.agent
        with self.lock:
            if uid in self.busy:
                return "busy"
            self.busy.add(uid)
        try:
            d = self.entry_dir(uid)
            mpath = os.path.join(d, "manifest.json")
            m = _jread(mpath)
            if not m:
                shutil.rmtree(d, ignore_errors=True)
                return "dropped"
            if time.time() - m.get("created", time.time()) > KEEP_S:
                a.warn("outbox: the result of job %s could not be delivered for 3 days - dropped" % uid[:8])
                shutil.rmtree(d, ignore_errors=True)
                return "dropped"
            m["tries"] = m.get("tries", 0) + 1
            try:
                uploaded = set(m.get("uploaded") or [])
                # بارِ اول روی خطِ سالم فایلِ کوچک یک‌جا می‌رود؛ خطی که قطع می‌شود همه را تکه‌تکه می‌گیرد
                whole = SMALL_FILE if m["tries"] == 1 and not self.pace.slow else 0
                small = [f for f in m.get("files", []) if f["name"] not in uploaded and f["size"] <= whole]
                big = [f for f in m.get("files", []) if f["name"] not in uploaded and f["size"] > whole]
                for i in range(0, len(small), 4):
                    batch = small[i:i + 4]
                    files = {}
                    for f in batch:
                        with open(os.path.join(d, "outputs", f["name"]), "rb") as fh:
                            files["file_" + f["name"]] = (f["name"], fh.read())
                    t0, weight = time.monotonic(), sum(f["size"] for f in batch)
                    site.upload("/api/v1/compute/jobs/%s/upload/" % uid, files, timeout=send_timeout(weight), attempts=1)
                    self.pace.good(weight, time.monotonic() - t0)
                    for f in batch:
                        self._keep(os.path.join(d, "outputs", f["name"]))
                    uploaded.update(f["name"] for f in batch)
                    m["uploaded"] = sorted(uploaded)
                    _jwrite(mpath, m)
                for f in big:
                    # بارِ اول در نخِ خودِ کار است: زود کنار می‌رود تا کارِ بعدی شروع شود؛ دورهای بعد در پس‌زمینه است و صبر می‌کند
                    self._upload_chunks(site, uid, f["name"], os.path.join(d, "outputs", f["name"]), say, breaks=1 if m["tries"] == 1 else BREAKS)
                    uploaded.add(f["name"])
                    m["uploaded"] = sorted(uploaded)
                    _jwrite(mpath, m)
                site.post("/api/v1/compute/jobs/%s/finish/" % uid,
                          {"ok": m["ok"], "error": (m.get("error") or "")[:4000], "meta": m.get("meta") or {}}, timeout=120)
            except a.JobLost:
                a.warn("outbox: job %s belongs to another attempt now - its result is dropped" % uid[:8])
                shutil.rmtree(d, ignore_errors=True)
                return "dropped"
            except a.SiteError as e:
                text = str(e)
                if "rejected the node token" in text:
                    _jwrite(mpath, m)
                    return "retry"
                if "HTTP 507" in text:
                    # 2.47: the SITE's disk is full - the site keeps the job queued without an attempt; keep the result here and
                    # go on with the other entries (this one is not a dead line) | دیسکِ سایت پر است: نتیجه نگه داشته می‌شود
                    _jwrite(mpath, m)
                    return "wait"
                if "HTTP 4" in text and "HTTP 409" not in text and "HTTP 429" not in text:
                    a.warn("outbox: the site refused the result of job %s (%s) - dropped" % (uid[:8], text[:160]))
                    shutil.rmtree(d, ignore_errors=True)
                    return "dropped"
                if "HTTP " not in text:
                    self.pace.bad()
                _jwrite(mpath, m)
                return "retry"
            except OSError as e:                    # a file vanished: report what we can
                a.warn("outbox: job %s: %s" % (uid[:8], e))
                _jwrite(mpath, m)
                return "retry"
            shutil.rmtree(d, ignore_errors=True)
            a.log("outbox: the result of job %s was delivered (try %d)" % (uid[:8], m["tries"]))
            return "done"
        finally:
            with self.lock:
                self.busy.discard(uid)

    def flush(self, site, say=None):
        """Deliver everything; returns (done, left). Stops at the first 'retry' (the link is probably down)."""
        done = 0
        for uid in sorted(self.pending(), key=self._left):
            r = self.deliver(site, uid, say)
            if r == "retry":
                break
            if r in ("wait", "busy"):
                continue                    # 2.47: the site's disk is full for this one; the others still go. busy: another thread is on it
            done += 1
        return done, self.count()


class Flusher(threading.Thread):
    """Background thread: delivers the outbox and the spooled log lines whenever there is something and the site answers."""

    def __init__(self, outbox, site, conn=None, spool=None, ship_logs=None, sleep=time.sleep):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: outbox, site, conn=None, spool=None, ship_logs=None, sleep=time.sleep.
        """
        super().__init__(daemon=True, name="outbox-flusher")
        self.outbox, self.site, self.conn = outbox, site, conn or Connectivity()
        self.spool, self.ship_logs = spool, ship_logs
        self.stop_flag = threading.Event()
        self.wake = threading.Event()          # poked when the site answers again: deliver now, do not wait out the backoff
        self.step = 0
        self.sleep = sleep

    def once(self):
        """One pass; returns seconds until the next one."""
        did = False
        if self.outbox.count():
            done, left = self.outbox.flush(self.site)
            did = True
            if left:
                if left <= len(self.outbox.busy):       # فقط آن که همین حالا نخِ دیگری می‌فرستد مانده: صبرِ بلند لازم نیست
                    return FLUSH_WAITS[0]
                self.step = min(self.step + 1, len(FLUSH_WAITS) - 1)
                return FLUSH_WAITS[self.step]
            self.step = 0
        if self.spool is not None and self.ship_logs is not None and self.spool.read_all():
            try:
                self.spool.drain(self.ship_logs)
                did = True
            except Exception:  # noqa: BLE001 - still offline
                self.step = min(self.step + 1, len(FLUSH_WAITS) - 1)
                return FLUSH_WAITS[self.step]
        self.step = 0
        return 20 if not did else 10

    def run(self):
        """اجرای (متدِ «run»)

        فراخوانی می‌کند: self.once.
        """
        while not self.stop_flag.is_set():
            try:
                wait = self.once()
            except Exception:  # noqa: BLE001 - never die
                wait = 60
            self.wake.wait(wait)
            self.wake.clear()

    def stop(self):
        """توقف (متدِ «stop»)"""
        self.stop_flag.set()
        self.wake.set()
