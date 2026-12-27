"""مدل‌های دیتابیسِ اپِ «up3d»: هر کلاسِ Model یک جدول است (AiSettings، Project، SceneVersion،
Worker، Job، Upload). تغییرِ فیلد ⇒ python manage.py makemigrations و migrate.

نقشهٔ فایل (خودکار):
اجزای اصلی: AiSettings، Project، SceneVersion، Worker، Job، Upload
وابسته به: services.ai، services.ai.routing
توسط: mktplan.producers، mktplan.refs، regen.services، up3d.admin، up3d.api،
up3d.management.commands.up3d_setup، up3d.panel و 1 مورد دیگر
آزمون‌ها: mktplan.tests_fixes، up3d.tests، up3d.tests_camera_floor، up3d.tests_worker_resilience
"""

import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

STATES = [
    ('PENDING', 'در صف'), ('PLANNING', 'برنامه‌ریزی (AI)'), ('PLANNED', 'برنامه آماده'),
    ('SCENE_BUILDING', 'ساختِ صحنه'), ('RENDERING', 'رندر'), ('QUALITY_CHECK', 'کنترلِ کیفیت'),
    ('ASSEMBLING', 'مونتاژ'), ('COMPLETED', 'تمام شد'), ('FAILED', 'ناموفق'), ('CANCELLED', 'لغو شد'),
]
FINAL = ('COMPLETED', 'FAILED', 'CANCELLED')
KINDS = [('plan', 'برنامه‌ریزی'), ('render', 'ویدئو'), ('export', 'خروجیِ سه‌بعدی'), ('contact', 'نمونهٔ فریم'),
         ('thumbnail', 'تصویرِ دارایی')]


class AiSettings(models.Model):
    """تنظیمِ هوشِ مصنوعی و صدا — از جنگو ادمین. هر سرویسِ سازگار با OpenAI (Metis، OpenAI، …)."""
    enabled = models.BooleanField('کارگردانِ AI روشن باشد', default=True)
    base_url = models.CharField('Base URL', max_length=300, blank=True, help_text='مثلاً https://api.metisai.ir/openai/v1 ؛ خالی = OpenAI')
    api_key = models.CharField('کلید (توکن)', max_length=500, blank=True)
    model = models.CharField('مدلِ متن', max_length=100, default='gpt-4o-mini')
    temperature = models.FloatField('خلاقیت (temperature)', default=0.7)
    tts_enabled = models.BooleanField('صدای واقعی (TTS)', default=True)
    tts_model = models.CharField('مدلِ صدا', max_length=100, default='tts-1')
    tts_base_url = models.CharField('Base URL ِ صدا (اختیاری)', max_length=300, blank=True, help_text='خالی = همان بالا')
    tts_api_key = models.CharField('کلیدِ صدا (اختیاری)', max_length=500, blank=True, help_text='خالی = همان بالا')
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        """تنظیماتِ Django برای «AiSettings»: verbose_name."""
        verbose_name = verbose_name_plural = 'تنظیماتِ هوشِ مصنوعی و صدا'

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return 'تنظیماتِ AI (%s)' % (self.model or '-')

    @classmethod
    def get(cls):
        """تنظیماتِ هوش‌مصنوعیِ up3d (ردیفِ تک)؛ اگر نبود می‌سازد (و کلیدِ API را از محیط پر
        می‌کند). (classmethod)
        خروجی: مقدارِ obj.
        اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: objects.get_or_create.
        """
        obj, _ = cls.objects.get_or_create(pk=1)
        if not obj.api_key:
            # کلیدِ سراسریِ محصول (AI_API_* در .env) — تا کارگردانِ سه‌بعدی بی‌تنظیمِ جداگانه کار کند
            conf = getattr(settings, 'UPMARKET_AI', {}) or {}
            if conf.get('AI_API_KEY'):
                obj.api_key = conf['AI_API_KEY']
                obj.base_url = obj.base_url or conf.get('AI_API_BASE_URL', '')
                obj.model = obj.model or conf.get('AI_API_MODEL_TEXT', 'gpt-4o-mini')
        return obj

    def llm(self):
        """تنظیماتِ اتصال به مدلِ زبانی (نشانی، کلید، مدل، ...) به‌شکلِ dict.
        خروجی: dict با کلیدهای base_url/api_key/model/temperature.
        برمی‌گرداند: {'base_url': self.base_url, 'api_key': self.api_key, 'model': self.model,
        'temperature': self.temperature}
        """
        return {'base_url': self.base_url, 'api_key': self.api_key, 'model': self.model, 'temperature': self.temperature}

    def can_plan(self):
        """کارگردانِ AI کار می‌کند؟ با کلیدِ متیس، یا با مسیریابیِ دوگانه (لوکال روی سرورِ پردازش) حتی بی‌کلید."""
        if not self.enabled:
            return False
        if self.api_key:
            return True
        try:
            from services.ai import routing
            return routing.enabled()
        except Exception:  # noqa: BLE001
            return False

    def routed_llm(self):
        """llm() + یک `chat` که اولویتِ لوکال/متیس را رعایت می‌کند (apps.ai.AiPriority). بی‌مسیریابی همان llm() ساده.

        کارگردان (up3d-engine/up3d/director.py) اگر `chat` را ببیند از آن استفاده می‌کند؛ `router` برای نوشتنِ «جواب از …» در گزارشِ کار.
        """
        plain = self.llm()
        try:
            from services.ai import routing
            if not routing.enabled():
                return plain
            from up3d import director
            router = routing.ChatRouted(
                lambda messages, temperature: director._chat(dict(plain, temperature=temperature), messages),
                metis_model=self.model, metis_ready=bool(self.api_key), task='up3d-director', kind=routing.TEXT)
            return dict(plain, chat=router.chat, router=router)
        except Exception:  # noqa: BLE001 — مسیریابی هرگز نباید کارگردان را از کار بیندازد
            return plain

    def tts(self):
        """تنظیماتِ اتصال به تبدیلِ متن به گفتار؛ خاموش ⇒ None.
        خروجی: dict با کلیدهای api_key | dict با کلیدهای base_url/api_key/model.
        """
        if not self.tts_enabled:
            return {'api_key': '', 'silent': True}
        return {'base_url': self.tts_base_url or self.base_url, 'api_key': self.tts_api_key or self.api_key,
                'model': self.tts_model}


