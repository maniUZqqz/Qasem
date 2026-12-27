"""اجرای برنامه: ساختنِ کارها، همگام‌کردنِ وضعیت‌ها از روی چیزهای ساخته‌شده، و تیکِ پس‌زمینه.

سه عملیات:

* ``run_plan``   — برای هر کارِ برنامه تولیدکننده‌اش را صدا می‌زند (اول می‌پذیرد، بعد می‌سازد؛ تکرارپذیر).
* ``sync_plan``  — وضعیتِ هر کار را از روی پیوندهایش می‌خواند (رندرِ موشن، کارِ صف، ردیفِ کمپین…) و ذخیره می‌کند.
* ``tick``       — هر ۱۰ دقیقه: همگام می‌کند، و کارهایی را که منتظرِ «هوش مصنوعی» یا «سرورِ پردازش» بودند وقتی آماده شدند پیش می‌برد؛ پس با روشن‌شدنِ گره
  همه‌چیز بی‌هیچ کلیکی ادامه می‌یابد.
"""
from __future__ import annotations

import datetime as dt
import logging
import threading
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.common import fatext

from . import ai as plan_ai
from . import carousel, clock, drafts, errors, facts as facts_mod, kinds, pace, producers, refs, shift as shift_mod, slots as slots_mod, tracking
from .models import MarketingPlan, PlanItem

logger = logging.getLogger(__name__)

LOCK_S = 20 * 60
MAX_TRIES = 6
POLISH_PER_TICK = 3
S = PlanItem.Status


# ----------------------------------------------------------------------------- گره

def node_state() -> dict:
    """وضعیتِ «node»

    خروجی: dict.
    مدل‌ها ⇐ خواندن: ComputeNode.
    """
    from apps.compute.models import ComputeNode

    nodes = list(ComputeNode.objects.filter(enabled=True))
    on = [n for n in nodes if n.online]
    pick = (on or nodes or [None])[0]
    return {
        "online": bool(on), "known": len(nodes), "name": pick.name if pick else "",
        "last_seen": pick.last_seen.isoformat() if pick and pick.last_seen else None,
        "agent": str(((pick.capabilities or {}).get("agent") or "") if pick else ""),
    }


# ----------------------------------------------------------------------------- همگام‌سازیِ وضعیت

def _refresh_ref(ref: dict) -> None:
    """کارِ تمام‌شدهٔ گره را به خروجیِ بخشِ مربوط تبدیل می‌کند (همان تابعی که صفحهٔ آن بخش هنگامِ باز شدن صدا می‌زند)."""
    t = ref.get("type")
    try:
        if t == "motion_render":
            from apps.motion import services as M
            from apps.motion.models import MotionRender

            r = MotionRender.objects.filter(pk=ref["id"]).first()
            if r is not None and r.state in (MotionRender.State.QUEUED, MotionRender.State.PREPARING, MotionRender.State.WAITING_NODE, MotionRender.State.RENDERING):
                M.refresh(r)
        elif t == "thumbnail":
            from apps.thumbs import services as T
            from apps.thumbs.models import Thumbnail

            r = Thumbnail.objects.filter(pk=ref["id"]).first()
            if r is not None and r.state == Thumbnail.State.WAITING_BG:
                T.refresh(r)
        elif t == "audio_asset":
            from apps.ai.models import AudioAsset
            from services.audio import studio

            r = AudioAsset.objects.filter(pk=ref["id"]).first()
            if r is not None and r.status in (AudioAsset.Status.PENDING, AudioAsset.Status.RUNNING):
                studio.sync(r)
        elif t == "character_job":
            from apps.brandchar import ai_render
            from apps.brandchar.models import CharacterAIJob

            r = CharacterAIJob.objects.filter(pk=ref["id"]).first()
            if r is not None and r.state in (CharacterAIJob.State.QUEUED, CharacterAIJob.State.RUNNING):
                ai_render.refresh(r)
        elif t == "design_export":
            from apps.design_studio import bridges
            from apps.design_studio.models import DesignExport

            r = DesignExport.objects.filter(pk=ref["id"]).first()
            if r is not None and r.kind == "mp4" and r.state in (DesignExport.State.QUEUED, DesignExport.State.RUNNING):
                bridges.refresh_video(r)
        elif t == "scan":
            from apps.igtrends import dispatch
            from apps.igtrends.models import IgScanRun

            r = IgScanRun.objects.filter(pk=ref["id"]).first()
            if r is not None and r.state in (IgScanRun.State.QUEUED, IgScanRun.State.RUNNING):
                dispatch.sync_run(r)
    except Exception as exc:  # noqa: BLE001 — همگام‌سازیِ یک مورد نباید بقیه را بخواباند
        logger.warning("mktplan: refresh of %s failed: %s", ref, exc)


def brand_names(store) -> tuple[str, str]:
    """(نامِ لاتین، نامِ فارسیِ نمایشی)ِ برندِ فروشگاه برای برچسبِ پیوندها؛ خطا ⇒ ('', ''). ورودی: store؛ خروجی: tuple[str, str]."""
    try:
        from apps.stores import brand as brand_mod

        return str(store.name or "").strip(), brand_mod.display_name(store)
    except Exception:  # noqa: BLE001 — فقط نمایش است
        return "", ""


