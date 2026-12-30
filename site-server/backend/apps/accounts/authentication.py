"""احرازِ هویتِ JWT که «خروج از دستگاه‌های دیگر» را رعایت می‌کند.

جدا از sessions.py است چون DRF این کلاس را هنگامِ بارگذاریِ خودِ نماهایش import می‌کند و نباید هیچ نمایی
را دنبالِ خودش بکشد.
"""
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

REVOKED_FA = "از این دستگاه خارج شده‌اید؛ دوباره وارد شوید."


def is_revoked(user_id, token) -> bool:
    """آیا این توکن پیش از آخرین «خروج از همه‌جا»ی کاربر صادر شده است؟"""
    from .models import AccountState

    after = (AccountState.objects.filter(user_id=user_id)
             .values_list("sessions_valid_after", flat=True).first())
    return bool(after) and int(token.get("iat", 0)) < int(after.timestamp())


class PanelJWTAuthentication(JWTAuthentication):
    """همان احرازِ هویتِ JWT، به‌علاوهٔ رد کردنِ توکن‌های باطل‌شده."""

    def get_user(self, validated_token):
        """کاربرِ توکن؛ توکنِ باطل‌شده مثلِ توکنِ نامعتبر رد می‌شود."""
        user = super().get_user(validated_token)
        if is_revoked(user.pk, validated_token):
            raise InvalidToken(REVOKED_FA)
        return user
