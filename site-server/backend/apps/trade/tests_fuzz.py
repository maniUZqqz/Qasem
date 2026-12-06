"""آزمونِ «هیچ ورودیِ بدی ۵۰۰ نمی‌دهد» برای همهٔ مسیرهای بخشِ تجارت + آزمونِ رفعِ ایرادهای بازبینیِ دورِ ششم.

دو بخش:
* `InputsTests` و آزمون‌های هدفمند (ساختِ سند، تنظیماتِ هشدار، فیلترِ شناسه، تعرفه، جست‌وجوی HS، جهتِ متنِ PDF) — هر کدام یک ایرادِ بازبین را قفل می‌کنند.
* `FuzzEveryEndpointTests` — از روی `urls.py` همهٔ مسیرهای تجارت را برمی‌دارد و روی هر کدام ورودیِ بدشکل می‌فرستد: عددِ غیرعددی، «۱٬۲۰۰»، NaN،
  `1e400`، عددِ صحیحِ بسیار بزرگ، تاریخِ ۹۹۹۹-۱۲-۳۱، null، نوعِ اشتباه (فهرست به‌جای شیء)، رشتهٔ بلند و NUL، شناسهٔ بسیار بزرگ و صفر، متدِ اشتباه.
  شرط: هیچ پاسخی ۵۰۰ نباشد و هیچ استثنایی بیرون نزند. برای عمق، هر مسیرِ نوشتن یک بدنهٔ معتبر دارد و «یک فیلد در هر بار» با هر مقدارِ بد جایگزین می‌شود
  (تا منطقِ بعد از اعتبارسنجی هم دیده شود، نه فقط ردِ فیلد).
* `ComplianceTagsTests` و `SerializerFieldFuzzTests` — ایرادِ بازبینِ مستقل (`compliance_tags=5` ⇒ ۵۰۰) و فازِ «هر فیلدِ نوشتنیِ هر سریالایزر» که بدونِ فهرستِ دستی همهٔ فیلدها را می‌گیرد.
هیچ آزمونی به شبکه وصل نمی‌شود. اجرا: `python manage.py test apps.trade.tests_fuzz`؛ با `TRADE_FUZZ_FAST=1` مقدارهای بدِ کمتری می‌فرستد.
"""
from __future__ import annotations

import datetime as dt
import inspect
import json
import logging
import os
import re
from decimal import Decimal

from django.http import QueryDict
from django.test import SimpleTestCase
from django.urls import get_resolver, resolve
from django.utils import timezone

from rest_framework import serializers as drf_serializers

from . import alerts, docs_pdf, inputs, pdfkit, serializers, serializers_ext, services
from .models_core import CostEstimate, GeneratedDocument, TariffEntry, TradeSettings
from .models_learn import Module
from .models_ref import Country, HsHeading
from .services import TradeError
from .tests_base import TradeCase

FAST = os.environ.get("TRADE_FUZZ_FAST") == "1"


def days(n: int) -> str:
    """تاریخِ ISO «n روز از امروز»."""
    return (timezone.localdate() + dt.timedelta(days=n)).isoformat()


# ------------------------------------------------------------------ واحدِ inputs

class InputsTests(SimpleTestCase):
    """توابعِ خالصِ `inputs`: شناسه، سال، مبلغ، تاریخ، فهرستِ هزینه‌ها."""

    def test_money_accepts_persian_and_separators(self):
        """«۱٬۲۰۰»، «1,200»، «1 200»، «۱٫۵»، عدد و رشتهٔ ساده درست خوانده می‌شوند و به دو رقمِ اعشار گرد می‌شوند."""
        for raw, want in (("۱٬۲۰۰", "1200.00"), ("1,200", "1200.00"), ("1 200", "1200.00"), ("۱٫۵", "1.50"), (7, "7.00"), (Decimal("2.345"), "2.35"), ("0", "0.00"),
                          ("١٢٣", "123.00"), (1200.5, "1200.50")):
            self.assertEqual(str(inputs.parse_money(raw, "x")), want, raw)
        self.assertIsNone(inputs.parse_money(None, "x"))
        self.assertIsNone(inputs.parse_money("  ", "x"))

    def test_money_rejects_garbage_with_persian_message(self):
        """غیرعدد، NaN، بی‌نهایت، 1e400، منفی، بزرگ‌تر از ۱۰¹⁵، لیست و رشتهٔ بلند ⇒ TradeError فارسی (کدِ bad_number)."""
        for bad in ("abc", "NaN", "Infinity", "-Infinity", "1e400", "1e16", "-5", "99999999999999999999", [1], {"a": 1}, True, "1" * 41, float("inf"), float("nan"), 10 ** 400,
                    "۱۲ تومان", "1.2.3"):
            with self.assertRaises(TradeError, msg=repr(bad)) as cm:
                inputs.parse_money(bad, "کرایه")
            self.assertEqual(cm.exception.code, "bad_number")
            self.assertTrue(re.search(r"[؀-ۿ]", cm.exception.message), cm.exception.message)

    def test_id_year_date(self):
        """شناسه فقط عددِ مثبتِ معقول (فارسی هم)؛ سال ۱۹۰۰–۲۲۰۰؛ تاریخ ISO در بازهٔ ۱۹۰۰–۲۲۰۰."""
        self.assertEqual(inputs.parse_id("۱۲", "x"), 12)
        self.assertEqual(inputs.parse_id(5, "x"), 5)
        for bad in ("abc", "", None, "0", "-1", "99999999999999999999", "1.5", True, [1], "1e3", 2 ** 40):
            with self.assertRaises(TradeError, msg=repr(bad)):
                inputs.parse_id(bad, "x")
        self.assertEqual(inputs.parse_year("۲۰۲۴", "سال"), 2024)
        for bad in ("abc", "1800", "3000", "20245"):
            with self.assertRaises(TradeError):
                inputs.parse_year(bad, "سال")
        self.assertEqual(inputs.parse_date("2026-12-05", "t"), dt.date(2026, 12, 5))
        self.assertIsNone(inputs.parse_date("", "t"))
        for bad in ("9999-12-31", "0001-01-01", "2026-13-45", "abc", "26-1-1"):
            with self.assertRaises(TradeError):
                inputs.parse_date(bad, "t")

    def test_other_charges(self):
        """فهرستِ شیء درست است؛ رشتهٔ ساده، [null]، عدد، بیش از ۲۰ ردیف و ردیفِ بدونِ مبلغ رد می‌شوند؛ JSONِ رشته‌ای (multipart) هم قبول است."""
        ok = inputs.parse_other_charges([{"label_en": "Docs", "label_fa": "اسناد", "amount": "۱٬۲۰۰"}])
        self.assertEqual(ok, [{"label_en": "Docs", "label_fa": "اسناد", "amount": Decimal("1200.00")}])
        self.assertEqual(inputs.parse_other_charges('[{"amount": "5"}]')[0]["amount"], Decimal("5.00"))
        self.assertEqual(inputs.parse_other_charges(None), [])
        self.assertEqual(inputs.parse_other_charges([]), [])
        for bad in ("abc", [None], [1], 5, [{"label_en": "x"}], [{"amount": "abc"}], [{"amount": "-1"}], [{"amount": "1"}] * 21, {"amount": 1}, '{"a": 1}'):
            with self.assertRaises(TradeError, msg=repr(bad)):
                inputs.parse_other_charges(bad)

    def test_clean_doc_extras_is_idempotent(self):
        """خروجیِ `clean_doc_extras` دوباره به‌عنوانِ ورودی همان را می‌دهد (چون `make_snapshot` هم صدایش می‌زند)."""
        once = inputs.clean_doc_extras({"freight": "۱٬۲۰۰", "discount": "10", "notes": "ok", "valid_until": "2026-12-31", "other_charges": [{"amount": "3", "label_fa": "ب"}]})
        self.assertEqual(inputs.clean_doc_extras(once), once)
        self.assertEqual(once["freight"], Decimal("1200.00"))
        with self.assertRaises(TradeError):
            inputs.clean_doc_extras({"notes": ["x"]})


# ------------------------------------------------------------------ ساختِ سند (ایرادِ اصلیِ بازبین)

