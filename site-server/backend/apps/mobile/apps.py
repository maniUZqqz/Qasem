"""پیکربندیِ AppConfig این اپ در Django (اپ «mobile»).

شامل: کلاس‌ها: MobileConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class MobileConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.mobile"
    label = "mobile"
    verbose_name = "موبایل (NM-Mobile)"
