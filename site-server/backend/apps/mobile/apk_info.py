"""خواندنِ مشخصاتِ یک فایلِ APK بی هیچ ابزارِ اندروید: نامِ بسته، شمارهٔ نسخه، کمینهٔ اندروید و اثرِ انگشتِ کلیدِ امضا.

چرا: برنامهٔ گوشی از سایتِ خودمان دانلود و از داخلِ خودش به‌روز می‌شود (بی مایکت و گوگل‌پلی). اگر فایلِ اشتباه بگذاریم
(برنامهٔ دیگر، نسخهٔ کهنه، یا فایلی با کلیدِ امضای دیگر) گوشیِ همه پیامِ «نصب نشد» می‌دهد؛ پس پیش از انتشار خودِ فایل خوانده می‌شود.

Reads an APK with the standard library only: package, versionCode/Name and minSdk from the binary AndroidManifest.xml,
and the SHA-256 of the signer certificate from the APK Signing Block (schemes v2/v3). It does not verify the signature:
Android itself does that at install time; here the certificate is only compared with the one of the previous release.
"""
from __future__ import annotations

import hashlib
import struct
import zipfile
from dataclasses import dataclass

_XML, _POOL, _RESMAP, _START = 0x0003, 0x0001, 0x0180, 0x0102   # chunk types of a binary XML file
_ATTR_IDS = {0x0101021B: "versionCode", 0x0101021C: "versionName", 0x0101020C: "minSdkVersion"}
_MAX_MANIFEST = 4 * 1024 * 1024
_SIG_MAGIC = b"APK Sig Block 42"
_SIG_V2, _SIG_V3 = 0x7109871A, 0xF05368C0


class ApkError(ValueError):
    """فایل APK نیست یا خوانده نمی‌شود؛ متنِ خطا فارسی و قابلِ نمایش است."""


@dataclass(frozen=True)
class ApkInfo:
    """آنچه از فایل خوانده شد. ``cert_sha256`` خالی = امضای v2/v3 ندارد."""
    package: str
    version: str
    build: int
    min_sdk: int
    cert_sha256: str
    debug_key: bool


def _strings(buf: bytes, at: int) -> list[str]:
    """رشته‌های string pool که از نشانیِ ``at`` شروع می‌شود (UTF-8 یا UTF-16)."""
    count, _styles, flags, start = struct.unpack_from("<IIII", buf, at + 8)
    utf8 = bool(flags & 0x100)
    out = []
    for i in range(count):
        p = at + start + struct.unpack_from("<I", buf, at + 28 + 4 * i)[0]
        if utf8:
            # two lengths (characters, then bytes), each in one or two bytes
            p += 2 if buf[p] & 0x80 else 1
            n = buf[p]
            p += 1
            if n & 0x80:
                n = ((n & 0x7F) << 8) | buf[p]
                p += 1
            out.append(buf[p:p + n].decode("utf-8", "replace"))
        else:
            n = struct.unpack_from("<H", buf, p)[0]
            p += 2
            if n & 0x8000:
                n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", buf, p)[0]
                p += 2
            out.append(buf[p:p + 2 * n].decode("utf-16-le", "replace"))
    return out


def _manifest(buf: bytes) -> dict:
    """ویژگی‌های لازم از AndroidManifest.xml ِ دودویی: ``package``, ``versionCode``, ``versionName``, ``minSdkVersion``."""
    if len(buf) < 8 or struct.unpack_from("<H", buf, 0)[0] != _XML:
        raise ApkError("فایلِ مشخصاتِ برنامه (AndroidManifest) خوانده نشد.")
    strings: list[str] = []
    ids: list[int] = []
    found: dict = {}
    at = struct.unpack_from("<H", buf, 2)[0]
    while at + 8 <= len(buf):
        kind, _head, size = struct.unpack_from("<HHI", buf, at)
        if size < 8:
            break
        if kind == _POOL and not strings:
            strings = _strings(buf, at)
        elif kind == _RESMAP:
            ids = list(struct.unpack_from(f"<{(size - 8) // 4}I", buf, at + 8))
        elif kind == _START:
            tag = strings[struct.unpack_from("<I", buf, at + 20)[0]]
            first, width, n = struct.unpack_from("<HHH", buf, at + 24)
            if tag in ("manifest", "uses-sdk"):
                for i in range(n):
                    p = at + 16 + first + i * width
                    name_i, raw_i = struct.unpack_from("<II", buf, p + 4)
                    vtype, value = struct.unpack_from("<BI", buf, p + 15)
                    # the resource id is the sure name of an android: attribute (a shrinker may empty the text)
                    name = _ATTR_IDS.get(ids[name_i]) if name_i < len(ids) else None
                    name = name or strings[name_i]
                    if vtype == 0x03 or (raw_i != 0xFFFFFFFF and vtype not in (0x10, 0x11)):
                        found.setdefault(name, strings[value if vtype == 0x03 else raw_i])
                    else:
                        found.setdefault(name, value)
        at += size
    return found


