"""«برنامهٔ زمانیِ پردازش»: قاعده‌های زمانیِ کارهای سنگینِ سرورِ پردازش (همین الان، امشب، فردا شب، تاریخ و ساعتِ مشخص،
هر شب بین دو ساعت، فقط وقتی سرورِ پردازش بیکار است، و برای دانلودها «فقط دستی»).

جایگزینِ ایدهٔ «امشبِ ثابت» (صفحهٔ یک‌شبهٔ «امشب: روشن کردنِ سرورِ پردازش»): به‌جای یک شبِ مشخص برای یک مالکِ مشخص، هر فروشگاه
(و پیش‌فرضِ سراسری) برای هر «دستهٔ کار» (دانلود، رندر، متنِ هوشمند، صدا، ویدیو) یک قاعده دارد؛ همه به وقتِ تهران.

اجزا:
  * `CATEGORIES` / `MODES` — فهرستِ دسته‌ها و حالت‌ها (با برچسبِ فارسی)؛ `category_of(kind)` نوعِ کار را به دسته می‌رساند؛
  * `evaluate(rule, now)` — تابعِ خالص: قاعده + لحظه ⇒ `Decision` (باز/منتظر/بیکار/دستی، لحظهٔ بازشدن، متنِ فارسی)؛
  * `effective(store_id, category)` — قاعدهٔ مؤثر: ردیفِ فروشگاه ⇒ ردیفِ پیش‌فرض ⇒ (دانلود) تنظیمِ قدیمیِ ComputeSettings ⇒ پیش‌فرضِ
    داخلی (دانلود «فقط دستی»، بقیه «همین الان»)؛
  * `save_rule` / `delete_rule` / `preview` / `release` / `report` — پشتِ API ِ `views_rules.py`؛
  * `gate` — فیلترهای `claim()` (کارِ دسته‌ی بسته به سرور داده نمی‌شود؛ «فقط وقتی بیکار» فقط به گرهٔ بیکار)؛
  * `agent_block` / `auto_models_paused` — آنچه به عاملِ گره گفته می‌شود (heartbeat).

کارهای سیستمی (آزمونِ خودکار، origin ِ system) و کارهایی که کاربر صریحاً «همین الان» یا ساعت داده (`released_at`) از قاعده‌ها
معاف‌اند. هیچ نامِ ماشین یا فروشگاهِ خاصی این‌جا نیست.
"""
# ── نقشهٔ فایل ──
# اجزای اصلی: CATEGORIES، MODES، Decision، RuleView، RuleError، category_of، night_instance، evaluate، effective،
# save_rule، delete_rule، preview، release، report، gate، agent_block، schedule_for
# وابسته به: compute.models، compute.models_rules، compute.schedule، compute.services
# توسط: compute.services (claim)، compute.schedule، compute.queue، compute.views_rules، compute.api، compute.readiness
# آزمون‌ها: compute.tests_rules
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone

from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from . import schedule as SCH
from . import services as SV
from .models import ComputeJob
from .models_rules import ProcessingRule

# ───────────────────────────── فهرستِ دسته‌ها و حالت‌ها

MODES = ("now", "tonight", "tomorrow_night", "at", "nightly", "idle", "manual")
MODE_LABELS = {
    "now": "همین الان",
    "tonight": "امشب",
    "tomorrow_night": "فردا شب",
    "at": "تاریخ و ساعتِ مشخص",
    "nightly": "هر شب",
    "idle": "فقط وقتی سرورِ پردازش بیکار است",
    "manual": "فقط دستی",
}
MODE_HELP = {
    "now": "بدونِ محدودیت: هر وقت سرورِ پردازش روشن باشد کارها همان لحظه اجرا می‌شوند.",
    "tonight": "کارها تا شبِ امشب در صف می‌مانند و در همان شب اجرا می‌شوند.",
    "tomorrow_night": "کارها تا فردا شب در صف می‌مانند و در همان شب اجرا می‌شوند.",
    "at": "کارها تا تاریخ و ساعتی که می‌گویید در صف می‌مانند؛ بعد از آن آزادند.",
    "nightly": "هر شب فقط بین دو ساعتِ مشخص؛ بیرونِ آن ساعت‌ها کارها در صف می‌مانند.",
    "idle": "فقط وقتی سرورِ پردازش کارِ دیگری ندارد؛ اگر مشغول باشد این کارها پشتِ کارهای دیگر می‌مانند.",
    "manual": "هیچ دانلودی خودکار شروع نمی‌شود؛ هر دانلودی که خودتان با دکمه بزنید همان لحظه شروع می‌شود.",
}
#: وقتی شبِ مشخص‌شده («امشب/فردا شب») تمام شد چه شود
AFTER_LABELS = {"nightly": "هر شب (همین ساعت‌ها)", "now": "همین الان (بدونِ محدودیت)", "manual": "فقط دستی"}

