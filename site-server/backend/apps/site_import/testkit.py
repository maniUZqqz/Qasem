"""ابزارِ آزمون: یک «سایتِ ساختگی» (برند «آکمه»: کاملاً خیالی) با صفحهٔ اصلی، دو دسته، سه محصول (جدولِ سایز/کد)، نسخهٔ انگلیسی و عکس‌های PNG ِ کوچک.

هیچ شبکه‌ای لازم نیست: ``FakeFetcher`` به‌جای ``Fetcher`` می‌نشیند و پاسخ‌ها از یک دیکشنری می‌آیند. هیچ دادهٔ واقعیِ آدم یا شرکتی در این فایل نیست.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image

HOST = "https://acme.example"

CSS = ":root{--color-leaf:#55b947;--color-water:#1fb5ce;--color-ink:#10303b;--color-line:#dce7e3}"
LOGO_SVG = ('<svg viewBox="0 0 100 20" aria-hidden="true"><path fill="var(--color-leaf)" d="M0 0L50 0L50 20L0 20Z"/>'
            '<path fill="var(--color-water)" d="M50 0L100 0L100 20L50 20Z"/></svg>')


def png_bytes(color=(40, 160, 80), size=(60, 40), alpha=False) -> bytes:
    """یک عکسِ PNG ِ کوچک (با یا بدونِ شفافیت) برای آزمون."""
    buf = io.BytesIO()
    Image.new("RGBA" if alpha else "RGB", size, color + ((255,) if alpha else ())).save(buf, "PNG")
    return buf.getvalue()


def _head(title: str, lang: str = "fa", desc: str = "") -> str:
    """سرِ صفحه با عنوان، توضیح، theme-color، لینک‌های hreflang و شیوه‌نامه."""
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>{title}</title>'
            f'<meta name="description" content="{desc}"><meta name="theme-color" content="#020912">'
            f'<link rel="alternate" hreflang="fa" href="{HOST}/"><link rel="alternate" hreflang="en" href="{HOST}/en">'
            f'<link rel="alternate" hreflang="de" href="{HOST}/de"><link rel="stylesheet" href="/assets/root.css">'
            f'<link rel="icon" href="/favicon.svg"></head><body>')


def _shell(inner: str, prefix: str = "") -> str:
    """سربرگ (لوگوی SVG در پیوندِ خانه، منو) + محتوا + پاورقی با تلفن و شعار."""
    return (f'<header><a href="{prefix or "/"}" aria-label="Acme">{LOGO_SVG}</a><nav><a href="{prefix}/products">محصولات</a>'
            f'<a href="{prefix}/guide">راهنما</a><a href="{prefix}/cart">سبد</a></nav></header><main>{inner}</main>'
            f'<footer><p>Building a greener field</p><a href="tel:+989120000000">تماس</a><a href="https://wa.me/989120000000">واتساپ</a></footer></body></html>')


def _table(rows: list[tuple[str, str, str, str]]) -> str:
    """جدولِ سایز: ستونِ «کد» (سلولِ data-code با نام، برچسب و کد) + DN + نوعِ اتصال."""
    body = "".join(f'<tr><td data-code="true"><span><strong>{nm}</strong><bdi>{lab}</bdi></span><span><bdi dir="ltr">{code}</bdi></span></td>'
                   f'<td data-label="DN"><bdi>{dn}</bdi></td><td data-label="اتصال"><bdi>{conn}</bdi></td></tr>' for nm, lab, code, dn, conn in
                   [(r[0], r[1], r[2], r[3].split("|")[0], r[3].split("|")[1]) for r in rows])
    return f'<table><thead><tr><th>کد</th><th>DN</th><th>اتصال</th></tr></thead><tbody>{body}</tbody></table>'


def product_html(title: str, group: str, group_path: str, pid: str, rows, imgs: list[int], desc: str = "", prefix: str = "") -> str:
    """صفحهٔ محصول: breadcrumb، گالری (srcset با اندازه‌های ۳۲۰/۶۴۰/۱۰۸۰ و تصویرِ کوچکِ تکراری)، توضیح و جدولِ سایز."""
    gal = "".join(f'<img src="/media/{i}/640.a.png" srcset="/media/{i}/320.a.png 320w, /media/{i}/640.a.png 640w, /media/{i}/1080.a.png 1080w" width="640" height="400" alt="{title}">' for i in imgs)
    thumbs = "".join(f'<img src="/media/{i}/320.a.png" width="72" alt="{title}">' for i in imgs)
    inner = (f'<nav class="crumbs"><ol><li><a href="{prefix}/">خانه</a></li><li><a href="{prefix}/products">محصولات</a></li>'
             f'<li><a href="{prefix}{group_path}">{group}</a></li><li><span aria-current="page">{title}</span></li></ol></nav>'
             f'<div class="gallery">{gal}<div class="thumbs">{thumbs}</div></div><h1>{title}</h1><span class="chips"><bdi>{len(rows)} سایز</bdi></span>'
             + (f"<p>{desc}</p>" if desc else "") + '<p>برای سفارش، دکمهٔ سبد کنارِ کدِ هر سایز را بزنید؛ تعداد را در سبد تعیین می‌کنید.</p>'
             f'<a href="tel:+989120000000">استعلام</a><section><h2>جدولِ سایزها</h2>{_table(rows)}</section>')
    return _head(f"{title} | Acme", "fa" if not prefix else "en", f"{title}: {len(rows)} سایز") + _shell(inner, prefix)


def category_html(name: str, tiles: list[tuple[str, str, int]], prefix: str = "", stats: str = "") -> str:
    """صفحهٔ دسته: تیتر + شمارنده‌ها + کاشی‌ها (پیوند + عکس + نام)."""
    t = "".join(f'<li><a href="{href}"><img src="/media/{i}/640.a.png" width="64" alt=""><b>{nm}</b></a></li>' for nm, href, i in tiles)
    return _head(f"{name} | Acme", "fa" if not prefix else "en") + _shell(f"<div><h1>{name}</h1><p>{stats}</p></div><ul>{t}</ul>", prefix)


def site_pages() -> dict[str, str]:
    """همهٔ صفحه‌های سایتِ ساختگی: {نشانی: HTML}. محصولِ دوم توضیحِ متنی دارد و اولی ندارد؛ هیچ‌جا قیمت نیست."""
    pages: dict[str, str] = {}
    pages[f"{HOST}/"] = (_head("Acme | آبیاری قطره‌ای، مستقیم از تولیدکننده", "fa", "فروشگاهِ آکمه: لوله و اتصالاتِ آبیاری.")
                         + _shell('<h1>هر قطره در جای خودش</h1><p>لوله و اتصالات برای باغ و گلخانه؛ مستقیم از تولیدکننده.</p>'
                                  '<a href="/products">محصولات</a><a href="/guide">راهنما</a><a href="/en">English</a>'))
    pages[f"{HOST}/products"] = _head("محصولات | Acme") + _shell(
        '<h1>محصولات</h1><ul><li><a href="/products/valves"><img src="/media/1/640.a.png" alt=""><b>شیرآلات</b></a></li>'
        '<li><a href="/products/fittings"><img src="/media/2/640.a.png" alt=""><b>اتصالات</b></a></li></ul>')
    pages[f"{HOST}/products/valves"] = category_html("شیرآلات", [("شیر توپی", "/products/valves/f1", 1), ("شیر کشویی", "/products/valves/f2", 2)], stats="۲ خانواده ۵ کالا")
    pages[f"{HOST}/products/fittings"] = category_html("اتصالات", [("زانو", "/products/fittings/f3", 3)], stats="۱ خانواده ۲ کالا")
    pages[f"{HOST}/products/valves/f1"] = product_html("شیر توپی", "شیرآلات", "/products/valves", "f1",
                                                      [("شیر توپی", "25 · 3/4 in", "0100-001", "25|رزوه‌ای"), ("شیر توپی", "32 · 1 in", "0100-002", "32|رزوه‌ای"),
                                                       ("شیر توپی", "40 · 1 1/2 in", "0100-003", "40|پیچی")], [1, 11])
    pages[f"{HOST}/products/valves/f2"] = product_html("شیر کشویی", "شیرآلات", "/products/valves", "f2",
                                                      [("شیر کشویی", "50 mm", "0200-001", "50|فلنج"), ("شیر کشویی", "63 mm", "0200-002", "63|فلنج")], [2],
                                                      desc="شیر کشویی برای قطعِ جریانِ آب در ابتدای خط؛ بدنهٔ پلیمری.")
    pages[f"{HOST}/products/fittings/f3"] = product_html("زانو", "اتصالات", "/products/fittings", "f3",
                                                        [("زانو", "20 mm", "0300-001", "20|جوشی"), ("زانو", "25 mm", "0300-002", "25|جوشی")], [3])
    pages[f"{HOST}/guide"] = _head("راهنما | Acme", desc="چطور سفارش بدهیم و پاسخِ پرسش‌های رایج.") + _shell(
        '<h1>راهنما</h1><ol><li><b>انتخابِ کالا</b><p>سایزِ مورد نیاز را در جدول پیدا کنید.</p></li><li><b>ثبتِ سفارش</b><p>با موبایل وارد شوید و سفارش بدهید.</p></li></ol>'
        '<details><summary><span>هزینهٔ ارسال چیست؟</span></summary><p>بسته به مقصد و حجمِ سفارش هماهنگ می‌شود.</p></details>'
        '<details><summary><span>پرداخت چطور است؟</span></summary><p>بعد از پیش‌فاکتور هماهنگ می‌شود.</p></details>')
    # نسخهٔ انگلیسی
    pages[f"{HOST}/en"] = _head("Acme | Drip irrigation, straight from the maker", "en") + _shell(
        '<h1>Every drop in place</h1><p>Pipes and fittings for orchards and greenhouses.</p><a href="/en/products/valves">Valves</a>', "/en")
    pages[f"{HOST}/en/products"] = _head("Products | Acme", "en") + _shell('<h1>Products</h1><a href="/en/products/valves">Valves</a>', "/en")
    pages[f"{HOST}/en/guide"] = _head("Guide | Acme", "en") + _shell("<h1>Guide</h1><p>How to order, step by step, in a few clear lines.</p>", "/en")
    pages[f"{HOST}/en/products/valves"] = category_html("Valves", [("Ball valve", "/en/products/valves/f1", 1)], prefix="/en")
    pages[f"{HOST}/en/products/valves/f1"] = product_html("Ball valve", "Valves", "/products/valves", "f1", [("Ball valve", "25 · 3/4 in", "0100-001", "25|threaded")], [1], prefix="/en")
    return pages


class FakeFetcher:
    """جایگزینِ ``Fetcher`` برای آزمون: پاسخ‌ها از دیکشنریِ صفحه‌ها؛ فایل‌های ثابت (CSS/PNG/SVG) هم دارد؛ نشانیِ ناموجود ⇒ ۴۰۴."""

    def __init__(self, pages: dict[str, str] | None = None, robots: str | None = None):
        """ورودی: pages (پیش‌فرض ``site_pages()``)، robots (متنِ robots.txt یا None = همان صفحهٔ HTML ِ سایت‌های بی‌robots)."""
        self.pages = pages if pages is not None else site_pages()
        self.robots = robots
        self.delay = 1.0
        self.requests_made = 0
        self.log: list[str] = []
        self.guard = None

    def get(self, url: str, *, max_bytes: int = 0, retries: int = 0):
        """⇒ (کد، content-type، بدنه، نشانی)."""
        self.requests_made += 1
        self.log.append(url)
        path = url.replace(HOST, "") or "/"
        if path == "/robots.txt":
            if self.robots is None:
                return 200, "text/html", self.pages[f"{HOST}/"].encode(), url
            return 200, "text/plain", self.robots.encode(), url
        if path == "/assets/root.css":
            return 200, "text/css", CSS.encode(), url
        if path.startswith("/media/"):
            return 200, "image/png", png_bytes(), url
        if path == "/favicon.svg":
            return 200, "image/svg+xml", LOGO_SVG.replace("var(--color-leaf)", "#55b947").replace("var(--color-water)", "#1fb5ce").encode(), url
        key = url.rstrip("/") if path != "/" else url
        if key in self.pages:
            return 200, "text/html; charset=utf-8", self.pages[key].encode("utf-8"), url
        return 404, "text/html", b"not found", url


def write_crawl(out: Path, pages: dict[str, str] | None = None) -> Path:
    """سایتِ ساختگی را (بدونِ شبکه) با ``SiteCrawler`` می‌خزد و پوشهٔ خزش را برمی‌گرداند (فایل‌های ثابت هم گرفته می‌شود)."""
    from .crawler import CrawlConfig, SiteCrawler
    from . import snapshot as S

    crawler = SiteCrawler(CrawlConfig(start_url=HOST + "/", out_dir=out, languages=["fa", "en"]), fetcher=FakeFetcher(pages))
    crawler.run()
    snap = S.build_snapshot(out)
    for a in S.wanted_assets(snap):
        crawler.download_asset(a)
    crawler.save_index()
    (out / "snapshot.json").write_text(json.dumps(S.build_snapshot(out), ensure_ascii=False), encoding="utf-8")
    return out
