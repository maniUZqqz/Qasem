"""تبدیلِ صفحه‌های خزیده‌شده به یک «تصویرِ لحظه‌ایِ سایت» (snapshot): برند، تماس، رنگ، لوگو، دسته‌ها، محصول‌ها و فهرستِ آنچه در سایت نیست.

ورودی: پوشهٔ خزش (``crawler.SiteCrawler``)؛ خروجی: یک dict قابلِ ذخیره به JSON که ``importer.py`` از روی آن فروشگاه می‌سازد.
اصل: **فقط واقعیتِ سایت**. چیزی که در صفحه‌ها نبود در خروجی خالی می‌ماند و در ``missing`` (برای مالک، به فارسی) نوشته می‌شود؛ هیچ قیمت،
آمار، گواهی یا ادعایی ساخته نمی‌شود. هیچ‌چیز مخصوصِ یک سایتِ بخصوص این‌جا نیست؛ تشخیص با ساختارِ عمومیِ صفحه است (جدولِ دارای ستونِ کد،
JSON-LD، breadcrumb، ``<details>``).
"""
from __future__ import annotations

import colorsys
import json
import re
import time
import urllib.parse as up
from collections import Counter
from pathlib import Path

from . import extract as X
from .crawler import host_key, normalize_url, page_language

TITLE_SPLIT = re.compile(r"\s+[|–—\-:·]\s+")
ABOUT_WORDS = re.compile(r"(about|درباره|داستان|تاریخچه|معرفی\s*شرکت|our[-\s]?story)", re.I)
CERT_WORDS = re.compile(r"(گواهی|گواهینامه|استاندارد|\bISO\b|\bCE\b|\bINSO\b|certificate|certified|اتحادیه|نشان\s*ملی)", re.I)
WARRANTY_WORDS = re.compile(r"(گارانتی|ضمانت|warranty|guarantee)", re.I)
MAX_GALLERY = 8
MAX_VALUES = 12


def load_pages(crawl_dir: Path) -> tuple[dict, list[X.Page]]:
    """index.json و همهٔ صفحه‌های ۲۰۰ِ ذخیره‌شده را می‌خواند ⇒ (index, [Page]). صفحهٔ ناخوانا کنار گذاشته می‌شود."""
    crawl_dir = Path(crawl_dir)
    index = json.loads((crawl_dir / "index.json").read_text(encoding="utf-8"))
    pages: list[X.Page] = []
    for url, rec in index.get("pages", {}).items():
        f = crawl_dir / "pages" / (rec.get("file") or "")
        if rec.get("status") != 200 or not rec.get("file") or not f.exists():
            continue
        try:
            pg = X.parse_page(f.read_text(encoding="utf-8", errors="replace"), url)
        except Exception:  # noqa: BLE001 — یک صفحهٔ خراب نباید کلِ ورود را بخواباند
            continue
        pages.append(pg)
    return index, pages


def strip_lang(path: str, prefixes: dict[str, str]) -> str:
    """مسیر بدونِ پیشوندِ زبان (برای جفت‌کردنِ همان صفحه در دو زبان)."""
    lang = page_language(path, prefixes)
    pre = prefixes.get(lang, "/")
    if pre != "/" and (path == pre or path.startswith(pre + "/")):
        path = path[len(pre):] or "/"
    return path.rstrip("/") or "/"


def brand_name(home: X.Page, pages: list[X.Page]) -> tuple[str, list[str]]:
    """نامِ برند: پسوندِ مشترکِ عنوانِ صفحه‌ها («صفحه | نام») که با بخشِ اولِ عنوانِ خانه یکی است؛ وگرنه ``og:site_name``، JSON-LD، بخشِ اولِ عنوانِ خانه.

    ⇒ (نام، فهرستِ نامزدها به ترتیبِ اعتماد)."""
    cands: list[str] = []
    if home.og.get("site_name"):
        cands.append(home.og["site_name"])
    for d in home.jsonld:
        if d.get("@type") in ("Organization", "Store", "LocalBusiness", "WebSite", "Corporation") and d.get("name"):
            cands.append(X.clean_text(str(d["name"])))
    tail = Counter()
    for pg in pages:
        parts = TITLE_SPLIT.split(pg.title)
        if len(parts) >= 2:
            tail[parts[-1].strip()] += 1
    head = TITLE_SPLIT.split(home.title)[0].strip() if home.title else ""
    if tail:
        common, n = tail.most_common(1)[0]
        if n >= 3:
            cands.insert(0, common)
    if head:
        cands.append(head)
    if home.logo.get("alt"):
        cands.append(home.logo["alt"])
    cands = [c for c in dict.fromkeys(c for c in cands if c)]
    return (cands[0] if cands else ""), cands