_NIGHT = ("23:00", "07:00")
CATEGORIES: dict[str, dict] = {
    "download": {
        "label": "دانلودِ مدل‌ها و بسته‌ها", "hint": "مدل‌های هوش مصنوعی و بسته‌های تصویر، ویدیو و صدا (چند گیگابایت؛ اینترنتِ سرورِ پردازش را پر می‌کنند).",
        "kinds": ["ollama.pull", "node.models"], "night": ("02:00", "07:00"), "default_mode": "manual", "modes": list(MODES),
    },
    "render": {
        "label": "تصویر و رندر", "hint": "ساختِ تصویر، ویرایشِ عکس، موشن، شخصیتِ برند، سه‌بعدی و چندزاویه.",
        "kinds": ["comfy.*", "photo.*", "brandchar.*", "motion.*", "up3d.*", "multiangle.*", "product3d.build"], "night": _NIGHT, "default_mode": "now",
        "modes": [m for m in MODES if m != "manual"],
    },
    "ai_text": {
        "label": "متنِ هوشمند", "hint": "نوشتنِ متن، گفتگو و تحلیلِ تصویر با مدل‌های هوش مصنوعی (از جمله پولیشِ شبانهٔ متن‌ها).",
        "kinds": ["ollama.chat", "ollama.generate", "ollama.vision"], "night": _NIGHT, "default_mode": "now",
        "modes": [m for m in MODES if m != "manual"],
    },
    "voice": {
        "label": "صدا و گفتار", "hint": "تبدیلِ متن به گفتار، تبدیلِ گفتار به متن، کلونِ صدا، موسیقی و افکت.",
        "kinds": ["voice.*", "asr.*", "pron.*"], "night": _NIGHT, "default_mode": "now",
        "modes": [m for m in MODES if m != "manual"],
    },
    "video": {
        "label": "ویدیو و تدوین", "hint": "رندرِ نهاییِ ویدیو، تدوین، ردیابی و حذفِ پس‌زمینهٔ ویدیو.",
        "kinds": ["video.*", "edit.*"], "night": _NIGHT, "default_mode": "now",
        "modes": [m for m in MODES if m != "manual"],
    },
}
ORDER = list(CATEGORIES)

#: پیشوند/نامِ دقیقِ نوعِ کار ⇐ دسته (نوع‌هایی که اینجا نیستند هرگز به قاعده بسته نمی‌شوند: آزمون، به‌روزرسانی، اتصال، …)
_EXACT = {"ollama.pull": "download", "node.models": "download"}
_PREFIX = (("ollama.", "ai_text"), ("voice.", "voice"), ("asr.", "voice"), ("pron.", "voice"), ("video.", "video"), ("edit.", "video"),
           ("comfy.", "render"), ("photo.", "render"), ("brandchar.", "render"), ("motion.", "render"), ("up3d.", "render"),
           ("multiangle.", "render"), ("product3d.build", "render"))
_TTL_S = 3.0
_cache: dict = {"at": 0.0, "rows": None}


class RuleError(ValidationError):
    """ورودیِ نامعتبرِ قاعده؛ پیامِ فارسیِ آمادهٔ نمایش (به‌صورتِ ۴۰۰ برمی‌گردد)."""


def category_of(kind: str) -> str | None:
    """دستهٔ یک نوعِ کار (download/render/ai_text/voice/video) یا None برای کارهای بیرون از قاعده‌ها.
    ورودی: kind؛ خروجی: str | None.
    """
    kind = kind or ""
    if kind in _EXACT:
        return _EXACT[kind]
    for prefix, cat in _PREFIX:
        if kind.startswith(prefix):
            return cat
    return None


def kind_q(category: str) -> Q:
    """شرطِ پایگاه‌داده برای «کارهایی که در این دسته‌اند» (روی ستونِ kind).
    ورودی: category؛ خروجی: Q.
    """
    if category == "download":
        return Q(kind__in=list(_EXACT))
    prefixes = [p for p, cat in _PREFIX if cat == category]
    if not prefixes:
        return Q(pk__in=[])
    q = Q(kind__startswith=prefixes[0])
    for prefix in prefixes[1:]:
        q |= Q(kind__startswith=prefix)
    if category == "ai_text":
        q &= ~Q(kind="ollama.pull")
    return q


# ───────────────────────────── نمای قاعده + تصمیم

@dataclass
class RuleView:
    """نمای ساده و بی‌دیتابیسِ یک قاعده (برای ارزیابیِ خالص و آزمون): ردیفِ دیتابیس یا پیش‌فرضِ داخلی."""
    category: str
    mode: str = "now"
    night_start: str = "23:00"
    night_end: str = "07:00"
    run_at: datetime | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    after: str = "nightly"
    source: str = "builtin"          # store | default | legacy | builtin
    store_id: int | None = None
    updated_by: str = ""
    updated_at: datetime | None = None

    @property
    def window(self) -> str:
        """«۲۳:۰۰-۰۷:۰۰» از تعریفِ شبِ این قاعده؛ نامعتبر ⇒ «»."""
        w = f"{self.night_start}-{self.night_end}"
        return w if SV.parse_window(w) else ""


@dataclass
class Decision:
    """نتیجهٔ ارزیابیِ یک قاعده در یک لحظه.

    state: open (اجازه هست) | waiting (منتظرِ زمان) | idle (فقط وقتی بیکار) | manual (فقط دستی)
    open: از نظرِ زمان اجازهٔ اجرا هست؟ (برای idle و manual هم True است؛ شرطشان جای دیگری سنجیده می‌شود)
    """
    state: str
    open: bool
    mode: str
    text: str
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    window: str = ""
    needs_idle: bool = False
    manual: bool = False
    expired: bool = False
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        """به‌شکلِ dict برای JSON (زمان‌ها ISO)."""
        return {"state": self.state, "open": self.open, "mode": self.mode, "text": self.text,
                "opens_at": self.opens_at.isoformat() if self.opens_at else None,
                "closes_at": self.closes_at.isoformat() if self.closes_at else None,
                "window": self.window, "needs_idle": self.needs_idle, "manual": self.manual, "expired": self.expired}


