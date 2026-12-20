@echo off
title NMarketing processing node
rem ================================================================
rem  UpMarket - processing node (GPU machine, no public IP needed)
rem  The ONLY file to run. Every start:
rem   1. the data folder (models, Python environments, this computer's identity) - outside this code folder,
rem      %USERPROFILE%\NMarketing-data unless chosen otherwise; the first time the downloads of OLDER copies
rem      of this folder are MOVED there (nothing is downloaded again, nothing is deleted);
rem   2. registration the first time: it asks for the enrollment key (panel > Tools > Processing servers >
rem      "Register a new server");
rem   3. a quiet update check: newer code from the site is applied here (Update.bat does the same by hand;
rem      set NM_AUTO_UPDATE=0 to turn it off);
rem   4. the node runs; it restarts by itself after an update, and a broken update is rolled back.
rem  The site URL comes from site.json (next to this file). Your own settings (set NM_...=...) belong in START-local.bat.
rem
rem  NOTE for whoever edits this file: the blocks in ( ) are read in one go and the labels :prepare and :loop
rem  must stay - an update may replace this file while it runs, and only that keeps the window working.
rem  The restart pause of :loop must never call timeout.exe (agent 2.46): see the note inside :loop.
rem ================================================================
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"

rem ---- your own settings (for example: set NM_COMFY_BAT=C:\ComfyUI\run_nvidia_gpu.bat) go in START-local.bat next to this file;
rem ---- it is run here and no update ever replaces it
if exist "%~dp0START-local.bat" call "%~dp0START-local.bat"

where python >nul 2>nul
if errorlevel 1 (
  echo [!] Python was not found. Install Python 3.10+ from python.org and tick "Add python to PATH".
  pause
  exit /b 1
)

rem ---- optional: start ComfyUI automatically (set NM_COMFY_BAT to run_nvidia_gpu.bat); normally the agent does it
if not "%NM_COMFY_BAT%"=="" if exist "%NM_COMFY_BAT%" start "ComfyUI" /min cmd /c "%NM_COMFY_BAT%"

:prepare
(
  python "%~dp0agent.py" --prepare
  if errorlevel 1 (
    echo [!] Registration failed - check the key / site URL above and run START.bat again.
    pause
    exit /b 1
  )
  if not "%NM_AUTO_UPDATE%"=="0" python "%~dp0update.py" --auto
  python "%~dp0agent.py" --version
  echo.
  echo Processing node is starting. Keep this window open. ^(Ctrl+C to stop^)
  echo.
  goto loop
)

:loop
(
  python "%~dp0agent.py"
  python "%~dp0update.py" --agent-exited
  echo.
  echo Agent stopped; restarting in 10 seconds ... ^(close this window to quit^)
  rem 2.46: no timeout.exe here - under a hidden launcher with stdin from NUL it quits at once, and a timeout.cmd shim
  rem without call never comes back; a 10-second sleep in Python, ping as the fallback, always works
  python -c "import time; time.sleep(10)" 2>nul || ping -n 11 127.0.0.1 >nul
  goto loop
)
