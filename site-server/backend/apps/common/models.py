"""مدلِ پایهٔ مشترکِ اپ‌ها: `TimeStampedModel` (فیلدهای `created_at` و `updated_at`). مدلِ جدولی در این اپ نیست."""

from django.db import models


class TimeStampedModel(models.Model):
    """مدلِ انتزاعیِ زمان‌دار: `created_at` (هنگامِ ساخت، خودکار) و `updated_at` (آخرین ویرایش،
    خودکار). مدل‌های دیگر از آن ارث می‌برند؛ جدولِ جدا ندارد.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """`abstract = True`: فقط پایه است و جدول نمی‌سازد."""

        abstract = True
