"""پرامپتِ «کارگردانیِ خلاقانهٔ تصویر» (فاز ۹): از دادهٔ محصول یک پرامپتِ انگلیسیِ آمادهٔ FLUX و خلاصهٔ
مفهومِ فارسی می‌سازد: `build_image_prompt`، `validate_image`.

Versioned prompt for Image Studio creative direction (Phase 9).

QwQ turns product data into a FLUX-ready English prompt plus a Persian concept
summary. Product-preserving modes must not change the product's identity.
"""
import json
import re

from ..modest import MODEST_RULE, modest_negative, modest_people
from .product_analysis import product_context

IMAGE_PROMPT_ID = "image_studio"
#: 6: people are fully clothed (services.ai.modest): the picture must be publishable by a business in Iran.
#: 7: `scene_en` = the empty set; the shop's real product is placed on it (apps.content.product_scene). No shop or product name inside prompt_en, objects are plain (`plain_objects`): FLUX printed «CEIGHIOR» on a bottle.
#: 8: scene_en must name a surface the product can stand on; a product without a photo is not «kept unchanged»; the poster's Persian text is a separate call (apps.content.poster_copy).
IMAGE_PROMPT_VERSION = "8"

IMAGE_SYSTEM = (
    "You are a senior creative director for e-commerce advertising photography. "
    "You always answer with a single valid JSON object and nothing else. "
    "prompt_en and negative_en must be in ENGLISH (they feed an image diffusion model); "
    "concept_fa, headline_fa and subline_fa must be in Persian (Farsi)."
)

KINDS = {
    "POSTER": (
        "An advertising POSTER built AROUND THE PROVIDED PRODUCT PHOTO (the diffusion "
        "model edits the real photo — the product itself must stay recognizable: same "
        "shape, same color, same branding). Design a bold, campaign-style scene, "
        "background and lighting around it."
    ),
    "PRODUCT_SHOT": (
        "A professional Instagram-ready PRODUCT PHOTO: the real product staged in an "
        "appealing scene with studio-grade lighting and composition. The product itself "
        "must remain exactly the same (shape, color, branding) — only scene, background "
        "and lighting are designed."
    ),
    "ENHANCED": (
        "A product-preserving ENHANCEMENT of the existing photo: clean background, better "
        "lighting, professional look. Change as little as possible about the product; "
        "never alter its shape, color, logo or identity."
    ),
}

#: محصولی که عکس ندارد (خدمات، محتوا): چیزی برای «همان محصول» نیست، پس خودِ موضوع تصویر می‌شود
NO_PHOTO = ("There is NO product photo: picture the subject itself (the person, place or activity the product is about). Do not mention "
            "'the product' or 'the exact same product' in prompt_en.")

REQUIRED_KEYS = ["concept_fa", "prompt_en", "negative_en"]


def look_part(look) -> str:
    """بلوکِ «Look:» برای سبکِ تصویریِ انتخاب‌شده (apps.looks.compose.compose(...))؛ بدونِ سبک ⇒ خالی.

    سبک فقط «ظاهر» می‌دهد: برای عکسِ محصول (PRODUCT_SHOT/ENHANCED) فقط صحنه و نور، و خودِ محصول همان می‌ماند."""
    if not look:
        return ""
    from apps.looks.compose import look_block

    return look_block(look) + "\n"


def _identity_look(product) -> str:
    """«ظاهرِ» هویتِ کانال (رنگ‌های برند، حال‌وهوا، قاب‌بندی) برای تصویر و پوستر؛ بدونِ هویتِ ثبت‌شده ⇒ ''."""
    try:
        from apps.channel_identity import hooks

        text = hooks.image_suffix(product.store).strip()
        return text + "\n" if text else ""
    except Exception:  # noqa: BLE001 — لایهٔ هویت اختیاری است
        return ""


