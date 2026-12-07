# -*- coding: utf-8 -*-
"""آزمون‌های «برنامهٔ زمانیِ پردازش» (rules.py + views_rules.py): حالت‌های «همین الان / امشب / فردا شب / تاریخ و ساعت / هر شب /
فقط وقتی بیکار / فقط دستی»، قاعدهٔ فروشگاه بر پیش‌فرض، نگهبانِ گرفتنِ کار (claim)، API، سازگاری با تنظیمِ قدیمیِ دانلود و بلوکِ عامل.
هیچ‌چیز به گره یا اینترنتِ واقعی وصل نمی‌شود؛ زمان‌ها یا ثابت‌اند یا نسبت به «الان»."""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: PureTests، ResolveTests، SaveTests، ClaimGateTests، ApiTests، AgentBlockTests، LegacyTests
# وابسته به: compute.rules، compute.schedule، compute.services، compute.tests_schedule
import importlib
from datetime import datetime, timedelta
from datetime import timezone as dt_tz

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.stores.models import Store

from . import queue as QV
from . import rules, schedule
from . import services as SV
from .models import ComputeJob, ComputeNode, ComputeSettings, ProcessingRule
from .tests_schedule import Base


def tehran(y, mo, d, h, mi=0):
    """لحظهٔ UTC ای که ساعتِ دیواریِ تهران آن لحظه y-mo-d h:mi است."""
    return datetime(y, mo, d, h, mi, tzinfo=dt_tz.utc) - SV.TEHRAN_OFFSET


def mk_store(name):
    """یک فروشگاهِ آزمایشی با مالکِ تازه می‌سازد (Store مالک می‌خواهد)."""
    owner = get_user_model().objects.create_user("own-" + str(Store.objects.count()) + "-" + str(abs(hash(name)) % 10000), "o@x.ir", "pw-12345")
    return Store.objects.create(owner=owner, name=name)


def view(mode, category="render", **kw):
    """یک RuleView ساده برای آزمونِ خالص."""
    base = rules.builtin(category)
    base.mode = mode
    for k, v in kw.items():
        setattr(base, k, v)
    return base


