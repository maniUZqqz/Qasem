"""سندِ ارائه (اسلاید): پیش‌نویسِ قاعده‌ای از محصولات و واقعیت‌های واقعی، پیش‌نویسِ هوش مصنوعی (با نگهبانِ عددِ ساختگی)، ساختنِ صحنه و بازبینی.

سند (data): {"v":1,"kind":"deck","settings":{…deck_slides.DEFAULTS…},"products":[…],"facts":[{value,label,source}],"brief":"","slides":[spec…],"meta":{}}
«واقعیت» (fact) فقط از دادهٔ ثبت‌شده یا از چیزی می‌آید که کاربر با منبعش وارد کرده؛ آمارِ بدونِ منبع در بازبینی هشدار می‌گیرد.
"""
from __future__ import annotations

from services.ai.away import away
from . import ai as ai_mod, brand, deck_slides as ds, guard, images, scene, typeset
from .catalog_doc import StoreInfo, _jalali_season, about_extras

KIND = "deck"
MAX_SLIDES = 40
MAX_ITEMS = 8


def short_name(name: str, limit: int = 40) -> str:
    """نامِ محصول برای «منبع»ِ یک آمار: بریدنِ بلند در مرزِ واژه، بی‌پرانتزِ نیمه‌باز و با «…»؛ هرگز وسطِ واژه یا وسطِ پرانتز نمی‌برد."""
    t = typeset.clean_text(name, 400)
    if len(t) <= limit:
        return t
    cut = t[:limit]
    if not t[limit].isspace() and " " in cut:                    # وسطِ واژه ⇒ تا مرزِ واژهٔ پیشین
        cut = cut.rsplit(" ", 1)[0]
    for o, c in (("(", ")"), ("[", "]"), ("«", "»")):            # برشِ وسطِ پرانتز یا گیومه ⇒ از بازکننده به بعد کنار برود
        while cut.count(o) > cut.count(c):
            cut = cut[:cut.rfind(o)]
    cut = cut.rstrip(" ،,-–—:؛;")
    return (cut or t[:limit].rstrip()) + "…"


#: آمارِ خودکاری که در فروشگاهِ چندمحصولی به‌تنهایی اسلاید نمی‌سازد
_THIN_FACTS = {"محصولِ ثبت‌شده در فروشگاه", "کم‌ترین قیمتِ ثبت‌شده", "بیشترین قیمتِ ثبت‌شده"}


