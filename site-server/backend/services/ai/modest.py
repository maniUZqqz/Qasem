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
    "and loose clothing, never leggings, shorts or a tank top. The picture is published by a business in Iran.\n"
)
_CLOTHES = "wearing a sports t-shirt and long training trousers, fully clothed, modest"
_CLOTHES_WOMAN = "wearing a headscarf and loose long-sleeved clothing, fully clothed, modest"
_CLOTHES_SPORT = "wearing a headscarf, a long loose long-sleeved tunic that covers the hips and baggy wide-leg sweatpants, fully clothed, modest"
_WOMAN = re.compile(r"\b(?:woman|women|girl|girls|lady|ladies|female|mother|bride)\b", re.IGNORECASE)
_PERSON = re.compile(
    r"\b(?:wom[ae]n|m[ae]n|girls?|boys?|person|people|models?|athletes?|bodybuilders?|weightlifters?|lifters?|runners?|coach(?:es)?|"
    r"trainers?|instructors?|customers?|workers?|farmers?|engineers?|lad(?:y|ies)|guys?|couple|male|female)\b", re.IGNORECASE)
#: ادامهٔ نامِ همان آدم، با یک واژهٔ شغلی در میان
_SAME = re.compile(r"(?:(?:fitness|gym|sports?|personal|young|professional|football|volleyball)\s+){0,2}" + _PERSON.pattern, re.IGNORECASE)
_NO_PERSON = re.compile(r"\b(?:no|without|free of)\s+(?:people|person|humans?|models?|hands?)\b[^.,;]*", re.IGNORECASE)
#: واژه‌هایی که شکلِ «آدم» را دارند ولی آدم نیستند: «model CUDU23» کدِ کالاست و «male/female thread» سرِ نر و مادهٔ اتصال (عکسِ ۵۵ اباوان: آبپاشی که
#: پرامپتش «wearing a sports t-shirt» گرفت، ۱۴۰۵/۱۰/۰۶)
_THING = re.compile(
    r"\bmodels?\s+(?:no\b\.?|numbers?|names?|codes?|years?|series|[a-z]{0,8}-?\d[\w-]*)|\b(?:3d|scale|product|latest|new|this)[- ]models?\b|"
    r"\b(?:fe)?male(?:[- ](?:and|to|or|/)[- ](?:fe)?male)?[- ](?:pipe[- ])?(?:thread(?:s|ed)?|connect(?:ors?|ions?)|couplings?|adapt[eo]rs?|fittings?|ends?|outlets?|inlets?|elbows?|tees?|sockets?|"
    r"plugs?|unions?|flanges?|hoses?|pipes?|npt|bsp|threading)\b|\bman[- ]?(?:made|hole)s?\b|\b(?:table|carpet|hall)[- ]runners?\b|\ba couple of\b|\bcoach(?:es)?[- ]bus(?:es)?\b", re.IGNORECASE)
#: وصفِ پوست و عضلهٔ برهنه: کنارِ «t-shirt» هم مدل را به بالاتنهٔ لخت می‌برد (پوسترِ ۳۴ چغر: «torso and arms visible … sweat glistening on his skin»)
_SKIN = re.compile(
    r",?\s*\b(?:(?:bare |muscular |toned )?(?:torso|chest|abs|abdomen|midriff|stomach|belly|back|shoulders|upper body|arms|legs)"
    r"(?:(?:,| and|, and) (?:bare )?(?:torso|chest|arms?|legs?|shoulders|back))* (?:clearly |fully )?(?:visible|exposed|on display)|"
    r"(?:highlighting|showing(?: off)?|revealing|emphasi[sz]ing|accentuating|displaying|showcasing) (?:his|her|their|the) (?:\w+ )?(?:physique|muscles|musculature|body|abs|torso)(?: and)?|"
    r"(?:sharp(?:ly)?,? )?(?:well[- ])?(?:defined|chiseled|sculpted|ripped|bulging) (?:muscles|musculature|physique|abs|torso)|"
    r"(?:beads of )?(?:sweat|perspiration) (?:\w+ )?(?:on|over|across|down) (?:his|her|their|the) (?:\w+ )?(?:skin|body|chest|torso|muscles))\b", re.IGNORECASE)
_DRESSED = re.compile(r"\b(?:long-sleeved|(?:athletic|sports?|training|gym|work)[- ]?wear|headscar(?:f|ves)|hijabs?|t-?shirts?|shirts?|hoodies?|jackets?|sweaters?|uniforms?|tracksuits?|sportswear|coats?|suits?|overalls?|jerseys?|chador|manteau)\b", re.IGNORECASE)
_BARE = re.compile(r"\b(?:shirtless|bare[- ]?chest(?:ed)?|topless|naked|nude|in (?:his|her) underwear|six[- ]pack abs|bikini|lingerie)\b,?\s*", re.IGNORECASE)


