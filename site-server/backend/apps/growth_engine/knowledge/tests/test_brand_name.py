"""نامِ برنامه در متن‌هایی که به مشتری می‌رسد NMarketing است، نه نامِ قدیمی."""
import importlib
from pathlib import Path

from django.apps import apps as real_apps
from django.conf import settings
from django.test import TestCase

from apps.growth_engine.crawler.models import CrawlMission, OutreachDraft
from apps.growth_engine.crawler.presets import PRESETS
from apps.growth_engine.knowledge.models import KnowledgeItem
from apps.growth_engine.knowledge.services import seed_data
from apps.growth_engine.leads.models import Lead
from apps.growth_engine.outreach.models import MessageTemplate

OLD = "آپ‌مارکت"


class BrandNameTests(TestCase):
    """نامِ قدیمی نه در متنِ آماده هست و نه بعد از مایگریشن در دادهٔ موجود."""

    def test_ready_texts_do_not_use_the_old_name(self):
        """پیش‌تنظیم‌های مشتری‌یاب و دانش و قالب‌های آماده."""
        self.assertNotIn(OLD, repr([p.pitch for p in PRESETS.values()]) + repr([p.description for p in PRESETS.values()]))
        self.assertNotIn(OLD, Path(seed_data.__file__).read_text(encoding="utf-8"))
        for rel in ("apps/cms/models.py", "apps/panel/registry.py", "apps/ai/admin_audio.py"):
            self.assertNotIn(OLD, (Path(settings.BASE_DIR) / rel).read_text(encoding="utf-8"), rel)

    def test_migrations_rename_saved_rows_but_not_what_was_sent(self):
        """ردیف‌های موجود عوض می‌شوند؛ ویرایشِ مالک می‌ماند؛ پیامِ فرستاده‌شده همان که بود."""
        item = KnowledgeItem.objects.create(section="feature", title="NMarketing (آپ‌مارکت) چیست", body="متنِ خودِ مالک، آپ‌مارکت خوب است")
        tpl = MessageTemplate.objects.create(name="ن", body="سلام {business_name}\nما آپ‌مارکت هستیم.")
        mission = CrawlMission.objects.create(name="م", notes="برای آپ‌مارکت")
        lead = Lead.objects.create(business_name="کافه")
        draft = OutreachDraft.objects.create(mission=mission, lead=lead, channel="sms", body="از تیمِ «آپ‌مارکت».")
        sent = OutreachDraft.objects.create(mission=mission, lead=lead, channel="telegram", body="از تیمِ «آپ‌مارکت».", status="sent_manual")
        for name in ("apps.growth_engine.knowledge.migrations.0005_brand_name", "apps.growth_engine.outreach.migrations.0005_brand_name",
                     "apps.growth_engine.crawler.migrations.0002_brand_name", "apps.panel.migrations.0003_brand_name"):
            importlib.import_module(name).rename(real_apps, None)
        for row in (item, tpl, mission, draft, sent):
            row.refresh_from_db()
        self.assertEqual((item.title, item.body), ("NMarketing چیست", "متنِ خودِ مالک، NMarketing خوب است"))
        self.assertEqual(tpl.body, "سلام {business_name}\nما NMarketing هستیم.")
        self.assertEqual((mission.notes, draft.body), ("برای NMarketing", "از تیمِ «NMarketing»."))
        self.assertIn(OLD, sent.body)