def auto_facts(items: list[dict], digits: str = "fa", totals: dict | None = None) -> list[dict]:
    """واقعیت‌های قابلِ‌اثباتِ فروشگاه: تعدادِ محصول و بازهٔ قیمتِ ثبت‌شده.

    ``totals`` = {families، variants، groups} از آمارِ اعلام‌شدهٔ خودِ سایت (``products.site_totals``؛ فروشگاهِ ساخته‌شده با «ورودِ سبک از سایت»): آن‌گاه همین عددها می‌آید
    (۱۸۷ خانواده، ۲٬۰۹۳ کدِ کالا، ۶ گروه) نه شمارِ محصولِ ثبت‌شده در NM (۴۸ و ۱٬۶۱۰)؛ منبع «آمارِ اعلام‌شدهٔ سایت» است (۱۲/۰۶)."""
    from . import products as prod

    out = []
    rows = sum((prod.size_table(p) or {}).get("total", 0) for p in items)
    if totals and totals.get("families"):
        src = "آمارِ اعلام‌شدهٔ خودِ سایت (گروه‌های کالا)"
        out.append({"value": typeset.digits(str(int(totals["families"])), digits), "label": "خانوادهٔ کالا (هر کدام با جدولِ سایز)", "source": src})
        if totals.get("variants"):
            out.append({"value": typeset.digits(f"{int(totals['variants']):,}".replace(",", "٬"), digits), "label": "کدِ کالا (ردیفِ جدولِ سایز و کد)", "source": src})
        if int(totals.get("groups") or 0) >= 2:
            out.append({"value": typeset.digits(str(int(totals["groups"])), digits), "label": "گروهِ اصلیِ کالا", "source": src})
    elif len(items) >= 2 and rows >= 2:                               # فروشگاهِ جدولِ سایز: «خانواده» و «کدِ کالا»ی واقعیِ سایت، نه شمارِ داخلیِ محصولِ NM
        out.append({"value": typeset.digits(str(len(items)), digits), "label": "خانوادهٔ کالا (هر کدام با جدولِ سایز)", "source": "جدولِ سایز و کدِ هر محصول (سایت)"})
        out.append({"value": typeset.digits(f"{rows:,}".replace(",", "٬"), digits), "label": "ردیفِ جدولِ سایز و کد", "source": "جدولِ سایز و کدِ هر محصول (سایت)"})
    elif len(items) >= 2:                              # یک کالا «آمار» نیست؛ کارتِ «۱ محصول» جای خالیِ اسلاید را هم نمی‌گیرد
        out.append({"value": typeset.digits(str(len(items)), digits), "label": "محصولِ ثبت‌شده در فروشگاه", "source": "فهرستِ محصولاتِ فروشگاه (پنل)"})
    priced = [p for p in items if p.get("price") and p["price"] > 0]
    if len(priced) >= 2:
        lo = min(priced, key=lambda p: p["price"])
        hi = max(priced, key=lambda p: p["price"])
        if lo["price"] != hi["price"]:
            out.append({"value": typeset.price_text(lo["price"], lo.get("currency", "IRT"), digits), "label": "کم‌ترین قیمتِ ثبت‌شده", "source": f"قیمتِ ثبت‌شدهٔ «{short_name(lo['name'])}»"})
            out.append({"value": typeset.price_text(hi["price"], hi.get("currency", "IRT"), digits), "label": "بیشترین قیمتِ ثبت‌شده", "source": f"قیمتِ ثبت‌شدهٔ «{short_name(hi['name'])}»"})
    return out


def _sentences(text: str, n: int = 4) -> list[str]:
    """متن را به جمله‌ها می‌شکند و حداکثر n جملهٔ اول را برمی‌گرداند.

    ورودی: text, n=4؛ خروجی: list[str].
    """
    import re

    parts = [p.strip() for p in re.split(r"(?<=[.!؟?])\s+|\n+", text or "") if p.strip()]
    return parts[:n]