def logo_colors(svg: str, css_vars: dict[str, str]) -> list[str]:
    """رنگ‌های لوگوی SVG (fill/stroke، با حلِ ``var(--x)`` از متغیرهای CSS) به ترتیبِ اولین دیدن."""
    out: list[str] = []
    for val in re.findall(r"(?:fill|stroke)=\"([^\"]+)\"", svg or ""):
        m = re.fullmatch(r"var\((--[\w-]+)(?:,[^)]*)?\)", val.strip())
        col = css_vars.get(m.group(1)) if m else (val.strip().lower() if re.fullmatch(r"#[0-9a-fA-F]{6}", val.strip()) else "")
        if col and col not in out:
            out.append(col)
    return out


def _sat(hexcol: str) -> float:
    """اشباعِ رنگِ هگز (۰ تا ۱)؛ برای جدا کردنِ رنگ‌های برند از خاکستری/مشکی."""
    r, g, b = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hsv(r, g, b)[1]


def brand_colors(css_vars: dict[str, str], theme_color: str, logo_cols: list[str]) -> dict:
    """رنگ‌های برند: اول رنگ‌های خودِ لوگو، بعد متغیرهای پرانرژیِ CSS (اشباع ≥ ۰٫۳۵)؛ رنگِ تیرهٔ ثابتِ سایت به‌عنوانِ «متن/زمینهٔ تیره» جدا نگه داشته می‌شود.

    ⇒ {primary, secondary, accent, dark, palette[≤۵]} (فقط آنچه در سایت دیده شد)."""
    pal: list[str] = list(logo_cols)
    for name, col in css_vars.items():
        if re.search(r"(primary|brand|main|accent|leaf|water|gold|green|blue|orange|red|yellow)", name, re.I) and not re.search(r"(dark|deep|ink|soft|light|line|paper)", name, re.I):
            if _sat(col) >= 0.35 and col not in pal:
                pal.append(col)
    dark = ""
    for rx in (r"(^|[-_])ink$", r"(^|[-_])(night|dark|text|foreground)$"):          # اول «مرکبِ متن» (--color-ink)، بعد نام‌های «تیره»؛ نه هر چیزی که «dark» داخلش باشد (leaf-dark سبزِ تیره است)
        dark = next((col for name, col in css_vars.items() if re.search(rx, name, re.I) and _sat(col) < 0.8 and sum(int(col[i:i + 2], 16) for i in (1, 3, 5)) < 300), "")
        if dark:
            break
    dark = dark or (theme_color.lower() if re.fullmatch(r"#[0-9a-fA-F]{6}", theme_color or "") else "")
    out = {"palette": pal[:5], "dark": dark}
    for key, col in zip(("primary", "secondary", "accent"), pal):
        out[key] = col
    return out


def resolve_svg_vars(svg: str, css_vars: dict[str, str], ink: str = "#10303b") -> str:
    """در SVG ِ لوگو ``var(--x)`` را با مقدارِ هگزِ همان متغیر و ``currentColor`` را با رنگِ تیره جایگزین می‌کند (تا بیرون از سایت هم درست دیده شود)."""
    def sub(m):
        """جایگزینِ یک var(...)"""
        return css_vars.get(m.group(1), m.group(2) or ink)
    s = re.sub(r"var\((--[\w-]+)(?:\s*,\s*([^)]+))?\)", sub, svg)
    return s.replace("currentColor", ink).replace("currentcolor", ink)


