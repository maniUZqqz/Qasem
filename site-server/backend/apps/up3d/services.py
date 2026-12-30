"""منطقِ پنل: پروژه، نسخهٔ صحنه، کار، کارگر. وب‌ها و API فقط این‌ها را صدا می‌زنند."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: reg، data_abs، file_url، job_dir، delete_project، new_version، create_project، process_plan و 43 مورد دیگر
# وابسته به: compute، compute.models، compute.sched، compute.services، up3d.models
# توسط: compute.api، mktplan.producers، up3d.api، up3d.management.commands.up3d_orchestrator، up3d.panel
# آزمون‌ها: mktplan.tests_fixes، up3d.tests، up3d.tests_camera_floor، up3d.tests_silent_fallback و 1 مورد دیگر
import hashlib
import json
import os
import shutil
import traceback
import zipfile
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from up3d import compiler, director, pipeline, templates
from up3d import scene as S
from up3d.assets import registry
from up3d.tts import TTSError
from up3d.validate import needs_v13, repair, validate

from . import own_voice
from .models import FINAL, AiSettings, Job, Project, SceneVersion, Worker

DATA = str(settings.UP3D_DATA_DIR)


def reg():
    """ثبتِ دارایی‌های سه‌بعدی (registry) را برمی‌گرداند.
    خروجی: نتیجهٔ registry.
    برمی‌گرداند: registry ()
    """
    return registry()


def data_abs(rel):
    """مسیرِ مطلقِ یک فایلِ نسبی در پوشهٔ دادهٔ up3d (DATA).
    ورودی: rel؛ خروجی: نتیجهٔ join.
    برمی‌گرداند: os.path.join (DATA, rel)
    """
    return os.path.join(DATA, rel)


def file_url(rel):
    """نشانیِ عمومیِ فایل از مسیرِ نسبی (UP3D_FILES_URL + مسیر)؛ خالی ⇒ رشتهٔ خالی.
    ورودی: rel.
    """
    return settings.UP3D_FILES_URL + rel.replace('\\', '/') if rel else ''


def job_dir(job):
    """پوشهٔ فایل‌های یک کار را (اگر نبود) می‌سازد و مسیرش را برمی‌گرداند.
    ورودی: job؛ خروجی: مقدارِ d.
    """
    d = data_abs(job.dir_rel())
    os.makedirs(d, exist_ok=True)
    return d


def delete_project(project):
    """پروژهٔ سه‌بعدی و فایل‌های کارهایش (فریم‌ها، پیش‌نمایش‌ها، final.mp4) را پاک می‌کند؛ اثرِ جانبی: حذفِ ردیف‌ها و فایل‌ها.

    Deletes a project AND the files of its jobs (frames, previews, final.mp4). Before 2026-11-14 only the rows went: ~1.3 MB per project stayed on disk for ever."""
    folders = [data_abs(j.dir_rel()) for j in project.jobs.all()]
    project.delete()
    for d in folders:
        shutil.rmtree(d, ignore_errors=True)
    return len(folders)


# ───────────────────────── نسخه‌ها

def new_version(project, doc, source='editor', note='', auto_repair=False):
    """نسخهٔ تازهٔ سندِ صحنه برای پروژه می‌سازد: سند را اعتبارسنجی (و با auto_repair تعمیر) می‌کند و
    تغییرها را ثبت می‌کند.
    ورودی: project، doc، source = «editor»، note = «»، auto_repair = False؛ خروجی: مقدارِ v.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: SceneVersion؛ فراخوانی‌ها: reg، objects.create، project.save،
    repair، S.normalize، validate.
    """
    r = reg()
    changes = []
    if auto_repair:
        doc, changes, rep = repair(doc, r)
    else:
        doc = S.normalize(doc)
        rep = validate(doc, r)
    last = project.versions.order_by('-number').first()
    v = SceneVersion.objects.create(project=project, number=(last.number + 1 if last else 1), document=doc,
                                    source=source, note=note[:300], valid=rep.ok,
                                    report={**rep.to_dict(), 'changes': changes})
    project.current = v
    title = (doc.get('meta') or {}).get('title')
    if title and project.title.startswith('پروژهٔ بی‌نام'):
        project.title = title[:200]
    project.save()
    return v


# ───────────────────────── پروژه و برنامه‌ریزی

def create_project(user, brief, mode='ai', template='showcase', title=None):
    """پروژهٔ تازه از brief می‌سازد؛ در حالتِ ai کارِ «طرح‌ریزی» را هم می‌سازد؛ برمی‌گرداند (پروژه، کار).
    ورودی: user، brief، mode = «ai»، template = «showcase»، title = None؛ خروجی: tuple (2
    مقدار).
    اثر: نوشتن در دیتابیس؛ مدل‌ها: Project، Job؛ فراخوانی‌ها: objects.create، job.add_log.
    """
    brief = dict(brief or {})
    p = Project.objects.create(title=title or brief.get('product_name') or 'پروژهٔ بی‌نام', brief=brief, owner=user)
    job = Job.objects.create(project=p, kind='plan', params={'mode': mode, 'template': template, 'brief': brief})
    job.add_log('پروژه ساخته شد؛ برنامه‌ریزی با %s' % ('هوشِ مصنوعی' if mode == 'ai' else 'قالبِ ' + template))
    return p, job


def process_plan(job):
    """اجرای کارِ طرح‌ریزی روی سایت: کارگردانِ هوش‌مصنوعی طرح را می‌نویسد و نسخهٔ تازه می‌سازد (وضعِ PLANNING).
    ورودی: job؛ خروجی: مقدارِ v.
    فراخوانی‌ها: job.set_state، new_version، ai.can_plan، ai.routed_llm، director.plan،
    templates.build.
    """
    job.started = timezone.now()
    job.set_state('PLANNING', 'کارگردان در حالِ نوشتنِ برنامه است')
    p = job.project
    brief = job.params.get('brief') or p.brief
    ai = AiSettings.get()
    if job.params.get('mode') == 'ai' and ai.can_plan():
        cfg = ai.routed_llm()
        doc, info = director.plan(brief, cfg, reg(), log=job.add_log)
        src = info['source']
        if src != 'ai':
            job.add_log('AI نتوانست؛ قالب جایگزین شد: %s' % info.get('fallback_reason'))
        else:
            job.add_log('برنامهٔ AI در %s ثانیه (%d ترمیم)' % (info.get('seconds'), len(info.get('repairs', []))))
            router = cfg.get('router')
            if router is not None and router.answered_via:
                job.add_log('جواب از: %s' % router.answered_label)
                info['answered'] = router.describe()
        job.report = {'director': info}
    else:
        if job.params.get('mode') == 'ai':
            job.add_log('کلیدِ AI تنظیم نشده یا خاموش است ⇐ قالبِ قاعده‌محور')
        doc = templates.build(job.params.get('template') or 'showcase', brief, reg())
        src = 'template'
    v = new_version(p, doc, src, 'برنامهٔ اولیه')
    job.version = v
    job.progress = 1.0
    job.set_state('COMPLETED' if v.valid else 'FAILED', 'نسخهٔ %d ساخته شد%s' % (v.number, '' if v.valid else ' ولی معتبر نیست'))
    return v


def ai_edit(project, instruction, user=None):
    """دستورِ متنیِ کاربر را با هوش‌مصنوعی روی سندِ صحنه اعمال می‌کند و نسخهٔ تازه می‌سازد؛ AI غیرفعال ⇒ خطا.
    ورودی: project، instruction، user = None؛ خروجی: tuple (2 مقدار).
    خطا: director.DirectorError؛ فراخوانی‌ها: ai.routed_llm، director.edit، new_version،
    ai.can_plan، director.DirectorError، reg.
    """
    ai = AiSettings.get()
    if not ai.can_plan():
        raise director.DirectorError('کلیدِ هوشِ مصنوعی در تنظیمات (جنگو ادمین) وارد نشده و مسیر لوکال هم در دسترس نیست')
    cfg = ai.routed_llm()
    new, info = director.edit(project.current.document, instruction, cfg, reg())
    router = cfg.get('router')
    if router is not None and router.answered_via:
        info['answered'] = router.describe()
    v = new_version(project, new, 'ai-edit', instruction)
    return v, info


# ───────────────────────── کارها

clean_quality = compiler.clean_quality      # تنظیمِ دستیِ کیفیت: {resolution, samples, frame_step, denoise, motion_blur}


def frames_of(doc, profile_id, quality=None):
    """تعدادِ فریمِ یک رندر را از سند، پروفایل (با کیفیتِ دستی) و fps ِ خروجی حساب می‌کند.
    ورودی: doc، profile_id، quality = None؛ خروجی: نتیجهٔ max.
    فراخوانی‌ها: compiler.with_overrides، reg.
    """
    p = compiler.with_overrides(reg().get('render_profile', profile_id), quality)
    fps = doc['output']['fps']
    n = int(round(doc['output']['duration'] * fps))
    return max(1, n // max(1, int((p or {}).get('frame_step', 1))))


def estimate(profile_id, frames, allow_cpu=False, quality=None):
    """تخمینِ زمان: از آمارِ واقعیِ کارگرها، وگرنه از پروفایل. تنظیمِ دستی با ضریبِ پیکسل×نمونه."""
    p = reg().get('render_profile', profile_id)
    scale = compiler.quality_scale(p, quality)
    best = None
    for w in Worker.objects.filter(enabled=True):
        if not w.online or not (w.accepts(p) or allow_cpu):
            continue
        st = (w.stats or {}).get(profile_id)
        spf = (st['sec_per_frame'] if st else ((p or {}).get('est_sec_per_frame_cpu', 10) / (8.0 if w.has_gpu else 1.0))) * scale
        if best is None or spf < best[0]:
            best = (spf, w)
    if best is None:
        spf = (p or {}).get('est_sec_per_frame_cpu', 10) * scale
        return {'seconds': spf * frames + 60, 'worker': None, 'sec_per_frame': round(spf, 2), 'available': False,
                'needs_gpu': (p or {}).get('recommended') == 'gpu'}
    return {'seconds': best[0] * frames + 60, 'worker': best[1].name, 'sec_per_frame': round(best[0], 2), 'available': True,
            'needs_gpu': (p or {}).get('recommended') == 'gpu'}


# ───────────────────────── مسیرِ کار: اول GPU

def gpu_class(job, prof=None):
    """کاری که جایش روی GPU است (رندرِ کیفیتِ «استاندارد» به بالا)."""
    prof = prof if prof is not None else reg().get('render_profile', job.profile)
    return job.kind == 'render' and (prof or {}).get('recommended') == 'gpu'


MIN_WORKER = (1, 1, 0)
EDITOR_WORKER = (1, 2, 0)     # سندِ ویرایشگرِ آزاد (جای آزاد، کلید، اشیا، نور، دوربینِ آزاد) و preview_glb
V13_WORKER = (1, 3, 0)        # موتورِ ۱٫۳: نگاهِ AgX/لنز، حرکت‌های تازهٔ دوربین، استیج، گوشیِ نمایش، متنِ سه‌بعدی، نورپردازیِ HDRI/نئون/ساعتِ طلایی
UP3D_KIND = 'up3d.render'     # نوعِ کارِ صفِ پردازش (agent 2.12): رندرِ سه‌بعدی روی کارتِ گرافیکِ سرورِ پردازش، یکی‌یکی با کارهای سنگینِ دیگر


def worker_version(worker):
    """نسخهٔ عددیِ عاملِ کارگر از توانمندی‌هایش (نبود ⇒ ۰).
    ورودی: worker؛ خروجی: نتیجهٔ tuple | tuple (1 مقدار).
    """
    v = str((worker.capabilities or {}).get('version') or '0')
    try:
        return tuple(int(x) for x in v.split('.')[:3])
    except ValueError:
        return (0,)


def needs_mpfb(job):
    """آیا سندِ این کار شخصیتِ MPFB (انسانِ سه‌بعدی) دارد و پس نیاز به کارگرِ مجهز؟
    ورودی: job؛ خروجی: bool.
    فراخوانی‌ها: reg.
    """
    doc = (job.params or {}).get('document') or (job.version.document if job.version_id else None) or {}
    r = reg()
    for a in doc.get('actors') or []:
        ch = r.get('character', a.get('character'))
        if ch is not None and ch.get('provider', 'mpfb') == 'mpfb':
            return True
    return False


def needs_editor(job):
    """کار به موتورِ ۱.۲ (ویرایشگرِ آزاد) نیاز دارد؟ کارگرِ قدیمی این فیلدها را بی‌صدا نادیده می‌گرفت."""
    if (job.params or {}).get('format') == 'preview_glb':
        return True
    doc = (job.params or {}).get('document') or (job.version.document if job.version_id else None) or {}
    return S.has_editor_features(doc)


def needs_v13_job(job):
    """کار به موتورِ ۱٫۳ نیاز دارد؟ (کارگرِ ۱٫۲ این قابلیت‌ها را بی‌صدا نادیده می‌گرفت و تصویرِ خراب می‌ساخت)"""
    doc = (job.params or {}).get('document') or (job.version.document if job.version_id else None) or {}
    try:
        return needs_v13(doc, reg())
    except Exception:       # noqa: BLE001 — سندِ ناقص: همان رفتارِ قدیم
        return False


def capable(worker, job=None):
    """این کارگر می‌تواند کار بگیرد؟ کارگرِ قدیمی (پوشهٔ processing ِ به‌روزنشده) کار نمی‌گیرد — بستهٔ کار و
    پروتکلش عوض شده؛ کارگرِ بی‌دادهٔ MPFB کارِ با مجریِ ساخته‌شده (MPFB) نمی‌گیرد؛
    کارِ ویرایشگرِ آزاد فقط به کارگرِ ۱.۲ به بالا می‌رسد."""
    if worker_version(worker) < MIN_WORKER:
        return False
    if job is not None and (worker.capabilities or {}).get('mpfb') is False and needs_mpfb(job):
        return False
    if job is not None and worker_version(worker) < EDITOR_WORKER and needs_editor(job):
        return False
    if job is not None and worker_version(worker) < V13_WORKER and needs_v13_job(job):
        return False
    return True


def busy(worker):
    """کارگر سرش گرم است؟ یا کارِ سه‌بعدیِ ناتمام دارد، یا (کارگرِ همنامِ یک سرورِ پردازش) سرورش کارِ سنگینِ دیگری می‌کند — GPU یکی است."""
    if Job.objects.filter(worker=worker, owner='worker').exclude(state__in=FINAL).exists():
        return True
    try:
        from apps.compute.models import ComputeJob
        from apps.compute import sched
        return ComputeJob.objects.filter(node__name=worker.name, state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING])             .exclude(kind__in=tuple(sched.LIGHT_KINDS) + tuple(sched.DOWNLOAD_KINDS)).exists()
    except Exception:       # noqa: BLE001 — اپِ سرورهای پردازش نصب نیست
        return False


def gpu_workers(prof=None, idle_only=False):
    """کارگرهای GPU ِ آنلاین که این پروفایل را می‌پذیرند."""
    out = []
    for w in Worker.objects.filter(enabled=True):
        if not (w.online and w.has_gpu and capable(w)):
            continue
        if prof is not None and not w.accepts(prof):
            continue
        if idle_only and busy(w):
            continue
        out.append(w)
    return out


def leave_for_gpu(job, prof, worker):
    """کارگرِ بی‌GPU این کار را برندارد؟ — اگر کارگرِ GPU ِ بیکار آنلاین است، همیشه؛ اگر GPU سرش گرم است،
    فقط کارهای GPU-کلاس منتظرِ او می‌مانند و کارهای سبک (انیمیک، پیش‌نمایش، تصویر) همین‌جا انجام می‌شوند."""
    if worker.has_gpu:
        return False
    gpus = gpu_workers(prof if job.kind == 'render' else None)
    if not gpus:
        return False
    if any(not busy(g) for g in gpus):
        return True
    return gpu_class(job, prof)


def release_reason(job, worker):
    """کارگرِ CPU که کارِ GPU-کلاس (با اجازهٔ CPU) را می‌سازد آن را رها کند؟
    handoff: کارگرِ GPU ِ بیکار آنلاین شد ⇐ کار به او می‌رود.
    yield:   کارِ سبکی در صف است که همین کارگر می‌تواند بگیرد ⇐ موقتاً کنار می‌رود (فریم‌ها می‌مانند و بعد ادامه می‌دهد)."""
    if worker.has_gpu or job.kind != 'render':
        return None
    r = reg()
    prof = r.get('render_profile', job.profile)
    if not gpu_class(job, prof):
        return None
    if gpu_workers(prof, idle_only=True):
        return 'handoff'
    for j in Job.objects.filter(owner='worker', worker__isnull=True, state='SCENE_BUILDING', cancel_requested=False):
        p2 = r.get('render_profile', j.profile)
        if not gpu_class(j, p2) and (j.kind != 'render' or (p2 is not None and worker.accepts(p2))):
            return 'yield'
    return None


def gpu_nodes():
    """سرورهای پردازشِ دارای GPU و آمادگیِ رندرِ سه‌بعدی‌شان (برای پنل: چرا GPU کار نمی‌گیرد و چطور روشنش کنیم)."""
    try:
        from apps.compute.models import ComputeNode
    except Exception:       # noqa: BLE001 — اپِ سرورهای پردازش نصب نیست
        return []
    out = []
    workers = {w.name: w for w in Worker.objects.all()}
    for n in ComputeNode.objects.filter(enabled=True):
        caps = n.capabilities or {}
        if not caps.get('gpu'):
            continue
        w = workers.get(n.name)
        managed = (caps.get('managed') or {}).get('worker3d')
        out.append({
            'id': n.pk, 'name': n.name, 'online': n.online, 'gpu': caps.get('gpu'), 'agent': caps.get('agent'),
            'blender': bool(caps.get('blender')), 'worker3d_running': bool(caps.get('worker3d')), 'managed': managed,
            'startable': bool((caps.get('startable') or {}).get('worker3d')), 'desired': (n.desired or {}).get('worker3d'),
            'auto_switch': n.auto_switch, 'worker_online': bool(w and w.online), 'worker_gpu': bool(w and w.has_gpu),
            'worker_blender': (w.capabilities or {}).get('blender_version') if w else None,
            'worker_version': (w.capabilities or {}).get('version') if w else None,
            'worker_capable': bool(w and capable(w)), 'worker_mpfb': (w.capabilities or {}).get('mpfb') if w else None,
            'via_queue': node_supports(n), 'install': node_install_state(n),
        })
    return out


def node_supports(node):
    """عاملِ این گره نوعِ کارِ up3d.render را بلد است؟ (agent 2.12 به بالا؛ عاملِ قدیمی هرگز آن را نمی‌گیرد)"""
    kinds = (node.capabilities or {}).get('kinds')
    return isinstance(kinds, list) and UP3D_KIND in kinds


#: نامِ فارسیِ وضعیتِ یک گامِ نصبِ خودکار (وقتی جزئیاتِ گره فارسی‌شدنی نیست)
STATE_FA = {'failed': 'ناموفق بود؛ خودش دوباره تلاش می‌کند', 'installing': 'در حالِ نصب', 'waiting': 'منتظرِ نوبت یا پیش‌نیاز'}
_FA_DIGITS = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')


def fa_num(value):
    """رقم‌های لاتین ⇒ فارسی (برای متن‌های پنل و گزارشِ کار). ورودی: هر چیز؛ خروجی: str."""
    return str(value).translate(_FA_DIGITS)


def profile_title(profile):
    """نامِ فارسیِ پروفایلِ رندر («standard» ⇒ «استاندارد (720p)» با رقمِ فارسی)؛ ناشناخته ⇒ همان شناسه.
    ورودی: profile (str)؛ خروجی: str. فقط از رجیستری می‌خواند."""
    try:
        name = (reg().get('render_profile', profile) or {}).get('name')
    except Exception:       # noqa: BLE001 — رجیستری نباید متنِ پنل را بشکند
        name = None
    if isinstance(name, dict):
        name = name.get('fa') or name.get('en')
    return fa_num(name or profile or '—')


def node_install_state(node):
    """نصبِ خودکارِ Blender روی گره: {'state': ready|installing|failed|waiting|None, 'text': ...} از گزارشِ bootstrap ِ خودِ گره.

    sweep4: `text` فارسی است («Blender 4.5.14 LTS (ویندوز): ارتباطِ سرورِ پردازش با اینترنت یا سایت وسطِ دانلود قطع شد»)؛ علتِ ناشناخته همان متنِ گره می‌ماند."""
    boot = (node.capabilities or {}).get('bootstrap')
    feats = (boot or {}).get('features') if isinstance(boot, dict) else None
    f = (feats or {}).get('blender-3d') if isinstance(feats, dict) else None
    if not isinstance(f, dict):
        return {'state': None, 'text': ''}
    text = ''
    for it in f.get('items') or []:
        if it.get('state') in ('failed', 'installing', 'waiting'):
            text = '%s: %s' % (it.get('title') or it.get('id'), it.get('error') or it.get('detail') or it.get('state'))
            try:
                # sweep4: متنِ پنل فارسی باشد (عنوانِ گام و علتِ شکست)؛ متنِ فنیِ انگلیسیِ گره فقط وقتی علتِ آشنایی نبود می‌ماند
                from apps.compute import bootstrap_fa, install_wait
                title = bootstrap_fa.TITLES.get(it.get('title'), it.get('title') or it.get('id'))
                # nmpolish: پیشرفتِ دانلود («150.5 MB of 380.2 MB …») و جمله‌های آشنا فارسی می‌شوند؛ متنِ فنیِ انگلیسیِ ناشناخته ⇒ نامِ فارسیِ وضعیت
                why = (install_wait.why_fa(it.get('error')) or install_wait.detail_fa(it.get('error') or it.get('detail'))
                       or STATE_FA.get(it.get('state'), ''))
                text = '%s: %s' % (title, why)
            except Exception:       # noqa: BLE001 — ترجمه نباید فهرستِ گره‌ها را بشکند
                pass
            break
    return {'state': f.get('state'), 'text': str(text)[:300]}


def wants_gpu_worker(node):
    """هماهنگ‌کنندهٔ گره: کارِ سه‌بعدیِ منتظر هست و این گره GPU و «رندرِ سه‌بعدی»ِ قابلِ روشن‌کردن دارد ⇐
    کارگرِ سه‌بعدیِ گره روشن شود (worker-3d.bat؛ اگر Blender نیست خودش یک بار دانلود می‌کند)."""
    caps = node.capabilities or {}
    if node_supports(node):
        return False        # agent 2.12: the 3D renders are compute-queue jobs there (dispatch_to_nodes); no second GPU consumer
    if not caps.get('gpu') or not (caps.get('startable') or {}).get('worker3d'):
        return False
    waiting = Job.objects.filter(owner='worker', worker__isnull=True, state='SCENE_BUILDING', cancel_requested=False).exists()
    if waiting:
        return True
    # کارِ GPU-کلاسی که الان روی CPU ِ سرور ساخته می‌شود ⇐ با آمدنِ GPU واگذار می‌شود
    for j in Job.objects.filter(owner='worker', worker__isnull=False, kind='render').exclude(state__in=FINAL).select_related('worker'):
        if j.worker and not j.worker.has_gpu and gpu_class(j):
            return True
    return False


def eligible_workers(job):
    """کارگرهای آنلاینی که همین حالا می‌توانند این کار را بگیرند — همان شرطِ claim() (با اولویتِ GPU)."""
    prof = reg().get('render_profile', job.profile)
    allow = bool((job.params or {}).get('allow_cpu'))
    return [w.name for w in Worker.objects.filter(enabled=True)
            if w.online and capable(w, job) and (job.kind != 'render' or allow or (prof is not None and w.accepts(prof)))
            and not leave_for_gpu(job, prof, w)]


def waiting_info(job):
    """چرا این کار هنوز کارگر ندارد (برای پنل): به GPU نیاز دارد؟ اجازهٔ CPU؟ کدام کارگرها آنلاین/مناسب‌اند.

    nmpolish (۱۴۰۵/۰۹/۲۸): کلیدهای `status` (یک جملهٔ فارسیِ یکسان برای سرصفحه، کادرِ وضعیت، هشدار و فهرستِ کارها)، `badge` (برچسبِ کوتاه)
    و `tone` (info|warn) را هم می‌دهد؛ متن از `waiting_status` (و برای مسیرِ سرورِ پردازش از compute.install_wait.status_fa) می‌آید.
    ورودی: job؛ خروجی: dict. فقط می‌خواند.
    """
    prof = reg().get('render_profile', job.profile) or {}
    online = [w.name for w in Worker.objects.filter(enabled=True) if w.online]
    nodes = gpu_nodes()
    info = {'needs_gpu': job.kind == 'render' and prof.get('recommended') == 'gpu',
            'allow_cpu': bool((job.params or {}).get('allow_cpu')), 'online': online, 'eligible': eligible_workers(job),
            'gpu_online': [w.name for w in gpu_workers()], 'gpu_nodes': nodes,
            # agent 2.12: the node takes the job through the compute queue (a queue job exists for it, or will within seconds)
            'node_queue': [n['name'] for n in nodes if n.get('via_queue')], 'v13': needs_v13_job(job)}
    info.update(waiting_status(job, info))
    return info


def waiting_status(job, info):
    """یک وضعیتِ فارسیِ یکسان برای کارِ بی‌کارگر (هر نوعِ کار: render/export/contact/thumbnail).

    ترتیب: کارگرِ آماده ⇐ صفِ سرورِ پردازش (جملهٔ compute.install_wait.status_fa، همان که صفِ پردازش می‌گوید) ⇐ سرورِ پردازشِ با عاملِ قدیمی ⇐
    کیفیتِ GPU بی‌کارگرِ GPU ⇐ هیچ کارگری آنلاین نیست.
    ورودی: job، info (خروجیِ waiting_info بی این کلیدها)؛ خروجی: {'status': str، 'badge': str، 'tone': 'info'|'warn'}. فقط می‌خواند.
    """
    gpu_only = info['needs_gpu'] and not info['allow_cpu']
    if info['eligible']:
        return {'status': 'کارگرِ «%s» آماده است؛ کار تا چند ثانیهٔ دیگر شروع می‌شود' % '، '.join(info['eligible']),
                'badge': 'در انتظارِ گرفتنِ کار', 'tone': 'info'}
    if info['node_queue']:
        try:
            from apps.compute import install_wait
            text = install_wait.status_fa(UP3D_KIND)
        except Exception:       # noqa: BLE001 — متنِ صفِ پردازش نباید صفحهٔ کار را بشکند
            text = 'در صف — منتظرِ سرورِ پردازش؛ با روشن‌بودنِ آن خودکار اجرا می‌شود'
        return {'status': text, 'badge': 'در صفِ سرورِ پردازش', 'tone': 'info'}
    auto = [n for n in info['gpu_nodes'] if not n.get('via_queue')]
    if gpu_only and auto:
        names = '، '.join('«%s»' % n['name'] for n in auto)
        if any(n.get('online') for n in auto):
            text = 'در صف — سرورِ پردازشِ %s آنلاین است و خودش را به‌روز می‌کند؛ بعد از آن Blender را نصب می‌کند و این کار را اجرا می‌کند' % names
        else:
            text = 'در صف — منتظرِ روشن شدنِ سرورِ پردازشِ %s؛ با روشن‌شدن خودش را به‌روز می‌کند، Blender را نصب می‌کند و این کار را اجرا می‌کند' % names
        return {'status': text, 'badge': 'منتظرِ سرورِ پردازش', 'tone': 'info'}
    if gpu_only:
        # insightup: راهنمای «اجرا روی CPU» فقط وقتی دکمه‌اش در پنل هست (WaitingAlert: canCpu = کارگری آنلاین باشد)
        hint = ' (یا «اجرا روی CPU» را بزنید که کندتر است)' if info.get('online') else ''
        return {'status': 'در صف — کیفیتِ «%s» کارتِ گرافیک می‌خواهد و هیچ کارگرِ GPU آنلاین نیست؛ با آنلاین شدنِ آن خودکار اجرا می‌شود%s'
                          % (profile_title(job.profile), hint),
                'badge': 'منتظرِ کارگرِ GPU', 'tone': 'warn'}
    return {'status': 'در صف — هیچ کارگری آنلاین نیست؛ با آنلاین شدنِ یک کارگر خودکار اجرا می‌شود', 'badge': 'منتظرِ کارگر', 'tone': 'warn'}


def game_pack_doc(character_id):
    """صحنهٔ «بستهٔ بازی»: همهٔ حرکت‌های بدن پشتِ سرِ هم (هر کدام بعداً یک کلیپِ جدا)."""
    r = reg()
    doc = S.new_scene('game pack', 10, '1:1')
    doc['environment'] = {'id': 'studio_warm', 'params': {'decor': False}}
    doc['lighting'] = {'id': 'soft_beauty', 'params': {}}
    doc['actors'] = [{'id': 'host', 'character': character_id, 'mark': 'center'}]
    doc['products'] = [{'id': 'p1', 'asset': 'perfume_bottle', 'name': 'NMarketing', 'surface': 'table_right'}]
    order = ['idle', 'talk', 'wave_hello', 'nod', 'thumbs_up', 'hand_on_chest', 'open_arms', 'point_at',
             'pick_up', 'present', 'rotate_show', 'spray', 'put_down']
    t = 0.2
    for mid in order:
        m = r.get('motion', mid)
        if not m:
            continue
        d = m['duration']['default']
        doc['actions'].append({'actor': 'host', 'motion': mid, 'start': round(t, 3), 'duration': d, 'params': {'product': 'p1'}
                               if (m.get('product') or {}).get('param') else {}})
        if not m.get('layer'):
            t += d + 0.4
    doc['output']['duration'] = round(t + 0.5, 2)
    doc['shots'] = [{'shot': 'wide', 'start': 0, 'duration': doc['output']['duration'], 'subject': 'host', 'move': 'static'}]
    doc, _, rep = repair(doc, r)
    return doc


def request_job(project, kind='render', profile='preview', params=None, version=None, user=None):
    """برای پروژه کارِ تازه (render، export، ...) با پروفایل و پارامترها می‌سازد؛ کار را برمی‌گرداند.
    ورودی: project، kind = «render»، profile = «preview»، params = None، version = None، user =
    None؛ خروجی: مقدارِ job.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: Job؛ خطا: ValueError؛ فراخوانی‌ها: estimate، objects.create،
    job.add_log، game_pack_doc، ValueError، clean_quality.
    """
    v = version or project.current
    params = dict(params or {})
    if kind == 'export' and params.get('format') == 'game_pack':
        ch = (v.document.get('actors') or [{}])[0].get('character') if v else None
        params['document'] = game_pack_doc(ch or reg().default('character').id)
    if not v:
        raise ValueError('این پروژه هنوز صحنه ندارد')
    if not v.valid:
        raise ValueError('صحنه ایرادِ ترمیم‌نشده دارد؛ اول «ترمیمِ خودکار» یا ویرایش')
    if kind in ('export', 'contact') and not profile:
        profile = 'animatic' if kind == 'export' else 'preview'
    if not reg().get('render_profile', profile):
        raise ValueError('پروفایلِ «%s» نیست' % profile)
    q = clean_quality(params.get('quality')) if params.get('quality') else {}
    if q:
        params['quality'] = q
    else:
        params.pop('quality', None)
    fr = frames_of(v.document, profile, q) if kind == 'render' else (params.get('count', 6) if kind == 'contact' else 0)
    est = estimate(profile, fr, bool(params.get('allow_cpu')), q)
    job = Job.objects.create(project=project, version=v, kind=kind, profile=profile, params=params or {},
                             state='PLANNED', frames_total=fr, estimate_seconds=est['seconds'])
    # nmpolish: نامِ فارسیِ کیفیت و رقمِ فارسی (پیش‌تر «standard» و «~1033 دقیقه»)
    job.add_log('درخواست: %s با کیفیتِ «%s»%s (تخمین ~%s دقیقه، %s)' % (
        job.get_kind_display(), profile_title(profile), (' + تنظیمِ دستی ' + '، '.join('%s=%s' % kv for kv in q.items())) if q else '',
        fa_num(max(1, est['seconds'] // 60)),
        'کارگر: ' + est['worker'] if est['available'] else
        ('فعلاً کارگرِ مناسب آنلاین نیست' + (' — این کیفیت کارگرِ GPU می‌خواهد' if est.get('needs_gpu') else ''))))
    return job


def cancel(job):
    """کار را لغو می‌کند: درخواستِ لغو را ثبت می‌کند و اگر کارِ پنل است یا کارگری ندارد همان‌جا
    CANCELLED می‌کند؛ کارِ پایان‌یافته ⇒ بی‌اثر.
    ورودی: job.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: job.save، job.set_state.
    """
    if job.final:
        return
    job.cancel_requested = True
    job.save(update_fields=['cancel_requested'])
    if job.owner == 'panel' or job.worker is None:
        job.set_state('CANCELLED', 'لغو شد')


def process_prepare(job):
    """نیمهٔ پنل: صدا، لب، برچسب، compile ⇐ آماده برای کارگر."""
    job.started = timezone.now()
    job.set_state('SCENE_BUILDING', 'آماده‌سازی: برچسب، صدا، هماهنگیِ لب')
    ai = AiSettings.get()
    own_voice.begin()
    doc = job.params.get('document') or job.version.document
    overrides = job.params.get('quality') or None
    try:
        info = pipeline.prepare(doc, job_dir(job), job.profile, ai.tts(), log=job.add_log, reg=reg(), profile_overrides=overrides)
    except TTSError as exc:
        if not job.params.get('silent_fallback'):
            raise
        # کارِ خودکار (برنامهٔ بازاریابی): سرویسِ صدای آنلاین جواب نداد (مثلاً اعتبارِ متیس تمام شده، ۴۰۲)؛ به‌جای شکستنِ کار بی‌صدا ادامه می‌دهیم و
        # در لاگ می‌گوییم. وقتی سرویس برگشت، همان پروژه را از صفحهٔ «ویدیوی سه‌بعدی» دوباره رندر کنید تا صدادار شود.
        job.add_log('صدای آنلاین در دسترس نیست (%s)؛ این رندر بی‌صدا ادامه می‌یابد. وقتی سرویسِ صدا برگشت دوباره رندر بگیرید تا صدادار شود.' % str(exc)[:200])
        job.report = {**(job.report or {}), 'silent_fallback': str(exc)[:300]}
        job.save(update_fields=['report'])
        info = pipeline.prepare(doc, job_dir(job), job.profile, {'api_key': '', 'silent': True}, log=job.add_log, reg=reg(), profile_overrides=overrides)
    if job.kind == 'render':
        job.frames_total = len(range(1, info['frames'] + 1, info['frame_step']))
    job.owner = 'worker'
    # nmpolish: پیامِ انتظار همان جملهٔ یکسانِ waiting_status است (رقمِ فارسی، نامِ فارسیِ کیفیت؛ بی «کسی مناسب نیست» و بی متنِ انگلیسی)
    w, h = info['resolution']
    what = ('%s فریم، ' % fa_num(job.frames_total)) if job.frames_total else ''
    msg = '%s (%s%s×%s)' % (waiting_info(job)['status'], what, fa_num(w), fa_num(h))
    job.set_state('SCENE_BUILDING', msg)


def engine_mode(job):
    """حالتِ موتور و آرگومان‌های خطِ فرمانِ آن را از نوعِ کار می‌دهد: render، export (قالب)، contact
    (تعداد)، thumbnail (still یا فریم).
    ورودی: job؛ خروجی: tuple (2 مقدار).
    """
    if job.kind == 'render':
        return 'render', []
    if job.kind == 'export':
        return 'export', ['--format', job.params.get('format', 'glb')]
    if job.kind == 'contact':
        return 'contact', ['--count', str(job.params.get('count', 6))]
    if job.kind == 'thumbnail':
        return job.params.get('mode', 'still'), (['--frame', str(job.params.get('frame', 1))]
                                                  if job.params.get('mode', 'still') == 'still' else [])
    return 'render', []


def claim(worker, only=None):
    """یک کار به این کارگر (only = فقط همین شمارهٔ کار؛ عاملِ سرورِ پردازش برای هر کارِ صفِ پردازش یک کار را می‌خواهد). GPU اول: کارگرِ بی‌GPU کاری را که کارگرِ GPU ِ آنلاین می‌تواند بگیرد برنمی‌دارد،
    و از میانِ کارهای مجاز، اول کارهای سبک (کارِ GPU-کلاس با «اجازهٔ CPU» آخر از همه)."""
    r = reg()
    with transaction.atomic():
        # کارگری که کار می‌خواهد بیکار است ⇐ کارِ نیمه‌تمامی که هنوز به نامِ اوست (فرایندش ری‌استارت شده) دوباره به خودش
        # می‌رسد و از فریم‌های ساخته‌شده ادامه می‌دهد — مگر کارگرِ GPU ِ بیکار منتظرش باشد
        mine = Job.objects.select_for_update().filter(worker=worker, owner='worker', cancel_requested=False).exclude(
            state__in=FINAL).order_by('created')
        if only:
            mine = mine.filter(pk=only)
        for job in mine:
            if release_reason(job, worker) == 'handoff' or not capable(worker, job):
                job.worker = None
                job.state = 'SCENE_BUILDING'
                job.add_log('کارگرِ %s دوباره راه افتاد؛ کار به صف برگشت' % worker.name, save=False)
                job.save()
                continue
            job.claimed = timezone.now()
            job.add_log('کارگرِ %s دوباره راه افتاد؛ ادامهٔ همان کار' % worker.name, save=False)
            job.save()
            mode, extra = engine_mode(job)
            return {'id': job.pk, 'uid': str(job.uid), 'kind': job.kind, 'profile': job.profile, 'params': job.params,
                    'mode': mode, 'extra': extra}
        waiting = Job.objects.select_for_update().filter(owner='worker', worker__isnull=True, state='SCENE_BUILDING',
                                                         cancel_requested=False).order_by('created')
        if only:
            waiting = waiting.filter(pk=only)
        jobs = list(waiting)
        if not worker.has_gpu:
            jobs.sort(key=lambda j: (gpu_class(j, r.get('render_profile', j.profile)), j.created))
        for job in jobs:
            prof = r.get('render_profile', job.profile)
            if job.kind == 'render' and not (worker.accepts(prof) or job.params.get('allow_cpu')):
                continue
            if not capable(worker, job) or leave_for_gpu(job, prof, worker):
                continue
            job.worker = worker
            job.claimed = timezone.now()
            job.add_log('کارگرِ %s کار را گرفت' % worker.name, save=False)
            job.save()
            mode, extra = engine_mode(job)
            return {'id': job.pk, 'uid': str(job.uid), 'kind': job.kind, 'profile': job.profile, 'params': job.params,
                    'mode': mode, 'extra': extra}
    return None


def package(job):
    """بستهٔ کار برای کارگر: compiled.json + inputs/ (برچسب، مدل، و پوشه‌های دارایی‌های بسته — بازگشتی)."""
    d = job_dir(job)
    z = os.path.join(d, 'package.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(os.path.join(d, 'compiled.json'), 'compiled.json')
        inputs = os.path.join(d, 'inputs')
        if os.path.isdir(inputs):
            for dp, _, fns in os.walk(inputs):
                for f in fns:
                    full = os.path.join(dp, f)
                    zf.write(full, os.path.relpath(full, d).replace(os.sep, '/'))
    return z


def worker_progress(job, data, worker=None):
    """گزارشِ پیشرفتِ کارگر را ثبت می‌کند؛ اگر کار دیگر مالِ این کارگر نیست (مثلاً لغو شد) دلیلِ
    رهاکردن را برمی‌گرداند.
    ورودی: job، data، worker = None؛ خروجی: dict با کلیدهای cancel/release | dict با کلیدهای
    cancel.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: job.save، release_reason، job.add_log.
    """
    worker = worker or job.worker
    why = release_reason(job, worker) if worker is not None else None
    if why:
        job.worker = None
        job.state = 'SCENE_BUILDING'
        job.message = ('به کارگرِ GPU واگذار شد (فریم‌های CPU روی سرور نگه داشته شد)' if why == 'handoff' else
                       'موقتاً کنار رفت تا کارِ کوتاهِ در صف انجام شود؛ بعد از همان فریم ادامه می‌دهد')
        job.add_log('کارگرِ %s: %s' % (worker.name, job.message), save=False)
        job.save()
        return {'cancel': True, 'release': why}
    st = data.get('state')
    if st in ('SCENE_BUILDING', 'RENDERING') and job.state != st:
        job.state = st
    if data.get('total'):
        job.frames_total = int(data['total'])
        job.frames_done = int(data.get('frame') or 0)
        job.progress = min(0.99, job.frames_done / max(1, job.frames_total))
    if data.get('sec_per_frame'):
        job.sec_per_frame = float(data['sec_per_frame'])
    if data.get('message'):
        job.message = data['message'][:400]
        job.add_log(data['message'], save=False)
    job.save()
    return {'cancel': job.cancel_requested}


def worker_upload(job, files):
    """فایل‌های خروجیِ کارگر را در پوشهٔ کار ذخیره و در فهرستِ فایل‌های کار ثبت می‌کند.
    ورودی: job، files.
    اثر: نوشتن در دیتابیس؛ نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: job_dir، job.save،
    path.basename، f.chunks، job.dir_rel.
    """
    d = job_dir(job)
    out = dict(job.files or {})
    for field, f in files.items():
        name = os.path.basename(f.name)
        dest = os.path.join(d, name)
        with open(dest, 'wb') as fh:
            for chunk in f.chunks():
                fh.write(chunk)
        out[name] = os.path.join(job.dir_rel(), name)
    job.files = out
    job.save(update_fields=['files'])


def worker_finish(job, worker, ok, error='', seconds=None):
    """پایانِ کارِ کارگر. بی‌توان (idempotent): کارگر وقتی پاسخ را نگرفت (۵۰۲، قطعیِ شبکه) همین را دوباره می‌فرستد؛ اگر کار پیش‌تر پایان گرفته
    (کنترلِ کیفیت و بعدش، یا لغو/شکست) بار دوم هیچ‌چیز را عوض نمی‌کند و False می‌دهد. ⇒ True اگر همین بار اعمال شد."""
    if job.state in FINAL or job.state in ('QUALITY_CHECK', 'ASSEMBLING'):
        return False
    if not ok:
        job.error = error
        job.owner = 'panel'
        job.set_state('CANCELLED' if job.cancel_requested else 'FAILED', 'کارگر: ' + (error[:300] or 'خطا'))
        return True
    rp = os.path.join(job_dir(job), 'engine_report.json')
    if os.path.isfile(rp):
        with open(rp, encoding='utf-8') as fh:
            job.report = {**(job.report or {}), 'engine': json.load(fh)}
    eng = (job.report or {}).get('engine', {})
    if eng.get('sec_per_frame') and job.kind == 'render':
        st = dict(worker.stats or {})
        old = st.get(job.profile, {'sec_per_frame': eng['sec_per_frame'], 'n': 0})
        n = old['n'] + 1
        st[job.profile] = {'sec_per_frame': round((old['sec_per_frame'] * old['n'] + eng['sec_per_frame']) / n, 2), 'n': n}
        worker.stats = st
    worker.jobs_done += 1
    worker.save()
    job.owner = 'panel'
    job.frames_done = job.frames_total
    job.set_state('QUALITY_CHECK', 'خروجیِ کارگر رسید (%s ثانیه)' % seconds)
    return True


def process_finish(job):
    """پس از پایانِ کار خروجی را پردازش می‌کند (مثلاً ثبتِ ویدیوی render) و وضعِ نهایی را می‌نویسد.
    ورودی: job.
    اثر: نوشتن در دیتابیس؛ نوشتن/حذفِ فایل یا پوشه؛ خطا: RuntimeError؛ فراخوانی‌ها: job_dir،
    job.set_state، pipeline.finish، job.dir_rel، project.save، preview_path.
    """
    d = job_dir(job)
    if job.kind == 'render':
        job.set_state('ASSEMBLING', 'مونتاژ: صدا، نوشته‌های فارسی، موسیقی')
        out = pipeline.finish(d, log=job.add_log, reg=reg())
        files = dict(job.files or {})
        files['final.mp4'] = os.path.join(job.dir_rel(), 'final.mp4')
        if out.get('poster'):
            files['poster.jpg'] = os.path.join(job.dir_rel(), os.path.basename(out['poster']))
            job.project.poster = files['poster.jpg']
            job.project.save(update_fields=['poster', 'updated'])
        job.files = files
        job.qc = out['qc']
        job.progress = 1.0
        msg = {'pass': 'تمام شد؛ کنترلِ کیفیت قبول', 'warn': 'تمام شد؛ با هشدارِ کیفیت', 'fail': 'تمام شد ولی کنترلِ کیفیت رد کرد'}
        job.set_state('COMPLETED', msg[out['qc']['result']])
    elif job.kind == 'export' and (job.params or {}).get('preview'):
        pv = job.params['preview']
        src = (job.files or {}).get('scene.glb')
        if not src or not os.path.isfile(data_abs(src)):
            raise RuntimeError('کارگر فایلِ GLB نفرستاد')
        dst = preview_path(pv['kind'], pv['id'], pv['key'])
        shutil.copyfile(data_abs(src), dst + '.tmp')
        os.replace(dst + '.tmp', dst)
        job.progress = 1.0
        job.set_state('COMPLETED', 'پیش‌نمایشِ سه‌بعدیِ «%s» آماده شد (%d KB)' % (pv['id'], os.path.getsize(dst) // 1024))
    elif job.kind == 'thumbnail':
        a = reg().get(job.params['asset_kind'], job.params['asset_id'])
        src = None
        for name, rel in (job.files or {}).items():
            if name.endswith('.png') and src is None:
                src = data_abs(rel)
            if name == 'render.mp4':
                shutil.copyfile(data_abs(rel), os.path.join(a.folder, 'preview.mp4'))
        if src:
            from PIL import Image
            im = Image.open(src).convert('RGB')
            im.thumbnail((480, 480))
            im.save(os.path.join(a.folder, 'thumbnail.jpg'), quality=88)
        job.progress = 1.0
        job.set_state('COMPLETED', 'تصویرِ دارایی ساخته شد')
    else:
        job.progress = 1.0
        job.set_state('COMPLETED', 'خروجی آماده است (%d فایل)' % len(job.files or {}))


def requeue_stale():
    """کارِ کارگری که بیش از ۱۰ دقیقه خبری از او نیست، دوباره به صف برمی‌گردد."""
    n = 0
    for job in Job.objects.filter(owner='worker', worker__isnull=False).exclude(state__in=FINAL):
        w = job.worker
        if w and w.last_seen and (timezone.now() - w.last_seen).total_seconds() > 600:
            job.worker = None
            job.add_log('کارگرِ %s بی‌خبر ماند؛ کار دوباره در صف' % w.name, save=False)
            job.state = 'SCENE_BUILDING'
            job.save()
            n += 1
    return n


def recover_interrupted():
    """بعد از ری‌استارت/قطعیِ هماهنگ‌کننده: کارهای نیمه‌کارهٔ پنل به آخرین گامِ امن برمی‌گردند."""
    back = {'PLANNING': 'PENDING', 'SCENE_BUILDING': 'PLANNED', 'ASSEMBLING': 'QUALITY_CHECK'}
    n = 0
    for job in Job.objects.filter(owner='panel', state__in=list(back)):
        job.add_log('هماهنگ‌کننده دوباره روشن شد؛ «%s» از سر گرفته می‌شود' % job.get_state_display(), save=False)
        job.state = back[job.state]
        job.save()
        n += 1
    return n


_DISPATCH = {'at': 0.0}


def dispatch_to_nodes(min_gap=8.0):
    """سرورِ پردازشِ دارای GPU (عاملِ ۲٫۱۲ به بالا): هر کارِ سه‌بعدیِ منتظر یک کارِ «up3d.render» در صفِ پردازش می‌گیرد؛
    صفِ پردازش کارتِ گرافیک را بین همهٔ کارهای سنگین (Ollama، ComfyUI، صدا، رندرِ ویدیو) یکی‌یکی می‌دهد، کارِ منتظر در صفِ ماندگار می‌ماند
    تا سرور روشن شود، و پس از روشن‌شدن خودش اجرا می‌شود (بی‌هیچ کلیک). کارِ GPU-کلاس همیشه؛ کارِ سبک فقط وقتی که کارتِ سرور بیکار است.
    هر کارِ سه‌بعدی حداکثر یک کارِ فعالِ صفِ پردازش دارد. خروجی: تعدادِ کارِ تازه‌گذاشته‌شده."""
    import time
    if time.time() - _DISPATCH['at'] < min_gap:
        return 0
    _DISPATCH['at'] = time.time()
    try:
        from apps.compute import services as CS
        from apps.compute.models import ComputeJob, ComputeNode
    except Exception:       # noqa: BLE001
        return 0
    nodes = [n for n in ComputeNode.objects.filter(enabled=True) if node_supports(n)]
    if not nodes:
        return 0
    names = {n.name for n in nodes}
    from django.db.models import Q
    waiting = list(Job.objects.filter(owner='worker', cancel_requested=False).exclude(state__in=FINAL)
                   .filter(Q(worker__isnull=True, state='SCENE_BUILDING') | Q(worker__name__in=names)).order_by('created')[:50])
    if not waiting:
        return 0
    live = set()
    for cj in ComputeJob.objects.filter(kind=UP3D_KIND, state__in=[ComputeJob.State.QUEUED, ComputeJob.State.CLAIMED,
                                                                    ComputeJob.State.RUNNING]):
        try:
            live.add(int((cj.payload or {}).get('up3d_job') or 0))
        except (TypeError, ValueError):
            pass
    recent = set()          # a queue job that finished a moment ago and found nothing to claim must not be re-queued in a loop
    since = timezone.now() - timedelta(seconds=90)
    for cj in ComputeJob.objects.filter(kind=UP3D_KIND, state=ComputeJob.State.COMPLETED, finished_at__gte=since):
        try:
            recent.add(int((cj.payload or {}).get('up3d_job') or 0))
        except (TypeError, ValueError):
            pass
    rows = {w.name: w for w in Worker.objects.filter(name__in=names)}
    gpus = gpu_workers()
    idle_gpu = any(not busy(g) for g in gpus)
    n = 0
    for j in waiting:
        if j.pk in live or j.pk in recent:
            continue
        if rows and not any(capable(w, j) for w in rows.values()):
            continue            # the node's worker cannot take it (older engine, or a presenter scene without the MPFB data): not worth a queue job
        mine = bool(j.worker_id and j.worker.name in names)
        if not (mine or gpu_class(j) or idle_gpu):
            continue
        est = int(j.estimate_seconds or 0)
        try:
            cj = CS.enqueue_durable(UP3D_KIND, {'up3d_job': j.pk, 'profile': j.profile, 'kind': j.kind, 'project': j.project_id}, None,
                                    origin='up3d', priority=150, timeout_s=max(3600, min(24 * 3600, est * 3 + 1800)), dedupe=False,
                                    max_attempts=6)
        except Exception as e:      # noqa: BLE001 — صف خطا داد؛ دورِ بعد دوباره
            j.add_log('در صفِ سرورِ پردازش گذاشته نشد: %s' % str(e)[:200])
            continue
        j.add_log('کارِ سه‌بعدی در صفِ سرورِ پردازش گذاشته شد (کارِ %s)؛ با روشن‌بودنِ GPU خودکار اجرا می‌شود' % str(cj.uid)[:8])
        n += 1
    return n


def orchestrate_once():
    """یک دورِ هماهنگ‌کننده: لغوهای در انتظار و کارهای کهنه/آماده را رسیدگی می‌کند؛ برمی‌گرداند
    تعدادِ کارهای انجام‌شده.
    خروجی: مقدارِ did.
    مدل‌ها: Job؛ فراخوانی‌ها: requeue_stale، job.set_state، dispatch_to_nodes،
    traceback.print_exc، process_plan، process_prepare.
    """
    did = 0
    for job in Job.objects.filter(cancel_requested=True, owner='panel').exclude(state__in=FINAL):
        job.set_state('CANCELLED', 'لغو شد')
    # نقشهٔ صحنه (چند ثانیه) پیش از آماده‌سازیِ رندر (صدای هر جمله روی کارتِ گرافیک، چند دقیقه): کاربری که پروژه ساخته پشتِ صدای دیگری نماند
    todo = sorted(Job.objects.filter(owner='panel').exclude(state__in=FINAL).order_by('created')[:5], key=lambda j: j.kind != 'plan')
    for job in todo:
        try:
            if job.kind == 'plan' and job.state == 'PENDING':
                process_plan(job)
            elif job.kind != 'plan' and job.state in ('PENDING', 'PLANNED'):
                process_prepare(job)
            elif job.state == 'QUALITY_CHECK':
                process_finish(job)
            else:
                continue
            did += 1
        except Exception as e:
            job.error = traceback.format_exc()[-4000:]
            job.owner = 'panel'
            job.set_state('FAILED', str(e)[:380])
            did += 1
    requeue_stale()
    try:
        dispatch_to_nodes()
    except Exception:       # noqa: BLE001 — هماهنگ‌کننده نباید بمیرد
        traceback.print_exc()
    return did


# ───────────────────────── تصویرِ دارایی‌ها (با خودِ موتور)

def thumbnail_doc(kind, asset_id):
    """سندِ صحنهٔ کوچکِ ۳ثانیه‌ای برای ساختنِ تامنیلِ پیش‌نمایشِ یک دارایی (kind).
    ورودی: kind، asset_id؛ خروجی: مقدارِ doc.
    فراخوانی‌ها: reg، S.new_scene، repair، r.default، SC.make_screens.
    """
    r = reg()
    doc = S.new_scene('thumb', 3.0, '1:1' if kind != 'motion' else '9:16')
    doc['environment'] = {'id': 'studio_warm', 'params': {'decor': False}}
    doc['lighting'] = {'id': 'soft_beauty', 'params': {}}
    ch = r.default('character').id
    if kind == 'environment':
        doc['environment']['id'] = asset_id
        doc['lighting']['id'] = r.get('environment', asset_id).get('default_lighting', 'soft_beauty')
        doc['actors'] = [{'id': 'host', 'character': ch, 'mark': 'center'}]
        doc['products'] = [{'id': 'p1', 'asset': 'perfume_bottle', 'name': 'NMarketing', 'surface': list(r.get('environment', asset_id)['surfaces'])[0]}]
        doc['shots'] = [{'shot': 'medium', 'start': 0, 'duration': 3, 'subject': 'host', 'move': 'static',
                         'params': {'height': 1.5, 'lens': 35, 'fstop': 4.0}}]
        doc['output']['aspect'] = '4:5'
    elif kind == 'character':
        doc['actors'] = [{'id': 'host', 'character': asset_id, 'mark': 'center'}]
        doc['shots'] = [{'shot': 'medium_close', 'start': 0, 'duration': 3, 'subject': 'host', 'move': 'static'}]
        doc['output']['aspect'] = '4:5'
    elif kind == 'product':
        doc['products'] = [{'id': 'p1', 'asset': asset_id, 'name': 'NMarketing', 'surface': 'table_center',
                            'params': {'brand': 'NMarketing 3D'}}]
        doc['shots'] = [{'shot': 'product_hero', 'start': 0, 'duration': 3, 'subject': 'p1', 'move': 'static'}]
    elif kind in ('lighting', 'shot'):
        # engine 1.3: pickers of the scene editor show a real picture of every light preset and every camera framing
        a = r.get(kind, asset_id)
        if kind == 'lighting':
            stage = 'product' in (a.get('tags') or [])             # the 1.3 product-stage lights (studio, HDRI, golden hour, neon)
            with_actor = not stage                                   # the older presenter lights aim at a face
        else:
            stage = a.get('subject') == 'product' and bool(a.get('min_engine'))
            with_actor = a.get('subject') == 'actor'
        if stage:
            doc['environment'] = {'id': 'stage', 'params': {}}
            doc['lighting'] = {'id': asset_id if kind == 'lighting' else 'studio_softbox', 'params': {}}
            prod = {'phone_front': 'phone_showcase', 'phone_angle': 'phone_showcase', 'logo_front': 'text_3d'}.get(asset_id, 'perfume_bottle')
            pp = {'brand': 'NMarketing 3D'} if prod == 'perfume_bottle' else {}
            if prod == 'phone_showcase':           # a dark phone says nothing: show a sample app screen (the template's mock-up)
                try:
                    from up3d import screens as SC
                    pp['screen_image'] = SC.make_screens('NMarketing 3D', 'تبلیغِ سه‌بعدی', [], count=1)[0]
                except Exception:       # noqa: BLE001 — without the picture the screen stays dark, the thumbnail still renders
                    pass
            doc['products'] = [{'id': 'p1', 'asset': prod, 'name': 'NMarketing', 'surface': 'platform', 'params': pp}]
            shot = asset_id if kind == 'shot' else 'stage_hero'
            doc['shots'] = [{'shot': shot, 'start': 0, 'duration': 3, 'subject': 'p1', 'move': 'static'}]
        elif with_actor:
            if kind == 'lighting':
                doc['lighting'] = {'id': asset_id, 'params': {}}
            doc['actors'] = [{'id': 'host', 'character': ch, 'mark': 'center'}]
            doc['products'] = [{'id': 'p1', 'asset': 'perfume_bottle', 'name': 'NMarketing', 'surface': 'table_right'}]
            shot = asset_id if kind == 'shot' else 'medium'
            doc['shots'] = [{'shot': shot, 'start': 0, 'duration': 3, 'subject': 'host', 'move': 'static'}]
            doc['output']['aspect'] = '4:5'
        else:                                      # a product shot of the older (pre-1.3) kind
            doc['products'] = [{'id': 'p1', 'asset': 'perfume_bottle', 'name': 'NMarketing', 'surface': 'table_center',
                                'params': {'brand': 'NMarketing 3D'}}]
            doc['shots'] = [{'shot': asset_id, 'start': 0, 'duration': 3, 'subject': 'p1', 'move': 'static'}]
    elif kind == 'motion':
        m = r.get('motion', asset_id)
        d = m['duration']['default']
        doc['output']['duration'] = round(d + 1.0, 2)
        doc['actors'] = [{'id': 'host', 'character': ch, 'mark': 'center'}]
        doc['products'] = [{'id': 'p1', 'asset': 'perfume_bottle', 'name': 'NMarketing', 'surface': 'table_right'}]
        acts = []
        t = 0.3
        req = (m.get('product') or {}).get('requires')
        if req == 'in_hand':
            acts.append({'actor': 'host', 'motion': 'pick_up', 'start': 0.1, 'duration': 1.2, 'params': {'product': 'p1'}})
            t = 1.4
            doc['output']['duration'] = round(d + 2.4, 2)
        acts.append({'actor': 'host', 'motion': asset_id, 'start': t, 'duration': d, 'params': {'product': 'p1'}})
        doc['actions'] = acts
        doc['shots'] = [{'shot': 'medium', 'start': 0, 'duration': doc['output']['duration'], 'subject': 'host', 'move': 'static'}]
    doc, _, rep = repair(doc, r)
    return doc


# ───────────────────────── پیش‌نمایشِ سه‌بعدیِ دارایی برای ویرایشگرِ آزاد (GLB ِ سبک، یک بار، با کش)

PREVIEW_KINDS = ('environment', 'product', 'character', 'motion')
PREVIEW_VERSION = 'pv1'         # با تغییرِ روشِ خروجی (export.preview_glb) بالا برود تا کش نو شود
MODEL_EXTS = ('.glb', '.gltf', '.fbx', '.obj', '.bvh')


def preview_key(asset):
    """کلیدِ کَشِ پیش‌نمایشِ دارایی از هشِ ویژگی‌های عمومیِ آن.
    ورودی: asset.
    """
    pub = {k: v for k, v in asset.items() if not k.startswith('_') and k not in ('thumbnail', 'description', 'name')}
    raw = json.dumps(pub, sort_keys=True, ensure_ascii=False, default=str) + PREVIEW_VERSION
    return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]


def preview_path(kind, asset_id, key):
    """مسیرِ فایلِ پیش‌نمایشِ کَش‌شده (cache/previews/<kind>)؛ پوشه را می‌سازد.
    ورودی: kind، asset_id، key؛ خروجی: نتیجهٔ join.
    """
    d = data_abs(os.path.join('cache', 'previews', kind))
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, '%s-%s.glb' % (asset_id, key))


def model_file_of(asset):
    """فایلِ مدلِ خودِ دارایی (بستهٔ کاربر): محیطِ model_file، محصولِ file، شخصِ provider=file — اگر مرورگر بخواند."""
    if asset is None:
        return None
    rel = None
    if asset.kind == 'environment' and asset.get('builder') == 'model_file':
        rel = asset.get('file')
    elif asset.kind == 'product' and asset.get('builder') == 'file':
        rel = asset.get('file')
    elif asset.kind == 'character' and asset.get('provider') == 'file':
        rel = asset.get('path') or asset.get('file')
    elif asset.kind == 'motion' and (asset.get('source') or {}).get('type') == 'clip':
        rel = (asset.get('source') or {}).get('file')      # کلیپِ BVH/FBX ⇐ «آدمکِ خطی» در ویرایشگر
    path = asset.path(rel) if rel else None
    if path and os.path.isfile(path) and os.path.splitext(path)[1].lower() in MODEL_EXTS:
        return path
    return None


def preview_doc(kind, asset_id):
    """سندِ کوچکی که فقط همین دارایی را می‌سازد (export.preview_glb بقیه را بیرون می‌گذارد)."""
    r = reg()
    doc = S.new_scene('preview', 3.0, '1:1')
    doc['meta']['asset_preview'] = {'kind': kind, 'id': asset_id}
    doc['environment'] = {'id': 'studio_warm', 'params': {'decor': False}}
    doc['lighting'] = {'id': 'soft_beauty', 'params': {}}
    if kind == 'environment':
        env = r.get('environment', asset_id)
        doc['environment'] = {'id': asset_id, 'params': {}}
        doc['lighting']['id'] = env.get('default_lighting', 'soft_beauty')
        doc['products'] = [{'id': 'p1', 'asset': 'box_package', 'name': '', 'surface': list(env['surfaces'])[0]}]
        doc['shots'] = [{'shot': 'product_hero', 'start': 0, 'duration': 3, 'subject': 'p1', 'move': 'static'}]
    elif kind == 'product':
        doc['products'] = [{'id': 'p1', 'asset': asset_id, 'name': 'NMarketing', 'surface': 'table_center'}]
        doc['shots'] = [{'shot': 'product_hero', 'start': 0, 'duration': 3, 'subject': 'p1', 'move': 'static'}]
    else:
        doc['actors'] = [{'id': 'host', 'character': asset_id, 'mark': 'center'}]
        doc['shots'] = [{'shot': 'medium', 'start': 0, 'duration': 3, 'subject': 'host', 'move': 'static'}]
    doc, _, rep = repair(doc, r)
    return doc


def _preview_job(kind, asset_id, key):
    """کارِ export ِ تامنیلِ دارایی با همین کلید را پیدا می‌کند؛ نبود ⇒ None.
    ورودی: kind، asset_id، key؛ خروجی: مقدارِ j | None.
    مدل‌ها: Job.
    """
    for j in Job.objects.filter(kind='export', project__title='__thumbnails__').order_by('-created')[:200]:
        pv = (j.params or {}).get('preview') or {}
        if pv.get('kind') == kind and pv.get('id') == asset_id and pv.get('key') == key:
            return j
    return None


def preview_status(kind, asset_id):
    """وضعیتِ پیش‌نمایشِ سه‌بعدیِ یک دارایی برای ویرایشگر:
    file (فایلِ مدلِ خودِ بسته) | ready (GLB ِ ساخته‌شده) | building | failed | none."""
    a = reg().get(kind, asset_id)
    if a is None or kind not in PREVIEW_KINDS:
        return {'state': 'unsupported'}
    base = '/api/v1/up3d/asset-preview/%s/%s/file/' % (kind, asset_id)
    mf = model_file_of(a)
    if mf:
        out = {'state': 'file', 'url': base, 'format': os.path.splitext(mf)[1].lower().lstrip('.'),
               'size': os.path.getsize(mf)}
        if kind == 'environment':
            out['transform'] = {'scale': a.get('scale', 1.0), 'rotation_deg': a.get('rotation_deg', 0.0),
                                'offset': a.get('offset') or [0, 0, 0]}
        if kind == 'character':
            out['height_m'] = a.get('height_m') or 1.72
        return out
    if kind == 'motion':
        return {'state': 'unsupported'}       # حرکتِ رویه‌ای فقط داخلِ Blender ساخته می‌شود
    key = preview_key(a)
    path = preview_path(kind, asset_id, key)
    if os.path.isfile(path):
        return {'state': 'ready', 'url': base + '?k=' + key, 'format': 'glb', 'size': os.path.getsize(path)}
    j = _preview_job(kind, asset_id, key)
    if j and not j.final:
        return {'state': 'building', 'job': j.pk, 'message': j.message}
    if j and j.state in ('FAILED', 'CANCELLED'):
        return {'state': 'failed', 'job': j.pk, 'message': (j.message or j.error or '')[:300]}
    return {'state': 'none'}


def request_preview(kind, asset_id, force=False):
    """اگر پیش‌نمایشِ دارایی آماده یا در حالِ ساخت نیست آن را در صف می‌گذارد؛ وضعِ پیش‌نمایش را برمی‌گرداند.
    ورودی: kind، asset_id، force = False؛ خروجی: مقدارِ st | dict با کلیدهای state/job/message.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: Project، Job؛ فراخوانی‌ها: preview_status، preview_key،
    objects.get_or_create، objects.create، j.add_log، reg.
    """
    st = preview_status(kind, asset_id)
    if st['state'] in ('file', 'ready', 'building', 'unsupported') or (st['state'] == 'failed' and not force):
        return st
    a = reg().get(kind, asset_id)
    key = preview_key(a)
    p, _ = Project.objects.get_or_create(title='__thumbnails__', defaults={'brief': {}})
    j = Job.objects.create(project=p, kind='export', profile='animatic', state='PLANNED',
                           params={'document': preview_doc(kind, asset_id), 'format': 'preview_glb',
                                   'preview': {'kind': kind, 'id': asset_id, 'key': key}})
    j.add_log('پیش‌نمایشِ سه‌بعدیِ «%s» (%s) برای ویرایشگرِ صحنه' % (asset_id, kind))
    return {'state': 'building', 'job': j.pk, 'message': 'در صف'}


def preview_file(kind, asset_id):
    """مسیرِ فایلی که ویرایشگر بار می‌کند (مدلِ بسته یا GLB ِ کش‌شده) یا None."""
    a = reg().get(kind, asset_id)
    if a is None or kind not in PREVIEW_KINDS:
        return None
    mf = model_file_of(a)
    if mf:
        return mf
    path = preview_path(kind, asset_id, preview_key(a))
    return path if os.path.isfile(path) else None


def request_thumbnail(kind, asset_id):
    """کارِ ساختنِ تامنیلِ دارایی را در پروژهٔ «__thumbnails__» می‌سازد و صف می‌کند.
    ورودی: kind، asset_id؛ خروجی: نتیجهٔ create.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: Project، Job؛ فراخوانی‌ها: thumbnail_doc،
    objects.get_or_create، objects.create.
    """
    doc = thumbnail_doc(kind, asset_id)
    p, _ = Project.objects.get_or_create(title='__thumbnails__', defaults={'brief': {}})
    if kind == 'motion':
        params = {'asset_kind': kind, 'asset_id': asset_id, 'mode': 'render', 'document': doc}
        prof = 'animatic'
    else:
        params = {'asset_kind': kind, 'asset_id': asset_id, 'mode': 'still', 'frame': 30, 'document': doc}
        prof = 'preview'
    return Job.objects.create(project=p, kind='thumbnail', profile=prof, params=params, state='PLANNED')
