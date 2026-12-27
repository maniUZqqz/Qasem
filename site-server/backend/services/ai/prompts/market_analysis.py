"""پرامپتِ تحلیلِ بازار/رقبا (فاز ۶): قاعدهٔ اصلی «هرگز داده‌ٔ رقیب نساز» — واقعیت‌ها فقط از ورودیِ
پژوهش می‌آیند. توابع: `build_market_prompt`، `validate_market`.

Versioned prompt for market/competitor analysis (Phase 6).

Core rule: never fabricate competitor data. Facts may come ONLY from the
research inputs the user provides; everything else must be category-level
reasoning clearly phrased as possibility, with a confidence grade.
"""
import json
import re

from services.research.web import SOURCE_LABELS

from .product_analysis import product_context

MARKET_PROMPT_ID = "market_analysis"
MARKET_PROMPT_VERSION = "6"

MARKET_SYSTEM = (
    "You are a senior market analyst for e-commerce businesses. "
    "You always answer with a single valid JSON object and nothing else. "
    "All JSON string values must be written in Persian (Farsi). JSON keys stay in English. "
    "You NEVER invent competitor names, prices, or statistics that were not provided."
)

REQUIRED_KEYS = [
    "observations",
    "competitors",
    "comparison",
    "competitor_positioning",
    "common_messaging",
    "content_patterns",
    "pricing_observations",
    "common_customer_concerns",
    "content_gaps",
    "differentiation_opportunities",
    "strategy_summary",
    "confidence",
]

LIST_KEYS = [
    "observations",
    "competitors",
    "comparison",
    "competitor_positioning",
    "common_messaging",
    "content_patterns",
    "pricing_observations",
    "common_customer_concerns",
    "content_gaps",
    "differentiation_opportunities",
]

# v3 additions may legitimately be empty when no real data exists; a missing
# key becomes [] instead of failing the whole (10-minute) analysis run.
DEFAULTABLE_LIST_KEYS = {"competitors", "comparison"}

COMPETITOR_FIELDS = [
    "name",
    "brand",
    "product",
    "price",
    "where_sells",
    "how_sells",
    "strengths",
    "weaknesses",
    "source",
]

CONFIDENCE_VALUES = {"LOW", "MEDIUM", "HIGH"}


#: Marketplaces are where a rival sells, never the rival itself.
_MARKETPLACES = {
    "torob": "ترب", "ترب": "ترب", "torob.com": "ترب",
    "basalam": "باسلام", "باسلام": "باسلام", "با سلام": "باسلام", "basalam.com": "باسلام",
    "digikala": "دیجی‌کالا", "دیجیکالا": "دیجی‌کالا", "دیجی کالا": "دیجی‌کالا",
    "digikala.com": "دیجی‌کالا",
}
_GUESS = re.compile(r"احتمال|شاید|ممکن|به نظر")
_POOR = re.compile(r"کیفیت[^،؛.]{0,24}(پایین|پائین|کمتر|بد|ضعیف|نازل)|بی\s*کیفیت")
_UNKNOWN = re.compile(r"(اطلاعات|جزئیات|جزییات|مشخصات)[^،؛.]{0,24}(محدود|ناقص|ناکافی|موجود نیست|ندار|کم )|(نامشخص|مشخص نیست)")


#: Half-Latin words the model really wrote («باسalam», «650,000 Toman»).
_WORDS = (
    (re.compile(r"باس\s?alam|basalam(?:\.com)?", re.IGNORECASE), "باسلام"),
    (re.compile(r"\btorob(?:\.com)?\b", re.IGNORECASE), "ترب"),
    (re.compile(r"\bdigikala(?:\.com)?\b", re.IGNORECASE), "دیجی‌کالا"),
    (re.compile(r"\btomans?\b", re.IGNORECASE), "تومان"),
)


def _persian(value):
    """نامِ بازارگاه و «تومان» را در هر متنِ جواب (تودرتو) به فارسی برمی‌گرداند."""
    if isinstance(value, str):
        for pattern, word in _WORDS:
            value = pattern.sub(word, value)
        return value
    if isinstance(value, list):
        return [_persian(item) for item in value]
    if isinstance(value, dict):
        return {key: _persian(item) for key, item in value.items()}
    return value


