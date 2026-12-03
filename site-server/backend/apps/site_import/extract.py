"""خواندنِ یک صفحهٔ HTML: عنوان، توضیح، مسیرِ صفحه (breadcrumb)، عکس‌ها، جدول‌ها، JSON-LD، پرسش‌وپاسخ، راه‌های تماس و لوگو.

فقط می‌خواند و هیچ‌چیز نمی‌سازد؛ هر چه در صفحه نباشد در خروجی هم نیست (خالی می‌ماند). منطقِ «این صفحه محصول است یا دسته» و ساختِ فروشگاه در ``snapshot.py`` و ``importer.py`` است.
"""
from __future__ import annotations

import json
import re
import urllib.parse as up
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

from .crawler import IMAGE_EXT, ext_of, host_key, normalize_url

_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬٫", "01234567890123456789,.")
_WS = re.compile(r"\s+")
CODE_HEADER = re.compile(r"^(کد|شناسه|کد\s*کالا|code|sku|part\s*(no|number)?|model|مدل|item)\b", re.I)
PRICE_HEADER = re.compile(r"(قیمت|price|تومان|ریال|irr|irt)", re.I)
CODE_VALUE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_./]{2,40}$")
ROOT_CRUMBS = {"خانه", "صفحه اصلی", "صفحهٔ اصلی", "home", "main", "محصولات", "products", "all products", "همه محصولات", "فروشگاه", "shop", "store", "دسته‌ها", "دسته ها", "categories"}
SOCIAL_HOSTS = {"instagram.com": "instagram", "t.me": "telegram", "telegram.me": "telegram", "telegram.org": "telegram", "linkedin.com": "linkedin", "aparat.com": "aparat",
                "youtube.com": "youtube", "youtu.be": "youtube", "facebook.com": "facebook", "twitter.com": "x", "x.com": "x", "pinterest.com": "pinterest",
                "rubika.ir": "rubika", "eitaa.com": "eitaa", "ble.ir": "bale", "bale.ai": "bale", "wa.me": "whatsapp", "api.whatsapp.com": "whatsapp", "whatsapp.com": "whatsapp",
                "wa.link": "whatsapp", "tiktok.com": "tiktok", "github.com": "github"}


def clean_text(s: str) -> str:
    """فاصله‌های پشت‌سرهم و نیم‌فاصلهٔ اضافی را یکی می‌کند و دو سرِ متن را می‌زند."""
    return _WS.sub(" ", (s or "").replace(" ", " ")).strip()


def to_ascii_digits(s: str) -> str:
    """رقم‌های فارسی/عربی (و جداکننده‌های ٬ ٫) را به لاتین برمی‌گرداند."""
    return (s or "").translate(_FA_DIGITS)


def parse_number(s: str) -> float | None:
    """عددِ داخلِ یک متن (با رقم‌های فارسی و جداکنندهٔ هزارگان)؛ نبود ⇒ None. «—» و متنِ بی‌عدد ⇒ None."""
    t = to_ascii_digits(s).replace(" ", "")
    m = re.fullmatch(r"-?\d[\d,]*(?:\.\d+)?", t)
    if not m:
        return None
    try:
        return float(t.replace(",", ""))
    except ValueError:
        return None


def _t(el) -> str:
    """متنِ یک عنصر با فاصله‌های تمیز (بدونِ کامنت‌های HTML)."""
    return clean_text(el.get_text(" ", strip=True)) if el is not None else ""


def _join_inline(el) -> str:
    """متنِ سرتیترِ جدول: بخش‌های داخلیِ پشت‌سرهم بدونِ فاصلهٔ اضافی («سایز رزوه» + «(in)» ⇒ «سایز رزوه (in)»)."""
    return clean_text(re.sub(r"\s*\(\s*", " (", re.sub(r"\s*\)\s*", ")", el.get_text("", strip=False))))


@dataclass
class Img:
    """یک عکسِ صفحه: نشانیِ بهترین اندازه، متنِ جایگزین، اندازه و جایگاه (گالری/دسته/…)."""
    url: str
    alt: str = ""
    width: int = 0
    height: int = 0
    where: str = ""


@dataclass
class Table:
    """یک جدول: سرتیترها و ردیف‌ها (هر ردیف: فهرستِ سلول‌ها با متن و تکه‌های متنِ داخلشان)."""
    headers: list[str]
    rows: list[list[dict]]


