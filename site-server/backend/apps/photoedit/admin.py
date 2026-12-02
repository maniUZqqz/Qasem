"""ثبتِ مدل‌های اپِ «photoedit» در ادمینِ جنگو (/admin/): PhotoAsset، PhotoEdit، PhotoProject،
PhotoPreset.

نقشهٔ فایل (خودکار):
اجزای اصلی: PhotoAssetAdmin، PhotoEditAdmin، PhotoProjectAdmin، PhotoPresetAdmin
وابسته به: photoedit.models
"""

from django.contrib import admin

from .models import PhotoAsset, PhotoEdit, PhotoPreset, PhotoProject


@admin.register(PhotoAsset)
class PhotoAssetAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «داراییِ عکس» (register (PhotoAsset))؛ ستون‌ها: id، title، store،
    source_kind، width، height، created_at.
    """
    list_display = ("id", "title", "store", "source_kind", "width", "height", "created_at")
    list_filter = ("source_kind",)
    search_fields = ("title", "source_ref")
    raw_id_fields = ("store", "product", "created_by")


@admin.register(PhotoEdit)
class PhotoEditAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «ویرایشِ عکس» (register (PhotoEdit))؛ ستون‌ها: id، asset، number،
    recipe، state، progress، created_at.
    """
    list_display = ("id", "asset", "number", "recipe", "state", "progress", "created_at")
    list_filter = ("state", "recipe")
    search_fields = ("batch", "compute_job")
    raw_id_fields = ("asset", "created_by")


@admin.register(PhotoProject)
class PhotoProjectAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «پروژهٔ عکس» (register (PhotoProject))؛ ستون‌ها: id، title،
    asset، store، rev، updated_at.
    """
    list_display = ("id", "title", "asset", "store", "rev", "updated_at")
    search_fields = ("title",)
    raw_id_fields = ("store", "asset")


@admin.register(PhotoPreset)
class PhotoPresetAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «پیش‌تنظیمِ عکس» (register (PhotoPreset))؛ ستون‌ها: id، name،
    store، kind، created_at.
    """
    list_display = ("id", "name", "store", "kind", "created_at")
    list_filter = ("kind",)
    search_fields = ("name",)
    raw_id_fields = ("store", "created_by")
