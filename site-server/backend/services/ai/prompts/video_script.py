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
from .product_analysis import brand_context, product_context

VIDEO_SCRIPT_PROMPT_ID = "video_script"
#: 7: product-only by default (no invented people/hands), camera-only motion,
#: a per-scene "people" flag, and a validator that repairs instead of dropping
#: a scene whose visual is missing or under another key.
#: 9: no app interface / screens / documents in a scene (the video model invents gibberish ones).
#: 10: the script must DELIVER its objective («سه عادت» ⇒ three named habits, one per scene, listed in `points`),
#: and no goods the shop does not sell (supplements, medicine) in a scene.
#: 11: خدمات و آموزش آدمِ واقعی نشان می‌دهد (هر صحنه جایی دیگر)، نه کاغذ و نشان؛ «تضمین» و شعارِ توخالی در گفتار نمی‌آید.
VIDEO_SCRIPT_PROMPT_VERSION = "11"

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
#: خدمات چیزی برای نشان دادن ندارد؛ بیننده باید خودش را در صحنه ببیند
_SERVICE_RULE = (
    "- THIS IS A SERVICE: THERE IS NO OBJECT TO SHOW. Every scene shows one or two real Iranian adults living what this service is about, "
    "already in the frame from its first moment, doing ONE simple slow natural thing (examples for a training service: a man in a t-shirt "
    "tying his running shoes at dawn; a coach standing beside an athlete who does a slow squat; a woman in a headscarf stretching beside a window). "
    "Take the people and places from the narration of that scene. Each scene is a DIFFERENT moment in a DIFFERENT place, so every scene uses "
    'NEW_SCENE. Set "people": true and describe the people in "characters". Never show paper, plans, guides, books, cards, a logo or the brand name.\n'
)


def _people_rule(service: bool) -> str:
    """قاعدهٔ آدم در صحنه. ورودی: آیا خدمات است؟؛ خروجی: متنِ قاعده برای پرامپت."""
    return _SERVICE_RULE if service else _PRODUCT_ONLY_RULE


#: گفتاری که سند ندارد یا توخالی است؛ «تضمین می‌کند» بی ضمانتِ ثبت‌شده برای فروشگاه دردسر است
_GUARANTEE = re.compile(r"تضمین(?=\s*(?:می[\u200c ]?(?:کند|کنند|کنیم|کنم)))")
_HAS_GUARANTEE = re.compile(r"تضمین|ضمانت|گارانتی")


def _plain_promise(text: str, product) -> str:
    """«پاششِ یکنواخت را تضمین می‌کند» ⇒ «… فراهم می‌کند» مگر ضمانت در دادهٔ خودِ محصول باشد. ورودی: گفتار، محصول؛ خروجی: گفتار."""
    known = " ".join(str(getattr(product, k, "") or "") for k in ("name", "short_description", "description")) if product is not None else ""
    return text if _HAS_GUARANTEE.search(known) else _GUARANTEE.sub("فراهم", text)


#: شکلِ کادر برای نویسندهٔ صحنه‌ها
_FRAME_NOTE = {"9:16": "vertical 9:16 (Instagram reel): compose tall, the subject in the middle, free space above and below",
               "1:1": "square 1:1 (feed post): the subject in the middle", "16:9": "horizontal 16:9"}


def build_video_script_prompt(
    product, intelligence, total_duration, segment_duration, objective, language="fa", aspect="16:9"
) -> str:
    """پرامپت را می‌سازد: تعدادِ صحنه از مدتِ کل و مدتِ قطعه، زبانِ گفتار، هدف و دادهٔ محصول."""
    narration_lang = NARRATION_LANGUAGES.get(language, NARRATION_LANGUAGES["fa"])
    scene_count = max(1, min(MAX_SCENES, total_duration // segment_duration))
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
        '"motion_prompt": "<camera movement, in English>", '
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
        "environment, lighting, style). motion_prompt: short English description of "
        "the CAMERA movement suitable for an image-to-video model.\n"
        + _people_rule(service)
        + f"- narration: {narration_lang}, and it MUST fit the scene when spoken. Budget "
        f"about 2.5 words per second, so roughly {max(4, int(segment_duration * 2.5))} "
        "words for this scene — one sentence, two at most. A narration that overruns "
        "gets cut off in the finished video.\n"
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
        + ("- motion_prompt: ONE gentle CAMERA movement (slow push-in, slow parallax pan...) plus the one slow movement of the person in "
           "that scene. Nobody enters or leaves the frame.\n" if service else
           "- motion_prompt: ONE gentle CAMERA movement (slow push-in, slow orbit around "
           "the product, slow parallax pan, tilt up...). The product itself stays still "
           "and nothing enters the frame. Image-to-video models break down on complex "
           "motion.\n")
        + "- The last scene should include the call to action.\n"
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


def _no_lang_tag(text: str) -> str:
    """برچسبِ زبانی که مدل از نمونهٔ پرامپت رونویسی کرده («EN, a sprinkler …») از اولِ متن برداشته می‌شود. ورودی: text؛ خروجی: str."""
    return _LANG_TAG.sub("", text or "").strip()


def _ascii_share(text: str) -> float:
    """نسبتِ حروفِ ASCII به کلِ حروفِ متن (برای تشخیصِ انگلیسی‌بودنِ پرامپت‌های دیداری)."""
    letters = [ch for ch in text if ch.isalpha()]
    return (sum(ch.isascii() for ch in letters) / len(letters)) if letters else 0.0


def validate_video_script(parsed, segment_duration: int, product=None, language: str = "", objective: str = ""):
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
    wearable = scene_state.people_fit(product)
    service = scene_state.is_service(product)
    product_name = scene_state.english_name(product) if product is not None else ""
    normalized = []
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
                "narration": _plain_promise(str(scene.get("narration", "") or "").strip(), product),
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
    parsed["concept"], parsed["cta"] = (_plain_promise(str(parsed.get(k) or ""), product) for k in ("concept", "cta"))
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
