"""پیکربندیِ اپِ Django «multiangle»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: MultiangleConfig
"""

from django.apps import AppConfig


class MultiangleConfig(AppConfig):
    """پیکربندیِ اپِ Django «multiangle» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.multiangle"
    verbose_name = "چندزاویه (ویدیو با چند زاویه از یک دوربین)"
