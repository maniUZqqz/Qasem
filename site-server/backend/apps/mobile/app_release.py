"""انتشارِ برنامهٔ گوشی (NM Mobile) از سایتِ خودمان: گذاشتنِ نسخه، «تازه‌ترین نسخه» و دانلود.

روندِ کار:
  ۱) کارمند از پنل («دستگاه‌های موبایل» ← «برنامهٔ گوشی») یا مدیر با ``manage.py mobile_app_release فایل.apk`` فایل را می‌گذارد.
  ۲) :func:`publish` خودِ فایل را می‌خواند (apk_info): بسته، نسخه و کلیدِ امضا باید با نسخهٔ قبلی بخواند، وگرنه گوشی‌ها نصبش نمی‌کنند.
  ۳) گوشی ``GET app/latest/?build=<نسخهٔ خودش>`` را می‌پرسد، فایل را می‌گیرد، با ``sha256`` می‌سنجد و از اندروید می‌خواهد نصبش کند.
  ۴) صفحهٔ «برنامهٔ گوشی» در سایت از همین ``app/latest/`` پر می‌شود و دکمه‌اش به ``app/download/`` می‌رود.

فایل در MEDIA_ROOT/apps/ است و وب‌سرور خودش می‌دهدش (ادامهٔ دانلودِ نیمه‌کاره هم کار می‌کند). فقط دو فایلِ آخر می‌ماند تا دیسک پر نشود.
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.db import transaction

from . import apk_info
from .models import AppRelease

KEEP_FILES = 2                         # این تعداد فایلِ آخر روی دیسک می‌ماند
MAX_MB = 180                           # سقفِ وب‌سرور ۲۰۰ مگابایت است
FREE_AFTER_MB = 600                    # بعد از ذخیره دست‌کم این‌قدر جا بماند


class ReleaseError(ValueError):
    """نسخه پذیرفته نشد. ``code`` برای برنامه، متنِ خطا فارسی و برای نمایش."""

    def __init__(self, code: str, message: str):
        """ورودی: code (کدِ کوتاه برای برنامه)، message (متنِ فارسی برای نمایش)."""
        super().__init__(message)
        self.code, self.message = code, message


def latest() -> AppRelease | None:
    """تازه‌ترین نسخهٔ روشن که فایلش هست؛ نبود ⇒ None."""
    return AppRelease.objects.filter(is_active=True).exclude(file="").order_by("-build").first()


def _digest(fh) -> tuple[str, int]:
    """(sha256، اندازه) ِ فایل، تکه‌تکه تا حافظه پر نشود."""
    fh.seek(0)
    h, size = hashlib.sha256(), 0
    while chunk := fh.read(1024 * 1024):
        h.update(chunk)
        size += len(chunk)
    fh.seek(0)
    return h.hexdigest(), size


def _check(info: apk_info.ApkInfo, size: int) -> None:
    """آیا گوشی‌هایی که نسخهٔ قبلی را دارند می‌توانند این فایل را نصب کنند؟ نه ⇒ :class:`ReleaseError`."""
    if size > MAX_MB * 1024 * 1024:
        raise ReleaseError("too_big", f"فایل از {MAX_MB} مگابایت بزرگ‌تر است.")
    if not info.cert_sha256 or info.debug_key:
        raise ReleaseError("not_signed", "این فایل با کلیدِ اصلیِ برنامه امضا نشده است؛ نسخه‌های بعدی رویش نصب نمی‌شوند.")
    last = AppRelease.objects.order_by("-build").first()
    if last is None:
        return
    if info.package != last.package:
        raise ReleaseError("other_app", f"این فایل برنامهٔ دیگری است ({info.package})، نه {last.package}.")
    if info.cert_sha256 != last.cert_sha256:
        raise ReleaseError("other_key", "کلیدِ امضای این فایل با نسخهٔ قبلی فرق دارد؛ گوشی‌ها آن را به‌جای نسخهٔ قبلی نصب نمی‌کنند.")
    if info.build <= last.build:
        raise ReleaseError("not_newer", f"شمارهٔ ساختِ این فایل {info.build} است؛ باید از {last.build} (آخرین نسخه) بزرگ‌تر باشد.")


def _prune() -> None:
    """فایلِ نسخه‌های کهنه‌تر از دو نسخهٔ آخر را از دیسک برمی‌دارد؛ ردیفش برای تاریخچه می‌ماند."""
    for old in AppRelease.objects.exclude(file="").order_by("-build")[KEEP_FILES:]:
        old.file.delete(save=False)
        old.file = ""
        old.save(update_fields=["file"])


def publish(fh, *, notes: str = "", min_build: int = 0, user=None) -> AppRelease:
    """یک APK را می‌سنجد و منتشر می‌کند. ``min_build``: گوشی‌های کهنه‌تر از این شماره باید به‌روز شوند.

    خطا: :class:`ReleaseError` (متنِ فارسی). اثرِ جانبی: نوشتنِ فایل در MEDIA_ROOT/apps/، ردیفِ تازه، پاک شدنِ فایل‌های کهنه."""
    try:
        info = apk_info.read(fh)
    except apk_info.ApkError as exc:
        raise ReleaseError("not_apk", str(exc)) from exc
    sha, size = _digest(fh)
    _check(info, size)
    root = Path(settings.MEDIA_ROOT)
    root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root).free - size < FREE_AFTER_MB * 1024 * 1024:
        raise ReleaseError("disk_full", "روی سرور جای کافی برای این فایل نیست.")
    if not 0 <= min_build <= info.build:
        raise ReleaseError("bad_min_build", "کمینهٔ نسخهٔ مجاز نمی‌تواند از خودِ این نسخه بزرگ‌تر باشد.")
    with transaction.atomic():
        row = AppRelease(package=info.package, version=info.version[:40], build=info.build, min_sdk=info.min_sdk, min_build=min_build,
                         notes=notes.strip()[:4000], size=size, sha256=sha, cert_sha256=info.cert_sha256, uploaded_by=user)
        row.file.save(f"NM-Mobile-{info.version[:40]}-{info.build}.apk", File(fh), save=False)
        row.save()
    _prune()
    return row


def payload(row: AppRelease | None, build: int | None = None) -> dict:
    """جوابِ عمومیِ «تازه‌ترین نسخه». ``build`` = نسخهٔ گوشیِ پرسنده؛ آن‌گاه ``update`` و ``required`` هم می‌آید."""
    if row is None:
        return {"available": False}
    data = {"available": True, "version": row.version, "build": row.build, "min_build": row.min_build, "min_sdk": row.min_sdk,
            "size": row.size, "sha256": row.sha256, "notes": row.notes, "published_at": row.created_at,
            "url": row.file.url, "download_url": "/api/v1/mobile/app/download/"}
    if build is not None:
        data.update(update=row.build > build, required=build < row.min_build)
    return data


def admin_row(row: AppRelease) -> dict:
    """ردیفِ یک نسخه برای پنل (با تعدادِ دانلود و این‌که فایلش هنوز هست یا نه)."""
    return {"id": row.pk, "version": row.version, "build": row.build, "min_build": row.min_build, "size": row.size, "notes": row.notes,
            "is_active": row.is_active, "has_file": bool(row.file), "downloads": row.downloads, "published_at": row.created_at,
            "by": row.uploaded_by.get_username() if row.uploaded_by else ""}
