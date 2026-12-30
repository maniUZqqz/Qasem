# -*- coding: utf-8 -*-
"""قفلِ کالا: در ویدیوی محصول، خودِ کالا در همهٔ قاب‌ها همان پیکسل‌های عکسِ واقعی است و فقط دوروبرش زنده است.

چرا: Wan از روی یک قاب حرکت می‌سازد و شکلِ کالا را حدس می‌زند. در ویدیوی آبپاشِ اباوان (۱۴۰۵/۱۰/۰۶) بازو چرخید، پایه به چند تکهٔ خیالی تبدیل شد و
مشتری کالایی را می‌دید که وجود ندارد. هیچ پرامپتی این را تضمین نمی‌کند، پس کالا اصلاً به مدل داده نمی‌شود:

۱. FLUX صحنهٔ خالی را می‌سازد (``apps/content/product_scene.py`` ⇐ ``plate``).
۲. Wan فقط همان صحنهٔ خالی را با دوربینِ ثابت زنده می‌کند (``plate_prompt``): باد، نور، ریزگرد.
۳. ``compose`` کالای واقعی و سایه‌اش را روی تک‌تکِ قاب‌ها می‌نشاند. اگر دوربینِ مدل کمی تکان خورد، کالا همراهِ همان سطح جابه‌جا می‌شود (``track``).
   مدل گاهی وسطِ فیلم چیزی وارد می‌کند (یک دست با مشتی گندم، همان روز)؛ ``clean_until`` آن لحظه را پیدا می‌کند و فقط بخشِ سالم به کار می‌رود (``timeline``).
   بخشِ سالمِ خیلی کوتاه ⇒ همان قابِ اول ثابت می‌ماند.
   ویدیو همین‌جا ۳۲ قاب در ثانیه می‌شود (``SMOOTH_FPS``): فقط زمینهٔ کوچکِ مدل هموار می‌شود و کالا در هر قاب از نو می‌نشیند. اگر این کار به ``enhance`` بماند
   روی قابِ ۷۲۰×۱۲۴۸ بیش از ده دقیقه طول می‌کشد (کارِ ۳۰۶) و لبه و نوشتهٔ کالا هم موج برمی‌دارد.
۴. حرکتِ دوربین را خودمان می‌دهیم (``MOVES``): نزدیک شدنِ نرم؛ کالا همیشه کامل در کادر است و چون از عکسِ بزرگ می‌آید تیز می‌ماند.

کجا به کار می‌رود: ``apps/content/tasks.py`` ⇐ ``generate_video_task``، برای صحنه‌هایی که آدم ندارند. کالای پوشیدنی و صحنهٔ آدم‌دار مثلِ قبل با خودِ مدل ساخته می‌شود.
"""
from __future__ import annotations

import logging
import math
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

