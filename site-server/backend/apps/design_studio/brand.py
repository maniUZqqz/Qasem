"""کیتِ برند + «سبک» (look) + «پرسونا» برای استودیوی طراحی — از همان منبع‌هایی که ادیتورِ عکس و ایجنت می‌خوانند.

* رنگ‌ها: «سبکِ برندِ ادیتورِ عکس» (PhotoStoreSetting.brand) ⇐ رنگ‌های فروشگاه (Store.colors) ⇐ پیش‌فرضِ خنثی.
* فونت‌ها: همان سبکِ برند؛ وگرنه وزیرمتن.
* تمِ سبک (apps.looks): ۲۴ تمِ رنگی؛ اگر انتخاب شود پالت را عوض می‌کند (برند همچنان لوگو و فونت را می‌دهد).
* پرسونا: توضیحِ فروشگاه، مخاطب، لحنِ برند (StoreProfile) — برای متنِ پیش‌نویس و لحنِ خودکار.
"""
from __future__ import annotations

from . import colors, fonts


def _brand_setting(store) -> dict:
    """تنظیماتِ برندِ فروشگاه را به dict برمی‌گرداند؛ خطا ⇒ {}.

    ورودی: store؛ خروجی: dict.
    فراخوانی‌شده از: همین فایل: kit.
    """
    try:
        from apps.photoedit import brand as pb

        return pb.stored_brand(store) if store is not None else {}
    except Exception:  # noqa: BLE001
        return {}


def look_themes() -> list[dict]:
    """فهرستِ «سبک»های (look) قابلِ انتخاب برای استودیو؛ خطا ⇒ فهرستِ خالی.

    خروجی: list[dict].
    فراخوانی‌شده از: فایل‌های دیگر: design_studio/views.py.
    """
    try:
        from apps.looks import library

        return [{"key": k, "name_fa": t.get("name_fa", k), "palette": list(t.get("palette") or []), "mood": t.get("mood", "")}
                for k, t in library.THEMES.items()]
    except Exception:  # noqa: BLE001
        return []


def look_theme(key: str) -> dict | None:
    """سبکِ key را برمی‌گرداند؛ کلیدِ خالی یا ناشناخته ⇒ None.

    ورودی: key؛ خروجی: dict | None.
    فراخوانی‌شده از: همین فایل: kit؛ فایل‌های دیگر: design_studio/services.py.
    """
    if not key:
        return None
    try:
        from apps.looks import library

        return library.theme(key)
    except Exception:  # noqa: BLE001
        return None


def persona(store) -> dict:
    """{name، about، audience، business، voice، tone، style} — فقط آنچه ثبت شده."""
    if store is None:
        return {}
    prof = getattr(store, "profile", None)
    try:
        prof = store.profile
    except Exception:  # noqa: BLE001
        prof = None
    from apps.common.fatext import dedupe_text
    from apps.stores import brand as store_brand

    return {"name": store_brand.display_name(store) or store.name or "", "about": dedupe_text((store.description or "").strip()), "audience": (store.target_audience or "").strip(),
            "business": (store.business_type or "").strip(), "voice": getattr(prof, "brand_voice", "") or "", "tone": getattr(prof, "tone", "") or "",
            "style": getattr(prof, "content_style", "") or ""}


_SOCIAL_FA = {"instagram": "اینستاگرام", "telegram": "تلگرام", "linkedin": "لینکدین", "youtube": "یوتیوب", "aparat": "آپارات", "eitaa": "ایتا", "rubika": "روبیکا",
              "bale": "بله", "x": "ایکس", "twitter": "ایکس", "facebook": "فیسبوک", "pinterest": "پینترست", "tiktok": "تیک‌تاک"}


def _phone_display(raw: str) -> str:
    """شمارهٔ ایرانی برای چاپ: «۰۹۱۹ ۹۱۲ ۲۵۱۷» (رقمِ فارسی، گروه‌بندیِ ۴-۳-۴)؛ غیرِ آن همان رقم‌ها با رقمِ فارسی."""
    from apps.common.fatext import fa_digits, latin_phone

    d = latin_phone(raw)
    if len(d) == 11 and d.startswith("09"):
        d = f"{d[:4]} {d[4:7]} {d[7:]}"
    return fa_digits(d)


def _handle(url_or_name: str, prefix: str = "") -> str:
    """«https://www.instagram.com/cheg_her/» ⇒ «@cheg_her»؛ نشانیِ بی‌نام ⇒ همان میزبان."""
    import re

    v = str(url_or_name or "").strip().rstrip("/")
    m = re.search(r"(?:instagram\.com|t\.me|telegram\.me)/([A-Za-z0-9_.]+)", v)
    if m:
        return "@" + m.group(1)
    if v.startswith(("http", "www")):
        return re.sub(r"^https?://(www\.)?", "", v)
    return "@" + v.lstrip("@") if v else ""


