"""«مدل سه‌بعدی از عکس محصول» — منطقِ سایت: انتخاب‌ها، ثبتِ کار روی سرورِ پردازش، همگام‌سازیِ وضعیت، آوردنِ «بستهٔ وب»، درخواستِ دریافتِ فایل‌های بزرگ،
کتابخانهٔ عکس/ویدیو، دارایی (prop) برای صحنه‌های سه‌بعدی و صفحهٔ عمومی.

جریان:
  create(store, user, data, uploads) ← عکس‌ها در رسانه ← Product3D + یک کارِ `product3d.build` در صفِ ماندگارِ سرورِ پردازش (گره خاموش باشد کار می‌ماند)
  refresh(run)                       ← وضعیتِ کارِ گره را می‌خواند؛ کارِ تمام‌شده را به سایت می‌آورد (ingest) — از همان درخواستِ پنل
  retry(run, engine=…, add_photos=…) ← «با مدلِ جایگزین دوباره» / «عکسِ بیشتر بده»: ساختِ تازه با همان انتخاب‌ها (parent)
  request_pull(run, names)           ← فایل‌های بزرگ (.blend .fbx .obj زیپ، GLB پرجزئیات، GIF، ویدیوی بزرگ) که روی سرورِ پردازش‌اند، چند روز به سایت
  add_to_library(run, user)          ← زاویه‌ها و ویدیوی چرخان ⇐ کتابخانهٔ عکسِ فروشگاه و سطلِ رسانهٔ ادیتور (ورودیِ پوستر و ریل)
  register_up3d_prop(run)            ← مدل ⇐ دارایی (product با builder=file) برای صحنه‌های ویدیوی سه‌بعدی (up3d)
  set_public(run, on)                ← نشانیِ عمومی و کدِ جاسازی (/api/v1/p3d/<token>/)

دیسکِ سایت کم است: فقط «بستهٔ وب» (GLB و USDZ سبک، پوستر، زاویه‌ها، ویدیوی کوتاه؛ چند مگابایت) روی سایت می‌ماند؛ بقیه روی سرورِ پردازش.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: Product3DError، size_hints، auto_dims، public_view_urls، presets، status، create، refresh، retry، cancel، delete_run، ingest، request_pull،
# refresh_pull، sweep، add_to_library، register_up3d_prop، set_public، run_dict، public_dict
# وابسته به: compute، compute.models، compute.queue، compute.services، content.editor_project، photoedit.services، products
# توسط: product3d.tasks، product3d.views، product3d.public
# آزمون‌ها: product3d.tests
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.common import friendly_errors
from .models import Product3D, Product3DPull

logger = logging.getLogger(__name__)

KIND_BUILD = "product3d.build"
KIND_FETCH = "product3d.fetch"
KIND_DROP = "product3d.drop"
KIND_SELFTEST = "product3d.selftest"
MAX_PHOTOS = 6
MAX_UPLOAD_BYTES = 15 * 1024 ** 2
MAX_SIDE = 1600
MAX_RUNS = 80
#: فایل‌هایی که روی سایت می‌مانند (بستهٔ وب) — بقیه روی سرورِ پردازش
WEB_NAMES = ("web.glb", "web.usdz", "poster.jpg", "angle_front.jpg", "angle_left34.jpg", "angle_right34.jpg", "angle_top.jpg", "turntable.mp4",
             "cut_0.png", "result.json")
#: سقفِ مجموعِ بستهٔ وب (مگابایت)
SITE_BUDGET_MB = 14
#: اگر پس از آوردنِ بسته کمتر از این‌قدر جای خالی روی دیسکِ سایت بماند، فقط پیش‌نمایش‌های کوچک آورده می‌شود (بایت)
DISK_RESERVE = 900 * 1024 ** 2
PULL_TTL_DAYS = 3
#: کارِ ساخت چقدر طول بکشد (ثانیه؛ شاملِ بار شدنِ مدل و رندر)
BUILD_TIMEOUT_S = {"draft": 2400, "standard": 5400, "high": 10800}
#: سقفِ انتظارِ کارِ ساخت در صف (ثانیه): اگر یک هفته هیچ سرورِ پردازشِ آماده‌ای نبود کار با پیامِ فارسی ناموفق می‌شود (بی‌پایان منتظر نمی‌ماند)؛ «دوباره بساز» همیشه هست
BUILD_MAX_WAIT_S = 7 * 24 * 3600

ENGINES = {
    "triposr": {"label": "TripoSR", "default": True, "territory": False, "license": "MIT",
                "note": "سریع، برای دیدنِ شکلِ کلی و محصول‌های ساده؛ جزئیاتِ ریزِ محصولِ فنی نرم و درهم می‌شود. در همهٔ کشورها آزاد است."},
    "hunyuan": {"label": "Hunyuan3D-2 mini", "default": False, "territory": True, "license": "Tencent Hunyuan 3D 2.0 Community",
                "note": "پیشنهادی: شکلِ تیز و دقیق (لبه‌ها، پیچ‌ها، رزوه‌ها)؛ چند دقیقه طول می‌کشد. طبقِ مجوزِ سازنده در اتحادیهٔ اروپا، بریتانیا و کرهٔ جنوبی نباید استفاده شود "
                        "و بالای یک میلیون کاربرِ ماهانه به مجوزِ جداگانه نیاز دارد."},
}
QUALITIES = {
    "draft": {"label": "پیش‌نویس (سریع)", "hint": "برای دیدنِ نتیجه؛ بافت و رندر سبک‌تر."},
    "standard": {"label": "استاندارد", "hint": "پیشنهادی؛ مدلِ ۲۰هزار و ۱۰۰هزار مثلثی، بافتِ ۱۰۲۴ و ۲۰۴۸."},
    "high": {"label": "بالا (کند)", "hint": "مدلِ ۲۰۰هزار مثلثی، بافتِ ۴۰۹۶، رندر و ویدیوی سنگین‌تر."},
}
MATERIALS = {"auto": "تشخیصِ خودکار (پلاستیک)", "plastic": "پلاستیک", "metal": "فلز", "rubber": "لاستیک", "wood": "چوب", "fabric": "پارچه", "glass": "شیشه",
             "ceramic": "سرامیک", "paper": "کاغذ و مقوا", "leather": "چرم", "foam": "اسفنج و فوم"}
FORMATS = {"glb": "GLB (وب و اپ‌ها)", "usdz": "USDZ (AR روی آیفون)", "fbx": "FBX (بازی‌ساز و انیمیشن)", "obj": "OBJ + بافت (zip)", "blend": "Blender (.blend)"}
FILE_LABELS = {
    "web.glb": "مدلِ وب (GLB سبک)", "web.usdz": "مدلِ AR آیفون (USDZ سبک)", "model_high.glb": "مدلِ پرجزئیات (GLB)", "model.fbx": "FBX",
    "model_obj.zip": "OBJ + بافت‌ها (zip)", "model.blend": "فایلِ Blender", "turntable.mp4": "ویدیوی چرخان (MP4)", "turntable.gif": "ویدیوی چرخان (GIF)",
    "hero_alpha.png": "تصویرِ شفاف با سایه (PNG)", "poster.jpg": "پوستر", "angle_front.jpg": "زاویهٔ روبه‌رو", "angle_left34.jpg": "زاویهٔ سه‌چهارمِ چپ",
    "angle_right34.jpg": "زاویهٔ سه‌چهارمِ راست", "angle_top.jpg": "زاویهٔ بالا", "angle_front.png": "روبه‌رو (شفاف)", "angle_left34.png": "سه‌چهارم چپ (شفاف)",
    "angle_right34.png": "سه‌چهارم راست (شفاف)", "angle_top.png": "بالا (شفاف)", "cut_0.png": "عکسِ بریده‌شدهٔ ورودی", "result.json": "گزارشِ ساخت",
}
ANGLE_FA = {"front": "روبه‌رو", "left34": "سه‌چهارمِ چپ", "right34": "سه‌چهارمِ راست", "top": "از بالا"}


class Product3DError(Exception):
    """خطای اختصاصیِ «مدلِ سه‌بعدیِ محصول» با کدِ HTTP و کدِ ماشینی؛ متنِ پیام فارسیِ آمادهٔ نمایش است."""

    def __init__(self, message: str, status: int = 400, code: str = "product3d"):
        """ورودی: message (فارسی)، status (کدِ HTTP)، code (کدِ ماشینی)."""
        super().__init__(message)
        self.status, self.code = status, code


# ------------------------------------------------------------------ کمک‌ها

def media_root() -> Path:
    """پوشهٔ MEDIA_ROOT. خروجی: Path."""
    return Path(settings.MEDIA_ROOT)


def media_url(rel: str | None) -> str | None:
    """نشانیِ عمومیِ فایل از مسیرِ نسبی (MEDIA_URL + مسیر)؛ خالی ⇒ None. ورودی: rel. خروجی: str | None."""
    if not rel:
        return None
    return settings.MEDIA_URL.rstrip("/") + "/" + str(rel).replace("\\", "/").lstrip("/")


def num_text(v) -> str:
    """متنِ عددیِ کاربر را یکدست می‌کند: رقم‌های فارسی/عربی ⇐ لاتین، «٫» و «،» و «,» ⇐ نقطه، فاصله‌ها حذف.

    ورودی: هر مقدار. خروجی: str (مثلاً «۱۲٫۵ » ⇐ «12.5»). بی اثرِ جانبی.
    """
    return fa_ascii(v).replace("٫", ".").replace("،", ".").replace(",", ".").replace("\u200c", "").strip().replace(" ", "")


def _num(v, lo, hi, default=None):
    """عدد را در [lo, hi] نگه می‌دارد؛ رقم‌های فارسی/عربی و «٫» هم خوانده می‌شوند؛ ناخوانا/NaN/غیرمثبت ⇒ default.

    ورودی: v، lo، hi، default. خروجی: float | default.
    """
    if isinstance(v, str):
        v = num_text(v)
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x <= 0:
        return default
    return max(lo, min(hi, x))


def _choice(v, allowed, default):
    """اگر v در allowed بود همان، وگرنه default. ورودی: v، allowed، default."""
    v = str(v or "").strip()
    return v if v in allowed else default


def fa_digits(text) -> str:
    """رقم‌های لاتین را فارسی می‌کند. ورودی: هر مقدار. خروجی: str."""
    return str(text).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def clean_params(data: dict) -> dict:
    """انتخاب‌های کاربر را پاک‌سازی می‌کند: موتور، کیفیت، ابعادِ واقعی (سانتی‌متر)، متریال، قالب‌ها.

    ورودی: data (dict خام از درخواست). خروجی: dict پاک. خطا: Product3DError (مثلاً Hunyuan بدونِ تأییدِ قلمرو).
    """
    engine = _choice(data.get("engine"), ENGINES, "triposr")
    if ENGINES[engine]["territory"] and str(data.get("accept_territory")).lower() not in ("1", "true", "yes", "on"):
        raise Product3DError("مدلِ «%s» فقط با تأییدِ شرطِ قلمرو (اتحادیهٔ اروپا، بریتانیا و کرهٔ جنوبی ممنوع) قابل‌استفاده است؛ گزینهٔ تأیید را بزنید." % ENGINES[engine]["label"],
                             400, "territory")
    dims = {}
    raw = data.get("dims_cm") if isinstance(data.get("dims_cm"), dict) else {}
    bad = []
    for key in ("width", "height", "depth"):
        given = raw.get(key) if raw else data.get(key + "_cm")
        v = _num(given, 0.05, 1000.0)
        if v:
            dims[key] = round(v, 2)
        elif isinstance(given, str) and given.strip() and not _NUMERIC.fullmatch(num_text(given)):
            bad.append(AXIS_FA.get(key, key))         # متنِ غیرِعددی (مثلاً «abc») ⇒ خطای روشن، نه حذفِ بی‌صدا
    if bad:
        raise Product3DError("اندازهٔ «%s» عدد نیست؛ فقط عدد بنویسید (مثلاً ۱۲ یا ۱۲٫۵ سانتی‌متر)." % "، ".join(bad), 400, "dims")
    formats = [f for f in (data.get("formats") if isinstance(data.get("formats"), list) else list(FORMATS)) if f in FORMATS] or list(FORMATS)
    return {"engine": engine, "quality": _choice(data.get("quality"), QUALITIES, "standard"), "dims_cm": dims,
            "material": _choice(data.get("material"), MATERIALS, "auto"), "formats": formats,
            "accept_territory": bool(ENGINES[engine]["territory"]), "seed": int(_num(data.get("seed"), 0, 99999, 0) or 0)}



# ------------------------------------------------------------------ اندازهٔ واقعی از مشخصاتِ محصول

#: واژه‌های کلیدِ مشخصه ⇐ محور (قطر = پهنا و ژرفا). «طول» محورِ بلندِ محصول است و به «بلندا» می‌رود (لوله، رایزر، بطری).
_AXIS_WORDS = (("ارتفاع", "height"), ("بلندی", "height"), ("بلندا", "height"), ("طول", "height"), ("height", "height"), ("length", "height"),
               ("عرض", "width"), ("پهنا", "width"), ("width", "width"), ("عمق", "depth"), ("ژرفا", "depth"), ("depth", "depth"),
               ("قطر", "diameter"), ("diameter", "diameter"), ("ابعاد", "box"), ("dimensions", "box"))
#: اندازه‌های اسمی (سایزِ لوله و رزوه، قطرِ اسمی) اندازهٔ خودِ جسم نیستند
_SKIP_WORDS = ("اسمی", "nominal", "سایز", "size", "رزوه", "انشعاب", "sdr", "فشار", "وزن", "تعداد")
_UNITS = (("میلی‌متر", 0.1), ("میلیمتر", 0.1), ("mm", 0.1), ("سانتی‌متر", 1.0), ("سانتیمتر", 1.0), ("cm", 1.0), ("اینچ", 2.54), ("in", 2.54),
          ("متر", 100.0), ("m", 100.0))
AXIS_FA = {"width": "پهنا", "height": "بلندا", "depth": "ژرفا", "diameter": "پهنا و ژرفا (قطر)", "box": "هر سه (ابعاد)"}
#: شکلِ عددی پس از num_text (برای جدا کردنِ «عددِ بیرون از بازه/صفر/منفی» که بی‌صدا کنار می‌رود از «متنِ غیرعددی» که خطا می‌دهد)
_NUMERIC = re.compile(r"[-+]?\d+(?:\.\d*)?|[-+]?\.\d+")


def _unit_of(text: str) -> float | None:
    """ضریبِ تبدیل به سانتی‌متر از واحدِ داخلِ پرانتز یا پایانِ متن (mm، cm، in، m و فارسی‌شان)؛ ناشناخته ⇒ None. ورودی: str. خروجی: float|None."""
    t = (text or "").lower()
    m = re.search(r"\(([^)]*)\)", t)
    cands = [m.group(1).strip()] if m else []
    cands.append(t.strip())
    for c in cands:
        for word, factor in _UNITS:
            if c == word or c.endswith(" " + word) or c.endswith(word) and not c[-len(word) - 1:-len(word)].isalpha():
                return factor
    return None


def _num_token(tok: str) -> float | None:
    """یک عدد از متن: «12.5»، «۱۲٫۵»، «1 1/2»، «3/4». ورودی: str. خروجی: float|None."""
    s = fa_ascii(tok).replace("٫", ".").replace("⁄", "/").strip()
    m = re.fullmatch(r"(\d+)\s+(\d+)/(\d+)", s)
    if m:
        return int(m.group(1)) + int(m.group(2)) / max(1, int(m.group(3)))
    m = re.fullmatch(r"(\d+)/(\d+)", s)
    if m:
        return int(m.group(1)) / max(1, int(m.group(2)))
    m = re.fullmatch(r"\d+(?:\.\d+)?", s)
    return float(s) if m else None


def fa_ascii(text) -> str:
    """رقم‌های فارسی/عربی را لاتین می‌کند. ورودی: متن. خروجی: str."""
    return str(text or "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))


def size_hints(product) -> list[dict]:
    """از مشخصه‌های محصول (ProductAttribute) اندازه‌های واقعیِ ممکن را بیرون می‌کشد تا مدل با اندازهٔ درست ساخته شود.

    فقط کلیدهایی که واژهٔ ابعاد (طول، ارتفاع، عرض، عمق، قطر، ابعاد) و واحد (mm/cm/in/m) دارند؛ سایز/قطرِ اسمی و رزوه نه.
    ورودی: product (Product|None). خروجی: list[{key، axis، axis_label، values_cm، unit_factor}] (هر مقدار ۰٫۰۵ تا ۱۰۰۰ سانتی‌متر؛ ≤ ۱۲ مقدار).
    """
    if product is None:
        return []
    out = []
    for attr in product.attributes.all().order_by("id")[:80]:
        key = str(attr.key or "").strip()
        low = key.lower()
        if any(w in low for w in _SKIP_WORDS):
            continue
        axis = next((ax for word, ax in _AXIS_WORDS if word in low), None)
        if not axis:
            continue
        factor = _unit_of(key) or _unit_of(attr.value)
        if not factor:
            continue
        raw = fa_ascii(attr.value)
        raw = re.sub(r"(سانتی‌متر|سانتیمتر|میلی‌متر|میلیمتر|اینچ|متر|\bcm\b|\bmm\b|\bin\b|\bm\b)", " ", raw)
        if axis == "box":
            m = re.search(r"([\d.٫]+)\s*[×x*]\s*([\d.٫]+)\s*[×x*]\s*([\d.٫]+)", raw)
            if not m:
                continue
            vals = [_num_token(g) for g in m.groups()]
            if any(v is None for v in vals):
                continue
            box = [round(v * factor, 2) for v in vals]
            if all(0.05 <= v <= 1000 for v in box):
                out.append({"key": key, "axis": "box", "axis_label": AXIS_FA["box"], "values_cm": box, "unit_factor": factor})
            continue
        vals = []
        for tok in re.split(r"[،,;؛\n]+|\s{2,}|\s+-\s+", raw):
            v = _num_token(tok)
            if v is None:
                continue
            cm = round(v * factor, 2)
            if 0.05 <= cm <= 1000 and cm not in vals:
                vals.append(cm)
        if vals:
            out.append({"key": key, "axis": axis, "axis_label": AXIS_FA[axis], "values_cm": sorted(vals)[:12], "unit_factor": factor})
    return out


def auto_dims(product) -> dict:
    """اندازه‌های بی‌ابهام (مشخصه‌ای با فقط یک مقدار) ⇐ dims_cm برای ساخت؛ ابهام (چند سایز) ⇒ چیزی پر نمی‌شود و پنل گزینه‌ها را نشان می‌دهد.

    ورودی: product. خروجی: dict {width?، height?، depth?} (سانتی‌متر).
    """
    dims: dict = {}
    for h in size_hints(product):
        vals = h["values_cm"]
        if h["axis"] == "box":
            dims.setdefault("width", vals[0]); dims.setdefault("depth", vals[1]); dims.setdefault("height", vals[2])
        elif len(vals) == 1:
            if h["axis"] == "diameter":
                dims.setdefault("width", vals[0]); dims.setdefault("depth", vals[0])
            else:
                dims.setdefault(h["axis"], vals[0])
    return dims


def presets() -> dict:
    """گزینه‌هایی که پنل نشان می‌دهد (برچسب‌ها فارسی، کلیدها انگلیسی). خروجی: dict."""
    return {
        "engines": [{"key": k, **ENGINES[k]} for k in sorted(ENGINES, key=lambda k: k != best_engine())],
        "qualities": [{"key": k, **v} for k, v in QUALITIES.items()],
        "materials": [{"key": k, "label": v} for k, v in MATERIALS.items()],
        "formats": [{"key": k, "label": v} for k, v in FORMATS.items()],
        "limits": {"max_photos": MAX_PHOTOS, "max_upload_mb": MAX_UPLOAD_BYTES // 1024 ** 2},
        "defaults": {"engine": best_engine(), "quality": "standard", "material": "auto"},
        "file_labels": FILE_LABELS,
        "angles": ANGLE_FA,
    }


# ------------------------------------------------------------------ سرورهای پردازش

def _nodes():
    """همهٔ سرورهای پردازشِ فعال. خروجی: list."""
    from apps.compute.models import ComputeNode

    return list(ComputeNode.objects.filter(enabled=True))


def _caps(node) -> dict:
    """توانمندی‌های گزارش‌شدهٔ گره (یا {}). ورودی: node. خروجی: dict."""
    return node.capabilities or {}


def product3d_nodes():
    """گره‌هایی که این قابلیت را اعلام می‌کنند (روشن یا خاموش). خروجی: list."""
    return [n for n in _nodes() if _caps(n).get("product3d")]


def old_nodes():
    """گره‌هایی با نرم‌افزارِ قدیمی که این قابلیت را نمی‌شناسند (نیازِ به‌روزرسانی). خروجی: list."""
    return [n for n in _nodes() if _caps(n).get("agent") and not _caps(n).get("product3d")]


def node_row(node) -> dict:
    """یک گره برای پنل: نام، روشن‌بودن و آمادگیِ موتورها و Blender. ورودی: node. خروجی: dict."""
    c = _caps(node)
    ready = c.get("product3d_ready") or {}
    return {"name": node.name, "online": bool(node.online), "gpu": c.get("gpu") or "", "ready": bool(ready.get("build")),
            "engines": ready.get("engines") or {}, "blender": bool(ready.get("blender")), "detail": ready.get("detail") or "",
            "version": (c.get("product3d_version") or "")}


def engine_ready(engine: str) -> bool:
    """آیا دست‌کم یک سرورِ پردازش (روشن یا خاموش) آمادگیِ این موتور را گزارش کرده؟ TripoSR (پیش‌فرض) همیشه True است تا کار
    مثلِ قبل در صف بماند و با نصبِ خودکار اجرا شود؛ موتورِ جایگزین فقط وقتی پذیرفته می‌شود که واقعاً روی گره‌ای نصب و آزموده شده باشد
    (وگرنه کار تا یک هفته بی‌هدف منتظر می‌ماند). ورودی: کلیدِ موتور. خروجی: bool.
    """
    if ENGINES.get(engine, {}).get("default"):
        return True
    return any(((_caps(n).get("product3d_ready") or {}).get("engines") or {}).get(engine) for n in product3d_nodes())


def best_engine() -> str:
    """موتوری که پنل از اول انتخاب می‌کند: Hunyuan اگر روی یک سرورِ پردازش آماده است، وگرنه TripoSR. خروجی: کلیدِ موتور.

    آزمونِ واقعی (آب‌پاشِ گیربکسیِ ABAone، ۱۴۰۵/۱۰/۰۵): با یک عکس، TripoSR بدنه را ذوب‌شده ساخت و Hunyuan در ۴ دقیقه پیچ و گیربکس را درست درآورد.
    درخواستِ API ِ بی‌«engine» مثلِ قبل TripoSR می‌ماند، چون شرطِ قلمروِ Hunyuan را باید خودِ کاربر تأیید کند.
    """
    return "hunyuan" if engine_ready("hunyuan") else "triposr"


def engines_ready() -> dict:
    """آمادگیِ همهٔ موتورها برای پنل. خروجی: dict {کلیدِ موتور: bool}."""
    return {k: engine_ready(k) for k in ENGINES}


ENGINE_NOT_READY_TEXT = ("مدلِ جایگزین ({label}) هنوز روی هیچ سرورِ پردازشی نصب و آزموده نشده؛ نصبِ آن خودکار انجام می‌شود و پس از آن همین گزینه فعال "
                         "می‌شود. فعلاً با {default} بسازید.")


def _require_engine(engine: str) -> None:
    """اگر موتورِ انتخاب‌شده روی هیچ گره‌ای آماده نیست خطای فارسیِ ۴۰۹ می‌دهد (کارِ بی‌سرانجام در صف نمی‌نشیند). ورودی: موتور. خطا: Product3DError."""
    if not engine_ready(engine):
        raise Product3DError(ENGINE_NOT_READY_TEXT.format(label=ENGINES[engine]["label"], default=ENGINES["triposr"]["label"]), 409, "engine_not_ready")


def update_text(old) -> str:
    """متنِ انتظار وقتی هیچ گره‌ای هنوز این قابلیت را ندارد: کار در صف می‌ماند و گره خودش به‌روز می‌شود. ورودی: فهرستِ گره‌های قدیمی. خروجی: str."""
    online = [n for n in old if n.online]
    if online:
        return ("سرورِ پردازش روشن است و نرم‌افزارش به‌طورِ خودکار به‌روز می‌شود؛ بعد از آن محیطِ ساختِ مدلِ سه‌بعدی (Blender و مدل‌ها) هم خودکار نصب می‌شود "
                "و کارِ شما اجرا می‌شود. لازم نیست کاری بکنید.")
    return "سرورِ پردازش خاموش است؛ با روشن شدنش خودش به‌روز می‌شود و کارِ شما اجرا می‌شود."


NO_NODE_TEXT = ("هنوز هیچ سرورِ پردازشی ثبت نشده؛ روی کامپیوترِ گرافیکی START.bat را یک بار اجرا کنید تا ثبت شود. "
                "از آن به بعد کارها تا روشن شدنِ آن در صف می‌مانند.")


def waiting_text(engine: str = "triposr") -> str:
    """چرا کارِ صف‌شده هنوز اجرا نمی‌شود، وقتی علت نرم‌افزار/نصبِ سرورِ پردازش است (وگرنه ''). ورودی: موتور. خروجی: str."""
    nodes = product3d_nodes()
    if not nodes:
        old = old_nodes()
        return update_text(old) if old else ""
    if not any(n.online for n in nodes):
        return "سرورِ پردازش خاموش است؛ کارِ شما در صف می‌ماند و با روشن شدنِ آن خودکار اجرا می‌شود."
    ok = [n for n in nodes if n.online and ((_caps(n).get("product3d_ready") or {}).get("engines") or {}).get(engine)]
    if not ok:
        if engine == "hunyuan":
            return "مدلِ جایگزین (Hunyuan3D-2) هنوز روی سرورِ پردازش نصب نشده؛ نصبِ آن شبانه و خودکار انجام می‌شود و کارِ شما پس از آن اجرا می‌شود."
        return "محیطِ ساختِ مدلِ سه‌بعدی (Blender و مدلِ TripoSR) روی سرورِ پردازش در حالِ نصبِ خودکار است؛ کارِ شما پس از آن اجرا می‌شود."
    if all(_agent_too_old(n) for n in ok):
        return OLD_AGENT_TEXT
    return ""


#: گره روشن و نصب کامل است، ولی عاملش پیش از پس‌بررسیِ مش ساخته شده و صف به آن کارِ ساخت نمی‌دهد
OLD_AGENT_TEXT = "نرم‌افزارِ سرورِ پردازش قدیمی است و خودش به‌روز می‌شود؛ کارِ شما پس از آن اجرا می‌شود."


def _agent_too_old(node) -> bool:
    """آیا صف به‌خاطرِ نسخهٔ عامل (compute.services.P3D_MIN_AGENT) به این گره کارِ ساخت نمی‌دهد؟ ورودی: node. خروجی: bool."""
    from apps.compute import services as SV

    return SV._older_than(_caps(node).get("agent"), SV.P3D_MIN_AGENT)


def status() -> dict:
    """وضعیتِ سرورهای پردازش برای پنل. خروجی: dict {nodes، ready، message}."""
    rows = [node_row(n) for n in product3d_nodes()]
    old = old_nodes() if not rows else []
    msg = ""
    if not rows:
        msg = update_text(old) if old else NO_NODE_TEXT
    elif not any(r["online"] for r in rows):
        msg = "سرورِ پردازش خاموش است؛ کارها در صف می‌مانند و با روشن شدنِ آن اجرا می‌شوند."
    elif not any(r["online"] and r["ready"] for r in rows):
        msg = "سرورِ پردازش روشن است ولی محیطِ ساختِ مدلِ سه‌بعدی هنوز نصب نشده؛ نصبِ آن خودکار در حالِ انجام است."
    return {"nodes": rows, "ready": any(r["online"] and r["ready"] for r in rows), "message": msg, "engines_ready": engines_ready()}


# ------------------------------------------------------------------ عکس‌های ورودی

def _locate_ref(store, ref: str):
    """مرجعِ عکسِ فروشگاه (product_image:<id> یا photo:<id>) ⇐ (مسیرِ فایل، عنوان، محصول|None). خطا: Product3DError."""
    from apps.photoedit import services as PS
    from apps.products.models import ProductImage

    kind, _, raw = str(ref or "").partition(":")
    if not raw.isdigit():
        raise Product3DError("مرجعِ عکس نامعتبر است.")
    pk = int(raw)
    if kind == "product_image":
        pi = ProductImage.objects.filter(pk=pk, product__store=store).select_related("product").first()
        path = PS._field_path(pi.image) if pi else None
        if pi is None or not path:
            raise Product3DError("عکسِ محصول پیدا نشد.")
        return path, pi.product.name, pi.product
    if kind == "photo":
        from apps.photoedit.models import PhotoAsset

        a = PhotoAsset.objects.filter(pk=pk, store=store).first()
        if a is None or not a.original or not PS.abs_path(a.original).is_file():
            raise Product3DError("عکس در کتابخانهٔ عکس پیدا نشد.")
        return PS.abs_path(a.original), a.title, a.product
    raise Product3DError("مرجعِ عکس نامعتبر است.")


def _save_photo(raw: bytes, dest_dir: Path, index: int) -> dict:
    """عکس را می‌خواند (چرخشِ EXIF)، تا MAX_SIDE کوچک می‌کند و در dest_dir به‌صورتِ src_<index>.jpg|png می‌نویسد.

    ورودی: بایت‌ها، پوشه، ایندکس. خروجی: dict(rel نامِ فایل، w، h). خطا: Product3DError اگر تصویر نباشد.
    """
    from PIL import Image, ImageOps

    try:
        im = Image.open(io.BytesIO(raw))
        im = ImageOps.exif_transpose(im)
        im.load()
    except Exception as exc:  # noqa: BLE001
        raise Product3DError("یکی از فایل‌ها عکسِ معتبر نیست.") from exc
    if max(im.size) > MAX_SIDE:
        s = MAX_SIDE / float(max(im.size))
        im = im.resize((max(1, int(im.size[0] * s)), max(1, int(im.size[1] * s))), Image.LANCZOS)
    alpha = im.mode in ("RGBA", "LA", "P") and "A" in im.convert("RGBA").getbands() and im.convert("RGBA").getchannel("A").getextrema()[0] < 250
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = "src_%d.%s" % (index, "png" if alpha else "jpg")
    if alpha:
        im.convert("RGBA").save(dest_dir / name, "PNG")
    else:
        im.convert("RGB").save(dest_dir / name, "JPEG", quality=90)
    return {"name": name, "w": im.size[0], "h": im.size[1]}


def check_sources(dest: Path, saved: list[dict]) -> None:
    """پیش‌بررسیِ عکس‌ها پیش از صف (همان ماژولِ گره: processing/product3d/p3d_source): خط‌نگاری، تصویرِ خالی یا محصولِ خیلی کوچک.

    ورودی: پوشهٔ عکس‌ها، ردیف‌های _save_photo. اثر: هشدار/ردِ هر عکس در saved[i]["note"] (متنِ فارسی) و saved[i]["level"].
    خطا: Product3DError(code=bad_source) اگر هیچ عکسِ قابل‌استفاده‌ای نبود. نبودِ خودِ ماژول ساخت را نمی‌بندد (گره دوباره می‌سنجد).
    """
    try:
        folder = str(Path(getattr(settings, "NM_PROCESSING_DIR", "") or Path(settings.BASE_DIR).parent / "processing") / "product3d")
        if folder not in sys.path:
            sys.path.append(folder)
        import p3d_source
        rows = [p3d_source.check_file(dest / s["name"]) for s in saved]
    except Exception:  # noqa: BLE001
        logger.exception("product3d: source pre-check could not run")
        return
    for s, r in zip(saved, rows):
        if r["level"] != "ok":
            s["note"], s["level"] = r["text"], r["level"]
    if rows and all(r["level"] == "refuse" for r in rows):
        raise Product3DError(rows[0]["text"], 400, "bad_source")


def _photo_rows(run: Product3D, saved: list[dict]) -> list[dict]:
    """ردیف‌های run.photos از عکس‌های ذخیره‌شده. ورودی: run، saved. خروجی: [{rel، name، source، w، h، note?، level?}]."""
    return [{"rel": "%s/%s" % (run.dir_rel, s["name"]), **{k: s[k] for k in ("name", "source", "w", "h", "note", "level") if k in s}} for s in saved]


# ------------------------------------------------------------------ ساختن

def _site_budget_mb() -> int:
    """سهمِ بستهٔ وب (مگابایت) با توجه به جای خالیِ دیسکِ سایت: اگر کم است صفر (فقط پیش‌نمایش). خروجی: int."""
    try:
        free = shutil.disk_usage(media_root()).free
    except OSError:
        return SITE_BUDGET_MB
    if free < DISK_RESERVE + 40 * 1024 ** 2:
        return 0
    return int(min(SITE_BUDGET_MB, (free - DISK_RESERVE) // 1024 ** 2))


def _prune(store) -> None:
    """مدل‌های قدیمیِ فروشگاه (بیش از MAX_RUNS و غیرفعال) را پاک می‌کند. ورودی: store."""
    ids = list(Product3D.objects.filter(store=store).order_by("-created_at").values_list("pk", flat=True)[MAX_RUNS:])
    for run in Product3D.objects.filter(pk__in=ids).exclude(state__in=Product3D.ACTIVE):
        delete_run(run)


def build_payload(run: Product3D, names: list[str]) -> dict:
    """بارِ (payload) کارِ ساخت برای سرورِ پردازش. ورودی: مدل، نامِ فایل‌های عکس. خروجی: dict."""
    p = run.params or {}
    return {"run": run.pk, "key": run.asset_key, "title": run.title, "engine": run.engine, "quality": run.quality, "photos": names,
            "dims_cm": p.get("dims_cm") or {}, "material": "plastic" if p.get("material") in (None, "", "auto") else p["material"],
            "formats": p.get("formats") or list(FORMATS), "accept_territory": bool(p.get("accept_territory")), "seed": int(p.get("seed") or 0),
            "site_budget_mb": _site_budget_mb(), "web_names": list(WEB_NAMES)}


def _enqueue(run: Product3D, names: list[str], paths: list[Path]):
    """کارِ ساخت را در صفِ ماندگار می‌گذارد. اگر هیچ گره‌ای هرگز ثبت نشده ⇒ Product3DError(503) و مدل پاک می‌شود. ورودی: مدل، نام‌ها، مسیرها. خروجی: ComputeJob."""
    from apps.compute import services as SV

    kw = dict(store=run.store, origin="product3d", priority=55, timeout_s=BUILD_TIMEOUT_S.get(run.quality, 5400), dedupe=False, max_attempts=2,
              max_wait_s=BUILD_MAX_WAIT_S)
    files = {n: str(p) for n, p in zip(names, paths)}
    payload = build_payload(run, names)
    try:
        job = SV.enqueue_durable(KIND_BUILD, payload, files, **kw)
    except SV.ComputeUnavailable as exc:
        if not old_nodes():
            shutil.rmtree(media_root() / run.dir_rel, ignore_errors=True)
            run.delete()
            raise Product3DError(NO_NODE_TEXT, 503, "no_node") from exc
        try:
            job = SV.enqueue(KIND_BUILD, payload, files, require_online=False, **kw)
        except Exception:
            shutil.rmtree(media_root() / run.dir_rel, ignore_errors=True)
            run.delete()
            raise
    run.job_uid = str(job.uid)
    run.message = (waiting_text(run.engine) or str(job.message or "در صف"))[:300]
    run.save(update_fields=["job_uid", "message", "updated_at"])
    return job


@transaction.atomic
def _new_run(store, user, title, product, params, parent=None, attempt=1) -> Product3D:
    """ردیفِ مدل را می‌سازد (وضعیتِ در صف). ورودی: store، user، عنوان، محصول|None، پارامترهای پاک، parent، attempt. خروجی: Product3D."""
    return Product3D.objects.create(store=store, created_by=user, product=product, title=(title or "")[:200], engine=params["engine"],
                                    quality=params["quality"], params=params, parent=parent, attempt=attempt)


def create(store, user, data: dict, uploads=None) -> Product3D:
    """مدلِ تازه از عکس‌ها: عکس‌های بارگذاری‌شده (uploads) و/یا مرجع‌های فروشگاه (data["refs"] / data["product_id"]).

    ورودی: store، user، data (dict)، uploads (فهرستِ UploadedFile). خروجی: Product3D. خطا: Product3DError.
    """
    from apps.products.models import Product

    params = clean_params(data)
    _require_engine(params["engine"])
    blobs: list[tuple[bytes, str, str]] = []
    product = None
    pid = data.get("product_id")
    if pid:
        product = Product.objects.filter(pk=int(pid), store=store).first() if str(pid).isdigit() else None
        if product is None:
            raise Product3DError("محصول پیدا نشد.", 404, "not_found")
    refs = [str(r) for r in (data.get("refs") if isinstance(data.get("refs"), list) else []) if r]
    if product is not None and not refs and not uploads:
        main = product.images.order_by("-is_main", "order", "id").first()
        if main is not None:
            refs = ["product_image:%d" % main.pk]
    for ref in refs[:MAX_PHOTOS]:
        path, ttl, prod = _locate_ref(store, ref)
        product = product or prod
        blobs.append((Path(path).read_bytes(), ref, ttl))
    for up in list(uploads or [])[:MAX_PHOTOS]:
        if getattr(up, "size", 0) > MAX_UPLOAD_BYTES:
            raise Product3DError("حجمِ هر عکس نباید از %s مگابایت بیشتر باشد." % fa_digits(MAX_UPLOAD_BYTES // 1024 ** 2))
        blobs.append((up.read(), "upload", getattr(up, "name", "") or ""))
    if not blobs:
        raise Product3DError("دست‌کم یک عکسِ محصول لازم است (از محصولاتِ فروشگاه انتخاب کنید یا بارگذاری کنید).")
    if len(blobs) > MAX_PHOTOS:
        raise Product3DError("حداکثر %s عکس." % fa_digits(MAX_PHOTOS))
    title = str(data.get("title") or "").strip() or (product.name if product else (blobs[0][2] or "مدلِ سه‌بعدی"))
    if product is not None and not params["dims_cm"]:
        guessed = auto_dims(product)              # اندازهٔ بی‌ابهام از مشخصاتِ محصول (مثلاً «طول (cm): 12.5»)
        if guessed:
            params["dims_cm"], params["dims_source"] = guessed, "product"
    run = _new_run(store, user, title, product, params)
    dest = media_root() / run.dir_rel
    saved = []
    try:
        for i, (raw, source, ttl) in enumerate(blobs):
            info = _save_photo(raw, dest, i)
            info["source"] = source if source != "upload" else "upload"
            saved.append(info)
        check_sources(dest, saved)
    except Product3DError:
        shutil.rmtree(dest, ignore_errors=True)
        run.delete()
        raise
    run.photos = _photo_rows(run, saved)
    run.save(update_fields=["photos", "updated_at"])
    _enqueue(run, [s["name"] for s in saved], [dest / s["name"] for s in saved])
    _prune(store)
    return run


def retry(run: Product3D, user, engine: str | None = None, accept_territory: bool = False, extra_uploads=None, extra_refs=None, quality: str | None = None) -> Product3D:
    """«دوباره بساز»: همان عکس‌ها و انتخاب‌ها، با موتورِ دیگر یا کیفیتِ دیگر یا عکس‌های بیشتر. ساختِ تازه (parent=run) است؛ قبلی می‌ماند.

    ورودی: run، user، engine (None = همان)، accept_territory، extra_uploads، extra_refs، quality. خروجی: Product3D تازه. خطا: Product3DError.
    """
    data = dict(run.params or {})
    data["engine"] = engine or run.engine
    data["accept_territory"] = bool(accept_territory) or bool(ENGINES.get(data["engine"], {}).get("territory") and run.params.get("accept_territory"))
    if quality:
        data["quality"] = quality
    params = clean_params(data)
    _require_engine(params["engine"])
    new = _new_run(run.store, user, run.title, run.product, params, parent=run, attempt=run.attempt + 1)
    dest = media_root() / new.dir_rel
    dest.mkdir(parents=True, exist_ok=True)
    saved = []
    try:
        for i, ph in enumerate(run.photos or []):
            src = media_root() / ph["rel"]
            if not src.is_file():
                continue
            info = _save_photo(src.read_bytes(), dest, len(saved))
            info["source"] = ph.get("source") or "upload"
            saved.append(info)
        for ref in [str(r) for r in (extra_refs or []) if r]:
            if len(saved) >= MAX_PHOTOS:
                break
            path, _t, _p = _locate_ref(run.store, ref)
            info = _save_photo(Path(path).read_bytes(), dest, len(saved))
            info["source"] = ref
            saved.append(info)
        for up in list(extra_uploads or []):
            if len(saved) >= MAX_PHOTOS:
                break
            info = _save_photo(up.read(), dest, len(saved))
            info["source"] = "upload"
            saved.append(info)
        if saved:
            check_sources(dest, saved)
    except Product3DError:
        shutil.rmtree(dest, ignore_errors=True)
        new.delete()
        raise
    if not saved:
        shutil.rmtree(dest, ignore_errors=True)
        new.delete()
        raise Product3DError("عکسِ ساخت‌های قبلی پیدا نشد؛ یک عکسِ تازه بگذارید.")
    new.photos = _photo_rows(new, saved)
    new.save(update_fields=["photos", "updated_at"])
    _enqueue(new, [s["name"] for s in saved], [dest / s["name"] for s in saved])
    return new


# ------------------------------------------------------------------ همگام‌سازی با کارِ گره

def _job(uid: str):
    """ComputeJob را با uid می‌گیرد؛ نبود ⇒ None. ورودی: uid. خروجی: ComputeJob | None."""
    from apps.compute.models import ComputeJob

    return ComputeJob.objects.filter(uid=uid).first() if uid else None


def _label(message: str) -> str:
    """پیامِ پیشرفتِ گره («product3d|infer|load-model») ⇐ متنِ فارسی. ورودی: پیام. خروجی: str."""
    m = (message or "").strip()
    fa = {"prep": "آماده‌سازیِ عکس‌ها و حذفِ پس‌زمینه", "infer": "ساختِ مدلِ سه‌بعدی با هوش مصنوعی", "load-model": "بار شدنِ مدل روی کارت گرافیک",
          "preprocess": "آماده‌سازیِ تصویر", "extract-mesh": "استخراجِ مش", "orient": "جهت‌دهیِ مدل با سیلوئتِ عکس", "build": "پاک‌سازی و بافتِ مدل در Blender",
          "cleanup": "پاک‌سازیِ مش", "scale": "مقیاس به اندازهٔ واقعی", "lods": "ساختِ نسخه‌های سبک و سنگین", "export": "ساختِ خروجی‌ها (GLB، FBX، USDZ، OBJ، Blend)",
          "save-blend": "ذخیرهٔ فایلِ Blender", "render": "رندرِ استودیو", "hero": "رندرِ تصویرِ شفاف", "encode": "ساختِ ویدیوی چرخان", "qc": "کنترلِ کیفیت",
          "upload": "فرستادنِ بستهٔ وب به سایت", "done": "تمام شد"}
    parts = [p for p in m.split("|") if p]
    if parts and parts[0] == "product3d":
        parts = parts[1:]
    out = []
    for p in parts:
        base = p.split(":", 1)[0]
        if base in fa:
            out.append(fa[base])
        elif base.startswith("bake-albedo"):
            out.append("پختنِ بافتِ رنگ")
        elif base.startswith("bake-normal"):
            out.append("پختنِ نقشهٔ نرمال")
        elif base.startswith("turntable"):
            out.append("رندرِ ویدیوی چرخان %s" % fa_digits(p.split(":", 1)[1]) if ":" in p else "رندرِ ویدیوی چرخان")
        elif base.startswith("lod"):
            out.append("نسخهٔ %s" % p.split(":", 1)[-1])
        elif base.startswith("angle"):
            out.append("رندرِ زاویهٔ %s" % ANGLE_FA.get(p.split(":", 1)[-1], p.split(":", 1)[-1]))
    return ("؛ ".join(dict.fromkeys(out)) or "در حال ساخت")[:300]


def error_fa(raw: str) -> str:
    """خطای خامِ گره ⇐ متنِ فارسیِ قابل‌فهم برای مالک. ورودی: متنِ خطا. خروجی: str."""
    t = (raw or "").strip()
    low = t.lower()
    if "[memory]" in low or "out of memory" in low:
        return "حافظهٔ کارت گرافیک پر شد؛ کیفیت را «پیش‌نویس» بگذارید یا برنامه‌های دیگرِ سرورِ پردازش را ببندید و دوباره بسازید."
    if "[empty]" in low:
        return "مدل از این عکس چیزی نساخت؛ عکسی با پس‌زمینهٔ ساده و محصولِ کامل بگذارید."
    if "[bad_source]" in low:
        return t.replace("[bad_source]", "").strip()             # متنِ فارسیِ p3d_source.TEXTS، خودش کامل است
    if "no_subject" in low or "محصولی پیدا نشد" in t:
        return "در عکس محصولی پیدا نشد؛ عکسی بگذارید که محصول وسطِ کادر و کامل دیده شود."
    if "مهلتِ انتظار" in t:
        return "یک هفته هیچ سرورِ پردازشِ آماده‌ای برای ساختِ مدل نبود و کار از صف بیرون آمد؛ وقتی سرورِ پردازش روشن شد «دوباره بساز» را بزنید."
    if "territory" in low:
        return "مدلِ جایگزین بدونِ تأییدِ قلمرو اجرا نمی‌شود."
    if "isnet" in low or "onnx" in low:
        return "حذفِ پس‌زمینه روی سرورِ پردازش ناموفق بود؛ دوباره امتحان کنید."
    if not t or friendly_errors.is_technical(t):       # متنِ انگلیسی/فنیِ گره به صاحبِ فروشگاه نمی‌رسد
        return "ساختِ مدل ناموفق بود. " + (friendly_errors.friendly(t) if t else "دوباره امتحان کنید.")
    return "ساختِ مدل ناموفق بود: " + t[:220]


def refresh(run: Product3D) -> Product3D:
    """وضعیتِ یک مدل را با کارِ گره هم‌گام می‌کند؛ کارِ تمام‌شده یک بار به سایت آورده می‌شود. ورودی: run. خروجی: run (تازه‌شده)."""
    from apps.compute import queue as QV
    from apps.compute.models import ComputeJob

    if not run.active:
        return run
    job = _job(run.job_uid)
    if job is None:
        _fail(run, "کارِ سرورِ پردازش پیدا نشد (شاید پاک شده).")
        return run
    S = ComputeJob.State
    if job.state == S.COMPLETED:
        if run.state == Product3D.State.INGEST:
            return run
        won = Product3D.objects.filter(pk=run.pk, state__in=(Product3D.State.QUEUED, Product3D.State.RUNNING)).update(state=Product3D.State.INGEST)
        if won:
            run.refresh_from_db()
            try:
                ingest(run, job)
            except Product3DError as exc:
                _fail(run, str(exc))
            except Exception as exc:  # noqa: BLE001
                logger.exception("product3d ingest failed for run %s", run.pk)
                _fail(run, "آوردنِ نتیجه به سایت ناموفق بود: %s" % str(exc)[:160])
        run.refresh_from_db()
        return run
    if job.state == S.FAILED:
        _fail(run, error_fa(job.error))
    elif job.state == S.CANCELLED:
        run.state, run.message = Product3D.State.CANCELLED, "لغو شد"
        run.save(update_fields=["state", "message", "updated_at"])
    elif job.state == S.QUEUED:
        try:
            text = str(QV.one(job).get("status_text") or "")
        except Exception:  # noqa: BLE001
            text = ""
        run.state, run.progress, run.message = Product3D.State.QUEUED, 0.0, (waiting_text(run.engine) or text or "در صف — منتظرِ سرورِ پردازش")[:300]
        run.save(update_fields=["state", "progress", "message", "updated_at"])
    else:
        run.state, run.progress, run.message = Product3D.State.RUNNING, float(job.progress or 0.0), _label(job.message)
        if job.node_id and not run.node_name:
            run.node_name = job.node.name
        run.save(update_fields=["state", "progress", "message", "node_name", "updated_at"])
    return run


def _fail(run: Product3D, message: str) -> None:
    """مدل را ناموفق ثبت می‌کند. ورودی: run، پیامِ فارسی."""
    run.state, run.error, run.message = Product3D.State.FAILED, message, "ناموفق"
    run.save(update_fields=["state", "error", "message", "updated_at"])


def cancel(run: Product3D) -> Product3D:
    """ساختِ فعال را لغو می‌کند و کارِ گره را هم. ورودی: run. خروجی: run."""
    from apps.compute import services as SV

    if not run.active:
        return run
    job = _job(run.job_uid)
    if job is not None and not job.final:
        SV.cancel(job, "لغو از صفحهٔ مدلِ سه‌بعدی")
    run.state, run.message = Product3D.State.CANCELLED, "لغو شد"
    run.save(update_fields=["state", "message", "updated_at"])
    return run


def delete_run(run: Product3D) -> None:
    """مدل، فایل‌های سایت، درخواست‌های دریافت و (دم‌دستی) داراییِ روی سرورِ پردازش را پاک می‌کند. ورودی: run."""
    from apps.compute import services as SV

    cancel(run)
    key, node = run.asset_key, run.node_name
    if run.state != Product3D.State.CANCELLED or run.files:
        try:
            SV.enqueue(KIND_DROP, {"key": key}, {}, store=run.store, origin="product3d", priority=120, node=node, dedupe=False, require_online=False,
                       timeout_s=600)
        except Exception:  # noqa: BLE001 — نبودِ گره نباید حذف را بخواباند؛ دارایی‌های بی‌صاحب را گره خودش جارو می‌کند
            logger.info("product3d: drop job for %s was not queued", key)
    shutil.rmtree(media_root() / run.dir_rel, ignore_errors=True)
    run.delete()


# ------------------------------------------------------------------ آوردنِ نتیجه

def _sha256(path: Path) -> str:
    """SHA-256 ِ فایل (تکه‌تکه). ورودی: path. خروجی: str."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _take(job, name: str, dest: Path, big: dict) -> Path:
    """یک خروجیِ کارِ گره را به پوشهٔ مدل می‌برد؛ اگر گره اندازه/sha256 داده بود سنجیده می‌شود. ورودی: job، نام، پوشه، big. خروجی: مسیرِ نهایی."""
    from apps.compute import services as SV

    src = SV.output_path(job, name)
    if not src.is_file() or src.stat().st_size <= 0:
        raise Product3DError("فایلِ «%s» از سرورِ پردازش نرسید." % name)
    meta = big.get(name) or {}
    if meta.get("bytes") and int(meta["bytes"]) != src.stat().st_size:
        raise Product3DError("اندازهٔ «%s» با اعلامِ سرورِ پردازش نمی‌خواند." % name)
    if meta.get("sha256") and _sha256(src) != str(meta["sha256"]).lower():
        raise Product3DError("فایلِ «%s» سالم نرسید." % name)
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / name
    shutil.move(str(src), str(out))
    return out


