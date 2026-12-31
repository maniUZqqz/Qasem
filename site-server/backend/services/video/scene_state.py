"""پیوستگی بینِ قطعه‌های پنج‌ثانیه‌ای فراتر از آخرین فریم: `SceneState` (آدم‌ها، لباس، نور و …) از صحنه
ساخته و در پرامپتِ قطعهٔ بعد وارد می‌شود (`from_scene`، `build_prompt`)، و قواعدِ «آدم مجاز است یا
نه».

Continuity between five-second segments, beyond the last frame.

Wan 2.2 continues from an image. That image carries everything visible in one
frame and nothing else, which is why stitched videos drift: the jacket was blue
in segment one and the last frame happened to show the sleeve, so segment two
invents a colour. The light was warm and low; the frame shows a wall; segment
three lights it from the front.

So each segment records what the scene *is*, not only what it looked like at
the final instant, and the next segment's prompt is built from both.

Everything here is plain data. There is no model call: the state comes from the
script the LLM already wrote (§9.1) and from the previous segment's own state,
so carrying continuity costs nothing extra per segment. Vision-derived state —
reading the rendered frame to check the jacket really is still blue — belongs
to phase 21's QC, which will write into these same fields.
"""
from __future__ import annotations

import re

from dataclasses import asdict, dataclass, field

from services.ai.modest import people_only
from services.video import framing, presenter_look

#: The axes that visibly break when they are not carried forward. Kept short on
#: purpose: every field is one more thing in the prompt, and a prompt stuffed
#: with fifty attributes describes nothing.
FIELDS = (
    "characters",
    "objects",
    "location",
    "lighting",
    "camera",
    "clothing",
    "colors",
    "action",
)