@dataclass
class Page:
    """همهٔ آنچه از یک صفحه خوانده شد."""
    url: str
    lang: str = ""
    title: str = ""
    h1: str = ""
    description: str = ""
    theme_color: str = ""
    og: dict = field(default_factory=dict)
    breadcrumbs: list[tuple[str, str]] = field(default_factory=list)
    images: list[Img] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    jsonld: list[dict] = field(default_factory=list)
    faq: list[tuple[str, str]] = field(default_factory=list)
    steps: list[tuple[str, str]] = field(default_factory=list)
    headings: list[tuple[int, str]] = field(default_factory=list)
    tiles: list[dict] = field(default_factory=list)
    stats: list[str] = field(default_factory=list)
    contacts: dict = field(default_factory=dict)
    nav: list[tuple[str, str]] = field(default_factory=list)
    stylesheets: list[str] = field(default_factory=list)
    icons: list[str] = field(default_factory=list)
    logo: dict = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
    videos: list[str] = field(default_factory=list)
    documents: list[str] = field(default_factory=list)
    footer_lines: list[str] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)


def image_key(url: str) -> str:
    """کلیدِ «همان عکس با اندازهٔ دیگر»: توکنِ اندازه (``640.``، ``-300x200``، ``_320w``) از نامِ فایل حذف می‌شود."""
    p = up.urlsplit(url)
    d, _, name = p.path.rpartition("/")
    name = re.sub(r"^\d{2,4}(x\d{2,4})?\.", "", name)
    name = re.sub(r"[-_]\d{2,4}x\d{2,4}(?=\.)", "", name)
    name = re.sub(r"[-_]\d{2,4}w(?=\.)", "", name)
    return f"{p.netloc}{d}/{name}"


def best_src(img: Tag, base: str) -> tuple[str, int]:
    """بهترین نشانیِ یک ``<img>``: بزرگ‌ترین گزینهٔ ``srcset`` (وگرنه ``src``) و پهنایش. data: و خالی ⇒ ('', 0)."""
    cands: list[tuple[int, str]] = []
    for part in (img.get("srcset") or img.get("data-srcset") or "").split(","):
        bits = part.strip().split()
        if bits:
            w = int(bits[1][:-1]) if len(bits) > 1 and bits[1].endswith("w") and bits[1][:-1].isdigit() else 0
            cands.append((w, bits[0]))
    src = img.get("src") or img.get("data-src") or ""
    if cands:
        w, u = max(cands, key=lambda c: c[0])
        return normalize_url(u, base), w
    if src and not src.startswith("data:"):
        try:
            w = int(str(img.get("width") or 0))
        except ValueError:
            w = 0
        return normalize_url(src, base), w
    return "", 0


def _jsonld(soup) -> list[dict]:
    """همهٔ بلوک‌های JSON-LD (آرایه‌ها و @graph باز می‌شوند)."""
    out: list[dict] = []
    for s in soup.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
        try:
            data = json.loads(s.string or s.get_text() or "")
        except ValueError:
            continue
        stack = data if isinstance(data, list) else [data]
        for d in stack:
            if isinstance(d, dict):
                if isinstance(d.get("@graph"), list):
                    out += [g for g in d["@graph"] if isinstance(g, dict)]
                out.append(d)
    return out


def _breadcrumbs(soup, base: str) -> list[tuple[str, str]]:
    """مسیرِ صفحه (breadcrumb) از ``nav`` ِ مخصوص یا JSON-LD ⇒ [(متن، نشانی یا '')]."""
    nav = (soup.select_one("nav.crumbs, nav.breadcrumb, nav.breadcrumbs, .breadcrumb, .breadcrumbs, [aria-label*='bread' i], [aria-label*='مسیر']")
           or soup.select_one("[itemtype*='BreadcrumbList']"))
    out: list[tuple[str, str]] = []
    if nav is not None:
        for li in nav.find_all("li"):
            a = li.find("a")
            out.append((_t(li), normalize_url(a["href"], base) if a is not None and a.get("href") else ""))
    if not out:
        for d in _jsonld(soup):
            if d.get("@type") == "BreadcrumbList":
                for it in d.get("itemListElement") or []:
                    item = it.get("item") if isinstance(it, dict) else None
                    name = (item.get("name") if isinstance(item, dict) else None) or (it.get("name") if isinstance(it, dict) else "")
                    url = item.get("@id") if isinstance(item, dict) else (item if isinstance(item, str) else "")
                    out.append((clean_text(str(name or "")), normalize_url(url, base) if url else ""))
    return [(t, u) for t, u in out if t]


