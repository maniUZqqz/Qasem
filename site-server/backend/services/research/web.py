"""پژوهشِ خودکارِ رقبا (فاز ۶): کد دادهٔ واقعیِ بازارگاه‌ها را می‌گیرد تا مالک مجبور نباشد دستی وارد
کند — `search_digikala`، `search_torob`، `search_basalam`، جست‌وجوی وب (`searxng`/`brave`)،
`google_news`؛ منبع‌ها در `SOURCES`.

Automated competitor research (Phase 6) — code fetches REAL marketplace data;
the store owner does not have to enter competitor info manually.

Sources (public JSON search APIs, accessible inside Iran without VPN):
- Digikala  — primary (verified working; prices returned in RIALS → converted to Toman)
- Torob     — secondary price-comparison source (may be rate-limited; fails gracefully)

Every fetch is recorded with source, query, timestamp and ok/error status, so
observed facts stay separate from AI conclusions (spec §20).
"""
import logging

import requests
from django.utils import timezone

from services import egress

logger = logging.getLogger(__name__)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
TIMEOUT = 20


def _rial_to_toman(value):
    """قیمتِ ریالی را به تومان (÷۱۰) تبدیل می‌کند؛ خطا ⇒ None."""
    try:
        return int(value) // 10
    except (TypeError, ValueError):
        return None


