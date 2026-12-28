"""گوینده: متن ⇒ صدای انسان از موتوری که مدیر انتخاب کرده؛ شش موتور با یک رابط (`synthesize(text,
out_path) -> Path`): Piper (آفلاین)، Edge، Azure، OpenAI، ElevenLabs، gTTS و زنجیرهٔ جایگزین
(`ChainTTSProvider`). پیش از هر موتور لایهٔ تلفظِ فارسی (fa_pron) اجرا می‌شود.

The narrator: text in, a human voice out — from whichever engine the admin chose.

Six engines, one interface (`synthesize(text, out_path) -> Path`):

| engine      | where it runs         | Persian voices                       | cost        |
|-------------|-----------------------|--------------------------------------|-------------|
| MOSS-TTS    | processing node (GPU) | default reference voices + cloned    | Apache-2.0  |
| Piper       | this machine, offline | gyro, ganji, amir, reza (male), mana (female) | free |
| Edge TTS    | Microsoft, online     | Farid (male), Dilara (female)        | free        |
| Azure       | Microsoft, API        | the same two, official SLA           | paid        |
| OpenAI-like | any /v1/audio/speech  | multilingual voices                  | paid / self |
| ElevenLabs  | API                   | multilingual voices (eleven_v3)      | paid        |
| gTTS        | Google, online        | none — English only                  | free        |

Which one speaks is decided in the admin (`AudioEngine`, role VOICE): the
active rows are tried in priority order and the next takes over when one
fails, so Piper behind Edge means a video still gets its narration the day
Microsoft is unreachable. `ChainTTSProvider.used` records who actually spoke.

**Where the text goes is part of each engine's contract** (`is_local`). A shop
on «فقط لوکال» only ever reaches Piper; before Piper existed that shop could
not narrate at all, and the privacy page would have been a lie the moment it
could.

Piper's Persian voices were measured, not assumed: four voices, all trained on
CC0 datasets (free for commercial use), synthesised on this 4-core CPU at a
real-time factor of about 0.07 — eight seconds of speech in half a second.
The Persian ones were all male until Mana (MahtaFetrat/Mana-Persian-Piper,
MIT, trained on the CC-0 ManaTTS corpus): measured median pitch 220 Hz — a
female voice — and 24.6 % Whisper character error on shop sentences, against
14.6 % for gyro and 12.5 % for Edge's Dilara. So Dilara stays first for a
female narrator and Mana is what speaks offline or under «فقط لوکال».
"""
from __future__ import annotations

import functools
import itertools
import logging
import re
import wave
from pathlib import Path

from django.conf import settings

from services import egress

from . import engines as engine_registry
from . import fa_pron, pronounce
from .fa_pron.normalize import strip_controls

logger = logging.getLogger(__name__)


class TTSError(Exception):
    """خطای عمومیِ گویندگی."""

    pass


class NothingToSpeakError(TTSError):
    """The text has nothing a voice could say: only punctuation, emoji or a markup tag («...», «؟؟؟», «🙂»).

    Without this check each engine answered in its own way - Piper failed with a wave-module message in English («# channels not
    specified»), another read a short unrelated sound - and the test box showed that to the owner.
    """


NOTHING_TO_SPEAK = "متنی برای خواندن نیست؛ فقط علامت یا شکلک است. چند کلمه بنویسید."


def is_speakable(text: str, language: str = "fa") -> bool:
    """Is there at least one letter or digit left once the text is normalised (emoji, markup and marks are not speech)?"""
    value = text or ""
    if language == "fa":
        try:
            value = fa_pron.normalize_text(value).text
        except Exception:  # noqa: BLE001 - the check must never block a narration the layer cannot read
            pass
    return bool(re.search(r"\w", value))


def require_speakable(text: str, language: str = "fa") -> None:
    """اگر متن چیزی برای گفتن ندارد (فقط علامت/خالی) `NothingToSpeakError` می‌دهد."""
    if not is_speakable(text, language):
        raise NothingToSpeakError(NOTHING_TO_SPEAK)


