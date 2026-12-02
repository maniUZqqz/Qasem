# -*- coding: utf-8 -*-
"""APIِ هوشِ مصنوعیِ استودیو: تنظیمات، ساختِ فرانت، دستیارِ مدل،
پیشنهادها (Diff + تأیید/رد/بازگردانی). زیرِ /api/v1/studio/ سوار می‌شود."""
import json

from django.shortcuts import get_object_or_404
from django.urls import reverse
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.projects.helpers import FormData, change_json, page_json, project_json, proposal_json, shared_parts
from apps.projects.models import Page, Project, SharedPart, View
from . import services
from .models import AiProposal, AiSettings
from .providers import AiError, get_provider

PRESETS = [
    # (نام، سرویس، نشانیِ پایه، مدلِ پیشنهادی) — همه با کتابخانهٔ openai
    ('OpenAI', 'openai', 'https://api.openai.com/v1', 'gpt-4o-mini'),
    ('Metis (ایران)', 'openai', 'https://api.metisai.ir/openai/v1', 'gpt-4o-mini'),
    ('OpenRouter', 'openai', 'https://openrouter.ai/api/v1', 'openai/gpt-4o-mini'),
    ('آزمایشی (بی‌اینترنت)', 'mock', '', 'mock'),
]
NOT_READY = 'اول در «تنظیماتِ هوشِ مصنوعی» کلید را بگذار (یا سرویسِ آزمایشی را انتخاب کن).'


def studio_api(*methods):
    """دکوراتورِ ساخت endpoint: `@studio_api('GET','POST')` ⇒ تابع فقط برای کارکنان (IsAdminUser) و با
    همان متدها.
    """
    def deco(fn):
        """تابعِ را با `api_view` و دسترسیِ `IsAdminUser` می‌پوشاند."""
        return api_view(list(methods))(permission_classes([permissions.IsAdminUser])(fn))
    return deco


def _p(slug):
    """پروژهٔ استودیو با slug را برمی‌گرداند (یا ۴۰۴)."""
    return get_object_or_404(Project, slug=slug)


def bad(msg, field=None, code=400):
    """پاسخِ خطای استاندارد: `{error, errors?}` با کدِ وضعیتِ `code` (پیش‌فرض ۴۰۰)."""
    body = {'error': str(msg)}
    if field:
        body['errors'] = {field: str(msg)}
    return Response(body, status=code)


def settings_json(cfg):
    """تنظیماتِ AI را به dict برای JSON تبدیل می‌کند (کلید فقط به‌صورت پوشیده)."""
    return {
        'provider': cfg.provider, 'provider_display': cfg.get_provider_display(),
        'base_url': cfg.base_url, 'model': cfg.model, 'temperature': cfg.temperature,
        'max_tokens': cfg.max_tokens, 'timeout_s': cfg.timeout_s,
        'has_key': bool(cfg.api_key), 'masked_key': cfg.masked_key if cfg.api_key else '',
        'is_ready': cfg.is_ready, 'updated_at': cfg.updated_at.isoformat() if cfg.updated_at else None,
        'route_mode': _legacy_mode(),
    }


def _legacy_mode():
    """نمای قدیمیِ اولویت: qwen_first / metis_only. منبعِ حقیقت: apps.ai.AiPriority (جنگو ادمین + پنل «موتورهای AI»)."""
    from services.ai import routing
    return routing.mode()


def _set_priority_from_mode(mode):
    """حالتِ اجرا (`metis_only` یا غیر) را به اولویتِ مسیریابی (`metis_first` / `local_first`) در
    `AiPriority` می‌نویسد.
    """
    from apps.ai.models import AiPriority
    row = AiPriority.get()
    row.priority = 'metis_first' if mode == 'metis_only' else 'local_first'
    row.save(update_fields=['priority', 'updated_at'])


def _route_json():
    """وضعیتِ مسیریابیِ AI را برمی‌گرداند: حالت، اولویت، وضعیتِ گره و چند لاگِ اخیرِ مسیر."""
    from services.ai import priority, routing
    from .models import AiRouteLog
    state = routing.node_state(priority.CODE)
    rows = [{'task': r.task, 'model': r.model, 'via': r.via, 'fell_back': r.fell_back, 'reason': r.reason, 'seconds': r.seconds, 'at': r.created_at.isoformat()}
            for r in AiRouteLog.objects.order_by('-id')[:12]]
    return {'mode': routing.mode(), 'priority': priority.config().priority, 'node': state, 'recent': rows,
            'claim_timeout': routing.claim_timeout(), 'run_timeout': routing.run_timeout()}


