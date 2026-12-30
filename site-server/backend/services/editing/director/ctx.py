"""`Ctx` در محدودهٔ فروشگاه: چگونه کارگردان به رسانه‌ها، کش‌های تحلیل، تشخیصِ گفتار و صداهای فروشگاه
می‌رسد. `store_ctx(store, ...)` یک `Ctx` با توابعِ `describe`، `spans`، `beats`، `words`،
`look_stats`، `rank_music`، `make_speech` می‌سازد.

The store-scoped `Ctx`: how the director reaches the shop's media, analysis caches, speech recognition and voices.

This is the ONLY module of the package that touches Django models / the compute node; everything else takes a `Ctx`.
"""
from __future__ import annotations

import json
import logging
import re
import tempfile
import time
from pathlib import Path

from .spec import Ctx, StepError

logger = logging.getLogger(__name__)


def _faces_in_window(folder: Path, faces) -> tuple[bool | None, float | None]:
    """Is somebody in the frames `analysis.window_stats` just cut out (`look_*.png`), and how bright is the SKIN?  (True / False, median luma of the
    middle of the biggest face) - (None, None) when the face model is not available (the caller then looks the old way).  The measurement of a shot
    and the answer «is there a person in it» come from the same three frames."""
    try:
        import cv2
    except Exception:  # noqa: BLE001
        return None, None
    seen = 0
    skin: list[float] = []
    for png in sorted(Path(folder).glob("look_*.png")):
        img = cv2.imread(str(png))
        if img is None:
            continue
        try:
            found = faces._yunet(img)
        except Exception:  # noqa: BLE001
            return None, None
        if found is None:
            return None, None
        big = [b for b in found if b.area >= faces.MIN_FACE_FRACTION]
        seen += len(big)
        if big:
            b = max(big, key=lambda x: x.area)
            rows, cols = img.shape[:2]
            patch = img[int((b.y + 0.25 * b.h) * rows):int((b.y + 0.80 * b.h) * rows) + 1, int((b.x + 0.22 * b.w) * cols):int((b.x + 0.78 * b.w) * cols) + 1]
            if patch.size:
                skin.append(float(cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY).mean()))
    return seen > 0, (sorted(skin)[len(skin) // 2] if skin else None)


def store_ctx(store, *, user=None, asr: bool = True, tts_wait: float = 150.0, language: str = "fa", files: dict | None = None) -> Ctx:
    """یک `Ctx` برای فروشگاه می‌سازد که دسترسی به رسانه‌ها، تحلیل و گفتار را به ابزارهای کارگردان
    می‌دهد (با کش داخلیِ هر مرجع)؛ `asr` تشخیصِ گفتار را روشن می‌کند و `tts_wait` مهلتِ ساختِ صدا را
    (ثانیه) می‌گذارد. `files` = {مرجع: مشخصاتِ فایل} برای فایل‌هایی که در کتابخانهٔ فروشگاه نیستند
    (برداشت‌های «فیلم‌برداری با راهنما»، صدای گویندهٔ همین کار): همان راه و همان سنجش‌ها برایشان کار می‌کند.
    """
    from apps.content import editor_project
    from services.editing import captions, heard as heard_fix, media_cache
    from services.editing import timeline as tl

    language = captions.clean_language(language)
    cache: dict[str, dict | None] = dict(files or {})
    spelled: dict[str, list] = {}               # تصحیحِ املا در هر اجرا فقط یک بار برای هر فایل پرسیده می‌شود

    def describe(ref: str):
        """اطلاعاتِ یک رسانه (مسیر، نوع، مدت، …) با مرجع؛ کش‌شده."""
        if ref in cache:
            return cache[ref]
        try:
            item = editor_project.describe(store, ref)
        except tl.TimelineError:
            cache[ref] = None
            return None
        cache[ref] = item
        return item

    def public(ref: str):
        """نمای عمومیِ رسانه (بدونِ مسیرِ داخلی) برای پروژهٔ ادیتور."""
        item = describe(ref)
        return editor_project.public(item) if item else None

    def spans(ref: str):
        """بازه‌های گفتار/سکوتِ رسانه."""
        item = describe(ref)
        if not item or not item.get("has_audio") or item["kind"] == "image":
            return []
        return media_cache.speech_spans(Path(item["path"]))

    def beats(ref: str):
        """ضرب‌های رسانهٔ صوتی (برای هم‌زمانی با موسیقی)."""
        item = describe(ref)
        if not item or not item.get("has_audio"):
            return {"beats": [], "bpm": None}
        return media_cache.beats(Path(item["path"]))

    def words(ref: str, a: float, b: float):
        """واژه‌های زمان‌دارِ گفتار در بازهٔ `[a, b]` از متنِ تشخیص‌داده‌شده."""
        item = describe(ref)
        if not item or not item.get("has_audio"):
            return []
        # ONE transcript per source file (kept on disk): captions, filler removal and the analysis all slice it, and re-running an
        # edited plan never listens to the same speech again; after silence removal a clip is many pieces, which must not mean many jobs.
        whole = min(float(item.get("duration") or 0) or captions.MAX_SECONDS, float(captions.MAX_SECONDS))
        # Persian keeps the old key (the cache of every earlier run stays valid); another language has its own transcript
        cache_file = media_cache.cache_dir() / f"asr-{media_cache._key(Path(item['path']), 'asr-whole' if language == 'fa' else 'asr-whole-' + language)}.json"
        # املای تصحیح‌شده فایلِ خودش را دارد؛ رونوشتِ خام می‌ماند تا اگر مدلِ متن خاموش بود بارِ بعد فقط همان مرحله تکرار شود
        fixed_file = cache_file.with_name(cache_file.stem + "-spelled.json")
        fixed = spelled.get(str(fixed_file)) or media_cache._read_json(fixed_file)
        words_all = fixed if isinstance(fixed, list) and fixed else media_cache._read_json(cache_file)
        if not (isinstance(words_all, list) and words_all):
            state = captions.status()
            if asr and state.get("waiting"):
                raise captions.waiting_error()           # the server is only off: the step is filled in later (director_fill_task)
            if not asr or not state["ok"]:
                raise captions.CaptionsUnavailable(state["message"] or "تشخیصِ گفتار خاموش است.")
            wav = Path(tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name)
            try:
                captions.extract_audio(item["path"], 0.0, whole, wav)
                heard = captions.transcribe_wav(wav, store=store, language=language)
                words_all = [{"w": w["w"], "s": w["s"], "e": w["e"]} for w in heard.get("words", [])]
                if words_all:
                    media_cache._write_atomic(cache_file, json.dumps(words_all, ensure_ascii=False).encode("utf-8"))
            finally:
                wav.unlink(missing_ok=True)
        if words_all and not fixed:
            words_all, checked = heard_fix.repair(words_all, store=store)
            spelled[str(fixed_file)] = words_all
            if checked:
                media_cache._write_atomic(fixed_file, json.dumps(words_all, ensure_ascii=False).encode("utf-8"))
        lo, hi = float(a), float(b)
        return [{"w": w["w"], "s": round(max(0.0, w["s"] - lo), 3), "e": round(min(hi - lo, w["e"] - lo), 3)}
                for w in words_all if w["e"] > lo and w["s"] < hi]

    def path_of(ref: str):
        """مسیرِ فایلِ رسانه یا None."""
        item = describe(ref)
        return str(item["path"]) if item and item.get("path") else None

    def music_rows(limit: int = 40):
        """The shop's ready music, best-kept first.  Tracks the processing node was asked for are brought up to date first (a finished one joins
        the library by itself); a library with NO music gets the site's own starter tracks (services.audio.starter_music) - so the very first
        automatic edit has a bed to lay under the voice, node on or off."""
        from apps.ai.models import AudioAsset
        from services.audio import starter_music, studio

        for pending in AudioAsset.objects.filter(store=store, kind=AudioAsset.Kind.MUSIC, status__in=(AudioAsset.Status.PENDING, AudioAsset.Status.RUNNING))[:6]:
            try:
                studio.sync(pending)
            except Exception as exc:  # noqa: BLE001 - a stale row must not stop the edit
                logger.info("music row %s not synced: %s", pending.pk, exc)
        if not music_seeded:
            music_seeded.append(1)
            starter_music.ensure_for_store(store)           # seeds an empty library; asks the node for real tracks while the library holds only starters (once per two weeks)
        ready = AudioAsset.objects.filter(store=store, kind=AudioAsset.Kind.MUSIC, status=AudioAsset.Status.READY).order_by("-saved", "-id")
        return list(ready[:limit])

    def find_music(query: str):
        """مرجعِ اولین موسیقیِ فروشگاه (`audio:<id>`) یا None."""
        rows = music_rows(1)
        return f"audio:{rows[0].pk}" if rows else None

    music_seeded: list[int] = []                    # the starter tracks are offered at most once per context (one edit)
    face_seen: dict[str, bool] = {}
    boxes: dict[str, dict] = {}

    def content_box(ref: str):
        """Where the real picture is inside black bars (a phone screen recorded in a landscape frame…), kept next to the other analyses."""
        if ref in boxes:
            return boxes[ref]
        item = describe(ref)
        if not item or item.get("kind") != "video" or not item.get("path") or float(item.get("duration") or 0) <= 2.0:
            boxes[ref] = {}
            return {}
        from services.editing import letterbox

        path = Path(item["path"])
        cache_file = media_cache.cache_dir() / f"box-{media_cache._key(path, 'box1')}.json"
        hit = media_cache._read_json(cache_file)
        if isinstance(hit, dict) and "found" in hit:
            boxes[ref] = hit
            return hit
        found = letterbox.detect(path, float(item["duration"]), size=(int(item["width"]), int(item["height"])) if item.get("width") and item.get("height") else None)
        try:
            media_cache._write_atomic(cache_file, json.dumps(found, ensure_ascii=False).encode("utf-8"))
        except Exception as exc:  # noqa: BLE001 — a cache that cannot be written only costs a second look
            logger.info("box cache not written: %s", exc)
        boxes[ref] = found
        return found

    def look_stats(ref: str, a: float, b: float):
        """آمارِ تصویری (روشنایی، رنگ، …) رسانه در بازهٔ `[a, b]` برای ظاهرِ خودکار."""
        item = describe(ref)
        if not item or item.get("kind") != "video" or not item.get("path"):
            return {}
        from services.editing import analysis
        from services.video import faces

        box = content_box(ref) or {}
        pre = f"crop={box['w']}:{box['h']}:{box['x']}:{box['y']}" if box.get("found") else ""      # exposure of the picture, not of the black bars around it
        with tempfile.TemporaryDirectory(prefix="nm-look-") as work:
            stats = analysis.window_stats(item["path"], max(0.0, float(a)), max(float(a) + 0.5, float(b)), work, tag="look", pre_filter=pre) or {}
            if not stats:
                return {}
            seen, skin = _faces_in_window(Path(work) / "shots", faces)       # a person in THIS shot (the three frames just measured), and the light on the skin
            if seen is None:                                                    # the face model is not here: look the old way, once per video
                if ref not in face_seen:
                    try:
                        face_seen[ref] = bool((faces.in_video(item["path"], work, samples=5) or {}).get("faces"))
                    except Exception:  # noqa: BLE001 — "could not look" must not block the correction
                        face_seen[ref] = False
                seen = face_seen[ref]
            stats["faces"] = 1 if seen else 0
            stats["face_p50"] = round(skin, 1) if skin else None
            stats["height"] = int(item.get("height") or 0)
        return stats

    def rank_music(target: dict, seconds: float):
        """موسیقی‌های فروشگاه را بر اساسِ هدف (حال‌وهوا/تمپو) و مدتِ لازم رتبه می‌دهد؛ اگر آهنگِ خودِ فروشگاه خوب نمی‌خورد، قطعه‌های آمادهٔ سایت هم
        کنارش می‌آید (فروشگاهی که فقط یک آهنگ داشت همان را زیرِ همهٔ ویدیوها می‌گرفت)."""
        from services.editing import music_match

        ranked = _rank_library(target, seconds)
        if (not ranked or ranked[0]["score"] < music_match.GOOD_FIT) and len(music_seeded) < 2:
            from services.audio import starter_music

            music_seeded.append(2)
            if starter_music.ensure_for_store(store, upgrade_on_node=False, beside_own=True)["created"]:
                ranked = _rank_library(target, seconds)
        return ranked

    def _rank_library(target: dict, seconds: float):
        """رتبهٔ آهنگ‌هایی که همین حالا در کتابخانهٔ فروشگاه‌اند."""
        from services.editing import music_match

        cands = []
        for row in music_rows(40):
            ref = f"audio:{row.pk}"
            item = describe(ref)
            if not item:
                continue
            bpm = energy = None
            try:
                b = media_cache.beats(Path(item["path"]))
                bpm = b.get("bpm")
                if b.get("beats") and item.get("duration"):
                    rate = len(b["beats"]) / max(1.0, float(item["duration"]))
                    energy = max(0.0, min(1.0, (rate - 0.6) / 2.4))          # beats per second → 0..1 (a pad ≈ 0.6/s, a driving track ≈ 3/s)
            except Exception:  # noqa: BLE001
                pass
            params = row.params if isinstance(row.params, dict) else {}
            bpm = bpm or params.get("bpm")
            cands.append(music_match.describe_track(ref, row.title, f"{row.text} {row.prompt} {params.get('style', '')}", bpm=bpm, energy=energy,
                                                    duration=float(item.get("duration") or 0), license=row.license))
        return music_match.rank(cands, target, need_seconds=seconds)

    def make_speech(text: str, voice: str):
        """گویندگیِ یک متن را با صدای داده‌شده می‌سازد (از طریقِ استودیوی صدا) و مرجعِ دارایی را برمی‌گرداند."""
        from apps.ai.models import AudioAsset
        from services.audio import node_audio, studio

        voice_id = voice
        if not voice_id:
            usable = [v for v in studio.voices(store) if v.get("available")]
            usable.sort(key=lambda v: (v.get("where") != "site", v.get("name", "")))     # site voices answer in a second
            if not usable:
                from services.editing import captions as _captions

                if _captions.node_registered("voice"):
                    raise StepError("در صف — منتظرِ روشن شدنِ سرورِ پردازش: صدای گوینده روی آن ساخته می‌شود و هر وقت روشن شد خودکار اضافه می‌شود.")
                raise StepError("هیچ صدای گوینده‌ای در دسترس نیست (سرورِ پردازش خاموش است و صدای سایت هم نصب نیست).")
            voice_id = usable[0]["id"]
        try:
            asset = studio.create_speech(store, user, text=text, voice_id=voice_id, title="گویندگیِ کارگردان")
        except studio.StudioError as exc:
            raise StepError(str(exc)) from exc
        except node_audio.NodeAudioError as exc:
            raise StepError(str(exc)) from exc
        end = time.monotonic() + tts_wait
        while asset.status in (AudioAsset.Status.PENDING, AudioAsset.Status.RUNNING) and time.monotonic() < end:
            time.sleep(2.0)
            asset = studio.sync(AudioAsset.objects.get(pk=asset.pk))
        if asset.status != AudioAsset.Status.READY:
            raise StepError(asset.error or "ساختنِ گفتار به‌موقع تمام نشد؛ دوباره امتحان کنید.")
        asset.saved = True
        asset.save(update_fields=["saved", "updated_at"])
        return f"audio:{asset.pk}"

    def make_narration(text: str) -> dict:
        """گویندهٔ تبلیغ با صدای خودِ فروشگاه (پروفایلِ صدا، صدای کلون‌شده، ترتیبِ موتورهای سایت)؛ در کتابخانهٔ صدا می‌ماند.
        خروجی: {"ref","seconds","note"}؛ نشدن ⇒ `StepError` فارسی."""
        from apps.ai.models import AudioAsset
        from services.audio import studio, tts

        try:
            studio.check_allowance(store, len(text) / studio.SPEAKING_CPS)
            provider = tts.get_tts_provider("fa", store)
            with tempfile.TemporaryDirectory(prefix="nm-narration-") as tmp:
                raw = Path(provider.synthesize(text, Path(tmp) / "narration.mp3") or Path(tmp) / "narration.mp3")
                engine = str(getattr(provider, "processor", "") or getattr(provider, "name", ""))
                asset = AudioAsset.objects.create(store=store, created_by=user if getattr(user, "is_authenticated", False) else None, kind=AudioAsset.Kind.SPEECH,
                                                  text=text, prompt=text, title=f"گویندگیِ تبلیغ: {text[:60]}"[:120], engine="narrator",
                                                  voice_label=engine[:60], saved=True)
                try:
                    studio.store_file(asset, raw)
                    asset.save()
                except Exception:
                    asset.delete()
                    raise
        except (tts.TTSError, studio.StudioError) as exc:
            raise StepError(str(exc)) from exc
        plain = re.search(r"piper|edge|translate", engine, re.I)
        return {"ref": f"audio:{asset.pk}", "seconds": float(asset.duration or 0),
                "note": "سرورِ پردازش در دسترس نبود و گوینده با صدای سادهٔ سایت خواند؛ وقتی روشن شد یک بارِ دیگر بسازید تا صدا طبیعی‌تر شود." if plain else ""}

    def make_matte(ref: str, s0: float, s1: float):
        """Cut the subject out of source seconds s0..s1 of a video, on the processing server's GPU (RVM): the same job the editor's «حذف پس‌زمینه»
        button runs, started from here and waited for.  Off → «در صف» (the Director fills the step in when the server comes back)."""
        from apps.content import tasks_editing as te
        from apps.jobs.models import Job

        state = te.matte_status()
        if not state["ok"]:
            if not state.get("node") and captions.node_registered("ffmpeg"):
                raise StepError(captions.WAITING_TEXT)
            raise StepError(state["message"])
        job = Job.objects.create(store=store, type=Job.Type.VIDEO_EDIT, context={"what": "matte", "ref": ref, "origin": "autoedit"})
        out = te.matte_task(job.id, ref, float(s0), float(s1)) or {}
        if out.get("cancelled") or out.get("error") or not out.get("key"):
            raise StepError("جداسازیِ پس‌زمینه انجام نشد: " + str(out.get("error") or "لغو شد")[:160])
        return {"key": out["key"], "s0": float(out.get("s0", s0)), "engine": out.get("engine", "")}

    def make_motion(req: dict):
        """The motion studio renders the scene (the node when it is ready, else the site); only the node being OFF is «در صف» (filled in later)."""
        from apps.motion import director_bridge as bridge

        try:
            return bridge.make_clip(store, user, req)
        except bridge.Waiting as exc:
            raise StepError(str(exc)) from exc
        except bridge.MotionBridgeError as exc:
            raise StepError(str(exc)) from exc

    ctx = Ctx(describe=public, spans=spans, beats=beats, words=words, path_of=path_of, make_speech=make_speech, make_narration=make_narration, find_music=find_music, store=store,
              look_stats=look_stats, rank_music=rank_music, make_matte=make_matte, content_box=content_box, make_motion=make_motion)
    return ctx
