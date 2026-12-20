"""سلامتِ سرورِ پردازش برای صفحهٔ گره‌ها (۱۴۰۵/۰۹/۲۹): دما، حافظه و مصرفِ کارتِ گرافیک، فضای دیسک‌ها و هشدارهای فارسی.

همه از heartbeat ِ خودِ عامل می‌آید (caps: gpu_temp_c، gpu_util_pct، vram_used_mb/vram_total_mb، disk_free_gb ِ درایوِ داده، و از
عاملِ ۲٫۴۶ disk_sys_free_gb ِ درایوِ سیستم (C:)). چیزی نوشته یا اجرا نمی‌شود؛ api.node_json خروجی را با کلیدِ «health» به پنل می‌دهد.

هشدارها (آستانه‌ها در settings، با پیش‌فرض):
  * «خاموش بیش از ۱۰ دقیقه» — NM_NODE_DOWN_ALERT_MIN (۱۰)؛ گرهٔ غیرفعال هشدار ندارد؛
  * «فضای درایوِ سیستم کم» — NM_NODE_SYS_DISK_LOW_GB (۴۰)؛ «فضای درایوِ داده کم» — NM_NODE_DATA_DISK_LOW_GB (۲۰)؛
  * «کارتِ گرافیک داغ» — NM_NODE_GPU_HOT_C (۸۵).
"""
from __future__ import annotations

from django.conf import settings
from django.utils import timezone

FA_DIGITS = str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")


def _fa(value) -> str:
    """عدد ⇒ رقمِ فارسی (اعشاری با ممیزِ فارسی). ورودی: عدد/متن؛ خروجی: str."""
    if isinstance(value, float):
        value = ("%.1f" % value).rstrip("0").rstrip(".")
    return str(value).translate(FA_DIGITS)


def _num(caps: dict, key: str):
    """عددِ caps[key] یا None. ورودی: caps، key؛ خروجی: float | None."""
    try:
        v = caps.get(key)
        return None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def thresholds() -> dict:
    """آستانه‌های هشدار از settings (یا پیش‌فرض). خروجی: dict."""
    return {"down_min": int(getattr(settings, "NM_NODE_DOWN_ALERT_MIN", 10)),
            "sys_disk_gb": float(getattr(settings, "NM_NODE_SYS_DISK_LOW_GB", 40)),
            "data_disk_gb": float(getattr(settings, "NM_NODE_DATA_DISK_LOW_GB", 20)),
            "gpu_hot_c": float(getattr(settings, "NM_NODE_GPU_HOT_C", 85))}


def health(node, now=None) -> dict:
    """سلامتِ یک گره برای پنل.

    ورودی: node (ComputeNode)، now (برای آزمون)؛
    خروجی: {"gpu_temp_c", "gpu_util_pct", "vram_used_mb", "vram_total_mb", "disk_free_gb", "disk_sys_free_gb", "disk_sys_name",
            "down_min", "env_blocked": [{kind, why, until}], "ollama_warn", "alerts": [{"code", "level", "text"}]}.
    """
    now = now or timezone.now()
    caps = node.capabilities or {}
    t = thresholds()
    out = {"gpu_temp_c": _num(caps, "gpu_temp_c"), "gpu_util_pct": _num(caps, "gpu_util_pct"),
           "vram_used_mb": _num(caps, "vram_used_mb"), "vram_total_mb": _num(caps, "vram_total_mb"),
           "disk_free_gb": _num(caps, "disk_free_gb"), "disk_sys_free_gb": _num(caps, "disk_sys_free_gb"),
           "disk_sys_name": str(caps.get("disk_sys_name") or ""), "down_min": None, "env_blocked": [],
           "ollama_warn": "", "alerts": []}
    alerts = out["alerts"]
    if node.enabled and not node.online:
        if node.last_seen:
            mins = int((now - node.last_seen).total_seconds() // 60)
            out["down_min"] = mins
            if mins >= t["down_min"]:
                span = (f"{_fa(mins)} دقیقه" if mins < 120 else (f"{_fa(mins // 60)} ساعت" if mins < 2 * 1440 else f"{_fa(mins // 1440)} روز"))
                alerts.append({"code": "down", "level": "bad",
                               "text": f"سرورِ پردازشِ «{node.name}» {span} است که خاموش یا بی‌ارتباط است؛ کارهایش در صف می‌مانند و "
                                       "با روشن شدنش ادامه پیدا می‌کنند (برق، اینترنت و روشن بودنِ کامپیوتر را بررسی کنید)."})
    sys_free = out["disk_sys_free_gb"]
    if sys_free is not None and sys_free < t["sys_disk_gb"]:
        drive = out["disk_sys_name"] or "C:"
        alerts.append({"code": "sys_disk", "level": "bad" if sys_free < t["sys_disk_gb"] / 2 else "warn",
                       "text": f"فضای خالیِ درایوِ سیستم ({drive}) روی «{node.name}» فقط {_fa(sys_free)} گیگابایت است "
                               f"(کمتر از {_fa(int(t['sys_disk_gb']))}): به‌روزرسانیِ ویندوز و فایل‌های موقت ممکن است سرور را از کار بیندازند."})
    data_free = out["disk_free_gb"]
    if data_free is not None and data_free < t["data_disk_gb"] and (sys_free is None or abs(data_free - sys_free) > 0.5):
        alerts.append({"code": "data_disk", "level": "warn",
                       "text": f"فضای خالیِ درایوِ دادهٔ «{node.name}» (مدل‌ها و کارها) فقط {_fa(data_free)} گیگابایت است؛ "
                               "دانلودِ مدلِ تازه ممکن است جا نشود."})
    temp = out["gpu_temp_c"]
    if temp is not None and temp >= t["gpu_hot_c"] and node.online:
        alerts.append({"code": "gpu_hot", "level": "warn",
                       "text": f"دمای کارتِ گرافیکِ «{node.name}» {_fa(int(temp))} درجه است؛ تهویهٔ کیس و گردوغبارِ فن‌ها را بررسی کنید."})
    blocked = caps.get("env_blocked")
    if isinstance(blocked, dict) and node.online:
        for kind, row in blocked.items():
            if isinstance(row, dict) and float(row.get("until") or 0) > now.timestamp():
                out["env_blocked"].append({"kind": kind, "why": str(row.get("why") or "")[:240], "until": int(row.get("until") or 0)})
    guard = caps.get("ollama_guard")
    if isinstance(guard, dict) and guard.get("warn_fa"):
        out["ollama_warn"] = str(guard["warn_fa"])[:400]
    return out
