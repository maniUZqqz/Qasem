"""API دادهٔ مرجع و آموزشِ تجارت (سراسری؛ هر کاربرِ واردشده می‌خواند — لازم نیست عضوِ فروشگاه باشد): `/api/v1/trade/…`.

مرجع: کشورها، ارزها، اینکوترمز، کانتینر، پارامترهای مقرراتی (با منبع و تاریخ)، نوعِ سندها، قالبِ مرحله‌ها، جدولِ HS و جست‌وجو.
آموزش: دوره/فصل/درس، تیک «خواندم»، واژه‌نامه، آزمونِ هر فصل (نمره‌دهی در سرور؛ پاسخِ درست تا پیش از ثبتِ پاسخ لو نمی‌رود)،
راهنمای بافتاری برای هر کلید، و جست‌وجوی یکپارچه.
"""
from __future__ import annotations

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from . import calc, services, stages as st, textnorm
from .models_core import Deal, GeneratedDocument, Party, Payment, Shipment, TradeProduct
from .models_learn import Course, GlossaryTerm, HelpTopic, Lesson, LessonProgress, Module, Quiz, QuizAttempt
from .models_ref import ContainerType, Country, Currency, HsChapter, HsHeading, HsSection, Incoterm, RegParam
from .serializers import (
    ContainerTypeSer, CountrySer, CurrencySer, GlossarySer, HelpSer, HsChapterSer, HsHeadingSer, HsSectionSer, IncotermSer, LessonSer, RegParamSer,
)


class RefView(APIView):
    """دادهٔ مرجعِ سراسری — GET `ref/<name>/`: countries | currencies | incoterms | containers | params | doc-types | stages | enums (شاملِ گزینه‌های بخش‌های افزوده)."""

    def get(self, request, name):
        """فهرستِ مرجعِ خواسته‌شده (کوچک و بدونِ صفحه‌بندی)."""
        if name == "countries":
            qs = Country.objects.filter(is_active=True)
            q = (request.query_params.get("q") or "").strip()
            if q:  # نامِ فارسی/انگلیسیِ نرمال‌شده، یا کدِ دقیقِ iso2/iso3
                qs = qs.filter(Q(pk__in=textnorm.matching_ids(qs, ("name_fa", "name_en"), q)) | Q(iso2__iexact=q) | Q(iso3__iexact=q))
            return Response(CountrySer(qs, many=True).data)
        if name == "currencies":
            return Response(CurrencySer(Currency.objects.filter(is_active=True), many=True).data)
        if name == "incoterms":
            return Response(IncotermSer(Incoterm.objects.all(), many=True).data)
        if name == "containers":
            return Response(ContainerTypeSer(ContainerType.objects.all(), many=True).data)
        if name == "params":
            return Response(RegParamSer(RegParam.objects.all(), many=True).data)
        if name == "doc-types":
            return Response([{"code": k, "fa": v["fa"], "en": v["en"], "issuer": v["issuer"], "help": v["help"]} for k, v in st.DOC_TYPES.items()])
        if name == "stages":
            return Response({d: [{"key": s["key"], "title": s["title"], "who": s["who"], "days": s["days"], "optional": s["optional"], "help": s["help"],
                                  "tasks": [{"key": t["key"], "title": t["title"], "when": t["when"], "required": t["required"]} for t in s["tasks"]],
                                  "documents": [{"kind": x["kind"], "when": x["when"], "required": x["required"]} for x in s["docs"]]}
                                 for s in st.stages_for(d)] for d in ("import", "export")})
        if name == "enums":
            from . import models_core as m, models_ext as x

            lab = lambda ch: [{"value": a, "label": b} for a, b in ch]  # noqa: E731
            return Response({
                "directions": lab(m.DIRECTIONS), "modes": lab(m.MODES), "payment_methods": lab(m.PAYMENT_METHODS), "deal_statuses": lab(m.DEAL_STATUSES),
                "stage_statuses": lab(m.STAGE_STATUSES), "doc_statuses": lab(m.DOC_STATUSES), "party_kinds": lab(m.Party.KINDS), "party_statuses": lab(m.Party.STATUSES),
                "screening": lab(m.Party.SCREENING), "product_tags": lab(m.TradeProduct.TAGS), "payment_kinds": lab(m.Payment.KINDS), "payment_methods_pay": lab(m.Payment.METHODS),
                "lc_types": lab(m.LetterOfCredit.TYPES), "lc_statuses": lab(m.LetterOfCredit.STATUSES), "shipment_statuses": lab(m.Shipment.STATUSES),
                "settlement_methods": lab(m.CommitmentSettlement.METHODS), "compliance_kinds": lab(m.ComplianceItem.KINDS), "compliance_statuses": lab(m.ComplianceItem.STATUSES),
                "rate_kinds": lab(m.ExchangeRate.KINDS), "generated_kinds": lab(m.GeneratedDocument.KINDS), "generated_langs": lab(m.GeneratedDocument.LANGS),
                "party_sources": lab(m.Party.SOURCES), "doc_langs": lab(m.Party.DOC_LANGS), "fx_supplies": lab(m.FX_SUPPLIES),
                "fair_statuses": lab(x.TradeFair.STATUSES), "fair_roles": lab(x.TradeFair.ROLES), "rfq_kinds": lab(x.Rfq.KINDS), "rfq_statuses": lab(x.Rfq.STATUSES),
                "customs_lanes": lab(x.CustomsDeclaration.LANES), "customs_statuses": lab(x.CustomsDeclaration.STATUSES), "customs_procedures": lab(x.CustomsDeclaration.PROCEDURES),
                "cost_categories": lab(x.DealCost.CATEGORIES), "price_sources": lab(x.PriceObservation.SOURCES), "trade_flows": lab(x.TradeFlow.FLOWS),
                "market_decisions": lab(m.MarketStudy.DECISIONS), "market_criteria": [{"key": k, "label": v[0], "weight": str(v[1])} for k, v in calc.MARKET_CRITERIA.items()],
                "incoterm_components": [{"key": k, "label": calc.COMPONENT_LABELS[k]} for k in calc.COMPONENTS],
                "levy_bases": [{"value": "customs_value", "label": "ارزشِ گمرکی"}, {"value": "duty", "label": "حقوقِ گمرکی"}, {"value": "duty_total", "label": "حقوقِ ورودی (حقوق گمرکی + سود بازرگانی)"}, {"value": "fixed", "label": "مبلغِ ثابت (ریال)"}],
            })
        return Response({"detail": "مرجعِ ناشناخته.", "error": {"code": "unknown_ref", "message": "مرجعِ ناشناخته."}}, status=404)


