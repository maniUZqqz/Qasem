"""زیرنویسِ خودکار: گفتار ⇐ واژه‌ها ⇐ کلیپ‌های زیرنویس روی تراکِ متن (بند ۲۳٫۴): `words_from_asr`،
`group_words`، `caption_clips`، `extract_...`؛ تشخیصِ گفتار روی سرورِ پردازش (Whisper) انجام می‌شود؛
خطا: `CaptionsUnavailable`.

Auto-captions: speech → words → caption clips on a text track. §23.4 (the CapCut feature)

Three steps, each a plain function so the Celery task and the tests can use them separately:

1. `extract_audio` — the used range of a clip as 16 kHz mono wav (what every recogniser wants).
2. `transcribe_wav` — words with times. The processing node's `voice.asr` first (the GPU PC, when it is online);
   a local faster-whisper only when its model is ALREADY on disk (downloading a model from a Celery thread is how a
   caption button hangs for ten minutes); otherwise a `CaptionsUnavailable` that says what to do.
3. `group_words` + `caption_clips` — cut the word stream into screen-sized lines and turn each into a text clip
   (via `titles.clean`) with per-word times, so the title renderer can highlight the spoken word (karaoke).

**The node's answer is parsed tolerantly.** The recogniser behind `voice.asr` is the PersianAiKit (Vosk) and its JSON has
changed shape before; `words_from_asr` accepts the Vosk shape, Whisper-style `segments[].words`, flat `words`, lists of
partial results and per-segment text without words (spread evenly over the segment — a rough but honest fallback).
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from . import heard as heard_fix, titles
from .errors import TimelineError

logger = logging.getLogger(__name__)

#: Longest range one caption job takes. The node handles long audio, but a ten-minute wait with no progress is
#: not something this panel can show honestly.
MAX_SECONDS = 900

OFFLINE_MESSAGE = (
    "سرور پردازش (رایانهٔ GPU) خاموش است و روی خودِ سایت هم مدلِ تشخیصِ گفتار آماده نیست؛ زیرنویسِ خودکار فعلاً ممکن نیست. "
    "سرور پردازش را روشن کنید و دوباره بزنید، یا اگر ویدیو زیرنویسِ آماده دارد آن را از بخشِ «زیرنویس» وارد کنید."
)


#: a registered processing server that is merely OFF: the work waits in the durable queue instead of failing (apps.compute.park)
WAITING_TEXT = "در صف — منتظرِ روشن شدنِ سرورِ پردازش؛ هر وقت روشن شد خودکار انجام می‌شود."


class CaptionsUnavailable(TimelineError):
    """Speech recognition cannot run now. Always says what to do, in Persian."""


def node_registered(capability: str = "voice") -> bool:
    """Is there a processing server with this ability on record (online or not)? Then «off» means «wait», not «impossible»."""
    try:
        from apps.compute import services as compute

        return bool(compute.known_nodes(capability))
    except Exception:  # noqa: BLE001 — compute app unavailable in this process
        return False


def waiting_error(message: str = WAITING_TEXT, capability: str = "voice") -> CaptionsUnavailable:
    """Raised where the node is needed and off: `Job.mark_failed` sees `node_waiting` and parks the job instead of failing it."""
    exc = CaptionsUnavailable(message)
    exc.node_waiting = capability                      # type: ignore[attr-defined]
    return exc


# ------------------------------------------------------------------ parsing

_TEXT_KEYS = ("word", "w", "text", "token", "content")
_START_KEYS = ("start", "s", "begin", "from", "start_time", "start_s", "offset")
_END_KEYS = ("end", "e", "stop", "to", "end_time", "end_s")
_CHILD_KEYS = ("words", "result", "segments", "results", "utterances", "chunks", "items")


def _seconds(node: dict, keys) -> float | None:
    """اولین کلیدِ موجود از `keys` را به ثانیه برمی‌گرداند (None اگر نبود)."""
    for key in keys:
        for name, factor in ((key, 1.0), (key + "_ms", 0.001)):
            if name in node:
                try:
                    value = float(node[name]) * factor
                except (TypeError, ValueError):
                    continue
                if value == value and value >= 0:
                    return value
    return None


def _text_of(node: dict) -> str:
    """متنِ یک گره از اولین کلیدِ متنیِ موجود."""
    for key in _TEXT_KEYS:
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _walk(node, out: list, depth: int = 0) -> None:
    """ساختارِ تودرتوی خروجیِ ASR را می‌گردد و واژه‌های زمان‌دار را در `out` جمع می‌کند (عمقِ حداکثر ۶)."""
    if depth > 6:
        return
    if isinstance(node, str):
        text = node.strip()
        if text[:1] in "[{":
            try:
                _walk(json.loads(text), out, depth + 1)
            except ValueError:
                pass
        return
    if isinstance(node, list):
        for item in node:
            _walk(item, out, depth + 1)
        return
    if not isinstance(node, dict):
        return
    for key in _CHILD_KEYS:                       # prefer the finest level present, never count two levels
        children = node.get(key)
        if isinstance(children, list) and children:
            _walk(children, out, depth + 1)
            return
    alternatives = node.get("alternatives")
    if isinstance(alternatives, list) and alternatives:
        _walk(alternatives[0], out, depth + 1)
        return
    text, start, end = _text_of(node), _seconds(node, _START_KEYS), _seconds(node, _END_KEYS)
    if not text or start is None or end is None:
        return
    tokens = text.split()
    if len(tokens) <= 1:
        out.append({"w": text, "s": start, "e": max(end, start)})
        return
    # a stretch of text with one time span: spread the words by character count
    end = max(end, start + 0.1 * len(tokens))
    total = sum(len(t) for t in tokens) or 1
    cursor = start
    for token in tokens:
        span = (end - start) * len(token) / total
        out.append({"w": token, "s": cursor, "e": cursor + span})
        cursor += span


def words_from_asr(data) -> list[dict]:
    """The node's `asr.json` (any known shape) → [{"w","s","e"}] sorted by time, seconds rounded to ms."""
    out: list[dict] = []
    _walk(data, out)
    words = [{"w": w["w"].strip(), "s": round(w["s"], 3), "e": round(max(w["e"], w["s"]), 3)} for w in out if w["w"].strip()]
    words.sort(key=lambda w: (w["s"], w["e"]))
    return words