@dataclass
class SceneState:
    """What the scene contains, so the next segment does not re-invent it."""

    characters: list[str] = field(default_factory=list)
    objects: list[str] = field(default_factory=list)
    location: str = ""
    lighting: str = ""
    camera: str = ""
    clothing: list[str] = field(default_factory=list)
    colors: list[str] = field(default_factory=list)
    #: The only field that is *meant* to change between segments; everything
    #: else changing is usually drift.
    action: str = ""

    def as_dict(self) -> dict:
        """وضعیتِ صحنه را به dict تبدیل می‌کند."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> SceneState:
        """Build from stored JSON, ignoring anything we do not know.

        Tolerant by design: old segment rows have no state at all, and a
        renamed field must not break a resume of a job that is half done.
        """
        data = data or {}
        known = {}
        for name in FIELDS:
            value = data.get(name)
            if value is None:
                continue
            default = getattr(cls(), name)
            if isinstance(default, list):
                known[name] = [str(v) for v in value] if isinstance(value, list) else [str(value)]
            else:
                known[name] = str(value)
        return cls(**known)

    @property
    def is_empty(self) -> bool:
        """True اگر هیچ‌کدام از فیلدهای وضعیت پر نیست."""
        return not any(getattr(self, name) for name in FIELDS)

    def carry_forward(self, action: str = "") -> SceneState:
        """The state the next segment starts from.

        Everything persists except the action — which is exactly the point.
        """
        nxt = SceneState.from_dict(self.as_dict())
        nxt.action = action
        return nxt

    def continuity_prompt(self) -> str:
        """The sentence appended to the next segment's visual prompt.

        Phrased as constraints rather than description ("the same X"), because
        a plain restatement reads to the model as a new subject to introduce,
        and it will happily introduce a second person wearing the same coat.
        """
        parts = []
        if self.characters:
            parts.append("the same " + ", ".join(self.characters))
        if self.clothing:
            parts.append("still wearing " + ", ".join(self.clothing))
        if self.objects:
            parts.append("the same " + ", ".join(self.objects))
        if self.location:
            parts.append(f"in the same {self.location}")
        if self.lighting:
            parts.append(f"unchanged lighting: {self.lighting}")
        if self.camera:
            parts.append(f"camera: {self.camera}")
        if self.colors:
            parts.append("consistent colours: " + ", ".join(self.colors))
        if not parts:
            return ""
        return "Continuity — " + "; ".join(parts) + "."


def from_scene(scene, previous: SceneState | None = None) -> SceneState:
    """State for a scene, inheriting whatever the previous segment established.

    The script's own fields win where it says something; the previous state
    fills the rest. A scene that says nothing about clothing means "as before",
    not "no clothing" — and treating silence as a reset is precisely the drift
    this module exists to stop.
    """
    base = previous.carry_forward() if previous else SceneState()
    declared = SceneState.from_dict((getattr(scene, "state", None) or {}))

    for name in FIELDS:
        value = getattr(declared, name)
        if value:
            setattr(base, name, value)

    # A new visual anchor is a deliberate cut; nothing should be carried over.
    transition = getattr(scene, "transition", None)
    if transition == "NEW_SCENE":
        base = declared

    base.action = (
        declared.action
        or getattr(scene, "motion_prompt", "")
        or ""
    )
    return base


def build_prompt(scene, state: SceneState) -> str:
    """The bare positive prompt for one segment: its own text plus continuity.

    Kept minimal on purpose — this is what the tests and the panel read as
    "the scene". The quality anchors, the negative and the repair hints are
    added by `compile_prompt`, which is what the generator actually sends.
    """
    prompt = (getattr(scene, "visual_prompt", "") or "").strip()
    motion = (getattr(scene, "motion_prompt", "") or "").strip()
    if motion:
        prompt = f"{prompt}. Motion: {motion}" if prompt else f"Motion: {motion}"

    continuity = state.continuity_prompt() if state else ""
    if continuity and getattr(scene, "transition", None) != "NEW_SCENE":
        prompt = f"{prompt} {continuity}".strip()
    return prompt


# ---------------------------------------------------------------------------
#  The prompt compiler — §9.2 layer 1.
#
#  «قبل از ارسال، سیستم خودش Prompt را تقویت کند.» The script LLM writes what
#  the scene shows; this adds what every good clip needs and the model would
#  otherwise have to be lucky about: the same product all the way through, a
#  stable set, one smooth camera move, and — on a second attempt — a sentence
#  aimed at whatever went wrong the first time.
# ---------------------------------------------------------------------------

#: Words the scene text may take before it is trimmed. umT5 has room for far
#: more, but a long prompt dilutes the anchors that keep the product itself.
SCENE_WORD_BUDGET = 55
#: گوینده: کادر + ظاهر + جا؛ با سقفِ معمول «جا» (که آخر می‌آید) می‌افتاد و پشتِ سرِ گوینده هرچه مدل می‌خواست می‌شد
SPEAKER_WORD_BUDGET = 100
#: ویدیو از عکسِ صحنه شروع می‌شود؛ پس عکس جا و آدم را خودش نشان می‌دهد و دستورِ ویدیو باید بگوید **چه چیزی تکان می‌خورد**. تا ۱۴۰۵/۱۰/۰۷ برعکس بود
#: (۵۵ واژه صحنه، ۱۲ واژه حرکت) و آدم‌ها خشک می‌ماندند. صحنه در این دستور کوتاه می‌شود، حرکت جا می‌گیرد و اول می‌آید.
VIDEO_SCENE_WORD_BUDGET = 28
#: عکسِ شروع (لنگر) برعکسِ ویدیو باید **همه‌چیز** را نشان بدهد: ظاهر، حالتِ تن، کار، جا و نور. تا ۱۴۰۵/۱۰/۱۰ همان سقفِ ۲۸ واژه را می‌گرفت؛ جملهٔ ظاهر
#: (که اول می‌آید) جا را پر می‌کرد و «پشتِ میز نشسته، در اتاقِ کار» می‌افتاد: مرد جلوی دیوارِ خاکستریِ استودیو ایستاده بود (فیلمِ کششِ گردن).
STILL_WORD_BUDGET = 150
MOTION_WORD_BUDGET = 60
CONTINUITY_WORD_BUDGET = 28

_SAME_PRODUCT = "the same product throughout with unchanged shape, colour and details, "
_SAME_PERSON = "the same person, clothes and place throughout, "
#: Short by design: each phrase is one failure mode the video model has.
QUALITY_ANCHORS = (
    _SAME_PRODUCT +
    "stable environment and lighting, one smooth continuous camera move, "
    "natural motion, no sudden transformation, no cuts, sharp commercial footage, "
    "no text"
)
#: همان برای صحنه‌ای که آدم دارد: «دوربین حرکت می‌کند» دیگر نمی‌گوییم (مدل فقط همان را می‌ساخت)
PERSON_ANCHORS = "natural realistic human movement, stable environment and lighting, no sudden transformation, no cuts, sharp documentary footage, no text"
#: همان جا برای عکسِ شروع: یک لحظه، یک عکس (نه «حرکت» و «بی برش» که حرفِ ویدیوست)
STILL_ANCHORS = "one moment in one single picture, natural light, realistic skin, hands and fabric, sharp documentary photo, no text"

#: Added to every Wan negative prompt. These are VIDEO failure modes; the
#: image negative (blurry, text, watermark...) already covers the rest.
#: Deliberately absent: "bright colors"/"vivid colors" — the Wan default
#: negative includes them and they push saturation away from the product's
#: true colour, which is the one thing a shop cannot forgive.
VIDEO_NEGATIVE = (
    "static, still image, frozen, flickering, morphing, warping, ghosting, "
    "duplicated objects, extra fingers, fused fingers, deformed hands, "
    "malformed limbs, extra limbs, disfigured face, jump cut, sudden scene change, "
    "camera shake, overexposed, jpeg artifacts"
)

#: Lips. The narration is a voice-over: a person in the frame whose mouth
#: moves is "talking" with no sound, or with somebody else's words — the
#: single most artificial-looking thing a product video can do. Wan animates
#: mouths freely unless told not to, and this pipeline runs Wan at cfg 1
#: (lightx2v distilled), where the NEGATIVE prompt is skipped entirely — so
#: the instruction has to be in the positive text.
MOUTH_CLOSED = "the person's mouth stays closed, lips still, not talking, calm neutral expression"
#: For a scene where the person is meant to speak the narration (lip-sync):
#: the face the lip-sync model needs — frontal, visible, mouth relaxed.
ON_CAMERA = (
    "the person faces the camera and looks at the viewer, face clearly visible and well lit, "
    "mouth relaxed, head steady"
)
#: «آدمِ گوینده در تصویر»: کادر و حرکتِ خودش را دارد. با متنِ خودِ صحنه (مثلاً زانو زدن و کشش) صورت کوچک و نیم‌رخ می‌شد و لب‌خوانی دیده نمی‌شد.
#: «از کمر به بالا» با لباسِ بلند تا زانو باز می‌شد و چهره برای لب‌خوانی کوچک می‌ماند؛ همتای InstAI: ``depth_shots.SHOT``
SPEAKER_SHOT = ("Close-up portrait framed from the chest up at eye level, the face is large in the centre, a little space above the head, "
                "the person looks straight into the camera, calm friendly face, lips together")
#: دست در کادر نیست: دستِ تازه‌واردِ کنارِ صورت بیشتر از همه بدشکل می‌شد
SPEAKER_MOTION = (
    "the person talks to the viewer in a calm friendly way, small natural nods, the eyebrows and the shoulders move a little, "
    "the person blinks and breathes, the camera stays still"
)
TALKING_NEGATIVE = "talking, speaking, open mouth, moving lips, lip movement, chewing"

#: English words in a scene description that mean a person is in the frame.
_PEOPLE = re.compile(
    r"\b(?:woman|women|man|men|girl|girls|boy|boys|person|people|model|models|customer|"
    r"lady|guy|child|children|kid|kids|couple|she|he|her|his|influencer|"
    r"presenter|barista|chef|shopper|athletes?|bride|groom|mother|father|friend|friends|"
    r"(?:farmers?|gardeners?|workers?|technicians?|engineers?|mechanics?|coach(?:es)?|trainers?|customers)(?!['’]))\b",
    re.IGNORECASE,
)


def has_people(scene, state: "SceneState | None") -> bool:
    """Is somebody in this shot? From the carried state, or the scene's words."""
    if state is not None and state.characters:
        return True
    declared = (getattr(scene, "state", None) or {}).get("characters") if isinstance(
        getattr(scene, "state", None), dict) else None
    if declared:
        return True
    return bool(_PEOPLE.search(people_only(getattr(scene, "visual_prompt", ""))))


# ---------------------------------------------------------------------------
#  Product-only scenes.
#
#  A coffee ad (script 1, 1405/07/29) came out with "a woman with a man's
#  hands" grabbing the mug from the middle of the table: the script model had
#  written "a hand reaching for it" and "a smile on a person's face" into
#  scenes 2 and 3 although nothing asked for a person, and the continuity
#  clause then carried "the same smiling person" forward. A person who
#  appears from nowhere is the most artificial thing a generated product
#  video can show, so unless a scene really needs one — the shop marked the
#  scene «گوینده در تصویر», or the product is worn or applied on the body —
#  the scene is rendered product-only: the person is cut out of its words,
#  the motion is the camera's, and the prompt says so in the POSITIVE text
#  (Wan runs at cfg 1 here, where the negative prompt is skipped).
# ---------------------------------------------------------------------------

#: Said in the positive prompt of a product-only scene, right after the scene.
PRODUCT_ONLY = (
    "product only, no people, no hands, nobody enters the frame, "
    "only the camera moves, the product stays still"
)
#: Added to the negative of a product-only scene (used once the sampler runs
#: with guidance; harmless at cfg 1).
NO_PEOPLE_NEGATIVE = (
    "person, people, human, face, hands, fingers, arm, body, extra limbs, "
    "deformed hands, text, watermark"
)
#: The motion a product-only scene gets when the script's motion was a
#: person's (a hand reaching, a face smiling).
CAMERA_ONLY_MOTION = "slow push-in on the product, camera only, nothing else moves"

