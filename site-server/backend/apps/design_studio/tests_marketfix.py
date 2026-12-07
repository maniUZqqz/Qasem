"""دورِ «آمادگیِ بازار» (۱۲/۰۵) در استودیوی طراحی: پشتِ جلدِ لمس‌شدنی با QR و برچسبِ فارسی، جدولِ سایز و کد برای هر خانواده، رقمِ لاتین برای نشانی/کد،
آمارِ واقعیِ ارائه و مقایسهٔ بی‌ویژگیِ داخلی، قالبِ صفحهٔ فرودِ فروشگاهی. هیچ دادهٔ واقعی‌ای این‌جا نیست."""
from django.contrib.auth.models import User
from django.test import TestCase

from apps.products.models import Category, Product, ProductAttribute
from apps.stores.models import Store, StoreProfile

from . import brand, catalog_doc, catalog_pages as cp, deck_doc, products as prod, services as S, typeset, ui_doc

TABLE = """«لولهٔ نمونه» از گروهِ «نمونه» با ۴ سایز و کدِ جداگانه.
جدولِ سایز و کد (۳ ردیفِ اول از ۴ ردیفِ سایت):
• PE100 · 63 mm · 26 · 1 m — 0973141-81001-9034
• 75 mm · نر · رزوه‌ای ماده · 2 1/2 in — 0971240-83532-0073
• 90 mm · ماده — 0971240-83532-0112009000090
… و ۱ ردیفِ دیگر در سایت؛ جدولِ کامل و قیمت با استعلام."""


def make_store(*, lines: int = 4):
    """فروشگاهِ ساختگی با تلفن/واتساپ/سایت، چند دسته، هر محصول با جدولِ سایز و کدِ ثبت‌شده (قیمتِ منتشرنشده)."""
    owner = User.objects.create_user(f"ds-{User.objects.count()}", password="x")
    store = Store.objects.create(
        owner=owner, name="ABAone", brand_name_fa="اباوان", business_type="آبپاش و اتصالات", description="آبپاش و اتصالاتِ آبیاری.\nگروه‌های کالا در سایت: الف — ۳ خانواده.",
        target_audience="کشاورزان", contact={"phone": "09190000000", "email": "a@example.test"},
        social_links={"website": "https://abaone.test", "whatsapp": "https://wa.me/989190000000", "instagram": "https://www.instagram.com/abaone_test/"})
    StoreProfile.objects.update_or_create(store=store, defaults={"pronunciations": {"ABAone": "اباوان"}})
    store = Store.objects.get(pk=store.pk)
    for i in range(lines):
        cat = Category.objects.create(store=store, name=f"گروه {i + 1}")
        for k in range(2):
            p = Product.objects.create(store=store, category=cat, name=f"محصول {i + 1}-{k + 1}", short_description="کوتاه", description=TABLE, price=0,
                                       marketing_notes="قیمت منتشر نشده؛ استعلام")
            ProductAttribute.objects.create(product=p, key="نام (en)", value="Sample")
            ProductAttribute.objects.create(product=p, key="سایز (mm)", value=f"{50 + k * 25}")
            ProductAttribute.objects.create(product=p, key="نشانی در سایت", value=f"https://abaone.test/p/{i}-{k}")
    return owner, store


