"""درازتر کردنِ نما: از آخرین فریمِ ویدیو چند ثانیهٔ تازه ساخته و به ته‌اش چسبانده می‌شود.

فرقش با «بازسازیِ تکه»: آنجا بازه‌ای از وسط عوض می‌شود و مدل باید به فریمِ بعد از بازه برسد؛ اینجا بعد از تکه چیزی نیست، پس فقط یک سر دارد.
همان طرح (plan.make_plan)، همان ساختِ تکه (stitch.build_piece) و همان سنجشِ درز (seams.measure) به کار می‌رود؛ فقط ویدیو برای آن‌ها
«چند فریم درازتر» نشان داده می‌شود (longer_info). کارِ تازهٔ این فایل چسباندن به ته است.

تابع‌ها:
    longer_info(info, count)      ⇒ همان info با count فریمِ دیگر در پایان
    make_plan(info, count, **kw)  ⇒ طرحِ تولید برای فریم‌های n … n+count-1
    tone_track(plan, gen, ref)    ⇒ اصلاحِ رنگِ هر فریمِ مدل، تا نور و کنتراست بعد از چسب عوض نشود
    append(base, info, piece, count, out_path, work) ⇒ ویدیوی درازتر + گزارشِ وارسی‌ها

صدا: صدای اصلی تا پایانِ خودش می‌ماند و بعد از آن بی‌صداست؛ برای پر کردنش همان «صدای بازه» ِ بازسازی به کار می‌رود.
فراخوان: apps/regen/services.py (mode="extend"). آزمون: apps/regen/tests_extend.py.
"""
from __future__ import annotations

import logging
import subprocess
import time
from pathlib import Path

import numpy as np

from . import assemble as asm
from . import media, stitch
from . import plan as planmod
from .media import FFMPEG, MediaError

logger = logging.getLogger(__name__)

#: طولِ افزودنی در هر بار (ثانیه)؛ بلندتر از این، تصویر کم‌کم از صحنهٔ اصلی دور می‌شود
MIN_SECONDS, MAX_SECONDS = 1.0, 10.0


def longer_info(info: dict, count: int) -> dict:
    """همان مشخصات با `count` فریمِ دیگر در پایان (زمان‌ها با فاصلهٔ آخرین دو فریم ادامه می‌یابد). ورودی دست نمی‌خورد."""
    out = dict(info, n_frames=int(info["n_frames"]) + int(count))
    pts = list(info.get("frame_pts") or [])
    if len(pts) >= 2:
        step = max(1, round((pts[-1] - pts[0]) / (len(pts) - 1)))
        out["frame_pts"] = pts + [pts[-1] + step * (i + 1) for i in range(int(count))]
    return out


def make_plan(info: dict, count: int, **kw) -> dict:
    """طرحِ ساختِ `count` فریمِ تازه بعد از پایانِ ویدیو. kw همان گزینه‌های plan.make_plan است (engine، quality، context، max_seconds).
    ترکیب با فریم‌های قبلی معنی ندارد (آنجا فریمی نیست)، پس blend همیشه صفر است."""
    n = int(info["n_frames"])
    kw["blend"] = 0
    return planmod.make_plan(longer_info(info, count), n, n + int(count) - 1, **kw)


#: مدل از همان فریمِ اولِ تازه تصویر را پرکنتراست‌تر و سیرتر می‌کند (سنجیده روی دو فیلمِ واقعی، ۱۴۰۵/۱۰/۰۷)؛ تا این تعداد فریم کامل
#: به رنگِ پایانِ ویدیو برگردانده می‌شود، بعد از آن نیمی از اصلاح ثابت می‌ماند تا تغییرِ واقعیِ صحنه (دور شدنِ دوربین، دیوارِ تازه) خنثی نشود
TONE_HOLD = 16
TONE_GAIN = (0.5, 1.5)


