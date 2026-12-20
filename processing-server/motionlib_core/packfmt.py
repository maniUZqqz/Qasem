"""قالبِ فشردهٔ کلیپ — «NM-Clip v1» (JSON + base64؛ چرخش‌ها int16، ریشه float32) و ذخیره/بارگذاری با gzip.

یک کلیپِ ۵ ثانیه‌ایِ ۳۰ فریمی ≈ ۱۵–۳۰ کیلوبایتِ gzip می‌شود؛ برای همین فراداده و نسخهٔ سبکِ همهٔ کلیپ‌ها روی سایت
می‌ماند (پخش در مرورگر بی‌نیاز به گرهٔ پردازش) و فایل‌های سنگین (BVH/FBX/GLB/blend) فقط روی گره.

نمادهای اصلی: pack_dict، unpack_dict، save_gz، load_gz، to_bytes_gz، from_bytes_gz، validate_dict، MAX_FRAMES.
"""
from __future__ import annotations

import base64
import gzip
import json

import numpy as np

from . import quat as Q
from . import skeleton as S

FORMAT = "nmclip"
VERSION = 1
MAX_FRAMES = 20000
Q16 = 32767.0


class PackError(ValueError):
    """کلیپِ نامعتبر یا ناسازگار با NM-H22 (پیامِ فارسی)."""


def pack_dict(rot, root, fps, meta=None):
    """آرایه‌ها ⇒ دیکشنریِ قابلِ JSON. ورودی: rot (f,22,4)، root (f,3)، fps، meta (dict اختیاری). خروجی: dict."""
    rot = Q.hemisphere(np.asarray(rot, dtype=np.float64))
    root = np.asarray(root, dtype=np.float32)
    q = np.clip(np.round(Q.normalize(rot) * Q16), -Q16, Q16).astype("<i2")
    return {
        "format": FORMAT, "version": VERSION, "skeleton": S.NAME, "bones": S.BONES,
        "fps": float(fps), "frames": int(rot.shape[0]),
        "rot": base64.b64encode(q.tobytes()).decode("ascii"),
        "root": base64.b64encode(root.astype("<f4").tobytes()).decode("ascii"),
        "meta": dict(meta or {}),
    }


def validate_dict(d):
    """بررسیِ ساختاریِ کلیپ (پیش از باز کردنِ آرایه‌ها). خطا: PackError."""
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise PackError("این فایل کلیپِ NM نیست.")
    if d.get("skeleton") != S.NAME:
        raise PackError("اسکلتِ کلیپ پشتیبانی نمی‌شود.")
    n = d.get("frames")
    if not isinstance(n, int) or n < 1 or n > MAX_FRAMES:
        raise PackError("تعدادِ فریمِ کلیپ نامعتبر است.")
    fps = d.get("fps")
    if not isinstance(fps, (int, float)) or not (1 <= fps <= 240):
        raise PackError("نرخِ فریمِ کلیپ نامعتبر است.")
    return d


def unpack_dict(d):
    """دیکشنری ⇒ (rot (f,22,4)، root (f,3)، fps، meta). خطا: PackError."""
    validate_dict(d)
    n = d["frames"]
    try:
        q = np.frombuffer(base64.b64decode(d["rot"]), dtype="<i2")
        r = np.frombuffer(base64.b64decode(d["root"]), dtype="<f4")
    except Exception as e:  # noqa: BLE001
        raise PackError("دادهٔ کلیپ خراب است.") from e
    if q.size != n * S.NB * 4 or r.size != n * 3:
        raise PackError("اندازهٔ دادهٔ کلیپ با تعدادِ فریم نمی‌خواند.")
    rot = Q.normalize(q.reshape(n, S.NB, 4).astype(np.float64) / Q16)
    return rot, r.reshape(n, 3).astype(np.float64), float(d["fps"]), dict(d.get("meta") or {})


def to_bytes_gz(rot, root, fps, meta=None):
    """کلیپ ⇒ بایت‌های gzip شدهٔ JSON."""
    return gzip.compress(json.dumps(pack_dict(rot, root, fps, meta), separators=(",", ":"), ensure_ascii=False).encode("utf-8"), 6)


def from_bytes_gz(data):
    """بایت‌های gzip (یا JSONِ خام) ⇒ (rot، root، fps، meta)."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return unpack_dict(json.loads(data.decode("utf-8")))


def save_gz(path, rot, root, fps, meta=None):
    """کلیپ را در فایلِ path (پسوندِ پیشنهادی .nmclip) ذخیره می‌کند. خروجی: اندازه به بایت."""
    b = to_bytes_gz(rot, root, fps, meta)
    with open(path, "wb") as fh:
        fh.write(b)
    return len(b)


def load_gz(path):
    """فایلِ کلیپ را می‌خواند. خروجی: (rot، root، fps، meta)."""
    with open(path, "rb") as fh:
        return from_bytes_gz(fh.read())
