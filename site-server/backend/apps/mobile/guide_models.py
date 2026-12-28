"""«راهنمای زندهٔ تماس»: جدول‌های آن (متن‌های فروشگاه، تماسِ راهنمایی‌شده و دکمه‌هایی که فروشنده زده).

مدل‌ها: CallPlaybook (وضعِ آماده‌سازیِ هوش مصنوعیِ هر فروشگاه)، PlaybookLine (یک جملهٔ ویرایش‌شدهٔ فروشگاه یا پیشنهادِ هوش مصنوعی)،
CallGuideSession (یک تماس: یادداشت و نتیجه)، CallGuideTap (مشتری چه گفت و چه جوابی نشان داده شد).
از models.py import می‌شود تا Django آن‌ها را ببیند.
"""
from __future__ import annotations

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.common.models import TimeStampedModel


class CallPlaybook(TimeStampedModel):
    """وضعِ «جواب‌های بهتر با هوش مصنوعی» برای یک فروشگاه (در حالِ ساخت، در صف، تمام، ناموفق)."""

    store = models.OneToOneField("stores.Store", on_delete=models.CASCADE, related_name="call_playbook")
    ai_state = models.CharField(max_length=10, blank=True)
    ai_message = models.CharField(max_length=300, blank=True)
    ai_at = models.DateTimeField(null=True, blank=True)


class PlaybookLine(TimeStampedModel):
    """یک جملهٔ راهنمای تماس که با پیش‌فرض فرق دارد.

    `text` فقط به دستِ خودِ فروشگاه نوشته می‌شود و `ai_text` فقط به دستِ هوش مصنوعی؛ پس پیشنهادِ تازه هیچ‌وقت ویرایشِ فروشگاه را
    رونویسی نمی‌کند. `product` خالی یعنی برای همهٔ محصول‌ها.
    """

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="call_lines")
    product = models.ForeignKey("products.Product", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    section = models.CharField(max_length=12)
    key = models.CharField(max_length=40)
    title = models.CharField(max_length=120, blank=True)
    text = models.TextField(blank=True)
    ai_text = models.TextField(blank=True)
    hidden = models.BooleanField(default=False)
    updated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        """هر جمله برای هر محصول (و یک بار برای «همهٔ محصول‌ها») فقط یک ردیف دارد."""

        constraints = [
            models.UniqueConstraint(fields=["store", "section", "key", "product"], condition=Q(product__isnull=False),
                                    name="mobile_line_once_product"),
            models.UniqueConstraint(fields=["store", "section", "key"], condition=Q(product__isnull=True), name="mobile_line_once_store"),
        ]


class CallGuideSession(TimeStampedModel):
    """یک تماس که با صفحهٔ «راهنمای تماس» همراهی شده: یادداشتِ فروشنده و نتیجه. `client_key` را مرورگر می‌سازد تا ذخیرهٔ دوباره تکراری نشود."""

    class Outcome(models.TextChoices):
        """نتیجهٔ تماس، همان دکمه‌های پایینِ صفحه."""

        SALE = "sale", "فروش شد"
        FOLLOWUP = "followup", "باید پیگیری شود"
        NO = "no", "نخرید"
        NOANSWER = "noanswer", "جواب نداد"

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="call_sessions")
    client_key = models.UUIDField(unique=True)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    call = models.ForeignKey("mobile.MobileCall", null=True, blank=True, on_delete=models.SET_NULL, related_name="guide_sessions")
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    product = models.ForeignKey("products.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    number = models.CharField(max_length=20, blank=True, db_index=True)
    name = models.CharField(max_length=200, blank=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=10, choices=Outcome.choices, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        """تازه‌ترین تماس اول."""

        ordering = ["-started_at", "-id"]


class CallGuideTap(models.Model):
    """مشتری چیزی گفت و فروشنده دکمه‌اش را زد: کدام اعتراض و کدام جواب. در هر تماس هر اعتراض یک بار شمرده می‌شود."""

    session = models.ForeignKey(CallGuideSession, on_delete=models.CASCADE, related_name="taps")
    key = models.CharField(max_length=40)
    title = models.CharField(max_length=120)
    answer = models.CharField(max_length=500, blank=True)
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        """به ترتیبِ زدن."""

        ordering = ["at", "id"]
        constraints = [models.UniqueConstraint(fields=["session", "key"], name="mobile_tap_once")]
