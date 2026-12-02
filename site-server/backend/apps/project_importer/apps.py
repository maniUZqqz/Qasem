"""پیکربندیِ AppConfig این اپ در Django (اپ «project_importer»).

شامل: کلاس‌ها: ProjectImporterConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class ProjectImporterConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.project_importer'
    label = 'project_importer'
    verbose_name = 'سایت‌ساز — واردکردنِ پروژه'