def derive(item: PlanItem, *, refresh: bool = False, names: tuple[str, str] | None = None) -> tuple[str, str]:
    """وضعیتِ زندهٔ یک کار از روی پیوندهایش. ⇒ (وضعیت، پیامِ کوتاه). پیوندها را هم با وضعیتِ تازه به‌روز می‌کند.

    (۱۲/۱۳) یادداشتِ هر پیوند فارسی است (``refs.public_note``؛ متنِ خامِ انگلیسی فقط یک بار در لاگ)؛ برچسبِ پیوند از عنوانِ امروزِ همان ردیف و با نامِ
    فارسیِ برند (``refs.live_label``؛ ``names`` = (لاتین، فارسی)، نبود ⇒ از فروشگاهِ برنامه)؛ پیوندِ ناموفقی که پیوندِ «آماده»ٔ هم‌نوعی جایش را نگرفته کار را
    «ناموفق» نشان می‌دهد، نه «آماده برای تأیید» (کارتِ «شخصیتِ برند» با کارِ تصویرِ ناموفق «آماده» دیده می‌شد)."""
    meta = item.meta or {}
    if names is None:
        names = brand_names(item.plan.store) if item.plan_id else ("", "")
    rows = []
    new_refs = []
    for r in item.refs or []:
        if refresh:
            _refresh_ref(r)
        st, raw = refs.state_of(r)
        note = refs.public_note(raw)
        if note != raw and r.get("note") != note:                  # متنِ خامِ فنی فقط در لاگِ سرور (یک بار، وقتی یادداشت عوض می‌شود)
            logger.warning("mktplan: %s %s#%s %s: %s", item.key, r.get("type"), r.get("id"), st, str(raw)[:300])
        new_refs.append({**r, "state": st, "note": note, "label": refs.live_label(r, *names)})
        rows.append((st, note, r))
    item.refs = new_refs
    live = [x for x in rows if x[0] != refs.MISSING]
    pick = lambda *states: next((x for x in live if x[0] in states), None)  # noqa: E731
    waiting, running = pick(refs.WAITING), pick(refs.RUNNING)
    ready = pick(refs.READY, refs.DONE)
    ready_types = {x[2].get("type") for x in live if x[0] in (refs.READY, refs.DONE)}
    failed = next((x for x in live if x[0] == refs.FAILED and x[2].get("type") not in ready_types), None) or pick(refs.FAILED)
    if failed is not None and failed[2].get("type") not in ready_types and ready is not None:
        ready = None                                                # بخشی از کار (مثلاً تصویرِ هوش مصنوعی) ناموفق است و جایگزینِ آماده ندارد ⇒ کار آماده نیست
    has_draft = bool(pick(refs.DRAFT)) or bool(item.draft)
    needs_you = meta.get("needs_you")
    if waiting:
        return S.WAITING_NODE, waiting[1] or "منتظرِ سرورِ پردازش"
    if running:
        return S.RUNNING, running[1] or "در حالِ ساخت"
    if failed and not ready:
        return S.FAILED, failed[1] or "ناموفق"
    if needs_you and not ready:
        return S.NEEDS_YOU, str(needs_you)
    if ready:
        return S.READY, ready[1] or "آماده"
    if meta.get("waiting_node"):
        return S.WAITING_NODE, str(meta["waiting_node"])
    if has_draft:
        return S.DRAFTED, item.message or "پیش‌نویس آماده است"
    if item.last_error:
        return S.FAILED, producers.public_error(item.last_error)[:200]      # مالک نامِ کلاسِ پایتون («ValueError: …») را نمی‌بیند
    return S.PLANNED, item.message or ""


def _identity_gate(item: PlanItem, status: str, msg: str) -> tuple[str, str]:
    """نگهبانِ «هویتِ کانال» پیش از «آماده»: کارِ پیش‌نویس/آماده‌ای که با هویتِ ثبت‌شدهٔ کانال نمی‌خواند (انحرافِ موضوع، سبک یا لحن) به
    «نیازمندِ شما» می‌رود و پیامش هشدارِ فارسی است؛ اصلاحِ یک‌کلیکی در `meta["identity"]["warnings"]` است.

    فقط وقتی فروشگاه هویتِ فعال دارد کاری می‌کند؛ کارِ تأیید/رد‌شده یا کاری که مالک «انحرافِ عمدی» زده دست‌نخورده می‌ماند.
    """
    if status not in (S.READY, S.DRAFTED) or item.decision:
        return status, msg
    try:
        from apps.channel_identity import hooks as identity_hooks

        rep = identity_hooks.guard_plan_item(item)
    except Exception as exc:  # noqa: BLE001 — لایهٔ هویت هرگز همگام‌سازی را نمی‌شکند
        logger.info("mktplan: identity guard skipped for %s: %s", item.pk, exc)
        return status, msg
    if rep and rep.get("verdict") == "drift" and not (item.meta or {}).get("identity_ignored"):
        first = (rep.get("warnings") or [{}])[0].get("text") or "از هویتِ کانال دور شده است."
        from apps.common.fatext import fa_digits

        return S.NEEDS_YOU, f"با هویتِ کانال نمی‌خواند ({fa_digits(rep.get('score'))}٪): {first}"
    return status, msg


def sync_item(item: PlanItem, *, refresh: bool = False, names: tuple[str, str] | None = None) -> bool:
    """همگام‌سازیِ «item»

    ورودی: item, refresh=False، names (نامِ لاتین/فارسیِ برند؛ ``derive``)؛ خروجی: bool.
    اثر جانبی: نوشتن در دیتابیس.
    فراخوانی می‌کند: derive.
    فراخوانی‌شده از: همین فایل: sync_plan؛ فایل‌های دیگر: mktplan/views.py؛ آزمون‌ها.
    """
    status, msg = derive(item, refresh=refresh, names=names)
    status, msg = _identity_gate(item, status, msg)
    changed = status != item.status or (msg and msg != item.message and status in (S.WAITING_NODE, S.RUNNING, S.FAILED, S.NEEDS_YOU, S.READY))
    if status in (S.WAITING_NODE, S.RUNNING, S.FAILED, S.NEEDS_YOU, S.READY) and msg:
        item.message = msg[:300]
    item.status = status
    item.save(update_fields=["status", "message", "refs", "meta", "updated_at"])
    return bool(changed)