def builtin(category: str) -> RuleView:
    """پیش‌فرضِ داخلیِ یک دسته: دانلود «فقط دستی»، بقیه «همین الان»؛ شبِ پیش‌فرضِ همان دسته."""
    spec = CATEGORIES[category]
    return RuleView(category=category, mode=spec["default_mode"], night_start=spec["night"][0], night_end=spec["night"][1])


def view_of(row: ProcessingRule, source: str) -> RuleView:
    """ردیفِ دیتابیس ⇒ RuleView؛ حالتِ ناشناخته ⇒ پیش‌فرضِ داخلیِ همان دسته (قاعدهٔ خراب هرگز کار را نمی‌بندد)."""
    if row.category not in CATEGORIES:
        return builtin("render")
    base = builtin(row.category)
    if row.mode not in CATEGORIES[row.category]["modes"]:
        return base
    return RuleView(category=row.category, mode=row.mode, night_start=row.night_start or base.night_start,
                    night_end=row.night_end or base.night_end, run_at=row.run_at, starts_at=row.starts_at, ends_at=row.ends_at,
                    after=row.after or "nightly", source=source, store_id=row.store_id, updated_by=row.updated_by,
                    updated_at=row.updated_at)


# ───────────────────────────── زمان‌های تهران

def _hhmm(moment: datetime) -> str:
    """ساعتِ دیواریِ تهران به‌شکلِ «۰۲:۰۰» با رقمِ فارسی."""
    t = SV.tehran_now(moment)
    return SCH.fa(f"{t.hour:02d}:{t.minute:02d}")


def _span(a: datetime, b: datetime) -> str:
    """بازه‌ای مثل «۰۲:۰۰ تا ۰۷:۰۰» (ساعتِ تهران)."""
    return f"{_hhmm(a)} تا {_hhmm(b)}"


def _in(delta_s: float) -> str:
    """«۳ ساعت و ۱۰ دقیقهٔ دیگر» / «۲۵ دقیقهٔ دیگر» از یک اختلافِ ثانیه‌ای."""
    minutes = max(1, int(round(delta_s / 60)))
    h, m = divmod(minutes, 60)
    if h and m:
        return f"{SCH.fa(h)} ساعت و {SCH.fa(m)} دقیقهٔ دیگر"
    if h:
        return f"{SCH.fa(h)} ساعتِ دیگر"
    return f"{SCH.fa(m)} دقیقهٔ دیگر"


def night_instance(night_start: str, night_end: str, now: datetime | None = None, skip: int = 0):
    """«شب»ِ شماره‌ی skip (۰ = شبی که الان در جریان است یا نزدیک‌ترین شبِ پیشِ رو؛ ۱ = بعدی) ⇒ (شروع، پایان) به UTC.

    شب از ساعتِ `night_start` تا `night_end` به وقتِ تهران است و می‌تواند از نیمه‌شب رد شود (۲۳:۰۰ تا ۰۷:۰۰). «اولین شبی که پایانش
    از الان دیرتر است» انتخاب می‌شود؛ پس اگر الان وسطِ شب هستیم همان شب «امشب» است. نامعتبر (شروع = پایان) ⇒ None.
    """
    now = now or timezone.now()
    parsed = SV.parse_window(f"{night_start}-{night_end}")
    if not parsed:
        return None
    start_min, end_min = parsed
    duration = timedelta(minutes=(end_min - start_min) % 1440)
    t = SV.tehran_now(now)
    day0 = t.replace(hour=0, minute=0, second=0, microsecond=0)
    found = []
    for d in range(-1, 5):
        start = day0 + timedelta(days=d, minutes=start_min) - SV.TEHRAN_OFFSET
        end = start + duration
        if end > now:
            found.append((start, end))
    return found[skip] if 0 <= skip < len(found) else None


def _norm_clock(text) -> str | None:
    """«۲:۳۰» / «02:30» / «۰۲:۳۰» ⇒ «02:30»؛ نامعتبر ⇒ None."""
    s = SCH._ascii(text)
    try:
        h, m = s.split(":")
        h, m = int(h), int(m)
    except (ValueError, AttributeError):
        return None
    return f"{h:02d}:{m:02d}" if 0 <= h < 24 and 0 <= m < 60 else None


# ───────────────────────────── ارزیابیِ یک قاعده

