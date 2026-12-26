"""«صحنهٔ آغازِ موشن با عکس»: وقتی کالا یا خبر عکسی ندارد، خودِ سامانه یک عکسِ مرتبط می‌سازد تا ویدیو فقط نوشته نباشد.

چرا: موشنِ «توسعهٔ فردی و بدن‌سازیِ» چغر (۹۴، ۱۴۰۵/۱۰/۰۵) تمیز و خوانا بود ولی از اول تا آخر نوشته روی زمینهٔ سیاه؛ چنین ویدیویی در شبکه‌های اجتماعی
دیده نمی‌شود. کالای عکس‌دار همچنان عکسِ واقعیِ خودش را می‌گیرد (`product_shot.with_product_photo`)؛ این فایل فقط برای خدمات، آموزش و خبر است.

روند: مدلِ متن هم‌زمان با طرح یک جملهٔ انگلیسی («picture») برای عکسِ آغاز می‌نویسد ⇐ `clean` آن را می‌سنجد ⇐ `make` همان مسیرِ پس‌زمینهٔ کاور
(`apps.thumbs.aibg`، FLUX روی سرورِ پردازش) را صدا می‌زند و منتظر می‌ماند ⇐ `place` عکس را جای صحنهٔ عنوانِ اول می‌گذارد (`image_hero`).
راستگویی: خودِ کالا هرگز کشیده نمی‌شود (فقط جا و فضا)؛ برای خبر هیچ آدم، پرچم یا نشانِ تیمی نمی‌آید و روی عکس «تصویر تزئینی است» نوشته می‌شود.
هر مشکلی (سرور خاموش، صفِ بلند، جملهٔ نامناسب) ⇒ همان طرحِ بی‌عکس؛ موشن به خاطرِ عکس نمی‌افتد.

استفاده: `apps.motion.ai.script_from_idea(picture=True)` از مسیرِ صف‌دار. آزمون: `apps.motion.tests_scene_photo`.
"""
from __future__ import annotations

import logging
import re
import time

logger = logging.getLogger(__name__)

#: قابِ ویدیو ⇒ قالبِ هم‌شکل در پس‌زمینه‌سازِ کاور
_FORMATS = {"9:16": "story", "1:1": "ig_square", "4:5": "ig_portrait", "16:9": "youtube"}
WAIT_S = 1200            # یک تکهٔ ویدیوی Wan حدودِ دوازده دقیقه کارت را می‌گیرد؛ بیشتر از این نمی‌مانیم
POLL_S = 5
DECOR_NOTE = "تصویر تزئینی است"
_ASCII = re.compile(r"^[A-Za-z0-9 ,.'\-:;()/&+!?\"%]+$")
_PICTURE_KEYS = ("image", "screenshot", "before_image", "after_image", "image_a", "image_b")
#: چیزهایی که در عکسِ خبری نباید باشد (شبیهِ آدمِ واقعی، نشان، پرچم)
_NEWS_FORBIDDEN = re.compile(r"\b(man|men|woman|women|person|people|player|players|athlete|athletes|coach|team|crowd|fans?|face|portrait|logo|flag|jersey|president|minister|he|she|they)\b", re.I)
_PEOPLE = re.compile(r"\b(man|men|woman|women|person|people|athlete|athletes|coach|trainer|he|she)\b", re.I)
NEWS_FALLBACK = "An empty sports field at dusk under bright floodlights, green grass in sharp detail, light mist, wide low angle"

RULE = ('\nAlso write "picture": ONE English sentence (12 to 30 words) describing a realistic photograph for the opening of the video: the place, the light and the mood that '
        "belong to the topic of the idea. Never describe a screen, a chart, words, a logo or packaging")
RULE_GOODS = ", and never the product itself: only the place where it is used"
RULE_NEWS = ", and no person, flag or team sign: only an empty place or a piece of equipment that belongs to the news"


def has_picture(scenes: list) -> bool:
    """آیا طرح همین حالا تصویری دارد؟ ورودی: صحنه‌ها؛ خروجی: bool."""
    return any(isinstance(sc, dict) and any(sc.get(k) for k in _PICTURE_KEYS) for sc in scenes)


def is_wanted(store, product) -> bool:
    """آیا برای این ایده عکس ساخته شود؟ ورودی: فروشگاه، محصولِ نام‌برده (یا None)؛ خروجی: bool. محصولِ عکس‌دار ⇒ خیر (عکسِ واقعیِ خودش می‌آید)."""
    from .product_shot import main_image_ref

    if getattr(store, "pk", None) is None:
        return False
    return product is None or not main_image_ref(product)


def rule(product, news: bool) -> str:
    """جمله‌ای که از مدل شرحِ عکس را می‌خواهد. ورودی: محصول یا None، خبری است؟؛ خروجی: str برای تهِ پرامپت."""
    from apps.shoot.plan import is_service

    if news:
        return RULE + RULE_NEWS + "."
    if product is not None and not is_service(product):
        return RULE + RULE_GOODS + "."
    return RULE + "."


def with_key(schema: dict) -> dict:
    """شِمای طرح با کلیدِ `picture` در آغاز (مدل به ترتیبِ کلیدها می‌نویسد)."""
    return {**schema, "properties": {"picture": {"type": "string"}, **schema["properties"]}, "required": ["picture", *schema.get("required", [])]}


