"""عکسِ شروعِ هر صحنهٔ آدم‌دار پیش از ساختِ ویدیو سنجیده می‌شود: حرکتِ ورزشی با راهنمایش، و هر آدمی برای دستِ اضافه؛ عکسِ غلط دوباره کشیده می‌شود.

چرا (۱۴۰۵/۱۰/۰۷): در فیلمِ ۵۶ چغر گوینده می‌گفت «ساعد را به چهارچوبِ در تکیه دهید»، ولی مدلِ عکس آرنجِ راهنما را پایین آورده بود و ویدیو
مردی شد که به در تکیه داده است. ده دقیقه کارِ ویدیو روی عکسِ غلط هدر می‌رفت و خروجی حرکتِ اشتباه یاد می‌داد.
چطور: راهنما و عکس دو قابِ یک کلیپِ کوتاه می‌شوند؛ کارِ ``vguard.scan`` (همان نگهبانِ ویدیو، روی پردازنده، چند ثانیه) نقطه‌های تن را می‌دهد و
``pose_match`` زاویه‌ها را مقایسه می‌کند. فرقِ بیشتر از ``LIMIT`` ⇒ ساختِ دوباره با وفاداریِ بیشتر به راهنما؛ بهترین عکس می‌ماند.
دستِ اضافه (۱۴۰۵/۱۰/۰۸): مدلِ عکس گاهی مردِ سه‌دست یا چهاردست می‌کشد و ویدیو از همان شروع می‌شود. موتور دست‌ها را می‌شمارد (``natural``، ``pose_match.extra_hands``).
سنجش: ۹۰ عکسِ ۲۱ حرکت؛ درست‌ها تا ۲۴ درجه، غلط‌ها از ۴۷ درجه به بالا.
که صدا می‌زند: ``apps.content.tasks._flux_anchor`` و ``apps.content.same_person.shooter``. نودِ توانا نیست یا سنجش نشد ⇒ همان عکسِ اول، بی خطا.
"""
from __future__ import annotations

import json
import logging
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from PIL import Image

from . import pose_match
from .ffmpeg import FFMPEG, _run

logger = logging.getLogger(__name__)

#: بیشترین فرقِ پذیرفتنیِ جهتِ یک دست یا پا با راهنما، به درجه
LIMIT = 35.0
#: هر بارِ ساختِ دوباره چقدر از «مقدارِ تغییرِ راهنما» کم شود؛ تعدادِ همین فهرست تعدادِ بارهاست
LESS = (0.0, 0.08, 0.16)
#: عکسی که دستِ اضافه دارد حداکثر چند بار دیگر، با دانهٔ تازه، کشیده می‌شود
AGAIN = 2
#: نمرهٔ عکسی که بعد از یک عکسِ سه‌دست آمد و نشد دست‌هایش را شمرد: میانِ «درست» و «یک دستِ اضافه»
UNSURE = 0.5
#: بیشترین ماندن در صفِ سرورِ پردازش برای یک سنجش (ثانیه)
QUEUE_S = 600
#: فشرده‌سازیِ کلیپِ کوتاهِ وارسی: همان کیفیتِ کلیپ‌های واقعی. با «بی‌افت و هر قاب جدا» (crf 8، g 1) یک عکس ۸۵۰ کیلوبایت می‌شد و روی خطِ کند
#: چند دقیقه در راه بود؛ حالا ۲۳۰ کیلوبایت است و موتور همان را می‌بیند (PSNR ۴۵٫۵، ۱۴۰۵/۱۰/۱۰)
PACK = ("-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p")


def enabled() -> bool:
    """کلیدِ ``UPMARKET_AI["MOVE_POSE_CHECK"]`` (پیش‌فرض روشن)."""
    return bool(settings.UPMARKET_AI.get("MOVE_POSE_CHECK", True))


