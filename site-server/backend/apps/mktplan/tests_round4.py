"""دورِ چهارمِ «آمادگیِ بازار» (۱۲/۰۷) در برنامهٔ بازاریابی: بانکِ ایدهٔ پر ⇒ «نیازمندِ شما» (نه «ناموفق» با «ValueError»)، متنِ خطای فارسی بی‌نامِ کلاسِ پایتون،
کارِ صفِ صدای بی‌صاحب، جاروی پیش‌نویسِ صدا که کارِ برنامه را پاک نکند، ریلزِ بی‌حفره با بدنهٔ «چطور شروع کنم؟»، و دورِ دوم که کارهای راه‌اندازیِ پروفایل را دوباره نمی‌پذیرد.
هیچ دادهٔ واقعی‌ای این‌جا نیست؛ هیچ شبکه‌ای صدا زده نمی‌شود."""
import datetime as dt
import re
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from . import drafts, facts as facts_mod, planner, producers, refs, runner
from .models import PlanItem
from .tests_marketfix import make_latin_store

S = PlanItem.Status
_FA_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def _ctx(plan, store, owner):
    """زمینهٔ ساختِ کارِ برنامه برای آزمون."""
    return producers.Ctx(plan=plan, store=store, user=owner, f=facts_mod.store_facts(store))


class PublicErrorTests(SimpleTestCase):
    """نامِ کلاسِ خطای پایتون هرگز به مالک نشان داده نمی‌شود."""

    def test_python_class_prefix_is_dropped_from_persian_messages(self):
        """«ValueError: پیامِ فارسی» ⇒ فقط پیامِ فارسی."""
        self.assertEqual(producers.public_error("ValueError: برای این درخواست ایده‌ای نمانده"), "برای این درخواست ایده‌ای نمانده")
        self.assertEqual(producers.public_error("apps.x.MyError: متنِ فارسی"), "متنِ فارسی")

    def test_english_technical_errors_become_a_fixed_persian_sentence(self):
        """خطای انگلیسیِ فنی ⇒ جملهٔ فارسیِ ثابت؛ خالی ⇒ خالی؛ پیامِ فارسیِ بی‌پیشوند دست‌نخورده."""
        self.assertEqual(producers.public_error("RuntimeError: boom"), producers.TECH_ERROR_FA)
        self.assertEqual(producers.public_error("KeyError: 'x'"), producers.TECH_ERROR_FA)
        self.assertEqual(producers.public_error(""), "")
        self.assertEqual(producers.public_error("ساخته نشد"), "ساخته نشد")
        for text in (producers.public_error("ValueError: x"), producers.TECH_ERROR_FA):
            self.assertNotIn("Error", text)


