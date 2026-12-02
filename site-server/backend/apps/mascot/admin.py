"""ثبتِ مدل‌های اپِ «mascot» در ادمینِ جنگو (/admin/): Mascot، MascotRender.

نقشهٔ فایل (خودکار):
اجزای اصلی: MascotAdmin، MascotRenderAdmin
وابسته به: mascot.models
"""

from django.contrib import admin

from .models import Mascot, MascotRender


@admin.register(Mascot)
class MascotAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «ماسکوت» (register (Mascot))؛ ستون‌ها: id، name، store، role،
    version، locked، updated_at.
    """
    list_display = ("id", "name", "store", "role", "version", "locked", "updated_at")
    list_filter = ("role", "locked")
    search_fields = ("name",)


@admin.register(MascotRender)
class MascotRenderAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «رندرِ ماسکوت» (register (MascotRender))؛ ستون‌ها: id، mascot،
    kind، version، width، height، created_at.
    """
    list_display = ("id", "mascot", "kind", "version", "width", "height", "created_at")
    list_filter = ("kind",)
