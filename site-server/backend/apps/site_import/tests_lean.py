"""آزمون‌های «ورودِ سبک»: گزینه‌ها، انتخابِ محصولِ مهم، فشرده‌سازیِ عکس، متنِ فشردهٔ سایز/کد، ورودِ سبک، بستهٔ فشرده و پاک‌کردنِ خزشِ خام.

بدونِ شبکه و بدونِ دادهٔ واقعی: سایتِ ساختگیِ «آکمه» (testkit) و عکس‌های ساختگی.
"""
from __future__ import annotations

import io
import json
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from PIL import Image

from apps.products.models import Category, Product, ProductAttribute, ProductImage, ProductVariant
from apps.stores.models import Store

from . import lean as L, services, snapshot as S, testkit as T
from .importer import Importer
from .lean import ImportOptions
from .models import SiteImport, SiteImportItem


def _png(size=(60, 40), color=(40, 160, 80), alpha=False) -> bytes:
    """عکسِ PNG ِ ساختگی (با یا بدونِ شفافیت)."""
    return T.png_bytes(color=color, size=size, alpha=alpha)


def _prod(name: str, cat: str, n: int, *, img: bool = True, desc: str = "") -> dict:
    """یک محصولِ ساختگیِ snapshot با n ردیفِ سایز در دستهٔ cat."""
    path = [{"name": cat, "url": f"https://x.example/products/{cat}"}]
    return {"url": f"https://x.example/products/{cat}/{name}", "name": name, "category_path": path, "description": desc, "images": ([{"url": f"https://x.example/m/{name}.png", "alt": ""}] if img else []),
            "variants": [{"sku": f"{name}-{i}", "name": f"{i} mm", "attrs": {"DN": str(i)}, "price": None} for i in range(n)], "attributes": {}, "price": None, "names": {}}


def _snap(prods: list[dict]) -> dict:
    """snapshotِ ساختگی با دسته‌های برگرفته از محصول‌ها."""
    cats = {}
    for p in prods:
        c = p["category_path"][-1]
        cats.setdefault(c["url"], {"url": c["url"], "name": c["name"], "parent": "", "depth": 0, "names": {}, "products": 0})["products"] += 1
    return {"categories": list(cats.values()), "products": prods, "counts": {"products": len(prods), "variants": sum(len(p["variants"]) for p in prods)}}


class OptionsTests(SimpleTestCase):
    """گزینه‌های ورودِ سبک: پیش‌فرض سبک، ``full()`` کامل، و بسته‌شدنِ ورودیِ ناامن به بازهٔ مجاز."""

    def test_defaults_are_lean(self):
        """پیش‌فرض: ۴۸ محصول، یک عکسِ WebP ِ ≤۱۲۰۰px با کیفیتِ ۸۰، بدونِ ردیفِ سایز، خزشِ خام نمی‌ماند."""
        o = ImportOptions()
        self.assertEqual((o.max_products, o.max_images, o.image_max_px, o.image_format, o.image_quality, o.variant_rows, o.keep_raw), (48, 1, 1200, "webp", 80, 0, False))
        self.assertFalse(o.is_full)

    def test_full_is_the_old_behaviour(self):
        """``full()``: بی‌سقفِ محصول، ردیفِ سایز، عکسِ اصلی‌اندازه (قالبِ قدیمی)، خزشِ خام می‌ماند."""
        o = ImportOptions.full()
        self.assertTrue(o.is_full)
        self.assertEqual((o.max_images, o.image_max_px, o.image_format, o.variant_rows, o.keep_raw), (8, 0, "auto", 400, True))

    def test_from_dict_clamps_and_ignores_junk(self):
        """مقدارِ بیرون از بازه بسته می‌شود، کلیدِ ناشناس و مقدارِ بی‌معنی نادیده؛ ``full: true`` پایه را کامل می‌کند."""
        o = ImportOptions.from_dict({"max_products": 99999, "max_images": 0, "image_max_px": 5, "image_quality": 1, "image_format": "bmp", "nope": 1, "variant_rows": "x"})
        self.assertEqual((o.max_products, o.max_images, o.image_max_px, o.image_quality, o.image_format, o.variant_rows), (400, 1, 320, 40, "webp", 0))
        self.assertTrue(ImportOptions.from_dict({"full": True}).is_full)
        self.assertEqual(ImportOptions.from_dict({"full": True, "max_products": 10}).max_products, 10)
        self.assertEqual(ImportOptions.from_dict(None), ImportOptions())
        self.assertEqual(ImportOptions.from_dict(ImportOptions().to_dict()), ImportOptions())