#: Parts of a body, and what bodies do to a product. A hand alone is a person
#: to the video model: it has to belong to somebody, and Wan draws them.
#: «sprinkler arm» و «palm trees» آدم نیستند: با «arm»ِ تنها، جملهٔ خودِ آبپاش از صحنه بریده می‌شد و فقط «spraying water» می‌ماند (سناریوی ۱۹ اباوان)
_BODY = re.compile(
    r"\b(?:hands?|fingers?|(?:bare|human|outstretched|raised|muscular|his|her|their|someone's) arms?|arms? (?:reach\w*|crossed|outstretched|raised|hold\w*)|"
    r"faces?|lips|mouth|smil(?:e|es|ed|ing)|eyes|wrists?|palms?(?! (?:trees?|leaf|leaves|groves?|fronds?|oil))|"
    r"someone|somebody|anyone|holding|holds|grabs?|grabbing|reach(?:es|ing)?|picks? up|"
    r"sips?|sipping|wears|wearing|human|humans)\b",
    re.IGNORECASE,
)

#: Products a person naturally appears with: worn or applied on the body. Matched
#: as whole words of the product's name, category, tags and attributes —
#: never the shop's business type (a clothing shop's test coffee is coffee).
WEARABLE_WORDS = frozenset({
    # fa
    "لباس", "پوشاک", "پیراهن", "تیشرت", "تی‌شرت", "شلوار", "مانتو", "کت", "کاپشن",
    "ژاکت", "هودی", "سویشرت", "دامن", "بلوز", "تونیک", "پالتو", "جین", "شومیز",
    "کفش", "کتانی", "کتونی", "صندل", "بوت", "چکمه", "دمپایی", "کیف", "کوله",
    "عینک", "ساعت", "انگشتر", "گردنبند", "دستبند", "گوشواره", "جواهر", "زیورآلات",
    "بدلیجات", "کلاه", "شال", "روسری", "جوراب", "دستکش", "کمربند", "کراوات",
    "آرایش", "آرایشی", "رژ", "ریمل", "کرم", "لوسیون", "عطر", "ادکلن", "شامپو",
    "لاک", "مژه", "ساپورت", "لگ",
    # en
    "shirt", "t-shirt", "tshirt", "dress", "jacket", "coat", "pants", "trousers",
    "jeans", "skirt", "hoodie", "sweater", "blouse", "shoe", "shoes", "sneaker",
    "sneakers", "boot", "boots", "sandal", "sandals", "heels", "bag", "handbag",
    "backpack", "purse", "glasses", "sunglasses", "eyewear", "watch", "ring",
    "necklace", "bracelet", "earring", "earrings", "jewelry", "jewellery", "hat",
    "cap", "scarf", "hijab", "socks", "gloves", "belt", "tie", "makeup", "lipstick",
    "mascara", "cream", "lotion", "perfume", "cologne", "fragrance", "shampoo",
    "nail", "wig", "apparel", "clothing", "fashion", "wearable",
})

_TOKEN = re.compile(r"[\w‌\-]+", re.UNICODE)


def _product_words(product) -> list[str]:
    """واژه‌های هویتیِ محصول (نام، نوع، رنگ، …) را از متن‌های محصول درمی‌آورد."""
    texts = [
        str(getattr(product, "name", "") or ""),
        str(getattr(product, "short_description", "") or ""),
    ]
    try:
        category = getattr(product, "category", None)
        if category is not None:
            texts.append(str(getattr(category, "name", "") or ""))
    except Exception:  # noqa: BLE001
        pass
    tags = getattr(product, "tags", None) or []
    if isinstance(tags, list):
        texts += [str(t) for t in tags]
    try:
        for attribute in product.attributes.all()[:40]:
            texts.append(f"{attribute.key} {attribute.value}")
    except Exception:  # noqa: BLE001 — a product without attributes is fine
        pass
    words = []
    for token in _TOKEN.findall(" ".join(texts).lower()):
        words.append(token)
        # «کفش‌های» → «کفش»: the stem before a zero-width joiner
        if "‌" in token:
            words.append(token.split("‌", 1)[0])
    return words


def is_service(product) -> bool:
    """خدمات، آموزش یا نرم‌افزار (چیزی برای در دست گرفتن نیست)؟ ورودی: محصول یا None؛ خروجی: bool. قاعده همان قاعدهٔ راهنمای فیلم‌برداری است."""
    if product is None:
        return False
    from apps.shoot.plan import is_service as rule

    return rule(product)


def people_fit(product) -> bool:
    """Is this a product a person naturally appears with (worn, applied)?

    خدمات هم همین‌طور است: ویدیوی «توسعهٔ فردی و بدن‌سازیِ» چغر بی آدم فقط یک دسته کاغذ روی میز بود (سناریوی ۱۵، ۱۴۰۵/۱۰/۰۵) و کسی نگاهش نمی‌کرد."""
    if product is None:
        return False
    return any(word in WEARABLE_WORDS for word in _product_words(product)) or is_service(product)


def mentions_people(text: str) -> bool:
    """Does this text put a person — or a part of one — in the frame?"""
    text = text or ""
    return bool(_PEOPLE.search(people_only(text)) or _BODY.search(text))          # «model CUDU23» و «male thread» آدم نیستند


#: جای صحنه: «… in a sunny living room, soft daylight» (نه «in front of him»)
_ROOM = re.compile(r"\b(?:in|at|on) (?:a|an|the|his|her|their) (?!front\b|floor\b|mat\b|hand)[^.]*", re.IGNORECASE)


def speaks_on_camera(scene) -> bool:
    """آیا مشتری برای این صحنه «آدمِ گوینده در تصویر» را روشن کرده است؟"""
    return bool(getattr(scene, "speaker_on_camera", False))


def person_look(scene) -> str:
    """جمله‌ای که ظاهرِ آدمِ صحنه را می‌گوید («Candid photo of an Iranian man with …»)؛ بی آدم ⇒ خالی، گویندهٔ بی‌شرح ⇒ ``speaker_look``.

    دو صحنه با یک جملهٔ یکسان همان یک نفرند (``apps/content/same_person.py``)."""
    lines = [s.strip(" .") for s in re.split(r"(?<=[.!?])\s+", getattr(scene, "visual_prompt", "") or "")]
    return next((s for s in lines if s and _PEOPLE.search(people_only(s))), speaker_look(scene) if speaks_on_camera(scene) else "")


def speaker_look(scene) -> str:
    """ظاهرِ گوینده‌ای که سناریو شرحش نداده: نقش از ایدهٔ مشتری (باغدار، مربی، …)، زن یا مرد از ایده یا از صدای فروشگاه (``presenter_look``)."""
    script = getattr(scene, "script", None)
    idea = "؛ ".join(dict.fromkeys(str(x) for x in (getattr(script, "objective", ""), getattr(script, "concept", "")) if x))
    store = getattr(script, "store", None)
    voice = ""
    if store is not None:
        from services.audio.profile import gender_of

        voice = gender_of(store, getattr(script, "narration_language", "") or "fa")
    return presenter_look.look(idea, voice)


