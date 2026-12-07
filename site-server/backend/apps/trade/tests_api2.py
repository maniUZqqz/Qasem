"""آزمون‌های API بخشِ تجارت، بخشِ ۲: محموله، پرداخت، اعتبار اسنادی، تعهدِ ارزی، نرخ و ماشین‌حساب‌ها، تعرفه، طرف‌ها، بازارشناسی، هشدار، گزارش و اکسل.

اجرا: `python manage.py test apps.trade.tests_api2`. هیچ آزمونی به شبکه وصل نمی‌شود (دریافتِ خودکارِ نرخ فقط با نشانیِ عمومی و خاموش است).
"""
from __future__ import annotations

import datetime as dt
import io
import zipfile
from decimal import Decimal

from django.utils import timezone

from . import params, services
from .models_core import CostEstimate, CurrencyCommitment, ExchangeRate, Party, Payment, Shipment
from .models_ref import ContainerType
from .tests_base import TradeCase


def days(n: int) -> str:
    """تاریخِ ISO «n روز از امروز» (n منفی ⇒ گذشته)."""
    return (timezone.localdate() + dt.timedelta(days=n)).isoformat()


class ShipmentApiTests(TradeCase):
    """محموله، نقطه‌های مسیر و کانتینر."""

    def test_create_with_default_milestones_and_progress(self):
        """محمولهٔ دریایی با ۱۰ نقطهٔ مسیر ساخته می‌شود؛ ثبتِ تاریخِ واقعیِ «رزرو» وضعیت را «رزرو شد» و «حرکت» را «در راه» (با ATD) می‌کند."""
        deal = self.make_deal("import", transport_mode="sea", port_loading="Shanghai", port_discharge="Bandar Abbas")
        c = self.api(self.owner)
        r = c.post(self.url(f"deals/{deal.pk}/shipments/"), {"carrier": "HAPAG", "eta": days(20)}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        sh = r.json()
        self.assertEqual(sh["mode"], "sea")
        self.assertEqual(sh["port_loading"], "Shanghai")
        self.assertEqual(len(sh["milestones"]), 10)
        self.assertTrue(sh["number"].startswith("SH-"))
        by_key = {m["key"]: m for m in sh["milestones"]}
        r = c.patch(self.url(f"shipments/{sh['id']}/milestones/{by_key['booking']['id']}/"), {"actual_on": days(-5)}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Shipment.objects.get(pk=sh["id"]).status, "booked")
        c.patch(self.url(f"shipments/{sh['id']}/milestones/{by_key['departed']['id']}/"), {"actual_on": days(-2)}, format="json")
        obj = Shipment.objects.get(pk=sh["id"])
        self.assertEqual((obj.status, obj.atd), ("in_transit", timezone.localdate() - dt.timedelta(days=2)))
        c.patch(self.url(f"shipments/{sh['id']}/milestones/{by_key['booking']['id']}/"), {"actual_on": days(-4)}, format="json")
        self.assertEqual(Shipment.objects.get(pk=sh["id"]).status, "in_transit")  # وضعیت هرگز به عقب برنمی‌گردد
        self.assertTrue(any(e["kind"] == "shipment" for e in c.get(self.url(f"deals/{deal.pk}/events/")).json()))

    def test_air_and_road_milestones(self):
        """نقطه‌های مسیر برای هوایی ۷ و جاده‌ای ۷؛ نوعِ حمل از پرونده به ارث می‌رسد."""
        for mode, n in (("air", 7), ("road", 7)):
            deal = self.make_deal("export", transport_mode=mode, title=mode)
            sh = services.create_shipment(self.store, deal)
            self.assertEqual(sh.mode, mode)
            self.assertEqual(sh.milestones.count(), n)

    def test_containers_and_listing_filters(self):
        """افزودن/حذفِ کانتینر؛ فهرستِ محموله‌ها با فیلترِ وضعیت و پرونده؛ محمولهٔ پروندهٔ فروشگاهِ دیگر قابلِ ساخت نیست."""
        deal = self.make_deal("export")
        c = self.api(self.owner)
        sh = c.post(self.url(f"deals/{deal.pk}/shipments/"), {}, format="json").json()
        ct = ContainerType.objects.get(code="40HC")
        r = c.post(self.url(f"shipments/{sh['id']}/containers/"), {"type": ct.id, "number": "MSKU1234567", "gross_weight_kg": "12000"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["type_name"], ct.name_fa)
        self.assertEqual(len(c.get(self.url(f"shipments/{sh['id']}/")).json()["containers"]), 1)
        self.assertEqual(c.delete(self.url(f"shipments/{sh['id']}/containers/{r.json()['id']}/")).status_code, 204)
        self.assertEqual(c.get(self.url(f"shipments/?deal={deal.pk}&status=planned")).json()["count"], 1)
        self.assertEqual(c.get(self.url("shipments/?status=delivered")).json()["count"], 0)
        theirs = services.create_deal(self.other_store, self.other_owner, direction="export", title="x", currency=self.usd)
        r = c.post(self.url("shipments/"), {"deal": theirs.pk}, format="json")
        self.assertEqual(r.status_code, 400)


class PaymentApiTests(TradeCase):
    """پرداخت‌ها و دریافت‌ها."""

    def test_create_validate_late_and_mark_paid(self):
        """مبلغِ منفی/صفر رد؛ پرداختِ گذشته از سررسید «عقب‌افتاده»؛ فیلترِ late؛ mark-paid وضعیت را «انجام‌شد» می‌کند و در تاریخچه می‌نویسد."""
        deal = self.make_deal("export")
        c = self.api(self.owner)
        base = {"deal": deal.pk, "direction": "in", "kind": "advance", "currency": self.usd.pk}
        self.assertEqual(c.post(self.url("payments/"), {**base, "amount": "-5"}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url("payments/"), {**base, "amount": "0"}, format="json").status_code, 400)
        late = c.post(self.url("payments/"), {**base, "amount": "1000", "due_on": days(-3)}, format="json").json()
        c.post(self.url("payments/"), {**base, "amount": "500", "due_on": days(30), "kind": "balance"}, format="json")
        self.assertTrue(late["late"])
        self.assertEqual(c.get(self.url("payments/?late=1")).json()["count"], 1)
        self.assertEqual(c.get(self.url(f"payments/?deal={deal.pk}")).json()["count"], 2)
        r = c.post(self.url(f"payments/{late['id']}/mark-paid/"), {"paid_on": days(-1), "rate_irr": "612000", "reference": "SW123"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        p = Payment.objects.get(pk=late["id"])
        self.assertEqual((p.status, p.reference, p.rate_irr), ("paid", "SW123", Decimal("612000")))
        self.assertFalse(r.json()["late"])
        self.assertTrue(any(e["kind"] == "payment" for e in c.get(self.url(f"deals/{deal.pk}/events/")).json()))
        self.assertEqual(c.post(self.url(f"payments/{late['id']}/mark-paid/"), {"paid_on": "نه"}, format="json").status_code, 400)

    def test_other_store_deal_rejected(self):
        """پرداخت برای پروندهٔ فروشگاهِ دیگر ⇒ ۴۰۰."""
        theirs = services.create_deal(self.other_store, self.other_owner, direction="export", title="x", currency=self.usd)
        r = self.api(self.owner).post(self.url("payments/"), {"deal": theirs.pk, "amount": "10"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("deal", r.json())


class LetterOfCreditApiTests(TradeCase):
    """اعتبار اسنادی و چک‌لیستِ سندها."""

    def test_lc_lifecycle(self):
        """ساخت با ۶ سندِ پیش‌فرض؛ دومی رد؛ بررسیِ مبلغ/مهلت؛ اصلاح شمارندهٔ اصلاح‌ها را زیاد می‌کند؛ ویرایشِ سند و مغایرت؛ حذف."""
        deal = self.make_deal("export", payment_method="lc_sight")
        self.add_line(deal, qty="1000", unit_price="10")  # ۱۰٬۰۰۰ دلار
        c = self.api(self.owner)
        empty = c.get(self.url(f"deals/{deal.pk}/lc/"))  # بدونِ اعتبار: حالتِ خالی (۲۰۰ با lc: null)، نه ۴۰۴ (sweep2)
        self.assertEqual((empty.status_code, empty.json()["lc"]), (200, None))
        body = {"lc_number": "LC-001", "tolerance_pct": "5", "expiry_date": days(25), "latest_shipment_date": days(10)}
        r = c.post(self.url(f"deals/{deal.pk}/lc/"), body, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        out = r.json()
        self.assertEqual(Decimal(out["lc"]["amount"]), Decimal("10000"))
        self.assertEqual(out["lc"]["currency"], self.usd.pk)
        self.assertEqual(out["lc"]["lc_type"], "sight")
        self.assertEqual(len(out["lc"]["documents"]), 6)
        self.assertEqual(c.post(self.url(f"deals/{deal.pk}/lc/"), body, format="json").json()["error"]["code"], "lc_exists")
        # مبلغِ فاکتور از اعتبار بیشتر نیست؛ تاریخِ بارگیری ندارد ⇒ بررسی ok
        self.assertTrue(out["check"]["ok"], out["check"])
        deal.lines.update(unit_price=Decimal("11"))
        services.recalc_totals(deal)
        chk = c.get(self.url(f"deals/{deal.pk}/lc/")).json()["check"]
        self.assertFalse(chk["ok"])  # ۱۱٬۰۰۰ > ۱۰٬۰۰۰ × ۱٫۰۵
        r = c.patch(self.url(f"deals/{deal.pk}/lc/"), {"amount": "11000", "amend": 1}, format="json").json()
        self.assertEqual((r["lc"]["amendments"], r["lc"]["status"]), (1, "amended"))
        self.assertTrue(r["check"]["ok"])
        doc = r["lc"]["documents"][0]
        r = c.patch(self.url(f"deals/{deal.pk}/lc/documents/{doc['id']}/"), {"status": "discrepant", "discrepancy": "نامِ گیرنده فرق دارد"}, format="json")
        self.assertEqual(r.json()["status"], "discrepant")
        self.assertEqual(c.post(self.url(f"deals/{deal.pk}/lc/documents/"), {"kind": "other", "originals": 1}, format="json").status_code, 201)
        self.assertEqual(c.delete(self.url(f"deals/{deal.pk}/lc/")).status_code, 204)

    def test_lc_dates_use_shipment_atd(self):
        """مهلتِ ارائه از تاریخِ بارگیریِ واقعیِ محموله (ATD) محاسبه می‌شود: ATD + ۲۱ روز یا انقضا، هرکدام زودتر."""
        deal = self.make_deal("export", payment_method="lc_sight")
        self.add_line(deal, qty="10", unit_price="10")
        c = self.api(self.owner)
        c.post(self.url(f"deals/{deal.pk}/lc/"), {"lc_number": "L", "expiry_date": days(40)}, format="json")
        services.create_shipment(self.store, deal, atd=timezone.localdate() - dt.timedelta(days=1))
        data = c.get(self.url(f"deals/{deal.pk}/lc/")).json()
        self.assertEqual(data["check"]["dates"]["latest_presentation"], days(20))
        self.assertEqual(data["check"]["dates"]["binding"], "presentation_days")


class CommitmentApiTests(TradeCase):
    """تعهدِ ارزیِ صادرات و رفعِ آن."""

    def setUp(self):
        """یک پروندهٔ صادراتی."""
        super().setUp()
        self.deal = self.make_deal("export")
        self.c = self.api(self.owner)

    def make(self, amount="1000", **extra):
        """ساختِ تعهد از راهِ API."""
        body = {"deal": self.deal.pk, "declaration_no": "K-1405-77", "declared_on": days(-10), "amount": amount, "currency": self.usd.pk, **extra}
        return self.c.post(self.url("commitments/"), body, format="json")

    def test_only_export_deals(self):
        """برای پروندهٔ واردات تعهدِ ارزی ساخته نمی‌شود."""
        imp = self.make_deal("import", title="imp")
        r = self.c.post(self.url("commitments/"), {"deal": imp.pk, "amount": "10"}, format="json")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "not_export"))

    def test_default_deadline_from_param(self):
        """مهلتِ خالی با پارامترِ قابل‌ویرایشِ `export_fx_deadline_days` (حدسی؛ نه قانونی) از تاریخِ اظهار پر می‌شود؛ مهلتِ صریح محترم است."""
        n = int(params.get_num("export_fx_deadline_days"))
        r = self.make().json()
        self.assertEqual(r["due_on"], (timezone.localdate() - dt.timedelta(days=10) + dt.timedelta(days=n)).isoformat())
        self.assertEqual(self.make(due_on=days(7)).json()["due_on"], days(7))
        self.assertEqual(params.get_param("export_fx_deadline_days").confidence, "guess")

    def test_settlement_flow(self):
        """تسویهٔ بخشی ⇒ «partial» و باقی‌مانده؛ بیش از باقی‌مانده رد؛ تسویهٔ کامل ⇒ «settled» و از فهرستِ باز و گزارش بیرون می‌رود."""
        cid = self.make("1000", due_on=days(30)).json()["id"]
        r = self.c.post(self.url(f"commitments/{cid}/settle/"), {"method": "sell_market", "amount": "400", "reference": "T-1"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        cm = r.json()["commitment"]
        self.assertEqual((Decimal(cm["remaining"]), cm["state"]), (Decimal("600"), "partial"))
        r = self.c.post(self.url(f"commitments/{cid}/settle/"), {"method": "own_import", "amount": "700"}, format="json")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "over_settle"))
        self.assertEqual(Decimal(r.json()["error"]["data"]["remaining"]), Decimal("600"))
        self.assertEqual(self.c.post(self.url(f"commitments/{cid}/settle/"), {"method": "own_import", "amount": "0"}, format="json").status_code, 400)
        self.assertEqual(len(self.c.get(self.url("reports/commitments/")).json()["results"]), 1)
        self.c.post(self.url(f"commitments/{cid}/settle/"), {"method": "assign_declaration", "amount": "600"}, format="json")
        obj = CurrencyCommitment.objects.get(pk=cid)
        self.assertEqual((obj.state(), obj.remaining), ("settled", Decimal("0")))
        self.assertEqual(self.c.get(self.url("commitments/?open=1")).json()["count"], 0)
        self.assertEqual(self.c.get(self.url("commitments/")).json()["count"], 1)
        self.assertEqual(self.c.get(self.url("reports/commitments/")).json()["results"], [])
        self.assertTrue(any(e["kind"] == "currency" for e in self.c.get(self.url(f"deals/{self.deal.pk}/events/")).json()))

    def test_overdue_state_and_alert(self):
        """تعهدِ گذشته از مهلت ⇒ «overdue»، هشدارِ قرمز (danger) و شمارش در داشبورد؛ پس از تسویه هشدار می‌رود."""
        cid = self.make("500", due_on=days(-2)).json()["id"]
        self.assertEqual(CurrencyCommitment.objects.get(pk=cid).state(), "overdue")
        alerts = self.c.get(self.url("alerts/")).json()["results"]
        fx = [a for a in alerts if a["kind"] == "currency_commitment"]
        self.assertEqual((len(fx), fx[0]["level"]), (1, "danger"))
        dash = self.c.get(self.url("dashboard/")).json()
        self.assertEqual(dash["open_commitments"]["overdue"], 1)
        self.c.post(self.url(f"commitments/{cid}/settle/"), {"method": "sell_bank", "amount": "500"}, format="json")
        self.assertFalse([a for a in self.c.get(self.url("alerts/")).json()["results"] if a["kind"] == "currency_commitment"])

    def test_viewer_reads_but_cannot_settle(self):
        """بیننده فهرست را می‌بیند ولی تسویه نمی‌تواند."""
        cid = self.make("100", due_on=days(30)).json()["id"]
        v = self.api(self.viewer)
        self.assertEqual(v.get(self.url("commitments/")).status_code, 200)
        self.assertEqual(v.post(self.url(f"commitments/{cid}/settle/"), {"method": "other", "amount": "1"}, format="json").status_code, 403)


class RateAndCalcApiTests(TradeCase):
    """نرخ‌ها و ماشین‌حساب‌ها از راهِ API (با پیش‌فرض‌های دیتابیس)."""

    def setUp(self):
        """کلاینتِ مالک."""
        super().setUp()
        self.c = self.api(self.owner)

    def test_rates_latest_and_validation(self):
        """نرخِ منفی رد؛ فهرستِ latest فقط جدیدترینِ هر ارز/نوع؛ حذف."""
        self.assertEqual(self.c.post(self.url("rates/"), {"currency": self.usd.pk, "rate_irr": "-1"}, format="json").status_code, 400)
        old = self.c.post(self.url("rates/"), {"currency": self.usd.pk, "kind": "free", "rate_irr": "590000", "as_of": days(-5) + "T10:00:00Z"}, format="json")
        new = self.c.post(self.url("rates/"), {"currency": self.usd.pk, "kind": "free", "rate_irr": "600000", "source": "دستی"}, format="json")
        self.assertEqual((old.status_code, new.status_code), (201, 201))
        latest = self.c.get(self.url("rates/?latest=1")).json()["results"]
        self.assertEqual([(r["currency_code"], r["rate_irr"][:6]) for r in latest], [("USD", "600000")])
        self.assertEqual(self.c.delete(self.url(f"rates/{old.json()['id']}/")).status_code, 204)
        self.assertEqual(ExchangeRate.objects.filter(store=self.store).count(), 1)

    def test_landed_cost_fills_defaults_and_saves_estimate(self):
        """ماشین‌حسابِ واردات: نرخِ ارز از جدولِ نرخ‌ها، ارزش‌افزوده از RegParam (۱۰٪) و حقوق از تعرفهٔ ثبت‌شده پر می‌شود و در defaults_used گزارش می‌شود؛ ذخیره‌شدنِ برآورد در گزارشِ «بهای تمام‌شده به‌تفکیکِ کالا» می‌آید."""
        self.c.post(self.url("rates/"), {"currency": self.usd.pk, "kind": "free", "rate_irr": "1000000"}, format="json")
        self.c.post(self.url("tariffs/"), {"hs_prefix": "3901", "customs_duty_pct": "5", "commercial_profit_pct": "10", "source": "تعرفهٔ نمونهٔ آزمون", "last_checked": days(-1),
                                           "confidence": "secondary"}, format="json")
        body = {"currency": "USD", "incoterm": "FOB", "freight": "1500", "insurance": "100", "save_title": "گرانول",
                "lines": [{"name": "PE granules", "qty": "20000", "unit": "kg", "unit_price": "1.2", "weight_kg": "20000", "hs_code": "3901.20"}],
                "local_costs": [{"name": "ترخیص", "amount": "500000000"}]}
        r = self.c.post(self.url("calc/landed-cost/"), body, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        out = r.json()
        self.assertEqual(out["landed_cost_irr"], "29940000000")
        self.assertEqual(out["total_cash_irr"], "32884000000")
        used = out["defaults_used"]
        self.assertIn("fx_rate_pay", used)
        self.assertIn("vat_pct", used)
        self.assertEqual(used["tariffs"][0]["prefix"], "3901")
        self.assertTrue(out["estimate_id"])
        self.assertEqual(CostEstimate.objects.get(pk=out["estimate_id"]).kind, "landed")
        rows = self.c.get(self.url("reports/landed-by-product/")).json()["results"]
        self.assertEqual((rows[0]["name"], rows[0]["hs_code"]), ("PE granules", "3901.20"))
        self.assertEqual(self.c.get(self.url("estimates/")).json()["count"], 1)

    def test_calc_errors_are_400_persian(self):
        """ورودیِ نامعتبرِ ماشین‌حساب ⇒ ۴۰۰ با error.code=calc و پیامِ فارسی؛ ماشین‌حسابِ ناشناخته ⇒ ۴۰۴."""
        r = self.c.post(self.url("calc/landed-cost/"), {"currency": "USD", "lines": []}, format="json")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "calc"))
        self.assertEqual(self.c.post(self.url("calc/nothing/"), {}, format="json").status_code, 404)
        r = self.c.post(self.url("calc/currency/"), {"amount": "5", "from": "EUR", "to": "IRR"}, format="json")
        self.assertEqual(r.json()["error"]["code"], "no_rate")

    def test_other_calculators(self):
        """export-price، incoterm-convert، container، lc-dates، currency و market-score از API همان عددهای دست‌حساب را می‌دهند."""
        self.c.post(self.url("rates/"), {"currency": self.usd.pk, "kind": "free", "rate_irr": "600000"}, format="json")
        e = self.c.post(self.url("calc/export-price/"), {"currency": "USD", "unit_cost_irr": "70000", "qty": "100000", "margin_pct": "20", "freight": "1200"}, format="json").json()
        self.assertEqual(e["defaults_used"]["fx_rate"], "آخرین نرخِ ثبت‌شده")
        self.assertEqual(e["exw_irr"], "8400000000")
        self.assertEqual(e["terms"]["EXW"]["foreign"], "14000")  # ۸٫۴ میلیارد ریال ÷ ۶۰۰٬۰۰۰
        cv = self.c.post(self.url("calc/incoterm-convert/"), {"from_term": "EXW", "to_term": "FOB", "price": "8400", "costs": {"origin_inland": 30, "export_clearance": 20, "origin_port": 40}}, format="json").json()
        self.assertEqual(cv["price_to"], "8490")
        ct = self.c.post(self.url("calc/container/"), {"volume_cbm": "60", "weight_kg": "18000", "containers": ["20DC", "40HC"]}, format="json").json()
        self.assertEqual({o["code"]: o["count"] for o in ct["options"]}, {"40HC": 1, "20DC": 3})
        lc = self.c.post(self.url("calc/lc-dates/"), {"amount": "10400", "lc_amount": "10000", "tolerance_pct": "5", "shipment_date": "2026-12-10", "expiry_date": "2026-12-25"}, format="json").json()
        self.assertEqual(lc["dates"]["latest_presentation"], "2026-12-25")
        cur = self.c.post(self.url("calc/currency/"), {"amount": "100", "from": "USD", "to": "IRR"}, format="json").json()
        self.assertEqual(cur["irr"], "60000000")
        ms = self.c.post(self.url("calc/market-score/"), {"scores": {"demand": 5}}, format="json").json()
        self.assertEqual(ms["total"], "25")
        bad = self.c.post(self.url("calc/lc-dates/"), {"shipment_date": "10/12/2026"}, format="json")
        self.assertEqual(bad.status_code, 400)


class TariffMarketPartySettingsTests(TradeCase):
    """تعرفه، بازارشناسی، طرف‌ها و تنظیمات."""

    def setUp(self):
        """کلاینتِ مالک."""
        super().setUp()
        self.c = self.api(self.owner)

    def test_tariff_longest_prefix_and_stale(self):
        """جست‌وجوی تعرفه بلندترین پیشوند را می‌گیرد؛ ردیفِ بدونِ تاریخ/قدیمی «stale» است؛ پیشوندِ کوتاه‌تر از ۴ رقم رد می‌شود؛ نبودِ نرخ پیامِ یادآوری می‌دهد."""
        self.assertEqual(self.c.post(self.url("tariffs/"), {"hs_prefix": "39", "customs_duty_pct": "1"}, format="json").status_code, 400)
        self.c.post(self.url("tariffs/"), {"hs_prefix": "3901", "customs_duty_pct": "5"}, format="json")
        self.c.post(self.url("tariffs/"), {"hs_prefix": "390120", "customs_duty_pct": "7", "last_checked": days(-3), "source": "x"}, format="json")
        r = self.c.get(self.url("tariffs/lookup/?hs=3901.20.10")).json()
        self.assertEqual((r["found"], r["tariff"]["hs_prefix"], r["stale"]), (True, "390120", False))
        r = self.c.get(self.url("tariffs/lookup/?hs=3901.90")).json()
        self.assertEqual((r["tariff"]["hs_prefix"], r["stale"]), ("3901", True))
        r = self.c.get(self.url("tariffs/lookup/?hs=8413")).json()
        self.assertFalse(r["found"])
        self.assertIn("نرخی ثبت نشده", r["message"])
        self.assertEqual(self.c.post(self.url("tariffs/"), {"hs_prefix": "3901", "customs_duty_pct": "9"}, format="json").status_code, 400)  # یکتا در هر کشور

    def test_market_score_saved_and_recomputed(self):
        """نمرهٔ بازارشناسی هنگامِ ساخت و ویرایش از امتیازها محاسبه می‌شود (نه از ورودی)."""
        scores = {k: 5 for k in ("demand", "competition", "tariff_access", "logistics", "payment_risk", "compliance_risk")}
        r = self.c.post(self.url("market/"), {"title": "آذربایجان", "country": self.az.pk, "scores": scores, "total_score": "1"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(Decimal(r.json()["total_score"]), Decimal("100"))
        mid = r.json()["id"]
        r = self.c.patch(self.url(f"market/{mid}/"), {"scores": {**scores, "demand": 1}}, format="json")
        self.assertEqual(Decimal(r.json()["total_score"]), Decimal("80"))  # ۲۵ × ۱ ÷ ۵ = ۵ به‌جای ۲۵ ⇒ ۱۰۰ − ۲۰
        self.assertEqual(self.c.get(self.url("market/?country=AZ")).json()["count"], 1)

    def test_party_notes_screening_history(self):
        """طرف: یادداشتِ تماس وضعیتِ «سرنخ» را «تماس گرفته شد» می‌کند؛ غربالگری تاریخ می‌گیرد و «رد شد» طرف را مسدود می‌کند؛ سابقه پرونده‌ها را می‌شمارد."""
        party = self.c.post(self.url("parties/"), {"kind": "buyer", "name_en": "Green Fields", "name_fa": "گرین فیلدز", "country": self.az.pk}, format="json").json()
        self.assertEqual(party["status"], "prospect")
        self.assertEqual(party["screening_status"], "unscreened")
        n = self.c.post(self.url(f"parties/{party['id']}/notes/"), {"kind": "call", "text": "اولین تماس", "next_action": "ارسال کاتالوگ", "next_action_on": days(2)}, format="json")
        self.assertEqual(n.status_code, 201, n.content)
        self.assertEqual(Party.objects.get(pk=party["id"]).status, "contacted")
        self.assertEqual(self.c.post(self.url(f"parties/{party['id']}/screening/"), {"status": "weird"}, format="json").status_code, 400)
        r = self.c.post(self.url(f"parties/{party['id']}/screening/"), {"status": "clear", "note": "فهرست‌های تحریمیِ رسمی بررسی شد"}, format="json").json()
        self.assertEqual((r["screening_status"], r["screened_at"]), ("clear", timezone.localdate().isoformat()))
        r = self.c.post(self.url(f"parties/{party['id']}/screening/"), {"status": "blocked"}, format="json").json()
        self.assertEqual(r["status"], "blocked")
        self.make_deal("export", party=Party.objects.get(pk=party["id"]))
        hist = self.c.get(self.url(f"parties/{party['id']}/history/")).json()
        self.assertEqual(len(hist["deals"]), 1)
        self.assertEqual(self.c.get(self.url("parties/?q=گرین")).json()["count"], 1)
        self.assertEqual(self.c.get(self.url("parties/?screening=blocked&kind=buyer")).json()["count"], 1)
        self.assertEqual(self.c.get(self.url("parties/999999/history/")).status_code, 404)

    def test_screening_alert_for_active_unscreened_party(self):
        """طرفِ «در مذاکره» که غربالگری نشده هشدارِ «screening» می‌سازد."""
        Party.objects.create(store=self.store, kind="supplier", name_en="Supplier Co", status="negotiating")
        kinds = {a["kind"] for a in self.c.get(self.url("alerts/")).json()["results"]}
        self.assertIn("screening", kinds)

    def test_settings_roundtrip_and_card_alert(self):
        """تنظیمات خودکار ساخته می‌شود؛ ویرایش ذخیره می‌شود؛ کارتِ بازرگانیِ منقضی هشدارِ قرمز می‌دهد و نبودنِ تاریخ یادآوریِ info."""
        s = self.c.get(self.url("settings/")).json()
        self.assertEqual(s["legal_name_en"], "")
        self.assertIn("card-missing", {a["key"] for a in self.c.get(self.url("alerts/")).json()["results"]})
        r = self.c.patch(self.url("settings/"), {"legal_name_en": "ABAone Co.", "commercial_card_expiry": days(-1), "vat_pct": "9"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        alerts = self.c.get(self.url("alerts/")).json()["results"]
        card = [a for a in alerts if a["key"] == "card-expiry"]
        self.assertEqual(card[0]["level"], "danger")
        self.assertNotIn("card-missing", {a["key"] for a in alerts})
        from .params import vat_pct

        self.assertEqual(vat_pct(self.store), (Decimal("9.000"), "store"))


class AlertAckReportExcelTests(TradeCase):
    """هشدارهای «دیدم»، گزارش‌ها و اکسل."""

    def setUp(self):
        """کلاینتِ مالک و یک پرونده با پرداختِ عقب‌افتاده."""
        super().setUp()
        self.c = self.api(self.owner)
        self.deal = self.make_deal("export", title="گزارش")
        self.add_line(self.deal, qty="10", unit_price="5")
        self.c.post(self.url("payments/"), {"deal": self.deal.pk, "direction": "in", "kind": "advance", "amount": "250", "currency": self.usd.pk, "due_on": days(-1)}, format="json")

    def test_ack_hides_alert_for_that_user_only(self):
        """«دیدم» هشدار را فقط برای همان کاربر پنهان می‌کند؛ ?all=1 همه را نشان می‌دهد؛ کلیدِ خالی رد می‌شود."""
        key = [a["key"] for a in self.c.get(self.url("alerts/")).json()["results"] if a["kind"] == "payment_due"][0]
        self.assertEqual(self.c.post(self.url("alerts/ack/"), {"key": ""}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("alerts/ack/"), {"key": key}, format="json").status_code, 200)
        self.assertNotIn(key, [a["key"] for a in self.c.get(self.url("alerts/")).json()["results"]])
        self.assertIn(key, [a["key"] for a in self.c.get(self.url("alerts/?all=1")).json()["results"]])
        self.assertIn(key, [a["key"] for a in self.api(self.admin).get(self.url("alerts/")).json()["results"]])
        self.assertEqual(self.c.get(self.url("alerts/?level=info")).json()["results"][0]["level"], "info")

    def test_alerts_have_no_external_channel(self):
        """هشدارها فقط JSONِ داخلِ برنامه‌اند: ماژولِ alerts هیچ مودولِ ایمیل/پیامک/شبکه‌ای را import نمی‌کند."""
        import ast
        import inspect

        from . import alerts

        imported = set()
        for node in ast.walk(ast.parse(inspect.getsource(alerts))):
            if isinstance(node, ast.Import):
                imported.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(("." * node.level) + (node.module or ""))
        banned = {"smtplib", "requests", "urllib", "urllib.request", "http.client", "socket", "django.core.mail", "telegram", "httpx"}
        self.assertFalse(banned & imported, imported)

    def test_reports(self):
        """گزارش‌های deals-by-stage، payments، shipments و party؛ گزارشِ ناشناخته ⇒ ۴۰۴."""
        r = self.c.get(self.url("reports/deals-by-stage/")).json()
        self.assertEqual(sum(x["count"] for x in r["export"]), 1)
        self.assertEqual(r["status"]["export"]["open"], 1)
        pay = self.c.get(self.url("reports/payments/")).json()
        self.assertEqual(Decimal(pay["in:USD"]["late"]), Decimal("250"))
        sh = services.create_shipment(self.store, self.deal, eta=timezone.localdate() + dt.timedelta(days=5))
        rows = self.c.get(self.url("reports/shipments/?days=30")).json()["results"]
        self.assertEqual([x["number"] for x in rows], [sh.number])
        self.assertEqual(self.c.get(self.url("reports/zzz/")).status_code, 404)

    def test_excel_export(self):
        """خروجیِ اکسل یک فایلِ xlsx معتبر (zip) با برگه‌های فارسی است؛ بیننده هم می‌تواند بگیرد؛ بخشِ نامعتبر ⇒ ۴۰۰."""
        r = self.c.get(self.url("reports/export.xlsx"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("spreadsheetml", r["Content-Type"])
        self.assertIn("attachment", r["Content-Disposition"])
        z = zipfile.ZipFile(io.BytesIO(r.content))
        self.assertIn("xl/workbook.xml", z.namelist())
        wb = z.read("xl/workbook.xml").decode("utf-8")
        for name in ("پرونده‌ها", "پرداخت‌ها", "محموله‌ها", "تعهدهای ارزی", "طرف‌ها", "کالاها", "بهای تمام‌شده"):
            self.assertIn(name, wb)
        sheets = b"".join(z.read(n) for n in z.namelist() if n.startswith("xl/worksheets/")).decode("utf-8", "ignore")
        self.assertIn(self.deal.number, sheets + z.read("xl/sharedStrings.xml").decode("utf-8") if "xl/sharedStrings.xml" in z.namelist() else sheets)
        one = self.api(self.viewer).get(self.url("reports/export.xlsx?which=deals"))
        self.assertEqual(one.status_code, 200)
        self.assertEqual(self.c.get(self.url("reports/export.xlsx?which=secrets")).status_code, 400)

    def test_dashboard_shape(self):
        """داشبورد: شمارنده‌ها، هشدارها و مرحله‌ها."""
        d = self.api(self.viewer).get(self.url("dashboard/")).json()
        self.assertEqual(d["open_deals"], {"import": 0, "export": 1})
        self.assertEqual(d["total_deals"], 1)
        self.assertGreaterEqual(d["alerts"]["danger"], 1)
        self.assertIn("stages", d)