class BaseTTSProvider:
    """پایهٔ موتورهای گویندگی: نام، محلی‌بودن، پردازنده، صدا، فروشگاه، زبان و گزینهٔ استفاده از لایهٔ
    تلفظ؛ زیرکلاس‌ها `synthesize` را پیاده می‌کنند.
    """

    name = "base"
    # Where the narration text goes. Every engine must answer this, because the
    # data policy layer asks it before the first byte is sent.
    is_local = False
    processor = "نامشخص"
    #: The voice id actually used — reported with the result.
    voice = ""
    #: Whose pronunciation lexicon applies, the language, and whether the Persian pronunciation layer
    #: (services/audio/fa_pron) runs before this engine. Set by get_tts_provider; the settings page turns
    #: ``use_pron`` off to let the owner hear the plain text for comparison.
    store = None
    language = "fa"
    use_pron = True
    #: Set only by the pronunciation test box («try another depth»): one depth for this one recording.
    depth_override = None
    #: «لحن و احساس» (services/audio/tone.py): `ToneSpec` یا None؛ کلیدِ موتور برای نگاشتِ پارامترهای بومی؛ جنسیتِ
    #: صدا (برای تبدیلِ نیم‌پرده به هرتز)؛ و اینکه این شیء خودش لحن را اعمال می‌کند (زنجیره نه؛ زیرموتورهایش می‌کنند).
    tone = None
    tone_engine = ""
    gender = "male"
    applies_tone = True
    #: آخرین لحنی که واقعاً روی خروجی اعمال شد (برای گزارش)
    tone_applied = ""
    #: آنچه سیستمِ پردازش از آخرین برداشت شنید (`listen.heard_of`)؛ None ⇒ این موتور شنیده نمی‌شود
    last_heard = None

    def set_tone(self, spec) -> None:
        """لحنِ این گوینده را تنظیم می‌کند (`ToneSpec` یا None)؛ خنثی/None ⇒ رفتارِ پیشینِ بی‌لحن."""
        self.tone = spec if (spec is not None and getattr(spec, "active", False)) else None

    def _native(self):
        """پارامترهای بومیِ لحن برای این موتور (`tone.Native`)؛ بدونِ لحن ⇒ `Native` خالی."""
        from . import tone as tone_mod

        if self.tone is None:
            return tone_mod.Native()
        return tone_mod.native_for(self.tone_engine or self.name, self.tone, gender=self.gender, base=self._tone_base())

    def _tone_base(self) -> dict:
        """گزینه‌های پایهٔ موتور که نگاشتِ لحن لازم دارد (زیرکلاس‌ها بازنویسی می‌کنند)."""
        return {}

    def _apply_tone(self, path, text: str = ""):
        """پردازشِ باقی‌ماندهٔ لحن را روی فایلِ ساخته‌شده اعمال می‌کند؛ هر مشکلی ⇒ همان فایلِ اصلی. `text`: متنِ خوانده‌شده (ترازِ روشنیِ MOSS).

        فایلِ خروجی همیشه wav است (Piper/MOSS هم wav می‌دهند): برای mp3 ورودی، `<نام>.wav` کنارش نوشته و برگردانده می‌شود.
        """
        spec = self.tone
        if spec is None or not self.applies_tone or not spec.active:
            return path
        from . import tone_dsp

        src = Path(path)
        final = src if src.suffix.lower() == ".wav" else src.with_suffix(".wav")
        tmp = src.with_name(src.stem + ".tone-tmp.wav")
        try:
            done = tone_dsp.apply(src, tmp, spec, self._native(), use_pitch=not self.tone_engine.startswith("clone"),
                                  text=text if isinstance(text, str) else "")
            if Path(done) == tmp and tmp.is_file():
                tmp.replace(final)
                self.tone_applied = spec.label()
                return final
        except Exception as exc:  # noqa: BLE001 — a narration is never lost to the tone layer
            logger.warning("tone layer failed for %s: %s", self.name, exc)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
        return path

    def __init_subclass__(cls, **kwargs):
        """Every engine's ``synthesize`` refuses a text with nothing speakable in it, with one clear Persian message."""
        super().__init_subclass__(**kwargs)
        inner = cls.__dict__.get("synthesize")
        if inner is None or getattr(inner, "_speakable_guard", False):
            return

        @functools.wraps(inner)
        def guarded(self, text, out_path, *args, **kw):
            """لفافِ `synthesize` هر زیرکلاس: نویسه‌های کنترلی را از متن حذف می‌کند (واج‌یابِ Piper را
            می‌شکنند) و بعد متدِ اصلی را صدا می‌زند.
            """
            if isinstance(text, str):
                text = strip_controls(text)          # a NUL / control character is never speech and breaks Piper's phonemiser and SSML
            require_speakable(text, getattr(self, "language", "fa"))
            return self._apply_tone(inner(self, text, out_path, *args, **kw), text)

        guarded._speakable_guard = True
        cls.synthesize = guarded

    def _pron(self, text: str, engine: str, **opts):
        """What the layer hands ``engine`` for ``text``, or None to speak the text unchanged."""
        if not self.use_pron:
            return None
        if self.depth_override and "depth" not in opts:
            opts["depth"] = self.depth_override
        return pronounce.prepare(text, engine, store=self.store, language=self.language, **opts)

    def synthesize(self, text: str, out_path) -> Path:  # pragma: no cover - interface
        """(رابط) متن را به فایلِ صوتی تبدیل می‌کند؛ باید در زیرکلاس پیاده شود."""
        raise NotImplementedError

    def describe(self) -> dict:
        """توصیفِ موتور (نام، صدا، محلی/ابری، پردازنده) برای رابط و گزارش."""
        out = {
            "engine": self.name, "voice": self.voice,
            "local": self.is_local, "processor": self.processor,
        }
        if self.tone is not None:
            out["tone"] = self.tone.label()
        return out


SUPPORTED_LANGUAGES = ("fa", "en")


def voice_for_language(language: str) -> str:
    """Edge voice for a narration language ('fa' or 'en'), from settings."""
    conf = settings.UPMARKET_AI
    if language == "en":
        return conf.get("TTS_VOICE_EN", "en-US-ChristopherNeural")
    return conf.get("TTS_VOICE_FA", conf.get("TTS_VOICE", "fa-IR-FaridNeural"))


def _merge_prosody(profile_kwargs: dict, native: dict) -> dict:
    """سرعت/زیروبمیِ پروفایلِ فروشگاه را با سرعت/زیروبمیِ لحن جمع می‌کند (برای SSML/edge-tts).

    profile_kwargs: خروجیِ `VoiceProfile.as_kwargs()` («+10%»، «-5Hz»)؛ native: `{"rate": درصد, "pitch_hz": هرتز}`.
    خروجی: dict تازه با رشته‌های «+N%» و «+NHz» (هر کدام صفر باشد حذف می‌شود)؛ سقفِ ±۵۰ تا SSML نامعتبر نشود.
    """
    if not native:
        return profile_kwargs

    def number(value, suffix):
        """«+10%» یا «-5Hz» ⇒ عددِ صحیح؛ خالی ⇒ ۰."""
        try:
            return int(str(value).replace(suffix, "").replace("+", "")) if value not in (None, "") else 0
        except ValueError:
            return 0

    out = dict(profile_kwargs)
    rate = max(-50, min(50, number(profile_kwargs.get("rate"), "%") + int(native.get("rate", 0) or 0)))
    pitch = max(-50, min(50, number(profile_kwargs.get("pitch"), "Hz") + int(native.get("pitch_hz", 0) or 0)))
    for key, value, unit in (("rate", rate, "%"), ("pitch", pitch, "Hz")):
        if value:
            out[key] = f"{value:+d}{unit}"
        else:
            out.pop(key, None)
    return out