def evaluate(rule: RuleView, now: datetime | None = None, _fallback: bool = False) -> Decision:
    """قاعده را در لحظهٔ now ارزیابی می‌کند (تابعِ خالص؛ به دیتابیس نمی‌رود).

    ⇒ Decision: آیا الان اجازهٔ اجرا هست، کِی باز/بسته می‌شود و یک جملهٔ فارسی که «چه می‌شود». شبِ مشخص‌شده («امشب/فردا شب») که تمام
    شده به `rule.after` برمی‌گردد (و `expired=True` می‌گیرد).
    """
    now = now or timezone.now()
    mode = rule.mode
    window = rule.window
    night = f"{_hhmm_text(rule.night_start)} تا {_hhmm_text(rule.night_end)}"
    if mode == "now":
        return Decision("open", True, "now", "بدونِ محدودیت — هر وقت سرورِ پردازش روشن باشد، کارها همان لحظه اجرا می‌شوند.")
    if mode == "manual":
        return Decision("manual", True, "manual", "فقط دستی — هیچ دانلودی خودکار شروع نمی‌شود؛ هر دانلودی که خودتان با دکمه بزنید همان لحظه شروع می‌شود.",
                        manual=True)
    if mode == "idle":
        return Decision("idle", True, "idle", "فقط وقتی سرورِ پردازش بیکار است — اگر کارِ دیگری در جریان باشد، این کارها پشتِ آن می‌مانند.",
                        needs_idle=True)
    if mode == "at":
        at = rule.run_at
        if at is None or at <= now:
            return Decision("open", True, "at", "زمانِ تعیین‌شده رسیده — از این به بعد کارها بدونِ محدودیت اجرا می‌شوند.")
        return Decision("waiting", False, "at", f"کارها تا {SCH.clock_text(at, now)} (به وقتِ تهران) در صف می‌مانند و بعد از آن خودکار اجرا می‌شوند.",
                        opens_at=at)
    if mode == "nightly":
        inst = night_instance(rule.night_start, rule.night_end, now, 0)
        if inst is None:
            return Decision("open", True, "nightly", "ساعتِ شب درست نیست؛ فعلاً بدونِ محدودیت اجرا می‌شود.")
        start, end = inst
        if start <= now < end:
            return Decision("open", True, "nightly", f"هر شب بین {night} — الان باز است؛ تا ساعتِ {_hhmm(end)} ({_in((end - now).total_seconds())}) اجرا می‌شود.",
                            closes_at=end, window=window)
        return Decision("waiting", False, "nightly", f"هر شب بین {night} — شبِ بعدی: {SCH.clock_text(start, now)}؛ تا آن موقع کارها در صف می‌مانند.",
                        opens_at=start, closes_at=end, window=window)
    if mode in ("tonight", "tomorrow_night"):
        start, end = rule.starts_at, rule.ends_at
        if not (start and end):
            inst = night_instance(rule.night_start, rule.night_end, now, 0 if mode == "tonight" else 1)
            if inst is None:
                return Decision("open", True, mode, "ساعتِ شب درست نیست؛ فعلاً بدونِ محدودیت اجرا می‌شود.")
            start, end = inst
        label = "امشب" if mode == "tonight" else "فردا شب"
        if now < start:
            return Decision("waiting", False, mode, f"{label} — {_night_from(mode, start, now)} تا ساعتِ {_hhmm(end)}؛ تا آن موقع کارها در صف می‌مانند.",
                            opens_at=start, closes_at=end, window=window)
        if now < end:
            return Decision("open", True, mode, f"{label} — الان باز است؛ تا ساعتِ {_hhmm(end)} ({_in((end - now).total_seconds())}) اجرا می‌شود.",
                            closes_at=end, window=window)
        # شبِ مشخص‌شده تمام شد ⇒ طبقِ «پس از آن»
        after = rule.after if rule.after in ("nightly", "now", "manual") else "nightly"
        if after == "manual" and rule.category != "download":
            after = "now"
        fb = RuleView(category=rule.category, mode=after, night_start=rule.night_start, night_end=rule.night_end, after="now",
                      source=rule.source, store_id=rule.store_id)
        d = evaluate(fb, now, True)
        d.expired = True
        d.text = f"برنامهٔ «{label}» تمام شد؛ حالا: {d.text}"
        return d
    return Decision("open", True, "now", "بدونِ محدودیت.")


def _night_from(mode: str, start: datetime, now: datetime) -> str:
    """«از امروز ۲۳:۰۰» / «از فردا ۲۳:۰۰» — شروعِ شبِ مشخص‌شده برای جمله‌ی «امشب/فردا شب».

    فقط یک حالتِ خاص فرق دارد: درست بعد از نیمه‌شب (ساعتِ ۰۰:۰۰ تا پایانِ شبِ در جریان) شبِ بعدی در تقویم «امروز» است، ولی کاربر آن را «فردا شب» می‌نامد؛
    «فردا شب — از امروز ۲۳:۰۰» خواننده را گیج می‌کرد. آن‌جا می‌نویسیم «از ساعتِ ۲۳:۰۰ همین امروز (بعد از نیمه‌شب، «فردا شب» یعنی شبِ پیشِ رو)».
    ورودی: mode (tonight|tomorrow_night)، start (شروعِ شب، UTC)، now؛ خروجی: str.
    """
    same_day = SV.tehran_now(start).date() == SV.tehran_now(now).date()
    if mode == "tomorrow_night" and same_day:
        return f"از ساعتِ {_hhmm(start)} همین امروز (چون هنوز بعد از نیمه‌شب است، «فردا شب» یعنی شبِ پیشِ رو)"
    return f"از {SCH.clock_text(start, now)}"


def _hhmm_text(clock: str) -> str:
    """«02:00» ⇒ «۰۲:۰۰» برای نمایش."""
    return SCH.fa(clock)


