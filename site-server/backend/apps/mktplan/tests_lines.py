"""برنامهٔ «خط‌های محصول» (``lines.py``): خط‌ها از دسته‌بندیِ واقعیِ فروشگاه، کارهای هر خط، تکرارپذیری، متنِ بی‌ادعا، و اجرای تولیدکننده‌ها (بدونِ سرورِ پردازش).

هیچ دادهٔ واقعی‌ای این‌جا نیست: فروشگاهِ ساختگیِ «آبیاریِ نمونه» با دسته‌ها و محصول‌های خیالی.
"""
import datetime as dt
import io
import re

from django.core.files.base import ContentFile
from django.test import TestCase
from PIL import Image
from rest_framework.test import APIClient

from apps.campaigns.tasks_board import CampaignTask
from apps.products.models import Category, Product, ProductAttribute, ProductImage, ProductVariant

from . import clock, drafts, facts as facts_mod, kinds, lines, planner, producers, refs, runner
from .models import MarketingPlan, PlanItem
from .testkit import make_store

S = PlanItem.Status


def _png() -> bytes:
    """یک عکسِ PNG ِ کوچکِ ساختگی."""
    buf = io.BytesIO()
    Image.new("RGB", (80, 60), (30, 140, 90)).save(buf, "PNG")
    return buf.getvalue()


def make_catalog(store) -> dict:
    """سه دستهٔ ساختگی: «شیرآلات» (۳ محصول، یکی عکس‌دار)، «اتصالات» (۱ محصول) و «خالی» (بی‌محصول)؛ هر محصول چند سایزِ ساختگی دارد."""
    out: dict = {}
    for cname, names in (("شیرآلات", ["شیر کشویی", "شیر توپی", "شیر خودکار"]), ("اتصالات", ["زانوی نمونه"]), ("خالی", [])):
        cat = Category.objects.create(store=store, name=cname)
        out[cname] = cat
        for i, pname in enumerate(names):
            p = Product.objects.create(store=store, category=cat, name=pname, short_description=f"{pname} از گروه {cname}", price=0)
            for k in range(2 + i):
                ProductVariant.objects.create(product=p, name=f"سایز {k + 1}", sku=f"T{cat.pk}{i}{k}", stock_quantity=0)
            ProductAttribute.objects.create(product=p, key="گروه کالا", value=cname)
            ProductAttribute.objects.create(product=p, key="فشار کار", value="۱۰ بار")
            ProductAttribute.objects.create(product=p, key="وزن (کیلوگرم)", value="1، 0.002، 0.005")
            ProductAttribute.objects.create(product=p, key="نشانی در سایت", value="https://example.test/x")
            if pname == "شیر توپی":
                ProductImage.objects.create(product=p, is_main=True, image=ContentFile(_png(), name="a.png"))
            out[pname] = p
    return out


