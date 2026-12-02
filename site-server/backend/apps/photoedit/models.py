"""ادیتورِ عکس (پنل › فروشگاه › محتوا): کتابخانهٔ عکس‌ها و نسخه‌های ویرایش.

اصلِ هر عکس هرگز عوض نمی‌شود: «عکس» (PhotoAsset) یک کپیِ ثابت نگه می‌دارد و هر بار ویرایش یک «نسخه» (PhotoEdit) است
با فهرستِ کارها، وضعیت و نتیجه. کارهای سبک (برش، اندازه، متن، لوگو، رنگِ ساده) روی سرورِ سایت انجام می‌شود؛
کارهای کیتِ PersianAiKit.Photo (بهبودِ حرفه‌ای، حذفِ پس‌زمینه، بزرگ‌نمایی، ویرایشِ هوشمند) با کارِ photo.edit به
سرورِ پردازش می‌رود و نسخه تا برگشتنش «منتظرِ سرورِ پردازش» می‌ماند.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: PhotoAsset، PhotoEdit، PhotoProject، PhotoDesign، PhotoStoreSetting، PhotoDesignBatch، PhotoPreset
# وابسته به: common.models
# توسط: brandchar.ai_render، brandchar.services، compute.queue، compute.retention، content.editor_project،
# design_studio.bridges، design_studio.images و 23 مورد دیگر
# آزمون‌ها: brandchar.tests_api، compute.tests_retention، design_studio.tests_docs، mascot.tests_api و 22 مورد دیگر
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class PhotoAsset(TimeStampedModel):
    """مدلِ دیتابیس «داراییِ عکس» — جدولِ photoedit_photoasset. فیلدها: store→Store،
    created_by→AUTH_USER_MODEL، product→Product، title، source_kind، source_ref، original،
    thumb، width، height، size_bytes، has_alpha، facts، findings و 2 فیلدِ دیگر. متدها: dir_rel.
    """
    class Kind(models.TextChoices):
        """فهرستِ گزینه‌ها (enum) «نوع»: UPLOAD، PRODUCT، GENERATED، EDIT."""
        UPLOAD = "upload", "آپلود"
        PRODUCT = "product", "عکسِ محصول"
        GENERATED = "generated", "تصویرِ ساخته‌شده"
        EDIT = "edit", "نسخهٔ ویرایش‌شده"

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="photo_assets")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    product = models.ForeignKey("products.Product", null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="+")
    title = models.CharField("عنوان", max_length=200, blank=True)
    source_kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.UPLOAD)
    #: product_image:<id> | generated:<id> | edit:<id> | ""
    source_ref = models.CharField(max_length=60, blank=True, db_index=True)
    #: کپیِ ثابتِ اصل، نسبی به MEDIA_ROOT
    original = models.CharField(max_length=400)
    thumb = models.CharField(max_length=400, blank=True)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    size_bytes = models.PositiveIntegerField(default=0)
    has_alpha = models.BooleanField(default=False)
    #: اندازه‌گیریِ سبکِ سرورِ سایت (روشنایی، کنتراست، رنگ‌زدگی، تیزی، نویز، زمینه)
    facts = models.JSONField(default=dict, blank=True)
    findings = models.JSONField(default=list, blank=True)
    #: تحلیلِ کیت روی سرورِ پردازش (photo.analyze): {"state", "text", "notes", "stats", "auto"}
    kit_analysis = models.JSONField(default=dict, blank=True)
    analysis_job = models.CharField(max_length=40, blank=True)

    class Meta:
        """تنظیماتِ Django برای «PhotoAsset»: ordering، verbose_name، verbose_name_plural."""
        ordering = ["-created_at"]
        verbose_name = "عکسِ ادیتور"
        verbose_name_plural = "عکس‌های ادیتورِ عکس"

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return self.title or f"photo #{self.pk}"

    @property
    def dir_rel(self) -> str:
        """ویژگیِ محاسبه‌شده (property): پوشهٔ نسبیِ فایل‌های دارایی (photoedit/s<فروشگاه>/a<pk>).
        خروجی: str.
        برمی‌گرداند: f'photoedit/s{self.store_id}/a{self.pk}'
        """
        return f"photoedit/s{self.store_id}/a{self.pk}"


class PhotoEdit(TimeStampedModel):
    """مدلِ دیتابیس «ویرایشِ عکس» — جدولِ photoedit_photoedit. فیلدها: asset→PhotoAsset، number،
    batch، created_by→AUTH_USER_MODEL، recipe، operations، state، progress، message، error،
    compute_job، files، stats، saved. متدها: dir_rel، active.
    """
    class State(models.TextChoices):
        """فهرستِ گزینه‌ها (enum) «وضعیت»: QUEUED، NODE، SERVER، READY، FAILED، CANCELLED."""
        QUEUED = "QUEUED", "در صف"
        NODE = "NODE", "روی سرورِ پردازش"
        SERVER = "SERVER", "ساخت روی سرورِ سایت"
        READY = "READY", "آماده"
        FAILED = "FAILED", "ناموفق"
        CANCELLED = "CANCELLED", "لغو شد"

    ACTIVE = ("QUEUED", "NODE", "SERVER")

    asset = models.ForeignKey(PhotoAsset, on_delete=models.CASCADE, related_name="edits")
    number = models.PositiveIntegerField(default=1)
    #: نسخه‌هایی که با یک «اعمال» روی چند عکس ساخته شدند
    batch = models.CharField(max_length=32, blank=True, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    #: کلیدِ دستورِ خودکار (catalog.RECIPES) — خالی = دستی
    recipe = models.CharField(max_length=40, blank=True)
    #: [{"tool": "...", "params": {...}}] به همان ترتیبِ اجرا (اول کارهای سرورِ پردازش، بعد سرورِ سایت)
    operations = models.JSONField(default=list, blank=True)
    state = models.CharField(max_length=12, choices=State.choices, default=State.QUEUED, db_index=True)
    progress = models.FloatField(default=0.0)
    message = models.CharField(max_length=300, blank=True)
    error = models.TextField(blank=True)
    #: uid ِ کارِ apps.compute (photo.edit)
    compute_job = models.CharField(max_length=40, blank=True)
    #: {نام: مسیرِ نسبی به MEDIA_ROOT} — result، preview، thumb، node
    files = models.JSONField(default=dict, blank=True)
    #: {"after": اندازه‌گیری‌های نتیجه، "kit": {recipe, notes, used_ai…}, "server": [{tool, note}], "node": نام، …}
    stats = models.JSONField(default=dict, blank=True)
    #: {"product_images": [...], "generated_images": [...], "assets": [...]}
    saved = models.JSONField(default=dict, blank=True)

    class Meta:
        """تنظیماتِ Django برای «PhotoEdit»: ordering، verbose_name، verbose_name_plural،
        constraints.
        """
        ordering = ["-created_at"]
        verbose_name = "نسخهٔ ویرایشِ عکس"
        verbose_name_plural = "نسخه‌های ویرایشِ عکس"
        constraints = [models.UniqueConstraint(fields=["asset", "number"], name="photoedit_number")]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return f"{self.asset} v{self.number} [{self.state}]"

    @property
    def dir_rel(self) -> str:
        """ویژگیِ محاسبه‌شده (property): پوشهٔ نسبیِ فایل‌های ویرایش (کنارِ دارایی، v<شماره>).
        خروجی: str.
        برمی‌گرداند: f'{self.asset.dir_rel}/v{self.number}'
        """
        return f"{self.asset.dir_rel}/v{self.number}"

    @property
    def active(self) -> bool:
        """ویژگیِ محاسبه‌شده (property): آیا ویرایش هنوز فعال است؟ (state در ACTIVE)
        خروجی: bool.
        برمی‌گرداند: self.state in self.ACTIVE
        """
        return self.state in self.ACTIVE


class PhotoProject(TimeStampedModel):
    """پروژهٔ غیرمخربِ ادیتورِ حرفه‌ای: یک عکسِ پایه + لایه‌ها، ماسک‌ها و تنظیم‌ها به‌صورتِ JSON.

    ``data`` همان وضعیتِ ادیتور است (develop، هندسه، لایه‌ها، خروجی…)؛ فقط ``layers`` سمتِ سرور وارسی می‌شود و بقیه مات
    می‌ماند. ماسک‌های رنگ‌آمیزی‌شده فایلِ PNG ِ خاکستری در ``dir_rel`` هستند (mask-<id>.png). ``rev`` با هر ذخیره بالا می‌رود
    (برای تشخیصِ ذخیرهٔ هم‌زمان از دو تب).
    """
    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="photo_projects")
    asset = models.ForeignKey(PhotoAsset, on_delete=models.CASCADE, related_name="projects")
    title = models.CharField("عنوان", max_length=200, blank=True)
    data = models.JSONField(default=dict, blank=True)
    rev = models.PositiveIntegerField(default=1)
    #: JSON ِ اصلیِ پروژه پیش از کوچِ «قاب‌اول» (fv=1 ⇐ fv=2)؛ خالی = کوچ نشده. ماسک‌های رنگ‌آمیزیِ اصلی هم کنارِ
    #: فایل‌ها با نامِ ``v1-mask-<id>.png`` می‌مانند.
    legacy = models.JSONField(default=dict, blank=True)

    class Meta:
        """تنظیماتِ Django برای «PhotoProject»: ordering، verbose_name، verbose_name_plural."""
        ordering = ["-updated_at"]
        verbose_name = "پروژهٔ ادیتورِ عکس"
        verbose_name_plural = "پروژه‌های ادیتورِ عکس"

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return self.title or f"project #{self.pk}"

    @property
    def dir_rel(self) -> str:
        """ویژگیِ محاسبه‌شده (property): پوشهٔ نسبیِ فایل‌های پروژه (کنارِ دارایی، p<pk>).
        خروجی: str.
        برمی‌گرداند: f'{self.asset.dir_rel}/p{self.pk}'
        """
        return f"{self.asset.dir_rel}/p{self.pk}"


class PhotoDesign(TimeStampedModel):
    """یک بار «طراحیِ خودکار» (نیمه‌خودکارِ دستوری): عکس + دستور ⇒ چند پیشنهادِ طراحی (هرکدام برنامه + حالتِ قابل‌ویرایش + پیش‌نمایش).

    هر پیشنهاد (variant) = {id, title, recipe, plan (مرحله‌ها)، state (همان JSON ِ پروژهٔ ادیتورِ دستی)، preview (مسیرِ نسبی)،
    qa (امتیاز و اصلاح‌های خودکار)، rounds (نقدِ هوش مصنوعی و اصلاح‌ها)، needs، notes}. «اعمال» یک PhotoProject می‌سازد (قابل‌ویرایش در حالتِ
    دستی) و یک PhotoEdit. بدونِ هوشِ مصنوعی هم کار می‌کند؛ ``ai`` می‌گوید کدام بخش به آن نیاز داشت."""

    class State(models.TextChoices):
        """فهرستِ گزینه‌ها (enum) «وضعیت»: QUEUED، RUNNING، READY، FAILED."""
        QUEUED = "QUEUED", "در صف"
        RUNNING = "RUNNING", "در حالِ طراحی"
        READY = "READY", "آماده"
        FAILED = "FAILED", "ناموفق"

    ACTIVE = ("QUEUED", "RUNNING")

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="photo_designs")
    asset = models.ForeignKey(PhotoAsset, on_delete=models.CASCADE, related_name="designs")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    prompt = models.TextField(blank=True)
    recipe = models.CharField(max_length=30, blank=True)
    fmt = models.CharField(max_length=12, default="square")
    mood = models.CharField(max_length=12, default="auto")
    quality = models.CharField(max_length=8, default="normal")
    copy = models.JSONField(default=dict, blank=True)
    options = models.JSONField(default=dict, blank=True)
    state = models.CharField(max_length=10, choices=State.choices, default=State.QUEUED, db_index=True)
    progress = models.FloatField(default=0.0)
    message = models.CharField(max_length=300, blank=True)
    error = models.TextField(blank=True)
    analysis = models.JSONField(default=dict, blank=True)
    ai = models.JSONField(default=dict, blank=True)
    variants = models.JSONField(default=list, blank=True)
    log = models.JSONField(default=list, blank=True)
    chosen = models.IntegerField(null=True, blank=True)
    project = models.ForeignKey(PhotoProject, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    edit = models.ForeignKey(PhotoEdit, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    batch = models.ForeignKey("PhotoDesignBatch", null=True, blank=True, on_delete=models.CASCADE, related_name="designs")

    class Meta:
        """تنظیماتِ Django برای «PhotoDesign»: ordering، verbose_name، verbose_name_plural."""
        ordering = ["-created_at"]
        verbose_name = "طراحیِ خودکار"
        verbose_name_plural = "طراحی‌های خودکارِ عکس"

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return f"design #{self.pk} [{self.state}]"

    @property
    def dir_rel(self) -> str:
        """ویژگیِ محاسبه‌شده (property): پوشهٔ نسبیِ فایل‌های طراحیِ خودکار (کنارِ دارایی، designs/d<pk>).
        خروجی: str.
        برمی‌گرداند: f'{self.asset.dir_rel}/designs/d{self.pk}'
        """
        return f"{self.asset.dir_rel}/designs/d{self.pk}"

    @property
    def active(self) -> bool:
        """ویژگیِ محاسبه‌شده (property): آیا طراحی هنوز فعال است؟ (state در ACTIVE)
        خروجی: bool.
        برمی‌گرداند: self.state in self.ACTIVE
        """
        return self.state in self.ACTIVE


class PhotoStoreSetting(TimeStampedModel):
    """تنظیماتِ ادیتورِ عکسِ هر فروشگاه (نوبت ۴): پیش‌فرضِ «کمکِ هوش مصنوعی» و «سبکِ برند» (رنگ، فونت، لوگو، لحن)."""

    store = models.OneToOneField("stores.Store", on_delete=models.CASCADE, related_name="photo_setting")
    #: تصمیمِ مالک (۱۴۰۵/۰۸/۱۶): پیش‌فرض خاموش، ولی در تنظیمات و هر بار اجرا قابلِ روشن‌شدن است
    ai_assist = models.BooleanField(default=False)
    brand = models.JSONField(default=dict, blank=True)
    #: «ویرایش با دستور» وقتی سرورِ پردازش خاموش است: ask = هر بار بپرس · site = با هوشِ سادهٔ سایت · queue = در صف بماند
    smart_offline = models.CharField(max_length=8, default="ask")
    #: مدلِ پیش‌فرضِ حذفِ پس‌زمینه: rvm (روی سایت) | u2netp | isnet | birefnet-lite (روی سرورِ پردازش)
    matting_model = models.CharField(max_length=16, default="rvm")

    class Meta:
        """تنظیماتِ Django برای «PhotoStoreSetting»: verbose_name، verbose_name_plural."""
        verbose_name = "تنظیماتِ ادیتورِ عکس"
        verbose_name_plural = "تنظیماتِ ادیتورِ عکس"


class PhotoDesignBatch(TimeStampedModel):
    """«طراحیِ گروهی»: یک الگو/دستور + سبکِ برند روی چند عکس؛ هر عکس یک PhotoDesign (۱ پیشنهاد). کارِ Celery با پیشرفت."""

    class State(models.TextChoices):
        """فهرستِ گزینه‌ها (enum) «وضعیت»: QUEUED، RUNNING، READY، FAILED، CANCELLED."""
        QUEUED = "QUEUED", "در صف"
        RUNNING = "RUNNING", "در حالِ طراحی"
        READY = "READY", "آماده"
        FAILED = "FAILED", "ناموفق"
        CANCELLED = "CANCELLED", "لغو شد"

    ACTIVE = ("QUEUED", "RUNNING")

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="photo_batches")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    title = models.CharField(max_length=120, blank=True)
    recipe = models.CharField(max_length=30, blank=True)
    prompt = models.TextField(blank=True)
    fmt = models.CharField(max_length=12, default="square")
    mood = models.CharField(max_length=12, default="auto")
    copy = models.JSONField(default=dict, blank=True)
    options = models.JSONField(default=dict, blank=True)
    assets = models.JSONField(default=list, blank=True)
    state = models.CharField(max_length=10, choices=State.choices, default=State.QUEUED, db_index=True)
    progress = models.FloatField(default=0.0)
    done = models.IntegerField(default=0)
    message = models.CharField(max_length=300, blank=True)
    error = models.TextField(blank=True)

    class Meta:
        """تنظیماتِ Django برای «PhotoDesignBatch»: ordering، verbose_name، verbose_name_plural."""
        ordering = ["-created_at"]
        verbose_name = "طراحیِ گروهی"
        verbose_name_plural = "طراحی‌های گروهی"

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return f"batch #{self.pk} [{self.state}]"

    @property
    def active(self) -> bool:
        """ویژگیِ محاسبه‌شده (property): آیا دستهٔ طراحی هنوز فعال است؟ (state در ACTIVE)
        خروجی: bool.
        برمی‌گرداند: self.state in self.ACTIVE
        """
        return self.state in self.ACTIVE


class PhotoPreset(TimeStampedModel):
    """پیش‌تنظیمِ شخصیِ فروشگاه: لغزنده‌ها، منحنی، فیلتر، لایه‌های روکش (لوگو، متن، واترمارک) و خروجی."""
    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="photo_presets")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    name = models.CharField("نام", max_length=80)
    kind = models.CharField(max_length=20, default="develop")
    data = models.JSONField(default=dict, blank=True)

    class Meta:
        """تنظیماتِ Django برای «PhotoPreset»: ordering، verbose_name، verbose_name_plural."""
        ordering = ["name", "pk"]
        verbose_name = "پیش‌تنظیمِ عکس"
        verbose_name_plural = "پیش‌تنظیم‌های عکس"

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return self.name
