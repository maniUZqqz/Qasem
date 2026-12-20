@echo off
rem NM processing node (agent 2.45): install the helper of the local page "what is running now" (http://127.0.0.1:8799/).
rem The helper (node_helper.py, scheduled task NM-Node-Helper, SYSTEM, hidden) lets the page SEE every remote session
rem (SSH, RustDesk, the NM link tunnel) and run the page's remote controls with automatic re-allow timers.
rem Needs the administrator ONCE (accept the prompt). Safe to run again. Remove: python node_helper.py --uninstall
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
setlocal
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul || (echo [!] Python not found. & pause & exit /b 1)
set "NM_DATA="
for /f "usebackq tokens=1,* delims==" %%a in (`python "%~dp0agent.py" --print-config`) do if /i "%%a"=="NM_DATA" set "NM_DATA=%%b"
if not defined NM_DATA (echo [!] The node is not set up yet - run START.bat first. & pause & exit /b 1)
if not defined NM_NOW_PORT set "NM_NOW_PORT=8799"
python "%~dp0node_helper.py" --install --data "%NM_DATA%" --user "%USERNAME%"
python -c "import autostart,os;print(autostart.ensure_now_shortcut(os.environ['NM_DATA'], int(os.environ['NM_NOW_PORT']), 'public', public=True))"
echo.
echo Done. Open the desktop shortcut "الان چه کاری انجام می‌شود" (or http://127.0.0.1:%NM_NOW_PORT%/).
pause