class HsView(APIView):
    """مرورگرِ کدِ HS — GET `hs/<level>/`: sections | chapters (?section=) | headings (?chapter=) | search (?q=)."""

    def get(self, request, level):
        """مرورِ سلسله‌مراتبیِ HS یا جست‌وجو (کد یا نام). نامِ فارسیِ سرفصل فقط برای فصل‌های ترجمه‌شده پر است."""
        if level == "sections":
            return Response(HsSectionSer(HsSection.objects.all(), many=True).data)
        if level == "chapters":
            qs = HsChapter.objects.select_related("section")
            if request.query_params.get("section"):
                qs = qs.filter(section__code=request.query_params["section"])
            return Response(HsChapterSer(qs, many=True).data)
        if level == "headings":
            qs = HsHeading.objects.select_related("chapter")
            if request.query_params.get("chapter"):
                qs = qs.filter(chapter__code=request.query_params["chapter"])
            return Response(HsHeadingSer(qs, many=True).data)
        if level == "search":
            return Response({"results": services.hs_search(request.query_params.get("q", ""))})
        return Response({"detail": "سطحِ نامعتبر.", "error": {"code": "bad_level", "message": "سطحِ نامعتبر."}}, status=404)


def _done_keys(user) -> set[str]:
    """کلیدِ درس‌هایی که این کاربر «خوانده» است."""
    return set(LessonProgress.objects.filter(user=user).values_list("lesson__key", flat=True))


