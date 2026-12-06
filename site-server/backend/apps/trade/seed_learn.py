"""ریختنِ محتوای آموزشی (دوره، فصل‌ها، درس‌ها، آزمون‌ها، واژه‌نامه، راهنمای بافتاری) در دیتابیس.

هر تابعِ `seed_*(get)` یک تابعِ `get(نامِ مدل)` می‌گیرد (مدلِ واقعی یا مدلِ تاریخیِ مهاجرت) و فقط ردیف‌های نبوده را می‌سازد (idempotent)؛
با `refresh=True` متنِ ردیف‌های موجود هم از نو نوشته می‌شود (ویرایش‌های ادمین را بازنویسی می‌کند، پس با احتیاط).
`seed_all(get)` همهٔ دادهٔ مرجع (seed_ref) و آموزشی را یک‌جا می‌ریزد؛ هم دستورِ `trade_seed` و هم مهاجرتِ `0002_seed` از آن استفاده می‌کنند.
"""
from __future__ import annotations

import copy
import datetime as dt
import random

from . import learn_extra
from .learn_glossary import GLOSSARY
from .learn_glossary_plus import PLUS as GLOSSARY_PLUS
from .learn_help import HELP
from .learn_mod_a import MODULES_A
from .learn_mod_b import MODULES_B
from .learn_mod_c import MODULES_C
from .learn_mod_d import GLOSSARY_D, HELP_D, MODULES_D
from .learn_sources import CHECKED

COURSE_KEY = "trade-course"
COURSE_TITLE = "آموزشِ تجارت، واردات و صادرات (برای ایران)"
COURSE_SUMMARY = (
    "دوره‌ای گام‌به‌گام برای کسی که می‌خواهد واردات و صادرات را از صفر یاد بگیرد و درست انجام دهد: کارتِ بازرگانی و سامانهٔ جامعِ تجارت، کدِ HS و تعرفه، "
    "اینکوترمز، قیمت‌گذاری، پرداخت و اعتبار اسنادی، تعهدِ ارزی، اسناد، حمل، گمرک، انطباق و تحریم، بازار و قرارداد، و دو نمونهٔ کاملِ عملی. "
    "هر چیزی که مدام عوض می‌شود با منبع و تاریخِ آخرین بررسی نوشته شده است."
)
COURSE_LEVEL = "از تازه‌کار تا حرفه‌ای"
CONTENT_VERSION = 4  # ۴: عمقِ ۷ درسِ کم‌عمق + تعریفِ کامل و مثالِ واقعی برای همهٔ واژه‌ها (دورِ ششم)
#: نمکِ ثابتِ درهم‌ریختنِ گزینه‌ها (تغییرش جای گزینهٔ درستِ همهٔ پرسش‌ها را عوض می‌کند)
SHUFFLE_SALT = "trade-quiz-1"


def shuffle_options(module_key: str, number: int, options: list, correct: int) -> tuple[list, int]:
    """گزینه‌های یک پرسش را با نمکِ ثابت درهم می‌ریزد تا گزینهٔ درست همیشه اولی نباشد.

    در متنِ منبع گزینهٔ درست را اول می‌نویسیم (خواناتر برای ویرایش)؛ اینجا ترتیبِ نمایشی ساخته می‌شود.
    ورودی: کلیدِ فصل، شمارهٔ پرسش در فصل، فهرستِ گزینه‌ها، نشانیِ گزینهٔ درست در منبع. خروجی: (گزینه‌های درهم، نشانیِ تازهٔ گزینهٔ درست).
    نتیجه قطعی است: با هر بار اجرا و روی هر ماشین یکسان درمی‌آید (آزمونِ درهم‌ریختنِ تصادفی لازم نیست).
    """
    order = list(range(len(options)))
    random.Random(f"{SHUFFLE_SALT}:{module_key}:{number}").shuffle(order)
    return [options[i] for i in order], order.index(correct)