#: لایهٔ کالا چند برابرِ کادرِ Wan ساخته می‌شود (۴۸۰×۸۳۲ ⇒ ۹۶۰×۱۶۶۴) تا در نمای نزدیک هم تیز بماند
DETAIL = 2
#: کوچک‌ترین ضلعِ خروجی؛ همان اندازه‌ای که ``enhance`` در پایان می‌دهد، پس کالا دو بار بزرگ نمی‌شود
OUT_SHORT = 720
#: نرخِ قابِ خروجی؛ همان که ``enhance`` در پایان می‌خواهد
SMOOTH_FPS = 32
#: حرکتِ دوربین برای صحنه‌های پشتِ هم: (بزرگ‌نماییِ آغاز، بزرگ‌نماییِ پایان). صحنهٔ دوم نمای نزدیک‌تر است تا برش دیده شود.
MOVES = ((1.00, 1.10), (1.36, 1.18), (1.08, 1.20))
#: کالا در نزدیک‌ترین نما بیش از این از پهنا و بلندیِ کادر را نمی‌گیرد (هیچ‌وقت بریده نمی‌شود)
FILL_W, FILL_H = 0.92, 0.86
#: پایینِ کالا در کادر از این پایین‌تر نمی‌آید: زیرش جای زیرنویس و دکمه‌های ریلز است
LOW = 0.80
#: جابه‌جاییِ سطح کمتر از این (پیکسلِ کادرِ Wan) یعنی دوربین ثابت بوده؛ کالا بی‌لرزش می‌ماند
STILL_PX = 1.5
#: بیشتر از این یعنی صحنه عوض شده، نه دوربین
MAX_SHIFT, MAX_SCALE = 0.16, 0.22
#: تغییرِ یک خانهٔ درشت (۲۴×۴۲) میانِ دو قابِ پیاپی. باد در برگِ نزدیک گاهی یک قاب تا ۳۶ می‌رود، چیزی که وارد می‌شود چند قابِ پشتِ هم ۴۳ تا ۱۹۴؛
#: پس JUMP فقط وقتی حساب است که بیشتر از OWN برابرِ لرزشِ همیشگیِ همان گوشه باشد و دوام بیاورد، یا یک‌باره از BIG بگذرد
JUMP, OWN, BIG = 26.0, 1.8, 60.0
#: میانگینِ تغییرِ کلِ کادر در یک قاب؛ در کلیپِ سالم زیرِ ۲ است، بیشتر از این یعنی خودِ صحنه بریده شده
CUT = 9.0
#: چند قابِ پیش از ورود هم کنار می‌رود: لبهٔ محوِ همان چیز
BEFORE = 5
#: کلیپِ زمینه بیش از این ساخته نمی‌شود (قاب، ۴ک+۱). در شش کلیپِ واقعی گربه، توپ، چوب و دست همه پس از ثانیهٔ دوم وارد شدند؛ کلیپِ ۳ ثانیه‌ای هم سالم‌تر
#: است و هم نصفِ وقتِ کارت را می‌برد. ``timeline`` آن را آرام‌تر روی کلِ صحنه پخش می‌کند.
PLATE_FRAMES = 49
#: بخشِ سالمِ کوتاه‌تر از این (قاب) به کار نمی‌آید
LEAST = 24

#: آنچه در هر جا زنده است (نخستین الگوی جور). کالا در پرامپت نیست، چون در صحنه نیست. فقط چیزی که «هست» گفته می‌شود: مدل «no people» را «people» می‌خواند
#: و با «camera fixed on a tripod» یک دوربینِ عکاسی واردِ مزرعه کرد (۱۴۰۵/۱۰/۰۶)؛ پس نامِ ابزارِ فیلم‌برداری هم نمی‌آید (``_GEAR``).
_AMBIENT = (
    (r"irrigation water|water spray|water mist", "the distant water spray keeps falling in soft glittering drops, fine mist drifts and the plants sway gently"),
    (r"field|farm|garden|orchard|greenhouse|lawn|crop|wheat|tree|plant|leaf|leaves|landscape|yard|meadow|soil",
     "the plants sway gently in a light breeze and the warm sunlight glows softly"),
    (r"river|stream|pool|lake|water|rain", "the water ripples and glints softly in the light"),
    (r"gym|fitness|workout|stadium|track", "the light beams shift slowly and softly"),
    (r"workshop|factory|warehouse|industrial|garage|concrete|metal", "daylight from a window moves slowly across the wall"),
    (r"kitchen|cafe|restaurant|table|home|living", "soft daylight moves slowly and the highlights shimmer gently"),
)
_AMBIENT_ANY = "the light moves slowly and softly and the highlights shimmer gently"
#: تکهٔ جمله‌ای که از ابزارِ فیلم‌برداری می‌گوید
_GEAR = re.compile(r"[^,.;]*\b(?:camera|tripod|lens|photographer|cameraman|dolly|drone)\w*\b[^,.;]*[,.;]?", re.IGNORECASE)


@dataclass
class Lock:
    """کالای قفل‌شدهٔ یک صحنه: صحنهٔ خالی، لایهٔ کالا و سایه (``DETAIL`` برابرِ کادر) و جای کالا در کادر."""

    plate: Path                                            # صحنهٔ خالی، هم‌اندازهٔ کادرِ Wan
    layer: object                                          # PIL RGBA
    shade: object                                          # PIL L: ۲۵۵ = بی‌سایه
    box: tuple[float, float, float, float]                 # (چپ، بالا، پهنا، بلندی) نسبت به کادر
    stage: str = ""
    notes: list[str] = field(default_factory=list)
    view: tuple | None = None                              # نمای نزدیک (``detail_view``)؛ None یعنی کلِ کالا در کادر
    result: str = ""                                       # نمای «نتیجهٔ کارِ کالا»: متنِ حرکت؛ چنین صحنه‌ای کالا ندارد و مثلِ ویدیوی معمولی ساخته می‌شود