class IdeaPoolFullTests(TestCase):
    """بانکِ ایده پر است ⇒ کارِ «ایده‌ها» «نیازمندِ شما» می‌شود، با پیامِ فارسی؛ نه «ناموفق»، نه traceback، نه «ValueError»."""

    def setUp(self):
        """برنامهٔ ساخته‌شدهٔ یک فروشگاهِ ساختگی و کارِ «بانکِ ایده»ِ روزِ ۱."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.plan, _ = planner.ensure_plan(self.store, self.owner)
        self.item = self.plan.items.get(key="d01.ideas.bank")
        self.ctx = _ctx(self.plan, self.store, self.owner)

    def _run_exhausted(self):
        """کارِ ایده‌ها را با مولدِ «بانکِ پر» اجرا می‌کند و تعدادِ فراخوانی‌ها را برمی‌گرداند."""
        from apps.ideabank import generator

        with mock.patch("apps.ideabank.generator.generate_and_save", side_effect=generator.IdeaPoolExhausted("برای این درخواست ایدهٔ تازه‌ای نمانده")) as gen:
            res = producers.run_one(self.ctx, self.item)
        return res, gen.call_count

    def test_exhausted_pool_is_needs_you_not_failed(self):
        """بانکِ پر ⇒ ok، بدونِ last_error، وضعیتِ NEEDS_YOU، پیامِ فارسی؛ ai_wait خاموش (پولیش دوباره نمی‌کوبد)؛ بی‌نامِ کلاس."""
        res, calls = self._run_exhausted()
        self.assertTrue(res["ok"], res)
        self.assertGreaterEqual(calls, 2)                                   # یک بار با موضوعِ فروشگاه، یک بار بی‌موضوع
        self.assertEqual(self.item.last_error, "")
        self.assertEqual(self.item.meta["needs_you"], producers.IDEAS_FULL_FA)
        self.assertFalse(self.item.ai_wait)
        self.assertTrue(self.item.meta.get("pool_sig"))
        self.item.save()
        runner.sync_item(self.item)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, S.NEEDS_YOU)
        pub = runner.item_public(self.item)
        for key in ("message", "needs_you", "error"):
            self.assertNotIn("ValueError", str(pub[key]), key)
        self.assertIn("بانکِ ایده", pub["needs_you"])
        self.assertEqual(pub["error"], "")

    def test_needs_you_ideas_item_is_not_retried_until_the_bank_changes(self):
        """تیکِ پس‌زمینه تا وقتی امضای بانک همان است دوباره نمی‌کوبد؛ ایده‌ای که پاک یا اضافه شود ⇒ دوباره امتحان."""
        from apps.ideabank import bank

        self._run_exhausted()
        self.item.save()
        runner.sync_item(self.item)
        self.item.refresh_from_db()
        self.assertFalse(runner._needs_rerun(self.item, False))
        bank.create_idea(self.store, {"title": "ایدهٔ تازهٔ مالک", "logline": "یک ایدهٔ کامل.", "hook": "ببین.", "category": "tips", "format": "photo"})
        self.assertTrue(runner._needs_rerun(self.item, False))

    def test_resume_after_the_bank_has_room_clears_the_signature(self):
        """با جا در بانک، همان کار ایده می‌سازد و «نیازمندِ شما» و امضا از meta پاک می‌شود."""
        self._run_exhausted()
        fake = {"ideas": [], "via": "formula", "message": "ایده‌ها از فرمول‌های آمادهٔ فارسی ساخته شد."}
        with mock.patch("apps.ideabank.generator.generate_and_save", return_value=fake):
            res = producers.run_one(self.ctx, self.item)
        self.assertTrue(res["ok"])
        self.assertNotIn("pool_sig", self.item.meta)
        self.assertNotIn("needs_you", self.item.meta)

    def test_other_errors_still_fail_but_the_owner_never_sees_the_class_name(self):
        """خطای واقعی هنوز «ناموفق» است و دوباره امتحان می‌شود؛ ولی پیامِ نمایشی فارسی است و جزئیاتِ فنی فقط در last_error/meta.error_tech می‌ماند."""
        with mock.patch("apps.ideabank.generator.generate_and_save", side_effect=RuntimeError("boom")):
            res = producers.run_one(self.ctx, self.item)
        self.assertFalse(res["ok"])
        self.assertIn("boom", self.item.last_error)
        self.assertIn("boom", self.item.meta["error_tech"])
        self.item.save()
        runner.sync_item(self.item)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, S.FAILED)
        pub = runner.item_public(self.item)
        self.assertNotIn("RuntimeError", pub["error"] + pub["message"])
        self.assertEqual(pub["error"], producers.TECH_ERROR_FA)

    def test_old_failed_message_with_class_prefix_is_cleaned_in_the_api(self):
        """کارِ ناموفقِ قدیمی که پیامش «ValueError: …» ذخیره شده بود در API بی‌پیشوند می‌آید."""
        self.item.last_error = self.item.message = "ValueError: برای این درخواست ایدهٔ تازه‌ای نمانده"
        self.item.status = S.FAILED
        self.item.save()
        pub = runner.item_public(self.item)
        self.assertEqual(pub["error"], "برای این درخواست ایدهٔ تازه‌ای نمانده")
        self.assertEqual(pub["message"], "برای این درخواست ایدهٔ تازه‌ای نمانده")

    def test_exhausted_error_is_still_a_value_error(self):
        """IdeaPoolExhausted زیرکلاسِ ValueError است تا کدِ قدیمی (نمای API) همان‌طور کار کند."""
        from apps.ideabank import generator

        self.assertTrue(issubclass(generator.IdeaPoolExhausted, ValueError))


class ReelBodyTests(TestCase):
    """ریلز: بازه‌های زمانی بی‌حفره، بدنه به قلاب جواب می‌دهد، قلاب دوبار گفته نمی‌شود."""

    def setUp(self):
        """فروشگاهِ ساختگیِ چندخطیِ استعلامی (مثلِ یک فروشگاهِ آبیاری) و واقعیت‌هایش."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.f = facts_mod.store_facts(self.store)

    @staticmethod
    def _spans(draft: str) -> list[tuple[int, int]]:
        """بازه‌های «a تا b ثانیه» ِ خطوطِ زمان‌بندیِ ریلز به‌ترتیبِ ظهور (فقط خطوطی که با رقم شروع می‌شوند)."""
        out = []
        for ln in draft.translate(_FA_TO_EN).splitlines():
            m = re.match(r"^\s*(\d+) تا (\d+) ثانیه", ln)
            if m:
                out.append((int(m.group(1)), int(m.group(2))))
        return out

    def test_timeline_has_no_gap_for_every_pillar(self):
        """هر زاویه: از ۰ شروع، هر بازه همان‌جا تمام می‌شود که بازهٔ بعد شروع می‌شود، و در ۲۵ ثانیه تمام."""
        for pillar in ("intro", "how", "objection", "faq", "offer", "behind", "process", "series"):
            spans = self._spans(drafts.content_draft("reel", pillar, self.f, 0))
            self.assertEqual(spans[0][0], 0, pillar)
            self.assertEqual(spans[-1][1], 25, (pillar, spans))
            for (a0, a1), (b0, _b1) in zip(spans, spans[1:]):
                self.assertEqual(a1, b0, (pillar, spans))

    def test_offer_reel_answers_how_to_start(self):
        """قلابِ «چطور شروع کنم؟» ⇒ بدنه همین را جواب می‌دهد (جملهٔ «شروعش ساده است…» با استعلام) و دست‌کم سه بندِ گفتنی دارد."""
        beats = drafts._spoken_beats("offer", self.f, 0)
        self.assertGreaterEqual(len(beats), 3, beats)
        self.assertTrue(any(b.startswith("شروعش ساده است") for b in beats), beats)
        script = drafts.reel_script(self.f, "offer", 0, hook=drafts.kind_hook("reel", "offer", "x", self.f))
        self.assertIn("استعلام", script)

    def test_intro_reel_does_not_ask_the_hook_twice(self):
        """قلابِ «… دقیقاً چه کاری می‌کند؟» پرسش است؛ بندِ اول جوابش است («X یعنی …») نه «X چیست؟» دوباره."""
        hook = drafts.kind_hook("reel", "intro", "x", self.f)
        script = drafts.reel_script(self.f, "intro", 0, hook=hook)
        self.assertNotIn("چیست؟", script)
        self.assertEqual(script.count(hook.rstrip("؟")), 1, script)
        self.assertIn("یعنی", script)

    def test_size_objection_reel_has_a_body_from_real_data(self):
        """ریلزِ «نگرانیِ سایز و کد»: جدولِ هر کالا + یک نمونهٔ واقعیِ سایزِ همان خط + استعلام (نه فقط یک جمله)؛ بی‌عددِ ساختگی."""
        for variant in range(4):
            beats = drafts._spoken_beats("objection", self.f, variant)
            self.assertGreaterEqual(len(beats), 3, (variant, beats))
            self.assertTrue(beats[1].startswith("مثلاً در "), beats)
            self.assertNotIn("(", beats[1])

    def test_reel_has_three_body_lines_when_facts_allow(self):
        """فروشگاهِ چندخطی: ریلزِ «معرفی» و «دعوت» دست‌کم سه خطِ زمان‌دار در بدنه دارد (نه فقط «چیست» و «برای کی»)."""
        for pillar in ("intro", "offer"):
            draft = drafts.content_draft("reel", pillar, self.f, 0)
            body = [s for s in self._spans(draft) if 3 <= s[0] < 20]
            self.assertGreaterEqual(len(body), 3, (pillar, draft))