class SelectionTests(SimpleTestCase):
    """انتخابِ محصولِ مهم: چرخشی بینِ دسته‌ها، عکس‌دار و پرسایز اول، بی‌تکرارِ هم‌نام."""

    def test_round_robin_keeps_every_line_visible(self):
        """با سقفِ ۶ هر سه دسته نماینده دارند و دستهٔ بزرگ همهٔ سقف را نمی‌بلعد."""
        prods = [_prod(f"a{i}", "A", 10 + i) for i in range(10)] + [_prod(f"b{i}", "B", 5) for i in range(3)] + [_prod("c0", "C", 2)]
        got = L.select_products(_snap(prods), 6)
        cats = [p["category_path"][-1]["name"] for p in got]
        self.assertEqual(len(got), 6)
        self.assertEqual({c: cats.count(c) for c in "ABC"}, {"A": 3, "B": 2, "C": 1})

    def test_inside_a_line_big_size_table_and_described_first_and_no_image_last(self):
        """در هر دسته: عکس‌دار ⇒ امتیاز (جدولِ بزرگ‌تر یا دارای توضیحِ سایت) ⇒ نام؛ محصولِ بی‌عکس آخر."""
        prods = [_prod("small", "A", 2), _prod("big", "A", 60), _prod("noimg", "A", 90, img=False), _prod("described", "A", 12, desc="کاربرد دارد")]
        got = L.select_products(_snap(prods), 3)
        self.assertEqual([p["name"] for p in got], ["big", "described", "small"])

    def test_minor_parts_like_gaskets_are_not_the_face_of_a_line(self):
        """واشر/گسکت حتی با سایزِ زیاد بعد از کالای اصلی می‌آید؛ «پکینگی» (اتصالِ پکینگی) جانبی حساب نمی‌شود."""
        prods = [_prod("واشر آب‌بندی", "A", 30), _prod("سه راهی", "A", 5), _prod("اتصال سریع پکینگی", "A", 4)]
        self.assertEqual([p["name"] for p in L.select_products(_snap(prods), 2)], ["سه راهی", "اتصال سریع پکینگی"])

    def test_same_name_in_a_line_is_taken_once_and_small_site_takes_all(self):
        """محصولِ هم‌نام در همان دسته دوباره نمی‌آید؛ اگر کلِ محصول‌ها از سقف کمتر باشد همه می‌آیند."""
        prods = [_prod("شیر", "A", 5), _prod("شیر", "A", 3), _prod("زانو", "A", 2)]
        snap = _snap(prods)
        snap["products"][1]["url"] += "-2"
        self.assertEqual([p["name"] for p in L.select_products(snap, 2)], ["شیر", "زانو"])
        self.assertEqual(len(L.select_products(snap, 10)), 3)
        self.assertEqual(len(L.select_products(snap, 0)), 3)

    def test_slim_snapshot_keeps_site_totals_and_drops_empty_categories(self):
        """سبک‌کردن: شمارِ واقعیِ سایتِ هر دسته (families/variants) ثبت می‌شود حتی برای دسته‌ای که محصولش رفت؛ دستهٔ بی‌محصول حذف؛ ردیفِ سایز کوتاه ولی ``variant_total`` واقعی."""
        prods = [_prod("a0", "A", 100), _prod("a1", "A", 50), _prod("b0", "B", 3)]
        slim = L.slim_snapshot(_snap(prods), ImportOptions(max_products=1, compact_rows=10))
        self.assertEqual([p["name"] for p in slim["products"]], ["a0"])
        self.assertEqual([c["name"] for c in slim["categories"]], ["A"])
        self.assertEqual(slim["category_totals"]["https://x.example/products/A"], {"families": 2, "variants": 150})
        self.assertEqual(slim["category_totals"]["https://x.example/products/B"], {"families": 1, "variants": 3})
        p = slim["products"][0]
        self.assertEqual((len(p["variants"]), p["variant_total"], len(p["images"])), (10, 100, 1))
        self.assertEqual(slim["counts"]["products"], 3)                        # شمارِ واقعیِ سایت دست‌نخورده
        again = L.slim_snapshot(slim, ImportOptions(max_products=1, compact_rows=10))
        self.assertEqual(again["category_totals"], slim["category_totals"])    # اجرای دوباره بی‌ضرر
        self.assertEqual(again["products"][0]["variant_total"], 100)

    def test_full_options_keep_everything(self):
        """ورودِ کامل: همهٔ محصول‌ها و دسته‌ها می‌ماند."""
        prods = [_prod("a0", "A", 100), _prod("b0", "B", 3)]
        slim = L.slim_snapshot(_snap(prods), ImportOptions.full())
        self.assertEqual((len(slim["products"]), len(slim["categories"])), (2, 2))
        self.assertEqual(len(slim["products"][0]["variants"]), 100)


