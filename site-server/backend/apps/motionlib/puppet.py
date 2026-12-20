"""ژستِ دوبعدیِ عروسک (ماسکوت / شخصیتِ برند) از یک حرکتِ کتابخانه: «lib:<slug>@<ثانیه>».

موتورِ ماسکوت و شخصیتِ برند ژست را با نام می‌پذیرد (``stage.pose_of / pose_tuples``)؛ با این ماژول نامی به شکلِ
``lib:nm_wave_hello@0.9`` هم معتبر است و همان قالبِ ژست (زاویهٔ ساعت‌گردِ هر قطعه + dx/dy) را از داده‌ی واقعیِ حرکت می‌دهد؛
پس هر لحظه از هر حرکتِ کتابخانه (راه‌رفتن، سلام، اشاره…) یک ژستِ طبیعی برای تصویر و ویدیو است، نه دو ژستِ دستی با میان‌یابی.
فقط کلیپ‌های «کتابخانه» (visibility=global و آماده) برای موتورِ برند مجازند (مالِ خصوصیِ فروشگاه‌ها هرگز از اینجا نشت نمی‌کند).

نمادهای اصلی: REF_RE، parse_ref()، valid_ref()، pose_for_ref()، keyframes_for()، clear_cache()،
peak_time()، natural_options()، label_for_ref() (ژست‌های «طبیعی» برای انتخابگرِ ژستِ ماسکوت و شخصیتِ برند).
"""
from __future__ import annotations

import re
from functools import lru_cache

from django.db.models import Max

from . import core, storage
from .models import MotionClip

REF_RE = re.compile(r"^lib:([a-z0-9][a-z0-9_\-]{1,78})(?:@(\d{1,3}(?:\.\d{1,3})?))?$")
MAX_CACHE = 64


def parse_ref(ref) -> tuple[str, float] | None:
    """«lib:<slug>@<t>» ⇒ (slug، t) یا None. t پیش‌فرض ۰."""
    m = REF_RE.match(ref) if isinstance(ref, str) else None
    return (m.group(1), float(m.group(2) or 0.0)) if m else None


@lru_cache(maxsize=MAX_CACHE)
def _arrays(slug: str, mtime: int):
    """(rot، root، fps، loop) کلیپِ کتابخانه (کَش با مهرِ زمانِ فایل) یا None."""
    c = MotionClip.objects.filter(slug=slug, visibility="global", status="ready").first()
    if c is None or not c.file:
        return None
    blob = storage.read_bytes(c.file)
    if not blob:
        return None
    rot, root, fps, _ = core.packfmt.from_bytes_gz(blob)
    return rot, root, fps, bool(c.loopable)


def _load(slug: str):
    """کلیپ با کَش؛ مهرِ زمانِ فایل برای بی‌اعتبار شدنِ کَش پس از جایگزینی."""
    try:
        mt = int(storage.path(MotionClip.objects.filter(slug=slug).values_list("file", flat=True).first() or "x").stat().st_mtime)
    except (OSError, ValueError):
        mt = 0
    return _arrays(slug, mt)


def clear_cache() -> None:
    """کَشِ درون‌حافظه را خالی می‌کند (آزمون‌ها و پس از بارگذاریِ بسته)."""
    _arrays.cache_clear()
    _natural_cached.cache_clear()


def valid_ref(ref) -> bool:
    """آیا ref یک ژستِ کتابخانهٔ موجود است؟"""
    p = parse_ref(ref)
    return bool(p and _load(p[0]) is not None)


def pose_for_ref(ref, yaw: float = 0.0) -> dict:
    """ژستِ عروسک {قطعه: {rot، dx، dy}} در لحظهٔ t از حرکت؛ حلقه‌ای‌ها دورِ مدت می‌پیچند، بقیه در آخر می‌مانند. ref نامعتبر ⇒ {}."""
    p = parse_ref(ref)
    arr = _load(p[0]) if p else None
    if not p or arr is None:
        return {}
    rot, root, fps, loop = arr
    n = rot.shape[0]
    i = int(round(p[1] * fps))
    i = i % n if loop else min(i, n - 1)
    return core.pose2d.frame_pose(rot[i:i + 1], root[i:i + 1], yaw=yaw)[0]


#: دسته‌هایی که «ژستِ طبیعی» برای انتخابگرِ ژستِ ماسکوت/شخصیتِ برند می‌دهند (به همین ترتیب، به نوبت از هر دسته)
NATURAL_CATEGORIES = ("gesture", "present", "talk", "emotion", "idle", "walk", "run", "jump", "dance", "sit", "sports", "daily")
NATURAL_LIMIT = 24
NATURAL_TAG = "natural"
_LIMBS = ("arm_l", "forearm_l", "arm_r", "forearm_r", "leg_l", "shin_l", "leg_r", "shin_r")


