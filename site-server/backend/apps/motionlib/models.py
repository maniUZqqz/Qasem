"""مدل‌های دیتابیسِ «کتابخانهٔ حرکت و مدل».

  * ``MotionClip``      — یک کلیپِ حرکت (فراداده + مسیرِ فایلِ فشردهٔ NM-Clip روی سایت)؛ سراسری (کتابخانه) یا ویژهٔ فروشگاه.
  * ``CharacterModel``  — یک مدلِ انسان‌نما (آماده، بارگذاری‌شده، ساخته‌شده با سازنده، یا شخصیتِ برند).
  * ``MotionTimeline``  — سندِ «حرکت‌ساز» (نوارِ زمانی) که به یک کلیپِ تازه پخته می‌شود.
  * ``AssetJob``        — ردگیریِ کارِ سنگین روی سرورِ پردازش (ورود، خروجی، پیش‌نمایش، بارگذاریِ .blend…).
دیدپذیری: global (کتابخانه، همه) · store (اعضای فروشگاه) · private (فقط سازنده).
"""
from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel

VIS_GLOBAL, VIS_STORE, VIS_PRIVATE = "global", "store", "private"
VISIBILITY = [(VIS_GLOBAL, "همه (کتابخانه)"), (VIS_STORE, "تیمِ فروشگاه"), (VIS_PRIVATE, "فقط من")]

CATEGORIES = [("idle", "ایستاده"), ("walk", "راه رفتن"), ("run", "دویدن"), ("jump", "پریدن"), ("gesture", "اشاره و تعارف"), ("talk", "سخن‌گفتن"),
              ("present", "معرفی محصول"), ("emotion", "احساسات"), ("dance", "رقص"), ("sit", "نشستن"), ("sports", "ورزش"), ("daily", "کارهای روزمره"),
              ("style", "سبک‌های راه رفتن"), ("action", "اکشن"), ("other", "سایر")]


class MotionClip(TimeStampedModel):
    """یک کلیپِ حرکت روی اسکلتِ NM-H22 — جدولِ motionlib_motionclip.

    فایلِ فشردهٔ کلیپ (NM-Clip، حدودِ ۱۵–۳۰ کیلوبایت) روی سایت می‌ماند تا پخش در مرورگر بی‌نیاز به سرورِ پردازش باشد؛
    فایلِ اصلی (BVH/FBX/GLB/blend) فقط روی سرورِ پردازش (node_ref).
    """
    slug = models.SlugField("شناسه", max_length=80, unique=True)
    store = models.ForeignKey("stores.Store", null=True, blank=True, on_delete=models.CASCADE, related_name="motionlib_clips")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    visibility = models.CharField("دیدپذیری", max_length=8, choices=VISIBILITY, default=VIS_GLOBAL, db_index=True)
    name_fa = models.CharField("نام (فارسی)", max_length=160)
    name_en = models.CharField("نام (انگلیسی)", max_length=160, blank=True)
    category = models.CharField("دسته", max_length=12, choices=CATEGORIES, default="other", db_index=True)
    tags = models.JSONField("برچسب‌ها", default=list, blank=True)
    kind = models.CharField("نوع", max_length=12, default="mocap")          # mocap | keyframed | user | built | generated
    source = models.CharField("منبع", max_length=40, blank=True, db_index=True)
    source_ref = models.CharField("ارجاعِ منبع", max_length=120, blank=True)
    licence = models.CharField("مجوز", max_length=24, default="user-upload")
    attribution = models.TextField("ذکرِ منبع", blank=True)
    duration = models.FloatField("مدت (ثانیه)", default=0.0)
    fps = models.FloatField("فریم بر ثانیه", default=30.0)
    frames = models.PositiveIntegerField("فریم‌ها", default=0)
    loopable = models.BooleanField("حلقه‌شدنی", default=False, db_index=True)
    root_motion = models.JSONField("حرکتِ ریشه", default=dict, blank=True)
    foot_contact = models.JSONField("تماسِ پا", default=dict, blank=True)
    stats = models.JSONField("آمار", default=dict, blank=True)
    file = models.CharField("فایلِ کلیپ (نسبی)", max_length=200, blank=True)
    thumb = models.CharField("بندانگشتی (نسبی)", max_length=200, blank=True)
    preview = models.CharField("پیش‌نمایشِ ویدیویی (نسبی)", max_length=200, blank=True)
    node_ref = models.CharField("فایلِ اصلی روی سرورِ پردازش", max_length=240, blank=True)
    size_bytes = models.PositiveIntegerField("اندازهٔ فایل", default=0)
    status = models.CharField("وضعیت", max_length=12, default="ready", db_index=True)      # ready | processing | failed
    error = models.TextField("خطا", blank=True)

    class Meta:
        """مرتب‌سازیِ پیش‌فرض: دسته و نام."""
        verbose_name = "کلیپِ حرکت"
        verbose_name_plural = "کلیپ‌های حرکت"
        ordering = ["category", "name_fa"]
        indexes = [models.Index(fields=["store", "visibility"])]

    def __str__(self):
        """متنِ نمایش: نامِ فارسی."""
        return self.name_fa


