"""خطاهای API به فارسی: `exception_handler` (در REST_FRAMEWORK["EXCEPTION_HANDLER"] ثبت شده) متنِ
انگلیسیِ ۴۰۴ را فارسی می‌کند؛
`api_not_found` پاسخِ ۴۰۴ِ JSON برای هر نشانیِ ناشناختهٔ `api/…` است (آخرین مسیرِ config/urls.py).

One place where an API error is turned into words a person can read.

Django's `get_object_or_404` and DRF's `NotFound` answer in English
(«No AudioAsset matches the given query.») and that sentence reached the
owner's screen when a retry button pointed at a take that no longer existed.
Only the stock English 404 texts are replaced: a view that raised
`Http404("فایلِ این صدا آماده نیست.")` keeps its own words.
"""
from __future__ import annotations

import logging
import re

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)

NOT_FOUND_FA = "موردِ خواسته‌شده پیدا نشد؛ شاید پاک شده یا مالِ این فروشگاه نیست."

_STOCK_404 = re.compile(r"^(?:Not found\.?|No .+ matches the given query\.?|Page not found.*)$", re.I)


API_NOT_FOUND_FA = "این نشانیِ API وجود ندارد؛ نشانی یا نسخهٔ برنامه را بررسی کنید."


@csrf_exempt  # POST به نشانیِ ناشناخته هم ۴۰۴ ِ JSON بگیرد، نه صفحهٔ ۴۰۳ ِ CSRF
def api_not_found(request, path=""):
    """هر `/api/…` ِ ناشناخته ۴۰۴ ِ JSON فارسی می‌دهد، چه DEBUG روشن باشد چه نه.

    با DEBUG=True جنگو برای ۴۰۴ ِ «صفحهٔ فنی» ِ ۱۱۹ کیلوبایتیِ HTML می‌فرستاد و کلاینتِ API نمی‌توانست بخواندش
    (روی سرور `.env` می‌گوید DEBUG=false ولی settings.py متغیرِ DJANGO_DEBUG را می‌خواند؛ DEBUG را عوض نکنید). این نما باید آخرین
    مسیرِ config/urls.py باشد (آزمونِ ApiNotFoundTests نگهبانِ ترتیب است).
    """
    return JsonResponse({"detail": API_NOT_FOUND_FA, "error": {"code": "not_found", "message": API_NOT_FOUND_FA}}, status=404,
                        json_dumps_params={"ensure_ascii": False})


#: پیامِ ۴۰۰ برای عددِ صحیحِ بیش‌ازحد بزرگ در ورودی (مثلاً ``?store=99999999999999999999``)
NUMBER_TOO_BIG_FA = "یکی از عددهای ورودی بیش‌ازحد بزرگ است؛ مقدارها را بررسی کنید."


def _is_int_overflow(exc) -> bool:
    """آیا این استثنا «عددِ صحیحِ بسیار بزرگ در پرس‌وجو» است؟ (``OverflowError`` ِ درایورِ SQLite/جنگو: «Python int too large to convert to SQLite INTEGER»).

    فقط همین خانواده؛ هر ``OverflowError`` ِ دیگر (مثلاً خطای محاسبهٔ خودِ ما) همچنان ۵۰۰ می‌ماند تا دیده شود.
    """
    if not isinstance(exc, OverflowError):
        return False
    text = str(exc).lower()
    return "too large" in text or "too big" in text or "out of range" in text


def exception_handler(exc, context):
    """جایگزینِ کنترل‌کنندهٔ خطای DRF: همان رفتارِ پیش‌فرض، با این فرق که پیامِ ۴۰۴ِ استانداردِ انگلیسی
    با متنِ فارسی عوض می‌شود. خروجی: Response یا None.

    تورِ ایمنیِ سراسری (دورِ ششم): عددِ صحیحِ بسیار بزرگ در فیلترِ نشانی یا بدنه (``OverflowError`` هنگامِ بستنِ پارامترِ SQL) ۴۰۰ با پیامِ فارسی
    می‌دهد، نه ۵۰۰؛ در لاگ هم می‌ماند تا ریشه‌اش دیده شود. اعتبارسنجیِ دقیق همچنان کارِ خودِ هر نماست.
    """
    if _is_int_overflow(exc):
        logger.warning("api: عددِ صحیحِ بیش‌ازحد بزرگ در ورودی ⇒ ۴۰۰ (%s)", exc)
        return Response({"detail": NUMBER_TOO_BIG_FA, "error": {"code": "number_too_big", "message": NUMBER_TOO_BIG_FA}}, status=400)
    response = drf_exception_handler(exc, context)
    if response is not None and response.status_code == 404 and isinstance(response.data, dict):
        detail = response.data.get("detail")
        if detail is not None and _STOCK_404.match(str(detail).strip()):
            response.data = {
                "detail": NOT_FOUND_FA,
                "error": {"code": "not_found", "message": NOT_FOUND_FA},
            }
    return response
