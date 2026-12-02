"""مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/analytics»).
استفاده‌کننده‌ها: growth_engine/urls.py.
"""
from django.urls import path

from . import views

urlpatterns = [path("dashboard/", views.DashboardView.as_view(), name="growth-dashboard")]
