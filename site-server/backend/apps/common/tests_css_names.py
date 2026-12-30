"""دو صفحهٔ پنل نباید یک نامِ سبک (class) را با دو معنی داشته باشند.

همهٔ CSSهای پنل در یک فایل ساخته می‌شوند؛ پس `.ib-row`ِ «صندوقِ پیام» روی `.ib-row`ِ «بانکِ ایده» هم اثر
می‌گذاشت و روی گوشی خانه‌های فیلتر روی هم می‌افتادند (۱۴۰۵/۱۰/۰۹). این آزمون همان برخورد را پیش از نصب می‌گیرد.
"""
import re
from collections import defaultdict
from pathlib import Path
from unittest import skipUnless

from django.conf import settings
from django.test import SimpleTestCase

SRC = Path(settings.BASE_DIR).parent / "frontend" / "src"
#: این‌ها دانسته روی سبکِ پایهٔ ادیتورها (components/editors.css) سوار می‌شوند
LAYERED = ("tl-", "vw-")


@skipUnless(SRC.is_dir(), "کدِ پنل این‌جا نیست")
class CssNameTests(SimpleTestCase):
    """هر نامِ ساده فقط در یک فایلِ CSS تعریف می‌شود."""

    def test_no_name_has_two_meanings(self):
        """نام‌هایی که در دو فایلِ جدا، هر کدام با قاعدهٔ خودش، تعریف شده‌اند."""
        homes = defaultdict(set)
        for path in SRC.rglob("*.css"):
            text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
            for selectors in re.findall(r"([^{}]+)\{[^{}]*\}", text):
                for one in selectors.split(","):
                    name = re.fullmatch(r"\s*\.([A-Za-z][\w-]*)\s*", one)
                    if name and not name.group(1).startswith(LAYERED):
                        homes[name.group(1)].add(path.relative_to(SRC).as_posix())
        both = {name: sorted(files) for name, files in homes.items() if len(files) > 1}
        both.pop("nmr", None)  # ظرفِ بیرونیِ دو صفحهٔ کارمند؛ قاعده‌هایش با هم سازگارند
        self.assertEqual(both, {})
