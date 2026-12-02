"""کارهای Celery ِ استودیوی موشن.

  · site_render_task  ⇒ رندرِ سایت (یک‌به‌یک، با قفل)
  · poll_render_task  ⇒ وضعیتِ کارِ گره را دنبال می‌کند و وقتی تمام شد ویدیو را در رسانهٔ فروشگاه می‌گذارد.
    نخِ Celery گرو نمی‌ماند: خودش را دوباره در صف می‌گذارد (۶ ثانیه وقتی گره آنلاین است، ۳۰ ثانیه وقتی نیست، تا ۴۸ ساعت).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: schedule_poll، poll_render_task، site_render_task، prepare_render_task، critique_task، qa_running،
# qa_start_state، qa_task و 4 مورد دیگر
# وابسته به: compute، compute.services، motion.critique، motion.models، motion.pipeline، motion.plans، motion.services و
# 2 مورد دیگر
# توسط: motion.views، motion.views_custom، motion.views_v2
# آزمون‌ها: compute.tests_deferred_e، motion.tests_critique، motion.tests_fix
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from . import pipeline, services
from .models import MotionRender

logger = logging.getLogger(__name__)

POLL_ONLINE = 6
POLL_OFFLINE = 30
POLL_HOURS = 48


def _eager() -> bool:
    """آیا Celery در حالتِ eager (اجرای هم‌زمان؛ برای آزمون) است؟
    خروجی: bool.
    برمی‌گرداند: bool (getattr (settings, 'CELERY_TASK_ALWAYS_EAGER', False))
    """
    return bool(getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False))


def schedule_poll(render_id: int) -> None:
    """پیگیریِ رندرِ موشنِ روی گره را زمان‌بندی می‌کند (در حالتِ eager جداگانه اجرا می‌شود).
    ورودی: render_id: int.
    اثر: صف‌کردنِ تسکِ Celery: poll_render_task؛ فراخوانی‌ها: _eager،
    poll_render_task.apply_async، CS.online_nodes.
    """
    if _eager():
        return
    from apps.compute import services as CS

    online = bool(CS.online_nodes(services.CAPABILITY))
    poll_render_task.apply_async((render_id,), countdown=POLL_ONLINE if online else POLL_OFFLINE)


@shared_task(ignore_result=True, name="apps.motion.tasks.poll_render_task")
def poll_render_task(render_id: int) -> None:
    """تسکِ Celery: وضعِ کارِ رندرِ روی گره را می‌خواند و رندر را به‌روز می‌کند؛ اگر هنوز تمام نشده
    دوباره زمان‌بندی می‌شود.
    ورودی: render_id: int.
    مدل‌ها: MotionRender؛ فراخوانی‌ها: shared_task، services.refresh، schedule_poll.
    """
    r = MotionRender.objects.filter(pk=render_id).select_related("store").first()
    if r is None or r.state not in MotionRender.ACTIVE or r.target != MotionRender.Target.NODE:
        return
    if services.refresh(r):
        return
    if timezone.now() - r.created_at > timedelta(hours=POLL_HOURS):
        return          # کار در صف می‌ماند؛ با باز شدنِ پنل دوباره وارسی می‌شود
    schedule_poll(render_id)


@shared_task(ignore_result=True, name="apps.motion.tasks.site_render_task", time_limit=services.runner.SITE_TIMEOUT_S + 600)
def site_render_task(render_id: int) -> None:
    """تسکِ Celery: رندرِ موشن را روی خودِ سرورِ سایت (نه گره) اجرا می‌کند.
    ورودی: render_id: int.
    مدل‌ها: MotionRender؛ فراخوانی‌ها: shared_task، services.render_on_site.
    """
    r = MotionRender.objects.filter(pk=render_id).select_related("store").first()
    if r is None:
        return
    services.render_on_site(r)


PREPARE_RETRY_S = 60


def _launch(render: MotionRender) -> None:
    """طرحِ نهایی آماده است: گره ⇐ ثبت در صف + poll؛ سایت ⇐ تسکِ رندر."""
    services.start(render)
    render.refresh_from_db()
    if render.state == MotionRender.State.FAILED:
        return
    if render.target == MotionRender.Target.SITE:
        _run(site_render_task, render.pk)
    else:
        schedule_poll(render.pk)


@shared_task(ignore_result=True, name="apps.motion.tasks.prepare_render_task", time_limit=2400)
def prepare_render_task(render_id: int) -> None:
    """کنترلِ کیفیت + صدا، سپس رندر. صدای منتظرِ گره ⇒ خودش را هر ۶۰ ثانیه دوباره می‌آورد (تا ۴۸ ساعت) و با روشن‌شدنِ گره خودکار ادامه می‌دهد."""
    r = MotionRender.objects.filter(pk=render_id).select_related("store", "plan").first()
    if r is None or r.state not in MotionRender.ACTIVE or r.job_uid:
        return
    try:
        outcome = pipeline.prepare_render(r)
    except Exception as exc:  # noqa: BLE001
        logger.exception("motion: prepare of %s failed", render_id)
        services.fail(r, f"آماده‌سازی ناموفق بود: {exc}")
        return
    if outcome == "waiting":
        if timezone.now() - r.created_at > timedelta(hours=POLL_HOURS):
            services.fail(r, "گویندهٔ روی سرورِ پردازش تا ۴۸ ساعت ساخته نشد.")
        elif not _eager():
            prepare_render_task.apply_async((render_id,), countdown=PREPARE_RETRY_S)
        return
    if outcome == "ready":
        r.refresh_from_db()
        if r.state in MotionRender.ACTIVE:
            _launch(r)


@shared_task(ignore_result=True, name="apps.motion.tasks.critique_task", time_limit=1500)
def critique_task(plan_id: int) -> None:
    """نقدِ بصریِ طرح؛ مدل نبود ⇒ «منتظر» و هر ۶۰ ثانیه دوباره (تا ۴۸ ساعت)."""
    from . import critique
    from .models import MotionPlan

    plan = MotionPlan.objects.filter(pk=plan_id).select_related("store").first()
    if plan is None or (plan.critique or {}).get("state") not in ("waiting", "running"):
        return
    state = critique.run(plan)
    # «در صف تا روشن شدنِ سرورِ پردازش» (deferred) خودش بیدار می‌شود؛ حلقهٔ ۶۰ثانیه‌ای فقط وقتی لازم است که برگهٔ صف ساخته نشد
    if state.get("state") == "waiting" and not state.get("queued") and not _eager():
        critique_task.apply_async((plan_id,), countdown=critique.RETRY_S)


QA_STALE_S = 900          # a "running" QA whose last sign of life is older than this is considered dead (worker killed): a new one may start


def qa_running(qa: dict | None) -> bool:
    """آیا یک کنترلِ کیفیتِ زنده در جریان است؟ (ضربان = آخرین رویدادِ پیشرفت)"""
    qa = qa or {}
    if qa.get("state") != "running":
        return False
    try:
        beat = datetime.fromisoformat(qa.get("beat") or qa.get("started_at") or "")
    except ValueError:
        return False
    if timezone.is_naive(beat):
        beat = timezone.make_aware(beat)
    return (timezone.now() - beat).total_seconds() < QA_STALE_S


def qa_start_state() -> dict:
    """وضعِ آغازینِ کنترلِ کیفیت: «در حال اجراست» با زمانِ شروع.
    خروجی: dict.
    """
    now = timezone.now().isoformat()
    return {"state": "running", "summary": "کنترلِ کیفیت در حال اجراست…", "rounds": [], "started_at": now, "beat": now,
            "progress": {"n": 1, "rounds": 3, "phase": "start", "message": "آماده‌سازی…"}}


@shared_task(ignore_result=True, name="apps.motion.tasks.qa_task", time_limit=1500)
def qa_task(plan_id: int, apply_fixes: bool = True, geometry: bool = True) -> None:
    """کنترلِ کیفیتِ یک طرح (قاعده‌ای + هندسهٔ فریم‌ها)؛ اصلاح‌ها یک نسخهٔ قابل‌برگشت می‌شوند و گزارش روی plan.qa می‌ماند.
    در طولِ کار، plan.qa حالتِ «running» دارد با دورهای تمام‌شده و پیامِ پیشرفت (دورِ ۲ از ۳: رندرِ ۴ فریم…) تا پنل زنده نشان بدهد."""
    import json

    from . import plans, specs
    from .models import MotionPlan

    plan = MotionPlan.objects.filter(pk=plan_id).select_related("store").first()
    if plan is None:
        return
    live = (plan.qa if (plan.qa or {}).get("state") == "running" else None) or qa_start_state()

    def push() -> None:
        """وضعِ زندهٔ کنترلِ کیفیت را (با ضربان) در طرحِ موشن ذخیره می‌کند؛ فقط تا وقتی هنوز running است.
        اثر: نوشتن در دیتابیس؛ مدل‌ها: MotionPlan.
        """
        live["beat"] = timezone.now().isoformat()
        MotionPlan.objects.filter(pk=plan_id, qa__state="running").update(qa=live)       # an edit in the meantime (qa reset) stops the updates

    def on_progress(ev: dict) -> None:
        """پیشرفتِ کنترلِ کیفیت (دور، مرحله، پیام) را در وضعِ زنده می‌نویسد.
        ورودی: ev: dict.
        """
        live["progress"] = {k: ev.get(k) for k in ("n", "rounds", "phase", "message")}
        live["summary"] = str(ev.get("message") or live.get("summary") or "")[:200]
        push()

    def on_round(rec: dict) -> None:
        """نتیجهٔ هر دورِ بازبینی را به وضعِ زنده اضافه و ذخیره می‌کند.
        ورودی: rec: dict.
        """
        live["rounds"] = [*live.get("rounds", []), json.loads(json.dumps(rec, default=str))]
        push()

    try:
        report = pipeline.run_qa(plan.store, plan.spec, tag=f"plan{plan.pk}", max_total=specs.MAX_TOTAL_S_NODE, geometry=geometry,
                                 on_progress=on_progress, on_round=on_round, deadline_s=pipeline.QA_DEADLINE_TASK_S)
        rep = pipeline.slim_report(report)
        rep.update(state="done", applied=bool(apply_fixes and report["fixed"]))
        fresh = MotionPlan.objects.filter(pk=plan_id).select_related("store").first()
        if fresh is None:
            return
        if not plans._same(fresh.spec, plan.spec):                        # the owner edited the plan while the check ran: its result is about an older plan
            MotionPlan.objects.filter(pk=plan_id).update(qa={"state": "done", "summary": "طرح در حینِ کنترل ویرایش شد؛ نتیجهٔ این کنترل کنار گذاشته شد. دوباره اجرا کنید.",
                                                          "rounds": [], "remaining": [], "applied": False})
            return
        if apply_fixes and report["fixed"]:
            fresh = plans.commit(fresh, report["spec"], label=rep["summary"][:150], source="qa")
        MotionPlan.objects.filter(pk=fresh.pk).update(qa=rep)
    except Exception as exc:  # noqa: BLE001
        logger.exception("motion: QA task of plan %s failed", plan_id)
        MotionPlan.objects.filter(pk=plan_id).update(qa={"state": "failed", "summary": f"کنترلِ کیفیت ناموفق بود: {exc}"[:300], "rounds": [], "remaining": []})


@shared_task(ignore_result=True, name="apps.motion.tasks.style_check_task", time_limit=900)
def style_check_task(check_id: int) -> None:
    """کنترلِ کیفیتِ یک «سبکِ تازه» (رندرِ واقعیِ فریم‌ها با متنِ فروشگاه)؛ نتیجه روی MotionStyleCheck می‌ماند."""
    from . import stylecheck

    stylecheck.run(check_id)


def dispatch_style_check(check_id: int) -> None:
    """بررسیِ سبکِ check_id را در صف می‌گذارد.
    ورودی: check_id: int.
    کار: _run (style_check_task, check_id)
    """
    _run(style_check_task, check_id)


def schedule_critique(plan) -> dict:
    """درخواستِ نقدِ طرح را ثبت می‌کند (critique.request) و وضعش را برمی‌گرداند.
    ورودی: plan؛ خروجی: dict.
    فراخوانی‌ها: critique.request، _run.
    """
    from . import critique

    state = critique.request(plan)
    _run(critique_task, plan.pk)
    return state


def dispatch(render: MotionRender) -> None:
    """رندرِ تازه‌ساخته را به راه می‌اندازد: [کنترلِ کیفیت + صدا] ⇒ گره (ثبت در صف + poll) یا سایت (تسکِ رندر)."""
    try:
        if render.mode != MotionRender.Mode.CODE and (render.options or {}).get("prepare", True):
            render.state, render.message = MotionRender.State.PREPARING, "آماده‌سازی (کنترلِ کیفیت و صدا)…"
            render.save(update_fields=["state", "message", "updated_at"])
            _run(prepare_render_task, render.pk)
            if (render.options or {}).get("critique") and render.plan_id:
                schedule_critique(render.plan)
            return
        _launch(render)
    except Exception as exc:  # noqa: BLE001
        logger.exception("motion: dispatch of %s failed", render.pk)
        services.fail(render, f"شروعِ رندر ناموفق بود: {exc}")


def _run(task, *args) -> None:
    """تسک را به Celery می‌سپارد؛ اگر بروکر نبود همان‌جا و هم‌زمان اجرایش می‌کند.
    ورودی: task، *args.
    اثر: صف‌کردنِ تسکِ Celery: task؛ فراخوانی‌ها: task.delay، logger.warning، task.
    """
    try:
        task.delay(*args)
    except Exception:  # noqa: BLE001 — بی‌بروکر: همین‌جا
        logger.warning("motion: celery unavailable, running %s inline", task.name)
        task(*args)
