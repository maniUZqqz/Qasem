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
    "covered (a plain t-shirt and plain long trousers for an athlete, never shirtless or in underwear); a woman wears a headscarf "
    "and loose clothing, never leggings, shorts or a tank top. The picture is published by a business in Iran.\n"
)
_CLOTHES = "wearing a plain t-shirt and plain long trousers, fully clothed, modest"
#: لباسِ آقا همان لباسِ جایش است: کشاورز تی‌شرتِ ورزشی نمی‌پوشد (فیلم‌نامهٔ ۴۳ اباوان، ۱۴۰۵/۱۰/۰۶)
_CLOTHES_PLAIN = "wearing a plain shirt and long trousers, fully clothed, modest"
_CLOTHES_WORK = "wearing simple long-sleeved work clothes and long trousers, fully clothed, modest"
_WORKER = re.compile(r"\b(?:farmers?|gardeners?|workers?|engineers?|technicians?|mechanics?|plumbers?|carpenters?|welders?)\b", re.IGNORECASE)
#: «headscarf»ِ تنها را مدلِ تصویر پشتِ سر گره می‌زند و گوش و گردن پیدا می‌ماند (پوسترِ ۸۱ چغر)؛ پس جای روسری هم گفته می‌شود
_CLOTHES_WOMAN = "wearing a headscarf wrapped over her hair, ears and neck and loose long-sleeved clothing, fully clothed, modest"
_CLOTHES_SPORT = "wearing a headscarf wrapped over her hair, ears and neck, a long loose long-sleeved tunic that covers the hips and baggy wide-leg sweatpants, fully clothed, modest"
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
_COLOUR = r"(?:(?:light|dark|pale|navy|bright|soft)[- ])?(?:black|white|gr[ae]y|navy|blue|green|beige|brown|red|pink|purple|maroon|teal|olive|cream|yellow|orange)"
_SPORTSWEAR = re.compile(
    rf"(?:\b(?:an?|her|the)\s+)?\b(?:(?:tight|fitted|form-fitting|loose|loose-fitting|modern|stylish|sleek|comfortable|modest|matching)(?:,?\s+))*(?:({_COLOUR})\s+)?" r"(?:(?:athletic|sports?|workout|gym|yoga|fitness|active|exercise|training)[- ]?"
    r"(?:wear|clothes|clothing|attire|outfits?|apparel|gear|set)|activewear|sportswear|tracksuit)\b", re.IGNORECASE)
_WORN = re.compile(r"^[^.;]{0,24}?\b(?:wearing|dressed in|clad in|in (?:an? )?(?:\w+[ -]){0,4}(?:headscarf|hijab|tunic|manteau|hoodie|jacket|coat|sweater|shirt|top|dress|uniform|chador))\b", re.IGNORECASE)
_TEE = re.compile(r"\b(?:short[- ]sleeved? )?t-?shirts?\b", re.IGNORECASE)
#: خوابیدن و دراز کشیدن روی تخت: چنین تصویری از خانم در تبلیغِ ایران خطر دارد، هر قدر هم پوشیده باشد
_BED = re.compile(r"\b(?:asleep|sleep(?:s|ing)?|napping|(?:l(?:ying|ies|aying)|resting|reclin\w+) (?:down )?(?:peacefully |comfortably )?(?:in|on) (?:\w+ ){0,4}(?:bed|sofa|couch|mattress|pillows?)|in (?:her|his|their|a|the) (?:\w+ )?bed)\b", re.IGNORECASE)
_MAN = re.compile(r"\b(?:m[ae]n|male|boys?|guys?|father|groom)\b", re.IGNORECASE)


#: «لباسِ ورزشی» و «شلوارِ تمرین»: مدلِ عکس و ویدیو با این واژه‌ها نشانِ یک برندِ خارجی روی لباس می‌کشد (کلیپِ خبرِ ورزشی، ۱۴۰۵/۱۰/۰۹). «بی نشان» گفتن هم خودِ
#: نشان را می‌آورد؛ پس فقط «ساده» گفته می‌شود
_SPORTY = re.compile(
    r"\b(?:plain )?((?:(?:light|dark|pale|bright|navy)[- ])?(?:black|white|gr[ae]y|navy|blue|green|beige|brown|red|pink|purple|teal|olive|cream|yellow|orange) )?"
    r"(?:training|sports?|athletic|track|jogging|gym|workout|running)[- ](t-?shirts?|shirts?|tops?|trousers|pants|shorts|shoes|trainers|sneakers|hoodies?|jackets?)\b", re.IGNORECASE)


def unbranded(text: str) -> str:
    """«a navy sports t-shirt» ⇐ «a plain navy t-shirt»: لباسِ ورزشی با نامِ ساده گفته می‌شود تا نشانِ برند کشیده نشود. ورودی/خروجی: متن."""
    return _SPORTY.sub(lambda m: f"plain {m.group(1) or ''}{m.group(2)}", str(text or ""))


