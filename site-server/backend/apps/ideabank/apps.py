"""پیکربندیِ AppConfig این اپ در Django (اپ «ideabank»).

شامل: کلاس‌ها: IdeabankConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class IdeabankConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.ideabank"
    verbose_name = "بانکِ ایده"
