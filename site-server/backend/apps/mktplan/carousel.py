"""اسلایدهای آمادهٔ انتشار برای کارِ «کاروسل»ِ برنامهٔ بازاریابی.

پیش از ۴٫۵۶ کاروسل فقط متن بود («اسلاید ۱ (جلد): …»)؛ صاحبِ فروشگاه برای انتشار باید خودش عکس می‌ساخت. حالا همان متن با رنگ، فونت و لوگوی برند
کشیده می‌شود (۱۰۸۰×۱۳۵۰، قابِ ۴:۵ اینستاگرام) و در «ادیتور عکس ⇐ کتابخانه» می‌نشیند و به همان کارِ برنامه پیوند می‌خورد.

جریان: ``parse`` متنِ پیش‌نویس را به اسلاید می‌شکند ⇐ ``pages`` هر اسلاید را با اجزای صحنهٔ ``design_studio.scene`` می‌چیند ⇐ ``render`` با
``design_studio.render_png`` می‌کشد (روی سرورِ سایت؛ کارتِ گرافیک لازم ندارد) ⇐ ``refresh`` در کتابخانه ذخیره می‌کند و پیوند می‌زند.
متن که عوض شود (بازنویسیِ هوش مصنوعی یا ویرایشِ مالک) امضا عوض می‌شود و اسلایدها از نو کشیده می‌شوند؛ عکسی که مالک رویش کار کرده پاک نمی‌شود.

هیچ جمله‌ای این‌جا ساخته نمی‌شود: فقط متنِ همان پیش‌نویس روی تصویر می‌رود.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re

from apps.common import fatext
from apps.design_studio import brand, colors, render_png, scene, typeset
from apps.design_studio.images import ImageSource

from . import refs, slots

logger = logging.getLogger(__name__)

W, H = 1080, 1350
M = 96                                        # حاشیهٔ امن؛ لبه‌ها در شبکهٔ پروفایل بریده می‌شود
MIN_SLIDES, MAX_SLIDES = 3, 10                # سقفِ کاروسلِ اینستاگرام ۲۰ است؛ بیش از ۱۰ را کسی ورق نمی‌زند
VERSION = 1                                   # چیدمان که عوض شد بالا برود تا اسلایدهای قدیمی از نو کشیده شوند
REF = "photo_asset"

_LINE = re.compile(r"^\s*(?:اسلاید\s*)?([۰-۹0-9]{1,2})\s*(?:\((جلد|پایان)\))?\s*[:)]+\s*(\S.*)$")
_STOP = re.compile(r"^\s*(?:دعوت به اقدام|کپشن|هشتگ|لینک|فقط پیش‌نویس|موعد)")
_TAG = re.compile(r"^((?:قدمِ?|پرسشِ?|نکتهٔ?|گامِ?)\s*[۰-۹0-9]{1,2}|قبل|بعد|پیش از \S+(?: \S+){0,3}|پرسش|پاسخ)\s*[:：]\s*(.+)$")
_BUTTON = re.compile(r"\s*[«(]\s*دکمه\s*:\s*([^»)]+)[»)]")
_PHONE = re.compile(r"(?<![0-9۰-۹])[0۰][9۹][0-9۰-۹]{9}(?![0-9۰-۹])")
_SITE = re.compile(r"(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,6}(?:/[^\s«»،)]*)?", re.I)
_TO_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


# ----------------------------------------------------------------------------- متن ⇐ اسلاید

def _tidy(text: str) -> str:
    """متنِ روی تصویر: بی‌توضیحِ داخلیِ «(قیمتِ منتشرشدهٔ …)»، رقمِ فارسی (نشانیِ سایت دست‌نخورده)، بی‌فاصلهٔ اضافه."""
    text = re.sub(r"\(قیمتِ? منتشرشدهٔ?\s*([^)]*)\)", lambda m: f"({m[1].strip()})" if m[1].strip() else "", str(text or ""))
    return re.sub(r"\s{2,}", " ", fatext.half_spaces(fatext.fa_text_digits(text))).strip(" ؛،")


def _split(text: str) -> tuple[str, str]:
    """«تیتر — توضیح» ⇒ (تیتر، توضیح)؛ بی‌خطِ تیره: جملهٔ کوتاه تیتر است و جملهٔ بلند توضیح (تیترِ درشتِ سه‌خطی خوانا نیست)."""
    head, sep, body = text.partition(" — ")
    if sep and len(head) <= 60:
        return head.strip(), body.strip()
    return (text, "") if len(text) <= 62 else ("", text)


def _end(text: str) -> dict:
    """اسلایدِ پایان: جملهٔ دعوت + راه‌های تماسی که در همان جمله نوشته شده (تلفن و سایت) جدا از هم، تا درشت و خوانا کشیده شوند."""
    phone = _PHONE.search(text)
    rest = _PHONE.sub("", text)
    site = _SITE.search(rest)
    rest = _SITE.sub("", rest)
    rest = re.sub(r"\s*(?:واتساپ و تلفن|تلفن و واتساپ|واتساپ|تلفن|سایت|وب‌سایت)\s*:?\s*(?=$|[—\-،؛.]|\s*$)", " ", rest)
    rest = re.sub(r"(?:\s*[—،:؛\-]\s*)+$", "", rest.strip())
    title, body = _split(re.sub(r"\s*[—:]\s*(?=[—:]|$)", "", rest).strip())
    digits = phone[0].translate(_TO_EN) if phone else ""
    label = "تلفن و واتساپ" if phone and "واتساپ" in text else "تلفن"
    return {"title": title, "body": body, "phone": digits, "phone_label": label, "site": re.sub(r"^https?://", "", site[0]).rstrip("/") if site else ""}


def parse(draft: str) -> list[dict]:
    """پیش‌نویسِ کاروسل ⇒ فهرستِ اسلایدها: {role: cover|body|end، tag، title، body، steps، button، phone، site}. ساختارِ اسلاید ندارد ⇒ [].

    هر دو قالبِ پیش‌نویس خوانده می‌شود: «اسلاید ۲) …» (ساختهٔ برنامه) و «۲) …» زیرِ خطِ «اسلایدها» (کمپین‌های قبلی). خطِ بی‌شماره دنبالهٔ اسلایدِ قبل است؛
    به «دعوت به اقدام/کپشن/هشتگ» که برسد تمام می‌شود."""
    rows: list[list] = []
    for line in str(draft or "").splitlines():
        if rows and _STOP.match(line):
            break
        m = _LINE.match(line)
        if m and int(m[1].translate(_TO_EN)) == len(rows) + 1:
            rows.append([m[2] or "", m[3].strip()])
        elif rows and line.strip() and not m:
            rows[-1][1] += " " + line.strip()
    if not MIN_SLIDES <= len(rows) <= MAX_SLIDES:
        return []
    out = []
    for i, (role, raw) in enumerate(rows):
        btn = _BUTTON.search(raw)
        text = _tidy(_BUTTON.sub("", raw))
        if i == 0:
            title, body = _split(text)
            out.append({"role": "cover", "title": title or body, "body": body if title else ""})
            continue
        if role == "پایان" or i == len(rows) - 1:
            end = _end(text)
            if btn and not end["site"]:
                end["site"] = btn[1].strip()
            out.append({"role": "end", **end})
            continue
        tag = _TAG.match(text)
        title, body = _split(tag[2] if tag else text)
        # «ثبت‌نام ← خریدِ توکن ← …» یک مسیر است ⇒ فهرستِ قدم‌ها، نه یک جملهٔ پر از پیکان
        flow = next((t for t in (body, title) if t.count("←") >= 2), "")
        steps = [s.strip(" .") for s in flow.split("←") if s.strip(" .")][:5]
        if steps:
            title, body = ("" if flow == title else title), ("" if flow == body else body)
        out.append({"role": "body", "tag": tag[1] if tag else "", "title": title, "body": body, "steps": steps, "button": btn[1].strip() if btn else ""})
    return out


# ----------------------------------------------------------------------------- چیدمان

def _h(text: str, font: str, weight: int, size: float, w: float, lh: float) -> float:
    """بلندیِ متن در پهنای w (برای چیدنِ وسط‌چینِ چند تکه زیرِ هم)."""
    return typeset.layout_text(text, font=font, weight=weight, size=size, w=w, lh=lh)["h"] if text else 0.0


def _fit(text: str, font: str, weight: int, sizes: tuple, w: float, max_lines: int, lh: float) -> float:
    """بزرگ‌ترین اندازه از ``sizes`` که متن در آن از max_lines خط بیشتر نشود."""
    for s in sizes:
        if typeset.layout_text(text, font=font, weight=weight, size=s, w=w, lh=lh)["n"] <= max_lines:
            return s
    return sizes[-1]


def _logo(size: tuple[int, int] | None, x_right: float, y: float, h: float, on_dark: bool) -> list[dict]:
    """لوگوی برند، راست‌چین در نوارِ بالا؛ روی زمینهٔ تیره داخلِ کادرِ سفید (لوگوی رنگی روی تیره گم می‌شود). size = اندازهٔ فایلِ لوگو."""
    if not size:
        return []
    w = min(380.0, h * size[0] / max(1, size[1]))
    pad = 16 if on_dark else 0
    out = []
    if on_dark:
        out.append(scene.rect("logo-bg", x_right - w - 2 * pad, y - pad, w + 2 * pad, h + 2 * pad, "#ffffff", radius=24))
    out.append(scene.image("logo", x_right - w - pad, y, w, h, "logo", fit="contain"))
    return out


def _next(f: dict, x: float, y: float, w: float, h: float, fill: str, ink: str) -> list[dict]:
    """دکمهٔ «ورق بزنید» با پیکانِ کشیده‌شده (بعضی فونت‌ها نویسهٔ ← را ندارند و جایش خالی می‌ماند)."""
    ax, cy = x + 34, y + h / 2
    out = [scene.rect("next-bg", x, y, w, h, fill, radius=h / 2),
           scene.text("next", x + 74, y, w - 104, h, "ورق بزنید", font=f["body"], weight=700, size=h * 0.46, color=ink, align="right", dir="rtl", lh=1.9, valign="middle", max_lines=1)]
    for k, (x1, y1, x2, y2) in enumerate(((ax, cy, ax + 38, cy), (ax, cy, ax + 15, cy - 14), (ax, cy, ax + 15, cy + 14))):
        out.append(scene.line(f"arrow{k}", x1, y1, x2, y2, ink, 5))
    return out


def _footer(kit: dict, handle: str, i: int, n: int, fg: str, dim: str) -> list[dict]:
    """پایینِ همهٔ اسلایدها: نشانیِ برند (چپ) و نقطه‌های «کجای کاروسل هستم» (راست‌به‌چپ)."""
    y, out = H - 92, []
    if handle:
        out.append(scene.text("handle", M, y - 26, 560, 52, handle, font=kit["fonts"]["body"], weight=600, size=32, color=fg, align="left", dir="ltr", lh=1.6, max_lines=1))
    x = W - M
    for k in range(n):
        w = 46 if k == i else 14
        x -= w
        out.append(scene.rect(f"dot{k}", x, y - 7, w, 14, fg if k == i else dim, radius=7))
        x -= 12
    return out


def _cover(kit: dict, s: dict, handle: str, logo, i: int, n: int, photo: str) -> dict:
    """جلد: زمینهٔ تیرهٔ برند، تیترِ درشت، عکسِ کالا (اگر عکسِ خوبی هست) و «ورق بزنید»."""
    pal, f = kit["palette"], kit["fonts"]
    top, bottom = pal["dark"], colors.darken(pal["dark"], 0.55)
    accent = pal["accent"] if colors.luminance(pal["accent"]) > 0.35 else "#ffffff"
    size = _fit(s["title"], f["heading"], 800, (118, 104, 92, 80), W - 2 * M, 3, 1.35)
    th = _h(s["title"], f["heading"], 800, size, W - 2 * M, 1.35)
    bh = _h(s["body"], f["body"], 500, 46, W - 2 * M, 1.7)
    block = th + (28 + bh if bh else 0) + 60
    y = 250 if photo else (H - block) / 2 - 20
    els = [scene.ellipse("c1", -260, H - 640, 900, 900, colors.lighten(top, 0.12), opacity=0.35), scene.ellipse("c2", W - 330, -260, 640, 640, colors.lighten(top, 0.2), opacity=0.28)]
    els += _logo(logo, W - M, 84, 92, True)
    els.append(scene.rect("bar", W - M - 120, y, 120, 12, accent, radius=6))
    y += 60
    els.append(scene.text("title", M, y, W - 2 * M, th, s["title"], font=f["heading"], weight=800, size=size, color="#ffffff", align="right", dir="rtl", lh=1.35))
    y += th + 28
    if s["body"]:
        els.append(scene.text("body", M, y, W - 2 * M, bh, s["body"], font=f["body"], weight=500, size=46, color="#e8eef5", align="right", dir="rtl", lh=1.7))
        y += bh
    if photo:
        ph = min(560.0, H - 170 - y - 30)
        els.append(scene.rect("card", M, H - 170 - ph, W - 2 * M, ph, "#ffffff", radius=44))
        els.append(scene.image("photo", M + 36, H - 170 - ph + 30, W - 2 * M - 72, ph - 60, photo, fit="contain"))
        els += _next(f, M + 34, H - 170 - 34, 270, 70, pal["primary"], pal["on_primary"])
    else:
        els += _next(f, W - M - 310, y + 56, 310, 82, accent, colors.on_color(accent))
    els += _footer(kit, handle, i, n, "#ffffff", colors.lighten(top, 0.35))
    return {"id": f"s{i}", "name": "جلد", "w": W, "h": H, "bg": scene.gradient(65, (0, top), (1, bottom)), "elements": els}


def _body(kit: dict, s: dict, handle: str, logo, i: int, n: int) -> dict:
    """اسلایدِ میانی: برچسب («قدمِ ۱»/«قبل»/«بعد»)، تیتر، توضیح یا فهرستِ قدم‌ها؛ وسطِ قاب."""
    pal, f = kit["palette"], kit["fonts"]
    before = s["tag"].startswith(("قبل", "پیش از"))
    main = "#64748b" if before else pal["primary"]
    on_main = "#ffffff" if before else pal["on_primary"]
    bg = "#eef1f5" if before else pal["bg"]
    cw = W - 2 * M
    only = not s["title"] and not s["steps"]                      # تنها یک جملهٔ بلند ⇒ خودش درشت می‌شود
    tsize = _fit(s["title"], f["heading"], 800, (88, 78, 68), cw, 3, 1.4) if s["title"] else 0
    bsize = _fit(s["body"], f["body"], 700 if only else 500, (66, 60, 54, 48) if only else (56, 50, 46), cw, 6 if only else 4 if s["title"] else 6, 1.75) if s["body"] else 0
    th, bh = _h(s["title"], f["heading"], 800, tsize or 10, cw, 1.4), _h(s["body"], f["body"], 700 if only else 500, bsize or 10, cw, 1.75)
    step_h = 118
    parts = [(84 if s["tag"] else 0), th, bh, len(s["steps"]) * (step_h + 22) - (22 if s["steps"] else 0), (92 if s["button"] else 0)]
    total = sum(parts) + 40 * (sum(1 for p in parts if p) - 1)
    y = max(230.0, (H - total) / 2)
    els = [scene.rect("side", W - 26, 0, 26, H, main), scene.ellipse("c1", -300, H - 520, 760, 760, colors.mix(bg, main, 0.10)), scene.ellipse("c2", -120, -240, 520, 520, colors.mix(bg, main, 0.06))]
    els += _logo(logo, W - M, 84, 84, False)
    els.append(scene.text("page", M, 88, 260, 70, f"{fatext.fa_digits(i + 1)} از {fatext.fa_digits(n)}", font=f["body"], weight=600, size=34, color=pal["muted"], align="left", dir="rtl", lh=2.0))
    if s["tag"]:
        w = typeset.measure(s["tag"], f["heading"], 800, 42, True) + 72
        els.append(scene.rect("tag-bg", W - M - w, y, w, 84, main, radius=42))
        els.append(scene.text("tag", W - M - w, y, w, 84, s["tag"], font=f["heading"], weight=800, size=42, color=on_main, align="center", dir="rtl", lh=1.9, valign="middle", max_lines=1))
        y += 84 + 40
    if s["title"]:
        els.append(scene.text("title", M, y, cw, th, s["title"], font=f["heading"], weight=800, size=tsize, color=pal["text"], align="right", dir="rtl", lh=1.4))
        y += th + 40
    if s["body"]:
        els.append(scene.text("body", M, y, cw, bh, s["body"], font=f["body"], weight=700 if only else 500, size=bsize, color=pal["text"] if only else colors.mix(pal["text"], bg, 0.18), align="right", dir="rtl", lh=1.75))
        y += bh + 40
    for k, st in enumerate(s["steps"]):
        els.append(scene.rect(f"st{k}", M, y, cw, step_h, "#ffffff", radius=30, stroke={"color": pal["line"], "w": 2}))
        els.append(scene.ellipse(f"sn{k}", W - M - 96, y + 22, 74, 74, main))
        els.append(scene.text(f"sd{k}", W - M - 96, y + 22, 74, 74, fatext.fa_digits(k + 1), font=f["heading"], weight=800, size=40, color=on_main, align="center", dir="rtl", lh=1.8, valign="middle"))
        els.append(scene.text(f"sx{k}", M + 30, y, cw - 160, step_h, st, font=f["body"], weight=700, size=44, color=pal["text"], align="right", dir="rtl", lh=1.5, valign="middle", max_lines=2, shrink=0.3))
        y += step_h + 22
    if s["steps"]:
        y += 18
    if s["button"]:
        w = min(cw, typeset.measure(s["button"], f["body"], 700, 40, False) + 96)
        els.append(scene.rect("btn-bg", W - M - w, y, w, 92, pal["primary"], radius=46))
        els.append(scene.text("btn", W - M - w, y, w, 92, s["button"], font=f["body"], weight=700, size=40, color=pal["on_primary"], align="center", lh=1.8, valign="middle", max_lines=1))
    els += _footer(kit, handle, i, n, colors.ensure_contrast(main, bg, 3.0), colors.mix(bg, main, 0.28))
    return {"id": f"s{i}", "name": f"اسلاید {i + 1}", "w": W, "h": H, "bg": bg, "elements": els}


def _final(kit: dict, s: dict, handle: str, logo, i: int, n: int) -> dict:
    """پایان: دعوت به اقدام و راه‌های تماسِ همان متن، درشت و وسط‌چین روی رنگِ برند."""
    pal, f = kit["palette"], kit["fonts"]
    top, bottom = pal["dark"], colors.darken(pal["dark"], 0.55)
    cw = W - 2 * M
    accent = pal["accent"] if colors.luminance(pal["accent"]) > 0.35 else "#ffffff"
    title = s["title"] or s["body"]
    body = s["body"] if s["title"] else ""
    tsize = _fit(title, f["heading"], 800, (92, 80, 68, 58), cw, 4, 1.45) if title else 0
    th, bh = _h(title, f["heading"], 800, tsize or 10, cw, 1.45), _h(body, f["body"], 500, 46, cw, 1.75)
    rows = [r for r in ((s["phone_label"], " ".join((s["phone"][:4], s["phone"][4:7], s["phone"][7:])), "#ffffff", pal["text"]) if s["phone"] else None,
                        ("سایت", s["site"], accent, colors.on_color(accent)) if s["site"] else None) if r]
    lh_ = 220.0 if logo else 0.0
    total = lh_ + th + (30 + bh if bh else 0) + 56 + len(rows) * 168
    y = max(120.0, (H - total) / 2 - 20)
    els = [scene.ellipse("c1", W - 420, H - 560, 860, 860, colors.lighten(top, 0.12), opacity=0.35), scene.ellipse("c2", -260, -240, 640, 640, colors.lighten(top, 0.2), opacity=0.28)]
    if logo:
        w = min(460.0, 130 * logo[0] / max(1, logo[1]))
        els.append(scene.rect("logo-bg", (W - w) / 2 - 28, y - 22, w + 56, 174, "#ffffff", radius=34))
        els.append(scene.image("logo", (W - w) / 2, y, w, 130, "logo", fit="contain"))
        y += lh_
    if title:
        els.append(scene.text("title", M, y, cw, th, title, font=f["heading"], weight=800, size=tsize, color="#ffffff", align="center", dir="rtl", lh=1.45))
        y += th
    if body:
        els.append(scene.text("body", M, y + 30, cw, bh, body, font=f["body"], weight=500, size=46, color="#e8eef5", align="center", dir="rtl", lh=1.75))
        y += bh + 30
    y += 56
    for k, (label, value, fill, ink) in enumerate(rows):
        els.append(scene.rect(f"r{k}", M, y, cw, 140, fill, radius=40))
        els.append(scene.text(f"rl{k}", W - M - 340, y, 300, 140, label, font=f["body"], weight=600, size=36, color=ink, align="right", dir="rtl", lh=1.6, valign="middle", max_lines=1))
        els.append(scene.text(f"rv{k}", M + 44, y, cw - 400, 140, fatext.fa_digits(value) if label != "سایت" else value, font=f["heading"], weight=800, size=56, color=ink, align="left", dir="ltr",
                              lh=1.5, valign="middle", max_lines=1, shrink=0.4))
        y += 168
    els += _footer(kit, handle, i, n, "#ffffff", colors.lighten(top, 0.35))
    return {"id": f"s{i}", "name": "پایان", "w": W, "h": H, "bg": scene.gradient(65, (0, top), (1, bottom)), "elements": els}


def _handle(store) -> str:
    """نشانیِ پایینِ اسلاید: اینستاگرام (همان‌جا منتشر می‌شود)، نبود ⇒ سایت."""
    got = {c["kind"]: c["value"] for c in brand.contacts(store)}
    return got.get("instagram") or got.get("website") or ""


def pages(store, slides: list[dict], *, src: ImageSource | None = None, photo: str = "") -> list[dict]:
    """اسلایدها ⇒ صفحه‌های صحنه (هنوز بی‌پیکسل؛ آزمون‌ها همین را می‌سنجند). photo = مرجعِ عکسِ جلد («product:12») یا خالی."""
    kit = brand.kit(store)
    src = src or ImageSource(store)
    logo = src.open("logo", 600) if kit["has_logo"] else None
    size = logo.size if logo is not None else None
    handle, n, out = _handle(store), len(slides), []
    for i, s in enumerate(slides):
        page = _cover(kit, s, handle, size, i, n, photo) if s["role"] == "cover" else _final(kit, s, handle, size, i, n) if s["role"] == "end" else _body(kit, s, handle, size, i, n)
        out.append(scene.finalize_page(page))
    return out


def render(store, slides: list[dict], *, photo: str = "") -> list:
    """اسلایدها ⇒ فهرستِ تصویرِ ۱۰۸۰×۱۳۵۰ (Pillow، RGB)."""
    src = ImageSource(store)
    return [render_png.render_page(p, src) for p in pages(store, slides, src=src, photo=photo)]


# ----------------------------------------------------------------------------- وصل‌کردن به برنامه

def _cover_photo(store, item, slides: list[dict]) -> str:
    """عکسِ جلد از کالای مرتبط با متن: نامِ کاملِ محصول در عنوان/متن (۳)، نوعِ کالا («آبپاش») در خودِ اسلایدها (۲) یا در کپشن و هشتگ (۱). نبود ⇒ '' (جلدِ فقط‌متنی).

    مناسب یعنی: ضلعِ کوچک ≥ ۳۰۰، «بریده» یا زمینه‌سفید (روی کارتِ سفید می‌نشیند) و کالا واقعاً قاب را پر کرده باشد (نقشهٔ خطی و عکسِ خالی نه).
    چند عکسِ هم‌امتیاز ⇒ با شمارهٔ کار یکی انتخاب می‌شود تا جلدِ همهٔ کاروسل‌ها یکی نباشد."""
    from apps.design_studio.images import content_metrics
    from apps.products.models import ProductImage

    def words(s: str) -> set[str]:
        return set(re.findall(r"[\u0621-\u06cc\u200c]{4,}", fatext.strip_marks(s)))

    text = f"{item.title}\n{item.draft}"
    inside, around = words(item.title + json.dumps(slides, ensure_ascii=False)), words(text)
    ranked: dict[int, list[int]] = {}
    for img in ProductImage.objects.filter(product__store=store).select_related("product").order_by("-is_main", "order", "id")[:200]:
        name = (img.product.name or "").strip()
        kind = (re.findall(r"[\u0621-\u06cc\u200c]+", fatext.strip_marks(name)) or [""])[0]
        score = 3 if name and name in text else 2 if kind in inside else 1 if kind in around else 0
        if score:
            ranked.setdefault(score, []).append(img.pk)
    src = ImageSource(store)
    for score in sorted(ranked, reverse=True):
        good = []
        for pk in ranked[score][:12]:
            im = src.open(f"product:{pk}", 700)
            if im is not None and min(im.size) >= 300 and _white_edges(im) and content_metrics(im)["density"] >= 0.2:
                good.append(pk)
        if good:
            return f"product:{good[item.pk % len(good)]}"
    return ""


def _white_edges(im) -> bool:
    """آیا دورِ عکس شفاف یا تقریباً سفید است؟ (وگرنه لبهٔ عکس روی کارتِ سفید دیده می‌شود). کالای بریده‌ای که به لبه رسیده هم پذیرفته است."""
    from PIL import Image

    if im.mode == "RGBA" and im.getchannel("A").resize((40, 40)).histogram()[0] >= 240:      # ≥ ۱۵٪ شفافِ کامل ⇒ پس‌زمینه برداشته شده
        return True
    small = im.convert("RGBA").resize((40, 40))
    flat = Image.new("RGBA", small.size, (255, 255, 255, 255))
    flat.alpha_composite(small)
    px = flat.convert("L").load()
    edge = [px[x, y] for x in range(40) for y in range(40) if x in (0, 39) or y in (0, 39)]
    return sum(v > 238 for v in edge) >= 0.92 * len(edge)


def signature(store, slides: list[dict]) -> str:
    """امضای «چه چیزی کشیده شده»: متنِ اسلایدها + رنگ و فونت و لوگوی برند + نسخهٔ چیدمان. عوض شد ⇒ از نو کشیده شود."""
    kit = brand.kit(store)
    logo = getattr(getattr(store, "logo", None), "name", "") or ""
    raw = json.dumps([VERSION, slides, kit["palette"], kit["fonts"], logo, _handle(store)], ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _drop_old(item, ids: list[int]) -> None:
    """اسلایدهای قبلیِ همین کار را برمی‌دارد؛ عکسی که مالک رویش ویرایش یا پروژه ساخته در کتابخانه می‌ماند (فقط پیوندش از کارِ برنامه باز می‌شود)."""
    from apps.photoedit import services as photo
    from apps.photoedit.models import PhotoAsset

    for a in PhotoAsset.objects.filter(pk__in=ids, store_id=item.plan.store_id):
        used = any(getattr(a, r.get_accessor_name()).exists() for r in PhotoAsset._meta.related_objects if r.one_to_many)
        if not used:
            photo.delete_asset(a)
    for pk in ids:
        refs.remove(item, REF, pk)


def refresh(item, user=None) -> str:
    """اسلایدهای یک کارِ «کاروسل» را اگر متنش تازه است می‌کشد. ⇒ «drawn»، «same»، «none» (متن ساختارِ اسلاید ندارد) یا «slots» (جای خالی دارد).

    ورودی: item (PlanItem)، user (صاحبِ عکس در کتابخانه؛ نبود ⇒ صاحبِ فروشگاه). مدل‌ها ⇐ نوشتن: PhotoAsset، PlanItem.meta/refs."""
    from apps.photoedit import multi

    store, meta = item.plan.store, dict(item.meta or {})
    old = meta.get("slides") or {}
    slides = parse(item.draft)
    if not slides:
        return "none"
    if any(slots.has_open(" ".join([*(str(v) for v in s.values() if isinstance(v, str)), *s.get("steps", [])])) for s in slides):
        return "slots"
    sig = signature(store, slides)
    if old.get("sig") == sig or (item.decision and old.get("ids")):
        return "same"
    n, ids = len(slides), []
    for i, im in enumerate(render(store, slides, photo=_cover_photo(store, item, slides)), 1):
        title = f"اسلاید {fatext.fa_digits(i)} از {fatext.fa_digits(n)} — {item.title}"
        ids.append(multi._store_image(store, user or getattr(store, "owner", None), im, title).pk)
    _drop_old(item, [int(x) for x in old.get("ids") or []])
    for i, pk in enumerate(ids, 1):
        refs.add(item, refs.make(REF, pk, f"اسلاید {fatext.fa_digits(i)} از {fatext.fa_digits(n)}", f"/stores/{store.pk}/photo-editor?asset={pk}"))
    item.meta = {**meta, "slides": {"sig": sig, "ids": ids}}
    item.save(update_fields=["refs", "meta", "updated_at"])
    return "drawn"


def refresh_plan(plan, user=None, *, limit: int = 3) -> int:
    """کاروسل‌های یک برنامه را به‌روز می‌کند (در هر اجرا و هر تیک صدا زده می‌شود)؛ دست‌بالا limit تا در هر نوبت. خطای یکی بقیه را نمی‌خواباند. ⇒ شمارِ کشیده‌شده."""
    done = 0
    for item in plan.items.filter(kind="carousel").exclude(draft="").exclude(decision__in=("skipped", "done")).order_by("day", "order", "id"):
        if done >= limit:
            break
        try:
            done += refresh(item, user) == "drawn"
        except Exception:  # noqa: BLE001 — تصویر کمکی است؛ متنِ آماده سرِ جایش می‌ماند
            logger.exception("mktplan: carousel slides failed for item %s", item.pk)
    return done
