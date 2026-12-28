"""نرخِ تبدیل و لیدهای بی‌جواب (موردِ ۷ِ ایده‌های جامانده)."""
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from apps.growth_engine.analytics import conversion
from apps.growth_engine.compliance.services import suppression
from apps.growth_engine.core.testing import client_for, make_staff
from apps.growth_engine.crawler.services import pipeline
from apps.growth_engine.leads.models import Lead
from apps.growth_engine.outreach.models import Campaign, ItemStatus, OutreachItem
from apps.growth_engine.outreach.services import campaigns
from apps.growth_engine.outreach.tests.helpers import configure, make_lead, make_template


class ConversionTests(TestCase):
    """مجموعه آزمون‌های «ConversionTests»"""

    def setUp(self):
        """یک کمپینِ دستیِ واتساپ و یک کمپینِ دایرکت"""
        configure()
        self.staff = make_staff()
        self.n = 0

    def sent(self, channel, status, count=1, item_status=ItemStatus.MANUAL_SENT):
        """تابعِ کمکی: ``count`` لید که روی ``channel`` پیام گرفته‌اند و حالا در ``status`` هستند"""
        self.n += 1
        campaign = campaigns.create_campaign(name=f"k{self.n}", template=make_template(f"t{self.n}"), mode=Campaign.Mode.MANUAL, channel=channel, user=self.staff)
        leads = [make_lead(f"c{self.n}-{i}.ir", instagram=f"https://www.instagram.com/shop{self.n}x{i}/") for i in range(count)]
        items = campaigns.add_leads(campaign, [lead.pk for lead in leads]).added
        self.assertEqual(len(items), count)
        OutreachItem.objects.filter(pk__in=[i.pk for i in items]).update(status=item_status)
        Lead.objects.filter(pk__in=[lead.pk for lead in leads]).update(status=status)
        return leads

    def test_the_counts_and_rates_are_plain_counts(self):
        """آزمون: شمارش‌ها درست، «نه» هم جواب است، و کانالِ بهتر بالاتر می‌آید"""
        self.sent("whatsapp", "contacted", 8)
        self.sent("whatsapp", "not_interested", 1)
        self.sent("whatsapp", "won", 1)
        self.sent("instagram", "contacted", 6)
        self.sent("instagram", "interested", 4)
        make_lead("untouched.ir")                                    # پیام نگرفته
        Lead.objects.filter(pk=make_lead("lost-before.ir").pk).update(status="lost")   # پیش از هر پیام از دست رفته: در مخرج نیست
        out = conversion.summary()
        self.assertEqual({k: out["total"][k] for k in ("contacted", "replied", "interested", "won")}, {"contacted": 20, "replied": 6, "interested": 5, "won": 1})
        self.assertEqual((out["total"]["reply_rate"], out["total"]["win_rate"]), (30, 5))
        self.assertEqual([(c["key"], c["reply_rate"]) for c in out["by_channel"]], [("instagram", 40), ("whatsapp", 20)])
        self.assertEqual(out["by_channel"][0]["label"], "دایرکتِ اینستاگرام")

    def test_a_small_sample_has_no_percentage_and_a_failed_send_is_not_a_contact(self):
        """آزمون: نمونهٔ کوچک درصد ندارد؛ ارسالِ ناموفق پیام حساب نمی‌شود"""
        self.sent("whatsapp", "won", 2)
        self.sent("whatsapp", "new", 1, item_status=ItemStatus.FAILED)
        out = conversion.summary()["total"]
        self.assertEqual((out["contacted"], out["won"], out["win_rate"]), (2, 2, None))

    def test_the_dashboard_carries_it_and_the_roadmap_no_longer_promises_it(self):
        """آزمون: داشبورد نرخِ تبدیل را می‌دهد و دیگر «در دستِ ساخت» نمی‌گوید"""
        data = client_for(self.staff).get("/api/v1/growth/dashboard/").json()
        self.assertEqual(data["conversion"]["total"]["contacted"], 0)
        self.assertEqual(data["extra"]["finder"]["silent"], 0)
        self.assertNotIn("pipeline", [c["key"] for c in data["coming_soon"]])


class SilentLeadTests(ConversionTests):
    """لیدی که پیام گرفته و خبری نشده، خودش در فهرستِ پیگیری می‌آید."""

    test_the_counts_and_rates_are_plain_counts = test_a_small_sample_has_no_percentage_and_a_failed_send_is_not_a_contact = None
    test_the_dashboard_carries_it_and_the_roadmap_no_longer_promises_it = None

    def later(self, days):
        """تابعِ کمکی: ساعتِ برنامه ``days`` روز جلو"""
        return mock.patch.object(pipeline.timezone, "now", return_value=timezone.now() + timedelta(days=days))

    def test_a_lead_shows_up_after_three_quiet_days_and_leaves_with_a_reminder(self):
        """آزمون: سه روز سکوت ⇒ در فهرست؛ یادآور یا تغییرِ وضعیت ⇒ بیرون"""
        a, b = self.sent("whatsapp", "contacted", 2)
        self.assertEqual(pipeline.reminders(when="silent")["items"], [])
        with self.later(4):
            out = pipeline.reminders(when="silent")
            self.assertEqual({i["lead_id"] for i in out["items"]}, {a.pk, b.pk})
            self.assertEqual((out["counts"]["silent"], out["items"][0]["id"]), (2, None))
            self.assertIn("4 روز", out["items"][0]["note"])
        pipeline.add_reminder(a, {"in_days": 3}, self.staff)
        Lead.objects.filter(pk=b.pk).update(status="replied")
        with self.later(4):
            self.assertEqual(pipeline.reminders(when="silent")["items"], [])

    def test_a_do_not_contact_lead_is_never_suggested(self):
        """آزمون: لیدِ «تماس نگیر» هرگز برای پیگیری پیشنهاد نمی‌شود"""
        (lead,) = self.sent("whatsapp", "contacted", 1)
        with self.later(9), mock.patch.object(suppression, "suppressed_lead_ids", return_value={lead.pk}):
            self.assertEqual(pipeline.reminders(when="silent")["items"], [])
