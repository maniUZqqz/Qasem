"""تبدیلِ «این ترند است» به «این را دربارهٔ این محصول بساز»: ربطِ ترند به فروشگاه (`relevance`)،
گروه‌بندی (`detect_groups`)، رتبه‌بندی با مدل (`rank_with_llm`، `rank_for_store`) و ساختنِ پرامپتِ
ایده (`build_idea_prompt`).

Turning "this is trending" into "make this, about this product". §6.2

The hard part is not fetching trends. It is that **most trends have nothing to
do with most shops**, and a page that pairs every trend with every product
produces a wall of nonsense a shop stops reading by the third visit.

So the rule here: an idea is kept only if the model can say *why this trend has
anything to do with this shop*, in a sentence a person would accept. `why` is
not decoration — `suggest` drops any idea whose reason is empty or generic,
because a suggestion nobody can justify is noise wearing the costume of insight.

The second rule, from the same place: **the trend is never allowed to become the
product.** A shoe shop riding a football trend is selling shoes with football in
the background; the video is not about football. That is written into the prompt
because it is the failure mode of every trend-jacking tool.
"""
from __future__ import annotations

import logging
import re
from functools import lru_cache

from django.utils import timezone

from services.research import trends as source

from .trend_models import Trend, TrendIdea
from .trend_text import contains_phrase, stem_sequence, stems

logger = logging.getLogger(__name__)

#: Fewer, better. A shop reads three ideas and acts on one; it reads twenty and
#: acts on none.
MAX_IDEAS = 6

#: مدل چند ترند و چند کالا می‌بیند. همهٔ ترندهای همهٔ کشورها با همهٔ خبرهایشان ۳۴ هزار نویسه می‌شد و در پنجرهٔ مدل جا نمی‌گرفت؛
#: نتیجه‌اش ایدهٔ «پالتوی زمستانی» برای چغر بود
SEEN_TRENDS, SEEN_PRODUCTS = 12, 10
#: کمتر از این ایده از ترندها درآمد ⇒ از خبرِ حوزهٔ خودِ فروشگاه هم ساخته می‌شود
ENOUGH = 3

#: `Trend.source` ِ خبرِ واقعیِ حوزهٔ یک فروشگاه؛ فقط زیرِ ایدهٔ خودش دیده می‌شود، نه در فهرستِ ترندهای همه
FIELD_NEWS = "field_news"

#: A reason shorter than this is not a reason.
MIN_REASON = 15

#: Answers that are technically sentences and say nothing. Rejected explicitly
#: because a weak model reaches for them when it has no real connection to make.
EMPTY_REASONS = (
    "این ترند محبوب است",
    "مردم به این موضوع علاقه دارند",
    "ترند روز است",
    "می‌تواند بازدید بیاورد",
)


def refresh(regions: list[str] | None = None, limit: int = 20) -> dict:
    """Fetch today's trends and store the ones we have not seen today.

    Sightings are per day, not per fetch: a trend that is still trending this
    afternoon is the same trend as this morning, and a row per refresh would
    turn one story into fourteen.
    """
    payload = source.fetch(regions, limit=limit)
    today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)

    stored = 0
    for row in payload["trends"]:
        trend, created = Trend.objects.get_or_create(
            title=row["title"][:200],
            region=row["region"],
            seen_at=today,
            defaults={
                "traffic": row["traffic"][:40],
                "context": row["context"],
                "image": row["image"][:200] if row["image"] else "",
                "source": row["source"],
            },
        )
        if not created and (trend.context != row["context"] or trend.traffic != row["traffic"][:40]):
            # Same story later in the day: newer headlines and traffic win.
            trend.context = row["context"]
            trend.traffic = row["traffic"][:40]
            trend.save(update_fields=["context", "traffic", "updated_at"])
        stored += int(created)

    return {
        "fetched": len(payload["trends"]),
        "new": stored,
        "problems": payload["problems"],
        "sources": source.available(),
    }


def current(regions: list[str] | None = None, limit: int = 40) -> list[Trend]:
    """Trends that are still current. Stale ones are simply not returned."""
    rows = Trend.objects.filter(
        seen_at__gte=timezone.now() - source.FRESH_FOR,
    ).exclude(source=FIELD_NEWS)
    if regions:
        rows = rows.filter(region__in=source.expand_regions(regions))
    return list(rows[:limit])


# ------------------------------------------------------------ relevance

