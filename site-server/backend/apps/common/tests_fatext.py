"""آزمون‌های «common» — موضوع: fatext (10 آزمون در 3 کلاس).
کلاس‌ها: FaTextTests، NegationTests، FaDatetimeTests.
اجرا: `python manage.py test apps.common.tests_fatext`
"""

from django.test import SimpleTestCase

from . import fatext


class FaTextTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Fa Text Tests» (پایه: SimpleTestCase)."""

    def test_digits_roundtrip(self):
        """آزمون: digits roundtrip."""
        self.assertEqual(fatext.en_digits("۹۸٪ و ٣٥"), "98٪ و 35")
        self.assertEqual(fatext.fa_digits("12 از 8"), "۱۲ از ۸")
        self.assertEqual(fatext.fa_digits(None), "")

    def test_normalize_unifies_the_ways_one_claim_can_be_typed(self):
        """آزمون: normalize unifies the ways one claim can be typed."""
        self.assertEqual(fatext.normalize("۹۸٪ رضایت"), fatext.normalize("98% رضایت"))
        self.assertEqual(fatext.normalize("۹۸ ٪ رضایت"), fatext.normalize("۹۸٪ رضایت"))
        # half-space, kasra, Arabic ي/ك
        self.assertEqual(fatext.normalize("جایگزينِ مربي"), fatext.normalize("جایگزین مربی"))
        self.assertEqual(fatext.normalize("می‌خواهد"), fatext.normalize("میخواهد"))

    def test_contains_phrase(self):
        """آزمون: contains phrase."""
        self.assertTrue(fatext.contains_phrase("رضایتِ ۹۸٪ مربی‌ها", "۹۸٪"))
        self.assertTrue(fatext.contains_phrase("only 98% happy", "۹۸٪"))
        self.assertFalse(fatext.contains_phrase("هدفِ ما جایگزین‌کردنِ مربی نیست", "جایگزین مربی"))
        self.assertFalse(fatext.contains_phrase("anything", ""))


class NegationTests(SimpleTestCase):
    """«جایگزینِ مربی نیست» is the brand's own answer; it must not trip the
    ban on the CLAIM «جایگزین مربی» (the flagship question «جای مربی رو
    می‌گیره؟» got its answer rejected and the chat escalated)."""

    BANNED = ["جایگزین مربی", "تضمین", "درمان", "بدون خطا", "۹۸٪ رضایت"]

    def hits(self, text):
        """ابزارِ کمکیِ آزمون: hits."""
        return [p for p in self.BANNED if fatext.contains_phrase(text, p, ignore_negated=True)]

    def test_the_brands_own_denials_pass(self):
        """آزمون: the brands own denials pass."""
        for text in [
            "نه 🙂 چغر جایگزینِ مربی نیست؛ پیش‌نویس می‌دهد و بازبینی و تصمیمِ نهایی با خودِ مربی است.",
            "نه، چغر جایگزینِ مربی نیست",
            "ما نتیجه را تضمین نمی‌کنیم؛ چغر پیش‌نویس می‌دهد.",
            "ما نتیجه را تضمین نمی کنیم.",
            "چغر درمان نمی‌کند؛ برای این موضوع با پزشک مشورت کن.",
            "چغر نمی‌خواهد جایگزین مربی شود.",
            "هدفِ ما جایگزین مربی شدن نیست.",
            "جایگزین مربی نمی‌شود و نخواهد شد.",
            "هوش مصنوعی ممکن است اشتباه کند و برنامه بدون خطا نیست.",
            "رضایتِ ۹۸٪ نیست",
            "جایگزینِ مربی نیست🙂",
        ]:
            self.assertEqual(self.hits(text), [], text)

    def test_the_claims_themselves_are_still_caught(self):
        """آزمون: the claims themselves are still caught."""
        for text, phrase in [
            ("چغر جایگزینِ مربی است", "جایگزین مربی"),
            ("چغر جایگزین مربی می‌شود", "جایگزین مربی"),
            ("نه تنها جایگزین مربی است، بلکه ارزان‌تر است", "جایگزین مربی"),
            ("نتیجه را تضمین می‌کنیم", "تضمین"),
            ("تضمین می‌دهیم و پشتیبانی نداریم", "تضمین"),
            ("ما تضمین می‌کنیم؛ نگران نباش", "تضمین"),
            ("این برنامه بدون خطا کار می‌کند", "بدون خطا"),
            ("۹۸٪ رضایت داریم", "۹۸٪ رضایت"),
            ("نتیجه تضمین است. چغر چیزی کم ندارد", "تضمین"),
        ]:
            self.assertIn(phrase, self.hits(text), text)

    def test_one_denied_and_one_made_claim_in_the_same_reply_is_a_violation(self):
        """آزمون: one denied and one made claim in the same reply is a violation."""
        self.assertEqual(
            self.hits("چغر جایگزینِ مربی نیست، ولی نتیجه را تضمین می‌کنیم."), ["تضمین"],
        )

    def test_default_matching_is_unchanged(self):
        """آزمون: default matching is unchanged."""
        # without the flag the plain substring rule stays exactly as before
        self.assertTrue(fatext.contains_phrase("چغر جایگزینِ مربی نیست", "جایگزین مربی"))


class FaDatetimeTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Fa Datetime Tests» (پایه: SimpleTestCase)."""

    def test_iso_utc_is_shown_in_tehran_shamsi(self):
        """آزمون: iso utc is shown in tehran shamsi."""
        # 2026-11-14 02:30 UTC = 06:00 Tehran = 1405/08/23
        self.assertEqual(fatext.fa_datetime("2026-11-14T02:30:00+00:00"), "۱۴۰۵/۰۸/۲۳ ۰۶:۰۰")
        self.assertEqual(fatext.fa_datetime("2026-11-14T02:30:00Z", with_time=False), "۱۴۰۵/۰۸/۲۳")

    def test_late_evening_utc_rolls_to_the_next_tehran_day(self):
        """آزمون: late evening utc rolls to the next tehran day."""
        self.assertEqual(fatext.fa_datetime("2026-11-13T21:00:00Z", with_time=False), "۱۴۰۵/۰۸/۲۳")

    def test_unreadable_is_empty(self):
        """آزمون: unreadable is empty."""
        self.assertEqual(fatext.fa_datetime("not a date"), "")
        self.assertEqual(fatext.fa_datetime(None), "")