def all_modules() -> list[dict]:
    """همهٔ فصل‌ها به ترتیب (۱۴ فصل) با تکمیل‌های `learn_extra`: درس‌های تازه، بخش‌های افزوده به درس‌های کم‌عمق و پرسش‌های تازهٔ آزمون.

    روی یک کپی کار می‌کند تا ماژول‌های پایه دست‌نخورده بمانند و فراخوانیِ دوباره همان نتیجه را بدهد.
    """
    mods = copy.deepcopy([*MODULES_A, *MODULES_B, *MODULES_C, *MODULES_D])
    for m in mods:
        lessons = []
        for ls in m["lessons"]:
            key = ls["key"]
            if key in learn_extra.APPEND_BODY:
                ls["body"] = ls["body"].rstrip() + learn_extra.APPEND_BODY[key]
            if key in learn_extra.APPEND_POINTS:
                ls["key_points"] = [*ls.get("key_points", []), *learn_extra.APPEND_POINTS[key]]
            if key in learn_extra.APPEND_FACTS:
                ls["changing_facts"] = [*ls.get("changing_facts", []), *learn_extra.APPEND_FACTS[key]]
            lessons.append(ls)
            lessons.extend(copy.deepcopy(learn_extra.NEW_AFTER.get(key, [])))
        m["lessons"] = lessons
        if m.get("quiz") and m["key"] in learn_extra.QUIZ_EXTRA:
            m["quiz"]["questions"] = [*m["quiz"]["questions"], *copy.deepcopy(learn_extra.QUIZ_EXTRA[m["key"]])]
    return mods


def apply_extra_to_existing(get) -> dict:
    """تکمیل‌های `learn_extra` را به دیتابیسِ موجود می‌رساند (مهاجرت‌های ۰۰۰۶ و ۰۰۰۷): بخش‌های افزوده را به انتهای بدنهٔ درس‌های موجود می‌چسباند، نکته‌های کلیدیِ
    تازه و «حقیقتِ متغیر»های تازه (با منبع و تاریخ) را اضافه می‌کند، ترتیبِ درس‌ها را با چینشِ نهایی هم‌خوان می‌کند و نسخهٔ دوره را بالا می‌برد.

    «افزودن» است نه بازنویسی: اگر متنِ افزوده پیش‌تر در بدنه باشد (نصبِ تازه یا اجرای دوباره) کاری نمی‌کند و ویرایش‌های ادمین حفظ می‌شود.
    خروجی: {appended, points, facts, reordered}.
    """
    Lesson, Course = get("Lesson"), get("Course")
    made = {"appended": 0, "points": 0, "facts": 0, "reordered": 0}
    for key, text in learn_extra.APPEND_BODY.items():
        ls = Lesson.objects.filter(key=key).first()
        if ls is None:
            continue
        changed = False
        if text.strip() not in ls.body:
            ls.body, changed = ls.body.rstrip() + text, True
            made["appended"] += 1
        have = list(ls.key_points or [])
        extra = [p for p in learn_extra.APPEND_POINTS.get(key, []) if p not in have]
        if extra:
            ls.key_points, changed = [*have, *extra], True
            made["points"] += len(extra)
        known = {f.get("text") for f in (ls.changing_facts or []) if isinstance(f, dict)}
        new_facts = [f for f in learn_extra.APPEND_FACTS.get(key, []) if f["text"] not in known]
        if new_facts:
            ls.changing_facts, changed = [*(ls.changing_facts or []), *new_facts], True
            made["facts"] += len(new_facts)
        if changed:
            ls.save()
    # درس‌هایی که فقط «حقیقتِ متغیر» افزوده شده و متنِ بدنه‌ای ندارند (کلیدشان در APPEND_BODY نیست)
    for key in set(learn_extra.APPEND_FACTS) - set(learn_extra.APPEND_BODY):
        ls = Lesson.objects.filter(key=key).first()
        known = {f.get("text") for f in (ls.changing_facts or []) if isinstance(f, dict)} if ls else set()
        new_facts = [f for f in learn_extra.APPEND_FACTS[key] if f["text"] not in known]
        if ls and new_facts:
            ls.changing_facts = [*(ls.changing_facts or []), *new_facts]
            ls.save()
            made["facts"] += len(new_facts)
    for m in all_modules():
        for i, ls in enumerate(m["lessons"], start=1):
            made["reordered"] += Lesson.objects.filter(key=ls["key"]).exclude(order=i).update(order=i)
    Course.objects.filter(key=COURSE_KEY).update(version=CONTENT_VERSION)
    return made