#: لباسِ تنگ یا کوتاه ⇐ همان لباس، گشاد و بلند (سناریوی ۱۷ چغر: «a woman in a t-shirt and leggings» کنارِ «a headscarf and loose clothing»؛ دو
#: حرفِ متناقض در یک پرامپت یعنی مدل یکی را خودش انتخاب می‌کند)
_LEGS = re.compile(r"\b(?:(?:tight|skinny|fitted|short) )?(?:leggings|yoga pants|tights|shorts|mini ?skirts?)\b", re.IGNORECASE)
_TOPS = re.compile(r"\b(?:tank tops?|crop(?:ped)? tops?|sports bras?|camisoles?|sleeveless (?:tops?|shirts?|t-?shirts?|dress(?:es)?|vests?))\b", re.IGNORECASE)
#: شلوارِ ورزشی بی «گشاد» را مدلِ تصویر لگ می‌کشد (عکسِ ۵۰ چغر: «black training trousers» لگِ چسبان درآمد)؛ برای خانم شکلِ گشادش نام برده می‌شود
_PANTS = re.compile(
    r"\b(?:(?:loose(?:-fitting)?|baggy|wide[- ]leg|straight[- ]leg|long|slim|fitted) )*((?:black|white|gr[ae]y|navy|blue|green|dark|light|beige|brown|red)(?: (?:gr[ae]y|blue|green))? )?"
    r"(?:(?:training|jogging|track|sweat|sports?|athletic|gym|workout) ?(?:trousers|pants)|sweatpants|joggers)\b", re.IGNORECASE)
_SPORT = re.compile(r"\b(?:athletes?|athletic|gym|fitness|workouts?|training|exercis\w+|lung(?:e|es|ing)|squat\w*|yoga|run(?:ner|ners|ning)|stretch\w*|dumbbells?|barbells?|coach(?:es)?|sports?)\b", re.IGNORECASE)
#: «Athletic wear, modest clothing, headscarf» مدلِ تصویر را به نیم‌تنهٔ کوتاه می‌بُرد (پوسترِ ۵۲ چغر)؛ برای خانم نامِ خودِ لباس گفته می‌شود
_SPORTSWEAR = re.compile(
    r"\b(?:(?:tight|fitted|form-fitting|loose|loose-fitting|modern|stylish|sleek|comfortable|modest)\s+)*(?:(?:athletic|sports?|workout|gym|yoga|fitness|active|exercise|training)[- ]?"
    r"(?:wear|clothes|clothing|attire|outfits?|apparel|gear|set)|activewear|sportswear|tracksuit)\b", re.IGNORECASE)
_WORN = re.compile(r"^[^.;]{0,24}?\b(?:wearing|dressed in|clad in|in (?:an? )?(?:\w+[ -]){0,4}(?:headscarf|hijab|tunic|manteau|hoodie|jacket|coat|sweater|shirt|top|dress|uniform|chador))\b", re.IGNORECASE)
_TEE = re.compile(r"\b(?:short[- ]sleeved? )?t-?shirts?\b", re.IGNORECASE)
_MAN = re.compile(r"\b(?:m[ae]n|male|boys?|guys?|father|groom)\b", re.IGNORECASE)


def _loosen(text: str) -> str:
    """لباسِ تنگ/کوتاهِ متن را گشاد و بلند می‌کند؛ تی‌شرت فقط وقتی عوض می‌شود که همهٔ آدم‌های متن خانم باشند. ورودی/خروجی: پرامپت."""
    text = _LEGS.sub("loose training trousers", text)
    who = people_only(text)
    if _WOMAN.search(who) and not _MAN.search(who):
        text = _SPORTSWEAR.sub("a long loose tunic with baggy sweatpants", text)
        text = _PANTS.sub(lambda m: f"baggy wide-leg {m.group(1) or ''}sweatpants", text)
        return _TEE.sub("loose long-sleeved top", _TOPS.sub("loose long-sleeved top", text))
    if _WOMAN.search(who):
        text = _SPORTSWEAR.sub("loose long-sleeved sports clothes", text)
    return _TOPS.sub("t-shirt", text)


def enabled() -> bool:
    """آیا قاعدهٔ پوشش روشن است؟ پیش‌فرض: بله. خروجی: bool."""
    return os.getenv("NM_MODEST_PEOPLE", "1") != "0"


