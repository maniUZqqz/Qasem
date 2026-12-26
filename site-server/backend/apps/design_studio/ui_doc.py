"""سندِ طراحیِ UI/UX («Figma-lite» پیش از سایت‌ساز): فریم‌های دسکتاپ/تبلت/گوشی، قطعه‌های سایت‌ساز، توکن‌ها، پیوندِ نمونهٔ اولیه و «ساختِ سایت از این طرح».

سند (data): {"v":1,"kind":"ui","settings":{…ui_frames.DEFAULTS…},"frames":[{id,name,device,mode?,of?,children:[گره…],x,y}],"meta":{}}
گرهٔ بلوک همان بلوکِ سایت‌ساز است (id، type، props، style، children) با ``t: "block"``؛ پس تبدیل به سایت بی‌ضرر و دقیق است.
"""
from __future__ import annotations

import copy
import json
import re

from . import colors, fonts, images, products as prod, scene, typeset, ui_blocks as ub, ui_frames as uf

KIND = "ui"
MAX_FRAMES = 30
MAX_NODES = 300
#: بخش‌هایی که منوی سایتِ یک‌صفحه‌ای به آن‌ها می‌پرد: نامِ لنگر ⇒ نوشتهٔ منو
ANCHOR_FA = {"products": "محصولات", "features": "امکانات", "steps": "چطور شروع کنم", "order": "چطور سفارش بدهم", "faq": "پرسش‌ها", "contact": "تماس"}
LINK_KEYS = ("btn_link", "btn1_link", "link", "cta_link", "announce_link")


def new_id(prefix: str = "n") -> str:
    """ایجادِ «id»

    ورودی: prefix='n'؛ خروجی: str.
    """
    import uuid

    return prefix + uuid.uuid4().hex[:8]


def block_node(btype: str, **props) -> dict:
    """بلوکِ سایت‌ساز با مشخصه‌های پیش‌فرضِ خودش (از catalog.default_props) + t=block."""
    try:
        from apps.projects.builder.catalog import default_props

        p = default_props(btype)
    except Exception:  # noqa: BLE001
        p = {}
    p.update(props)
    node = {"id": new_id("b"), "t": "block", "type": btype, "props": p, "style": {}}
    if btype in ("section", "columns", "column"):
        node["children"] = []
    return node


def block_catalog() -> dict:
    """بلوک‌های قابلِ استفاده در طراحی (همان فهرستِ سایت‌ساز)؛ ⇒ {groups، blocks:[{type,label,group,fields,defaults}]}."""
    try:
        from apps.projects.builder import catalog

        cj = catalog.catalog_json()
        allowed = []
        for b in cj["blocks"]:
            if b.get("hidden") or b["type"] in ("column", "custom_html"):
                continue
            allowed.append({"type": b["type"], "label": b["label"], "group": b["group"], "hint": b.get("hint", ""), "fields": b.get("fields", []), "defaults": b.get("defaults", {}),
                            "category": b.get("category", ""), "scope": b.get("scope", [])})
        return {"groups": cj["groups"], "blocks": allowed, "components": cj.get("components", {})}
    except Exception:  # noqa: BLE001
        return {"groups": [], "blocks": [], "components": {}}


def _mark_blocks(node: dict) -> None:
    """علامت‌گذاریِ «blocks»

    ورودی: node؛ خروجی: None.
    فراخوانی‌شده از: همین فایل: _from_builder_blocks.
    """
    node["t"] = "block"
    for c in node.get("children") or []:
        if isinstance(c, dict):
            _mark_blocks(c)                                       # فرزندِ «بخش» هم بلوک است؛ بدونِ t فهرستِ لایه‌ها نامش را «undefined» می‌نوشت


def _from_builder_blocks(blocks: list[dict]) -> list[dict]:
    """بلوک‌های سایت‌ساز را به گره‌های فریمِ UI تبدیل می‌کند.

    ورودی: blocks؛ خروجی: list[dict].
    فراخوانی می‌کند: _mark_blocks.
    فراخوانی‌شده از: همین فایل: new_doc؛ آزمون‌ها.
    """
    out = []
    for b in blocks:
        nb = copy.deepcopy(b)
        _mark_blocks(nb)
        out.append(nb)
    return out


def _lines_for(info, pictures: bool = False) -> list[dict]:
    """خط‌های اصلیِ کالای فروشگاه (نام + «n خانواده، m کدِ کالا» از دادهٔ ثبت‌شده)؛ خطا یا بی‌محصول ⇒ []. ``pictures`` ⇒ عکسِ محصولِ شاخصِ هر خط هم می‌آید."""
    store = getattr(info, "store", None)
    if store is None:
        return []
    try:
        from apps.mktplan import lines

        return [{"name": ln["name"], "stats": lines.stats_text(ln), "url": ln.get("site_url", ""), "variants": ln.get("variants") or 0,
                 "image": _line_picture(store, ln) if pictures and ln.get("image_id") else ""} for ln in lines.top_lines(store, limit=9, light=not pictures)]
    except Exception:  # noqa: BLE001 — فقط برای پرکردنِ قالب است
        return []


def is_product_shop(info) -> bool:
    """فروشگاهِ کالا (دست‌کم ۳ خطِ محصولِ دارای محصول) است؟ آن‌گاه صفحهٔ فرود «فروشگاهی» (گروه‌های کالا، جدولِ سایز، استعلام) می‌شود، نه قالبِ عمومیِ SaaS (بسته‌ها و قیمتِ نمونه)."""
    return len(_lines_for(info)) >= 3


_LATIN_KASRA = re.compile(r"(?<=[A-Za-z0-9])[\u064b-\u0652]")          # حرکتِ چسبیده به حرف یا رقمِ لاتین


