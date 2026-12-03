"""قالبِ مرحله‌های واردات و صادرات (همان فرایندِ پژوهش‌شده، docs/trade/RESEARCH-fa.md) + نوعِ سندها + چک‌لیستِ انطباق + نقطه‌های مسیرِ محموله.

این فایل «داده» است نه منطق: هر مرحله کلید، عنوان، مسئولِ پیش‌فرض، مهلتِ پیش‌فرض (روز)، کارها و سندهای لازم دارد؛ هر کار/سند می‌تواند
شرطِ `when` داشته باشد (مثلاً فقط وقتی پرداخت با اعتبار اسنادی است). `services.py` از روی همین قالب پروندهٔ تازه را می‌سازد. مهلت‌ها فقط
زمان‌بندیِ پیشنهادی‌اند و کاربر آن‌ها را عوض می‌کند؛ هیچ مهلتِ قانونی در این‌جا ثابت نشده (آن‌ها در RegParam می‌نشینند).

شرط‌ها (`when`): lc، not_lc، advance_like، open_account، collection، seller_insures، buyer_insures، sea، air، road، و tag:<برچسبِ انطباقِ کالا>.
"""
from __future__ import annotations

# ---------------------------------------------------------------- نوعِ سندها

#: کد ⇐ (عنوانِ فارسی، English، صادرکننده، کلیدِ راهنما)
DOC_TYPES: dict[str, dict] = {
    "inquiry": {"fa": "استعلام و پاسخِ قیمت", "en": "Inquiry / quotation", "issuer": "فروشنده", "help": "doc_inquiry"},
    "proforma_invoice": {"fa": "پیش‌فاکتور (پروفرما)", "en": "Proforma invoice", "issuer": "فروشنده", "help": "doc_proforma_invoice"},
    "sales_contract": {"fa": "قرارداد/سفارشِ خرید یا فروش", "en": "Sales contract / purchase order", "issuer": "دو طرف", "help": "doc_sales_contract"},
    "company_docs": {"fa": "مدارکِ ثبتیِ طرفِ معامله", "en": "Counterparty company documents", "issuer": "طرفِ معامله", "help": "doc_company_docs"},
    "ntsw_order_registration": {"fa": "کدِ ثبت سفارش (سامانهٔ جامع تجارت)", "en": "Import order registration", "issuer": "وزارتِ صمت / سامانهٔ جامع تجارت", "help": "doc_order_registration"},
    "goods_id": {"fa": "شناسهٔ کالا", "en": "Goods ID", "issuer": "سامانهٔ جامع تجارت / شناسهٔ کالا", "help": "doc_goods_id"},
    "import_permit": {"fa": "مجوزِ واردات (استاندارد/بهداشت/...)", "en": "Import permit", "issuer": "سازمانِ مجوزدهنده", "help": "doc_import_permit"},
    "fx_allocation": {"fa": "تأمین/تخصیصِ ارز", "en": "Foreign-exchange allocation", "issuer": "بانکِ عامل / بانک مرکزی", "help": "doc_fx_allocation"},
    "swift_transfer": {"fa": "رسیدِ حواله (سوئیفت)", "en": "Remittance / SWIFT advice", "issuer": "بانک", "help": "doc_swift_transfer"},
    "lc_application": {"fa": "درخواستِ گشایشِ اعتبار اسنادی", "en": "L/C application", "issuer": "خریدار / بانک", "help": "doc_lc_application"},
    "lc_copy": {"fa": "متنِ اعتبار اسنادی (L/C) و اصلاح‌ها", "en": "Letter of credit and amendments", "issuer": "بانکِ گشایشگر", "help": "doc_lc_copy"},
    "commercial_invoice": {"fa": "فاکتورِ تجاری", "en": "Commercial invoice", "issuer": "فروشنده", "help": "doc_commercial_invoice"},
    "packing_list": {"fa": "فهرستِ بسته‌بندی (پکینگ لیست)", "en": "Packing list", "issuer": "فروشنده", "help": "doc_packing_list"},
    "bill_of_lading": {"fa": "بارنامهٔ دریایی (B/L)", "en": "Bill of lading", "issuer": "خطِ کشتیرانی / فورواردر", "help": "doc_bill_of_lading"},
    "awb": {"fa": "بارنامهٔ هوایی (AWB)", "en": "Air waybill", "issuer": "ایرلاین / فورواردر", "help": "doc_awb"},
    "cmr": {"fa": "بارنامهٔ جاده‌ای (CMR)", "en": "CMR road consignment note", "issuer": "حمل‌کنندهٔ جاده‌ای", "help": "doc_cmr"},
    "certificate_of_origin": {"fa": "گواهیِ مبدأ", "en": "Certificate of origin", "issuer": "اتاقِ بازرگانی", "help": "doc_certificate_of_origin"},
    "insurance_policy": {"fa": "بیمه‌نامهٔ باربری", "en": "Cargo insurance policy", "issuer": "بیمه‌گر", "help": "doc_insurance_policy"},
    "inspection_certificate": {"fa": "گواهیِ بازرسی (COI/بازرسیِ مبدأ)", "en": "Certificate of inspection", "issuer": "شرکتِ بازرسی", "help": "doc_inspection_certificate"},
    "quality_certificate": {"fa": "گواهیِ کیفیت / آنالیز", "en": "Quality / analysis certificate", "issuer": "تولیدکننده / آزمایشگاه", "help": "doc_quality_certificate"},
    "phytosanitary": {"fa": "گواهیِ بهداشتِ گیاهی / قرنطینه", "en": "Phytosanitary certificate", "issuer": "قرنطینهٔ گیاهی", "help": "doc_quarantine"},
    "health_certificate": {"fa": "گواهیِ بهداشتی / دامپزشکی", "en": "Health / veterinary certificate", "issuer": "دامپزشکی / وزارتِ بهداشت", "help": "doc_quarantine"},
    "delivery_order": {"fa": "برگهٔ تحویل / قبضِ انبار", "en": "Delivery order / warehouse receipt", "issuer": "خطِ کشتیرانی / انبارِ گمرکی", "help": "doc_delivery_order"},
    "customs_declaration": {"fa": "اظهارنامهٔ گمرکی (کوتاژ)", "en": "Customs declaration", "issuer": "گمرک (با ترخیص‌کار)", "help": "doc_customs_declaration"},
    "duty_receipt": {"fa": "رسیدِ پرداختِ حقوق و عوارض", "en": "Duty payment receipt", "issuer": "گمرک / بانک", "help": "doc_duty_receipt"},
    "customs_release": {"fa": "پروانهٔ ترخیص / خروج", "en": "Customs release", "issuer": "گمرک", "help": "doc_customs_release"},
    "standard_certificate": {"fa": "گواهیِ انطباق با استاندارد", "en": "Standard conformity certificate", "issuer": "سازمانِ ملی استاندارد / بازرس", "help": "doc_standard_certificate"},
    "warehouse_receipt": {"fa": "رسیدِ ورود به انبارِ خودمان", "en": "Goods received note", "issuer": "انبارِ ما", "help": "doc_warehouse_receipt"},
    "export_declaration": {"fa": "اظهارنامهٔ صادراتی (کوتاژِ صادراتی)", "en": "Export declaration", "issuer": "گمرک (با ترخیص‌کار)", "help": "doc_export_declaration"},
    "exit_proof": {"fa": "مدرکِ خروجِ کالا", "en": "Proof of exit", "issuer": "گمرکِ خروج", "help": "doc_exit_proof"},
    "bank_advice": {"fa": "آگاهی/رسیدِ دریافتِ وجه", "en": "Bank credit advice", "issuer": "بانک", "help": "doc_bank_advice"},
    "fx_settlement_cert": {"fa": "گواهی/مدرکِ رفعِ تعهدِ ارزی", "en": "Currency obligation clearance proof", "issuer": "بانک / سامانهٔ ارزی", "help": "doc_fx_settlement"},
    "final_cost_sheet": {"fa": "برگهٔ بهای تمام‌شدهٔ واقعی", "en": "Final cost sheet", "issuer": "ما", "help": "doc_final_cost_sheet"},
    "claim_docs": {"fa": "مدارکِ خسارت / مغایرت", "en": "Claim documents", "issuer": "ما / بیمه‌گر", "help": "doc_claim"},
    "other": {"fa": "سندِ دیگر", "en": "Other document", "issuer": "", "help": "doc_other"},
}