class Project(models.Model):
    """مدلِ دیتابیس «پروژه» — جدولِ up3d_project. فیلدها: uid، title، brief، owner→AUTH_USER_MODEL،
    current→SceneVersion، poster، created، updated. متدها: latest_video.
    """
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    title = models.CharField('عنوان', max_length=200)
    brief = models.JSONField('خلاصهٔ کار', default=dict, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    current = models.ForeignKey('SceneVersion', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    poster = models.CharField(max_length=400, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        """تنظیماتِ Django برای «Project»: ordering."""
        ordering = ['-updated']
        verbose_name, verbose_name_plural = 'پروژه', 'پروژه‌ها'

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return self.title

    def latest_video(self):
        """آخرین ویدیوی رندرشدهٔ پروژه (کارِ render ِ تمام‌شده)؛ نبود ⇒ None.
        خروجی: نتیجهٔ first.
        برمی‌گرداند: self.jobs.filter (kind='render', state='COMPLETED').order_by
        ('-finished').first ()
        """
        return self.jobs.filter(kind='render', state='COMPLETED').order_by('-finished').first()


class SceneVersion(models.Model):
    """مدلِ دیتابیس «نسخهٔ صحنه» — جدولِ up3d_sceneversion. فیلدها: project→Project، number،
    document، source، note، valid، report، created.
    """
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='versions')
    number = models.PositiveIntegerField()
    document = models.JSONField()
    source = models.CharField(max_length=40, default='editor')
    note = models.CharField(max_length=300, blank=True)
    valid = models.BooleanField(default=False)
    report = models.JSONField(default=dict, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        """تنظیماتِ Django برای «SceneVersion»: ordering، unique_together."""
        ordering = ['-number']
        unique_together = [('project', 'number')]
        verbose_name, verbose_name_plural = 'نسخهٔ صحنه', 'نسخه‌های صحنه'

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return '%s · v%d' % (self.project.title, self.number)


def _token():
    """توکنِ تصادفیِ امنِ جدید (۳۲ بایت، URL-safe) برای کارگر.
    خروجی: نتیجهٔ token_urlsafe.
    برمی‌گرداند: secrets.token_urlsafe (32)
    """
    return secrets.token_urlsafe(32)


class Worker(models.Model):
    """مدلِ دیتابیس «ورکر» — جدولِ up3d_worker. فیلدها: name، token، enabled، profiles،
    capabilities، stats، last_seen، jobs_done، created. متدها: online، has_gpu، accepts.
    """
    name = models.CharField('نام', max_length=100, unique=True)
    token = models.CharField(max_length=80, unique=True, default=_token)
    enabled = models.BooleanField('فعال', default=True)
    profiles = models.JSONField('پروفایل‌های مجاز (خالی = خودکار)', default=list, blank=True)
    capabilities = models.JSONField(default=dict, blank=True)
    stats = models.JSONField(default=dict, blank=True)      # {profile: {'sec_per_frame': x, 'n': k}}
    last_seen = models.DateTimeField(null=True, blank=True)
    jobs_done = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        """تنظیماتِ Django برای «Worker»."""
        verbose_name, verbose_name_plural = 'کارگرِ رندر', 'کارگرهای رندر'

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return self.name

    @property
    def online(self):
        """ویژگیِ محاسبه‌شده (property): آیا کارگر آنلاین است؟ (آخرین ضربان تازه‌تر از مهلت).
        خروجی: نتیجهٔ bool.
        برمی‌گرداند: bool (self.last_seen and (timezone.now () - self.last_seen).total_seconds
        () < 90)
        """
        return bool(self.last_seen and (timezone.now() - self.last_seen).total_seconds() < 90)

    @property
    def has_gpu(self):
        """ویژگیِ محاسبه‌شده (property): آیا کارگر GPU دارد؟ (از توانمندی‌ها)
        خروجی: نتیجهٔ bool.
        برمی‌گرداند: bool ((self.capabilities or {}).get ('gpu'))
        """
        return bool((self.capabilities or {}).get('gpu'))

    def accepts(self, profile_asset):
        """آیا این کارگر پروفایلِ رندرِ داده‌شده را می‌پذیرد؟ (فهرستِ پروفایل‌ها و GPU).
        ورودی: profile_asset؛ خروجی: bool.
        """
        if self.profiles:
            return profile_asset.id in self.profiles
        if self.has_gpu:
            return True
        return (profile_asset or {}).get('recommended', 'cpu') == 'cpu'


class Job(models.Model):
    """مدلِ دیتابیس «کار» — جدولِ up3d_job. فیلدها: uid، project→Project، version→SceneVersion،
    kind، profile، params، state، owner، worker→Worker، progress، frames_done، frames_total،
    sec_per_frame، message و 11 فیلدِ دیگر. متدها: final، dir_rel، add_log، set_state.
    """
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='jobs', null=True, blank=True)
    version = models.ForeignKey(SceneVersion, on_delete=models.SET_NULL, null=True, blank=True, related_name='jobs')
    kind = models.CharField(max_length=20, choices=KINDS, default='render')
    profile = models.CharField(max_length=40, blank=True)
    params = models.JSONField(default=dict, blank=True)
    state = models.CharField(max_length=20, choices=STATES, default='PENDING', db_index=True)
    owner = models.CharField(max_length=10, default='panel', db_index=True)      # panel | worker
    worker = models.ForeignKey(Worker, null=True, blank=True, on_delete=models.SET_NULL, related_name='jobs')
    progress = models.FloatField(default=0.0)
    frames_done = models.IntegerField(default=0)
    frames_total = models.IntegerField(default=0)
    sec_per_frame = models.FloatField(null=True, blank=True)
    message = models.CharField(max_length=400, blank=True)
    error = models.TextField(blank=True)
    log = models.TextField(blank=True)
    qc = models.JSONField(default=dict, blank=True)
    report = models.JSONField(default=dict, blank=True)
    files = models.JSONField(default=dict, blank=True)         # {نام: مسیرِ نسبی در data/}
    estimate_seconds = models.FloatField(null=True, blank=True)
    cancel_requested = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)
    started = models.DateTimeField(null=True, blank=True)
    claimed = models.DateTimeField(null=True, blank=True)
    finished = models.DateTimeField(null=True, blank=True)

    class Meta:
        """تنظیماتِ Django برای «Job»: ordering."""
        ordering = ['-created']
        verbose_name, verbose_name_plural = 'کار', 'کارها'

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return '%s #%s (%s)' % (self.get_kind_display(), self.pk, self.state)

    @property
    def final(self):
        """ویژگیِ محاسبه‌شده (property): آیا کار به وضعِ نهایی رسیده؟ (state در FINAL)
        خروجی: bool.
        برمی‌گرداند: self.state in FINAL
        """
        return self.state in FINAL

    def dir_rel(self):
        """پوشهٔ نسبیِ فایل‌های کار (jobs/<uid>).
        برمی‌گرداند: 'jobs/%s' % self.uid
        """
        return 'jobs/%s' % self.uid

    def add_log(self, line, save=True):
        """یک خط با مهرِ ساعت به لاگِ کار اضافه می‌کند (و با save=True ذخیره می‌کند).
        ورودی: line، save = True.
        اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: self.save، timezone.localtime.
        """
        stamp = timezone.localtime().strftime('%H:%M:%S')
        self.log = (self.log + '\n' if self.log else '') + '%s  %s' % (stamp, line)
        self.log = self.log[-60000:]
        if save:
            self.save(update_fields=['log'])

    def set_state(self, state, message='', owner=None):
        """وضعِ کار را عوض می‌کند (با پیام و مالکِ اختیاری) و تغییر را در لاگِ کار می‌نویسد.
        ورودی: state، message = «»، owner = None.
        اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: self.save، self.add_log.
        """
        self.state = state
        if message:
            self.message = message[:400]
            self.add_log('[%s] %s' % (state, message), save=False)
        if owner:
            self.owner = owner
        if state in FINAL:
            self.finished = timezone.now()
        self.save()


class Upload(models.Model):
    """مدلِ دیتابیس «آپلود» — جدولِ up3d_upload. فیلدها: uid، kind، name، path، size،
    owner→AUTH_USER_MODEL، created.
    """
    KIND = [('image', 'تصویر'), ('model', 'مدلِ سه‌بعدی'), ('music', 'موسیقی'), ('other', 'دیگر')]
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(max_length=10, choices=KIND, default='image')
    name = models.CharField(max_length=200)
    path = models.CharField(max_length=400)
    size = models.IntegerField(default=0)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        """تنظیماتِ Django برای «Upload»: ordering."""
        ordering = ['-created']
        verbose_name, verbose_name_plural = 'فایلِ بارگذاری‌شده', 'فایل‌های بارگذاری‌شده'

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین، لاگ و print دیده می‌شود)."""
        return self.name