def _marketplace(name: str) -> str:
    """اگر `name` نامِ یک بازارگاه باشد نامِ فارسی‌اش، وگرنه رشتهٔ خالی."""
    return _MARKETPLACES.get(re.sub(r"[\u200c\s]+", " ", (name or "")).strip().lower(), "")


def honest_competitor(item: dict) -> dict:
    """یک رقیب را راست‌گو می‌کند: بازارگاه به «کجا می‌فروشد» می‌رود و حدسِ بی‌سند دربارهٔ کیفیتش برداشته می‌شود.

    A real answer named «Torob» as three different competitors and wrote
    «احتمالاً کیفیت پایین‌تر» about goods it knew only the title and price of. The
    owner may repeat that sentence in an advert, so a *guess* about a rival's
    quality is dropped, and «we know little about it» is not listed as a weakness.
    """
    place = _marketplace(item["name"])
    if place:
        item["where_sells"] = item["where_sells"] or place
        brand = "" if _marketplace(item["brand"]) else item["brand"]
        item["name"] = brand or f"فروشنده‌ای در {place}"
    item["weaknesses"] = [
        line for line in (str(value).strip() for value in item["weaknesses"])
        if line and not (_POOR.search(line) and _GUESS.search(line)) and not _UNKNOWN.search(line)
    ]
    return item


# Every token of prompt is prefill time, and prefill runs on the CPU for the
# layers that did not fit in VRAM. A pretty-printed dump of 20 results with
# full URLs was a large part of why market analysis hit the 10-minute timeout
# (beter.md v2 #3), so results are compacted to the fields the analysis
# actually cites.
MAX_WEB_ITEMS = 12
MAX_SNIPPET_CHARS = 140


def _domain(url: str) -> str:
    """دامنهٔ یک نشانی را برمی‌گرداند (بدونِ www.)؛ همان چیزی که رقیب با آن شناخته می‌شود؛ ورودی: url؛ خروجی: str.

    https://www.shop.ir/x/y?z=1 -> shop.ir (the part a competitor is known by)."""
    raw = (url or "").split("//")[-1].split("/")[0]
    return raw[4:] if raw.startswith("www.") else raw


def compact_web_items(items) -> list[dict]:
    """نتایجِ خامِ جست‌وجوی وب را به همان واقعیت‌هایی که مدل مجاز است نقل کند فشرده می‌کند (سقفِ تعداد و طول)؛ ورودی: items (فهرستِ dict)؛ خروجی: فهرستِ dict.

    Trim raw search results down to the facts the model may cite."""
    compacted = []
    for item in items[:MAX_WEB_ITEMS]:
        entry = {
            "source": SOURCE_LABELS.get(item.get("source", ""), item.get("source", "")),
            "title": (item.get("title") or "")[:120],
        }
        if item.get("match"):
            entry["match"] = item["match"]
        if item.get("price_toman") is not None:
            entry["price_toman"] = item["price_toman"]
        if item.get("seller"):
            entry["seller"] = str(item["seller"])[:60]
        site = _domain(item.get("url", ""))
        if site and item.get("source") not in SOURCE_LABELS:
            entry["site"] = site
        snippet = (item.get("snippet") or "").strip()
        if snippet:
            entry["snippet"] = snippet[:MAX_SNIPPET_CHARS]
        compacted.append(entry)
    return compacted


def _silent_sources(web_results) -> str:
    """یک خط برای مدل: کدام بازارگاه این بار جواب نداد (مدل «ترب: …» می‌نوشت، بی‌آن‌که ترب چیزی گفته باشد)."""
    names = [SOURCE_LABELS[row["source"]] for row in (web_results or {}).get("sources") or []
             if row.get("source") in SOURCE_LABELS and not row.get("ok")]
    if not names:
        return ""
    return (f"\nThese marketplaces did NOT answer this time: {'، '.join(names)}. "
            "Nothing is known from them: never name them as a source or a place of sale.")


