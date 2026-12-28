"""لب‌خوانی: آدمِ داخلِ ویدیو جملهٔ گوینده را با دهانِ خودش می‌گوید؛ فقط برای صحنه‌های «گوینده در تصویر» (`VideoScene.speaker_on_camera`).

دو راه، به ترتیب:
1. **کارِ گره** `lipsync.video` ‏(`processing/lipsync_jobs.py`، از ۱۴۰۵/۱۰/۰۷): LatentSync 1.5 روی کارتِ ۱۲ گیگ، همهٔ صحنه‌ها با یک بار بار شدنِ مدل. وقتی
   گره‌ای `caps.lipsync_ready` بدهد همین راه می‌رود (`_on_node`).
2. **گرافِ ComfyUI** (`latentsync_v1`، نودِ سفارشیِ LatentSyncWrapper): راهِ قدیمی برای نصبِ محلی با کارتِ ۱۸ گیگ به بالا (`sync_segment`). تا نسخهٔ ۴.۵۶ فقط همین
   بود، مدلش (1.6) روی کارتِ هیچ سرورِ ما جا نمی‌شد و لب‌خوانی هیچ‌وقت اجرا نشد.

سه چیزی که درست نشستنِ نتیجه را تعیین می‌کند:
* **نرخِ قاب.** مدل با ۲۵ قاب در ثانیه آموزش دیده؛ تکهٔ ۱۶ قابیِ Wan به ۲۵ می‌رود (زمان‌بندی همان) و نتیجه به نرخ و طولِ خودِ تکه برمی‌گردد تا چسباندنِ
  بی‌رمزگذاری و زمانِ صحنه‌های بعدی به هم نخورد.
* **طول.** روایت از پیش اندازهٔ تکه شده (narration.narrate_scene).
* **شکست فقط مالِ همان صحنه است.** بی گره، بی صورت یا با خطا، تصویرِ اولِ همان صحنه می‌ماند و گزارش می‌گوید چرا؛ `apply` هرگز خطا بیرون نمی‌دهد.

که صدا می‌زند: `apps/content/tasks.py` (پیش از صداگذاری). InstAI هنوز صحنهٔ «گویندهٔ واقعی» ندارد؛ وقتی آمد همین کارِ گره را صدا می‌زند.
"""
from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)

WORKFLOW = "latentsync"
NODE = "LatentSyncNode"
#: The frame rate LatentSync treats its input as (see the node's source:
#: it writes its frames with fps=25).
MODEL_FPS = 25


class LipSyncError(Exception):
    """خطای لب‌خوانی."""

    pass


def _conf(name: str, default):
    """مقدارِ تنظیمِ لب‌خوانی از `UPMARKET_AI`."""
    return settings.UPMARKET_AI.get(name, default)


def enabled() -> bool:
    """آیا لب‌خوانی روشن است؟ (`LIPSYNC_ENABLED`، پیش‌فرض بله)"""
    return bool(_conf("LIPSYNC_ENABLED", True))


def node_available(client) -> tuple[bool, str]:
    """Is the LatentSync node loaded in this ComfyUI? (ok, reason when not)."""
    try:
        client._ensure_up()
    except Exception as exc:  # noqa: BLE001
        return False, f"ComfyUI در دسترس نیست: {exc}"[:200]
    present = client.has_node(NODE)
    if present is None:
        # گرهٔ راه‌دور فهرستِ نودهایش را نفرستاده — نمی‌توان مطمئن بود؛ خودِ کار اگر نود نباشد خطا می‌دهد
        return True, ""
    if not present:
        return False, (
            "مدلِ لب‌خوانی هنوز روی سیستمِ پردازش نصب نیست؛ دهان با صدا هماهنگ نشد"
        )
    return True, ""


KIND = "lipsync.video"
#: بیشترین صحنه در یک کار، و بیشترین ماندن در صف پیش از کنار گذاشتن (ویدیو برای لب‌خوانی ساعت‌ها معطل نمی‌ماند)
MAX_PAIRS, QUEUE_S = 12, 1800


def ready_node() -> bool:
    """آیا گرهِ آنلاینی هست که مدلِ لب‌خوانی رویش آماده باشد؟"""
    from apps.compute import services as compute

    try:
        return any(compute.caps_of(n).get("lipsync_ready") and KIND in (compute.caps_of(n).get("kinds") or []) for n in compute.online_nodes())
    except Exception:  # noqa: BLE001 - نبودِ گره ویدیو را نمی‌شکند
        logger.debug("lipsync: node list not readable", exc_info=True)
        return False


