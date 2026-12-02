"""پیکربندیِ AppConfig این اپ در Django (اپ «igtrends»).

شامل: کلاس‌ها: IgTrendsConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class IgTrendsConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.igtrends"
    label = "igtrends"
    verbose_name = "ترندهای اینستاگرام"