class TopLinesTests(TestCase):
    """خط‌های اصلی از دسته‌بندیِ فروشگاه."""

    def setUp(self):
        """فروشگاه و کاتالوگِ ساختگی."""
        self.owner, self.store, _p = make_store(products=False, name="آبیاریِ نمونه")
        self.cat = make_catalog(self.store)

    def test_lines_are_categories_with_products_biggest_first(self):
        """فقط دسته‌های دارای محصول، پرمحصول‌ترین اول؛ دستهٔ خالی نمی‌آید."""
        got = lines.top_lines(self.store)
        self.assertEqual([ln["name"] for ln in got], ["شیرآلات", "اتصالات"])
        self.assertEqual(got[0]["families"], 3)
        self.assertEqual(got[0]["variants"], 2 + 3 + 4)

    def test_flagship_is_the_product_with_a_photo_and_notes_skip_meta_rows(self):
        """محصولِ شاخص همانی است که عکس دارد؛ یادداشتِ ستون‌ها فقط مشخصاتِ واقعی است (نه «گروه کالا» و نشانیِ سایت)."""
        ln = lines.top_lines(self.store)[0]
        self.assertEqual(ln["product_name"], "شیر توپی")
        self.assertEqual(ln["column_notes"], ["فشار کار: ۱۰ بار"])
        self.assertEqual(set(ln["product_ids"]), {p.pk for p in Product.objects.filter(category=self.cat["شیرآلات"])})

    def test_flagship_prefers_the_biggest_size_table_among_photo_products(self):
        """بینِ محصول‌های عکس‌دار، بزرگ‌ترین جدولِ سایز نمایندهٔ خط است (نه هرچه عکسِ بیشتری دارد)."""
        p = self.cat["شیر کشویی"]
        ProductImage.objects.create(product=p, is_main=True, image=ContentFile(_png(), name="b.png"))
        for k in range(5):
            ProductVariant.objects.create(product=p, name=f"بزرگ {k}", sku=f"BIGV{k}", stock_quantity=0)
        self.assertEqual(lines.top_lines(self.store)[0]["product_name"], "شیر کشویی")

    def test_default_ranking_is_by_size_codes_not_by_families(self):
        """رتبه‌بندیِ پیش‌فرض با «کدِ کالا» (ردیفِ جدولِ سایز) است؛ دسته‌ای با یک خانوادهٔ بسیار بزرگ از دسته‌ای با چند خانوادهٔ کوچک جلوتر می‌افتد."""
        big = Category.objects.create(store=self.store, name="ردیفِ بزرگ")
        p = Product.objects.create(store=self.store, category=big, name="خانوادهٔ بزرگ", price=0)
        for k in range(30):
            ProductVariant.objects.create(product=p, name=f"س{k}", sku=f"BIG{k}", stock_quantity=0)
        self.assertEqual([ln["name"] for ln in lines.top_lines(self.store)], ["ردیفِ بزرگ", "شیرآلات", "اتصالات"])

    def test_owner_pick_overrides_the_ranking_and_ignores_unknown_names(self):
        """انتخابِ صریحِ مالک (نام یا شناسه): همان‌ها به همان ترتیب، نامِ ناشناس و تکراری نادیده، دستهٔ بی‌محصول نمی‌آید."""
        got = lines.top_lines(self.store, only=["اتصالات", "نامِ ناموجود", str(self.cat["شیرآلات"].pk), "اتصالات"])
        self.assertEqual([ln["name"] for ln in got], ["اتصالات", "شیرآلات"])
        self.assertEqual(lines.top_lines(self.store, only=["خالی"]), [])
        self.assertEqual(len(lines.top_lines(self.store, only=["شیرآلات", "اتصالات"], limit=1)), 1)

    def test_limit_and_stats_text_use_persian_digits(self):
        """سقفِ تعدادِ خط و رقمِ فارسی در «۳ خانواده، ۹ کدِ کالا»."""
        self.assertEqual(len(lines.top_lines(self.store, limit=1)), 1)
        self.assertEqual(lines.stats_text(lines.top_lines(self.store)[0]), "۳ خانواده، ۹ کدِ کالا")


