# -*- coding: utf-8 -*-
"""«الان چه کاری انجام می‌شود» — سمتِ سایت (۱۴۰۵/۰۹/۲۸، عاملِ ۲٫۴۵).

خواستهٔ مالک (۰۹/۲۶ و ۰۹/۲۸): «روی سیستم‌های پردازش یک رابط می‌خواهم که پردازش و کارهایی که انجام می‌شود و حتی ریموت‌هایی که زده
می‌شود را دید و کنترل کرد؛ نمی‌دانیم هر پردازش برای چیست و گیج می‌شویم.» صفحهٔ محلی روی خودِ کامپیوتر است (processing/now_page.py)؛
این فایل دو چیز به آن و به پنل می‌دهد:
  ۱) صفِ همین گره از دیدِ سایت (با توکنِ گره): کارهای در حالِ اجرای همین گره، کارهای منتظری که همین گره می‌تواند بگیرد (با دلیلِ
     انتظار) و ۲۰ کارِ تمام‌شدهٔ اخیرِ خودش — هر ردیف با «برای چه» (`purpose_fa`) ِ فارسی؛ هرگز متن/درخواستِ کامل (حداکثر ~۸۰ نویسه)
     و هرگز کارهای در حالِ اجرای گره‌های دیگر.
  ۲) کارتِ «الان» ِ پنل: عامل هر ۱۵–۶۰ ثانیه عکسِ فشرده می‌فرستد (`store_snapshot`) و کنترل‌هایی که کارکنان زده‌اند را می‌گیرد؛
     نتیجهٔ هر کنترل دورِ بعد برمی‌گردد. ذخیره در فایل (نه دیتابیس؛ بی‌مهاجرت): <NM_DATA_DIR>/node-now/<name>.json
  ۳) «برگرداندن به صف» به خواستِ مالکِ گره (`requeue_by_node`): بی آن‌که یک تلاش حساب شود.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import queue as QV
from . import services as SV
from .dbretry import retry_on_lock
from .models import ComputeJob, ComputeNode

S = ComputeJob.State

#: نسخه‌ای از عامل که صفحهٔ «الان» و کنترل‌ها را دارد (در زمانِ استقرار با نسخهٔ تازهٔ عامل پر می‌شود؛ فقط برای پیام)
MIN_AGENT = (2, 45)

#: «برای چه»: منشأ (origin) ِ کار ⇒ توضیحِ فارسی (همان متن‌های نمونهٔ اولیهٔ nmnow_snap.py، حالا درونِ NM)
ORIGIN_FA = {
    "ollama": "متن‌نویسیِ هوشِ مصنوعی برای یک فروشگاه (کپشن، پست، بایو، پاسخ به مشتری…)",
    "selftest": "آزمونِ خودکارِ سرورِ پردازش (سایت مطمئن می‌شود همه‌چیز کار می‌کند؛ برای هیچ مشتری‌ای نیست)",
    "selftest-looks": "آزمونِ خودکار: نمونه‌تصویرِ سبک‌ها", "selftest-thumbbg": "آزمونِ خودکار: پس‌زمینهٔ تصویرِ کوچک",
    "multiangle-selftest": "آزمونِ خودکار: چندزاویه",
    "looksample": "نمونه‌تصویرِ «سبک‌ها» (کاربر در سایت سبک‌های ظاهری را می‌بیند)",
    "thumbbg": "پس‌زمینهٔ تصویرِ کوچکِ پست/ویدیو",
    "motion": "ساختِ ویدیوی موشن برای پستِ یک فروشگاه", "audio_studio": "استودیوی صدا: گفتار/موسیقی که کاربر در سایت خواسته",
    "brandchar": "تصویرِ شخصیتِ برندِ یک فروشگاه", "design": "ابزارِ طراحی (ارائه/اسلاید به ویدیو)",
    "up3d": "ویدیوی سه‌بعدیِ محصول", "igtrends": "خواندنِ ترندهای اینستاگرام برای ایده‌دادن به فروشگاه",
    "growth_crawler": "مشتری‌یاب: خواندنِ سایت‌ها", "photoedit": "ویرایشِ عکسِ محصول که کاربر خواسته",
    "photomatting": "جداسازیِ پس‌زمینهٔ عکسِ محصول", "multiangle": "چندزاویه: زاویه‌های تازه از عکسِ محصول",
    "voice_models": "دانلودِ مدل‌های صدا", "ai_models": "دانلودِ مدلِ هوشِ مصنوعی", "downloads": "دانلودِ مدل‌ها",
    "gpu-setup": "راه‌اندازیِ سرورِ پردازش", "panel": "از پنلِ مدیریت (دستیِ مدیر)",
    "deferred": "کارِ عقب‌افتاده که منتظرِ روشن شدنِ سرورِ پردازش بود", "park": "کارِ منتظرِ سرورِ پردازش",
    "comfyui": "تولیدِ تصویر/ویدیو با ComfyUI", "pron_eval": "سنجشِ تلفظ", "pron_listen": "شنیدنِ نمونهٔ تلفظ", "regen": "ساختِ دوباره به خواستِ کاربر",
}
_SECRET = re.compile(r"(?i)((?:token|password|secret|api[_-]?key|key)\s*[=:]\s*)\S+")


def _short(text, n=80) -> str:
    """متن را کوتاه و بی‌راز می‌کند (برای نشان دادنِ بخشی از درخواست).

    ورودی: text، n؛ خروجی: str.
    """
    s = _SECRET.sub(r"\1***", re.sub(r"\s+", " ", str(text or "")).strip())
    return s if len(s) <= n else s[: n - 1] + "…"


def purpose_fa(job: ComputeJob, row: dict | None = None) -> str:
    """«این کار برای چیست؟» به فارسی: منشأ + فروشگاه + کارِ فروشگاه + عنوان/مدل + اولِ متن (حداکثر ۸۰ نویسه).

    ورودی: job، row (ردیفِ job_row برای نامِ فروشگاه)؛ خروجی: str (هرگز انگلیسیِ خامِ منشأ نیست).
    """
    p = job.payload if isinstance(job.payload, dict) else {}
    bits = []
    o = job.origin or ""
    if o in ORIGIN_FA:
        bits.append(ORIGIN_FA[o])
    elif o:
        bits.append("از بخشی از سایت (%s)" % _short(o, 30))
    else:
        bits.append(QV.kind_label(job.kind))
    store = (row or {}).get("store") if row else (job.store.name if job.store_id and getattr(job, "store", None) else None)
    if store:
        bits.append("فروشگاه: " + _short(store, 50))
    if job.job_ref:
        try:
            from apps.jobs.models import Job

            sj = Job.objects.filter(pk=job.job_ref).only("type").first()
            if sj:
                bits.append("کارِ فروشگاه #%s: %s" % (QV.fa(sj.pk), sj.get_type_display()))
        except Exception:  # noqa: BLE001 — نبودِ کارِ فروشگاه نباید صف را بیندازد
            pass
    for k, lab in (("title", "عنوان"), ("model", "مدل"), ("engine", "موتور"), ("profile", "پروفایل"), ("project", "پروژه")):
        v = p.get(k)
        if isinstance(v, (str, int)) and not isinstance(v, bool) and str(v).strip():
            bits.append("%s: %s" % (lab, _short(v, 60)))
    if job.kind.startswith("voice.") and isinstance(p.get("text"), str) and p["text"].strip():
        bits.append("متن: «%s»" % _short(p["text"], 70))
    if job.kind == "voice.music" and isinstance(p.get("prompt"), str):
        bits.append("موسیقی: «%s»" % _short(p["prompt"], 70))
    if job.kind.startswith("ollama.") and isinstance(p.get("prompt"), str) and p["prompt"].strip():
        bits.append("درخواست: «%s»" % _short(p["prompt"].strip().splitlines()[0], 80))
    return " — ".join(bits)


KEEP = ("uid", "short_id", "kind", "kind_label", "title", "state", "state_label", "status_text", "wait_reason", "position",
        "waiting_text", "system", "background", "attempts", "max_attempts", "progress", "message", "origin", "store", "run_s",
        "waited_s", "capability", "model")


def slim(job: ComputeJob, row: dict) -> dict:
    """ردیفِ کوچکِ صف برای صفحهٔ «الان» (بی ورودی/خروجی/مسیرِ فایل).

    ورودی: job، row (job_row)؛ خروجی: dict.
    """
    d = {k: row.get(k) for k in KEEP}
    for k in ("created", "claimed", "finished", "queued_at"):
        v = row.get(k)
        d[k] = v.isoformat() if v else None
    err = (row.get("error") or "").strip()
    d["error"] = _short(err.splitlines()[-1], 200) if err else ""
    d["message"] = _short(d.get("message"), 160)
    d["purpose_fa"] = purpose_fa(job, row)
    return d


def node_queue(node: ComputeNode, waiting_limit: int = 30) -> dict:
    """صفِ همین گره برای صفحهٔ محلی: در حالِ اجرا روی خودش، منتظرهایی که خودش می‌تواند بگیرد (با دلیل)، ۲۰ تمام‌شدهٔ اخیرِ خودش.

    ورودی: node، waiting_limit؛ خروجی: dict {at, node, paused, running, waiting, recent, counts}.
    """
    now = timezone.now()
    nodes = QV._nodes()
    queued = list(ComputeJob.objects.filter(state=S.QUEUED).only("id", "priority", "created_at", "kind", "payload"))
    positions = QV._positions(queued)
    out = {"at": now.isoformat(), "node": node.name, "running": [], "waiting": [], "recent": []}
    for j in ComputeJob.objects.filter(node=node, state__in=[S.CLAIMED, S.RUNNING]).select_related("node", "store").order_by("-claimed_at")[:10]:
        out["running"].append(slim(j, QV.job_row(j, now, nodes, positions)))
    n = 0
    for j in ComputeJob.objects.filter(state=S.QUEUED).select_related("node", "store").order_by("priority", "created_at")[:400]:
        wanted = j.node_wanted or ""
        if wanted and not wanted.startswith(("~", "__")) and wanted != node.name:
            continue                                   # سنجاق‌شده به گرهٔ دیگر: مالِ این گره نیست
        if not QV.node_takes(node, j.kind) and j.kind != QV.PARK_KIND:
            continue
        out["waiting"].append(slim(j, QV.job_row(j, now, nodes, positions)))
        n += 1
        if n >= waiting_limit:
            break
    since = now - timedelta(days=2)
    for j in ComputeJob.objects.filter(node=node, state__in=ComputeJob.FINAL, finished_at__gte=since).select_related("node", "store").order_by("-finished_at")[:20]:
        out["recent"].append(slim(j, QV.job_row(j, now, nodes, positions)))
    out["counts"] = {"running": len(out["running"]), "waiting": len(out["waiting"]), "recent": len(out["recent"])}
    return out


# ───────────────────────────── برگرداندن به صف (خواستِ مالکِ گره)

@retry_on_lock
def requeue_by_node(job: ComputeJob, node: ComputeNode, delay_s: int = 120) -> bool:
    """کارِ در حالِ اجرای همین گره را بی آن‌که تلاش حساب شود به صف برمی‌گرداند؛ delay_s ثانیه بعد دوباره گرفتنی است.

    ورودی: job، node، delay_s (۰ تا ۱۸۰۰)؛ خروجی: True اگر برگشت، False اگر کار مالِ این گره/در حالِ اجرا نبود.
    اثر: نوشتن در دیتابیس (تراکنشِ خودش).
    """
    now = timezone.now()
    delay_s = max(0, min(int(delay_s or 0), 1800))
    with transaction.atomic():
        fresh = ComputeJob.objects.select_for_update().get(pk=job.pk)
        if fresh.node_id != node.pk or fresh.state not in (S.CLAIMED, S.RUNNING):
            return False
        if fresh.cancel_requested:
            fresh.state = S.CANCELLED
            fresh.finished_at = now
            fresh.message = "لغو شد"
        else:
            fresh.state = S.QUEUED
            if fresh.attempts > 0:
                fresh.attempts -= 1                    # برگشت به خواستِ مالک تقصیرِ کار نیست
            fresh.node = None
            fresh.claimed_at = None
            fresh.queued_at = now
            fresh.progress = 0.0
            fresh.last_node_name = node.name
            if delay_s:
                fresh.not_before = now + timedelta(seconds=delay_s)
            fresh.message = ("سرورِ پردازشِ «%s» آن را به خواستِ مالکش به صف برگرداند" % node.name)[:300]
        fresh.save()
    return True


# ───────────────────────────── کارتِ «الان» ِ پنل: عکسِ فشرده + کنترل‌های کارکنان

#: کنترل‌های مجاز (همان کلیدهای processing/now_info.ACTIONS؛ آزمونِ tests_now برابری را می‌سنجد) ⇒ (عنوان، اثر)
ACTIONS = {
    "node.pause": ("مکثِ کلِ سرورِ پردازش (حالتِ بازی)", "کارِ تازه برداشته نمی‌شود، مدل‌ها از کارتِ گرافیک بیرون می‌روند و دانلودها مکث می‌کنند؛ کارهای در حالِ اجرا به صف برمی‌گردند. با «ادامه» یا پایانِ زمان، همه‌چیز خودکار برمی‌گردد."),
    "node.resume": ("ادامهٔ کارِ سرورِ پردازش", "سرور دوباره کار از صف برمی‌دارد و دانلودها ادامه پیدا می‌کنند."),
    "job.pause": ("مکثِ این کار", "کار در گامِ بعدیِ گزارشِ پیشرفت می‌ایستد (حداکثر ۳۰ دقیقه؛ بعد خودش ادامه می‌دهد)."),
    "job.resume": ("ادامهٔ این کار", "کار از همان‌جا ادامه پیدا می‌کند."),
    "job.cancel": ("لغوِ این کار", "کار متوقف و «لغوشده» ثبت می‌شود؛ صاحبِ کار باید دوباره درخواست بدهد."),
    "job.requeue": ("برگرداندن به صف", "کار رها می‌شود و بی آن‌که یک «تلاش» حساب شود به صف برمی‌گردد (دو دقیقه بعد دوباره گرفتنی است)."),
    "instai.pause": ("مکثِ InstAI", "برنامهٔ InstAI روی آن کامپیوتر کارِ تازه برنمی‌دارد و کارِ فعلی‌اش به صفِ سایتِ InstAI برمی‌گردد. کارهای NMarketing ادامه دارند."),
    "instai.resume": ("ادامهٔ InstAI", "InstAI دوباره از صفِ سایتش کار برمی‌دارد."),
    "download.pause": ("مکثِ دانلودِ مدل‌ها", "دانلود تمیز متوقف می‌شود؛ فایل‌های نیمه‌کاره می‌مانند."),
    "download.resume": ("ادامهٔ دانلودِ مدل‌ها", "دانلودِ مکث‌شده از همان‌جا ادامه پیدا می‌کند."),
    "autopilot.pause": ("مکثِ این کارِ پس‌زمینه", "این کارِ خودگردان متوقف می‌شود و تا «ادامه» دوباره شروع نمی‌شود."),
    "autopilot.resume": ("ادامهٔ این کارِ پس‌زمینه", "خودگردان در نوبتِ بعدی آن را دوباره شروع می‌کند."),
    "program.stop": ("بستنِ این برنامه", "برنامه‌ای که NM اجرا کرده بسته می‌شود؛ اگر کاری لازمش داشته باشد دوباره باز می‌شود."),
    "model.unload": ("خالی کردنِ حافظهٔ کارتِ گرافیک", "مدل از حافظهٔ کارتِ گرافیک بیرون می‌رود؛ کارِ بعدیِ همان نوع چند ثانیه دیرتر شروع می‌شود."),
    "remote.disconnect": ("قطعِ این اتصال", "این نشستِ راه‌دور همین حالا قطع می‌شود."),
    "remote.block": ("بستنِ موقتِ دسترسیِ راه‌دور", "اتصالِ مستقیم از شبکه (SSH، Remote Desktop، RustDesk، VNC) موقتاً بسته می‌شود و پس از زمانِ انتخابی (پیش‌فرض ۱ ساعت) خودکار باز می‌شود. تونلِ پیوندِ NM جداست."),
    "remote.allow": ("بازکردنِ دوبارهٔ دسترسی", "قاعدهٔ بستن برداشته می‌شود."),
    "link.pause": ("مکثِ تونلِ پیوندِ NM", "هشدار: تا پایانِ زمان، پشتیبانیِ NM به آن کامپیوتر راهی ندارد. کارهای سایت ادامه دارند. پس از زمانِ انتخابی (حداکثر ۴ ساعت) خودکار وصل می‌شود."),
    "link.resume": ("وصلِ دوبارهٔ تونلِ پیوند", "تونل همین حالا دوباره روشن می‌شود."),
    "diagnose": ("چرا کند است؟", "فقط بررسی است و چیزی را تغییر نمی‌دهد."),
}
MAX_MINUTES = {"remote.block": 24 * 60, "link.pause": 4 * 60, "node.pause": 12 * 60, "instai.pause": 12 * 60, "job.pause": 30}
DEFAULT_MINUTES = {"remote.block": 60, "link.pause": 60, "node.pause": 0, "instai.pause": 0, "job.pause": 30}
MAX_PENDING = 10
PENDING_TTL_S = 10 * 60          # کنترلی که گره در ۱۰ دقیقه برنداشت/جواب نداد ⇒ «بی‌جواب»
WATCH_S = 120                    # پنل در ۲ دقیقهٔ اخیر نگاه کرده ⇒ گره هر ۱۵ ثانیه می‌فرستد
SNAPSHOT_MAX = 16000


class NowError(Exception):
    """خطای درخواستِ کنترل (پیامِ فارسی برای پنل)."""


def check_action(action: str, args) -> dict:
    """کنترلِ پنل را می‌سنجد و پاک می‌کند (همان قاعدهٔ now_info.check_action روی گره).

    ورودی: action، args؛ خروجی: args ِ پاک؛ خطا: NowError.
    """
    if action not in ACTIONS:
        raise NowError("این کنترل شناخته نیست.")
    a = args if isinstance(args, dict) else {}
    clean = {}
    for k in ("uid", "id", "key", "name", "service", "model"):
        if a.get(k) is not None:
            v = str(a[k])[:120]
            if not re.fullmatch(r"[\w.:\-/@ ]*", v):
                raise NowError("شناسهٔ نامعتبر.")
            clean[k] = v
    if a.get("pid") is not None:
        try:
            clean["pid"] = int(a["pid"])
        except (TypeError, ValueError):
            raise NowError("شمارهٔ برنامه نامعتبر است.") from None
    if action in MAX_MINUTES:
        try:
            m = int(a.get("minutes", DEFAULT_MINUTES[action]))
        except (TypeError, ValueError):
            raise NowError("زمان نامعتبر است.") from None
        if m < 0 or (m == 0 and action not in ("node.pause", "instai.pause")):
            m = DEFAULT_MINUTES[action] or 60
        clean["minutes"] = min(m, MAX_MINUTES[action])
    if action == "link.pause":
        if a.get("i_understand") is not True:
            raise NowError("برای مکثِ تونلِ پیوند باید هشدار را بخوانید و تیکِ «می‌دانم» را بزنید.")
        clean["i_understand"] = True
    if action in ("node.pause", "instai.pause"):
        clean["requeue"] = bool(a.get("requeue", True))
    if action.startswith("job.") and not clean.get("uid"):
        raise NowError("کدام کار؟")
    if action == "remote.disconnect" and not clean.get("id"):
        raise NowError("کدام اتصال؟")
    if action == "program.stop" and not (clean.get("key") or clean.get("pid")):
        raise NowError("کدام برنامه؟")
    if action.startswith("autopilot.") and not clean.get("name"):
        raise NowError("کدام کارِ پس‌زمینه؟")
    return clean


def _safe(name: str) -> str:
    """نامِ گره برای نامِ فایل.

    ورودی: name؛ خروجی: str.
    """
    return re.sub(r"[^A-Za-z0-9._-]", "_", name or "")[:60] or "node"


def _path(node: ComputeNode):
    """مسیرِ فایلِ «الان» ِ گره.

    ورودی: node؛ خروجی: Path.
    """
    d = SV.data_root() / "node-now"
    d.mkdir(parents=True, exist_ok=True)
    return d / ("%s.json" % _safe(node.name))


@contextmanager
def _locked(node: ComputeNode):
    """قفلِ فایلی برای خواندن-تغییر-نوشتنِ فایلِ گره (همگام‌سازیِ گره و کلیکِ کارکنان هم‌زمان نشوند).

    ورودی: node؛ خروجی: (مسیر، دادهٔ فعلی) — نوشتن با _write.
    """
    p = _path(node)
    with open(str(p) + ".lock", "a+") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
            yield p, data
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def _write(p, data: dict) -> None:
    """نوشتنِ اتمیِ فایلِ گره.

    ورودی: p، data.
    """
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, default=str)
    os.replace(tmp, p)


def _expire(data: dict, now: float) -> None:
    """کنترل‌های بی‌جوابِ کهنه را به «نتیجه‌ها» با وضعِ expired می‌برد.

    ورودی: data، now.
    """
    keep = []
    for a in data.get("pending") or []:
        if now - float(a.get("at") or 0) > PENDING_TTL_S:
            data.setdefault("results", []).insert(0, {**a, "state": "expired", "ok": False, "done_at": now,
                                                      "text": "سرورِ پردازش در ۱۰ دقیقه جواب نداد (خاموش یا بی‌اینترنت بود)."})
        else:
            keep.append(a)
    data["pending"] = keep
    data["results"] = (data.get("results") or [])[:20]


def request_action(node: ComputeNode, action: str, args, by: str) -> dict:
    """کارمند در پنل یک کنترل زد: سنجیده و برای همگام‌سازیِ بعدیِ گره صف می‌شود.

    ورودی: node، action، args، by (نامِ کاربری)؛ خروجی: ردیفِ کنترل؛ خطا: NowError.
    """
    clean = check_action(action, args)
    now = time.time()
    with _locked(node) as (p, data):
        _expire(data, now)
        if len(data.get("pending") or []) >= MAX_PENDING:
            raise NowError("چند کنترلِ قبلی هنوز به سرورِ پردازش نرسیده؛ کمی صبر کنید.")
        row = {"id": uuid.uuid4().hex[:16], "action": action, "args": clean, "by": (by or "کارمند")[:60], "at": now,
               "title": ACTIONS[action][0], "state": "pending"}
        data.setdefault("pending", []).append(row)
        data["watch_until"] = now + WATCH_S
        _write(p, data)
    return row


def store_snapshot(node: ComputeNode, snapshot, done) -> dict:
    """گره عکسِ فشرده و نتیجهٔ کنترل‌های قبلی را فرستاد: ذخیره، و کنترل‌های تازه (یک بار) به گره داده می‌شود.

    ورودی: node، snapshot (dict)، done ([{id, ok, text}])؛ خروجی: {"actions": [...], "watch": bool}.
    """
    now = time.time()
    snap = snapshot if isinstance(snapshot, dict) else {}
    raw = json.dumps(snap, ensure_ascii=False, default=str)
    if len(raw.encode("utf-8")) > SNAPSHOT_MAX:
        snap = {"too_big": True, "at": snap.get("at"), "version": snap.get("version"), "paused": snap.get("paused"),
                "running": (snap.get("running") or [])[:5]}
    with _locked(node) as (p, data):
        results = {str(d.get("id")): d for d in (done if isinstance(done, list) else []) if isinstance(d, dict)}
        keep = []
        for a in data.get("pending") or []:
            r = results.get(a.get("id"))
            if r is not None:
                data.setdefault("results", []).insert(0, {**a, "state": "done", "ok": bool(r.get("ok")),
                                                          "text": _short(r.get("text"), 400), "done_at": now})
            else:
                keep.append(a)
        data["pending"] = keep
        _expire(data, now)
        out = []
        for a in data["pending"]:
            if a.get("state") == "pending":
                a["state"] = "sent"
                a["sent_at"] = now
                out.append({"id": a["id"], "action": a["action"], "args": a.get("args") or {}, "by": a.get("by")})
        data["snapshot"] = snap
        data["snapshot_at"] = now
        _write(p, data)
        watch = now < float(data.get("watch_until") or 0)
    return {"actions": out, "watch": watch}


def supported(node: ComputeNode) -> bool:
    """عاملِ گره صفحهٔ «الان» را دارد؟ فقط از روی توانمندیِ now_page که خودِ عامل گزارش می‌کند
    (نه شمارهٔ نسخه: لاین‌های دیگر هم نسخهٔ عامل را بالا می‌برند). MIN_AGENT فقط برای پیامِ «با به‌روزرسانی می‌رسد» است.

    ورودی: node؛ خروجی: bool.
    """
    caps = node.capabilities or {}
    return bool(caps.get("now_page"))


def panel_view(node: ComputeNode, watch: bool = True) -> dict:
    """دادهٔ کارتِ «الان» برای پنل: آخرین عکسِ گره، کنترل‌های در راه و نتیجه‌ها، کاتالوگِ کنترل‌ها و صفِ همین گره.

    ورودی: node، watch (پنل نگاه می‌کند ⇒ گره تندتر بفرستد)؛ خروجی: dict.
    """
    now = time.time()
    with _locked(node) as (p, data):
        _expire(data, now)
        if watch:
            data["watch_until"] = now + WATCH_S
        _write(p, data)
    caps = node.capabilities or {}
    at = data.get("snapshot_at")
    return {
        "node": {"id": node.pk, "name": node.name, "online": node.online, "agent": caps.get("agent") or "",
                 "supported": supported(node), "min_agent": ".".join(str(x) for x in MIN_AGENT),
                 "now_page": caps.get("now_page") or {}, "paused": caps.get("paused") or None},
        "snapshot": data.get("snapshot") or None, "snapshot_at": at, "age_s": (now - float(at)) if at else None,
        "pending": data.get("pending") or [], "results": (data.get("results") or [])[:10],
        "catalog": {k: {"title": v[0], "effect": v[1]} for k, v in ACTIONS.items()},
        "limits": {"max": MAX_MINUTES, "default": DEFAULT_MINUTES},
        "queue": node_queue(node, waiting_limit=10),
    }