def build_market_prompt(product, intelligence=None, research_inputs: str = "", web_results=None) -> str:
    """پرامپتِ تحلیلِ بازار را از محصول، هوشِ محصول، ورودیِ پژوهشِ کاربر و نتایجِ وب می‌سازد."""
    intelligence_part = ""
    if intelligence is not None:
        intelligence_part = (
            "\n\nExisting AI product intelligence:\n"
            + json.dumps(
                {
                    "summary": intelligence.summary,
                    "target_audience": intelligence.target_audience,
                    "selling_points": intelligence.selling_points,
                    "positioning": intelligence.positioning,
                },
                ensure_ascii=False,
                separators=(",", ":"),
            )
        )
    research_part = (
        f"\n\nExtra notes provided by the store owner:\n{research_inputs}"
        if research_inputs.strip()
        else ""
    )
    web_part = ""
    items = (web_results or {}).get("items") or []
    if items:
        web_part = (
            "\n\nREAL search results fetched automatically by code "
            f"(fetched at {web_results.get('fetched_at', '?')}; marketplace items have "
            "prices in Toman; match=same is the same kind of goods as ours, match=maybe only "
            "similar, match=different another product: never call a 'different' row a "
            "competitor or compare its price; 'web:*' items are general web results and may reveal "
            "competitor WEBSITES — these are OBSERVED FACTS you may cite):\n"
            + json.dumps(compact_web_items(items), ensure_ascii=False, separators=(",", ":"))
            + _silent_sources(web_results)
        )
    elif web_results is not None:
        web_part = "\n\nAutomated marketplace search returned no results (sources may be unavailable)."
    return (
        "Perform a market and competitor analysis for the following product.\n\n"
        f"{product_context(product)}"
        f"{intelligence_part}"
        f"{web_part}"
        f"{research_part}\n\n"
        "Produce a single JSON object with exactly these keys:\n"
        '{"observations": ["..."], '
        '"competitors": [{"name": "...", "brand": "...", "product": "...", "price": "...", '
        '"where_sells": "...", "how_sells": "...", "strengths": ["..."], '
        '"weaknesses": ["..."], "source": "..."}], '
        '"comparison": ["..."], '
        '"competitor_positioning": ["..."], '
        '"common_messaging": ["..."], "content_patterns": ["..."], '
        '"pricing_observations": ["..."], "common_customer_concerns": ["..."], '
        '"content_gaps": ["..."], "differentiation_opportunities": ["..."], '
        '"strategy_summary": "...", "confidence": "LOW|MEDIUM|HIGH"}\n\n'
        "Rules:\n"
        "- All values in Persian (Farsi); confidence stays exactly LOW, MEDIUM or HIGH.\n"
        "- observations = facts extracted ONLY from the marketplace search results above "
        "and/or the owner's notes (name the source, e.g. «دیجی‌کالا: …»). "
        "If neither provided any facts, return an empty list [] — do not invent any.\n"
        "- competitors = one entry PER REAL COMPETITOR found in the search results or the "
        "owner's notes: its name/brand, the competing product, its price (with source), "
        "WHERE it sells (marketplace, own website, Instagram…) and HOW it sells "
        "(positioning, discounts, bundles…), plus its strengths and weaknesses relative "
        "to our product. Only include what the data supports; unknown fields = \"\" and "
        "unsupported claims phrased as possibility. NO invented competitors — empty list "
        "if the data shows none.\n"
        "- Torob, Basalam and Digikala are marketplaces, not competitors: they go in "
        "where_sells. name = the seller, or the brand written in the title; if neither is "
        "given write «فروشنده‌ای در ترب» (or the marketplace it was on).\n"
        "- You saw only titles, prices and sales counters. Never say or guess that a "
        "competitor's quality is lower (or higher) than ours, and missing information is "
        "not a weakness: leave the list empty instead.\n"
        "- You have not seen the competitors' pages, pictures or videos: content_patterns and "
        "content_gaps describe this product category in general, phrased as possibility, and never "
        "judge a named competitor's pictures.\n"
        "- One competitor who sells several goods is ONE entry per product, and the seller's name is "
        "not the brand of the goods unless the title says so.\n"
        "- comparison = direct our-product-vs-competitors bullet points (price, features, "
        "quality signals, selling channels), each grounded in the data above or clearly "
        "phrased as possibility.\n"
        "- pricing_observations = only prices actually present in the search results or "
        "notes (in Toman, with the source); empty list otherwise.\n"
        "- If OUR price is NOT PUBLISHED (sold by inquiry), never guess it and never compare "
        "as if it were 0 or free: say that our price is given on inquiry.\n"
        "- All other sections may use general knowledge of this product category, but every "
        "unverified claim must be phrased as a possibility (e.g. \"احتمالاً…\"), never as fact.\n"
        "- Never invent competitor names, statistics, or market shares.\n"
        "- LENGTH: at most 6 competitors (the most relevant ones) and 4 to 6 items in "
        "every other list, each one line and each a different point. Do not repeat the "
        "same observation in two lists. Keep the whole JSON compact enough to finish.\n"
        "- comparison = «ما در برابر آن‌ها»: each line names what we win or lose on and "
        "why, so the owner can act on it. No generic «باید کیفیت را بالا ببریم».\n"
        "- differentiation_opportunities = things THIS store could actually do next "
        "week, not strategy-book abstractions.\n"
        "- confidence = HIGH only with substantial real inputs; LOW when reasoning is mostly generic.\n"
        "- strategy_summary = 2 to 4 sentences: who to target, at what price posture, "
        "with what message. A decision, not a description.\n"
        "- Output JSON only, no extra text."
    )


