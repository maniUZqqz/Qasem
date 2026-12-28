"""تبدیلِ گفتارِ نوشته‌شدهٔ یک صحنه به صدایی که منتشر می‌شود (بند ۷): سه قولِ بند ۷ — طولِ صدا با صحنه
جور باشد (`estimate_seconds`، `fits`، `tighten`)، گفتار ساخته (`narrate_scene`) و منتشر (`_publish`)
شود.

Turning one scene's written narration into the audio that ships. §7.

The three promises §7 makes, and where each one is kept:

* **«طول صدای هر صحنه با طول واقعی همان قطعه جور می‌شود — وسط جمله قطع نمی‌شود».**
  Kept by shortening the *text* before synthesis, not by cutting the audio
  after. Speeding a sentence up past about 1.25× stops sounding like a person,
  and trimming it cuts a word in half. Rewriting one sentence shorter is the
  only fix that leaves a listenable result, so `tighten` runs first, from a
  code-side estimate that costs nothing.
* **«برای صحنه‌های بدون حرف، سکوت می‌گذاریم نه صدای الکی».**
  A scene with no narration gets real silence of exactly the right length and
  is not scored — running QC on silence and reporting «شنیده شدن: ۰» would be
  flagging the thing we deliberately did.
* **«اگر بد بود، دوباره ساخته می‌شود».**
  Kept below, with one rule worth naming: **the best attempt wins, not the last
  one.** A retry can come out worse than what it replaced, and a loop that
  keeps whatever it finished with will sometimes ship the worse take after
  paying for two.

Order of operations, cheapest first: estimate, tighten if needed, synthesise,
fit, score, filter-repair, resynthesise. Everything before the last step is
free or nearly so.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from services.video.ffmpeg import (
    FFMPEG,
    _run,
    VideoProcessingError,
    fit_audio,
    make_silence,
    normalize_audio,
    probe_duration,
)

from . import lexicon, listen, polish, qc
from .tts import TTSError

logger = logging.getLogger(__name__)

#: حرف در ثانیهٔ گفتارِ فارسی. از روی ۲۲ برداشتِ واقعیِ همین صدا اندازه گرفته شده (۷٫۹ تا ۱۲٫۸؛ میانگین ۹٫۶). عددِ قبلی ۱۲٫۵ بود و
#: جملهٔ ۷ ثانیه‌ای را ۵ ثانیه حساب می‌کرد؛ نتیجه‌اش بریده شدنِ آخرِ جمله در فیلمِ خبرِ چغر بود (سناریوی ۲۵، ۱۴۰۵/۱۰/۰۶).
SPEAKING_CPS = 9.5
#: همان برای متنِ انگلیسی
SPEAKING_CPS_EN = 14.5
#: متن طوری کوتاه می‌شود که با همین تندیِ کم جا شود؛ فاصله‌اش تا MAX_TEMPO ذخیره‌ای است برای گوینده‌ای که کندتر از میانگین می‌خواند
CALM_TEMPO = 1.12
#: آخرین راه، وقتی متن دیگر کوتاه نمی‌شود: تندتر خواندن از بریدنِ واژهٔ آخر بهتر است
LAST_TEMPO = 1.5
#: تندیِ پذیرفتنیِ خواندنِ خبر. متنِ خبر را مدل بازنویسی نمی‌کند («در فهرستِ تیمِ لهستانی» شده بود «در تیمِ لهستان»؛ یعنی خبرِ نادرست)،
#: پس کمی تندتر خوانده می‌شود، مثلِ گویندهٔ خبر
NEWS_TEMPO = 1.4
#: چند بار متن از روی طولِ واقعیِ صدا دوباره کوتاه و خوانده می‌شود
MAX_REWRITES = 2

#: How much `fit_audio` may compress before it stops sounding human. Matches the
#: default there; named here because it is the number that decides whether a
#: scene needs tightening at all.
MAX_TEMPO = 1.25

#: Two takes. A third has never turned a bad voice into a good one in practice —
#: the same engine says the same sentence the same way — and each costs the shop
#: a wait.
MAX_ATTEMPTS = 2


@dataclass
class SceneAudio:
    """What one scene's narration became, and everything worth reporting."""

    path: Path
    spoken_text: str = ""
    #: متنِ فارسیِ همان چیزی که خوانده شد (پیش از تبدیل به شکلِ گفتاری)؛ زیرنویس و پنل باید همین را نشان بدهند
    written_text: str = ""
    silent: bool = False
    attempts: int = 0
    report: qc.AudioQCReport | None = None
    warnings: list[str] = field(default_factory=list)
    tightened: bool = False
    #: آنچه از برداشتِ برگزیده شنیده شد (`listen.heard_of`)؛ None ⇒ موتور شنیده نمی‌شود
    heard: dict | None = None

    @property
    def score(self) -> float:
        """امتیازِ کیفیتِ صدای صحنه از گزارشِ QC؛ −۱ اگر داوری نشده."""
        if self.report is None or not self.report.judged:
            return -1.0
        return self.report.overall

    def as_dict(self) -> dict:
        """نتیجهٔ صدای صحنه را به dict (برای API/ذخیره) تبدیل می‌کند."""
        return {
            "silent": self.silent,
            "attempts": self.attempts,
            "tightened": self.tightened,
            "heard": self.heard,
            "warnings": self.warnings,
            "qc": self.report.as_dict() if self.report else None,
        }