def speaker_place(scene) -> str:
    """جای گوینده از «جا و نور»ِ همان صحنه در سناریو («crop field, morning light»)؛ نبود ⇒ خالی."""
    state = getattr(scene, "state", None)
    state = state if isinstance(state, dict) else {}
    return presenter_look.place(state.get("location"), state.get("lighting"))


def speaker_visual(text: str, scene=None) -> str:
    """متنِ صحنهٔ «آدمِ گوینده»: از صحنهٔ سناریو فقط ظاهرِ آدم و جا می‌ماند؛ حالتِ بدن کنار می‌رود و کادر نمای نزدیکِ رو به دوربین می‌شود.

    ورودی: ``visual_prompt`` و خودِ صحنه؛ خروجی: متنِ انگلیسی. صحنه‌ای که آدم ندارد (کالا) گوینده‌اش را از ایدهٔ مشتری می‌گیرد، در همان جا.
    کالا در این نما نیست: صحنه‌های دیگر آن را از عکسِ واقعی نشان می‌دهند و این‌جا فقط از روی واژه شکلِ دیگری می‌گرفت."""
    lines = [s.strip(" .") for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip(" .")]
    look = next((s for s in lines if _PEOPLE.search(people_only(s))), "")
    rooms = [m.group(0).strip(" ,.") for s in lines if s != look for m in [_ROOM.search(s)] if m]
    room = rooms[-1][:1].upper() + rooms[-1][1:] if rooms else ""
    place = speaker_place(scene)
    return ". ".join(p for p in (SPEAKER_SHOT, look or speaker_look(scene), (room or place) if look else (place or room)) if p)


def people_allowed(scene, product=None, state: "SceneState | None" = None) -> bool:
    """May this scene show a person?

    Yes when the shop asked for one (the scene is marked «گوینده در تصویر»),
    or when the product is worn or applied on the body and the scene has a
    person in it. Otherwise the scene is product-only.
    """
    if bool(getattr(scene, "speaker_on_camera", False)):
        return True
    if not people_fit(product):
        return False
    return has_people(scene, state) or mentions_people(getattr(scene, "visual_prompt", "") or "")


_CLAUSE = re.compile(r"(?<=[.;,!?])\s+")
#: جایی که «چیز» از «جا و حال»ِ صحنه جدا می‌شود («… interface on a tablet | in a bright gym»)
_PLACE = re.compile(r"\s+(?=(?:with|while|beside|next to|near|in front of|inside|in an?|in the|on an?|on the|against)\s)", re.IGNORECASE)
_JOINER = re.compile(
    r"\s+(?=(?:with|while|as|and|beside|next to|near|by|in front of|then|where)\s)",
    re.IGNORECASE,
)


#: رابطِ برنامه، سایت و سند: چیزی که مدلِ ویدیو با حروفِ بی‌معنی از خودش می‌سازد (ویدیوی چغر، ۱۴۰۵/۱۰/۰۵: «اپِ Cheghr» با انگلیسیِ من‌درآوردی)
_INTERFACE = re.compile(
    r"\b(?:apps?|mobile application|interfaces?|ui|ux|dashboards?|screenshots?|web ?(?:site|page)s?|home ?page|"
    r"notifications?|pdfs?|documents?|charts?|graphs?|infographics?|spreadsheets?|qr(?: codes?)?|browser|software|"
    r"user panel|text overlays?|typography|lettering|handwriting)\b", re.IGNORECASE)
#: وسیله‌ای که صفحه‌اش در قاب است؛ برای فروشگاهی که خودِ همین وسیله را می‌فروشد مجاز است
_DEVICE = re.compile(r"\b(?:tablets?|smart ?phones?|phones?|laptops?|(?:computer|touch)?-?screens?|monitors?|ipads?)\b", re.IGNORECASE)
#: برگهٔ چاپی (برنامه، راهنما، بروشور): مدلِ ویدیو رویش حروفِ بی‌معنی می‌کشد؛ فقط برای چاپخانه و فروشندهٔ کتاب می‌ماند
_PRINTED = re.compile(
    r"\b(?:printed (?:\w+ ){0,2}(?:plans?|guides?|sheets?|pages?|materials?|cards?|papers?)|brochures?|booklets?|flyers?|leaflets?|certificates?|"
    r"(?:workout|training|nutrition(?:al)?|meal|diet) (?:plans?|guides?|schedules?|charts?|logs?)|clipboards?|paperwork|stacks? of papers?)\b", re.IGNORECASE)
PRINT_WORDS = frozenset({"چاپ", "کتاب", "دفتر", "دفترچه", "بروشور", "کاتالوگ", "پوستر", "کارت", "تقویم", "سررسید", "مجله", "book", "notebook", "planner", "print", "poster", "card"})
#: «branded with the Chegar logo»: نشانِ برند را مدل غلط می‌کشد؛ نشانِ درست را خودِ سامانه روی ویدیو می‌گذارد
_BRAND_MARK = re.compile(r",?\s*\b(?:(?:branded|marked|printed|engraved|embossed) with (?:the |a |its |their )?[^.,;]*|(?:with|bearing|featuring|showing) (?:the |a |its |their )?(?:[\w'-]+ ){0,3}logos?(?: [^.,;]*)?)", re.IGNORECASE)
#: «no text, no letters, no typography» خودش قید است، نه چیزی که در قاب باشد
_NEGATED = re.compile(r"\b(?:no|without|free of)\b[^.;,]*", re.IGNORECASE)
#: پرامپتی که پس از بریدن فقط جا و نور دارد («in a bright gym, …») یک موضوع می‌خواهد
_STARTS_WITH_PLACE = re.compile(r"^(?:in|on|inside|with|against|next to|near|beside|while)\b", re.IGNORECASE)
#: واژه‌هایی در نام یا دستهٔ محصول که یعنی خودِ محصول صفحه دارد
DEVICE_WORDS = frozenset({
    "گوشی", "موبایل", "تبلت", "لپ‌تاپ", "لپتاپ", "مانیتور", "تلویزیون", "رایانه", "کامپیوتر", "نمایشگر", "قاب", "گلس", "شارژر", "هولدر",
    "phone", "smartphone", "tablet", "laptop", "monitor", "tv", "television", "computer", "ipad", "iphone", "case", "charger",
})
#: در متنِ مثبت گفته می‌شود (Wan با cfg برابرِ ۱ پرامپتِ منفی را نمی‌خواند)
NO_SCREENS = "no app interface, no screens, no documents, no writing anywhere"


#: کالاهایی که مدلِ متن از خودش به صحنه می‌آورد و فروشگاه نمی‌فروشد (فیلم‌نامهٔ ۱۱ چغر: «protein powders, vitamins» برای یک برنامهٔ تمرین).
#: تبلیغِ مکمل، دارو و سیگار بی مجوز برای فروشگاه دردسر می‌سازد؛ فقط وقتی می‌ماند که در نام یا دسته یا ویژگیِ خودِ محصول باشد.
_FOREIGN_GOODS = re.compile(
    r"\b(?:protein (?:powders?|shakes?|bars?)|whey|creatine|supplements?|vitamins?|pills?|capsules?|tablets of|steroids?|"
    r"medicines?|medications?|drugs?|syringes?|injections?|cigarettes?|vapes?|tobacco|alcohol(?:ic)?|beers?|wines?|whisk(?:e)?ys?)\b",
    re.IGNORECASE)
