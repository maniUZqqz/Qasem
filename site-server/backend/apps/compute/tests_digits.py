# -*- coding: utf-8 -*-
"""آزمون‌های «رقم‌های فارسی در متنِ دیده‌شده» (compute/digits.py، ۱۴۰۵/۰۹/۱۶): عددهای سادهٔ داخلِ جملهٔ فارسی فارسی می‌شوند؛ کد، نسخه، نشانی و خطای خام نه."""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: ProseDigitsTests، PublicFilesHaveNoOfficeAddressTests؛ تابع: looks_like_a_real_lan_address
# وابسته به: compute.digits
import os
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from .digits import prose_digits, prose_tree


class ProseDigitsTests(SimpleTestCase):
    """تبدیلِ عددهای سادهٔ متنِ فارسی به رقمِ فارسی، بی‌دست‌زدن به کدها."""

    def test_plain_numbers_clock_and_decimals_become_persian(self):
        """آزمون: عدد، اعشار، ساعت و بازهٔ ساعت (حتی با نقطهٔ پایانِ جمله) فارسی می‌شوند."""
        self.assertEqual(prose_digits("از 30 ساعت پیش خاموش است (1225 ثانیه)."), "از ۳۰ ساعت پیش خاموش است (۱۲۲۵ ثانیه).")
        self.assertEqual(prose_digits("رفت‌وبرگشتِ کار 9.9 ثانیه"), "رفت‌وبرگشتِ کار ۹٫۹ ثانیه")
        self.assertEqual(prose_digits("بازه 02:00-07:00 و ساعت 23:30"), "بازه ۰۲:۰۰-۰۷:۰۰ و ساعت ۲۳:۳۰")
        self.assertEqual(prose_digits("در 12 ثانیه."), "در ۱۲ ثانیه.")

    def test_codes_versions_addresses_and_models_stay_as_they_are(self):
        """آزمون: نسخهٔ v2.39، IP، نشانی، نامِ مدل و نامِ نوعِ کار دست‌نخورده می‌ماند."""
        text = "عامل v2.39 روی 192.0.2.10 و http://198.51.100.7:8040 با qwen3:30b کارِ comfy.graph را x86 اجرا کرد"
        self.assertEqual(prose_digits(text), text)
        self.assertEqual(prose_digits("نسخه 2.10.1"), "نسخه 2.10.1")

    def test_non_strings_and_empty_text_are_returned_unchanged(self):
        """آزمون: غیرِ رشته و رشتهٔ بی‌رقم همان‌طور برمی‌گردد."""
        self.assertIsNone(prose_digits(None))
        self.assertEqual(prose_digits(12), 12)
        self.assertEqual(prose_digits("بدونِ رقم"), "بدونِ رقم")

    def test_tree_converts_only_the_prose_keys(self):
        """آزمون: prose_tree فقط مقدارِ کلیدهای متنی (detail/title/…) را تبدیل می‌کند؛ error/tail/model/key خام می‌مانند."""
        row = {"title": "نسخهٔ 2", "detail": "5 مورد", "error": "exit 1 after 3 tries", "tail": ["line 4"], "model": "qwen3:8b", "key": "up3d_1",
               "items": [{"detail": "7 فایل", "error": "boom 7"}]}
        out = prose_tree(row)
        self.assertEqual((out["title"], out["detail"]), ("نسخهٔ ۲", "۵ مورد"))
        self.assertEqual((out["error"], out["tail"], out["model"], out["key"]), ("exit 1 after 3 tries", ["line 4"], "qwen3:8b", "up3d_1"))
        self.assertEqual((out["items"][0]["detail"], out["items"][0]["error"]), ("۷ فایل", "boom 7"))
        self.assertEqual(row["detail"], "5 مورد", "ورودی تغییر نمی‌کند")


#: در فایل‌های عمومی فقط نشانی‌های «کتابیِ» شبکهٔ خانگی (192.168.0.x و 192.168.1.x) و نشانیِ مستندات (RFC 5737) می‌آید؛ هر 192.168.x.y ِ دیگر
#: نشانیِ واقعیِ یک شبکهٔ داخلی (مثلاً دفتر) شمرده می‌شود. فهرستِ نشانی‌های دفتر عمداً در مخزن نیست (حتی هششان: فضای IPv4 کوچک است و هش برگشت‌پذیر می‌شود).
TEXTBOOK_THIRD_OCTETS = frozenset((b"0", b"1"))
#: پوشه‌هایی که به مخزنِ عمومی نمی‌روند یا ساخته/دانلود می‌شوند (همان کنارگذاشته‌های deploy/nm/git-autopush.sh) — گشتن در آن‌ها لازم نیست
SKIP_DIRS = frozenset(("node_modules", ".git", "venv", "data", "logs", "models", "vendor", "media", "staticfiles", "__pycache__", "processing",
                       "dist", ".next", "server-state", "work"))