_DIGITS = re.compile(r"\d+")
_WORD_CHAR = re.compile(r"[^\W_]")
_MARK = re.compile("[\u064b-\u0655\u0670]")
_LATIN = re.compile(r"[A-Za-z]")


def count_letters(text: str) -> int:
    """شمارِ حرف‌هایی که واقعاً گفته می‌شود: بی اعراب و نشانه‌گذاری، و هر عدد به اندازهٔ شکلِ گفته‌شده‌اش («۲۳» = «بیست و سه»)."""
    def said(m: re.Match) -> str:
        """عدد به حروف؛ عددِ خیلی بزرگ همان رقم‌ها می‌ماند."""
        try:
            return lexicon.spell_number(int(m.group(0)))
        except (ValueError, OverflowError):
            return m.group(0)

    return len(_WORD_CHAR.findall(_DIGITS.sub(said, _MARK.sub("", text or ""))))


def speaking_rate(text: str) -> float:
    """حرف در ثانیه برای زبانِ همین متن (فارسی یا انگلیسی)."""
    letters = _WORD_CHAR.findall(text or "")
    return SPEAKING_CPS_EN if letters and len(_LATIN.findall(text)) > 0.6 * len(letters) else SPEAKING_CPS


def estimate_seconds(text: str) -> float:
    """How long this will take to say, without asking the voice engine."""
    return count_letters(text) / speaking_rate(text)


def letter_budget(text: str, target_duration: float) -> int:
    """بیشترین شمارِ حرفی که آرام در این صحنه گفته می‌شود. ورودی: متن (برای زبانش)، طولِ صحنه؛ خروجی: عدد."""
    return max(12, int(target_duration * CALM_TEMPO * speaking_rate(text)))


def fits(text: str, target_duration: float) -> bool:
    """Will this fit the scene window without being rushed or cut?

    مرز همان تندیِ طبیعی (MAX_TEMPO) است: جمله‌ای که فقط چند حرف بلندتر است دست نمی‌خورد، چون هر کوتاه کردن چیزی از معنا کم می‌کند
    («زانو را به سمتِ سینه بیاورید» شده بود «زانو را بیاورید»)."""
    return target_duration <= 0 or count_letters(text) <= target_duration * tempo_limit(text) * speaking_rate(text)


def tempo_limit(text: str) -> float:
    """تندترین خواندنی که هنوز طبیعی است: برای جملهٔ خبر (با «به گزارشِ …») `NEWS_TEMPO`، برای بقیه `MAX_TEMPO`."""
    return NEWS_TEMPO if _CREDIT.match(text or "") else MAX_TEMPO


TIGHTEN_SYSTEM = (
    "You shorten Persian narration lines for short advertising videos. "
    "You answer with a single valid JSON object and nothing else. "
    "You never add a claim, a price, or a feature that is not already in the "
    "original line."
)


def build_tighten_prompt(text: str, max_seconds: float, max_letters: int) -> str:
    """پرامپتِ «این جملهٔ گفتار را کوتاه کن تا در `max_seconds` ثانیه / `max_letters` حرف جا شود» برای مدل."""
    return (
        "Shorten this Persian narration line so it can be spoken calmly in "
        f"{max_seconds:.1f} seconds — at most {max(4, int(max_letters / 4.3))} words and about {max_letters} letters "
        "(spaces excluded).\n\n"
        f"Original line:\n{text}\n\n"
        "Rules:\n"
        "- Persian only. Keep the same meaning and the same selling point.\n"
        "- Keep the product name, any number that was already there, and the news source at the start («به گزارشِ …») if there is one.\n"
        "- Remove filler, politeness and adverbs («به آرامی»، «حتماً») first. An instruction keeps what is moved or done, to where, and for how long.\n"
        "- It must be a complete sentence, not a fragment.\n"
        "- Do not invent anything that was not in the original.\n\n"
        'Answer exactly: {"text": "..."}'
    )