def _require_output(out: Path, engine: str) -> Path:
    """اگر فایلِ خروجی نیست یا خالی است `TTSError` می‌دهد؛ وگرنه همان مسیر را برمی‌گرداند."""
    if not out.exists() or out.stat().st_size == 0:
        raise TTSError(f"{engine} produced no audio")
    return out


# ------------------------------------------------------------------ Piper


#: Loaded voices, kept for the life of the worker. Loading reads a 63 MB ONNX
#: file and takes about two seconds; a six-scene video would otherwise pay that
#: six times.
_PIPER_CACHE: dict[str, object] = {}


class PiperProvider(BaseTTSProvider):
    """Piper — a VITS voice in ONNX, on this machine's CPU. Offline, free.

    Tuning that matters for naturalness, all overridable per engine row in the
    admin (`options`):

    * `length_scale` — speed. >1 is slower. The shop's voice-profile rate
      scales it.
    * `noise_scale` / `noise_w` — how much the model varies pitch and timing.
      Too low sounds flat and robotic; too high wobbles. Left out, each
      voice uses the values it was tuned at (its own .onnx.json).
    * `sentence_silence` — a real pause between sentences. Piper reads a
      paragraph as one breathless run without it, which is the single most
      "synthetic" thing about it.
    """

    name = "piper"
    is_local = True
    processor = "Piper روی همین سیستم (آفلاین)"
    tone_engine = "piper"

    def __init__(self, model: str, *, options: dict | None = None, rate: int = 0):
        """مدلِ Piper (پیش‌فرض `fa_IR-gyro-medium`)، گزینه‌ها و سرعت را نگه می‌دارد."""
        self.voice = (model or "fa_IR-gyro-medium").removesuffix(".onnx")
        self.options = dict(options or {})
        self.rate = int(rate or 0)

    def _tone_base(self) -> dict:
        """گزینهٔ پایهٔ مکثِ بینِ جمله‌ها برای نگاشتِ لحن."""
        return {"sentence_silence": float(self.options.get("sentence_silence", 0.25))}

    def _load(self):
        """مدل و فایلِ تنظیمِ `.onnx.json` را بارگذاری می‌کند؛ نبودنشان ⇒ `TTSError` با راهنمای نصب."""
        path = engine_registry.piper_model_path(self.voice)
        if not path.exists() or not path.with_suffix(".onnx.json").exists():
            raise TTSError(
                f"مدل صدای Piper «{self.voice}» کامل دانلود نشده — python manage.py audio_setup --voices"
            )
        key = str(path)
        if key not in _PIPER_CACHE:
            try:
                from piper import PiperVoice

                _PIPER_CACHE[key] = PiperVoice.load(str(path))
            except ImportError as exc:
                raise TTSError("piper-tts نصب نیست — pip install piper-tts") from exc
            except Exception as exc:  # noqa: BLE001 — a corrupt or partial model file
                raise TTSError(f"مدل صدای Piper «{self.voice}» باز نشد: {exc}") from exc
        return _PIPER_CACHE[key]

    def _config(self, voice):
        """Synthesis settings: the voice's OWN tuning unless the admin overrode it.

        Each Piper voice ships with the length/noise values it was tuned at
        (the English hfc voices use 0.8 / 0.333; the Persian ones 1.0 / 0.667).
        Forcing one set on every voice made the English narrator 25 % slower
        and wobblier, so an option the admin left out is passed as None and
        Piper uses the voice's own. The shop's speed setting scales whatever
        the base is.
        """
        from piper import SynthesisConfig

        tuned = getattr(voice, "config", None)
        length = self.options.get("length_scale")
        if length is None:
            length = getattr(tuned, "length_scale", None)
        native = self._native().params          # لحن: سرعت و تنوعِ آهنگ از خودِ Piper (length/noise scale)
        total_rate = self.rate + float(native.get("rate", 0) or 0)
        if total_rate:
            # A profile's "+10 %" means faster, i.e. shorter phonemes.
            base = float(length) if length is not None else 1.0
            length = max(0.6, min(1.6, base / (1 + total_rate / 100.0)))

        def option(name):
            """یک گزینهٔ عددی موتور (یا None) را برمی‌گرداند."""
            value = self.options.get(name)
            return None if value is None else float(value)

        noise, noise_w = option("noise_scale"), option("noise_w")
        mul = native.get("noise_mul")
        if mul:
            # variation of the melody: scale the voice's own (or the admin's) noise values, never below/above sane bounds
            # only `noise_scale` (the melody): `noise_w` also changes the DURATIONS, which measured as an unwanted speed
            # change (low-variation tones came out faster) and would fight the explicit rate axis
            tuned_noise = noise if noise is not None else getattr(tuned, "noise_scale", None)
            noise = max(0.2, min(1.2, (float(tuned_noise) if tuned_noise is not None else 0.667) * float(mul)))

        return SynthesisConfig(
            length_scale=None if length is None else float(length),
            noise_scale=noise,
            noise_w_scale=noise_w,
        )

    def _chunks(self, voice, config, text: str):
        """Audio chunks, one per sentence.

        With the pronunciation layer on, the text becomes phonemes (the alphabet this voice was trained on)
        and goes in through Piper's phoneme input: words the lexicon knows are pronounced as the lexicon says,
        every other word is phonemised by espeak-ng exactly as before (measured to be better than our own rules
        for ordinary words, docs/pronunciation/engines-fa.md). Anything that goes wrong falls back to the
        plain text path - a narration is never lost to the layer.
        """
        rendered = self._pron(text, "piper", native_ipa=lambda word: _native_ipa(voice, word))
        if rendered is not None and rendered.ipa_sentences:
            try:
                return list(_phoneme_chunks(voice, config, rendered.ipa_sentences))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Piper phoneme input failed (%s); speaking the plain text", exc)
        if rendered is not None and rendered.depth == "normalize" and rendered.text.strip():
            text = rendered.text          # depth «normalize»: only the text changes, the voice's own front end reads it
        return voice.synthesize(_normalise_persian(text), syn_config=config)

    def synthesize(self, text: str, out_path) -> Path:
        """Write the narration. Returns the path actually written.

        Asked for an .mp3, it writes a .wav next to it instead and returns
        that: Piper's output is PCM, and encoding it to MP3 only to decode it
        again for the polish step would be a lossy generation for nothing.
        """
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        wav = out.with_suffix(".wav")
        silence = float(self._native().params.get("sentence_silence") or self.options.get("sentence_silence", 0.25))
        try:
            voice = self._load()
            config = self._config(voice)
            stream = iter(self._chunks(voice, config, text))
            head = next(stream, None)
            if head is None:
                # raised BEFORE the file is opened: a wave file closed with no frames raises its own English error and hides this one
                raise TTSError("Piper صدایی نساخت (متنی برای خواندن نبود)")
            chunks = itertools.chain([head], stream)          # the rest is still streamed, a long narration is not held in memory
            with wave.open(str(wav), "wb") as handle:
                first = True
                last = None
                for chunk in chunks:
                    if first:
                        handle.setframerate(chunk.sample_rate)
                        handle.setsampwidth(chunk.sample_width)
                        handle.setnchannels(chunk.sample_channels)
                        first = False
                    else:
                        # One pause per sentence boundary: Piper yields one chunk
                        # per sentence.
                        handle.writeframes(
                            b"\x00" * int(chunk.sample_rate * silence)
                            * chunk.sample_width * chunk.sample_channels
                        )
                    handle.writeframes(chunk.audio_int16_bytes)
                    last = chunk
                # A breath after the last word. Piper stops dead on the final
                # phoneme; a person does not, and without it the audio QC
                # (rightly) hears a sentence that was cut off, and the next
                # scene's first word arrives with no gap.
                handle.writeframes(
                    b"\x00" * int(last.sample_rate * max(0.3, silence))
                    * last.sample_width * last.sample_channels
                )
        except TTSError:
            raise
        except Exception as exc:  # noqa: BLE001 — anything else must still fall through the chain
            raise TTSError(f"Piper synthesis failed (voice={self.voice}): {exc}") from exc
        return _require_output(wav, "Piper")


