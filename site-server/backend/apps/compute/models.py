"""سرورهای پردازش (compute nodes) و کارهایی که به آن‌ها سپرده می‌شود.

سرورِ سایت IP ثابت دارد ولی GPU ندارد؛ سرورهای پردازش GPU دارند ولی IP ثابت ندارند و از
بیرون قابلِ دسترس نیستند. پس ارتباط همیشه از سمتِ سرورِ پردازش **به بیرون** است: هر
«گره» (node) با توکنِ خودش به سایت وصل می‌شود، کار می‌گیرد، انجام می‌دهد و خروجی را
پس می‌فرستد. هیچ پورتی روی سرورِ پردازش باز نمی‌شود.

دو گره (یا بیشتر) هم‌زمان کار می‌گیرند بی‌تداخل: گرفتنِ کار یک UPDATE ِ شرطی است
(«فقط اگر هنوز کسی نگرفته») و هر کار دقیقاً به یک گره می‌رسد. کارِ تکراری هم دو بار
پردازش نمی‌شود: هر درخواست یک اثرِ انگشت (hash) دارد و اگر همان درخواست به‌تازگی با
موفقیت انجام شده، همان خروجی برمی‌گردد.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: ComputeNode، ComputeJob، ComputeNodeLog، ComputeSettings، capability_for، new_token
# وابسته به: common.models، compute.bench_models، compute.models_platform، compute.models_report
# توسط: brandchar.ai_render، compute.admin، compute.api، compute.apps، compute.autopilot، compute.bench_models،
# compute.commands و 62 مورد دیگر
# آزمون‌ها: ai.tests_models، ai.tests_priority، ai.tests_routing، ai_engine.tests_routing و 83 مورد دیگر
import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import TimeStampedModel

#: پیشوندِ نوعِ کار ⇐ قابلیتی که گره باید داشته باشد
CAPABILITY_FOR_KIND = {
    "comfy": "comfyui",      # گرافِ ComfyUI (FLUX، Wan، LatentSync) یا پروفایلِ پلِ ComfyUI
    "photo": "photo",        # ویرایشگرِ عکس (PersianAiKit.Photo)
    "video": "video",        # ویرایشگرِ ویدیو (PersianAiKit.Video)
    "voice": "voice",        # صدا (PersianAiKit.Voice)
    "ollama": "ollama",      # مدل‌های متنی/بیناییِ Ollama روی GPU
    "up3d": "blender",       # موتورِ سه‌بعدی (Blender) — صفِ خودش را دارد، این‌جا فقط برای گزارش
    "motionlib": "any",      # کتابخانهٔ حرکت و مدل: گره خودش نوع را اعلام می‌کند (caps[kinds])
    "echo": "any",           # آزمونِ اتصال
    "edit": "ffmpeg",        # ویرایشگرِ ویدیو: رندرِ نهایی (edit.render)، ردیابی (edit.track)، حذفِ پس‌زمینه (edit.matte)
    "product3d": "product3d",   # مدل سه‌بعدی از عکس محصول: ساخت، دریافتِ فایل، حذفِ دارایی (processing/product3d_jobs.py؛ Blender + TripoSR)
    "multiangle": "multiangle",   # چندزاویه: زاویه‌های مجازی از یک دوربین، حرکتِ دوربینِ ۲٫۵بعدی، آزمونِ خودکار (processing/multiangle_jobs.py)
    "lipsync": "any",        # لب‌خوانی (lipsync.video؛ processing/lipsync_jobs.py): گره خودش نوع را اعلام می‌کند
    "vguard": "any",         # نگهبانِ فریم‌به‌فریمِ ویدیو (vguard.scan؛ processing/vguard_jobs.py): گره خودش نوع را اعلام می‌کند
    "crawl": "crawl",        # مشتری‌یاب: خواندنِ سایت‌ها و رندرِ صفحه‌های جاوااسکریپتی (processing/crawl_jobs.py) - گره با caps["crawl"] اعلام می‌کند
    "ig": "instagram",       # خواننده‌ی اینستاگرام (آباگرام) روی گره: ig.scrape، ig.health — گره با caps["instagram"] اعلام می‌کند
    "brandchar": "comfyui",     # شخصیتِ برند: brandchar.render = FLUX روی ComfyUIِ گره (processing/brandchar_jobs.py)
    "motion": "motion_render",   # استودیوی موشن: Remotion + مرورگرِ بی‌سر روی کارتِ گرافیک (processing/motion_jobs.py)
}


#: a few kinds have their OWN capability although their prefix belongs to another family
EXACT_CAPABILITY_FOR_KIND = {
    "photo.matting": "photo_matting",   # u2netp / isnet / birefnet-lite run in plain Python on the node, not in the .NET photo kit
    "up3d.render": "any",               # the node advertises the kind itself (agent 2.12); Blender is installed by the node's own bootstrap
}


def capability_for(kind: str) -> str:
    """قابلیتِ لازم برای نوعِ کار (مثلاً photo، video): اول جدولِ دقیقِ نوع‌ها، وگرنه از روی پیشوندِ نوع.
    ورودی: kind: str؛ خروجی: str.
    """
    kind = kind or ""
    if kind in EXACT_CAPABILITY_FOR_KIND:
        return EXACT_CAPABILITY_FOR_KIND[kind]
    return CAPABILITY_FOR_KIND.get(kind.split(".", 1)[0], "any")


def new_token() -> str:
    """توکنِ تصادفیِ امنِ جدید (۳۶ بایت، URL-safe) برای گره.
    خروجی: str.
    برمی‌گرداند: secrets.token_urlsafe (36)
    """
    return secrets.token_urlsafe(36)


class ComputeNode(TimeStampedModel):
    """مدلِ دیتابیس «گرهٔ پردازش» — جدولِ compute_computenode. فیلدها: name، token، enabled،
    capabilities، stats، last_seen، jobs_done، notes، desired، auto_switch. متدها: online، has،
    could_run، can_start، can_run.
    """
    name = models.CharField("نام", max_length=60, unique=True)
    token = models.CharField(max_length=80, unique=True, default=new_token)
    enabled = models.BooleanField("فعال", default=True)
    #: آخرین گزارشِ خودِ گره: {"comfyui": true, "photo": true, "gpu": "RTX 3060", ...}
    capabilities = models.JSONField(default=dict, blank=True)
    stats = models.JSONField(default=dict, blank=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    jobs_done = models.PositiveIntegerField(default=0)
    notes = models.CharField(max_length=300, blank=True)
    #: خواستهٔ پنل: کدام سرویس‌ها روی این گره روشن باشند — {"ollama": true, "comfyui": true, "voice": false, ...}
    #: کلیدِ غایب = «دست نزن» (پیش‌فرضِ خودِ گره). گره در هر heartbeat این را می‌گیرد و اجرا می‌کند.
    desired = models.JSONField("سرویس‌های خواسته‌شده", default=dict, blank=True)
    #: اگر کاری بیاید که سرویسش روشن نیست (مثلاً Ollama بالاست و ویدیو خواسته شده)، گره خودش حافظهٔ موتورِ
    #: دیگر را آزاد می‌کند و سرویسِ لازم را روشن می‌کند؛ خاموش = کار منتظرِ تنظیمِ دستی می‌ماند.
    auto_switch = models.BooleanField("سوئیچِ خودکارِ سرویس‌ها", default=True)

    class Meta:
        """تنظیماتِ Django برای «ComputeNode»: verbose_name، verbose_name_plural، ordering."""
        verbose_name = "سرور پردازش"
        verbose_name_plural = "سرورهای پردازش"
        ordering = ["name"]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return self.name

    @property
    def online(self) -> bool:
        """ویژگیِ محاسبه‌شده (property): آیا گره آنلاین است؟ (آخرین ضربان تازه‌تر از مهلتِ آنلاین‌بودن).
        خروجی: bool.
        برمی‌گرداند: bool (self.last_seen and (timezone.now () - self.last_seen).total_seconds
        () < 90)
        """
        return bool(self.last_seen and (timezone.now() - self.last_seen).total_seconds() < 90)

    def has(self, capability: str) -> bool:
        """این گره این توانایی را دارد: یا سرویسش الان بالاست، یا (با سوئیچِ خودکار) عاملِ گره می‌تواند
        خودش آن را روشن کند (caps["startable"][capability] از services.json ِ گره)."""
        if capability == "any":
            return True
        caps = self.capabilities or {}
        if caps.get(capability):
            return True
        return bool(self.auto_switch and (caps.get("startable") or {}).get(capability))

    def could_run(self, kind: str) -> bool:
        """گره (حتی خاموش) طبقِ آخرین گزارشش می‌تواند این نوعِ کار را بگیرد — برای صفِ ماندگار: کار تا روشن شدنِ این گره منتظر می‌ماند."""
        return self.enabled and self.has(capability_for(kind))

    def can_start(self, capability: str) -> bool:
        """آیا گره می‌تواند قابلیتِ capability را (در صورتِ خاموش‌بودنِ دستگاه) خودش روشن کند؟ (از startable).
        ورودی: capability: str؛ خروجی: bool.
        برمی‌گرداند: bool (((self.capabilities or {}).get ('startable') or {}).get (capability))
        """
        return bool(((self.capabilities or {}).get("startable") or {}).get(capability))

    def can_run(self, kind: str) -> bool:
        """آیا گره فعال است و قابلیتِ لازمِ نوعِ کار را دارد؟
        ورودی: kind: str؛ خروجی: bool.
        برمی‌گرداند: self.enabled and self.has (capability_for (kind))
        """
        return self.enabled and self.has(capability_for(kind))


class ComputeJob(TimeStampedModel):
    """مدلِ دیتابیس «کارِ پردازش» — جدولِ compute_computejob. فیلدها: uid، kind، payload، inputs،
    priority، state، node→ComputeNode، node_wanted، request_hash، dedupe_of→self، origin،
    store→Store، attempts، max_attempts و 20 فیلدِ دیگر. متدها: final، dir_rel، outputs،
    required_capability.
    """
    class State(models.TextChoices):
        """فهرستِ گزینه‌ها (enum) «وضعیت»: QUEUED، CLAIMED، RUNNING، COMPLETED، FAILED، CANCELLED."""
        QUEUED = "QUEUED", "در صف"
        CLAIMED = "CLAIMED", "گرفته شد"
        RUNNING = "RUNNING", "در حال پردازش"
        COMPLETED = "COMPLETED", "تمام شد"
        FAILED = "FAILED", "ناموفق"
        CANCELLED = "CANCELLED", "لغو شد"

    FINAL = ("COMPLETED", "FAILED", "CANCELLED")

    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(max_length=40, db_index=True)
    payload = models.JSONField(default=dict, blank=True)
    #: {نامِ منطقی: مسیرِ نسبی زیرِ پوشهٔ کار}
    inputs = models.JSONField(default=dict, blank=True)
    priority = models.PositiveSmallIntegerField(default=100)
    state = models.CharField(max_length=12, choices=State.choices, default=State.QUEUED, db_index=True)
    node = models.ForeignKey(ComputeNode, null=True, blank=True, on_delete=models.SET_NULL, related_name="jobs")
    #: گره‌ای که این کار فقط به آن داده شود (خالی = هر گرهٔ توانا)
    node_wanted = models.CharField(max_length=60, blank=True)
    request_hash = models.CharField(max_length=64, blank=True, db_index=True)
    dedupe_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    origin = models.CharField(max_length=40, blank=True)
    store = models.ForeignKey("stores.Store", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=2)
    timeout_s = models.PositiveIntegerField(default=1800)
    lease_s = models.PositiveIntegerField(default=600)
    progress = models.FloatField(default=0.0)
    message = models.CharField(max_length=300, blank=True)
    error = models.TextField(blank=True)
    #: {"outputs": [{"name", "path", "size", "media"}], "meta": {...}}
    result = models.JSONField(default=dict, blank=True)
    cancel_requested = models.BooleanField(default=False)
    claimed_at = models.DateTimeField(null=True, blank=True)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    #: آخرین باری که کار وارد صف شد (ثبت، یا برگشت پس از قطعِ گره/خطا) — برای «چند وقت منتظر مانده»
    queued_at = models.DateTimeField("آخرین ورود به صف", null=True, blank=True)
    #: ثانیه‌ای که پیش از آخرین گرفته‌شدن در صف ماند (برای گزارش)
    waited_s = models.FloatField("ثانیهٔ انتظار در صف", null=True, blank=True)
    #: ثانیه‌ای که روی گره اجرا شد (از گرفته‌شدن تا پایان)
    run_s = models.FloatField("ثانیهٔ اجرا", null=True, blank=True)
    #: چند بار گره وسطِ کار قطع شد و کار بی‌خبر ماند؛ از تلاش‌ها کم نمی‌شود (فقط خطای واقعی تلاش را می‌خورد)
    lost_count = models.PositiveSmallIntegerField("دفعاتِ قطعِ گره وسطِ کار", default=0)
    #: سقفِ انتظار در صف به ثانیه؛ ۰ = بی‌پایان (پیش‌فرض). اگر بیشتر بماند ناموفق می‌شود.
    max_wait_s = models.PositiveIntegerField("سقفِ انتظار (ثانیه؛ ۰ = بی‌پایان)", default=0)
    #: زمان‌بندی: پیش از این لحظه هیچ گره‌ای کار را نمی‌گیرد
    not_before = models.DateTimeField("شروعِ زمان‌بندی‌شده", null=True, blank=True)
    #: بازهٔ مجازِ شروع به وقتِ تهران، مثلاً «02:00-07:00»؛ خالی = همیشه
    window = models.CharField("بازهٔ مجازِ شروع", max_length=11, blank=True)
    #: دسته برای فهرست/گزارش: «download» برای دانلودها
    category = models.CharField("دسته", max_length=20, blank=True, db_index=True)
    #: کارِ فروشگاه (apps.jobs Job) که این کار را ساخت — خودکار از تسکِ Celery ِ در حالِ اجرا (apps.jobs.retry.current_job_id)؛
    #: «پردازشِ دوباره» در صفِ پردازش با آن به کارِ اصلی می‌رسد. خالی = از صفحه/پنل، نه از یک تسک.
    job_ref = models.PositiveBigIntegerField("کارِ فروشگاه", null=True, blank=True, db_index=True)
    #: نامِ گرهٔ آخری که کار را داشت و بی‌خبر ماند (کار به صف برگشت). اگر همان گره برگردد و هنوز کسی کار را نگرفته باشد،
    #: نتیجه‌اش پذیرفته می‌شود: کارِ تمام‌شده به‌خاطرِ چند دقیقه قطعِ اینترنت دوباره انجام نمی‌شود (apps.compute.api._job_of)
    last_node_name = models.CharField("آخرین گره", max_length=60, blank=True)
    #: «برنامهٔ زمانیِ پردازش»: از این لحظه به بعد کار از قاعده‌های زمانی معاف است (کاربر صریحاً «الان»/ساعت داده، یا «الان اجرا کن» را زده)
    released_at = models.DateTimeField("آزاد از برنامهٔ زمانی", null=True, blank=True)

    class Meta:
        """تنظیماتِ Django برای «ComputeJob»: verbose_name، verbose_name_plural، ordering، indexes."""
        verbose_name = "کار پردازشی"
        verbose_name_plural = "کارهای پردازشی"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["state", "priority", "created_at"])]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return f"{self.kind} {str(self.uid)[:8]} [{self.state}]"

    @property
    def final(self) -> bool:
        """ویژگیِ محاسبه‌شده (property): آیا کار به وضعِ نهایی رسیده؟ (state در FINAL)
        خروجی: bool.
        برمی‌گرداند: self.state in self.FINAL
        """
        return self.state in self.FINAL

    @property
    def dir_rel(self) -> str:
        """ویژگیِ محاسبه‌شده (property): پوشهٔ نسبیِ فایل‌های کار در MEDIA_ROOT (compute/jobs/<uid>).
        خروجی: str.
        برمی‌گرداند: f'compute/jobs/{self.uid}'
        """
        return f"compute/jobs/{self.uid}"

    def outputs(self) -> list:
        """فهرستِ خروجی‌های ثبت‌شدهٔ کار (result.outputs).
        خروجی: list.
        برمی‌گرداند: list ((self.result or {}).get ('outputs') or [])
        """
        return list((self.result or {}).get("outputs") or [])

    @property
    def required_capability(self) -> str:
        """ویژگیِ محاسبه‌شده (property): قابلیتی که گره باید داشته باشد تا این کار را بگیرد.
        خروجی: str.
        برمی‌گرداند: capability_for (self.kind)
        """
        return capability_for(self.kind)


class ComputeNodeLog(models.Model):
    """لاگِ سرورِ پردازش که خودش به سایت می‌فرستد (خطاها و هشدارها) — تا بدونِ رفتن پای آن سیستم ببینیم چه شده."""
    node = models.ForeignKey(ComputeNode, on_delete=models.CASCADE, related_name="logs", verbose_name="سرور")
    level = models.CharField("سطح", max_length=10, default="INFO")
    message = models.TextField("پیام")
    logged_at = models.DateTimeField("زمان روی سرورِ پردازش", null=True, blank=True)
    created_at = models.DateTimeField("زمان دریافت", auto_now_add=True)

    class Meta:
        """تنظیماتِ Django برای «ComputeNodeLog»: verbose_name، verbose_name_plural، ordering."""
        verbose_name = "لاگِ سرورِ پردازش"
        verbose_name_plural = "لاگ‌های سرورهای پردازش"
        ordering = ["-created_at"]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return f"{self.node.name} {self.level}: {self.message[:60]}"


class ComputeSettings(models.Model):
    """تنظیمِ مسیرِ پردازش (یک ردیف): تصویر/ویدیو روی کدام سرور ساخته شود. از پنلِ «سرورهای پردازش» عوض می‌شود."""
    image_video_node = models.CharField(
        "سرورِ تصویر و ویدیو", max_length=60, blank=True,
        help_text="خالی = هر سرورِ پردازشی که ComfyUI دارد؛ نامِ سرور = فقط همان سرور")
    enroll_key = models.CharField(
        "کلیدِ ثبتِ سرورهای پردازش", max_length=80, default=new_token,
        help_text="روی هر کامپیوترِ گرافیکی فقط START.bat اجرا می‌شود و این کلید را می‌گیرد؛ خودش ثبت می‌شود و توکنِ خودش را می‌گیرد")
    #: صفِ ماندگار: کارِ منتظرِ گره بعد از چند ساعت ناموفق شود؟ ۰ = هرگز (پیش‌فرض: تا وصل شدنِ گره منتظر می‌ماند)
    max_wait_hours = models.PositiveIntegerField(
        "سقفِ انتظارِ کارها (ساعت؛ ۰ = بی‌پایان)", default=0,
        help_text="۰ یعنی کارِ منتظر هرگز به‌خاطرِ خاموش بودنِ سرورِ پردازش ناموفق نمی‌شود؛ فقط با خطای واقعی یا لغوِ شما")
    #: دانلودها: «manual» فقط دستی (پیش‌فرض: هیچ دانلودی خودکار شروع نمی‌شود)، «now» همین الان، «window» فقط در بازهٔ شبانه.
    #: خودِ «برنامهٔ زمانیِ پردازش» (ProcessingRule) امشب/فردا شب/تاریخ/بیکار را هم دارد؛ این ستون هم‌گام با پیش‌فرضِ دانلود می‌ماند
    download_mode = models.CharField("زمانِ دانلودها", max_length=10, default="manual")
    download_window = models.CharField("بازهٔ شبانهٔ دانلود (وقتِ تهران)", max_length=11, default="02:00-07:00")
    #: نگه‌داریِ آمار و سابقه (روز) برای گزارشِ سرورهای پردازش
    retention_days = models.PositiveIntegerField("نگه‌داریِ آمار (روز)", default=30)
    #: ۱۴۰۵/۰۸/۲۱ — خودکارها: وقتی بستهٔ کدِ سایت از عاملِ گره تازه‌تر است و گره بی‌کار است، سایت خودش «به‌روزرسانی» را می‌فرستد
    auto_update = models.BooleanField("به‌روزرسانیِ خودکارِ گره‌ها", default=True)
    #: آزمونِ کامل پس از هر نسخهٔ تازهٔ عامل و هر شب
    auto_selftest = models.BooleanField("آزمونِ خودکار پس از نسخهٔ تازه", default=True)
    nightly_selftest = models.BooleanField("آزمونِ شبانه", default=True)
    nightly_time = models.CharField("ساعتِ آزمونِ شبانه (تهران)", max_length=5, default="03:30")
    #: پس از قبولیِ یک آزمون، کارهای قبلاً ناموفقِ همان قابلیت (که به‌خاطرِ سرور بوده‌اند) دوباره در صف می‌روند
    requeue_after_pass = models.BooleanField("بازگرداندنِ کارهای ناموفق پس از قبولی", default=True)
    #: نوبت‌دهی: پس از چند کارِ کوتاهِ پشتِ هم، نوبتِ کارِ بلند می‌رسد
    short_burst = models.PositiveSmallIntegerField("حداکثر کارِ کوتاهِ پشتِ هم", default=12)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """تنظیماتِ Django برای «ComputeSettings»: verbose_name، verbose_name_plural."""
        verbose_name = "تنظیماتِ مسیرِ پردازش"
        verbose_name_plural = "تنظیماتِ مسیرِ پردازش"

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return "مسیرِ پردازش"

    @classmethod
    def get(cls):
        """تنظیماتِ سراسریِ صف (ردیفِ تکِ pk=1)؛ اگر نبود می‌سازد. (classmethod)
        خروجی: مقدارِ obj.
        """
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

# «برنامهٔ زمانیِ پردازش»: قاعده‌های زمانیِ کارهای سنگین (apps.compute.rules).
from .models_rules import ProcessingRule  # noqa: E402,F401
# «پلتفرمِ گره»: آزمونِ خودکار، حالتِ خودکارِ گره، بازگرداندنِ کارهای ناموفق (apps.compute.models_platform).
from .models_platform import NodeAuto, RequeueRecord, SelfTestResult, SelfTestRun  # noqa: E402,F401
# «تست» of the voice models per node (apps.compute.voice_models).
from .bench_models import AudioBenchmark  # noqa: E402,F401
# «گزارشِ سرورها»: نوبت‌های اتصال و نمونه‌های منابع (apps.compute.report).
from .models_report import ComputeNodeSample, ComputeNodeSession  # noqa: E402,F401