# ───────────────────────────── خواندنِ قاعده‌ها از دیتابیس

def clear_cache() -> None:
    """حافظهٔ کوتاه‌مدتِ قاعده‌ها را پاک می‌کند (با هر ذخیره/حذفِ قاعده خودکار صدا زده می‌شود)."""
    _cache["at"], _cache["rows"] = 0.0, None


def load_rows(fresh: bool = False) -> list:
    """همهٔ ردیف‌های ProcessingRule (حداکثر ۳ ثانیه در حافظه می‌ماند؛ fresh=True همیشه از دیتابیس می‌خواند)."""
    if not fresh and _cache["rows"] is not None and time.monotonic() - _cache["at"] < _TTL_S:
        return _cache["rows"]
    rows = list(ProcessingRule.objects.all())
    _cache["rows"], _cache["at"] = rows, time.monotonic()
    return rows


def _legacy_download() -> RuleView:
    """قاعدهٔ پیش‌فرضِ دانلود از تنظیمِ قدیمیِ ComputeSettings (download_mode/window) — برای نصب‌هایی که هنوز ردیفی ندارند."""
    from .models import ComputeSettings

    cfg = ComputeSettings.get()
    base = builtin("download")
    mode = {"now": "now", "window": "nightly", "manual": "manual"}.get(cfg.download_mode, "manual")
    win = SV.parse_window(cfg.download_window or "")
    start, end = (cfg.download_window.split("-") if win else (base.night_start, base.night_end))
    return RuleView(category="download", mode=mode, night_start=start, night_end=end, source="legacy", updated_at=cfg.updated_at)


def effective(store_id: int | None, category: str, rows: list | None = None) -> RuleView:
    """قاعدهٔ مؤثر: ردیفِ همان فروشگاه ⇒ ردیفِ پیش‌فرضِ همان دسته ⇒ (دانلود) تنظیمِ قدیمی ⇒ پیش‌فرضِ داخلی."""
    rows = load_rows() if rows is None else rows
    if store_id:
        for r in rows:
            if r.category == category and r.store_id == store_id:
                return view_of(r, "store")
    for r in rows:
        if r.category == category and r.store_id is None:
            return view_of(r, "default")
    return _legacy_download() if category == "download" else builtin(category)


def decision_for(store_id: int | None, category: str, now: datetime | None = None) -> Decision:
    """تصمیمِ الان برای یک فروشگاه و دسته (قاعدهٔ مؤثر را می‌یابد و ارزیابی می‌کند)."""
    return evaluate(effective(store_id, category), now)


# ───────────────────────────── ثبت و ویرایش

def _parse_run_at(value, now: datetime) -> datetime:
    """«تاریخ و ساعتِ مشخص» ⇒ datetime ِ UTC. ورودی: رشتهٔ ISO («2026-12-06T02:30»؛ بدونِ منطقه = وقتِ تهران) یا datetime.

    زمانِ گذشته (بیش از یک دقیقه پیش) پذیرفته نمی‌شود. نامعتبر ⇒ RuleError.
    """
    if isinstance(value, datetime):
        dt = value
    else:
        text = SCH._ascii(value).replace(" ", "T")
        if not text:
            raise RuleError("تاریخ و ساعت را بنویسید.")
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            raise RuleError("تاریخ و ساعت را مثل ۲۰۲۶-۱۲-۰۶ ۰۲:۳۰ بنویسید.")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_timezone.utc) - SV.TEHRAN_OFFSET        # ساعتِ دیواریِ تهران
    dt = dt.astimezone(dt_timezone.utc)
    if dt < now - timedelta(minutes=1):
        raise RuleError("این زمان گذشته است؛ تاریخ و ساعتی در آینده بنویسید.")
    return dt


def clean(category: str, data: dict, now: datetime | None = None) -> dict:
    """ورودیِ کاربر را اعتبارسنجی و کامل می‌کند ⇒ فیلدهای قابلِ ذخیره؛ خطا ⇒ RuleError (فارسی)."""
    now = now or timezone.now()
    if category not in CATEGORIES:
        raise RuleError("دستهٔ کار شناخته نیست.")
    spec = CATEGORIES[category]
    data = data if isinstance(data, dict) else {}
    mode = SCH._ascii(data.get("mode")).lower()
    if mode not in MODES:
        raise RuleError("زمانِ اجرا را یکی از گزینه‌ها انتخاب کنید.")
    if mode not in spec["modes"]:
        raise RuleError(f"«{MODE_LABELS[mode]}» برای «{spec['label']}» ممکن نیست.")
    base = builtin(category)
    ns = _norm_clock(data.get("night_start") or base.night_start)
    ne = _norm_clock(data.get("night_end") or base.night_end)
    if ns is None or ne is None:
        raise RuleError("ساعتِ شروع و پایانِ شب را مثل ۲۳:۰۰ و ۰۷:۰۰ بنویسید.")
    if ns == ne:
        raise RuleError("ساعتِ شروع و پایانِ شب نباید یکی باشند.")
    after = SCH._ascii(data.get("after") or "nightly").lower()
    allowed_after = ("nightly", "now", "manual") if category == "download" else ("nightly", "now")
    if after not in allowed_after:
        raise RuleError("«بعد از آن» را از گزینه‌ها انتخاب کنید.")
    out = {"mode": mode, "night_start": ns, "night_end": ne, "after": after, "run_at": None, "starts_at": None, "ends_at": None}
    if mode == "at":
        out["run_at"] = _parse_run_at(data.get("run_at"), now)
    elif mode in ("tonight", "tomorrow_night"):
        inst = night_instance(ns, ne, now, 0 if mode == "tonight" else 1)
        out["starts_at"], out["ends_at"] = inst
    return out