#: واژه‌هایی که مدلِ گفتار دو تکه می‌نویسد: (تکه‌ها) ⇐ شکلِ درست. زیرنویسِ فیلمِ چغر «حد دقل یک ساعت است راحت کنید … یاد داشت کنید» درآمد (۱۴۰۵/۱۰/۰۶)
_SPLIT = {tuple(k.split()): v for k, v in {
    "حد دقل": "حداقل", "حد اقل": "حداقل", "حد اکثر": "حداکثر", "یاد داشت": "یادداشت", "است فاده": "استفاده", "استفا ده": "استفاده", "است علام": "استعلام", "استع لام": "استعلام",
    "بر نامه": "برنامه", "بلا فاصله": "بلافاصله", "هیچ کدام": "هیچ‌کدام", "هم چنین": "همچنین", "هم چنان": "همچنان", "هم کاری": "همکاری", "باش گاه": "باشگاه", "فروش گاه": "فروشگاه",
    "دست گاه": "دستگاه", "آب پاش": "آبپاش", "آب یاری": "آبیاری", "گل خانه": "گلخانه", "کار خانه": "کارخانه", "انعطاف پذیری": "انعطاف‌پذیری", "ثبت نام": "ثبت‌نام",
    "بدن سازی": "بدن‌سازی", "پیاده روی": "پیاده‌روی", "صرفه جویی": "صرفه‌جویی", "نرم افزار": "نرم‌افزار", "وب سایت": "وب‌سایت"}.items()}
#: پسوندی که با نیم‌فاصله به واژهٔ پیش می‌چسبد، و پیشوندِ فعل
_SUFFIX = frozenset("ها های هایی هایم هایت هایش هایمان هایتان هایشان تر ترین ام ات اش".split())
_REST_NEXT = re.compile(r"^(?:کن|می|نمی|داشت|بده|کاف)")