def _on_node(rows: list, work_dir, *, store=None) -> tuple[dict, list[dict]]:
    """همهٔ صحنه‌ها در یک کارِ گره. rows: ‏[(شمارهٔ صحنه، ویدیو، صدا)]. خروجی مثلِ `apply`."""
    from apps.compute import services as compute
    from services.video.ffmpeg import FFMPEG, _run, probe_video

    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    synced, report = {}, []
    for at in range(0, len(rows), MAX_PAIRS):
        part, files, pairs, info = rows[at:at + MAX_PAIRS], {}, [], []
        for index, video, voice in part:
            source = probe_video(video)
            info.append((float(source.get("fps") or 16.0), float(source.get("duration") or 0.0)))
            names = (f"scene{index}.mp4", f"scene{index}.wav")
            files[names[0]] = str(_to_rate(Path(video), work / f"scene{index}_in25.mp4", MODEL_FPS))
            _run([FFMPEG, "-y", "-i", str(voice), "-ac", "1", "-ar", "16000", str(work / names[1])])
            files[names[1]] = str(work / names[1])
            pairs.append(list(names))
        try:
            seconds = sum(d for _f, d in info)
            row = compute.enqueue(KIND, {"pairs": pairs, "steps": int(_conf("LIPSYNC_STEPS", 20)),
                                         "guidance": float(_conf("LIPSYNC_LIPS_EXPRESSION", 1.5))}, files, store=store, origin="lipsync",
                                  timeout_s=int(600 + 40 * seconds))
            row = compute.wait(row, row.timeout_s, queue_s=QUEUE_S, park_after_s=60)
            scenes = ((row.result or {}).get("meta") or {}).get("scenes") or []
        except Exception as exc:  # noqa: BLE001 - تصویرِ اول می‌ماند
            logger.warning("Lip-sync job failed: %s", exc)
            report += [{"scene": i, "status": "failed", "note": f"لب‌خوانی انجام نشد و تصویر اصلی ماند: {exc}"[:300]} for i, _v, _a in part]
            continue
        for (index, _video, _voice), (fps, duration), got in zip(part, info, scenes + [{}] * len(part)):
            if got.get("file"):
                try:
                    synced[index] = _to_rate(Path(compute.output_path(row, got["file"])), work / f"scene{index}_synced.mp4", fps, duration or None)
                    report.append({"scene": index, "status": "done", "note": "لب‌ها با نریشن هماهنگ شد"})
                    continue
                except Exception as exc:  # noqa: BLE001
                    got = {"error": str(exc)}
            if got.get("error"):
                logger.warning("Lip-sync failed for scene %s: %s", index, got["error"])
            note = "لب‌خوانی انجام نشد و تصویر اصلی ماند" if got.get("error") else "در این صحنه صورتی که لبش دیده شود پیدا نشد؛ تصویر اصلی ماند"
            report.append({"scene": index, "status": "failed" if got.get("error") else "skipped", "note": note})
    return synced, report


def _to_rate(source: Path, out: Path, fps: float, duration: float | None = None) -> Path:
    """ویدیو را با `ffmpeg` به fps (و مدتِ) داده‌شده می‌برد تا با مدل هم‌خوان شود."""
    from services.video.ffmpeg import FFMPEG, _run

    chain = f"fps={fps}"
    if duration:
        chain += f",tpad=stop_mode=clone:stop_duration={duration:.3f}"
    command = [FFMPEG, "-y", "-i", str(source), "-an", "-vf", chain]
    if duration:
        command += ["-t", f"{duration:.3f}"]
    command += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium", str(out)]
    _run(command)
    return out