@studio_api('GET', 'POST')
def ai_route(request):
    """نمای قدیمیِ اولویت (اول Qwen = اول لوکال، «فقط Metis» = اول متیس). POST {mode} همان تنظیمِ واحدِ NM را عوض می‌کند
    (apps.ai.AiPriority)؛ تنظیمِ کامل‌تر: /api/v1/ai/priority/."""
    if request.method == 'POST':
        mode = request.data.get('mode')
        if mode not in ('qwen_first', 'metis_only'):
            return bad('این گزینه شناخته نشد.')
        _set_priority_from_mode(mode)
    return Response(_route_json())


@studio_api('POST')
def ai_route_pull(request):
    """مدلِ کدِ سایت‌ساز روی گره نیست ⇒ دانلودش. همان «دانلود مدل» ِ کارتِ اولویتِ هوش مصنوعی (services.ai.model_pull):
    کارِ ollama.pull با درصد و سرعت، ادامه‌پذیر و با اجارهٔ بلند؛ گرهٔ خاموش هم کار را در صف می‌گذارد و وقتی روشن شد شروع می‌شود."""
    from services.ai import model_pull, routing
    model = routing.coder_model()
    try:
        job = model_pull.start_pull(model)
    except model_pull.PullError as exc:
        return bad(str(exc))
    view = model_pull.job_view(job)
    return Response({'ok': True, 'job': str(job.uid), 'pull': view,
                     'message': 'دانلودِ %s در صف گذاشته شد: %s پیشرفتش در ادمین ⇐ موتورهای AI (کارتِ اولویتِ هوش مصنوعی) دیده می‌شود.'
                                % (model, view['text'])}, status=202)


# ──────────────────────────────────────────────── تنظیمات
@studio_api('GET', 'POST', 'PUT')
def ai_settings(request):
    """GET/POST تنظیماتِ AI (فقط کارکنان): خواندن، یا ذخیره با اعتبارسنجیِ فیلدها؛ خطای عددها ⇒ ۴۰۰ فارسی."""
    cfg = AiSettings.get()
    if request.method != 'GET':
        post = FormData(request.data)
        cfg.provider = post.get('provider') or 'mock'
        if cfg.provider not in dict(AiSettings.PROVIDERS):
            cfg.provider = 'mock'
        cfg.base_url = (post.get('base_url') or '').strip()
        key = (post.get('api_key') or '').strip()
        if post.get('clear_key') == 'on':
            cfg.api_key = ''
        elif key:
            cfg.api_key = key                 # خالی = کلیدِ قبلی بماند
        cfg.model = (post.get('model') or 'gpt-4o-mini').strip()
        try:
            cfg.temperature = min(2.0, max(0.0, float(post.get('temperature') or 0.3)))
            cfg.max_tokens = max(256, int(post.get('max_tokens') or 6000))
            cfg.timeout_s = max(10, int(post.get('timeout_s') or 120))
        except ValueError:
            return bad('عددها درست نیستند.')
        if post.get('route_mode') in ('qwen_first', 'metis_only'):
            _set_priority_from_mode(post.get('route_mode'))
        cfg.save()
        d = settings_json(cfg)
        d.update({'ok': True, 'message': 'تنظیماتِ هوشِ مصنوعی ذخیره شد.'})
        return Response(d)
    d = settings_json(cfg)
    d.update({
        'providers': AiSettings.PROVIDERS, 'presets': PRESETS,
        'admin_url': reverse('admin:ai_engine_aisettings_change', args=[cfg.pk]),
    })
    return Response(d)


@studio_api('POST')
def ai_settings_test(request):
    """یک درخواستِ کوچک با تنظیماتِ ذخیره‌شده؛ اگر سرویس اجازه بدهد نامِ مدل‌هایش را هم می‌دهد."""
    cfg = AiSettings.get()
    prov = get_provider(cfg, direct=True)
    try:
        out = prov.ping()
    except AiError as exc:
        return Response({'ok': False, 'message': 'اتصال برقرار نشد: %s' % exc})
    msg = 'اتصال برقرار است — مدلِ «%s» جواب داد: «%s»' % (cfg.model, (out or '').strip()[:80])
    names = prov.list_models(25)
    if names:
        msg += ' · مدل‌هایی که این سرویس اعلام می‌کند: ' + '، '.join(names)
    return Response({'ok': True, 'message': msg, 'models': names or []})