class CourseView(APIView):
    """GET `learn/course/`: ساختارِ دوره (فصل‌ها و درس‌ها بدونِ متنِ کامل) با پیشرفتِ این کاربر و بهترین نتیجهٔ آزمونِ هر فصل (`quiz_best` = `{correct,total,pct,passed}` یا null)."""

    def get(self, request):
        """درختِ دوره + درصدِ پیشرفت."""
        course = Course.objects.first()
        if course is None:
            return Response({"detail": "محتوای آموزشی هنوز بارگذاری نشده؛ دستورِ trade_seed را اجرا کنید.", "error": {"code": "no_course", "message": "محتوای آموزشی بارگذاری نشده."}}, status=404)
        done = _done_keys(request.user)
        attempts = {}
        for a in QuizAttempt.objects.filter(user=request.user).select_related("quiz__module"):
            k = a.quiz.module.key
            pct = round(a.correct * 100 / a.total) if a.total else 0
            # بهترین نتیجه بر پایهٔ «درصد» است، نه تعدادِ درست (آزمونِ فصل با تعدادِ پرسشِ متفاوت قابل‌مقایسه نمی‌ماند)
            if k not in attempts or pct > attempts[k]["pct"]:
                attempts[k] = {"correct": a.correct, "total": a.total, "pct": pct, "passed": a.passed}
        mods, total, finished = [], 0, 0
        for m in course.modules.prefetch_related("lessons"):
            ls = list(m.lessons.all())
            total += len(ls)
            finished += len([l for l in ls if l.key in done])
            mods.append({"key": m.key, "order": m.order, "title_fa": m.title_fa, "summary_fa": m.summary_fa, "goals": m.goals, "has_quiz": hasattr(m, "quiz"),
                         "quiz_best": attempts.get(m.key), "lessons": [{"key": l.key, "title_fa": l.title_fa, "minutes": l.minutes, "done": l.key in done} for l in ls]})
        return Response({"course": {"key": course.key, "title_fa": course.title_fa, "summary_fa": course.summary_fa, "level_fa": course.level_fa, "version": course.version,
                                    "reviewed_on": course.reviewed_on}, "modules": mods, "progress": {"done": finished, "total": total, "pct": round(finished * 100 / total) if total else 0}})


class LessonView(APIView):
    """GET `learn/lessons/<key>/` (متنِ کامل + واژه‌های مرتبط + درسِ قبل/بعد)؛ POST `learn/lessons/<key>/complete/` («خواندم»؛ DELETE برای برداشتن)."""

    def get(self, request, key, complete=None):
        """درس (مسیرِ `…/complete/` هم همین متد را با `complete=True` صدا می‌زند؛ GET روی آن همان درس را می‌دهد، نه ۵۰۰)."""
        lesson = get_object_or_404(Lesson.objects.select_related("module"), key=key)
        order = list(Lesson.objects.filter().values_list("key", flat=True))
        i = order.index(key)
        terms = GlossaryTerm.objects.filter(key__in=lesson.glossary_keys or [])
        data = LessonSer(lesson).data
        data.update({"done": LessonProgress.objects.filter(user=request.user, lesson=lesson).exists(), "glossary": GlossarySer(terms, many=True).data,
                     "prev": order[i - 1] if i > 0 else None, "next": order[i + 1] if i + 1 < len(order) else None, "module_title": lesson.module.title_fa})
        return Response(data)

    def post(self, request, key, complete=None):
        """علامتِ «خواندم»."""
        lesson = get_object_or_404(Lesson, key=key)
        LessonProgress.objects.get_or_create(user=request.user, lesson=lesson)
        return Response({"done": True})

    def delete(self, request, key, complete=None):
        """برداشتنِ علامتِ «خواندم»."""
        LessonProgress.objects.filter(user=request.user, lesson__key=key).delete()
        return Response({"done": False})


class GlossaryView(APIView):
    """GET `learn/glossary/?q=&category=`: واژه‌نامه (الفبایی)."""

    def get(self, request):
        """فهرستِ واژه‌ها؛ جست‌وجو در فارسی/انگلیسی/مخفف/تعریف."""
        qs = GlossaryTerm.objects.all()
        q = (request.query_params.get("q") or "").strip()
        if q:  # جست‌وجوی فارسیِ نرمال‌شده (کسره، ی/ک عربی، نیم‌فاصله ...)
            qs = textnorm.filter_queryset(qs, ("term_fa", "term_en", "abbreviation", "definition_fa"), q)
        if request.query_params.get("category"):
            qs = qs.filter(category=request.query_params["category"])
        cats = sorted(set(GlossaryTerm.objects.values_list("category", flat=True)))
        return Response({"count": qs.count(), "categories": [c for c in cats if c], "results": GlossarySer(qs, many=True).data})


class GlossaryTermView(APIView):
    """یک واژهٔ واژه‌نامه — GET `learn/glossary/<key>/`."""

    def get(self, request, key):
        """یک واژه."""
        return Response(GlossarySer(get_object_or_404(GlossaryTerm, key=key)).data)


