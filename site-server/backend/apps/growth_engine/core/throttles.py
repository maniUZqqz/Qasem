"""محدودکنندهٔ نرخِ APIهای سنگینِ موتورِ رشد.

Scoped throttles for the expensive Growth Engine endpoints.

Honours the project-wide "no throttling in tests" switch, like the other apps do.
Rates come from ``REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']`` (see settings).
"""
from django.conf import settings
from rest_framework.throttling import UserRateThrottle


class _GrowthThrottle(UserRateThrottle):
    """پایهٔ محدودکنندهٔ نرخِ APIهای رشد؛ با تنظیمِ محیطی می‌توان خاموشش کرد.

    متدها: allow_request.
    """
    def allow_request(self, request, view):
        """بررسیِ اجازهٔ «request» (خروجی True/False)

        ورودی: request, view؛ خروجی: super().allow_request(…) | bool.
        """
        if getattr(settings, "IS_TEST", False) and not getattr(settings, "GROWTH_THROTTLE_IN_TESTS", False):
            return True
        return super().allow_request(request, view)


class GrowthUploadThrottle(_GrowthThrottle):
    """محدودیتِ نرخِ آپلودها."""
    scope = "growth_upload"


class GrowthExportThrottle(_GrowthThrottle):
    """محدودیتِ نرخِ خروجی‌گرفتن."""
    scope = "growth_export"


class GrowthBulkThrottle(_GrowthThrottle):
    """محدودیتِ نرخِ عملیاتِ دسته‌ای."""
    scope = "growth_bulk"