def sync_plan(plan: MarketingPlan, *, refresh: bool = False) -> dict:
    """همگام‌سازیِ «plan»

    ورودی: plan, refresh=False؛ خروجی: dict.
    فراخوانی می‌کند: sync_item.
    فراخوانی‌شده از: همین فایل: run_plan, tick؛ فایل‌های دیگر: mktplan/views.py,
    mktplan/management/commands/marketing_plan_run.py؛ آزمون‌ها.
    """
    n = 0
    names = brand_names(plan.store)
    for item in plan.items.all():
        if sync_item(item, refresh=refresh, names=names):
            n += 1
    return {"changed": n}


# ----------------------------------------------------------------------------- اجرا

def _lock(plan: MarketingPlan, now) -> bool:
    """قفل‌کردن (متدِ «lock»)

    ورودی: plan, now؛ خروجی: bool.
    مدل‌ها ⇐ نوشتن: MarketingPlan.
    اثر جانبی: نوشتن در دیتابیس.
    """
    cutoff = now - timedelta(seconds=LOCK_S)
    got = MarketingPlan.objects.filter(pk=plan.pk).filter(Q(running_since__isnull=True) | Q(running_since__lt=cutoff)).update(running_since=now)
    return bool(got)


def _unlock(plan: MarketingPlan) -> None:
    """بازکردنِ قفل (متدِ «unlock»)

    ورودی: plan؛ خروجی: None.
    مدل‌ها ⇐ نوشتن: MarketingPlan.
    اثر جانبی: نوشتن در دیتابیس.
    فراخوانی‌شده از: همین فایل: run_plan؛ فایل‌های دیگر: processing/instance_lock.py.
    """
    MarketingPlan.objects.filter(pk=plan.pk).update(running_since=None)


def run_plan(plan: MarketingPlan, *, user=None, keys=None, kinds_only=None, log=None, force: bool = False, again: bool = False) -> dict:
    """همهٔ کارها (یا فقط ``keys``/``kinds_only``) را می‌سازد؛ ``again`` = مالک «دوباره بساز»ِ همین کار را زده. ⇒ {ran, ok, failed, waiting, skipped, log[]}."""
    now = timezone.now()
    if not _lock(plan, now) and not force:
        return {"ran": 0, "ok": 0, "failed": 0, "waiting": 0, "skipped": 0, "log": ["اجرای دیگری هنوز در جریان است"], "busy": True}
    lines: list[str] = []

    def say(msg: str) -> None:
        """یک پیام را به گزارشِ اجرا اضافه می‌کند.

        ورودی: msg؛ خروجی: None.
        """
        lines.append(msg)
        if log:
            log(msg)

    out = {"ran": 0, "ok": 0, "failed": 0, "waiting": 0, "skipped": 0}
    try:
        f = facts_mod.store_facts(plan.store)
        ctx = producers.Ctx(plan=plan, store=plan.store, user=user, f=f, log=say, again=again)
        for item in plan.items.order_by("day", "order", "id"):
            if keys and item.key not in keys:
                continue
            if kinds_only and item.kind not in kinds_only:
                continue
            if item.decision in ("skipped", "approved", "done"):
                out["skipped"] += 1
                continue
            res = producers.run_one(ctx, item)
            meta = dict(item.meta or {})
            meta["tries"] = int(meta.get("tries") or 0) + (0 if res["ok"] else 1)
            item.meta = meta
            item.save()
            out["ran"] += 1
            out["ok" if res["ok"] else "failed"] += 1
            out["waiting"] += int(res["waiting"])
            say(f"{item.key}: {'✓' if res['ok'] else '✗'} {item.message or item.last_error}"[:240])
        carousel.refresh_plan(plan, user)                                 # (۴٫۵۶) متنِ کاروسل ⇒ اسلایدِ آمادهٔ انتشار، با رنگ و لوگوی برند
        sync_plan(plan, refresh=True)
    finally:
        _unlock(plan)
    plan.last_run_at = timezone.now()
    plan.last_run = {"at": plan.last_run_at.isoformat(), "by": getattr(user, "username", "") if getattr(user, "is_authenticated", False) else "خودکار",
                     "counts": counts(plan), **{k: v for k, v in out.items()}, "log": lines[-60:]}
    plan.save(update_fields=["last_run_at", "last_run", "updated_at"])
    return {**out, "log": lines}


def run_background(plan: MarketingPlan, user=None, keys=None) -> str:
    """اجرا را در پس‌زمینه می‌اندازد (Celery، وگرنه رشته). ⇒ «celery» یا «thread»."""
    try:
        from .tasks import run_plan_task

        run_plan_task.delay(plan.pk, getattr(user, "pk", None), list(keys) if keys else None)
        return "celery"
    except Exception:  # noqa: BLE001 — بروکر نیست
        def work():
            """کارِ اجرای برنامه را در پس‌زمینه انجام می‌دهد و خطایش را ثبت می‌کند.

            فراخوانی می‌کند: run_plan.
            """
            try:
                run_plan(plan, user=user, keys=set(keys) if keys else None)
            except Exception:  # noqa: BLE001
                logger.exception("mktplan: background run failed")
            finally:
                try:
                    from django.db import connection

                    connection.close()
                except Exception:  # noqa: BLE001
                    pass

        threading.Thread(target=work, name=f"mktplan-run-{plan.pk}", daemon=True).start()
        return "thread"


