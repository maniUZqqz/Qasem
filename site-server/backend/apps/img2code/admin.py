"""ادمینِ تبدیل‌های تصویر به کد (Conversion).

شامل: کلاس‌ها: ConversionAdmin.
استفاده‌کننده: Django هنگامِ بالا آمدن آن را خودکار بارگذاری می‌کند (admin autodiscover).
"""
from django.contrib import admin

from .models import Conversion


@admin.register(Conversion)
class ConversionAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «ConversionAdmin»

    list_display: ('id', 'store', 'title', 'source_kind', 'mode', 'state', 'created_at').
    """
    list_display = ("id", "store", "title", "source_kind", "mode", "state", "created_at")
    list_filter = ("state", "mode", "source_kind")
    search_fields = ("title", "source_url")
    readonly_fields = ("scores", "raw_scores", "report", "warnings")
