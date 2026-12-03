"""منبع‌های ثبت‌شدهٔ محتوای آموزشی (عنوان، نشانی، تاریخِ آخرین بررسی و میزانِ اطمینان) و سازندهٔ «حقیقتِ متغیر».

هر درس که به چیزی اشاره می‌کند که مدام عوض می‌شود (نرخ، مهلت، روال)، آن را با `fact(...)` به منبعش وصل می‌کند تا کاربر ببیند «این از کجا آمده و کی بررسی شده».
`checked_on` همه‌جا تاریخِ میلادیِ بررسی است؛ همین تاریخ در RESEARCH-fa.md هم آمده است.
"""
from __future__ import annotations

CHECKED = "2026-12-03"  # ۱۴۰۵/۰۹/۱۲

#: کلید ⇐ (عنوان، نشانی، اطمینان: official | secondary | general)
SOURCES: dict[str, tuple[str, str, str]] = {
    "sepidar_card": ("سپیدار: کارت بازرگانی (به‌روزرسانی ۲ شهریور ۱۴۰۵)", "https://www.sepidarsystem.com/blog/commercial-cards/", "secondary"),
    "sepidar_ntsw": ("سپیدار: سامانهٔ جامع تجارت (به‌روزرسانی ۵ مرداد ۱۴۰۵)", "https://www.sepidarsystem.com/blog/ntsw-iran-guide/", "secondary"),
    "ntsw": ("سامانهٔ جامع تجارت ایران (ntsw.ir)", "https://ntsw.ir", "official"),
    "mehr_fx_obligation": ("مهر: آستانهٔ رفع تعهد ارزی (۲۱ تیر ۱۴۰۵)", "https://www.mehrnews.com/news/6886003/", "secondary"),
    "yjc_fx_supply": ("باشگاه خبرنگاران جوان: مسیر جدید تأمین ارز واردات (۱۹ خرداد ۱۴۰۵)", "https://www.yjc.ir/fa/news/9095805/", "secondary"),
    "mehr_vat_base": ("مهر: مبنای محاسبهٔ گمرکی کالاها (۲۰ اردیبهشت ۱۴۰۴)", "https://www.mehrnews.com/news/6462161/", "secondary"),
    "customs_law14": ("قانون امور گمرکی، ماده ۱۴ (ارزش گمرکی)", "https://davoudabadi.ir/page/2546317/ماده-14-قانون-امور-گمرکی", "official"),
    "hamshahri_lanes": ("همشهری آنلاین: مسیرهای ترخیص", "https://www.hamshahrionline.ir/news/828710", "secondary"),
    "mehr_coi": ("مهر: گواهی بازرسی در مبدأ برای کالاهای اساسی (۱۷ اسفند ۱۴۰۴)", "https://www.mehrnews.com/news/6768491/", "secondary"),
    "icc_incoterms": ("ICC: Incoterms 2020", "https://iccwbo.org/business-solutions/incoterms-rules/incoterms-2020/", "official"),
    "icc_ucp": ("ICC: UCP 600", "https://library.iccwbo.org/content/tfb/RULES/tfb-ucp600-rules.htm", "official"),
    "wco_hs": ("WCO: What is the Harmonized System", "https://www.wcoomd.org/en/topics/nomenclature/overview/what-is-the-harmonized-system.aspx", "official"),
    "wco_hs2028": ("WCO: HS 2028 amendments", "https://www.wcoomd.org/en/topics/nomenclature/instrument-and-tools/hs-nomenclature-2028-edition/amendments-effective-from-1-january-2028.aspx", "official"),
    "eaeu_fta": ("کمیسیون اقتصادی اوراسیا: توافق تجارت آزاد با ایران", "https://eec.eaeunion.org/en/news/eaes-iran-vstupilo-v-silu-polnoformatnoe-soglashenie-o-svobodnoy-torgovle-/", "official"),
    "itc_trademap": ("ITC: Trade Map", "https://intracen.org/resources/tools/trade-map", "official"),
    "un_comtrade": ("UN Comtrade Database (آمارِ رسمیِ تجارتِ کالا)", "https://comtradeplus.un.org", "official"),
    "itc_macmap": ("ITC: Market Access Map", "https://intracen.org/resources/tools/market-access-map", "official"),
    "ofac_summary": ("Morgan Lewis: OFAC و «Operation Economic Outcast» (مهر ۱۴۰۵ / اکتبر ۲۰۲۶)", "https://www.morganlewis.com/pubs/2026/10/ofac-further-intensifies-iran-sanctions-under-operation-economic-outcast", "secondary"),
    "egfi": ("روزنامهٔ تعادل: صندوق ضمانت صادرات", "https://www.taadolnewspaper.ir/fa/news/132764/صندوق-ضمانت-صادرات-دولتی", "secondary"),
    "free_zones_law": ("قانون چگونگی اداره مناطق آزاد تجاری ـ صنعتی (مرکز پژوهش‌های مجلس)", "https://rc.majlis.ir/fa/law/show/92283", "official"),
    "free_zones_stat": ("دنیای اقتصاد: لغو ثبت سفارش برای ورود به مناطق آزاد و ثبت آماری (۹ خرداد ۱۴۰۰)", "https://donya-e-eqtesad.com/fa/tiny/news-3768620", "secondary"),
    "chamber_origin": ("اتاق بازرگانی ایران: گواهی مبدأ", "https://icc-iran.com/articles/391/download", "secondary"),
    "ekhtebar_exim_regs": ("آیین‌نامهٔ اجرایی قانون مقررات صادرات و واردات (ماده ۱۰ و مواد معافیت؛ متنِ حقوقیِ قدیمی‌تر)", "https://www.ekhtebar.ir/آیین-نامه-اجرایی-قانون-مقررات-صادرات-و/", "secondary"),
    "ekhtebar_exim_law": ("قانون مقررات صادرات و واردات (ماده ۳: لزومِ کارتِ بازرگانی برای معاملهٔ تجاری)", "https://www.ekhtebar.ir/قانون-مقررات-صادرات-و-واردات/", "secondary"),
    "ekhtebar_border_trade": ("آیین‌نامهٔ اجرایی قانون ساماندهی و نظارت بر تجارت مرزی (کولبری و ملوانی)؛ مصوبهٔ هیئت وزیران ۱۴۰۳/۱۱/۷", "https://www.ekhtebar.ir/آیین-نامه-اجرایی-موضوع-تبصره-۱-ماده-۱-و/", "secondary"),
    "general": ("دانشِ عمومیِ تجارتِ بین‌الملل (چند منبعِ معتبرِ آموزشی؛ باید در عمل با مرجعِ رسمی سنجیده شود)", "", "general"),
}


def fact(text: str, source: str, note: str = "") -> dict:
    """یک «حقیقتِ متغیر» برای درس می‌سازد: {text, source_title, source_url, checked_on, confidence}.

    ورودی: متنِ حقیقت، کلیدِ منبع در SOURCES، و توضیحِ اختیاری. خروجی: دیکشنری برای فیلدِ JSON درس.
    """
    title, url, conf = SOURCES[source]
    return {"text": text + (f" ({note})" if note else ""), "source_title": title, "source_url": url, "checked_on": CHECKED, "confidence": conf}