class LinePlanTests(TestCase):
    """ساختِ برنامهٔ خط‌ها و کنارِ هم بودنش با برنامهٔ دو هفته."""

    def setUp(self):
        """فروشگاهِ ساختگی با دو خط."""
        self.owner, self.store, _p = make_store(products=False, name="آبیاریِ نمونه")
        make_catalog(self.store)
        self.start = clock.today_tehran() + dt.timedelta(days=1)

    def test_slots_have_four_jobs_per_line_and_a_review(self):
        """هر خط: پوستر و کپشن (روزِ ۱، ۳، …)، ریلز و کاتالوگ (روزِ بعد)؛ در روزِ ۱۴ بازبینی؛ کلیدها یکتا و نوع‌ها شناخته‌شده."""
        f = facts_mod.store_facts(self.store)
        specs = lines.slot_items(f, self.start, lines.top_lines(self.store))
        self.assertEqual(len(specs), 2 * 4 + 1)
        self.assertEqual(len({s["key"] for s in specs}), len(specs))
        self.assertEqual({(s["kind"], s["day"]) for s in specs if s["meta"].get("line", {}).get("name") == "شیرآلات"},
                         {("line_poster", 1), ("line_post", 1), ("line_reel", 2), ("line_catalog", 2)})
        for s in specs:
            self.assertIn(s["kind"], kinds.KINDS)
            self.assertIn(s["kind"], producers.PRODUCERS, s["kind"])
        self.assertEqual(kinds.needs_node("line_poster"), True)
        self.assertEqual(kinds.needs_node("line_post"), False)

    def test_two_plans_live_side_by_side_and_rerun_adds_nothing(self):
        """«starter» و «lines» دو برنامهٔ جدا برای یک فروشگاه‌اند؛ ساختنِ دوباره چیزی نمی‌افزاید."""
        starter, _ = planner.ensure_plan(self.store, self.owner, start=self.start)
        plan, info = planner.ensure_plan(self.store, self.owner, start=self.start, key=lines.KEY)
        self.assertNotEqual(starter.pk, plan.pk)
        self.assertEqual(MarketingPlan.objects.filter(store=self.store).count(), 2)
        self.assertEqual(plan.items.count(), 9)
        self.assertEqual(starter.items.exclude(kind__startswith="line_").count(), starter.items.count())
        again, info2 = planner.ensure_plan(self.store, self.owner, start=self.start, key=lines.KEY)
        self.assertEqual((again.pk, again.items.count()), (plan.pk, 9))
        self.assertIn("خط‌های محصول", plan.name)

    def test_owner_pick_is_remembered_by_the_plan(self):
        """``lines_pick`` در برنامه می‌ماند: ساختنِ دوباره بدونِ آن هم فقط همان خط را دارد؛ فقط خطِ انتخاب‌شده کار می‌گیرد."""
        plan, _ = planner.ensure_plan(self.store, self.owner, start=self.start, key=lines.KEY, lines_pick=["اتصالات"])
        self.assertEqual(plan.summary["lines_pick"], ["اتصالات"])
        self.assertEqual(plan.items.count(), 5)
        self.assertEqual({i.meta["line"]["name"] for i in plan.items.all() if "line" in i.meta}, {"اتصالات"})
        again, info = planner.ensure_plan(self.store, self.owner, start=self.start, key=lines.KEY)
        self.assertEqual((again.items.count(), info["added"]), (5, 0))

    def test_store_without_categories_still_gets_a_review_only(self):
        """فروشگاهِ بی‌دسته: برنامهٔ خط‌ها فقط بازبینی دارد و خطایی نمی‌دهد."""
        _o, bare, _p = make_store(products=True, name="بی‌دسته")
        plan, _ = planner.ensure_plan(bare, None, start=self.start, key=lines.KEY)
        self.assertEqual([i.kind for i in plan.items.all()], ["review"])


class LineTextTests(TestCase):
    """متنِ کپشن/پوستر/موشن: فقط واقعیت، بی‌قیمت."""

    def setUp(self):
        """فروشگاه و خطِ اول."""
        self.owner, self.store, _p = make_store(products=False, name="آبیاریِ نمونه")
        make_catalog(self.store)
        self.f = facts_mod.store_facts(self.store)
        self.line = lines.top_lines(self.store)[0]

    def test_caption_is_factual_has_hashtags_and_no_price(self):
        """کپشن: نامِ خط، شمارِ واقعی، نمونه‌ها، «استعلام»، هشتگ؛ بی‌قیمت و بی‌عددِ ساختگی؛ نگهبانِ ادعا ساکت است."""
        text = lines.caption_draft(self.f, self.line)
        for need in ("شیرآلات", "۳ خانواده", "شیر توپی", "استعلام", "#"):
            self.assertIn(need, text)
        self.assertNotRegex(text, r"(تومان|ریال|%|٪|تخفیف)")
        self.assertEqual(drafts.check(text, self.f), [])

    def test_poster_and_motion_use_the_real_numbers_only(self):
        """متنِ پوستر و صحنه‌های ریلز از خودِ خط می‌آید و در حدِ سقفِ قالب می‌ماند."""
        c = lines.poster_content(self.f, self.line)
        self.assertEqual(c["title"], "شیرآلات")
        self.assertEqual(c["subtitle"], "۳ خانواده، ۹ کدِ کالا")
        self.assertNotIn("وزن", " ".join(lines.top_lines(self.store)[0]["column_notes"]))
        spec = lines.motion_spec(self.f, self.line)
        self.assertEqual([s["type"] for s in spec["scenes"]], ["title", "product", "list", "cta"])        # خطِ عکس‌دار: صحنهٔ «محصول» با عکسِ واقعیِ کالای شاخص
        self.assertEqual(spec["scenes"][2]["items"][0], "شیر توپی")                   # عکس‌دارها اول (محصولِ شاخص)
        self.assertEqual(spec["scenes"][0]["title"], "شیرآلات")
        prod = spec["scenes"][1]
        self.assertEqual((prod["name"], prod["price"]), ("شیر توپی", ""))              # بی‌قیمت
        self.assertEqual(prod["image"], f"pimg:{self.line['image_id']}")
        self.assertEqual(prod["features"], ["فشار کار: ۱۰ بار"])
        no_photo = lines.motion_spec(self.f, {**self.line, "image_id": None})
        self.assertEqual([s["type"] for s in no_photo["scenes"]], ["title", "list", "cta"])          # خطِ بی‌عکس مثلِ پیش

    def test_lines_source_lets_guard_accept_the_real_counts(self):
        """«۳ خانواده» از خودِ داده آمده؛ نگهبانِ ادعا (``drafts.check``) آن را ادعای بی‌منبع نمی‌داند، ولی عددِ ساختگی را می‌گیرد."""
        self.assertIn("۳ خانواده", self.f["lines_source"])
        self.assertEqual(drafts.check("این گروه ۳ خانواده دارد", self.f), [])
        self.assertNotEqual(drafts.check("همین حالا ۹۷ درصد تخفیف", self.f), [])
        self.assertEqual(drafts.check("برنامهٔ پاییزِ ۱۴۰۵ را ببینید", self.f), [])          # سال ادعای عددی نیست
        self.assertNotEqual(drafts.check("۱۴۰۵ مشتری به ما اعتماد کرده‌اند", self.f), [])

    def test_unpriced_imported_product_is_not_free(self):
        """محصولی که قیمتش «استعلام» است رایگان حساب نمی‌شود (واردشده از سایت: قیمتِ صفر یعنی منتشرنشده)."""
        Product.objects.filter(store=self.store).update(marketing_notes="قیمت و موجودی در سایت منتشر نشده؛ استعلام")
        self.assertTrue(all(not p["free"] for p in facts_mod.store_facts(self.store)["products"]))


