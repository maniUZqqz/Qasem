"""پیکربندیِ اپِ Django «looks»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: LooksConfig
"""

from django.apps import AppConfig


class LooksConfig(AppConfig):
    """پیکربندیِ اپِ Django «looks» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.looks"
    verbose_name = "سبک تصویر"