def _gallery(page: X.Page) -> list[dict]:
    """عکس‌های محصول: گالری (وگرنه عکس‌های محتوا)، بدونِ تکرارِ همان عکس در اندازه‌های دیگر، حداکثر ``MAX_GALLERY``."""
    pick = [i for i in page.images if i.where == "gallery"] or [i for i in page.images if i.where == "content" and (i.width >= 200 or not i.width)]
    seen, out = set(), []
    for im in pick:
        k = X.image_key(im.url)
        if k in seen:
            continue
        seen.add(k)
        out.append({"url": im.url, "alt": im.alt, "width": im.width, "height": im.height})
        if len(out) >= MAX_GALLERY:
            break
    return out


def _product_attrs(variants: list[dict]) -> dict[str, str]:
    """از ستون‌های جدولِ سایزها برای هر ستون «مقدارهای دیده‌شده» را می‌سازد (حداکثر ``MAX_VALUES`` مقدار؛ همه از خودِ جدول)."""
    cols: dict[str, list[str]] = {}
    for v in variants:
        for k, val in v["attrs"].items():
            vals = cols.setdefault(k, [])
            if val not in vals:
                vals.append(val)
    out = {}
    for k, vals in cols.items():
        shown = vals[:MAX_VALUES]
        out[k] = "، ".join(shown) + (" …" if len(vals) > MAX_VALUES else "")
    return out


def _product_from_page(pg: X.Page, root_names: set[str]) -> dict | None:
    """یک صفحه اگر محصول بود dict برمی‌گرداند: جدولِ دارای ستونِ کد یا JSON-LD ِ Product؛ وگرنه None."""
    variants = X.variants_from_tables(pg)
    ld = next((d for d in pg.jsonld if str(d.get("@type")) in ("Product", "ProductGroup")), None)
    if not variants and ld is None:
        return None
    name = pg.h1 or (X.clean_text(str(ld.get("name"))) if ld else "") or TITLE_SPLIT.split(pg.title)[0]
    crumbs = [(t, u) for t, u in pg.breadcrumbs]
    cats = [(t, u) for t, u in crumbs[:-1] if t.strip().lower() not in root_names and u]
    price = None
    if ld is not None:
        offer = ld.get("offers")
        offer = offer[0] if isinstance(offer, list) and offer else offer
        if isinstance(offer, dict):
            price = X.parse_number(str(offer.get("price") or ""))
    desc = X.clean_text(str(ld.get("description"))) if ld and ld.get("description") else ""
    return {
        "url": pg.url, "name": name, "category_path": [{"name": t, "url": u} for t, u in cats],
        "description": desc, "meta_description": pg.description, "paragraphs": pg.paragraphs[:6], "images": _gallery(pg), "variants": variants,
        "attributes": _product_attrs(variants), "price": price, "sku": (str(ld.get("sku")) if ld and ld.get("sku") else ""),
    }


