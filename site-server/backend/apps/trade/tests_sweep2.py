"""آزمون‌های «sweep2»: باقی‌ماندهٔ بازبینیِ trade2 — حالتِ خالیِ L/C، بهترین نمرهٔ آزمون، اکسلِ شمسی، تاریخِ برنامه‌ایِ مسیرِ محموله،
هم‌گامیِ وضعیت با خطِ زمانی، رقمِ فارسی در جمله‌های سرور و برچسبِ فارسیِ همهٔ وضعیت‌ها.

هر آزمون یک رفتارِ مشخص را می‌سنجد و به شبکه یا سرویسِ بیرونی وصل نمی‌شود.
"""
from __future__ import annotations

import datetime as dt
import io
import re
import zipfile
from decimal import Decimal

from django.test import SimpleTestCase
from django.utils import timezone

from . import services, xlsx
from .models_core import Shipment
from .models_learn import Course, Module, QuizAttempt
from .tests_base import TradeCase

#: رقمِ لاتین
LATIN = re.compile(r"[0-9]")


def days(n: int) -> str:
    """تاریخِ ISO «n روز از امروز» (n منفی ⇒ گذشته)."""
    return (timezone.localdate() + dt.timedelta(days=n)).isoformat()


def sheet_texts(content: bytes) -> list[str]:
    """همهٔ متن‌های سلول‌های یک فایلِ xlsx (همهٔ برگه‌ها) را برمی‌گرداند. ورودی: بایت‌های xlsx؛ خروجی: فهرستِ رشته."""
    z = zipfile.ZipFile(io.BytesIO(content))
    out: list[str] = []
    for name in z.namelist():
        if name.startswith("xl/worksheets/"):
            out += re.findall(r"<t[^>]*>([^<]*)</t>", z.read(name).decode("utf-8"))
    return out


class FaDigitsTests(SimpleTestCase):
    """`services.fa_digits` و `services.fa_amount`: رقم و مبلغ در جمله‌های فارسی."""

    def test_fa_digits(self):
        """رقمِ لاتین ⇒ فارسی؛ حروف و علامت‌ها دست‌نخورده."""
        self.assertEqual(services.fa_digits(12), "۱۲")
        self.assertEqual(services.fa_digits("SH-2/05"), "SH-۲/۰۵")

    def test_fa_amount_groups_and_trims(self):
        """مبلغ با جداکنندهٔ هزارگان، بی‌صفرِ انتهایی و با رقمِ فارسی؛ ورودیِ نامعتبر بی‌خطا."""
        self.assertEqual(services.fa_amount(Decimal("5000.0000")), "۵٬۰۰۰")
        self.assertEqual(services.fa_amount("1234567.50"), "۱٬۲۳۴٬۵۶۷٫۵")
        self.assertEqual(services.fa_amount(Decimal("0")), "۰")
        self.assertEqual(services.fa_amount("-1200"), "-۱٬۲۰۰")
        self.assertEqual(services.fa_amount("abc1"), "abc۱")


class PdfShapeBidiTests(SimpleTestCase):
    """`pdfkit.shape` برای متنِ مخلوطِ فارسی/انگلیسیِ شرایطِ پرداخت در سندِ چپ‌به‌راست (en/bi)."""

    def test_persian_run_inside_english_keeps_neighbours_in_place(self):
        """«30% advance (پیش‌پرداخت ۳۰٪), 70% against B/L»: پرانتز، ویرگول و «70%» بیرونِ ران فارسی می‌مانند و به درونش نمی‌روند."""
        from . import pdfkit

        out = pdfkit.shape("30% advance (پیش‌پرداخت ۳۰٪), 70% against B/L", rtl=False)
        self.assertTrue(out.startswith("30% advance ("), out)
        self.assertTrue(out.endswith("), 70% against B/L"), out)
        self.assertNotIn("(70", out)

    def test_plain_english_and_pure_persian_unchanged(self):
        """متنِ انگلیسی دست‌نخورده؛ متنِ فارسیِ خالص در سندِ فارسی همان خروجیِ پیشین (راست‌به‌چپ) را می‌دهد؛ L/C دوزبانه هنوز درست است."""
        from . import pdfkit

        self.assertEqual(pdfkit.shape("30% advance, 70% against B/L", rtl=False), "30% advance, 70% against B/L")
        fa = "پرداخت نقدی هنگام تحویل"
        from bidi.algorithm import get_display
        import arabic_reshaper

        self.assertEqual(pdfkit.shape(fa, rtl=True), get_display(arabic_reshaper.reshape(fa), base_dir="R"))
        self.assertTrue(pdfkit.has_arabic(pdfkit.shape(fa, rtl=True)))
        lc = pdfkit.shape("Documentary letter of credit (L/C) — اعتبار اسنادی (L/C at sight)", rtl=False)
        self.assertTrue(lc.startswith("Documentary letter of credit (L/C) — "), lc)
        self.assertTrue(lc.endswith(" (L/C at sight)"), lc)

    def test_leading_persian_percent_stays_with_its_word(self):
        """«۳۰٪ پیش‌پرداخت, then 70%»: ارقامِ فارسیِ ابتدای عبارت جزوِ همان ران‌اند و ویرگولِ بعدش بیرون می‌ماند."""
        from . import pdfkit

        out = pdfkit.shape("۳۰٪ پیش‌پرداخت, then 70% against B/L", rtl=False)
        self.assertTrue(out.endswith(", then 70% against B/L"), out)
        self.assertIn("۳۰", out)