def rule_slides(info: StoreInfo, items: list[dict], settings: dict, options: dict, facts: list[dict], brief: str = "") -> list[dict]:
    """بدونِ هوش مصنوعی: اسلایدهایی که فقط از دادهٔ واقعی ساخته می‌شوند."""
    from . import products as prod

    s = {**ds.DEFAULTS, **settings}
    opts = options or {}
    persona = info.persona or {}
    slides: list[dict] = []

    def add(**spec):
        """افزودن (متدِ «add»)

        ورودی: **spec.
        """
        spec["id"] = f"s{len(slides) + 1}"
        slides.append(spec)

    about = _sentences("\n".join(ln for ln in str(persona.get("about", "")).splitlines() if not ln.strip().startswith("گروه‌های کالا")), 4)
    sub = opts.get("subtitle") or (_sentences(brief, 1) or about[:1] or [""])[0]
    add(type="title", title=s.get("title") or info.name, subtitle=sub, date=opts.get("date") or _jalali_season(), kicker=opts.get("kicker", ""),
        image=opts.get("cover_image", next((p["images"][0] for p in items if p.get("images")), "")), notes=_note_title(persona))      # عکسِ واقعیِ کالا روی اسلایدِ اول
    by_id = {p["id"]: p for p in items}
    featured = [i for i in (opts.get("featured") or []) if i in by_id]
    n_prod = int(opts.get("products_count", 3))
    chosen = featured[:n_prod] or [p["id"] for p in sorted((p for p in items if p.get("images") or p.get("short")), key=lambda p: -(p.get("price") or 0))][:n_prod]
    steps = [x for x in (opts.get("steps") or []) if isinstance(x, dict)]
    team = [x for x in (opts.get("team") or []) if isinstance(x, dict)]
    fact_rows = [f for f in (facts or []) if f.get("value") and f.get("label") and f.get("source")][:4]
    if len(items) < 5 and all(f["label"] in _THIN_FACTS for f in fact_rows):
        fact_rows = []                                              # «۲ محصول، کم‌ترین و بیشترین قیمت» خبری برای تماشاگر ندارد؛ قیمت‌ها در اسلایدِ محصول و مقایسه هست
    agenda_titles: list[str] = []
    if about:
        agenda_titles.append(f"دربارهٔ {info.name}" if info.name else "معرفی")
    for pid in chosen:
        agenda_titles.append(by_id[pid]["name"])
    comparable = len(chosen) >= 2 and _comparable([by_id[pid] for pid in chosen[:3]])
    if comparable:
        agenda_titles.append("مقایسه")
    if fact_rows:
        agenda_titles.append("در یک نگاه")
    if steps:
        agenda_titles.append(opts.get("steps_title") or "گام‌ها")
    if team:
        agenda_titles.append("تیم")
    if len(agenda_titles) >= 3:                                      # ارائهٔ سه چهار اسلایدی فهرست نمی‌خواهد
        add(type="agenda", title="در این ارائه", items=[t[:60] for t in agenda_titles][:8], notes="مسیرِ ارائه را در ده ثانیه بگو و بگذر.")
    if about:
        add(type="text", title=f"دربارهٔ {info.name}" if info.name else "معرفی", bullets=(about + about_extras(info, items, about))[:6], notes=_note_text(persona))
    for pid in chosen:
        p = by_id[pid]
        add(type="product", product=pid, notes=_note_product(p, s))
    if comparable:
        cols = _comparison_columns([by_id[pid] for pid in chosen[:3]])
        for c, pid in zip(cols, chosen[:3]):
            c.update(product=pid, highlight=pid == chosen[0])
        add(type="comparison", title="مقایسه", items=cols, notes="فقط تفاوت‌های ثبت‌شده را بگو؛ چیزی اضافه نکن.")
    if fact_rows:
        add(type="stats", title="در یک نگاه", items=fact_rows, notes="منبعِ هر عدد زیرِ همان نوشته شده است؛ اگر پرسیدند همان را بگو.")
    if steps:
        add(type="timeline", title=opts.get("steps_title") or "گام‌ها", steps=steps[:6], notes="گام‌ها را به ترتیب و کوتاه بگو.")
    if team:
        add(type="team", title="تیم", members=team[:6], notes="")
    cta = opts.get("cta") or {}
    contact = next((c for c in (info.contacts or []) if c.get("kind") in ("website", "telegram", "instagram")), None)
    reach = next((c for c in (info.contacts or []) if c.get("kind") in ("whatsapp", "phone") and c.get("value")), None)
    default_text = f"{prod.order_lead(items)}؛ {reach['label']}: {reach['value']}" if reach else ""
    add(type="cta", title=cta.get("title") or "گام بعدی با ما", text=cta.get("text") or default_text, button=cta.get("button") or (contact["value"] if contact else ""),
        link=cta.get("link") or ((contact or {}).get("href") or ""), note=cta.get("note", ""), notes="دعوتِ نهایی را یک جمله بگو و منتظرِ پرسش بمان.")
    return slides[:MAX_SLIDES]


#: ویژگی‌هایی که در مقایسه معنایی ندارند (نامِ انگلیسی، نشانیِ سایت، قیمتِ استعلامی، شمارِ سایز، نمونه کد، گروه)
_SKIP_ATTR = ("نام (", "name (", "قیمت و موجودی", "نشانی در سایت", "تعداد سایز", "نمونه کد کالا", "گروه کالا", "وزن")


def _comparable(products: list[dict]) -> bool:
    """آیا کنارِ هم گذاشتنِ این کالاها برای خریدار معنا دارد؟ هم‌گروه باشند یا دست‌کم دو مشخصهٔ مشترک داشته باشند (آبپاش در برابرِ اتصالِ لوله مقایسه نیست)."""
    from . import products as prod

    if len({p.get("category") or "" for p in products}) == 1:
        return True
    keys = [{k for k, _ in prod.buyer_specs(p, 12, codes=False) if not k.startswith("تعدادِ سایز")} for p in products]
    return len(set.intersection(*keys)) >= 2


