"""پیکربندیِ اپِ Django «mascot»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: MascotConfig
"""

from django.apps import AppConfig


class MascotConfig(AppConfig):
    """پیکربندیِ اپِ Django «mascot» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.mascot"
    verbose_name = "ماسکوتِ برند"