class PureTests(SimpleTestCase):
    """ارزیابیِ خالصِ قاعده‌ها (بدونِ دیتابیس) در لحظه‌های ثابت."""

    AFTERNOON = tehran(2026, 12, 5, 14, 0)
    DEEP_NIGHT = tehran(2026, 12, 6, 3, 0)

    def test_category_of_maps_every_kind_family(self):
        """آزمون: هر خانوادهٔ نوعِ کار به دستهٔ درست می‌رسد و کارهای سیستمی/اتصال بیرون از قاعده‌اند."""
        cases = {"ollama.pull": "download", "node.models": "download", "ollama.chat": "ai_text", "ollama.generate": "ai_text",
                 "voice.tts": "voice", "asr.transcribe": "voice", "video.edit": "video", "edit.render": "video",
                 "comfy.graph": "render", "photo.edit": "render", "motion.render": "render", "up3d.render": "render",
                 "brandchar.render": "render", "multiangle.virtual": "render"}
        for kind, cat in cases.items():
            self.assertEqual(rules.category_of(kind), cat, kind)
        for kind in ("echo", "node.update", "node.bench", "selftest.gpu", "ig.scrape", "crawl.run", "wait.node", ""):
            self.assertIsNone(rules.category_of(kind), kind)

    def test_now_is_always_open_and_manual_and_idle_are_open_with_their_flags(self):
        """آزمون: «همین الان» همیشه باز؛ «دستی» و «بیکار» از نظرِ زمان باز ولی با پرچمِ خودشان."""
        d = rules.evaluate(view("now"), self.AFTERNOON)
        self.assertEqual((d.state, d.open), ("open", True))
        d = rules.evaluate(view("manual", "download"), self.AFTERNOON)
        self.assertEqual((d.state, d.open, d.manual), ("manual", True, True))
        self.assertIn("فقط دستی", d.text)
        d = rules.evaluate(view("idle"), self.AFTERNOON)
        self.assertEqual((d.state, d.open, d.needs_idle), ("idle", True, True))
        self.assertIn("بیکار", d.text)

    def test_nightly_waits_by_day_and_opens_inside_the_night_including_across_midnight(self):
        """آزمون: «هر شب ۲۳ تا ۰۷»: ظهر منتظر (باز می‌شود ۲۳:۰۰ همان روز)، ساعت ۳ بامداد باز (تا ۰۷:۰۰)."""
        rv = view("nightly", night_start="23:00", night_end="07:00")
        d = rules.evaluate(rv, self.AFTERNOON)
        self.assertEqual((d.state, d.open), ("waiting", False))
        self.assertEqual(d.opens_at, tehran(2026, 12, 5, 23, 0))
        self.assertEqual(d.closes_at, tehran(2026, 12, 6, 7, 0))
        self.assertIn("امروز ۲۳:۰۰", d.text)
        d = rules.evaluate(rv, self.DEEP_NIGHT)
        self.assertEqual((d.state, d.open), ("open", True))
        self.assertEqual(d.closes_at, tehran(2026, 12, 6, 7, 0))
        self.assertIn("۰۷:۰۰", d.text)
        self.assertIn("ساعت", d.text)

    def test_night_instance_default_download_night_is_after_midnight(self):
        """آزمون: شبِ ۰۲ تا ۰۷ (پیش‌فرضِ دانلود): ظهرِ امروز ⇒ ۰۲:۰۰ فردا؛ ساعت ۳ بامداد ⇒ همین شبِ در جریان؛ شبِ بعد با skip=1."""
        s, e = rules.night_instance("02:00", "07:00", self.AFTERNOON, 0)
        self.assertEqual((s, e), (tehran(2026, 12, 6, 2, 0), tehran(2026, 12, 6, 7, 0)))
        s, e = rules.night_instance("02:00", "07:00", self.DEEP_NIGHT, 0)
        self.assertEqual((s, e), (tehran(2026, 12, 6, 2, 0), tehran(2026, 12, 6, 7, 0)))
        s, e = rules.night_instance("02:00", "07:00", self.DEEP_NIGHT, 1)
        self.assertEqual(s, tehran(2026, 12, 7, 2, 0))
        self.assertIsNone(rules.night_instance("03:00", "03:00", self.AFTERNOON))

    def test_tonight_and_tomorrow_night_use_the_stored_night_and_fall_back_when_it_is_over(self):
        """آزمون: «امشب/فردا شب» تا شبِ ذخیره‌شده منتظر؛ داخلش باز؛ بعد از آن طبقِ «پس از آن» (هر شب یا همین الان)."""
        start, end = tehran(2026, 12, 5, 23, 0), tehran(2026, 12, 6, 7, 0)
        rv = view("tonight", starts_at=start, ends_at=end)
        d = rules.evaluate(rv, self.AFTERNOON)
        self.assertEqual((d.state, d.opens_at, d.closes_at), ("waiting", start, end))
        self.assertIn("امشب", d.text)
        self.assertEqual(rules.evaluate(rv, self.DEEP_NIGHT).state, "open")
        late = tehran(2026, 12, 6, 12, 0)
        d = rules.evaluate(rv, late)                         # تمام شده ⇒ پس از آن = هر شب (پیش‌فرض)
        self.assertTrue(d.expired)
        self.assertEqual((d.mode, d.state), ("nightly", "waiting"))
        self.assertIn("تمام شد", d.text)
        rv.after = "now"
        d = rules.evaluate(rv, late)
        self.assertEqual((d.mode, d.state, d.expired), ("now", "open", True))
        tomorrow = view("tomorrow_night", starts_at=tehran(2026, 12, 6, 23, 0), ends_at=tehran(2026, 12, 7, 7, 0))
        d = rules.evaluate(tomorrow, self.AFTERNOON)
        self.assertEqual(d.state, "waiting")
        self.assertIn("فردا شب", d.text)
        # دانلود: «پس از آن = فقط دستی» ممکن است؛ برای دسته‌های دیگر به «همین الان» تبدیل می‌شود
        dl = view("tonight", "download", starts_at=start, ends_at=end, after="manual")
        self.assertTrue(rules.evaluate(dl, late).manual)
        other = view("tonight", "voice", starts_at=start, ends_at=end, after="manual")
        self.assertEqual(rules.evaluate(other, late).mode, "now")

    def test_tomorrow_night_just_after_midnight_does_not_say_today(self):
        """آزمون: درست بعد از نیمه‌شب «فردا شب» دیگر «از امروز ۲۳:۰۰» نمی‌گوید؛ می‌گوید ساعتِ ۲۳:۰۰ همین امروز و علتش را؛ بعدازظهر همان جملهٔ «از فردا» می‌ماند."""
        just_after = tehran(2026, 12, 6, 0, 30)
        d = rules.evaluate(view("tomorrow_night"), just_after)
        self.assertEqual((d.state, d.opens_at), ("waiting", tehran(2026, 12, 6, 23, 0)))
        self.assertNotIn("از امروز", d.text)
        self.assertIn("همین امروز", d.text)
        self.assertIn("۲۳:۰۰", d.text)
        self.assertIn("بعد از نیمه‌شب", d.text)
        d = rules.evaluate(view("tomorrow_night"), self.AFTERNOON)
        self.assertIn("از فردا ۲۳:۰۰", d.text)
        self.assertNotIn("همین امروز", d.text)
        d = rules.evaluate(view("tonight"), tehran(2026, 12, 6, 0, 30))                   # «امشب» بعد از نیمه‌شب همان شبِ در جریان است
        self.assertEqual(d.state, "open")

    def test_tonight_without_a_stored_night_is_computed_on_the_fly(self):
        """آزمون: قاعدهٔ «امشب» بی‌شبِ ذخیره‌شده (ساخته‌شده با ORM) خودش شبِ نزدیک را حساب می‌کند."""
        d = rules.evaluate(view("tonight"), self.AFTERNOON)
        self.assertEqual((d.state, d.opens_at), ("waiting", tehran(2026, 12, 5, 23, 0)))
        d = rules.evaluate(view("tomorrow_night"), self.AFTERNOON)
        self.assertEqual(d.opens_at, tehran(2026, 12, 6, 23, 0))

    def test_at_waits_until_the_given_moment_then_is_open_forever(self):
        """آزمون: «تاریخ و ساعتِ مشخص» تا آن لحظه منتظر و بعد از آن همیشه باز."""
        at = tehran(2026, 12, 7, 2, 30)
        rv = view("at", run_at=at)
        d = rules.evaluate(rv, self.AFTERNOON)
        self.assertEqual((d.state, d.opens_at), ("waiting", at))
        self.assertIn("۰۲:۳۰", d.text)
        self.assertEqual(rules.evaluate(rv, tehran(2026, 12, 7, 2, 31)).state, "open")

    def test_clean_validates_with_persian_messages(self):
        """آزمون: اعتبارسنجیِ ورودی: حالتِ ناشناخته، «دستی» برای دسته‌های غیرِدانلود، ساعتِ بد، شروع=پایان، زمانِ گذشته."""
        now = self.AFTERNOON
        for bad, needle in (({"mode": "whenever"}, "انتخاب"), ({"mode": "manual"}, "ممکن نیست"),
                            ({"mode": "nightly", "night_start": "25:00"}, "ساعتِ"), ({"mode": "nightly", "night_start": "03:00", "night_end": "03:00"}, "یکی"),
                            ({"mode": "at", "run_at": "2026-12-01T10:00"}, "گذشته"), ({"mode": "at", "run_at": "نه"}, "تاریخ و ساعت"),
                            ({"mode": "at"}, "بنویسید"), ({"mode": "nightly", "after": "later"}, "بعد از آن")):
            with self.assertRaises(rules.RuleError) as cm:
                rules.clean("voice", bad, now)
            self.assertIn(needle, str(cm.exception.detail[0]), bad)
        with self.assertRaises(rules.RuleError):
            rules.clean("nope", {"mode": "now"}, now)
        ok = rules.clean("download", {"mode": "manual"}, now)
        self.assertEqual((ok["mode"], ok["night_start"], ok["night_end"]), ("manual", "02:00", "07:00"))
        at = rules.clean("voice", {"mode": "at", "run_at": "۲۰۲۶-۱۲-۰۶T۰۲:۳۰"}, now)             # رقمِ فارسی؛ بدونِ منطقه = وقتِ تهران
        self.assertEqual(at["run_at"], tehran(2026, 12, 6, 2, 30))
        tn = rules.clean("render", {"mode": "tonight"}, now)
        self.assertEqual((tn["starts_at"], tn["ends_at"]), (tehran(2026, 12, 5, 23, 0), tehran(2026, 12, 6, 7, 0)))


