"""«رنگِ درستِ منبع»: هر فیلم و عکسِ مشتری پیش از تدوین به یک رنگِ مشترک (BT.709، همان که گوشی و مرورگر نشان می‌دهند) می‌رسد:
`tag_fix` (برچسبِ جاافتاده)، `hdr_steps` (فیلمِ HDRِ آیفون و گوشی‌های تازه)، `TAGGED` و `TAGS` (برچسبِ خروجی).

One colour for everything that enters a film.  Two ways of storing colour are in use (BT.601, BT.709) and a file says which one it has;
many phones and screen recorders say nothing.  The renderer took such a file as it was, players then guessed, and the same green lawn moved by
20 steps of 255 between one shot and the next (measured 1405/10/09: takes with a tag beside takes without; every picture made from a PNG).

* **no tag** ⇒ the players' own convention is written down: BT.709 from 720 lines up, BT.601 below;
* **HDR** (HLG of iPhones, PQ/HDR10+) ⇒ brought to ordinary colour with a table made here (`hdr_cube`), so any ffmpeg can do it (zscale is not in
  every build). Without it the picture came out grey and washed out;
* **the output** is always BT.709 with its tags written, in every slice of the render.
"""
from __future__ import annotations

import functools
import logging
import os

import numpy as np

logger = logging.getLogger(__name__)

