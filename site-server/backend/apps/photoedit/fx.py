"""افکتِ لایه (سایه، درخشش، خطِ دور) ⇒ داخلِ خودِ تایلِ لایه «پخته» می‌شود، پیش از حالتِ ترکیب، پیدایی و ماسک.

``bake(tile, pivot, fx, W)`` ورودی: تایلِ RGBA ِ لایه **در مقیاسِ پیکسلِ بوم** (برای لایهٔ تصویر: عکس به اندازهٔ بومیِ لایه
تغییر اندازه داده می‌شود تا طول‌های افکت پیکسلِ بوم باشند)، نقطهٔ محور و ``fx``. خروجی: تایلِ تازه با حاشیه + محورِ جابه‌جاشده.

قرارداد (مرورگر باید همین را بسازد)::

    fx = {"shadow": null | {"color", "opacity", "blur", "dx", "dy"},
          "stroke": null | {"color", "w", "opacity"},
          "glow":   null | {"color", "opacity", "blur", "size"},
          # سه جلوهٔ درونی (۱۲/۲۹)؛ کلیدشان فقط وقتی هست که به کار رفته باشد:
          "overlay":    {"color", "color2": null | رنگ, "angle", "opacity"},
          "inner_glow": {"color", "opacity", "blur", "size"},
          "inner":      {"color", "opacity", "blur", "dx", "dy"},
          # و این چهار تا (۱۴۰۵/۱۰/۰۸)، باز هم فقط وقتی به کار رفته باشند:
          "pattern":    {"kind": stripes | dots | checker, "color", "size", "angle", "opacity"},
          "satin":      {"color", "opacity", "blur", "dist", "angle"},
          "bevel":      {"light", "dark", "opacity", "size", "soft", "angle"},
          "fill":       ۰..۱}

* همهٔ طول‌ها کسری از **پهنای بوم W** اند؛ پیکسل = طول × W.
* ترتیبِ رسم از پایین به بالا: سایه، درخشش، خطِ دور، پیکسل‌های لایه (هر کدام با «over» ِ معمولیِ آلفا).
* ``A`` = کانالِ آلفای تایلِ لایه (۰..۱؛ شاملِ پیدایی و ماسکِ لایه **نیست** — آن‌ها بعدتر می‌آیند).
* سایه: آلفای ``A`` به اندازهٔ (dx·W، dy·W) جابه‌جا (دوخطی، کسری مجاز؛ dx مثبت = راست، dy مثبت = پایین؛ **در قابِ خودِ لایه**، پس
  با چرخشِ لایه می‌چرخد و با قرینهٔ لایه قرینه نمی‌شود) ⇒ محوِ گاوسی با σ = blur·W px ⇒ × opacity، رنگِ ثابت.
* درخشش: ``dilate(A, size·W)`` ⇒ محوِ گاوسی با σ = blur·W ⇒ × opacity، رنگِ ثابت.
* خطِ دورِ بیرونی: ``dilate(A, w·W)`` ⇒ × opacity، رنگِ ثابت (زیرِ پیکسل‌های لایه رسم می‌شود).
* جلوه‌های درونی فقط رنگِ خودِ پیکسل‌های لایه را عوض می‌کنند (آلفای لایه دست نمی‌خورد)، به این ترتیب: پوشش، درخششِ درونی، سایهٔ درونی؛
  هر کدام ``رنگ = رنگ×(۱−n) + رنگِ جلوه×n``. پوشش: n = opacity؛ با ``color2`` شیبِ خطی در کادرِ لایه با زاویهٔ angle (درجه، ۰ = چپ به راست،
  ۹۰ = بالا به پایین). درخششِ درونی: n = محوِ ``dilate(1−A, size·W)`` با σ = blur·W، × opacity. سایهٔ درونی: n = ``1 − (همان نقشهٔ سایهٔ
  بیرونی)`` × opacity (پس dx مثبت سایه را از لبهٔ چپ به درون می‌آورد).
* نقش: روی پوشش و زیرِ بقیه؛ نقشِ تکرارشونده با دورهٔ size·W پیکسل از مرکزِ لایه، چرخیده به اندازهٔ angle؛ لبه‌ها نیم‌پیکسل نرم.
* ساتن: n = |S(+o) − S(−o)| × opacity که S آلفای جابه‌جا و محوشده (σ = blur·W) و o = dist·W در جهتِ angle است.
* لبهٔ برجسته (رویِ همه): همان دو نقشه با o = size·W در جهتِ تابشِ نور (۴۵ = از بالا‌چپ) و σ = soft·W؛ لبهٔ رو به نور رنگِ light و لبهٔ پشت به نور رنگِ dark می‌گیرد.
* شفافیتِ پُری: آلفای پیکسل‌های خودِ لایه × fill؛ سایه، درخشش و دورخط دست نمی‌خورند.
* dilate = بیشینه روی «دیسک» (cv2 ِ MORPH_ELLIPSE با قطرِ ۲r+1 که r = ⌊طول به px + ۰٫۵⌋؛ r = ۰ ⇒ بی‌اثر). نیم‌پهنای ردیفِ dy در این هسته
  ``round(√(r²−dy²))`` است (کمی چهارگوش‌تر از دیسکِ ریاضی). r > ۱۲ ⇒ ⌈r/۱۲⌉ گامِ متوازن پشتِ هم (جمعِ مینکوفسکیِ هسته‌ها).
* حاشیهٔ تایل = ceil(max(|dx|,|dy|)·W + ۴σ + ۲) برای سایه (و سایهٔ درونی)، (size·W + ۴σ + ۲) درخشش (و درخششِ درونی)، (w·W + ۲) خطِ دور؛ بیشینهٔ این‌ها.
* همهٔ نقشه‌های افکت بعد از ضربِ opacity به uint8 گرد می‌شوند؛ ترکیب با float32 و خروجی uint8 (آلفای مستقیم).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: INNER، PATTERNS، effective، active، margin، dilate_disc، gradient_t، pattern_cover، inner_maps، paint_inside، maps، bake
# توسط: photoedit.layers
# آزمون‌ها: photoedit.tests_pro2
from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image

STEP = 12                   # بیشینهٔ شعاعِ هر گامِ dilate
STRIP_PIXELS = 2_000_000
#: جلوه‌هایی که فقط درونِ خودِ لایه دیده می‌شوند، به ترتیبِ کشیدن
INNER = ("overlay", "pattern", "satin", "inner_glow", "inner", "bevel")
#: نقش‌های تکرارشونده؛ شماره‌شان در شیدرِ مرورگر هم همین است
PATTERNS = ("stripes", "dots", "checker")


def _rgb(hex_color: str) -> np.ndarray:
    """رنگِ hex را به آرایهٔ (R, G, B) تبدیل می‌کند.
    ورودی: hex_color: str؛ خروجی: np.ndarray.
    برمی‌گرداند: np.array ([int (hex_color[i:i + 2], 16) for i in (1, 3, 5)], np.float32) /
    255.0
    """
    return np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255.0


def effective(fx) -> dict:
    """فقط افکت‌هایی که واقعاً چیزی می‌کشند (opacity > 0؛ برای خطِ دور w > 0 هم)."""
    if not isinstance(fx, dict):
        return {}
    out = {}
    if fx.get("shadow") and fx["shadow"]["opacity"] > 0:
        out["shadow"] = fx["shadow"]
    if fx.get("glow") and fx["glow"]["opacity"] > 0:
        out["glow"] = fx["glow"]
    if fx.get("stroke") and fx["stroke"]["opacity"] > 0 and fx["stroke"]["w"] > 0:
        out["stroke"] = fx["stroke"]
    for key in INNER:
        if fx.get(key) and fx[key]["opacity"] > 0:
            out[key] = fx[key]
    if fx.get("fill") is not None and fx["fill"] < 1:
        out["fill"] = fx["fill"]
    return out


def active(fx) -> bool:
    """آیا افکتِ لایه (fx) چیزی می‌افزاید؟
    ورودی: fx؛ خروجی: bool.
    برمی‌گرداند: bool (effective (fx))
    """
    return bool(effective(fx))


def margin(fx: dict, W: float) -> int:
    """حاشیهٔ پیکسلی که تایل باید از هر چهار طرف بگیرد."""
    m = 0.0
    e = effective(fx)
    st = e.get("stroke")
    for sh in (e.get("shadow"), e.get("inner")):
        if sh:
            m = max(m, max(abs(sh["dx"]), abs(sh["dy"])) * W + 4 * sh["blur"] * W + 2)
    for gl in (e.get("glow"), e.get("inner_glow")):
        if gl:
            m = max(m, gl["size"] * W + 4 * gl["blur"] * W + 2)
    if st:
        m = max(m, st["w"] * W + 2)
    for two, off, soft in ((e.get("satin"), "dist", "blur"), (e.get("bevel"), "size", "soft")):
        if two:
            m = max(m, two[off] * W + 4 * two[soft] * W + 2)
    return int(math.ceil(m))


def dilate_disc(a: np.ndarray, r_px: float) -> np.ndarray:
    """بیشینه روی دیسکِ شعاعِ r_px (uint8 ۲بعدی)؛ r_px < ۰٫۵ ⇒ همان آرایه. r > ۱۲ ⇒ چند گامِ متوازنِ ≤ ۱۲ (دقتِ دیسک ≥ ۹۸٪)."""
    r = int(math.floor(r_px + 0.5))
    out = a
    n = max(1, int(math.ceil(r / STEP))) if r > 0 else 0
    left = r
    for i in range(n):
        s = int(round(left / (n - i)))
        left -= s
        if s <= 0:
            continue
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * s + 1, 2 * s + 1))
        out = cv2.dilate(out, k)
    return out


def _u8(f: np.ndarray, gain: float) -> np.ndarray:
    """آرایهٔ [۰..۱] را با gain به uint8 تبدیل می‌کند (برش و گرد).
    ورودی: f: np.ndarray، gain: float؛ خروجی: np.ndarray.
    برمی‌گرداند: np.clip (np.rint (f * gain), 0, 255).astype (np.uint8)
    """
    return np.clip(np.rint(f * gain), 0, 255).astype(np.uint8)


def _blur(f: np.ndarray, sigma: float) -> np.ndarray:
    """محوِ گاوسی با σ پیکسل؛ σ ≥ ۸ روی نسخهٔ ۱/k (k = ⌊σ/4⌋) حساب و دوخطی برگردانده می‌شود (خطا < ۱٫۵٪، ده‌ها برابر سریع‌تر)."""
    if sigma <= 0.05:
        return f
    k = int(sigma // 4)
    if k >= 2:
        h, w = f.shape
        small = cv2.resize(f, (-(-w // k), -(-h // k)), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), sigma / k, borderType=cv2.BORDER_CONSTANT)
        return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(f, (0, 0), sigma, borderType=cv2.BORDER_CONSTANT)


def _shadow_field(alpha: np.ndarray, sh: dict, W: float) -> np.ndarray:
    """نقشهٔ سایه پیش از شدت: آلفای جابه‌جا و محوشده (float32، ۰..۲۵۵). سایهٔ درونی وارونهٔ همین است."""
    f = alpha.astype(np.float32)
    h, w = f.shape
    dx, dy = float(sh["dx"]) * W, float(sh["dy"]) * W
    if abs(dx) > 1e-6 or abs(dy) > 1e-6:
        f = cv2.warpAffine(f, np.float32([[1, 0, dx], [0, 1, dy]]), (w, h), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return _blur(f, float(sh["blur"]) * W)


def gradient_t(x: np.ndarray, y: np.ndarray, w: float, h: float, angle: float) -> np.ndarray:
    """جای هر نقطه روی شیب (۰..۱) در کادرِ w×h با زاویهٔ angle درجه؛ گوشه‌های کادر دقیقاً ۰ و ۱ می‌گیرند."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    span = max(1e-6, abs(w * c) + abs(h * s))
    return np.clip(0.5 + ((x - w / 2) * c + (y - h / 2) * s) / span, 0.0, 1.0)