class ResolveTests(TestCase):
    """قاعدهٔ مؤثر: فروشگاه ⇒ پیش‌فرض ⇒ تنظیمِ قدیمیِ دانلود ⇒ پیش‌فرضِ داخلی."""

    def setUp(self):
        """آماده‌سازی: دو فروشگاه."""
        rules.clear_cache()
        self.s1 = mk_store("فروشگاهِ یک")
        self.s2 = mk_store("فروشگاهِ دو")

    def test_builtin_defaults_download_manual_everything_else_now(self):
        """آزمون: پیش‌فرضِ داخلی: دانلود «فقط دستی»، بقیه «همین الان»."""
        ComputeSettings.objects.all().delete()
        self.assertEqual(rules.effective(None, "download").mode, "manual")
        for cat in ("render", "ai_text", "voice", "video"):
            self.assertEqual(rules.effective(None, cat).mode, "now", cat)
            self.assertEqual(rules.effective(None, cat).source, "builtin")

    def test_fresh_settings_row_defaults_to_manual_downloads(self):
        """آزمون: ردیفِ تنظیماتِ تازه (نصبِ نو) «فقط دستی» است و قاعدهٔ مؤثر از آن می‌آید."""
        ComputeSettings.objects.all().delete()
        self.assertEqual(ComputeSettings.get().download_mode, "manual")
        rv = rules.effective(None, "download")
        self.assertEqual((rv.mode, rv.source), ("manual", "legacy"))

    def test_legacy_settings_still_drive_downloads_until_a_rule_exists(self):
        """آزمون: نصبِ موجود (تنظیمِ now یا بازهٔ واقعی) همان‌طور می‌ماند؛ ردیفِ قاعده که آمد او را می‌چربد."""
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "window", "download_window": "01:00-05:00"})
        rv = rules.effective(None, "download")
        self.assertEqual((rv.mode, rv.window), ("nightly", "01:00-05:00"))
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "now"})
        self.assertEqual(rules.effective(None, "download").mode, "now")
        rules.save_rule("download", {"mode": "manual"})
        self.assertEqual((rules.effective(None, "download").mode, rules.effective(None, "download").source), ("manual", "default"))

    def test_store_rule_beats_default_and_other_stores_follow_the_default(self):
        """آزمون: قاعدهٔ یک فروشگاه فقط برای خودش است؛ فروشگاهِ دیگر از پیش‌فرض می‌گیرد."""
        rules.save_rule("voice", {"mode": "nightly"})
        rules.save_rule("voice", {"mode": "idle"}, store=self.s1)
        self.assertEqual(rules.effective(self.s1.pk, "voice").mode, "idle")
        self.assertEqual(rules.effective(self.s1.pk, "voice").source, "store")
        self.assertEqual(rules.effective(self.s2.pk, "voice").mode, "nightly")
        self.assertEqual(rules.effective(self.s2.pk, "voice").source, "default")
        self.assertEqual(rules.effective(None, "voice").mode, "nightly")
        self.assertTrue(rules.delete_rule("voice", self.s1))
        self.assertEqual(rules.effective(self.s1.pk, "voice").mode, "nightly")
        self.assertFalse(rules.delete_rule("voice", self.s1))

    def test_one_row_per_scope_and_category(self):
        """آزمون: ذخیرهٔ دوباره همان ردیف را به‌روز می‌کند (یکی برای هر فروشگاه+دسته؛ یکی پیش‌فرض برای هر دسته)."""
        rules.save_rule("render", {"mode": "nightly"})
        rules.save_rule("render", {"mode": "idle"})
        rules.save_rule("render", {"mode": "now"}, store=self.s1)
        rules.save_rule("render", {"mode": "idle"}, store=self.s1)
        self.assertEqual(ProcessingRule.objects.filter(category="render").count(), 2)

    def test_saving_the_download_default_mirrors_the_legacy_setting(self):
        """آزمون: ذخیرهٔ پیش‌فرضِ دانلود، ComputeSettings را هم هم‌گام می‌کند (manual / now / window)."""
        rules.save_rule("download", {"mode": "manual"})
        self.assertEqual(ComputeSettings.get().download_mode, "manual")
        rules.save_rule("download", {"mode": "now"})
        self.assertEqual(ComputeSettings.get().download_mode, "now")
        rules.save_rule("download", {"mode": "nightly", "night_start": "01:30", "night_end": "05:00"})
        cfg = ComputeSettings.get()
        self.assertEqual((cfg.download_mode, cfg.download_window), ("window", "01:30-05:00"))
        rules.save_rule("download", {"mode": "tomorrow_night"})
        self.assertEqual(ComputeSettings.get().download_mode, "window")


