"""ادمینِ پایگاهِ دانش و پیام‌های تولیدشده.

شامل: کلاس‌ها: KnowledgeItemAdmin, GeneratedMessageAdmin.
استفاده‌کننده: Django هنگامِ بالا آمدن آن را خودکار بارگذاری می‌کند (admin autodiscover).
"""
from django.contrib import admin

from .models import GeneratedMessage, KnowledgeItem


@admin.register(KnowledgeItem)
class KnowledgeItemAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «KnowledgeItemAdmin»

    list_display: ('title', 'section', 'is_active', 'sort_order', 'seed_key').
    """
    name_en = "Product knowledge"
    description = "آنچه نویسندهٔ هوشمند می‌تواند دربارهٔ NM بگوید. برای کارِ روزمره از صفحهٔ «دانشِ محصول» در پنل استفاده کنید."
    list_display = ("title", "section", "is_active", "sort_order", "seed_key")
    list_filter = ("section", "is_active")
    search_fields = ("title", "body")


@admin.register(GeneratedMessage)
class GeneratedMessageAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «GeneratedMessageAdmin»

    متدها: has_add_permission, has_change_permission, has_delete_permission.
    list_display: ('item', 'version', 'status', 'created_at').
    """
    name_en = "AI message versions"
    description = "نسخه‌های پیامی که هوش مصنوعی نوشته؛ فقط برای دیدن."
    list_display = ("item", "version", "status", "created_at")
    list_filter = ("status",)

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
