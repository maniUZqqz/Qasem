"""اصلاحِ محتوای ساخته‌شده و ایرادهای سازنده: قیمتِ «استعلام»، موضوعِ چرخانِ پیش‌نویس‌ها، نگرانیِ واقعیِ ریلز، نقشِ شخصیتِ دیداری، عددِ خطِ محصول و ``mktplan_repair``.

هیچ دادهٔ واقعی‌ای این‌جا نیست: فروشگاهِ ساختگیِ «آبیاریِ نمونه» با چهار دسته و محصول‌های خیالی؛ سرورِ پردازش «شناخته‌شده ولی خاموش» است.
"""
import datetime as dt
from unittest import mock
import io
import json
import shutil
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.campaigns.tasks_board import CampaignTask
from apps.compute.models import ComputeJob, ComputeNode
from apps.motion.models import MotionRender
from apps.products.models import Category, Product, ProductAttribute, ProductVariant
from apps.stores.models import Store

from . import clock, drafts, facts as facts_mod, lines, planner, producers, refs, repair, runner
from .models import PlanItem
from .testkit import make_store

NOTE = "قیمت و موجودی در سایت منتشر نشده؛ مشتری را به استعلام (تلفن/واتساپِ فروشگاه) هدایت کنید و قیمت نگویید."
LINES = (("آبپاش", ["آبپاش دور", "آبپاش ضربه‌ای"], 6), ("شیرآلات", ["شیر توپی", "شیر کشویی"], 5), ("اتصالِ سریع", ["زانوی سریع"], 8), ("رایزر", ["رایزر پلیمری"], 4))


def make_irrigation(name: str = "آبیاریِ نمونه", *, categories: int = 4, notes: str = NOTE):
    """فروشگاهِ ساختگیِ آبیاری با ``categories`` دسته؛ هر محصول قیمتِ صفر + یادداشتِ «استعلام» و چند سایزِ ساختگی دارد. ⇒ (مالک، فروشگاه، {نامِ دسته: Category})."""
    owner, store, _p = make_store(products=False, name=name)
    Store.objects.filter(pk=store.pk).update(business_type="لوازمِ آبیاریِ مزرعه و باغ", target_audience="کشاورزان و باغدارها",
                                             description="اتصالات و شیرآلاتِ آبیاری برای مزرعه، باغ و گلخانه. هر کالا جدولِ سایز و کدِ جداگانه دارد.")
    store.refresh_from_db()
    cats = {}
    for cname, names, n in LINES[:categories]:
        cat = Category.objects.create(store=store, name=cname)
        cats[cname] = cat
        for i, pname in enumerate(names):
            p = Product.objects.create(store=store, category=cat, name=pname, short_description=f"{pname} از گروه {cname}", price=0, marketing_notes=notes)
            for k in range(n + i):
                ProductVariant.objects.create(product=p, name=f"سایز {k + 1}", sku=f"R{cat.pk}{i}{k}", stock_quantity=0)
            ProductAttribute.objects.create(product=p, key="قطر (mm)", value="۵۰، ۷۵، ۶۳، ۱۶۰")
    return owner, store, cats


class FactsTests(TestCase):
    """واقعیت‌های تازهٔ برنامه: محصول‌های «استعلام» و موضوع‌های (خط‌های) چرخان."""

    def test_inquiry_ids_are_only_zero_price_products_with_the_inquiry_note(self):
        """فقط قیمتِ صفر + «استعلام»؛ محصولِ رایگانِ واقعی و محصولِ قیمت‌دار نه."""
        _o, store, _c = make_irrigation()
        free = Product.objects.create(store=store, name="بستهٔ رایگان", price=0, marketing_notes="")
        paid = Product.objects.create(store=store, name="قیمت‌دار", price=1000, marketing_notes=NOTE)
        got = set(facts_mod.inquiry_ids(store))
        self.assertNotIn(free.pk, got)
        self.assertNotIn(paid.pk, got)
        self.assertEqual(got, set(Product.objects.filter(store=store, price=0, marketing_notes=NOTE).values_list("pk", flat=True)))

    def test_subjects_need_three_lines_and_carry_real_stats(self):
        """سه خطِ دارای محصول ⇒ موضوع‌ها با آمارِ واقعی؛ دو خط ⇒ [] (رفتارِ پیشین: محصولِ شاخصِ ثابت)."""
        _o, store, _c = make_irrigation()
        subs = facts_mod.store_facts(store)["subjects"]
        self.assertGreaterEqual(len(subs), 3)
        self.assertEqual({s["name"] for s in subs}, {"آبپاش", "شیرآلات", "اتصالِ سریع", "رایزر"})
        self.assertTrue(all(s["variants"] > 0 and "خانواده" in s["stats"] for s in subs))
        _o2, small, _c2 = make_irrigation("دو دسته", categories=2)
        self.assertEqual(facts_mod.store_facts(small)["subjects"], [])