class CharacterModel(TimeStampedModel):
    """یک مدلِ انسان‌نما — جدولِ motionlib_charactermodel.

    kind: library (آماده) · brand (شخصیتِ برند) · uploaded (بارگذاری) · built (ساخته‌شده با سازنده).
    rig_status: humanoid_ok | needs_rig | no_rig | not_humanoid (شکل انسان‌نما نیست؛ اسکلت‌گذاری نشد) | processing | failed.
    glb: پیش‌نمایشِ سبکِ GLB روی سایت (بدونِ بافتِ سنگین)؛ node_ref: مدلِ کاملِ نرمال‌شده روی سرورِ پردازش.
    is_brand: «شخصیتِ برندِ فروشگاه» (حداکثر یکی در هر فروشگاه؛ نمایشگر، حرکت‌ساز و خروجی آن را پیش‌فرض می‌گیرند).
    """
    slug = models.SlugField("شناسه", max_length=80, unique=True)
    store = models.ForeignKey("stores.Store", null=True, blank=True, on_delete=models.CASCADE, related_name="motionlib_models")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    visibility = models.CharField("دیدپذیری", max_length=8, choices=VISIBILITY, default=VIS_GLOBAL, db_index=True)
    name_fa = models.CharField("نام (فارسی)", max_length=160)
    name_en = models.CharField("نام (انگلیسی)", max_length=160, blank=True)
    kind = models.CharField("نوع", max_length=10, default="library", db_index=True)
    is_brand = models.BooleanField("شخصیتِ برندِ فروشگاه", default=False, db_index=True)
    format = models.CharField("قالب", max_length=8, default="glb")
    licence = models.CharField("مجوز", max_length=24, default="user-upload")
    attribution = models.TextField("ذکرِ منبع", blank=True)
    source = models.CharField("منبع", max_length=40, blank=True)
    source_url = models.CharField("نشانیِ منبع", max_length=300, blank=True)
    triangles = models.PositiveIntegerField("مثلث‌ها", default=0)
    bones = models.PositiveIntegerField("استخوان‌ها", default=0)
    materials = models.PositiveIntegerField("مواد", default=0)
    textures = models.PositiveIntegerField("بافت‌ها", default=0)
    morph_targets = models.PositiveIntegerField("مورف‌ها", default=0)
    height_m = models.FloatField("قد (متر)", default=0.0)
    bone_map = models.JSONField("نگاشتِ استخوان‌ها (NM-H22 ⇒ نامِ استخوانِ مدل)", default=dict, blank=True)
    rig_status = models.CharField("وضعیتِ اسکلت", max_length=14, default="processing", db_index=True)
    report = models.JSONField("گزارشِ وارسی", default=dict, blank=True)
    build_params = models.JSONField("پارامترهای سازنده", default=dict, blank=True)
    base = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="derived")
    glb = models.CharField("GLBِ پیش‌نمایش (نسبی)", max_length=200, blank=True)
    thumb = models.CharField("بندانگشتی (نسبی)", max_length=200, blank=True)
    node_ref = models.CharField("مدلِ کامل روی سرورِ پردازش", max_length=240, blank=True)
    size_bytes = models.PositiveIntegerField("اندازهٔ GLBِ پیش‌نمایش", default=0)
    status = models.CharField("وضعیت", max_length=12, default="processing", db_index=True)   # ready | processing | failed
    error = models.TextField("خطا", blank=True)

    class Meta:
        """مرتب‌سازی: نوع و نام."""
        verbose_name = "مدلِ شخصیت"
        verbose_name_plural = "مدل‌های شخصیت"
        ordering = ["kind", "name_fa"]
        indexes = [models.Index(fields=["store", "visibility"])]

    def __str__(self):
        """متنِ نمایش: نامِ فارسی."""
        return self.name_fa


