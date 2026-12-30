"""توضیحِ فارسیِ موسیقی و افکت ⇐ چند واژهٔ انگلیسی برای مدلِ صدا، بی مدلِ متن و همان لحظه.

چرا: ترجمه را مدلِ متن می‌کرد؛ وقتی سرورِ پردازش سرگرم بود مشتری سه دقیقه پشتِ «ساخت» می‌ماند و آخرش خطا می‌گرفت (۱۴۰۵/۱۰/۰۹). مدلِ صدا
جمله نمی‌خواهد؛ «energetic, motivational, gym workout» از جملهٔ کامل بهتر جواب می‌دهد.
چطور: `services/audio/studio.to_english` اول این‌جا را می‌پرسد: همهٔ واژه‌های معنی‌دار شناخته ⇒ همین؛ وگرنه مدلِ متن؛ مدل جواب نداد ⇒ همان واژه‌های شناخته.
افزودنِ واژه: یک سطر در ``WORDS`` (کلیدِ چندکلمه‌ای هم می‌شود؛ درازتر زودتر دیده می‌شود)."""
from __future__ import annotations

import re

#: حال‌وهوا، سبک، ساز، جا و صدا. کلید بی نیم‌فاصله و بی کسره نوشته می‌شود
WORDS = {
    # حال‌وهوا
    "پرانرژی": "energetic", "پر انرژی": "energetic", "انرژی": "energetic", "انگیزشی": "motivational, uplifting", "انگیزه": "motivational", "شاد": "happy, cheerful", "شادی": "happy, cheerful",
    "غمگین": "sad, emotional", "غم": "sad, emotional", "آرام": "calm, gentle", "آرامش": "calm, relaxing", "آرامش بخش": "relaxing, soothing", "ملایم": "soft, gentle", "روشن": "bright, optimistic",
    "احساسی": "emotional", "عاشقانه": "romantic, tender", "حماسی": "epic, powerful", "هیجانی": "exciting, driving", "هیجان": "exciting, driving", "هیجان انگیز": "exciting, driving", "ترسناک": "dark, scary",
    "مرموز": "mysterious", "رازآلود": "mysterious", "تاریک": "dark", "جدی": "serious", "رسمی": "corporate, formal", "شرکتی": "corporate", "لوکس": "elegant, luxurious", "شیک": "elegant, stylish",
    "کودکانه": "playful, for children", "بچگانه": "playful, for children", "بامزه": "funny, playful", "خنده دار": "funny, playful", "امیدوارکننده": "hopeful", "امید": "hopeful", "الهام بخش": "inspiring",
    "قوی": "powerful", "قدرتمند": "powerful", "کوبنده": "punchy, hard-hitting", "تند": "fast tempo", "سریع": "fast", "کند": "slow tempo", "آهسته": "slow, quiet", "بلند": "loud", "نرم": "soft",
    "مدرن": "modern", "امروزی": "modern", "قدیمی": "vintage", "نوستالژیک": "nostalgic", "سینمایی": "cinematic", "تبلیغاتی": "commercial advertising", "تبلیغ": "commercial advertising", "پس زمینه": "background",
    "زمینه": "background", "گرم": "warm", "سرد": "cold", "سنگین": "heavy", "سبک": "light", "ساده": "minimal, simple", "تنش": "tense", "دلهره": "suspense, tense", "پیروزی": "victorious, triumphant",
    # سبک
    "سنتی": "traditional Persian", "ایرانی": "Persian", "محلی": "folk", "پاپ": "pop", "راک": "rock", "رپ": "hip hop beat", "هیپ هاپ": "hip hop beat", "ترپ": "trap beat", "جاز": "jazz", "کلاسیک": "classical",
    "الکترونیک": "electronic", "تکنو": "techno", "هاوس": "house", "لوفای": "lo-fi", "لو فای": "lo-fi", "بی کلام": "instrumental", "بیکلام": "instrumental", "رقص": "dance", "ارکسترال": "orchestral", "ارکستر": "orchestral",
    # ساز
    "گیتار": "acoustic guitar", "گیتار برقی": "electric guitar", "پیانو": "piano", "ویولن": "violin", "ویولون": "violin", "سنتور": "santur", "تار": "tar lute", "سه تار": "setar lute", "دف": "daf frame drum",
    "نی": "ney flute", "تنبک": "tombak drum", "درام": "drums", "طبل": "drums", "فلوت": "flute", "سینتی سایزر": "synthesizer", "بیس": "deep bass", "ضرب": "rhythmic beat", "ریتم": "rhythmic beat", "ریتمیک": "rhythmic",
    # جا و موضوع
    "باشگاه": "gym", "ورزشی": "sports workout", "ورزش": "sports workout", "بدنسازی": "bodybuilding gym workout", "بدن سازی": "bodybuilding gym workout", "فیتنس": "fitness workout", "یوگا": "yoga, calm", "عطر": "perfume, elegant", "تمرین": "workout", "طبیعت": "nature", "کشاورزی": "farm countryside", "مزرعه": "farm field", "باغ": "garden",
    "جنگل": "forest", "دریا": "sea waves", "ساحل": "beach", "رودخانه": "flowing river", "کوه": "mountain", "شهر": "city", "خیابان": "street traffic", "کافه": "coffee shop", "رستوران": "restaurant", "آشپزخانه": "kitchen",
    "فروشگاه": "shop", "بازار": "busy bazaar", "اداره": "office", "دفتر": "office", "کارخانه": "factory machines", "کارگاه": "workshop", "خانه": "home", "سفر": "travel", "عروسی": "wedding", "تولد": "birthday party",
    "جشن": "celebration", "نوروز": "Persian new year celebration", "یلدا": "cozy winter night", "صبح": "morning", "شب": "night", "بهار": "spring", "تابستان": "summer", "پاییز": "autumn", "زمستان": "winter",
    "مد": "fashion", "زیبایی": "beauty", "آرایشی": "beauty", "فناوری": "technology", "تکنولوژی": "technology", "بازی": "video game", "آموزشی": "educational", "پزشکی": "medical", "غذا": "food", "ماشین": "car", "خودرو": "car",
    # صدا
    "آب": "water", "پاشیدن آب": "water spraying", "پاشیدن": "splashing", "پاشیده": "splashing", "آبپاش": "sprinkler spraying water", "آبیاری": "sprinkler irrigation", "باران": "rain", "رعد": "thunder", "رعد و برق": "thunder and lightning", "باد": "wind",
    "آتش": "crackling fire", "چمن": "on grass", "برگ": "rustling leaves", "پرنده": "birds chirping", "پرندگان": "birds chirping", "گنجشک": "sparrows chirping", "گربه": "cat meowing", "سگ": "dog barking", "خروس": "rooster crowing",
    "بسته شدن در": "door closing", "باز شدن در": "door opening", "کوبیدن در": "door slam", "در زدن": "knocking on a door", "در چوبی": "wooden door", "در آهنی": "metal door", "زنگ": "bell ringing", "زنگ در": "doorbell", "تلفن": "phone ringing", "پیامک": "message notification", "اعلان": "notification", "کلیک": "click", "کیبورد": "keyboard typing", "تایپ": "keyboard typing",
    "قدم": "footsteps", "پا": "footsteps", "دویدن": "running footsteps", "دست زدن": "applause", "تشویق": "crowd cheering and applause", "جمعیت": "crowd", "خنده": "laughter", "نفس": "breathing", "قلب": "heartbeat",
    "وزنه": "weights clanking", "وزنه ها": "weights clanking", "دمبل": "dumbbells clanking", "هالتر": "barbell clanking", "تردمیل": "treadmill running", "طناب": "jump rope", "انفجار": "explosion", "ضربه": "impact hit",
    "شکستن": "breaking", "شیشه": "glass", "فلز": "metal", "چوب": "wood", "کاغذ": "paper", "پول": "coins", "سکه": "coins", "صندوق": "cash register", "موتور": "engine", "بوق": "car horn", "ترافیک": "traffic", "قطار": "train",
    "هواپیما": "airplane", "ساعت": "clock ticking", "دوربین": "camera shutter", "جاروبرقی": "vacuum cleaner", "سرخ کردن": "sizzling frying", "جوشیدن": "boiling", "قهوه": "coffee machine", "چای": "pouring tea",
    "ریختن": "pouring", "باز شدن": "opening", "بسته شدن": "closing", "افتادن": "falling", "چرخیدن": "spinning", "حرکت": "moving", "وزیدن": "blowing", "پمپ": "pump running",
    "اره": "saw", "اره برقی": "power saw", "دریل": "power drill", "چکش": "hammering", "نجاری": "carpentry workshop", "جوشکاری": "welding", "خیاطی": "sewing machine", "چرخ خیاطی": "sewing machine", "قیچی": "scissors",
}
#: واژه‌هایی که چیزی به مدلِ صدا نمی‌گویند
_EMPTY = frozenset("و یا با بی از به در را که این آن یک برای روی توی تو داخل کنار مثل مانند خیلی کمی صدا صدای آهنگ موسیقی موزیک موزیکی آهنگی افکت جلوه صوتی مناسب باشد باشه است هست حس حال هوا حالت نوع یه لطفا "
                   "می خواهم میخواهم بساز کلیپ ویدیو ویدئو فیلم پست استوری ریلز ثانیه دقیقه کوتاه های ها تر ترین هم اما ولی همراه دارد داشته شدن کردن کار خود ما".split())