def upgrade_content(get) -> dict:
    """همهٔ تکمیل‌های محتوایی (درس و پرسشِ تازه، واژه‌های تازه، بخش‌های افزوده) را روی دیتابیسِ موجود اعمال می‌کند؛ دوباره‌اجراپذیر. خروجی: شمارش‌ها."""
    out = {"course": seed_course(get)}
    out["glossary"] = seed_glossary(get)
    out["glossary_plus"] = refresh_glossary_plus(get)
    out["extra"] = apply_extra_to_existing(get)
    return out


def seed_course(get, refresh: bool = False) -> dict:
    """دوره، فصل‌ها، درس‌ها و آزمون‌ها را می‌سازد؛ برمی‌گرداند {modules, lessons, questions} (تعدادِ تازه‌ساخته‌شده)."""
    Course, Module, Lesson, Quiz, Question = get("Course"), get("Module"), get("Lesson"), get("Quiz"), get("QuizQuestion")
    made = {"modules": 0, "lessons": 0, "questions": 0}
    reviewed = dt.date.fromisoformat(CHECKED)
    course, created = Course.objects.get_or_create(key=COURSE_KEY, defaults={
        "title_fa": COURSE_TITLE, "summary_fa": COURSE_SUMMARY, "level_fa": COURSE_LEVEL, "version": CONTENT_VERSION, "reviewed_on": reviewed})
    if not created and refresh:
        course.title_fa, course.summary_fa, course.level_fa, course.version, course.reviewed_on = COURSE_TITLE, COURSE_SUMMARY, COURSE_LEVEL, CONTENT_VERSION, reviewed
        course.save()
    for mi, m in enumerate(all_modules(), start=1):
        mdef = {"course": course, "order": mi, "title_fa": m["title"], "summary_fa": m["summary"], "goals": m["goals"]}
        mod, created = Module.objects.get_or_create(key=m["key"], defaults=mdef)
        made["modules"] += int(created)
        if not created and refresh:
            for k, v in mdef.items():
                setattr(mod, k, v)
            mod.save()
        for li, ls in enumerate(m["lessons"], start=1):
            ldef = {"module": mod, "order": li, "title_fa": ls["title"], "minutes": ls.get("minutes", 5), "body": ls["body"], "example": ls.get("example", ""),
                    "key_points": ls.get("key_points", []), "changing_facts": ls.get("changing_facts", []), "glossary_keys": ls.get("glossary", []),
                    "tool_hint": ls.get("tool", "")}
            obj, created = Lesson.objects.get_or_create(key=ls["key"], defaults=ldef)
            made["lessons"] += int(created)
            if not created and refresh:
                for k, v in ldef.items():
                    setattr(obj, k, v)
                obj.save()
        q = m.get("quiz")
        if not q:
            continue
        quiz, qcreated = Quiz.objects.get_or_create(module=mod, defaults={"title_fa": q["title"], "pass_pct": q.get("pass_pct", 60)})
        if not qcreated and refresh:
            quiz.title_fa, quiz.pass_pct = q["title"], q.get("pass_pct", 60)
            quiz.save()
        have = quiz.questions.count()
        if qcreated or (refresh and have != len(q["questions"])):
            quiz.questions.all().delete()
            have = 0
        for qi, qq in enumerate(q["questions"], start=1):
            options, correct = shuffle_options(m["key"], qi, qq["options"], qq["correct"])
            if qi <= have:
                if refresh:
                    Question.objects.filter(quiz=quiz, order=qi).update(text_fa=qq["q"], options=options, correct_index=correct, explanation_fa=qq["why"])
                continue
            Question.objects.create(quiz=quiz, order=qi, text_fa=qq["q"], options=options, correct_index=correct, explanation_fa=qq["why"])
            made["questions"] += 1
    return made


