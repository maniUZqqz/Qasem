"""پیکربندیِ AppConfig این اپ در Django (اپ «marketing»).

شامل: کلاس‌ها: MarketingConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class MarketingConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.marketing"
    verbose_name = "بازاریابی و لیدها"