#: نمای نزدیک: بزرگ‌نماییِ آغاز و پایان، و کمترین وضوحِ عکس (پیکسلِ عکسِ کالا به پیکسلِ خروجی) که هنوز تیز دیده می‌شود
CLOSE = (1.55, 2.2)
SHARP = 0.6
CLOSE_LEAST = 1.4         # نمایی که کمتر از این نزدیک شود با نمای معمولی فرقی ندارد؛ پس ساخته نمی‌شود
#: نمای نزدیک دستِ‌کم این سهم از پهنا یا بلندیِ کالا را بیرونِ کادر می‌گذارد. کمتر از آن نمای نزدیک نیست، کالای بریده است: در فیلمِ آبپاشِ اباوان فقط سرِ لوله از
#: کادر بیرون زد و اشتباهِ فیلم‌بردار دیده می‌شد (سناریوی ۲۶، ۱۴۰۵/۱۰/۰۶)
CLOSE_HIDES = 0.2


def detail_view(layer, box, source_width: int, out_width: int = OUT_SHORT):
    """نمای نزدیکِ جزئیات برای یک صحنه: از کلِ کالا آرام به پرجزئیات‌ترین جایش.

    ورودی: لایهٔ کالا (RGBA، هم‌نسبتِ کادر)، جعبهٔ کالا، پهنای عکسِ بریدهٔ کالا (پیکسل)، پهنای خروجی؛ خروجی: ((x، y، زوم) آغاز، (x، y، زوم) پایان) به نسبتِ
    کادر، یا None وقتی عکس برای نمای نزدیک کوچک است یا کالا در کادر ریز است. چرا: سه صحنهٔ پشتِ هم همه یک نما بودند و فیلم یکنواخت می‌شد؛ تبلیغِ واقعی
    همیشه یک نمای نزدیک از جنس و ساختِ کالا دارد."""
    import cv2
    import numpy as np

    z = min(CLOSE[1], source_width / max(1.0, box[2] * out_width * SHARP))              # عکسِ کوچک‌تر ⇒ بزرگ‌نماییِ کمتر، تا نما تار نشود
    if z < CLOSE_LEAST or max(box[2], box[3]) < 0.3 or 1 / z > (1 - CLOSE_HIDES) * max(box[2], box[3]):
        return None
    small = np.asarray(layer.convert("RGBA").resize((144, int(round(144 * layer.height / layer.width)))), dtype=np.float32)
    h, w = small.shape[:2]
    solid = small[..., 3] / 255.0
    body = small[..., :3] * solid[..., None] + 255.0 * (1 - solid[..., None])
    inside = cv2.erode(solid, np.ones((3, 3), np.uint8))                                  # لبهٔ بیرونیِ کالا جزئیات نیست
    edges = np.abs(cv2.Laplacian(cv2.cvtColor(body, cv2.COLOR_RGB2GRAY), cv2.CV_32F)) * inside
    colour = (body.max(axis=2) - body.min(axis=2)) * inside                               # رنگِ متفاوت (نازلِ برنجی) چشم را می‌گیرد
    worth = edges / (edges.max() or 1) + 0.8 * colour / (colour.max() or 1)
    ww, wh = int(w / z), int(h / z)
    seen, full = (cv2.boxFilter(m, cv2.CV_32F, (ww | 1, wh | 1), normalize=True, borderType=cv2.BORDER_CONSTANT) for m in (worth, solid))
    seen = np.where(full >= min(0.3, float(full.max()) * 0.8), seen, 0)
    y, x = np.unravel_index(int(np.argmax(seen)), seen.shape)
    half = 0.5 / z
    x, y = (min(max(v, half), 1 - half) for v in (x / w, y / h))
    middle = (box[0] + box[2] / 2, box[1] + box[3] / 2)
    return ((middle[0] * 0.6 + x * 0.4, middle[1] * 0.6 + y * 0.4, CLOSE[0] * z / CLOSE[1]), (x, y, z))