def mend_words(words: list[dict], language: str = "fa") -> list[dict]:
    """واژه‌های دوتکه یکی می‌شوند، «می خورم» نیم‌فاصله می‌گیرد و رقم فارسی می‌شود؛ زمانِ واژه‌ها حفظ می‌شود. ورودی: واژه‌های زمان‌دار، زبان؛ خروجی: همان، تمیزتر.

    فقط متنِ فارسی دست می‌خورد. تکه‌هایی که بینشان مکث (بیش از ۰٫۴ ثانیه) یا نشانه‌گذاری هست، واقعاً دو واژه‌اند."""
    if language == "en" or not any(re.search(r"[\u0600-\u06ff]", w["w"]) for w in words):
        return words
    digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    out: list[dict] = []
    for i, word in enumerate(words):
        w = dict(word)
        if not re.search(r"[A-Za-z]", w["w"]):
            w["w"] = w["w"].translate(digits)
        last = out[-1] if out else None
        if last is not None and w["s"] - last["e"] <= 0.4 and re.search(r"[\u0600-\u06ff]$", last["w"]):
            bare = w["w"].rstrip(".,،؛:!؟?…»)")
            tail, joined = w["w"][len(bare):], _SPLIT.get((last["w"], bare), "")
            if (last["w"], bare) == ("است", "راحت") and not tail and i + 1 < len(words) and _REST_NEXT.match(words[i + 1]["w"]):
                joined = "استراحت"                              # «ساده است، راحت باشید» دو واژه می‌ماند
            elif not joined and (last["w"] in ("می", "نمی") or bare in _SUFFIX) and re.search(r"^[\u0600-\u06ff]", bare):
                joined = f"{last['w']}\u200c{bare}"
            if joined:
                last["w"], last["e"] = joined + tail, w["e"]
                continue
        out.append(w)
    return out


# ----------------------------------------------------------------- grouping

_SENTENCE_END = re.compile(r"[.!?؟…]+[\"'»)\]]*$")
_SOFT_BREAK = re.compile(r"[,،؛;:]+$")
_BARE = re.compile(r"[^\w\u200c]+")


#: واژه‌هایی که به واژهٔ بعدی می‌چسبند: خطِ زیرنویس با این‌ها تمام نمی‌شود («آبپاش، اتصالات و» ⇐ «و» می‌رود سرِ خطِ بعد)
_JOINERS = frozenset("و یا از به با در برای تا که بر بی هر این آن یک اگر چون".split())
#: واژه‌ای که به واژهٔ پیش از خود چسبیده است: خط با آن شروع نمی‌شود («اولین برنامه‌ات / را بساز» ⇐ «اولین / برنامه‌ات را بساز»)
_LEANERS = frozenset("را هم است نیست".split())


def _line_cost(line: list[dict], coming: str, room: int, alone: bool) -> float:
    """چقدر این خط بد است؟ (کمتر = بهتر). ورودی: واژه‌های خط، واژهٔ بعد از آن (خالی = آخرِ جمله)، درازای خطِ پر، آیا جمله فقط همین یک واژه است."""
    text = " ".join(w["w"] for w in line)
    last, comma = line[-1]["w"], bool(_SOFT_BREAK.search(line[-1]["w"]))
    cost = 0.8 + (1 - min(1.0, len(text) / max(1, room))) ** 2
    if coming and _BARE.sub("", last) in _JOINERS:
        cost += 1.5                                   # «اتصالات و |»
    if coming and not comma and _BARE.sub("", coming) in _LEANERS:
        cost += 1.5                                   # «اولین برنامه‌ات | را بساز»
    if len(line) == 1 and not alone:
        cost += 1.2                                   # واژهٔ تنها روی تصویر چشمک می‌زند
    if comma and len(line) >= 2:
        cost -= 0.9
    cost += 1.0 * sum(1 for k, w in enumerate(line[:-1]) if k >= 2 and _SOFT_BREAK.search(w["w"]))
    return cost


def _split_breath(breath: list[dict], ok) -> list[list[dict]]:
    """یک جملهٔ بی‌مکث را به خط‌های هم‌اندازه می‌شکند (بهترین مجموعِ ``_line_cost``؛ نه «هر چه جا شد»). ``ok(line)`` = در یک زیرنویس جا می‌شود."""
    n = len(breath)
    if ok(breath) and not any(_SOFT_BREAK.search(w["w"]) for w in breath[2:-1]):
        return [breath]
    good: dict[tuple[int, int], bool] = {}
    for i in range(n):
        for j in range(i + 1, n + 1):
            good[i, j] = j == i + 1 or ok(breath[i:j])
            if not good[i, j]:
                break
    room = max(len(" ".join(w["w"] for w in breath[i:j])) for (i, j), v in good.items() if v)
    best: list[tuple[float, int]] = [(0.0, 0)] + [(float("inf"), 0)] * n
    for j in range(1, n + 1):
        for i in range(j - 1, -1, -1):
            if not good.get((i, j)):
                break
            nxt = breath[j]["w"] if j < n else ""
            cost = best[i][0] + _line_cost(breath[i:j], nxt, room, n == 1)
            if cost < best[j][0]:
                best[j] = (cost, i)
    out, j = [], n
    while j:
        i = best[j][1]
        out.append(breath[i:j])
        j = i
    return out[::-1]


