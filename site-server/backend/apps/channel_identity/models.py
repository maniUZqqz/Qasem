"""مدل‌های «هویتِ کانال»: خودِ هویت (نسخهٔ فعال)، تاریخچهٔ نسخه‌ها و گزارش‌های سنجشِ هم‌خوانی.

سه جدول:

* ``ChannelIdentity``        — یک هویت برای هر (فروشگاه، کانال)؛ ``data`` همیشه نسخهٔ فعال است (شکلِ آن: schema.py).
* ``ChannelIdentityVersion`` — هر تغییرِ عمدی یک نسخهٔ تازه می‌سازد و هرگز ویرایش یا پاک نمی‌شود؛ «بازگشت» هم یک نسخهٔ تازه است.
* ``ConsistencyReport``      — نتیجهٔ سنجشِ یک محتوا با هویتِ همان زمان (برای امتیازِ هم‌خوانیِ N پستِ اخیر و پیگیریِ روند).

اصل: هویت «عمداً» عوض می‌شود. هیچ مولدی آن را بی‌صدا تغییر نمی‌دهد؛ ویزارد فقط پیش‌نویس پیشنهاد می‌دهد و تأییدِ کاربر
لازم است (``service.save_version``).
"""
from django.contrib.auth.models import User
from django.db import models

from apps.common.models import TimeStampedModel
from apps.stores.models import Store


class ChannelIdentity(TimeStampedModel):
    """هویتِ یک کانالِ یک فروشگاه (نسخهٔ فعال).

    فیلدها: store, channel, current_version, data, confirmed_at, confirmed_by.
    روابط: store⇒Store، confirmed_by⇒User.
    """
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="channel_identities")
    channel = models.CharField(max_length=30, default="instagram")
    current_version = models.PositiveIntegerField(default=0)
    #: نسخهٔ فعالِ پروفایل (شکل: apps.channel_identity.schema.blank)
    data = models.JSONField(default=dict, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        """یک هویت برای هر فروشگاه و کانال."""
        verbose_name = "هویتِ کانال"
        verbose_name_plural = "هویتِ کانال‌ها"
        constraints = [models.UniqueConstraint(fields=["store", "channel"], name="channel_identity_one_per_channel")]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.store_id}/{self.channel} v{self.current_version}"


class ChannelIdentityVersion(TimeStampedModel):
    """یک نسخهٔ ثبت‌شدهٔ هویت (تغییرناپذیر).

    فیلدها: identity, version, data, note, source, changes, changed_by.
    """
    identity = models.ForeignKey(ChannelIdentity, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField()
    data = models.JSONField(default=dict)
    #: یادداشتِ کاربر دربارهٔ «چرا عوض شد»
    note = models.CharField(max_length=300, blank=True)
    #: manual | wizard | rollback
    source = models.CharField(max_length=20, default="manual")
    #: فهرستِ تغییرها به فارسی (diff با نسخهٔ قبل): [{"path", "label", "before", "after"}]
    changes = models.JSONField(default=list, blank=True)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        """نسخه‌ها به ترتیبِ نزولِ شماره؛ شمارهٔ نسخه در هر هویت یکتاست."""
        verbose_name = "نسخهٔ هویتِ کانال"
        verbose_name_plural = "نسخه‌های هویتِ کانال"
        ordering = ["-version"]
        constraints = [models.UniqueConstraint(fields=["identity", "version"], name="channel_identity_version_unique")]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.identity_id} v{self.version}"


class ConsistencyReport(TimeStampedModel):
    """نتیجهٔ سنجشِ یک محتوا با هویتِ کانال.

    فیلدها: store, identity_version, subject_type, subject_id, score, topic, style, tone, verdict, warnings, sample.
    """
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="consistency_reports")
    identity_version = models.PositiveIntegerField(default=0)
    #: plan_item | caption | campaign | manual
    subject_type = models.CharField(max_length=20, default="manual")
    subject_id = models.CharField(max_length=40, blank=True)
    score = models.FloatField(default=0)
    topic = models.FloatField(default=0)
    style = models.FloatField(default=0)
    tone = models.FloatField(default=0)
    #: ok | warn | drift
    verdict = models.CharField(max_length=8, default="ok")
    warnings = models.JSONField(default=list, blank=True)
    #: ابتدای متنِ سنجیده‌شده (۲۰۰ نویسه) برای نمایش در تاریخچه؛ دادهٔ شخصی نیست (متنِ خودِ فروشگاه است)
    sample = models.CharField(max_length=200, blank=True)

    class Meta:
        """تازه‌ترین‌ها اول؛ ایندکس برای امتیازِ N پستِ اخیر."""
        verbose_name = "گزارشِ هم‌خوانی"
        verbose_name_plural = "گزارش‌های هم‌خوانی"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["store", "subject_type", "subject_id"])]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.subject_type}:{self.subject_id} {self.score:.0f} {self.verdict}"