class ContactsAndBackCoverTests(TestCase):
    """پشتِ جلد: برچسبِ فارسی، پیوندِ لمس‌شدنی با رقمِ لاتین، QR؛ نامِ فارسیِ برند."""

    def test_contacts_have_persian_labels_and_latin_hrefs(self):
        """بدونِ «whatsapp/website» انگلیسی؛ تلفن با رقمِ فارسی چاپ و با رقمِ لاتین لمس می‌شود؛ تلفن و واتساپِ یک شماره یک ردیف است."""
        _o, store = make_store()
        cs = brand.contacts(store)
        labels = [c["label"] for c in cs]
        self.assertTrue(all(any("؀" <= ch <= "ۿ" for ch in lb) for lb in labels), labels)
        phone = next(c for c in cs if c["kind"] == "phone")
        self.assertEqual(phone["label"], "تلفن و واتساپ")
        self.assertEqual(phone["value"], "۰۹۱۹ ۰۰۰ ۰۰۰۰")
        self.assertEqual(phone["href"], "tel:09190000000")
        self.assertEqual(phone["wa"], "https://wa.me/989190000000")
        self.assertEqual(next(c for c in cs if c["kind"] == "website")["value"], "abaone.test")
        self.assertEqual(next(c for c in cs if c["kind"] == "instagram")["value"], "@abaone_test")

    def test_back_page_links_are_latin_and_has_a_qr(self):
        """هیچ نشانیِ «wa.me/۹۸۹…» با رقمِ فارسی نمی‌ماند؛ ردیف‌ها پیوند دارند؛ QR (دست‌کم چند ده مستطیلِ تیره) و برچسبِ اسکن هست."""
        owner, store = make_store()
        doc = S.create_doc(store, owner, "catalog")
        sc = catalog_doc.build_scene(doc.data, S.store_info(store, doc.data["settings"]), S.image_source(store))
        back = sc["pages"][-1]
        self.assertEqual(back["type"], "back")
        links = [e["link"]["url"] for e in back["elements"] if e.get("link")]
        self.assertIn("tel:09190000000", links)
        self.assertIn("https://abaone.test", links)
        self.assertFalse([t for t in (e.get("text", "") for e in back["elements"]) if "wa.me/۹" in t or "whatsapp" in t or "website" in t.lower()])
        qr_els = [e for e in back["elements"] if e.get("role") == "qr"]
        try:
            import segno  # noqa: F401

            self.assertGreater(len(qr_els), 20)
            self.assertTrue(any("اسکن" in e.get("text", "") for e in back["elements"]))
        except ImportError:
            self.assertEqual(qr_els, [])
        self.assertEqual(back["name"], "اباوان")


class DigitsTests(TestCase):
    """رقمِ فارسی برای متنِ خوانا؛ نشانی، دامنه، تلفنِ بلند و کدِ کالا لاتین می‌ماند."""

    def test_typeset_digits_protects_machine_readable_tokens(self):
        """«۱۲ عدد» فارسی؛ wa.me/…، abaone.net، 09190000000، 0971240-83532-0073 و PE100 دست‌نخورده؛ اعشار/هزارگان فارسی."""
        out = typeset.digits("12 عدد؛ https://wa.me/989190000000 و abaone.net و 09190000000 و 0971240-83532-0073 و PE100 و 12.5 و 1,300", "fa")
        self.assertIn("۱۲ عدد", out)
        for keep in ("https://wa.me/989190000000", "abaone.net", "09190000000", "0971240-83532-0073", "PE100"):
            self.assertIn(keep, out)
        self.assertIn("۱۲٫۵", out)
        self.assertIn("۱٬۳۰۰", out)
        self.assertEqual(typeset.digits("12", "en"), "12")