def _t(key, title, who="", days=0, when=None, required=True, help_key=""):
    """ساختِ یک «کار» در قالب: کلید، عنوان، مسئول، شرط، لازم‌بودن و کلیدِ راهنما."""
    return {"key": key, "title": title, "who": who, "when": when, "required": required, "help": help_key}


def _d(kind, key=None, when=None, required=True):
    """ساختِ یک «سندِ لازم» در قالب (نوعِ سند از DOC_TYPES، شرط و لازم‌بودن)."""
    return {"key": key or f"doc_{kind}", "kind": kind, "when": when, "required": required}


# ---------------------------------------------------------------- مرحله‌های واردات

IMPORT_STAGES = [
    {"key": "plan", "title": "برنامه‌ریزی و تصمیمِ خرید", "who": "مدیرِ بازرگانی", "days": 7, "optional": True, "help": "stage_import_plan",
     "tasks": [
         _t("classify", "کدِ HS کالا را پیدا و ثبت کنید و مطمئن شوید واردات‌اش آزاد/مشروط/ممنوع نیست", "کارشناسِ بازرگانی", help_key="field_hs_code"),
         _t("cost_estimate", "بهای تمام‌شدهٔ برآوردیِ هر واحد را با ماشین‌حسابِ واردات حساب و ذخیره کنید", "مالی / بازرگانی", help_key="calc_landed_cost"),
         _t("card_check", "کارتِ بازرگانیِ معتبر دارید؟ تاریخِ انقضا را در تنظیمات ثبت کنید", "مدیرِ بازرگانی", help_key="field_commercial_card"),
         _t("need_check", "مقدار، زمانِ لازم و بودجهٔ ارزی را مشخص کنید", "مدیرِ تولید / خرید", required=False),
     ],
     "docs": []},
    {"key": "supplier", "title": "انتخاب تأمین‌کننده و مذاکره", "who": "کارشناسِ بازرگانی", "days": 14, "optional": True, "help": "stage_import_supplier",
     "tasks": [
         _t("inquiries", "از دست‌کم ۳ تأمین‌کننده استعلامِ قیمت بگیرید و مقایسه کنید", "کارشناسِ بازرگانی", help_key="doc_inquiry"),
         _t("screening", "تأمین‌کننده (و بانک و کشورِ مبدأ) را از نظرِ تحریم و انطباق غربالگری کنید و نتیجه را در پروندهٔ طرف ثبت کنید", "مدیرِ بازرگانی / حقوقی", help_key="stage_screening"),
         _t("samples", "نمونه را بگیرید و آزمایش کنید (اگر لازم است)", "کنترلِ کیفیت", required=False),
         _t("terms", "اینکوترمز، روشِ پرداخت، زمانِ تحویل و بسته‌بندی را توافق کنید", "مدیرِ بازرگانی", help_key="field_incoterm"),
     ],
     "docs": [_d("proforma_invoice"), _d("company_docs", required=False)]},
    {"key": "registration", "title": "ثبت سفارش و مجوزها (سامانهٔ جامع تجارت)", "who": "مسئولِ ثبت سفارش", "days": 10, "optional": False, "help": "stage_import_registration",
     "tasks": [
         _t("ntsw_login", "در سامانهٔ جامع تجارت با کارتِ بازرگانیِ معتبر وارد شوید و پرونده بسازید", "مسئولِ ثبت سفارش", help_key="stage_import_registration"),
         _t("register_proforma", "پیش‌فاکتورِ خارجی را با مشخصاتِ فروشنده و کالا در سامانه ثبت کنید", "مسئولِ ثبت سفارش", help_key="doc_proforma_invoice"),
         _t("goods_id", "شناسهٔ کالا را بگیرید (در صورتِ لزوم)", "مسئولِ ثبت سفارش", help_key="doc_goods_id"),
         _t("permits", "مجوزهای لازم (استاندارد، بهداشت، قرنطینه و ...) را دریافت کنید", "مسئولِ مجوزها", when="tag:license_required", help_key="doc_import_permit"),
         _t("registration_code", "کدِ ثبت سفارش را دریافت و در پرونده (و تاریخِ اعتبارش) ثبت کنید", "مسئولِ ثبت سفارش", help_key="doc_order_registration"),
     ],
     "docs": [_d("ntsw_order_registration"), _d("goods_id", required=False), _d("import_permit", when="tag:license_required"),
              _d("standard_certificate", key="doc_standard_before", when="tag:standard_mandatory", required=False)]},
    {"key": "finance", "title": "تأمین ارز و پرداخت", "who": "مالی", "days": 10, "optional": False, "help": "stage_import_finance",
     "tasks": [
         _t("fx_request", "درخواستِ تخصیص/تأمینِ ارز را از مسیرِ مجاز ثبت کنید و محلِ تأمین را درست انتخاب کنید", "مالی", help_key="doc_fx_allocation"),
         _t("lc_open", "اعتبار اسنادی را با بانک گشایش و متن را با پیش‌فاکتور تطبیق دهید", "مالی", when="lc", help_key="doc_lc_application"),
         _t("advance_pay", "پیش‌پرداخت را طبقِ توافق بپردازید و رسید را نگه دارید", "مالی", when="advance_like", help_key="doc_swift_transfer"),
         _t("payment_plan", "برنامهٔ پرداخت‌ها را در بخشِ «پرداخت‌ها» ثبت کنید", "مالی", required=False),
     ],
     "docs": [_d("fx_allocation"), _d("lc_application", when="lc"), _d("lc_copy", when="lc"), _d("swift_transfer", when="advance_like", required=False)]},
    {"key": "production_shipping", "title": "تولیدِ فروشنده، بازرسی و بارگیری", "who": "کارشناسِ بازرگانی + فروشنده", "days": 30, "optional": False, "help": "stage_import_shipping",
     "tasks": [
         _t("booking", "رزروِ حمل (booking) یا هماهنگیِ حمل با فروشنده/فورواردر", "کارشناسِ بازرگانی", help_key="doc_bill_of_lading"),
         _t("inspect_origin", "بازرسیِ مبدأ (COI) را در صورتِ لزوم انجام دهید", "بازرس", when="tag:standard_mandatory", help_key="doc_inspection_certificate"),
         _t("insure", "بیمهٔ باربری را بگیرید (اگر اینکوترمز اجازه می‌دهد خریدار باید بیمه کند)", "کارشناسِ بازرگانی", when="buyer_insures", help_key="doc_insurance_policy"),
         _t("docs_in", "اسنادِ حمل را از فروشنده بگیرید و با پیش‌فاکتور/L/C تطبیق دهید", "کارشناسِ بازرگانی", help_key="doc_commercial_invoice"),
     ],
     "docs": [_d("commercial_invoice"), _d("packing_list"), _d("bill_of_lading", when="sea"), _d("awb", when="air"), _d("cmr", when="road"),
              _d("certificate_of_origin", required=False), _d("insurance_policy", when="buyer_insures", required=False),
              _d("inspection_certificate", when="tag:standard_mandatory", required=False)]},
    {"key": "transit", "title": "حمل و ردیابی", "who": "کارشناسِ بازرگانی", "days": 25, "optional": False, "help": "stage_import_transit",
     "tasks": [
         _t("track", "محموله را ردیابی و ETA را به‌روز کنید (بخشِ محموله‌ها)", "کارشناسِ بازرگانی", help_key="shipment_eta"),
         _t("broker", "ترخیص‌کار را انتخاب و اسنادِ اولیه را به او بدهید", "کارشناسِ بازرگانی", help_key="party_customs_broker"),
         _t("storage_plan", "برای انبارداری/دموراژ برنامه بریزید تا محموله بیش از لازم در بندر نماند", "لجستیک", required=False, help_key="cost_demurrage"),
     ],
     "docs": [_d("delivery_order", required=False)]},
    {"key": "customs", "title": "ترخیصِ گمرکی", "who": "ترخیص‌کار + بازرگانی", "days": 7, "optional": False, "help": "stage_import_customs",
     "tasks": [
         _t("declare", "اظهارنامه را در سامانهٔ گمرک ثبت کنید و شمارهٔ کوتاژ را بگیرید", "ترخیص‌کار", help_key="doc_customs_declaration"),
         _t("lane", "مسیرِ ترخیص (سبز/زرد/قرمز) و ارزیابی را پیگیری کنید", "ترخیص‌کار", help_key="customs_lanes"),
         _t("standard_check", "استعلام/گواهیِ استاندارد یا بهداشت را (اگر لازم است) بگیرید", "ترخیص‌کار", when="tag:standard_mandatory", help_key="doc_standard_certificate"),
         _t("pay_duties", "حقوق و عوارض را بپردازید و با برآوردِ خودتان مقایسه کنید", "مالی", help_key="doc_duty_receipt"),
         _t("release", "پروانه/مجوزِ خروج را بگیرید", "ترخیص‌کار", help_key="doc_customs_release"),
     ],
     "docs": [_d("customs_declaration"), _d("duty_receipt"), _d("customs_release"), _d("standard_certificate", when="tag:standard_mandatory", required=False)]},
    {"key": "delivery", "title": "تحویل و ورود به انبار", "who": "انبار + بازرگانی", "days": 5, "optional": False, "help": "stage_import_delivery",
     "tasks": [
         _t("transport", "حملِ داخلی را هماهنگ و بیمه/کرایه را ثبت کنید", "لجستیک"),
         _t("inspect_goods", "کالا را از نظرِ تعداد، کیفیت و خسارت کنترل و مغایرت‌ها را همان روز ثبت کنید", "انبار / کنترلِ کیفیت", help_key="doc_claim"),
         _t("grn", "رسیدِ ورود به انبار صادر شود", "انبار", help_key="doc_warehouse_receipt"),
     ],
     "docs": [_d("warehouse_receipt"), _d("claim_docs", required=False)]},
    {"key": "settlement", "title": "تسویه و بستنِ پرونده", "who": "مالی", "days": 14, "optional": False, "help": "stage_import_settlement",
     "tasks": [
         _t("final_pay", "پرداخت‌های باقی‌مانده را تسویه کنید", "مالی"),
         _t("close_registration", "ثبت سفارش/تعهدِ ارزیِ واردات را طبقِ روالِ بانک و سامانه ببندید", "مسئولِ ثبت سفارش", help_key="stage_import_settlement"),
         _t("real_cost", "بهای تمام‌شدهٔ واقعی را با برآورد مقایسه و درس‌ها را بنویسید", "مالی / بازرگانی", help_key="doc_final_cost_sheet"),
     ],
     "docs": [_d("final_cost_sheet", required=False)]},
]

