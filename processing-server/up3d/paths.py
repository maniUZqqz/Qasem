"""مسیرها. همه از ریشهٔ پروژه یا متغیرهای محیطی؛ روی لینوکس و ویندوز یکسان."""
import os
import shutil
import sys

ROOT = os.environ.get('UP3D_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get('UP3D_DATA') or os.path.join(ROOT, 'data')
ENGINE = os.path.join(ROOT, 'engine')
VENDOR = os.path.join(ROOT, 'vendor')


def asset_roots():
    """ریشه‌های دارایی: assets/ پروژه + بسته‌های اضافه (UP3D_ASSETS با جداکنندهٔ سیستم)."""
    roots = [os.path.join(ROOT, 'assets')]
    extra = os.environ.get('UP3D_ASSETS', '')
    roots += [p for p in extra.split(os.pathsep) if p.strip()]
    user_pack = os.path.join(DATA, 'asset-packs')
    if os.path.isdir(user_pack):
        roots += [os.path.join(user_pack, d) for d in sorted(os.listdir(user_pack))
                  if not d.startswith('.') and os.path.isdir(os.path.join(user_pack, d)) and pack_enabled(os.path.join(user_pack, d))]
    return [r for r in roots if os.path.isdir(r)]


def pack_enabled(folder):
    """بستهٔ دارایی خاموش است اگر pack.json ِ آن "enabled": false بگوید."""
    pj = os.path.join(folder, 'pack.json')
    if not os.path.isfile(pj):
        return True
    try:
        import json
        with open(pj, encoding='utf-8') as fh:
            return bool((json.load(fh) or {}).get('enabled', True))
    except (OSError, ValueError):
        return True


def packs_stamp():
    """اثرِ انگشتِ بسته‌ها (برای بازخوانیِ خودکارِ دفتر در همهٔ فرایندها: وب، هماهنگ‌کننده، کارگر)."""
    d = os.path.join(DATA, 'asset-packs')
    out = []
    for p in (d, os.path.join(d, '.stamp')):
        try:
            out.append(os.stat(p).st_mtime_ns)
        except OSError:
            out.append(0)
    return tuple(out)


def blender_binary():
    """مسیرِ اجرایی Blender را از متغیر/مسیرهای شناخته‌شده پیدا می‌کند؛ نبود ⇒ None.

    خروجی: None | c.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی‌شده از: فایل‌های دیگر: processing/up3d/blender.py, processing/up3d/worker.py؛ آزمون‌ها.
    """
    cand = [os.environ.get('UP3D_BLENDER', '')]
    if sys.platform.startswith('win'):
        cand += [os.path.join(VENDOR, 'blender', 'blender.exe')]
        pf = os.environ.get('ProgramFiles', r'C:\Program Files')
        base = os.path.join(pf, 'Blender Foundation')
        if os.path.isdir(base):
            for d in sorted(os.listdir(base), reverse=True):
                cand.append(os.path.join(base, d, 'blender.exe'))
    else:
        cand += [os.path.join(VENDOR, 'blender', 'blender'), shutil.which('blender') or '']
    for c in cand:
        if c and os.path.isfile(c):
            return c
    return None


def blender_user_resources():
    """پوشهٔ کاربرِ Blender که افزونهٔ MPFB و دارایی‌هایش در آن است (قابلِ حمل)."""
    return os.environ.get('UP3D_BLENDER_USER') or os.path.join(VENDOR, 'blender-user')


def ffmpeg_binary():
    """مسیرِ ffmpeg را از متغیر یا PATH پیدا می‌کند؛ نبود ⇒ None.

    خروجی: shutil.which(…) | local | مقدار.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی‌شده از: همین فایل: ffprobe_binary؛ فایل‌های دیگر: processing/up3d/qc.py,
    processing/up3d/tts.py, processing/up3d/pipeline.py (+1).
    """
    if os.environ.get('UP3D_FFMPEG'):
        return os.environ['UP3D_FFMPEG']
    local = os.path.join(VENDOR, 'ffmpeg', 'ffmpeg.exe' if sys.platform.startswith('win') else 'ffmpeg')
    if os.path.isfile(local):
        return local
    return shutil.which('ffmpeg')


def ffprobe_binary():
    """مسیرِ ffprobe را (کنارِ ffmpeg یا PATH) برمی‌گرداند.

    خروجی: shutil.which(…) | str | cand.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: ffmpeg_binary.
    فراخوانی‌شده از: فایل‌های دیگر: processing/up3d/lipsync.py, processing/up3d/qc.py.
    """
    ff = ffmpeg_binary()
    if ff:
        d, b = os.path.split(ff)
        cand = os.path.join(d, b.replace('ffmpeg', 'ffprobe'))
        if os.path.isfile(cand):
            return cand
    return shutil.which('ffprobe') or 'ffprobe'


def fonts_dir():
    """پوشهٔ فونت‌های موتور را برمی‌گرداند.

    خروجی: os.path.join(…).
    فراخوانی‌شده از: فایل‌های دیگر: processing/up3d/text3d.py, processing/up3d/fatext.py.
    """
    return os.path.join(ROOT, 'assets', 'fonts')


def job_dir(job_id):
    """پوشهٔ کارِ job_id را (می‌سازد و) برمی‌گرداند.

    ورودی: job_id؛ خروجی: d.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    """
    d = os.path.join(DATA, 'jobs', str(job_id))
    os.makedirs(d, exist_ok=True)
    return d


def cache_dir(kind):
    """کش‌کردنِ «dir»

    ورودی: kind؛ خروجی: d.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    """
    d = os.path.join(DATA, 'cache', kind)
    os.makedirs(d, exist_ok=True)
    return d
