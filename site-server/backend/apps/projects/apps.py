"""پیکربندیِ AppConfig این اپ در Django (اپ «projects»).

شامل: کلاس‌ها: ProjectsConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class ProjectsConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.projects'
    label = 'projects'
    verbose_name = 'سایت‌ساز'
