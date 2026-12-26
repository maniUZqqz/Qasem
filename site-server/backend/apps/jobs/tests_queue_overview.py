"""«صفِ تولید»: کارهای منتظرِ سرورِ پردازش از همهٔ بخش‌ها دیده می‌شود (پیش‌تر فقط jobs.Job و صف «خالی» بود)؛ فروشگاه‌ها از هم جدایند."""
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from apps.ai.audio_library_models import AudioAsset
from apps.compute.models import ComputeJob
from apps.motion.models import MotionRender
from apps.stores.models import Store
from apps.thumbs.models import Thumbnail

from . import queue_overview


class QueueOverviewTests(TestCase):
    """شمارشِ کارهای منتظر، بی‌دوباره‌شماری، جداییِ فروشگاه‌ها و API."""

    def setUp(self):
        """دو فروشگاه؛ برای اولی: یک رندرِ موشنِ منتظر، یک پوسترِ منتظر، یک صدای در صف (با ComputeJobِ خودش) و یک ComputeJobِ بی‌ردیفِ دامنه‌ای."""
        self.owner = User.objects.create_user("q-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="الف")
        self.other = Store.objects.create(owner=self.owner, name="ب")
        MotionRender.objects.create(store=self.store, title="ریلز ۱", state=MotionRender.State.WAITING_NODE)
        Thumbnail.objects.create(store=self.store, title="پوستر", format="ig_portrait", style="minimal_luxury", state=Thumbnail.State.WAITING_BG)
        job = ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED)
        AudioAsset.objects.create(store=self.store, kind=AudioAsset.Kind.SPEECH, status=AudioAsset.Status.PENDING, title="گوینده", job_uid=job.uid)
        ComputeJob.objects.create(kind="wait.node", store=self.store, state=ComputeJob.State.QUEUED)
        MotionRender.objects.create(store=self.other, title="ریلزِ فروشگاهِ دیگر", state=MotionRender.State.WAITING_NODE)

    def test_overview_counts_every_family_once(self):
        """۴ ردیف: موشن، پوستر، صدا و ComputeJobِ بی‌دامنه؛ ComputeJobِ صدا دوباره شمرده نمی‌شود؛ فروشگاهِ دیگر نمی‌آید."""
        o = queue_overview.overview(self.store)
        self.assertEqual(o["counts"]["total"], 4)
        self.assertEqual(o["counts"]["by_kind"], {"motion": 1, "thumbnail": 1, "audio": 1, "compute": 1})
        self.assertEqual(o["counts"]["waiting_node"], 4)
        self.assertTrue(all(r["waiting_node"] for r in o["rows"]))
        self.assertEqual(queue_overview.overview(self.other)["counts"]["total"], 1)

    def test_a_waiting_job_says_which_work_it_is(self):
        """کارِ منتظرِ سرور با نامِ خودش می‌آید («تولید کپشن: آبپاش»)، نه فقط «کارِ منتظرِ سرورِ پردازش»"""
        from apps.jobs.models import Job
        from apps.products.models import Product

        product = Product.objects.create(store=self.store, name="آبپاش")
        job = Job.objects.create(store=self.store, type=Job.Type.CAPTION_GENERATION, context={"product_id": product.pk})
        foreign = Job.objects.create(store=self.other, type=Job.Type.CAPTION_GENERATION, context={"product_id": product.pk})
        for ref in (job.pk, foreign.pk):
            ComputeJob.objects.create(kind="wait.node", store=self.store, state=ComputeJob.State.QUEUED, job_ref=ref)
        titles = [r["title"] for r in queue_overview.overview(self.store)["rows"] if r["kind"] == "compute"]
        self.assertEqual(titles, ["کارِ منتظرِ سرورِ پردازش", "تولید کپشن: آبپاش", "کارِ منتظرِ سرورِ پردازش"])

    def test_api_is_member_only(self):
        """GET /stores/<id>/queue-overview/ همان شمارش را می‌دهد؛ غریبه ⇒ ۴۰۳/۴۰۴."""
        c = APIClient()
        c.force_authenticate(self.owner)
        r = c.get(f"/api/v1/stores/{self.store.pk}/queue-overview/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["counts"]["total"], 4)
        stranger = User.objects.create_user("q-stranger", password="x")
        c2 = APIClient()
        c2.force_authenticate(stranger)
        self.assertIn(c2.get(f"/api/v1/stores/{self.store.pk}/queue-overview/").status_code, (403, 404))

    def test_design_export_and_its_compute_job_are_one_waiting_row(self):
        """خروجیِ ویدیوی ارائه «RUNNING» ثبت می‌شود ولی تا روشن‌شدنِ سرور در صف است: یک ردیفِ «منتظرِ سرور» (نه RUNNING) و ComputeJobِ همراهش (``info.job``) دوباره شمرده نمی‌شود."""
        from apps.design_studio.models import DesignDoc, DesignExport

        doc = DesignDoc.objects.create(store=self.store, kind="deck", title="ارائه", data={"slides": []})
        job = ComputeJob.objects.create(kind="edit.slides_mp4", store=self.store, state=ComputeJob.State.QUEUED)
        DesignExport.objects.create(doc=doc, kind="mp4", state=DesignExport.State.RUNNING, message="در صف", info={"job": str(job.uid)})
        o = queue_overview.overview(self.store)
        self.assertEqual(o["counts"]["by_kind"].get("design_export"), 1)
        self.assertEqual(o["counts"]["by_kind"].get("compute"), 1)                 # فقط «wait.node»؛ edit.slides_mp4 تکرار نیست
        row = next(r for r in o["rows"] if r["kind"] == "design_export")
        self.assertTrue(row["waiting_node"])
        self.assertEqual(o["counts"]["running"], 0)


class QueueRound3Tests(TestCase):
    """۱۲/۰۷: کارِ ``brandchar.render`` دوبار (یک بار فارسی و یک بار انگلیسی خام) شمرده می‌شد؛ هر نوع برچسبِ فارسی می‌گیرد."""

    def test_character_job_and_its_compute_job_are_one_row_with_persian_label(self):
        """CharacterAIJob با ``compute_uid`` و ComputeJobِ همراهش یک ردیف‌اند؛ هیچ ردیفی نامِ انگلیسیِ خام ندارد؛ شمارش = کارهای یکتا."""
        from apps.brandchar.models import BrandCharacter, CharacterAIJob

        owner = User.objects.create_user("q3-owner", password="x")
        store = Store.objects.create(owner=owner, name="الف")
        ch = BrandCharacter.objects.create(store=store, name="مربی", is_primary=True)
        for i in range(4):
            cj = ComputeJob.objects.create(kind="brandchar.render", store=store, state=ComputeJob.State.QUEUED)
            CharacterAIJob.objects.create(character=ch, store=store, compute_uid=str(cj.uid), state=CharacterAIJob.State.QUEUED)
        ComputeJob.objects.create(kind="mystery.thing", store=store, state=ComputeJob.State.QUEUED)
        o = queue_overview.overview(store)
        self.assertEqual(o["counts"]["by_kind"], {"character": 4, "compute": 1})
        self.assertEqual(o["counts"]["total"], 5)
        for r in o["rows"]:
            self.assertFalse(any("a" <= c.lower() <= "z" for c in r["kind_label"] + r["title"]), (r["kind_label"], r["title"]))

    def test_every_known_kind_has_a_persian_label(self):
        """kind_label برای همهٔ نوع‌های ثبت‌شده و برای نوعِ ناشناخته فارسی است، نه رشتهٔ خامِ انگلیسی."""
        from apps.compute import queue as cq

        for kind in list(cq.KIND_LABELS) + ["brandchar.render", "motion.render", "up3d.render", "selftest.gpu", "zzz.unknown", "plain", ""]:
            label = cq.kind_label(kind)
            self.assertTrue(label and not label.isascii(), (kind, label))


class QueueRound4Tests(TestCase):
    """۱۲/۰۷: همان گفتار بی‌صاحب چند بار در صف مانده بود (کارِ بی‌ردیفِ همان request_hash کنارِ ردیفِ «گوینده»)؛ شمارش = کارهای یکتا."""

    def setUp(self):
        """یک فروشگاه با یک صدای در صف (کارِ هش‌دار) و چند کارِ بی‌صاحبِ هم‌هش."""
        self.owner = User.objects.create_user("q4-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="الف")

    def test_unowned_job_with_the_same_request_hash_is_not_listed_again(self):
        """کارِ بی‌صاحبِ هم‌هشِ ردیفِ «گوینده» دوباره به‌صورتِ «ساختِ گفتار» نمی‌آید؛ کارِ هش‌خالی یا هشِ دیگر می‌آید."""
        job = ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED, request_hash="aaaa1111")
        AudioAsset.objects.create(store=self.store, kind=AudioAsset.Kind.SPEECH, status=AudioAsset.Status.PENDING, title="گوینده", job_uid=job.uid)
        for _ in range(3):
            ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED, request_hash="aaaa1111")
        ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED, request_hash="bbbb2222")
        o = queue_overview.overview(self.store)
        self.assertEqual(o["counts"]["by_kind"], {"audio": 1, "compute": 1})
        keys = [(r["kind"], r["id"]) for r in o["rows"]]
        self.assertEqual(len(keys), len(set(keys)))

    def test_identical_unowned_jobs_collapse_to_one_row(self):
        """چند کارِ بی‌صاحبِ هم‌نوع و هم‌هش یک ردیف‌اند؛ کارهای هش‌خالی هرگز با هم یکی نمی‌شوند."""
        for _ in range(3):
            ComputeJob.objects.create(kind="voice.tts", store=self.store, state=ComputeJob.State.QUEUED, request_hash="cccc3333")
        for _ in range(2):
            ComputeJob.objects.create(kind="wait.node", store=self.store, state=ComputeJob.State.QUEUED, request_hash="")
        o = queue_overview.overview(self.store)
        self.assertEqual(o["counts"]["by_kind"], {"compute": 3})
