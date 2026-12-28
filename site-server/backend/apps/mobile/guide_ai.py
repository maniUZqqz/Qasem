"""آماده‌کردنِ «جواب‌های بهتر» با هوش مصنوعی، پیش از تماس (هیچ‌وقت وسطِ تماس).

`request(store, product)` کار را به صف می‌سپارد؛ سرورِ پردازش خاموش باشد در صفِ ماندگار می‌ماند (compute.deferred). هر جوابِ برگشته با
guide_check وارسی می‌شود و فقط جوابِ سالم در `ai_text` می‌نشیند؛ ستونِ `text` (ویرایشِ فروشگاه) دست نمی‌خورد.
"""
from __future__ import annotations

import json
import logging

from django.utils import timezone

from . import guide_check, guide_defaults
from .guide_facts import product_facts, shop_facts
from .models import CallPlaybook, PlaybookLine

logger = logging.getLogger(__name__)

QUEUED_FA = "در صفِ سرورِ پردازش؛ جواب‌ها که آماده شد خودشان می‌آیند."
SYSTEM = (
    "تو برای فروشندهٔ یک فروشگاه جواب‌های آمادهٔ تلفنی می‌نویسی. فارسیِ ساده و گفتاریِ محترمانه بنویس. هر جواب حداکثر دو جملهٔ کوتاه. "
    "فقط از «داده‌های فروشگاه» استفاده کن: هیچ عدد، قیمت، تخفیف، هدیه، ضمانت، زمانِ ارسال یا ادعایی که آن‌جا نیست ننویس. "
    "ادعای درمانی و مالی و جملهٔ فشارآور («فقط امروز») ننویس. اگر برای پرسشی داده نداری، جوابی بنویس که بدونِ قول دادن گفتگو را جلو ببرد."
)


def _prompt(shop: dict, facts: dict | None, lines: list[dict]) -> str:
    """متنِ درخواست: داده‌های فروشگاه + جمله‌های فعلی که باید بهتر شوند."""
    data = {k: shop[k] for k in ("store", "shipping", "returns", "payment", "always_say", "sale_terms") if shop.get(k)}
    if facts:
        product = {k: facts[k] for k in ("name", "short", "description", "attributes", "digital", "in_stock") if facts.get(k)}
        if facts["price"]:
            product.update(price=facts["price"], currency="تومان" if facts["currency"] == "IRT" else facts["currency"])
        if facts["compare"]:
            product["price_before_discount"] = facts["compare"]
        data["product"] = product
    current = {ln["key"]: {"customer_says": ln["title"], "current_answer": ln["text"]} for ln in lines}
    return ("داده‌های فروشگاه (JSON):\n" + json.dumps(data, ensure_ascii=False) + "\n\nاعتراض‌ها و جواب‌های فعلی:\n"
            + json.dumps(current, ensure_ascii=False) +
            '\n\nیک JSON بده: {"answers": {"کلید": "جوابِ بهتر"}, "benefits": ["فایدهٔ کوتاهِ محصول برای مشتری"]}. '
            "benefits حداکثر ۳ مورد و فقط از ویژگی‌های ثبت‌شده. فقط JSON.")


def _valid(parsed):
    """خروجی باید دست‌کم یک جواب داشته باشد."""
    if not isinstance(parsed, dict) or not isinstance(parsed.get("answers"), dict) or not parsed["answers"]:
        return False, ["answers خالی است"]
    return True, []


def generate(store, product) -> dict:
    """یک بار از مدل می‌پرسد و جواب‌های سالم را ذخیره می‌کند. خروجی: {ai_used, kept, rejected}. خطای مدل بالا می‌رود."""
    from apps.ai.models import AIRequest
    from apps.ai.services import recorded_json_call
    from services.ai import gateway
    from services.ai.gateway import text_provider
    from services.ai.priority import TEXT
    from services.ai.router import TASK_REASONING, models_for

    shop = shop_facts(store)
    facts = product_facts(product, shop)
    lines = [ln for ln in guide_defaults.build(shop, facts) if ln["section"] == "objection"]
    parsed, _row = recorded_json_call(
        store=store, task_type=AIRequest.TaskType.REASONING, prompt_id="call_playbook", prompt_version="1",
        provider=text_provider(store, gateway.PRODUCT, kind=TEXT), models=models_for(TASK_REASONING), system=SYSTEM,
        prompt=_prompt(shop, facts, lines), validate=_valid, validation_message="جواب‌های تماس ناقص بود")
    kept = rejected = 0
    wanted = {ln["key"] for ln in lines}
    for key, text in parsed["answers"].items():
        text = str(text or "").strip()
        if key not in wanted or not text:
            continue
        if guide_check.problems(text, shop, facts):
            rejected += 1
            continue
        _store_ai(store, product, "objection", key, text)
        kept += 1
    if product is not None and isinstance(parsed.get("benefits"), list):
        good = []
        for item in parsed["benefits"][:3]:
            item = " ".join(str(item or "").split())
            if item and not guide_check.problems(item, shop, facts):
                good.append(item)
            elif item:
                rejected += 1
        if good:
            _store_ai(store, product, "benefit", "main", "\n".join(good))
            kept += 1
    return {"ai_used": True, "kept": kept, "rejected": rejected}


