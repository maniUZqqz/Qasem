"""فایل‌ها و ffmpeg ِ «فیلم‌برداریِ هدایت‌شده».

سرورِ سایت کوچک است (۲ هسته، ۳ گیگ): هر ffmpeg با `nice -n 10` و حداکثر ۲ نخ اجرا می‌شود تا سایت کند نشود،
و پیش از پذیرفتنِ ویدیو جای خالیِ دیسک وارسی می‌شود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: media_root، abs_path، url، dir_size، disk_free، run_ff، has_filter، capabilities
# وابسته به: services.video.ffmpeg
# توسط: shoot.poster، shoot.render، shoot.services، shoot.views، shoot.voice
# آزمون‌ها: shoot.tests
from __future__ import annotations

import functools
import logging
import os
import shutil
import subprocess
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)

#: کمتر از این جای خالی ⇐ ویدیوی تازه پذیرفته نمی‌شود (سایت و پایگاهِ داده هم جا لازم دارند)
MIN_FREE_BYTES = 1_200_000_000
#: سقفِ فضای یک جلسه
SESSION_MAX_BYTES = 1_500_000_000
FF_TIMEOUT = 900


def media_root() -> Path:
    """پوشهٔ MEDIA_ROOT.
    خروجی: Path.
    برمی‌گرداند: Path (settings.MEDIA_ROOT)
    """
    return Path(settings.MEDIA_ROOT)


def abs_path(rel: str) -> Path:
    """مسیرِ مطلقِ فایلِ نسبی به MEDIA_ROOT.
    ورودی: rel: str؛ خروجی: Path.
    برمی‌گرداند: media_root () / rel
    """
    return media_root() / rel


def url(rel: str | None) -> str | None:
    """نشانیِ عمومیِ فایل؛ خالی ⇒ None.
    ورودی: rel: str | None؛ خروجی: str | None.
    """
    if not rel:
        return None
    return settings.MEDIA_URL.rstrip("/") + "/" + rel.lstrip("/")


def dir_size(path: Path) -> int:
    """حجمِ کلِ فایل‌های یک پوشه (بایت).
    ورودی: path: Path؛ خروجی: int.
    فراخوانی‌ها: path.rglob، p.stat.
    """
    total = 0
    if path.is_dir():
        for p in path.rglob("*"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except OSError:
                continue
    return total


def disk_free() -> int:
    """فضای آزادِ دیسکِ رسانه (بایت)؛ خطا ⇒ ۰.
    خروجی: int.
    فراخوانی‌ها: shutil.disk_usage، media_root.
    """
    try:
        return shutil.disk_usage(media_root()).free
    except OSError:
        return 0


def _nice() -> list[str]:
    """پیشوندِ nice -n 10 تا ffmpeg با اولویتِ کم اجرا شود و سایت روان بماند؛ فقط روی لینوکس (nice ِ گیت روی ویندوز نشانیِ فایل‌ها را خراب می‌کند)."""
    return ["nice", "-n", "10"] if os.name == "posix" and shutil.which("nice") else []


def run_ff(args: list, *, timeout: float = FF_TIMEOUT, probe: bool = False) -> subprocess.CompletedProcess:
    """ffmpeg (یا ffprobe) با اولویتِ پایین؛ خطا ⇐ VideoProcessingError با خلاصهٔ stderr."""
    from services.video.ffmpeg import FFMPEG, FFPROBE, VideoProcessingError, stderr_summary

    exe = FFPROBE if probe else FFMPEG
    cmd = _nice() + [exe, "-hide_banner"] + ([] if probe else ["-nostdin", "-threads", "2"]) + [str(a) for a in args]
    try:
        result = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace",
                                stdin=subprocess.DEVNULL, timeout=timeout)
    except FileNotFoundError as exc:
        raise VideoProcessingError("ffmpeg روی سرور پیدا نشد.") from exc
    except subprocess.TimeoutExpired as exc:
        raise VideoProcessingError(f"ffmpeg بیش از {int(timeout)} ثانیه طول کشید و متوقف شد.") from exc
    if result.returncode != 0:
        raise VideoProcessingError("ffmpeg ناموفق بود: " + (stderr_summary(result.stderr) or f"کد {result.returncode}"))
    return result


@functools.lru_cache(maxsize=None)
def has_filter(name: str) -> bool:
    """آیا ffmpeg فیلترِ name را دارد؟ (نتیجه کَش می‌شود)
    ورودی: name: str؛ خروجی: bool.
    اثر: اجرای برنامهٔ بیرونی؛ فراخوانی‌ها: functools.lru_cache، subprocess.run.
    """
    from services.video.ffmpeg import FFMPEG

    try:
        out = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, encoding="utf-8",
                             errors="replace", timeout=20).stdout
    except Exception:  # noqa: BLE001
        return False
    return any(line.split()[1:2] == [name] for line in out.splitlines() if line.strip())


def capabilities() -> dict:
    """توانایی‌های ffmpeg این ماشین (فیلترها، رمزگذارها) برای انتخابِ روشِ رندر.
    خروجی: dict.
    فراخوانی‌ها: has_filter.
    """
    return {
        "stabilize": has_filter("vidstabdetect") and has_filter("vidstabtransform"),
        "xfade": has_filter("xfade"),
        "ducking": has_filter("sidechaincompress"),
    }
