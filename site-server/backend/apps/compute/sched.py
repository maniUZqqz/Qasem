"""نوبت‌دهیِ عادلانهٔ صف (۱۴۰۵/۰۸/۲۱): کارِ کوتاه پشتِ کارِ بلند گرسنه نمی‌ماند.

خواستهٔ مالک: «شب می‌روم خانه و روشنش می‌کنم؛ همه‌چیز می‌افتد توی صف و خودش انجام می‌شود». یک ویدیوی Wan چند دقیقه کارتِ گرافیک
را می‌گیرد؛ نباید ۳۰ پرسشِ کوتاهِ متنی پشتش تا ابد بمانند. ترتیبِ ثابتِ (اولویت، زمانِ ثبت) تنها کافی نیست.

قاعده (فقط میانِ کارهای هم‌اولویت؛ اولویتِ کمتر همیشه جلوتر است):
  * هر کار «کوتاه» (≤ ۹۰ ثانیه)، «متوسط» (≤ ۸ دقیقه)، «بلند» یا «دانلود» است — از میانگینِ زمانِ واقعیِ همان نوع روی همین گره
    (node.stats) و اگر نبود از جدولِ پیش‌فرض؛ ویدیو/Wan و مهلتِ بلند همیشه «بلند»اند.
  * کوتاه‌ها اول (قدیمی‌ترین جلوتر). پس از `short_burst` (پیش‌فرض ۱۲) کارِ کوتاهِ پشتِ هم، نوبتِ متوسط/بلند می‌رسد
    (شمارنده با هر کارِ غیرکوتاه صفر می‌شود).
  * کارِ متوسط/بلندی که بیش از ۲ ساعت منتظر مانده، از همه جلوتر است (گرسنگیِ کارِ بلند هم نداریم).
  * میانِ کوتاه‌ها، موتورِ همان کارِ قبلی (Ollama / ComfyUI / صدا) ترجیح دارد تا مدل بی‌دلیل بین حافظهٔ کارت و دیسک نرود،
    مگر قدیمی‌ترین کارِ کوتاهِ موتورِ دیگر بیش از ۱۰ دقیقه منتظر مانده باشد.
  * همین ترجیح میانِ متن و صدا با اختلافِ اولویتِ کم (`NEAR`) هم هست، و پس از هر جملهٔ گویندگی کارت `LINGER_S` ثانیه برای جملهٔ بعدی صبر می‌کند
    (`linger`): آوردنِ مدلِ گفتار ۸۰ ثانیه است و جملهٔ بعدیِ همان ویدیو چند ثانیه بعد می‌رسد (۱۴۰۵/۱۰/۰۷).
  * دانلودها (ollama.pull، node.models) آخرند و فقط وقتی گره کارِ دیگری ندارد.

میانِ اولویت‌ها (۱۴۰۵/۱۰/۰۵): کارِ کاربر که منتظر می‌ماند پله‌پله جلو می‌آید (``effective``). پیش‌تر هر متنِ تازه (اولویتِ ۵۰) از عکسی که ۱۸ دقیقه منتظر بود
(اولویتِ ۱۰۰) جلو می‌زد و با چند مشتری نوبتِ عکس هیچ‌وقت نمی‌رسید. جوابِ گفتگوی زنده (اولویتِ ۲۰) همیشه جلوتر می‌ماند و کارِ پس‌زمینه پیر نمی‌شود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: engine_of، est_seconds، job_class، burst_of، order، system_turn، after_claim، light_only و 1 مورد دیگر
# وابسته به: compute.models، compute.queue، compute.services
# توسط: compute.services، compute.tonight، compute.views_platform، up3d.services
# آزمون‌ها: compute.selftests.scope، compute.tests_audit_queue، compute.tests_platform
from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

SHORT_S = 90
MEDIUM_S = 480
LONG_MAX_WAIT = timedelta(hours=2)
SAME_ENGINE_MAX_WAIT = timedelta(minutes=10)
DEFAULT_BURST = 12
#: موتورِ گرم می‌ماند اگر کارِ بعدی‌اش از نظرِ اولویت این‌قدر یا کمتر عقب‌تر باشد
NEAR = 20
#: صبرِ کارت پس از یک جملهٔ گویندگی (ثانیه)؛ جملهٔ بعدیِ همان ویدیو پس از آماده‌سازیِ جملهٔ قبلی حدودِ ۷ ثانیه بعد می‌رسد
LINGER_S = 15

#: پیرشدنِ کارِ کاربر: بعد از AGING_GRACE هر دقیقه این‌قدر از عددِ اولویت کم می‌شود (عکس ۱۰، ویدیوی بلند ۴) تا کفِ AGED_FLOOR
AGING_GRACE_S = 180
AGING_PER_MINUTE = {"short": 10, "medium": 10, "long": 4}
AGED_FLOOR = 45
#: بالاتر از این عدد کارِ پس‌زمینه و دسته‌ای است (نمونهٔ سبک‌ها، آزمونِ خودکار) و همیشه پشتِ کارِ کاربر می‌ماند
AGING_MAX_PRIORITY = 110
#: کارهایی که پهنای‌باند می‌گیرند نه کارت؛ فقط وقتی گره بی‌کار است
DOWNLOAD_KINDS = ("ollama.pull", "node.models")
#: کارهایی که کارتِ گرافیک را اشغال نمی‌کنند: «راهروی سبک» ِ گره (کنارِ یک کارِ بلند) فقط همین‌ها را می‌گیرد
LIGHT_KINDS = ("echo", "selftest.gpu", "edit.track")

#: زمانِ پیش‌فرضِ هر نوع (ثانیه) تا وقتی میانگینِ واقعی نیست
DEFAULT_SECONDS = {
    "echo": 3, "selftest.gpu": 20, "selftest.ffmpeg": 20, "ollama.chat": 40, "ollama.generate": 40, "voice.tts": 30,
    "voice.asr": 25, "asr.transcribe": 60, "voice.sfx": 45, "voice.music": 150, "voice.clone": 150, "voice.http": 10,
    "photo.edit": 25, "photo.analyze": 25, "photo.matting": 20, "photo.http": 10, "video.edit": 300, "edit.track": 60,
    "edit.matte": 180, "edit.render": 300, "comfy.graph": 120, "comfy.profile": 120, "node.bench": 120, "node.update": 60,
    "node.models": 1800, "ollama.pull": 1800,
}
LONG_HINTS = ("wan", "video", "i2v", "animate", "svd", "hunyuan", "ltx")
VIDEO_NODES = ("VHS_VideoCombine", "SaveVideo", "CreateVideo", "WanImageToVideo", "WanFirstLastFrameToVideo", "SaveAnimatedWEBP")


def engine_of(kind: str) -> str:
    """«موتورِ» نوعِ کار (پیشوندِ نوع مثل photo یا video).
    ورودی: kind: str؛ خروجی: str.
    """
    fam = (kind or "").split(".", 1)[0]
    return {"ollama": "ollama", "comfy": "comfy", "voice": "audio", "asr": "audio", "photo": "photo", "edit": "ffmpeg",
            "video": "ffmpeg", "node": "node", "selftest": "node", "echo": "node"}.get(fam, fam)


def est_seconds(job, node=None) -> float:
    """برآوردِ زمانِ اجرای کار (ثانیه) از آمارِ همان نوعِ کار روی گره یا مقدارِ پیش‌فرض.
    ورودی: job، node = None؛ خروجی: float.
    """
    stats = ((node.stats if node is not None else None) or {}).get(job.kind) or {}
    if stats.get("n") and stats.get("seconds"):
        return float(stats["seconds"])
    base = float(DEFAULT_SECONDS.get(job.kind, 120))
    p = job.payload or {}
    if job.kind == "comfy.profile":
        name = str(p.get("profile") or p.get("profile_id") or p.get("kind") or "").lower()
        if any(h in name for h in LONG_HINTS):
            base = max(base, 900)
    elif job.kind == "comfy.graph":
        graph = p.get("graph")
        if isinstance(graph, dict):
            text = " ".join(str(n.get("class_type", "")) for n in graph.values() if isinstance(n, dict))
            if any(v in text for v in VIDEO_NODES):
                base = max(base, 900)
    elif job.kind == "voice.tts" and str(p.get("engine") or "").lower() in ("moss-fa", "moss", "moss-tts"):
        base = max(base, 60)
    return base


def job_class(job, node=None) -> str:
    """رده‌یِ کار برای نوبت‌دهی: دانلود، کوتاه یا بلند.
    ورودی: job، node = None؛ خروجی: str.
    فراخوانی‌ها: est_seconds.
    """
    if job.kind in DOWNLOAD_KINDS:
        return "download"
    if (job.timeout_s or 0) >= 3600 and job.kind not in ("echo",) and not job.kind.startswith("selftest."):
        return "long"
    secs = est_seconds(job, node)
    if secs <= SHORT_S:
        return "short"
    if secs <= MEDIUM_S:
        return "medium"
    return "long"


def burst_of(settings_obj=None) -> int:
    """تعدادِ کارهای کوتاهِ پیاپی که پیش از یک کارِ بلند مجازند (burst) از تنظیمات.
    ورودی: settings_obj = None؛ خروجی: int.
    """
    try:
        return max(1, int(getattr(settings_obj, "short_burst", DEFAULT_BURST) or DEFAULT_BURST))
    except (TypeError, ValueError):
        return DEFAULT_BURST


def effective(job, node, now) -> int:
    """اولویتِ مؤثرِ کار با حسابِ انتظار: هرچه بیشتر مانده، عددِ کمتر (جلوتر)، تا کفِ ``AGED_FLOOR``.

    ورودی: job، node، now؛ خروجی: int. کارِ فوری (≤ ۴۵)، کارِ پس‌زمینه (> ۱۱۰)، دانلود و متنِ پس‌زمینه (اولویتِ ۸۰) عوض نمی‌شوند."""
    p = job.priority
    if p <= AGED_FLOOR or p > AGING_MAX_PRIORITY or (job.kind.startswith("ollama.") and p >= 80):
        return p
    rate = AGING_PER_MINUTE.get(job_class(job, node), 0)
    minutes = int(max(0.0, (now - _since(job, now)).total_seconds() - AGING_GRACE_S) // 60)
    return max(AGED_FLOOR, p - rate * minutes) if rate and minutes else p


def order(node, candidates, auto, node_busy: bool = False, burst: int = DEFAULT_BURST, now=None):
    """candidates: sorted by (priority, created_at). Returns them in the order they should be offered to the node (waiting raises a job: ``effective``)."""
    now = now or timezone.now()
    out = []
    i = 0
    cands = list(candidates)
    rank = {j.pk: effective(j, node, now) for j in cands}
    cands.sort(key=lambda j: rank[j.pk])                              # پایدار: هم‌عددها به همان ترتیبِ ورود
    while i < len(cands):
        j = i
        while j < len(cands) and rank[cands[j].pk] == rank[cands[i].pk]:
            j += 1
        out.extend(_order_band(node, cands[i:j], auto, node_busy, burst, now))
        i = j
    return _warm_first(node, out, rank, auto, burst, now)


def _warm_first(node, out, rank, auto, burst, now):
    """متن و صدا: کارِ بعدیِ همان موتورِ گرم جلو می‌آید وقتی اولویتش نزدیک است (`NEAR`) و کارِ اول کمتر از ده دقیقه منتظر مانده.

    با پیرشدنِ دقیقه‌به‌دقیقه، دو کار تقریباً هیچ‌وقت هم‌عدد نیستند و ترجیحِ درونِ نوار (``_order_band``) به کار نمی‌آمد: یک جملهٔ گویندگی، یک متن، یک جمله… و هر بار
    ۳۰ تا ۸۰ ثانیه بار کردنِ مدل. نوبتِ عکس و ویدیو و گفتگوی زنده دست نمی‌خورد."""
    warm = getattr(auto, "last_engine", "") if auto is not None else ""
    if len(out) < 2 or warm not in ("ollama", "audio") or getattr(auto, "short_streak", 0) >= burst:
        return out
    head = out[0]
    if engine_of(head.kind) not in ("ollama", "audio") or engine_of(head.kind) == warm or rank[head.pk] < AGED_FLOOR or now - _since(head, now) > SAME_ENGINE_MAX_WAIT:
        return out
    near = next((j for j in out[1:] if engine_of(j.kind) == warm and rank[j.pk] <= rank[head.pk] + NEAR and job_class(j, node) in ("short", "medium")), None)
    return [near] + [j for j in out if j.pk != near.pk] if near is not None else out


def linger(node, candidates, now=None) -> bool:
    """آیا کارت چند ثانیه برای جملهٔ بعدیِ گویندگی صبر کند؟ True ⇒ الان کاری داده نشود (گره چند ثانیه بعد دوباره می‌پرسد).

    فقط اگر آخرین کارِ این گره همین حالا یک جملهٔ گویندگی (origin="narration") بوده، کارِ صوتی در صف نیست و کارِ اول گفتگوی زنده نیست."""
    from .models import ComputeJob as J

    if not candidates or candidates[0].priority < AGED_FLOOR or any(engine_of(j.kind) == "audio" for j in candidates):
        return False
    now = now or timezone.now()
    last = J.objects.filter(node=node, finished_at__isnull=False).order_by("-finished_at").only("kind", "origin", "state", "finished_at").first()
    return bool(last is not None and last.kind == "voice.tts" and last.origin == "narration" and last.state == J.State.COMPLETED
                and timedelta(0) <= now - last.finished_at < timedelta(seconds=LINGER_S))


def _since(job, now):
    """زمانی که کار منتظر مانده را (queued_at یا created_at) برمی‌گرداند.
    ورودی: job، now؛ خروجی: bool.
    برمی‌گرداند: job.queued_at or job.created_at or now
    """
    return job.queued_at or job.created_at or now


def _order_band(node, band, auto, node_busy, burst, now):
    """کارهای یک نوار (band) را به ترتیبِ عادلانه برای گره می‌چیند: کوتاه‌ها دیر نکنند و بلندها گرسنه نمانند.
    ورودی: node، band، auto، node_busy، burst، now.
    فراخوانی‌ها: job_class، engine_of، _since.
    """
    classes = {j.pk: job_class(j, node) for j in band}
    short = [j for j in band if classes[j.pk] == "short"]
    rest = [j for j in band if classes[j.pk] in ("medium", "long")]
    downloads = [] if node_busy else [j for j in band if classes[j.pk] == "download"]
    streak = getattr(auto, "short_streak", 0) if auto is not None else 0
    last_engine = getattr(auto, "last_engine", "") if auto is not None else ""
    # قدیمی‌ترین کارِ سنگینِ بیش از ۲ ساعت منتظر، از همه جلوتر
    starving = [j for j in rest if now - _since(j, now) > LONG_MAX_WAIT]
    if short and last_engine:
        oldest = min(short, key=lambda j: _since(j, now))
        if engine_of(oldest.kind) != last_engine and now - _since(oldest, now) <= SAME_ENGINE_MAX_WAIT:
            same = [j for j in short if engine_of(j.kind) == last_engine]
            if same:
                short = same + [j for j in short if engine_of(j.kind) != last_engine]
    head = list(starving)
    if streak >= burst:
        ordered = head + [j for j in rest if j not in head] + short
    else:
        ordered = head + short + [j for j in rest if j not in head]
    return ordered + downloads


def system_turn(node, system, now=None, lane: str = "") -> tuple[list, list]:
    """کارهای سیستمیِ (آزمونِ خودکارِ پذیرش) قابلِ‌دادن به این گره ⇒ (کهنه‌ها که از کارِ کاربر جلوترند, بقیه که پشتِ کارِ کاربر می‌آیند).

    ۱. «کهنه»: کارِ سیستمی که بیش از SYSTEM_AGING_S منتظر مانده جلوتر از کارِ کاربر می‌رود — ولی فقط یکی، و فقط اگر در همین بازه کارِ سیستمیِ
       دیگری روی این گره گرفته نشده؛ پس صفِ شلوغ نه آزمون‌ها را تا ابد گرسنه نگه می‌دارد و نه ده‌ها آزمونِ پشتِ‌هم جلوی کارِ کاربر می‌آیند.
    ۲. «ساکت»: تا SYSTEM_QUIET_S ثانیه پس از پایانِ آخرین کارِ کاربر روی گره کارِ سیستمی داده نمی‌شود (کاربر معمولاً چند کار پشتِ‌هم می‌فرستد).
    راهروی سبک (کارِ بلندی روی گره است) فقط کارهای ارزانِ بی‌کارت را می‌گیرد؛ آن‌ها مزاحمتی ندارند و این قاعده‌ها برایشان نیست."""
    from datetime import timedelta as _td

    from . import services as SV
    from .models import ComputeJob as J

    if not system:
        return [], []
    now = now or timezone.now()
    if lane == "light":
        return [], list(system)
    aged: list = []
    aged_cut = now - _td(seconds=SV.SYSTEM_AGING_S)
    if not J.objects.filter(SV.system_origin_q(), node=node, claimed_at__gte=aged_cut).exists():
        old = [j for j in system if _since(j, now) <= aged_cut]
        if old:
            aged = [min(old, key=lambda j: _since(j, now))]
    rest = [j for j in system if j not in aged]
    quiet_cut = now - _td(seconds=SV.SYSTEM_QUIET_S)
    recent_user = (J.objects.filter(node=node, finished_at__gte=quiet_cut).exclude(SV.system_origin_q())
                   .exclude(kind__in=DOWNLOAD_KINDS).exists())
    if rest and recent_user:
        rest = []
    return aged, rest


def after_claim(auto, job, node=None) -> None:
    """شمارنده‌های نوبت‌دهی را بعد از هر گرفتنِ کار به‌روز می‌کند."""
    if auto is None:
        return
    cls = job_class(job, node)
    auto.short_streak = (auto.short_streak + 1) if cls == "short" else (0 if cls in ("medium", "long") else auto.short_streak)
    auto.last_engine = engine_of(job.kind)
    auto.save(update_fields=["short_streak", "last_engine", "updated_at"])


def light_only(candidates):
    """فقط کارهای سبک (LIGHT_KINDS) را نگه می‌دارد.
    ورودی: candidates؛ خروجی: list.
    برمی‌گرداند: [j for j in candidates if j.kind in LIGHT_KINDS]
    """
    return [j for j in candidates if j.kind in LIGHT_KINDS]


def progress_by_kind(now=None, hours: int = 24) -> dict:
    """{kind: {queued, running, done, failed}} + جمع، برای «پیشرفتِ کلی» ِ پنل (صف، در حال اجرا، تمام‌شده و ناموفقِ ۲۴ ساعتِ اخیر)."""
    from django.db.models import Count

    from .models import ComputeJob as J

    now = now or timezone.now()
    since = now - timedelta(hours=hours)
    rows: dict = {}

    def bump(kind, key, n):
        """شمارنده‌ی کارها به تفکیکِ نوع و وضع را یکی زیاد می‌کند.
        ورودی: kind، key، n.
        """
        r = rows.setdefault(kind, {"queued": 0, "running": 0, "done": 0, "failed": 0, "cancelled": 0})
        r[key] += n

    for kind, n in J.objects.filter(state=J.State.QUEUED).values_list("kind").annotate(n=Count("id")):
        bump(kind, "queued", n)
    for kind, n in J.objects.filter(state__in=[J.State.CLAIMED, J.State.RUNNING]).values_list("kind").annotate(n=Count("id")):
        bump(kind, "running", n)
    for state, key in ((J.State.COMPLETED, "done"), (J.State.FAILED, "failed"), (J.State.CANCELLED, "cancelled")):
        for kind, n in J.objects.filter(state=state, finished_at__gte=since).values_list("kind").annotate(n=Count("id")):
            bump(kind, key, n)
    totals = {k: sum(r[k] for r in rows.values()) for k in ("queued", "running", "done", "failed", "cancelled")}
    try:
        from . import queue as QV

        for kind, r in rows.items():
            r["label"] = QV.kind_label(kind)
    except Exception:  # noqa: BLE001 — بدونِ برچسب هم صفحه کار می‌کند
        pass
    total_all = totals["queued"] + totals["running"] + totals["done"]
    pct = int(round(100.0 * totals["done"] / total_all)) if total_all else 100
    return {"kinds": rows, "totals": totals, "percent": pct, "hours": hours}