def _comparison_columns(products: list[dict]) -> list[dict]:
    """ستون‌های اسلایدِ «مقایسه»: فقط ویژگی‌هایی که بینِ ستون‌ها فرق دارد (و داخلی/انگلیسی/قیمتِ استعلامی نیست)؛ بی‌ویژگیِ تفاوت‌دار ⇒ توضیحِ کوتاهِ محصول. ⇒ [{points}]"""
    from . import products as prod

    rows: list[dict[str, str]] = []
    for p in products:
        rows.append({k: v for k, v in prod.buyer_specs(p, 12, codes=False) if not any(k.startswith(s) for s in (*_SKIP_ATTR, "تعدادِ سایز"))})
    shared = [k for k in (rows[0] if rows else {}) if all(k in r for r in rows)]
    diff = [k for k in shared if len({r[k] for r in rows}) > 1]      # اول ویژگیِ مشترکی که فرق دارد، بعد ویژگیِ ویژهٔ هر کدام؛ ویژگیِ یکسان در مقایسه حرفی ندارد
    cols = []
    for p, r in zip(products, rows):
        keys = (diff + [k for k in r if k not in shared]) or list(r)
        pts = [f"{k}: {typeset.clean_text(r[k], 90)}" for k in keys][:4] or ([prod.pitch(p, 170)] if p.get("short") or p.get("desc") else [])
        attrs = {str(k): str(v) for k, v in p.get("attrs", [])}
        extra = ([f"تعداد سایز و کد: {typeset.clean_text(attrs['تعداد سایز'], 20)}"] if attrs.get("تعداد سایز") and typeset.digits(attrs["تعداد سایز"], "en").strip() != "1" else []) + \
                ([f"نمونه کد: {prod.sample_codes(attrs['نمونه کد کالا'], 48)}"] if attrs.get("نمونه کد کالا") else []) + \
                ([f"گروه: {p['category']}"] if p.get("category") and len({q.get("category") for q in products}) > 1 else [])
        pts = (pts + [x for x in extra if x not in pts])[:5] if len(pts) < 4 else pts      # کارتِ تقریباً خالی با سایز/کد/گروهِ ثبت‌شده پر می‌شود (۱۲/۰۶)
        cols.append({"points": pts})
    return cols


def _note_title(persona: dict) -> str:
    """یادداشتِ اسلایدِ عنوان را از پرسونا (لحن و…) می‌سازد.

    ورودی: persona؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: rule_slides.
    """
    bits = []
    if persona.get("tone"):
        bits.append(f"لحنِ برند: {persona['tone']}")
    if persona.get("audience"):
        bits.append(f"مخاطب: {persona['audience']}")
    return "\n".join(bits)


def _note_text(persona: dict) -> str:
    """متنِ «note»

    ورودی: persona؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: rule_slides.
    """
    return f"توضیحِ ثبت‌شدهٔ فروشگاه: {persona['about']}" if persona.get("about") else ""


def _note_product(p: dict, s: dict) -> str:
    """یادداشتِ اسلایدِ محصول را از توضیحِ کوتاهِ محصول می‌سازد.

    ورودی: p, s؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: rule_slides.
    """
    bits = []
    if p.get("desc") or p.get("short"):
        bits.append(f"توضیحِ ثبت‌شده: {p.get('desc') or p.get('short')}"[:600])
    price = typeset.price_text(p.get("price"), p.get("currency", "IRT"), s.get("digits", "fa"), s.get("zero_price_label", "رایگان"))
    if price:
        bits.append(f"قیمتِ ثبت‌شده: {price}")
    return "\n".join(bits)


# ───────────────────────────── هوش مصنوعی

