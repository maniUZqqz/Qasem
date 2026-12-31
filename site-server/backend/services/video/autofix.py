"""«خرابیِ ویدیوی ساخته‌شده را خودش پیدا کن و خودش درست کن»: دستِ خطِ تولید برای نگهبانِ همهٔ فریم‌ها.

چه می‌کند: کلیپ را به کارِ ``vguard.scan`` روی سرورِ پردازش می‌دهد، با ``guard_core`` بازه‌های خراب را می‌سازد و بسته به
جای خرابی سر/ته را می‌برد، وسط را با موتورِ «بازسازیِ تکه» (services/video/regen) دوباره می‌سازد، کلِ نما را از نو می‌سازد یا
حرکتِ دوربین روی همان عکس می‌گذارد؛ نسخهٔ تازه با همان نگهبان‌ها سنجیده می‌شود و فقط اگر بهتر بود می‌ماند.
ورودی: فایلِ کلیپ و زمینهٔ کار (run). خروجی: (فایلِ نهایی، سابقه برای ``segment.metadata["autofix"]``).
که صدا می‌زند: ``apps/content/tasks.py`` (generate_video_task).

قول‌ها: اگر نودِ توانا نیست یا سنجش شکست خورد، ``(همان فایل، None)`` برمی‌گردد و خط مثلِ قبل ادامه می‌دهد؛ هزینه محدود است
(حداکثر ``guard_core.MAX_REBUILDS`` ساختِ دوباره برای هر نما)؛ کارِ لغوشده لغو می‌ماند؛ هیچ‌وقت خطا به بالا نمی‌رود.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import time
from pathlib import Path

from django.conf import settings

from . import guard_core as core
from services.comfyui import steady

from .ffmpeg import FFMPEG, VIDEO_DELIVERY, _run, probe_video

logger = logging.getLogger(__name__)

KIND = "vguard.scan"
AXIS_NAME = "تعمیرِ خودکار"
SCAN_TIMEOUT_S = 600
#: بیشترین ماندن در صفِ نود برای یک سنجش. ۴ دقیقه بود و در صفِ شلوغ کلیپ بی سنجش به مشتری می‌رسید؛ ساختِ خودِ کلیپ ده دقیقه است.
SCAN_QUEUE_S = 1200
#: سنجش کوتاه است و مدلِ بزرگی بار نمی‌کند: پیش از صدا (۶۰) و تصویر (۱۰۰). ساختِ دوبارهٔ تکه سنگین است و پشتِ صدا می‌ماند.
SCAN_PRIORITY = 55
PRIORITY = 90
MARK_FA = "نشانِ یک برند که مدل از خودش روی لباس کشیده بود پاک شد."


class Cancelled(Exception):
    """کاربر کارِ ساختِ ویدیو را لغو کرده است."""


def enabled() -> bool:
    """کلیدِ تنظیمات ``UPMARKET_AI["VIDEO_AUTOFIX"]`` (پیش‌فرض روشن)."""
    return bool(settings.UPMARKET_AI.get("VIDEO_AUTOFIX", True))


def acting_kinds():
    """نوع‌هایی که اجازهٔ تعمیر دارند؛ ``UPMARKET_AI["VIDEO_AUTOFIX_KINDS"]`` یا پیش‌فرضِ سنجیده‌شده."""
    custom = settings.UPMARKET_AI.get("VIDEO_AUTOFIX_KINDS")
    return core.ACTING_KINDS if custom is None else frozenset(custom)


def available() -> bool:
    """آیا همین الان نودی آنلاین است که این کار را بلد و آماده است؟"""
    from apps.compute import services as compute

    try:
        for node in compute.online_nodes():
            caps = compute.caps_of(node)
            if caps.get("vguard_ready") and KIND in (caps.get("kinds") or []):
                return True
    except Exception:  # noqa: BLE001 - نبودِ نود هرگز ساختِ ویدیو را نمی‌شکند
        logger.debug("autofix: node list not readable", exc_info=True)
    return False


def _wait(job_row, *, job, queue_s: float):
    """تا پایانِ یک کارِ نود صبر می‌کند؛ اگر کاربر کار را لغو کرد همان‌جا لغوش می‌کند."""
    from apps.compute import services as compute

    since = time.monotonic()

    def tick(row):
        """هر دورِ انتظار: لغوِ کاربر؟ بیش از اندازه در صف مانده؟"""
        if job is not None and job.cancel_pending():
            compute.cancel(job_row, "کارِ ساختِ ویدیو لغو شد.")
            raise Cancelled()
        # مهلتِ کلیِ compute.wait بسیار بلندتر از queue_s است؛ نگهبان خط را برای نودِ شلوغ معطل نمی‌کند
        if row.state == row.State.QUEUED and time.monotonic() - since > queue_s:
            compute.cancel(job_row, "سرورِ پردازش شلوغ است؛ تعمیرِ خودکار منتظر نماند.")
            raise TimeoutError("queued for too long")

    return compute.wait(job_row, job_row.timeout_s, on_tick=tick, queue_s=queue_s, park_after_s=60)


def inspect(video_path, *, job=None, store=None, allow_people: bool = True, hold: bool = False, own=None) -> dict | None:
    """گزارشِ نگهبان برای یک کلیپ (guard_core.analyze)؛ None یعنی «نشد بسنجیم».

    اگر مدل روی لباس نشانِ یک برند کشیده باشد، نود همان کلیپ را بی نشان هم می‌فرستد و **جای همان فایل می‌نشیند**؛ شمارش در ``report["marks"]``.
    ``own``: عکسِ کالای مشتری؛ اگر خودش آن نشان را دارد، نود چیزی پاک نمی‌کند (processing/brandmark.py)."""
    from apps.compute import services as compute

    name = "clip" + (Path(video_path).suffix.lower() or ".mp4")
    try:
        files, payload = {name: str(video_path)}, {"videos": [name], "unbrand": True}
        if own and Path(own).is_file():
            payload["own"] = "own" + (Path(own).suffix.lower() or ".png")
            files[payload["own"]] = str(own)
        row = compute.enqueue(KIND, payload, files, store=store, origin="autofix",
                              priority=SCAN_PRIORITY, timeout_s=SCAN_TIMEOUT_S, reuse_job_ref=steady.job())
        row = _wait(row, job=job, queue_s=SCAN_QUEUE_S)
        data = json.loads(compute.output_path(row, "observations_0.json").read_text(encoding="utf-8"))
        report = core.analyze(data, allow_people=allow_people, acting=acting_kinds(), hold=hold)
        report["marks"] = _take_clean(data, compute.output_path(row, "clean_0.mp4"), Path(video_path))
        return report
    except Cancelled:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("autofix: clip not inspected (%s): %s", type(exc).__name__, exc)
        return None


def _take_clean(data: dict, cleaned, video: Path) -> int:
    """کلیپِ بی‌نشانِ نود را جای همان فایل می‌گذارد ⇒ شمارِ نشان‌های پاک‌شده (۰: نشانی نبود یا نشد)."""
    marks = data.get("marks") or {}
    if not marks.get("cleaned") or not cleaned or not Path(cleaned).is_file():
        return 0
    fresh = video.with_name(video.stem + ".clean" + video.suffix)
    shutil.copyfile(cleaned, fresh)
    os.replace(fresh, video)
    return int(marks.get("count") or 1)


def trim(video_path, keep, out_path) -> Path:
    """فقط فریم‌های keep=(اول، آخر) می‌ماند (فریم‌دقیق، با رمزگذاریِ تحویل)."""
    first, last = int(keep[0]), int(keep[1])
    fps = probe_video(video_path)["fps"]
    _run([FFMPEG, "-y", "-i", str(video_path), "-an",
          "-vf", f"trim=start_frame={first}:end_frame={last + 1},setpts=N/({fps}*TB)", "-r", str(fps),
          *VIDEO_DELIVERY, str(out_path)])
    return Path(out_path)


def rebuild_window(video_path, start: int, end: int, work: Path, *, prompt: str, seed: int, store=None, job=None,
                   tag: str = "autofix") -> Path:
    """فریم‌های start…end را از روی دو فریمِ سالمِ دو طرف دوباره می‌سازد (Wan 2.2 FLF، همان موتورِ «بازسازیِ تکه»)."""
    from apps.compute import services as compute
    from apps.regen.services import _models_on_nodes
    from services.comfyui.remote import node_name

    from .regen import assemble as asm
    from .regen import media, stitch
    from .regen import plan as planmod

    work = Path(work)
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    info = media.probe(video_path)
    plan = planmod.make_plan(info, start, end, engine="wan22_flf", quality="480p")
    s_names, e_names, files = stitch.model_inputs(plan, info, video_path, work / "inputs", f"{tag}_{seed % 100000}")
    graph = planmod.build_graph(plan, prompt=prompt, negative=planmod.NEGATIVE, seed=seed, start_names=s_names,
                                end_names=e_names, prefix=f"nmregen/{tag}", models=_models_on_nodes())
    timeout = int(900 + 1.5 * planmod.ENGINES["wan22_flf"]["sec_per_frame"][plan["quality"]] * plan["frames_total"] * 3)
    row = compute.enqueue("comfy.graph", {"graph": graph, "uploads": sorted(files)}, files, store=store, origin="regen",
                          node=node_name(getattr(settings, "COMFYUI_BASE_URL", "agent://any")), timeout_s=timeout,
                          require_online=False, priority=PRIORITY, reuse_job_ref=steady.job())
    row = _wait(row, job=job, queue_s=900)
    by_chunk: dict = {}
    for path in (compute.job_root(row) / "outputs").glob("*.png"):
        found = re.match(r"c(\d+)_\d+_?\.png$", path.name)
        if found:
            by_chunk.setdefault(int(found.group(1)), []).append(path)
    frames = stitch.GenFrames(stitch.gen_index_files(plan, by_chunk), plan)
    piece = work / "piece.mkv"
    stitch.build_piece(plan, frames, info, video_path, piece, seed=seed)
    out = work / ("rebuilt" + asm.container_for(info))
    asm.assemble(video_path, info, piece, plan["start"], plan["end"], out, work)
    return out


def still_clip(image_path, out_path, *, width: int, height: int, fps: float, seconds: float, zoom: float = 0.08) -> Path:
    """ساده‌ترین حرکتِ دوربین روی عکس با ffmpeg: نزدیک شدنِ نرم (بی هوش مصنوعی، پس هیچ‌چیز خراب نمی‌شود)."""
    frames = max(2, int(round(seconds * fps)) + 1)
    chain = (f"scale={width * 4}:{height * 4}:force_original_aspect_ratio=increase,crop={width * 4}:{height * 4},"
             f"zoompan=z='1+{zoom}*on/{frames - 1}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={frames}:s={width}x{height}:fps={fps}")
    _run([FFMPEG, "-y", "-i", str(image_path), "-vf", chain, "-frames:v", str(frames), *VIDEO_DELIVERY, str(out_path)])
    return Path(out_path)


def photo_move(image_path, out_path, *, width: int, height: int, fps: float, seconds: float, store=None, job=None, breath: float = 0.0,
               queue_s: float = SCAN_QUEUE_S) -> Path:
    """حرکتِ دوربینِ ۲٫۵بعدیِ موجود (``multiangle.move`` روی نود)؛ نبودِ نود ⇒ ``still_clip``. ``breath``: بلندیِ نفسِ آدمِ خواب (``framing.BREATH``)؛ ``queue_s``: چقدر در صف بماند."""
    from apps.compute import services as compute

    try:
        ready = any((compute.caps_of(n).get("multiangle_ready") or {}).get("move") for n in compute.online_nodes())
        if not ready:
            raise RuntimeError("no node for multiangle.move")
        name = "still" + (Path(image_path).suffix.lower() or ".png")
        row = compute.enqueue("multiangle.move", {"input": name, "move": "dolly_in", "amount": 0.35, "duration": seconds,
                                                  "fps": fps, "format": "source", **({"breath": breath} if breath else {})}, {name: str(image_path)},
                              store=store, origin="autofix", priority=PRIORITY, timeout_s=900, reuse_job_ref=steady.job())
        row = _wait(row, job=job, queue_s=queue_s)
        _run([FFMPEG, "-y", "-i", str(compute.output_path(row, "move.mp4")), "-an", "-vf",
              f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}",
              *VIDEO_DELIVERY, str(out_path)])
        return Path(out_path)
    except Cancelled:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.info("autofix: simple zoom instead of the 2.5D move: %s", exc)
        return still_clip(image_path, out_path, width=width, height=height, fps=fps, seconds=seconds)


def line_fa(record: dict) -> str:
    """یک جملهٔ کوتاهِ فارسی برای پنل: چه پیدا شد و چه شد. خالی ⇒ چیزی برای گفتن نیست."""
    marks = MARK_FA if record.get("marks") else ""
    acting = [w for w in record.get("found") or [] if w.get("acting")]
    if not acting:
        return marks
    first = max(acting, key=lambda w: w["severity"])
    done = [s for s in record.get("steps") or [] if s.get("kept")]
    what = {core.TRIM: "آن تکه بریده شد", core.REBUILD: "همان تکه دوباره ساخته شد", core.REGENERATE: "نما از نو ساخته شد",
            core.FALLBACK: "به‌جای آن، حرکتِ دوربین روی عکس گذاشته شد"}
    outcome = what.get(done[-1]["action"]) if done else "تعمیرِ خودکار بهترش نکرد؛ خودتان ببینید"
    if done and record.get("left"):
        outcome += "؛ هنوز کمی ایراد دارد، نگاهی بینداز"
    return f"{first['why_fa']}؛ {outcome}. {marks}".strip()


def run(video_path, *, work_dir, job=None, store=None, allow_people: bool = True, need_seconds: float = 0.0,
        anchor_path=None, prompt: str = "", rerender=None, lock=None, tag: str = "shot", hold: bool = False, own=None):
    """کلِ چرخه برای یک نما ⇒ (مسیرِ نهایی، سابقه | None).

    ``rerender(n)``: ساختِ دوبارهٔ کلِ نما (مسیرِ فایل می‌دهد)؛ ``lock``: صحنهٔ «کالای واقعی روی قاب» (product_lock) که وسطش
    هرگز با مدل وصله نمی‌شود (مدل کالا را عوض می‌کرد)؛ ``hold``: حرکتِ «نگه دارید» که باید تا آخر بماند؛ ``own``: عکسِ کالای مشتری (نشانی که خودش دارد پاک نمی‌شود)؛ ``need_seconds``: کوتاه‌ترین نمایی که گفتارِ صحنه لازم دارد.
    """
    source = Path(video_path)
    if not enabled():
        return source, None
    try:
        if not available():
            return source, None
        return _cycle(source, Path(work_dir), job=job, store=store, allow_people=allow_people, need_seconds=need_seconds,
                      anchor_path=anchor_path, prompt=prompt, rerender=rerender, lock=lock, tag=tag, hold=hold, own=own)
    except Cancelled:
        return source, {"cancelled": True, "found": [], "steps": []}
    except Exception:  # noqa: BLE001 - نگهبان هرگز ساختِ ویدیو را نمی‌شکند
        logger.exception("autofix failed for %s", source)
        return source, None


def _cycle(source, work_dir, *, job, store, allow_people, need_seconds, anchor_path, prompt, rerender, lock, tag, hold=False, own=None):
    """حلقهٔ «بسنج ⇐ کاری بکن ⇐ دوباره بسنج» (بدنهٔ run)."""
    report = inspect(source, job=job, store=store, allow_people=allow_people, hold=hold, own=own)
    if report is None:
        return source, None
    record = {"version": core.VERSION, "found": report["windows"], "bad_share": report["bad_share"], "steps": [],
              "changed": False}
    best, tries, attempts = source, 0, 0
    out_dir = work_dir / "autofix" / tag
    while True:
        if job is not None and job.cancel_pending():
            record["cancelled"] = True
            break
        plan = core.plan_repair(report, need_seconds=need_seconds, rebuilds=tries)
        if plan.action == core.ACCEPT:
            break
        action = core.REGENERATE if (plan.action == core.REBUILD and lock is not None) else plan.action
        step = {"action": action, "start": plan.start, "end": plan.end, "reason": plan.reason_fa, "kept": False}
        record["steps"].append(step)
        out_dir.mkdir(parents=True, exist_ok=True)
        attempts += 1
        candidate = out_dir / f"{source.stem}_auto{attempts}.mp4"
        try:
            if action == core.TRIM:
                candidate = trim(best, plan.keep, candidate)
            elif action == core.REBUILD:
                tries += 1
                made = rebuild_window(best, plan.start, plan.end, out_dir / f"w{tries}", prompt=prompt,
                                      seed=steady.seed("autofix", tag, tries, source.name), store=store, job=job, tag=f"af_{tag}_{tries}")
                shutil.move(str(made), str(candidate))
                shutil.rmtree(out_dir / f"w{tries}", ignore_errors=True)
            elif action == core.REGENERATE:
                tries += 1
                if rerender is None:
                    step["error"] = "این نما را از اینجا نمی‌شود دوباره ساخت"
                    continue
                candidate = Path(rerender(tries))
            else:                                                        # FALLBACK
                candidate = _fallback(best, candidate, anchor_path, lock=lock, store=store, job=job, tag=tag)
                if candidate is None:
                    step["error"] = "عکسِ این نما در دست نیست"
                    break
        except Cancelled:
            record["cancelled"] = True
            break
        except Exception as exc:  # noqa: BLE001 - یک تلاشِ ناموفق هم از سقف کم می‌کند
            logger.warning("autofix %s failed: %s", action, exc)
            step["error"] = str(exc)[:300]
            if action in (core.TRIM, core.FALLBACK):
                break
            continue
        after = inspect(candidate, job=job, store=store, allow_people=allow_people, hold=hold, own=own)
        if after is None:
            step["error"] = "نسخهٔ تازه سنجیده نشد"
            break
        step["score"] = [round(core.score(report), 3), round(core.score(after), 3)]
        # بریدن خودش بازه‌ای از فریم‌های همان کلیپ است؛ بازسازی و ساختِ دوباره فقط اگر واقعاً بهتر بودند می‌مانند
        if action == core.FALLBACK or core.better(after, report):
            best, report, step["kept"] = candidate, after, True
            record["changed"] = True
        if action in (core.TRIM, core.FALLBACK):
            break
    record["left"] = [w for w in report["windows"] if w.get("acting")]
    record["rebuilds"], record["marks"] = tries, report.get("marks") or 0
    record["line_fa"] = line_fa(record)
    return best, record


def _fallback(best, out_path, anchor_path, *, lock, store, job, tag):
    """حرکتِ دوربین روی عکسِ همین نما؛ در صحنهٔ «کالای واقعی» کالا دوباره روی قابِ ثابت نشانده می‌شود."""
    if anchor_path is None or not Path(anchor_path).is_file():
        return None
    shape = probe_video(best)
    seconds = max(core.MIN_SHOT, float(shape.get("duration") or 5.0))
    if lock is None:
        return photo_move(anchor_path, out_path, width=shape["width"], height=shape["height"], fps=shape["fps"],
                          seconds=seconds, store=store, job=job)
    from . import product_lock

    still = still_clip(anchor_path, Path(out_path).with_name("plate_still.mp4"), width=shape["width"],
                       height=shape["height"], fps=shape["fps"], seconds=seconds, zoom=0.0)
    product_lock.compose(still, lock, out_path, index=1, frames_wanted=int(round(seconds * shape["fps"])) + 1)
    return Path(out_path)


def attach(qc_dict: dict, record: dict | None) -> dict:
    """جملهٔ «تعمیرِ خودکار» را کنارِ محورهای QC می‌گذارد تا همان‌جا که پنل نتیجه را نشان می‌دهد دیده شود."""
    line = (record or {}).get("line_fa")
    if not line or not qc_dict:
        return qc_dict
    axes = [a for a in qc_dict.get("axes") or [] if a.get("name") != AXIS_NAME]
    return {**qc_dict, "axes": [*axes, {"name": AXIS_NAME, "score": 100.0, "note": line}]}