class DraftRotationTests(TestCase):
    """پیش‌نویس‌های برنامهٔ دو هفته: موضوع روی خط‌ها می‌چرخد و ریلزِ «نگرانی» نگرانیِ واقعی دارد."""

    def setUp(self):
        """فروشگاهِ چهارخطی و واقعیت‌هایش."""
        _o, self.store, _c = make_irrigation()
        self.f = facts_mod.store_facts(self.store)

    def test_how_faq_and_process_use_different_lines_not_one_flagship(self):
        """سه زاویهٔ مربوط به محصول سه خطِ متفاوت را نام می‌برند و هیچ‌کدام «محصولِ شاخصِ ثابت» نیست."""
        names = {p: drafts._product(self.f, p) for p in ("how", "faq", "process")}
        self.assertEqual(len(set(names.values())), 3)
        self.assertTrue(all(n in {s["name"] for s in self.f["subjects"]} for n in names.values()))
        self.assertIn(names["how"], drafts.content_draft("post", "how", self.f))
        self.assertIn(names["faq"], drafts.content_draft("post", "faq", self.f))

    def test_hashtags_follow_the_pillar_subject(self):
        """هشتگِ هر زاویه نامِ همان خط را دارد؛ دو زاویه با خطِ متفاوت هشتگِ متفاوت."""
        a, b = drafts.hashtags_for(self.f, pillar="how"), drafts.hashtags_for(self.f, pillar="faq")
        self.assertNotEqual(a, b)
        self.assertEqual(drafts._product(self.f, "how"), "شیرآلات")                     # ترتیبِ خط‌ها: آبپاش، شیرآلات، اتصالِ سریع، رایزر؛ «how» = دومی
        self.assertIn("#شیرآلات", a)
        self.assertNotIn("#شیرآلات", b)

    def test_small_store_keeps_the_flagship_behaviour(self):
        """فروشگاهِ دو‌خطی همچنان محصولِ شاخص را می‌گیرد (رفتارِ پیشین بی‌تغییر)."""
        _o, small, _c = make_irrigation("دو دسته", categories=2)
        f = facts_mod.store_facts(small)
        self.assertEqual(drafts._product(f, "how"), f["flagship"])
        self.assertIn("[نخستین قدمِ مشتری]", drafts.content_draft("post", "how", f))

    def test_objection_reel_has_a_real_size_concern_with_spoken_beats_and_motion_items(self):
        """فروشگاهِ دارای جدولِ سایز: «سایز و کدِ درست؟» + پاسخِ واقعی؛ گوینده و موشن چیزی برای خواندن دارند؛ جای‌گیرِ [نگرانیِ واقعی] نمی‌ماند."""
        text = drafts.content_draft("reel", "objection", self.f)
        self.assertIn("سایز و کدِ درست", text)
        self.assertNotIn("[نگرانیِ واقعی]", text)
        flagged = " ".join(drafts.check(text, self.f))                     # «۹:۱۶ / ۱۵ تا ۲۵ ثانیه»ی قالبِ ریلز همیشه (در این فروشگاهِ ساختگی) هشدار می‌گیرد؛ عددِ جدولِ سایز نباید
        for n in ("50", "75", "63", "160"):
            self.assertNotIn(n, flagged)
        script = drafts.reel_script(self.f, "objection")
        self.assertIn("سایز و کدِ درست", script)
        self.assertIn("جدولِ سایز", script)
        spec = drafts.motion_spec(self.f, "objection")
        self.assertIn("جدولِ سایز و کدِ جداگانه", " ".join(spec["scenes"][1]["items"]))

    def test_store_without_size_tables_keeps_the_old_objection_text(self):
        """خطی که جدولِ سایز ندارد نگرانیِ سایز نمی‌سازد (ادعای بی‌پشتوانه نه)."""
        _o, store, _c = make_irrigation("بی‌جدول")
        ProductVariant.objects.filter(product__store=store).delete()
        f = facts_mod.store_facts(store)
        self.assertIn("[نگرانیِ واقعی]", drafts.content_draft("reel", "objection", f))

    def test_motion_list_falls_back_to_real_lines_not_brand_blurb(self):
        """زاویه‌ای که بندِ قابل‌خواندن ندارد (how) فهرستِ ریلز را از خط‌های واقعی با آمارشان می‌گیرد، نه توضیحِ برند و نامِ مخاطب."""
        items = drafts.motion_spec(self.f, "how")["scenes"][1]["items"]
        self.assertTrue(items[0].startswith(self.f["subjects"][0]["name"]) and "خانواده" in items[0])
        self.assertNotIn(self.f["audience_short"], items)


