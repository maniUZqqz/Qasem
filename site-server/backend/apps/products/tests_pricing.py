"""«استعلام قیمت» (``apps/products/pricing.py``): قیمتِ صفرِ منتشرنشده «رایگان» نیست؛ قیمتِ صفرِ واقعاً رایگان و قیمتِ مثبت دست‌نخورده می‌مانند."""
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from .pricing import INQUIRY_LABEL, INQUIRY_WORD, is_inquiry, product_is_inquiry

NOTE = "قیمت و موجودی در سایت منتشر نشده؛ مشتری را به استعلام (تلفن/واتساپِ فروشگاه) هدایت کنید و قیمت نگویید."


class InquiryTests(SimpleTestCase):
    """گروهِ آزمون‌های «استعلام قیمت»."""

    def test_zero_price_with_the_inquiry_note_is_an_inquiry_product(self):
        """قیمتِ صفر یا خالی + واژهٔ «استعلام» ⇒ استعلامی؛ با Decimal، رشته و None هم."""
        for price in (0, 0.0, Decimal("0.00"), "0", None, ""):
            self.assertTrue(is_inquiry(price, NOTE), price)

    def test_a_really_free_product_and_a_priced_product_are_not(self):
        """صفرِ بدونِ یادداشتِ «استعلام» واقعاً رایگان است؛ قیمتِ مثبت هرگز استعلامی نیست؛ ورودیِ خراب بی‌خطاست."""
        self.assertFalse(is_inquiry(0, ""))
        self.assertFalse(is_inquiry(0, "بستهٔ رایگانِ آزمایشی"))
        self.assertFalse(is_inquiry(1500, NOTE))
        self.assertFalse(is_inquiry("abc", NOTE))
        self.assertFalse(is_inquiry(0, None))

    def test_object_helper_reads_price_and_marketing_notes(self):
        """``product_is_inquiry`` از فیلدهای price و marketing_notes می‌خواند."""
        self.assertTrue(product_is_inquiry(SimpleNamespace(price=Decimal("0"), marketing_notes=NOTE)))
        self.assertFalse(product_is_inquiry(SimpleNamespace(price=Decimal("0"), marketing_notes="")))
        self.assertFalse(product_is_inquiry(SimpleNamespace(price=Decimal("10"), marketing_notes=NOTE)))
        self.assertEqual((INQUIRY_WORD, INQUIRY_LABEL), ("استعلام", "استعلام قیمت"))
