#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""راه‌اندازیِ خودکارِ نود وقتی کامپیوتر روشن می‌شود.

Start the node by itself when the computer is switched on (agent 2.11). Python 3.8+ standard library only.

On the first run the agent puts a shortcut to START.bat in the CURRENT USER's Startup folder
(%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup): minimized, no administrator rights, nothing system-wide. When the owner
logs in, the node starts - and with it ComfyUI / Ollama / the managed services as always.

  * idempotent: if the shortcut is already there for THIS folder nothing happens; if the folder moved, the shortcut is rewritten;
  * switch it off: the panel (node setting «شروعِ خودکار») sends desired["autostart"] = false, or NM_AUTOSTART=0, or an empty file
    <data>/autostart.off - the shortcut is removed and not written again;
  * a PowerShell-made .lnk is used (WindowStyle 7 = minimized); if PowerShell cannot do it a small .cmd with `start /min` is written;
  * nothing happens on a system that is not Windows (tests pass a fake folder).
"""
import json
import os
import subprocess
import sys

VERSION = "1.0"
NAME = "NMarketing Node"


def is_windows():
    """بررسیِ اینکه «windows» (خروجی True/False)

    خروجی: sys.platform.startswith(…).
    فراخوانی‌شده از: همین فایل: status, ensure.
    """
    return sys.platform.startswith("win")


def startup_folder(env=None):
    """پوشهٔ Startup ِ ویندوز را برمی‌گرداند.

    ورودی: env=None؛ خروجی: os.path.join(…) | str.
    فراخوانی‌شده از: همین فایل: status, ensure.
    """
    env = env if env is not None else os.environ
    base = env.get("APPDATA") or ""
    if not base:
        return ""
    return os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs", "Startup")


def disabled(data, env=None):
    """آیا راه‌اندازیِ خودکار غیرفعال شده است؟ (نشانگر/محیط)

    ورودی: data, env=None؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: status, ensure.
    """
    env = env if env is not None else os.environ
    if str(env.get("NM_AUTOSTART", "")).strip().lower() in ("0", "off", "false", "no"):
        return "NM_AUTOSTART=0"
    if os.path.isfile(os.path.join(data, "autostart.off")):
        return "autostart.off in the data folder"
    return ""


def _record_path(data):
    """ثبتِ «path»

    ورودی: data؛ خروجی: os.path.join(…).
    فراخوانی‌شده از: همین فایل: _read_record, ensure.
    """
    return os.path.join(data, "autostart.json")


def _read_record(data):
    """خواندنِ «record»

    ورودی: data؛ خروجی: dict | json.load(…).
    فراخوانی می‌کند: _record_path.
    فراخوانی‌شده از: همین فایل: status, ensure.
    """
    try:
        with open(_record_path(data), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _ps_quote(s):
    """رشته را برای PowerShell در گیومهٔ تکی می‌گذارد.

    ورودی: s؛ خروجی: مقدار.
    فراخوانی‌شده از: همین فایل: make_lnk.
    """
    return "'" + s.replace("'", "''") + "'"


def make_lnk(lnk, target, workdir, run=None, args=""):
    """Create the shortcut with PowerShell/WScript.Shell; True when the file exists afterwards."""
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut(%s);$s.TargetPath=%s;$s.Arguments=%s;$s.WorkingDirectory=%s;"
          "$s.WindowStyle=7;$s.Description='NMarketing processing node (starts when you log in)';$s.Save()") % (
        _ps_quote(lnk), _ps_quote(target), _ps_quote(args), _ps_quote(workdir))
    try:
        (run or subprocess.run)(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                                capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return os.path.isfile(lnk)


def make_cmd(path, target, workdir):
    """ساختنِ «cmd»

    ورودی: path, target, workdir؛ خروجی: bool.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی‌شده از: همین فایل: ensure.
    """
    try:
        with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
            fh.write('@echo off\ncd /d "%s"\nstart "NMarketing node" /min "%s"\n' % (workdir, target))
        return True
    except OSError:
        return False


def status(here, data, env=None):
    """وضعیتِ راه‌اندازیِ خودکار (فعال؟ میان‌بر؟) را برمی‌گرداند.

    ورودی: here, data, env=None؛ خروجی: dict(supported, folder, registered, path, disabled).
    فراخوانی می‌کند: startup_folder, _read_record, disabled, is_windows.
    """
    folder = startup_folder(env)
    rec = _read_record(data)
    path = rec.get("path") or ""
    return {"supported": is_windows() or bool(folder) and os.path.isdir(folder), "folder": folder,
            "registered": bool(path and os.path.isfile(path) and rec.get("target") == os.path.join(here, "START.bat")),
            "path": path, "disabled": disabled(data, env)}


def ensure(here, data, enabled=True, env=None, run=None, plat_windows=None, force=False):
    """Make the Startup entry match `enabled`. `force` = the panel said «on» explicitly (it beats the autostart.off marker).
    Returns {"state": registered|removed|unchanged|disabled|unsupported|failed, ...}."""
    win = is_windows() if plat_windows is None else plat_windows
    folder = startup_folder(env)
    if not win or not folder:
        return {"state": "unsupported", "detail": "autostart is for Windows (no Startup folder)"}
    if enabled and force:
        try:
            os.remove(os.path.join(data, "autostart.off"))
        except OSError:
            pass
    reason = disabled(data, env)
    rec = _read_record(data)
    old = rec.get("path") or ""
    if not enabled or reason:
        removed = False
        for p in {old, os.path.join(folder, NAME + ".lnk"), os.path.join(folder, NAME + ".cmd")}:
            if p and os.path.isfile(p):
                try:
                    os.remove(p)
                    removed = True
                except OSError:
                    pass
        try:
            if os.path.isfile(_record_path(data)):
                os.remove(_record_path(data))
        except OSError:
            pass
        if not enabled and not reason:
            try:
                with open(os.path.join(data, "autostart.off"), "w", encoding="utf-8") as fh:
                    fh.write("switched off from the panel\n")
            except OSError:
                pass
        return {"state": "removed" if removed else "disabled", "detail": reason or "switched off in the panel"}
    target = os.path.join(here, "START.bat")
    if not os.path.isfile(target):
        return {"state": "failed", "detail": "START.bat was not found next to agent.py (%s)" % here}
    if old and os.path.isfile(old) and rec.get("target") == target:
        return {"state": "unchanged", "path": old}
    try:
        os.makedirs(folder, exist_ok=True)
        if os.path.isfile(os.path.join(data, "autostart.off")):
            os.remove(os.path.join(data, "autostart.off"))      # the panel switched it back on
    except OSError:
        pass
    lnk = os.path.join(folder, NAME + ".lnk")
    path = lnk if make_lnk(lnk, target, here, run) else ""
    if not path:
        cmd = os.path.join(folder, NAME + ".cmd")
        path = cmd if make_cmd(cmd, target, here) else ""
    if not path:
        return {"state": "failed", "detail": "could not write into %s" % folder}
    try:
        os.makedirs(data, exist_ok=True)
        with open(_record_path(data), "w", encoding="utf-8") as fh:
            json.dump({"path": path, "target": target, "kind": os.path.splitext(path)[1][1:]}, fh)
    except OSError:
        pass
    return {"state": "registered", "path": path}


# ───────────────────────────── میان‌برِ «الان چه کاری انجام می‌شود» (agent 2.45)

NOW_TITLE = "الان چه کاری انجام می‌شود"


def now_shortcut_places(env=None, public=False):
    """جاهای میان‌برِ صفحهٔ «الان»: دسکتاپ و منوی شروعِ همین کاربر؛ با public=True (نصبِ مدیر) دسکتاپ و منوی شروعِ همگانی.

    ورودی: env، public؛ خروجی: [پوشه].
    """
    env = env if env is not None else os.environ
    out = []
    if public:
        pub = env.get("PUBLIC") or r"C:\Users\Public"
        pdata = env.get("ProgramData") or env.get("PROGRAMDATA") or r"C:\ProgramData"
        out += [os.path.join(pub, "Desktop"), os.path.join(pdata, "Microsoft", "Windows", "Start Menu", "Programs")]
    else:
        home = env.get("USERPROFILE") or ""
        one = env.get("OneDrive") or ""
        desk = os.path.join(one, "Desktop") if one and os.path.isdir(os.path.join(one, "Desktop")) else os.path.join(home, "Desktop") if home else ""
        if desk:
            out.append(desk)
        if env.get("APPDATA"):
            out.append(os.path.join(env["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs"))
    return [p for p in out if p]


def ensure_now_shortcut(data, port, version="", env=None, public=False, plat_windows=None):
    """میان‌برِ اینترنتیِ (.url) «الان چه کاری انجام می‌شود» ⇒ http://127.0.0.1:<port>/ را می‌سازد؛ هر نسخه یک بار
    (اگر مالک پاکش کرد، تا نسخهٔ بعد دوباره ساخته نمی‌شود). اگر همان میان‌بر روی دسکتاپِ همگانی هست، روی دسکتاپِ کاربر تکرار نمی‌شود.
    خاموش: NM_NOW_SHORTCUT=0. عامل هرگز خودش پنجره یا مرورگری باز نمی‌کند.

    ورودی: data، port، version، env، public، plat_windows؛ خروجی: {"state": made|unchanged|disabled|unsupported, "paths": [...]}.
    اثر جانبی: نوشتنِ فایل‌های .url و <data>/now-shortcut.json.
    """
    env = env if env is not None else os.environ
    win = is_windows() if plat_windows is None else plat_windows
    if not win:
        return {"state": "unsupported", "paths": []}
    if str(env.get("NM_NOW_SHORTCUT", "")).strip().lower() in ("0", "off", "false", "no"):
        return {"state": "disabled", "paths": []}
    rec_path = os.path.join(data, "now-shortcut.json")
    try:
        with open(rec_path, encoding="utf-8") as fh:
            rec = json.load(fh)
    except (OSError, ValueError):
        rec = {}
    key = "%s|%s|%s" % (version, port, "public" if public else "user")
    if rec.get(key):
        return {"state": "unchanged", "paths": rec[key]}
    body = "[InternetShortcut]\r\nURL=http://127.0.0.1:%d/\r\nIconIndex=0\r\n" % int(port)
    pub_desk = os.path.join(env.get("PUBLIC") or r"C:\Users\Public", "Desktop", NOW_TITLE + ".url")
    made = []
    for folder in now_shortcut_places(env, public):
        target = os.path.join(folder, NOW_TITLE + ".url")
        if not public and folder.lower().endswith("desktop") and os.path.isfile(pub_desk):
            continue                                   # already on the shared desktop (installer or the older prototype)
        try:
            os.makedirs(folder, exist_ok=True)
            with open(target, "w", encoding="utf-8", newline="") as fh:
                fh.write(body)
            made.append(target)
        except OSError:
            pass
    rec[key] = made
    try:
        os.makedirs(data, exist_ok=True)
        with open(rec_path, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False)
    except OSError:
        pass
    return {"state": "made" if made else "unchanged", "paths": made}


OPEN_NAME = "NM-Now-Open.lnk"


def ensure_now_open(data, port, here, env=None, run=None, plat_windows=None, python=None):
    """پس از هر ورود به ویندوز صفحهٔ «الان» خودش باز شود: یک میان‌برِ now_open.py در پوشهٔ Startup (همگانی اگر اجازه هست، وگرنه همین کاربر).
    اگر کسی پاکش کرد دوباره ساخته نمی‌شود. خاموش: NM_NOW_OPEN=0.

    ورودی: data، port، here (پوشهٔ کد)، env، run، plat_windows، python (مسیرِ pythonw)؛ خروجی: {"state": made|unchanged|removed|disabled|unsupported|failed, "path"}.
    اثر جانبی: نوشتنِ میان‌بر و <data>/now-open.json.
    """
    env = env if env is not None else os.environ
    if not (is_windows() if plat_windows is None else plat_windows):
        return {"state": "unsupported", "path": ""}
    if str(env.get("NM_NOW_OPEN", "")).strip().lower() in ("0", "off", "false", "no"):
        return {"state": "disabled", "path": ""}
    rec_path = os.path.join(data, "now-open.json")
    try:
        with open(rec_path, encoding="utf-8") as fh:
            rec = json.load(fh)
    except (OSError, ValueError):
        rec = {}
    if python is None:
        python = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.isfile(python):
        return {"state": "failed", "path": ""}
    args = '"%s" %d' % (os.path.join(here, "now_open.py"), int(port))
    if rec.get("path") and not os.path.isfile(rec["path"]):
        return {"state": "removed", "path": rec["path"]}      # the owner deleted it: respect that
    if rec.get("path") and rec.get("args") == args and rec.get("python") == python:
        return {"state": "unchanged", "path": rec["path"]}
    tail = os.path.join("Microsoft", "Windows", "Start Menu", "Programs", "Startup")
    pdata = env.get("ProgramData") or env.get("PROGRAMDATA")
    places = [os.path.dirname(rec["path"])] if rec.get("path") else [os.path.join(b, tail) for b in (pdata, env.get("APPDATA")) if b]
    for folder in places:
        lnk = os.path.join(folder, OPEN_NAME)
        if os.path.isdir(folder) and make_lnk(lnk, python, here, run=run, args=args):
            try:
                with open(rec_path, "w", encoding="utf-8") as fh:
                    json.dump({"path": lnk, "args": args, "python": python}, fh, ensure_ascii=False)
            except OSError:
                pass
            return {"state": "made", "path": lnk}
    return {"state": "failed", "path": ""}