def counts(plan: MarketingPlan) -> dict:
    """شمارِ آیتم‌های برنامه را به‌تفکیکِ وضعیت برمی‌گرداند.

    ورودی: plan؛ خروجی: dict.
    """
    by: dict[str, int] = {}
    decided = 0
    for i in plan.items.all():
        by[i.status] = by.get(i.status, 0) + 1
        if i.decision:
            decided += 1
    total = sum(by.values())
    # (۱۲/۱۳) «در حالِ ساخت» و «برنامه‌ریزی شد» هم شمرده می‌شوند تا کارت‌های آمار جمعشان همان «کار در برنامه» باشد (۳۱+۶+۵ ≠ ۴۵ بود)
    return {"total": total, "by_status": by, "decided": decided,
            "waiting_node": by.get(S.WAITING_NODE, 0), "needs_you": by.get(S.NEEDS_YOU, 0), "failed": by.get(S.FAILED, 0),
            "ready": by.get(S.READY, 0) + by.get(S.DRAFTED, 0), "running": by.get(S.RUNNING, 0), "planned": by.get(S.PLANNED, 0)}


# ----------------------------------------------------------------------------- پولیش با هوش مصنوعی

_POLISHABLE = {"post", "carousel", "story", "reel", "profile", "email", "sms", "dm", "line_post"}
#: عقب‌نشینیِ پلکانیِ پولیش بعد از شکستِ پیاپی (دقیقه): ۱۵، ۴۵، ۱۲۰، ۳۶۰، ۷۲۰ (سقف). شکستِ تازه نمی‌گذارد هر ۱۰ دقیقه دوباره بکوبیم (۱۲/۰۵: ۳۶ تا ۵۰ شکست در ساعت)
BACKOFF_MIN = (15, 45, 120, 360, 720)
#: پولیشی که سه بار «همان قالب» برگرداند رها می‌شود (ai_wait می‌ماند؛ مالک می‌بیند و خودش ویرایش می‌کند)
MAX_NOOP = 3


def _now() -> dt.datetime:
    """اکنون (UTC، با منطقهٔ زمانی)؛ جدا شده تا آزمون بتواند عوضش کند."""
    return timezone.now()


def _until(minutes: int) -> str:
    """لحظهٔ «minutes دقیقه بعد» به‌صورتِ ISO."""
    return (_now() + timedelta(minutes=minutes)).isoformat()


def _waiting(until_iso) -> bool:
    """آیا لحظهٔ ``until_iso`` هنوز نرسیده؟ (خالی یا نامعتبر ⇒ نه)"""
    try:
        return bool(until_iso) and dt.datetime.fromisoformat(str(until_iso)) > _now()
    except ValueError:
        return False


def plan_backoff(plan: MarketingPlan) -> dict:
    """حالتِ عقب‌نشینیِ پولیشِ این برنامه: {fails، until، why} (در ``plan.summary['ai_backoff']``)."""
    return dict((plan.summary or {}).get("ai_backoff") or {})


def _set_backoff(plan: MarketingPlan, state: dict | None) -> None:
    """حالتِ عقب‌نشینی را در ``plan.summary`` می‌نویسد (None ⇒ پاک)."""
    summary = dict(plan.summary or {})
    if state:
        summary["ai_backoff"] = state
    else:
        summary.pop("ai_backoff", None)
    plan.summary = summary
    plan.save(update_fields=["summary", "updated_at"])


def _record_failure(plan: MarketingPlan, item: PlanItem, why: str, *, noop: bool = False) -> None:
    """شکستِ پولیش را برای کار (و برنامه) ثبت و موعدِ تلاشِ بعدی را پلکانی عقب می‌برد؛ ``noop`` = «همان قالب»."""
    meta = dict(item.meta or {})
    pol = dict(meta.get("polish") or {})
    pol["noop" if noop else "fails"] = int(pol.get("noop" if noop else "fails") or 0) + 1
    n = int(pol.get("noop") or 0) + int(pol.get("fails") or 0)
    pol["next"] = _until(BACKOFF_MIN[min(n - 1, len(BACKOFF_MIN) - 1)])
    pol["why"] = str(why)[:200]
    meta["polish"] = pol
    item.meta = meta
    item.save(update_fields=["meta", "updated_at"])
    if not noop:                                                   # «همان قالب» خرابیِ سرویس نیست؛ فقط شکستِ واقعی کلِ برنامه را عقب می‌برد
        st = plan_backoff(plan)
        fails = int(st.get("fails") or 0) + 1
        _set_backoff(plan, {"fails": fails, "until": _until(BACKOFF_MIN[min(fails - 1, len(BACKOFF_MIN) - 1)]), "why": str(why)[:200]})


def _clear_polish_state(plan: MarketingPlan, item: PlanItem) -> None:
    """پولیشِ موفق: شمارنده‌های خطای کار و عقب‌نشینیِ برنامه پاک می‌شود."""
    meta = dict(item.meta or {})
    meta.pop("polish", None)
    item.meta = meta
    if plan_backoff(plan):
        _set_backoff(plan, None)