def save_rule(category: str, data: dict, store=None, user=None, now: datetime | None = None) -> ProcessingRule:
    """قاعدهٔ یک دسته را (برای یک فروشگاه یا پیش‌فرضِ سراسری) می‌سازد/به‌روز می‌کند. ورودی نامعتبر ⇒ RuleError.

    اثر جانبی: برای پیش‌فرضِ دانلود، تنظیمِ قدیمیِ ComputeSettings (download_mode/window) هم هم‌گام می‌شود تا هر چیزی که هنوز آن را
    می‌خواند یکی بماند.
    """
    now = now or timezone.now()
    fields = clean(category, data, now)
    who = (getattr(user, "get_username", lambda: "")() or "")[:150] if user is not None else ""
    row, _ = ProcessingRule.objects.update_or_create(store=store, category=category, defaults={**fields, "updated_by": who})
    if store is None and category == "download":
        _mirror_legacy(row)
    clear_cache()
    return row


def delete_rule(category: str, store=None) -> bool:
    """بازنویسیِ فروشگاه را برمی‌دارد (به پیش‌فرض برمی‌گردد) یا پیش‌فرضِ سراسری را به پیش‌فرضِ داخلی برمی‌گرداند. ⇒ آیا چیزی بود؟"""
    n, _ = ProcessingRule.objects.filter(store=store, category=category).delete()
    if store is None and category == "download":
        from .models import ComputeSettings

        cfg = ComputeSettings.get()
        cfg.download_mode = "manual"
        cfg.save(update_fields=["download_mode", "updated_at"])
    clear_cache()
    return bool(n)


def _mirror_legacy(row: ProcessingRule) -> None:
    """پیش‌فرضِ دانلود را در ComputeSettings (download_mode/download_window) هم می‌نویسد (هم‌گام‌ماندنِ خواننده‌های قدیمی)."""
    from .models import ComputeSettings

    cfg = ComputeSettings.get()
    cfg.download_mode = {"now": "now", "manual": "manual"}.get(row.mode, "window")
    if SV.parse_window(f"{row.night_start}-{row.night_end}"):
        cfg.download_window = f"{row.night_start}-{row.night_end}"
    cfg.save(update_fields=["download_mode", "download_window", "updated_at"])


def apply_legacy_download(cfg) -> None:
    """وقتی تنظیمِ قدیمیِ «زمانِ دانلودها» (POST /compute/settings/) عوض شد، اگر پیش‌فرضِ دانلود ردیف دارد همان را هم به‌روز می‌کند."""
    row = ProcessingRule.objects.filter(store__isnull=True, category="download").first()
    if row is None:
        return
    row.mode = {"now": "now", "manual": "manual"}.get(cfg.download_mode, "nightly")
    if SV.parse_window(cfg.download_window or ""):
        row.night_start, row.night_end = cfg.download_window.split("-")
    row.starts_at = row.ends_at = row.run_at = None
    row.updated_by = "settings"
    row.save()


def preview(category: str, data: dict, now: datetime | None = None) -> dict:
    """«اگر ذخیره کنید چه می‌شود؟» — بدونِ نوشتن در دیتابیس ⇒ {rule, decision}؛ ورودی نامعتبر ⇒ RuleError."""
    now = now or timezone.now()
    fields = clean(category, data, now)
    rv = RuleView(category=category, **fields)
    return {"rule": _rule_json(rv), "decision": evaluate(rv, now).as_dict()}


# ───────────────────────────── نگهبانِ گرفتنِ کار (claim)

def _released_q(now: datetime) -> Q:
    """کارهایی که از قاعده‌ها آزاد شده‌اند (کاربر «الان» یا ساعتِ مشخص داده، یا دکمهٔ «الان اجرا کن» را زده)."""
    return Q(released_at__isnull=False, released_at__lte=now)


def _closed_and_idle(now: datetime, rows: list | None = None) -> tuple[Q | None, Q | None]:
    """(شرطِ کارهای «بسته به زمان»، شرطِ کارهای «فقط وقتی بیکار») روی ComputeJob؛ قاعدهٔ فروشگاه بر پیش‌فرض می‌چربد."""
    rows = load_rows() if rows is None else rows
    closed: Q | None = None
    idle: Q | None = None
    for cat in ORDER:
        by_store = {r.store_id: r for r in rows if r.category == cat and r.store_id}
        default = effective(None, cat, rows)
        scopes = [(evaluate(default, now), (Q(store__isnull=True) | ~Q(store_id__in=list(by_store))) if by_store else Q())]
        scopes += [(evaluate(view_of(r, "store"), now), Q(store_id=sid)) for sid, r in by_store.items()]
        for decision, store_cond in scopes:
            cond = kind_q(cat) & store_cond
            if not decision.open:
                closed = cond if closed is None else (closed | cond)
            elif decision.needs_idle:
                idle = cond if idle is None else (idle | cond)
    return closed, idle