# ---------------------------------------------------------------- مرحله‌های صادرات

EXPORT_STAGES = [
    {"key": "market", "title": "بازارشناسی و انتخابِ بازار", "who": "مدیرِ صادرات", "days": 14, "optional": True, "help": "stage_export_market",
     "tasks": [
         _t("hs", "کدِ HS محصول را پیدا کنید و مطمئن شوید صادراتش ممنوع/مشروط نیست", "کارشناسِ بازرگانی", help_key="field_hs_code"),
         _t("market_study", "دست‌کم دو بازارِ ممکن را در «بازارشناسی» امتیاز بدهید (تقاضا، رقابت، تعرفه، لجستیک، ریسکِ پرداخت و انطباق)", "مدیرِ صادرات", help_key="market_study"),
         _t("price_check", "قیمتِ رقبا و قیمتِ تمام‌شدهٔ خودمان را مقایسه کنید (ماشین‌حسابِ قیمتِ صادراتی)", "مدیرِ صادرات", help_key="calc_export_price"),
         _t("barriers", "تعرفه، استاندارد و الزاماتِ بازارِ مقصد را بنویسید", "کارشناسِ بازرگانی", required=False),
     ],
     "docs": []},
    {"key": "buyer", "title": "یافتنِ خریدار و مذاکره", "who": "مدیرِ صادرات", "days": 30, "optional": True, "help": "stage_export_buyer",
     "tasks": [
         _t("leads", "فهرستِ خریداران/نمایندگان را در «طرف‌ها» با وضعیتِ «سرنخ» ثبت و پیگیری کنید", "فروشِ صادراتی", help_key="party_pipeline"),
         _t("screening", "خریدار، بانکِ او و کشورِ مقصد را از نظرِ تحریم و انطباق غربالگری کنید؛ پیش از ارسالِ قیمت", "مدیرِ بازرگانی / حقوقی", help_key="stage_screening"),
         _t("catalog", "کاتالوگ، نمونه و برگهٔ مشخصاتِ فنی را بفرستید", "فروشِ صادراتی", required=False),
         _t("terms", "اینکوترمز، روشِ پرداخت، حداقلِ سفارش و زمانِ تحویل را مذاکره کنید", "مدیرِ صادرات", help_key="field_incoterm"),
     ],
     "docs": [_d("company_docs", required=False)]},
    {"key": "quote", "title": "پیش‌فاکتور و قرارداد", "who": "مدیرِ صادرات", "days": 7, "optional": False, "help": "stage_export_quote",
     "tasks": [
         _t("price", "قیمتِ نهایی را با ماشین‌حسابِ قیمتِ صادراتی ببندید و ذخیره کنید", "مدیرِ صادرات", help_key="calc_export_price"),
         _t("proforma", "پیش‌فاکتورِ دوزبانه را از همین برنامه بسازید و بفرستید", "فروشِ صادراتی", help_key="doc_proforma_invoice"),
         _t("contract", "قرارداد/تأییدِ سفارشِ خریدار را بگیرید", "مدیرِ صادرات", help_key="doc_sales_contract"),
     ],
     "docs": [_d("proforma_invoice"), _d("sales_contract", required=False)]},
    {"key": "payment_secure", "title": "تضمینِ پرداخت", "who": "مالی", "days": 14, "optional": False, "help": "stage_export_payment",
     "tasks": [
         _t("lc_review", "متنِ اعتبارِ اسنادی را با پیش‌فاکتور تطبیق دهید و اصلاحِ لازم را همان روز بخواهید", "مالی / بازرگانی", when="lc", help_key="doc_lc_copy"),
         _t("advance_receive", "پیش‌پرداخت را دریافت کنید (و قبل از تولید مطمئن شوید رسیده است)", "مالی", when="advance_like", help_key="doc_bank_advice"),
         _t("credit_check", "برای حسابِ باز/نسیه، اعتبارِ خریدار را بسنجید و سقفِ ریسک تعیین کنید", "مالی", when="open_account", help_key="payment_methods"),
     ],
     "docs": [_d("lc_copy", when="lc"), _d("bank_advice", when="advance_like", required=False)]},
    {"key": "production", "title": "تولید و آماده‌سازی", "who": "تولید / کنترلِ کیفیت", "days": 30, "optional": True, "help": "stage_export_production",
     "tasks": [
         _t("produce", "تولید طبقِ مشخصاتِ توافق‌شده", "تولید"),
         _t("qc", "کنترلِ کیفیت و آزمونِ نهایی؛ گواهیِ کیفیت (اگر خریدار خواسته)", "کنترلِ کیفیت", help_key="doc_quality_certificate"),
         _t("pack", "بسته‌بندی و علامت‌گذاری (Shipping marks) طبقِ مقصد و حمل", "انبار", help_key="packing_marking"),
     ],
     "docs": [_d("quality_certificate", required=False), _d("inspection_certificate", when="tag:standard_mandatory", required=False)]},
    {"key": "export_compliance", "title": "مجوزها و ثبت‌های صادراتی", "who": "مسئولِ صادرات", "days": 10, "optional": False, "help": "stage_export_compliance",
     "tasks": [
         _t("ban_check", "فهرستِ کالاهای ممنوع/مشروطِ صادراتِ جاری را برای این کدِ HS بررسی کنید", "مسئولِ صادرات", help_key="export_restrictions"),
         _t("ntsw_export", "ثبت‌های لازم صادراتی (سامانهٔ جامع تجارت/ثبت‌های آماری) را انجام دهید", "مسئولِ صادرات", help_key="stage_export_compliance"),
         _t("origin", "گواهیِ مبدأ را از اتاقِ بازرگانی بگیرید", "مسئولِ صادرات", help_key="doc_certificate_of_origin"),
         _t("quarantine", "گواهیِ قرنطینه/بهداشتی را بگیرید", "مسئولِ صادرات", when="tag:quarantine_plant", help_key="doc_quarantine"),
         _t("quarantine_animal", "گواهیِ دامپزشکی/بهداشتی را بگیرید", "مسئولِ صادرات", when="tag:quarantine_animal", help_key="doc_quarantine"),
     ],
     "docs": [_d("certificate_of_origin"), _d("phytosanitary", when="tag:quarantine_plant"), _d("health_certificate", when="tag:quarantine_animal"),
              _d("standard_certificate", when="tag:standard_mandatory", required=False)]},
    {"key": "shipping", "title": "حمل و اسناد", "who": "مسئولِ صادرات + فورواردر", "days": 10, "optional": False, "help": "stage_export_shipping",
     "tasks": [
         _t("book", "حمل را رزرو کنید (کانتینر، کشتی/پرواز/کامیون) و برنامهٔ بارگیری را بریزید", "فورواردر", help_key="shipment_booking"),
         _t("invoice_pl", "فاکتورِ تجاری و پکینگ‌لیست را از همین برنامه بسازید و با پیش‌فاکتور/L/C تطبیق دهید", "فروشِ صادراتی", help_key="doc_commercial_invoice"),
         _t("insure", "بیمهٔ باربری را بگیرید (اینکوترمزِ CIF/CIP/DAP/DPU/DDP)", "مسئولِ صادرات", when="seller_insures", help_key="doc_insurance_policy"),
         _t("load", "بارگیری و دریافتِ بارنامه", "فورواردر / انبار", help_key="doc_bill_of_lading"),
     ],
     "docs": [_d("commercial_invoice"), _d("packing_list"), _d("bill_of_lading", when="sea"), _d("awb", when="air"), _d("cmr", when="road"),
              _d("insurance_policy", when="seller_insures", required=False)]},
    {"key": "export_customs", "title": "اظهارِ صادراتی و خروجِ کالا", "who": "ترخیص‌کار", "days": 5, "optional": False, "help": "stage_export_customs",
     "tasks": [
         _t("declare", "اظهارنامهٔ صادراتی را ثبت و کوتاژ را بگیرید", "ترخیص‌کار", help_key="doc_export_declaration"),
         _t("exit", "بازرسی/ارزیابی و خروجِ کالا؛ مدرکِ خروج را بگیرید", "ترخیص‌کار", help_key="doc_exit_proof"),
         _t("commitment", "تعهدِ ارزی را در بخشِ «تعهدِ ارزی» با شمارهٔ کوتاژ ثبت کنید", "مالی", help_key="fx_commitment"),
     ],
     "docs": [_d("export_declaration"), _d("exit_proof", required=False)]},
    {"key": "collection", "title": "ارائهٔ اسناد و وصولِ پول", "who": "مالی", "days": 30, "optional": False, "help": "stage_export_collection",
     "tasks": [
         _t("present_lc", "اسناد را در مهلتِ L/C (و حداکثر ۲۱ روز پس از بارگیری) به بانک ارائه کنید", "مالی", when="lc", help_key="lc_presentation"),
         _t("present_collection", "اسناد را از طریقِ بانک برای وصول (D/P یا D/A) بفرستید", "مالی", when="collection", help_key="payment_methods"),
         _t("balance", "باقی‌ماندهٔ پرداخت را از خریدار پیگیری و دریافت کنید", "مالی", when="open_account", help_key="payment_methods"),
         _t("receive", "دریافتِ وجه را تأیید و در بخشِ «پرداخت‌ها» ثبت کنید", "مالی"),
     ],
     "docs": [_d("bank_advice")]},
    {"key": "fx_settlement", "title": "بازگشتِ ارز و رفعِ تعهد", "who": "مالی", "days": 60, "optional": False, "help": "stage_export_fx",
     "tasks": [
         _t("choose_method", "روشِ رفعِ تعهد را طبقِ بخشنامهٔ جاری انتخاب کنید (فروش، مصرف برای واردات، واگذاریِ کوتاژ ...)", "مالی", help_key="fx_commitment"),
         _t("settle", "تسویه‌ها را در بخشِ «تعهدِ ارزی» ثبت و تا صفر شدنِ باقی‌مانده پیگیری کنید", "مالی", help_key="fx_commitment"),
         _t("proof", "مدرکِ رفعِ تعهد را بگیرید و برای معافیتِ مالیاتیِ صادرات نگه دارید", "مالی", help_key="export_incentives"),
     ],
     "docs": [_d("fx_settlement_cert")]},
    {"key": "closing", "title": "بستنِ پرونده و درس‌ها", "who": "مدیرِ صادرات", "days": 7, "optional": False, "help": "stage_export_closing",
     "tasks": [
         _t("profit", "سودِ واقعی را با برآورد مقایسه کنید", "مالی / مدیرِ صادرات", help_key="doc_final_cost_sheet"),
         _t("feedback", "بازخوردِ خریدار را بگیرید و وضعیتِ او را در «طرف‌ها» به‌روز کنید", "فروشِ صادراتی"),
         _t("lessons", "درس‌ها و مشکل‌ها را بنویسید", "مدیرِ صادرات", required=False),
     ],
     "docs": [_d("final_cost_sheet", required=False)]},
]