def _store_ai(store, product, section: str, key: str, text: str) -> None:
    """پیشنهادِ هوش مصنوعی را فقط در ستونِ `ai_text` می‌نویسد."""
    row = PlaybookLine.objects.filter(store=store, product=product, section=section, key=key).first()
    if row is None:
        row = PlaybookLine(store=store, product=product, section=section, key=key)
    row.ai_text = text[:600]
    row.save()


def set_state(store, state: str, message: str = "") -> CallPlaybook:
    """وضعِ آماده‌سازی را روی فروشگاه می‌نویسد."""
    row, _ = CallPlaybook.objects.update_or_create(store=store, defaults={"ai_state": state, "ai_message": message[:300],
                                                                           "ai_at": timezone.now()})
    return row


def state_of(store) -> dict:
    """{state, message, at}؛ «در حالِ ساخت» ِ مانده بیش از ۳۰ دقیقه، ناموفق حساب می‌شود."""
    row = CallPlaybook.objects.filter(store=store).first()
    if row is None:
        return {"state": "", "message": "", "at": None}
    state, message = row.ai_state, row.ai_message
    if state == "working" and row.ai_at and (timezone.now() - row.ai_at).total_seconds() > 1800:
        state, message = "failed", "آماده‌سازی نیمه‌کاره ماند؛ دوباره بزنید."
    return {"state": state, "message": message, "at": row.ai_at}


def request(store, product) -> dict:
    """درخواستِ آماده‌سازی را به کارِ پس‌زمینه می‌سپارد و همان لحظه برمی‌گردد."""
    from . import tasks

    if state_of(store)["state"] == "working":
        return state_of(store)
    set_state(store, "working", "در حالِ آماده کردنِ جواب‌ها…")
    try:
        tasks.prepare_call_playbook.delay(store.pk, product.pk if product else None)
    except Exception:  # noqa: BLE001 - صفِ کار (broker) پایین است
        logger.exception("could not queue call playbook")
        set_state(store, "failed", "صفِ کار در دسترس نبود؛ کمی بعد دوباره بزنید. جمله‌های آماده کار می‌کنند.")
    return state_of(store)


def run(store, product_id=None, *, strict: bool = False) -> dict:
    """کارِ پس‌زمینه. مدل در دسترس نبود ⇒ صفِ ماندگار؛ strict (اجرای صف‌دار) خطا را بالا می‌دهد تا در صف بماند."""
    from apps.compute import deferred
    from apps.products.models import Product

    product = Product.objects.filter(pk=product_id, store=store).first() if product_id else None
    if product_id and product is None:
        set_state(store, "failed", "این محصول دیگر نیست.")
        return {"ai_used": False}
    try:
        result = generate(store, product)
    except Exception as exc:  # noqa: BLE001
        if deferred.is_outage(exc):
            if strict:
                set_state(store, "queued", QUEUED_FA)
                raise
            if deferred.defer("mobile.playbook", store, {"product_id": product_id}, reason=str(exc)[:300]):
                set_state(store, "queued", QUEUED_FA)
                return {"ai_used": False, "queued": True}
        logger.warning("call playbook failed for store %s: %s", store.pk, exc)
        set_state(store, "failed", "هوش مصنوعی الان جواب نداد؛ جمله‌های آماده کار می‌کنند. بعداً دوباره بزنید.")
        return {"ai_used": False}
    message = f"{result['kept']} جوابِ تازه آماده شد."
    if result["rejected"]:
        message += f" {result['rejected']} جواب چون با دادهٔ فروشگاه نمی‌خواند کنار گذاشته شد."
    from apps.common.fatext import fa_digits

    set_state(store, "done", fa_digits(message))
    return result


def deferred_prepare(store, *, product_id=None, _user_id=None) -> dict:
    """اجرای صف‌دارِ همین کار وقتی سرورِ پردازش برگشت."""
    return run(store, product_id, strict=True)


def on_deferred_end(store, *, state: str = "", message: str = "", **_params) -> None:
    """برگهٔ صف لغو یا منقضی شد ⇒ «در صف…» روی صفحه نماند."""
    if store is not None:
        set_state(store, "failed", "آماده‌سازی لغو شد." if state == "cancelled" else "هوش مصنوعی برنگشت؛ دوباره بزنید.")
