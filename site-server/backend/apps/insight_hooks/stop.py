# -*- coding: utf-8 -*-
"""صفحهٔ «دیگر یادآوری نفرستید»: پیوندِ لغوِ پایانِ هر ایمیلِ یادآوری (پرداختِ ناتمام).

چرا هست: فرستندهٔ ایمیل‌های سیستم `no-reply` است؛ «پاسخ دهید و بنویسید لغو» به هیچ‌کس نمی‌رسید و کسی هم لغو نمی‌شد. حالا پیوند خودش کار می‌کند:
صفحه یک دکمه نشان می‌دهد و با زدنش ایمیلِ همان کاربر در فهرستِ «تماس نگیر» می‌نشیند (`adapters.optout` همان فهرست را پیش از هر پیام می‌بیند).

امنیت: پیوند شناسهٔ کاربر را امضاشده دارد (کسی نمی‌تواند برای دیگری بسازد)، بی‌ورود باز می‌شود و جز همین لغو کاری نمی‌کند. لغو فقط با POST است تا
برنامه‌هایی که پیوندهای ایمیل را پیشاپیش باز می‌کنند کسی را ناخواسته لغو نکنند؛ دکمهٔ «لغوِ اشتراک»ِ خودِ جیمیل هم همین POST را می‌زند (RFC 8058).

چه کسی صدا می‌زند: `urls.py` (`/api/v1/insight/stop/<token>/`) و `adapters.email` (برای ساختنِ پیوند).
"""
from __future__ import annotations

from django.conf import settings
from django.core import signing
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

SALT = "insight-reminder-stop"


def link(user_id) -> str:
    """نشانیِ کاملِ لغو برای این کاربر؛ وقتی نشانیِ عمومیِ سایت تنظیم نشده ''.

    ورودی: user_id. خروجی: مثلاً `https://nmarketing.ir/api/v1/insight/stop/<امضا>/`. اثرِ جانبی ندارد.
    """
    base = str((getattr(settings, "UPMARKET_PUBLISHING", {}) or {}).get("PUBLIC_BASE_URL", "") or "").rstrip("/")
    return "%s/api/v1/insight/stop/%s/" % (base, signing.dumps(int(user_id), salt=SALT)) if base else ""


def add(user) -> None:
    """ایمیلِ کاربر را در فهرستِ «تماس نگیر» می‌گذارد (بارِ دوم بی‌اثر). اثر: یک ردیفِ `SuppressionEntry` و یک خطِ سابقه."""
    from apps.growth_engine.compliance.models import SuppressionReason
    from apps.growth_engine.compliance.services import suppression

    suppression.add_entries([suppression.classify(user.email)], SuppressionReason.OPT_OUT, "پیوندِ لغو در ایمیلِ یادآوری", user)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def page(request: HttpRequest, token: str) -> HttpResponse:
    """GET ⇐ صفحه با یک دکمه؛ POST ⇐ لغو و صفحهٔ «انجام شد»؛ پیوندِ دست‌کاری‌شده یا کاربرِ حذف‌شده ⇐ ۴۰۴ با همان صفحه و یک جمله."""
    from django.contrib.auth import get_user_model

    try:
        user = get_user_model().objects.filter(pk=signing.loads(token, salt=SALT)).first()
    except signing.BadSignature:
        user = None
    if user is None or not user.email:
        return render(request, "insight_hooks/stop.html", {"state": "bad"}, status=404)
    if request.method == "POST":
        add(user)
        return render(request, "insight_hooks/stop.html", {"state": "done"})
    return render(request, "insight_hooks/stop.html", {"state": "ask"})
