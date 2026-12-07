"""وارسیِ «قیمتِ ۰» در متن‌های تولیدشده برای محصولاتِ «استعلام قیمت» (فقط‌خواندنی؛ هیچ ردیفی را عوض نمی‌کند).

چرا: تا پیش از این دور، پرامپت‌های هوش مصنوعی (`services/ai/prompts/product_analysis.product_context`) برای محصولِ بی‌قیمت «Price: 0.00 IRT» می‌نوشتند و مدل
می‌توانست «رایگان» یا «۰ تومان» بنویسد. این ماژول سه چیز را می‌شمارد تا پیش از هر «بازسازی» روشن باشد چه چیزی واقعاً آلوده است:

1. محصولاتِ استعلامی (`apps.products.pricing.product_is_inquiry`) هر فروشگاه و، جدا از آن‌ها، محصولاتِ قیمتِ صفرِ بدونِ نشانهٔ «استعلام» (واقعاً رایگان؛ مثلِ بستهٔ
   رایگانِ چغر) که عمداً دست‌نخورده می‌مانند؛
2. متن‌های تولیدشدهٔ همان محصولاتِ استعلامی که نشانهٔ «قیمتِ صفر» دارند: کپشن‌ها، فیلم‌نامه‌ها (و گفتارِ صحنه‌ها) و «هوشِ محصول»؛
3. کارهای پرامپتیِ صفِ پردازش (`compute.ComputeJob` از نوعِ `ollama.generate`) که پرامپتشان خطِ «Price: 0.00 …» برای نامِ یک محصولِ استعلامی دارد، به‌تفکیکِ وضعیت.

بازسازی با دکمه‌های خودِ برنامه انجام می‌شود («کپشنِ تازه»، «تحلیلِ دوباره»…؛ پرامپتِ تازه خطِ «NOT PUBLISHED — sold by inquiry» را می‌نویسد)؛ این ماژول هرگز
ردیفی را دستی عوض نمی‌کند. فرمانِ ``manage.py price_inquiry_audit`` همین‌ها را چاپ می‌کند و بی‌خطر بارها قابلِ اجراست.
"""
from __future__ import annotations

import json
import re

from apps.products.pricing import product_is_inquiry

#: نشانه‌های «قیمتِ صفر/رایگان» در متنِ فارسی و انگلیسیِ تولیدشده؛ «رایگان» ممکن است درست باشد («ارسالِ رایگان»)، پس خروجی «مشکوک» است نه «غلط».
#: «۰ تومان» فقط وقتی که ۰ جزءِ عددِ بزرگ‌تری مثلِ «۲۰۰۰ تومان» یا «600000.00 IRT» نباشد (lookbehind).
ZERO_MARKERS = re.compile(
    r"(?:(?<![\d۰-۹٠-٩.,٬])[۰0٠]\s*تومان|(?<![\d.])0\.00\s*IRT|قیمت\s*[:：]?\s*[۰0٠](?![\d۰-۹٠-٩])|رایگان|مجانی|\bfree\b)", re.IGNORECASE
)
#: خطِ قیمتِ پرامپتِ قدیمی (پیش از «NOT PUBLISHED»): «Price: 0.00 IRT»
OLD_PRICE_LINE = re.compile(r"Price:\s*0(?:\.0+)?\s+[A-Za-z]{3}")
#: بیشینهٔ طولِ تکه‌متنی که در گزارش می‌آید
SNIPPET = 90


