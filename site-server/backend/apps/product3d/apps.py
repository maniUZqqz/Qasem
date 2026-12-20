"""پیکربندیِ اپِ Django «product3d»: نام، برچسب و نامِ نمایشی.

نقشهٔ فایل (خودکار):
اجزای اصلی: Product3dConfig
"""

from django.apps import AppConfig


class Product3dConfig(AppConfig):
    """پیکربندیِ اپِ Django «product3d» (نام و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.product3d"
    verbose_name = "مدل سه‌بعدی از عکس محصول"
