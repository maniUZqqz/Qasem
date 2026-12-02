"""پیکربندیِ اپِ جنگوی `api_platform` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`)."""

from django.apps import AppConfig


class APIPlatformConfig(AppConfig):
    """پیکربندیِ اپِ جنگو `apps.api_platform` (نامِ فارسیِ نمایشی: «پلتفرم API»)؛ در INSTALLED_APPS ثبت می‌شود."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.api_platform"
    verbose_name = "پلتفرم API"