#: Category words across the languages the trend feeds arrive in (fa/en/fr/de/tr).
#: A French trend about «mode» says nothing to a Persian keyword match unless
#: we know «mode» is «پوشاک». Small on purpose: a wrong mapping is worse than
#: none, and the model (when reachable) does the rest.
LEXICON = {
    "پوشاک و مد": [
        "پوشاک", "لباس", "مد", "فشن", "مانتو", "کفش", "کیف", "شلوار", "پیراهن", "کت", "روسری",
        "fashion", "clothing", "clothes", "dress", "shoes", "sneakers", "outfit",
        "mode", "vetements", "robe", "chaussures", "kleidung", "schuhe", "giyim", "moda",
        "ayakkabi", "elbise", "zara", "nike", "adidas",
    ],
    "قهوه و کافه": [
        "قهوه", "کافه", "اسپرسو", "لاته", "coffee", "cafe", "espresso", "kaffee", "kahve",
        "latte", "barista", "starbucks",
    ],
    "آرایشی و بهداشتی": [
        "آرایش", "آرایشی", "بهداشتی", "پوست", "عطر", "ادکلن", "رژ", "makeup", "beauty",
        "skincare", "cosmetics", "perfume", "parfum", "maquillage", "kosmetik", "parfum",
        "guzellik", "sephora",
    ],
    "موبایل و دیجیتال": [
        "موبایل", "گوشی", "لپتاپ", "هدفون", "کالای دیجیتال", "لوازم دیجیتال", "محصولات دیجیتال",
        "آیفون", "سامسونگ", "شیائومی",
        "iphone", "samsung", "apple", "phone", "smartphone", "laptop", "headphones", "airpods",
        "pixel", "xiaomi", "handy", "telephone", "telefon", "ios", "android",
    ],
    "خوراکی": [
        "غذا", "خوراکی", "شیرینی", "کیک", "شکلات", "آجیل", "زعفران", "food", "recipe",
        "chocolate", "cake", "pastry", "restaurant", "nourriture", "recette", "essen",
        "yemek", "tarif",
    ],
    # «ورزش» شد «ورزش و تناسب اندام»: مربی‌گری، برنامهٔ تمرین/رژیم، باشگاه… (فروشگاهی مثل چغر که به مربیان می‌فروشد
    # فقط با «ورزش» هیچ ترندِ تناسب اندامی را نمی‌شناخت). مطابقت بر پایهٔ ریشهٔ واژه است، پس «ورزشی/ورزشکاران/مربیان» هم می‌گیرد.
    "ورزش و تناسب اندام": [
        "ورزش", "ورزشکار", "بدنسازی", "باشگاه بدنسازی", "باشگاه ورزشی", "باشگاه تناسب اندام", "تناسب اندام",
        "تمرین", "مربی", "مربیگری", "مربی گری", "کوچ", "رژیم غذایی", "رژیم لاغری", "رژیم کتو", "رژیم کتوژنیک",
        "رژیم کم کالری", "تغذیه", "کاهش وزن", "کم کردن وزن", "لاغری", "چاقی", "عضله", "عضله سازی", "پروتئین",
        "مکمل ورزشی", "مکمل بدنسازی", "یوگا", "پیلاتس", "دویدن", "کاردیو", "برنامه تمرینی", "برنامه غذایی",
        "برنامه ورزشی",
        "sport", "sports", "fitness", "gym", "workout", "exercise", "training", "trainer", "coach", "coaching",
        "diet", "nutrition", "weight loss", "bodybuilding", "muscle", "protein", "yoga", "pilates", "cardio",
        "running", "marathon", "crossfit",
        "musculation", "entraineur", "entrainement", "regime alimentaire", "perte de poids",
        "abnehmen", "ernahrung", "fitnessstudio", "krafttraining", "spor", "antrenman", "antrenor",
        "diyet", "beslenme", "zayiflama",
    ],
    # ترندهای ورزشیِ روز (بازی، لیگ، بازیکن) ربطی به «تمرین و تناسب اندام» ندارند؛ فقط وقتی دسته می‌شوند که خودِ
    # فروشگاه از فوتبال/لیگ/… حرف بزند (کفشِ فوتبال، پوشاکِ تیمی، …). «باشگاه» و «رژیم» تنها هم نیستند: در خبرِ ایران
    # «باشگاهِ پرسپولیس» و «رژیمِ صهیونیستی» است، نه بدنسازی و غذا.
    "ورزش‌های تیمی و رویدادها": [
        "فوتبال", "والیبال", "بسکتبال", "لیگ", "جام جهانی", "المپیک", "باشگاه فوتبال",
        "football", "soccer", "basketball", "volleyball", "league", "olympics",
        "fussball", "futbol", "ligue", "bundesliga",
    ],
    "نرم‌افزار و ابزار": [
        "نرم افزار", "اپلیکیشن", "اپ", "ابزار", "پلتفرم", "هوش مصنوعی", "اتوماسیون",
        "داشبورد", "ربات", "چت بات", "استارتاپ", "خدمات دیجیتال", "دیجیتال مارکتینگ",
        "app", "apps", "application", "software", "tool", "tools", "platform", "artificial intelligence",
        "chatgpt", "openai", "saas", "automation", "dashboard", "startup", "chatbot", "logiciel",
        "plateforme", "yazilim", "uygulama", "yapay zeka", "kunstliche intelligenz",
    ],
    "کشاورزی و آبیاری": [
        "کشاورزی", "کشاورز", "آبیاری", "آبپاش", "قطره ای", "مزرعه", "باغداری", "باغدار", "گلخانه", "گندم", "ذرت", "خشکسالی", "بارندگی", "چاه آب",
        "آب کشاورزی", "کود", "بذر", "آفات", "برداشت محصول",
        "agriculture", "farm", "farmer", "farmers", "farming", "irrigation", "sprinkler", "drought", "harvest", "crops", "greenhouse",
        "agriculteur", "agriculteurs", "secheresse", "landwirtschaft", "bauern", "durre", "tarim", "ciftci", "sulama", "kuraklik",
    ],
    "خانه و دکور": [
        "خانه", "دکور", "مبل", "آشپزخانه", "home", "decor", "furniture", "kitchen", "maison",
        "cuisine", "mobel", "kuche", "mobilya", "ikea",
    ],
    "کودک و اسباب‌بازی": [
        "کودک", "بچه", "اسباب", "نوزاد", "kids", "baby", "toy", "toys", "enfant", "jouet",
        "kinder", "spielzeug", "oyuncak", "bebek", "lego",
    ],
    "طلا و زیورآلات": [
        "طلا", "جواهر", "زیورآلات", "گردنبند", "انگشتر", "ساعت", "gold", "jewelry",
        "jewellery", "watch", "bijoux", "montre", "schmuck", "uhr", "altin", "taki",
    ],
}


