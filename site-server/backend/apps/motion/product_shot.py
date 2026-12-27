"""«عکسِ واقعیِ محصول در موشن»: وقتی ایده از یکی از محصول‌های فروشگاه حرف می‌زند، صحنهٔ معرفیِ همان محصول با عکسِ خودش می‌آید.

پیش از این موشنِ هوشمند فقط نوشته بود (موشنِ ۸۸ اباوان، ۱۴۰۵/۱۰/۰۵) چون مدلِ متن اجازهٔ انتخابِ تصویر ندارد. این‌جا بی هوش مصنوعی و فقط
با مقایسهٔ واژه‌های نامِ محصول با متنِ ایده، محصول پیدا می‌شود؛ چیزی ساخته نمی‌شود و اگر محصولی به‌روشنی نام برده نشده باشد طرح دست نمی‌خورد.

استفاده: `apps.motion.ai.script_from_idea`. آزمون: `apps.motion.tests_product_shot`.
"""
from __future__ import annotations

import logging
import re

from apps.common.fatext import fa_text_digits, normalize

logger = logging.getLogger(__name__)

MAX_PRODUCTS = 600
#: واژه‌هایی که در نامِ خیلی از کالاها هست و به‌تنهایی نشانهٔ محصول نیست
_COMMON = frozenset("و با در از به برای یا بدون مدل نوع کد عدد بسته پلیمری پلی اتیلن هوش مصنوعی نر ماده سریع the and for with model".split())
_WORD = re.compile(r"[\w]+", re.UNICODE)


def _words(text: str) -> list[str]:
    """واژه‌های یکدست‌شدهٔ متن (نیم‌فاصله = فاصله)، بی واژه‌های بسیار کوتاه و عمومی. خروجی: فهرستِ str."""
    # نیم‌فاصله پیش از normalize فاصله می‌شود: آن تابع «لی‌فلت» را «لیفلت» می‌کند و «شیر انشعاب لی فلت» پیدا نمی‌شد (موشنِ ۹۹ عکسِ کالای دیگری داشت)
    clean = normalize(str(text or "").replace("\u200c", " "))
    return [w for w in _WORD.findall(clean) if len(w) >= 3 and w not in _COMMON]


def product_in_idea(store, idea: str):
    """محصولی که ایده نامش را می‌برد. ورودی: فروشگاه، متنِ ایده؛ خروجی: Product یا None.

    همهٔ واژه‌های اصلیِ نام باید در ایده باشد (نامِ یک‌واژه‌ای هم کامل)؛ بینِ چند نامزد، نامِ کامل‌تر برنده است («آبپاش گیربکسی» نه «آبپاش»).
    برای نام‌های بلند (چهار واژه یا بیشتر) سه‌چهارمِ واژه‌ها کافی است.
    """
    from apps.products.models import Product

    said = set(_words(idea))
    if not said or getattr(store, "pk", None) is None:
        return None
    best, best_score = None, 0.0
    for product in Product.objects.filter(store=store, is_available=True).only("id", "name", "store_id")[:MAX_PRODUCTS]:
        words = list(dict.fromkeys(_words(product.name)))
        if not words:
            continue
        hit = sum(1 for w in words if w in said)
        share = hit / len(words)
        if share == 1.0 or (len(words) >= 4 and hit >= 3 and share >= 0.75):
            score = hit + share
            if score > best_score:
                best, best_score = product, score
    return best


def main_image_ref(product) -> str:
    """نشانیِ داخلیِ عکسِ اصلیِ محصول برای موشن («pimg:ID»)؛ بی‌عکس ⇒ ''."""
    row = product.images.order_by("-is_main", "order", "id").first()
    return f"pimg:{row.pk}" if row and getattr(row.image, "name", "") else ""


#: یکای ستون‌های جدولِ سایز به فارسی: «سایز لوله (mm)» ⇒ «سایز لوله: … میلی‌متر»
_UNITS = {"mm": "میلی‌متر", "cm": "سانتی‌متر", "m": "متر", "in": "اینچ", "inch": "اینچ", "bar": "بار", "kg": "کیلوگرم", "l": "لیتر"}
_UNIT_KEY = re.compile(r"\s*\(([A-Za-z]{1,4})\)\s*$")
FACT_MAX = 34