HDR = {"arib-std-b67": "hlg", "smpte2084": "pq"}
_NAMES = "colorspace={m}:color_primaries={m}:color_trc={m}"
#: written on a stream we drew ourselves (black canvas) or converted
TAGGED = "setparams=range=tv:" + _NAMES.format(m="bt709")
#: the tags of the finished file (options of the encoder)
TAGS = ["-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
#: after steps that work in RGB: back to the common colour (without naming it ffmpeg goes back to BT.601)
BACK = "scale=out_color_matrix=bt709:out_range=tv"
#: options for a `scale=` that meets the numbers of our own engines (BT.601, unlabelled) and leaves the common colour
FROM_OURS = ":in_color_matrix=bt601:in_range=tv:out_color_matrix=bt709:out_range=tv"
CUBE = 33


@functools.lru_cache(maxsize=512)
def _read(path: str, _stamp: float) -> dict:
    """مشخصاتِ رنگِ جریانِ تصویر از ffprobe؛ ناموفق ⇒ {} (دست نمی‌خورد)."""
    from services.video.ffmpeg import probe

    for s in probe(path).get("streams", []):
        if s.get("codec_type") == "video":
            known = lambda k: "" if (s.get(k) or "unknown") in ("unknown", "reserved", "unspecified") else str(s[k])      # noqa: E731
            return {"space": known("color_space"), "range": known("color_range"), "trc": known("color_transfer"), "primaries": known("color_primaries"),
                    "pix": str(s.get("pix_fmt") or ""), "lines": min(int(s.get("width") or 0), int(s.get("height") or 0))}
    return {}


def info(path) -> dict:
    """{"space","range","trc","primaries","pix","lines"} ِ یک فایل (با کش، تا فایل عوض نشده)."""
    try:
        return _read(str(path), os.path.getmtime(path))
    except Exception as exc:  # noqa: BLE001 — «could not look» changes nothing
        logger.info("colour of %s: %s", path, exc)
        return {}


def hdr_kind(path) -> str:
    """«hlg» یا «pq» برای فیلمِ HDR، وگرنه «»."""
    return HDR.get(info(path).get("trc", ""), "")


def ours(path) -> bool:
    """آیا این فایل از موتورهای خودِ ما آمده و هنوز رنگش گفته نشده (RGB که ffmpeg با عددهای BT.601 نوشته)؟ فقط برای صحنه‌هایی که خودمان ساخته‌ایم بپرسید."""
    c = info(path)
    return bool(c) and c["pix"].startswith("yuv") and not c["space"]


def is_709(path) -> bool:
    """فایل خودش گفته رنگش BT.709 است؟"""
    return info(path).get("space") == "bt709"


def tag_fix(path) -> str:
    """`setparams=…` برای فیلمی که نگفته رنگش از کدام نوع است؛ «» یعنی برچسبش کامل است یا اصلاً RGB است."""
    c = info(path)
    if not c or not c["pix"].startswith("yuv") or c["space"] or c["pix"].startswith("yuvj"):
        return ""
    return f"setparams=range={'pc' if c['range'] == 'pc' else 'tv'}:" + _NAMES.format(m="bt709" if c["lines"] >= 700 else "smpte170m")


def _curve(x: np.ndarray, peak: float, knee: float = 0.62) -> np.ndarray:
    """روشنی‌های معمولی دست نمی‌خورد؛ از `knee` به بالا نرم جمع می‌شود تا `peak` درست به ۱ برسد."""
    room = 1.0 - knee
    soft = lambda v: 1.0 - np.exp(-(v - knee) / room)                             # noqa: E731
    return np.where(x <= knee, x, knee + room * soft(np.maximum(x, knee)) / soft(np.float64(peak)))


def hdr_table(kind: str, n: int = CUBE) -> np.ndarray:
    """(n³, 3): برای هر رنگِ HDR (BT.2020، HLG یا PQ) رنگِ معمولیِ BT.709، به ترتیبِ فایلِ ‎.cube (سرخ تندتر از همه عوض می‌شود)."""
    g = np.linspace(0.0, 1.0, n)
    b, gr, r = np.meshgrid(g, g, g, indexing="ij")
    v = np.stack([r.ravel(), gr.ravel(), b.ravel()], 1)
    luma = np.array([0.2627, 0.6780, 0.0593])
    if kind == "hlg":                                                  # BT.2100: signal → scene light → the light of a 1000-nit screen
        a, bb, c = 0.17883277, 0.28466892, 0.55991073
        scene = np.where(v <= 0.5, v * v / 3.0, (np.exp((v - c) / a) + bb) / 12.0)
        light = scene * np.maximum(scene @ luma, 1e-6)[:, None] ** 0.2 * 1000.0
    else:                                                              # SMPTE 2084: signal → nits
        m1, m2, c1, c2, c3 = 0.1593017578125, 78.84375, 0.8359375, 18.8515625, 18.6875
        p = v ** (1 / m2)
        light = np.minimum(1000.0, (np.maximum(p - c1, 0) / (c2 - c3 * p)) ** (1 / m1) * 10000.0)
    x = light / 203.0                                                  # 203 nits is «white paper» in HDR (BT.2408)
    top = np.maximum(x.max(1), 1e-9)
    x = x * (_curve(top, 1000.0 / 203.0) / top)[:, None]               # the brightest channel decides: colours keep their hue, the sky keeps its blue
    to709 = np.array([[1.660491, -0.587641, -0.072850], [-0.124550, 1.132900, -0.008349], [-0.018151, -0.100579, 1.118730]])
    return np.clip(np.clip(x @ to709.T, 0, 1) ** (1 / 2.4), 0, 1)


def hdr_cube(kind: str) -> str:
    """نشانیِ فایلِ ‎.cube (یک بار ساخته می‌شود و می‌ماند)."""
    from .media_cache import cache_dir, _write_atomic

    dest = cache_dir() / f"hdr-{kind}-v1.cube"
    if not dest.exists():
        rows = "\n".join("%.5f %.5f %.5f" % tuple(row) for row in hdr_table(kind))
        _write_atomic(dest, f"LUT_3D_SIZE {CUBE}\n{rows}\n".encode("ascii"))
    return str(dest)


def hdr_steps(path, file_opt) -> list[str]:
    """زنجیره‌ای که فیلمِ HDR را به رنگِ معمولی می‌آورد؛ `[]` یعنی HDR نیست. `file_opt` نشانیِ فایل را برای فیلتر می‌نویسد."""
    kind = hdr_kind(path)
    if not kind:
        return []
    return ["scale=in_color_matrix=bt2020:in_range=tv", "format=gbrp10le", f"lut3d=file={file_opt(hdr_cube(kind))}:interp=tetrahedral", BACK, "format=yuv420p", TAGGED]


def look_filter(path) -> str:
    """همان اصلاح برای یک `-vf` ساده (بندانگشتی، سنجشِ نور): «» یعنی لازم نیست."""
    from services.video.ffmpeg import filter_path

    return ",".join(hdr_steps(path, filter_path)) or tag_fix(path)