def pattern_cover(kind: str, x: np.ndarray, y: np.ndarray, size: float, angle: float) -> np.ndarray:
    """پوششِ نقشِ تکرارشونده (۰..۱) در نقطه‌های x و y (پیکسل از مرکزِ لایه). size = دورهٔ تکرار به پیکسل؛ همین فرمول در fxFinal ِ مرورگر است."""
    s, c, n = max(2.0, size), math.cos(math.radians(angle)), math.sin(math.radians(angle))
    u, v = (x * c + y * n) / s, (y * c - x * n) / s
    u, v = u - np.floor(u) - 0.5, v - np.floor(v) - 0.5
    if kind == "dots":
        return np.clip(0.5 - (np.sqrt(u * u + v * v) - 0.3) * s, 0.0, 1.0)
    a, b = (np.clip(0.5 - (np.abs(t) - 0.25) * s, 0.0, 1.0) for t in (u, v))
    return a if kind == "stripes" else a * (1.0 - b) + b * (1.0 - a)


def _two_sides(alpha: np.ndarray, off: float, blur: float, angle: float, W: float) -> np.ndarray:
    """S(−o) − S(+o)، ۲۵۵− تا ۲۵۵: مثبت روی لبه‌ای که رو به جهتِ آمدنِ angle است، منفی روی لبهٔ روبه‌رو. پایهٔ «لبهٔ برجسته» و «ساتن»."""
    dx, dy = off * math.cos(math.radians(angle)), off * math.sin(math.radians(angle))
    return _shadow_field(alpha, {"dx": -dx, "dy": -dy, "blur": blur}, W) - _shadow_field(alpha, {"dx": dx, "dy": dy, "blur": blur}, W)