class SizeTableTests(TestCase):
    """جدولِ سایز و کدِ هر خانواده از دادهٔ ثبت‌شدهٔ محصول؛ صفحهٔ جدا؛ کدها لاتین."""

    def test_size_table_parsing(self):
        """سایز = اولین بخشِ «عدد + واحد»؛ بقیه مشخصات؛ کد پس از «—»؛ جمعِ سایت از «از N ردیف»؛ محصولِ بی‌جدول ⇒ None."""
        tb = prod.size_table({"desc": TABLE})
        self.assertEqual([(r["size"], r["spec"]) for r in tb["rows"]], [("63 mm", "PE100 · 26 · 1 m"), ("75 mm", "نر · رزوه‌ای ماده · 2 1/2 in"), ("90 mm", "ماده")])
        self.assertEqual(tb["rows"][0]["code"], "0973141-81001-9034")
        self.assertEqual((tb["shown"], tb["total"]), (3, 4))
        self.assertIn("جدولِ کامل", tb["note"])
        self.assertIsNone(prod.size_table({"desc": "توضیحِ ساده"}))

    def test_catalog_has_a_size_table_page_per_family_with_latin_codes(self):
        """هر محصولِ دارای جدول یک صفحهٔ size_table؛ متنِ کد بعد از finalize رقمِ لاتین می‌ماند؛ فهرست فقط صفحه‌های اول را دارد؛ صفحهٔ بی‌جدول «خالی» گزارش می‌شود."""
        owner, store = make_store()
        doc = S.create_doc(store, owner, "catalog")
        specs = [p for p in doc.data["pages"] if p["type"] == "size_table"]
        self.assertEqual(len(specs), 8)
        sc = catalog_doc.build_scene(doc.data, S.store_info(store, doc.data["settings"]), S.image_source(store))
        page = next(p for p in sc["pages"] if p["type"] == "size_table")
        texts = [e.get("text", "") for e in page["elements"] if e["type"] == "text"]
        self.assertIn("0973141-81001-9034", texts)
        self.assertIn("۶۳ mm", texts)
        self.assertEqual(len(sc["toc"]), len([p for p in sc["pages"] if p["type"] not in ("cover", "toc", "divider")]))
        data = {**doc.data, "pages": doc.data["pages"] + [{"id": "px", "type": "size_table", "product": doc.data["products"][0]["id"]}]}
        data["products"] = [{**doc.data["products"][0], "desc": "بی‌جدول", "table": None}] + doc.data["products"][1:]       # جدولِ ساخت‌یافته هم نباشد = محصولِ بی‌جدول
        empty = catalog_doc.empty_pages(data, catalog_doc.build_scene(data, S.store_info(store, data["settings"]), S.image_source(store)))
        self.assertTrue(any(e["id"] == "px" for e in empty))

    def test_about_page_shows_real_stats_not_invented_ones(self):
        """صفحهٔ «دربارهٔ ما» عددهای واقعی دارد: خانواده، گروه و ردیفِ جدول؛ «گروه‌های کالا در سایت» در متنش نیست."""
        owner, store = make_store()
        doc = S.create_doc(store, owner, "catalog")
        about = next(p for p in doc.data["pages"] if p["type"] == "text")
        labels = {s["label"] for s in about["stats"]}
        self.assertIn("خانوادهٔ کالا در این کاتالوگ", labels)
        self.assertEqual([x["value"] for x in about["stats"] if "خانواده" in x["label"]], ["۸"])
        self.assertFalse([p for p in about["paragraphs"] if p.startswith("گروه‌های کالا")])


class DeckAndRebuildTests(TestCase):
    """ارائه: آمارِ واقعیِ سایت، مقایسهٔ بی‌ویژگیِ داخلی، دعوتِ نهایی با راهِ تماس؛ بازسازیِ جا."""

    def test_deck_facts_use_size_table_totals_and_comparison_skips_internal_attrs(self):
        """«۸ خانواده» و جمعِ ردیف‌های جدول (نه «۸ محصولِ ثبت‌شده»)؛ ستونِ «نام (en)» و قیمتِ استعلامی در مقایسه نیست؛ CTA تلفن دارد."""
        owner, store = make_store()
        items = prod.snapshot(store)
        facts = deck_doc.auto_facts(items)
        self.assertEqual([f["value"] for f in facts][0], "۸")
        self.assertIn("ردیفِ جدولِ سایز و کد", [f["label"] for f in facts])
        cols = deck_doc._comparison_columns(items[:2])
        self.assertTrue(all("نام (en)" not in p and "قیمت" not in p for c in cols for p in c["points"]))
        self.assertTrue(any("سایز (mm)" in p for c in cols for p in c["points"]))
        doc = S.create_doc(store, owner, "deck")
        cta = next(s for s in doc.data["slides"] if s["type"] == "cta")
        self.assertIn("۰۹۱۹", cta["text"])
        self.assertEqual(cta["link"], "https://abaone.test")

    def test_rebuild_doc_in_place_uses_today_generators(self):
        """بازسازیِ سندِ قاعده‌ای: جدولِ سایز اضافه می‌شود، rev بالا می‌رود، عنوانِ جلدِ لاتین ⇒ فارسی؛ سندِ دستی دست نمی‌خورد."""
        owner, store = make_store()
        doc = S.create_doc(store, owner, "catalog", options={"size_tables": False, "settings": {"title": "ABAone"}})
        self.assertEqual([p for p in doc.data["pages"] if p["type"] == "size_table"], [])
        S.rebuild_doc(doc)
        doc.refresh_from_db()
        self.assertGreater(len([p for p in doc.data["pages"] if p["type"] == "size_table"]), 0)
        self.assertEqual(doc.data["settings"]["title"], "اباوان")
        self.assertEqual(doc.rev, 2)
        doc.source = doc.Source.MANUAL
        doc.save()
        with self.assertRaises(S.DesignError):
            S.rebuild_doc(doc)