def _apply_text(item: PlanItem, new: str, old: str) -> None:
    """متنِ تازه را به کارتِ برنامه و کارِ بوردِ کمپین/ارسالِ گروهیِ وصل‌شده هم می‌رساند (فقط جایی که هنوز همان متنِ قدیم است)."""
    from apps.campaigns.tasks_board import CampaignTask
    from apps.inbox.models import Broadcast

    for r in refs.of_type(item, "campaign_task"):
        t = CampaignTask.objects.filter(pk=r["id"]).first()
        if t is not None and old in (t.detail or ""):
            t.detail = t.detail.replace(old, new)
            t.save(update_fields=["detail", "updated_at"])
    for r in refs.of_type(item, "broadcast"):
        b = Broadcast.objects.filter(pk=r["id"], status=Broadcast.Status.DRAFT).first()
        if b is not None and b.text in (old, tracking.sendable(old)):          # ارسالِ گروهی متنِ «قابلِ‌ارسال» (لینکِ ردیابی به‌جای نشانیِ خام) را می‌گیرد
            b.text = tracking.sendable(new)
            b.save(update_fields=["text", "updated_at"])


def fill_item_slots(item: PlanItem, f: dict, *, variant: int = 0) -> bool:
    """جای‌گیرهای شناخته‌شدهٔ پیش‌نویس را از واقعیت‌های فروشگاه می‌نویسد و وضعیتِ «نیازمندِ شما» را تازه می‌کند. ⇒ آیا متن عوض شد؟"""
    old = item.draft or ""
    new = drafts.sync_note(slots_mod.fill_known(old, f, variant=variant))
    changed = new != old
    if changed:
        item.draft = new
        _apply_text(item, new, old)
    item.meta = {**slots_mod.status_after({k: v for k, v in (item.meta or {}).items()}, item.draft), "checks": drafts.check(item.draft, f)}
    return changed


def polish_item(plan: MarketingPlan, item: PlanItem, f: dict, *, ask=None) -> str:
    """پیش‌نویسِ قاعده‌محور را با هوش مصنوعی بازنویسی می‌کند. ⇒ «ok» | «skip» | «busy:…» | «unchanged:…» | دلیلِ فارسیِ ناموفقی.

    پیش از هوش مصنوعی، جای‌گیرهای قابلِ‌پرشدن از واقعیت‌های فروشگاه پر می‌شود (بی‌هوش‌مصنوعی). اگر جوابِ هوش مصنوعی همان قالب بود ``ai_wait`` پاک نمی‌شود
    (کارِ بی‌نتیجه «انجام‌شده» نیست). «busy» شکست نیست (گره سرگرم/در صف)؛ بقیهٔ ناکامی‌ها شمارنده و عقب‌نشینیِ پلکانی می‌گیرند."""
    if item.kind == "ideas":
        from apps.ideabank import fill, generator

        ok, why = plan_ai.available(plan.store)
        if not ok and ask is None:
            return why
        try:
            res = generator.generate_and_save(plan.store, count=6, use_ai=True, ctx=fill.context(plan.store), topic=f.get("flagship", ""),
                                              facts=[x for x in (f.get("one_liner"), f.get("tagline")) if x], variation=2)
        except ValueError as exc:
            item.ai_wait = False
            item.save(update_fields=["ai_wait", "updated_at"])
            return str(exc)
        item.ai_wait = res["via"] == "formula"
        item.meta = {**(item.meta or {}), "polished_by": (res.get("ai") or {}).get("label", "")}
        item.save(update_fields=["ai_wait", "meta", "updated_at"])
        return "ok" if not item.ai_wait else (res.get("message") or "هوش مصنوعی در دسترس نبود")[:200]
    refocus = bool((item.meta or {}).get("identity_refocus"))      # «بازنویسی در حوزهٔ کانال» (اصلاحِ یک‌کلیکیِ انحرافِ موضوع؛ ۱۲/۲۰)
    if item.kind not in _POLISHABLE or not item.draft or ((item.meta or {}).get("adopted") and not refocus):
        item.ai_wait = False
        item.save(update_fields=["ai_wait", "updated_at"])
        return "skip"
    if fill_item_slots(item, f):
        item.save(update_fields=["draft", "meta", "updated_at"])
    out = plan_ai.polish_outcome(plan.store, f, item.draft, kinds.label(item.kind), ask=ask, extra=_refocus_extra(plan.store) if refocus else "",
                                 key=item.kind)
    if out.kind == "skipped":
        return out.reason
    if out.kind == "busy":                                           # گره سرگرم است: شکست نیست، شمارنده نمی‌خورد؛ تیکِ بعد همان درخواستِ در صف را تحویل می‌گیرد
        meta = dict(item.meta or {})
        meta["polish"] = {**(meta.get("polish") or {}), "pending_since": (meta.get("polish") or {}).get("pending_since") or _now().isoformat(), "why": out.reason[:200]}
        item.meta = meta
        item.save(update_fields=["meta", "updated_at"])
        return "busy:" + out.reason
    if out.kind == "unchanged":
        _record_failure(plan, item, out.reason, noop=True)
        return "unchanged:" + out.reason
    if out.kind != "ok" or out.text is None:
        _record_failure(plan, item, out.reason)
        return out.reason
    old, new = item.draft, drafts.tidy_hashtag_lines(out.text)
    _apply_text(item, new, old)
    item.draft, item.ai_wait = new, False
    _clear_polish_state(plan, item)
    item.meta = {**slots_mod.status_after(item.meta, new), "polished": True, "checks": drafts.check(new, f)}
    if refocus:
        item.meta.pop("identity_refocus", None)
        item.meta["identity_refocused"] = _now().isoformat()
    item.save(update_fields=["draft", "ai_wait", "meta", "updated_at"])
    return "ok"


