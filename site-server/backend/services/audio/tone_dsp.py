"""پردازشِ لحن روی فایلِ صوتی: آنچه موتورِ گویندگی خودش نمی‌تواند (`apply`)، فیلترِ مرجعِ هم‌لحنِ MOSS
(`reference_filter`) و کوتاه/بلندکردنِ مکث‌ها (`scale_pauses`)؛ همه با ffmpeg و numpy، بدونِ هیچ مدلِ تازه.

Tone post-processing: the part of a `ToneSpec` that the TTS engine could not do natively.

Order of operations (each step is skipped when its axis is neutral or was already done by the engine):

    decode → scale the pauses (numpy: only the silences are touched, never speech) →
    rubberband (time-stretch + FORMANT-PRESERVING pitch shift in one pass) → high/low shelf EQ (brightness ↔ warmth)
    → loudnorm to −18 LUFS + the tone's own offset.

Why rubberband with `formant=preserved`: a plain `asetrate` pitch shift also moves the formants, which turns a ±1.5
semitone change into a different-sounding (smaller/bigger) speaker; preserving them keeps the same person and is
what makes ±3 semitones usable at all. Why loudnorm last: the engines differ by 10 dB (docs: loudness.py), and the
tone's loudness offset (±2 LU at most) must be relative to the common target, not to whatever the engine produced.

Failure policy: any problem (no ffmpeg, a corrupt file, a filter the local build lacks) returns the ORIGINAL file —
a narration is never lost to the tone layer. Nothing here changes a file in place.
"""
from __future__ import annotations

import logging
import re
import subprocess
import tempfile
from pathlib import Path

from . import loudness
from .tone import Native, ToneSpec

logger = logging.getLogger(__name__)

#: هدفِ بلندیِ پیش‌فرض (LUFS) — «حدودِ −۱۸»
TARGET_LUFS = loudness.DEFAULT_TARGET

#: فیلترهایی که روی گرهٔ پردازش برای ساختِ مرجعِ هم‌لحن مجازند (لیستِ سفید؛ هر چیزِ دیگر رد می‌شود)
REFERENCE_FILTERS = {"atempo", "highshelf", "lowshelf", "volume", "acompressor"}
_FILTER_RE = re.compile(r"^[A-Za-z0-9=:.,\-+_ ]{1,400}$")


def _ffmpeg() -> str:
    """مسیرِ ffmpegِ پروژه."""
    from services.video.ffmpeg import FFMPEG

    return str(FFMPEG)


# ---------------------------------------------------------------------------------------- pauses


