"""پیکربندیِ اپِ Django «brandchar»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: BrandcharConfig
وابسته به: brandchar.engine، brandchar.engine.figure
"""

from django.apps import AppConfig


class BrandcharConfig(AppConfig):
    """پیکربندیِ اپِ Django «brandchar»؛ متدِ ready هنگامِ بالا آمدنِ اپ اجرا می‌شود."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.brandchar"
    verbose_name = "شخصیتِ برند"

    def ready(self):                                   # سبک‌های برداری را به موتورِ ماسکوت می‌شناساند
        """اجرا هنگامِ آماده شدنِ اپ: ثبتِ سیگنال‌ها و راه‌اندازیِ اولیه.
        فراخوانی‌ها: figure.register.
        """
        from .engine import figure

        figure.register()
