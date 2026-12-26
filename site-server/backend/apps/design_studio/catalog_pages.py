"""قالب‌های صفحهٔ کاتالوگ: جلد، فهرست، متن، شبکهٔ محصول، محصولِ ویژه (hero)، فهرستِ قیمت، لوک‌بوک، گام‌ها، جداکننده و پشتِ جلد.

هر قالب یک «مشخصهٔ صفحه» (spec) را به عنصرهای صحنه (میلی‌متر) تبدیل می‌کند؛ شناسهٔ عنصرها پایدار است (``p<id>-name``…) تا ویرایش‌های کاربر
(overrides) بعد از بازسازیِ صفحه هم سرجایشان بمانند. متن‌ها فقط از مشخصه و محصولاتِ ثبت‌شده می‌آیند — چیزی از خودمان نمی‌سازیم.
"""
from __future__ import annotations

from apps.common import bidi as fa_bidi

from . import colors, images, products as prod, qr, scene, typeset
from .scene import gradient


def cell_dir(text) -> str:
    """جهتِ صریحِ یک خانهٔ جدول از نوعِ محتوایش (۱۲/۱۳): متنی با حرفِ فارسی ⇒ «rtl» (قطعه‌های کد/عدد/واحدِ داخلش در رندر جدا و چپ‌به‌راست می‌شوند)؛
    فقط کد/عدد/تلفن/واحدِ لاتین ⇒ «ltr». ورودی: text؛ خروجی: "rtl" | "ltr". به‌جای «auto» که جهت را از اولین حرفِ قوی می‌گرفت."""
    return fa_bidi.content_dir(str(text or ""))


def help_title(c: "Ctx") -> str:
    """عنوانِ کادرِ «راهِ تماس» زیرِ فهرست، متناسب با نوعِ فروشگاه (۱۲/۱۳). ورودی: c؛ خروجی: str.

    محصولِ دارای جدولِ سایز و کد ⇒ «برای قیمت و موجودی و سفارش با کد»؛ قیمتِ منتشرنشده (استعلامی) ⇒ «برای قیمت، موجودی و سفارش»؛ وگرنه (مثلاً
    نرم‌افزار/خدمت با قیمتِ منتشرشده) ⇒ «برای پرسش و سفارش». پیش‌تر عبارتِ کالای کددار برای همهٔ فروشگاه‌ها می‌آمد."""
    items = list((c.products or {}).values())
    if any(prod.size_table(p) for p in items):
        return "برای قیمت و موجودی و سفارش با کد"
    if any(p.get("price") is None and (p.get("price_note") or p.get("inquiry")) for p in items):
        return "برای قیمت، موجودی و سفارش"
    return "برای پرسش و سفارش"


PAGE_TYPES = ("cover", "toc", "text", "grid", "hero", "price_list", "lookbook", "steps", "divider", "back", "size_table")
PAGE_TYPE_FA = {"cover": "جلد", "toc": "فهرست مطالب", "text": "صفحهٔ متن", "grid": "شبکهٔ محصولات", "hero": "محصولِ ویژه", "price_list": "فهرستِ قیمت",
                "size_table": "جدولِ سایز و کد",
                "lookbook": "لوک‌بوک (تصویر)", "steps": "گام‌ها", "divider": "جداکننده", "back": "پشتِ جلد"}
LAYOUT_NAMES = {"grid": "شبکه", "hero": "محصولِ ویژه", "price_list": "فهرستِ قیمت", "lookbook": "لوک‌بوک"}

DEFAULTS = {"page_size": "A4", "orientation": "portrait", "bleed": 3.0, "margin": 0.0, "look": "", "colors": None, "heading_font": "", "body_font": "",
            "digits": "fa", "show_prices": True, "show_sku": False, "zero_price_label": "رایگان", "show_logo": True, "page_numbers": True,
            "title": "", "subtitle": "", "tagline": "", "date_text": "",
            # جاگیریِ عکسِ محصول در شبکه/فهرست: «cover» کادر را پر می‌کند (لبه‌ها بریده می‌شود)، «contain» کلِ کالا را بی‌برش نشان می‌دهد (عکسِ بلند/قوطی/اتصال)
            "image_fit": "cover"}


def page_geometry(settings: dict) -> tuple[float, float, float]:
    """اندازهٔ صفحهٔ کاتالوگ را از تنظیمات (قطع و جهت) می‌دهد: (عرض، ارتفاع، حاشیه).

    ورودی: settings؛ خروجی: tuple[float, float, float].
    """
    w, h = scene.PAGE_SIZES.get(settings.get("page_size"), scene.PAGE_SIZES["A4"])
    if settings.get("orientation") == "landscape":
        w, h = h, w
    return w, h, float(settings.get("bleed", 3.0) or 0)