def stages_for(direction: str) -> list[dict]:
    """فهرستِ مرحله‌های قالب برای جهتِ «import» یا «export»."""
    return IMPORT_STAGES if direction == "import" else EXPORT_STAGES


def stage_spec(direction: str, key: str) -> dict | None:
    """قالبِ یک مرحله را با کلیدش برمی‌گرداند (یا None)."""
    return next((s for s in stages_for(direction) if s["key"] == key), None)


# ---------------------------------------------------------------- شرط‌ها

_SELLER_INSURES = {"CIF", "CIP"}
_DELIVERED = {"DAP", "DPU", "DDP"}


def conditions_for(deal) -> set[str]:
    """مجموعهٔ شرط‌های برقرار برای یک پرونده (روشِ پرداخت، اینکوترمز، نوعِ حمل و برچسب‌های کالا).

    ورودی: Deal؛ خروجی: set از کلیدهای شرط مانند {'lc','sea','seller_insures','tag:standard_mandatory'}.
    """
    out: set[str] = set()
    pm = deal.payment_method or ""
    if pm.startswith("lc"):
        out.add("lc")
    else:
        out.add("not_lc")
    if pm in ("advance", "mixed"):
        out.add("advance_like")
    if pm == "open_account":
        out.add("open_account")
    if pm.startswith("collection"):
        out.add("collection")
    code = deal.incoterm.code if deal.incoterm_id else ""
    if code in _SELLER_INSURES or code in _DELIVERED:
        out.add("seller_insures")
    else:
        out.add("buyer_insures")
    out.add(deal.transport_mode if deal.transport_mode in ("sea", "air", "road") else "sea")
    for tag in deal.tags():
        out.add(f"tag:{tag}")
    return out


