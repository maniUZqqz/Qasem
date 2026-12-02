# -*- coding: utf-8 -*-
"""تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «project_importer»).

شامل: کلاس‌ها: ImportReportAdmin.
استفاده‌کننده: Django هنگامِ بالا آمدن آن را خودکار بارگذاری می‌کند (admin autodiscover).
"""
from django.contrib import admin

from .models import ImportReport


@admin.register(ImportReport)
class ImportReportAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «ImportReportAdmin»

    list_display: ['project', 'level', 'created_at'].
    """
    name_en = 'Studio import reports'
    description = 'گزارشِ واردکردنِ یک پروژهٔ جنگوی موجود به سایت‌ساز (چه شناخته شد، چه نشد).'
    list_display = ['project', 'level', 'created_at']
