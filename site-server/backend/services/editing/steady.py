"""لرزش‌گیرِ یک قطعه از تایم‌لاین. فیلمِ گوشی در دست گرفته می‌شود و می‌لرزد؛ لرزش بیشتر از هر چیزِ دیگر فیلم را «خانگی» نشان می‌دهد.

The per-clip stabiliser of the timeline (the whole-video tool «stabilize» of `tools.py` is another thing: it works on ONE finished film).

A clip with `steady: true` is not filtered inside the big graph, because vidstab needs two passes over the frames. Instead `apply` makes, just before a final
render, a steadied copy of only the seconds the clip uses (plus a little at both ends), keeps it in the media cache, and points the clip at it. Everything after
that (reframe, colour, speed, the render node) sees an ordinary video file.

* the rolling-shutter lean (`services.video.rolling_shutter`) is straightened first, because vidstab moves whole frames and cannot undo it;
* HDR phone video becomes ordinary colour here (`sourcecolour`), so the copy is always BT.709 with its tags;
* a copy that did not come out steadier than the original is thrown away and the original is used (measured with the same ruler that chose the clip).

`WORTH` is where a take starts to need this. Measured 1405/10/09 with `footage.measure` (mean «shake» of the seconds used): a phone on a tripod 0.02-0.06, a calm
hand 0.10-0.15, a walking hand 0.45-0.80; after this file: 0.03, 0.05 and 0.09.
"""
from __future__ import annotations

import dataclasses
import logging
import subprocess
import tempfile
from pathlib import Path

from . import media_cache, sourcecolour

logger = logging.getLogger(__name__)

WORTH = 0.10                 # mean shake from which a clip is worth steadying
CALM = 0.03                  # under this the camera stood on something: nothing to do, also when the owner switched it on by hand
PAD = 0.4                    # seconds kept before and after the clip, so its edges can still be trimmed or cross-faded
LONGEST = 60.0               # a longer clip is left as it is (minutes of work for one export)
CROP = (2.0, 12.0)           # least and most of the picture (percent) that may go to the edges of a steadied film


def shake_of(path, start: float, end: float, *, size=None) -> float:
    """میانگینِ لرزشِ دستِ فیلم‌بردار در این ثانیه‌ها (۰ = سه‌پایه، ۱ = خیلی لرزان)؛ سنجیده نشد ⇒ ۰."""
    from .director import footage

    try:
        rows = [r for r in footage.measure(path, float(end), size) if r["t"] + footage.STEP > start and r["t"] < end]
        return round(sum(r["shake"] for r in rows) / len(rows), 3) if rows else 0.0
    except Exception as exc:  # noqa: BLE001 — سنجش نشد: فیلم همان که هست می‌ماند
        logger.info("shake of %s not measured: %s", path, exc)
        return 0.0


