"""منطقِ صفِ پردازش: ثبتِ کار، انتظار برای نتیجه، گرفتنِ کار توسطِ گره، خروجی و پایان."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: ComputeError، ComputeUnavailable، ComputeTimeout، ComputeFailed، ComputeCancelled، NodeWaiting،
# is_system_origin، system_origin_q، is_background_origin، background_origin_q، is_unowned، demand_excluded_q،
# data_root، job_root و 34 مورد دیگر
# وابسته به: compute.autopilot، compute.dbretry، compute.models، compute.park، compute.sched
# توسط: brandchar.ai_render، compute.admin، compute.api، compute.auto_models، compute.autopilot، compute.commands،
# compute.deferred و 51 مورد دیگر
# آزمون‌ها: ai.tests_models، ai.tests_routing، ai_engine.tests_routing، brandchar.tests_api و 52 مورد دیگر
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import time
import uuid
import zipfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from . import packing
from .dbretry import call_with_retry, is_lock_error, retry_on_lock
from .models import ComputeJob, ComputeNode, capability_for

logger = logging.getLogger(__name__)


class ComputeError(Exception):
    """خطای اختصاصی «پردازش»؛ از Exception."""
    pass


class ComputeUnavailable(ComputeError):
    """هیچ سرورِ پردازشی با این توانایی آنلاین نیست."""


class ComputeTimeout(ComputeError):
    """خطای اختصاصی «timeout پردازش»؛ از ComputeError."""
    pass


class ComputeFailed(ComputeError):
    """خطای اختصاصی «پردازش ناموفق»؛ از ComputeError."""
    pass


class ComputeCancelled(ComputeError):
    """خطای اختصاصی «پردازش لغوشده»؛ از ComputeError."""
    pass


class NodeWaiting(ComputeError):
    """کار به سرورِ پردازشی نیاز دارد که الان نیست؛ باید در صف بماند و بعداً اجرا شود (نه اینکه ناموفق شود).

    `node_waiting` = قابلیتِ لازم («ollama»، «comfyui»، …). Job.mark_failed (apps.jobs) این نشانه را می‌شناسد:
    به‌جای «ناموفق» کارِ کاربر را در صف می‌گذارد (apps.compute.park) تا با روشن شدنِ گره دوباره اجرا شود."""

    def __init__(self, message: str = "", capability: str = ""):
        """سازندهٔ کلاس: مقداردهیِ اولیهٔ شیء و ویژگی‌های آن. ورودی: message: str = «»، capability:
        str = «». ویژگی‌ها: node_waiting.
        """
        super().__init__(message or NO_NODE_QUEUED_TEXT)
        self.node_waiting = capability or "any"


#: متنِ وضعیتِ کاری که منتظرِ روشن شدنِ سرورِ پردازش است
NO_NODE_QUEUED_TEXT = "در صف — منتظرِ روشن شدنِ سرورِ پردازش"
#: وقتی گره وسطِ کار قطع شد و کار به صف برگشت
LOST_NODE_TEXT = "سرورِ پردازش قطع شد؛ کار دوباره در صف است و با وصل شدنِ سرور ادامه می‌یابد"
#: چند بار قطعِ گره را «بی‌تقصیر» حساب کنیم؛ بعد از آن کار اگر هر بار عاملِ گره را می‌کُشد، تلاش حساب می‌شود
MAX_LOST_FREE = int(getattr(settings, "NM_COMPUTE_MAX_LOST", 8))
TEHRAN_OFFSET = timedelta(hours=3, minutes=30)      # ایران ساعتِ تابستانی ندارد (از ۱۴۰۱)

#: کارهای سیستمی (آزمونِ خودکارِ پذیرش، origin «selftest…») همیشه پشتِ کارِ کاربر می‌آیند: عدد بزرگ‌تر = دیرتر (کارِ کاربر ۶۰ تا ۱۰۰ است)
SYSTEM_PRIORITY = 150
SYSTEM_ORIGIN_PREFIX = "selftest"
#: کارهای پس‌زمینهٔ بی‌صاحبی که خودِ سیستم می‌سازد و تقاضای کاربر نیستند (برخلاف آزمونِ خودکار اولویتشان را خودشان پایین می‌گیرند):
#: «looksample» = نمونه‌تصویرِ سبک‌های تصویر (۱۲ تا یک‌جا). در شمارشِ هدر / صفحهٔ صف / جای‌خالی نمی‌آیند؛ فقط وقتی فروشگاه ندارند.
BACKGROUND_ORIGINS = ("looksample",)
#: کارِ سیستمی که این‌قدر منتظر ماند حتی با صفِ شلوغ نوبتش می‌رسد (اما فقط یکی در هر بازه، تا مجموعهٔ آزمون‌ها جلوی کارِ کاربر را نگیرد)
SYSTEM_AGING_S = 20 * 60
#: بعد از پایانِ آخرین کارِ کاربر روی گره، کارِ سیستمی این‌قدر صبر می‌کند (کاربر اغلب چند کارِ پشتِ‌هم می‌فرستد)
SYSTEM_QUIET_S = 60
#: کارِ بی‌صاحب (بی فروشگاه و بی کارِ اصلی) که این‌قدر روز در صف مانده «قدیمی» است: در شمارشِ هدر و جای‌خالی نمی‌آید و با TTL می‌میرد
STALE_DAYS = 3
#: عمرِ پیش‌فرضِ کارِ بی‌صاحبِ منتظر: آزمایشیِ پنل/آزمون ۲۴ ساعت، بقیه ۷ روز (پس از آن با یادداشتِ فارسی لغو می‌شود)
UNOWNED_TTL_S = 7 * 24 * 3600
UNOWNED_TEST_TTL_S = 24 * 3600


def is_system_origin(origin) -> bool:
    """آزمونِ خودکار: «selftest»، «selftest-thumbbg …» و «multiangle-selftest»."""
    o = str(origin or "")
    return o.startswith(SYSTEM_ORIGIN_PREFIX) or o.endswith("-" + SYSTEM_ORIGIN_PREFIX)


def system_origin_q() -> Q:
    """شرطِ Q برای کارهایی که خودِ سیستم می‌سازد (origin با پیشوند یا پسوندِ سیستمی).
    خروجی: Q.
    برمی‌گرداند: Q (origin__startswith=SYSTEM_ORIGIN_PREFIX) | Q (origin__endswith='-' +
    SYSTEM_ORIGIN_PREFIX)
    """
    return Q(origin__startswith=SYSTEM_ORIGIN_PREFIX) | Q(origin__endswith="-" + SYSTEM_ORIGIN_PREFIX)


def is_background_origin(origin, store_id=None) -> bool:
    """کارِ پس‌زمینهٔ بی‌صاحبی که خودِ سیستم می‌سازد (مثلاً نمونه‌تصویرِ سبک‌ها): کسی منتظرش نیست."""
    return str(origin or "") in BACKGROUND_ORIGINS and not store_id


def background_origin_q() -> Q:
    """شرطِ Q برای کارهای پس‌زمینه (origin در BACKGROUND_ORIGINS و بدونِ فروشگاه).
    خروجی: Q.
    برمی‌گرداند: Q (origin__in=BACKGROUND_ORIGINS, store__isnull=True)
    """
    return Q(origin__in=BACKGROUND_ORIGINS, store__isnull=True)


def is_unowned(job) -> bool:
    """کاری که هیچ فروشگاه/کارِ اصلی‌ای منتظرش نیست (فرمِ آزمایشِ پنل، دانلودِ مدل، آزمون)."""
    return not getattr(job, "store_id", None) and not getattr(job, "job_ref", None)


def demand_excluded_q(now=None) -> Q:
    """Q ِ کارهای «در صف» که تقاضای واقعیِ کاربر نیستند: آزمونِ خودکار + کارِ پس‌زمینهٔ سیستم (نمونه‌تصویرِ سبک‌ها) + کارِ بی‌صاحبِ قدیمی
    (بیش از STALE_DAYS روز). شمارشِ هدر، شمارندهٔ «منتظر» ِ صفحهٔ صف، «جای خالی» ِ بیدار کردنِ کارهای منتظر و ... از این استفاده می‌کنند."""
    from .park import PARK_KIND               # park imports this module; a late import avoids the cycle

    now = now or timezone.now()
    cutoff = now - timedelta(days=STALE_DAYS)
    old = Q(queued_at__lt=cutoff) | Q(queued_at__isnull=True, created_at__lt=cutoff)
    return system_origin_q() | background_origin_q() | (Q(store__isnull=True, job_ref__isnull=True) & old & ~Q(kind=PARK_KIND))


def data_root() -> Path:
    """پوشهٔ ریشهٔ دادهٔ NM (`NM_DATA_DIR`؛ اگر تنظیم نشده یک پله بالاترِ MEDIA_ROOT). پوشهٔ کارهای
    گره زیرِ این است.
    """
    return Path(getattr(settings, "NM_DATA_DIR", Path(settings.MEDIA_ROOT).parent))


def job_root(job: ComputeJob) -> Path:
    """پوشهٔ فایل‌های یک کار (`<data>/<job.dir_rel>`): زیرپوشه‌های `inputs/` و `outputs/` را اگر
    نباشند می‌سازد و مسیر را برمی‌گرداند.
    """
    root = data_root() / job.dir_rel
    (root / "inputs").mkdir(parents=True, exist_ok=True)
    (root / "outputs").mkdir(parents=True, exist_ok=True)
    return root


def output_path(job: ComputeJob, name: str) -> Path:
    """مسیرِ دیسکیِ یک فایلِ خروجیِ کار (فقط نامِ فایل نگه داشته می‌شود، پس از پوشه بیرون نمی‌زند)."""
    return job_root(job) / "outputs" / os.path.basename(name)


def output_url(job: ComputeJob, name: str) -> str:
    """نشانیِ خروجی برای پنل (فقط کاربرِ واردشده؛ apps.compute.api.output_file)."""
    return f"/api/v1/compute/jobs/{job.uid}/outputs/{os.path.basename(name)}"


def _file_hash(path) -> str:
    """SHA-256 ِ فایل را تکه‌تکه حساب می‌کند.
    ورودی: path؛ خروجی: str.
    فراخوانی‌ها: hashlib.sha256، h.hexdigest.
    """
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def request_hash(kind: str, payload: dict, files: dict | None) -> str:
    """اثرِ انگشتِ درخواست: نوع + پارامترها (مرتب) + محتوای فایل‌های ورودی."""
    parts = [kind, json.dumps(payload or {}, sort_keys=True, ensure_ascii=False, default=str)]
    for name in sorted(files or {}):
        parts.append(f"{name}:{_file_hash(files[name])}")
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


# ───────────────────────────── ثبت و انتظار

def online_nodes(capability: str | None = None) -> list[ComputeNode]:
    """گره‌های فعالِ «آنلاین» (heartbeat تازه)؛ اگر `capability` داده شود فقط آن‌هایی که آن توانایی
    را دارند (`any` یا خالی = همه).
    """
    nodes = [n for n in ComputeNode.objects.filter(enabled=True) if n.online]
    if capability and capability != "any":
        nodes = [n for n in nodes if n.has(capability)]
    return nodes


#: وقتی سرورِ توانا روشن است ولی کارِ دیگری در دست دارد: «منتظرِ روشن شدن» نادرست بود و مشتری فکر می‌کرد سرور خاموش است
BUSY_QUEUED_TEXT = "در صف — سرورِ پردازش سرگرمِ کارِ دیگری است؛ نوبتش که شد خودکار انجام می‌شود"


def queued_text(capability: str | None = None) -> str:
    """متنِ درستِ «در صف»: سرورِ توانا روشن است ⇒ «سرگرمِ کارِ دیگر»؛ وگرنه ⇒ «منتظرِ روشن شدن». ورودی: قابلیت (اختیاری)؛ خروجی: str."""
    try:
        return BUSY_QUEUED_TEXT if online_nodes(capability) else NO_NODE_QUEUED_TEXT
    except Exception:  # noqa: BLE001 — متنِ صف نباید خودِ کار را بیندازد
        return NO_NODE_QUEUED_TEXT


#: همان جمله‌ای که عاملِ ۲٫۵۴ هنگامِ فرستادنِ فایلِ یک کارِ تمام‌شده می‌نویسد (processing/agent.py: DELIVERING_TEXT): کارتِ گرافیک آزاد است
SENDING_TEXT = "ساخته شد؛ فایل در حالِ ارسال به سایت است"


def node_slots(node: ComputeNode) -> int:
    """چند کارِ اصلی با هم روی این گره جا می‌شود (گزارشِ خودِ گره؛ پیش‌فرض ۱)."""
    try:
        return max(1, int((node.capabilities or {}).get("slots") or 1))
    except (TypeError, ValueError):
        return 1


def main_busy(node: ComputeNode) -> int:
    """چند جای اصلیِ گره همین الان پر است، با هر نوع کاری (ویدیو، تصویر، متن). دانلود و راهروی سبک جای جدا دارند و کاری که فقط
    فایلش در راه است جا نمی‌گیرد. ورودی: گره؛ خروجی: عدد."""
    from . import sched

    return (ComputeJob.objects.filter(node=node, state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING])
            .exclude(kind__in=sched.LIGHT_KINDS + sched.DOWNLOAD_KINDS).exclude(message=SENDING_TEXT).exclude(message__endswith="|upload").count())


def known_nodes(capability: str | None = None) -> list[ComputeNode]:
    """گره‌های فعالِ ثبت‌شده که طبقِ آخرین گزارششان این قابلیت را دارند — روشن یا خاموش.
    صفِ ماندگار با همین می‌فهمد «سروری هست که روزی روشن شود» (پس کار منتظر می‌ماند) یا هیچ سرورِ توانایی ثبت نشده."""
    nodes = list(ComputeNode.objects.filter(enabled=True))
    if capability and capability != "any":
        nodes = [n for n in nodes if n.has(capability)]
    return nodes


# ───────────────────────────── بازهٔ زمانی (وقتِ تهران)

def parse_window(window: str):
    """«02:00-07:00» ⇒ (دقیقهٔ شروع، دقیقهٔ پایان) یا None اگر خالی/نامعتبر."""
    try:
        a, b = (window or "").strip().split("-")
        ah, am = a.split(":")
        bh, bm = b.split(":")
        if not (0 <= int(ah) < 24 and 0 <= int(bh) < 24 and 0 <= int(am) < 60 and 0 <= int(bm) < 60):
            return None
        start, end = int(ah) * 60 + int(am), int(bh) * 60 + int(bm)
        if start != end:
            return start, end
    except (ValueError, AttributeError):
        pass
    return None


def tehran_now(now=None):
    """«ساعتِ دیواریِ» تهران: زمانِ now (پیش‌فرض اکنون) به‌اضافهٔ TEHRAN_OFFSET.
    ورودی: now = None.
    """
    now = now or timezone.now()
    return now + TEHRAN_OFFSET        # «ساعتِ دیواری» تهران، روی یک datetime ِ aware ِ UTC (فقط برای ساعت و دقیقه)


def in_window(window: str, now=None) -> bool:
    """الان (وقتِ تهران) داخلِ بازه هست؟ بازهٔ خالی/نامعتبر ⇒ همیشه بله. بازهٔ نیمه‌شب (۲۲:۰۰-۰۴:۰۰) هم درست است."""
    parsed = parse_window(window)
    if not parsed:
        return True
    start, end = parsed
    t = tehran_now(now)
    minute = t.hour * 60 + t.minute
    return (start <= minute < end) if start < end else (minute >= start or minute < end)


def next_window_start(window: str, now=None):
    """نخستین لحظهٔ آینده (UTC) که بازه باز می‌شود؛ اگر الان باز است همان الان."""
    now = now or timezone.now()
    parsed = parse_window(window)
    if not parsed or in_window(window, now):
        return now
    start = parsed[0]
    t = tehran_now(now)
    base = t.replace(hour=start // 60, minute=start % 60, second=0, microsecond=0)
    if base <= t:
        base += timedelta(days=1)
    return base - TEHRAN_OFFSET


def next_clock_time(hhmm: str, now=None):
    """«در ساعتِ ۰۳:۳۰» ⇒ نخستین لحظهٔ آیندهٔ UTC که ساعتِ تهران آن است؛ نامعتبر ⇒ None."""
    now = now or timezone.now()
    try:
        hh, mm = hhmm.strip().split(":")
        hh, mm = int(hh), int(mm)
        if not (0 <= hh < 24 and 0 <= mm < 60):
            return None
    except (ValueError, AttributeError):
        return None
    t = tehran_now(now)
    base = t.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if base <= t:
        base += timedelta(days=1)
    return base - TEHRAN_OFFSET


# ───────────────────────────── نوشتن‌های کوتاه و تکرارپذیر (SQLite «database is locked» ⇒ دوباره، نه ناموفق)

@retry_on_lock
def _insert(job: ComputeJob) -> None:
    """نقطهٔ واحدِ درجِ کارِ تازه در دیتابیس.
    ورودی: job: ComputeJob.
    کار: job.save ()
    """
    job.save()


@retry_on_lock
def _save(job: ComputeJob, update_fields=None) -> None:
    """نقطهٔ واحدِ ذخیرهٔ کار (با update_fields اختیاری).
    ورودی: job: ComputeJob، update_fields = None.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: job.save.
    """
    if update_fields:
        job.save(update_fields=update_fields)
    else:
        job.save()


@retry_on_lock
def _claim_row(pk, node: ComputeNode, now) -> int:
    """به‌صورتِ اتمی کارِ QUEUED را برای گره برمی‌دارد (UPDATE شرطی)؛ تعدادِ ردیفِ تغییرکرده را می‌دهد (۱ = گرفتی).
    ورودی: pk، node: ComputeNode، now؛ خروجی: int.
    """
    return ComputeJob.objects.filter(pk=pk, state=ComputeJob.State.QUEUED, node__isnull=True).update(
        state=ComputeJob.State.CLAIMED, node=node, claimed_at=now, heartbeat_at=now, attempts=F("attempts") + 1,
        message="گرفته شد توسطِ " + node.name)


@retry_on_lock
def _mark_waited(job: ComputeJob, now) -> None:
    """مدتِ انتظارِ کار در صف را حساب می‌کند و در waited_s ذخیره می‌کند.
    ورودی: job: ComputeJob، now.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: ComputeJob؛ فراخوانی‌ها: job.refresh_from_db.
    """
    job.refresh_from_db()
    waited = round(max(0.0, (now - (job.queued_at or job.created_at)).total_seconds()), 1)
    ComputeJob.objects.filter(pk=job.pk).update(waited_s=waited)
    job.waited_s = waited


@retry_on_lock
def _bump_jobs_done(node: ComputeNode) -> None:
    """شمارندهٔ کارهای انجام‌شدهٔ گره را اتمی یکی زیاد می‌کند.
    ورودی: node: ComputeNode.
    کار: ComputeNode.objects.filter (pk=node.pk).update (jobs_done=F ('jobs_done') + 1)
    """
    ComputeNode.objects.filter(pk=node.pk).update(jobs_done=F("jobs_done") + 1)


def enqueue(kind: str, payload: dict | None = None, files: dict | None = None, *, store=None, origin: str = "",
            priority: int = 100, timeout_s: int | None = None, node: str = "", dedupe: bool = True,
            dedupe_hours: int | None = None, require_online: bool = True, not_before=None, window: str = "",
            category: str = "", max_wait_s: int = 0, lease_s: int | None = None,
            max_attempts: int | None = None, reuse_inflight: bool = False, reuse_job_ref: int | None = None) -> ComputeJob:
    """یک کار در صف می‌گذارد (یا کارِ کاملِ هم‌ارزِ اخیر را برمی‌گرداند).

    `reuse_inflight=True`: اگر همان درخواست (هم‌ارز) هنوز QUEUED/CLAIMED/RUNNING است همان کار برمی‌گردد و کارِ تازه صف نمی‌شود.
    `reuse_job_ref`: همان، ولی فقط کارِ در جریانِ همین سفارشِ فروشگاه (لغوِ یک سفارش به سفارشِ دیگر نمی‌رسد؛ `services/comfyui/steady.py`).

    `require_online=True` (پیش‌فرض، برای فراخوان‌هایی که همین الان جواب می‌خواهند) اگر هیچ گرهٔ آنلاینِ توانا نباشد
    ComputeUnavailable می‌دهد؛ `False` یعنی کار در صف می‌ماند تا گره روشن شود (صفِ ماندگار). برای «ثبتِ ماندگار» بهتر است
    enqueue_durable را صدا بزنید که فقط وقتی هیچ گره‌ای هرگز نمی‌تواند آن را بگیرد خطا می‌دهد."""
    payload = dict(payload or {})
    files = dict(files or {})
    if is_system_origin(origin):
        # آزمونِ خودکار هرگز جلوتر از کارِ کاربر نیست، هر عددی که سازندهٔ آزمون داده باشد (۱۵، ۴۰ …)
        priority = max(int(priority), SYSTEM_PRIORITY)
    capability = capability_for(kind)
    if require_online and not online_nodes(capability):
        raise ComputeUnavailable(
            f"هیچ سرورِ پردازشی با قابلیتِ «{capability}» آنلاین نیست. "
            "روی سرورِ پردازش START.bat را اجرا کنید یا در «سرورهای پردازش» وضعیت را ببینید."
        )
    h = request_hash(kind, payload, files)
    if dedupe:
        hours = dedupe_hours if dedupe_hours is not None else int(getattr(settings, "NM_COMPUTE_DEDUPE_HOURS", 72))
        since = timezone.now() - timedelta(hours=hours)
        previous = (ComputeJob.objects.filter(request_hash=h, state=ComputeJob.State.COMPLETED,
                                              finished_at__gte=since).order_by("-finished_at").first())
        # فقط کارِ کاملی که واقعاً خروجی دارد و فایل‌هایش هنوز هست؛ کارِ «تمام‌شدهٔ بی‌خروجی» وگرنه
        # تا ۷۲ ساعت هر درخواستِ یکسان را بی‌پردازش به همان شکست می‌فرستاد
        if previous and previous.outputs() and all(output_path(previous, o["name"]).is_file()
                                                   for o in previous.outputs()):
            logger.info("compute: reusing %s for identical %s request", previous.uid, kind)
            return previous
    if reuse_inflight or reuse_job_ref:
        # همان درخواست هنوز در صف/اجراست ⇒ همان کار (کارِ تکراری صف نمی‌شود؛ پولیشِ خودکار هر ۱۰ دقیقه همان پرسش را می‌فرستاد)
        live = (ComputeJob.objects.filter(request_hash=h, state__in=[ComputeJob.State.QUEUED, ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING])
                .filter(**({} if reuse_inflight else {"job_ref": reuse_job_ref})).order_by("created_at").first())
        if live is not None:
            logger.info("compute: reusing in-flight %s for identical %s request", live.uid, kind)
            return live
    job = ComputeJob(kind=kind, payload=payload, priority=priority, request_hash=h, origin=origin, store=store,
                     node_wanted=node or "", timeout_s=timeout_s or int(getattr(settings, "NM_COMPUTE_TIMEOUT", 1800)),
                     queued_at=timezone.now(), not_before=not_before, window=window or "", category=category or "",
                     max_wait_s=int(max_wait_s or 0))
    if lease_s:
        job.lease_s = int(lease_s)
    if max_attempts:
        job.max_attempts = int(max_attempts)
    if capability != "any" and not online_nodes(capability):
        job.message = NO_NODE_QUEUED_TEXT       # صفِ ماندگار: تا روشن شدنِ سرور همین‌جا می‌ماند
    # ورودی‌ها پیش از ردیف کپی می‌شوند و ردیف فقط یک بار و کامل ساخته می‌شود (با تکرار روی قفلِ SQLite): هیچ کاری
    # نیمه‌ساخته (بی‌inputs) نمی‌ماند، و اگر ساخت نشد پوشهٔ ورودی‌ها هم پاک می‌شود
    root = job_root(job)
    inputs = {}
    try:
        for name, src in files.items():
            safe = os.path.basename(name)
            shutil.copyfile(src, root / "inputs" / safe)
            inputs[safe] = f"inputs/{safe}"
        job.inputs = inputs
        _insert(job)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return job


def enqueue_durable(kind: str, payload: dict | None = None, files: dict | None = None, **kw) -> ComputeJob:
    """صفِ ماندگار: کار همیشه در صف می‌ماند تا یک گرهٔ توانا روشن شود (به‌طورِ پیش‌فرض هیچ مهلتِ انتظاری ندارد).

    فقط اگر هیچ گرهٔ فعالی با این توانایی اصلاً ثبت نشده باشد ComputeUnavailable می‌دهد — منتظرِ سروری ماندن که وجود ندارد
    بی‌معناست. (`node.*` همیشه نامِ گرهٔ خودش را دارد و `node=` را باید بدهید.)"""
    kw["require_online"] = False
    capability = capability_for(kind)
    if capability != "any" and not kind.startswith("node.") and not known_nodes(capability):
        raise ComputeUnavailable(
            f"هیچ سرورِ پردازشیِ ثبت‌شده‌ای با قابلیتِ «{capability}» نیست. روی کامپیوترِ گرافیکی START.bat را یک بار اجرا کنید "
            "تا ثبت شود؛ از آن به بعد کارها تا روشن شدنِ آن در صف می‌مانند."
        )
    return enqueue(kind, payload, files, **kw)


def wait(job: ComputeJob, timeout_s: int | None = None, poll: float = 2.0, on_tick=None, *, patient: bool = False,
         park_after_s: float | None = None, queue_s: float | None = None) -> ComputeJob:
    """تا پایانِ کار صبر می‌کند (برای Celery/درخواست‌های پس‌زمینه).

    پیش‌فرض (patient=False) مثلِ قدیم است: سقفِ کلی `2×مهلت+۶۰` ثانیه و پس از آن کار لغو و ComputeTimeout می‌شود.
    مهلتِ اجرا فقط از لحظهٔ گرفته‌شدنِ **فعلی** حساب می‌شود: اگر گره قطع شد و کار به صف برگشت، ساعت از نو شروع می‌شود.

    `patient=True` (صفِ ماندگار): ماندن در صف هیچ‌وقت کار را لغو نمی‌کند؛ فقط خطای واقعی، لغوِ کاربر یا «بیش از مهلتِ اجرا،
    روی گرهٔ زنده» آن را می‌بُرد. اگر گره‌ای که کار را داشت خاموش شده، ساعتِ اجرا کنار می‌ماند تا کار به صف برگردد.
    `park_after_s`: اگر کار این‌قدر ثانیه در صف بماند و هیچ گرهٔ توانایی آنلاین نباشد، کار لغو و NodeWaiting داده می‌شود
    تا نخِ Celery اشغال نماند و فراخواننده (apps.jobs) کارِ کاربر را «در صف» بگذارد.
    `queue_s`: فراخواننده تا این‌قدر ثانیه ماندن در صف را پذیرفته است؛ سقفِ کلی دستِ‌کم «صف + اجرا + ۶۰» می‌شود. بی آن، متنِ موشن با مهلتِ اجرای
    ۱۵۰ ثانیه پس از ۳۶۰ ثانیه لغو می‌شد، در حالی که مسیریاب برای کارِ پشتِ‌صحنه ۹۰۰ ثانیه صف را پذیرفته بود و کارت سرگرمِ یک کلیپِ ۱۱ دقیقه‌ای بود."""
    budget = timeout_s or job.timeout_s
    started = time.monotonic()
    # صف ممکن است شلوغ باشد؛ مهلت از لحظهٔ گرفته‌شدن حساب می‌شود، ولی سقفِ کلی هم هست (جز در حالتِ patient)
    overall_s = max(budget * 2 + 60, float(queue_s or 0) + budget + 60)
    overall_deadline = None if patient else started + overall_s
    run_deadline = None
    claim_stamp = None
    idle_since = None
    capability = capability_for(job.kind)
    while True:
        job.refresh_from_db()
        if job.state == ComputeJob.State.COMPLETED:
            return job
        if job.state == ComputeJob.State.FAILED:
            raise ComputeFailed(job.error or "کار روی سرورِ پردازش ناموفق بود.")
        if job.state == ComputeJob.State.CANCELLED:
            raise ComputeCancelled("کار لغو شد.")
        now = time.monotonic()
        if job.state in (ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING):
            idle_since = None
            if run_deadline is None or job.claimed_at != claim_stamp:
                run_deadline = now + budget
                claim_stamp = job.claimed_at
        else:                                   # دوباره در صف: ساعتِ اجرا از نو
            run_deadline, claim_stamp = None, None
            if park_after_s is not None and capability != "any":
                if online_nodes(capability):
                    idle_since = None
                else:
                    idle_since = idle_since or now
                    if now - idle_since >= park_after_s:
                        cancel(job, "هیچ سرورِ پردازشیِ روشنی این کار را نمی‌گیرد؛ کارِ اصلی در صفِ انتظار ماند.")
                        raise NodeWaiting(NO_NODE_QUEUED_TEXT, capability)
        if run_deadline and now > run_deadline:
            node = job.node
            if patient and node is not None and not node.online:
                run_deadline = None             # گره رفته؛ منتظرِ برگشتِ کار به صف (requeue_stale) می‌مانیم
            else:
                cancel(job, f"مهلتِ اجرا تمام شد: سرورِ پردازش در {budget} ثانیه کار را تمام نکرد.")  # با progress ِ بعدی می‌فهمد
                raise ComputeTimeout(f"سرورِ پردازش در {budget} ثانیه کار را تمام نکرد.")
        if overall_deadline and now > overall_deadline:
            cancel(job, f"مهلتِ کلی تمام شد: کار در {int(overall_s)} ثانیه برداشته یا تمام نشد.")  # گره بیهوده نگیرد
            raise ComputeTimeout(f"سرورِ پردازش در {budget} ثانیه کار را تمام نکرد.")
        if on_tick:
            on_tick(job)
        time.sleep(poll)


def run(kind: str, payload: dict | None = None, files: dict | None = None, **kw) -> ComputeJob:
    """ثبت + انتظار، در یک قدم."""
    timeout_s = kw.pop("timeout_s", None)
    job = enqueue(kind, payload, files, timeout_s=timeout_s, **kw)
    return wait(job, timeout_s)


# ───────────────────────────── سمتِ گره

def _kinds_q(node: ComputeNode) -> Q:
    """کدام نوعِ کار به این گره برسد: سرویسش بالاست، یا با سوئیچِ خودکار عاملش می‌تواند روشنش کند (ComputeNode.has)."""
    q = Q(kind__startswith="echo") | Q(kind__startswith="node.")   # node.* always names its node (node_wanted)
    q |= Q(kind__startswith="selftest.") | Q(kind__startswith="asr.")      # agent 2.11: only nodes that advertise them (kind_unsupported)
    q |= Q(kind__startswith="up3d.")                                       # agent 2.12: the 3D video engine (up3d_jobs.py), same rule
    q |= Q(kind__startswith="motionlib.")                                  # کتابخانهٔ حرکت و مدل (processing/motionlib_jobs.py)، همان قاعده: فقط گره‌هایی که اعلام می‌کنند
    q |= Q(kind__startswith="crawl21.")                                    # the 21st.dev crawler (processing/crawl21_jobs.py), same rule: only nodes that advertise it
    q |= Q(kind__startswith="lipsync.")                                    # لب‌خوانی (processing/lipsync_jobs.py)، همان قاعده
    q |= Q(kind__startswith="vguard.")                                     # نگهبانِ ویدیو (processing/vguard_jobs.py)، همان قاعده
    for prefix, capability in CAPABILITY_PREFIXES.items():
        if node.has(capability):
            fam = Q(kind__startswith=prefix)
            if prefix == "photo":
                fam &= ~Q(kind="photo.matting")      # its own capability (photo_matting): the photo kit being up is not enough
            q |= fam
    if node.has("photo_matting"):
        q |= Q(kind="photo.matting")
    if (node.capabilities or {}).get("ollama_pull"):
        # a model download needs the agent, not a running Ollama: the agent starts it (or says clearly it cannot)
        q |= Q(kind="ollama.pull")
    return q


CAPABILITY_PREFIXES = {"comfy": "comfyui", "photo": "photo", "video": "video", "voice": "voice", "ollama": "ollama",
                       "edit": "ffmpeg", "multiangle": "multiangle", "product3d": "product3d", "ig": "instagram", "crawl": "crawl",
                       "motion": "motion_render", "brandchar": "comfyui"}


MOSS_ENGINES = ("moss-fa", "moss", "moss-tts")


def audio_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """An audio job this node must not take now: its model is switched off for the node in the panel
    («مدل‌های صدا»), or not installed yet (still downloading) - the job waits in the queue instead of failing."""
    p = job.payload or {}
    if job.kind == "voice.sfx":
        key, purpose = "sfx", "sfx"
    elif job.kind == "voice.music":
        key, purpose = "music", "music"
    elif job.kind in ("voice.tts", "voice.clone", "voice.pron_eval") and str(p.get("engine") or "").lower() in MOSS_ENGINES:
        key = "moss"
        purpose = "clone" if job.kind == "voice.clone" or p.get("clone") or p.get("reference") else "speech"
    elif job.kind == "voice.clone" or (job.kind == "voice.tts" and p.get("clone")):
        key, purpose = None, "clone"                     # the kit's Pocket cloning
    else:
        return False
    if ((node.desired or {}).get("audio") or {}).get(purpose) is False:
        return True
    audio = (node.capabilities or {}).get("audio")
    if key and isinstance(audio, dict) and not audio.get(key):
        return True
    # ۱۴۰۵/۰۹/۳۰ (عاملِ ۲٫۴۷): مسیریابیِ پیش‌دستانه — «نصب هست ولی هنوز آمادهٔ کار نیست» (بسته در حالِ دانلود/به‌روزرسانی، یا وزنِ
    # .safetensors ناقص) را خودِ عامل در caps.audio_jobs_ready می‌گوید؛ عاملِ قدیمی‌تر این کلید را ندارد ⇒ مثلِ قبل
    ready = (node.capabilities or {}).get("audio_jobs_ready")
    return bool(key and isinstance(ready, dict) and ready.get(key) is False)


def matting_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """A photo.matting job this node must not take yet: the model is not installed here (or still downloading), or no Python on
    the node can run it (yet). The job waits in the queue instead of failing (caps.matting_models / caps.matting_runtime)."""
    if job.kind != "photo.matting":
        return False
    caps = node.capabilities or {}
    if (caps.get("matting_runtime") or {}).get("ok") is not True:
        return True
    model = str((job.payload or {}).get("model") or "")
    return ((caps.get("matting_models") or {}).get(model) or {}).get("state") != "installed"


#: job kinds every agent had before 2.11 advertised its list (caps["kinds"]); an agent without the list is offered only these
LEGACY_KINDS = frozenset({
    "echo", "comfy.graph", "comfy.profile", "photo.edit", "photo.analyze", "video.edit", "voice.tts", "voice.asr", "voice.clone",
    "voice.sfx", "voice.music", "node.bench", "node.models", "node.update", "ollama.chat", "ollama.generate", "ollama.pull",
    "edit.render", "edit.track", "edit.matte", "photo.matting",
})


def multiangle_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """A multiangle.* job this node must not take yet: its Python environment or one of the models the kind needs is not installed (yet).
    The node installs them by itself (processing/multiangle_jobs.py) and reports caps.multiangle_ready {virtual, move, selftest}; the job
    waits in the queue meanwhile instead of failing."""
    if not job.kind.startswith("multiangle."):
        return False
    ready = (node.capabilities or {}).get("multiangle_ready") or {}
    return not ready.get(job.kind.split(".", 1)[1])


def vguard_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """کارِ vguard.scan تا وقتی مدل‌ها و محیطِ پایتونِ این گره آماده نیست (caps.vguard_ready) در صف می‌ماند. ورودی: گره و کار."""
    return job.kind == "vguard.scan" and not (node.capabilities or {}).get("vguard_ready")


def lipsync_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """کارِ lipsync.video تا وقتی مدل و محیطِ لب‌خوانیِ این گره آماده نیست (caps.lipsync_ready) در صف می‌ماند. ورودی: گره و کار."""
    return job.kind == "lipsync.video" and not (node.capabilities or {}).get("lipsync_ready")


#: کمترین نسخهٔ عاملی که مدلِ خرابِ «عکس به سه‌بعدی» را خودش «ناموفق» می‌کند (پس‌بررسیِ مش)
P3D_MIN_AGENT = (2, 50)
#: کمترین نسخهٔ processing/motionlib_jobs.py که خروجی‌اش پارگیِ پوست، تک‌تکِ استخوان‌ها و رنگ را می‌سنجد
MOTIONLIB_EXPORT_MIN = (1, 1)


def caps_of(node: ComputeNode) -> dict:
    """توانایی‌های اعلام‌شدهٔ گره (همیشه dict). ورودی: گره."""
    return node.capabilities if isinstance(node.capabilities, dict) else {}


def _older_than(version, minimum: tuple) -> bool:
    """آیا نسخهٔ متنی («2.49») از minimum قدیمی‌تر است؟ نسخهٔ نامعلوم/ناخوانا ⇒ False (گره‌ای که نسخه نمی‌گوید مسدود نمی‌شود)."""
    try:
        have = tuple(int(x) for x in str(version).split(".")[:len(minimum)])
    except ValueError:
        return False
    return have < minimum


def product3d_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """یک کارِ product3d.build که این گره هنوز نباید بگیرد: محیطِ ساخت (Blender، torch، مدلِ TripoSR) یا موتورِ خواسته‌شده (مثلاً Hunyuan3D-2) هنوز نصب نیست.
    گره خودش همه‌چیز را نصب می‌کند (requirements.d/product3d*.json) و caps.product3d_ready {build، engines{...}، blender} را گزارش می‌دهد؛ کار تا آن موقع در صف می‌ماند.
    عاملِ پیش از P3D_MIN_AGENT هم کار را نمی‌گیرد، چون مدلِ خراب را «قابل‌قبول» تحویل می‌داد؛ گره خودش به‌روز می‌شود.
    product3d.fetch / drop / selftest فقط عاملِ به‌روز می‌خواهند و مسدود نمی‌شوند."""
    if job.kind != "product3d.build":
        return False
    if _older_than(caps_of(node).get("agent"), P3D_MIN_AGENT):
        return True
    ready = (node.capabilities or {}).get("product3d_ready") or {}
    if not ready.get("build"):
        return True
    engine = str((job.payload or {}).get("engine") or "triposr")
    return not (ready.get("engines") or {}).get(engine)


def kind_unsupported(node: ComputeNode, job: ComputeJob) -> bool:
    """The node's agent has no handler for this kind (agent 2.11 advertises caps["kinds"]; older agents are offered only the kinds they
    always had). Such a job waits in the durable queue until a node that knows it comes online - it is never failed for this."""
    caps = node.capabilities or {}
    kinds = caps.get("kinds")
    kind = job.kind or ""
    if isinstance(kinds, list):
        if kind in kinds:
            return False
        if kind.endswith(".http") and kind.split(".", 1)[0] in (caps.get("http_relays") or []):
            return False
        return True
    return kind not in LEGACY_KINDS and not kind.endswith(".http")


def bootstrap_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """The feature this kind needs is still being installed on the node (or its install failed): the job waits (caps["bootstrap"])."""
    blocked = ((node.capabilities or {}).get("bootstrap") or {}).get("blocked_kinds")
    return bool(isinstance(blocked, dict) and job.kind in blocked)


def motion_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """A motion.render job this node must not take yet: its Remotion toolchain (portable Node.js, renderer pack, browser) is still being
    installed (or failed to install) - the node reports caps.motion.state and installs everything by itself (processing/motion_jobs.py).
    The job waits in the durable queue instead of failing; an older agent never advertises the kind (kind_unsupported)."""
    if job.kind != "motion.render":
        return False
    return ((node.capabilities or {}).get("motion") or {}).get("state") != "ready"


def brandchar_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """A brandchar.render job this node must not take yet: the node says its FLUX image-edit profile is missing (caps.brandchar.ready is False;
    processing/brandchar_jobs.py). The job waits in the durable queue instead of failing; an older agent never advertises the kind (kind_unsupported)."""
    if job.kind != "brandchar.render":
        return False
    bc = (node.capabilities or {}).get("brandchar")
    return isinstance(bc, dict) and bc.get("ready") is False


def motionlib_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """کارِ motionlib.* که این گره هنوز نباید بگیرد: عاملش می‌گوید Blender نیست (caps.motionlib.ready = False؛ processing/motionlib_jobs.py).
    خروجیِ Blender/رُبلاکس (motionlib.export) به عاملی با سنجشِ کاملِ فایل نیاز دارد (MOTIONLIB_EXPORT_MIN)؛ عاملِ قدیمی فایلِ خراب را سالم اعلام می‌کرد.
    ورودی: گره و کار؛ خروجی: True یعنی کار در صفِ ماندگار بماند (شکست نخورد). عاملِ قدیمی اصلاً این نوع را اعلام نمی‌کند (kind_unsupported)."""
    if not (job.kind or "").startswith("motionlib."):
        return False
    ml = (node.capabilities or {}).get("motionlib")
    if not isinstance(ml, dict):
        return False
    return ml.get("ready") is False or (job.kind == "motionlib.export" and _older_than(ml.get("version"), MOTIONLIB_EXPORT_MIN))


def job_blocked(node: ComputeNode, job: ComputeJob) -> bool:
    """Every «this node cannot take it yet, keep it queued» rule in one place (audio models, matting models, unknown kinds,
    features still being installed). ۱۴۰۵/۰۹/۲۹ (node_guard): نوعِ بسته روی گره (caps.env_blocked)، همین کار تازه «آماده نیستم» از
    همین گره گرفته، و کارِ Ollama که مدلش (یا جایگزینش) روی گره نیست. ۱۴۰۵/۰۹/۳۰: کاری که نتیجه‌اش به‌خاطرِ دیسکِ پرِ سایت
    برگشته تا جا باز نشده به هیچ گره‌ای داده نمی‌شود (node_guard.site_disk_blocked)."""
    from . import node_guard

    return (audio_blocked(node, job) or matting_blocked(node, job) or kind_unsupported(node, job)
            or bootstrap_blocked(node, job) or multiangle_blocked(node, job) or product3d_blocked(node, job)
            or motion_blocked(node, job) or brandchar_blocked(node, job) or motionlib_blocked(node, job)
            or vguard_blocked(node, job) or lipsync_blocked(node, job)
            or node_guard.env_blocked(node, job) or node_guard.not_ready_here(node, job)
            or node_guard.ollama_blocked(node, job) or node_guard.site_disk_blocked(node, job))


def claim(node: ComputeNode, lane: str = "") -> ComputeJob | None:
    """یک کار به این گره می‌دهد — اتمی، تا دو گره یک کار را نگیرند.

    lane="light" (عامل ۲٫۱۱): راهروی سبکِ گره کنارِ یک کارِ بلند؛ فقط کارهایی که کارتِ گرافیک را اشغال نمی‌کنند (sched.LIGHT_KINDS).
    ترتیبِ کارها را sched.order می‌دهد (کوتاه پیش از بلند، دانلود آخر)؛ اگر بستهٔ کدِ سایت از عاملِ گره تازه‌تر است و به‌روزرسانیِ
    خودکار روشن است، کاری داده نمی‌شود تا گره پس از کارِ فعلی خودش را به‌روز کند (autopilot.should_withhold)."""
    requeue_stale()
    now = timezone.now()
    try:
        from . import autopilot

        if autopilot.should_withhold(node):
            return None
    except Exception as exc:  # noqa: BLE001 — خودکارها نباید گرفتنِ کار را بخوابانند
        logger.warning("compute: autopilot check failed: %s", exc)
    # کارِ زمان‌بندی‌شده (not_before) و کارِ دارای بازهٔ مجاز (window، وقتِ تهران) فقط در زمانِ خودشان داده می‌شوند؛
    # بازه‌های بسته در خودِ پرس‌وجو کنار می‌روند تا ۵۰ کارِ اولِ بسته جلوی بقیه را نگیرند
    windows = set(ComputeJob.objects.filter(state=ComputeJob.State.QUEUED).exclude(window="")
                  .values_list("window", flat=True).distinct())
    open_windows = [w for w in windows if in_window(w, now)]
    base = (ComputeJob.objects.filter(state=ComputeJob.State.QUEUED, node__isnull=True)
            .filter(Q(node_wanted="") | Q(node_wanted=node.name))
            .filter(Q(not_before__isnull=True) | Q(not_before__lte=now))
            .filter(Q(window="") | Q(window__in=open_windows))
            .filter(_kinds_q(node)))
    # «برنامهٔ زمانیِ پردازش» (rules.py): کارِ دسته‌ای که قاعده‌اش الان بسته است (امشب/فردا شب/تاریخ/هر شب) و کارِ «فقط وقتی بیکار»
    # (اگر گره مشغول است) کنار می‌روند؛ کارِ سیستمی و کارِ آزادشده معاف‌اند. خطای قاعده‌ها هرگز گرفتنِ کار را نمی‌بندد.
    idle_ids: set = set()
    try:
        from . import rules

        base, idle_ids = rules.gate(base, node, now)
    except Exception as exc:  # noqa: BLE001
        logger.warning("compute: time rules failed (ignored): %s", exc)
    # کارِ کاربر و کارِ سیستمی (آزمونِ خودکار) جدا خوانده می‌شوند: آزمون‌ها پشتِ هر کارِ کاربر می‌آیند و ۲۰۰ کارِ کاربر آن‌ها را از پرس‌وجو بیرون نمی‌اندازد
    candidates = list(base.exclude(system_origin_q()).order_by("priority", "created_at")[:200])
    system = list(base.filter(system_origin_q()).order_by("priority", "created_at")[:80])
    candidates = [j for j in candidates if not job_blocked(node, j)]
    system = [j for j in system if not job_blocked(node, j)]
    from . import sched
    from .models import ComputeSettings, NodeAuto

    if lane == "light":
        candidates = sched.light_only(candidates)
        system = sched.light_only(system)
    auto = None
    try:
        auto = NodeAuto.of(node)
        busy = ComputeJob.objects.filter(node=node, state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING]) \
            .exclude(kind__in=sched.DOWNLOAD_KINDS).exists()
        burst = sched.burst_of(ComputeSettings.get())
        candidates = sched.order(node, candidates, auto, node_busy=busy or lane == "light", burst=burst, now=now)
        aged, rest = sched.system_turn(node, system, now, lane)
        # آزمونِ کهنه (یکی در هر بازه) جلوتر از کارِ کاربر؛ بقیه فقط وقتی کارِ کاربری نمانده و گره چند لحظه ساکت بوده
        candidates = aged + candidates + sched.order(node, rest, auto, node_busy=busy or lane == "light", burst=burst, now=now)
        if lane != "light" and sched.linger(node, candidates, now):
            return None                       # جملهٔ بعدیِ همان گویندگی چند ثانیهٔ دیگر می‌رسد؛ مدلِ گفتار بیرون نرود
    except Exception as exc:  # noqa: BLE001 — ترتیبِ ساده (اولویت، زمان) اگر نوبت‌دهی خطا بدهد
        logger.warning("compute: fair ordering failed, using plain order: %s", exc)
        candidates = candidates + system
    if idle_ids:
        # «فقط وقتی بیکار»: پشتِ همهٔ کارهای دیگر (گره الان کاری ندارد؛ این‌ها آخر می‌آیند)
        candidates = [j for j in candidates if j.pk not in idle_ids] + [j for j in candidates if j.pk in idle_ids]
    for job in candidates:
        updated = _claim_row(job.pk, node, now)
        if updated == 1:
            _mark_waited(job, now)
            waited = job.waited_s
            logger.info("compute: %s claimed by %s (waited %ss, lane %s)", job.uid, node.name, waited, lane or "main")
            try:
                sched.after_claim(auto, job, node)
            except Exception:  # noqa: BLE001
                pass
            return job
    return None


def adopt_orphan(job: ComputeJob, node: ComputeNode) -> bool:
    """کاری که گره وسطش قطع شد و به صف برگشت، اما هنوز کسی آن را نگرفته، وقتی همان گره برگشت و پیشرفت/خروجی/پایانش را فرستاد،
    دوباره به همان گره سپرده می‌شود (کارِ تمام‌شده به‌خاطرِ چند دقیقه قطعِ اینترنت دوباره انجام نمی‌شود)."""
    if job.node_id is not None or job.state != ComputeJob.State.QUEUED or not node.name or job.last_node_name != node.name:
        return False
    now = timezone.now()
    n = call_with_retry(ComputeJob.objects.filter(pk=job.pk, state=ComputeJob.State.QUEUED, node__isnull=True,
                                                  last_node_name=node.name).update,
                        state=ComputeJob.State.RUNNING, node=node, claimed_at=now, heartbeat_at=now,
                        message="ادامه از همان سرورِ پردازش (قطعِ کوتاهِ ارتباط)")
    if n:
        logger.info("compute: %s re-adopted by %s after a lost connection", job.uid, node.name)
    return bool(n)


def outbox_uids(node: ComputeNode) -> list:
    """شناسهٔ کارهایی که گره ساخته و فقط فایلشان در نوبتِ فرستادن است (``capabilities.outbox.uids``، عاملِ ۲٫۶۷).
    ورودی: گره؛ خروجی: حداکثر ۶۰ UUID؛ عاملِ قدیمی یا مقدارِ نادرست ⇒ فهرستِ خالی."""
    box = (node.capabilities or {}).get("outbox")
    uids = []
    for u in (box.get("uids") if isinstance(box, dict) else None) or []:
        try:
            uids.append(uuid.UUID(str(u)))
        except ValueError:
            continue
    return uids[:60]


def keep_delivering(node: ComputeNode) -> int:
    """کارهایی که گره ساخته و فایلشان در نوبتِ فرستادن است «بی‌خبر» حساب نمی‌شوند.

    عامل (۲٫۶۷) شناسه‌ها را در ``capabilities.outbox.uids`` می‌گوید. ۱۴۰۵/۱۰/۰۹: روی خطِ ۱۶ کیلوبایتی سه نتیجه پشتِ سرِ هم می‌رفت؛
    آن‌که در نوبت بود بعد از ۱۵ دقیقه به صف برگشت و همان مدلِ سه‌بعدی از نو ساخته می‌شد. ورودی: گره؛ خروجی: تعدادِ کارهای تازه‌شده.
    کارِ لغوشده و کارِ گرهٔ دیگر دست نمی‌خورد. هرگز خطا نمی‌دهد (ضربان نباید بخاطرش بشکند)."""
    uids = outbox_uids(node)
    if not uids:
        return 0
    try:
        mine = ComputeJob.objects.filter(uid__in=uids, cancel_requested=False)
        n = call_with_retry(mine.filter(node=node, state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING]).update,
                            heartbeat_at=timezone.now())
        for job in mine.filter(state=ComputeJob.State.QUEUED, node__isnull=True, last_node_name=node.name):
            n += adopt_orphan(job, node)
        return n
    except Exception as exc:  # noqa: BLE001
        logger.warning("compute: keep_delivering failed: %s", exc)
        return 0


def package(job: ComputeJob, known=()) -> Path:
    """بستهٔ کار برای گره: payload.json + فایل‌های ورودی.

    ``known``: آغازِ چکیدهٔ فایل‌هایی که گره خودش دارد (سرآیندِ ``X-NM-Known``). آن‌ها در بسته نمی‌آیند و نامشان با چکیدهٔ کامل در
    ``here`` ِ payload.json نوشته می‌شود. ۱۴۰۵/۱۰/۰۹: در چهار روز ۱۶۳ فایلِ ورودی رفت که بیشترِ حجمش تکراری بود یا همان گره ساخته بودش.

    یک بار ساخته می‌شود (ورودی‌ها بعد از ثبت عوض نمی‌شوند) و اتمی جایش می‌نشیند؛ وگرنه هر GET دوباره
    می‌نوشت و گرهٔ دیگری که هم‌زمان می‌خواند zip ِ نیمه‌نوشته می‌گرفت."""
    root = job_root(job)
    here = {}
    if known:
        for name, rel in (job.inputs or {}).items():
            src = root / rel
            if src.is_file() and src.stat().st_size >= packing.MIN_BYTES:
                sha = packing.digest(src)
                if sha[:packing.SHORT] in known:
                    here[name] = sha
    path = root / ("package-%s.zip" % hashlib.sha256("|".join(sorted(here)).encode("utf-8")).hexdigest()[:10] if here else "package.zip")
    if path.is_file():
        return path
    tmp = root / f"package.{uuid.uuid4().hex[:8]}.tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("payload.json", json.dumps({"uid": str(job.uid), "kind": job.kind, "payload": job.payload,
                                                "inputs": job.inputs, "timeout_s": job.timeout_s, **({"here": here} if here else {})},
                                               ensure_ascii=False))
        for name, rel in (job.inputs or {}).items():
            src = root / rel
            if src.is_file() and name not in here:
                zf.write(src, f"inputs/{name}")
    try:
        os.replace(tmp, path)
    except OSError:
        # روی ویندوز اگر هم‌زمان کسی همان فایل را باز کرده باشد؛ نسخهٔ او همین محتواست
        if path.is_file():
            tmp.unlink(missing_ok=True)
        else:
            raise
    return path


def progress(job: ComputeJob, data: dict) -> dict:
    """پیشرفتِ کار را از گره می‌گیرد و ثبت می‌کند: heartbeat، وضعیتِ RUNNING، درصدِ بین ۰ تا ۰٫۹۹،
    پیام، و `meta` زنده (مثلاً بایت‌های دانلود در `result['live']`).
    خروجی: `{'cancel': bool}` — اگر True گره باید کار را متوقف کند. اگر کار پیش‌تر پایان‌یافته
    یا لغو شده باشد چیزی ثبت نمی‌شود و فقط وضعیتِ لغو برمی‌گردد.
    """
    if job.final:
        # لغو/پایان وقتی گره در دسترس نبود ثبت شده؛ گره باید همین‌جا بفهمد و بایستد، و ردیفِ پایان‌یافته دست نخورد
        return {"cancel": job.state == ComputeJob.State.CANCELLED or job.cancel_requested}
    fields = ["heartbeat_at", "updated_at"]
    job.heartbeat_at = timezone.now()
    if job.state == ComputeJob.State.CLAIMED:
        job.state = ComputeJob.State.RUNNING
        fields.append("state")
    if "progress" in data:
        try:
            job.progress = max(0.0, min(0.99, float(data["progress"])))
            fields.append("progress")
        except (TypeError, ValueError):
            pass
    if data.get("message"):
        job.message = str(data["message"])[:300]
        fields.append("message")
    live = data.get("meta")
    if isinstance(live, dict) and live and len(json.dumps(live, default=str)) < 2000:
        # پیشرفتِ زنده (مثلاً دانلودِ مدل: بایتِ گرفته‌شده/کل، سرعت، مرحله) — پنل از result["live"] می‌خواند؛ finish آن را نگه می‌دارد
        job.result = {**(job.result or {}), "live": live}
        fields.append("result")
    _save(job, fields)
    return {"cancel": job.cancel_requested}


def save_output(job: ComputeJob, name: str, fileobj) -> dict:
    """یک فایلِ خروجیِ کار را (از آپلودِ گره) تکه‌تکه روی دیسک می‌نویسد. خروجی: `{name, path, size,
    media}`؛ `media` نوعِ رسانه است (image/video/audio/text/file).
    """
    dest = output_path(job, name)
    with open(dest, "wb") as fh:
        for chunk in fileobj.chunks() if hasattr(fileobj, "chunks") else iter(lambda: fileobj.read(1 << 20), b""):
            fh.write(chunk)
    return {"name": dest.name, "path": f"{job.dir_rel}/outputs/{dest.name}", "size": dest.stat().st_size,
            "media": _media_kind(dest.name)}


def _media_kind(name: str) -> str:
    """نوعِ رسانهٔ یک فایل از روی پسوند: image / video / audio / text / file."""
    ext = os.path.splitext(name)[1].lower()
    if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        return "image"
    if ext in (".mp4", ".webm", ".mov", ".mkv"):
        return "video"
    if ext in (".wav", ".mp3", ".ogg", ".flac", ".m4a"):
        return "audio"
    if ext in (".json", ".txt"):
        return "text"
    return "file"


def finish(job: ComputeJob, node: ComputeNode, ok: bool, error: str = "", meta: dict | None = None,
           outputs: list | None = None) -> ComputeJob:
    """پایانِ کار از سمتِ گره. اگر `ok`: فایل‌های پوشهٔ `outputs/` را فهرست می‌کند، `result` را
    می‌نویسد، وضعیت COMPLETED و پیشرفت ۱ می‌شود و آمارِ گره به‌روز می‌شود.
    اگر ناموفق: لغوشده ⇒ CANCELLED؛ تلاشِ باقی‌مانده و `meta.retryable` درست ⇒ دوباره QUEUED
    (روی هر گره)؛ وگرنه FAILED با پیامِ خطا.
    کارِ پایان‌یافته دوباره تغییر نمی‌کند. خروجی: همان کار.
    """
    call_with_retry(job.refresh_from_db)  # شمارهٔ تلاش و وضعیت باید تازه باشد، نه نسخهٔ در حافظه
    if job.final:
        return job
    now = timezone.now()
    if ok:
        found = []
        for p in sorted((job_root(job) / "outputs").iterdir()):
            if p.is_file():
                found.append({"name": p.name, "path": f"{job.dir_rel}/outputs/{p.name}", "size": p.stat().st_size,
                              "media": _media_kind(p.name)})
        declared = {o.get("name"): o for o in (outputs or []) if isinstance(o, dict)}
        for o in found:
            o.update({k: v for k, v in declared.get(o["name"], {}).items() if k not in ("path", "size")})
        job.result = {"outputs": found, "meta": meta or {}}
        job.state = ComputeJob.State.COMPLETED
        job.progress = 1.0
        job.message = "تمام شد"
        if job.claimed_at:
            job.run_s = round(max(0.0, (now - job.claimed_at).total_seconds()), 1)
    else:
        job.error = (error or "خطای نامشخص روی سرورِ پردازش")[:4000]
        if not job.cancel_requested and (meta or {}).get("node_not_ready"):
            # ۱۴۰۵/۰۹/۲۹: «گره آماده نیست» (سرویس بالا نیامد / مدل نیست یا در حالِ دانلود) تقصیرِ کار نیست ⇒ بی‌شمارشِ تلاش به صف
            from . import node_guard

            if node_guard.note_not_ready(job, node, meta or {}, now):
                _save(job)
                logger.warning("compute: %s handed back by %s (node not ready), no attempt charged", job.uid, node.name)
                return job
        if job.cancel_requested:
            job.state = ComputeJob.State.CANCELLED
        elif job.attempts < job.max_attempts and (meta or {}).get("retryable", True):
            # تلاشِ دوباره روی هر گره‌ای (همین یا دیگری)
            job.state = ComputeJob.State.QUEUED
            job.node = None
            job.claimed_at = None
            job.queued_at = now
            job.message = "تلاشِ دوباره پس از خطا: " + job.error[:120]
            _save(job)
            logger.warning("compute: %s failed on %s, requeued (attempt %s)", job.uid, node.name, job.attempts)
            return job
        else:
            job.state = ComputeJob.State.FAILED
        job.message = "ناموفق"
        if job.claimed_at:
            job.run_s = round(max(0.0, (now - job.claimed_at).total_seconds()), 1)
    job.finished_at = now
    _save(job)                       # اول خودِ کار (مهم‌ترین)، بعد آمارِ گره (فرعی)
    if ok:
        _note_success(node, job, now)
    return job


def _note_success(node: ComputeNode, job: ComputeJob, now) -> None:
    """شمارندهٔ کارهای انجام‌شده و میانگینِ زمان — فرعی است؛ قفلِ پایدارِ SQLite کارِ تمام‌شده را خراب نمی‌کند."""
    try:
        _bump_jobs_done(node)
        node.refresh_from_db()
        _learn_timing(node, job, now)
    except Exception as exc:  # noqa: BLE001
        if not is_lock_error(exc):
            raise
        logger.warning("compute: could not update node stats after %s (database locked)", job.uid)


def _learn_timing(node: ComputeNode, job: ComputeJob, now) -> None:
    """میانگینِ زمانِ هر نوعِ کار روی این گره (برای تخمین در پنل)."""
    if not job.claimed_at:
        return
    seconds = (now - job.claimed_at).total_seconds()
    stats = dict(node.stats or {})
    old = stats.get(job.kind) or {"seconds": seconds, "n": 0}
    n = old["n"] + 1
    stats[job.kind] = {"seconds": round((old["seconds"] * old["n"] + seconds) / n, 1), "n": n}
    node.stats = stats
    call_with_retry(node.save, update_fields=["stats"])


def cancel(job: ComputeJob, reason: str = "") -> None:
    """لغو در هر لحظه: در صف ⇒ همین حالا؛ روی گرهٔ زنده ⇒ گره با progress ِ بعدی می‌فهمد؛ روی گرهٔ خاموش ⇒ همین حالا
    (کسی نیست که تأیید کند) و گره وقتی برگشت از progress می‌فهمد و کار را ول می‌کند.
    `reason` (۱۴۰۵/۰۸/۲۱): چرا — در پیام و متنِ خطای کار می‌ماند تا پنل به‌جای «لغو شد» ِ خالی علتش را بگوید
    (شبِ ۰۸/۲۰ پنجاه کار فقط با «لغو شد» ماندند و معلوم نبود سایت از مهلت لغوشان کرده)."""
    if job.final:
        return
    why = (reason or "").strip() or "لغو شد"
    if not (job.error or "").strip():
        job.error = why
    if job.state == ComputeJob.State.QUEUED:
        job.state = ComputeJob.State.CANCELLED
        job.finished_at = timezone.now()
        job.message = why[:300]
        _save(job)
        _after_cancel(job)
        return
    node = job.node
    if node is None or not node.online:
        job.cancel_requested = True
        job.state = ComputeJob.State.CANCELLED
        job.finished_at = timezone.now()
        job.message = why[:300]
        _save(job)
        _after_cancel(job)
    else:
        job.cancel_requested = True
        job.message = why[:300]
        _save(job, ["cancel_requested", "message", "error"])


def _after_cancel(job: ComputeJob) -> None:
    """کارِ منتظرِ «Job»ِ کاربر بود (apps.compute.park) ⇒ خودِ Job هم لغو شود."""
    try:
        from . import park
        park.on_cancelled(job)
    except Exception as exc:  # noqa: BLE001 — لغوِ صف نباید بخاطرِ ردیفِ مالک بشکند
        logger.warning("compute: park cancel hook failed: %s", exc)


def requeue_stale() -> int:
    """کارِ گره‌ای که خاموش شد دوباره در صف می‌رود.

    صفِ ماندگار: اگر گرهٔ کار خاموش است (قطعِ اینترنت/خاموشی/ری‌استارت) این **تلاش حساب نمی‌شود** — کار بی‌صدا به صف
    برمی‌گردد و با وصل شدنِ گره ادامه می‌یابد. فقط «گرهٔ زنده ولی کار ساکت» (کارِ گیرکرده) و خطای واقعی از تلاش‌ها کم می‌کنند.
    اگر یک کار پشتِ‌سرهم گره را می‌کُشد (بیش از MAX_LOST_FREE بار) از آن به بعد قطع‌ها هم تلاش حساب می‌شوند تا حلقهٔ بی‌پایان نشود."""
    now = timezone.now()
    n = 0
    stale = ComputeJob.objects.filter(state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING]).select_related("node")
    for job in stale:
        last = job.heartbeat_at or job.claimed_at or job.created_at
        if (now - last).total_seconds() < job.lease_s:
            continue
        n += _requeue_one(job.pk, now)
    n += expire_overdue(now)
    return n


@retry_on_lock
def _requeue_one(pk, now) -> int:
    """یک کارِ بی‌خبر را به صف برمی‌گرداند (۱) یا کاری نمی‌کند (۰). تراکنشِ خودش را دارد و روی قفلِ SQLite تکرار می‌شود."""
    with transaction.atomic():
        fresh = ComputeJob.objects.select_for_update().get(pk=pk)
        if fresh.state not in (ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING):
            return 0
        node = fresh.node
        who = node.name if node else "?"
        node_gone = node is None or not node.online
        if fresh.cancel_requested:
            # لغو خواسته شده بود؛ دوباره در صف گذاشتنش یعنی کارِ مرده برای هیچ‌کس اجرا شود
            fresh.state = ComputeJob.State.CANCELLED
            fresh.node = None
            fresh.finished_at = now
            fresh.message = "لغو شد"
            fresh.save()
            cancelled = True
        else:
            cancelled = False
            if node_gone:
                fresh.lost_count += 1
                if fresh.lost_count <= MAX_LOST_FREE and fresh.attempts > 0:
                    fresh.attempts -= 1            # claim() یکی اضافه کرده بود؛ قطعِ گره تقصیرِ کار نیست
            if fresh.attempts < fresh.max_attempts:
                fresh.state = ComputeJob.State.QUEUED
                fresh.node = None
                fresh.claimed_at = None
                fresh.queued_at = now
                fresh.last_node_name = node.name if node else ""
                fresh.message = LOST_NODE_TEXT if node_gone else f"سرورِ پردازشِ {who} بی‌خبر ماند؛ دوباره در صف"
            else:
                fresh.state = ComputeJob.State.FAILED
                fresh.error = f"سرورِ پردازشِ {who} وسطِ کار بی‌خبر ماند و تلاش‌ها تمام شد."
                fresh.finished_at = now
                fresh.message = "ناموفق"
            fresh.save()
    if cancelled:
        _after_cancel(fresh)
    return 1


_expire_checked = 0.0


def expire_overdue(now=None, force: bool = False) -> int:
    """سقفِ انتظار (اختیاری، پیش‌فرض خاموش): کارِ منتظرِ گره بیش از سقف در صف ماند ⇒ ناموفق.
    سقفِ هر کار `max_wait_s` است؛ اگر ۰ بود «سقفِ انتظارِ کارها» در تنظیماتِ سرورهای پردازش (ساعت؛ ۰ = هرگز)."""
    global _expire_checked
    mono = time.monotonic()
    if not force and mono - _expire_checked < 30:
        return 0
    _expire_checked = mono
    now = now or timezone.now()
    try:
        from .models import ComputeSettings
        global_s = int(ComputeSettings.get().max_wait_hours or 0) * 3600
    except Exception:  # noqa: BLE001 — جدول هنوز نیست
        global_s = 0
    q = Q(max_wait_s__gt=0)
    if global_s:
        q |= Q(max_wait_s=0)
    n = 0
    for job in ComputeJob.objects.filter(state=ComputeJob.State.QUEUED).filter(q):
        limit = job.max_wait_s or global_s
        # دانلودِ زمان‌بندی‌شده منتظرِ ساعتِ خودش است، نه منتظرِ سرور: تا وقتِ شروع / بازشدنِ بازه سقفِ انتظار نمی‌شمارد
        if (job.not_before and job.not_before > now) or (job.window and not in_window(job.window, now)):
            continue
        since = job.queued_at or job.created_at
        if job.not_before and job.not_before > since:
            since = job.not_before
        if not limit or (now - since).total_seconds() < limit:
            continue
        from . import node_guard as _ng           # ۱۴۰۵/۰۹/۳۰: کارِ منتظرِ دیسکِ سایت دلیلِ درستِ خودش را می‌گیرد
        waited_for = "آزاد شدنِ جای دیسکِ سایت" if _ng.site_disk_need(job) else "روشن شدنِ سرورِ پردازش"
        updated = call_with_retry(ComputeJob.objects.filter(pk=job.pk, state=ComputeJob.State.QUEUED).update,
            state=ComputeJob.State.FAILED, finished_at=now, message="ناموفق",
            error=f"کار بیش از {max(1, limit // 3600)} ساعت منتظرِ {waited_for} ماند و مهلتِ انتظار تمام شد.")
        if updated:
            job.refresh_from_db()
            try:
                from . import park
                park.on_expired(job)
            except Exception as exc:  # noqa: BLE001
                logger.warning("compute: park expire hook failed: %s", exc)
            n += 1
    n += expire_unowned(now)
    try:
        from . import node_guard

        pins = node_guard.release_pins(now)    # ۱۴۰۵/۰۹/۲۹: آزمونِ گرهٔ خاموش لغو، کارِ واقعیِ سنجاق‌شده به هر گرهٔ توانا
        n += pins["cancelled"] + pins["released"]
    except Exception as exc:  # noqa: BLE001 — آزاد کردنِ سنجاق‌ها نباید نگه‌داریِ صف را بخواباند
        logger.warning("compute: release_pins failed: %s", exc)
    return n


_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def default_ttl_s(job) -> int:
    """عمرِ پیش‌فرضِ کارِ منتظرِ بی‌صاحب (ثانیه)؛ ۰ = این کار TTL ندارد. کارِ فروشگاه/کارِ اصلی و «کارِ منتظر» (wait.node) هرگز با TTL نمی‌میرند:
    آن‌ها صفِ ماندگارِ واقعی‌اند. فرمِ آزمایشِ پنل و آزمونِ خودکار ۲۴ ساعت، بقیه (دانلودِ مدل، خواندنِ اینستاگرام …) ۷ روز."""
    from .park import PARK_KIND

    if job.kind == PARK_KIND or not is_unowned(job):
        return 0
    if is_system_origin(job.origin) or job.origin == "panel":
        return UNOWNED_TEST_TTL_S
    return UNOWNED_TTL_S


def _ttl_text(seconds: int) -> str:
    """مدتِ ماندگاری را به متنِ فارسیِ «N ساعت / N روز» با رقمِ فارسی تبدیل می‌کند.
    ورودی: seconds: int؛ خروجی: str.
    """
    seconds = int(seconds)
    text = ("%d ساعت" % max(1, seconds // 3600)) if seconds < 2 * 86400 else ("%d روز" % (seconds // 86400))
    return text.translate(_FA_DIGITS)


def expire_unowned(now=None) -> int:
    """کارِ منتظرِ بی‌صاحب (نه فروشگاه، نه کارِ اصلی) که از عمرش گذشته با یادداشتِ فارسی لغو می‌شود، تا آزمایش‌های فراموش‌شده در
    صف نماند و روزی که سرور روشن شد اول آن‌ها روی کارتِ مالک اجرا نشوند. دانلودِ زمان‌بندی‌شده تا وقتِ شروعش نمی‌شمارد."""
    now = now or timezone.now()
    n = 0
    rows = ComputeJob.objects.filter(state=ComputeJob.State.QUEUED, store__isnull=True, job_ref__isnull=True)
    for job in rows:
        ttl = default_ttl_s(job)
        if not ttl:
            continue
        if (job.not_before and job.not_before > now) or (job.window and not in_window(job.window, now)):
            continue
        since = job.queued_at or job.created_at
        if job.not_before and job.not_before > since:
            since = job.not_before
        if (now - since).total_seconds() < ttl:
            continue
        fresh = ComputeJob.objects.filter(pk=job.pk).first()
        if fresh is None or fresh.state != ComputeJob.State.QUEUED:
            continue
        cancel(fresh, "منقضی شد: بیش از %s در صفِ سرورِ پردازش ماند و کسی منتظرِ نتیجه‌اش نبود." % _ttl_text(ttl))
        n += 1
    return n


def summary() -> dict:
    """شمارشِ کوتاه برای هدرِ پنل: تعدادِ گره‌ها، آنلاین‌ها، توانایی‌های روشن (فقط پرچم‌های درست)،
    کارهای در صف (بدونِ آزمونِ خودکار و کارِ بی‌صاحبِ قدیمی) و کارهای در حالِ اجرا.
    """
    nodes = list(ComputeNode.objects.filter(enabled=True))
    online = [n for n in nodes if n.online]
    caps = {}
    for n in online:
        for k, v in (n.capabilities or {}).items():
            if v is True and not k.endswith("_stale") and k != "ollama_pull":  # فقط پرچم‌ها (نه «ollama_pull»: ویژگیِ عامل است)؛ slots (عدد)، comfy_nodes/ollama_models (فهرست) و gpu (متن) قابلیت نیستند
                caps[k] = caps.get(k, 0) + 1
    return {"nodes": len(nodes), "online": len(online), "capabilities": caps,
            # همان شمارشِ نشانِ هدر: آزمونِ خودکار و کارِ بی‌صاحبِ قدیمی تقاضای واقعی نیستند (queue.summary)
            "queued": ComputeJob.objects.filter(state=ComputeJob.State.QUEUED).exclude(demand_excluded_q()).count(),
            "running": ComputeJob.objects.filter(state__in=["CLAIMED", "RUNNING"]).count()}