def _loosen(text: str) -> str:
    """لباسِ تنگ/کوتاهِ متن را گشاد و بلند می‌کند؛ تی‌شرت فقط وقتی عوض می‌شود که همهٔ آدم‌های متن خانم باشند. ورودی/خروجی: پرامپت."""
    text = _LEGS.sub("loose training trousers", text)      # خانم: پایین‌تر گشاد می‌شود؛ آقا: `unbranded` ساده‌اش می‌کند
    who = people_only(text)
    if _WOMAN.search(who) and not _MAN.search(who):
        text = _SPORTSWEAR.sub(lambda m: f"a long loose {m.group(1) + ' ' if m.group(1) else ''}tunic with baggy sweatpants", text)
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
    text = unbranded(_loosen(text)) if loosen else text
    people = people_only(text)
    woman = bool(_WOMAN.search(people))
    hers = _CLOTHES_SPORT if loosen and _SPORT.search(text) else _CLOTHES_WOMAN
    his = _CLOTHES if _SPORT.search(text) or re.search(r"muscular|bodybuild|weightlift", text, re.I) else _CLOTHES_WORK if _WORKER.search(people) else _CLOTHES_PLAIN
    clothes = hers if woman else his
    if not woman and _DRESSED.search(text):                # لباسش را خودِ متن گفته؛ لباسِ دوم حرفِ متناقض است
        return f"{text.rstrip(' .,')}, fully clothed, modest."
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
        parts.append("the woman wears a headscarf wrapped over her hair, ears and neck, a long dark loose knee-length coat with long sleeves and wide straight trousers down to the shoes" if loosen
                     else "the woman wears a headscarf and is covered by cloth from neck to ankles")
    if _MAN.search(people) or not parts:
        parts.append("the man wears a loose crew-neck t-shirt and long trousers" if _MAN.search(people) else "the person wears a loose crew-neck t-shirt and long trousers")
    return f"Modest family-friendly photo: {' and '.join(parts)}. {text}"


#: لباسی که خودِ همین فایل به پرامپت افزوده، و روسری در متنِ مدل؛ برای `as_man` برداشته می‌شود
_ADDED = re.compile("|".join([r",?\s*the (?:woman|man|person) is (?:%s)" % "|".join(re.escape(c.split(", fully")[0]) for c in (_CLOTHES, _CLOTHES_PLAIN, _CLOTHES_WORK, _CLOTHES_WOMAN, _CLOTHES_SPORT)),
                              *(re.escape(c.split(", fully")[0]) for c in (_CLOTHES_SPORT, _CLOTHES_WOMAN, _CLOTHES_PLAIN, _CLOTHES_WORK, _CLOTHES)),
                              r",?\s*(?:everyone is )?fully clothed, modest\.?"]), re.IGNORECASE)
_SCARF = re.compile(r"(?:,\s*|\b(?:wearing|in|with|and)\s+)(?:an? |her )?(?:(?:modest|loose|dark|light|white|black|gr[ae]y|navy|beige|green|blue|brown|simple|sports?)\s+){0,3}"
                    r"(?:headscar(?:f|ves)|hijabs?|chadors?)\b(?:\s+and\b)?", re.IGNORECASE)
_TO_HIM = ((r"women|ladies|girls", "men"), (r"woman|lady|girl", "man"), (r"female", "male"),
           (r"she", "he"), (r"her(?= \w)|hers", "his"), (r"her", "him"), (r"herself", "himself"))


def as_man(prompt: str) -> str:
    """همان صحنه با یک آقا، برای بارِ آخر: وقتی مدلِ تصویر دو بار پوششِ خانم را رعایت نکرد (پوسترِ کششِ چغر، ۱۴۰۵/۱۰/۰۶). ورودی/خروجی: پرامپتِ انگلیسی."""
    text = _SCARF.sub("", _ADDED.sub("", str(prompt or "")))
    for pattern, word in _TO_HIM:
        text = re.sub(rf"\b(?:{pattern})\b", lambda m, w=word: w.capitalize() if m.group(0)[0].isupper() else w, text, flags=re.IGNORECASE)
    people = people_only(text)
    if not _MAN.search(people):
        who = _PERSON.search(people)
        if who is not None:
            text = f"{text[:who.start()]}{'man' if who.group(0).lower() in ('person', 'model') else 'male ' + who.group(0)}{text[who.end():]}"
    text = re.sub(r"\b([Aa])n (?=male\b|man\b)", r"\1 ", text)
    text = re.sub(r"\s+([,.;])", r"\1", re.sub(r"(?:,\s*){2,}", ", ", re.sub(r"\s{2,}", " ", text))).strip(" ,")
    return modest_people(text)


def asked_for_woman(*texts) -> bool:
    """آیا صاحبِ فروشگاه خودش خانم خواسته یا کالا زنانه است؟ ورودی: دستور، نامِ کالا، …؛ خروجی: bool."""
    joined = " ".join(str(t or "") for t in texts)
    return bool(_WOMAN.search(joined) or re.search(r"(?<![آ-ی])(?:خانم|بانو|بانوان|زن|زنان|زنانه|دختر|دخترانه|مادر|عروس|دامن|روسری|مانتو)", joined))


def in_bed(prompt: str) -> bool:
    """آیا آدمِ این پرامپت خوابیده یا روی تخت است؟ (`modest_check.covered_image` چنین صحنه‌ای را با آقا می‌سازد.) ورودی: پرامپتِ انگلیسی؛ خروجی: bool."""
    return has_person(prompt) and bool(_BED.search(people_only(prompt)))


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