_UNIT = re.compile(r"[^.!؟?؛;،,\n]+[.!؟?؛;،,\n]*")
_SENTENCE_END = re.compile(r"[.!؟?؛;\n]\s*$")
#: بندی که با این‌ها شروع شود بی بندِ قبلی معنا ندارد
_LEANING = re.compile(r"^(?:و|که|تا|چون|زیرا|اما|ولی|بلکه|یا|پس|سپس|هم|نیز|بنابراین|این|آن|آنها|همان|همین(?! (?:حالا|امروز|الان|امشب)))\b")
#: بندی که با این‌ها شروع شود بی بندِ بعدی معنا ندارد («اگر تیم ببرد، …»)
_OPENING = re.compile(r"^(?:اگر|وقتی|هنگامی که|زمانی که|در صورتی که|در حالی که|با اینکه|هرچند|هرگاه)\b")
#: بندِ قیدیِ اولِ جمله («برای رسیدن به هدف، …»)؛ بی آن هم جمله کامل است. بندی که این‌طور شروع نشود نهادِ جمله است و حذف نمی‌شود
_ASIDE = re.compile(r"^(?:برای|با|در|از|پس از|بعد|قبل|پیش|هنگام|موقع|امروز|امسال|همیشه|بدون|علاوه|به (?:کمک|لطف|جای|دلیل))\b")
#: فعل‌های گذشته‌ای که بند رویشان تمام می‌شود («… قهرمانِ جهان شدند،»)؛ بقیه را `phrases.is_verb` می‌شناسد
_PAST = re.compile(r"^(?:ن)?(?:کرد|شد|بود|گرفت|رسید|رفت|داد|زد|آورد|برد|باخت|یافت|گفت|خورد|شکست)(?:م|ی|یم|ید|ند)?$")
#: منبعِ خبر؛ هر چه کوتاه شود این می‌ماند
_CREDIT = re.compile(r"^\s*(?:به گزارشِ?|به نقل از)\s[^،,.]{2,30}[،,:]\s*")


def whole_part(text: str, max_letters: int) -> str:
    """نخستین تکهٔ کاملِ متن که صحنه را پر می‌کند (وگرنه بلندترینشان)، بی کمکِ مدل. ورودی: متن، سقفِ حرف؛ خروجی: تکه، یا '' اگر تکهٔ سالمی نبود.

    فقط سرِ نشانه‌گذاری می‌بُرد و تکه باید به آخرِ جمله یا به فعل برسد («همین حالا با چغر شروع کنید.» از «برای رسیدن به هدف، همین حالا …»). منبعِ خبر همیشه می‌ماند."""
    from apps.thumbs.phrases import is_verb

    credit = _CREDIT.match(text or "")
    lead = credit.group(0).strip() + " " if credit else ""
    units = [u.strip() for u in _UNIT.findall((text or "")[credit.end() if credit else 0:]) if u.strip()]
    room, best = max_letters - count_letters(lead), ""
    closed = [bool(_SENTENCE_END.search(u) or (w := u.rstrip(" .!؟?؛;،,").split()) and (is_verb(w[-1]) or _PAST.match(_MARK.sub("", w[-1])))) for u in units]
    for a in range(len(units)):
        if a and (_LEANING.match(units[a]) or not (closed[a - 1] or _ASIDE.match(units[a - 1]))):
            continue
        for b in range(a, len(units)):
            last = units[b].rstrip(" .!؟?؛;،,")
            if a == b and b < len(units) - 1 and _OPENING.match(units[a]) and not _SENTENCE_END.search(units[b]):
                continue
            if not last or not (closed[b] or b == len(units) - 1):
                continue
            part = " ".join(units[a:b + 1]).rstrip(" ؛;،,")
            if len(part.split()) >= 3 and count_letters(best) < count_letters(part) <= room:
                best = part
        if count_letters(best) >= room / 2:
            break                              # حرفِ اصلی معمولاً اول گفته می‌شود؛ تکهٔ بعدی فقط وقتی که اولی نبود یا خیلی کوتاه بود
    if not best:
        return ""
    return lead + (best if best[-1] in ".!؟?" else best + ".")


