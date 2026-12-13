"""مدل‌های دیتابیسِ اپِ `stores`: Store، StoreProfile، Membership.
فیلدها و قیدها همان‌جا تعریف شده؛ تغییرِ ساختار ⇒ `makemigrations` + فایلِ مهاجرت.
"""

from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.common.models import TimeStampedModel
from apps.common.utils import unique_slug


class Store(TimeStampedModel):
    """مدلِ «فروشگاه» — مرزِ مستأجر (tenant): هر شیءِ کسب‌وکار به یک فروشگاه تعلق دارد؛ نام، نامِ فارسیِ برند، بستهٔ برند (فقط کارکنان)، تماس، رنگ‌ها و شبکه‌های اجتماعی.

    Tenant boundary: every business object belongs to a Store."""

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="stores")
    name = models.CharField(max_length=200)
    #: نامِ فارسیِ برند برای متنِ فارسی (کپشن، هشتگ، امضا، کاتالوگ، ارائه، پوستر)؛ خالی ⇒ ``apps.stores.brand.display_name`` از لایهٔ تلفظ یا خودِ نام می‌خواند
    brand_name_fa = models.CharField("نامِ فارسیِ برند", max_length=200, blank=True, default="",
                                     help_text="مثلاً «اباوان» برای فروشگاهی که در سایت فقط ABAone لاتین دارد؛ در متن‌های فارسی و هشتگ‌ها همین می‌آید.")
    #: «بستهٔ برند» (۱۴۰۵/۰۹/۱۶): واقعیت‌های تأییدشده و نمونه‌های آمادهٔ یک فروشگاهِ مشخص که در کد می‌ماند ولی با این تنظیم انتخاب می‌شود، نه با نامِ فروشگاه
    #: (کلیدها: ``apps.stores.brand_packs.PACKS``؛ خالی = بدونِ بسته). فقط کارکنان در ادمین عوضش می‌کنند؛ API فروشگاه آن را نمی‌دهد و نمی‌گیرد.
    brand_pack = models.CharField("بستهٔ برند", max_length=40, blank=True, default="",
                                  help_text="کلیدِ بستهٔ آمادهٔ برند (مثلاً chagher)؛ خالی = هیچ. فقط کارکنان.")
    slug = models.SlugField(max_length=220, unique=True, allow_unicode=True, blank=True)
    business_type = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    target_audience = models.CharField(max_length=255, blank=True)
    contact = models.JSONField(default=dict, blank=True)
    logo = models.ImageField(upload_to="stores/logos/", blank=True, null=True)
    colors = models.JSONField(default=dict, blank=True)
    social_links = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: نامِ فارسی «فروشگاه»؛ ترتیب ['-created_at']."""

        verbose_name = "فروشگاه"
        verbose_name_plural = "فروشگاه‌ها"
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        """اگر `slug` خالی باشد از نامِ فروشگاه یک slugِ یکتا می‌سازد؛ سپس ذخیرهٔ معمولی."""
        if not self.slug:
            self.slug = unique_slug(Store, self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        """متنِ نمایشِ رکورد (در ادمین و لاگ): `self.name`."""
        return self.name


class StoreProfile(models.Model):
    """مدلِ «نمایهٔ فروشگاه»: لحنِ برند، سیاست‌ها و ترجیحاتِ هوش مصنوعیِ هر فروشگاه.

    Brand voice, policies and AI preferences for a store."""

    store = models.OneToOneField(Store, on_delete=models.CASCADE, related_name="profile")
    brand_voice = models.CharField(max_length=100, blank=True)
    # NovinHub — publishing straight to the store's own Instagram. Left blank,
    # the shared .env token is used; left blank on both, publishing falls back
    # to the n8n webhook the owner wires up themselves.
    novinhub_token = models.CharField(
        max_length=255, blank=True,
        help_text="توکن اختصاصی نوین‌هاب این فروشگاه (اختیاری)",
    )
    novinhub_account_ids = models.JSONField(
        default=list, blank=True,
        help_text="شناسه‌ی اکانت‌های اینستاگرام که پست روی آن‌ها منتشر می‌شود",
    )
    # The bot token used to be one shared value in `.env`, which meant every
    # shop on the installation answered from the same Telegram bot — two shops
    # could not each have their own, and the second one to connect simply
    # spoke with the first one's voice.
    telegram_bot_token = models.CharField(
        max_length=255, blank=True,
        verbose_name="توکن ربات تلگرام این فروشگاه",
        help_text="از @BotFather. خالی بگذارید تا از ربات مشترک سرویس استفاده شود.",
    )
    tone = models.CharField(max_length=100, blank=True)
    content_style = models.CharField(max_length=100, blank=True)
    visual_preferences = models.JSONField(default=dict, blank=True)
    shipping_policy = models.TextField(blank=True)
    return_policy = models.TextField(blank=True)
    refund_policy = models.TextField(blank=True)
    payment_info = models.TextField(blank=True)
    business_rules = models.TextField(blank=True)
    working_hours = models.JSONField(default=dict, blank=True)
    ai_preferences = models.JSONField(default=dict, blank=True)
    publishing_preferences = models.JSONField(default=dict, blank=True)
    #: The shop owner's own photo, for the last frame of a video (§26). Kept
    #: separate from every generated image on purpose: the value of that frame
    #: is that the viewer believes it was not made up, so it may only ever come
    #: from something a person uploaded.
    owner_photo = models.ImageField(
        upload_to="stores/owner/", null=True, blank=True,
        help_text="عکس واقعی خودتان — آخر ویدیو نشان داده می‌شود",
    )
    owner_caption = models.CharField(
        max_length=120, blank=True,
        help_text="زیر عکس چه بنویسیم؟ مثلاً «مهدی، صاحب فروشگاه»",
    )
    #: How this shop's narration should sound. Only the settings the voice
    #: engine actually has: gender, pitch, speed, loudness. Age, accent and
    #: emotion do not exist for Persian — see services.audio.profile.
    voice_profile = models.JSONField(default=dict, blank=True)
    #: Default for new videos. Overridable per video — a product demo wants
    #: subtitles because most people watch muted, and a mood piece with no
    #: speech does not.
    subtitles_by_default = models.BooleanField(
        default=True, help_text="زیرنویس روی ویدیوهای تازه، مگر اینکه جدا خاموشش کنید",
    )
    subtitles_burned_by_default = models.BooleanField(
        default=False,
        help_text="زیرنویس روی خود تصویر بسوزد؟ اگر نه، فایل SRT جدا داده می‌شود",
    )
    #: The secret in this store's inbound webhook URL. Created on first use
    #: (`apps.customers.webhooks.secret_for`), never shown twice without the
    #: owner asking — it is a bearer credential, and anyone holding the URL can
    #: deliver a message that runs the sales agent on the shop's quota.
    webhook_secret = models.CharField(max_length=64, blank=True, db_index=True)
    #: How to *say* names the voice engine gets wrong: {"Nike": "نایکی"}. Only
    #: the narration is rewritten — captions still show what the shop wrote.
    #: §7: «اسم برندها و کلمه‌های خاص را درست تلفظ می‌کنیم، نه حرف به حرف».
    pronunciations = models.JSONField(
        default=dict, blank=True,
        help_text="تلفظ درست اسم‌ها برای صداگذاری — مثلاً Nike به «نایکی»",
    )

    def __str__(self):
        """متنِ نمایشِ رکورد (در ادمین و لاگ): `f'Profile of {self.store.name}'`."""
        return f"Profile of {self.store.name}"


@receiver(post_save, sender=Store)
def create_store_profile(sender, instance, created, **kwargs):
    """سیگنالِ post_save برای `Store`: هنگامِ ساختِ فروشگاهِ تازه ردیفِ `StoreProfile` را هم می‌سازد
    (`get_or_create`).
    """
    if created:
        StoreProfile.objects.get_or_create(store=instance)


class Membership(TimeStampedModel):
    """مدلِ «عضویت»: جای یک نفر در فروشگاه با یک نقش (مالکِ اصلی ردیفِ جدا ندارد؛ Store.owner است).

    A person's seat in a store, with a role.

    `Store.owner` is not a row here. Ownership is the tenant's anchor — who
    pays and who can delete — and folding it into the membership table would
    make it possible to remove the last owner and orphan a paying store. The
    access layer treats the owner as OWNER without needing a row.
    """

    class Role(models.TextChoices):
        """گزینه‌های ثابت (enum) `Role`: OWNER='OWNER'، ADMIN='ADMIN'، MARKETING='MARKETING'،
        CONTENT_MANAGER='CONTENT'، SUPPORT='SUPPORT'، VIEWER='VIEWER'.
        """

        OWNER = "OWNER", "مالک"
        ADMIN = "ADMIN", "مدیر"
        MARKETING = "MARKETING", "بازاریابی"
        CONTENT_MANAGER = "CONTENT", "مدیر محتوا"
        SUPPORT = "SUPPORT", "پشتیبانی"
        VIEWER = "VIEWER", "بازدیدکننده"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="store_memberships")
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.VIEWER)
    is_active = models.BooleanField(default=True)

    invited_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    #: Removing access should be reversible and answerable ("who removed me?"),
    #: so a seat is deactivated rather than deleted.
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: نامِ فارسی «عضو فروشگاه»؛ ترتیب ['store', 'role', 'id']؛ 1 ایندکس؛ 1 قید."""

        constraints = [
            models.UniqueConstraint(fields=["store", "user"], name="one_seat_per_user_per_store"),
        ]
        indexes = [models.Index(fields=["user", "is_active"])]
        ordering = ["store", "role", "id"]
        verbose_name = "عضو فروشگاه"
        verbose_name_plural = "اعضای فروشگاه"

    def __str__(self):
        """متنِ نمایشِ رکورد (در ادمین و لاگ): `f'{self.user} @ {self.store} ({self.get_role_display()})'`."""
        return f"{self.user} @ {self.store} ({self.get_role_display()})"

    def clean(self):
        """اعتبارسنجی: مالکِ فروشگاه نمی‌تواند خودش «عضو» هم ثبت شود (`ValidationError`)."""
        from django.core.exceptions import ValidationError

        if self.store_id and self.user_id and self.store.owner_id == self.user_id:
            raise ValidationError(
                "مالک فروشگاه به‌صورت خودکار دسترسی کامل دارد و نیازی به عضویت ندارد."
            )


# The sales-agent settings live in their own module for size, but Django only
# discovers models imported from here.
from .agent_settings import SalesAgentSettings  # noqa: E402,F401
from .content_automation import ContentAutomation  # noqa: E402,F401