class ApplyInquiryTests(TestCase):
    """``producers.apply_inquiry``: «رایگان» از سندِ کاتالوگ/ارائه برداشته می‌شود، دوباره‌اجرا بی‌اثر است."""

    def setUp(self):
        """فروشگاه و پوشه‌های موقتِ رسانه/داده."""
        self.media, self.data = Path(tempfile.mkdtemp(prefix="mk-media-")), Path(tempfile.mkdtemp(prefix="mk-data-"))
        self.ov = override_settings(MEDIA_ROOT=str(self.media), NM_DATA_DIR=self.data)
        self.ov.enable()
        self.owner, self.store, self.cats = make_irrigation()

    def tearDown(self):
        """پاک‌سازیِ پوشه‌های موقت."""
        self.ov.disable()
        shutil.rmtree(self.media, ignore_errors=True)
        shutil.rmtree(self.data, ignore_errors=True)

    def old_style_doc(self, kind="catalog"):
        """سندی که با نسخهٔ قبلی ساخته شده بود: قیمتِ ۰ برای همهٔ محصول‌ها، صفحهٔ «فهرستِ قیمت» و (ارائه) یادداشتِ «قیمتِ ثبت‌شده: رایگان»."""
        from apps.design_studio import services as DS

        doc = DS.create_doc(self.store, self.owner, kind, title="آزمون", options={"use_ai": False} if kind == "deck" else {})
        data = doc.data
        for p in data["products"]:
            p["price"] = 0.0
            p.pop("price_note", None)
        if kind == "catalog":
            data["pages"].insert(3, {"id": "pX", "type": "price_list", "title": "فهرستِ قیمت", "products": [p["id"] for p in data["products"]]})
        else:
            for sp in data["slides"]:
                if sp.get("type") == "product":
                    sp["notes"] = "توضیحِ ثبت‌شده: x\nقیمتِ ثبت‌شده: رایگان"
        doc.data = data
        doc.save()
        return doc

    def ctx(self):
        """زمینهٔ تولیدکننده‌ها با واقعیت‌های تازهٔ فروشگاه."""
        return producers.Ctx(plan=None, store=self.store, user=None, f=facts_mod.store_facts(self.store))

    def test_catalog_products_become_inquiry_and_price_list_is_dropped(self):
        """قیمتِ ۰ ⇒ None + «استعلام قیمت»؛ صفحهٔ «فهرستِ قیمت» حذف؛ rev بالا می‌رود؛ اجرای دوباره هیچ‌چیز را عوض نمی‌کند."""
        doc = self.old_style_doc()
        rev = doc.rev
        fixed = producers.apply_inquiry(self.ctx(), doc)
        self.assertEqual(len(fixed), Product.objects.filter(store=self.store).count())
        doc.refresh_from_db()
        self.assertTrue(all(p["price"] is None and p["price_note"] == "استعلام قیمت" for p in doc.data["products"]))
        self.assertFalse([p for p in doc.data["pages"] if p["type"] == "price_list"])
        self.assertEqual(doc.rev, rev + 1)
        self.assertEqual(producers.apply_inquiry(self.ctx(), doc), [])
        doc.refresh_from_db()
        self.assertEqual(doc.rev, rev + 1)

    def test_a_priced_product_keeps_its_price_and_the_price_list(self):
        """محصولِ قیمت‌دار (و فهرستِ قیمتِ شاملِ آن) دست‌نخورده می‌ماند؛ فقط محصولِ استعلامی اصلاح می‌شود."""
        paid = Product.objects.create(store=self.store, category=self.cats["آبپاش"], name="قیمت‌دار", price=1200, marketing_notes="")
        doc = self.old_style_doc()
        doc.data["products"].append({"id": paid.pk, "name": "قیمت‌دار", "price": 1200.0, "currency": "IRT", "images": [], "attrs": []})
        doc.data["pages"][3]["products"].append(paid.pk)
        doc.save()
        producers.apply_inquiry(self.ctx(), doc)
        doc.refresh_from_db()
        by = {p["id"]: p for p in doc.data["products"]}
        self.assertEqual(by[paid.pk]["price"], 1200.0)
        self.assertTrue([p for p in doc.data["pages"] if p["type"] == "price_list"])

    def test_deck_note_line_with_the_fake_price_is_removed(self):
        """یادداشتِ گوینده‌ی اسلایدِ محصولِ استعلامی «قیمتِ ثبت‌شده: رایگان» را ندارد."""
        doc = self.old_style_doc("deck")
        producers.apply_inquiry(self.ctx(), doc)
        doc.refresh_from_db()
        notes = " ".join(sp.get("notes", "") for sp in doc.data["slides"])
        self.assertNotIn("رایگان", notes)
        self.assertIn("توضیحِ ثبت‌شده", notes)

    def test_store_without_inquiry_products_is_untouched(self):
        """فروشگاهِ بی‌محصولِ استعلامی (مثلِ بستهٔ واقعاً رایگانِ چغر): سند دست نمی‌خورد و rev ثابت می‌ماند."""
        Product.objects.filter(store=self.store).update(marketing_notes="")
        doc = self.old_style_doc()
        rev = doc.rev
        self.assertEqual(producers.apply_inquiry(self.ctx(), doc), [])
        doc.refresh_from_db()
        self.assertEqual(doc.rev, rev)

    def test_repair_prices_sets_contain_on_line_catalogs_and_fixes_docs(self):
        """گامِ prices: سندِ کاتالوگِ هر خط ⇒ استعلام + ``image_fit=contain``؛ دوباره‌اجرا بی‌اثر."""
        plan, _ = planner.ensure_plan(self.store, self.owner, start=clock.today_tehran() + dt.timedelta(days=1), key=lines.KEY)
        item = plan.items.filter(kind="line_catalog").first()
        doc = self.old_style_doc()
        refs.add(item, refs.make("design_doc", doc.pk, doc.title))
        item.save()
        rep = repair.fix_prices(self.store, lambda m: None)
        self.assertEqual(rep["contain"], 1)
        self.assertGreaterEqual(rep["docs"], 1)
        doc.refresh_from_db()
        self.assertEqual(doc.data["settings"]["image_fit"], "contain")
        again = repair.fix_prices(self.store, lambda m: None)
        self.assertEqual((again["docs"], again["contain"], again["fixed_products"]), (0, 0, 0))


