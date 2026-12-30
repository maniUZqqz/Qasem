"""«استعلام قیمت» همه‌جا (sweep3): پرامپت‌های هوش مصنوعی، APIِ هستهٔ محصول، کاتالوگِ عاملِ فروش، فهرستِ shoot/طراحی، سایتِ تولیدشده و وارسیِ فقط‌خواندنی.

قاعده: محصولِ بی‌قیمتِ استعلامی (قیمتِ صفر + واژهٔ «استعلام») در هیچ پرامپتی «0.00 IRT» نمی‌نویسد؛ به‌جایش «NOT PUBLISHED — sold by inquiry» و راهِ تماسِ ثبت‌شدهٔ فروشگاه
می‌آید. محصولِ عادی و محصولِ واقعاً رایگان (قیمتِ صفرِ بدونِ نشانه) همان‌طور که بودند می‌مانند. هیچ آزمونی به شبکه یا مدلِ هوش مصنوعی وصل نمی‌شود.
"""
from decimal import Decimal
from types import SimpleNamespace

from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APITestCase

from apps.products import inquiry_audit
from apps.products.models import Product, ProductAttribute
from apps.products.pricing import (
    INQUIRY_LABEL, NO_PRICE_NOTE, inquiry_contact, inquiry_how_fa, inquiry_prompt_line, inquiry_ways_en, price_note_for,
)
from apps.stores.models import Store
from services.ai.prompts import captions, image_studio, market_analysis, product_analysis, video_script

#: نمونهٔ داده‌های تماسِ یک فروشگاهِ آزمون (ساختگی؛ شمارهٔ واقعیِ کسی نیست)
CONTACT = {"phone": "۰۹۱۲-۳۴۵ ۶۷۸۹"}
LINKS = {"website": "https://shop.example/fa/", "app": "https://panel.example"}


def make_store(name="فروشگاهِ نمونه", contact=None, links=None) -> Store:
    """فروشگاه با مالکِ تازه و اطلاعاتِ تماسِ داده‌شده می‌سازد (مالکِ یکتا برای هر فراخوانی)."""
    owner = User.objects.create_user(f"ie-{User.objects.count()}", password="x")
    return Store.objects.create(owner=owner, name=name, contact=contact or {}, social_links=links or {})


def make_product(store, name="اتصالِ نمونه", price="0", notes=NO_PRICE_NOTE, **extra) -> Product:
    """محصولِ آزمون؛ پیش‌فرض: بی‌قیمتِ استعلامی."""
    return Product.objects.create(store=store, name=name, price=Decimal(price), marketing_notes=notes, **extra)


class ContactHelpersTests(TestCase):
    """`inquiry_contact` و جمله‌های «چطور استعلام کنیم»."""

    def test_contact_from_store_fields_only(self):
        """تلفن لاتین و بی‌فاصله، واتساپ از شمارهٔ 09…، سایت از «website» (نه «app»)؛ چیزی ساخته نمی‌شود."""
        store = make_store(contact=CONTACT, links=LINKS)
        c = inquiry_contact(store)
        self.assertEqual(c["phone"], "09123456789")
        self.assertEqual(c["whatsapp"], "https://wa.me/989123456789")
        self.assertEqual(c["site"], "https://shop.example/fa/")
        self.assertEqual(inquiry_how_fa(store), "واتساپ یا تلفن 09123456789 — shop.example")

    def test_explicit_whatsapp_link_wins(self):
        """لینکِ واتساپِ ثبت‌شده از شمارهٔ موبایل جلوتر است."""
        store = make_store(contact=CONTACT, links={"whatsapp": "https://wa.me/989350000000"})
        self.assertEqual(inquiry_contact(store)["whatsapp"], "https://wa.me/989350000000")

    def test_store_without_contact_gives_empty_channels(self):
        """فروشگاهِ بی‌تماس: هیچ راهی ساخته نمی‌شود؛ جملهٔ فارسی خالی و پرامپت به مدل می‌گوید شماره نسازد."""
        store = make_store()
        self.assertEqual(inquiry_contact(store), {"phone": "", "whatsapp": "", "site": ""})
        self.assertEqual(inquiry_how_fa(store), "")
        self.assertEqual(inquiry_ways_en(store), "")
        line = inquiry_prompt_line(store)
        self.assertIn("do NOT invent a number", line)
        self.assertNotRegex(line, r"\d{6}")

    def test_none_and_junk_store_fields_do_not_crash(self):
        """store=None یا فیلدهای غیرِ dict بی‌خطا خالی برمی‌گردند."""
        self.assertEqual(inquiry_contact(None), {"phone": "", "whatsapp": "", "site": ""})
        junk = SimpleNamespace(contact="abc", social_links=["x"])
        self.assertEqual(inquiry_contact(junk)["phone"], "")

    def test_price_note_for(self):
        """`price_note_for`: «استعلام قیمت» برای استعلامی، None برای محصولِ عادی و رایگانِ واقعی."""
        store = make_store()
        self.assertEqual(price_note_for(make_product(store)), INQUIRY_LABEL)
        self.assertIsNone(price_note_for(make_product(store, name="گران", price="250000", notes="")))
        self.assertIsNone(price_note_for(make_product(store, name="رایگان", price="0", notes="")))


