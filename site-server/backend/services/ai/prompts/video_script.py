"""پرامپتِ فیلم‌نامهٔ ساخت‌یافتهٔ ویدیوی تبلیغاتی (فاز ۱۱): `visual_prompt`/`motion_prompt` انگلیسی‌اند
(برای FLUX/Wan) و گفتار به زبانِ انتخابی. توابع: `build_video_script_prompt`،
`validate_video_script`.

Versioned prompt for the structured advertising video script (Phase 11).

visual_prompt / motion_prompt are ENGLISH (they feed FLUX / Wan 2.2 diffusion
models); narration/concept/cta follow the chosen narration language (fa/en) —
they feed the TTS voice-over and the user.
"""
import json
import re

from ..modest import MODEST_RULE, modest_people
from ..promise import promised_points
from . import moves
from .product_analysis import brand_context, product_context
from .spoken import clean_line

VIDEO_SCRIPT_PROMPT_ID = "video_script"
#: 7: product-only by default (no invented people/hands), camera-only motion,
#: a per-scene "people" flag, and a validator that repairs instead of dropping
#: a scene whose visual is missing or under another key.
#: 9: no app interface / screens / documents in a scene (the video model invents gibberish ones).
#: 10: the script must DELIVER its objective («سه عادت» ⇒ three named habits, one per scene, listed in `points`),
#: and no goods the shop does not sell (supplements, medicine) in a scene.
#: 11: خدمات و آموزش آدمِ واقعی نشان می‌دهد (هر صحنه جایی دیگر)، نه کاغذ و نشان؛ «تضمین» و شعارِ توخالی در گفتار نمی‌آید.
#: 12: کالا در جای واقعیِ کاربردش نشان داده می‌شود (آبپاش کنارِ مزرعه)، نه «استودیو»؛ صحنهٔ آخر دعوت را به زبان می‌آورد.
#: 14: قاعدهٔ خدمات نمونهٔ آماده ندارد (مدل همان «بستنِ بندِ کفش» را برای هر فیلم رونویسی می‌کرد)؛ تصویرِ نکته و خبر از خودِ نکته و خبر می‌آید.
VIDEO_SCRIPT_PROMPT_VERSION = "14"

NARRATION_LANGUAGES = {
    "fa": "Persian (Farsi)",
    "en": "English",
}

VIDEO_SCRIPT_SYSTEM = (
    "You are an expert advertising video director for social-media product ads. "
    "You always answer with a single valid JSON object and nothing else. "
    "visual_prompt and motion_prompt values must be in ENGLISH (they are used by "
    "image/video diffusion models). concept, narration and cta must be in the "
    "narration language specified in the prompt."
)

TRANSITIONS = {"CONTINUE", "TRANSITION", "NEW_SCENE"}

MAX_SCENES = 12

def _points_rule(objective: str, scene_count: int, segment_duration: int) -> str:
    """قاعدهٔ «به قولِ عنوان عمل کن» برای پرامپت؛ وقتی قولی نیست قاعدهٔ کوتاهِ عمومی."""
    count = promised_points(objective)
    if not count:
        return (
            "- points: before the scenes, list in `points` the concrete things the viewer learns, one short phrase "
            "per scene, in the narration language. Each scene's narration delivers its own point in plain words.\n"
        )
    shared = "" if count <= scene_count else (
        f" There are more points than scenes, so a scene names two of them briefly (within its {segment_duration} seconds)."
    )
    return (
        f"- THE OBJECTIVE PROMISES {count} THINGS. List exactly those {count} in `points` first: each one a concrete "
        "action or fact the viewer can use today (what, how long or how often), in the narration language, no slogan. "
        "Then the narration must SAY every one of them, in order. The viewer came for these, "
        f"so do not talk about the shop instead of them.{shared} The shop is named once, in the last scene, as the next step.\n"
    )


_PRODUCT_ONLY_RULE = (
    "- PRODUCT ONLY, NO PEOPLE: show the product and its setting, nothing else. "
    "Do NOT put people, hands, fingers, faces, smiles or any body part in any "
    "visual_prompt, motion_prompt or state — a person who appears from nowhere "
    "looks fake in a generated video. The ONLY exception is a product worn or "
    "applied on the body (clothing, shoes, bags, jewellery, glasses, watches, "
    "cosmetics, perfume): then a person may appear in that scene and it sets "
    '"people": true. Every other scene sets "people": false and '
    '"characters": [].\n'
)
#: بیننده باید در یک نگاه بفهمد این کالا به کارِ او می‌آید؛ آبپاشِ مزرعه جلوی گلدانِ آپارتمان نمی‌فروشد
_PLACE_RULE = (
    "- REAL PLACE OF USE: set every scene where the buyer really uses this product, and write that place in state.location in a few "
    "words, with a flat surface the product can stand on. Examples: a farm sprinkler or pipe fitting: a stone ledge at the edge of a "
    "green crop field in the morning; coffee: a wooden counter in a warm kitchen; a drill: a workbench in a bright workshop; a "
    "notebook: a desk by a window. The place must fit the target audience. 'studio', 'plain background' and 'concrete surface' are "
    "NOT places: use a studio only for jewellery, perfume or cosmetics. Lighting is the natural light of that place.\n"
)
#: خدمات چیزی برای نشان دادن ندارد؛ بیننده باید خودش را در صحنه ببیند
_SERVICE_RULE = (
    "- THIS IS A SERVICE: THERE IS NO OBJECT TO SHOW. Every scene shows one or two real Iranian adults living what this service is about, "
    "already in the frame from its first moment, doing ONE simple slow natural thing. Build each visual_prompt from the narration of that same scene, in this order: "
    "who (age, clothing), the one visible action that this narration talks about, the object in the hand, the place, the time of day. "
    "A viewer without sound must be able to guess the narration from the picture. Each scene is a DIFFERENT moment in a DIFFERENT place, so every scene uses "
    'NEW_SCENE. Set "people": true and describe the people in "characters". Never show paper, plans, guides, books, cards, a logo or the brand name.\n'
)


def _people_rule(service: bool) -> str:
    """قاعدهٔ آدم در صحنه. ورودی: آیا خدمات است؟؛ خروجی: متنِ قاعده برای پرامپت."""
    return _SERVICE_RULE if service else _PRODUCT_ONLY_RULE


#: گفتاری که سند ندارد یا توخالی است؛ «تضمین می‌کند» بی ضمانتِ ثبت‌شده برای فروشگاه دردسر است
_GUARANTEE = re.compile(r"تضمین(?=\s*(?:می[\u200c ]?(?:کند|کنند|کنیم|کنم)))")
_HAS_GUARANTEE = re.compile(r"تضمین|ضمانت|گارانتی")


_LINK = re.compile(r"\s*(?:https?://|www\.)\S+")