def tighten(text: str, target_duration: float, *, store=None, job=None, max_letters: int = 0) -> tuple[str, bool]:
    """Rewrite one line short enough to fit. Returns (text, was_tightened).

    اول مدل جمله را کوتاه می‌نویسد؛ جوابی که باز بلند باشد، منبعِ خبر را انداخته باشد یا عددِ تازه آورده باشد پذیرفته نمی‌شود و `whole_part` جایش را می‌گیرد.
    `max_letters` را `narrate_scene` می‌دهد، وقتی طولِ واقعیِ صدا را اندازه گرفته است. جملهٔ خبر هرگز به مدل داده نمی‌شود: یا یک بندِ کاملِ خودش
    می‌ماند (`whole_part`)، یا همان می‌ماند و تندتر خوانده می‌شود.

    Never raises and never returns something longer than what it was given. A
    voice job that dies because the shortening model was unreachable would be a
    worse outcome than a slightly rushed sentence, so every failure path here
    returns the original text and lets the QC axes report the consequence.
    """
    if not max_letters and fits(text, target_duration):
        return text, False

    max_letters = max_letters or letter_budget(text, target_duration)
    budget = max_letters / speaking_rate(text)
    if _CREDIT.match(text):
        shorter = whole_part(text, max(max_letters, int(target_duration * NEWS_TEMPO * speaking_rate(text))))
        return (shorter, True) if shorter and count_letters(shorter) < count_letters(text) else (text, False)
    parsed = None
    try:
        from apps.ai.models import AIRequest
        from apps.ai.services import recorded_json_call
        from services.ai.gateway import text_provider
        from services.ai.router import TASK_REASONING, models_for

        parsed, _ = recorded_json_call(
            job=job,
            store=store,
            task_type=AIRequest.TaskType.REASONING,
            prompt_id="narration_tighten",
            prompt_version="3",
            provider=text_provider(store),
            models=models_for(TASK_REASONING),
            prompt=build_tighten_prompt(text, budget, max_letters),
            system=TIGHTEN_SYSTEM,
            validate=lambda parsed: (
                bool(str((parsed or {}).get("text", "")).strip()),
                ["فیلد text خالی است"],
            ),
            validation_message="مدل خط کوتاه‌شده را برنگرداند",
        )
    except Exception as exc:  # noqa: BLE001 — shortening is an optimisation
        logger.info("Could not tighten narration: %s", exc)

    shorter = str((parsed or {}).get("text", "") or "").strip()
    if shorter and _CREDIT.match(text) and not _CREDIT.match(shorter):
        shorter = ""
    if set(_DIGITS.findall(shorter)) - set(_DIGITS.findall(text)):
        shorter = ""
    # A model that returns the same line, a longer one, or one that still does
    # not fit has not helped: the longest whole piece that fits takes its place.
    if not shorter or count_letters(shorter) > max_letters * 1.05:
        shorter = whole_part(shorter, max_letters) or whole_part(text, max_letters) or shorter
    if not shorter or count_letters(shorter) >= count_letters(text):
        return text, False
    return shorter, True


def fit_script(scenes: list[dict], *, store=None, job=None) -> list[dict]:
    """گفتارِ هر صحنهٔ فیلم‌نامهٔ تازه را همان موقعِ نوشتن به طولِ صحنه می‌رساند (درجا)، تا مالک متنِ نهایی را در پنل ببیند.

    ورودی: صحنه‌ها (`narration`، `duration`)؛ خروجی: شرحِ اصلاح‌ها برای `parsed["repairs"]`."""
    fixes = []
    for position, scene in enumerate(scenes, start=1):
        said = str(scene.get("narration") or "").strip()
        shorter, changed = tighten(said, float(scene.get("duration") or 0), store=store, job=job) if said else (said, False)
        if changed:
            scene["narration"] = shorter
            fixes.append({"scene": position, "fix": f"گفتار از صحنه بلندتر بود و کوتاه شد؛ متنِ قبلی: «{said}»"})
    return fixes


