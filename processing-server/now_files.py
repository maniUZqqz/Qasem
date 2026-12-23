# -*- coding: utf-8 -*-
"""بخشِ «فایل‌ها کجا هستند و برای چیست» ِ صفحهٔ «الان» (agent 2.51): پوشه‌های NM روی این کامپیوتر با توضیحِ ساده، حجم و بزرگ‌ترین فایل‌ها.

فقط می‌خواند؛ هیچ فایلی را عوض یا پاک نمی‌کند. شمارشِ حجم در رشتهٔ پس‌زمینه و فقط وقتی صفحه باز است؛ نتیجه در <data>/now-files.json می‌ماند.
پوشه‌های دیگرِ همین کامپیوتر را می‌شود در <data>/now-folders.json نوشت: [{"path": "D:\\x", "title": "…", "why": "…"}].
"""
import json
import os
import threading
import time

import now_info as NI

IS_WIN = os.name == "nt"
MAX_AGE_S = 6 * 3600
BIG = 100 * 1024 * 1024
TOP_FILES = 40

# نامِ پوشه (زیرِ پوشهٔ دادهٔ NM) ⇒ (عنوان، برای چیست)
DATA_FA = {
    "models": ("مدل‌های هوش مصنوعی", "مدل‌های تصویر، صدا، موسیقی و سه‌بعدی. بدونِ این‌ها ساختن انجام نمی‌شود."),
    "vendor": ("موتورهای ساخت", "برنامه‌هایی که مدل‌ها را اجرا می‌کنند: گفتار (MOSS)، موسیقی (ACE-Step)، بلندر."),
    "venvs": ("کتابخانه‌های پایتون", "ابزارهای لازم برای اجرای هر موتور. خودکار ساخته می‌شود."),
    "tools": ("ویرایشگرها و صداها", "ویرایشگرِ عکس، ویدیو و صدا، و صداهایی که خودتان ساخته‌اید."),
    "work": ("کارهای در حالِ ساخت", "فایل‌های موقتِ کارهایی که الان ساخته می‌شوند."),
    "downloads": ("دانلودها", "فایل‌هایی که برای نصب گرفته شده‌اند."),
    "downloads-cache": ("بایگانیِ دانلود", "نسخهٔ دانلودشده، تا دوباره از اینترنت گرفته نشود."),
    "pip-cache": ("بایگانیِ کتابخانه‌ها", "نسخهٔ دانلودشدهٔ کتابخانه‌های پایتون."),
    "pip-wheels": ("بایگانیِ کتابخانه‌ها", "نسخهٔ دانلودشدهٔ کتابخانه‌های پایتون."),
    "logs": ("گزارش‌ها", "گزارشِ کارِ برنامه؛ برای پیدا کردنِ علتِ خطا."),
    "data": ("دادهٔ برنامه", "دادهٔ داخلیِ برنامه‌های NM."),
    "updates": ("به‌روزرسانی‌ها", "نسخه‌های تازه و قبلیِ برنامهٔ پردازش."),
    "control": ("کنترل‌ها", "مکث‌ها و دفترِ کنترل‌های همین صفحه."),
}
# پوشه‌هایی که نصب‌کنندهٔ سرورِ پردازش می‌سازد (زیرِ C:\NM-Server)
SERVER_FA = {
    "node": ("برنامهٔ پردازشِ NM", "کار را از سایت می‌گیرد، می‌سازد و نتیجه را برمی‌گرداند."),
    "ollama-models": ("مدل‌های متن", "مدل‌هایی که متن و توضیح می‌نویسند."),
    "backups": ("پشتیبان‌ها", "نسخهٔ پشتیبان از سایت و دیتابیس."),
    "git": ("کدِ پروژه‌ها", "نسخهٔ کدِ پروژه‌ها با تاریخچه."),
    "gitea": ("کدِ پروژه‌ها", "سرورِ گیت و کدِ پروژه‌ها با تاریخچه."),
    "standby": ("نسخهٔ جایگزینِ سایت", "برای روزی که سرورِ سایت از کار بیفتد."),
    "autopilot": ("ادامهٔ خودکارِ کارها", "بعد از قطعِ برق، کارهای نیمه‌تمام را ادامه می‌دهد."),
    "nodenow": ("نسخهٔ قدیمیِ همین صفحه", "جایش را همین صفحه گرفته است."),
    "link": ("اتصال به سرورِ سایت", "راهِ ارتباطِ همیشگی با سرورِ سایت."),
    "dl": ("دانلودهای در جریان", "مدل‌ها و برنامه‌هایی که دارند دانلود می‌شوند."),
    "tmp": ("فایل‌های موقت", "فایل‌های موقتِ نصب."),
    "logs": ("گزارش‌ها", "گزارشِ کارهای پس‌زمینه."),
}