def cond_ok(when, active: set[str]) -> bool:
    """آیا شرطِ `when` (None، رشته یا فهرستِ همه‌لازم) در مجموعهٔ شرط‌های برقرار هست؟"""
    if not when:
        return True
    if isinstance(when, str):
        return when in active
    return all(w in active for w in when)


# ---------------------------------------------------------------- چک‌لیستِ انطباق

#: (کلید، نوع، عنوان، مرجع، الزامی، شرط، کلیدِ راهنما)
COMPLIANCE_COMMON = [
    ("screen_party", "screening", "غربالگریِ طرفِ معامله، بانک‌ها و کشورها در فهرست‌های تحریمیِ مرتبط (تاریخ و فهرست‌ها را در پروندهٔ طرف ثبت کنید)", "حقوقی / بازرگانی", True, None, "stage_screening"),
    ("screen_route", "screening", "بررسیِ مسیرِ حمل، کشتی/خطِ حمل و بانکِ واسط از نظرِ ریسکِ انطباق", "فورواردر / حقوقی", True, None, "stage_screening"),
]
COMPLIANCE_IMPORT = COMPLIANCE_COMMON + [
    ("card_valid", "registration", "کارتِ بازرگانیِ معتبر (تاریخِ انقضا در تنظیمات)", "اتاقِ بازرگانی", True, None, "field_commercial_card"),
    ("order_registration", "registration", "ثبت سفارش در سامانهٔ جامع تجارت (کدِ ثبت سفارش و اعتبار آن)", "سامانهٔ جامع تجارت / وزارتِ صمت", True, None, "doc_order_registration"),
    ("goods_id", "registration", "شناسهٔ کالا برای کالاهای مشمول", "سامانهٔ شناسهٔ کالا", False, None, "doc_goods_id"),
    ("hs_allowed", "customs", "کدِ HS مجازِ واردات است و تعرفه/حقوقِ جاری بررسی شده است", "گمرک / سامانهٔ جامع تجارت", True, None, "field_hs_code"),
    ("fx_source", "currency", "محلِ تأمینِ ارز و نوعِ نرخ درست انتخاب شده است", "بانکِ عامل / بانک مرکزی", True, None, "doc_fx_allocation"),
    ("standard", "standard", "استانداردِ اجباری / گواهیِ انطباق", "سازمانِ ملی استاندارد", True, "tag:standard_mandatory", "doc_standard_certificate"),
    ("health", "health", "مجوزِ بهداشتی/دارویی", "وزارتِ بهداشت", True, "tag:health_permit", "doc_import_permit"),
    ("quarantine_plant", "quarantine", "قرنطینهٔ گیاهی", "سازمانِ حفظ نباتات", True, "tag:quarantine_plant", "doc_quarantine"),
    ("quarantine_animal", "quarantine", "قرنطینهٔ دامی / دامپزشکی", "سازمانِ دامپزشکی", True, "tag:quarantine_animal", "doc_quarantine"),
    ("license", "license", "مجوزِ ویژهٔ واردات (وزارتخانه/سازمانِ مربوط)", "سازمانِ مجوزدهنده", True, "tag:license_required", "doc_import_permit"),
    ("dual_use", "screening", "کالای دومنظوره/حساس؛ کاربرِ نهایی و مقررات بررسی شود", "حقوقی", True, "tag:dual_use", "stage_screening"),
    ("hazard", "other", "کالای خطرناک؛ بسته‌بندی، برچسب و حملِ ویژه (IMDG/ADR)", "فورواردر", True, "tag:hazardous", "packing_marking"),
    ("origin", "origin", "گواهیِ مبدأ (برای تعرفهٔ ترجیحی یا الزامِ گمرک)", "اتاقِ بازرگانی کشورِ مبدأ", False, None, "doc_certificate_of_origin"),
]
COMPLIANCE_EXPORT = COMPLIANCE_COMMON + [
    ("card_valid", "registration", "کارتِ بازرگانیِ معتبر (تاریخِ انقضا در تنظیمات)", "اتاقِ بازرگانی", True, None, "field_commercial_card"),
    ("export_allowed", "customs", "کالا ممنوع/مشروطِ صادراتی نیست و کدِ HS درست است", "گمرک / سازمانِ توسعهٔ تجارت", True, None, "export_restrictions"),
    ("restricted", "license", "محدودیتِ صادراتی/مجوزِ ویژه", "سازمانِ مجوزدهنده", True, "tag:export_restricted", "export_restrictions"),
    ("standard", "standard", "استانداردِ اجباریِ صادراتی / گواهیِ انطباق (اگر بازار یا قانون بخواهد)", "سازمانِ ملی استاندارد", True, "tag:standard_mandatory", "doc_standard_certificate"),
    ("origin", "origin", "گواهیِ مبدأ", "اتاقِ بازرگانی", True, None, "doc_certificate_of_origin"),
    ("quarantine_plant", "quarantine", "گواهیِ بهداشتِ گیاهی", "سازمانِ حفظ نباتات", True, "tag:quarantine_plant", "doc_quarantine"),
    ("quarantine_animal", "quarantine", "گواهیِ بهداشتی/دامپزشکی", "سازمانِ دامپزشکی", True, "tag:quarantine_animal", "doc_quarantine"),
    ("dual_use", "screening", "کالای دومنظوره/حساس؛ کاربرِ نهایی و مقررات بررسی شود", "حقوقی", True, "tag:dual_use", "stage_screening"),
    ("hazard", "other", "کالای خطرناک؛ بسته‌بندی، برچسب و حملِ ویژه (IMDG/ADR)", "فورواردر", True, "tag:hazardous", "packing_marking"),
    ("fx_commitment", "currency", "تعهدِ ارزی ثبت و روشِ رفعِ تعهد مشخص است", "بانک / سامانهٔ ارزی", True, None, "fx_commitment"),
    ("destination_rules", "other", "الزاماتِ بازارِ مقصد (تعرفه، استانداردِ آن کشور، برچسب) بررسی شده است", "خریدار / نماینده", True, None, "market_study"),
]


