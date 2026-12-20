"""آزمون‌های اصلاحِ ۱۲/۲۰ «هویتِ کانال» و «لحنِ صدا» (voicech-fix): متنِ کوتاهِ بی‌ربط دیگر از نگهبان رد نمی‌شود، انحرافِ موضوع
اصلاحِ یک‌کلیکیِ «بازنویسی در حوزهٔ کانال» دارد، فروشگاهِ ساختگی (pk=0) لاگِ بیهوده نمی‌سازد، ویزارد لحن را از متنِ پروفایل/هدف
پیشنهاد می‌دهد و صداگذاریِ استودیوی ویدیو لحنِ همان صداگذاری را می‌گیرد. همه با فروشگاهِ ساختگی؛ بی‌شبکه، بی‌گره، بی‌مدل.
"""
from types import SimpleNamespace
from unittest.mock import patch

from rest_framework.test import APITestCase
from django.test import TestCase

from apps.channel_identity import fixes, guard, service, wizard
from apps.channel_identity.tests import BASE
from apps.mktplan import planner, runner
from apps.mktplan.models import PlanItem
from apps.mktplan.testkit import make_store

#: کپشنِ کوتاهِ بی‌ربط با شکلک و هشتگِ زیاد (همان نمونهٔ بازبین، با حوزهٔ قهوه)
SHORT_OFF = "ده دستورِ پختِ کیکِ شکلاتی برای تولد 😍😍😍🎉🎉🎉🔥🔥 " + " ".join(f"#کیک{i}" for i in range(11))


class ShortOffTopicTests(TestCase):
    """نگهبان: متنِ کوتاهِ بی‌ربط و اصلاحِ یک‌کلیکیِ انحرافِ موضوع."""

    def setUp(self):
        """فروشگاه با هویتِ قهوه."""
        _o, self.store, _p = make_store()
        service.save_version(self.store, BASE)
        self.ctx = service.context_for(self.store)

    def test_short_off_topic_caption_is_drift(self):
        """کپشنِ کوتاهِ بی‌ربط + شکلک/هشتگِ زیاد ⇒ drift (پیش‌تر warn با ۶۳ بود و به «آماده» می‌رسید)."""
        r = guard.check(self.ctx, guard.Subject(kind="post", text=SHORT_OFF))
        self.assertEqual(r["verdict"], "drift", r)
        self.assertLessEqual(r["topic"], 45)
        self.assertEqual(r["warnings"][0]["code"], "topic_off")

    def test_short_neutral_text_without_style_issues_is_not_drift(self):
        """متنِ کوتاهِ بی‌ربط ولی خوش‌سبک فقط «warn» است، نه drift (نگهبان سخت‌گیرِ بی‌دلیل نیست)."""
        r = guard.check(self.ctx, guard.Subject(kind="voiceover", text="سلام صبح بخیر دوستان عزیز همگی"))
        self.assertNotEqual(r["verdict"], "drift", r)

    def test_topic_off_has_one_click_refocus_for_text_kinds_only(self):
        """topic_off برای پست اصلاحِ refocus_niche دارد؛ برای قالبِ بی‌متن/صدا (voiceover) ندارد."""
        r = guard.check(self.ctx, guard.Subject(kind="post", text=SHORT_OFF))
        w = [x for x in r["warnings"] if x["code"] == "topic_off"][0]
        self.assertEqual(w["fix"]["action"], "refocus_niche")
        self.assertIn("حوزه", w["fix"]["label"])
        self.assertIn("refocus_niche", fixes.ACTIONS)
        r2 = guard.check(self.ctx, guard.Subject(kind="voiceover", text="امروز هوا عالی بود و رفتیم کنارِ دریا قدم زدیم و خوش گذشت با خانواده"))
        w2 = [x for x in r2["warnings"] if x["code"] == "topic_off"][0]
        self.assertIsNone(w2["fix"])

    def test_free_text_refocus_is_refused_in_persian(self):
        """روی متنِ آزاد (ابزارِ سنجش) بازنویسیِ هوش مصنوعی نیست ⇒ FixError با پیامِ فارسی."""
        with self.assertRaises(fixes.FixError) as cm:
            fixes.fix_text(SHORT_OFF, "refocus_niche", {}, self.ctx)
        self.assertIn("دستی", str(cm.exception))


