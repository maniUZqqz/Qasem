"""«استعلام قیمت»: قیمتِ صفرِ محصولی که قیمتش اصلاً منتشر نشده، «رایگان» نیست.

محصولی که از سایتِ خودِ مالک وارد شده (``apps.site_import``) و سایت قیمتش را ننوشته ``price = 0`` می‌گیرد و در ``marketing_notes`` عبارتِ «استعلام»
(«قیمت و موجودی در سایت منتشر نشده؛ مشتری را به استعلام هدایت کنید…») نوشته می‌شود. همین دو نشانه با هم یعنی «قیمت نامعلوم است». هر جایی که قیمت را
چاپ می‌کند (کاتالوگ، ارائه، کارتِ محصول در پنل، واقعیت‌های برنامهٔ بازاریابی) باید با همین تابع بپرسد، نه این‌که صفر را «رایگان» یا «۰ تومان» بنویسد.
قیمتِ صفرِ بدونِ این نشانه (مثلاً بستهٔ واقعاً رایگان) همان‌طور که بود می‌ماند.

وابستگی ندارد (فقط متن)؛ از هر جا بی‌خطر می‌شود صدا زد.
"""
from __future__ import annotations

#: واژه‌ای که ورودِ از سایت در یادداشتِ محصولِ بی‌قیمت می‌نویسد و قاعدهٔ «قیمت نامعلوم» به آن تکیه دارد
INQUIRY_WORD = "استعلام"
#: برچسبی که به‌جای قیمت چاپ می‌شود
INQUIRY_LABEL = "استعلام قیمت"


def is_inquiry(price, marketing_notes: str = "") -> bool:
    """آیا این محصول «قیمتش منتشر نشده» است؟ (قیمتِ صفر یا خالی + واژهٔ «استعلام» در یادداشتِ بازاریابی).

    ورودی: price (عدد/Decimal/رشته/None)، marketing_notes (متن)؛ خروجی: bool. قیمتِ مثبت هرگز «استعلام» نیست.
    """
    try:
        value = float(price) if price not in (None, "") else 0.0
    except (TypeError, ValueError):
        return False
    return value == 0.0 and INQUIRY_WORD in str(marketing_notes or "")


def product_is_inquiry(product) -> bool:
    """مثلِ ``is_inquiry`` برای یک شیء ``Product`` (یا هر چیزی با ``price`` و ``marketing_notes``)."""
    return is_inquiry(getattr(product, "price", None), getattr(product, "marketing_notes", ""))