class LineProducersTests(TestCase):
    """اجرای واقعیِ تولیدکننده‌ها (سرورِ پردازش خاموش): متن همان لحظه، کارهای GPU در صفِ ماندگار."""

    def setUp(self):
        """برنامهٔ خط‌ها برای فروشگاهِ ساختگی."""
        from django.utils import timezone

        from apps.compute.models import ComputeNode

        self.owner, self.store, _p = make_store(products=False, name="آبیاریِ نمونه")
        make_catalog(self.store)
        # سرورِ پردازشِ «شناخته‌شده ولی خاموش» (همان وضعیتِ واقعی: DESKTOP-EAFBTGQ از ۱۱/۱۳ خاموش است)؛ بدونِ گرهٔ ثبت‌شده موشن خودش به رندرِ سایت می‌رود
        ComputeNode.objects.create(name="N-OFF", last_seen=timezone.now() - dt.timedelta(days=3),
                                   capabilities={"agent": "2.99", "kinds": ["motion.render", "thumb.bg", "photo.edit"], "motion_render": True, "motion": {"state": "ready"}, "photo": True})
        self.plan, _ = planner.ensure_plan(self.store, self.owner, start=clock.today_tehran() + dt.timedelta(days=1), key=lines.KEY)

    def run_kind(self, kind: str) -> PlanItem:
        """فقط کارهای یک نوع را اجرا می‌کند و اولین کارِ آن نوع را برمی‌گرداند."""
        runner.run_plan(self.plan, force=True, kinds_only={kind})
        return self.plan.items.filter(kind=kind).order_by("day", "order").first()

    def test_caption_becomes_a_campaign_task_once(self):
        """کپشنِ خط یک کارِ بوردِ کمپین است (پیش‌نویس)؛ اجرای دوباره دومی نمی‌سازد."""
        item = self.run_kind("line_post")
        self.assertEqual(item.status, S.DRAFTED)
        n = CampaignTask.objects.filter(store=self.store).count()
        self.assertEqual(n, 2)
        self.assertIn("شیرآلات", item.draft)
        self.assertEqual(refs.of_type(item, "campaign_task")[0]["id"], CampaignTask.objects.filter(store=self.store).order_by("id").first().pk)
        self.run_kind("line_post")
        self.assertEqual(CampaignTask.objects.filter(store=self.store).count(), n)

    def test_two_week_plan_does_not_borrow_line_captions(self):
        """کپشنِ هر خط کارِ برنامهٔ خودش می‌ماند: «پستِ» برنامهٔ دو هفته آن را به‌عنوانِ کارِ آزادِ قدیمی برنمی‌دارد (ترتیبِ اجرای دو برنامه فرقی نمی‌کند)."""
        self.run_kind("line_post")
        line_ids = {str(t.pk) for t in CampaignTask.objects.filter(store=self.store)}
        starter, _ = planner.ensure_plan(self.store, self.owner, start=clock.today_tehran() + dt.timedelta(days=1), key="starter")
        runner.run_plan(starter, force=True, kinds_only={"post"})
        self.assertTrue(starter.items.filter(kind="post").exists())
        self.assertFalse(line_ids & refs.linked_ids(starter, "campaign_task"), "برنامهٔ دو هفته کپشنِ خط‌ها را قرض گرفت")

    def test_catalog_has_only_the_products_of_its_line(self):
        """کاتالوگِ هر خط سندِ جدایی است با محصول‌های همان دسته؛ هر خط سندِ خودش را دارد (نه اشتراکِ یک سند)."""
        from apps.design_studio.models import DesignDoc

        runner.run_plan(self.plan, force=True, kinds_only={"line_catalog"})
        items = list(self.plan.items.filter(kind="line_catalog").order_by("day"))
        ids = [refs.of_type(i, "design_doc") for i in items]
        self.assertTrue(all(ids), [i.last_error for i in items])
        self.assertEqual(len({r[0]["id"] for r in ids}), 2)
        self.assertEqual(DesignDoc.objects.filter(store=self.store, kind="catalog").count(), 2)

    def test_reel_and_poster_wait_for_the_node_durably(self):
        """ریلز و پوستر وقتی گره خاموش است خطا نیستند: رندر/تامنیل ساخته می‌شود و منتظرِ سرورِ پردازش در صفِ ماندگار است."""
        from apps.compute.models import ComputeJob

        reel = self.run_kind("line_reel")
        self.assertEqual(reel.status, S.WAITING_NODE, reel.last_error)
        self.assertTrue(refs.of_type(reel, "motion_render"))
        poster = self.run_kind("line_poster")
        self.assertIn(poster.status, (S.WAITING_NODE, S.DRAFTED, S.READY), poster.last_error)
        self.assertTrue(refs.of_type(poster, "thumbnail"))
        self.assertTrue(ComputeJob.objects.filter(store=self.store, state=ComputeJob.State.QUEUED).exists())          # صفِ ماندگار (برای روشن‌شدنِ گره)

    def test_poster_uses_the_real_product_photo_when_there_is_one(self):
        """پوسترِ خطی که محصولِ عکس‌دار دارد روی همان عکس ساخته می‌شود (سبکِ «محصولِ قهرمان»)."""
        from apps.thumbs.models import Thumbnail

        self.run_kind("line_poster")
        t = Thumbnail.objects.filter(store=self.store).order_by("id").first()
        self.assertIsNotNone(t)
        self.assertTrue((t.spec or {}).get("subject"), t.spec)


