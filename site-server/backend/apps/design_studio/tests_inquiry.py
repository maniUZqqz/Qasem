"""کاتالوگ و ارائه برای محصولِ «استعلام قیمت» (قیمتِ صفرِ منتشرنشده): «رایگان» چاپ نمی‌شود، فهرستِ قیمت ساخته نمی‌شود؛ قیمتِ صفرِ واقعاً رایگان همان‌طور می‌ماند؛
گزینهٔ ``image_fit`` عکسِ بلند را در شبکه بی‌برش می‌گذارد."""
import json

from apps.products.models import Product

from . import products as prod, services
from .tests_docs import Base

NOTE = "قیمت و موجودی در سایت منتشر نشده؛ مشتری را به استعلام هدایت کنید و قیمت نگویید."


class InquiryBase(Base):
    """فروشگاهِ آزمونِ استودیو با محصول‌هایی که قیمتشان «استعلام» است."""

    def setUp(self):
        """همهٔ محصول‌های فروشگاهِ آزمون را بی‌قیمتِ «استعلام» می‌کند (جز یکی که واقعاً رایگان است)."""
        super().setUp()
        Product.objects.filter(store=self.store).update(price=0, marketing_notes=NOTE)
        self.free = self.products[2]
        Product.objects.filter(pk=self.free.pk).update(marketing_notes="بستهٔ رایگانِ آزمایشی")

    def scene_text(self, doc) -> str:
        """همهٔ صفحه‌های صحنهٔ سند (نه تنظیمات: مقدارِ پیش‌فرضِ «zero_price_label» آن‌جا می‌ماند و چاپ نمی‌شود) به‌صورتِ یک رشته برای جست‌وجو."""
        return json.dumps(services.scene_public(self.doc_obj(doc))["pages"], ensure_ascii=False)

    def doc_obj(self, doc):
        """شیءِ DesignDoc از پاسخِ API."""
        from .models import DesignDoc

        return DesignDoc.objects.get(pk=doc["id"])


class SnapshotTests(InquiryBase):
    """عکسِ لحظه‌ایِ محصول‌ها."""

    def test_inquiry_products_get_no_price_and_a_note_while_free_and_priced_stay(self):
        """استعلامی ⇒ price=None + price_note؛ صفرِ بدونِ نشانه همان ۰ می‌ماند؛ قیمتِ مثبت دست‌نخورده."""
        Product.objects.filter(pk=self.products[0].pk).update(price=600000, marketing_notes="")
        rows = {r["id"]: r for r in prod.snapshot(self.store)}
        self.assertIsNone(rows[self.products[1].pk]["price"])
        self.assertEqual(rows[self.products[1].pk]["price_note"], "استعلام قیمت")
        self.assertEqual(rows[self.free.pk]["price"], 0.0)
        self.assertNotIn("price_note", rows[self.free.pk])
        self.assertEqual(rows[self.products[0].pk]["price"], 600000.0)
        self.assertNotIn("price_note", rows[self.products[0].pk])


class CatalogAndDeckTests(InquiryBase):
    """چاپِ قیمت در کاتالوگ و ارائه."""

    def test_catalog_prints_inquiry_label_and_has_no_price_list_page(self):
        """کاتالوگِ فروشگاهِ همه‌استعلامی: «استعلام قیمت» روی کارت‌ها، هیچ «رایگان»ی و هیچ صفحهٔ «فهرستِ قیمت»."""
        Product.objects.filter(pk=self.free.pk).update(marketing_notes=NOTE)
        doc = self.make("catalog")
        self.assertFalse([p for p in doc["data"]["pages"] if p["type"] == "price_list"])
        text = self.scene_text(doc)
        self.assertIn("استعلام قیمت", text)
        self.assertNotIn("رایگان", text)

    def test_a_really_free_product_still_prints_the_zero_label(self):
        """محصولِ واقعاً رایگان (بدونِ نشانهٔ «استعلام») همچنان برچسبِ صفر را می‌گیرد؛ هم‌زمان استعلامی‌ها «استعلام قیمت»."""
        doc = self.make("catalog", settings={"zero_price_label": "رایگانِ واقعی"})
        text = self.scene_text(doc)
        self.assertIn("رایگانِ واقعی", text)
        self.assertIn("استعلام قیمت", text)

    def test_deck_product_slide_button_says_inquiry(self):
        """اسلایدِ محصولِ ارائه «استعلام قیمت» می‌نویسد، نه «رایگان»؛ ارائهٔ فقط‌استعلامی هیچ «رایگان»ی ندارد."""
        Product.objects.filter(pk=self.free.pk).update(marketing_notes=NOTE)
        doc = self.make("deck", use_ai=False)
        text = self.scene_text(doc)
        self.assertIn("استعلام قیمت", text)
        self.assertNotIn("رایگان", text)

    def test_image_fit_setting_is_cleaned_and_reaches_the_grid_images(self):
        """``image_fit``: فقط cover|contain؛ با «contain» عکسِ شبکه بی‌برش است و بی‌آن «cover» (رفتارِ پیشین)."""
        self.assertEqual(services.clean_catalog_settings({"image_fit": "contain"}), {"image_fit": "contain"})
        self.assertEqual(services.clean_catalog_settings({"image_fit": "weird"}), {"image_fit": "cover"})
        plain = self.make("catalog")
        self.assertEqual(plain["data"]["settings"]["image_fit"], "cover")
        fit = self.make("catalog", settings={"image_fit": "contain"})
        self.assertEqual(fit["data"]["settings"]["image_fit"], "contain")

        def fits(doc):
            """fitِ عنصرهای عکسِ محصول در صحنهٔ سند."""
            sc = services.scene_public(self.doc_obj(doc))
            return {e.get("fit") for pg in sc["pages"] for e in pg["elements"] if e.get("role") == "product-image" and e["id"].endswith("-img")}

        self.assertEqual(fits(fit), {"contain"})
        self.assertNotIn("contain", fits(plain))