_ENDS = ("های", "ها", "هایی", "ی", "ای", "ه", "ش", "ات", "ان")
_LONGEST = max(k.count(" ") for k in WORDS) + 1


def _plain(text: str) -> list[str]:
    """متن ⇐ واژه‌ها، بی کسره و نیم‌فاصله و با «ی» و «ک» ِ فارسی."""
    text = re.sub(r"[\u064b-\u0655\u0670\u0640]", "", text or "").replace("ي", "ی").replace("ك", "ک").replace("أ", "ا").replace("ئ", "ی").replace("هٔ", "ه").replace("\u200c", " ")
    return re.findall(r"[آ-ی]+|[A-Za-z][A-Za-z'-]*|\d+", text)


def _look(word: str) -> str:
    """انگلیسیِ یک واژه یا ترکیب، با و بی پسوند؛ نبود ⇒ خالی."""
    if word in WORDS:
        return WORDS[word]
    for end in _ENDS:
        if len(word) - len(end) >= 3 and word.endswith(end) and word[: -len(end)] in WORDS:
            return WORDS[word[: -len(end)]]
    return ""


def known(text: str) -> tuple[str, bool]:
    """(واژه‌های انگلیسیِ توضیح با کاما، آیا همهٔ واژه‌های معنی‌دار شناخته شد). هیچ واژه‌ای شناخته نشد ⇒ ("", False)."""
    words, said, missed, i = _plain(text), [], 0, 0
    while i < len(words):
        for n in range(min(_LONGEST, len(words) - i), 0, -1):
            piece = " ".join(words[i:i + n])
            if n == 1 and (piece in _EMPTY or piece.isdigit()):
                break
            english = piece if n == 1 and re.match(r"[A-Za-z]", piece) else _look(piece)
            if english:
                said.append(english)
                break
        else:
            missed, n = missed + 1, 1
        i += n
    parts = list(dict.fromkeys(p.strip() for s in said for p in s.split(",")))
    return ", ".join(parts), bool(parts) and not missed
