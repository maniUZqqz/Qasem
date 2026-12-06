"""آزمونِ عمقِ محتوای آموزشی (دورِ ششم): ۷ درسِ کم‌عمق بیش از ۴۰۰ واژه شده‌اند و همهٔ ۱۷۴ واژه تعریفِ کامل و مثالِ واقعیِ فارسی دارند.

ایرادِ بازبین: «واژه‌نامه کامل نیست: از ۱۷۴ واژه فقط ۱۴ تا example_fa دارند؛ میانگین تعریف ≈ ۷۲ نویسه»؛ «۷ درس زیر ۱۵۰ واژه‌اند».
این آزمون‌ها (روی دیتابیسِ آزمونِ مهاجرت‌شده) همان را قفل می‌کنند و هم‌چنین سنجیده می‌شود که بازنویسیِ مهاجرت ویرایشِ دستیِ ادمین را پاک نمی‌کند و دوباره‌اجراپذیر است.
"""
from __future__ import annotations

import re

from django.test import TestCase

from . import learn_extra, learn_glossary_plus, seed_learn
from .learn_glossary import GLOSSARY
from .learn_mod_d import GLOSSARY_D
from .models_learn import GlossaryTerm, Lesson
from .tests_base import _get

THIN_LESSONS = ("l11-incoterms-what", "l13-incoterm-price", "l16-exchange-rates", "l26-origin-insurance-inspection", "l31-lanes-valuation", "l36-market-research", "l37-find-negotiate")
#: واژه‌هایی که بخشی از محتوایشان قاعدهٔ ایرانیِ متغیر/مبهم است و باید «توجه:» داشته باشند
MUST_WARN = ("nima", "sana", "one-time-card", "statistical-registration", "kolbar", "peddler", "border-coop", "epl", "drawback", "customs-fx-rate", "ice-exchange",
             "order-registration", "mandatory-standard", "export-incentive")
PERSIAN = re.compile(r"[؀-ۿ]")


class LessonDepthTests(TestCase):
    """۷ درسِ کم‌عمق: بیش از ۴۰۰ واژه، با مثالِ عددی، نکتهٔ کلیدیِ تازه و حقیقتِ متغیرِ دارای منبع و تاریخ."""

    def test_seven_lessons_have_depth(self):
        """هر ۷ درس دست‌کم ۴۰۰ واژه دارند (بازبین ≥ ۳۵۰ خواست) و بخشِ «مثال/خطاهای رایج» دارند."""
        for key in THIN_LESSONS:
            ls = Lesson.objects.get(key=key)
            words = len(ls.body.split())
            self.assertGreaterEqual(words, 400, f"{key}: {words} واژه")
            self.assertTrue(re.search(r"[۰-۹]{2,}", ls.body), f"{key}: مثالِ عددی ندارد")
            self.assertGreaterEqual(ls.body.count("\n## "), 4, key)

    def test_facts_carry_source_and_date(self):
        """حقیقت‌های تازه (و قدیمی) هر درس منبع، نشانی/عنوان، تاریخِ بررسی و اطمینان دارند؛ درس‌های دارای حقیقتِ تازه واقعاً افزوده شده‌اند."""
        for key, facts in learn_extra.APPEND_FACTS.items():
            ls = Lesson.objects.get(key=key)
            texts = {f["text"] for f in ls.changing_facts}
            for f in facts:
                self.assertIn(f["text"], texts, key)
                self.assertTrue(f["source_title"] and f["checked_on"] and f["confidence"] in ("official", "secondary", "general"), f)
        self.assertEqual(set(learn_extra.APPEND_FACTS), set(THIN_LESSONS))

    def test_new_key_points_present(self):
        """نکته‌های کلیدیِ تازه به انتهای نکته‌های هر درس اضافه شده‌اند."""
        for key in THIN_LESSONS:
            ls = Lesson.objects.get(key=key)
            for p in learn_extra.APPEND_POINTS[key][-2:]:
                self.assertIn(p, ls.key_points, key)

    def test_depth_is_idempotent_and_keeps_admin_edit(self):
        """اجرای دوبارهٔ ارتقا بدنه را دوبار نمی‌افزاید؛ ویرایشِ دستیِ ادمین حفظ می‌شود و فقط بخشِ افزوده به انتها می‌چسبد."""
        before = len(Lesson.objects.get(key="l11-incoterms-what").body)
        self.assertEqual(seed_learn.upgrade_content(_get)["extra"]["appended"], 0)
        self.assertEqual(len(Lesson.objects.get(key="l11-incoterms-what").body), before)
        ls = Lesson.objects.get(key="l37-find-negotiate")
        ls.body = "متنِ ویرایش‌شدهٔ مدیر"
        ls.save()
        got = seed_learn.upgrade_content(_get)["extra"]
        self.assertEqual(got["appended"], 1)
        ls.refresh_from_db()
        self.assertTrue(ls.body.startswith("متنِ ویرایش‌شدهٔ مدیر"))
        self.assertIn("ایمیلِ اولِ خوب", ls.body)
        self.assertEqual(seed_learn.upgrade_content(_get)["extra"]["appended"], 0)

    def test_course_version_bumped(self):
        """نسخهٔ دوره با مهاجرتِ ۰۰۰۷ به ۴ می‌رسد."""
        from .models_learn import Course

        self.assertEqual(Course.objects.get(key=seed_learn.COURSE_KEY).version, seed_learn.CONTENT_VERSION)
        self.assertGreaterEqual(seed_learn.CONTENT_VERSION, 4)


