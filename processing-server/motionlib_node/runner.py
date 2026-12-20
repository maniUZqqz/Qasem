"""اجرای عملیاتِ Blenderِ کتابخانهٔ حرکت (blender_ops.py) از پایتونِ معمولی — مشترک بینِ عاملِ گره، ابزارهای ساختِ کتابخانه و آزمون‌ها.

``run_op`` یک job.json می‌نویسد، Blender را بی‌سر و بی‌اسکریپتِ خودکار اجرا می‌کند و report.json را برمی‌گرداند.
``make_mp4`` فریم‌های PNG را با ffmpeg به ویدیوی کوتاهِ حلقه‌شونده تبدیل می‌کند.

نمادهای اصلی: BLENDER_OPS، find_blender، find_ffmpeg، run_op، make_mp4.
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER_OPS = os.path.join(HERE, "blender_ops.py")


def find_blender(data_dir=None):
    """مسیرِ blender: UP3D_BLENDER، سپس <data>/vendor/blender، سپس PATH. خروجی: str | None."""
    cands = [os.environ.get("UP3D_BLENDER", "")]
    if data_dir:
        cands += [os.path.join(data_dir, "vendor", "blender", "blender.exe"), os.path.join(data_dir, "vendor", "blender", "blender")]
    cands.append(shutil.which("blender") or "")
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def find_ffmpeg(data_dir=None):
    """مسیرِ ffmpeg (UP3D_FFMPEG، <data>/vendor/ffmpeg، PATH). خروجی: str | None."""
    cands = [os.environ.get("UP3D_FFMPEG", "")]
    if data_dir:
        cands += [os.path.join(data_dir, "vendor", "ffmpeg", "ffmpeg.exe"), os.path.join(data_dir, "vendor", "ffmpeg", "ffmpeg")]
    cands.append(shutil.which("ffmpeg") or "")
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def run_op(exe, op, work, out, inputs=None, payload=None, node_dir=None, limits=None, timeout=1500, log=None):
    """یک عملیاتِ blender_ops را اجرا می‌کند.

    ورودی: exe (blender)، op، work (پوشهٔ کار)، out (پوشهٔ خروجی)، inputs {نام: مسیر}، payload، node_dir (جای مدلِ کاملِ نرمال)،
    limits، timeout (ثانیه)، log (تابع). خروجی: (report dict، دنبالهٔ لاگ). خطا: RuntimeError اگر Blender اجرا نشود/گزارش ننویسد.
    """
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    jp = os.path.join(work, "job.json")
    with open(jp, "w", encoding="utf-8") as fh:
        json.dump({"op": op, "inputs": inputs or {}, "out": out, "payload": payload or {}, "node_dir": node_dir, "limits": limits or {}}, fh, ensure_ascii=False)
    rp = os.path.join(out, "report.json")
    if os.path.isfile(rp):
        os.remove(rp)
    cmd = [exe, "--background", "--factory-startup", "--disable-autoexec", "--python", BLENDER_OPS, "--", jp]
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, cwd=work)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("Blender پس از %d ثانیه تمام نشد." % timeout) from e
    tail = (r.stdout or b"").decode("utf-8", "replace")[-2500:]
    if log:
        log(tail[-600:])
    if not os.path.isfile(rp):
        raise RuntimeError("Blender گزارشی ننوشت (کدِ خروج %s): %s" % (r.returncode, tail[-300:]))
    with open(rp, encoding="utf-8") as fh:
        return json.load(fh), tail


def make_mp4(ffmpeg, frames_dir, out_path, fps=12, size=320, crf=32):
    """f_%04d.png ⇒ mp4 (h264، yuv420p) و در صورتِ شکست False. خروجی: bool."""
    if not ffmpeg:
        return False
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(frames_dir, "f_%04d.png"), "-vf", "scale=%d:%d" % (size, size),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-movflags", "+faststart", out_path]
    try:
        subprocess.run(cmd, check=True, timeout=300)
    except (subprocess.SubprocessError, OSError):
        return False
    return os.path.isfile(out_path) and os.path.getsize(out_path) > 500


def first_frame_jpg(ffmpeg, frames_dir, out_path, size=240):
    """اولین فریم ⇒ JPEG. خروجی: bool."""
    if not ffmpeg:
        return False
    try:
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", os.path.join(frames_dir, "f_0001.png"), "-vf", "scale=%d:%d" % (size, size), "-frames:v", "1", out_path],
                       check=True, timeout=60)
    except (subprocess.SubprocessError, OSError):
        return False
    return os.path.isfile(out_path)


if __name__ == "__main__":
    exe = find_blender()
    print(json.dumps({"blender": exe, "ffmpeg": find_ffmpeg(), "python": sys.version.split()[0]}))
