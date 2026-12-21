"""سخت‌سازیِ تولیدِ صفِ پردازش (۱۴۰۵/۰۹/۲۹، عاملِ ۲٫۴۶) — قاعده‌های عمومی برای همهٔ گره‌های همهٔ مشتری‌ها (بی شمارهٔ گرهٔ خاص).

«قطعِ برق و همه‌چیز»: کارِ مشتری نباید به‌خاطرِ مشکلِ خودِ سرورِ پردازش بسوزد یا پشتِ گرهٔ خاموش بماند.

۱) «گره آماده نیست» (`note_not_ready`): عاملِ ۲٫۴۶ وقتی سرویس بالا نمی‌آید / مدل نیست یا در حالِ دانلود است کار را با
   meta.node_not_ready پس می‌دهد ⇒ تلاش حساب نمی‌شود، پیامِ انتظارِ فارسی (why_fa) روی کار می‌نشیند و همین کار تا wait_s ثانیه به
   همان گره داده نمی‌شود (`not_ready_here`)؛ گرهٔ توانای دیگر می‌تواند همان لحظه بگیردش. سقف: NM_COMPUTE_MAX_NOT_READY (پیش‌فرض ۲۰)
   بار؛ بعد از آن مثلِ خطای عادی تلاش حساب می‌شود تا حلقهٔ بی‌پایان نشود.
۲) «این نوع فعلاً روی این گره نه» (`env_blocked`): عامل در heartbeat می‌گوید caps.env_blocked = {kind: {until, why}}.
۳) «مدلِ متن روی همین گره هست؟» (`ollama_blocked`): کارِ ollama.generate/chat فقط به گره‌ای می‌رسد که مدلِ خواسته‌شده یا (عاملِ
   ۲٫۴۶ به بالا، caps.ollama_model_choice) یکی از payload.model_alternatives را دارد. فهرستِ نامعلوم ⇒ مثلِ قبل (مسدود نمی‌شود).
۴) «سنجاق به گرهٔ خاموش» (`release_pins`): آزمونِ خودکارِ سنجاق‌شده به گره‌ای که بیش از NM_COMPUTE_SELFTEST_OFFLINE_MIN (۶۰)
   دقیقه خاموش است با یادداشتِ فارسی لغو می‌شود؛ کارِ واقعیِ سنجاق‌شده بعد از NM_COMPUTE_PIN_FALLBACK_MIN (۳۰) دقیقه انتظار، اگر
   گرهٔ خواسته‌شده خاموش است یا نمی‌تواند آن را بگیرد، به هر گرهٔ توانای دیگر سپرده می‌شود (سنجاقِ دستورِ خودِ گره node.* و
   صدای ساخته‌شده روی همان گره دست نمی‌خورد؛ همین‌طور دانلود/نصب/سنجشِ مدل روی همان گره مثلِ ollama.pull، کارِ زمان‌بندی‌شده‌ای که
   not_before اش نرسیده، و node_wanted ای که نامِ هیچ گره‌ای نیست — نگه‌داشتنِ عمدی مثلِ «~translating» ِ ویرایشِ عکس).
۵) «عاملِ ری‌استارت‌شده» (`requeue_restarted`): heartbeat ِ کامل زمانِ شروعِ فرایندِ عامل (caps.started_at) را دارد؛ وقتی این عدد
   عوض شد (api._after_restart) کاری که پیش از همان لحظه (با ساعتِ سایت) به همین گره سپرده شده بود با کشته‌شدن/به‌روزرسانیِ عامل از
   دست رفته ⇒ همان لحظه بی‌شمارشِ تلاش به صف برمی‌گردد (نه ۱۰ دقیقه بعد با تلاشِ سوخته)؛ اگر خروجی‌اش در صندوقِ عامل مانده باشد
   adopt_orphan آن را همچنان می‌پذیرد.
۶) «دیسکِ سایت پر است» (`requeue_for_site_disk`، ۱۴۰۵/۰۹/۳۰): وقتی نتیجهٔ کارِ تمام‌شده به‌خاطرِ کمیِ جای دیسکِ سایت پذیرفته
   نمی‌شود (transfer.upload_refusal با ۵۰۷) کار نمی‌سوزد: بی‌شمارشِ تلاش با پیامِ انتظارِ فارسی به صف برمی‌گردد، result.site_disk
   {need, count, since, node} می‌گیرد و تا وقتی جای خالی کمتر از need است به هیچ گره‌ای داده نمی‌شود (`site_disk_blocked`) و
   سنجاقش هم آزاد نمی‌شود. صندوقِ خروجیِ عامل همان نتیجه را بعداً می‌فرستد (adopt_orphan). سقف: NM_COMPUTE_SITE_DISK_MAX_REQUEUE
   (پیش‌فرض ۲۰) بار؛ بعد مثلِ قبل ناموفق.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone as dt_tz  # noqa: F401

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .dbretry import retry_on_lock
from .models import ComputeJob, ComputeNode

logger = logging.getLogger(__name__)

MAX_NOT_READY = int(getattr(settings, "NM_COMPUTE_MAX_NOT_READY", 20))
PIN_FALLBACK_S = int(getattr(settings, "NM_COMPUTE_PIN_FALLBACK_MIN", 30)) * 60
SELFTEST_OFFLINE_S = int(getattr(settings, "NM_COMPUTE_SELFTEST_OFFLINE_MIN", 60)) * 60
#: سنجاق‌هایی که هرگز آزاد نمی‌شوند: دستورِ خودِ گره، و کلونِ صدا (صدای ساخته‌شده فقط روی همان گره است)
STRICT_PIN_PREFIXES = ("node.", "voice.clone", "ollama.pull")
#: پسوندهای نوعِ کاری که ذاتاً مالِ همان گره است (دانلود/نصب/سنجشِ روی خودِ آن کامپیوتر) ⇒ سنجاقش هرگز آزاد نمی‌شود
STRICT_PIN_SUFFIXES = (".pull", ".install", ".download", ".bench", ".models")
OLLAMA_KINDS = ("ollama.generate", "ollama.chat")
#: کارِ گرفته‌شده در همین چند ثانیهٔ آخر (پیش از رسیدنِ heartbeat) دست نمی‌خورد
RESTART_SLACK_S = 3


# ───────────────────────────── ۱) گره آماده نیست

def not_ready_here(node: ComputeNode, job: ComputeJob, now=None) -> bool:
    """همین کار تازه از همین گره «آماده نیستم» گرفته و هنوز وقتش نشده ⇒ True (به این گره داده نشود).
    ورودی: node، job، now؛ خروجی: bool.
    """
    nr = (job.result or {}).get("not_ready") or {}
    if not isinstance(nr, dict) or nr.get("node") != node.name:
        return False
    try:
        until = datetime.fromisoformat(str(nr.get("until")))
    except (TypeError, ValueError):
        return False
    if until.tzinfo is None:
        until = until.replace(tzinfo=dt_tz.utc)
    return (now or timezone.now()) < until


def note_not_ready(job: ComputeJob, node: ComputeNode, meta: dict, now) -> bool:
    """پایانِ «گره آماده نیست» را بی‌شمارشِ تلاش به صف برمی‌گرداند (فیلدهای job را درجا عوض می‌کند؛ ذخیره با فراخواننده).

    ورودی: job (تازه از دیتابیس)، node، meta (از عامل: why_fa، wait_s)، now؛
    خروجی: True اگر به صف برگشت؛ False اگر سقفِ MAX_NOT_READY گذشته (فراخواننده مثلِ خطای عادی رفتار کند).
    """
    result = dict(job.result or {})
    prev = result.get("not_ready") if isinstance(result.get("not_ready"), dict) else {}
    count = int(prev.get("count") or 0) + 1
    if count > MAX_NOT_READY:
        return False
    try:
        wait_s = max(30, min(int(meta.get("wait_s") or 600), 6 * 3600))
    except (TypeError, ValueError):
        wait_s = 600
    why = str(meta.get("why_fa") or "").strip() or f"سرورِ پردازشِ «{node.name}» برای این کار آماده نبود؛ کار بی‌شمارشِ تلاش به صف برگشت"
    result["not_ready"] = {"node": node.name, "until": (now + timedelta(seconds=wait_s)).isoformat(), "count": count, "why": why[:300]}
    job.result = result
    if job.attempts > 0:
        job.attempts -= 1                      # claim() یکی اضافه کرده بود؛ آماده‌نبودنِ گره تقصیرِ کار نیست
    job.state = ComputeJob.State.QUEUED
    job.node = None
    job.claimed_at = None
    job.queued_at = now
    job.progress = 0.0
    job.last_node_name = node.name
    job.message = why[:300]
    return True


# ───────────────────────────── ۲) نوعِ بسته روی گره

def env_blocked(node: ComputeNode, job: ComputeJob, now=None) -> bool:
    """عاملِ گره گفته این نوعِ کار فعلاً این‌جا نه (caps.env_blocked[kind].until هنوز نگذشته) ⇒ True.
    ورودی: node، job، now؛ خروجی: bool.
    """
    blocked = (node.capabilities or {}).get("env_blocked")
    if not isinstance(blocked, dict):
        return False
    row = blocked.get(job.kind)
    if not isinstance(row, dict):
        return False
    try:
        until = float(row.get("until") or 0)
    except (TypeError, ValueError):
        return False
    return (now or timezone.now()).timestamp() < until


# ───────────────────────────── ۳) مدلِ متن روی همین گره

def norm_model(name) -> str:
    """نامِ مدل برای مقایسه (حروفِ کوچک، بی «:latest»). ورودی: هر چیز؛ خروجی: str."""
    n = str(name or "").strip().lower()
    return n[:-7] if n.endswith(":latest") else n


def ollama_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """کارِ متن/بینایی ِ Ollama که مدلش (یا هیچ جایگزینش) روی این گره نیست ⇒ True. فهرستِ مدل‌های گره نامعلوم ⇒ False.
    ورودی: node، job؛ خروجی: bool.
    """
    if job.kind not in OLLAMA_KINDS:
        return False
    p = job.payload or {}
    wanted = norm_model(p.get("model"))
    if not wanted:
        return False
    caps = node.capabilities or {}
    names = caps.get("ollama_models")
    if not isinstance(names, list) or not names:
        return False
    have = {norm_model(m) for m in names}
    if wanted in have:
        return False
    alts = p.get("model_alternatives")
    if caps.get("ollama_model_choice") and isinstance(alts, list):
        return not any(norm_model(a) in have for a in alts)
    return True


def model_alternatives(model: str, has_images: bool = False) -> list[str]:
    """جایگزین‌های مناسبِ یک مدلِ لوکال (اول خودش): زنجیرهٔ همان نوعِ کار از services.ai.model_catalog.CHAINS — با تصویر فقط
    زنجیرهٔ بینایی، وگرنه اولین زنجیره‌ای (متن، پژوهش، کد) که مدل در آن هست. مدلِ بیرون از زنجیره‌ها ⇒ فقط خودش.
    ورودی: model، has_images؛ خروجی: list[str].
    """
    try:
        from services.ai import model_catalog
        from services.ai.priority import CODE, RESEARCH, TEXT, VISION
    except Exception:  # noqa: BLE001 — بی کاتالوگ: فقط خودِ مدل
        return [model] if model else []
    order = (VISION,) if has_images else (TEXT, RESEARCH, CODE)
    for kind in order:
        chain = list(model_catalog.CHAINS.get(kind, []))
        if any(norm_model(c) == norm_model(model) for c in chain):
            return model_catalog.chain_for(kind, model)
    return [model] if model else []


# ───────────────────────────── ۴) سنجاق به گرهٔ خاموش

def _pin_strict(job: ComputeJob) -> bool:
    """سنجاقی که نباید آزاد شود: node.*، کلونِ صدا، دانلود/نصب/سنجشِ مدل روی همان گره (ollama.pull، *.pull/.install/.download/
    .bench، payload.bench)، گفتارِ صدای ساخته‌شدهٔ کیت (payload.voice) یا payload.pin_strict. ورودی: job؛ خروجی: bool."""
    p = job.payload or {}
    if job.kind.startswith(STRICT_PIN_PREFIXES) or job.kind.endswith(STRICT_PIN_SUFFIXES) or p.get("pin_strict") or p.get("bench"):
        return True
    return job.kind == "voice.tts" and bool(p.get("voice")) and str(p.get("engine") or "").lower() not in ("moss", "moss-fa", "moss-tts")


def _is_selftest(job: ComputeJob) -> bool:
    """آزمونِ خودکار؟ (origin سیستمی یا نوعِ selftest.*)."""
    from .services import is_system_origin

    return is_system_origin(job.origin) or job.kind.startswith("selftest.")


def release_pins(now=None) -> dict:
    """سنجاق‌های گیرکرده را باز می‌کند (هر دقیقه از expire_overdue): آزمونِ گرهٔ خاموش ⇒ لغو؛ کارِ واقعی ⇒ هر گرهٔ توانا.
    ورودی: now؛ خروجی: {"cancelled": n, "released": n}. اثر: نوشتن در دیتابیس (هر ردیف جدا).
    """
    from .services import job_blocked

    now = now or timezone.now()
    out = {"cancelled": 0, "released": 0}
    rows = list(ComputeJob.objects.filter(state=ComputeJob.State.QUEUED, node__isnull=True).exclude(node_wanted="")[:300])
    if not rows:
        return out
    nodes = {n.name: n for n in ComputeNode.objects.filter(name__in={j.node_wanted for j in rows})}
    for job in rows:
        node = nodes.get(job.node_wanted)
        if node is None:
            # نامی که گره نیست = نگه‌داشتنِ عمدی (مثلاً «~translating» ِ ویرایشِ عکس) یا گرهٔ حذف‌شده ⇒ دست نمی‌خورد (انقضای عادی می‌ماند)
            continue
        if job.not_before and job.not_before > now:
            continue                               # زمان‌بندی‌شده و هنوز وقتش نرسیده (دانلودِ شبانه): منتظرِ همان گره می‌ماند
        offline_s = None
        if not node.enabled:
            offline_s = 10 ** 9
        elif not node.online:
            offline_s = (now - node.last_seen).total_seconds() if node.last_seen else 10 ** 9
        waited = (now - (job.queued_at or job.created_at)).total_seconds()
        if _is_selftest(job):
            if offline_s is not None and offline_s >= SELFTEST_OFFLINE_S and waited >= 60:
                out["cancelled"] += _cancel_selftest(job.pk, job.node_wanted, now)
            continue
        if site_disk_waiting(job):
            continue                               # ۶) منتظرِ جای دیسکِ سایت است، نه منتظرِ گره: سنجاق دست نمی‌خورد
        if _pin_strict(job) or waited < PIN_FALLBACK_S:
            continue
        stuck = offline_s is not None and offline_s >= PIN_FALLBACK_S
        if not stuck and node.online:
            try:
                stuck = job_blocked(node, job)
            except Exception:  # noqa: BLE001
                stuck = False
        if stuck:
            out["released"] += _release_one(job.pk, job.node_wanted, now)
    return out


@retry_on_lock
def _cancel_selftest(pk, who, now) -> int:
    """یک آزمونِ خودکارِ سنجاق‌شده به گرهٔ خاموش را با یادداشتِ فارسی لغو می‌کند. خروجی: ۱/۰."""
    text = f"سرورِ پردازشِ «{who}» خاموش است؛ این آزمونِ خودکار لغو شد (بعد از روشن شدنِ سرور دوباره ساخته می‌شود)"
    return ComputeJob.objects.filter(pk=pk, state=ComputeJob.State.QUEUED, node__isnull=True).update(
        state=ComputeJob.State.CANCELLED, finished_at=now, message=text[:300], error=text)


@retry_on_lock
def _release_one(pk, who, now) -> int:
    """سنجاقِ یک کارِ واقعی را برمی‌دارد (هر گرهٔ توانا بگیردش) و دلیل را روی کار می‌نویسد. خروجی: ۱/۰."""
    text = f"سرورِ پردازشِ «{who}» در دسترس نبود یا نمی‌توانست این کار را بگیرد؛ کار به هر سرورِ توانای دیگر سپرده شد"
    return ComputeJob.objects.filter(pk=pk, state=ComputeJob.State.QUEUED, node__isnull=True, node_wanted=who).update(
        node_wanted="", message=text[:300])


# ───────────────────────────── ۵) عاملِ ری‌استارت‌شده

def requeue_restarted(node: ComputeNode, now=None) -> int:
    """عاملِ گره تازه راه افتاده (started_at عوض شد): کارهای CLAIMED/RUNNING ِ این گره که پیش از همین لحظه (ساعتِ سایت) گرفته شده
    بودند مالِ فرایندِ قبلی‌اند ⇒ بی‌شمارشِ تلاش به صف برمی‌گردند.
    ورودی: node، now (برای آزمون)؛ خروجی: شمارِ کارهای برگشته.
    """
    cutoff = (now or timezone.now()) - timedelta(seconds=RESTART_SLACK_S)
    pks = list(ComputeJob.objects.filter(node=node, state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING],
                                         claimed_at__lt=cutoff).values_list("pk", flat=True)[:50])
    n = 0
    for pk in pks:
        n += _requeue_restarted_one(pk, node, cutoff)
    if n:
        logger.warning("compute: %s restarted; %d job(s) back in the queue without an attempt", node.name, n)
    return n


@retry_on_lock
def _requeue_restarted_one(pk, node: ComputeNode, cutoff) -> int:
    """یک کارِ گمشده با ری‌استارتِ عامل را به صف برمی‌گرداند (لغوخواسته ⇒ لغو). سقفِ MAX_LOST_FREE ِ services رعایت می‌شود."""
    from .services import MAX_LOST_FREE

    now = timezone.now()
    with transaction.atomic():
        fresh = ComputeJob.objects.select_for_update().get(pk=pk)
        if fresh.node_id != node.pk or fresh.state not in (ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING) \
                or not fresh.claimed_at or fresh.claimed_at >= cutoff:
            return 0
        if fresh.cancel_requested:
            fresh.state = ComputeJob.State.CANCELLED
            fresh.node = None
            fresh.finished_at = now
            fresh.message = "لغو شد"
            fresh.save()
            return 1
        fresh.lost_count += 1
        if fresh.lost_count <= MAX_LOST_FREE and fresh.attempts > 0:
            fresh.attempts -= 1
        if fresh.attempts >= fresh.max_attempts:
            fresh.state = ComputeJob.State.FAILED
            fresh.error = f"عاملِ سرورِ پردازشِ «{node.name}» وسطِ این کار بارها از کار افتاد و تلاش‌ها تمام شد."
            fresh.finished_at = now
            fresh.message = "ناموفق"
        else:
            fresh.state = ComputeJob.State.QUEUED
            fresh.node = None
            fresh.claimed_at = None
            fresh.queued_at = now
            fresh.progress = 0.0
            fresh.last_node_name = node.name
            fresh.message = (f"عاملِ سرورِ پردازشِ «{node.name}» دوباره راه افتاد؛ کار بی‌شمارشِ تلاش به صف برگشت")[:300]
        fresh.save()
    return 1



# ───────────────────────────── ۶) دیسکِ پرِ سایت (۱۴۰۵/۰۹/۳۰)

SITE_DISK_MAX = int(getattr(settings, "NM_COMPUTE_SITE_DISK_MAX_REQUEUE", 20))
#: جای خالیِ دیسک چند ثانیه نگه داشته می‌شود تا claim برای هر کار statvfs نزند
FREE_CACHE_S = 5
_FREE_CACHE = {"at": 0.0, "free": None}


def site_free_bytes():
    """جای خالیِ دیسکِ دادهٔ سایت (بایت) با حافظهٔ FREE_CACHE_S ثانیه‌ای؛ خطا ⇒ None. ورودی: ندارد؛ خروجی: int | None."""
    import time

    from . import transfer

    now = time.monotonic()
    if _FREE_CACHE["free"] is not None and now - _FREE_CACHE["at"] < FREE_CACHE_S:
        return _FREE_CACHE["free"]
    try:
        free = int(transfer.free_bytes())
    except (OSError, TypeError, ValueError):
        return None
    _FREE_CACHE.update(at=now, free=free)
    return free


def reset_free_cache() -> None:
    """حافظهٔ جای خالی را پاک می‌کند (آزمون‌ها و پس از پاک‌سازیِ دیسک). ورودی/خروجی: ندارد."""
    _FREE_CACHE.update(at=0.0, free=None)


def site_disk_need(job: ComputeJob):
    """بایتی که این کار برای ذخیرهٔ نتیجه‌اش لازم دارد (فایل + ذخیرهٔ سایت) اگر پیش‌تر به‌خاطرِ دیسکِ پر برگشته، وگرنه None.
    ورودی: job؛ خروجی: int | None."""
    sd = (job.result or {}).get("site_disk") if isinstance(job.result, dict) else None
    if not isinstance(sd, dict):
        return None
    try:
        return int(sd.get("need") or 0) or None
    except (TypeError, ValueError):
        return None


def site_disk_waiting(job: ComputeJob) -> bool:
    """کار به‌خاطرِ دیسکِ پرِ سایت برگشته و هنوز جای کافی نیست ⇒ True. جای خالیِ نامعلوم ⇒ False (کار نگه داشته نمی‌شود).
    ورودی: job؛ خروجی: bool."""
    need = site_disk_need(job)
    if not need:
        return False
    free = site_free_bytes()
    return free is not None and free < need


def site_disk_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """برای services.job_blocked: این کار فعلاً به هیچ گره‌ای داده نشود (نتیجه‌اش جا نمی‌شود). ورودی: node، job؛ خروجی: bool."""
    return site_disk_waiting(job)


def note_site_disk(job: ComputeJob, node: ComputeNode, why: str, need: int, now) -> bool:
    """کارِ گره را به‌خاطرِ دیسکِ پرِ سایت بی‌شمارشِ تلاش به صف برمی‌گرداند (فیلدهای job درجا؛ ذخیره با فراخواننده).
    ورودی: job، node، why (پیامِ انتظارِ فارسی)، need (بایتِ لازم)، now؛ خروجی: False اگر سقفِ SITE_DISK_MAX گذشته."""
    result = dict(job.result or {}) if isinstance(job.result, dict) else {}
    prev = result.get("site_disk") if isinstance(result.get("site_disk"), dict) else {}
    count = int(prev.get("count") or 0) + 1
    if count > SITE_DISK_MAX:
        return False
    result["site_disk"] = {"need": int(need), "count": count, "since": prev.get("since") or now.isoformat(),
                           "node": node.name, "why": str(why)[:300]}
    job.result = result
    if job.attempts > 0:
        job.attempts -= 1                      # claim() یکی اضافه کرده بود؛ دیسکِ سایت تقصیرِ کار نیست
    job.state = ComputeJob.State.QUEUED
    job.node = None
    job.claimed_at = None
    job.queued_at = now
    job.progress = 0.0
    job.last_node_name = node.name             # همان گره نتیجه را در صندوقِ خروجی دارد ⇒ adopt_orphan بعداً می‌پذیرد
    job.message = str(why)[:300]
    return True


@retry_on_lock
def requeue_for_site_disk(pk, node: ComputeNode, need: int, why: str) -> bool:
    """کارِ pk (که همین گره دارد آپلودش می‌کند) را به‌خاطرِ دیسکِ پرِ سایت به صف برمی‌گرداند — اتمی.
    ورودی: pk، node، need (بایتِ لازم)، why؛ خروجی: True اگر برگشت؛ False (لغوخواسته، مالِ گرهٔ دیگر، یا سقف) ⇒ فراخواننده مثلِ
    قبل ناموفقش کند. اثر: نوشتن در دیتابیس."""
    now = timezone.now()
    with transaction.atomic():
        fresh = ComputeJob.objects.select_for_update().get(pk=pk)
        if fresh.node_id != node.pk or fresh.state not in (ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING) \
                or fresh.cancel_requested:
            return False
        if not note_site_disk(fresh, node, why, need, now):
            return False
        fresh.save()
    reset_free_cache()
    logger.warning("compute: %s waits in the queue for site disk space (needs %d MB free); no attempt charged",
                   fresh.uid, need >> 20)
    return True
