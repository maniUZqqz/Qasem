"""پیکربندیِ AppConfig این اپ در Django (اپ «customers»).

شامل: کلاس‌ها: CustomersConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class CustomersConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.customers"
    label = "customers"
    verbose_name = "فروش و مشتریان"