def _tables(soup) -> list[Table]:
    """همهٔ جدول‌ها؛ هر سلول {text, parts (تکه‌های متنِ داخلش)، code (دارای data-code)، label (data-label)}."""
    out: list[Table] = []
    for tb in soup.find_all("table"):
        heads = [_join_inline(th) for th in tb.select("thead th")] or [_join_inline(th) for th in (tb.find("tr").find_all("th") if tb.find("tr") else [])]
        rows: list[list[dict]] = []
        for tr in tb.select("tbody tr") or tb.find_all("tr"):
            tds = tr.find_all("td")
            if not tds:
                continue
            rows.append([{"text": clean_text(td.get_text(" ", strip=True)), "parts": [clean_text(x) for x in td.stripped_strings if clean_text(x)],
                          "code": td.has_attr("data-code"), "label": td.get("data-label", "")} for td in tds])
        if rows:
            out.append(Table(heads, rows))
    return out


def _contacts(soup, base: str) -> dict:
    """تلفن‌ها، ایمیل‌ها، واتساپ، شبکه‌های اجتماعی و نشانی از ``href`` ها و ``<address>``."""
    c: dict = {"phones": [], "emails": [], "whatsapp": [], "socials": {}, "address": ""}
    for a in soup.find_all("a", href=True):
        h = a["href"].strip()
        if h.lower().startswith("tel:"):
            v = to_ascii_digits(up.unquote(h[4:])).strip()
            if v and v not in c["phones"]:
                c["phones"].append(v)
        elif h.lower().startswith("mailto:"):
            v = up.unquote(h[7:]).split("?")[0].strip().lower()
            if v and v not in c["emails"]:
                c["emails"].append(v)
        elif h.lower().startswith("http") or h.startswith("//"):
            host = (up.urlsplit(normalize_url(h, base)).hostname or "").lower()
            host = host[4:] if host.startswith("www.") else host
            kind = SOCIAL_HOSTS.get(host)
            if kind == "whatsapp":
                w = normalize_url(h, base).split("?")[0]
                if w not in c["whatsapp"]:
                    c["whatsapp"].append(w)
            elif kind and kind not in c["socials"]:
                c["socials"][kind] = normalize_url(h, base)
    addr = soup.find("address")
    if addr is not None:
        c["address"] = _t(addr)
    return c


def _faq(soup) -> list[tuple[str, str]]:
    """پرسش‌وپاسخ از ``<details><summary>``، و از ``dl/dt/dd`` فقط وقتی ``dt`` واقعاً پرسش است (به «؟» یا «?» ختم شود).

    ``dl`` در سایت‌ها اغلب «برچسب ⇒ مقدار» است (مثلاً خروجیِ ماشین‌حسابِ صفحهٔ اصلی: «دبی ⇒ ۱۷۵ لیتر در دقیقه») و پرسش‌وپاسخ نیست؛
    اگر آن‌ها هم پرسش‌وپاسخ حساب شوند دانشِ برند عددِ نمایشیِ ماشین‌حساب را «پاسخِ پرتکرار» می‌کند."""
    out = []
    for d in soup.find_all("details"):
        s = d.find("summary")
        if s is None:
            continue
        q = _t(s)
        a = clean_text(" ".join(_t(p) for p in d.find_all("p"))) or clean_text(_t(d).replace(q, "", 1))
        if q and a:
            out.append((q, a))
    for dt in soup.find_all("dt"):
        dd = dt.find_next_sibling("dd")
        if dd is not None and _t(dt) and _t(dd) and re.search(r"[؟?]\s*$", _t(dt)):
            out.append((_t(dt), _t(dd)))
    return out


def _steps(soup) -> list[tuple[str, str]]:
    """مراحلِ شماره‌دار (``<ol><li>`` با عنوانِ پررنگ و توضیح) ⇒ [(عنوان، توضیح)]."""
    out = []
    for li in soup.select("ol > li"):
        b = li.find(["b", "strong", "h3", "h4"])
        p = li.find("p")
        if b is not None and p is not None and _t(b) and _t(p):
            out.append((_t(b), _t(p)))
    return out