def _snippet(text: str, match) -> str:
    """تکهٔ کوتاهِ پیرامونِ یک تطبیق برای گزارش (بدونِ خطِ جدید)."""
    start = max(0, match.start() - SNIPPET // 2)
    return " ".join(str(text)[start:match.end() + SNIPPET // 2].split())


def _flat(value) -> str:
    """هر مقدارِ JSON/متن را به یک رشتهٔ متنی تبدیل می‌کند (برای جست‌وجوی نشانه)."""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


def _hits(kind: str, pk: int, product_id: int, fields: dict) -> list[dict]:
    """نشانه‌های قیمتِ صفر را در فیلدهای یک ردیف می‌یابد؛ خروجی: [{kind, id, product_id, field, text}]."""
    out = []
    for name, value in fields.items():
        text = _flat(value or "")
        m = ZERO_MARKERS.search(text)
        if m:
            out.append({"kind": kind, "id": pk, "product_id": product_id, "field": name, "text": _snippet(text, m)})
    return out


def inquiry_products(store) -> tuple[list, list]:
    """محصولاتِ یک فروشگاه را به دو دسته می‌شکند: (استعلامی‌ها، قیمتِ صفرِ بدونِ نشانهٔ استعلام = رایگانِ واقعی).

    ورودی: یک ``Store``؛ خروجی: دو فهرست از ``Product``. فقط می‌خواند.
    """
    from apps.products.models import Product

    inquiry, free = [], []
    for p in Product.objects.filter(store=store).only("id", "name", "price", "marketing_notes", "store_id"):
        if product_is_inquiry(p):
            inquiry.append(p)
        elif p.price is not None and float(p.price) == 0.0:
            free.append(p)
    return inquiry, free


def scan_generated(store, products: list) -> list[dict]:
    """متن‌های تولیدشدهٔ محصولاتِ استعلامیِ این فروشگاه که نشانهٔ قیمتِ صفر دارند (کپشن، فیلم‌نامه + صحنه، هوشِ محصول).

    ورودی: فروشگاه و فهرستِ ``Product``های استعلامی؛ خروجی: فهرستِ تطبیق‌ها ``[{kind, id, product_id, field, text}]``. هر اپِ نصب‌نشده بی‌صدا رد می‌شود.
    """
    ids = [p.pk for p in products]
    if not ids:
        return []
    found: list[dict] = []
    try:
        from apps.content.models import Caption, VideoScene, VideoScript

        for c in Caption.objects.filter(store=store, product_id__in=ids):
            found += _hits("caption", c.pk, c.product_id, {"short_text": c.short_text, "medium_text": c.medium_text, "long_text": c.long_text,
                                                           "cta": c.cta, "objective": c.objective})
        for s in VideoScript.objects.filter(store=store, product_id__in=ids):
            found += _hits("video_script", s.pk, s.product_id, {"concept": s.concept, "objective": s.objective, "cta": s.cta})
            for sc in VideoScene.objects.filter(script=s):
                found += _hits("video_scene", sc.pk, s.product_id, {"narration": sc.narration})
    except Exception:  # noqa: BLE001 — اپ/جدولِ محتوا نبود ⇒ همین بخش نادیده
        pass
    try:
        from apps.ai.models import ProductIntelligence

        for i in ProductIntelligence.objects.filter(product_id__in=ids):
            found += _hits("product_intelligence", i.pk, i.product_id, {
                "summary": i.summary, "positioning": i.positioning, "selling_points": i.selling_points, "weaknesses": i.weaknesses,
                "objections": i.objections, "marketing_angles": i.marketing_angles, "content_ideas": i.content_ideas, "use_cases": i.use_cases})
    except Exception:  # noqa: BLE001 — اپ/جدولِ هوشِ محصول نبود ⇒ نادیده
        pass
    return found


def scan_jobs(products: list, limit: int = 20000) -> dict:
    """کارهای پرامپتیِ صفِ پردازش که برای نامِ یک محصولِ استعلامی خطِ «Price: 0.00 …» دارند، به‌تفکیکِ وضعیت.

    ورودی: فهرستِ ``Product``های استعلامی و سقفِ ردیف‌های بررسی‌شده (تازه‌ترین‌ها)؛ خروجی: ``{"total": n, "by_state": {state: n}, "ids": [...]}``.
    تطبیق بر پایهٔ «Product name: <نام>» در متنِ پرامپت است (کارِ پردازش شناسهٔ محصول ندارد). فقط می‌خواند.
    """
    out = {"total": 0, "by_state": {}, "ids": []}
    names = {str(p.name).strip() for p in products if str(p.name or "").strip()}
    if not names:
        return out
    try:
        from apps.compute.models import ComputeJob
    except Exception:  # noqa: BLE001 — اپِ compute نبود
        return out
    for job in ComputeJob.objects.filter(kind="ollama.generate").order_by("-pk").only("id", "state", "payload")[:limit]:
        prompt = str((job.payload or {}).get("prompt") or "")
        if not OLD_PRICE_LINE.search(prompt):
            continue
        m = re.search(r"Product name:\s*(.+)", prompt)
        if m and m.group(1).strip() in names:
            out["total"] += 1
            out["by_state"][job.state] = out["by_state"].get(job.state, 0) + 1
            out["ids"].append(job.pk)
    return out


def audit(store_id: int | None = None) -> dict:
    """وارسیِ کامل: برای هر فروشگاهِ دارای محصولِ استعلامی یا رایگان، شمارِ محصول‌ها + متن‌های مشکوک + کارهای پرامپتی.

    ورودی: شناسهٔ فروشگاه (اختیاری)؛ خروجی: ``{"stores": [ {id, name, inquiry, free_zero, suspects, jobs} ]}`` (فقط خواندنی؛ هیچ نوشتنی ندارد).
    """
    from apps.stores.models import Store

    qs = Store.objects.all().order_by("pk")
    if store_id is not None:
        qs = qs.filter(pk=store_id)
    rows = []
    for store in qs:
        inquiry, free = inquiry_products(store)
        if not inquiry and not free:
            continue
        rows.append({
            "id": store.pk, "name": store.name,
            "inquiry": len(inquiry), "free_zero": len(free),
            "suspects": scan_generated(store, inquiry),
            "jobs": scan_jobs(inquiry),
        })
    return {"stores": rows}
