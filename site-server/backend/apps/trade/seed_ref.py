"""دادهٔ مرجعِ اولیهٔ بخشِ تجارت: کشورها، ارزها، اینکوترمز ۲۰۲۰ (۱۱ قاعده)، کانتینرها، پارامترهای مقرراتی و جدولِ HS.

هر تابع `seed_*(get)` یک تابعِ `get(نامِ مدل)` می‌گیرد (مدلِ واقعی یا مدلِ تاریخیِ مهاجرت) و فقط ردیف‌های نبوده را می‌سازد
(idempotent)؛ با `refresh=True` فیلدهای متنیِ ردیف‌های موجود هم به‌روز می‌شود (ویرایش‌های ادمین را بازنویسی می‌کند، پس با احتیاط).
منبع و مجوز: HS ⇐ docs/trade/SOURCES-fa.md (datasets/harmonized-system، PDDL؛ متنِ رسمی: WCO).
"""
from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).resolve().parent / "seed_data"
CHECKED = dt.date(2026, 12, 3)  # ۱۴۰۵/۰۹/۱۲

# (iso2, iso3, فارسی, English, منطقه, ارز)
COUNTRIES = [
    ("IR", "IRN", "ایران", "Iran", "IR", "IRR"),
    ("AF", "AFG", "افغانستان", "Afghanistan", "NEIGHBOR", "AFN"), ("AM", "ARM", "ارمنستان", "Armenia", "NEIGHBOR", "AMD"), ("AZ", "AZE", "جمهوری آذربایجان", "Azerbaijan", "NEIGHBOR", "AZN"),
    ("IQ", "IRQ", "عراق", "Iraq", "NEIGHBOR", "IQD"), ("PK", "PAK", "پاکستان", "Pakistan", "NEIGHBOR", "PKR"), ("TM", "TKM", "ترکمنستان", "Turkmenistan", "NEIGHBOR", "TMT"),
    ("TR", "TUR", "ترکیه", "Türkiye", "NEIGHBOR", "TRY"),
    ("AE", "ARE", "امارات متحدهٔ عربی", "United Arab Emirates", "GULF", "AED"), ("SA", "SAU", "عربستان سعودی", "Saudi Arabia", "GULF", "SAR"), ("OM", "OMN", "عمان", "Oman", "GULF", "OMR"),
    ("QA", "QAT", "قطر", "Qatar", "GULF", "QAR"), ("KW", "KWT", "کویت", "Kuwait", "GULF", "KWD"), ("BH", "BHR", "بحرین", "Bahrain", "GULF", "BHD"),
    ("SY", "SYR", "سوریه", "Syria", "GULF", "SYP"), ("LB", "LBN", "لبنان", "Lebanon", "GULF", "LBP"), ("JO", "JOR", "اردن", "Jordan", "GULF", "JOD"), ("EG", "EGY", "مصر", "Egypt", "AFRICA", "EGP"),
    ("RU", "RUS", "روسیه", "Russia", "CIS", "RUB"), ("KZ", "KAZ", "قزاقستان", "Kazakhstan", "CIS", "KZT"), ("UZ", "UZB", "ازبکستان", "Uzbekistan", "CIS", "UZS"),
    ("KG", "KGZ", "قرقیزستان", "Kyrgyzstan", "CIS", "KGS"), ("TJ", "TJK", "تاجیکستان", "Tajikistan", "CIS", "TJS"), ("BY", "BLR", "بلاروس", "Belarus", "CIS", "BYN"),
    ("GE", "GEO", "گرجستان", "Georgia", "CIS", "GEL"),
    ("CN", "CHN", "چین", "China", "ASIA", "CNY"), ("IN", "IND", "هند", "India", "ASIA", "INR"), ("JP", "JPN", "ژاپن", "Japan", "ASIA", "JPY"), ("KR", "KOR", "کرهٔ جنوبی", "South Korea", "ASIA", "KRW"),
    ("TH", "THA", "تایلند", "Thailand", "ASIA", "THB"), ("VN", "VNM", "ویتنام", "Vietnam", "ASIA", "VND"), ("MY", "MYS", "مالزی", "Malaysia", "ASIA", "MYR"), ("ID", "IDN", "اندونزی", "Indonesia", "ASIA", "IDR"),
    ("SG", "SGP", "سنگاپور", "Singapore", "ASIA", "SGD"), ("BD", "BGD", "بنگلادش", "Bangladesh", "ASIA", "BDT"), ("LK", "LKA", "سریلانکا", "Sri Lanka", "ASIA", "LKR"), ("HK", "HKG", "هنگ‌کنگ", "Hong Kong", "ASIA", "HKD"),
    ("TW", "TWN", "تایوان", "Taiwan", "ASIA", "TWD"), ("PH", "PHL", "فیلیپین", "Philippines", "ASIA", "PHP"),
    ("DE", "DEU", "آلمان", "Germany", "EUROPE", "EUR"), ("FR", "FRA", "فرانسه", "France", "EUROPE", "EUR"), ("IT", "ITA", "ایتالیا", "Italy", "EUROPE", "EUR"), ("ES", "ESP", "اسپانیا", "Spain", "EUROPE", "EUR"),
    ("NL", "NLD", "هلند", "Netherlands", "EUROPE", "EUR"), ("BE", "BEL", "بلژیک", "Belgium", "EUROPE", "EUR"), ("GB", "GBR", "بریتانیا", "United Kingdom", "EUROPE", "GBP"), ("CH", "CHE", "سوئیس", "Switzerland", "EUROPE", "CHF"),
    ("AT", "AUT", "اتریش", "Austria", "EUROPE", "EUR"), ("PL", "POL", "لهستان", "Poland", "EUROPE", "PLN"), ("RO", "ROU", "رومانی", "Romania", "EUROPE", "RON"), ("BG", "BGR", "بلغارستان", "Bulgaria", "EUROPE", "BGN"),
    ("GR", "GRC", "یونان", "Greece", "EUROPE", "EUR"), ("SE", "SWE", "سوئد", "Sweden", "EUROPE", "SEK"), ("NO", "NOR", "نروژ", "Norway", "EUROPE", "NOK"), ("DK", "DNK", "دانمارک", "Denmark", "EUROPE", "DKK"),
    ("FI", "FIN", "فنلاند", "Finland", "EUROPE", "EUR"), ("CZ", "CZE", "چک", "Czechia", "EUROPE", "CZK"), ("HU", "HUN", "مجارستان", "Hungary", "EUROPE", "HUF"), ("PT", "PRT", "پرتغال", "Portugal", "EUROPE", "EUR"),
    ("UA", "UKR", "اوکراین", "Ukraine", "EUROPE", "UAH"), ("RS", "SRB", "صربستان", "Serbia", "EUROPE", "RSD"),
    ("ZA", "ZAF", "آفریقای جنوبی", "South Africa", "AFRICA", "ZAR"), ("NG", "NGA", "نیجریه", "Nigeria", "AFRICA", "NGN"), ("KE", "KEN", "کنیا", "Kenya", "AFRICA", "KES"), ("TZ", "TZA", "تانزانیا", "Tanzania", "AFRICA", "TZS"),
    ("GH", "GHA", "غنا", "Ghana", "AFRICA", "GHS"), ("DZ", "DZA", "الجزایر", "Algeria", "AFRICA", "DZD"), ("MA", "MAR", "مراکش", "Morocco", "AFRICA", "MAD"), ("TN", "TUN", "تونس", "Tunisia", "AFRICA", "TND"),
    ("ET", "ETH", "اتیوپی", "Ethiopia", "AFRICA", "ETB"), ("SD", "SDN", "سودان", "Sudan", "AFRICA", "SDG"),
    ("US", "USA", "ایالات متحده", "United States", "AMERICAS", "USD"), ("CA", "CAN", "کانادا", "Canada", "AMERICAS", "CAD"), ("MX", "MEX", "مکزیک", "Mexico", "AMERICAS", "MXN"), ("BR", "BRA", "برزیل", "Brazil", "AMERICAS", "BRL"),
    ("AR", "ARG", "آرژانتین", "Argentina", "AMERICAS", "ARS"), ("CL", "CHL", "شیلی", "Chile", "AMERICAS", "CLP"), ("CO", "COL", "کلمبیا", "Colombia", "AMERICAS", "COP"), ("VE", "VEN", "ونزوئلا", "Venezuela", "AMERICAS", "VES"),
    ("AU", "AUS", "استرالیا", "Australia", "OCEANIA", "AUD"), ("NZ", "NZL", "نیوزیلند", "New Zealand", "OCEANIA", "NZD"),
]
COUNTRY_NOTES = {
    "AM": "عضوِ اتحادیهٔ اقتصادیِ اوراسیا (EAEU)؛ توافقِ تجارتِ آزادِ ایران و EAEU از ۱۵ مه ۲۰۲۵ اجرایی شده (منبع: کمیسیونِ اقتصادیِ اوراسیا).",
    "RU": "عضوِ EAEU؛ توافقِ تجارتِ آزادِ ایران و EAEU از ۱۵ مه ۲۰۲۵ اجرایی شده.", "KZ": "عضوِ EAEU؛ توافقِ تجارتِ آزادِ ایران و EAEU از ۱۵ مه ۲۰۲۵ اجرایی شده.",
    "BY": "عضوِ EAEU؛ توافقِ تجارتِ آزادِ ایران و EAEU از ۱۵ مه ۲۰۲۵ اجرایی شده.", "KG": "عضوِ EAEU؛ توافقِ تجارتِ آزادِ ایران و EAEU از ۱۵ مه ۲۰۲۵ اجرایی شده.",
    "IR": "مبدأ/مقصدِ داخلی؛ واحدِ پایهٔ محاسبه ریال است.",
}

