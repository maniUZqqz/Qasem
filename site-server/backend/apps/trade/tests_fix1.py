"""آزمون‌های اصلاح‌های بخشِ تجارت پس از بازبینیِ بخشِ ۱ (fix1).

پوشش: (۱) `id` در فهرست‌های مرجع و پذیرفتنِ کدِ ارز/اینکوترمز/کشور در نوشتن؛ (۲) جست‌وجوی فارسیِ نرمال‌شده؛ (۳) فایلِ خصوصی و دانلودِ احرازشدهٔ سندها؛
(۴) ورودیِ بدشکلِ ماشین‌حساب‌ها ⇒ ۴۰۰ (نه ۵۰۰)؛ (۵) اعتبارسنجی‌های منطقی؛ (۶) حفاظتِ حذفِ طرف/کالای در حالِ استفاده؛ (۷) GET چیزی نمی‌نویسد؛
(۸) هشدارِ اینکوترمز/حمل؛ (۹) PDF (زبانِ شرایطِ پرداخت، شکستنِ کلمهٔ بلند)؛ (۱۰) ادمین؛ (۱۱) عمقِ محتوای آموزشی و نامِ فارسیِ HS.
هیچ آزمونی به شبکه وصل نمی‌شود.
"""
from __future__ import annotations

import os
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from . import docs_pdf, pdfkit, seed_learn, textnorm
from .models import Deal, DealDocument, DealLine, GlossaryTerm, HsHeading, Lesson, Party, TradeProduct, TradeSettings
from .models_core import PrivateTradeStorage
from .tests_api_helpers import deal_payload
from .tests_base import TradeCase, _get

REF = "/api/v1/trade/ref/"
LEARN = "/api/v1/trade/learn/"
HS = "/api/v1/trade/hs/"


class TextNormTests(SimpleTestCase):
    """واحدِ `textnorm`: ی/ک عربی، اعراب، همزه، نیم‌فاصله، رقم‌ها و تطبیقِ کلمه‌به‌کلمه."""

    def test_variants_normalise_to_one_form(self):
        """گواهیِ مبدأ، گواهی مبدا، گواهي مبدأ و «گواهی‌مبدأ» یک شکل می‌شوند."""
        forms = {textnorm.normalize_fa(x) for x in ("گواهیِ مبدأ", "گواهی مبدا", "گواهي مبدأ", "گواهی‌مبدأ", "  گواهی   مبدا  ")}
        self.assertEqual(forms, {"گواهی مبدا"})

    def test_arabic_letters_digits_and_zwnj(self):
        """ي/ك/ة عربی، رقم‌های فارسی و عربی، و نیم‌فاصله به شکلِ استاندارد درمی‌آیند."""
        self.assertEqual(textnorm.normalize_fa("اعتبار اسنادي"), textnorm.normalize_fa("اعتبار اسنادی"))
        self.assertEqual(textnorm.normalize_fa("پلاستيك"), textnorm.normalize_fa("پلاستیک"))
        self.assertEqual(textnorm.normalize_fa("۲۱ روز ٢١"), "21 روز 21")
        self.assertEqual(textnorm.normalize_fa("پلی‌اتیلن"), "پلی اتیلن")
        self.assertEqual(textnorm.normalize_fa(None), "")

    def test_matching_rules(self):
        """همهٔ کلمه‌ها باید در متن باشند؛ شکلِ بی‌فاصله هم می‌خواند؛ کلمهٔ غایب نمی‌خواند."""
        self.assertTrue(textnorm.contains("کارت بازرگانی", "کارتِ بازرگانی (تجاری)"))
        self.assertTrue(textnorm.contains("پلیاتیلن", "پلی‌اتیلن"))
        self.assertTrue(textnorm.contains("بازرگانی کارت", "کارتِ بازرگانی"))
        self.assertFalse(textnorm.contains("کارت گمرکی", "کارتِ بازرگانی"))
        self.assertTrue(textnorm.contains("", "هرچه"))


