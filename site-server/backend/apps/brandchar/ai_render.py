"""تصویرِ هوش مصنوعی از روی همین شخصیت (سه‌بعدی‌نما / تصویرسازی / یکی از ۱۱۶ سبک) روی ComfyUI ِ سرورِ پردازش.

همیشه همان راهِ امن: شخصیتِ کدکشیده (استیکرِ ژستِ انتخابی) **مرجع** است؛ گره آن را با FLUX «ویرایشِ تصویر» (img2img) به سبکِ خواسته می‌برد، پس رنگ‌ها و ساختار حفظ می‌شود
(قفلِ هویت). اگر IP-Adapter/PuLID روی گره نصب باشد، گره گزارش می‌دهد (``caps.comfy_nodes``) و صفحه می‌گوید؛ مسیرِ پایه هیچ‌کدام را لازم ندارد.

* کار ``brandchar.render`` در **صفِ ماندگار** می‌رود: گره خاموش باشد، کار می‌ماند و با روشن‌شدنِ گره خودکار انجام می‌شود (بدونِ هیچ کاری از شما).
* شخصیتِ کدکشیده هرگز منتظرِ این نمی‌ماند.
* نتیجه که رسید: پس‌زمینه با «حذفِ رنگِ زمینه» شفاف می‌شود (کارِ CPU روی سایت، بدونِ کارِ دومِ گره)، در کتابخانهٔ ادیتورِ عکس ثبت می‌شود و با برگهٔ قفل‌شده سنجیده می‌شود
  («سنجشِ ثبات»: رنگ‌های امضا و سیلوئت).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: AIRenderError، normalize_mode، modes_public، anchor_en، build_prompt، reference_png، start،
# key_background، consistency و 4 مورد دیگر
# وابسته به: brandchar.engine، brandchar.engine.doc، brandchar.engine.qa، brandchar.models، brandchar.services، compute،
# compute.models و 9 مورد دیگر
# توسط: brandchar.selftest، brandchar.views، mktplan.producers، mktplan.runner
# آزمون‌ها: brandchar.tests_api، brandchar.tests_fixes
from __future__ import annotations

import hashlib
import io
import json
import logging

import numpy as np
from django.utils import timezone
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from apps.compute import services as C
from apps.compute.models import ComputeJob
from apps.looks import compose as looks_compose
from apps.photoedit import services as photo
from apps.photoedit.models import PhotoAsset

from .engine import doc as D
from .engine import qa as QA
from .models import BrandCharacter, CharacterAIJob

logger = logging.getLogger(__name__)

KIND = "brandchar.render"
MODES = {
    "illustrated": {"fa": "تصویرسازیِ دیجیتال", "positive": "polished 2D digital illustration of a friendly cartoon brand mascot character, clean shapes, consistent design, full body, centered, plain light grey background",
                    "denoise": 0.55},
    "3d": {"fa": "سه‌بعدی‌نما (خمیری/پیکسارگونه)", "positive": "cute stylised 3D rendered cartoon mascot character, soft studio lighting, smooth materials, full body, centered, plain light grey background",
           "denoise": 0.62},
    "look": {"fa": "یکی از سبک‌های کتابخانه", "positive": "cartoon brand mascot character, full body, centered, plain light grey background", "denoise": 0.6},
}
#: نامِ دیگری که برای حالت‌ها می‌نویسند ⇒ کلیدِ درست (نه بی‌صدا «تصویرسازی»)؛ هر چیزِ دیگر خطای ۴۰۰ با فهرستِ کلیدهای مجاز است
MODE_ALIASES = {"three_d": "3d", "threed": "3d", "3-d": "3d", "3d_look": "3d", "illustration": "illustrated", "illustrate": "illustrated", "style": "look", "looks": "look"}


def normalize_mode(mode: str) -> str:
    """حالتِ رندرِ هوش‌مصنوعی را به کلیدِ مجازِ MODES می‌رساند؛ ناشناخته ⇒ AIRenderError.
    ورودی: mode: str؛ خروجی: str.
    خطا: AIRenderError؛ فراخوانی‌ها: AIRenderError.
    """
    key = str(mode or "illustrated").strip().lower().replace(" ", "_") or "illustrated"
    key = MODE_ALIASES.get(key, key)
    if key not in MODES:
        raise AIRenderError(f"حالتِ «{str(mode)[:30]}» ناشناخته است؛ حالت‌های مجاز: " + "، ".join(f"{k} ({v['fa']})" for k, v in MODES.items()) + ".")
    return key


def modes_public() -> list[dict]:
    """فهرستِ حالت‌های رندرِ هوش‌مصنوعی برای پنل (کلید، نامِ فارسی، نیاز به «سبک»).
    خروجی: list[dict].
    برمی‌گرداند: [{'key': k, 'fa': v['fa'], 'needs_look': k == 'look'} for (k, v) in MODES.items
    ()]
    """
    return [{"key": k, "fa": v["fa"], "needs_look": k == "look"} for k, v in MODES.items()]


# نامِ انگلیسیِ لباس و ... برای مدلِ تصویرساز (کلیدِ سند مثلِ «track» به‌تنهایی معنا ندارد: «a teal track» یعنی چه؟)
OUTFIT_EN = {"tshirt": "t-shirt", "tank": "tank top", "hoodie": "hoodie", "jersey": "sports jersey", "suit": "suit jacket over a white shirt", "track": "zip-up track jacket"}
BOTTOMS_EN = {"pants": "trousers", "shorts": "shorts", "joggers": "jogger pants", "skirt": "skirt"}
SHOES_EN = {"sneakers": "sneakers", "boots": "boots", "bare": "bare feet"}
HAIR_EN = {"tuft": "a small tuft of {c} hair", "spikes": "spiky {c} hair", "bob": "{c} bob-cut hair", "ponytail": "{c} hair in a ponytail", "buzz": "buzz-cut {c} hair",
           "short": "short {c} hair", "bun": "{c} hair in a bun", "curly": "curly {c} hair", "long": "long {c} hair"}
HAT_EN = {"cap": "baseball cap", "beanie": "knit beanie", "headband": "headband", "tophat": "top hat", "hood": "hood", "chef": "chef hat", "straw": "straw hat"}
EXTRA_EN = {"glasses": "round glasses", "backpack": "backpack", "mask": "face mask", "apron": "apron"}
PROP_EN = {"torch": "torch", "phone": "smartphone", "key": "key", "bat": "bat", "sign": "sign board", "map": "map", "dumbbell": "dumbbell", "barbell": "barbell", "clipboard": "clipboard",
           "bag": "shopping bag", "pan": "frying pan", "box": "parcel box", "tablet": "tablet", "megaphone": "megaphone"}
BASE_NEGATIVE = "text, letters, watermark, logo, signature, extra limbs, deformed hands, blurry, low quality, realistic human face, photo of a real person"
REF_SIZE = 1024
BG = (236, 238, 242)


class AIRenderError(Exception):
    """متنش برای کاربر است."""


def anchor_en(doc: dict) -> str:
    """توصیفِ انگلیسیِ هویتِ شخصیت برای مدلِ تصویرساز (رنگ‌ها از سند)."""
    from apps.mascot.engine import spec as MS

    d = D.normalize(doc)
    cn = MS.colour_name
    hair = HAIR_EN.get(d["hair"], "short {c} hair").format(c=cn(d["hair_colour"])) if d["hair"] != "none" else "no hair"
    bits = [f"a friendly cartoon character with {cn(d['skin'])}-toned skin, {hair}",
            f"wearing a {cn(d['top'])} {OUTFIT_EN.get(d['outfit'], d['outfit'])} and {cn(d['bottom'])} {BOTTOMS_EN.get(d['bottoms'], d['bottoms'])}, "
            + ("barefoot" if d["shoes_type"] == "bare" else SHOES_EN.get(d["shoes_type"], d["shoes_type"]))]
    if d["hat"] != "none":
        bits.append(f"a {cn(d['hat_colour'])} {HAT_EN.get(d['hat'], d['hat'])}")
    if d["extra"] != "none":
        bits.append(EXTRA_EN.get(d["extra"], d["extra"]))
    if d["prop"] != "none":
        bits.append(f"holding a {PROP_EN.get(d['prop'], d['prop'])}")
    return ", ".join(bits)


def build_prompt(doc: dict, mode: str, *, look: str = "", extra: str = "", store=None) -> dict:
    """پرامپتِ رندرِ هوش‌مصنوعی را از سندِ شخصیت، حالت، سبک و توضیحِ اضافه می‌سازد؛ نامعتبر ⇒ AIRenderError.
    ورودی: doc: dict، mode: str، look: str = «»، extra: str = «»، store = None؛ خروجی: dict.
    خطا: AIRenderError؛ فراخوانی‌ها: looks_compose.compose، AIRenderError، anchor_en.
    """
    mode = mode if mode in MODES else "illustrated"
    m = MODES[mode]
    positive = m["positive"]
    negative = BASE_NEGATIVE
    hints: dict = {}
    look_fa = ""
    if mode == "look" or look:
        try:
            c = looks_compose.compose(look, "NEW_IMAGE", store, notes="")
        except looks_compose.LookError as exc:
            raise AIRenderError(exc.message_fa) from exc
        positive = f"{c['positive']}, cartoon brand mascot character, full body, centered, plain light grey background"
        negative = f"{c['negative']}, {BASE_NEGATIVE}"
        hints = c["hints"]
        look_fa = c["name_fa"]
    prompt = f"{anchor_en(doc)}. {positive}" + (f", {extra.strip()[:200]}" if extra.strip() else "")
    return {"positive": prompt[:1500], "negative": negative[:800], "hints": hints, "look_fa": look_fa, "denoise": m["denoise"]}


def reference_png(doc: dict, pose: str, expression: str, logo: Image.Image | None) -> bytes:
    """مرجعِ ورودیِ گره: شخصیتِ کدکشیده روی زمینهٔ ساده، مربعِ ۱۰۲۴ (همان زمینه‌ای که در prompt گفته شده)."""
    from . import services as S

    img, _info = S.R.sticker(doc, pose=pose, expression=expression, logo=logo, height_px=REF_SIZE)
    canvas = Image.new("RGB", (REF_SIZE, REF_SIZE), BG)
    img.thumbnail((int(REF_SIZE * 0.9), int(REF_SIZE * 0.92)), Image.LANCZOS)
    canvas.paste(img, ((REF_SIZE - img.width) // 2, (REF_SIZE - img.height) // 2 + 20), img)
    buf = io.BytesIO()
    canvas.save(buf, "PNG")
    return buf.getvalue()


def reference_mask(doc: dict, pose: str, expression: str) -> Image.Image:
    """سایه‌نمای شخصیت در همان مرجعِ ۱۰۲۴ (سفید = بدن)؛ مدل تقریباً همان‌جا می‌کشد، پس می‌گوید کدام سفیدی لباس و کفش است و کدام زمینه."""
    from . import services as S

    img, _info = S.R.sticker(doc, pose=pose, expression=expression, logo=None, height_px=REF_SIZE)
    img.thumbnail((int(REF_SIZE * 0.9), int(REF_SIZE * 0.92)), Image.LANCZOS)
    mask = Image.new("L", (REF_SIZE, REF_SIZE), 0)
    mask.paste(img.convert("RGBA").getchannel("A"), ((REF_SIZE - img.width) // 2, (REF_SIZE - img.height) // 2 + 20))
    return mask


def blank_logo() -> Image.Image:
    """لوگوی کاملاً شفاف: روی سینه فقط برچسبِ سفیدِ خالی می‌ماند (مدلِ تصویرساز نوشته را خراب می‌کند، پس لوگو را نمی‌بیند)."""
    return Image.new("RGBA", (64, 64), (0, 0, 0, 0))


def badge_box(doc: dict, pose: str, expression: str) -> tuple[int, int, int, int] | None:
    """جای برچسبِ سینه در مرجعِ ۱۰۲۴: تفاوتِ مرجع با برچسبِ خالی و بی‌برچسب. خروجی: (چپ، بالا، راست، پایین) یا None وقتی برچسبی نیست."""
    with_badge = Image.open(io.BytesIO(reference_png(doc, pose, expression, blank_logo()))).convert("RGB")
    without = Image.open(io.BytesIO(reference_png(D.normalize({**doc, "logo": "none"}), pose, expression, None))).convert("RGB")
    diff = ImageChops.difference(with_badge, without).convert("L").point(lambda v: 255 if v > 24 else 0)
    return diff.getbbox()


def put_logo(img: Image.Image, logo: Image.Image, box: tuple[int, int, int, int]) -> tuple[Image.Image, bool]:
    """لوگوی واقعیِ فروشگاه را روی برچسبِ سفیدی که مدل روی سینه کشیده می‌گذارد.
    مدل جای برچسب را تقریباً نگه می‌دارد ولی چند پیکسل جابه‌جا یا کمی کج می‌کند؛ پس همان سطحِ روشن نزدیکِ جای اصلی پیدا، هر نقشِ ساختگی
    رویش پاک و لوگو با همان کجی گذاشته می‌شود. اگر برچسب پیدا نشد تصویر دست نمی‌خورد (برچسبِ خالی از لوگوی غلط بهتر است).
    ورودی: img (RGB ِ مدل)، logo (RGBA)، box (خروجیِ badge_box، در مقیاسِ ۱۰۲۴)؛ خروجی: (تصویر، گذاشته شد؟).
    """
    k = img.width / REF_SIZE
    l, t, r, b = (v * k for v in box)
    bw, bh, cx, cy = r - l, b - t, (l + r) / 2, (t + b) / 2
    wl, wt = max(0, int(l - bw * 0.35)), max(0, int(t - bh * 0.35))
    win = np.asarray(img.convert("RGB").crop((wl, wt, min(img.width, int(r + bw * 0.35)), min(img.height, int(b + bh * 0.35))))).astype(np.int16)
    mx, my = int(cx - wl), int(cy - wt)
    core = win[max(0, int(my - bh * 0.3)):int(my + bh * 0.3), max(0, int(mx - bw * 0.3)):int(mx + bw * 0.3)].reshape(-1, 3)
    if not len(core):
        return img, False
    lum = core.sum(axis=1)
    paper = np.median(core[lum >= np.percentile(lum, 55)], axis=0)                  # رنگِ خودِ برچسب (سفید یا کمی سایه‌دار)
    if paper.min() < 150:
        return img, False
    raw = Image.fromarray((np.abs(win - paper).sum(axis=2) <= 60).astype(np.uint8) * 255)
    odd = lambda n: max(3, int(n) // 2 * 2 + 1)
    seeds = [(int(mx + bw * u), int(my + bh * v)) for v in (0, -0.25, 0.25) for u in (0, -0.25, 0.25)]
    area = None
    for cut in (0, 0.06, 0.16, 0.3):          # اگر برچسب به سطحِ روشنِ دیگری (نوارِ سفیدِ لباس) چسبیده، باریکهٔ اتصال قدم‌به‌قدم بریده می‌شود
        m = raw if not cut else raw.filter(ImageFilter.MinFilter(odd(bw * cut)))
        seed = next((p for p in seeds if 0 <= p[0] < m.width and 0 <= p[1] < m.height and m.getpixel(p) == 255), None)
        if seed is None:
            continue
        m = m.copy()
        ImageDraw.floodfill(m, seed, 128)
        m = m.point(lambda v: 255 if v == 128 else 0)
        if cut:
            m = m.filter(ImageFilter.MaxFilter(odd(bw * cut)))
        framed = ImageOps.expand(m, 1, 0)      # سوراخ‌ها (نقشِ ساختگیِ مدل): هرچه از بیرون به آن نمی‌رسیم جزوِ برچسب است
        ImageDraw.floodfill(framed, (0, 0), 128)
        a = np.asarray(framed)[1:-1, 1:-1] != 128
        ys, xs = np.nonzero(a)
        x0, x1, y0, y1 = np.percentile(xs, 1), np.percentile(xs, 99), np.percentile(ys, 1), np.percentile(ys, 99)
        w, h = x1 - x0, y1 - y0
        if 0.55 * bw <= w <= 1.4 * bw and 0.55 * bh <= h <= 1.4 * bh and a.sum() >= 0.75 * w * h:
            area = a
            break
    if area is None:
        return img, False
    # کجیِ برچسب: شیبِ لبهٔ بالایی (میانهٔ اولین پیکسلِ هر ستون، دور از گوشه‌ها)
    cols = np.arange(int(x0 + w * 0.2), int(x1 - w * 0.2))
    top = np.array([np.argmax(area[:, c]) for c in cols], dtype=float)
    slope = float(np.polyfit(cols, top, 1)[0]) if len(cols) > 8 else 0.0
    angle = max(-8.0, min(8.0, -float(np.degrees(np.arctan(slope)))))
    out = img.convert("RGB").copy()
    clean = Image.fromarray(area.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(odd(bw * 0.05))).filter(ImageFilter.GaussianBlur(1.0))
    out.paste(Image.new("RGB", clean.size, tuple(int(v) for v in paper)), (wl, wt), clean)
    side = min(w, h) * 0.78
    pic = logo.convert("RGBA")
    pic = pic.crop(pic.getchannel("A").getbbox() or (0, 0, pic.width, pic.height))
    f = min(side / pic.width, side / pic.height)
    big = pic.resize((max(1, round(pic.width * f * 4)), max(1, round(pic.height * f * 4))), Image.LANCZOS).rotate(angle, Image.BICUBIC, expand=True)
    pic = big.resize((max(1, round(big.width / 4)), max(1, round(big.height / 4))), Image.LANCZOS)      # چرخش در چهار برابرِ اندازه: لبهٔ نوشته دندانه نمی‌شود
    out.paste(pic, (int(round(wl + (x0 + x1) / 2 - pic.width / 2)), int(round(wt + (y0 + y1) / 2 - pic.height / 2))), pic)
    return out, True


def start(c: BrandCharacter, user, *, mode: str = "illustrated", look: str = "", extra: str = "", pose: str = "stand", expression: str = "happy", seed: int | None = None) -> CharacterAIJob:
    """کار را در صفِ ماندگارِ سرورِ پردازش می‌گذارد. گره خاموش ⇒ همان‌جا می‌ماند (پیامِ «در صف» دارد)."""
    from . import services as S
    from apps.mascot.engine import poses

    if not poses.valid(pose):
        raise AIRenderError("ژستِ ناشناخته است.")
    if expression not in D.EXPRESSIONS:
        raise AIRenderError("حالتِ چهره ناشناخته است.")
    mode = normalize_mode(mode)
    if mode == "look" and not look:
        raise AIRenderError("برای حالتِ «سبک» یکی از سبک‌ها را انتخاب کنید.")
    p = build_prompt(c.doc, mode, look=look, extra=extra, store=c.store)
    doc = D.normalize(c.doc, name=c.name)
    ref = reference_png(doc, pose, expression, blank_logo() if doc["logo"] == "chest" else None)      # خودِ لوگو در _finalize گذاشته می‌شود
    seed = int(seed) if seed is not None else int(hashlib.sha256((str(c.pk) + str(timezone.now().timestamp())).encode()).hexdigest()[:8], 16)
    hints = p["hints"] or {}
    payload = {"prompt": p["positive"], "negative_prompt": p["negative"], "mode": mode, "reference": "reference.png", "identity": "auto", "width": 1024, "height": 1024,
               "steps": int(hints.get("steps") or 22), "guidance": float(hints.get("guidance") or 3.5), "denoise": p["denoise"], "seed": seed,
               "palette": [r["hex"] for r in D.palette(doc)]}
    import os
    import tempfile

    fd, tmp = tempfile.mkstemp(prefix="bc-ref-", suffix=".png")                 # صف فایلِ ورودی را از روی مسیر کپی می‌کند
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(ref)
        job = C.enqueue_durable(KIND, payload, {"reference.png": tmp}, store=c.store, origin="brandchar", priority=90, timeout_s=2400, category="brandchar")
    except C.ComputeUnavailable as exc:
        raise AIRenderError(str(exc)) from exc
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    online = bool(C.online_nodes(C.capability_for(KIND)))
    row = CharacterAIJob.objects.create(character=c, store=c.store, created_by=user, compute_uid=str(job.uid), mode=mode, look=look, prompt=p["positive"], pose=pose,
                                        state=CharacterAIJob.State.QUEUED, character_version=c.version, params={"expression": expression, "extra": extra[:200], "seed": seed, "look_fa": p["look_fa"]},
                                        message="در صفِ سرورِ پردازش" + ("" if online else " — سرورِ پردازش الان خاموش است؛ با روشن‌شدنش خودکار ساخته می‌شود"))
    return row


# ───────────────────────────── پایانِ کار

def _job_of(row: CharacterAIJob) -> ComputeJob | None:
    """ComputeJob ِ ردیفِ کارِ هوش‌مصنوعی را با compute_uid می‌گیرد؛ نبود ⇒ None.
    ورودی: row: CharacterAIJob؛ خروجی: ComputeJob | None.
    برمی‌گرداند: ComputeJob.objects.filter (uid=row.compute_uid).first () if row.compute_uid
    else None
    """
    return ComputeJob.objects.filter(uid=row.compute_uid).first() if row.compute_uid else None


def key_background(img: Image.Image, tol: float = 26.0, keep: Image.Image | None = None) -> Image.Image:
    """زمینهٔ تقریباً یک‌رنگِ لبه‌ها را شفاف می‌کند؛ رنگِ مشابهِ داخلِ بدن که به لبه راه ندارد دست نمی‌خورد.

    ``keep`` ماسکِ همان شخصیت در مرجع (``reference_mask``) است: داخلِ آن فقط پیکسلی زمینه حساب می‌شود که واقعاً هم‌رنگِ زمینه باشد. بی آن، کفش و لباسِ
    سفید روی زمینهٔ روشن هم پاک می‌شد (استیکر بی کفش می‌ماند). زمینهٔ گیرافتاده (میانِ دست و سر، داخلِ دستهٔ کیف) اگر در مرجع هم بیرونِ بدن باشد شفاف
    می‌شود. تکه‌های ریزِ جدا (خطِ سایهٔ زیرِ پا) برداشته می‌شوند.
    """
    import cv2

    rgb = img.convert("RGB")
    arr = np.asarray(rgb).astype(np.int16)
    edge = np.concatenate([arr[0], arr[-1], arr[:, 0], arr[:, -1]])
    bg = np.median(edge, axis=0)
    diff = np.abs(arr - bg).sum(axis=2)
    close = diff <= tol * 3
    if keep is not None:
        mask = (np.asarray(keep.convert("L").resize(img.size, Image.BILINEAR)) > 128).astype(np.uint8)
        inner = cv2.erode(mask, np.ones((5, 5), np.uint8)) > 0
        near = cv2.dilate(mask, np.ones((61, 61), np.uint8)) > 0       # مدل کفش را گاهی چند پیکسل آن‌طرف‌تر می‌کشد
        noise = max(10.0, 1.5 * float(np.percentile(np.abs(edge - bg).sum(axis=1), 99)))
        lighter = (arr - bg).sum(axis=2) > noise + 6                   # روشن‌تر از زمینه = کفش و لباسِ سفید؛ سایه و لبهٔ محو تیره‌ترند
        close &= ~((inner & (diff > noise)) | (near & lighter))
    _n, lab = cv2.connectedComponents(close.astype(np.uint8), connectivity=4)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    body = (~np.isin(lab, border[border > 0])).astype(np.uint8)
    if keep is not None:
        n, gaps, stats, _c = cv2.connectedComponentsWithStats(((diff <= noise) & (body > 0)).astype(np.uint8), connectivity=4)
        outside = np.bincount(gaps.ravel(), weights=(mask == 0).ravel(), minlength=n) / np.maximum(1, stats[:, cv2.CC_STAT_AREA])
        trapped = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 40 and outside[i] > 0.6]
        if trapped:
            hole = cv2.dilate(np.isin(gaps, trapped).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
            body[hole & (diff <= tol * 3)] = 0
    n, parts, stats, _c = cv2.connectedComponentsWithStats(body, connectivity=8)
    if n > 2:
        area, side = stats[1:, cv2.CC_STAT_AREA], np.minimum(stats[1:, cv2.CC_STAT_WIDTH], stats[1:, cv2.CC_STAT_HEIGHT])
        line = (side <= 0.015 * max(img.size)) & (area < area.max() * 0.03)              # خطِ باریکِ جدا = سایهٔ زیرِ پا، نه دست یا وسیله
        body = np.isin(parts, 1 + np.flatnonzero((area >= area.max() * 0.01) & ~line)).astype(np.uint8)
    out = rgb.convert("RGBA")
    out.putalpha(Image.fromarray(body * 255).filter(ImageFilter.GaussianBlur(1.2)))
    return out


def consistency(doc: dict, ai_img: Image.Image, ref_sticker: Image.Image | None = None) -> dict:
    """سنجشِ ثبات در برابرِ برگهٔ قفل‌شده: (۱) رنگ‌های امضا در تصویرِ هوش مصنوعی (کلیدِ رنگ، با تلورانسِ بیشتر برای تصویرِ نقاشی‌شده)، (۲) هم‌پوشانیِ سیلوئت با شخصیتِ کدکشیده."""
    pal = D.palette(doc)
    layer = ai_img.convert("RGBA")
    rows, total, _fig = QA.colour_shares_loose(layer, pal)
    sig = QA.signature_colours(pal)
    found = [r for r in rows if r["hex"] in {s["hex"] for s in sig} and r["found"]]
    score = round(len(found) / len(sig), 3) if sig else None
    sil = None
    if ref_sticker is not None:
        sil = QA.silhouette_iou(layer, ref_sticker)
    notes = []
    for r in rows:
        if r["hex"] in {s["hex"] for s in sig} and not r["found"]:
            notes.append(f"رنگِ «{r['name'] or r['hex']}» ({r['role']}) در تصویر کم‌رنگ است.")
    if sil is not None and sil < QA.SILHOUETTE_MIN:
        notes.append("شکلِ کلیِ شخصیت با نسخهٔ کدکشیده فرق دارد.")
    ok = (score is None or score >= QA.AI_PALETTE_OK) and (sil is None or sil >= QA.SILHOUETTE_MIN)
    return {"ok": bool(ok), "palette_score": score, "silhouette": sil, "notes": notes, "colours": [{k: r.get(k) for k in ("role", "hex", "name", "found", "share")} for r in rows]}


def refresh(row: CharacterAIJob, user=None) -> CharacterAIJob:
    """وضعیتِ کارِ پردازش را می‌خواند و اگر تمام شده تصویر را ثبت و بررسی می‌کند. هر بار صدا زدنِ آن امن و تکراری‌پذیر است."""
    if row.state in (CharacterAIJob.State.DONE, CharacterAIJob.State.FAILED):
        return row
    job = _job_of(row)
    if job is None:
        row.state, row.error, row.message = CharacterAIJob.State.FAILED, "کارِ پردازش پیدا نشد.", "ناموفق"
        row.save(update_fields=["state", "error", "message", "updated_at"])
        return row
    if job.state == ComputeJob.State.COMPLETED:
        try:
            return _finalize(row, job)
        except Exception as exc:  # noqa: BLE001
            logger.exception("brandchar ai finalize failed")
            row.state, row.error, row.message = CharacterAIJob.State.FAILED, str(exc)[:500], "ثبتِ نتیجه ناموفق بود"
            row.save(update_fields=["state", "error", "message", "updated_at"])
            return row
    if job.state in (ComputeJob.State.FAILED, ComputeJob.State.CANCELLED):
        row.state, row.error, row.message = CharacterAIJob.State.FAILED, (job.error or "لغو شد")[:500], "ناموفق"
        row.save(update_fields=["state", "error", "message", "updated_at"])
        return row
    new_state = CharacterAIJob.State.RUNNING if job.state in (ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING) else CharacterAIJob.State.QUEUED
    msg = job.message or ("در حالِ ساخت روی سرورِ پردازش" if new_state == CharacterAIJob.State.RUNNING else row.message)
    if new_state == CharacterAIJob.State.QUEUED and not C.online_nodes(C.capability_for(KIND)):
        msg = "در صفِ سرورِ پردازش — سرورِ پردازش الان خاموش است؛ با روشن‌شدنش خودکار ساخته می‌شود"
    if (row.state, row.message) != (new_state, msg[:240]):
        row.state, row.message = new_state, msg[:240]
        row.params = {**row.params, "progress": job.progress}
        row.save(update_fields=["state", "message", "params", "updated_at"])
    return row


def _finalize(row: CharacterAIJob, job: ComputeJob) -> CharacterAIJob:
    """نتیجهٔ کارِ تمام‌شدهٔ گره را می‌خواند، تصویر را با سندِ شخصیت می‌سنجد و رندرِ نهایی را ثبت
    می‌کند؛ خطا ⇒ AIRenderError.
    ورودی: row: CharacterAIJob، job: ComputeJob؛ خروجی: CharacterAIJob.
    اثر: نوشتن در دیتابیس؛ خطا: AIRenderError؛ فراخوانی‌ها: C.output_path، img.load،
    img.convert، D.normalize، R.sticker، key_background.
    """
    from . import services as S

    outs = [o for o in (job.result or {}).get("outputs", []) if str(o.get("name", "")).lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
    if not outs:
        raise AIRenderError("سرورِ پردازش تصویری برنگرداند.")
    path = C.output_path(job, outs[0]["name"])
    img = Image.open(path)
    img.load()
    img = img.convert("RGB")
    c = row.character
    doc = D.normalize(c.doc, name=c.name)
    logo = S.store_logo(c.store) if doc["logo"] == "chest" else None
    ref, _ = S.R.sticker(doc, pose=row.pose or "stand", expression=(row.params or {}).get("expression", "happy"), logo=logo, height_px=700)
    logo_ok = True
    if logo is not None:
        box = badge_box(doc, row.pose or "stand", (row.params or {}).get("expression", "happy"))
        img, logo_ok = put_logo(img, logo, box) if box else (img, False)
    cut = key_background(img, keep=reference_mask(doc, row.pose or "stand", (row.params or {}).get("expression", "happy")))
    check = consistency(doc, cut, ref)
    if not logo_ok:
        check["notes"].append("جای لوگو روی لباس پیدا نشد؛ لوگو روی این تصویر گذاشته نشده است.")
    key = hashlib.sha256((row.compute_uid + "ai").encode()).hexdigest()[:24]
    buf = io.BytesIO()
    img.save(buf, "PNG")
    asset = photo._asset_from_bytes(c.store, row.created_by, buf.getvalue(), title=f"شخصیتِ برند «{c.name}» — {MODES.get(row.mode, {}).get('fa', 'هوش مصنوعی')}", source_ref=f"brandchar:{key}"[:60],
                                    kind=PhotoAsset.Kind.GENERATED)
    buf2 = io.BytesIO()
    cut.save(buf2, "PNG")
    sticker = photo._asset_from_bytes(c.store, row.created_by, buf2.getvalue(), title=f"شخصیتِ برند «{c.name}» — استیکرِ هوش مصنوعی", source_ref=f"brandchar:{key[:-2]}st"[:60],
                                      kind=PhotoAsset.Kind.GENERATED)
    row.asset, row.sticker_asset, row.consistency = asset, sticker, check
    row.state, row.message, row.error = CharacterAIJob.State.DONE, ("آماده" if check["ok"] else "آماده — ولی با شخصیتِ قفل‌شده کاملاً یکی نیست"), ""
    row.save()
    S.log_use(c.store, c, "ai_render", str(asset.pk), {"mode": row.mode, "ok": check["ok"]}, user=row.created_by)
    return row


def job_dict(row: CharacterAIJob) -> dict:
    """ردیفِ کارِ رندرِ هوش‌مصنوعی را برای API به dict تبدیل می‌کند. (دیکشنری)
    ورودی: row: CharacterAIJob؛ خروجی: dict.
    """
    return {"id": row.pk, "character": row.character_id, "mode": row.mode, "mode_fa": MODES.get(row.mode, {}).get("fa", row.mode), "look": row.look, "look_fa": (row.params or {}).get("look_fa", ""),
            "pose": row.pose, "state": row.state, "state_fa": row.get_state_display(), "message": row.message, "error": row.error, "check": row.consistency, "progress": (row.params or {}).get("progress", 0),
            "asset": photo_asset(row.asset), "sticker": photo_asset(row.sticker_asset), "created_at": row.created_at, "character_version": row.character_version, "compute_uid": row.compute_uid}


def photo_asset(a: PhotoAsset | None) -> dict | None:
    """دارایی را برای API به dict تبدیل می‌کند؛ None ⇒ None.
    ورودی: a: PhotoAsset | None؛ خروجی: dict | None.
    """
    if a is None:
        return None
    return {"id": a.pk, "title": a.title, "thumb": photo.media_url(a.thumb), "url": photo.media_url(a.original), "width": a.width, "height": a.height, "has_alpha": a.has_alpha}


def node_status() -> dict:
    """برای صفحه: سرورِ پردازش روشن است؟ FLUX و ابزارهای قفلِ هویت چه هستند؟"""
    nodes = C.known_nodes(C.capability_for(KIND))
    online = C.online_nodes(C.capability_for(KIND))
    caps = (online[0] if online else (nodes[0] if nodes else None))
    c = (caps.capabilities if caps is not None else {}) or {}
    names = c.get("comfy_nodes") or []
    identity = [k for k, needle in (("ipadapter", "IPAdapter"), ("pulid", "Pulid")) if any(needle.lower() in str(n).lower() for n in names)]
    return {"known": bool(nodes), "online": bool(online), "ready": bool(online) and KIND in (c.get("kinds") or []), "kind_known": KIND in (c.get("kinds") or []),
            "profiles": [p for p in (c.get("comfy_profiles") or []) if "flux" in p], "identity_tools": identity, "agent": c.get("agent") or c.get("agent_version") or "",
            "note": ("سرورِ پردازش روشن است." if online else "سرورِ پردازش الان خاموش است؛ کارها در صف می‌مانند و با روشن‌شدنش خودکار ساخته می‌شوند.")}
