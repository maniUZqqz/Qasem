"""پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/knowledge»).

شامل: کلاس‌ها: GrowthKnowledgeConfig.
استفاده‌کننده: Django از طریقِ INSTALLED_APPS آن را بارگذاری می‌کند.
"""
from django.apps import AppConfig
from django.db.models.signals import post_migrate


class GrowthKnowledgeConfig(AppConfig):
    """پیکربندیِ اپ در Django"""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.growth_engine.knowledge"
    label = "growth_knowledge"
    verbose_name = "جذب مشتری ‹ دانشِ محصول و نویسندهٔ هوشمند"

    def ready(self):
        """اجرا هنگامِ بالا آمدنِ Django (ثبتِ signalها و غیره)"""
        from .services import seed

        # the default knowledge and templates are in place after every migrate (never overwriting what was edited)
        post_migrate.connect(seed.seed_after_migrate, sender=self, dispatch_uid="growth_knowledge_seed")
