"""شناختِ کسب‌وکار پیش از پیام (موردِ ۶ِ ایده‌های جامانده)؛ مدل و شبکه جایگزین شده‌اند."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest import mock

from apps.growth_engine.knowledge.models import LeadResearch
from apps.growth_engine.knowledge.services import ai, context, research, versions, writer

from .test_writer import ROUTE, Base, answer

SITE = "<html><head><title>رها</title><script>var x=1</script></head><body><h1>مانتو و شومیزِ دست‌دوز</h1><p>ارسال به همهٔ ایران</p></body></html>"
GOOD = {
    "what": "مانتو و شومیزِ دست‌دوز می‌فروشد.", "customers": "خانم‌هایی که لباسِ دست‌دوز می‌خواهند.",
    "needs": [{"text": "عکس و ویدیوی مدلِ تازه برای هر لباس", "refs": ["F5"]}, {"text": "نیازِ بی‌مدرک", "refs": []}, {"text": "فروشِ ۴۰ درصد بیشتر", "refs": ["F1"]}],
    "opener": "مانتوهای دست‌دوزتان را در سایت دیدم.", "unsure": ["آیا عکاس دارید؟"],
}


class ResearchTests(Base):
    """مجموعه آزمون‌های «ResearchTests»"""

    def setUp(self):
        """صفحهٔ سایت جایگزین می‌شود"""
        super().setUp()
        self.page = SimpleNamespace(ok=True, text=SITE)
        fetcher = SimpleNamespace(get_page=mock.Mock(side_effect=lambda url: self.page))
        self.fetch = fetcher.get_page
        patcher = mock.patch.object(research, "_fetcher", return_value=nullcontext(fetcher))
        patcher.start()
        self.addCleanup(patcher.stop)

    def ensure(self, payload=GOOD, **kw):
        """تابعِ کمکی: ساختنِ شناخت با پاسخِ جایگزین"""
        with mock.patch.object(ai, "complete_json", return_value=(payload, ROUTE)) as self.fake:
            return research.ensure(self.lead, **kw)

    def test_only_what_has_evidence_is_kept(self):
        """آزمون: نیازِ بی‌مدرک و عددِ ساختگی دور ریخته می‌شود و متنِ سایت به مدل می‌رسد"""
        row = self.ensure()
        self.assertEqual([n["text"] for n in row.data["needs"]], ["عکس و ویدیوی مدلِ تازه برای هر لباس"])
        prompt = self.fake.call_args.args[1]
        self.assertIn("شومیزِ دست‌دوز", prompt)
        self.assertNotIn("var x", prompt)

    def test_it_is_made_once_and_again_only_when_the_facts_change(self):
        """آزمون: یک بار ساخته می‌شود؛ با عوض شدنِ واقعیت‌ها دوباره"""
        self.ensure()
        self.ensure()
        self.fake.assert_not_called()
        self.lead.category = "زیورآلات"
        self.lead.save()
        self.ensure()
        self.fake.assert_called_once()

    def test_too_little_is_known_and_no_story_is_made(self):
        """آزمون: از نام و شهر داستان ساخته نمی‌شود"""
        with mock.patch.object(context, "lead_facts", return_value=[context.Fact("F1", "نام", "رها", "lead")]):
            self.assertIsNone(self.ensure())
        self.fake.assert_not_called()

    def test_the_writer_gets_it_and_a_dead_model_or_site_never_stops_the_message(self):
        """آزمون: شناخت به نویسنده می‌رسد؛ سایتِ خاموش یا مدلِ بی‌جواب مانعِ پیام نیست"""
        version, _ = versions.request_version(self.item, self.staff, "")
        with mock.patch.object(ai, "complete_json", side_effect=[(GOOD, ROUTE), (answer(evidence_references=["R1"]), ROUTE)]) as fake:
            writer.run(version.pk)
        version.refresh_from_db()
        self.assertEqual((version.status, version.evidence[0]["ref"]), ("proposed", "R1"))
        self.assertIn("نیازِ احتمالی", fake.call_args.args[1])
        shown = self.client.get(f"/api/v1/growth/outreach/campaigns/{self.campaign.pk}/items/{self.item.pk}/versions/").json()["research"]
        self.assertEqual(shown["needs"][0]["because"], ["توضیحاتِ ثبت‌شده"])
        LeadResearch.objects.all().delete()
        self.page = SimpleNamespace(ok=False, text="")
        version, _ = versions.request_version(self.item, self.staff, "")
        with mock.patch.object(ai, "complete_json", side_effect=[ai.AiUnavailable("خاموش"), (answer(), ROUTE)]):
            writer.run(version.pk)
        version.refresh_from_db()
        self.assertEqual(version.status, "proposed")