class PromptContextTests(TestCase):
    """خطِ «Price:» در `product_context` و قاعده‌های پرامپت‌ها."""

    def setUp(self):
        """فروشگاهِ دارای تماس + سه محصول: استعلامی، عادی، رایگانِ واقعی."""
        self.store = make_store(contact=CONTACT, links=LINKS)
        self.inquiry = make_product(self.store)
        self.paid = make_product(self.store, name="گران", price="250000", notes="")
        self.free = make_product(self.store, name="رایگان", price="0", notes="")
        for p in (self.inquiry, self.paid, self.free):
            p.refresh_from_db()  # قیمت را مثلِ سرور از دیتابیس بخوان («250000.00»، نه «250000»)

    def test_inquiry_product_never_prints_zero_price(self):
        """محصولِ استعلامی: «Price: 0.00 IRT» نیست؛ «NOT PUBLISHED»، «استعلام قیمت» و راهِ تماسِ ثبت‌شده هست."""
        text = product_analysis.product_context(self.inquiry)
        self.assertNotIn("0.00 IRT", text)
        self.assertNotRegex(text, r"Price:\s*0")
        self.assertIn("NOT PUBLISHED", text)
        self.assertIn(INQUIRY_LABEL, text)
        self.assertIn("09123456789", text)
        self.assertIn("https://wa.me/989123456789", text)
        self.assertIn("https://shop.example/fa/", text)

    def test_priced_and_free_products_are_unchanged(self):
        """محصولِ عادی همان «Price: 250000.00 IRT»؛ محصولِ واقعاً رایگان (بدونِ نشانه) همان «0.00 IRT» پیشین."""
        self.assertIn("Price: 250000.00 IRT", product_analysis.product_context(self.paid))
        free = product_analysis.product_context(self.free)
        self.assertIn("Price: 0.00 IRT", free)
        self.assertNotIn("NOT PUBLISHED", free)

    def test_inquiry_with_attributes_still_lists_them(self):
        """ویژگی‌ها و برچسب‌ها همچنان در متن می‌آیند (فقط خطِ قیمت عوض شده)."""
        ProductAttribute.objects.create(product=self.inquiry, key="قطر", value="۵۰ میلی‌متر")
        text = product_analysis.product_context(Product.objects.prefetch_related("attributes").get(pk=self.inquiry.pk))
        self.assertIn("قطر: ۵۰ میلی‌متر", text)

    def test_every_ai_prompt_is_free_of_zero_price_for_inquiry_products(self):
        """کپشن، تصویر، فیلم‌نامه، تحلیلِ محصول، بینایی و تحلیلِ بازار: هیچ‌کدام «0.00 IRT» ندارند و قاعدهٔ «NOT PUBLISHED» را می‌گویند."""
        p = Product.objects.select_related("store").prefetch_related("attributes").get(pk=self.inquiry.pk)
        prompts = {
            "captions": captions.build_captions_prompt(p, None, ["INSTAGRAM"], "ساده", "فروش"),
            "image": image_studio.build_image_prompt(p, None, "POSTER", "", ""),
            "video": video_script.build_video_script_prompt(p, None, 30, 5, "فروش"),
            "reasoning": product_analysis.build_reasoning_prompt(p, []),
            "vision": product_analysis.build_vision_prompt(p),
            "market": market_analysis.build_market_prompt(p, None, "", None),
        }
        for name, text in prompts.items():
            self.assertNotIn("0.00 IRT", text, name)
            self.assertIn("NOT PUBLISHED", text, name)
        for name in ("captions", "image", "video", "reasoning", "market"):
            self.assertIn("If the Price line says NOT PUBLISHED" if name != "market" else "If OUR price is NOT PUBLISHED", prompts[name], name)

    def test_prompt_for_a_priced_product_has_no_inquiry_text(self):
        """محصولِ عادی: هیچ نشانی از «NOT PUBLISHED» در خطِ قیمتِ پرامپت نیست (فقط قاعدهٔ شرطی در متنِ قوانین)."""
        p = Product.objects.select_related("store").prefetch_related("attributes").get(pk=self.paid.pk)
        text = captions.build_captions_prompt(p, None, ["INSTAGRAM"], "ساده", "فروش")
        self.assertIn("Price: 250000.00 IRT", text)
        self.assertNotIn("sold by price inquiry", text)


