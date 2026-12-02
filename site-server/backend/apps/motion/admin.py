"""ثبتِ مدل‌های اپِ «motion» در ادمینِ جنگو (/admin/): MotionRender، MotionAsset.

نقشهٔ فایل (خودکار):
اجزای اصلی: MotionRenderAdmin، MotionAssetAdmin
وابسته به: motion.models
"""

from django.contrib import admin

from .models import MotionAsset, MotionRender


@admin.register(MotionRender)
class MotionRenderAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «رندرِ موشن» (register (MotionRender))؛ ستون‌ها: id، title،
    store، mode، style، state، target، created_at.
    """
    list_display = ("id", "title", "store", "mode", "style", "state", "target", "created_at")
    list_filter = ("state", "mode", "target")
    search_fields = ("title", "style")
    readonly_fields = ("created_at", "updated_at")


@admin.register(MotionAsset)
class MotionAssetAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «داراییِ موشن» (register (MotionAsset))؛ ستون‌ها: id، title،
    store، width، height، created_at.
    """
    list_display = ("id", "title", "store", "width", "height", "created_at")