class FlagshipShapeTests(TestCase):
    """محصولِ شاخصِ هر خط: کالای خیلی باریک (لوله) شاخص نمی‌شود، چون پوستر رویش کم‌جلوه است."""

    def test_wide_pipe_photo_is_skipped_for_a_compact_one(self):
        """دو محصولِ عکس‌دار در یک دسته: اولی (پرسایزتر) عکسِ بسیار باریک دارد ⇒ دومی که جمع‌وجور است شاخص می‌شود؛ ``light`` ترتیبِ قدیمی را نگه می‌دارد."""
        owner, store, _p = make_store(products=False, name="آبیاریِ نمونه")
        cat = Category.objects.create(store=store, name="اتصال")

        def shot(w, h):
            """عکسِ شفافِ w×h با یک مستطیلِ پُر به اندازهٔ کلِ بوم."""
            buf = io.BytesIO()
            Image.new("RGBA", (w, h), (200, 30, 30, 255)).save(buf, "PNG")
            return buf.getvalue()

        for name, nv, (w, h) in (("شلنگ بلند", 5, (300, 30)), ("زانو", 2, (80, 70))):
            p = Product.objects.create(store=store, category=cat, name=name, price=0)
            for k in range(nv):
                ProductVariant.objects.create(product=p, name=f"سایز {k}", sku=f"{name}{k}", stock_quantity=0)
            ProductImage.objects.create(product=p, is_main=True, image=ContentFile(shot(w, h), name="p.png"))
        self.assertEqual(lines.top_lines(store)[0]["product_name"], "زانو")
        self.assertEqual(lines.top_lines(store, light=True)[0]["product_name"], "شلنگ بلند")