def scale_pauses(x, sr: int, factor: float, *, min_pause_s: float = 0.12, floor_db: float = -42.0, max_pause_s: float = 2.0):
    """مکث‌های درونِ گفتار را `factor` برابر می‌کند (۱٫۵ ⇒ بلندتر، ۰٫۸ ⇒ کوتاه‌تر)؛ آغاز و پایانِ فایل و خودِ گفتار دست نمی‌خورد.

    x: آرایهٔ مونوی float؛ sr: نرخِ نمونه؛ خروجی: آرایهٔ تازه. مکث = دنباله‌ای از فریم‌های ۱۰ms که تراز‌شان از
    `floor_db` نسبت به قلهٔ ۹۵٪ پایین‌تر است و دست‌کم `min_pause_s` طول دارد. مکثِ کوتاه‌شده هرگز کمتر از ۴۰ms نمی‌شود.
    """
    import numpy as np

    x = np.asarray(x, dtype=np.float32)
    if abs(factor - 1.0) < 0.02 or x.size < sr // 2:
        return x
    hop = max(1, int(sr * 0.01))
    n = x.size // hop
    if n < 10:
        return x
    frames = x[: n * hop].reshape(n, hop)
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    ref = float(np.percentile(rms, 95))
    if ref <= 1e-5:
        return x
    silent = rms < ref * (10 ** (floor_db / 20.0))
    # first/last voiced frame: edges stay as they are
    voiced = np.where(~silent)[0]
    if voiced.size == 0:
        return x
    first, last = int(voiced[0]), int(voiced[-1])
    out, cursor = [], 0
    i = first
    min_frames = int(min_pause_s / 0.01)
    while i <= last:
        if silent[i]:
            j = i
            while j <= last and silent[j]:
                j += 1
            run = j - i
            if run >= min_frames:
                out.append(x[cursor * hop: i * hop])
                new_len = int(min(max_pause_s, run * 0.01 * factor) * sr)
                new_len = max(new_len, int(0.04 * sr))
                piece = x[i * hop: j * hop]
                if new_len <= piece.size:
                    # shorter: keep the middle of the pause (it is silence anyway)
                    start = (piece.size - new_len) // 2
                    out.append(piece[start: start + new_len])
                else:
                    pad = new_len - piece.size
                    out.append(np.concatenate([piece[: piece.size // 2], np.zeros(pad, dtype=np.float32), piece[piece.size // 2:]]))
                cursor = j
            i = j
        else:
            i += 1
    out.append(x[cursor * hop:])
    return np.concatenate(out) if out else x


# ---------------------------------------------------------------------------------------- filters


def build_filter(spec: ToneSpec, native: Native, *, use_pitch: bool = True) -> str:
    """رشتهٔ `-af` ffmpeg برای بخشِ باقی‌ماندهٔ لحن؛ خالی اگر کاری نمانده.

    محورهایی که موتور بومی انجام داده (`native.done`) نادیده‌اند (مگر سهمِ `native.residual` که اندازه‌گیری نشان داده موتور
    کامل نمی‌رساند) و بقیه با ضریبِ `native.dsp_share` اعمال می‌شوند.
    """
    ax = spec.axes()
    share = native.dsp_share
    parts: list[str] = []
    residual = getattr(native, "residual", None) or {}
    rate = ax.rate * float(residual.get("rate", 0.0)) if "rate" in native.done else ax.rate * share
    pitch = 0.0 if ("pitch" in native.done or not (use_pitch and native.allow_pitch)) else ax.pitch * share
    if abs(rate) >= 0.3 or abs(pitch) >= 0.05:
        tempo = max(0.5, min(2.0, 1.0 + rate / 100.0))
        parts.append(f"rubberband=tempo={tempo:.4f}:pitch={2 ** (pitch / 12.0):.5f}:formant=preserved:pitchq=quality")
    bright = ax.bright * share
    if abs(bright) >= 0.2:
        # brighter = more air above 4 kHz and a touch less low-mid; darker = the opposite («warm»)
        parts.append(f"highshelf=f=4000:g={bright:.2f}")
        parts.append(f"lowshelf=f=220:g={-bright * 0.35:.2f}")
    # (no compressor on purpose: measured, it raises the consonant/fricative level and made the «calm» tone BRIGHTER —
    #  the opposite of what it promises; evenness is the engine's `variation` job, not a post-filter's)
    return ",".join(parts)


def reference_filter(spec: ToneSpec) -> str:
    """فیلترِ ffmpeg برای ساختنِ «مرجعِ هم‌لحن» از مرجعِ خنثیِ یک صدای MOSS (سایت می‌فرستد؛ گره اجرا می‌کند).

    فقط سرعت (نیمِ اثر)، روشنی و بلندی؛ **زیروبمی هرگز** — هویتِ صدا (همان آدم بودن) باید ثابت بماند.
    خالی ⇒ همان مرجعِ اصلی. خروجی با `safe_reference_filter` سازگار است.
    """
    ax = spec.axes()
    parts = []
    tempo = 1.0 + 0.5 * ax.rate / 100.0
    if abs(tempo - 1.0) >= 0.01:
        parts.append(f"atempo={max(0.5, min(2.0, tempo)):.4f}")
    if abs(ax.bright) >= 0.2:
        parts.append(f"highshelf=f=4000:g={ax.bright * 0.7:.2f}")
    if abs(ax.loud) >= 0.1:
        parts.append(f"volume={ax.loud:.2f}dB")
    return ",".join(parts)


def safe_reference_filter(flt: str) -> str:
    """بررسیِ لیستِ سفیدِ فیلترِ مرجع (برای گره): فقط نام‌های مجاز و نویسه‌های بی‌خطر؛ وگرنه '' (= بدونِ تغییر)."""
    flt = str(flt or "").strip()
    if not flt or not _FILTER_RE.match(flt):
        return ""
    for part in flt.split(","):
        name = part.split("=", 1)[0].strip()
        if name not in REFERENCE_FILTERS:
            return ""
    return flt


# ---------------------------------------------------------------------------------------- main entry


def _decode(src: Path, work: Path):
    """فایلِ ورودی (هر قالب) را به wav مونوی float می‌خواند ⇒ (آرایه، نرخ)."""
    import numpy as np
    import soundfile as sf

    tmp = work / "in.wav"
    subprocess.run([_ffmpeg(), "-nostdin", "-y", "-v", "error", "-i", str(src), "-ac", "1", "-c:a", "pcm_f32le", str(tmp)],
                   check=True, capture_output=True, timeout=300)
    data, sr = sf.read(str(tmp), dtype="float32", always_2d=False)
    return np.asarray(data, dtype=np.float32), int(sr)


def apply(src, dest, spec: ToneSpec, native: Native | None = None, *, use_pitch: bool = True, target_lufs: float | None = None) -> Path:
    """`src` را با بخشِ باقی‌ماندهٔ لحن می‌سازد و در `dest` (.wav) می‌نویسد؛ نشانِ موفقیت = مسیرِ `dest`.

    spec خنثی یا هر شکستی ⇒ `src` برگردانده می‌شود (فایلِ ورودی دست نمی‌خورد). بلندیِ نهایی: −۱۸ LUFS + جابه‌جاییِ لحن.
    """
    src, dest = Path(src), Path(dest)
    native = native or Native()
    ax = spec.axes()
    if ax.is_neutral():
        return src
    try:
        import numpy as np
        import soundfile as sf

        with tempfile.TemporaryDirectory(prefix="nm-tone-") as folder:
            work = Path(folder)
            x, sr = _decode(src, work)
            if x.size == 0:
                return src
            if "pause" not in native.done and abs(ax.pause - 1.0) >= 0.02:
                x = scale_pauses(x, sr, 1.0 + (ax.pause - 1.0) * native.dsp_share)
            staged = work / "stage.wav"
            sf.write(str(staged), np.clip(x, -1.0, 1.0), sr, subtype="FLOAT")
            flt = build_filter(spec, native, use_pitch=use_pitch)
            mid = staged
            if flt:
                mid = work / "filtered.wav"
                run = subprocess.run([_ffmpeg(), "-nostdin", "-y", "-v", "error", "-i", str(staged), "-af", flt, "-c:a", "pcm_f32le", str(mid)],
                                     capture_output=True, timeout=600)
                if run.returncode != 0 or not mid.is_file():
                    logger.warning("tone filter failed (%s): %s", flt, run.stderr.decode("utf-8", "replace")[-300:])
                    mid = staged
            target = (TARGET_LUFS if target_lufs is None else float(target_lufs)) + ax.loud
            out = work / "final.wav"
            if not loudness.normalize(mid, out, target=target):
                out = mid
            dest.parent.mkdir(parents=True, exist_ok=True)
            # 16-bit PCM for the narration pipeline; the loudness step already wrote 48 kHz s16, a raw stage is converted here
            if out.suffix == ".wav" and out is mid:
                data, sr2 = sf.read(str(out), dtype="float32")
                sf.write(str(dest), np.clip(data, -1.0, 1.0), sr2, subtype="PCM_16")
            else:
                dest.write_bytes(out.read_bytes())
        return dest if dest.is_file() and dest.stat().st_size > 0 else src
    except Exception as exc:  # noqa: BLE001 — a narration is never lost to the tone layer
        logger.warning("tone post-processing skipped: %s", exc)
        return src
