"""مسیرهای تحلیل زیرِ `/api/v1/stores/<store_id>/analytics/`: خلاصه، `timeseries/` و `sales/`. ویوها در
apps/analytics/views.py.
"""

from django.urls import path

from .views import StoreAnalyticsView, StoreSalesView, StoreTimeseriesView

urlpatterns = [
    path("stores/<int:store_id>/analytics/", StoreAnalyticsView.as_view(), name="store-analytics"),
    path(
        "stores/<int:store_id>/analytics/timeseries/",
        StoreTimeseriesView.as_view(),
        name="store-analytics-timeseries",
    ),
    path(
        "stores/<int:store_id>/analytics/sales/",
        StoreSalesView.as_view(),
        name="store-analytics-sales",
    ),
]