SYSTEM = ("تو دستیارِ نوشتنِ ارائهٔ فارسیِ یک کسب‌وکارِ ایرانی هستی. فقط JSON معتبر برگردان. "
          "هرگز قیمت، آمار، درصد، نظرِ مشتری، نامِ آدم یا ادعایی نساز که در دادهٔ داده‌شده نیست. "
          "فقط از «شناسهٔ محصول»‌های داده‌شده استفاده کن. لحنِ برند را رعایت کن.")


def build_prompt(info: StoreInfo, items: list[dict], facts: list[dict], brief: str, settings: dict, max_slides: int = 9) -> str:
    """ساختنِ «prompt»

    ورودی: info, items, facts, brief, settings, max_slides=9؛ خروجی: str.
    """
    persona = info.persona or {}
    prods = [{"id": p["id"], "name": p["name"], "price": typeset.price_text(p.get("price"), p.get("currency", "IRT"), "fa", settings.get("zero_price_label", "رایگان")),
              "short": (p.get("short") or "")[:200]} for p in items[:12]]
    payload = {"store": info.name, "about": persona.get("about", "")[:700], "audience": persona.get("audience", ""), "tone": persona.get("tone", "") or persona.get("voice", ""),
               "brief": brief[:600], "products": prods, "facts": [{"value": f["value"], "label": f["label"], "source": f["source"]} for f in facts[:8]]}
    import json

    return ("برای ارائه‌ای کوتاه (حداکثر %d اسلاید) پیش‌نویس بنویس. نوعِ اسلاید فقط یکی از: title, agenda, text, product, comparison, stats, timeline, cta.\n"
            "قالبِ خروجی: {\"slides\":[{\"type\":\"title\",\"title\":\"…\",\"subtitle\":\"…\",\"notes\":\"…\"},{\"type\":\"agenda\",\"items\":[\"…\"],\"notes\":\"…\"},"
            "{\"type\":\"text\",\"title\":\"…\",\"bullets\":[\"…\"]},{\"type\":\"product\",\"product\":<id>,\"text\":\"…\",\"points\":[\"…\"],\"notes\":\"…\"},"
            "{\"type\":\"comparison\",\"items\":[{\"product\":<id>,\"points\":[\"…\"]}]},{\"type\":\"stats\",\"items\":[{\"value\":\"…\",\"label\":\"…\",\"source\":\"…\"}]},"
            "{\"type\":\"timeline\",\"steps\":[{\"title\":\"…\",\"text\":\"…\"}]},{\"type\":\"cta\",\"title\":\"…\",\"text\":\"…\",\"button\":\"…\"}]}\n"
            "قواعد: عددها فقط از «facts» یا قیمتِ محصول‌ها؛ هر آمار با «source». یادداشتِ گوینده (notes) برای هر اسلاید یک تا سه جملهٔ کوتاه.\n"
            "دادهٔ واقعی:\n%s" % (max_slides, json.dumps(payload, ensure_ascii=False)))


