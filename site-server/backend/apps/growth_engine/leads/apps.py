"""پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/leads»).

شامل: کلاس‌ها: GrowthLeadsConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class GrowthLeadsConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.growth_engine.leads"
    label = "growth_leads"
    verbose_name = "جذب مشتری ‹ لیدها"