class _PhonemeChunk:
    """The few fields of piper's AudioChunk that PiperProvider.synthesize reads."""

    sample_width = 2
    sample_channels = 1

    def __init__(self, sample_rate: int, pcm: bytes):
        """تکهٔ صدای PCM با نرخِ نمونه‌برداری (مطابقِ رابطِ Piper)."""
        self.sample_rate = sample_rate
        self.audio_int16_bytes = pcm


def _native_ipa(voice, word: str) -> str:
    """The voice's own front end (espeak-ng) for one word, as one string of phoneme symbols."""
    return "".join("".join(sentence) for sentence in voice.phonemize(word)).replace(" ", "")


def _phoneme_chunks(voice, config, sentences):
    """برای هر جمله (آوا) صدای PCM را با Piper تولید می‌کند و تکه‌تکه برمی‌گرداند."""
    import numpy as np

    for sentence in sentences:
        if not sentence.strip():
            continue
        ids = voice.phonemes_to_ids(list(sentence))
        audio = voice.phoneme_ids_to_audio(ids, config)
        if isinstance(audio, tuple):
            audio = audio[0]
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        if peak > 1e-8:
            audio = audio / peak
        pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16).tobytes()
        yield _PhonemeChunk(voice.config.sample_rate, pcm)


def _normalise_persian(text: str) -> str:
    """Letters and punctuation the Persian phonemiser actually knows.

    Arabic kaf/yeh render the same but are different code points, and espeak's
    Persian dictionary is keyed on the Persian ones — "كتاب" with an Arabic
    kaf is spelled out instead of read. Persian digits are left alone; numbers
    were already turned into words by the lexicon before this runs.
    """
    table = str.maketrans({"ك": "ک", "ي": "ی", "ى": "ی", "ة": "ه", "ۀ": "ه‌ی"})
    return (text or "").translate(table)


# ------------------------------------------------------------------- Edge


