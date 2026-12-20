"""شناسنامهٔ منبع‌ها و مجوزها — هر کلیپ و مدلِ کتابخانه به یکی از این منبع‌ها وصل است و مجوز/ارجاعش در پنل نشان داده می‌شود.

دو فهرست:
  * ``SOURCES`` — آنچه در کتابخانه هست و مجوزش اجازهٔ استفادهٔ تجاری می‌دهد (با متنِ ارجاع).
  * ``NOT_INCLUDED`` — منبع‌هایی که **عمداً** نیامده‌اند (غیرتجاری/ممنوعِ بازتوزیع/مجوزِ نامعلوم) و دلیلش.
کاربر می‌تواند فایل‌های خودش را بارگذاری کند؛ مسئولیتِ مجوزِ فایل‌های بارگذاری‌شده با خودِ اوست (در پنل اعلام می‌شود).

نمادهای اصلی: SOURCES، NOT_INCLUDED، LICENCES، source_row، licence_label، USER_UPLOAD_NOTICE.
"""
from __future__ import annotations

LICENCES = {
    "CMU-free-use": {"label": "CMU — آزاد در محصول (پژوهشی و تجاری)؛ فروشِ خودِ داده ممنوع", "commercial": True, "attribution_required": False,
                     "url": "https://mocap.cs.cmu.edu/info.php"},
    "CC-BY-4.0": {"label": "CC BY 4.0 — نیازمندِ ذکرِ نام", "commercial": True, "attribution_required": True,
                  "url": "https://creativecommons.org/licenses/by/4.0/"},
    "CC0-1.0": {"label": "CC0 1.0 — مالکیتِ عمومی", "commercial": True, "attribution_required": False,
                "url": "https://creativecommons.org/publicdomain/zero/1.0/"},
    "NM-Original": {"label": "NM Original — اختصاصیِ NM (برای همهٔ فروشگاه‌ها)", "commercial": True, "attribution_required": False, "url": ""},
    "user-upload": {"label": "بارگذاریِ کاربر — مجوز با خودِ بارگذارنده", "commercial": None, "attribution_required": False, "url": ""},
    "brand": {"label": "شخصیتِ برندِ فروشگاه", "commercial": True, "attribution_required": False, "url": ""},
}

SOURCES = [
    {"id": "cmu", "name": "CMU Graphics Lab Motion Capture Database", "url": "http://mocap.cs.cmu.edu", "licence": "CMU-free-use",
     "kind": "mocap", "included": True,
     "attribution": "The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217. "
                    "BVH conversion by Bruce Hahne (cgspeed.com).",
     "terms": "This data is free for use in research projects. You may include this data in commercially-sold products, "
              "but you may not resell this data directly, even in converted form.",
     "note_fa": "شرطِ CMU: استفاده در پروژه‌های پژوهشی آزاد است و می‌توان آن را داخلِ محصولِ فروشی به کار برد، اما فروشِ مستقیمِ خودِ داده "
                "(حتی تبدیل‌شده، مثلاً بستهٔ BVH) ممنوع است. پس حرکت‌ها برای ساختنِ ویدیو/انیمیشن و خروجی همراهِ مدل‌اند، نه برای فروشِ جدا. "
                "تبدیلِ BVH از Bruce Hahne. فقط کلیپ‌های گزیده و تمیزشده."},
    {"id": "100style", "name": "100STYLE (Mason, Starke, Komura)", "url": "https://doi.org/10.5281/zenodo.8127870", "licence": "CC-BY-4.0",
     "kind": "mocap", "included": True,
     "attribution": "100STYLE dataset — Ian Mason, Sebastian Starke, Taku Komura (2022), CC BY 4.0, https://doi.org/10.5281/zenodo.8127870",
     "note_fa": "۱۰۰ سبکِ راه‌رفتن؛ چند سبکِ گزیده (راه‌رفتن، دویدن، ایستادن). ذکرِ منبع الزامی است و در پنل نشان داده می‌شود."},
    {"id": "quaternius_ual", "name": "Quaternius Universal Animation Library (Standard)", "url": "https://quaternius.com/packs/universalanimationlibrary.html",
     "licence": "CC0-1.0", "kind": "keyframed", "included": True, "attribution": "Quaternius — CC0 1.0",
     "note_fa": "۴۵ انیمیشنِ دست‌کلیدی با مجوزِ CC0 (بدونِ کلیپ‌های سلاح/مرگ)."},
    {"id": "quaternius_chars", "name": "Quaternius animated characters (Poly Pizza)", "url": "https://poly.pizza/u/Quaternius", "licence": "CC0-1.0",
     "kind": "model", "included": True, "attribution": "Quaternius — CC0 1.0", "note_fa": "مدل‌های انسان‌نمای آماده و چند کلیپ؛ هر صفحه پیش از دریافت از نظرِ مجوز بررسی شده است."},
    {"id": "nm_original", "name": "NM Original (keyframed)", "url": "", "licence": "NM-Original", "kind": "keyframed", "included": True,
     "attribution": "NM — دست‌کلیدیِ اختصاصی", "note_fa": "حرکت‌های معرفیِ محصول، سخن‌گفتن، اشاره و تعارف که برای همین کتابخانه ساخته شده‌اند."},
]

