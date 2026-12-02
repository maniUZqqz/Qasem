"""ثبتِ مدل‌های اپِ «thumbs» در ادمینِ جنگو (/admin/): Thumbnail، IdeaSet.

نقشهٔ فایل (خودکار):
اجزای اصلی: ThumbnailAdmin، IdeaSetAdmin
وابسته به: thumbs.models
"""

from django.contrib import admin

from .models import IdeaSet, Thumbnail


@admin.register(Thumbnail)
class ThumbnailAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «تصویر بندانگشتی» (register (Thumbnail))؛ ستون‌ها: id، title،
    store، format، style، variant، state، created_at.
    """
    list_display = ("id", "title", "store", "format", "style", "variant", "state", "created_at")
    list_filter = ("format", "style", "state")
    search_fields = ("title", "batch", "bg_job")
    raw_id_fields = ("store", "created_by", "asset")


@admin.register(IdeaSet)
class IdeaSetAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «ایده (تنظیم)» (register (IdeaSet))؛ ستون‌ها: id، topic، store،
    via، created_at.
    """
    list_display = ("id", "topic", "store", "via", "created_at")
    list_filter = ("via",)
    raw_id_fields = ("store", "created_by", "product")
