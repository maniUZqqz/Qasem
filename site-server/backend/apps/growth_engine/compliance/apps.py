"""پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/compliance»).

شامل: کلاس‌ها: GrowthComplianceConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class GrowthComplianceConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.growth_engine.compliance"
    label = "growth_compliance"
    verbose_name = "جذب مشتری ‹ رعایتِ قواعد"

    def ready(self):
        """اجرا هنگامِ بالا آمدنِ Django (ثبتِ signalها و غیره)"""
        from apps.growth_engine.analytics import registry

        from .services import dashboard

        registry.register("compliance", dashboard.block)