def glide(t: float, view) -> tuple[float, float, float]:
    """پنجرهٔ دوربین در نمای نزدیک، لحظهٔ t (۰ تا ۱)؛ خروجی مثلِ ``window``: (چپ، بالا، بزرگ‌نمایی)، همیشه داخلِ کادر."""
    e = _ease(min(1.0, max(0.0, t)))
    x, y, z = (a + (b - a) * e for a, b in zip(*view))
    side = 1 / z
    return min(max(x - side / 2, 0.0), 1 - side), min(max(y - side / 2, 0.0), 1 - side), z


def plate_prompt(stage: str, attempt: int = 1) -> str:
    """پرامپتِ Wan برای صحنهٔ خالی: دوربینِ ثابت، سطحِ بی‌حرکت، فقط پس‌زمینه زنده. ورودی: توصیفِ انگلیسیِ صحنه، شمارهٔ تلاش؛ خروجی: متن."""
    text = " ".join(_GEAR.sub(" ", str(stage or "")).split()).strip(" .,;")
    ambient = next((v for k, v in _AMBIENT if re.search(rf"\b(?:{k})s?\b", text, re.IGNORECASE)), _AMBIENT_ANY)
    if attempt > 1:
        ambient = _AMBIENT_ANY                              # بارِ دوم آرام‌ترین حرکتی که هنوز حرکت است
    return (f"{text + '. ' if text else ''}A calm, deserted, minimal place in one continuous static view; the framing stays exactly the same from start to finish. "
            f"The bare surface in the foreground is perfectly still. Far behind it, softly out of focus, {ambient}. "
            f"Quiet, natural and realistic, with steady light.")


def move_for(index: int, box: tuple[float, float, float, float]) -> tuple[float, float]:
    """بزرگ‌نماییِ آغاز و پایانِ صحنهٔ index (از ۱)، چنان‌که کالا همیشه کامل در کادر بماند."""
    a, b = MOVES[(max(1, int(index)) - 1) % len(MOVES)]
    most = max(1.0, min(FILL_W / max(0.05, box[2]), FILL_H / max(0.05, box[3])))
    a, b = min(a, most), min(b, most)
    if abs(a - b) < 0.05:                                   # کالای درشت جای نزدیک‌تر شدن ندارد ⇒ حرکتِ کوتاه‌تر، ولی حرکت
        a, b = (1.0, max(1.05, min(1.08, most))) if index % 2 else (max(1.05, min(1.08, most)), 1.0)
    return a, b


def _ease(t: float) -> float:
    """شروع و پایانِ نرم (۰ تا ۱)."""
    return t * t * (3 - 2 * t)


def window(t: float, move: tuple[float, float], box) -> tuple[float, float, float]:
    """پنجرهٔ دوربین در لحظهٔ t (۰ تا ۱): (چپ، بالا، بزرگ‌نمایی) نسبت به کادر؛ همیشه داخلِ کادر و رو به کالا."""
    z = move[0] + (move[1] - move[0]) * _ease(min(1.0, max(0.0, t)))
    side = 1 / z
    cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
    foot = box[1] + box[3]
    top = max(cy - side / 2, foot - max(LOW, foot) * side)          # کالا بالاتر از جای زیرنویس می‌ماند
    return min(max(cx - side / 2, 0.0), 1 - side), min(max(min(top, box[1]), 0.0), 1 - side), z


def plate_frames(frames: int) -> int:
    """طولِ کلیپِ زمینه برای صحنه‌ای با این تعداد قاب. ورودی: قاب‌های صحنه (۴ک+۱)؛ خروجی: قاب‌هایی که مدل باید بسازد."""
    return min(int(frames), PLATE_FRAMES)