# (کد, فارسی, English, نماد, اعشار)
CURRENCIES = [
    ("IRR", "ریالِ ایران", "Iranian rial", "﷼", 0), ("USD", "دلارِ آمریکا", "US dollar", "$", 2), ("EUR", "یورو", "Euro", "€", 2), ("AED", "درهمِ امارات", "UAE dirham", "AED", 2),
    ("CNY", "یوآنِ چین", "Chinese yuan", "¥", 2), ("TRY", "لیرِ ترکیه", "Turkish lira", "₺", 2), ("RUB", "روبلِ روسیه", "Russian rouble", "₽", 2), ("GBP", "پوندِ بریتانیا", "Pound sterling", "£", 2),
    ("INR", "روپیهٔ هند", "Indian rupee", "₹", 2), ("JPY", "ینِ ژاپن", "Japanese yen", "¥", 0), ("KRW", "وونِ کره", "South Korean won", "₩", 0), ("CHF", "فرانکِ سوئیس", "Swiss franc", "CHF", 2),
    ("IQD", "دینارِ عراق", "Iraqi dinar", "IQD", 0), ("AFN", "افغانیِ افغانستان", "Afghan afghani", "AFN", 2), ("PKR", "روپیهٔ پاکستان", "Pakistani rupee", "PKR", 2), ("KZT", "تنگهٔ قزاقستان", "Kazakhstani tenge", "₸", 2),
    ("SAR", "ریالِ سعودی", "Saudi riyal", "SAR", 2), ("OMR", "ریالِ عمان", "Omani rial", "OMR", 3), ("QAR", "ریالِ قطر", "Qatari riyal", "QAR", 2), ("KWD", "دینارِ کویت", "Kuwaiti dinar", "KWD", 3),
    ("CAD", "دلارِ کانادا", "Canadian dollar", "C$", 2), ("AUD", "دلارِ استرالیا", "Australian dollar", "A$", 2), ("THB", "باتِ تایلند", "Thai baht", "฿", 2), ("MYR", "رینگیتِ مالزی", "Malaysian ringgit", "RM", 2),
    ("SGD", "دلارِ سنگاپور", "Singapore dollar", "S$", 2), ("AMD", "درامِ ارمنستان", "Armenian dram", "AMD", 0), ("AZN", "منتِ آذربایجان", "Azerbaijani manat", "₼", 2), ("GEL", "لاریِ گرجستان", "Georgian lari", "₾", 2),
    ("UZS", "سومِ ازبکستان", "Uzbekistani som", "UZS", 0), ("TJS", "سامانیِ تاجیکستان", "Tajikistani somoni", "TJS", 2), ("TMT", "منتِ ترکمنستان", "Turkmenistani manat", "TMT", 2), ("EGP", "پوندِ مصر", "Egyptian pound", "E£", 2),
]