def _refocus_extra(store) -> str:
    """دستورِ اضافهٔ پولیش برای «بازنویسی در حوزهٔ کانال»: بلوکِ هویتِ کانال + جملهٔ صریحِ «در حوزه بمان».

    ورودی: store. خروجی: متنِ انگلیسی (با مقدارهای فارسی) برای انتهای پرامپت؛ بدونِ هویت ⇒ فقط جملهٔ دستور. اثرِ جانبی ندارد.
    """
    try:
        from apps.channel_identity import hooks as identity_hooks

        block = identity_hooks.prompt_block(store, "caption")
    except Exception:  # noqa: BLE001 — لایهٔ هویت اختیاری است
        block = ""
    return (block + "\n\nThis draft drifted away from the channel's niche. Rewrite it so it is clearly about the channel's niche and "
            "products (keep the facts and any owner placeholders, keep the content kind), follow the caption policy above and never break "
            "a NEVER rule.")


# ----------------------------------------------------------------------------- تیکِ پس‌زمینه

def _needs_rerun(item: PlanItem, node_on: bool) -> bool:
    """بررسیِ نیازِ «rerun» (خروجی True/False)

    ورودی: item, node_on؛ خروجی: bool.
    فراخوانی‌شده از: همین فایل: tick؛ آزمون‌ها.
    """
    if item.decision:
        return False
    tries = int((item.meta or {}).get("tries") or 0)
    if (item.meta or {}).get("retry_soon") and tries < MAX_TRIES:        # مثلاً پروژهٔ سه‌بعدی هنوز صحنه ندارد؛ رندرش را همین تیک صف کن (گره روشن نباشد هم)
        return True
    if item.status == S.FAILED and tries < MAX_TRIES:
        return True
    if item.status == S.NEEDS_YOU and item.kind == "ideas":            # بانکِ ایده پر بود؛ مالک ایده حذف کرد یا محصول/واقعیتِ تازه افزود ⇒ دوباره امتحان (امضای بانک عوض شده)
        sig = (item.meta or {}).get("pool_sig")
        return bool(sig) and sig != producers.ideas_signature(item.plan.store)
    if item.status == S.PLANNED:
        return True
    if item.status == S.WAITING_NODE and node_on and (item.meta or {}).get("waiting_node"):
        return True
    if node_on and item.needs_node and any(r.get("state") in (refs.CANCELLED, refs.MISSING) for r in item.refs or []):
        return True
    return False


def tick(plan_id: int | None = None, *, ask=None) -> dict:
    """همگام‌سازی + پیش‌بردنِ کارهای منتظر. ⇒ {plans, rerun, polished}."""
    plans = MarketingPlan.objects.filter(autorun=True)
    if plan_id:
        plans = plans.filter(pk=plan_id)
    out = {"plans": 0, "rerun": 0, "polished": 0}
    node = node_state()
    try:                                                                  # (۱۲/۱۳) کارِ منتظرِ تاریخ‌گذشته نمی‌ماند و برنامه‌های یک فروشگاه روی هم نمی‌افتند
        out["calendar"] = pace.settle_all(store_ids=None if not plan_id else list(plans.values_list("store_id", flat=True)))
    except Exception:  # noqa: BLE001 — تقویم نباید تیک را بخواباند
        logger.exception("mktplan: calendar settle failed")
    for plan in plans.select_related("store"):
        out["plans"] += 1
        try:
            carousel.refresh_plan(plan)                                    # متنِ تازهٔ کاروسل (بازنویسیِ هوشمند یا ویرایشِ مالک) ⇒ اسلایدها از نو
            sync_plan(plan, refresh=True)
            try:
                tracking.refresh_clicks(plan)                              # شمارِ کلیکِ لینک‌های ردیابی‌شده از nm_insight
            except Exception:  # noqa: BLE001 — فقط نمایش است
                logger.info("mktplan: click refresh failed for plan %s", plan.pk)
            keys = {i.key for i in plan.items.all() if _needs_rerun(i, node["online"])}
            if keys:
                res = run_plan(plan, keys=keys)
                out["rerun"] += res.get("ran", 0)
            todo = [i for i in plan.items.all() if i.ai_wait and not i.decision]
            if todo and node["online"] and _stale_node_backoff(plan_backoff(plan)) and _waiting(plan_backoff(plan).get("until")):
                # عقب‌نشینی به‌خاطرِ «سرورِ پردازش خاموش» بود و سرور حالا روشن است ⇒ موعدش همین حالا می‌رسد (۱۲/۱۳)؛ شمارندهٔ شکست می‌ماند تا شکستِ بعدی باز پلکانی عقب برود
                _set_backoff(plan, {**plan_backoff(plan), "until": _now().isoformat()})
            if todo:
                out["polish_waiting"] = out.get("polish_waiting", 0) + len(todo)
                if _waiting(plan_backoff(plan).get("until")):          # عقب‌نشینیِ پلکانیِ برنامه: این تیک به هوش مصنوعی دست نمی‌زند
                    out["polish_backoff"] = out.get("polish_backoff", 0) + 1
                    continue
                f = facts_mod.store_facts(plan.store)
                ok, _why = plan_ai.available(plan.store)
                if ok or ask is not None:
                    tried = 0
                    for item in todo:
                        pol = (item.meta or {}).get("polish") or {}
                        if _waiting(pol.get("next")) or int(pol.get("noop") or 0) >= MAX_NOOP:
                            continue
                        res = polish_item(plan, item, f, ask=ask)
                        tried += 1
                        if res == "ok":
                            out["polished"] += 1
                        elif res.startswith("busy:"):
                            out["polish_busy"] = out.get("polish_busy", 0) + 1
                            break                                          # گره سرگرم است؛ بقیه هم همین‌طورند
                        elif res != "skip" and not res.startswith("unchanged:"):
                            break                                          # شکستِ واقعی: بقیه را در همین تیک نمی‌کوبیم
                        if tried >= POLISH_PER_TICK:
                            break
        except Exception:  # noqa: BLE001 — یک برنامهٔ خراب نباید تیکِ بقیه را بگیرد
            logger.exception("mktplan: tick failed for plan %s", plan.pk)
    return out


