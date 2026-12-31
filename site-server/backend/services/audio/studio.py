"""«صدا» — making speech, ambience/effects and background music, and keeping them in the shop's library.

One function per generator, each returning an AudioAsset at once:

* engines on a processing node (MOSS-TTS, a cloned voice, MOSS-SoundEffect, ACE-Step) queue a compute job;
  the row stays PENDING/RUNNING and `sync()` copies the node's file in when it is done (the panel polls);
* engines on this server (Piper offline, Edge online) answer in a second or two and the row is READY at once.

Every generator first checks what it can know without a node: the store's data policy (Edge sends the text
out), the daily allowance of generated seconds (NM_AUDIO_DAILY_SECONDS) and a node that actually has the model
(services.audio.node_audio). Identical requests are not made twice: the compute queue returns its earlier
output, and site-side speech reuses a READY row with the same settings.

Persian descriptions of a sound or of a music style are turned into English (both models were trained on
English captions) by the store's text model; a preset from the catalogue already has its English prompt.
"""
from __future__ import annotations

import logging
import math
import os
import re
import shutil
import subprocess
import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from . import listen, node_audio

logger = logging.getLogger(__name__)

MAX_SPEECH_CHARS = 2000
SFX_MIN, SFX_MAX = 1.0, 30.0
MUSIC_MIN, MUSIC_MAX = 10.0, 180.0
SPEED_MIN, SPEED_MAX = 0.8, 1.25
SPEAKING_CPS = 12.5
DRAFT_HOURS = 24

#: music styles a shop can pick without writing a prompt (English prompts: ACE-Step reads English captions)
MUSIC_STYLES = [
    {"id": "calm", "label": "آرام و گرم", "prompt": "calm warm acoustic guitar and soft piano, gentle, cozy, instrumental", "bpm": 80},
    {"id": "upbeat", "label": "شاد و پرانرژی", "prompt": "upbeat bright pop, claps, light percussion, happy and catchy, instrumental", "bpm": 118},
    {"id": "corporate", "label": "رسمی و اطمینان‌بخش", "prompt": "modern corporate background, light piano and strings, confident and optimistic, instrumental", "bpm": 100},
    {"id": "lofi", "label": "لوفای خودمانی", "prompt": "lo-fi hip hop beat, mellow electric piano, vinyl warmth, relaxed, instrumental", "bpm": 85},
    {"id": "luxury", "label": "لوکس و مینیمال", "prompt": "elegant minimal deep house, soft pads, smooth bass, luxurious fashion runway, instrumental", "bpm": 112},
    {"id": "cinematic", "label": "سینمایی و حماسی", "prompt": "cinematic orchestral build, strings and soft drums, inspiring and emotional, instrumental", "bpm": 95},
    {"id": "persian", "label": "سنتیِ ایرانی", "prompt": "Persian traditional instrumental, santur and tar melody, soft daf rhythm, warm and nostalgic", "bpm": 90},
    {"id": "kids", "label": "کودکانه و بازیگوش", "prompt": "playful cheerful children music, ukulele, glockenspiel, whistling, instrumental", "bpm": 120},
]


class StudioError(Exception):
    """Said in Persian; status is the HTTP status the API answers with."""

    def __init__(self, message, status=400, code="bad_request"):
        """خطای استودیوی صدا با پیام، کدِ وضعیت HTTP و کدِ ماشینی."""
        super().__init__(message)
        self.status, self.code = status, code


# ───────────────────────────── files

def root() -> Path:
    """ریشهٔ ذخیرهٔ کتابخانهٔ صدا (`<data_root>/audio_library`)."""
    from apps.compute.services import data_root

    return data_root() / "audio_library"


def asset_path(asset) -> Path | None:
    """مسیرِ فایلِ یک `AudioAsset` یا None اگر فایل ندارد."""
    if not asset.file_name:
        return None
    path = root() / asset.file_name
    return path if path.is_file() else None


def _new_file(asset, suffix=".wav") -> tuple[str, Path]:
    """نامِ فایلِ تازه (`store_<id>/<نوع>_<رندوم>.<پسوند>`) و مسیرِ کاملش را می‌سازد."""
    rel = f"store_{asset.store_id}/{asset.kind.lower()}_{uuid.uuid4().hex[:16]}{suffix}"
    path = root() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    return rel, path


def _probe(path) -> float:
    """مدتِ فایل را با ffprobe (ثانیه) برمی‌گرداند؛ خطا ⇒ ۰."""
    try:
        from services.video.ffmpeg import probe_duration

        return round(float(probe_duration(path)), 2)
    except Exception:  # noqa: BLE001
        return 0.0


def _tempo(src: Path, dest: Path, speed: float) -> Path:
    """Speech faster or slower without changing the voice (atempo); 1.0 is a plain copy."""
    if abs(speed - 1.0) < 0.01:
        shutil.copyfile(src, dest)
        return dest
    from services.video.ffmpeg import FFMPEG

    done = subprocess.run([str(FFMPEG), "-nostdin", "-y", "-v", "error", "-i", str(src), "-filter:a",
                           f"atempo={speed:.3f}", str(dest)], capture_output=True, timeout=300)
    if done.returncode != 0 or not dest.is_file():
        shutil.copyfile(src, dest)
    return dest


def _level(asset, dest: Path) -> None:
    """گفتارِ ذخیره‌شده را به هدفِ بلندیِ فروشگاه (−۱۸ LUFS، قلهٔ ≤ −۱٫۵ dBTP) می‌رساند (Piper کلیپ می‌شد، MOSS ~۱۰ dB کم‌صدا بود). شکست ⇒ فایل همان می‌ماند؛
    خاموش‌کردن: ``NM_AUDIO_NORMALIZE=0``."""
    if str(os.environ.get("NM_AUDIO_NORMALIZE", "1")).lower() in ("0", "false", "no", ""):
        return
    try:
        from . import loudness

        if loudness.normalize_in_place(dest, target=loudness.target_for(asset.store)):
            asset.params = {**(asset.params or {}), "lufs_target": loudness.target_for(asset.store), "normalized": True}
    except Exception as exc:  # noqa: BLE001 — تراز فقط پرداخت است؛ ذخیرهٔ صدا را نمی‌خواباند
        logger.info("audio level skipped for asset %s: %s", getattr(asset, "pk", "?"), exc)