class LaterCycleProfileTests(TestCase):
    """دورِ دوم: کارهای راه‌اندازیِ پروفایل که دورِ قبل پذیرفته شد دوباره پذیرفته و تاریخ‌زده نمی‌شود؛ کارِ «بازبینیِ پروفایل» می‌آید."""

    def test_profile_item_of_next_cycle_reviews_instead_of_readopting(self):
        """دورِ ۱ کارهای پروفایل را می‌پذیرد؛ دورِ ۲ هیچ‌کدام را وصل نمی‌کند، تاریخ‌شان را نمی‌زند و یک کارِ بازبینیِ تازه می‌سازد (دوباره اجرا ⇒ تکرار نه)."""
        from apps.campaigns.models import Campaign
        from apps.campaigns.tasks_board import CampaignTask
        from apps.products.models import Product

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        camp = Campaign.objects.create(store=store, product=Product.objects.filter(store=store).first(), name="نمونه — راه‌اندازی پروفایل و تعامل")
        due = timezone.now() - dt.timedelta(days=9)
        old = [CampaignTask.objects.create(campaign=camp, store=store, kind=CampaignTask.Kind.CONTENT, title=t, detail=f"پیش‌نویسِ {t}", due_at=due, order=i)
               for i, t in enumerate(("بایو — سه نسخه", "هایلایت‌ها"))]
        runner.run_plan(plan, keys={"d01.profile.bio"}, force=True)
        first = plan.items.get(key="d01.profile.bio")
        self.assertEqual({int(r["id"]) for r in refs.of_type(first, "campaign_task")}, {t.pk for t in old})
        new, _info = planner.start_next_cycle(store, owner)
        for t in old:
            t.refresh_from_db()
        due_after_cycle1 = [t.due_at for t in old]
        runner.run_plan(new, keys={"d01.profile.bio"}, force=True)
        runner.run_plan(new, keys={"d01.profile.bio"}, force=True)          # دوباره ⇒ بی‌اثر
        item = new.items.get(key="d01.profile.bio")
        linked = {int(r["id"]) for r in refs.of_type(item, "campaign_task")}
        self.assertFalse(linked & {t.pk for t in old})
        self.assertEqual(len(linked), 1)
        review = CampaignTask.objects.get(pk=next(iter(linked)))
        self.assertIn("بازبینی", review.title)
        self.assertIn("هایلایت‌ها", item.draft)                              # کارِ باز دورِ قبل فقط نام برده می‌شود
        self.assertEqual(item.title, "بازبینیِ پروفایل پیش از دورِ تازه")
        for t, was in zip(old, due_after_cycle1):
            t.refresh_from_db()
            self.assertEqual(t.due_at, was)                                  # تاریخِ کارِ قدیمی دست‌نخورده
        self.assertEqual(CampaignTask.objects.filter(store=store, title__startswith="بازبینیِ پروفایل").count(), 1)