class QuizView(APIView):
    """GET `learn/quiz/<module_key>/` (پرسش‌ها بدونِ پاسخِ درست)؛ POST با {answers: [شمارهٔ گزینه برای هر پرسش]} ⇒ نمره، درست/غلط و توضیحِ هر پرسش."""

    def get(self, request, module_key):
        """پرسش‌های آزمون."""
        quiz = get_object_or_404(Quiz.objects.select_related("module"), module__key=module_key)
        return Response({"module": module_key, "title_fa": quiz.title_fa, "pass_pct": quiz.pass_pct,
                         "questions": [{"id": q.pk, "order": q.order, "text_fa": q.text_fa, "options": q.options} for q in quiz.questions.all()]})

    def post(self, request, module_key):
        """نمره‌دهی: پاسخ‌ها به ترتیبِ پرسش‌ها (null = بی‌پاسخ). نتیجه ذخیره می‌شود."""
        quiz = get_object_or_404(Quiz, module__key=module_key)
        qs = list(quiz.questions.all())
        answers = request.data.get("answers") if hasattr(request.data, "get") else None  # بدنهٔ فهرست/رشته ⇒ ۴۰۰ (پیش‌تر AttributeError)
        if not isinstance(answers, list) or len(answers) != len(qs):
            return Response({"detail": f"باید پاسخِ {len(qs)} پرسش را بفرستید (null برای بی‌پاسخ).", "error": {"code": "bad_answers", "message": "تعدادِ پاسخ‌ها درست نیست."}}, status=400)
        correct, rows = 0, []
        for q, a in zip(qs, answers):
            ok = isinstance(a, int) and not isinstance(a, bool) and a == q.correct_index  # true/false یک پاسخ نیست (پیش‌تر true با گزینهٔ ۱ یکی می‌شد)
            correct += int(ok)
            rows.append({"id": q.pk, "your": a, "correct_index": q.correct_index, "ok": ok, "explanation_fa": q.explanation_fa})
        passed = bool(qs) and correct * 100 >= quiz.pass_pct * len(qs)
        QuizAttempt.objects.create(user=request.user, quiz=quiz, answers=answers, correct=correct, total=len(qs), passed=passed, taken_at=timezone.now())
        return Response({"correct": correct, "total": len(qs), "pct": round(correct * 100 / len(qs)) if qs else 0, "passed": passed, "pass_pct": quiz.pass_pct, "results": rows})


class HelpView(APIView):
    """GET `learn/help/?keys=a,b,c` (چند کلید) یا `learn/help/<key>/` (یک کلید) یا بی‌پارامتر ⇒ فهرستِ همهٔ کلیدها."""

    def get(self, request, key=None):
        """راهنمای بافتاری: «این چیست و چرا مهم است»."""
        if key:
            h = HelpTopic.objects.filter(key=key).first()
            if h is None:
                return Response({"detail": "راهنمایی برای این کلید ثبت نشده.", "error": {"code": "no_help", "message": "راهنما پیدا نشد."}}, status=404)
            return Response(HelpSer(h).data)
        keys = [k for k in (request.query_params.get("keys") or "").split(",") if k.strip()]
        if keys:
            found = {h.key: h for h in HelpTopic.objects.filter(key__in=keys)}
            return Response({"results": HelpSer([found[k] for k in keys if k in found], many=True).data, "missing": [k for k in keys if k not in found]})
        return Response({"keys": list(HelpTopic.objects.values_list("key", flat=True))})


class LearnSearchView(APIView):
    """GET `learn/search/?q=`: جست‌وجو در درس‌ها، واژه‌ها و راهنماها."""

    def get(self, request):
        """نتیجه‌ها با نوع و پیوندِ کلید؛ حداقل ۲ نویسه."""
        q = (request.query_params.get("q") or "").strip()
        if len(q) < 2:
            return Response({"results": []})
        out = []
        # جست‌وجوی نرمال‌شده؛ درسی که عنوانش می‌خواند پیش از درسی می‌آید که فقط متنش می‌خواند
        titled = textnorm.matching_ids(Lesson.objects.all(), ("title_fa",), q, 15)
        in_body = [i for i in textnorm.matching_ids(Lesson.objects.all(), ("title_fa", "body"), q, 15) if i not in titled]
        by_id = {l.pk: l for l in Lesson.objects.filter(pk__in=[*titled, *in_body])}
        for pk in [*titled, *in_body][:15]:
            out.append({"type": "lesson", "key": by_id[pk].key, "title": by_id[pk].title_fa})
        for g in textnorm.filter_queryset(GlossaryTerm.objects.all(), ("term_fa", "term_en", "abbreviation", "definition_fa"), q)[:15]:
            out.append({"type": "glossary", "key": g.key, "title": f"{g.term_fa} / {g.term_en}" if g.term_en else g.term_fa})
        for h in textnorm.filter_queryset(HelpTopic.objects.all(), ("title_fa", "what_fa"), q)[:10]:
            out.append({"type": "help", "key": h.key, "title": h.title_fa})
        return Response({"results": out})