NOT_INCLUDED = [
    {"name": "AMASS", "reason_fa": "مجوزِ غیرتجاری (و مدلِ SMPL غیرتجاری) — در کتابخانه نیامده."},
    {"name": "HumanML3D / KIT-ML (و مشتقاتِ KIT)", "reason_fa": "مبتنی بر AMASS/KIT؛ مجوزِ غیرتجاری یا بازتوزیع ممنوع."},
    {"name": "Bandai Namco Motion Dataset", "reason_fa": "CC BY-NC 4.0 (غیرتجاری)."},
    {"name": "Mixamo (فایل‌های خام)", "reason_fa": "بازتوزیعِ فایل‌های خام ممنوع است؛ کاربر می‌تواند فایلِ خودش را بارگذاری کند."},
    {"name": "LAFAN1 (Ubisoft)", "reason_fa": "CC BY-NC-ND 4.0."},
    {"name": "AIST++ / BEAT / ZEGGS / Talking With Hands", "reason_fa": "غیرتجاری یا مجوزِ دادهٔ منبع نامشخص."},
    {"name": "HDM05 (MPI)", "reason_fa": "CC BY-NC-SA 3.0."},
    {"name": "SFU Motion Capture / Truebones / Rokoko free pack", "reason_fa": "مجوزِ بازتوزیع نامعلوم یا محدود؛ بدونِ تأییدِ شفاف نیامده."},
    {"name": "مدل‌های متن‌به‌حرکت (MDM، MotionGPT، T2M-GPT، HY-Motion …)",
     "reason_fa": "وزن‌ها یا دادهٔ آموزشی (HumanML3D/AMASS) مجوزِ تجاریِ روشن ندارند؛ تولیدکنندهٔ متن‌به‌حرکت عمداً ساخته نشد. "
                  "اگر مدلی با وزن و دادهٔ کاملاً تجاریِ آزاد پیدا شود، قلابِ «generate» آماده است (kind=generated)."},
    {"name": "نمونه‌های VRM (Seed-san و …)", "reason_fa": "مجوزِ VRM Public License / هر مدل شرطِ جداگانه دارد؛ بارگذاریِ VRM پشتیبانی می‌شود و مجوزِ داخلِ فایل نشان داده می‌شود."},
]

USER_UPLOAD_NOTICE = ("فایلی که بارگذاری می‌کنید باید مجوزِ استفاده در محصولِ شما را داشته باشد؛ مسئولیتِ مجوز با شماست و "
                      "به‌صورتِ پیش‌فرض فقط برای خودتان دیده می‌شود.")


def source_row(source_id: str) -> dict | None:
    """ردیفِ منبع با شناسه یا None."""
    return next((s for s in SOURCES if s["id"] == source_id), None)


def licence_label(licence: str) -> str:
    """برچسبِ فارسیِ مجوز (نشناخته ⇒ خودِ مقدار)."""
    return LICENCES.get(licence, {}).get("label", licence or "—")


def public_sources() -> dict:
    """بسته‌ای برای صفحهٔ «منابع و مجوزها»: {sources، not_included، licences، upload_notice}."""
    return {"sources": SOURCES, "not_included": NOT_INCLUDED, "licences": LICENCES, "upload_notice": USER_UPLOAD_NOTICE}
