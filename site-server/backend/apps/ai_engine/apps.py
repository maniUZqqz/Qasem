"""پیکربندیِ اپِ جنگوی `ai_engine` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`)."""

from django.apps import AppConfig


class AiEngineConfig(AppConfig):
    """پیکربندیِ اپِ جنگو `apps.ai_engine` (نامِ فارسیِ نمایشی: «سایت‌ساز — هوشِ مصنوعی»)؛ در
    INSTALLED_APPS ثبت می‌شود.
    """

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.ai_engine'
    label = 'ai_engine'
    verbose_name = 'سایت‌ساز — هوشِ مصنوعی'