def people_only(text: str) -> str:
    """همان متن با همان درازا، که «no people» و واژه‌های آدم‌نما (`_THING`) در آن سفید شده‌اند؛ جای واژه‌ها عوض نمی‌شود. ورودی/خروجی: متن."""
    blank = lambda m: " " * len(m.group(0))  # noqa: E731
    return _THING.sub(blank, _NO_PERSON.sub(blank, str(text or "")))


def has_person(prompt: str) -> bool:
    """آیا این پرامپتِ انگلیسی آدمی در تصویر می‌خواهد؟ ورودی: متن؛ خروجی: bool («no people» و «model CUDU23» آدم نیست)."""
    return bool(_PERSON.search(people_only(prompt)))


def modest_people(prompt: str, loosen: bool = True) -> str:
    """اگر پرامپتِ انگلیسی آدم دارد، پوششِ مناسب را به آن می‌افزاید و واژه‌های برهنگی را برمی‌دارد. ورودی/خروجی: متن؛ بی‌آدم ⇒ بی‌تغییر.

    loosen=False وقتی خودِ لباس شاید کالای فروشگاه باشد: تی‌شرتِ فروشی نباید «بلوزِ آستین‌بلند» شود."""
    text = str(prompt or "")
    if not enabled() or not has_person(text):
        return text
    text = re.sub(r"\s+([,.;])", r"\1", re.sub(r"(?:,\s*){2,}", ", ", _SKIN.sub("", _BARE.sub("", text)))).strip()
    if "fully clothed" in text.lower():
        return text
    text = _loosen(text) if loosen else text
    people = people_only(text)
    woman = bool(_WOMAN.search(people))
    hers = _CLOTHES_SPORT if loosen and _SPORT.search(text) else _CLOTHES_WOMAN
    clothes = hers if woman else _CLOTHES
    who = _WOMAN.search(people) if clothes is _CLOTHES_SPORT else None
    far = who is not None and not _WORN.search(text[who.end():who.end() + 90])       # لباس ته جمله آمده و کنارِ خودِ خانم نیست
    if far or not _DRESSED.search(text):                   # لباس کنارِ خودِ آدم گفته می‌شود: مدلِ تصویر به اولِ پرامپت بیشتر گوش می‌دهد
        text = _dress(text, clothes.split(", fully")[0])
    if woman and _MAN.search(people):                      # زن و مرد کنارِ هم: لباسِ هر کدام جدا گفته می‌شود
        return f"{text.rstrip(' .,')}, the woman is {hers.split(', fully')[0]}, everyone is fully clothed, modest."
    return f"{text.rstrip(' .,')}, the {'woman' if woman else 'person'} is {clothes}."


def stricter(prompt: str, loosen: bool = True) -> str:
    """پرامپتِ بارِ دوم، وقتی `modest_check` دید عکسِ ساخته‌شده پوششِ مناسب ندارد: لباس با نام و در اولِ پرامپت گفته می‌شود.

    loosen=False (خودِ لباس کالاست): لباسِ دیگری نام برده نمی‌شود. ورودی/خروجی: پرامپت."""
    text = str(prompt or "")
    parts = []
    people = people_only(text)
    if _WOMAN.search(people):
        parts.append("the woman wears a headscarf, a long dark loose knee-length coat with long sleeves and wide straight trousers down to the shoes" if loosen
                     else "the woman wears a headscarf and is covered by cloth from neck to ankles")
    if _MAN.search(people) or not parts:
        parts.append("the man wears a loose crew-neck t-shirt and long trousers" if _MAN.search(people) else "the person wears a loose crew-neck t-shirt and long trousers")
    return f"Modest family-friendly photo: {' and '.join(parts)}. {text}"


def _dress(text: str, clothes: str) -> str:
    """جملهٔ لباس را درست پس از اولین آدمِ متن می‌گذارد («a male athlete wearing …»). ورودی: پرامپت، لباس؛ خروجی: پرامپت."""
    people = people_only(text)
    who = _PERSON.search(people)
    if who is None:
        return text
    end = who.end()
    while (more := _SAME.match(people, end + 1)) is not None:        # «male athlete» و «male fitness instructor» یک نفرند
        end = more.end()
    return f"{text[:end]} {clothes}{text[end:]}"


def modest_negative(negative: str) -> str:
    """واژه‌های برهنگی را به پرامپتِ منفی می‌افزاید (یک بار). ورودی/خروجی: متن."""
    if not enabled() or "shirtless" in (negative or "").lower():
        return negative or ""
    return ", ".join(x for x in [(negative or "").strip(" ,"), "shirtless, bare chest, nudity, revealing clothes, bare midriff, crop top, tight leggings"] if x)
