"""پیکربندیِ اپِ Django «regen»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: RegenConfig
"""

from django.apps import AppConfig


class RegenConfig(AppConfig):
    """پیکربندیِ اپِ Django «regen» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.regen"
    verbose_name = "بازسازیِ یک تکه از ویدیو"
