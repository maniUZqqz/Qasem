"""مسیرهای فایلِ کتابخانهٔ حرکت و مدل روی سایت (فقط فراداده، کلیپ‌های فشرده و پیش‌نمایش‌های کوچک).

فایل‌های سنگین (BVH/FBX اصلی، مدلِ کاملِ نرمال‌شده، .blend، خروجی‌های تمام‌رزولوشن) روی سرورِ پردازش می‌مانند؛ دیسکِ سایت کم است.
روی سایت فقط چیزهایی که پنل برای پخشِ زنده لازم دارد می‌ماند: کلیپ‌های فشردهٔ NM-H22، GLBِ سبکِ مدل‌ها (پیش‌نمایش)، بندانگشتی‌ها و
پیش‌نمایش‌های MP4ِ کوتاه (کلِ کاتالوگ ≈ ۳۳ مگابایت). فایل‌های خروجی که گره می‌فرستد در پوشهٔ کارهای compute هستند و با پاک‌سازیِ همان حذف می‌شوند.
ساختار:  <NM_DATA_DIR>/motionlib/{clips,thumbs,previews,models,tmp}/…  — همه مسیرها نسبت به ریشه ذخیره می‌شوند.

نمادهای اصلی: root، path، rel_ok، write_bytes، read_bytes، remove، remove_empty_dir، disk_usage، safe_slug.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from django.conf import settings

SLUG_RE = re.compile(r"[^a-z0-9_\-]+")


def root() -> Path:
    """ریشهٔ دادهٔ کتابخانه (ساخته می‌شود). خروجی: Path."""
    d = Path(settings.NM_DATA_DIR) / "motionlib"
    d.mkdir(parents=True, exist_ok=True)
    return d


def safe_slug(text: str, fallback: str = "item") -> str:
    """نامِ دلخواه ⇒ شناسهٔ ASCII امن (a-z0-9_-، حداکثر ۶۰ نویسه). ورودیِ فارسی ⇒ fallback."""
    s = SLUG_RE.sub("-", (text or "").strip().lower()).strip("-_")
    return s[:60] or fallback


def rel_ok(rel: str) -> bool:
    """آیا مسیرِ نسبی امن است (بدونِ «..»، بدونِ مطلق، بدونِ بک‌اسلش)؟ برای جلوگیریِ از path traversal."""
    if not rel or rel.startswith(("/", "\\")) or "\\" in rel or ":" in rel:
        return False
    return ".." not in Path(rel).parts


def path(rel: str) -> Path:
    """مسیرِ مطلقِ یک فایلِ نسبی؛ اگر ناامن باشد ValueError."""
    if not rel_ok(rel):
        raise ValueError("مسیرِ نامعتبر")
    p = (root() / rel).resolve()
    if not str(p).startswith(str(root().resolve())):
        raise ValueError("مسیرِ نامعتبر")
    return p


def write_bytes(rel: str, data: bytes) -> int:
    """بایت‌ها را در rel می‌نویسد (پوشه‌ها ساخته می‌شوند). خروجی: اندازه."""
    p = path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, p)
    return len(data)


def read_bytes(rel: str) -> bytes | None:
    """محتوای فایل یا None اگر نبود."""
    try:
        p = path(rel)
    except ValueError:
        return None
    return p.read_bytes() if p.is_file() else None


def remove(rel: str) -> None:
    """فایل را (اگر هست) پاک می‌کند؛ فقط زیرِ ریشهٔ کتابخانه."""
    try:
        p = path(rel)
    except ValueError:
        return
    if p.is_file():
        p.unlink()


def remove_empty_dir(rel: str) -> bool:
    """پوشهٔ rel (زیرِ ریشهٔ کتابخانه) را اگر خالی باشد حذف می‌کند. خروجی: True اگر حذف شد. پوشهٔ پُر یا مسیرِ ناامن دست نمی‌خورد."""
    try:
        p = path(rel)
    except ValueError:
        return False
    if p == root().resolve() or not p.is_dir():
        return False
    try:
        p.rmdir()                 # فقط پوشهٔ خالی؛ پوشهٔ پُر OSError می‌دهد و دست نمی‌خورد
        return True
    except OSError:
        return False


def disk_usage() -> dict:
    """مصرفِ دیسکِ کتابخانه روی سایت: {bytes، files}."""
    total, n = 0, 0
    for dp, _dn, fn in os.walk(root()):
        for f in fn:
            try:
                total += os.path.getsize(os.path.join(dp, f))
                n += 1
            except OSError:
                pass
    return {"bytes": total, "files": n}
