"""مسیرهای `/api/v1/stores/…`: روترِ `StoreViewSet` (فهرست/ساخت/پروفایل) به‌علاوهٔ مسیرهای اتوماسیونِ
محتوا، اتصال‌ها (حساب‌های اجتماعی)، اعضا، تنظیماتِ کارمندِ فروش و راهنمای شروع. در config/urls.py
سوار می‌شود.
"""

from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import StoreViewSet
from .views_automation import StoreContentAutomationView
from .views_connections import StoreConnectionsView, StoreNovinhubAccountsView, StoreNovinhubAccountsView
from .views_members import (
    StoreAgentSettingsView,
    StoreMembersView,
    StoreMemberView,
    StoreOnboardingView,
)

router = DefaultRouter()
router.register(r"stores", StoreViewSet, basename="store")

urlpatterns = router.urls + [
    path("stores/<int:pk>/members/", StoreMembersView.as_view(), name="store-members"),
    path(
        "stores/<int:pk>/members/<int:member_id>/",
        StoreMemberView.as_view(),
        name="store-member",
    ),
    path(
        "stores/<int:pk>/agent-settings/",
        StoreAgentSettingsView.as_view(),
        name="store-agent-settings",
    ),
    path(
        "stores/<int:pk>/onboarding/",
        StoreOnboardingView.as_view(),
        name="store-onboarding",
    ),
    # صفحه ۳ — اتصال شبکه‌های اجتماعی.
    path(
        "stores/<int:pk>/connections/accounts/",
        StoreNovinhubAccountsView.as_view(),
        name="store-novinhub-accounts",
    ),
    path(
        "stores/<int:pk>/connections/",
        StoreConnectionsView.as_view(),
        name="store-connections",
    ),
    # صفحه ۴ — تولید محتوا: اتوماسیون و زمان‌بندی.
    path(
        "stores/<int:pk>/content-automation/",
        StoreContentAutomationView.as_view(),
        name="store-content-automation",
    ),
]
