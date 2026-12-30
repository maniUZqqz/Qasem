"""ادمینِ «گزارشِ ایراد» تا اعلانِ کارکنان جایی برای باز کردن داشته باشد."""
from django.contrib import admin

from .models import BugReport


@admin.register(BugReport)
class BugReportAdmin(admin.ModelAdmin):
    """فهرستِ گزارش‌ها؛ وضعیت و پاسخ قابلِ ویرایش است."""

    name_en = "Bug reports"
    description = "ایرادهایی که کاربران از داخل پنل گزارش کرده‌اند."
    list_display = ["created_at", "user", "section_title", "note", "state"]
    list_filter = ["state"]
    search_fields = ["note", "section_title", "user__username"]
    readonly_fields = ["store", "user", "section", "section_title", "page_url", "note", "screenshot", "context"]

    def has_add_permission(self, request):
        """گزارش فقط از پنل ساخته می‌شود."""
        return False
