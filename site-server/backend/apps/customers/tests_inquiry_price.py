"""آزمونِ «محصولِ استعلام قیمت» در جاهایی که پیش‌تر «۰ تومان» می‌گفتند: کاتالوگی که به مدلِ فروش داده می‌شود، پاسخِ محیطِ تست (sandbox)،
کارتِ محصولِ چت، ساختِ سفارش و دستیارِ موبایل (دورِ ششم + پس‌ماندهٔ minors-fix).

محصولی که از سایتِ مالک وارد شده و سایت قیمتش را ننوشته ``price=0`` و واژهٔ «استعلام» در ``marketing_notes`` دارد (``apps.products.pricing``). قیمتِ صفر «رایگان»
نیست؛ مدل نباید ``"0.00"`` و موجودیِ صفر ببیند و پاسخِ sandbox نباید «۰ تومان» بگوید. محصولِ عادی دقیقاً مثلِ قبل می‌ماند.
"""
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase

from rest_framework.test import APIRequestFactory

from apps.api_platform import sandbox
from apps.products.models import Product, ProductVariant
from apps.stores.models import Store

from .agent import INQUIRY_ORDER_ERROR, INQUIRY_PRICE_NOTE, _try_create_order, catalog_payload
from .models import Conversation, Customer, Order
from .views import product_card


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


class InquiryCardAndOrderTests(TestCase):
    """کارتِ محصولِ چت و ساختِ سفارش برای محصولِ «استعلام قیمت» (پس‌ماندهٔ بازبین: «۰ تومان» در کارت و سفارشِ ۰ تومانی)."""

    def setUp(self):
        """فروشگاه با محصولِ استعلامی (بدونِ تنوع و با یک تنوعِ دارای قیمتِ خودش)، محصولِ عادیِ موجود، و یک گفتگو."""
        owner = User.objects.create_user("inq-card-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="فروشگاهِ کارت")
        note = "قیمت و موجودی در سایت منتشر نشده؛ مشتری را به استعلام هدایت کنید."
        self.inq = Product.objects.create(store=self.store, name="اتصالِ استعلامی", price=Decimal("0"), stock_quantity=0, marketing_notes=note)
        self.priced_variant = ProductVariant.objects.create(product=self.inq, name="مدلِ قیمت‌دار", price_override=Decimal("500"), stock_quantity=5)
        self.plain = Product.objects.create(store=self.store, name="کفشِ عادی", price=Decimal("100"), stock_quantity=3)
        self.customer = Customer.objects.create(store=self.store, name="مشتریِ آزمون")
        self.conv = Conversation.objects.create(store=self.store, customer=self.customer)
        self.request = APIRequestFactory().get("/")

    def test_card_of_inquiry_product_has_no_zero(self):
        """کارتِ محصولِ استعلامی: price=None، stock_quantity=None و price_inquiry=True (نه «0.00» و «موجودی ۰»)."""
        card = product_card(self.inq, self.request)
        self.assertEqual((card["price"], card["stock_quantity"], card["price_inquiry"]), (None, None, True))
        self.assertEqual(card["name"], "اتصالِ استعلامی")

    def test_card_of_plain_product_is_unchanged(self):
        """کارتِ محصولِ عادی همان قیمتِ متنی و موجودیِ قابل‌فروش را دارد و price_inquiry=False است."""
        card = product_card(self.plain, self.request)
        self.assertEqual((Decimal(card["price"]), card["stock_quantity"], card["price_inquiry"]), (Decimal("100"), 3, False))

    def test_order_for_inquiry_product_is_refused(self):
        """سفارش برای محصولِ استعلامیِ بی‌تنوع ⇒ (None، پیامِ استعلام)؛ هیچ Order/OrderItemی ساخته نمی‌شود (پیش‌تر مجموعِ ۰ ثبت می‌شد)."""
        order, err = _try_create_order(self.store, self.conv, {"product_id": self.inq.pk, "quantity": 2}, {self.inq.pk: self.inq})
        self.assertIsNone(order)
        self.assertEqual(err, INQUIRY_ORDER_ERROR)
        self.assertEqual(Order.objects.count(), 0)

    def test_order_for_inquiry_product_with_priced_variant_works(self):
        """تنوعی که قیمتِ خودش را دارد سفارش‌پذیر است و با قیمتِ همان تنوع حساب می‌شود (۲ × ۵۰۰ = ۱۰۰۰)."""
        order, err = _try_create_order(self.store, self.conv, {"product_id": self.inq.pk, "variant_id": self.priced_variant.pk, "quantity": 2}, {})
        self.assertIsNone(err)
        self.assertEqual(order.total, Decimal("1000"))

    def test_order_for_plain_product_is_unchanged(self):
        """محصولِ عادی مثلِ همیشه سفارش می‌گیرد (۲ × ۱۰۰ = ۲۰۰) و موجودیِ ناکافی همان پیامِ قبلی را می‌دهد."""
        order, err = _try_create_order(self.store, self.conv, {"product_id": self.plain.pk, "quantity": 2}, {})
        self.assertEqual((err, order.total), (None, Decimal("200")))
        none, err = _try_create_order(self.store, self.conv, {"product_id": self.plain.pk, "quantity": 99}, {})
        self.assertEqual((none, err), (None, "موجودی محصول کافی نیست."))
