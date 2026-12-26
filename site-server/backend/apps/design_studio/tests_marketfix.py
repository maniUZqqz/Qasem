"""دورِ «آمادگیِ بازار» (۱۲/۰۵) در استودیوی طراحی: پشتِ جلدِ لمس‌شدنی با QR و برچسبِ فارسی، جدولِ سایز و کد برای هر خانواده، رقمِ لاتین برای نشانی/کد،
آمارِ واقعیِ ارائه و مقایسهٔ بی‌ویژگیِ داخلی، قالبِ صفحهٔ فرودِ فروشگاهی. هیچ دادهٔ واقعی‌ای این‌جا نیست."""
import json

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase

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


class ServiceLandingTests(TestCase):
    """کسب‌وکارِ خدماتی با «دانشِ برند» ⇒ صفحهٔ فرودِ پرشده، بی‌متنِ جای‌نگهدار و بی‌قیمتِ نمونه (آزمونِ واقعیِ ۱۲/۲۶ روی چغر)."""

    RULES = ("۱) کارِ ما چیست؟\n- برنامه‌سازِ دستی: مربی خودش جلسه‌ها را می‌چیند؛ ویرایش رایگان است.\n- خروجیِ چاپی: فایلِ PDF با نشانِ خودتان.\n"
             "- نشانی‌ها: سایت example.test\n\n۲) چهار قدم تا شروع\n۱. ثبت‌نام: ساختِ حساب در یک دقیقه.\n۲. واردکردنِ اطلاعات: تجهیزات و غذاها.\n۳. تولیدِ برنامه: پیش‌نویس آماده می‌شود.\n\n"
             "۳) پرسش‌های پرتکرار\n- این چیست؟ دستیارِ مربی است.\n- برای چه کسی است؟ مربی‌های باشگاه.\n")

    def test_landing_is_filled_from_the_shop_knowledge(self):
        """گام‌ها، پرسش‌ها و ویژگی‌های خودِ فروشگاه در صفحه است؛ «تیترِ اصلی را این‌جا بنویس» و بلوکِ قیمت نیست."""
        from unittest import mock

        info = mock.Mock(store=object(), persona={"about": "دستیارِ مربی‌ها", "business": "نرم‌افزار"}, contacts=[{"kind": "website", "label": "سایت", "value": "example.test", "href": "https://example.test/"}])
        info.name = "نمونه"
        know = {"steps": [{"title": "ثبت‌نام", "text": "ساختِ حساب"}, {"title": "شروع", "text": "برنامه بسازید"}],
                "faq": [{"q": "این چیست؟", "a": "دستیارِ مربی"}, {"q": "برای کیست؟", "a": "مربی‌ها"}], "objections": []}
        points = [{"title": "برنامه‌سازِ دستی", "text": "خودِ مربی می‌چیند"}, {"title": "خروجیِ چاپی", "text": "فایلِ PDF"}]
        with mock.patch("apps.mktplan.knowledge.facts_from_store", return_value=know), mock.patch("apps.mktplan.knowledge.points_from_store", return_value=points), \
                mock.patch.object(ui_doc, "_lines_for", return_value=[]), mock.patch.object(ui_doc, "_tagline", return_value="برنامه در یک دقیقه"):
            blocks = ui_doc.starter_blocks("landing", info)
        text = json.dumps(blocks, ensure_ascii=False)
        for want in ("برنامه در یک دقیقه", "ثبت‌نام", "این چیست؟", "برنامه‌سازِ دستی", "https://example.test/"):
            self.assertIn(want, text)
        self.assertNotIn("این‌جا بنویس", text)
        self.assertNotIn("c_price_three_tier", text)

    def test_points_come_only_from_the_shop_text(self):
        """«- عنوان: توضیح» خوانده می‌شود؛ خطِ نشانی ویژگی نیست؛ بی‌پروفایل ⇒ خالی."""
        from types import SimpleNamespace

        from apps.mktplan import knowledge

        shop = SimpleNamespace(profile=SimpleNamespace(business_rules=self.RULES))
        self.assertEqual([p["title"] for p in knowledge.points_from_store(shop)], ["برنامه‌سازِ دستی", "خروجیِ چاپی"])
        self.assertEqual(knowledge.points_from_store(SimpleNamespace()), [])

    def test_texts_are_never_cut_inside_a_word(self):
        """جملهٔ کامل، وگرنه واژهٔ کامل؛ کوتاه‌تر از حد دست نمی‌خورد."""
        self.assertEqual(ui_doc._fit("نرم‌افزار و خدمات برای مربیان ورزشی", 30), "نرم‌افزار و خدمات برای مربیان")
        self.assertEqual(ui_doc._fit("جملهٔ اول کامل است. جملهٔ دوم جا نمی‌شود", 30), "جملهٔ اول کامل است.")
        self.assertEqual(ui_doc._fit("کوتاه", 30), "کوتاه")
        self.assertEqual(ui_doc._fit(None, 30), "")


