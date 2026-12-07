"""منطقِ دامنهٔ بخشِ تجارت: ساختِ پرونده و برنامهٔ مرحله‌ها، ماشینِ مرحله، شماره‌گذاری، محموله، اعتبار اسنادی، تعهدِ ارزی، نرخ و تعرفه.

لایهٔ API (views.py) فقط ورودی را می‌خواند و این توابع را صدا می‌زند؛ تمامِ قاعده‌های «چه وقت مرحله تمام می‌شود» این‌جاست تا آزمون‌پذیر باشد.
خطای قابل‌نمایش به کاربر: `StageError`/`TradeError` با پیامِ فارسی و کد.
"""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.common.versioning import gregorian_to_jalali

from . import params, stages as st, textnorm
from .models_core import (
    DOC_OK, CommitmentSettlement, ComplianceItem, CurrencyCommitment, Deal, DealDocument, DealEvent, DealStage, DealTask,
    ExchangeRate, LcDocument, LetterOfCredit, Shipment, ShipmentMilestone, TariffEntry,
)
from .models_ref import Currency


class TradeError(Exception):
    """خطای منطقیِ بخشِ تجارت با کدِ ماشینی و پیامِ فارسی؛ API آن را به پاسخِ ۴۰۰ تبدیل می‌کند."""

    def __init__(self, message: str, code: str = "trade", data: dict | None = None):
        """ورودی: پیام، کد، و دادهٔ کمکی (مثلاً فهرستِ موانع)."""
        super().__init__(message)
        self.message, self.code, self.data = message, code, data or {}


class StageError(TradeError):
    """خطای ماشینِ مرحله (مثلاً «برای تمام‌کردنِ مرحله این موارد کم است»)."""


# ------------------------------------------------------------------ تاریخ و شماره

def jalali_year(day: dt.date | None = None) -> int:
    """سالِ جلالیِ یک تاریخِ میلادی (پیش‌فرض امروز)."""
    day = day or timezone.localdate()
    return gregorian_to_jalali(day.year, day.month, day.day)[0]


def jalali_text(day: dt.date | None) -> str:
    """تاریخ به‌صورتِ «۱۴۰۵/۰۹/۱۲» (ارقامِ لاتین)؛ None ⇒ رشتهٔ خالی."""
    if not day:
        return ""
    jy, jm, jd = gregorian_to_jalali(day.year, day.month, day.day)
    return f"{jy:04d}/{jm:02d}/{jd:02d}"


_TO_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa_digits(value) -> str:
    """هر مقدار (عدد یا متنِ دارای رقم) ⇒ همان با رقم‌های فارسی. برای جمله‌هایی که خودِ سرور می‌سازد (هشدار، تاریخچه) تا «تا 5 روزِ دیگر» نیاید.

    فقط برای عددهایی صدا بزنید که خودِ ما حساب کرده‌ایم؛ شناسه‌ها (شمارهٔ پرونده، SWIFT، کوتاژ) باید لاتین بمانند تا قابلِ جست‌وجو باشند.
    """
    return str(value).translate(_TO_FA_DIGITS)


def fa_amount(value) -> str:
    """مبلغ ⇒ «۵٬۰۰۰» (جداکنندهٔ هزارگان، اعشارِ بی‌صفرِ انتها و رقم‌های فارسی). ورودی: Decimal/عدد/رشته؛ نامعتبر ⇒ همان متن با رقمِ فارسی."""
    try:
        d = Decimal(str(value)).normalize()
    except Exception:  # noqa: BLE001 - هر ورودیِ نامعتبر فقط به متن برمی‌گردد
        return fa_digits(value)
    text = f"{d:f}"
    whole, _, frac = text.partition(".")
    neg = whole.startswith("-")
    whole = whole.lstrip("-")
    grouped = re.sub(r"(?<=\d)(?=(\d{3})+$)", "٬", whole)
    out = ("-" if neg else "") + grouped + (f"٫{frac}" if frac else "")
    return fa_digits(out)


def _next_seq(existing: list[str], prefix: str) -> int:
    """بزرگ‌ترین شمارندهٔ پایانیِ شماره‌های موجود با پیشوندِ `prefix` را پیدا و یکی بیشتر برمی‌گرداند."""
    best = 0
    for n in existing:
        if n.startswith(prefix):
            tail = n[len(prefix):]
            if tail.isdigit():
                best = max(best, int(tail))
    return best + 1


def next_deal_number(store, direction: str, day: dt.date | None = None) -> str:
    """شمارهٔ پروندهٔ بعدی: TRI-۱۴۰۵-۰۰۰۱ (واردات) یا TRE-… (صادرات)؛ شمارنده در هر فروشگاه و هر سال و هر جهت جداست."""
    prefix = f"{'TRI' if direction == 'import' else 'TRE'}-{jalali_year(day)}-"
    nums = list(Deal.objects.filter(store=store, number__startswith=prefix).values_list("number", flat=True))
    return f"{prefix}{_next_seq(nums, prefix):04d}"


def next_doc_number(store, kind: str, day: dt.date | None = None) -> str:
    """شمارهٔ سندِ تولیدشدهٔ بعدی (PI/CI/PL/QT-سال-چهاررقمی) در سطحِ فروشگاه."""
    from .models_core import GeneratedDocument

    p = {"proforma": "PI", "commercial_invoice": "CI", "packing_list": "PL", "quote": "QT"}.get(kind, "DOC")
    prefix = f"{p}-{jalali_year(day)}-"
    nums = list(GeneratedDocument.objects.filter(deal__store=store, number__startswith=prefix).values_list("number", flat=True))
    return f"{prefix}{_next_seq(nums, prefix):04d}"


# ------------------------------------------------------------------ رویداد

def log(deal: Deal, user, kind: str, text: str, **data) -> DealEvent:
    """یک رویداد در تاریخچهٔ پرونده ثبت می‌کند و برمی‌گرداند."""
    return DealEvent.objects.create(deal=deal, user=user if getattr(user, "pk", None) else None, kind=kind, text=text[:500], data=data)