def _missing(site: dict, products: list[dict], pages: list[X.Page], index: dict, home_texts: list[str]) -> list[dict]:
    """فهرستِ آنچه در سایت پیدا نشد (برای مالک): هر ردیف {key, text} با متنِ فارسی؛ فقط چیزهایی که واقعاً نبودند."""
    out: list[dict] = []

    def add(key: str, text: str) -> None:
        """یک ردیفِ «نیست» می‌افزاید."""
        out.append({"key": key, "text": text})

    all_lines = " ".join(l for pg in pages for l in pg.lines + pg.footer_lines)
    if products and not any(p["price"] or any(v["price"] for v in p["variants"]) for p in products):
        add("prices", "هیچ قیمتی در سایت منتشر نشده (قیمت با استعلام یا حسابِ همکار است)؛ در NM قیمتِ محصول‌ها خالی ماند و چیزی از خود ننوشتیم.")
    if not any(ABOUT_WORDS.search(pg.url) or ABOUT_WORDS.search(pg.h1) for pg in pages):
        add("about", "صفحهٔ «دربارهٔ ما / داستانِ شرکت» نیست؛ تاریخچه، بنیان‌گذار و تعدادِ کارکنان از سایت درنیامد.")
    if not site["contact"]["address"]:
        add("address", "نشانیِ پستیِ کارخانه/دفتر در سایت نیست.")
    if not site["contact"]["emails"]:
        add("email", "ایمیلی در سایت نیست.")
    if not site["contact"]["socials"]:
        add("socials", "پیوندِ شبکه‌های اجتماعی (اینستاگرام، تلگرام، لینکدین…) در سایت نیست.")
    if not CERT_WORDS.search(all_lines):
        add("certificates", "گواهی، استاندارد یا نشانِ کیفیت (مثلاً ISO یا استانداردِ ملی) در متنِ سایت نیامده؛ در محتوا هم ادعایی از این دست نیامد.")
    if not WARRANTY_WORDS.search(all_lines):
        add("warranty", "شرایطِ گارانتی/ضمانت و بازگشتِ کالا در سایت نیست.")
    if not any(p["description"] or p["meta_description"] for p in products):
        add("descriptions", "محصول‌ها توضیحِ متنیِ جدا ندارند (فقط نام، عکس و جدولِ سایز/کد)؛ کاربردِ هر کالا باید از مالک پرسیده شود.")
    if not any(pg.videos for pg in pages):
        add("videos", "ویدیوی ثابتی در صفحه‌ها نیست (فقط انیمیشنِ داخلِ صفحهٔ اصلی)؛ ویدیوی واقعیِ کارخانه/نصب را مالک باید بدهد.")
    if not any(pg.documents for pg in pages):
        add("documents", "فایلِ کاتالوگِ قابلِ دانلود (PDF) در پیوندهای صفحه‌ها نیست؛ اگر سایت کاتالوگِ جدا (صفحهٔ دیجیتال یا اپ) دارد از راهِ خزشِ صفحه‌ها خوانده نمی‌شود.")
    no_img = [p["name"] for p in products if not p["images"]]
    if no_img:
        add("product_images", f"{len(no_img)} محصول عکس ندارند (مثلاً «{no_img[0]}»).")
    if not any(re.search(r"(موجود|stock|in stock)", l) and re.search(r"\d", l) for l in home_texts):
        add("stock", "موجودیِ انبار در سایت نیست (باید استعلام شود)؛ در NM هیچ مقدارِ موجودی ثبت نشد.")
    add("persian_name", "نامِ فارسیِ برند در سایت نیست (در همهٔ زبان‌ها «" + (site["name"] or "") + "» لاتین نوشته شده)؛ تلفظِ فارسیِ آن برای صدا را مالک باید تأیید کند (بریفِ ورود یا بخشِ «تلفظ» در پروفایلِ برند).")
    failed = [u for u, r in index.get("pages", {}).items() if r.get("status") not in (200,)]
    if failed:
        add("failed_pages", f"{len(failed)} صفحه هنگامِ خزش گرفته نشد (خطا یا ۴۰۴)؛ برای دوباره‌امتحان‌کردن ورود را با «ادامه» اجرا کنید.")
    left = (index.get("stats") or {}).get("left_in_queue")
    if left:
        add("crawl_cap", f"خزش به سقفِ صفحه رسید و {left} نشانی در صف مانده؛ ورود را با سقفِ بالاتر دوباره اجرا کنید.")
    return out