class ClaimGateTests(Base):
    """نگهبانِ `claim()`: کارِ دسته‌ی بسته به گره نمی‌رسد؛ معافیت‌ها؛ «فقط وقتی بیکار»."""

    def setUp(self):
        """آماده‌سازی: گرهٔ آنلاین با همهٔ توانایی‌ها و فروشگاهی برای آزمونِ دامنه."""
        super().setUp()
        rules.clear_cache()
        ComputeSettings.objects.update_or_create(pk=1, defaults={"auto_update": False, "auto_selftest": False, "nightly_selftest": False})
        self.node = ComputeNode.objects.create(
            name="gate-1", enabled=True, last_seen=timezone.now(),
            capabilities={"agent": "2.6", "voice": True, "ollama": True, "comfyui": True, "video": True, "photo": True})
        self.store = mk_store("فروشگاهِ آزمون")

    def job(self, kind, **kw):
        """کارِ تازه در صف (بی‌نیازِ آنلاین‌بودنِ گره)."""
        kw.setdefault("origin", "panel")
        return SV.enqueue(kind, {"n": ComputeJob.objects.count()}, dedupe=False, require_online=False, **kw)

    def rule_row(self, category, mode, **kw):
        """قاعدهٔ پیش‌فرض را مستقیم در دیتابیس می‌گذارد (بی‌اعتبارسنجی) تا زمان‌های نسبی بسازیم."""
        return ProcessingRule.objects.update_or_create(store=kw.pop("store", None), category=category, defaults={"mode": mode, **kw})[0]

    def test_a_waiting_category_is_not_claimed_but_others_are(self):
        """آزمون: «صدا: تا ۲ ساعت دیگر» ⇒ voice.tts گرفته نمی‌شود ولی comfy.graph (دسته‌ای که «همین الان» است) گرفته می‌شود."""
        now = timezone.now()
        self.rule_row("voice", "at", run_at=now + timedelta(hours=2))
        voice = self.job("voice.tts")
        render = self.job("comfy.graph")
        got = SV.claim(self.node)
        self.assertEqual(got.pk, render.pk)
        self.assertIsNone(SV.claim(self.node), "کارِ صدا باید منتظر بماند")
        voice.refresh_from_db()
        self.assertEqual(voice.state, "QUEUED")
        self.rule_row("voice", "at", run_at=now - timedelta(minutes=1))               # زمانش رسید ⇒ باز
        self.assertEqual(SV.claim(self.node).pk, voice.pk)

    def test_tonight_rule_holds_until_the_night_and_lets_the_job_in_during_it(self):
        """آزمون: قاعدهٔ «امشب» با شبِ ذخیره‌شده: پیش از شب بسته، درونِ شب باز، و بعد از شب طبقِ «پس از آن»."""
        now = timezone.now()
        row = self.rule_row("video", "tonight", starts_at=now + timedelta(hours=3), ends_at=now + timedelta(hours=10), after="nightly")
        self.job("video.edit")
        self.assertIsNone(SV.claim(self.node))
        row.starts_at, row.ends_at = now - timedelta(hours=1), now + timedelta(hours=6)
        row.save()
        self.assertEqual(SV.claim(self.node).kind, "video.edit")

    def test_released_jobs_and_system_jobs_ignore_the_rules(self):
        """آزمون: کارِ آزادشده (released_at) و کارِ سیستمی (آزمونِ خودکار) از قاعده معاف‌اند."""
        self.rule_row("voice", "at", run_at=timezone.now() + timedelta(hours=5))
        held = self.job("voice.tts")
        self.assertIsNone(SV.claim(self.node))
        ComputeJob.objects.filter(pk=held.pk).update(released_at=timezone.now())
        self.assertEqual(SV.claim(self.node).pk, held.pk)
        system = self.job("voice.tts", origin="selftest")
        self.assertEqual(SV.claim(self.node).pk, system.pk)

    def test_store_override_applies_only_to_that_store(self):
        """آزمون: بازنویسیِ فروشگاه: کارِ آن فروشگاه می‌ماند، کارِ بی‌فروشگاه/فروشگاهِ دیگر (پیش‌فرض: همین الان) می‌رود؛ و برعکس."""
        later = timezone.now() + timedelta(hours=4)
        self.rule_row("ai_text", "at", run_at=later, store=self.store)
        mine = self.job("ollama.generate", store=self.store)
        other = self.job("ollama.generate")
        self.assertEqual(SV.claim(self.node).pk, other.pk)
        self.assertIsNone(SV.claim(self.node))
        ComputeJob.objects.filter(pk=mine.pk).update(released_at=timezone.now())
        self.assertEqual(SV.claim(self.node).pk, mine.pk)
        # پیش‌فرضِ بسته + بازنویسیِ بازِ یک فروشگاه
        self.rule_row("ai_text", "at", run_at=later)
        self.rule_row("ai_text", "now", store=self.store)
        a = self.job("ollama.generate", store=self.store)
        b = self.job("ollama.generate")
        self.assertEqual(SV.claim(self.node).pk, a.pk)
        self.assertIsNone(SV.claim(self.node))
        b.refresh_from_db()
        self.assertEqual(b.state, "QUEUED")

    def test_idle_rule_waits_while_the_node_is_busy_and_goes_last_when_it_is_free(self):
        """آزمون: «فقط وقتی بیکار»: گرهٔ مشغول کار را نمی‌گیرد؛ بی‌کار که شد می‌گیرد، آن هم بعد از کارهای دیگر."""
        self.rule_row("ai_text", "idle")
        text = self.job("ollama.generate")
        busy = ComputeJob.objects.create(kind="voice.tts", state=ComputeJob.State.RUNNING, node=self.node, payload={}, origin="panel")
        self.assertIsNone(SV.claim(self.node))
        busy.state = ComputeJob.State.COMPLETED
        busy.save()
        render = self.job("comfy.graph")
        first = SV.claim(self.node)
        self.assertEqual(first.pk, render.pk, "کارِ «بیکار» پشتِ کارهای دیگر می‌آید")
        first.state = ComputeJob.State.COMPLETED
        first.save()
        self.assertEqual(SV.claim(self.node).pk, text.pk)

    def test_manual_and_idle_downloads_are_not_held_by_the_time_gate(self):
        """آزمون: «فقط دستی» برای دانلودی که کاربر زد مانع نیست (دانلودِ دستی همان لحظه شروع می‌شود)."""
        self.rule_row("download", "manual")
        self.node.capabilities = {**self.node.capabilities, "ollama_pull": True}
        self.node.save()
        pull = SV.enqueue("ollama.pull", {"tag": "x"}, dedupe=False, require_online=False, origin="ai_models", node=self.node.name)
        self.assertEqual(SV.claim(self.node).pk, pull.pk)

    def test_queue_listing_says_why_a_job_waits(self):
        """آزمون: صفِ پردازش دلیلِ «منتظرِ برنامهٔ زمانی» را با متنِ «چه می‌شود و کِی» نشان می‌دهد."""
        self.rule_row("voice", "at", run_at=timezone.now() + timedelta(hours=3))
        self.job("voice.tts")
        row = QV.listing("waiting")["jobs"][0]
        self.assertEqual(row["wait_reason"], "rule")
        self.assertIn("منتظرِ برنامهٔ زمانیِ پردازش", row["status_text"])

    def test_release_frees_only_the_held_jobs_of_the_category(self):
        """آزمون: «الان اجرا کن» فقط کارهای منتظرِ قاعدهٔ همان دسته را آزاد می‌کند و قاعده عوض نمی‌شود."""
        self.rule_row("voice", "at", run_at=timezone.now() + timedelta(hours=3))
        v = self.job("voice.tts")
        r = self.job("comfy.graph")
        self.assertEqual(rules.release("voice"), 1)
        v.refresh_from_db()
        r.refresh_from_db()
        self.assertIsNotNone(v.released_at)
        self.assertIsNone(r.released_at)
        self.assertEqual(ProcessingRule.objects.get(category="voice").mode, "at")
        self.assertEqual(rules.release("voice"), 0)
        with self.assertRaises(rules.RuleError):
            rules.release("nope")

    def test_a_broken_rule_never_blocks_claiming(self):
        """آزمون: قاعدهٔ خراب (حالتِ ناشناخته در دیتابیس) به پیش‌فرضِ داخلی برمی‌گردد و گرفتنِ کار را نمی‌بندد."""
        self.rule_row("voice", "garbage")
        job = self.job("voice.tts")
        self.assertEqual(SV.claim(self.node).pk, job.pk)


