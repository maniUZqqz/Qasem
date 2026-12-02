"""پیکربندیِ اپِ Django «photoedit»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: PhotoEditConfig
"""

from django.apps import AppConfig


class PhotoEditConfig(AppConfig):
    """پیکربندیِ اپِ Django «photoedit» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.photoedit"
    verbose_name = "ادیتورِ عکس"
