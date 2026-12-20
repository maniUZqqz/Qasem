"""ثبتِ مدل‌های کتابخانهٔ حرکت و مدل در ادمینِ جنگو (فقط‌خواندنیِ تقریبی؛ ویرایشِ اصلی از پنل است)."""
from django.contrib import admin

from .models import AssetJob, CharacterModel, MotionClip, MotionTimeline


@admin.register(MotionClip)
class MotionClipAdmin(admin.ModelAdmin):
    """فهرستِ کلیپ‌ها با فیلترِ دسته/منبع/مجوز."""
    list_display = ("slug", "name_fa", "category", "source", "licence", "duration", "loopable", "visibility", "status")
    list_filter = ("category", "source", "licence", "visibility", "status", "loopable")
    search_fields = ("slug", "name_fa", "name_en")


@admin.register(CharacterModel)
class CharacterModelAdmin(admin.ModelAdmin):
    """فهرستِ مدل‌ها."""
    list_display = ("slug", "name_fa", "kind", "rig_status", "triangles", "licence", "visibility", "status")
    list_filter = ("kind", "rig_status", "licence", "visibility", "status")
    search_fields = ("slug", "name_fa")


@admin.register(MotionTimeline)
class MotionTimelineAdmin(admin.ModelAdmin):
    """نوارهای زمانیِ حرکت‌ساز."""
    list_display = ("name", "store", "owner", "updated_at")


@admin.register(AssetJob)
class AssetJobAdmin(admin.ModelAdmin):
    """کارهای سنگینِ روی گره."""
    list_display = ("id", "kind", "status", "store", "uid", "created_at")
    list_filter = ("kind", "status")