class LandingTemplateTests(TestCase):
    """صفحهٔ فرود: فروشگاهِ کالا قالبِ فروشگاهی با دادهٔ واقعی می‌گیرد؛ بدونِ متنِ جای‌نگهدارِ SaaS و بدونِ «بسته‌ها»."""

    def test_shop_gets_a_real_data_landing_without_placeholder_copy(self):
        """سه خط ⇒ shop_blocks: گروه‌های کالا با شمارِ واقعی، دکمهٔ استعلام با wa.me لاتین؛ نه «تیترِ اصلی را این‌جا بنویس» نه c_price_three_tier."""
        owner, store = make_store(lines=4)
        doc = S.create_doc(store, owner, "ui", options={"template": "landing"})
        nodes = doc.data["frames"][0]["children"]
        types = [n["type"] for n in nodes]
        self.assertNotIn("c_price_three_tier", types)
        blob = str([n["props"] for n in nodes])
        self.assertNotIn("تیترِ اصلی", blob)
        self.assertNotIn("قیمتِ نمونه", blob)
        self.assertIn("https://wa.me/989190000000", blob)
        feat = next(n for n in nodes if n["type"] == "c_feat_icon_grid")
        self.assertGreaterEqual(len(feat["props"]["items"]), 3)

    def test_non_shop_keeps_the_generic_starter(self):
        """فروشگاهِ کم‌خط همان قالبِ پیشین را می‌گیرد (رفتارِ قبلی نمی‌شکند)."""
        owner, store = make_store(lines=1)
        self.assertFalse(ui_doc.is_product_shop(S.store_info(store)))
        doc = S.create_doc(store, owner, "ui", options={"template": "landing"})
        self.assertIn("c_price_three_tier", [n["type"] for n in doc.data["frames"][0]["children"]])


class PlaceholderAndPriceTests(TestCase):
    """جعبهٔ خالیِ بی‌عکس نامِ کالا را می‌نویسد؛ سلولِ قیمتِ خالی «—» یا هزینهٔ ثبت‌شده."""

    def test_price_fallback_never_empty(self):
        """بی‌قیمت: هزینهٔ ثبت‌شده (۵۰ توکن) یا «—»؛ «استعلام قیمت» همان؛ «معادلِ تومانی» هرگز جایگزین نمی‌شود."""
        ctx = cp.Ctx({}, {"palette": {}, "fonts": {"heading": "x", "body": "x"}}, {}, "x", [])
        self.assertEqual(ctx.price({"price": None, "attrs": [["هزینه", "50 توکن"]]}), "۵۰ توکن")
        self.assertEqual(ctx.price({"price": None, "attrs": [["معادلِ تومانی", "x"]]}), "—")
        self.assertEqual(ctx.price({"price": None, "price_note": "استعلام قیمت"}), "استعلام قیمت")