def _plain_promise(text: str, product, used: list | None = None, order: str = "") -> str:
    """«پاششِ یکنواخت را تضمین می‌کند» ⇒ «… فراهم می‌کند» مگر ضمانت در دادهٔ خودِ محصول باشد؛ نشانیِ اینترنتی هم گفتنی نیست.
    ورودی: گفتار، محصول، جمله‌های جایگزینِ قبلی، سفارشِ خودِ فروشنده (حرفِ او سند است)؛ خروجی: گفتار."""
    text = _LINK.sub("", text or "").strip()
    known = " ".join(str(getattr(product, k, "") or "") for k in ("name", "short_description", "description")) if product is not None else ""
    text = text if _HAS_GUARANTEE.search(known) else _GUARANTEE.sub("فراهم", text)
    return _true_only(text, product, used, order)


_SPEC = re.compile(r"(?:^|[.\n•،؛]\s*)([\u0600-\u06ff][^.:\n•،؛«»()]{1,28}?)\s*(?:\(([^()]{1,14})\))?:\s*([^.:\n•]{1,40}?)(?=\.(?:\s|$)|\n|$)")
_UNITS = {"in": "اینچ", "inch": "اینچ", "mm": "میلی‌متر", "cm": "سانتی‌متر", "m": "متر", "°": "درجه", "bar": "بار", "kg": "کیلوگرم", "l/h": "لیتر در ساعت"}
#: این‌ها مشخصاتِ انبار است، نه حرفِ گوینده
_NOT_SAID = re.compile(r"کد|مدل|برند|گروه|جدول|دسته|شناسه|قیمت|تاریخ|لینک|سایت")


def spoken_facts(product) -> list[str]:
    """جمله‌های گفتنی از دادهٔ خودِ کالا: اول جمله‌های کاملِ توضیح، بعد مشخصات («نازل: دو نازلِ برنجی» ⇒ «این آبپاش دو نازلِ برنجی دارد.»). ورودی: محصول؛ خروجی: فهرست."""
    from apps.common.fatext import fa_text_digits
    from apps.thumbs.phrases import is_verb

    kind = (str(getattr(product, "name", "") or "کالا").split() or ["کالا"])[0].strip("«»()")
    texts = [str(getattr(product, k, "") or "") for k in ("short_description", "description")]
    shop = str(getattr(getattr(product, "store", None), "description", "") or "")
    specs: list[tuple[str, str]] = []
    out = [s.strip() for t in texts for s in re.split(r"(?<=[.!؟?])\s+|\n|…", t)
           if 4 <= len(s.split()) <= 16 and ":" not in s and "—" not in s and is_verb(s.strip(" .!؟?").split()[-1])]
    for key, unit, value in (m.groups() for t in texts for m in _SPEC.finditer(t)):
        value = value.strip(" .")
        if _NOT_SAID.search(key) or re.search(r"[A-Za-z]{2,}|https?|[·|]", value):
            continue
        unit = _UNITS.get((unit or "").strip().lower(), "")
        if key.split()[0] in value.split():
            out.append(f"این {kind} {value} دارد.")
        else:
            specs.append((key, f"{value}{' ' + unit if unit else ''}"))
    # دو مشخصهٔ کوتاه یک جمله می‌شوند: «سایز این آبپاش ۳/۴ اینچ و رزوه‌اش نر است.»؛ جدا جدا، فیلم شکلِ خواندنِ جدول می‌گرفت (فیلم‌نامهٔ ۳۸ اباوان)
    for (key, value), nxt in zip(specs[::2], [*specs[1::2], None]):
        out.append(f"{key} این {kind} {value} است." if nxt is None or len(key + value + nxt[0] + nxt[1]) > 34
                   else f"{key} این {kind} {value} و {nxt[0]}{'‌اش' if nxt[0][-1] in 'هی' else 'ش'} {nxt[1]} است.")
        if nxt is not None and len(key + value + nxt[0] + nxt[1]) > 34:
            out.append(f"{nxt[0]} این {kind} {nxt[1]} است.")
    # آنچه فروشگاه دربارهٔ خودش گفته و به همین کالا می‌رسد: «آبپاش، … برای مزرعه، باغ و گلخانه» و «مستقیم از تولیدکننده»
    for sentence in re.split(r"(?<=[.!؟\n])\s*", shop):
        users = re.search(r"\sبرای\s+([^.!؟\n:]{4,40})[.!؟]?\s*$", sentence)
        if users and re.search(rf"(?<!\w){re.escape(kind)}(?!\w)", sentence[:users.start()]) and not is_verb(users.group(1).split()[-1]):
            out.insert(0, f"این {kind} برای {users.group(1).strip()} است.")
    if re.search(r"مستقیم(?:اً)?\s+از\s+(?:خودِ?\s+)?تولید ?کننده", shop):
        out.append(f"این {kind} مستقیم از تولیدکننده به دستِ شما می‌رسد.")
    return list(dict.fromkeys(fa_text_digits(s if s[-1] in ".!؟" else s + ".") for s in out))


def _true_only(text: str, product, used: list | None = None, order: str = "") -> str:
    """گفتارِ گوینده بی ادعایی که در دادهٔ کالا نیست (همان سنجشِ کپشن و پوستر: `caption_rules.without_claims`). ورودی: متن، محصول؛ خروجی: متن.

    اگر همهٔ جمله ادعا بود، جمله‌ای از دادهٔ خودِ کالا می‌آید (`spoken_facts`)، هر صحنه یکی و بی تکرار (`used`)؛ «آبپاش — ۱ سایز با کد و مشخصات» جملهٔ گوینده نیست (فیلم‌نامهٔ ۳۰)."""
    if product is None or not text:
        return text
    from apps.common.sizes import true_sizes
    from apps.content import caption_rules, poster_copy

    try:
        known = poster_copy.facts(product)
    except Exception:  # noqa: BLE001 — محصولِ آزمایشیِ بی‌دیتابیس
        return text
    if known and order:                                         # فروشنده خودش نوشته «با فشارِ کم»؛ حرفِ صاحبِ کالا سند است
        from apps.common.fatext import normalize

        known = f"{known} {normalize(order)}"
    clean = caption_rules.without_claims(true_sizes(text, known), known) if known else text
    if clean:
        return clean
    said = next((s for s in spoken_facts(product) if s not in (used or [])), "")
    if used is not None:
        used.append(said)
    return said


#: شکلِ کادر برای نویسندهٔ صحنه‌ها
_FRAME_NOTE = {"9:16": "vertical 9:16 (Instagram reel): compose tall, the subject in the middle, free space above and below",
               "1:1": "square 1:1 (feed post): the subject in the middle", "16:9": "horizontal 16:9"}


