"""گذاشتنِ نسخهٔ تازهٔ برنامهٔ گوشی از خطِ فرمان (همان کاری که دکمهٔ پنل می‌کند؛ برای اسکریپتِ انتشار).

نمونه: ``manage.py mobile_app_release NM-Mobile-0.2.0.apk --notes-file notes.txt``
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.mobile import app_release


class Command(BaseCommand):
    """فایل را می‌سنجد و منتشر می‌کند؛ اگر پذیرفته نشد با متنِ فارسیِ دلیل بیرون می‌آید."""
    help = "انتشارِ نسخهٔ تازهٔ برنامهٔ گوشی (APK)"

    def add_arguments(self, parser):
        """گزینه‌ها: فایل، «چه چیزی تازه است» و اجباری بودن."""
        parser.add_argument("apk")
        parser.add_argument("--notes", default="")
        parser.add_argument("--notes-file", default="")
        parser.add_argument("--min-build", type=int, default=0, help="گوشی‌های کهنه‌تر از این شمارهٔ ساخت باید به‌روز شوند")

    def handle(self, *args, **o):
        """اجرا."""
        notes = Path(o["notes_file"]).read_text(encoding="utf-8") if o["notes_file"] else o["notes"]
        try:
            with open(o["apk"], "rb") as fh:
                row = app_release.publish(fh, notes=notes, min_build=o["min_build"])
        except (OSError, app_release.ReleaseError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f"PUBLISHED {row.version} build {row.build} {row.size} bytes sha256 {row.sha256}")
