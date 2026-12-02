"""پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/discovery»).

شامل: کلاس‌ها: GrowthDiscoveryConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class GrowthDiscoveryConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.growth_engine.discovery"
    label = "growth_discovery"
    verbose_name = "جذب مشتری ‹ کشف"
