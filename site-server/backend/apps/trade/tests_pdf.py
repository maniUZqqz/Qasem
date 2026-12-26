"""آزمونِ ساختِ PDFِ اسنادِ تجاری (پیش‌فاکتور، فاکتور، پکینگ‌لیست، قیمت‌دهی) در سه زبانِ fa / en / bi.

بدونِ شبکه و بدونِ ابزارِ بیرونی: PDF با `pdfkit` (پایتونِ خالص + فونتِ وزیرمتن) ساخته می‌شود و اینجا ساختارِ فایل،
تعدادِ صفحه‌ها، فونتِ جاسازی‌شده، رشته‌های منطقیِ نوشته‌شده و صفحه‌بندیِ جدولِ بلند بررسی می‌شود.
"""
from __future__ import annotations

import re
from decimal import Decimal

from django.test import SimpleTestCase

from . import docs_pdf, pdfkit, services
from .models_core import Party
from .tests_base import TradeCase


def page_count(pdf: bytes) -> int:
    """تعدادِ صفحه‌های یک PDF را از شیءِ `/Pages` می‌خواند."""
    m = re.search(rb"/Type /Pages /Kids \[[^\]]*\] /Count (\d+)", pdf)
    assert m, "شیءِ Pages پیدا نشد"
    return int(m.group(1))


class PdfKitTests(SimpleTestCase):
    """لایهٔ پایینِ PDF: ساختارِ فایل، فونت، شکل‌دهیِ حروفِ عربی."""

    def make(self, text: str = "سلام Hello 123") -> bytes:
        """یک PDF یک‌صفحه‌ای با یک خط متن می‌سازد."""
        pdf = pdfkit.Pdf(title="آزمون", author="NM", subject="test")
        pg = pdf.new_page()
        pg.text(100, 100, text, 12)
        return pdf.save()

    def test_structure_header_trailer_and_xref(self):
        """سرایند %PDF-1.5، پایانِ %%EOF، جدولِ xref و اشاره‌گرِ startxref درست‌اند و تعدادِ صفحه ۱ است."""
        data = self.make()
        self.assertTrue(data.startswith(b"%PDF-1.5"))
        self.assertTrue(data.rstrip().endswith(b"%%EOF"))
        self.assertEqual(page_count(data), 1)
        start = int(re.search(rb"startxref\n(\d+)\n%%EOF", data).group(1))
        self.assertEqual(data[start:start + 4], b"xref")
        # هر ورودیِ xref باید به «N 0 obj» اشاره کند
        n = int(re.search(rb"xref\n0 (\d+)\n", data).group(1))
        rows = re.findall(rb"(\d{10}) 00000 n ", data[start:])
        self.assertEqual(len(rows), n - 1)
        for i, off in enumerate(rows, 1):
            self.assertEqual(data[int(off):int(off) + len(f"{i} 0 obj".encode())], f"{i} 0 obj".encode(), i)

    def test_font_is_embedded_and_unicode_map_present(self):
        """فونتِ وزیرمتن جاسازی می‌شود (FontFile2) و نقشهٔ ToUnicode برای جست‌وجو/کپیِ متن وجود دارد."""
        data = self.make()
        self.assertIn(b"/FontFile2", data)
        self.assertIn(b"Vazirmatn", data)
        self.assertIn(b"/ToUnicode", data)
        self.assertIn(b"/Identity-H", data)

    def test_has_arabic_and_shape(self):
        """تشخیصِ حروفِ فارسی/عربی و شکل‌دهی: متنِ لاتین دست‌نخورده، متنِ فارسی به شکل‌های ارائه تبدیل می‌شود."""
        self.assertTrue(pdfkit.has_arabic("سلام"))
        self.assertFalse(pdfkit.has_arabic("Hello 123"))
        self.assertEqual(pdfkit.shape("Hello"), "Hello")
        self.assertNotEqual(pdfkit.shape("سلام"), "سلام")

    def test_empty_document_still_valid(self):
        """سندِ بی‌صفحه هم یک فایلِ ساختاریافته می‌دهد (Count صفر)."""
        data = pdfkit.Pdf(title="x").save()
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertEqual(page_count(data), 0)


