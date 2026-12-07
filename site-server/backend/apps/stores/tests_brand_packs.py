# -*- coding: utf-8 -*-
"""آزمون‌های «بستهٔ برند» (stores/brand_packs.py، ۱۴۰۵/۰۹/۱۶): رفتارِ ویژهٔ یک برند با تنظیمِ ذخیره‌شدهٔ فروشگاه انتخاب می‌شود، نه با نامِ فروشگاه.

شامل: خودِ ماژول و مایگریشنِ ۰۰۱۴، نمونهٔ آمادهٔ استودیوی طراحی، واقعیت‌های شخصیتِ برند، جمله‌های ماسکوت، صفحهٔ خودِ فروشگاه در ترندیاب،
هشدارِ شعار در کپشن، پیش‌تنظیمِ مشتری‌یاب، آزمون‌های سرورِ پردازش، و اینکه هیچ کدِ عمومی نامِ فروشگاه را نمی‌خواند."""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: BrandPackTests، NoNameSniffingTests
# وابسته به: stores.brand_packs، stores.models، stores.migrations.0014_store_brand_pack، design_studio، brandchar.persona، mascot.engine.copy_guard، igtrends.seeds،
# content.caption_guard، growth_engine.crawler.presets
import importlib
import re
from pathlib import Path
from types import SimpleNamespace

from django.apps import apps as django_apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from . import brand_packs
from .models import Store


def mk(name, pack=""):
    """یک فروشگاهِ آزمایشی با مالکِ تازه (و بستهٔ برندِ دلخواه) می‌سازد."""
    owner = get_user_model().objects.create_user("bp-%d" % (Store.objects.count() + 1), "o@x.ir", "pw-12345")
    return Store.objects.create(owner=owner, name=name, brand_pack=pack)


class BrandPackTests(TestCase):
    """رفتارِ بسته‌ها: فقط تنظیمِ ذخیره‌شده، نه نام."""

    def test_module_helpers(self):
        """آزمون: pack_key/has_pack/pack_info برای بسته‌ی شناخته‌شده، ناشناخته و خالی (و رشته یا None)."""
        a, b, c = mk("چغر", "chagher"), mk("چغر", ""), mk("x", "unknown-pack")
        self.assertEqual(brand_packs.pack_key(a), "chagher")
        self.assertTrue(brand_packs.has_pack(a, "chagher"))
        self.assertEqual(brand_packs.pack_key(b), "")                       # نامِ «چغر» به‌تنهایی بسته نمی‌دهد
        self.assertFalse(brand_packs.has_pack(b, "chagher"))
        self.assertEqual(brand_packs.pack_key(c), "")                       # بستهٔ ناشناخته نادیده است
        self.assertEqual(brand_packs.pack_key(None), "")
        self.assertEqual(brand_packs.pack_key("چغر"), "")
        self.assertEqual(brand_packs.pack_info(b), {})
        self.assertEqual(brand_packs.pack_info(a)["slogan"], "با چغر چغر تر شو")
        self.assertEqual(list(brand_packs.stores_with_pack("chagher")), [a])
        self.assertEqual(list(brand_packs.stores_with_pack("nope")), [])

    def test_the_migration_gives_the_pack_to_existing_chagher_stores_only(self):
        """آزمون: مایگریشنِ 0014 فقط به فروشگاه‌های موجودِ دارای «چغر/chagher» در نام (و بدونِ تنظیم) بسته می‌دهد؛ بقیه و فروشگاهِ دارای تنظیمِ دستی را دست نمی‌زند."""
        mig = importlib.import_module("apps.stores.migrations.0014_store_brand_pack")
        a, b, c, d = mk("چغر"), mk("Chagher Fitness"), mk("فروشگاه نمونه"), mk("چغر دوم", "other")
        mig.seed_pack(django_apps, None)
        for s in (a, b, c, d):
            s.refresh_from_db()
        self.assertEqual((a.brand_pack, b.brand_pack, c.brand_pack, d.brand_pack), ("chagher", "chagher", "", "other"))

    def test_design_sample_info_is_data_for_the_panel(self):
        """آزمون: توضیحِ «نمونهٔ آماده» از بسته می‌آید (برچسب با نامِ فروشگاه از دیتابیس)؛ فروشگاهِ بی‌بسته ⇒ None."""
        info = brand_packs.design_sample_info(mk("فروشگاه الف", "chagher"))
        self.assertEqual(info["pack"], "chagher")
        self.assertEqual(info["label"], "نمونهٔ آمادهٔ فروشگاه الف")
        self.assertIn("فروشگاه الف", info["note"])
        self.assertIsNone(brand_packs.design_sample_info(mk("چغر")))

    def test_design_create_sample_follows_the_pack_not_the_name(self):
        """آزمون: create_sample فقط برای فروشگاهِ دارای بسته مسیرِ ویژه را می‌رود، حتی اگر نامش چغر باشد یا نباشد."""
        from unittest import mock

        from apps.design_studio import chagher, services

        with mock.patch.object(chagher, "ensure_drafts", return_value={"created": {"x": True}}) as special:
            services.create_sample(mk("هر نامِ دیگر", "chagher"), None)
            self.assertEqual(special.call_count, 1)
            with mock.patch.object(services, "create_doc", side_effect=services.DesignError("x")):
                out = services.create_sample(mk("چغر"), None)
            self.assertEqual(special.call_count, 1, "نامِ «چغر» بدونِ بسته مسیرِ ویژه را نمی‌رود")
            self.assertIn("errors", out)

    def test_design_overview_exposes_the_sample_info(self):
        """آزمون: GET نمای کلیِ استودیو برای فروشگاهِ دارای بسته `sample` می‌دهد و بدونِ بسته null — رابطِ کاربری دیگر نامِ فروشگاه را نمی‌خواند."""
        from rest_framework.test import APIClient

        a = mk("فروشگاه الف", "chagher")
        c = APIClient()
        c.force_authenticate(a.owner)
        r = c.get("/api/v1/stores/%d/design/" % a.pk)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["sample"]["pack"], "chagher")
        b = mk("چغر")
        c.force_authenticate(b.owner)
        self.assertIsNone(c.get("/api/v1/stores/%d/design/" % b.pk).json()["sample"])

    def test_brand_facts_lines_and_instagram_page_follow_the_pack(self):
        """آزمون: واقعیت‌های شخصیتِ برند، جمله‌های تأییدشدهٔ ماسکوت و صفحهٔ خودِ فروشگاه در ترندیاب فقط برای فروشگاهِ دارای بسته‌اند."""
        from apps.brandchar import persona
        from apps.igtrends import seeds
        from apps.igtrends.models import IgSeed
        from apps.mascot.engine import copy_guard

        a, b = mk("هر نام", "chagher"), mk("چغر")
        self.assertIsNotNone(persona.facts_for(a))
        self.assertIsNone(persona.facts_for(b))
        self.assertEqual(persona.draft(a)["origin"], "facts")
        self.assertNotEqual(persona.draft(b)["origin"], "facts")
        self.assertEqual(copy_guard.suggested_lines(a)[0]["source"].startswith("brand-facts"), True)
        self.assertTrue(all(r["source"] == "generic" for r in copy_guard.suggested_lines(b)))
        self.assertTrue(seeds.looks_like_fitness(a))
        self.assertFalse(seeds.looks_like_fitness(b))                       # «چغر» دیگر کلیدواژهٔ حوزه نیست
        seeds.apply_defaults(a)
        self.assertTrue(IgSeed.objects.filter(store=a, kind=IgSeed.Kind.ACCOUNT, value="cheg_her").exists())
        seeds.apply_defaults(b, force=True)
        self.assertFalse(IgSeed.objects.filter(store=b, value="cheg_her").exists())

    def test_caption_slogan_warning_comes_from_the_pack(self):
        """آزمون: هشدارِ «چغرتر» چسبیده فقط وقتی داده می‌شود که بستهٔ برندِ فروشگاه شعار و شکلِ غلطش را داده باشد."""
        from apps.content import caption_guard

        cap = SimpleNamespace(short_text="", medium_text="", long_text="با چغر، چغرتر شو", cta="", hashtags=[])
        codes = lambda brand: [w["code"] for w in caption_guard.check(cap, [], None, brand)]  # noqa: E731
        self.assertIn("slogan_spelling", codes(brand_packs.pack_info(mk("x", "chagher"))))
        self.assertNotIn("slogan_spelling", codes(None))
        self.assertNotIn("slogan_spelling", codes({}))

    def test_preset_store_is_resolved_from_the_pack(self):
        """آزمون: پیش‌تنظیمِ مشتری‌یاب شناسهٔ ثابتی ندارد؛ فروشگاهش از «بستهٔ برند» پیدا می‌شود (نبود ⇒ None)."""
        from apps.growth_engine.crawler import presets

        p = presets.PRESETS["chagher_gyms_tehran"]
        self.assertIsNone(p.store_id)
        self.assertIsNone(p.resolved_store_id())
        a = mk("هر نام", "chagher")
        self.assertEqual(p.resolved_store_id(), a.pk)
        self.assertEqual({x["key"]: x["store_id"] for x in presets.preset_listing()}["chagher_gyms_tehran"], a.pk)
        self.assertIsNone(presets.PRESETS["cafes_isfahan"].resolved_store_id())


