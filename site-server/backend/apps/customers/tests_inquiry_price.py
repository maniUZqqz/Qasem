"""آزمونِ «محصولِ استعلام قیمت» در دو جایی که پیش‌تر «۰ تومان» می‌گفتند: کاتالوگی که به مدلِ فروش داده می‌شود و پاسخِ محیطِ تست (sandbox) (دورِ ششم).

محصولی که از سایتِ مالک وارد شده و سایت قیمتش را ننوشته ``price=0`` و واژهٔ «استعلام» در ``marketing_notes`` دارد (``apps.products.pricing``). قیمتِ صفر «رایگان»
نیست؛ مدل نباید ``"0.00"`` و موجودیِ صفر ببیند و پاسخِ sandbox نباید «۰ تومان» بگوید. محصولِ عادی دقیقاً مثلِ قبل می‌ماند.
"""
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase

from apps.api_platform import sandbox
from apps.products.models import Product, ProductVariant
from apps.stores.models import Store

from .agent import INQUIRY_PRICE_NOTE, catalog_payload


class InquiryPriceTests(TestCase):
    """کاتالوگِ مدلِ فروش و sandbox برای محصولِ بی‌قیمت و محصولِ عادی."""

    def setUp(self):
        """یک فروشگاه با یک محصولِ استعلامی (قیمتِ ۰ + «استعلام» در یادداشت) و یک محصولِ عادیِ ۱۰۰ تومانی."""
        owner = User.objects.create_user("inq-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="فروشگاهِ آزمون")
        self.inq = Product.objects.create(store=self.store, name="اتصالِ نمونه", price=Decimal("0"), stock_quantity=0,
                                          marketing_notes="قیمت و موجودی در سایت منتشر نشده؛ مشتری را به استعلام هدایت کنید.")
        self.plain = Product.objects.create(store=self.store, name="کفش", price=Decimal("100"), stock_quantity=3)
        ProductVariant.objects.create(product=self.inq, name="سایز ۲۰")

    def rows(self):
        """کاتالوگِ هر دو محصول به‌صورتِ {نام: ردیف}."""
        return {r["name"]: r for r in catalog_payload(Product.objects.filter(store=self.store))}

    def test_inquiry_product_is_not_quoted_as_zero(self):
        """قیمت و موجودیِ محصولِ استعلامی null است و یادداشتِ «استعلام» دارد؛ قیمتِ تنوعِ بی‌قیمت هم null."""
        row = self.rows()["اتصالِ نمونه"]
        self.assertIsNone(row["price"])
        self.assertIsNone(row["stock_quantity"])
        self.assertEqual(row["price_note"], INQUIRY_PRICE_NOTE)
        self.assertIsNone(row["variants"][0]["price"])

    def test_plain_product_is_unchanged(self):
        """محصولِ عادی همان قیمتِ متنی و موجودیِ قابل‌فروش را می‌گیرد و «price_note» ندارد."""
        row = self.rows()["کفش"]
        self.assertEqual(row["price"], "100.00")
        self.assertEqual(row["stock_quantity"], 3)
        self.assertNotIn("price_note", row)

    def test_zero_price_without_inquiry_mark_stays_zero(self):
        """قیمتِ صفرِ بدونِ نشانهٔ «استعلام» (مثلاً بستهٔ واقعاً رایگان) تغییر نمی‌کند."""
        free = Product.objects.create(store=self.store, name="بستهٔ رایگان", price=Decimal("0"), stock_quantity=9)
        row = catalog_payload(Product.objects.filter(pk=free.pk))[0]
        self.assertEqual(row["price"], "0.00")
        self.assertNotIn("price_note", row)

    def test_sandbox_reply_says_inquiry_not_zero_toman(self):
        """پاسخِ sandbox برای محصولِ استعلامی «استعلام» می‌گوید و «۰ تومان»/«0 تومان» نمی‌گوید؛ برای محصولِ عادی همان جمله با عدد."""
        reply = sandbox.sales_agent(self.store, self.inq, "قیمت؟")["reply"]
        self.assertIn("استعلام", reply)
        self.assertNotIn("تومان است", reply)
        self.assertNotIn("0 تومان", reply)
        plain = sandbox.sales_agent(self.store, self.plain, "قیمت؟")["reply"]
        self.assertIn("100 تومان", plain)
