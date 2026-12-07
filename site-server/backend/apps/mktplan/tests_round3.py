"""دورِ سومِ «آمادگیِ بازار» (۱۲/۰۷) در برنامهٔ بازاریابی: ایمیلِ بی‌جملهٔ تکراری، استوریِ بی‌«…»، ریلزِ پرتر، عنوانِ گوینده با ریلزِ همراه، ایدهٔ جای‌گیردارِ بیرون از کارِ آماده،
و دورِ تازهٔ دوهفته‌ای به‌جای تاریخ‌زدنِ دوبارهٔ برنامهٔ قدیمی. هیچ دادهٔ واقعی‌ای این‌جا نیست؛ هیچ شبکه‌ای صدا زده نمی‌شود."""
import re

from django.test import SimpleTestCase, TestCase

from . import drafts, facts as facts_mod, planner, producers, slots as slots_mod
from .models import PlanItem
from .tests_marketfix import make_latin_store


class SentenceCutTests(SimpleTestCase):
    """جمله‌های پاسخ هرگز با «…» نیمه‌کاره نمی‌مانند."""

    LONG = "فقط با شمارهٔ موبایل: یک کدِ پیامکی می‌آید و با همان وارد پنل می‌شوید و همهٔ ابزارها را می‌بینید، بدونِ هیچ هزینهٔ پنهانی و بدونِ نیاز به کارت."

    def test_short_never_ends_with_ellipsis(self):
        """_short جملهٔ کاملِ بلند را نگه می‌دارد یا روی بندِ کامل می‌برد؛ هرگز «…» نمی‌گذارد."""
        for n in (60, 90, 150):
            out = slots_mod._short(self.LONG * 2, n)
            self.assertNotIn("…", out)
            self.assertTrue(out.endswith("."), out)
        self.assertEqual(slots_mod._short("کوتاه است. جملهٔ دوم.", 150), "کوتاه است.")

    def test_story_beat_keeps_question_when_answer_too_long(self):
        """بندِ استوری: پرسش + پاسخِ کوتاه اگر جا شود؛ وگرنه فقط پرسش؛ هرگز «…»."""
        q = "برای خرید باید ثبت‌نام کنم؟"
        out = drafts._story_beat(f"{q} — پاسخ: {self.LONG}")
        self.assertNotIn("…", out)
        self.assertTrue(out.startswith(q))
        self.assertEqual(drafts._story_beat("پرسش کوتاه؟ — پاسخ: بله."), "پرسش کوتاه؟ — پاسخ: بله.")
        self.assertNotIn("…", drafts._story_beat(self.LONG * 3))