class ImageTests(SimpleTestCase):
    """فشرده‌سازیِ عکس: کوچک‌شدن به ۱۲۰۰px، WebP، شفافیت، و عبورِ عکسِ از پیش‌کوچک."""

    def test_big_png_becomes_a_small_webp_within_1200px(self):
        """PNG ِ ۳۰۰۰×۲۰۰۰ ⇒ WebP با بعدِ بزرگ ۱۲۰۰ و حجمِ کمتر."""
        raw = _png(size=(3000, 2000), color=(10, 120, 200))
        out, ext = L.convert_image(raw, ImportOptions())
        self.assertEqual(ext, "webp")
        im = Image.open(io.BytesIO(out))
        self.assertEqual((im.format, max(im.size)), ("WEBP", 1200))
        self.assertLess(len(out), len(raw))

    def test_transparency_is_kept(self):
        """عکسِ شفاف ⇒ WebP ِ دارای آلفا (برشِ محصول برای پوستر)."""
        im = Image.new("RGBA", (400, 300), (30, 160, 80, 255))
        im.paste((0, 0, 0, 0), (0, 0, 200, 300))                              # نیمهٔ چپ کاملاً شفاف (مثل کالای بریده‌شده)
        buf = io.BytesIO()
        im.save(buf, "PNG")
        out, ext = L.convert_image(buf.getvalue(), ImportOptions())
        self.assertEqual(ext, "webp")
        back = Image.open(io.BytesIO(out))
        self.assertEqual(back.mode, "RGBA")
        self.assertEqual((back.getpixel((10, 10))[3], back.getpixel((390, 290))[3]), (0, 255))

    def test_small_webp_passes_through_unchanged(self):
        """WebP ِ کوچکِ سایت که از نسخهٔ دوباره‌فشرده کوچک‌تر است همان بی‌تغییر می‌ماند (فشردنِ دوباره کیفیت را بی‌خود نمی‌برد)."""
        buf = io.BytesIO()
        Image.new("RGB", (300, 200), (200, 30, 30)).save(buf, "WEBP", quality=30, method=6)
        out, ext = L.convert_image(buf.getvalue(), ImportOptions(image_quality=95))
        self.assertEqual((out, ext), (buf.getvalue(), "webp"))

    def test_jpeg_option_alpha_falls_back_to_png_and_auto_is_legacy(self):
        """گزینهٔ jpeg: بدونِ شفافیت JPEG؛ با شفافیت PNG. ``auto``: همان رفتارِ قدیمی (PNG/JPEG، بدونِ کوچک‌کردن)."""
        self.assertEqual(L.convert_image(_png(size=(400, 300)), ImportOptions(image_format="jpeg"))[1], "jpg")
        self.assertEqual(L.convert_image(_png(size=(400, 300), alpha=True), ImportOptions(image_format="jpeg"))[1], "png")
        out, ext = L.convert_image(_png(size=(2000, 100)), ImportOptions.full())
        self.assertEqual((ext, Image.open(io.BytesIO(out)).size), ("jpg", (2000, 100)))

    def test_garbage_is_none(self):
        """بایتِ خراب ⇒ None، نه خطا."""
        self.assertIsNone(L.convert_image(b"not an image", ImportOptions()))


