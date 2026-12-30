"""«نگاه به فیلم»: هر نیم‌ثانیه از فیلمِ مشتری چقدر قشنگ، روشن، تیز، پرحرکت و بی‌لرزش است: `measure`،
`beauty`، `best_window`. و «این صدا حرف‌زدن است یا صدای محیط؟»: `speech_like`.

A look at the raw footage before a single cut is made.  Everything here is an ABSOLUTE number (never «compared with the rest of
this clip»), because its use is to compare one take with another: which of six takes opens the ad, which one is left out.

Why it exists (1405/10/09, six real garden-sprinkler takes): the old moment score was normalised inside each clip, so a grey
half-empty sky and a jet of water over a sunlit lawn both had a «best second» of 1.0 and the sky opened the ad.  And the hiss
of water was taken for a person talking, so the shots were stretched «not to cut a word off».
"""
from __future__ import annotations

import logging
import subprocess

import numpy as np

logger = logging.getLogger(__name__)

FPS = 4.0                    # samples per second
STEP = 0.5                   # one row per half second
THUMB_W = 200
MAX_SECONDS = 180.0
#: what each quality weighs in `beauty`; shake is taken off
WEIGHTS = {"colour": 0.28, "light": 0.28, "sharp": 0.18, "move": 0.26}
SHAKE_COST = 0.45


def _thumbs(path, seconds: float, src_w: int, src_h: int) -> np.ndarray:
    """بندانگشتی‌های BGR با `FPS` قاب در ثانیه؛ آرایهٔ (n, h, w, 3)."""
    from services.video.ffmpeg import FFMPEG

    from ..sourcecolour import look_filter

    th = max(2, int(round(THUMB_W * src_h / max(1, src_w) / 2)) * 2)
    colour = look_filter(path)
    cmd = [FFMPEG, "-v", "error", "-t", f"{seconds:.3f}", "-i", str(path), "-an", "-vf", f"fps={FPS:g},scale={THUMB_W}:{th}:flags=area" + (f",{colour}" if colour else ""),
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=180, check=False).stdout
    size = THUMB_W * th * 3
    n = len(raw) // size
    return np.frombuffer(raw[: n * size], dtype=np.uint8).reshape(n, th, THUMB_W, 3) if n else np.zeros((0, th, THUMB_W, 3), np.uint8)


def _colourful(bgr: np.ndarray) -> float:
    """پررنگیِ تصویر (Hasler–Süsstrunk)، ۰..۱."""
    b, g, r = (bgr[..., i].astype(np.float32) for i in range(3))
    rg, yb = r - g, 0.5 * (r + g) - b
    m = float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))
    return min(1.0, m / 60.0)


def _light(gray: np.ndarray) -> float:
    """نورِ درست، ۰..۱: میانه‌ای نه تاریک و نه سوخته؛ سطحِ سفیدِ بی‌جزئیات (آسمانِ خالی، پنجرهٔ سوخته) نمره کم می‌کند."""
    mid = float(np.median(gray))
    level = 1.0 if 62 <= mid <= 168 else mid / 62.0 if mid < 62 else max(0.0, 1 - (mid - 168) / 70.0)
    return max(0.0, level * (1 - 1.6 * float((gray > 243).mean())))


def measure(path, duration: float, size: tuple[int, int] | None = None, *, frames: np.ndarray | None = None) -> list[dict]:
    """[{t, colour, light, sharp, move, shake, beauty, cx, cy, top, low}] one row per `STEP` seconds.
    `cx, cy` = where the picture moves (0..1); `top`/`low` = how busy the upper and the lower text band is (0 = calm: words can sit there).
    `frames` (at `FPS`) is injectable for tests."""
    import cv2

    if frames is None:
        if not size:
            from .. import reframe

            size = reframe._probe_size(path)
        frames = _thumbs(path, min(float(duration), MAX_SECONDS), *size)
    n = len(frames)
    if n < 2:
        return []
    gray = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]
    h, w = gray[0].shape
    win = cv2.createHanningWindow((w, h), cv2.CV_32F)
    shifts, moves, spots = [(0.0, 0.0)], [0.0], [(0.5, 0.5)]
    for a, b in zip(gray, gray[1:]):
        (dx, dy), sure = cv2.phaseCorrelate(a.astype(np.float32), b.astype(np.float32), win)
        if sure < 0.08 or abs(dx) > w * 0.3 or abs(dy) > h * 0.3:
            dx = dy = 0.0                                            # nothing in common between the two: a cut or a wild swing, not a measured pan
        still = cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), (w, h), borderMode=cv2.BORDER_REPLICATE)      # the camera's own move taken out
        diff = cv2.GaussianBlur(cv2.absdiff(still, b), (0, 0), 2.0).astype(np.float32)
        shifts.append((dx / w, dy / h))
        moves.append(float(diff.mean()))
        strong = np.where(diff > max(4.0, float(np.percentile(diff, 92))), diff, 0)
        mass = float(strong.sum())
        spots.append((float((strong.sum(0) * np.arange(w)).sum() / mass / w), float((strong.sum(1) * np.arange(h)).sum() / mass / h)) if mass > 1 else spots[-1])
    moves[0], spots[0] = moves[1], spots[1]
    per = int(round(FPS * STEP))
    rows = []
    for k in range(0, n, per):
        idx = range(k, min(n, k + per))
        bgr, g = frames[k], gray[k]
        edges = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F)), (0, 0), 3.0)
        jolt = max((float(np.hypot(shifts[i][0] - shifts[i - 1][0], shifts[i][1] - shifts[i - 1][1])) for i in idx if i >= 1), default=0.0)
        row = {"t": round(k / FPS, 2), "colour": _colourful(bgr), "light": _light(g),
               "sharp": min(1.0, float(np.log1p(cv2.Laplacian(g, cv2.CV_32F).var()) / np.log1p(6000.0))),
               "move": min(1.0, float(np.mean([moves[i] for i in idx])) / 7.0), "shake": min(1.0, jolt / 0.045),
               "cx": float(np.mean([spots[i][0] for i in idx])), "cy": float(np.mean([spots[i][1] for i in idx])),
               "top": min(1.0, float(edges[int(h * .12): int(h * .36)].mean()) / 60.0), "low": min(1.0, float(edges[int(h * .58): int(h * .80)].mean()) / 60.0)}
        row["beauty"] = beauty(row)
        rows.append({key: round(v, 3) for key, v in row.items()})
    return rows