#: واژه‌هایی که اگر در دادهٔ خودِ محصول باشد یعنی فروشگاه همین کالا را می‌فروشد
_FOREIGN_GOODS_WORDS = frozenset({
    "مکمل", "پروتئین", "پروتئینی", "کراتین", "ویتامین", "قرص", "کپسول", "دارو", "دارویی", "سیگار", "تنباکو",
    "protein", "whey", "creatine", "supplement", "supplements", "vitamin", "vitamins", "pill", "capsule", "medicine", "tobacco",
})


def shows_foreign_goods(text: str, product=None) -> bool:
    """آیا متن کالایی (مکمل، دارو، سیگار …) را در قاب می‌گذارد که فروشگاه آن را نمی‌فروشد؟ ورودی: متنِ انگلیسیِ صحنه، محصول؛ خروجی: bool."""
    if not _FOREIGN_GOODS.search(_NEGATED.sub(" ", text or "")):
        return False
    return not (product is not None and any(w in _FOREIGN_GOODS_WORDS for w in _product_words(product)))


#: «Close-up of a printed,» + «branded PDF workout plan» یک عبارت است (همین‌طور «a list of small,» + «written goals»): بریدنِ نیمهٔ دوم، نیمهٔ اول را بی‌معنی می‌گذارد
_OPEN_PHRASE = re.compile(r"\b(?:a|an|the|its|this|that|some)\s+[\w-]+(?:\s+[\w-]+)?,$|\b(?:of|with|and|for)\s+[\w-]+,$", re.IGNORECASE)
_NEW_PHRASE = re.compile(r"^(?:a|an|the|its|this|that|some|and|or|but|now|then|with|while|in|on|at|by|next|near|beside|against|"
                         r"\w+ing|soft|warm|bright|natural|studio|no|without)\b", re.IGNORECASE)
_PARTICIPLE = re.compile(r"^\w+ing\b", re.IGNORECASE)


def _cut_open_phrase(kept: list[str], clause: str) -> bool:
    """پس از حذفِ `clause`: اگر تکهٔ پیشین نیمه‌کارهٔ همان عبارت بود («… of a printed,») آن هم برداشته می‌شود. خروجی: آیا چیزی برداشته شد."""
    if kept and _OPEN_PHRASE.search(kept[-1]) and not _NEW_PHRASE.match(clause.strip()):
        kept.pop()
        return True
    return False


def lost_subject(before: str, after: str) -> bool:
    """آیا پس از پاک‌سازی، موضوعِ صحنه (جملهٔ اول) از دست رفته و فقط نور و سبک مانده؟

    ورودی: پرامپتِ پیش و پس از پاک‌سازی؛ خروجی: bool. جایی به کار می‌رود که متنِ مانده خوش‌ساخت است ولی چیزی برای دیدن ندارد.
    """
    first = re.split(r"(?<=[.;!?])\s+", (before or "").strip(), maxsplit=1)[0]
    words = {w for w in re.findall(r"[a-z]{4,}", first.lower())} - {"close", "with", "shot", "wide", "view"}
    if not words:
        return not (after or "").strip()
    left = set(re.findall(r"[a-z]{4,}", (after or "").lower()))
    return not (words & left)


def without_brand_mark(text: str) -> str:
    """عبارتِ «با نشانِ برند» از پرامپتِ صحنه بیرون می‌آید («guides, branded with the X logo.» ⇒ «guides.»)؛ قیدِ «no logos» می‌ماند."""
    return re.sub(r"\s+([.,;])", r"\1", _BRAND_MARK.sub("", text or "")).strip()


def shows_screen(text: str, product=None) -> bool:
    """آیا این متن رابطِ برنامه، سایت، سند یا صفحهٔ روشنِ یک وسیله را در قاب می‌گذارد؟

    ورودی: text (پرامپتِ انگلیسیِ صحنه)، product (اختیاری؛ فروشندهٔ گوشی و لپ‌تاپ خودِ وسیله را نشان می‌دهد)؛ خروجی: bool.
    """
    text = _NEGATED.sub(" ", text or "")
    if _INTERFACE.search(text):
        return True
    if _PRINTED.search(text) and not (product is not None and any(w in PRINT_WORDS for w in _product_words(product))):
        return True
    sells_device = product is not None and any(w in DEVICE_WORDS for w in _product_words(product))
    return bool(_DEVICE.search(text)) and not sells_device


def without_screens_text(text: str, product=None) -> str:
    """بخش‌هایی از پرامپتِ صحنه که رابطِ برنامه یا سند را نشان می‌دهد بیرون می‌آید و بقیه (جا، نور، سبک) می‌ماند.

    «the Cheghr app interface on a tablet, in a bright gym, warm light» ⇒ «in a bright gym, warm light».
    """
    return _without(text, lambda part: shows_screen(part, product))


def without_foreign_goods_text(text: str, product=None) -> str:
    """پرامپتِ صحنه بی کالایی که فروشگاه نمی‌فروشد (مکمل، دارو …). ورودی/خروجی: متنِ انگلیسی."""
    return _without(text, lambda part: shows_foreign_goods(part, product))


def _without(text: str, unwanted) -> str:
    """هر تکه‌ای از متن را که `unwanted(تکه)` درست باشد بیرون می‌آورد و جملهٔ نیمه‌کاره جا نمی‌گذارد. خروجی: متنِ پاک."""
    kept: list[str] = []
    dangling = False  # موضوعِ جمله رفته است: «showcasing a clean design» که به آن وصل بود هم می‌رود
    for clause in _CLAUSE.split((text or "").strip()):
        if not clause.strip():
            continue
        ends_sentence = clause.rstrip().endswith((".", "!", "?", ";"))
        if not unwanted(clause):
            if not (dangling and _PARTICIPLE.match(clause.strip())):
                kept.append(clause.strip())
            dangling = dangling and not ends_sentence
            continue
        rest = [p.strip() for p in _PLACE.split(clause) if p.strip() and not unwanted(p)]
        if rest and len(" ".join(rest).split()) >= 3:
            kept.append(" ".join(rest).rstrip(".;,!? ") + ("," if clause.rstrip().endswith(",") else ""))
            dangling = False
        else:
            _cut_open_phrase(kept, clause)
            dangling = not ends_sentence
    out = " ".join(kept).strip().rstrip(",;").strip()
    return f"A tidy real-world scene {out}" if _STARTS_WITH_PLACE.match(out) else out


