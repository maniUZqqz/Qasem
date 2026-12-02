"""مسیرهای API کمپین‌ها (/api/v1/campaigns/…): CRUD، انتشار، زمان‌بندی، بوردِ کارها و عملکرد.
استفاده‌کننده‌ها: config/urls.py.
"""
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views_board import CampaignBoardView, CampaignTaskView, StorePlannedView
from .views import (
    CampaignScheduleView,
    CampaignViewSet,
    PerformanceView,
    ScheduledPublishesView,
)

router = DefaultRouter()
router.register(r"campaigns", CampaignViewSet, basename="campaign")

urlpatterns = router.urls + [
    # ---- scheduling (phase 24) -------------------------------------------
    path(
        "campaigns/<int:pk>/schedule/",
        CampaignScheduleView.as_view(), name="campaign-schedule",
    ),
    path(
        "stores/<int:store_id>/scheduled/",
        ScheduledPublishesView.as_view(), name="store-scheduled",
    ),
    # ---- what actually happened (phase 25) -------------------------------
    path(
        "stores/<int:store_id>/performance/",
        PerformanceView.as_view(), name="store-performance",
    ),
    # ---- the written-ahead plan, for the calendar ------------------------
    path(
        "stores/<int:store_id>/planned/",
        StorePlannedView.as_view(), name="store-planned",
    ),
    # ---- campaign as a task manager (§29.1) ------------------------------
    path(
        "campaigns/<int:pk>/board/",
        CampaignBoardView.as_view(), name="campaign-board",
    ),
    path(
        "campaigns/<int:pk>/board/<int:task_id>/",
        CampaignTaskView.as_view(), name="campaign-task",
    ),
]