def crop_needed(path, start: float, seconds: float, smooth: int, *, frames=None) -> float:
    """چند درصد بزرگ‌نمایی لازم است تا مسیرِ نرمِ دوربین جا شود (حدودِ `CROP`).

    The current libvidstab (both our ffmpegs) plans the camera path INSIDE the zoom it is given: with the old `zoom=1` it could move the picture by half a percent
    and strong shake stayed (mean step 7.7 px -> 6.7 px of a 640 px frame; with 9-12 percent -> 0.0-0.8 px). So the room is measured first: how far the real
    path of the camera leaves its own smoothed path. `frames` (n, h, w gray) is injectable for tests."""
    import cv2
    import numpy as np

    from services.video.ffmpeg import FFMPEG

    if frames is None:
        w, h = 192, 192                                                       # the shares of width and height are what counts, not the shape
        raw = subprocess.run([FFMPEG, "-v", "error", "-nostdin", "-ss", f"{start:.3f}", "-t", f"{min(seconds, LONGEST):.3f}", "-i", str(path), "-an", "-vf", f"scale={w}:{h}:flags=area,format=gray",
                              "-f", "rawvideo", "-"], capture_output=True, stdin=subprocess.DEVNULL, timeout=300, check=False).stdout
        frames = np.frombuffer(raw[:len(raw) // (w * h) * w * h], np.uint8).reshape(-1, h, w)
    if len(frames) < 4:
        return CROP[0]
    h, w = frames[0].shape
    win, at, path_ = cv2.createHanningWindow((w, h), cv2.CV_32F), np.zeros(2), [np.zeros(2)]
    for a, b in zip(frames, frames[1:]):
        (dx, dy), sure = cv2.phaseCorrelate(a.astype(np.float32), b.astype(np.float32), win)
        if sure >= 0.08 and abs(dx) < w * 0.3 and abs(dy) < h * 0.3:          # otherwise a cut or a wild swing: no measured step
            at = at + (dx / w, dy / h)
        path_.append(at)
    line = np.asarray(path_)
    r = max(2, int(smooth))
    kernel = np.exp(-0.5 * (np.arange(-2 * r, 2 * r + 1) / (0.6 * r)) ** 2)
    edge = np.pad(line, ((2 * r, 2 * r), (0, 0)), mode="edge")
    calm = np.stack([np.convolve(edge[:, i], kernel / kernel.sum(), mode="valid") for i in (0, 1)], axis=1)
    return round(float(np.clip(220.0 * np.percentile(np.abs(line - calm).max(axis=1), 98), *CROP)), 1)


def _straight(src: Path, out: Path, start: float, seconds: float) -> Path | None:
    """اگر این ثانیه‌ها «کج‌شدنِ رولینگ‌شاتر» دارد نسخهٔ صاف‌شده را می‌سازد؛ وگرنه None."""
    from services.video import rolling_shutter

    try:
        return out if rolling_shutter.correct(src, out, start=start, seconds=seconds).applied else None
    except Exception as exc:  # noqa: BLE001 — لرزش‌گیری بی آن هم انجام می‌شود
        logger.info("rolling shutter skipped for %s: %s", src.name, exc)
        return None


def window(path, start: float, end: float, *, fps: float = 0.0) -> tuple[Path, float]:
    """نسخهٔ بی‌لرزشِ ثانیه‌های `start` تا `end` با صدای خودش؛ خروجی: (فایل، ثانیه‌ای از فایل که همان `start` است). در کش می‌ماند."""
    from services.video.ffmpeg import FFMPEG, _run, filter_path, probe_video

    src = Path(path)
    fps = fps or float(probe_video(src).get("fps") or 30.0)              # the smoothing is counted in frames: 0.42 s of a 60 fps take is twice as many
    a = max(0.0, float(start) - PAD)
    seconds = float(end) + PAD - a
    smooth = max(8, min(40, round(0.42 * fps)))
    key = media_cache._key(src, "steady-v2", a=round(a, 2), n=round(seconds, 2), smooth=smooth)
    dest = media_cache.cache_dir() / f"steady-{key}.mp4"
    with media_cache._lock_for(key):
        if dest.exists() and dest.stat().st_size:
            media_cache._touch(dest)
            return dest, float(start) - a
        with tempfile.TemporaryDirectory(prefix="nm-steady-") as work:
            fixed = _straight(src, Path(work) / "straight.mkv", a, seconds)
            head = ["-i", str(fixed)] if fixed else ["-ss", f"{a:.3f}", "-t", f"{seconds:.3f}", "-i", str(src)]
            colour = sourcecolour.look_filter(src)               # the straightened copy carries no colour tags; the original says what it is
            pre = f"{colour},format=yuv420p" if colour else "format=yuv420p"
            trf, tmp = Path(work) / "moves.trf", Path(work) / "out.mp4"
            _run([FFMPEG, "-v", "error", "-nostdin", "-y", "-threads", "2", *head, "-vf", f"{pre},vidstabdetect=shakiness=6:accuracy=12:result={filter_path(trf)}", "-an", "-f", "null", "-"])
            room = crop_needed(fixed or src, 0.0 if fixed else a, seconds, smooth)
            _run([FFMPEG, "-v", "error", "-nostdin", "-y", "-threads", "2", *head, "-ss", f"{a:.3f}", "-t", f"{seconds:.3f}", "-i", str(src), "-filter_complex",
                  f"[0:v]{pre},vidstabtransform=input={filter_path(trf)}:smoothing={smooth}:optzoom=0:zoom={room:g}:interpol=bicubic,unsharp=5:5:0.4:3:3:0.2,{sourcecolour.TAGGED}[v]",
                  "-map", "[v]", "-map", "1:a:0?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", *sourcecolour.TAGS,
                  "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)])
            media_cache._write_atomic(dest, tmp.read_bytes())
    media_cache._maybe_cleanup()
    return dest, float(start) - a


def can(clip) -> bool:
    """آیا این قطعه لرزش‌گیر می‌پذیرد: فیلمِ معمولی، نه فریمِ ثابت، نه قطعه‌ای که ماسک یا ماتِ دنبال‌کننده دارد (آن‌ها روی تصویرِ خام کشیده شده‌اند)."""
    return (clip.kind == "video" and clip.end is not None and not (clip.freeze or clip.nested or clip.matte_file or clip.segs)
            and 0.3 <= clip.end - clip.start <= LONGEST)


def apply(timeline, *, notes: list | None = None, progress=None):
    """تایم‌لاینی که قطعه‌های `steady`ِ آن به نسخهٔ بی‌لرزششان اشاره می‌کنند (ورودی دست نمی‌خورد). قطعه‌ای که نشد خام می‌ماند و در `notes` گفته می‌شود."""
    want = [c for t in timeline.tracks if t.kind == "video" and not t.hidden for c in t.clips if getattr(c, "steady", False) and can(c)]
    if not want:
        return timeline
    done, better = {}, 0
    for i, c in enumerate(want):
        if progress is not None:
            progress(i / len(want))
        try:
            size = (c.src_w, c.src_h) if c.src_w and c.src_h else None
            before = shake_of(c.source, c.start, c.end, size=size)
            if before < CALM:
                continue
            file, at = window(c.source, c.start, c.end)
            if shake_of(file, at, at + c.end - c.start) <= 0.85 * before:
                stop = at + c.end - c.start
                spare = min(PAD, max(0.0, c.src_len - c.end)) if c.src_len else 0.0          # what a cross-fade may still use after the out point
                done[id(c)] = dataclasses.replace(c, source=str(file), start=round(at, 3), end=round(stop, 3), src_len=round(stop + spare, 3), steady=False)
                better += 1
        except Exception as exc:  # noqa: BLE001 — فیلمِ کمی لرزان بهتر از خروجیِ نساخته است
            logger.warning("clip %s of %s not steadied: %s", i, c.source, exc)
            if notes is not None:
                notes.append("لرزش‌گیریِ یک قطعه نشد؛ همان فیلمِ خام آمد.")
    logger.info("steady: %d of %d clips", better, len(want))
    if not done:
        return timeline
    tracks = [dataclasses.replace(t, clips=[done.get(id(c), c) for c in t.clips]) for t in timeline.tracks]
    return dataclasses.replace(timeline, tracks=tracks)
