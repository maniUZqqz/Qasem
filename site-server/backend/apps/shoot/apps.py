"""پیکربندیِ اپِ Django «shoot»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: ShootConfig
"""

from django.apps import AppConfig


class ShootConfig(AppConfig):
    """پیکربندیِ اپِ Django «shoot» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.shoot"
    verbose_name = "فیلم‌برداریِ هدایت‌شده"