def tone_track(plan: dict, gen, ref: np.ndarray) -> np.ndarray:
    """اصلاحِ رنگِ هر فریمِ مدل (۰…G) نسبت به `ref` = آخرین فریمِ ویدیو؛ برای stitch.build_piece(track=…).

    خروجی آرایهٔ (G+1, 2, 3): بهره و انحرافِ سه کانالِ Lab. با میانهٔ سه فریم هموار می‌شود تا تصویر سوسو نزند."""
    total = int(plan["G"]) + 1
    aim_mean, aim_std = stitch.lab_stats(ref)
    stats = np.array([stitch.lab_stats(gen[k]) for k in range(total)], np.float32)          # (G+1, 2, 3)
    soft = stats.copy()
    for k in range(1, total):
        soft[k] = stats[max(1, k - 2):k + 3].mean(axis=0)                                   # فریمِ ۰ همان فریمِ منبع است و جدا می‌ماند
    held = soft[max(1, TONE_HOLD // 2):TONE_HOLD + 1].mean(axis=0) if total > TONE_HOLD else soft[-1]
    out = np.zeros((total, 2, 3), np.float32)
    for k in range(total):
        w = 0.5 * min(1.0, max(0.0, (k - TONE_HOLD) / TONE_HOLD))
        mean, std = (1 - w) * soft[k] + w * held
        gain = np.clip(aim_std / std, *TONE_GAIN)
        # بعد از TONE_HOLD میانگین از روی «held» حساب می‌شود ولی فریم میانگینِ خودش را دارد، پس تغییرِ واقعیِ نور نیمه می‌ماند
        out[k] = gain, aim_mean - gain * mean
    return out


def _encode_tail(piece: Path, info: dict, out: Path, count: int, on_progress) -> None:
    """تکه با همان تنظیمِ x264 ِ منبع، تا بی رمزگذاریِ دوباره به آن بچسبد."""
    fps = media.fps_of(info)
    media.run_with_progress(
        [FFMPEG, "-v", "error", "-y", "-i", piece, "-map", "0:v:0", "-an", "-c:v", "libx264", *asm.profile_args(info),
         "-x264-params", asm.x264_params(info["x264"], info), "-pix_fmt", media.target_pix_fmt(info),
         *media.color_tags(info, present_only=True), "-r", f"{fps.numerator}/{fps.denominator}",
         "-video_track_timescale", str(info["timescale"]), out], total_frames=count, on_progress=on_progress)


def _join(base: Path, info: dict, piece: Path, count: int, out: Path, work: Path, on_progress) -> str:
    """تصویرِ درازتر، بی صدا، در `out`. خروجی: خالی اگر بی رمزگذاریِ دوباره شد، وگرنه دلیلِ نشدنش."""
    why = asm.smart_possible(info)
    if not why:
        try:
            tail = work / "tail.mp4"
            _encode_tail(piece, info, tail, count, on_progress)
            src, new = asm._parameter_sets(base), asm._parameter_sets(tail)
            if src and src == new:
                head = work / "head.mp4"
                media.run([FFMPEG, "-v", "error", "-y", "-i", base, "-map", "0:v:0", "-an", "-c", "copy", head], timeout=1800)
                lst = work / "ext.txt"
                lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in (head, tail)), "utf-8")
                media.run([FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-map", "0:v", "-c", "copy", out], timeout=1800)
                if media.count_frames(out) == info["n_frames"] + count and not media.decode_check(out):
                    return ""
                why = "اتصالِ مستقیم وارسی را رد کرد"
            else:
                why = "SPS/PPS ِ تکهٔ تازه با منبع یکی نشد"
        except (MediaError, subprocess.TimeoutExpired) as exc:
            why = f"خطا: {str(exc)[:200]}"
        logger.info("regen: extend without copy (%s)", why)
    fps = media.fps_of(info)
    total = info["n_frames"] + count
    media.run_with_progress(
        [FFMPEG, "-v", "error", "-y", "-i", base, "-i", piece, "-filter_complex",
         f"[0:v]trim=end_frame={info['n_frames']},setpts=PTS-STARTPTS[a];[1:v]setpts=PTS-STARTPTS[p];[a][p]concat=n=2:v=1:a=0[v]", "-map", "[v]",
         *asm._encoder_args(info, total_frames=total), "-r", f"{fps.numerator}/{fps.denominator}", out], total_frames=total, on_progress=on_progress)
    return why


def append(base, info: dict, piece, count: int, out_path, work: Path, *, on_progress=None) -> dict:
    """`piece` (دقیقاً `count` فریم، اندازه و fps ِ منبع) را به تهِ `base` می‌چسباند و در out_path می‌نویسد.

    خروجی مثلِ assemble.assemble است: {method, reencoded_frames, checks, …}. وارسیِ ردشده ⇒ AssembleError و ویدیوی اصل دست‌نخورده می‌ماند."""
    base, piece, out_path = Path(base), Path(piece), Path(out_path)
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    count = int(count)
    video = work / "longer.mp4"
    why = _join(base, info, piece, count, video, work, on_progress)
    seconds = (info["n_frames"] + count) / info["fps"]
    if info.get("audio"):
        cmd = [FFMPEG, "-v", "error", "-y", "-i", video, "-i", base, "-map", "0:v", "-map", "1:a:0", "-c:v", "copy",
               "-af", f"apad=whole_dur={seconds:.6f}", "-t", f"{seconds:.6f}", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd = [FFMPEG, "-v", "error", "-y", "-i", video, "-map", "0:v", "-c", "copy"]
    media.run(cmd + (["-movflags", "+faststart"] if out_path.suffix == ".mp4" else []) + [out_path], timeout=1800)
    out_info = media.probe(out_path)
    got = media.count_frames(out_path)
    last = info["n_frames"] - 1
    same = asm._psnr(media.read_frame(out_path, out_info, last), media.read_frame(base, info, last))
    err = media.decode_check(out_path)
    checks = {
        "frames": {"ok": got == info["n_frames"] + count, "out": got, "source": info["n_frames"], "expected": info["n_frames"] + count},
        "duration": {"ok": abs(out_info["duration"] - seconds) <= max(0.12, 2 / info["fps"]), "out": round(out_info["duration"], 3),
                     "expected": round(seconds, 3)},
        "alignment": {"ok": same >= 30, "psnr": {str(last): round(same, 1)}},
        "decode": {"ok": not err, "error": err[-300:]},
    }
    for name in ("head.mp4", "tail.mp4", "longer.mp4", "ext.txt"):
        (work / name).unlink(missing_ok=True)
    bad = [k for k, c in checks.items() if not c["ok"]]
    if bad:
        out_path.unlink(missing_ok=True)
        raise asm.AssembleError("ویدیوی درازتر وارسی را رد کرد: " + "، ".join(bad))
    return {"ok": True, "method": "full" if why else "smart", "smart_skipped": why, "checks": checks, "added_frames": count, "removed_frames": 0,
            "reencoded_frames": count + (info["n_frames"] if why else 0), "seconds": round(time.monotonic() - t0, 1)}