class GenerateDocInputTests(TradeCase):
    """POST deals/<id>/generate/: ورودیِ عددیِ بد ⇒ ۴۰۰ فارسی، نه ۵۰۰؛ ورودیِ درست (ارقامِ فارسی/جداکننده) ⇒ ۲۰۱ و PDFِ قابلِ دانلود."""

    def setUp(self):
        """پروندهٔ صادراتی با یک سطر (۱۰۰ × ۲٫۵ = ۲۵۰ دلار)."""
        super().setUp()
        self.c = self.api(self.owner)
        self.c.raise_request_exception = False
        self.deal = self.make_deal("export")
        self.add_line(self.deal)
        self.gen = self.url(f"deals/{self.deal.pk}/generate/")

    def post(self, body, fmt="json"):
        """POST به generate/ و برگرداندنِ پاسخ."""
        return self.c.post(self.gen, body, format=fmt)

    def test_bad_numbers_are_400_with_persian_message(self):
        """ورودی‌های ذکرشدهٔ بازبین (و همتاهایشان) هرگز ۵۰۰ نیستند و چیزی ذخیره نمی‌شود."""
        bad_values = ("abc", "1e400", "NaN", "Infinity", "-5", "99999999999999999999", "1e16", [1], {"a": 1}, True, 10 ** 30, "۱۲ تومان")
        for field in ("freight", "insurance", "discount"):
            for v in bad_values:
                r = self.post({"kind": "proforma", "lang": "en", field: v})
                self.assertEqual(r.status_code, 400, (field, v, r.content[:200]))
                self.assertTrue(re.search(r"[؀-ۿ]", r.json()["detail"]), r.json())
        for charges in ("abc", [None], [1], 5, [{"label_en": "x"}], [{"amount": "abc"}], [{"amount": "1e400"}], {"amount": 1}):
            r = self.post({"kind": "proforma", "lang": "en", "other_charges": charges})
            self.assertEqual(r.status_code, 400, (charges, r.content[:200]))
        self.assertEqual(GeneratedDocument.objects.count(), 0)

    def test_negative_total_is_rejected(self):
        """تخفیفِ بیشتر از جمعِ کالا ⇒ ۴۰۰ (پیش‌تر جمعِ منفی ذخیره می‌شد)."""
        r = self.post({"kind": "commercial_invoice", "lang": "en", "discount": "999999"})
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "bad_discount"))
        self.assertEqual(GeneratedDocument.objects.count(), 0)

    def test_persian_digits_and_separators_work(self):
        """«۱٬۲۰۰» و «1,0» پذیرفته می‌شوند: ۲۵۰ (کالا) + ۱۲۰۰ (کرایه) + ۵ (بیمه) + ۵ (هزینهٔ دیگر) − ۱۰ (تخفیف) = ۱۴۵۰؛ PDF هم ساخته می‌شود."""
        r = self.post({"kind": "commercial_invoice", "lang": "bi", "freight": "۱٬۲۰۰", "insurance": "5", "discount": "1,0", "other_charges": [{"label_en": "Docs", "label_fa": "اسناد", "amount": "۵"}]})
        # «1,0» = ۱۰ (جداکنندهٔ هزارگان برداشته می‌شود)
        self.assertEqual(r.status_code, 201, r.content[:300])
        g = GeneratedDocument.objects.get(pk=r.json()["id"])
        self.assertEqual(Decimal(str(g.snapshot["total"])), Decimal("1450"))
        pdf = self.c.get(self.url(f"deals/{self.deal.pk}/generated/{g.pk}/pdf/"))
        self.assertEqual((pdf.status_code, pdf["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_form_encoded_charges_json_string(self):
        """در فرمِ multipart فهرست به‌صورتِ JSONِ رشته‌ای می‌آید و پذیرفته می‌شود."""
        r = self.post({"kind": "proforma", "lang": "en", "other_charges": '[{"label_en": "Fee", "amount": "7"}]'}, fmt="multipart")
        self.assertEqual(r.status_code, 201, r.content[:300])

    def test_body_must_be_object(self):
        """بدنهٔ فهرست/رشته/عدد ⇒ ۴۰۰ (نه ۵۰۰ از `.get` روی فهرست)."""
        for body in ([], [1], "x", 5):
            r = self.post(body)
            self.assertEqual(r.status_code, 400, (body, r.content[:200]))

    def test_broken_stored_snapshot_is_409_and_deletable(self):
        """سندِ قدیمیِ دارای عکسِ لحظه‌ایِ خراب: دانلودش ۴۰۹ (نه ۵۰۰) است و با DELETE پاک می‌شود."""
        ok = self.post({"kind": "proforma", "lang": "en"})
        g = GeneratedDocument.objects.get(pk=ok.json()["id"])
        g.snapshot = {**g.snapshot, "total": "1" + "0" * 400, "goods_total": "1" + "0" * 400}
        g.save()
        pdf = self.c.get(self.url(f"deals/{self.deal.pk}/generated/{g.pk}/pdf/"))
        self.assertIn(pdf.status_code, (200, 409))  # قابل‌چاپ بودنِ عددِ بزرگ یا ۴۰۹ با پیام؛ هرگز ۵۰۰
        d = self.c.delete(self.url(f"deals/{self.deal.pk}/generated/{g.pk}/"))
        self.assertEqual(d.status_code, 204)
        self.assertFalse(GeneratedDocument.objects.filter(pk=g.pk).exists())
        self.assertEqual(self.api(self.viewer).delete(self.url(f"deals/{self.deal.pk}/generated/999999/")).status_code, 403)

    def test_make_snapshot_validates_directly(self):
        """خودِ `make_snapshot` هم (بدونِ ویو) ورودیِ بد را رد می‌کند؛ مبلغِ رشته‌ایِ فارسی را می‌خواند."""
        with self.assertRaises(TradeError):
            docs_pdf.make_snapshot(self.deal, "proforma", "en", {"freight": "abc"})
        snap = docs_pdf.make_snapshot(self.deal, "proforma", "en", {"freight": "۱٬۲۰۰"})
        self.assertEqual(Decimal(str(snap["total"])), Decimal("1450"))


class BidiTests(SimpleTestCase):
    """جهتِ نمایشِ خطِ مخلوطِ فارسی/انگلیسی در سندِ دوزبانه."""

    LINE = "Documentary letter of credit at sight (L/C) — اعتبار اسنادی دیداری (L/C at sight)"

    def test_ltr_document_keeps_english_part_and_parentheses(self):
        """در سندِ en/bi (چپ‌به‌راست) خط با بخشِ انگلیسی شروع می‌شود و پرانتزها جابه‌جا نمی‌شوند؛ پیش‌تر «(L/C at sight) اعتبار … — (Documentary … (L/C» درمی‌آمد."""
        vis = pdfkit.shape(self.LINE, rtl=False)
        self.assertTrue(vis.startswith("Documentary letter of credit at sight (L/C)"), vis)
        self.assertTrue(vis.endswith("(L/C at sight)"), vis)

    def test_rtl_document_is_unchanged(self):
        """سندِ فارسی همچنان راست‌به‌چپ است؛ متنِ لاتین دست‌نخورده می‌ماند."""
        self.assertEqual(pdfkit.shape("Hello", rtl=False), "Hello")
        self.assertEqual(pdfkit.shape("سلام", True), pdfkit.shape("سلام"))
        self.assertNotEqual(pdfkit.shape("سلام", False), "سلام")


class BidiPdfTests(TradeCase):
    """چاپِ واقعیِ سندِ دوزبانه با روشِ پرداختِ اعتبار اسنادی: خطِ «شرایطِ پرداخت» در لاگِ منطقیِ PDF همان متنِ درست است و ساخته می‌شود."""

    def test_bi_lc_sight_pdf_builds(self):
        """PDFِ bi برای روشِ lc_sight بدونِ خطا ساخته می‌شود و متنِ دوزبانه در آن هست."""
        deal = self.make_deal("export", payment_method="lc_sight")
        self.add_line(deal)
        snap = docs_pdf.make_snapshot(deal, "proforma", "bi")
        pdf, text = docs_pdf.render_pdf(snap)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn(docs_pdf._payment_text(snap, "bi"), text)
        self.assertIn("Documentary letter of credit at sight (L/C) — اعتبار اسنادی دیداری (L/C at sight)", text)


# ------------------------------------------------------------------ تنظیمات و هشدار

class AlertSettingsTests(TradeCase):
    """`alert_days_ahead`: محدود به ۰ تا ۳۶۵۰؛ مقدارِ سرریزکنندهٔ ذخیره‌شده هم داشبورد و هشدار را خراب نمی‌کند."""

    def setUp(self):
        """کلاینتِ مالک؛ ۵۰۰ ⇒ پاسخ (نه استثنا)."""
        super().setUp()
        self.c = self.api(self.owner)
        self.c.raise_request_exception = False

    def test_patch_bounds(self):
        """۰ و ۳۶۵۰ درست؛ ۳۶۵۱، منفی، ۱٬۰۰۰٬۰۰۰٬۰۰۰ و غیرعدد ⇒ ۴۰۰."""
        for ok in (0, 7, 3650, "۱۰"):
            self.assertEqual(self.c.patch(self.url("settings/"), {"alert_days_ahead": ok}, format="json").status_code, 200, ok)
        for bad in (3651, -1, 1_000_000_000, 2 ** 40, "abc", 1.5, None, [1]):
            r = self.c.patch(self.url("settings/"), {"alert_days_ahead": bad}, format="json")
            self.assertEqual(r.status_code, 400, (bad, r.content[:200]))
        self.assertEqual(TradeSettings.objects.get(store=self.store).alert_days_ahead, 10)

    def test_stored_overflow_does_not_break_alerts_or_dashboard(self):
        """حتی اگر در دیتابیس ۱٬۰۰۰٬۰۰۰٬۰۰۰ مانده باشد، alerts/ و dashboard/ ۲۰۰ می‌دهند و مقدار بریده می‌شود."""
        deal = self.make_deal("export")
        st = deal.stages.first()
        st.status, st.due_on = "active", timezone.localdate() + dt.timedelta(days=3)
        st.save()
        s, _ = TradeSettings.objects.get_or_create(store=self.store)
        for bad in (10 ** 9, 2 ** 40, 40000):
            TradeSettings.objects.filter(pk=s.pk).update(alert_days_ahead=bad)
            for path in ("alerts/", "dashboard/"):
                r = self.c.get(self.url(path))
                self.assertEqual(r.status_code, 200, (bad, path, r.content[:200]))
        self.assertEqual(alerts.ahead_days(TradeSettings(alert_days_ahead=10 ** 9)), alerts.MAX_AHEAD_DAYS)
        self.assertEqual(alerts.ahead_days(TradeSettings(alert_days_ahead=0)), 0)
        self.assertEqual(alerts.ahead_days(TradeSettings(alert_days_ahead=None)), 7)

    def test_ack_bad_input_is_400(self):
        """alerts/ack/: تاریخِ نامعتبر، کلیدِ غیررشته‌ای و بدنهٔ فهرست ⇒ ۴۰۰ (نه ۵۰۰)."""
        for body in ({"key": "x", "until": "zz"}, {"key": "x", "until": "9999-12-31"}, {"key": ["x"]}, {"until": "2026-01-01"}, [1], "x"):
            r = self.c.post(self.url("alerts/ack/"), body, format="json")
            self.assertEqual(r.status_code, 400, (body, r.content[:200]))
        self.assertEqual(self.c.post(self.url("alerts/ack/"), {"key": "card-missing", "until": days(5)}, format="json").status_code, 200)
        self.assertEqual(self.api(self.viewer).post(self.url("alerts/ack/"), {"key": "card-missing"}, format="json").status_code, 200)  # «دیدم» برای بیننده هم مجاز است


class ListFilterTests(TradeCase):
    """فیلترِ شناسه/سالِ نامعتبر در فهرست‌ها ⇒ ۴۰۰ با پیامِ فارسی (نه ۵۰۰)."""

    def setUp(self):
        """کلاینتِ مالک؛ ۵۰۰ ⇒ پاسخ."""
        super().setUp()
        self.c = self.api(self.owner)
        self.c.raise_request_exception = False

    def test_id_filters(self):
        """party/deal/year/… با غیرعددی و بسیار بزرگ ۴۰۰؛ مقدارِ درست (حتی فارسی) ۲۰۰."""
        cases = ["deals/?party=", "payments/?deal=", "shipments/?deal=", "rfqs/?deal=", "customs/?deal=", "costs/?deal=", "commitments/?deal=", "flows/?year=",
                 "reports/party/?id=", "reports/cost-variance/?deal="]
        for base in cases:
            for bad in ("abc", "99999999999999999999", "-1", "1e3", "0"):
                r = self.c.get(self.url(base + bad))
                self.assertEqual(r.status_code, 400, (base, bad, r.content[:200]))
                self.assertTrue(re.search(r"[؀-ۿ]", r.json()["detail"]), r.json())
        for ok in ("deals/?party=1", "deals/?party=۱", "payments/?deal=1", "flows/?year=2024", "flows/?year=۲۰۲۴", "commitments/?deal=1", "commitments/?deal=۱"):
            self.assertEqual(self.c.get(self.url(ok)).status_code, 200, ok)

    def test_report_party_large_id_not_clamped(self):
        """شناسهٔ طرفِ بزرگ‌تر از ۱۰۰۰ دیگر به ۱۰۰۰ بریده نمی‌شود (باگِ قدیمیِ `_int`)؛ طرفِ ناموجود ۴۰۴ است."""
        from .models_core import Party

        p = Party.objects.create(store=self.store, name_en="Big id", kind="buyer", id=5000)
        r = self.c.get(self.url("reports/party/?id=5000"))
        self.assertEqual(r.status_code, 200, r.content[:200])
        self.assertEqual(self.c.get(self.url("reports/party/?id=5001")).status_code, 404)
        self.assertEqual(p.pk, 5000)

    def test_report_without_id_is_404_not_400(self):
        """گزارشِ سابقهٔ طرف و واریانسِ هزینه بدونِ `?id=`/`?deal=` همان ۴۰۴ِ همیشگی است («deal لازم است»)؛ فقط مقدارِ غیرعددی/صفر/بزرگ ۴۰۰ می‌شود."""
        for path in ("reports/party/", "reports/party/?id=", "reports/cost-variance/", "reports/cost-variance/?deal="):
            self.assertEqual(self.c.get(self.url(path)).status_code, 404, path)

    def test_costs_recalc_bad_deal(self):
        """costs/recalc/ با deal نامعتبر ⇒ ۴۰۰."""
        for bad in ("abc", "99999999999999999999", [1]):
            self.assertEqual(self.c.post(self.url("costs/recalc/"), {"deal": bad}, format="json").status_code, 400, bad)
        self.assertEqual(self.c.post(self.url("costs/recalc/"), {}, format="json").status_code, 200)

    def test_mark_paid_bad_input(self):
        """mark-paid با تاریخ/نرخِ بد ⇒ ۴۰۰."""
        deal = self.make_deal("export")
        p = self.c.post(self.url("payments/"), {"deal": deal.pk, "amount": "10", "currency": self.usd.pk}, format="json").json()
        for body in ({"paid_on": "9999-12-31"}, {"paid_on": "abc"}, {"rate_irr": "1e400"}, {"rate_irr": "abc"}, {"rate_irr": "-5"}):
            r = self.c.post(self.url(f"payments/{p['id']}/mark-paid/"), body, format="json")
            self.assertEqual(r.status_code, 400, (body, r.content[:200]))
        self.assertEqual(self.c.post(self.url(f"payments/{p['id']}/mark-paid/"), {"paid_on": days(0), "rate_irr": "۶۰۰٬۰۰۰"}, format="json").status_code, 200)


# ------------------------------------------------------------------ تعرفه و جست‌وجوی HS

class TariffLookupTests(TradeCase):
    """lookup با رقمِ فارسی و کشورِ IR ≡ خالی."""

    def setUp(self):
        """یک تعرفهٔ ۳۹۰۱ (کشورِ خالی)."""
        super().setUp()
        self.c = self.api(self.owner)
        self.ir = Country.objects.get(iso2="IR")
        self.c.post(self.url("tariffs/"), {"hs_prefix": "3901", "customs_duty_pct": "5"}, format="json")

    def found(self, query: str) -> bool:
        """آیا lookup با این query تعرفه‌ای پیدا کرد؟"""
        r = self.c.get(self.url("tariffs/lookup/" + query))
        self.assertEqual(r.status_code, 200, r.content[:200])
        return r.json()["found"]

    def test_persian_digits(self):
        """«۳۹۰۱۲۰» و «۳۹۰۱٫۲۰» و «3901.20» همگی همان تعرفه را پیدا می‌کنند."""
        for q in ("?hs=۳۹۰۱۲۰", "?hs=۳۹۰۱٫۲۰", "?hs=3901.20", "?hs=٣٩٠١٢٠"):
            self.assertTrue(self.found(q), q)
        self.assertFalse(self.found("?hs=8413"))
        self.assertFalse(self.found("?hs="))
        self.assertFalse(self.found("?hs=abc"))

    def test_country_ir_equals_empty(self):
        """ردیفِ ثبت‌شده با کشورِ IR پیدا می‌شود؛ ثبتِ دوباره با IR همان ردیفِ بدونِ کشور است (۴۰۰ یکتایی)؛ `?country=IR` هم می‌خواند؛ کشورِ دیگر نه."""
        self.assertTrue(self.found("?hs=3901&country=IR"))
        self.assertTrue(self.found("?hs=3901&country=ir"))
        self.assertFalse(self.found("?hs=3901&country=AZ"))
        r = self.c.post(self.url("tariffs/"), {"hs_prefix": "3901", "customs_duty_pct": "6", "country": self.ir.pk}, format="json")
        self.assertEqual(r.status_code, 400, r.content[:200])  # IR ≡ خالی ⇒ تکراری
        r = self.c.post(self.url("tariffs/"), {"hs_prefix": "۳۹۰۲", "customs_duty_pct": "6", "country": "IR"}, format="json")
        self.assertEqual(r.status_code, 201, r.content[:200])
        self.assertIsNone(r.json()["country"])
        self.assertEqual(r.json()["hs_prefix"], "3902")
        self.assertTrue(self.found("?hs=3902"))

    def test_legacy_ir_row_is_found(self):
        """ردیفی که پیش از این اصلاح با کشورِ IR ذخیره شده هم پیدا می‌شود و ردیفِ بدونِ کشور بر آن مقدم است."""
        TariffEntry.objects.create(store=self.store, hs_prefix="8413", country=self.ir, customs_duty_pct=Decimal("9"))
        self.assertTrue(self.found("?hs=8413.70"))
        TariffEntry.objects.create(store=self.store, hs_prefix="841370", country=None, customs_duty_pct=Decimal("3"))
        t = services.lookup_tariff(self.store, "8413.70")
        self.assertEqual((t.hs_prefix, t.country_id), ("841370", None))

    def test_persian_prefix_is_normalised_on_write(self):
        """پیشوندِ فارسی در نوشتن به لاتین ذخیره می‌شود."""
        r = self.c.post(self.url("tariffs/"), {"hs_prefix": "۸۴۱۳", "customs_duty_pct": "1"}, format="json")
        self.assertEqual((r.status_code, r.json()["hs_prefix"]), (201, "8413"))


class HsSearchRelevanceTests(TradeCase):
    """ترتیبِ نتیجه‌های جست‌وجوی HS بر پایهٔ ربط."""

    def codes(self, q: str) -> list[str]:
        """کدهای سرفصل‌های نتیجه به ترتیب."""
        r = self.api(self.owner).get("/api/v1/trade/hs/search/", {"q": q})
        self.assertEqual(r.status_code, 200)
        return [x["code"] for x in r.json()["results"] if x["level"] == "heading"]

    def test_pump_prefers_pumps_over_engines(self):
        """«پمپ»: ۸۴۱۳ (پمپِ مایعات؛ کلیدواژهٔ «پمپ») پیش از ۸۴۰۷ (موتور) و ۸۵۰۱ می‌آید؛ همه هنوز هستند (بازیابی کم نشده)."""
        if not HsHeading.objects.filter(code="8413").exists():
            self.skipTest("جدولِ HS در این دیتابیس بارگذاری نشده")
        codes = self.codes("پمپ")
        self.assertEqual(codes[0], "8413", codes[:6])
        for other in ("8407", "8414", "8501"):
            if other in codes:
                self.assertLess(codes.index("8413"), codes.index(other), other)

    def test_pipe_prefers_pipe_headings(self):
        """«لوله»: ۳۹۱۷ (لوله و اتصالات پلاستیکی؛ کلیدواژه‌های بسیار) بالاتر از سرفصل‌هایی که لوله فقط در توضیحشان آمده است."""
        if not HsHeading.objects.filter(code="3917").exists():
            self.skipTest("جدولِ HS در این دیتابیس بارگذاری نشده")
        codes = self.codes("لوله")
        self.assertEqual(codes[0], "3917", codes[:6])

    def test_score_tiers_are_pure_and_ordered(self):
        """امتیاز: برابریِ دقیق < شروع < همهٔ کلمه‌ها در نام < کلیدواژه < زیررشته < فقط انگلیسی؛ نامنطبق ⇒ None."""
        toks, joined = ["پمپ"], "پمپ"
        s = lambda name, kw, en="": services._hs_score(name, kw, en, toks, joined)  # noqa: E731
        exact = s("پمپ", "")
        exact_kw = s("دستگاه‌های مایعات", "پمپ، پمپ آب")
        starts = s("پمپِ هوا", "")
        in_name = s("یخچال و پمپِ حرارتی", "")
        in_kw = s("موتورِ احتراق", "موتور پمپ")
        english = services._hs_score("دستگاه", "", "Pumps for liquids", ["pumps"], "pumps")
        self.assertIsNone(s("دستگاه", "", "Machine"))
        tiers = [x[0] for x in (exact, exact_kw, starts, in_name, in_kw, english)]
        self.assertEqual(tiers, [0, 0, 1, 2, 3, 5])


# ------------------------------------------------------------------ فازِ همهٔ مسیرها

#: مقدارهای بدِ فیلدِ بدنه (هر کدام در یک فیلد، بقیهٔ فیلدها معتبر)
POISONS = [None, "", "abc", "۱٬۲۰۰", "-1", "0", "1e400", "NaN", 10 ** 9, 2 ** 31, 2 ** 63, 10 ** 30, 1.5, "99999999999999999999",
           "9999-12-31", "0001-01-01", "2026-13-45", True, [], [None], {"a": 1}, "\x00", "x" * 3000]
if FAST:
    POISONS = [None, "abc", "1e400", 10 ** 9, 10 ** 30, "9999-12-31", [None], {}, "\x00", "۱٬۲۰۰"]
#: مقدارهای بدِ پارامترِ query
QUERY_POISONS = ["abc", "99999999999999999999", "-1", "0", "۱۲", "", " ", "1e400", "NaN", "\x00", "a" * 600, "' OR 1=1 --", "%", "[]", "9999-12-31"]
#: شکل‌های بدِ کلِ بدنه
BODY_SHAPES = [[], [None], "x", 5, None, [{"a": 1}], "[]", {"": ""}]
#: نام‌های عمومیِ query که هر فهرست می‌خواند (صفحه‌بندی، جست‌وجو و پرچم‌ها)
GENERIC_QUERY = ("q", "limit", "offset", "latest", "open", "late", "estimate", "upcoming", "all", "level", "ack", "which", "days", "id", "deal", "hs", "year")
#: نامِ پارامترهای query که مسیرهای تجارت می‌خوانند
QUERY_NAMES = ("q", "limit", "offset", "status", "deal", "party", "year", "id", "hs", "country", "partner", "flow", "kind", "direction", "stage", "latest", "open", "late", "estimate",
               "upcoming", "level", "section", "chapter", "keys", "days", "which", "category", "procedure", "lane", "role", "source_kind", "currency", "all", "inline", "screening",
               "mode", "decision", "competitor", "ack")


def _fixture_name(url_name: str) -> str:
    """نامِ مسیر ⇒ خانوادهٔ شیء (برای انتخابِ شناسهٔ واقعیِ `pk`)."""
    for prefix, fam in (("trade-party", "party"), ("trade-product", "product"), ("trade-deal", "deal"), ("trade-shipment", "shipment"), ("trade-milestone", "shipment"),
                        ("trade-container", "shipment"), ("trade-payment", "payment"), ("trade-commitment", "commitment"), ("trade-rate", "rate"), ("trade-tariff", "tariff"),
                        ("trade-estimate", "estimate"), ("trade-market", "market"), ("trade-fair", "fair"), ("trade-rfq", "rfq"), ("trade-customs", "customs"),
                        ("trade-cost", "cost"), ("trade-price", "price"), ("trade-flow", "flow")):
        if url_name.startswith(prefix):
            return fam
    return "deal"


class FuzzEveryEndpointTests(TradeCase):
    """همهٔ مسیرهای `urls.py` را با ورودیِ بد می‌زند؛ هیچ پاسخِ ۵۰۰ یا استثنایی نباید باشد."""

    def setUp(self):
        """مالک + فروشگاهِ پر از شیءِ واقعی (پرونده، طرف، کالا، محموله، پرداخت، تعهد، نرخ، تعرفه، برآورد، بازار، نمایشگاه، استعلام، گمرک، هزینه، قیمت، آمار، اعتبار اسنادی، سند …)."""
        super().setUp()
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.c = self.api(self.owner)
        self.c.raise_request_exception = False
        self.ok_count = 0
        self.ids: dict[str, int] = {}
        self.sub: dict[str, int] = {}
        self.build_fixtures()

    # --- ساختِ شیءهای واقعی
    def mk(self, name: str, path: str, body: dict) -> int | None:
        """یک POST معتبر؛ شناسه را در `self.ids[name]` نگه می‌دارد (اگر ساخته نشد None)."""
        r = self.c.post(self.url(path), body, format="json")
        if r.status_code in (200, 201) and isinstance(r.json(), dict) and r.json().get("id"):
            self.ids[name] = r.json()["id"]
            return self.ids[name]
        return None

    def build_fixtures(self):
        """شیءهای واقعی برای رسیدنِ فازر به منطقِ پس از اعتبارسنجی."""
        usd, az = self.usd.pk, self.az.pk
        self.deal = self.make_deal("export")
        self.add_line(self.deal)
        self.imp = self.make_deal("import")
        self.add_line(self.imp)
        self.ids.update(deal=self.deal.pk)
        self.sub["line"] = self.deal.lines.first().pk
        self.mk("party", "parties/", {"kind": "buyer", "name_en": "Fuzz Co", "name_fa": "فاز", "country": az})
        self.mk("product", "products/", {"name_en": "p", "name_fa": "کالا", "hs_code": "3917", "list_price": "5"})
        self.mk("shipment", "shipments/", {"deal": self.deal.pk})
        self.mk("payment", "payments/", {"deal": self.deal.pk, "direction": "in", "kind": "advance", "amount": "100", "currency": usd, "due_on": days(5)})
        self.mk("commitment", "commitments/", {"deal": self.deal.pk, "amount": "10", "currency": usd})
        self.mk("rate", "rates/", {"currency": usd, "kind": "free", "rate_irr": "600000"})
        self.mk("tariff", "tariffs/", {"hs_prefix": "3917", "customs_duty_pct": "5"})
        self.ids["estimate"] = CostEstimate.objects.create(store=self.store, kind="landed", title="e", inputs={}, result={}).pk
        self.mk("market", "market/", {"title": "m", "country": az, "scores": {"demand": 5, "competition": 5}})
        self.mk("fair", "fairs/", {"name_fa": "نمایشگاه", "start_on": days(30), "end_on": days(32), "status": "registered"})
        self.mk("rfq", "rfqs/", {"title": "r", "kind": "goods", "qty": "20", "unit": "tn", "status": "sent"})
        if self.ids.get("rfq"):
            off = self.c.post(self.url(f"rfqs/{self.ids['rfq']}/offers/"), {"party_name": "S", "total_price": "100", "currency": usd}, format="json")
            self.sub["offer"] = off.json().get("id", 1) if off.status_code == 201 else 1
        self.mk("customs", "customs/", {"deal": self.deal.pk, "declaration_no": "1"})
        self.mk("cost", "costs/", {"deal": self.deal.pk, "category": "freight", "amount": "10", "currency": usd, "title": "t"})
        self.mk("price", "prices/", {"title": "x", "price": "1", "currency": usd, "hs_code": "3917", "observed_on": days(-1)})
        self.mk("flow", "flows/", {"hs_code": "3901", "country": az, "flow": "import", "year": 2024, "value_usd": "10"})
        d = self.deal.pk
        for name, path, body in (("task", f"deals/{d}/tasks/", {"title": "t"}), ("document", f"deals/{d}/documents/", {"kind": "bill_of_lading", "number": "BL-1"}),
                                 ("compliance", f"deals/{d}/compliance/", {"title": "c", "kind": "other"}), ("generated", f"deals/{d}/generate/", {"kind": "proforma", "lang": "bi"}),
                                 ("note", f"parties/{self.ids.get('party', 1)}/notes/", {"kind": "call", "text": "x"}),
                                 ("container", f"shipments/{self.ids.get('shipment', 1)}/containers/", {"container_no": "ABCD1234567"})):
            r = self.c.post(self.url(path), body, format="json")
            if r.status_code in (200, 201) and isinstance(r.json(), dict):
                self.sub[name] = r.json().get("id", 1)
        lc = self.c.post(self.url(f"deals/{self.imp.pk}/lc/"), {"lc_number": "L1", "amount": "1000", "expiry_date": days(40)}, format="json")
        if lc.status_code == 201:
            ld = self.c.post(self.url(f"deals/{self.imp.pk}/lc/documents/"), {"kind": "other", "originals": 1}, format="json")
            self.sub["lcdoc"] = ld.json().get("id", 1) if ld.status_code == 201 else 1
        sh = self.ids.get("shipment")
        if sh:
            from .models_core import Shipment

            m = Shipment.objects.get(pk=sh).milestones.first()
            self.sub["milestone"] = m.pk if m else 1

    # --- مسیرها
    def patterns(self):
        """فهرستِ (نام، الگوی خام، پارامترها) برای همهٔ مسیرهای تجارت از روی resolver."""
        out = []

        def walk(resolver, prefix=""):
            """پیمایشِ بازگشتیِ الگوهای include‌شده."""
            for p in resolver.url_patterns:
                if hasattr(p, "url_patterns"):
                    walk(p, prefix + str(p.pattern))
                else:
                    raw = prefix + str(p.pattern)
                    if "trade/" in raw and getattr(p, "name", "") and p.name.startswith("trade-"):
                        out.append((p.name, raw))

        walk(get_resolver())
        return out

    def real_kwargs(self, name: str, params: list[str]) -> dict:
        """مقدارِ واقعی برای پارامترهای مسیر: `pk` ⇐ شیءِ خانواده؛ `lid/mid/cid/tid/did/nid/oid/gid` ⇐ زیرشیء؛ `store_id` ⇐ فروشگاه؛ slug ها ⇐ مقدارِ معتبر."""
        fam = _fixture_name(name)
        kw: dict = {}
        for p in params:
            if p == "store_id":
                kw[p] = self.store.id
            elif p == "pk":
                kw[p] = self.ids.get(fam, 1) if fam != "deal" or not name.startswith("trade-deal-lc") else self.imp.pk
            elif p == "lid":
                kw[p] = self.sub.get("lcdoc", 1) if "lc" in name else self.sub.get("line", 1)
            elif p == "mid":
                kw[p] = self.sub.get("milestone", 1)
            elif p == "cid":
                kw[p] = self.sub.get("container" if "container" in name else "compliance", 1)
            elif p == "tid":
                kw[p] = self.sub.get("task", 1)
            elif p == "did":
                kw[p] = self.sub.get("document", 1)
            elif p == "nid":
                kw[p] = self.sub.get("note", 1)
            elif p == "oid":
                kw[p] = self.sub.get("offer", 1)
            elif p == "gid":
                kw[p] = self.sub.get("generated", 1)
            elif p == "key":
                kw[p] = "customs-clearance"
            elif p == "action":
                kw[p] = "complete"
            elif p == "name":
                kw[p] = "landed-cost" if "calc" in name else "deals-by-stage" if "report" in name else "countries"
            elif p == "level":
                kw[p] = "search"
            elif p == "module_key":
                kw[p] = "m1"
            else:
                kw[p] = "x"
        return kw

    def build_url(self, raw: str, kwargs: dict) -> str:
        """الگوی خامِ مسیر را با مقدارها پر می‌کند (`<int:pk>` ⇒ مقدار)."""
        url = "/" + re.sub(r"\^|\$", "", raw)
        url = url.replace("\\.", ".")
        for k, v in kwargs.items():
            url = re.sub(rf"<(?:\w+:)?{k}>", str(v), url)
        return url if url.startswith("/api/") else "/" + url.lstrip("/")

    def fire(self, method: str, url: str, body=None, fmt="json", params=None):
        """یک درخواست؛ اگر ۵۰۰ باشد در فهرستِ شکست‌ها می‌رود؛ پاسخ را برمی‌گرداند."""
        fn = getattr(self.c, method.lower())
        try:
            if method in ("GET", "DELETE", "HEAD", "OPTIONS") and body is None:
                r = fn(url, params or {})
            else:
                r = fn(url, body, format=fmt)
        except Exception as exc:  # noqa: BLE001 — هر استثنای بیرون‌زده یک شکست است
            self.failures.append(f"EXC {method} {url} {str(body)[:80]!r} {params!r}: {type(exc).__name__}: {exc}")
            return None
        if r.status_code >= 500:
            self.failures.append(f"{r.status_code} {method} {url} body={str(body)[:120]!r} q={params!r}")
        elif r.status_code in (200, 201, 204):
            self.ok_count += 1
        return r

    def assertNoFailures(self):
        """اگر هر درخواستی ۵۰۰ یا استثنا شده، همه را یک‌جا گزارش می‌کند."""
        uniq = list(dict.fromkeys(self.failures))
        self.assertFalse(uniq, f"{len(uniq)} پاسخِ ۵۰۰/استثنا:\n" + "\n".join(uniq[:60]))

    # --- آزمون‌ها
    def test_01_fixtures_are_real(self):
        """فازر روی شیءهای واقعی کار می‌کند (وگرنه آزمون پوچ است): دست‌کم ۱۴ نوعِ شیء ساخته شده."""
        self.assertGreaterEqual(len(self.ids), 14, self.ids)
        self.assertGreaterEqual(len(self.sub), 5, self.sub)

    def relevant_names(self, url: str) -> list[str]:
        """نامِ پارامترهای query که ویوی این نشانی می‌شناسد (فیلترها + `q`) به‌علاوهٔ چند نامِ عمومی (صفحه‌بندی و پرچم‌ها)."""
        try:
            vc = resolve(url.split("?")[0]).func.view_class
        except Exception:  # noqa: BLE001
            return list(GENERIC_QUERY)
        return list(dict.fromkeys([*getattr(vc, "filters", {}).keys(), *GENERIC_QUERY]))

    def test_02_query_params_fuzz(self):
        """هر GET با مقدارِ بد در پارامترهای query (همهٔ نام‌ها با هم، و نام‌های مربوطِ همان مسیر یکی‌یکی) ⇒ هرگز ۵۰۰."""
        self.failures = []
        pats = self.patterns()
        self.assertGreater(len(pats), 60)
        for name, raw in pats:
            params = re.findall(r"<(?:\w+:)?(\w+)>", raw)
            url = self.build_url(raw, self.real_kwargs(name, params))
            if "export.xlsx" in url:  # ساختِ اکسل گران است؛ فقط دو بار
                self.fire("GET", url, params={"which": "abc"})
                self.fire("GET", url, params={"which": "deals"})
                continue
            for v in QUERY_POISONS:
                self.fire("GET", url, params={n: v for n in QUERY_NAMES})
            for n in self.relevant_names(url):
                for v in ("abc", "99999999999999999999", "-1", "\x00", "1e400"):
                    self.fire("GET", url, params={n: v})
        self.assertGreater(self.ok_count, 50)
        self.assertNoFailures()

    def test_03_bad_ids_methods_and_body_shapes(self):
        """هر مسیر با شناسهٔ صفر/بسیار بزرگ و با همهٔ متدها و شکل‌های بدِ بدنه (فهرست، رشته، عدد، null) ⇒ هرگز ۵۰۰."""
        self.failures = []
        for name, raw in self.patterns():
            params = re.findall(r"<(?:\w+:)?(\w+)>", raw)
            real = self.real_kwargs(name, params)
            variants = [real]
            for bad in (0, 10 ** 30, 2 ** 63):
                variants.append({k: (bad if k not in ("store_id", "key", "action", "name") else v) for k, v in real.items()})
            for kw in variants:
                url = self.build_url(raw, kw)
                for method in ("GET", "OPTIONS", "HEAD"):
                    self.fire(method, url)
            url = self.build_url(raw, real)
            for method in ("POST", "PUT", "PATCH"):
                for shape in BODY_SHAPES:
                    self.fire(method, url, shape)
                self.fire(method, url, {}, "multipart")
                self.fire(method, url, {"x": "y"}, "multipart")
            for bad in (10 ** 30, 0):
                badkw = {k: (bad if k not in ("store_id", "key", "action", "name") else v) for k, v in real.items()}
                for method in ("POST", "PATCH", "PUT"):
                    self.fire(method, self.build_url(raw, badkw), {"a": 1})
        self.assertNoFailures()

    def bases(self) -> list[tuple[str, str, str, dict]]:
        """(نامِ مسیر، متد، نشانی، بدنهٔ معتبر) برای فازِ «یک فیلد در هر بار»؛ بدنه‌ها معتبرند تا ورودیِ بد به منطقِ ویو برسد."""
        usd, az, d = self.usd.pk, self.az.pk, self.deal.pk
        i = self.ids
        u = self.url
        return [
            ("settings", "PATCH", u("settings/"), {"alert_days_ahead": 7, "legal_name_en": "A", "commercial_card_expiry": days(100), "default_validity_days": 30}),
            ("deals", "POST", u("deals/"), {"direction": "import", "title": "x", "currency": usd, "incoterm": self.fob.pk, "payment_method": "advance", "party": i.get("party"),
                                           "validity_days": 30, "registration_expires_on": days(60)}),
            ("deal", "PATCH", u(f"deals/{d}/"), {"title": "y", "payment_method": "advance", "validity_days": 20, "transport_mode": "sea", "named_place": "Bandar"}),
            ("generate", "POST", u(f"deals/{d}/generate/"), {"kind": "proforma", "lang": "bi", "valid_until": days(10), "freight": "5", "insurance": "1", "discount": "1", "notes": "n",
                                                           "marks": "m", "other_charges": [{"label_en": "a", "label_fa": "ب", "amount": "2"}]}),
            ("lines", "POST", u(f"deals/{d}/lines/"), {"description_en": "d", "qty": "5", "unit_price": "2", "unit": "m", "hs_code": "3917", "product": i.get("product")}),
            ("status", "POST", u(f"deals/{d}/status/"), {"status": "on_hold", "reason": "r"}),
            ("stage", "POST", u(f"deals/{d}/stages/{self.deal.stage}/complete/"), {"note": "n", "force": True}),
            ("tasks", "POST", u(f"deals/{d}/tasks/"), {"title": "t", "due_on": days(3)}),
            ("documents", "POST", u(f"deals/{d}/documents/"), {"kind": "bill_of_lading", "number": "B", "expires_on": days(9)}),
            ("compliance", "POST", u(f"deals/{d}/compliance/"), {"title": "c", "kind": "other"}),
            ("parties", "POST", u("parties/"), {"kind": "buyer", "name_en": "Z", "rating": 3, "country": az, "preferred_lang": "en"}),
            ("party-screening", "POST", u(f"parties/{i.get('party', 1)}/screening/"), {"status": "clear", "note": "n"}),
            ("party-notes", "POST", u(f"parties/{i.get('party', 1)}/notes/"), {"kind": "call", "text": "x", "next_action": "n", "next_action_on": days(2)}),
            ("products", "POST", u("products/"), {"name_en": "q", "name_fa": "ک", "hs_code": "3917", "list_price": "1", "net_weight_kg": "1", "pack_qty": "10"}),
            ("shipments", "POST", u("shipments/"), {"deal": d, "eta": days(10), "etd": days(1), "mode": "sea", "carrier": "c"}),
            ("payments", "POST", u("payments/"), {"deal": d, "direction": "out", "kind": "advance", "amount": "10", "currency": usd, "due_on": days(4)}),
            ("mark-paid", "POST", u(f"payments/{i.get('payment', 1)}/mark-paid/"), {"paid_on": days(0), "rate_irr": "600000", "reference": "r"}),
            ("commitments", "POST", u("commitments/"), {"deal": d, "amount": "10", "currency": usd, "declared_on": days(-2), "due_on": days(60)}),
            ("settle", "POST", u(f"commitments/{i.get('commitment', 1)}/settle/"), {"method": "sale", "amount": "1", "settled_on": days(0)}),
            ("rates", "POST", u("rates/"), {"currency": usd, "kind": "free", "rate_irr": "700000", "as_of": days(0) + "T10:00:00Z"}),
            ("tariffs", "POST", u("tariffs/"), {"hs_prefix": "3923", "customs_duty_pct": "5", "commercial_profit_pct": "10", "last_checked": days(-3), "country": az}),
            ("market", "POST", u("market/"), {"title": "n", "country": az, "scores": {"demand": 5}, "decision": "go"}),
            ("fairs", "POST", u("fairs/"), {"name_fa": "ن", "start_on": days(20), "end_on": days(22), "booth_cost": "5", "currency": usd, "country": az}),
            ("rfqs", "POST", u("rfqs/"), {"title": "r2", "kind": "goods", "qty": "3", "unit": "tn", "due_on": days(5), "deal": d}),
            ("offers", "POST", u(f"rfqs/{i.get('rfq', 1)}/offers/"), {"party_name": "S2", "total_price": "90", "currency": usd, "lead_time_days": 10, "extra_cost": "1"}),
            ("customs", "POST", u("customs/"), {"deal": d, "declaration_no": "2", "customs_value_irr": "100", "duty_irr": "1", "lodged_on": days(-1)}),
            ("costs", "POST", u("costs/"), {"deal": d, "category": "insurance", "amount": "10", "currency": usd, "title": "t", "incurred_on": days(-1)}),
            ("prices", "POST", u("prices/"), {"title": "p", "price": "3", "currency": usd, "hs_code": "3917", "observed_on": days(-2), "country": az}),
            ("flows", "POST", u("flows/"), {"hs_code": "3901", "country": az, "flow": "export", "year": 2023, "value_usd": "5"}),
            ("estimates", "POST", u("estimates/"), {"kind": "landed", "title": "e2", "inputs": {}, "result": {}}),
            ("lc", "POST", u(f"deals/{self.imp.pk}/lc/"), {"lc_number": "L9", "amount": "1000", "expiry_date": days(50), "latest_shipment_date": days(30), "presentation_days": 21,
                                                           "tolerance_pct": "5", "usance_days": 0}),
            ("alerts-ack", "POST", u("alerts/ack/"), {"key": "card-missing", "until": days(3)}),
            ("costs-recalc", "POST", u("costs/recalc/"), {"deal": d}),
            ("calc-landed", "POST", u("calc/landed-cost/"), {"currency": "USD", "incoterm": "FOB", "freight": "100", "insurance": "10", "fx_rate_pay": "600000", "vat_pct": "10",
                                                            "lines": [{"description": "a", "qty": "10", "unit_price": "5", "hs_code": "3917", "customs_duty_pct": "5"}]}),
            ("calc-export", "POST", u("calc/export-price/"), {"currency": "USD", "unit_cost_irr": "70000", "qty": "100", "margin_pct": "20", "freight": "10", "fx_rate": "600000"}),
            ("calc-convert", "POST", u("calc/incoterm-convert/"), {"from_term": "FOB", "to_term": "CIF", "price": "10000", "costs": {"freight": 1200}, "insurance_rate_pct": "0.3"}),
            ("calc-container", "POST", u("calc/container/"), {"volume_cbm": "30", "weight_kg": "9000", "efficiency_pct": 85}),
            ("calc-lc", "POST", u("calc/lc-dates/"), {"amount": "1000", "lc_amount": "1000", "tolerance_pct": "5", "shipment_date": days(1), "latest_shipment_date": days(10),
                                                      "expiry_date": days(30), "presentation_days": 21}),
            ("calc-currency", "POST", u("calc/currency/"), {"amount": "10", "from": "USD", "to": "IRR", "from_rate": "600000", "to_rate": "1"}),
            ("calc-score", "POST", u("calc/market-score/"), {"scores": {"demand": 5, "competition": 3}, "weights": {"demand": 2}}),
        ]

    def test_04_one_field_at_a_time(self):
        """هر مسیرِ نوشتن: بدنهٔ معتبر، و در هر بار یک فیلد با هر مقدارِ بد عوض می‌شود (POST و، برای مسیرهای جزئیات، PATCH) ⇒ هرگز ۵۰۰."""
        self.failures = []
        for name, method, url, base in self.bases():
            self.fire(method, url, base)  # خودِ بدنهٔ معتبر
            for field in list(base):
                for p in POISONS:
                    self.fire(method, url, {**base, field: p})
                self.fire(method, url, {k: v for k, v in base.items() if k != field})  # فیلدِ حذف‌شده
        self.assertGreater(self.ok_count, 100)
        self.assertNoFailures()

    def test_05_patch_detail_one_field(self):
        """PATCH روی جزئیاتِ هر شیءِ واقعی با هر مقدارِ بد در هر فیلدِ شناخته‌شده ⇒ هرگز ۵۰۰."""
        self.failures = []
        fields = ("title", "name_en", "name_fa", "amount", "qty", "unit_price", "rate_irr", "currency", "incoterm", "country", "deal", "party", "due_on", "start_on", "end_on", "eta",
                  "year", "value_usd", "price", "scores", "levies", "status", "kind", "hs_code", "hs_prefix", "customs_duty_pct", "validity_days", "lead_time_days",
                  "presentation_days", "usance_days", "packages", "rating", "total_price", "extra_cost", "booth_cost", "note", "number")
        detail = {"party": "parties", "product": "products", "payment": "payments", "commitment": "commitments", "rate": None, "tariff": "tariffs", "estimate": "estimates",
                  "market": "market", "fair": "fairs", "rfq": "rfqs", "customs": "customs", "cost": "costs", "price": "prices", "flow": "flows", "shipment": "shipments"}
        targets = [(self.url(f"{path}/{self.ids[k]}/")) for k, path in detail.items() if path and self.ids.get(k)]
        targets.append(self.url(f"deals/{self.deal.pk}/"))
        for url in targets:
            got = self.c.get(url)
            keys = set(got.json()) if got.status_code == 200 and isinstance(got.json(), dict) else set()
            for f in [x for x in fields if x in keys] or ("title",):
                for p in POISONS:
                    self.fire("PATCH", url, {f: p})
        self.assertNoFailures()

    def test_06_delete_real_objects_last(self):
        """DELETE روی هر شیءِ واقعی (و دوباره روی همان، و روی شناسهٔ بد) ⇒ هرگز ۵۰۰."""
        self.failures = []
        for name, raw in self.patterns():
            params = re.findall(r"<(?:\w+:)?(\w+)>", raw)
            url = self.build_url(raw, self.real_kwargs(name, params))
            for _ in range(2):
                self.fire("DELETE", url)
        self.assertNoFailures()

    def test_07_global_learn_and_reference_endpoints(self):
        """مسیرهای سراسریِ مرجع/آموزش (ref، hs، دوره، درس، واژه‌نامه، آزمون، راهنما، جست‌وجو) با ورودیِ بد ⇒ هرگز ۵۰۰."""
        self.failures = []
        base = "/api/v1/trade/"
        gets = ["ref/countries/", "ref/currencies/", "ref/incoterms/", "ref/containers/", "ref/params/", "ref/doc-types/", "ref/stages/", "ref/enums/", "ref/nope/",
                "hs/sections/", "hs/chapters/", "hs/headings/", "hs/search/", "hs/nope/", "learn/course/", "learn/glossary/", "learn/glossary/fob/", "learn/glossary/nope/",
                "learn/help/", "learn/help/nope/", "learn/search/", "learn/lessons/l11-incoterms-what/", "learn/lessons/nope/", "learn/quiz/m1/", "learn/quiz/nope/"]
        for g in gets:
            for v in QUERY_POISONS:
                self.fire("GET", base + g, params={n: v for n in QUERY_NAMES + ("section", "chapter", "category", "keys")})
            self.fire("GET", base + g)
        quiz_keys = [m.key for m in Module.objects.all()[:3]]
        for k in quiz_keys:
            for p in POISONS + [[None] * 3, [0, 1, 2, 3], ["a"], [10 ** 30], [True]]:
                self.fire("POST", f"{base}learn/quiz/{k}/", {"answers": p})
            for shape in BODY_SHAPES:
                self.fire("POST", f"{base}learn/quiz/{k}/", shape)
        for method in ("POST", "DELETE"):
            for body in ({}, [], "x"):
                self.fire(method, f"{base}learn/lessons/l11-incoterms-what/complete/", body if method == "POST" else None)
        self.assertNoFailures()


# ------------------------------------------------------------------ ایرادِ بازبینِ مستقل: compliance_tags غیرِ فهرست

class ComplianceTagsTests(TradeCase):
    """`compliance_tags` و `tags` باید فهرست باشند؛ عدد/بولی/شیء/رشتهٔ ساده ⇒ ۴۰۰ فارسی (پیش‌تر ۵۰۰ با TypeError)."""

    BAD = (5, -1, 99999999999999999999, True, False, 1e300, "x", "-1", "1e400", "[1]", {"a": 1}, [5], [[1]], [{"a": 1}], [True], ["not_a_tag"], ["standard_mandatory"] * 40)

    def setUp(self):
        """مالک با کلاینتی که استثنای ۵۰۰ را بیرون نمی‌اندازد (تا خودِ کدِ پاسخ دیده شود)."""
        super().setUp()
        self.c = self.api(self.owner)
        self.c.raise_request_exception = False
        self.body = {"name_fa": "کالا", "name_en": "x"}

    def test_post_and_patch_reject_non_list(self):
        """POST و PATCH با هر مقدارِ بد ⇒ ۴۰۰ و پیامِ فارسی دربارهٔ همان فیلد (نه ۵۰۰) — هم JSON و هم multipart."""
        ok = self.c.post(self.url("products/"), self.body, format="json")
        self.assertEqual(ok.status_code, 201, ok.content[:200])
        pk = ok.json()["id"]
        for fmt in ("json", "multipart"):
            for bad in self.BAD:
                if fmt == "multipart" and isinstance(bad, (list, dict)):
                    bad = json.dumps(bad)
                r = self.c.post(self.url("products/"), {**self.body, "compliance_tags": bad}, format=fmt)
                self.assertEqual(r.status_code, 400, (fmt, bad, r.content[:200]))
                self.assertIn("compliance_tags", r.json(), (fmt, bad, r.json()))
                r = self.c.patch(self.url(f"products/{pk}/"), {"compliance_tags": bad}, format=fmt)
                self.assertEqual(r.status_code, 400, (fmt, bad, r.content[:200]))

    def test_valid_list_is_stored_deduplicated(self):
        """فهرستِ درست ذخیره می‌شود (بدونِ تکرار، با حفظِ ترتیب)؛ «» و null ⇒ فهرستِ خالی."""
        r = self.c.post(self.url("products/"), {**self.body, "compliance_tags": ["license_required", "standard_mandatory", "license_required"]}, format="json")
        self.assertEqual(r.status_code, 201, r.content[:200])
        self.assertEqual(r.json()["compliance_tags"], ["license_required", "standard_mandatory"])
        r = self.c.patch(self.url(f"products/{r.json()['id']}/"), {"compliance_tags": ""}, format="json")
        self.assertEqual((r.status_code, r.json()["compliance_tags"]), (200, []))

    def test_party_tags_must_be_a_list_of_text(self):
        """برچسب‌های طرف هم فهرستِ متن است؛ عدد ⇒ ۴۰۰؛ فهرستِ درست ⇒ ۲۰۱."""
        body = {"kind": "buyer", "name_en": "T Co", "country": self.az.pk}
        for bad in (5, True, {"a": 1}, "x", [5], [[1]], ["x" * 100]):
            r = self.c.post(self.url("parties/"), {**body, "tags": bad}, format="json")
            self.assertEqual(r.status_code, 400, (bad, r.content[:200]))
        r = self.c.post(self.url("parties/"), {**body, "tags": ["vip", "fair-2026"]}, format="json")
        self.assertEqual((r.status_code, r.json()["tags"]), (201, ["vip", "fair-2026"]))


# ------------------------------------------------------------------ فازِ خودکارِ هر فیلدِ نوشتنیِ هر سریالایزر

class SerializerFieldFuzzTests(TradeCase):
    """از روی ماژول‌های `serializers` و `serializers_ext` همهٔ سریالایزرهای مدل را برمی‌دارد و هر فیلدِ نوشتنی را با هر مقدارِ بد پر می‌کند.

    فرقش با `FuzzEveryEndpointTests`: آن آزمون فقط فیلدهای بدنه‌های دست‌نویس را مسموم می‌کند و `compliance_tags` در آن‌ها نبود؛ این‌جا فهرستِ فیلدها از خودِ
    سریالایزر خوانده می‌شود، پس هر `validate_<فیلد>` ِ تازه (یا ستونِ JSONِ تازه) خودکار پوشش می‌گیرد. شرط: `is_valid()` هرگز استثنایی غیر از اعتبارسنجی ندهد.
    """

    #: مقدارهای بدِ اضافه بر `POISONS` (نوع‌های JSON که اعتبارسنجِ دست‌نویس معمولاً فراموش می‌کند)
    EXTRA = [5, -1, False, 1e300, "[1]", '[{"a": 1}]', "-1", [5], [[1]], [[]], [{"a": 1}], {"a": [1]}, {"a": {"b": {"c": {}}}}, list(range(60)), ["x" * 300], [True, None]]

    def classes(self):
        """همهٔ کلاس‌های `ModelSerializer` ِ دارای `Meta.model` در دو ماژولِ سریالایزر (به‌جز خودِ پایه‌ها)."""
        out = []
        for mod in (serializers, serializers_ext):
            for name, obj in vars(mod).items():
                if inspect.isclass(obj) and issubclass(obj, drf_serializers.ModelSerializer) and obj.__module__ == mod.__name__ and hasattr(getattr(obj, "Meta", None), "model"):
                    out.append(obj)
        return out

    def test_classes_are_found(self):
        """فازر دست‌کم ۳۰ سریالایزر پیدا می‌کند (وگرنه آزمون پوچ است) و `ProductSer` در آن‌هاست."""
        names = {c.__name__ for c in self.classes()}
        self.assertGreaterEqual(len(names), 30, names)
        self.assertIn("ProductSer", names)

    def test_no_writable_field_raises(self):
        """هر فیلدِ نوشتنی × هر مقدارِ بد × (JSON و multipart) × (partial و کامل) ⇒ `is_valid()` بی‌استثنا؛ شکست‌ها یک‌جا گزارش می‌شوند."""
        poisons = (POISONS + self.EXTRA)[: 12 if FAST else None]
        failures: list[str] = []
        ctx = {"store": self.store}
        checked = 0
        for cls in self.classes():
            names = [n for n, f in cls(context=ctx).fields.items() if not f.read_only]
            for name in names:
                for p in poisons:
                    form = QueryDict(mutable=True)
                    form[name] = p if isinstance(p, str) else json.dumps(p, default=str)
                    for data, partial in (({name: p}, True), (form, True), ({name: p}, False)):
                        checked += 1
                        try:
                            cls(data=data, partial=partial, context=ctx).is_valid()
                        except Exception as exc:  # noqa: BLE001 — هر استثنا یک شکست است
                            failures.append(f"{cls.__name__}.{name}={str(p)[:40]!r} ({type(data).__name__}, partial={partial}): {type(exc).__name__}: {str(exc)[:80]}")
            # همهٔ فیلدها هم‌زمان با یک مقدارِ بد (برای `validate()` ِ سراسری)
            for p in poisons[:8]:
                try:
                    cls(data={n: p for n in names}, context=ctx).is_valid()
                except Exception as exc:  # noqa: BLE001
                    failures.append(f"{cls.__name__}[all]={str(p)[:40]!r}: {type(exc).__name__}: {str(exc)[:80]}")
        self.assertGreater(checked, 5000)
        uniq = list(dict.fromkeys(failures))
        self.assertFalse(uniq, f"{len(uniq)} استثنا:\n" + "\n".join(uniq[:60]))
