"""آزمونِ محتوای آموزشی (دوره، درس، واژه‌نامه، آزمون، راهنمای بافتاری)، دادهٔ مرجع و APIهای آموزش/مرجع/HS.

دو لایه: (۱) یکپارچگیِ داده‌ای که مهاجرتِ `0002_seed` ریخته (ارجاع‌ها درست، هر حقیقتِ متغیر منبع و تاریخ دارد، آزمون‌ها معتبرند،
seed دوباره‌اجراشدنی است)؛ (۲) رفتارِ APIهای `/api/v1/trade/learn|ref|hs/…` (نمره‌دهیِ آزمون در سرور و ...).
"""
from __future__ import annotations

import datetime as dt
import io
import re

from django.apps import apps as django_apps
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from . import learn_help, seed_learn, stages
from .models_learn import Course, GlossaryTerm, HelpTopic, Lesson, LessonProgress, Module, Quiz, QuizAttempt, QuizQuestion
from .models_ref import HsChapter, HsHeading, HsSection, RegParam
from .tests_base import TradeCase

BASE = "/api/v1/trade/"
#: نامِ محصولاتِ ابزارهای نرم‌افزاریِ ممنوع در متنِ رابط
FORBIDDEN_WORDS = ("adobe", "photoshop", "illustrator", "acrobat")


def _get(name):
    """مدلِ واقعیِ اپِ trade با نام."""
    return django_apps.get_model("trade", name)


class SeedCountsTests(TestCase):
    """مهاجرتِ `0002_seed` محتوا را ریخته و دوباره‌اجراکردنِ seed چیزی تکرار نمی‌کند."""

    def test_migration_populated_everything(self):
        """۱۴ فصل، دست‌کم ۴۶ درس، ۷۰ پرسش، ۱۶۸ واژه و راهنما برای تمامِ کلیدهای قالب‌ها (و بخش‌های افزوده) در دیتابیسِ آزمون هست."""
        self.assertEqual(Course.objects.count(), 1)
        self.assertEqual(Module.objects.count(), 14)
        self.assertGreaterEqual(Lesson.objects.count(), 46)
        self.assertGreaterEqual(QuizQuestion.objects.count(), 70)
        self.assertGreaterEqual(GlossaryTerm.objects.count(), 168)
        self.assertEqual(Quiz.objects.count(), 14)
        self.assertGreaterEqual(HelpTopic.objects.count(), len(stages.all_help_keys()))
        self.assertEqual(HsSection.objects.count(), 21)
        self.assertEqual(HsChapter.objects.count(), 96)
        self.assertEqual(HsHeading.objects.count(), 1228)  # ۱۲۲۹ ردیفِ فایل منهای «۹۹۹۹» (کدِ ساختگیِ Comtrade که سرفصلِ HS نیست)
        self.assertFalse(HsHeading.objects.filter(code="9999").exists())

    def test_seed_all_is_idempotent(self):
        """اجرای دوبارهٔ seed_all تعدادِ هیچ جدولی را عوض نمی‌کند و چیزِ تازه‌ای نمی‌سازد."""
        models = ("Course", "Module", "Lesson", "Quiz", "QuizQuestion", "GlossaryTerm", "HelpTopic", "HsHeading", "RegParam", "Incoterm", "Country", "Currency", "ContainerType")
        before = {m: _get(m).objects.count() for m in models}
        res = seed_learn.seed_all(_get)
        self.assertEqual({m: _get(m).objects.count() for m in models}, before)
        self.assertEqual(res["course"], {"modules": 0, "lessons": 0, "questions": 0})
        self.assertEqual(res["hs"], {"sections": 0, "chapters": 0, "headings": 0})
        for key in ("countries", "currencies", "incoterms", "containers", "params", "glossary", "help"):
            self.assertEqual(res[key], 0, key)

    def test_command_refresh_restores_edited_text(self):
        """`trade_seed` بی‌پرچم متنِ ویرایش‌شده را دست نمی‌زند؛ با `--refresh` به متنِ اصلی برمی‌گردد."""
        lesson = Lesson.objects.first()
        original = lesson.body
        lesson.body = "ویرایشِ دستی"
        lesson.save()
        out = io.StringIO()
        call_command("trade_seed", stdout=out)
        lesson.refresh_from_db()
        self.assertEqual(lesson.body, "ویرایشِ دستی")
        call_command("trade_seed", "--refresh", stdout=out)
        lesson.refresh_from_db()
        self.assertEqual(lesson.body, original)
        self.assertTrue(out.getvalue().strip())