def beauty(row: dict) -> float:
    """یک نمرهٔ ۰..۱ برای نیم‌ثانیه: رنگ، نور، تیزی و حرکت، منهای لرزش."""
    return max(0.0, sum(row[k] * w for k, w in WEIGHTS.items()) - SHAKE_COST * row["shake"])


def per_second(rows: list[dict]) -> list[float]:
    """نمرهٔ هر ثانیه از روی ردیف‌های نیم‌ثانیه‌ای (همان شکلی که `analyze.best_windows` می‌خواهد)."""
    per = int(round(1 / STEP))
    return [round(float(np.mean([r["beauty"] for r in rows[i:i + per]])), 3) for i in range(0, len(rows), per)]


def best_window(rows: list[dict], length: float, duration: float, *, taken: list | None = None, edge: float = 0.4) -> dict | None:
    """The best `length` seconds of one take: {"s","e","score","top","low","cx","cy","move"}, clear of the spans in `taken`.
    The first and last `edge` seconds are left out when the take is long enough: that is the thumb on the record button."""
    if not rows:                                                     # the take could not be measured
        return None
    pad = edge if duration >= length + 2 * edge else 0.0
    last = duration - pad - length
    if last < pad - 1e-6:
        if duration < length - 0.02:
            return None
        pad = last = max(0.0, duration - length)
    best = None
    s = pad
    while s <= last + 1e-6:
        e = s + length
        if not any(s < b - 0.05 and e > a + 0.05 for a, b in taken or []):
            got = [r for r in rows if r["t"] + STEP > s + 0.05 and r["t"] < e - 0.05] or rows[-1:]
            score = float(np.mean([r["beauty"] for r in got])) - 0.25 * max(r["shake"] for r in got)
            if best is None or score > best["score"] + 1e-6:
                best = {"s": round(s, 3), "e": round(e, 3), "score": round(score, 4), **{k: round(float(np.mean([r[k] for r in got])), 3) for k in ("top", "low", "cx", "cy", "move", "shake")}}
        s += 0.25
    return best


# --------------------------------------------------------------- is this sound a person talking?

SR = 8000
VOICED = 0.52                # a 40 ms frame is «voiced» when its waveform repeats itself at least this much at a voice's pitch
MIN_VOICED = 0.40            # share of the loud frames that must be voiced (measured: narration 0.97-1.0, six recordings of water 0.01-0.26)


def voiced_share(x: np.ndarray, sr: int = SR) -> float:
    """چه سهمی از قاب‌های بلندِ صدا «واک‌دار» است (موج با دورهٔ ۷۵ تا ۳۵۰ هرتز تکرار می‌شود). گویندهٔ ضبط‌شده ۰٫۹۷ به بالا، صدای آب حداکثر ۰٫۲۶."""
    n, hop = int(sr * 0.04), int(sr * 0.02)
    if x.size < n * 8:
        return 0.0
    frames = np.lib.stride_tricks.sliding_window_view(x.astype(np.float32), n)[::hop]
    frames = frames - frames.mean(1, keepdims=True)
    power = (frames ** 2).mean(1)
    frames = frames[power > max(1e-7, float(np.percentile(power, 90)) * 0.06)]
    if len(frames) < 6:
        return 0.0
    spec = np.fft.rfft(frames * np.hanning(n), 2 * n)
    ac = np.fft.irfft(np.abs(spec) ** 2)[:, :n]
    taper = np.fft.irfft(np.abs(np.fft.rfft(np.hanning(n), 2 * n)) ** 2)[:n]
    ac = ac / (ac[:, :1] + 1e-9) / (taper / taper[0] + 1e-3)
    lo, hi = int(sr / 350), int(sr / 75)
    return float((ac[:, lo:hi].max(1) > VOICED).mean())


def speech_like(path, spans: list, *, seconds: float = 40.0) -> bool:
    """آیا صدای این بازه‌ها حرف‌زدن است، نه صدای آب و باد و خیابان؟ نشنیدن (خطای ffmpeg) ⇒ True: کلمهٔ کسی از روی حدس بریده نمی‌شود."""
    from services.video.ffmpeg import FFMPEG

    if not spans:
        return False
    a = float(spans[0][0])
    try:
        raw = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{a:.2f}", "-t", f"{seconds:g}", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                             capture_output=True, stdin=subprocess.DEVNULL, timeout=60, check=False).stdout
        x = np.frombuffer(raw[: len(raw) // 4 * 4], dtype=np.float32)
        return True if x.size < SR // 2 else voiced_share(x) >= MIN_VOICED
    except Exception as exc:  # noqa: BLE001
        logger.info("speech_like(%s): %s", path, exc)
        return True
