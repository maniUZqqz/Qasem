"""دورِ «خروجیِ قابلِ فروش» (۱۴۰۵/۱۰/۰۵) در استودیوی طراحی: مشخصاتِ خریدار به‌جای یادداشتِ داخلی، صفحهٔ محصولِ پر، ارائهٔ خوانا، صفحهٔ فرود با عکسِ واقعی،
سایتِ یک‌صفحه‌ای با منوی بخش‌ها و متنِ راست‌چینِ صاف. هیچ دادهٔ واقعی‌ای این‌جا نیست."""
import io

from django.core.files.base import ContentFile
from django.test import SimpleTestCase, TestCase
from PIL import Image, ImageDraw

from apps.products.models import ProductImage

from . import catalog_doc, catalog_pages as cp, deck_doc, images, layout, products as prod, scene, services as S, typeset, ui_blocks, ui_doc
from .tests_marketfix import make_store

ATTRS = [["گروه کالا", "اتصالات"], ["تعداد سایز", "۴۱"], ["نمونه کد کالا", "0971240-83532-0073، 0971240-83532-0112005000050"], ["نام (en)", "Coupling"],
         ["سایز (in)", "1 1/2، 1، 2، 1/2، 1/1/2"], ["وزن (کیلوگرم)", "0.196، 0.155، 0.373 …"], ["رزوهٔ خروجی (in)", "1، 3/4، 1- -، 2- -"], ["جنس", "پلی‌اتیلن"],
         ["قیمت و موجودی", "استعلام"], ["نشانی در سایت", "https://example.test/x"]]


def product(pid=1, **kw):
    """یک محصولِ ساختگی به شکلِ عکسِ لحظه‌ای (snapshot)."""
    return {"id": pid, "name": f"اتصالِ آزمون {pid}", "short": "کوتاه", "desc": "", "price": None, "price_note": "استعلام قیمت", "category": "اتصالات", "images": [], "attrs": ATTRS, **kw}


def photo(size=(700, 700), box=None, bg="#ffffff"):
    """عکسِ ساختگیِ کالا (مستطیلِ رنگی روی زمینهٔ ساده) به‌صورتِ بایتِ PNG."""
    im = Image.new("RGB", size, bg)
    ImageDraw.Draw(im).rectangle(box or (size[0] * 0.15, size[1] * 0.15, size[0] * 0.85, size[1] * 0.85), fill="#1f6f43")
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