class PosterSubjectTests(TestCase):
    """حالتِ سوژهٔ پوستر: عکسِ شفافِ کالا ⇒ «برش» (auto)، عکسِ کامل ⇒ «photo»."""

    def poster_subject(self, image_bytes: bytes) -> dict:
        """فروشگاهی با یک دسته و یک محصولِ عکس‌دار می‌سازد، پوستر را اجرا می‌کند و ``spec.subject`` ِ تامنیل را برمی‌گرداند."""
        from django.utils import timezone

        from apps.compute.models import ComputeNode
        from apps.thumbs.models import Thumbnail

        owner, store, _p = make_store(products=False, name="آبیاریِ نمونه")
        ComputeNode.objects.create(name="N-OFF", last_seen=timezone.now() - dt.timedelta(days=3), capabilities={"agent": "2.99", "kinds": ["thumb.bg"], "photo": True})
        cat = Category.objects.create(store=store, name="آبپاش")
        prod = Product.objects.create(store=store, category=cat, name="آبپاش نمونه", price=0)
        ProductVariant.objects.create(product=prod, name="سایز ۱", sku="X1", stock_quantity=0)
        ProductImage.objects.create(product=prod, is_main=True, image=ContentFile(image_bytes, name="p.png"))
        plan, _ = planner.ensure_plan(store, owner, start=clock.today_tehran() + dt.timedelta(days=1), key=lines.KEY)
        runner.run_plan(plan, force=True, kinds_only={"line_poster"})
        return Thumbnail.objects.filter(store=store).order_by("id").first().spec["subject"]

    def test_transparent_product_photo_is_used_as_a_cutout(self):
        """عکسِ کالا با پس‌زمینهٔ شفاف (مثلِ عکس‌های سایتِ کارخانه) «برش» حساب می‌شود، نه عکسِ قاب‌دارِ روی زمینهٔ سیاه."""
        buf = io.BytesIO()
        im = Image.new("RGBA", (80, 60), (0, 0, 0, 0))
        for x in range(25, 55):
            for y in range(15, 45):
                im.putpixel((x, y), (200, 40, 40, 255))
        im.save(buf, "PNG")
        self.assertEqual(self.poster_subject(buf.getvalue())["mode"], "auto")

    def test_opaque_product_photo_stays_a_photo(self):
        """عکسِ کاملِ بی‌شفافیت به‌صورتِ عکس می‌آید (برشِ سنگین روی سایت اجرا نمی‌شود)."""
        self.assertEqual(self.poster_subject(_png())["mode"], "photo")


class LinePlanApiTests(TestCase):
    """API: پارامترِ ``plan`` ِ برنامه (starter | lines)."""

    def setUp(self):
        """کاربرِ مالک و فروشگاهِ ساختگی."""
        self.owner, self.store, _p = make_store(products=False, name="آبیاریِ نمونه")
        make_catalog(self.store)
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.url = f"/api/v1/stores/{self.store.pk}/marketing-plan/"

    def test_create_and_read_the_lines_plan_separately(self):
        """ساختنِ برنامهٔ خط‌ها با ``plan=lines``؛ برنامهٔ دو هفته جدا می‌ماند؛ کلیدِ نامعتبر ۴۰۰ است."""
        r = self.api.post(self.url, {"action": "create", "plan": "lines"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["plan"]["key"], "lines")
        self.assertEqual(len(r.json()["plan"]["items"]), 9)
        self.assertIsNone(self.api.get(self.url).json()["plan"])                              # «starter» هنوز ساخته نشده
        got = self.api.get(self.url + "?plan=lines").json()["plan"]
        self.assertEqual(got["key"], "lines")
        self.assertTrue(any(re.search("خط", i["kind_label"]) or "line_" in i["kind"] for i in got["items"]))
        self.assertEqual(self.api.post(self.url, {"action": "create", "plan": "bogus"}, format="json").status_code, 400)

    def test_lines_can_be_picked_through_the_api(self):
        """بدنهٔ POST می‌تواند ``lines`` (نامِ دسته‌ها) بدهد؛ فقط همان خط‌ها کار می‌گیرند."""
        r = self.api.post(self.url, {"action": "create", "plan": "lines", "lines": ["اتصالات"]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(len(r.json()["plan"]["items"]), 5)
