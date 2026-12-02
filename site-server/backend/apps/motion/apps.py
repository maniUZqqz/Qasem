"""پیکربندیِ اپِ Django «motion»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: MotionConfig
"""

from django.apps import AppConfig


class MotionConfig(AppConfig):
    """پیکربندیِ اپِ Django «motion» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.motion"
    verbose_name = "استودیوی موشن"
