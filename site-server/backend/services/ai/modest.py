"""پوششِ آدم‌ها در تصویر و ویدیوی ساخته‌شده: خروجی باید در بازارِ ایران بی‌دردسر منتشر شود.

پوسترِ اولِ «بدن‌سازی» (۱۴۰۵/۱۰/۰۵) حرفه‌ای بود ولی ورزشکار پیراهن نداشت؛ چنین تصویری در صفحهٔ کسب‌وکار حذف یا گزارش می‌شود.
قاعده هم در پرامپت گفته می‌شود (MODEST_RULE) و هم پس از جوابِ مدل، به پرامپتی که آدم دارد افزوده می‌شود (`modest_people`)، چون مدل همیشه
قاعده را رعایت نمی‌کند. خاموش کردن برای فروشِ خارج از ایران: متغیرِ محیطیِ NM_MODEST_PEOPLE=0.

استفاده: `services.ai.prompts.image_studio` (عکس و پوستر)، `services.ai.prompts.video_script` (صحنه‌های ویدیو)، `apps.regen.services` (تکهٔ
بازسازی‌شده)، `apps.photoedit.inpaint_graph` (پر کردنِ ناحیهٔ عکس) و `apps.thumbs.aibg` (پس‌زمینهٔ کاور).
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
    r"trainers?|instructors?|customers?|workers?|farmers?|engineers?|lad(?:y|ies)|guys?|couple|male|female)\b", re.IGNORECASE)
#: ادامهٔ نامِ همان آدم، با یک واژهٔ شغلی در میان
_SAME = re.compile(r"(?:(?:fitness|gym|sports?|personal|young|professional|football|volleyball)\s+){0,2}" + _PERSON.pattern, re.IGNORECASE)
_NO_PERSON = re.compile(r"\b(?:no|without|free of)\s+(?:people|person|humans?|models?|hands?)\b[^.,;]*", re.IGNORECASE)
#: وصفِ پوست و عضلهٔ برهنه: کنارِ «t-shirt» هم مدل را به بالاتنهٔ لخت می‌برد (پوسترِ ۳۴ چغر: «torso and arms visible … sweat glistening on his skin»)
_SKIN = re.compile(
    r",?\s*\b(?:(?:bare |muscular |toned )?(?:torso|chest|abs|abdomen|upper body)(?: and (?:bare )?arms?)? (?:clearly )?(?:visible|exposed|on display)|"
    r"(?:highlighting|showing(?: off)?|revealing|emphasi[sz]ing|accentuating|displaying|showcasing) (?:his|her|their|the) (?:\w+ )?(?:physique|muscles|musculature|body|abs|torso)(?: and)?|"
    r"(?:sharp(?:ly)?,? )?(?:well[- ])?(?:defined|chiseled|sculpted|ripped|bulging) (?:muscles|musculature|physique|abs|torso)|"
    r"(?:beads of )?(?:sweat|perspiration) (?:\w+ )?(?:on|over|across|down) (?:his|her|their|the) (?:\w+ )?(?:skin|body|chest|torso|muscles))\b", re.IGNORECASE)
_DRESSED = re.compile(r"\b(?:t-?shirts?|shirts?|hoodies?|jackets?|sweaters?|uniforms?|tracksuits?|sportswear|coats?|suits?|overalls?|jerseys?|chador|manteau)\b", re.IGNORECASE)
_BARE = re.compile(r"\b(?:shirtless|bare[- ]?chest(?:ed)?|topless|naked|nude|in (?:his|her) underwear|six[- ]pack abs|bikini|lingerie)\b,?\s*", re.IGNORECASE)


def enabled() -> bool:
    """آیا قاعدهٔ پوشش روشن است؟ پیش‌فرض: بله. خروجی: bool."""
    return os.getenv("NM_MODEST_PEOPLE", "1") != "0"


def modest_people(prompt: str) -> str:
    """اگر پرامپتِ انگلیسی آدم دارد، پوششِ مناسب را به آن می‌افزاید و واژه‌های برهنگی را برمی‌دارد. ورودی/خروجی: متن؛ بی‌آدم ⇒ بی‌تغییر."""
    text = str(prompt or "")
    if not enabled() or not _PERSON.search(_NO_PERSON.sub(" ", text)):
        return text
    text = re.sub(r"\s+([,.;])", r"\1", re.sub(r"(?:,\s*){2,}", ", ", _SKIN.sub("", _BARE.sub("", text)))).strip()
    if "fully clothed" in text.lower():
        return text
    clothes = _CLOTHES_WOMAN if _WOMAN.search(text) else _CLOTHES
    if not _DRESSED.search(text):                          # لباس کنارِ خودِ آدم گفته می‌شود: مدلِ تصویر به اولِ پرامپت بیشتر گوش می‌دهد
        text = _dress(text, clothes.split(", fully")[0])
    return f"{text.rstrip(' .,')}, the person is {clothes}."


def _dress(text: str, clothes: str) -> str:
    """جملهٔ لباس را درست پس از اولین آدمِ متن می‌گذارد («a male athlete wearing …»). ورودی: پرامپت، لباس؛ خروجی: پرامپت."""
    skip = [m.span() for m in _NO_PERSON.finditer(text)]
    who = next((m for m in _PERSON.finditer(text) if not any(a <= m.start() < b for a, b in skip)), None)
    if who is None:
        return text
    end = who.end()
    while (more := _SAME.match(text, end + 1)) is not None:        # «male athlete» و «male fitness instructor» یک نفرند
        end = more.end()
    return f"{text[:end]} {clothes}{text[end:]}"


def modest_negative(negative: str) -> str:
    """واژه‌های برهنگی را به پرامپتِ منفی می‌افزاید (یک بار). ورودی/خروجی: متن."""
    if not enabled() or "shirtless" in (negative or "").lower():
        return negative or ""
    return ", ".join(x for x in [(negative or "").strip(" ,"), "shirtless, bare chest, nudity, revealing clothes"] if x)
