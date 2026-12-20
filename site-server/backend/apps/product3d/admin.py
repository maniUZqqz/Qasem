"""ثبتِ مدل‌های «product3d» در ادمینِ Django (فقط خواندنیِ وضعیت‌ها؛ برای پشتیبانی)."""
from django.contrib import admin

from .models import Product3D, Product3DPull


@admin.register(Product3D)
class Product3DAdmin(admin.ModelAdmin):
    """ادمینِ «مدلِ سه‌بعدیِ محصول»: فهرست با وضعیت و موتور، جست‌وجو با عنوان."""
    list_display = ("id", "title", "store", "engine", "state", "is_public", "created_at")
    list_filter = ("state", "engine", "is_public")
    search_fields = ("title", "token")
    readonly_fields = ("token", "job_uid", "result", "files", "photos")


@admin.register(Product3DPull)
class Product3DPullAdmin(admin.ModelAdmin):
    """ادمینِ «درخواستِ دریافتِ فایل»."""
    list_display = ("id", "model", "state", "expires_at", "created_at")
    list_filter = ("state",)
