"""آزمون‌های ماشین‌حساب‌های تجارت (calc.py) با عددهای دست‌حساب؛ بدون دیتابیس.

هر عددِ مورد انتظار در توضیحِ آزمون با دست حساب شده است (نه خروجیِ خودِ تابع). اجرا: `python manage.py test apps.trade.tests_calc`
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from django.test import SimpleTestCase

from . import calc

D = Decimal


class LandedCostTests(SimpleTestCase):
    """بهای تمام‌شدهٔ واردات: ارزش گمرکی، حقوق، ارزش‌افزوده و هزینه‌های محلی."""

    BASE = {
        "currency": "USD", "incoterm": "FOB", "fx_rate_pay": "1000000",
        "lines": [{"name": "PE granules", "qty": "20000", "unit": "kg", "unit_price": "1.2", "weight_kg": "20000", "hs_code": "3901"}],
        "freight": "1500", "insurance": "100", "customs_duty_pct": "5", "commercial_profit_pct": "10", "vat_pct": "10",
        "local_costs": [{"name": "ترخیص و بندر", "amount": "500000000"}],
    }

    def test_hand_checked_example(self):
        """کالا ۲۴٬۰۰۰ دلار + کرایه ۱٬۵۰۰ + بیمه ۱۰۰ = ارزشِ گمرکی ۲۵٬۶۰۰ دلار = ۲۵٫۶ میلیارد ریال (نرخ ۱٬۰۰۰٬۰۰۰).

        حقوق ۵٪ + سود بازرگانی ۱۰٪ = ۳٫۸۴ میلیارد؛ ارزش‌افزوده ۱۰٪ از (۲۵٫۶+۳٫۸۴) = ۲٫۹۴۴ میلیارد؛ هزینهٔ محلی ۰٫۵ میلیارد.
        جمعِ پرداختی = ۲۴ + ۱٫۶ + ۳٫۸۴ + ۲٫۹۴۴ + ۰٫۵ = ۳۲٫۸۸۴ میلیارد؛ ارزش‌افزوده قابلِ تهاتر است ⇒ بهای تمام‌شده ۲۹٫۹۴ میلیارد؛
        هر کیلو = ۲۹٫۹۴ میلیارد ÷ ۲۰٬۰۰۰ = ۱٬۴۹۷٬۰۰۰ ریال؛ افزایش نسبت به قیمتِ کالا = ۲۹٫۹۴÷۲۴ − ۱ = ۲۴٫۷۵٪.
        """
        r = calc.landed_cost(self.BASE)
        self.assertEqual(r["goods_foreign"], D("24000"))
        self.assertEqual(r["customs_value_irr"], D("25600000000"))
        self.assertEqual(r["duties_total_irr"], D("3840000000"))
        self.assertEqual(r["vat_irr"], D("2944000000"))
        self.assertEqual(r["local_costs_irr"], D("500000000"))
        self.assertEqual(r["total_cash_irr"], D("32884000000"))
        self.assertEqual(r["landed_cost_irr"], D("29940000000"))
        self.assertEqual(r["per_kg_irr"], D("1497000"))
        self.assertEqual(r["per_unit_irr"], D("1497000"))
        self.assertEqual(r["uplift_pct"], D("24.75"))
        self.assertEqual(r["landed_cost_toman"], D("2994000000"))

    def test_vat_not_recoverable_stays_in_landed_cost(self):
        """اگر ارزش‌افزوده قابلِ تهاتر نباشد، همان ۳۲٫۸۸۴ میلیارد بهای تمام‌شده است."""
        r = calc.landed_cost({**self.BASE, "vat_recoverable": False})
        self.assertEqual(r["landed_cost_irr"], D("32884000000"))

    def test_vat_exempt_and_levy(self):
        """معافیتِ ارزش‌افزوده ⇒ صفر؛ عوارضِ ۱٪ روی حقوقِ گمرکی (۵٪ از ۲۵٫۶ میلیارد = ۱٫۲۸ میلیارد) ⇒ ۱۲٫۸ میلیون."""
        r = calc.landed_cost({**self.BASE, "vat_exempt": True, "levies": [{"name": "عوارض", "pct": "1", "base": "duty"}]})
        self.assertEqual(r["vat_irr"], D("0"))
        self.assertEqual(r["levies_irr"], D("12800000"))

    def test_customs_rate_differs_from_payment_rate(self):
        """نرخِ گمرک نصفِ نرخِ پرداخت ⇒ ارزشِ گمرکی ۱۲٫۸ میلیارد و حقوق ۱٫۹۲ میلیارد؛ بهای کالا هنوز به نرخِ پرداخت و هشدار می‌دهد."""
        r = calc.landed_cost({**self.BASE, "fx_rate_customs": "500000"})
        self.assertEqual(r["customs_value_irr"], D("12800000000"))
        self.assertEqual(r["duties_total_irr"], D("1920000000"))
        self.assertTrue(any("نرخِ مبنای گمرک" in w for w in r["warnings"]))

    def test_cif_incoterm_ignores_duplicate_freight(self):
        """در CIF کرایه و بیمه در قیمتِ کالاست؛ اگر کاربر دوباره وارد کند حساب نمی‌شود و هشدار می‌آید."""
        base = {**self.BASE, "incoterm": "CIF"}
        r = calc.landed_cost(base)
        self.assertEqual(r["customs_value_irr"], D("24000000000"))
        self.assertTrue(any("دوباره حساب نشد" in w for w in r["warnings"]))

    def test_ddp_has_no_duty_added(self):
        """DDP: حقوق و ارزش‌افزوده در قیمتِ فروشنده است؛ فقط کالا و هزینهٔ محلی در مجموع می‌آید (۲۴ میلیارد + ۰٫۵ میلیارد)."""
        r = calc.landed_cost({**self.BASE, "incoterm": "DDP", "freight": "0", "insurance": "0"})
        self.assertEqual(r["duties_total_irr"], D("0"))
        self.assertEqual(r["vat_irr"], D("0"))
        self.assertEqual(r["total_cash_irr"], D("24500000000"))

    def test_multi_line_allocation_adds_up_exactly(self):
        """هزینه‌های مشترکِ تقسیم‌شده (بیشترین باقی‌مانده) باید دقیقاً با جمعِ کل برابر شوند و همهٔ ریال‌ها صحیح باشند."""
        inp = {
            "currency": "EUR", "incoterm": "FOB", "fx_rate_pay": "777777", "freight": "333", "insurance": "17",
            "lines": [{"name": "A", "qty": "3", "unit_price": "10.01", "weight_kg": "7", "customs_duty_pct": "5"},
                      {"name": "B", "qty": "7", "unit_price": "3.33", "weight_kg": "11", "customs_duty_pct": "20"},
                      {"name": "C", "qty": "1", "unit_price": "999.99", "weight_kg": "1", "customs_duty_pct": "0"}],
            "vat_pct": "9", "local_costs": [{"name": "x", "amount": "1000001"}],
        }
        r = calc.landed_cost(inp)
        for key in ("customs_value_irr", "duties_total_irr", "vat_irr", "total_cash_irr", "landed_cost_irr"):
            self.assertEqual(r[key], r[key].to_integral_value(), key)
        self.assertEqual(sum(l["total_cash"] for l in r["lines"]), r["total_cash_irr"])
        self.assertEqual(sum(l["landed"] for l in r["lines"]), r["landed_cost_irr"])
        self.assertEqual(sum(l["local"] for l in r["lines"]), D("1000001"))
        self.assertEqual(sum(x["amount"] for x in r["breakdown"] if x["key"] != "vat"), r["landed_cost_irr"])

    def test_input_errors(self):
        """نرخِ صفر، بدونِ سطر، تعدادِ منفی و متنِ غیرعددی خطای فارسی می‌دهند."""
        for bad in ({"fx_rate_pay": "0"}, {"lines": []}, {"lines": [{"qty": "-1", "unit_price": "1"}]}, {"freight": "abc"}):
            with self.assertRaises(calc.CalcError):
                calc.landed_cost({**self.BASE, **bad})

    def test_persian_digits_and_separators_are_accepted(self):
        """رقم‌های فارسی و جداکنندهٔ هزارگان در ورودی پذیرفته می‌شود: «۱٬۲۰۰» = ۱۲۰۰."""
        self.assertEqual(calc.dec("۱۲۰۰"), D("1200"))
        self.assertEqual(calc.dec("1,200.5"), D("1200.5"))
        self.assertEqual(calc.dec("", D("7")), D("7"))
        with self.assertRaises(calc.CalcError):
            calc.dec("", None, "نرخ")


class AllocateTests(SimpleTestCase):
    """تقسیمِ ریالِ صحیح بینِ سطرها به روشِ بیشترین باقی‌مانده."""

    def test_sum_is_exact(self):
        """۱۰۰ به سه سطرِ مساوی ⇒ ۳۴، ۳۳، ۳۳ (جمع ۱۰۰)."""
        out = calc.allocate(D("100"), [D("1"), D("1"), D("1")])
        self.assertEqual(sum(out), D("100"))
        self.assertEqual(sorted(out), [D("33"), D("33"), D("34")])

    def test_zero_weights_split_evenly(self):
        """وزن‌های صفر ⇒ تقسیمِ مساوی؛ ۱۰ به دو سطر ⇒ ۵ و ۵."""
        self.assertEqual(calc.allocate(D("10"), [D("0"), D("0")]), [D("5"), D("5")])

    def test_proportional(self):
        """نسبت ۱:۳ از ۴۰۰ ⇒ ۱۰۰ و ۳۰۰."""
        self.assertEqual(calc.allocate(D("400"), [D("1"), D("3")]), [D("100"), D("300")])


class ExportPriceTests(SimpleTestCase):
    """قیمتِ صادراتی از هزینه تا اینکوترمز."""

    BASE = {"fx_rate": "1000000", "unit_cost_irr": "70000", "qty": "100000", "margin_pct": "20", "origin_inland_irr": "30000000",
            "export_clearance_irr": "20000000", "origin_port_irr": "40000000", "freight": "1200", "insurance_rate_pct": "0.3"}

    def test_hand_checked_ladder(self):
        """هزینهٔ کل ۷ میلیارد؛ سود ۲۰٪ روی هزینه ⇒ EXW ۸٫۴ میلیارد ریال = ۸٬۴۰۰ دلار (نرخ ۱٬۰۰۰٬۰۰۰).

        FOB = ۸٬۴۰۰ + (۳۰+۲۰+۴۰ میلیون ریال = ۹۰ دلار) = ۸٬۴۹۰؛ CFR = ۸٬۴۹۰ + کرایه ۱٬۲۰۰ = ۹٬۶۹۰؛
        CIF = ۹٬۶۹۰ ÷ (۱ − ۱٫۱×۰٫۰۰۳) = ۹٬۶۹۰ ÷ ۰٫۹۹۶۷ = ۹٬۷۲۲٫۰۸ (بیمهٔ ۱۱۰٪ ارزشِ CIF با نرخِ ۰٫۳٪).
        """
        e = calc.export_price(self.BASE)
        t = e["terms"]
        self.assertEqual(e["base_cost_irr"], D("7000000000"))
        self.assertEqual(e["exw_irr"], D("8400000000"))
        self.assertEqual(e["profit_irr"], D("1400000000"))
        self.assertEqual(t["EXW"]["foreign"], D("8400.00"))
        self.assertEqual(t["FOB"]["foreign"], D("8490.00"))
        self.assertEqual(t["CFR"]["foreign"], D("9690.00"))
        self.assertEqual(t["CIF"]["foreign"], D("9722.08"))
        self.assertEqual(t["EXW"]["unit_foreign"], D("0.0840"))
        self.assertEqual(e["profit_pct_of_cost"], D("20.00"))

    def test_profit_is_kept_in_every_term(self):
        """سودِ ریالی در هر قاعده همان ۱٫۴ میلیارد می‌ماند (هزینه‌ها و بیمه جدا از سود حساب می‌شوند)."""
        e = calc.export_price(self.BASE)
        for term, row in e["terms"].items():
            self.assertAlmostEqual(float(row["profit_irr"]), 1.4e9, delta=2, msg=term)

    def test_margin_mode_on_price(self):
        """سود ۲۰٪ روی قیمت: EXW = ۷ میلیارد ÷ ۰٫۸ = ۸٫۷۵ میلیارد؛ سود ۱٫۷۵ میلیارد = ۲۵٪ روی هزینه و ۲۰٪ روی قیمت."""
        e = calc.export_price({**self.BASE, "margin_mode": "margin"})
        self.assertEqual(e["exw_irr"], D("8750000000"))
        self.assertEqual(e["profit_pct_of_cost"], D("25.00"))
        self.assertEqual(e["margin_pct_of_price"], D("20.00"))

    def test_bank_charges_do_not_eat_profit(self):
        """کارمزدِ ۱٪ از مبلغِ فاکتور: EXW = ۸٫۴ میلیارد ÷ ۰٫۹۹ = ۸٬۴۸۴٬۸۴۸٬۴۸۵ ریال و سود هنوز ۱٫۴ میلیارد."""
        e = calc.export_price({**self.BASE, "bank_charges_pct": "1"})
        self.assertEqual(e["terms"]["EXW"]["irr"], D("8484848485"))
        self.assertEqual(e["terms"]["EXW"]["profit_irr"], D("1400000000"))

    def test_errors(self):
        """نرخِ صفر، سودِ ۱۰۰٪ روی قیمت و کارمزدِ ۱۰۰٪ خطا هستند."""
        for bad in ({"fx_rate": "0"}, {"margin_mode": "margin", "margin_pct": "100"}, {"bank_charges_pct": "100"}, {"qty": "0"}):
            with self.assertRaises(calc.CalcError):
                calc.export_price({**self.BASE, **bad})


class IncotermConvertTests(SimpleTestCase):
    """تبدیلِ قیمت بینِ قاعده‌های اینکوترمز."""

    def test_exw_to_fob_adds_origin_costs(self):
        """EXW ۸٬۴۰۰ + حملِ داخلی ۳۰ + ترخیص ۲۰ + بندر ۴۰ = FOB ۸٬۴۹۰."""
        r = calc.convert_incoterm("EXW", "FOB", 8400, {"origin_inland": 30, "export_clearance": 20, "origin_port": 40})
        self.assertEqual(r["price_to"], D("8490"))

    def test_fob_to_cif_with_insurance_rate(self):
        """FOB ۱۰٬۰۰۰ + کرایه ۱٬۲۰۰ = ۱۱٬۲۰۰؛ بیمه با نرخِ ۰٫۳٪ ⇒ CIF = ۱۱٬۲۰۰ ÷ (۱ − ۰٫۰۰۳۳) = ۱۱٬۲۳۷٫۰۸ و بیمه ۳۷٫۰۸."""
        r = calc.convert_incoterm("FOB", "CIF", 10000, {"freight": 1200}, "0.3")
        self.assertEqual(r["exw_value"], D("10000.0000"))
        self.assertEqual(r["price_to"], D("11237.0824"))
        self.assertEqual(r["insurance"], D("37.0824"))

    def test_roundtrip_is_identity(self):
        """رفت‌وبرگشتِ EXW ⇒ DAP ⇒ EXW با همان هزینه‌ها قیمتِ اول را برمی‌گرداند."""
        costs = {"origin_inland": 30, "export_clearance": 20, "origin_port": 40, "freight": 1200, "insurance": 60, "dest_port": 25, "dest_inland": 80}
        up = calc.convert_incoterm("EXW", "DAP", 8400, costs)
        back = calc.convert_incoterm("DAP", "EXW", up["price_to"], costs)
        self.assertEqual(up["price_to"], D("9855"))
        self.assertEqual(back["price_to"], D("8400"))

    def test_unknown_term(self):
        """قاعدهٔ ناشناخته ⇒ خطا."""
        with self.assertRaises(calc.CalcError):
            calc.convert_incoterm("XYZ", "FOB", 1)


class ContainerTests(SimpleTestCase):
    """چند کانتینر لازم است؟"""

    TYPES = [{"code": "20DC", "name": "بیست‌فوتی", "volume_cbm": "33.2", "max_payload_kg": 25000},
             {"code": "40HC", "name": "چهل‌فوتی هایکیوب", "volume_cbm": "76", "max_payload_kg": 26330}]

    def test_volume_limited(self):
        """۶۰ مترمکعب با بازده ۸۵٪: بیست‌فوتی ۳۳٫۲×۰٫۸۵ = ۲۸٫۲۲ ⇒ ⌈۶۰÷۲۸٫۲۲⌉ = ۳؛ چهل‌فوتی ۷۶×۰٫۸۵ = ۶۴٫۶ ⇒ ۱ (محدودیتِ حجم)."""
        r = calc.container_fit("60", "18000", self.TYPES, 85)
        by_code = {o["code"]: o for o in r["options"]}
        self.assertEqual(by_code["20DC"]["count"], 3)
        self.assertEqual(by_code["40HC"]["count"], 1)
        self.assertEqual(by_code["40HC"]["limiting"], "volume")
        self.assertEqual(r["options"][0]["code"], "40HC")

    def test_weight_limited(self):
        """۲۰ مترمکعب ولی ۵۰٬۰۰۰ کیلو: بیست‌فوتی به وزن ⌈۵۰۰۰۰÷۲۵۰۰۰⌉ = ۲ و محدودیتش «وزن» است."""
        r = calc.container_fit("20", "50000", self.TYPES, 85)
        row = {o["code"]: o for o in r["options"]}["20DC"]
        self.assertEqual(row["count"], 2)
        self.assertEqual(row["limiting"], "weight")

    def test_small_cargo_hints_lcl(self):
        """حجمِ زیرِ ۱۵ مترمکعب ⇒ پیشنهادِ بررسیِ LCL."""
        self.assertIsNotNone(calc.container_fit("5", "1000", self.TYPES)["lcl_hint"])

    def test_needs_volume_or_weight(self):
        """حجم و وزنِ صفر خطاست."""
        with self.assertRaises(calc.CalcError):
            calc.container_fit("0", "0", self.TYPES)


class LcDatesTests(SimpleTestCase):
    """مهلتِ ارائهٔ اسناد در اعتبار اسنادی (UCP 600: ۲۱ روز)."""

    def test_expiry_binds(self):
        """بارگیری ۱۰ دسامبر ⇒ ۲۱ روز = ۳۱ دسامبر؛ انقضا ۲۵ دسامبر زودتر است ⇒ مهلتِ واقعی ۲۵ دسامبر و ۲۲ روز مانده از ۳ دسامبر."""
        r = calc.lc_dates(dt.date(2026, 12, 10), dt.date(2026, 12, 25), None, 21, dt.date(2026, 12, 3))
        self.assertEqual(r["latest_presentation"], dt.date(2026, 12, 25))
        self.assertEqual(r["binding"], "expiry")
        self.assertEqual(r["days_left"], 22)
        self.assertEqual(r["bank_review_days"], 5)

    def test_21_days_binds(self):
        """بارگیری ۱ دسامبر و انقضا ۳۱ ژانویه ⇒ مهلت ۲۲ دسامبر (۲۱ روز بعد)."""
        r = calc.lc_dates(dt.date(2026, 12, 1), dt.date(2027, 1, 31), None, 21, dt.date(2026, 12, 3))
        self.assertEqual(r["latest_presentation"], dt.date(2026, 12, 22))
        self.assertEqual(r["binding"], "presentation_days")

    def test_late_shipment_and_expired(self):
        """بارگیریِ دیرتر از آخرین مهلتِ بارگیری و اعتبارِ گذشته هشدار می‌دهند."""
        r = calc.lc_dates(dt.date(2026, 12, 20), dt.date(2026, 11, 30), dt.date(2026, 12, 15), 21, dt.date(2026, 12, 3))
        self.assertTrue(any("آخرین مهلتِ بارگیری" in w for w in r["warnings"]))
        self.assertTrue(any("منقضی" in w for w in r["warnings"]))

    def test_lc_check_amount_tolerance(self):
        """فاکتور ۱۰٬۴۰۰ روی اعتبارِ ۱۰٬۰۰۰ با رواداری ۵٪ (حداکثر ۱۰٬۵۰۰) درست است؛ ۱۰٬۶۰۰ مغایر است."""
        ok = calc.lc_check(10400, 10000, 5, today=dt.date(2026, 12, 3))
        bad = calc.lc_check(10600, 10000, 5, today=dt.date(2026, 12, 3))
        self.assertTrue(ok["ok"])
        self.assertFalse(bad["ok"])
        self.assertIn("بیشتر", bad["issues"][0])


class MarketAndCurrencyTests(SimpleTestCase):
    """نمرهٔ بازار و تبدیلِ ارز."""

    def test_market_score_all_fives_is_100(self):
        """همهٔ معیارها ۵ ⇒ ۱۰۰ و پیشنهادِ «هدف»."""
        r = calc.market_score({k: 5 for k in calc.MARKET_CRITERIA})
        self.assertEqual(r["total"], D("100.00"))
        self.assertEqual(r["suggestion"], "target")

    def test_market_score_hand_checked(self):
        """تقاضا ۴ (وزن ۲۵) + بقیه ۳ (وزنِ مجموع ۷۵): (۲۵×۴ + ۷۵×۳) ÷ ۵ = ۶۵ ⇒ «زیرِ نظر» (نمره ۵۰ تا ۶۹)."""
        scores = {k: 3 for k in calc.MARKET_CRITERIA}
        scores["demand"] = 4
        r = calc.market_score(scores)
        self.assertEqual(r["total"], D("65.00"))
        self.assertEqual(r["suggestion"], "watch")

    def test_market_score_missing_and_range(self):
        """معیارِ بدونِ امتیاز صفر می‌گیرد و در missing می‌آید؛ امتیازِ ۶ خطاست."""
        r = calc.market_score({"demand": 5})
        self.assertEqual(r["total"], D("25.00"))
        self.assertIn("competition", r["missing"])
        with self.assertRaises(calc.CalcError):
            calc.market_score({"demand": 6})

    def test_convert_currency(self):
        """۱۰۰ دلار با نرخِ ۶۰۰٬۰۰۰ ریال = ۶۰ میلیون ریال = ۶ میلیون تومان؛ به یورو با نرخِ ۷۰۰٬۰۰۰ ⇒ ۸۵٫۷۱۴۳."""
        r = calc.convert_currency("100", "600000", "700000")
        self.assertEqual(r["irr"], D("60000000"))
        self.assertEqual(r["toman"], D("6000000"))
        self.assertEqual(r["to_amount"], D("85.7143"))

    def test_jsonable_keeps_precision(self):
        """Decimal و date به رشته می‌روند (بدونِ ۰ِ اضافه)."""
        out = calc.jsonable({"a": D("1.2300"), "b": [D("5")], "c": dt.date(2026, 12, 3)})
        self.assertEqual(out, {"a": "1.23", "b": ["5"], "c": "2026-12-03"})