def clean_ai(parsed, items: list[dict], facts: list[dict], brief: str, info: StoreInfo, settings: dict, options: dict | None = None) -> list[dict]:
    """JSON ِ مدل ⇒ فهرستِ اسلایدِ تمیز (نوع، شناسهٔ محصول و عددها وارسی می‌شود)."""
    opts = options or {}
    rows = parsed.get("slides") if isinstance(parsed, dict) else None
    if not isinstance(rows, list):
        return []
    by_id = {p["id"]: p for p in items}
    persona = info.persona or {}
    allowed = guard.corpus_numbers(
        brief, persona.get("about"), persona.get("audience"), info.name,
        *[f"{p['name']} {p.get('short', '')} {p.get('desc', '')} {p.get('price', '')} {' '.join(f'{k} {v}' for k, v in p.get('attrs', []))}" for p in items],
        *[f"{f.get('value', '')} {f.get('label', '')}" for f in facts])
    out: list[dict] = []

    def txt(v, n=200):
        """متنِ خروجیِ هوش مصنوعی را پاک و کوتاه می‌کند؛ عددِ ساختگی (خارج از مجاز) ⇒ رشتهٔ خالی.

        ورودی: v, n=200؛ خروجی: str.
        """
        v = typeset.clean_text(v, n)
        return "" if guard.unsupported(v, allowed) else v

    for r in rows[:MAX_SLIDES]:
        if not isinstance(r, dict) or r.get("type") not in ds.SLIDE_TYPES or r["type"] in ("team", "image", "section"):
            continue
        t = r["type"]
        sp: dict = {"type": t, "notes": txt(r.get("notes"), 500)}
        if t == "title":
            sp.update(title=txt(r.get("title"), 90) or info.name, subtitle=txt(r.get("subtitle"), 160))
        elif t == "agenda":
            sp.update(title="در این ارائه", items=[txt(x, 60) for x in (r.get("items") or [])[:8] if txt(x, 60)])
            if not sp["items"]:
                continue
        elif t == "text":
            sp.update(title=txt(r.get("title"), 80), bullets=[txt(x, 200) for x in (r.get("bullets") or [])[:6] if txt(x, 200)])
            if not sp["bullets"]:
                continue
        elif t == "product":
            try:
                pid = int(r.get("product"))
            except (TypeError, ValueError):
                continue
            if pid not in by_id:
                continue
            sp.update(product=pid, title="", text=txt(r.get("text"), 240), points=[txt(x, 70) for x in (r.get("points") or [])[:4] if txt(x, 70)])
        elif t == "comparison":
            cols = []
            for it in (r.get("items") or [])[:3]:
                try:
                    pid = int(it.get("product"))
                except (TypeError, ValueError, AttributeError):
                    continue
                if pid in by_id:
                    cols.append({"product": pid, "points": [txt(x, 80) for x in (it.get("points") or [])[:5] if txt(x, 80)], "highlight": not cols})
            if len(cols) < 2:
                continue
            sp.update(title=txt(r.get("title"), 60) or "مقایسه", items=cols)
        elif t == "stats":
            real = {(f["value"], f["label"]) for f in facts}
            rows2 = []
            for it in (r.get("items") or [])[:4]:
                if not isinstance(it, dict):
                    continue
                v, lab, srcx = typeset.clean_text(it.get("value"), 30), typeset.clean_text(it.get("label"), 80), typeset.clean_text(it.get("source"), 100)
                if not (v and lab and srcx) or guard.unsupported(f"{v} {lab}", allowed):
                    continue
                rows2.append({"value": v, "label": lab, "source": srcx})
            if not rows2:
                continue
            sp.update(title=txt(r.get("title"), 60) or "در یک نگاه", items=rows2)
        elif t == "timeline":
            st = [{"title": txt(x.get("title"), 40), "text": txt(x.get("text"), 160)} for x in (r.get("steps") or [])[:6] if isinstance(x, dict)]
            st = [x for x in st if x["title"]]
            if len(st) < 2:
                continue
            sp.update(title=txt(r.get("title"), 60) or "گام‌ها", steps=st)
        elif t == "cta":
            sp.update(title=txt(r.get("title"), 80) or "گام بعدی با ما", text=txt(r.get("text"), 160), button=txt(r.get("button"), 40), link="", note="")
        out.append(sp)
    for i, sp in enumerate(out, 1):
        sp["id"] = f"s{i}"
    return out