class RepairCyclesTests(TestCase):
    """گامِ ``cycles``: کارِ پروفایلِ دورِ دومی که (مثلِ دادهٔ زنده) هنوز به کارهای دورِ قبل وصل است، از آن‌ها جدا و به «بازبینی» تبدیل می‌شود."""

    def test_repair_detaches_prior_cycle_tasks_from_the_new_profile_item(self):
        """وصلِ قدیمی ⇒ جدا؛ کارِ قدیمی و تاریخش دست‌نخورده؛ یک کارِ بازبینی؛ اجرای دوباره صفر."""
        from apps.campaigns.models import Campaign
        from apps.campaigns.tasks_board import CampaignTask
        from apps.products.models import Product

        from . import repair

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        camp = Campaign.objects.create(store=store, product=Product.objects.filter(store=store).first(), name="نمونه — راه‌اندازی پروفایل و تعامل")
        due = timezone.now() - dt.timedelta(days=3)
        old = CampaignTask.objects.create(campaign=camp, store=store, kind=CampaignTask.Kind.CONTENT, title="بایو — سه نسخه", detail="پیش‌نویس", due_at=due, order=0)
        runner.run_plan(plan, keys={"d01.profile.bio"}, force=True)
        old.refresh_from_db()
        due = old.due_at                                                   # دورِ اول کار را پذیرفته و تاریخش را زده؛ مرجعِ «دست‌نخورده» همین است
        new, _info = planner.start_next_cycle(store, owner)
        item = new.items.get(key="d01.profile.bio")
        refs.add(item, refs.make("campaign_task", old.pk, old.title, "/x"))          # حالتِ زنده: دورِ تازه به کارِ قدیمی وصل بود
        item.draft = "پیش‌نویس"
        item.save()
        rep = repair.repair_store(store, steps=("cycles",), log=lambda m: None)
        self.assertEqual(rep["cycles"], {"detached": 1, "rebuilt": 1})
        item.refresh_from_db()
        linked = {int(r["id"]) for r in refs.of_type(item, "campaign_task")}
        self.assertNotIn(old.pk, linked)
        self.assertEqual(len(linked), 1)
        self.assertIn("بازبینی", CampaignTask.objects.get(pk=next(iter(linked))).title)
        old.refresh_from_db()
        self.assertEqual(old.due_at, due)
        self.assertEqual(repair.repair_store(store, steps=("cycles",), log=lambda m: None)["cycles"], {"detached": 0, "rebuilt": 0})