def short_fact(key: str, value: str) -> str:
    """یک مشخصه به شکلی که در یک برچسبِ کوتاهِ ویدو خوانده شود. ورودی: نامِ ویژگی، مقدار؛ خروجی: str یا ''.

    فهرستِ بلندِ سایزها بازه می‌شود («سایز لوله: ۶۳ تا ۱۱۰ میلی‌متر»)، یکای انگلیسی فارسی، و چیزی که باز هم بلند بماند نمی‌آید (نصفه بریده نمی‌شود)."""
    from apps.design_studio.products import _cell_number

    unit = ""
    m = _UNIT_KEY.search(key)
    if m and m.group(1).lower() in _UNITS:
        unit, key = " " + _UNITS[m.group(1).lower()], key[: m.start()].strip()
    cells = [c.strip() for c in value.split("،") if c.strip()]
    if unit.strip() == "اینچ":                                       # «21/2» در جدولِ سایت یعنی «2 1/2» (ده‌ونیم اینچ کسی نمی‌نویسد)
        cells = [re.sub(r"^(\d)(1/2|1/4|3/4)$", r"\1 \2", c) for c in cells]
    sizes = bool(cells) and all(re.match(r"^\d[\d ./]*$", c) for c in cells)
    if sizes and not unit and any("/" in c for c in cells) and any("/" not in c and float(c.split()[0]) >= 10 for c in cells):
        return ""                                                    # «۱۲، ۱/۲، ۳/۴، ۱۶» دو یکای قاطی است؛ «سر اول: ۱/۲ تا ۲۰» را کسی نمی‌فهمد
    if len(cells) > 2 and sizes:
        value = f"{cells[0]} تا {cells[-1]}"
    elif len(cells) == 2:
        value = " و ".join(sorted(cells, key=_cell_number) if sizes and None not in map(_cell_number, cells) else cells)
    elif cells:
        value = "، ".join(cells)
    said = set(normalize(value).split())
    # «نازل: دو نازل برنجی» روی پوستر «نازل دو نازل برنجی» خوانده می‌شد؛ مقداری که نامِ ویژگی را دارد خودش کامل است
    text = value if not unit and all(w in said for w in normalize(key).split()) else f"{key}: {value}{unit}"
    return fa_text_digits(text) if len(text) <= FACT_MAX else ""     # رقمِ نامِ لاتین («PE100») لاتین می‌ماند


def product_facts(product, limit: int = 3) -> list[str]:
    """چند ویژگیِ کوتاهِ ثبت‌شده که به کارِ خریدار می‌آید («جنس: پلی‌پروپیلن») برای زیرِ عکس. ورودی: محصول، سقف؛ خروجی: فهرستِ str (شاید خالی).

    پالایش همان است که کاتالوگ و اسلاید دارند (``design_studio.products.buyer_specs``): گروهِ کالا، نمونه‌کد، شمارِ سایز، نشانیِ سایت و یادداشتِ داخلی
    مشخصه‌ی فروش نیستند (موشنِ ۹۱ اباوان زیرِ عکس «نمونه کد کالا: ۳۵۵۲۰۰۰-…» نوشته بود)."""
    from apps.design_studio.products import buyer_specs

    row = {"price": product.price, "category": product.category.name if product.category_id else "",
           "attrs": [[a.key, re.sub(r"\s+", " ", str(a.value or "")).strip()] for a in product.attributes.all()[:20]]}
    out: list[str] = []
    for key, value in buyer_specs(row, 12, codes=False):
        if key.startswith(("تعدادِ سایز", "وزن", "گروه")) or re.search(r"https?://|www\.", value):
            continue
        text = short_fact(key, value)
        if text:
            out.append(text)
        if len(out) >= limit:
            break
    return out


def facts_line(product) -> str:
    """دانسته‌های واقعیِ محصول برای پرامپتِ موشن: نام، توضیحِ کوتاه و مشخصاتِ خریدار. بی‌محصول ⇒ ''.

    بی این خط مدل برای هر کالایی «دوامِ بیشتر، نصبِ آسان» می‌نوشت (موشنِ ۹۱)."""
    if product is None:
        return ""
    about = re.sub(r"\s+", " ", " ".join(x for x in [str(product.short_description or ""), str(product.description or "")] if x)).strip()
    specs = "؛ ".join(product_facts(product, limit=6))
    return f"Product facts (the only facts you may state about it): {product.name}. {about[:700]}" + (f" | {specs}" if specs else "")


def with_product_photo(scenes: list, store, idea: str) -> list:
    """به طرحی که تصویر ندارد صحنهٔ محصول با عکسِ واقعی می‌افزاید (یا عکس را در صحنهٔ محصولِ موجود می‌گذارد).

    ورودی: صحنه‌ها، فروشگاه، ایده؛ خروجی: صحنه‌ها. هر خطا ⇒ همان صحنه‌های ورودی؛ موشن به خاطرِ عکس نمی‌افتد.
    """
    try:
        has_picture = any(isinstance(sc, dict) and any(sc.get(k) for k in ("image", "screenshot", "before_image", "after_image")) for sc in scenes)
        if has_picture:
            return scenes
        product = product_in_idea(store, idea)
        ref = main_image_ref(product) if product is not None else ""
        if not ref:
            return scenes
        for sc in scenes:
            if isinstance(sc, dict) and sc.get("type") == "product":
                sc["image"] = ref
                return scenes
        shot = {"type": "product", "duration": 5, "name": str(product.name)[:100], "features": product_facts(product), "image": ref}
        return [*scenes[:1], shot, *scenes[1:]]
    except Exception as exc:  # noqa: BLE001 — عکسِ محصول اختیاری است
        logger.info("motion: product photo skipped (%s)", exc)
        return scenes
