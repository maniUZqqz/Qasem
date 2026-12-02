"""پیکربندیِ اپِ جنگوی `ai` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`)."""

from django.apps import AppConfig


class AiConfig(AppConfig):
    """پیکربندیِ اپِ جنگو `apps.ai` (نامِ فارسیِ نمایشی: «هوش مصنوعی»)؛ در INSTALLED_APPS ثبت می‌شود."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.ai"
    label = "ai"
    verbose_name = "هوش مصنوعی"

    def ready(self):
        """هنگامِ بالا آمدنِ جنگو یک‌بار اجرا می‌شود و راه‌اندازیِ اپ را انجام می‌دهد؛ ماژول‌های
        واردشده: .signals.
        """
        from . import signals  # noqa: F401 — registers product-embedding signal
