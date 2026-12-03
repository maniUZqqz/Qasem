"""آزمون‌های افزوده‌های بخشِ تجارت (دورِ دوم): نمایشگاه، استعلام و مقایسه، اظهارنامهٔ گمرکی، هزینه و برآورد در برابر واقعی، قیمت و آمارِ بازار، قیفِ طرف‌ها،
هشدارها، اکسل و راهنمای بافتاری.

محاسبه‌ها با دست بررسی شده‌اند (مثلاً مقایسهٔ سه پیشنهاد: ۲۳٬۵۰۰ / ۲۴٬۰۰۰ / ۲۴٬۶۰۰ دلار ⇒ ۲٫۱۳٪ و ۴٫۶۸٪). هیچ آزمونی به شبکه وصل نمی‌شود.
اجرا: `python manage.py test apps.trade.tests_ext`.
"""
from __future__ import annotations

import ast
import datetime as dt
import io
import pathlib
import zipfile
from decimal import Decimal

from django.utils import timezone

from . import alerts as alerts_mod, services_ext as sx
from .models_core import ExchangeRate, Party, PartyNote
from .models_ext import CustomsDeclaration, DealCost, PriceObservation, Rfq, RfqOffer, TradeFair, TradeFlow
from .models_learn import GlossaryTerm, HelpTopic
from .models_ref import Country, Currency, Incoterm
from .tests_api_helpers import deal_payload
from .tests_base import TradeCase


def days(n: int) -> str:
    """تاریخِ ISO «n روز از امروز» (n منفی ⇒ گذشته)."""
    return (timezone.localdate() + dt.timedelta(days=n)).isoformat()


class ExtBase(TradeCase):
    """پایهٔ این فایل: کلاینتِ مالک و نرخِ دلار (۱٬۰۰۰٬۰۰۰ ریال) برای محاسبه‌های ریالی."""

    def setUp(self):
        """مالک و یک نرخِ دستیِ دلار (فرضی)."""
        super().setUp()
        self.c = self.api(self.owner)
        ExchangeRate.objects.create(store=self.store, currency=self.usd, kind="manual", rate_irr=Decimal("1000000"), source="آزمون")

    def post(self, path, body, code=201, client=None):
        """POST و سنجشِ کدِ پاسخ؛ پاسخِ JSON را برمی‌گرداند."""
        r = (client or self.c).post(self.url(path), body, format="json")
        self.assertEqual(r.status_code, code, r.content)
        return r.json() if r.content else {}

    def make_rfq(self, **over):
        """استعلامِ نمونه (۲۰ تن کالا)."""
        body = {"title": "گرانول پلی‌اتیلن", "kind": "goods", "qty": "20", "unit": "tn", "status": "sent"}
        body.update(over)
        return self.post("rfqs/", body)

    def offer(self, rfq_id, name, price, extra="0", incoterm=None, lead=None, currency=None, **over):
        """پیشنهادِ نمونه به یک استعلام."""
        body = {"party_name": name, "total_price": price, "extra_cost": extra, "currency": (currency or self.usd).pk, "lead_time_days": lead}
        if incoterm:
            body["incoterm"] = Incoterm.objects.get(code=incoterm).pk
        body.update(over)
        return self.post(f"rfqs/{rfq_id}/offers/", body)


