"""پوششِ آدم‌ها در تصویر و ویدیوی ساخته‌شده: خروجی باید در بازارِ ایران بی‌دردسر منتشر شود.

پوسترِ اولِ «بدن‌سازی» (۱۴۰۵/۱۰/۰۵) حرفه‌ای بود ولی ورزشکار پیراهن نداشت؛ چنین تصویری در صفحهٔ کسب‌وکار حذف یا گزارش می‌شود.
قاعده هم در پرامپت گفته می‌شود (MODEST_RULE) و هم پس از جوابِ مدل، به پرامپتی که آدم دارد افزوده می‌شود (`modest_people`)، چون مدل همیشه
قاعده را رعایت نمی‌کند. خاموش کردن برای فروشِ خارج از ایران: متغیرِ محیطیِ NM_MODEST_PEOPLE=0.

استفاده: `services.ai.prompts.image_studio` (عکس و پوستر) و `services.ai.prompts.video_script` (صحنه‌های ویدیو).
"""
import os
import re

MODEST_RULE = (
    "- PEOPLE (only if the concept needs one): fully clothed in modest everyday or sports clothing, torso, arms and legs "
    "covered (a t-shirt and training trousers for an athlete, never shirtless or in underwear); a woman wears a headscarf "
    "and loose clothing. The picture is published by a business in Iran.\n"
)
_CLOTHES = "wearing a sports t-shirt and long training trousers, fully clothed, modest"
_CLOTHES_WOMAN = "wearing a headscarf and loose long-sleeved clothing, fully clothed, modest"
_WOMAN = re.compile(r"\b(?:woman|women|girl|girls|lady|ladies|female|mother|bride)\b", re.IGNORECASE)
_PERSON = re.compile(
    r"\b(?:wom[ae]n|m[ae]n|girls?|boys?|person|people|models?|athletes?|bodybuilders?|weightlifters?|lifters?|runners?|coach(?:es)?|"
    r"trainers?|customers?|workers?|farmers?|engineers?|lad(?:y|ies)|guys?|couple|male|female)\b", re.IGNORECASE)
_NO_PERSON = re.compile(r"\b(?:no|without|free of)\s+(?:people|person|humans?|models?|hands?)\b[^.,;]*", re.IGNORECASE)
_BARE = re.compile(r"\b(?:shirtless|bare[- ]?chest(?:ed)?|topless|naked|nude|in (?:his|her) underwear|six[- ]pack abs|bikini|lingerie)\b,?\s*", re.IGNORECASE)


def enabled() -> bool:
    """آیا قاعدهٔ پوشش روشن است؟ پیش‌فرض: بله. خروجی: bool."""
    return os.getenv("NM_MODEST_PEOPLE", "1") != "0"


def modest_people(prompt: str) -> str:
    """اگر پرامپتِ انگلیسی آدم دارد، پوششِ مناسب را به آن می‌افزاید و واژه‌های برهنگی را برمی‌دارد. ورودی/خروجی: متن؛ بی‌آدم ⇒ بی‌تغییر."""
    text = str(prompt or "")
    if not enabled() or not _PERSON.search(_NO_PERSON.sub(" ", text)):
        return text
    text = _BARE.sub("", text)
    if "fully clothed" in text.lower():
        return text
    clothes = _CLOTHES_WOMAN if _WOMAN.search(text) else _CLOTHES
    return f"{text.rstrip(' .,')}, the person is {clothes}."


def modest_negative(negative: str) -> str:
    """واژه‌های برهنگی را به پرامپتِ منفی می‌افزاید (یک بار). ورودی/خروجی: متن."""
    if not enabled() or "shirtless" in (negative or "").lower():
        return negative or ""
    return ", ".join(x for x in [(negative or "").strip(" ,"), "shirtless, bare chest, nudity, revealing clothes"] if x)
