"""ثبتِ مدل‌های اپِ «shoot» در ادمینِ جنگو (/admin/): ShootSession، ShootTake، ShootOutput.

نقشهٔ فایل (خودکار):
اجزای اصلی: ShootSessionAdmin، ShootTakeAdmin، ShootOutputAdmin
وابسته به: shoot.models
"""

from django.contrib import admin

from .models import ShootOutput, ShootSession, ShootTake


@admin.register(ShootSession)
class ShootSessionAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «نشستِ فیلم‌برداری» (register (ShootSession))؛ ستون‌ها: id،
    store، product، purpose، state، plan_source، created_at.
    """
    list_display = ("id", "store", "product", "purpose", "state", "plan_source", "created_at")
    list_filter = ("purpose", "state", "plan_source")
    raw_id_fields = ("store", "product", "created_by")


@admin.register(ShootTake)
class ShootTakeAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «برداشتنِ فیلم‌برداری» (register (ShootTake))؛ ستون‌ها: id،
    session، shot، kind، ok، accepted، score، created_at.
    """
    list_display = ("id", "session", "shot", "kind", "ok", "accepted", "score", "created_at")
    list_filter = ("kind", "ok", "accepted")
    raw_id_fields = ("session",)


@admin.register(ShootOutput)
class ShootOutputAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «خروجیِ فیلم‌برداری» (register (ShootOutput))؛ ستون‌ها: id،
    session، kind، aspect، version، state، created_at.
    """
    list_display = ("id", "session", "kind", "aspect", "version", "state", "created_at")
    list_filter = ("kind", "state")
    raw_id_fields = ("session",)