def node_busy(node) -> bool:
    """گره الان کارِ «واقعی» دارد؟ (دانلود و کارهای سبک مزاحم نیستند؛ «فقط وقتی بیکار» با همین سنجیده می‌شود)."""
    from . import sched

    return (ComputeJob.objects.filter(node=node, state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING])
            .exclude(kind__in=list(sched.DOWNLOAD_KINDS) + list(sched.LIGHT_KINDS)).exists())


def gate(qs, node, now: datetime | None = None):
    """فیلترِ `claim()`: کارهای دسته‌ایی که قاعده‌شان الان بسته است (و آزاد نشده‌اند) و کارهای «فقط وقتی بیکار» (اگر گره مشغول است) کنار می‌روند.

    کارهای سیستمی (آزمونِ خودکار) و کارهای بیرون از دسته‌ها معاف‌اند. ⇒ (queryset، مجموعهٔ شناسهٔ کارهای «بیکار» برای پشتِ صف بردن).
    """
    now = now or timezone.now()
    rows = load_rows(fresh=True)
    closed, idle = _closed_and_idle(now, rows)
    exempt = _released_q(now) | SV.system_origin_q()
    if closed is not None:
        qs = qs.filter(~closed | exempt)
    idle_ids: set = set()
    if idle is not None:
        if node_busy(node):
            qs = qs.filter(~idle | exempt)
        else:
            idle_ids = set(qs.filter(idle).exclude(exempt).values_list("pk", flat=True))
    return qs, idle_ids


def hold_reason(job, now: datetime | None = None, rows: list | None = None):
    """اگر کارِ منتظر را قاعدهٔ زمانی نگه داشته ⇒ (کلید، متنِ فارسی)، وگرنه None (برای ستونِ «چرا منتظر است» در صفِ پردازش)."""
    if job.state != ComputeJob.State.QUEUED or SV.is_system_origin(job.origin):
        return None
    cat = category_of(job.kind)
    if cat is None:
        return None
    now = now or timezone.now()
    if job.released_at and job.released_at <= now:
        return None
    d = evaluate(effective(job.store_id, cat, rows), now)
    if d.open:
        return None
    return "rule", f"منتظرِ برنامهٔ زمانیِ پردازش — {d.text}"


# ───────────────────────────── کارهای منتظرِ قاعده + آزادسازی

def _held_qs(category: str, store_id: int | None, now: datetime):
    """کارهای منتظری که الان قاعدهٔ «بسته» نگهشان داشته (برای شمارش و «الان اجرا کن»)."""
    closed, _idle = _closed_and_idle(now, load_rows(fresh=True))
    qs = ComputeJob.objects.filter(state=ComputeJob.State.QUEUED, released_at__isnull=True).filter(kind_q(category))
    if store_id:
        qs = qs.filter(store_id=store_id)
    if closed is None:
        return qs.none()
    return qs.filter(closed).exclude(SV.system_origin_q())


def release(category: str, store_id: int | None = None, now: datetime | None = None) -> int:
    """«الان اجرا کن»: کارهای منتظرِ قاعدهٔ این دسته را از قاعده آزاد می‌کند (فقط خودِ آن کارها؛ قاعده عوض نمی‌شود). ⇒ تعدادِ کارهای آزادشده."""
    now = now or timezone.now()
    if category not in CATEGORIES:
        raise RuleError("دستهٔ کار شناخته نیست.")
    return _held_qs(category, store_id, now).update(released_at=now)


def stamp_explicit(job, when) -> None:
    """کارِ دانلودی که کاربر صریحاً «الان» یا «در ساعتِ …» یا «در بازه» خواسته از قاعده‌ها آزاد می‌شود (انتخابِ خودش مقدم است).

    `when` همان ورودیِ `schedule.schedule_from_when` است؛ «طبقِ تنظیم» (default) کار را دوباره زیرِ قاعده‌ها می‌برد.
    """
    mode, _t, _w = SCH._read(when)
    if mode in ("now", "at", "window"):
        ComputeJob.objects.filter(pk=job.pk, released_at__isnull=True).update(released_at=timezone.now())
    elif mode == "default":
        ComputeJob.objects.filter(pk=job.pk, released_at__isnull=False).update(released_at=None)


# ───────────────────────────── برای زمان‌بندیِ هنگامِ ثبتِ کار و برای عامل

def schedule_for(category: str, store_id: int | None = None, now: datetime | None = None) -> dict:
    """{"not_before": datetime|None, "window": str}: همان چیزی که هنگامِ ثبتِ کار روی ComputeJob گذاشته می‌شود (برای «طبقِ قاعده»).

    «امشب/فردا شب» ⇒ شروعِ آن شب + بازهٔ شب (تا عامل وسطِ دانلود هم از شب بیرون نزند)؛ «هر شب» ⇒ بازه؛ «تاریخ» ⇒ شروع؛ بقیه ⇒ آزاد.
    گرفتنِ کار را `gate()` در سمتِ سرور هم نگه می‌دارد؛ این مقدارها برای نمایش و برای عاملِ گره‌اند.
    """
    now = now or timezone.now()
    rv = effective(store_id, category)
    d = evaluate(rv, now)
    not_before = d.opens_at if (d.mode in ("tonight", "tomorrow_night", "at") and d.state == "waiting" and d.opens_at and d.opens_at > now) else None
    window = rv.window if d.mode in ("nightly", "tonight", "tomorrow_night") else ""
    return {"not_before": not_before, "window": window}