class CharacterRepairTests(TestCase):
    """شخصیتِ دیداریِ خودکار: نقش از حوزهٔ کار؛ دست‌خورده یا ورزشی ⇒ بی‌تغییر."""

    def test_suggest_role_follows_the_business(self):
        """فروشگاهِ آبیاری ⇒ کشاورز (نه مربی)؛ باشگاه ⇒ مربی؛ آشپزی ⇒ آشپز؛ مشاوره ⇒ مشاور؛ بی‌محصول و بی‌نشانه ⇒ مشاور."""
        from apps.brandchar import services as BS

        _o, shop, _c = make_irrigation()
        self.assertEqual(BS.suggest_role(shop), "farmer")
        _o, gym, _p = make_store(name="باشگاه نمونه")
        self.assertEqual(BS.suggest_role(gym), "coach")
        for words, want in (("رستورانِ خانوادگی", "cook"), ("مشاوره و آموزشِ کسب‌وکار", "advisor")):
            Store.objects.filter(pk=shop.pk).update(name="نمونه", business_type=words, description="", target_audience="")
            shop.refresh_from_db()
            self.assertEqual(BS.suggest_role(shop), want)
        Product.objects.filter(store=shop).delete()
        Store.objects.filter(pk=shop.pk).update(business_type="چیزی", description="")
        shop.refresh_from_db()
        self.assertEqual(BS.suggest_role(shop), "advisor")

    def test_untouched_auto_coach_becomes_the_right_role_once(self):
        """مربیِ خودکارِ فروشگاهِ آبیاری ⇒ کشاورز (نام و ظاهر)؛ دوباره‌اجرا بی‌اثر."""
        from apps.brandchar import services as BS

        owner, store, _c = make_irrigation()
        char = BS.create(store, owner, role="coach")
        self.assertEqual(char.name, "مربی آبیاریِ نمونه")
        old_doc = dict(char.doc)
        rep = repair.fix_character(store, lambda m: None)
        self.assertEqual((rep["changed"], rep["role"]), (1, "farmer"))
        char.refresh_from_db()
        self.assertEqual((char.role, char.name), ("farmer", "کشاورز آبیاریِ نمونه"))
        self.assertNotEqual(char.doc, old_doc)
        self.assertEqual(char.doc, BS.new_doc("farmer", BS.effective_brand(char), char.name, style=old_doc.get("style", "flat"), logo=old_doc.get("logo") == "chest"))
        self.assertEqual(repair.fix_character(store, lambda m: None)["changed"], 0)

    def test_sports_store_touched_or_locked_character_is_left_alone(self):
        """باشگاه ⇒ مربی می‌ماند؛ شخصیتِ دست‌خورده (نام یا ظاهر عوض شده) یا قفل‌شده هم."""
        from apps.brandchar import services as BS

        gym_owner, gym, _p = make_store(name="باشگاه نمونه")
        BS.create(gym, gym_owner, role="coach")
        self.assertEqual(repair.fix_character(gym, lambda m: None)["changed"], 0)
        owner, store, _c = make_irrigation()
        char = BS.create(store, owner, role="coach")
        BS.update(char, {"doc": {"hat": "tophat"}})
        self.assertEqual(repair.fix_character(store, lambda m: None)["changed"], 0)
        char.refresh_from_db()
        self.assertEqual(char.role, "coach")
        char2_owner, store2, _c2 = make_irrigation("دیگر")
        c2 = BS.create(store2, char2_owner, role="coach")
        BS.lock(c2)
        self.assertEqual(repair.fix_character(store2, lambda m: None)["changed"], 0)

    def test_character_producer_creates_the_right_role_from_the_start(self):
        """سازندهٔ برنامه برای فروشگاهِ آبیاری از اول «کشاورز» می‌سازد (نه مربی)."""
        from apps.brandchar.models import BrandCharacter

        owner, store, _c = make_irrigation()
        plan, _ = planner.ensure_plan(store, owner, start=clock.today_tehran() + dt.timedelta(days=1))
        runner.run_plan(plan, force=True, kinds_only={"character"})
        self.assertEqual(list(BrandCharacter.objects.filter(store=store).values_list("role", flat=True)), ["farmer"])