def _design(post):
    """سبکِ طراحی و قطعه‌های سنجاق‌شدهٔ کاربر ⇒ {'style', 'components'} یا None. هر چیزِ ناشناخته دور ریخته می‌شود."""
    from apps.projects.builder import components, styles
    style = (post.get('style') or '').strip()
    style = style if style in styles.STYLES else ''
    keys = [k for k in post.getlist('components') if k in components.COMPONENTS][:5]
    from apps.projects.builder import c21st
    refs = c21st.valid_ids(post.getlist('refs21'))          # الهام از کاتالوگِ 21st.dev (حداکثر ۳؛ شناسهٔ ناشناخته دور ریخته می‌شود)
    out = {'style': style, 'components': keys}
    if refs:
        out['refs21'] = refs
    return out if (style or keys or refs) else None


@studio_api('POST')
def ai_retry(request, slug, pk):
    """پیشنهادی که چون AI در دسترس نبود در صف مانده، همین حالا دوباره اجرا شود."""
    from . import parking
    prop = get_object_or_404(AiProposal, pk=pk, project__slug=slug)
    if not parking.resume_now(prop.pk):
        return bad('این پیشنهاد در صفِ انتظار نیست (یا صفحهٔ مربوطش پاک شده). درخواست را دوباره بفرست.')
    prop.refresh_from_db()
    return Response({'ok': True, 'proposal': proposal_json(prop)})


@studio_api('GET')
def design_options(request):
    """سبک‌ها و قطعه‌های قابلِ انتخاب برای «حالتِ AI» (فرمِ ساختِ فرانت و ویرایشِ صفحهٔ کدی)."""
    from apps.projects.builder import ai_context
    return Response(ai_context.options_json())


# ──────────────────────────────────────────────── خانهٔ AI هر پروژه
@studio_api('GET', 'POST')
def ai_home(request, slug):
    """ساختِ فرانتِ کاملِ پروژه با AI (فقط پروژه‌های ساخته‌شدهٔ استودیو) یا خواندنِ وضعیتِ آن؛ بدونِ
    توضیحِ فروشگاه/آماده‌نبودنِ AI ⇒ ۴۰۰.
    """
    p = _p(slug)
    cfg = AiSettings.get()
    if request.method == 'POST':
        if not cfg.is_ready:
            return bad(NOT_READY)
        post = FormData(request.data)
        act = post.get('act')
        if act == 'frontend':
            if p.is_imported:
                return bad('ساختِ فرانتِ کامل مالِ پروژه‌های ساختهٔ استودیوست؛ در پروژهٔ واردشده هر قالب را جدا ویرایش کن.')
            brief = (post.get('brief') or p.description or '').strip()
            if not brief:
                return bad('توضیحِ فروشگاه لازم است.', 'brief')
            ids = [int(x) for x in post.getlist('pages') if x.isdigit()] or None
            prop = services.generate_frontend(p, brief, include_shell=post.get('shell') == 'on', page_ids=ids,
                                              include_samples=post.get('samples') == 'on', design=_design(post))
            return Response({'ok': True, 'proposal': proposal_json(prop)}, status=201)
        if act == 'models':
            desc = (post.get('description') or '').strip()
            if not desc:
                return bad('توضیح بده چه مدل‌هایی می‌خواهی.', 'description')
            prop = services.suggest_models(p, desc)
            return Response({'ok': True, 'proposal': proposal_json(prop)}, status=201)
        return bad('کارِ ناشناخته.')
    for prop in p.ai_proposals.filter(status='running'):
        services.mark_stale(prop)
    return Response({
        'project': project_json(p),
        'cfg': {'provider': cfg.provider, 'provider_display': cfg.get_provider_display(),
                'model': cfg.model, 'is_ready': cfg.is_ready},
        'pages': [page_json(pg) for pg in p.pages.exclude(kind='imported')],
        'proposals': [proposal_json(x) for x in p.ai_proposals.all()[:40]],
    })


def _instruction(request):
    """دستورِ متنیِ ویرایش را از درخواست می‌گیرد؛ خروجی `(post, دستور, خطا)` — خطا اگر دستور خالی یا AI
    آماده نباشد.
    """
    post = FormData(request.data)
    instr = (post.get('instruction') or '').strip()
    if not instr:
        return post, None, bad('بگو چه تغییری می‌خواهی.', 'instruction')
    if not AiSettings.get().is_ready:
        return post, None, bad(NOT_READY)
    return post, instr, None


@studio_api('POST')
def ai_edit_page(request, slug, pk):
    """POST: با دستورِ کاربر یک «پیشنهادِ تغییر» برای یک صفحه می‌سازد (کارِ پس‌زمینه) و ۲۰۱ با خلاصهٔ
    پیشنهاد برمی‌گرداند.
    """
    p = _p(slug)
    page = get_object_or_404(Page, pk=pk, project=p)
    post, instr, err = _instruction(request)
    if err:
        return err
    prop = services.edit_page(page, instr, section=(post.get('section') or '').strip() or None, design=_design(post))
    return Response({'ok': True, 'proposal': proposal_json(prop)}, status=201)