# ----------------------------------------------------------------------------- خروجیِ API

def _py_prefixed(text: str) -> bool:
    """آیا متن با نامِ کلاسِ خطای پایتون («ValueError: …») شروع می‌شود؟ (پیامِ کارِ ناموفقِ قدیمی که پیش از این اصلاح ذخیره شده بود.)"""
    return bool(producers._PY_ERR_PREFIX.match(str(text or "")))


def item_public(i: PlanItem) -> dict:
    """یک آیتمِ برنامه را برای پاسخِ API به dict تبدیل می‌کند.

    ورودی: i؛ خروجی: dict.
    فراخوانی‌شده از: همین فایل: plan_public؛ فایل‌های دیگر: mktplan/views.py.
    """
    meta = i.meta or {}
    date = meta.get("date") or ""
    return {
        "weekday": clock.WEEKDAYS_FA[dt.date.fromisoformat(date).weekday()] if date else "",
        "id": i.pk, "key": i.key, "day": i.day, "order": i.order, "week": meta.get("week") or (1 if i.day <= 7 else 2), "date": date,
        "date_fa": clock.jalali(dt.date.fromisoformat(date)) if date else "",
        "when_fa": clock.fa_when(i.scheduled_for) if i.scheduled_for else "",
        "kind": i.kind, "kind_label": kinds.label(i.kind), "group": kinds.group_of(i.kind), "section": i.section,
        "url": kinds.url_for(i.section, i.plan.store_id) if i.section else "", "title": i.title, "brief": i.brief, "draft": i.draft,
        "draft_plain": fatext.strip_marks(i.draft),
        "status": i.status, "status_label": kinds.STATUS_FA.get(i.status, i.status), "decision": i.decision,
        "decision_label": kinds.DECISION_FA.get(i.decision, ""), "needs_node": i.needs_node, "ai_wait": i.ai_wait,
        "needs_you": meta.get("needs_you") or "", "open_slots": meta.get("open_slots") or slots_mod.open_slots(i.draft), "message": producers.public_error(i.message) if _py_prefixed(i.message) else i.message,
        "error": producers.public_error(i.last_error),
        "checks": meta.get("checks") or [], "link": meta.get("link") or {}, "polish": _polish_public(meta),
        "adopted": bool(meta.get("adopted")), "polished": bool(meta.get("polished")), "companion": meta.get("for") or "",
        "tone": meta.get("tone") or None, "tone_source": meta.get("tone_source") or "", "tone_reason": meta.get("tone_reason") or "",
        "identity": meta.get("identity") or None, "identity_ignored": bool(meta.get("identity_ignored")),
        # «در صفِ بازنویسی در حوزه» فقط وقتی راست است که کار واقعاً منتظرِ هوش مصنوعی باشد؛ علامتِ کهنه (مثلاً پس از ویرایشِ دستی) دکمه را قفل نمی‌کند (۱۲/۲۰)
        "identity_refocus": bool(meta.get("identity_refocus")) and bool(i.ai_wait),
        "refs": [{"type": r.get("type"), "id": r.get("id"), "label": r.get("label", ""), "url": r.get("url", ""), "state": r.get("state", ""),
                  "note": refs.public_note(r.get("note", ""))} for r in (i.refs or [])],          # یادداشتِ قدیمیِ ذخیره‌شده با متنِ انگلیسی هم فارسی نمایش داده می‌شود (۱۲/۱۳)
    }


def plan_overlap(plan: MarketingPlan) -> dict:
    """دو برنامهٔ هم‌زمانِ یک فروشگاه (مثلاً «عمومی» و «خط‌های محصول» روی همان روزها): {other, days، same_day_items، message}؛ بی‌هم‌پوشانی ⇒ {}.

    فقط هشدارِ تقویم است؛ برای رفعش «هم‌آهنگ‌کردن» (``action=merge``) برنامهٔ دوم را بعد از اولی شروع می‌کند. (۱۲/۱۳) تیکِ پس‌زمینه
    (``pace.settle_all``) خودش برنامه‌ها را پشتِ سرِ هم می‌چیند، پس این هشدار حداکثر تا تیکِ بعد دیده می‌شود؛ دورِ بایگانی‌شده حساب نمی‌شود."""
    others = MarketingPlan.objects.filter(store=plan.store).exclude(pk=plan.pk)
    mine_end = plan.start_date + timedelta(days=max(1, plan.days) - 1)
    for other in others:
        if pace.is_archived(other) or pace.is_archived(plan):           # دورِ بایگانی‌شده تاریخچه است؛ هم‌پوشانی با آن معنا ندارد (۱۲/۱۳)
            continue
        o_end = other.start_date + timedelta(days=max(1, other.days) - 1)
        lo, hi = max(plan.start_date, other.start_date), min(mine_end, o_end)
        if lo <= hi:
            days = (hi - lo).days + 1
            n_mine = plan.items.exclude(decision__in=("done", "skipped")).count()
            n_other = other.items.exclude(decision__in=("done", "skipped")).count()
            return {"other": other.key, "other_name": other.name, "days": days, "items": n_mine + n_other,
                    "message": f"برنامهٔ «{other.name}» روی {fatext.fa_digits(str(days))} روز از همین روزها هم‌زمان است ({fatext.fa_digits(str(n_mine + n_other))} کار)؛ برای جلوگیری از تکرار «هم‌آهنگ‌کردن» را بزنید."}
    return {}