def _tone_post(asset, src: Path, work: Path) -> Path:
    """لحنِ گفتارهایی که روی گره ساخته شده‌اند (MOSS، صدای کلون‌شده): بخشِ باقی‌ماندهٔ لحن را روی فایلِ برگشتی اعمال می‌کند.

    فقط وقتی `asset.params["tone_post"]` باشد (create_speech می‌گذارد)؛ Piper/Edge لحن را پیش‌تر در خودِ گوینده اعمال کرده‌اند.
    هر شکستی ⇒ همان فایل (ذخیرهٔ صدا هرگز به خاطرِ لحن نمی‌خوابد). مسیرِ فایلِ نهایی را برمی‌گرداند.
    """
    params = asset.params or {}
    if not params.get("tone_post"):
        return src
    try:
        from . import tone as tone_mod
        from . import tone_dsp

        spec = tone_mod.ToneSpec.from_dict(params.get("tone"), strict=False)
        if not spec.active:
            return src
        engine = "moss"
        if getattr(asset, "cloned_voice_id", None):
            engine = "clone_moss" if getattr(asset, "engine", "") == "moss-fa" else "clone"
        out = tone_dsp.apply(src, work / "toned.wav", spec, tone_mod.native_for(engine, spec), use_pitch=engine == "moss",
                             text=str(getattr(asset, "text", "") or ""))
        if Path(out) != Path(src):
            asset.params = {**params, "tone_applied": spec.label()}
        return Path(out)
    except Exception as exc:  # noqa: BLE001
        logger.info("tone post-processing skipped for asset %s: %s", getattr(asset, "pk", "?"), exc)
        return src


#: موسیقی این‌قدر ثانیه بلندتر خواسته می‌شود: مدل چند ثانیهٔ آخر را سکوت می‌گذارد (قطعهٔ ۲۰ ثانیه‌ای ۴ ثانیه سکوت داشت، ۱۴۰۵/۱۰/۰۵)
MUSIC_SPARE_S = 6.0


#: موسیقیِ کوتاه‌تر از این (ثانیه) برای رسیدن به طولِ خواسته‌شده تکرار نمی‌شود؛ تکرارِ چندثانیه‌ای مثلِ گیرکردنِ صدا شنیده می‌شود
MUSIC_LOOP_MIN = 10.0
MUSIC_BLEND_S = 2.0