def agent_block(now: datetime | None = None) -> dict:
    """بلوکِ «downloads» که با هر heartbeat به عاملِ گره می‌رود، از قاعدهٔ پیش‌فرضِ دانلود.

    سازگاری: عاملِ قدیمی فقط mode=now|window و window را می‌فهمد؛ برای «بسته/دستی» پنجرهٔ یک‌دقیقه‌ایِ `NEVER_WINDOW` فرستاده می‌شود تا
    چیزی خودکار شروع نشود. عاملِ جدید `allowed` و `manual` را می‌خواند و پنجرهٔ ساختگی را نادیده می‌گیرد.
    """
    now = now or timezone.now()
    rv = effective(None, "download")
    d = evaluate(rv, now)
    block = {"rule": d.mode, "manual": d.manual, "allowed": True, "next_open": d.opens_at.isoformat() if d.opens_at else None}
    if d.manual:
        block.update(mode="window", window=SCH.NEVER_WINDOW, allowed=False)
    elif d.mode == "nightly":
        block.update(mode="window", window=rv.window or SCH.DEFAULT_WINDOW)        # «هر شب»: خودِ عامل ساعت را نگه می‌دارد (حتی بی‌سایت)
    elif d.state == "waiting":
        block.update(mode="window", window=SCH.NEVER_WINDOW, allowed=False)
    elif d.closes_at is not None:
        block.update(mode="window", window=rv.window or SCH.DEFAULT_WINDOW)        # وسطِ «امشب»: عامل تا پایانِ شب
    else:
        block.update(mode="now", window=rv.window or SCH.DEFAULT_WINDOW)
    return block


def auto_models_paused(now: datetime | None = None) -> bool:
    """آیا دانلودِ خودکارِ مدل‌ها (که خودِ عامل شروع می‌کند) الان نباید شروع شود؟ (دستی یا منتظرِ زمان)."""
    d = decision_for(None, "download", now)
    return d.manual or (d.state == "waiting" and d.mode != "nightly")          # «هر شب» را خودِ عامل با ساعتِ شب نگه می‌دارد


# ───────────────────────────── گزارشِ صفحهٔ «برنامهٔ زمانیِ پردازش»

def _rule_json(rv: RuleView) -> dict:
    """RuleView ⇒ dict برای JSON."""
    return {"mode": rv.mode, "night_start": rv.night_start, "night_end": rv.night_end,
            "run_at": rv.run_at.isoformat() if rv.run_at else None,
            "starts_at": rv.starts_at.isoformat() if rv.starts_at else None, "ends_at": rv.ends_at.isoformat() if rv.ends_at else None,
            "after": rv.after, "source": rv.source, "store_id": rv.store_id, "updated_by": rv.updated_by,
            "updated_at": rv.updated_at.isoformat() if rv.updated_at else None}


def report(store_id: int | None = None, now: datetime | None = None) -> dict:
    """سندِ کاملِ صفحهٔ «برنامهٔ زمانیِ پردازش» برای یک دامنه (store_id خالی = پیش‌فرضِ سراسری).

    برای هر دسته: قاعدهٔ مؤثر (و از کجا آمده)، تصمیمِ الان («چه می‌شود و کِی»)، شمارِ کارهای منتظر/درحال‌اجرا، و فهرستِ «بعدی‌ها».
    """
    from .models import ComputeNode

    now = now or timezone.now()
    rows = load_rows(fresh=True)
    cats = []
    upcoming = []
    for cat in ORDER:
        spec = CATEGORIES[cat]
        rv = effective(store_id, cat, rows)
        d = evaluate(rv, now)
        scope = ComputeJob.objects.filter(store_id=store_id) if store_id else ComputeJob.objects.all()
        scope = scope.filter(kind_q(cat))
        queued = scope.filter(state=ComputeJob.State.QUEUED).exclude(SV.system_origin_q()).count()
        running = scope.filter(state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING]).count()
        held = _held_qs(cat, store_id, now).count()
        cats.append({"key": cat, "label": spec["label"], "hint": spec["hint"], "kinds": spec["kinds"],
                     "modes": spec["modes"], "default_night": list(spec["night"]), "rule": _rule_json(rv), "decision": d.as_dict(),
                     "queued": queued, "held": held, "running": running})
        if d.opens_at and not d.open:
            upcoming.append({"category": cat, "label": spec["label"], "opens_at": d.opens_at.isoformat(), "text": d.text})
    upcoming.sort(key=lambda x: x["opens_at"])
    nodes = [{"id": n.pk, "name": n.name, "online": n.online, "agent": (n.capabilities or {}).get("agent"),
              "last_seen": n.last_seen.isoformat() if n.last_seen else None} for n in ComputeNode.objects.filter(enabled=True).order_by("name")]
    return {"scope": {"store_id": store_id}, "now": now.isoformat(), "now_text": SCH.clock_text(now, now), "categories": cats,
            "upcoming": upcoming,
            "modes": [{"key": m, "label": MODE_LABELS[m], "help": MODE_HELP[m]} for m in MODES],
            "after_labels": AFTER_LABELS, "nodes": nodes}