def peak_time(slug: str) -> float:
    """لحظهٔ «گویا»ی یک حرکت برای ژستِ ثابت: فریمی که دست‌وپا بیشترین فاصله را از حالتِ آویزان دارند.

    ورودی: slug ِ کلیپِ کتابخانه؛ خروجی: ثانیه (گرد به یک رقمِ اعشار)؛ حرکتِ ناموجود ⇒ ۰.
    فقط ۶ فریم در ثانیه سنجیده می‌شود (سبک)؛ اثرِ جانبی ندارد."""
    arr = _load(slug)
    if arr is None:
        return 0.0
    rot, root, fps, _ = arr
    step = max(1, int(round(fps / 6.0)))
    idx = list(range(0, rot.shape[0], step))
    poses = core.pose2d.frame_pose(rot[idx], root[idx])
    best, bi = -1.0, 0
    for k, p in enumerate(poses):
        s = sum(abs(p[n]["rot"]) for n in _LIMBS)
        if s > best:
            best, bi = s, k
    return min(999.0, round(idx[bi] / fps, 1))


def label_for_ref(ref) -> str:
    """برچسبِ فارسیِ یک ژستِ «lib:» برای عنوانِ رندرها و برگهٔ مدل: «<نامِ حرکت> (حرکتِ طبیعی)»؛ ناموجود ⇒ خودِ ref."""
    p = parse_ref(ref)
    if not p:
        return str(ref)
    name = MotionClip.objects.filter(slug=p[0], visibility="global").values_list("name_fa", flat=True).first()
    return ("%s (حرکتِ طبیعی)" % name) if name else str(ref)


@lru_cache(maxsize=4)
def _natural_cached(limit: int, stamp: tuple) -> tuple:
    """فهرستِ گزینه‌های ژستِ طبیعی (کَش با «مهرِ» کتابخانه: تعداد + آخرین تغییر). خروجی: tuple از dict."""
    rows = list(MotionClip.objects.filter(visibility="global", status="ready", category__in=NATURAL_CATEGORIES).exclude(file="")
                .order_by("category", "name_fa").values("slug", "name_fa", "name_en", "category", "source", "licence", "attribution"))
    by_cat = {c: [] for c in NATURAL_CATEGORIES}
    for r in rows:                                   # «NM Original» (برای عروسک طراحی شده) جلوتر از موشن‌کپچر
        by_cat[r["category"]].append(r)
    for c in by_cat:
        by_cat[c].sort(key=lambda r: (r["source"] != "nm_original", r["name_fa"]))
    picked = []
    while len(picked) < limit and any(by_cat.values()):
        for c in NATURAL_CATEGORIES:                 # به نوبت از هر دسته ⇒ تنوع
            if by_cat[c] and len(picked) < limit:
                picked.append(by_cat[c].pop(0))
    out = []
    for r in picked:
        t = peak_time(r["slug"])
        out.append({"key": "lib:%s@%s" % (r["slug"], ("%.1f" % t)), "fa": r["name_fa"], "en": r["name_en"] or r["name_fa"], "tags": [NATURAL_TAG],
                    "original": False, "natural": True, "category": r["category"], "licence": r["licence"], "attribution": r["attribution"]})
    return tuple(out)


def natural_options(limit: int = NATURAL_LIMIT) -> list:
    """گزینه‌های «ژستِ طبیعی» برای انتخابگرِ ژستِ ماسکوت و شخصیتِ برند: [{key: "lib:<slug>@<t>"، fa، en، tags، licence، attribution…}].

    از هر دسته به نوبت (اشاره، معرفی، سخن، احساس، ایستاده، راه رفتن…) تا سقفِ limit؛ لحظه = peak_time. فقط کلیپ‌های
    کتابخانه (global و آماده)؛ کتابخانهٔ خالی ⇒ []. نتیجه تا تغییرِ کتابخانه در حافظه می‌ماند."""
    qs = MotionClip.objects.filter(visibility="global", status="ready")
    stamp = (qs.count(), str(qs.aggregate(m=Max("updated_at"))["m"]))
    if not stamp[0]:
        return []
    return [dict(x) for x in _natural_cached(int(limit), stamp)]


def keyframes_for(slug: str, fps: float = 12.0, yaw: float = 0.0) -> list:
    """همهٔ ژست‌های یک حرکت با نرخِ fps ([{t، pose}]) — برای ساختنِ ویدیوی عروسک. حرکتِ ناموجود ⇒ []."""
    arr = _load(slug)
    if arr is None:
        return []
    rot, root, in_fps, _ = arr
    return core.pose2d.sequence_poses(rot, root, in_fps, fps, yaw=yaw)
