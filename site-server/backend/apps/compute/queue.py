"""نمای «صفِ پردازش»: فهرستِ کارها با وضعیتِ فارسی، جایگاه در صف، چرایِ انتظار، لغو و تلاشِ دوباره.

سمتِ پنل (فقط کارکنان): `GET /api/v1/compute/queue/`، `.../queue/summary/`، `POST .../queue/<uid>/cancel|retry/`.
منطقِ صف خودش در services.py است؛ این‌جا فقط خواندن و ترجمه به زبانِ آدم است.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: kind_label، fa، human_duration، capability_of، node_takes، status_text، title_of، can_cancel و 19 مورد
# دیگر
# وابسته به: ai.models، compute.matting، compute.models، compute.park، compute.services، jobs، jobs.models و 5 مورد دیگر
# توسط: compute.api، compute.sched، compute.tonight، compute.views_matting، compute.views_report، compute.views_retry،
# multiangle.services و 2 مورد دیگر
# آزمون‌ها: compute.selftests.requeue، compute.selftests.runner، compute.selftests.scope، compute.tests_audit_queue و 11
# مورد دیگر
from __future__ import annotations

import re
from datetime import timedelta
from urllib.parse import quote

from django.db.models import Count, Q
from django.utils import timezone

from . import services as SV
from . import install_wait as IW
from .models import ComputeJob, ComputeNode, capability_for
from .park import PARK_KIND

S = ComputeJob.State

#: گروه‌های نمایشی ⇐ وضعیت‌های ComputeJob
GROUPS = {
    "waiting": [S.QUEUED],
    "running": [S.CLAIMED, S.RUNNING],
    "done": [S.COMPLETED],
    "failed": [S.FAILED],
    "cancelled": [S.CANCELLED],
}
GROUP_OF = {s: g for g, states in GROUPS.items() for s in states}

KIND_LABELS = {
    "motion.render": "رندرِ ویدیوی موشن",
    "photo.edit": "ویرایشِ عکس", "photo.analyze": "تحلیلِ عکس", "video.edit": "تدوینِ ویدیو",
    "edit.render": "رندرِ نهاییِ ویدیو", "edit.track": "ردیابی در ویدیو", "edit.matte": "حذفِ پس‌زمینهٔ ویدیو",
    "voice.tts": "ساختِ گفتار", "voice.asr": "تبدیلِ گفتار به متن (زیرنویس)", "voice.clone": "ساختِ صدای کلون‌شده",
    "voice.sfx": "صدای محیط و افکت", "voice.music": "موسیقیِ زمینه", "voice.http": "فرمانِ سرویسِ صدا",
    "comfy.graph": "تولیدِ تصویر یا ویدیو (ComfyUI)", "comfy.profile": "تولیدِ تصویر یا ویدیو (پروفایل)",
    "ollama.chat": "گفتگوی هوشمند", "ollama.generate": "نوشتنِ متنِ هوشمند", "ollama.vision": "تحلیلِ تصویرِ هوشمند",
    "photo.matting": "جداسازیِ پس‌زمینهٔ عکس", "ollama.pull": "دانلودِ مدلِ هوش مصنوعی", "node.models": "دانلودِ مدل‌ها (تصویر، ویدیو، صدا و …)",
    "product3d.build": "مدل سه‌بعدی از عکس", "product3d.fetch": "دریافتِ فایلِ مدلِ سه‌بعدی", "product3d.drop": "پاک‌سازیِ مدلِ سه‌بعدی روی سرورِ پردازش",
    "product3d.selftest": "مدل سه‌بعدی: آزمونِ خودکار", "multiangle.virtual": "چندزاویه: زاویه‌های مجازی", "multiangle.move": "چندزاویه: حرکتِ دوربینِ ۲٫۵بعدی", "multiangle.selftest": "چندزاویه: آزمونِ خودکار",
    "node.update": "به‌روزرسانیِ نرم‌افزارِ سرورِ پردازش", "node.bench": "آزمونِ مدلِ صدا", "echo": "آزمونِ اتصال",
    "ig.scrape": "خواندنِ اینستاگرام (ترندها)", "ig.health": "بررسیِ آباگرام روی سرور",
    "crawl21.run": "خزشِ 21st.dev با مرورگرِ بی‌سر (سایت‌ساز)",
    "crawl.run": "مشتری‌یاب: خواندنِ سایت‌ها", "crawl.render": "مشتری‌یاب: رندرِ سایتِ جاوااسکریپتی", "crawl.selftest": "مشتری‌یاب: آزمونِ خودکار",
    "lipsync.video": "هماهنگ کردنِ لب با صدا",
    "vguard.scan": "بررسیِ فریم‌به‌فریمِ ویدیو", "vguard.selftest": "نگهبانِ ویدیو: آزمونِ خودکار",
    "brandchar.render": "تصویرِ شخصیتِ برند", "edit.slides_mp4": "ویدیو از ارائه", "up3d.render": "ویدیوی سه‌بعدی",
    "selftest.ffmpeg": "آزمونِ خودکار: تدوینِ ویدیو", "selftest.gpu": "آزمونِ خودکار: کارتِ گرافیک",
    "voice.pron_asr": "تلفظ: شنیدنِ نمونه", "voice.pron_eval": "تلفظ: سنجشِ نمونه", "asr.transcribe": "تبدیلِ گفتار به متن",
    "music.wav": "موسیقیِ زمینه", "sfx.wav": "صدای محیط و افکت",
    PARK_KIND: "کارِ منتظرِ سرورِ پردازش",
}
KIND_LABEL_PREFIX = {
    "comfy": "تولیدِ تصویر یا ویدیو", "photo": "ویرایشِ عکس", "video": "تدوینِ ویدیو", "voice": "کارِ صدا",
    "ollama": "هوشِ مصنوعی (متن)", "edit": "ویرایشگرِ ویدیو", "node": "کارِ سرورِ پردازش", "up3d": "ویدیوی سه‌بعدی",
    "ig": "اینستاگرام", "crawl": "مشتری‌یاب", "brandchar": "تصویرِ شخصیتِ برند", "motion": "ویدیوی موشن", "multiangle": "چندزاویه", "product3d": "مدل سه‌بعدی از عکس",
    "selftest": "آزمونِ خودکار", "vguard": "بررسیِ ویدیو", "lipsync": "لب‌خوانی", "asr": "تبدیلِ گفتار به متن", "music": "موسیقیِ زمینه", "sfx": "صدای محیط و افکت", "wait": "کارِ منتظرِ سرورِ پردازش",
}
#: برچسبِ آخرینِ راه: نوعِ ناشناخته هم هرگز به‌صورتِ انگلیسیِ خام در رابطِ فارسی نمی‌آید
KIND_LABEL_DEFAULT = "کارِ سرورِ پردازش"

#: کارهایی که تلاشِ دوبارهٔ آن‌ها از پنل بی‌خطر است (خروجی‌شان را فقط همین صف می‌بیند)
RETRYABLE_PREFIXES = ("node.", "ollama.pull", "echo")
RETRYABLE_ORIGINS = ("panel", "ai_models", "voice_models", "downloads")
#: نتیجهٔ کارِ این مبداها را صفحهٔ خودشان با شناسهٔ کار دنبال می‌کنند (نه یک تسکِ منتظر)؛ پس همین کار دوباره در صف می‌رود
#: و ردیفِ همان صفحه (صدا، نسخهٔ عکس، تکهٔ ویدیو) از «ناموفق» به «منتظرِ سرورِ پردازش» برمی‌گردد.
CONSUMER_ORIGINS = ("audio_studio", "photoedit", "regen")


def kind_label(kind: str) -> str:
    """برچسبِ فارسیِ نوعِ کار (از KIND_LABELS یا بر پایهٔ پیشوندِ نوع).
    ورودی: kind: str؛ خروجی: str.
    """
    if kind in KIND_LABELS:
        return KIND_LABELS[kind]
    return KIND_LABEL_PREFIX.get((kind or "").split(".", 1)[0], KIND_LABEL_DEFAULT)


_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(n) -> str:
    """عدد را با رقم‌های فارسی می‌نویسد.
    ورودی: n؛ خروجی: str.
    برمی‌گرداند: str (n).translate (_FA)
    """
    return str(n).translate(_FA)


def _clock(dt) -> str:
    """«امروز ۰۲:۰۰» / «فردا ۰۲:۰۰» به وقتِ تهران."""
    t = SV.tehran_now(dt)
    today = SV.tehran_now(timezone.now()).date()
    day = (t.date() - today).days
    hhmm = fa(f"{t.hour:02d}:{t.minute:02d}")
    if day <= 0:
        return f"امروز {hhmm}"
    if day == 1:
        return f"فردا {hhmm}"
    return f"{fa(day)} روزِ دیگر، {hhmm}"


def human_duration(seconds) -> str:
    """ثانیه را به متنِ فارسیِ خوانا (ثانیه، دقیقه، ساعت، روز) تبدیل می‌کند.
    ورودی: seconds؛ خروجی: str.
    فراخوانی‌ها: fa.
    """
    if seconds is None:
        return ""
    s = int(max(0, seconds))
    if s < 60:
        return f"{fa(s)} ثانیه"
    m = s // 60
    if m < 60:
        return f"{fa(m)} دقیقه"
    h, m = divmod(m, 60)
    if h < 48:
        return f"{fa(h)} ساعت" + (f" و {fa(m)} دقیقه" if m else "")
    return f"{fa(h // 24)} روز"


def capability_of(job: ComputeJob) -> str:
    """قابلیتی که گره باید داشته باشد تا این کار را بگیرد (برای کارِ «جایگزین» همان نوعِ اصلی).
    ورودی: job: ComputeJob؛ خروجی: str.
    """
    if job.kind == PARK_KIND:
        return (job.payload or {}).get("capability") or "any"
    return capability_for(job.kind)


def node_takes(node: ComputeNode, kind: str) -> bool:
    """همان قاعدهٔ `_kinds_q` برای یک نوع کار (بدون پرس‌وجو)."""
    if kind.startswith("echo") or kind.startswith("node."):
        return True
    if kind == "ollama.pull" and (node.capabilities or {}).get("ollama_pull"):
        return True
    if kind == "photo.matting":
        return node.has("photo_matting")
    if kind.startswith("up3d."):          # only agents that advertise the kind (and, until Blender is installed, bootstrap keeps it waiting)
        return kind in ((node.capabilities or {}).get("kinds") or [])
    for prefix, capability in SV.CAPABILITY_PREFIXES.items():
        if kind.startswith(prefix):
            return node.has(capability)
    return False


def _positions(queued) -> dict:
    """جایگاهِ هر کارِ منتظر در صفِ همان توانایی (کارِ عکس پشتِ کارِ صدا نمی‌ماند)."""
    by_cap: dict[str, list] = {}
    for j in queued:
        by_cap.setdefault(capability_of(j), []).append(j)
    pos = {}
    for jobs in by_cap.values():
        jobs.sort(key=lambda j: (j.priority, j.created_at))
        for i, j in enumerate(jobs, start=1):
            pos[j.pk] = i
    return pos


def _wait_reason(j: ComputeJob, now, nodes: list, pos: int) -> tuple[str, str]:
    """(کلیدِ دلیل، متنِ فارسی) برای کارِ منتظر."""
    if j.not_before and j.not_before > now:
        return "scheduled", f"زمان‌بندی‌شده — شروع {_clock(j.not_before)} (وقتِ تهران)"
    if j.window and not SV.in_window(j.window, now):
        what = "بازهٔ دانلود" if j.category else "ساعت‌های خلوتِ شب"          # دانلودها دسته دارند؛ بقیه (مثلِ سنجشِ خودکارِ تلفظ) نه
        return "window", f"منتظرِ {what} ({fa(j.window)}، وقتِ تهران) — باز می‌شود {_clock(SV.next_window_start(j.window, now))}"
    try:
        from . import rules

        held = rules.hold_reason(j, now)
    except Exception:  # noqa: BLE001 — خطای قاعده‌ها دلیلِ انتظار را از بین نمی‌برد
        held = None
    if held:
        return held
    wanted = j.node_wanted
    if wanted and wanted != "__hold__" and not wanted.startswith("~") and j.kind != PARK_KIND:
        pinned = next((n for n in nodes if n.name == wanted), None)
        if pinned is None or not pinned.enabled:
            return "pinned_gone", f"منتظرِ سرورِ «{wanted}» که غیرفعال یا حذف شده؛ لغو کنید یا سرور را فعال کنید"
        if not pinned.online:
            return "pinned_offline", f"در صف — منتظرِ روشن شدنِ سرورِ «{wanted}»"
        if not node_takes(pinned, j.kind):
            return "no_node", SV.NO_NODE_QUEUED_TEXT
    elif wanted == "__hold__" or wanted.startswith("~"):
        return "hold", "در صف — منتظرِ آماده شدنِ ورودی‌ها (مثلاً ترجمهٔ متن)"
    cap = capability_of(j)

    def can_serve(n):
        """آیا گرهٔ n آنلاین و فعال است و این نوعِ کار را می‌پذیرد؟ گرهٔ «مکث‌شده» (حالتِ بازی؛ عاملِ ۲٫۴۵) کار برنمی‌دارد.
        ورودی: n؛ خروجی: bool | نتیجهٔ node_takes.
        فراخوانی‌ها: node_takes، n.has.
        """
        if not (n.enabled and n.online) or (n.capabilities or {}).get("paused"):
            return False
        if j.kind == PARK_KIND:
            return cap == "any" or n.has(cap)
        return node_takes(n, j.kind)

    pool = [n for n in nodes if can_serve(n)]
    if not pool:
        paused = [n for n in nodes if n.enabled and n.online and (n.capabilities or {}).get("paused")
                  and (node_takes(n, j.kind) or j.kind == PARK_KIND)]
        if paused:     # عاملِ ۲٫۴۵: مالکِ سرورِ پردازش آن را موقتاً مکث کرده (صفحهٔ «الان» یا پنل)
            return "paused", "در صف — سرورِ «%s» را مالکش موقتاً مکث کرده (حالتِ بازی/استراحت)؛ پس از «ادامه» خودکار انجام می‌شود" % paused[0].name
        if j.kind.startswith("product3d.") and any(n.enabled and (n.capabilities or {}).get("agent") and not n.has(cap) for n in nodes):
            # گره‌ها هنوز نرم‌افزارِ پیش از این قابلیت را دارند: خودشان به‌روز می‌شوند و بعد کار را می‌گیرند
            from apps.product3d import services as P3

            return "no_node", P3.waiting_text((j.payload or {}).get("engine") or "triposr") or SV.NO_NODE_QUEUED_TEXT
        if j.kind.startswith("multiangle.") and any(n.enabled and (n.capabilities or {}).get("agent") and not n.has(cap) for n in nodes):
            # every node still runs software from before the feature: it updates itself when it is on (autopilot) and then takes the job
            from apps.multiangle import services as MA

            return "no_node", MA.waiting_text() or SV.NO_NODE_QUEUED_TEXT
        # sweep4: گرهٔ توانا خاموش است و آخرین گزارشش می‌گفت نصبِ لازم (مثلاً Blender) ناتمام بود ⇒ دلیلِ دوم هم گفته می‌شود
        return "no_node", SV.NO_NODE_QUEUED_TEXT + IW.offline_note(j.kind, nodes)
    if j.kind != PARK_KIND and all(SV.job_blocked(n, j) for n in pool):
        if j.kind == "photo.matting":
            from . import matting
            model = (j.payload or {}).get("model") or ""
            label = (matting.MODELS.get(model) or {}).get("label") or model
            if any(matting.node_models(n).get(model, {}).get("state") == "installed" for n in pool):
                return "model", "در صف — منتظرِ آماده شدنِ محیطِ اجرای جداسازی روی سرورِ پردازش"
            return "model", "در صف — منتظرِ دانلودِ مدلِ «%s» روی سرورِ پردازش" % label
        if j.kind.startswith("multiangle."):
            return "model", "در صف — منتظرِ نصبِ خودکارِ محیط و مدل‌های چندزاویه روی سرورِ پردازش"
        if j.kind.startswith("product3d."):
            from apps.product3d import services as P3

            return "model", "در صف — " + (P3.waiting_text((j.payload or {}).get("engine") or "triposr") or "منتظرِ نصبِ خودکارِ محیطِ ساختِ مدلِ سه‌بعدی روی سرورِ پردازش")
        if j.kind == "motion.render":                # sweep4: IW.reason_for = نصبِ ناتمامِ موشن/Blender/… با نامِ گره، وضعیت و علتِ فارسی
            return "model", IW.reason_for(j.kind, pool) or "در صف — ابزارِ موشن روی سرورِ پردازش در حالِ نصبِ خودکار است"
        return "model", IW.reason_for(j.kind, pool) or "در صف — منتظرِ آماده شدنِ مدل روی سرورِ پردازش"
    if pos <= 1:
        return "busy", "در صف — نوبتِ بعدی"
    return "busy", f"در صف — نفرِ {fa(pos)}ام"


def status_text(j: ComputeJob, reason_text: str) -> str:
    """متنِ فارسیِ وضعِ کار برای پنل (منتظر، در حال اجرا، انجام‌شده، ...) با دلیلِ انتظار. (متن)
    ورودی: j: ComputeJob، reason_text: str؛ خروجی: str.
    فراخوانی‌ها: fa.
    """
    if j.state == S.QUEUED:
        return reason_text
    if j.state in (S.CLAIMED, S.RUNNING):
        who = j.node.name if j.node else "سرورِ پردازش"
        pct = f" — {fa(int(round(j.progress * 100)))}٪" if j.progress else ""
        return f"در حال پردازش روی «{who}»{pct}"
    if j.state == S.COMPLETED:
        return "تمام شد"
    if j.state == S.CANCELLED:
        why = (j.message or "").strip()
        return "لغو شد" if why in ("", "لغو شد") else ("لغو شد — " + why)[:220]
    return "ناموفق" + (f" — {(j.error or '').strip().splitlines()[-1][:140]}" if (j.error or "").strip() else "")


def comfy_label(payload) -> str:
    """کارِ ComfyUI دقیقاً چه می‌سازد؟ «قابِ اولِ ویدیو» عکس است ولی کارِ ویدیوست؛ «تولیدِ تصویر» نوشتنش مالک را گمراه کرد (۱۴۰۵/۱۰/۰۷).

    ورودی: payload ِ کار (graph)؛ خروجی: نامِ فارسی، یا «» وقتی گراف خوانده نشد. همین تابع در processing/now_info.py (comfy_fa) هم هست؛ هر دو را با هم عوض کن."""
    graph = (payload or {}).get("graph") if isinstance(payload, dict) else None
    nodes = [n for n in graph.values() if isinstance(n, dict)] if isinstance(graph, dict) else []
    if not nodes:
        return ""
    names = [str((n.get("inputs") or {}).get("filename_prefix") or "") for n in nodes]
    prefix = next((x for x in names if x), "")
    number = re.search(r"(?:scene|segment|plate)_(\d+)", prefix)
    scene = " صحنهٔ " + number.group(1).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if number else ""
    if any("Wan" in str(n.get("class_type") or "") for n in nodes):
        return "ساختِ ویدیو:" + scene if scene else "ساختِ ویدیو"
    if "/anchors/" in prefix or "/plate_" in prefix:
        return "ساختِ ویدیو: قابِ اولِ" + (scene or " صحنه")
    return "ساختِ عکس"


def title_of(j: ComputeJob) -> str:
    """عنوانِ خوانای کار برای پنل از روی نوع و payload (مثلاً نامِ مدلِ در حالِ دانلود).
    ورودی: j: ComputeJob؛ خروجی: str.
    فراخوانی‌ها: kind_label.
    """
    p = j.payload or {}
    if j.kind == PARK_KIND:
        return p.get("title") or kind_label(j.kind)
    if j.kind == "ollama.pull":
        return f"دانلودِ مدلِ {p.get('model') or p.get('tag') or ''}".strip()
    if j.kind == "node.models":
        pk = p.get("packages")
        return "دانلودِ مدل‌ها" + (f": {'، '.join(map(str, pk))}" if pk else "")
    return (comfy_label(p) if j.kind.startswith("comfy.") else "") or kind_label(j.kind)


def can_cancel(j: ComputeJob) -> bool:
    """آیا کار هنوز قابلِ لغو است؟ (پایان‌نیافته و درخواستِ لغوِ قبلی ندارد).
    ورودی: j: ComputeJob؛ خروجی: bool.
    برمی‌گرداند: not j.final and (not (j.state in (S.CLAIMED, S.RUNNING) and
    j.cancel_requested))
    """
    return not j.final and not (j.state in (S.CLAIMED, S.RUNNING) and j.cancel_requested)


def owners_of(jobs) -> dict:
    """{job_ref: Job} برای کارهای ناموفق/لغوشده‌ای که از تسکِ یک کارِ فروشگاه آمده‌اند (یک پرس‌وجو برای کلِ فهرست)."""
    refs = {j.job_ref for j in jobs if getattr(j, "job_ref", None) and j.state in (S.FAILED, S.CANCELLED)}
    if not refs:
        return {}
    from apps.jobs.models import Job

    return {o.pk: o for o in Job.objects.filter(pk__in=refs).only("id", "state", "type", "context", "store_id")}


def retry_mode(j: ComputeJob, owners: dict | None = None) -> str:
    """«پردازشِ دوباره» برای این ردیف چه می‌کند:
    requeue  — همین کار دوباره در صف (کارهایی که خروجی‌شان را فقط همین صف می‌بیند: دانلود، آزمون، کارِ خودِ سرور)
    consumer — همین کار دوباره در صف + ردیفِ صفحه‌ای که دنبالش می‌کند به «منتظر» برمی‌گردد (صدا، ویرایشِ عکس، تکهٔ ویدیو)
    owner    — کارِ فروشگاهی که این کار را ساخت (کپشن، تحلیل، تصویر، ویدیو…) از اول دوباره فرستاده می‌شود؛ خودِ این ردیف
               در تاریخچه می‌ماند و کارِ تازه‌ای در صف می‌آید
    ""       — نمی‌شود (کسی منتظرِ نتیجه نیست؛ از همان صفحه‌ای که ساختید دوباره بزنید)"""
    if j.state not in (S.FAILED, S.CANCELLED) or j.kind == PARK_KIND:
        return ""
    if inputs_gone(j):
        # ورودی‌های این کار را نگه‌داریِ خودکار پاک کرده؛ همان کار دوباره نمی‌رود، ولی کارِ اصلیِ فروشگاه از اول دوباره ساخته می‌شود
        ref = getattr(j, "job_ref", None)
        if ref:
            if owners is None:
                owners = owners_of([j])
            owner = owners.get(ref)
            if owner is not None:
                from apps.jobs import retry as JR

                return "owner" if JR.can_retry(owner) else ""
        return ""
    if j.kind.startswith(RETRYABLE_PREFIXES) or j.origin in RETRYABLE_ORIGINS:
        return "requeue"
    ref = getattr(j, "job_ref", None)
    if ref:
        if owners is None:
            owners = owners_of([j])
        owner = owners.get(ref)
        if owner is None:
            return ""
        from apps.jobs import retry as JR

        return "owner" if JR.can_retry(owner) else ""
    if j.origin in CONSUMER_ORIGINS:
        return "consumer"
    return ""


def inputs_gone(j: ComputeJob) -> bool:
    """ورودی‌های فایلیِ این کار را نگه‌داریِ خودکار (retention.py) پاک کرده؟ (کارِ بی‌فایل مثلِ دانلودِ مدل همیشه قابلِ تکرار است)"""
    note = (j.result or {}).get("retention") or {}
    return bool(j.inputs) and bool(note.get("inputs_removed") or note.get("outputs_removed"))


def can_retry(j: ComputeJob, owners: dict | None = None) -> bool:
    """آیا کار را می‌شود دوباره امتحان کرد؟ (retry_mode خالی نباشد).
    ورودی: j: ComputeJob، owners: dict | None = None؛ خروجی: bool.
    برمی‌گرداند: bool (retry_mode (j, owners))
    """
    return bool(retry_mode(j, owners))


def _owner_label(owner) -> str:
    """برچسبِ فارسیِ صاحبِ کار (اپی که کار را ثبت کرده).
    ورودی: owner؛ خروجی: str.
    فراخوانی‌ها: owner.get_type_display.
    """
    try:
        return owner.get_type_display()
    except Exception:  # noqa: BLE001
        return "کارِ فروشگاه"


def retry_hint(j: ComputeJob, mode: str, owners: dict | None = None) -> str:
    """متنِ راهنمای «تلاشِ دوباره» برای حالت‌های owner، consumer و requeue.
    ورودی: j: ComputeJob، mode: str، owners: dict | None = None؛ خروجی: str.
    فراخوانی‌ها: inputs_gone، owners_of، _owner_label.
    """
    if mode == "owner":
        owner = (owners if owners is not None else owners_of([j])).get(j.job_ref)
        return f"کارِ اصلی («{_owner_label(owner)}») از اول دوباره فرستاده می‌شود." if owner else ""
    if mode == "consumer":
        return "همین کار دوباره در صف می‌رود و صفحهٔ خودش هم به «در صف» برمی‌گردد."
    if mode == "requeue":
        return "همین کار دوباره در صف می‌رود."
    if j.state in (S.FAILED, S.CANCELLED) and j.kind != PARK_KIND:
        if inputs_gone(j) and not getattr(j, "job_ref", None):
            return "فایل‌های ورودیِ این کار برای آزاد شدنِ فضا پاک شده؛ از همان صفحه‌ای که ساختید دوباره بزنید."
        if getattr(j, "job_ref", None):
            return "کارِ اصلی همین حالا دوباره در جریان است یا پاک شده."
        return "کسی منتظرِ نتیجهٔ این کار نیست؛ از همان صفحه‌ای که ساختید دوباره بزنید."
    return ""


_MEDIA = {"image": (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"), "video": (".mp4", ".webm", ".mov", ".mkv", ".avi"),
          "audio": (".wav", ".mp3", ".ogg", ".m4a", ".flac", ".opus"),
          "text": (".json", ".txt", ".srt", ".vtt", ".md", ".csv", ".log", ".html")}


def _media_of(name: str, given: str = "") -> str:
    """نوعِ رسانه (تصویر، ویدیو، صدا، ...) را از نام یا پسوندِ فایل حدس می‌زند.
    ورودی: name: str، given: str = «»؛ خروجی: str.
    """
    if given in _MEDIA:
        return given
    low = (name or "").lower()
    for media, exts in _MEDIA.items():
        if low.endswith(exts):
            return media
    return "file"


def files_removed_text(j: ComputeJob) -> str:
    """فایل‌های ورودی/خروجیِ این کار را نگه‌داری خودکار (retention.py) پاک کرده؟ ⇒ جملهٔ فارسی، وگرنه ''."""
    gone = ((j.result or {}).get("retention") or {})
    if not gone.get("outputs_removed"):
        return ""
    return "فایل‌های این کار برای آزاد شدنِ فضا پاک شد (%s)." % gone.get("why_text", "نگه‌داریِ خودکار")


def job_outputs(j: ComputeJob) -> list:
    """خروجی‌های یک کار برای «جزئیات» (نشانی با همان ورودِ پنل؛ nginx پوشهٔ کارها را سرو نمی‌کند)."""
    out = []
    for o in j.outputs()[:20]:
        if not isinstance(o, dict):
            continue
        name = str(o.get("name") or "").strip() or str(o.get("path") or "").replace("\\", "/").rsplit("/", 1)[-1]
        if not name:
            continue
        out.append({"name": name, "media": _media_of(name, str(o.get("media") or "")), "size": o.get("size"),
                    "url": "/api/v1/compute/jobs/%s/outputs/%s" % (j.uid, quote(name))})
    return out


def job_input(j: ComputeJob) -> dict:
    """ورودیِ خوانا: مدل و متنِ درخواست (Ollama: prompt یا آخرین پیامِ کاربر)."""
    p = j.payload or {}
    text = p.get("prompt") or ""
    if not text and isinstance(p.get("messages"), list):
        users = [m.get("content") for m in p["messages"] if isinstance(m, dict) and m.get("role") == "user"]
        text = users[-1] if users else ""
    if isinstance(text, list):
        text = " ".join(str(x) for x in text)
    return {"model": str(p.get("model") or p.get("tag") or ""), "text": str(text or "")[:1500],
            "system": str(p.get("system") or "")[:400]}


def device_of(j: ComputeJob) -> dict:
    """دستگاهی که کار واقعاً رویش اجرا شد (cuda / directml / nvenc / cpu و چرا)، هشدارِ «کارِ GPU روی CPU رفت» و نمونه‌های nvidia-smi ِ هنگامِ اجرا؛ ورودی: j (ComputeJob)؛ خروجی: dict.

    Agent 2.11: the device the job really ran on (cuda / directml / nvenc / cpu + why), the warning when a GPU job fell back
    to the CPU, and the nvidia-smi samples taken while it ran (utilisation / VRAM / heat)."""
    meta = (j.result or {}).get("meta") or {}
    if not meta.get("device") and not meta.get("gpu"):
        return {}
    return {"device": meta.get("device") or "", "device_note": meta.get("device_note") or "",
            "device_warning": meta.get("device_warning") or "", "gpu": meta.get("gpu") or {}}


def job_row(j: ComputeJob, now, nodes: list, positions: dict, owners: dict | None = None) -> dict:
    """یک ComputeJob را برای فهرستِ صف به dict تبدیل می‌کند: وضعِ فارسی، جایگاه، دلیلِ انتظار، لغو و تلاشِ دوباره.
    ورودی: j: ComputeJob، now، nodes: list، positions: dict، owners: dict | None = None؛ خروجی:
    dict.
    فراخوانی‌ها: retry_mode، _wait_reason، kind_label، title_of، j.get_state_display،
    status_text.
    """
    pos = positions.get(j.pk, 0)
    reason, text = ("", "")
    waiting_s = None
    stale = False
    if j.state == S.QUEUED:
        reason, text = _wait_reason(j, now, nodes, pos)
        waiting_s = int((now - (j.queued_at or j.created_at)).total_seconds())
        # «قدیمی»: بیش از ۳ روز در صف؛ بدونِ صاحب هم به‌زودی با TTL لغو می‌شود
        stale = waiting_s > SV.STALE_DAYS * 86400
    p = j.payload or {}
    mode = retry_mode(j, owners)
    return {
        "uid": str(j.uid), "kind": j.kind, "kind_label": kind_label(j.kind), "title": title_of(j),
        "state": j.state, "state_label": j.get_state_display(), "group": GROUP_OF.get(j.state, "waiting"),
        "status_text": status_text(j, text), "wait_reason": reason,
        "position": pos if j.state == S.QUEUED else 0, "ahead": max(0, pos - 1) if j.state == S.QUEUED else 0,
        "waiting_s": waiting_s, "waiting_text": human_duration(waiting_s) if waiting_s is not None else "", "stale": stale,
        "system": SV.is_system_origin(j.origin), "background": SV.is_background_origin(j.origin, j.store_id),
        "files_removed": files_removed_text(j),
        "waited_s": j.waited_s, "run_s": j.run_s,
        "created": j.created_at, "queued_at": j.queued_at, "claimed": j.claimed_at, "finished": j.finished_at,
        "node": j.node.name if j.node else None, "node_wanted": j.node_wanted if not j.node_wanted.startswith(("~", "__")) else "",
        "attempts": j.attempts, "max_attempts": j.max_attempts, "lost_count": j.lost_count,
        "progress": round(j.progress, 3), "message": j.message, "error": (j.error or "")[-600:],
        "origin": j.origin, "store": j.store.name if j.store_id and getattr(j, "store", None) else None,
        "can_cancel": can_cancel(j), "can_retry": bool(mode), "retry_mode": mode,
        "retry_hint": retry_hint(j, mode, owners),
        "job_ref": getattr(j, "job_ref", None),
        "scheduled_for": j.not_before, "window": j.window, "category": j.category,
        "capability": capability_of(j), "parked": j.kind == PARK_KIND,
        "model": p.get("model") or p.get("tag") or "",
        "short_id": str(j.uid)[:8], "outputs": job_outputs(j), "input": job_input(j),
        **device_of(j),
    }


def _nodes():
    """همهٔ گره‌های پردازش.
    خروجی: نتیجهٔ list.
    برمی‌گرداند: list (ComputeNode.objects.all ())
    """
    return list(ComputeNode.objects.all())


def counts() -> dict:
    """شمارندهٔ تب‌ها. «waiting» همان تعریفِ نشانِ هدر است (فقط تقاضای واقعی)؛ آزمونِ خودکار، نمونه‌تصویرِ سبک‌ها و کارِ بی‌صاحبِ
    قدیمی جدا در «background» می‌آیند. «all» همهٔ کارهاست (واقعی + پس‌زمینه + بقیهٔ گروه‌ها)."""
    rows = dict(ComputeJob.objects.values_list("state").annotate(n=Count("id")))
    out = {g: sum(rows.get(s, 0) for s in states) for g, states in GROUPS.items()}
    out["all"] = sum(out.values())
    background = ComputeJob.objects.filter(state=S.QUEUED).filter(SV.demand_excluded_q(timezone.now())).count()
    out["waiting"] = max(0, out["waiting"] - background)
    out["background"] = background
    return out


def listing(state: str = "all", kind: str = "", q: str = "", limit: int = 100, offset: int = 0, category: str = "",
            since=None, until=None) -> dict:
    """فهرستِ صفحه‌بندی‌شدهٔ کارهای صف با فیلترِ وضعیت، نوع و جست‌وجو؛ هر ردیف job_row است.
    ورودی: state: str = «all»، kind: str = «»، q: str = «»، limit: int = 100، offset: int = 0،
    category: str = «»، since = None، …؛ خروجی: dict.
    مدل‌ها: ComputeJob؛ فراخوانی‌ها: _nodes، _positions، owners_of، re.fullmatch، counts،
    job_row.
    """
    now = timezone.now()
    base = ComputeJob.objects.select_related("node", "store")
    if kind:
        base = base.filter(kind__startswith=kind)
    if category:
        base = base.filter(category=category)
    if q:
        cond = (Q(kind__icontains=q) | Q(message__icontains=q) | Q(error__icontains=q) | Q(origin__icontains=q)
                | Q(node__name__icontains=q))
        hexq = q.lstrip("#").replace("-", "").lower()
        if re.fullmatch(r"[0-9a-f]{4,32}", hexq):
            # شناسهٔ کار (همان ۸ حرفی که لاگِ سرورِ پردازش می‌نویسد، مثلِ 9db615a8)
            from django.db.models import CharField, Value
            from django.db.models.functions import Cast, Replace
            ids = (ComputeJob.objects.annotate(_u=Replace(Cast("uid", CharField()), Value("-"), Value("")))
                   .filter(_u__startswith=hexq).values("pk"))
            cond = cond | Q(pk__in=ids)
        base = base.filter(cond)
    if since:
        base = base.filter(created_at__gte=since)
    if until:
        base = base.filter(created_at__lte=until)
    nodes = _nodes()
    queued_all = list(ComputeJob.objects.filter(state=S.QUEUED).only("id", "priority", "created_at", "kind", "payload"))
    positions = _positions(queued_all)
    if state in GROUPS:
        qs = base.filter(state__in=GROUPS[state])
        order = ("priority", "created_at") if state == "waiting" else (
            ("-claimed_at",) if state == "running" else ("-finished_at", "-created_at"))
        total = qs.count()
        rows = list(qs.order_by(*order)[offset:offset + limit])
    else:                                    # all: منتظرها (به ترتیبِ صف)، بعد در حالِ اجرا، بعد تازه‌ترین پایان‌یافته‌ها
        waiting = list(base.filter(state=S.QUEUED).order_by("priority", "created_at"))
        running = list(base.filter(state__in=GROUPS["running"]).order_by("-claimed_at"))
        done_qs = base.filter(state__in=S.values).exclude(state__in=[S.QUEUED, S.CLAIMED, S.RUNNING]).order_by("-finished_at", "-created_at")
        total = len(waiting) + len(running) + done_qs.count()
        head = waiting + running
        rows = (head + list(done_qs[:max(0, offset + limit - len(head))]))[offset:offset + limit]
    owners = owners_of(rows)
    return {
        "counts": counts(), "total": total, "offset": offset, "limit": limit,
        "nodes": [{"id": n.pk, "name": n.name, "online": n.online, "enabled": n.enabled, "last_seen": n.last_seen,
                   "agent": (n.capabilities or {}).get("agent")} for n in nodes],
        "jobs": [job_row(j, now, nodes, positions, owners) for j in rows],
    }


def one(job: ComputeJob) -> dict:
    """جزئیاتِ کاملِ یک کار برای پنل (job_row با جایگاه در صفِ کل).
    ورودی: job: ComputeJob؛ خروجی: dict.
    مدل‌ها: ComputeJob؛ فراخوانی‌ها: _nodes، job_row، _positions.
    """
    now = timezone.now()
    nodes = _nodes()
    queued_all = list(ComputeJob.objects.filter(state=S.QUEUED).only("id", "priority", "created_at", "kind", "payload"))
    return job_row(job, now, nodes, _positions(queued_all))


def summary() -> dict:
    """خلاصهٔ صف: شمارِ منتظر، در حال اجرا و انجام‌شده، و وضعِ گره‌های فعال.
    خروجی: dict.
    مدل‌ها: ComputeJob؛ فراخوانی‌ها: _nodes، SV.demand_excluded_q، human_duration،
    SV.system_origin_q، SV.background_origin_q، fa.
    """
    now = timezone.now()
    nodes = _nodes()
    enabled = [n for n in nodes if n.enabled]
    online = [n for n in enabled if n.online]
    queued_all = ComputeJob.objects.filter(state=S.QUEUED)
    # نشانِ هدر فقط کارهای واقعیِ کاربر را می‌شمارد: آزمونِ خودکار، نمونه‌تصویرِ سبک‌ها و کارِ آزمایشیِ فراموش‌شده (بی‌صاحب و بیش از
    # ۳ روز) را نه (۱۲ کارِ قدیمی نشانِ «۳۲» را یک‌سوم باد کرده بود؛ ۱۲ نمونهٔ سبک «۲۱» را به‌جای «۹»). تب‌های صفحهٔ صف همین تعریف را دارند
    queued = queued_all.exclude(SV.demand_excluded_q(now))
    waiting = queued.count()
    oldest = queued.order_by("queued_at", "created_at").first()
    since = (now - (oldest.queued_at or oldest.created_at)).total_seconds() if oldest else None
    failed_24h = ComputeJob.objects.filter(state=S.FAILED, finished_at__gte=now - timedelta(hours=24)).count()
    waiting_system = queued_all.filter(SV.system_origin_q()).count()
    return {
        "waiting": waiting, "parked": queued.filter(kind=PARK_KIND).count(),
        "waiting_system": waiting_system,
        "waiting_background": queued_all.filter(SV.background_origin_q()).exclude(SV.system_origin_q()).count(),
        "waiting_stale": (queued_all.filter(SV.demand_excluded_q(now)).exclude(SV.system_origin_q())
                          .exclude(SV.background_origin_q()).count()),
        #: همهٔ منتظرهای غیرواقعی (آزمون + پس‌زمینه + قدیمی)؛ نشانِ هدر و تبِ «منتظر» در صفحهٔ صف فقط «waiting» را می‌شمارند
        "background": queued_all.filter(SV.demand_excluded_q(now)).count(),
        "running": ComputeJob.objects.filter(state__in=GROUPS["running"]).count(),
        "scheduled": queued.filter(Q(not_before__gt=now) | ~Q(window="")).count(),
        "failed_24h": failed_24h,
        "nodes_total": len(enabled), "nodes_online": len(online),
        "oldest_wait_s": int(since) if since is not None else None,
        "oldest_wait_text": human_duration(since) if since is not None else "",
        "text": (f"{fa(waiting)} کار منتظرِ سرورِ پردازش" if waiting and not online else
                 f"{fa(waiting)} کار در صف" if waiting else "صف خالی است"),
    }


RETRY_NOTICE = "کار دوباره در صف گذاشته شد."


def _requeue(job: ComputeJob) -> None:
    """کار را دوباره QUEUED می‌کند و ردِ اجرای قبلی (گره، خطا، زمان‌ها) را پاک می‌کند.
    ورودی: job: ComputeJob.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: ComputeJob؛ فراخوانی‌ها: SV.online_nodes، capability_of.
    """
    now = timezone.now()
    ComputeJob.objects.filter(pk=job.pk).update(
        state=S.QUEUED, attempts=0, lost_count=0, error="", progress=0.0, node=None, claimed_at=None, finished_at=None,
        cancel_requested=False, queued_at=now, waited_s=None, run_s=None, result={},
        message=SV.NO_NODE_QUEUED_TEXT if not SV.online_nodes(capability_of(job)) else "")


def _reset_consumers(job: ComputeJob) -> int:
    """ردیفِ صفحه‌ای که این کار را با شناسه‌اش دنبال می‌کند، از «ناموفق» به «منتظرِ سرورِ پردازش» برمی‌گردد تا خواندنِ بعدیِ
    همان صفحه نتیجهٔ تازه را بگیرد (هر صفحه فقط وقتی در حالتِ انتظار است کار را دنبال می‌کند)."""
    import logging

    now = timezone.now()
    uid = job.uid
    n = 0
    try:
        if job.origin == "audio_studio":
            from apps.ai.models import AudioAsset

            n = AudioAsset.objects.filter(job_uid=uid, status=AudioAsset.Status.FAILED).update(
                status=AudioAsset.Status.PENDING, error="", updated_at=now)
        elif job.origin == "photoedit":
            from apps.photoedit.models import PhotoEdit

            n = PhotoEdit.objects.filter(compute_job=str(uid), state__in=["FAILED", "CANCELLED"]).update(
                state=PhotoEdit.State.NODE, error="", message="دوباره در صفِ سرورِ پردازش", progress=0.05, updated_at=now)
        elif job.origin == "regen":
            from apps.regen.models import RegenVersion

            n = RegenVersion.objects.filter(compute_job=str(uid), state__in=["FAILED", "CANCELLED"]).update(
                state=RegenVersion.State.GENERATING, error="", message="دوباره در صفِ سرورِ پردازش", progress=0.05,
                updated_at=now)
    except Exception as exc:  # noqa: BLE001 — کار در صف هست؛ فقط صفحه دیرتر می‌فهمد
        logging.getLogger(__name__).warning("queue retry: could not reset the page row of %s: %s", uid, exc)
    return n


def retry_ex(job: ComputeJob) -> tuple[ComputeJob, str]:
    """«پردازشِ دوباره» برای یک ردیفِ صف ⇒ (ردیف، پیامِ فارسی). ValueError با پیامِ فارسی اگر نشود."""
    mode = retry_mode(job)
    if not mode:
        raise ValueError(retry_hint(job, "") or "این کار از این‌جا دوباره اجرا نمی‌شود؛ از همان صفحه‌ای که ساختید دوباره بزنید.")
    if mode == "owner":
        from apps.jobs import retry as JR
        from apps.jobs.models import Job

        owner = Job.objects.filter(pk=job.job_ref).first()
        if owner is None:
            raise ValueError("کارِ اصلی پاک شده؛ از همان صفحه‌ای که ساختید دوباره بزنید.")
        try:
            JR.retry(owner)
        except JR.RetryError as exc:
            raise ValueError(exc.message) from exc
        job.refresh_from_db()
        return job, f"کارِ اصلی («{_owner_label(owner)}») دوباره فرستاده شد؛ کارِ تازه‌اش به‌زودی در صف دیده می‌شود."
    _requeue(job)
    if mode == "consumer":
        _reset_consumers(job)
    job.refresh_from_db()
    return job, RETRY_NOTICE


def retry(job: ComputeJob) -> ComputeJob:
    """همان کارِ ناموفق/لغوشده دوباره به صف برمی‌گردد (یا کارِ اصلی‌اش دوباره فرستاده می‌شود)؛ retry_mode را ببینید."""
    return retry_ex(job)[0]


def retry_many(state: str = "FAILED", kind: str = "", limit: int = 200) -> dict:
    """«پردازشِ دوبارهٔ همه» برای ردیف‌های ناموفق (یا لغوشده) ِ همان فیلترِ نوع. هر کارِ اصلی فقط یک بار فرستاده می‌شود."""
    state = state if state in (S.FAILED, S.CANCELLED) else S.FAILED
    qs = ComputeJob.objects.filter(state=state).exclude(kind=PARK_KIND)
    if kind:
        qs = qs.filter(kind__startswith=kind)
    rows = list(qs.order_by("-finished_at", "-created_at")[:limit])
    owners = owners_of(rows)
    out = {"retried": 0, "skipped": 0, "errors": []}
    seen_owner: set = set()
    for j in rows:
        mode = retry_mode(j, owners)
        if not mode or (mode == "owner" and j.job_ref in seen_owner):
            out["skipped"] += 1
            continue
        if mode == "owner":
            seen_owner.add(j.job_ref)
        try:
            retry_ex(j)
            out["retried"] += 1
        except ValueError as exc:
            out["skipped"] += 1
            msg = str(exc)
            if msg not in out["errors"] and len(out["errors"]) < 5:
                out["errors"].append(msg)
    return out


# ───────────────────────────── کارهای فروشگاه (apps.jobs) که ناموفق/لغو شده‌اند — بخشی از همین صفحه

def store_job_row(job) -> dict:
    """یک کارِ فروشگاه (Job) را برای فهرستِ «ناموفق/لغو» به dict تبدیل می‌کند، با راهِ تلاشِ دوباره.
    ورودی: job؛ خروجی: dict.
    فراخوانی‌ها: job.get_type_display، job.get_state_display، JR.can_retry.
    """
    from apps.jobs import retry as JR

    store = getattr(job, "store", None)
    return {
        "id": job.pk, "type": job.type, "type_label": job.get_type_display(), "state": job.state,
        "state_label": job.get_state_display(), "store": store.name if store else None, "store_id": job.store_id,
        "error": (job.error or "")[-600:], "retry_count": job.retry_count, "can_retry": JR.can_retry(job),
        "created": job.created_at, "updated": job.updated_at,
    }


def store_jobs(state: str = "bad", days: int = 7, limit: int = 50) -> dict:
    """کارهای فروشگاهِ ناموفق یا لغوشده در days روزِ اخیر (حداکثر limit) برای صفحهٔ «پردازشِ دوباره».
    ورودی: state: str = «bad»، days: int = 7، limit: int = 50؛ خروجی: dict.
    مدل‌ها: Job؛ فراخوانی‌ها: _td، store_job_row.
    """
    from datetime import timedelta as _td

    from apps.jobs.models import Job

    states = {"failed": ["FAILED"], "cancelled": ["CANCELLED"]}.get(state, ["FAILED", "CANCELLED"])
    since = timezone.now() - _td(days=max(1, min(int(days or 7), 90)))
    qs = Job.objects.filter(state__in=states, updated_at__gte=since).select_related("store").order_by("-updated_at")
    total = qs.count()
    return {"total": total, "jobs": [store_job_row(j) for j in qs[:max(1, min(int(limit or 50), 200))]],
            "counts": {s: Job.objects.filter(state=s, updated_at__gte=since).count() for s in ("FAILED", "CANCELLED")}}
