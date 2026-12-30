"""رفعِ «کج‌شدنِ تصویر در حرکتِ تند» (رولینگ شاتر): خطِ راستِ ستون و در، وقتی گوشی تند می‌چرخد، کج و
لرزان می‌شود؛ این پرونده اندازه‌اش را از خودِ فیلم درمی‌آورد و هر ردیفِ تصویر را سرِ جایش برمی‌گرداند.

`measure(...)` ⇒ `Motion`، `readout_of(...)` ⇒ سهمِ خواندنِ حسگر، `correct(src, out, ...)` ⇒ `Report`.

Rolling-shutter repair for phone footage.

A phone does not take a frame at one moment: it reads the sensor row by row, and
the bottom of the picture is up to 30 ms younger than the top. While the phone
moves, a door leans; while it shakes, the door wobbles like jelly. A stabiliser
(vidstab) moves whole frames and cannot undo either.

**How it is measured.** The camera path p(t) is followed with sparse optical
flow. The readout share r (how much of a frame's time the sensor needs) comes
from the footage itself: between two frames, row u (-0.5 top … +0.5 bottom)
moves by d + r·u·a, a being the change of speed at that moment. So the slope of
the movement over the rows, held against the acceleration, IS r. A zoom, a roll
of the hand or somebody walking through the picture gives a slope too, but one
that does not follow the acceleration, and the correlation says so.

**Nothing is guessed.** Footage without rolling shutter (made by a model, a
screen recording, a camera on a tripod) shows no such relation and is left
exactly as it was; `Report.applied` is False and `Report.reason` says why.

**Which way the sensor reads.** Held upright, a phone reads the picture from one
side to the other, not from top to bottom, and a file that went through a
messenger no longer says how it was held. So both directions (and both signs)
are measured and the one that explains the footage is used.
"""
from __future__ import annotations

import logging
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .ffmpeg import FFMPEG, VideoProcessingError, probe_video

logger = logging.getLogger(__name__)

#: Width the movement is measured at. Sub-pixel flow at 480 px is ~0.2 px at 1080p.
WORK_WIDTH = 480
BANDS = 8                  # horizontal strips the slope is taken over
MIN_POINTS = 5             # tracked points a strip needs before it is believed
MIN_CORRELATION = 0.45     # slope vs. acceleration; made-up footage stays below 0.2
MIN_PAIRS = 12             # moments with enough acceleration to learn from
READOUT = (0.08, 1.15)     # a readout outside this is a wrong measurement, not a phone
MIN_SKEW_PX = 1.5          # at the source size: less is not visible and not worth a re-encode
MAX_ZOOM = 1.06
MAX_SECONDS = 600


@dataclass
class Motion:
    """حرکتِ دوربین در هر قاب: `d` جابه‌جاییِ کل؛ `bands` جابه‌جاییِ هر نوارِ افقی و `columns` هر نوارِ عمودی
    (پیکسل، در اندازهٔ کار)."""

    width: int
    height: int
    fps: float
    d: np.ndarray        # (n-1, 2)
    bands: np.ndarray    # (n-1, BANDS, 2), nan where too little was seen
    columns: np.ndarray  # the same for upright strips (a phone held upright reads sideways)


@dataclass
class Report:
    """نتیجه: انجام شد یا نه، چرا، سهمِ خواندنِ حسگر و بیشترین کج‌شدن به پیکسل."""

    applied: bool = False
    reason: str = ""
    readout: float = 0.0
    correlation: float = 0.0
    sideways: bool = False
    skew_px: float = 0.0
    zoom: float = 1.0
    frames: int = 0
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        """گزارش را برای ذخیره و پنل به dict تبدیل می‌کند."""
        return {"applied": self.applied, "reason": self.reason, "readout": round(self.readout, 3),
                "correlation": round(self.correlation, 3), "sideways": self.sideways, "skew_px": round(self.skew_px, 1),
                "zoom": round(self.zoom, 4), "frames": self.frames}