class EdgeTTSProvider(BaseTTSProvider):
    """Microsoft Edge neural TTS (needs internet). Persian: FaridNeural / DilaraNeural."""

    name = "edge"
    is_local = False
    processor = "مایکروسافت (Edge TTS)"
    tone_engine = "edge"

    def __init__(self, voice=None, profile=None):
        """صدای Edge (و پروفایلِ سرعت/زیر‌بمی) را تنظیم می‌کند."""
        #: A VoiceProfile overrides the voice, because the gender IS the voice —
        #: there are exactly two Persian voices and picking one is the setting.
        self.profile = profile
        if voice:
            self.voice = voice
        elif profile is not None:
            self.voice = profile.voice_id()
        else:
            self.voice = settings.UPMARKET_AI.get("TTS_VOICE", "fa-IR-FaridNeural")

    def synthesize(self, text: str, out_path) -> Path:
        """متن (SSML) را با Edge TTS به فایلِ صوتی تبدیل می‌کند؛ خطای شبکه ⇒ `TTSError`."""
        try:
            import asyncio

            import edge_tts
        except ImportError as exc:
            raise TTSError("edge-tts is not installed — pip install edge-tts") from exc
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        rendered = self._pron(text, "edge")
        if rendered is not None and rendered.text.strip():
            text = rendered.text
        # Prosody only when the shop actually changed something: an unset
        # profile sends the same request an unset provider would, so a default
        # profile costs nothing and cannot change the output.
        tuning = self.profile.as_kwargs() if self.profile is not None else {}
        tuning = _merge_prosody(tuning, self._native().params)       # لحن: سرعت و زیروبمی از SSMLِ خودِ موتور
        try:
            communicate = edge_tts.Communicate(text, self.voice, **tuning)
            asyncio.run(communicate.save(str(out)))
        except Exception as exc:  # network / voice errors
            raise TTSError(f"edge-tts synthesis failed (voice={self.voice}): {exc}") from exc
        return _require_output(out, "edge-tts")


# ------------------------------------------------------------------ Azure


class AzureTTSProvider(BaseTTSProvider):
    """Azure Speech — the paid, contracted version of the Edge voices.

    Same Persian voices as Edge, but with a key, a region, an SLA and SSML
    prosody. `base_url` holds either the region ("westeurope") or a full
    endpoint URL.
    """

    name = "azure"
    is_local = False
    processor = "مایکروسافت (Azure Speech)"
    tone_engine = "azure"

    def __init__(self, engine: engine_registry.Engine, voice: str, profile=None):
        """موتورِ Azure و صدا (پیش‌فرض `fa-IR-FaridNeural`) را نگه می‌دارد."""
        self.engine = engine
        self.voice = voice or "fa-IR-FaridNeural"
        self.profile = profile

    def _endpoint(self) -> str:
        """نشانیِ کاملِ سرویسِ گفتارِ Azure را از `base_url` موتور می‌سازد."""
        base = self.engine.base_url.strip().rstrip("/")
        if base.startswith("http"):
            return base if base.endswith("/v1") else f"{base}/cognitiveservices/v1"
        return f"https://{base}.tts.speech.microsoft.com/cognitiveservices/v1"

    def synthesize(self, text: str, out_path) -> Path:
        """SSML را به Azure می‌فرستد و صدا را می‌نویسد؛ پاسخِ نامعتبر ⇒ `TTSError`."""
        import html

        import requests

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        lang = "-".join(self.voice.split("-")[:2]) or "fa-IR"
        prosody = self.profile.as_kwargs() if self.profile is not None else {}
        prosody = _merge_prosody(prosody, self._native().params)      # لحن: SSML prosody (express-as برای فارسی نیست)
        attrs = " ".join(f'{k}="{v}"' for k, v in prosody.items())
        rendered = self._pron(text, "azure", mode="sub")
        body = rendered.ssml if (rendered is not None and rendered.ssml) else html.escape(text)
        if attrs:
            body = f"<prosody {attrs}>{body}</prosody>"
        ssml = (
            f'<speak version="1.0" xml:lang="{lang}" xmlns="http://www.w3.org/2001/10/synthesis">'
            f'<voice name="{self.voice}">{body}</voice></speak>'
        )
        try:
            response = requests.post(
                self._endpoint(),
                data=ssml.encode("utf-8"),
                headers={
                    "Ocp-Apim-Subscription-Key": self.engine.api_key,
                    "Content-Type": "application/ssml+xml",
                    "X-Microsoft-OutputFormat": "audio-48khz-192kbitrate-mono-mp3",
                    "User-Agent": "UpMarket",
                },
                timeout=self.engine.timeout_s,
            )
        except Exception as exc:  # noqa: BLE001
            raise TTSError(f"Azure TTS unreachable: {exc}") from exc
        if response.status_code != 200:
            raise TTSError(f"Azure TTS {response.status_code}: {response.text[:200]}")
        out.write_bytes(response.content)
        return _require_output(out, "Azure TTS")


# ----------------------------------------------------------------- OpenAI


class OpenAITTSProvider(BaseTTSProvider):
    """Any server that speaks OpenAI's `/v1/audio/speech`.

    OpenAI itself (gpt-4o-mini-tts, which takes a free-text `instructions`
    field for tone), Iranian gateways that proxy it, and self-hosted servers
    that copy the API. The tone instruction lives in the engine's options, so
    "گرم و صمیمی، مثل فروشنده‌ای که محصول را دوست دارد" is an admin setting.
    """

    name = "openai_tts"
    is_local = False
    processor = "API گفتار سازگار با OpenAI"
    tone_engine = "openai_tts"

    def __init__(self, engine: engine_registry.Engine, voice: str, rate: int = 0):
        """موتورِ OpenAI، صدا (پیش‌فرض `onyx`) و سرعت."""
        self.engine = engine
        self.voice = voice or "onyx"
        self.rate = int(rate or 0)

    def synthesize(self, text: str, out_path) -> Path:
        """متن را به APIِ گفتارِ سازگار با OpenAI می‌فرستد و فایل را می‌نویسد."""
        import requests

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        rendered = self._pron(text, "openai", depth="normalize")
        if rendered is not None and rendered.text.strip():
            text = rendered.text
        payload = {
            "model": self.engine.model_name or "gpt-4o-mini-tts",
            "input": text,
            "voice": self.voice,
            "response_format": "mp3",
        }
        instructions = self.engine.options.get("instructions")
        native = self._native().params
        if native.get("instructions") and str(payload["model"]).startswith("gpt-4o"):
            # gpt-4o-mini-tts follows a free-text style instruction: the tone's recipe goes after the admin's own line
            instructions = f"{instructions} {native['instructions']}".strip() if instructions else native["instructions"]
        if instructions:
            payload["instructions"] = instructions
        if self.rate or native.get("speed"):
            payload["speed"] = round(max(0.5, min(1.5, (1 + self.rate / 100.0) * float(native.get("speed", 1.0)))), 2)
        url = self.engine.base_url.rstrip("/") + "/audio/speech"
        try:
            response = egress.post_for_url(
                url, json=payload, timeout=self.engine.timeout_s,
                headers={"Authorization": f"Bearer {self.engine.api_key}"},
            )
        except Exception as exc:  # noqa: BLE001
            raise TTSError(f"OpenAI-compatible TTS unreachable: {exc}") from exc
        if response.status_code != 200:
            raise TTSError(f"OpenAI-compatible TTS {response.status_code}: {response.text[:200]}")
        out.write_bytes(response.content)
        return _require_output(out, "OpenAI TTS")