class CataloguePriceLineTests(SimpleTestCase):
    """خطِ «سفارش» در کاتالوگ با قیمت‌های چاپ‌شده می‌خواند (کاتالوگِ چغر قیمت داشت و می‌نوشت «قیمت با استعلام»)."""

    def _lead(self, prices):
        """خطِ آخرِ «دربارهٔ ما» برای کالاهایی با این قیمت‌ها (None = بی‌قیمت)."""
        from types import SimpleNamespace

        from apps.design_studio.catalog_doc import about_extras

        info = SimpleNamespace(persona={}, contacts=[{"kind": "phone", "label": "تلفن", "value": "۰۲۱"}])
        return about_extras(info, [{"name": f"کالا {i}", "price": p} for i, p in enumerate(prices)], [])[-1]

    def test_line_follows_the_prices(self):
        """آزمون: همه قیمت‌دار، بعضی، هیچ‌کدام."""
        self.assertIn("سفارش و پرسش", self._lead([600_000, 300_000]))
        self.assertIn("بقیهٔ کالاها با استعلام", self._lead([600_000, None]))
        self.assertIn("قیمت و موجودی با استعلام", self._lead([None, None]))


class WholePictureTests(SimpleTestCase):
    """۴٫۴۷: کالا و نوشتهٔ عکس در کاتالوگ و ارائه بریده نمی‌شود، و یک کالا کارتِ کوچک در صفحهٔ خالی نمی‌گیرد."""

    TALL = {"w": 600, "h": 900, "alpha": True, "fill_w": 0.8, "fill_h": 1.0, "density": 0.4, "plain": 0.9}
    TUBE = {"w": 900, "h": 900, "alpha": False, "fill_w": 0.9, "fill_h": 0.2, "density": 0.1, "plain": 1.0}
    COMIC = {"w": 1600, "h": 900, "alpha": False, "fill_w": 1.0, "fill_h": 1.0, "density": 0.8, "plain": 0.3}

    def src(self, q):
        """منبعِ عکسِ ساختگی که برای هر عکس همین کیفیت را می‌دهد."""
        return type("Src", (), {"quality": staticmethod(lambda ref: q)})()

    def test_the_crop_rule(self):
        """کالای بلند ⇒ کامل؛ لولهٔ باریکِ وسطِ عکس ⇒ پر کردنِ کادر عیبی ندارد؛ پوستر فقط با بُرشِ کم؛ بی اطلاعات ⇒ مثلِ قبل."""
        from . import images
        self.assertTrue(images.crop_cuts(self.TALL, 200, 100))
        self.assertFalse(images.crop_cuts(self.TUBE, 200, 100))
        self.assertTrue(images.crop_cuts(self.COMIC, 100, 100))
        self.assertFalse(images.crop_cuts(self.COMIC, 200, 100))
        self.assertFalse(images.crop_cuts(None, 200, 100))

    def ctx(self, q, n=1):
        """زمینهٔ کاتالوگ با n کالا."""
        from . import brand, catalog_pages as cp
        kit = brand.kit(None, {})
        items = {i: {"id": i, "name": "کالا", "images": ["x"], "price": 1000} for i in range(1, n + 1)}
        return cp, cp.Ctx({}, kit, items, "آزمون", [], src=self.src(q))

    def test_cover_and_grid(self):
        """جلد: کالای شفاف روی کارتِ سفید و کامل، پوستر قابی به نسبتِ خودش؛ شبکه: یک کالا کارتِ پهن و عکسِ کامل."""
        cp, c = self.ctx(self.TALL)
        els = {e["id"]: e for e in cp.cover({"image": "x", "title": "ک"}, c)["elements"]}
        self.assertEqual(els["hero"]["fit"], "contain")
        self.assertIn("hero-card", els)
        grid = {e["id"]: e for e in cp.grid({"products": [1]}, c)["elements"]}
        self.assertEqual(grid["p1-img"]["fit"], "contain")
        self.assertAlmostEqual(grid["p1-card"]["w"], c.cw)
        cp, c = self.ctx(self.COMIC)
        hero = next(e for e in cp.cover({"image": "x", "title": "ک"}, c)["elements"] if e["id"] == "hero")
        self.assertAlmostEqual(hero["w"] / hero["h"], 1600 / 900, places=2)

    def test_deck_picture(self):
        """اسلاید: کالای شفاف کارتِ سفید می‌گیرد؛ پوسترِ پهن در کادرِ ایستاده قابِ خودش را؛ بی منبع ⇒ رفتارِ پیشین."""
        from . import deck_slides as ds
        kw = {"radius": 4, "shadow": None}
        get = lambda q: ds._picture(type("C", (), {"src": self.src(q) if q else None})(), "a", 0, 0, 100, 160, "x", **kw)  # noqa: E731
        self.assertEqual([e["type"] for e in get(self.TALL)], ["rect", "image"])
        self.assertAlmostEqual(get(self.COMIC)[0]["h"], 100 * 900 / 1600)
        self.assertEqual((get(None)[0]["h"], get(None)[0]["fit"]), (160, "cover"))