# ------------------------------------------------------------------ ساختِ پرونده و برنامه

def recalc_totals(deal: Deal) -> Decimal:
    """جمعِ کالای پرونده را از سطرها محاسبه و ذخیره می‌کند (به ارزِ پرونده)."""
    total = sum((l.amount for l in deal.lines.all()), Decimal("0"))
    if total != deal.goods_total:
        deal.goods_total = total
        deal.save(update_fields=["goods_total", "updated_at"])
    return total


def _plan_dates(deal: Deal, start: dt.date | None = None) -> None:
    """سررسیدِ مرحله‌های در انتظار را پشت‌سرهم از `start` (پیش‌فرض: امروز یا تاریخِ گشودن) می‌چیند؛ مرحله‌های انجام‌شده را دست نمی‌زند."""
    cursor = start if start is not None else max(deal.opened_on, timezone.localdate())
    specs = {s["key"]: s for s in st.stages_for(deal.direction)}
    for stage in deal.stages.order_by("order"):
        if stage.status in ("done", "skipped"):
            continue
        spec = specs.get(stage.key, {})
        cursor = cursor + dt.timedelta(days=int(spec.get("days", 7)))
        if stage.status in ("pending", "active"):
            stage.due_on = cursor
            stage.save(update_fields=["due_on"])


def build_plan(deal: Deal, prune: bool = False) -> dict:
    """مرحله‌ها، کارها، سندهای لازم و چک‌لیستِ انطباقِ پرونده را از قالب می‌سازد (idempotent: موارد موجود دست نمی‌خورند).

    اگر `prune=True` باشد، موردهای خودکارِ دست‌نخورده‌ای که با تغییرِ شرط‌ها (مثلاً روشِ پرداخت) دیگر لازم نیستند حذف می‌شوند.
    خروجی: شمارِ ساخته/حذف‌شده‌ها.
    """
    active = st.conditions_for(deal)
    made = {"stages": 0, "tasks": 0, "docs": 0, "compliance": 0, "pruned": 0}
    keep_tasks, keep_docs, keep_comp = set(), set(), set()
    for order, spec in enumerate(st.stages_for(deal.direction)):
        stage, created = DealStage.objects.get_or_create(deal=deal, key=spec["key"], defaults={"order": order, "assignee": spec["who"]})
        made["stages"] += int(created)
        for i, t in enumerate(spec["tasks"]):
            if not st.cond_ok(t["when"], active):
                continue
            key = f"{spec['key']}.{t['key']}"
            keep_tasks.add(key)
            _, c = DealTask.objects.get_or_create(deal=deal, key=key, defaults={
                "stage_key": spec["key"], "order": i, "title": t["title"], "who": t["who"], "required": t["required"], "help_key": t["help"]})
            made["tasks"] += int(c)
        for d in spec["docs"]:
            if not st.cond_ok(d["when"], active):
                continue
            key = f"{spec['key']}.{d['key']}"
            keep_docs.add(key)
            meta = st.DOC_TYPES[d["kind"]]
            _, c = DealDocument.objects.get_or_create(deal=deal, key=key, defaults={
                "stage_key": spec["key"], "kind": d["kind"], "title": meta["fa"], "required": d["required"], "help_key": meta["help"]})
            made["docs"] += int(c)
    for row in st.compliance_for(deal.direction):
        key, kind, title, authority, required, when, help_key = row
        if not st.cond_ok(when, active):
            continue
        keep_comp.add(key)
        _, c = ComplianceItem.objects.get_or_create(deal=deal, key=key, defaults={
            "kind": kind, "title": title, "authority": authority, "required": required, "help_key": help_key})
        made["compliance"] += int(c)
    if prune:
        made["pruned"] += DealTask.objects.filter(deal=deal, done=False).exclude(key__in=keep_tasks).exclude(key__isnull=True).delete()[0]
        made["pruned"] += DealDocument.objects.filter(deal=deal, status="missing", file="", number="").exclude(key__in=keep_docs).exclude(key__isnull=True).delete()[0]
        made["pruned"] += ComplianceItem.objects.filter(deal=deal, status="todo").exclude(key__in=keep_comp).exclude(key__isnull=True).delete()[0]
    return made


@transaction.atomic
def create_deal(store, user, **fields) -> Deal:
    """پروندهٔ تازه می‌سازد: شماره می‌دهد، برنامهٔ مرحله‌ها را می‌چیند و مرحلهٔ اول را فعال می‌کند.

    ورودی: store، user، و فیلدهای Deal (direction و title لازم‌اند). خروجی: Deal.
    اثر: ساختِ DealStage/DealTask/DealDocument/ComplianceItem و یک DealEvent.
    """
    direction = fields.get("direction")
    if direction not in ("import", "export"):
        raise TradeError("جهتِ پرونده باید «واردات» یا «صادرات» باشد.", "bad_direction")
    if not str(fields.get("title") or "").strip():
        raise TradeError("عنوانِ پرونده لازم است.", "no_title")
    settings_obj = params.get_settings(store)
    fields.setdefault("incoterm", settings_obj.default_incoterm)
    fields.setdefault("currency", settings_obj.default_currency)
    for attempt in range(5):
        try:
            with transaction.atomic():
                deal = Deal.objects.create(store=store, number=next_deal_number(store, direction), owner=user if getattr(user, "pk", None) else None, **fields)
            break
        except IntegrityError:
            if attempt == 4:
                raise
    build_plan(deal)
    first = deal.stages.order_by("order").first()
    if first:
        first.status, first.started_at = "active", timezone.now()
        first.save(update_fields=["status", "started_at"])
        deal.stage = first.key
        deal.save(update_fields=["stage", "updated_at"])
    _plan_dates(deal)
    log(deal, user, "created", f"پروندهٔ {deal.get_direction_display()} «{deal.title}» ساخته شد.", number=deal.number)
    return deal


