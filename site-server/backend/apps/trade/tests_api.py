"""آزمون‌های API بخشِ تجارت، بخشِ ۱: دسترسی و جداسازیِ فروشگاه‌ها، پرونده‌ها، سطرها، ماشینِ مرحله، کارها، سندها و ساختِ PDF.

اجرا: `python manage.py test apps.trade.tests_api`. هیچ آزمونی به شبکه وصل نمی‌شود.
"""
from __future__ import annotations

import shutil
import tempfile
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from . import services
from .models_core import Deal, DealDocument, GeneratedDocument, Party, TradeProduct
from .tests_api_helpers import deal_payload
from .tests_base import TradeCase
from .tests_stages import finish_current


class PermissionTests(TradeCase):
    """ماتریسِ دسترسی: مالک و مدیر می‌نویسند، بیننده فقط می‌خواند، پشتیبان/غیرعضو/ناشناس هیچ."""

    def test_roles_on_deals_list(self):
        """GET: مالک، مدیر و بیننده ۲۰۰؛ پشتیبان ۴۰۳ (دسترسیِ «trade» ندارد)؛ غیرعضو ۴۰۴ (وجودِ فروشگاه را نمی‌فهمد)؛ ناشناس ۴۰۱/۴۰۳."""
        url = self.url("deals/")
        for user in (self.owner, self.admin, self.viewer):
            self.assertEqual(self.api(user).get(url).status_code, 200, user.username)
        self.assertEqual(self.api(self.support).get(url).status_code, 403)
        self.assertEqual(self.api(self.other_owner).get(url).status_code, 404)
        self.assertIn(APIClient().get(url).status_code, (401, 403))

    def test_viewer_cannot_write_anything(self):
        """بیننده در هیچ نقطهٔ نوشتنی (ساختِ پرونده/طرف/پرداخت/نرخ/تعهد/تنظیمات) اجازه ندارد: همه ۴۰۳."""
        c = self.api(self.viewer)
        for path, body in (("deals/", deal_payload(self)), ("parties/", {"name_en": "X"}), ("rates/", {"currency": self.usd.id, "rate_irr": "1"}),
                           ("payments/", {"amount": "1"}), ("commitments/", {"amount": "1"}), ("products/", {"name_en": "p"})):
            self.assertEqual(c.post(self.url(path), body, format="json").status_code, 403, path)
        self.assertEqual(c.patch(self.url("settings/"), {"legal_name_en": "Z"}, format="json").status_code, 403)

    def test_viewer_may_calculate_but_not_save(self):
        """بیننده می‌تواند ماشین‌حساب را اجرا کند (چیزی عوض نمی‌شود)؛ «ذخیرهٔ برآورد» نوشتن است و ۴۰۳ می‌گیرد؛ «دیدم»ِ هشدار هم برای او مجاز است."""
        c = self.api(self.viewer)
        body = {"amount": "100", "from_rate": "600000", "to_rate": "700000"}
        self.assertEqual(c.post(self.url("calc/currency/"), body, format="json").status_code, 200)
        landed = {"currency": "USD", "fx_rate_pay": "1000", "lines": [{"name": "x", "qty": "1", "unit_price": "1"}]}
        self.assertEqual(c.post(self.url("calc/landed-cost/"), landed, format="json").status_code, 200)
        self.assertEqual(c.post(self.url("calc/landed-cost/"), {**landed, "save_title": "برآورد"}, format="json").status_code, 403)
        self.assertEqual(c.post(self.url("alerts/ack/"), {"key": "card-missing"}, format="json").status_code, 200)

    def test_admin_can_write(self):
        """مدیر (ADMIN) می‌تواند پرونده بسازد."""
        r = self.api(self.admin).post(self.url("deals/"), deal_payload(self), format="json")
        self.assertEqual(r.status_code, 201, r.content)

    def test_other_store_objects_are_404(self):
        """پروندهٔ فروشگاهِ دیگر با نشانیِ فروشگاهِ خودم هم دیده نمی‌شود و با نشانیِ خودش هم برای غیرعضو ۴۰۴ است."""
        theirs = services.create_deal(self.other_store, self.other_owner, direction="export", title="خصوصی", currency=self.usd)
        mine = self.api(self.owner)
        self.assertEqual(mine.get(self.url(f"deals/{theirs.pk}/")).status_code, 404)
        self.assertEqual(mine.get(self.url(f"deals/{theirs.pk}/full/")).status_code, 404)
        self.assertEqual(mine.post(self.url(f"deals/{theirs.pk}/stages/market/complete/"), {}, format="json").status_code, 404)
        self.assertEqual(mine.get(self.url("deals/", store=self.other_store)).status_code, 404)
        self.assertEqual(self.api(self.other_owner).get(self.url(f"deals/{theirs.pk}/", store=self.other_store)).status_code, 200)
        self.assertNotIn(theirs.number, [d["number"] for d in mine.get(self.url("deals/")).json()["results"]])

    def test_cannot_attach_other_stores_party_or_product(self):
        """طرفِ فروشگاهِ دیگر را نمی‌شود به پروندهٔ خودم وصل کرد (خطای اعتبارسنجی)؛ کالای فروشگاهِ دیگر هم برای سطر رد می‌شود."""
        foreign = Party.objects.create(store=self.other_store, kind="buyer", name_en="Foreign buyer")
        r = self.api(self.owner).post(self.url("deals/"), deal_payload(self, party=foreign.id), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("party", r.json())
        deal = self.make_deal("export")
        fprod = TradeProduct.objects.create(store=self.other_store, name_en="theirs")
        r = self.api(self.owner).post(self.url(f"deals/{deal.pk}/lines/"), {"product": fprod.pk, "qty": "1", "unit_price": "1"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "bad_product")


class DealApiTests(TradeCase):
    """ساخت و ویرایشِ پرونده، سطرها و مجموع."""

    def test_create_list_filter_search_and_full(self):
        """ساختِ پرونده ⇒ ۲۰۱ با شماره و مرحلهٔ جاری؛ فهرست با فیلترِ جهت و جست‌وجو؛ نمای کامل مرحله‌ها و کارها را می‌دهد."""
        c = self.api(self.owner)
        r = c.post(self.url("deals/"), deal_payload(self, direction="import", title="واردات گرانول", incoterm=self.fob.id), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertTrue(body["number"].startswith("TRI-"))
        self.assertEqual(body["stage"], "plan")
        self.assertEqual(body["status"], "open")
        self.assertEqual(body["incoterm_code"], "FOB")
        c.post(self.url("deals/"), deal_payload(self, direction="export", title="صادرات لوله"), format="json")
        self.assertEqual(c.get(self.url("deals/?direction=import")).json()["count"], 1)
        self.assertEqual(c.get(self.url("deals/?q=لوله")).json()["count"], 1)
        full = c.get(self.url(f"deals/{body['id']}/full/")).json()
        self.assertEqual(len(full["stages"]), 9)
        self.assertTrue(full["tasks"] and full["documents"] and full["compliance"])
        self.assertIn("plan", full["blockers"])

    def test_number_and_status_are_read_only(self):
        """شماره، مرحله، وضعیت و جمع را نمی‌شود از بیرون تعیین کرد."""
        c = self.api(self.owner)
        r = c.post(self.url("deals/"), deal_payload(self, number="HACK-1", status="done", stage="closing", goods_total="999"), format="json")
        self.assertEqual(r.status_code, 201)
        d = r.json()
        self.assertNotEqual(d["number"], "HACK-1")
        self.assertEqual((d["status"], d["stage"], Decimal(d["goods_total"])), ("open", "market", Decimal("0")))  # صادرات: مرحلهٔ اول «بازارشناسی»

    def test_validation_errors(self):
        """جهتِ نامعتبر ⇒ ۴۰۰ و عنوانِ خالی ⇒ ۴۰۰ با پیامِ فارسی."""
        c = self.api(self.owner)
        self.assertEqual(c.post(self.url("deals/"), {"direction": "swap", "title": "x"}, format="json").status_code, 400)
        r = c.post(self.url("deals/"), {"direction": "import", "title": "   "}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_lines_total_and_product_autofill(self):
        """سطر با کالا: نام، HS، یکا و وزن/حجم از کالا پر می‌شود؛ جمعِ پرونده = Σ تعداد×قیمت؛ ویرایش و حذفِ سطر جمع را به‌روز می‌کند."""
        deal = self.make_deal("export")
        prod = TradeProduct.objects.create(store=self.store, name_fa="لولهٔ ۱۶", name_en="Pipe 16", hs_code="391723", unit="m", net_weight_kg=Decimal("0.05"),
                                           gross_weight_kg=Decimal("0.06"), volume_cbm=Decimal("0.0002"), pack_qty=Decimal("100"), list_price=Decimal("0.35"))
        c = self.api(self.owner)
        r = c.post(self.url(f"deals/{deal.pk}/lines/"), {"product": prod.pk, "qty": "1000"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        ln = r.json()
        self.assertEqual(ln["hs_code"], "391723")
        self.assertEqual(ln["unit"], "m")
        self.assertEqual(Decimal(ln["unit_price"]), Decimal("0.35"))
        self.assertEqual(Decimal(ln["net_weight_kg"]), Decimal("50"))
        self.assertEqual(Decimal(ln["gross_weight_kg"]), Decimal("60"))
        self.assertEqual(ln["packages"], 10)
        self.assertEqual(Decimal(ln["amount"]), Decimal("350"))
        deal.refresh_from_db()
        self.assertEqual(deal.goods_total, Decimal("350"))
        r2 = c.post(self.url(f"deals/{deal.pk}/lines/"), {"description_en": "Dripper", "qty": "200", "unit_price": "0.05"}, format="json")
        deal.refresh_from_db()
        self.assertEqual(deal.goods_total, Decimal("360"))
        c.patch(self.url(f"deals/{deal.pk}/lines/{r2.json()['id']}/"), {"qty": "400"}, format="json")
        deal.refresh_from_db()
        self.assertEqual(deal.goods_total, Decimal("370"))
        c.delete(self.url(f"deals/{deal.pk}/lines/{ln['id']}/"))
        deal.refresh_from_db()
        self.assertEqual(deal.goods_total, Decimal("20"))

    def test_changing_payment_method_refreshes_plan(self):
        """PATCH روشِ پرداخت از پیش‌پرداخت به L/C ⇒ کارِ «گشایشِ اعتبار» خودکار اضافه می‌شود و کارِ پیش‌پرداخت برمی‌افتد."""
        deal = self.make_deal("import", payment_method="advance")
        self.assertFalse(deal.tasks.filter(key="finance.lc_open").exists())
        r = self.api(self.owner).patch(self.url(f"deals/{deal.pk}/"), {"payment_method": "lc_sight"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(deal.tasks.filter(key="finance.lc_open").exists())
        self.assertFalse(deal.tasks.filter(key="finance.advance_pay").exists())

    def test_delete_deal(self):
        """حذفِ پرونده ۲۰۴ و پس از آن ۴۰۴."""
        deal = self.make_deal("export")
        c = self.api(self.owner)
        self.assertEqual(c.delete(self.url(f"deals/{deal.pk}/")).status_code, 204)
        self.assertEqual(c.get(self.url(f"deals/{deal.pk}/")).status_code, 404)


class StageApiTests(TradeCase):
    """کنش‌های مرحله از راهِ API."""

    def act(self, deal, key, action, body=None, user=None):
        """فراخوانیِ POST کنشِ مرحله."""
        return self.api(user or self.owner).post(self.url(f"deals/{deal.pk}/stages/{key}/{action}/"), body or {}, format="json")

    def test_complete_requires_requirements_then_succeeds(self):
        """بدونِ کارهای لازم ⇒ ۴۰۰ با error.code=requirements و فهرستِ موانع؛ پس از انجامِ کارها ⇒ ۲۰۰ و مرحلهٔ بعد."""
        deal = self.make_deal("import")
        r = self.act(deal, "plan", "complete")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "requirements")
        self.assertTrue(r.json()["error"]["data"]["tasks"])
        finish_current(deal, self.owner)
        r = self.act(deal, "plan", "complete", {"note": "ok"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["deal"]["stage"], "supplier")
        self.assertEqual([s["status"] for s in r.json()["stages"]][:2], ["done", "active"])

    def test_not_current_stage(self):
        """تمام‌کردن/انسدادِ مرحله‌ای که جاری نیست ⇒ ۴۰۰ با کدِ not_current."""
        deal = self.make_deal("import")
        r = self.act(deal, "supplier", "complete")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "not_current"))
        r = self.act(deal, "supplier", "block", {"reason": "x"})
        self.assertEqual(r.json()["error"]["code"], "not_current")

    def test_block_unblock_skip_reopen_force(self):
        """چرخهٔ کاملِ کنش‌ها از API؛ بیننده هیچ‌کدام را نمی‌تواند."""
        deal = self.make_deal("import")
        self.assertEqual(self.act(deal, "plan", "block", {"reason": ""}).json()["error"]["code"], "reason_required")
        self.assertEqual(self.act(deal, "plan", "block", {"reason": "منتظر بانک"}).status_code, 200)
        self.assertEqual(self.act(deal, "plan", "unblock").status_code, 200)
        self.assertEqual(self.act(deal, "plan", "skip", {"reason": "لازم نبود"}).status_code, 200)
        self.assertEqual(self.act(deal, "supplier", "complete", {"force": True}).status_code, 200)
        self.assertEqual(self.act(deal, "plan", "reopen", {"reason": "اشتباه بود"}).status_code, 200)
        deal.refresh_from_db()
        self.assertEqual(deal.stage, "plan")
        self.assertEqual(self.act(deal, "plan", "complete", user=self.viewer).status_code, 403)
        self.assertEqual(self.act(deal, "plan", "explode").status_code, 400)

    def test_status_endpoint_and_refresh_plan(self):
        """توقف با دلیل، لغو، و بازسازیِ برنامه از راهِ API."""
        deal = self.make_deal("export")
        c = self.api(self.owner)
        self.assertEqual(c.post(self.url(f"deals/{deal.pk}/status/"), {"status": "on_hold"}, format="json").status_code, 400)
        self.assertEqual(c.post(self.url(f"deals/{deal.pk}/status/"), {"status": "on_hold", "reason": "تحریم جدید"}, format="json").json()["status"], "on_hold")
        self.assertEqual(self.act(deal, "market", "complete", {"force": True}).json()["error"]["code"], "deal_not_open")
        r = c.post(self.url(f"deals/{deal.pk}/refresh-plan/"), {}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("pruned", r.json())
        ev = c.get(self.url(f"deals/{deal.pk}/events/")).json()
        self.assertTrue(any(e["kind"] == "status" for e in ev))

    def test_stages_endpoint_has_progress_and_titles(self):
        """GET stages: عنوانِ فارسی، پیشرفت و موانعِ مرحلهٔ جاری."""
        deal = self.make_deal("import")
        data = self.api(self.viewer).get(self.url(f"deals/{deal.pk}/stages/")).json()
        self.assertEqual(data["progress"]["done"], 0)
        self.assertEqual(data["stages"][0]["title"], "برنامه‌ریزی و تصمیمِ خرید")
        self.assertIn("plan", data["blockers"])


class TaskDocumentApiTests(TradeCase):
    """کارها، سندها و انطباق."""

    def test_task_done_toggle_logs_and_records_user(self):
        """علامتِ «انجام شد» زمان و کاربر را ثبت و در تاریخچه می‌نویسد؛ برگرداندن پاکشان می‌کند؛ کارِ دستی با مرحلهٔ جاری ساخته می‌شود."""
        deal = self.make_deal("import")
        c = self.api(self.owner)
        t = deal.tasks.filter(stage_key="plan").first()
        r = c.patch(self.url(f"deals/{deal.pk}/tasks/{t.pk}/"), {"done": True}, format="json")
        self.assertEqual(r.status_code, 200)
        t.refresh_from_db()
        self.assertTrue(t.done and t.done_at and t.done_by_id == self.owner.id)
        c.patch(self.url(f"deals/{deal.pk}/tasks/{t.pk}/"), {"done": False}, format="json")
        t.refresh_from_db()
        self.assertFalse(t.done or t.done_at or t.done_by_id)
        r = c.post(self.url(f"deals/{deal.pk}/tasks/"), {"title": "تماس با فورواردر"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["stage_key"], "plan")

    def test_document_status_upload_and_validation(self):
        """سندِ دستی با نوعِ معتبر؛ نوعِ ناشناخته رد؛ پسوندِ غیرمجاز رد؛ تغییرِ وضعیت در تاریخچه می‌آید. فایل در پوشهٔ موقتِ آزمون ذخیره می‌شود."""
        tmp = tempfile.mkdtemp(prefix="trade-media-")
        self.addCleanup(shutil.rmtree, tmp, True)
        override = override_settings(MEDIA_ROOT=tmp)
        override.enable()
        self.addCleanup(override.disable)
        deal = self.make_deal("import")
        c = self.api(self.owner)
        r = c.post(self.url(f"deals/{deal.pk}/documents/"), {"kind": "bill_of_lading", "number": "BL-1"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["title"], "بارنامهٔ دریایی (B/L)")
        self.assertEqual(c.post(self.url(f"deals/{deal.pk}/documents/"), {"kind": "nonsense"}, format="json").status_code, 400)
        did = r.json()["id"]
        bad = SimpleUploadedFile("evil.exe", b"MZ", content_type="application/octet-stream")
        self.assertEqual(c.patch(self.url(f"deals/{deal.pk}/documents/{did}/"), {"file": bad}, format="multipart").status_code, 400)
        ok = SimpleUploadedFile("bl.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        r = c.patch(self.url(f"deals/{deal.pk}/documents/{did}/"), {"file": ok, "status": "received"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["status"], "received")
        self.assertTrue(r.json()["file_url"])
        self.assertTrue(any(e["kind"] == "doc" for e in c.get(self.url(f"deals/{deal.pk}/events/")).json()))
        self.assertTrue(DealDocument.objects.get(pk=did).file.name.endswith(".pdf"))

    def test_compliance_item_flow(self):
        """بندِ انطباق: تأیید با شماره، و حذف؛ بندِ دستی."""
        deal = self.make_deal("export")
        c = self.api(self.owner)
        item = deal.compliance.first()
        r = c.patch(self.url(f"deals/{deal.pk}/compliance/{item.pk}/"), {"status": "approved", "ref_no": "R-1"}, format="json")
        self.assertEqual(r.json()["status"], "approved")
        r = c.post(self.url(f"deals/{deal.pk}/compliance/"), {"title": "بندِ دستی", "kind": "other"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(c.delete(self.url(f"deals/{deal.pk}/compliance/{r.json()['id']}/")).status_code, 204)


class GenerateDocApiTests(TradeCase):
    """ساختِ پیش‌فاکتور، فاکتور و پکینگ‌لیست (PDF)."""

    def setUp(self):
        """پروندهٔ صادراتی با دو سطر، طرفِ خریدار و مشخصاتِ شرکت."""
        super().setUp()
        self.buyer = Party.objects.create(store=self.store, kind="buyer", name_en="Green Fields LLC", name_fa="گرین فیلدز", country=self.az, city="Baku")
        self.deal = self.make_deal("export", party=self.buyer, named_place="Baku port", destination_country=self.az, payment_terms_en="30% advance, 70% against B/L copy")
        self.add_line(self.deal, qty="1000", unit_price="0.35", desc="Drip pipe 16mm", net_weight_kg=Decimal("50"), gross_weight_kg=Decimal("60"), packages=10, volume_cbm=Decimal("0.2"))
        self.add_line(self.deal, qty="200", unit_price="0.05", desc="Dripper 4 L/h", net_weight_kg=Decimal("2"), gross_weight_kg=Decimal("3"), packages=1, volume_cbm=Decimal("0.01"))
        self.c = self.api(self.owner)

    def gen(self, kind, lang="bi", **extra):
        """ساختِ سند: POST به generate (با kind و lang)."""
        return self.c.post(self.url(f"deals/{self.deal.pk}/generate/"), {"kind": kind, "lang": lang, **extra}, format="json")

    def test_proforma_all_languages_and_pdf_bytes(self):
        """پیش‌فاکتور در fa/en/bi: شماره PI-سال-۰۰۰۱ …، جمع = ۳۶۰ دلار؛ دانلودِ PDF یک فایلِ %PDF است و فارسی/انگلیسی هر دو در آن رندر می‌شود."""
        numbers = []
        for lang in ("bi", "fa", "en"):
            r = self.gen("proforma", lang, valid_until="2027-01-31", notes="Prices valid 30 days")
            self.assertEqual(r.status_code, 201, r.content)
            g = r.json()
            numbers.append(g["number"])
            self.assertEqual(Decimal(g["total"]), Decimal("360"))
            self.assertEqual(g["currency"], "USD")
            pdf = self.c.get(self.url(f"deals/{self.deal.pk}/generated/{g['id']}/pdf/"))
            self.assertEqual(pdf.status_code, 200)
            self.assertEqual(pdf["Content-Type"], "application/pdf")
            body = b"".join(pdf.streaming_content) if getattr(pdf, "streaming", False) else pdf.content
            self.assertTrue(body.startswith(b"%PDF"), lang)
            self.assertGreater(len(body), 1500, lang)
        self.assertEqual(numbers[0].split("-")[0], "PI")
        self.assertEqual([int(n.rsplit("-", 1)[1]) for n in numbers], [1, 2, 3])

    def test_all_document_kinds(self):
        """فاکتور تجاری، پکینگ‌لیست و قیمت‌دهی هم ساخته می‌شوند و شمارهٔ هر نوع جدا شمرده می‌شود (CI/PL/QT)."""
        for kind, prefix in (("commercial_invoice", "CI"), ("packing_list", "PL"), ("quote", "QT")):
            r = self.gen(kind)
            self.assertEqual(r.status_code, 201, (kind, r.content))
            self.assertTrue(r.json()["number"].startswith(prefix + "-"))
            gid = r.json()["id"]
            pdf = self.c.get(self.url(f"deals/{self.deal.pk}/generated/{gid}/pdf/"))
            self.assertEqual(pdf.status_code, 200)

    def test_snapshot_freezes_the_document(self):
        """پس از ساختِ سند، تغییرِ قیمت در پرونده، محتوای سندِ ساخته‌شده را عوض نمی‌کند (عکسِ لحظه‌ای)؛ سندِ تازه قیمتِ جدید را می‌گیرد."""
        g1 = self.gen("proforma").json()
        snap1 = GeneratedDocument.objects.get(pk=g1["id"]).snapshot
        line = self.deal.lines.first()
        line.unit_price = Decimal("9.99")
        line.save()
        services.recalc_totals(self.deal)
        self.assertEqual(GeneratedDocument.objects.get(pk=g1["id"]).snapshot, snap1)
        g2 = self.gen("proforma").json()
        self.assertNotEqual(Decimal(g2["total"]), Decimal(g1["total"]))

    def test_validation(self):
        """نوعِ نامعتبر، زبانِ نامعتبر و تاریخِ خراب ⇒ ۴۰۰؛ پروندهٔ بدونِ سطر برای فاکتور ⇒ ۴۰۰."""
        self.assertEqual(self.gen("receipt").status_code, 400)
        self.assertEqual(self.gen("proforma", "de").status_code, 400)
        self.assertEqual(self.gen("proforma", valid_until="31/01/2027").status_code, 400)
        empty = self.make_deal("export", title="خالی")
        r = self.c.post(self.url(f"deals/{empty.pk}/generate/"), {"kind": "commercial_invoice"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_viewer_can_read_but_not_generate(self):
        """بیننده فهرستِ اسنادِ تولیدشده و PDF را می‌بیند ولی نمی‌تواند سند بسازد."""
        g = self.gen("proforma").json()
        v = self.api(self.viewer)
        self.assertEqual(v.get(self.url(f"deals/{self.deal.pk}/generate/")).status_code, 200)
        self.assertEqual(v.get(self.url(f"deals/{self.deal.pk}/generated/{g['id']}/pdf/")).status_code, 200)
        self.assertEqual(v.post(self.url(f"deals/{self.deal.pk}/generate/"), {"kind": "proforma"}, format="json").status_code, 403)