class ContentQualityTests(TestCase):
    """پیش‌نویس‌های ایمیل، استوری و ریلز با دادهٔ یک فروشگاهِ ساختگی."""

    def setUp(self):
        """فروشگاهِ ساختگیِ چندخطی (نامِ فارسیِ برند) و واقعیت‌هایش."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.f = facts_mod.store_facts(self.store)

    def test_intro_email_does_not_repeat_the_first_sentence(self):
        """جملهٔ معرفی فقط یک بار در ایمیلِ «معرفی» می‌آید (پیش‌تر هم در مقدمه هم در بندِ «X چیست؟»)."""
        text = drafts.email_draft(self.f, "intro", 0)
        one = drafts._one_liner(self.f).rstrip(".")
        self.assertTrue(one)
        body = text.split("سلام،", 1)[1]                                   # موضوعِ ایمیل از همان جمله می‌آید؛ تکرار یعنی داخلِ متن
        self.assertEqual(body.count(one), 1, text)

    def test_stories_have_no_clipped_ellipsis(self):
        """هیچ استوریِ هیچ زاویه‌ای «…» ندارد."""
        for pillar in ("intro", "how", "objection", "faq", "offer", "process", "series"):
            for variant in (0, 1):
                self.assertNotIn("…", drafts.content_draft("story", pillar, self.f, variant), pillar)

    def test_offer_and_process_reels_are_not_thin(self):
        """ریلزِ «دعوت به شروع» و «مسیرِ سفارش» دست‌کم دو بندِ گفتنی دارد."""
        for pillar in ("offer", "process"):
            beats = drafts._spoken_beats(pillar, self.f, 0)
            self.assertGreaterEqual(len(beats), 2, (pillar, beats))
            script = drafts.reel_script(self.f, pillar, 0)
            self.assertGreaterEqual(len(re.findall(r"[.؟]", script)), 3, script)


class VoiceoverTitleTests(TestCase):
    """عنوانِ کارِ گوینده و صدای منتظر با ریلزِ همراه می‌خوانَد، نه با عنوانِ «زاویه»."""

    def test_voiceover_title_follows_companion_reel(self):
        """ریلزِ همراه «۳ نکته» شد ⇒ کارِ گوینده‌ٔ «دعوت به شروع» همان موضوع را می‌گیرد؛ کارِ تصمیم‌گرفته دست نمی‌خورد."""
        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        reel = plan.items.get(key="d11.reel.3")
        voice = plan.items.get(key="d11.voiceover.reel3")
        self.assertIn("دعوت به شروع", voice.title)
        reel.title = "ریلز: ۳ نکته برای برنامهٔ دقیق‌تر"
        reel.save()
        ctx = producers.Ctx(plan=plan, store=store, user=owner, f=facts_mod.store_facts(store))
        producers._follow_companion_title(ctx, voice)
        self.assertTrue(voice.title.endswith("۳ نکته برای برنامهٔ دقیق‌تر"), voice.title)
        self.assertTrue(voice.title.startswith("صدای گوینده"))
        voice.title, voice.decision = "قدیمی — x", "approved"
        producers._follow_companion_title(ctx, voice)
        self.assertEqual(voice.title, "قدیمی — x")


class IdeasItemTests(TestCase):
    """کارِ «بانکِ ایده» ایده‌ای را که جای‌گیرِ فقط-مالک دارد در فهرستِ آماده نمی‌آورد."""

    def test_slot_idea_is_not_listed_in_the_ready_item(self):
        """ایدهٔ «[پیشنهادِ واقعیِ شما]» در بانکِ ایده می‌ماند ولی در draft و refsِ کارِ برنامه نیست."""
        from unittest import mock

        from apps.ideabank import bank

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        item = plan.items.get(key="d01.ideas.bank")
        good = bank.create_idea(store, {"title": "ایدهٔ کاملِ آماده", "logline": "یک ایدهٔ کامل بی‌جای‌گیر.", "hook": "این را ببین.", "category": "tips", "format": "photo"})
        bad = bank.create_idea(store, {"title": "پیشنهادِ این هفته", "logline": "پیشنهاد را بنویسید.", "hook": "این هفته: [پیشنهادِ واقعیِ شما].", "category": "offer", "format": "photo"})
        fake = {"ideas": [good, bad], "via": "formula", "message": ""}
        ctx = producers.Ctx(plan=plan, store=store, user=owner, f=facts_mod.store_facts(store))
        with mock.patch("apps.ideabank.generator.generate_and_save", return_value=fake):
            producers.p_ideas(ctx, item)
        self.assertIn("ایدهٔ کاملِ آماده", item.draft)
        self.assertNotIn("پیشنهادِ این هفته", item.draft)
        labels = [r["label"] for r in (item.refs or []) if r.get("type") == "idea"]
        self.assertIn("ایدهٔ کاملِ آماده", labels)
        self.assertNotIn("پیشنهادِ این هفته", labels)


class RepairSlotIdeasTests(TestCase):
    """گامِ drafts ایدهٔ جای‌گیردار را از کارِ «بانکِ ایده»ِ بی‌تصمیمِ قدیمی برمی‌دارد."""

    def test_repair_drops_slot_ideas_from_an_alive_item(self):
        """کارِ آمادهٔ قدیمی (با ایدهٔ دارای «[…]») ⇒ فقط ایدهٔ بی‌جای‌گیر می‌ماند؛ کارِ تصمیم‌گرفته و اجرای دوباره دست‌نخورده."""
        from apps.ideabank import bank
        from . import refs, repair

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        item = plan.items.get(key="d14.ideas.next")
        good = bank.create_idea(store, {"title": "ایدهٔ کامل", "logline": "کامل.", "hook": "ببین.", "category": "tips", "format": "photo"})
        bad = bank.create_idea(store, {"title": "پیشنهادِ هفته", "logline": "بنویس.", "hook": "این هفته [پیشنهادِ واقعیِ شما]", "category": "offer", "format": "photo"})
        for entry in (good, bad):
            from apps.ideabank.models import StoreIdea

            row = StoreIdea.objects.get(store=store, key=entry["key"])
            refs.add(item, refs.make("idea", row.pk, entry["title"], "/x"))
        item.draft = "• ایدهٔ کامل\n• پیشنهادِ هفته"
        item.save()
        self.assertEqual(repair._drop_slot_ideas(plan, lambda m: None), 1)
        item.refresh_from_db()
        self.assertEqual(item.draft, "• ایدهٔ کامل")
        self.assertEqual(len([r for r in item.refs if r["type"] == "idea"]), 1)
        self.assertEqual(repair._drop_slot_ideas(plan, lambda m: None), 0)
        item.decision = "approved"
        item.save()
        self.assertEqual(repair._drop_slot_ideas(plan, lambda m: None), 0)


class NextCycleTests(TestCase):
    """«دورِ بعد» برنامهٔ دوهفته‌ایِ تازه است؛ برنامهٔ قدیمی (و کارهای پذیرفته‌شده‌اش) دوباره تاریخ نمی‌خورد."""

    def _old_plan(self, start=None):
        """برنامهٔ ساخته‌شده (از ``start`` یا پیش‌فرض) با یک ریلزِ پذیرفته‌شده و یک کارِ منتشرشده ⇒ (owner, store, plan)."""
        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner, start=start)
        reel = plan.items.get(key="d03.reel.1")
        reel.meta = {**(reel.meta or {}), "adopted": True}
        reel.draft, reel.decision = "متنِ پذیرفته‌شدهٔ دورِ قبل", "done"
        reel.save()
        return owner, store, plan

    def test_next_cycle_archives_and_builds_a_fresh_plan(self):
        """برنامهٔ قدیمی با کلیدِ starter-1 بایگانی و بی‌خودکار می‌شود؛ تاریخ و متنِ کارهایش همان می‌ماند؛ برنامهٔ تازه ۴۶ کارِ بی‌تصمیم دارد و پذیرفته‌شده‌ها مرجع‌اند."""
        owner, store, old = self._old_plan()
        dates = {i.key: (i.meta or {}).get("date") for i in old.items.all()}
        n_items = old.items.count()
        new, info = planner.start_next_cycle(store, owner)
        old.refresh_from_db()
        self.assertEqual((old.key, old.autorun), ("starter-1", False))
        self.assertEqual({i.key: (i.meta or {}).get("date") for i in old.items.all()}, dates)
        self.assertEqual(old.items.get(key="d03.reel.1").draft, "متنِ پذیرفته‌شدهٔ دورِ قبل")
        self.assertEqual((new.key, new.items.count(), info["cycle"]), ("starter", n_items, 2))
        self.assertNotEqual(new.pk, old.pk)
        self.assertFalse(new.items.exclude(decision="").exists())
        self.assertNotIn("متنِ پذیرفته‌شدهٔ دورِ قبل", " ".join(i.draft for i in new.items.all()))
        ref = new.items.get(key="d03.reel.1")
        self.assertEqual(ref.meta["previous_refs"][0]["key"], "d03.reel.1")
        self.assertIn("مرجعِ دورِ قبل", ref.brief)
        self.assertEqual(new.summary["previous_cycle"]["plan_id"], old.pk)
        self.assertGreater(new.start_date, old.start_date)

    def test_redated_old_plan_returns_to_its_original_dates_before_archive(self):
        """برنامهٔ تمام‌شده‌ای که به‌اشتباه تاریخ خورده بود (مثلِ چغر) پیش از بایگانی به تاریخِ اصلی برمی‌گردد؛ دورِ تازه از فردا شروع می‌شود."""
        import datetime as dt

        from . import clock, shift

        orig = clock.today_tehran() - dt.timedelta(days=20)               # دورِ اصلی ۲۰ روز پیش شروع شده و تمام است
        owner, store, old = self._old_plan(start=orig)
        shift.shift_plan(old, clock.today_tehran(), allow_past=True)      # و به‌اشتباه به امروز برده شده
        item = old.items.exclude(decision="done").order_by("day").first()
        self.assertGreaterEqual(item.scheduled_for.date(), clock.today_tehran())
        new, info = planner.start_next_cycle(store, owner)
        old.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(old.start_date, orig)
        self.assertEqual(info["restored_old_start"], orig.isoformat())
        self.assertLess(item.scheduled_for.date(), clock.today_tehran())
        self.assertEqual(new.start_date, clock.today_tehran() + dt.timedelta(days=1))
        from .management.commands.mktplan_verify import verify_store

        self.assertTrue(verify_store(store)["dates"]["ok"])                # دورِ بایگانی‌شده (موعدِ گذشته) عیب حساب نمی‌شود

    def test_second_next_cycle_keeps_both_archives(self):
        """دورِ سوم هم بایگانیِ دورِ اول و دوم را نگه می‌دارد (starter-1، starter-2)؛ بدونِ برنامه ⇒ همان ensure_plan."""
        owner, store, _old = self._old_plan()
        planner.start_next_cycle(store, owner)
        planner.start_next_cycle(store, owner)
        from .models import MarketingPlan

        self.assertEqual(sorted(MarketingPlan.objects.filter(store=store).values_list("key", flat=True)), ["starter", "starter-1", "starter-2"])
        owner2, store2 = make_latin_store(brand_fa="اباوان")
        plan, info = planner.start_next_cycle(store2, owner2)
        self.assertEqual((plan.key, info["cycle"], info["previous_plan"]), ("starter", 1, None))

    def test_shift_command_next_makes_a_new_cycle(self):
        """mktplan_shift --next دیگر برنامهٔ قدیمی را تاریخ نمی‌زند: برنامهٔ تازه می‌سازد؛ --dry-run چیزی نمی‌نویسد."""
        import json
        from io import StringIO

        from django.core.management import call_command

        from .models import MarketingPlan

        owner, store, old = self._old_plan()
        out = StringIO()
        call_command("mktplan_shift", "--store", str(store.pk), "--next", "--dry-run", stdout=out)
        self.assertTrue(json.loads(out.getvalue())["new_cycle"])
        self.assertEqual(MarketingPlan.objects.filter(store=store).count(), 1)
        out = StringIO()
        call_command("mktplan_shift", "--store", str(store.pk), "--next", stdout=out)
        got = json.loads(out.getvalue())
        self.assertTrue(got["new_cycle"])
        old.refresh_from_db()
        self.assertEqual(old.key, "starter-1")
        self.assertEqual(MarketingPlan.objects.get(store=store, key="starter").pk, got["plan_id"])

    def test_api_next_cycle_action(self):
        """POST marketing-plan {action: next_cycle} همان کار را می‌کند و برنامهٔ تازه را برمی‌گرداند."""
        from rest_framework.test import APIClient

        owner, store, old = self._old_plan()
        c = APIClient()
        c.force_authenticate(owner)
        r = c.post(f"/api/v1/stores/{store.pk}/marketing-plan/", {"action": "next_cycle"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["info"]["cycle"], 2)
        old.refresh_from_db()
        self.assertEqual(old.key, "starter-1")