class Ctx:
    """زمینهٔ ساختِ صفحه‌های کاتالوگ (اندازه، پالت، واحد، قیمت/متنِ محلی).

    متدها: cw, T, price.
    """
    def __init__(self, settings: dict, kit: dict, products: dict[int, dict], store_name: str, contacts: list[dict], *, toc: list | None = None,
                 total: int = 1, has_logo: bool = False, src=None):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: settings, kit, products, store_name, contacts, toc=None, total=1, has_logo=False، src=None (منبعِ عکس‌ها؛ برای دیدنِ اندازه و پس‌زمینهٔ عکس).
        فراخوانی می‌کند: page_geometry.
        """
        self.s = {**DEFAULTS, **(settings or {})}
        self.W, self.H, self.bleed = page_geometry(self.s)
        self.u = min(self.W, self.H) / 210.0
        self.m = float(self.s.get("margin") or 0) or round(14 * self.u, 1)
        self.pal = kit["palette"]
        self.hf, self.bf = kit["fonts"]["heading"], kit["fonts"]["body"]
        self.products = products
        self.store_name = store_name
        self.contacts = contacts
        self.toc = toc or []
        self.total = total
        self.has_logo = has_logo and bool(self.s.get("show_logo", True))
        self.digits = self.s.get("digits", "fa")
        self.index = 0
        self.src = src
        self._quality: dict[str, dict | None] = {}

    def quality(self, ref: str) -> dict | None:
        """اندازه و جنسِ عکس (images.ImageSource.quality)، یک بار برای هر عکس؛ بی منبع یا فایلِ نبود ⇒ None."""
        if ref and ref not in self._quality:
            self._quality[ref] = self.src.quality(ref) if self.src is not None else None
        return self._quality.get(ref)

    def fit(self, ref: str, w: float, h: float) -> str:
        """«cover» یا «contain» برای این عکس در این کادر: انتخابِ کاربر، وگرنه هر جا پر کردنِ کادر خودِ کالا را ببُرد عکس کامل می‌آید."""
        if self.s.get("image_fit") == "contain":
            return "contain"
        return "contain" if images.crop_cuts(self.quality(ref), w, h) else "cover"

    @property
    def cw(self) -> float:
        """ویژگیِ محاسبه‌شدهٔ «cw» (بدونِ پرانتز خوانده می‌شود)

        خروجی: float.
        """
        return self.W - 2 * self.m

    def T(self, text) -> str:
        """اعدادِ متن را با رقم‌های انتخاب‌شدهٔ سند (فارسی/لاتین) تایپ‌ست می‌کند.

        ورودی: text؛ خروجی: str.
        """
        return typeset.digits(text, self.digits)

    def price(self, p: dict) -> str:
        """قیمتِ محصول را به متنِ نمایشی تبدیل می‌کند؛ اگر نمایشِ قیمت خاموش باشد رشتهٔ خالی.

        ورودی: p؛ خروجی: str. محصولِ بی‌قیمتِ «استعلام» (``price=None`` + ``price_note``) برچسبِ «استعلام قیمت» را می‌گیرد، نه «رایگان».
        """
        if not self.s.get("show_prices", True):
            return ""
        if p.get("price") is None and p.get("price_note"):
            return str(p["price_note"])
        txt = typeset.price_text(p.get("price"), p.get("currency", "IRT"), self.digits, self.s.get("zero_price_label", "رایگان"))
        if not txt:                                          # قیمتِ تومانی ندارد ولی هزینه‌اش را خودِ فروشگاه نوشته (مثلاً «۵۰ توکن») ⇒ همان؛ وگرنه خطِ تیره، نه سلولِ خالی
            cost = next((str(v) for k, v in (p.get("attrs") or []) if str(k).startswith(("هزینه", "قیمت")) and "معادل" not in str(k) and str(v).strip()), "")
            return self.T(cost) if cost else "—"
        return txt


# ───────────────────────────── اجزای مشترک

def _footer(c: Ctx, els: list, dark: bool = False) -> None:
    """پاورقیِ صفحه (نام فروشگاه/شمارهٔ صفحه) را به فهرستِ عناصر اضافه می‌کند.

    ورودی: c, els, dark=False؛ خروجی: None.
    فراخوانی‌شده از: همین فایل: toc, text_page, steps_page, divider….
    """
    pal, u = c.pal, c.u
    y = c.H - c.m - 4.5 * u
    col = "#ffffff" if dark else pal["muted"]
    els.append(scene.line("ft-line", c.m, y - 2 * u, c.W - c.m, y - 2 * u, pal["line"] if not dark else colors.mix(pal["secondary"], "#ffffff", 0.25), 0.25 * u))
    els.append(scene.text("ft-name", c.W / 2, y, c.W / 2 - c.m, 4.5 * u, c.store_name, font=c.bf, weight=500, size=2.9 * u, color=col, align="right", valign="middle",
                          max_lines=1, lh=1.2, role="footer"))
    if c.s.get("page_numbers", True):
        els.append(scene.text("ft-num", c.m, y, 30 * u, 4.5 * u, str(c.index + 1), font=c.bf, weight=700, size=3.2 * u, color=pal["primary"] if not dark else "#ffffff",
                              align="left", valign="middle", max_lines=1, lh=1.2, role="page-number"))


def _heading(c: Ctx, els: list, title: str, kicker: str = "", dark: bool = False, y: float | None = None) -> float:
    """تیترِ صفحه با میلهٔ رنگی ⇒ y بعدی."""
    pal, u = c.pal, c.u
    y = c.m + 2 * u if y is None else y
    col = "#ffffff" if dark else pal["text"]
    if kicker:
        els.append(scene.text("kicker", c.m, y, c.cw, 5 * u, kicker, font=c.bf, weight=600, size=3.3 * u, color=pal["primary"] if not dark else pal["accent"],
                              max_lines=1, align="right"))
        y += 5 * u
    els.append(scene.text("title", c.m, y, c.cw, 12 * u, title, font=c.hf, weight=800, size=8 * u, color=col, lh=1.3, max_lines=1, shrink=0.35, align="right"))
    els.append(scene.rect("bar", c.W - c.m - 22 * u, y + 11.5 * u, 22 * u, 1.3 * u, pal["primary"] if not dark else pal["accent"], radius=0.65 * u))
    return y + 18 * u


def _logo_tile(c: Ctx, els: list, x: float, y: float, size: float, *, id: str = "logo") -> None:
    """کاشیِ لوگو را در جای داده‌شده می‌گذارد؛ بدونِ لوگو چیزی نمی‌افزاید.

    ورودی: c, els, x, y, size, id='logo'؛ خروجی: None.
    """
    if not c.has_logo:
        return
    u = c.u
    els.append(scene.rect(id + "-tile", x, y, size, size, "#ffffff", radius=size * 0.22, shadow={"dx": 0, "dy": 0.6 * u, "blur": 2 * u, "color": "#000000", "opacity": 0.12}))
    els.append(scene.image(id, x + size * 0.14, y + size * 0.14, size * 0.72, size * 0.72, "logo", fit="contain", role="logo", alt=c.store_name))


def _pill(c: Ctx, els: list, id: str, x: float, y: float, text: str, *, size: float, fill: str, color: str, h: float, align: str = "left", max_w: float | None = None) -> float:
    """قرصِ قیمت؛ x لبهٔ چپ (align=left) یا لبهٔ راست (align=right). ⇒ پهنا."""
    wt = typeset.measure(text, c.bf, 700, size) + h * 1.1
    if max_w:
        wt = min(wt, max_w)
    x0 = x if align == "left" else x - wt
    els.append(scene.rect(id + "-bg", x0, y, wt, h, fill, radius=h / 2))
    els.append(scene.text(id, x0, y, wt, h, text, font=c.bf, weight=700, size=size, color=color, align="center", valign="middle", max_lines=1, shrink=0.3, role="price"))
    return wt


def _placeholder(c: Ctx, els: list, id: str, x: float, y: float, w: float, h: float, label: str, radius: float) -> None:
    """جای‌نگهدارِ تصویر (مستطیلِ گرادیانی) را به عناصر اضافه می‌کند.

    ورودی: c, els, id, x, y, w, h, label…؛ خروجی: None.
    فراخوانی‌شده از: همین فایل: _product_image.
    """
    pal = c.pal
    els.append(scene.rect(id, x, y, w, h, gradient(135, (0, pal["light"], 1), (1, pal["accent"], 1)), radius=radius))
    if label and w >= 28 * c.u and h >= 16 * c.u:           # جعبهٔ خالیِ گرادیان نمی‌ماند: نامِ کالا (دو-سه خط) روی کارتِ تایپوگرافیک
        els.append(scene.text(id + "-ch", x + 3 * c.u, y, w - 6 * c.u, h, label, font=c.hf, weight=800, size=min(w * 0.14, h * 0.28, 6.5 * c.u), color=pal["primary"], align="center",
                              valign="middle", opacity=0.9, max_lines=3, shrink=0.35, lh=1.3))
    else:
        els.append(scene.text(id + "-ch", x, y, w, h, (label or "؟")[:1], font=c.hf, weight=800, size=min(w, h) * 0.45, color=pal["primary"], align="center", valign="middle",
                              opacity=0.55, max_lines=1))


def _product_image(c: Ctx, els: list, id: str, p: dict, x, y, w, h, radius) -> None:
    """عکسِ محصول را در کادر می‌گذارد؛ اگر عکس نبود جای‌نگهدار.

    ورودی: c, els, id, p, x, y, w, h…؛ خروجی: None.
    فراخوانی می‌کند: _placeholder.
    فراخوانی‌شده از: همین فایل: grid, price_list.
    """
    ref = (p.get("images") or [""])[0]
    if ref:
        fit = c.fit(ref, w, h)                                   # کالای بلند و پوسترِ نوشته‌دار در شبکه بریده نمی‌شود
        els.append(scene.image(id, x, y, w, h, ref, fit=fit, radius=radius, role="product-image", alt=p.get("name", "")))
    else:
        _placeholder(c, els, id, x, y, w, h, p.get("name", ""), radius if not isinstance(radius, list) else radius[0])


def _reach(c: Ctx) -> dict | None:
    """اولین راهِ تماسِ مستقیم (واتساپ/تلفن) از پروفایلِ فروشگاه؛ نبود ⇒ None."""
    return next((x for x in c.contacts if x.get("kind") in ("whatsapp", "phone") and x.get("value")), None)


def _contact_strip(c: Ctx, els: list, y: float, h: float = 0) -> float:
    """نوارِ «راهِ سفارش» (عنوانِ متناسب با فروشگاه + شمارهٔ ثبت‌شده) در پهنای صفحه؛ خروجی: y بعدی. بی‌تماس ⇒ همان y و چیزی کشیده نمی‌شود."""
    r, u, pal = _reach(c), c.u, c.pal
    if not r:
        return y
    h = h or 16 * u
    els.append(scene.rect("help-box", c.m, y, c.cw, h, pal["light"], radius=3 * u, stroke={"color": pal["line"], "w": 0.25 * u}))
    els.append(scene.text("help-title", c.m + c.cw / 2, y, c.cw / 2 - 6 * u, h, help_title(c), font=c.hf, weight=700, size=4.2 * u, color=pal["primary"], align="right", valign="middle",
                          max_lines=1, shrink=0.4))
    els.append(scene.text("help-value", c.m + 6 * u, y, c.cw / 2 - 8 * u, h, f"{r['label']}: {r['value']}", font=c.bf, weight=700, size=4.6 * u, color=pal["text"], align="left",
                          valign="middle", max_lines=1, shrink=0.4, **({"link": {"url": r["href"]}} if r.get("href") else {})))
    return y + h


def _spec_table(c: Ctx, els: list, id: str, x: float, y: float, w: float, rows: list[tuple[str, str]], *, size: float, max_h: float, lead: float = 0.34, lines: int = 2) -> float:
    """جدولِ دوستونهٔ «نام | مقدار» از ``products.buyer_specs``؛ ردیفی که در ``max_h`` جا نشود کشیده نمی‌شود (نصفه یا روی‌هم نه). خروجی: y زیرِ آخرین ردیف."""
    pal, u = c.pal, c.u
    kw, pad, y0, k = w * lead, size * 0.75, y, 0
    for i, (key, val) in enumerate(rows):
        vw = w - kw - 2 * pad
        lay = typeset.layout_text(c.T(val), font=c.bf, weight=600, size=size, w=vw, lh=1.4, max_lines=lines, shrink=0.15)
        h = max(size * 2.15, lay["h"] + size * 0.8)
        if y + h > y0 + max_h + 0.01:
            continue
        if k % 2 == 0:
            els.append(scene.rect(f"{id}-r{i}", x, y, w, h, pal["light"], radius=size * 0.35))
        els.append(scene.text(f"{id}-k{i}", x + w - kw - pad / 2, y, kw - pad / 2, h, key, font=c.bf, weight=500, size=size * 0.94, color=pal["muted"], align="right", valign="middle",
                              lh=1.25, max_lines=2, shrink=0.3))
        els.append(scene.text(f"{id}-v{i}", x + pad, y, vw, h, val, font=c.bf, weight=600, size=size, color=pal["text"], align="right", valign="middle", lh=1.4, max_lines=lines,
                              shrink=0.15, dir=cell_dir(val)))
        y += h
        k += 1
    return y


def _text_h(c: Ctx, text: str, size: float, w: float, lh: float, lines: int, weight: int = 400, font: str = "") -> float:
    """بلندیِ واقعیِ یک متن در این پهنا (برای چیدنِ پشتِ سرِ هم، بی جای خالی و بی روی‌هم‌افتادن)."""
    return typeset.layout_text(c.T(text), font=font or c.bf, weight=weight, size=size, w=w, lh=lh, max_lines=lines)["h"] if text else 0.0


def _shown_price(c: Ctx, p: dict) -> str:
    """قیمتِ روی کارت؛ «—» (بی قیمت و بی یادداشت) قرص نمی‌گیرد."""
    t = c.price(p)
    return "" if t == "—" else t


def _scene_ratio(c: Ctx, ref: str) -> float:
    """نسبتِ پهنا به بلندیِ عکسی که صحنه/پوستر است (نه کالا روی زمینهٔ ساده)؛ کالا یا عکسِ ناشناخته ⇒ ۰. قابِ صحنه به نسبتِ خودش است تا نوارِ سفید نداشته باشد و بریده نشود."""
    q = c.quality(ref) if ref else None
    return q["w"] / (q["h"] or 1) if q and not q.get("alpha") and q.get("plain", 0) < 0.6 else 0.0


def _picture_card(c: Ctx, els: list, pid: str, p: dict, x: float, y: float, w: float, h: float) -> None:
    """قابِ بزرگِ عکسِ محصول: عکسی که کامل (contain) می‌آید روی کارتِ سفید با حاشیه می‌نشیند؛ عکسی که کادر را پر می‌کند تا لبهٔ قاب می‌آید."""
    pal, u = c.pal, c.u
    els.append(scene.rect(pid + "-card", x, y, w, h, "#ffffff", radius=4 * u, stroke={"color": pal["line"], "w": 0.25 * u},
                          shadow={"dx": 0, "dy": 0.8 * u, "blur": 2.5 * u, "color": "#000000", "opacity": 0.07}))
    ref = (p.get("images") or [""])[0]
    pad = 5 * u if ref and c.fit(ref, w, h) == "contain" else 0
    _product_image(c, els, pid + "-img", p, x + pad, y + pad, w - 2 * pad, h - 2 * pad, (4 * u if not pad else 1.5 * u))


def _feature(c: Ctx, els: list, p: dict, y: float, bottom: float) -> None:
    """یک کالا در یک صفحه: عکسِ بزرگ، نام، معرفی، جدولِ مشخصات، قیمت و راهِ سفارش؛ بلندیِ عکس هر چه از متن می‌ماند را می‌گیرد تا صفحه نیمه‌خالی نماند.

    صفحهٔ خوابیده ⇒ عکس نیمهٔ راست، متن نیمهٔ چپ."""
    pal, u, m = c.pal, c.u, c.m
    pid, price = f"p{p['id']}", _shown_price(c, p)
    specs, text = prod.buyer_specs(p, 9), prod.pitch(p, 560)
    wide = c.W > c.H * 1.05
    strip = 16 * u + 5 * u if _reach(c) else 0
    area = bottom - y - strip
    tw = c.cw * 0.5 - 4 * u if wide else c.cw
    nw = tw if wide or not price else tw - min(tw * 0.4, typeset.measure(price, c.bf, 700, 5.4 * u) + 11 * u) - 5 * u
    name_h = _text_h(c, p["name"], 7.4 * u, nw, 1.3, 2, 800, c.hf)
    text_h = _text_h(c, text, 4.3 * u, tw, 1.8, 7)
    ghost: list = []
    spec_h = _spec_table(c, ghost, "g", 0, 0, tw, specs, size=4 * u, max_h=area * (0.6 if wide else 0.42)) if specs else 0.0
    if wide:
        _picture_card(c, els, pid, p, c.W - m - (c.cw * 0.5 - 4 * u), y, c.cw * 0.5 - 4 * u, area)
        x, ty = m, y
    else:
        need = name_h + 4 * u + (text_h + 5 * u if text else 0) + spec_h
        ih = min(area * 0.66, max(area * 0.34, area - need - 8 * u))
        ratio = _scene_ratio(c, (p.get("images") or [""])[0])
        if ratio >= 1.2:
            ih = min(ih, c.cw / ratio)
        slack = min(8 * u, max(0.0, area - need - 8 * u - ih) / 4)   # جای مانده بینِ بخش‌ها پخش می‌شود، نه یکجا پایینِ صفحه
        _picture_card(c, els, pid, p, m, y, c.cw, ih)
        x, ty = m, y + ih + 7 * u + slack
    els.append(scene.text(pid + "-name", x + tw - nw, ty, nw, name_h + 1 * u, p["name"], font=c.hf, weight=800, size=7.4 * u, color=pal["text"], lh=1.3, max_lines=2, shrink=0.3, align="right"))
    if price:
        py = ty if not wide else y + area - 11 * u
        _pill(c, els, pid + "-price", x, py, price, size=5.4 * u, fill=pal["primary"], color=pal["on_primary"], h=11 * u, max_w=tw * (1 if wide else 0.4))
        if p.get("compare_at") and p.get("price") and p["compare_at"] > p["price"]:
            els.append(scene.text(pid + "-old", x, py + 11.5 * u if not wide else py - 6 * u, tw * 0.4, 5 * u, c.price({**p, "price": p["compare_at"]}), font=c.bf, size=3.4 * u, color=pal["muted"],
                                  align="left", max_lines=1, strike=True))
    ty += name_h + 4 * u + (0 if wide else slack)
    end = y + area - (14 * u if wide and price else 0)
    if text:
        h = min(text_h, max(0.0, end - ty - min(spec_h, (end - ty) * 0.5)))
        if h > 7 * u:
            els.append(scene.text(pid + "-desc", x, ty, tw, h + 0.5 * u, text, font=c.bf, size=4.3 * u, color=pal["text"], lh=1.8, max_lines=max(1, int(round(h / (4.3 * u * 1.8)))), align="right"))
            ty += h + 5 * u + (0 if wide else slack)
    if specs:
        _spec_table(c, els, pid + "-sp", x, ty, tw, specs, size=4 * u, max_h=end - ty)
    if strip:
        _contact_strip(c, els, bottom - 16 * u)


def _wide_cards(c: Ctx, els: list, items: list[dict], y: float, bottom: float) -> None:
    """دو یا سه کالا در صفحهٔ ایستاده: کارت‌های پهنِ تمام‌عرض (عکس راست، نام و معرفی و مشخصات و قیمت چپ) که کلِ صفحه را پر می‌کنند."""
    pal, u, m = c.pal, c.u, c.m
    n, gap = len(items), 5 * u
    if n == 2 and _reach(c):
        _contact_strip(c, els, bottom - 16 * u)
        bottom -= 16 * u + gap
    ch = (bottom - y - gap * (n - 1)) / n
    pad = 4 * u
    iw = min(c.cw * 0.42, ch * 1.05)
    k = 1.0 if n == 2 else 0.88
    for i, p in enumerate(items):
        yy, pid, price = y + i * (ch + gap), f"p{p['id']}", _shown_price(c, p)
        els.append(scene.rect(pid + "-card", m, yy, c.cw, ch, pal["surface"], radius=4 * u, stroke={"color": pal["line"], "w": 0.25 * u},
                              shadow={"dx": 0, "dy": 0.8 * u, "blur": 2.5 * u, "color": "#000000", "opacity": 0.07}))
        els.append(scene.rect(pid + "-imgbg", c.W - m - pad - iw, yy + pad, iw, ch - 2 * pad, "#ffffff", radius=2.5 * u, role="decor"))
        _product_image(c, els, pid + "-img", p, c.W - m - pad - iw, yy + pad, iw, ch - 2 * pad, 2.5 * u)
        x, tw = m + pad + 1 * u, c.cw - iw - 3 * pad - 1 * u
        ty = yy + pad + 1 * u
        name_h = _text_h(c, p["name"], 5.6 * u * k, tw, 1.3, 2, 800, c.hf)
        els.append(scene.text(pid + "-name", x, ty, tw, name_h + 0.5 * u, p["name"], font=c.hf, weight=800, size=5.6 * u * k, color=pal["text"], lh=1.3, max_lines=2, shrink=0.25, align="right"))
        ty += name_h + 2.5 * u * k
        ph = 9 * u * k if price else 0
        end = yy + ch - pad - (ph + 3 * u if price else 0)
        specs, text = prod.buyer_specs(p, 7), prod.pitch(p, 230 if n == 2 else 150)
        fs, lh = 3.6 * u * k, 1.7
        lines = 5 if n == 2 else 3
        if not specs:
            text, lines = prod.pitch(p, 520), max(lines, int((end - ty) / (fs * lh)))
        th = min(_text_h(c, text, fs, tw, lh, lines), end - ty)
        if text and th > fs * lh * 0.9:
            els.append(scene.text(pid + "-desc", x, ty, tw, th + 0.5 * u, text, font=c.bf, size=fs, color=pal["muted"], lh=lh, max_lines=max(1, int(round(th / (fs * lh)))), align="right"))
            ty += th + 3 * u * k
        if specs:
            _spec_table(c, els, pid + "-sp", x, ty, tw, specs, size=3.5 * u * k, max_h=end - ty, lead=0.36)
        if price:
            _pill(c, els, pid + "-price", x, yy + ch - pad - ph, price, size=4.4 * u * k, fill=pal["primary"], color=pal["on_primary"], h=ph, max_w=tw)
        if c.s.get("show_sku") and p.get("sku"):
            els.append(scene.text(pid + "-sku", x + tw * 0.5, yy + ch - pad - 9 * u * k, tw * 0.5, 9 * u * k, p["sku"], font=c.bf, size=3 * u * k, color=pal["muted"], align="right",
                                  valign="middle", max_lines=1))


def _pids(spec: dict, c: Ctx) -> list[dict]:
    """شناسه‌های محصولِ spec را به فهرستِ محصول‌های همان سند تبدیل می‌کند.

    ورودی: spec, c؛ خروجی: list[dict].
    فراخوانی‌شده از: همین فایل: grid, hero, price_list.
    """
    out = []
    for pid in spec.get("products") or []:
        try:
            p = c.products.get(int(pid))
        except (TypeError, ValueError):
            p = None
        if p:
            out.append(p)
    return out


# ───────────────────────────── جلد

def _cover_picture(c: Ctx, ref: str, top: float, top_tall: float, bottom: float) -> list[dict]:
    """عکسِ جلد بی آنکه کالا یا نوشتهٔ عکس بریده شود؛ خروجی: عنصرها.

    کادرِ پهن اگر چیزی از عکس نبُرد همان می‌ماند. وگرنه: کالای پس‌زمینهٔ یک‌دست/شفاف روی کارتِ سفید می‌نشیند (سایهٔ مستطیلی پشتِ عکسِ شفاف لکه می‌شد)،
    و صحنه/پوستر قابی به نسبتِ خودش می‌گیرد؛ عکسِ ایستاده از بالاتر (top_tall) شروع می‌شود تا ریز نشود."""
    u, m = c.u, c.m
    drop = {"dx": 0, "dy": 2 * u, "blur": 6 * u, "color": "#000000", "opacity": 0.3}
    q = c.quality(ref)
    product = bool(q) and (q.get("alpha") or q.get("plain", 0) >= 0.6)
    if not q or (product and not q.get("alpha") and c.fit(ref, c.cw, bottom - top) != "contain"):
        return [scene.image("hero", m, top, c.cw, bottom - top, ref, radius=6 * u, role="cover-image", shadow=drop)]
    ratio = q["w"] / (q["h"] or 1)
    if not product or ratio < 1.25:                                   # به اندازه‌ای که عکس لازم دارد بالا می‌آید، نه بیشتر
        top = max(top_tall, min(top, bottom - c.cw / ratio))
    box_h = bottom - top
    if product:
        pad = 6 * u
        return [scene.rect("hero-card", m, top, c.cw, box_h, "#ffffff", radius=6 * u, shadow=drop, role="decor"),
                scene.image("hero", m + pad, top + pad, c.cw - 2 * pad, box_h - 2 * pad, ref, fit="contain", role="cover-image")]
    w = min(c.cw, box_h * ratio)
    h = w / ratio
    return [scene.image("hero", c.W - m - w, bottom - h, w, h, ref, radius=6 * u, role="cover-image", shadow=drop)]


def cover(spec: dict, c: Ctx) -> dict:
    """صفحهٔ «جلد» کاتالوگ (لوگو، عنوان).

    ورودی: spec, c؛ خروجی: dict.
    فراخوانی می‌کند: _logo_tile.
    """
    pal, u, W, H, m = c.pal, c.u, c.W, c.H, c.m
    els: list[dict] = []
    bg = gradient(150, (0, pal["secondary"], 1), (1, colors.darken(pal["primary"], 0.1), 1))
    els.append(scene.ellipse("deco1", W * 0.45, -H * 0.12, W * 0.95, W * 0.95, pal["accent"], opacity=0.10, role="decor"))
    els.append(scene.ellipse("deco2", -W * 0.28, H * 0.55, W * 0.8, W * 0.8, pal["primary"], opacity=0.28, role="decor"))
    els.append(scene.ellipse("deco3", W * 0.62, H * 0.72, W * 0.45, W * 0.45, "#ffffff", opacity=0.05, role="decor"))
    _logo_tile(c, els, W - m - 24 * u, m, 24 * u)
    title = spec.get("title") or c.s.get("title") or c.store_name
    sub = spec.get("subtitle") or c.s.get("subtitle") or "کاتالوگ محصولات"
    y = H * 0.20
    els.append(scene.text("kicker", m, y, c.cw, 6 * u, sub, font=c.bf, weight=600, size=4.6 * u, color=pal["accent"], max_lines=1, align="right", shrink=0.4))
    els.append(scene.rect("bar", W - m - 30 * u, y + 8.5 * u, 30 * u, 1.6 * u, pal["accent"], radius=0.8 * u))
    els.append(scene.text("title", m, y + 13 * u, c.cw, 40 * u, title, font=c.hf, weight=800, size=19 * u, color="#ffffff", lh=1.25, max_lines=2, shrink=0.45, align="right"))
    tag = spec.get("tagline") or c.s.get("tagline")
    if tag:
        els.append(scene.text("tagline", m, y + 56 * u, c.cw * 0.8, 14 * u, tag, font=c.bf, weight=400, size=5 * u, color="#ffffff", opacity=0.9, lh=1.6, max_lines=3, align="right"))
    img = spec.get("image")
    if img:
        els += _cover_picture(c, img, H * 0.60, H * (0.47 if tag else 0.42), H - m - 12 * u)
    date = spec.get("date_text") or c.s.get("date_text")
    if date:
        els.append(scene.text("date", m, H - m - 6 * u, c.cw / 2, 6 * u, date, font=c.bf, weight=500, size=3.8 * u, color="#ffffff", opacity=0.85, align="right", valign="middle", max_lines=1))
    return {"bg": bg, "elements": els}


# ───────────────────────────── فهرست

def toc(spec: dict, c: Ctx) -> dict:
    """صفحهٔ «فهرستِ مطالب» کاتالوگ را از روی spec می‌سازد و صحنهٔ صفحه را برمی‌گرداند.

    تا ۱۶ ردیف: یک ستون با ردیف‌های بلند (فضای صفحه پر می‌شود)؛ بیشتر: دو ستونِ فشرده؛ بیش از ۴۴ ردیف: ردیف‌های آخر «…». زیرِ ردیف‌ها (اگر جا هست)
    کادرِ «برای قیمت و موجودی» با راهِ تماسِ ثبت‌شده می‌آید تا نیمهٔ پایینِ صفحه خالی نماند.

    ورودی: spec, c؛ خروجی: dict.
    فراخوانی می‌کند: _heading, _footer.
    """
    pal, u = c.pal, c.u
    els: list[dict] = []
    y = _heading(c, els, spec.get("title") or "فهرست مطالب", kicker=c.store_name)
    rows = [t for t in c.toc if t["id"] != spec["id"]]
    bottom = c.H - c.m - 10 * u
    contact = next((x for x in c.contacts if x.get("kind") in ("whatsapp", "phone") and x.get("value")), None)
    reserve = 30 * u if contact else 0
    avail = bottom - reserve - y
    two = len(rows) > 16
    per_col = 22 if two else 16
    shown = rows[:per_col * (2 if two else 1)]
    cols = 2 if two else 1
    n_rows = max(1, -(-len(shown) // cols))
    rh = min((13 if two else 20) * u, avail / n_rows)
    gap_x = 5 * u
    cw = (c.cw - gap_x * (cols - 1)) / cols
    fs = (3.8 if two else 4.8) * u
    for i, t in enumerate(shown):
        col, r = divmod(i, n_rows)
        x0 = c.W - c.m - cw - col * (cw + gap_x)                      # ستونِ اول سمتِ راست (راست‌چین)
        ry = y + r * rh
        n = typeset.digits(str(t["index"] + 1), c.digits)
        h = rh - 1.5 * u
        d = min(7 * u, h * 0.8)
        els.append(scene.rect(f"row{i}", x0, ry, cw, h, pal["surface"] if r % 2 == 0 else pal["light"], radius=2 * u, link={"page": t["id"]}))
        els.append(scene.ellipse(f"dot{i}", x0 + cw - d - 2 * u, ry + (h - d) / 2, d, d, pal["primary"]))
        els.append(scene.text(f"num{i}", x0 + cw - d - 2 * u, ry + (h - d) / 2, d, d, str(t["index"] + 1), font=c.bf, weight=700, size=min(3.2 * u, d * 0.5),
                              color=pal["on_primary"], align="center", valign="middle", max_lines=1))
        els.append(scene.text(f"name{i}", x0 + 14 * u, ry, cw - d - 18 * u - 14 * u, h, t["title"], font=c.bf, weight=600, size=fs, color=pal["text"],
                              valign="middle", max_lines=1, shrink=0.3, align="right", link={"page": t["id"]}))
        els.append(scene.text(f"pg{i}", x0 + 2 * u, ry, 12 * u, h, n, font=c.bf, weight=700, size=3.6 * u, color=pal["primary"], valign="middle", align="left", max_lines=1))
    if len(rows) > len(shown):
        els.append(scene.text("more", c.m, y + n_rows * rh, c.cw, 6 * u, "… و بخش‌های بعدی (فهرستِ کامل در پایین‌ترین صفحه‌ها)", font=c.bf, size=3 * u, color=pal["muted"], align="right", max_lines=1))
    if contact:
        by = bottom - reserve + 4 * u
        els.append(scene.rect("help-box", c.m, by, c.cw, 22 * u, pal["light"], radius=3 * u, stroke={"color": pal["line"], "w": 0.25 * u}))
        els.append(scene.text("help-title", c.m + 6 * u, by + 3 * u, c.cw - 12 * u, 6 * u, help_title(c), font=c.hf, weight=700, size=4.2 * u, color=pal["primary"],
                              align="right", max_lines=1, shrink=0.3))
        els.append(scene.text("help-value", c.m + 6 * u, by + 10 * u, c.cw - 12 * u, 9 * u, f"{contact['label']}: {contact['value']}", font=c.bf, weight=600, size=4.6 * u,
                              color=pal["text"], align="right", valign="middle", max_lines=1, shrink=0.3, **({"link": {"url": contact["href"]}} if contact.get("href") else {})))
    _footer(c, els)
    return {"bg": pal["bg"], "elements": els}


# ───────────────────────────── صفحهٔ متن و گام‌ها و جداکننده

def text_page(spec: dict, c: Ctx) -> dict:
    """صفحهٔ متنیِ کاتالوگ (مثل «دربارهٔ ما»).

    ورودی: spec, c؛ خروجی: dict.
    فراخوانی می‌کند: _heading, _footer.
    """
    pal, u = c.pal, c.u
    els: list[dict] = []
    y = _heading(c, els, spec.get("title") or "دربارهٔ ما", kicker=spec.get("kicker", ""))
    img = spec.get("image")
    if img:
        h_img = c.H * 0.28
        els.append(scene.image("image", c.m, y, c.cw, h_img, img, radius=4 * u, role="image"))
        y += h_img + 8 * u
    paras = [p for p in (spec.get("paragraphs") or []) if str(p).strip()]
    bottom = c.H - c.m - 10 * u
    n = len(paras)
    fs = (5.4 if sum(len(str(p)) for p in paras) < 420 else 4.3) * u              # متنِ کوتاه درشت‌تر تا صفحه خالی نماند
    for i, p in enumerate(paras):
        share = (bottom - y) / max(1, n - i)
        h = min(share - 3 * u, 70 * u)
        els.append(scene.text(f"p{i}", c.m, y, c.cw, h, p, font=c.bf, weight=400, size=fs, color=pal["text"], lh=1.85, shrink=0.2, justify=False, align="right"))
        lay = typeset.layout_text(c.T(p), font=c.bf, weight=400, size=fs, w=c.cw, h=h, lh=1.85, shrink=0.2)
        y += min(h, lay["h"]) + 6 * u
    stats = [s for s in (spec.get("stats") or []) if isinstance(s, dict) and s.get("value") and s.get("label")][:3]
    if stats:                                                       # عددهای واقعیِ همین کاتالوگ (خانواده/کد از دادهٔ ثبت‌شده) در یک ردیفِ کارت
        gap = 4 * u
        sw = (c.cw - gap * (len(stats) - 1)) / len(stats)
        sh = 30 * u
        sy = y + 8 * u                                              # کارت‌ها درست زیرِ متن (نه چسبیده به پایینِ صفحه)
        for i, s in enumerate(stats):
            x = c.W - c.m - sw - i * (sw + gap)
            els.append(scene.rect(f"stat{i}-bg", x, sy, sw, sh, pal["light"], radius=3 * u, stroke={"color": pal["line"], "w": 0.25 * u}))
            els.append(scene.text(f"stat{i}-v", x, sy + 4 * u, sw, 14 * u, str(s["value"]), font=c.hf, weight=800, size=11 * u, color=pal["primary"], align="center", valign="middle",
                                  max_lines=1, shrink=0.4))
            els.append(scene.text(f"stat{i}-l", x + 3 * u, sy + 19 * u, sw - 6 * u, 8 * u, str(s["label"]), font=c.bf, weight=500, size=3.4 * u, color=pal["muted"], align="center",
                                  max_lines=2, shrink=0.2))
        y = sy + sh
    contact = _reach(c)
    pics = [r for r in (spec.get("pictures") or []) if r][:3]
    room = bottom - y - 8 * u - (32 * u if contact else 0)
    if pics and room > 38 * u:                                      # جای خالیِ زیرِ متن: عکسِ چند کالای همین کاتالوگ (نه صفحهٔ نیمه‌سفید)
        ph, gap = min(room, 92 * u), 4 * u
        pw = (c.cw - gap * (len(pics) - 1)) / len(pics)
        ratios = [_scene_ratio(c, r) for r in pics]
        if all(ratios):                                             # صحنه‌های برند (نه کالای زمینه‌سفید): همه هم‌بلندی و هر کدام به نسبتِ خودش، بی بُرش
            ph = min(ph, (c.cw - gap * (len(pics) - 1)) / sum(ratios))
        for i, r in enumerate(pics):
            if all(ratios):
                iw = ph * ratios[i]
                px = c.W - c.m - iw - sum(ph * q + gap for q in ratios[:i]) - (c.cw - gap * (len(pics) - 1) - ph * sum(ratios)) / 2
                els.append(scene.image(f"pic{i}", px, y + 8 * u, iw, ph, r, radius=3 * u, role="image"))
                continue
            px = c.W - c.m - pw - i * (pw + gap)
            els.append(scene.rect(f"pic{i}-bg", px, y + 8 * u, pw, ph, "#ffffff", radius=3 * u, stroke={"color": pal["line"], "w": 0.25 * u}, role="decor"))
            pad = 2.5 * u if c.fit(r, pw, ph) == "contain" else 0
            els.append(scene.image(f"pic{i}", px + pad, y + 8 * u + pad, pw - 2 * pad, ph - 2 * pad, r, fit="contain" if pad else "cover", radius=0 if pad else 3 * u, role="image"))
        y += 8 * u + ph
    if contact and y + 32 * u < bottom + 0.5 * u:                   # راهِ استعلام و سفارش (از پروفایل) زیرِ عددها
        by = y + 8 * u
        els.append(scene.rect("order-box", c.m, by, c.cw, 24 * u, pal["primary"], radius=3 * u))
        els.append(scene.text("order-title", c.m + 6 * u, by + 3 * u, c.cw - 12 * u, 7 * u, prod.order_lead(list(c.products.values())), font=c.hf, weight=700, size=4.6 * u, color=pal["on_primary"],
                              align="right", max_lines=1, shrink=0.3))
        els.append(scene.text("order-value", c.m + 6 * u, by + 11 * u, c.cw - 12 * u, 9 * u, f"{contact['label']}: {contact['value']}", font=c.bf, weight=600, size=4.8 * u,
                              color=pal["on_primary"], align="right", valign="middle", max_lines=1, shrink=0.3, **({"link": {"url": contact["href"]}} if contact.get("href") else {})))
    _footer(c, els)
    return {"bg": pal["bg"], "elements": els}


def steps_page(spec: dict, c: Ctx) -> dict:
    """صفحهٔ «گام‌ها/روند» کاتالوگ.

    ورودی: spec, c؛ خروجی: dict.
    فراخوانی می‌کند: _heading, _footer.
    """
    pal, u = c.pal, c.u
    els: list[dict] = []
    y = _heading(c, els, spec.get("title") or "گام‌ها", kicker=spec.get("kicker", ""))
    steps = [s for s in (spec.get("steps") or []) if isinstance(s, dict)][:7]
    avail = c.H - c.m - 12 * u - y
    sh = min(38 * u, avail / max(1, len(steps)))
    for i, s in enumerate(steps):
        sy = y + i * sh
        cx = c.W - c.m - 6 * u
        if i < len(steps) - 1:
            els.append(scene.line(f"conn{i}", cx + 6 * u - 6 * u, sy + 13 * u, cx, sy + sh - 1 * u, pal["line"], 0.5 * u) if False else
                       scene.rect(f"conn{i}", cx + 5.2 * u, sy + 12.5 * u, 0.8 * u, sh - 12 * u, pal["accent"]))
        els.append(scene.ellipse(f"dot{i}", cx, sy, 12 * u, 12 * u, pal["primary"]))
        els.append(scene.text(f"n{i}", cx, sy, 12 * u, 12 * u, str(i + 1), font=c.hf, weight=800, size=5.4 * u, color=pal["on_primary"], align="center", valign="middle", max_lines=1))
        els.append(scene.text(f"t{i}", c.m, sy - 0.5 * u, c.cw - 18 * u, 7 * u, s.get("title", ""), font=c.hf, weight=700, size=5 * u, color=pal["text"], max_lines=1, shrink=0.3, align="right"))
        els.append(scene.text(f"d{i}", c.m, sy + 7.5 * u, c.cw - 18 * u, sh - 10 * u, s.get("text", ""), font=c.bf, weight=400, size=3.7 * u, color=pal["muted"], lh=1.7,
                              max_lines=3, shrink=0.15, align="right"))
    _footer(c, els)
    return {"bg": pal["bg"], "elements": els}


def divider(spec: dict, c: Ctx) -> dict:
    """صفحهٔ «جداکنندهٔ بخش» کاتالوگ را می‌سازد.

    ورودی: spec, c؛ خروجی: dict.
    فراخوانی می‌کند: _footer.
    """
    pal, u = c.pal, c.u
    els = [scene.ellipse("deco1", -c.W * 0.3, c.H * 0.45, c.W * 0.9, c.W * 0.9, "#ffffff", opacity=0.06, role="decor"),
           scene.rect("bar", c.W - c.m - 30 * u, c.H * 0.42, 30 * u, 1.6 * u, pal["accent"], radius=0.8 * u),
           scene.text("title", c.m, c.H * 0.45, c.cw, 40 * u, spec.get("title", ""), font=c.hf, weight=800, size=15 * u, color="#ffffff", lh=1.3, max_lines=2, shrink=0.4, align="right"),
           scene.text("subtitle", c.m, c.H * 0.45 + 42 * u, c.cw * 0.8, 20 * u, spec.get("subtitle", ""), font=c.bf, size=5 * u, color="#ffffff", opacity=0.85, lh=1.7, max_lines=3, align="right")]
    _footer(c, els, dark=True)
    return {"bg": gradient(160, (0, pal["secondary"], 1), (1, pal["primary"], 1)), "elements": els}


# ───────────────────────────── شبکه

def grid(spec: dict, c: Ctx) -> dict:
    """صفحهٔ کاتالوگِ «شبکه‌ای»: محصول‌ها در جدولِ ردیف/ستون؛ خروجی توصیفِ عناصرِ طراحی.

    ورودی: spec, c؛ خروجی: dict.
    یک کالا ⇒ صفحهٔ کاملِ همان کالا (``_feature``)؛ دو یا سه کالا در صفحهٔ ایستاده ⇒ کارت‌های پهن (``_wide_cards``)؛ بیشتر ⇒ جدولِ ردیف/ستون.
    فراخوانی می‌کند: _pids, _heading, _footer, _feature, _wide_cards, _product_image, _pill, _spec_table.
    """
    pal, u = c.pal, c.u
    els: list[dict] = []
    items = _pids(spec, c)
    y = _heading(c, els, spec.get("title") or "محصولات", kicker=spec.get("kicker", ""))
    cols = max(1, min(4, int(spec.get("cols") or c.s.get("grid_cols") or 2)))
    rows = max(1, min(5, int(spec.get("rows") or c.s.get("grid_rows") or 3)))
    area_b = c.H - c.m - 10 * u
    if len(items) == 1:
        _feature(c, els, items[0], y, area_b)
        _footer(c, els)
        return {"bg": pal["bg"], "elements": els}
    if len(items) in (2, 3) and cols <= 2 and c.H > c.W * 1.2:
        _wide_cards(c, els, items, y, area_b)
        _footer(c, els)
        return {"bg": pal["bg"], "elements": els}
    if len(items) < cols:                                             # ستونِ خالی جا نمی‌گیرد
        cols = max(1, len(items))
    rows = min(rows, max(1 if c.W > c.H else 2, -(-len(items) // cols)))   # ردیفِ خالی جا نمی‌گیرد؛ کارت‌ها بلندتر می‌شوند
    gap = 5 * u
    cw = (c.cw - gap * (cols - 1)) / cols
    ch = (area_b - y - gap * (rows - 1)) / rows
    k = {1: 1.15, 2: 1.0, 3: 0.82, 4: 0.7}[cols]
    pad = 3 * u * k
    for i, p in enumerate(items[:cols * rows]):
        r, col = divmod(i, cols)
        x = c.W - c.m - cw - col * (cw + gap)                         # راست‌چین: ستونِ اول سمتِ راست
        yy = y + r * (ch + gap)
        pid = f"p{p['id']}"
        els.append(scene.rect(pid + "-card", x, yy, cw, ch, pal["surface"], radius=3.2 * u, stroke={"color": pal["line"], "w": 0.25 * u},
                              shadow={"dx": 0, "dy": 0.8 * u, "blur": 2.5 * u, "color": "#000000", "opacity": 0.07}))
        ih = min(cw * 0.72, ch * (0.6 if ch > cw * 1.15 or cols == 1 else 0.5))
        _product_image(c, els, pid + "-img", p, x + pad, yy + pad, cw - 2 * pad, ih, 2.2 * u)
        ny = yy + pad + ih + 2.5 * u * k
        price = _shown_price(c, p)
        price_h = 7.2 * u * k if price else 0
        name_h = 2 * 4.6 * u * k * 1.3
        els.append(scene.text(pid + "-name", x + pad, ny, cw - 2 * pad, name_h, p["name"], font=c.hf, weight=700, size=4.4 * u * k, color=pal["text"], lh=1.3, max_lines=2,
                              shrink=0.2, align="right"))
        dy = ny + name_h + 1.2 * u
        dh = yy + ch - pad - price_h - dy - 1 * u
        specs = prod.buyer_specs(p, 6) if dh > 24 * u * k else []     # کارتِ بلند: دو سه خط معرفی و زیرش مشخصاتِ واقعی؛ کارتِ کوتاه: فقط معرفی
        if dh > 5 * u and p.get("short"):
            dl = max(1, int(dh // (3.1 * u * k * 1.6)))
            dl = min(dl, 3) if specs else dl
            got = _text_h(c, p["short"], 3.1 * u * k, cw - 2 * pad, 1.6, dl)
            els.append(scene.text(pid + "-desc", x + pad, dy, cw - 2 * pad, min(dh, got + 0.5 * u), p["short"], font=c.bf, weight=400, size=3.1 * u * k, color=pal["muted"], lh=1.6,
                                  max_lines=dl, align="right"))
            dy += got + 2 * u * k
        if specs:
            _spec_table(c, els, pid + "-sp", x + pad, dy, cw - 2 * pad, specs, size=2.9 * u * k, max_h=yy + ch - pad - price_h - 1.5 * u - dy, lead=0.38)
        if price:
            _pill(c, els, pid + "-price", x + pad, yy + ch - pad - price_h, price, size=3.5 * u * k, fill=pal["primary"], color=pal["on_primary"], h=price_h, max_w=cw - 2 * pad)
        if c.s.get("show_sku") and p.get("sku"):
            els.append(scene.text(pid + "-sku", x + cw / 2, yy + ch - pad - price_h, cw / 2 - pad, price_h, p["sku"], font=c.bf, size=2.8 * u * k, color=pal["muted"],
                                  align="right", valign="middle", max_lines=1))
    _footer(c, els)
    return {"bg": pal["bg"], "elements": els}


# ───────────────────────────── محصولِ ویژه

def hero(spec: dict, c: Ctx) -> dict:
    """صفحهٔ کاتالوگِ «هیرو»: یک محصولِ بزرگ با عنوان و پاورقی؛ اگر محصول مدلِ سه‌بعدیِ عمومی دارد (``model3d_url``) یک QR ِ «سه‌بعدی و AR» روی عکس.

    ورودی: spec, c؛ خروجی: dict.
    فراخوانی می‌کند: _pids, _footer.
    """
    pal, u, W, H, m = c.pal, c.u, c.W, c.H, c.m
    els: list[dict] = []
    items = _pids({"products": [spec.get("product")]}, c)
    if not items:
        return {"bg": pal["bg"], "elements": els}
    p = items[0]
    pid = f"p{p['id']}"
    ih = H * 0.50
    ref = (p.get("images") or [""])[0]
    if ref:
        whole = c.fit(ref, W + 2 * c.bleed, ih + c.bleed) == "contain"
        if whole:                                    # کالایی که در کادرِ پهن بریده می‌شد: کامل، روی زمینهٔ سفید، بالای نوارِ نام
            els.append(scene.rect(pid + "-back", -c.bleed, -c.bleed, W + 2 * c.bleed, ih + c.bleed, "#ffffff", role="decor"))
            els.append(scene.image(pid + "-img", m, 6 * u, c.cw, ih - 44 * u, ref, fit="contain", role="product-image", alt=p["name"]))
            els.append(scene.rect("shade", -c.bleed, ih - 35 * u, W + 2 * c.bleed, 35 * u, pal["secondary"], role="decor"))
        else:
            els.append(scene.image(pid + "-img", -c.bleed, -c.bleed, W + 2 * c.bleed, ih + c.bleed, ref, role="product-image", alt=p["name"]))
    else:
        whole = False
        els.append(scene.rect(pid + "-img", -c.bleed, -c.bleed, W + 2 * c.bleed, ih + c.bleed, gradient(135, (0, pal["secondary"], 1), (1, pal["primary"], 1))))
    if not whole:
        els.append(scene.rect("shade", -c.bleed, ih * 0.42, W + 2 * c.bleed, ih * 0.58, gradient(90, (0, "#000000", 0.0), (1, "#000000", 0.72)), role="decor"))
    if p.get("model3d_url"):                         # مدلِ سه‌بعدیِ عمومی (product3d): QR به نمایشگرِ چرخان و AR، گوشهٔ بالا-چپِ عکس
        qs = 24 * u
        qels = qr.elements(pid + "-qr3d", p["model3d_url"], m + 2.5 * u, m + 2.5 * u, qs, color="#111111", bg="#ffffff", pad=2.5 * u)
        if qels:
            els += qels
            els.append(scene.rect(pid + "-qr3d-tag", m, m + qs + 6 * u, qs + 5 * u, 7 * u, "#ffffff", radius=3.5 * u, role="qr"))
            els.append(scene.text(pid + "-qr3d-label", m, m + qs + 6 * u, qs + 5 * u, 7 * u, "سه‌بعدی و AR", font=c.bf, weight=600, size=3.2 * u, color="#111111",
                                  align="center", valign="middle", max_lines=1, shrink=0.3, link={"url": p["model3d_url"]}))
    if p.get("category"):
        els.append(scene.text("kicker", m, ih - 31 * u, c.cw, 5 * u, p["category"], font=c.bf, weight=600, size=3.6 * u, color=pal["accent"], max_lines=1, align="right"))
    els.append(scene.text(pid + "-name", m, ih - 25 * u, c.cw, 22 * u, spec.get("title") or p["name"], font=c.hf, weight=800, size=10 * u, color="#ffffff", lh=1.25,
                          max_lines=2, shrink=0.4, align="right"))
    y = ih + 9 * u
    body = spec.get("text") or prod.pitch(p, 620)
    bh = min(H * 0.20, 60 * u)
    if body:
        els.append(scene.text(pid + "-desc", m, y, c.cw, bh, body, font=c.bf, weight=400, size=4.1 * u, color=pal["text"], lh=1.8, shrink=0.25, max_lines=9, align="right"))
        y += min(bh, typeset.layout_text(c.T(body), font=c.bf, size=4.1 * u, w=c.cw, h=bh, lh=1.8, shrink=0.25, max_lines=9)["h"]) + 5 * u
    points = [str(x) for x in (spec.get("points") or []) if str(x).strip()]
    specs = [] if points else prod.buyer_specs(p, 8)
    if specs:                                                       # مشخصاتِ ثبت‌شده در جدولِ خوانا (قرصِ «کلید: مقدار» بلند از صفحه بیرون می‌زد)
        _spec_table(c, els, pid + "-sp", m, y, c.cw, specs, size=3.8 * u, max_h=H - m - 42 * u - y)
    elif not points:
        points = [str(t) for t in (p.get("tags") or [])][:6]
    cx = c.W - m
    cy = y
    for i, pt in enumerate(points[:8]):
        wt = typeset.measure(pt, c.bf, 500, 3.3 * u) + 7 * u
        if cx - wt < m:
            cx = c.W - m
            cy += 9.5 * u
        if cy + 8 * u > H - m - 34 * u:
            break
        els.append(scene.rect(f"pt{i}-bg", cx - wt, cy, wt, 8 * u, pal["light"], radius=4 * u))
        els.append(scene.text(f"pt{i}", cx - wt, cy, wt, 8 * u, pt, font=c.bf, weight=500, size=3.3 * u, color=pal["primary"], align="center", valign="middle", max_lines=1, shrink=0.3))
        cx -= wt + 3 * u
    price = _shown_price(c, p)
    by = H - m - 38 * u
    if price:
        els.append(scene.rect("pricebox", m, by, 72 * u, 22 * u, pal["primary"], radius=4 * u))
        els.append(scene.text(pid + "-price", m + 4 * u, by + 3 * u, 64 * u, 11 * u, price, font=c.hf, weight=800, size=7.2 * u, color=pal["on_primary"], align="center", valign="middle",
                              max_lines=1, shrink=0.4))
        if p.get("compare_at") and p.get("price") and p["compare_at"] > p["price"]:
            els.append(scene.text(pid + "-old", m + 4 * u, by + 14 * u, 64 * u, 6 * u, c.price({**p, "price": p["compare_at"]}), font=c.bf, size=3.4 * u, color=pal["on_primary"],
                                  opacity=0.8, align="center", max_lines=1, strike=True))
    info = []
    if p.get("sku") and c.s.get("show_sku"):
        info.append(f"کد: {p['sku']}")
    if p.get("brand"):
        info.append(p["brand"])
    if info:
        els.append(scene.text(pid + "-info", W - m - 80 * u, by + 6 * u, 80 * u, 10 * u, " · ".join(info), font=c.bf, size=3.4 * u, color=pal["muted"], align="right", max_lines=2))
    _footer(c, els)
    return {"bg": pal["bg"], "elements": els}


# ───────────────────────────── فهرستِ قیمت

def price_list(spec: dict, c: Ctx) -> dict:
    """صفحهٔ «فهرستِ قیمت» کاتالوگ.

    ورودی: spec, c؛ خروجی: dict.
    فراخوانی می‌کند: _pids, _heading, _footer, _product_image.
    """
    pal, u = c.pal, c.u
    els: list[dict] = []
    items = _pids(spec, c)
    y = _heading(c, els, spec.get("title") or "فهرستِ قیمت", kicker=spec.get("kicker", ""))
    hh = 9 * u
    els.append(scene.rect("thead", c.m, y, c.cw, hh, pal["primary"], radius=[2 * u, 2 * u, 0, 0]))
    els.append(scene.text("th-name", c.m + 4 * u, y, c.cw - 60 * u, hh, "محصول", font=c.bf, weight=700, size=3.5 * u, color=pal["on_primary"], valign="middle", align="right", max_lines=1))
    show_sku = c.s.get("show_sku")
    if show_sku:
        els.append(scene.text("th-sku", c.m + 52 * u, y, 30 * u, hh, "کد", font=c.bf, weight=700, size=3.5 * u, color=pal["on_primary"], valign="middle", align="center", max_lines=1))
    els.append(scene.text("th-price", c.m + 4 * u, y, 48 * u, hh, "قیمت", font=c.bf, weight=700, size=3.5 * u, color=pal["on_primary"], valign="middle", align="left", max_lines=1))
    y += hh
    avail = c.H - c.m - 10 * u - y
    rh = min(16 * u, avail / max(1, min(len(items), 16)))
    for i, p in enumerate(items[:16]):
        ry = y + i * rh
        pid = f"p{p['id']}"
        els.append(scene.rect(pid + "-row", c.m, ry, c.cw, rh, pal["surface"] if i % 2 == 0 else pal["light"]))
        th = rh - 3 * u
        _product_image(c, els, pid + "-img", p, c.W - c.m - th - 2 * u, ry + 1.5 * u, th, th, 1.5 * u)
        # هر خانهٔ جدول جهتِ صریحِ خودش را از محتوایش می‌گیرد (cell_dir): متنِ فارسی راست‌به‌چپ با قطعه‌های جدا، کد/عدد چپ‌به‌راست (۱۲/۱۳)
        els.append(scene.text(pid + "-name", c.m + (62 * u if show_sku else 52 * u), ry + 1 * u, c.cw - th - 8 * u - (62 * u if show_sku else 52 * u), 6 * u, p["name"], font=c.bf, weight=700,
                              size=3.8 * u, color=pal["text"], max_lines=1, shrink=0.3, align="right", valign="middle", dir=cell_dir(p["name"])))
        if p.get("short"):
            els.append(scene.text(pid + "-desc", c.m + (62 * u if show_sku else 52 * u), ry + 7 * u, c.cw - th - 8 * u - (62 * u if show_sku else 52 * u), rh - 8 * u, p["short"], font=c.bf, size=2.8 * u,
                                  color=pal["muted"], max_lines=1, align="right", dir=cell_dir(p["short"])))
        if show_sku:
            els.append(scene.text(pid + "-sku", c.m + 52 * u, ry, 30 * u, rh, p.get("sku", ""), font=c.bf, size=3 * u, color=pal["muted"], align="center", valign="middle", max_lines=1,
                                  dir=cell_dir(p.get("sku", ""))))
        els.append(scene.text(pid + "-price", c.m + 4 * u, ry, 48 * u, rh, c.price(p), font=c.bf, weight=700, size=3.7 * u, color=pal["primary"], align="left", valign="middle",
                              max_lines=1, shrink=0.3, dir=cell_dir(c.price(p))))
    els.append(scene.line("tfoot", c.m, y + min(len(items), 16) * rh, c.W - c.m, y + min(len(items), 16) * rh, pal["primary"], 0.5 * u))
    if c.s.get("show_prices", True):
        els.append(scene.text("note", c.m, y + min(len(items), 16) * rh + 2 * u, c.cw, 6 * u, spec.get("note", ""), font=c.bf, size=2.9 * u, color=pal["muted"], max_lines=2, align="right"))
    _footer(c, els)
    return {"bg": pal["bg"], "elements": els}


# ───────────────────────────── لوک‌بوک

def lookbook(spec: dict, c: Ctx) -> dict:
    """صفحهٔ «لوک‌بوک»: تصویرِ بزرگ با متن.

    ورودی: spec, c؛ خروجی: dict.
    فراخوانی می‌کند: _heading, _footer.
    """
    pal, u, W, H, m = c.pal, c.u, c.W, c.H, c.m
    els: list[dict] = []
    refs = [r for r in (spec.get("images") or []) if r][:5]
    caps = spec.get("captions") or []
    if not refs:
        return {"bg": pal["bg"], "elements": els}

    def cap(i: int, x: float, y: float, w: float, h: float) -> None:
        """نامِ کالا را در نوارِ زیرِ عکسِ شمارهٔ i می‌نویسد (اگر زیرنویس باشد). سایهٔ تیرهٔ روی عکس نه: کالای زمینه‌سفید را کثیف نشان می‌داد.

        ورودی: i, x, y, w, h؛ خروجی: None.
        """
        t = caps[i] if i < len(caps) else ""
        if t:
            els.append(scene.text(f"cap{i}", x + 4 * u, y + h - cap_h, w - 8 * u, cap_h, t, font=c.bf, weight=600, size=(4.2 if w > c.cw * 0.6 else 3.3) * u, color=pal["text"], max_lines=2,
                                  shrink=0.3, lh=1.3, align="center", valign="middle"))

    if len(refs) == 1:
        els.append(scene.image("img0", -c.bleed, -c.bleed, W + 2 * c.bleed, H + 2 * c.bleed, refs[0], role="image"))
        if caps and caps[0]:
            els.append(scene.rect("cap0-shade", -c.bleed, H * 0.78, W + 2 * c.bleed, H * 0.22 + c.bleed, gradient(90, (0, "#000000", 0.0), (1, "#000000", 0.7)), role="decor"))
            els.append(scene.text("cap0", m, H - m - 16 * u, c.cw, 14 * u, caps[0], font=c.hf, weight=800, size=8 * u, color="#ffffff", max_lines=2, shrink=0.4, align="right"))
        return {"bg": pal["dark"], "elements": els}
    cap_h = 13 * u if any(caps[:len(refs)]) else 0
    y0 = _heading(c, els, spec.get("title") or "نگاهِ نزدیک", kicker=spec.get("kicker", ""))
    area_b = H - m - 10 * u
    gap = 4 * u
    ah = area_b - y0

    def tile(i: int, x: float, y: float, w: float, h: float) -> None:
        """قابِ تصویرِ i: زمینهٔ سفید + عکسِ «contain» (کالا هرگز بریده یا بزرگ‌نمایی‌شده و دانه‌دانه نمی‌شود؛ ۱۲/۰۷)."""
        els.append(scene.rect(f"img{i}-bg", x, y, w, h, "#ffffff", radius=3 * u, stroke={"color": pal["line"], "w": 0.25 * u}, role="decor"))
        els.append(scene.image(f"img{i}", x + 3 * u, y + 3 * u, w - 6 * u, h - 3 * u - (cap_h or 3 * u), refs[i], fit="contain", role="image"))

    if len(refs) == 2:
        h1 = (ah - gap) / 2
        for i in range(2):
            yy = y0 + i * (h1 + gap)
            tile(i, m, yy, c.cw, h1)
            cap(i, m, yy, c.cw, h1)
    else:
        big_h = ah * 0.56
        tile(0, m, y0, c.cw, big_h)
        cap(0, m, y0, c.cw, big_h)
        rest = refs[1:]
        n = len(rest)
        sw = (c.cw - gap * (n - 1)) / n
        sh = ah - big_h - gap
        for i, r in enumerate(rest):
            x = W - m - sw - i * (sw + gap)
            tile(i + 1, x, y0 + big_h + gap, sw, sh)
            cap(i + 1, x, y0 + big_h + gap, sw, sh)
    _footer(c, els)
    return {"bg": pal["bg"], "elements": els}


# ───────────────────────────── پشتِ جلد

def back(spec: dict, c: Ctx) -> dict:
    """صفحهٔ پشتِ جلدِ کاتالوگ: نام، متن، راه‌های تماس با برچسبِ فارسی (هر ردیف پیوندِ لمس‌شدنی با رقمِ لاتین) و QRِ واتساپ/سایت.

    ورودی: spec, c؛ خروجی: dict. QR از ``segno`` (اگر نصب نباشد بی‌QR)؛ نشانیِ QR همیشه رقمِ لاتین است (۱۲/۰۵: «wa.me/۹۸۹…» با رقمِ فارسی لمس‌شدنی نبود).
    فراخوانی می‌کند: _logo_tile, qr.elements.
    """
    pal, u, W, H, m = c.pal, c.u, c.W, c.H, c.m
    els = [scene.ellipse("deco1", -W * 0.2, -H * 0.1, W * 0.8, W * 0.8, pal["primary"], opacity=0.30, role="decor"),
           scene.ellipse("deco2", W * 0.5, H * 0.65, W * 0.9, W * 0.9, pal["accent"], opacity=0.07, role="decor")]
    y = H * 0.22
    if c.has_logo:
        _logo_tile(c, els, W / 2 - 15 * u, y - 36 * u, 30 * u)
    els.append(scene.text("title", m, y, c.cw, 14 * u, spec.get("title") or c.store_name, font=c.hf, weight=800, size=11 * u, color="#ffffff", align="center", max_lines=1, shrink=0.4))
    text = spec.get("text") or ""
    if text:
        els.append(scene.text("text", m + 10 * u, y + 18 * u, c.cw - 20 * u, 34 * u, text, font=c.bf, size=4.4 * u, color="#ffffff", opacity=0.92, lh=1.85, align="center", max_lines=5, shrink=0.2))
    contacts = [x for x in (spec.get("contacts") or c.contacts) if isinstance(x, dict) and x.get("value")]
    cy = H * 0.50
    row_h = 9 * u
    for i, ct in enumerate(contacts[:6]):
        href = str(ct.get("href") or "")
        shown = f"{ct.get('label', '')}: {ct['value']}" if ct.get("label") else ct["value"]
        # نشانیِ مکتوب (وب‌سایت، ایمیل، پیوند) چپ‌به‌راستِ لاتین می‌ماند؛ برچسب فارسی است
        els.append(scene.text(f"ct{i}", m + 12 * u, cy + i * row_h, c.cw - 24 * u, row_h - 1 * u, shown, font=c.bf, weight=500, size=4 * u, color="#ffffff", align="center", max_lines=1,
                              shrink=0.3, valign="middle", **({"link": {"url": href}} if href.startswith(("http", "tel:", "mailto:")) else {})))
    target = next((x for x in contacts if x.get("kind") in ("whatsapp",) or x.get("wa")), None)
    qr_url = (target or {}).get("wa") or (target or {}).get("href") or next((x.get("href") for x in contacts if x.get("kind") == "website" and str(x.get("href")).startswith("http")), "")
    if qr_url:
        kind = (target or {}).get("kind")
        chat = bool((target or {}).get("wa")) or kind == "whatsapp"
        tables = any(prod.size_table(p) for p in (c.products or {}).values())
        size = 34 * u
        qy = min(cy + min(len(contacts), 6) * row_h + 6 * u, H - m - size - 22 * u)
        qels = qr.elements("qr", qr_url, W / 2 - size / 2, qy, size, color="#111111", bg="#ffffff", pad=3 * u)
        if qels:
            els += qels
            els.append(scene.text("qr-label", m, qy + size + 5 * u, c.cw, 7 * u,
                                  "برای گفت‌وگو و استعلام در واتساپ اسکن کنید" if chat else "برای دیدنِ جدولِ کامل اسکن کنید" if tables else "برای دیدنِ سایت اسکن کنید",
                                  font=c.bf, weight=500, size=3.6 * u, color="#ffffff", opacity=0.9, align="center", max_lines=1, shrink=0.3))
    return {"bg": gradient(160, (0, pal["dark"], 1), (1, pal["secondary"], 1)), "elements": els}


# ───────────────────────────── جدولِ سایز و کد

#: ردیف در هر صفحهٔ جدول (A4 پرتره)؛ جدولِ بلندتر چند صفحه می‌شود (``start``/``count``)
TABLE_ROWS = 24


def table_pages(p: dict) -> int:
    """چند صفحه برای جدولِ سایز و کدِ این محصول لازم است (۰ اگر جدول ندارد)."""
    tb = prod.size_table(p)
    return -(-len(tb["rows"]) // TABLE_ROWS) if tb else 0


def size_table(spec: dict, c: Ctx) -> dict:
    """«جدولِ سایز و کد» یک خانوادهٔ محصول: سه ستون (سایز، مشخصات، کدِ کالا) از دادهٔ ثبت‌شدهٔ محصول؛ کدها رقمِ لاتین و چپ‌به‌راست (قابلِ کپی/جست‌وجو).

    ورودی: spec (``product``، ``start``، ``count``)، c؛ خروجی: dict. بدونِ جدولِ ثبت‌شده، صفحه فقط عنوان و یادداشتِ «جدولِ کامل با استعلام» دارد (و در ``empty_pages`` می‌آید).
    ستونِ «کد» به اندازهٔ بلندترین کدِ جدول پهن می‌شود (تا ۸۶u)؛ کدِ باز هم بلندتر (۳۰+ نویسه) روی دو خط و بعد از «-» می‌شکند — هرگز «…» نمی‌شود (۱۲/۰۷).
    فراخوانی می‌کند: _heading, _footer, products.size_table.
    """
    pal, u = c.pal, c.u
    els: list[dict] = []
    p = c.products.get(int(spec.get("product") or 0)) or {}
    tb = prod.size_table(p) or {"rows": [], "total": 0, "note": ""}
    start = max(0, int(spec.get("start") or 0))
    rows = tb["rows"][start:start + max(1, int(spec.get("count") or TABLE_ROWS))]
    title = spec.get("title") or (p.get("name") or "جدولِ سایز و کد")
    y = _heading(c, els, title, kicker=spec.get("kicker") or ("جدولِ سایز و کد" + (f" — {p['category']}" if p.get("category") else "")))
    hh = 8.5 * u
    longest = max((typeset.measure(r["code"], c.bf, 600, 3.5 * u, rtl=False) for r in tb["rows"]), default=0.0)
    code_w = min(86 * u, max(62 * u, longest + 8 * u))                  # ستونِ کد به اندازهٔ بلندترین کد؛ بیش از ۸۶u ⇒ روی دو خط می‌شکند
    size_w = 26 * u
    spec_w = c.cw - code_w - size_w
    xr = c.W - c.m                                                       # ستونِ «سایز» سمتِ راست، «کد» سمتِ چپ
    els.append(scene.rect("thead", c.m, y, c.cw, hh, pal["primary"], radius=[2 * u, 2 * u, 0, 0]))
    els.append(scene.text("th-size", xr - size_w, y, size_w - 3 * u, hh, "سایز", font=c.bf, weight=700, size=3.4 * u, color=pal["on_primary"], valign="middle", align="right", max_lines=1))
    els.append(scene.text("th-spec", xr - size_w - spec_w, y, spec_w - 3 * u, hh, "مشخصات", font=c.bf, weight=700, size=3.4 * u, color=pal["on_primary"], valign="middle", align="right", max_lines=1))
    els.append(scene.text("th-code", c.m + 3 * u, y, code_w - 3 * u, hh, "کدِ کالا", font=c.bf, weight=700, size=3.4 * u, color=pal["on_primary"], valign="middle", align="left", max_lines=1))
    y += hh
    bottom = c.H - c.m - 10 * u - (7 * u if tb.get("note") else 0)
    rh = min(11 * u, (bottom - y) / max(1, len(rows) or 1))
    for i, r in enumerate(rows):
        ry = y + i * rh
        els.append(scene.rect(f"r{i}", c.m, ry, c.cw, rh, pal["surface"] if i % 2 == 0 else pal["light"]))
        # جهتِ صریحِ هر خانه از نوعِ محتوایش (۱۲/۱۳): «۹۰ mm · بات فیوژن · ۲۶ · ۶٫۳ bar» ⇒ rtl با قطعه‌های «۹۰ mm»، «۶٫۳ bar» جدا؛ «۹۰ mm» ⇒ ltr
        els.append(scene.text(f"r{i}-size", xr - size_w, ry, size_w - 3 * u, rh, r["size"], font=c.bf, weight=700, size=3.9 * u, color=pal["text"], valign="middle", align="right", max_lines=1, shrink=0.3,
                              dir=cell_dir(r["size"])))
        els.append(scene.text(f"r{i}-spec", xr - size_w - spec_w, ry, spec_w - 3 * u, rh, r["spec"], font=c.bf, weight=400, size=3.7 * u, color=pal["text"], valign="middle", align="right",
                              lh=1.15, max_lines=2, shrink=0.35, dir=cell_dir(r["spec"])))
        els.append(scene.text(f"r{i}-code", c.m + 3 * u, ry, code_w - 3 * u, rh, r["code"], font=c.bf, weight=600, size=3.5 * u, color=pal["primary"], valign="middle", align="left", dir="ltr",
                              lh=1.15, max_lines=2, shrink=0.35))
    if rows:
        els.append(scene.line("tfoot", c.m, y + len(rows) * rh, c.W - c.m, y + len(rows) * rh, pal["primary"], 0.5 * u))
    if tb.get("note") and (start + len(rows) >= len(tb["rows"])):
        els.append(scene.text("note", c.m, y + len(rows) * rh + 2 * u, c.cw, 6 * u, tb["note"], font=c.bf, size=2.9 * u, color=pal["muted"], max_lines=2, align="right"))
    top = y + len(rows) * rh + (16 * u if tb.get("note") else 9 * u)
    end = c.H - c.m - 10 * u - (21 * u if _reach(c) else 0)
    if rows and (p.get("images") or [""])[0] and end - top > 45 * u:         # جدولِ کوتاه: جای خالی را عکسِ همان کالا و راهِ سفارش پر می‌کند
        _picture_card(c, els, f"p{p['id']}", p, c.m, top, c.cw, min(end - top, 120 * u))
        _contact_strip(c, els, c.H - c.m - 26 * u)
    _footer(c, els)
    return {"bg": pal["bg"], "elements": els}


BUILDERS = {"cover": cover, "toc": toc, "text": text_page, "grid": grid, "hero": hero, "price_list": price_list, "lookbook": lookbook, "steps": steps_page,
            "divider": divider, "back": back, "size_table": size_table}


def page_title(spec: dict, c: Ctx) -> str:
    """عنوانِ صفحه در فهرست."""
    t = spec.get("title")
    if t:
        return str(t)
    if spec["type"] == "hero":
        p = c.products.get(int(spec.get("product") or 0))
        return p["name"] if p else "محصولِ ویژه"
    if spec["type"] == "size_table":
        p = c.products.get(int(spec.get("product") or 0))
        return f"جدولِ سایز و کد — {p['name']}" if p else "جدولِ سایز و کد"
    if spec["type"] == "back":
        return "تماس با ما"
    return PAGE_TYPE_FA.get(spec["type"], spec["type"])


def build_page(spec: dict, c: Ctx) -> dict:
    """مشخصهٔ صفحه ⇒ صفحهٔ صحنه (هنوز finalize نشده)."""
    fn = BUILDERS.get(spec.get("type"))
    if fn is None:
        raise ValueError(f"نوعِ صفحهٔ «{spec.get('type')}» ناشناخته است.")
    built = fn(spec, c)
    els = scene.apply_overrides(built["elements"], spec.get("overrides"), spec.get("extra"))
    return {"id": spec["id"], "name": page_title(spec, c), "type": spec["type"], "w": c.W, "h": c.H, "bleed": c.bleed, "bg": built["bg"], "elements": els,
            "notes": spec.get("notes", ""), "unit": "mm"}