@studio_api('POST')
def ai_edit_shared(request, slug, kind):
    """POST: پیشنهادِ تغییر برای بخشِ مشترکِ سایت (سربرگ/پاورقی/CSS) با نوعِ `kind`."""
    p = _p(slug)
    if kind not in dict(SharedPart.KIND):
        return bad('بخشِ ناشناخته.')
    _post, instr, err = _instruction(request)
    if err:
        return err
    prop = services.edit_shared(p, kind, instr)
    return Response({'ok': True, 'proposal': proposal_json(prop)}, status=201)


@studio_api('POST')
def ai_edit_view(request, slug, pk):
    """POST: پیشنهادِ تغییر برای قالبِ یک View در برنامهٔ ساخته‌شده."""
    p = _p(slug)
    view = get_object_or_404(View, pk=pk, app__project=p)
    _post, instr, err = _instruction(request)
    if err:
        return err
    prop = services.edit_view(view, instr)
    return Response({'ok': True, 'proposal': proposal_json(prop)}, status=201)


# ──────────────────────────────────────────────── پیشنهاد: Diff و تصمیم
def _proposal_payload(p, prop):
    """پاسخِ کاملِ یک پیشنهاد: تغییرها با Diff، پیش‌نمایش/نمونه‌ها و وضعیتِ اعمال/بازگردانی."""
    changes = list(prop.changes.select_related('page', 'view'))
    spec, samples = None, {}
    for ch in changes:
        if ch.target == 'model_spec':
            try:
                spec = json.loads(ch.new_content)
            except ValueError:
                spec = []
        if ch.target == 'sample_data':
            try:
                samples = json.loads(ch.new_content)
            except ValueError:
                samples = {}
    return {
        'project': project_json(p), 'proposal': proposal_json(prop),
        'changes': [change_json(ch) for ch in changes], 'spec': spec, 'samples': samples,
        'shared': shared_parts(p),
    }


@studio_api('GET')
def ai_proposal(request, slug, pk):
    """GET جزئیاتِ یک پیشنهاد (و علامت‌زدنِ کهنه‌شدنش اگر محتوا بعداً عوض شده)."""
    p = _p(slug)
    prop = services.mark_stale(get_object_or_404(AiProposal, pk=pk, project=p))
    return Response(_proposal_payload(p, prop))


@studio_api('GET')
def ai_proposal_status(request, slug, pk):
    """برای تازه‌شدنِ خودکارِ صفحهٔ پیشنهاد."""
    p = _p(slug)
    prop = services.mark_stale(get_object_or_404(AiProposal, pk=pk, project=p))
    return Response({'status': prop.status, 'calls': prop.calls, 'changes': prop.changes.count()})


@studio_api('POST')
def ai_apply(request, slug, pk):
    """POST: تغییرهای انتخاب‌شدهٔ (`change` ids) یک پیشنهاد را اعمال می‌کند؛ نتیجه و پیام برمی‌گردد."""
    p = _p(slug)
    prop = get_object_or_404(AiProposal, pk=pk, project=p)
    ids = [int(x) for x in FormData(request.data).getlist('change') if x.isdigit()]
    ok, msg = services.apply_proposal(prop, ids or None)
    prop.refresh_from_db()
    d = _proposal_payload(p, prop)
    d.update({'ok': ok, 'message': msg})
    return Response(d)


@studio_api('POST')
def ai_reject(request, slug, pk):
    """POST: پیشنهاد را رد می‌کند؛ هیچ چیز تغییر نمی‌کند."""
    p = _p(slug)
    prop = get_object_or_404(AiProposal, pk=pk, project=p)
    services.reject_proposal(prop)
    return Response({'ok': True, 'proposal': proposal_json(prop), 'message': 'پیشنهاد رد شد؛ هیچ‌چیز تغییر نکرد.'})


@studio_api('POST')
def ai_revert(request, slug, pk):
    """POST: پیشنهادِ اعمال‌شده را به حالتِ پیش از آن برمی‌گرداند."""
    p = _p(slug)
    prop = get_object_or_404(AiProposal, pk=pk, project=p)
    ok, msg = services.revert_proposal(prop)
    prop.refresh_from_db()
    d = _proposal_payload(p, prop)
    d.update({'ok': ok, 'message': msg})
    return Response(d)
