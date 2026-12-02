"""پیکربندیِ اپِ جنگوی `accounts` (نام و برچسب) که در INSTALLED_APPS ثبت می‌شود."""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """تنظیماتِ اپِ `apps.accounts` برای جنگو: نامِ پایتونی، برچسب (`accounts`) و نامِ فارسیِ نمایشی
    «کاربران و دسترسی».
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    label = "accounts"
    verbose_name = "کاربران و دسترسی"
