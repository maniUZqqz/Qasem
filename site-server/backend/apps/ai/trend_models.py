"""ترندها و ایده‌های محتوا که از آن‌ها ساخته می‌شود: `Trend` (جهانی)، `TrendIdea` (مخصوصِ فروشگاه)،
`TrendRefreshState` (وضعیتِ به‌روزرسانی)، `StoreTrendGroups`.

Trends, and the content ideas made from them. §6 of `ایده‌ها پنل.md`.

**Trends are global; ideas are not.** What is trending in Iran today is a public
fact and the same fact for every shop, so `Trend` rows are shared and fetched
once. What a *particular* shop should make about it depends on their products
and their audience, so `TrendIdea` is per store. Storing a copy of every trend
per store would multiply the same row by the number of customers and still not
answer the question the shop actually has.

**Both carry a clock, for different reasons.** A trend goes stale because the
moment passes. An idea goes stale because the trend under it did — and an idea
whose trend has expired is shown as expired rather than quietly deleted, so a
shop that bookmarked it understands why it is no longer being suggested.
"""
from datetime import timedelta

from django.db import models
from django.utils import timezone

from apps.common.models import TimeStampedModel
from services.research import trends as trend_source


class Trend(TimeStampedModel):
    """One thing people were searching for, in one country, on one day."""

    title = models.CharField(max_length=200)
    region = models.CharField(max_length=4, default="IR")
    #: Google's own wording ("20K+"), kept verbatim. Parsing it into a number we
    #: would then have to defend adds precision we do not have.
    traffic = models.CharField(max_length=40, blank=True)
    context = models.JSONField(default=list, blank=True)
    image = models.URLField(blank=True)
    source = models.CharField(max_length=40, default="google_trends")
    seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: ترتیب ['-seen_at', 'title']؛ 1 ایندکس؛ 1 قید."""

        ordering = ["-seen_at", "title"]
        constraints = [
            models.UniqueConstraint(
                fields=["title", "region", "seen_at"], name="uniq_trend_sighting",
            )
        ]
        indexes = [models.Index(fields=["region", "-seen_at"])]

    def __str__(self):
        """متنِ نمایشِ رکورد (در ادمین و لاگ): `f'{self.title} ({self.region})'`."""
        return f"{self.title} ({self.region})"

    @property
    def is_stale(self) -> bool:
        """«این هفته ترند است» about something eleven days old sends a shop to
        film for a moment that has passed."""
        return timezone.now() - self.seen_at > trend_source.FRESH_FOR

    @property
    def region_title(self) -> str:
        """نامِ فارسیِ منطقهٔ ترند."""
        return trend_source.REGION_TITLES.get(self.region, self.region)

    @property
    def news(self) -> list[dict]:
        """Headlines that explain the trend. Older rows stored bare strings."""
        out = []
        for item in self.context or []:
            if isinstance(item, dict):
                out.append(item)
            elif item:
                out.append({"title": str(item), "url": "", "source": ""})
        return out

    @property
    def age_hours(self) -> int:
        """سنِ ترند به ساعت (از آخرین دیده‌شدن)."""
        return int((timezone.now() - self.seen_at).total_seconds() // 3600)


class TrendIdea(TimeStampedModel):
    """«با این ترند، برای این محصول، این را بساز». §6.2"""

    class Kind(models.TextChoices):
        """گزینه‌های ثابت (enum) `Kind`: VIDEO='VIDEO'، POST='POST'، STORY='STORY'، CAPTION='CAPTION'."""

        VIDEO = "VIDEO", "ویدیو"
        POST = "POST", "پست"
        STORY = "STORY", "استوری"
        CAPTION = "CAPTION", "متن و کپشن"

    class State(models.TextChoices):
        """گزینه‌های ثابت (enum) `State`: OPEN='OPEN'، USED='USED'، DISMISSED='DISMISSED'."""

        OPEN = "OPEN", "پیشنهاد"
        USED = "USED", "ساخته شد"
        DISMISSED = "DISMISSED", "رد شد"

    store = models.ForeignKey(
        "stores.Store", on_delete=models.CASCADE, related_name="trend_ideas",
    )
    trend = models.ForeignKey(
        Trend, on_delete=models.CASCADE, related_name="ideas",
    )
    product = models.ForeignKey(
        "products.Product", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="trend_ideas",
    )
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.VIDEO)
    idea = models.TextField()
    #: Why this trend has anything to do with this shop. An idea that cannot
    #: answer it is not saved — see `apps.ai.trends.suggest`.
    why = models.TextField(blank=True)
    hook = models.CharField(max_length=300, blank=True)
    state = models.CharField(
        max_length=10, choices=State.choices, default=State.OPEN,
    )
    #: Set when the shop pressed "make this", so «۶.۳ اتصال مستقیم» has a record
    #: rather than the idea vanishing into the content page.
    job_id = models.IntegerField(null=True, blank=True)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: ترتیب ['-created_at']؛ 1 ایندکس."""

        ordering = ["-created_at"]
        indexes = [models.Index(fields=["store", "state"])]

    def __str__(self):
        """متنِ نمایشِ رکورد (در ادمین و لاگ): `f'{self.get_kind_display()} · {self.trend.title}'`."""
        return f"{self.get_kind_display()} · {self.trend.title}"

    @property
    def expired(self) -> bool:
        """True اگر ترندِ مربوطه کهنه شده و ایده هنوز باز است."""
        return self.trend.is_stale and self.state == self.State.OPEN


class TrendRefreshState(models.Model):
    """One row (pk=1): when the market trends were last fetched, by what trigger, and
    what went wrong. Shared by the web process, the Celery worker and the tests, so
    «is a refresh already running?» is an atomic UPDATE, not a lock file.
    See ``apps.ai.trend_refresh``."""

    running_since = models.DateTimeField(null=True, blank=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    #: beat | page | manual
    last_trigger = models.CharField(max_length=12, blank=True)
    #: {"fetched": n, "new": n, "problems": [...], "regions": [...], "at": iso}
    last_result = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        """متنِ نمایشِ رکورد (در ادمین و لاگ): `f"trend refresh ({self.last_trigger or '-'})"`."""
        return f"trend refresh ({self.last_trigger or '-'})"


class StoreTrendGroups(TimeStampedModel):
    """The categories the owner chose for the trends page (chips), overriding the
    automatic detection from the shop's text. No row = automatic. Names are keys of
    ``apps.ai.trends.LEXICON``."""

    store = models.OneToOneField(
        "stores.Store", on_delete=models.CASCADE, related_name="trend_groups",
    )
    groups = models.JSONField(default=list, blank=True)

    def __str__(self):
        """متنِ نمایشِ رکورد (در ادمین و لاگ): `f"{self.store_id}: {', '.join(self.groups)}"`."""
        return f"{self.store_id}: {', '.join(self.groups)}"