def inner_maps(alpha: np.ndarray, fx: dict, W: float) -> list[tuple[np.ndarray, np.ndarray]]:
    """[(رنگ، نقشهٔ uint8)] ِ ساتن، درخشش و سایهٔ درونی و لبهٔ برجسته، به ترتیبِ کشیدن؛ پوشش و نقش آلفا نمی‌خواهند و در `paint_inside` حساب می‌شوند."""
    out: list[tuple[np.ndarray, np.ndarray]] = []
    e = effective(fx)
    gl, sh, sa, be = e.get("inner_glow"), e.get("inner"), e.get("satin"), e.get("bevel")
    if sa:
        out.append((_rgb(sa["color"]), _u8(np.abs(_two_sides(alpha, sa["dist"], sa["blur"], sa["angle"], W)), float(sa["opacity"]))))
    if gl:
        d = dilate_disc(255 - alpha, float(gl["size"]) * W)
        out.append((_rgb(gl["color"]), _u8(_blur(d.astype(np.float32), float(gl["blur"]) * W), float(gl["opacity"]))))
    if sh:
        out.append((_rgb(sh["color"]), _u8(255.0 - _shadow_field(alpha, sh, W), float(sh["opacity"]))))
    if be:
        d = _two_sides(alpha, be["size"], be["soft"], be["angle"], W)
        out += [(_rgb(be["dark"]), _u8(-d, float(be["opacity"]))), (_rgb(be["light"]), _u8(d, float(be["opacity"])))]
    return out


