"""«چه چیزی تازه است» را مشتری می‌خواند (`/panel/changelog` و سایت): نامِ فروشگاهِ خاص، دستورِ برنامه‌نویسی و نشانیِ
داخلیِ سرور نباید در آن باشد. این آزمون‌ها فایلِ واقعیِ ریشهٔ پروژه را می‌سنجند.
"""
import re

from django.test import SimpleTestCase

from .versioning import CHANGELOG_FILE, root_dir

#: هر الگو و دلیلِ ممنوع بودنش.
FORBIDDEN = {
    "نامِ فروشگاه یا برندِ خاص": r"چغر|[Cc]hagher|اباوان|آباوان|(?i:abaone)|آپ‌?مارکت|(?i:upmarket)",
    "تکه‌کد": r"`",
    "دستور یا فایلِ برنامه‌نویسی": r"manage\.py|\.py\b|\.bat\b|\.sh\b|\.ps1\b|\.env\b|(?<!\w)--[a-z]|mktplan",
    "نشانیِ داخلیِ سرور": r"/var/|/opt/|/root/|/etc/|[A-Z]:\\\\|localhost|\b\d{1,3}(?:\.\d{1,3}){3}\b",
}


class PublicChangelogTests(SimpleTestCase):
    """متنِ عمومیِ تغییرات برای مشتری نوشته شده است."""

    def test_no_shop_names_or_developer_commands(self):
        """هیچ خطی نامِ فروشگاه، دستورِ برنامه‌نویسی یا نشانیِ داخلی ندارد."""
        path = root_dir() / CHANGELOG_FILE
        if not path.exists():
            self.skipTest("CHANGELOG-fa.md در ریشه نیست")
        found = []
        for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            found += [f"خطِ {number}: {why}" for why, pattern in FORBIDDEN.items() if re.search(pattern, line)]
        self.assertEqual(found, [])