#: Words that sit in half of all product names and say nothing about the shop. Without
#: this, matching on word FORMS (below) would let «فقط ...» in any headline count as
#: a shared word with a product called «... فقط ورزشی».
GENERIC_WORDS = {
    "فقط", "بدون", "عادی", "هزینه", "تکی", "دستی", "ساز", "سازی", "بسته", "برنامه",
    "خدمات", "دیگر", "نوع", "کار", "دستگاه",
    # صفت و واژه‌ای که نیمی از نامِ قطعه‌ها دارد و در هر خبری هم هست («تمام» جی‌کی رولینگ را به آبپاشِ «تمام دور» وصل می‌کرد؛ «پلی» = پلی‌آف)
    "تمام", "سریع", "ماده", "دور", "ضربه", "پلی", "دوطرفه", "مساوی", "کامل", "بزرگ", "کوچک", "جدید", "میانی", "انتهایی",
    "male", "female", "quick", "fast", "double", "single", "full",
}

#: واژهٔ روزمرهٔ انگلیسی که در نامِ کالا هست و در هر تیتری هم هست: «Ball Valve» و «TOP» آبپاشِ اباوان را به مسابقهٔ کریکت («Ball by Ball … top billing»)
#: وصل کرده بود و کارت می‌گفت «مرتبط با فروشگاهِ شما» (۱۴۰۵/۱۰/۰۵). واژهٔ دسته‌ها (LEXICON) از این صافی نمی‌گذرد.
COMMON_LATIN = frozenset("""
top one two three ball line lines mini max maxi pro plus set kit box air sun star smart super power light lite black white red blue green gold silver gray grey
brown pink orange best big small large medium long short high low style type size color colour gear drive water hot cold ice fire city king queen prince royal
classic modern premium basic standard special limited edition series class level point part parts piece body head hand foot arm eye face heart life live love
day night time year week home house work office shop store sale free open close start stop first last next back front side left right center middle inner outer
end upper lower cap ring lock key pin tab pad cup pot pan bag case cover band belt strap wheel motor engine speed flow jet spray joint elbow tee cross
people world game play player team club cup win master expert original simple easy hard soft strong flat round square deep wide thin
""".split())
_WEB_ADDRESS = re.compile(r"\S+\.(?:com|net|org|info|io|app|shop|ir|de|fr|uk|tr|ae|co)\b\S*", re.IGNORECASE)


def _fold(text: str) -> str:
    """normalize + strip Latin accents (café → cafe) for cross-language matching."""
    import unicodedata

    from services.research.product_match import normalize

    text = normalize(text)
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)
    )


@lru_cache(maxsize=4096)
def _member_stems(member: str) -> tuple:
    """Stem sets of a (possibly multi-word) lexicon member: «کاهش وزن» → 2 sets."""
    return tuple(stems(token) for token in _fold(member).split())


def detect_groups(folded_text: str) -> list[str]:
    """Which lexicon groups a shop's text falls into — by word FORM, not whole
    token, so «مربیان ورزشی» is «ورزش و تناسب اندام» and several groups can apply."""
    sequence = stem_sequence(folded_text)
    return [
        group for group, members in LEXICON.items()
        if any(contains_phrase(sequence, _member_stems(m)) for m in members)
    ]


def store_vocabulary(store, products=None, groups: list[str] | None = None) -> dict:
    """Words that describe this shop: its products, tags, brand, category, and
    the lexicon groups those words fall into.

    ``groups`` is the owner's own choice of categories (the chips on the trends
    page). ``None`` = detect them from the shop's text; the detected list is
    always returned as ``detected_groups`` so the page can offer «تشخیصِ خودکار».
    """
    from apps.products.models import Product
    from services.research.product_match import STOPWORDS

    products = products if products is not None else list(
        Product.objects.filter(store=store).select_related("category")[:60]
    )
    words: dict[str, str] = {}  # word -> where it came from (product name / group)
    texts = [store.business_type or ""]
    for product in products:
        parts = [product.name, product.brand or ""]
        parts += [str(t) for t in (product.tags or []) if isinstance(t, (str, int))]
        if getattr(product, "category", None) is not None:
            parts.append(product.category.name)
        texts += parts
        for part in parts:
            for token in _fold(part).split():
                if (len(token) > 2 and token not in STOPWORDS and token not in GENERIC_WORDS and token not in COMMON_LATIN
                        and not token.isdigit()):
                    words.setdefault(token, product.name)
    folded_texts = " ".join(_fold(t) for t in texts)
    detected = detect_groups(folded_texts)
    chosen = detected if groups is None else [g for g in LEXICON if g in set(groups)]
    for group in chosen:
        for member in LEXICON[group]:
            words.setdefault(_fold(member), f"گروهِ «{group}»")
    return {"words": words, "groups": chosen, "detected_groups": detected}