class CompactTableTests(SimpleTestCase):
    """متنِ فشردهٔ سایز و کد: از خودِ جدولِ سایت، با شمارِ واقعیِ ردیف‌ها و سقفِ نویسه."""

    def test_table_lists_rows_and_real_total(self):
        """«۳ ردیفِ اول از ۱۰۰ ردیفِ سایت» + ردیف‌ها + «… و ۹۷ ردیفِ دیگر در سایت»."""
        p = L._slim_product(_prod("x", "A", 100), ImportOptions(compact_rows=3))
        t = L.compact_table(p, 3)
        self.assertIn("۳ ردیفِ اول از ۱۰۰ ردیفِ سایت", t)
        self.assertIn("• 0 mm — x-0", t)
        self.assertIn("… و ۹۷ ردیفِ دیگر در سایت", t)
        self.assertNotIn("x-3", t)

    def test_complete_small_table_has_no_tail_and_zero_rows_gives_nothing(self):
        """جدولِ کامل و کوچک بی‌«ردیفِ دیگر»؛ ``rows=0`` یا بی‌ردیف ⇒ ''."""
        p = L._slim_product(_prod("x", "A", 2), ImportOptions())
        t = L.compact_table(p, 30)
        self.assertIn("(۲ ردیف)", t)
        self.assertNotIn("ردیفِ دیگر", t)
        self.assertEqual(L.compact_table(p, 0), "")
        self.assertEqual(L.compact_table({"variants": []}, 30), "")

    def test_character_limit(self):
        """از سقفِ نویسه نمی‌گذرد."""
        p = L._slim_product(_prod("long" * 10, "A", 200), ImportOptions(compact_rows=200))
        self.assertLessEqual(len(L.compact_table(p, 200, limit=300)), 300 + 200)