def search_digikala(query: str, limit: int = 8) -> list[dict]:
    """جست‌وجوی محصول در API دیجی‌کالا؛ فهرستِ نتایج استاندارد (نام، قیمت به تومان، نشانی، …) تا `limit`."""
    response = requests.get(
        "https://api.digikala.com/v1/search/",
        params={"q": query},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    products = response.json().get("data", {}).get("products", [])[:limit]
    items = []
    for product in products:
        variant = product.get("default_variant") or {}
        price = variant.get("price") or {}
        uri = (product.get("url") or {}).get("uri", "")
        seller = variant.get("seller") or {}
        rating = product.get("rating") or {}
        images = (product.get("images") or {}).get("main") or {}
        image_urls = images.get("url") or []
        items.append(
            {
                "source": "digikala",
                "title": product.get("title_fa", ""),
                "price_toman": _rial_to_toman(price.get("selling_price")),
                "rrp_toman": _rial_to_toman(price.get("rrp_price")),
                "url": f"https://www.digikala.com{uri}" if uri else "",
                # Who is actually selling it — the competitor, not Digikala.
                "seller": seller.get("title", "") or "",
                "seller_url": seller.get("url", "") or "",
                # Number of buyer ratings: the only public demand signal
                # Digikala's search exposes. Labelled as such, never as sales.
                "rating_count": (rating.get("count") if isinstance(rating, dict) else None),
                "image": image_urls[0] if isinstance(image_urls, list) and image_urls else "",
            }
        )
    return [item for item in items if item["title"]]


class SourceBlocked(Exception):
    """The source answered, but with a bot check instead of data."""


def search_torob(query: str, limit: int = 8) -> list[dict]:
    """جست‌وجو در ترب؛ همان قالبِ نتایج."""
    # `q` is Torob's search parameter. The old `query=` was silently ignored
    # and Torob answered with its default browse list (phone chargers for a
    # coffee search) — rows that looked like research and were not.
    response = requests.get(
        "https://api.torob.com/v4/base-product/search/",
        params={"q": query, "page": 0, "size": limit},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    if response.status_code == 490 or "text/html" in response.headers.get("content-type", ""):
        raise SourceBlocked("ترب درخواست را به‌عنوان «ربات» رد کرد (کپچا) — از سرور در دسترس نیست.")
    response.raise_for_status()
    results = response.json().get("results", [])[:limit]
    items = []
    for product in results:
        items.append(
            {
                "source": "torob",
                "title": product.get("name1", ""),
                "price_toman": _rial_to_toman(product.get("price")),
                "shops": product.get("shop_text", ""),
                "url": (
                    f"https://torob.com{product.get('web_client_absolute_url', '')}"
                    if product.get("web_client_absolute_url")
                    else ""
                ),
            }
        )
    return [item for item in items if item["title"]]


def search_basalam(query: str, limit: int = 8) -> list[dict]:
    """Basalam's public product search (the one its own site calls).

    Prices are in rials like Digikala's. Each row carries the *vendor* (the
    actual competitor) and Basalam's own sales counters, which are real sales
    numbers published on the listing — not an estimate of ours.
    """
    response = requests.get(
        "https://search.basalam.com/ai-engine/api/v2.0/product/search",
        params={"q": query, "rows": limit},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    items = []
    for product in (response.json().get("products") or [])[:limit]:
        vendor = product.get("vendor") or {}
        identifier = vendor.get("identifier") or ""
        pid = product.get("id")
        rating = product.get("rating") or {}
        photo = product.get("photo") or {}
        items.append(
            {
                "source": "basalam",
                "title": product.get("name", "") or "",
                "price_toman": _rial_to_toman(product.get("price")),
                "url": f"https://basalam.com/{identifier}/product/{pid}" if identifier and pid else "",
                "seller": vendor.get("name", "") or "",
                "seller_url": f"https://basalam.com/{identifier}" if identifier else "",
                "seller_city": (vendor.get("owner") or {}).get("city", "") or "",
                "sales_count": product.get("sales_count"),
                "sales_count_week": product.get("sales_count_week"),
                "rating_count": rating.get("count") if isinstance(rating, dict) else None,
                "image": photo.get("MEDIUM") or photo.get("SMALL") or "",
                "in_stock": bool(product.get("IsAvailable", True)),
            }
        )
    return [item for item in items if item["title"]]


SOURCES = {"digikala": search_digikala, "torob": search_torob, "basalam": search_basalam}

#: Human labels for the panel.
SOURCE_LABELS = {"digikala": "دیجی‌کالا", "torob": "ترب", "basalam": "باسلام"}

#: Fewer relevant rows than this and nothing is dropped: a thin market is better
#: shown whole (the reader sees the titles) than reported as «no competitor».
MIN_RELEVANT = 3


#: A name this short («درپوش فشاری») means something else in another trade (a salt shaker's lid).
SHORT_NAME = 2

#: Words every kind of shop uses about itself: they name no trade. «درپوش فشاری اتصالات»
#: brought lids of water coolers and chair legs for an irrigation shop.
GENERIC_TRADE = {
    "اتصالات", "قطعات", "لوازم", "تجهیزات", "محصولات", "وسایل", "ابزار", "انواع", "فروش", "فروشگاه", "فروشنده", "خرید",
    "تولید", "تولیدکننده", "تولیدی", "مستقیم", "پخش", "خدمات", "صنعتی", "کالا", "کالای", "گروه", "سایت", "سایز", "سفارش",
    "قیمت", "همکار", "مشتری", "خانواده", "شرکت", "بازار", "کیفیت", "ایران",
}


def _naming(name: str) -> list[str]:
    """واژه‌های نامِ کالا، بی اندازه و عدد."""
    from .product_match import tokens

    return [token for token in tokens(name) if not any(ch.isdigit() for ch in token)]


def trade_words(*texts, limit: int = 8) -> list[str]:
    """واژه‌های رشتهٔ فروشگاه («آبیاری»، «مزرعه») از متن‌های خودش: هرچه در دست‌کم دو متنِ جدا آمده (در متن‌های بیشتر ⇐ جلوتر)، بی واژه‌های همه‌جایی؛ خروجی: فهرستِ واژه."""
    from collections import Counter

    seen, total = Counter(), Counter()
    for text in texts:
        words = [word for word in _naming(str(text or "")) if len(word) > 3]
        total.update(words)
        seen.update(set(words))
    found = [word for word in total if seen[word] >= 2 and word not in GENERIC_TRADE]
    return sorted(found, key=lambda word: (-seen[word], -total[word]))[:limit]


def market_query(name: str, brand: str = "", own_names=(), trade=()) -> str:
    """عبارتِ جست‌وجوی رقیب: نامِ کالا، بی نامِ برندِ خودِ فروشگاه؛ نامِ کوتاه رشتهٔ فروشگاه را هم می‌گیرد؛ ورودی: نام، برند، نام‌های خودِ فروشگاه، واژه‌های رشته؛ خروجی: str.

    A rival never writes *our* brand in its title, so «آبپاش … ABAone» only made
    the marketplaces fall back to loosely related goods (a hairdresser's spray
    bottle for an irrigation sprinkler). A brand the shop merely *resells* stays:
    there it is what the buyer types.
    """
    from .product_match import normalize, tokens

    own = {normalize(value) for value in own_names if normalize(value or "")}
    words = (name or "").split()
    kept = [word for word in words if normalize(word) not in own]
    # «قهوه ایران ۲۵۰ گرم» without its own words is «۲۵۰ گرم»: keep the full name then.
    named = [token for token in tokens(" ".join(kept)) if not any(ch.isdigit() for ch in token)]
    query = " ".join(kept if len(named) >= 2 else words)
    brand_key = normalize(brand or "")
    if brand_key and brand_key not in own and brand_key not in normalize(query):
        query = f"{query} {brand.strip()}"
    if trade and len(_naming(query)) <= SHORT_NAME and trade[0] not in _naming(query):
        query = f"{query} {trade[0]}"
    return query.strip()


def plain_error(source: str, exc: Exception) -> str:
    """خطای یک منبع را به یک جملهٔ فارسیِ قابلِ فهم برای صاحبِ فروشگاه برمی‌گرداند (متنِ خام فقط در لاگ می‌ماند)."""
    logger.warning("Research source %s: %s: %s", source, type(exc).__name__, exc)
    label = SOURCE_LABELS.get(source, "جست‌وجوی وب" if source.startswith("web") else source)
    if isinstance(exc, SourceBlocked):
        return str(exc)
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if isinstance(exc, requests.Timeout):
        return f"{label} در زمانِ مقرر جواب نداد؛ بارِ بعد دوباره پرسیده می‌شود."
    if isinstance(exc, requests.ConnectionError):
        return f"ارتباط با {label} برقرار نشد؛ بارِ بعد دوباره پرسیده می‌شود."
    if status == 429:
        return f"{label} فعلاً جست‌وجوی بیشتر نمی‌پذیرد؛ کمی بعد دوباره امتحان کنید."
    if status in (401, 403, 404, 410):
        return f"{label} به جست‌وجوی خودکار جواب نمی‌دهد؛ قیمت‌های این منبع در تحلیل نیست."
    if status:
        return f"{label} الان خطا می‌دهد (کدِ {status})؛ بارِ بعد دوباره پرسیده می‌شود."
    return f"جوابِ {label} خوانده نشد؛ قیمت‌های این منبع در تحلیل نیست."


def relevant(items: list[dict], name: str, price=None, trade=()) -> tuple[list[dict], int]:
    """کالاهای هم‌جنس را جلو می‌آورد و نامربوط‌ها و تکراری‌ها را کنار می‌گذارد؛ خروجی: (فهرست، تعدادِ کنارگذاشته).

    A short name proves little: «درپوش فشاری» of an irrigation shop matched eight
    lids of salt shakers and juicers word for word. For such a name a row whose
    title has none of the shop's own ``trade`` words goes away, even when nothing
    is left: «no rival found» is true, the price of a chair-leg cap is not.

    Marketplaces pad a search with anything sharing one word. The same matcher
    that decides «رقیبِ کالایی» (:mod:`product_match`) grades every row; each kept
    row carries ``match`` = same | maybe. General web rows are pages, not goods,
    and pass through untouched.
    """
    from .product_match import match_product, normalize, tokens

    short = bool(trade) and len(_naming(name)) <= SHORT_NAME
    goods, pages, seen = [], [], set()
    for item in items:
        if item.get("source") not in SOURCES:
            pages.append(item)
            continue
        key = (item["source"], normalize(item.get("title", "")), item.get("price_toman"), item.get("seller", ""))
        if key in seen:
            continue
        seen.add(key)
        found = match_product(
            name, item.get("title", ""),
            our_price=float(price) if price else None, their_price=item.get("price_toman"),
        )
        ours = not short or bool(set(trade) & set(tokens(item.get("title", ""))))
        goods.append((found.score + (1 if short and ours else 0), ours, {**item, "match": found.verdict}))
    goods.sort(key=lambda row: -row[0])  # stable: equal scores keep the marketplace's order
    if short:
        goods = [row for row in goods if row[1]]
    goods = [(score, item) for score, _ours, item in goods]
    close = [item for _score, item in goods if item["match"] != "different"]
    kept = close if len(close) >= MIN_RELEVANT else [item for _score, item in goods]
    return kept + pages, len(items) - len(kept) - len(pages)


def web_search_configured() -> bool:
    """True اگر ارائه‌دهندهٔ جست‌وجوی وب (searxng/brave) تنظیم شده باشد."""
    from django.conf import settings

    provider = (settings.UPMARKET_RESEARCH.get("WEB_SEARCH_PROVIDER") or "").lower()
    return provider in ("searxng", "brave")


def google_news(query: str, *, hl: str = "fa", gl: str = "IR", limit: int = 10) -> list[dict]:
    """Google News' published RSS search — a feed meant to be fetched.

    Used where a general web search would be, when none is configured: it
    returns dated headlines with their source and link, so whatever we show is
    something a person can open and check.
    """
    from email.utils import parsedate_to_datetime
    from xml.etree import ElementTree

    lang = hl.split("-")[0]
    response = egress.get(
        "google",
        "https://news.google.com/rss/search",
        params={"q": query, "hl": hl, "gl": gl, "ceid": f"{gl}:{lang}"},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    root = ElementTree.fromstring(response.content)
    rows = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        published = None
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            published = None
        source = item.find("source")
        rows.append({
            "source": "google_news",
            "title": title,
            "url": (item.findtext("link") or "").strip(),
            "publisher": (source.text or "").strip() if source is not None else "",
            "published": published.isoformat() if published else None,
        })
        if len(rows) >= limit:
            break
    return rows


# ------------------------------------------------------------------ general web
# Competitors are often independent websites, not marketplace listings. We only
# use providers that are MEANT to be queried programmatically, so nothing gets
# blocked: a self-hosted SearXNG instance or the official Brave Search API.
# Direct scraping of Google/competitor sites is deliberately NOT implemented.


class WebSearchNotConfigured(Exception):
    """خطای «جست‌وجوی وب تنظیم نشده است»."""

    pass


def _search_searxng(query: str, limit: int = 8) -> list[dict]:
    """جست‌وجوی وب با نمونهٔ SearXNGِ خودمیزبان."""
    from django.conf import settings

    base = settings.UPMARKET_RESEARCH["SEARXNG_BASE_URL"]
    response = requests.get(
        f"{base}/search",
        params={"q": query, "format": "json", "language": "fa", "safesearch": 1},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    results = response.json().get("results", [])[:limit]
    return [
        {
            "source": "web:searxng",
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "snippet": (item.get("content") or "")[:300],
            "price_toman": None,
        }
        for item in results
        if item.get("title")
    ]


def _search_brave(query: str, limit: int = 8) -> list[dict]:
    """جست‌وجوی وب با APIِ رسمیِ Brave (کلیدِ تنظیمات)."""
    from django.conf import settings

    api_key = settings.UPMARKET_RESEARCH["BRAVE_API_KEY"]
    if not api_key:
        raise WebSearchNotConfigured("BRAVE_API_KEY is not set")
    response = egress.get(
        "brave",
        "https://api.search.brave.com/res/v1/web/search",
        params={"q": query, "count": limit},
        headers={**HEADERS, "X-Subscription-Token": api_key, "Accept": "application/json"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    results = (response.json().get("web") or {}).get("results", [])[:limit]
    return [
        {
            "source": "web:brave",
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "snippet": (item.get("description") or "")[:300],
            "price_toman": None,
        }
        for item in results
        if item.get("title")
    ]


def search_web(query: str, limit: int = 8) -> list[dict]:
    """General web search through the configured provider (searxng | brave)."""
    from django.conf import settings

    provider = settings.UPMARKET_RESEARCH["WEB_SEARCH_PROVIDER"]
    if provider == "searxng":
        return _search_searxng(query, limit)
    if provider == "brave":
        return _search_brave(query, limit)
    raise WebSearchNotConfigured(
        "WEB_SEARCH_PROVIDER is not configured (set searxng or brave in .env)"
    )


def research_product(
    query: str, limit_per_source: int = 8, web_query: str = "", skip_marketplaces: bool = False,
) -> dict:
    """Run all sources; failures are recorded, never fatal. Returns real data only.

    `skip_marketplaces` is for a digital service: Digikala and Torob sell boxes,
    so a search for «برنامه‌ساز» there returns unrelated goods that the analysis
    would then treat as competitors. The skip is written into the report so the
    panel can say why no marketplace prices are shown.
    """
    from django.conf import settings

    fetched_at = timezone.now().isoformat()
    sources_report = []
    items = []
    if skip_marketplaces:
        sources_report.append({
            "source": "marketplaces", "query": query, "fetched_at": fetched_at,
            "ok": True, "count": 0, "skipped": True,
            "error": "سرویسِ دیجیتال است؛ در بازارِ کالا (دیجی‌کالا، ترب) قیمتِ هم‌کالا ندارد",
        })
    for name, fetcher in ({} if skip_marketplaces else SOURCES).items():
        try:
            found = fetcher(query, limit_per_source)
            items.extend(found)
            sources_report.append(
                {"source": name, "query": query, "fetched_at": fetched_at, "ok": True,
                 "count": len(found)}
            )
        except Exception as exc:  # noqa: BLE001 — each source is optional
            sources_report.append(
                {"source": name, "query": query, "fetched_at": fetched_at, "ok": False,
                 "error": plain_error(name, exc)}
            )

    # general web (competitor sites) — only when a proper provider is configured
    provider = settings.UPMARKET_RESEARCH["WEB_SEARCH_PROVIDER"]
    effective_web_query = web_query or query
    if web_search_configured():
        try:
            found = search_web(effective_web_query, limit_per_source)
            items.extend(found)
            sources_report.append(
                {"source": f"web:{provider}", "query": effective_web_query,
                 "fetched_at": fetched_at, "ok": True, "count": len(found)}
            )
        except Exception as exc:  # noqa: BLE001
            sources_report.append(
                {"source": f"web:{provider}", "query": effective_web_query,
                 "fetched_at": fetched_at, "ok": False, "error": plain_error(f"web:{provider}", exc)}
            )
    else:
        sources_report.append(
            {"source": "web", "query": effective_web_query, "fetched_at": fetched_at,
             "ok": False, "skipped": True,
             "error": "جست‌وجوی سایت‌های رقیب روشن نیست؛ مدیرِ سامانه باید یک سرویسِ جست‌وجو وصل کند."}
        )
    return {"fetched_at": fetched_at, "query": query, "sources": sources_report, "items": items}