class NumbersAndTextsRepairTests(TestCase):
    """عددِ خطِ محصول با آمارِ اعلام‌شدهٔ سایت و بازنویسیِ پیش‌نویس‌های تکراری."""

    def setUp(self):
        """فروشگاه + ورودِ ثبت‌شده از سایت + snapshotِ آمارِ اعلام‌شده + گرهٔ خاموش."""
        from apps.site_import import services as SI
        from apps.site_import.models import SiteImport, SiteImportItem

        self.media, self.data = Path(tempfile.mkdtemp(prefix="mk-media-")), Path(tempfile.mkdtemp(prefix="mk-data-"))
        self.ov = override_settings(MEDIA_ROOT=str(self.media), NM_DATA_DIR=self.data)
        self.ov.enable()
        ComputeNode.objects.create(name="N-OFF", last_seen=timezone.now() - dt.timedelta(days=3),
                                   capabilities={"agent": "2.99", "kinds": ["motion.render", "thumb.bg", "photo.edit"], "motion_render": True, "motion": {"state": "ready"}, "photo": True})
        self.owner, self.store, self.cats = make_irrigation()
        url = "https://acme.example/"
        SiteImport.objects.create(owner=self.owner, store=self.store, url=url, host="acme.example", state=SiteImport.State.DONE)
        out = SI.crawl_dir_for(url)
        out.mkdir(parents=True, exist_ok=True)
        cats = [{"url": f"https://acme.example/c{c.pk}", "name": c.name, "stats": ["۲۶ خانواده", "۳۲۵ کالا"] if c.name == "اتصالِ سریع" else [f"{len(c.products.all())} خانواده"]}
                for c in self.cats.values()]
        (out / "snapshot.json").write_text(json.dumps({"categories": cats, "products": []}, ensure_ascii=False), encoding="utf-8")
        for c in self.cats.values():
            declared = c.name == "اتصالِ سریع"
            SiteImportItem.objects.create(store=self.store, kind="category", source_url=f"https://acme.example/c{c.pk}", object_id=c.pk,
                                          data={"families": 26 if declared else c.products.count(), "variants": 318 if declared else 5, "imported": 1, "site_name": c.name})
        self.plan, _ = planner.ensure_plan(self.store, self.owner, start=clock.today_tehran() + dt.timedelta(days=1), key=lines.KEY)

    def tearDown(self):
        """پاک‌سازیِ پوشه‌های موقت."""
        self.ov.disable()
        shutil.rmtree(self.media, ignore_errors=True)
        shutil.rmtree(self.data, ignore_errors=True)

    def line_item(self, kind: str) -> PlanItem:
        """کارِ نوعِ ``kind`` از خطِ «اتصالِ سریع»."""
        return next(i for i in self.plan.items.filter(kind=kind) if (i.meta or {}).get("line", {}).get("name") == "اتصالِ سریع")

    def test_caption_poster_and_reel_get_the_declared_number(self):
        """سایت ۳۲۵ کالا می‌گوید ولی ۳۱۸ ثبت شده بود: پس از اصلاح، کپشن (متن و کارتِ کمپین)، پوستر و ریلزِ آن خط ۳۲۵ می‌گویند؛ خطِ دیگر دست‌نخورده."""
        runner.run_plan(self.plan, force=True, kinds_only={"line_poster", "line_post", "line_reel"})
        post, poster, reel = self.line_item("line_post"), self.line_item("line_poster"), self.line_item("line_reel")
        self.assertIn("۳۱۸ کدِ کالا", post.draft)
        old_render = MotionRender.objects.get(pk=refs.of_type(reel, "motion_render")[0]["id"])
        other = next(i for i in self.plan.items.filter(kind="line_post") if i.pk != post.pk)
        other_draft = other.draft
        rep = repair.fix_numbers(self.store, lambda m: None)
        self.assertEqual(rep["totals"], 1)
        self.assertEqual(rep["items"], 4)
        post.refresh_from_db()
        self.assertIn("۳۲۵ کدِ کالا", post.draft)
        self.assertNotIn("۳۱۸", post.draft)
        task = CampaignTask.objects.get(pk=refs.of_type(post, "campaign_task")[0]["id"])
        self.assertIn("۳۲۵ کدِ کالا", task.detail)
        self.assertIn("موعدِ پیشنهادیِ انتشار", task.detail)
        poster.refresh_from_db()
        from apps.thumbs.models import Thumbnail

        spec = Thumbnail.objects.get(pk=refs.of_type(poster, "thumbnail")[0]["id"]).spec
        self.assertEqual(spec["content"]["subtitle"], "۲۶ خانواده، ۳۲۵ کدِ کالا")
        reel.refresh_from_db()
        old_render.refresh_from_db()
        self.assertEqual(old_render.state, MotionRender.State.CANCELLED)
        new_render = MotionRender.objects.get(pk=refs.of_type(reel, "motion_render")[0]["id"])
        self.assertNotEqual(new_render.pk, old_render.pk)
        self.assertIn("۳۲۵", json.dumps(new_render.spec, ensure_ascii=False))
        self.assertEqual(ComputeJob.objects.filter(store=self.store, kind="motion.render", state="QUEUED").count(), len(LINES))      # ریلزِ هر خط یکی؛ قدیمیِ این خط لغو و جایش تازه
        other.refresh_from_db()
        self.assertEqual(other.draft, other_draft)
        again = repair.fix_numbers(self.store, lambda m: None)
        self.assertEqual((again["totals"], again["items"]), (0, 0))

    def test_reel_without_a_product_photo_is_rebuilt_with_the_real_photo(self):
        """ریلزِ قدیمی (بدونِ ``image_id`` در meta.line) که هنوز در صف است با صحنهٔ «محصول» و عکسِ واقعیِ کالای شاخص بازساخته می‌شود؛ دوباره‌اجرا بی‌اثر."""
        from django.core.files.base import ContentFile

        from apps.products.models import ProductImage
        from .tests_lines import _png

        line = self.line_item("line_reel").meta["line"]
        img = ProductImage.objects.create(product_id=line["product_id"], is_main=True, image=ContentFile(_png(), name="p.png"))
        runner.run_plan(self.plan, force=True, kinds_only={"line_reel"})
        reel = self.line_item("line_reel")
        reel.meta = {**reel.meta, "line": {k: v for k, v in reel.meta["line"].items() if k != "image_id"}}          # حالتِ پیش از اصلاح
        reel.save()
        render = MotionRender.objects.get(pk=refs.of_type(reel, "motion_render")[0]["id"])
        render.spec = {**render.spec, "scenes": [s for s in render.spec["scenes"] if s["type"] != "product"]}
        render.save()
        rep = repair.fix_numbers(self.store, lambda m: None)
        self.assertGreaterEqual(rep["items"], 1)
        reel.refresh_from_db()
        self.assertEqual(reel.meta["line"]["image_id"], img.pk)
        render.refresh_from_db()
        self.assertEqual(render.state, MotionRender.State.CANCELLED)
        new_render = MotionRender.objects.get(pk=refs.of_type(reel, "motion_render")[0]["id"])
        scenes = new_render.spec["scenes"]
        self.assertIn("product", [s["type"] for s in scenes])
        self.assertEqual(next(s for s in scenes if s["type"] == "product")["image"], f"pimg:{img.pk}")
        again = repair.fix_numbers(self.store, lambda m: None)
        self.assertEqual(again["items"], 0)

    def test_an_edited_caption_is_not_overwritten(self):
        """کپشنی که مالک ویرایش کرده دست نمی‌خورد (فقط عددِ خط در meta اصلاح می‌شود)."""
        runner.run_plan(self.plan, force=True, kinds_only={"line_post"})
        post = self.line_item("line_post")
        post.draft = "متنِ خودِ مالک: ۳۱۸ کد"
        post.save()
        repair.fix_numbers(self.store, lambda m: None)
        post.refresh_from_db()
        self.assertEqual(post.draft, "متنِ خودِ مالک: ۳۱۸ کد")
        self.assertEqual(post.meta["line"]["variants"], 325)

    def test_decided_items_are_not_touched(self):
        """کارِ تأییدشده (decision) هرگز بازسازی نمی‌شود."""
        runner.run_plan(self.plan, force=True, kinds_only={"line_post"})
        post = self.line_item("line_post")
        post.decision = "approved"
        post.save()
        before = post.draft
        repair.fix_numbers(self.store, lambda m: None)
        post.refresh_from_db()
        self.assertEqual(post.draft, before)
        self.assertEqual(post.meta["line"]["variants"], 318)

    @mock.patch("apps.mktplan.tracking.available", return_value=False)            # حالتِ «پیش از لینکِ ردیابی»؛ نسخهٔ لینک‌دار: tests_marketfix
    def test_starter_drafts_with_one_repeated_product_are_rewritten_unless_edited(self, _no_links):
        """پیش‌نویسِ قدیمیِ برنامهٔ دو هفته (همه روی یک محصول) با موضوعِ خطِ زاویه بازنویسی می‌شود؛ کارتِ کمپین هم؛ متنِ ویرایش‌شده و کارِ تأییدشده دست‌نخورده."""
        plan, _ = planner.ensure_plan(self.store, self.owner, start=clock.today_tehran() + dt.timedelta(days=1))
        f_new = facts_mod.store_facts(self.store)
        f_old = {**f_new, "subjects": []}
        runner.run_plan(plan, force=True, kinds_only={"post", "reel"})
        for it in plan.items.filter(kind__in=("post", "reel")):               # حالتِ «پیش از اصلاح»: متنِ قدیمی در کارت و کارتِ کمپین
            pillar = it.meta["pillar"]
            new_text = drafts.content_draft(it.kind, pillar, f_new)
            old_text = drafts.content_draft(it.kind, pillar, f_old)
            for r in refs.of_type(it, "campaign_task"):
                t = CampaignTask.objects.get(pk=r["id"])
                t.detail = t.detail.replace(new_text, old_text)
                t.save()
            it.draft = old_text
            it.save()
        how = plan.items.get(key="d04.post.1")
        edited = plan.items.get(key="d09.post.2")
        edited.draft = "متنِ ویرایش‌شدهٔ مالک"
        edited.save()
        approved = plan.items.get(key="d13.post.3")
        approved.decision = "approved"
        approved.save()
        old_how, old_approved = how.draft, approved.draft
        rep = repair.fix_texts(self.store, lambda m: None)
        self.assertGreaterEqual(rep["items"], 3)
        how.refresh_from_db()
        edited.refresh_from_db()
        approved.refresh_from_db()
        self.assertNotEqual(how.draft, old_how)
        self.assertIn(drafts._product(f_new, "how"), how.draft)
        task = CampaignTask.objects.get(pk=refs.of_type(how, "campaign_task")[0]["id"])
        self.assertTrue(task.detail.startswith(how.draft))
        self.assertEqual(edited.draft, "متنِ ویرایش‌شدهٔ مالک")
        self.assertEqual(approved.draft, old_approved)
        objection = plan.items.get(key="d08.reel.2")
        self.assertIn("سایز و کدِ درست", objection.draft)
        self.assertEqual(repair.fix_texts(self.store, lambda m: None)["items"], 0)