class LeanImporterTests(TestCase):
    """ورودِ سبک از سایتِ ساختگی: بی‌ردیفِ سایز، متنِ فشرده، یک عکسِ WebP، شمارِ واقعیِ دسته در SiteImportItem."""

    @classmethod
    def setUpTestData(cls):
        """خزشِ ساختگی + مالک."""
        cls.dir = T.write_crawl(Path(tempfile.mkdtemp(prefix="siteimp_")))
        cls.snap = json.loads((cls.dir / "snapshot.json").read_text(encoding="utf-8"))
        cls.owner = User.objects.create_user("owner-lean", password="x")

    def run_lean(self, **opts):
        """ورودِ سبک با گزینه‌های دلخواه ⇒ گزارش."""
        return Importer(self.snap, owner=self.owner, crawl_dir=self.dir, brief={}, options=ImportOptions(**opts)).run()

    def test_no_variant_rows_but_sizes_and_codes_are_kept_as_text(self):
        """هیچ ProductVariant ساخته نمی‌شود؛ جدولِ سایز/کد در توضیح، شمارِ واقعی و ستون‌ها در ویژگی‌ها می‌ماند."""
        res = self.run_lean()
        self.assertEqual(ProductVariant.objects.filter(product__store_id=res["store_id"]).count(), 0)
        p = Product.objects.get(store_id=res["store_id"], name="شیر توپی")
        self.assertIn("جدولِ سایز و کد (۳ ردیف)", p.description)
        self.assertIn("0100-002", p.description)
        attrs = dict(p.attributes.values_list("key", "value"))
        self.assertEqual(attrs["تعداد سایز"], "۳")
        self.assertIn("DN", attrs)
        self.assertEqual(attrs["نمونه کد کالا"], "0100-001، 0100-002، 0100-003")
        self.assertEqual(res["stats"]["variants"], 0)
        self.assertEqual(res["stats"]["site_variants"], 7)

    def test_one_webp_image_per_product(self):
        """فقط یک عکسِ WebP برای هر محصول (شیر توپی در سایت دو عکس دارد)؛ عکسِ اصلی علامت دارد."""
        res = self.run_lean()
        p = Product.objects.get(store_id=res["store_id"], name="شیر توپی")
        self.assertEqual(p.images.count(), 1)
        img = p.images.first()
        self.assertTrue(img.is_main)
        self.assertTrue(img.image.name.endswith(".webp"))
        self.assertEqual(Image.open(img.image.path).format, "WEBP")
        self.assertEqual(ProductImage.objects.filter(product__store_id=res["store_id"]).count(), 3)
        two = Importer(self.snap, owner=User.objects.create_user("o-lean2", password="x"), crawl_dir=self.dir, brief={}, options=ImportOptions(max_images=2)).run()
        self.assertEqual(Product.objects.get(store_id=two["store_id"], name="شیر توپی").images.count(), 2)

    def test_site_totals_are_remembered_per_category_even_when_products_are_skipped(self):
        """با سقفِ ۱ محصول: دستهٔ «اتصالات» بی‌محصول حذف می‌شود؛ شمارِ واقعیِ «شیرآلات» (۲ خانواده، ۵ کد) برای آمارِ پوستر در SiteImportItem می‌ماند."""
        res = self.run_lean(max_products=1)
        store = Store.objects.get(pk=res["store_id"])
        self.assertEqual(Product.objects.filter(store=store).count(), 1)
        self.assertEqual(list(Category.objects.filter(store=store).values_list("name", flat=True)), ["شیرآلات"])
        tot = services.category_totals(store)
        cat = Category.objects.get(store=store, name="شیرآلات")
        self.assertEqual((tot[cat.pk]["families"], tot[cat.pk]["variants"], tot[cat.pk]["imported"]), (2, 5, 1))
        self.assertEqual((res["stats"]["products"], res["stats"]["products_skipped"], res["stats"]["site_products"]), (1, 2, 3))

    def test_second_run_is_idempotent_and_keeps_text_and_images(self):
        """اجرای دوباره چیزی دوبرابر نمی‌کند (محصول ``unchanged``)."""
        first = self.run_lean()
        n = (Product.objects.count(), ProductImage.objects.count())
        second = Importer(self.snap, owner=self.owner, crawl_dir=self.dir, brief={}, options=ImportOptions(), store=Store.objects.get(pk=first["store_id"])).run()
        self.assertEqual((Product.objects.count(), ProductImage.objects.count()), n)
        self.assertEqual((second["stats"]["products_unchanged"], second["stats"]["products_new"]), (3, 0))

    def test_variant_rows_option_still_creates_some_rows(self):
        """``variant_rows=2``: هر محصول تا ۲ ردیف (برای کسی که ردیف می‌خواهد)؛ متنِ فشرده هم هست."""
        res = self.run_lean(variant_rows=2)
        p = Product.objects.get(store_id=res["store_id"], name="شیر توپی")
        self.assertEqual(p.variants.count(), 2)
        self.assertIn("جدولِ سایز و کد", p.description)

    def test_unpriced_products_stay_unpriced(self):
        """ورودِ سبک هم قیمت یا موجودی نمی‌سازد."""
        res = self.run_lean()
        for p in Product.objects.filter(store_id=res["store_id"]):
            self.assertEqual((float(p.price), p.stock_quantity), (0.0, 0))
            self.assertIn("استعلام", p.marketing_notes)