class MotionTimeline(TimeStampedModel):
    """سندِ «حرکت‌ساز»: نوارِ زمانیِ کلیپ‌ها، ژست‌های کلیدی و تنظیمات — جدولِ motionlib_motiontimeline.

    doc = {"fps": 30, "items": [{"clip": slug, "start": ث, "trim": [ث، ث]، "speed": 1.0, "mirror": false, "blend": ث}، …],
           "poses": [{"t": ث، "params": {…}}], "layers": {"breathing": true، "micro": 0.6}، "loop": false}.
    baked_clip: کلیپِ پخته‌شده از آخرین «ساخت».
    """
    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="motionlib_timelines")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    name = models.CharField("نام", max_length=120)
    doc = models.JSONField("سند", default=dict)
    visibility = models.CharField("دیدپذیری", max_length=8, choices=VISIBILITY, default=VIS_PRIVATE)
    baked_clip = models.ForeignKey(MotionClip, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        """جدیدترین اول."""
        verbose_name = "خطِ زمانِ حرکت"
        verbose_name_plural = "خط‌های زمانِ حرکت"
        ordering = ["-updated_at"]

    def __str__(self):
        """متنِ نمایش: نام."""
        return self.name


class AssetJob(TimeStampedModel):
    """ردگیریِ یک کارِ سنگین روی سرورِ پردازش (کارِ compute با uid) — جدولِ motionlib_assetjob.

    kind: ingest_model · ingest_motion · import_blend · export · preview.
    status: queued | running | done | failed. result شاملِ خروجی‌ها (نامِ فایل‌ها، آدرس) پس از پایان.
    """
    uid = models.CharField("شناسهٔ کارِ compute", max_length=40, blank=True, db_index=True)
    kind = models.CharField("نوع", max_length=20, db_index=True)
    store = models.ForeignKey("stores.Store", null=True, blank=True, on_delete=models.CASCADE, related_name="motionlib_jobs")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    model = models.ForeignKey(CharacterModel, null=True, blank=True, on_delete=models.CASCADE, related_name="jobs")
    clip = models.ForeignKey(MotionClip, null=True, blank=True, on_delete=models.CASCADE, related_name="jobs")
    payload = models.JSONField("ورودی", default=dict, blank=True)
    result = models.JSONField("نتیجه", default=dict, blank=True)
    status = models.CharField("وضعیت", max_length=10, default="queued", db_index=True)
    message = models.CharField("پیام", max_length=300, blank=True)
    error = models.TextField("خطا", blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """جدیدترین اول."""
        verbose_name = "کارِ ساختِ حرکت و مدل"
        verbose_name_plural = "کارهای ساختِ حرکت و مدل"
        ordering = ["-id"]