def refresh_plan(deal: Deal, user=None) -> dict:
    """پس از عوض‌شدنِ روشِ پرداخت/اینکوترمز/نوعِ حمل/کالاها، کارها و سندهای لازم را دوباره با شرط‌ها هم‌خوان می‌کند."""
    made = build_plan(deal, prune=True)
    if any(made[k] for k in ("tasks", "docs", "compliance", "pruned")):
        log(deal, user, "plan_refresh", "فهرستِ کارها و سندهای لازم با شرایطِ جدید به‌روز شد.", **made)
    return made


# ------------------------------------------------------------------ ماشینِ مرحله

def stage_blockers(deal: Deal, stage_key: str) -> dict:
    """موانعِ تمام‌شدنِ یک مرحله: کارهای لازمِ انجام‌نشده و سندهای لازمی که هنوز «دریافت/تأیید/لازم‌نیست» نیستند.

    برای آخرین مرحله، بندهای الزامیِ انطباق که هنوز تأیید نشده‌اند هم می‌آید.
    خروجی: {tasks: [...], documents: [...], compliance: [...]}.
    """
    tasks = [{"id": t.id, "title": t.title} for t in deal.tasks.filter(stage_key=stage_key, required=True, done=False)]
    docs = [{"id": d.id, "title": d.title or d.kind, "status": d.status} for d in deal.documents.filter(stage_key=stage_key, required=True).exclude(status__in=DOC_OK)]
    comp = []
    last = deal.stages.order_by("-order").first()
    if last and last.key == stage_key:
        comp = [{"id": c.id, "title": c.title, "status": c.status}
                for c in deal.compliance.filter(required=True).exclude(status__in=("approved", "not_applicable"))]
    return {"tasks": tasks, "documents": docs, "compliance": comp}


def _blockers_text(b: dict) -> str:
    """متنِ فارسیِ کوتاه از موانع برای پیامِ خطا."""
    parts = []
    if b["tasks"]:
        parts.append(f"{len(b['tasks'])} کارِ لازم")
    if b["documents"]:
        parts.append(f"{len(b['documents'])} سندِ لازم")
    if b["compliance"]:
        parts.append(f"{len(b['compliance'])} بندِ انطباق")
    return "، ".join(parts)


def _get_stage(deal: Deal, key: str) -> DealStage:
    """مرحله را با کلید می‌گیرد؛ نبود ⇒ TradeError."""
    stage = deal.stages.filter(key=key).first()
    if stage is None:
        raise TradeError("چنین مرحله‌ای در این پرونده نیست.", "no_stage")
    return stage


def _require_open(deal: Deal) -> None:
    """فقط پروندهٔ «باز» را می‌شود جلو برد."""
    if deal.status != "open":
        raise StageError(f"پروندهٔ {deal.get_status_display()} است؛ ابتدا آن را باز کنید.", "deal_not_open")


@transaction.atomic
def complete_stage(deal: Deal, user, note: str = "", force: bool = False) -> Deal:
    """مرحلهٔ جاری را تمام و مرحلهٔ بعد را فعال می‌کند (در آخرین مرحله پرونده «تمام‌شده» می‌شود).

    شرط: همهٔ کارهای لازم انجام و سندهای لازم دریافت/تأیید/«لازم‌نیست» شده باشند؛ وگرنه StageError با فهرستِ موانع (code='requirements').
    `force=True` (فقط مالک/مدیر؛ در API کنترل می‌شود) موانع را نادیده می‌گیرد ولی در تاریخچه ثبت می‌شود.
    """
    _require_open(deal)
    stage = deal.stages.filter(status="active").order_by("order").first()
    if stage is None:
        blocked = deal.stages.filter(status="blocked").first()
        raise StageError("مرحلهٔ جاری مسدود است؛ ابتدا انسداد را بردارید." if blocked else "مرحلهٔ جاری پیدا نشد.", "no_active_stage")
    b = stage_blockers(deal, stage.key)
    if (b["tasks"] or b["documents"] or b["compliance"]) and not force:
        raise StageError("برای تمام‌کردنِ این مرحله هنوز " + _blockers_text(b) + " مانده است.", "requirements", b)
    stage.status, stage.done_at = "done", timezone.now()
    if note:
        stage.note = note[:300]
    stage.save(update_fields=["status", "done_at", "note"])
    nxt = deal.stages.filter(order__gt=stage.order, status="pending").order_by("order").first()
    if nxt:
        nxt.status, nxt.started_at = "active", timezone.now()
        nxt.save(update_fields=["status", "started_at"])
        deal.stage = nxt.key
        _plan_dates(deal, start=timezone.localdate())
    else:
        deal.status, deal.stage = "done", stage.key
    deal.save(update_fields=["stage", "status", "updated_at"])
    log(deal, user, "stage_done", f"مرحلهٔ «{_stage_title(deal, stage.key)}» تمام شد" + (" (با عبور از موانع)" if force and (b['tasks'] or b['documents'] or b['compliance']) else "") + ".",
        stage=stage.key, forced=bool(force), blockers=b if force else {})
    return deal


def _stage_title(deal: Deal, key: str) -> str:
    """عنوانِ فارسیِ مرحله از قالب."""
    spec = st.stage_spec(deal.direction, key)
    return spec["title"] if spec else key


@transaction.atomic
def block_stage(deal: Deal, user, reason: str) -> Deal:
    """مرحلهٔ جاری را «مسدود» می‌کند (مثلاً منتظرِ بانک/خریدار)؛ دلیل لازم است."""
    _require_open(deal)
    if not (reason or "").strip():
        raise StageError("دلیلِ انسداد را بنویسید.", "reason_required")
    stage = deal.stages.filter(status="active").first()
    if stage is None:
        raise StageError("مرحلهٔ جاری برای مسدودکردن پیدا نشد.", "no_active_stage")
    stage.status, stage.blocked_reason = "blocked", reason.strip()[:300]
    stage.save(update_fields=["status", "blocked_reason"])
    log(deal, user, "stage_blocked", f"مرحلهٔ «{_stage_title(deal, stage.key)}» مسدود شد: {reason.strip()}", stage=stage.key)
    return deal