# ------------------------------------------------------------- ElevenLabs


class ElevenLabsProvider(BaseTTSProvider):
    """ElevenLabs text-to-speech. The most expressive of the lot, and paid.

    Persian needs a multilingual model that covers it (eleven_v3 at the time
    of writing); the model is an admin setting so a newer one is a field edit.
    """

    name = "elevenlabs"
    is_local = False
    processor = "ElevenLabs"
    tone_engine = "elevenlabs"

    def __init__(self, engine: engine_registry.Engine, voice: str):
        """موتورِ ElevenLabs و شناسهٔ صدا."""
        self.engine = engine
        self.voice = voice

    def synthesize(self, text: str, out_path) -> Path:
        """متن را به ElevenLabs (با کلیدِ موتور) می‌فرستد؛ بدونِ صدا ⇒ `TTSError`."""
        import requests

        if not self.voice:
            raise TTSError("شناسه‌ی صدای ElevenLabs در ادمین وارد نشده")
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        base = (self.engine.base_url or "https://api.elevenlabs.io").rstrip("/")
        options = self.engine.options
        rendered = self._pron(text, "elevenlabs", depth="normalize")
        if rendered is not None and rendered.text.strip():
            text = rendered.text
        model_id = self.engine.model_name or "eleven_v3"
        native = self._native().params
        stability, style = float(options.get("stability", 0.5)), float(options.get("style", 0.0))
        if native:
            # لحن: پایداریِ کمتر و سبکِ بیشتر = بیانِ پرنوسان‌تر؛ برچسبِ احساس فقط در eleven_v3 (برچسب‌های صوتی)
            stability, style = float(native.get("stability", stability)), float(native.get("style", style))
            if native.get("tag") and "v3" in model_id:
                text = f"[{native['tag']}] {text}"
        payload = {
            "text": text,
            "model_id": model_id,
            "voice_settings": {
                "stability": stability,
                "similarity_boost": float(options.get("similarity_boost", 0.75)),
                "style": style,
                "use_speaker_boost": bool(options.get("use_speaker_boost", True)),
            },
        }
        try:
            response = egress.post_for_url(
                f"{base}/v1/text-to-speech/{self.voice}?output_format=mp3_44100_128",
                json=payload, timeout=self.engine.timeout_s,
                headers={"xi-api-key": self.engine.api_key},
            )
        except Exception as exc:  # noqa: BLE001
            raise TTSError(f"ElevenLabs unreachable: {exc}") from exc
        if response.status_code != 200:
            raise TTSError(f"ElevenLabs {response.status_code}: {response.text[:200]}")
        out.write_bytes(response.content)
        return _require_output(out, "ElevenLabs")


# ------------------------------------------------------------------ gTTS


class GTTSProvider(BaseTTSProvider):
    """Google Translate TTS. NOTE: does not support Persian ('fa') — validated up front."""

    name = "gtts"
    is_local = False
    processor = "گوگل (Google Translate TTS)"
    tone_engine = "gtts"

    def __init__(self, language=None):
        """زبانِ gTTS را از ورودی یا `TTS_LANGUAGE` تنظیم می‌کند."""
        self.language = language or settings.UPMARKET_AI.get("TTS_LANGUAGE", "fa")
        self.voice = f"gtts-{self.language}"
        try:
            from gtts.lang import tts_langs
        except ImportError as exc:
            raise TTSError("gTTS is not installed — pip install gTTS") from exc
        supported = tts_langs()
        if self.language not in supported:
            raise TTSError(
                f"gTTS does not support language '{self.language}' (Persian is NOT supported). "
                f"Use TTS_PROVIDER=edge for Persian voices."
            )

    def synthesize(self, text: str, out_path) -> Path:
        """با کتابخانهٔ gTTS متن را به mp3 می‌سازد."""
        from gtts import gTTS

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            gTTS(text=text, lang=self.language).save(str(out))
        except Exception as exc:
            raise TTSError(f"gTTS synthesis failed: {exc}") from exc
        return _require_output(out, "gTTS")


# ------------------------------------------------------------------ chain