def vocabulary_for_store(store, products=None) -> dict:
    """:func:`store_vocabulary` with the owner's saved category choice applied."""
    from .trend_models import StoreTrendGroups

    saved = StoreTrendGroups.objects.filter(store=store).values_list("groups", flat=True).first()
    return store_vocabulary(store, products, groups=saved if saved is not None else None)


def _compiled(vocabulary: dict):
    """(single-word index, multi-word phrases) of a vocabulary, built once and kept
    on the dict: a page ranks 200 trends against ~600 words."""
    compiled = vocabulary.get("_compiled")
    if compiled is None:
        index: dict[str, set[str]] = {}
        phrases: list[tuple[str, tuple]] = []
        for word in vocabulary["words"]:
            tokens = _fold(word).split()
            if len(tokens) == 1:
                for stem in stems(tokens[0]):
                    index.setdefault(stem, set()).add(word)
            elif tokens:
                phrases.append((word, tuple(stems(t) for t in tokens)))
        compiled = vocabulary["_compiled"] = (index, phrases)
    return compiled


def _matches(text: str, vocabulary: dict) -> dict[str, str]:
    """``{shop word: the word in the text it matched}`` — one entry per shop word.

    A text word counts once even if it matches several shop words of the same
    family («ورزشی» is both «ورزش» and «ورزشی»): the exact one is kept.
    """
    index, phrases = _compiled(vocabulary)
    folded = _fold(_WEB_ADDRESS.sub(" ", text or ""))      # «h-rorevion-pro-app.com» واژهٔ «app» نیست
    tokens = folded.split()
    sequence = [stems(t) for t in tokens]
    found: dict[str, str] = {}
    for token, stem_set in zip(tokens, sequence):
        best = None
        for stem in stem_set:
            for word in index.get(stem, ()):
                if best is None or word == token or (best != token and len(word) > len(best)):
                    best = word
        if best is not None:
            found.setdefault(best, token)
    for word, phrase in phrases:
        if contains_phrase(sequence, list(phrase)):
            found.setdefault(word, word)
    return found


def relevance(trend, vocabulary: dict) -> dict:
    """Keyword relevance of one trend to the shop: label, score, reason."""
    words = vocabulary["words"]
    title_hits = _matches(trend.title, vocabulary)
    news_hits: dict[str, str] = {}
    for item in trend.news:
        for word, token in _matches(item.get("title", ""), vocabulary).items():
            news_hits.setdefault(word, token)
    in_title = sorted(title_hits)
    in_news = sorted(w for w in news_hits if w not in title_hits)
    score = 2 * len(in_title) + len(in_news)
    if score >= 2:
        label, key = "مرتبط با فروشگاهِ شما", "high"
    elif score == 1:
        label, key = "شاید مرتبط", "maybe"
    else:
        label, key = "نامرتبط", "none"
    hits = in_title + in_news
    seen_as = {**news_hits, **title_hits}

    def shown(word: str) -> str:
        """نمایشِ یک واژه با شکلی که در متن دیده شده و (اگر هست) مبدأ؛ مثلاً «ورزش (ورزشکاران)»."""
        token = seen_as.get(word, word)
        origin = words.get(word, "")
        body = f"«{token}»" if token == word else f"«{token}» ≈ «{word}»"
        return f"{body} ({origin})" if origin else body

    reason = (
        "واژه‌های مشترک: " + "، ".join(shown(w) for w in hits[:4])
        if hits else "واژه‌ی مشترکی با محصولات و دسته‌ی فروشگاه ندارد."
    )
    return {"key": key, "label": label, "score": score, "reason": reason, "words": hits[:6],
            "method": "keywords"}


RELEVANCE_JOB_KIND = "trend_relevance"


def stored_llm_relevance(store) -> dict:
    """The last model ranking for this store: ``{trend_id: {...}}``."""
    from apps.jobs.models import Job

    job = (
        Job.objects.filter(store=store, type=Job.Type.MARKET_ANALYSIS, context__kind=RELEVANCE_JOB_KIND)
        .order_by("-created_at").first()
    )
    if job is None:
        return {}
    return {int(k): v for k, v in ((job.result or {}).get("by_trend") or {}).items()}


RELEVANCE_SYSTEM = (
    "You judge whether current search trends are relevant to one specific shop's "
    "products for marketing content. Answer with one JSON object only. Most trends "
    "are NOT relevant to most shops; say so."
)