@transaction.atomic
def unblock_stage(deal: Deal, user, note: str = "") -> Deal:
    """انسدادِ مرحله را برمی‌دارد و آن را دوباره «جاری» می‌کند."""
    stage = deal.stages.filter(status="blocked").first()
    if stage is None:
        raise StageError("مرحلهٔ مسدودی نیست.", "not_blocked")
    stage.status, stage.blocked_reason = "active", ""
    stage.save(update_fields=["status", "blocked_reason"])
    log(deal, user, "stage_unblocked", f"انسدادِ مرحلهٔ «{_stage_title(deal, stage.key)}» برداشته شد." + (f" {note}" if note else ""), stage=stage.key)
    return deal


@transaction.atomic
def skip_stage(deal: Deal, user, key: str, reason: str) -> Deal:
    """یک مرحلهٔ «اختیاری» (در قالب optional) را رد می‌کند؛ دلیل لازم است. مرحلهٔ جاری رد شود، بعدی فعال می‌شود."""
    _require_open(deal)
    spec = st.stage_spec(deal.direction, key)
    if not spec or not spec.get("optional"):
        raise StageError("این مرحله اختیاری نیست و رد نمی‌شود.", "not_optional")
    if not (reason or "").strip():
        raise StageError("دلیلِ ردکردنِ مرحله را بنویسید.", "reason_required")
    stage = _get_stage(deal, key)
    if stage.status not in ("pending", "active"):
        raise StageError("فقط مرحلهٔ جاری یا در انتظار را می‌شود رد کرد.", "bad_state")
    was_active = stage.status == "active"
    stage.status, stage.blocked_reason, stage.done_at = "skipped", reason.strip()[:300], timezone.now()
    stage.save(update_fields=["status", "blocked_reason", "done_at"])
    if was_active:
        nxt = deal.stages.filter(order__gt=stage.order, status="pending").order_by("order").first()
        if nxt:
            nxt.status, nxt.started_at = "active", timezone.now()
            nxt.save(update_fields=["status", "started_at"])
            deal.stage = nxt.key
            deal.save(update_fields=["stage", "updated_at"])
            _plan_dates(deal, start=timezone.localdate())
    log(deal, user, "stage_skipped", f"مرحلهٔ «{spec['title']}» رد شد: {reason.strip()}", stage=key)
    return deal


@transaction.atomic
def reopen_stage(deal: Deal, user, key: str, reason: str) -> Deal:
    """به یک مرحلهٔ انجام‌شده برمی‌گردد: آن مرحله «جاری» و همهٔ مرحله‌های بعد «در انتظار» می‌شوند (کارها و سندها دست‌نخورده می‌مانند)."""
    if deal.status in ("cancelled",):
        raise StageError("پروندهٔ لغوشده را ابتدا باز کنید.", "deal_cancelled")
    if not (reason or "").strip():
        raise StageError("دلیلِ بازگشت را بنویسید.", "reason_required")
    stage = _get_stage(deal, key)
    if stage.status not in ("done", "skipped"):
        raise StageError("فقط مرحلهٔ انجام‌شده را می‌شود دوباره باز کرد.", "bad_state")
    deal.stages.filter(order__gt=stage.order).exclude(status="pending").update(status="pending", done_at=None, started_at=None, blocked_reason="")
    stage.status, stage.done_at, stage.blocked_reason = "active", None, ""
    stage.save(update_fields=["status", "done_at", "blocked_reason"])
    deal.stage, deal.status = stage.key, "open"
    deal.save(update_fields=["stage", "status", "updated_at"])
    _plan_dates(deal, start=timezone.localdate())
    log(deal, user, "stage_reopened", f"بازگشت به مرحلهٔ «{_stage_title(deal, key)}»: {reason.strip()}", stage=key)
    return deal


@transaction.atomic
def set_deal_status(deal: Deal, user, status: str, reason: str = "") -> Deal:
    """وضعیتِ پرونده را به open/on_hold/cancelled عوض می‌کند (تمام‌شدن فقط با تمام‌کردنِ آخرین مرحله)."""
    if status not in ("open", "on_hold", "cancelled"):
        raise StageError("وضعیتِ نامعتبر؛ فقط باز، متوقف یا لغو.", "bad_status")
    if status in ("on_hold", "cancelled") and not (reason or "").strip():
        raise StageError("دلیل را بنویسید.", "reason_required")
    old = deal.status
    labels = dict(Deal._meta.get_field("status").choices)
    deal.status = status
    deal.save(update_fields=["status", "updated_at"])
    log(deal, user, "status", f"وضعیتِ پرونده از «{labels.get(old)}» به «{labels.get(status)}» رفت." + (f" {reason.strip()}" if reason else ""), old=old, new=status)
    return deal


def set_task_done(task: DealTask, user, done: bool) -> DealTask:
    """کارِ مرحله را انجام‌شده/انجام‌نشده می‌کند و در تاریخچه می‌نویسد."""
    task.done = bool(done)
    task.done_at = timezone.now() if done else None
    task.done_by = user if (done and getattr(user, "pk", None)) else None
    task.save(update_fields=["done", "done_at", "done_by"])
    log(task.deal, user, "task", ("انجام شد: " if done else "برگشت: ") + task.title[:120], task=task.id)
    return task


def progress(deal: Deal) -> dict:
    """پیشرفتِ پرونده: شمارِ مرحله‌های انجام‌شده، درصد، مرحلهٔ جاری و عقب‌افتاده بودن."""
    stages = list(deal.stages.order_by("order"))
    total = len([s for s in stages if s.status != "skipped"]) or 1
    done = len([s for s in stages if s.status == "done"])
    cur = next((s for s in stages if s.status in ("active", "blocked")), None)
    today = timezone.localdate()
    return {"done": done, "total": total, "pct": round(done * 100 / total), "current": cur.key if cur else "",
            "current_status": cur.status if cur else "", "current_due_on": cur.due_on if cur else None,
            "overdue": bool(cur and cur.due_on and cur.due_on < today and deal.status == "open")}


# ------------------------------------------------------------------ محموله