# duties: S فروشنده، B خریدار، O به اختیار/بسته به قرارداد، - بی‌ربط
_DK = ("loading", "export_clearance", "origin_charges", "main_carriage", "insurance", "dest_charges", "unloading", "import_clearance", "import_duties")
DUTY_LABELS = {"loading": "بارگیری در مبدأ", "export_clearance": "ترخیصِ صادراتی", "origin_charges": "هزینه‌های بندر/ترمینالِ مبدأ", "main_carriage": "حملِ اصلی",
               "insurance": "بیمهٔ باربری", "dest_charges": "هزینه‌های بندر/ترمینالِ مقصد", "unloading": "تخلیه در مقصد", "import_clearance": "ترخیصِ وارداتی", "import_duties": "حقوق و مالیاتِ واردات"}


def _d(*v: str) -> dict:
    """نگاشتِ نه وظیفه به مقدارهای S/B/O/- به ترتیبِ `_DK`."""
    return dict(zip(_DK, v))


# (code, EN, FA, mode, rank, summary, risk, cost, insurance, duties, components, advice)
INCOTERMS = [
    ("EXW", "Ex Works", "تحویل در کارخانهٔ فروشنده", "any", 0,
     "فروشنده کالا را در محلِ خودش (کارخانه/انبار) در اختیارِ خریدار می‌گذارد؛ بارگیری، ترخیصِ صادراتی، حمل و همهٔ بقیه با خریدار است.",
     "ریسک وقتی منتقل می‌شود که کالا در محلِ فروشنده در اختیارِ خریدار قرار گیرد (روی وسیلهٔ حمل بارگیری نشده).", "از همان لحظه همهٔ هزینه‌ها با خریدار.",
     "فروشنده تعهدِ بیمه ندارد؛ خریدار اگر بخواهد بیمه می‌کند.",
     _d("B", "B", "B", "B", "O", "B", "B", "B", "B"), [],
     "کم‌هزینه‌ترین نقشِ فروشنده. برای خریدارِ تازه‌کار خطرناک است چون ترخیصِ صادراتی را باید خودش در کشورِ فروشنده انجام دهد. اگر فروشنده نمی‌تواند/نمی‌خواهد صادرات را ترخیص کند، FCA بهتر است."),
    ("FCA", "Free Carrier", "تحویل به حمل‌کننده", "any", 1,
     "فروشنده کالا را (ترخیصِ صادراتی‌شده) در مکانِ نام‌برده به حمل‌کنندهٔ معرفی‌شدهٔ خریدار تحویل می‌دهد؛ اگر آن مکان محلِ خودِ فروشنده باشد بارگیری با فروشنده است.",
     "با تحویل به حمل‌کننده (یا بارگیری روی وسیلهٔ خریدار در محلِ فروشنده) ریسک به خریدار می‌رسد.", "هزینه‌های تا مکانِ تحویل و ترخیصِ صادراتی با فروشنده؛ بعد از آن خریدار.",
     "تعهدِ بیمه برای هیچ‌کدام نیست.", _d("S", "S", "S", "B", "O", "B", "B", "B", "B"), ["origin_inland", "export_clearance"],
     "انتخابِ امنِ فروشنده در حملِ ترکیبی و کانتینری (بهتر از FOB وقتی کالا قبل از کشتی در ترمینال تحویل می‌شود). از ۲۰۲۰ می‌شود خریدار از حمل‌کننده بخواهد بارنامهٔ «on board» به فروشنده بدهد."),
    ("FAS", "Free Alongside Ship", "تحویل در کنارِ کشتی", "sea", 2,
     "فقط دریایی. فروشنده کالا را کنارِ کشتیِ معرفی‌شده در بندرِ بارگیری (مثلاً روی اسکله) می‌گذارد و ترخیصِ صادراتی می‌کند.",
     "ریسک وقتی منتقل می‌شود که کالا کنارِ کشتی گذاشته شده باشد.", "هزینهٔ بارگیری روی کشتی و بقیه با خریدار.", "تعهدِ بیمه ندارد.",
     _d("S", "S", "B", "B", "O", "B", "B", "B", "B"), ["origin_inland", "export_clearance"],
     "بیشتر برای بارِ فله و سنگین (فولاد، غلات) کاربرد دارد؛ برای کانتینر مناسب نیست."),
    ("FOB", "Free On Board", "تحویل روی کشتی", "sea", 3,
     "فقط دریایی. فروشنده کالا را روی کشتیِ معرفی‌شدهٔ خریدار در بندرِ بارگیری بارگیری و ترخیصِ صادراتی می‌کند.",
     "ریسک وقتی منتقل می‌شود که کالا روی کشتی قرار گرفته باشد.", "هزینه‌ها تا بارگیری روی کشتی با فروشنده؛ حملِ دریایی و بقیه با خریدار.", "تعهدِ بیمه ندارد؛ خریدار اگر بخواهد بیمه می‌کند.",
     _d("S", "S", "S", "B", "O", "B", "B", "B", "B"), ["origin_inland", "export_clearance", "origin_port"],
     "رایج‌ترین قاعده برای بارِ دریایی. اگر خریدار حمل‌کننده و بیمهٔ مورد اعتماد دارد، FOB کنترلِ بیشتری می‌دهد. برای کانتینرِ تحویل‌شده در ترمینال، FCA دقیق‌تر است."),
    ("CFR", "Cost and Freight", "هزینه و کرایه", "sea", 4,
     "فقط دریایی. فروشنده قرارداد حملِ دریایی تا بندرِ مقصد را می‌بندد و کرایه را می‌پردازد؛ ریسک زودتر (روی کشتی در مبدأ) به خریدار می‌رسد.",
     "ریسک با بارگیری روی کشتی در بندرِ مبدأ منتقل می‌شود (نه در مقصد).", "کرایه تا بندرِ مقصد با فروشنده؛ هزینه‌های تخلیه و بعد از آن با خریدار (مگر در قراردادِ حمل با فروشنده بوده).",
     "فروشنده بیمه نمی‌کند؛ خریدار به‌دلیلِ ریسکی که دارد خودش بیمه کند.", _d("S", "S", "S", "S", "O", "B", "B", "B", "B"), ["origin_inland", "export_clearance", "origin_port", "freight"],
     "دام: قیمت CFR وقتی ریسک در مبدأ منتقل شده؛ اگر کالا در راه آسیب ببیند باید بیمه داشته باشید. نکتهٔ مهم: ارزشِ گمرکی در ایران بر پایهٔ CIF است."),
    ("CIF", "Cost, Insurance and Freight", "هزینه، بیمه و کرایه", "sea", 5,
     "فقط دریایی. مثلِ CFR، به‌علاوهٔ این‌که فروشنده بیمهٔ حداقلی (Institute Cargo Clauses C) را به نفعِ خریدار می‌گیرد.",
     "ریسک با بارگیری روی کشتی در مبدأ منتقل می‌شود.", "کرایه و بیمه تا بندرِ مقصد با فروشنده.", "فروشنده باید دست‌کم بیمهٔ ICC(C) به ارزشِ ۱۱۰٪ بگیرد (خریدار می‌تواند پوششِ بیشتر بخواهد).",
     _d("S", "S", "S", "S", "S", "B", "B", "B", "B"), ["origin_inland", "export_clearance", "origin_port", "freight", "insurance"],
     "مناسبِ اعتبار اسنادی چون بیمه‌نامه جزءِ اسناد است. پوششِ ICC(C) محدود است؛ برای کالای حساس پوششِ بیشتر در قرارداد بنویسید."),
    ("CPT", "Carriage Paid To", "کرایهٔ حمل پرداخت‌شده تا", "any", 6,
     "هر نوع حمل. فروشنده کالا را به حمل‌کنندهٔ خودش تحویل می‌دهد و کرایه تا مقصدِ نام‌برده را می‌پردازد؛ ریسک با تحویل به اولین حمل‌کننده به خریدار می‌رسد.",
     "ریسک با تحویل به اولین حمل‌کننده منتقل می‌شود.", "کرایه تا مقصدِ نام‌برده با فروشنده.", "تعهدِ بیمه ندارد.",
     _d("S", "S", "S", "S", "O", "B", "B", "B", "B"), ["origin_inland", "export_clearance", "origin_port", "freight"],
     "همتای CFR برای حمل‌های غیردریایی و کانتینری."),
    ("CIP", "Carriage and Insurance Paid To", "کرایه و بیمه پرداخت‌شده تا", "any", 7,
     "مثلِ CPT، به‌علاوهٔ بیمه. در ۲۰۲۰ فروشنده باید بیمهٔ گسترده (ICC(A)) بگیرد.",
     "ریسک با تحویل به اولین حمل‌کننده منتقل می‌شود.", "کرایه و بیمه تا مقصدِ نام‌برده با فروشنده.", "فروشنده باید ICC(A) یا مشابه به ارزشِ ۱۱۰٪ بگیرد (در ۲۰۲۰ سطحِ پوشش بالا رفت).",
     _d("S", "S", "S", "S", "S", "B", "B", "B", "B"), ["origin_inland", "export_clearance", "origin_port", "freight", "insurance"],
     "برای کالای باارزشِ کانتینری مناسب‌تر از CIF است چون پوششِ بیمه کامل‌تر است."),
    ("DAP", "Delivered At Place", "تحویل در مقصدِ نام‌برده", "any", 8,
     "فروشنده کالا را روی وسیلهٔ حملِ رسیده به مقصدِ نام‌برده و آمادهٔ تخلیه تحویل می‌دهد؛ تخلیه و ترخیصِ وارداتی با خریدار است.",
     "ریسک تا رسیدنِ کالا به مقصد (آمادهٔ تخلیه) با فروشنده است.", "همهٔ هزینه‌های حمل تا مقصد با فروشنده؛ تخلیه، ترخیص و حقوقِ واردات با خریدار.", "فروشنده بیمه را به صلاحدیدِ خودش برای ریسکی که دارد می‌گیرد؛ تعهدِ قراردادی ندارد.",
     _d("S", "S", "S", "S", "O", "S", "B", "B", "B"), ["origin_inland", "export_clearance", "origin_port", "freight", "insurance", "dest_port", "dest_inland"],
     "برای فروشنده ریسکِ بالا دارد (بخصوص با تحریم و تأخیرِ مرزی). برای خریدار ساده است. هزینهٔ مقصد را قبل از پذیرفتن از فورواردر بگیرید."),
    ("DPU", "Delivered at Place Unloaded", "تحویلِ تخلیه‌شده در مقصد", "any", 9,
     "تازه در ۲۰۲۰ (جایگزینِ DAT). فروشنده کالا را در مقصد از وسیله تخلیه کرده تحویل می‌دهد؛ مقصد می‌تواند هر مکانی باشد، نه فقط ترمینال.",
     "ریسک تا پایانِ تخلیه در مقصدِ نام‌برده با فروشنده است.", "حمل و تخلیه با فروشنده؛ ترخیصِ وارداتی و حقوق با خریدار.", "فروشنده بیمه را به صلاحدیدِ خود می‌گیرد.",
     _d("S", "S", "S", "S", "O", "S", "S", "B", "B"), ["origin_inland", "export_clearance", "origin_port", "freight", "insurance", "dest_port", "dest_inland", "unloading"],
     "تنها قاعده‌ای که فروشنده تخلیه می‌کند؛ مطمئن شوید فروشنده در مقصد امکانِ تخلیه دارد."),
    ("DDP", "Delivered Duty Paid", "تحویل با پرداختِ حقوق", "any", 10,
     "بیشترین مسئولیتِ فروشنده: او کالا را به مقصد می‌رساند و ترخیصِ وارداتی و حقوق و مالیات را هم می‌پردازد؛ تخلیه با خریدار.",
     "ریسک تا رسیدنِ کالا (آمادهٔ تخلیه) به مقصد با فروشنده است.", "همه‌چیز تا مقصد، از جمله حقوق و مالیاتِ واردات، با فروشنده.", "فروشنده بیمه را به صلاحدیدِ خود می‌گیرد.",
     _d("S", "S", "S", "S", "O", "S", "B", "S", "S"), ["origin_inland", "export_clearance", "origin_port", "freight", "insurance", "dest_port", "dest_inland", "unloading", "import_duties"],
     "برای فروشنده سنگین و پرریسک است (باید در کشورِ مقصد ثبتِ واردات داشته باشد). در واردات به ایران معمولاً عملی نیست چون واردکننده باید ثبت سفارش و کارتِ بازرگانی خودش را داشته باشد."),
]

