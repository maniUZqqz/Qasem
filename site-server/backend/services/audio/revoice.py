"""«همین حرف، با صدای دیگر» — نیمهٔ سایت.

۱) `hear(asset)`: ضبطِ فروشگاه (یا صدای یک فیلم) روی سرورِ پردازش به متنِ زمان‌دار تبدیل می‌شود (`params["said"]`).
   بعد املای هم‌آواها درست می‌شود (`mend`، کارِ پس‌زمینه)، چون همان متن با صدای تازه خوانده می‌شود.
۲) کاربر جمله‌ها را می‌بیند و اگر واژه‌ای غلط شنیده شده بود درستش می‌کند.
۳) `create(...)`: هر جمله یک کارِ گفتارِ جدا می‌شود (با همان گوش و همان تلفظِ صفحهٔ «گفتار») و وقتی همه آماده شد،
   `sync_parts` آن‌ها را سرِ زمان‌های خودِ ضبط می‌چیند. نتیجه یک صدای معمولیِ کتابخانه است.

چرا تبدیلِ مستقیمِ صدا نه: `revoice_core` را ببینید (غلطِ ۳٫۳ درصد در برابرِ ۱٫۲ درصد).
هیچ مرحله‌ای درخواست را منتظر نمی‌گذارد؛ همه از راهِ صفِ پردازش و خواندنِ وضعیت پیش می‌رود.
"""
from __future__ import annotations

import logging
import tempfile
import time
from pathlib import Path

from services.video.ffmpeg import FFMPEG, VideoProcessingError, _run

from . import lexicon, listen, node_audio, revoice_core
from . import tone as tone_mod
from .studio import SPEAKING_CPS, StudioError, _asset, _clean, asset_path, check_allowance, store_file

logger = logging.getLogger(__name__)

MAX_SECONDS = 600          # ده دقیقه؛ بلندتر از این را تکه‌تکه بدهید
MAX_LINES = 150
MAX_LINE_CHARS = 400
MEND_WAIT = 240            # املا که دیر کرد، متنِ خام نشان داده می‌شود (ثانیه)
LATE_NOTE = 0.6            # عقب‌افتادنی که در فیلم به چشم می‌آید


# ───────────────────────────── شنیدن