class XlsxJalaliTests(SimpleTestCase):
    """تاریخِ سلول‌های اکسل شمسی (متن با رقمِ فارسی) است، نه سریالِ میلادی."""

    def test_date_cell_is_jalali_text(self):
        """۲۰۲۶-۱۲-۰۶ میلادی ⇒ «۱۴۰۵/۰۹/۱۵»؛ datetime و رشتهٔ ISO هم همین‌طور؛ متنِ آزادِ دارای تاریخ تغییر نمی‌کند."""
        data = xlsx.build_xlsx([{"name": "t", "headers": ["d"], "rows": [[dt.date(2026, 12, 6)], [dt.datetime(2026, 12, 6, 13, 5)], ["2026-12-06"], ["سررسید 2026-12-06 است"]]}])
        texts = sheet_texts(data)
        self.assertEqual(texts.count("۱۴۰۵/۰۹/۱۵"), 3)
        self.assertIn("سررسید 2026-12-06 است", texts)
        z = zipfile.ZipFile(io.BytesIO(data))
        sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertNotIn("<v>46", sheet)  # هیچ سریالِ تاریخِ میلادی (۴۶۰۰۰ به بالا) نماند

    def test_impossible_iso_string_stays_text(self):
        """«2026-13-45» تاریخِ ممکن نیست و همان‌طور که هست نوشته می‌شود (بی‌خطا)."""
        texts = sheet_texts(xlsx.build_xlsx([{"name": "t", "headers": [], "rows": [["2026-13-45"]]}]))
        self.assertEqual(texts, ["2026-13-45"])