def _tiles(root, base: str) -> list[dict]:
    """کاشی‌های صفحهٔ فهرست: پیوندی که عکس و یک تیتر دارد ⇒ [{href, title, image, chips}]."""
    out, seen = [], set()
    for a in root.find_all("a", href=True):
        img = a.find("img")
        title_el = a.find(["b", "strong", "h2", "h3", "h4"])
        if img is None or title_el is None:
            continue
        href = normalize_url(a["href"], base)
        if not href or href in seen:
            continue
        seen.add(href)
        src, _w = best_src(img, base)
        out.append({"href": href, "title": _t(title_el), "image": src, "chips": [_t(x) for x in a.select(".chips bdi, .chips span, small")][:4]})
    return out


def _logo(soup, base: str) -> dict:
    """لوگوی سایت: اولین ``svg``/``img`` ِ داخلِ پیوندِ صفحهٔ اصلی در سربرگ ⇒ {kind: 'svg'|'img', svg, url, alt}؛ نبود ⇒ {}."""
    host = host_key(base)
    scopes = soup.select("header, [role=banner], .header, #header") or [soup]
    for scope in scopes:
        for a in scope.find_all("a", href=True):
            href = normalize_url(a["href"], base)
            path = up.urlsplit(href).path if href else ""
            if not href or host_key(href) != host or not (path in ("", "/") or re.fullmatch(r"/[a-z]{2}", path)):
                continue
            svg = a.find("svg")
            if svg is not None and svg.find(["path", "g", "circle", "rect", "polygon"]):
                s = str(svg)
                s = re.sub(r"\bviewbox=", "viewBox=", s)
                if "xmlns=" not in s[:200]:
                    s = s.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
                return {"kind": "svg", "svg": s, "alt": a.get("aria-label") or ""}
            img = a.find("img")
            if img is not None:
                src, _w = best_src(img, base)
                if src:
                    return {"kind": "img", "url": src, "alt": img.get("alt") or a.get("aria-label") or ""}
    return {}


def parse_page(html: str, url: str) -> Page:
    """یک صفحهٔ HTML را می‌خواند. ورودی: html, url؛ خروجی: Page."""
    soup = BeautifulSoup(html, "html.parser")
    pg = Page(url=url)
    root_html = soup.find("html")
    pg.lang = ((root_html.get("lang") if root_html is not None else "") or "").lower().split("-")[0]
    pg.title = clean_text(soup.title.get_text()) if soup.title else ""
    meta = {}
    for m in soup.find_all("meta"):
        k = (m.get("name") or m.get("property") or "").lower()
        if k and m.get("content") is not None:
            meta[k] = clean_text(m["content"])
    pg.description = meta.get("description") or meta.get("og:description", "")
    pg.theme_color = meta.get("theme-color", "")
    pg.og = {k[3:]: v for k, v in meta.items() if k.startswith("og:")}
    pg.jsonld = _jsonld(soup)
    for link in soup.find_all("link", href=True):
        rel = " ".join(link.get("rel") or []).lower()
        if "stylesheet" in rel:
            pg.stylesheets.append(normalize_url(link["href"], url))
        elif "icon" in rel:
            pg.icons.append(normalize_url(link["href"], url))
    for tag in soup(["script", "style", "noscript"]):
        if tag.name != "script" or not (tag.get("type") or "").lower().startswith("application/ld"):
            tag.decompose()
    pg.logo = _logo(soup, url)
    main = soup.find("main") or soup.body or soup
    h1 = main.find("h1") or soup.find("h1")
    pg.h1 = _t(h1)
    pg.headings = [(int(h.name[1]), _t(h)) for h in main.find_all(["h1", "h2", "h3"]) if _t(h)]
    pg.breadcrumbs = _breadcrumbs(soup, url)
    pg.tables = _tables(main)
    pg.faq, pg.steps = _faq(main), _steps(main)
    pg.contacts = _contacts(soup, url)
    pg.tiles = _tiles(main, url)
    if h1 is not None and h1.parent is not None:
        pg.stats = [s for s in (clean_text(x) for x in h1.parent.stripped_strings) if s != pg.h1 and re.search(r"\d", s) and len(s) <= 40][:6]
    for img in main.find_all("img"):
        src, w = best_src(img, url)
        if not src or ext_of(src) not in IMAGE_EXT or "/flags/" in src or "flag" in (img.get("class") or []):
            continue
        cls = " ".join(img.get("class") or [])
        parents = " ".join(" ".join(p.get("class") or []) for p in img.parents if isinstance(p, Tag))
        where = "gallery" if "gallery" in parents else "tile" if re.search(r"tile|card|door|related|similar", parents) else "content"
        try:
            hh = int(str(img.get("height") or 0))
        except ValueError:
            hh = 0
        pg.images.append(Img(src, clean_text(img.get("alt") or ""), w, hh, where))
        _ = cls
    for v in main.find_all(["video", "iframe"]):
        s = v.get("src") or (v.find("source").get("src") if v.name == "video" and v.find("source") is not None else "")
        if s:
            pg.videos.append(normalize_url(s, url))
    for a in soup.find_all("a", href=True):
        if ext_of(a["href"]) in ("pdf", "xlsx", "xls", "doc", "docx", "zip"):
            pg.documents.append(normalize_url(a["href"], url))
    feet = soup.find_all("footer")
    foot = feet[-1] if feet else None                                # آخرین «footer» = پاورقیِ سایت (نه پاورقیِ یک کارت)
    if foot is not None:                                             # جمله‌های پاورقی که پیوند نیستند (شعارِ برند، حقوقِ نشر…)
        for s in foot.find_all(string=True):
            t = clean_text(str(s))
            if t and s.find_parent("a") is None and s.find_parent("button") is None and t not in pg.footer_lines:
                pg.footer_lines.append(t)
    nav = soup.find("nav") if soup.find("header") is None else soup.find("header").find("nav")
    for a in (nav.find_all("a", href=True) if nav is not None else []):
        if _t(a):
            pg.nav.append((_t(a), normalize_url(a["href"], url)))
    pg.paragraphs = [t for t in (_t(p) for p in main.find_all("p")) if len(t) >= 30]
    seen = set()
    for s in main.stripped_strings:
        t = clean_text(s)
        if t and t not in seen:
            seen.add(t)
            pg.lines.append(t)
    return pg


