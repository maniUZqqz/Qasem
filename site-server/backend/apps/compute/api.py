"""پروتکلِ گره‌های پردازش (همه با سرآیندِ Authorization: Node <token>) + API ِ کارکنان.

  POST /api/v1/compute/heartbeat/                اعلامِ حضور و توانایی‌ها
  POST /api/v1/compute/claim/                    گرفتنِ یک کار (یا هیچ)
  GET  /api/v1/compute/jobs/<uid>/package/       بستهٔ کار (payload.json + ورودی‌ها)
  POST /api/v1/compute/jobs/<uid>/progress/      پیشرفت؛ پاسخ ممکن است cancel=true باشد
  POST /api/v1/compute/jobs/<uid>/upload/        فایل‌های خروجی (multipart)
  POST /api/v1/compute/jobs/<uid>/finish/        پایان {ok, error, meta, outputs}
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: NodeAuth، node_api، job_json، node_json، heartbeat، claim، package، progress، upload و 18 مورد دیگر
# وابسته به: compute.auto_models، compute.autopilot، compute.commands، compute.dbretry، compute.models، compute.queue،
# compute.report و 9 مورد دیگر
# توسط: compute.transfer، compute.urls، compute.views_commands، compute.views_ollama، compute.views_update، egress.views
# آزمون‌ها: compute.tests_audit_queue، compute.tests_model_catalog
import functools
import logging
import os

from django.contrib.auth.models import AnonymousUser
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import authentication, exceptions, permissions
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.response import Response

from . import queue as QV
from . import report as report_stats
from . import services as SV
from .dbretry import call_with_retry, is_lock_error
from .models import ComputeJob, ComputeNode, ComputeNodeLog, ComputeSettings, new_token

logger = logging.getLogger(__name__)

#: last_seen را بیش از هر این‌قدر ثانیه برای یک گره ننویس (هر درخواستِ گره یک نوشتن بود؛ «آنلاین» = ۹۰ ثانیه)
LAST_SEEN_EVERY_S = 8

#: سرویس‌هایی که گره بلد است روشن/خاموش کند (services.json روی خودِ گره دستورِ اجرایشان را دارد)
SERVICE_KEYS = ("ollama", "comfyui", "voice", "photo", "video", "worker3d")


class NodeAuth(authentication.BaseAuthentication):
    """کلاسِ «احراز هویتِ گره» (زیرکلاسِ authentication.BaseAuthentication)؛ ویژگی‌ها: keyword؛
    متدهای عمومی: authenticate، authenticate_header.
    """
    keyword = "Node"

    def authenticate(self, request):
        """احرازِ هویتِ گره: سرآیندِ «Authorization: Node <token>» را با ComputeNode ِ فعال می‌سنجد؛
        نبودِ سرآیند ⇒ None، توکنِ غلط ⇒ ۴۰۱.
        ورودی: request؛ خروجی: None | tuple (2 مقدار).
        مدل‌ها: ComputeNode؛ فراخوانی‌ها: AuthenticationFailed، AnonymousUser، call_with_retry،
        logger.warning، is_lock_error.
        """
        header = request.META.get("HTTP_AUTHORIZATION", "")
        if not header.startswith("Node "):
            return None
        node = ComputeNode.objects.filter(token=header.split(" ", 1)[1].strip(), enabled=True).first()
        if not node:
            raise exceptions.AuthenticationFailed("توکنِ سرورِ پردازش نامعتبر است یا غیرفعال شده.")
        now = timezone.now()
        if not node.last_seen or (now - node.last_seen).total_seconds() >= LAST_SEEN_EVERY_S:
            node.last_seen = now
            try:
                call_with_retry(node.save, update_fields=["last_seen"], _what="last_seen")
            except Exception as exc:  # noqa: BLE001
                if not is_lock_error(exc):
                    raise
                logger.warning("compute: last_seen of %s not stored (database locked); the next call stores it", node.name)
        return (AnonymousUser(), node)

    def authenticate_header(self, request):
        """مقدارِ WWW-Authenticate را «Node» می‌دهد تا توکنِ غلط ۴۰۱ بگیرد نه ۴۰۳.
        ورودی: request؛ خروجی: str.
        برمی‌گرداند: 'Node'
        """
        return "Node"  # تا توکنِ غلط 401 بگیرد، نه 403


def _node(request) -> ComputeNode:
    """گرهٔ احرازشدهٔ درخواست (request.auth)؛ اگر گره نبود خطای دسترسی می‌دهد.
    ورودی: request؛ خروجی: ComputeNode.
    """
    if not isinstance(request.auth, ComputeNode):
        raise exceptions.NotAuthenticated("فقط سرورِ پردازش")
    return request.auth


def node_api(*methods):
    """دکوراتورِ نماهای پروتکلِ گره: متدهای مجاز + احرازِ NodeAuth + محافظِ «دیتابیس قفل است» را روی نما می‌گذارد.
    ورودی: *methods؛ خروجی: مقدارِ deco.
    فراخوانی‌ها: functools.wraps، api_view، fn، authentication_classes، logger.warning،
    Response.
    """
    def deco(fn):
        """پیچندهٔ node_api: نما را با api_view و NodeAuth و محافظِ قفلِ دیتابیس می‌سازد.
        ورودی: fn؛ خروجی: نتیجهٔ ?.
        فراخوانی‌ها: functools.wraps، api_view، fn، authentication_classes، logger.warning،
        Response.
        """
        @functools.wraps(fn)
        def guarded(request, *a, **kw):
            """اجرای نمای گره؛ اگر SQLite بعد از همهٔ تکرارها قفل بود به‌جای خطای ۵۰۰ پاسخِ ۵۰۳ +
            Retry-After می‌دهد تا عامل دوباره بفرستد.
            ورودی: request، *a، **kw؛ خروجی: نتیجهٔ fn | Response.
            فراخوانی‌ها: functools.wraps، fn، logger.warning، Response، is_lock_error.
            """
            try:
                return fn(request, *a, **kw)
            except Exception as exc:  # noqa: BLE001
                if not is_lock_error(exc):
                    raise
                # SQLite پس از همهٔ تکرارها هم قفل بود: خطای واقعی نیست. ۵۰۳ + Retry-After ⇒ عامل «تکرارپذیر» می‌شمارد و دوباره می‌فرستد
                logger.warning("compute: %s answered 503 (database locked)", getattr(fn, "__name__", "view"))
                return Response({"error": "پایگاه‌داده لحظه‌ای مشغول است؛ چند ثانیهٔ دیگر دوباره بفرستید.", "retry": True},
                                status=503, headers={"Retry-After": "5"})
        return api_view(list(methods))(authentication_classes([NodeAuth])(
            permission_classes([permissions.AllowAny])(throttle_classes([])(guarded))))
    return deco


def job_json(j: ComputeJob, with_payload=False) -> dict:
    """ComputeJob را برای پاسخِ API به dict تبدیل می‌کند؛ با with_payload=True ورودیِ کار هم می‌آید. (JSON)
    ورودی: j: ComputeJob، with_payload = False؛ خروجی: dict.
    فراخوانی‌ها: j.get_state_display، SV.output_url، j.outputs.
    """
    d = {"uid": str(j.uid), "kind": j.kind, "state": j.state, "state_label": j.get_state_display(),
         "progress": round(j.progress, 3), "message": j.message, "error": j.error[-600:] if j.error else "",
         "node": j.node.name if j.node else None, "origin": j.origin, "attempts": j.attempts,
         "created": j.created_at, "claimed": j.claimed_at, "finished": j.finished_at, "final": j.final,
         "dedupe": bool(j.dedupe_of_id), "timeout_s": j.timeout_s,
         "queued_at": j.queued_at, "waited_s": j.waited_s, "run_s": j.run_s, "lost_count": j.lost_count,
         "max_attempts": j.max_attempts, "scheduled_for": j.not_before, "window": j.window, "category": j.category,
         "outputs": [{**o, "url": SV.output_url(j, o["name"])} for o in j.outputs()],
         "meta": (j.result or {}).get("meta") or {},
         # پیشرفتِ زندهٔ کارهای طولانی (دانلودِ مدل: done/total بایت، سرعت، مرحله) که عامل با progress می‌فرستد
         "live": (j.result or {}).get("live") or {}}
    if with_payload:
        d["payload"] = j.payload
        d["inputs"] = list((j.inputs or {}).keys())
    return d


def error_fa(text) -> str:
    """توضیحِ فارسیِ یک خطای خامِ گره (report.explain: علت + راهنما)؛ خطای ناشناخته یا خالی ⇒ "" (پنل متنِ خام را نشان می‌دهد).
    ورودی: text؛ خروجی: str."""
    if not text:
        return ""
    try:
        e = report_stats.explain(text)
    except Exception:  # noqa: BLE001 — توضیح نباید فهرستِ گره‌ها را بخواباند
        return ""
    return ("%s %s" % (e.get("what") or "", e.get("advice") or "")).strip() if e.get("known") else ""


def node_json(n: ComputeNode, with_token=False) -> dict:
    """ComputeNode را برای API به dict تبدیل می‌کند (وضعِ آنلاین، توانمندی‌ها، وضعِ به‌روزرسانیِ
    عامل)؛ توکن فقط با with_token. (JSON)
    ورودی: n: ComputeNode، with_token = False؛ خروجی: dict.
    مدل‌ها: ComputeNodeLog؛ فراخوانی‌ها: update_state.
    """
    caps = n.capabilities or {}
    d = {"id": n.pk, "name": n.name, "enabled": n.enabled, "online": n.online, "last_seen": n.last_seen,
         "capabilities": caps, "stats": n.stats or {}, "jobs_done": n.jobs_done, "notes": n.notes,
         "agent": caps.get("agent"), "hostname": caps.get("hostname"), "gpu": caps.get("gpu"),
         "services": {k: bool(caps.get(k)) for k in ("comfyui", "comfy_bridge", "photo", "video", "voice", "ollama", "blender")},
         "last_error": (ComputeNodeLog.objects.filter(node=n, level__in=["ERROR", "CRITICAL"]).values_list("message", flat=True).first()
                        or ""),
         "desired": n.desired or {}, "auto_switch": n.auto_switch,
         "managed": caps.get("managed") or {},
         "resources": {k: caps.get(k) for k in ("ram_total_mb", "ram_free_mb", "vram_used_mb", "vram_total_mb") if caps.get(k) is not None},
         "gpu_info": caps.get("gpu_info") or {}, "bootstrap": (caps.get("bootstrap") or {}).get("summary") or {},
         "autostart": caps.get("autostart") or {}, "outbox": caps.get("outbox") or {}, "net": caps.get("net") or {},
         "lanes": caps.get("lanes") or {},
         # خطای ساختنِ پاسخِ heartbeat (به‌روزرسانی/دانلود/دستور) — بی‌صدا نمی‌ماند؛ روی کارتِ گره دیده می‌شود
         "site_errors": [str(e)[:300] for e in (caps.get("site_errors") or [])][:5]}
    d["last_error_fa"] = error_fa(d["last_error"])     # ۱۴۰۵/۰۹/۳۰: توضیحِ فارسیِ آخرین خطا برای ردیفِ گره
    try:                                  # ۱۴۰۵/۰۹/۲۹: دما/حافظه/مصرفِ کارتِ گرافیک، فضای دیسک‌ها و هشدارهای فارسیِ گره (node_health)
        from .node_health import health

        d["health"] = health(n)
    except Exception:  # noqa: BLE001 — فقط نمایش است
        logger.exception("compute: node health failed")
    from .updates import update_state
    d.update(update_state(caps))          # agent_latest / update_waiting / can_remote_update (بستهٔ کدِ روی سایت)
    if with_token:
        d["token"] = n.token
    return d


# ───────────────────────────── گره

_CTL_LOGGED: dict = {}
#: یک خطای تکراریِ ساختنِ پاسخ را حداکثر هر این‌قدر ثانیه در لاگ می‌نویسیم (گره هر چند ثانیه claim می‌زند)
CTL_LOG_EVERY_S = 600


def _ctl_error(errors: list, what: str, exc: Exception) -> None:
    """یک بخش از پاسخِ heartbeat/claim خطا داد: بی‌صدا نمی‌ماند. در لاگِ سایت (با traceback، کم‌تکرار) و در `errors` می‌آید که
    پاسخ آن را به گره می‌دهد و پنل روی کارتِ گره نشان می‌دهد. پاسخ به‌هرحال ۲۰۰ می‌ماند (خرابیِ یک بخش بقیه را نمی‌اندازد)."""
    import time as _time

    text = ("%s: %s" % (what, exc))[:300]
    errors.append(text)
    now = _time.monotonic()
    if now - _CTL_LOGGED.get(text, -1e9) >= CTL_LOG_EVERY_S:
        _CTL_LOGGED[text] = now
        logger.warning("compute: heartbeat answer - %s", text, exc_info=True)


def _control(node) -> dict:
    """خواستهٔ پنل برای سرویس‌های گره + «رندرِ سه‌بعدی» وقتی کارِ سه‌بعدی منتظرِ کارگر است و پنل برای این گره
    دربارهٔ worker3d چیزی نگفته (سوئیچِ خودکار روشن) — گره worker-3d.bat را بالا می‌آورد (Blender را یک بار دانلود می‌کند).

    هر بخش جدا try دارد تا خرابیِ یکی بقیه را نیندازد؛ ولی خطا بی‌صدا قورت داده نمی‌شود (`_ctl_error`): `control_error`/`control_errors`
    در پاسخ می‌آید (برای به‌روزرسانیِ خودکار و دانلودِ مدل‌ها که مالک به آن‌ها تکیه دارد) و `_errors` برای ذخیره روی کارتِ گره."""
    errors: list = []
    desired = dict(node.desired or {})
    if "worker3d" not in desired and node.auto_switch:
        try:
            from apps.up3d.services import wants_gpu_worker
            if wants_gpu_worker(node):
                desired["worker3d"] = True
        except Exception as exc:  # noqa: BLE001 — بخشِ سه‌بعدی نباید سرورهای پردازش را بخواباند
            _ctl_error(errors, "خطا در ساختنِ خواستهٔ رندرِ سه‌بعدی", exc)
    out = {"desired": desired, "auto_switch": node.auto_switch, "lanes": True}      # lanes: this site understands claim {lane: light}
    try:
        from . import commands as node_commands
        cmd = node_commands.pending_for(node)
        if cmd:
            out["command"] = cmd          # «دستورها» ِ پنل (عاملِ ۲٫۱۰ به بعد؛ عاملِ قدیمی کلیدِ ناشناخته را نادیده می‌گیرد)
    except Exception as exc:  # noqa: BLE001 — دستورها نباید heartbeat را بیندازند
        _ctl_error(errors, "خطا در ساختنِ دستورِ به‌روزرسانی/دستورهای پنل", exc)
    try:
        # اولویتِ لوکال/متیس (apps.ai.AiPriority): مدلِ لوکالِ هر نوعِ کار را به گره می‌گوییم تا «ویرایشِ هوشمندِ عکس» (کیتِ عکس)
        # همان مدلِ بینایی را اول امتحان کند. عاملِ قدیمی این کلید را نمی‌شناسد و نادیده می‌گیرد.
        from services.ai import priority
        cfg = priority.config()
        out["ai"] = {"priority": cfg.priority, "vision_model": priority.local_model(priority.VISION, cfg),
                     "text_model": priority.local_model(priority.TEXT, cfg), "code_model": priority.local_model(priority.CODE, cfg),
                     "research_model": priority.local_model(priority.RESEARCH, cfg)}
    except Exception as exc:  # noqa: BLE001 — این راهنما نباید heartbeat را بیندازد
        _ctl_error(errors, "خطا در ساختنِ راهنمای مدل‌های هوش مصنوعی", exc)
    try:
        # زمانِ دانلودها (تنظیمِ کلی) و نسخهٔ سایت برای عامل (۲٫۶ به بعد؛ عاملِ قدیمی کلیدهای ناشناخته را نادیده می‌گیرد)
        from django.conf import settings as dj_settings

        from . import schedule
        out["downloads"] = schedule.control_block()
        out["site_version"] = getattr(dj_settings, "NM_VERSION", "") or ""
    except Exception as exc:  # noqa: BLE001 — این هم نباید heartbeat را بیندازد
        _ctl_error(errors, "خطا در ساختنِ زمانِ دانلودها", exc)
    try:
        # «دانلودِ خودکارِ مدل‌ها»: بسته‌هایی که قابلیت‌های روشنِ پنل لازم دارند؛ عاملی که model_auto.py دارد خودش تصمیم می‌گیرد کِی و جا می‌شود یا نه
        from . import auto_models
        out["models_auto"] = auto_models.control_block()
        # «برنامهٔ زمانیِ پردازش»: وقتی دانلود «فقط دستی» است (یا منتظرِ امشب/فردا شب/تاریخ)، عامل — حتی نسخه‌های قدیمی — دانلودِ خودکار نمی‌کند
        from . import rules

        if rules.auto_models_paused():
            out["models_auto"] = {**out["models_auto"], "enabled": False, "paused_by_schedule": True}
    except Exception as exc:  # noqa: BLE001 — نبودنِ این بلوک هیچ‌چیز را نمی‌خواباند
        _ctl_error(errors, "خطا در ساختنِ دانلودِ خودکارِ مدل‌ها", exc)
    if errors:
        out["control_error"] = errors[0]
        out["control_errors"] = errors
    out["_errors"] = errors             # فقط برای خودِ سرور: view پیش از پاسخ آن را برمی‌دارد و روی کارتِ گره ذخیره می‌کند
    return out


def _store_caps(node, incoming: dict) -> None:
    """گزارشِ تازهٔ گره را ذخیره می‌کند. فهرستِ مدل‌های Ollama را وقتی Ollama خاموش است عاملِ قدیمی نمی‌فرستد (و ذخیره‌شدهٔ
    قبلی پاک می‌شد ⇒ پنل «نامعلوم» می‌گفت)؛ آخرین فهرست می‌ماند و `ollama_models_stale` می‌گوید قدیمی است."""
    caps = dict(incoming)
    old = node.capabilities or {}
    if "ollama_models" not in caps and old.get("ollama_models"):
        caps["ollama_models"] = old["ollama_models"]
        caps["ollama_models_stale"] = True
    if old.get("site_errors") and "site_errors" not in caps:
        caps["site_errors"] = old["site_errors"]          # خطای سایت را گره نمی‌فرستد؛ نگه‌اش می‌داریم تا هر heartbeat دوباره ننویسدش
    node.capabilities = caps
    call_with_retry(node.save, update_fields=["capabilities"], _what="capabilities")


@node_api("POST")
def heartbeat(request):
    """نمای گره: «ضربانِ زنده‌بودن» — نوبتِ اتصال و نمونهٔ منابع را ثبت می‌کند و وضعِ گره را برمی‌گرداند.
    ورودی: request؛ خروجی: Response.
    فراخوانی‌ها: node_api، _node، report_stats.record_heartbeat، _control،
    _remember_site_errors، Response.
    """
    node = _node(request)
    if isinstance(request.data, dict) and request.data:
        before = (node.capabilities or {}).get("started_at")
        _store_caps(node, request.data)
        _after_restart(node, before, request.data.get("started_at"))
    report_stats.record_heartbeat(node)       # نوبتِ اتصال + نمونهٔ منابع؛ هرگز خطا نمی‌دهد
    SV.keep_delivering(node)
    try:
        from . import autopilot

        autopilot.on_heartbeat(node, step=False)     # نسخهٔ تازهٔ عامل ⇒ آزمونِ خودکار (کارهایش را tick می‌سازد)؛ هرگز خطا نمی‌دهد
    except Exception:  # noqa: BLE001
        logger.exception("compute: autopilot.on_heartbeat failed")
    control = _control(node)
    _remember_site_errors(node, control.pop("_errors", []))
    return Response({"ok": True, "name": node.name, "server_time": timezone.now(), **control})


def _after_restart(node, before, started_at) -> None:
    """۱۴۰۵/۰۹/۲۹: heartbeat ِ کامل زمانِ شروعِ فرایندِ عامل را دارد. اگر با مقدارِ قبلی فرق کند یعنی عامل تازه راه افتاده (کشته شد،
    به‌روز شد، برق رفت و آمد) و همین اولین پیامِ فرایندِ تازه است (عامل پیش از گرفتنِ کار heartbeat ِ کامل می‌فرستد) ⇒ کارهای در حالِ
    اجرای همین گره مالِ فرایندِ قبلی‌اند و بی‌شمارشِ تلاش همان لحظه به صف برمی‌گردند (node_guard.requeue_restarted). مقایسه با ساعتِ
    خودِ سایت است، پس ساعتِ نادرستِ کامپیوترِ گره اثری ندارد. هرگز heartbeat را نمی‌اندازد.
    ورودی: node، before (started_at ِ ذخیره‌شدهٔ قبلی)، started_at (تازه)؛ خروجی: ندارد.
    """
    if not started_at or not before or str(before) == str(started_at):
        return
    try:
        from . import node_guard

        node_guard.requeue_restarted(node)
    except Exception:  # noqa: BLE001
        logger.exception("compute: requeue after agent restart failed")


def _remember_site_errors(node, errors: list) -> None:
    """خطای ساختنِ پاسخ روی کارتِ گره (`site_errors` در capabilities) تا مالک ببیند؛ فقط وقتی عوض شده بنویس (کم‌نوشتن روی SQLite)."""
    old = list((node.capabilities or {}).get("site_errors") or [])
    if old == errors:
        return
    caps = dict(node.capabilities or {})
    if errors:
        caps["site_errors"] = errors
    else:
        caps.pop("site_errors", None)
    node.capabilities = caps
    try:
        call_with_retry(node.save, update_fields=["capabilities"], _what="site errors")
    except Exception as exc:  # noqa: BLE001 — فقط نمایش است؛ heartbeatِ بعدی دوباره می‌نویسد
        if not is_lock_error(exc):
            raise
        logger.warning("compute: site_errors of %s not stored (database locked)", node.name)


@node_api("POST")
def claim(request):
    """نمای گره: «کارِ بعدی را بده» — یک ComputeJob ِ منتظر (مناسبِ توانمندی‌ها و lane ِ گره) را به
    همین گره می‌سپارد؛ کاری نبود ⇒ پاسخِ خالی.
    ورودی: request؛ خروجی: Response.
    فراخوانی‌ها: node_api، _node، report_stats.record_heartbeat، SV.claim، _control، Response.
    """
    node = _node(request)
    if isinstance(request.data, dict) and request.data.get("capabilities"):
        before = (node.capabilities or {}).get("started_at")
        _store_caps(node, request.data["capabilities"])
        if isinstance(request.data["capabilities"], dict):
            _after_restart(node, before, request.data["capabilities"].get("started_at"))
    report_stats.record_heartbeat(node)
    lane = str(request.data.get("lane") or "")[:12] if isinstance(request.data, dict) else ""
    SV.keep_delivering(node)
    job = SV.claim(node, lane=lane)
    control = _control(node)
    control.pop("_errors", None)
    if not job:
        return Response({"job": None, **control})
    return Response({"job": {"uid": str(job.uid), "kind": job.kind, "payload": job.payload,
                             "inputs": list((job.inputs or {}).keys()), "timeout_s": job.timeout_s,
                             "attempt": job.attempts}, **control})


def _job_of(request, uid, adopt=True) -> tuple[ComputeNode, ComputeJob]:
    """کارِ uid را برای گرهٔ فعلی برمی‌گرداند؛ کارِ نیمه‌رهاشده را (adopt=True) دوباره به همین گره
    می‌سپارد، کارِ گرهٔ دیگر ⇒ خطای دسترسی.
    ورودی: request، uid، adopt = True؛ خروجی: tuple[ComputeNode, ComputeJob].
    خطا: exceptions.PermissionDenied؛ فراخوانی‌ها: _node، get_object_or_404، SV.adopt_orphan،
    job.refresh_from_db، exceptions.PermissionDenied.
    """
    node = _node(request)
    job = get_object_or_404(ComputeJob, uid=uid)
    if job.node_id != node.pk:
        # کاری که همین گره وسطش قطع شد و هنوز کسی آن را نگرفته، دوباره به همین گره سپرده می‌شود (نتیجه‌اش گم نمی‌شود)
        if adopt and SV.adopt_orphan(job, node):
            job.refresh_from_db()
        else:
            raise exceptions.PermissionDenied("این کار مالِ سرورِ پردازشِ دیگری است.")
    return node, job


def _byte_range(header: str):
    """`Range: bytes=N-` (agent 2.11 resumes a package that broke on a bad line) -> N, or None if absent / not understood.
    Only an open-ended single range is served; anything else gets the whole file (a normal 200)."""
    import re

    m = re.fullmatch(r"\s*bytes=(\d+)-\s*", header or "")
    if not m:
        return None
    return int(m.group(1))


@node_api("GET")
def package(request, uid):
    """نمای گره: بستهٔ ورودیِ کار را (با پشتیبانی از سرآیندِ Range برای ادامهٔ دانلود) استریم می‌کند.
    ورودی: request، uid؛ خروجی: Response | مقدارِ resp.
    فراخوانی‌ها: node_api، _job_of، SV.package، _byte_range، StreamingHttpResponse، path.stat.
    """
    node, job = _job_of(request, uid, adopt=False)
    path = SV.package(job, {k for k in request.headers.get("X-NM-Known", "")[:4000].split(",") if len(k) >= 12})
    size = path.stat().st_size
    start = _byte_range(request.headers.get("Range", ""))
    if start is None or start == 0:
        return FileResponse(open(path, "rb"), as_attachment=True, filename="package.zip")
    if start >= size:
        resp = HttpResponse(status=416)
        resp["Content-Range"] = "bytes */%d" % size
        return resp

    def body():
        """مولدِ بایت‌های فایلِ بسته برای پاسخِ استریم.
        خروجی: generator.
        فراخوانی‌ها: fh.seek.
        """
        with open(path, "rb") as fh:
            fh.seek(start)
            while True:
                chunk = fh.read(1 << 20)
                if not chunk:
                    break
                yield chunk

    resp = StreamingHttpResponse(body(), status=206, content_type="application/zip")
    resp["Content-Length"] = str(size - start)
    resp["Content-Range"] = "bytes %d-%d/%d" % (start, size - 1, size)
    resp["Accept-Ranges"] = "bytes"
    resp["Content-Disposition"] = 'attachment; filename="package.zip"'
    return resp


@node_api("POST")
def progress(request, uid):
    """نمای گره: گزارشِ پیشرفتِ کار را می‌گیرد و به SV.progress می‌سپارد.
    ورودی: request، uid؛ خروجی: Response.
    """
    node, job = _job_of(request, uid)
    return Response(SV.progress(job, request.data if isinstance(request.data, dict) else {}))


@node_api("POST")
def upload(request, uid):
    """نمای گره: فایل‌های خروجیِ کار را ذخیره می‌کند و ضربانِ کار را به‌روز می‌کند.
    ورودی: request، uid؛ خروجی: Response.
    فراخوانی‌ها: node_api، _job_of، call_with_retry، Response، SV.save_output.
    """
    node, job = _job_of(request, uid)
    saved = [SV.save_output(job, f.name, f) for f in request.FILES.values()]
    job.heartbeat_at = timezone.now()
    call_with_retry(job.save, update_fields=["heartbeat_at"], _what="upload heartbeat")
    return Response({"ok": True, "saved": saved})


@node_api("POST")
def finish(request, uid):
    """نمای گره: پایانِ کار — نتیجهٔ موفق/ناموفق (ok، error) را ثبت می‌کند و ComputeJob را می‌بندد.
    ورودی: request، uid؛ خروجی: Response.
    فراخوانی‌ها: node_api، _job_of، SV.finish، Response، model_pull.pull_completed،
    ig_dispatch.on_job_finished.
    """
    node, job = _job_of(request, uid)
    data = request.data if isinstance(request.data, dict) else {}
    job = SV.finish(job, node, bool(data.get("ok")), str(data.get("error") or ""), data.get("meta") or {},
                    data.get("outputs") or [])
    if job.kind == "ollama.pull" and job.state == ComputeJob.State.COMPLETED:
        try:        # مدلِ تازه نصب شد: «نصب نیست»ِ احتمالیِ ثبت‌شده در مسیریابِ هوش مصنوعی پاک شود
            from services.ai import model_pull
            model_pull.pull_completed(job)
        except Exception:  # noqa: BLE001 — پاکسازیِ حافظهٔ شکست نباید پایانِ کار را بیندازد؛ ولی بی‌صدا هم نیست
            logger.warning("compute: model_pull.pull_completed failed for %s", job.uid, exc_info=True)
    if job.kind == "ig.scrape":
        try:        # خواندنِ اینستاگرام تمام شد: نتیجه همین حالا وارد ترندها شود (apps.igtrends)
            from apps.igtrends import dispatch as ig_dispatch
            ig_dispatch.on_job_finished(job)
        except Exception:  # noqa: BLE001 — ذخیرهٔ ترندها نباید پایانِ کار را بیندازد؛ sync دورهٔ بعد دوباره می‌گیرد
            logger.exception("igtrends: could not take in the result of %s", job.uid)
    return Response({"ok": True, "state": job.state})


# ───────────────────────────── کارکنان (پنل)

@api_view(["GET", "POST"])
@permission_classes([permissions.IsAdminUser])
def nodes(request):
    """نمای API (تابعی) — متدها: GET,POST: گره‌ها. مسیر: /api/v1/compute/nodes/.
    ورودی: request؛ خروجی: Response.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: ComputeNode؛ خطا: exceptions.ValidationError؛ فراخوانی‌ها:
    api_view، permission_classes، Response، get_or_create، exceptions.ValidationError،
    node_json.
    """
    if request.method == "POST":
        name = (request.data.get("name") or "").strip()[:60]
        if not name:
            raise exceptions.ValidationError("نام لازم است")
        node, created = ComputeNode.objects.get_or_create(name=name)
        return Response(node_json(node, with_token=True), status=201 if created else 200)
    return Response([node_json(n, with_token=True) for n in ComputeNode.objects.all()])


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def node_action(request, pk):
    """نمای API (تابعی) — متدها: POST: کنشِ گره. مسیر: /api/v1/compute/nodes/<int:pk>/.
    ورودی: request، pk؛ خروجی: Response.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: api_view، permission_classes، get_object_or_404،
    node.save، Response، node_json.
    """
    node = get_object_or_404(ComputeNode, pk=pk)
    action = request.data.get("action")
    if action == "toggle":
        node.enabled = not node.enabled
    elif action == "rotate":
        node.token = new_token()
    elif action == "delete":
        node.delete()
        return Response({"ok": True})
    node.save()
    return Response(node_json(node, with_token=True))


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def jobs(request):
    """نمای API (تابعی) — متدها: GET: کار‌ها. مسیر: /api/v1/compute/jobs/.
    ورودی: request؛ خروجی: Response.
    مدل‌ها: ComputeJob؛ فراخوانی‌ها: api_view، permission_classes، Response، SV.summary،
    job_json.
    """
    qs = ComputeJob.objects.select_related("node")
    if request.query_params.get("active"):
        qs = qs.exclude(state__in=ComputeJob.FINAL)
    try:
        limit = max(1, min(200, int(request.query_params.get("limit") or 60)))
    except (TypeError, ValueError):
        limit = 60
    return Response({"summary": SV.summary(), "jobs": [job_json(j) for j in qs[:limit]]})


@api_view(["GET", "DELETE"])
@permission_classes([permissions.IsAdminUser])
def job_detail(request, uid):
    """نمای API (تابعی) — متدها: GET,DELETE: جزئیاتِ کار. مسیر: /api/v1/compute/jobs/<uuid:uid>/.
    ورودی: request، uid؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، get_object_or_404، Response، SV.cancel، job_json.
    """
    job = get_object_or_404(ComputeJob, uid=uid)
    if request.method == "DELETE":
        SV.cancel(job, "کاربر از پنل لغو کرد (%s)." % (getattr(request.user, "username", "") or "?"))
    return Response(job_json(job, with_payload=True))


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def submit(request):
    """ثبتِ کارِ آزمایشی از پنل: kind + payload (JSON) + فایل‌های اختیاری."""
    import json as _json
    import shutil
    import tempfile

    kind = (request.data.get("kind") or "echo").strip()
    if kind == "ollama.pull":
        # دانلودِ مدل فقط از کارتِ «اولویتِ هوش مصنوعی» و فقط برچسب‌های فهرستِ مجازِ سایت (services.ai.model_pull)
        return Response({"error": "دانلودِ مدل را از کارتِ «اولویتِ هوش مصنوعی» (ادمین ⇐ موتورهای AI) بزنید؛ فقط مدل‌های فهرستِ مجاز."},
                        status=400)
    raw = request.data.get("payload") or "{}"
    try:
        payload = _json.loads(raw) if isinstance(raw, str) else dict(raw)
    except (TypeError, ValueError):
        raise exceptions.ValidationError("payload باید JSON باشد")
    if not isinstance(payload, dict):
        raise exceptions.ValidationError("payload باید یک شیءِ JSON ({...}) باشد")
    try:
        timeout_s = int(request.data.get("timeout") or 1800)
    except (TypeError, ValueError):
        raise exceptions.ValidationError("timeout باید عدد (ثانیه) باشد")
    files = {}
    tmp = tempfile.mkdtemp(prefix="nm-submit-")
    try:
        for key, f in request.FILES.items():
            dest = os.path.join(tmp, os.path.basename(f.name))
            with open(dest, "wb") as fh:
                for chunk in f.chunks():
                    fh.write(chunk)
            files[os.path.basename(f.name)] = dest
            payload.setdefault("files", {})[key] = os.path.basename(f.name)
        try:
            job = SV.enqueue_durable(kind, payload, files, origin="panel", dedupe=bool(request.data.get("dedupe", "1") == "1"),
                                     node=(request.data.get("node") or "").strip(), timeout_s=timeout_s)
        except SV.ComputeUnavailable as exc:
            return Response({"error": str(exc)}, status=503)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # enqueue نسخهٔ خودش را در پوشهٔ کار کپی کرده؛ موقتی نماند
    return Response(job_json(job, with_payload=True), status=201)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def output_file(request, uid, name):
    """خروجیِ یک کار — فقط از همین نما (با JWT/سشن)؛ nginx پوشهٔ data/compute را سرو نمی‌کند."""
    job = get_object_or_404(ComputeJob, uid=uid)
    if not (request.user.is_authenticated or isinstance(request.auth, ComputeNode)):
        raise exceptions.NotAuthenticated()
    path = SV.output_path(job, name)
    if not path.is_file():
        raise Http404
    return FileResponse(open(path, "rb"))


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def node_bat(request, pk):
    """START-<name>.bat آمادهٔ همین گره: نشانیِ سایت و توکن داخلش نوشته شده (پنل با blob دانلود می‌کند)."""
    node = get_object_or_404(ComputeNode, pk=pk)
    server = request.build_absolute_uri("/").rstrip("/")
    lines = [
        "@echo off",
        "chcp 65001 >nul",
        "rem ===== UpMarket processing node: %s =====" % node.name,
        "rem این فایل را داخلِ پوشهٔ UpMarket-Processing (کنارِ START.bat) بگذارید و اجرا کنید.",
        'set "NM_SITE=%s"' % server,
        'set "NM_TOKEN=%s"' % node.token,
        'set "NM_NODE=%s"' % node.name,
        'call "%~dp0START.bat"',
        "",
    ]
    body = "\r\n".join(lines)
    resp = HttpResponse(body.encode("utf-8"), content_type="application/octet-stream")
    resp["Content-Disposition"] = 'attachment; filename="START-%s.bat"' % node.name
    return resp


# ───────────────────────────── لاگ و تنظیماتِ مسیر

@node_api("POST")
def node_log(request):
    """سرورِ پردازش خطاها/هشدارهایش را می‌فرستد: {"lines": [{"level","message","ts"}]}؛ فقط ۵۰۰ خطِ آخرِ هر گره می‌ماند."""
    from django.utils.dateparse import parse_datetime

    node = _node(request)
    lines = request.data.get("lines") if isinstance(request.data, dict) else None
    if not isinstance(lines, list):
        raise exceptions.ValidationError("lines لازم است")
    rows = []
    for line in lines[:200]:
        if not isinstance(line, dict) or not str(line.get("message", "")).strip():
            continue
        ts = parse_datetime(str(line.get("ts") or "")) if line.get("ts") else None
        rows.append(ComputeNodeLog(node=node, level=str(line.get("level") or "INFO")[:10].upper(),
                                   message=str(line["message"])[:4000], logged_at=ts))
    if rows:
        call_with_retry(ComputeNodeLog.objects.bulk_create, rows, _what="node logs")
        keep = list(ComputeNodeLog.objects.filter(node=node).order_by("-created_at").values_list("pk", flat=True)[:500])
        ComputeNodeLog.objects.filter(node=node).exclude(pk__in=keep).delete()
    return Response({"ok": True, "saved": len(rows)})


@api_view(["GET", "DELETE"])
@permission_classes([permissions.IsAdminUser])
def node_logs(request, pk):
    """نمای API (تابعی) — متدها: GET,DELETE: لاگ‌های گره. مسیر:
    /api/v1/compute/nodes/<int:pk>/logs/.
    ورودی: request، pk؛ خروجی: Response.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: ComputeNodeLog؛ فراخوانی‌ها: api_view، permission_classes،
    get_object_or_404، Response، delete.
    """
    node = get_object_or_404(ComputeNode, pk=pk)
    if request.method == "DELETE":
        ComputeNodeLog.objects.filter(node=node).delete()
        return Response({"ok": True})
    try:
        limit = max(1, min(500, int(request.query_params.get("limit", 100))))
    except ValueError:
        limit = 100
    rows = ComputeNodeLog.objects.filter(node=node).order_by("-created_at")[:limit]
    return Response({"node": node.name, "lines": [
        {"level": r.level, "message": r.message, "ts": r.logged_at or r.created_at} for r in rows]})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([permissions.AllowAny])
def enroll(request):
    """ثبتِ خودکارِ سرورِ پردازش: {key, name} ⇐ {name, token}. کلید همان «کلیدِ ثبت» ِ پنل است؛ نام پیش‌فرض نامِ کامپیوتر.
    سرورِ هم‌نامِ موجود همان توکنِ قبلی‌اش را می‌گیرد (اجرای دوباره روی همان کامپیوتر = همان گره)."""
    data = request.data if isinstance(request.data, dict) else {}
    key = str(data.get("key") or "").strip()
    cfg = ComputeSettings.get()
    if not key or key != cfg.enroll_key:
        raise exceptions.PermissionDenied("enrollment key is wrong — copy it from the panel (Processing servers > Register a new server)")
    name = str(data.get("name") or data.get("hostname") or "").strip()[:60]
    name = "".join(ch for ch in name if ch.isalnum() or ch in "-_.") or "node"
    node, created = ComputeNode.objects.get_or_create(name=name)
    if not node.enabled:
        raise exceptions.PermissionDenied("this node is disabled in the panel")
    node.last_seen = timezone.now()
    node.save(update_fields=["last_seen"])
    return Response({"name": node.name, "token": node.token, "created": created}, status=201 if created else 200)


def _queue_settings_json(cfg) -> dict:
    """تنظیماتِ صفِ پردازش (بیشینهٔ انتظار، حالتِ دانلود، ...) را برای API به dict تبدیل می‌کند.
    ورودی: cfg؛ خروجی: dict.
    """
    from . import rules

    rv = rules.effective(None, "download")
    dec = rules.evaluate(rv)
    # download_mode/download_window = همان تنظیمِ قدیمی (برای صفحه‌ها و ابزارهای قدیمی)؛ download_rule = قاعدهٔ واقعیِ «برنامهٔ زمانیِ پردازش»
    legacy_mode = {"now": "now", "manual": "manual"}.get(rv.mode, "window")
    return {"max_wait_hours": cfg.max_wait_hours, "download_mode": legacy_mode,
            "download_window": rv.window or cfg.download_window, "retention_days": cfg.retention_days,
            "download_rule": {"mode": rv.mode, "label": rules.MODE_LABELS.get(rv.mode, rv.mode), "text": dec.text, "open": dec.open,
                              "state": dec.state, "window": rv.window},
            "auto_update": cfg.auto_update, "auto_selftest": cfg.auto_selftest, "nightly_selftest": cfg.nightly_selftest,
            "nightly_time": cfg.nightly_time, "requeue_after_pass": cfg.requeue_after_pass, "short_burst": cfg.short_burst}


def _apply_queue_settings(cfg, data) -> None:
    """سقفِ انتظارِ کارها، زمانِ دانلودها و نگه‌داریِ آمار (همه اختیاری)."""
    if "max_wait_hours" in data:
        try:
            hours = int(data.get("max_wait_hours") or 0)
        except (TypeError, ValueError):
            raise exceptions.ValidationError({"max_wait_hours": "عدد (ساعت) بنویسید؛ ۰ یعنی بی‌پایان"})
        if not 0 <= hours <= 24 * 365:
            raise exceptions.ValidationError({"max_wait_hours": "بین ۰ تا ۸۷۶۰ ساعت"})
        cfg.max_wait_hours = hours
    if "download_mode" in data:
        mode = str(data.get("download_mode") or "now")
        if mode not in ("now", "window", "manual"):
            raise exceptions.ValidationError({"download_mode": "«فقط دستی»، «الان» یا «در بازهٔ شبانه»"})
        cfg.download_mode = mode
    if "download_window" in data:
        window = str(data.get("download_window") or "").strip()
        if not SV.parse_window(window):
            raise exceptions.ValidationError({"download_window": "بازه را مثل ۰۲:۰۰-۰۷:۰۰ بنویسید (ساعتِ شروع و پایان فرق داشته باشد)"})
        cfg.download_window = window
    for flag in ("auto_update", "auto_selftest", "nightly_selftest", "requeue_after_pass"):
        if flag in data:
            setattr(cfg, flag, bool(data.get(flag)) and str(data.get(flag)).lower() not in ("0", "false", "no", "off"))
    if "nightly_time" in data:
        hhmm = str(data.get("nightly_time") or "").strip()
        if not SV.next_clock_time(hhmm):
            raise exceptions.ValidationError({"nightly_time": "ساعت را مثل ۰۳:۳۰ بنویسید"})
        cfg.nightly_time = hhmm[:5]
    if "short_burst" in data:
        try:
            burst = int(data.get("short_burst") or 0)
        except (TypeError, ValueError):
            raise exceptions.ValidationError({"short_burst": "عدد بنویسید"})
        if not 1 <= burst <= 100:
            raise exceptions.ValidationError({"short_burst": "بین ۱ تا ۱۰۰"})
        cfg.short_burst = burst
    if "retention_days" in data:
        try:
            days = int(data.get("retention_days") or 0)
        except (TypeError, ValueError):
            raise exceptions.ValidationError({"retention_days": "عدد (روز) بنویسید"})
        if not 1 <= days <= 365:
            raise exceptions.ValidationError({"retention_days": "بین ۱ تا ۳۶۵ روز"})
        cfg.retention_days = days


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAdminUser])
def compute_settings(request):
    """مسیرِ تصویر/ویدیو: خالی = هر سرورِ ComfyUI‌دار، یا نامِ یک سرور. متن/بینایی از /ai/status/ خوانده می‌شود."""
    cfg = ComputeSettings.get()
    if request.method == "POST":
        if request.data.get("rotate_enroll_key"):
            cfg.enroll_key = SV.ComputeNode._meta.get_field("token").default()
        if "image_video_node" in request.data:
            name = str(request.data.get("image_video_node") or "").strip()
            if name and not ComputeNode.objects.filter(name=name).exists():
                raise exceptions.ValidationError({"image_video_node": "سروری با این نام نیست"})
            cfg.image_video_node = name
        _apply_queue_settings(cfg, request.data)
        cfg.save()
        if "download_mode" in request.data or "download_window" in request.data:
            from . import rules

            rules.apply_legacy_download(cfg)           # اگر «برنامهٔ زمانیِ پردازش» ردیفِ دانلود دارد، همان هم هم‌گام شود
    from .updates import latest
    return Response({"image_video_node": cfg.image_video_node, "updated_at": cfg.updated_at, **_queue_settings_json(cfg),
                     "enroll_key": cfg.enroll_key, "site": request.build_absolute_uri("/").rstrip("/"),
                     "nodes": list(ComputeNode.objects.filter(enabled=True).values_list("name", flat=True)),
                     "package": latest()})


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def node_desired(request, pk):
    """پنل می‌گوید روی این گره چه سرویس‌هایی روشن باشد و سوئیچِ خودکار روشن است یا نه.
    بدنه: {"services": {"ollama": true, "comfyui": false, ...}, "auto_switch": true} — هر دو اختیاری."""
    node = get_object_or_404(ComputeNode, pk=pk)
    data = request.data if isinstance(request.data, dict) else {}
    if "services" in data:
        services = data.get("services") or {}
        if not isinstance(services, dict):
            raise exceptions.ValidationError({"services": "باید شیء باشد"})
        bad = [k for k in services if k not in SERVICE_KEYS]
        if bad:
            raise exceptions.ValidationError({"services": "سرویسِ ناشناخته: " + ", ".join(bad)})
        desired = dict(node.desired or {})
        for k, v in services.items():
            if v is None:
                desired.pop(k, None)   # None = دست نزن (پیش‌فرضِ گره)
            else:
                desired[k] = bool(v)
        node.desired = desired
    if "auto_switch" in data:
        node.auto_switch = bool(data.get("auto_switch"))
    node.save(update_fields=["desired", "auto_switch"])
    return Response(node_json(node))


# ───────────────────────────── صفِ پردازش (پنل، فقط کارکنان)

def _int(value, default, lo, hi):
    """مقدار را عددِ صحیح می‌کند و در بازهٔ [lo, hi] نگه می‌دارد؛ ناخوانا ⇒ default.
    ورودی: value، default، lo، hi؛ خروجی: نتیجهٔ max | مقدارِ default.
    """
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


def _parse_dt(value, field: str = "date"):
    """«۲۰۲۶-۱۱-۱۴» یا «۲۰۲۶-۱۱-۱۴T۱۰:۳۰»؛ متنِ بی‌ریخت نادیده گرفته می‌شود (None)، اما تاریخِ خوش‌ساختِ نامعتبر («۲۰۲۶-۱۳-۴۵»،
    «…T99:00») ۴۰۰ با پیامِ فارسی است — نه ۵۰۰ (ValueError ِ Django بی‌دست‌خورده بالا می‌رفت)."""
    from django.utils.dateparse import parse_date, parse_datetime
    if not value:
        return None
    try:
        dt = parse_datetime(str(value))
        if dt is None:
            d = parse_date(str(value))
            if d is not None:
                from datetime import datetime, time as _t
                dt = datetime.combine(d, _t.min)
    except ValueError:
        raise exceptions.ValidationError({field: "تاریخ نامعتبر است؛ مثل ۲۰۲۶-۱۱-۱۴ (یا ۲۰۲۶-۱۱-۱۴T۱۰:۳۰) بنویسید."})
    if dt is not None and timezone.is_naive(dt):
        dt = timezone.make_aware(dt)
    return dt


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def queue_list(request):
    """نمای API (تابعی) — متدها: GET: صف (فهرست). مسیر: /api/v1/compute/queue/.
    ورودی: request؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، Response، QV.listing، _int، _parse_dt.
    """
    qp = request.query_params
    state = qp.get("state") or "all"
    return Response(QV.listing(
        state=state, kind=(qp.get("kind") or "").strip(), q=(qp.get("q") or "").strip()[:80],
        limit=_int(qp.get("limit"), 100, 1, 500), offset=_int(qp.get("offset"), 0, 0, 100000),
        category=(qp.get("category") or "").strip(), since=_parse_dt(qp.get("since"), "since"),
        until=_parse_dt(qp.get("until"), "until")))


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def queue_summary(request):
    """نمای API (تابعی) — متدها: GET: خلاصهٔ صف. مسیر: /api/v1/compute/queue/summary/.
    ورودی: request؛ خروجی: Response.
    برمی‌گرداند: Response (QV.summary ())
    """
    return Response(QV.summary())


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def queue_cancel(request, uid):
    """نمای API (تابعی) — متدها: POST: لغوی صف. مسیر: /api/v1/compute/queue/<uuid:uid>/cancel/.
    ورودی: request، uid؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، get_object_or_404، SV.cancel،
    job.refresh_from_db، Response.
    """
    job = get_object_or_404(ComputeJob, uid=uid)
    SV.cancel(job, "کاربر از «صفِ پردازش» لغو کرد (%s)." % (getattr(request.user, "username", "") or "?"))
    job.refresh_from_db()
    return Response(QV.one(job))


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def queue_retry(request, uid):
    """نمای API (تابعی) — متدها: POST: تلاشِ دوبارهٔ صف. مسیر:
    /api/v1/compute/queue/<uuid:uid>/retry/.
    ورودی: request، uid؛ خروجی: Response.
    فراخوانی‌ها: api_view، permission_classes، get_object_or_404، Response، QV.retry_ex، QV.one.
    """
    job = get_object_or_404(ComputeJob, uid=uid)
    try:
        job, notice = QV.retry_ex(job)
    except ValueError as exc:
        return Response({"error": str(exc)}, status=400)
    return Response({**QV.one(job), "notice": notice})


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def queue_cancel_waiting(request):
    """همهٔ کارهای «در صف» (اختیاری: فقط یک نوع) را لغو می‌کند."""
    kind = str((request.data or {}).get("kind") or "").strip() if isinstance(request.data, dict) else ""
    qs = ComputeJob.objects.filter(state=ComputeJob.State.QUEUED)
    if kind:
        qs = qs.filter(kind__startswith=kind)
    n = 0
    for job in qs:
        SV.cancel(job, "کاربر همهٔ کارهای منتظر را لغو کرد (%s)." % (getattr(request.user, "username", "") or "?"))
        n += 1
    return Response({"cancelled": n})