def look(pictures, *, store=None) -> list[dict] | None:
    """آنچه موتور در هر عکس می‌بیند (``people``، ``faces``، ``hands``) در اندازهٔ عکسِ اول. همهٔ عکس‌ها قاب‌های یک کلیپ می‌شوند، پس یک کارِ چندثانیه‌ای بس است. None یعنی «نشد بسنجیم»."""
    from apps.compute import services as compute

    from . import autofix

    if not enabled() or not autofix.available():
        return None
    work = Path(tempfile.mkdtemp(prefix="pose-"))
    try:
        with Image.open(pictures[0]) as im:
            size = (im.width // 2 * 2, im.height // 2 * 2)
        for i, path in enumerate([*pictures, pictures[-1]]):                   # موتور دست‌کم دو قاب می‌خواهد؛ یک عکسِ تنها هم سنجیده می‌شود
            with Image.open(path) as im:
                im.convert("RGB").resize(size).save(work / f"f{i}.png")
        clip = work / "clip.mp4"
        _run([FFMPEG, "-y", "-framerate", "16", "-i", str(work / "f%d.png"), *PACK, str(clip)])
        row = compute.enqueue(autofix.KIND, {"videos": ["clip.mp4"]}, {"clip.mp4": str(clip)}, store=store, origin="posecheck",
                              priority=autofix.SCAN_PRIORITY, timeout_s=autofix.SCAN_TIMEOUT_S)
        row = compute.wait(row, row.timeout_s, queue_s=QUEUE_S)
        frames = json.loads(compute.output_path(row, "observations_0.json").read_text(encoding="utf-8"))["frames"]
        return frames[:len(pictures)] if len(frames) >= len(pictures) else None
    except Exception as exc:  # noqa: BLE001 - سنجش هرگز ساختِ ویدیو را نمی‌اندازد
        logger.warning("%s was not looked at (%s): %s", ", ".join(Path(x).name for x in pictures), type(exc).__name__, exc)
        return None
    finally:
        shutil.rmtree(work, ignore_errors=True)


def people(pictures, *, store=None) -> list[list] | None:
    """آدم‌های هر عکس (هر آدم: نقطه‌های تنش)؛ None یعنی «نشد ببینیم»."""
    seen = look(pictures, store=store)
    return seen and [[one["kp"] for one in f.get("people") or []] for f in seen]


def extra_hands(frame) -> int | None:
    """چند دستِ اضافه در یک عکسِ دیده‌شده؛ None: شمرده نشد (مدلش روی نود نیست یا تن دیده نمی‌شود)."""
    return pose_match.extra_hands(frame.get("people") or [], frame["hands"]) if "hands" in frame else None


def natural(draw, *, store=None):
    """سازندهٔ عکس را طوری می‌پیچد که آدمِ سه‌دست پذیرفته نشود. ورودی و خروجی: ``shoot(prompt, n)`` ⇒ مسیر.

    حداکثر ``AGAIN`` بارِ دیگر با دانهٔ تازه می‌سازد و عکسِ با کمترین دستِ اضافه را برمی‌گرداند؛ نودِ توانا نبود ⇒ همان عکسِ اول."""
    def shoot(prompt, n):
        """یک عکس، و اگر دستِ اضافه داشت چند عکسِ دیگر."""
        best = None
        for turn in range(AGAIN + 1):
            path = draw(prompt, n * (AGAIN + 1) + turn)
            seen = look([path], store=store)
            extra = extra_hands(seen[0]) if seen else None
            if extra is None:
                extra = UNSURE if best else 0            # نشمردنی: بارِ اول پذیرفته می‌شود؛ بعد از یک عکسِ خراب بهتر از آن است، ولی باز هم گشته می‌شود
            if best is None or extra < best[0]:
                best = (extra, path)
            if not extra:
                break
            logger.info("%s has %s hand(s) too many", Path(path).name, extra)
        return best[1]

    return shoot


def measure(guide, picture, *, store=None) -> dict | None:
    """فرقِ حالتِ تنِ عکس با راهنما (``pose_match.compare``)؛ None یعنی «نشد بسنجیم»."""
    seen = look([guide, picture], store=store)
    bodies = [[one["kp"] for one in f.get("people") or []] for f in seen or []]
    if not seen or not bodies[0]:
        return None
    found = pose_match.compare(bodies[0][0], bodies[1][0]) if bodies[1] else {"worst": 180.0, "part": "nobody", "parts": {}}
    extra = extra_hands(seen[1])
    return {**found, "worst": 180.0, "part": "a hand too many"} if found and extra else found


def matched(draw, guide, *, store=None):
    """سازندهٔ عکس را طوری می‌پیچد که حالتِ غلط پذیرفته نشود.

    ورودی: ``draw(prompt, n, less)`` (متن، شمارهٔ ساخت، چقدر کمتر از راهنما دور شود ⇒ مسیر)، مسیرِ راهنما؛ خروجی: ``shoot(prompt, n)``."""
    def shoot(prompt, n):
        """تا سه بار می‌سازد و نزدیک‌ترین عکس به راهنما را برمی‌گرداند."""
        best = None
        for turn, less in enumerate(LESS):
            path = draw(prompt, n * len(LESS) + turn, less)
            found = measure(guide, path, store=store)
            if found is None:                               # سنجش‌پذیر نیست: دوباره ساختن هم چیزی را روشن نمی‌کند
                return path if best is None else best[1]
            logger.info("pose of %s: %s off by %.0f degrees", Path(path).name, found["part"], found["worst"])
            if best is None or found["worst"] < best[0]:
                best = (found["worst"], path)
            if found["worst"] <= LIMIT:
                break
        return best[1]

    return shoot