@transaction.atomic
def create_shipment(store, deal: Deal, **fields) -> Shipment:
    """محمولهٔ تازه برای پرونده می‌سازد و نقطه‌های مسیرِ پیش‌فرضِ نوعِ حمل را اضافه می‌کند."""
    fields.setdefault("mode", deal.transport_mode or "sea")
    fields.setdefault("port_loading", deal.port_loading)
    fields.setdefault("port_discharge", deal.port_discharge)
    sh = Shipment.objects.create(store=store, deal=deal, **fields)
    if not sh.number:
        sh.number = f"SH-{deal.number}-{deal.shipments.count()}"
        sh.save(update_fields=["number"])
    for i, (key, label) in enumerate(st.milestones_for(sh.mode)):
        ShipmentMilestone.objects.create(shipment=sh, key=key, order=i, label=label)
    # تاریخِ برنامه‌ای نقطه‌های «حرکت/رسیدن» از ETD/ETA می‌آید؛ اگر محموله از همان آغاز در وضعیتِ پیشرفته ساخته شد، خطِ زمانی هم هم‌خوان می‌شود
    sync_milestone_plan(sh)
    if sh.status != "planned":
        sync_status_to_timeline(sh, "planned")
    return sh


def set_milestone(milestone: ShipmentMilestone, actual_on: dt.date | None, user=None) -> ShipmentMilestone:
    """تاریخِ واقعیِ یک نقطهٔ مسیر را ثبت می‌کند و وضعیتِ محموله را هم‌خوان می‌کند (ATD/ATA/وضعیت)."""
    milestone.actual_on = actual_on
    milestone.save(update_fields=["actual_on"])
    sh = milestone.shipment
    mapping = {"booking": "booked", "loaded": "loaded", "handed": "loaded", "departed": "in_transit", "in_transit": "in_transit", "arrived": "arrived",
               "discharged": "arrived", "customs_cleared": "cleared", "delivered": "delivered"}
    if actual_on and milestone.key in mapping:
        order = ["planned", "booked", "loaded", "in_transit", "arrived", "customs", "cleared", "delivered"]
        new = mapping[milestone.key]
        if sh.status not in order or order.index(new) > order.index(sh.status):
            sh.status = new
        if milestone.key == "departed":
            sh.atd = actual_on
        if milestone.key == "arrived":
            sh.ata = actual_on
        sh.save(update_fields=["status", "atd", "ata", "updated_at"])
        log(sh.deal, user, "shipment", f"محموله «{sh.number}»: {milestone.label} ({fa_digits(jalali_text(actual_on))})", shipment=sh.id, milestone=milestone.key)
    return milestone


#: ترتیبِ وضعیت‌های محموله از آغاز تا تحویل (وضعیتِ «لغو» بیرونِ این زنجیره است)
SHIPMENT_STATUS_ORDER = ["planned", "booked", "loaded", "in_transit", "arrived", "customs", "cleared", "delivered"]
#: وضعیتِ محموله ⇐ کلیدِ نقطه‌هایی از مسیر که با آن وضعیت «انجام‌شده» حساب می‌شوند (وضعیتِ «در گمرک» نقطه‌ای ندارد)
STATUS_MILESTONES = {"booked": ("booking",), "loaded": ("loaded", "handed"), "in_transit": ("departed", "in_transit"), "arrived": ("arrived",),
                     "cleared": ("customs_cleared",), "delivered": ("delivered",)}
#: نقطهٔ مسیر ⇐ فیلدِ برنامه‌ایِ محموله که تاریخِ برنامهٔ آن نقطه را می‌دهد (به‌تفکیکِ نوعِ حمل؛ بقیهٔ نقطه‌ها تاریخِ برنامه‌ای نمی‌گیرند تا حدس نزنیم)
MILESTONE_PLAN_FIELD = {"default": {"departed": "etd", "arrived": "eta"}, "courier": {"in_transit": "etd", "delivered": "eta"}}


def sync_milestone_plan(sh: Shipment, old_etd: dt.date | None = None, old_eta: dt.date | None = None) -> int:
    """«تاریخِ برنامه»ی نقطه‌های حرکت و رسیدنِ مسیرِ محموله را از ETD و ETA پر/به‌روز می‌کند و شمارِ نقطه‌های تغییرکرده را برمی‌گرداند.

    ورودی: محموله و (هنگامِ ویرایش) ETD/ETA ِ پیشینِ آن. قاعده: نقطه‌ای که تاریخِ برنامه‌اش خالی است یا همان مقدارِ پیشینِ ETD/ETA بود (یعنی خودکار پر شده بود)
    به‌روز می‌شود؛ تاریخی که کاربر دستی نوشته دست نمی‌خورد. اگر ETD/ETA پاک شود، تاریخِ خودکارِ آن هم پاک می‌شود. اثر جانبی: ذخیرهٔ `planned_on` در نقطه‌ها.
    """
    rules = MILESTONE_PLAN_FIELD.get(sh.mode, MILESTONE_PLAN_FIELD["default"])
    previous = {"etd": old_etd, "eta": old_eta}
    changed = 0
    for ms in sh.milestones.all():
        field = rules.get(ms.key)
        if not field:
            continue
        new = getattr(sh, field)
        if (ms.planned_on is None or ms.planned_on == previous[field]) and ms.planned_on != new:
            ms.planned_on = new
            ms.save(update_fields=["planned_on"])
            changed += 1
    return changed