class PackAndPurgeTests(TestCase):
    """بستهٔ فشرده، ساختِ فروشگاه از روی بسته، و پاک‌کردنِ دادهٔ خامِ خزش."""

    @classmethod
    def setUpTestData(cls):
        """خزشِ ساختگی + مالک."""
        cls.raw = T.write_crawl(Path(tempfile.mkdtemp(prefix="siteimp_raw_")))
        cls.owner = User.objects.create_user("owner-pack", password="x")

    def test_pack_has_only_the_selected_images_and_a_small_snapshot(self):
        """بسته: فقط عکسِ محصول‌های انتخاب‌شده (WebP) + لوگو، یک snapshot.json کوچک؛ از خزشِ خام کم‌حجم‌تر."""
        out = Path(tempfile.mkdtemp(prefix="siteimp_pack_"))
        res = services.export_pack(self.raw, out, ImportOptions(max_products=2))
        self.assertEqual((res["products"], res["missing"]), (2, 0))
        snap = json.loads((out / "snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(len(snap["products"]), 2)
        self.assertTrue(snap["lean"])
        files = sorted(p.name for p in (out / "assets").iterdir())
        self.assertEqual(len(files), res["images"])
        self.assertTrue(all(f.endswith(".webp") for f in files))
        self.assertLess(sum(f.stat().st_size for f in (out / "assets").iterdir()), sum(f.stat().st_size for f in (self.raw / "assets").iterdir()))

    def test_store_is_built_from_the_pack_without_the_raw_crawl(self):
        """فروشگاه از روی بسته ساخته می‌شود؛ زیرِ NM_DATA_DIR فقط snapshot.json (نه pages/assets) می‌ماند و رکورد به بسته اشاره می‌کند."""
        pack = Path(tempfile.mkdtemp(prefix="siteimp_pack_"))
        services.export_pack(self.raw, pack, ImportOptions())
        data = Path(tempfile.mkdtemp(prefix="siteimp_data_"))
        out = data / "site_crawls" / "acme.example"
        with override_settings(NM_DATA_DIR=str(data)):
            rec = services.run_import(T.HOST + "/", owner=self.owner, source_dir=pack, brief={})
        self.assertEqual(rec.state, SiteImport.State.DONE)
        self.assertEqual(rec.crawl_dir, str(pack))
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["snapshot.json"])
        self.assertLess((out / "snapshot.json").stat().st_size, 200_000)
        self.assertEqual(Product.objects.filter(store=rec.store).count(), 3)
        self.assertEqual(ProductImage.objects.filter(product__store=rec.store).count(), 3)
        self.assertTrue(rec.store.logo)
        self.assertEqual(rec.stats["site_products"], 3)
        self.assertEqual(rec.stats["lean"]["max_products"], 48)

    def test_purge_raw_keeps_only_snapshot_and_refuses_foreign_folders(self):
        """purge_raw: زیرِ NM_DATA_DIR/site_crawls فقط pages/assets/index.json پاک می‌شود و snapshot.json می‌ماند؛ پوشهٔ بیرون از آن (مثلاً بسته) دست‌نخورده."""
        data = Path(tempfile.mkdtemp(prefix="siteimp_data_"))
        d = data / "site_crawls" / "h.example"
        for sub in ("pages", "assets"):
            (d / sub).mkdir(parents=True)
            (d / sub / "f.bin").write_bytes(b"x" * 100)
        (d / "index.json").write_text("{}")
        (d / "snapshot.json").write_text("{}")
        foreign = Path(tempfile.mkdtemp(prefix="siteimp_foreign_"))
        (foreign / "assets").mkdir()
        (foreign / "assets" / "keep.bin").write_bytes(b"y")
        with override_settings(NM_DATA_DIR=str(data)):
            self.assertGreaterEqual(services.purge_raw(d), 200)
            self.assertEqual(services.purge_raw(foreign), 0)
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["snapshot.json"])
        self.assertTrue((foreign / "assets" / "keep.bin").exists())

    def test_own_crawl_downloads_only_important_images_and_purges_raw(self):
        """خزشِ خودِ اجرا (سایتِ ساختگی): فقط عکسِ محصول‌های انتخاب‌شده گرفته می‌شود و بعد از ساخت، دادهٔ خام پاک و فقط snapshot.json می‌ماند."""
        data = Path(tempfile.mkdtemp(prefix="siteimp_data_"))
        fetcher = T.FakeFetcher()
        real = services.SiteCrawler

        def crawler(cfg, *a, **kw):
            """SiteCrawler با گیرندهٔ ساختگی (بی‌شبکه)."""
            return real(cfg, fetcher=fetcher)

        with override_settings(NM_DATA_DIR=str(data)), mock.patch.object(services, "SiteCrawler", crawler):
            rec = services.run_import(T.HOST + "/", owner=self.owner, languages=["fa", "en"], brief={}, options=ImportOptions(max_products=1))
        out = data / "site_crawls" / "acme.example"
        self.assertEqual(rec.state, SiteImport.State.DONE)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["snapshot.json"])
        media = [u for u in fetcher.log if "/media/" in u]
        self.assertEqual(len(media), 1)                                       # فقط یک عکس (یک محصولِ مهم × یک عکس)، نه همهٔ ۶ عکسِ سایت
        self.assertEqual(Product.objects.filter(store=rec.store).count(), 1)

    def test_keep_raw_keeps_the_crawl(self):
        """با ``keep_raw``: خزشِ خام و snapshotِ کامل می‌ماند."""
        data = Path(tempfile.mkdtemp(prefix="siteimp_data_"))
        fetcher = T.FakeFetcher()
        real = services.SiteCrawler

        def crawler(cfg, *a, **kw):
            """SiteCrawler با گیرندهٔ ساختگی."""
            return real(cfg, fetcher=fetcher)

        with override_settings(NM_DATA_DIR=str(data)), mock.patch.object(services, "SiteCrawler", crawler):
            services.run_import(T.HOST + "/", owner=self.owner, languages=["fa"], brief={}, options=ImportOptions(keep_raw=True))
        out = data / "site_crawls" / "acme.example"
        self.assertTrue((out / "pages").is_dir() and (out / "index.json").exists())
        self.assertEqual(len(json.loads((out / "snapshot.json").read_text(encoding="utf-8"))["products"]), 3)