def build_video_script_prompt(
    product, intelligence, total_duration, segment_duration, objective, language="fa", aspect="16:9"
) -> str:
    """پرامپت را می‌سازد: تعدادِ صحنه از مدتِ کل و مدتِ قطعه، زبانِ گفتار، هدف و دادهٔ محصول."""
    narration_lang = NARRATION_LANGUAGES.get(language, NARRATION_LANGUAGES["fa"])
    scene_count = max(1, min(MAX_SCENES, total_duration // segment_duration))
    from services.ai.prompts import on_camera
    from services.video.scene_state import is_service

    service = is_service(product)
    intelligence_part = ""
    if intelligence is not None:
        intelligence_part = "\n\nAI product intelligence:\n" + json.dumps(
            {
                "summary": intelligence.summary,
                "selling_points": intelligence.selling_points,
                "target_audience": intelligence.target_audience,
                "positioning": intelligence.positioning,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    return (
        "Write a segmented advertising video script for the following product.\n\n"
        f"{product_context(product)}"
        f"{brand_context(product.store)}"
        f"{intelligence_part}\n\n"
        f"Total duration: {total_duration} seconds, split into exactly {scene_count} scenes "
        f"of {segment_duration} seconds each.\n"
        f"Campaign objective: {objective or 'فروش محصول'}\n"
        f"Frame shape: {_FRAME_NOTE.get(aspect, _FRAME_NOTE['16:9'])}\n\n"
        + ("The video is a montage: every scene is filmed separately, in its own place, with the same warm natural light and documentary style.\n\n"
           if service else
           "The video is generated segment-by-segment with an image-to-video model; each "
           "segment starts from the LAST FRAME of the previous one, so visual continuity "
           "matters: keep the same product, environment, lighting and style across CONTINUE "
           "scenes. Use NEW_SCENE only when a hard cut is creatively necessary.\n\n") +
        f"Narration language: {narration_lang} — concept, cta and every narration "
        "value MUST be written in this language.\n\n"
        "Produce a single JSON object:\n"
        '{"concept": "...", "cta": "...", "points": ["..."], "scenes": [\n'
        '  {"index": 1, "duration": ' + str(segment_duration) + ', '
        '"visual_prompt": "<detailed, cinematic description, in English>", '
        '"motion_prompt": "<what moves, step by step, then one gentle camera move, in English>", '
        '"narration": "...", "transition": "NEW_SCENE|CONTINUE|TRANSITION", '
        '"people": false, '
        '"state": {"characters": [], "objects": ["..."], "location": "...", '
        '"lighting": "...", "camera": "...", "clothing": ["..."], "colors": ["..."]}, '
        '"sound": {"ambience": "<one ambience key or none>", '
        '"effects": [{"key": "<effect key>", "at": <seconds into the scene>}]}}\n]}\n\n'
        "Rules:\n"
        f"- Exactly {scene_count} scenes, index starting at 1.\n"
        "- Scene 1 transition must be NEW_SCENE (it starts from the product photo).\n"
        "- EVERY scene MUST have a non-empty visual_prompt and motion_prompt (these "
        "exact key names).\n"
        "- visual_prompt: rich English description of what is on screen (product, "
        "environment, lighting, style). motion_prompt: 12 to 35 English words that say what MOVES "
        "during the shot, starting from that picture: the video model already sees the picture, so do not describe it again.\n"
        + _people_rule(service)
        + ("" if service else _PLACE_RULE)
        + on_camera.rule(objective, product, scene_count)
        + f"- narration: {narration_lang}, and it MUST fit the scene when spoken. Budget "
        f"2 words per second: at most {max(4, int(segment_duration * 2.1))} "
        f"words (about {max(16, int(segment_duration * 9.5))} letters) for this scene — ONE short sentence. "
        "A longer narration is shortened by the voice step and loses its point.\n"
        "- The narration tells a story across the scenes (hook, then benefit, then "
        "proof, then call to action); it must not repeat the same sentence with "
        "different words in every scene. Every sentence says something concrete the viewer can picture; no empty slogan "
        "(«کلید موفقیت», «بهترین», «رویاهایتان») and no guarantee («تضمین») unless the product data gives one.\n"
        + _points_rule(objective, scene_count, segment_duration)
        + "- The picture shows what the narration of that scene talks about: real objects and places the viewer "
        "recognises, never an abstract idea.\n"
        + MODEST_RULE
        + "- Only goods this shop sells: never show or mention supplements, protein powder, vitamins, medicine, "
        "tobacco or alcohol unless the product data above names them, and make no health or income promise.\n"
        "- NO TEXT IN THE IMAGE: diffusion models cannot render Persian and produce "
        "garbled letters. Every visual_prompt must state 'no text, no letters, no "
        "logos, no typography'.\n"
        "- NO SCREENS, NO APP INTERFACE: never show an app, website, dashboard, phone, tablet or laptop "
        "screen, document, chart or menu — the video model invents a fake one full of gibberish. If the "
        "product is software, a digital service or a credit pack, show the REAL place and objects it is "
        "about (a gym app: dumbbells, a bench, a water bottle in a bright gym). A device may appear only "
        "when the product itself is that device.\n"
        + ("- visual_prompt asks for sharp, well-lit documentary footage of real life.\n" if service else
           "- visual_prompt must keep the product itself unchanged across scenes (same "
           "shape, colour and branding) and ask for sharp, well-lit commercial footage.\n")
        + ("- motion_prompt: FIRST the one action of the person, step by step (he lowers the bar to his chest, pauses, pushes it back up), "
           "then a small living detail (breath, cloth, leaves in the wind), LAST one gentle camera move (slow push-in). "
           "Nobody enters or leaves the frame.\n" if service else
           "- motion_prompt: ONE gentle CAMERA movement (slow push-in, slow orbit around "
           "the product, slow parallax pan, tilt up...), plus at most one small natural movement around it that fits the "
           "scene (steam, moving light, leaves, water). The product itself stays still "
           "and nothing enters the frame. Image-to-video models break down on complex "
           "motion.\n")
        + "- The narration of the LAST scene ends with the call to action, spoken in a few words (what to do and where).\n"
        "- If the Price line says NOT PUBLISHED (sold by inquiry), no narration or cta may "
        "state an amount, «0» or «free»: the call to action invites viewers to ask for the "
        "price («استعلام قیمت») through the channel given in the data.\n"
        "- state: ENGLISH, short. What must stay identical in the NEXT scene: the "
        "people (only in a scene with people: true; at most 3 words each), the "
        "product and props, the place, the "
        "lighting, the camera, clothing, the product's colours. At most 3 items per "
        "list. Leave a field out when it is unchanged from the previous scene; on a "
        "NEW_SCENE state everything anew.\n"
        "- sound: what the scene should sound like UNDER the narration, so the video "
        "feels like a real place. ambience is ONE of: "
        f"{', '.join(_sound_keys('bed'))}, or none. effects are at most TWO of: "
        f"{', '.join(_sound_keys('spot'))} — only when that thing visibly happens in "
        "the scene (a lamp is switched on, heels walk the runway, a box is unboxed), "
        "with `at` the second it happens. Fewer is better; an ad with a sound on every "
        "move sounds like a cartoon.\n"
        "- Output JSON only, no extra text."
    )


def _sound_keys(kind: str) -> list[str]:
    """کلیدهای کاتالوگِ صدا (soundscape) از یک نوعِ مشخص."""
    from services.audio.soundscape import CATALOGUE

    return [k for k, v in CATALOGUE.items() if v.kind == kind]


def _clean_sound(raw, duration: int) -> dict:
    """درخواستِ صدای یک صحنه را به صداهایی که واقعاً می‌توان گذاشت محدود می‌کند؛ ورودی: raw (dict)، duration (ثانیه)؛ خروجی: dict (خالی اگر نامعتبر).

    The scene's sound request, restricted to sounds we can actually place."""
    if not isinstance(raw, dict):
        return {}
    from services.audio.soundscape import BED, CATALOGUE, SPOT

    out: dict = {}
    ambience = str(raw.get("ambience") or "").strip().lower()
    if ambience == "none":
        out["ambience"] = "none"
    elif ambience in CATALOGUE and CATALOGUE[ambience].kind == BED:
        out["ambience"] = ambience
    effects = []
    for item in (raw.get("effects") or [])[:2] if isinstance(raw.get("effects"), list) else []:
        key = str((item.get("key") if isinstance(item, dict) else item) or "").strip().lower()
        if key not in CATALOGUE or CATALOGUE[key].kind != SPOT:
            continue
        try:
            at = float(item.get("at", 0.5)) if isinstance(item, dict) else 0.5
        except (TypeError, ValueError):
            at = 0.5
        effects.append({"key": key, "at": round(max(0.0, min(float(duration) - 0.3, at)), 2)})
    # Kept even when empty: an explicit "no effects here" from the script model
    # is a decision, and the planner must not replace it with a keyword guess.
    if isinstance(raw.get("effects"), list):
        out["effects"] = effects
    return out


_STATE_LISTS = ("characters", "objects", "clothing", "colors")
_STATE_TEXTS = ("location", "lighting", "camera", "action")


def _clean_state(raw) -> dict:
    """وضعیتِ پیوستگیِ هر صحنه (شخصیت‌ها، اشیا، پوشش، رنگ‌ها، مکان، نور، دوربین، کنش) را به اندازه‌ای که پرامپت می‌تواند حمل کند کوتاه می‌کند؛ ورودی: raw؛ خروجی: dict (خالی اگر نامعتبر؛ هرگز خطا نمی‌دهد).

    The per-scene continuity state, trimmed to what a prompt can carry.

    Unknown keys are dropped, lists are capped at three short items, texts at
    eighty characters. Anything unusable becomes an empty dict rather than an
    error — see services.video.scene_state for why silence means "as before".
    """
    if not isinstance(raw, dict):
        return {}
    out: dict = {}
    for key in _STATE_LISTS:
        value = raw.get(key)
        if isinstance(value, str):
            value = [value]
        if isinstance(value, list):
            items = []
            for item in value:
                text = str(item).strip()[:40]
                if text and text not in items:
                    items.append(text)
            if items:
                out[key] = items[:3]
    for key in _STATE_TEXTS:
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            out[key] = value.strip()[:80]
    return out


#: Where models put the visual when they do not use our key. Reasoning models
#: in particular rename keys between their <think> draft and the answer.
VISUAL_KEYS = ("visual_prompt", "visual", "video_prompt", "image_prompt", "prompt",
               "visual_description", "description", "shot", "scene_description")
MOTION_KEYS = ("motion_prompt", "motion", "camera_motion", "camera_movement", "camera")


def _first_text(scene: dict, keys) -> tuple[str, str]:
    """اولین مقدارِ غیرِخالیِ متنی را بینِ کلیدهای keys در صحنه پیدا می‌کند؛ ورودی: scene (dict)، keys؛ خروجی: (متن، کلیدِ یافت‌شده) یا ('', '').

    (text, key) of the first non-empty string among `keys`."""
    for key in keys:
        value = scene.get(key)
        if isinstance(value, dict):  # {"visual": {"en": "..."}}
            value = value.get("en") or value.get("text") or ""
        text = str(value or "").strip() if not isinstance(value, (list, dict)) else ""
        if text:
            return text, key
    return "", ""


_LANG_TAG = re.compile(r"^[\s.…\"'<(\[]*(?:EN|ENG|English)\b[\s\])>]*[,:.\-–—]+\s*", re.IGNORECASE)


_LONE_NAME = re.compile(r"([.!؟])\s+[^\s.!؟]+[.!]?$")


def _no_lang_tag(text: str) -> str:
    """برچسبِ زبانی که مدل از نمونهٔ پرامپت رونویسی کرده («EN, a sprinkler …») از اولِ متن برداشته می‌شود. ورودی: text؛ خروجی: str."""
    return _LANG_TAG.sub("", text or "").strip()


def _ascii_share(text: str) -> float:
    """نسبتِ حروفِ ASCII به کلِ حروفِ متن (برای تشخیصِ انگلیسی‌بودنِ پرامپت‌های دیداری)."""
    letters = [ch for ch in text if ch.isalpha()]
    return (sum(ch.isascii() for ch in letters) / len(letters)) if letters else 0.0


def _show_news(scene: dict, row: dict, service: bool) -> None:
    """تصویرِ صحنهٔ خبر رشتهٔ همان خبر می‌شود، اگر مدل چیزِ دیگری کشیده باشد (درجا). ورودی: صحنه، ردیفِ خبر، آیا خدمات است؟ کالا عکسِ خودش را دارد و دست نمی‌خورد."""
    from services.research.news import picture_of

    picture = picture_of(row, scene.get("visual_prompt", "")) if service else ""
    if picture:
        scene["visual_prompt"], scene["motion_prompt"] = modest_people(picture, loosen=True), "slow push-in"
        scene["state"] = {}


def _tell_news(scenes: list[dict], news: list, service: bool = False) -> str:
    """گفتارِ فیلمِ خبری باید خودِ خبر و منبعش را بگوید (درجا). ورودی: صحنه‌ها، خبرهای واقعی؛ خروجی: شرحِ اصلاح، یا '' اگر درست بود.

    مدل خبر را می‌گرفت و گاهی فقط «منظم تمرین کنید» می‌نوشت؛ آن وقت جملهٔ صحنهٔ اول تیترِ واقعی می‌شود."""
    from services.research import news as real_news

    row = real_news.told(" ".join(s["narration"] for s in scenes), news)
    if row is None:
        row = news[0]
        scenes[0]["narration"] = f"به گزارشِ {row['publisher']}: {real_news.headline(row)}."
        _show_news(scenes[0], row, service)
        return "گفتار خبر را نگفته بود؛ تیترِ واقعی با منبع در صحنهٔ اول نشست"
    scene = max(scenes, key=lambda s: len(real_news.words_of(row["title"]) & real_news.words_of(s["narration"])))
    _show_news(scene, row, service)
    fixed, credited = "", set()
    for s in scenes:                                        # دو خبر در یک فیلم: هر کدام منبعِ خودش را می‌گوید (فیلم‌نامهٔ ۴۳ اباوان)
        told = row if s is scene else real_news.told(s["narration"], news)
        if told is None or told["title"] in credited:
            continue
        credited.add(told["title"])
        spoken = " ".join(x["narration"] for x in scenes) if told is row else s["narration"]
        if real_news.plain(told["publisher"]) not in real_news.plain(spoken):
            s["narration"] = f"به گزارشِ {told['publisher']}، {s['narration']}"
            fixed = "منبعِ خبر به گفتار اضافه شد"
    return fixed


def _say_the_invitation(scenes: list[dict], cta: str, removed: list, objective: str = "", product=None) -> str:
    """صحنهٔ آخر دعوت را به زبان می‌آورد (درجا). ورودی: صحنه‌ها، دعوتِ فیلم‌نامه، جمله‌های جایگزین، سفارش («…؛ دعوت به ذخیرهٔ پست»)؛ خروجی: شرحِ اصلاح یا ''.

    فیلم‌نامهٔ ۳۸ اباوان با «این آبپاش دو نازلِ برنجی دارد» تمام می‌شد و بیننده نمی‌فهمید چه کند.
    فیلم‌نامهٔ ۴۸ چغر با یک نکته تمام می‌شد («… در دفترچه یادداشت کنید») و چون فعلِ امری داشت، دعوت حساب شده بود (`caption_rules.invites`)."""
    from apps.content.caption_rules import asked_cta, invites, short_cta
    from apps.motion.ai import _orders
    from services.audio import narration

    last, cta = scenes[-1], _LINK.sub("", str(cta or "")).strip()
    ordered = asked_cta(last["narration"], objective) != last["narration"]          # سفارش دعوتِ مشخصی خواسته و صحنهٔ آخر آن را نگفته
    if ordered:
        cta = asked_cta(cta, objective)
        cta = cta if narration.fits(cta, float(last["duration"])) else asked_cta("", objective)
    store = getattr(product, "store", None)
    invited = _orders(last["narration"]) and invites(last["narration"], str(getattr(store, "display_name", "") or getattr(store, "name", "") or ""))
    if len(scenes) < 2 or len(cta.split()) < 3 or not _orders(cta) or (invited and not ordered):
        return ""
    # «سه عادت» با سه صحنه: نکتهٔ سوم در صحنهٔ آخر است و دعوت جایش را نمی‌گیرد؛ فقط اگر جا شد کنارش می‌آید
    owed = _is_tip(last["narration"], product) and not invited and sum(_is_tip(s["narration"], product) for s in scenes[:-1]) < (promised_points(objective) or (0 if ordered else 1))
    cta = cta if cta[-1] in ".!؟" else cta + "."
    both = f"{last['narration']} {cta}".strip()
    if last["narration"] and last["narration"] not in removed and narration.fits(both, float(last["duration"])):
        last["narration"] = both
    elif not owed and narration.fits(cta, float(last["duration"])):
        last["narration"] = cta
    elif ordered and last["narration"] not in removed and (room := _room_for(last["narration"], short_cta(objective), last["duration"])):
        last["narration"], last["duration"] = room            # هر سه صحنه نکته دارد (فیلم‌نامهٔ ۵۳ چغر)؛ دعوتِ سفارش حذف نمی‌شود، صحنه یک ثانیه بلندتر می‌شود
    else:
        return ""
    return "صحنهٔ آخر دعوت نداشت؛ دعوتِ خودِ فیلم‌نامه در گفتار نشست"


def _room_for(said: str, invitation: str, duration) -> tuple | None:
    """جمله و دعوتِ کوتاه کنارِ هم، با کمترین مدتی که طبیعی خوانده شود: خودِ صحنه یا یک ثانیه بیشتر (کلیپِ شش‌ثانیه‌ای را مدلِ ویدیو می‌سازد).
    ورودی: گفتارِ صحنه، دعوت، مدت؛ خروجی: (گفتار، مدت) یا None اگر باز هم جا نشد."""
    from services.audio import narration

    both = f"{said} {invitation}".strip()
    return next(((both, d) for d in (int(duration), int(duration) + 1) if said and invitation and d <= 10 and narration.fits(both, float(d))), None)


def _is_tip(text: str, product) -> bool:
    """آیا جمله خودش کارِ مشخصی به بیننده می‌گوید؟ همان قاعدهٔ کپشن (`caption_rules.is_tip`) با نامِ همین فروشگاه."""
    from apps.content.caption_rules import is_tip

    store = getattr(product, "store", None)
    return is_tip(text, str(getattr(store, "display_name", "") or getattr(store, "name", "") or ""))


def _told(points, scenes: list[dict]) -> list[str]:
    """کدام نکته‌ها واقعاً در گفتار آمده‌اند (دستِ‌کم ۵۵٪ واژه‌های معنادارشان در یک صحنه). ورودی: نکته‌ها، صحنه‌ها؛ خروجی: همان‌ها."""
    from services.research.news import words_of

    heard = [words_of(s["narration"]) for s in scenes]
    return [p for p in points if (w := words_of(p)) and max((len(w & h) / len(w) for h in heard), default=0) >= 0.55]


_MOVES_BODY = re.compile(r"\b(?:stretch|exercis|lift|squat|push|pull|plank|jog|run|walk|workout|train|dumbbell|weights?|yoga|mat|gym)\w*", re.I)


def _show_tip(scene: dict, tip) -> None:
    """صحنه همان کاری را نشان می‌دهد که گوینده می‌گوید (درجا). ورودی: صحنه، نکته (`moves.Tip`)؛ نکتهٔ بی‌تصویر ⇒ دست نمی‌خورد.

    فیلم‌نامهٔ ۳۴ چغر: گوینده کششِ پشتِ ران را می‌گفت و تصویر، کشیدنِ دست‌ها کنارِ پنجره بود."""
    picture = getattr(tip, "picture", "")
    if not picture:
        return
    if not getattr(tip, "exact", False):
        # مدل برای نکته‌ها «An adult …» می‌نویسد؛ آدمِ صحنه معلوم می‌شود. ورزش با آقا نشان داده می‌شود و کارِ آرام یک‌درمیان با خانم
        woman = len(str(tip)) % 2 and not _MOVES_BODY.search(picture)
        who = "An Iranian woman in a headscarf and long loose clothing" if woman else "An Iranian man in a plain t-shirt and long trousers"
        picture = re.sub(r"^(?:an?|one) (?:adult|person|man|woman|user|individual)\b", who, picture, flags=re.I)
        picture = re.sub(r"^two (?:adults|people|persons|friends)\b", "Two Iranian men in t-shirts and long trousers", picture, flags=re.I)
        picture = re.sub(r"\btheir\b", "her" if woman else "his" if picture.startswith("An Iranian") else "their", picture)
        picture = f"{picture.rstrip('. ')}, soft natural light, documentary style, sharp focus, no text, no letters, no logos"
    scene["visual_prompt"] = modest_people(picture, loosen=True)
    scene["motion_prompt"] = getattr(tip, "motion", "") or "the person continues this action calmly and naturally, breathes and blinks, the camera pushes in very slowly"
    scene["state"] = {}


def _exact_moves(scenes: list[dict], tips: list) -> int:
    """حرکتِ بدنیِ کتابخانه عیناً گفته و نشان داده می‌شود، حتی اگر مدل آن را با واژه‌های خودش نوشته باشد؛ نکتهٔ دیگر فقط تصویرِ خودش را می‌آورد (درجا).
    ورودی: صحنه‌ها، نکته‌ها؛ خروجی: چند حرکتِ بدنی درست شد. فیلم‌نامهٔ ۴۲ چغر «روزی پنج دقیقه تمرین» را با هم زدنِ ماست نشان می‌داد."""
    from services.research.news import words_of

    done = 0
    for scene in scenes:
        heard = words_of(scene["narration"])
        near = max(((len(words_of(t) & heard) / max(1, len(words_of(t))), t) for t in tips if getattr(t, "picture", "")), key=lambda x: x[0], default=(0, None))
        if near[1] is not None and near[0] >= 0.55:
            _show_tip(scene, near[1])
            if getattr(near[1], "exact", False):
                scene["narration"] = str(near[1])
                done += 1
    return done


#: واژه‌هایی که در هر سفارشی هست و ربطِ صحنه به موضوع را نشان نمی‌دهد
_ANY_ORDER = {"پایان", "دوربین", "دعوت", "ویدیو", "فیلم", "همین", "همان", "کوتاه", "مربی"}


def _one_move(scenes: list[dict], tip, objective: str) -> str:
    """فیلمِ «یک حرکت»: چرا، خودِ حرکت، دعوت (درجا). ورودی: صحنه‌ها، حرکت (`moves.Tip`)، سفارش؛ خروجی: شرحِ اصلاح یا ''.

    سناریوی ۶۳ چغر: کششِ گردن در صحنهٔ اول بود و صحنهٔ دوم از «هدف‌گذاریِ دقیق» می‌گفت که کسی نخواسته بود. صحنه‌ای که به سفارش ربط دارد می‌ماند."""
    from services.research.news import words_of

    if len(scenes) < 3 or not getattr(tip, "exact", False):
        return ""
    before = [s["narration"] for s in scenes]
    subject = words_of(objective) - _ANY_ORDER
    is_move = lambda s: s["narration"].strip() == str(tip)                      # noqa: E731
    spare = [s for s in scenes[:-1] if not is_move(s)]
    related = [s for s in spare if words_of(s["narration"]) & subject and not _is_tip(s["narration"], None)]
    spare = [s for s in spare if s not in related]
    move = next((s for s in scenes if is_move(s)), None) or (spare.pop() if spare else related.pop())
    last = scenes[-1] if not is_move(scenes[-1]) else {**(spare.pop() if spare else dict(move)), "narration": ""}

    def played(scene: dict, said) -> dict:
        """رونوشتِ صحنه با جمله و تصویرِ آماده."""
        new = {**scene, "narration": str(said)}
        _show_tip(new, said)
        return new

    order = [related.pop(0) if related else played(move, moves.hook_for(objective)), played(move, tip), *related]
    while len(order) < len(scenes) - 1:
        order.append({**played(move, tip), "narration": moves.CALM})
    scenes[:] = [*order[:len(scenes) - 1], last]
    return "" if [s["narration"] for s in scenes] == before else "«یک حرکت»: صحنهٔ بی‌ربط کنار رفت؛ فیلم شد چرا، خودِ حرکت، دعوت"


def _tell_tip(scenes: list[dict], points, product, keep: set, checked: list | None = None) -> tuple[str, str]:
    """اگر هیچ صحنه‌ای خودِ نکته را نمی‌گوید، نکتهٔ مشخصِ فهرستِ `points` جای کلی‌گوترین صحنهٔ میانی می‌نشیند (درجا).

    ورودی: صحنه‌ها، points ِ مدل، محصول، شمارهٔ صحنه‌هایی که دست نمی‌خورند (خبر و دعوت)، نکته‌های سنجیدهٔ `prompts.tips`؛ خروجی: (شرحِ اصلاح، ایراد برای درخواستِ دوباره).
    وقتی نکتهٔ سنجیده داریم «حتماً استراحت کنید» جایش را نمی‌گیرد؛ خودِ همان نکته باید گفته شود."""
    if checked:
        if _told(checked, scenes):
            return "", ""
        points = checked
    elif any(_is_tip(s["narration"], product) for s in scenes):
        return "", ""
    from apps.content import caption_rules, poster_copy

    facts = poster_copy.facts(product) if product is not None else ""       # نکته‌ای که مشخصهٔ ساختگی دارد («روی ۲٫۵ بار تنظیم کنید») گفته نمی‌شود
    found = next((p for p in (points if isinstance(points, list) else []) if _is_tip(str(p), product) and not caption_rules.claim_problem(str(p), facts)), "")
    tip = str(found).strip()
    free = [i for i in range(len(scenes)) if i not in keep]
    if tip and free:
        scenes[free[0]]["narration"] = tip if tip[-1] in ".!؟" else tip + "."
        _show_tip(scenes[free[0]], found)
        return "هیچ صحنه‌ای خودِ نکته را نمی‌گفت؛ نکتهٔ فهرستِ خودِ مدل در گفتار نشست", ""
    return "", ("the objective asks for a tip, but no scene says one. One scene's narration must be the tip itself, a full command with what, when and for how long "
                "(«هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید»), not that discipline is important")


def _tell_points(scenes: list[dict], points: list[str], promised: int, keep_first: bool) -> tuple[str, str]:
    """«سه حرکتِ کششی» یعنی هر سه حرکت گفته شود، نه «سه حرکتِ کششی انجام دهید». ورودی: صحنه‌ها، نکته‌های سنجیده، تعدادِ قول، صحنهٔ اول دست نخورد؟؛
    خروجی: (شرحِ اصلاح، ایراد برای درخواستِ دوباره). نکته‌ها در صحنه‌های میانی می‌نشینند و دعوتِ پایانی می‌ماند (فیلم‌نامهٔ ۲۷ چغر)."""
    if len(_told(points, scenes)) >= min(promised, len(points)):
        return "", ""
    fault = f"the objective promises {promised} things and the narration does not name each one. Every one of the {promised} gets its own scene, said almost word for word as in CHECKED TIPS"
    room = [s for i, s in enumerate(scenes[:-1]) if i or not keep_first]
    if len(room) < promised:
        return "", fault
    for scene, tip in zip(room[-promised:], points):
        scene["narration"] = str(tip)
        _show_tip(scene, tip)
    return "گفتار موردهای قول‌داده‌شده را نام نبرده بود؛ خودِ نکته‌ها در صحنه‌ها نشستند", fault


def retry_note(weak: list[str]) -> str:
    """متنی که درخواستِ دوم به پرامپت می‌افزاید. ورودی: ایرادها؛ خروجی: str."""
    return "\n\nYour last answer was refused because: " + "; ".join(weak[:4]) + ". Write the whole script again without this fault. Output JSON only." if weak else ""


def validate_video_script(parsed, segment_duration: int, product=None, language: str = "", objective: str = "", news: list | None = None, tips: list | None = None):
    """خروجیِ JSON مدل برای فیلم‌نامه را می‌سنجد و تا جایی که می‌شود ترمیم می‌کند؛ ورودی: parsed (dict)، segment_duration (ثانیه)، product (اختیاری)؛ خروجی: (ok, مشکل‌ها)؛ اثرِ جانبی: صحنه‌ها را درجا بازشماره و اصلاح می‌کند و کارهای انجام‌شده را در parsed['repairs'] می‌نویسد.

    Return (ok, problems); normalizes scenes in place (sequential re-index).

    Repairs rather than rejects what can be repaired, and says what it did in
    `parsed["repairs"]` (saved with the script's raw JSON):

    * a visual or motion under another key is taken from there;
    * a scene with no usable English visual gets one built from the product
      (`scene_state.product_shot_prompt`) instead of being dropped — dropping
      it failed the whole script, or silently shortened the video;
    * a scene that puts a person in the frame when the product is not worn on
      the body has the person cut out (scene_state.people_allowed), so a
      coffee ad no longer gets "a hand reaching for the cup".
    """
    from services.video import scene_state

    if not isinstance(parsed, dict):
        return False, ["output is not a JSON object"]
    problems = []
    repairs: list[dict] = []
    for key in ["concept", "cta", "scenes"]:
        if key not in parsed:
            problems.append(key)
    scenes = parsed.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return False, problems + ["scenes"]
    if language == "fa" and not re.search(r"[\u0600-\u06ff]", str(parsed.get("concept") or "")) and re.search(r"[\u0600-\u06ff]", objective or ""):
        # صاحبِ فروشگاه ایده را در پنل می‌خواند؛ مدل گاهی آن را انگلیسی می‌نویسد
        parsed["concept"] = objective
        repairs.append({"scene": 0, "fix": "ایده فارسی نبود؛ هدفِ خودِ کاربر جایش نشست"})
    wearable = scene_state.people_fit(product)
    service = scene_state.is_service(product)
    product_name = scene_state.english_name(product) if product is not None else ""
    normalized, stand_ins = [], []                              # stand_ins: جمله‌هایی از دادهٔ کالا که جای ادعای بی‌سند نشستند
    for position, scene in enumerate(scenes[:MAX_SCENES], start=1):
        if not isinstance(scene, dict):
            problems.append(f"scene {position}: not an object")
            continue
        visual, visual_key = _first_text(scene, VISUAL_KEYS)
        if visual and visual_key != "visual_prompt":
            repairs.append({"scene": position, "fix": f"visual_prompt از کلید «{visual_key}»"})
        motion, motion_key = _first_text(scene, MOTION_KEYS)
        if motion and motion_key != "motion_prompt":
            repairs.append({"scene": position, "fix": f"motion_prompt از کلید «{motion_key}»"})
        visual, motion = _no_lang_tag(visual), _no_lang_tag(motion)
        state = _clean_state(scene.get("state"))
        if visual and _ascii_share(visual) < 0.6:
            # A Persian visual is noise to Wan's English text encoder.
            repairs.append({"scene": position, "fix": "visual_prompt انگلیسی نبود"})
            visual = ""
        visual = scene_state.readable_scene(visual)
        if not visual:
            visual = scene_state.product_shot_prompt(
                product, product_name=product_name,
                state=scene_state.SceneState.from_dict(state),
            )
            repairs.append({"scene": position, "fix": "visual_prompt از روی خود محصول ساخته شد"})

        wants_people = bool(scene.get("people")) or bool(state.get("characters")) \
            or scene_state.mentions_people(visual)
        # Without the product the rule cannot be judged; the render-time gate
        # (scene_state.people_allowed) still applies.
        if wants_people and product is not None and not wearable:
            cleaned = scene_state.without_people_text(scene_state.product_in_hand(visual))
            if len(cleaned.split()) < 4 or scene_state.lost_subject(visual, cleaned):
                cleaned = scene_state.product_shot_prompt(
                    product, product_name=product_name,
                    state=scene_state.SceneState.from_dict(state),
                )
            visual = cleaned
            state.pop("characters", None)
            state.pop("clothing", None)
            if scene_state.mentions_people(state.get("action", "")):
                state.pop("action", None)
            if scene_state.mentions_people(motion):
                motion = ""
            repairs.append({"scene": position, "fix": "آدم از صحنه حذف شد (محصول پوشیدنی نیست)"})
        visual = scene_state.without_brand_mark(visual)
        if scene_state.shows_foreign_goods(visual, product):
            original = visual
            visual = scene_state.without_foreign_goods_text(visual, product)
            state["objects"] = [o for o in state.get("objects") or [] if not scene_state.shows_foreign_goods(o, product)]
            if len(visual.split()) < 4 or scene_state.lost_subject(original, visual):
                visual = scene_state.product_shot_prompt(
                    product, product_name=product_name, state=scene_state.SceneState.from_dict(state))
            repairs.append({"scene": position, "fix": "کالایی که فروشگاه نمی‌فروشد (مثلِ مکمل یا دارو) از صحنه حذف شد"})
        if scene_state.shows_screen(visual, product):
            original = visual
            visual = scene_state.without_screens_text(visual, product)
            if len(visual.split()) < 4 or scene_state.lost_subject(original, visual):
                clean = scene_state.without_screens(scene_state.SceneState.from_dict(state), product)
                visual = scene_state.product_shot_prompt(product, product_name=product_name, state=clean)
            repairs.append({"scene": position, "fix": "صفحهٔ برنامه و نوشته از صحنه حذف شد (مدلِ ویدیو آن را ساختگی می‌کشد)"})
        if state.get("objects"):
            state["objects"] = [o for o in state["objects"] if not scene_state.shows_screen(o, product)]
        if scene_state.shows_screen(motion, product):
            motion = ""
        if service and not scene_state.mentions_people(visual):
            # میز و کاغذِ خالی خدمات را نمی‌فروشد؛ آدمِ مشغول در همان جا
            visual = scene_state.service_shot_prompt(scene_state.without_screens(scene_state.SceneState.from_dict(state), product))
            repairs.append({"scene": position, "fix": "صحنه چیزِ قابل‌دیدنی از این خدمات نداشت؛ آدمِ مشغول در همان جا گذاشته شد"})
        if not motion:
            motion = "slow push-in, the person keeps moving calmly" if service else scene_state.CAMERA_ONLY_MOTION
        visual = modest_people(visual, loosen=service or not scene_state.people_fit(product))

        transition = "NEW_SCENE" if service else str(scene.get("transition", "CONTINUE")).upper()     # هر صحنهٔ خدمات جایی دیگر است
        if transition not in TRANSITIONS:
            transition = "CONTINUE"
        try:
            duration = int(scene.get("duration") or segment_duration)
        except (TypeError, ValueError):
            duration = segment_duration
        normalized.append(
            {
                "duration": max(1, min(10, duration)),
                "visual_prompt": visual,
                "motion_prompt": motion,
                "narration": _plain_promise(clean_line(scene.get("narration")), product, stand_ins, objective),      # یادداشت و دستورِ صحنه خوانده نمی‌شود
                "transition": transition,
                # Optional and tolerant: a model that answers without it must not
                # fail the script. The continuity engine fills what is missing
                # from the previous segment and from the product itself.
                "state": state,
                # Same rule for sound: absent or unknown keys → decided later
                # from the scene's own words.
                "sound": _clean_sound(scene.get("sound"), duration),
            }
        )
    parsed["concept"], parsed["cta"] = (_plain_promise(clean_line(parsed.get(k)), product, order=objective) for k in ("concept", "cta"))
    if language == "fa" and _ascii_share(str(parsed.get("concept") or "")) > 0.6:
        # the owner reads the concept in the panel; the Persian narration already tells the same story
        told = [n["narration"] for n in normalized if n["narration"] and _ascii_share(n["narration"]) < 0.4][:2]
        if told:
            parsed["concept"] = " ".join(told)
            repairs.append({"scene": 0, "fix": "کانسپت انگلیسی بود؛ از گفتارِ فارسیِ خودِ سناریو نوشته شد"})
    promised = promised_points(objective)
    if promised:
        # «سه عادت»: مدل باید هر سه را نام ببرد؛ کمتر از آن یعنی جواب ناقص است و مدل دوباره (یا مدلِ بعدی) می‌نویسد
        points = [str(p).strip() for p in parsed.get("points") or [] if str(p or "").strip()] \
            if isinstance(parsed.get("points"), list) else []
        if len(points) < promised:
            problems.append(f"points: the objective promises {promised}, only {len(points)} given")
    if news and normalized and language == "fa":
        fixed = _tell_news(normalized, news, service)
        if fixed:
            repairs.append({"scene": 1, "fix": fixed})
    from apps.content.caption_rules import cliche, wants_tips

    parsed["weak"], parsed["stand_ins"] = [], len(stand_ins)
    if stand_ins and language == "fa":
        parsed["weak"].append(f"{len(stand_ins)} narration(s) claimed something the product data does not say and were removed. Say only what the product data gives, "
                              f"for example: «{' '.join(spoken_facts(product)[:4])}»")
    if normalized and language == "fa" and promised and tips and len(tips) >= promised and wants_tips(objective):
        fixed, fault = _tell_points(normalized, list(tips)[:promised], promised, bool(news))
        if fixed:
            repairs.append({"scene": 0, "fix": fixed})
        if fault:
            parsed["weak"].append(fault)
    if normalized and language == "fa" and not promised and wants_tips(objective):
        fixed, fault = _tell_tip(normalized, [*(parsed.get("points") if isinstance(parsed.get("points"), list) else []), *(tips or [])], product, {len(normalized) - 1} | ({0} if news else set()), list(tips or []))
        if fixed:
            repairs.append({"scene": 0, "fix": fixed})
        if fault:
            parsed["weak"].append(fault)
    if normalized and language == "fa" and service and tips and _exact_moves(normalized, list(tips)):
        repairs.append({"scene": 0, "fix": "حرکتِ بدنی با متن و تصویرِ درستِ کتابخانه گفته شد"})
    if normalized and language == "fa" and service and len(tips or []) == 1 and not news:
        fixed = _one_move(normalized, list(tips)[0], objective)
        if fixed:
            repairs.append({"scene": 0, "fix": fixed})
            parsed["concept"] = " ".join(s["narration"] for s in normalized[:2])      # خلاصهٔ پنل هم همان داستان باشد (سناریوی ۶۴: «برنامهٔ غذایی» مانده بود)
    if normalized and language == "fa":                          # پس از متنِ دقیقِ حرکت‌ها، تا دعوتِ کنارِ حرکتِ آخر پاک نشود
        fixed = _say_the_invitation(normalized, parsed["cta"], stand_ins, objective, product)
        if fixed:
            repairs.append({"scene": len(normalized), "fix": fixed})
    if language == "fa":
        for scene in normalized:                                # «… را حفظ کنید. چغر.»: نامِ تنهای فروشگاه در آخرِ گفتار جمله نیست
            scene["narration"] = _LONE_NAME.sub(r"\1", scene["narration"])
        # «به رویاهایتان برسید» چیزی نمی‌گوید؛ یک بار با گفتنِ همان عبارت دوباره خواسته می‌شود
        worn = next((c for n in normalized if (c := cliche(n["narration"]))), "")
        if worn:
            parsed["weak"].append(f"a narration uses the worn-out phrase «{worn}». Say something concrete from the product data instead")
    if repairs:
        parsed["repairs"] = repairs
    # sequential re-index (no gaps, regardless of model numbering);
    # the first scene always anchors on a fresh image
    for index, scene in enumerate(normalized, start=1):
        scene["index"] = index
    if normalized:
        normalized[0]["transition"] = "NEW_SCENE"
    else:
        problems.append("scenes")
    parsed["scenes"] = normalized
    return (len(problems) == 0, problems)