def seed_glossary(get, refresh: bool = False) -> int:
    """واژه‌نامه را می‌سازد؛ برمی‌گرداند تعدادِ تازه‌ساخته‌شده."""
    G = get("GlossaryTerm")
    n = 0
    for key, fa, en, abbr, cat, definition, example, see in [*GLOSSARY, *GLOSSARY_D, *learn_extra.GLOSSARY_E]:
        definition, example = GLOSSARY_PLUS.get(key, (definition, example))  # تعریفِ کامل‌تر و مثالِ واقعی (دورِ ششم)؛ نبودنِ کلید ⇒ متنِ کوتاهِ قدیمی
        defaults = {"term_fa": fa, "term_en": en, "abbreviation": abbr, "category": cat, "definition_fa": definition, "example_fa": example, "see_also": list(see)}
        obj, created = G.objects.get_or_create(key=key, defaults=defaults)
        n += int(created)
        if not created and refresh:
            for k, v in defaults.items():
                setattr(obj, k, v)
            obj.save()
    return n


def refresh_glossary_plus(get) -> dict:
    """تعریفِ کامل‌تر و مثالِ واقعیِ `learn_glossary_plus.PLUS` را به ردیف‌های موجودِ واژه‌نامه می‌رساند (مهاجرتِ ۰۰۰۷)؛ فقط ردیف‌های «دست‌نخورده».

    «دست‌نخورده» یعنی تعریف (یا مثال) هنوز دقیقاً همان متنِ کوتاهِ قدیمیِ بذرپاشی‌شده است (یا مثال خالی است)؛ ردیفی که ادمین ویرایش کرده بازنویسی نمی‌شود.
    دوباره‌اجراپذیر: بار دوم صفر. خروجی: {definitions, examples} (تعدادِ به‌روزشده‌ها).
    """
    G = get("GlossaryTerm")
    base = {t[0]: t for t in [*GLOSSARY, *GLOSSARY_D, *learn_extra.GLOSSARY_E]}
    made = {"definitions": 0, "examples": 0}
    for key, (definition, example) in GLOSSARY_PLUS.items():
        row, old = G.objects.filter(key=key).first(), base.get(key)
        if row is None or old is None:
            continue
        fields = []
        if row.definition_fa in ("", old[5]) and row.definition_fa != definition:
            row.definition_fa = definition
            fields.append("definition_fa")
            made["definitions"] += 1
        if row.example_fa in ("", old[6]) and row.example_fa != example:
            row.example_fa = example
            fields.append("example_fa")
            made["examples"] += 1
        if fields:
            row.save(update_fields=fields)
    return made


def seed_help(get, refresh: bool = False) -> int:
    """راهنمای بافتاری را می‌سازد؛ برمی‌گرداند تعدادِ تازه‌ساخته‌شده."""
    H = get("HelpTopic")
    n = 0
    for key, title, what, why, tip, lesson, glossary, volatile in [*HELP, *HELP_D]:
        defaults = {"title_fa": title, "what_fa": what, "why_fa": why, "tip_fa": tip, "lesson_key": lesson, "glossary_key": glossary, "volatile": volatile}
        obj, created = H.objects.get_or_create(key=key, defaults=defaults)
        n += int(created)
        if not created and refresh:
            for k, v in defaults.items():
                setattr(obj, k, v)
            obj.save()
    return n


def seed_all(get, refresh: bool = False) -> dict:
    """همهٔ دادهٔ مرجع (کشور، ارز، اینکوترمز، کانتینر، پارامترها، HS) و آموزشی را می‌ریزد؛ برمی‌گرداند شمارشِ هر بخش."""
    from . import seed_ref

    out = {
        "countries": seed_ref.seed_countries(get, refresh),
        "currencies": seed_ref.seed_currencies(get, refresh),
        "incoterms": seed_ref.seed_incoterms(get, refresh),
        "containers": seed_ref.seed_containers(get, refresh),
        "params": seed_ref.seed_params(get, refresh),
        "hs": seed_ref.seed_hs(get, refresh),
    }
    out["course"] = seed_course(get, refresh)
    out["glossary"] = seed_glossary(get, refresh)
    out["help"] = seed_help(get, refresh)
    return out
