"""منطقِ تامنیل‌ساز: ورودی‌ها از فروشگاه ⇒ ساخت (پیش‌نمایش/کامل/نسخه‌های A-B) ⇒ ذخیره، تاریخچه، دانلود، ادیتور عکس.

رندر (``render.py``) خالص است؛ این‌جا همه‌چیزِ وابسته به Django و فایل است: خواندنِ عکس‌ها (کتابخانهٔ ادیتورِ عکس)، رنگ و لوگوی برند،
برشِ سوژه (``cutout``)، پس‌زمینهٔ هوش مصنوعی (``aibg``) و فایل‌های خروجی زیرِ ``MEDIA_ROOT/thumbs/``.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: ThumbError، brand_kit، prepare_inputs، render_spec، clean، preview، variation_plan، default_title،
# render_thumbnail و 18 مورد دیگر
# وابسته به: photoedit، photoedit.brand، photoedit.models، photoedit.ops، photoedit.psd، photoedit.services،
# products.models و 13 مورد دیگر
# توسط: mascot.management.commands.mascot_demo، mascot.services، mktplan.producers، mktplan.runner، thumbs.ideation،
# thumbs.management.commands.thumbs_demo، thumbs.tasks و 1 مورد دیگر
# آزمون‌ها: mascot.tests_integration، thumbs.tests_aibg، thumbs.tests_api، thumbs.tests_fixes و 1 مورد دیگر
from __future__ import annotations

import base64
import copy
import io
import logging
import re
import shutil
import threading
import time
import uuid
import zipfile
from pathlib import Path

from django.utils import timezone
from PIL import Image

from apps.photoedit import brand as photo_brand
from apps.photoedit import ops
from apps.photoedit import services as photo
from apps.photoedit.models import PhotoAsset
from services.imaging.preprocess import flatten

from . import aibg, cutout, hooks, palette
from . import primitives as P
from . import formats as F
from . import render as R
from . import typo
from .models import IdeaSet, Thumbnail
from .styles import STYLES

logger = logging.getLogger(__name__)

MAX_VARIANTS = 6
PREVIEW_WIDTH = 720
THUMB_SIDE = 480
KEEP_IDEA_SETS = 30
MAX_ITEMS_PER_STORE = 120
#: بیشترین کاورِ یک بار ساختنِ «سریِ هم‌شکل» (هر کدام یک رندرِ کامل است)
SERIES_MAX = 12
_render_slots = threading.BoundedSemaphore(2)

STATE_FA = {"READY": "آماده", "WAITING_BG": "منتظرِ پس‌زمینهٔ هوش مصنوعی", "FAILED": "ناموفق"}


class ThumbError(Exception):
    """متنش برای کاربر است."""


# ───────────────────────────── برند و ورودی‌ها

def brand_kit(store) -> dict:
    """کیتِ برندِ فروشگاه برای تامنیل: رنگ‌ها، لوگو و فونت‌های مؤثر.
    ورودی: store؛ خروجی: dict.
    فراخوانی‌ها: palette.brand_colors_of، photo_brand.effective، _logo_path.
    """
    kit = photo_brand.effective(store, None) or {}
    colors = palette.brand_colors_of(store.colors, kit.get("colors"))
    return {"colors": colors, "heading_font": kit.get("heading_font") or "", "tone": kit.get("tone") or "", "kit": kit,
            "has_logo": _logo_path(store, kit) is not None}


def _logo_path(store, kit=None) -> Path | None:
    """مسیرِ فایلِ لوگوی فروشگاه (از کیتِ برند)؛ نبود ⇒ None.
    ورودی: store، kit = None؛ خروجی: Path | None.
    فراخوانی‌ها: photo_brand.logo_asset، photo._store_logo، photo.abs_path.
    """
    logo = photo_brand.logo_asset(store, kit)
    if logo is not None:
        p = photo.abs_path(logo.original)
        if p.is_file():
            return p
    if (kit or {}).get("logo", {}).get("mode") == "none":
        return None
    return photo._store_logo(store)


def product_picture(store, user, product) -> PhotoAsset | None:
    """عکسِ اصلیِ کالا در کتابخانه (اگر هنوز نیست، می‌آوردش)؛ کالای بی‌عکس یا فایلِ خراب ⇒ None.

    برای ایده‌های کاور است: مشتری کالا را انتخاب کرده بود، ولی وسطِ کاور لوگو می‌نشست چون عکس را باید جدا برمی‌داشت (۱۴۰۵/۱۰/۰۹).
    ورودی: store، user، product؛ خروجی: PhotoAsset | None. اثر: شاید یک ردیف در کتابخانهٔ عکس.
    """
    if product is None:
        return None
    img = product.images.order_by("-is_main", "order", "id").first()
    if img is None:
        return None
    try:
        return photo.add_ref(store, user, f"product_image:{img.pk}")[0]
    except photo.PhotoError:
        return None


def attach_picture(store, user, product, result: dict) -> dict:
    """عکسِ خودِ کالا را سوژهٔ همهٔ ایده‌های کاور می‌کند (هم جوابِ فوری، هم جوابی که از صفِ سرورِ پردازش می‌رسد).

    ورودی: store، user، product (یا None)، result ِ ideation.ideate؛ خروجی: همان result. پنل اگر کاربر عکسِ دیگری گذاشته باشد به آن دست نمی‌زند.
    """
    pic = product_picture(store, user, product)
    if pic is not None:
        result["subject"] = library_row(pic)
        for i in result.get("ideas") or []:
            i["spec_patch"]["subject"] = {**(i["spec_patch"].get("subject") or {}), "asset": pic.pk}
    return result


def _asset(store, asset_id) -> PhotoAsset | None:
    """دارایی را در همین فروشگاه پیدا می‌کند؛ شناسهٔ خالی یا نبود ⇒ None.
    ورودی: store، asset_id؛ خروجی: PhotoAsset | None.
    """
    if not asset_id:
        return None
    return PhotoAsset.objects.filter(store=store, pk=asset_id).first()


def prepare_inputs(store, spec: dict, *, allow_matting: bool = True) -> tuple[R.Inputs, list[str]]:
    """عکس‌های spec را از کتابخانه می‌خواند و سوژه را (اگر لازم) می‌برد. ⇒ (Inputs، یادداشت‌های فارسی)."""
    notes: list[str] = []
    kit = brand_kit(store)
    inp = R.Inputs(brand_colors=kit["colors"], store_name=store.name, heading_font=kit["heading_font"])
    sd = spec["subject"]
    for which, aid in ((1, sd.get("asset")), (2, spec["subject2"].get("asset"))):
        if not aid:
            continue
        asset = _asset(store, aid)
        if asset is None:
            notes.append("یکی از عکس‌های انتخاب‌شده در کتابخانه پیدا نشد.")
            continue
        mode = sd["mode"] if which == 1 else "auto"
        if mode == "photo":
            img, is_cut, note = cutout.load_asset(asset), False, ""
            if img is not None and P.is_blank(img):
                img, note = None, cutout.BLANK_NOTE
        else:
            img, is_cut, note = cutout.ensure(store, asset, allow_site=allow_matting)
        if img is None:
            notes.append(note or "فایلِ عکس پیدا نشد.")
            continue
        if note and which == 1 and mode == "cutout":
            notes.append(note)
        if which == 1:
            inp.subject, inp.subject_is_cutout = img, is_cut
        else:
            inp.subject2, inp.subject2_is_cutout = img, is_cut
    bg = spec["background"]
    if bg.get("asset"):
        a = _asset(store, bg["asset"])
        img = cutout.load_asset(a) if a is not None else None
        if img is not None:
            inp.background = flatten(img)                            # PNG ِ شفاف زمینهٔ سیاه نشود
        else:
            notes.append("عکسِ پس‌زمینه در کتابخانه پیدا نشد؛ پس‌زمینهٔ خودکار گذاشته شد.")
    for aid in spec.get("extra_assets") or []:
        a = _asset(store, aid)
        img = cutout.load_asset(a) if a is not None else None
        if img is not None:
            inp.extra.append(img)
    lp = _logo_path(store, kit["kit"])
    if lp is not None:
        try:
            inp.logo = ops.load(lp)
        except Exception:  # noqa: BLE001
            notes.append("لوگوی فروشگاه خوانده نشد.")
    return inp, notes


def render_spec(store, spec: dict, *, scale: float = 1.0, keep_layers: bool = False, allow_matting: bool = True, guides: bool | None = None
                ) -> tuple[R.RenderResult, list[str]]:
    """مشخصاتِ تامنیل را رندر می‌کند: ورودی‌ها را آماده می‌کند (با حذفِ پس‌زمینهٔ اختیاری) و تصویرِ
    نهایی را می‌سازد.
    ورودی: store، spec: dict، scale: float = 1.0، keep_layers: bool = False، allow_matting: bool
    = True، guides: bool | None = None؛ خروجی: tuple[R.RenderResult, list[str]].
    فراخوانی‌ها: prepare_inputs، R.render، copy.deepcopy.
    """
    inp, notes = prepare_inputs(store, spec, allow_matting=allow_matting)
    eff = spec
    if spec["background"]["kind"] in ("photo", "ai") and inp.background is None:
        eff = copy.deepcopy(spec)
        eff["background"]["kind"] = "auto"                       # عکس/تصویرِ هوش مصنوعی هنوز نیست ⇒ موقتاً خودکار
    res = R.render(eff, inp, scale=scale, keep_layers=keep_layers, guides=guides)
    return res, notes + res.warnings


def clean(raw) -> dict:
    """مشخصاتِ خامِ تامنیل را پاک‌سازی و اعتبارسنجی می‌کند؛ برمی‌گرداند مشخصاتِ استاندارد.
    ورودی: raw؛ خروجی: dict.
    خطا: ThumbError؛ فراخوانی‌ها: R.clean_spec، ThumbError.
    """
    try:
        return R.clean_spec(raw, STYLES)
    except R.SpecError as exc:
        raise ThumbError(str(exc)) from exc


# ───────────────────────────── پیش‌نمایش

def preview(store, raw_spec) -> dict:
    """پیش‌نمایشِ سریعِ تامنیل (بدونِ ذخیره): مشخصات را پاک‌سازی و در اندازهٔ کوچک رندر می‌کند.
    ورودی: store، raw_spec؛ خروجی: dict.
    خطا: ThumbError؛ فراخوانی‌ها: clean، R.to_jpeg_bytes، _render_slots.acquire، ThumbError،
    render_spec، _render_slots.release.
    """
    spec = clean(raw_spec)
    fmt = F.get(spec["format"])
    scale = min(1.0, PREVIEW_WIDTH / fmt.w)
    if not _render_slots.acquire(timeout=25):
        raise ThumbError("سرور هم‌اکنون سرگرمِ ساختنِ چند تامنیل است؛ چند ثانیه بعد دوباره امتحان کنید.")
    try:
        res, warnings = render_spec(store, spec, scale=scale)
    finally:
        _render_slots.release()
    data = R.to_jpeg_bytes(res.image, 82)
    return {"image": "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii"), "width": res.size[0], "height": res.size[1],
            "layers": res.layers, "warnings": warnings, "palette": res.palette, "texts": res.texts, "spec": spec}


# ───────────────────────────── نسخه‌های A/B

FONT_ROTATION = ("lalezar", "estedad", "sahel", "vazirmatn")
MOOD_ROTATION = ("vivid", "dark", "warm", "cool", "neon", "light")
#: برای هر حال‌وهوای پایه، سه حال‌وهوای «کاملاً متفاوت». «پرانرژی/گرم/سرد» با رنگِ برند یک پالت می‌سازند و «سینمایی» به «تیره» می‌ماند،
#: پس جایگزین‌ها از شاخه‌های واقعاً جدا (تیره، روشن، نئونی، پرانرژی، لوکس) انتخاب می‌شوند تا نسخه‌های A/B/D/F با چشم هم فرق داشته باشند.
MOOD_ALTS = {
    "vivid": ("dark", "light", "neon"), "warm": ("dark", "light", "neon"), "cool": ("dark", "light", "neon"),
    "dark": ("vivid", "light", "luxury"), "cinema": ("vivid", "light", "neon"), "light": ("dark", "vivid", "neon"),
    "neon": ("vivid", "light", "dark"), "luxury": ("vivid", "light", "neon"),
}


def _font_fa(key: str) -> str:
    """نامِ فارسیِ فونت (بخشِ پیش از « — » در عنوان).
    ورودی: key: str؛ خروجی: str.
    برمی‌گرداند: typo.FONT_CHOICES[key][0].split (' — ')[0]
    """
    return typo.FONT_CHOICES[key][0].split(" — ")[0]


def variation_plan(spec: dict, n: int) -> list[tuple[dict, str]]:
    """نسخهٔ A = همان؛ B = حال‌وهوای دیگر + رنگِ اصلی/دوم جابه‌جا + سوژه آن‌طرف؛ C/E = سبکِ دیگرِ مناسبِ همین قالب؛
    D = فونتِ دیگر + حال‌وهوای سوم؛ F = حال‌وهوای چهارم + فونتِ دیگر.

    هر نسخه دست‌کم یک تغییرِ «درشت» دارد (پالتِ رنگیِ کاملاً دیگر یا سبکِ دیگر)، نه فقط جابه‌جاییِ دو رنگِ نزدیک یا فونتی که شبیهِ قبلی است
    (در چیدمانِ‌های با سوژهٔ وسطی همین‌ها نسخه‌ها را یکی می‌کرد)."""
    n = max(1, min(MAX_VARIANTS, int(n or 1)))
    has2 = bool(spec["subject2"].get("asset"))
    alts = [s for s in hooks.preferred_styles(spec["format"]) if s != spec["style"] and s in STYLES and (not STYLES[s].needs_second or has2)]
    plans: list[tuple[dict, str]] = [(copy.deepcopy(spec), "نسخهٔ اصلی")]

    def derive(**changes):
        """از مشخصات یک نسخهٔ کپی با تغییرهای داده‌شده (مسیرِ نقطه‌دار ⇒ مقدار) می‌سازد.
        ورودی: **changes؛ خروجی: مقدارِ sp.
        فراخوانی‌ها: copy.deepcopy.
        """
        sp = copy.deepcopy(spec)
        for path, val in changes.items():
            node = sp
            keys = path.split("__")
            for k in keys[:-1]:
                node = node[k]
            node[keys[-1]] = val
        return sp

    base_var = int(spec["colors"].get("variation") or 0)
    seed = int(spec.get("seed", 1))
    base_mood = spec["colors"].get("mood") or STYLES[spec["style"]].mood
    moods = (base_mood,) * 3 if palette.theme_known(base_mood) else MOOD_ALTS.get(base_mood, ("dark", "light", "neon"))     # تمِ انتخابی را نسخه‌ها عوض نمی‌کنند
    cur = spec["font"] if spec["font"] != typo.AUTO_FONT else STYLES[spec["style"]].font

    def font_after(k: int) -> str:
        """k-امین فونتِ بعد از فونتِ فعلی در چرخهٔ FONT_ROTATION (برای نسخه‌های A/B).
        ورودی: k: int؛ خروجی: str.
        """
        i = FONT_ROTATION.index(cur) if cur in FONT_ROTATION else -1
        return FONT_ROTATION[(i + k) % len(FONT_ROTATION)]

    for i in range(1, n):
        if i == 1:
            m = moods[0]
            plans.append((derive(colors__mood=m, colors__variation=base_var + 1, seed=seed + 7),
                          f"حال‌وهوای «{palette.mood_title(m)}»؛ رنگ‌ها جابه‌جا شد و سوژه آن‌طرف رفت"))
        elif i in (2, 4) and alts:
            alt = alts[(0 if i == 2 else 1) % len(alts)]
            plans.append((derive(style=alt, colors__variation=(0 if i == 2 else 1) + base_var, seed=seed + i), f"سبکِ «{STYLES[alt].title}»"))
        elif i == 3:
            nxt, m = font_after(1), moods[1]
            plans.append((derive(font=nxt, colors__mood=m, colors__variation=base_var + 2, seed=seed + 13),
                          f"فونتِ «{_font_fa(nxt)}» با حال‌وهوای «{palette.mood_title(m)}»"))
        else:
            nxt, m = font_after(2), moods[2]
            plans.append((derive(font=nxt, colors__mood=m, seed=seed + 19 + i, colors__variation=base_var + i),
                          f"حال‌وهوای «{palette.mood_title(m)}» با فونتِ «{_font_fa(nxt)}»"))
    return plans


# ───────────────────────────── ساخت و ذخیره

def default_title(spec: dict) -> str:
    """عنوانِ پیش‌فرضِ تامنیل از متنِ عنوان یا عنوانِ سبک (حداکثر ۸۰ نویسه).
    ورودی: spec: dict؛ خروجی: str.
    """
    t = typo.plain(spec["content"].get("title", ""))
    return (t or STYLES[spec["style"]].title)[:80]


def _write_files(t: Thumbnail, img: Image.Image) -> None:
    """تصویرِ نهایی را در قالبِ تامنیل در پوشهٔ آن می‌نویسد (اصلی و کوچک).
    ورودی: t: Thumbnail، img: Image.Image.
    اثر: نوشتن در دیتابیس؛ نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: photo.abs_path، d.mkdir،
    io.BytesIO، img.save، R.to_jpeg_bytes، th.thumbnail.
    """
    fmt = F.get(t.format)
    d = photo.abs_path(t.dir_rel)
    d.mkdir(parents=True, exist_ok=True)
    for old in list(d.glob("final-*")) + list(d.glob("thumb-*")):
        old.unlink(missing_ok=True)
    rev = int(time.time() * 1000)
    png = io.BytesIO()
    img.save(png, "PNG", compress_level=4)
    jpg = R.to_jpeg_bytes(img, 92, fmt.max_kb)
    th = img.copy()
    th.thumbnail((THUMB_SIDE, THUMB_SIDE), Image.Resampling.LANCZOS)
    tb = R.to_jpeg_bytes(th, 82)
    names = {"png": f"final-{rev}.png", "jpg": f"final-{rev}.jpg", "thumb": f"thumb-{rev}.jpg"}
    ops.save_bytes(d / names["png"], png.getvalue())
    ops.save_bytes(d / names["jpg"], jpg)
    ops.save_bytes(d / names["thumb"], tb)
    t.files = {k: f"{t.dir_rel}/{v}" for k, v in names.items()}
    t.width, t.height = img.size
    t.size_bytes = len(jpg)


def _apply_result(t: Thumbnail, res: R.RenderResult, warnings: list[str], *, extra_notes: dict | None = None) -> None:
    """نتیجهٔ رندر (لایه‌ها، متن‌ها، هشدارها) را در یادداشت‌های تامنیل می‌نشاند و فایل‌ها را می‌نویسد.
    ورودی: t: Thumbnail، res: R.RenderResult، warnings: list[str]، extra_notes: dict | None =
    None.
    """
    notes = dict(t.notes or {})
    notes.update({"warnings": warnings, "layers": res.layers, "texts": res.texts, "palette": res.palette})
    notes.update(extra_notes or {})
    t.notes = notes


def render_thumbnail(t: Thumbnail, *, user=None) -> Thumbnail:
    """spec ِ ذخیره‌شده ⇒ فایل‌ها. اگر پس‌زمینهٔ هوش مصنوعی خواسته شده و هنوز نیست، کارِ GPU ثبت می‌شود و تامنیل با پس‌زمینهٔ موقت می‌ماند."""
    spec = clean(t.spec)
    bg = spec["background"]
    extra: dict = {}
    wait = False
    if bg["kind"] == "ai" and not bg["asset"]:
        if not bg.get("job"):
            try:
                prompt, info = aibg.resolve_prompt(t.store, text=(t.notes or {}).get("ai_text", ""), preset=(t.notes or {}).get("ai_preset", ""),
                                                   style=spec["style"], colors=brand_kit(t.store)["colors"], prompt_en=(t.notes or {}).get("ai_prompt", ""),
                                                   look=bg.get("look", ""), theme=palette.theme_key(spec["colors"].get("mood", "")))
                req = aibg.request(t.store, user or t.created_by, prompt_en=prompt, fmt=spec["format"], seed=spec["seed"] * 7919 + 13,
                                   meta={"thumb": t.pk, "look": info.get("look", ""), "theme": info.get("theme", "")}, hints=info.get("hints"))
                bg["job"] = req["job"]
                extra["ai"] = {"prompt": prompt, "engine": req.get("engine", ""), "note": info.get("note", ""), "look": info.get("look", "")}
            except aibg.BgError as exc:
                bg["kind"] = "auto"
                extra["ai"] = {"error": str(exc)}
        wait = bool(bg.get("job"))
    t.spec = spec
    t.bg_job = bg.get("job", "") if wait else ""
    res, warnings = render_spec(t.store, spec, scale=1.0, guides=False)      # خطِ راهنما فقط در پیش‌نمایش است؛ در فایلِ نهایی نمی‌افتد (بازبینیِ ۱۱/۱۳)
    if extra.get("ai", {}).get("error"):
        warnings.append(f"پس‌زمینهٔ هوش مصنوعی ممکن نشد: {extra['ai']['error']} (پس‌زمینهٔ خودکار گذاشته شد)")
    _write_files(t, res.image)
    _apply_result(t, res, warnings, extra_notes=extra)
    t.state = Thumbnail.State.WAITING_BG if wait else Thumbnail.State.READY
    t.message = "پس‌زمینهٔ هوش مصنوعی در صفِ سرورِ پردازش است؛ وقتی آماده شد این تامنیل خودکار کامل می‌شود." if wait else ""
    t.asset = None
    t.save()
    if wait:
        kick_poll(t)
        refresh(t)                       # کارِ هم‌ارزِ قبلاً‌تمام‌شده (کَشِ صف) همین حالا کامل می‌شود
        t.refresh_from_db()
    return t


def is_blank(spec: dict) -> bool:
    """آیا کاور هیچ حرف و هیچ تصویری از خودِ کاربر ندارد؟ (فقط زمینه، نشان و تزئین می‌ماند.)

    ۱۴۰۵/۱۰/۰۹: در چکِ نهایی چنین کاوری «آماده» اعلام شد؛ مشتری با آن کاری نمی‌تواند بکند. قالبی که عکسِ پس‌زمینه یا سوژه دارد، بی‌متن هم درست است.
    ورودی: spec پاک‌شده (خروجیِ clean)؛ خروجی: bool.
    """
    if any(typo.plain(str(v or "")).strip() for v in spec["content"].values()):
        return False
    pictured = spec["background"]["kind"] in ("photo", "ai") or any((spec.get(k) or {}).get("asset") for k in ("subject", "subject2")) or spec.get("extra_assets")
    return not pictured


def create(store, user, raw_spec, *, variants: int = 1, title: str = "", ai: dict | None = None) -> list[Thumbnail]:
    """``variants`` نسخهٔ A/B/C… می‌سازد. ``ai`` = {text, preset, prompt_en}: دستورِ پس‌زمینهٔ هوش مصنوعی (فقط وقتی background.kind = ai)."""
    spec = clean(raw_spec)
    if is_blank(spec):
        raise ThumbError("این کاور هنوز نه متنی دارد و نه عکسی؛ تیتر را بنویسید یا یک عکس انتخاب کنید.")
    if Thumbnail.objects.filter(store=store).count() >= MAX_ITEMS_PER_STORE:
        raise ThumbError(f"تاریخچهٔ تامنیل‌ها پر است ({hooks.fa_digits(MAX_ITEMS_PER_STORE)} مورد)؛ چند مورد را پاک کنید.")
    plans = variation_plan(spec, variants)
    batch = uuid.uuid4().hex[:12]
    made: list[Thumbnail] = []
    if not _render_slots.acquire(timeout=60):
        raise ThumbError("سرور هم‌اکنون سرگرمِ ساختنِ چند تامنیل است؛ چند ثانیه بعد دوباره امتحان کنید.")
    try:
        for i, (sp, note) in enumerate(plans):
            if sp["background"]["kind"] == "ai":
                sp["background"]["job"] = ""
            t = Thumbnail.objects.create(store=store, created_by=user, title=(title or default_title(sp))[:200], format=sp["format"], style=sp["style"],
                                         batch=batch, variant=chr(65 + i), variant_note=note, spec=sp,
                                         notes={"ai_text": (ai or {}).get("text", ""), "ai_preset": (ai or {}).get("preset", ""),
                                                "ai_prompt": (ai or {}).get("prompt_en", "")})
            try:
                render_thumbnail(t, user=user)
            except Exception as exc:  # noqa: BLE001 — یک نسخه نباید بقیه را بخواباند
                logger.exception("thumbs: render of %s failed", t.pk)
                t.state, t.message = Thumbnail.State.FAILED, f"ساخته نشد: {exc}"[:300]
                t.save()
            made.append(t)
    finally:
        _render_slots.release()
    return made


def series_content(content: dict, style, title: str, mark: str) -> dict:
    """متن‌های یک کاورِ سری: عنوانِ تازه، و شمارهٔ قسمت در خانه‌ای که همان سبک نشان می‌دهد (برچسبِ بالا، وگرنه زیرعنوان، نشان یا اولِ عنوان).
    زیرعنوان و عددِ کاورِ الگو مالِ موضوعِ خودش بود و تکرار نمی‌شود.
    """
    shown = {k for k, _ in style.fields}
    out = {**content, "title": title, "subtitle": "", "number": ""}
    for k in ("kicker", "subtitle", "badge"):
        if k in shown:
            out[k] = mark
            return out
    out["title"] = f"{mark}: {title}"
    return out


def series(t: Thumbnail, titles: list, *, start: int = 1, label: str = "قسمت", user=None) -> list[Thumbnail]:
    """«سریِ هم‌شکل»: برای هر عنوان یک کاور با طرح، رنگ، عکس و پس‌زمینهٔ کاورِ ``t`` و شمارهٔ خودش («قسمت ۴»). همه یک دسته‌اند و با هم دانلود می‌شوند.
    پس‌زمینهٔ هوش مصنوعیِ الگو دوباره ساخته نمی‌شود، همان به کار می‌رود.
    """
    names = [typo.clean(x).strip() for x in titles if isinstance(x, str) and typo.clean(x).strip()] if isinstance(titles, list) else []
    if not names:
        raise ThumbError("عنوانِ قسمت‌ها را بنویسید؛ هر خط یک کاور.")
    if len(names) > SERIES_MAX:
        raise ThumbError(f"در هر بار تا {hooks.fa_digits(SERIES_MAX)} کاور ساخته می‌شود؛ بقیه را بارِ بعد بسازید.")
    if Thumbnail.objects.filter(store=t.store).count() + len(names) > MAX_ITEMS_PER_STORE:
        raise ThumbError(f"تاریخچهٔ تامنیل‌ها پر است ({hooks.fa_digits(MAX_ITEMS_PER_STORE)} مورد)؛ چند مورد را پاک کنید.")
    label = typo.clean(label).strip()[:20] or "قسمت"
    base = clean(t.spec)
    batch = uuid.uuid4().hex[:12]
    made: list[Thumbnail] = []
    if not _render_slots.acquire(timeout=60):
        raise ThumbError("سرور هم‌اکنون سرگرمِ ساختنِ چند تامنیل است؛ چند ثانیه بعد دوباره امتحان کنید.")
    try:
        for i, name in enumerate(names):
            mark = f"{label} {hooks.fa_digits(start + i)}"
            sp = copy.deepcopy(base)
            sp["content"] = series_content(sp["content"], STYLES[sp["style"]], name, mark)
            m = Thumbnail.objects.create(store=t.store, created_by=user, title=f"{mark}: {typo.plain(name)}"[:200], format=sp["format"], style=sp["style"], batch=batch,
                                         variant=chr(65 + i), variant_note=mark, spec=clean(sp),
                                         notes={k: (t.notes or {}).get(k, "") for k in ("ai_text", "ai_preset", "ai_prompt")})
            try:
                render_thumbnail(m, user=user)
            except Exception as exc:  # noqa: BLE001 — یک کاور نباید بقیهٔ سری را بخواباند
                logger.exception("thumbs: series render of %s failed", m.pk)
                m.state, m.message = Thumbnail.State.FAILED, f"ساخته نشد: {exc}"[:300]
                m.save()
            made.append(m)
    finally:
        _render_slots.release()
    return made


def rerender(t: Thumbnail, patch: dict | None = None, user=None) -> Thumbnail:
    """ویرایشِ یک تامنیل: spec ِ ذخیره‌شده با تغییرهای تازه دوباره ساخته می‌شود (همان رکورد)."""
    spec = copy.deepcopy(t.spec)
    for k, v in (patch or {}).items():
        if isinstance(v, dict) and isinstance(spec.get(k), dict):
            spec[k].update(v)
        else:
            spec[k] = v
    spec = clean(spec)
    t.spec, t.format, t.style = spec, spec["format"], spec["style"]
    if spec["background"]["kind"] != "ai" or spec["background"].get("asset"):
        spec["background"]["job"] = ""
    if not _render_slots.acquire(timeout=60):
        raise ThumbError("سرور هم‌اکنون سرگرمِ ساختنِ چند تامنیل است؛ چند ثانیه بعد دوباره امتحان کنید.")
    try:
        return render_thumbnail(t, user=user)
    finally:
        _render_slots.release()


def delete(t: Thumbnail) -> None:
    """تامنیل را با پوشه‌اش پاک می‌کند (کارِ پس‌زمینهٔ در انتظار را هم رها می‌کند).
    ورودی: t: Thumbnail.
    اثر: نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: shutil.rmtree، t.delete، photo.abs_path،
    aibg.cancel، logger.warning.
    """
    if t.state == Thumbnail.State.WAITING_BG and t.bg_job:
        try:                                          # کارِ FLUX ِ منتظر نباید بعد از حذف در صف بماند و GPU را بسوزاند (بازبینیِ ۱۱/۱۳)
            aibg.cancel(t.store, t.bg_job)
        except Exception:  # noqa: BLE001 - حذفِ تامنیل به لغوِ کار گیر نکند
            logger.warning("thumbs: could not cancel background job %s of thumbnail %s", t.bg_job, t.pk, exc_info=True)
    shutil.rmtree(photo.abs_path(t.dir_rel), ignore_errors=True)
    t.delete()


# ───────────────────────────── پس‌زمینهٔ هوش مصنوعیِ منتظر

POLL_ONLINE, POLL_OFFLINE, POLL_HOURS = 8, 40, 24


def kick_poll(t: Thumbnail, countdown: int | None = None, started: str | None = None) -> None:
    """بررسیِ دوره‌ایِ تامنیلِ منتظرِ پس‌زمینه را در صف می‌گذارد؛ در حالتِ eager (آزمون) کاری نمی‌کند.
    ورودی: t: Thumbnail، countdown: int | None = None، started: str | None = None.
    اثر: صف‌کردنِ تسکِ Celery: tasks.poll_thumb_task؛ فراخوانی‌ها: aibg.availability،
    apply_async، logger.warning.
    """
    from django.conf import settings

    if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False):
        return
    from . import tasks

    online = aibg.availability()["online"]
    try:
        tasks.poll_thumb_task.apply_async((t.pk, started or timezone.now().isoformat()), countdown=countdown if countdown is not None else (POLL_ONLINE if online else POLL_OFFLINE))
    except Exception:  # noqa: BLE001 — بروکر نیست: پنل هر بار که باز شود دوباره وارسی می‌کند (refresh)
        logger.warning("thumbs: celery unavailable, thumbnail %s waits for the next panel poll", t.pk)


def refresh(t: Thumbnail) -> bool:
    """تامنیلِ منتظرِ پس‌زمینه را یک گام جلو می‌برد. ⇒ True اگر تمام شد (کامل یا با پیامِ شکست)."""
    if t.state != Thumbnail.State.WAITING_BG or not t.bg_job:
        return t.state != Thumbnail.State.WAITING_BG
    st = aibg.status(t.store, t.bg_job)
    if st is None:
        return _bg_failed(t, "کارِ پس‌زمینه پیدا نشد (شاید از صف پاک شده).")
    if st["state"] == "READY":
        claimed = Thumbnail.objects.filter(pk=t.pk, state=Thumbnail.State.WAITING_BG).update(message="در حالِ ساختِ نسخهٔ نهایی…")
        if not claimed:
            return False
        t.refresh_from_db()
        spec = copy.deepcopy(t.spec)
        spec["background"].update(kind="ai", asset=st["asset"]["id"], job="")
        t.spec = spec
        try:
            render_thumbnail(t)
        except Exception as exc:  # noqa: BLE001
            logger.exception("thumbs: final render after background failed")
            t.state, t.message = Thumbnail.State.FAILED, f"ساخته نشد: {exc}"[:300]
            t.save()
        return True
    if st["state"] in ("FAILED", "CANCELLED"):
        return _bg_failed(t, st.get("error") or st.get("message") or "پس‌زمینه ساخته نشد.")
    msg = st.get("message") or ""
    if msg != t.message:
        Thumbnail.objects.filter(pk=t.pk).update(message=msg[:300])
        t.message = msg[:300]
    return False


def _bg_failed(t: Thumbnail, reason: str) -> bool:
    """وقتی ساختِ پس‌زمینه شکست خورد: پس‌زمینه را به «خودکار» برمی‌گرداند و ادامه می‌دهد؛ True اگر شد.
    ورودی: t: Thumbnail، reason: str؛ خروجی: bool.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: copy.deepcopy، t.save.
    """
    spec = copy.deepcopy(t.spec)
    spec["background"].update(kind="auto", job="")
    notes = dict(t.notes or {})
    notes["warnings"] = list(notes.get("warnings") or []) + [f"{reason} پس‌زمینهٔ خودکار ماند؛ می‌توانید دوباره «پس‌زمینهٔ هوش مصنوعی» را بزنید."]
    t.spec, t.notes, t.bg_job, t.state, t.message = spec, notes, "", Thumbnail.State.READY, ""
    t.save()
    return True


def nudge_waiting(store) -> None:
    """هر بار که پنل فهرست را می‌خواند: منتظرها را یک گام جلو ببر و زنجیرهٔ poll ِ مرده را دوباره راه بینداز."""
    for t in Thumbnail.objects.filter(store=store, state=Thumbnail.State.WAITING_BG)[:12]:
        try:
            if not refresh(t) and (timezone.now() - t.updated_at).total_seconds() > 120:
                kick_poll(t, countdown=2)
        except Exception:  # noqa: BLE001
            logger.exception("thumbs: nudge of %s failed", t.pk)


# ───────────────────────────── خروجی‌ها

def thumb_dict(t: Thumbnail, *, full: bool = False) -> dict:
    """تامنیل را برای API به dict تبدیل می‌کند؛ full=True ⇒ مشخصات و یادداشت‌ها هم می‌آید. (دیکشنری)
    ورودی: t: Thumbnail، full: bool = False؛ خروجی: dict.
    فراخوانی‌ها: photo.media_url.
    """
    fmt = F.FORMATS.get(t.format)
    files = t.files or {}
    out = {
        "id": t.pk, "title": t.title, "format": t.format, "format_title": fmt.title if fmt else t.format, "style": t.style,
        "style_title": STYLES[t.style].title if t.style in STYLES else t.style, "batch": t.batch, "variant": t.variant, "variant_note": t.variant_note,
        "state": t.state, "state_fa": STATE_FA.get(t.state, t.state), "message": t.message, "width": t.width, "height": t.height,
        "size_kb": round(t.size_bytes / 1024), "created_at": t.created_at, "asset": t.asset_id,
        "urls": {k: photo.media_url(v) for k, v in files.items()}, "warnings": (t.notes or {}).get("warnings", []),
        "bg_job": t.bg_job, "waiting_bg": t.state == Thumbnail.State.WAITING_BG,
    }
    if full:
        out["spec"] = t.spec
        out["layers"] = (t.notes or {}).get("layers", [])
        out["texts"] = (t.notes or {}).get("texts", [])
        out["palette"] = (t.notes or {}).get("palette", {})
        out["ai"] = (t.notes or {}).get("ai", {})
    return out


def history(store, limit: int = 40, before: int | None = None) -> list[Thumbnail]:
    """تاریخچهٔ تامنیل‌های فروشگاه (تازه‌ترین اول، صفحه‌بندی با before).
    ورودی: store، limit: int = 40، before: int | None = None؛ خروجی: list[Thumbnail].
    مدل‌ها: Thumbnail.
    """
    qs = Thumbnail.objects.filter(store=store)
    if before:
        qs = qs.filter(pk__lt=before)
    return list(qs.order_by("-pk")[: max(1, min(100, int(limit)))])


def open_in_editor(t: Thumbnail, user=None) -> PhotoAsset:
    """خروجیِ نهایی ⇒ عکسِ کتابخانهٔ ادیتورِ عکس (برای ریزتنظیم). هر نسخهٔ تازهٔ تامنیل، عکسِ تازه می‌سازد."""
    if t.state == Thumbnail.State.FAILED or not t.files.get("png"):
        raise ThumbError("این تامنیل فایلی ندارد.")
    ref = f"thumb:{t.pk}:{Path(t.files['png']).stem}"
    existing = PhotoAsset.objects.filter(store=t.store, source_ref=ref[:60]).first()
    if existing is not None and photo.abs_path(existing.original).is_file():
        if t.asset_id != existing.pk:
            t.asset = existing
            t.save(update_fields=["asset", "updated_at"])
        return existing
    data = photo.abs_path(t.files["png"]).read_bytes()
    asset = photo._asset_from_bytes(t.store, user or t.created_by, data, title=f"تامنیل — {t.title}"[:200], source_ref=ref[:60])
    t.asset = asset
    t.save(update_fields=["asset", "updated_at"])
    return asset


def layered_file(t: Thumbnail) -> tuple[bytes, list[str]]:
    """«فایل لایه‌دار»: هر لایهٔ طرح (پس‌زمینه، سوژه، متن، تزئین، لوگو…) جدا. ⇒ (بایت‌ها، یادداشت‌ها)."""
    from apps.photoedit import psd

    spec = clean(t.spec)
    notes: list[str] = []
    scale = 1.0
    fmt = F.get(spec["format"])
    if fmt.w * fmt.h > 1_400_000:
        scale = 0.75
        notes.append("برای کم‌ماندنِ حجمِ فایل لایه‌دار با ۷۵٪ اندازه ساخته شد.")
    res, _w = render_spec(t.store, spec, scale=scale, keep_layers=True, guides=False)
    layers = []
    for k in res.kept:
        img = k["img"]
        bb = img.getchannel("A").getbbox()
        if bb is None:
            continue
        crop = img.crop(bb)
        blend = k["blend"] if k["blend"] in psd.BLEND_KEYS else ("screen" if k["blend"] == "add" else "normal")
        layers.append(psd.PsdLayer(name=k["name"], img=crop, x=k["xy"][0] + bb[0], y=k["xy"][1] + bb[1], opacity=float(k["opacity"]), blend=blend))
    layers = [lay for lay in layers if lay.x + lay.img.width > 0 and lay.y + lay.img.height > 0]
    return psd.write_psd(res.image.size, res.image, layers), notes


def zip_batch(store, batch: str) -> bytes | None:
    """همهٔ تامنیل‌های یک دسته (batch) را در یک ZIP می‌گذارد؛ دسته خالی ⇒ None.
    ورودی: store، batch: str؛ خروجی: bytes | None.
    مدل‌ها: Thumbnail؛ فراخوانی‌ها: io.BytesIO، buf.getvalue، zipfile.ZipFile، photo.abs_path.
    """
    items = [t for t in Thumbnail.objects.filter(store=store, batch=batch).order_by("variant") if t.files.get("png")]
    if not items:
        return None
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for t in items:
            base = f"{t.variant or t.pk}-{t.style}-{t.format}"
            for kind, ext in (("png", "png"), ("jpg", "jpg")):
                p = photo.abs_path(t.files[kind])
                if p.is_file():
                    z.write(p, f"{base}.{ext}")
    return buf.getvalue()


def safe_name(title: str, ext: str) -> str:
    """نامِ امنِ فایل از عنوان (نویسه‌های غیرمجاز ⇒ «-») + پسوند.
    ورودی: title: str، ext: str؛ خروجی: str.
    """
    base = re.sub(r"[^\w؀-ۿ\-]+", "-", title or "thumbnail", flags=re.UNICODE).strip("-")[:60] or "thumbnail"
    return f"{base}.{ext}"


# ───────────────────────────── کتابخانهٔ عکس‌ها (همان ادیتورِ عکس)

def library_row(a: PhotoAsset) -> dict:
    """یک دارایی را برای کتابخانهٔ تامنیل به dict تبدیل می‌کند (شناسه، عنوان، تامنیل، نشانی).
    ورودی: a: PhotoAsset؛ خروجی: dict.
    """
    return {"id": a.pk, "title": a.title, "thumb": photo.media_url(a.thumb), "url": photo.media_url(a.original), "width": a.width,
            "height": a.height, "has_alpha": a.has_alpha, "source_kind": a.source_kind, "product": a.product_id}


def library(store, limit: int = 80, include_id: int | None = None) -> list[dict]:
    """کتابخانهٔ عکسِ فروشگاه برای انتخابگرِ تامنیل (تا limit مورد؛ include_id را حتماً در نتیجه می‌گذارد).
    ورودی: store، limit: int = 80، include_id: int | None = None؛ خروجی: list[dict].
    مدل‌ها: PhotoAsset؛ فراخوانی‌ها: library_row.
    """
    rows = [library_row(a) for a in PhotoAsset.objects.filter(store=store).order_by("-pk")[:limit]]
    if include_id and all(r["id"] != include_id for r in rows):          # مثلاً استیکرِ ماسکوت که از صفحهٔ ماسکوت باز شده
        extra = PhotoAsset.objects.filter(store=store, pk=include_id).first()
        if extra is not None:
            rows.append(library_row(extra))
    return rows


def products_for_picker(store, limit: int = 60) -> list[dict]:
    """محصولاتِ فروشگاه را برای انتخابگرِ محصول در تامنیل فهرست می‌کند (تا limit مورد).
    ورودی: store، limit: int = 60؛ خروجی: list[dict].
    مدل‌ها: Product؛ فراخوانی‌ها: photo._field_path، _price.
    """
    from apps.products.models import Product

    out = []
    for p in Product.objects.filter(store=store).prefetch_related("images").order_by("-created_at")[:limit]:
        imgs = [i for i in p.images.all() if photo._field_path(i.image)]
        main = next((i for i in imgs if i.is_main), imgs[0] if imgs else None)
        out.append({"id": p.pk, "name": p.name, "image_ref": f"product_image:{main.pk}" if main else "", "has_price": bool(p.price),
                    "price_text": _price(p)})
    return out


def _price(p) -> str:
    """متنِ قیمتِ محصول برای نمایش (ideation.price_text).
    ورودی: p؛ خروجی: str.
    """
    from . import ideation

    return ideation.price_text(p)


# ───────────────────────────── ایده‌ها (تاریخچه)

def save_idea_set(store, user, product, result: dict) -> IdeaSet:
    """مجموعهٔ ایده‌های تامنیل را برای محصول ذخیره می‌کند و مجموعه‌های قدیمیِ فروشگاه (بیش از سقف)
    را پاک می‌کند. (تنظیم)
    ورودی: store، user، product، result: dict؛ خروجی: IdeaSet.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: IdeaSet؛ فراخوانی‌ها: objects.create، delete.
    """
    row = IdeaSet.objects.create(store=store, created_by=user, product=product, topic=result["topic"][:300], format=result["format"], via=result["via"], result=result)
    old = list(IdeaSet.objects.filter(store=store).order_by("-pk").values_list("pk", flat=True)[KEEP_IDEA_SETS:])
    if old:
        IdeaSet.objects.filter(pk__in=old).delete()
    return row


# ───────────────────────────── نمونهٔ سبک‌ها (برای مودبرد و انتخابِ سبک)

SAMPLE_CONTENT = {
    "face_text": {"title": "*۵* اشتباهِ رایج", "subtitle": "قبل از شروع ببینید", "kicker": "نمونه", "badge": "ویژه"},
    "split_ba": {"title": "تفاوت را ببینید", "subtitle": "با یک تغییرِ ساده", "label_a": "بعد", "label_b": "قبل"},
    "number_list": {"number": "۷", "title": "نکته برای *شروع*", "subtitle": "کوتاه و کاربردی", "kicker": "فهرست"},
    "question_hook": {"title": "واقعاً *جواب* می‌دهد؟", "subtitle": "پاسخ را ببینید", "kicker": "پرسش"},
    "minimal_luxury": {"title": "طرحِ *ساده* و باوقار", "subtitle": "کم، ولی درست", "kicker": "ویژه"},
    "cinema_poster": {"title": "عنوانِ *پوستر*", "tagline": "داستانی که باید دید", "subtitle": "به‌زودی", "credits": "کارگردان: نام نمونه | تهیه‌کننده: نام نمونه"},
    "pinterest_collage": {"title": "ایده‌هایی برای *ذخیره‌کردن*", "subtitle": "مجموعهٔ ایده", "kicker": "ایده", "badge": "نو"},
    "product_hero": {"title": "محصولِ *تازه* را ببینید", "subtitle": "کیفیتِ بالا", "kicker": "تازه", "cta": "دیدن و سفارش", "badge": "ویژه"},
    "sticker_outline": {"title": "*شاد* و پُرانرژی", "subtitle": "همین حالا", "kicker": "جدید", "badge": "نو"},
    "neon": {"title": "*شبِ* نئونی", "subtitle": "حالِ‌وهوای تازه", "kicker": "ویژه"},
    "news_bold": {"title": "خبرِ *مهم* امروز", "subtitle": "جزئیات را ببینید", "kicker": "ویژه"},
    "versus": {"title": "کدام *بهتر* است؟", "subtitle": "رویارویی", "label_a": "گزینهٔ الف", "label_b": "گزینهٔ ب"},
    "magazine_cover": {"title": "*ویژه*نامه", "kicker": "شمارهٔ نمونه", "subtitle": "گفت‌وگویی که باید خواند", "tagline": "و چند نکتهٔ کاربردی"},
    "retro_poster": {"title": "جشنِ *بزرگ* بهار", "kicker": "نمونه", "subtitle": "یک شبِ به‌یادماندنی", "tagline": "ورودِ آزاد"},
    "quote_card": {"title": "هر روز یک قدمِ *کوچک*، آخرش یک راهِ بزرگ", "subtitle": "نامِ گوینده", "kicker": "جمله"},
}


def sample_inputs(style: str, brand_colors: list[str] | None = None) -> R.Inputs:
    """ورودیِ نمونه (فروشگاهِ «نمونه»، رنگ‌های برند، تصاویرِ ساختگی) برای ساختنِ تصویرِ نمونهٔ یک سبک.
    ورودی: style: str، brand_colors: list[str] | None = None؛ خروجی: R.Inputs.
    فراخوانی‌ها: R.Inputs، fixtures.product، fixtures.person، fixtures.scene.
    """
    from . import fixtures

    inp = R.Inputs(brand_colors=list(brand_colors or []), store_name="نمونه")
    sd = STYLES[style]
    if style in ("product_hero", "minimal_luxury"):
        inp.subject, inp.subject_is_cutout = fixtures.product(), True
    elif sd.subject != "none":
        inp.subject, inp.subject_is_cutout = fixtures.person(), True
    if sd.needs_second:
        inp.subject2, inp.subject2_is_cutout = fixtures.person(skin="#d9a577", shirt="#dc2626", mood="sad"), True
    if style == "pinterest_collage":
        inp.extra = [fixtures.scene(seed=5, size=(700, 600)), fixtures.scene(seed=8, size=(700, 600), palette=("#7c3aed", "#fbcfe8", "#facc15"))]
    return inp


def sample_image(style: str, fmt: str, brand_colors: list[str] | None = None, width: int = 560) -> bytes:
    """تصویرِ نمونهٔ یک سبک را در قالبِ fmt رندر می‌کند (برای صفحهٔ انتخابِ سبک).
    ورودی: style: str، fmt: str، brand_colors: list[str] | None = None، width: int = 560؛ خروجی:
    bytes.
    فراخوانی‌ها: R.clean_spec، R.render، R.to_jpeg_bytes، sample_inputs.
    """
    spec = R.clean_spec({"format": fmt, "style": style, "content": SAMPLE_CONTENT.get(style, {"title": "عنوانِ نمونه"}),
                         "colors": {"use_brand": bool(brand_colors)}}, STYLES)
    fm = F.get(fmt)
    res = R.render(spec, sample_inputs(style, brand_colors), scale=min(1.0, width / fm.w))
    return R.to_jpeg_bytes(res.image, 84)
