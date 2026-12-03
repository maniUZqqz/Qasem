"""پیکربندیِ AppConfig اپِ «trade» (تجارت، واردات و صادرات).

شامل: کلاسِ TradeConfig. Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class TradeConfig(AppConfig):
    """پیکربندیِ اپ در Django."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.trade"
    verbose_name = "تجارت، واردات و صادرات"