def _quiet_db(src: Path) -> float:
    """از چه بلندایی به پایین برای این قطعه «سکوت» است؟ ورودی: فایل؛ خروجی: دسی‌بل، ۲۴ پایین‌تر از بلندیِ میانگینِ خودِ قطعه (بینِ ۵۸- و ۳۸-).

    آستانهٔ ثابتِ ۴۸- سکوتِ همراه با نویزِ آرامِ مدل را موسیقی حساب می‌کرد (دارایی‌های ۴۵۱ و ۴۵۲: شش ثانیهٔ آخر و هفده ثانیهٔ اول بی‌صدا)."""
    from services.video.ffmpeg import FFMPEG

    said = subprocess.run([str(FFMPEG), "-nostdin", "-hide_banner", "-i", str(src), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, timeout=300)
    m = re.search(rb"mean_volume:\s*(-?[\d.]+) dB", said.stderr or b"")
    return max(-58.0, min(-38.0, float(m.group(1)) - 24.0)) if m else -48.0


def _music_post(asset, src: Path, dest: Path) -> bool:
    """موسیقیِ گره را آماده می‌کند: سکوتِ اول و آخر بریده، درست به طولِ خواسته‌شده و با محوِ نرمِ ۱٫۵ ثانیه‌ای.

    ورودی: asset (params.seconds)، src، dest؛ خروجی: True اگر dest نوشته شد (وگرنه صدازننده فایل را همان‌طور کپی می‌کند).
    اگر پس از بریدنِ سکوت قطعه کوتاه‌تر از خواسته ماند، با همپوشانیِ دوثانیه‌ای ادامه داده می‌شود (فقط قطعهٔ دستِ‌کم ``MUSIC_LOOP_MIN`` ثانیه‌ای)."""
    from services.video.ffmpeg import FFMPEG

    want = float((asset.params or {}).get("seconds") or 0)
    work, joined = Path(str(dest) + ".cut.wav"), Path(str(dest) + ".join.wav")
    try:
        cut = f"silenceremove=start_periods=1:start_threshold={_quiet_db(src):.0f}dB:start_duration=0.25:start_silence=0.32"
        done = subprocess.run([str(FFMPEG), "-nostdin", "-y", "-v", "error", "-i", str(src), "-af", f"{cut},areverse,{cut},areverse", str(work)],
                              capture_output=True, timeout=300)
        have = _probe(work) if done.returncode == 0 and work.is_file() else 0.0
        if have < 3:
            return False
        if want and MUSIC_LOOP_MIN <= have < want - 0.5:
            times = min(12, math.ceil((want - MUSIC_BLEND_S) / (have - MUSIC_BLEND_S)))
            chain, last = [], "[0]"
            for i in range(1, times):
                chain.append(f"{last}[{i}]acrossfade=d={MUSIC_BLEND_S}:c1=qsin:c2=qsin[a{i}]")
                last = f"[a{i}]"
            done = subprocess.run([str(FFMPEG), "-nostdin", "-y", "-v", "error", *(x for _ in range(times) for x in ("-i", str(work))),
                                   "-filter_complex", ";".join(chain), "-map", last, str(joined)], capture_output=True, timeout=300)
            if done.returncode == 0 and joined.is_file() and _probe(joined) > have:
                joined.replace(work)
                have = _probe(work)
        length = min(have, want) if want else have
        done = subprocess.run([str(FFMPEG), "-nostdin", "-y", "-v", "error", "-i", str(work), "-af",
                               f"atrim=0:{length:.3f},afade=t=out:st={max(0.0, length - 1.5):.3f}:d=1.5",
                               *([] if dest.suffix in (".wav", ".flac") else ["-b:a", "192k"]), str(dest)], capture_output=True, timeout=300)
        return done.returncode == 0 and dest.is_file() and _probe(dest) > 1
    except (OSError, subprocess.SubprocessError) as exc:
        logger.info("music trimming skipped for asset %s: %s", getattr(asset, "pk", "?"), exc)
        return False
    finally:
        work.unlink(missing_ok=True)
        joined.unlink(missing_ok=True)


def store_file(asset, src: Path, *, speed: float = 1.0) -> None:
    """فایلِ تولیدشده را در کتابخانه ذخیره می‌کند (در صورتِ `speed` تغییرِ سرعت) و مدت را ثبت می‌کند."""
    import tempfile

    src = Path(src)
    suffix = src.suffix.lower() if src.suffix.lower() in (".wav", ".mp3", ".m4a", ".ogg", ".flac") else ".wav"
    rel, dest = _new_file(asset, suffix)
    if asset.kind == asset.Kind.SPEECH:
        with tempfile.TemporaryDirectory(prefix="nm-speech-tone-") as work:
            _tempo(_tone_post(asset, src, Path(work)), dest, speed)
        _level(asset, dest)
    elif not (asset.kind == asset.Kind.MUSIC and _music_post(asset, src, dest)):
        shutil.copyfile(src, dest)
    asset.file_name = rel
    asset.size = dest.stat().st_size
    asset.duration = _probe(dest)
    asset.status = asset.Status.READY
    asset.error = ""


# ───────────────────────────── allowance

def daily_limit() -> int:
    """سقفِ ثانیه‌های صدای مجازِ هر روز (`NM_AUDIO_DAILY_SECONDS`، پیش‌فرض ۳۶۰۰)."""
    return int(getattr(settings, "NM_AUDIO_DAILY_SECONDS", None) or os.environ.get("NM_AUDIO_DAILY_SECONDS") or 3600)


def seconds_of(asset) -> float:
    """ثانیه‌هایی که این ساخت از سهمیه مصرف می‌کند (گفتار از متن، بقیه از پارامتر)."""
    p = asset.params or {}
    if asset.kind == asset.Kind.SPEECH:
        return max(1.0, len(asset.text or "") / SPEAKING_CPS)
    return float(p.get("seconds") or 0)


def used_today(store) -> float:
    """مجموعِ ثانیه‌های صدای ساخته‌شدهٔ فروشگاه در ۲۴ ساعتِ اخیر."""
    from apps.ai.models import AudioAsset

    since = timezone.now() - timedelta(hours=24)
    rows = AudioAsset.objects.filter(store=store, created_at__gte=since).exclude(status=AudioAsset.Status.FAILED)
    return sum(seconds_of(a) for a in rows)


def check_allowance(store, seconds: float) -> None:
    """اگر ساختِ `seconds` ثانیهٔ دیگر از سقفِ روزانهٔ فروشگاه بگذرد `StudioError` می‌دهد؛ وگرنه کاری نمی‌کند."""
    limit = daily_limit()
    used = used_today(store)
    if used + seconds > limit:
        left = max(0, int(limit - used))
        raise StudioError(f"سقفِ روزانهٔ ساختِ صدا برای این فروشگاه {limit // 60} دقیقه است و {left} ثانیه مانده؛ "
                          "فردا دوباره امتحان کنید یا متن را کوتاه‌تر کنید.", 429, "quota")


# ───────────────────────────── translation of descriptions

_PERSIAN = re.compile(r"[؀-ۿ]")


def to_english(text: str, store, kind: str) -> str:
    """A Persian description of a sound / music style -> a short English caption for the model (ordinary words at once from
    ``say_english``, anything else by the text model)."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if not _PERSIAN.search(text):
        return text
    from .say_english import known

    words, all_known = known(text)
    if all_known:                          # «موسیقیِ شاد برای باشگاه»: no need to wait for a text model
        return words
    what = "a sound effect or ambience" if kind == "sfx" else "background music (instrumental)"
    try:
        from apps.ai.models import AIRequest
        from apps.ai.services import recorded_json_call
        from services.ai.gateway import text_provider
        from services.ai.router import TASK_REASONING, models_for

        parsed, _ = recorded_json_call(
            store=store, task_type=AIRequest.TaskType.REASONING, prompt_id="audio_prompt_en", prompt_version="1",
            provider=text_provider(store), models=models_for(TASK_REASONING),
            system="You write short English captions for an audio generation model. Answer JSON only.",
            prompt=(f"Describe {what} in English for an AI audio model, in at most 25 words, concrete sounds "
                    f"only, no names. Persian description: «{text}». Answer as {{\"prompt\": \"...\"}}"),
            validate=lambda parsed: (bool(str((parsed or {}).get("prompt", "")).strip())
                                     and not _PERSIAN.search(str((parsed or {}).get("prompt", ""))), ["prompt"]),
            validation_message="ترجمه برنگشت",
        )
        english = str(parsed.get("prompt", "")).strip()[:400]
        if english:
            return english
    except Exception as exc:  # noqa: BLE001
        logger.info("audio prompt translation failed: %s", exc)
    if words:                              # the text model did not answer (busy PC): the words we do know describe the sound well enough
        return words
    raise StudioError("توضیح را نشد به انگلیسی برگرداند (مدل‌ها روی توضیحِ انگلیسی آموزش دیده‌اند). یکی از "
                      "پیشنهادهای آماده را بردارید یا توضیح را انگلیسی بنویسید.", 422, "translate")


# ───────────────────────────── voices

def voices(store) -> list[dict]:
    """Every voice the «گفتار» page can speak in, best (commercial, natural) first."""
    from apps.ai.models import ClonedVoice
    from . import engines as engine_registry
    from .voice_clone import ENGINES as CLONE_ENGINES

    moss_ok, moss_why = node_audio.moss_ready()
    out = []
    for p in node_audio.presets():
        out.append({"id": f"moss:{p['id']}", "engine": "moss-fa", "name": p["name"], "gender": p["gender"],
                    "note": p["note"], "license": "Apache-2.0", "commercial": True, "where": "node",
                    "available": moss_ok, "why": moss_why, "group": "MOSS-TTS فارسی (تجاری مجاز)"})
    for v in ClonedVoice.objects.filter(store=store).order_by("-created_at"):
        meta = CLONE_ENGINES.get(v.engine) or CLONE_ENGINES["pocket"]
        ready_ok, why = (moss_ok, moss_why) if v.engine == "moss-fa" else (True, "")
        out.append({"id": f"clone:{v.pk}", "engine": v.engine, "name": v.name, "gender": "", "note": f"صدای {v.person}",
                    "license": meta["license"], "commercial": meta["commercial"], "where": "node", "cloned": True,
                    "available": v.usable and ready_ok, "why": "" if v.usable else "هنوز ساخته نشده" if not why else why,
                    "group": "صداهای کلون‌شدهٔ شما"})
    local_only = engine_registry.local_only(store)
    piper_ok = engine_registry.readiness(engine_registry.Engine(role="VOICE", kind="PIPER", name="Piper",
                                                                model_name="fa_IR-gyro-medium"))
    for vid, name, gender in (("fa_IR-gyro-medium", "gyro", "male"), ("fa_IR-mana-medium", "mana (Piper)", "female")):
        out.append({"id": f"piper:{vid}", "engine": "piper", "name": name, "gender": gender, "note": "آفلاین، روی همین سرور",
                    "license": "MIT / CC0", "commercial": True, "where": "site", "available": piper_ok[0],
                    "why": piper_ok[1], "group": "Piper (آفلاین)"})
    for vid, name, gender in (("fa-IR-FaridNeural", "فرید", "male"), ("fa-IR-DilaraNeural", "دلارا", "female")):
        out.append({"id": f"edge:{vid}", "engine": "edge", "name": name, "gender": gender,
                    "note": "آنلاین، غیررسمی — قراردادِ تجاری با مایکروسافت ندارد", "license": "بدونِ مجوزِ تجاری",
                    "commercial": False, "where": "site", "available": not local_only,
                    "why": "سیاستِ دادهٔ فروشگاه «فقط لوکال» است" if local_only else "", "group": "Edge (آنلاین)"})
    return out


# ───────────────────────────── generators

def _asset(store, user, kind, **fields):
    """ردیفِ `AudioAsset` تازه می‌سازد (کاربرِ ناشناس ⇒ None)."""
    from apps.ai.models import AudioAsset

    return AudioAsset.objects.create(store=store, created_by=user if getattr(user, "is_authenticated", False) else None,
                                     kind=kind, **fields)


def _clean(text) -> str:
    """فاصله‌های اضافه را یکی و دو سرِ متن را برش می‌دهد."""
    return re.sub(r"[ \t]+", " ", str(text or "")).strip()


def create_speech(store, user, *, text, voice_id, speed=1.0, title="", seed=None, tone=None):
    """گویندگیِ یک متن: سهمیه را می‌سنجد، متن را با تلفظِ فارسی آماده و با موتورِ صدا می‌سازد (یا کار
    را به گره می‌سپارد) و `AudioAsset` را برمی‌گرداند.

    tone: لحنِ این گفتار (`ToneSpec` یا dict {tone, intensity, tone_rate, tone_pitch})؛ None ⇒ لحنِ پیش‌فرضِ فروشگاه
    (در تنظیماتِ صدا)؛ لحنِ نامعتبر ⇒ `StudioError` فارسی. لحنِ فعال در `asset.params["tone"]` می‌ماند تا «دوباره بساز» همان را بسازد.
    """
    from apps.ai.models import AudioAsset, ClonedVoice
    from . import lexicon
    from . import tone as tone_mod

    try:
        spec = tone if isinstance(tone, tone_mod.ToneSpec) else (tone_mod.ToneSpec.from_dict(tone) if tone else tone_mod.store_default(store))
    except tone_mod.ToneError as exc:
        raise StudioError(str(exc), 400, "bad_tone") from exc

    text = _clean(text)[:MAX_SPEECH_CHARS]
    if not text:
        raise StudioError("متنی برای خواندن ننوشته‌اید.")
    try:
        speed = min(SPEED_MAX, max(SPEED_MIN, float(speed or 1.0)))
    except (TypeError, ValueError):
        speed = 1.0
    engine, _sep, ref = str(voice_id or "").partition(":")
    spoken = lexicon.apply(text, store)              # brand names as the shop says them, numbers as words
    check_allowance(store, len(spoken) / SPEAKING_CPS)
    params = {"voice": voice_id, "speed": speed}
    if seed is not None:
        params["seed"] = int(seed)
    if spec.active:
        params.update({"tone": spec.as_dict(), "tone_label": spec.label(), "tone_fp": spec.fingerprint(),
                       "tone_post": engine in ("moss", "clone")})
    common = dict(text=text, prompt=spoken, params=params, title=(title or text[:60])[:120], saved=False)

    if engine == "moss":
        row = node_audio.preset(ref)
        if row is None:
            raise StudioError("این صدا در فهرستِ صداهای MOSS نیست.")
        from . import pronounce

        payload = {"text": pronounce.text_for(spoken, "moss", store=store), "engine": "moss-fa", "voice": row["id"],
                   "out": "speech.wav", "strict": True}
        check = listen.check_for(spoken, payload["text"], store=store)
        if check:
            payload["check"] = check             # گوش: بگو، بشنو، اگر واژه‌ای غلط بود دوباره بگو
        payload.update(node_audio.tone_payload(spec))
        if seed is not None:
            payload["seed"] = int(seed)
        asset = _asset(store, user, AudioAsset.Kind.SPEECH, engine="moss-fa", voice_label=row["name"],
                       license="Apache-2.0", commercial=True, **common)
        return _queue(asset, "moss", "voice.tts", payload)

    if engine == "clone":
        from . import voice_clone as vc

        voice = ClonedVoice.objects.filter(pk=ref, store=store).first() if str(ref).isdigit() else None
        if voice is None:
            raise StudioError("این صدای کلون‌شده پیدا نشد.", 404, "not_found")
        vc.sync(voice)
        if not voice.usable:
            raise StudioError("این صدای کلون‌شده هنوز ساخته نشده.", 409, "not_ready")
        meta = vc.ENGINES.get(voice.engine) or vc.ENGINES["pocket"]
        asset = _asset(store, user, AudioAsset.Kind.SPEECH, engine=voice.engine, voice_label=voice.name,
                       cloned_voice=voice, license=meta["license"], commercial=meta["commercial"], **common)
        try:
            job = vc.enqueue_tts(voice, spoken, seed=seed, origin="audio_studio")
        except vc.VoiceCloneError as exc:
            asset.delete()
            raise StudioError(str(exc), 503, "node_offline") from exc
        asset.job_uid = job.uid
        asset.status = AudioAsset.Status.RUNNING if job.state != "QUEUED" else AudioAsset.Status.PENDING
        asset.save(update_fields=["job_uid", "status", "updated_at"])
        return sync(asset)

    if engine in ("piper", "edge"):
        return _site_speech(store, user, engine, ref, spoken, speed, common, spec)
    raise StudioError("صدای انتخاب‌شده شناخته نشد.")


def _site_speech(store, user, engine, ref, spoken, speed, common, spec=None):
    """Piper / Edge answer in a second or two: synthesise now, reuse an identical earlier take."""
    import tempfile

    from apps.ai.models import AudioAsset
    from . import engines as engine_registry
    from .tts import EdgeTTSProvider, PiperProvider, TTSError

    if engine == "edge" and engine_registry.local_only(store):
        raise StudioError("سیاستِ دادهٔ این فروشگاه «فقط لوکال» است و Edge متن را به مایکروسافت می‌فرستد.", 409, "policy")
    from . import pronounce

    # «fix the word, listen again» must play the NEW recording: the take is only re-used when the pronunciation layer (its
    # version, switch, depth and the store's lexicon) is exactly what it was when that take was made
    fp = pronounce.fingerprint(store, engine)
    same = AudioAsset.objects.filter(store=store, kind=AudioAsset.Kind.SPEECH, engine=engine, prompt=spoken,
                                     params__voice=f"{engine}:{ref}", params__speed=speed, params__pron=fp,
                                     status=AudioAsset.Status.READY)
    # a take is only re-used with the SAME tone (an untoned request never gets a toned take, and the other way round)
    same = same.filter(params__tone_fp=spec.fingerprint()).first() if spec is not None and spec.active \
        else same.exclude(params__has_key="tone_fp").first()
    if same is not None and asset_path(same):
        return same
    common = {**common, "params": {**(common.get("params") or {}), "pron": fp}}
    provider = PiperProvider(ref) if engine == "piper" else EdgeTTSProvider(voice=ref)
    provider.store = store          # the shop's own lexicon applies to the preview too
    if spec is not None and spec.active:
        provider.gender = "female" if ("female" in ref.lower() or "dilara" in ref.lower() or "mana" in ref.lower()) else "male"
        provider.set_tone(spec)     # Piper/Edge: the tone is applied by the narrator itself (native controls + the rest)
    asset = _asset(store, user, AudioAsset.Kind.SPEECH, engine=engine, voice_label=ref,
                   license="MIT / CC0" if engine == "piper" else "بدونِ مجوزِ تجاری",
                   commercial=engine == "piper", **common)
    with tempfile.TemporaryDirectory(prefix="nm-speech-") as tmp:
        try:
            raw = Path(provider.synthesize(spoken, Path(tmp) / "speech.mp3"))
        except TTSError as exc:
            asset.status, asset.error = AudioAsset.Status.FAILED, str(exc)[:2000]
            asset.save(update_fields=["status", "error", "updated_at"])
            raise StudioError(f"ساختِ گفتار نشد: {exc}", 502, "synthesis_failed") from exc
        store_file(asset, raw, speed=speed)
    asset.save()
    return asset


def create_sfx(store, user, *, description="", preset="", seconds=8, seed=None, title=""):
    """جلوهٔ صوتی/فضاسازی از روی توضیح یا پیش‌تنظیم (`preset`) به طولِ `seconds`؛ `AudioAsset`."""
    from apps.ai.models import AudioAsset
    from .soundscape import BED, CATALOGUE

    try:
        seconds = min(SFX_MAX, max(SFX_MIN, float(seconds or 8)))
    except (TypeError, ValueError):
        raise StudioError("مدت باید عدد باشد.")
    kind = CATALOGUE.get(preset) if preset else None
    if kind is not None:
        prompt = kind.queries[0] + (", seamless ambience, no music, no speech" if kind.kind == BED else ", no music")
        label = kind.label
    else:
        if not _clean(description):
            raise StudioError("بنویسید چه صدایی می‌خواهید، یا یکی از پیشنهادها را بردارید.")
        prompt = to_english(description, store, "sfx")
        label = _clean(description)[:60]
    _node_or_error("sfx")                  # fail early, with the exact fix, before anything is stored
    check_allowance(store, seconds)
    payload = {"prompt": prompt, "seconds": seconds, "out": "sfx.wav", "seed": int(seed) if seed is not None else 0}
    asset = _asset(store, user, AudioAsset.Kind.SFX, text=_clean(description) or label, prompt=prompt,
                   params={"seconds": seconds, "preset": preset or "", "seed": payload["seed"]},
                   title=(title or label)[:120], engine="moss-sfx", license="Apache-2.0", commercial=True)
    return _queue(asset, "sfx", "voice.sfx", payload)


def create_music(store, user, *, description="", style="", seconds=30, bpm=None, seed=None, title=""):
    """موسیقیِ زمینه از روی توضیح/سبک و `bpm` به طولِ `seconds` (معمولاً روی گره)؛ `AudioAsset`."""
    from apps.ai.models import AudioAsset

    try:
        seconds = min(MUSIC_MAX, max(MUSIC_MIN, float(seconds or 30)))
    except (TypeError, ValueError):
        raise StudioError("مدت باید عدد باشد.")
    chosen = next((s for s in MUSIC_STYLES if s["id"] == style), None)
    parts = [chosen["prompt"]] if chosen else []
    if _clean(description):
        parts.append(to_english(description, store, "music"))
    if not parts:
        raise StudioError("یک حال‌وهوا انتخاب کنید یا توضیح بنویسید.")
    prompt = ", ".join(parts)
    if "instrumental" not in prompt.lower():
        prompt += ", instrumental"
    try:
        bpm = int(bpm) if bpm not in (None, "", 0, "0") else (chosen or {}).get("bpm")
    except (TypeError, ValueError):
        bpm = (chosen or {}).get("bpm")
    if bpm is not None and not 50 <= int(bpm) <= 200:
        raise StudioError("ضرب‌آهنگ باید بین ۵۰ و ۲۰۰ باشد.")
    _node_or_error("music")
    check_allowance(store, seconds)
    # format=m4a: یک دقیقه WAV ده مگابایت است؛ با اینترنتِ کندِ گره سه موسیقی کارتِ گرافیک را پشتِ ارسال نگه می‌داشت و دیسکِ سایت را پر می‌کرد
    payload = {"prompt": prompt, "seconds": seconds + MUSIC_SPARE_S, "out": "music.wav", "format": "m4a"}
    if bpm:
        payload["bpm"] = int(bpm)
    if seed is not None:
        payload["seed"] = int(seed)
    label = (chosen or {}).get("label") or _clean(description)[:60]
    asset = _asset(store, user, AudioAsset.Kind.MUSIC, text=_clean(description) or label, prompt=prompt,
                   params={"seconds": seconds, "style": style or "", "bpm": bpm, "seed": seed},
                   title=(title or f"موسیقی: {label}")[:120], engine="acestep", license="MIT (ACE-Step)", commercial=True)
    return _queue(asset, "music", "voice.music", payload, timeout_s=1800)


def _node_or_error(key):
    """A node can make this (or will, once its download ends) - else a StudioError: 409 when switched off."""
    try:
        return node_audio.pick_node(key, purpose=key, allow_pending=True, allow_offline=True)
    except node_audio.NodeAudioError as exc:
        raise StudioError(str(exc), 409 if exc.code == "disabled" else 503, "node_" + exc.code) from exc


def _queue(asset, key, kind, payload, timeout_s=1200):
    """کارِ ساختِ صدا را در صفِ گرهٔ پردازش می‌گذارد؛ ناموفق ⇒ دارایی «FAILED» می‌شود."""
    try:
        job = node_audio.enqueue(key, kind, payload, store=asset.store, origin="audio_studio", timeout_s=timeout_s,
                                 purpose={"voice.sfx": "sfx", "voice.music": "music"}.get(kind, "speech"), allow_pending=True,
                                 durable=True)
    except node_audio.NodeAudioError as exc:
        asset.delete()
        raise StudioError(str(exc), 409 if exc.code == "disabled" else 503, "node_" + exc.code) from exc
    asset.job_uid = job.uid
    asset.save(update_fields=["job_uid", "updated_at"])
    return sync(asset)


# ───────────────────────────── following a node job

def job_of(asset):
    """کارِ گرهٔ مربوط به یک دارایی (از `job_uid`) یا None."""
    from apps.compute.models import ComputeJob

    if not asset.job_uid:
        return None
    return ComputeJob.objects.select_related("node").filter(uid=asset.job_uid).first()


def sync(asset):
    """Bring a PENDING / RUNNING row up to date with its compute job (cheap; called by every read)."""
    from apps.ai.models import AudioAsset

    p = asset.params or {}
    if (p.get("said") or {}).get("state") == "running":        # «به متن تبدیل کن»ِ یک ضبط (revoice)
        from . import revoice

        asset = revoice.hear_sync(asset)
    if p.get("parts") and not asset.final:                      # جمله‌جمله با صدای دیگر (revoice)
        from . import revoice

        return revoice.sync_parts(asset)
    if asset.final or not asset.job_uid:
        return asset
    job = job_of(asset)
    if job is None:
        asset.status, asset.error = AudioAsset.Status.FAILED, "کارِ این صدا در صفِ پردازش پیدا نشد؛ دوباره بسازید."
    elif job.state == "COMPLETED":
        path = node_audio.output_file(job)
        if path is None:
            asset.status, asset.error = AudioAsset.Status.FAILED, "سرورِ پردازش فایلِ صوتی برنگرداند."
        else:
            heard = listen.heard_of(job)
            if heard:
                asset.params = {**(asset.params or {}), "heard": heard, "heard_note": listen.warning(heard)}
                listen.remember(asset.store, heard, context=asset.text or "")
            speed = float((asset.params or {}).get("speed") or 1.0)
            store_file(asset, path, speed=speed)
            clock, raw = listen.clock_of(job), _probe(path)
            if clock and raw and abs(asset.duration * speed / raw - 1) < 0.02:      # لحن فایل را کش نداده: زمانِ واژه‌ها هنوز درست است
                asset.params = {**(asset.params or {}), "clock": [{**w, "s": round(w["s"] / speed, 2), "e": round(w["e"] / speed, 2)} for w in clock]}
            if asset.cloned_voice_id:
                from . import voice_clone as vc

                vc.note_node_copy(asset.cloned_voice, job)
    elif job.state in ("FAILED", "CANCELLED"):
        from . import voice_clone as vc

        if asset.cloned_voice_id and vc.needs_restore(job):
            try:      # the node lost a Pocket voice: send it again with the recordings (as narration does)
                again = vc.enqueue_tts(asset.cloned_voice, asset.prompt, origin="audio_studio", restore=True)
                asset.job_uid = again.uid
                asset.save(update_fields=["job_uid", "updated_at"])
                return asset
            except vc.VoiceCloneError as exc:
                asset.status, asset.error = AudioAsset.Status.FAILED, str(exc)
        else:
            asset.status = AudioAsset.Status.FAILED
            asset.error = node_audio.friendly(job.error) if job.state == "FAILED" else "لغو شد."
    elif job.state in ("CLAIMED", "RUNNING"):
        asset.status = AudioAsset.Status.RUNNING
    asset.save()
    return asset


def job_progress(asset) -> dict | None:
    """پیشرفتِ زندهٔ کارِ دارایی (مرحله و درصد) یا None اگر دارایی نهایی است."""
    if asset.final:
        return None
    if (asset.params or {}).get("parts"):
        from . import revoice

        return revoice.progress(asset)
    job = job_of(asset)
    if job is None:
        return None
    from .voice_clone import progress_fa

    message = progress_fa(job.message)
    if job.state == "QUEUED":
        # a job kept in the queue while its model downloads on the node: say so instead of a bare «در صف»
        key = {"voice.sfx": "sfx", "voice.music": "music"}.get(job.kind, "moss")
        for row in node_audio.node_rows():
            pct = node_audio.downloading(row, key) if row["online"] else None
            if pct is not None:
                message = f"در صف — مدل روی «{row['name']}» در حالِ دانلود است ({pct:.0f}٪)؛ بعد از دانلود ساخته می‌شود."
                break
        else:
            from apps.compute.services import NO_NODE_QUEUED_TEXT
            if not any(row["online"] for row in node_audio.node_rows()):
                message = NO_NODE_QUEUED_TEXT + "؛ همین که روشن شد ساخته می‌شود (می‌توانید لغو کنید)."
    return {"state": job.state, "label": job.get_state_display(), "progress": round(job.progress, 3),
            "message": message, "node": job.node.name if job.node_id else None}


def plan_linked_ids(store) -> set[int]:
    """شناسهٔ صداهایی که یکی از کارهای «برنامهٔ بازاریابی» فروشگاه به آن‌ها وصل است (``PlanItem.refs`` نوعِ ``audio_asset``).

    چرا (۱۲/۰۷): صدای «گوینده»ِ برنامه تا روشن‌شدنِ سرورِ پردازش «در صف» می‌ماند؛ جاروی پیش‌نویس‌ها آن را بعد از یک روز پاک می‌کرد، کارِ صفش می‌ماند و برنامه
    دوباره یک صدای هم‌متن و یک کارِ تازه می‌ساخت ⇒ کارِ تکراریِ بی‌صاحب. ورودی: store؛ خروجی: مجموعهٔ شناسه. مدل‌ها ⇐ خواندن: PlanItem. خطا ⇒ مجموعهٔ خالی."""
    try:
        from apps.mktplan.models import PlanItem

        out: set[int] = set()
        for refs in PlanItem.objects.filter(plan__store=store).exclude(refs=[]).values_list("refs", flat=True):
            for r in refs or []:
                if isinstance(r, dict) and r.get("type") == "audio_asset" and str(r.get("id", "")).isdigit():
                    out.add(int(r["id"]))
        return out
    except Exception:  # noqa: BLE001 — برنامهٔ بازاریابی نباشد/خراب باشد ⇒ رفتارِ پیشین
        return set()


def sweep_drafts(store) -> int:
    """Generated but never saved: gone after a day (the file too). صداهایی که برنامهٔ بازاریابی به آن‌ها وصل است (``plan_linked_ids``) پاک نمی‌شود؛ کارِ صفِ
    صدای پاک‌شده را سیگنالِ ``post_delete`` (apps/ai/signals.py) لغو می‌کند."""
    from apps.ai.models import AudioAsset

    keep = plan_linked_ids(store)
    old = AudioAsset.objects.filter(store=store, saved=False, created_at__lt=timezone.now() - timedelta(hours=DRAFT_HOURS)).exclude(pk__in=keep)
    n = 0
    for asset in old:
        delete(asset)
        n += 1
    return n


def cancel_orphan_jobs(store=None, *, min_age_min: int = 10) -> int:
    """کارهای صفِ «صدا» را که هیچ صدایی (AudioAsset) دیگر به آن‌ها وصل نیست لغو می‌کند؛ شمارِ کارهای لغوشده را برمی‌گرداند.

    چرا (۱۲/۰۷): صدایی که پاک یا جایگزین شده بود کارِ صفش را جا می‌گذاشت؛ با روشن‌شدنِ سرورِ پردازش همان گفتار چند بار ساخته می‌شد و به هیچ‌چیز نمی‌چسبید.
    فقط کارهای ``origin='audio_studio'`` و نوعِ ``voice.*`` که هنوز ``QUEUED`` اند و دست‌کم ``min_age_min`` دقیقه از ساختشان گذشته (کاری که همین الان ساخته شده و
    هنوز به صدایش وصل نشده نشمرده می‌شود). ورودی: store (None ⇒ همهٔ فروشگاه‌ها). مدل‌ها ⇐ خواندن: ComputeJob، AudioAsset؛ اثر جانبی: لغوِ کار (compute.services.cancel)."""
    from apps.ai.models import AudioAsset
    from apps.compute import services as CS
    from apps.compute.models import ComputeJob

    qs = ComputeJob.objects.filter(origin="audio_studio", kind__startswith="voice.", state=ComputeJob.State.QUEUED,
                                   created_at__lt=timezone.now() - timedelta(minutes=min_age_min))
    if store is not None:
        qs = qs.filter(store=store)
    n = 0
    wanted: set[str] = set()                # کارهای جمله‌جملهٔ «همین حرف با صدای دیگر» (params["parts"])
    for params in (AudioAsset.objects.filter(status__in=(AudioAsset.Status.PENDING, AudioAsset.Status.RUNNING), params__has_key="parts")
                   .values_list("params", flat=True) if qs else ()):
        wanted.update(str(x.get("uid")) for x in params.get("parts") or [])
    for job in qs:
        if str(job.uid) in wanted or AudioAsset.objects.filter(job_uid=job.uid).exists():
            continue
        CS.cancel(job, "صدایی که این کار برایش ساخته شده بود دیگر نیست (حذف یا جایگزین شد)")
        n += 1
    return n


#: the result fields a retry moves from the fresh take onto the failed row
_RETRY_FIELDS = ("status", "job_uid", "error", "prompt", "engine", "voice_label", "license", "commercial",
                 "cloned_voice", "params", "file_name", "size", "duration")


def retry(asset, user):
    """«دوباره بساز» for a failed take: same words / voice / settings, the SAME row (so the library, the videos that
    use it and the card on screen keep their place). A fresh take is made exactly as the first time and its result
    is moved onto the failed row; the allowance, the node routing and the durable queue all behave as for a new take."""
    from apps.ai.models import AudioAsset

    if asset.status != AudioAsset.Status.FAILED:
        raise StudioError("فقط صدای ناموفق دوباره ساخته می‌شود.", 409, "not_failed")
    p = asset.params or {}
    store = asset.store
    if p.get("parts"):
        from . import revoice

        return revoice.retry(asset)
    if asset.kind == AudioAsset.Kind.SPEECH:
        fresh = create_speech(store, user, text=asset.text, voice_id=p.get("voice"), speed=p.get("speed", 1.0),
                              title=asset.title, seed=p.get("seed"), tone=p.get("tone"))
    elif asset.kind == AudioAsset.Kind.SFX:
        fresh = create_sfx(store, user, description=asset.text, preset=p.get("preset", ""),
                           seconds=p.get("seconds", 8), seed=p.get("seed"), title=asset.title)
    else:
        style = next((s for s in MUSIC_STYLES if s["id"] == p.get("style")), None)
        # a take made from a style alone stored the style's label as its text: do not say it twice
        description = "" if style and _clean(asset.text) == style["label"] else asset.text
        fresh = create_music(store, user, description=description, style=p.get("style", ""),
                             seconds=p.get("seconds", 30), bpm=p.get("bpm"), seed=p.get("seed"), title=asset.title)
    for name in _RETRY_FIELDS:
        setattr(asset, name, getattr(fresh, name))
    # a draft is swept a day after it was made: a retried one starts its day again
    asset.created_at = timezone.now()
    asset.save()
    fresh.delete()   # the row only - the file (if the take was instant) now belongs to `asset`
    return sync(asset)


def delete(asset) -> None:
    """دارایی و فایلش را حذف می‌کند."""
    path = asset_path(asset)
    if path is not None:
        path.unlink(missing_ok=True)
    if (asset.params or {}).get("parts") and not asset.final:
        from . import revoice

        revoice.cancel_parts(asset, "این صدا پاک شد")
    asset.delete()


_RAW_PYTHON = re.compile(r"(RuntimeError|Traceback|dtype|BFloat16|CUDA|TypeError|KeyError)")


def _error_fa(asset) -> str:
    """A failed row stored a node's raw Python error before the messages were translated (a dtype mismatch in MOSS,
    already fixed on the node). Show what it means and what to do, not the traceback line."""
    err = asset.error or ""
    if asset.status == asset.Status.FAILED and _RAW_PYTHON.search(err) and not re.search(r"[؀-ۿ]", err):
        # متنِ خام در ردیف می‌ماند (ادمین)؛ اگر این‌جا هم بیاید، پاک‌کنندهٔ خطاها همین راهنما را با یک جملهٔ کلی عوض می‌کند
        return "ساختنِ این صدا روی سرورِ پردازش با یک خطای فنی تمام شد. «دوباره بساز» را بزنید."
    return err


def asset_json(asset, *, progress=True) -> dict:
    """دارایی را به dict برای API می‌سازد (شناسه، نوع، وضعیت، مدت، پیشرفت اختیاری و …)."""
    return {
        "id": asset.pk, "kind": asset.kind, "kind_label": asset.get_kind_display(), "status": asset.status,
        "status_label": asset.get_status_display(), "title": asset.title, "text": asset.text, "prompt": asset.prompt,
        "params": asset.params or {}, "engine": asset.engine, "voice_label": asset.voice_label,
        "cloned_voice": asset.cloned_voice_id, "license": asset.license, "commercial": asset.commercial,
        "duration": asset.duration, "size": asset.size, "error": _error_fa(asset), "saved": asset.saved,
        "used_in": asset.used_in or [], "created_at": asset.created_at,
        "has_file": bool(asset.file_name) and asset.status == asset.Status.READY,
        "job": job_progress(asset) if progress else None,
    }
