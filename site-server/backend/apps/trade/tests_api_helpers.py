"""ابزارهای مشترکِ آزمون‌های API بخشِ تجارت (ساختِ بدنهٔ درخواست‌ها)."""
from __future__ import annotations


def deal_payload(case, **over) -> dict:
    """بدنهٔ پیش‌فرضِ ساختِ پرونده (صادرات، دلار، CFR، پیش‌پرداخت)؛ با `over` بازنویسی می‌شود.

    ورودی: `case` (نمونهٔ TradeCase برای دسترسی به usd/cfr)؛ خروجی: دیکشنری آمادهٔ JSON.
    """
    body = {"direction": "export", "title": "پروندهٔ آزمون", "currency": case.usd.id, "incoterm": case.cfr.id, "payment_method": "advance"}
    body.update(over)
    return body
