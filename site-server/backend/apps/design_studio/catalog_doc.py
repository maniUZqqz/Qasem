"""سندِ کاتالوگ: ساختِ خودکارِ صفحه‌ها از محصولات، ساختنِ صحنه، و «چک‌لیستِ چاپخانه» (همان چک‌لیستِ راهنمای فایل‌ها).

سند (data):
    {"v": 1, "kind": "catalog", "settings": {...catalog_pages.DEFAULTS...}, "products": [snapshot...], "pages": [spec...], "meta": {...}}
spec صفحه: {"id": "p1", "type": "grid", ..., "overrides": {شناسهٔ عنصر: {...}}, "extra": [عنصر...], "notes": ""}
"""
from __future__ import annotations

import math

from . import brand, catalog_pages as cp, images, products as prod, scene, typeset

KIND = "catalog"
MAX_PAGES = 120
LOGO_REF = "logo"
#: کمترین شمارِ بخشِ داخلی برای داشتنِ صفحهٔ فهرست
MIN_TOC = 5


class StoreInfo:
    """هرچه صحنه از فروشگاه لازم دارد (بی‌نیاز از دیتابیس؛ برای آزمون و نمونه‌ها ساخته می‌شود)."""

    def __init__(self, name: str = "", kit: dict | None = None, contacts: list | None = None, has_logo: bool = False, persona: dict | None = None, store=None):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: name='', kit=None, contacts=None, has_logo=False, persona=None, store=None.
        """
        self.name = name
        self.kit = kit
        self.contacts = contacts or []
        self.has_logo = has_logo
        self.persona = persona or {}
        self.store = store

    @classmethod
    def from_store(cls, store, settings: dict | None = None) -> "StoreInfo":
        """ذخیرهٔ «from»

        ورودی: store, settings=None؛ خروجی: 'StoreInfo'.
        """
        k = brand.kit(store, settings)
        return cls(name=k["name"] or store.name, kit=k, contacts=brand.contacts(store), has_logo=k["has_logo"], persona=k["persona"], store=store)

    def kit_for(self, settings: dict) -> dict:
        """کیتِ برندِ فروشگاه را برمی‌گرداند؛ اگر فروشگاه نباشد از تنظیمات (settings) یک کیتِ پیش‌فرض می‌سازد.

        ورودی: settings؛ خروجی: dict.
        """
        if self.store is not None:
            return brand.kit(self.store, settings)
        return self.kit or brand.kit(None, settings)


def _jalali_season(now=None) -> str:
    """فصلِ شمسیِ تاریخِ now (یا امروز) را به‌صورتِ متن برمی‌گرداند.

    ورودی: now=None؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: default_pages؛ فایل‌های دیگر: design_studio/deck_doc.py.
    """
    import datetime as dt

    try:
        from apps.common.versioning import gregorian_to_jalali

        d = now or dt.date.today()
        jy, jm, _ = gregorian_to_jalali(d.year, d.month, d.day)
        season = ("بهار", "تابستان", "پاییز", "زمستان")[(jm - 1) // 3]
        return f"{season} {jy}"
    except Exception:  # noqa: BLE001
        return ""


def new_page_id(data: dict) -> str:
    """ایجادِ «page id»

    ورودی: data؛ خروجی: str.
    """
    used = {p.get("id") for p in data.get("pages", [])}
    n = len(used) + 1
    while f"p{n}" in used:
        n += 1
    return f"p{n}"


def about_extras(info: "StoreInfo", items: list[dict], about: list[str], *, samples: bool = False, reach_line: bool = True) -> list[str]:
    """جمله‌های واقعیِ تکمیلیِ صفحهٔ/اسلایدِ «دربارهٔ…» از دادهٔ ثبت‌شده: مخاطب، گروه‌های کالا (با شمارِ محصول)، نمونهٔ کالاها (``samples``) و راهِ سفارش؛ جمله‌ای که از پیش در
    ``about`` هست تکرار نمی‌شود. ``reach_line=False`` ⇒ بی جملهٔ راهِ سفارش (صفحهٔ کاتالوگ خودش کادرِ سفارش دارد).

    چرا (۱۲/۰۶): «دربارهٔ…» دو جمله داشت و نیمی از صفحه خالی بود. هیچ ادعای تازه‌ای ساخته نمی‌شود؛ فقط چیزی که در پروفایل، دستهٔ محصولات و تماسِ فروشگاه ثبت است."""
    persona = info.persona or {}
    have = " ".join(about)
    out: list[str] = []
    aud = str(persona.get("audience") or "").strip()
    if aud and aud not in have:
        out.append(f"برای چه کسانی: {aud}")                         # «مخاطب» واژهٔ برگهٔ برند است، نه حرفی که به مشتری می‌زنند
    cats: dict[str, int] = {}
    for p in items:
        if p.get("category"):
            cats[p["category"]] = cats.get(p["category"], 0) + 1
    if len(cats) >= 2:
        top = sorted(cats.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
        out.append("دسته‌های کالا: " + "، ".join(name for name, _n in top))
    if samples and len(items) >= 2:
        out.append("از جمله: " + "، ".join(typeset.clean_text(p["name"], 50) for p in items[:4]))
    reach = next((c for c in (info.contacts or []) if c.get("kind") in ("whatsapp", "phone") and c.get("value")), None)
    if reach and reach_line:                                        # کاتالوگی که قیمتِ همهٔ کالاها را چاپ کرده نباید بنویسد «قیمت با استعلام» (چغر، ۱۴۰۵/۱۰/۰۵)
        out.append(f"{prod.order_lead(items)}؛ {reach['label']}: {reach['value']}")
    return [x for x in out if x not in have]


def _about_stats(items: list[dict], s: dict) -> list[dict]:
    """سه عددِ واقعیِ این کاتالوگ برای صفحهٔ «دربارهٔ ما»: شمارِ خانواده‌ها، گروه‌ها و ردیف‌های جدولِ سایز و کد (از دادهٔ ثبت‌شدهٔ محصول‌ها)؛ چیزی ساخته نمی‌شود."""
    fam = len(items)
    cats = len({p.get("category") for p in items if p.get("category")})
    rows = 0
    for p in items:
        tb = prod.size_table(p)
        rows += tb["total"] if tb else 0
    mode = s.get("digits", "fa")
    out = [{"value": typeset.digits(str(fam), mode), "label": "خانوادهٔ کالا در این کاتالوگ"}] if fam >= 2 else []        # «۱ خانوادهٔ کالا» چیزی نمی‌گوید
    if cats >= 2:
        out.append({"value": typeset.digits(str(cats), mode), "label": "گروهِ کالا"})
    if rows >= 2:                                          # «۱ ردیفِ جدول» هم برای مشتری عدد نیست (کاتالوگِ یک‌کالاییِ ۱۴۰۵/۱۰/۰۹)
        out.append({"value": typeset.digits(f"{rows:,}".replace(",", "٬"), mode), "label": "ردیفِ جدولِ سایز و کد"})
    return out[:3]


def _about_pictures(info: "StoreInfo", items: list[dict], src, cover: str) -> list[str]:
    """تا سه عکسِ واقعی برای جای خالیِ صفحهٔ «دربارهٔ ما»: عکسِ متمایزِ کالاها؛ فروشگاهِ خدماتی که عکسِ کالا ندارد ⇒ صحنه‌های دیگرِ شخصیتِ برندش (نه همان عکسِ جلد)."""
    pics = prod.distinct_images([p for p in items if not p.get("image_fallback")], src)
    if len(pics) >= 2:
        return pics[:3]
    vis = prod.brand_visuals(info.store) if info.store is not None else {}
    used = {cover, *(p["images"][0] for p in items if p.get("images"))}
    return (pics + [r for k in ("wide", "square", "portrait") for r in vis.get(k, []) if r not in used])[:2] or [r for r in [cover] if r]


def default_pages(items: list[dict], settings: dict, info: StoreInfo, options: dict, src: images.ImageSource | None = None) -> list[dict]:
    """محصولات ⇒ فهرستِ صفحه‌ها: جلد، فهرست، دربارهٔ ما، محصولِ ویژه، شبکه، فهرستِ قیمت، لوک‌بوک، صفحه‌های اضافه، پشتِ جلد."""
    s = {**cp.DEFAULTS, **settings}
    opts = options or {}
    cols, rows = int(s.get("grid_cols") or 2), int(s.get("grid_rows") or 3)
    pages: list[dict] = []

    def add(**spec) -> dict:
        """افزودن (متدِ «add»)

        ورودی: **spec؛ خروجی: dict.
        """
        spec["id"] = f"p{len(pages) + 1}"
        pages.append(spec)
        return spec

    first_img = next((i["images"][0] for i in items if i.get("images")), "")
    add(type="cover", image=opts.get("cover_image", first_img), title=s.get("title", ""), subtitle=s.get("subtitle", ""), date_text=s.get("date_text") or _jalali_season())
    if opts.get("toc", True):
        add(type="toc")
    about = opts.get("about")
    if about is None:
        # «گروه‌های کالا در سایت: …» فهرستِ بلندِ شمارهاست و در صفحه‌های محصول/جدول می‌آید؛ در صفحهٔ «دربارهٔ ما» خوانا نیست
        about = [ln.strip() for ln in (info.persona.get("about") or "").split("\n") if ln.strip() and not ln.strip().startswith("گروه‌های کالا")][:4]
    if about and opts.get("with_about", True):
        add(type="text", title=f"دربارهٔ {info.name}" if info.name else "دربارهٔ ما", kicker="معرفی", paragraphs=(about + about_extras(info, items, about, samples=True, reach_line=False))[:6],
            stats=_about_stats(items, s), pictures=_about_pictures(info, items, src, opts.get("cover_image", first_img)))
    for ex in opts.get("pre_pages", []):
        add(**{k: v for k, v in ex.items() if k != "id"})
    by_id = {p["id"]: p for p in items}
    featured = [i for i in (opts.get("featured") or []) if i in by_id]
    for pid in featured[:4]:
        add(type="hero", product=pid)
    layout = opts.get("layout", "mix")
    rest = [p for p in items if p["id"] not in featured or layout == "grid_all"]
    cats: dict[str, list[dict]] = {}
    for p in rest:
        cats.setdefault(p.get("category") or "", []).append(p)
    multi = len([c for c in cats if c]) >= 2
    per = max(1, cols * rows)
    for cat, group in cats.items():
        title = cat or "محصولات"
        if multi and opts.get("dividers", False):
            add(type="divider", title=title, subtitle=f"{typeset.digits(str(len(group)), s['digits'])} محصول")
        if layout in ("mix", "grid", "grid_all", "hero_first"):
            for i in range(0, len(group), per):
                chunk = group[i:i + per]
                add(type="grid", title=title if i == 0 else f"{title} (ادامه)", cols=cols, rows=rows, products=[p["id"] for p in chunk])
        if opts.get("size_tables", True) and layout != "list":
            for p in group:                                   # «هر کالا با جدولِ سایز و کد»: برای هر خانوادهٔ دارای جدولِ ثبت‌شده یک (یا چند) صفحه
                for k in range(cp.table_pages(p) if len((prod.size_table(p) or {"rows": []})["rows"]) > 1 else 0):   # جدولِ یک‌ردیفه همان مشخصاتِ کارت است
                    add(type="size_table", product=p["id"], start=k * cp.TABLE_ROWS, count=cp.TABLE_ROWS, **({"title": f"{p['name']} (ادامه)"} if k else {}))
        if layout == "list":
            for i in range(0, len(group), 12):
                add(type="price_list", title=title, products=[p["id"] for p in group[i:i + 12]])
    if layout == "mix" and s.get("show_prices", True) and len(items) >= 4:
        shown = [p for p in items if p.get("price") is not None]
        for i in range(0, len(shown), 12):
            add(type="price_list", title="فهرستِ قیمت", products=[p["id"] for p in shown[i:i + 12]],
                note="قیمت‌ها همان مقدارِ ثبت‌شده در فروشگاه است.")
    if opts.get("lookbook", True):
        refs = prod.lookbook_images(items, src, 4) if src is not None else []        # فقط عکسِ پرجزئیات و پُر (نه لولهٔ باریکِ وسطِ کادرِ سفید یا عکسِ ریز)
        if len(refs) >= 3:
            names = {r: next((p["name"] for p in items if r in p.get("images", [])), "") for r in refs}
            add(type="lookbook", title="نگاهِ نزدیک", images=refs[:4], captions=[names[r] for r in refs[:4]])
    for ex in opts.get("extra_pages", []):
        add(**{k: v for k, v in ex.items() if k != "id"})
    add(type="back", title=info.name, text=opts.get("back_text", ""), **({"contacts": opts["back_contacts"]} if opts.get("back_contacts") else {}))
    if sum(1 for p in pages if p["type"] not in ("cover", "toc", "divider", "back")) < MIN_TOC and not opts.get("force_toc"):
        pages = [p for p in pages if p["type"] != "toc"]             # کاتالوگِ چهار پنج صفحه‌ای فهرست نمی‌خواهد؛ یک صفحهٔ تقریباً خالی می‌شد
        for i, p in enumerate(pages, 1):
            p["id"] = f"p{i}"
    return pages[:MAX_PAGES]


def new_doc(info: StoreInfo, items: list[dict], settings: dict | None = None, options: dict | None = None, src: images.ImageSource | None = None) -> dict:
    """ایجادِ «doc»

    ورودی: info, items, settings=None, options=None, src=None؛ خروجی: dict.
    فراخوانی می‌کند: default_pages.
    """
    s = {**cp.DEFAULTS, **(settings or {})}
    if not s.get("title"):
        s["title"] = info.name
    return {"v": 1, "kind": KIND, "settings": s, "products": items, "pages": default_pages(items, s, info, options or {}, src), "meta": {"built_for": info.name}}


def _table_page_missing(sp: dict, items: dict[int, dict]) -> bool:
    """آیا این صفحهٔ «ادامهٔ جدولِ سایز و کد» ردیفی برای نشان‌دادن ندارد؟ ورودی: sp (مشخصهٔ صفحه)، items (محصول‌ها به شناسه)؛ خروجی: bool.

    فقط صفحهٔ ادامه (``start`` > ۰) را کنار می‌گذارد؛ وقتی جدولِ محصول بعد از دورریختنِ سطرِ ناقص کوتاه‌تر شده (۲۵ ⇒ ۲۴ ردیف) صفحهٔ دومِ تهی چاپ نشود.
    """
    start = int(sp.get("start") or 0)
    if sp.get("type") != "size_table" or start <= 0:
        return False
    try:
        tb = prod.size_table(items.get(int(sp.get("product") or 0)) or {})
    except (TypeError, ValueError):
        return False
    return bool(tb) and start >= len(tb["rows"])


def sync_table_pages(data: dict) -> int:
    """صفحه‌های «جدولِ سایز و کد»ِ سند را با جدولِ فعلیِ محصول‌ها هم‌گام می‌کند (پس از «به‌روزرسانیِ محصولات» یا اصلاحِ جدول).

    ورودی: data (دادهٔ سندِ کاتالوگ، درجا ویرایش می‌شود)؛ خروجی: شمارِ صفحه‌هایی که افزوده یا حذف شد.
    قاعده: برای محصولی که سند برایش دست‌کم یک صفحهٔ جدول دارد، صفحه‌های لازم (``table_pages``) پشتِ سرِ هم می‌آیند؛ صفحهٔ اضافه حذف و صفحهٔ کم‌شده
    (جدول بلندتر شد) بعد از آخرین صفحهٔ همان محصول افزوده می‌شود. محصولی که سند برایش جدول نداشت (جدول‌ها خاموش بود) جدول نمی‌گیرد.
    """
    import re

    items = {int(p["id"]): p for p in data.get("products", []) if str(p.get("id", "")).isdigit()}
    pages = [sp for sp in (data.get("pages") or []) if isinstance(sp, dict)]
    want = {pid: cp.table_pages(p) for pid, p in items.items()}
    changed = 0
    kept: list[dict] = []
    have: dict[int, set[int]] = {}
    for sp in pages:
        if sp.get("type") == "size_table" and str(sp.get("product", "")).isdigit():
            pid, k = int(sp["product"]), int(sp.get("start") or 0) // max(1, cp.TABLE_ROWS)
            if k >= want.get(pid, 0):
                changed += 1
                continue
            have.setdefault(pid, set()).add(k)
        kept.append(sp)
    nums = [int(m.group(1)) for sp in kept if (m := re.match(r"^p(\d+)$", str(sp.get("id") or "")))]
    nxt = max(nums, default=0)
    for pid, got in have.items():
        last = max((i for i, sp in enumerate(kept) if sp.get("type") == "size_table" and str(sp.get("product")) == str(pid)), default=None)
        for k in range(want.get(pid, 0)):
            if k in got or last is None:
                continue
            nxt += 1
            spec = {"id": f"p{nxt}", "type": "size_table", "product": pid, "start": k * cp.TABLE_ROWS, "count": cp.TABLE_ROWS}
            if k:
                spec["title"] = f"{items[pid]['name']} (ادامه)"
            kept.insert(last + 1, spec)
            last += 1
            changed += 1
    if changed:
        if isinstance(data.get("pages"), list):
            data["pages"][:] = kept                       # درجا: فهرستی که فراخواننده نگه داشته معتبر می‌ماند
        else:
            data["pages"] = kept
    return changed


# ───────────────────────────── ساختنِ صحنه

def build_scene(data: dict, info: StoreInfo, src: images.ImageSource | None = None) -> dict:
    """ساختنِ «scene»

    ورودی: data, info, src=None؛ خروجی: dict.
    صفحهٔ ادامهٔ جدولِ سایز و کدی که دیگر ردیفی ندارد (جدول کوتاه‌تر شده) ساخته نمی‌شود.
    """
    s = {**cp.DEFAULTS, **(data.get("settings") or {})}
    kit = info.kit_for(s)
    items = {int(p["id"]): p for p in data.get("products", [])}
    specs = [p for p in data.get("pages", []) if isinstance(p, dict) and p.get("type") in cp.PAGE_TYPES and not _table_page_missing(p, items)][:MAX_PAGES]
    ctx = cp.Ctx(s, kit, items, info.name, info.contacts, total=len(specs), has_logo=info.has_logo, src=src)
    ctx.toc = [{"id": sp["id"], "index": i, "title": cp.page_title(sp, ctx)} for i, sp in enumerate(specs)
               if sp["type"] not in ("cover", "toc", "divider") and not (sp["type"] == "size_table" and int(sp.get("start") or 0) > 0)]
    pages = []
    for i, sp in enumerate(specs):
        ctx.index = i
        page = cp.build_page(sp, ctx)
        page["section"] = sp["type"]
        pages.append(scene.finalize_page(page, digits_mode=s.get("digits", "fa")))
    return {"kind": KIND, "unit": "mm", "pages": pages, "settings": s, "palette": kit["palette"], "fonts": kit["fonts"], "rtl": True,
            "toc": [{"id": t["id"], "title": t["title"], "index": t["index"]} for t in ctx.toc]}


def bookmarks(sc: dict) -> list[tuple[str, int, int]]:
    """فهرستِ نشانک‌های (bookmark) PDF را از صفحه‌های صحنه می‌سازد: (عنوان، شمارهٔ صفحه، سطح).

    ورودی: sc؛ خروجی: list[tuple[str, int, int]].
    فراخوانی‌شده از: فایل‌های دیگر: design_studio/exports.py.
    """
    out = []
    for i, p in enumerate(sc["pages"]):
        if p.get("section") in ("cover",):
            out.append((p["name"] or "جلد", i, 0))
        elif p.get("section") not in ("toc",):
            out.append((p["name"], i, 0))
        else:
            out.append((p["name"], i, 0))
    return out


# ───────────────────────────── چک‌لیستِ چاپخانه

def image_dpi(sc: dict, src: images.ImageSource) -> list[dict]:
    """dpi ِ مؤثرِ هر عکس در اندازهٔ چاپ (برای قاعدهٔ «دست‌کم ۳۰۰ dpi»)."""
    out = []
    for p in sc["pages"]:
        for e in p["elements"]:
            if e["type"] != "image" or e.get("role") == "logo" or e["w"] <= 0 or e["h"] <= 0:
                continue
            size = src.size(e.get("src", ""))
            if not size:
                out.append({"page": p["id"], "el": e["id"], "dpi": 0, "missing": True})
                continue
            crop, dest = images.fit_rect(size[0], size[1], e["w"], e["h"], e.get("fit", "cover"), e.get("focus"))
            w_in = (dest[2] / 25.4)
            dpi = (crop[2] - crop[0]) / w_in if w_in > 0 else 0
            out.append({"page": p["id"], "el": e["id"], "dpi": int(round(dpi)), "missing": False, "w_mm": round(e["w"], 1)})
    return out


def empty_pages(data: dict, sc: dict) -> list[dict]:
    """صفحه‌هایی که بی‌هیچ محتوا چاپ می‌شوند: «محصولِ ویژه» بدونِ محصول، «لوک‌بوک» بدونِ عکس، شبکه/فهرستِ قیمت بدونِ محصول، گام‌ها و متنِ خالی.
    ⇒ [{id, name, type, why}]. صفحه‌ای که کاربر خودش عنصر به آن افزوده خالی حساب نمی‌شود."""
    known = set()
    for p in data.get("products", []):
        try:
            known.add(int(p["id"]))
        except (KeyError, TypeError, ValueError):
            continue

    def has_product(v) -> bool:
        """بررسیِ داشتنِ «product» (خروجی True/False)

        ورودی: v؛ خروجی: bool.
        """
        try:
            return int(v) in known
        except (TypeError, ValueError):
            return False

    specs = {sp.get("id"): sp for sp in data.get("pages", []) if isinstance(sp, dict)}
    out = []
    for pg in sc["pages"]:
        sp = specs.get(pg.get("id")) or {}
        if sp.get("extra"):
            continue
        t = pg.get("type") or sp.get("type")
        why = ""
        if t == "hero" and not has_product(sp.get("product")):
            why = "محصولی برایش انتخاب نشده"
        elif t == "lookbook" and not [r for r in (sp.get("images") or []) if r]:
            why = "عکسی ندارد"
        elif t in ("grid", "price_list") and not any(has_product(v) for v in (sp.get("products") or [])):
            why = "محصولی ندارد"
        elif t == "size_table" and not (has_product(sp.get("product")) and prod.size_table(next((p for p in data.get("products", []) if str(p.get("id")) == str(sp.get("product"))), {}))):
            why = "جدولِ سایز و کدی برای این محصول ثبت نشده"
        elif t == "steps" and not [s for s in (sp.get("steps") or []) if isinstance(s, dict) and (s.get("title") or s.get("text"))]:
            why = "گامی ندارد"
        elif t == "text" and not (sp.get("image") or [x for x in (sp.get("paragraphs") or []) if str(x).strip()]):
            why = "متن و عکسی ندارد"
        elif not any(e.get("role") != "decor" for e in pg.get("elements", [])):
            why = "چیزی روی صفحه نیست"
        if why:
            out.append({"id": pg.get("id"), "name": pg.get("name") or str(pg.get("id")), "type": t, "why": why})
    return out


def preflight(data: dict, sc: dict, src: images.ImageSource) -> list[dict]:
    """⇒ چک‌لیست: [{key، level: ok|warn|info، title، detail}] — هر مورد معادلِ یک خطِ «چک‌لیستِ فایلِ کاتالوگ برای چاپخانه» ِ راهنما."""
    s = sc["settings"]
    W, H = sc["pages"][0]["w"], sc["pages"][0]["h"]
    n = len(sc["pages"])
    out: list[dict] = []

    def add(key, level, title, detail=""):
        """افزودن (متدِ «add»)

        ورودی: key, level, title, detail=''.
        """
        out.append({"key": key, "level": level, "title": title, "detail": detail})

    fa = lambda v: typeset.digits(str(v), "fa")  # noqa: E731
    add("size", "ok", f"اندازهٔ صفحه {s.get('page_size', 'A4')} ({fa(int(W))}×{fa(int(H))} میلی‌متر)", "")
    bleed = float(s.get("bleed", 0))
    add("bleed", "ok" if bleed >= 3 else "warn", f"خونریزی {fa(bleed)} میلی‌متر از هر طرف", "" if bleed >= 3 else "بیشتر چاپخانه‌ها فایلِ بدونِ خونریزیِ ۳ میلی‌متر را قبول نمی‌کنند.")
    add("marks", "ok", "علامتِ برش (Crop marks) در «PDF چاپی»", "")
    dp = image_dpi(sc, src)
    low = [d for d in dp if not d["missing"] and 0 < d["dpi"] < 300]
    miss = [d for d in dp if d["missing"]]
    if miss:
        add("missing", "warn", f"{fa(len(miss))} عکس پیدا نشد", "جای عکسِ گم‌شده خالی (طوسی) می‌ماند؛ عکس را دوباره انتخاب کنید.")
    if low:
        worst = min(d["dpi"] for d in low)
        add("dpi", "warn", f"{fa(len(low))} عکس کمتر از ۳۰۰ dpi دارد (کمترین {fa(worst)})", "برای چاپِ تیز عکسِ بزرگ‌تر بگذارید؛ برای مشاهدهٔ روی صفحه مشکلی نیست.")
    else:
        add("dpi", "ok", "عکس‌ها دست‌کم ۳۰۰ dpi در اندازهٔ چاپ‌اند", "" if dp else "عکسی در کاتالوگ نیست.")
    add("fonts", "ok", "فونت‌ها به منحنی (Outline) تبدیل می‌شوند", "چاپخانه نیازی به نصبِ فونت ندارد؛ متن در «PDF چاپی» انتخاب‌پذیر نیست (در «PDF نمایشی» متنِ قابل‌جست‌وجو و کپی هست).")
    add("color", "info", "رنگ‌ها RGB‌اند", "CMYK و PDF/X واقعی را چاپخانه از همین PDF می‌سازد؛ اگر چیز دیگری خواست از او بپرسید.")
    safe = 5.0
    bad_safe = []
    for p in sc["pages"]:
        for e in p["elements"]:
            if e["type"] == "text" and e.get("text", "").strip() and not e.get("role") in ("decor",):
                if e["x"] < safe - 0.01 or e["y"] < safe - 0.01 or e["x"] + e["w"] > p["w"] - safe + 0.01 or e["y"] + e["h"] > p["h"] - safe + 0.01:
                    bad_safe.append(p["name"])
                    break
    add("safe", "ok" if not bad_safe else "warn", "متن‌ها دست‌کم ۵ میلی‌متر از لبهٔ برش فاصله دارند" if not bad_safe else f"متنِ نزدیک به لبه در {fa(len(bad_safe))} صفحه",
        "" if not bad_safe else "، ".join(bad_safe[:4]))
    over = [p["name"] for p in sc["pages"] for e in p["elements"] if scene.text_problem(e)]
    add("overflow", "ok" if not over else "warn", "هیچ متنی بریده یا سرریز نشده" if not over else f"{fa(len(over))} متن بیش از جعبه‌اش بود (کوتاه یا بریده شد)",
        "" if not over else "، ".join(sorted(set(over))[:4]))
    empt = empty_pages(data, sc)
    add("empty", "ok" if not empt else "warn", "هیچ صفحهٔ خالی نیست" if not empt else f"{fa(len(empt))} صفحه خالی است و سفید چاپ می‌شود",
        "" if not empt else "؛ ".join(f"«{e['name']}» ({e['why']})" for e in empt[:4]) + " — محصول یا عکس را اضافه کنید، یا صفحه را حذف کنید.")
    add("single", "ok", "صفحه‌ها تکی‌اند (نه دوتایی/Spread)", "")
    add("mult4", "ok" if n % 4 == 0 else "info", f"تعداد صفحه‌ها {fa(n)}" + (" (مضرب ۴)" if n % 4 == 0 else ""),
        "" if n % 4 == 0 else "برای کاتالوگِ منگنه‌ای تعدادِ صفحه باید مضرب ۴ باشد (۸، ۱۲، ۱۶…). با «افزودنِ صفحهٔ یادداشت» تکمیل کنید.")
    no_price = [p["name"] for p in data.get("products", []) if p.get("price") is None]
    if s.get("show_prices", True) and no_price:
        add("prices", "info", f"{fa(len(no_price))} محصول قیمتِ ثبت‌شده ندارد", "برای این محصولات قیمتی نوشته نمی‌شود.")
    return out