def new_deck(info: StoreInfo, items: list[dict], settings: dict | None = None, options: dict | None = None, *, brief: str = "", use_ai: bool = False,
             facts: list[dict] | None = None, store=None, ask=None) -> tuple[dict, dict]:
    """⇒ (data, ai). ai = {used، via: ai|rules، message}. شکستِ هوش مصنوعی ⇒ پیش‌نویسِ قاعده‌ای + دلیلِ فارسی (هرگز خطا)."""
    s = {**ds.DEFAULTS, **(settings or {})}
    if not s.get("title"):
        s["title"] = info.name
    fct = [f for f in (facts or []) if isinstance(f, dict)]
    if not fct:
        from . import products as prod

        fct = auto_facts(items, s.get("digits", "fa"), totals=prod.site_totals(store) if store is not None else None)
    slides = rule_slides(info, items, s, options or {}, fct, brief)
    ai = {"used": False, "via": "rules", "message": ""}
    if use_ai:
        try:
            asker = ask or (lambda prompt, system: ai_mod.default_ask(store, prompt, system, lambda d: (isinstance(d, dict) and isinstance(d.get("slides"), list) and bool(d["slides"]), ["slides خالی است"])))
            parsed, meta = asker(build_prompt(info, items, fct, brief, s), SYSTEM)
            drafted = clean_ai(parsed, items, fct, brief, info, s, options)
            if len(drafted) >= 3:
                # عنوان و پایانِ قطعی از قاعده‌ها می‌ماند اگر مدل نداد
                if drafted[0]["type"] != "title":
                    drafted.insert(0, slides[0])
                if drafted[-1]["type"] != "cta":
                    drafted.append(slides[-1])
                for i, sp in enumerate(drafted, 1):
                    sp["id"] = f"s{i}"
                slides = drafted[:MAX_SLIDES]
                ai = {"used": True, "via": "ai", "message": "پیش‌نویس را هوش مصنوعی نوشت؛ همهٔ عددها با دادهٔ واقعی سنجیده شد.", "model": (meta or {}).get("label", "")}
            else:
                ai["message"] = "پاسخِ هوش مصنوعی قابلِ‌استفاده نبود؛ پیش‌نویسِ قاعده‌ای ساخته شد."
        except ai_mod.AIUnavailable as exc:
            ai["message"] = away(exc) + "؛ پیش‌نویس با قاعده‌های آماده ساخته شد."
            ai["parkable"] = bool(getattr(exc, "parkable", False))        # با صبر درست می‌شود ⇒ view «در صف» می‌گذارد (compute.deferred)
        except Exception as exc:  # noqa: BLE001
            ai["message"] = f"هوش مصنوعی ناموفق بود ({exc.__class__.__name__}); پیش‌نویس با قاعده‌های آماده ساخته شد."
    data = {"v": 1, "kind": KIND, "settings": s, "products": items, "facts": fct, "brief": brief[:1200], "slides": slides, "meta": {"built_for": info.name, "ai": ai}}
    return data, ai


# ───────────────────────────── صحنه و بازبینی

def build_scene(data: dict, info: StoreInfo, src: images.ImageSource | None = None) -> dict:
    """ساختنِ «scene»

    ورودی: data, info, src=None؛ خروجی: dict.
    """
    s = {**ds.DEFAULTS, **(data.get("settings") or {})}
    kit = info.kit_for(s)
    items = {int(p["id"]): p for p in data.get("products", [])}
    ctx = ds.Ctx(s, kit, items, info.name, info.contacts, info.has_logo, src=src)
    specs = [sp for sp in data.get("slides", []) if isinstance(sp, dict) and sp.get("type") in ds.SLIDE_TYPES][:MAX_SLIDES]
    ctx.total = len(specs)
    pages = []
    for i, sp in enumerate(specs):
        ctx.index = i
        pages.append(scene.finalize_page(ds.build_slide(sp, ctx), digits_mode=s.get("digits", "fa")))
    return {"kind": KIND, "unit": "px", "pages": pages, "settings": s, "palette": kit["palette"], "fonts": kit["fonts"], "rtl": True}


