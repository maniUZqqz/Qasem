"""APIِ داشبوردِ موتورِ رشد (DashboardView) که از analytics/services.py تغذیه می‌شود.

شامل: کلاس‌ها: DashboardView.
استفاده‌کننده‌ها: growth_engine/analytics/urls.py.
"""
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.growth_engine.core.permissions import IsGrowthStaff

from . import services


class DashboardView(APIView):
    """GET /growth/dashboard/ - real counts only."""

    permission_classes = [IsGrowthStaff]

    def get(self, request):
        """GET: داشبوردِ موتورِ رشد (فقط شمارش‌های واقعی از دیتابیس)."""
        # مسیر: GET /api/v1/growth/dashboard/.
        # ورودی: request؛ خروجی: Response(…).
        return Response(services.build_dashboard())
