"""ژستِ دوبعدیِ عروسک از حرکتِ کتابخانه («lib:<slug>@<t>») و اتصال به موتورِ ماسکوت/شخصیتِ برند: نامِ معتبر، قراردادِ زاویه‌ها،
حلقه، نشت‌نکردنِ مالِ خصوصی، و اینکه ژست‌های دستیِ قدیمی دست‌نخورده می‌مانند."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: PuppetRefTests، MascotEngineHookTests، NaturalPoseOptionsTests
# وابسته به: motionlib.puppet، mascot.engine.stage، mascot.engine.poses، brandchar.engine.figure
from __future__ import annotations

from apps.mascot.engine import poses, stage

from . import ingest, puppet
from .core import fixtures
from .models import MotionClip
from .tests_support import Base


class PuppetRefTests(Base):
    """«lib:» ⇒ ژستِ عروسک."""

    def setUp(self):
        """کَش را پاک می‌کند."""
        super().setUp()
        puppet.clear_cache()

    def test_parse_and_validity(self):
        """قالبِ ref، حدّ‌ها و ناموجود."""
        self.assertEqual(puppet.parse_ref("lib:nm_wave_hello@0.9"), ("nm_wave_hello", 0.9))
        self.assertEqual(puppet.parse_ref("lib:nm_wave_hello"), ("nm_wave_hello", 0.0))
        for bad in ("wave", "lib:", "lib:../x", "lib:A@1", "lib:nm_wave_hello@-1", "lib:nm_wave_hello@abc", None, 5):
            self.assertIsNone(puppet.parse_ref(bad), bad)
        self.assertTrue(puppet.valid_ref("lib:nm_wave_hello@1.2"))
        self.assertFalse(puppet.valid_ref("lib:nope@1"))

    def test_pose_follows_motion_in_time(self):
        """سلام: در ابتدا بازو پایین، در اوجِ سلام بازو بالا (زاویهٔ منفیِ بزرگ)؛ قطعه‌های ماسکوت کامل‌اند."""
        p0 = puppet.pose_for_ref("lib:nm_wave_hello@0")
        p1 = puppet.pose_for_ref("lib:nm_wave_hello@1.3")
        self.assertTrue({"body", "head", "arm_l", "arm_r", "forearm_r", "leg_l", "shin_r"} <= set(p0))
        self.assertGreater(p0["arm_r"]["rot"], -60)
        self.assertLess(p1["arm_r"]["rot"], -100)
        self.assertIn("dy", p1["body"])

    def test_loop_wraps_and_oneshot_clamps(self):
        """حلقه‌ای: t بزرگ می‌پیچد؛ تک‌باره: در آخر می‌ماند."""
        a = puppet.pose_for_ref("lib:nm_idle_neutral@0.5")
        b = puppet.pose_for_ref("lib:nm_idle_neutral@6.5")        # مدت ۶ ثانیه ⇒ همان لحظه
        self.assertEqual(a["head"]["rot"], b["head"]["rot"])
        end = puppet.pose_for_ref("lib:nm_wave_hello@99")
        self.assertEqual(end, puppet.pose_for_ref("lib:nm_wave_hello@98"))

    def test_private_clips_never_leak_into_brand_engine(self):
        """کلیپِ خصوصیِ فروشگاه از راهِ lib: قابلِ دسترس نیست."""
        r = ingest.ingest_motion(fixtures.make_bvh(nframes=40).encode(), "mine.bvh", store=self.store, user=self.owner, name="خصوصی")
        slug = r["clips"][0].slug
        self.assertFalse(puppet.valid_ref("lib:%s@0" % slug))
        MotionClip.objects.filter(slug=slug).update(visibility="global")
        puppet.clear_cache()
        self.assertTrue(puppet.valid_ref("lib:%s@0" % slug))

    def test_keyframes_for_video(self):
        """ژست‌های یک حرکت با نرخِ دلخواه برای ویدیو."""
        k = puppet.keyframes_for("nm_wave_hello", fps=10)
        self.assertGreater(len(k), 25)
        self.assertAlmostEqual(k[1]["t"] - k[0]["t"], 0.1, places=3)
        self.assertEqual(puppet.keyframes_for("nope"), [])


class MascotEngineHookTests(Base):
    """موتورِ ماسکوت «lib:» را می‌فهمد و ژست‌های قدیمی همان می‌مانند."""

    def setUp(self):
        """کَش را پاک می‌کند."""
        super().setUp()
        puppet.clear_cache()

    def test_legacy_poses_unchanged(self):
        """ژست‌های دستی: همان مقدارها و همان اعتبارسنجی؛ نامِ ناشناخته ⇒ stand."""
        self.assertEqual(stage.pose_of("wave"), "wave")
        self.assertEqual(stage.pose_of("zzz"), "stand")
        self.assertEqual(stage.pose_of(None), "stand")
        self.assertEqual(stage.pose_tuples("wave")["arm_r"][2], poses.POSES["wave"]["arm_r"]["rot"])
        self.assertEqual(len(poses.POSES), 29)

    def test_lib_ref_through_stage(self):
        """pose_of/pose_tuples برای «lib:» ژستِ طبیعی می‌دهند؛ ref ناموجود ⇒ stand."""
        ref = "lib:nm_wave_hello@1.3"
        self.assertEqual(stage.pose_of(ref), ref)
        t = stage.pose_tuples(ref)
        self.assertLess(t["arm_r"][2], -100)
        self.assertEqual(len(t["arm_r"]), 5)
        self.assertEqual(stage.pose_of("lib:nope@1"), "stand")
        self.assertEqual(stage.pose_tuples("lib:nope@1"), stage.pose_tuples("stand"))

    def test_poses_valid_helper_used_by_services(self):
        """poses.valid: دستی ✓، lib: موجود ✓، lib: ناموجود ✗، چیزِ دیگر ✗ (اعتبارسنجیِ خدمتِ ماسکوت/شخصیتِ برند از همین می‌آید)."""
        self.assertTrue(poses.valid("wave"))
        self.assertTrue(poses.valid("lib:nm_wave_hello@1.3"))
        for bad in ("lib:zzz@1", "zzz", None, 5, "lib:"):
            self.assertFalse(poses.valid(bad), bad)

    def test_brandchar_figure_accepts_lib_pose(self):
        """رندرِ شخصیتِ برند (figure._pose_tuples) هم با «lib:» کار می‌کند."""
        from apps.brandchar.engine import figure
        out = figure._pose_tuples("lib:nm_wave_hello@1.3", 1.0, "flat")
        self.assertIn("arm_r", out)


class NaturalPoseOptionsTests(Base):
    """«ژستِ طبیعی» از کتابخانهٔ حرکت در انتخابگرِ ژستِ ماسکوت و شخصیتِ برند (puppet.natural_options و options_public)."""

    def setUp(self):
        """کَش را پاک می‌کند."""
        super().setUp()
        puppet.clear_cache()

    def test_options_are_valid_lib_refs_with_licence(self):
        """هر گزینه «lib:<حرکت>@<ثانیه>» ِ معتبر است، برچسبِ natural و مجوز دارد؛ سقفِ تعداد رعایت می‌شود."""
        opts = puppet.natural_options()
        self.assertTrue(opts)
        for o in opts:
            self.assertTrue(o["key"].startswith("lib:"), o)
            self.assertTrue(poses.valid(o["key"]), o["key"])
            self.assertEqual(o["tags"], ["natural"])
            self.assertTrue(o["licence"])
        self.assertLessEqual(len(puppet.natural_options(limit=2)), 2)
        cats = [o["category"] for o in opts]
        n = len(set(cats))
        self.assertEqual(len(set(cats[:n])), n, "از هر دسته به نوبت (نخستین دورِ انتخاب تکراری ندارد)")

    def test_peak_time_picks_expressive_moment(self):
        """لحظهٔ گویا در «سلام» دستِ بالا را می‌گیرد؛ حرکتِ ناموجود ⇒ ۰."""
        t = puppet.peak_time("nm_wave_hello")
        self.assertGreater(t, 0.3)
        self.assertLess(puppet.pose_for_ref("lib:nm_wave_hello@%.1f" % t)["arm_r"]["rot"], -60)
        self.assertEqual(puppet.peak_time("nope"), 0.0)

    def test_mascot_and_brandchar_options_include_natural(self):
        """گزینه‌های ماسکوت و شخصیتِ برند: ژست‌های دستی سرِ جایشان + دستهٔ «حرکتِ طبیعی» با کلیدهای lib:."""
        from apps.brandchar import services as BS
        from apps.mascot import services as MS
        for o in (MS.options_public(), BS.options_public()):
            keys = [p["key"] for p in o["poses"]]
            self.assertEqual(keys[:len(poses.POSES)], list(poses.POSES))
            self.assertTrue(any(k.startswith("lib:") for k in keys))
            tag = [t for t in o["pose_tags"] if t["key"] == "natural"]
            self.assertEqual(len(tag), 1)
            self.assertTrue(set(tag[0]["poses"]) <= set(keys))

    def test_empty_library_changes_nothing(self):
        """کتابخانهٔ خالی ⇒ همان ۲۹ ژستِ دستی و بی دستهٔ natural (رفتارِ قدیم)."""
        from apps.mascot import services as MS
        MotionClip.objects.all().delete()
        puppet.clear_cache()
        o = MS.options_public()
        self.assertEqual(len(o["poses"]), len(poses.POSES))
        self.assertFalse(any(t["key"] == "natural" for t in o["pose_tags"]))

    def test_label_for_ref(self):
        """برچسبِ فارسی: نامِ حرکت + «حرکتِ طبیعی»؛ دستی‌ها همان؛ ناموجود ⇒ خودِ ref."""
        self.assertIn("حرکتِ طبیعی", poses.label_fa("lib:nm_wave_hello@1.0"))
        self.assertEqual(poses.label_fa("wave"), poses.POSE_LABELS["wave"][0])
        self.assertEqual(poses.label_fa("lib:nope@1"), "lib:nope@1")
