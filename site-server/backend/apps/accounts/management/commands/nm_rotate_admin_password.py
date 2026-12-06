"""رمزِ کاربرِ مدیر را عوض می‌کند و رمزِ تازه را فقط در یک فایلِ «فقط-root» (پیش‌فرض ``/root/.nm-secrets/admin-password.txt``، دسترسی ۶۰۰ در پوشهٔ ۷۰۰) می‌نویسد.

    python manage.py nm_rotate_admin_password                         # کاربر admin، فایلِ پیش‌فرض
    python manage.py nm_rotate_admin_password --user admin --out /root/.nm-secrets/admin-password.txt
    python manage.py nm_rotate_admin_password --remove-legacy         # ``data/admin-password.txt`` قدیمی را هم پاک می‌کند

چرا (۱۲/۰۵، آزمونِ بازار P1-14): ``deploy/nm/install.sh`` رمزِ مدیر را به‌صورتِ متنِ ساده در ``<NM_DATA_DIR>/admin-password.txt`` (داخلِ درختِ پروژه) می‌گذاشت. رمزِ تازه
هرگز در خروجی چاپ نمی‌شود (فقط مسیرِ فایل)؛ کاربرِ ناموجود ساخته نمی‌شود. فایلِ هدف داخلِ ``NM_DATA_DIR`` یا ``BASE_DIR`` پروژه باشد ⇒ رد می‌شود.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

DEFAULT_OUT = "/root/.nm-secrets/admin-password.txt"


def _inside_tree(path: Path) -> bool:
    """مسیر داخلِ درختِ پروژه (BASE_DIR یا پوشهٔ داده) است؟ (رمز نباید آن‌جا بنشیند)"""
    roots = {Path(settings.BASE_DIR).resolve().parent, Path(os.environ.get("NM_DATA_DIR") or getattr(settings, "NM_DATA_DIR", "") or "/nonexistent").resolve()}
    target = path.resolve()
    return any(r == target or r in target.parents for r in roots)


class Command(BaseCommand):
    """دستورِ manage.py nm_rotate_admin_password: چرخشِ رمزِ مدیر و نگهداریِ آن فقط در فایلِ root."""
    help = "رمزِ مدیر را عوض می‌کند و در فایلِ فقط-root می‌نویسد (رمز چاپ نمی‌شود)"

    def add_arguments(self, parser):
        """گزینه‌ها: --user، --out (مسیرِ فایل)، --remove-legacy (پاک‌کردنِ data/admin-password.txt)."""
        parser.add_argument("--user", default="admin", help="نامِ کاربرِ مدیر (پیش‌فرض admin)")
        parser.add_argument("--out", default=DEFAULT_OUT, help=f"فایلِ فقط-root برای رمز (پیش‌فرض {DEFAULT_OUT})")
        parser.add_argument("--remove-legacy", action="store_true", help="فایلِ قدیمیِ <NM_DATA_DIR>/admin-password.txt را پاک کن")

    def handle(self, *args, **o):
        """رمز را می‌چرخاند، فایل را با دسترسیِ ۶۰۰ می‌نویسد و (اختیاری) فایلِ قدیمی را پاک می‌کند.

        ورودی: --user، --out، --remove-legacy. مدل‌ها ⇐ User (نوشتن: password). اثر جانبی: نوشتنِ فایل، پاک‌کردنِ فایلِ قدیمی. خطا: CommandError."""
        out = Path(o["out"])
        if _inside_tree(out):
            raise CommandError("فایلِ رمز نباید داخلِ درختِ پروژه یا پوشهٔ داده باشد.")
        user = get_user_model().objects.filter(username=o["user"]).first()
        if user is None:
            raise CommandError(f"کاربر «{o['user']}» وجود ندارد.")
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            out.parent.chmod(0o700)
        except OSError:
            pass
        pw = secrets.token_urlsafe(14)
        fd = os.open(str(out), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)          # فایل از لحظهٔ ساخت ۶۰۰ است؛ هیچ لحظه‌ای خوانا برای دیگران نیست
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(pw + "\n")
        out.chmod(0o600)
        user.set_password(pw)
        user.save(update_fields=["password"])
        legacy = Path(os.environ.get("NM_DATA_DIR") or getattr(settings, "NM_DATA_DIR", "") or "") / "admin-password.txt"
        removed = False
        if o["remove_legacy"] and legacy.is_file():
            legacy.unlink()
            removed = True
        self.stdout.write(f"رمزِ «{o['user']}» عوض شد؛ فقط در {out} (دسترسی ۶۰۰) نوشته شد." + (f" فایلِ قدیمی {legacy} پاک شد." if removed else ""))
