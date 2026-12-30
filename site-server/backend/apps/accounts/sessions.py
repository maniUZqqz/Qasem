"""باطل کردنِ ورودهای قبلی و تازه‌سازیِ توکنی که آن را رعایت می‌کند.

توکن‌های JWT روی سرور نگه داشته نمی‌شوند؛ پس برای «خروج از دستگاه‌های دیگر» فقط یک زمان ذخیره می‌شود و
هر توکنی که پیش از آن صادر شده رد می‌شود. کاربری که هیچ‌وقت این کار را نکرده هیچ تغییری نمی‌بیند.
"""
from django.utils import timezone
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .authentication import REVOKED_FA, is_revoked
from .models import AccountState


def revoke_sessions(user) -> dict:
    """همهٔ ورودهای تا این لحظه را باطل می‌کند و برای همین دستگاه توکنِ تازه برمی‌گرداند."""
    AccountState.objects.update_or_create(user=user, defaults={"sessions_valid_after": timezone.now()})
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class _RefreshSerializer(TokenRefreshSerializer):
    """تازه‌سازیِ توکن که توکنِ باطل‌شده را دوباره زنده نمی‌کند."""

    def validate(self, attrs):
        """پیش از صدورِ توکنِ تازه، باطل نبودنِ توکنِ قبلی سنجیده می‌شود."""
        token = RefreshToken(attrs["refresh"])
        if is_revoked(token.get("user_id"), token):
            raise InvalidToken(REVOKED_FA)
        return super().validate(attrs)


class PanelTokenRefreshView(TokenRefreshView):
    """`/auth/refresh/` با رعایتِ خروج از دستگاه‌ها."""

    serializer_class = _RefreshSerializer
