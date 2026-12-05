"""آزمون‌های «نمونهٔ آموزشی» و «پول در راه» (بخشِ ۲ تجارت).

نمونه: ساخت و دوباره‌اجراپذیری، محتوای هر دو پرونده، دسترسی (بیننده فقط می‌بیند)، جداسازیِ فروشگاه‌ها، و اینکه حذف فقط ردیف‌های علامت‌دار را
پاک می‌کند. پول در راه: تعهدِ باز، پرداختِ برنامه‌ریزی‌شده با سهمِ عقب‌افتاده و ارزشِ کالای در راه به‌تفکیکِ ارز (بدونِ جمعِ ارزهای مختلف).
اجرا: `python manage.py test apps.trade.tests_demo`.
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from django.utils import timezone

from . import demo, reports, services
from .models_core import CurrencyCommitment, Deal, ExchangeRate, Party, Payment, TradeProduct
from .tests_base import TradeCase


class DemoTests(TradeCase):
    """ساخت، محتوا، دسترسی و حذفِ نمونهٔ آموزشی."""

    def test_create_is_idempotent_and_marked(self):
        """دو پرونده با «نمونهٔ آموزشی» در عنوان؛ بارِ دوم هیچ‌چیز نمی‌سازد."""
        c = self.api(self.owner)
        r = c.post(self.url("demo/"), {}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertTrue(body["created"] and body["exists"])
        self.assertEqual(sorted(d["direction"] for d in body["deals"]), ["export", "import"])
        self.assertTrue(all(demo.DEMO_TAG in d["title"] for d in body["deals"]))
        n_deals, n_parties = Deal.objects.filter(store=self.store).count(), Party.objects.filter(store=self.store).count()
        r2 = c.post(self.url("demo/"), {}, format="json")
        self.assertEqual(r2.status_code, 200)
        self.assertFalse(r2.json()["created"])
        self.assertEqual((Deal.objects.filter(store=self.store).count(), Party.objects.filter(store=self.store).count()), (n_deals, n_parties))

    def test_content_export_and_import(self):
        """محتوای نمونه با دست حساب شده: مجموع ۱۶٬۸۰۰ دلار، پیش‌پرداخت ۳۰٪ = ۵٬۰۴۰، مرحلهٔ جاری، اعتبارِ اسنادیِ پرونده و نبودِ نرخِ ساختگی."""
        self.api(self.owner).post(self.url("demo/"), {}, format="json")
        ex = Deal.objects.get(store=self.store, direction="export")
        im = Deal.objects.get(store=self.store, direction="import")
        self.assertEqual(ex.goods_total, Decimal("16800"))  # ۵٬۰۰۰×۲٫۴ + ۳٬۰۰۰×۱٫۶
        self.assertEqual(ex.stage, "payment_secure")
        self.assertEqual(ex.stages.filter(status="done").count(), 3)
        self.assertEqual(ex.destination_country.iso2, "IQ")
        adv = Payment.objects.get(deal=ex, kind="advance")
        self.assertEqual((adv.amount, adv.status, adv.direction), (Decimal("5040.00"), "paid", "in"))
        self.assertEqual(ex.shipments.count(), 1)
        self.assertEqual(im.goods_total, Decimal("22000"))  # ۲۰٬۰۰۰ کیلو × ۱٫۱۰
        self.assertEqual(im.stage, "registration")
        self.assertEqual(im.lc.documents.count(), 6)
        self.assertEqual(ExchangeRate.objects.filter(store=self.store).count(), 0, "نمونه نباید نرخِ ارزِ ساختگی بسازد")
        self.assertTrue(Party.objects.filter(store=self.store).exists() and all(demo.DEMO_PARTY_TAG in p.tags for p in Party.objects.filter(store=self.store)))
        self.assertTrue(all(p.sku.startswith(demo.DEMO_SKU) for p in TradeProduct.objects.filter(store=self.store)))

    def test_permissions_and_isolation(self):
        """بیننده می‌بیند ولی نمی‌سازد؛ پشتیبان ۴۰۳؛ غیرعضو ۴۰۴؛ فروشگاهِ دیگر نمونه‌ای نمی‌بیند."""
        self.api(self.owner).post(self.url("demo/"), {}, format="json")
        v = self.api(self.viewer)
        self.assertEqual(v.get(self.url("demo/")).status_code, 200)
        self.assertTrue(v.get(self.url("demo/")).json()["exists"])
        self.assertEqual(v.post(self.url("demo/"), {}, format="json").status_code, 403)
        self.assertEqual(v.delete(self.url("demo/")).status_code, 403)
        self.assertEqual(self.api(self.support).get(self.url("demo/")).status_code, 403)
        self.assertEqual(self.api(self.other_owner).get(self.url("demo/")).status_code, 404)
        self.assertFalse(self.api(self.other_owner).get(self.url("demo/", self.other_store)).json()["exists"])

    def test_remove_only_marked_rows(self):
        """حذف فقط نمونه را پاک می‌کند؛ پرونده، طرف و کالای واقعی می‌مانند."""
        real = self.make_deal("export", title="پروندهٔ واقعی")
        real_party = Party.objects.create(store=self.store, kind="buyer", name_en="Real Buyer Ltd")
        real_prod = TradeProduct.objects.create(store=self.store, sku="R-1", name_en="Real product")
        c = self.api(self.owner)
        c.post(self.url("demo/"), {}, format="json")
        self.assertEqual(Deal.objects.filter(store=self.store).count(), 3)
        r = c.delete(self.url("demo/"))
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["deals"], 2)
        self.assertEqual(list(Deal.objects.filter(store=self.store)), [real])
        self.assertTrue(Party.objects.filter(pk=real_party.pk).exists() and TradeProduct.objects.filter(pk=real_prod.pk).exists())
        self.assertEqual(Party.objects.filter(store=self.store).count(), 1)
        self.assertFalse(c.get(self.url("demo/")).json()["exists"])


class MoneyInTransitTests(TradeCase):
    """«پول در راه» در داشبورد: به‌تفکیکِ ارز، بدونِ جمعِ ارزهای مختلف."""

    def test_money_in_transit_values(self):
        """تعهدِ باز (۲۰۰ − ۵۰ = ۱۵۰)، پرداخت/دریافتِ برنامه‌ریزی‌شده با سهمِ عقب‌افتاده و ارزشِ کالای در راه."""
        today = timezone.localdate()
        deal = self.make_deal("export", title="صادرات در راه")
        self.add_line(deal, qty="100", unit_price="2.5")
        deal.refresh_from_db()
        services.create_shipment(self.store, deal, status="in_transit")
        # پرونده‌ای که محمولهٔ فعال ندارد در «کالای در راه» نمی‌آید
        idle = self.make_deal("export", title="بی‌محموله")
        self.add_line(idle, qty="10", unit_price="1")
        Payment.objects.create(store=self.store, deal=deal, direction="in", kind="balance", amount=Decimal("100"), currency=self.usd, due_on=today - dt.timedelta(days=1), status="planned")
        Payment.objects.create(store=self.store, deal=deal, direction="out", kind="freight", amount=Decimal("50"), currency=self.usd, due_on=today + dt.timedelta(days=5), status="planned")
        Payment.objects.create(store=self.store, deal=deal, direction="out", kind="freight", amount=Decimal("999"), currency=self.usd, status="paid", paid_on=today)
        cm = CurrencyCommitment.objects.create(store=self.store, deal=deal, amount=Decimal("200"), currency=self.usd, due_on=today + dt.timedelta(days=30))
        services.add_settlement(cm, self.owner, method="sell_bank", amount=Decimal("50"), settled_on=today)
        data = reports.dashboard(self.store)["money_in_transit"]
        self.assertEqual(data["commitments"], [{"currency": "USD", "amount": Decimal("150")}])
        self.assertEqual(data["payments_in"], [{"currency": "USD", "amount": Decimal("100"), "late": Decimal("100")}])
        self.assertEqual(data["payments_out"], [{"currency": "USD", "amount": Decimal("50"), "late": Decimal("0")}])
        self.assertEqual(data["goods"]["export"], [{"currency": "USD", "amount": Decimal("250")}])
        self.assertEqual(data["goods"]["import"], [])

    def test_dashboard_api_exposes_key_and_empty_store(self):
        """پاسخِ API کلیدِ `money_in_transit` دارد؛ فروشگاهِ خالی فهرست‌های خالی می‌دهد."""
        r = self.api(self.owner).get(self.url("dashboard/"))
        self.assertEqual(r.status_code, 200)
        m = r.json()["money_in_transit"]
        self.assertEqual(m, {"commitments": [], "payments_in": [], "payments_out": [], "goods": {"export": [], "import": []}})

    def test_stores_do_not_mix(self):
        """ارزش و پرداختِ فروشگاهِ دیگر در این فروشگاه نمی‌آید."""
        from .models_core import Deal as D
        other = services.create_deal(self.other_store, self.other_owner, direction="export", title="دیگری", currency=self.usd, incoterm=self.fob, payment_method="advance")
        Payment.objects.create(store=self.other_store, deal=other, direction="in", amount=Decimal("77"), currency=self.usd, status="planned")
        self.assertEqual(reports.money_in_transit(self.store)["payments_in"], [])
        self.assertEqual(len(reports.money_in_transit(self.other_store)["payments_in"]), 1)
        self.assertTrue(D.objects.filter(pk=other.pk).exists())