def rank_with_llm(store, trends, *, job=None) -> dict:
    """Ask the model (only if reachable) how relevant each trend is. Stored."""
    import json

    from apps.jobs.models import Job
    from apps.products.models import Product

    from . import research_llm

    products = list(Product.objects.filter(store=store)[:25])
    payload = [
        {"id": t.pk, "title": t.title, "where": t.region_title,
         "news": [n.get("title", "") for n in t.news[:2]]}
        for t in trends[:30]
    ]
    prompt = (
        f"Shop: {json.dumps({'name': store.name, 'business_type': store.business_type}, ensure_ascii=False)}\n"
        f"Products: {json.dumps([p.name for p in products], ensure_ascii=False)}\n"
        f"Trends: {json.dumps(payload, ensure_ascii=False)}\n\n"
        "For each trend give relevance 0 (none), 1 (weak, content angle only) or 2 "
        "(clear link to these products) and a short Persian reason naming the link.\n"
        'Answer exactly: {"ranking": [{"id": 1, "relevance": 0, "reason": "..."}]}'
    )
    parsed = research_llm.ask_json(
        store, prompt_id="trend_relevance", prompt=prompt, system=RELEVANCE_SYSTEM, job=job,
        validate=lambda p: (isinstance((p or {}).get("ranking"), list), ["ranking باید فهرست باشد"]),
    )
    valid = {t.pk for t in trends}
    by_trend = {}
    for row in parsed.get("ranking") or []:
        try:
            tid = int(row.get("id"))
            level = max(0, min(2, int(row.get("relevance", 0))))
        except (TypeError, ValueError):
            continue
        if tid in valid:
            by_trend[str(tid)] = {"relevance": level, "reason": str(row.get("reason", ""))[:300]}
    record = Job.objects.create(
        store=store, type=Job.Type.MARKET_ANALYSIS, context={"kind": RELEVANCE_JOB_KIND},
    )
    record.mark_completed({"kind": RELEVANCE_JOB_KIND, "by_trend": by_trend,
                           "at": timezone.now().isoformat()})
    return {int(k): v for k, v in by_trend.items()}


def rank_for_store(store, regions=None) -> dict:
    """«رتبه‌بندی با مدل»: ترندهای فعلی (اول آن‌ها که واژهٔ مشترک با فروشگاه دارند) ⇒ rank_with_llm. LLMUnavailable می‌افتد اگر مدل نیست."""
    trends = current(regions, limit=200)
    if not trends:
        return {"ranked": 0, "note": "ترندِ تازه‌ای نیست."}
    vocabulary = vocabulary_for_store(store)
    trends.sort(key=lambda t: -relevance(t, vocabulary)["score"])          # the model sees the keyword-relevant ones first, then the rest
    return {"ranked": len(rank_with_llm(store, trends[:30]))}


def deferred_rank(store, *, regions=None, _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): همان رتبه‌بندی با هوش مصنوعیِ واقعی؛ نتیجه در Job ِ «trend_relevance» می‌ماند و صفحه دوباره می‌خواند."""
    return rank_for_store(store, regions)


def deferred_suggest(store, *, regions=None, trend_ids=None, _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): همان suggest با مدلِ واقعی (strict ⇒ بدونِ قالبِ ساده)؛ ایده‌ها در TrendIdea ذخیره می‌شوند."""
    res = suggest(store, regions=regions, trend_ids=trend_ids, strict=True)
    return {"count": len(res["ideas"]), "dropped": res["dropped"], "note": res["note"]}


def heuristic_idea(store, trend, vocabulary: dict, products) -> TrendIdea | None:
    """A plain template idea when no model is reachable — only for a trend that
    shares real words with the shop, and labelled as a template."""
    rel = relevance(trend, vocabulary)
    if rel["key"] == "none":
        return None
    words = vocabulary["words"]
    named = {words[w] for w in rel["words"] if not words[w].startswith("گروهِ")}
    product = next((p for p in products if p.name in named), None) or (products[0] if products else None)
    if product is None:
        return None
    headline = trend.news[0]["title"] if trend.news else ""
    return TrendIdea(
        store=store, trend=trend, product=product, kind=TrendIdea.Kind.POST,
        idea=(
            f"[قالبِ ساده — بدونِ هوش مصنوعی] یک پست/استوری درباره‌ی «{product.name}» که "
            f"با موضوعِ داغِ «{trend.title}» ({trend.region_title}) شروع شود"
            + (f"؛ خبرِ پشتِ این ترند: «{headline[:120]}»" if headline else "")
            + ". موضوعِ اصلی همچنان محصولِ شماست، ترند فقط زمینه است."
        ),
        why=f"این ترند با فروشگاهِ شما واژه‌ی مشترک دارد — {rel['reason']}",
        hook=f"همه درباره‌ی «{trend.title[:40]}» حرف می‌زنند؛ این هم «{product.name[:40]}»",
    )


def shortlist(store, trends: list, products: list) -> list:
    """ترندهایی که ارزشِ پرسیدن از مدل را دارند: اول آن‌ها که به فروشگاه ربط دارند (واژه یا رتبهٔ مدل)، بعد ترندِ ایران، بعد تازه‌ترها؛ حداکثر `SEEN_TRENDS`."""
    vocabulary, ranked = vocabulary_for_store(store, products), stored_llm_relevance(store)

    def key(t):
        """کلیدِ مرتب‌سازی؛ کوچک‌تر = جلوتر."""
        level = max(min(2, relevance(t, vocabulary)["score"]), (ranked.get(t.pk) or {}).get("relevance") or 0)
        return -level, t.region != "IR", -t.seen_at.timestamp()

    return sorted(trends, key=key)[:SEEN_TRENDS]


def field_of(store) -> str:
    """نامِ فارسیِ حوزهٔ خبریِ فروشگاه («ورزش»، «کشاورزی و آب») از معرفیِ خودش؛ ناشناخته ⇒ ''.

    «فناوری» فقط وقتی حوزه است که حوزهٔ دیگری پیدا نشود: نرم‌افزارِ مربی‌ها با فناوری ساخته شده، ولی مخاطبش دنبالِ خبرِ ورزش است نه خبرِ دانشگاه و هوش مصنوعی."""
    from services.research import news

    about = f"{store.business_type or ''} {store.description or ''}".strip()
    keys = news.topics_of(about) if about else []
    if len(keys) > 1 and keys[0] == "tech":
        keys = keys[1:]
    return news.TOPICS[keys[0]][0] if keys else ""


