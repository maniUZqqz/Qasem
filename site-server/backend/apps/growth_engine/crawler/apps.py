"""پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/crawler»).

شامل: کلاس‌ها: GrowthCrawlerConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig


class GrowthCrawlerConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.growth_engine.crawler"
    label = "growth_crawler"
    verbose_name = "جذب مشتری ‹ مشتری‌یاب"

    def ready(self):
        """اجرا هنگامِ بالا آمدنِ Django (ثبتِ signalها و غیره) — یادداشتِ کد: a block on the Growth
        dashboard, without touching the dashboard's own code
        """
        # a block on the Growth dashboard, without touching the dashboard's own code
        from apps.growth_engine.analytics import registry

        from .services import dashboard

        registry.register("finder", dashboard.block)
