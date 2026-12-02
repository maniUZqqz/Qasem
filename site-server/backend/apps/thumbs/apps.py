"""پیکربندیِ اپِ Django «thumbs»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: ThumbsConfig
"""

from django.apps import AppConfig


class ThumbsConfig(AppConfig):
    """پیکربندیِ اپِ Django «thumbs» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.thumbs"
    verbose_name = "تامنیل‌ساز"