def compliance_for(direction: str) -> list[tuple]:
    """قالبِ چک‌لیستِ انطباقِ یک جهت (واردات یا صادرات)."""
    return COMPLIANCE_IMPORT if direction == "import" else COMPLIANCE_EXPORT


# ---------------------------------------------------------------- نقطه‌های مسیرِ محموله

#: نوعِ حمل ⇐ فهرستِ (کلید، عنوان)
MILESTONES = {
    "sea": [("booking", "رزرو"), ("cargo_ready", "آمادگیِ بار"), ("gate_in", "ورود به ترمینالِ مبدأ"), ("loaded", "بارگیری روی کشتی"), ("departed", "حرکتِ کشتی"),
            ("transshipment", "انتقالِ میان‌راه (اگر هست)"), ("arrived", "رسیدن به بندرِ مقصد"), ("discharged", "تخلیه"), ("customs_cleared", "ترخیص"), ("delivered", "تحویل")],
    "air": [("booking", "رزرو"), ("cargo_ready", "آمادگیِ بار"), ("handed", "تحویل به ایرلاین"), ("departed", "پرواز"), ("arrived", "فرود در مقصد"), ("customs_cleared", "ترخیص"), ("delivered", "تحویل")],
    "road": [("booking", "هماهنگیِ کامیون"), ("loaded", "بارگیری"), ("departed", "حرکت"), ("border", "عبور از مرز"), ("arrived", "رسیدن به مقصد"), ("customs_cleared", "ترخیص"), ("delivered", "تحویل")],
    "rail": [("booking", "رزرو"), ("loaded", "بارگیری"), ("departed", "حرکت"), ("border", "عبور از مرز"), ("arrived", "رسیدن"), ("customs_cleared", "ترخیص"), ("delivered", "تحویل")],
    "multimodal": [("booking", "رزرو"), ("loaded", "بارگیری"), ("departed", "حرکت"), ("transshipment", "تعویضِ وسیله"), ("arrived", "رسیدن"), ("customs_cleared", "ترخیص"), ("delivered", "تحویل")],
    "courier": [("pickup", "دریافت از فرستنده"), ("in_transit", "در راه"), ("customs_cleared", "ترخیص"), ("delivered", "تحویل")],
}


def milestones_for(mode: str) -> list[tuple]:
    """نقطه‌های مسیرِ پیش‌فرضِ یک نوعِ حمل (برای ساختِ محموله)."""
    return MILESTONES.get(mode or "sea", MILESTONES["sea"])


def all_help_keys() -> set[str]:
    """همهٔ کلیدهای راهنمایی که قالب‌ها به آن‌ها اشاره می‌کنند (آزمونِ seed می‌سنجد که برای همه‌شان محتوا هست)."""
    keys: set[str] = set()
    for direction in ("import", "export"):
        for st in stages_for(direction):
            keys.add(st["help"])
            for t in st["tasks"]:
                if t["help"]:
                    keys.add(t["help"])
            for d in st["docs"]:
                keys.add(DOC_TYPES[d["kind"]]["help"])
        for row in compliance_for(direction):
            keys.add(row[6])
    for d in DOC_TYPES.values():
        keys.add(d["help"])
    return {k for k in keys if k}
