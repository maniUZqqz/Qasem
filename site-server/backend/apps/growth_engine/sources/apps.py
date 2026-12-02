"""پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/sources»).

شامل: کلاس‌ها: GrowthSourcesConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class GrowthSourcesConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.growth_engine.sources"
    label = "growth_sources"
    verbose_name = "جذب مشتری ‹ منبع‌ها"
