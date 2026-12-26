"""دورِ «بازبینیِ بازارِ ۴» (۱۲/۱۳) در برنامهٔ بازاریابی: متنِ خطای فارسی روی یادداشتِ پیوندها، کارتِ «شخصیتِ برند» با کارِ ناموفق «آماده» نیست،
برچسبِ پیوند با نامِ امروزِ برند و ژستِ فارسی، رقمِ فارسی در نامِ دور، شمارنده‌های کامل، عقب‌نشینیِ کهنه، تقویمِ زنده (بی‌کارِ منتظرِ گذشته، بی‌هم‌پوشانی)،
دورِ تازه بی‌تکرارِ متنِ دورِ قبل، کاروسلِ «قبل و بعد»ِ واقعی، «برای چه کسی؟» کامل، بانکِ ایدهٔ پر از ایده‌های استفاده‌نشده، و گام‌های تازهٔ ``mktplan_repair``.
هیچ دادهٔ واقعی‌ای این‌جا نیست؛ هیچ شبکه‌ای صدا زده نمی‌شود."""
import datetime as dt
from unittest import mock

from django.test import SimpleTestCase, TestCase

from . import clock, drafts, errors, facts as facts_mod, pace, planner, producers, refs, repair, runner
from .models import MarketingPlan, PlanItem
from .tests_marketfix import make_latin_store

S = PlanItem.Status


def _ctx(plan, store, owner):
    """زمینهٔ ساختِ کارِ برنامه برای آزمون (``Ctx`` شمارهٔ دور را خودش در واقعیت‌ها می‌گذارد)."""
    return producers.Ctx(plan=plan, store=store, user=owner, f=facts_mod.store_facts(store))


class ErrorTextTests(SimpleTestCase):
    """هر خطای نمایشی فارسی است؛ متنِ خامِ انگلیسی فقط در لاگ."""

    def test_known_technical_errors_get_specific_persian_sentences(self):
        """«ComfyUI is not reachable … WinError 10061» ⇒ «سرورِ پردازش … در دسترس نبود»؛ ناشناخته ⇒ جملهٔ ثابت؛ فارسی ⇒ همان."""
        raw = "RuntimeError: ComfyUI is not reachable at http://127.0.0.1:8188: <urlopen error [WinError 10061] No connection could be made>"
        out = errors.public_text(raw)
        self.assertIn("سرورِ پردازش", out)
        self.assertNotIn("RuntimeError", out)
        self.assertNotIn("ComfyUI", out)
        self.assertEqual(errors.public_text("RuntimeError: boom"), errors.TECH_ERROR_FA)
        self.assertEqual(errors.public_text("ValueError: پیامِ فارسی"), "پیامِ فارسی")
        self.assertTrue(errors.is_technical(raw))
        self.assertFalse(errors.is_technical("منتظرِ سرورِ پردازش"))
        self.assertEqual(refs.public_note("منتظرِ سرورِ پردازش"), "منتظرِ سرورِ پردازش")
        self.assertIn("سرورِ پردازش", refs.public_note(raw))