def _trend_of(row: dict) -> Trend:
    """خبرِ واقعی به شکلِ یک ردیفِ `Trend` (منبعِ `FIELD_NEWS`) تا ایده به آن وصل بماند. ورودی: ردیفِ خبر؛ خروجی: Trend."""
    from services.research import news

    today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    trend, _ = Trend.objects.get_or_create(
        title=news.headline(row)[:200], region="IR", seen_at=today,
        defaults={"source": FIELD_NEWS, "context": [{"title": row["title"], "url": row.get("url", ""), "source": news.credit(row)}]},
    )
    return trend


def news_ideas(store, products: list, field: str, count: int, *, make=None) -> list:
    """ایده از خبرهای واقعیِ همین روزهای حوزهٔ خودِ فروشگاه (ذخیره‌نشده).

    چرا: ترندِ جست‌وجوی کشور بیشترِ روزها ربطی به یک کسب‌وکار ندارد (قیمتِ دلار، یک نویسنده) و دکمهٔ «ایده بده» دستِ خالی برمی‌گشت.
    نوشتنش با همان ایده‌سازِ صفحهٔ «ایده‌ها»ست (`ideabank.generator.generate`): خبرِ واقعی، سنجشِ ادعا، و سه نکتهٔ به‌دردبخور؛ پرامپتِ جدا کالا را زورکی
    به خبر می‌چسباند («مرغ به اندازه کافی هست» ⇐ لوله).
    ورودی: فروشگاه، کالاها، حوزه، تعداد، سازنده (برای آزمون). خطا: LLMUnavailable وقتی مدل در دسترس نیست (view آن را در صف می‌گذارد)."""
    from apps.ideabank import fill, generator

    from . import research_llm

    try:
        result = (make or generator.generate)(store, topic=f"خبرِ روزِ {field}", count=count)
    except generator.IdeaPoolExhausted:
        return []
    if not result["ai"].get("ok") and result["ai"].get("parkable"):
        raise research_llm.LLMUnavailable(result["ai"].get("reason") or "", parkable=True)
    kinds = {"story": TrendIdea.Kind.STORY, "post": TrendIdea.Kind.POST, "carousel": TrendIdea.Kind.POST, "caption": TrendIdea.Kind.CAPTION}
    out = []
    for idea in result["ideas"]:
        if not idea.get("news"):
            continue                                       # فرمولِ آمادهٔ بی‌خبر جایش صفحهٔ «ایده‌ها»ست
        text = f"{idea['title']}\n{idea['logline']}"
        product = _closest(products, text)
        ctx = fill.context(store, product)                 # ایده‌سازِ اصلی «{محصول}» را خام نگه می‌دارد؛ اینجا متن همان‌طور ذخیره می‌شود
        out.append(TrendIdea(
            store=store, trend=_trend_of(idea["news"]), product=product, kind=kinds.get(str(idea.get("format")), TrendIdea.Kind.VIDEO),
            idea=fill.fill_text(text, ctx)[:2000], hook=fill.fill_text(idea.get("hook"), ctx)[:300],
            why=f"خبرِ واقعیِ حوزهٔ خودِ شماست ({field}) و مخاطبِ شما همین روزها دنبالش می‌کند؛ نکته‌هایش هم به کارِ خودِ او می‌آید.",
        ))
    return [i for i in out if "•" in i.idea] or out        # ایده‌ای که فقط می‌پرسد «چطور؟» و جوابی ندارد فقط وقتی می‌آید که بهتری نباشد


def _closest(products: list, text: str):
    """کالایی که بیشترین واژهٔ مشترک را با متنِ ایده دارد (برای دکمهٔ «بساز»)؛ هیچ ⇒ اولین کالا."""
    said = set(_fold(text).split())
    return max(products, key=lambda p: len(said & (set(_fold(f"{p.name} {p.description or ''}"[:400]).split()) - GENERIC_WORDS)), default=None)


IDEA_SYSTEM = (
    "You connect current trends to a specific shop's products for short-form "
    "Persian marketing content. You answer with a single valid JSON object and "
    "nothing else. You never invent a product, a price, or a feature. When a "
    "trend has no honest connection to this shop, you leave it out."
)


