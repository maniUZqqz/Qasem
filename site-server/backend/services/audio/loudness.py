# -*- coding: utf-8 -*-
"""تراز بلندیِ گویندهٔ ذخیره‌شده در کتابخانهٔ صدا به «هدفِ فروشگاه» (پیش‌فرض −۱۸ LUFS) با سقفِ قله −۱٫۵ dBTP (پیک ≤ −۱ dBFS).

چرا (۱۲/۰۵، آزمونِ بازار): خروجی‌های Piper میانگین −۱۴٫۶ تا −۱۷٫۳ dB با قلهٔ −۰٫۰ dBFS (خطرِ کلیپ) و MOSS میانگین −۲۶٫۴ تا −۲۸٫۸ dB (حدودِ ۱۰ dB کم‌صداتر) داشت؛
هدفِ فروشگاه −۱۸ است (``StoreProfile.ai_preferences.editing.audio_target``، پیش‌فرض ``services.editing.preferences``). این ماژول گفتارِ تازه را موقعِ ذخیره
(``studio.store_file``) با ``loudnorm`` دومرحله‌ای (اندازه‌گیری ⇐ خطی) به همان هدف می‌رساند؛ موسیقیِ زمینه عمداً دست نمی‌خورد (میکس خودش ترازش می‌کند).

هر خطا (نبودِ ffmpeg، فایلِ خراب) ⇒ فایلِ اصلی همان‌طور می‌ماند؛ هیچ‌وقت ذخیرهٔ صدا را نمی‌خواباند.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

#: هدفِ پیش‌فرض (LUFS) و سقفِ قلهٔ واقعی (dBTP؛ −۱٫۵ ⇒ پیکِ نمونه‌ای زیرِ −۱ dBFS)
DEFAULT_TARGET = -18.0
TRUE_PEAK = -1.5
LRA = 11.0


def target_for(store) -> float:
    """هدفِ بلندیِ فروشگاه (LUFS) از تنظیماتِ ویرایش؛ نبود/نامعتبر ⇒ −۱۸؛ همیشه در بازهٔ [−۳۰، −۹]."""
    try:
        val = float(((store.profile.ai_preferences or {}).get("editing") or {}).get("audio_target", DEFAULT_TARGET))
    except Exception:  # noqa: BLE001 — فروشگاهِ بی‌پروفایل
        val = DEFAULT_TARGET
    return max(-30.0, min(-9.0, val))


def _ffmpeg() -> str:
    """مسیرِ ffmpeg پروژه (``services.video.ffmpeg.FFMPEG``)."""
    from services.video.ffmpeg import FFMPEG

    return str(FFMPEG)


def measure(path) -> dict | None:
    """بلندیِ یکپارچه، قلهٔ واقعی و دامنه را با ``loudnorm`` می‌سنجد ⇒ {input_i، input_tp، input_lra، input_thresh، target_offset} یا None."""
    try:
        r = subprocess.run([_ffmpeg(), "-nostdin", "-hide_banner", "-v", "info", "-i", str(path), "-af", f"loudnorm=I={DEFAULT_TARGET}:TP={TRUE_PEAK}:LRA={LRA}:print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace")
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
        data = json.loads(m.group(0)) if m else None
        if not data:
            return None
        return {k: float(v) for k, v in data.items() if k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset") and v not in ("-inf", "inf")}
    except Exception as exc:  # noqa: BLE001
        logger.info("loudness measure failed: %s", exc)
        return None


def normalize(src, dest, *, target: float = DEFAULT_TARGET, tp: float = TRUE_PEAK) -> bool:
    """``src`` را به ``dest`` با بلندیِ ``target`` LUFS و قلهٔ ≤ ``tp`` dBTP می‌نویسد (دومرحله‌ای؛ اگر اندازه‌گیری نشد یک‌مرحله‌ای). ⇒ آیا ``dest`` ساخته شد؟

    فرمتِ خروجی از پسوندِ ``dest`` (wav ⇒ PCM ۱۶ بیت). فایلِ بی‌صدا/خراب ⇒ False (``dest`` ساخته نمی‌شود)."""
    src, dest = Path(src), Path(dest)
    m = measure(src)
    base = f"loudnorm=I={target:.1f}:TP={tp:.1f}:LRA={LRA:.0f}"
    if m and "input_i" in m and "input_tp" in m and "input_lra" in m and "input_thresh" in m:
        flt = (f"{base}:measured_I={m['input_i']:.2f}:measured_TP={m['input_tp']:.2f}:measured_LRA={m['input_lra']:.2f}:measured_thresh={m['input_thresh']:.2f}"
               f":offset={m.get('target_offset', 0.0):.2f}:linear=true")
    else:
        flt = base
    codec = ["-c:a", "pcm_s16le"] if dest.suffix.lower() == ".wav" else []
    try:
        r = subprocess.run([_ffmpeg(), "-nostdin", "-y", "-v", "error", "-i", str(src), "-af", flt + ",aresample=48000", *codec, str(dest)],
                           capture_output=True, timeout=600)
        return r.returncode == 0 and dest.is_file() and dest.stat().st_size > 0
    except Exception as exc:  # noqa: BLE001
        logger.info("loudness normalize failed: %s", exc)
        return False


def normalize_in_place(path, *, target: float = DEFAULT_TARGET) -> bool:
    """فایل را در جا تراز می‌کند (فایلِ موقتِ هم‌پسوند ⇒ جایگزینی)؛ شکست ⇒ فایلِ اصلی دست‌نخورده. ⇒ آیا عوض شد؟"""
    p = Path(path)
    tmp = p.with_name(p.stem + ".norm" + p.suffix)
    try:
        if not normalize(p, tmp, target=target):
            return False
        tmp.replace(p)
        return True
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
