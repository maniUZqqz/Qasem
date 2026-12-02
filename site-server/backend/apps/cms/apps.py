"""پیکربندیِ AppConfig این اپ در Django (اپ «cms»).

شامل: کلاس‌ها: CmsConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class CmsConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.cms"
    verbose_name = "وبلاگ و محتوای سایت"

    def ready(self):
        """اجرا هنگامِ بالا آمدنِ Django (ثبتِ signalها و غیره) — یادداشتِ کد: Saving anything the public
        site shows tells the site at once, instead of leaving it up to two minutes behind (see
        signals.py).
        """
        # Saving anything the public site shows tells the site at once,
        # instead of leaving it up to two minutes behind (see signals.py).
        from . import signals

        signals.connect()