class GlossaryDepthTests(TestCase):
    """۱۷۴ واژه: تعریفِ کامل‌تر و مثالِ واقعیِ فارسی برای همه؛ مبهم‌ها «توجه:» دارند."""

    def test_plus_covers_exactly_the_terms(self):
        """`PLUS` دقیقاً کلیدهای واژه‌نامه را می‌پوشاند (نه کم، نه اضافه)."""
        keys = {g[0] for g in [*GLOSSARY, *GLOSSARY_D, *learn_extra.GLOSSARY_E]}
        self.assertEqual(len(keys), 174)
        self.assertEqual(set(learn_glossary_plus.PLUS), keys)

    def test_every_term_has_example_and_full_definition(self):
        """همهٔ ۱۷۴ واژه در دیتابیس مثالِ فارسیِ ≥ ۶۰ نویسه و تعریفِ ≥ ۱۵۰ نویسه دارند؛ میانگینِ تعریف بسیار بیشتر از ۷۲ نویسهٔ قبلی است."""
        rows = list(GlossaryTerm.objects.all())
        self.assertEqual(len(rows), 174)
        for g in rows:
            self.assertGreaterEqual(len(g.example_fa), 60, g.key)
            self.assertTrue(PERSIAN.search(g.example_fa), g.key)
            self.assertGreaterEqual(len(g.definition_fa), 150, g.key)
        avg = sum(len(g.definition_fa) for g in rows) / len(rows)
        self.assertGreater(avg, 220)

    def test_uncertain_terms_are_flagged(self):
        """موارد مبهمِ ایرانی «توجه:» دارند و در `UNCERTAIN` هستند؛ هیچ قانونی از خودمان نساخته‌ایم (ماده‌ی قانونیِ عددی فقط از منبع‌های ثبت‌شده)."""
        for k in MUST_WARN:
            self.assertIn(k, learn_glossary_plus.UNCERTAIN, k)
            row = GlossaryTerm.objects.get(key=k)
            self.assertIn("توجه:", row.definition_fa + row.example_fa, k)
        self.assertGreaterEqual(len(learn_glossary_plus.UNCERTAIN), len(MUST_WARN))

    def test_examples_are_not_copies_of_definitions(self):
        """مثال با تعریف یکی نیست و بخشِ زیادی از آن‌ها عددِ نمونه یا سناریوی مشخص دارند."""
        with_digits = 0
        for g in GlossaryTerm.objects.all():
            self.assertNotEqual(g.example_fa.strip(), g.definition_fa.strip(), g.key)
            with_digits += bool(re.search(r"[۰-۹0-9]", g.example_fa))
        self.assertGreater(with_digits, 100)

    def test_refresh_only_touches_pristine_rows_and_is_idempotent(self):
        """ردیفِ دست‌نخوردهٔ قدیمی به متنِ تازه می‌رسد؛ ردیفِ ویرایش‌شدهٔ ادمین (تعریف یا مثال) دست‌نخورده می‌ماند؛ بار دوم صفر."""
        base = {t[0]: t for t in [*GLOSSARY, *GLOSSARY_D, *learn_extra.GLOSSARY_E]}
        old_fob, old_cif = base["fob"], base["cif"]
        GlossaryTerm.objects.filter(key="fob").update(definition_fa=old_fob[5], example_fa=old_fob[6])
        GlossaryTerm.objects.filter(key="cif").update(definition_fa="تعریفِ ویرایش‌شدهٔ مدیر", example_fa="مثالِ ویرایش‌شدهٔ مدیر")
        got = seed_learn.refresh_glossary_plus(_get)
        self.assertGreaterEqual(got["definitions"], 1)
        fob, cif = GlossaryTerm.objects.get(key="fob"), GlossaryTerm.objects.get(key="cif")
        self.assertEqual((fob.definition_fa, fob.example_fa), learn_glossary_plus.PLUS["fob"])
        self.assertEqual((cif.definition_fa, cif.example_fa), ("تعریفِ ویرایش‌شدهٔ مدیر", "مثالِ ویرایش‌شدهٔ مدیر"))
        self.assertEqual(seed_learn.refresh_glossary_plus(_get), {"definitions": 0, "examples": 0})

    def test_search_still_finds_terms(self):
        """جست‌وجو در واژه‌نامه هنوز کار می‌کند و حالا در تعریفِ کامل‌تر هم می‌یابد."""
        from rest_framework.test import APIClient
        from django.contrib.auth.models import User

        u = User.objects.create_user("depth-reader", password="x")
        c = APIClient()
        c.force_authenticate(u)
        r = c.get("/api/v1/trade/learn/glossary/", {"q": "کوتاژ"}).json()
        self.assertGreaterEqual(r["count"], 1)
        r = c.get("/api/v1/trade/learn/glossary/", {"q": "FOB"}).json()
        self.assertTrue(any(x["key"] == "fob" for x in r["results"]))
        one = c.get("/api/v1/trade/learn/glossary/fob/").json()
        self.assertTrue(one["example_fa"] and len(one["definition_fa"]) > 150)
