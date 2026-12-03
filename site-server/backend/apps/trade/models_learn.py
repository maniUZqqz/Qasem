"""مدل‌های آموزشِ بخشِ تجارت: دوره ⇐ فصل ⇐ درس، واژه‌نامه، آزمونِ هر فصل، راهنمای بافتاریِ هر مرحله/فیلد، و پیشرفتِ هر کاربر.

محتوا سراسری است (برای همهٔ فروشگاه‌ها) و با `manage.py trade_seed` یا مهاجرتِ دادهٔ `0002_seed` پر می‌شود؛ از ادمین قابل‌ویرایش است.
پیشرفتِ درس و نتیجهٔ آزمون به «کاربر» وصل است (نه فروشگاه) تا هر فرد مسیرِ آموزشِ خودش را داشته باشد.
"""
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class Course(models.Model):
    """دورهٔ آموزشی (در حال حاضر یکی: «آموزشِ تجارت، واردات و صادرات»)."""

    key = models.SlugField("کلید", max_length=60, unique=True)
    title_fa = models.CharField("عنوان", max_length=200)
    summary_fa = models.TextField("معرفی")
    level_fa = models.CharField("سطح", max_length=80, blank=True)
    version = models.PositiveSmallIntegerField("نسخهٔ محتوا", default=1)
    reviewed_on = models.DateField("آخرین بازبینیِ محتوا", null=True, blank=True)

    class Meta:
        """نامِ فارسی."""

        verbose_name = "دورهٔ آموزشی"
        verbose_name_plural = "دوره‌های آموزشی"

    def __str__(self):
        """عنوان."""
        return self.title_fa


class Module(models.Model):
    """فصلِ یک دوره (مثلاً «اینکوترمز ۲۰۲۰») با هدف‌های یادگیری."""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    key = models.SlugField("کلید", max_length=60, unique=True)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    title_fa = models.CharField("عنوان", max_length=200)
    summary_fa = models.TextField("خلاصه")
    goals = models.JSONField("هدف‌های یادگیری", default=list, blank=True)

    class Meta:
        """ترتیبِ فصل‌ها."""

        verbose_name = "فصلِ آموزشی"
        verbose_name_plural = "فصل‌های آموزشی"
        ordering = ["order"]

    def __str__(self):
        """عنوان."""
        return self.title_fa


class Lesson(models.Model):
    """درس: متنِ ساده‌ی فارسی برای تازه‌کار، مثالِ کاربردی، نکته‌های کلیدی و «حقیقت‌های متغیر» با منبع و تاریخ.

    `body` یک متنِ ساده با سرتیترِ «## »، فهرستِ «- » و عددِ «۱. » است که رابط (بخشِ ۲) نمایش می‌دهد.
    `changing_facts`: فهرستی از {text, source_url, source_title, checked_on} برای هر چیزی که مدام عوض می‌شود.
    """

    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="lessons")
    key = models.SlugField("کلید", max_length=60, unique=True)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    title_fa = models.CharField("عنوان", max_length=200)
    minutes = models.PositiveSmallIntegerField("زمانِ مطالعه (دقیقه)", default=5)
    body = models.TextField("متن")
    example = models.TextField("مثال", blank=True)
    key_points = models.JSONField("نکته‌های کلیدی", default=list, blank=True)
    changing_facts = models.JSONField("حقیقت‌های متغیر (با منبع و تاریخ)", default=list, blank=True)
    glossary_keys = models.JSONField("واژه‌های مرتبط", default=list, blank=True)
    tool_hint = models.CharField("ابزارِ مرتبط در برنامه", max_length=80, blank=True)

    class Meta:
        """ترتیب: فصل سپس ردیف."""

        verbose_name = "درس"
        verbose_name_plural = "درس‌ها"
        ordering = ["module__order", "order"]

    def __str__(self):
        """عنوان."""
        return self.title_fa