# (code, FA, L, W, H, volume, payload, source, note, sort)
CONTAINERS = [
    ("20DC", "کانتینرِ ۲۰ فوتیِ خشک (20' Dry)", "5.900", "2.350", "2.390", "33.20", 25000, "DSV: representative specs (dry container)؛ DHL: ≈۳۳ مترمکعب", "ظرفیتِ مجازِ واقعی را خطِ کشتیرانی تعیین می‌کند؛ DHL تا ≈۲۸٬۲۳۰ کیلوگرم هم آورده.", 10),
    ("40DC", "کانتینرِ ۴۰ فوتیِ خشک (40' Dry)", "12.030", "2.350", "2.390", "67.70", 27600, "DSV: representative specs (dry container)", "عرض و ارتفاع را از مشخصاتِ ۲۰ فوتی گرفته‌ایم؛ از خطِ کشتیرانی بپرسید.", 20),
    ("40HC", "کانتینرِ ۴۰ فوتیِ بلند (40' High Cube)", "12.000", "2.330", "2.655", "76.00", 26330, "DHL: container types and dimensions (≈76 m³)", "ترتیبِ ابعاد در منبع مبهم بود؛ حجمِ ≈۷۶ مترمکعب معتبرتر است.", 30),
    ("TRUCK136", "تریلیِ جاده‌ایِ ۱۳٫۶ متری (Euro trailer)", "13.600", "2.450", "2.700", "90.00", 24000, "دانشِ عمومی (تقریبی، تأییدنشده)", "ارقام تقریبی‌اند؛ مجوزِ بارِ جاده‌ای هر کشور فرق می‌کند. از حمل‌کننده بپرسید.", 40),
]