class AudioJobCleanupTests(TestCase):
    """صدایی که پاک می‌شود کارِ صفش را بی‌صاحب نمی‌گذارد؛ جارو صدای وصل‌به‌برنامه را پاک نمی‌کند."""

    def setUp(self):
        """فروشگاهِ ساختگی و یک تابعِ ساختنِ «صدای در صف + کارِ صفش»."""
        from django.contrib.auth.models import User

        from apps.stores.models import Store

        self.owner = User.objects.create_user("aj-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="الف")

    def _voice(self, text="متنِ گفتار", *, age_h=0, h="", saved=False):
        """یک ComputeJobِ QUEUEDِ ``voice.tts`` + AudioAssetِ PENDINGِ وصل‌به‌آن (عمرِ ساخت age_h ساعت)."""
        from apps.ai.models import AudioAsset
        from apps.compute.models import ComputeJob

        job = ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED, origin="audio_studio", request_hash=h)
        asset = AudioAsset.objects.create(store=self.store, kind=AudioAsset.Kind.SPEECH, status=AudioAsset.Status.PENDING, title=text, text=text, job_uid=job.uid, saved=saved)
        if age_h:
            old = timezone.now() - dt.timedelta(hours=age_h)
            AudioAsset.objects.filter(pk=asset.pk).update(created_at=old)
            ComputeJob.objects.filter(pk=job.pk).update(created_at=old)
        return job, asset

    def test_deleting_an_audio_asset_cancels_its_queued_job(self):
        """پاک‌کردنِ صدا ⇒ کارِ صفش لغو می‌شود (سرورِ پردازش گفتارِ بی‌صاحب نمی‌سازد)."""
        job, asset = self._voice()
        asset.delete()
        job.refresh_from_db()
        self.assertEqual(job.state, "CANCELLED")

    def test_job_shared_with_another_asset_survives(self):
        """دو صدا یک کار را شریک‌اند (مثلِ «دوباره بساز» که کار را به ردیفِ اصلی می‌برد) ⇒ پاک‌کردنِ یکی کار را لغو نمی‌کند."""
        from apps.ai.models import AudioAsset

        job, asset = self._voice()
        twin = AudioAsset.objects.create(store=self.store, kind=AudioAsset.Kind.SPEECH, status=AudioAsset.Status.PENDING, job_uid=job.uid, text="همان")
        twin.delete()
        job.refresh_from_db()
        self.assertEqual(job.state, "QUEUED")
        asset.delete()
        job.refresh_from_db()
        self.assertEqual(job.state, "CANCELLED")

    def test_sweep_keeps_the_audio_a_plan_item_points_at(self):
        """جاروی پیش‌نویس‌های یک‌روزه: صدای وصل‌به‌کارِ برنامه (و کارِ صفش) می‌ماند؛ صدای بی‌صاحبِ هم‌سن پاک و کارِ صفش لغو می‌شود."""
        from apps.ai.models import AudioAsset
        from services.audio import studio

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        self.store = store
        job_keep, keep = self._voice("صدای برنامه", age_h=30)
        job_gone, gone = self._voice("صدای رهاشده", age_h=30)
        item = plan.items.get(key="d11.voiceover.reel3")
        refs.add(item, refs.make("audio_asset", keep.pk, keep.title, "/x"))
        item.save()
        self.assertEqual(studio.sweep_drafts(store), 1)
        self.assertTrue(AudioAsset.objects.filter(pk=keep.pk).exists())
        self.assertFalse(AudioAsset.objects.filter(pk=gone.pk).exists())
        job_keep.refresh_from_db()
        job_gone.refresh_from_db()
        self.assertEqual((job_keep.state, job_gone.state), ("QUEUED", "CANCELLED"))

    def test_cancel_orphan_jobs_cancels_only_old_unowned_queued_jobs(self):
        """کارِ ``voice.*``ِ QUEUED که صدایی ندارد و ≥۱۰ دقیقه از ساختش گذشته لغو می‌شود؛ کارِ تازه، کارِ دارای صدا و کارِ غیرِ صدا دست نمی‌خورد؛ اجرای دوباره صفر."""
        from apps.compute.models import ComputeJob
        from services.audio import studio

        owned, _asset = self._voice()
        old_orphan = ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED, origin="audio_studio")
        fresh_orphan = ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED, origin="audio_studio")
        other_kind = ComputeJob.objects.create(kind="motion.render", store=self.store, state=ComputeJob.State.QUEUED, origin="audio_studio")
        ComputeJob.objects.filter(pk__in=[old_orphan.pk, other_kind.pk]).update(created_at=timezone.now() - dt.timedelta(hours=2))
        self.assertEqual(studio.cancel_orphan_jobs(self.store), 1)
        for j in (owned, old_orphan, fresh_orphan, other_kind):
            j.refresh_from_db()
        self.assertEqual([j.state for j in (owned, old_orphan, fresh_orphan, other_kind)], ["QUEUED", "CANCELLED", "QUEUED", "QUEUED"])
        self.assertEqual(studio.cancel_orphan_jobs(self.store), 0)

    def test_repair_queue_step_runs_and_is_idempotent(self):
        """گامِ ``queue`` در mktplan_repair همان پاک‌سازی را می‌کند و در STEPS است."""
        from apps.compute.models import ComputeJob

        from . import repair

        self.assertIn("queue", repair.STEPS)
        orphan = ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED, origin="audio_studio")
        ComputeJob.objects.filter(pk=orphan.pk).update(created_at=timezone.now() - dt.timedelta(hours=1))
        rep = repair.repair_store(self.store, steps=("queue",), log=lambda m: None)
        self.assertEqual(rep["queue"], {"cancelled": 1})
        self.assertEqual(repair.repair_store(self.store, steps=("queue",), log=lambda m: None)["queue"], {"cancelled": 0})


