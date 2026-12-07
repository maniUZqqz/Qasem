"""اینکه هر بندِ دانش (و هر کمپین) دربارهٔ کدام محصول است.

Which product a piece of knowledge (and a campaign) is about.

The growth engine started as NMarketing's own lead-finder. The owner also sells his own product «چغر» (Chagher) to gym owners and personal
trainers, so every knowledge item and every campaign now carries a ``product``: the AI writer and the templates only ever see the knowledge
of the campaign's product (a Chagher message never talks about posters and videos, an NM message never about workout plans).

The sender identity (name, company, phone, opt-out line) is still one set in «تنظیماتِ جذب مشتری»: change it there before a Chagher campaign.
"""
from __future__ import annotations

DEFAULT = "nm"
PRODUCTS = {
    "nm": {
        "label": "NMarketing (آپ‌مارکت)", "short": "NM", "option": "NMarketing (آپ‌مارکت)",
        "writer_hint": "نویسندهٔ هوشمند فقط دانشِ همین محصول را می‌بیند.",
        "knowledge_subtitle": "آنچه آپ‌مارکت واقعاً دارد و می‌تواند، با زبانِ خودتان. نویسندهٔ هوشمند فقط به همین‌ها (و اطلاعاتِ خودِ لید) تکیه می‌کند و چیزی از خودش نمی‌سازد.",
        "knowledge_alert": {"tone": "info", "title": "این متن‌ها از کجا آمده‌اند؟",
                            "text": "از خودِ محصول و سایتِ عمومیِ آن (صفحهٔ قیمت‌ها، صفحهٔ اصلی، فهرستِ قابلیت‌های پنل). هیچ قیمت، عدد، نظرِ مشتری یا نتیجهٔ فروشی از خودمان ننوشته‌ایم. "
                                    "چیزهایی که فقط ابزارِ داخلی‌اند (مثل سایت‌ساز) غیرفعال گذاشته شده‌اند تا شما تصمیم بگیرید به مشتری وعده‌اش را بدهید یا نه."},
    },
    "chagher": {
        "label": "چغر (دستیار هوش مصنوعیِ مربی‌ها)", "short": "چغر", "option": "چغر (برای مربی‌ها و باشگاه‌ها)",
        "writer_hint": "نویسندهٔ هوشمند فقط دانشِ چغر را می‌بیند؛ امضای پیام (نام و شرکتِ فرستنده) از «تنظیمات» می‌آید.",
        "knowledge_subtitle": "آنچه چغر واقعاً دارد و می‌تواند، فقط از سایتِ عمومیِ chagher.ir. نویسندهٔ هوشمندِ کمپین‌های چغر فقط به همین‌ها (و اطلاعاتِ خودِ لید) تکیه می‌کند.",
        "knowledge_alert": {"tone": "warn", "title": "آنچه تأیید نشده، فعال نیست",
                            "text": "هر جمله‌ای که این‌جا فعال است از سایتِ عمومیِ chagher.ir آمده. قیمتِ بسته (واحد و عدد)، آمارِ صفحهٔ اصلی (٪ رضایت، تعدادِ برنامه…) و نامِ کاربریِ اینستاگرام تأیید نشده‌اند: "
                                    "قیمت خالی و آن دو مورد غیرفعال‌اند و تا شما تأیید نکنید در هیچ پیامی نمی‌آیند. امضای پیام (نام و شرکتِ فرستنده) از «تنظیماتِ جذب مشتری» می‌آید؛ پیش از کمپینِ چغر آن را بررسی کنید."},
    },
}


def normalize(value) -> str:
    """یکدست‌سازی (متدِ «normalize»)

    ورودی: value؛ خروجی: str.
    """
    v = str(value or "").strip().lower()
    return v if v in PRODUCTS else DEFAULT


def valid(value) -> bool:
    """آیا مقدار یکی از محصول‌های شناخته‌شده است؟

    ورودی: value؛ خروجی: bool.
    """
    return str(value or "").strip().lower() in PRODUCTS


def keys() -> list[str]:
    """کلیدِ همهٔ محصول‌های شناخته‌شده (برای ChoiceFieldِ سریالایزرها؛ هیچ کلیدی در جای دیگر ثابت نیست).
    خروجی: list[str].
    """
    return list(PRODUCTS)


def public() -> list[dict]:
    """فهرستِ محصول‌ها را برای نمایش به API برمی‌گرداند: کلید، برچسب، کوتاه و متن‌های رابط (نکتهٔ نویسنده، زیرعنوان و هشدارِ صفحهٔ دانش).

    متن‌های رابط داده‌اند، نه شاخه‌ای در کدِ رابط؛ رابطِ کاربری برای هیچ محصولی «if» ندارد.
    خروجی: list[dict].
    """
    return [{"key": k, **v} for k, v in PRODUCTS.items()]


def of_seed_key(seed_key: str) -> str:
    """کلیدِ «of seed»

    ورودی: seed_key؛ خروجی: str.
    فراخوانی‌شده از: آزمون‌ها.
    """
    return "chagher" if str(seed_key or "").startswith("chagher_") else DEFAULT