def paint_inside(lc: np.ndarray, top: int, box: tuple[int, int], e: dict, inside, m: int, W: float) -> np.ndarray:
    """رنگِ یک نوارِ لایه (float ۰..۱، ردیفِ اولش top در خودِ لایه) با جلوه‌های درونیِ ``e``. box = (پهنا، بلندیِ) لایه، m = حاشیهٔ نقشه‌ها، W = پهنای بوم."""
    n, w = lc.shape[:2]
    overlay, pat = e.get("overlay"), e.get("pattern")
    if overlay:
        color, op = _rgb(overlay["color"]), float(overlay["opacity"])
        if overlay.get("color2"):
            y, x = np.mgrid[top:top + n, 0:w].astype(np.float32) + 0.5
            t = gradient_t(x, y, box[0], box[1], float(overlay.get("angle") or 0))[..., None]
            color = (color * (1.0 - t) + _rgb(overlay["color2"]) * t).astype(np.float32)
        lc = lc * (1.0 - op) + color * op
    if pat:
        y, x = np.mgrid[top:top + n, 0:w].astype(np.float32) + 0.5
        a = (pattern_cover(pat["kind"], x - box[0] / 2, y - box[1] / 2, float(pat["size"]) * W, float(pat["angle"])) * float(pat["opacity"])).astype(np.float32)[..., None]
        lc = lc * (1.0 - a) + _rgb(pat["color"]) * a
    for color, amap in inside:
        a = amap[m + top:m + top + n, m:m + w].astype(np.float32)[..., None] / 255.0
        lc = lc * (1.0 - a) + color * a
    return lc