class ChainTTSProvider(BaseTTSProvider):
    """Several engines, tried in the admin's order until one speaks.

    `used` is the provider that produced the last take. It matters because a
    video narrated by the fallback sounds different from one narrated by the
    primary, and the result must say so rather than let the shop wonder why
    today's voice is not yesterday's.
    """

    name = "chain"
    #: لحن را زیرموتورها اعمال می‌کنند؛ زنجیره دوباره اعمال نمی‌کند (وگرنه دوبار پردازش می‌شد)
    applies_tone = False

    def set_tone(self, spec) -> None:
        """لحن را به همهٔ موتورهای زنجیره می‌دهد تا هر کدام که حرف زد آن را اعمال کند."""
        super().set_tone(spec)
        for provider in self.providers:
            provider.set_tone(spec)

    def __init__(self, providers: list[BaseTTSProvider]):
        """زنجیره‌ای از موتورها به‌ترتیبِ اولویت؛ خالی ⇒ `TTSError`."""
        if not providers:
            raise TTSError("هیچ موتور گوینده‌ای در دسترس نیست")
        self.providers = providers
        self.used: BaseTTSProvider | None = None
        self.failures: list[str] = []
        primary = providers[0]
        self.name = primary.name
        self.voice = primary.voice
        self.processor = primary.processor
        self.is_local = all(p.is_local for p in providers)

    def synthesize(self, text: str, out_path) -> Path:
        """موتورها را به‌ترتیب امتحان می‌کند؛ پس از اولین موفقیت در همین کار همان موتور ادامه می‌دهد تا
        صدای روایت یکدست بماند؛ اگر همه شکست خوردند خطای تجمیعی.
        """
        errors = []
        # Once one engine has spoken in this job, stay with it: a narration
        # that switches voice between scenes is worse than a slower engine.
        order = self.providers
        if self.used is not None:
            order = [self.used] + [p for p in self.providers if p is not self.used]
        for provider in order:
            try:
                result = provider.synthesize(text, out_path)
            except TTSError as exc:
                errors.append(f"{provider.name}: {exc}")
                logger.info("TTS engine %s failed, trying the next: %s", provider.name, exc)
                continue
            if self.used is not None and provider is not self.used:
                self.failures.append(
                    f"صدای «{self.used.name}» در دسترس نبود و «{provider.name}» جایش خواند"
                )
            self.used = provider
            self.last_heard = provider.last_heard
            self.voice = provider.voice
            self.processor = provider.processor
            return result
        raise TTSError(" | ".join(errors) or "هیچ موتوری صدا نساخت")

    def describe(self) -> dict:
        """توصیفِ موتوری که واقعاً صحبت کرد (یا اولی)."""
        speaker = self.used or self.providers[0]
        out = speaker.describe()
        out["fallbacks"] = [p.name for p in self.providers[1:]]
        out["notes"] = list(self.failures)
        return out


# ------------------------------------------------------------------ build


def _profile(store, language: str):
    """پروفایلِ صدای ذخیره‌شدهٔ فروشگاه (`voice_profile`) برای زبان یا None."""
    if store is None:
        return None
    from services.audio.profile import VoiceProfile

    try:
        profile = VoiceProfile.from_store(store, language or "fa")
        profile.validate()
        return profile
    except Exception:  # noqa: BLE001 — a bad saved profile is not a reason to refuse narration
        return None


def build_provider(engine: engine_registry.Engine, language: str, profile=None) -> BaseTTSProvider:
    """One configured engine → a provider for this language."""
    gender = getattr(profile, "gender", "male") or "male"
    rate = getattr(profile, "rate", 0) or 0
    kind = engine.kind
    if kind == "NODE_MOSS":
        from . import node_audio

        chosen = getattr(profile, "preset", "") or ""
        return node_audio.NodeMossProvider(chosen if node_audio.preset(chosen) else engine.voice(language, gender))
    if kind == "PIPER":
        model = engine.voice(language, gender) or engine.model_name
        if language == "fa" and model and not model.startswith("fa_"):
            model = engine.model_name or "fa_IR-gyro-medium"
        return PiperProvider(model, options=engine.options, rate=rate)
    if kind == "EDGE":
        voice = engine.voice(language, gender) or voice_for_language(language)
        return EdgeTTSProvider(voice=voice, profile=profile)
    if kind == "AZURE":
        return AzureTTSProvider(engine, engine.voice(language, gender), profile)
    if kind == "OPENAI_TTS":
        return OpenAITTSProvider(engine, engine.voice(language, gender), rate)
    if kind == "ELEVENLABS":
        return ElevenLabsProvider(engine, engine.voice(language, gender))
    if kind == "GTTS":
        return GTTSProvider(language=language)
    raise TTSError(f"Unknown voice engine '{kind}'")


def _choose_tone(store, profile, tone):
    """لحنِ مؤثرِ یک گوینده: `tone` صریح (ToneSpec/dict) ⇒ لحنِ `profile` (پروفایلِ ذخیره‌شدهٔ فروشگاه یا پروفایلِ در حالِ پیش‌نمایش؛
    وقتی پروفایل هست مرجعِ تصمیم است و لحنِ خالیِ آن یعنی «لحنِ پیش‌فرضی نیست») ⇒ لحنِ پیش‌فرضِ فروشگاه (فقط بدونِ پروفایل) ⇒
    لحنِ «هویتِ کانال» ⇒ هیچ."""
    from . import tone as tone_mod

    if tone is not None:
        return tone if isinstance(tone, tone_mod.ToneSpec) else tone_mod.ToneSpec.from_dict(tone, strict=False)
    if profile is not None and hasattr(profile, "tone_spec"):
        spec = profile.tone_spec()
        if spec.active:
            return spec
    elif store is not None:
        saved = tone_mod.store_default(store)
        if saved.active:
            return saved
    if store is not None:
        try:       # «هویتِ کانال»: وقتی فروشگاه لحنِ پیش‌فرضِ خودش را ندارد، لحنِ ثبت‌شده در هویتِ کانال
            from apps.channel_identity import hooks as identity_hooks

            return identity_hooks.identity_tone(store)
        except Exception:  # noqa: BLE001 — هویتِ کانال اختیاری است
            return None
    return None