def sync_status_to_timeline(sh: Shipment, old_status: str | None, user=None) -> list[str]:
    """وقتی وضعیتِ محموله «جلو» می‌رود (مثلاً «در راه»)، نقطهٔ همان وضعیت در خطِ زمانی تاریخِ واقعی می‌گیرد؛ کلیدهای تغییرکرده را برمی‌گرداند.

    پیش‌تر وضعیت را می‌شد از منو عوض کرد ولی خطِ زمانی بی‌تاریخ می‌ماند. اینجا فقط **نقطهٔ خودِ آن وضعیت** و فقط اگر تاریخِ واقعی نداشت پر می‌شود
    (برای «در راه» ATD اگر هست وگرنه امروز؛ برای «رسید» ATA اگر هست وگرنه امروز)؛ نقطه‌های پیشین حدس زده نمی‌شوند. برگشتن به وضعیتِ قبلی و وضعیتِ
    «لغو» چیزی را عوض نمی‌کند. اثر جانبی: ذخیرهٔ نقطه‌ها، ATD/ATA ِ خالی و یک رویداد در تاریخچهٔ پرونده.
    """
    new = sh.status
    if new not in STATUS_MILESTONES or old_status == new:
        return []
    if old_status in SHIPMENT_STATUS_ORDER and SHIPMENT_STATUS_ORDER.index(new) <= SHIPMENT_STATUS_ORDER.index(old_status):
        return []
    today = timezone.localdate()
    touched: list[str] = []
    day = today
    for ms in sh.milestones.filter(key__in=STATUS_MILESTONES[new], actual_on__isnull=True):
        day = sh.atd if (ms.key in ("departed", "in_transit") and sh.atd) else sh.ata if (ms.key == "arrived" and sh.ata) else today
        ms.actual_on = day
        ms.save(update_fields=["actual_on"])
        touched.append(ms.key)
        log(sh.deal, user, "shipment", f"محموله «{sh.number}»: {ms.label} ({fa_digits(jalali_text(day))})", shipment=sh.id, milestone=ms.key)
    fields = []
    if new == "in_transit" and not sh.atd:
        sh.atd = day
        fields.append("atd")
    if new == "arrived" and not sh.ata:
        sh.ata = day
        fields.append("ata")
    if fields:
        sh.save(update_fields=fields + ["updated_at"])
    return touched


def sync_shipment_timeline(sh: Shipment, old_etd, old_eta, old_status, user=None) -> None:
    """پس از ویرایشِ محموله: تاریخِ برنامهٔ نقطه‌ها را از ETD/ETA و تاریخِ واقعیِ نقطهٔ وضعیتِ تازه را هم‌خوان می‌کند (دو تابعِ بالا)."""
    sync_milestone_plan(sh, old_etd, old_eta)
    sync_status_to_timeline(sh, old_status, user)


@transaction.atomic
def backfill_milestone_plans(store=None, dry_run: bool = False) -> dict:
    """«تاریخِ برنامه»ی نقطه‌های حرکت/رسیدنِ **همهٔ** محموله‌های موجود را از ETD/ETA پر می‌کند؛ بازاجراپذیر و بی‌خطر (دستورِ `trade_backfill_milestones`).

    `sync_milestone_plan` فقط هنگامِ ساخت/ویرایشِ محموله اجرا می‌شود؛ محموله‌های پیش از آن تاریخِ برنامهٔ خالی دارند. قاعده همان قاعدهٔ `sync_milestone_plan`
    بدونِ مقدارِ پیشین است: فقط نقطه‌ای که `planned_on`اش **خالی** است و ETD/ETA ِ متناظرش مقدار دارد پر می‌شود؛ تاریخِ نوشته‌شده (دستی) هرگز بازنویسی نمی‌شود و اگر با
    ETD/ETA فرق داشته باشد فقط در `manual_kept` شمرده می‌شود. اجرای دوباره چیزی را عوض نمی‌کند.

    ورودی: store (اختیاری؛ فقط محموله‌های همان فروشگاه)، dry_run (فقط بشمار، چیزی ننویس).
    خروجی: `{shipments, shipments_changed, milestones_filled, manual_kept}`. اثر جانبی: ذخیرهٔ `planned_on` در نقطه‌ها (فقط وقتی dry_run نیست)؛ رویدادی در تاریخچه نمی‌نویسد.
    """
    out = {"shipments": 0, "shipments_changed": 0, "milestones_filled": 0, "manual_kept": 0}
    shipments = Shipment.objects.all().order_by("pk").prefetch_related("milestones")
    if store is not None:
        shipments = shipments.filter(store=store)
    for sh in shipments:
        out["shipments"] += 1
        rules = MILESTONE_PLAN_FIELD.get(sh.mode, MILESTONE_PLAN_FIELD["default"])
        filled = 0
        for ms in sh.milestones.all():
            field = rules.get(ms.key)
            if not field:
                continue
            target = getattr(sh, field)
            if ms.planned_on is None:
                if target is not None:
                    filled += 1
                    if not dry_run:
                        ms.planned_on = target
                        ms.save(update_fields=["planned_on"])
            elif target is not None and ms.planned_on != target:
                out["manual_kept"] += 1
        out["milestones_filled"] += filled
        out["shipments_changed"] += 1 if filled else 0
    return out


# ------------------------------------------------------------------ اعتبار اسنادی

DEFAULT_LC_DOCS = [("commercial_invoice", 3, 0, "Signed commercial invoice"), ("packing_list", 3, 0, ""), ("bill_of_lading", 3, 3, "Full set of clean on-board bills of lading"),
                   ("insurance_policy", 1, 1, "Required only if the Incoterm makes the seller insure (CIF/CIP)"), ("certificate_of_origin", 1, 1, ""),
                   ("inspection_certificate", 1, 1, "Only if the L/C requires it")]


@transaction.atomic
def create_lc(store, deal: Deal, **fields) -> LetterOfCredit:
    """اعتبارِ اسنادیِ پرونده را با فهرستِ سندهای پیش‌فرض می‌سازد (کاربر آن را مطابقِ متنِ واقعیِ اعتبار ویرایش می‌کند)."""
    if hasattr(deal, "lc"):
        raise TradeError("این پرونده قبلاً اعتبارِ اسنادی دارد.", "lc_exists")
    fields.setdefault("currency", deal.currency)
    fields.setdefault("amount", deal.goods_total)
    fields.setdefault("port_loading", deal.port_loading)
    fields.setdefault("port_discharge", deal.port_discharge)
    fields.setdefault("lc_type", "usance" if deal.payment_method == "lc_usance" else "sight")
    lc = LetterOfCredit.objects.create(store=store, deal=deal, **fields)
    for kind, o, c, w in DEFAULT_LC_DOCS:
        LcDocument.objects.create(lc=lc, kind=kind, originals=o, copies=c, wording=w)
    return lc


