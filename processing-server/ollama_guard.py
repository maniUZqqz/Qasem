"""Ollama ای که بیرون از عامل روشن شده (برنامهٔ سینیِ مالک) — تشخیص، هشدار و تنظیمِ ماندگار، بی بستنِ برنامهٔ مالک.

Agent 2.46 (production hardening, 1405/09/30). When the agent starts `ollama serve` itself it passes GPU-friendly settings
(gpu.OLLAMA_ENV: one model at a time, no parallel requests, flash attention, q8 KV cache). On many nodes the owner's own Ollama tray
app («ollama app.exe», in the user's Startup) starts the server first, without those settings; the agent then reuses that server and
two models can sit in VRAM together (a 12 GB card then pushes both to the CPU).

What this module does - never more:
  * detects a «foreign» server (listening, not started by the agent) and whether the tray app is running;
  * reads the user's persistent environment (HKCU\\Environment on Windows) for the four settings;
  * when a setting is MISSING (never when the owner set his own value) and NM_OLLAMA_FIX_ENV is not "0", writes it there once -
    the tray app picks it up the next time it starts (sign-out / reboot); the running app is NOT stopped or restarted;
  * reports it all for the heartbeat (caps["ollama_guard"]) and gives one Persian warning line for the log / panel.
"""
import os
import subprocess
import sys

#: the settings the agent wants for an Ollama it did not start (same values as gpu.OLLAMA_ENV)
WANTED_KEYS = ("OLLAMA_MAX_LOADED_MODELS", "OLLAMA_NUM_PARALLEL", "OLLAMA_FLASH_ATTENTION", "OLLAMA_KV_CACHE_TYPE")
TRAY_EXE = "ollama app.exe"


def wanted_env(gpu_mod=None):
    """مقدارهای دلخواهِ عامل برای چهار تنظیم (از gpu.OLLAMA_ENV اگر هست). ورودی: gpu_mod؛ خروجی: dict."""
    base = {"OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_NUM_PARALLEL": "1", "OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0"}
    src = getattr(gpu_mod, "OLLAMA_ENV", None) if gpu_mod is not None else None
    if isinstance(src, dict):
        for k in WANTED_KEYS:
            if src.get(k):
                base[k] = str(src[k])
    return base


def read_user_env(keys=WANTED_KEYS):
    """مقدارِ ماندگارِ کلیدها در محیطِ کاربر (ویندوز: رجیستریِ HKCU\\Environment، بعد محیطِ ماشین)؛ جاهای دیگر os.environ.

    ورودی: keys؛ خروجی: dict {کلید: مقدار یا None}.
    """
    out = {k: None for k in keys}
    if not sys.platform.startswith("win"):
        for k in keys:
            out[k] = os.environ.get(k)
        return out
    try:
        import winreg
    except ImportError:
        return out
    for hive, sub in ((winreg.HKEY_CURRENT_USER, "Environment"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(hive, sub) as key:
                for k in keys:
                    if out[k] is None:
                        try:
                            out[k] = str(winreg.QueryValueEx(key, k)[0])
                        except OSError:
                            pass
        except OSError:
            continue
    return out


def write_user_env(values):
    """کلیدهای داده‌شده را در محیطِ ماندگارِ کاربر (HKCU\\Environment) می‌نویسد و به ویندوز خبر می‌دهد (WM_SETTINGCHANGE) تا
    برنامه‌هایی که از این به بعد باز می‌شوند ببینند. فقط ویندوز. ورودی: dict؛ خروجی: list کلیدهای نوشته‌شده."""
    if not values or not sys.platform.startswith("win"):
        return []
    done = []
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
            for k, v in values.items():
                winreg.SetValueEx(key, k, 0, winreg.REG_SZ, str(v))
                done.append(k)
    except Exception:  # noqa: BLE001 - no permission: only the warning remains
        return done
    try:
        import ctypes

        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 3000, None)
    except Exception:  # noqa: BLE001
        pass
    return done


def tray_running(run=None):
    """آیا برنامهٔ سینیِ Ollama («ollama app.exe») روشن است؟ فقط ویندوز؛ ورودی: run (برای آزمون)؛ خروجی: bool | None."""
    if not sys.platform.startswith("win"):
        return None
    run = run or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, timeout=15,
                                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout)
    try:
        out = run(["tasklist", "/FI", "IMAGENAME eq %s" % TRAY_EXE, "/NH"]) or ""
    except Exception:  # noqa: BLE001
        return None
    return TRAY_EXE.lower() in out.lower()


def check(foreign, loaded_models=None, gpu_mod=None, fix=None, reader=read_user_env, writer=write_user_env, tray=tray_running):
    """وضعِ Ollama ِ بیرونی را می‌سنجد و (اگر مجاز) تنظیم‌های جاافتاده را ماندگار می‌کند.

    ورودی: foreign (سرور گوش می‌دهد ولی عامل روشنش نکرده)، loaded_models (فهرستِ /api/ps)، gpu_mod، fix (None ⇒ از
    NM_OLLAMA_FIX_ENV، پیش‌فرض روشن)، reader/writer/tray (برای آزمون).
    خروجی: dict {foreign, tray, settings: {کلید: مقدار}, missing: [...], differs: [...], applied: [...], loaded, warn_fa}.
    اثر جانبی: شاید نوشتن در HKCU\\Environment (فقط کلیدهای جاافتاده). برنامهٔ مالک بسته یا ری‌استارت نمی‌شود.
    """
    want = wanted_env(gpu_mod)
    out = {"foreign": bool(foreign), "tray": None, "settings": {}, "missing": [], "differs": [], "applied": [],
           "loaded": len(loaded_models or []), "warn_fa": ""}
    if not foreign:
        return out
    out["tray"] = tray()
    have = reader(tuple(want))
    out["settings"] = {k: v for k, v in have.items() if v is not None}
    out["missing"] = [k for k in want if have.get(k) in (None, "")]
    out["differs"] = [k for k in want if have.get(k) not in (None, "") and str(have[k]) != want[k]]
    if fix is None:
        fix = os.environ.get("NM_OLLAMA_FIX_ENV", "1") != "0"
    if fix and out["missing"]:
        out["applied"] = writer({k: want[k] for k in out["missing"]})
    parts = []
    if out["applied"]:
        parts.append("تنظیم‌های «یک مدل در هر لحظه، بی‌درخواستِ هم‌زمان، حافظهٔ فشرده» برای Ollama در محیطِ کاربر ثبت شد؛ "
                     "با بستن و باز کردنِ برنامهٔ Ollama (یا خروج و ورودِ دوباره) اعمال می‌شود")
    elif out["missing"]:
        parts.append("Ollama ِ این کامپیوتر بی تنظیم‌های پیشنهادی (%s) روشن است؛ دو مدل ممکن است هم‌زمان در کارتِ گرافیک بمانند"
                     % "، ".join(out["missing"]))
    if out["loaded"] > 1:
        parts.append("الان %d مدل هم‌زمان در Ollama بار شده است" % out["loaded"])
    if parts:
        who = "برنامهٔ Ollama ِ مالک (سینیِ ویندوز)" if out["tray"] else "Ollama ای که بیرون از عامل روشن شده"
        out["warn_fa"] = "%s: %s." % (who, "؛ ".join(parts))
    return out