class StoryAndObjectionBodyTests(TestCase):
    """استوریِ «پرسش؟ پاسخ» پرسشِ بی‌جواب نمی‌گذارد؛ ریلزِ «اعتراض» از پاسخ دو یا سه بندِ گفتنی می‌گیرد (۱۲/۰۷)."""

    ANSWER = "چغر دستیار هوش مصنوعیِ مربی‌هاست: برنامهٔ ورزشی و غذاییِ اختصاصیِ هر ورزشکار را در کمتر از یک دقیقه پیش‌نویس می‌کند تا وقتِ مربی صرفِ مربیگری شود، نه نوشتنِ برنامه."

    def test_story_beat_gives_a_question_its_answer(self):
        """«X چیست؟ <پاسخِ بلند>» ⇒ پرسش + بندِ کاملِ پاسخ (بی‌«…»)؛ پاسخِ خیلی بلند بریده‌شده یا فقط پرسش (هرگز «…» و هرگز بیش از ۱۵۰ نویسه)؛ پرسشِ کوتاهِ تنها دست‌نخورده."""
        out = drafts._story_beat(f"چغر چیست؟ {self.ANSWER}")
        self.assertTrue(out.startswith("چغر چیست؟ چغر دستیار"), out)
        self.assertNotIn("…", out)
        self.assertLessEqual(len(out), 150)
        very_long = "چغر چیست؟ " + " ".join(["واژهٔ_بدونِ_شکست"] * 40) + "."
        out2 = drafts._story_beat(very_long)
        self.assertTrue(out2.startswith("چغر چیست؟"), out2)
        self.assertNotIn("…", out2)
        self.assertLessEqual(len(out2), 150)
        self.assertEqual(drafts._story_beat("چغر چیست؟"), "چغر چیست؟")

    def test_objection_reel_uses_up_to_three_sentences_of_the_answer(self):
        """پاسخِ دوجمله‌ای ⇒ دو بندِ گفتنی (دو بازهٔ زمانی)، هر کدام جملهٔ کامل؛ پاسخِ تک‌جمله‌ای هنوز یک بند."""
        owner, store = make_latin_store(brand_fa="اباوان")
        f = {**facts_mod.store_facts(store), "subjects": []}
        f["objections"] = [{"q": "خودم هم برنامه می‌نویسم.", "a": "درست؛ چغر جای تو را نمی‌گیرد. فقط پیش‌نویس را سریع می‌دهد و قاعده‌های خودت را رعایت می‌کند؛ بازبینی با توست."},
                           {"q": "گران است.", "a": "ثبت‌نام و شروع رایگان است."}]
        beats = drafts._spoken_beats("objection", f, 0)
        self.assertEqual(len(beats), 2, beats)
        self.assertTrue(all(b.endswith(".") and "…" not in b for b in beats), beats)
        self.assertEqual(drafts._spoken_beats("objection", f, 1), ["ثبت‌نام و شروع رایگان است."])
        draft = drafts.content_draft("reel", "objection", f, 0)
        self.assertIn("۳ تا ۱۰ ثانیه", draft)
        self.assertIn("۱۰ تا ۲۰ ثانیه", draft)


