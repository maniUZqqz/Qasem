"""پیکربندیِ AppConfig این اپ در Django (اپ «campaigns»).

شامل: کلاس‌ها: CampaignsConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class CampaignsConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.campaigns"
    label = "campaigns"
    verbose_name = "کمپین و انتشار"
