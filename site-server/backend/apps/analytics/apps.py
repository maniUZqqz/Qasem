"""پیکربندیِ اپِ جنگوی `analytics` که در INSTALLED_APPS ثبت می‌شود."""

from django.apps import AppConfig


class AnalyticsConfig(AppConfig):
    """تنظیماتِ اپِ `apps.analytics`: نامِ پایتونی، برچسب و نامِ فارسیِ «تحلیل و آمار»."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.analytics"
    label = "analytics"
    verbose_name = "تحلیل و آمار"
