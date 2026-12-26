"""«عکسِ واقعیِ محصول در موشن»: وقتی ایده از یکی از محصول‌های فروشگاه حرف می‌زند، صحنهٔ معرفیِ همان محصول با عکسِ خودش می‌آید.

پیش از این موشنِ هوشمند فقط نوشته بود (موشنِ ۸۸ اباوان، ۱۴۰۵/۱۰/۰۵) چون مدلِ متن اجازهٔ انتخابِ تصویر ندارد. این‌جا بی هوش مصنوعی و فقط
با مقایسهٔ واژه‌های نامِ محصول با متنِ ایده، محصول پیدا می‌شود؛ چیزی ساخته نمی‌شود و اگر محصولی به‌روشنی نام برده نشده باشد طرح دست نمی‌خورد.

استفاده: `apps.motion.ai.script_from_idea`. آزمون: `apps.motion.tests_product_shot`.
"""
from __future__ import annotations

import logging
import re

from apps.common.fatext import fa_digits, normalize

logger = logging.getLogger(__name__)

MAX_PRODUCTS = 600
#: واژه‌هایی که در نامِ خیلی از کالاها هست و به‌تنهایی نشانهٔ محصول نیست
_COMMON = frozenset("و با در از به برای یا بدون مدل نوع کد عدد بسته پلیمری پلی اتیلن هوش مصنوعی نر ماده سریع the and for with model".split())
_WORD = re.compile(r"[\w]+", re.UNICODE)


def _words(text: str) -> list[str]:
    """واژه‌های یکدست‌شدهٔ متن (نیم‌فاصله = فاصله)، بی واژه‌های بسیار کوتاه و عمومی. خروجی: فهرستِ str."""
    clean = normalize(str(text or "")).replace("\u200c", " ")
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


def product_facts(product, limit: int = 3) -> list[str]:
    """چند ویژگیِ کوتاهِ ثبت‌شدهٔ محصول («جنس: پلی‌پروپیلن») برای زیرِ عکس. ورودی: محصول، سقف؛ خروجی: فهرستِ str (شاید خالی)."""
    out: list[str] = []
    for row in product.attributes.all()[:20]:
        key, value = str(row.key or "").strip(), re.sub(r"\s+", " ", str(row.value or "")).strip()
        if not key or not value or re.search(r"https?://|www\.", value):
            continue
        text = f"{key}: {value}"
        if len(text) <= 34:
            out.append(fa_digits(text) if re.search(r"[\u0600-\u06FF]", value) else text)
        if len(out) >= limit:
            break
    return out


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
