"""پیکربندیِ اپِ Django «motionlib»: نام، برچسب و نامِ نمایشی."""

from django.apps import AppConfig


class MotionlibConfig(AppConfig):
    """پیکربندیِ اپِ «کتابخانهٔ حرکت و مدل»."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.motionlib"
    verbose_name = "کتابخانهٔ حرکت و مدل"