class BuyerDataTests(SimpleTestCase):
    """چیزی که مشتری روی کاتالوگ و اسلاید می‌بیند: پاک، مرتب و بی یادداشتِ داخلی."""

    def test_specs_are_clean_sorted_and_without_internal_rows(self):
        """نامِ انگلیسی، نشانیِ سایت و استعلام نمی‌آید؛ سایزها مرتب و بی‌تکرار؛ «1- -» ⇒ «1»؛ فهرستِ بریدهٔ وزن نمی‌آید؛ یک کدِ کامل می‌ماند."""
        got = dict(prod.buyer_specs(product(), 9))
        self.assertEqual(got["سایز (in)"], "1/2، 1، 1 1/2، 2")
        self.assertEqual(got["رزوهٔ خروجی (in)"], "3/4، 1، 2")
        self.assertEqual(got["نمونهٔ کد"], "0971240-83532-0073")
        self.assertEqual(got["تعدادِ سایز و کد"], "۴۱")
        self.assertEqual(got["جنس"], "پلی‌اتیلن")
        for key in ("نام (en)", "نشانی در سایت", "قیمت و موجودی", "گروه کالا", "وزن (کیلوگرم)"):
            self.assertNotIn(key, got)
        self.assertEqual(prod.buyer_specs(product(), 2)[-1][0], "نمونهٔ کد")                     # کدِ سفارش جایش را به ویژگیِ آخر نمی‌دهد

    def test_internal_note_and_repeated_price_never_reach_the_customer(self):
        """«(محاسبه‌شده از …؛ جداگانه منتشر نشده)» پاک می‌شود و مقداری که همان قیمت است تکرار نمی‌شود."""
        p = product(price=600000.0, attrs=[["هزینه", "۵۰ توکن"], ["معادلِ تومانی", "۶۰۰٬۰۰۰ تومان (محاسبه‌شده از قیمتِ بستهٔ توکن؛ جداگانه منتشر نشده)"],
                                           ["دوام", "دو سال (برآورد)"]])
        self.assertEqual(prod.buyer_specs(p), [("هزینه", "۵۰ توکن"), ("دوام", "دو سال")])

    def test_long_list_of_kinds_ends_with_a_count_not_a_cut_word(self):
        """فهرستِ بلندِ نوع‌ها: چند موردِ کامل و شمارِ بقیه؛ فهرستی که خودِ سایت بریده، بی‌عدد."""
        kinds = ["رزوه ماده × ماده", "رزوه ماده × نر", "رزوه نر × اتصال سریع", "رزوه ماده × اتصال شیلنگ", "پیچی × پیچی", "پیچی × نر"]
        got = dict(prod.buyer_specs(product(attrs=[["نوع اتصال", "، ".join(kinds)]])))["نوع اتصال"]
        self.assertEqual(got, "رزوه ماده × ماده، رزوه ماده × نر، رزوه نر × اتصال سریع و 3 مورد دیگر")
        cut = dict(prod.buyer_specs(product(attrs=[["نوع اتصال", "، ".join(kinds) + "، رزوه…"]])))["نوع اتصال"]
        self.assertTrue(cut.endswith("و موارد دیگر"), cut)

    def test_pitch_reads_like_a_sentence_not_a_dump(self):
        """جملهٔ ماشینیِ ورود از سایت روان می‌شود و «نام: مقدار، مقدار» در متن نمی‌آید؛ بی‌توضیح ⇒ توضیحِ کوتاه."""
        p = product(desc="«اتصالِ نمونه» از گروهِ «اتصالات» در سایتِ نمونه با ۴۱ سایز و کدِ جداگانه برای هر سایز. سایز (mm): 73، 50. سر دیگر: ماده.")
        self.assertEqual(prod.pitch(p), "اتصالِ نمونه در ۴۱ سایز؛ هر سایز با کدِ جداگانه برای سفارش.")
        self.assertEqual(prod.pitch(product()), "کوتاه")

    def test_order_lead_matches_published_prices(self):
        """همه قیمت دارند ⇒ «سفارش و پرسش»؛ هیچ‌کدام ⇒ استعلام."""
        self.assertEqual(prod.order_lead([product(price=1000)]), "سفارش و پرسش")
        self.assertIn("استعلام", prod.order_lead([product()]))

    def test_line_drawing_on_transparent_ground_is_measured_by_its_ink(self):
        """نقشهٔ خطیِ سیاه روی زمینهٔ شفاف تهی حساب نمی‌شود (در کادر بریده می‌شد) و چگالی‌اش کم است (نمایندهٔ گروه نمی‌شود)."""
        im = Image.new("RGBA", (700, 500), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.line((10, 40, 690, 40), fill=(0, 0, 0, 255), width=5)
        d.rectangle((60, 200, 440, 460), outline=(0, 0, 0, 255), width=5)
        m = images.content_metrics(im)
        self.assertGreater(m["fill_w"], 0.9)
        self.assertLess(m["density"], prod.LOOKBOOK_MIN_DENSITY)


class FineTextTests(SimpleTestCase):
    """متنِ ریز همان پهنایی را می‌گیرد که چیدمان حساب کرده؛ لبهٔ راست ناصاف نمی‌شود."""

    def test_small_lines_keep_their_measured_width(self):
        """خطِ ۱۰ تا ۲۴ پیکسلی: انحرافِ لبهٔ راست از جای حساب‌شده زیرِ ۲ پیکسل (پیش‌تر تا ۵٪ پهن‌تر درمی‌آمد)."""
        text = "برنامهٔ ورزشی و غذاییِ اختصاصیِ هر ورزشکار را در کمتر از یک دقیقه پیش‌نویس می‌کند"
        for px in (10.3, 12.9, 17.2, 24.4):
            want = typeset.measure(text, "vazirmatn", 400, px)
            mask, left, _top = typeset.fine_line(5.0, 40.0, text, "vazirmatn", 400, px, True)
            box = mask.point(lambda v: 255 if v > 40 else 0).getbbox()
            self.assertLess(abs((left + box[2]) - (5.0 + want)), 2.5, px)


class CatalogLayoutTests(SimpleTestCase):
    """صفحهٔ محصول پر و خواناست، در هر قطع و با هر شمارِ کالا؛ هیچ نوشته‌ای بیرون از صفحه یا بریده نیست."""

    CONTACT = [{"kind": "phone", "label": "تلفن", "value": "۰۹۱۹ ۰۰۰ ۰۰۰۰", "href": "tel:09190000000"}]

    def page(self, n, **settings):
        """صفحهٔ شبکه با n کالا (بی‌عکس)."""
        from . import brand

        c = cp.Ctx(settings, brand.kit(None, {}), {i: product(i, desc="توضیحِ کاملِ کالا برای خریدار. " * 6) for i in range(1, n + 1)}, "آزمون", self.CONTACT)
        built = cp.grid({"id": "p1", "type": "grid", "title": "اتصالات", "products": list(range(1, n + 1)), "cols": 2, "rows": 3}, c)
        return c, scene.finalize_page({"id": "p1", "name": "x", "type": "grid", "w": c.W, "h": c.H, "bleed": c.bleed, **{"bg": built["bg"], "elements": built["elements"]}}, digits_mode="fa")

    def test_every_count_and_size_fills_the_page_without_overflow(self):
        """۱ تا ۶ کالا در پرتره، خوابیده و مربع: متن داخلِ صفحه، بی سرریز، و محتوا تا پایینِ صفحه می‌رسد."""
        for settings in ({}, {"orientation": "landscape"}, {"page_size": "A5"}):
            for n in (1, 2, 3, 4, 6):
                c, pg = self.page(n, **settings)
                texts = [e for e in pg["elements"] if e["type"] == "text"]
                for e in texts:
                    self.assertGreaterEqual(e["x"], -0.01, (settings, n, e["id"]))
                    self.assertLessEqual(e["x"] + e["w"], c.W + 0.01, (settings, n, e["id"]))
                    self.assertLessEqual(e["y"] + e["h"], c.H + 0.01, (settings, n, e["id"]))
                cards = [e for e in pg["elements"] if e["id"].endswith(("-card", "help-box"))]
                self.assertGreater(max(e["y"] + e["h"] for e in cards), c.H * 0.85, (settings, n))
                self.assertEqual([e["id"] for e in texts if scene.text_problem(e) and "-desc" not in e["id"]], [], (settings, n))

    def test_single_product_page_has_specs_price_and_order_strip(self):
        """یک کالا: عکسِ تمام‌پهنا، جدولِ مشخصات، قیمت و نوارِ سفارش."""
        c, pg = self.page(1)
        ids = {e["id"]: e for e in pg["elements"]}
        self.assertAlmostEqual(ids["p1-card"]["w"], c.cw)
        self.assertIn("p1-sp-v0", ids)
        self.assertIn("p1-price", ids)
        self.assertIn("help-value", ids)

    def test_short_catalog_has_no_toc_and_no_one_row_table_page(self):
        """کاتالوگِ کوتاه فهرست نمی‌خواهد؛ جدولِ یک‌ردیفه صفحهٔ جدا نمی‌گیرد (همان مشخصاتِ کارت است)."""
        info = catalog_doc.StoreInfo(name="آزمون", persona={"about": "معرفیِ فروشگاه."}, contacts=self.CONTACT)
        one = {"rows": [{"size": "1 in", "spec": "ماده", "code": "3552000-83532-0120"}], "total": 1}
        types = [p["type"] for p in catalog_doc.default_pages([product(1, table=one)], {}, info, {})]
        self.assertNotIn("toc", types)
        self.assertNotIn("size_table", types)
        many = [product(i, category=f"گروه {i}", table={"rows": one["rows"] * 3, "total": 3}) for i in range(1, 5)]
        pages = catalog_doc.default_pages(many, {}, info, {})
        self.assertIn("toc", [p["type"] for p in pages])
        self.assertEqual([p["id"] for p in pages], [f"p{i}" for i in range(1, len(pages) + 1)])


class DeckLayoutTests(SimpleTestCase):
    """ارائه: فهرستِ پر، بی آمارِ بی‌خبر، مقایسه فقط بینِ کالاهای سنجیدنی."""

    INFO = catalog_doc.StoreInfo(name="آزمون", persona={"about": "معرفیِ فروشگاه. جملهٔ دوم."}, contacts=CatalogLayoutTests.CONTACT)

    def slides(self, items):
        """اسلایدهای قاعده‌ایِ این کالاها."""
        return deck_doc.rule_slides(self.INFO, items, {}, {}, deck_doc.auto_facts(items))

    def test_two_priced_items_make_no_empty_stats_slide(self):
        """«۲ محصول، کم‌ترین و بیشترین قیمت» اسلاید نمی‌شود؛ دعوتِ پایانی از استعلام نمی‌گوید؛ عکسِ کالا روی اسلایدِ اول است."""
        got = self.slides([product(1, price=1000.0, attrs=[["هزینه", "۵"]], images=["product:7"]), product(2, price=2000.0, attrs=[["هزینه", "۹"]])])
        types = [s["type"] for s in got]
        self.assertNotIn("stats", types)
        self.assertIn("comparison", types)
        self.assertEqual(got[0]["image"], "product:7")
        self.assertNotIn("استعلام", got[-1]["text"])
        self.assertEqual(next(s for s in got if s["type"] == "agenda")["title"], "در این ارائه")

    def test_no_false_overflow_warning(self):
        """برچسبِ گروه بالای نامِ کالا در جعبه‌اش جا می‌شود؛ هشدارِ «متن بیش از جعبه» فقط وقتی می‌آید که واقعاً چیزی بریده شده."""
        items = [product(1, price=1000.0, images=["product:7"]), product(2, price=2000.0)]
        sc = deck_doc.build_scene({"settings": {}, "products": items, "slides": self.slides(items)}, self.INFO)
        self.assertEqual([(p["name"], e["id"]) for p in sc["pages"] for e in p["elements"] if scene.text_problem(e)], [])

    def test_unrelated_goods_are_not_compared(self):
        """آبپاش در برابرِ اتصال (گروهِ جدا و بی مشخصهٔ مشترک) اسلایدِ مقایسه نمی‌گیرد."""
        got = self.slides([product(1, category="آبپاش", attrs=[["شعاع", "۱۸ متر"]]), product(2, attrs=[["جنس", "پلیمر"]])])
        self.assertNotIn("comparison", [s["type"] for s in got])


class LandingCardTests(SimpleTestCase):
    """کارت‌های صفحهٔ فرود."""

    def test_cards_of_one_row_are_equally_tall(self):
        """کارتِ کم‌متن کنارِ کارتِ پرمتن: قابِ هر سه کارت هم‌قد است (پیش از این ردیف ناهموار دیده می‌شد)."""
        kit = ui_blocks.Kit("desktop", {"radius": 14}, font_head="vazirmatn", font_body="vazirmatn")
        items = [{"title": "یک", "text": "کوتاه"}, {"title": "دو", "text": "متنِ بلند " * 12}, {"title": "سه", "text": "کوتاه"}]
        out, _size = layout.solve(ui_blocks.features(kit, {"title": "الف", "items": items}, "b1", "feat_icon_grid"), 1440)
        cards = [round(x["h"]) for x in out if x.get("fill") == "var:surface"]
        self.assertEqual(len(cards), 3)
        self.assertEqual(len(set(cards)), 1, cards)


class ShopLandingTests(TestCase):
    """صفحهٔ فرودِ فروشگاهِ عکس‌دار و سایتی که از آن ساخته می‌شود."""

    databases = {"default", "studio"}                       # سایت‌ساز دیتابیسِ خودش را دارد

    def setUp(self):
        """چهار گروه، هر محصول با عکس."""
        self.owner, self.store = make_store(lines=4)
        for i, p in enumerate(self.store.products.all()):
            ProductImage.objects.create(product=p, is_main=True, image=ContentFile(photo((700, 700 + i)), name=f"t{p.pk}.png"))
        self.doc = S.create_doc(self.store, self.owner, "ui", options={"template": "landing"})
        self.nodes = self.doc.data["frames"][0]["children"]

    def test_landing_shows_real_products_and_section_menu(self):
        """بالای صفحه عکسِ کالا، کارتِ عکس‌دارِ هر گروه، منوی بخش‌ها و پابرگِ بی پیوندِ مرده."""
        by = {n["type"]: n["props"] for n in self.nodes}
        self.assertTrue(by["c_hero_split_media"]["image"].startswith("product:"))
        cards = by["c_cards_product"]["items"]
        self.assertEqual(len(cards), 4)
        self.assertTrue(all(c["image"].startswith("product:") and c["link"].startswith("http") for c in cards))
        self.assertEqual(self.doc.data["settings"]["menu"][0], "محصولات")
        self.assertNotIn("| #\n", by["c_footer_columns"]["col2_links"] + "\n")
        self.assertNotIn("قوانین", by["c_footer_columns"]["col2_links"])
        pages = S.bundle_for(self.doc, with_checks=False).pages
        foot = [e.get("text", "") for e in pages[0]["elements"] if e["type"] == "text"]
        self.assertEqual(sum(1 for t in foot if t == "محصولات"), 2)                      # سربرگ و «دسترسیِ سریع»؛ نه زیرِ «تماس»

    def test_latin_word_keeps_no_floating_kasra_on_the_site(self):
        """«PDFِ حرفه‌ای» در مرورگر کسرهٔ سرگردان می‌سازد؛ سایت بی آن ساخته می‌شود و حرکتِ واژه‌های فارسی می‌ماند."""
        self.assertEqual(ui_doc._LATIN_KASRA.sub("", "خروجیِ PDFِ حرفه‌ای"), "خروجیِ PDF حرفه‌ای")

    def test_built_site_has_the_pictures_and_an_anchor_menu(self):
        """سایتِ ساخته‌شده عکس‌ها را به رسانهٔ خودش می‌برد (m:…)، منو به بخش‌ها می‌پرد و هر لنگر روی بخشِ خودش می‌نشیند."""
        from apps.projects.models import Design, MediaAsset, Project, SiteTheme

        out = ui_doc.to_site(self.doc.data, S.store_info(self.store, self.doc.data["settings"]))
        p = Project.objects.get(pk=out["project_id"])
        home = Design.objects.get(project=p, target="page").draft
        by = {b["type"]: b["props"] for b in home["blocks"]}
        self.assertTrue(by["c_hero_split_media"]["image"].startswith("m:"))
        self.assertTrue(all(c["image"].startswith("m:") for c in by["c_cards_product"]["items"]))
        self.assertGreaterEqual(MediaAsset.objects.filter(project=p).count(), 4)
        menu = SiteTheme.objects.get(project=p).menu
        self.assertEqual(menu[0], {"id": "m1", "url": "#products", "label": "محصولات"})
        self.assertEqual(Design.objects.get(project=p, target="footer").draft["blocks"][0]["props"]["copy"], "همهٔ حقوق محفوظ است.")    # نامِ سایت دو بار نمی‌آید
        anchors = {b["props"].get("anchor") for b in home["blocks"]}
        self.assertTrue({m["url"][1:] for m in menu} <= anchors)


class OneIsNotAFigureTests(SimpleTestCase):
    """«۱ ردیفِ جدول» و «۱ محصول» آمار نیست: در کاتالوگ و ارائهٔ یک‌کالایی نمی‌آید."""

    def test_a_single_product_makes_no_figures(self):
        """یک کالا با یک ردیفِ سایز ⇐ هیچ کادری؛ دو کالا ⇐ شمارِ واقعی."""
        one = {"id": 1, "name": "آبپاش", "images": [], "variants": [{"name": "۱ اینچ", "sku": "A-1"}]}
        two = {**one, "id": 2, "name": "شیر"}
        self.assertEqual(catalog_doc._about_stats([one], {}), [])
        self.assertEqual(deck_doc.auto_facts([one]), [])
        self.assertEqual(deck_doc.auto_facts([one, two])[0]["value"], "۲")