def group_words(words: list[dict], *, max_chars: int = 32, max_words: int = 7, max_gap: float = 0.7,
                max_dur: float = 4.5, fits=None) -> list[dict]:
    """Words → screen-sized lines: [{"text","s","e","words"}] (absolute seconds, words keep absolute times).

    اول سرِ مکث و آخرِ جمله می‌شکند، بعد هر جمله به خط‌های هم‌اندازه: ترجیحاً سرِ ویرگول، نه بعد از «و/برای»، نه پیش از «را»، و نه یک واژهٔ تنها.
    `fits(text) -> bool`: does this text still fit the caption area of the real frame and font? (`lines_fit`); None = only the counts decide."""

    def ok(line: list[dict]) -> bool:
        """آیا این واژه‌ها با هم یک زیرنویس می‌شوند؟"""
        text = " ".join(w["w"] for w in line)
        return len(line) <= max_words and len(text) <= max_chars and line[-1]["e"] - line[0]["s"] <= max_dur and (not fits or fits(text))

    breaths: list[list[dict]] = []
    for word in words:
        prev = breaths[-1][-1] if breaths else None
        if prev is None or word["s"] - prev["e"] > max_gap or _SENTENCE_END.search(prev["w"]):
            breaths.append([])
        breaths[-1].append(word)
    return [{"text": " ".join(w["w"] for w in line), "s": line[0]["s"], "e": line[-1]["e"], "words": [dict(w) for w in line]}
            for breath in breaths for line in _split_breath(breath, ok)]


#: زیرنویس بیشتر از دو خط نمی‌شود؛ سه خطِ درشت هم تصویر را می‌پوشاند هم زیرِ دکمه‌های اینستاگرام می‌رود (ویدیوی چغر، ۱۴۰۵/۱۰/۰۵)
MAX_LINES = 2


def lines_fit(style: dict, width: int, height: int, lines: int = MAX_LINES):
    """تابعی که می‌گوید یک متن با این سبک، در این قاب، در `lines` خط جا می‌شود یا نه. ورودی: سبک (font، size)، عرض و ارتفاعِ قاب."""
    look = {**DEFAULT_STYLE, **(style or {})}
    font, em = titles.FONTS[look["font"]], float(look["size"]) / 100.0 * float(height)
    wrap = 0.88 * float(width) * 0.97
    return lambda text: titles.estimate_lines(text, em, wrap, font) <= lines


def safe_y(style: dict, bottom: float, lines: int = MAX_LINES, top_limit: float = 0.78) -> float:
    """مرکزِ عمودیِ زیرنویس، طوری که پایینِ خطِ آخرش هم بالای نوارِ پایینِ شبکه بماند. ورودی: سبک، سهمِ نوارِ پایین از قاب؛ خروجی: ۰ تا ۱."""
    look = {**DEFAULT_STYLE, **(style or {})}
    half = float(look["size"]) / 100.0 * titles.FONTS[look["font"]]["line"] * lines / 2
    return round(max(0.5, min(top_limit, 1 - float(bottom) - half - 0.005)), 3)


#: How a caption looks unless the panel's caption style says otherwise.
DEFAULT_STYLE = {
    "font": "vazir", "bold": True, "size": 6.0, "color": "#ffffff", "stroke_color": "#000000", "stroke": 12.0,
    "box": False, "position": "bottom", "hl_color": "#ffd400", "hl_mode": "color", "shadow": 0.0,
}


def caption_clips(groups: list[dict], *, offset: float = 0.0, style: dict | None = None) -> list[dict]:
    """Groups → cleaned text-clip dicts on the timeline (`offset` = where the transcribed range starts there)."""
    merged = {**DEFAULT_STYLE, **{k: v for k, v in (style or {}).items() if v is not None}}
    clips = []
    for i, group in enumerate(groups):
        start = offset + group["s"]
        end = offset + group["e"] + 0.2
        if i + 1 < len(groups):
            nxt = offset + groups[i + 1]["s"]
            if nxt - start >= 0.1:
                end = min(end, nxt)
        end = max(end, start + 0.3)
        words = [{"w": w["w"], "s": round(max(0.0, w["s"] - group["s"]), 3), "e": round(max(0.0, w["e"] - group["s"]), 3)}
                 for w in group["words"]]
        # نقطه و ویرگولِ آخرِ خط روی تصویر نوشته نمی‌شود
        text = heard_fix.screen_text(group["text"])
        if words:
            words[-1]["w"] = heard_fix.screen_text(words[-1]["w"]) or words[-1]["w"]
        clips.append(titles.clean({**merged, "text": text, "at": round(start, 3), "duration": round(end - start, 3),
                                   "words": words, "caption": True, "label": group["text"][:20]}, i))
    return clips