class RepairIdeasTests(TestCase):
    """گامِ ``ideas``: کارِ «ایده‌ها»ی ناموفقِ بانکِ پر (با شمارندهٔ تلاشِ پر) صفر و دوباره اجرا می‌شود؛ نتیجه «نیازمندِ شما» است، نه «ناموفق»."""

    def test_failed_full_bank_item_is_reset_and_becomes_needs_you(self):
        """وضعِ زندهٔ چغر: FAILED با «ValueError: …ایدهٔ تازه‌ای نمانده…» و tries=۶ ⇒ بعد از گام: NEEDS_YOU، بی‌خطا، بی‌نامِ کلاس؛ کارِ ناموفقِ دیگر و اجرای دوباره بی‌اثر."""
        from apps.ideabank import generator

        from . import repair

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        item = plan.items.get(key="d01.ideas.bank")
        item.last_error = "ValueError: برای این درخواست ایدهٔ تازه‌ای نمانده؛ موضوعِ دیگری بنویسید."
        item.status = S.FAILED
        item.meta = {**(item.meta or {}), "tries": 6}
        item.save()
        other = plan.items.get(key="d14.ideas.next")
        other.last_error = "RuntimeError: boom"
        other.status = S.FAILED
        other.save()
        self.assertFalse(runner._needs_rerun(item, False))                  # همان گیرِ زنده: تیک دیگر امتحانش نمی‌کند
        with mock.patch("apps.ideabank.generator.generate_and_save", side_effect=generator.IdeaPoolExhausted("برای این درخواست ایدهٔ تازه‌ای نمانده")):
            rep = repair.repair_store(store, steps=("ideas",), log=lambda m: None)
            again = repair.repair_store(store, steps=("ideas",), log=lambda m: None)
        self.assertEqual(rep["ideas"], {"reset": 1})
        self.assertEqual(again["ideas"], {"reset": 0})
        item.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(item.status, S.NEEDS_YOU)
        self.assertEqual(item.last_error, "")
        self.assertEqual(item.meta["needs_you"], producers.IDEAS_FULL_FA)
        self.assertEqual(other.status, S.FAILED)                           # خطای دیگر دست‌نخورده
        self.assertIn("ideas", repair.STEPS)


class NewPlaceholderTests(SimpleTestCase):
    """پولیشی که جای خالیِ تازه («[a]») می‌سازد پذیرفته نمی‌شود (آزمونِ واقعیِ ۱۲/۲۶)."""

    def test_a_new_placeholder_is_rejected_and_an_old_one_is_not(self):
        """«[a]»ِ تازه ⇒ failed و متنِ قبلی می‌ماند؛ متنِ بی‌جای‌خالی ⇒ از این بررسی رد می‌شود."""
        from types import SimpleNamespace

        from . import ai

        draft = "سلام، این متنِ آمادهٔ معرفیِ کارِ ماست و جای خالی ندارد."
        shop = SimpleNamespace(pk=1)
        bad = ai.polish_outcome(shop, {}, draft, "caption", ask=lambda s, p: {"draft": "سلام [a]، این متنِ تازهٔ معرفیِ کارِ ماست و خوب است."})
        self.assertEqual((bad.text, bad.kind), (None, "failed"))
        self.assertIn("جای خالیِ تازه", bad.reason)
        good = ai.polish_outcome(shop, {}, draft, "caption", ask=lambda s, p: {"draft": "سلام! این متنِ تازهٔ معرفیِ کارِ ماست؛ کوتاه و روشن."})
        self.assertNotIn("جای خالیِ تازه", good.reason)