def without_screens(state: "SceneState | None", product=None) -> "SceneState | None":
    """همان وضعیتِ پیوستگی بی اشیا، جا یا کنشی که رابط و سند را به صحنهٔ بعد می‌برد."""
    if state is None:
        return None
    nxt = SceneState.from_dict(state.as_dict())
    nxt.objects = [o for o in nxt.objects if not shows_screen(o, product)]
    if shows_screen(nxt.action, product):
        nxt.action = CAMERA_ONLY_MOTION
    if shows_screen(nxt.location, product):
        nxt.location = ""
    return nxt


#: «A hand holding a Lay-flat mini valve» ⇒ موضوع شیر است، نه دست
_EN_NAME_KEY = re.compile(r"\(en\)|\ben\b|english|انگلیسی", re.IGNORECASE)
_HELD = re.compile(r"\b(?:(?:a|an|the|two|both|someone's|his|her|their)\s+)?(?:[\w'-]+\s+){0,3}?(?:hands?|fingers|man|woman|person|farmer|worker|gardener|technician|engineer)\b"
                   r"(?:\s+(?:in|with|of|wearing)\s+[\w' -]+?)?\s+(?:is\s+|are\s+|carefully\s+|gently\s+|slowly\s+)*"
                   r"(?:holding|holds|installing|installs|connecting|connects|attaching|attaches|inserting|inserts|showing|shows|using|uses|placing|places|adjusting|adjusts|"
                   r"opening|opens|turning|turns|presenting|presents|picking up|picks up)\s+(?=(?:a|an|the|two|three|several|some)\s+\w)", re.IGNORECASE)
_PERSIAN_BITS = re.compile(r"\s*\([^()]*[\u0600-\u06FF][^()]*\)|[«»]|[\u0600-\u06FF\u200c]+(?:\s+[\u0600-\u06FF\u200c]+)*")
_CODES_ON_LABELS = re.compile(r"\s+(?:with|and|showing|displaying|bearing)\s+(?:their\s+|its\s+|the\s+)?(?:[\w-]+\s+){0,2}?(?:codes?|part numbers?|prices?|price tags?|labels?|stickers?)\b"
                              r"(?:\s+(?:clearly\s+)?(?:printed|written|shown|displayed|visible))?(?:\s+on\s+(?:[\w-]+\s+){0,2}?(?:labels?|tags?|stickers?|them|it))?", re.IGNORECASE)


def product_in_hand(text: str) -> str:
    """کالایی که در دستِ کسی توصیف شده موضوعِ صحنه می‌شود: «A hand holding a valve, 20mm» ⇒ «Close-up of a valve, 20mm».

    پیش از `without_people_text` صدا زده می‌شود؛ بی آن، بریدنِ «دست» خودِ کالا را هم می‌برد و از صحنه فقط «20mm, on a white background» می‌ماند
    (فیلم‌نامهٔ ۲۲ اباوان). ورودی/خروجی: متنِ انگلیسیِ صحنه."""
    out = _HELD.sub("Close-up of ", text or "", count=1)
    return re.sub(r"\b(?:extreme |tight |medium )?(?:close-up(?: shot)?|shot|view|photo) (?:of )?close-up of\b", "Close-up of", out, flags=re.IGNORECASE)


def readable_scene(text: str) -> str:
    """پرامپتِ صحنه بی واژهٔ فارسی (رمزگذارِ انگلیسیِ مدل آن را نمی‌فهمد) و بی «کد و قیمت روی برچسب» (مدلِ ویدیو نوشته را درهم می‌کشد). ورودی/خروجی: متن."""
    out = _CODES_ON_LABELS.sub("", _PERSIAN_BITS.sub("", text or ""))
    return re.sub(r"\s{2,}", " ", re.sub(r"\s+([.,;])", r"\1", out)).strip()


def without_people_text(text: str) -> str:
    """The scene's words with every clause that puts a person in cut out.

    "The same coffee cup, now with a hand reaching for it, warm lighting" →
    "The same coffee cup, warm lighting". A clause is first cut at its joining
    words ("A cup of coffee with a hand reaching for it" keeps "A cup of
    coffee"), so the product's own description survives.
    """
    kept: list[str] = []
    for clause in _CLAUSE.split((text or "").strip()):
        if not clause.strip():
            continue
        if not mentions_people(clause):
            kept.append(clause.strip())
            continue
        head: list[str] = []
        for piece in _JOINER.split(clause):
            if mentions_people(piece):
                break
            head.append(piece.strip())
        # "now with a hand…" would leave a lone "now": not a description.
        if len(" ".join(head).split()) >= 2:
            kept.append(" ".join(head).rstrip(".;,!? ") + ("," if clause.rstrip().endswith(",") else ""))
    out = " ".join(kept).strip().rstrip(",;").strip()
    return _LEFT_OVER.sub("", out).strip()


#: «A farmer, looking directly at the camera. The sprinkler …»: آدم رفت و «looking directly at the camera.» تنها مانده بود (سناریوی ۶۱ اباوان)
_LEFT_OVER = re.compile(r"(?:(?<=^)|(?<=[.!?] ))(?:now |then )?(?:looking|facing|smiling|talking|speaking|gesturing|nodding|waving|pointing)\b[^.]*\b(?:camera|viewers?|lens)\b[^.]*(?:\.\s*|$)", re.IGNORECASE)


def without_people(state: "SceneState | None") -> "SceneState | None":
    """The same state with nobody in it: no characters, no clothing, and an
    action only if it is not a person's."""
    if state is None:
        return None
    nxt = SceneState.from_dict(state.as_dict())
    nxt.characters = []
    nxt.clothing = []
    if mentions_people(nxt.action):
        nxt.action = CAMERA_ONLY_MOTION
    return nxt


def _visual_subject(product) -> str:
    """An English description of the product from its photo analysis, if any."""
    try:
        intelligence = getattr(product, "intelligence", None)
        rows = list(getattr(intelligence, "visual_analysis", None) or [])
    except Exception:  # noqa: BLE001 — no analysis is the common case
        rows = []
    for row in rows:
        text = str((row or {}).get("what_is_visible", "") if isinstance(row, dict) else "").strip()
        letters = [ch for ch in text if ch.isalpha()]
        if letters and sum(ch.isascii() for ch in letters) / len(letters) > 0.8:
            text = without_people_text(text) or ""
            if text:
                return _trim_words(text, 16)
    return ""


def service_shot_prompt(state: "SceneState | None" = None) -> str:
    """صحنهٔ خدماتی که سناریو برایش چیزِ قابل‌کشیدن ننوشته: یک آدمِ مصمم در جای خودِ همان کار. ورودی: وضعیتِ صحنه؛ خروجی: پرامپتِ انگلیسی."""
    who = ", ".join(state.characters[:2]) if state is not None and state.characters else "a determined Iranian adult"
    where = state.location if state is not None and state.location else "a bright tidy room beside a large window"
    light = state.lighting if state is not None and state.lighting else "soft natural morning light"
    return (f"{who[:1].upper()}{who[1:]} calmly busy with the day's first task in {where}, {light}, documentary style, sharp focus, "
            "true-to-life colours, shallow depth of field, no text, no letters, no logos")