def clean_until(frames) -> int:
    """تا کدام قاب صحنه سالم است (چیزی ناگهان وارد نشده)؟ ورودی: قاب‌های رنگی؛ خروجی: تعدادِ قاب‌های سالم از آغاز.

    هر قاب به خانه‌های درشت خلاصه می‌شود و هر خانه با لرزشِ همیشگیِ خودش و همسایه‌هایش سنجیده می‌شود: برگی که در باد تکان می‌خورد حساب نیست،
    توپ یا گربه‌ای که واردِ کادر می‌شود هست. پیش از این یک تکانِ برگ در قابِ پنجم کلِ زمینه را ثابت می‌کرد."""
    import cv2
    import numpy as np

    before, usual, hits = None, None, []
    for i, frame in enumerate(frames):
        now = cv2.resize(frame, (24, 42) if frame.shape[0] >= frame.shape[1] else (42, 24), interpolation=cv2.INTER_AREA).astype(np.float32)
        if before is not None:
            step = np.abs(now - before).max(axis=2)
            limit = JUMP if usual is None else np.maximum(JUMP, OWN * cv2.dilate(usual, np.ones((5, 5), np.uint8)))
            new = step > limit
            hits = [*hits[-2:], bool(new.any())]
            if bool((new & (step > BIG)).any()) or float(step.mean()) > CUT:
                return max(1, i - BEFORE)
            if sum(hits) >= 2:                              # یک تکان نبود؛ در سه قاب دو بار دیده شد
                return max(1, i - 1 - BEFORE)
            calm = np.where(new, 0, step).astype(np.float32)
            usual = calm if usual is None else np.maximum(usual, calm)
        before = now
    return len(frames)


def timeline(n: int, good: int, least: int = LEAST) -> list[float]:
    """برای هر قابِ خروجی، جای آن در بخشِ سالم. ورودی: تعدادِ قاب‌ها، تعدادِ سالم، کمترین بخشِ به‌دردبخور؛ خروجی: فهرستِ اعدادِ اعشاری.

    همه سالم ⇒ خودش؛ بیشترش سالم ⇒ کمی آهسته‌تر؛ کمتر ⇒ رفت‌وبرگشت (برای باد و نور دیده نمی‌شود)؛ خیلی کم ⇒ قابِ اول."""
    last = good - 1
    if good >= n:
        return [float(i) for i in range(n)]
    if good < least:
        return [0.0] * n
    if good >= n * 0.55:
        return [i * last / (n - 1) for i in range(n)]
    return [last / 2 * (1 - math.cos(math.pi * i / last)) for i in range(n)]


def track(grays, foot: tuple[float, float]):
    """جابه‌جاییِ سطحِ زیرِ کالا از قابِ اول تا هر قاب. ورودی: قاب‌های خاکستری (هم‌اندازه)، نقطهٔ پایهٔ کالا (پیکسل)؛
    خروجی: (فهرستِ ماتریس‌های ۲×۳، پذیرفته؟، توضیح). دوربینِ ثابت ⇒ همهٔ ماتریس‌ها همانی (کالا نمی‌لرزد).

    هر قاب با قابِ پیش از خودش سنجیده می‌شود، نه با قابِ اول: مدل بافتِ سنگ را آرام‌آرام از نو می‌کشد و بعد از دو ثانیه نیمی از نقطه‌های قابِ اول دیگر پیدا نمی‌شد."""
    import cv2
    import numpy as np

    eye = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float64)
    n, (h, w) = len(grays), grays[0].shape
    still = [eye.copy() for _ in range(n)]
    mask = np.zeros_like(grays[0])
    mask[int(max(0, foot[1] - h * 0.10)):, :] = 255         # سطحی که کالا رویش ایستاده؛ گندم و برگِ پشت خودشان حرکت می‌کنند
    total, rows, lost = np.eye(3), [(0.0, 0.0, 0.0, 0.0)], 0
    for a, b in zip(grays, grays[1:]):
        points = cv2.goodFeaturesToTrack(a, 240, 0.008, 6, mask=mask)
        step = None
        if points is not None and len(points) >= 14:
            now, ok, _err = cv2.calcOpticalFlowPyrLK(a, b, points, None, winSize=(21, 21), maxLevel=3)
            good = ok.reshape(-1) == 1
            if good.sum() >= 10:
                step, inliers = cv2.estimateAffinePartial2D(points[good], now[good], method=cv2.RANSAC, ransacReprojThreshold=0.8)
                if step is None or inliers.sum() < max(8, good.sum() * 0.4):
                    step = None
        if step is None:
            lost += 1
        else:
            total = np.vstack([step, [0, 0, 1]]) @ total
        moved = total @ np.array([foot[0], foot[1], 1.0])
        rows.append((moved[0] - foot[0], moved[1] - foot[1], math.log(max(1e-6, math.hypot(total[0, 0], total[1, 0]))), math.atan2(total[1, 0], total[0, 0])))
    if lost >= n - 1:                                       # زمینهٔ صافِ استودیو: چیزی برای لغزیدن دیده نمی‌شود
        return still, True, "surface too plain to track"
    if lost > n * 0.25:
        return still, False, f"surface lost in {lost} of {n} frames"
    path = np.array(rows)
    far = float(np.hypot(path[:, 0], path[:, 1]).max())
    if far <= STILL_PX and float(np.abs(path[:, 2]).max()) <= 0.006:
        return still, True, "camera still"
    if far > max(w, h) * MAX_SHIFT or float(np.abs(path[:, 2]).max()) > MAX_SCALE:
        return still, False, f"camera moved too far ({far:.0f}px)"
    pad = 4                                                 # نرم کردنِ مسیر: لرزشِ اندازه‌گیری کالا را نلرزاند
    kernel = np.exp(-0.5 * (np.arange(-pad, pad + 1) / 2.0) ** 2)
    kernel /= kernel.sum()
    long = np.pad(path, ((pad, pad), (0, 0)), mode="edge")
    path = np.stack([np.convolve(long[:, i], kernel, mode="valid") for i in range(4)], axis=1)
    path -= path[0]
    out = []
    for dx, dy, ls, a in path:
        c, s = math.exp(ls) * math.cos(a), math.exp(ls) * math.sin(a)
        out.append(np.array([[c, -s, foot[0] + dx - c * foot[0] + s * foot[1]], [s, c, foot[1] + dy - s * foot[0] - c * foot[1]]]))
    return out, True, f"followed {far:.1f}px"