def validate_market(parsed):
    """خروجیِ JSON مدل برای «تحلیلِ بازار» را می‌سنجد و رقبا را یکدست می‌کند؛ ورودی: parsed (dict)؛ خروجی: (ok, مشکل‌ها)؛ اثرِ جانبی: parsed را درجا اصلاح می‌کند.

    Return (ok, problems). Tolerates a single string where a list is expected."""
    if not isinstance(parsed, dict):
        return False, ["output is not a JSON object"]
    problems = []
    for key in DEFAULTABLE_LIST_KEYS:
        if key not in parsed or parsed[key] in ("", None):
            parsed[key] = []
    for key in REQUIRED_KEYS:
        if key not in parsed:
            problems.append(key)
    for key in LIST_KEYS:
        if key in parsed and not isinstance(parsed[key], list):
            if isinstance(parsed[key], str) and parsed[key].strip():
                parsed[key] = [parsed[key]]
            else:
                problems.append(key)
    # normalize competitor entries: dicts only, all fields present, lists coerced
    if isinstance(parsed.get("competitors"), list):
        cleaned = []
        for item in parsed["competitors"]:
            if not isinstance(item, dict):
                continue
            for field in COMPETITOR_FIELDS:
                if field in ("strengths", "weaknesses"):
                    value = item.get(field)
                    if isinstance(value, str) and value.strip():
                        item[field] = [value]
                    elif not isinstance(value, list):
                        item[field] = []
                else:
                    item[field] = str(item.get(field, "") or "").strip()
            cleaned.append(honest_competitor(item))
        parsed["competitors"] = cleaned
    if isinstance(parsed.get("comparison"), list):
        parsed["comparison"] = [
            str(x) for x in parsed["comparison"]
            if str(x).strip() and not (_POOR.search(str(x)) and _GUESS.search(str(x)))
        ]
    # what a rival's pictures or goods are like was never seen: such a line is a guess whatever its wording
    for key in ("content_patterns", "competitor_positioning", "common_messaging"):
        if isinstance(parsed.get(key), list):
            parsed[key] = [line for line in parsed[key] if not _POOR.search(str(line))]
    parsed.update(_persian({key: parsed[key] for key in REQUIRED_KEYS if key in parsed and key != "confidence"}))
    if "confidence" in parsed:
        value = str(parsed["confidence"]).upper().strip()
        parsed["confidence"] = value if value in CONFIDENCE_VALUES else "LOW"
    return (len(problems) == 0, problems)
