"""ادمینِ موبایل: دستگاه‌ها، پیامک‌ها، opt-out و تماس‌ها.

شامل: کلاس‌ها: DeviceAdmin, SmsAdmin, OptOutAdmin, CallAdmin.
استفاده‌کننده: Django هنگامِ بالا آمدن آن را خودکار بارگذاری می‌کند (admin autodiscover).
"""
from django.contrib import admin

from . import models as m


@admin.register(m.MobileDevice)
class DeviceAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «DeviceAdmin»

    list_display: ('name', 'user', 'model', 'last_seen_at', 'revoked_at').
    """
    list_display = ("name", "user", "model", "last_seen_at", "revoked_at")
    readonly_fields = ("token_hash", "token_prefix", "install_id")
    exclude = ("token_hash",)


@admin.register(m.SmsMessage)
class SmsAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «SmsAdmin»

    list_display: ('to_number', 'kind', 'state', 'device', 'created_at').
    """
    list_display = ("to_number", "kind", "state", "device", "created_at")
    list_filter = ("state", "kind")


@admin.register(m.SmsOptOut)
class OptOutAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «OptOutAdmin»

    list_display: ('number', 'reason', 'created_at').
    """
    list_display = ("number", "reason", "created_at")


@admin.register(m.MobileCall)
class CallAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «CallAdmin»

    list_display: ('number', 'direction', 'status', 'started_at').
    """
    list_display = ("number", "direction", "status", "started_at")
    exclude = ("transcript", "segments")


@admin.register(m.AppRelease)
class AppReleaseAdmin(admin.ModelAdmin):
    """نسخه‌های برنامهٔ گوشی: خاموش/روشن و متنِ «چه چیزی تازه است». گذاشتنِ فایل فقط از پنل یا فرمان، چون آن‌جا فایل سنجیده می‌شود."""
    list_display = ("version", "build", "is_active", "downloads", "created_at")
    list_editable = ("is_active",)
    fields = ("version", "build", "is_active", "min_build", "notes", "downloads", "size", "sha256", "file", "created_at")
    readonly_fields = ("version", "build", "downloads", "size", "sha256", "file", "created_at")

    def has_add_permission(self, request):
        """افزودن از این‌جا نه: نسخه و کلیدِ امضا باید از خودِ فایل خوانده شود."""
        return False


admin.site.register(m.MobileSettings)
admin.site.register(m.SmsCampaignApproval)
admin.site.register(m.MobileActionLog)
admin.site.register(m.ProductPricing)
