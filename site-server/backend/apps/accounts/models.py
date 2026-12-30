"""وضعیتِ حساب: زمانی که پیش از آن توکن‌های ورود بی‌اعتبارند، و درخواستِ بستنِ حساب."""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class AccountState(TimeStampedModel):
    """یک ردیف به ازای کاربری که رمز عوض کرده، از دستگاه‌های دیگر خارج شده یا خواسته حسابش بسته شود."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="کاربر", on_delete=models.CASCADE, related_name="account_state",
    )
    #: توکنِ ورودی که پیش از این لحظه صادر شده پذیرفته نمی‌شود
    sessions_valid_after = models.DateTimeField("خروج از همهٔ دستگاه‌ها تا", null=True, blank=True)
    #: فقط ثبتِ درخواست است؛ حذف را کارمند و دستی انجام می‌دهد
    closure_requested_at = models.DateTimeField("زمان درخواست بستن حساب", null=True, blank=True)
    closure_reason = models.CharField("توضیح کاربر", max_length=500, blank=True)

    class Meta:
        """نامِ فارسی و ترتیب."""

        verbose_name = "درخواست و وضعیت حساب"
        verbose_name_plural = "درخواست‌ها و وضعیت حساب‌ها"
        ordering = ["-closure_requested_at", "-created_at"]

    def __str__(self):
        """نامِ کاربر برای ادمین."""
        return str(self.user)