def variants_from_tables(page: Page) -> list[dict]:
    """جدولِ «سایزها/مشخصات» را به فهرستِ ردیف (واریانت) تبدیل می‌کند: [{sku, name, attrs{سرتیتر: مقدار}, price}].

    ستونِ کد با سرتیتر («کد/Code/SKU/…») یا سلولِ ``data-code`` شناخته می‌شود؛ تکهٔ شبیهِ کد در همان سلول کدِ کالاست و تکهٔ دیگرِ سلول
    (اگر بود) نامِ واریانت. ستونِ قیمت فقط وقتی عدد باشد خوانده می‌شود. ردیفِ بی‌کد کنار گذاشته می‌شود. جدولِ بی‌ستونِ کد ⇒ [].
    """
    out: list[dict] = []
    for tb in page.tables:
        code_i = next((i for i, h in enumerate(tb.headers) if CODE_HEADER.search(h or "")), None)
        if code_i is None and not any(c["code"] for r in tb.rows for c in r):
            continue
        for row in tb.rows:
            ci = code_i if code_i is not None and code_i < len(row) else next((i for i, c in enumerate(row) if c["code"]), None)
            if ci is None:
                continue
            cell = row[ci]
            frags = cell["parts"] or ([cell["text"]] if cell["text"] else [])
            codes = [f for f in frags if CODE_VALUE.match(f) and re.search(r"\d", f)]
            sku = codes[-1] if codes else ""
            if not sku:
                continue
            rest = [f for f in frags if f != sku]
            label = rest[-1] if rest else ""
            attrs, price = {}, None
            for i, c in enumerate(row):
                if i == ci:
                    continue
                key = tb.headers[i] if i < len(tb.headers) else c["label"]
                val = c["text"]
                if not key or not val or val in ("—", "-", "–", "_"):
                    continue
                if PRICE_HEADER.search(key):
                    price = parse_number(val)
                    continue
                attrs[key] = val
            out.append({"sku": sku, "name": label or sku, "attrs": attrs, "price": price})
    return out


def parse_stylesheet_vars(css: str) -> dict[str, str]:
    """متغیرهای CSS که مقدارشان رنگِ هگز است: {'--color-leaf': '#55b947'} (حروف کوچک، سه‌رقمی ⇒ شش‌رقمی)."""
    out: dict[str, str] = {}
    for name, val in re.findall(r"(--[A-Za-z0-9_-]+)\s*:\s*(#[0-9A-Fa-f]{3,8})\b", css or ""):
        v = val.lower()
        if len(v) == 4:
            v = "#" + "".join(ch * 2 for ch in v[1:])
        out[name] = v[:7]
    return out