def _chunks(buf: bytes) -> list[bytes]:
    """یک دنبالهٔ «طولِ چهاربایتی + داده» را به تکه‌هایش می‌شکند."""
    out, at = [], 0
    while at + 4 <= len(buf):
        n = struct.unpack_from("<I", buf, at)[0]
        out.append(buf[at + 4:at + 4 + n])
        at += 4 + n
    return out


def _certificate(fh) -> bytes:
    """گواهیِ (X.509 DER) نخستین امضاکننده از APK Signing Block؛ نبود ⇒ ``b""``."""
    fh.seek(0, 2)
    end = fh.tell()
    tail_at = max(0, end - 65557)
    fh.seek(tail_at)
    tail = fh.read()
    eocd = tail.rfind(b"PK\x05\x06")
    if eocd < 0:
        return b""
    central = struct.unpack_from("<I", tail, eocd + 16)[0]
    if central < 32:
        return b""
    fh.seek(central - 24)
    foot = fh.read(24)
    if foot[8:] != _SIG_MAGIC:
        return b""
    size = struct.unpack_from("<Q", foot, 0)[0]
    if not 24 <= size <= min(central, 16 * 1024 * 1024):
        return b""
    fh.seek(central - size)          # first pair (the block starts 8 bytes earlier with its size once more)
    pairs = fh.read(size - 24)
    at = 0
    best: dict[int, bytes] = {}
    while at + 12 <= len(pairs):
        n, ident = struct.unpack_from("<QI", pairs, at)
        if n < 4:
            break
        if ident in (_SIG_V2, _SIG_V3):
            best[ident] = pairs[at + 12:at + 8 + n]
        at += 8 + n
    for ident in (_SIG_V3, _SIG_V2):
        for signers in _chunks(best.get(ident, b"")):
            for signer in _chunks(signers)[:1]:
                signed = _chunks(signer)
                parts = _chunks(signed[0]) if signed else []
                certs = _chunks(parts[1]) if len(parts) > 1 else []
                if certs:
                    return certs[0]
    return b""


def read(fh) -> ApkInfo:
    """مشخصاتِ فایلِ بازِ ``fh`` (باید seek داشته باشد). خطا: :class:`ApkError` با متنِ فارسی."""
    try:
        with zipfile.ZipFile(fh) as z:
            entry = z.getinfo("AndroidManifest.xml")
            if entry.file_size > _MAX_MANIFEST:
                raise ApkError("فایلِ مشخصاتِ برنامه بیش از اندازه بزرگ است.")
            found = _manifest(z.read(entry))
        cert = _certificate(fh)
    except ApkError:
        raise
    except KeyError as exc:
        raise ApkError("این فایل برنامهٔ اندروید (APK) نیست.") from exc
    except (zipfile.BadZipFile, struct.error, IndexError, OSError) as exc:
        raise ApkError("این فایل برنامهٔ اندروید (APK) نیست یا خراب است.") from exc
    package, build = str(found.get("package") or ""), found.get("versionCode")
    if not package or not isinstance(build, int):
        raise ApkError("نام یا شمارهٔ نسخهٔ برنامه در فایل پیدا نشد.")
    sdk = found.get("minSdkVersion")
    return ApkInfo(package=package, version=str(found.get("versionName") or build), build=build,
                   min_sdk=sdk if isinstance(sdk, int) else 0,
                   cert_sha256=hashlib.sha256(cert).hexdigest() if cert else "", debug_key=b"Android Debug" in cert)
