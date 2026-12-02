"""پیکربندیِ AppConfig این اپ در Django (اپ «img2code»).

شامل: کلاس‌ها: Img2CodeConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class Img2CodeConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.img2code"
    verbose_name = "تصویر به کد (اسکرین‌شات ⇒ صفحهٔ قابل‌ویرایش در سایت‌ساز)"