def sync_segment(client, segment_video, narration_audio, work_dir, *, label: str, seed: int = 1247) -> Path:
    """One segment with its mouth redrawn to `narration_audio`. Raises LipSyncError."""
    from services.comfyui.workflows import load_workflow, patch_workflow
    from services.video.ffmpeg import FFMPEG, _run, probe_video

    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    source = probe_video(segment_video)
    fps = float(source.get("fps") or 16.0)
    duration = float(source.get("duration") or 0.0)

    at_model_rate = _to_rate(Path(segment_video), work / f"{label}_in25.mp4", MODEL_FPS)
    speech = work / f"{label}_voice.wav"
    _run([FFMPEG, "-y", "-i", str(narration_audio), "-ac", "1", "-ar", "16000", str(speech)])

    try:
        video_name = client.upload_image(at_model_rate)
        audio_name = client.upload_image(speech)
        graph, manifest = load_workflow(WORKFLOW, "v1")
        workflow = patch_workflow(
            graph, manifest,
            video=video_name, audio=audio_name, seed=seed, fps=MODEL_FPS,
            lips_expression=float(_conf("LIPSYNC_LIPS_EXPRESSION", 1.5)),
            inference_steps=int(_conf("LIPSYNC_STEPS", 20)),
            filename_prefix=f"upmarket/lipsync/segment_{label}",
        )
        synced = client.generate(workflow, work, filename=f"{label}_synced25.mp4")
    except Exception as exc:  # noqa: BLE001 — every ComfyUI failure is one scene's failure
        raise LipSyncError(str(exc)[:300]) from exc

    # The segment's exact length is not optional: the picture is re-assembled
    # from segments, and a synced scene one frame short would pull every later
    # scene — its narration, its effects — out of step with its sound.
    got = float(probe_video(synced).get("duration") or 0.0)
    if duration and got < duration * 0.9:
        raise LipSyncError(
            f"خروجی لب‌خوانی کوتاه‌تر از صحنه است ({got:.2f} از {duration:.2f} ثانیه)"
        )
    # Back to the segment's own rate, padded or cut to its exact length (the
    # last frame held for a few milliseconds at most), silent — the narration
    # is mixed in once, for the whole video, as before.
    return _to_rate(Path(synced), work / f"{label}_synced.mp4", fps, duration or None)


def apply(scenes, segment_paths: dict, narration_paths: dict, work_dir, *, store=None) -> tuple[dict, list[dict]]:
    """Lip-sync every scene marked `speaker_on_camera`.

    `segment_paths` and `narration_paths` map scene index → local file.
    Returns ({index: synced video}, report rows). Never raises.
    """
    wanted = [s for s in scenes if getattr(s, "speaker_on_camera", False)]
    report: list[dict] = []
    if not wanted:
        return {}, report
    if not enabled():
        return {}, [{"scene": s.index, "status": "off", "note": "لب‌خوانی در تنظیمات خاموش است"}
                    for s in wanted]

    if ready_node():
        rows = []
        for s in wanted:
            segment, voice = segment_paths.get(s.index), narration_paths.get(s.index)
            if segment is None or voice is None or not (getattr(s, "narration", "") or "").strip():
                report.append({"scene": s.index, "status": "skipped", "note": "این صحنه ویدیو یا نریشن ندارد"})
            else:
                rows.append((s.index, segment, voice))
        try:
            synced, more = _on_node(rows, work_dir, store=store)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Lip-sync could not start: %s", exc)
            synced, more = {}, [{"scene": i, "status": "failed", "note": "لب‌خوانی انجام نشد و تصویر اصلی ماند"} for i, _v, _a in rows]
        return synced, report + more

    from services import gpu
    from services.comfyui.client import ComfyUIClient

    client = ComfyUIClient()
    ok, why = node_available(client)
    if not ok:
        return {}, [{"scene": s.index, "status": "unavailable", "note": why} for s in wanted]

    try:
        gpu.before_comfyui_work()
    except Exception:  # noqa: BLE001 — freeing VRAM is best effort
        pass

    synced: dict = {}
    for scene in wanted:
        segment = segment_paths.get(scene.index)
        voice = narration_paths.get(scene.index)
        if segment is None or voice is None or not (getattr(scene, "narration", "") or "").strip():
            report.append({"scene": scene.index, "status": "skipped",
                           "note": "این صحنه ویدیو یا نریشن ندارد"})
            continue
        try:
            synced[scene.index] = sync_segment(
                client, segment, voice, work_dir, label=f"scene{scene.index}",
            )
            report.append({"scene": scene.index, "status": "done", "note": "لب‌ها با نریشن هماهنگ شد"})
        except (LipSyncError, Exception) as exc:  # noqa: BLE001
            logger.warning("Lip-sync failed for scene %s: %s", scene.index, exc)
            report.append({"scene": scene.index, "status": "failed",
                           "note": f"لب‌خوانی انجام نشد و تصویر اصلی ماند: {exc}"[:300]})
    return synced, report