# ------------------------------------------------------------------ تعهدِ ارزی

def default_fx_deadline(declared_on: dt.date | None) -> dt.date | None:
    """مهلتِ پیش‌فرضِ رفعِ تعهد = تاریخِ اظهار + `export_fx_deadline_days` (پارامترِ قابل‌ویرایش؛ حدسی). اگر پارامتر نباشد None."""
    days = params.get_num("export_fx_deadline_days")
    if declared_on is None or days is None:
        return None
    return declared_on + dt.timedelta(days=int(days))


@transaction.atomic
def add_settlement(commitment: CurrencyCommitment, user, **fields) -> CommitmentSettlement:
    """یک تسویه به تعهدِ ارزی می‌افزاید؛ بیش از باقی‌مانده مجاز نیست."""
    amount = Decimal(str(fields.get("amount")))
    if amount <= 0:
        raise TradeError("مبلغِ تسویه باید مثبت باشد.", "bad_amount")
    if amount > commitment.remaining:
        raise TradeError("مبلغِ تسویه از باقی‌ماندهٔ تعهد بیشتر است.", "over_settle", {"remaining": str(commitment.remaining)})
    s = CommitmentSettlement.objects.create(commitment=commitment, **fields)
    log(commitment.deal, user, "currency", f"تسویهٔ تعهدِ ارزی: {fa_amount(amount)} ({s.get_method_display()})", commitment=commitment.id)
    return s


# ------------------------------------------------------------------ نرخ و تعرفه

def latest_rate(store, code: str, kind: str | None = None) -> ExchangeRate | None:
    """جدیدترین نرخِ یک ارز (و اختیاراً یک نوعِ نرخ) برای فروشگاه؛ ریال همیشه ۱ است (برنمی‌گردد)."""
    qs = ExchangeRate.objects.filter(store=store, currency__code=code.upper())
    if kind:
        qs = qs.filter(kind=kind)
    return qs.first()


def rate_value(store, code: str, kind: str | None = None) -> Decimal | None:
    """مقدارِ نرخِ ریالیِ یک ارز؛ IRR ⇒ ۱؛ نبود ⇒ None."""
    if (code or "").upper() == "IRR":
        return Decimal("1")
    r = latest_rate(store, code, kind) or (latest_rate(store, code) if kind else None)
    return r.rate_irr if r else None


#: رقم‌های فارسی و عربی ⇒ لاتین (برای کدِ HS که کاربر با کیبوردِ فارسی می‌نویسد)
_LATIN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def hs_digits(hs_code) -> str:
    """فقط رقم‌های کدِ HS به شکلِ لاتین: «۳۹۰۱٫۲۰»، «3901.20» و «3901 20» همگی «390120» می‌شوند؛ ورودیِ غیررشته‌ای هم بی‌خطا پردازش می‌شود."""
    return "".join(ch for ch in str(hs_code or "").translate(_LATIN_DIGITS) if ch in "0123456789")


def is_iran(country) -> bool:
    """آیا «کشور» همان ایران است؟ خالی (None) و ردیفِ کشورِ IR هر دو ایران‌اند (تعرفهٔ واردات)؛ ورودیِ رشته‌ای کدِ iso2 است."""
    if country is None or country == "":
        return True
    code = country if isinstance(country, str) else getattr(country, "iso2", "")
    return str(code or "").strip().upper() == "IR"


def lookup_tariff(store, hs_code: str, country=None) -> TariffEntry | None:
    """ردیفِ تعرفهٔ ثبت‌شده با بلندترین پیشوندِ منطبق بر `hs_code` (فقط ارقامِ آن، فارسی یا لاتین، مقایسه می‌شود)؛ نبود ⇒ None.

    `country` خالی یا IR (ایران؛ شیءِ Country یا کدِ iso2) هر دو یعنی «تعرفهٔ ایران»: ردیف‌هایی که کشورشان خالی است و ردیف‌هایی که با کشورِ IR ثبت
    شده‌اند هر دو دیده می‌شوند (اگر هر دو برای یک پیشوند باشند، ردیفِ بدونِ کشور برنده است). کشورِ دیگر فقط ردیف‌های همان کشور را می‌بیند.
    """
    digits = hs_digits(hs_code)
    if len(digits) < 4:
        return None
    if is_iran(country):
        rows = TariffEntry.objects.filter(store=store).filter(Q(country__isnull=True) | Q(country__iso2="IR")).order_by("country_id")
    else:
        code = country if isinstance(country, str) else country.iso2
        rows = TariffEntry.objects.filter(store=store, country__iso2__iexact=code)
    best = None
    for t in rows:
        if digits.startswith(t.hs_prefix) and (best is None or len(t.hs_prefix) > len(best.hs_prefix)):
            best = t
    return best