# (key, عنوان, عدد, متن, یکا, منبع, url, اطمینان, توضیح, volatile)
def _p(key, title, num=None, text="", unit="", st="", url="", conf="guess", note="", volatile=True):
    """یک پارامترِ مقرراتی را به‌صورتِ tuple می‌سازد (کوتاه‌نویسی برای فهرستِ زیر)."""
    return (key, title, None if num is None else Decimal(str(num)), text, unit, st, url, conf, note, volatile)


REGPARAMS = [
    _p("vat_rate_import", "نرخِ ارزش‌افزودهٔ واردات (۱۴۰۵)", 10, "", "٪", "سپیدار: مالیات بر واردات (به‌روزرسانی ۲۸ شهریور ۱۴۰۵)", "https://www.sepidarsystem.com/blog/import-tax", "secondary",
       "منبعِ ثانویه: بخشنامهٔ گمرک نرخ را ۱ واحد بالاتر از ۹٪ ماده ۷ قانون (ضوابطِ اجرایی بودجهٔ ۱۴۰۵) اعلام کرده و خبرها ۱۰٪ می‌نویسند؛ برخی کالاها نرخِ کمتر یا معافیت دارند. پیش از تصمیمِ مالی نرخِ جاری را با گمرک/ترخیص‌کار بسنجید."),
    _p("vat_base_import", "مبنای ارزش‌افزودهٔ واردات", None, "ارزشِ گمرکی + حقوقِ ورودی (حقوقِ گمرکی + سودِ بازرگانی)؛ تاریخِ اظهار ملاک است", "", "تابناک/متن قانون مالیات بر ارزش افزوده؛ معاونت حقوقیِ ریاست جمهوری (به نقل از مهر ۲۰ اردیبهشت ۱۴۰۴)",
       "https://www.mehrnews.com/news/6462161/", "secondary", "منابع در شماره ماده اختلاف دارند؛ ماشین‌حساب همین مبنا را به‌کار می‌برد (عوارض در مبنا نمی‌آید مگر گزینهٔ آن روشن شود)."),
    _p("customs_value_basis", "مبنای ارزشِ گمرکی", None, "قیمتِ خرید در مبدأ + هزینهٔ حمل و بیمه تا اولین دفترِ گمرکیِ ورود (CIF)", "", "قانون امور گمرکی، ماده ۱۴", "https://davoudabadi.ir/page/2546317/ماده-14-قانون-امور-گمرکی", "official",
       "هزینه‌های پس از ورود (نصب، حملِ داخلی) در ارزشِ گمرکی نمی‌آید؛ حق‌امتیاز و هزینهٔ طراحی/مواد تأمین‌شده توسطِ خریدار در صورتِ پرداخت می‌آید (تبصره‌های ماده)."),
    _p("customs_fx_rate_basis", "نرخِ ارزِ مبنای ارزشِ گمرکی", None, "نرخِ ارزِ اعلام‌شده/مبنای گمرک در روزِ اظهار (نه روزِ خروج از گمرک)", "", "مهر: جزئیات مبنای محاسبهٔ گمرکی کالاها (۲۰ اردیبهشت ۱۴۰۴)", "https://www.mehrnews.com/news/6462161/", "secondary",
       "نرخِ مبنای گمرک ممکن است با نرخی که واقعاً برای خرید ارز می‌پردازید فرق کند؛ در ماشین‌حساب دو نرخِ جدا وارد می‌شود."),
    _p("lc_presentation_days", "مهلتِ ارائهٔ اسناد پس از بارگیری در اعتبار اسنادی", 21, "", "روز", "UCP 600، ماده ۱۴(ج) — ICC", "https://library.iccwbo.org/content/tfb/RULES/tfb-ucp600-rules.htm", "official",
       "حداکثر ۲۱ روزِ تقویمی پس از تاریخِ بارگیری و نه دیرتر از تاریخِ انقضای اعتبار، مگر اعتبار مهلتِ دیگری بنویسد."),
    _p("lc_examination_banking_days", "مهلتِ بررسیِ اسناد توسطِ بانک", 5, "", "روزِ بانکی", "UCP 600، ماده ۱۴(ب) — ICC", "https://library.iccwbo.org/content/tfb/RULES/tfb-ucp600-rules.htm", "official", "حداکثر ۵ روزِ بانکی پس از روزِ ارائه."),
    _p("insurance_cover_pct", "حداقلِ پوششِ بیمهٔ CIF/CIP نسبت به ارزشِ فاکتور", 110, "", "٪", "Incoterms 2020 و UCP 600 ماده ۲۸(و)", "https://iccwbo.org/business-solutions/incoterms-rules/incoterms-2020/", "official",
       "ماشین‌حسابِ قیمتِ صادراتی بیمه را ۱۱۰٪ ارزشِ CIF حساب می‌کند."),
    _p("export_fx_deadline_days", "مهلتِ پیش‌فرضِ رفعِ تعهدِ ارزیِ صادراتی (فقط برای زمان‌بندی)", 120, "", "روز", "حدسِ ما؛ مهلتِ قانونی را از بخشنامهٔ جاریِ بانک مرکزی/سازمانِ توسعهٔ تجارت بخوانید", "", "guess",
       "این عدد فقط برای پیشنهادِ تاریخِ سررسید است و مهلتِ قانونی نیست؛ مهلت‌ها بارها تمدید و تغییر کرده‌اند. در ثبتِ هر تعهد تاریخِ واقعی را وارد کنید."),
    _p("export_tax_exemption_min_return_pct", "حداقلِ رفعِ تعهد برای معافیتِ مالیاتیِ صادرات (گزارش‌شده)", 70, "", "٪", "خبرِ کارگروه بازگشت ارز صادراتی (مرداد ۱۴۰۴) / سپیدار: مالیات صادرات", "https://www.sepidarsystem.com/blog/export-tax", "secondary",
       "طبقِ خبرها از مرداد ۱۴۰۴ برخورداری از معافیتِ ماده ۱۴۱ منوط به رفعِ تعهدِ حداقل ۷۰٪ بوده؛ متنِ رسمیِ جاری را از سازمان امور مالیاتی بگیرید."),
    _p("commercial_card_validity_commercial_years", "اعتبارِ کارتِ بازرگانیِ تجاری/خدماتی/موردی", 1, "", "سال", "سپیدار: کارت بازرگانی (به‌روزرسانی ۲ شهریور ۱۴۰۵)", "https://www.sepidarsystem.com/blog/commercial-cards", "secondary", "تمدید دست‌کم ۳۰ روز پیش از انقضا شروع شود."),
    _p("commercial_card_validity_production_years", "اعتبارِ کارتِ بازرگانیِ تولیدی/صنعتی", 5, "", "سال", "سپیدار: کارت بازرگانی", "https://www.sepidarsystem.com/blog/commercial-cards", "secondary", "هر سال باید در اتاقِ بازرگانی تأیید شود."),
    _p("order_registration_validity_months", "اعتبارِ پیش‌فرضِ ثبت سفارش (فقط برای یادآوری)", 6, "", "ماه", "منبعِ قطعی پیدا نشد؛ بخشنامهٔ جاریِ وزارتِ صمت/سامانهٔ جامع تجارت", "https://ntsw.ir", "guess",
       "مدتِ اعتبار و تمدیدِ ثبت سفارش بارها تغییر کرده؛ تاریخِ انقضای واقعی را از سامانه بخوانید و در پرونده وارد کنید."),
    _p("fx_options_note", "روش‌های رفعِ تعهدِ ارزیِ صادرات (طبقِ خبرهای ۱۴۰۴ تا ۱۴۰۵)", None, "فروش در بازار/سامانهٔ رسمیِ ارز، فروش به بانک یا صرافیِ مجاز، مصرف برای واردات خود، واگذاریِ کوتاژ، تهاتر/ارزِ دیگران بدون انتقالِ ارز، سپردهٔ ارزی",
       "", "عصر ایران (۳۰ خرداد ۱۴۰۵)؛ دنیای اقتصاد", "https://www.asriran.com/fa/amp/news/1171700", "secondary", "بخشنامه‌ها مدام عوض می‌شوند؛ فهرست راهنماست، نه حکمِ حقوقی."),
    _p("fx_supply_note", "محلِ تأمینِ ارزِ واردات (اطلاعیهٔ ۱۹ خرداد ۱۴۰۵)", None, "برای ≈۲۵۷۰ ردیفِ تعرفه امکانِ «معاملهٔ مستقیم/غیرمستقیم» در مرکز مبادلهٔ ارز و طلا؛ هنگامِ ثبتِ درخواست محلِ تأمین = مرکز مبادلهٔ ارز و طلا، نوعِ نرخ = آزاد",
       "", "باشگاه خبرنگاران جوان (YJC): اطلاعیهٔ بانک مرکزی از طریق سامانهٔ جامع تجارت، ۱۹ خرداد ۱۴۰۵", "https://www.yjc.ir/fa/news/9095805/", "secondary", "قاعده‌های تأمینِ ارز زود به زود عوض می‌شوند؛ از بانکِ عامل بپرسید."),
    _p("customs_lanes_note", "مسیرهای ترخیص (سبز/زرد/قرمز)", None, "گمرک بر پایهٔ مدیریتِ ریسک مسیر را تعیین می‌کند: سبز ⇐ حداقلِ کنترل، زرد ⇐ بررسیِ اسناد و ارزش، قرمز ⇐ ارزیابیِ کالا و کنترلِ دقیق", "",
       "همشهری آنلاین (۹ بهمن ۱۴۰۲)؛ مهر", "https://www.hamshahrionline.ir/news/828710", "secondary", "تعریف‌ها در منابع کمی متفاوت است؛ آنچه مهم است: مسیر را کارشناسِ گمرک تعیین می‌کند و پیش‌بینی‌پذیر نیست."),
    _p("eaeu_fta_in_force", "توافقِ تجارتِ آزادِ ایران و اتحادیهٔ اقتصادیِ اوراسیا", None, "اجرایی از ۱۵ مه ۲۰۲۵ (جایگزینِ توافقِ موقتِ ۲۰۱۹)؛ ترجیحاتِ تعرفه‌ای برای حدود ۹۰٪ کالاها", "", "کمیسیونِ اقتصادیِ اوراسیا", "https://eec.eaeunion.org/en/news/eaes-iran-vstupilo-v-silu-polnoformatnoe-soglashenie-o-svobodnoy-torgovle-/", "official",
       "برای بهره از تعرفهٔ ترجیحی گواهیِ مبدأِ مناسب لازم است؛ فهرستِ کالا و نرخ‌ها را از متنِ توافق بخوانید.", False),
    _p("hs_edition", "ویرایشِ جاریِ HS", None, "HS 2022 (۱۲۲۸ سرفصلِ چهاررقمی)", "", "WCO", "https://www.wcoomd.org/en/topics/nomenclature/overview/what-is-the-harmonized-system.aspx", "official", "کدهای شش‌رقمیِ بین‌المللی؛ هر کشور ارقامِ بعدی را خودش اضافه می‌کند (ایران ۸ رقمی)."),
    _p("hs_next_edition", "ویرایشِ بعدیِ HS", None, "HS 2028 از ۱ ژانویهٔ ۲۰۲۸ (۱٬۲۲۹ سرفصل، ۵٬۸۵۲ زیرسرفصل)", "", "WCO", "https://www.wcoomd.org/en/topics/nomenclature/instrument-and-tools/hs-nomenclature-2028-edition/amendments-effective-from-1-january-2028.aspx", "official",
       "HS ۲۰۲۷ در کار نیست؛ اصلاحاتِ دورهٔ هفتم از ۲۰۲۸ اجرا می‌شود. تا آن زمان جدولِ تطبیقِ WCO را بگیرید.", False),
    _p("container_efficiency_pct", "بازدهِ پیش‌فرضِ چینش در کانتینر", 85, "", "٪", "تصمیمِ طراحی (قاعدهٔ سرانگشتی)", "", "guess", "بسته‌بندیِ نامنظم بازده را کم می‌کند؛ با فورواردر تأیید کنید."),
    _p("rates_stale_days", "پس از چند روز نرخِ ارز «کهنه» به‌شمار می‌آید", 7, "", "روز", "تصمیمِ طراحی", "", "guess", "فقط برای هشدارِ درون‌برنامه‌ای.", False),
]