class RefIdsAndCodesTests(TradeCase):
    """فهرست‌های مرجع `id` دارند و فیلدهای نوشتن هم شناسه هم کد را می‌پذیرند."""

    def test_ref_lists_expose_ids_that_writes_accept(self):
        """ref/currencies و ref/countries و ref/incoterms «id» دارند و پروندهٔ ساخته‌شده با همان شناسه‌ها ثبت می‌شود."""
        c = self.api(self.owner)
        cur = {x["code"]: x for x in c.get(REF + "currencies/").json()}
        inc = {x["code"]: x for x in c.get(REF + "incoterms/").json()}
        cty = {x["iso2"]: x for x in c.get(REF + "countries/").json()}
        for row in (cur["USD"], inc["FOB"], cty["AZ"]):
            self.assertIsInstance(row["id"], int)
        r = c.post(self.url("deals/"), {"direction": "export", "title": "t", "currency": cur["USD"]["id"], "incoterm": inc["FOB"]["id"],
                                        "payment_method": "advance", "destination_country": cty["AZ"]["id"]}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual((r.json()["currency"], r.json()["incoterm"], r.json()["currency_code"]), (cur["USD"]["id"], inc["FOB"]["id"], "USD"))

    def test_codes_are_accepted_in_write_fields(self):
        """کدِ ارز (USD)، اینکوترمز (fob، بی‌توجه به حروف) و کشور (AZ یا AZE) در نوشتن پذیرفته می‌شود؛ خروجی همچنان شناسه است."""
        c = self.api(self.owner)
        r = c.post(self.url("deals/"), {"direction": "export", "title": "t", "currency": "USD", "incoterm": "fob", "payment_method": "advance",
                                        "destination_country": "AZE", "origin_country": "ir"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["currency"], self.usd.id)
        self.assertEqual(r.json()["incoterm"], self.fob.id)
        self.assertEqual(r.json()["destination_country"], self.az.id)
        self.assertEqual(Deal.objects.get(pk=r.json()["id"]).origin_country.iso2, "IR")

    def test_unknown_code_is_a_persian_400(self):
        """کدِ ناشناخته ⇒ ۴۰۰ با پیامِ فارسی (نه ۵۰۰)."""
        r = self.api(self.owner).post(self.url("deals/"), {"direction": "export", "title": "t", "currency": "ZZZ", "payment_method": "advance"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("ZZZ", str(r.json()))

    def test_numeric_string_pk_still_works(self):
        """شناسهٔ عددی به‌صورتِ رشته (مثلاً از فرمِ multipart) هم مثلِ قبل کار می‌کند."""
        r = self.api(self.owner).post(self.url("deals/"), {"direction": "export", "title": "t", "currency": str(self.usd.id), "payment_method": "advance"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)


class PersianSearchTests(TradeCase):
    """جست‌وجوی فارسی در واژه‌نامه، HS، آموزش، کشورها و فهرست‌های فروشگاهی با نرمال‌سازی."""

    def setUp(self):
        """کاربرِ واردشده."""
        super().setUp()
        self.c = self.api(self.owner)

    def test_glossary_search_ignores_kasra_hamza_and_arabic_letters(self):
        """«گواهی مبدأ» (بی‌کسره) و «گواهیِ مبدأ» و «گواهي مبدا» همه نتیجه می‌دهند؛ «کارت بازرگانی» هم؛ «اعتبار اسنادي» (ي عربی) هم."""
        counts = {q: self.c.get(LEARN + "glossary/", {"q": q}).json()["count"] for q in ("گواهی مبدأ", "گواهیِ مبدأ", "گواهي مبدا", "گواهی‌مبدأ")}
        self.assertTrue(all(n > 0 for n in counts.values()), counts)
        self.assertEqual(len(set(counts.values())), 1, counts)
        self.assertGreater(self.c.get(LEARN + "glossary/", {"q": "کارت بازرگانی"}).json()["count"], 0)
        self.assertGreater(self.c.get(LEARN + "glossary/", {"q": "اعتبار اسنادي"}).json()["count"], 0)

    def test_hs_search_zwnj_space_and_arabic_letters(self):
        """«پلی اتیلن» با فاصله و «پلی‌اتیلن» با نیم‌فاصله و «پلاستيك» با حروفِ عربی نتیجه می‌دهند؛ «اسپرینکلر» ۸۴۲۴ را پیدا می‌کند (کلیدواژه)."""
        def codes(q):
            """کدهای نتیجهٔ جست‌وجوی HS."""
            return [x["code"] for x in self.c.get(HS + "search/", {"q": q}).json()["results"]]

        self.assertIn("3901", codes("پلی اتیلن"))
        self.assertEqual(set(codes("پلی اتیلن")), set(codes("پلی‌اتیلن")))
        self.assertTrue(codes("پلاستيك"))
        self.assertIn("8424", codes("اسپرینکلر"))
        self.assertIn("8413", codes("پمپ آب"))
        self.assertEqual(codes("۸۴۱۳")[0], "8413")  # رقم فارسی ⇐ جست‌وجوی کد

    def test_every_heading_has_a_persian_name_and_keywords_help(self):
        """هر ۱۲۲۸ سرفصلِ HS نامِ فارسی دارد و کلیدواژه‌ها برای سرفصل‌های مهمِ آبیاری پر است."""
        self.assertEqual(HsHeading.objects.filter(name_fa="").count(), 0)
        self.assertIn("اسپرینکلر", HsHeading.objects.get(code="8424").keywords_fa)
        r = self.c.get(HS + "headings/", {"chapter": "01"}).json()
        self.assertTrue(all(x["name_fa"] for x in r))
        self.assertIn("keywords_fa", r[0])

    def test_learn_search_and_countries(self):
        """جست‌وجوی یکپارچه و کشورها هم نرمال‌اند: «اذربايجان» (آ⇒ا، ي عربی) آذربایجان را پیدا می‌کند؛ «بدون کارت» درسِ تازه را."""
        names = [x["iso2"] for x in self.c.get(REF + "countries/", {"q": "اذربايجان"}).json()]
        self.assertIn("AZ", names)
        self.assertEqual([x["iso2"] for x in self.c.get(REF + "countries/", {"q": "az"}).json()][:1], ["AZ"])
        keys = [x["key"] for x in self.c.get(LEARN + "search/", {"q": "بدون کارت"}).json()["results"] if x["type"] == "lesson"]
        self.assertIn("l04b-without-card", keys)
        self.assertTrue(self.c.get(LEARN + "search/", {"q": "مرزنشین"}).json()["results"])
        self.assertTrue(self.c.get(LEARN + "search/", {"q": "ملوان"}).json()["results"])

    def test_store_lists_search_is_normalised(self):
        """جست‌وجوی طرف‌ها هم نرمال است: «كيميا تجارت» (عربی) نامِ «کیمیا‌تجارت» را می‌یابد."""
        Party.objects.create(store=self.store, kind="buyer", name_fa="کیمیا‌تجارت")
        Party.objects.create(store=self.store, kind="buyer", name_fa="شرکتِ دیگر")
        rows = self.c.get(self.url("parties/"), {"q": "كيميا تجارت"}).json()["results"]
        self.assertEqual([r["name_fa"] for r in rows], ["کیمیا‌تجارت"])


class PrivateUploadTests(TradeCase):
    """فایلِ سندها خصوصی است: نامِ تصادفی، مخزنِ جدا از MEDIA، دانلود فقط با احرازِ هویتِ عضوِ فروشگاه."""

    def setUp(self):
        """پرونده و سندی با فایلِ آپلودشده با نامِ اصلیِ حساس."""
        super().setUp()
        self.deal = self.make_deal("export")
        self.c = self.api(self.owner)
        up = SimpleUploadedFile("Secret Contract 2026.pdf", b"%PDF-1.4 secret", content_type="application/pdf")
        r = self.c.post(self.url(f"deals/{self.deal.pk}/documents/"), {"kind": "proforma_invoice", "file": up}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        self.body = r.json()
        self.doc = DealDocument.objects.get(pk=self.body["id"])

    def test_stored_name_is_random_and_outside_media(self):
        """نامِ ذخیره‌شده uuid است (نه نامِ اصلی)، زیرِ `NM_DATA_DIR/trade_private` و نه MEDIA_ROOT؛ نامِ اصلی فقط در `original_name` می‌ماند."""
        name = self.doc.file.name
        self.assertNotIn("Secret", name)
        self.assertRegex(name, r"^\d{4}/\d{2}/[0-9a-f]{32}\.pdf$")
        path = self.doc.file.path
        self.assertTrue(path.startswith(os.path.join(os.path.abspath(str(settings.NM_DATA_DIR)), "trade_private")))
        self.assertFalse(path.startswith(os.path.abspath(str(settings.MEDIA_ROOT))))
        self.assertTrue(os.path.isfile(path))
        self.assertEqual(self.doc.original_name, "Secret Contract 2026.pdf")
        self.assertEqual(PrivateTradeStorage().url(name), "")

    def test_api_exposes_download_url_not_media(self):
        """`file_url` نشانیِ دانلودِ احرازشده است، نه `/media/…`؛ `has_file` درست است و فیلدِ `file` در خروجی نیست."""
        self.assertNotIn("/media/", self.body["file_url"])
        self.assertEqual(self.body["file_url"], self.url(f"deals/{self.deal.pk}/documents/{self.doc.pk}/download/"))
        self.assertTrue(self.body["has_file"])
        self.assertNotIn("file", self.body)
        self.assertEqual(self.body["original_name"], "Secret Contract 2026.pdf")

    def test_download_requires_membership(self):
        """مالک و بیننده (خواندن) فایل را می‌گیرند؛ پشتیبان ۴۰۳؛ غیرعضو ۴۰۴؛ ناشناس ۴۰۱/۴۰۳؛ محتوا و نامِ اصلی درست است."""
        url = self.body["file_url"]
        r = self.c.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b"".join(r.streaming_content), b"%PDF-1.4 secret")
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertIn("Secret Contract 2026.pdf", r["Content-Disposition"])
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.api(self.viewer).get(url).status_code, 200)
        self.assertEqual(self.api(self.support).get(url).status_code, 403)
        self.assertEqual(self.api(self.other_owner).get(url).status_code, 404)
        self.assertIn(APIClient().get(url).status_code, (401, 403))

    def test_inline_only_for_pdf_and_images_and_no_file_is_404(self):
        """`?inline=1` برای PDF نمایش درون‌صفحه‌ای می‌دهد؛ سندِ بی‌فایل ۴۰۴ می‌دهد."""
        r = self.c.get(self.body["file_url"], {"inline": 1})
        self.assertIn("inline", r["Content-Disposition"])
        empty = DealDocument.objects.create(deal=self.deal, kind="other", title="x")
        self.assertEqual(self.c.get(self.url(f"deals/{self.deal.pk}/documents/{empty.pk}/download/")).status_code, 404)

    def test_replacing_and_deleting_remove_old_files(self):
        """جایگزینیِ فایل، فایلِ قبلی را پاک می‌کند؛ حذفِ سند فایل را از دیسک برمی‌دارد."""
        old = self.doc.file.path
        up = SimpleUploadedFile("new.pdf", b"%PDF-1.4 new", content_type="application/pdf")
        r = self.c.patch(self.url(f"deals/{self.deal.pk}/documents/{self.doc.pk}/"), {"file": up}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(os.path.exists(old))
        self.doc.refresh_from_db()
        newp = self.doc.file.path
        self.assertTrue(os.path.isfile(newp))
        self.assertEqual(self.doc.original_name, "new.pdf")
        self.assertEqual(self.c.delete(self.url(f"deals/{self.deal.pk}/documents/{self.doc.pk}/")).status_code, 204)
        self.assertFalse(os.path.exists(newp))

    def test_admin_changeform_with_private_file_opens(self):
        """صفحهٔ ویرایشِ سندِ دارای فایل در ادمین بدونِ خطا باز می‌شود (نشانیِ عمومی ندارد)."""
        root = User.objects.create_superuser("trade-root2", password="x")
        self.client.force_login(root)
        r = self.client.get(reverse("admin:trade_dealdocument_change", args=[self.doc.pk]))
        self.assertEqual(r.status_code, 200)


class CalcRobustnessTests(TradeCase):
    """ورودیِ بدشکل ⇒ ۴۰۰ فارسی، نه ۵۰۰؛ و اعتبارسنجیِ منطقیِ درصدها."""

    LINE = {"name": "x", "qty": "1", "unit_price": "1"}

    def post(self, name, body):
        """POST به ماشین‌حساب با کاربرِ مالک؛ پاسخ را برمی‌گرداند."""
        return self.api(self.owner).post(self.url(f"calc/{name}/"), body, format="json")

    def test_malformed_inputs_are_400(self):
        """همهٔ ورودی‌های گزارش‌شده (عددِ ۱e400 و ۱e30، رشته به‌جای فهرست، None، بدنهٔ فهرست ...) ۴۰۰ می‌دهند و پیامِ فارسی دارند."""
        ok = {"currency": "USD", "fx_rate_pay": "1000", "lines": [self.LINE]}
        cases = [
            ("landed-cost", {**ok, "fx_rate_pay": "1e400"}), ("landed-cost", {**ok, "lines": [{"qty": "1e30", "unit_price": "1e30"}]}),
            ("landed-cost", {**ok, "lines": "abc"}), ("landed-cost", {**ok, "lines": [None]}), ("landed-cost", {**ok, "lines": [1]}),
            ("landed-cost", {**ok, "local_costs": "x"}), ("landed-cost", {**ok, "levies": "oops"}),
            ("landed-cost", {**ok, "incoterm": "DDP", "dest_deductions": "x"}), ("landed-cost", [1, 2, 3]),
            ("landed-cost", {**ok, "fx_rate_pay": "NaN"}), ("landed-cost", {**ok, "vat_pct": "1e999"}),
            ("export-price", {"fx_rate": "1e30", "unit_cost_irr": "1e30", "qty": "1e30", "margin_pct": "1e30"}),
            ("export-price", {"fx_rate": "1000", "unit_cost_irr": "100", "other_costs_irr": "x"}), ("export-price", [1]),
            ("incoterm-convert", {"from_term": "FOB", "to_term": "CIF", "price": "100", "costs": "x"}),
            ("incoterm-convert", {"from_term": "FOB", "to_term": "CIF", "price": "100", "costs": [1]}), ("incoterm-convert", [1]),
            ("lc-dates", {"shipment_date": "2026-01-01", "presentation_days": "abc"}), ("lc-dates", {"shipment_date": "2026-01-01", "presentation_days": "99999999999"}),
            ("market-score", {"scores": "x"}), ("market-score", {"scores": {"demand": 3}, "weights": "x"}),
            ("container", {"volume_cbm": "10", "containers": "20GP"}), ("currency", {"amount": "1e400", "from_rate": "1", "to_rate": "1"}),
        ]
        for name, body in cases:
            r = self.post(name, body)
            self.assertEqual(r.status_code, 400, (name, body, r.content[:200]))
            self.assertIn("detail", r.json(), (name, body))

    def test_valid_inputs_still_work_after_hardening(self):
        """ماشین‌حسابِ سالم همچنان ۲۰۰ و عددِ دست‌حساب را می‌دهد (۱۰۰۰ واحد × ۲ دلار × نرخ ۱۰۰۰ = ۲٬۰۰۰٬۰۰۰ ریالِ کالا)."""
        r = self.post("landed-cost", {"currency": "USD", "fx_rate_pay": "1000", "incoterm": "CIF", "lines": [{"name": "x", "qty": "1000", "unit_price": "2"}]})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["landed_cost_irr"], "2000000")

    def test_negative_and_out_of_range_percentages_are_rejected(self):
        """درصدِ منفیِ حقوق، بیمه‌ٔ ۱۰۰۰٪ و منفی، حاشیهٔ منفی و رواداریِ بیش از ۱۰۰ همه ۴۰۰ هستند."""
        ok = {"currency": "USD", "fx_rate_pay": "1000", "lines": [self.LINE]}
        self.assertEqual(self.post("landed-cost", {**ok, "customs_duty_pct": "-50"}).status_code, 400)
        self.assertEqual(self.post("landed-cost", {**ok, "vat_pct": "150"}).status_code, 400)
        self.assertEqual(self.post("landed-cost", {**ok, "lines": [{**self.LINE, "customs_duty_pct": "-1"}]}).status_code, 400)
        self.assertEqual(self.post("landed-cost", {**ok, "lines": [{**self.LINE, "weight_kg": "-3"}]}).status_code, 400)
        exp = {"fx_rate": "1000", "unit_cost_irr": "100"}
        self.assertEqual(self.post("export-price", {**exp, "insurance_rate_pct": "1000"}).status_code, 400)
        self.assertEqual(self.post("export-price", {**exp, "margin_pct": "-5"}).status_code, 400)
        self.assertEqual(self.post("export-price", {**exp, "commission_pct": "101"}).status_code, 400)
        conv = {"from_term": "FOB", "to_term": "CIF", "price": "100"}
        self.assertEqual(self.post("incoterm-convert", {**conv, "insurance_rate_pct": "-1"}).status_code, 400)
        self.assertEqual(self.post("incoterm-convert", {**conv, "insurance_rate_pct": "1000"}).status_code, 400)
        self.assertEqual(self.post("lc-dates", {"amount": "1", "lc_amount": "1", "tolerance_pct": "500"}).status_code, 400)

    def test_market_study_with_junk_scores_is_400(self):
        """ثبتِ بازارشناسی با scores=«junk» یا معیارِ ناشناخته ۴۰۰ می‌دهد؛ امتیازِ درست ۲۰۱."""
        c = self.api(self.owner)
        self.assertEqual(c.post(self.url("market/"), {"title": "m", "scores": "junk"}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url("market/"), {"title": "m", "scores": {"nope": 3}}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url("market/"), {"title": "m", "scores": {"demand": 9}}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url("market/"), {"title": "m", "scores": {"demand": 4}}, format="json").status_code, 201)


class LogicalValidationTests(TradeCase):
    """ورودیِ بی‌معنی در نوشتن رد می‌شود."""

    def setUp(self):
        """پروندهٔ صادراتی و کلاینتِ مالک."""
        super().setUp()
        self.deal = self.make_deal("export")
        self.c = self.api(self.owner)

    def test_commitment_amount_must_be_positive(self):
        """تعهدِ ارزی با مبلغِ صفر یا منفی ۴۰۰؛ مبلغِ مثبت ۲۰۱؛ تسویهٔ صفر هم ۴۰۰."""
        for amount in ("0", "-5"):
            r = self.c.post(self.url("commitments/"), {"deal": self.deal.pk, "amount": amount, "currency": "USD"}, format="json")
            self.assertEqual(r.status_code, 400, amount)
        r = self.c.post(self.url("commitments/"), {"deal": self.deal.pk, "amount": "100", "currency": "USD"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.c.post(self.url(f"commitments/{r.json()['id']}/settle/"), {"method": "sell_bank", "amount": "0"}, format="json").status_code, 400)

    def test_line_quantity_and_amounts(self):
        """سطرِ کالا با تعدادِ صفر/منفی یا قیمتِ منفی ۴۰۰؛ مقدارِ مثبت ۲۰۱."""
        url = self.url(f"deals/{self.deal.pk}/lines/")
        self.assertEqual(self.c.post(url, {"qty": "0", "unit_price": "1"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(url, {"qty": "-2", "unit_price": "1"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(url, {"qty": "2", "unit_price": "-1"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(url, {"qty": "2", "unit_price": "1"}, format="json").status_code, 201)

    def test_shipment_dates_order(self):
        """ETA پیش از ETD (و ATA پیش از ATD) ۴۰۰ است؛ ترتیبِ درست ۲۰۱؛ وزنِ منفی ۴۰۰."""
        url = self.url("shipments/")
        self.assertEqual(self.c.post(url, {"deal": self.deal.pk, "etd": "2026-12-10", "eta": "2026-12-01"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(url, {"deal": self.deal.pk, "atd": "2026-12-10", "ata": "2026-12-01"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(url, {"deal": self.deal.pk, "gross_weight_kg": "-1"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(url, {"deal": self.deal.pk, "etd": "2026-12-01", "eta": "2026-12-10"}, format="json").status_code, 201)

    def test_party_needs_a_name_and_product_weights_not_negative(self):
        """طرف بدونِ نامِ فارسی و انگلیسی ۴۰۰؛ کالا با وزنِ خالصِ منفی یا بدونِ نام ۴۰۰."""
        self.assertEqual(self.c.post(self.url("parties/"), {"kind": "buyer"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("parties/"), {"kind": "buyer", "name_en": "ACME"}, format="json").status_code, 201)
        p = Party.objects.get(name_en="ACME")
        self.assertEqual(self.c.patch(self.url(f"parties/{p.pk}/"), {"name_en": ""}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("products/"), {"name_en": "p", "net_weight_kg": "-1"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("products/"), {"net_weight_kg": "1"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("products/"), {"name_en": "p", "net_weight_kg": "1"}, format="json").status_code, 201)

    def test_estimates_and_deal_fields(self):
        """برآوردِ ذخیره‌شده با inputs=«junk» ۴۰۰؛ پیش‌پرداختِ ۱۵۰٪ و نرخِ مرجعِ منفی ۴۰۰."""
        self.assertEqual(self.c.post(self.url("estimates/"), {"kind": "landed", "title": "t", "inputs": "junk"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("estimates/"), {"kind": "landed", "title": "t", "inputs": {"a": 1}, "result": {}}, format="json").status_code, 201)
        self.assertEqual(self.c.patch(self.url(f"deals/{self.deal.pk}/"), {"advance_pct": "150"}, format="json").status_code, 400)
        self.assertEqual(self.c.patch(self.url(f"deals/{self.deal.pk}/"), {"exchange_rate": "-1"}, format="json").status_code, 400)

    def test_tariff_percentages(self):
        """تعرفه با حقوقِ منفی یا عوارضِ منفی ۴۰۰ است."""
        base = {"hs_prefix": "3917"}
        self.assertEqual(self.c.post(self.url("tariffs/"), {**base, "customs_duty_pct": "-5"}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("tariffs/"), {**base, "levies": [{"name": "x", "pct": "-2", "base": "customs_value"}]}, format="json").status_code, 400)
        self.assertEqual(self.c.post(self.url("tariffs/"), {**base, "customs_duty_pct": "5"}, format="json").status_code, 201)


class DeleteProtectionTests(TradeCase):
    """حذفِ طرف/کالای در حالِ استفاده ۴۰۹ است و به غیرفعال‌کردن راهنمایی می‌کند."""

    def test_party_in_use_cannot_be_deleted_but_can_be_deactivated(self):
        """طرفِ دارای پرونده ۴۰۹ با فهرستِ جاهای استفاده؛ پس از غیرفعال‌کردن هم هنوز نمی‌توان حذفش کرد؛ طرفِ بی‌استفاده ۲۰۴."""
        buyer = Party.objects.create(store=self.store, kind="buyer", name_en="Buyer")
        free = Party.objects.create(store=self.store, kind="buyer", name_en="Free")
        deal = self.make_deal("export", party=buyer)
        c = self.api(self.owner)
        r = c.delete(self.url(f"parties/{buyer.pk}/"))
        self.assertEqual(r.status_code, 409, r.content)
        self.assertEqual(r.json()["error"]["code"], "in_use")
        self.assertTrue(any(x["count"] == 1 for x in r.json()["error"]["data"]["used_in"]))
        self.assertEqual(c.patch(self.url(f"parties/{buyer.pk}/"), {"is_active": False}, format="json").status_code, 200)
        self.assertEqual(c.delete(self.url(f"parties/{buyer.pk}/")).status_code, 409)
        deal.refresh_from_db()
        self.assertEqual(deal.party_id, buyer.pk)
        self.assertEqual(c.delete(self.url(f"parties/{free.pk}/")).status_code, 204)

    def test_bank_party_and_product_in_use(self):
        """بانکِ یک پرونده و کالای دارای سطر هم محافظت می‌شوند؛ کالای بی‌استفاده حذف می‌شود."""
        bank = Party.objects.create(store=self.store, kind="bank", name_en="Bank")
        deal = self.make_deal("import", bank=bank)
        prod = TradeProduct.objects.create(store=self.store, name_en="Pipe")
        DealLine.objects.create(deal=deal, product=prod, description_en="Pipe", qty=Decimal("1"), unit_price=Decimal("1"))
        spare = TradeProduct.objects.create(store=self.store, name_en="Spare")
        c = self.api(self.owner)
        self.assertEqual(c.delete(self.url(f"parties/{bank.pk}/")).status_code, 409)
        self.assertEqual(c.delete(self.url(f"products/{prod.pk}/")).status_code, 409)
        self.assertEqual(c.delete(self.url(f"products/{spare.pk}/")).status_code, 204)
        self.assertTrue(Party.objects.filter(pk=bank.pk).exists() and TradeProduct.objects.filter(pk=prod.pk).exists())


class ReadOnlyGetTests(TradeCase):
    """GET روی تنظیمات و داشبورد چیزی نمی‌نویسد، حتی برای بیننده."""

    def test_get_does_not_create_settings_row(self):
        """بدونِ ردیفِ تنظیمات: GET تنظیمات/داشبورد/هشدار/محاسبه ردیف نمی‌سازد؛ PATCH می‌سازد."""
        self.assertFalse(TradeSettings.objects.filter(store=self.store).exists())
        v = self.api(self.viewer)
        for path in ("settings/", "dashboard/", "alerts/", "reports/deals-by-stage/"):
            self.assertEqual(v.get(self.url(path)).status_code, 200, path)
        r = v.post(self.url("calc/landed-cost/"), {"currency": "USD", "fx_rate_pay": "1000", "lines": [{"qty": "1", "unit_price": "1"}]}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(TradeSettings.objects.filter(store=self.store).exists())
        data = self.api(self.owner).get(self.url("settings/")).json()
        self.assertEqual(data["alert_days_ahead"], 7)
        self.assertEqual(self.api(self.owner).patch(self.url("settings/"), {"legal_name_en": "ACME"}, format="json").status_code, 200)
        self.assertTrue(TradeSettings.objects.filter(store=self.store).exists())


class IncotermWarningTests(TradeCase):
    """اینکوترمزِ دریایی‌محض با حملِ هوایی/جاده‌ای هشدار می‌دهد (خطا نیست)."""

    def test_sea_only_rule_with_air_or_road_warns(self):
        """FOB + هوایی ⇒ ۲۰۱ با `warnings`؛ FCA + هوایی ⇒ هشدار ندارد؛ FOB + دریایی ⇒ هشدار ندارد؛ هشدار با ویرایش هم می‌آید."""
        c = self.api(self.owner)
        r = c.post(self.url("deals/"), deal_payload(self, incoterm=self.fob.id, transport_mode="air"), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.json()["warnings"])
        self.assertIn("FOB", r.json()["warnings"][0])
        fca = self.api(self.owner).get(REF + "incoterms/").json()
        fca_id = next(x["id"] for x in fca if x["code"] == "FCA")
        r2 = c.post(self.url("deals/"), deal_payload(self, incoterm=fca_id, transport_mode="air"), format="json")
        self.assertEqual(r2.json()["warnings"], [])
        r3 = c.post(self.url("deals/"), deal_payload(self, incoterm=self.fob.id, transport_mode="sea"), format="json")
        self.assertEqual(r3.json()["warnings"], [])
        r4 = c.patch(self.url(f"deals/{r3.json()['id']}/"), {"transport_mode": "road"}, format="json")
        self.assertTrue(r4.json()["warnings"])


class PdfFixTests(TradeCase):
    """زبانِ «شرایطِ پرداخت» در PDF و شکستنِ کلمهٔ بسیار بلند."""

    def setUp(self):
        """پروندهٔ صادراتی با اعتبارِ اسنادیِ دیداری و یک سطر."""
        super().setUp()
        TradeSettings.objects.create(store=self.store, legal_name_en="Test Trading Co", address_en="Tehran, Iran")
        buyer = Party.objects.create(store=self.store, kind="buyer", name_en="Green Fields LLC", name_fa="گرین فیلدز", country=self.az, city="Baku")
        self.deal = self.make_deal("export", party=buyer, payment_method="lc_sight", named_place="Baku port")
        self.add_line(self.deal, qty="10", unit_price="2", desc="Drip pipe")

    def logical_text(self, lang, **extra):
        """متنِ منطقیِ PDF سندِ پیش‌فاکتور به زبانِ داده‌شده."""
        snap = docs_pdf.make_snapshot(self.deal, "proforma", lang, extra)
        return docs_pdf.render_pdf(snap)[1]

    def test_english_document_has_no_persian_payment_terms(self):
        """سندِ en شرایطِ پرداخت را فقط انگلیسی می‌نویسد؛ سندِ fa فقط فارسی؛ سندِ bi هر دو."""
        en = self.logical_text("en")
        self.assertTrue(any("Documentary letter of credit at sight" in t for t in en), en)
        self.assertFalse([t for t in en if pdfkit.has_arabic(t)], [t for t in en if pdfkit.has_arabic(t)])
        fa = self.logical_text("fa")
        self.assertTrue(any("اعتبار اسنادی دیداری" in t for t in fa))
        self.assertFalse(any("Documentary letter" in t for t in fa))
        bi = " ".join(self.logical_text("bi"))
        self.assertIn("Documentary letter of credit at sight", bi)
        self.assertIn("اعتبار اسنادی دیداری", bi)

    def test_free_text_terms_win_in_english_and_old_snapshot_still_renders(self):
        """متنِ آزادِ شرایط (انگلیسی) در en جای برچسب را می‌گیرد؛ عکسِ لحظه‌ایِ قدیمی بدونِ payment_key هم رندر می‌شود."""
        self.deal.payment_terms_en = "100% advance"
        self.deal.save()
        self.assertTrue(any("100% advance" in t for t in self.logical_text("en")))
        snap = docs_pdf.make_snapshot(self.deal, "proforma", "en", {})
        snap.pop("payment_key")
        snap["payment_terms"] = ""
        pdf, _ = docs_pdf.render_pdf(snap)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_very_long_word_is_wrapped_inside_the_cell(self):
        """کلمه‌ای بدونِ فاصله (۱۶۰ نویسه) به چند خط شکسته می‌شود و هیچ خطی از پهنای مجاز بیرون نمی‌زند؛ هیچ نویسه‌ای گم نمی‌شود."""
        pg = pdfkit.Pdf(title="t").new_page()
        word = "LongWord" * 20
        lines = pg.wrap(word, 8.5, 90)
        self.assertGreater(len(lines), 1)
        self.assertEqual("".join(lines), word)
        font = pg.pdf.regular
        self.assertTrue(all(font.width(pdfkit.shape(x), 8.5) <= 90 for x in lines))
        # ترکیب با متنِ عادی؛ فاصله‌ها حفظ می‌شود
        mixed = pg.wrap("short " + word + " tail", 8.5, 90)
        self.assertEqual("".join(mixed).replace(" ", ""), ("short" + word + "tail"))

    def test_pdf_with_long_description_is_valid(self):
        """پروندهٔ دارای شرحِ ۱۶۰نویسه‌ایِ بی‌فاصله هنوز PDFِ معتبر می‌دهد."""
        self.add_line(self.deal, qty="1", unit_price="1", desc="LongWord" * 20)
        snap = docs_pdf.make_snapshot(self.deal, "commercial_invoice", "en", {})
        pdf, texts = docs_pdf.render_pdf(snap)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertTrue(any("LongWord" in t for t in texts))


class AdminFixTests(TradeCase):
    """ادمین: فیلدِ JSON چپ‌به‌راست نمایش داده می‌شود."""

    def test_json_textarea_is_ltr_and_select_has_min_width(self):
        """صفحهٔ ویرایشِ اینکوترمز textareaِ JSON با جهتِ ltr و منوی «نوعِ حمل» با کمینهٔ پهنا دارد."""
        root = User.objects.create_superuser("trade-root3", password="x")
        self.client.force_login(root)
        r = self.client.get(reverse("admin:trade_incoterm_change", args=[self.fob.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'dir="ltr"')
        self.assertContains(r, "font-family:monospace")
        self.assertContains(r, "min-width:22em")
        self.assertContains(r, "min-height:2.8em")  # ارتفاعِ کافی تا متنِ منو از بالا و پایین بریده نشود


class CourseDepthTests(TradeCase):
    """عمقِ محتوای آموزشی: درس‌های تازه، درس‌های کم‌عمقِ تکمیل‌شده، واژه‌ها و پرسش‌های تازه، و ارتقای ایمنِ محتوای موجود."""

    def words(self, key):
        """شمارِ واژه‌های بدنهٔ یک درس."""
        return len(Lesson.objects.get(key=key).body.split())

    def test_new_lessons_exist_in_order(self):
        """پنج درسِ تازه در جای خود می‌آیند و ترتیبِ درس‌ها در هر فصل پیوسته است."""
        keys = ["l04b-without-card", "l12b-incoterm-choice", "l14b-hidden-costs", "l17b-choose-payment", "l37b-first-deal-checklist"]
        for k in keys:
            self.assertTrue(Lesson.objects.filter(key=k).exists(), k)
        order = list(Lesson.objects.values_list("key", flat=True))
        self.assertEqual(order[order.index("l04-commercial-card") + 1], "l04b-without-card")
        self.assertEqual(order[order.index("l12-eleven-rules") + 1], "l12b-incoterm-choice")
        for m in Lesson.objects.values_list("module_id", flat=True).distinct():
            orders = list(Lesson.objects.filter(module_id=m).values_list("order", flat=True))
            self.assertEqual(orders, list(range(1, len(orders) + 1)))
        self.assertGreaterEqual(Lesson.objects.count(), 51)

    def test_thin_lessons_were_deepened_and_topic_present(self):
        """سه درسِ کم‌عمق دست‌کم ۲۰۰ واژه شدند؛ درسِ «بدونِ کارت» دست‌کم ۳۰۰ واژه دارد و موردهای مرزنشین، ملوان و نمونه را می‌گوید."""
        for k in ("l07-goods-id-permits", "l18-collection", "l32-export-customs"):
            self.assertGreaterEqual(self.words(k), 200, k)
        les = Lesson.objects.get(key="l04b-without-card")
        self.assertGreaterEqual(len(les.body.split()), 300)
        for needle in ("مرزنشین", "ملوان", "نمونه", "پیله‌ور", "موردی"):
            self.assertIn(needle, les.body)
        self.assertTrue(les.changing_facts and all(f["source_url"] and f["checked_on"] for f in les.changing_facts))

    def test_total_words_grew_and_new_terms_and_questions(self):
        """جمعِ واژه‌های درس‌ها از ۷٬۲۷۰ بیشتر شده؛ واژه‌های تازه و پرسش‌های تازهٔ آزمون ثبت شده‌اند."""
        total = sum(len(b.split()) for b in Lesson.objects.values_list("body", flat=True))
        self.assertGreater(total, 10000)
        for k in ("kolbar", "peddler", "border-coop", "non-commercial-goods", "delivery-order", "bank-guarantee"):
            self.assertTrue(GlossaryTerm.objects.filter(key=k).exists(), k)
        from .models_learn import QuizQuestion

        self.assertGreaterEqual(QuizQuestion.objects.count(), 75)

    def test_upgrade_is_idempotent_and_keeps_admin_edits(self):
        """ارتقای محتوا دوباره‌اجراپذیر است؛ متنِ ویرایش‌شدهٔ ادمین بازنویسی نمی‌شود (فقط بخشِ افزوده به انتها می‌چسبد)."""
        first = seed_learn.upgrade_content(_get)
        self.assertEqual(first["extra"]["appended"], 0)
        self.assertEqual(first["course"], {"modules": 0, "lessons": 0, "questions": 0})
        ls = Lesson.objects.get(key="l07-goods-id-permits")
        ls.body = "متنِ ویرایش‌شدهٔ مدیر"
        ls.key_points = ["نکتهٔ مدیر"]
        ls.save()
        again = seed_learn.upgrade_content(_get)
        self.assertEqual(again["extra"]["appended"], 1)
        ls.refresh_from_db()
        self.assertTrue(ls.body.startswith("متنِ ویرایش‌شدهٔ مدیر"))
        self.assertIn("شناسهٔ کالا با کدِ HS چه فرقی دارد", ls.body)
        self.assertEqual(ls.key_points[0], "نکتهٔ مدیر")
        self.assertEqual(seed_learn.upgrade_content(_get)["extra"]["appended"], 0)
