"""پیکربندیِ اپِ Django «content»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: ContentConfig
"""

from django.apps import AppConfig


class ContentConfig(AppConfig):
    """پیکربندیِ اپِ Django «content» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.content"
    label = "content"
    verbose_name = "محتوای تولیدشده"