def hear(asset, language: str = "fa"):
    """کارِ تبدیل به متن را برای یک گفتارِ آماده در صف می‌گذارد؛ اگر قبلاً شنیده شده، همان می‌ماند."""
    from apps.compute import services as compute
    from services.editing import captions

    said = (asset.params or {}).get("said") or {}
    if said.get("state") in ("ready", "running"):
        return hear_sync(asset)
    path = asset_path(asset)
    if asset.kind != asset.Kind.SPEECH or path is None:
        raise StudioError("برای این کار یک گفتارِ آماده لازم است.", 409, "not_speech")
    if (asset.duration or 0) > MAX_SECONDS:
        raise StudioError("ضبط بیشتر از ۱۰ دقیقه است؛ کوتاه‌ترش کنید.", 400, "too_long")
    nodes = captions.whisper_nodes(compute)
    with tempfile.TemporaryDirectory(prefix="nm-hear-") as work:
        wav = Path(work) / "audio.wav"
        _run([FFMPEG, "-y", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
        try:
            job = compute.enqueue_durable(captions.WHISPER_KIND, captions.whisper_payload(nodes, language, asset.store),
                                          {"audio.wav": wav}, store=asset.store, origin="audio_studio", timeout_s=900)
        except compute.ComputeUnavailable as exc:
            raise StudioError(str(exc), 503, "node_offline") from exc
    return _said(asset, {"state": "running", "job": str(job.uid)})


def _said(asset, value: dict, again: bool = True):
    """نتیجهٔ شنیدن را روی همان صدا نگه می‌دارد؛ again=False ⇐ وضعیت دوباره خوانده نمی‌شود."""
    asset.params = {**(asset.params or {}), "said": value}
    asset.save(update_fields=["params", "updated_at"])
    return hear_sync(asset) if again and value["state"] == "running" else asset


def hear_sync(asset):
    """اگر کارِ شنیدن تمام شده، جمله‌ها را می‌خواند."""
    from apps.compute import services as compute
    from apps.compute.models import ComputeJob
    from services.editing import captions

    said = (asset.params or {}).get("said") or {}
    if said.get("state") != "running":
        return asset
    job = ComputeJob.objects.filter(uid=said.get("job")).first()
    if job is not None and not job.final:
        return asset
    if job is None or job.state != "COMPLETED":
        why = node_audio.friendly(job.error) if job is not None and job.error else "کارِ شنیدن در صف پیدا نشد."
        return _said(asset, {"state": "failed", "error": f"به متن تبدیل نشد: {why}"})
    try:
        words = captions.mend_words(captions._result_words(compute, job), "fa")
    except captions.CaptionsUnavailable as exc:
        return _said(asset, {"state": "failed", "error": str(exc)})
    since = said.get("mending")
    if words and since is None:
        _said(asset, {**said, "mending": time.time()}, again=False)
        try:
            from apps.content.tasks_audio import mend_heard_task

            mend_heard_task.delay(asset.pk)
            asset.refresh_from_db()
            return asset
        except Exception as exc:  # noqa: BLE001 — صف در دسترس نبود: متنِ خام از هیچ بهتر است
            logger.info("mend not queued: %s", exc)
    elif since is not None and time.time() - since < MEND_WAIT:
        return asset
    return _ready(asset, words)


def _ready(asset, words):
    """جمله‌ها از واژه‌های زمان‌دار ساخته و نشان داده می‌شوند."""
    lines = revoice_core.lines_from(words)
    if not lines:
        return _said(asset, {"state": "failed", "error": "در این ضبط گفتاری شنیده نشد."})
    return _said(asset, {"state": "ready", "lines": lines[:MAX_LINES], "more": max(0, len(lines) - MAX_LINES)})


def mend(asset):
    """املای متنِ شنیده‌شده را درست می‌کند (فقط واژهٔ هم‌صدا؛ `services/editing/heard.py`) و جمله‌ها را آماده می‌کند. در کارِ پس‌زمینه اجرا می‌شود؛ دیر رسید ⇐ دست به متنِ آماده نمی‌زند."""
    from apps.compute import services as compute
    from apps.compute.models import ComputeJob
    from services.editing import captions, heard

    said = (asset.params or {}).get("said") or {}
    job = ComputeJob.objects.filter(uid=said.get("job")).first() if said.get("state") == "running" else None
    if job is None:
        return
    words, _checked = heard.repair(captions.mend_words(captions._result_words(compute, job), "fa"), store=asset.store)
    asset.refresh_from_db()
    if ((asset.params or {}).get("said") or {}).get("state") == "running":
        _ready(asset, words)


# ───────────────────────────── گفتن با صدای تازه

def _clean_lines(source, lines) -> list[dict]:
    """جمله‌های کاربر روی زمان‌های شنیده‌شده؛ جملهٔ خالی یعنی «این را نگو»."""
    heard = ((source.params or {}).get("said") or {}).get("lines") or []
    if not heard:
        raise StudioError("اول «به متن تبدیل کن» را بزنید.", 409, "not_heard")
    given = {int(x["i"]): _clean(x.get("text"))[:MAX_LINE_CHARS] for x in lines or []
             if isinstance(x, dict) and str(x.get("i", "")).isdigit()}
    out = [{**line, "text": given.get(i, line["text"])} for i, line in enumerate(heard)]
    out = [x for x in out if x["text"]]
    if not out:
        raise StudioError("همهٔ جمله‌ها خالی است.")
    return out


def create(store, user, source, *, voice_id, lines=None, keep_timing=True, tone=None, title=""):
    """همان حرف‌ها با صدای `voice_id`؛ یک `AudioAsset` تازه برمی‌گرداند که خودش پیش می‌رود."""
    from apps.ai.models import AudioAsset, ClonedVoice
    from . import voice_clone as vc

    try:
        spec = tone_mod.ToneSpec.from_dict(tone) if tone else tone_mod.store_default(store)
    except tone_mod.ToneError as exc:
        raise StudioError(str(exc), 400, "bad_tone") from exc
    rows = _clean_lines(source, lines)
    engine, _sep, ref = str(voice_id or "").partition(":")
    voice = None
    if engine == "moss":
        row = node_audio.preset(ref)
        if row is None:
            raise StudioError("این صدا در فهرستِ صداها نیست.")
        meta = {"engine": "moss-fa", "voice_label": row["name"], "license": "Apache-2.0", "commercial": True}
    elif engine == "clone":
        voice = ClonedVoice.objects.filter(pk=ref, store=store).first() if str(ref).isdigit() else None
        if voice is None:
            raise StudioError("این صدای کلون‌شده پیدا نشد.", 404, "not_found")
        vc.sync(voice)
        if not voice.usable:
            raise StudioError("این صدای کلون‌شده هنوز ساخته نشده.", 409, "not_ready")
        kind = vc.ENGINES.get(voice.engine) or vc.ENGINES["pocket"]
        meta = {"engine": voice.engine, "voice_label": voice.name, "license": kind["license"],
                "commercial": kind["commercial"], "cloned_voice": voice}
    else:
        raise StudioError("برای این کار یکی از صداهای سرورِ پردازش یا صدای کلون‌شدهٔ خودتان را بردارید.")

    said = [lexicon.apply(x["text"], store) for x in rows]
    check_allowance(store, sum(map(len, said)) / SPEAKING_CPS)
    parts = [{**x, "said": s, "uid": ""} for x, s in zip(rows, said)]
    params = {"voice": voice_id, "source": source.pk, "keep_timing": bool(keep_timing), "total": source.duration, "parts": parts}
    if spec.active:
        params.update({"tone": spec.as_dict(), "tone_label": spec.label(), "tone_fp": spec.fingerprint(), "tone_post": True})
    asset = _asset(store, user, AudioAsset.Kind.SPEECH, text="\n".join(x["text"] for x in rows)[:8000],
                   prompt="\n".join(said)[:8000], params=params, saved=False,
                   title=(title or f"{source.title or 'ضبط'} — با صدای {meta['voice_label']}")[:120], **meta)
    try:
        _enqueue_missing(asset, spec)
    except StudioError:
        cancel_parts(asset, "کارِ این صدا شروع نشد")
        asset.delete()
        raise
    return sync_parts(asset)


def _enqueue_missing(asset, spec=None) -> None:
    """برای هر جمله‌ای که کاری ندارد یک کارِ گفتار در صف می‌گذارد."""
    from . import pronounce
    from . import voice_clone as vc

    p, store = asset.params, asset.store
    if spec is None:
        spec = tone_mod.ToneSpec.from_dict(p["tone"]) if p.get("tone") else tone_mod.ToneSpec()
    engine, _sep, ref = str(p["voice"]).partition(":")
    try:
        for part in p["parts"]:
            if part["uid"]:
                continue
            if engine == "clone":
                job = vc.enqueue_tts(asset.cloned_voice, part["said"], origin="audio_studio", durable=True)
            else:
                text = pronounce.text_for(part["said"], "moss", store=store)
                payload = {"text": text, "engine": "moss-fa", "voice": ref, "out": "speech.wav", "strict": True,
                           **node_audio.tone_payload(spec)}
                check = listen.check_for(part["said"], text, store=store)
                if check:
                    payload["check"] = check
                job = node_audio.enqueue("moss", "voice.tts", payload, store=store, origin="audio_studio", timeout_s=1200,
                                         purpose="speech", allow_pending=True, durable=True)
            part["uid"] = str(job.uid)
    except node_audio.NodeAudioError as exc:
        raise StudioError(str(exc), 409 if exc.code == "disabled" else 503, "node_" + exc.code) from exc
    except vc.VoiceCloneError as exc:
        raise StudioError(str(exc), 503, "node_offline") from exc
    finally:
        asset.save(update_fields=["params", "updated_at"])


def _jobs(asset) -> dict:
    """کارِ هر جمله با شناسه‌اش."""
    from apps.compute.models import ComputeJob

    uids = [x["uid"] for x in (asset.params or {}).get("parts") or [] if x.get("uid")]
    return {str(j.uid): j for j in ComputeJob.objects.select_related("node").filter(uid__in=uids)}


def sync_parts(asset):
    """وضعیت را از کارهای جمله‌ها می‌گیرد؛ همه آماده بود ⇒ می‌چیند و صدای نهایی را می‌سازد."""
    if asset.final:
        return asset
    p, jobs = asset.params, _jobs(asset)
    rows = [(i, part, jobs.get(part["uid"])) for i, part in enumerate(p["parts"])]
    broken = next(((i, job) for i, _part, job in rows if job is None or job.state in ("FAILED", "CANCELLED")), None)
    if broken:
        i, job = broken
        why = node_audio.friendly(job.error) if job is not None and job.error else "کارش در صف پیدا نشد."
        asset.status, asset.error = asset.Status.FAILED, f"جملهٔ {i + 1} ساخته نشد: {why}"
        cancel_parts(asset, "یکی از جمله‌های همین صدا ساخته نشد")
    elif all(job.state == "COMPLETED" for _i, _part, job in rows):
        _finish(asset, rows)
    elif any(job.state != "QUEUED" for _i, _part, job in rows):
        asset.status = asset.Status.RUNNING
    asset.save()
    return asset


def _finish(asset, rows) -> None:
    """جمله‌های آماده ⇒ یک صدا، با گزارشِ کوتاهِ زمان و واژه‌هایی که درست شنیده نشد."""
    p, files, wrong, scores = asset.params, [], [], []
    for i, _part, job in rows:
        path = node_audio.output_file(job)
        if path is None:
            asset.status, asset.error = asset.Status.FAILED, f"سرورِ پردازش صدای جملهٔ {i + 1} را برنگرداند."
            return
        files.append(path)
        heard = listen.heard_of(job)
        if heard:
            wrong += heard.get("wrong") or []
            scores.append(float(heard.get("score") or 0))
            listen.remember(asset.store, heard, context=_part["text"])
    with tempfile.TemporaryDirectory(prefix="nm-revoice-") as work:
        wav = Path(work) / "revoice.wav"
        try:
            report = revoice_core.assemble(files, p["parts"], float(p.get("total") or 0), wav,
                                           keep=bool(p.get("keep_timing")), ffmpeg=FFMPEG)
            store_file(asset, wav)
        except (ValueError, OSError, VideoProcessingError) as exc:
            logger.warning("revoice %s could not be put together: %s", asset.pk, exc)
            asset.status, asset.error = asset.Status.FAILED, f"جمله‌ها به هم وصل نشدند: {exc}"
            return
    extra = {"fit": {"late": report["late"], "fast": report["fast"]}, "fit_note": fit_note(report)}
    if scores:
        merged = {"score": round(min(scores), 3), "wrong": list(dict.fromkeys(wrong))[:12]}
        extra.update({"heard": merged, "heard_note": listen.warning(merged)})
    asset.params = {**p, **extra}


def fit_note(report: dict) -> str:
    """جملهٔ فارسیِ کوتاه اگر حرفِ تازه سرِ زمانِ ضبط جا نشده؛ وگرنه خالی."""
    if report["late"] < LATE_NOTE:
        return ""
    digits = str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")
    return (f"حرفِ تازه از ضبط بلندتر شد و بعضی جمله‌ها تا {report['late']:.1f} ثانیه دیرتر شروع می‌شوند؛ "
            "اگر روی فیلم می‌گذارید، آن جمله‌ها را کوتاه‌تر کنید.").translate(digits)


def progress(asset) -> dict | None:
    """پیشرفت برای کارت: چند جمله آماده است."""
    if asset.final:
        return None
    jobs = _jobs(asset)
    states = [jobs[x["uid"]].state if x["uid"] in jobs else "QUEUED" for x in asset.params["parts"]]
    done, n = states.count("COMPLETED"), len(states)
    digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    node = next((j.node.name for j in jobs.values() if j.node_id and not j.final), None)
    waiting = not done and all(s == "QUEUED" for s in states)
    return {"state": "QUEUED" if waiting else "RUNNING", "label": "در صف" if waiting else "در حالِ ساخت",
            "progress": round(done / max(1, n), 3), "node": node,
            "message": "در صفِ سرورِ پردازش" if waiting else f"{done} از {n} جمله ساخته شد".translate(digits)}


def cancel_parts(asset, why: str) -> None:
    """کارهای تمام‌نشدهٔ جمله‌ها را لغو می‌کند."""
    from apps.compute import services as compute

    for job in _jobs(asset).values():
        if not job.final:
            compute.cancel(job, why)


def retry(asset):
    """«دوباره بساز»: فقط جمله‌هایی که ساخته نشدند از نو در صف می‌روند."""
    jobs = _jobs(asset)
    for part in asset.params["parts"]:
        job = jobs.get(part["uid"])
        if job is None or job.state != "COMPLETED" or node_audio.output_file(job) is None:
            part["uid"] = ""
    asset.status, asset.error = asset.Status.PENDING, ""
    asset.save()
    _enqueue_missing(asset)
    return sync_parts(asset)
