# -*- coding: utf-8 -*-
"""آزمونِ فرمانِ `insight_clean_review_rows`: فقط ردیف‌های آزمونِ بازبین (utm_campaign=rvreview1203 و رویدادهای /sites/rvtest/) پاک می‌شوند.

داده ساختگی است. پیش‌فرضِ فرمان dry-run است؛ با --apply پاک می‌کند؛ دوباره‌اجراپذیر؛ بازدیدکنندهٔ واقعی و بازدیدکنندهٔ دارای کاربر دست‌نخورده می‌ماند.
"""
from __future__ import annotations

from io import StringIO

from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.utils import timezone

from .management.commands.insight_clean_review_rows import run
from .tests_base import InsightCase

CAMP = "rvreview1203"


class CleanReviewRowsTests(InsightCase):
    """ساختِ چند بازدیدکنندهٔ آزمون + چند بازدیدکنندهٔ واقعی و سنجشِ دقیقِ آنچه پاک می‌شود."""

    def setUp(self):
        """منبعِ کمپینِ آزمون و منبعِ واقعی؛ دو بازدیدکنندهٔ آزمون (هر کدام نشست/رویداد/نمونهٔ سرعت/ضبط)، یک بازدیدکنندهٔ واقعی با یک رویدادِ /sites/rvtest/ و یکی دیگر."""
        super().setUp()
        from nm_insight.models import Event, Page, PerfSample, ReplayChunk, Session, Source, Visitor

        self.M = dict(Event=Event, Page=Page, PerfSample=PerfSample, ReplayChunk=ReplayChunk, Session=Session, Source=Source, Visitor=Visitor)
        self.test_src = Source.objects.create(key="k-test", channel="other", utm_campaign=CAMP)
        self.real_src = Source.objects.create(key="k-real", channel="instagram", utm_campaign="eid-offer")
        now = timezone.now()
        self.test_visitors = []
        for i in range(2):
            v = Visitor.objects.create(vid=f"test-v{i}", first_source=self.test_src, last_source=self.test_src, events_count=2)
            s = Session.objects.create(sid=f"test-s{i}", visitor=v, source=self.test_src)
            for j in range(2):
                Event.objects.create(visitor=v, session=s, type="pageview", path="/pricing", ts=now)
            PerfSample.objects.create(session=s, path="/pricing")
            ReplayChunk.objects.create(session=s, seq=1, data=b"{}", n_events=1, size=2)
            self.test_visitors.append(v)
        self.real = Visitor.objects.create(vid="real-v", first_source=self.real_src, last_source=self.real_src, events_count=3, pageviews_count=3)
        rs = Session.objects.create(sid="real-s", visitor=self.real, source=self.real_src, events_count=3, pageviews=3)
        Event.objects.create(visitor=self.real, session=rs, type="pageview", path="/shop", ts=now)
        Event.objects.create(visitor=self.real, session=rs, type="pageview", path="/pricing", ts=now)
        Event.objects.create(visitor=self.real, session=rs, type="pageview", path="/sites/rvtest/", ts=now)  # فقط همین رویداد باید برود
        # ردیف‌های «صفحهٔ سایت»: مسیرِ آزمونِ بی‌رویداد (باید برود)، مسیرِ آزمونی که نمونهٔ سرعتِ واقعی دارد (باید بماند) و صفحهٔ واقعی (باید بماند)
        self.page_test = Page.objects.create(path="/sites/rvtest/", views_count=2)
        self.page_busy = Page.objects.create(path="/sites/rvtest/busy/", views_count=1)
        self.page_real = Page.objects.create(path="/shop", views_count=9)
        PerfSample.objects.create(session=rs, path="/sites/rvtest/busy/", page=self.page_busy)
        user = User.objects.create_user("signed-in")
        self.with_user = Visitor.objects.create(vid="test-user", first_source=self.test_src, last_source=self.test_src, user_id=user.pk)

    def counts(self):
        """شمارِ ردیف‌های مهم برای مقایسهٔ پیش و پس."""
        M = self.M
        return {k: M[k].objects.count() for k in ("Visitor", "Session", "Event", "PerfSample", "ReplayChunk", "Source", "Page")}

    def test_dry_run_changes_nothing(self):
        """بدونِ --apply هیچ ردیفی کم نمی‌شود ولی شمارشِ درست چاپ می‌شود."""
        before = self.counts()
        out = StringIO()
        call_command("insight_clean_review_rows", stdout=out)
        self.assertEqual(self.counts(), before)
        text = out.getvalue()
        self.assertIn("dry-run", text)
        self.assertIn("بازدیدکننده", text)
        got = run(CAMP, "/sites/rvtest/")
        self.assertEqual((got["visitors"], got["sessions"], got["events"], got["perf"], got["replay"], got["kept_users"]), (2, 2, 5, 2, 2, 1))
        self.assertEqual(got["pages"], 1)  # فقط «/sites/rvtest/»؛ «busy» هنوز نمونهٔ سرعتِ واقعی دارد

    def test_apply_removes_only_review_rows(self):
        """--apply: ۲ بازدیدکنندهٔ آزمون با همهٔ وابسته‌هایشان و رویدادِ /sites/rvtest/ی بازدیدکنندهٔ واقعی می‌رود؛ بازدیدکنندهٔ واقعی، دارای کاربر و منبعِ واقعی می‌ماند و شمارنده‌ها درست می‌شوند."""
        M = self.M
        out = StringIO()
        call_command("insight_clean_review_rows", "--apply", stdout=out)
        self.assertEqual(M["Visitor"].objects.filter(vid__startswith="test-v").count(), 0)
        self.assertEqual(M["Session"].objects.filter(sid__startswith="test-s").count(), 0)
        self.assertEqual(M["PerfSample"].objects.count(), 1)  # فقط نمونهٔ سرعتِ نشستِ واقعی می‌ماند
        self.assertEqual(M["ReplayChunk"].objects.count(), 0)
        self.assertTrue(M["Visitor"].objects.filter(vid="real-v").exists())
        self.assertTrue(M["Visitor"].objects.filter(vid="test-user").exists())  # کاربرِ واردشده دست‌نخورده
        self.assertEqual(sorted(M["Event"].objects.values_list("path", flat=True)), ["/pricing", "/shop"])
        real = M["Visitor"].objects.get(vid="real-v")
        self.assertEqual((real.events_count, real.pageviews_count), (2, 2))
        self.assertEqual(M["Session"].objects.get(sid="real-s").events_count, 2)
        # ردیفِ «صفحهٔ سایت»ِ بی‌رویدادِ آزمون رفت (بازبینِ دورِ ششم)؛ صفحه‌ای که هنوز نمونهٔ سرعت دارد و صفحهٔ واقعی ماند
        self.assertEqual(sorted(M["Page"].objects.values_list("path", flat=True)), ["/shop", "/sites/rvtest/busy/"])
        # منبعِ آزمون هنوز به بازدیدکنندهٔ دارای کاربر وصل است ⇒ می‌ماند؛ منبعِ واقعی همیشه می‌ماند
        self.assertEqual(sorted(M["Source"].objects.values_list("key", flat=True)), ["k-real", "k-test"])

    def test_source_removed_when_unused_and_rerun_is_zero(self):
        """وقتی هیچ‌چیز به منبعِ آزمون وصل نیست آن هم می‌رود؛ اجرای دوباره صفر است."""
        M = self.M
        M["Visitor"].objects.filter(vid="test-user").delete()
        call_command("insight_clean_review_rows", "--apply", stdout=StringIO())
        self.assertFalse(M["Source"].objects.filter(key="k-test").exists())
        self.assertTrue(M["Source"].objects.filter(key="k-real").exists())
        again = run(CAMP, "/sites/rvtest/", apply=True)
        self.assertEqual((again["visitors"], again["sessions"], again["events"], again["sources"], again["pages"]), (0, 0, 0, 0, 0))

    def test_guards(self):
        """پیشوندِ کوتاه/نامعتبر یا کمپینِ خالی رد می‌شود (تا چیزِ بی‌ربط پاک نشود)."""
        for args in (["--path-prefix", "/"], ["--path-prefix", "sites"], ["--campaign", " "]):
            with self.assertRaises(CommandError):
                call_command("insight_clean_review_rows", *args, stdout=StringIO())
