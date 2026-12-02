"""پیکربندیِ AppConfig این اپ در Django (اپ «mktplan»).

شامل: کلاس‌ها: MktplanConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class MktplanConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.mktplan"
    verbose_name = "برنامهٔ بازاریابی و راهنمای آزمون"
