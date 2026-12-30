"""پیکربندیِ اپِ جنگوی `insight_hooks`: هنگامِ بالا آمدنِ جنگو سیگنال‌های رویدادها و ساختِ ردیف‌های پیش‌فرض را وصل می‌کند."""

from django.apps import AppConfig


class InsightHooksConfig(AppConfig):
    """اپِ «اتصال کنترل بازدید به NM»؛ در INSTALLED_APPS ثبت می‌شود (فقط کد دارد، جدولِ دیتابیس ندارد)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.insight_hooks"
    label = "insight_hooks"
    verbose_name = "اتصال کنترل بازدید به NM"

    def ready(self):
        """یک‌بار هنگامِ بالا آمدنِ جنگو: گیرنده‌های سیگنالِ رویدادها (events.connect؛ خودشان اگر اتصال خاموش باشد بی‌اثرند) و
        post_migrate ِ ساختِ پیش‌فرض‌ها (seed.connect) و خبرِ آزمایش‌های A/B به سایتِ عمومی (ab_api.connect) را وصل می‌کند؛ دو تای آخر فقط وقتی
        nm_insight در INSTALLED_APPS است.
        """
        from django.conf import settings

        from . import events, seed

        events.connect()
        if "nm_insight" in settings.INSTALLED_APPS:
            from . import ab_api

            seed.connect()
            ab_api.connect()
