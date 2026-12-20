# -*- coding: utf-8 -*-
"""«مدل سه‌بعدی از عکس محصول»: اندازهٔ واقعی از مشخصاتِ محصول (size_hints / auto_dims)، APIِ پیشنهادِ اندازه و پرشدنِ خودکارِ dims_cm هنگامِ ساخت.

دادهٔ آزمون ساختگی است (نه محصولِ واقعیِ هیچ فروشگاهی).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: ParseTests، SizeApiTests
# وابسته به: product3d.services، product3d.tests (Base)، products.models
from django.test import SimpleTestCase

from apps.compute.models import ComputeJob
from apps.products.models import ProductAttribute

from . import services
from .models import Product3D
from .tests import Base


class ParseTests(SimpleTestCase):
    """تجزیهٔ عدد و واحد: رقمِ فارسی، کسرِ اینچ، واحد در کلید یا مقدار."""

    def test_numbers_and_units(self):
        """«۱۲٫۵»، «1 1/2»، «3/4» و واحدهای mm/cm/in/فارسی."""
        self.assertEqual(services._num_token("۱۲٫۵"), 12.5)
        self.assertEqual(services._num_token("1 1/2"), 1.5)
        self.assertEqual(services._num_token("3/4"), 0.75)
        self.assertIsNone(services._num_token("نر"))
        self.assertEqual(services._unit_of("طول (cm)"), 1.0)
        self.assertEqual(services._unit_of("قطر (mm)"), 0.1)
        self.assertEqual(services._unit_of("ارتفاع (اینچ)"), 2.54)
        self.assertEqual(services._unit_of("۲۲ سانتی‌متر"), 1.0)
        self.assertIsNone(services._unit_of("طول"))


class SizeApiTests(Base):
    """پیشنهادِ اندازه از مشخصه‌ها، API و پرشدنِ خودکار هنگامِ ساخت."""

    def test_hints_keep_real_dimensions_and_skip_nominal_sizes(self):
        """طول/قطر با واحد پذیرفته؛ «سایز لوله»، «قطر اسمی»، وزن و رزوه نه؛ چند مقدار ⇒ فقط پیشنهاد."""
        ProductAttribute.objects.create(product=self.product, key="طول (cm)", value="12.5، 14.5، 10")
        ProductAttribute.objects.create(product=self.product, key="قطر (mm)", value="۶۳")
        ProductAttribute.objects.create(product=self.product, key="سایز لوله (mm)", value="20، 25")
        ProductAttribute.objects.create(product=self.product, key="قطر اسمی (mm)", value="50")
        ProductAttribute.objects.create(product=self.product, key="وزن (کیلوگرم)", value="0.4")
        hints = services.size_hints(self.product)
        self.assertEqual([(h["axis"], h["values_cm"]) for h in hints], [("height", [10.0, 12.5, 14.5]), ("diameter", [6.3])])
        self.assertEqual(services.auto_dims(self.product), {"width": 6.3, "depth": 6.3})

    def test_box_dimensions(self):
        """«ابعاد (cm): 10×20×30» ⇐ پهنا، ژرفا، بلندا."""
        ProductAttribute.objects.create(product=self.product, key="ابعاد (cm)", value="10×20×30")
        self.assertEqual(services.auto_dims(self.product), {"width": 10.0, "depth": 20.0, "height": 30.0})

    def test_api_returns_hints_and_404_for_foreign_product(self):
        """GET size-hints/?product= ⇐ hints و auto؛ محصولِ ناموجود ⇒ ۴۰۴ با پیامِ فارسی."""
        ProductAttribute.objects.create(product=self.product, key="ارتفاع (cm)", value="22")
        r = self.client.get(self.url("size-hints/?product=%d" % self.product.pk))
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["auto"], {"height": 22.0})
        self.assertEqual(r.json()["hints"][0]["axis_label"], "بلندا")
        r = self.client.get(self.url("size-hints/?product=999999"))
        self.assertEqual(r.status_code, 404)
        self.assertIn("محصول", r.json()["error"]["message"])

    def test_create_fills_dims_from_the_product_when_the_form_is_empty(self):
        """ساخت با محصول و بی‌اندازه ⇒ dims_cm از مشخصاتِ بی‌ابهام می‌آید و به کارِ گره می‌رسد؛ اندازهٔ واردشده همیشه برنده است."""
        ProductAttribute.objects.create(product=self.product, key="ارتفاع (cm)", value="22")
        r = self.client.post(self.url("models/"), {"product_id": self.product.pk, "engine": "triposr", "quality": "draft"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        run = Product3D.objects.get(pk=r.json()["id"])
        self.assertEqual(run.params["dims_cm"], {"height": 22.0})
        self.assertEqual(run.params.get("dims_source"), "product")
        job = ComputeJob.objects.get(uid=run.job_uid)
        self.assertEqual(job.payload["dims_cm"], {"height": 22.0})
        r = self.client.post(self.url("models/"), {"product_id": self.product.pk, "engine": "triposr", "quality": "draft", "dims_cm": {"height": 30}}, format="json")
        self.assertEqual(Product3D.objects.get(pk=r.json()["id"]).params["dims_cm"], {"height": 30.0})