def maps(alpha: np.ndarray, fx: dict, W: float) -> list[tuple[np.ndarray, np.ndarray]]:
    """[(رنگِ ۰..۱ (۳)، نقشهٔ آلفای uint8)] از پایین به بالا (سایه، درخشش، خطِ دور)؛ alpha = uint8 ِ دارای حاشیه."""
    out: list[tuple[np.ndarray, np.ndarray]] = []
    sh, gl, st = fx.get("shadow"), fx.get("glow"), fx.get("stroke")
    if sh and sh["opacity"] > 0:
        out.append((_rgb(sh["color"]), _u8(_shadow_field(alpha, sh, W), float(sh["opacity"]))))
    if gl and gl["opacity"] > 0:
        d = dilate_disc(alpha, float(gl["size"]) * W)
        f = _blur(d.astype(np.float32), float(gl["blur"]) * W)
        out.append((_rgb(gl["color"]), _u8(f, float(gl["opacity"]))))
        del f, d
    if st and st["w"] > 0 and st["opacity"] > 0:
        d = dilate_disc(alpha, float(st["w"]) * W)
        out.append((_rgb(st["color"]), _u8(d.astype(np.float32), float(st["opacity"]))))
        del d
    return out


def bake(tile: Image.Image, pivot: tuple[float, float], fx: dict | None, W: float) -> tuple[Image.Image, tuple[float, float]]:
    """تایلِ RGBA + افکت ⇒ (تایلِ تازه، محورِ جابه‌جاشده). fx خالی ⇒ همان ورودی."""
    if not active(fx):
        return tile, pivot
    m = margin(fx, W)
    rgba = np.asarray(tile.convert("RGBA"))
    h, w = rgba.shape[:2]
    H2, W2 = h + 2 * m, w + 2 * m
    alpha = np.zeros((H2, W2), np.uint8)
    alpha[m:m + h, m:m + w] = rgba[..., 3]
    e = effective(fx)
    layers_, inside, fill = maps(alpha, fx, W), inner_maps(alpha, fx, W), float(e.get("fill", 1.0))
    del alpha
    out = np.empty((H2, W2, 4), np.uint8)
    step = max(1, STRIP_PIXELS // W2)
    for a in range(0, H2, step):
        b = min(H2, a + step)
        pm = np.zeros((b - a, W2, 3), np.float32)        # رنگِ پیش‌ضرب‌شده
        ac = np.zeros((b - a, W2), np.float32)
        for color, amap in layers_:
            al = amap[a:b].astype(np.float32) / 255.0
            pm = pm * (1.0 - al)[..., None] + color * al[..., None]
            ac = al + ac * (1.0 - al)
        r0, r1 = max(a, m), min(b, m + h)
        if r1 > r0:
            seg = rgba[r0 - m:r1 - m]
            la = seg[..., 3].astype(np.float32) / 255.0
            lc = seg[..., :3].astype(np.float32) / 255.0
            if inside or "overlay" in e or "pattern" in e:
                lc = paint_inside(lc, r0 - m, (w, h), e, inside, m, W)
            la = la * fill
            sl = (slice(r0 - a, r1 - a), slice(m, m + w))
            pm[sl] = lc * la[..., None] + pm[sl] * (1.0 - la)[..., None]
            ac[sl] = la + ac[sl] * (1.0 - la)
        rgb = np.where(ac[..., None] > 1e-6, pm / np.maximum(ac[..., None], 1e-6), 0.0)
        out[a:b, :, :3] = np.clip(np.rint(rgb * 255.0), 0, 255).astype(np.uint8)
        out[a:b, :, 3] = np.clip(np.rint(ac * 255.0), 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA"), (pivot[0] + m, pivot[1] + m)