def clean(picture, news: bool = False) -> str:
    """جملهٔ مدل را برای FLUX آماده می‌کند. ورودی: متنِ خام، خبری است؟؛ خروجی: str یا '' (فارسی، بسیار کوتاه یا بسیار بلند).

    خبر اگر آدم، پرچم یا نشان داشته باشد با صحنهٔ خنثای زمینِ خالی جایگزین می‌شود."""
    text = re.sub(r"\s+", " ", str(picture or "").replace("’", "'").replace("“", '"').replace("”", '"').replace("—", "-").replace("–", "-")).strip()
    ok = bool(_ASCII.match(text)) and len(text.split()) >= 6
    if news and (not ok or _NEWS_FORBIDDEN.search(text)):
        return NEWS_FALLBACK
    return text[:420].rsplit(" ", 1)[0] if ok and len(text) > 420 else text if ok else ""


def prompt(picture: str, *, news: bool = False) -> str:
    """دستورِ کاملِ FLUX: عکاسیِ واقعی، سوژه بالا و یک‌سومِ پایین آرام و تیره‌تر، چون عنوان آن‌جا می‌نشیند. ورودی: جملهٔ پاک؛ خروجی: str."""
    alone = ", empty of people" if news or not _PEOPLE.search(picture) else ""
    return (picture.rstrip(" .") + ". Realistic editorial photograph, natural light, sharp main subject in the upper half, calm darker area in the lower third"
            + alone + ", no text, no letters, no logos, no watermark")


def make(store, picture: str, aspect: str, *, news: bool = False, wait_s: int = WAIT_S, sleep=time.sleep) -> str:
    """عکس را روی سرورِ پردازش می‌سازد و منتظر می‌ماند. ورودی: فروشگاه، جملهٔ پاک، قابِ ویدیو؛ خروجی: نشانیِ «photo:ID» یا ''.

    سرورِ خاموش ⇒ درخواستی ثبت نمی‌شود. دیرتر از ``wait_s`` ⇒ همان کار لغو می‌شود تا بعداً بی‌صاحب کارت را نگیرد."""
    from apps.thumbs import aibg

    try:
        if not aibg.availability()["online"]:
            return ""
        uid = aibg.request(store, None, prompt_en=prompt(picture, news=news), fmt=_FORMATS.get(aspect, "story"), meta={"for": "motion"})["job"]
        waited = 0
        while waited <= wait_s:
            st = aibg.status(store, uid) or {}
            if st.get("state") == "READY":
                return f"photo:{st['asset']['id']}"
            if st.get("state") in ("FAILED", "CANCELLED", None):
                return ""
            sleep(POLL_S)
            waited += POLL_S
        aibg.cancel(store, uid)
    except Exception as exc:  # noqa: BLE001 — عکسِ آغاز اختیاری است
        logger.info("motion: opening picture skipped (%s)", exc)
    return ""


def place(scenes: list, ref: str, *, news: bool = False) -> list:
    """عکس را جای صحنهٔ عنوانِ اول می‌گذارد. ورودی: صحنه‌ها، نشانیِ عکس؛ خروجی: صحنه‌ها.

    عنوان و زیرعنوانِ همان صحنه روی عکس می‌آید (زیرعنوان فقط اگر جا شود)؛ اگر صحنهٔ اول عنوان نبود، صحنهٔ تازه جلوی همه می‌آید."""
    if not ref or not scenes or not isinstance(scenes[0], dict):
        return scenes
    first = scenes[0]
    title = str(first.get("title") or first.get("text") or first.get("caption") or "").strip()
    if first.get("type") not in ("title", "kinetic_title", "image_hero") or not title:
        title, rest = "", scenes
    else:
        rest = scenes[1:]
    sub = str(first.get("subtitle") or "").strip() if title else ""
    caption = title
    if sub and len(title) + len(sub) <= 84:
        caption = title + (" " if title[-1] in ".!؟?:؛،" else ": ") + sub
    kicker = str(first.get("kicker") or "").strip() if title else ""
    if news:
        kicker = f"{kicker} · {DECOR_NOTE}" if kicker else DECOR_NOTE
    hero = {"type": "image_hero", "duration": max(4.0, min(6.0, float(first.get("duration") or 4.5))), "caption": caption[:140], "image": ref}
    if kicker:
        hero["kicker"] = kicker[:60]
    if not caption:
        heads = [str(sc.get("title") or "").strip() for sc in scenes if isinstance(sc, dict) and sc.get("title")]
        if not heads:
            return scenes
        hero["caption"] = heads[0][:140]
    return [hero, *rest]


def with_scene_picture(scenes: list, store, picture, *, aspect: str = "9:16", news: bool = False, build=None) -> list:
    """کلِ کار در یک صدا: طرحِ بی‌تصویر ⇐ عکس ساخته و گذاشته می‌شود. ورودی: صحنه‌ها، فروشگاه، جملهٔ مدل؛ خروجی: صحنه‌ها (هر مشکل ⇒ همان ورودی)."""
    if has_picture(scenes):
        return scenes
    text = clean(picture, news)
    return place(scenes, (build or make)(store, text, aspect, news=news), news=news) if text else scenes