def build_idea_prompt(store, products, trends) -> str:
    """متنِ درخواست برای مدل: از محصولات و ترندهای مرتبط، ایده‌های محتوا (JSON) بخواهد. کوتاه می‌ماند (`SEEN_*`) تا در پنجرهٔ مدل جا شود."""
    import json

    dumps = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    profile = getattr(store, "profile", None)

    def line(t) -> dict:
        """یک ترند برای پرامپت: شناسه، عنوان، و دو تیترِ پشتش."""
        return {"id": t.pk, "searched": t.title, "where": t.region_title, "headlines": [str(n.get("title", ""))[:110] for n in t.news[:2]]}

    return (
        "Suggest content this shop should make, based on what is happening now.\n\n"
        f"Shop:\n{dumps({'name': store.name, 'business_type': store.business_type, 'about': str(store.description or '')[:350], 'tone': getattr(profile, 'tone', ''), 'brand_voice': str(getattr(profile, 'brand_voice', '') or '')[:200]})}\n\n"
        f"Their products:\n{dumps([{'id': p.pk, 'name': p.name, 'description': (p.description or '')[:110]} for p in products[:SEEN_PRODUCTS]])}\n\n"
        f"What people search now, with the headlines behind it:\n{dumps([line(t) for t in trends])}\n\n"
        "Rules:\n"
        f"- At most {MAX_IDEAS} ideas. Fewer is better than forced.\n"
        "- `trend_id` is the `id` of ONE row of the list above and `product_id` the `id` of ONE product above. Never use another number.\n"
        "- Only pair a search with a product when there is a real connection. Most searches fit no shop; leaving one out is the normal case.\n"
        "- Say about the product only what its description says: no guarantee, no saving, no «دقیق», «باکیفیت» or «بهترین» of your own.\n"
        "- Skip politics, war, accidents, death and currency prices.\n"
        "- `idea`: 2 or 3 full Persian sentences: what is shown, what is said, what the viewer can do with it.\n"
        "- `why` must explain the connection specifically. \"این ترند محبوب است\" is not a reason and will be thrown away.\n"
        "- The trend is context, never the subject. A shoe shop riding a football trend is selling shoes with football in the background — the "
        "video is not about football.\n"
        "- `hook` is the first sentence of the content, in Persian, under 15 words.\n"
        "- `idea`, `hook` and `why` are written in Persian. English text is thrown away.\n\n"
        'Answer exactly: {"ideas": [{"trend_id": <id from the list>, "product_id": <id of a product>, '
        '"kind": "VIDEO|POST|STORY|CAPTION", "idea": "...", "hook": "...", "why": "..."}]}'
    )


def _usable(reason: str) -> bool:
    """True اگر «دلیل» مدل بلندتر از حدِ کمینه و فاقدِ عبارت‌های تهی باشد."""
    reason = (reason or "").strip()
    if len(reason) < MIN_REASON:
        return False
    return not any(empty in reason for empty in EMPTY_REASONS)


def _any_related(store, trends: list, products: list) -> bool:
    """آیا دستِ‌کم یکی از ترندها به این فروشگاه ربط دارد (واژهٔ مشترک در عنوان یا دو خبرش، یا رتبهٔ قبلیِ مدل)؟ یک واژه در یک خبر کافی نیست: «پلیس» با «پلتفرم» به چغر وصل می‌شد."""
    vocabulary, ranked = vocabulary_for_store(store, products), stored_llm_relevance(store)
    return any(relevance(t, vocabulary)["score"] >= 2 or (ranked.get(t.pk) or {}).get("relevance") for t in trends)


def unproved(text: str, product, extra: str = "") -> str:
    """اولین ادعای بی‌سندِ متن («تضمین»، «بهترین»، «دقیق»)، یا ''. همان فهرستِ پوستر (`content.poster_copy.CLAIMS`) در برابرِ دادهٔ خودِ کالا."""
    from apps.common.fatext import normalize
    from apps.content.poster_copy import CLAIMS, facts

    known = f"{facts(product) if product is not None else ''} {normalize(extra)}"
    said = normalize(text)
    return next((m.group(0) for rx in CLAIMS if (m := rx.search(said)) and not rx.search(known)), "")


def _answers(parsed, known: set) -> tuple[bool, list[str]]:
    """جوابِ مدل قابلِ استفاده است؟ فهرست باشد و اگر چیزی در آن هست، دستِ‌کم یک ردیف شناسهٔ واقعی داشته باشد (مدلِ گیج شناسهٔ مثال را پس می‌دهد)."""
    ideas = (parsed or {}).get("ideas") if isinstance(parsed, dict) else None
    if not isinstance(ideas, list):
        return False, ["ideas باید فهرست باشد"]
    if ideas and not any(isinstance(i, dict) and i.get("trend_id") in known for i in ideas):
        return False, [f"trend_id must be one of {sorted(known)[:20]}"]
    return True, []