def _frames(video, size: tuple[int, int], smooth: int = 0):
    """قاب‌های رنگیِ ویدیو به‌ترتیب. ورودی: مسیر، (پهنا، بلندی)، نرخِ هموارِ خواسته‌شده (۰ = همان قاب‌ها)؛ خروجی: مولدِ آرایهٔ uint8 (بلندی، پهنا، ۳: آبی، سبز، سرخ)."""
    import numpy as np

    from services.video.enhance import lower_priority, motion_filters
    from services.video.ffmpeg import FFMPEG

    w, h = size
    chain = ",".join([*(motion_filters(smooth) if smooth else []), f"scale={w}:{h}:flags=area"])
    p = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(video), "-an", "-vf", chain, "-pix_fmt", "bgr24", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, preexec_fn=lower_priority(10))
    try:
        while True:
            raw = p.stdout.read(w * h * 3)
            if len(raw) < w * h * 3:
                break
            yield np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3)
    finally:
        p.stdout.close()
        p.terminate()
        p.wait(timeout=30)


def compose(plate_video, lock: Lock, out_path, *, index: int = 1, frames_wanted: int = 0) -> dict:
    """کالای واقعی و سایه‌اش را روی ویدیوی صحنهٔ خالی می‌نشاند و حرکتِ دوربین می‌دهد.

    ورودی: ویدیوی Wan ِ صحنهٔ خالی، ``Lock``، مسیرِ خروجی، شمارهٔ صحنه (برای ``MOVES``)، تعدادِ قابِ صحنه وقتی کلیپِ زمینه از آن کوتاه‌تر است (``plate_frames``)؛ خروجی: گزارش {frames، move، camera، still_plate}.
    خطا: ``VideoProcessingError`` وقتی ویدیو خواندنی نیست یا ffmpeg نمی‌نویسد."""
    import cv2
    import numpy as np

    from services.video.ffmpeg import FFMPEG, VIDEO_DELIVERY, VideoProcessingError, probe_video

    info = probe_video(plate_video)
    w, h = info["width"], info["height"]
    k = max(1.0, OUT_SHORT / min(w, h))
    ow, oh = int(round(w * k / 2) * 2), int(round(h * k / 2) * 2)
    small = (w // 2, h // 2)
    frames = [f.copy() for f in _frames(plate_video, (w, h))]
    if len(frames) < 2:
        raise VideoProcessingError("ویدیوی صحنه خوانده نشد.")
    good = clean_until(frames)                              # روی قاب‌های خودِ مدل؛ در قاب‌های هموارشده جهش پخش می‌شود
    if good < min(len(frames), LEAST):
        good = 1
    n, per, rate = max(len(frames), int(frames_wanted)), 1, info["fps_text"]
    if info["fps"] and abs(info["fps"] * 2 - SMOOTH_FPS) < 0.5:
        n, per, rate = n * 2, 2, str(SMOOTH_FPS)
        if good > 1:
            smooth = [f.copy() for f in _frames(plate_video, (w, h), SMOOTH_FPS)][:good * 2]
            frames, good = smooth, len(smooth)
    del frames[good:]
    grays = [cv2.cvtColor(cv2.resize(f, small, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for f in frames]
    x, y, bw, bh = lock.box
    foot = ((x + bw / 2) * small[0], (y + bh) * small[1])
    path, steady, why = track(grays, foot) if good > 1 else ([np.array([[1.0, 0, 0], [0, 1.0, 0]])], False, "scene changed at once")
    if not steady:
        good, path, grays = 1, path[:1], grays[:1]
    when = timeline(n, good, LEAST * per)
    move = tuple(v[2] for v in lock.view) if lock.view else move_for(index, lock.box)
    half = np.array([[0.5, 0], [0, 0.5]])
    path = [np.hstack([m[:, :2], (np.linalg.inv(half) @ m[:, 2:])]) for m in path]      # جابه‌جاییِ نیم‌اندازه ⇒ اندازهٔ کاملِ Wan

    # نورِ زمینه که کم و زیاد می‌شود، کالا هم با آن می‌آید (وگرنه «چسبانده» دیده می‌شود)
    light = np.array([float(g.mean()) for g in grays]) + 1.0
    light = np.convolve(np.pad(light, 4, mode="edge"), np.ones(9) / 9, mode="valid")
    light = np.clip(light / light[0], 0.90, 1.12)

    layer = np.asarray(lock.layer.convert("RGBA"), dtype=np.float32)
    alpha = layer[..., 3:] / 255.0
    rgba = np.concatenate([layer[..., 2::-1] * alpha, alpha * 255.0], axis=2).astype(np.uint8)
    shade = np.asarray(lock.shade.convert("L"))
    down = w / rgba.shape[1]

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pipe = subprocess.Popen([FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{ow}x{oh}", "-r", rate, "-i", "-", "-an",
                             *VIDEO_DELIVERY, str(out_path)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    made = 0
    try:
        for i, at in enumerate(when):
            j, part = int(at), at - int(at)
            nxt = min(j + 1, good - 1)
            frame = frames[j] if part < 0.02 else cv2.addWeighted(frames[j], 1 - part, frames[nxt], part, 0)
            hold = path[j] * (1 - part) + path[nxt] * part
            wx, wy, z = glide(i / max(1, n - 1), lock.view) if lock.view else window(i / max(1, n - 1), move, lock.box)
            see = np.array([[z * k, 0, -wx * w * z * k], [0, z * k, -wy * h * z * k]])
            back = cv2.warpAffine(frame, see, (ow, oh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            put = see @ np.vstack([hold, [0, 0, 1]]) @ np.diag([down, down, 1.0])
            top = cv2.warpAffine(rgba, put, (ow, oh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0)).astype(np.float32)
            dim = cv2.warpAffine(shade, put, (ow, oh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=255).astype(np.float32) / 255.0
            glow = float(light[j] * (1 - part) + light[nxt] * part)
            done = back * dim[..., None] * (1 - top[..., 3:] / 255.0) + top[..., :3] * glow
            pipe.stdin.write(np.clip(done, 0, 255).astype(np.uint8).tobytes())
            made += 1
        pipe.stdin.close()
        err = pipe.stderr.read().decode("utf-8", "replace")
        if pipe.wait(timeout=300) != 0:
            raise VideoProcessingError(f"ویدیوی کالا نوشته نشد: {err[-300:]}")
    except BrokenPipeError as exc:
        raise VideoProcessingError("ویدیوی کالا نوشته نشد.") from exc
    finally:
        if pipe.poll() is None:
            pipe.kill()
            pipe.wait(timeout=30)
    report = {"frames": made, "fps": float(SMOOTH_FPS if per == 2 else info["fps"]), "size": [ow, oh], "move": [round(v, 2) for v in move], "camera": why, "clean_frames": good // per or 1, "still_plate": good == 1}
    logger.info("product lock: %s ⇒ %s %s", Path(plate_video).name, out_path.name, report)
    return report