class LiveStateTests(TestCase):
    """وضعِ زندهٔ کارت از پیوندها: یادداشتِ فارسی، «ناموفق» وقتی بخشِ ناموفق جایگزینِ آماده ندارد، برچسبِ امروز."""

    def setUp(self):
        """برنامهٔ ساخته‌شدهٔ فروشگاهِ ساختگیِ لاتین‌نام (نامِ فارسی: اباوان) و کارِ «شخصیتِ برند»ِ روزِ ۱."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.plan, _ = planner.ensure_plan(self.store, self.owner)
        self.item = self.plan.items.get(key="d01.character.cover")

    def test_failed_part_without_ready_replacement_is_failed_with_persian_note(self):
        """شخصیت آماده + کارِ تصویرِ ناموفق ⇒ «ناموفق» با یادداشتِ فارسی (نه «آماده برای تأیید» و نه «RuntimeError»)؛ کارِ ناموفقِ جایگزین‌شده ⇒ «آماده»."""
        raw = "RuntimeError: ComfyUI is not reachable at http://127.0.0.1:8188"
        self.item.refs = [refs.make("character", 1, "شخصیت"), refs.make("character_job", 2, "تصویر (stand)")]
        states = {"character": (refs.READY, "شخصیتِ برند"), "character_job": (refs.FAILED, raw)}
        with mock.patch.object(refs, "state_of", side_effect=lambda r: states[r["type"]]), mock.patch.object(refs, "live_label", side_effect=lambda r, *a: r.get("label", "")):
            st, msg = runner.derive(self.item)
        self.assertEqual(st, S.FAILED)
        self.assertNotIn("RuntimeError", msg)
        self.assertIn("سرورِ پردازش", msg)
        self.assertTrue(all("RuntimeError" not in (r.get("note") or "") for r in self.item.refs))
        # همان نوع یک پیوندِ آماده هم دارد (مثلاً اسکنِ دوم پس از اسکنِ ناموفق) ⇒ آماده
        self.item.refs = [refs.make("scan", 1, "اسکن ۱"), refs.make("scan", 2, "اسکن ۲")]
        states2 = {1: (refs.FAILED, "ناموفق"), 2: (refs.READY, "آماده")}
        with mock.patch.object(refs, "state_of", side_effect=lambda r: states2[r["id"]]), mock.patch.object(refs, "live_label", side_effect=lambda r, *a: r.get("label", "")):
            st, _msg = runner.derive(self.item)
        self.assertEqual(st, S.READY)

    def test_old_stored_english_note_is_persian_in_the_api(self):
        """یادداشتِ ذخیره‌شدهٔ قدیمی با متنِ انگلیسی در پاسخِ API فارسی است."""
        self.item.refs = [{"type": "character_job", "id": 9, "label": "x", "url": "", "state": "failed", "note": "RuntimeError: ComfyUI is not reachable"}]
        pub = runner.item_public(self.item)
        self.assertNotIn("RuntimeError", pub["refs"][0]["note"])
        self.assertIn("سرورِ پردازش", pub["refs"][0]["note"])

    def test_live_label_uses_current_title_persian_brand_and_pose(self):
        """برچسبِ کارِ کمپین از عنوانِ امروز با نامِ فارسیِ برند؛ کارِ تصویرِ شخصیت با نامِ فارسیِ ژست."""
        from apps.campaigns.models import Campaign
        from apps.campaigns.tasks_board import CampaignTask
        from apps.products.models import Product

        camp = Campaign.objects.create(store=self.store, product=Product.objects.filter(store=self.store).first(), name="نمونه")
        task = CampaignTask.objects.create(campaign=camp, store=self.store, kind=CampaignTask.Kind.CONTENT, title="کاروسل: معرفی: ABAone چیست؟", detail="x", order=0)
        lab = refs.live_label(refs.make("campaign_task", task.pk, "کهنه"), "ABAone", "اباوان")
        self.assertEqual(lab, "کاروسل: معرفی: اباوان چیست؟")
        self.assertEqual(producers.char_job_label("stand"), "تصویرِ هوش مصنوعیِ شخصیت (ایستاده)")
        self.assertEqual(producers.char_job_label("weird"), "تصویرِ هوش مصنوعیِ شخصیت")
        self.assertEqual(refs.live_label({"type": "note", "id": 1, "label": "طرحِ ABAone — abaone.test"}, "ABAone", "اباوان"), "طرحِ اباوان — abaone.test")

    def test_counts_cover_every_status(self):
        """جمعِ «آماده/پیش‌نویس + منتظر + در حالِ ساخت + برنامه‌ریزی + نیازمندِ شما + ناموفق» همان کل است."""
        items = list(self.plan.items.all())
        for it, st in zip(items, [S.RUNNING, S.RUNNING, S.PLANNED, S.FAILED, S.NEEDS_YOU, S.WAITING_NODE]):
            it.status = st
            it.save(update_fields=["status"])
        c = runner.counts(self.plan)
        self.assertEqual(c["running"], 2)
        self.assertEqual(c["planned"] + c["running"] + c["ready"] + c["waiting_node"] + c["needs_you"] + c["failed"], c["total"])

    def test_stale_node_backoff_is_explained_not_contradicted(self):
        """عقب‌نشینی با دلیلِ «سرورِ پردازش خاموش است» وقتی سرور روشن است ⇒ دلیلِ تازه (stale) و تیک عقب‌نشینی را برمی‌دارد."""
        runner._set_backoff(self.plan, {"fails": 2, "until": (runner._now() + dt.timedelta(hours=2)).isoformat(), "why": "سرورِ پردازش خاموش است"})
        pub = runner.backoff_public(self.plan, {"online": True})
        self.assertTrue(pub["stale"])
        self.assertNotIn("خاموش است", pub["why"])
        self.assertFalse(runner.backoff_public(self.plan, {"online": False})["stale"])
        self.assertTrue(runner._stale_node_backoff(runner.plan_backoff(self.plan)))
        self.assertFalse(runner._stale_node_backoff({"why": "پاسخِ نامعتبر"}))
        self.assertFalse(runner._stale_node_backoff({"why": "متیس: اعتبار تمام شده"}))
        runner._set_backoff(self.plan, {"fails": 2, "until": (runner._now() - dt.timedelta(minutes=1)).isoformat(), "why": "سرورِ پردازش خاموش است"})
        self.assertEqual(runner.backoff_public(self.plan, {"online": True}), {})          # موعدِ گذشته ⇒ فعال نیست


class CalendarTests(TestCase):
    """تقویمِ زنده: کارِ منتظرِ تاریخ‌گذشته نمی‌ماند؛ برنامه‌های یک فروشگاه پشتِ سرِ هم‌اند؛ verify همین را می‌سنجد."""

    def test_catch_up_and_no_overlap(self):
        """دو برنامهٔ هم‌روزِ شش روز پیش ⇒ «دو هفته» از امروز، «خط‌های محصول» بعد از آن؛ کارِ «منتشر شد» سرِ جایش؛ اجرای دوباره بی‌اثر."""
        from .management.commands.mktplan_verify import verify_store

        owner, store = make_latin_store(brand_fa="اباوان")
        today = clock.today_tehran()
        start = today - dt.timedelta(days=6)
        starter, _ = planner.ensure_plan(store, owner, start=start)
        lines, _ = planner.ensure_plan(store, owner, start=start, key="lines")
        done = starter.items.get(key="d01.profile.bio")
        done.decision = "done"
        done.save()
        before = verify_store(store)
        self.assertFalse(before["dates"]["ok"])
        self.assertFalse(before["overlap"]["ok"])
        rep = pace.settle_store(store.pk, today)
        self.assertIn(starter.pk, rep["caught_up"])
        self.assertIn(lines.pk, rep["aligned"])
        starter.refresh_from_db()
        lines.refresh_from_db()
        self.assertEqual(starter.start_date, today)
        self.assertEqual(lines.start_date, pace.end_of(starter) + dt.timedelta(days=1))
        done.refresh_from_db()
        self.assertEqual(done.meta["date"], start.isoformat())                   # منتشرشده تاریخچه است
        self.assertEqual(pace.stale_pending(starter, today), [])
        after = verify_store(store)
        self.assertTrue(after["dates"]["ok"], after["dates"])
        self.assertTrue(after["overlap"]["ok"], after["overlap"])
        self.assertEqual(pace.settle_store(store.pk, today), {"caught_up": [], "aligned": []})

    def test_stale_item_dates_behind_an_already_moved_plan_are_redated(self):
        """شروعِ برنامه امروز است ولی یک کار (مثلاً با ذخیرهٔ هم‌زمانِ یک اجرا) هنوز تاریخِ دیروز را دارد ⇒ همان کار به روزِ خودش در تقویم برمی‌گردد."""
        owner, store = make_latin_store(brand_fa="اباوان")
        today = clock.today_tehran()
        plan, _ = planner.ensure_plan(store, owner, start=today)
        it = plan.items.get(key="d02.carousel.1")
        it.meta = {**(it.meta or {}), "date": (today - dt.timedelta(days=1)).isoformat()}
        it.scheduled_for = it.scheduled_for - dt.timedelta(days=3)
        it.save()
        self.assertEqual([x.pk for x in pace.stale_pending(plan, today)], [it.pk])
        rep = pace.catch_up(plan, today)
        self.assertEqual(rep["items"], 1)
        it.refresh_from_db()
        self.assertEqual(it.meta["date"], clock.day_date(plan.start_date, it.day).isoformat())
        self.assertEqual(pace.stale_pending(plan, today), [])

    def test_archived_cycle_is_left_alone_and_not_an_overlap(self):
        """دورِ بایگانی‌شده (موعدِ گذشته) نه جابه‌جا می‌شود نه هم‌پوشانی حساب می‌شود."""
        owner, store = make_latin_store(brand_fa="اباوان")
        old_start = clock.today_tehran() - dt.timedelta(days=20)
        planner.ensure_plan(store, owner, start=old_start)
        new, _info = planner.start_next_cycle(store, owner)
        old = MarketingPlan.objects.get(store=store, key="starter-1")
        self.assertEqual(pace.catch_up(old), None)
        self.assertEqual(pace.overlaps(store.pk), [])
        self.assertEqual(runner.plan_overlap(new), {})


class NextCycleTextTests(TestCase):
    """دورِ تازه: نام با رقمِ فارسی؛ هیچ پیش‌نویسی عیناً متنِ دورِ قبل نیست (ایمیل، پیامک، فهرست‌ها، یادداشت‌ها)."""

    def test_cycle_two_never_repeats_cycle_one(self):
        """دورِ ۱ ساخته و اجرا ⇒ دورِ ۲ ساخته و اجرا: نامِ «دورِ ۲»، و هیچ متنِ بی‌تصمیمی (پس از حذفِ لینک و رقم) همان متنِ دورِ ۱ نیست."""
        from .management.commands.mktplan_verify import verify_store

        owner, store = make_latin_store(brand_fa="اباوان")
        plan1, _ = planner.ensure_plan(store, owner, start=clock.today_tehran() - dt.timedelta(days=20))
        texty = {"post", "carousel", "story", "reel", "email", "sms", "dm", "review", "testimonial", "inbox", "finder", "leads_review"}
        with mock.patch.object(producers.plan_ai, "available", return_value=(False, "خاموش")):
            runner.run_plan(plan1, force=True, kinds_only=texty)
        plan2, info = planner.start_next_cycle(store, owner)
        self.assertEqual(info["cycle"], 2)
        self.assertIn("دورِ ۲", plan2.name)
        self.assertNotRegex(plan2.name, r"[0-9]")
        self.assertIn("دورِ ۱", MarketingPlan.objects.get(store=store, key="starter-1").name)
        with mock.patch.object(producers.plan_ai, "available", return_value=(False, "خاموش")):
            runner.run_plan(plan2, force=True, kinds_only=texty)
        prior = producers.prior_cycle_drafts(plan2)
        self.assertTrue(prior)
        repeats = [i.key for i in plan2.items.exclude(draft="") if drafts.norm_text(i.draft) in prior]
        self.assertEqual(repeats, [])
        self.assertTrue(verify_store(store)["cycle_repeats"]["ok"])

    def test_cycle_hooks_and_sms_change_with_the_cycle(self):
        """همان زاویه در دورِ ۲ قلابِ دیگری دارد؛ پیامکِ دورِ ۲ شعارِ دورِ ۱ را تکرار نمی‌کند؛ دورِ ۱ همان قبلی است."""
        _owner, store = make_latin_store(brand_fa="اباوان")
        f1 = facts_mod.store_facts(store)
        f2 = {**f1, "cycle": 2}
        for kind, pillar in (("carousel", "intro"), ("reel", "offer"), ("story", "intro"), ("post", "how")):
            self.assertNotEqual(drafts.norm_text(drafts.content_draft(kind, pillar, f1, 0)), drafts.norm_text(drafts.content_draft(kind, pillar, f2, 2)), (kind, pillar))
        self.assertNotEqual(drafts.norm_text(drafts.email_draft(f1, "intro", 0)), drafts.norm_text(drafts.email_draft(f2, "intro", 2)))
        self.assertNotEqual(drafts.norm_text(drafts.sms_text(f1)), drafts.norm_text(drafts.sms_text(f2)))
        self.assertEqual(drafts.content_draft("carousel", "intro", f1, 0), drafts.content_draft("carousel", "intro", {**f1, "cycle": 1}, 0))

    def test_freshen_adds_a_real_cycle_line(self):
        """متنِ قالبیِ تکراری ⇒ خطِ «دورِ ۲: …» یا قلابِ کارِ همراه؛ رقمِ دور فارسی است."""
        f = {"cycle": 2, "faq": [{"q": "چطور شروع کنم؟", "a": "از سایت."}]}
        self.assertTrue(drafts.freshen("review", "متن", f).startswith("دورِ ۲:"))
        self.assertTrue(drafts.freshen("motion", "متن", f, companion="قلابِ ریلز").startswith("برای «قلابِ ریلز» (دورِ ۲)"))
        self.assertIn("زاویهٔ این دور", drafts.freshen("post", "متن", f))


class ContentQualityTests(TestCase):
    """کاروسلِ «قبل و بعد» با دادهٔ واقعی؛ «برای چه کسی؟» کامل و بی‌مخاطبِ فروشنده."""

    def test_before_after_uses_store_facts(self):
        """اعتراضِ «وضعِ موجود» ⇒ قبل/بعد از همان اعتراض؛ فروشگاهِ جدول‌دار ⇒ «کدام سایز؟ کدام کد؟»؛ بی‌داده ⇒ جای‌گیرِ مالک (نه «همان کار با …»ِ تنها)."""
        f = {"objections": [{"q": "خودم هم برنامه می‌نویسم.", "a": "درست؛ این فقط پیش‌نویس را سریع می‌دهد و بازبینی با توست."}], "steps": [], "subjects": []}
        pair = drafts.before_after(f, "محصول", 0)
        self.assertEqual(pair[0], "قبل: «خودم هم برنامه می‌نویسم.»")
        self.assertTrue(pair[1].startswith("بعد: درست؛"))
        g = {"objections": [], "steps": [], "subjects": [{"name": "آبپاش", "variants": 6, "notes": ["سایز (in): ۱ ۱/۲"]}]}
        pair = drafts.before_after(g, "آبپاش", 0)
        self.assertIn("کدام سایز؟", pair[0])
        self.assertIn("آبپاش: سایز: ۱ ۱/۲", pair[1])
        self.assertEqual(drafts.before_after({"objections": [], "steps": [], "subjects": []}), [])
        _owner, store = make_latin_store(brand_fa="اباوان")
        text = drafts.content_draft("carousel", "process", facts_mod.store_facts(store), 0)
        self.assertIn("قبل:", text)
        self.assertIn("بعد:", text)
        self.assertNotRegex(text, r"اسلاید ۳\) همان کار با")

    def test_who_line_is_the_full_customer_audience(self):
        """«برای چه کسی؟» بندِ کاملِ مخاطب است (نه یک واژه) و بخشِ «فروشنده/همکار» را نمی‌آورد."""
        f = {"audience_short": "کشاورزان", "audience": "کشاورزان، باغداران و گلخانه‌دارها (آبیاریِ مزرعه، باغ و گلخانه) و فروشنده‌های لوازمِ آبیاری که قیمتِ همکار می‌خواهند"}
        self.assertEqual(drafts.who_line(f), "کشاورزان، باغداران و گلخانه‌دارها (آبیاریِ مزرعه، باغ و گلخانه)")
        self.assertEqual(drafts.who_line({"audience_short": "مربی‌ها", "audience": ""}), "مربی‌ها")


class IdeasTopUpTests(TestCase):
    """کارِ «بانکِ ایده» با یک ایدهٔ تنها نمی‌ماند: ایده‌های استفاده‌نشدهٔ بانک (بی‌پنهان، بی‌جای‌گیر، وصل‌نشده) می‌آیند."""

    def test_thin_ideas_item_is_topped_up_from_the_bank(self):
        """یک ایدهٔ وصل + چند ایدهٔ بانک (یکی پنهان، یکی جای‌گیردار) ⇒ کار ≥ ۴ ایده، بی پنهان و بی جای‌گیردار؛ گامِ «ideas» همین را برای کارِ کم‌ایده می‌کند."""
        from apps.ideabank import bank
        from apps.ideabank.models import IdeaMark

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        item = plan.items.get(key="d01.ideas.bank")
        first = bank.create_idea(store, {"title": "ایدهٔ وصل‌شده", "logline": "کامل.", "hook": "ببین.", "category": "tips", "format": "photo"})
        made = [bank.create_idea(store, {"title": f"ایدهٔ بانک {i}", "logline": "کامل.", "hook": "ببین.", "category": "tips", "format": "photo"}) for i in range(5)]
        hidden = bank.create_idea(store, {"title": "ایدهٔ پنهان", "logline": "کامل.", "hook": "ببین.", "category": "tips", "format": "photo"})
        bank.create_idea(store, {"title": "ایدهٔ جای‌گیردار", "logline": "کامل.", "hook": "این هفته: [پیشنهادِ واقعیِ شما].", "category": "offer", "format": "photo"})
        IdeaMark.objects.create(store=store, key=hidden["key"], hidden=True)
        from apps.ideabank.models import StoreIdea

        row = StoreIdea.objects.get(store=store, key=first["key"])
        refs.add(item, refs.make("idea", row.pk, "ایدهٔ وصل‌شده", "/x"))
        item.draft, item.status = "• ایدهٔ وصل‌شده", S.READY
        item.save()
        rep = repair.repair_store(store, steps=("ideas",), log=lambda m: None)
        self.assertEqual(rep["ideas"].get("topped_up"), 1)
        item.refresh_from_db()
        labels = [r["label"] for r in refs.of_type(item, "idea")]
        self.assertGreaterEqual(len(labels), producers.MIN_IDEAS)
        self.assertNotIn("ایدهٔ پنهان", labels)
        self.assertNotIn("ایدهٔ جای‌گیردار", labels)
        self.assertIn("ایدهٔ بانک 0", item.draft)
        self.assertTrue(made)


class RepairStepsTests(TestCase):
    """گام‌های تازهٔ ``mktplan_repair``: fresh، labels، calendar — بی‌اثر در اجرای دوباره."""

    def test_new_steps_are_idempotent(self):
        """برنامهٔ دورِ ۲ با متنِ تکراریِ دورِ ۱، نامِ «دورِ 2» و تاریخِ گذشته ⇒ پس از گام‌ها: بی‌تکرار، «دورِ ۲»، تقویمِ امروز؛ اجرای دوباره هیچ تغییری نمی‌دهد."""
        owner, store = make_latin_store(brand_fa="اباوان")
        plan1, _ = planner.ensure_plan(store, owner, start=clock.today_tehran() - dt.timedelta(days=30))
        it1 = plan1.items.get(key="d07.review.week1")
        it1.draft = "فهرستِ بازبینیِ هفته: ۳ کار."
        it1.save()
        plan2, _ = planner.start_next_cycle(store, owner)
        plan2.name = "برنامهٔ بازاریابیِ اباوان — دورِ 2"
        plan2.save()
        it2 = plan2.items.get(key="d07.review.week1")
        it2.draft = "فهرستِ بازبینیِ هفته: ۵ کار."                                 # فقط رقمش فرق دارد ⇒ همان متن
        it2.save()
        planner_start = plan2.start_date
        from .shift import shift_plan

        shift_plan(plan2, clock.today_tehran() - dt.timedelta(days=3), allow_past=True)
        self.assertIn("fresh", repair.STEPS)
        rep = repair.repair_store(store, steps=("fresh", "labels", "calendar"), log=lambda m: None)
        self.assertGreaterEqual(rep["fresh"]["items"], 1)
        self.assertGreaterEqual(rep["labels"]["plans"], 1)
        self.assertEqual(rep["calendar"]["caught_up"], [plan2.pk])
        plan2.refresh_from_db()
        it2.refresh_from_db()
        self.assertEqual(plan2.name, "برنامهٔ بازاریابیِ اباوان — دورِ ۲")
        self.assertNotEqual(drafts.norm_text(it2.draft), drafts.norm_text(it1.draft))
        self.assertTrue(it2.draft.startswith("دورِ ۲:"))
        self.assertGreaterEqual(plan2.start_date, clock.today_tehran())
        self.assertTrue(planner_start)
        again = repair.repair_store(store, steps=("fresh", "labels", "calendar"), log=lambda m: None)
        self.assertEqual(again["fresh"]["items"], 0)
        self.assertEqual(again["labels"]["plans"], 0)
        self.assertEqual(again["calendar"], {"caught_up": [], "aligned": []})


class ShortMessageTests(SimpleTestCase):
    """پیامک و دایرکت: کوتاه، بی‌جملهٔ وارونه، با «لغو» (برنامهٔ چغر و اباوان، ۱۴۰۵/۱۰/۰۶)."""

    ABOUT = "پیش‌نویسِ برنامه در یک دقیقه تا وقتِ مربی صرفِ مربیگری شود، نه نوشتنِ برنامه."

    def test_a_reversed_promise_is_found(self):
        """آزمون: «زمانِ خود را در نوشتنِ برنامه صرف کنند» برعکسِ وعده است؛ خودِ وعده و «وقتِ کمتر» نه."""
        f = {"about": self.ABOUT}
        self.assertTrue(drafts.flipped("این ابزار طراحی شده تا زمان خود را در نوشتن برنامه صرف کنند.", f))
        self.assertEqual(drafts.flipped(self.ABOUT, f), "")
        self.assertEqual(drafts.flipped("وقتِ کمتری را در نوشتنِ برنامه بگذارید.", f), "")
        self.assertEqual(drafts.flipped("هر متنی دربارهٔ زمان", {}), "")

    def test_a_long_polished_sms_is_refused(self):
        """آزمون: جوابِ بلندتر از سقف یا بی «لغو» کنار می‌رود؛ جوابِ کوتاه پذیرفته می‌شود و لحنش یکی است."""
        from . import ai

        draft = "نمونه: هر قطره سرِ جای خودش. https://a.test\nبرای لغو، «لغو» را بفرستید."

        def got(text):
            return ai.polish_outcome(None, {"about": "", "brand": "نمونه"}, draft, "پیامک", ask=lambda s, p: {"draft": text}, key="sms")

        self.assertEqual(got("نمونه: " + "آبیاریِ دقیق برای باغ و مزرعه " * 12 + " لغو").kind, "unchanged")
        self.assertEqual(got("نمونه: آبیاریِ دقیقِ باغ و مزرعه. https://a.test").kind, "unchanged")
        self.assertEqual(got("نمونه: آبیاریِ دقیق، هر قطره سرِ جایش. https://a.test\nلغو: «لغو» را بفرستید.").kind, "ok")

    def test_lost_slide_numbers_are_refused(self):
        """آزمون: بازنویسی‌ای که برچسبِ اسلاید و ثانیه را بیندازد ساختار را خراب کرده است."""
        old = "نوع: ریلز\n۰ تا ۳ ثانیه (قلاب): الف\n۳ تا ۹ ثانیه: ب\n۹ تا ۱۵ ثانیه: پ\nمتنِ گویندگی (پیشنهادی): ت"
        self.assertTrue(drafts.lost_structure(old, "الف\nب\nپ"))
        self.assertFalse(drafts.lost_structure(old, old.replace("الف", "ث")))
        self.assertFalse(drafts.lost_structure("یک متنِ ساده", "متنِ دیگر"))

    def test_a_farmer_is_not_told_how_to_become_a_partner(self):
        """آزمون: «چطور کار می‌کند» برای مشتری مسیرِ خرید است و مسیرِ همکار قلابِ خودش را دارد؛ فروشگاهِ بی‌قدمِ همکار مثلِ پیش می‌ماند."""
        f = {"steps": [{"title": "فرمِ همکاری", "text": "نامِ فروشگاه را بنویسید."}], "inquiry": True, "site": "https://a.test", "phone": "0912", "whatsapp": "",
             "name_fa": "نمونه", "name": "نمونه", "brand": "نمونه"}
        hook, beats = drafts._how_lines(f, "آبپاش", 0, "")
        self.assertEqual(hook, "آبپاش را چطور سفارش بدهم؟")
        self.assertNotIn("همکار", " ".join(beats))
        self.assertIn("همکارِ", drafts._how_lines(f, "آبپاش", 1, "")[0])
        self.assertIsNone(drafts._how_lines({"steps": [{"title": "ثبت‌نام", "text": ""}]}, "آبپاش", 0, ""))