def seed_countries(get, refresh: bool = False) -> int:
    """کشورها را می‌سازد؛ برمی‌گرداند تعدادِ ساخته‌شده/به‌روزشده."""
    C = get("Country")
    n = 0
    for i2, i3, fa, en, region, cur in COUNTRIES:
        defaults = {"iso3": i3, "name_fa": fa, "name_en": en, "region": region, "currency_code": cur, "note_fa": COUNTRY_NOTES.get(i2, "")}
        obj, created = C.objects.get_or_create(iso2=i2, defaults=defaults)
        if not created and refresh:
            for k, v in defaults.items():
                setattr(obj, k, v)
            obj.save()
        n += int(created)
    return n


def seed_currencies(get, refresh: bool = False) -> int:
    """ارزها را می‌سازد."""
    C = get("Currency")
    n = 0
    for order, (code, fa, en, sym, dec) in enumerate(CURRENCIES):
        defaults = {"name_fa": fa, "name_en": en, "symbol": sym, "decimals": dec, "sort": order * 10}
        obj, created = C.objects.get_or_create(code=code, defaults=defaults)
        if not created and refresh:
            for k, v in defaults.items():
                setattr(obj, k, v)
            obj.save()
        n += int(created)
    return n


def seed_incoterms(get, refresh: bool = False) -> int:
    """۱۱ قاعدهٔ اینکوترمز ۲۰۲۰ را می‌سازد."""
    M = get("Incoterm")
    n = 0
    for code, en, fa, mode, rank, summary, risk, cost, ins, duties, comps, advice in INCOTERMS:
        defaults = {"name_en": en, "name_fa": fa, "mode": mode, "rank": rank, "summary_fa": summary, "risk_transfer_fa": risk, "cost_transfer_fa": cost,
                    "insurance_fa": ins, "duties": duties, "components": comps, "advice_fa": advice}
        obj, created = M.objects.get_or_create(code=code, defaults=defaults)
        if not created and refresh:
            for k, v in defaults.items():
                setattr(obj, k, v)
            obj.save()
        n += int(created)
    return n