def _reader(src, w: int, h: int, fps: float, pix: str, start: float, seconds: float):
    """ffmpeg که قاب‌ها را با سرعتِ ثابت و اندازهٔ خواسته‌شده خام بیرون می‌دهد."""
    cmd = [FFMPEG, "-v", "error", "-nostdin"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    if seconds:
        cmd += ["-t", f"{seconds:.3f}"]
    cmd += ["-i", str(src), "-map", "0:v:0", "-vf", f"fps={fps:.6f},scale={w}:{h}:flags=area", "-f", "rawvideo",
            "-pix_fmt", pix, "-"]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def _frames(proc, w: int, h: int, channels: int):
    """قاب‌های خامِ یک خوانندهٔ ffmpeg، یکی‌یکی."""
    size = w * h * channels
    shape = (h, w) if channels == 1 else (h, w, channels)
    while True:
        raw = proc.stdout.read(size)
        if len(raw) < size:
            return
        yield np.frombuffer(raw, np.uint8).reshape(shape)


def measure(src, *, info: dict | None = None, start: float = 0.0, seconds: float = 0.0) -> Motion:
    """حرکتِ دوربین را با دنبال‌کردنِ نقطه‌ها در همهٔ قاب‌ها می‌سنجد."""
    import cv2

    info = info or probe_video(src)
    w = min(WORK_WIDTH, int(info["width"])) // 2 * 2
    h = max(2, round(info["height"] * w / info["width"]) // 2 * 2)
    proc = _reader(src, w, h, info["fps"], "gray", start, seconds)
    prev, moves, bands, columns = None, [], [], []
    try:
        for frame in _frames(proc, w, h, 1):
            if prev is not None:
                total, per = np.zeros(2), np.full((2, BANDS, 2), np.nan)
                points = cv2.goodFeaturesToTrack(prev, 500, 0.01, 7)
                if points is not None and len(points) >= 12:
                    after, ok, _ = cv2.calcOpticalFlowPyrLK(prev, frame, points, None, winSize=(21, 21), maxLevel=4)
                    back, ok2, _ = cv2.calcOpticalFlowPyrLK(frame, prev, after, None, winSize=(21, 21), maxLevel=4)
                    a, b = points.reshape(-1, 2), after.reshape(-1, 2)
                    good = ((ok.ravel() > 0) & (ok2.ravel() > 0)
                            & (np.abs(back.reshape(-1, 2) - a).max(1) < 0.4))
                    a, move = a[good], (b - a)[good]
                    if len(a) >= 12:
                        total = np.median(move, 0)
                        # things that move by themselves (a hand, a passer-by) are not the camera
                        near = np.abs(move - total).max(1) < max(2.0, 0.6 * float(np.abs(total).max()) + 1.0)
                        a, move = a[near], move[near]
                        total = np.median(move, 0)
                        for way, place in enumerate((a[:, 1] / h, a[:, 0] / w)):
                            strip = np.minimum((place * BANDS).astype(int), BANDS - 1)
                            for k in range(BANDS):
                                if (strip == k).sum() >= MIN_POINTS:
                                    per[way, k] = np.median(move[strip == k], 0)
                moves.append(total)
                bands.append(per[0])
                columns.append(per[1])
            prev = frame
    finally:
        proc.stdout.close()
        proc.kill()
        proc.wait()
    if not moves:
        empty = np.zeros((0, BANDS, 2))
        return Motion(w, h, info["fps"], np.zeros((0, 2)), empty, empty)
    return Motion(w, h, info["fps"], np.array(moves), np.array(bands), np.array(columns))


def readout_of(motion: Motion) -> tuple[float, float, int, bool]:
    """(سهمِ خواندنِ حسگر، همبستگی، تعدادِ لحظه‌ها، از پهلو؟)؛ عددِ منفی یعنی از پایین به بالا یا از راست به چپ."""
    rows, sides = _slope(motion.d, motion.bands), _slope(motion.d, motion.columns)
    return (*sides, True) if abs(sides[1]) > abs(rows[1]) else (*rows, False)


def _slope(d: np.ndarray, bands: np.ndarray) -> tuple[float, float, int]:
    """سهمِ خواندن، همبستگی و تعدادِ لحظه‌ها برای یک جهت.

    شیبِ دیده‌شدهٔ حرکت روی نوارها با شیبی مقایسه می‌شود که منحنیِ دوربین با هر سهمِ خواندن پیش‌بینی می‌کند؛
    سهمی که کمترین خطا را دارد جواب است. (نسبتِ سادهٔ شیب به شتاب، لرزشِ تند را بیشتر از واقع نشان می‌داد.)
    """
    n = len(d)
    if n < 6:
        return 0.0, 0.0, 0
    u = (np.arange(BANDS) + 0.5) / BANDS - 0.5
    accel = np.zeros_like(d)
    accel[1:-1] = (d[2:] - d[:-2]) / 2
    rows = []
    for i in range(2, n - 2):
        for axis in (0, 1):
            seen = ~np.isnan(bands[i, :, axis])
            if seen.sum() < 4 or np.ptp(u[seen]) < 0.5 or abs(accel[i, axis]) < 0.25:
                continue
            rows.append((i, axis, np.polyfit(u[seen], bands[i, seen, axis], 1)[0]))
    if len(rows) < MIN_PAIRS:
        return 0.0, 0.0, len(rows)
    index, axes = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
    s = np.array([r[2] for r in rows])
    s = s - np.median(s)
    keep = np.abs(s) < 6 * (np.median(np.abs(s)) + 1e-6)
    index, axes, s = index[keep], axes[keep], s[keep]
    if len(s) < MIN_PAIRS or s.std() < 1e-6:
        return 0.0, 0.0, len(s)
    path = np.vstack([np.zeros(2), np.cumsum(d, 0)])
    pick = np.arange(len(s))

    def predicted(r: float) -> np.ndarray:
        """شیبی که با سهمِ خواندنِ r باید دیده می‌شد."""
        ends = [(_path_at(path, index + 1 + r * e) - _path_at(path, index + r * e))[pick, axes] for e in (-0.4, 0.4)]
        return (ends[1] - ends[0]) / 0.8

    grid = np.arange(-READOUT[1] - 0.1, READOUT[1] + 0.11, 0.025)
    best = float(grid[int(np.argmin([np.abs(s - predicted(r)).mean() for r in grid]))])
    guess = predicted(best or 0.025)
    if guess.std() < 1e-6:
        return best, 0.0, len(s)
    corr = float(np.corrcoef(s, guess)[0, 1])
    return best, corr if best >= 0 else -corr, len(s)


def _path_at(path: np.ndarray, t: np.ndarray) -> np.ndarray:
    """جای دوربین در لحظهٔ `t` (برحسبِ قاب) با منحنیِ نرمِ گذرنده از همهٔ قاب‌ها (Catmull-Rom)."""
    n = len(path)
    t = np.clip(t, 0, n - 1)
    i = np.minimum(t.astype(int), n - 2)
    f = (t - i)[:, None]
    p1, p2 = path[i], path[i + 1]
    p0 = np.where((i > 0)[:, None], path[np.maximum(i - 1, 0)], 2 * p1 - p2)
    p3 = np.where((i + 2 < n)[:, None], path[np.minimum(i + 2, n - 1)], 2 * p2 - p1)
    return p1 + 0.5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0)))