def review(data: dict, sc: dict) -> list[dict]:
    """بازبینیِ ارائه: جای‌گیرِ پرنشده، آمارِ بی‌منبع، اسلایدِ بی‌یادداشت، متنِ بریده."""
    out: list[dict] = []
    fa = lambda v: typeset.digits(str(v), "fa")  # noqa: E731

    def add(key, level, title, detail=""):
        """افزودن (متدِ «add»)

        ورودی: key, level, title, detail=''.
        """
        out.append({"key": key, "level": level, "title": title, "detail": detail})

    phs = [p["name"] for p in sc["pages"] if any(e.get("ph") for e in p["elements"])]
    add("placeholders", "ok" if not phs else "warn", "همهٔ جای‌گیرها پر شده" if not phs else f"{fa(len(phs))} اسلاید هنوز جای‌گیرِ خالی دارد", "" if not phs else "، ".join(phs[:5]))
    nosrc = []
    for sp in data.get("slides", []):
        if sp.get("type") == "stats":
            for it in sp.get("items") or []:
                if isinstance(it, dict) and not str(it.get("source") or "").strip():
                    nosrc.append(str(it.get("label") or it.get("value") or ""))
    add("stats_source", "ok" if not nosrc else "warn", "هر آمار منبع دارد" if not nosrc else f"{fa(len(nosrc))} آمار بدونِ منبع است", "" if not nosrc else "آمارِ بی‌منبع را حذف کنید یا منبعش را بنویسید.")
    nonote = [p["name"] for p in sc["pages"] if not (p.get("notes") or "").strip() and p.get("type") not in ("section", "image")]
    fd = int((data.get("meta") or {}).get("facts_dropped") or 0)
    if fd:
        names = [str(x) for x in ((data.get("meta") or {}).get("facts_dropped_labels") or []) if x]
        add("facts_dropped", "warn", f"{fa(fd)} عددِ بدونِ منبع یا ناقص کنار گذاشته شد",
            ("«" + "»، «".join(names[:4]) + "» — " if names else "") + "هر عددِ ارائه باید برچسب و منبع داشته باشد؛ در اسلایدِ «آمار» با منبعش اضافه‌اش کنید.")
    add("notes", "ok" if not nonote else "info", "هر اسلاید یادداشتِ گوینده دارد" if not nonote else f"{fa(len(nonote))} اسلاید یادداشتِ گوینده ندارد", "")
    over = [p["name"] for p in sc["pages"] for e in p["elements"] if scene.text_problem(e)]
    add("overflow", "ok" if not over else "warn", "هیچ متنی بریده نشده" if not over else f"{fa(len(over))} متن بیش از جعبه‌اش بود", "" if not over else "، ".join(sorted(set(over))[:4]))
    add("count", "ok" if len(sc["pages"]) <= 20 else "info", f"{fa(len(sc['pages']))} اسلاید", "")
    return out


def deferred_deck(store, *, doc_id: int, brief: str = "", options=None, rev: int = 0, _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): پیش‌نویسِ هوش مصنوعیِ اسلایدها. اگر طرح از زمانِ درخواست ویرایش نشده باشد (rev همان است) جایگزینِ پیش‌نویسِ قاعده‌ای می‌شود؛
    وگرنه ویرایشِ کاربر دست‌نخورده می‌ماند و فقط گفته می‌شود نسخهٔ هوش مصنوعی آماده بود."""
    from . import services
    from .models import DesignDoc

    doc = DesignDoc.objects.filter(store=store, pk=doc_id, kind="deck").first()
    if doc is None:
        return {"ai_used": True, "applied": False, "message": "طرح دیگر نیست.", "ai": {"used": True}}
    info = services.store_info(store, doc.data.get("settings") or {})
    items = doc.data.get("products") or []
    data, ai = new_deck(info, items, doc.data.get("settings"), options if isinstance(options, dict) else {}, brief=str(brief or "")[:1200], use_ai=True,
                        facts=doc.data.get("facts") or None, store=store)
    out = {"ai": ai, "ai_used": bool(ai.get("used")), "doc_id": doc.pk, "applied": False}
    if not ai.get("used"):
        return out
    if doc.rev == rev:
        doc.data["slides"] = data["slides"]
        doc.data["brief"] = data["brief"]
        doc.meta = {**(doc.meta or {}), "ai": ai}
        doc.rev += 1
        doc.save(update_fields=["data", "meta", "rev", "updated_at"])
        out.update(applied=True, message="پیش‌نویسِ هوش مصنوعی جایگزینِ پیش‌نویسِ آماده شد.")
    else:
        out["message"] = "پیش‌نویسِ هوش مصنوعی آماده بود ولی طرح بعد از درخواست ویرایش شده؛ برای نگه‌داشتنِ ویرایش‌هایتان اعمال نشد. دوباره «پیش‌نویس با هوش مصنوعی» را بزنید."
    return out