class LinesUseSiteTotalsTests(TestCase):
    """برنامهٔ «خط‌های محصول» با فروشگاهِ سبک: آمارِ پوستر/کپشن شمارِ واقعیِ سایت است، نه شمارِ محصولِ شاخصِ آمده."""

    def test_line_stats_come_from_the_real_site_counts(self):
        """فروشگاه با یک محصولِ شاخص و بی‌ردیفِ سایز، ولی سایت ۲۹ خانواده و ۲۲۰ کد دارد ⇒ آمارِ خط همان ۲۹ و ۲۲۰ است."""
        from apps.mktplan import lines

        owner = User.objects.create_user("owner-lines", password="x")
        store = Store.objects.create(owner=owner, name="فروشگاهِ سبک")
        cat = Category.objects.create(store=store, name="اتصالات")
        p = Product.objects.create(store=store, category=cat, name="نمایندهٔ شاخص", price=0)
        ProductAttribute.objects.create(product=p, key="تعداد سایز", value="۳۳")
        SiteImportItem.objects.create(store=store, kind="category", source_url="https://x/c", object_id=cat.pk, data={"families": 29, "variants": 220, "imported": 1})
        ln = lines.top_lines(store)[0]
        self.assertEqual((ln["families"], ln["variants"]), (29, 220))
        self.assertEqual(lines.stats_text(ln), "۲۹ خانواده، ۲۲۰ کدِ کالا")
        self.assertEqual(ln["product_id"], p.pk)

    def test_without_site_import_data_counts_come_from_the_database(self):
        """فروشگاهی که از سایت ساخته نشده همان شمارِ خودِ دیتابیس را دارد (رفتارِ پیشین)."""
        from apps.mktplan import lines

        owner = User.objects.create_user("owner-lines2", password="x")
        store = Store.objects.create(owner=owner, name="فروشگاهِ دستی")
        cat = Category.objects.create(store=store, name="شیرآلات")
        p = Product.objects.create(store=store, category=cat, name="شیر", price=0)
        for i in range(3):
            ProductVariant.objects.create(product=p, name=f"s{i}", sku=f"S{i}")
        ln = lines.top_lines(store)[0]
        self.assertEqual((ln["families"], ln["variants"]), (1, 3))

    def test_flagship_is_by_real_size_count_when_there_are_no_rows(self):
        """بی‌ردیفِ سایز، محصولِ شاخص همانی است که «تعداد سایز»ِ بزرگ‌تری دارد."""
        from apps.mktplan import lines

        owner = User.objects.create_user("owner-lines3", password="x")
        store = Store.objects.create(owner=owner, name="فروشگاهِ سبک ۲")
        cat = Category.objects.create(store=store, name="اتصالات")
        small = Product.objects.create(store=store, category=cat, name="کوچک", price=0)
        big = Product.objects.create(store=store, category=cat, name="بزرگ", price=0)
        ProductAttribute.objects.create(product=small, key="تعداد سایز", value="۲")
        ProductAttribute.objects.create(product=big, key="تعداد سایز", value="۴۰")
        ln = lines.top_lines(store)[0]
        self.assertEqual(ln["product_name"], "بزرگ")