class ContentIntegrityTests(TestCase):
    """درستیِ ارجاع‌ها و کاملیِ محتوای آموزشی."""

    def test_lesson_glossary_keys_exist(self):
        """همهٔ واژه‌های مرتبطِ هر درس در واژه‌نامه هست."""
        keys = set(GlossaryTerm.objects.values_list("key", flat=True))
        for lesson in Lesson.objects.all():
            for k in lesson.glossary_keys:
                self.assertIn(k, keys, f"{lesson.key} -> {k}")

    def test_glossary_see_also_exist(self):
        """ارجاعِ «ببینید» در هر واژه به واژه‌ای موجود اشاره دارد و واژه به خودش ارجاع نمی‌دهد."""
        keys = set(GlossaryTerm.objects.values_list("key", flat=True))
        for term in GlossaryTerm.objects.all():
            self.assertTrue(term.definition_fa.strip(), term.key)
            for k in term.see_also:
                self.assertIn(k, keys, f"{term.key} -> {k}")
                self.assertNotEqual(k, term.key)

    def test_help_covers_every_template_key(self):
        """برای هر کلیدِ راهنمایی که قالبِ مرحله‌ها/سندها/فهرستِ انطباق می‌فرستد، راهنما هست."""
        have = set(HelpTopic.objects.values_list("key", flat=True))
        missing = stages.all_help_keys() - have
        self.assertFalse(missing, sorted(missing))
        self.assertEqual(len(learn_help.HELP), len({h[0] for h in learn_help.HELP}))

    def test_help_references_exist_and_text_complete(self):
        """هر راهنما «این چیست/چرا مهم است» دارد و درس و واژهٔ ارجاعی‌اش وجود دارد."""
        lessons = set(Lesson.objects.values_list("key", flat=True))
        terms = set(GlossaryTerm.objects.values_list("key", flat=True))
        for h in HelpTopic.objects.all():
            self.assertTrue(h.title_fa.strip() and h.what_fa.strip() and h.why_fa.strip(), h.key)
            if h.lesson_key:
                self.assertIn(h.lesson_key, lessons, h.key)
            if h.glossary_key:
                self.assertIn(h.glossary_key, terms, h.key)

    def test_every_module_has_lessons_and_a_valid_quiz(self):
        """هر فصل درس و آزمون دارد؛ پرسش‌ها چهارگزینه‌ای‌اند، گزینهٔ درست در بازه است و توضیحِ پاسخ نوشته شده."""
        for m in Module.objects.all():
            self.assertTrue(m.lessons.exists(), m.key)
            self.assertTrue(m.goals, m.key)
            quiz = m.quiz
            self.assertTrue(50 <= quiz.pass_pct <= 100, m.key)
            questions = list(quiz.questions.all())
            self.assertGreaterEqual(len(questions), 4, m.key)
            for q in questions:
                self.assertEqual(len(q.options), 4, f"{m.key}#{q.order}")
                self.assertEqual(len(set(q.options)), 4, f"گزینهٔ تکراری در {m.key}#{q.order}")
                self.assertLess(q.correct_index, len(q.options), f"{m.key}#{q.order}")
                self.assertTrue(q.explanation_fa.strip(), f"{m.key}#{q.order}")

    def test_seeded_correct_option_matches_source(self):
        """پس از درهم‌ریختنِ گزینه‌ها، گزینهٔ درستِ ذخیره‌شده همان متنِ گزینهٔ درستِ منبع است و گزینه‌ها گم یا تکراری نشده‌اند."""
        for m in seed_learn.all_modules():
            quiz = Quiz.objects.get(module__key=m["key"])
            for qi, qq in enumerate(m["quiz"]["questions"], 1):
                row = quiz.questions.get(order=qi)
                self.assertEqual(row.options[row.correct_index], qq["options"][qq["correct"]], f"{m['key']}#{qi}")
                self.assertEqual(sorted(row.options), sorted(qq["options"]), f"{m['key']}#{qi}")

    def test_shuffle_options_is_deterministic(self):
        """درهم‌ریختن قطعی است (دو بار اجرا یکسان)، گزینهٔ درست را حفظ می‌کند و برای پرسش‌های مختلف فرق می‌کند."""
        opts = ["الف", "ب", "ج", "د"]
        a = seed_learn.shuffle_options("m1", 1, opts, 0)
        self.assertEqual(a, seed_learn.shuffle_options("m1", 1, opts, 0))
        for n in range(1, 30):
            shuffled, idx = seed_learn.shuffle_options("m1", n, opts, 0)
            self.assertEqual(shuffled[idx], "الف")
            self.assertEqual(sorted(shuffled), sorted(opts))
        self.assertGreater(len({seed_learn.shuffle_options("m1", n, opts, 0)[1] for n in range(1, 30)}), 1)

    def test_quiz_answers_are_not_always_the_same_slot(self):
        """جای گزینهٔ درست در کلِ پرسش‌ها پخش است (حدس‌زدنِ «همیشه گزینهٔ اول» جواب نمی‌دهد)."""
        slots = [q.correct_index for q in QuizQuestion.objects.all()]
        for i in range(4):
            self.assertGreaterEqual(slots.count(i), len(slots) // 10, i)

    def test_lessons_are_substantial(self):
        """هر درس متن، نکتهٔ کلیدی و زمانِ مطالعه دارد؛ ترتیبِ درس‌های هر فصل پیوسته است."""
        for lesson in Lesson.objects.select_related("module"):
            self.assertGreaterEqual(len(lesson.body), 200, lesson.key)
            self.assertTrue(lesson.key_points, lesson.key)
            self.assertGreater(lesson.minutes, 0, lesson.key)
        for m in Module.objects.all():
            self.assertEqual(list(m.lessons.values_list("order", flat=True)), list(range(1, m.lessons.count() + 1)), m.key)

    def test_changing_facts_carry_source_and_date(self):
        """هر «حقیقتِ متغیر» در درس‌ها متن، عنوانِ منبع، تاریخِ بررسی و میزانِ اطمینان دارد؛ منبعِ رسمی/ثانویه نشانیِ http هم دارد."""
        total = 0
        for lesson in Lesson.objects.all():
            for f in lesson.changing_facts:
                total += 1
                tag = f"{lesson.key}: {f.get('text', '')[:30]}"
                self.assertTrue(f.get("text"), tag)
                self.assertTrue(f.get("source_title"), tag)
                self.assertIn(f.get("confidence"), ("official", "secondary", "guess", "general"), tag)
                if f["confidence"] != "general":  # «general» = دانشِ عمومیِ آموزشی، بدونِ نشانیِ واحد
                    self.assertRegex(f.get("source_url", ""), r"^https?://", tag)
                self.assertRegex(f.get("checked_on", ""), r"^\d{4}-\d{2}-\d{2}$", tag)
                dt.date.fromisoformat(f["checked_on"])
        self.assertGreater(total, 20)

    def test_regulatory_params_have_source_date_and_confidence(self):
        """هر پارامترِ مقرراتی مقدار، منبع، تاریخِ بررسی و میزانِ اطمینان دارد؛ حدس‌ها صریح علامت خورده‌اند."""
        self.assertGreater(RegParam.objects.count(), 10)
        for p in RegParam.objects.all():
            self.assertTrue(p.value_num is not None or p.value_text, p.key)
            self.assertTrue(p.source_title, p.key)
            self.assertIsNotNone(p.last_checked, p.key)
            self.assertIn(p.confidence, ("official", "secondary", "guess"), p.key)
            if p.source_url:
                self.assertRegex(p.source_url, r"^https?://", p.key)

    def test_no_forbidden_product_names_in_ui_text(self):
        """نامِ محصولاتِ ممنوع (Adobe/Photoshop/…) در هیچ متنِ آموزشی نیست."""
        blobs = []
        for lesson in Lesson.objects.all():
            blobs.append((lesson.key, " ".join([lesson.title_fa, lesson.body, lesson.example, " ".join(lesson.key_points)])))
        for t in GlossaryTerm.objects.all():
            blobs.append((t.key, f"{t.term_fa} {t.term_en} {t.definition_fa} {t.example_fa}"))
        for h in HelpTopic.objects.all():
            blobs.append((h.key, f"{h.title_fa} {h.what_fa} {h.why_fa} {h.tip_fa}"))
        for q in QuizQuestion.objects.all():
            blobs.append((f"q{q.pk}", f"{q.text_fa} {' '.join(q.options)} {q.explanation_fa}"))
        for key, text in blobs:
            low = text.lower()
            for w in FORBIDDEN_WORDS:
                self.assertNotIn(w, low, key)

    def test_no_unreplaced_placeholders(self):
        """نشانه‌های نیمه‌کاره (TODO، XXX، ؟؟؟، {…}) در متنِ آموزشی نمانده است."""
        pat = re.compile(r"TODO|XXX|\?\?\?|؟؟؟|\{[a-z_]+\}")
        for lesson in Lesson.objects.all():
            for field in (lesson.body, lesson.example):
                self.assertIsNone(pat.search(field), lesson.key)
        for h in HelpTopic.objects.all():
            self.assertIsNone(pat.search(h.what_fa + h.why_fa + h.tip_fa), h.key)


class LearnApiTests(TradeCase):
    """APIِ آموزش: دوره، درس، «خواندم»، واژه‌نامه، آزمون، راهنما و جست‌وجو."""

    def setUp(self):
        """کاربرِ واردشده (غیرعضوِ هر فروشگاه هم می‌تواند بخواند)."""
        super().setUp()
        self.c = self.api(self.viewer)

    def test_requires_login(self):
        """بدونِ ورود ⇐ ۴۰۱/۴۰۳ برای آموزش و مرجع."""
        anon = APIClient()
        for path in ("learn/course/", "learn/glossary/", "ref/incoterms/", "hs/sections/"):
            self.assertIn(anon.get(BASE + path).status_code, (401, 403), path)

    def test_any_logged_in_user_reads_learning_without_membership(self):
        """مالکِ فروشگاهِ دیگر هم دوره را می‌بیند (آموزش سراسری است، نه فروشگاهی)."""
        r = self.api(self.other_owner).get(BASE + "learn/course/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()["modules"]), 14)

    def test_course_tree_and_progress(self):
        """درختِ دوره با ۱۳ فصل؛ پیشرفتِ اولیه صفر؛ بعد از «خواندم» درصد بالا می‌رود و با DELETE برمی‌گردد."""
        data = self.c.get(BASE + "learn/course/").json()
        self.assertEqual(data["progress"]["done"], 0)
        self.assertEqual(data["progress"]["total"], Lesson.objects.count())
        self.assertEqual(data["course"]["key"], seed_learn.COURSE_KEY)
        first = data["modules"][0]["lessons"][0]["key"]
        self.assertEqual([m["order"] for m in data["modules"]], sorted(m["order"] for m in data["modules"]))
        r = self.c.post(BASE + f"learn/lessons/{first}/complete/")
        self.assertEqual(r.json(), {"done": True})
        self.c.post(BASE + f"learn/lessons/{first}/complete/")  # دوباره: تکرار نمی‌سازد
        self.assertEqual(LessonProgress.objects.filter(user=self.viewer).count(), 1)
        data = self.c.get(BASE + "learn/course/").json()
        self.assertEqual(data["progress"]["done"], 1)
        self.assertGreaterEqual(data["progress"]["pct"], 1)
        self.assertTrue(data["modules"][0]["lessons"][0]["done"])
        # پیشرفتِ هر کاربر جداست
        other = self.api(self.admin).get(BASE + "learn/course/").json()
        self.assertEqual(other["progress"]["done"], 0)
        self.assertEqual(self.c.delete(BASE + f"learn/lessons/{first}/complete/").json(), {"done": False})
        self.assertEqual(self.c.get(BASE + "learn/course/").json()["progress"]["done"], 0)

    def test_lesson_detail_neighbours_and_glossary(self):
        """درس: متنِ کامل، واژه‌های مرتبط، درسِ قبل/بعد (اولین بی‌قبل، آخرین بی‌بعد)."""
        keys = list(Lesson.objects.values_list("key", flat=True))
        r = self.c.get(BASE + f"learn/lessons/{keys[0]}/").json()
        self.assertIsNone(r["prev"])
        self.assertEqual(r["next"], keys[1])
        self.assertTrue(r["body"])
        self.assertIn("changing_facts", r)
        last = self.c.get(BASE + f"learn/lessons/{keys[-1]}/").json()
        self.assertIsNone(last["next"])
        self.assertEqual(last["prev"], keys[-2])
        with_terms = Lesson.objects.exclude(glossary_keys=[]).first()
        r = self.c.get(BASE + f"learn/lessons/{with_terms.key}/").json()
        self.assertEqual({g["key"] for g in r["glossary"]}, set(with_terms.glossary_keys))
        self.assertEqual(self.c.get(BASE + "learn/lessons/no-such-lesson/").status_code, 404)
        self.assertEqual(self.c.post(BASE + "learn/lessons/no-such-lesson/complete/").status_code, 404)

    def test_glossary_search_and_filter(self):
        """واژه‌نامه: فهرستِ کامل، جست‌وجو (فارسی/انگلیسی/مخفف) و فیلترِ دسته، و یک واژه با کلید."""
        r = self.c.get(BASE + "learn/glossary/").json()
        self.assertGreaterEqual(r["count"], 168)
        self.assertGreaterEqual(len(r["categories"]), 5)
        r = self.c.get(BASE + "learn/glossary/", {"q": "FOB"}).json()
        self.assertTrue(any(t["abbreviation"] == "FOB" or "FOB" in t["term_en"] for t in r["results"]))
        cat = r["results"][0]["category"]
        r2 = self.c.get(BASE + "learn/glossary/", {"category": cat}).json()
        self.assertTrue(r2["results"])
        self.assertTrue(all(t["category"] == cat for t in r2["results"]))
        one = GlossaryTerm.objects.first()
        self.assertEqual(self.c.get(BASE + f"learn/glossary/{one.key}/").json()["term_fa"], one.term_fa)
        self.assertEqual(self.c.get(BASE + "learn/glossary/no-such-term/").status_code, 404)

    def test_quiz_get_hides_answers(self):
        """پرسش‌های آزمون بدونِ گزینهٔ درست و بدونِ توضیحِ پاسخ فرستاده می‌شود."""
        m = Module.objects.first()
        r = self.c.get(BASE + f"learn/quiz/{m.key}/").json()
        self.assertEqual(len(r["questions"]), m.quiz.questions.count())
        raw = str(r)
        self.assertNotIn("correct_index", raw)
        self.assertNotIn("explanation", raw)
        for q in r["questions"]:
            self.assertEqual(len(q["options"]), 4)
        self.assertEqual(self.c.get(BASE + "learn/quiz/no-such-module/").status_code, 404)

    def test_quiz_grading_on_server(self):
        """نمره‌دهی: همه درست ⇐ ۱۰۰٪ و قبول؛ همه غلط ⇐ ۰ و مردود؛ بی‌پاسخ غلط است؛ تلاش‌ها ذخیره می‌شود و بهترین نتیجه در دوره می‌آید."""
        m = Module.objects.first()
        qs = list(m.quiz.questions.all())
        right = [q.correct_index for q in qs]
        r = self.c.post(BASE + f"learn/quiz/{m.key}/", {"answers": right}, format="json").json()
        self.assertEqual((r["correct"], r["total"], r["pct"], r["passed"]), (len(qs), len(qs), 100, True))
        self.assertTrue(all(x["ok"] for x in r["results"]))
        self.assertTrue(all(x["explanation_fa"] for x in r["results"]))
        wrong = [(q.correct_index + 1) % 4 for q in qs]
        r = self.c.post(BASE + f"learn/quiz/{m.key}/", {"answers": wrong}, format="json").json()
        self.assertEqual((r["correct"], r["pct"], r["passed"]), (0, 0, False))
        r = self.c.post(BASE + f"learn/quiz/{m.key}/", {"answers": [None] * len(qs)}, format="json").json()
        self.assertEqual(r["correct"], 0)
        self.assertEqual(QuizAttempt.objects.filter(user=self.viewer, quiz=m.quiz).count(), 3)
        best = self.c.get(BASE + "learn/course/").json()["modules"][0]["quiz_best"]
        self.assertEqual((best["correct"], best["passed"]), (len(qs), True))

    def test_quiz_pass_threshold(self):
        """مرزِ قبولی: با نمرهٔ قبولیِ ۶۰٪، سه پاسخِ درست قبول و دو پاسخِ درست مردود است (روی ۴ تا ۵ پرسش)."""
        m = Module.objects.first()
        Quiz.objects.filter(pk=m.quiz.pk).update(pass_pct=60)
        qs = list(m.quiz.questions.all())[:5]
        QuizQuestion.objects.filter(quiz=m.quiz).exclude(pk__in=[q.pk for q in qs]).delete()
        ans = lambda n: [q.correct_index if i < n else (q.correct_index + 1) % 4 for i, q in enumerate(qs)]  # noqa: E731
        self.assertTrue(self.c.post(BASE + f"learn/quiz/{m.key}/", {"answers": ans(3)}, format="json").json()["passed"])
        self.assertFalse(self.c.post(BASE + f"learn/quiz/{m.key}/", {"answers": ans(2)}, format="json").json()["passed"])

    def test_quiz_bad_answers_rejected(self):
        """تعدادِ پاسخِ نادرست یا غیرِ فهرست ⇐ ۴۰۰ با کدِ bad_answers و ثبتِ هیچ تلاشی."""
        m = Module.objects.first()
        for body in ({"answers": [0]}, {"answers": "x"}, {}):
            r = self.c.post(BASE + f"learn/quiz/{m.key}/", body, format="json")
            self.assertEqual(r.status_code, 400, body)
            self.assertEqual(r.json()["error"]["code"], "bad_answers")
        self.assertFalse(QuizAttempt.objects.exists())

    def test_help_single_multiple_and_list(self):
        """راهنما: یک کلید، چند کلید با فهرستِ «نبوده»، کلیدِ ناشناخته ۴۰۴، و فهرستِ همهٔ کلیدها."""
        key = "stage_import_lc"
        if not HelpTopic.objects.filter(key=key).exists():
            key = sorted(stages.all_help_keys())[0]
        one = self.c.get(BASE + f"learn/help/{key}/").json()
        self.assertEqual(one["key"], key)
        self.assertTrue(one["what_fa"] and one["why_fa"])
        many = self.c.get(BASE + "learn/help/", {"keys": f"{key},nope-key"}).json()
        self.assertEqual([h["key"] for h in many["results"]], [key])
        self.assertEqual(many["missing"], ["nope-key"])
        allkeys = self.c.get(BASE + "learn/help/").json()["keys"]
        self.assertGreaterEqual(len(allkeys), len(stages.all_help_keys()))
        r = self.c.get(BASE + "learn/help/nope-key/")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["error"]["code"], "no_help")

    def test_help_volatile_note(self):
        """راهنماهای «متغیر» هشدارِ استاندارد را در `volatile_note` می‌آورند؛ بقیه رشتهٔ خالی."""
        vol = HelpTopic.objects.filter(volatile=True).first()
        non = HelpTopic.objects.filter(volatile=False).first()
        self.assertIsNotNone(vol)
        self.assertIsNotNone(non)
        self.assertEqual(self.c.get(BASE + f"learn/help/{vol.key}/").json()["volatile_note"], learn_help.VOLATILE_NOTE_FA)
        self.assertEqual(self.c.get(BASE + f"learn/help/{non.key}/").json()["volatile_note"], "")

    def test_unified_search(self):
        """جست‌وجوی یکپارچه: کمتر از ۲ نویسه ⇐ خالی؛ «اینکوترمز» درس/واژه/راهنما می‌یابد و هر نتیجه نوع و کلید دارد."""
        self.assertEqual(self.c.get(BASE + "learn/search/", {"q": "ا"}).json(), {"results": []})
        r = self.c.get(BASE + "learn/search/", {"q": "اینکوترمز"}).json()["results"]
        self.assertTrue(r)
        self.assertTrue(all(x["type"] in ("lesson", "glossary", "help") and x["key"] and x["title"] for x in r))
        self.assertIn("lesson", {x["type"] for x in r})


class RefAndHsApiTests(TradeCase):
    """APIِ دادهٔ مرجع و مرورگرِ کدِ HS."""

    def setUp(self):
        """کاربرِ واردشده."""
        super().setUp()
        self.c = self.api(self.viewer)

    def test_reference_lists(self):
        """اینکوترمز ۱۱ تا، ارزها، کشورها (با جست‌وجو)، کانتینرها و پارامترها (هر پارامتر منبع و تاریخ دارد)."""
        inc = self.c.get(BASE + "ref/incoterms/").json()
        self.assertEqual(len(inc), 11)
        self.assertEqual({i["code"] for i in inc}, {"EXW", "FCA", "FAS", "FOB", "CPT", "CIP", "CFR", "CIF", "DAP", "DPU", "DDP"})
        self.assertTrue(any(c["code"] == "USD" for c in self.c.get(BASE + "ref/currencies/").json()))
        az = self.c.get(BASE + "ref/countries/", {"q": "AZ"}).json()
        self.assertTrue(any(c["iso2"] == "AZ" for c in az))
        self.assertTrue(self.c.get(BASE + "ref/containers/").json())
        params = self.c.get(BASE + "ref/params/").json()
        self.assertTrue(params)
        self.assertTrue(all(p["source_title"] and p["last_checked"] and p["confidence"] for p in params))

    def test_stage_templates_and_doc_types(self):
        """قالبِ مرحله‌ها: ۹ مرحلهٔ واردات و ۱۱ مرحلهٔ صادرات؛ نوعِ سندها با صادرکننده و راهنما."""
        r = self.c.get(BASE + "ref/stages/").json()
        self.assertEqual((len(r["import"]), len(r["export"])), (9, 11))
        self.assertTrue(all(s["title"] and s["help"] for d in r.values() for s in d))
        docs = self.c.get(BASE + "ref/doc-types/").json()
        self.assertTrue(docs)
        self.assertTrue(all(d["code"] and d["fa"] and d["help"] for d in docs))

    def test_enums_cover_what_the_ui_needs(self):
        """فهرستِ مقدارهای مجاز (برای منوهای رابط) و معیارهای بازار و مؤلفه‌های اینکوترمز را می‌دهد."""
        r = self.c.get(BASE + "ref/enums/").json()
        for key in ("directions", "payment_methods", "deal_statuses", "stage_statuses", "lc_types", "market_criteria", "incoterm_components", "levy_bases", "generated_kinds"):
            self.assertTrue(r[key], key)
        self.assertEqual({d["value"] for d in r["directions"]}, {"import", "export"})

    def test_unknown_ref_is_404(self):
        """مرجعِ ناشناخته ⇐ ۴۰۴ با کدِ unknown_ref؛ سطحِ ناشناختهٔ HS ⇐ bad_level."""
        r = self.c.get(BASE + "ref/nothing/")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (404, "unknown_ref"))
        r = self.c.get(BASE + "hs/nothing/")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (404, "bad_level"))

    def test_hs_browse(self):
        """مرور: ۲۱ بخش؛ فصل‌های یک بخش؛ سرفصل‌های فصلِ ۳۹."""
        secs = self.c.get(BASE + "hs/sections/").json()
        self.assertEqual(len(secs), 21)
        sec = secs[6]
        chs = self.c.get(BASE + "hs/chapters/", {"section": sec["code"]}).json()
        self.assertTrue(chs)
        heads = self.c.get(BASE + "hs/headings/", {"chapter": "39"}).json()
        self.assertIn("3917", {h["code"] for h in heads})
        self.assertTrue(all(h["code"].startswith("39") for h in heads))

    def test_hs_search_by_code_and_name(self):
        """جست‌وجو با کد (پیشوند) و با نامِ انگلیسی؛ ورودیِ خالی ⇐ فهرستِ خالی."""
        r = self.c.get(BASE + "hs/search/", {"q": "3917"}).json()["results"]
        self.assertTrue(any(x["code"] == "3917" and x["level"] == "heading" for x in r))
        r = self.c.get(BASE + "hs/search/", {"q": "pumps"}).json()["results"]
        self.assertIn("8413", {x["code"] for x in r})
        r = self.c.get(BASE + "hs/search/", {"q": "39"}).json()["results"]
        self.assertTrue(any(x["level"] == "chapter" and x["code"] == "39" for x in r))
        self.assertEqual(self.c.get(BASE + "hs/search/", {"q": ""}).json()["results"], [])

    def test_hs_persian_names_present_for_major_chapters(self):
        """نامِ فارسیِ هر ۹۶ فصل و ۲۱ بخش پر است (سرفصل‌ها فقط برای فصل‌های ترجمه‌شده)."""
        self.assertFalse(HsChapter.objects.filter(name_fa="").exists())
        self.assertFalse(HsSection.objects.filter(name_fa="").exists())
        self.assertTrue(HsHeading.objects.filter(code="3917").exclude(name_fa="").exists())

    def test_user_model_untouched(self):
        """خواندنِ آموزش هیچ کاربری نمی‌سازد."""
        n = User.objects.count()
        self.c.get(BASE + "learn/course/")
        self.assertEqual(User.objects.count(), n)