class DocumentPdfTests(TradeCase):
    """اسنادِ تجاریِ ساخته‌شده از پرونده: همهٔ نوع‌ها و زبان‌ها، محتوا، صفحه‌بندی."""

    def setUp(self):
        """پروندهٔ صادراتیِ دوسطری با طرفِ خریدار."""
        super().setUp()
        self.buyer = Party.objects.create(store=self.store, kind="buyer", name_en="Green Fields LLC", name_fa="گرین فیلدز", country=self.az, city="Baku", address="12 Neftchilar Ave")
        self.deal = self.make_deal("export", party=self.buyer, named_place="Baku port", destination_country=self.az, transport_mode="sea",
                                   port_loading="Bandar Abbas", port_discharge="Baku", payment_terms_en="30% advance, 70% against B/L copy")
        self.add_line(self.deal, qty="1000", unit_price="0.35", desc="Drip pipe 16mm", net_weight_kg=Decimal("50"), gross_weight_kg=Decimal("60"), packages=10, package_type="carton", volume_cbm=Decimal("0.2"))
        self.add_line(self.deal, qty="200", unit_price="0.05", desc="Dripper 4 L/h", net_weight_kg=Decimal("2"), gross_weight_kg=Decimal("3"), packages=1, package_type="bag", volume_cbm=Decimal("0.01"))

    def render(self, kind: str, lang: str, **extras):
        """عکسِ لحظه‌ای + PDF؛ خروجی: (snapshot، بایت‌ها، لاگِ متن)."""
        snap = docs_pdf.make_snapshot(self.deal, kind, lang, extras)
        data, log = docs_pdf.render_pdf(snap)
        return snap, data, log

    def test_every_kind_in_every_language_is_a_valid_pdf(self):
        """۴ نوع سند × ۳ زبان = ۱۲ PDF؛ همه %PDF…%%EOF با فونتِ جاسازی‌شده و دست‌کم یک صفحه."""
        for kind in docs_pdf.KINDS:
            for lang in ("fa", "en", "bi"):
                snap, data, log = self.render(kind, lang)
                tag = (kind, lang)
                self.assertTrue(data.startswith(b"%PDF-1.5"), tag)
                self.assertTrue(data.rstrip().endswith(b"%%EOF"), tag)
                self.assertGreaterEqual(page_count(data), 1, tag)
                self.assertIn(b"/FontFile2", data, tag)
                self.assertTrue(log, tag)

    def test_a_priced_document_without_any_price_is_refused(self):
        """پیش‌فاکتور، فاکتور و قیمت‌دهیِ بی‌قیمت (جمعِ صفر) ساخته نمی‌شود؛ پکینگ‌لیست مبلغ ندارد و مجاز است."""
        self.deal.lines.update(unit_price=0)
        for kind in ("proforma", "commercial_invoice", "quote"):
            with self.assertRaises(services.TradeError) as cm:
                docs_pdf.make_snapshot(self.deal, kind, "bi")
            self.assertEqual(cm.exception.code, "no_price")
        docs_pdf.make_snapshot(self.deal, "packing_list", "bi")

    def test_proforma_text_contents(self):
        """متنِ منطقیِ پیش‌فاکتورِ دوزبانه شامل عنوان، نامِ طرف‌ها، کدِ HS، جمعِ ۳۶۰ و اینکوترمز است."""
        snap, data, log = self.render("proforma", "bi", valid_until="2027-01-31")
        text = "\n".join(log)
        self.assertEqual(Decimal(snap["total"]), Decimal("360"))
        for needle in ("PROFORMA INVOICE", "Green Fields LLC", "3917", "CFR", "Drip pipe 16mm"):
            self.assertIn(needle, text, needle)
        self.assertIn("پیش‌فاکتور", text)

    def test_english_document_has_no_persian_title_and_persian_has_no_english_title(self):
        """سندِ en عنوانِ فارسی ندارد؛ سندِ fa عنوانِ انگلیسی ندارد؛ bi هر دو را دارد."""
        _, _, log_en = self.render("commercial_invoice", "en")
        _, _, log_fa = self.render("commercial_invoice", "fa")
        _, _, log_bi = self.render("commercial_invoice", "bi")
        en, fa, bi = "\n".join(log_en), "\n".join(log_fa), "\n".join(log_bi)
        self.assertIn("COMMERCIAL INVOICE", en)
        self.assertNotIn("فاکتورِ تجاری", en)
        self.assertIn("فاکتورِ تجاری", fa)
        self.assertNotIn("COMMERCIAL INVOICE", fa)
        self.assertIn("COMMERCIAL INVOICE", bi)
        self.assertIn("فاکتورِ تجاری", bi)

    def test_packing_list_shows_weights_and_package_totals(self):
        """پکینگ‌لیست: جمعِ وزنِ خالص ۵۲، ناخالص ۶۳، حجم ۰٫۲۱ و بسته ۱۱ در متن می‌آید؛ ستونِ قیمت ندارد."""
        snap, data, log = self.render("packing_list", "en")
        text = "\n".join(log)
        self.assertIn("PACKING LIST", text)
        self.assertIn("52.00", text)
        self.assertIn("63.00", text)
        self.assertIn("0.210", text)
        self.assertIn("11", text)
        self.assertNotIn("Unit price", text)

    def test_quote_for_import_is_a_request_for_quotation(self):
        """قیمت‌دهیِ پروندهٔ وارداتی «درخواستِ قیمت» (RFQ) می‌شود و ستونِ قیمت ندارد."""
        deal = self.make_deal("import", party=self.buyer)
        self.add_line(deal, qty="10", unit_price="1", desc="Pump")
        snap = docs_pdf.make_snapshot(deal, "quote", "en", {})
        self.assertTrue(snap["rfq"])
        data, log = docs_pdf.render_pdf(snap)
        text = "\n".join(log)
        self.assertIn("REQUEST FOR QUOTATION", text)
        self.assertNotIn("Unit price", text)

    def test_charges_discount_and_total(self):
        """کرایه، بیمه و تخفیف در جمعِ کل اثر می‌کنند: ۳۶۰ + ۴۰ + ۵ − ۱۰ = ۳۹۵."""
        snap, _, log = self.render("commercial_invoice", "en", freight="40", insurance="5", discount="10")
        self.assertEqual(Decimal(snap["goods_total"]), Decimal("360"))
        self.assertEqual(Decimal(snap["total"]), Decimal("395"))
        self.assertIn("Freight", "\n".join(log))

    def test_long_table_paginates(self):
        """۱۲۰ سطرِ کالا به چند صفحه می‌رود؛ سرایندِ جدول در هر صفحهٔ دارای سطر تکرار می‌شود و آخرین سطر گم نمی‌شود."""
        for i in range(120):
            self.add_line(self.deal, qty="1", unit_price="1", desc=f"Item number {i:03d}")
        snap, data, log = self.render("commercial_invoice", "en")
        pages = page_count(data)
        self.assertGreaterEqual(pages, 3, pages)
        text = "\n".join(log)
        self.assertIn("Item number 119", text)
        heads = text.count("Description of goods")
        self.assertGreaterEqual(heads, 3)
        self.assertLessEqual(heads, pages)

    def test_missing_lines_and_bad_arguments(self):
        """بی‌سطر ⇐ no_lines؛ نوعِ نامعتبر ⇐ bad_kind؛ زبانِ نامعتبر ⇐ bad_lang؛ پکینگ‌لیستِ بی‌ارز مجاز است."""
        empty = self.make_deal("export", party=self.buyer)
        with self.assertRaises(services.TradeError) as cm:
            docs_pdf.make_snapshot(empty, "proforma", "bi")
        self.assertEqual(cm.exception.code, "no_lines")
        with self.assertRaises(services.TradeError) as cm:
            docs_pdf.make_snapshot(self.deal, "receipt", "bi")
        self.assertEqual(cm.exception.code, "bad_kind")
        with self.assertRaises(services.TradeError) as cm:
            docs_pdf.make_snapshot(self.deal, "proforma", "de")
        self.assertEqual(cm.exception.code, "bad_lang")
        self.deal.currency = None
        self.deal.save()
        with self.assertRaises(services.TradeError) as cm:
            docs_pdf.make_snapshot(self.deal, "proforma", "en")
        self.assertEqual(cm.exception.code, "no_currency")
        docs_pdf.make_snapshot(self.deal, "packing_list", "en")

    def test_snapshot_is_json_serialisable(self):
        """عکسِ لحظه‌ای کاملاً JSON‌پذیر است (Decimal و تاریخ رشته می‌شوند) تا در GeneratedDocument ذخیره شود."""
        import json

        snap = docs_pdf.make_snapshot(self.deal, "proforma", "bi", {"valid_until": "2027-01-31"})
        json.dumps(snap)
        data, _ = docs_pdf.render_pdf(json.loads(json.dumps(snap)))
        self.assertTrue(data.startswith(b"%PDF"))