def suggest(store, *, regions=None, job=None, trend_ids=None, strict: bool = False) -> dict:
    """Ideas for this shop, from the trends that are live right now.

    ``trend_ids`` narrows it to the trends the owner picked («ایده‌ی محتوا» on
    one card); then only that trend's open ideas are replaced. With no model
    reachable, a picked trend that shares words with the shop gets a labelled
    template idea instead of an error.

    ``strict`` (the queued run, compute.deferred): the model or nothing - no template idea; raises ``LLMUnavailable`` when no model is reachable.
    In the normal call the template result carries ``llm_down`` (+ ``llm_parkable``) so the view can queue the real run.
    """
    from apps.ai.models import AIRequest
    from apps.ai.services import recorded_json_call
    from apps.common.fatext import fa_digits
    from apps.ideabank import guard
    from apps.products.models import Product
    from services.ai.gateway import text_provider
    from services.ai.priority import RESEARCH
    from services.ai.router import TASK_RESEARCH, models_for

    products = list(Product.objects.filter(store=store, is_available=True)[:25])
    if trend_ids:
        trends = list(Trend.objects.filter(pk__in={int(t) for t in trend_ids}))
    else:
        trends = shortlist(store, current(regions, limit=200), products)
    field = "" if trend_ids or not products else field_of(store)
    if not trends and not field:
        return {
            "ideas": [],
            "note": "ترند تازه‌ای نداریم. دکمه‌ی «به‌روزرسانی» را بزنید.",
            "dropped": 0,
        }

    if not products:
        return {
            "ideas": [],
            "note": "اول چند محصول اضافه کنید تا بشود برایشان ایده داد.",
            "dropped": 0,
        }

    from . import research_llm

    llm_ok, llm_note = research_llm.status(store) if (trend_ids or strict) else (True, "")
    if not llm_ok and strict:
        raise research_llm.LLMUnavailable(llm_note, parkable=research_llm.outage(store))
    if not llm_ok and trend_ids:
        vocabulary = vocabulary_for_store(store, products)
        made = [i for i in (heuristic_idea(store, t, vocabulary, products) for t in trends) if i]
        TrendIdea.objects.filter(store=store, state=TrendIdea.State.OPEN, trend__in=trends).delete()
        TrendIdea.objects.bulk_create(made)
        return {
            "ideas": list(
                TrendIdea.objects.filter(store=store, state=TrendIdea.State.OPEN)
                .select_related("trend", "product")
            ),
            "dropped": len(trends) - len(made),
            "llm_down": True,
            "llm_parkable": research_llm.outage(store),
            "note": (
                "مدلِ زبانی الان در دسترس نیست؛ "
                + ("یک ایده‌ی سادهٔ قالبی ساخته شد." if made else
                   "این ترند واژه‌ی مشترکی با فروشگاهِ شما ندارد، پس ایده‌ای ساخته نشد.")
            ),
        }
    # هیچ ترندی به این فروشگاه نمی‌خورد و حوزه‌اش معلوم است ⇒ یک راست سراغِ خبرِ خودش؛ پرسیدن دربارهٔ «قیمتِ لیر» فقط وقت می‌گیرد
    asked = bool(trends) and not (field and not _any_related(store, trends, products))
    parsed = {"ideas": []}
    if asked:
        parsed, _ = recorded_json_call(
            job=job,
            store=store,
            task_type=AIRequest.TaskType.REASONING,
            prompt_id="trend_ideas",
            prompt_version="2",
            provider=text_provider(store, kind=RESEARCH),
            models=models_for(TASK_RESEARCH),
            prompt=build_idea_prompt(store, products, trends),
            system=IDEA_SYSTEM,
            validate=lambda parsed: _answers(parsed, {t.pk for t in trends}),
            validation_message="مدل فهرست ایده‌ها را برنگرداند",
        )

    by_trend = {t.pk: t for t in trends}
    by_product = {p.pk: p for p in products}
    kept, dropped = [], 0

    for row in (parsed.get("ideas") or [])[: MAX_IDEAS * 2]:
        trend = by_trend.get(row.get("trend_id"))
        idea_text = str(row.get("idea", "")).strip()
        why = str(row.get("why", "")).strip()

        # Three ways an idea is thrown away, and each is a real failure mode:
        # a trend the model invented, an empty idea, and a connection it could
        # not justify.
        if trend is None or not idea_text or not _usable(why):
            dropped += 1
            continue
        hook = str(row.get("hook", "")).strip()
        if not all(guard.is_persian(x) for x in (idea_text, why, hook or idea_text)):
            dropped += 1
            continue
        product = by_product.get(row.get("product_id"))
        if unproved(f"{idea_text} {hook}", product, trend.title):
            dropped += 1
            continue

        kind = str(row.get("kind", "VIDEO")).upper()
        if kind not in TrendIdea.Kind.values:
            kind = TrendIdea.Kind.VIDEO

        kept.append(TrendIdea(
            store=store,
            trend=trend,
            product=product,
            kind=kind,
            idea=idea_text[:2000],
            why=why[:1000],
            hook=hook[:300],
        ))
        if len(kept) >= MAX_IDEAS:
            break

    from_news = news_ideas(store, products, field, MAX_IDEAS - len(kept) if not kept else ENOUGH) if field and len(kept) < ENOUGH else []
    kept += from_news[: MAX_IDEAS - len(kept)]

    # Replace rather than accumulate: yesterday's open ideas are about trends
    # that have moved on, and a list that only grows is one nobody reads.
    open_ideas = TrendIdea.objects.filter(store=store, state=TrendIdea.State.OPEN)
    if trend_ids:
        open_ideas = open_ideas.filter(trend__in=trends)
    open_ideas.delete()
    TrendIdea.objects.bulk_create(kept)

    return {
        "ideas": list(
            TrendIdea.objects.filter(store=store, state=TrendIdea.State.OPEN)
            .select_related("trend", "product")
        ),
        "dropped": dropped,
        "note": (
            f"ترندها و خبرهای امروز ({fa_digits(len(trends))} مورد) ربطِ قابل‌دفاعی به محصولاتِ شما نداشتند، پس ایده‌ی زورکی نساختیم. "
            "برای ایدهٔ همیشگی «ایده‌های محتوا» را باز کنید."
            if not kept else "ترندهای جست‌وجوی امروز به کارِ شما نمی‌خورد؛ این ایده‌ها از خبرهای واقعیِ حوزهٔ خودتان است. پیش از انتشار منبعِ خبر را باز کنید."
            if len(from_news) == len(kept) else (
                f"{fa_digits(dropped)} پیشنهاد کنار گذاشته شد چون ربطش به فروشگاه شما روشن نبود." if dropped else ""
            )
        ),
    }