def offsets(path: np.ndarray, frame: int, rows: int, readout: float) -> np.ndarray:
    """برای هر ردیف: چقدر از لحظهٔ میانیِ قاب جابه‌جا دیده شده (x و y، پیکسل)."""
    u = (np.arange(rows) + 0.5) / rows - 0.5
    return _path_at(path, frame + readout * u) - path[frame]


def correct(src, out, *, strength: float = 1.0, start: float = 0.0, seconds: float = 0.0) -> Report:
    """فیلم را اگر واقعاً کج‌شدن دارد درست می‌کند و در `out` می‌نویسد (صدا دست‌نخورده).

    strength: چه سهمی از کج‌شدنِ سنجیده‌شده برداشته شود (۱ = همه). start و seconds: فقط همین تکه، بی‌صدا.
    اگر کاری لازم نباشد `out` نوشته نمی‌شود و `Report.applied` برابرِ False است.
    """
    import cv2

    info = probe_video(src)
    if not info.get("width") or not info.get("fps"):
        raise VideoProcessingError("تصویرِ ویدیو خوانده نشد")
    length = seconds or float(info.get("duration") or 0)
    if length > MAX_SECONDS:
        return Report(reason="ویدیو برای این کار خیلی بلند است")
    motion = measure(src, info=info, start=start, seconds=seconds)
    report = Report(frames=len(motion.d) + 1)
    if len(motion.d) < 8:
        report.reason = "ویدیو برای سنجش خیلی کوتاه است"
        return report
    r, corr, pairs, sideways = readout_of(motion)
    report.readout, report.correlation, report.sideways = r, corr, sideways
    report.extra = {"pairs": pairs}
    if pairs < MIN_PAIRS:
        report.reason = "دوربین تکانِ تندی ندارد؛ کج‌شدنی نیست"
        return report
    if abs(corr) < MIN_CORRELATION or not READOUT[0] <= abs(r) <= READOUT[1]:
        report.reason = "این فیلم کج‌شدنِ رولینگ شاتر ندارد"
        return report
    r *= max(0.0, min(1.0, strength))

    w, h = int(info["width"]) // 2 * 2, int(info["height"]) // 2 * 2
    scale = w / motion.width
    path = np.vstack([np.zeros(2), np.cumsum(motion.d, 0)]) * scale
    if sideways:          # work on the turned picture, so the sensor's lines are always the rows
        w, h, path = h, w, path[:, ::-1]
    skew = np.array([np.abs(offsets(path, i, 9, r)).max(0) for i in range(len(path))])
    report.skew_px = float(2 * np.percentile(skew.max(1), 95))
    if report.skew_px < MIN_SKEW_PX:
        report.reason = "کج‌شدن آن‌قدر کم است که دیده نمی‌شود"
        return report
    # one zoom for the whole film, so the filled edge is never seen and the frame does not breathe
    need = max(np.percentile(skew[:, 0], 98) * 2 / w, np.percentile(skew[:, 1], 98) * 2 / h)
    report.zoom = float(min(MAX_ZOOM, 1 + need))

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    size = (h, w) if sideways else (w, h)
    cmd = [FFMPEG, "-v", "error", "-y", "-nostdin", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % size,
           "-r", f"{info['fps']:.6f}", "-i", "-"]
    if info.get("has_audio") and not seconds:
        cmd += ["-i", str(src), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "copy"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", str(out)]
    reader = _reader(src, *size, info["fps"], "bgr24", start, seconds)
    writer = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    cx, cy = (w - 1) / 2, (h - 1) / 2
    grid_x = ((np.arange(w) - cx) / report.zoom + cx).astype(np.float32)
    rows = (np.arange(h) - cy) / report.zoom + cy
    try:
        for i, frame in enumerate(_frames(reader, *size, 3)):
            if sideways:
                frame = cv2.transpose(frame)
            off = offsets(path, min(i, len(path) - 1), h, r)
            # the row that shows this point was itself read a little earlier or later
            seen = rows + np.interp(rows, np.arange(h), off[:, 1])
            shift = np.stack([np.interp(seen, np.arange(h), off[:, k]) for k in (0, 1)], 1)
            map_x = grid_x[None, :] + shift[:, 0:1].astype(np.float32)
            map_y = np.repeat((rows + shift[:, 1]).astype(np.float32)[:, None], w, 1)
            fixed = cv2.remap(frame, map_x, map_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            writer.stdin.write((cv2.transpose(fixed) if sideways else fixed).tobytes())
    except (BrokenPipeError, OSError) as exc:
        logger.info("rolling shutter writer stopped: %s", exc)
    finally:
        reader.stdout.close()
        reader.kill()
        reader.wait()
        try:
            writer.stdin.close()
        except OSError:
            pass
        error = writer.stderr.read().decode("utf-8", "replace")
        writer.stderr.close()
        writer.wait()
    if writer.returncode or not out.exists() or out.stat().st_size == 0:
        raise VideoProcessingError(f"رفعِ کج‌شدنِ تصویر نشد: {error[-300:]}")
    report.applied = True
    report.reason = "کج‌شدنِ تصویر در حرکتِ دوربین درست شد"
    return report
