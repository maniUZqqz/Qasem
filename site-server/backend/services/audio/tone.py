"""«لحن و احساسِ صدا» — فهرستِ لحن‌ها، شدت و ریزتنظیم، و نگاشتِ هر لحن به کنترل‌های بومیِ هر موتورِ گویندگی
(`ToneSpec`، `catalogue`، `native_for`، `suggest`، `resolve`)؛ پردازشِ صوتیِ باقی‌مانده در `tone_dsp.py` و
سنجشِ عینیِ خروجی در `tone_measure.py` است. خطا: `ToneError`.

Voice tone / emotion for every place NM makes speech.

The shape of the problem. Persian has very few TTS voices and none of them has a native «emotion» switch
(`profile.py` explained that honestly in the first rounds). What every engine DOES have is a handful of
controls that move the acoustic correlates of emotion (Banse & Scherer 1996; Scherer 2003, *Vocal communication
of emotion*, Speech Communication 40): speaking rate, mean pitch, how much the melody varies, spectral
brightness, pauses and loudness. A tone here is therefore a *recipe over those six axes*, and each engine gets
the part of the recipe it can do natively (Piper: length/noise scales; Edge and Azure: SSML prosody; OpenAI
`gpt-4o-mini-tts`: a style instruction; ElevenLabs v3: an audio tag + stability; MOSS: sampling parameters and
the pause between utterances, plus a gently re-voiced reference clip). Whatever an engine cannot do is done
afterwards by `tone_dsp.py` (ffmpeg: time-stretch, formant-preserving pitch shift, EQ, dynamics, pauses) and the
result is levelled to about -18 LUFS again. Nothing here promises «real emotion»: it is a measured, bounded
change of delivery, and `tone_measure.py` verifies that pitch / rate / brightness really moved the intended way.

Bounds. Past about ±20 % rate or ±3 semitones a voice stops sounding like a person (the same reasoning as
`profile.MAX_RATE`), so every axis is clamped after the intensity and the user's fine-tuning are applied.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

#: شدتِ اثر: کم / متوسط / زیاد ⇒ ضریبِ همهٔ محورها
INTENSITY = {"low": 0.5, "medium": 1.0, "high": 1.5}
INTENSITY_FA = {"low": "کم", "medium": "متوسط", "high": "زیاد"}

#: سقفِ ریزتنظیمِ کاربر و سقفِ نهاییِ هر محور (بیشتر از این صدا دیگر شبیه آدم نیست)
FINE_RATE_MAX = 15          # درصد
FINE_PITCH_MAX = 2.0        # نیم‌پرده
CAPS = {"rate": 20.0, "pitch": 3.0, "bright": 5.0, "loud": 2.0}
PAUSE_RANGE = (0.6, 1.8)
VARIATION_RANGE = (0.1, 0.95)

NEUTRAL = "neutral"


class ToneError(ValueError):
    """مقدارِ نامعتبرِ لحن/شدت/ریزتنظیم؛ پیام فارسی است و مستقیم به کاربر نشان داده می‌شود."""


@dataclass(frozen=True)
class Axes:
    """شش محورِ پیکربندیِ یک لحن (پس از اعمالِ شدت و ریزتنظیم).

    rate: تغییرِ سرعت به درصد (+ تندتر)؛ pitch: نیم‌پرده (+ زیرتر)؛ bright: روشنیِ طیف به dB (+ روشن‌تر)؛
    loud: جابه‌جاییِ بلندی نسبت به −۱۸ LUFS به LU؛ pause: ضریبِ طولِ مکث‌ها (۱ = بدون تغییر)؛
    variation: تنوعِ آهنگِ گفتار (۰٫۵ = پیش‌فرضِ موتور؛ بیشتر ⇒ پرنوسان‌تر).
    """

    rate: float = 0.0
    pitch: float = 0.0
    bright: float = 0.0
    loud: float = 0.0
    pause: float = 1.0
    variation: float = 0.5

    def is_neutral(self) -> bool:
        """True اگر هیچ محوری از حالتِ خنثی جدا نیست."""
        return (abs(self.rate) < 0.05 and abs(self.pitch) < 0.01 and abs(self.bright) < 0.05
                and abs(self.loud) < 0.05 and abs(self.pause - 1.0) < 0.01 and abs(self.variation - 0.5) < 0.01)

    def as_dict(self) -> dict:
        """محورها به‌صورت dict (گردشده) برای API و ثبت در کار."""
        return {"rate": round(self.rate, 2), "pitch": round(self.pitch, 2), "bright": round(self.bright, 2),
                "loud": round(self.loud, 2), "pause": round(self.pause, 2), "variation": round(self.variation, 2)}


@dataclass(frozen=True)
class Tone:
    """یک لحنِ فهرست: کلید، نامِ فارسی، توضیح، محورهای پایه (شدتِ متوسط) و راهنمای سبکِ متنی برای موتورهای دستورپذیر."""

    key: str
    label: str
    short: str
    axes: Axes
    #: دستورِ سبکِ انگلیسی برای موتورهایی که «instructions» می‌گیرند (gpt-4o-mini-tts)
    instruction: str = ""
    #: برچسبِ صوتیِ ElevenLabs v3 (مثلاً «excited»)؛ خالی = بدون برچسب
    tag: str = ""
    #: زمینه‌هایی که این لحن برایشان مناسب‌تر است (برای پیشنهادِ خودکار)
    fits: tuple = ()


TONES: dict[str, Tone] = {t.key: t for t in (
    Tone(NEUTRAL, "بدونِ لحن (خنثی)", "گوینده همان‌طور که موتور می‌خواند.", Axes()),
    Tone("warm_friendly", "گرم و صمیمی", "مثل فروشنده‌ای که محصول را دوست دارد؛ کمی آرام‌تر، نرم و گرم.",
         Axes(rate=-4, pitch=-0.5, bright=-1.5, loud=-0.5, pause=1.1, variation=0.55),
         instruction="Warm, friendly and intimate, like a shop owner talking to a regular customer; "
                     "slightly slower, soft and smiling. Speak natural Persian.",
         fits=("story", "post", "profile", "dm", "inbox")),
    Tone("cheerful_energetic", "شاد و پرانرژی", "سبک و پرنشاط؛ کمی تندتر و روشن‌تر.",
         Axes(rate=8, pitch=1.0, bright=2.0, loud=1.0, pause=0.85, variation=0.7),
         instruction="Cheerful, upbeat and full of energy, a bright smile in the voice; a bit faster. "
                     "Speak natural Persian.", tag="cheerfully",
         fits=("reel", "line_reel", "motion", "story")),
    Tone("calm_assured", "آرام و مطمئن", "ثابت و قابل‌اعتماد؛ کندتر و با مکثِ کافی.",
         Axes(rate=-8, pitch=-0.8, bright=-1.0, loud=-1.0, pause=1.25, variation=0.35),
         instruction="Calm, composed and reassuring, steady and confident; unhurried with natural pauses. "
                     "Speak natural Persian.", tag="calm",
         fits=("carousel", "deck", "catalog", "landing", "email")),
    Tone("serious_formal", "جدی و رسمی", "رسمی و بی‌حاشیه؛ آهنگِ کم‌نوسان.",
         Axes(rate=-5, pitch=-1.0, bright=0.3, loud=0.0, pause=1.15, variation=0.25),
         instruction="Serious, formal and precise, like a professional announcement; flat, controlled melody. "
                     "Speak natural Persian.", tag="serious",
         fits=("deck", "landing", "email", "sms")),
    Tone("excited", "هیجان‌زده", "پرشور و تند؛ زیرتر و روشن.",
         Axes(rate=12, pitch=1.6, bright=3.0, loud=1.5, pause=0.75, variation=0.85),
         instruction="Excited and thrilled, almost bursting with news; fast, high and bright, with lively "
                     "melody. Speak natural Persian.", tag="excited",
         fits=("reel", "line_reel", "motion")),
    Tone("empathetic_sad", "غمگین و همدلانه", "نرم و دلسوزانه؛ آهسته‌تر و بم‌تر.",
         Axes(rate=-12, pitch=-1.4, bright=-2.5, loud=-1.5, pause=1.4, variation=0.4),
         instruction="Soft, empathetic and a little sad, sympathetic and caring; slow and low with gentle "
                     "pauses. Speak natural Persian.", tag="sad",
         fits=("story", "testimonial", "dm")),
    Tone("storyteller", "قصه‌گو", "روایی؛ مکث‌های بیشتر و آهنگِ پرنوسان.",
         Axes(rate=-6, pitch=-0.3, bright=-0.5, loud=-0.3, pause=1.5, variation=0.75),
         instruction="A storyteller's voice, narrating with a rich, varied melody and dramatic pauses, "
                     "drawing the listener in. Speak natural Persian.", tag="storytelling",
         fits=("story", "reel", "video_edit", "up3d")),
    Tone("promo_hype", "تبلیغاتیِ پرشور", "پرانرژیِ فروش؛ تند، روشن و قاطع.",
         Axes(rate=10, pitch=0.8, bright=3.5, loud=1.5, pause=0.8, variation=0.8),
         instruction="High-energy promotional delivery, persuasive and punchy like a great ad read; fast, "
                     "bright and emphatic. Speak natural Persian.", tag="excited",
         fits=("reel", "line_reel", "post", "line_post", "sms")),
)}

#: لحنِ مناسبِ هر «هدفِ کانال» (برای پیشنهادِ خودکار)
GOAL_TONE = {"sales": "promo_hype", "awareness": "warm_friendly", "leads": "warm_friendly",
             "education": "calm_assured", "entertainment": "cheerful_energetic", "community": "warm_friendly"}
#: لحنِ مناسبِ هر نوعِ کارِ برنامه/محتوا
KIND_TONE = {"reel": "cheerful_energetic", "line_reel": "cheerful_energetic", "motion": "cheerful_energetic",
             "story": "warm_friendly", "post": "warm_friendly", "line_post": "warm_friendly", "carousel": "calm_assured",
             "voiceover": "warm_friendly", "video_edit": "storyteller", "up3d": "storyteller", "deck": "calm_assured"}
#: واژه‌های ستونِ محتوایی که لحن را تعیین می‌کنند (ریشه‌های فارسی؛ به‌صورتِ زیررشته جست‌وجو می‌شود)
PILLAR_WORDS = (
    (("داستان", "روایت", "پشت صحنه", "ماجرا"), "storyteller"),
    (("تخفیف", "حراج", "پیشنهاد", "فروش ویژه", "کمپین"), "promo_hype"),
    (("آموزش", "راهنما", "نکته", "چطور", "ترفند"), "calm_assured"),
    (("اطلاعیه", "خبر", "اعلام", "رسمی"), "serious_formal"),
    (("مشتری", "نظر", "تجربه", "همدل", "اجتماع"), "warm_friendly"),
    (("سرگرم", "چالش", "طنز", "مسابقه"), "cheerful_energetic"),
)


@dataclass(frozen=True)
class ToneSpec:
    """انتخابِ لحن برای یک گفتار: لحن + شدت + ریزتنظیمِ سرعت/زیروبمی (همه با اعتبارسنجی).

    tone: کلیدِ لحن ('' = خودکار/انتخاب‌نشده، 'neutral' = بی‌لحن)؛ intensity: low|medium|high؛
    rate: ریزتنظیمِ سرعت (درصد، ±۱۵)؛ pitch: ریزتنظیمِ زیروبمی (نیم‌پرده، ±۲).
    """

    tone: str = ""
    intensity: str = "medium"
    rate: float = 0.0
    pitch: float = 0.0

    # ------------------------------------------------------------ sanity
    def validate(self) -> "ToneSpec":
        """اعتبارسنجی؛ نامعتبر ⇒ `ToneError` فارسی. خودش را برمی‌گرداند."""
        if self.tone and self.tone not in TONES:
            raise ToneError(f"لحنِ «{self.tone}» شناخته نشد — یکی از: {'، '.join(t.label for t in TONES.values())}")
        if self.intensity not in INTENSITY:
            raise ToneError("شدتِ لحن باید «کم»، «متوسط» یا «زیاد» باشد.")
        if abs(self.rate) > FINE_RATE_MAX:
            raise ToneError(f"ریزتنظیمِ سرعت باید بین {-FINE_RATE_MAX} و {FINE_RATE_MAX} درصد باشد؛ بیشتر از این صدا طبیعی نیست.")
        if abs(self.pitch) > FINE_PITCH_MAX:
            raise ToneError(f"ریزتنظیمِ زیروبمی باید بین {-FINE_PITCH_MAX:g} و {FINE_PITCH_MAX:g} نیم‌پرده باشد.")
        return self

    @property
    def key(self) -> str:
        """کلیدِ لحنِ مؤثر (خالی ⇒ خنثی)."""
        return self.tone or NEUTRAL

    @property
    def active(self) -> bool:
        """آیا این انتخاب چیزی را در خروجی عوض می‌کند؟"""
        return not self.axes().is_neutral()

    # ------------------------------------------------------------ the recipe
    def axes(self) -> Axes:
        """محورهای نهایی: پایهٔ لحن × شدت + ریزتنظیم، سپس سقف‌ها."""
        base = TONES.get(self.key, TONES[NEUTRAL]).axes
        k = INTENSITY.get(self.intensity, 1.0)

        def clamp(value, low, high):
            """مقدار را به بازهٔ [low, high] می‌برد."""
            return max(low, min(high, value))

        rate = clamp(base.rate * k + float(self.rate or 0), -CAPS["rate"], CAPS["rate"])
        pitch = clamp(base.pitch * k + float(self.pitch or 0), -CAPS["pitch"], CAPS["pitch"])
        bright = clamp(base.bright * k, -CAPS["bright"], CAPS["bright"])
        loud = clamp(base.loud * k, -CAPS["loud"], CAPS["loud"])
        pause = clamp(1.0 + (base.pause - 1.0) * k, *PAUSE_RANGE)
        variation = clamp(0.5 + (base.variation - 0.5) * k, *VARIATION_RANGE)
        return Axes(rate, pitch, bright, loud, pause, variation)

    def fingerprint(self) -> str:
        """اثرِ کوتاهِ یکتا از همهٔ ورودی‌های مؤثر (برای کلیدِ کش و نمونه‌های شنیداری)."""
        raw = json.dumps([self.key, self.intensity, round(float(self.rate or 0), 2), round(float(self.pitch or 0), 2)])
        return hashlib.sha256(raw.encode()).hexdigest()[:10]

    def as_dict(self) -> dict:
        """نمایشِ JSONیِ انتخاب (برای ذخیره در پروفایل/کار/پاسخ API)."""
        return {"tone": self.tone, "intensity": self.intensity, "rate": self.rate, "pitch": self.pitch}

    def label(self) -> str:
        """برچسبِ فارسیِ خوانا: «گرم و صمیمی · زیاد»."""
        tone = TONES.get(self.key, TONES[NEUTRAL])
        if self.key == NEUTRAL:
            return tone.label
        return f"{tone.label} · {INTENSITY_FA.get(self.intensity, '')}"

    @classmethod
    def from_dict(cls, data, *, strict: bool = True) -> "ToneSpec":
        """از dict (درخواستِ API یا پروفایلِ ذخیره‌شده). strict=False ⇒ مقدارِ بد نادیده گرفته می‌شود (برای دادهٔ قدیمی)."""
        data = data if isinstance(data, dict) else {}

        def number(name, default=0.0):
            """عددِ ورودی؛ نامعتبر ⇒ خطا (strict) یا مقدارِ پیش‌فرض."""
            try:
                return float(data.get(name) if data.get(name) not in (None, "") else default)
            except (TypeError, ValueError):
                if strict:
                    raise ToneError(f"مقدارِ «{name}» عدد نیست.")
                return default

        spec = cls(tone=str(data.get("tone") or "").strip(), intensity=str(data.get("intensity") or "medium").strip() or "medium",
                   rate=number("tone_rate" if "tone_rate" in data else "rate"),
                   pitch=number("tone_pitch" if "tone_pitch" in data else "pitch"))
        if strict:
            return spec.validate()
        try:
            return spec.validate()
        except ToneError:
            return cls()


# ---------------------------------------------------------------------- the catalogue for the UI


#: هر موتور چه بخشی از دستورِ لحن را «بومی» انجام می‌دهد (برای راهنمای رابط؛ صادقانه)
ENGINE_SUPPORT = {
    "piper": {"label": "Piper (آفلاین)", "level": "native",
              "native": ["سرعت (length_scale)", "تنوعِ آهنگ (noise_scale)", "مکثِ بینِ جمله‌ها"],
              "post": ["زیروبمی", "روشنیِ طیف", "بلندی", "نیمی از سرعت (length_scale به‌تنهایی کامل نمی‌رساند)"]},
    "edge": {"label": "Edge (مایکروسافت)", "level": "native",
             "native": ["سرعت", "زیروبمی (SSML prosody)"], "post": ["روشنیِ طیف", "مکث", "بلندی"]},
    "azure": {"label": "Azure Speech", "level": "native",
              "native": ["سرعت", "زیروبمی (SSML prosody)"],
              "post": ["روشنیِ طیف", "مکث", "بلندی"], "note": "سبکِ express-as برای صداهای فارسی وجود ندارد."},
    "openai_tts": {"label": "OpenAI سازگار", "level": "hybrid",
                   "native": ["دستورِ سبک (instructions)", "سرعت"], "post": ["نیمی از زیروبمی/روشنی برای اطمینان"]},
    "elevenlabs": {"label": "ElevenLabs v3", "level": "hybrid",
                   "native": ["برچسبِ احساس", "پایداری/سبک"], "post": ["سرعت و زیروبمی"]},
    "moss": {"label": "MOSS (سرورِ پردازش)", "level": "hybrid",
             "native": ["دمای نمونه‌برداری و تنوع", "مکثِ بینِ تکه‌ها", "مرجعِ صدای هم‌لحن"],
             "post": ["سرعت", "زیروبمی", "روشنی", "بلندی"]},
    "gtts": {"label": "gTTS", "level": "post", "native": [], "post": ["همهٔ محورها"]},
    "clone": {"label": "صدای کلون‌شده", "level": "post",
              "native": [], "post": ["سرعت، روشنی، بلندی و مکث (زیروبمی دست نمی‌خورد تا هویتِ صدا حفظ شود)"]},
}


def catalogue() -> list[dict]:
    """فهرستِ لحن‌ها برای رابط: کلید، نام، توضیح، محورهای پایه (متوسط)، مناسب‌برای."""
    rows = []
    for tone in TONES.values():
        rows.append({"key": tone.key, "label": tone.label, "short": tone.short, "axes": tone.axes.as_dict(),
                     "fits": list(tone.fits)})
    return rows


def options() -> dict:
    """همهٔ آنچه پنل برای کشیدنِ فرمِ لحن لازم دارد: لحن‌ها، شدت‌ها، سقفِ ریزتنظیم، پشتیبانیِ موتورها و یادداشتِ صادقانه."""
    return {
        "tones": catalogue(),
        "intensities": [{"key": k, "label": INTENSITY_FA[k], "factor": v} for k, v in INTENSITY.items()],
        "fine": {"rate": {"min": -FINE_RATE_MAX, "max": FINE_RATE_MAX, "unit": "٪", "label": "ریزتنظیمِ سرعت"},
                 "pitch": {"min": -FINE_PITCH_MAX, "max": FINE_PITCH_MAX, "step": 0.1, "unit": "نیم‌پرده", "label": "ریزتنظیمِ زیروبمی"}},
        "engines": ENGINE_SUPPORT,
        "note": ("لحن با کنترل‌های خودِ موتور و پردازشِ بعد از ساخت اعمال می‌شود و بلندیِ نهایی دوباره نزدیکِ −۱۸ LUFS می‌ماند. "
                 "این یک تغییرِ اندازه‌گیری‌شده و محدودِ شیوهٔ خواندن است، نه احساسِ واقعیِ انسان؛ برای شنیدنِ اثر «بشنو» را بزنید."),
    }


# ---------------------------------------------------------------------- choosing a tone


def suggest(kind: str = "", pillar: str = "", goal: str = "", pillar_tone: str = "", text: str = "") -> tuple[str, str]:
    """لحنِ پیشنهادیِ یک کار ⇒ (کلیدِ لحن، دلیلِ فارسی).

    اولویت: لحنِ ثبت‌شده برای ستونِ محتوایی در هویتِ کانال ⇒ واژه‌های ستون ⇒ واژه‌های خودِ متن (`text`، دکمهٔ «لحنِ پیشنهادی») ⇒ نوعِ کار ⇒
    هدفِ کانال ⇒ گرم و صمیمی.
    """
    if pillar_tone in TONES and pillar_tone != NEUTRAL:
        return pillar_tone, "لحنِ ثبت‌شده برای این ستونِ محتوایی در «هویتِ کانال»"
    column = str(pillar or "")
    for words, key in PILLAR_WORDS:
        if any(w in column for w in words):
            return key, f"مناسبِ ستونِ «{pillar}»"
    # در متن فقط واژهٔ کامل، نه تکهٔ واژه («خبر» در «خبره» نیست)، و آن لحنی که واژه‌های بیشتری دارد
    said = re.findall(r"[^\W\d_]+(?:\u200c[^\W\d_]+)*", str(text or ""))
    hits = [([w for w in words if w in said or (" " in w and w in str(text))], key) for words, key in PILLAR_WORDS]
    found, key = max(hits, key=lambda h: len(h[0]))
    if found:
        return key, f"چون متن از «{found[0]}» می‌گوید"
    if kind in KIND_TONE:
        return KIND_TONE[kind], "مناسبِ قالبِ این کار"
    if goal in GOAL_TONE:
        return GOAL_TONE[goal], "مناسبِ هدفِ کانال"
    return "warm_friendly", "لحنِ پیش‌فرضِ دوستانه"


def store_default(store) -> ToneSpec:
    """لحنِ پیش‌فرضِ ذخیره‌شدهٔ فروشگاه (`StoreProfile.voice_profile`)؛ نبود/خراب ⇒ بدونِ لحن."""
    try:
        saved = store.profile.voice_profile or {}
    except Exception:  # noqa: BLE001 — فروشگاهِ بی‌پروفایل یا آزمونِ بی‌دیتابیس
        saved = {}
    return ToneSpec.from_dict({"tone": saved.get("tone", ""), "intensity": saved.get("tone_intensity", "medium"),
                               "tone_rate": saved.get("tone_rate", 0), "tone_pitch": saved.get("tone_pitch", 0)}, strict=False)


def resolve(store=None, *, override=None, kind: str = "", pillar: str = "", identity_tone: str = "",
            identity_intensity: str = "", goal: str = "", pillar_tone: str = "") -> tuple[ToneSpec, str]:
    """لحنِ مؤثرِ یک گفتار ⇒ (`ToneSpec`، منبع).

    ترتیبِ اولویت: ۱) انتخابِ صریحِ کاربر برای همین کار (`override`) ۲) لحنِ پیش‌فرضِ فروشگاه در تنظیماتِ صدا
    ۳) لحنِ «هویتِ کانال» ۴) پیشنهادِ برنامه‌ریز بر پایهٔ قالب/ستون/هدف. منبع یکی از: item | store | identity | planner | none.
    """
    if isinstance(override, ToneSpec):
        spec = override
    else:
        spec = ToneSpec.from_dict(override, strict=False) if override else ToneSpec()
    if spec.tone:
        return spec, "item"
    base = store_default(store) if store is not None else ToneSpec()
    if base.tone:
        return base, "store"
    if identity_tone in TONES and identity_tone != NEUTRAL:
        return ToneSpec(identity_tone, identity_intensity if identity_intensity in INTENSITY else "medium"), "identity"
    if kind or pillar or goal or pillar_tone:
        key, _why = suggest(kind, pillar, goal, pillar_tone)
        return ToneSpec(key), "planner"
    return ToneSpec(NEUTRAL), "none"


# ---------------------------------------------------------------------- native mapping per engine


@dataclass
class Native:
    """آنچه یک موتور خودش اجرا می‌کند و آنچه برای پردازشِ بعدی می‌ماند.

    params: پارامترهای مخصوصِ موتور؛ done: محورهایی که موتور بومی انجام داد (پردازشِ صوتی نباید تکرارشان کند)؛
    dsp_share: سهمِ پردازشِ بعدی از محورهای انجام‌نشده (۱ = کامل)؛ allow_pitch: آیا مجاز است زیروبمیِ خروجی جابه‌جا شود؛
    residual (۱۲/۱۳): برای محوری که موتور بومی انجام می‌دهد ولی اندازه‌گیری نشان داد کامل نمی‌رساند، سهمی از اندازهٔ اسمی که
    پردازشِ بعدی **هم** اعمال می‌کند (مثلاً Piper: ``{"rate": 0.5}``)؛ خالی ⇒ محورِ done اصلاً دوباره اعمال نمی‌شود.
    """

    params: dict = field(default_factory=dict)
    done: set = field(default_factory=set)
    dsp_share: float = 1.0
    allow_pitch: bool = True
    residual: dict = field(default_factory=dict)
    #: ضریبِ روشنیِ پس‌پردازش (۱۲/۲۰): برای موتوری که روشنیِ خروجی‌اش از اجرایی به اجرای دیگر زیاد جابه‌جا می‌شود (MOSS: ±۲٫۷dB)
    bright_gain: float = 1.0
    #: ۱۲/۲۲: پیش از لحن، روشنیِ این اجرا به «روشنیِ معمولِ همان جمله» نزدیک شود (`moss_level`)؛ فقط خروجیِ MOSS، و فقط اگر متن معلوم باشد
    level_bright: bool = False


#: ضریبِ روشنیِ پس‌پردازش برای MOSS (۱۲/۲۰، اجرای واقعی روی گرهٔ ۴۲): روشنیِ خروجیِ خامِ MOSS در ۸ اجرا با همان متن و seed
#: تا ±۲٫۷dB با خنثی فرق داشت (بیش از اندازهٔ اسمیِ لحن‌های «متوسط»)، و MOSS روشنیِ مرجعِ هم‌لحن را دنبال نکرد؛ با ۱٫۴ برابر
#: جهتِ روشنی حتی روی یک اجرای تیره درست می‌ماند (docs/voice-tone-fa.md، جدولِ گرهٔ ۴۲).
MOSS_BRIGHT_GAIN = 1.4

#: سهمی از سرعتِ اسمیِ لحن که برای Piper بعد از ساخت هم با rubberband اعمال می‌شود (length_scale به‌تنهایی ~نیمش را می‌رساند)
PIPER_RATE_RESIDUAL = 0.5

#: زیروبمیِ پایهٔ تقریبیِ صداهای فارسی برای تبدیلِ نیم‌پرده به هرتز در SSML
F0_BASE = {"male": 115.0, "female": 200.0}


def semitones_to_hz(semitones: float, gender: str = "male") -> int:
    """جابه‌جاییِ نیم‌پرده را برای زیروبمیِ پایهٔ مرد/زن به هرتز برمی‌گرداند (گردشده؛ مثلاً ۱+ ⇒ حدود +۷Hz برای مرد)."""
    base = F0_BASE.get(gender, F0_BASE["male"])
    return int(round(base * (2 ** (float(semitones) / 12.0) - 1)))


def native_for(engine: str, spec: ToneSpec, *, gender: str = "male", base: dict | None = None) -> Native:
    """پارامترهای بومیِ لحن برای موتورِ `engine` (piper|edge|azure|openai_tts|elevenlabs|moss|gtts|clone|clone_moss).

    ورودی: spec؛ gender برای تبدیلِ نیم‌پرده به هرتز؛ base گزینه‌های موتور (مثلاً length_scale پایه).
    خروجی: `Native`. موتورِ ناشناخته ⇒ همهٔ کار به پردازشِ بعدی.
    """
    ax = spec.axes()
    base = base or {}
    if ax.is_neutral():
        return Native()
    if engine == "piper":
        # سرعت و تنوعِ آهنگ و مکثِ بین جمله‌ها از خودِ موتور؛ زیروبمی/روشنی/بلندی با پردازش.
        # سرعت «ترکیبی» است: length_scale اندازه‌گیری‌شده فقط حدودِ نیمِ تغییرِ اسمی را می‌رساند (میانهٔ ۳ اجرا روی سایت ۰٫۴۷ تا ۰٫۶۵،
        # یک اجرا روی سرورِ پردازش ۰٫۲۲ تا ۰٫۹؛ docs/voice-tone-fa.md)، پس PIPER_RATE_RESIDUAL از اندازهٔ اسمی را rubberband هم می‌کشد.
        return Native(params={
            "rate": ax.rate, "noise_mul": 0.6 + 0.8 * ax.variation, "sentence_silence": round(float(base.get("sentence_silence", 0.25)) * ax.pause, 3)},
            done={"rate", "variation", "pause"}, residual={"rate": PIPER_RATE_RESIDUAL})
    if engine in ("edge", "azure"):
        # بلندی بومی نیست: تراز نهایی (loudnorm) هر تغییرِ ولوم را خنثی می‌کند، پس جابه‌جاییِ بلندی در پردازشِ بعدی می‌آید
        return Native(params={"rate": int(round(ax.rate)), "pitch_hz": semitones_to_hz(ax.pitch, gender)},
                      done={"rate", "pitch"})
    if engine == "openai_tts":
        tone = TONES.get(spec.key, TONES[NEUTRAL])
        return Native(params={"instructions": tone.instruction, "speed": round(1 + ax.rate / 100.0, 2)},
                      done={"rate"}, dsp_share=0.5)
    if engine == "elevenlabs":
        tone = TONES.get(spec.key, TONES[NEUTRAL])
        return Native(params={"tag": tone.tag, "stability": round(max(0.0, min(1.0, 0.8 - 0.6 * ax.variation)), 2),
                              "style": round(max(0.0, min(1.0, (ax.variation - 0.3) * 0.9)), 2)},
                      done={"variation"}, dsp_share=0.6)
    if engine == "moss":
        # MOSS: نمونه‌برداری + فاصلهٔ تکه‌ها بومی؛ مرجعِ هم‌لحن را سایت می‌سازد (tone_dsp.reference_filter)
        return Native(params={"temperature": round(0.8 + (ax.variation - 0.5) * 0.5, 2),
                              "top_p": round(0.6 + (ax.variation - 0.5) * 0.3, 2),
                              "gap": round(0.3 * ax.pause, 2)},
                      done={"variation", "pause"}, bright_gain=MOSS_BRIGHT_GAIN, level_bright=True)
    if engine == "clone":
        return Native(allow_pitch=False)
    if engine == "clone_moss":
        # صدای کلون‌شده‌ای که خودِ MOSS می‌خواند (۱۲/۲۲): زیروبمی دست نمی‌خورد، ولی همان ناپایداریِ روشنیِ MOSS را دارد
        return Native(allow_pitch=False, bright_gain=MOSS_BRIGHT_GAIN, level_bright=True)
    return Native()