def build_snapshot(crawl_dir: Path, *, primary_lang: str = "") -> dict:
    """از پوشهٔ خزش snapshot می‌سازد. ورودی: crawl_dir، primary_lang (خالی ⇒ زبانِ ریشه). خروجی: dict (نگاه کنید به docstring ِ ماژول)."""
    crawl_dir = Path(crawl_dir)
    index, pages = load_pages(crawl_dir)
    prefixes: dict[str, str] = index.get("languages") or {}
    start = index.get("start_url") or ""
    by_url = {p.url: p for p in pages}
    home = by_url.get(start) or next(iter(pages), None)
    if home is None:
        raise ValueError("هیچ صفحه‌ای در پوشهٔ خزش نیست.")
    primary = primary_lang or next((l for l, pre in prefixes.items() if pre == "/"), "") or home.lang
    for pg in pages:
        pg.lang = page_language(up.urlsplit(pg.url).path or "/", prefixes) or pg.lang
    main_pages = [p for p in pages if p.lang == primary or not prefixes]
    alt_by_path: dict[str, dict[str, X.Page]] = {}
    for p in pages:
        if prefixes and p.lang != primary:
            alt_by_path.setdefault(strip_lang(up.urlsplit(p.url).path, prefixes), {})[p.lang] = p

    # --- دانلودشده‌های ثابت: CSS برای رنگ‌ها
    css_vars: dict[str, str] = {}
    for url, rec in (index.get("assets") or {}).items():
        if rec.get("file", "").endswith(".css"):
            css_vars.update(X.parse_stylesheet_vars((crawl_dir / "assets" / rec["file"]).read_text(encoding="utf-8", errors="replace")))

    name, name_cands = brand_name(home, main_pages)
    title_parts = TITLE_SPLIT.split(home.title)
    headline = home.h1
    lead = next((l for l in home.lines if l != headline and len(l) > 25 and not re.search(r"^\d", l)), "")
    description = home.description or (title_parts[1].strip() if len(title_parts) > 1 else "") or lead
    footer_tagline = next((l for l in home.footer_lines if len(l.split()) >= 2 and not re.search(r"[\d@]", l) and l.lower() != name.lower()), "")

    contact: dict = {"phones": [], "emails": [], "whatsapp": [], "socials": {}, "address": ""}
    for pg in main_pages:
        c = pg.contacts
        for k in ("phones", "emails", "whatsapp"):
            for v in c.get(k, []):
                if v not in contact[k]:
                    contact[k].append(v)
        for k, v in c.get("socials", {}).items():
            contact["socials"].setdefault(k, v)
        contact["address"] = contact["address"] or c.get("address", "")
    phone_text = next((l for l in home.footer_lines if re.search(r"\d{3,}", X.to_ascii_digits(l)) and len(l) < 24), "")

    logo = dict(home.logo)
    if logo.get("kind") == "svg":
        logo["svg"] = resolve_svg_vars(logo["svg"], css_vars)
    lcols = logo_colors(home.logo.get("svg", ""), css_vars) if logo.get("kind") == "svg" else []
    colors = brand_colors(css_vars, home.theme_color, lcols)

    # --- محصول‌ها و دسته‌ها
    root_names = {n.lower() for n in X.ROOT_CRUMBS}
    products: list[dict] = []
    for pg in main_pages:
        prod = _product_from_page(pg, root_names)
        if prod is None:
            continue
        rel = strip_lang(up.urlsplit(pg.url).path, prefixes)
        prod["id"] = rel.rsplit("/", 1)[-1]
        prod["names"] = {l: ap.h1 for l, ap in (alt_by_path.get(rel) or {}).items() if ap.h1}
        prod["category_names"] = {}
        products.append(prod)
    para_count = Counter(t for p in products for t in set(p["paragraphs"]))
    for p in products:                                                # متنِ تکراری در صفحه‌های محصول (راهنمای جدول و …) توضیحِ محصول نیست
        own = [t for t in p["paragraphs"] if para_count[t] < 3]
        p["description"] = p["description"] or (own[0] if own else "")
        p.pop("paragraphs", None)
    cat_pages = {p.url: p for p in main_pages if p.url not in {x["url"] for x in products}}
    categories: dict[str, dict] = {}
    for prod in products:
        parent_url = ""
        for depth, c in enumerate(prod["category_path"]):
            cat = categories.setdefault(c["url"], {"url": c["url"], "name": c["name"], "parent": parent_url, "depth": depth, "names": {}, "stats": [], "image": "", "products": 0})
            parent_url = c["url"]
        if prod["category_path"]:
            categories[prod["category_path"][-1]["url"]]["products"] += 1
    for url, cat in categories.items():
        cp = cat_pages.get(url)
        if cp is not None:
            cat["stats"] = cp.stats
            cat["description"] = cp.description
            cat["image"] = next((t["image"] for t in cp.tiles if t.get("image")), "")
        rel = strip_lang(up.urlsplit(url).path, prefixes)
        for l, ap in (alt_by_path.get(rel) or {}).items():
            if ap.h1:
                cat["names"][l] = ap.h1
    for prod in products:
        if prod["category_path"]:
            prod["category_names"] = categories[prod["category_path"][-1]["url"]]["names"]

    # --- متن‌های دانش: پرسش‌وپاسخ، مراحل، صفحه‌های محتوایی
    skip = {p["url"] for p in products} | set(categories)
    faq, steps, info_pages = [], [], []
    for pg in main_pages:
        if pg.url in skip:
            continue
        for q, a in pg.faq:
            if (q, a) not in faq:
                faq.append((q, a))
        for t, d in pg.steps:
            if (t, d) not in steps:
                steps.append((t, d))
        if len(pg.lines) >= 3 and pg.h1 and pg.url != home.url:
            info_pages.append({"url": pg.url, "title": pg.h1, "description": pg.description, "lines": pg.lines[:60]})

    site = {
        "name": name, "name_candidates": name_cands, "headline": headline, "lead": lead, "description": description, "footer_tagline": footer_tagline,
        "lang": primary, "title": home.title, "theme_color": home.theme_color, "contact": {**contact, "phone_display": phone_text},
        "logo": logo, "colors": colors, "css_color_vars": css_vars, "nav": [{"text": t, "url": u} for t, u in home.nav][:12],
        "icons": home.icons, "stylesheets": home.stylesheets, "og_image": home.og.get("image", ""),
        "languages": sorted(prefixes) if prefixes else [primary],
    }
    snap = {
        "version": 1, "source": {"url": start, "host": host_key(start), "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "pages": len(pages),
                                 "stats": index.get("stats", {}), "robots": index.get("robots", {})},
        "site": site, "categories": sorted(categories.values(), key=lambda c: (c["depth"], -c["products"], c["name"])), "products": products,
        "texts": {"faq": [{"q": q, "a": a} for q, a in faq], "steps": [{"title": t, "text": d} for t, d in steps], "pages": info_pages[:20],
                  "home_lines": home.lines[:80]},
    }
    snap["missing"] = _missing(site, products, pages, index, home.lines)
    snap["counts"] = {"categories": len(categories), "products": len(products), "variants": sum(len(p["variants"]) for p in products),
                      "images": sum(len(p["images"]) for p in products), "faq": len(faq), "steps": len(steps)}
    return snap