def _without_breath(raw: Path, seconds: float, work: Path, name: str) -> Path:
    """دنبالهٔ بی‌حرفِ آخرِ جمله (نفس، خش‌خش) را می‌بُرد تا صدا کمتر تند شود؛ ۸۰ هزارمِ ثانیه با محوِ نرم می‌ماند. چیزی برای بریدن نبود یا نشد ⇒ همان فایل."""
    end = qc.speech_end(raw, work)
    if end is None or end < 0.5 or seconds - end < 0.12:
        return raw
    keep = end + 0.08
    out = work / name
    try:
        _run([FFMPEG, "-y", "-i", str(raw), "-af", f"atrim=0:{keep:.3f},afade=t=out:st={end:.3f}:d=0.08", str(out)])
    except VideoProcessingError as exc:
        logger.info("The breath at the end was not trimmed: %s", exc)
        return raw
    return out


def _synthesize(tts, text: str, out_path: Path) -> Path:
    """با `tts` متن را در `out_path` به صدا تبدیل می‌کند (پوشهٔ مقصد را می‌سازد) و مسیر را برمی‌گرداند."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    return Path(tts.synthesize(text, out_path))


def narrate_scene(
    *,
    tts,
    text: str,
    target_duration: float,
    out_path,
    work_dir,
    store=None,
    job=None,
    scene_label: str = "",
    max_attempts: int = MAX_ATTEMPTS,
    score: bool = True,
) -> SceneAudio:
    """One scene's narration: spoken form, fitted length, scored, repaired.

    Never raises for a quality reason. The only exception that escapes is a TTS
    failure on the *first* attempt, because at that point there is no audio at
    all and pretending otherwise would put a silent gap in the middle of a
    finished video without telling anyone.
    """
    out_path = Path(out_path)
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    label = scene_label or out_path.stem

    # --- silence, on purpose ---------------------------------------------
    if not (text or "").strip():
        make_silence(target_duration, out_path)
        return SceneAudio(path=out_path, silent=True)

    # --- what the voice should actually say -------------------------------
    # متنِ نوشته‌شده کوتاه می‌شود، نه شکلِ گفتاری‌اش: زیرنویس باید همان جمله را با املای درست نشان بدهد
    written, was_tightened = tighten(text.strip(), target_duration, store=store, job=job)
    spoken = lexicon.apply(written, store)

    result = SceneAudio(path=out_path, spoken_text=spoken, written_text=written, tightened=was_tightened)
    unresolved = lexicon.unresolved_latin(spoken, store)
    if unresolved:
        from .fa_pron.latin import speak_latin

        result.warnings.append(
            "تلفظِ این نام‌ها ثبت نشده و گوینده آن‌ها را این‌طور می‌خواند؛ اگر درست نیست، در «تلفظ‌های فروشگاه» بنویسید: "
            + "، ".join(f"{w} ⇐ «{speak_latin(w)[0]}»" for w in unresolved[:5])
        )

    best: tuple[float, Path, qc.AudioQCReport | None] | None = None
    rewrites = attempt = 0
    ears: dict[int, dict | None] = {}
    best_take = 0

    while attempt < max_attempts + rewrites:
        attempt += 1
        result.attempts = attempt
        raw = work / f"{out_path.stem}_take{attempt}.mp3"
        try:
            # The engine may write a different file than asked (Piper writes
            # PCM .wav rather than encoding an .mp3 it would only decode again).
            raw = _synthesize(tts, spoken, raw)
        except TTSError:
            if best is None:
                raise
            # A later take failing is survivable: an earlier one exists.
            logger.info("Narration take %s failed for %s", attempt, label)
            break
        ears[attempt] = getattr(tts, "last_heard", None)
        # Studio polish before anything measures it: rumble out, sibilance
        # tamed, level to target, 48 kHz. QC then scores the voice the viewer
        # will actually hear, not the engine's raw output.
        raw = polish.maybe_polish(raw, work / f"{out_path.stem}_polished{attempt}.wav")

        raw_seconds = probe_duration(raw)
        if raw_seconds > target_duration:
            calm = _without_breath(raw, raw_seconds, work, f"{out_path.stem}_trim{attempt}.wav")
            if calm != raw:
                raw, raw_seconds = calm, probe_duration(calm)
        limit = tempo_limit(written)
        too_long = raw_seconds > target_duration * limit + 0.05
        if too_long and best is not None:
            break                              # برداشتِ سالمی داریم؛ برداشتِ بلندتر جایش را نمی‌گیرد
        if too_long and rewrites < MAX_REWRITES:
            # این گوینده کندتر از برآورد خواند: متن به اندازهٔ سرعتِ واقعیِ خودش کوتاه و دوباره خوانده می‌شود، نه بریده
            room = int(count_letters(written) * target_duration * CALM_TEMPO / raw_seconds)
            shorter, changed = tighten(written, target_duration, store=store, job=job, max_letters=max(12, room))
            if changed:
                rewrites += 1
                written, spoken = shorter, lexicon.apply(shorter, store)
                result.written_text, result.spoken_text, result.tightened = written, spoken, True
                continue
        if too_long:
            result.warnings.append(
                f"نریشن {label} ({raw_seconds:.1f} ثانیه) از پنجره‌ی صحنه "
                f"({target_duration:.1f} ثانیه) بلندتر است و تندتر خوانده می‌شود؛ متنش را کوتاه‌تر کنید"
            )

        candidate = work / f"{out_path.stem}_fit{attempt}.m4a"
        fit_audio(raw, candidate, target_duration, max_tempo=LAST_TEMPO if too_long else limit)

        if not score:
            _publish(candidate, out_path)
            _note_heard(result, ears.get(attempt), label)
            return result

        report = qc.check(candidate, work, text=spoken, store=store)

        # Filters first: the two axes they cover are the two that never need a
        # second synthesis, and trying them costs milliseconds.
        if report.judged and not report.acceptable and report.code_fixable \
                and not report.needs_resynthesis:
            repaired = work / f"{out_path.stem}_fixed{attempt}.m4a"
            try:
                # To the same target as the polish, or the "fix" would move a
                # polished voice 2 dB off the level the mix is built around.
                normalize_audio(candidate, repaired, target_db=polish.settings_mix().voice_lufs)
                after = qc.check(repaired, work, text=spoken, store=store)
                if after.overall > report.overall:
                    candidate, report = repaired, after
                    result.warnings.append(f"بلندی صدای {label} اصلاح شد")
            except VideoProcessingError as exc:
                logger.info("Could not normalise %s: %s", label, exc)

        # Best, not last. A retry is allowed to be worse than what it replaced,
        # and keeping the worse take after paying for both is the failure this
        # avoids.
        if best is None or report.overall > best[0]:
            best = (report.overall, candidate, report)
            best_take = attempt

        if not report.judged or report.acceptable:
            break

        if attempt < max_attempts + rewrites:
            result.warnings.append(
                f"صدای {label} نمره‌ی {report.overall:.0f} گرفت و دوباره ساخته شد"
            )

    if result.tightened:
        result.warnings.append(f"نریشن {label} برای جا شدن در صحنه کوتاه‌تر نوشته شد: «{result.written_text}»")
    if best is None:
        # Every take failed after the first one already succeeded — not
        # reachable through the loop above, but silence is the safe floor.
        make_silence(target_duration, out_path)
        result.silent = True
        result.warnings.append(f"صدای {label} ساخته نشد و جایش سکوت گذاشته شد")
        return result

    _publish(best[1], out_path)
    result.report = best[2]
    _note_heard(result, ears.get(best_take), label)
    return result


def _note_heard(result: SceneAudio, heard, label: str) -> None:
    """آنچه از برداشتِ برگزیده شنیده شد را به نتیجهٔ صحنه می‌دهد و اگر واژه‌ای درست شنیده نشد هشدارِ فارسی می‌نویسد."""
    result.heard = heard
    note = listen.warning(heard, f"نریشن {label}")
    if note:
        result.warnings.append(note)


def _publish(candidate: Path, out_path: Path) -> None:
    """Move the winning take into place."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if Path(candidate) == out_path:
        return
    out_path.write_bytes(Path(candidate).read_bytes())


def summarize(results: list[SceneAudio]) -> dict:
    """One verdict for a whole narration track.

    The overall score is the **worst** scene, not the mean. A video is watched
    start to finish; one unlistenable scene is the thing the viewer remembers,
    and averaging it against five good ones describes a listening experience
    nobody has.
    """
    scored = [r for r in results if r.report is not None and r.report.judged]
    warnings = [w for r in results for w in r.warnings]
    if not scored:
        return {
            "scored": 0,
            "silent": sum(1 for r in results if r.silent),
            "overall": None,
            "verdict": "UNJUDGED",
            "warnings": warnings,
        }
    worst = min(r.report.overall for r in scored)
    return {
        "scored": len(scored),
        "silent": sum(1 for r in results if r.silent),
        "overall": round(worst, 1),
        "verdict": qc.verdict_for(worst),
        "weakest_scene": min(scored, key=lambda r: r.report.overall).path.stem,
        "retries": sum(max(0, r.attempts - 1) for r in results),
        "warnings": warnings,
    }