def build_image_prompt(product, intelligence, kind, style, instructions, look=None, has_photo=True) -> str:
    """متنِ پرامپت: محصول، هوشِ محصول، نوعِ تصویر، سبک، دستورِ کاربر و (اختیاری) «ظاهر» انتخابی. `has_photo`: عکسِ واقعیِ محصول هست؟"""
    intelligence_part = ""
    if intelligence is not None:
        intelligence_part = "\n\nAI product intelligence:\n" + json.dumps(
            {
                "summary": intelligence.summary,
                "selling_points": intelligence.selling_points,
                "target_audience": intelligence.target_audience,
                "recommended_tone": intelligence.recommended_tone,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    return (
        "Design one image for the following product.\n\n"
        f"{product_context(product)}"
        f"{intelligence_part}\n\n"
        f"Image type: {KINDS[kind] if has_photo else 'An advertising picture for a service or subject. ' + NO_PHOTO}\n"
        f"Requested style: {style or 'فروشگاه تصمیم نگرفته — خودت بهترین را انتخاب کن'}\n"
        f"{look_part(look)}"
        f"{_identity_look(product)}"
        f"Extra instructions from the store owner: {instructions or '-'}\n\n"
        "Produce a single JSON object:\n"
        '{"concept_fa": "...", "prompt_en": "...", "scene_en": "...", "negative_en": "...", '
        '"headline_fa": "...", "subline_fa": "..."}\n\n'
        "Rules:\n"
        "- prompt_en: one rich, detailed English diffusion prompt (subject, scene, "
        "lighting, composition, style, quality tags). No camera brand names needed.\n"
        "- scene_en: the EMPTY set of the same idea in at most 35 English words: which flat solid surface is in the foreground (a wooden table, "
        "a stone slab, a concrete ledge — outdoors too; a field, grass or water is not a surface), what is softly "
        "blurred behind it, the light and the mood. Never mention the product, a similar object, a person or hands: the real "
        "product photo is placed on that surface by code.\n"
        "- THE IMAGE MUST CONTAIN NO TEXT AT ALL: diffusion models cannot render Persian "
        "and produce garbled letters. State 'no text, no letters, no typography' inside "
        "prompt_en. Real Persian text is drawn onto the image later by code.\n"
        + "- Never write the name of the shop or of the product, a quoted word, a logo or a label in prompt_en: the model prints "
        "it misspelled on objects. Call things by what they are ('a black water bottle', 'a closed notebook').\n"
        + MODEST_RULE
        + "- negative_en: things to avoid (artifacts, wrong product changes) — always "
        "include text/letters/typography/watermark terms.\n"
        "- headline_fa: a SHORT punchy Persian headline (max 6 words) that the code will "
        "draw on the poster. subline_fa: an optional smaller Persian line (max 12 words). "
        "For non-POSTER kinds these may be empty strings.\n"
        "- concept_fa: two-sentence Persian explanation of the visual concept for the owner.\n"
        "- QUALITY: the store owner's source photo is often a low-resolution "
        "phone snapshot. prompt_en must ask for a razor-sharp, high-resolution "
        "commercial result: 'ultra sharp focus, fine surface detail and texture, "
        "clean edges, professional studio lighting, high dynamic range, 8k product "
        "photography, no motion blur, no noise, no compression artifacts'.\n"
        "- negative_en must also include: 'blurry, soft focus, low resolution, "
        "pixelated, jpeg artifacts, noise, oversharpened halo, washed out'.\n"
        + ("- The product identity must be preserved — say so explicitly inside prompt_en "
           "(e.g. 'the exact same product, unchanged').\n" if has_photo else "") +
        "- If the Price line says NOT PUBLISHED (sold by inquiry), headline_fa and subline_fa "
        "must not contain an amount, «0» or «free» (the code draws no price badge either).\n"
        "- Output JSON only, no extra text."
    )


_QUOTED = re.compile(r"(?:\b(?:called|named|labell?ed|titled|branded|reading|saying|with the (?:name|words?|text|logo|label|title))\s+)?"
                     r"(?<!\w)['\"“‘«]([^'\"”’»]{2,60})['\"”’»](?!\w)", re.IGNORECASE)
_BRANDING = re.compile(r"\b(?:branded|(?:with|showing|featuring) (?:the |a |its |their )?(?:brand(?:'s)? |company |shop |store )?logos?)\b", re.IGNORECASE)
PLAIN = "every object is plain and unbranded with blank surfaces, no lettering or logo on anything"


def plain_objects(prompt: str) -> str:
    """نامِ داخلِ گیومه و نشانِ تجاری را از پرامپتِ انگلیسی برمی‌دارد و «وسایلِ بی‌نوشته» را می‌افزاید.

    برای تصویری که از روی متن ساخته می‌شود (نه ویرایشِ عکسِ واقعیِ محصول): مدلِ تصویر هر نامی را با املای غلط روی وسایل می‌نویسد
    («CEIGHIOR» روی قمقمه، ۱۴۰۵/۱۰/۰۵). ورودی/خروجی: متن. فراخوان: `apps.content.tasks.generate_image_task`."""
    def keep(m):
        """«no text …» دستور است، نه نام: بی‌گیومه می‌ماند؛ بقیه حذف."""
        inner = m.group(1).strip()
        return " " + inner if inner.lower().startswith(("no ", "without ", "the exact same")) else " "

    text = _BRANDING.sub(" ", _QUOTED.sub(keep, str(prompt or "")))
    text = re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", text)).strip(" ,")
    return text if not text or "unbranded" in text.lower() else f"{text.rstrip('.')}, {PLAIN}"


def loosens(product) -> bool:
    """آیا لباسِ آدمِ تصویر را می‌شود عوض کرد؟ بله، مگر خودِ لباس کالای فروشگاه باشد. ورودی: محصول یا None؛ خروجی: bool."""
    from services.video import scene_state

    return product is not None and (scene_state.is_service(product) or not scene_state.people_fit(product))


def validate_image(parsed, product=None):
    """خروجیِ مدل را اعتبارسنجی می‌کند: `(معتبر؟, فهرستِ ایرادها)`.

    product: لباسِ تنگِ آدمِ تصویر فقط وقتی گشاد می‌شود که خودِ لباس کالای فروشگاه نباشد (عکسِ ۵۰ چغر: خدمات است و باز با لگ درآمد)."""
    loosen = loosens(product)
    if not isinstance(parsed, dict):
        return False, ["output is not a JSON object"]
    problems = [key for key in REQUIRED_KEYS if key not in parsed]
    if not problems and not str(parsed.get("prompt_en", "")).strip():
        problems.append("prompt_en")
    if not problems:
        parsed["concept_fa"] = str(parsed["concept_fa"]).strip()
        parsed["prompt_en"] = modest_people(str(parsed["prompt_en"]).strip(), loosen=loosen)
        parsed["scene_en"] = str(parsed.get("scene_en", "") or "").strip()[:400]
        parsed["negative_en"] = modest_negative(str(parsed.get("negative_en", "") or "").strip())
        parsed["headline_fa"] = str(parsed.get("headline_fa", "") or "").strip()
        parsed["subline_fa"] = str(parsed.get("subline_fa", "") or "").strip()
    return (len(problems) == 0, problems)