class NoNameSniffingTests(SimpleTestCase):
    """کدِ عمومی نامِ فروشگاه را نمی‌خواند: هیچ شرطی روی «چغر» یا شناسهٔ ثابتِ فروشگاه نیست."""

    #: الگوهای «نامِ فروشگاه را بخوان»: «چغر» in store.name · store.name == «چغر» · name__contains=«چغر» · .name.includes(«چغر») · store_id=34
    SNIFF = re.compile(
        r"""["']چغر["']\s*in\s+[\w.()]*name|["']chagher["']\s*in\s+[\w.()]*name|[\w.]*name[\w.()]*\s*[=!]=\s*["']چغر|"""
        r"""name__i?contains\s*=\s*["']چغر|filter\(name\s*=\s*["']چغر|\.name\.includes\(["']چغر|(store_id|STORE_ID)\s*=\s*34"""
    )

    def test_no_generic_source_file_tests_the_store_name_or_a_fixed_store_id(self):
        """آزمون: در backend/apps (جز آزمون‌ها و مایگریشن‌ها) و frontend/src الگوهای «نام شامل چغر» و «store_id=34» پیدا نمی‌شود."""
        base = Path(settings.BASE_DIR)
        roots = [base / "apps", base.parent / "frontend" / "src"]
        bad = []
        for root in roots:
            if not root.is_dir():
                continue
            for path in list(root.rglob("*.py")) + list(root.rglob("*.ts")) + list(root.rglob("*.tsx")):
                rel = path.as_posix()
                name = path.name
                if "/migrations/" in rel or name.startswith("test") or "/tests/" in rel or name.endswith((".test.ts", ".test.tsx")) or "tests_brand_packs" in name:
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
                for n, line in enumerate(text.splitlines(), 1):
                    if self.SNIFF.search(line):
                        bad.append("%s:%d: %s" % (path.relative_to(base.parent).as_posix(), n, line.strip()[:120]))
        self.assertEqual(bad, [], "کدِ عمومی نامِ فروشگاه یا شناسهٔ ثابت را می‌خواند؛ از Store.brand_pack استفاده کنید")