def _fit(text: str, limit: int) -> str:
    """متن را در ``limit`` نویسه جا می‌دهد: تا آخرین جملهٔ کامل، وگرنه تا آخرین واژهٔ کامل؛ هرگز وسطِ واژه بریده نمی‌شود («… مربیان ور» نمی‌شود)."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(t) <= limit:
        return t
    head = t[:limit + 1]
    ends = [m.end() for m in re.finditer(r"[.؟!](?=\s)", head)]
    if ends and ends[-1] >= limit * 0.4:
        return head[:ends[-1]].strip()
    comma = max(head.rfind("،"), head.rfind("؛"))
    if comma >= limit * 0.5:                                        # عبارتِ نیمه‌کاره نمی‌ماند («آبیاری، مستقیم» از «مستقیم از تولیدکننده»)
        return head[:comma].strip()
    return head.rsplit(" ", 1)[0].rstrip(" ،؛:-—")


def _tagline(store) -> str:
    """شعارِ برند از «شخصیتِ برند» (یا پیش‌نویسش)؛ نبود یا خطا ⇒ «»."""
    try:
        from apps.brandchar import persona as P, persona_store

        row = persona_store.get(store) if store is not None else None
        return str(((P.normalize(row.data) if row is not None and row.data else (P.draft(store) or {}).get("persona")) or {}).get("tagline") or "")
    except Exception:  # noqa: BLE001 — فقط برای پرکردنِ قالب است
        return ""


def _line_picture(store, line: dict) -> str:
    """عکسِ نمایندهٔ یک گروهِ کالا: عکسِ محصولِ شاخص؛ اگر آن عکس نقشهٔ خطی یا بسیار تُنُک بود، گویاترین عکسِ محصولِ دیگری از همان گروه."""
    own = f"product:{line['image_id']}"
    try:
        src = images.ImageSource(store)
        if (src.quality(own) or {}).get("density", 0) >= prod.LOOKBOOK_MIN_DENSITY:
            return own
        from apps.products.models import ProductImage

        refs = [f"product:{pk}" for pk in ProductImage.objects.filter(product__store=store, product_id__in=line.get("product_ids") or [], is_main=True).order_by("product_id").values_list("pk", flat=True)[:24]]
        return (prod.lookbook_images([{"images": [r]} for r in refs], src, 1) or [own])[0]
    except Exception:  # noqa: BLE001 — انتخابِ عکسِ بهتر نشد؛ همان عکسِ شاخص
        return own


def _best_picture(store, refs: list[str]) -> tuple[str, float]:
    """گویاترین عکس برای بالای صفحه (کالا کادر را پر کرده و درشت است؛ نه لولهٔ باریک) و نسبتِ بلندی به پهنایش؛ بی‌عکس ⇒ («»، ۰)."""
    try:
        src = images.ImageSource(store)
        best = prod.lookbook_images([{"images": [r]} for r in refs if r], src, 1) or [r for r in refs if r][:1]
        size = src.size(best[0]) if best else None
        return (best[0], round(size[1] / size[0], 3)) if size and size[0] else ("", 0.0)
    except Exception:  # noqa: BLE001 — صفحهٔ بی‌عکس هم درست است
        return "", 0.0


def _prices_published(store) -> bool:
    """آیا بیشترِ کالاهای فروشگاه قیمتِ منتشرشده دارند؟ (آن‌گاه دکمه‌ها «سفارش» می‌گویند، نه «استعلامِ قیمت»)."""
    try:
        from apps.products.models import Product

        qs = Product.objects.filter(store=store, is_available=True)
        n = qs.count()
        return bool(n) and qs.filter(price__gt=0).count() * 2 >= n
    except Exception:  # noqa: BLE001
        return False


def menu_of(nodes: list[dict]) -> list[tuple[str, str]]:
    """منوی صفحهٔ یک‌برگی از بخش‌های لنگردارِ خودش: [(لنگر، نوشته)] به ترتیبِ صفحه؛ بی‌لنگر ⇒ []."""
    out, seen = [], set()
    for n in nodes:
        a = str((n.get("props") or {}).get("anchor") or "")
        if a in ANCHOR_FA and a not in seen:
            seen.add(a)
            out.append((a, ANCHOR_FA[a]))
    return out


def shop_blocks(info) -> list[dict]:
    """صفحهٔ فرودِ فروشگاهِ کالا با دادهٔ واقعی: سربرگ، قهرمان (نام/شعار/توضیح + دکمهٔ استعلام)، گروه‌های کالا با شمارِ واقعی، روندِ سفارش و پرسش‌های پرتکرار
    (از «دانشِ برند»)، دعوتِ استعلام و پابرگِ تماس. هیچ بخشِ «بسته‌ها/قیمتِ نمونه» ندارد و متنِ جای‌نگهدار (مثلِ «تیترِ اصلی را این‌جا بنویس») نمی‌گذارد."""
    store = getattr(info, "store", None)
    name = getattr(info, "name", "") or "برند"
    persona = info.persona or {}
    contacts = getattr(info, "contacts", None) or []
    wa = next((c for c in contacts if c.get("kind") == "whatsapp" or c.get("wa")), None)
    phone = next((c for c in contacts if c.get("kind") == "phone"), None)
    wa_href = (wa or {}).get("wa") or (wa or {}).get("href") or (phone or {}).get("wa") or "#"
    reach = f"{(phone or wa or {}).get('label', '')}: {(phone or wa or {}).get('value', '')}".strip(": ") if (phone or wa) else ""
    about = [ln.strip() for ln in (persona.get("about") or "").split("\n") if ln.strip() and not ln.strip().startswith("گروه‌های کالا")]
    tagline = _tagline(store)
    know = {"steps": [], "faq": []}
    try:
        from apps.mktplan import knowledge

        know = knowledge.facts_from_store(store) if store is not None else know
    except Exception:  # noqa: BLE001
        pass
    lines_ = _lines_for(info, True)
    lines_ = lines_[:9 if len(lines_) >= 9 else 6 if len(lines_) >= 6 else 8]      # ردیفِ سه‌تاییِ کامل
    coded = any(ln.get("variants") for ln in lines_)                  # کالای سایز و کددار (اتصالات، یراق)؛ برای بقیه حرفی از جدولِ سایز نیست
    priced = _prices_published(store)
    ask = "سفارش" if priced else "استعلامِ قیمت"
    icons = ["zap", "shield", "settings", "tag"]
    nodes = [block_node("c_nav_classic", btn=ask, btn_link=wa_href, sticky=True)]
    pictured = [ln for ln in lines_ if ln.get("image")]
    pic, ratio = _best_picture(store, [ln["image"] for ln in pictured])
    if pic:                                                           # مشتری اول خودِ کالا را می‌بیند
        totals = prod.site_totals(store) if store is not None else {}
        fa = lambda v: typeset.digits(f"{int(v):,}".replace(",", "٬"), "fa")  # noqa: E731
        facts = [f"{fa(totals['families'])} خانوادهٔ کالا" + (f" با {fa(totals['variants'])} کد" if totals.get("variants") else "") if totals.get("families") else "",
                 "جدولِ سایز و کد برای هر کالا" if coded else "", (f"{'سفارش و پرسش' if priced else 'قیمت و موجودی'} در واتساپ" if wa else "")]
        nodes.append(block_node("c_hero_split_media", kicker=_fit(persona.get("business"), 40), title=tagline or name, subtitle=_fit(about[0] if about else "", 180),
                                btn1="ثبتِ سفارش" if priced else "استعلام و سفارش", btn1_link=wa_href, btn2="گروه‌های کالا", btn2_link="#products", image=pic, image_ratio=ratio, image_alt=name,
                                bullets=[{"icon": "check", "text": f} for f in facts if f]))
    else:
        nodes.append(block_node("c_hero_center_glow", kicker=_fit(persona.get("business"), 40), title=tagline or name, subtitle=_fit(about[0] if about else "", 180),
                                btn1="ثبتِ سفارش" if priced else "استعلام و سفارش", btn1_link=wa_href, btn2="گروه‌های کالا", btn2_link="#products", note="هر کالا با جدولِ سایز و کدِ خودش" if coded else ""))
    sub_ = "هر گروه با جدولِ سایز و کدِ جداگانه" if coded else ""
    if len(pictured) >= 3 and len(pictured) >= len(lines_) - 1:       # عکسِ واقعیِ هر گروه؛ عکس کم بود ⇒ همان فهرستِ نمادین (نه کارتِ خالی)
        nodes.append(block_node("c_cards_product", anchor="products", title="گروه‌های کالا", subtitle=sub_,
                                items=[{"image": ln["image"], "name": ln["name"], "note": "", "price": ln["stats"].replace("کدِ کالا", "کد"), "button": "دیدنِ کالاها" if ln["url"] else ask, "link": ln["url"] or wa_href} for ln in pictured]))
    else:
        nodes.append(block_node("c_feat_icon_grid", anchor="products", title="گروه‌های کالا", subtitle=sub_,
                                items=[{"icon": icons[i % len(icons)], "title": ln["name"], "text": ln["stats"]} for i, ln in enumerate(lines_)]))
    steps = know["steps"][:4]
    if len(steps) >= 2:
        nodes.append(block_node("c_steps_horizontal", anchor="order", title="چطور سفارش بدهم؟", subtitle="مسیرِ سفارش، قدم‌به‌قدم", items=[{"title": s["title"], "text": s["text"] or s["title"]} for s in steps]))
    faq = know["faq"][:6]
    if faq:
        nodes.append(block_node("c_faq_two_col", anchor="faq", title="پرسش‌های پرتکرار", subtitle="", btn="پرسشِ دیگری دارم", btn_link=wa_href,
                                items=[{"q": x["q"], "a": x["a"]} for x in faq]))
    nodes.append(block_node("c_cta_center_box", anchor="contact", title="سفارش و پرسش" if priced else "قیمت و موجودی با استعلام",
                            text=(f"{reach}؛ " if reach else "") + ("نامِ کالا را بفرستید تا سفارشتان را ثبت کنیم." if priced else f"{'کد یا سایزِ' if coded else 'نامِ'} کالا را بفرستید تا قیمت و موجودی را برایتان بفرستیم."),
                            btn1="سفارش در واتساپ" if priced and wa else "استعلام در واتساپ" if wa else "تماس با ما", btn1_link=wa_href, btn2="تماس", btn2_link=(phone or {}).get("href") or "#"))
    nodes.append(block_node("c_footer_columns", about=_fit(about[0] if about else name, 200), col3_title="تماس", col3_text=("\n".join(f"{c['label']}: {c['value']}" for c in contacts[:4])) or "",
                            col2_title="گروه‌های کالا", col2_links="\n".join(f"{ln['name']} | {ln['url'] or '#products'}" for ln in lines_[:6]),
                            copy=f"{name} — همهٔ حقوق محفوظ است."))
    return nodes


def service_blocks(info) -> list[dict]:
    """صفحهٔ فرودِ کسب‌وکارِ خدماتی/نرم‌افزاری از «دانشِ برند»ِ خودش: قهرمان (شعار و معرفی)، ویژگی‌ها، گام‌های شروع، پرسش‌ها، دعوت و پابرگ.

    اگر دانشِ برند کم‌تر از دو گام و دو پرسش داشته باشد ⇒ [] (آن‌گاه قالبِ خامِ قابلِ‌ویرایش می‌آید). بخشِ «بسته‌ها و قیمتِ نمونه» عمداً نیست: قیمتِ
    ساختگی روی صفحهٔ یک فروشگاهِ واقعی نباید بیاید؛ مالک خودش بلوکِ قیمت را اضافه می‌کند."""
    store = getattr(info, "store", None)
    if store is None:
        return []
    try:
        from apps.mktplan import knowledge

        know, points = knowledge.facts_from_store(store), knowledge.points_from_store(store)
    except Exception:  # noqa: BLE001 — فقط برای پرکردنِ قالب است
        return []
    steps, faq = know["steps"][:4], know["faq"][:6]
    if len(steps) < 2 or len(faq) < 2:
        return []
    name = getattr(info, "name", "") or "برند"
    persona = info.persona or {}
    contacts = getattr(info, "contacts", None) or []
    site = next((c for c in contacts if c.get("kind") == "website" and c.get("href")), None)
    reach = next((c for c in contacts if c.get("wa") or c.get("kind") in ("whatsapp", "phone", "telegram", "instagram")), None)
    go = (site or {}).get("href") or (reach or {}).get("wa") or (reach or {}).get("href") or "#"
    ask = (reach or {}).get("wa") or (reach or {}).get("href") or go
    about = [ln.strip() for ln in (persona.get("about") or "").split("\n") if ln.strip()]
    intro = _fit(about[0] if about else faq[0]["a"], 180)
    icons = ["zap", "shield", "settings", "tag"]
    vis = prod.brand_visuals(store)
    pic, ratio = _best_picture(store, [r for k in ("square", "portrait", "wide") for r in vis.get(k, [])[:1]])
    hero = dict(kicker=_fit(persona.get("business"), 40), title=_tagline(store) or name, subtitle=intro, btn1="شروع کنید", btn1_link=go, btn2="پرسش دارم", btn2_link=ask)
    nodes = [block_node("c_nav_classic", btn="شروع کنید", btn_link=go, sticky=True),
             block_node("c_hero_split_media", image=pic, image_ratio=ratio, image_alt=name, bullets=[{"icon": "check", "text": _fit(p["title"] if len(p["title"].split()) > 1 else f"{p['title']}: {p['text']}", 60)} for p in points[:3]], **hero) if pic
             else block_node("c_hero_center_glow", note="", **hero)]
    if len(points) >= 2:
        nodes.append(block_node("c_feat_icon_grid", anchor="features", title=f"با {name} چه کار می‌کنید؟", subtitle="",
                                items=[{"icon": icons[i % len(icons)], "title": p["title"], "text": p["text"]} for i, p in enumerate(points)]))
    nodes.append(block_node("c_steps_horizontal", anchor="steps", title="چطور شروع کنم؟", subtitle="قدم‌به‌قدم", items=[{"title": s["title"], "text": s["text"] if s["text"] != s["title"] else ""} for s in steps]))
    nodes.append(block_node("c_faq_two_col", anchor="faq", title="پرسش‌های پرتکرار", subtitle="", btn="پرسشِ دیگری دارم", btn_link=ask, items=[{"q": x["q"], "a": x["a"]} for x in faq]))
    nodes.append(block_node("c_cta_center_box", anchor="contact", title="همین حالا شروع کنید", text=_fit(steps[0]["text"] or steps[0]["title"], 180),
                            btn1="شروع کنید", btn1_link=go, btn2="پرسش دارم", btn2_link=ask))
    outside = [c for c in contacts if str(c.get("href") or "").startswith("http")][:4]
    nodes.append(block_node("c_footer_columns", about=intro, col3_title="تماس", col3_text="\n".join(f"{c['label']}: {c['value']}" for c in contacts[:4]),
                            col2_title="پیوندها" if outside else "", col2_links="\n".join(f"{c['label']} | {c['href']}" for c in outside),
                            copy=f"{name} — همهٔ حقوق محفوظ است."))
    return nodes


def starter_blocks(kind: str, info) -> list[dict]:
    """نمونهٔ شروع: «landing» = سربرگ، قهرمان، ویژگی‌ها، گام‌ها، قیمت، پرسش، دعوت، پابرگ (با متنِ پیش‌فرضِ سایت‌ساز).

    فروشگاهِ کالا (دست‌کم ۳ خطِ محصول؛ ``is_product_shop``) به‌جای قالبِ عمومیِ SaaS، صفحهٔ «فروشگاهی»ِ پرشده با دادهٔ واقعی می‌گیرد (``shop_blocks``)؛
    کسب‌وکارِ خدماتی که «دانشِ برند» دارد صفحهٔ پرشده از همان دانش (``service_blocks``)."""
    if kind == "blank":
        return []
    if kind == "landing" and is_product_shop(info):
        return shop_blocks(info)
    if kind == "landing":
        filled = service_blocks(info)
        if filled:
            return filled
    name = getattr(info, "name", "") or "برند"
    nodes = [block_node("c_nav_classic", btn="شروع کنید", btn_link="#", sticky=True),
             block_node("c_hero_center_glow", title=f"{name}؛ تیترِ اصلی را این‌جا بنویس", subtitle="در یکی دو جمله بگو چه کاری انجام می‌دهی و چرا مشتری باید تو را انتخاب کند."),
             block_node("c_feat_icon_grid"), block_node("c_steps_horizontal"), block_node("c_price_three_tier"), block_node("c_faq_two_col"), block_node("c_cta_center_box"),
             block_node("c_footer_columns")]
    return nodes


def new_frame(name: str, device: str, children: list[dict], *, of: str = "", mode: str = "", fid: str = "") -> dict:
    """ایجادِ «frame»

    ورودی: name, device, children, of='', mode='', fid=''؛ خروجی: dict.
    فراخوانی می‌کند: new_id.
    فراخوانی‌شده از: همین فایل: new_doc, apply_ops؛ آزمون‌ها.
    """
    f = {"id": fid or new_id("f"), "name": name, "device": device if device in ub.DEVICES else "desktop", "children": children}
    if of:
        f["of"] = of
    if mode in ("light", "dark"):
        f["mode"] = mode
    return f


def new_doc(info, *, template: str = "landing", settings: dict | None = None, devices: tuple = ("desktop", "phone"), blocks: list[dict] | None = None,
            name: str = "صفحهٔ اصلی") -> dict:
    """ایجادِ «doc»

    ورودی: info, template='landing', settings=None, devices=…, blocks=None, name='صفحهٔ اصلی'؛
    خروجی: dict.
    فراخوانی می‌کند: _from_builder_blocks, starter_blocks, new_frame, new_id.
    """
    s = {**uf.DEFAULTS, **(settings or {})}
    nodes = _from_builder_blocks(blocks) if blocks is not None else starter_blocks(template, info)
    frames = []
    main = new_frame(name, "desktop", nodes, fid="f1") if "desktop" in devices else None
    if main:
        frames.append(main)
    for dev in devices:
        if dev == "desktop":
            continue
        frames.append(new_frame(f"{name} · {uf.DEVICE_NAMES.get(dev, dev)}", dev, copy.deepcopy(nodes), of=main["id"] if main else "", fid=new_id("f")))
    if not frames:
        frames.append(new_frame(name, devices[0], nodes, fid="f1"))
    own = menu_of(nodes)
    if own and not s.get("style"):
        s["style"] = "corporate-clean"                              # صفحهٔ پرشده از دادهٔ واقعی: زمینهٔ خنثی و خوانا که با رنگِ هر برندی می‌نشیند (سبکِ اولِ جدول بنفش بود)
    if not s.get("menu"):
        s["menu"] = [label for _a, label in own] or ["خانه", "امکانات", "قیمت", "تماس"]
    return {"v": 1, "kind": KIND, "settings": s, "frames": frames, "meta": {"template": template}}


# ───────────────────────────── ویرایش‌ها (ops)

def _frame(data: dict, fid: str) -> dict | None:
    """فریمِ fid را از دادهٔ سند پیدا می‌کند؛ نبود ⇒ None.

    ورودی: data, fid؛ خروجی: dict | None.
    """
    return next((f for f in data["frames"] if f.get("id") == fid), None)


def _walk(nodes: list[dict]):
    """درختِ گره‌ها را عمقی پیمایش می‌کند و هر گره را می‌دهد (generator).

    ورودی: nodes؛ خروجی: generator.
    """
    for n in nodes:
        yield n
        for c in n.get("children", []) or []:
            if isinstance(c, dict):
                yield from _walk([c])


def find_node(frame: dict, nid: str) -> tuple[list, int] | None:
    """(فهرستِ والد، شاخص) برای یک گره."""
    def rec(lst):
        """تابعِ بازگشتیِ جست‌وجوی گره در فهرستِ lst (و فرزندانش).

        ورودی: lst؛ خروجی: None | r | tuple(2).
        """
        for i, n in enumerate(lst):
            if n.get("id") == nid:
                return lst, i
            kids = n.get("children")
            if isinstance(kids, list):
                r = rec(kids)
                if r:
                    return r
        return None
    return rec(frame["children"])


def count_nodes(data: dict) -> int:
    """شمارشِ «nodes»

    ورودی: data؛ خروجی: int.
    فراخوانی می‌کند: _walk.
    فراخوانی‌شده از: همین فایل: apply_ops؛ آزمون‌ها.
    """
    return sum(1 for f in data["frames"] for _ in _walk(f.get("children", [])))


def clean_node(n, depth: int = 0) -> dict | None:
    """گرهِ کاربر ⇒ گرهٔ ایمن (نوع‌های مجاز، متنِ کوتاه‌شده، JSONِ قابلِ‌ذخیره)."""
    if not isinstance(n, dict) or depth > 10:
        return None
    t = n.get("t")
    if t not in ("block", "frame", "text", "button", "image", "rect", "input", "spacer", "icon"):
        return None
    try:
        out = json.loads(json.dumps(n, ensure_ascii=False))
    except (TypeError, ValueError):
        return None
    out["id"] = out.get("id") if isinstance(out.get("id"), str) and re.match(r"^[A-Za-z0-9_-]{1,32}$", out.get("id", "")) else new_id("n")
    if t == "block" and not isinstance(out.get("type"), str):
        return None
    if isinstance(out.get("children"), list):
        out["children"] = [c for c in (clean_node(c, depth + 1) for c in out["children"]) if c]
    for k in ("text", "label", "placeholder"):
        if isinstance(out.get(k), str):
            out[k] = typeset.clean_text(out[k], 600)
    return out


def _block_family(n: dict) -> str:
    """خانوادهٔ یک بلوک (nav/hero/pricing…) را از نوعِ گره برمی‌گرداند.

    ورودی: n؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: _default_index.
    """
    t = str(n.get("type") or "") if n.get("t") in (None, "block") else ""
    key = t[2:] if t.startswith("c_") else t
    return "nav" if t == "site_header" else key.split("_")[0] if key else ""


def _default_index(target: list, node: dict, *, top: bool) -> int:
    """جای پیش‌فرضِ قطعهٔ تازه در بالاترین سطحِ فریم: سربرگ اول، پابرگ آخر و هر چیز دیگر پیش از پابرگ.
    (پیش‌تر هر قطعه بعد از پابرگ می‌افتاد و کاربر باید با دست بالا می‌آوردش.)"""
    if not top:
        return len(target)
    fam = _block_family(node)
    if fam == "nav":
        return 0
    if fam == "footer":
        return len(target)
    i = len(target)
    while i > 0 and _block_family(target[i - 1]) == "footer":
        i -= 1                                                    # بعد از آخرین قطعهٔ غیرِ پابرگ
    return i


def apply_ops(data: dict, ops: list[dict]) -> dict:
    """ops روی سند (درجا) ⇒ همان سند. خطا ⇒ ValueError(متنِ فارسی)."""
    for op in (ops or [])[:60]:
        k = op.get("op")
        if k == "set_settings":
            for key, v in (op.get("set") or {}).items():
                if key in uf.DEFAULTS:
                    data["settings"][key] = v
        elif k == "add_frame":
            if len(data["frames"]) >= MAX_FRAMES:
                raise ValueError("بیش از ۳۰ فریم نمی‌شود.")
            dev = op.get("device") if op.get("device") in ub.DEVICES else "desktop"
            src = _frame(data, op.get("copy_of")) if op.get("copy_of") else None
            kids = copy.deepcopy(src["children"]) if src else []
            if src:
                _regen_ids(kids)
            f = new_frame(str(op.get("name") or f"فریم {len(data['frames']) + 1}")[:60], dev, kids, of=op.get("of", ""), mode=op.get("mode", ""))
            data["frames"].append(f)
        elif k == "update_frame":
            f = _frame(data, op.get("frame"))
            if f is None:
                raise ValueError("فریم پیدا نشد.")
            for key in ("name", "device", "mode", "w", "x", "y", "of"):
                if key in (op.get("set") or {}):
                    v = op["set"][key]
                    if key == "device" and v not in ub.DEVICES:
                        continue
                    if key == "mode" and v not in ("light", "dark", ""):
                        continue
                    f[key] = v[:60] if isinstance(v, str) else v
        elif k == "delete_frame":
            if len(data["frames"]) <= 1:
                raise ValueError("دست‌کم یک فریم باید بماند.")
            data["frames"] = [f for f in data["frames"] if f["id"] != op.get("frame")]
            for f in data["frames"]:
                for n in _walk(f["children"]):
                    if isinstance(n.get("link"), dict) and n["link"].get("frame") == op.get("frame"):
                        n.pop("link", None)
        elif k == "add_node":
            f = _frame(data, op.get("frame"))
            if f is None:
                raise ValueError("فریم پیدا نشد.")
            if count_nodes(data) >= MAX_NODES:
                raise ValueError("تعدادِ گره‌ها از سقف گذشت.")
            node = op.get("node") if isinstance(op.get("node"), dict) else block_node(str(op.get("type") or "c_hero_center_glow"))
            node = clean_node(node)
            if node is None:
                raise ValueError("گرهٔ نامعتبر.")
            target = f["children"]
            if op.get("parent"):
                r = find_node(f, op["parent"])
                if r:
                    p = r[0][r[1]]
                    p.setdefault("children", [])
                    target = p["children"]
            idx = op.get("index")
            if isinstance(idx, int) and 0 <= idx <= len(target):
                target.insert(idx, node)
            else:
                target.insert(_default_index(target, node, top=target is f["children"]), node)
        elif k == "update_node":
            f = _frame(data, op.get("frame"))
            r = find_node(f, op.get("node")) if f else None
            if not r:
                raise ValueError("گره پیدا نشد.")
            n = r[0][r[1]]
            patch = op.get("set") or {}
            for key, v in patch.items():
                if key in ("id", "t", "children"):
                    continue
                if key == "props" and isinstance(v, dict):
                    n.setdefault("props", {}).update(json.loads(json.dumps(v, ensure_ascii=False)))
                else:
                    n[key] = v
            for key in (op.get("unset") or []):
                n.pop(key, None)
        elif k == "remove_node":
            f = _frame(data, op.get("frame"))
            r = find_node(f, op.get("node")) if f else None
            if r:
                r[0].pop(r[1])
        elif k == "move_node":
            f = _frame(data, op.get("frame"))
            r = find_node(f, op.get("node")) if f else None
            if r:
                n = r[0].pop(r[1])
                to = max(0, min(len(r[0]), int(op.get("to", 0))))
                r[0].insert(to, n)
        elif k == "set_link":
            f = _frame(data, op.get("frame"))
            r = find_node(f, op.get("node")) if f else None
            if not r:
                raise ValueError("گره پیدا نشد.")
            n = r[0][r[1]]
            if op.get("to"):
                if not _frame(data, op["to"]):
                    raise ValueError("فریمِ مقصد پیدا نشد.")
                n["link"] = {"frame": op["to"]}
            else:
                n.pop("link", None)
        elif k == "sync_responsive":
            src = _frame(data, op.get("frame"))
            if src is None:
                raise ValueError("فریم پیدا نشد.")
            for f in data["frames"]:
                if f.get("of") == src["id"]:
                    f["children"] = copy.deepcopy(src["children"])
        else:
            raise ValueError(f"عملِ «{k}» را نمی‌شناسم.")
    return data


def _regen_ids(nodes: list[dict]) -> None:
    """شناسهٔ همهٔ گره‌ها را (برای کپیِ یکتا) از نو می‌سازد.

    ورودی: nodes؛ خروجی: None.
    فراخوانی می‌کند: new_id.
    فراخوانی‌شده از: همین فایل: apply_ops.
    """
    for n in nodes:
        n["id"] = new_id("b" if n.get("t") == "block" else "n")
        if isinstance(n.get("children"), list):
            _regen_ids(n["children"])


# ───────────────────────────── پیوندها و بازبینی

def links(data: dict) -> list[dict]:
    """همهٔ پیوندهای نمونهٔ اولیه: [{from_frame، node، to}]."""
    out = []
    for f in data["frames"]:
        for n in _walk(f.get("children", [])):
            lk = n.get("link")
            if isinstance(lk, dict) and lk.get("frame"):
                out.append({"from": f["id"], "node": n["id"], "to": lk["frame"]})
    return out


def review(data: dict, sc: dict) -> list[dict]:
    """بازبینیِ خودکارِ سندِ طراحی UI (تباینِ متن، دکمه و …) و فهرستِ ایرادها.

    ورودی: data, sc؛ خروجی: list[dict].
    فراخوانی می‌کند: links, _frame.
    """
    out = []
    fa = lambda v: typeset.digits(str(v), "fa")  # noqa: E731

    def add(key, level, title, detail=""):
        """افزودن (متدِ «add»)

        ورودی: key, level, title, detail=''.
        """
        out.append({"key": key, "level": level, "title": title, "detail": detail})

    t = sc["tokens"]
    pairs = [("متن روی زمینه", t["light"]["text"], t["light"]["bg"]), ("متنِ روی دکمهٔ اصلی", t["light"]["on_primary"], t["light"]["primary"]),
             ("متنِ کم‌رنگ روی زمینه", t["light"]["muted"], t["light"]["bg"]), ("متن روی زمینه (تیره)", t["dark"]["text"], t["dark"]["bg"]), ("متنِ روی دکمه (تیره)", t["dark"]["on_primary"], t["dark"]["primary"])]
    bad = [f"{n} {fa('%.1f' % colors.contrast(a, b))}" for n, a, b in pairs if colors.contrast(a, b) < 4.5]
    add("contrast", "ok" if not bad else "warn", "تباینِ رنگ‌ها دست‌کم ۴٫۵ است" if not bad else "تباینِ این جفت‌رنگ‌ها کم است", "" if not bad else "، ".join(bad))
    lk = links(data)
    dead = [x for x in lk if not _frame(data, x["to"])]
    add("links", "ok" if not dead else "warn", f"{fa(len(lk))} پیوندِ نمونهٔ اولیه" if lk else "هنوز پیوندی بین فریم‌ها نیست", "" if lk else "یک دکمه را انتخاب و «پیوند به فریم» را بزنید.")
    devs = {f["device"] for f in data["frames"]}
    add("devices", "ok" if len(devs) >= 2 else "info", "دسکتاپ و گوشی هر دو طراحی شده" if len(devs) >= 2 else "فقط یک دستگاه طراحی شده", "سایت باید روی گوشی هم خوب باشد؛ یک فریم گوشی اضافه کنید." if len(devs) < 2 else "")
    n_nav = sum(1 for f in data["frames"] for n in f.get("children", []) if str(n.get("type", "")).startswith(("c_nav", "site_header")))
    add("nav", "ok" if n_nav else "info", "سربرگ دارد" if n_nav else "سربرگ (منو) ندارد", "")
    return out


# ───────────────────────────── توکن‌ها (خروجی برای برنامه‌نویس)

def tokens_json(tokens: dict, settings: dict) -> dict:
    """خروجیِ JSONِ «tokens»

    ورودی: tokens, settings؛ خروجی: dict.
    فراخوانی‌شده از: فایل‌های دیگر: design_studio/exports.py.
    """
    return {"style": tokens["style"], "colors": {"light": tokens["light"], "dark": tokens["dark"]}, "radius": tokens["radius"], "space": tokens["space"], "type": tokens["type"],
            "fonts": {"heading": fonts.clean(settings.get("font_head")), "body": fonts.clean(settings.get("font_body"))}}


def tokens_css(tokens: dict, settings: dict) -> str:
    """توکن‌های طراحی را به CSS (متغیرهای :root، تمِ روشن و تیره) تبدیل می‌کند.

    ورودی: tokens, settings؛ خروجی: str.
    فراخوانی‌شده از: فایل‌های دیگر: design_studio/exports.py.
    """
    fh, fb = fonts.clean(settings.get("font_head")), fonts.clean(settings.get("font_body"))
    fam = lambda k: fonts.FONT_INFO.get(k, {}).get("family", "Vazirmatn")  # noqa: E731

    def block(sel, pal):
        """بلوکِ متغیرهای CSS یک پالت را برای انتخابگرِ sel می‌سازد.

        ورودی: sel, pal؛ خروجی: str.
        """
        rows = "\n".join(f"  --{k.replace('_', '-')}: {v};" for k, v in pal.items())
        return f"{sel} {{\n{rows}\n}}"

    sp = "\n".join(f"  --space-{i + 1}: {v}px;" for i, v in enumerate(tokens["space"]))
    ty = "\n".join(f"  --text-{k}: {v}px;" for k, v in tokens["type"].items())
    return (f"/* توکن‌های طراحی — خروجیِ استودیوی طراحی (سبک: {tokens['style_label']}) */\n" + block(":root", tokens["light"]) + "\n" + block(":root[data-theme=\"dark\"]", tokens["dark"]) +
            f"\n:root {{\n  --radius: {int(tokens['radius'])}px;\n  --font-head: '{fam(fh)}', Tahoma, sans-serif;\n  --font-body: '{fam(fb)}', Tahoma, sans-serif;\n{sp}\n{ty}\n}}\n")


# ───────────────────────────── ساختِ سایت از این طرح

def _site_picture(src, ref: str, ratio: float) -> bytes | None:
    """عکسِ فروشگاه برای قابِ سایت (پهنا به بلندی = ``ratio``): کالای زمینه‌ساده روی بومِ سفید و کامل؛ صحنه/پوستر کامل روی نسخهٔ محوِ خودش. نبود ⇒ None.

    چرا: قاب‌های سایت‌ساز عکس را «پُر» می‌کنند (object-fit: cover) و کالای بلند یا نوشتهٔ پوستر بریده می‌شد."""
    from io import BytesIO

    from PIL import Image, ImageFilter, ImageOps

    im, q = src.open(ref, 1400), src.quality(ref)
    if im is None:
        return None
    w = max(900, min(1400, im.width))
    h = round(w / ratio)
    product = bool(q) and (q.get("alpha") or q.get("plain", 0) >= 0.6)
    pad = 0.07 if product else 0.0
    if product:
        bg = Image.new("RGB", (w, h), "#ffffff")
    else:
        bg = ImageOps.fit(im.convert("RGB"), (w, h)).filter(ImageFilter.GaussianBlur(40))
    k = min(w * (1 - 2 * pad) / im.width, h * (1 - 2 * pad) / im.height)
    fg = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2), fg if fg.mode == "RGBA" else None)
    buf = BytesIO()
    bg.save(buf, "WEBP", quality=88)
    return buf.getvalue()


class SiteError(ValueError):
    """استثناءِ «SiteError»"""
    pass


def _unique_slug(base: str) -> str:
    """یکتاسازیِ «slug»

    ورودی: base؛ خروجی: str.
    مدل‌ها ⇐ خواندن: Project.
    """
    from apps.projects.models import Project

    base = re.sub(r"[^a-z0-9-]+", "-", base.lower()).strip("-") or "design"
    slug, n = base, 1
    while Project.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}"
    return slug[:110]


def _slug_for(name: str, used: set[str], i: int) -> str:
    """از نامِ فریم یک slug لاتینِ یکتا (در used) می‌سازد.

    ورودی: name, used, i؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: site_plan.
    """
    base = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")
    if not base:
        base = f"page-{i + 1}"
    s, n = base, 1
    while s in used:
        n += 1
        s = f"{base}-{n}"
    used.add(s)
    return s


def site_plan(data: dict) -> dict:
    """طرح ⇒ برنامهٔ سایت (بدونِ دیتابیس): صفحه‌ها، سربرگ، پابرگ و نگاشتِ فریم ⇒ نشانیِ صفحه."""
    pages_src = [f for f in data["frames"] if not f.get("of") and f.get("device") in ("desktop", "tablet", "phone")]
    desktops = [f for f in pages_src if f["device"] == "desktop"] or pages_src[:1]
    if not desktops:
        raise SiteError("فریمی برای ساختِ سایت نیست.")
    header = footer = None
    used: set[str] = set()
    pages = []
    for i, f in enumerate(desktops):
        kids = [n for n in f["children"] if n.get("t") == "block"]
        if header is None:
            h = next((n for n in kids if str(n.get("type", "")).startswith(("c_nav", "site_header"))), None)
            header = h
        if footer is None:
            fo = next((n for n in kids if str(n.get("type", "")).startswith(("c_footer",))), None)
            footer = fo
        body = [n for n in kids if not str(n.get("type", "")).startswith(("c_nav", "site_header", "c_footer"))]
        slug = "" if i == 0 else _slug_for(re.sub(r"[^A-Za-z0-9 -]+", "", f.get("name", "")) or f"page-{i + 1}", used, i)
        pages.append({"frame": f["id"], "title": f.get("name") or f"صفحهٔ {i + 1}", "slug": slug, "blocks": body, "home": i == 0})
    path_of = {p["frame"]: "/" + (p["slug"] + "/" if p["slug"] else "") for p in pages}
    for f in data["frames"]:                                    # فریم‌های واکنش‌گرا به صفحهٔ اصلی‌شان می‌روند
        if f.get("of") in path_of:
            path_of[f["id"]] = path_of[f["of"]]
    return {"pages": pages, "header": header, "footer": footer, "path_of": path_of}


def _apply_links(block: dict, path_of: dict) -> dict:
    """پیوندِ نمونهٔ اولیهٔ یک بلوک ⇒ مشخصه‌های پیوندِ خودِ بلوک (فقط وقتی خالی یا «#» است)."""
    b = copy.deepcopy(block)
    lk = b.get("link")
    props = b.setdefault("props", {})
    if isinstance(lk, dict) and lk.get("frame") in path_of:
        for k in LINK_KEYS:
            if k in props and (not props[k] or props[k] == "#"):
                props[k] = path_of[lk["frame"]]
    b.pop("link", None)
    b.pop("t", None)
    if isinstance(b.get("children"), list):
        b["children"] = [_apply_links(c, path_of) for c in b["children"] if isinstance(c, dict)]
    return b


def to_site(data: dict, info, *, name: str = "", slug: str = "", logo_bytes: bytes | None = None) -> dict:
    """طرح ⇒ پروژهٔ «پیش‌نویس» در سایت‌ساز (هیچ‌چیز منتشر یا اجرا نمی‌شود). ⇒ {project_id، slug، pages، url}."""
    from apps.projects.builder import publish as P, styles
    from apps.projects.builder import theme as theme_mod
    from apps.projects.builder.clean import clean_doc
    from apps.projects.models import Design, Page, Project, SiteTheme

    plan = site_plan(data)
    s = {**uf.DEFAULTS, **(data.get("settings") or {})}
    tokens = uf.tokens_for(s, uf.brand_primary_of(info))
    brand = tokens["light"]["primary"]
    site_name = getattr(info, "name", "") or name or "طرح"
    p = Project.objects.create(name=(name or f"{site_name} — پیش‌نویس از استودیوی طراحی")[:120], slug=_unique_slug(slug or f"design-{site_name}"), brand_color=brand, site_title=site_name[:120],
                               description="پیش‌نویسِ ساخته‌شده از «استودیوی طراحی»؛ منتشر نشده است.")
    logo_ref = ""
    if logo_bytes:
        try:
            from django.core.files.uploadedfile import SimpleUploadedFile

            from apps.projects.builder import media

            asset = media.save_upload(p, SimpleUploadedFile("logo.png", logo_bytes, content_type="image/png"), alt=site_name)
            logo_ref = f"m:{asset.pk}"
        except Exception:  # noqa: BLE001 — بدونِ لوگو هم کار می‌کند
            logo_ref = ""

    src = images.ImageSource(getattr(info, "store", None)) if getattr(info, "store", None) is not None else None
    uploaded: dict[tuple[str, float], str] = {}

    def picture(ref: str, ratio: float) -> str:
        """عکسِ «product:…»/«photo:…» ⇒ رسانهٔ همین سایت («m:<شناسه>»)؛ نشد ⇒ «» (سایت‌ساز مرجعِ ناشناخته را دور می‌ریخت و جای عکس خالی می‌ماند)."""
        if (ref, ratio) not in uploaded:
            uploaded[(ref, ratio)] = ""
            try:
                from django.core.files.uploadedfile import SimpleUploadedFile

                from apps.projects.builder import media

                raw = _site_picture(src, ref, ratio) if src is not None else None
                if raw:
                    asset = media.save_upload(p, SimpleUploadedFile(re.sub(r"[^a-z0-9]+", "-", ref) + ".webp", raw, content_type="image/webp"), alt=site_name)
                    uploaded[(ref, ratio)] = f"m:{asset.pk}"
            except Exception:  # noqa: BLE001 — سایتِ بی یک عکس هم ساخته می‌شود
                pass
        return uploaded[(ref, ratio)]

    def fix_pictures(props: dict, ratio: float) -> None:
        """مرجعِ عکسِ فروشگاه را در مشخصه‌ها و فهرست‌های بلوک با رسانهٔ سایت عوض می‌کند (درجا)."""
        for key, v in list(props.items()):
            if isinstance(v, str) and v.startswith(("product:", "photo:")):
                props[key] = picture(v, ratio)
            elif isinstance(v, str):
                props[key] = _LATIN_KASRA.sub("", v)                # «PDFِ حرفه‌ای»: مرورگر کسرهٔ بعد از حرفِ لاتین را جدا و سرگردان می‌کشد
            elif isinstance(v, list):
                for it in v:
                    if isinstance(it, dict):
                        fix_pictures(it, ratio)

    def fix(block):
        """پیوندهای یک بلوک را به مسیرهای صفحه‌های سایتِ ساخته‌شده تبدیل می‌کند.

        ورودی: block؛ خروجی: b.
        فراخوانی می‌کند: _apply_links.
        """
        b = _apply_links(block, plan["path_of"])
        fix_pictures(b.setdefault("props", {}), 1.25 if "hero" in str(b.get("type")) else 1.0)
        if logo_ref and "logo" in (b.get("props") or {}) and not b["props"].get("logo"):
            b["props"]["logo"] = logo_ref
            b["props"].setdefault("logo_alt", site_name)
        return b

    th = theme_mod.default_theme()
    th["colors"]["primary"] = brand
    key = tokens["style"] if tokens["style"] in styles.STYLES else None
    if key:
        th = styles.apply_to_theme(th, key, keep_brand=True)
    fh, fb = fonts.clean(s.get("font_head")), fonts.clean(s.get("font_body"))
    th["font_head"], th["font_body"] = ("estedad" if fh == "estedad" else "vazirmatn"), ("estedad" if fb == "estedad" else "vazirmatn")
    th = theme_mod.clean_theme(th)
    created = []
    for i, pg in enumerate(plan["pages"]):
        page = Page.objects.create(project=p, title=pg["title"][:120], slug=pg["slug"], kind="home" if pg["home"] else "static", body_html="", in_menu=not pg["home"], order=10 + i * 10)
        doc = clean_doc({"v": 1, "blocks": [fix(b) for b in pg["blocks"]]}, "page")
        Design.objects.create(project=p, target="page", page=page, draft=doc, synced_hash=P.fingerprint(p, "page", page))
        created.append({"frame": pg["frame"], "title": pg["title"], "slug": pg["slug"], "blocks": len(doc["blocks"]), "page_id": page.pk})
    for target, blk in (("header", plan["header"]), ("footer", plan["footer"])):
        if blk and str((blk.get("props") or {}).get("copy") or "").startswith(f"{site_name} — "):
            blk = {**blk, "props": {**blk["props"], "copy": blk["props"]["copy"][len(site_name) + 3:]}}      # سایت خودش «© نامِ سایت —» می‌گذارد
        doc = clean_doc({"v": 1, "blocks": [fix(blk)] if blk else []}, target)
        Design.objects.create(project=p, target=target, draft=doc, synced_hash=P.fingerprint(p, target, None))
    t, _ = SiteTheme.objects.get_or_create(project=p)
    t.draft = th
    t.menu = [{"id": f"m{i + 1}", "url": plan["path_of"][pg["frame"]], "label": pg["title"][:40]} for i, pg in enumerate(plan["pages"])]
    own = menu_of(plan["pages"][0]["blocks"]) if len(plan["pages"]) == 1 else []
    if own:                                                         # سایتِ یک‌صفحه‌ای: منو به بخش‌های همان صفحه می‌پرد (نه فقط «صفحهٔ اصلی»)
        t.menu = [{"id": f"m{i + 1}", "url": f"#{a}", "label": label} for i, (a, label) in enumerate(own)]
    t.save()
    first = created[0]["page_id"] if created else None
    return {"project_id": p.pk, "slug": p.slug, "pages": created, "url": f"/panel/tools/studio/p/{p.slug}",
            "builder_url": f"/panel/tools/studio/p/{p.slug}/builder/page/{first}" if first else f"/panel/tools/studio/p/{p.slug}", "style": tokens["style"], "published": False, "exists": True}