def product_shot_prompt(product=None, *, product_name: str = "",
                        state: "SceneState | None" = None) -> str:
    """A product-faithful visual prompt built from what we know about the product.

    Used when the script model wrote no visual for a scene, or when cutting
    the person out of its visual left nothing about the product. The video
    starts from the shop's own photo, so "the product from the reference
    photo" is enough for Wan when the name is not English.
    """
    if product is not None and not product_name and is_service(product):
        return service_shot_prompt(state)
    subject = (
        product_name
        or (english_name(product) if product is not None else "")
        or (_visual_subject(product) if product is not None else "")
        or "the product from the reference photo"
    )
    parts = [f"Commercial product shot of {subject}, centred and fully visible"]
    if state is not None and state.location:
        parts.append(f"in {state.location}")
    else:
        parts.append("on a clean surface with a softly blurred background")
    parts.append(f"{state.lighting} lighting" if state is not None and state.lighting
                 else "soft warm studio lighting")
    parts.append("sharp focus, true-to-life colours, shallow depth of field")
    parts.append("no text, no letters, no logos")
    return ", ".join(parts)


#: What to ask for differently when a QC cause names the problem. Keyed by the
#: cause names the QC and repair layers use.
HINTS = {
    # From the mouth-movement check: the person moved their lips on a
    # voice-over scene. Stronger than MOUTH_CLOSED, which was already there.
    "TALKING": (
        "mouth firmly closed for the whole clip, lips pressed together and still, "
        "no talking, no speech, silent calm expression"
    ),
    "ANATOMY": "hands still or out of frame, no close-up of hands, product held steady",
    "OBJECT_CONSISTENCY": (
        "the exact same {product} throughout, same shape, colour and logo, fully "
        "visible, never duplicated or replaced"
    ),
    "CHARACTER_CONSISTENCY": "the same single person, same face and clothing, nobody else enters",
    "ARTIFACTS": "clean sharp footage, stable geometry, no smearing",
    "FROZEN": "continuous gentle camera movement through the whole clip",
    "MOTION_JUMP": "one slow continuous camera move, no cuts, no scene change",
    "BLACK": "well-lit, evenly exposed studio lighting on the product",
    "DARK": "bright, well-lit scene with soft even studio lighting on the product",
    "FLICKER": "steady constant lighting, no flicker",
    "COLOUR_DRIFT": "constant colour and lighting from the first frame to the last",
    # From the vision QC: somebody appeared in a scene that is product-only.
    "UNWANTED_PERSON": (
        "empty scene with only the product, no person, no hands, no face, "
        "nobody enters the frame"
    ),
}

#: Causes that mean "the motion the script asked for was too much for the
#: model" — on a retry the camera does the simplest thing that still moves.
_SIMPLIFY_MOTION_FOR = {"ANATOMY", "OBJECT_CONSISTENCY", "ARTIFACTS", "MOTION_JUMP", "UNWANTED_PERSON"}
SIMPLE_MOTION = "slow push-in on the product, camera only, nothing else moves"
#: همان برای صحنه‌ای که آدم دارد و کالایی در آن نیست: ساده‌ترین حرکتی که هنوز زنده است
SIMPLE_MOTION_PERSON = "the person stays in place, breathes calmly, blinks and shifts their weight slightly, the camera pushes in very slowly"


def _trim_words(text: str, budget: int) -> str:
    """Cut at a sentence boundary before the budget when there is one; never
    mid-word."""
    words = (text or "").split()
    if len(words) <= budget:
        return " ".join(words)
    kept = " ".join(words[:budget])
    for stop in (". ", "; ", ", "):
        cut = kept.rfind(stop)
        if cut > len(kept) * 0.6:
            return kept[:cut].rstrip(".;, ")
    return kept.rstrip(".;, ")


def english_name(product) -> str:
    """The product's name if the video model can read it, else ''.

    Wan's text encoder is trained on English; a Persian product name inside an
    otherwise English prompt is noise at best. The scene text — which the
    script model writes in English — already describes the product, so when
    the name is Persian the anchors say "the product" and lean on that.
    """
    name = str(getattr(product, "name", "") or "").strip()
    if not name:
        return ""
    latin = sum(1 for ch in name if ch.isascii() and ch.isalpha())
    other = sum(1 for ch in name if ch.isalpha() and not ch.isascii())
    if latin >= 3 and latin >= other:
        return name[:60]
    # نامِ فارسی: ویژگیِ «نام (en)» اگر ثبت شده باشد («Lay-flat mini valve»)، همان چیزی است که مدلِ ویدیو می‌فهمد
    try:
        for attr in product.attributes.all():
            value = str(attr.value or "").strip()
            if _EN_NAME_KEY.search(str(attr.key or "")) and len(re.findall(r"[A-Za-z]", value)) >= 3 and value.isascii():
                return value[:60]
    except Exception:  # noqa: BLE001 — محصولِ ساختگیِ بی‌دیتابیس
        pass
    return ""


def base_state(product=None) -> SceneState:
    """What every segment of this product's video must keep, before the script
    says anything: the product itself and its colour.

    The script prompt asks for a per-scene state, but a model that answers
    without one — the common case with small local models — must not leave the
    continuity clause empty, which is how "the same handbag" became "a
    handbag" between segments one and two.
    """
    state = SceneState()
    if product is None:
        return state
    name = english_name(product)
    if name:
        state.objects = [name]
    colours: list[str] = []
    try:
        for attribute in product.attributes.all()[:40]:
            key = str(getattr(attribute, "key", "") or getattr(attribute, "name", "")).lower()
            value = str(getattr(attribute, "value", "") or "").strip()
            if value and any(word in key for word in ("رنگ", "color", "colour")):
                for part in value.replace("،", ",").replace("/", ",").split(","):
                    part = part.strip()[:30]
                    if part and part not in colours:
                        colours.append(part)
    except Exception:  # noqa: BLE001 — a product without attributes is fine
        pass
    state.colors = colours[:3]
    return state


def absorb_observed(state: SceneState, observed: dict | None) -> SceneState:
    """Fill what the script left empty with what the vision QC actually saw.

    Fill-only-empty on purpose: the script's own declared values win, and a
    hallucinated colour cannot overwrite a stated one. Called only after a
    passing QC, never on a failed or unchecked report — see the pipeline.
    """
    if not observed:
        return state
    nxt = SceneState.from_dict(state.as_dict())
    colours = [str(c) for c in (observed.get("product_colours") or []) if str(c).strip()]
    clothing = [str(c) for c in (observed.get("clothing") or []) if str(c).strip()]
    background = str(observed.get("background") or "").strip()
    try:
        people = int(observed.get("people", 0) or 0)
    except (TypeError, ValueError):
        people = 0
    if not nxt.colors and colours:
        nxt.colors = colours[:3]
    if not nxt.clothing and clothing:
        nxt.clothing = clothing[:3]
    if not nxt.location and background:
        nxt.location = background[:80]
    if people == 0:
        # A product-only shot must not carry "the same person" into the next
        # prompt: that clause invites a person into a frame that had none.
        nxt.characters = []
        nxt.clothing = []
    return nxt