def get_tts_provider(language: str | None = None, store=None, *, profile=None, tone=None) -> BaseTTSProvider:
    """The narrator for a language, honouring the admin's order and the store's policy.

    Returns the single provider when only one engine is usable, and a chain
    otherwise. `store` is optional only so the engine-level tests can build a
    provider without a database; every real call site passes one. `profile`
    overrides the store's saved voice profile — the settings page previews a
    profile before the shop saves it. `tone` (a `ToneSpec` or its dict) is the
    emotion/tone of THIS narration; without it the profile's tone and then the
    store's default tone apply, and with none of them the output is unchanged.
    """
    if language is not None and language not in SUPPORTED_LANGUAGES:
        raise TTSError(f"Unsupported TTS language '{language}' — supported: {SUPPORTED_LANGUAGES}")
    language = language or "fa"
    if profile is None:
        profile = _profile(store, language)
    gender = getattr(profile, "gender", "male") or "male"

    # The shop's own cloned voice (Persian): spoken by a processing node and never swapped for
    # another voice — with no node on, narration stops and says why (services.audio.voice_clone).
    clone_id = getattr(profile, "cloned_voice", None)
    if clone_id and language == "fa":
        from . import voice_clone

        cloned = voice_clone.provider_for(store, clone_id)
        # هویتِ صدای کلون‌شده: بدونِ جابه‌جاییِ زیروبمی؛ کلونی که MOSS می‌خواند ترازِ روشنیِ MOSS را هم می‌گیرد (۱۲/۲۲)
        cloned.tone_engine = "clone_moss" if getattr(getattr(cloned, "row", None), "engine", "") == "moss-fa" else "clone"
        if language == "fa":
            cloned.set_tone(_choose_tone(store, profile, tone))
        return cloned

    resolution = engine_registry.resolve(engine_registry.VOICE, store)
    if not resolution.engines:
        if engine_registry.local_only(store):
            raise TTSError(
                "سیاست این فروشگاه «فقط لوکال» است و هیچ گوینده‌ی لوکالی آماده نیست "
                f"({resolution.explain()}). در ادمین «موتورهای صدا» Piper را فعال کنید و "
                "مدلش را با python manage.py audio_setup --voices دانلود کنید؛ یا سیاست را "
                "تغییر دهید."
            )
        raise TTSError(f"هیچ موتور گوینده‌ای آماده نیست: {resolution.explain()}")

    # Engines that actually have a voice for this language and gender go
    # first; the rest stay as a fallback rather than being dropped, because a
    # male voice is better than no narration.
    exact = [e for e in resolution.engines if e.has_voice(language, gender) or e.kind == "GTTS"]
    rest = [e for e in resolution.engines if e not in exact]
    providers = []
    for engine in exact + rest:
        if engine.kind == "GTTS" and language == "fa":
            continue
        if engine.kind == "NODE_MOSS" and language != "fa":
            continue          # the Persian LoRA and Persian reference voices: English stays with the other engines
        if engine.kind == "PIPER" and not engine.voice(language, gender) and language == "en":
            continue
        try:
            built = build_provider(engine, language, profile)
        except TTSError as exc:
            logger.info("Voice engine %s unusable: %s", engine.name, exc)
            continue
        # Whether this engine has a voice of the chosen gender, or would read
        # with its other one — shown on the voice settings page.
        built.exact_voice = engine.kind == "GTTS" or engine.has_voice(language, gender)
        built.store, built.language = store, language
        providers.append(built)
    if not providers:
        raise TTSError(f"هیچ موتوری برای زبان «{language}» صدا ندارد")
    provider = providers[0] if len(providers) == 1 else ChainTTSProvider(providers)
    spec = _choose_tone(store, profile, tone)
    if spec is not None:
        for built in providers:
            built.gender = gender
        provider.set_tone(spec)
    _enforce_policy(provider, store)
    return provider


def speakers(language: str, store=None, *, profile=None) -> dict:
    """Who would read this shop's narration, in order — without saying a word.

    For the voice settings page: the first entry is the voice the shop will
    hear, the rest take over if it fails. `exact` is False for an engine that
    has no voice of the chosen gender (it would read with its other voice),
    which is how a shop learns that a female Persian voice needs the
    internet. Never raises; `error` explains an empty list.
    """
    try:
        provider = get_tts_provider(language, store, profile=profile)
    except TTSError as exc:
        return {"speakers": [], "error": str(exc)}
    chain = provider.providers if isinstance(provider, ChainTTSProvider) else [provider]
    gender = getattr(profile, "gender", None) or getattr(_profile(store, language), "gender", "male")
    female = gender == "female"
    rows = []
    for item in chain:
        # Set by get_tts_provider from the engine row: does it have a voice of
        # this gender, or would it read with its other one?
        exact = bool(getattr(item, "exact_voice", True)) if female else True
        rows.append({**item.describe(), "exact": exact})
    return {"speakers": rows, "error": ""}


def _enforce_policy(provider: BaseTTSProvider, store) -> None:
    """Refuse an external voice when the store said its data stays home.

    The engine resolution already filters external engines for such a store;
    this is the second lock on the same door, for providers built by hand.
    """
    if provider.is_local:
        return
    if not engine_registry.local_only(store):
        return
    raise TTSError(
        f"سیاست این فروشگاه «فقط لوکال» است، ولی صداگذاری از {provider.processor} "
        "استفاده می‌کند و متن نریشن به سرور بیرونی می‌رود. در ادمین «موتورهای صدا» "
        "گوینده‌ی لوکال (Piper) را فعال کنید یا سیاست را تغییر دهید."
    )