class MarketFixHygieneTests(SimpleTestCase):
    """رقم، تاریخ و یکتاسازیِ متنِ فارسی (۱۲/۰۵، آزمونِ بازار)."""

    def test_fa_text_digits_protects_machine_readable_tokens(self):
        """رقمِ متنِ فارسی ⇒ فارسی (اعشار «٫»، هزارگان «٬»)؛ نشانی، دامنه، ایمیل، کدِ کالا و تلفنِ بلند لاتین می‌ماند؛ اجرای دوباره بی‌اثر."""
        out = fatext.fa_text_digits("سایز: 75، 63 و 12.5 و 1,300 — PE100 و DN25 و https://wa.me/989199122517 و abaone.net و 09199122517 و 0971240-83532-0073 و a@b.ir")
        self.assertIn("۷۵، ۶۳ و ۱۲٫۵ و ۱٬۳۰۰", out)
        for keep in ("PE100", "DN25", "https://wa.me/989199122517", "abaone.net", "09199122517", "0971240-83532-0073", "a@b.ir"):
            self.assertIn(keep, out)
        self.assertEqual(fatext.fa_text_digits(out), out)

    def test_phone_and_whatsapp_helpers(self):
        """شمارهٔ ایرانی ⇒ لاتینِ بی‌فاصله؛ پیوندِ wa.me با رقمِ لاتین از شماره، از پیوندِ فارسی‌رقم و از 0098؛ نامعتبر ⇒ ''."""
        self.assertEqual(fatext.latin_phone("۰۹۱۹-۹۱۲ ۲۵۱۷"), "09199122517")
        self.assertEqual(fatext.wa_link("09199122517"), "https://wa.me/989199122517")
        self.assertEqual(fatext.wa_link("https://wa.me/۹۸۹۱۹۹۱۲۲۵۱۷"), "https://wa.me/989199122517")
        self.assertEqual(fatext.wa_link("0098 919 912 2517"), "https://wa.me/989199122517")
        self.assertEqual(fatext.wa_link("abc"), "")

    def test_iso_dates_become_jalali(self):
        """«2026-12-03» داخلِ متن ⇒ «۱۴۰۵/۰۹/۱۲»؛ بقیهٔ متن دست‌نخورده؛ iso_dates_in باقی‌مانده‌ها را می‌یابد."""
        self.assertEqual(fatext.jalalize_iso_dates("در 2026-12-03؛ شروع"), "در ۱۴۰۵/۰۹/۱۲؛ شروع")
        self.assertEqual(fatext.iso_dates_in("a 2026-12-03 b"), ["2026-12-03"])
        self.assertEqual(fatext.iso_dates_in("۱۴۰۵/۰۹/۱۲"), [])
        self.assertTrue(fatext.mixed_digits("75 و ۶۳"))
        self.assertFalse(fatext.mixed_digits("75 PE100"))

    def test_sort_numeric_list(self):
        """مقدارهای عددی صعودی و بی‌تکرار؛ غیرِ عددی با همان ترتیب."""
        self.assertEqual(fatext.sort_numeric_list(["75", "63", "90", "110", "63"]), ["63", "75", "90", "110"])
        self.assertEqual(fatext.sort_numeric_list(["نر", "ماده", "نر"]), ["نر", "ماده"])

    def test_dedupe_text_drops_the_restated_sentence(self):
        """جملهٔ هم‌معنا (و تکه‌جملهٔ کاملاً-تکراریِ پشتِ آن) حذف می‌شود؛ جملهٔ حاویِ عددِ تازه می‌ماند؛ بی‌اثرِ تکرارپذیر."""
        text = ("آبپاش، اتصالات و شیرآلاتِ آبیاری برای مزرعه، باغ و گلخانه. هر کالا با جدولِ سایزهایش، مستقیم از تولیدکننده.\n"
                "آبپاش، اتصالات و شیرآلات برای مزرعه، باغ و گلخانه؛ مستقیم از تولیدکننده.\n"
                "گروه‌های کالا در سایت: رایزر — ۸ خانواده، ۵۴۳ کالا.")
        out = fatext.dedupe_text(text)
        self.assertEqual(out.count("مستقیم از تولیدکننده"), 1)
        self.assertIn("۵۴۳ کالا", out)
        self.assertEqual(fatext.dedupe_text(out), out)

    def test_dedupe_keeps_a_group_entry_whose_name_was_mentioned_but_numbers_are_new(self):
        """«آبپاش — ۵ خانواده، ۶ کالا» در فهرستِ گروه‌ها می‌ماند هرچند «آبپاش» در جملهٔ اول آمده (عددهای تازه)؛ همان ردیفِ کاملاً تکراری حذف می‌شود."""
        text = ("آبپاش، اتصالات و شیرآلاتِ آبیاری برای مزرعه.\n"
                "گروه‌های کالا در سایت: رایزر — ۸ خانواده، ۵۴۳ کالا؛ آبپاش — ۵ خانواده، ۶ کالا؛ شیرآلات — ۱۵ خانواده، ۲۱۱ کالا.")
        out = fatext.dedupe_text(text)
        self.assertIn("آبپاش — ۵ خانواده، ۶ کالا", out)
        self.assertIn("شیرآلات — ۱۵ خانواده، ۲۱۱ کالا", out)
        twice = "رایزر — ۸ خانواده، ۵۴۳ کالا. رایزر — ۸ خانواده، ۵۴۳ کالا."
        self.assertEqual(fatext.dedupe_text(twice).count("رایزر"), 1)
        self.assertEqual(fatext.dedupe_text(out), out)

    def test_replace_latin_brand_keeps_domains(self):
        """«ABAone»ِ داخلِ جمله و هشتگ ⇒ فارسی؛ «abaone.net» و ABAoneX دست‌نخورده."""
        out = fatext.replace_latin_brand("از ABAone #ABAone abaone.net https://abaone.net/x ABAoneX", "ABAone", "اباوان")
        self.assertEqual(out, "از اباوان #اباوان abaone.net https://abaone.net/x ABAoneX")

    def test_strip_marks_removes_kasra_but_keeps_letters(self):
        """«شیرآلاتِ آبیاری» ⇒ «شیرآلات آبیاری»؛ نیم‌فاصله و ی/ک دست‌نخورده؛ بی‌اثرِ تکرارپذیر."""
        self.assertEqual(fatext.strip_marks("شیرآلاتِ آبیاری و می\u200cخواهد"), "شیرآلات آبیاری و می\u200cخواهد")
        self.assertEqual(fatext.strip_marks(fatext.strip_marks("دعوتِ")), "دعوت")

