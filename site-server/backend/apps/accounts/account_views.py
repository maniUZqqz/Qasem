"""صفحهٔ «حساب من»: نام و ایمیل، عوض کردنِ رمز، خروج از دستگاه‌های دیگر و درخواستِ بستنِ حساب."""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.staff_notify import notify_staff

from .models import AccountState
from .sessions import revoke_sessions


def _bad(message: str) -> Response:
    """خطای ۴۰۰ با جملهٔ فارسی."""
    return Response({"error": {"code": "invalid", "message": message}}, status=status.HTTP_400_BAD_REQUEST)


def update_profile(request) -> Response | None:
    """نام و ایمیلِ کاربر را عوض می‌کند؛ عوض کردنِ ایمیل رمزِ فعلی می‌خواهد چون راهِ بازیابیِ حساب است."""
    user = request.user
    if "first_name" in request.data:
        user.first_name = str(request.data.get("first_name") or "").strip()[:150]
    if "email" in request.data:
        email = str(request.data.get("email") or "").strip()
        if email.lower() != (user.email or "").lower():
            try:
                validate_email(email)
            except ValidationError:
                return _bad("نشانیِ ایمیل درست نیست.")
            if not user.check_password(str(request.data.get("password") or "")):
                return _bad("برای عوض کردنِ ایمیل، رمزِ فعلی‌تان را درست وارد کنید.")
            if get_user_model().objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
                return _bad("با این ایمیل حسابِ دیگری ساخته شده است.")
        user.email = email
    user.save(update_fields=["first_name", "email"])
    return None


class PasswordChangeView(APIView):
    """`POST /auth/password/`: رمزِ قدیم لازم است؛ دستگاه‌های دیگر خارج می‌شوند."""

    def post(self, request):
        """`old_password` و `new_password` می‌گیرد و توکنِ تازهٔ همین دستگاه را برمی‌گرداند."""
        old = str(request.data.get("old_password") or "")
        new = str(request.data.get("new_password") or "")
        if not request.user.check_password(old):
            return _bad("رمزِ فعلی درست نیست.")
        if not new:
            return _bad("رمزِ تازه را بنویسید.")
        try:
            validate_password(new, user=request.user)
        except ValidationError as exc:
            return _bad(" ".join(exc.messages))
        request.user.set_password(new)
        request.user.save(update_fields=["password"])
        return Response(revoke_sessions(request.user))


class LogoutOthersView(APIView):
    """`POST /auth/logout-others/`: همهٔ دستگاه‌های دیگر خارج می‌شوند."""

    def post(self, request):
        """توکنِ تازهٔ همین دستگاه را برمی‌گرداند."""
        return Response(revoke_sessions(request.user))


class CloseAccountView(APIView):
    """`/auth/close-request/`: دیدن، ثبت و پس گرفتنِ درخواستِ بستنِ حساب. هیچ چیزی خودکار حذف نمی‌شود."""

    def get(self, request):
        """زمانِ درخواستِ ثبت‌شده یا `null`."""
        state = AccountState.objects.filter(user=request.user).first()
        return Response({"requested_at": state.closure_requested_at if state else None})

    def post(self, request):
        """با رمزِ فعلی درخواست را ثبت و پشتیبانی را خبر می‌کند (تکرارش خبرِ دوباره نمی‌فرستد)."""
        if not request.user.check_password(str(request.data.get("password") or "")):
            return _bad("رمزِ فعلی درست نیست.")
        state, _ = AccountState.objects.get_or_create(user=request.user)
        if not state.closure_requested_at:
            state.closure_requested_at = timezone.now()
            state.closure_reason = str(request.data.get("reason") or "").strip()[:500]
            state.save(update_fields=["closure_requested_at", "closure_reason", "updated_at"])
            notify_staff(
                "درخواستِ بستنِ حساب",
                f"کاربر «{request.user.username}» ({request.user.email}) خواسته حسابش بسته شود. "
                f"توضیح: {state.closure_reason or '—'}",
                link=f"/admin/accounts/accountstate/{state.pk}/change/",
            )
        return Response({"requested_at": state.closure_requested_at})

    def delete(self, request):
        """پس گرفتنِ درخواست."""
        AccountState.objects.filter(user=request.user).update(closure_requested_at=None, closure_reason="")
        return Response({"requested_at": None})