def contacts(store) -> list[dict]:
    """راه‌های تماسِ ثبت‌شده (فقط پُر)؛ [{label، value، kind، href}] — برچسب‌ها فارسی، ``href`` همیشه رقمِ لاتین (tel:، mailto:، wa.me، https).

    تلفن و واتساپِ یک شماره یک ردیف می‌شود («تلفن و واتساپ»). «value» همان است که چاپ می‌شود (تلفن با رقمِ فارسی، نشانی بی‌«https://»)؛ «href» همان است که
    لمس/اسکن می‌شود (کاتالوگ: پیوندِ متن و QR). هیچ برچسبِ انگلیسی (website/whatsapp) چاپ نمی‌شود."""
    from apps.common.fatext import latin_phone, wa_link

    out: list[dict] = []
    if store is None:
        return out
    c = store.contact if isinstance(getattr(store, "contact", None), dict) else {}
    s = store.social_links if isinstance(getattr(store, "social_links", None), dict) else {}
    phone = latin_phone(c.get("phone") or "")
    mobile = latin_phone(c.get("mobile") or "")
    wa = wa_link(s.get("whatsapp") or c.get("whatsapp") or "")
    wa_num = wa.rsplit("/", 1)[-1] if wa else ""
    iran = lambda d: ("98" + d[1:]) if d.startswith("0") else d  # noqa: E731
    for label, num in (("تلفن", phone), ("همراه", mobile)):
        if not num:
            continue
        same_wa = bool(wa_num) and iran(num) == wa_num
        out.append({"label": "تلفن و واتساپ" if same_wa else label, "value": _phone_display(num), "kind": "phone", "href": "tel:" + num})
        if same_wa:
            out[-1]["wa"] = wa
            wa = ""
    if wa:
        out.append({"label": "واتساپ", "value": _phone_display("0" + wa_num[2:]) if wa_num.startswith("98") else wa_num, "kind": "whatsapp", "href": wa})
    if str(c.get("email") or "").strip():
        out.append({"label": "ایمیل", "value": str(c["email"]).strip(), "kind": "email", "href": "mailto:" + str(c["email"]).strip()})
    if str(c.get("address") or "").strip():
        out.append({"label": "نشانی", "value": str(c["address"]).strip(), "kind": "address", "href": ""})
    site = next((str(v).strip() for v in (c.get("website"), s.get("website"), s.get("site"), s.get("web"), s.get("app")) if str(v or "").strip().startswith(("http", "www"))), "")
    if site:
        href = site if site.startswith("http") else "https://" + site
        out.append({"label": "وب‌سایت", "value": href.replace("https://", "").replace("http://", "").rstrip("/"), "kind": "website", "href": href})
    for k, v in {**{x: c.get(x) for x in ("telegram", "instagram")}, **s}.items():
        v = str(v or "").strip()
        if not v or k in ("website", "site", "web", "app", "whatsapp") or any(x["value"].lstrip("@") == v.lstrip("@") for x in out):
            continue
        label = _SOCIAL_FA.get(str(k).lower())
        if not label:                                           # برچسبِ ناشناخته (انگلیسی) چاپ نمی‌شود
            continue
        href = v if v.startswith("http") else ("https://" + v if "." in v else f"https://{'t.me' if k == 'telegram' else 'instagram.com'}/{v.lstrip('@')}")
        out.append({"label": label, "value": _handle(v), "kind": str(k), "href": href})
    return out


def kit(store, settings: dict | None = None) -> dict:
    """⇒ {name، palette، dark، fonts، has_logo، persona، look، source}."""
    s = settings or {}
    bs = _brand_setting(store)
    raw = None
    source = "default"
    if isinstance(s.get("colors"), (list, dict)) and s["colors"]:
        raw, source = s["colors"], "document"
    elif bs.get("colors"):
        raw, source = bs["colors"], "brand_kit"
    elif store is not None and isinstance(getattr(store, "colors", None), dict) and store.colors:
        raw, source = store.colors, "store"
    look = look_theme(s.get("look") or "")
    pal = colors.role_palette(raw, look)
    dark = colors.role_palette(raw, look, dark=True)
    hf = fonts.clean(s.get("heading_font") or bs.get("heading_font") or "", "")
    bf = fonts.clean(s.get("body_font") or bs.get("body_font") or "", "")
    from apps.stores import brand as store_brand

    return {"name": (store_brand.display_name(store) if store is not None else "") or getattr(store, "name", "") or "", "palette": pal, "dark": dark,
            "fonts": {"heading": hf or ("estedad" if fonts.known("estedad") else fonts.DEFAULT), "body": bf or fonts.DEFAULT},
            "has_logo": bool(store is not None and getattr(store, "logo", None) and getattr(store.logo, "name", "")),
            "persona": persona(store), "look": s.get("look") or "", "source": source, "tone": bs.get("tone", "")}
