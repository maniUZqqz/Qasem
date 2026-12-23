"""سنجشِ عینیِ لحن روی فایلِ صوتی: زیروبمی (F0)، سرعت، روشنیِ طیف، بلندی و مکث (`measure`) و بررسیِ اینکه
چند لحنِ ساخته‌شده از یک جمله «همان‌طور که خواسته شده» از هم فرق دارند (`verify`).

Objective check that a tone really moved the delivery the intended way. Pure numpy/scipy (no model, no network),
so it runs the same on the VPS, in tests and against the files made on the processing node.

Measures (all on the trimmed speech, 10 ms frames):

* **f0_median / f0_range_st** — autocorrelation pitch tracker (60–420 Hz), median of the voiced frames and the spread
  p90−p10 in semitones. Autocorrelation is crude next to Praat/CREPE, but it is monotonic enough to compare two
  renderings of the SAME sentence by the SAME voice — which is the only comparison made here.
* **speech_s / syll_rate / pause_ratio** — duration of the trimmed speech, syllable-nucleus peaks per second of
  speech and the share of internal silence. The same sentence ⇒ a shorter `speech_s` means faster.
* **centroid_hz / tilt_db** — spectral centroid of the voiced frames and the energy above 3 kHz against below it in dB
  (brightness; `verify` uses the tilt because it is the direct counterpart of the 4 kHz shelf).
* **rms_db / rms_var_db** — mean level and its short-term variation (delivery «punch»).

`verify` compares each tone with the neutral rendering and the SIGN (and a fraction of the size) of the change
that the tone's axes promise. Real engines are noisy (Piper is random per run by about ±0.5 s), so the tolerance is
deliberately modest: «moved the right way by at least a quarter of the nominal amount».
"""
from __future__ import annotations

import math
import subprocess
import tempfile
from pathlib import Path

from .tone import NEUTRAL, TONES, ToneSpec


def load_mono(path):
    """فایلِ صوتی (هر قالب) ⇒ (آرایهٔ مونوی float32، نرخِ نمونه)؛ غیرِ wav را ffmpeg می‌خواند."""
    import numpy as np
    import soundfile as sf

    path = Path(path)
    try:
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    except Exception:  # noqa: BLE001 — mp3/m4a: through ffmpeg
        from services.video.ffmpeg import FFMPEG

        with tempfile.TemporaryDirectory(prefix="nm-measure-") as folder:
            tmp = Path(folder) / "x.wav"
            subprocess.run([str(FFMPEG), "-nostdin", "-y", "-v", "error", "-i", str(path), "-ac", "1", "-c:a", "pcm_f32le", str(tmp)],
                           check=True, capture_output=True, timeout=300)
            data, sr = sf.read(str(tmp), dtype="float32", always_2d=True)
    return np.asarray(data.mean(axis=1), dtype=np.float32), int(sr)


