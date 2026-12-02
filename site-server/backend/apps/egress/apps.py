"""پیکربندیِ AppConfig این اپ در Django (اپ «egress»).

شامل: کلاس‌ها: EgressConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class EgressConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.egress"
    label = "egress"
    verbose_name = "پراکسی و VPN"

    def ready(self):
        """اجرا هنگامِ بالا آمدنِ Django (ثبتِ signalها و غیره)"""
        from . import signals  # noqa: F401  (a saved proxy / route makes every process re-read the table)