class ProductApiTests(APITestCase):
    """APIِ هستهٔ محصول: `price_inquiry` و `price_note` کنارِ `price` (که همان می‌ماند)."""

    def setUp(self):
        """مالک، فروشگاه و سه محصول؛ کلاینتِ واردشده."""
        self.owner = User.objects.create_user("api-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="فروشگاهِ API")
        self.inquiry = make_product(self.store)
        self.paid = make_product(self.store, name="گران", price="250000", notes="")
        self.free = make_product(self.store, name="رایگان", price="0", notes="")
        self.client.force_authenticate(self.owner)

    def test_detail_adds_flags_and_keeps_price(self):
        """جزئیات: price همان «0.00» می‌ماند (مشتری‌های قدیمی نشکنند) + price_inquiry=true + price_note."""
        j = self.client.get(f"/api/v1/products/{self.inquiry.pk}/").json()
        self.assertEqual(j["price"], "0.00")
        self.assertIs(j["price_inquiry"], True)
        self.assertEqual(j["price_note"], INQUIRY_LABEL)
        self.assertIn("استعلام", j["marketing_notes"])

    def test_priced_and_free_products_are_not_inquiry(self):
        """محصولِ عادی و رایگانِ واقعی: price_inquiry=false و price_note=null."""
        for p in (self.paid, self.free):
            j = self.client.get(f"/api/v1/products/{p.pk}/").json()
            self.assertIs(j["price_inquiry"], False)
            self.assertIsNone(j["price_note"])
        self.assertEqual(self.client.get(f"/api/v1/products/{self.paid.pk}/").json()["price"], "250000.00")

    def test_list_carries_the_flags(self):
        """فهرست هم همان فیلدها را برای هر ردیف دارد."""
        r = self.client.get(f"/api/v1/products/?store={self.store.pk}").json()
        rows = r["results"] if isinstance(r, dict) else r
        by = {row["name"]: row for row in rows}
        self.assertTrue(by["اتصالِ نمونه"]["price_inquiry"])
        self.assertFalse(by["گران"]["price_inquiry"])
        self.assertFalse(by["رایگان"]["price_inquiry"])

    def test_create_without_price_answers_inquiry_and_price_ends_it(self):
        """ساخت بدونِ قیمت ⇒ پاسخ همان لحظه price_inquiry=true؛ ثبتِ قیمت ⇒ false."""
        r = self.client.post("/api/v1/products/", {"store": self.store.pk, "name": "تازه"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIs(r.json()["price_inquiry"], True)
        r = self.client.patch(f"/api/v1/products/{r.json()['id']}/", {"price": "125000"}, format="json")
        self.assertIs(r.json()["price_inquiry"], False)
        self.assertIsNone(r.json()["price_note"])

    def test_flags_are_read_only(self):
        """فرستادنِ price_inquiry/price_note از سمتِ مشتری چیزی را عوض نمی‌کند (فقط خواندنی‌اند)."""
        r = self.client.patch(f"/api/v1/products/{self.paid.pk}/", {"price_inquiry": True, "price_note": "x"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIs(r.json()["price_inquiry"], False)


class AgentCatalogTests(TestCase):
    """کاتالوگِ عاملِ فروش: یادداشتِ استعلام + راه‌های تماسِ فروشگاه."""

    def test_inquiry_note_lists_the_shops_channels(self):
        """محصولِ استعلامی: price=None و یادداشت شاملِ تلفن/واتساپ/سایتِ ثبت‌شده؛ محصولِ عادی یادداشت ندارد."""
        from apps.customers.agent import INQUIRY_PRICE_NOTE, catalog_payload

        store = make_store(contact=CONTACT, links=LINKS)
        a = make_product(store)
        b = make_product(store, name="گران", price="250000", notes="")
        a.refresh_from_db()
        b.refresh_from_db()  # قیمت را مثلِ سرور از دیتابیس بخوان (Decimal با دو رقم اعشار)
        payload = {row["name"]: row for row in catalog_payload([a, b], store)}
        row = payload["اتصالِ نمونه"]
        self.assertIsNone(row["price"])
        self.assertTrue(row["price_note"].startswith(INQUIRY_PRICE_NOTE))
        for needle in ("09123456789", "https://wa.me/989123456789", "https://shop.example/fa/"):
            self.assertIn(needle, row["price_note"])
        self.assertNotIn("price_note", payload["گران"])
        self.assertEqual(payload["گران"]["price"], "250000.00")

    def test_store_without_contact_keeps_the_plain_note(self):
        """بدونِ تماسِ ثبت‌شده همان یادداشتِ پیشین (چیزی ساخته نمی‌شود)؛ پارامترِ store اختیاری است."""
        from apps.customers.agent import INQUIRY_PRICE_NOTE, catalog_payload

        a = make_product(make_store())
        self.assertEqual(catalog_payload([a])[0]["price_note"], INQUIRY_PRICE_NOTE)


class SurfaceTests(TestCase):
    """shoot، انتخابگرِ طراحی و سایتِ تولیدشده برای محصولِ استعلامی."""

    def test_shoot_prompt_says_inquiry_not_a_dash(self):
        """پرامپتِ برنامهٔ عکاسی: «قیمت: استعلام قیمت…» برای استعلامی؛ «-» برای بی‌قیمتِ غیرِاستعلامی؛ عدد برای قیمت‌دار."""
        from apps.shoot import plan

        store = make_store()
        self.assertIn("قیمت: استعلام قیمت", plan.build_prompt(make_product(store), "x"))
        self.assertIn("قیمت: -\n", plan.build_prompt(make_product(store, name="رایگان", notes=""), "x"))
        self.assertIn("۲۵۰٬۰۰۰ تومان", plan.build_prompt(make_product(store, name="گران", price="250000", notes=""), "x"))

    def test_shoot_session_dict_price_is_null_for_inquiry(self):
        """`session_dict`: قیمتِ محصولِ استعلامی null (نه «0.00») + پرچم؛ محصولِ عادی رشتهٔ قیمت."""
        from apps.shoot import services as shoot_services
        from apps.shoot.models import ShootSession

        store = make_store()
        for prod, expected in ((make_product(store), (None, True)), (make_product(store, name="گران", price="250000", notes=""), ("250000.00", False))):
            s = ShootSession.objects.create(store=store, product=prod, purpose="photos")
            s = ShootSession.objects.select_related("product").get(pk=s.pk)  # محصول از دیتابیس خوانده شود (قیمت با دو رقم اعشار)
            d = shoot_services.session_dict(s, full=False)
            self.assertEqual((d["product"]["price"], d["product"]["price_inquiry"]), expected)

    def test_design_picker_rows(self):
        """ردیفِ انتخابگرِ طراحی: price=None + price_note برای استعلامی؛ «۰» برای رایگانِ واقعی؛ عدد برای قیمت‌دار."""
        from apps.design_studio.views import _product_rows

        store = make_store()
        make_product(store)
        make_product(store, name="رایگان", notes="")
        make_product(store, name="گران", price="250000", notes="")
        rows = {r["name"]: r for r in _product_rows(store)}
        self.assertEqual((rows["اتصالِ نمونه"]["price"], rows["اتصالِ نمونه"]["price_note"]), (None, INQUIRY_LABEL))
        self.assertEqual((rows["رایگان"]["price"], rows["رایگان"]["price_note"]), (0.0, None))
        self.assertEqual((rows["گران"]["price"], rows["گران"]["price_note"]), (250000.0, None))

    def test_generated_site_price_display(self):
        """سایتِ تولیدشده: قیمتِ صفر «استعلام قیمت» می‌نویسد؛ قیمتِ عادی با جداکنندهٔ هزارگان؛ قالب «تومان» را فقط کنارِ عدد می‌گذارد."""
        from apps.code_generation import tpl

        class FakeProduct:
            """جانشینِ مدلِ Product در سایتِ تولیدشده (فقط price)."""

            def __init__(self, price, **extra):
                """قیمت (و اگر داده شود پرچمِ price_inquiry) را نگه می‌دارد."""
                self.price = price
                for key, value in extra.items():
                    setattr(self, key, value)

        ns = {"Product": FakeProduct}
        body = tpl.PRODUCT_EXTRAS.replace("Product.get_absolute_url = _product_absolute_url", "")
        exec(compile(body, "<tpl>", "exec"), ns)  # noqa: S102 — کدِ ثابتِ خودِ مخزن
        self.assertEqual(FakeProduct(0).price_display, "استعلام قیمت")
        self.assertEqual(FakeProduct(None).price_display, "استعلام قیمت")
        # sweep4: مدلی که ستونِ price_inquiry دارد فرقِ «استعلام» و «واقعاً رایگان» را می‌داند
        self.assertEqual(FakeProduct(0, price_inquiry=True).price_display, "استعلام قیمت")
        self.assertEqual(FakeProduct(0, price_inquiry=False).price_display, "رایگان")
        self.assertTrue(FakeProduct(0, price_inquiry=True).price_is_inquiry)
        self.assertFalse(FakeProduct(0, price_inquiry=False).price_is_inquiry)
        self.assertFalse(FakeProduct(250000, price_inquiry=True).price_is_inquiry, "قیمتِ مثبت هرگز استعلام نیست")
        import sys
        import types
        numbers = types.ModuleType("config.numbers")                       # همان فایلی که سایتِ خروجی دارد (جداکننده و رقمِ زبانِ سایت)
        exec(compile(tpl.NUMBERS_PY, "<numbers>", "exec"), numbers.__dict__)  # noqa: S102 — کدِ ثابتِ خودِ مخزن
        with mock.patch.dict(sys.modules, {"config.numbers": numbers}):
            for code, text in (("fa", "۲۵۰٬۰۰۰"), ("en", "250,000")):
                with self.settings(LANGUAGE_CODE=code):
                    self.assertEqual(FakeProduct(250000, price_inquiry=True).price_display, text)
                    self.assertEqual(FakeProduct(250000).price_display, text)
        self.assertIn("{% if p.price %} <small>تومان</small>{% endif %}", tpl.PRODUCT_CARD_TPL)
        self.assertIn("{% if p.price_is_inquiry %} inquiry{% endif %}", tpl.PRODUCT_CARD_TPL, "کلاسِ استعلام از پرچم می‌آید، نه از صفر بودنِ قیمت")

    def test_generated_site_sample_loader_passes_the_flag(self):
        """فرمانِ load_sample_data پرچمِ price_inquiry را فقط وقتی مدل ستونش را دارد می‌گذارد؛ و مدلِ پیش‌فرضِ استودیو آن ستون را دارد."""
        from apps.code_generation import generator

        self.assertIn("price_inquiry", generator.LOAD_SAMPLES_TPL)
        self.assertIn("has_flag", generator.LOAD_SAMPLES_TPL)
        import inspect
        from apps.code_generation import services

        self.assertIn("name='price_inquiry'", inspect.getsource(services))


class AuditTests(TestCase):
    """وارسیِ فقط‌خواندنیِ `price_inquiry_audit`."""

    def setUp(self):
        """فروشگاهِ دارای یک محصولِ استعلامی و یک رایگانِ واقعی."""
        self.store = make_store(contact=CONTACT)
        self.inquiry = make_product(self.store, name="اتصالِ استعلامی")
        self.free = make_product(self.store, name="بستهٔ رایگان", notes="")

    def make_caption(self, product, text):
        """کپشنِ آزمون برای محصول."""
        from apps.content.models import Caption

        return Caption.objects.create(store=self.store, product=product, platform="INSTAGRAM", short_text=text, medium_text="متنِ متوسط", long_text="متنِ بلند",
                                      hashtags=[], cta="پیام بدهید")

    def test_counts_inquiry_and_free_apart(self):
        """محصولِ استعلامی و رایگانِ واقعی جدا شمرده می‌شوند."""
        out = inquiry_audit.audit(self.store.pk)
        self.assertEqual([(r["inquiry"], r["free_zero"]) for r in out["stores"]], [(1, 1)])

    def test_flags_zero_price_text_only_for_inquiry_products(self):
        """کپشنِ «۰ تومان»/«رایگان» برای محصولِ استعلامی مشکوک است؛ همان متن برای محصولِ رایگانِ واقعی و کپشنِ تمیز مشکوک نیست."""
        bad = self.make_caption(self.inquiry, "فقط ۰ تومان! رایگان بگیرید")
        self.make_caption(self.inquiry, "قیمت با استعلام؛ پیام بدهید")
        self.make_caption(self.free, "کاملاً رایگان است")
        out = inquiry_audit.audit(self.store.pk)["stores"][0]
        self.assertEqual({(s["kind"], s["id"], s["field"]) for s in out["suspects"]}, {("caption", bad.pk, "short_text")})

    def test_audit_never_writes(self):
        """وارسی هیچ ردیفی را عوض نمی‌کند."""
        c = self.make_caption(self.inquiry, "رایگان")
        before = (c.short_text, c.updated_at)
        inquiry_audit.audit()
        c.refresh_from_db()
        self.assertEqual((c.short_text, c.updated_at), before)

    def test_old_prompt_jobs_are_counted_by_state(self):
        """کارِ پرامپتیِ قدیمی با «Price: 0.00 IRT» برای نامِ محصولِ استعلامی شمرده می‌شود؛ پرامپتِ تازه و محصولِ رایگانِ واقعی نه."""
        from apps.compute.models import ComputeJob

        old = "Write captions.\n\nProduct name: اتصالِ استعلامی\nPrice: 0.00 IRT\nAttributes: -"
        new = "Write captions.\n\nProduct name: اتصالِ استعلامی\nPrice: NOT PUBLISHED - sold by inquiry\nAttributes: -"
        other = "Write captions.\n\nProduct name: بستهٔ رایگان\nPrice: 0.00 IRT\nAttributes: -"
        for prompt, state in ((old, "COMPLETED"), (old, "CANCELLED"), (new, "COMPLETED"), (other, "COMPLETED")):
            ComputeJob.objects.create(kind="ollama.generate", payload={"prompt": prompt}, state=state)
        jobs = inquiry_audit.audit(self.store.pk)["stores"][0]["jobs"]
        self.assertEqual(jobs["total"], 2)
        self.assertEqual(jobs["by_state"], {"COMPLETED": 1, "CANCELLED": 1})

    def test_management_command_prints_report(self):
        """فرمانِ `price_inquiry_audit`: گزارشِ فارسی و خروجیِ JSON؛ کدِ خروج ۰."""
        import json
        from io import StringIO

        from django.core.management import call_command

        self.make_caption(self.inquiry, "رایگان")
        out = StringIO()
        call_command("price_inquiry_audit", "--store", str(self.store.pk), stdout=out)
        self.assertIn("متنِ مشکوکِ تولیدشده: 1", out.getvalue())
        out = StringIO()
        call_command("price_inquiry_audit", "--json", stdout=out)
        self.assertEqual(json.loads(out.getvalue())["stores"][0]["inquiry"], 1)


class ZeroMarkerTests(SimpleTestCase):
    """نشانه‌های قیمتِ صفر در وارسی: فارسی و انگلیسی؛ صفرِ داخلِ عددِ بزرگ‌تر مشکوک نیست."""

    def test_markers(self):
        """«۰ تومان»، «0.00 IRT»، «قیمت: ۰» و «رایگان» مشکوک‌اند؛ «۱۰ تومان»، «۲۰۰۰ تومان»، «600000.00 IRT» و «قیمت: ۰۹۱۲» نه."""
        m = inquiry_audit.ZERO_MARKERS
        for text in ("فقط ۰ تومان", "فقط 0 تومان", "Price 0.00 IRT", "قیمت: ۰", "ارسال رایگان", "completely FREE"):
            self.assertTrue(m.search(text), text)
        for text in ("۱۰ تومان", "۲۰۰۰ تومان", "۵٬۰۰۰ تومان", "600000.00 IRT", "قیمت: ۰۹۱۲"):
            self.assertFalse(m.search(text), text)