class SpokenAndCommandTests(TestCase):
    """املای تلفظ و فرمانِ ``mktplan_repair``."""

    def test_respell_changes_only_known_keys_and_is_idempotent(self):
        """املای ثبت‌شدهٔ نام عوض می‌شود؛ کلیدِ ناشناس و املای یکسان دست‌نخورده؛ دوباره‌اجرا بی‌اثر."""
        from apps.stores.models import StoreProfile

        _o, store, _c = make_irrigation()
        StoreProfile.objects.filter(store=store).update(pronunciations={"ABAone": "آباوان", "Other": "اُدر"})
        rep = repair.fix_spoken(store, {"ABAone": "اباوان", "Unknown": "x"}, lambda m: None)
        self.assertEqual(rep["changed"], 1)
        self.assertEqual(StoreProfile.objects.get(store=store).pronunciations, {"ABAone": "اباوان", "Other": "اُدر"})
        self.assertEqual(repair.fix_spoken(store, {"ABAone": "اباوان"}, lambda m: None)["changed"], 0)

    def test_command_runs_chosen_steps_and_rejects_bad_input(self):
        """فرمان: گامِ انتخابی اجرا می‌شود؛ گام/فروشگاهِ ناشناخته و --respell ناقص خطای فارسی می‌دهند."""
        from django.core.management.base import CommandError

        _o, store, _c = make_irrigation()
        out = io.StringIO()
        call_command("mktplan_repair", store=store.pk, only="prices,character", stdout=out)
        self.assertIn("گزارش:", out.getvalue())
        with self.assertRaises(CommandError):
            call_command("mktplan_repair", store=store.pk, only="nope", stdout=io.StringIO())
        with self.assertRaises(CommandError):
            call_command("mktplan_repair", store=999999, stdout=io.StringIO())
        with self.assertRaises(CommandError):
            call_command("mktplan_repair", store=store.pk, only="spoken", respell=["bad"], stdout=io.StringIO())