def wanted_assets(snap: dict) -> list[str]:
    """نشانی‌های فایلِ ثابتی که ورود لازم دارد: CSS (برای رنگ)، لوگو/آیکن، عکس‌های محصول و (فقط در snapshotِ کامل) دسته. ⇒ فهرستِ یکتا به ترتیبِ اهمیت.

    snapshotِ سبک (``lean.slim_snapshot``) فقط عکسِ محصول‌های انتخاب‌شده را دارد؛ پس فقط همان‌ها گرفته می‌شود، نه صدها عکسِ بقیه."""
    out: list[str] = []

    def add(u: str) -> None:
        """نشانیِ معتبر و تکراری‌نبوده را می‌افزاید."""
        u = normalize_url(u or "")
        if u and u not in out:
            out.append(u)

    for u in snap["site"].get("stylesheets", []):
        add(u)
    if snap["site"]["logo"].get("kind") == "img":
        add(snap["site"]["logo"].get("url", ""))
    for u in snap["site"].get("icons", [])[:3]:
        add(u)
    add(snap["site"].get("og_image", ""))
    if not snap.get("lean"):                                          # ورودِ سبک عکسِ دسته را نمی‌خواهد (فقط عکسِ محصولِ مهم)
        for c in snap["categories"]:
            add(c.get("image", ""))
    for p in snap["products"]:
        for im in p["images"]:
            add(im["url"])
    return out