def seed_containers(get, refresh: bool = False) -> int:
    """نوع‌های کانتینر/واحدِ بارگیری را می‌سازد."""
    M = get("ContainerType")
    n = 0
    for code, fa, l, w, h, vol, payload, src, note, sort in CONTAINERS:
        defaults = {"name_fa": fa, "length_m": Decimal(l), "width_m": Decimal(w), "height_m": Decimal(h), "volume_cbm": Decimal(vol), "max_payload_kg": payload,
                    "source": src, "note_fa": note, "sort": sort}
        obj, created = M.objects.get_or_create(code=code, defaults=defaults)
        if not created and refresh:
            for k, v in defaults.items():
                setattr(obj, k, v)
            obj.save()
        n += int(created)
    return n


def seed_params(get, refresh: bool = False) -> int:
    """پارامترهای مقرراتی را (با منبع و تاریخِ بررسی) می‌سازد. ویرایش‌های ادمین فقط با refresh بازنویسی می‌شود."""
    M = get("RegParam")
    n = 0
    for key, title, num, text, unit, src, url, conf, note, vol in REGPARAMS:
        defaults = {"title_fa": title, "value_num": num, "value_text": text, "unit": unit, "source_title": src, "source_url": url, "last_checked": CHECKED,
                    "confidence": conf, "note_fa": note, "volatile": vol}
        obj, created = M.objects.get_or_create(key=key, defaults=defaults)
        if not created and refresh:
            for k, v in defaults.items():
                setattr(obj, k, v)
            obj.save()
        n += int(created)
    return n


