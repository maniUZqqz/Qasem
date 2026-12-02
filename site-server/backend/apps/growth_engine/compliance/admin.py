"""ادمینِ بخشِ انطباق (compliance): تنظیماتِ رشد، فهرستِ مسدودها (suppression) و سابقهٔ حسابرسی.

شامل: کلاس‌ها: GrowthSettingsAdmin, SuppressionEntryAdmin, AuditEntryAdmin.
استفاده‌کننده: Django هنگامِ بالا آمدن آن را خودکار بارگذاری می‌کند (admin autodiscover).
"""
from django.contrib import admin

from .models import AuditEntry, GrowthSettings, SuppressionEntry


@admin.register(GrowthSettings)
class GrowthSettingsAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «GrowthSettingsAdmin»

    متدها: has_add_permission, has_delete_permission.
    list_display: ('__str__', 'sending_enabled', 'emergency_stop', 'daily_cap', 'updated_at').
    """
    name_en = "Growth settings"
    description = "هویتِ فرستندهٔ پیام‌ها، سقفِ روزانه، فاصلهٔ ارسال و کلیدهای توقف. برای کارِ روزمره از صفحهٔ «تنظیماتِ جذب مشتری» در پنل استفاده کنید."
    list_display = ("__str__", "sending_enabled", "emergency_stop", "daily_cap", "updated_at")
    readonly_fields = ("updated_by", "updated_at")

    def has_add_permission(self, request):
        """اجازهٔ افزودن در ادمین

        ورودی: request؛ خروجی: bool.
        مدل‌ها ⇐ خواندن: GrowthSettings.
        """
        return not GrowthSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        """اجازهٔ حذف در ادمین

        ورودی: request, obj=None؛ خروجی: bool.
        """
        return False


@admin.register(SuppressionEntry)
class SuppressionEntryAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «SuppressionEntryAdmin»

    list_display: ('value', 'kind', 'reason', 'created_by', 'created_at').
    """
    name_en = "Do-not-contact list"
    description = "تلفن، ایمیل، سایت یا اینستاگرامی که هیچ پیامی نباید برایش برود."
    list_display = ("value", "kind", "reason", "created_by", "created_at")
    list_filter = ("kind", "reason")
    search_fields = ("value", "note")
    readonly_fields = ("normalized", "created_by", "created_at")


@admin.register(AuditEntry)
class AuditEntryAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «AuditEntryAdmin»

    متدها: has_add_permission, has_change_permission, has_delete_permission.
    list_display: ('created_at', 'kind', 'summary', 'actor').
    """
    name_en = "Growth audit log"
    description = "ردِ فقط‌خواندنیِ کارهای مهمِ پیام‌رسانی: تغییرِ تنظیمات، توقف، تأیید، ارسال."
    list_display = ("created_at", "kind", "summary", "actor")
    list_filter = ("kind",)
    readonly_fields = [f.name for f in AuditEntry._meta.fields]

    def has_add_permission(self, request):
        """اجازهٔ افزودن در ادمین

        ورودی: request؛ خروجی: bool.
        """
        return False

    def has_change_permission(self, request, obj=None):
        """اجازهٔ ویرایش در ادمین

        ورودی: request, obj=None؛ خروجی: bool.
        """
        return False

    def has_delete_permission(self, request, obj=None):
        """اجازهٔ حذف در ادمین

        ورودی: request, obj=None؛ خروجی: request.user.is_superuser.
        """
        return request.user.is_superuser