#: «Candid photo of an Iranian man with … . Candid photo of the man. He sits …»: جملهٔ دوم چیزی نمی‌گوید و سقفِ واژه را می‌خورد
_LOOK_AGAIN = re.compile(r"(?<=[.!?] )(?:candid )?photo of the (?:[a-z]+ ){0,2}(?:man|woman|person|boy|girl|lady|coach|trainer|farmer|gardener|worker)\.\s*", re.IGNORECASE)


def compile_prompt(
    scene,
    state: SceneState | None,
    *,
    still: bool = False,
    product_name: str = "",
    hints=(),
    attempt: int = 1,
    base_negative: str = "",
    allow_people: bool | None = None,
    product=None,
) -> tuple[str, str]:
    """(positive, negative) for one Wan segment.

    Order inside the positive is the order of importance to the model: with a
    person, what moves comes first and the scene is short (the start picture
    already shows it); without one, the scene, its motion, the anchors, the
    continuity, then the repair hint. On a
    retry for a cause that implies the motion was too ambitious, the motion is
    replaced by the simplest move that still moves.

    `allow_people=False` renders the scene product-only (see `people_allowed`):
    the person is cut out of the scene's words and the continuity, the motion
    becomes the camera's, and "product only, no people" is said right after
    the scene. None keeps the scene as written (callers that predate the rule).

    `still=True` — دستورِ عکسِ شروع، نه ویدیو: صحنهٔ آدم‌دار کامل می‌ماند (ظاهر، حالتِ تن، جا، نور) و حرکت و قیدهای ویدیو گفته نمی‌شود.
    گوینده و صحنهٔ بی آدم با هر دو مقدار یکی‌اند.
    """
    causes = [str(c).upper() for c in (hints or []) if c]
    product_only = allow_people is False
    visual = (getattr(scene, "visual_prompt", "") or "").strip()
    motion = (getattr(scene, "motion_prompt", "") or "").strip()
    if product_only:
        state = without_people(state)
        cleaned = without_people_text(visual)
        if len(cleaned.split()) < 4:
            cleaned = product_shot_prompt(product, product_name=product_name, state=state)
        visual = cleaned
        if not motion or mentions_people(motion):
            motion = CAMERA_ONLY_MOTION
    elif not visual:
        visual = product_shot_prompt(product, product_name=product_name, state=state)
    # سناریوهای پیشین هم «app interface on a tablet» دارند؛ همین‌جا هم بیرون می‌آید
    screens = shows_screen(visual, product)
    if screens:
        visual = without_screens_text(visual, product)
        if len(visual.split()) < 4:
            visual = product_shot_prompt(product, product_name=product_name, state=without_screens(state, product))
    state = without_screens(state, product)
    if shows_screen(motion, product):
        motion = CAMERA_ONLY_MOTION
    on_camera = speaks_on_camera(scene) and not product_only
    if on_camera:
        visual, motion = speaker_visual(visual, scene), SPEAKER_MOTION
    people = (not product_only) and (on_camera or has_people(scene, state))
    picture = still and people and not on_camera
    visual = _LOOK_AGAIN.sub("", visual)
    scene_text = _trim_words(visual, SPEAKER_WORD_BUDGET if on_camera else STILL_WORD_BUDGET if picture else VIDEO_SCENE_WORD_BUDGET if people else SCENE_WORD_BUDGET)
    if attempt > 1 and not on_camera and any(c in _SIMPLIFY_MOTION_FOR for c in causes):
        motion = SIMPLE_MOTION_PERSON if people and is_service(product) else SIMPLE_MOTION
    motion = _trim_words(motion, MOTION_WORD_BUDGET)
    if people:                                              # دست روی شانهٔ دیگری دستِ سوم می‌کشد: عکس و حرکت هر دو همان متنِ تازه را می‌گیرند
        scene_text, motion = framing.touching(scene_text), framing.touching(motion)
    if people and motion and not on_camera:                 # گوینده دوربینِ ثابتِ خودش را دارد
        # تکه‌ای که چیزِ نبوده‌ای را می‌آورد (غبار، عینک، حیوان) کنار می‌رود؛ کارِ اصلی، که شاید خودِ کاربر نوشته، می‌ماند
        seen = " ".join(str(x) for x in (getattr(scene, "visual_prompt", ""), visual, state, product_name, getattr(product, "name", "")) if x)
        motion = framing.kept(framing.gentle(framing.tucked(framing.grounded(framing.calm(motion), seen, lead=True), seen), visual), visual)
    if people and not on_camera:                            # آدمِ خواب: به‌جای حرکت، سکون (صحنهٔ دیگر دست نمی‌خورد)
        motion, scene_text = framing.still(motion, visual), framing.unopened(scene_text, visual)
    if people and motion:
        motion = motion[0].upper() + motion[1:]

    # آدم دارد ⇒ اول حرکت، بعد صحنه؛ کالا دارد ⇒ اول خودِ کالا (که باید همان بماند)
    parts = [scene_text] if picture else [motion, scene_text] if people else [scene_text]
    if product_only:
        parts.append(PRODUCT_ONLY)
    if screens:
        parts.append(NO_SCREENS)
    if motion and not people:
        parts.append(f"Motion: {motion}")
    if people:
        # Right after the motion: it is about the motion of one body part,
        # and it outranks the generic anchors.
        parts.append(ON_CAMERA if on_camera else "" if framing.asleep(visual) else MOUTH_CLOSED)      # آدمِ خواب: سکونش در خودِ حرکت گفته شده
    # خدمات کالایی ندارد که «همان بماند»؛ جمله‌اش مدل را به گذاشتنِ یک شیشه یا جعبه وامی‌داشت
    if picture:
        parts.append(STILL_ANCHORS)
    elif people:
        parts.append((_SAME_PERSON if on_camera or is_service(product) else _SAME_PRODUCT) + PERSON_ANCHORS)
    else:
        parts.append(QUALITY_ANCHORS)

    continuity = state.continuity_prompt() if state else ""
    if continuity and not on_camera and getattr(scene, "transition", None) != "NEW_SCENE":
        parts.append(_trim_words(continuity, CONTINUITY_WORD_BUDGET))

    for cause in causes:
        template = HINTS.get(cause)
        if template:
            parts.append(template.format(product=product_name or "product"))

    positive = ". ".join(p.rstrip(". ") for p in parts if p).strip() + "."
    # Harmless at cfg 1 (skipped), and it works the day the workflow moves to
    # a guided sampler. Not for a lip-sync scene: the mouth will be redrawn
    # anyway, and forbidding it could fight the model's frontal face.
    talking = TALKING_NEGATIVE if people and not on_camera else ""
    nobody = NO_PEOPLE_NEGATIVE if product_only else ""
    negative = ", ".join(
        part for part in (base_negative.strip().rstrip(","), VIDEO_NEGATIVE, talking, nobody) if part
    )
    return positive, negative