def read_pairs(filename: str) -> dict[str, str]:
    """فایلِ `کد|متن` از `seed_data/` را می‌خواند (خط‌های خالی و «#» نادیده)؛ خروجی: دیکشنریِ کد ⇐ متن."""
    out: dict[str, str] = {}
    for line in (DATA / filename).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "|" in line:
            code, text = line.split("|", 1)
            out[code.strip()] = text.strip()
    return out


def seed_hs(get, refresh: bool = False) -> dict:
    """بخش‌ها، فصل‌ها و سرفصل‌های چهاررقمیِ HS 2022 را از `seed_data/hs2022_en.json` می‌سازد و نامِ فارسی را از `seed_data/hs_headings_fa.txt` + `hs_headings_fa2.txt`، کلیدواژه‌ها را از `hs_keywords_fa.txt` و نامِ بخش/فصل را از `SECTIONS_FA/CHAPTERS_FA` می‌گذارد."""
    from .seed_hs_fa import CHAPTERS_FA, SECTIONS_FA

    S, Ch, H = get("HsSection"), get("HsChapter"), get("HsHeading")
    raw = json.loads((DATA / "hs2022_en.json").read_text(encoding="utf-8"))
    fa_h = read_pairs("hs_headings_fa.txt")
    fa_h.update({k: v for k, v in read_pairs("hs_headings_fa2.txt").items() if k not in fa_h})
    # مهاجرتِ ۰۰۰۲ با مدلِ تاریخیِ پیش از افزودنِ keywords_fa اجرا می‌شود؛ کلیدواژه‌ها را مهاجرتِ ۰۰۰۵ می‌گذارد
    kw_h = read_pairs("hs_keywords_fa.txt") if any(f.name == "keywords_fa" for f in H._meta.get_fields()) else {}
    extra = (lambda code: {"keywords_fa": kw_h.get(code, "")}) if kw_h else (lambda code: {})
    made = {"sections": 0, "chapters": 0, "headings": 0}
    secs = {}
    for i, s in enumerate(raw["sections"]):
        obj, created = S.objects.get_or_create(code=s["code"], defaults={"name_en": s["name_en"].strip(), "name_fa": SECTIONS_FA.get(s["code"], ""), "order": i + 1})
        if not created and refresh:
            obj.name_en, obj.name_fa, obj.order = s["name_en"].strip(), SECTIONS_FA.get(s["code"], obj.name_fa), i + 1
            obj.save()
        secs[s["code"]] = obj
        made["sections"] += int(created)
    chs = {}
    for code, sec, name in raw["chapters"]:
        defaults = {"section": secs[sec], "name_en": name, "name_fa": CHAPTERS_FA.get(code, "")}
        obj, created = Ch.objects.get_or_create(code=code, defaults=defaults)
        if not created and refresh:
            obj.section, obj.name_en, obj.name_fa = secs[sec], name, CHAPTERS_FA.get(code, obj.name_fa)
            obj.save()
        chs[code] = obj
        made["chapters"] += int(created)
    existing = set(H.objects.values_list("code", flat=True))
    bulk = []
    for code, name in raw["headings"]:
        if code[:2] not in chs:
            continue
        if code in existing:
            if refresh:
                H.objects.filter(code=code).update(name_en=name, name_fa=fa_h.get(code, ""), **extra(code))
            continue
        bulk.append(H(code=code, chapter=chs[code[:2]], name_en=name, name_fa=fa_h.get(code, ""), **extra(code)))
    H.objects.bulk_create(bulk, batch_size=500)
    made["headings"] = len(bulk)
    return made