TEXT_SUFFIXES = frozenset((".py", ".ts", ".tsx", ".js", ".mjs", ".md", ".json", ".example", ".sh", ".bat", ".ps1", ".yml", ".yaml", ".toml",
                           ".html", ".txt", ".css", ".env", ".conf", ".service"))
#: نشانیِ IPv4 (نه بخشی از عددِ بلندتر یا نسخهٔ چندبخشی) — روی بایت‌ها، تا فایل لازم نباشد decode شود
IPV4_BYTES = re.compile(rb"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")


def looks_like_a_real_lan_address(addr: bytes) -> bool:
    """آیا این نشانیِ IPv4 (بایت) یک نشانیِ واقعیِ شبکهٔ داخلیِ 192.168 است، نه مثالِ کتابی؟ ورودی: b"a.b.c.d"؛ خروجی: bool.

    192.168.0.x و 192.168.1.x مثال‌های رایجِ مستندات‌اند (و CIDRِ 192.168.0.0/16)؛ بقیهٔ 192.168.x.y نشانیِ یک شبکهٔ واقعی شمرده می‌شود.
    """
    parts = addr.split(b".")
    return len(parts) == 4 and parts[0] == b"192" and parts[1] == b"168" and parts[2] not in TEXTBOOK_THIRD_OCTETS


class PublicFilesHaveNoOfficeAddressTests(SimpleTestCase):
    """نگهبانِ sweep4 (بازبینِ menufix2): هیچ فایلِ متنیِ عمومیِ مخزن نشانیِ واقعیِ شبکهٔ داخلی (مثلاً دفتر) را ندارد؛ نمونه‌ها با 192.0.2.x / 198.51.100.x ِ مستندات."""

    def test_no_public_text_file_holds_an_office_lan_address(self):
        """آزمون: هیچ نشانیِ IPv4 در فایل‌های متنیِ ریشهٔ مخزن (جز پوشه‌های کنارگذاشته) نشانیِ واقعیِ 192.168 (looks_like_a_real_lan_address) نیست.
        (os.walk با هرسِ پوشه‌ها و جست‌وجوی بایتی؛ روی درختِ گرم چند ثانیه.)"""
        root = str(Path(settings.BASE_DIR).parent)
        found = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith((".next", "dist."))
                           and not os.path.islink(os.path.join(dirpath, d))]
            for name in filenames:
                if os.path.splitext(name)[1].lower() not in TEXT_SUFFIXES and not name.startswith(".env"):
                    continue
                if name == ".env":                                    # backend/.env ِ واقعی عمومی نیست
                    continue
                path = os.path.join(dirpath, name)
                try:
                    if os.path.islink(path) or os.path.getsize(path) > 2_000_000:   # فایلِ خیلی بزرگ دادهٔ ساخته‌شده است
                        continue
                    with open(path, "rb") as fh:
                        data = fh.read()
                except OSError:
                    continue
                for m in IPV4_BYTES.finditer(data):
                    if looks_like_a_real_lan_address(m.group(0)):
                        found.append("%s:%d" % (os.path.relpath(path, root), data.count(b"\n", 0, m.start()) + 1))
        self.assertEqual(found, [], "نشانیِ واقعیِ شبکهٔ داخلی در فایلِ عمومی؛ با 192.0.2.x یا 198.51.100.x (RFC 5737) عوض کنید")

    def test_the_rule_flags_lan_addresses_but_not_examples(self):
        """آزمون: قاعده نشانیِ 192.168 ِ غیرِکتابی را می‌گیرد؛ مثال‌های کتابی، CIDR، نشانیِ مستندات و نسخه‌ها را نه."""
        lan = b".".join((b"192", b"168", b"77", b"12"))           # ساخته می‌شود تا خودِ این فایل را نگهبان نگیرد
        self.assertTrue(looks_like_a_real_lan_address(lan))
        for ok in (b"192.168.1.10", b"192.168.0.1", b"192.168.0.0", b"192.0.2.10", b"198.51.100.7", b"10.0.0.5", b"127.0.0.1", b"87.107.160.17"):
            self.assertFalse(looks_like_a_real_lan_address(ok), ok)
        self.assertEqual([m.group(0) for m in IPV4_BYTES.finditer(b"v1.2.3.4.5 and " + lan + b":8080 and 1.2.3")], [lan])