class RefocusItemTests(TestCase):
    """«بازنویسی در حوزهٔ کانال» روی کارِ برنامه: صف ⇒ پولیش با هویت ⇒ سنجشِ دوباره."""

    def setUp(self):
        """فروشگاه با هویت + برنامه + یک پستِ منحرف."""
        _o, self.store, _p = make_store()
        service.save_version(self.store, BASE)
        self.ctx = service.context_for(self.store)
        self.plan, _i = planner.ensure_plan(self.store)
        self.item = self.plan.items.filter(kind="post").first()
        self.item.draft = SHORT_OFF
        self.item.ai_wait = False
        self.item.save()
        runner.sync_item(self.item)
        self.item.refresh_from_db()

    def test_drift_goes_to_needs_you_and_refocus_queues_ai(self):
        """پستِ منحرف «نیازمندِ شما» است؛ اصلاح ⇒ ai_wait و علامتِ identity_refocus، متن دست‌نخورده، پاسخِ API نشان می‌دهد."""
        self.assertEqual(self.item.status, PlanItem.Status.NEEDS_YOU)
        out = fixes.apply_to_item(self.item, "refocus_niche", {"needs": "item"}, self.ctx)
        self.item.refresh_from_db()
        self.assertTrue(self.item.ai_wait)
        self.assertIn("identity_refocus", self.item.meta)
        self.assertEqual(self.item.draft, SHORT_OFF)
        self.assertIn("صفِ هوش مصنوعی", out["note"])
        self.assertTrue(runner.item_public(self.item)["identity_refocus"])

    def test_polish_uses_identity_and_clears_the_flag(self):
        """پولیشِ بعدی پرامپتِ هویت + «در حوزه بمان» می‌گیرد، متنِ تازه جایگزین می‌شود و نگهبان دیگر drift نمی‌دهد."""
        from apps.mktplan import facts as facts_mod

        fixes.apply_to_item(self.item, "refocus_niche", {}, self.ctx)
        self.item.refresh_from_db()
        seen = {}
        new_text = "امروز دانهٔ قهوهٔ تازه‌برشته رسید؛ برای دم‌آوری با فرنچ‌پرس آسیابِ متوسط مناسب است. ذخیره کن\n#قهوه_خانه #قهوه #دم‌آوری"

        def ask(store, prompt):
            """هوش مصنوعیِ ساختگی: پرامپت را نگه می‌دارد و متنِ هم‌حوزه برمی‌گرداند."""
            seen["prompt"] = prompt
            return {"draft": new_text}

        res = runner.polish_item(self.plan, self.item, facts_mod.store_facts(self.store), ask=ask)
        self.assertEqual(res, "ok")
        self.assertIn("drifted away from the channel's niche", seen["prompt"])
        self.assertIn("channel's fixed identity", seen["prompt"])
        self.item.refresh_from_db()
        self.assertNotIn("identity_refocus", self.item.meta)
        self.assertFalse(self.item.ai_wait)
        runner.sync_item(self.item)
        self.item.refresh_from_db()
        self.assertNotEqual(self.item.meta["identity"]["verdict"], "drift")
        self.assertNotEqual(self.item.status, PlanItem.Status.NEEDS_YOU)

    def test_manual_edit_cancels_a_queued_refocus(self):
        """صفِ بازنویسی ⇒ ویرایشِ دستیِ متن با API ⇒ علامت پاک، ai_wait خاموش، دکمهٔ بازنویسی دوباره فعال (پاسخِ API: false)."""
        from django.contrib.auth.models import User
        from rest_framework.test import APIClient

        fixes.apply_to_item(self.item, "refocus_niche", {}, self.ctx)
        self.item.refresh_from_db()
        self.assertTrue(runner.item_public(self.item)["identity_refocus"])
        client = APIClient()
        client.force_authenticate(User.objects.get(pk=self.store.owner_id))
        r = client.patch(f"/api/v1/stores/{self.store.pk}/marketing-plan/items/{self.item.pk}/", {"draft": "متنِ دستیِ مالک"}, format="json")
        self.assertEqual(r.status_code, 200, r.content[:300])
        self.item.refresh_from_db()
        self.assertNotIn("identity_refocus", self.item.meta)
        self.assertFalse(self.item.ai_wait)
        self.assertFalse(r.json()["item"]["identity_refocus"])

    def test_stale_refocus_flag_is_not_reported_as_queued(self):
        """علامتِ کهنه در meta بی ai_wait (دادهٔ قدیمی) ⇒ پاسخِ API «در صف» نمی‌گوید."""
        self.item.meta = {**self.item.meta, "identity_refocus": {"at": "2026-12-20T07:00:00+00:00", "version": 1}}
        self.item.ai_wait = False
        self.item.save()
        self.assertFalse(runner.item_public(self.item)["identity_refocus"])

    def test_refocus_refused_for_kinds_without_text(self):
        """کارِ صدا (voiceover) یا بی‌متن ⇒ FixError (چیزی برای بازنویسی نیست)."""
        vo = self.plan.items.filter(kind="voiceover").first() or PlanItem.objects.create(plan=self.plan, key="vo-test", kind="voiceover", title="صدا")
        vo.draft = "متن"
        vo.decision = ""
        vo.save()
        with self.assertRaises(fixes.FixError):
            fixes.apply_to_item(vo, "refocus_niche", {}, self.ctx)