# ---------------------------------------------------------------- recognising

def extract_audio(src, start: float, end: float, out_wav) -> Path:
    """[start, end] seconds of `src` (video or audio) → 16 kHz mono 16-bit wav."""
    from services.video.ffmpeg import FFMPEG, VideoProcessingError, _run

    length = float(end) - float(start)
    if length <= 0.2:
        raise TimelineError("بازهٔ انتخاب‌شده برای زیرنویس خیلی کوتاه است.")
    if length > MAX_SECONDS:
        raise TimelineError(f"زیرنویسِ خودکار برای بازه‌های تا {MAX_SECONDS // 60} دقیقه است؛ قطعه را کوتاه‌تر کنید.")
    out = Path(out_wav)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        _run([FFMPEG, "-y", "-ss", f"{max(0.0, float(start)):.3f}", "-t", f"{length:.3f}", "-i", str(src), "-vn", "-ac", "1",
              "-ar", "16000", "-c:a", "pcm_s16le", str(out)])
    except VideoProcessingError as exc:
        raise TimelineError("صدای این قطعه خوانده نشد؛ شاید فایل صدا ندارد.") from exc
    if not out.exists() or out.stat().st_size < 2000:
        raise TimelineError("این قطعه صدا ندارد، پس چیزی برای زیرنویس کردن نیست.")
    return out


def _local_model_cached() -> bool:
    """Is a faster-whisper model already on this machine? (Never download one from a request.)"""
    try:
        from django.conf import settings

        model = (getattr(settings, "UPMARKET_AI", {}) or {}).get("WHISPER_MODEL", "small")
    except Exception:  # noqa: BLE001
        model = "small"
    roots = [os.environ.get("HF_HOME"), os.path.join(os.path.expanduser("~"), ".cache", "huggingface")]
    for root in filter(None, roots):
        hub = Path(root) / "hub"
        if hub.is_dir() and any(hub.glob(f"models--*faster-whisper-{model}*")):
            return True
    return False


def _local_ready() -> bool:
    """آیا Whisper محلی روی همین ماشین آماده است؟ (خطا ⇒ False)"""
    try:
        from services.audio import transcribe

        ok, _why = transcribe.available()
    except Exception:  # noqa: BLE001
        return False
    return bool(ok and _local_model_cached())


def status() -> dict:
    """What the panel can say BEFORE the user presses the button: {"node": bool, "local": bool, "ok": bool, "message"}."""
    node = False
    try:
        from apps.compute import services as compute

        node = bool(whisper_nodes(compute) or compute.online_nodes("voice"))
    except Exception:  # noqa: BLE001 — compute app unavailable in this process
        node = False
    local = _local_ready()
    waiting = bool(not node and not local and node_registered("voice"))
    return {"node": node, "local": local, "ok": node or local, "waiting": waiting,
            "message": "" if (node or local) else (WAITING_TEXT if waiting else OFFLINE_MESSAGE)}


def _result_words(compute, job) -> list[dict]:
    """واژه‌های زمان‌دار را از فایل‌های خروجیِ کارِ گره می‌خواند."""
    # the job's OWN list of outputs decides (a whisper job answers `transcript.json`, a voice.asr job `asr.json`); the fixed name is the fallback
    names = [str(o.get("name", "")) for o in (job.outputs() or [])]
    pick = next((n for n in ("transcript.json", "asr.json") if n in names), None) or next((n for n in names if n.lower().endswith(".json")), "asr.json")
    path = compute.output_path(job, pick)
    if not Path(path).is_file() and pick != "asr.json":
        path = compute.output_path(job, "asr.json")
    if not Path(path).is_file():
        raise CaptionsUnavailable("سرور پردازش جوابی برنگرداند؛ دوباره تلاش کنید.")
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
    except ValueError as exc:
        raise CaptionsUnavailable("جوابِ سرور پردازش خوانده نشد.") from exc
    return words_from_asr(data)


