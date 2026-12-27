#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_kit.py - روی سیستمِ اول اجرا می‌شود و یک فایلِ تنها می‌سازد: «راه‌اندازی سیستم دوم.bat».

داخلش: پایتونِ کوچکِ همراه، pair.py، پنجرهٔ فارسی، activate.ps1، گواهی و رمزِ مشترک. کلیدِ خصوصیِ سیستمِ اول (key.pem) داخلش نیست.
Use:  python make_kit.py OUT.bat
"""
import base64
import io
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ("pair.py", "window.ps1", "activate.ps1", "harden.ps1", "cert.pem", "README-fa.md")
DROP = {"site-packages", "test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "__pycache__", "distutils", "pydoc_data", "venv"}

HEAD = r'''@echo off
rem NM - second processing PC. One file: double-click it on the second computer (the first one must be on).
rem Made by make_kit.py on %FIRST%. Everything it installs lives in C:\NM-Server ; nothing is deleted.
setlocal
set "KIT=%~f0"
fltmc >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:KIT -Verb RunAs"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $d='C:\NM-Server\pair'; $t=[IO.File]::ReadAllText($env:KIT,[Text.Encoding]::ASCII); $i=$t.LastIndexOf('::PAY'+'LOAD'); $b=[Convert]::FromBase64String($t.Substring($i+9).Trim()); $z=Join-Path $env:TEMP ('nmpair-'+$PID+'.zip'); [IO.File]::WriteAllBytes($z,$b); foreach($n in 'NM-Pair-Clone','NM-Pair-Sync'){Stop-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue}; New-Item -ItemType Directory -Force $d | Out-Null; icacls $d /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' /Q | Out-Null; if($env:COMPUTERNAME -ne '%FIRST%'){Expand-Archive -LiteralPath $z -DestinationPath $d -Force}; Remove-Item -LiteralPath $z"
if errorlevel 1 (
  echo.
  echo   The files could not be unpacked to C:\NM-Server\pair . See the message above.
  pause
  exit /b 1
)
start "" powershell -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File C:\NM-Server\pair\window.ps1 -Kit "%KIT%"
exit /b 0
'''


def py_zip(z, pyhome):
    """پایتونِ کوچکِ مستقل از روی پایتونِ نصب‌شدهٔ همین سیستم (بی آزمون‌ها و بسته‌های اضافه)."""
    for f in os.listdir(pyhome):
        if f.lower() in ("python.exe", "pythonw.exe") or f.lower().endswith(".dll"):
            z.write(os.path.join(pyhome, f), "py/" + f)
    for top in ("DLLs", "Lib"):
        for dp, dn, fs in os.walk(os.path.join(pyhome, top)):
            dn[:] = [d for d in dn if d not in DROP]
            for f in fs:
                if f.endswith((".pyc", ".pdb")) or f.startswith(("_test", "tcl", "tk")):
                    continue
                p = os.path.join(dp, f)
                z.write(p, "py/" + os.path.relpath(p, pyhome).replace("\\", "/"))


def main():
    out = sys.argv[1]
    cfg = json.load(open(os.path.join(HERE, "pair.json"), encoding="utf-8-sig"))
    give = {k: v for k, v in cfg.items() if k != "roots"}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        py_zip(z, os.path.dirname(sys.base_prefix) if False else sys.base_prefix)
        for f in FILES:
            z.write(os.path.join(HERE, f), f)
        z.writestr("pair.json", json.dumps(give, ensure_ascii=False))
    b = base64.b64encode(buf.getvalue()).decode()
    lines = "\r\n".join(b[i:i + 4000] for i in range(0, len(b), 4000))
    data = HEAD.replace("%FIRST%", cfg["name"]).replace("\r", "").replace("\n", "\r\n") + "::PAYLOAD\r\n" + lines + "\r\n"
    with open(out, "w", encoding="ascii", newline="") as f:
        f.write(data)
    print("KIT %s %.1f MB" % (out.encode("ascii", "backslashreplace").decode(), os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    main()
