"""پیکربندیِ اپِ جنگوی `billing` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`)."""

from django.apps import AppConfig


class BillingConfig(AppConfig):
    """پیکربندیِ اپِ جنگو `apps.billing` (نامِ فارسیِ نمایشی: «اشتراک و سهمیه»)؛ در INSTALLED_APPS ثبت می‌شود."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.billing"
    verbose_name = "اشتراک و سهمیه"

    def ready(self):
        """هنگامِ بالا آمدنِ جنگو یک‌بار اجرا می‌شود و راه‌اندازیِ اپ را انجام می‌دهد؛ ماژول‌های
        واردشده: .signals.
        """
        from . import signals  # noqa: F401