#: faster-whisper on the card (agent 2.11 and later): word times far better than the PersianAiKit's Vosk, Persian included.  Only used when an
#: online node ADVERTISES the kind, so an older agent (or a site without it) keeps the `voice.asr` path unchanged.
WHISPER_KIND = "asr.transcribe"
WHISPER_PAYLOAD = {"audio": "audio.wav", "language": "fa", "model": "small", "word_timestamps": True, "vad": True}

#: The language of the speech (the brief asks for Persian AND English): Persian is the default and keeps every old behaviour; "en" is English;
#: "auto" lets Whisper detect it (an empty language in the payload).  Only an agent that advertises `caps.asr_languages` containing "auto"
#: (agent 2.24+) is sent "auto" - an older worker would refuse the value, so the site falls back to Persian for it.
LANGUAGES = ("fa", "en", "auto")
LANGUAGE_LABELS = {"fa": "فارسی", "en": "English (انگلیسی)", "auto": "تشخیصِ خودکارِ زبان"}


def clean_language(value, default: str = "fa") -> str:
    """Anything a client sends -> one of LANGUAGES (unknown -> `default`)."""
    v = str(value or "").strip().lower()
    return v if v in LANGUAGES else default


def whisper_payload(nodes, language: str = "fa", store=None) -> dict:
    """The `asr.transcribe` payload.  `model: "auto"` = the BEST Whisper model installed on the node (large-v3-turbo once requirements.d/asr-large.json
    has put it there - far better Persian than `small` for the word-boundary cuts and the subtitles); sent only when EVERY node that may take the job
    advertises `caps.asr_models` (agent 2.19+), because an older agent knows only "small" and would refuse "auto"."""
    payload = dict(WHISPER_PAYLOAD)
    try:
        if nodes and all(isinstance((getattr(n, "capabilities", None) or {}).get("asr_models"), list) for n in nodes):
            payload["model"] = "auto"
    except Exception:  # noqa: BLE001 - the old, safe model name
        pass
    lang = clean_language(language)
    if lang == "auto":
        try:
            detects = bool(nodes) and all("auto" in ((getattr(n, "capabilities", None) or {}).get("asr_languages") or []) for n in nodes)
        except Exception:  # noqa: BLE001
            detects = False
        lang = "" if detects else "fa"             # "" = detect (faster-whisper language=None); an older agent keeps Persian
    payload["language"] = lang
    try:                                            # agent 2.57+: the shop's own names help the model hear them («چغر», not «چقره»)
        if lang == "fa" and store is not None and nodes and all((getattr(n, "capabilities", None) or {}).get("asr_hint") for n in nodes):
            names = heard_fix.hint(store)
            if names:
                payload["hint"] = names
    except Exception:  # noqa: BLE001 - a hint is a help, never a condition
        pass
    return payload


def whisper_nodes(compute) -> list:
    """Online processing servers whose agent advertises `asr.transcribe`."""
    out = []
    try:
        for node in compute.online_nodes("any"):
            kinds = (getattr(node, "capabilities", None) or {}).get("kinds")
            if isinstance(kinds, list) and WHISPER_KIND in kinds:
                out.append(node)
    except Exception:  # noqa: BLE001 — a probe must never cost the caption its voice.asr path
        return []
    return out