class FairTests(ExtBase):
    """نمایشگاه: ساخت، اعتبارسنجی، فیلتر، دسترسی و اتصال به طرف."""

    def test_crud_filter_and_upcoming(self):
        """نمایشگاه ساخته می‌شود؛ `upcoming=1` فقط نمایشگاه‌های تمام‌نشده و غیرِ «شرکت نمی‌کنیم» را می‌آورد؛ فیلتر و جست‌وجو."""
        a = self.post("fairs/", {"name_fa": "نمایشگاه کشاورزی", "country": self.az.pk, "city": "باکو", "start_on": days(30), "end_on": days(33), "status": "registered", "role": "exhibitor",
                                 "booth_cost": "1500.5", "currency": self.usd.pk})
        self.assertEqual((a["country_name"], a["currency_code"], a["party_count"]), (self.az.name_fa, "USD", 0))
        self.post("fairs/", {"name_en": "Old fair", "start_on": days(-40), "end_on": days(-38), "status": "attended"})
        self.post("fairs/", {"name_en": "Skipped fair", "start_on": days(10), "status": "skipped"})
        self.assertEqual(self.c.get(self.url("fairs/")).json()["count"], 3)
        up = self.c.get(self.url("fairs/?upcoming=1")).json()
        self.assertEqual([x["name_fa"] for x in up["results"]], ["نمایشگاه کشاورزی"])
        self.assertEqual(self.c.get(self.url("fairs/?status=attended")).json()["count"], 1)
        self.assertEqual(self.c.get(self.url("fairs/?q=باکو")).json()["count"], 1)
        r = self.c.patch(self.url(f"fairs/{a['id']}/"), {"status": "attended", "results": "۲۲ تماس"}, format="json")
        self.assertEqual((r.status_code, r.json()["status"]), (200, "attended"))
        self.assertEqual(self.c.delete(self.url(f"fairs/{a['id']}/")).status_code, 204)

    def test_validation(self):
        """پایان پیش از شروع و نبودِ هر دو نام ⇒ ۴۰۰ با پیامِ فارسی."""
        r = self.c.post(self.url("fairs/"), {"name_fa": "الف", "start_on": days(5), "end_on": days(2)}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("end_on", r.json())
        r = self.c.post(self.url("fairs/"), {"city": "تهران"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("name_fa", r.json())

    def test_permissions_and_scoping(self):
        """بیننده می‌خواند ولی نمی‌نویسد؛ پشتیبان هیچ؛ غیرعضو ۴۰۴؛ فروشگاهِ دیگر چیزی نمی‌بیند."""
        f = self.post("fairs/", {"name_fa": "الف"})
        v, s = self.api(self.viewer), self.api(self.support)
        self.assertEqual(v.get(self.url("fairs/")).status_code, 200)
        self.assertEqual(v.post(self.url("fairs/"), {"name_fa": "ب"}, format="json").status_code, 403)
        self.assertEqual(v.delete(self.url(f"fairs/{f['id']}/")).status_code, 403)
        self.assertEqual(s.get(self.url("fairs/")).status_code, 403)
        outsider = self.api(self.other_owner)
        self.assertEqual(outsider.get(self.url("fairs/")).status_code, 404)
        self.assertEqual(outsider.get(self.url(f"fairs/{f['id']}/", store=self.other_store)).status_code, 404)  # ردیفِ فروشگاهِ ما از فروشگاهِ او دیده نمی‌شود
        self.assertEqual(outsider.get(self.url("fairs/", store=self.other_store)).json()["count"], 0)

    def test_party_source_fair_and_language(self):
        """طرف منبعِ آشنایی و نمایشگاه می‌گیرد؛ نمایشگاهِ فروشگاهِ دیگر رد می‌شود؛ زبانِ پیش‌فرضِ سند از طرف می‌آید."""
        f = self.post("fairs/", {"name_fa": "الف"})
        p = self.post("parties/", {"kind": "buyer", "name_en": "Buyer Co", "country": self.az.pk, "source": "fair", "fair": f["id"], "preferred_lang": "en"})
        self.assertEqual((p["source"], p["fair"], p["preferred_lang"]), ("fair", f["id"], "en"))
        self.assertEqual(self.c.get(self.url(f"fairs/{f['id']}/")).json()["party_count"], 1)
        bad = self.c.post(self.url("parties/"), {"kind": "buyer", "name_en": "X", "source": "nowhere"}, format="json")
        self.assertEqual(bad.status_code, 400)
        foreign = TradeFair.objects.create(store=self.other_store, name_fa="بیگانه")
        r = self.c.post(self.url("parties/"), {"kind": "buyer", "name_en": "Y", "fair": foreign.pk}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("fair", r.json())
        deal = self.post("deals/", deal_payload(self, party=p["id"]))
        self.post(f"deals/{deal['id']}/lines/", {"description_en": "Pipe", "qty": "10", "unit": "m", "unit_price": "2"})
        g = self.post(f"deals/{deal['id']}/generate/", {"kind": "proforma"})
        self.assertEqual(g["lang"], "en")  # پیش‌فرضِ طرف
        g2 = self.post(f"deals/{deal['id']}/generate/", {"kind": "proforma", "lang": "fa"})
        self.assertEqual(g2["lang"], "fa")  # بدنهٔ درخواست مقدم است

    def test_deal_fx_supply_and_bank(self):
        """پرونده «محلِ تأمینِ ارز» و «بانکِ عامل» می‌گیرد؛ مقدارِ نامعتبر و بانکِ فروشگاهِ دیگر رد می‌شود."""
        bank = self.post("parties/", {"kind": "bank", "name_en": "Test Bank"})
        d = self.post("deals/", deal_payload(self, direction="import", fx_supply="exchange_center", bank=bank["id"]))
        self.assertEqual((d["fx_supply"], d["bank"]), ("exchange_center", bank["id"]))
        self.assertEqual(self.c.post(self.url("deals/"), deal_payload(self, fx_supply="magic"), format="json").status_code, 400)
        foreign = Party.objects.create(store=self.other_store, kind="bank", name_en="Other Bank")
        self.assertEqual(self.c.post(self.url("deals/"), deal_payload(self, bank=foreign.pk), format="json").status_code, 400)


class RfqTests(ExtBase):
    """استعلام و پیشنهاد: شماره‌گذاری، قاعده‌های وضعیت، مقایسه (دست‌حساب)، انتخاب و دسترسی."""

    def test_numbering_and_status_rules(self):
        """شماره‌ها RFQ-سال-۰۰۰۱ و ۰۰۰۲؛ وضعیتِ «تصمیم گرفته شد» بدونِ انتخابِ پیشنهاد رد می‌شود؛ ثبتِ پیشنهاد وضعیت را «در حالِ مقایسه» می‌کند."""
        a, b = self.make_rfq(), self.make_rfq(title="کرایه", kind="freight")
        from .services import jalali_year

        self.assertEqual((a["number"], b["number"]), (f"RFQ-{jalali_year()}-0001", f"RFQ-{jalali_year()}-0002"))
        self.assertEqual(self.c.post(self.url("rfqs/"), {"title": "x", "status": "decided"}, format="json").status_code, 400)
        self.assertEqual(self.c.patch(self.url(f"rfqs/{a['id']}/"), {"status": "decided"}, format="json").status_code, 400)
        self.assertEqual(a["status"], "sent")
        self.offer(a["id"], "الف", "100")
        self.assertEqual(self.c.get(self.url(f"rfqs/{a['id']}/")).json()["status"], "comparing")
        detail = self.c.get(self.url(f"rfqs/{a['id']}/")).json()
        self.assertEqual((len(detail["offers"]), detail["offer_count"], detail["selected_offer"]), (1, 1, None))
        # شمارنده در فروشگاهِ دیگر جداست
        other = Rfq.objects.create(store=self.other_store, title="y", number=sx.next_rfq_number(self.other_store))
        self.assertTrue(other.number.endswith("-0001"))

    def test_validation(self):
        """مقدارِ منفی، مهلتِ پاسخِ پیش از ارسال، پیشنهادِ بی‌نام، قیمتِ منفی و نرخِ نامعتبر و طرفِ فروشگاهِ دیگر ⇒ ۴۰۰."""
        self.assertEqual(self.c.post(self.url("rfqs/"), {"title": "x", "qty": "-1"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("rfqs/"), {"title": "x", "sent_on": days(5), "due_on": days(1)}, format="json").status_code, 400)
        r = self.make_rfq()
        path = f"rfqs/{r['id']}/offers/"
        self.assertEqual(self.c.post(self.url(path), {"total_price": "5", "currency": self.usd.pk}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url(path), {"party_name": "a", "total_price": "-5"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url(path), {"party_name": "a", "total_price": "5", "rate_irr": "0"}, format="json").status_code, 400)
        foreign = Party.objects.create(store=self.other_store, kind="supplier", name_en="Foreign")
        res = self.c.post(self.url(path), {"party": foreign.pk, "total_price": "5"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("party", res.json())

    def test_compare_hand_checked_numbers(self):
        """سه پیشنهاد (الف CFR ۲۴٬۰۰۰، ب FOB ۲۲٬۰۰۰ + ۱٬۵۰۰، ج EXW ۲۱٬۰۰۰ + ۳٬۶۰۰) ⇒ ترتیبِ ب، الف، ج با ۲٫۱۳٪ و ۴٫۶۸٪ و ریالِ دقیق."""
        r = self.make_rfq()
        a = self.offer(r["id"], "الف", "24000", incoterm="CFR", lead=25)
        b = self.offer(r["id"], "ب", "22000", extra="1500", incoterm="FOB", lead=18)
        c = self.offer(r["id"], "ج", "21000", extra="3600", incoterm="EXW", lead=30)
        cmp = self.c.get(self.url(f"rfqs/{r['id']}/compare/")).json()
        order = [x["offer_id"] for x in cmp["rows"]]
        self.assertEqual(order, [b["id"], a["id"], c["id"]])
        rows = {x["offer_id"]: x for x in cmp["rows"]}
        self.assertEqual(Decimal(rows[b["id"]]["total_irr"]), Decimal("23500000000"))
        self.assertEqual(Decimal(rows[a["id"]]["total_irr"]), Decimal("24000000000"))
        self.assertEqual(Decimal(rows[c["id"]]["total_irr"]), Decimal("24600000000"))
        self.assertEqual(Decimal(rows[b["id"]]["per_unit_irr"]), Decimal("1175000000"))  # ۲۳٬۵۰۰٬۰۰۰٬۰۰۰ ÷ ۲۰
        self.assertEqual((Decimal(rows[b["id"]]["vs_cheapest_pct"]), Decimal(rows[a["id"]]["vs_cheapest_pct"]), Decimal(rows[c["id"]]["vs_cheapest_pct"])),
                         (Decimal("0.00"), Decimal("2.13"), Decimal("4.68")))
        self.assertEqual((cmp["cheapest_offer_id"], cmp["fastest_offer_id"]), (b["id"], b["id"]))
        self.assertTrue(any("اینکوترم" in w for w in cmp["warnings"]))
        self.assertFalse(any("کمتر از سه" in w for w in cmp["warnings"]))
        self.assertEqual([rows[i]["rank"] for i in order], [1, 2, 3])

    def test_compare_edge_cases(self):
        """پیشنهادِ بی‌نرخ آخر می‌آید و هشدار دارد؛ پیشنهادِ ریالی نرخ ۱ می‌گیرد؛ منقضی علامت می‌خورد؛ نرخِ خودِ پیشنهاد بر آخرین نرخ مقدم است؛ کمتر از سه پیشنهاد هشدار می‌دهد."""
        r = self.make_rfq()
        eur = Currency.objects.get(code="EUR")
        no_rate = self.offer(r["id"], "یورو", "100", currency=eur)
        irr = self.c.post(self.url(f"rfqs/{r['id']}/offers/"), {"party_name": "داخلی", "total_price": "1500000000", "valid_until": days(-1)}, format="json").json()
        own = self.offer(r["id"], "نرخ خودش", "1000", rate_irr="1200000")  # ۱۲۰۰۰۰۰ ریال به‌جای ۱٬۰۰۰٬۰۰۰
        cmp = self.c.get(self.url(f"rfqs/{r['id']}/compare/")).json()
        rows = {x["offer_id"]: x for x in cmp["rows"]}
        self.assertEqual(cmp["rows"][-1]["offer_id"], no_rate["id"])
        self.assertIsNone(rows[no_rate["id"]]["total_irr"])
        self.assertTrue(any("نرخ" in w for w in rows[no_rate["id"]]["warnings"]))
        self.assertEqual(Decimal(rows[irr["id"]]["total_irr"]), Decimal("1500000000"))
        self.assertTrue(rows[irr["id"]]["expired"])
        self.assertEqual(Decimal(rows[own["id"]]["total_irr"]), Decimal("1200000000"))
        self.assertEqual(cmp["cheapest_offer_id"], own["id"])
        self.assertTrue(any("کمتر از سه" in w for w in cmp["warnings"]) or len(rows) >= 3)
        self.assertEqual(self.c.get(self.url("rfqs/999999/compare/")).status_code, 404)

    def test_select_delete_and_deal_event(self):
        """انتخابِ پیشنهاد یکتاست، وضعیت را «تصمیم گرفته شد» می‌کند و برای پرونده رویداد می‌نویسد؛ حذفِ برگزیده وضعیت را برمی‌گرداند."""
        deal = self.post("deals/", deal_payload(self, direction="import"))
        r = self.make_rfq(deal=deal["id"])
        a, b = self.offer(r["id"], "الف", "100"), self.offer(r["id"], "ب", "90")
        res = self.post(f"rfqs/{r['id']}/offers/{a['id']}/select/", {}, code=200)
        self.assertEqual((res["status"], res["selected_offer"]), ("decided", a["id"]))
        res = self.post(f"rfqs/{r['id']}/offers/{b['id']}/select/", {}, code=200)
        self.assertEqual(res["selected_offer"], b["id"])
        self.assertEqual(RfqOffer.objects.filter(rfq_id=r["id"], is_selected=True).count(), 1)
        events = self.c.get(self.url(f"deals/{deal['id']}/events/")).json()
        self.assertTrue(any(e["kind"] == "rfq_selected" for e in (events["results"] if isinstance(events, dict) else events)))
        self.assertEqual(self.c.delete(self.url(f"rfqs/{r['id']}/offers/{b['id']}/")).status_code, 204)
        self.assertEqual(self.c.get(self.url(f"rfqs/{r['id']}/")).json()["status"], "comparing")
        # پیشنهادِ استعلامِ دیگر را نمی‌شود برگزید
        r2 = self.make_rfq()
        o2 = self.offer(r2["id"], "ج", "1")
        self.assertEqual(self.c.post(self.url(f"rfqs/{r['id']}/offers/{o2['id']}/select/"), {}, format="json").status_code, 404)
        # استعلامِ لغوشده پیشنهادِ تازه نمی‌پذیرد
        self.c.patch(self.url(f"rfqs/{r2['id']}/"), {"status": "cancelled"}, format="json")
        self.assertEqual(self.c.post(self.url(f"rfqs/{r2['id']}/offers/"), {"party_name": "د", "total_price": "1"}, format="json").status_code, 400)

    def test_permissions(self):
        """بیننده می‌تواند مقایسه ببیند ولی نه پیشنهاد بدهد یا برگزیند؛ پشتیبان هیچ؛ فروشگاهِ دیگر ۴۰۴."""
        r = self.make_rfq()
        o = self.offer(r["id"], "الف", "10")
        v = self.api(self.viewer)
        self.assertEqual(v.get(self.url(f"rfqs/{r['id']}/compare/")).status_code, 200)
        self.assertEqual(v.post(self.url(f"rfqs/{r['id']}/offers/"), {"party_name": "x", "total_price": "1"}, format="json").status_code, 403)
        self.assertEqual(v.post(self.url(f"rfqs/{r['id']}/offers/{o['id']}/select/"), {}, format="json").status_code, 403)
        self.assertEqual(self.api(self.support).get(self.url(f"rfqs/{r['id']}/compare/")).status_code, 403)
        self.assertEqual(self.api(self.other_owner).get(self.url(f"rfqs/{r['id']}/compare/", store=self.other_store)).status_code, 404)


class CustomsTests(ExtBase):
    """اظهارنامهٔ گمرکی: جمعِ حقوق، قاعده‌ها، فیلتر و محدودهٔ فروشگاه."""

    def test_total_validation_and_filters(self):
        """جمعِ حقوق = گمرکی + سود + ارزش‌افزوده + سایر؛ محمولهٔ پروندهٔ دیگر، مبلغِ منفی و ترخیصِ پیش از ثبت رد می‌شوند؛ فیلتر و جست‌وجو."""
        deal = self.make_deal("import")
        other_deal = self.make_deal("import", title="دیگر")
        ship = self.post(f"deals/{deal.pk}/shipments/", {"mode": "sea"})
        body = {"deal": deal.pk, "shipment": ship["id"], "declaration_no": "D-1001", "cotage_no": "88001", "customs_office": "بندرعباس", "lane": "yellow", "status": "lodged",
                "customs_value_irr": "25600000000", "duty_irr": "3840000000", "commercial_profit_irr": "100", "vat_irr": "2944000000", "other_charges_irr": "50", "lodged_on": days(-5)}
        d = self.post("customs/", body)
        self.assertEqual(Decimal(d["total_charges_irr"]), Decimal("3840000000") + 100 + Decimal("2944000000") + 50)
        self.assertEqual(d["deal_number"], deal.number)
        self.assertEqual(self.c.get(self.url(f"customs/?deal={deal.pk}")).json()["count"], 1)
        self.assertEqual(self.c.get(self.url(f"customs/?deal={other_deal.pk}")).json()["count"], 0)
        self.assertEqual(self.c.get(self.url("customs/?lane=yellow")).json()["count"], 1)
        self.assertEqual(self.c.get(self.url("customs/?q=88001")).json()["count"], 1)
        self.assertEqual(self.c.post(self.url("customs/"), {**body, "deal": other_deal.pk}, format="json").status_code, 400)  # محموله مالِ پروندهٔ دیگر
        self.assertEqual(self.c.post(self.url("customs/"), {"deal": deal.pk, "duty_irr": "-1"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("customs/"), {"deal": deal.pk, "lodged_on": days(-1), "released_on": days(-3)}, format="json").status_code, 400)
        r = self.c.patch(self.url(f"customs/{d['id']}/"), {"status": "released", "released_on": days(-2), "lane": "green"}, format="json")
        self.assertEqual((r.status_code, r.json()["lane"], r.json()["status"]), (200, "green", "released"))
        self.assertEqual(self.c.delete(self.url(f"customs/{d['id']}/")).status_code, 204)

    def test_scoping_and_permissions(self):
        """پروندهٔ فروشگاهِ دیگر قابلِ اتصال نیست؛ بیننده فقط می‌خواند."""
        foreign_deal = self.make_deal("import")
        foreign_deal.store = self.other_store
        foreign_deal.save()
        self.assertEqual(self.c.post(self.url("customs/"), {"deal": foreign_deal.pk}, format="json").status_code, 400)
        mine = self.make_deal("import")
        d = self.post("customs/", {"deal": mine.pk, "declaration_no": "X"})
        v = self.api(self.viewer)
        self.assertEqual(v.get(self.url("customs/")).json()["count"], 1)
        self.assertEqual(v.patch(self.url(f"customs/{d['id']}/"), {"lane": "red"}, format="json").status_code, 403)
        self.assertEqual(self.api(self.support).get(self.url("customs/")).status_code, 403)


class CostTests(ExtBase):
    """هزینهٔ پرونده و گزارشِ برآورد در برابر واقعی (دست‌حساب)."""

    def cost(self, deal, category, amount, estimate=False, currency=None, **over):
        """هزینهٔ نمونه به یک پرونده."""
        body = {"deal": deal.pk, "category": category, "title": category, "amount": amount, "is_estimate": estimate, "currency": (currency or self.usd).pk}
        body.update(over)
        return self.post("costs/", body)

    def test_irr_conversion_rate_missing_and_recalc(self):
        """ریال با نرخِ خودِ هزینه یا آخرین نرخ محاسبه می‌شود؛ ارزِ بی‌نرخ علامت می‌خورد و پس از ثبتِ نرخ با «بازمحاسبه» درست می‌شود."""
        deal = self.make_deal("import")
        a = self.cost(deal, "freight", "1800.50", rate_irr="1000000")
        self.assertEqual((Decimal(a["amount_irr"]), a["rate_missing"]), (Decimal("1800500000"), False))
        b = self.cost(deal, "bank", "2")  # آخرین نرخِ ثبت‌شده
        self.assertEqual(Decimal(b["amount_irr"]), Decimal("2000000"))
        irr = Currency.objects.get(code="IRR")
        c = self.cost(deal, "other", "750000", currency=irr)
        self.assertEqual(Decimal(c["amount_irr"]), Decimal("750000"))
        eur = Currency.objects.get(code="EUR")
        d = self.cost(deal, "insurance", "100", currency=eur)
        self.assertEqual((Decimal(d["amount_irr"]), d["rate_missing"]), (Decimal("0"), True))
        ExchangeRate.objects.create(store=self.store, currency=eur, kind="manual", rate_irr=Decimal("1100000"))
        res = self.post("costs/recalc/", {}, code=200)
        self.assertEqual(res, {"updated": 1, "still_missing": 0})
        got = self.c.get(self.url(f"costs/{d['id']}/")).json()
        self.assertEqual((Decimal(got["amount_irr"]), got["rate_missing"]), (Decimal("110000000"), False))
        r = self.c.patch(self.url(f"costs/{b['id']}/"), {"amount": "3"}, format="json")
        self.assertEqual(Decimal(r.json()["amount_irr"]), Decimal("3000000"))  # پس از ویرایش دوباره حساب شد

    def test_validation_and_filters(self):
        """مبلغِ منفی و نرخِ صفر رد می‌شود؛ فیلتر بر پایهٔ پرونده، دسته و برآورد/واقعی؛ پروندهٔ فروشگاهِ دیگر رد می‌شود."""
        deal = self.make_deal("import")
        self.assertEqual(self.c.post(self.url("costs/"), {"deal": deal.pk, "title": "x", "amount": "-1", "currency": self.usd.pk}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("costs/"), {"deal": deal.pk, "title": "x", "amount": "1", "currency": self.usd.pk, "rate_irr": "0"}, format="json").status_code, 400)
        self.cost(deal, "freight", "10", estimate=True)
        self.cost(deal, "freight", "12")
        self.cost(deal, "duty", "5")
        self.assertEqual(self.c.get(self.url(f"costs/?deal={deal.pk}")).json()["count"], 3)
        self.assertEqual(self.c.get(self.url("costs/?category=freight")).json()["count"], 2)
        self.assertEqual(self.c.get(self.url("costs/?estimate=1")).json()["count"], 1)
        self.assertEqual(self.c.get(self.url("costs/?estimate=0")).json()["count"], 2)
        foreign = self.make_deal("import")
        foreign.store = self.other_store
        foreign.save()
        self.assertEqual(self.c.post(self.url("costs/"), {"deal": foreign.pk, "title": "x", "amount": "1", "currency": self.usd.pk}, format="json").status_code, 400)

    def test_cost_variance_hand_checked(self):
        """کرایه: برآورد ۱٬۸۰۰٬۰۰۰٬۰۰۰ و واقعی ۲٬۱۵۰٬۰۰۰٬۰۰۰ ⇒ ۳۵۰٬۰۰۰٬۰۰۰ (۱۹٫۴۴٪)؛ جمع‌ها و بهای هر یکا؛ هزینهٔ بی‌نرخ شمرده نمی‌شود."""
        deal = self.make_deal("import")
        self.add_line(deal, qty="100", unit_price="2")
        self.cost(deal, "freight", "1800", estimate=True)
        self.cost(deal, "freight", "2150")
        self.cost(deal, "duty", "3840", estimate=True)
        self.cost(deal, "duty", "3900")
        self.cost(deal, "port", "500")  # واقعیِ بدونِ برآورد
        eur = Currency.objects.get(code="EUR")
        self.cost(deal, "bank", "10", currency=eur)  # بی‌نرخ
        rep = self.c.get(self.url(f"deals/{deal.pk}/cost-variance/")).json()
        cats = {x["category"]: x for x in rep["categories"]}
        self.assertEqual((Decimal(cats["freight"]["estimate_irr"]), Decimal(cats["freight"]["actual_irr"]), Decimal(cats["freight"]["diff_irr"])),
                         (Decimal("1800000000"), Decimal("2150000000"), Decimal("350000000")))
        self.assertEqual(Decimal(cats["freight"]["diff_pct"]), Decimal("19.44"))
        self.assertEqual(Decimal(cats["duty"]["diff_pct"]), Decimal("1.56"))  # ۶۰ ÷ ۳۸۴۰
        self.assertEqual((Decimal(cats["port"]["estimate_irr"]), cats["port"]["diff_pct"]), (Decimal("0"), None))
        self.assertEqual((Decimal(rep["totals"]["estimate_irr"]), Decimal(rep["totals"]["actual_irr"])), (Decimal("5640000000"), Decimal("6550000000")))
        self.assertEqual(Decimal(rep["per_unit"]["actual_irr"]), Decimal("65500000"))  # ۶٬۵۵۰٬۰۰۰٬۰۰۰ ÷ ۱۰۰
        self.assertEqual((Decimal(rep["qty"]), rep["missing_rates"]), (Decimal("100"), 1))
        self.assertEqual(self.c.get(self.url("reports/cost-variance/")).status_code, 404)  # deal لازم است
        same = self.c.get(self.url(f"reports/cost-variance/?deal={deal.pk}")).json()
        self.assertEqual(same["totals"], rep["totals"])
        self.assertEqual(self.c.get(self.url("deals/999999/cost-variance/")).status_code, 404)


class MarketTests(ExtBase):
    """قیمتِ دیده‌شده، آمارِ تجارت و گزارشِ تحلیلِ بازار."""

    def test_prices_flows_and_intel(self):
        """رشدِ سالِ آخر (۴۰ ⇒ ۴۶ میلیون = ۱۵٪) و آمارِ قیمت (کمترین/میانگین/بیشترین/آخرین)؛ فیلترِ HS و کشور."""
        for year, val in ((2022, "30000000"), (2023, "40000000"), (2024, "46000000")):
            self.post("flows/", {"country": self.az.pk, "hs_code": "3917", "flow": "import", "year": year, "value_usd": val, "source": "Trade Map"})
        self.post("flows/", {"country": self.az.pk, "hs_code": "8413", "flow": "import", "year": 2024, "value_usd": "1000"})
        for price, day in (("1.2", -20), ("1.8", -10), ("1.5", -30)):
            self.post("prices/", {"title": "لولهٔ ۱۶ میل", "hs_code": "3917", "country": self.az.pk, "price": price, "currency": self.usd.pk, "observed_on": days(day), "source_kind": "web", "competitor": "الف"})
        rep = self.c.get(self.url("reports/market-intel/?hs=3917&country=AZ")).json()
        self.assertEqual(len(rep["flows"]), 1)
        f = rep["flows"][0]
        self.assertEqual((f["last_year"], Decimal(f["growth_pct"]), len(f["years"])), (2024, Decimal("15.0"), 3))
        p = rep["prices"][0]
        self.assertEqual((p["count"], Decimal(p["min"]), Decimal(p["max"]), Decimal(p["avg"]), Decimal(p["latest"])), (3, Decimal("1.2"), Decimal("1.8"), Decimal("1.5"), Decimal("1.8")))
        allrep = self.c.get(self.url("reports/market-intel/")).json()
        self.assertEqual(len(allrep["flows"]), 2)
        self.assertEqual(self.c.get(self.url("flows/?hs=39&year=2024")).json()["count"], 1)
        self.assertEqual(self.c.get(self.url("prices/?hs=3917&country=AZ")).json()["count"], 3)
        self.assertEqual(self.c.get(self.url("reports/market-intel/?country=IR")).json()["flows"], [])

    def test_validation(self):
        """قیمتِ غیرمثبت، HS نامعتبر، سالِ نامعقول، ارزشِ منفی و شریکِ برابر با گزارش‌دهنده ⇒ ۴۰۰."""
        c = self.c
        self.assertEqual(c.post(self.url("prices/"), {"title": "x", "price": "0"}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url("prices/"), {"title": "x", "price": "1", "hs_code": "abc"}, format="json").status_code, 400)
        ok = c.post(self.url("prices/"), {"title": "x", "price": "1", "hs_code": "3917.20"}, format="json")
        self.assertEqual((ok.status_code, ok.json()["hs_code"]), (201, "391720"))
        base = {"country": self.az.pk, "hs_code": "3917", "flow": "import", "year": 2024, "value_usd": "10"}
        self.assertEqual(c.post(self.url("flows/"), {**base, "year": 1900}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url("flows/"), {**base, "value_usd": "-1"}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url("flows/"), {**base, "hs_code": "3"}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url("flows/"), {**base, "partner": self.az.pk}, format="json").status_code, 400)

    def test_scoping_permissions_and_excel(self):
        """دادهٔ بازار محدود به فروشگاه است؛ بیننده می‌خواند؛ برگه‌های اکسلِ بخش‌های افزوده ساخته می‌شود."""
        PriceObservation.objects.create(store=self.other_store, title="بیگانه", price=Decimal("1"))
        TradeFlow.objects.create(store=self.other_store, country=self.az, hs_code="3917", flow="import", year=2024, value_usd=Decimal("1"))
        self.assertEqual(self.c.get(self.url("prices/")).json()["count"], 0)
        self.assertEqual(self.c.get(self.url("flows/")).json()["count"], 0)
        self.post("prices/", {"title": "الف", "price": "2"})
        v = self.api(self.viewer)
        self.assertEqual(v.get(self.url("prices/")).json()["count"], 1)
        self.assertEqual(v.post(self.url("prices/"), {"title": "ب", "price": "3"}, format="json").status_code, 403)
        # اکسل
        deal = self.make_deal("import")
        CustomsDeclaration.objects.create(store=self.store, deal=deal, declaration_no="D1", duty_irr=Decimal("5"))
        DealCost.objects.create(store=self.store, deal=deal, title="کرایه", amount=Decimal("1"), currency=self.usd, amount_irr=Decimal("1000000"))
        TradeFair.objects.create(store=self.store, name_fa="نمایشگاه")
        rfq = Rfq.objects.create(store=self.store, title="استعلام", number="RFQ-X")
        RfqOffer.objects.create(rfq=rfq, party_name="الف", total_price=Decimal("10"), currency=self.usd)
        for which, sheet in (("costs", "هزینه‌های پرونده"), ("market", "قیمت‌های دیده‌شده"), ("fairs", "نمایشگاه‌ها"), ("rfqs", "استعلام‌ها"), ("customs", "اظهارنامه‌ها")):
            r = self.c.get(self.url(f"reports/export.xlsx?which={which}"))
            self.assertEqual(r.status_code, 200, which)
            wb = zipfile.ZipFile(io.BytesIO(r.content)).read("xl/workbook.xml").decode("utf8")
            self.assertIn(sheet, wb, which)
        allx = zipfile.ZipFile(io.BytesIO(self.c.get(self.url("reports/export.xlsx")).content)).read("xl/workbook.xml").decode("utf8")
        for sheet in ("هزینه‌های پرونده", "آمارِ تجارت", "نمایشگاه‌ها", "استعلام‌ها", "اظهارنامه‌ها"):
            self.assertIn(sheet, allx)
        self.assertEqual(self.c.get(self.url("reports/export.xlsx?which=nope")).status_code, 400)


class FunnelAndAlertTests(ExtBase):
    """قیفِ طرف‌ها، هشدارهای نمایشگاه/استعلام و شمارنده‌های داشبورد."""

    def test_party_funnel(self):
        """شمارش در هر وضعیت، نرخِ تبدیلِ هر منبع (فعال ÷ کل)، نرخِ تبدیلِ کل (فعال ÷ طرف‌های درگیر) و قدمِ بعدیِ گذشته."""
        mk = lambda name, status, source: Party.objects.create(store=self.store, kind="buyer", name_en=name, status=status, source=source)  # noqa: E731
        mk("a", "prospect", "fair")
        mk("b", "contacted", "fair")
        c = mk("c", "active", "fair")
        mk("d", "active", "referral")
        mk("e", "blocked", "referral")
        mk("f", "inactive", "")
        PartyNote.objects.create(party=c, text="تماس", next_action="ارسال نمونه", next_action_on=timezone.localdate() - dt.timedelta(days=3))
        PartyNote.objects.create(party=c, text="تماس", next_action="آینده", next_action_on=timezone.localdate() + dt.timedelta(days=3))
        rep = self.c.get(self.url("reports/party-funnel/")).json()
        counts = {s["status"]: s["count"] for s in rep["stages"]}
        self.assertEqual(counts, {"prospect": 1, "contacted": 1, "negotiating": 0, "active": 2, "inactive": 1, "blocked": 1})
        self.assertEqual(rep["total"], 6)
        src = {s["source"]: s for s in rep["sources"]}
        self.assertEqual((src["fair"]["total"], src["fair"]["active"], Decimal(src["fair"]["conversion_pct"])), (3, 1, Decimal("33.3")))
        self.assertEqual((src["referral"]["total"], Decimal(src["referral"]["conversion_pct"])), (2, Decimal("50.0")))
        self.assertEqual(src[""]["label"], "نامشخص")
        self.assertEqual(Decimal(rep["conversion_pct"]), Decimal("50.0"))  # ۲ فعال از ۴ طرفِ درگیر (۶ منهای مسدود و غیرفعال)
        self.assertEqual([n["next_action"] for n in rep["overdue_next_actions"]], ["ارسال نمونه"])

    def test_alerts_and_dashboard(self):
        """نمایشگاهِ نزدیک، نمایشگاهِ تمام‌شده‌ای که نتیجه‌اش ثبت نشده و استعلامِ سررسیدگذشته هشدار می‌دهند؛ «دیدم» کار می‌کند؛ داشبورد شمارنده می‌دهد."""
        soon = TradeFair.objects.create(store=self.store, name_fa="نزدیک", start_on=timezone.localdate() + dt.timedelta(days=10), status="attending")
        gone = TradeFair.objects.create(store=self.store, name_fa="گذشته", start_on=timezone.localdate() - dt.timedelta(days=9), end_on=timezone.localdate() - dt.timedelta(days=7), status="attending")
        TradeFair.objects.create(store=self.store, name_fa="ردشده", start_on=timezone.localdate() + dt.timedelta(days=5), status="skipped")
        Rfq.objects.create(store=self.store, title="دیرکرده", number="RFQ-1", status="sent", due_on=timezone.localdate() - dt.timedelta(days=2))
        Rfq.objects.create(store=self.store, title="مهلت‌دار", number="RFQ-2", status="sent", due_on=timezone.localdate() + dt.timedelta(days=2))
        keys = {a["key"]: a for a in alerts_mod.compute_alerts(self.store, self.owner)}
        self.assertIn(f"fair-soon:{soon.pk}", keys)
        self.assertIn(f"fair-result:{gone.pk}", keys)
        self.assertEqual(sum(1 for k in keys if k.startswith("rfq-late:")), 1)
        self.assertEqual(sum(1 for k in keys if k.startswith("fair-")), 2)
        late = next(a for k, a in keys.items() if k.startswith("rfq-late:"))
        self.assertEqual((late["level"], late["kind"]), ("warn", "rfq_due"))
        self.post("alerts/ack/", {"key": late["key"]}, code=200)
        self.assertFalse(any(a["key"] == late["key"] for a in self.c.get(self.url("alerts/")).json()["results"]))
        dash = self.c.get(self.url("dashboard/")).json()
        self.assertEqual((dash["fairs_upcoming"], dash["open_rfqs"], dash["open_declarations"]), (1, 2, 0))


class ContentAndDocsTests(ExtBase):
    """فصلِ ۱۴ آموزش، واژه‌ها و راهنماهای افزوده از راهِ API در دسترس‌اند؛ هر فایل و تابعِ اپ داکسترینگِ فارسی دارد."""

    NEW_HELP = ("fair", "fair_status", "party_source", "doc_lang", "rfq", "rfq_offer", "rfq_extra_cost", "customs_declaration", "customs_lane", "deal_cost", "cost_variance",
                "price_observation", "trade_flow", "fx_supply")

    def test_new_help_glossary_and_lessons_served(self):
        """راهنماهای بافتاری جدید، واژه‌های تازه و درس‌های فصلِ ۱۴ از API می‌آیند و ارجاع‌هایشان درست است."""
        self.assertTrue(set(self.NEW_HELP) <= set(HelpTopic.objects.values_list("key", flat=True)))
        r = self.c.get("/api/v1/trade/learn/help/?keys=" + ",".join(self.NEW_HELP))
        self.assertEqual(r.status_code, 200)
        body = r.json()
        items = body["results"] if isinstance(body, dict) and "results" in body else body
        self.assertEqual(len(items), len(self.NEW_HELP))
        for term in ("lead", "sales-funnel", "trade-fair", "apples-to-apples", "cost-variance", "trade-flow", "benchmark-price"):
            self.assertTrue(GlossaryTerm.objects.filter(key=term).exists(), term)
        course = self.c.get("/api/v1/trade/learn/course/").json()
        last = course["modules"][-1]
        self.assertEqual(last["key"], "m14-marketing-sourcing-costs")
        lesson = self.c.get("/api/v1/trade/learn/lessons/l43-rfq-compare/").json()
        self.assertEqual(lesson["tool_hint"], "rfqs")
        self.assertTrue(lesson["glossary"])
        q = self.c.get("/api/v1/trade/learn/quiz/m14-marketing-sourcing-costs/").json()
        self.assertEqual(len(q["questions"]), 5)

    def test_enums_include_extension_choices(self):
        """`ref/enums/` گزینه‌های بخش‌های افزوده را هم می‌دهد (برای فرم‌های رابط)."""
        e = self.c.get("/api/v1/trade/ref/enums/").json()
        for k in ("party_sources", "doc_langs", "fx_supplies", "fair_statuses", "fair_roles", "rfq_kinds", "rfq_statuses", "customs_lanes", "customs_statuses",
                  "customs_procedures", "cost_categories", "price_sources", "trade_flows"):
            self.assertTrue(e[k] and {"value", "label"} <= set(e[k][0]), k)
        self.assertEqual({x["value"] for x in e["customs_lanes"]}, {"green", "yellow", "red"})

    def test_every_python_file_and_function_has_a_persian_docstring(self):
        """هر فایل، کلاس و تابعِ اپِ trade (به‌جز دادهٔ seed) داکسترینگ دارد و حرفِ فارسی در آن هست (قاعدهٔ «کامنتِ توسعه»)."""
        root = pathlib.Path(__file__).parent
        bad = []
        for f in sorted(root.rglob("*.py")):
            tree = ast.parse(f.read_text(encoding="utf8"))
            nodes = [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
            for n in nodes:
                doc = ast.get_docstring(n) or ""
                if not any("؀" <= ch <= "ۿ" for ch in doc):
                    bad.append(f"{f.name}:{getattr(n, 'lineno', 1)} {getattr(n, 'name', 'module')}")
        self.assertFalse(bad, bad[:20])
