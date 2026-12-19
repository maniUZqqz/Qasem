"""پیکربندیِ AppConfig این اپ در Django (اپ «channel_identity»).

شامل: کلاس‌ها: ChannelIdentityConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class ChannelIdentityConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.channel_identity"
    verbose_name = "هویتِ کانال"
