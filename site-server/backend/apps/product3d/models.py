"""«مدل سه‌بعدی از عکس محصول»: هر بار ساختن یک «مدل» (Product3D) است — از یک تا چند عکسِ محصول یک مدلِ سه‌بعدیِ تمیز و بافت‌دار می‌سازد.

کارِ سنگین (حذفِ پس‌زمینه، تبدیلِ تصویر به سه‌بعدی، Blender) روی سرورِ پردازش (GPU) انجام می‌شود و همه‌چیزِ آن همان‌جا می‌ماند
(`<data>/assets/product3d/<کلید>/`)؛ دیسکِ سایت کم است. این‌جا فقط وضعیت، «بستهٔ وب» (GLB/USDZ سبک، پوستر، زاویه‌ها، ویدیوی کوتاه) و
گزارشِ کیفیت نگه داشته می‌شود. فایل‌های بزرگ (.blend .fbx .obj مدلِ پرجزئیات، GIF) با «درخواستِ دریافت» (Product3DPull) از سرورِ پردازش به‌طورِ موقت
(چند روز) به سایت می‌آیند.

فایل‌های وب در `<MEDIA_ROOT>/generated/product3d/<نشانه>/` می‌مانند (nginx آن‌ها را مستقیم می‌دهد).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: Product3D، Product3DPull
# وابسته به: common.models
# توسط: product3d.admin، product3d.services، product3d.views، product3d.public
# آزمون‌ها: product3d.tests
import secrets

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


def new_token() -> str:
    """نشانهٔ تصادفیِ غیرقابل‌حدس برای نشانیِ عمومیِ مدل و کلیدِ دارایی روی سرورِ پردازش. خروجی: رشتهٔ ۱۶ نویسه‌ای (urlsafe)."""
    return secrets.token_urlsafe(12)[:16]


class Product3D(TimeStampedModel):
    """مدلِ دیتابیس «مدلِ سه‌بعدیِ محصول» — جدولِ product3d_product3d. فیلدها: store→Store، product→Product، created_by→AUTH_USER_MODEL،
    parent (تلاشِ پیشین)، title، engine، quality، state، params، photos، job_uid، progress، message، error، result، files، token، is_public،
    node_name و attempt. ویژگی‌ها: active، dir_rel، asset_key.
    """

    class State(models.TextChoices):
        """وضعیتِ ساخت: QUEUED در صف، RUNNING در حال ساخت، INGEST آوردنِ بسته به سایت، READY آماده، FAILED ناموفق، CANCELLED لغو."""
        QUEUED = "QUEUED", "در صف"
        RUNNING = "RUNNING", "در حال ساخت"
        INGEST = "INGEST", "آوردنِ نتیجه به سایت"
        READY = "READY", "آماده"
        FAILED = "FAILED", "ناموفق"
        CANCELLED = "CANCELLED", "لغو شد"

    ACTIVE = ("QUEUED", "RUNNING", "INGEST")

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="product3d_models")
    product = models.ForeignKey("products.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="product3d_models")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    #: ساختِ پیشین که این یکی «تلاشِ دوباره» (موتورِ دیگر یا عکسِ بیشتر) از آن است
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children")
    title = models.CharField("عنوان", max_length=200, blank=True)
    engine = models.CharField(max_length=12, default="triposr")
    quality = models.CharField(max_length=10, default="standard")
    state = models.CharField(max_length=10, choices=State.choices, default=State.QUEUED)
    #: انتخاب‌های پاک‌سازی‌شده: dims_cm، material، formats، lods، accept_territory ...
    params = models.JSONField(default=dict, blank=True)
    #: عکس‌های ورودی: [{"rel": نسبی به MEDIA_ROOT، "name"، "source": "upload"|"product_image:12"|"photo:3"، "w"، "h"}]
    photos = models.JSONField(default=list, blank=True)
    job_uid = models.CharField(max_length=40, blank=True, db_index=True)
    progress = models.FloatField(default=0.0)
    message = models.CharField(max_length=300, blank=True)
    error = models.TextField(blank=True)
    #: گزارشِ سرورِ پردازش: qc (امتیاز، حکم، مشکل‌ها، پیشنهادها)، زمان‌ها، آمارِ ساخت، جهت‌یابی
    result = models.JSONField(default=dict, blank=True)
    #: {نام: {"bytes"، "sha256"، "role"، "where": "site"|"node"، "rel": مسیرِ نسبی روی سایت (فقط where=site)}}
    files = models.JSONField(default=dict, blank=True)
    #: نشانیِ عمومی (/api/v1/p3d/<token>/…) و کلیدِ پوشهٔ دارایی روی سرورِ پردازش
    token = models.CharField(max_length=24, unique=True, default=new_token)
    is_public = models.BooleanField("نمایشِ عمومی", default=False)
    #: سرورِ پردازشی که دارایی‌های کامل روی آن است (برای «درخواستِ دریافت»)
    node_name = models.CharField(max_length=60, blank=True)
    attempt = models.PositiveSmallIntegerField(default=1)

    class Meta:
        """تنظیماتِ Django برای «Product3D»: ordering، verbose_name، verbose_name_plural."""
        ordering = ["-created_at"]
        verbose_name = "مدلِ سه‌بعدیِ محصول"
        verbose_name_plural = "مدل‌های سه‌بعدیِ محصول"

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return self.title or f"product3d #{self.pk}"

    @property
    def active(self) -> bool:
        """آیا ساخت هنوز فعال است؟ (state در ACTIVE). خروجی: bool."""
        return self.state in self.ACTIVE

    @property
    def dir_rel(self) -> str:
        """پوشهٔ نسبیِ فایل‌های وب در MEDIA_ROOT (generated/product3d/<نشانه>)؛ نشانهٔ تصادفی نشانیِ فایل‌ها را غیرقابل‌حدس می‌کند. خروجی: str."""
        return f"generated/product3d/{self.token}"

    @property
    def asset_key(self) -> str:
        """کلیدِ پوشهٔ دارایی‌ها روی سرورِ پردازش: s<فروشگاه>-r<شناسه>-<نشانه>. خروجی: str (فقط حروف/عدد/خط‌تیره)."""
        return f"s{self.store_id}-r{self.pk}-{self.token.replace('_', 'x').replace('-', 'y')[:8]}"


class Product3DPull(TimeStampedModel):
    """مدلِ دیتابیس «درخواستِ دریافتِ فایل از سرورِ پردازش» — جدولِ product3d_product3dpull. فیلدها: model→Product3D، names، job_uid، state، progress،
    message، error، files، expires_at. فایل‌های بزرگِ مدل روی سرورِ پردازش می‌مانند؛ این درخواست آن‌ها را چند روز به سایت می‌آورد تا دانلود شوند.
    """

    class State(models.TextChoices):
        """وضعیتِ درخواست: QUEUED در صف، RUNNING در حال انتقال، READY آماده‌ی دانلود، FAILED ناموفق، EXPIRED منقضی."""
        QUEUED = "QUEUED", "در صف"
        RUNNING = "RUNNING", "در حال انتقال"
        READY = "READY", "آمادهٔ دانلود"
        FAILED = "FAILED", "ناموفق"
        EXPIRED = "EXPIRED", "منقضی"

    ACTIVE = ("QUEUED", "RUNNING")

    model = models.ForeignKey(Product3D, on_delete=models.CASCADE, related_name="pulls")
    names = models.JSONField(default=list, blank=True)
    job_uid = models.CharField(max_length=40, blank=True, db_index=True)
    state = models.CharField(max_length=10, choices=State.choices, default=State.QUEUED)
    progress = models.FloatField(default=0.0)
    message = models.CharField(max_length=300, blank=True)
    error = models.TextField(blank=True)
    #: {نام: {"rel"، "bytes"}} — مسیرِ نسبی به MEDIA_ROOT
    files = models.JSONField(default=dict, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """تنظیماتِ Django برای «Product3DPull»: ordering."""
        ordering = ["-created_at"]
        verbose_name = "درخواستِ دریافتِ فایلِ مدلِ سه‌بعدی"
        verbose_name_plural = "درخواست‌های دریافتِ فایلِ مدلِ سه‌بعدی"

    def __str__(self):
        """نمایشِ متنیِ شیء."""
        return f"pull #{self.pk} of {self.model_id}"

    @property
    def active(self) -> bool:
        """آیا درخواست هنوز فعال است؟ خروجی: bool."""
        return self.state in self.ACTIVE