def _read(path):
    """JSON را می‌خواند؛ هر خطایی ⇒ None."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def folders(data, code, server_root=r"C:\NM-Server", env=None):
    """پوشه‌هایی که نشان داده می‌شوند (فقط آن‌هایی که هستند، بی‌تکرار).

    ورودی: data (پوشهٔ داده)، code (پوشهٔ کد)، server_root، env؛ خروجی: [{path, title, why}].
    """
    env = os.environ if env is None else env
    out, seen = [], set()

    def add(path, title, why):
        """یک پوشه را اگر هست و تکراری نیست اضافه می‌کند."""
        key = os.path.normcase(os.path.realpath(path))
        if key not in seen and os.path.isdir(path):
            seen.add(key)
            out.append({"path": os.path.abspath(path), "title": title, "why": why})

    add(code, *SERVER_FA["node"])
    try:
        names = sorted(os.listdir(data))
    except OSError:
        names = []
    for n in names:
        if n in DATA_FA:
            add(os.path.join(data, n), *DATA_FA[n])
        elif n.startswith("python3"):
            add(os.path.join(data, n), "پایتون", "زبانی که برنامه‌های NM با آن اجرا می‌شوند.")
    if env.get("OLLAMA_MODELS"):
        add(env["OLLAMA_MODELS"], *SERVER_FA["ollama-models"])
    for n, (title, why) in SERVER_FA.items():
        add(os.path.join(server_root, n), title, why)
    extra = _read(os.path.join(data, "now-folders.json"))
    for e in extra if isinstance(extra, list) else []:
        if isinstance(e, dict) and e.get("path"):
            add(str(e["path"]), str(e.get("title") or os.path.basename(str(e["path"]))), str(e.get("why") or ""))
    return out


def ollama_models(root):
    """مدل‌های Ollama را از فهرستِ خودش می‌خواند (نامِ فایل‌هایش بی‌معنی است).

    ورودی: root (پوشهٔ مدل‌ها)؛ خروجی: [{path, size, what}].
    """
    out, base = [], os.path.join(root, "manifests")
    for d, _, files in os.walk(base):
        for f in files:
            m = _read(os.path.join(d, f))
            if isinstance(m, dict) and isinstance(m.get("layers"), list):
                size = sum(int(x.get("size") or 0) for x in m["layers"] if isinstance(x, dict))
                out.append({"path": root, "size": size, "what": "مدلِ متنیِ %s:%s" % (os.path.basename(d), f)})
    return out


def explain_file(path):
    """یک فایلِ بزرگ برای چیست: از نامش، وگرنه از نوعش.

    ورودی: path؛ خروجی: str.
    """
    known = NI.what_file(path)
    if known:
        return known
    ext = os.path.splitext(path)[1].lower()
    return {".safetensors": "مدلِ هوش مصنوعی", ".ckpt": "مدلِ هوش مصنوعی", ".pt": "مدلِ هوش مصنوعی", ".pth": "مدلِ هوش مصنوعی",
            ".gguf": "مدلِ هوش مصنوعی", ".onnx": "مدلِ هوش مصنوعی", ".bin": "دادهٔ مدل یا برنامه", ".part": "دانلودِ نیمه‌کاره",
            ".zip": "بستهٔ فشرده", ".7z": "بستهٔ فشرده", ".gz": "بستهٔ فشرده", ".tgz": "بستهٔ فشرده", ".whl": "کتابخانهٔ پایتون",
            ".exe": "برنامه", ".msi": "نصب‌کنندهٔ برنامه", ".dll": "بخشی از یک برنامه", ".mp4": "ویدیو", ".wav": "صدا",
            ".sqlite3": "دیتابیس", ".log": "گزارش"}.get(ext, "نامشخص")


def scan(items, sleep=time.sleep):
    """حجمِ هر پوشه و بزرگ‌ترین فایل‌ها را می‌شمارد (آرام، تا دیسک مشغول نشود). پیوندها دنبال نمی‌شوند.

    ورودی: items (خروجیِ folders)؛ خروجی: {at, folders, files}.
    """
    big, rows = [], []
    roots = {os.path.normcase(os.path.realpath(i["path"])) for i in items}
    for it in items:
        total = count = 0
        me = os.path.normcase(os.path.realpath(it["path"]))
        is_ollama = os.path.isdir(os.path.join(it["path"], "manifests")) and os.path.isdir(os.path.join(it["path"], "blobs"))
        for d, dirs, files in os.walk(it["path"]):
            # پوشه‌ای که خودش سطرِ جدا دارد دو بار شمرده نمی‌شود
            dirs[:] = [x for x in dirs if not os.path.islink(os.path.join(d, x))
                       and (os.path.normcase(os.path.realpath(os.path.join(d, x))) not in roots - {me})]
            for f in files:
                p = os.path.join(d, f)
                try:
                    size = os.lstat(p).st_size
                except OSError:
                    continue
                total += size
                count += 1
                if size >= BIG and not is_ollama:
                    big.append({"path": p, "size": size, "what": explain_file(p)})
            sleep(0.002)
        if is_ollama:
            big += ollama_models(it["path"])
        rows.append(dict(it, size=total, count=count))
    big.sort(key=lambda f: -f["size"])
    return {"at": time.time(), "folders": sorted(rows, key=lambda r: -r["size"]), "files": big[:TOP_FILES], "more": max(0, len(big) - TOP_FILES)}


class Files:
    """نتیجهٔ آخرین شمارش + شمارشِ دوباره در پس‌زمینه وقتی کهنه است."""

    def __init__(self, data, code, scanner=scan, **kw):
        """ورودی: data، code، scanner (برای آزمون)، kw (برای folders)."""
        self.data, self.code, self.scanner, self.kw = data, code, scanner, kw
        self.cache = os.path.join(data, "now-files.json")
        self.lock = threading.Lock()
        self.busy = False
        self.err = ""
        self.res = _read(self.cache) or {}

    def _work(self):
        """یک بار می‌شمارد و ذخیره می‌کند."""
        try:
            res = self.scanner(folders(self.data, self.code, **self.kw))
            tmp = self.cache + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(res, fh, ensure_ascii=False)
            os.replace(tmp, self.cache)
            self.res, self.err = res, ""
        except Exception as e:  # noqa: BLE001
            self.err = NI.mask(e, 200)
            self.res = dict(self.res, at=time.time())      # تا شش ساعتِ بعد پشتِ سرِ هم تکرار نشود
        finally:
            self.busy = False

    def get(self):
        """نتیجهٔ آماده را همان لحظه برمی‌گرداند؛ اگر کهنه است شمارش را در پس‌زمینه شروع می‌کند.

        خروجی: {at, folders, files, more, scanning, error}.
        """
        with self.lock:
            if not self.busy and time.time() - float(self.res.get("at") or 0) > MAX_AGE_S:
                self.busy = True
                threading.Thread(target=self._work, daemon=True, name="now-files").start()
        res = self.res
        if not res.get("folders"):                        # هنوز شمرده نشده: دست‌کم جا و توضیحِ پوشه‌ها
            res = dict(res, folders=folders(self.data, self.code, **self.kw), files=[], more=0)
        return dict(res, scanning=self.busy, error=self.err)
