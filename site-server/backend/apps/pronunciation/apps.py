"""پیکربندیِ AppConfig این اپ در Django (اپ «pronunciation»).

شامل: کلاس‌ها: PronunciationConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class PronunciationConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.pronunciation"
    verbose_name = "تلفظِ صداها"
