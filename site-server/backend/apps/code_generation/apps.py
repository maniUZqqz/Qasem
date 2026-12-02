"""پیکربندیِ اپِ Django «code_generation»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ
اپ.

نقشهٔ فایل (خودکار):
اجزای اصلی: CodeGenerationConfig
"""

from django.apps import AppConfig


class CodeGenerationConfig(AppConfig):
    """پیکربندیِ اپِ Django «code_generation» (نام، برچسب و نامِ نمایشی)."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.code_generation'
    label = 'code_generation'
    verbose_name = 'موتورِ تولیدِ کد'