def f0_track(x, sr: int, *, fmin: float = 60.0, fmax: float = 420.0, frame_s: float = 0.05, hop_s: float = 0.01, gate_db: float = -38.0):
    """زیروبمیِ هر فریمِ ۱۰ms به هرتز (۰ = بی‌واک)؛ خودهم‌بستگی با درون‌یابیِ سهمی.

    فریم‌های کم‌انرژی (زیرِ `gate_db` نسبت به قلهٔ ۹۵٪) و فریم‌هایی که قلهٔ هم‌بستگی‌شان زیرِ ۰٫۴ است بی‌واک‌اند.
    """
    import numpy as np
    from scipy.signal import resample_poly

    x = np.asarray(x, dtype=np.float32)
    target = 16000
    if sr != target:
        g = math.gcd(sr, target)
        x = resample_poly(x, target // g, sr // g).astype(np.float32)
        sr = target
    flen, hop = int(frame_s * sr), int(hop_s * sr)
    if x.size < flen + hop:
        return np.zeros(0, dtype=np.float32)
    n = (x.size - flen) // hop + 1
    idx = np.arange(flen)[None, :] + hop * np.arange(n)[:, None]
    frames = x[idx] * np.hanning(flen)[None, :]
    frames -= frames.mean(axis=1, keepdims=True)
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    ref = float(np.percentile(rms, 95)) or 1e-6
    gate = ref * (10 ** (gate_db / 20.0))
    size = 1 << int(math.ceil(math.log2(2 * flen)))
    spec = np.fft.rfft(frames, size, axis=1)
    ac = np.fft.irfft(spec * np.conj(spec), size, axis=1)[:, :flen]
    ac0 = ac[:, :1] + 1e-12
    ac = ac / ac0
    # Boersma (1993): divide by the window's own autocorrelation, otherwise the Hann window makes long lags (low pitch)
    # weaker than short ones and the tracker drifts to the second harmonic — a downward pitch shift then barely registers
    win = np.hanning(flen)
    wspec = np.fft.rfft(win, size)
    rw = np.fft.irfft(wspec * np.conj(wspec), size)[:flen]
    rw = rw / rw[0]
    ac = ac / np.maximum(rw[None, :], 0.2)
    lo, hi = int(sr / fmax), min(int(sr / fmin), int(flen * 0.6))
    out = np.zeros(n, dtype=np.float32)
    for i in range(n):
        if rms[i] < gate:
            continue
        seg = ac[i, lo:hi]
        k = int(np.argmax(seg))
        peak = seg[k]
        if peak < 0.4:
            continue
        lag = lo + k
        if 1 <= lag < flen - 1:           # parabolic interpolation around the peak
            a, b, c = ac[i, lag - 1], ac[i, lag], ac[i, lag + 1]
            denom = a - 2 * b + c
            shift = 0.5 * (a - c) / denom if abs(denom) > 1e-9 else 0.0
            lag = lag + max(-1.0, min(1.0, shift))
        out[i] = sr / lag
    return out


def f0_robust(x, sr: int):
    """ردیابیِ دو مرحله‌ایِ زیروبمی: مرحلهٔ اول با بازهٔ باز، مُدِ هیستوگرامِ لگاریتمی را می‌یابد؛ مرحلهٔ دوم فقط
    در بازهٔ ‎−۷٫۵/+۷٫۵ نیم‌پرده‌ایِ همان مُد می‌گردد (خطای اکتاوِ خودهم‌بستگی، به‌ویژه در صداهای بم، حذف می‌شود)."""
    import numpy as np

    first = f0_track(x, sr)
    voiced = first[first > 0]
    if voiced.size < 5:
        return first
    logs = np.log2(voiced)
    bins = np.arange(logs.min() - 0.05, logs.max() + 0.1, 1.0 / 12.0)
    hist, edges = np.histogram(logs, bins=bins)
    smooth = np.convolve(hist, np.ones(3), mode="same")
    mode = 2 ** float(edges[int(np.argmax(smooth))] + 1.0 / 24.0)
    return f0_track(x, sr, fmin=max(50.0, mode * 0.65), fmax=min(450.0, mode * 1.55))


def _smooth_median(f0, width: int = 5):
    """میانهٔ لغزان برای حذفِ پرش‌های اکتاوی (فقط روی فریم‌های واک‌دار)."""
    import numpy as np

    out = f0.copy()
    half = width // 2
    for i in range(len(f0)):
        if f0[i] <= 0:
            continue
        win = f0[max(0, i - half): i + half + 1]
        win = win[win > 0]
        if win.size:
            out[i] = float(np.median(win))
    return out


def measure(path) -> dict:
    """همهٔ سنجه‌ها برای یک فایل ⇒ dict (مقدارهای گردشده). فایلِ بی‌صدا ⇒ `{"error": "silent"}`."""
    import numpy as np
    from scipy.signal import find_peaks

    x, sr = load_mono(path)
    if x.size < sr // 4:
        return {"error": "silent"}
    hop = max(1, int(sr * 0.01))
    n = x.size // hop
    frames = x[: n * hop].reshape(n, hop)
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    ref = float(np.percentile(rms, 95))
    if ref < 1e-4:
        return {"error": "silent"}
    active = rms > ref * (10 ** (-35 / 20.0))
    where = np.where(active)[0]
    if where.size < 5:
        return {"error": "silent"}
    first, last = int(where[0]), int(where[-1])
    span = slice(first, last + 1)
    speech_s = (last - first + 1) * 0.01
    inner_silence = float(np.mean(~active[span]))
    # pitch
    f0 = _smooth_median(f0_robust(x[first * hop: (last + 1) * hop], sr))
    voiced = f0[f0 > 0]
    if voiced.size >= 5:
        f0_med = float(np.median(voiced))
        p10, p90 = float(np.percentile(voiced, 10)), float(np.percentile(voiced, 90))
        f0_range = 12.0 * math.log2(max(p90, 1.0) / max(p10, 1.0))
    else:
        f0_med, f0_range = 0.0, 0.0
    # level
    db = 20 * np.log10(rms[span][active[span]] + 1e-9)
    rms_db, rms_var = float(np.mean(db)), float(np.std(db))
    # brightness: centroid over the voiced part
    seg = x[first * hop: (last + 1) * hop]
    win = 1024
    centroids = []
    freqs = np.fft.rfftfreq(win, 1.0 / sr)
    for s in range(0, max(1, seg.size - win), win // 2):
        part = seg[s: s + win]
        if part.size < win or float(np.sqrt(np.mean(part ** 2))) < ref * 0.3:
            continue
        mag = np.abs(np.fft.rfft(part * np.hanning(win)))
        if mag.sum() > 0:
            centroids.append(float((freqs * mag).sum() / mag.sum()))
    centroid = float(np.mean(centroids)) if centroids else 0.0
    # spectral tilt: energy above 3 kHz against below it (dB) over the speech — the direct counterpart of the 4 kHz shelf
    mag_all = np.abs(np.fft.rfft(seg[: (seg.size // win) * win].reshape(-1, win) * np.hanning(win), axis=1)) ** 2 if seg.size >= win else None
    if mag_all is not None and mag_all.size:
        power = mag_all.sum(axis=0)
        hi, lo = float(power[freqs >= 3000].sum()), float(power[(freqs >= 80) & (freqs < 3000)].sum())
        tilt = 10 * math.log10((hi + 1e-12) / (lo + 1e-12))
    else:
        tilt = 0.0
    # rate: syllable-nucleus peaks of the smoothed envelope
    env = np.convolve(rms[span], np.ones(5) / 5.0, mode="same")
    peaks, _ = find_peaks(env, height=0.25 * env.max(), distance=8, prominence=0.12 * env.max())
    talk_s = max(0.3, speech_s * (1.0 - inner_silence))
    return {
        "speech_s": round(speech_s, 3), "pause_ratio": round(inner_silence, 3), "syll_rate": round(len(peaks) / talk_s, 2),
        "f0_median": round(f0_med, 1), "f0_range_st": round(f0_range, 2), "centroid_hz": round(centroid, 1), "tilt_db": round(tilt, 2),
        "rms_db": round(rms_db, 2), "rms_var_db": round(rms_var, 2), "voiced_frames": int(voiced.size),
    }


def measure_median(paths) -> dict:
    """میانهٔ سنجه‌های چند خروجیِ هم‌لحنِ یک جمله (موتورهای تصادفی مثلِ Piper از اجرا به اجرا کمی فرق دارند)."""
    import numpy as np

    rows = [m for m in (measure(p) for p in paths) if not m.get("error")]
    if not rows:
        return {"error": "silent"}
    out = {k: round(float(np.median([r[k] for r in rows])), 3) for k in rows[0]}
    out["takes"] = len(rows)
    return out


def lufs(path) -> float | None:
    """بلندیِ یکپارچه (LUFS) با ffmpeg؛ ناموفق ⇒ None."""
    from . import loudness

    m = loudness.measure(path)
    return None if not m else float(m.get("input_i"))


# ---------------------------------------------------------------------------------------- verification


def expected(spec: ToneSpec) -> dict:
    """جهتِ تغییری که محورهای یک لحن وعده می‌دهند ⇒ {pitch_st, rate_ratio, bright}؛ مقدارِ ۰ = بدونِ ادعا."""
    ax = spec.axes()
    return {"pitch_st": round(ax.pitch, 2), "rate_ratio": round(1.0 / (1.0 + ax.rate / 100.0), 3), "bright_db": round(ax.bright, 2)}


def verify(results: dict[str, dict], baseline: str = NEUTRAL, *, fraction: float = 0.25, specs: dict | None = None, skip: tuple = ()) -> dict:
    """هر لحن را با خروجیِ خنثی مقایسه می‌کند.

    results: {کلیدِ لحن: خروجیِ `measure`}؛ specs: {کلید: ToneSpec} (پیش‌فرض: شدتِ متوسط).
    خروجی: {"ok": bool، "tones": {کلید: {"checks": {...}, "ok": bool}}}. هر محورِ بزرگ‌تر از آستانه باید هم‌جهت و
    `skip` (۱۲/۲۲): محورهایی که این مسیر عمداً دست نمی‌زند (صدای کلون‌شده: ``("pitch",)``) و سنجیده نمی‌شوند.
    دست‌کم `fraction` از اندازهٔ اسمی جابه‌جا شده باشد. محور با ادعای کوچک (|pitch|<0.5 نیم‌پرده، |rate|<3٪، |bright|<1dB) بررسی نمی‌شود.
    """
    base = results.get(baseline)
    out = {"ok": True, "baseline": baseline, "tones": {}}
    if not base or base.get("error"):
        return {"ok": False, "baseline": baseline, "tones": {}, "error": "baseline missing"}
    for key, got in results.items():
        if key == baseline:
            continue
        spec = (specs or {}).get(key) or ToneSpec(key)
        exp = expected(spec)
        checks = {}
        if got.get("error"):
            out["tones"][key] = {"ok": False, "checks": {}, "error": got["error"]}
            out["ok"] = False
            continue
        if "pitch" not in skip and abs(exp["pitch_st"]) >= 0.5 and base["f0_median"] > 0 and got["f0_median"] > 0:
            diff = 12.0 * math.log2(got["f0_median"] / base["f0_median"])
            checks["pitch"] = {"expected_st": exp["pitch_st"], "measured_st": round(diff, 2),
                               "ok": diff * exp["pitch_st"] > 0 and abs(diff) >= fraction * abs(exp["pitch_st"])}
        rate_pct = (1.0 / exp["rate_ratio"] - 1.0) * 100.0
        if abs(rate_pct) >= 3.0 and base["speech_s"] > 0:
            ratio = got["speech_s"] / base["speech_s"]
            measured_pct = (1.0 / ratio - 1.0) * 100.0
            checks["rate"] = {"expected_pct": round(rate_pct, 1), "measured_pct": round(measured_pct, 1),
                              "ok": measured_pct * rate_pct > 0 and abs(measured_pct) >= fraction * abs(rate_pct)}
        if abs(exp["bright_db"]) >= 1.0 and "tilt_db" in base:
            diff = got["tilt_db"] - base["tilt_db"]
            checks["bright"] = {"expected_db": exp["bright_db"], "measured_tilt_db": round(diff, 2), "ok": diff * exp["bright_db"] > 0}
        ok = all(c["ok"] for c in checks.values()) if checks else True
        out["tones"][key] = {"ok": ok, "checks": checks, "measured": got}
        out["ok"] = out["ok"] and ok
    return out