class ApiTests(Base):
    """API ِ «برنامهٔ زمانیِ پردازش»: دسترسی، گزارش، ذخیره، پیش‌نمایش، آزادسازی و تنظیمِ قدیمی."""

    def setUp(self):
        """آماده‌سازی: کاربرِ عادی و یک فروشگاه."""
        super().setUp()
        rules.clear_cache()
        self.user = get_user_model().objects.create_user("plain", "p@x.ir", "pw-12345")
        self.plain = APIClient()
        self.plain.force_authenticate(self.user)
        self.store = mk_store("فروشگاهِ API")

    def test_everything_is_staff_only(self):
        """آزمون: همهٔ مسیرها فقط برای کارکنان؛ کاربرِ عادی ۴۰۳ می‌گیرد."""
        for method, url, body in (("get", "/api/v1/compute/schedule/", None), ("put", "/api/v1/compute/schedule/rules/", {"category": "voice", "mode": "now"}),
                                  ("delete", "/api/v1/compute/schedule/rules/?category=voice", None),
                                  ("post", "/api/v1/compute/schedule/preview/", {"category": "voice", "mode": "now"}),
                                  ("post", "/api/v1/compute/schedule/release/", {"category": "voice"})):
            r = getattr(self.plain, method)(url, body, format="json") if body is not None else getattr(self.plain, method)(url)
            self.assertEqual(r.status_code, 403, url)
        self.assertIn(APIClient().get("/api/v1/compute/schedule/").status_code, (401, 403))

    def test_report_lists_the_five_categories_with_decisions_and_modes(self):
        """آزمون: گزارش ۵ دسته با قاعده و «چه می‌شود»، فهرستِ حالت‌ها، فروشگاه‌ها و گره‌ها دارد؛ دانلود به‌طورِ پیش‌فرض «فقط دستی» است."""
        r = self.api.get("/api/v1/compute/schedule/")
        self.assertEqual(r.status_code, 200, r.content)
        keys = [c["key"] for c in r.data["categories"]]
        self.assertEqual(keys, ["download", "render", "ai_text", "voice", "video"])
        dl = r.data["categories"][0]
        self.assertEqual((dl["rule"]["mode"], dl["decision"]["state"]), ("manual", "manual"))
        self.assertIn("manual", dl["modes"])
        self.assertNotIn("manual", r.data["categories"][1]["modes"])
        self.assertEqual(r.data["categories"][1]["decision"]["state"], "open")
        self.assertEqual({m["key"] for m in r.data["modes"]}, set(rules.MODES))
        self.assertIn(self.store.pk, [s["id"] for s in r.data["stores"]])
        self.assertIsNone(r.data["scope"]["store_id"])

    def test_put_saves_a_rule_and_the_report_shows_the_next_run(self):
        """آزمون: ذخیرهٔ «فردا شب» ⇒ ۲۰۰، تصمیمِ «منتظر» با لحظهٔ بازشدن؛ و ردیفِ دیتابیس با نامِ کاربر."""
        r = self.api.put("/api/v1/compute/schedule/rules/", {"category": "video", "mode": "tomorrow_night", "night_start": "22:00", "night_end": "06:00"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        video = next(c for c in r.data["categories"] if c["key"] == "video")
        self.assertEqual((video["rule"]["mode"], video["rule"]["source"]), ("tomorrow_night", "default"))
        self.assertEqual(video["decision"]["state"], "waiting")
        self.assertTrue(video["decision"]["opens_at"])
        self.assertIn("فردا شب", video["decision"]["text"])
        row = ProcessingRule.objects.get(category="video", store__isnull=True)
        self.assertEqual((row.mode, row.night_start, row.updated_by), ("tomorrow_night", "22:00", "sched-admin"))
        self.assertIsNotNone(row.starts_at)
        self.assertEqual([u["category"] for u in r.data["upcoming"]], ["video"])

    def test_put_for_a_store_and_delete_goes_back_to_the_default(self):
        """آزمون: قاعدهٔ فروشگاه ذخیره و با DELETE برداشته می‌شود؛ پیش‌فرضِ سراسری دست نمی‌خورد."""
        self.api.put("/api/v1/compute/schedule/rules/", {"category": "voice", "mode": "nightly"}, format="json")
        r = self.api.put("/api/v1/compute/schedule/rules/", {"store": self.store.pk, "category": "voice", "mode": "idle"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        voice = next(c for c in r.data["categories"] if c["key"] == "voice")
        self.assertEqual((voice["rule"]["mode"], voice["rule"]["source"], r.data["scope"]["store_name"]), ("idle", "store", self.store.name))
        d = self.api.delete(f"/api/v1/compute/schedule/rules/?store={self.store.pk}&category=voice")
        self.assertEqual(d.status_code, 200, d.content)
        voice = next(c for c in d.data["categories"] if c["key"] == "voice")
        self.assertEqual((voice["rule"]["mode"], voice["rule"]["source"]), ("nightly", "default"))
        self.assertEqual(ProcessingRule.objects.filter(category="voice").count(), 1)
        self.assertEqual(self.api.get(f"/api/v1/compute/schedule/?store={self.store.pk}").data["scope"]["store_id"], self.store.pk)

    def test_bad_input_is_a_400_with_a_persian_message(self):
        """آزمون: ورودیِ بد ۴۰۰ با پیامِ فارسی (حالت، ساعت، فروشگاهِ ناموجود، «دستی» برای رندر) و چیزی ذخیره نمی‌شود."""
        for body in ({"category": "voice", "mode": "later"}, {"category": "render", "mode": "manual"},
                     {"category": "voice", "mode": "nightly", "night_start": "7"}, {"category": "voice", "mode": "at", "run_at": "2020-01-01T00:00"},
                     {"category": "voice", "mode": "now", "store": 987654}, {"category": "nope", "mode": "now"}):
            r = self.api.put("/api/v1/compute/schedule/rules/", body, format="json")
            self.assertEqual(r.status_code, 400, body)
            self.assertRegex(str(r.content.decode("utf-8")), "[؀-ۿ]", body)
        self.assertEqual(ProcessingRule.objects.count(), 0)

    def test_preview_does_not_save(self):
        """آزمون: پیش‌نمایش «اگر ذخیره کنید چه می‌شود» جمله و لحظهٔ بازشدن می‌دهد ولی چیزی ذخیره نمی‌کند."""
        r = self.api.post("/api/v1/compute/schedule/preview/", {"category": "render", "mode": "nightly", "night_start": "23:00", "night_end": "07:00"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["rule"]["mode"], "nightly")
        self.assertIn("هر شب بین ۲۳:۰۰ تا ۰۷:۰۰", r.data["decision"]["text"])
        self.assertEqual(ProcessingRule.objects.count(), 0)
        self.assertEqual(self.api.post("/api/v1/compute/schedule/preview/", {"category": "render", "mode": "manual"}, format="json").status_code, 400)

    def test_release_endpoint_frees_waiting_jobs(self):
        """آزمون: «الان اجرا کن» تعدادِ کارهای آزادشده را با پیامِ فارسی می‌دهد؛ و شمارِ «منتظرِ برنامه» در گزارش صفر می‌شود."""
        ProcessingRule.objects.create(category="voice", mode="at", run_at=timezone.now() + timedelta(hours=4))
        SV.enqueue("voice.tts", {"t": 1}, dedupe=False, require_online=False, origin="panel")
        rep = self.api.get("/api/v1/compute/schedule/").data
        self.assertEqual(next(c for c in rep["categories"] if c["key"] == "voice")["held"], 1)
        r = self.api.post("/api/v1/compute/schedule/release/", {"category": "voice"}, format="json")
        self.assertEqual((r.status_code, r.data["released"]), (200, 1))
        self.assertIn("آزاد شد", r.data["message"])
        rep = self.api.get("/api/v1/compute/schedule/").data
        self.assertEqual(next(c for c in rep["categories"] if c["key"] == "voice")["held"], 0)
        again = self.api.post("/api/v1/compute/schedule/release/", {"category": "voice"}, format="json")
        self.assertEqual(again.data["released"], 0)
        self.assertEqual(self.api.post("/api/v1/compute/schedule/release/", {"category": "x"}, format="json").status_code, 400)

    def test_startup_and_old_tonight_routes_serve_the_same_report_and_platform_progress_is_untouched(self):
        """آزمون: گزارشِ «پیشرفتِ روشن‌شدنِ سرور» هم با مسیرِ تازهٔ startup و هم با مسیرِ قدیمیِ tonight جواب می‌دهد؛ و
        `/compute/progress/` همچنان «پیشرفتِ کلیِ صف» (views_platform، کلیدِ kinds) است — مسیرِ تازه آن را نپوشانده."""
        a = self.api.get("/api/v1/compute/startup/")
        b = self.api.get("/api/v1/compute/tonight/")
        self.assertEqual((a.status_code, b.status_code), (200, 200))
        self.assertEqual(set(a.data), set(b.data))
        plat = self.api.get("/api/v1/compute/progress/")
        self.assertEqual(plat.status_code, 200)
        self.assertIn("kinds", plat.json())
        self.assertNotIn("steps", plat.json())
        self.assertEqual(self.plain.get("/api/v1/compute/startup/").status_code, 403)
        self.assertEqual(self.api.post("/api/v1/compute/startup/retry/", {"what": "rm -rf"}, format="json").status_code, 400)


class LegacyTests(Base):
    """سازگاری: تنظیمِ قدیمیِ «زمانِ دانلودها»، برنامه‌ریزیِ هنگامِ ثبتِ دانلود و آزادسازیِ انتخابِ صریح."""

    def setUp(self):
        """آماده‌سازی."""
        super().setUp()
        rules.clear_cache()

    def test_legacy_settings_api_accepts_manual_and_reports_the_rule(self):
        """آزمون: POST /compute/settings/ با download_mode=manual ⇒ پذیرفته؛ GET هم حالت و جملهٔ قاعده را می‌دهد؛ مقدارِ بد رد می‌شود."""
        r = self.api.post("/api/v1/compute/settings/", {"download_mode": "manual"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["download_mode"], "manual")
        self.assertEqual(r.data["download_rule"]["mode"], "manual")
        self.assertIn("فقط دستی", r.data["download_rule"]["text"])
        self.assertEqual(self.api.post("/api/v1/compute/settings/", {"download_mode": "later"}, format="json").status_code, 400)
        # ردیفِ قاعده که باشد، تنظیمِ قدیمی آن را هم به‌روز می‌کند
        rules.save_rule("download", {"mode": "tonight"})
        r = self.api.post("/api/v1/compute/settings/", {"download_mode": "now"}, format="json")
        self.assertEqual(r.data["download_rule"]["mode"], "now")
        self.assertEqual(ProcessingRule.objects.get(category="download").mode, "now")

    def test_default_when_follows_the_download_rule(self):
        """آزمون: «طبقِ تنظیم» (when پیش‌فرض) از قاعدهٔ دانلود: دستی/الان ⇒ آزاد؛ هر شب ⇒ بازه؛ فردا شب ⇒ شروع + بازه؛ تاریخ ⇒ شروع."""
        now = timezone.now()
        rules.save_rule("download", {"mode": "manual"})
        self.assertEqual(schedule.schedule_from_when(None, None, now), {"not_before": None, "window": ""})
        rules.save_rule("download", {"mode": "nightly", "night_start": "01:00", "night_end": "05:00"})
        self.assertEqual(schedule.schedule_from_when({"mode": "default"}, None, now), {"not_before": None, "window": "01:00-05:00"})
        rules.save_rule("download", {"mode": "tomorrow_night", "night_start": "01:00", "night_end": "05:00"})
        got = schedule.schedule_from_when(None, None, now)
        self.assertEqual(got["window"], "01:00-05:00")
        self.assertGreater(got["not_before"], now)
        self.assertEqual(SV.tehran_now(got["not_before"]).hour, 1)
        at = now + timedelta(days=2)
        rules.save_rule("download", {"mode": "at", "run_at": at.isoformat()})
        got = schedule.schedule_from_when(None, None, now)
        self.assertEqual((got["window"], got["not_before"]), ("", at))
        # «الان»ِ صریح همیشه آزاد است، هر قاعده‌ای باشد
        self.assertEqual(schedule.schedule_from_when({"mode": "now"}, None, now), {"not_before": None, "window": ""})

    def test_explicit_now_in_a_pull_releases_the_job_from_the_rules(self):
        """آزمون: دانلودِ مدل با «الان»ِ صریح زیرِ قاعدهٔ «فردا شب» هم همان لحظه گرفته می‌شود؛ بدونِ when منتظرِ شب می‌ماند."""
        rules.save_rule("download", {"mode": "tomorrow_night"})
        node = self.pull_node()
        r = self.pull()                                                    # طبقِ قاعده ⇒ منتظرِ فردا شب
        self.assertEqual(r.status_code, 200, r.content)
        job = ComputeJob.objects.get(kind="ollama.pull")
        self.assertIsNone(job.released_at)
        self.assertGreater(job.not_before, timezone.now())
        self.assertIsNone(SV.claim(node))
        r = self.pull(when={"mode": "now"})                                # «الان» روی همان دانلودِ منتظر
        job.refresh_from_db()
        self.assertIsNotNone(job.released_at)
        self.assertEqual(SV.claim(node).pk, job.pk)
        # دوباره «طبقِ قاعده» ⇒ از نو زیرِ قاعده
        ComputeJob.objects.filter(pk=job.pk).update(state="QUEUED", node=None)
        self.pull(when={"mode": "default"})
        job.refresh_from_db()
        self.assertIsNone(job.released_at)

    def test_explicit_now_for_voice_models_is_released(self):
        """آزمون: دانلودِ مدلِ صدا با when=now از قاعده آزاد است؛ بدونِ when نه."""
        rules.save_rule("download", {"mode": "tonight"})
        node = self.voice_node()
        url = f"/api/v1/compute/nodes/{node.pk}/models/download/"
        r = self.api.post(url, {"packages": ["moss-tts"]}, format="json")
        self.assertEqual(r.status_code, 202, r.content)
        self.assertIsNone(ComputeJob.objects.get(kind="node.models").released_at)
        ComputeJob.objects.all().delete()
        self.api.post(url, {"packages": ["moss-tts"], "when": {"mode": "now"}}, format="json")
        self.assertIsNotNone(ComputeJob.objects.get(kind="node.models").released_at)

    def test_the_old_04_00_workaround_becomes_manual_and_other_settings_stay(self):
        """آزمون: مایگریشن: «بازهٔ ۰۴:۰۰-۰۴:۰۱» (میان‌بُرِ «دانلودِ خودکار نشود») ⇒ حالتِ واقعیِ manual؛ now و بازهٔ واقعی دست نمی‌خورد."""
        mig = importlib.import_module("apps.compute.migrations.0010_processing_rules")
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "window", "download_window": "04:00-04:01"})
        mig.workaround_to_manual(django_apps, None)
        self.assertEqual(ComputeSettings.get().download_mode, "manual")
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "window", "download_window": "01:00-05:00"})
        mig.workaround_to_manual(django_apps, None)
        self.assertEqual((ComputeSettings.get().download_mode, ComputeSettings.get().download_window), ("window", "01:00-05:00"))
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "now"})
        mig.workaround_to_manual(django_apps, None)
        self.assertEqual(ComputeSettings.get().download_mode, "now")


    def test_the_workaround_window_is_reset_to_the_normal_night_window(self):
        """آزمون: مایگریشن 0011: بازهٔ «04:00-04:01» (هر حالتی) ⇒ بازهٔ شبانهٔ عادیِ «02:00-07:00»؛ حالتِ «window» همان میان‌بُر بود ⇒ manual؛ هر تنظیمِ دیگر دست‌نخورده."""
        mig = importlib.import_module("apps.compute.migrations.0011_reset_workaround_window")
        self.assertEqual(mig.NORMAL_WINDOW, "02:00-07:00")
        self.assertEqual(mig.NORMAL_WINDOW, schedule.DEFAULT_WINDOW)
        self.assertEqual(mig.WORKAROUND_WINDOW, schedule.NEVER_WINDOW)
        # حالتِ پس از مایگریشنِ ۰۰۱۰ (manual) ولی بازهٔ میان‌بُر هنوز مانده
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "manual", "download_window": "04:00-04:01"})
        mig.reset_workaround_window(django_apps, None)
        self.assertEqual((ComputeSettings.get().download_mode, ComputeSettings.get().download_window), ("manual", "02:00-07:00"))
        # هنوز «window» با همان بازه ⇒ معنای میان‌بُر («خودکار نشود») می‌ماند: manual
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "window", "download_window": "04:00-04:01"})
        mig.reset_workaround_window(django_apps, None)
        self.assertEqual((ComputeSettings.get().download_mode, ComputeSettings.get().download_window), ("manual", "02:00-07:00"))
        # حالتِ «now» با همان بازه: فقط بازه عوض می‌شود
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "now", "download_window": "04:00-04:01"})
        mig.reset_workaround_window(django_apps, None)
        self.assertEqual((ComputeSettings.get().download_mode, ComputeSettings.get().download_window), ("now", "02:00-07:00"))
        # بازهٔ واقعی و حالتِ دیگر دست نمی‌خورد
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "window", "download_window": "01:00-05:00"})
        mig.reset_workaround_window(django_apps, None)
        self.assertEqual((ComputeSettings.get().download_mode, ComputeSettings.get().download_window), ("window", "01:00-05:00"))
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "manual", "download_window": "02:00-07:00"})
        mig.reset_workaround_window(django_apps, None)
        self.assertEqual((ComputeSettings.get().download_mode, ComputeSettings.get().download_window), ("manual", "02:00-07:00"))

    def test_after_the_reset_the_night_choice_prefills_a_real_window(self):
        """آزمون: بعد از بازنشانی، قاعدهٔ پیش‌فرضِ دانلود (از تنظیمِ قدیمی) بازهٔ شبانهٔ واقعی دارد، نه یک‌دقیقه‌ای؛ و heartbeat برای عاملِ قدیمی همچنان بازهٔ بسته می‌فرستد."""
        mig = importlib.import_module("apps.compute.migrations.0011_reset_workaround_window")
        ComputeSettings.objects.update_or_create(pk=1, defaults={"download_mode": "manual", "download_window": "04:00-04:01"})
        mig.reset_workaround_window(django_apps, None)
        rules.clear_cache()
        legacy = rules.effective(None, "download")
        self.assertEqual((legacy.mode, legacy.night_start, legacy.night_end), ("manual", "02:00", "07:00"))
        b = schedule.control_block()
        self.assertEqual((b["mode"], b["window"], b["manual"], b["allowed"]), ("window", schedule.NEVER_WINDOW, True, False))


