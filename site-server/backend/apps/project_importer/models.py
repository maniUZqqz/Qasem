# -*- coding: utf-8 -*-
"""مدلِ ImportReport: گزارشِ تحلیل/وارد کردنِ یک پروژهٔ Django (سطح و پیام‌ها).

شامل: کلاس‌ها: ImportReport.
استفاده‌کننده‌ها: project_importer/admin.py، project_importer/importer.py.
"""
from django.db import models


class ImportReport(models.Model):
    """گزارشِ سازگاریِ یک پروژهٔ واردشده (idea.md §۸ گامِ ۳)."""
    LEVELS = [(1, 'سطح ۱ — فقط مشاهده'), (2, 'سطح ۲ — ویرایشِ قالب‌ها و افزودنِ اپِ تازه'),
              (3, 'سطح ۳ — توسعهٔ گرافیکیِ عمیق')]
    project = models.OneToOneField('projects.Project', on_delete=models.CASCADE, related_name='import_report')
    level = models.PositiveSmallIntegerField(choices=LEVELS, default=1, verbose_name='سطحِ پشتیبانی')
    data = models.TextField(blank=True, verbose_name='تحلیل (JSON)')
    warnings = models.TextField(blank=True, verbose_name='هشدارها')
    unsupported = models.TextField(blank=True, verbose_name='پشتیبانی‌نشده')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """تنظیماتِ جدولِ مدل (ترتیب، نام، ایندکس و ...)"""
        verbose_name = 'گزارشِ واردکردن'
        verbose_name_plural = 'گزارش‌های واردکردن'

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return '%s — سطح %d' % (self.project.slug, self.level)

    @property
    def warning_list(self):
        """ویژگیِ محاسبه‌شدهٔ «warning list» (بدونِ پرانتز خوانده می‌شود)

        خروجی: list.
        """
        return [x for x in self.warnings.splitlines() if x.strip()]

    @property
    def unsupported_list(self):
        """ویژگیِ محاسبه‌شدهٔ «unsupported list» (بدونِ پرانتز خوانده می‌شود)

        خروجی: list.
        """
        return [x for x in self.unsupported.splitlines() if x.strip()]
