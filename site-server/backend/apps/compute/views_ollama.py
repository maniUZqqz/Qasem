# -*- coding: utf-8 -*-
"""Ollama روی سرورِ پردازش: فهرستِ مجازِ دانلودِ مدل (۱۴۰۵/۰۸/۱۲).

    GET /api/v1/compute/ollama/pullable/    (Authorization: Node <token>) ⇒ {"tags": {"gemma3:12b": {"size_mb": 8164}, ...}}

عاملِ گره پیش از هر `ollama.pull` همین فهرست را از سایت می‌پرسد و هر برچسبِ بیرون از آن را نمی‌کشد (حتی اگر کاری با آن برچسب
به او برسد) — پس «گره هیچ‌وقت ورودیِ دلخواه را دانلود نمی‌کند». فهرست در `services/ai/model_catalog.py` است.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: pullable
# وابسته به: compute.api، services.ai، services.ai.model_catalog
# توسط: compute.urls
from rest_framework.response import Response

from .api import _node, node_api


@node_api("GET")
def pullable(request):
    """نمای گره: فهرستِ مجازِ مدل‌های Ollama که گره اجازهٔ دانلودشان را دارد (برچسب ⇒ حجم به مگابایت).
    ورودی: request؛ خروجی: Response.
    فراخوانی‌ها: node_api، _node، Response، model_catalog.pullable.
    """
    _node(request)
    from services.ai import model_catalog

    return Response({"tags": {tag: {"size_mb": int(row.get("size_mb") or 0)} for tag, row in model_catalog.pullable().items()}})