def transcribe_wav(wav, *, store=None, on_tick=None, timeout_s: int = 900, language: str = "fa") -> dict:
    """wav → {"words": [{"w","s","e"}], "text": str, "engine": "node"|"local", "language": "fa"|"en"|"auto"}; raises `CaptionsUnavailable`.

    `language`: the speech language ("fa" default, "en", "auto").  The PersianAiKit's `voice.asr` recogniser is Persian-only, so it is only the
    second chance for Persian; English and auto need Whisper (the node's `asr.transcribe`, or the site's own model)."""
    wav = Path(wav)
    language = clean_language(language)
    try:
        from apps.compute import services as compute

        whisper = whisper_nodes(compute)
        nodes = compute.online_nodes("voice")
    except Exception:  # noqa: BLE001
        compute, nodes, whisper = None, [], []

    if nodes or whisper:
        # the Whisper job first (when the card has it), the PersianAiKit's recogniser as the second chance
        attempts = ([(WHISPER_KIND, whisper_payload(whisper, language, store))] if whisper else []) + ([("voice.asr", {"audio": "audio.wav"})] if nodes and language == "fa" else [])
        last: Exception | None = None
        for kind, payload in attempts:
            try:
                job = compute.enqueue(kind, payload, files={"audio.wav": wav}, store=store, origin="video-editor-captions", timeout_s=timeout_s)
                job = compute.wait(job, timeout_s, on_tick=on_tick, patient=True, park_after_s=120)
            except compute.ComputeUnavailable:
                continue
            except getattr(compute, "NodeWaiting", ()):
                raise waiting_error() from None
            except compute.ComputeCancelled as exc:
                raise CaptionsUnavailable("زیرنویسِ خودکار لغو شد.") from exc
            except compute.ComputeTimeout as exc:
                last = CaptionsUnavailable("سرور پردازش در زمانِ مقرر زیرنویس را تمام نکرد؛ بازهٔ کوتاه‌تری را امتحان کنید.")
                last.__cause__ = exc
            except compute.ComputeFailed as exc:
                last = CaptionsUnavailable(f"سرور پردازش نتوانست گفتار را تشخیص بدهد: {exc}")
                last.__cause__ = exc
            else:
                words = mend_words(_result_words(compute, job), language)
                if not words:
                    raise CaptionsUnavailable("در این بخش گفتاری شنیده نشد.")
                return {"words": words, "text": " ".join(w["w"] for w in words), "engine": "node", "via": kind, "language": language}
        if last is not None:
            raise last
        nodes = []

    if _local_ready():
        from services.audio import transcribe

        try:
            heard = transcribe.transcribe(wav, language=None if language == "auto" else language)
        except transcribe.TranscriptionUnavailable as exc:
            raise CaptionsUnavailable(str(exc)) from exc
        words = mend_words([{"w": w.text, "s": round(w.start, 3), "e": round(w.end, 3)} for seg in heard.segments for w in seg.words], language)
        if not words:
            raise CaptionsUnavailable("در این بخش گفتاری شنیده نشد.")
        return {"words": words, "text": " ".join(w["w"] for w in words), "engine": "local", "language": language}

    if node_registered("voice"):
        raise waiting_error()
    raise CaptionsUnavailable(OFFLINE_MESSAGE)


# ------------------------------------------------------------------ the soft copy (a separate subtitle file next to the export)


def soft_cues(project: dict) -> list[dict]:
    """The caption lines of a project as `[{start, end, text}]` in timeline seconds (the clips of the «زیرنویس» text tracks), for an .srt that
    travels beside the video: some networks (YouTube, Aparat, Telegram players) take their own subtitle file and let the viewer switch it off."""
    out: list[dict] = []
    for track in (project or {}).get("tracks") or []:
        if track.get("kind") != "text" or not track.get("caption") or track.get("muted"):
            continue
        for clip in track.get("clips") or []:
            text = str(clip.get("text") or "").replace("\r", "").strip()
            try:
                at, dur = float(clip.get("at")), float(clip.get("duration"))
            except (TypeError, ValueError):
                continue
            if text and dur > 0.05 and at >= 0:
                out.append({"start": round(at, 3), "end": round(at + dur, 3), "text": text})
    out.sort(key=lambda c: (c["start"], c["end"]))
    return out


def write_soft_srt(project: dict, dest) -> Path | None:
    """Write `dest` (.srt, UTF-8 with BOM) from the project's caption lines; None when it has none."""
    from services.video import subtitles

    cues = soft_cues(project)
    if not cues:
        return None
    return subtitles.write_srt([subtitles.Cue(i + 1, c["start"], c["end"], c["text"]) for i, c in enumerate(cues)], dest)


def burned_in(project_export: dict | None) -> bool:
    """Do the captions go INTO the picture?  The default is yes; `export.captions == "soft"` keeps the picture clean and the subtitles travel
    only as the .srt beside the video (YouTube, Aparat and the Telegram players take their own file and let the viewer switch it off)."""
    return str((project_export or {}).get("captions") or "burn") != "soft"


def strip_burned(timeline) -> int:
    """Take the caption text tracks out of `timeline` (a soft-captions export); returns how many tracks went.  Titles and other text stay."""
    keep = [t for t in timeline.tracks if not (t.kind == "text" and getattr(t, "caption", False))]
    gone = len(timeline.tracks) - len(keep)
    if gone:
        timeline.tracks = keep
    return gone
