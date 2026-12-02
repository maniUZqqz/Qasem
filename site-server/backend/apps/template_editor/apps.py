"""پیکربندیِ اپِ «ویرایشگرِ قالب» (template_editor). این اپ مدلِ دیتابیسِ خودش را ندارد؛ مدل‌های
صفحه در apps.projects اند.

نقشهٔ فایل (خودکار):
اجزای اصلی: TemplateEditorConfig
"""

from django.apps import AppConfig


class TemplateEditorConfig(AppConfig):
    """پیکربندیِ اپِ Django «template_editor» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.template_editor'
    label = 'template_editor'
    verbose_name = 'ویرایشگرِ قالب'
