"""تدوینِ خودکار: برداشت‌ها ⇐ ویدیوی تبلیغاتیِ ۹:۱۶ (یا ۱:۱) و پوستر. همه روی سرورِ سایت با ffmpeg.

ویدیو از دو راه:

* راهِ اصلی: `cut.make`، همان موتورِ تبلیغی که تدوینِ خودکارِ ادیتور دارد (بهترین ثانیه‌ها، برش روی ضرب، قاب روی کالا، صدای خودِ فیلم).
* راهِ ساده (`_simple`)، فقط وقتی آن خطا داد: چند ثانیه از هر برداشت، متن در PNG، گذار و کارتِ پوستر.

پیش و پس از هر دو یکی است: صدای گوینده (اختیاری)، انتخابِ بهترین برداشتِ هر نما (`chosen_takes`)، بلندیِ صدا و تصویرِ بندانگشتی.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: render_video، chosen_takes، _with_director، _simple، fit_graph، caption_png، segment_video، join، render_poster
# وابسته به: ai.models، shoot.cut، shoot.media، shoot.models، shoot.poster، shoot.services، shoot.voice، services.audio و 3 مورد
# دیگر
# توسط: shoot.tasks، shoot.views
# آزمون‌ها: shoot.tests
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from PIL import Image, ImageDraw

from apps.common.fatext import half_spaces

from . import media, poster
from .models import ShootOutput, ShootTake
from .plan import spoken_fact
from .services import best_take

logger = logging.getLogger(__name__)

SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}
FPS = 30
XF = 0.4
TRANSITIONS = {"none": "", "fade": "fade", "slide": "slideleft", "zoom": "zoomin", "dissolve": "dissolve"}
FILM_CARD = "film"           # «کارتِ پایانی روی خودِ فیلم»، به‌جای یکی از طرح‌های پوستر
MIN_SEG = 1.2
STILL_SECONDS = 2.6
MAX_STILLS = 4


def _even(x: float) -> int:
    """عدد را به نزدیک‌ترین زوج می‌گرداند (برای رمزگذار).
    ورودی: x: float؛ خروجی: int.
    برمی‌گرداند: int (round (x / 2)) * 2
    """
    return int(round(x / 2)) * 2


#: نمای افقی در کادرِ عمودی تا این نسبت از دو طرف بریده می‌شود تا نوارِ باریک نباشد؛ نمای عمودی در کادرِ مربع همین‌طور از بالا و پایین
WIDE_KEEP, TALL_KEEP = 1.25, 0.8
#: بلندیِ صدای تبلیغ برای شبکه‌های اجتماعی (LUFS) و سقفِ قله (dBTP)
LUFS, PEAK = -14.0, -1.0


def fit_graph(src_w: int, src_h: int, W: int, H: int, inp: str, out: str) -> str:
    """کادرِ مقصد: نزدیک به همان نسبت ⇐ برش؛ خیلی متفاوت (افقی در ۹:۱۶) ⇐ روی نسخهٔ محوشدهٔ خودش، با کمی برش و لبهٔ محو.

    پیش از ۴٫۵۳ نمای افقی نواری با لبهٔ تیز وسطِ کادر بود و تبلیغ سرهم‌بندی دیده می‌شد. ماسکِ لبه یک بار ساخته و تکرار می‌شود (ارزان)."""
    ar_s = (src_w or W) / max(1, (src_h or H))
    ar_d = W / H
    if abs(ar_s / ar_d - 1) < 0.28:
        return f"[{inp}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[{out}]"
    wide = ar_s > ar_d
    ar_f = min(ar_s, max(ar_d, WIDE_KEEP)) if wide else max(ar_s, min(ar_d, TALL_KEEP))
    fw, fh = (W, _even(W / ar_f)) if wide else (_even(H * ar_f), H)
    if abs(ar_f / ar_d - 1) < 0.05:
        return f"[{inp}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[{out}]"
    if all(media.has_filter(x) for x in ("geq", "alphamerge", "loop")):
        side, axis = (fh, "Y") if wide else (fw, "X")
        soft = max(8, int(side * 0.07))
        return (f"[{inp}]split=2[{out}a][{out}b];"
                f"[{out}a]scale={_even(W / 4)}:{_even(H / 4)}:force_original_aspect_ratio=increase,"
                f"crop={_even(W / 4)}:{_even(H / 4)},boxblur=10:2,scale={W}:{H},eq=brightness=-0.06[{out}bg];"
                f"[{out}b]scale={fw}:{fh}:force_original_aspect_ratio=increase,crop={fw}:{fh},setsar=1,format=yuva420p[{out}fg];"
                f"color=c=black:s={fw}x{fh}:r={FPS},trim=end_frame=1,format=gray,"
                f"geq=lum='255*clip(min({axis}\\,{side - 1}-{axis})/{soft}\\,0\\,1)',loop=loop=-1:size=1:start=0[{out}m];"
                f"[{out}fg][{out}m]alphamerge=shortest=1[{out}fa];"
                f"[{out}bg][{out}fa]overlay=(W-w)/2:(H-h)/2:shortest=1,setsar=1,format=yuv420p[{out}]")
    return (f"[{inp}]split=2[{out}a][{out}b];"
            f"[{out}a]scale={_even(W / 4)}:{_even(H / 4)}:force_original_aspect_ratio=increase,"
            f"crop={_even(W / 4)}:{_even(H / 4)},boxblur=10:2,scale={W}:{H},eq=brightness=-0.06[{out}bg];"
            f"[{out}b]scale={W}:{H}:force_original_aspect_ratio=decrease,setsar=1[{out}fg];"
            f"[{out}bg][{out}fg]overlay=(W-w)/2:(H-h)/2,setsar=1[{out}]")


def grade_filter(brightness) -> str:
    """فیلترِ ffmpeg برای اصلاحِ نور بر پایهٔ روشناییِ برداشت؛ خطا ⇒ رشتهٔ خالی.
    ورودی: brightness؛ خروجی: str.
    """
    try:
        b = float(brightness)
    except (TypeError, ValueError):
        b = 120.0
    shift = max(-0.08, min(0.1, (120.0 - b) / 255.0 * 0.6))
    return f"eq=brightness={shift:.3f}:contrast=1.05:saturation=1.08"


def caption_png(text: str, W: int, H: int, path: Path, *, style: str = "lower") -> Path | None:
    """کپشنِ نما را به PNG (شفاف، متنِ فارسی) می‌نویسد؛ متنِ خالی ⇒ None. (PNG)
    ورودی: text: str، W: int، H: int، path: Path، style: str = «lower»؛ خروجی: Path | None.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: Image.new، ImageDraw.Draw، poster._font، poster._wrap،
    poster._line_h، d.rounded_rectangle.
    """
    text = (text or "").strip()
    if not text:
        return None
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    big = style == "title"
    f = poster._font(int(W * (0.075 if big else 0.052)), True)
    lines = poster._wrap(d, text, f, int(W * 0.84), 2)
    lh = poster._line_h(f)
    block = lh * len(lines)
    pad = int(f.size * 0.55)
    y = int(H * (0.12 if big else 0.72))
    widths = [poster._width(d, ln, f) for ln in lines]
    bw = int(max(widths) + pad * 2)
    d.rounded_rectangle([(W - bw) // 2, y - pad // 2, (W + bw) // 2, y + block + pad // 2], radius=pad,
                        fill=(0, 0, 0, 120 if big else 150))
    for ln in lines:
        poster._text_center(d, y, ln, f, (255, 255, 255), W, (0, 0, 0, 160))
        y += lh
    img.save(path)
    return path


def _caption_tail(dur: float) -> str:
    """عبارتِ fade ِ پایانیِ کپشن بر پایهٔ مدتِ نما.
    ورودی: dur: float؛ خروجی: str.
    """
    out_at = max(0.5, dur - 0.65)
    return (f"[1:v]format=rgba,fade=t=in:st=0.2:d=0.35:alpha=1,fade=t=out:st={out_at:.2f}:d=0.35:alpha=1[cap];"
            f"[g][cap]overlay=0:0:shortest=1,format=yuv420p[out]")


def _encode_args(out: Path) -> list:
    """آرگومان‌های رمزگذاریِ ثابتِ ویدیو (بی‌صدا، FPS، libx264، ...) به‌همراهِ مسیرِ خروجی.
    ورودی: out: Path؛ خروجی: list.
    برمی‌گرداند: ['-an', '-r', str (FPS), '-c:v', 'libx264', '-preset', 'veryfast', '-crf',
    '18', '-pix_fmt', 'yuv420p', out]
    """
    return ["-an", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out]


def segment_video(take: ShootTake, start: float, dur: float, W: int, H: int, work: Path, idx: int, caption: Path | None) -> Path:
    """یک تکه از برداشت را می‌بُرد، به اندازهٔ W×H درمی‌آورد، نور را درست می‌کند و کپشن را می‌چسباند. خروجی: فایلِ همان تکه."""
    out = work / f"seg{idx:02d}.mp4"
    graph = (f"[0:v]fps={FPS},format=yuv420p[src];" + fit_graph(take.width, take.height, W, H, "src", "fit")
             + f";[fit]{grade_filter((take.checks or {}).get('metrics', {}).get('brightness'))},format=yuv420p[g]")
    args = ["-y", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", media.abs_path(take.file)]
    if caption:
        args += ["-loop", "1", "-t", f"{dur:.2f}", "-i", caption]
        graph += ";" + _caption_tail(dur)
    else:
        graph += ";[g]null[out]"
    media.run_ff(args + ["-filter_complex", graph, "-map", "[out]"] + _encode_args(out))
    return out


def segment_still(image_path: Path, dur: float, W: int, H: int, work: Path, idx: int, caption: Path | None,
                  *, zoom: bool = True) -> Path:
    """از یک عکس نمای ثابتِ ویدیویی (با حرکتِ ملایم و کپشن) برای مدتِ dur می‌سازد.
    ورودی: image_path: Path، dur: float، W: int، H: int، work: Path، idx: int، caption: Path |
    None، …؛ خروجی: Path.
    فراخوانی‌ها: media.run_ff، fit_graph، _even، _caption_tail، _encode_args.
    """
    out = work / f"seg{idx:02d}.mp4"
    with Image.open(image_path) as im:
        iw, ih = im.size
    graph = f"[0:v]format=yuv420p[src];" + fit_graph(iw, ih, W, H, "src", "fit")
    if zoom:
        zw, zh = _even(W * 1.08), _even(H * 1.08)
        graph += (f";[fit]scale={zw}:{zh},crop={W}:{H}:x='(in_w-out_w)*t/{dur:.2f}':y='(in_h-out_h)/2',"
                  f"fps={FPS},format=yuv420p[g]")
    else:
        graph += f";[fit]fps={FPS},format=yuv420p[g]"
    args = ["-y", "-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.2f}", "-i", image_path]
    if caption:
        args += ["-loop", "1", "-t", f"{dur:.2f}", "-i", caption]
        graph += ";" + _caption_tail(dur)
    else:
        graph += ";[g]null[out]"
    media.run_ff(args + ["-filter_complex", graph, "-map", "[out]", "-t", f"{dur:.2f}"] + _encode_args(out))
    return out


def join(segments: list[tuple[Path, float]], out: Path, transition: str) -> float:
    """نماها را با گذارِ داده‌شده پشتِ هم می‌چسباند و مدتِ کل را برمی‌گرداند.
    ورودی: segments: list[tuple[Path, float]]، out: Path، transition: str؛ خروجی: float.
    فراخوانی‌ها: media.run_ff، media.has_filter.
    """
    xname = TRANSITIONS.get(transition, "fade")
    if xname and not media.has_filter("xfade"):
        xname = ""
    args = ["-y"]
    for p, _d in segments:
        args += ["-i", p]
    parts = [f"[{i}:v]settb=AVTB,fps={FPS},format=yuv420p,setsar=1[s{i}]" for i in range(len(segments))]
    if len(segments) == 1:
        parts.append("[s0]null[v]")
        total = segments[0][1]
    elif xname:
        prev, offset = "s0", segments[0][1] - XF
        for i in range(1, len(segments)):
            label = "v" if i == len(segments) - 1 else f"x{i}"
            parts.append(f"[{prev}][s{i}]xfade=transition={xname}:duration={XF}:offset={offset:.3f}[{label}]")
            prev = label
            offset += segments[i][1] - XF
        total = sum(d for _p, d in segments) - XF * (len(segments) - 1)
    else:
        parts.append("".join(f"[s{i}]" for i in range(len(segments))) + f"concat=n={len(segments)}:v=1:a=0[v]")
        total = sum(d for _p, d in segments)
    media.run_ff(args + ["-filter_complex", ";".join(parts), "-map", "[v]", "-an", "-r", str(FPS),
                         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                         "-profile:v", "high", "-level", "4.1", "-movflags", "+faststart", out])
    return total


def add_audio(silent: Path, out: Path, total: float, voice_mp3: Path | None) -> Path:
    """صدا (گوینده یا سکوت) را به ویدیوی بی‌صدا اضافه می‌کند.
    ورودی: silent: Path، out: Path، total: float، voice_mp3: Path | None؛ خروجی: Path.
    فراخوانی‌ها: media.run_ff.
    """
    if voice_mp3:
        media.run_ff(["-y", "-i", silent, "-i", voice_mp3, "-filter_complex",
                      "[1:a]adelay=700|700,aresample=48000,aformat=channel_layouts=stereo,apad[a]",
                      "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
                      "-t", f"{total:.2f}", "-movflags", "+faststart", out])
    else:
        media.run_ff(["-y", "-i", silent, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-map", "0:v",
                      "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-t", f"{total:.2f}",
                      "-movflags", "+faststart", out])
    return out


def settle_audio(path: Path) -> dict:
    """بلندیِ صدای فایلِ نهایی را به ‎-14 LUFS می‌رساند (تصویر دست نمی‌خورد)؛ خطا ⇒ فایل همان می‌ماند. ورودی: فایل؛ خروجی: dict ِ گزارش یا {}.

    تبلیغِ واقعیِ اباوان (۱۰/۰۵) با میانگینِ ‎-31 dB کنارِ ریلزهای دیگر تقریباً بی‌صدا بود."""
    from services.editing import audioqc

    try:
        return audioqc.settle_loudness(path, target=LUFS, tp=PEAK) or {}
    except Exception as exc:  # noqa: BLE001 — صدای کم بهتر از تبلیغِ نساخته است
        logger.warning("shoot: loudness not settled for %s: %s", path.name, exc)
        return {}


def with_sound(path: Path) -> None:
    """فیلمِ بی‌صدا یک مسیرِ صدای خالی می‌گیرد (تصویر دست نمی‌خورد)؛ اینستاگرام و بعضی گوشی‌ها فایلِ بی مسیرِ صدا را نمی‌پذیرند."""
    from services.video.ffmpeg import probe_video

    if probe_video(path).get("has_audio"):
        return
    out = path.with_name("sound-" + path.name)
    media.run_ff(["-y", "-i", path, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart", out])
    out.replace(path)


def _trim_window(take_dur: float, want: float) -> tuple[float, float]:
    """پنجرهٔ برش (شروع، مدت) را برای برداشتی به درازای take_dur و مدتِ دلخواه تعیین می‌کند.
    ورودی: take_dur: float، want: float؛ خروجی: tuple[float, float].
    """
    if take_dur <= 0:
        return 0.0, want
    if take_dur >= want + 0.6:
        return min(0.5, take_dur - want), want
    dur = max(MIN_SEG, min(want, take_dur - 0.1))
    return max(0.0, (take_dur - dur) / 2), dur


def music_path(store, asset_id) -> tuple[Path | None, str]:
    """مسیرِ فایلِ موسیقیِ دارایی در کتابخانهٔ صدا؛ برمی‌گرداند (مسیر، یادداشت).
    ورودی: store، asset_id؛ خروجی: tuple[Path | None, str].
    مدل‌ها: AudioAsset؛ فراخوانی‌ها: studio.asset_path.
    """
    if not asset_id:
        return None, ""
    from apps.ai.models import AudioAsset
    from services.audio import studio

    asset = AudioAsset.objects.filter(store=store, pk=asset_id, status=AudioAsset.Status.READY).first()
    if asset is None:
        return None, ""
    return studio.asset_path(asset), asset.title or asset.text[:40]


#: تدوینِ تبلیغ دو هستهٔ سرورِ سایت را می‌گیرد: هم‌زمان یکی. انتظار برای صدای گوینده بیرونِ این نوبت است
_edit_slot = threading.Semaphore(1)


def render_video(output: ShootOutput, user=None, progress=lambda f, m: None) -> dict:
    """ویدیوی تبلیغاتی را می‌سازد: اول صدای گوینده (انتظارِ سرورِ پردازش، بی‌اشغالِ نوبت)، بعد تدوین (هم‌زمان فقط یکی). ورودی/خروجی: مثلِ ``_render_video``."""
    held = []

    def take_slot() -> None:
        """نوبتِ تدوین را می‌گیرد (یک بار)."""
        if not _edit_slot.acquire(blocking=False):
            progress(0.08, "در نوبتِ تدوین")
            _edit_slot.acquire()
        held.append(True)

    try:
        return _render_video(output, user, progress, take_slot)
    finally:
        if held:
            _edit_slot.release()


def _render_video(output: ShootOutput, user, progress, take_slot) -> dict:
    """ویدیوی تبلیغاتی را از برداشت‌های جلسه می‌سازد (نماها، گذار، صدا، موسیقی) و نتیجه را برمی‌گرداند.
    ورودی: output: ShootOutput، user = None، progress = …؛ خروجی: dict.
    اثر: نوشتن در دیتابیس؛ نوشتن/حذفِ فایل یا پوشه؛ خطا: ValueError؛ فراخوانی‌ها:
    media.abs_path، work.mkdir، media.capabilities، progress، poster.compose، card.save.
    """
    from services.video.ffmpeg import probe_duration

    from . import voice

    session = output.session
    plan = session.plan or {}
    opts = output.options or {}
    W, H = SIZES.get(output.aspect, SIZES["9:16"])
    work = media.abs_path(f"{session.dir_rel}/work/o{output.pk}")
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    notes, steps = [], []
    caps = media.capabilities()
    stabilize = bool(opts.get("stabilize", True)) and caps["stabilize"]
    texts = opts.get("texts") or {}
    headline = half_spaces(texts.get("title") or plan.get("ad", {}).get("headline") or session.product.name).strip()
    feats = texts.get("features") if isinstance(texts.get("features"), list) else plan.get("features") or []

    # ── گوینده (اول، تا طولِ کارتِ پایانی را بدانیم)
    voice_mp3, voice_dur, voice_engine = None, 0.0, ""
    vo_text = (opts.get("voiceover_text") or plan.get("ad", {}).get("voiceover") or "").strip()
    if opts.get("voiceover") and vo_text:
        progress(0.05, "ساختِ صدای گوینده")
        try:
            voice_mp3, voice_engine = voice.voiceover(session.store, vo_text[:600], work / "voiceover.mp3")
            voice_dur = probe_duration(voice_mp3)
            steps.append({"step": "گوینده", "where": f"موتورِ گفتارِ سایت ({voice_engine})"})
        except Exception as exc:  # noqa: BLE001
            notes.append(f"گوینده ساخته نشد ({str(exc)[:120]}) ⇐ بی‌گوینده.")
            voice_mp3 = None

    take_slot()
    mpath, mtitle = music_path(session.store, opts.get("music"))
    if opts.get("music") and mpath is None:
        notes.append("موسیقیِ انتخاب‌شده در کتابخانه پیدا نشد ⇐ بی‌موسیقی.")
    final, loud = work / "final.mp4", {}
    job = {"session": session, "plan": plan, "opts": opts, "texts": texts, "headline": headline, "feats": feats, "size": (W, H), "aspect": output.aspect, "work": work,
           "stabilize": stabilize, "voice": (voice_mp3, voice_dur) if voice_mp3 else None, "music": (mpath, mtitle) if mpath else None, "progress": progress}
    chosen = chosen_takes(job, notes)
    if not chosen:
        raise ValueError("هیچ برداشتِ پذیرفته‌ای نیست؛ اول دست‌کم یک نمای ویدیو یا یک عکس بگیرید.")
    try:
        made = _with_director(job, chosen, final)
        total, used = made["seconds"], made["segments"]
        notes += made["notes"]
        steps += [
            {"step": "پیدا کردنِ بهترین ثانیه‌های هر برداشت و برش روی ضربِ آهنگ" if mpath else "پیدا کردنِ بهترین ثانیه‌های هر برداشت و برش", "where": "سرورِ سایت"},
            {"step": "لرزش‌گیریِ نماهایی که دست در آن‌ها لرزیده بود" if made["stabilized"] else "هیچ نمایی لرزش‌گیری نخواست" if stabilize else "لرزش‌گیری خاموش بود", "where": "سرورِ سایت (ffmpeg)"},
            {"step": f"نور و رنگِ هر نما، قابِ {output.aspect} روی خودِ کالا، متن‌ها و کارتِ پایانی", "where": "سرورِ سایت (ffmpeg)"},
        ]
        stabilize = made["stabilized"]
        if mpath:
            steps.append({"step": f"موسیقی «{mtitle}»" + (" که زیرِ حرف کم می‌شود" if voice_mp3 or any(s.get("talk") for s in used) else ""), "where": "سرورِ سایت (ffmpeg)"})
    except Exception as exc:  # noqa: BLE001 — مشتری بی‌فیلم نمی‌ماند: تدوینِ ساده‌ترِ قبلی همان برداشت‌ها را می‌چسباند
        logger.exception("shoot: the director's cut of output %s failed", output.pk)
        notes.append(f"تدوینِ کامل نشد ({str(exc)[:120]}) ⇐ تدوینِ ساده.")
        stabilize = False
        total, used = _simple(job, chosen, final, notes, steps)
    if voice_mp3 is not None or mpath is not None or any(s.get("talk") for s in used):
        loud = settle_audio(final)
    with_sound(final)
    if loud:
        steps.append({"step": "بلندیِ صدا به اندازهٔ شبکه‌های اجتماعی", "where": "سرورِ سایت (ffmpeg)"})

    rel = f"{session.dir_rel}/out/video_{output.aspect.replace(':', 'x')}_v{output.version}_{output.pk}.mp4"
    dest = media.abs_path(rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    final.replace(dest)
    thumb_rel = rel.replace(".mp4", ".jpg")
    media.run_ff(["-y", "-ss", "1", "-i", dest, "-frames:v", "1", "-vf", "scale=540:-2", media.abs_path(thumb_rel)])
    for p in work.iterdir():      # کارگاه پاک می‌شود؛ فقط خروجی می‌ماند
        p.unlink(missing_ok=True)
    try:
        work.rmdir()
    except OSError:
        pass
    return {"file": rel, "thumb": thumb_rel, "stats": {
        "seconds": round(total, 1), "render_seconds": round(time.monotonic() - t0, 1), "segments": used,
        "stabilized": stabilize, "voice_engine": voice_engine, "loudness": loud, "music": mtitle, "notes": notes, "steps": steps,
        "size": dest.stat().st_size}}


def chosen_takes(job: dict, notes: list[str]) -> list[dict]:
    """بهترین برداشتِ هر نمای برنامه، به ترتیب: [{key, title, path, kind, caption, seconds, take, score, row}]؛ وقتی فیلم کم است عکس‌ها هم می‌آیند.

    متنِ نمای اول تیتر است؛ متنِ بقیه ویژگیِ همان نما (ویژگی‌هایی که کاربر در فرم عوض کرد بر متنِ برنامه مقدم است)."""
    session, plan, feats = job["session"], job["plan"], job["feats"]
    own = isinstance(job["texts"].get("features"), list)
    out: list[dict] = []

    def add(shot: dict, take, seconds: float) -> None:
        """یک برداشت را با متنش به فهرست می‌افزاید."""
        k = len(out)
        nth = feats[k - 1] if 0 < k <= len(feats) else ""
        text = job["headline"] if k == 0 else nth if own or take.kind == ShootTake.Kind.PHOTO else shot.get("caption") or ""
        out.append({"key": shot["key"], "title": shot.get("title") or "", "path": media.abs_path(take.file), "kind": take.kind, "caption": spoken_fact(text), "seconds": seconds,
                    "take": take.pk, "score": take.score, "row": take})

    for shot in plan.get("video") or []:
        take = best_take(session, shot["key"])
        if take is None or take.kind != ShootTake.Kind.VIDEO:
            notes.append(f"نمای «{shot.get('title')}» برداشتِ پذیرفته نداشت ⇐ کنار رفت.")
            continue
        add(shot, take, float(shot.get("duration") or 4))
    if len(out) < 3:
        for shot in plan.get("photos") or []:
            take = best_take(session, shot["key"])
            if len(out) < MAX_STILLS and take is not None and take.kind == ShootTake.Kind.PHOTO:
                add(shot, take, STILL_SECONDS)
    return out


def _with_director(job: dict, chosen: list[dict], out: Path) -> dict:
    """فیلم با موتورِ تبلیغِ کارگردان (`cut.make`). طرحِ «film» یعنی کارتِ پایانی روی خودِ فیلم؛ هر طرحِ دیگر همان کارتِ پوستر است."""
    from . import cut

    opts, session = job["opts"], job["session"]
    card = None
    if opts.get("template") in poster.TEMPLATES:
        card = job["work"] / "outro.png"
        _poster_card(job, chosen).save(card)
    return cut.make(session, chosen, out, aspect=job["aspect"], size=job["size"], work=job["work"], texts=job["texts"], headline=job["headline"], transition=opts.get("transition") or "none",
                    stabilize=job["stabilize"], voice=job["voice"], music=job["music"], music_db=max(-30.0, min(-9.0, float(opts.get("music_level_db") or -24) + 6)) if job["voice"] else None,      # the form speaks of the level UNDER a voice; −24 there is the editor's −18
                    logo=poster.store_logo(session.store) if opts.get("logo", True) and card is None else None, card=card, progress=job["progress"])


def _poster_card(job: dict, chosen: list[dict]) -> Image.Image:
    """کارتِ پایانی با همان طرحِ پوستر (نام، قیمت، دعوت به خرید، نشانی، لوگو) روی بهترین عکس، وگرنه روی یک قاب از نمای اول."""
    session, texts, ad = job["session"], job["texts"], job["plan"].get("ad") or {}
    photo = next((best_take(session, s["key"]) for s in job["plan"].get("photos") or [] if (best_take(session, s["key"]) or ShootTake()).kind == ShootTake.Kind.PHOTO), None)
    if photo is not None:
        base = Image.open(media.abs_path(photo.file)).convert("RGB")
    else:
        frame = job["work"] / "outro_src.jpg"
        media.run_ff(["-y", "-ss", "1", "-i", chosen[0]["path"], "-frames:v", "1", frame])
        base = Image.open(frame).convert("RGB")
    template = job["opts"].get("template")
    return poster.compose_any(base, size=job["size"], template=template if template in poster.TEMPLATES else "bold",
                              texts={"title": job["headline"], "features": [], "price": texts.get("price", ad.get("price", "")), "cta": texts.get("cta") or ad.get("cta", ""),
                                     "contact": texts.get("contact", poster.contact_line(session.store))},
                              logo=poster.store_logo(session.store) if job["opts"].get("logo", True) else None, brand=poster.brand_color(session.store), store_name=session.store.name)


def _simple(job: dict, chosen: list[dict], out: Path, notes: list[str], steps: list[dict]) -> tuple[float, list[dict]]:
    """تدوینِ سادهٔ پیش از ۴٫۶۲، فقط برای وقتی که موتورِ تبلیغ خطا داد: چند ثانیه از هر برداشت، متن، گذار و کارتِ پوستر. خروجی: (ثانیه، نماها)."""
    from services.audio import music as music_mod

    (W, H), work, progress, opts = job["size"], job["work"], job["progress"], job["opts"]
    segments: list[tuple[Path, float]] = []
    used = []
    for k, shot in enumerate(chosen):
        take = shot["row"]
        progress(0.5 + 0.2 * k / len(chosen), f"تدوینِ سادهٔ نمای {k + 1} از {len(chosen)}")
        cap = caption_png(shot["caption"], W, H, work / f"cap{k:02d}.png", style="title" if k == 0 else "lower")
        if take.kind == ShootTake.Kind.PHOTO:
            segments.append((segment_still(shot["path"], STILL_SECONDS, W, H, work, k, cap), STILL_SECONDS))
            used.append({"shot": shot["key"], "take": take.pk, "still": True, "seconds": STILL_SECONDS})
            continue
        start, dur = _trim_window(take.duration, shot["seconds"])
        segments.append((segment_video(take, start, dur, W, H, work, k, cap), dur))
        used.append({"shot": shot["key"], "take": take.pk, "start": round(start, 2), "seconds": round(dur, 2), "score": take.score})
    card = work / "outro.png"
    _poster_card(job, chosen).save(card)
    voice = job["voice"]
    est, outro = sum(d for _p, d in segments) - XF * len(segments), 3.0
    if voice and voice[1] + 1.4 > est + outro:
        outro = min(8.0, voice[1] + 1.4 - est)
    segments.append((segment_still(card, outro, W, H, work, len(segments), None, zoom=False), outro))
    silent, sounded = work / "silent.mp4", work / "with_audio.mp4"
    total = join(segments, silent, opts.get("transition") or "fade")
    add_audio(silent, sounded, total, voice[0] if voice else None)
    if job["music"]:
        try:
            music_mod.under_narration(sounded, music_mod.Track(path=job["music"][0], level_db=float(opts.get("music_level_db") or music_mod.MUSIC_DB)), out, duck=bool(voice))
            steps.append({"step": f"موسیقی «{job['music'][1]}»", "where": "سرورِ سایت (ffmpeg)"})
            return total, used
        except Exception as exc:  # noqa: BLE001
            notes.append(f"موسیقی ننشست ({str(exc)[:120]}).")
    sounded.replace(out)
    return total, used


def render_poster(output: ShootOutput, user=None, progress=lambda f, m: None) -> dict:
    """پوستر را از برداشتِ برگزیده می‌سازد و فایل و تامنیلش را ذخیره می‌کند.
    ورودی: output: ShootOutput، user = None، progress = …؛ خروجی: dict.
    اثر: نوشتن در دیتابیس؛ نوشتن/حذفِ فایل یا پوشه؛ خطا: ValueError؛ فراخوانی‌ها: progress،
    convert، poster.compose، media.abs_path، parent.mkdir، img.save.
    """
    session = output.session
    plan = session.plan or {}
    opts = output.options or {}
    W, H = poster.SIZES.get(output.aspect, poster.SIZES["1:1"])
    texts = opts.get("texts") or {}
    take = None
    if opts.get("take"):
        take = session.takes.filter(pk=opts["take"], kind=ShootTake.Kind.PHOTO).first()
    if take is None:
        for shot in plan.get("photos") or []:
            take = best_take(session, shot["key"])
            if take is not None:
                break
    if take is None:
        raise ValueError("هیچ عکسِ پذیرفته‌ای نیست؛ اول دست‌کم یک زاویه عکس بگیرید.")
    t0 = time.monotonic()
    steps = [{"step": "انتخابِ بهترین عکس و اصلاحِ نور و رنگ", "where": "سرورِ سایت (Pillow)"}]
    cutout, note = None, ""
    if opts.get("cutout", True):
        progress(0.2, "حذفِ پس‌زمینه روی سرورِ پردازش (اگر روشن باشد)")
        cutout, note = poster.request_cutout(session, take, user, lambda message: progress(0.2, message))
        steps.append({"step": "حذفِ پس‌زمینه" if cutout is not None else "زمینهٔ محو و رنگی",
                      "where": "سرورِ پردازش (GPU)" if cutout is not None and (take.checks or {}).get("cutout_by") != "upload" else "سرورِ سایت (Pillow)"})
    progress(0.8, "چیدنِ متن و قیمت")
    photo = Image.open(media.abs_path(take.file)).convert("RGB")
    img = poster.compose(
        photo, size=(W, H), template=output.template or "clean", cutout=cutout,
        texts={"title": half_spaces(texts.get("title") or plan.get("ad", {}).get("headline") or session.product.name),
               "features": texts.get("features") if isinstance(texts.get("features"), list)
               else plan.get("features") or [],
               "price": texts.get("price", plan.get("ad", {}).get("price", "")),
               "old_price": texts.get("old_price", ""),
               "cta": texts.get("cta") or plan.get("ad", {}).get("cta", ""),
               "contact": texts.get("contact", poster.contact_line(session.store))},
        logo=poster.store_logo(session.store) if opts.get("logo", True) else None,
        brand=poster.brand_color(session.store), store_name=session.store.name)
    steps.append({"step": "طرحِ «" + poster.TEMPLATES.get(output.template, output.template) + "» با متن، قیمت، لوگو",
                  "where": "سرورِ سایت (Pillow)"})
    rel = f"{session.dir_rel}/out/poster_{output.aspect.replace(':', 'x')}_v{output.version}_{output.pk}.jpg"
    dest = media.abs_path(rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "JPEG", quality=92, optimize=True)
    thumb = img.copy()
    thumb.thumbnail((480, 480))
    thumb_rel = rel.replace(".jpg", "_t.jpg")
    thumb.save(media.abs_path(thumb_rel), "JPEG", quality=82)
    return {"file": rel, "thumb": thumb_rel, "stats": {
        "take": take.pk, "shot": take.shot, "cutout": cutout is not None, "notes": [note] if note else [],
        "steps": steps, "render_seconds": round(time.monotonic() - t0, 1), "size": dest.stat().st_size}}
