"""چرا کارِ رندرِ سه‌بعدی/موشن در صف منتظر است (sweep4): جملهٔ فارسیِ علتِ نصبِ ناتمام، و فرمانِ آزادسازی.

شکلِ دادهٔ گره همان است که سرورِ پردازشِ واقعی در heartbeat فرستاد (۱۴۰۵/۰۹/۲۱): `bootstrap.blocked_kinds["up3d.render"] = "blender-3d: failed"` و
`motion = {state: failed, step: test, error: "...quality option..."}`."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: WhySentences، WaitReasons، UnblockCommand، SelftestBrandLabels
# وابسته به: compute.install_wait، compute.models، compute.queue، compute.services
import io
from datetime import timedelta
from pathlib import Path
import tempfile

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from . import install_wait as IW, queue as QV, services as SV
from .models import ComputeJob, ComputeNode

TMP = tempfile.mkdtemp(prefix="nm-install-wait-test-")
BLENDER_ERR = ("download failed from every source (87.107.160.17:8040: blender: no progress for 15 minutes "
               "([WinError 10051] A socket operation was attempted to an unreachable network); 0 B of 380.2 MB is kept)")


def boot(state="failed", error=BLENDER_ERR, progress=0.1):
    """گزارشِ bootstrapِ گره با Blenderِ ناتمام (همان شکلِ واقعی)؛ state: failed | installing | waiting."""
    item_state = {"failed": "failed", "installing": "installing", "waiting": "waiting"}[state]
    return {"v": 1, "summary": {state: 1}, "blocked_kinds": {"up3d.render": "blender-3d: %s" % state}, "features": {
        "blender-3d": {"title": "رندرِ ویدیوی سه‌بعدی روی کارت گرافیک (Blender 4.5 + Cycles با OptiX)", "state": state, "kinds": ["up3d.render"], "items": [
            {"id": "blender", "type": "archive", "title": "Blender 4.5.14 LTS (win-x64)", "state": item_state, "progress": progress,
             "detail": "failed (try 2)" if state == "failed" else "installing ...", "error": error if state == "failed" else "", "tries": 2},
            {"id": "gpu", "type": "cmd", "title": "Cycles sees the graphics card (OptiX, else CUDA)", "state": "waiting", "detail": "waiting for the previous step"}]}}}


def make_node(name="gpu-1", online=True, **caps):
    """گرهٔ ساختگیِ دارای up3d.render؛ online=False ⇒ نیم‌ساعت پیش دیده شده."""
    c = {"agent": "2.39", "kinds": ["up3d.render", "motion.render", "echo"], "commands": ["status", "bootstrap"], "motion_render": True}
    c.update(caps)
    return ComputeNode.objects.create(name=name, capabilities=c, last_seen=timezone.now() if online else timezone.now() - timedelta(minutes=30))


class WhySentences(SimpleTestCase):
    """جمله‌سازیِ خالص (install_wait) بی‌دیتابیس."""

    class N:
        """گرهٔ ساختگی برای آزمونِ خالص (فقط name و capabilities)."""

        def __init__(self, caps, name="gpu-1"):
            """نام و توانمندی‌ها را نگه می‌دارد."""
            self.name, self.capabilities = name, caps

    def test_failed_blender_names_the_feature_and_the_cause_in_persian(self):
        """آزمون: نصبِ ناموفقِ Blender با نامِ فارسیِ ویژگی، نامِ گره و علتِ «قطعِ اینترنت»."""
        b = IW.blocker(self.N({"bootstrap": boot("failed")}), "up3d.render")
        self.assertEqual((b["feature"], b["state"]), ("blender-3d", "failed"))
        text = IW.sentence(b)
        self.assertIn("رندرِ ویدیوی سه‌بعدی", text)
        self.assertIn("«gpu-1»", text)
        self.assertIn("ناموفق بود", text)
        self.assertIn("ارتباطِ سرورِ پردازش با اینترنت یا سایت وسطِ دانلود قطع شد", text)
        self.assertIn("خودش دوباره تلاش می‌کند", text)
        self.assertNotIn("WinError", text, "متنِ فنیِ انگلیسی در جمله نمی‌آید")

    def test_installing_shows_persian_percent_and_waiting_shows_the_step(self):
        """آزمون: «در حالِ نصب» با درصدِ فارسی؛ «منتظر» با اشارهٔ پیش‌نیاز."""
        inst = IW.sentence(IW.blocker(self.N({"bootstrap": boot("installing", progress=0.45)}), "up3d.render"))
        self.assertIn("در حالِ نصبِ خودکار است", inst)
        self.assertIn("(۴۵٪)", inst)
        wait = IW.sentence(IW.blocker(self.N({"bootstrap": boot("waiting")}), "up3d.render"))
        self.assertIn("منتظرِ پیش‌نیاز یا بازهٔ دانلود است", wait)

    def test_motion_toolchain_failure_has_its_own_text(self):
        """آزمون: آزمونِ رندرِ موشنِ ناموفق روی گره: «ابزارِ رندرِ موشن» + علتِ آزمونِ رندر؛ آماده بودن ⇒ مانعی نیست."""
        caps = {"motion": {"state": "failed", "step": "test", "progress": 0.9, "error": "آزمونِ رندر ناموفق بود: You can only pass the `quality` option if `imageFormat` is 'jpeg'."}}
        b = IW.blocker(self.N(caps, "pc"), "motion.render")
        self.assertEqual((b["feature"], b["state"]), ("motion", "failed"))
        self.assertIn("آزمونِ رندرِ کوچک روی سرورِ پردازش نگذشت", IW.sentence(b))
        self.assertIn("حداکثر هر نیم ساعت", IW.sentence(b), "نصب‌کنندهٔ موشن آهنگِ تلاشِ خودش را دارد")
        self.assertNotIn("چهار ساعت", IW.sentence(b))
        self.assertIn("ده دقیقه تا چهار ساعت", IW.sentence(IW.blocker(self.N({"bootstrap": boot("failed")}), "up3d.render")))
        self.assertIsNone(IW.blocker(self.N({"motion": {"state": "ready"}}), "motion.render"))
        self.assertIsNone(IW.blocker(self.N({}), "motion.render"), "عاملِ قدیمی بی‌کلیدِ motion ⇒ مانعی گزارش نمی‌شود")

    def test_other_kinds_and_old_agents_have_no_blocker(self):
        """آزمون: نوعِ دیگر یا گرهٔ بی‌bootstrap مانع ندارد؛ ورودیِ خراب هم نمی‌شکند."""
        self.assertIsNone(IW.blocker(self.N({"bootstrap": boot("failed")}), "comfy.graph"))
        self.assertIsNone(IW.blocker(self.N({}), "up3d.render"))
        self.assertIsNone(IW.blocker(self.N({"bootstrap": "junk"}), "up3d.render"))
        self.assertIsNone(IW.blocker(self.N({"bootstrap": {"blocked_kinds": ["x"]}}), "up3d.render"))
        self.assertEqual(IW.reason_for("up3d.render", []), "")

    def test_why_fa_maps_common_errors(self):
        """آزمون: علت‌های رایجِ شکستِ نصب به جملهٔ فارسی؛ ناشناخته ⇒ خالی."""
        self.assertIn("دیسک", IW.why_fa("OSError: [Errno 28] No space left on device"))
        self.assertIn("سالم نبود", IW.why_fa("sha256 mismatch"))
        self.assertIn("اینترنت", IW.why_fa("ERROR: No matching distribution found for greenlet==3.2.4"))
        self.assertEqual(IW.why_fa("something odd"), "")
        self.assertEqual(IW.why_fa(None), "")


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True)
class WaitReasons(TestCase):
    """علتِ انتظار در فهرستِ صف (queue.listing) برای کارِ منتظرِ up3d.render و motion.render."""

    def row(self, kind):
        """ردیفِ فهرستِ «در انتظار» برای اولین کارِ این نوع."""
        return next(r for r in QV.listing("waiting")["jobs"] if r["kind"] == kind)

    def test_online_node_with_a_failed_blender_install_gives_the_real_reason(self):
        """آزمون: گرهٔ روشن + نصبِ ناموفقِ Blender ⇒ علتِ «model» با جملهٔ دقیق (نه «آماده شدنِ مدل»)."""
        make_node(bootstrap=boot("failed"))
        SV.enqueue_durable("up3d.render", {"up3d_job": 1, "profile": "standard", "kind": "render", "project": 1}, None, origin="up3d", dedupe=False)
        r = self.row("up3d.render")
        self.assertEqual(r["wait_reason"], "model")
        self.assertIn("نصبِ خودکارِ «رندرِ ویدیوی سه‌بعدی", r["status_text"])
        self.assertNotIn("منتظرِ آماده شدنِ مدل", r["status_text"])

    def test_offline_node_keeps_the_old_text_and_adds_the_last_report(self):
        """آزمون: گرهٔ خاموش ⇒ همان متنِ «منتظرِ روشن شدنِ سرور» + «آخرین گزارشِ سرور: …»؛ بدونِ مانع ⇒ متن دقیقاً مثلِ قبل."""
        make_node(online=False, bootstrap=boot("failed"))
        SV.enqueue_durable("up3d.render", {"up3d_job": 2}, None, origin="up3d", dedupe=False)
        r = self.row("up3d.render")
        self.assertEqual(r["wait_reason"], "no_node")
        self.assertTrue(r["status_text"].startswith(SV.NO_NODE_QUEUED_TEXT))
        self.assertIn("آخرین گزارشِ سرور", r["status_text"])
        self.assertIn("ناموفق بود", r["status_text"])
        ComputeNode.objects.update(capabilities={"agent": "2.39", "kinds": ["up3d.render"]})
        self.assertEqual(self.row("up3d.render")["status_text"], SV.NO_NODE_QUEUED_TEXT)

    def test_motion_render_waits_with_the_toolchain_reason(self):
        """آزمون: motion.render با ابزارِ موشنِ ناموفق روی گرهٔ روشن ⇒ علتِ دقیق؛ در حالِ نصب ⇒ «در حالِ نصبِ خودکار»."""
        make_node(motion={"state": "failed", "step": "test", "error": "You can only pass the `quality` option if `imageFormat` is 'jpeg'.", "progress": 0.9})
        SV.enqueue_durable("motion.render", {"composition": "Template", "props": {}}, None, origin="motion", dedupe=False)
        r = self.row("motion.render")
        self.assertEqual(r["wait_reason"], "model")
        self.assertIn("ابزارِ رندرِ موشن", r["status_text"])
        self.assertIn("ناموفق بود", r["status_text"])
        n = ComputeNode.objects.get()
        n.capabilities = {**n.capabilities, "motion": {"state": "installing", "progress": 0.35, "message": "دانلودِ بستهٔ رندرِ موشن"}}
        n.save()
        self.assertIn("در حالِ نصبِ خودکار", self.row("motion.render")["status_text"])

    def test_the_motion_studio_page_shows_the_live_reason_not_the_enqueue_text(self):
        """آزمون: رندرِ «در صفِ» صفحهٔ موشن متنِ زندهٔ صف را می‌گیرد (ابزارِ موشنِ گرهٔ روشن ناموفق است)، نه «منتظرِ روشن شدنِ سرور» ِ لحظهٔ ساخت."""
        from django.contrib.auth import get_user_model

        from apps.motion import services as MS
        from apps.motion.models import MotionRender
        from apps.stores.models import Store

        make_node(motion={"state": "failed", "step": "test", "error": "You can only pass the `quality` option if `imageFormat` is 'jpeg'.", "progress": 0.9})
        store = Store.objects.create(owner=get_user_model().objects.create_user("iw-motion", password="x"), name="فروشگاهِ آزمون")
        job = SV.enqueue_durable("motion.render", {"composition": "Template", "props": {}}, None, origin="motion", dedupe=False)
        r = MotionRender.objects.create(store=store, state=MotionRender.State.QUEUED, job_uid=str(job.uid), message=SV.NO_NODE_QUEUED_TEXT)
        self.assertFalse(MS.refresh(r), "رندر هنوز تمام نشده")
        r.refresh_from_db()
        self.assertEqual(r.state, MotionRender.State.QUEUED)
        self.assertIn("ابزارِ رندرِ موشن", r.message)
        self.assertIn("ناموفق بود", r.message)
        self.assertLessEqual(len(r.message), 300)

    def test_blocked_kind_without_details_falls_back_to_the_old_wording(self):
        """آزمون: گره‌ای که blocked_kinds دارد ولی جزئیاتِ feature را نفرستاده ⇒ باز هم جمله‌ای معتبر (نه خطا)."""
        make_node(bootstrap={"blocked_kinds": {"up3d.render": "blender-3d: installing"}, "features": {}})
        SV.enqueue_durable("up3d.render", {"up3d_job": 3}, None, origin="up3d", dedupe=False)
        r = self.row("up3d.render")
        self.assertEqual(r["wait_reason"], "model")
        self.assertIn("blender-3d", r["status_text"])
        self.assertIn("در حالِ نصبِ خودکار", r["status_text"])


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True)
class UnblockCommand(TestCase):
    """فرمانِ compute_unblock_waiting."""

    def run_cmd(self, *args):
        """فرمان را اجرا و خروجیِ متنی را برمی‌گرداند."""
        buf = io.StringIO()
        call_command("compute_unblock_waiting", *args, stdout=buf)
        return buf.getvalue()

    def test_report_lists_each_reason_and_changes_nothing_in_dry_run(self):
        """آزمون: --dry-run فقط گزارش می‌دهد؛ کارِ ناموفقِ باگ برنمی‌گردد و دستوری به گره نمی‌رود."""
        make_node(bootstrap=boot("failed"))
        SV.enqueue_durable("up3d.render", {"up3d_job": 4}, None, origin="up3d", dedupe=False)
        bad = SV.enqueue_durable("motion.render", {"composition": "Template"}, None, origin="motion", dedupe=False)
        ComputeJob.objects.filter(pk=bad.pk).update(state="FAILED", error="You can only pass the `quality` option if `imageFormat` is 'jpeg'.", attempts=2)
        out = self.run_cmd("--dry-run")
        self.assertIn("کارهای منتظر: 1", out)
        self.assertIn("up3d.render", out)
        self.assertIn("ناموفق به‌خاطرِ باگِ کیفیتِ jpeg: 1", out)
        self.assertIn("(--dry-run", out)
        bad.refresh_from_db()
        self.assertEqual(bad.state, "FAILED")

    def test_real_run_requeues_only_the_bug_failures_and_asks_the_online_node(self):
        """آزمون: اجرای واقعی: ناموفقِ باگ با راهِ تلاشِ دوبارهٔ NM («پردازشِ دوباره» ِ صف) به QUEUED برمی‌گردد (attempts=0)؛ ناموفقِ دیگر و لغوشده
        دست‌نخورده؛ کارِ بی‌راهِ تلاشِ دوباره «رد شد» با پیامِ فارسی؛ به گرهٔ روشنِ دارای مانع دستورِ bootstrap می‌رود."""
        node = make_node(bootstrap=boot("failed"))
        bug = SV.enqueue_durable("motion.render", {"composition": "Template"}, None, origin="panel", dedupe=False)
        orphan = SV.enqueue_durable("motion.render", {"composition": "Template", "x": 3}, None, origin="motion", dedupe=False)
        other = SV.enqueue_durable("motion.render", {"composition": "Template", "x": 1}, None, origin="panel", dedupe=False)
        gone = SV.enqueue_durable("motion.render", {"composition": "Template", "x": 2}, None, origin="panel", dedupe=False)
        ComputeJob.objects.filter(pk__in=[bug.pk, orphan.pk]).update(state="FAILED", error="You can only pass the `quality` option if `imageFormat` is 'jpeg'.", attempts=2)
        ComputeJob.objects.filter(pk=other.pk).update(state="FAILED", error="the page crashed", attempts=2)
        ComputeJob.objects.filter(pk=gone.pk).update(state="CANCELLED")
        SV.enqueue_durable("up3d.render", {"up3d_job": 5}, None, origin="up3d", dedupe=False)
        out = self.run_cmd()
        for j in (bug, orphan, other, gone):
            j.refresh_from_db()
        self.assertEqual((bug.state, bug.attempts), ("QUEUED", 0))
        self.assertEqual((orphan.state, other.state, gone.state), ("FAILED", "FAILED", "CANCELLED"))
        self.assertIn("ناموفق به‌خاطرِ باگِ کیفیتِ jpeg: 2 ⇒ به صف برگشت 1، ردشده 1", out)
        self.assertIn("رد شد (%s)" % str(orphan.uid)[:8], out)
        from . import commands as node_commands
        self.assertEqual(node_commands.state(node)["last"].get("action"), "bootstrap")
        again = self.run_cmd()                       # دوباره‌اجرا: بی‌خطا؛ فرمانِ در جریان جلوی دستورِ تکراری را می‌گیرد
        self.assertIn("کارهای منتظر:", again)
        self.assertIn("ناموفق به‌خاطرِ باگِ کیفیتِ jpeg: 1", again)       # فقط همان کارِ بی‌راهِ تلاش مانده
        self.assertIn("دستور به «gpu-1» نرفت", again)

    def test_the_report_says_whether_the_node_motion_pack_carries_the_current_render_code(self):
        """آزمون: خطِ «بستهٔ رندرِ موشن»: بی‌مانیفست ⇒ «هنوز ساخته نشده»؛ شناسهٔ کهنه ⇒ «فرق دارد … motion_build --only pack»؛ یکی ⇒ «یکی است»."""
        import json
        from unittest import mock

        from apps.motion import buildlib
        from .management.commands import compute_unblock_waiting as CMD

        d = Path(tempfile.mkdtemp(prefix="nm-iw-pack-"))
        with mock.patch.object(buildlib, "downloads_dir", return_value=d), mock.patch.object(buildlib, "source_hash", return_value="abc123def456"):
            self.assertIn("هنوز ساخته نشده", CMD.motion_pack_note())
            (d / buildlib.MANIFEST_NAME).write_text(json.dumps({"version": "a10ead76c86c"}), encoding="utf-8")
            note = CMD.motion_pack_note()
            self.assertIn("فرق دارد", note)
            self.assertIn("motion_build --only pack", note)
            self.assertIn("motion_build --only pack", self.run_cmd("--dry-run"))
            (d / buildlib.MANIFEST_NAME).write_text(json.dumps({"version": "abc123def456"}), encoding="utf-8")
            self.assertIn("یکی است", CMD.motion_pack_note())
            self.assertNotIn("motion_build", self.run_cmd("--dry-run", "--kind", "up3d.render"), "فقط وقتی موشن در فهرست است")

    def test_a_failed_motion_studio_render_goes_back_through_its_own_retry(self):
        """آزمون: ناموفقِ باگ که رندرِ «استودیوی موشن» دارد با راهِ دکمهٔ «دوباره» ِ همان صفحه برمی‌گردد: رندر بازنشانی و `tasks.dispatch` صدا زده می‌شود؛
        کارِ ناموفقِ قدیمی در تاریخچه می‌ماند؛ رندرِ ناموفق به‌خاطرِ خطای دیگر دست‌نخورده."""
        from unittest import mock

        from django.contrib.auth import get_user_model

        from apps.motion.models import MotionRender
        from apps.stores.models import Store

        make_node(online=False)                                  # صفِ ماندگار فقط با یک گرهٔ ثبت‌شدهٔ دارای motion_render کار می‌پذیرد
        store = Store.objects.create(owner=get_user_model().objects.create_user("iw-owner", password="x"), name="فروشگاهِ آزمون")
        bug = SV.enqueue_durable("motion.render", {"composition": "Template"}, None, origin="motion", dedupe=False)
        ComputeJob.objects.filter(pk=bug.pk).update(state="FAILED", error="آزمون: You can only pass the `quality` option if `imageFormat` is 'jpeg'.")
        r = MotionRender.objects.create(store=store, state=MotionRender.State.FAILED, job_uid=str(bug.uid), error="You can only pass the `quality` option", progress=0.4)
        keep = MotionRender.objects.create(store=store, state=MotionRender.State.FAILED, job_uid="x" * 32, error="the page crashed")
        with mock.patch("apps.motion.tasks.dispatch") as dispatch:
            out = self.run_cmd("--no-node-command")
        dispatch.assert_called_once()
        self.assertEqual(dispatch.call_args.args[0].pk, r.pk)
        r.refresh_from_db()
        keep.refresh_from_db()
        bug.refresh_from_db()
        self.assertEqual((r.state, r.error, r.job_uid, r.progress), (MotionRender.State.QUEUED, "", "", 0.0))
        self.assertEqual(keep.state, MotionRender.State.FAILED)
        self.assertEqual(bug.state, "FAILED", "کارِ قدیمی در تاریخچه می‌ماند؛ رندر کارِ تازه می‌سازد")
        self.assertIn("به صف برگشت 1، ردشده 0", out)

    def test_no_node_command_flag_and_offline_nodes(self):
        """آزمون: گرهٔ خاموش دستور نمی‌گیرد؛ --no-node-command هم دستوری نمی‌فرستد."""
        n = make_node(online=False, bootstrap=boot("failed"))
        out = self.run_cmd()
        self.assertIn("گره‌های روشنِ دارای مانع: 0", out)
        n.last_seen = timezone.now()
        n.save()
        out = self.run_cmd("--no-node-command")
        self.assertIn("گره‌های روشنِ دارای مانع: 0", out)
        from . import commands as node_commands
        self.assertFalse(node_commands.state(n)["last"])


class SelftestBrandLabels(SimpleTestCase):
    """برچسب و توضیحِ آزمون‌های خودکارِ کارکنان نامِ برند را از «بستهٔ برند» می‌گیرد، نه از متنِ ثابتِ کد (sweep4، بازبینِ menufix2)."""

    FILES = ("chagher_audio", "chagher_content", "design_studio", "ideabank", "inbox_bot", "tts", "up3d")

    def test_brand_title_comes_from_the_pack_and_falls_back_to_a_generic_word(self):
        """آزمون: brand_title نامِ بسته را از PACKS می‌خواند؛ بستهٔ ناشناخته ⇒ «برند»."""
        from apps.stores import brand_packs
        from .selftests.brandword import brand_title

        self.assertEqual(brand_title("chagher"), brand_packs.PACKS["chagher"]["title"])
        self.assertEqual(brand_title("no-such-pack"), "برند")
        self.assertEqual(brand_title("no-such-pack", default="X"), "X")

    def test_registered_labels_and_describe_use_the_pack_title(self):
        """آزمون: برچسب/توضیحِ آزمون‌های چغر در فهرستِ ثبت‌شده همان نامِ بسته را دارد."""
        from apps.stores import brand_packs
        from .selftests import load_all

        REGISTRY = load_all()                                  # ماژول‌های آزمون فقط با load_all ثبت می‌شوند
        title = brand_packs.PACKS["chagher"]["title"]
        self.assertEqual(REGISTRY["chagher_content"].label, "کارهای منتظرِ %s خودشان رها می‌شوند" % title)
        self.assertEqual(REGISTRY["chagher_audio"].label, "صداهای %s خودشان ساخته می‌شوند" % title)
        for key in ("design_deck_ai", "ideabank_ai", "inbox_bot", "tts_moss", "up3d_phone"):
            if key in REGISTRY:
                self.assertIn(title, REGISTRY[key].describe, key)

    def test_no_label_or_describe_keyword_holds_a_literal_brand_name(self):
        """آزمون (نگهبانِ متن): در این هفت فایل هیچ `label=` / `describe=` ی نامِ برند را به‌صورتِ حرفی ندارد؛ باید از BRAND بیاید."""
        import re

        base = Path(__file__).parent / "selftests"
        for name in self.FILES:
            src = (base / (name + ".py")).read_text(encoding="utf-8")
            for m in re.finditer(r"(?:label|describe)=([^\n]*)", src):
                line = m.group(1)
                head = re.match(r'f?"([^"]*)"', line)
                if head:
                    self.assertNotIn("چغر", head.group(1), "%s.py: %s" % (name, line[:90]))