#: دلیلِ عقب‌نشینی‌ای که «سرورِ پردازش/گره خاموش یا در دسترس نبود» بود (با روشن‌شدنِ سرور کهنه می‌شود): هم واژهٔ سرور/گره و هم واژهٔ خاموشی لازم است
_NODE_WORDS = ("سرورِ پردازش", "سرور", "گره", "Ollama", "node")
_OFF_WORDS = ("خاموش", "در دسترس نیست", "در دسترس نبود", "روشن نیست", "وصل نیست", "offline", "unreachable")


def _stale_node_backoff(backoff: dict) -> bool:
    """آیا دلیلِ عقب‌نشینیِ پولیش «سرورِ پردازش/گره خاموش یا در دسترس نبود» بوده؟ (فقط «متیس اعتبار ندارد» نه.) ورودی: backoff ({fails، until، why})؛ خروجی: bool."""
    why = str((backoff or {}).get("why") or "")
    return bool(why) and any(w in why for w in _NODE_WORDS) and any(w in why for w in _OFF_WORDS)


def backoff_public(plan: MarketingPlan, node: dict) -> dict:
    """عقب‌نشینیِ پولیش برای نمایش (۱۲/۱۳): اگر دلیلش «سرورِ پردازش خاموش است» بوده و سرور الان روشن است، دلیل کهنه است و کنارِ «سرورِ پردازش روشن است»
    تناقض می‌ساخت ⇒ «در آخرین تلاش سرورِ پردازش در دسترس نبود؛ حالا روشن است و تیکِ بعدی دوباره امتحان می‌کند». دلیلِ فنیِ انگلیسی ⇒ جملهٔ فارسی.
    ورودی: plan، node (``node_state``)؛ خروجی: dict (همان کلیدها + ``stale``؛ عقب‌نشینیِ گذشته‌موعد ⇒ {}). بدونِ اثرِ جانبی."""
    b = plan_backoff(plan)
    if not b or not _waiting(b.get("until")):
        return {}                                                   # موعدِ عقب‌نشینی گذشته ⇒ فعال نیست و چیزی برای نمایش ندارد
    why = str(b.get("why") or "")
    if errors.is_technical(why):
        why = errors.public_text(why)
    stale = bool(node.get("online")) and _stale_node_backoff(b)
    if stale:
        why = "در آخرین تلاش سرورِ پردازش در دسترس نبود؛ حالا روشن است و تیکِ بعدی (حداکثر ۱۰ دقیقه) دوباره امتحان می‌کند"
    return {**b, "why": why, "stale": stale}


def _polish_public(meta: dict) -> dict:
    """وضعِ پولیشِ یک کار برای نمایش: چند بار ناکام/همان‌قالب، موعدِ تلاشِ بعد، یا «در صفِ سرورِ پردازش»."""
    pol = (meta or {}).get("polish") or {}
    if not pol:
        return {}
    return {"fails": int(pol.get("fails") or 0), "noop": int(pol.get("noop") or 0), "next": pol.get("next") or "", "why": pol.get("why") or "",
            "pending": bool(pol.get("pending_since")), "gave_up": int(pol.get("noop") or 0) >= MAX_NOOP}


def plan_public(plan: MarketingPlan) -> dict:
    """برنامه را با آیتم‌ها، شمارنده‌ها و وضعِ هوش مصنوعی برای API می‌سازد.

    ورودی: plan؛ خروجی: dict.
    فراخوانی می‌کند: item_public, counts, node_state.
    فراخوانی‌شده از: فایل‌های دیگر: mktplan/views.py؛ آزمون‌ها.
    """
    ok, why = plan_ai.available(plan.store)
    node = node_state()
    items = [item_public(i) for i in plan.items.select_related("plan").order_by("day", "order", "id")]
    return {
        "id": plan.pk, "key": plan.key, "name": plan.name, "goal": plan.goal, "start_date": plan.start_date.isoformat(),
        "start_fa": clock.jalali(plan.start_date), "days": plan.days, "autorun": plan.autorun, "summary": plan.summary,
        "last_run": plan.last_run or {}, "last_run_at": plan.last_run_at.isoformat() if plan.last_run_at else None,
        "running": bool(plan.running_since and plan.running_since > timezone.now() - timedelta(seconds=LOCK_S)),
        "counts": counts(plan), "items": items, "node": node, "ai": {"ok": bool(ok), "why": errors.public_text(why) if errors.is_technical(why) else why,
                                                                     "backoff": backoff_public(plan, node)},
        "ended": plan.start_date + timedelta(days=max(1, plan.days) - 1) < clock.today_tehran(), "suggested_start": shift_mod.suggested_next_start(plan).isoformat(),
        "overlap": plan_overlap(plan), "link_base": {"url": tracking.public_base(), "warning": tracking.base_problem()},
        "groups": kinds.GROUPS, "status_labels": kinds.STATUS_FA,
    }