class SweepApiTests(TradeCase):
    """رفتارهای API: L/C خالی، نمرهٔ آزمون، خروجیِ اکسل، خطِ زمانیِ محموله، جملهٔ هشدارها و برچسبِ وضعیت‌ها."""

    def test_lc_for_deal_without_lc_is_empty_200(self):
        """پروندهٔ بی‌اعتبار ⇒ ۲۰۰ با `lc: null` (نه ۴۰۴)؛ پروندهٔ ناموجود همچنان ۴۰۴؛ پس از ساخت، همان نشانی اعتبار را می‌دهد."""
        deal = self.make_deal("export", payment_method="lc_sight")
        c = self.api(self.owner)
        r = c.get(self.url(f"deals/{deal.pk}/lc/"))
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json(), {"lc": None, "check": None, "shipment_date_used": None})
        self.assertEqual(c.get(self.url("deals/999999/lc/")).status_code, 404)
        self.assertEqual(c.post(self.url(f"deals/{deal.pk}/lc/"), {"lc_number": "L1", "expiry_date": days(40)}, format="json").status_code, 201)
        self.assertEqual(c.get(self.url(f"deals/{deal.pk}/lc/")).json()["lc"]["lc_number"], "L1")

    def test_course_quiz_best_is_an_object_with_pct(self):
        """`quiz_best` شیء با `correct/total/pct/passed` است و بهترین بر پایهٔ درصد می‌آید؛ فصلِ بی‌آزمون ⇒ null."""
        course = Course.objects.first()
        if course is None:
            self.skipTest("دورهٔ آموزشی در پایگاهِ آزمون نیست")
        mod = Module.objects.filter(course=course, quiz__isnull=False).first()
        if mod is None:
            self.skipTest("فصلی با آزمون نیست")
        quiz = mod.quiz
        QuizAttempt.objects.create(user=self.owner, quiz=quiz, answers=[], correct=1, total=5, passed=False)
        QuizAttempt.objects.create(user=self.owner, quiz=quiz, answers=[], correct=4, total=5, passed=True)
        QuizAttempt.objects.create(user=self.owner, quiz=quiz, answers=[], correct=2, total=5, passed=False)
        mods = {m["key"]: m for m in self.api(self.owner).get("/api/v1/trade/learn/course/").json()["modules"]}
        best = mods[mod.key]["quiz_best"]
        self.assertEqual(best, {"correct": 4, "total": 5, "pct": 80, "passed": True})
        other = [m for m in mods.values() if m["key"] != mod.key and not m["has_quiz"]]
        if other:
            self.assertIsNone(other[0]["quiz_best"])

    def test_excel_dates_are_jalali_text(self):
        """اکسلِ محموله‌ها: ETD/ETA شمسی است و هیچ تاریخِ ISO/سریالِ میلادی ندارد."""
        deal = self.make_deal("import", transport_mode="sea")
        etd, eta = dt.date(2026, 12, 6), dt.date(2026, 12, 26)
        services.create_shipment(self.store, deal, etd=etd, eta=eta)
        r = self.api(self.owner).get(self.url("reports/export.xlsx?which=shipments"))
        self.assertEqual(r.status_code, 200)
        texts = sheet_texts(r.content)
        self.assertIn(xlsx.jalali_cell_text(etd), texts)
        self.assertIn(xlsx.jalali_cell_text(eta), texts)
        self.assertFalse([t for t in texts if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t)])

    def test_every_sheet_has_no_iso_dates(self):
        """همهٔ برگه‌های اکسل (which=all) با دادهٔ نمونه هیچ سلولِ تاریخِ میلادیِ ISO ندارند."""
        deal = self.make_deal("export")
        services.create_shipment(self.store, deal, etd=etd_today(), eta=etd_today())
        r = self.api(self.owner).get(self.url("reports/export.xlsx"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse([t for t in sheet_texts(r.content) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t)])

    def test_milestone_planned_dates_follow_etd_eta(self):
        """ساختِ محموله با ETD/ETA ⇒ نقطه‌های «حرکت» و «رسیدن» تاریخِ برنامه می‌گیرند؛ بقیه نه (حدس نمی‌زنیم)."""
        deal = self.make_deal("import", transport_mode="sea")
        sh = services.create_shipment(self.store, deal, etd=dt.date(2026, 12, 6), eta=dt.date(2026, 12, 26))
        by = {m.key: m for m in sh.milestones.all()}
        self.assertEqual(by["departed"].planned_on, dt.date(2026, 12, 6))
        self.assertEqual(by["arrived"].planned_on, dt.date(2026, 12, 26))
        self.assertIsNone(by["booking"].planned_on)
        self.assertIsNone(by["delivered"].planned_on)

    def test_changing_eta_moves_auto_planned_but_not_manual(self):
        """تغییرِ ETA تاریخِ برنامهٔ خودکار را جابه‌جا می‌کند، ولی تاریخی که کاربر دستی نوشته می‌ماند؛ پاک‌کردنِ ETD تاریخِ خودکارِ حرکت را پاک می‌کند."""
        deal = self.make_deal("import", transport_mode="sea")
        c = self.api(self.owner)
        sh = c.post(self.url(f"deals/{deal.pk}/shipments/"), {"etd": "2026-12-06", "eta": "2026-12-26"}, format="json").json()
        by = {m["key"]: m for m in sh["milestones"]}
        self.assertEqual((by["departed"]["planned_on"], by["arrived"]["planned_on"]), ("2026-12-06", "2026-12-26"))
        r = c.patch(self.url(f"shipments/{sh['id']}/"), {"eta": "2026-12-30"}, format="json").json()
        by = {m["key"]: m for m in r["milestones"]}
        self.assertEqual(by["arrived"]["planned_on"], "2026-12-30")
        self.assertEqual(by["departed"]["planned_on"], "2026-12-06")
        # تاریخِ دستیِ «رسیدن» با تغییرِ ETA عوض نمی‌شود
        c.patch(self.url(f"shipments/{sh['id']}/milestones/{by['arrived']['id']}/"), {"planned_on": "2027-01-15"}, format="json")
        r = c.patch(self.url(f"shipments/{sh['id']}/"), {"eta": "2027-02-01"}, format="json").json()
        self.assertEqual({m["key"]: m for m in r["milestones"]}["arrived"]["planned_on"], "2027-01-15")
        r = c.patch(self.url(f"shipments/{sh['id']}/"), {"etd": None}, format="json").json()
        self.assertIsNone({m["key"]: m for m in r["milestones"]}["departed"]["planned_on"])

    def test_status_in_transit_stamps_timeline(self):
        """وضعیتِ «در راه» ⇒ نقطهٔ «حرکت» تاریخِ واقعی می‌گیرد، ATD پر می‌شود و رویدادی با رقمِ فارسی در تاریخچه می‌آید؛ نقطه‌های پیشین حدس زده نمی‌شوند."""
        deal = self.make_deal("import", transport_mode="sea")
        c = self.api(self.owner)
        sh = c.post(self.url(f"deals/{deal.pk}/shipments/"), {"etd": days(-1), "eta": days(20)}, format="json").json()
        r = c.patch(self.url(f"shipments/{sh['id']}/"), {"status": "in_transit"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        by = {m["key"]: m for m in r.json()["milestones"]}
        today = timezone.localdate().isoformat()
        self.assertEqual(by["departed"]["actual_on"], today)
        self.assertIsNone(by["booking"]["actual_on"])
        self.assertIsNone(by["arrived"]["actual_on"])
        self.assertEqual(Shipment.objects.get(pk=sh["id"]).atd, timezone.localdate())
        events = [e["text"] for e in c.get(self.url(f"deals/{deal.pk}/events/")).json() if e["kind"] == "shipment"]
        self.assertTrue(events)
        self.assertFalse(LATIN.search(re.sub(r"SH-[^»]*", "", events[0])), events[0])

    def test_status_uses_existing_atd_and_never_goes_backwards(self):
        """اگر ATD هست همان تاریخِ واقعی می‌شود؛ برگشتن به وضعیتِ قبلی و «لغو» خطِ زمانی را دست نمی‌زند؛ «رسید» ATA را پر می‌کند."""
        deal = self.make_deal("import", transport_mode="sea")
        c = self.api(self.owner)
        sh = c.post(self.url(f"deals/{deal.pk}/shipments/"), {"atd": days(-3)}, format="json").json()
        r = c.patch(self.url(f"shipments/{sh['id']}/"), {"status": "in_transit"}, format="json").json()
        self.assertEqual({m["key"]: m for m in r["milestones"]}["departed"]["actual_on"], days(-3))
        r = c.patch(self.url(f"shipments/{sh['id']}/"), {"status": "booked"}, format="json").json()
        self.assertIsNone({m["key"]: m for m in r["milestones"]}["booking"]["actual_on"])
        self.assertEqual(r["status"], "booked")
        c.patch(self.url(f"shipments/{sh['id']}/"), {"status": "cancelled"}, format="json")
        r = c.patch(self.url(f"shipments/{sh['id']}/"), {"status": "arrived"}, format="json").json()
        by = {m["key"]: m for m in r["milestones"]}
        self.assertEqual(by["arrived"]["actual_on"], timezone.localdate().isoformat())
        self.assertEqual(Shipment.objects.get(pk=sh["id"]).ata, timezone.localdate())

    def test_courier_planned_dates(self):
        """نوعِ حملِ پیک: «در راه» از ETD و «تحویل» از ETA تاریخِ برنامه می‌گیرد."""
        deal = self.make_deal("export", transport_mode="courier")
        sh = services.create_shipment(self.store, deal, mode="courier", etd=dt.date(2026, 12, 6), eta=dt.date(2026, 12, 9))
        by = {m.key: m for m in sh.milestones.all()}
        self.assertEqual((by["in_transit"].planned_on, by["delivered"].planned_on), (dt.date(2026, 12, 6), dt.date(2026, 12, 9)))

    def test_alert_sentences_use_persian_digits(self):
        """جملهٔ هشدارِ «محموله تا n روزِ دیگر می‌رسد» و «نرخ قدیمی است» رقمِ فارسی دارد و «ETA» با توضیحِ فارسی می‌آید."""
        from . import alerts

        deal = self.make_deal("import", transport_mode="sea")
        services.create_shipment(self.store, deal, eta=timezone.localdate() + dt.timedelta(days=3))
        late = services.create_shipment(self.store, deal, eta=timezone.localdate() - dt.timedelta(days=2))
        titles = {a["key"].split(":")[0]: a["title"] for a in alerts.compute_alerts(self.store, None)}
        self.assertIn("۳ روزِ دیگر", titles["ship-soon"])
        self.assertFalse(LATIN.search(re.sub(r"SH-[A-Za-z0-9-]+", "", titles["ship-soon"])), titles["ship-soon"])  # شمارهٔ محموله شناسه است و لاتین می‌ماند
        self.assertIn("موعدِ رسیدن (ETA)", titles["ship-late"])
        self.assertTrue(late.number)

    def test_every_status_enum_has_persian_labels(self):
        """هر فهرستِ `*_statuses` در `ref/enums/` برای همهٔ مقدارها برچسبِ فارسی دارد (پنل از همین‌ها وضعیت را فارسی می‌نویسد)."""
        enums = self.api(self.owner).get("/api/v1/trade/ref/enums/").json()
        names = [k for k in enums if k.endswith("statuses") or k in ("screening", "party_statuses")]
        self.assertTrue({"shipment_statuses", "deal_statuses", "doc_statuses", "lc_statuses", "customs_statuses", "rfq_statuses"} <= set(names), names)
        for k in names:
            for o in enums[k]:
                self.assertTrue(re.search(r"[؀-ۿ]", o["label"]), f"{k}.{o['value']} = {o['label']!r}")


def etd_today() -> dt.date:
    """امروز (برای ساختِ محمولهٔ نمونه). خروجی: date."""
    return timezone.localdate()
