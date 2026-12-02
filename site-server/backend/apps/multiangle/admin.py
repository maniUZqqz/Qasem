"""ثبتِ مدل‌های اپِ «multiangle» در ادمینِ جنگو (/admin/): MultiAngleRun.

نقشهٔ فایل (خودکار):
اجزای اصلی: MultiAngleRunAdmin
وابسته به: multiangle.models
"""

from django.contrib import admin

from .models import MultiAngleRun


@admin.register(MultiAngleRun)
class MultiAngleRunAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «اجرای زاویهٔ چند» (register (MultiAngleRun))؛ ستون‌ها: id، mode،
    state، title، store، created_at.
    """
    list_display = ("id", "mode", "state", "title", "store", "created_at")
    list_filter = ("mode", "state")
    search_fields = ("title", "job_uid", "source_ref")
    readonly_fields = ("plan", "files", "params", "warnings", "checks")
