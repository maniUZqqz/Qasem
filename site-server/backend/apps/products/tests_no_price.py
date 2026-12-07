"""«محصولِ بی‌قیمت = استعلام قیمت» برای هر فروشگاه (sweep2): ساختِ محصول بدونِ قیمت، بستهٔ کمپین، APIِ موبایل و گزارشِ سود «۰ تومان» نمی‌نویسند.

قاعده: اگر کلیدِ `price` اصلاً فرستاده نشود، سرور قیمت را «ثبت‌نشده» می‌داند و یادداشتِ «استعلام» (`NO_PRICE_NOTE`) می‌گذارد؛ قیمتِ صریحِ «۰» (محصولِ
واقعاً رایگان) و قیمتِ مثبت دست‌نخورده می‌مانند. هیچ آزمونی به شبکه وصل نمی‌شود.
"""
from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from apps.products.models import Product
from apps.products.pricing import INQUIRY_LABEL, NO_PRICE_NOTE, INQUIRY_WORD, product_is_inquiry
from apps.stores.models import Store


class NoPriceProductTests(APITestCase):
    """ساختِ محصول از API و سطح‌هایی که قیمتش را می‌خوانند."""

    def setUp(self):
        """مالک و فروشگاهِ آزمون؛ کلاینتِ واردشده."""
        self.owner = User.objects.create_user("np-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="فروشگاهِ بی‌قیمت")
        self.client.force_authenticate(self.owner)

    def create(self, **extra):
        """POST /api/v1/products/ با نام و فروشگاه (و فیلدهای اضافه)؛ پاسخ را برمی‌گرداند."""
        return self.client.post("/api/v1/products/", {"store": self.store.pk, "name": "اتصالِ نمونه", **extra}, format="json")

    def test_create_without_price_is_an_inquiry_product(self):
        """بدونِ کلیدِ `price`: قیمتِ صفر + یادداشتِ «استعلام» ⇒ `product_is_inquiry`؛ پاسخ همان یادداشت را برمی‌گرداند."""
        r = self.create()
        self.assertEqual(r.status_code, 201, r.content)
        p = Product.objects.get(pk=r.json()["id"])
        self.assertEqual(p.price, Decimal("0"))
        self.assertEqual(p.marketing_notes, NO_PRICE_NOTE)
        self.assertIn(INQUIRY_WORD, NO_PRICE_NOTE)
        self.assertTrue(product_is_inquiry(p))

    def test_explicit_zero_is_really_free(self):
        """قیمتِ صریحِ «۰» (و «۰» فارسی) محصولِ واقعاً رایگان است: یادداشت نمی‌گیرد و استعلامی نیست."""
        for typed in ("0", "۰", 0):
            r = self.create(name=f"رایگان {typed}", price=typed)
            self.assertEqual(r.status_code, 201, r.content)
            p = Product.objects.get(pk=r.json()["id"])
            self.assertEqual(p.marketing_notes, "")
            self.assertFalse(product_is_inquiry(p))

    def test_priced_product_and_own_notes_are_untouched(self):
        """قیمتِ مثبت هیچ یادداشتی نمی‌گیرد؛ محصولِ بی‌قیمتی که یادداشتِ خودش را دارد همان را نگه می‌دارد (نوشته‌های مالک پاک نمی‌شود)."""
        r = self.create(price="۳۰۰٬۰۰۰")
        p = Product.objects.get(pk=r.json()["id"])
        self.assertEqual((p.price, p.marketing_notes), (Decimal("300000"), ""))
        self.assertFalse(product_is_inquiry(p))
        r = self.create(name="با یادداشت", marketing_notes="فقط برای همکاران")
        p = Product.objects.get(pk=r.json()["id"])
        self.assertEqual(p.marketing_notes, "فقط برای همکاران")

    def test_entering_a_price_later_ends_the_inquiry(self):
        """محصولِ بی‌قیمت پس از ثبتِ قیمتِ واقعی دیگر استعلامی نیست (سفارش از آن ممکن می‌شود)."""
        pid = self.create().json()["id"]
        self.assertTrue(product_is_inquiry(Product.objects.get(pk=pid)))
        r = self.client.patch(f"/api/v1/products/{pid}/", {"price": "125000"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(product_is_inquiry(Product.objects.get(pk=pid)))

    def test_order_line_needs_the_price_to_be_entered_first(self):
        """سفارش از محصولِ بی‌قیمت رد می‌شود (هیچ Order/OrderItemِ ۰ تومانی نمی‌سازد)؛ پس از ثبتِ قیمتِ واقعی همان محصول سفارش می‌گیرد و ردیفِ سفارش همان قیمت را دارد."""
        from apps.customers.agent import INQUIRY_ORDER_ERROR, _try_create_order
        from apps.customers.models import Conversation, Customer, Order, OrderItem

        pid = self.create(stock_quantity=5).json()["id"]
        customer = Customer.objects.create(store=self.store, name="مشتریِ آزمون")
        conv = Conversation.objects.create(store=self.store, customer=customer)
        order, err = _try_create_order(self.store, conv, {"product_id": pid, "quantity": 1}, {})
        self.assertEqual((order, err), (None, INQUIRY_ORDER_ERROR))
        self.assertEqual((Order.objects.count(), OrderItem.objects.count()), (0, 0))
        self.assertEqual(self.client.patch(f"/api/v1/products/{pid}/", {"price": "125000"}, format="json").status_code, 200)
        order, err = _try_create_order(self.store, conv, {"product_id": pid, "quantity": 2}, {})
        self.assertIsNone(err)
        self.assertEqual(order.total, Decimal("250000"))
        self.assertEqual(order.items.get().unit_price, Decimal("125000"))

    def test_mobile_serialize_flags_inquiry_and_hides_profit(self):
        """APIِ موبایل: محصولِ بی‌قیمت `price_note` («استعلام قیمت») دارد و سود/حاشیه‌اش null است؛ محصولِ عادی `price_note: null` و سودِ واقعی."""
        from apps.mobile.products import serialize

        inq = Product.objects.create(store=self.store, name="بی‌قیمت", price=Decimal("0"), cost_price=Decimal("500"), marketing_notes=NO_PRICE_NOTE)
        ok = Product.objects.create(store=self.store, name="قیمت‌دار", price=Decimal("1000"), cost_price=Decimal("400"))
        a, b = serialize(inq), serialize(ok)
        self.assertTrue(a["price_inquiry"])
        self.assertEqual(a["price_note"], INQUIRY_LABEL)
        self.assertIsNone(a["unit_profit"])
        self.assertIsNone(a["margin_percent"])
        self.assertFalse(b["price_inquiry"])
        self.assertIsNone(b["price_note"])
        self.assertEqual(Decimal(str(b["unit_profit"])), Decimal("600"))

    def test_campaign_payload_price_is_null_with_note(self):
        """بستهٔ کمپین برای n8n: قیمتِ محصولِ بی‌قیمت null + `price_note` است، نه «0.00»؛ محصولِ عادی همان قیمتِ متنی."""
        from apps.campaigns.tasks import build_payload

        def payload(product):
            """بستهٔ ساده‌شدهٔ کمپین برای یک محصول."""
            campaign = SimpleNamespace(store=self.store, product=product, caption=None, video_script=None, poster=None, product_image=None, id=1, name="n", goal="g", audience="a")
            return build_payload(campaign, "INSTAGRAM")["product"]

        inq = Product.objects.create(store=self.store, name="بی‌قیمت", price=Decimal("0"), marketing_notes=NO_PRICE_NOTE)
        ok = Product.objects.create(store=self.store, name="قیمت‌دار", price=Decimal("1000"))
        ok.refresh_from_db()  # مقدارِ خوانده‌شده از دیتابیس: «1000.00»
        a, b = payload(inq), payload(ok)
        self.assertIsNone(a["price"])
        self.assertEqual(a["price_note"], INQUIRY_LABEL)
        self.assertEqual(b["price"], "1000.00")
        self.assertNotIn("price_note", b)

    def test_profit_report_flags_inquiry_rows(self):
        """گزارشِ سود: ردیفِ محصولِ بی‌قیمت `price_inquiry=True` دارد تا پنل «استعلام قیمت» بنویسد، نه «۰»."""
        from apps.ai.opportunities import profit_report

        Product.objects.create(store=self.store, name="بی‌قیمت", price=Decimal("0"), marketing_notes=NO_PRICE_NOTE)
        Product.objects.create(store=self.store, name="قیمت‌دار", price=Decimal("1000"))
        rows = {r["name"]: r for r in profit_report(self.store, 30)["products"]}
        self.assertTrue(rows["بی‌قیمت"]["price_inquiry"])
        self.assertFalse(rows["قیمت‌دار"]["price_inquiry"])
