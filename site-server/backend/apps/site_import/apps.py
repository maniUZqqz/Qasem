"""پیکربندیِ AppConfig این اپ در Django (اپ «site_import»).

شامل: کلاس‌ها: SiteImportConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class SiteImportConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.site_import"
    verbose_name = "ورودِ فروشگاه از روی سایت"
