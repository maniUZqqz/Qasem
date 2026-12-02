"""پیکربندیِ اپِ جنگوی `stores` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`)."""

from django.apps import AppConfig


class StoresConfig(AppConfig):
    """پیکربندیِ اپِ جنگو `apps.stores` (نامِ فارسیِ نمایشی: «فروشگاه‌ها»)؛ در INSTALLED_APPS ثبت می‌شود."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.stores"
    label = "stores"
    verbose_name = "فروشگاه‌ها"