def _hs_score(name_fa: str, keywords_fa: str, name_en: str, toks: list[str], joined: str) -> tuple | None:
    """امتیازِ ربطِ یک فصل/سرفصلِ HS به پرسشِ متنی؛ کوچک‌تر = مرتبط‌تر. نامنطبق ⇒ None. (خالص و بدونِ دیتابیس)

    ردیف‌ها (از بهترین): ۰ نامِ فارسی یا یکی از کلیدواژه‌ها «دقیقاً» برابرِ پرسش؛ ۱ نام یا کلیدواژه با پرسش «شروع» می‌شود (کلمه‌به‌کلمه)؛
    ۲ همهٔ کلمه‌های پرسش در نام هستند؛ ۳ در یکی از کلیدواژه‌ها؛ ۴ فقط به‌صورتِ زیررشته (مثلاً «پلیاتیلن» بی‌فاصله)؛ ۵/۶ فقط نامِ انگلیسی (کلمه‌ای / زیررشته).
    در هر ردیف: هرچه کلیدواژه‌های بیشتری بخوانند بهتر، بعد نامِ کوتاه‌تر (دقیق‌تر). خروجی: (ردیف، −تعدادِ کلیدواژهٔ هم‌خوان، طولِ نام).
    """
    n = len(toks)
    name = textnorm.normalize_fa(name_fa)
    kws = [k for k in (textnorm.normalize_fa(x) for x in re.split(r"[،,;؛\n]", keywords_fa or "")) if k]
    words = name.split()
    en = textnorm.normalize_fa(name_en)
    fa_hay = textnorm.normalize_fa(f"{name_fa} {keywords_fa or ''}")
    en_ok = textnorm.text_matches(textnorm.normalize_fa(f"{name_fa} {keywords_fa or ''} {name_en}"), toks, joined)
    if not textnorm.text_matches(fa_hay, toks, joined):
        if not en_ok:
            return None
        en_words = en.split()
        tier = 5 if all(t in en_words for t in toks) else 6
        return (tier, 0, len(en))

    def starts(ws: list[str]) -> bool:
        """آیا کلمه‌های پرسش، آغازِ این فهرستِ کلمه است؟"""
        return ws[:n] == toks

    def has_words(ws: list[str]) -> bool:
        """آیا همهٔ کلمه‌های پرسش (کامل، نه زیررشته) در این فهرست هستند؟"""
        return all(t in ws for t in toks)

    kw_words = [k.split() for k in kws]
    hits = sum(1 for kw in kw_words if has_words(kw))
    qn = " ".join(toks)
    if name == qn or qn in kws:
        tier = 0
    elif starts(words) or any(starts(kw) for kw in kw_words):
        tier = 1
    elif has_words(words):
        tier = 2
    elif hits:
        tier = 3
    else:
        tier = 4
    return (tier, -hits, len(name))


def hs_search(q: str, limit: int = 40) -> list[dict]:
    """جست‌وجو در فصل‌ها و سرفصل‌های HS با کد (پیشوند؛ رقم‌های فارسی هم قبول است) یا بخشی از نامِ فارسی/انگلیسی، مرتب بر پایهٔ ربط.

    جست‌وجوی نام نرمال‌شده است (ی/ک عربی، کسره و همزه، نیم‌فاصله ⇔ فاصله؛ نگاه کنید به `textnorm`). ترتیب: نتیجه‌ای که نام یا کلیدواژه‌اش «دقیقاً» همان پرسش
    است اول، بعد آن‌که با پرسش شروع می‌شود، بعد بقیه (نگاه کنید به `_hs_score`)؛ هم‌ردیف‌ها به کدِ HS. مثلاً «پمپ» ⇒ ۸۴۱۳ (پمپِ مایعات) پیش از ۸۴۰۷ (موتور).
    خروجی: فهرستِ {level: 'chapter'|'heading'، code، name_fa، name_en، chapter}.
    """
    from .models_ref import HsChapter, HsHeading

    q = (q or "").strip()[:100]
    nq = textnorm.normalize_fa(q)
    if not nq:
        return []
    digits = "".join(ch for ch in nq if ch.isdigit())
    out: list[dict] = []
    if digits and digits == nq.replace(" ", ""):
        for c in HsChapter.objects.filter(code__startswith=digits[:2])[: limit] if len(digits) <= 2 else []:
            out.append({"level": "chapter", "code": c.code, "name_fa": c.name_fa, "name_en": c.name_en, "chapter": c.code})
        for h in HsHeading.objects.filter(code__startswith=digits[:4]).select_related("chapter")[:limit]:
            out.append({"level": "heading", "code": h.code, "name_fa": h.name_fa, "name_en": h.name_en, "chapter": h.chapter.code})
        return out[:limit]
    toks, joined = textnorm.compile_query(q)

    def ranked(rows):
        """ردیف‌های منطبق به ترتیبِ ربط (کم‌ترین امتیاز اول)، هم‌ردیف‌ها به کد."""
        scored = []
        for r in rows:
            s = _hs_score(r.name_fa, getattr(r, "keywords_fa", ""), r.name_en, toks, joined)
            if s is not None:
                scored.append((s, r.code, r))
        scored.sort(key=lambda x: (x[0], x[1]))
        return [r for _, _, r in scored]

    for c in ranked(HsChapter.objects.all())[:10]:
        out.append({"level": "chapter", "code": c.code, "name_fa": c.name_fa, "name_en": c.name_en, "chapter": c.code})
    for h in ranked(HsHeading.objects.select_related("chapter"))[:limit]:
        out.append({"level": "heading", "code": h.code, "name_fa": h.name_fa, "name_en": h.name_en, "chapter": h.chapter.code})
    return out[:limit]


def delete_blockers(obj) -> list[tuple[str, int]]:
    """ارجاع‌هایی از ردیف‌های دیگر به `obj` که حذفِ آن را «بی‌صدا بی‌ارجاع» می‌کند (روابطِ SET_NULL/PROTECT): فهرستِ (نامِ فارسیِ مدل، تعداد).

    روابطِ CASCADE (مثلاً یادداشت‌های یک طرف) حساب نمی‌شوند چون با خودِ ردیف می‌روند؛ روابطِ پنهان (`related_name="+"`) حساب می‌شوند. برای دادهٔ تجاریِ حساس (طرف، کالا) به‌جای حذف «غیرفعال‌کردن» امن‌تر است.
    """
    from django.db import models as dj

    counts: dict[str, int] = {}
    for rel in obj._meta.get_fields(include_hidden=True):  # include_hidden: روابطِ related_name="+" (مثلاً سطرِ کالا ⇒ کالا) هم دیده شوند
        if not (rel.auto_created and not rel.concrete and (rel.one_to_many or rel.one_to_one)) or rel.on_delete is dj.CASCADE:
            continue
        n = rel.related_model._default_manager.filter(**{rel.field.name: obj}).count()
        if n:
            label = str(rel.related_model._meta.verbose_name)
            counts[label] = counts.get(label, 0) + n
    return list(counts.items())


def ensure_currency(code: str) -> Currency | None:
    """ارز را با کد می‌گیرد (نبود ⇒ None)."""
    return Currency.objects.filter(code=(code or "").upper()).first()