class PseudoStoreAndWizardTests(TestCase):
    """فروشگاهِ ساختگی بی‌لاگ؛ پیشنهادِ لحن در ویزارد."""

    def test_pseudo_store_gets_none_silently(self):
        """`SimpleNamespace(pk=0)` (ideabank.demo) ⇒ None بدونِ هیچ لاگ."""
        with self.assertNoLogs("apps.channel_identity.service", level="INFO"):
            self.assertIsNone(service.context_for(SimpleNamespace(pk=0, name="x")))
            self.assertIsNone(service.context_for(None))

    def test_tone_words(self):
        """متنِ آزادِ لحن ⇒ کلیدِ لحن («ساده، مستقیم و فنی» ⇒ آرام و مطمئن؛ «رسمی» ⇒ جدی و رسمی؛ بی‌ربط ⇒ خالی)."""
        self.assertEqual(wizard.tone_from_text("ساده، مستقیم و فنی؛ ادعای بی‌سند نمی‌کند"), (None, "calm_assured"))
        self.assertEqual(wizard.tone_from_text("لحنِ رسمی و اداری"), ("formal", "serious_formal"))
        self.assertEqual(wizard.tone_from_text("پرانرژی و جوان"), (None, "cheerful_energetic"))
        self.assertEqual(wizard.tone_from_text("آبی"), (None, ""))

    def test_wizard_proposes_tone_from_profile_text(self):
        """پروفایلی با لحنِ «ساده و فنی» ⇒ ویزارد voice.tone = calm_assured با شاهد پیشنهاد می‌دهد."""
        from apps.stores.models import Store

        _o, store, _p = make_store()
        profile = store.profile
        profile.tone = "ساده، مستقیم و فنی"
        profile.brand_voice = ""
        profile.content_style = ""
        profile.voice_profile = {}
        profile.save()
        out = wizard.propose(Store.objects.get(pk=store.pk))
        self.assertEqual(out["data"]["voice"]["tone"], "calm_assured")
        self.assertIn("voice.tone", out["evidence"])

    def test_wizard_tone_falls_back_to_goal(self):
        """بی‌لحن در منابع ولی هدفِ معلوم ⇒ لحنِ مناسبِ هدف با شاهدِ «حدس»."""
        data = {"goal": {"primary": "education"}, "voice": {"tone": ""}}
        ev = {}
        wizard._tone_from_goal(data, ev)
        self.assertEqual(data["voice"]["tone"], "calm_assured")
        self.assertIn("حدس", ev["voice.tone"][0])


class VideoNarrationToneTests(APITestCase):
    """لحنِ هر صداگذاریِ استودیوی ویدیو: API ⇒ Job.context ⇒ گوینده."""

    def setUp(self):
        """فروشگاه، محصول و فیلم‌نامه با ویدیوی نهایی و نریشن."""
        from apps.content.models import VideoScene, VideoScript
        from apps.products.models import Product

        self.owner, self.store, _p = make_store()
        self.client.force_authenticate(user=self.owner)
        product = Product.objects.create(store=self.store, name="دانهٔ قهوه")
        self.script = VideoScript.objects.create(store=self.store, product=product, total_duration=5)
        self.script.final_video.name = "generated/videos/x/final.mp4"
        self.script.save()
        VideoScene.objects.create(script=self.script, index=1, duration=5, visual_prompt="beans", motion_prompt="slow", narration="قهوهٔ تازه", transition="NEW_SCENE")

    @patch("apps.content.views.dispatch_job", return_value=None)
    def test_voice_endpoint_keeps_the_chosen_tone(self, _dispatch):
        """POST با لحن ⇒ context.tone؛ بی‌لحن ⇒ کلیدی نیست؛ لحنِ ناشناخته ⇒ ۴۰۰ فارسی."""
        from apps.jobs.models import Job

        url = f"/api/v1/video-scripts/{self.script.id}/voice/"
        r = self.client.post(url, {"tone": "excited", "tone_intensity": "high", "tone_rate": 4}, format="json")
        self.assertEqual(r.status_code, 202, r.data)
        job = Job.objects.get(pk=r.data["job_id"])
        self.assertEqual((job.context["tone"]["tone"], job.context["tone"]["intensity"], job.context["tone"]["rate"]), ("excited", "high", 4.0))
        job.delete()
        r = self.client.post(url, {}, format="json")
        self.assertNotIn("tone", Job.objects.get(pk=r.data["job_id"]).context)
        Job.objects.all().delete()
        bad = self.client.post(url, {"tone": "angry"}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.data["error"]["code"], "bad_tone")

    @patch("apps.content.tasks.get_tts_provider", side_effect=RuntimeError("stop-here"))
    def test_voice_task_passes_the_tone_to_the_narrator(self, mock_tts):
        """تسکِ صدا لحنِ context را به `get_tts_provider(tone=…)` می‌دهد."""
        from apps.content.tasks import generate_voice_task
        from apps.jobs.models import Job

        job = Job.objects.create(store=self.store, type=Job.Type.VOICE_GENERATION, context={"script_id": self.script.id, "tone": {"tone": "calm_assured", "intensity": "low", "rate": 0, "pitch": 0}})
        generate_voice_task.apply(args=(job.id, self.script.id))
        self.assertEqual(mock_tts.call_args.kwargs["tone"]["tone"], "calm_assured")