def ingest(run: Product3D, job) -> None:
    """کارِ گره تمام شد: گزارش و بستهٔ وب را به سایت می‌آورد. ورودی: run، job. اثر: فایل‌ها در MEDIA_ROOT، به‌روزرسانیِ run."""
    from apps.compute import services as SV

    meta = (job.result or {}).get("meta") or {}
    big = meta.get("big") or {}
    dest = media_root() / run.dir_rel
    try:
        doc = json.loads(SV.output_path(job, "result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Product3DError("گزارشِ ساخت (result.json) از سرورِ پردازش نرسید.") from exc
    table = doc.get("files") or {}
    delivered = (meta.get("delivered") or [])
    files: dict = {}
    free = shutil.disk_usage(media_root()).free
    for name, info in table.items():
        if not isinstance(info, dict) or os.path.basename(name) != name or name.startswith("."):
            continue                                                    # نامِ مشکوک (مسیر/نقطه‌دار): نه ذخیره می‌شود و نه در جدول می‌آید
        if name in delivered or SV.output_path(job, name).is_file():
            if name != "result.json" and free - int(info.get("bytes") or 0) < DISK_RESERVE:
                files[name] = {**info, "where": "node", "why": "disk"}
                continue
            try:
                p = _take(job, name, dest, big)
                free -= p.stat().st_size
                files[name] = {**info, "where": "site", "rel": "%s/%s" % (run.dir_rel, name)}
            except Product3DError:
                if name in ("web.glb", "poster.jpg"):
                    raise
                files[name] = {**info, "where": "node"}
        else:
            files[name] = {**info, "where": "node"}
    run.result = {k: v for k, v in doc.items() if k != "files"}
    run.result["node_assets_ok"] = bool(meta.get("assets_kept"))
    run.files = files
    if job.node_id:
        run.node_name = job.node.name
    run.state, run.progress, run.message, run.error = Product3D.State.READY, 1.0, "آماده", ""
    qc = (run.result.get("qc") or {})
    if qc.get("verdict_fa"):
        run.message = ("آماده — " + qc["verdict_fa"])[:300]
    if qc.get("verdict") == "failed":
        # مدلِ خراب: گزارش و پیش‌نمایش می‌ماند تا دلیل دیده شود، ولی «آماده» نیست (نه انتشار، نه کتابخانه، نه صحنه)
        why = " ".join(str(i.get("text") or "") for i in qc.get("issues") or [] if i.get("level") == "bad")
        run.state, run.message = Product3D.State.FAILED, "ناموفق"
        run.error = ("مدل ساخته شد ولی خراب است و منتشر نمی‌شود. " + why + " عکسِ بهتری بگذارید یا مدلِ جایگزین را امتحان کنید.").replace("  ", " ")
    run.save()
    shutil.rmtree(SV.job_root(job), ignore_errors=True)


# ------------------------------------------------------------------ دریافتِ فایل‌های بزرگ

def request_pull(run: Product3D, names: list[str]) -> Product3DPull:
    """فایل‌های روی سرورِ پردازش را به سایت می‌آورد (برای چند روز). ورودی: run، نام‌ها. خروجی: Product3DPull. خطا: Product3DError.

    اگر همهٔ آن نام‌ها از قبل روی سایت‌اند یا درخواستِ فعالِ هم‌ارزی هست همان برمی‌گردد.
    """
    from apps.compute import services as SV

    if run.state != Product3D.State.READY:
        raise Product3DError("مدل هنوز آماده نیست.")
    names = [n for n in dict.fromkeys(names or []) if n in (run.files or {}) and run.files[n].get("where") == "node"]
    if not names:
        raise Product3DError("فایلِ خواسته‌شده روی سرورِ پردازش پیدا نشد (یا از قبل روی سایت است).")
    active = run.pulls.filter(state__in=Product3DPull.ACTIVE).first()
    if active and set(names) <= set(active.names):
        return active
    ready = run.pulls.filter(state=Product3DPull.State.READY, expires_at__gt=timezone.now()).first()
    if ready and set(names) <= set(ready.files):
        return ready
    pull = Product3DPull.objects.create(model=run, names=names, message="در صفِ انتقال")
    payload = {"key": run.asset_key, "names": names}
    try:
        job = SV.enqueue(KIND_FETCH, payload, {}, store=run.store, origin="product3d", priority=50, node=run.node_name, dedupe=False, require_online=False,
                         timeout_s=3600, max_attempts=3)
    except Exception as exc:  # noqa: BLE001
        pull.delete()
        raise Product3DError("درخواستِ دریافت ثبت نشد: %s" % str(exc)[:160], 503, "no_node") from exc
    pull.job_uid = str(job.uid)
    pull.save(update_fields=["job_uid", "updated_at"])
    return pull


def refresh_pull(pull: Product3DPull) -> Product3DPull:
    """وضعیتِ درخواستِ دریافت را با کارِ گره هم‌گام می‌کند و فایل‌های رسیده را در پوشهٔ pull<id> می‌گذارد. ورودی: pull. خروجی: pull."""
    from apps.compute import services as SV
    from apps.compute.models import ComputeJob

    if not pull.active:
        return pull
    job = _job(pull.job_uid)
    if job is None:
        pull.state, pull.error = Product3DPull.State.FAILED, "کارِ انتقال پیدا نشد."
        pull.save(update_fields=["state", "error", "updated_at"])
        return pull
    S = ComputeJob.State
    if job.state == S.COMPLETED:
        big = ((job.result or {}).get("meta") or {}).get("big") or {}
        dest = media_root() / pull.model.dir_rel / ("pull%d" % pull.pk)
        files = {}
        try:
            for name in pull.names:
                if SV.output_path(job, name).is_file():
                    p = _take(job, name, dest, big)
                    files[name] = {"rel": "%s/pull%d/%s" % (pull.model.dir_rel, pull.pk, name), "bytes": p.stat().st_size}
            if not files:
                raise Product3DError("فایل‌ها از سرورِ پردازش نرسیدند (شاید روی آن پاک شده‌اند).")
            pull.files, pull.state, pull.progress, pull.message = files, Product3DPull.State.READY, 1.0, "آمادهٔ دانلود"
            pull.expires_at = timezone.now() + timedelta(days=PULL_TTL_DAYS)
        except Product3DError as exc:
            pull.state, pull.error, pull.message = Product3DPull.State.FAILED, str(exc), "ناموفق"
        pull.save()
        shutil.rmtree(SV.job_root(job), ignore_errors=True)
    elif job.state == S.FAILED:
        pull.state, pull.error, pull.message = Product3DPull.State.FAILED, (job.error or "انتقال ناموفق بود.")[:300], "ناموفق"
        pull.save(update_fields=["state", "error", "message", "updated_at"])
    elif job.state == S.CANCELLED:
        pull.state, pull.message = Product3DPull.State.FAILED, "لغو شد"
        pull.save(update_fields=["state", "message", "updated_at"])
    elif job.state == S.QUEUED:
        pull.state, pull.message = Product3DPull.State.QUEUED, "در صف — منتظرِ روشن‌شدنِ سرورِ پردازشِ نگه‌دارندهٔ فایل‌ها"
        pull.save(update_fields=["state", "message", "updated_at"])
    else:
        pull.state, pull.progress, pull.message = Product3DPull.State.RUNNING, float(job.progress or 0.0), "در حالِ انتقال از سرورِ پردازش"
        pull.save(update_fields=["state", "progress", "message", "updated_at"])
    return pull


def sweep() -> dict:
    """نگهبانِ دوره‌ای: درخواست‌های دریافتِ منقضی را پاک می‌کند؛ مدل‌های فعال را هم‌گام می‌کند (نتیجه بی‌حضورِ کاربر هم بیاید). خروجی: آمار."""
    n_exp = n_ref = 0
    now = timezone.now()
    for pull in Product3DPull.objects.filter(state=Product3DPull.State.READY, expires_at__lt=now):
        shutil.rmtree(media_root() / pull.model.dir_rel / ("pull%d" % pull.pk), ignore_errors=True)
        pull.state, pull.files = Product3DPull.State.EXPIRED, {}
        pull.save(update_fields=["state", "files", "updated_at"])
        n_exp += 1
    for run in Product3D.objects.filter(state__in=Product3D.ACTIVE).order_by("updated_at")[:40]:
        try:
            refresh(run)
            n_ref += 1
        except Exception:  # noqa: BLE001
            logger.exception("product3d sweep: refresh failed for %s", run.pk)
    for pull in Product3DPull.objects.filter(state__in=Product3DPull.ACTIVE)[:40]:
        try:
            refresh_pull(pull)
        except Exception:  # noqa: BLE001
            logger.exception("product3d sweep: pull refresh failed for %s", pull.pk)
    return {"expired": n_exp, "refreshed": n_ref}


# ------------------------------------------------------------------ استفاده در NM

def _site_file(run: Product3D, name: str) -> Path | None:
    """مسیرِ دیسکیِ فایلِ سایتِ مدل (اگر روی سایت است و وجود دارد). ورودی: run، نام. خروجی: Path | None."""
    info = (run.files or {}).get(name) or {}
    if info.get("where") != "site" or not info.get("rel"):
        return None
    p = media_root() / info["rel"]
    return p if p.is_file() else None


def add_to_library(run: Product3D, user) -> dict:
    """زاویه‌ها و تصویرِ قهرمان را به «کتابخانهٔ عکسِ فروشگاه» (ادیتورِ عکس، سطلِ رسانهٔ ادیتور ⇐ پوستر/ریل) و ویدیوی چرخان را به سطلِ ویدیوی ادیتور می‌افزاید.

    هر بار فقط موارد تازه اضافه می‌شود (run.result["library"] ردِ آن‌هاست). ورودی: run، user. خروجی: dict {photos: [id]، video: id|None}.
    خطا: Product3DError اگر مدل آماده نیست یا زاویه‌ای روی سایت نیست.
    """
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.photoedit import services as PS

    if run.state != Product3D.State.READY:
        raise Product3DError("مدل هنوز آماده نیست.")
    lib = dict((run.result or {}).get("library") or {})
    done = set(lib.get("photos_done") or [])
    photos = list(lib.get("photos") or [])
    for key in ("front", "left34", "right34", "top"):
        name = "angle_%s.jpg" % key
        p = _site_file(run, name)
        if p is None or name in done:
            continue
        up = SimpleUploadedFile("%s-%s.jpg" % (run.title or "model", key), p.read_bytes(), content_type="image/jpeg")
        try:
            asset = PS.add_upload(run.store, user, up, title="%s — %s" % (run.title or "مدل", ANGLE_FA[key]))
        except PS.PhotoError as exc:
            raise Product3DError("افزودن به کتابخانهٔ عکس ناموفق بود: %s" % str(exc)[:160]) from exc
        if run.product_id and not asset.product_id:
            asset.product = run.product
            asset.save(update_fields=["product", "updated_at"])
        photos.append(asset.pk)
        done.add(name)
    video_id = lib.get("video")
    mp4 = _site_file(run, "turntable.mp4")
    if mp4 is not None and not video_id:
        video_id = _add_video(run, mp4)
    if not photos and not video_id:
        raise Product3DError("زاویه‌ها روی سایت نیست (دیسکِ سایت کم بود یا ساخت بدونِ رندر بود)؛ از «دریافتِ فایل‌ها» استفاده کنید.")
    run.result = dict(run.result or {}, library={"photos": photos, "photos_done": sorted(done), "video": video_id})
    run.save(update_fields=["result", "updated_at"])
    return {"photos": photos, "video": video_id}


def _add_video(run: Product3D, path: Path) -> int | None:
    """ویدیوی چرخان ⇐ ردیفِ UploadedVideo ِ فروشگاه (سطلِ رسانهٔ ادیتور). ورودی: run، مسیرِ MP4. خروجی: شناسه | None."""
    try:
        from apps.content.editor_project import _probe
        from apps.content.models import UploadedVideo
        from services.media import files as media

        facts = _probe(path)
        up = UploadedVideo(store=run.store, title=("%s — چرخش ۳۶۰°" % (run.title or "مدل"))[:200], state=UploadedVideo.State.READY,
                           duration=float(facts.get("duration") or 0), has_audio=False,
                           facts={"readable": True, "duration": facts.get("duration"), "has_audio": False, "width": facts.get("width"),
                                  "height": facts.get("height"), "fps": facts.get("fps"), "source": "product3d", "run": run.pk})
        media.store(up.video, path, name="%s/lib_%s" % (run.dir_rel, path.name))
        up.save()
        return up.pk
    except Exception:  # noqa: BLE001 — نبودِ ویدیو نباید زاویه‌ها را از کتابخانه بیندازد
        logger.exception("product3d: video could not be added to the editor bin for run %s", run.pk)
        return None


def register_up3d_prop(run: Product3D) -> dict:
    """مدل را به‌صورتِ دارایی (kind=product, builder=file) در «بسته‌های داراییِ» ویدیوی سه‌بعدی (up3d) نصب می‌کند تا در صحنه‌ها قابلِ‌گذاشتن باشد.

    GLB ِ سبکِ سایت (web.glb) با ابعادِ واقعی (متر) در manifest می‌رود. ورودی: run. خروجی: dict {pack، asset_id}. خطا: Product3DError.
    """
    from up3d import packs

    glb = _site_file(run, "web.glb")
    if run.state != Product3D.State.READY or glb is None:
        raise Product3DError("برای استفاده در صحنه‌ها، مدلِ وبِ (GLB) باید روی سایت باشد.")
    size = [float(x) / 100.0 for x in ((run.result or {}).get("qc", {}).get("metrics", {}).get("size_cm") or [8, 8, 15])]
    dims = [max(0.01, round(size[0], 4)), max(0.01, round(size[1], 4)), max(0.01, round(size[2], 4))]
    aid = "p3d_%d_%d" % (run.store_id, run.pk)
    manifest = {"id": aid, "kind": "product", "version": 1, "builder": "file", "file": "model.glb", "dimensions": dims,
                "name": {"fa": ("مدلِ سه‌بعدی — %s" % (run.title or run.pk))[:80], "en": ("3D model - %s" % (run.title or run.pk))[:80]},
                "description": {"fa": "ساخته‌شده از عکسِ محصول در «مدل سه‌بعدی از عکس»", "en": "Built from a product photo (NM Product 3D)"},
                "grasp": {"height": 0.4, "radius": round(max(dims[0], dims[1]) / 2, 4), "azimuth": 35, "tilt": 8, "preset": "grip", "curl": 1.0},
                "license": "generated by the store from its own product photo"}
    with tempfile.TemporaryDirectory() as tmp:
        zp = os.path.join(tmp, "pack.zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("pack.json", json.dumps({"id": "nm_product3d_%d" % run.store_id, "name": "مدل‌های سه‌بعدیِ محصولاتِ فروشگاه"}, ensure_ascii=False))
            z.writestr("%s/manifest.json" % aid, json.dumps(manifest, ensure_ascii=False))
            z.write(glb, "%s/model.glb" % aid)
        try:
            rep = packs.install_zip(zp, pack_id="nm_product3d_%d" % run.store_id, name="مدل‌های سه‌بعدیِ محصولاتِ فروشگاه", replace=True)
        except packs.PackError as exc:
            raise Product3DError("نصبِ دارایی ناموفق بود: %s" % str(exc)[:200]) from exc
    run.result = dict(run.result or {}, up3d={"asset_id": aid, "pack": "nm_product3d_%d" % run.store_id})
    run.save(update_fields=["result", "updated_at"])
    return {"asset_id": aid, "pack": "nm_product3d_%d" % run.store_id, "report": rep if isinstance(rep, dict) else {}}


def set_public(run: Product3D, on: bool) -> Product3D:
    """نمایشِ عمومی را روشن/خاموش می‌کند (فقط وقتی GLB روی سایت باشد روشن می‌شود). ورودی: run، on. خروجی: run. خطا: Product3DError."""
    if on and (run.state != Product3D.State.READY or _site_file(run, "web.glb") is None):
        raise Product3DError("برای نمایشِ عمومی مدلِ وب (GLB) باید آماده و روی سایت باشد.")
    run.is_public = bool(on)
    run.save(update_fields=["is_public", "updated_at"])
    return run


def public_base() -> str:
    """نشانیِ پایهٔ سایت برای ساختنِ پیوند، QR و کدِ جاسازی. خروجی: str بدونِ اسلشِ پایان ('' ⇒ نسبی).

    NM این نشانی را در settings.UPMARKET_PUBLISHING["PUBLIC_BASE_URL"] نگه می‌دارد (از .env)؛ settings.PUBLIC_BASE_URL ِ جدا فقط اگر
    کسی گذاشته باشد (مثلاً آزمون‌ها) اولویت دارد. پیش از این اصلاح فقط settings.PUBLIC_BASE_URL خوانده می‌شد و روی سرورِ زنده خالی بود
    (کدِ جاسازیِ «برای سایت‌های دیگر» نسبی بود و QR ِ کاتالوگ ساخته نمی‌شد).
    """
    raw = getattr(settings, "PUBLIC_BASE_URL", "") or (getattr(settings, "UPMARKET_PUBLISHING", {}) or {}).get("PUBLIC_BASE_URL", "")
    return str(raw or "").strip().rstrip("/")


def public_view_urls(store, product_ids) -> dict:
    """نشانیِ کاملِ نمایشگرِ عمومیِ تازه‌ترین مدلِ «آماده و عمومی»ِ هر محصول (برای QR ِ کاتالوگ و جاهای چاپی).

    ورودی: store، product_ids (شناسه‌ها). خروجی: dict {شناسهٔ محصول: "https://…/api/v1/p3d/<token>/view/"}؛ اگر PUBLIC_BASE_URL نشانیِ کامل
    (http/https) نباشد خالی است — QR با نشانیِ نسبی اسکن‌شدنی نیست.
    """
    base = public_base()
    ids = [int(i) for i in (product_ids or []) if str(i).isdigit()]
    if not ids or not base.startswith(("http://", "https://")):
        return {}
    out: dict = {}
    for run in (Product3D.objects.filter(store=store, product_id__in=ids, is_public=True, state=Product3D.State.READY)
                .order_by("product_id", "-created_at").only("product_id", "token", "files")):
        if run.product_id not in out and ((run.files or {}).get("web.glb") or {}).get("rel"):
            out[run.product_id] = "%s/api/v1/p3d/%s/view/" % (base, run.token)
    return out


def embed_snippets(run: Product3D) -> dict:
    """کدهای جاسازی برای سایتِ فروشگاه/لندینگ/کاتالوگ. ورودی: run. خروجی: dict {view_url، iframe، model_viewer}."""
    base = public_base()
    view = "%s/api/v1/p3d/%s/view/" % (base, run.token)
    glb = media_url(((run.files or {}).get("web.glb") or {}).get("rel")) or ""
    usdz = media_url(((run.files or {}).get("web.usdz") or {}).get("rel")) or ""
    poster = media_url(((run.files or {}).get("poster.jpg") or {}).get("rel")) or ""
    iframe = '<iframe src="%s" title="%s" loading="lazy" style="width:100%%;height:480px;border:0" allow="xr-spatial-tracking; fullscreen"></iframe>' % (
        view, (run.title or "مدل سه‌بعدی").replace('"', "'"))
    mv = ('<script type="module" src="%s/api/v1/p3d/model-viewer.min.js"></script>\n<model-viewer src="%s%s" %s poster="%s%s" alt="%s" camera-controls auto-rotate '
          'ar ar-modes="webxr scene-viewer quick-look" shadow-intensity="1" loading="lazy" style="width:100%%;height:480px"></model-viewer>' % (
              base, base, glb, ('ios-src="%s%s"' % (base, usdz)) if usdz else "", base, poster, (run.title or "مدل سه‌بعدی").replace('"', "'")))
    return {"view_url": view, "iframe": iframe, "model_viewer": mv}


# ------------------------------------------------------------------ شکلِ خروجی

def _file_rows(run: Product3D) -> list[dict]:
    """فهرستِ فایل‌های مدل برای پنل: نام، برچسبِ فارسی، اندازه، جایگاه (سایت/سرورِ پردازش)، نشانی. ورودی: run. خروجی: list."""
    rows = []
    pull_files: dict = {}
    for pl in run.pulls.filter(state=Product3DPull.State.READY, expires_at__gt=timezone.now()):
        pull_files.update(pl.files or {})
    for name, info in sorted((run.files or {}).items()):
        where = info.get("where") or "node"
        url = media_url(info.get("rel")) if where == "site" else None
        if where == "node" and name in pull_files:
            url, where = media_url(pull_files[name]["rel"]), "pulled"
        rows.append({"name": name, "label": FILE_LABELS.get(name, name), "bytes": int(info.get("bytes") or 0), "role": info.get("role") or "other", "where": where,
                     "url": url, "why": info.get("why") or ""})
    return rows


def pull_dict(p: Product3DPull) -> dict:
    """یک درخواستِ دریافت برای پنل. ورودی: pull. خروجی: dict."""
    return {"id": p.pk, "state": p.state, "state_label": p.get_state_display(), "progress": p.progress, "message": p.message, "error": p.error, "names": p.names,
            "expires_at": p.expires_at.isoformat() if p.expires_at else None}


def can_use_up3d(user) -> bool:
    """آیا این کاربر می‌تواند مدل را در «ویدیوی سه‌بعدی» (up3d) بگذارد؟ ابزارِ up3d و فهرستِ بسته‌های داراییِ آن سراسری است و API اش
    فقط برای مدیرِ سامانه (is_staff) باز است؛ پس تا وقتی up3d برای هر فروشگاه جدا نشده، این دکمه هم فقط برای مدیر است
    (وگرنه صاحبِ فروشگاه چیزی نصب می‌کرد که خودش نمی‌توانست ببیند و مدیر محصولاتِ همهٔ فروشگاه‌ها را در یک فهرست می‌دید).
    ورودی: user. خروجی: bool.
    """
    return bool(user is not None and getattr(user, "is_staff", False))


def run_dict(run: Product3D, *, detail: bool = True, user=None) -> dict:
    """یک مدل برای پنل (فهرست: سبک؛ جزئیات: با QC، فایل‌ها، کدهای جاسازی). ورودی: run، detail، user (برای دسترسیِ up3d). خروجی: dict."""
    qc = (run.result or {}).get("qc") or {}
    d = {"id": run.pk, "title": run.title, "state": run.state, "state_label": run.get_state_display(), "active": run.active, "engine": run.engine,
         "engine_label": ENGINES.get(run.engine, {}).get("label", run.engine), "quality": run.quality, "progress": run.progress, "message": run.message, "error": run.error,
         "product_id": run.product_id, "created_at": run.created_at.isoformat(), "is_public": run.is_public, "token": run.token, "attempt": run.attempt,
         "parent": run.parent_id, "score": qc.get("score"), "verdict": qc.get("verdict"), "verdict_fa": qc.get("verdict_fa"),
         "poster": media_url(((run.files or {}).get("poster.jpg") or {}).get("rel")) or (media_url(run.photos[0]["rel"]) if run.photos else None)}
    if not detail:
        return d
    alt = "hunyuan" if run.engine == "triposr" else "triposr"
    alt_ready = engine_ready(alt)
    d.update({
        "params": run.params, "photos": [{"url": media_url(p["rel"]), "name": p.get("name"), "w": p.get("w"), "h": p.get("h"), "source": p.get("source"), "note": p.get("note", "")} for p in run.photos or []],
        "qc": qc, "files": _file_rows(run), "glb_url": media_url(((run.files or {}).get("web.glb") or {}).get("rel")),
        "usdz_url": media_url(((run.files or {}).get("web.usdz") or {}).get("rel")),
        "turntable_url": media_url(((run.files or {}).get("turntable.mp4") or {}).get("rel")),
        "angles": [{"key": k, "label": ANGLE_FA[k], "url": media_url(((run.files or {}).get("angle_%s.jpg" % k) or {}).get("rel"))} for k in ("front", "left34", "right34", "top")
                   if ((run.files or {}).get("angle_%s.jpg" % k) or {}).get("rel")],
        "timings": (run.result or {}).get("timings"), "build": (run.result or {}).get("build"), "infer": (run.result or {}).get("infer"),
        "photo_quality": (run.result or {}).get("photos"), "library": (run.result or {}).get("library"), "up3d": (run.result or {}).get("up3d"),
        "pulls": [pull_dict(p) for p in run.pulls.order_by("-created_at")[:5]], "embed": embed_snippets(run) if run.state == Product3D.State.READY else None,
        "alt_engine": alt,
        "alt_ready": alt_ready,
        "can_retry_alt": run.state in (Product3D.State.READY, Product3D.State.FAILED) and alt_ready,
        "alt_wait": "" if alt_ready else ENGINE_NOT_READY_TEXT.format(label=ENGINES[alt]["label"], default=ENGINES["triposr"]["label"]),
        "actions_ready": run.state == Product3D.State.READY,
        "can_up3d": can_use_up3d(user),
    })
    return d


def public_dict(run: Product3D) -> dict:
    """نمای عمومیِ مدل (بی‌دادهٔ داخلی): عنوان، نشانی‌های GLB/USDZ/پوستر، اندازهٔ واقعی. ورودی: run. خروجی: dict."""
    f = run.files or {}
    return {"title": run.title, "glb": media_url((f.get("web.glb") or {}).get("rel")), "usdz": media_url((f.get("web.usdz") or {}).get("rel")),
            "poster": media_url((f.get("poster.jpg") or {}).get("rel")), "turntable": media_url((f.get("turntable.mp4") or {}).get("rel")),
            "size_cm": ((run.result or {}).get("qc") or {}).get("metrics", {}).get("size_cm"), "token": run.token}