class AgentBlockTests(Base):
    """آنچه با heartbeat به عاملِ گره می‌رود: سازگار با عاملِ قدیمی، و «allowed/manual» برای عاملِ جدید."""

    def setUp(self):
        """آماده‌سازی."""
        super().setUp()
        rules.clear_cache()
        ComputeSettings.objects.update_or_create(pk=1, defaults={"auto_selftest": False})

    def block(self):
        """بلوکِ downloads همان‌طور که heartbeat می‌فرستد."""
        return schedule.control_block()

    def test_default_is_manual_old_agents_get_a_closed_window_new_agents_get_the_flags(self):
        """آزمون: پیش‌فرضِ تازه «دستی»: mode=window با بازهٔ بسته (برای عاملِ قدیمی) + manual=True و allowed=False (برای عاملِ جدید)."""
        ComputeSettings.objects.all().delete()
        b = self.block()
        self.assertEqual((b["mode"], b["window"], b["manual"], b["allowed"]), ("window", schedule.NEVER_WINDOW, True, False))
        self.assertEqual(b["tz_offset_min"], 210)
        self.assertIn("server_time", b)

    def test_now_and_nightly_blocks(self):
        """آزمون: «همین الان» ⇒ mode=now و allowed؛ «هر شب» ⇒ بازهٔ واقعی (عامل خودش ساعت را نگه می‌دارد)."""
        rules.save_rule("download", {"mode": "now"})
        b = self.block()
        self.assertEqual((b["mode"], b["allowed"], b["manual"]), ("now", True, False))
        rules.save_rule("download", {"mode": "nightly", "night_start": "01:30", "night_end": "06:00"})
        b = self.block()
        self.assertEqual((b["mode"], b["window"], b["allowed"]), ("window", "01:30-06:00", True))

    def test_tomorrow_night_is_closed_until_the_night_then_gives_the_real_window(self):
        """آزمون: «فردا شب» پیش از شب: بسته (allowed=False + next_open)؛ وسطِ شب: بازهٔ شب با allowed=True."""
        row = rules.save_rule("download", {"mode": "tomorrow_night"})
        b = self.block()
        self.assertEqual((b["mode"], b["window"], b["allowed"]), ("window", schedule.NEVER_WINDOW, False))
        self.assertTrue(b["next_open"])
        now = timezone.now()
        ProcessingRule.objects.filter(pk=row.pk).update(starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=2))
        rules.clear_cache()
        b = self.block()
        self.assertEqual((b["mode"], b["allowed"], b["window"]), ("window", True, "02:00-07:00"))

    def test_legacy_cfg_argument_keeps_the_old_shape_and_supports_manual(self):
        """آزمون: control_block با cfg صریح همان شکلِ قدیمی را می‌دهد و «manual» را هم می‌فهمد."""
        from .tests_schedule import Cfg

        b = schedule.control_block(Cfg("window", "01:30-06:00"))
        self.assertEqual((b["mode"], b["window"], b["allowed"]), ("window", "01:30-06:00", True))
        b = schedule.control_block(Cfg("manual"))
        self.assertEqual((b["mode"], b["window"], b["allowed"], b["manual"]), ("window", schedule.NEVER_WINDOW, False, True))

    def test_auto_model_downloads_pause_when_manual_and_resume_otherwise(self):
        """آزمون: heartbeat برای عامل «دانلودِ خودکارِ مدل‌ها» را خاموش می‌کند وقتی دانلود «دستی» یا منتظرِ شب است؛ «هر شب» و «الان» را نه."""
        from . import api as compute_api

        node = ComputeNode.objects.create(name="hb-1", enabled=True, last_seen=timezone.now(), capabilities={"agent": "2.6"})
        rules.save_rule("download", {"mode": "manual"})
        out = compute_api._control(node)
        self.assertFalse(out["models_auto"]["enabled"])
        self.assertTrue(out["models_auto"]["paused_by_schedule"])
        self.assertIn("packages", out["models_auto"])
        rules.save_rule("download", {"mode": "now"})
        self.assertNotEqual(compute_api._control(node)["models_auto"].get("paused_by_schedule"), True)
        rules.save_rule("download", {"mode": "nightly"})
        self.assertNotEqual(compute_api._control(node)["models_auto"].get("paused_by_schedule"), True)
        rules.save_rule("download", {"mode": "tomorrow_night"})
        self.assertTrue(compute_api._control(node)["models_auto"]["paused_by_schedule"])

    def test_readiness_row_describes_the_download_rule(self):
        """آزمون: ردیفِ «زمانِ دانلود» در آمادگی، قاعدهٔ مؤثر را می‌گوید (دستی ⇒ info با متنِ «فقط دستی»؛ الان ⇒ ok)."""
        from . import readiness

        ComputeSettings.objects.all().delete()
        row = readiness.download_rows()[0]
        self.assertEqual(row["state"], "info")
        self.assertIn("فقط دستی", row["detail"])
        rules.save_rule("download", {"mode": "now"})
        self.assertEqual(readiness.download_rows()[0]["state"], "ok")
