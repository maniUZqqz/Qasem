"""کارتِ پایانیِ ویدیوی هوش مصنوعی: عکسِ واقعیِ کالا با نام، قیمت، دعوت و راهِ تماسِ فروشگاه، در ۲٫۶ ثانیهٔ آخر.

چرا (فهرستِ جامانده‌ها، موردِ ۱۰): «عکس‌برداریِ راهنمادار» کارتِ پایانی داشت و ویدیوی هوش مصنوعی نه؛ بیننده آخرِ ویدیو نمی‌فهمید
از کجا بخرد، و کالای واقعی را (نه برداشتِ مدل از آن را) هیچ‌جا نمی‌دید.
چه می‌کند: پوستر با همان طرحِ `apps/shoot/poster.py` ساخته می‌شود، از آخرین قابِ ویدیو نرم روی آن می‌رود و به ته می‌چسبد. اگر مشخصاتِ
دو تکه یکی باشد خودِ ویدیو دوباره رمز نمی‌شود (`concat_videos`).
قول‌ها: هیچ حرفی ساخته نمی‌شود (نام، قیمت و تماس از پایگاه می‌آید و نبودشان جای خالی نمی‌گذارد)؛ خطا هرگز ساختِ ویدیو را نمی‌شکند.
که صدا می‌زند: `apps/content/tasks.py` (بعد از پرداختِ تصویر، و بعد از لب‌خوانی که تصویر از نو چیده می‌شود). خاموش: `VIDEO_END_CARD=0`
یا `end_card: false` در درخواست. صدا: `silence` هم‌اندازهٔ کارت به تهِ گفتار اضافه می‌شود، وگرنه `-shortest` کارت را می‌بُرید.
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from django.conf import settings

from .ffmpeg import FFMPEG, VIDEO_DELIVERY, _run, concat_videos, extract_last_frame, probe_video

logger = logging.getLogger(__name__)

SECONDS = 2.6
FADE = 0.45


def wanted(context: dict | None = None) -> bool:
    """روشن است؟ کلیدِ `UPMARKET_AI["VIDEO_END_CARD"]` و انتخابِ همین کار (`context["end_card"]`، پیش‌فرض بله)."""
    return bool(settings.UPMARKET_AI.get("VIDEO_END_CARD", True)) and bool((context or {}).get("end_card", True))


def texts(product, store, cta: str = "") -> dict:
    """نوشته‌های کارت از دادهٔ خودِ فروشگاه. ورودی: محصول، فروشگاه، دعوتِ سناریو؛ خروجی: dict ِ `poster.compose`."""
    from apps.shoot import plan, poster

    cta = " ".join(str(cta or "").split())
    return {"title": str(getattr(product, "name", "") or "")[:60], "features": [], "price": plan._price_text(product),
            "cta": cta if 0 < len(cta) <= 40 else plan.default_cta(product), "contact": poster.contact_line(store)}


def draw(photo_path, size, product, store, cta: str, out_path) -> Path:
    """تصویرِ کارت را با طرحِ پوسترِ فروشگاه می‌سازد."""
    from PIL import Image, ImageOps

    from apps.shoot import poster

    with Image.open(photo_path) as im:
        shot = ImageOps.exif_transpose(im).convert("RGBA")
    # عکسِ بی‌پس‌زمینه خودش برشِ کالاست؛ اگر ساده به RGB می‌رفت، جای شفاف سیاه می‌شد (کالاهای ABAone، ۱۴۰۵/۱۰/۰۷)
    clear = shot.getchannel("A").histogram()
    cutout = shot if sum(clear[:16]) > 0.05 * shot.width * shot.height else None
    photo = Image.new("RGB", shot.size, (255, 255, 255))
    photo.paste(shot, mask=shot.getchannel("A"))
    poster.compose_any(photo, cutout=cutout, size=size, template="bold", texts=texts(product, store, cta), logo=poster.store_logo(store),
                       brand=poster.brand_color(store), store_name=store.name).save(out_path)
    return Path(out_path)


def append(video_path, product, store, *, cta: str = "", photo_path=None, out_path, seconds: float = SECONDS) -> tuple[Path, dict]:
    """کارت را به تهِ ویدیو می‌چسباند.

    ورودی: ویدیو، محصول، فروشگاه، دعوت، عکسِ واقعیِ کالا، فایلِ خروجی. خروجی: (ویدیوی نهایی، {"ok", "seconds" یا "note"})؛
    بی عکس یا با خطا همان ویدیوی ورودی برمی‌گردد."""
    video, out = Path(video_path), Path(out_path)
    if photo_path is None or not Path(photo_path).is_file():
        return video, {"ok": False, "note": "کالا عکس ندارد؛ کارتِ پایانی ساخته نشد"}
    work = out.with_name(out.stem + "_card")
    try:
        work.mkdir(parents=True, exist_ok=True)
        info = probe_video(video)
        w, h, fps = info["width"], info["height"], info["fps_text"]
        last = extract_last_frame(video, work / "last.png")
        card = draw(photo_path, (w, h), product, store, cta, work / "card.png")
        clip = work / "card.mp4"
        from services.editing import sourcecolour

        same = sourcecolour.is_709(video)                    # کارت همان رنگی را می‌گیرد که فیلم دارد؛ وگرنه تهِ فیلم رنگش می‌پرید
        to = ":out_color_matrix=bt709:out_range=tv" if same else ""
        _run([FFMPEG, "-y", "-loop", "1", "-framerate", fps, "-t", f"{FADE + 0.1:.3f}", "-i", str(last),
              "-loop", "1", "-framerate", fps, "-t", f"{seconds:.3f}", "-i", str(card), "-filter_complex",
              f"[0:v]scale={w}:{h}{to},setsar=1,format=yuv420p[a];[1:v]scale={w}:{h}{to},setsar=1,format=yuv420p[b];"
              f"[a][b]xfade=transition=fade:duration={FADE}:offset=0,fps={fps}{',' + sourcecolour.TAGGED if same else ''}[v]",
              "-map", "[v]", "-an", "-t", f"{seconds:.3f}", *VIDEO_DELIVERY, *(sourcecolour.TAGS if same else []), str(clip)])
        concat_videos([video, clip], out)
        return out, {"ok": True, "seconds": round(probe_video(out)["duration"] - info["duration"], 3)}
    except Exception as exc:  # noqa: BLE001 - کارت یک اضافه است؛ ویدیوی آماده نباید به خاطرش از دست برود
        logger.warning("end card for %s not made: %s", video, exc)
        return video, {"ok": False, "note": f"کارتِ پایانی ساخته نشد: {exc}"[:200]}
    finally:
        shutil.rmtree(work, ignore_errors=True)
