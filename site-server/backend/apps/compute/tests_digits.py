# -*- coding: utf-8 -*-
"""آزمون‌های «رقم‌های فارسی در متنِ دیده‌شده» (compute/digits.py، ۱۴۰۵/۰۹/۱۶): عددهای سادهٔ داخلِ جملهٔ فارسی فارسی می‌شوند؛ کد، نسخه، نشانی و خطای خام نه."""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: ProseDigitsTests
# وابسته به: compute.digits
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
        text = "عامل v2.39 روی 192.168.8.159 و http://87.107.160.17:8040 با qwen3:30b کارِ comfy.graph را x86 اجرا کرد"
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
