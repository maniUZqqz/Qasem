"""مسیرهای احرازِ هویت زیرِ `/api/v1/auth/`: register، login (JWT)، refresh، me، session، و سه گامِ
password-reset (درخواست / بررسی / تأیید).
در config/urls.py سوار شده؛ ویوها در apps/accounts/views.py.
"""

from django.urls import path

from .account_views import CloseAccountView, LogoutOthersView, PasswordChangeView
from .sessions import PanelTokenRefreshView
from .views import (
    LoginView,
    MeView,
    PasswordResetCheckView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RegisterView,
    SessionLoginView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", PanelTokenRefreshView.as_view(), name="auth-refresh"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("password/", PasswordChangeView.as_view(), name="auth-password-change"),
    path("logout-others/", LogoutOthersView.as_view(), name="auth-logout-others"),
    path("close-request/", CloseAccountView.as_view(), name="auth-close-request"),
    path("session/", SessionLoginView.as_view(), name="auth-session"),
    path(
        "password-reset/",
        PasswordResetRequestView.as_view(),
        name="auth-password-reset",
    ),
    path(
        "password-reset/check/",
        PasswordResetCheckView.as_view(),
        name="auth-password-reset-check",
    ),
    path(
        "password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
]