class MarketDocumentTests(TradeCase):
    """سندی که به دستِ مشتری می‌رسد: لوگو و تلفن دارد، رقم‌ها فارسی و ستون‌ها هم‌راستاست (۱۴۰۵/۱۰/۰۵، پیش‌فاکتورِ واقعیِ اباوان)."""

    def setUp(self):
        """یک پروندهٔ صادرات با یک کالا و فروشگاهی که فقط تلفن و نامِ فارسی دارد (تنظیماتِ تجارت خالی)."""
        super().setUp()
        self.deal = self.make_deal("export")
        self.add_line(self.deal, qty="9", unit_price="1", desc="Sprinkler")
        type(self.deal.store).objects.filter(pk=self.deal.store_id).update(contact={"phone": "09120000000"}, brand_name_fa="نمونه")
        self.deal.refresh_from_db()
        self.deal.store.refresh_from_db()

    def snap(self, lang="fa", **over):
        """عکسِ لحظه‌ای با چند مقدارِ عوض‌شده."""
        return {**docs_pdf.make_snapshot(self.deal, "proforma", lang), **over}

    def test_store_contact_fills_what_the_trade_settings_leave_empty(self):
        """نامِ فارسی و تلفن از خودِ فروشگاه می‌آید و در سربرگ و جعبهٔ فروشنده چاپ می‌شود."""
        s = self.snap()
        if not s["seller"]["phone"]:
            self.fail("سند بی راهِ تماس است")
        _, log = docs_pdf.render_pdf(s)
        self.assertIn(docs_pdf.phone_text(s["seller"]["phone"], "fa"), "\n".join(log))
        self.assertIn(s["seller"]["name_fa"], log)

    def test_persian_document_has_no_latin_row_number_and_no_empty_column(self):
        """شمارهٔ ردیف فارسی است و ستونِ «کدِ HS» وقتی هیچ کالایی کد ندارد چاپ نمی‌شود."""
        s = self.snap()
        for l in s["lines"]:
            l["hs"] = ""
        _, log = docs_pdf.render_pdf(s)
        self.assertNotIn("1", log)
        self.assertIn("۱", log)
        self.assertNotIn("کدِ HS", log)
        s["lines"][0]["hs"] = "8424"
        self.assertIn("کدِ HS", docs_pdf.render_pdf(s)[1])

    def test_rial_has_no_decimals_and_is_written_in_words_with_toman(self):
        """مبلغِ ریالی بی اعشار است و به حروف، همراهِ تومان، نوشته می‌شود."""
        s = self.snap(currency="IRR", currency_fa="ریالِ ایران", decimals=0, total="12500000", goods_total="12500000")
        text = "\n".join(docs_pdf.render_pdf(s)[1])
        self.assertIn("۱۲٬۵۰۰٬۰۰۰ ریال", text)
        self.assertNotIn("٫۰۰", text.split("جمعِ کل")[1].split("شرایط")[0])
        self.assertIn("دوازده میلیون و پانصد هزار ریال (یک میلیون و دویست و پنجاه هزار تومان)", text)

    def test_words_are_left_out_when_the_amount_has_a_fraction(self):
        """مبلغِ اعشاری به حروف نوشته نمی‌شود (اشتباه بهتر از ننوشتن نیست)؛ دلارِ صحیح نوشته می‌شود."""
        self.assertEqual(docs_pdf.amount_words("10.5", "USD", "دلارِ آمریکا"), "")
        self.assertEqual(docs_pdf.amount_words("9", "USD", "دلارِ آمریکا"), "نه دلارِ آمریکا")
        self.assertEqual(docs_pdf.amount_words("0", "USD", "دلارِ آمریکا"), "")

    def test_phone_and_unit_speak_the_language_of_the_document(self):
        """خریدارِ خارجی «+98» و «pcs» می‌بیند؛ سندِ فارسی رقمِ فارسی و «عدد» دارد؛ شمارهٔ ناشناخته دست نمی‌خورد."""
        for raw in ("09120000000", "+98 912 000 0000", "۰۹۱۲۰۰۰۰۰۰۰", "00989120000000"):
            self.assertEqual(docs_pdf.phone_text(raw, "bi"), "+98 912 000 0000", raw)
            self.assertEqual(docs_pdf.phone_text(raw, "fa"), "۰۹۱۲ ۰۰۰ ۰۰۰۰", raw)
        self.assertEqual(docs_pdf.phone_text("02112345678", "en"), "+98 21 1234 5678")
        for odd in ("+971 4 123 4567", "021-1234 ext 5", ""):
            self.assertEqual(docs_pdf.phone_text(odd, "en"), odd)
        for lang, word, other in (("en", "pcs", "عدد"), ("bi", "pcs", "عدد"), ("fa", "عدد", "pcs")):
            s = self.snap(lang)
            s["lines"][0]["unit"] = "عدد"
            log = docs_pdf.render_pdf(s)[1]
            self.assertIn(word, log, lang)
            self.assertNotIn(other, log, lang)

    def test_packing_list_never_prints_a_zero_weight(self):
        """وزنی که وارد نشده خالی چاپ می‌شود؛ وزنِ واقعی با جمعش می‌آید."""
        s = docs_pdf.make_snapshot(self.deal, "packing_list", "en")
        for l in s["lines"]:
            l.update(net="0", gross="0", volume="0")
        log = docs_pdf.render_pdf(s)[1]
        self.assertFalse([t for t in log if t.startswith("0.0")], log)
        s["lines"][0]["net"] = "12.5"
        self.assertEqual(docs_pdf.render_pdf(s)[1].count("12.50"), 2)

    def test_logo_is_embedded_once_and_a_missing_file_does_not_stop_the_document(self):
        """لوگو یک بار در فایل می‌نشیند؛ فایلِ گم‌شده فقط سندِ بی‌لوگو می‌دهد."""
        from unittest import mock

        from PIL import Image

        s = self.snap()
        with mock.patch.object(docs_pdf, "_logo", return_value=Image.new("RGBA", (300, 120), (10, 120, 60, 255))):
            data, _ = docs_pdf.render_pdf(s)
        self.assertEqual(data.count(b"/Subtype /Image"), 1)
        self.assertIn(b"/XObject << /Im1 ", data)
        s["seller"]["logo"] = "stores/logos/not-there.png"
        data, _ = docs_pdf.render_pdf(s)
        self.assertNotIn(b"/Subtype /Image", data)
        self.assertTrue(data.startswith(b"%PDF"))

    def test_column_titles_sit_over_their_numbers(self):
        """لبهٔ عنوانِ «مبلغ» و لبهٔ عددِ زیرش یکی است."""
        d = docs_pdf._Doc(self.snap())
        seen = {}
        real = d.page.text

        def text(x, y, s, *a, align="l", **k):
            """جای هر متن را ثبت می‌کند."""
            seen[s] = (round(x, 1), align)
            return real(x, y, s, *a, align=align, **k)

        d.page.text = text
        d.y = 100
        d.table([("desc", 30, "t"), ("amount", 14, "n")], [["کالا", "۹٫۰۰"]])
        self.assertEqual(seen["مبلغ"], seen["۹٫۰۰"])
        self.assertEqual(seen["شرحِ کالا"], seen["کالا"])