class GlossaryTerm(models.Model):
    """واژهٔ تخصصی (فارسی/انگلیسی) با تعریفِ ساده و مثال؛ برای جست‌وجو و راهنمای بافتاری."""

    key = models.SlugField("کلید", max_length=60, unique=True)
    term_fa = models.CharField("واژهٔ فارسی", max_length=120)
    term_en = models.CharField("English term", max_length=120, blank=True)
    abbreviation = models.CharField("مخفف", max_length=30, blank=True)
    category = models.CharField("دسته", max_length=40, blank=True)
    definition_fa = models.TextField("تعریف")
    example_fa = models.TextField("مثال", blank=True)
    see_also = models.JSONField("ببینید", default=list, blank=True)

    class Meta:
        """الفبایی."""

        verbose_name = "واژه"
        verbose_name_plural = "واژه‌نامه"
        ordering = ["term_fa"]

    def __str__(self):
        """واژهٔ فارسی و انگلیسی."""
        return f"{self.term_fa} / {self.term_en}" if self.term_en else self.term_fa


class Quiz(models.Model):
    """آزمونِ پایانِ هر فصل (۴ تا ۶ پرسشِ چهارگزینه‌ای)؛ نمرهٔ قبولی بر حسبِ درصد."""

    module = models.OneToOneField(Module, on_delete=models.CASCADE, related_name="quiz")
    title_fa = models.CharField("عنوان", max_length=200)
    pass_pct = models.PositiveSmallIntegerField("نمرهٔ قبولی (٪)", default=60)

    class Meta:
        """نامِ فارسی."""

        verbose_name = "آزمون"
        verbose_name_plural = "آزمون‌ها"

    def __str__(self):
        """عنوان."""
        return self.title_fa


class QuizQuestion(models.Model):
    """پرسشِ چهارگزینه‌ای با گزینهٔ درست و توضیحِ پاسخ (به‌جای نمره‌دادنِ خشک، یاد می‌دهد)."""

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    text_fa = models.TextField("پرسش")
    options = models.JSONField("گزینه‌ها", default=list)
    correct_index = models.PositiveSmallIntegerField("شمارهٔ گزینهٔ درست (از صفر)", default=0)
    explanation_fa = models.TextField("توضیحِ پاسخ")

    class Meta:
        """ترتیبِ پرسش‌ها."""

        verbose_name = "پرسش"
        verbose_name_plural = "پرسش‌ها"
        ordering = ["order", "id"]


class HelpTopic(models.Model):
    """راهنمای بافتاری: کلیدی که هر مرحله/فیلدِ برنامه می‌فرستد و پاسخِ «این چیست و چرا مهم است» را می‌گیرد."""

    key = models.SlugField("کلید", max_length=80, unique=True)
    title_fa = models.CharField("عنوان", max_length=200)
    what_fa = models.TextField("این چیست؟")
    why_fa = models.TextField("چرا مهم است؟")
    tip_fa = models.TextField("نکتهٔ عملی", blank=True)
    lesson_key = models.CharField("درسِ مرتبط", max_length=60, blank=True)
    glossary_key = models.CharField("واژهٔ مرتبط", max_length=60, blank=True)
    volatile = models.BooleanField("بخشی از آن مدام تغییر می‌کند", default=False)

    class Meta:
        """الفبایی بر پایهٔ کلید."""

        verbose_name = "راهنمای بافتاری"
        verbose_name_plural = "راهنماهای بافتاری"
        ordering = ["key"]

    def __str__(self):
        """کلید و عنوان."""
        return f"{self.key} — {self.title_fa}"


class LessonProgress(models.Model):
    """«این درس را خواندم» برای هر کاربر."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="progress")
    completed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        """هر کاربر هر درس را یک‌بار."""

        constraints = [models.UniqueConstraint(fields=["user", "lesson"], name="trade_lessonprogress_uniq")]


class QuizAttempt(models.Model):
    """یک بارِ دادنِ آزمون: پاسخ‌ها، تعدادِ درست و قبول/مردود."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    answers = models.JSONField(default=list)
    correct = models.PositiveSmallIntegerField(default=0)
    total = models.PositiveSmallIntegerField(default=0)
    passed = models.BooleanField(default=False)
    taken_at = models.DateTimeField(default=timezone.now)

    class Meta:
        """تازه‌ترین بالا."""

        ordering = ["-taken_at", "-id"]
