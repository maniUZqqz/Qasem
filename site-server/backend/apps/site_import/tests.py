"""آزمون‌های «ورودِ فروشگاه از روی سایت»: خزندهٔ مؤدب، استخراجِ صفحه، snapshot، ساختِ فروشگاه (بی‌تکرار) و API. بدونِ شبکه (سایتِ ساختگیِ testkit)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.products.models import Category, Product, ProductAttribute, ProductImage, ProductVariant
from apps.stores.models import Membership, Store

from . import branding, crawler as C, extract as X, services, snapshot as S, testkit as T
from .importer import Importer
from .lean import ImportOptions
from .models import SiteImport, SiteImportItem

FULL = ImportOptions.full()      # آزمون‌های «کامل» (ردیفِ سایز، همهٔ عکس‌ها)؛ رفتارِ سبک در tests_lean.py آزموده می‌شود


class CrawlerUnitTests(SimpleTestCase):
    """قاعده‌های خزندهٔ مؤدب: نشانی‌ها، robots، زبان، فاصلهٔ درخواست‌ها."""

    def test_normalize_url_drops_fragment_tracking_and_trailing_slash(self):
        """نشانی استاندارد می‌شود: بدونِ #، بدونِ utm_*، بدونِ «/» ِ آخر؛ نامعتبر ⇒ ''."""
        self.assertEqual(C.normalize_url("/a/b/?utm_source=x&page=2#top", "https://Acme.example/"), "https://acme.example/a/b?page=2")
        self.assertEqual(C.normalize_url("mailto:a@b.c"), "")
        self.assertEqual(C.normalize_url("javascript:void(0)"), "")

    def test_html_robots_is_not_a_policy(self):
        """سایتی که برای robots.txt همان صفحهٔ HTML را می‌دهد robots ندارد؛ متنِ واقعی اعمال می‌شود."""
        self.assertFalse(C.Robots("<!DOCTYPE html><html><body>app</body></html>", "x").present)
        r = C.Robots("User-agent: *\nDisallow: /private\nCrawl-delay: 3\n", "NM-SiteImporter")
        self.assertTrue(r.present)
        self.assertFalse(r.allowed("https://acme.example/private/x"))
        self.assertTrue(r.allowed("https://acme.example/products"))
        self.assertEqual(r.crawl_delay(), 3.0)

    def test_languages_from_hreflang(self):
        """پیشوندِ هر زبان از hreflang خوانده می‌شود و زبانِ هر مسیر درست تشخیص داده می‌شود."""
        langs = C.discover_languages(T.site_pages()[T.HOST + "/"], T.HOST + "/")
        self.assertEqual(langs, {"fa": "/", "en": "/en", "de": "/de"})
        self.assertEqual(C.page_language("/en/products", langs), "en")
        self.assertEqual(C.page_language("/products", langs), "fa")
        self.assertEqual(C.page_language("/endless", langs), "fa")

    def test_fetcher_keeps_the_delay_between_requests(self):
        """بینِ دو درخواست دست‌کم ``delay`` ثانیه صبر می‌شود (ساعتِ ساختگی)."""
        now = [100.0]
        sleeps: list[float] = []
        f = C.Fetcher(delay=1.0, sleep=lambda s: (sleeps.append(s), now.__setitem__(0, now[0] + s)), clock=lambda: now[0])
        resp = mock.Mock(status_code=200, headers={"content-type": "text/html"}, url="https://a.example/")
        resp.iter_content.return_value = [b"<html></html>"]
        with mock.patch.object(f.session, "get", return_value=resp):
            f.get("https://a.example/")
            now[0] += 0.2
            f.get("https://a.example/x")
        self.assertEqual(len(sleeps), 1)
        self.assertAlmostEqual(sleeps[0], 0.8, places=2)

    def test_fetcher_never_leaves_the_site_on_redirect(self):
        """تغییرمسیر به میزبانِ دیگر دنبال نمی‌شود و guard ِ ضدِ SSRF برای هر نشانی پرسیده می‌شود."""
        f = C.Fetcher(delay=0, guard=lambda u: "internal" not in u)
        redirect = mock.Mock(status_code=302, headers={"location": "https://evil.example/x"}, url="https://a.example/")
        with mock.patch.object(f.session, "get", return_value=redirect):
            self.assertEqual(f.get("https://a.example/")[0], 0)
        self.assertEqual(f.get("http://internal.local/")[0], 0)


class FetcherRangeTests(SimpleTestCase):
    """گرفتنِ فایلِ ثابت تکه‌تکه با Range (راهِ دور زدنِ پاسخ‌های بزرگی که وسطشان می‌ایستند)."""

    DATA = bytes(range(256)) * 600                                   # ۱۵۳٬۶۰۰ بایت ⇒ سه تکهٔ ۴۸ کیلوبایتی و ته‌مانده

    def server(self, *, stall_at=None, honor_range=True):
        """یک ``session.get`` ساختگی: Range را اجرا می‌کند؛ اگر ``stall_at`` باشد اولین باری که تکه از آن بایت می‌گذرد وسطش ReadTimeout می‌دهد."""
        import requests

        state = {"stalled": False, "calls": []}

        def get(url, **kw):
            """پاسخِ ساختگیِ یک درخواست."""
            rng = kw["headers"].get("Range", "")
            a, b = [int(x) for x in rng.replace("bytes=", "").split("-")]
            state["calls"].append((a, b))
            if not honor_range:
                body, resp = self.DATA, mock.Mock(status_code=200, headers={"content-type": "image/webp", "content-length": str(len(self.DATA))})
            elif a >= len(self.DATA):
                return mock.Mock(status_code=416, headers={"content-type": "image/webp"})
            else:
                body = self.DATA[a:b + 1]
                resp = mock.Mock(status_code=206, headers={"content-type": "image/webp", "content-range": f"bytes {a}-{a + len(body) - 1}/{len(self.DATA)}"})

            def pieces(_n):
                """بدنه را در تکه‌های کوچک می‌دهد؛ در حالتِ گیر کردن وسطِ تکه می‌ایستد."""
                half = len(body) // 2
                if stall_at is not None and not state["stalled"] and a <= stall_at < a + len(body):
                    state["stalled"] = True
                    yield body[:half]
                    raise requests.ReadTimeout("stalled")
                yield body
            resp.iter_content.side_effect = pieces
            return resp
        return get, state

    def fetcher(self):
        """گیرندهٔ بدونِ مکث."""
        return C.Fetcher(delay=0)

    def test_chunks_are_joined(self):
        """فایل از چند تکهٔ Range کامل و درست چسبانده می‌شود."""
        f = self.fetcher()
        get, state = self.server()
        with mock.patch.object(f.session, "get", side_effect=get):
            code, ctype, body, _ = f.get_ranged("https://a.example/x.webp")
        self.assertEqual((code, ctype, body), (200, "image/webp", self.DATA))
        self.assertGreaterEqual(len(state["calls"]), 3)
        self.assertTrue(all(b - a + 1 <= C.RANGE_CHUNK for a, b in state["calls"]))

    def test_a_stall_in_the_middle_resumes_from_the_same_byte(self):
        """وسطِ یک تکه گیر کرد ⇒ بایت‌های رسیده می‌مانند و درخواستِ بعدی از همان‌جا ادامه می‌دهد؛ فایلِ نهایی بی‌نقص است."""
        f = self.fetcher()
        get, state = self.server(stall_at=C.RANGE_CHUNK + 100)
        with mock.patch.object(f.session, "get", side_effect=get):
            code, _ct, body, _ = f.get_ranged("https://a.example/x.webp")
        self.assertEqual((code, body), (200, self.DATA))
        self.assertTrue(state["stalled"])

    def test_server_without_range_support(self):
        """سرورِ بی‌Range (۲۰۰ با کلِ فایل) هم همان یک پاسخ را کامل برمی‌گرداند."""
        f = self.fetcher()
        get, _state = self.server(honor_range=False)
        with mock.patch.object(f.session, "get", side_effect=get):
            code, _ct, body, _ = f.get_ranged("https://a.example/x.webp")
        self.assertEqual((code, body), (200, self.DATA))

    def test_gives_up_after_the_retries_and_respects_the_size_cap(self):
        """شکستِ دائمی ⇒ (۰، خالی)؛ فایلِ بزرگ‌تر از سقف ⇒ شکست."""
        import requests

        f = self.fetcher()
        with mock.patch.object(f.session, "get", side_effect=requests.ConnectionError("down")) as g:
            self.assertEqual(f.get_ranged("https://a.example/x.webp", retries=2)[0], 0)
        self.assertEqual(g.call_count, 3)
        get, _state = self.server()
        with mock.patch.object(f.session, "get", side_effect=get):
            self.assertEqual(f.get_ranged("https://a.example/x.webp", max_bytes=1000)[0], 0)


class CrawlerRunTests(SimpleTestCase):
    """خزشِ یک سایتِ ساختگی روی دیسک."""

    def crawl(self, **kw):
        """سایتِ ساختگی را می‌خزد و (crawler, index) را برمی‌گرداند."""
        tmp = tempfile.mkdtemp(prefix="siteimp_")
        fetcher = T.FakeFetcher(robots=kw.pop("robots", None))
        cfg = C.CrawlConfig(start_url=T.HOST + "/", out_dir=Path(tmp), languages=kw.pop("languages", ["fa", "en"]), **kw)
        cr = C.SiteCrawler(cfg, fetcher=fetcher)
        return cr, cr.run(), fetcher

    def test_crawls_both_languages_and_skips_cart_and_other_languages(self):
        """فارسی و انگلیسی گرفته می‌شود؛ سبد و زبانِ ناخواسته (de) نه."""
        _cr, idx, fetcher = self.crawl()
        urls = set(idx["pages"])
        self.assertIn(T.HOST + "/products/valves/f1", urls)
        self.assertIn(T.HOST + "/en/products/valves/f1", urls)
        self.assertFalse(any("/cart" in u or "/de" in u for u in fetcher.log if u != T.HOST + "/robots.txt"))
        self.assertEqual(idx["pages"][T.HOST + "/en/products/valves/f1"]["status"], 200)

    def test_only_primary_language_by_default(self):
        """بدونِ ``languages`` فقط زبانِ ریشه خزیده می‌شود."""
        _cr, idx, _f = self.crawl(languages=[])
        self.assertFalse(any("/en" in u for u in idx["pages"]))

    def test_robots_disallow_is_respected(self):
        """مسیرِ ممنوعِ robots.txt هرگز گرفته نمی‌شود."""
        _cr, idx, fetcher = self.crawl(robots="User-agent: *\nDisallow: /products/fittings\n")
        self.assertNotIn(T.HOST + "/products/fittings/f3", idx["pages"])
        self.assertFalse(any("/fittings" in u for u in fetcher.log))

    def test_resume_does_not_refetch(self):
        """اجرای دوباره صفحه‌های گرفته‌شده را دوباره نمی‌گیرد."""
        cr, idx, _f = self.crawl()
        n = len(idx["pages"])
        second = C.SiteCrawler(C.CrawlConfig(start_url=T.HOST + "/", out_dir=cr.out, languages=["fa", "en"]), fetcher=T.FakeFetcher())
        second.run()
        pages_fetched = [u for u in second.fetcher.log if not u.endswith("robots.txt")]
        self.assertEqual(pages_fetched, [])
        self.assertEqual(len(second.index["pages"]), n)

    def test_lost_index_is_rebuilt_from_page_files_without_network(self):
        """index.json گم/ناقص شد (مثلاً دو خزشِ هم‌زمان) ⇒ صفحه‌های کاملِ روی دیسک بدونِ درخواست بازیابی می‌شوند."""
        cr, idx, _f = self.crawl()
        n = len(idx["pages"])
        (cr.out / "index.json").unlink()
        second = C.SiteCrawler(C.CrawlConfig(start_url=T.HOST + "/", out_dir=cr.out, languages=["fa", "en"]), fetcher=T.FakeFetcher())
        second.run()
        self.assertEqual([u for u in second.fetcher.log if not u.endswith("robots.txt")], [])
        self.assertEqual(len(second.index["pages"]), n)

    def test_half_written_page_file_is_fetched_again(self):
        """فایلِ نیمه‌کاره (بدونِ </html>) پذیرفته نمی‌شود و دوباره گرفته می‌شود."""
        cr, idx, _f = self.crawl()
        victim = T.HOST + "/products/valves/f1"
        cr.page_path(victim).write_text("<html><body>half", encoding="utf-8")
        (cr.out / "index.json").unlink()
        second = C.SiteCrawler(C.CrawlConfig(start_url=T.HOST + "/", out_dir=cr.out, languages=["fa", "en"]), fetcher=T.FakeFetcher())
        second.run()
        self.assertIn(victim, second.fetcher.log)
        self.assertTrue(cr.page_path(victim).read_text(encoding="utf-8").rstrip().lower().endswith("</html>"))

    def test_second_crawl_on_the_same_folder_is_refused(self):
        """قفلِ پوشه: تا وقتی خزشِ اول کار می‌کند خزشِ دوم با پیامِ فارسی رد می‌شود (و بعد از پایانِ اولی آزاد است)."""
        if C.fcntl is None:
            self.skipTest("قفلِ فایل روی این سیستم نیست")
        cr, _idx, _f = self.crawl()
        held = cr._lock()
        try:
            other = C.SiteCrawler(C.CrawlConfig(start_url=T.HOST + "/", out_dir=cr.out), fetcher=T.FakeFetcher())
            with self.assertRaises(C.CrawlError):
                other.run()
        finally:
            held.close()
        C.SiteCrawler(C.CrawlConfig(start_url=T.HOST + "/", out_dir=cr.out), fetcher=T.FakeFetcher()).run()

    def test_definite_404_is_not_asked_again(self):
        """صفحه‌ای که ۴۰۴ داد در اجرای بعدی دوباره پرسیده نمی‌شود؛ خطای شبکه (۰) دوباره تلاش می‌شود."""
        cr, idx, _f = self.crawl()
        gone, flaky = T.HOST + "/gone", T.HOST + "/flaky"
        cr.index["pages"][gone] = {"status": 404, "type": "text/html"}
        cr.index["pages"][flaky] = {"status": 0, "type": ""}
        cr.save_index()
        home = cr.page_path(T.HOST + "/")                          # صفحهٔ آغازِ ذخیره‌شده به این دو نشانی پیوند می‌دهد
        home.write_text(home.read_text(encoding="utf-8").replace("</main>", '<a href="/gone">g</a><a href="/flaky">f</a></main>'), encoding="utf-8")
        again = C.SiteCrawler(C.CrawlConfig(start_url=T.HOST + "/", out_dir=cr.out, languages=["fa", "en"]), fetcher=T.FakeFetcher())
        again.run()
        self.assertNotIn(gone, again.fetcher.log)
        self.assertIn(flaky, again.fetcher.log)

    def test_asset_on_disk_is_reused_when_the_index_forgot_it(self):
        """فایلِ ثابتِ کاملِ روی دیسک (نامِ فایل = اثرانگشتِ نشانی + پسوند) حتی اگر index.json فراموشش کرده دوباره گرفته نمی‌شود."""
        cr, _idx, _f = self.crawl()
        url = T.HOST + "/media/1/640.a.png"
        name = cr.download_asset(url)
        self.assertTrue(name)
        cr.index["assets"].clear()
        again = C.SiteCrawler(C.CrawlConfig(start_url=T.HOST + "/", out_dir=cr.out), fetcher=T.FakeFetcher())
        again.index["assets"].clear()
        self.assertEqual(again.download_asset(url), name)
        self.assertNotIn(url, again.fetcher.log)

    def test_max_pages_caps_the_crawl(self):
        """سقفِ صفحه رعایت می‌شود و باقیِ صف در stats می‌آید."""
        _cr, idx, _f = self.crawl(max_pages=3)
        self.assertLessEqual(idx["stats"]["fetched_now"], 3)
        self.assertGreater(idx["stats"]["left_in_queue"], 0)


class ExtractTests(SimpleTestCase):
    """خواندنِ یک صفحهٔ محصول و اجزای آن."""

    def page(self):
        """صفحهٔ محصولِ f1 ِ سایتِ ساختگی."""
        return X.parse_page(T.site_pages()[T.HOST + "/products/valves/f1"], T.HOST + "/products/valves/f1")

    def test_breadcrumbs_title_h1_and_description(self):
        """مسیرِ صفحه، تیتر و توضیحِ متا خوانده می‌شود."""
        p = self.page()
        self.assertEqual([t for t, _u in p.breadcrumbs], ["خانه", "محصولات", "شیرآلات", "شیر توپی"])
        self.assertEqual(p.h1, "شیر توپی")
        self.assertIn("سایز", p.description)

    def test_variants_from_code_table(self):
        """سلولِ data-code ⇒ کدِ کالا (آخرین تکهٔ شبیهِ کد) و برچسبِ سایز؛ ستون‌های دیگر ⇒ ویژگی."""
        v = X.variants_from_tables(self.page())
        self.assertEqual([x["sku"] for x in v], ["0100-001", "0100-002", "0100-003"])
        self.assertEqual(v[0]["name"], "25 · 3/4 in")
        self.assertEqual(v[0]["attrs"], {"DN": "25", "اتصال": "رزوه‌ای"})
        self.assertTrue(all(x["price"] is None for x in v))

    def test_price_column_is_read_only_when_numeric(self):
        """ستونِ قیمت فقط وقتی عدد باشد (با رقمِ فارسی و جداکننده) خوانده می‌شود؛ «—» و متن قیمت نیست."""
        html = ('<main><h1>x</h1><table><thead><tr><th>کد</th><th>قیمت (تومان)</th></tr></thead><tbody>'
                '<tr><td data-code="1"><bdi>AB-100</bdi></td><td>۱٬۲۵۰٬۰۰۰</td></tr><tr><td data-code="1"><bdi>AB-200</bdi></td><td>استعلام</td></tr></tbody></table></main>')
        v = X.variants_from_tables(X.parse_page(html, "https://a.example/p"))
        self.assertEqual([x["price"] for x in v], [1250000.0, None])

    def test_gallery_dedupes_sizes_and_picks_the_biggest(self):
        """همان عکس با اندازه‌های ۳۲۰/۶۴۰/۱۰۸۰ یکی می‌شود و بزرگ‌ترین نشانی می‌ماند."""
        snap_prod = S._product_from_page(self.page(), {n.lower() for n in X.ROOT_CRUMBS})
        urls = [i["url"] for i in snap_prod["images"]]
        self.assertEqual(urls, [T.HOST + "/media/1/1080.a.png", T.HOST + "/media/11/1080.a.png"])

    def test_contacts_logo_and_footer(self):
        """تلفن، واتساپ، لوگوی SVG ِ سربرگ و جملهٔ پاورقی خوانده می‌شود."""
        p = X.parse_page(T.site_pages()[T.HOST + "/"], T.HOST + "/")
        self.assertEqual(p.contacts["phones"], ["+989120000000"])
        self.assertEqual(p.contacts["whatsapp"], ["https://wa.me/989120000000"])
        self.assertEqual(p.logo["kind"], "svg")
        self.assertIn("viewBox", p.logo["svg"])
        self.assertIn("Building a greener field", p.footer_lines)

    def test_faq_and_steps(self):
        """پرسش‌وپاسخ (details) و مراحلِ شماره‌دار (ol) خوانده می‌شود."""
        p = X.parse_page(T.site_pages()[T.HOST + "/guide"], T.HOST + "/guide")
        self.assertEqual(p.faq[0][0], "هزینهٔ ارسال چیست؟")
        self.assertEqual(p.steps[0], ("انتخابِ کالا", "سایزِ مورد نیاز را در جدول پیدا کنید."))

    def test_label_value_lists_are_not_faq(self):
        """``dl/dt/dd`` ِ «برچسب ⇒ مقدار» (خروجیِ ماشین‌حساب) پرسش‌وپاسخ نیست؛ ولی ``dt`` ِ پرسشی هست."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup("<main><dl><dt>دبی</dt><dd>۱۷۵ لیتر در دقیقه</dd><dt>پرداخت چطور است؟</dt><dd>بعد از پیش‌فاکتور.</dd></dl></main>", "html.parser")
        self.assertEqual(X._faq(soup), [("پرداخت چطور است؟", "بعد از پیش‌فاکتور.")])

    def test_jsonld_product_without_table(self):
        """صفحه‌ای با JSON-LD ِ Product (بدونِ جدول) هم محصول شناخته می‌شود و قیمتِ ثبت‌شده در آن خوانده می‌شود."""
        html = ('<html><head><title>کفش | Shop</title><script type="application/ld+json">{"@type":"Product","name":"کفش","sku":"K1",'
                '"description":"کفشِ سبک","offers":{"@type":"Offer","price":"250000"}}</script></head><body><main><h1>کفش</h1></main></body></html>')
        prod = S._product_from_page(X.parse_page(html, "https://a.example/p/k"), set())
        self.assertEqual((prod["name"], prod["sku"], prod["price"], prod["description"]), ("کفش", "K1", 250000.0, "کفشِ سبک"))

    def test_css_vars(self):
        """متغیرهای رنگیِ CSS (هگز؛ سه‌رقمی ⇒ شش‌رقمی) خوانده می‌شود."""
        self.assertEqual(X.parse_stylesheet_vars(":root{--a:#ABC;--b:#112233;--c:12px}"), {"--a": "#aabbcc", "--b": "#112233"})


class SnapshotTests(SimpleTestCase):
    """snapshot از روی یک خزشِ ساختگی."""

    @classmethod
    def setUpClass(cls):
        """یک بار خزش و ساختِ snapshot برای همهٔ آزمون‌های این کلاس."""
        super().setUpClass()
        cls.dir = T.write_crawl(Path(tempfile.mkdtemp(prefix="siteimp_")))
        cls.snap = json.loads((cls.dir / "snapshot.json").read_text(encoding="utf-8"))

    def test_brand_and_site_facts(self):
        """نامِ برند از پسوندِ مشترکِ عنوان‌ها، شعارِ صفحهٔ اصلی و پاورقی، تماس و رنگ‌های لوگو."""
        s = self.snap["site"]
        self.assertEqual(s["name"], "Acme")
        self.assertEqual(s["headline"], "هر قطره در جای خودش")
        self.assertEqual(s["footer_tagline"], "Building a greener field")
        self.assertEqual(s["contact"]["phones"], ["+989120000000"])
        self.assertEqual(s["colors"]["primary"], "#55b947")
        self.assertEqual(s["colors"]["secondary"], "#1fb5ce")
        self.assertIn("#55b947", s["logo"]["svg"])                    # var(--color-leaf) با مقدارِ CSS حل شده

    def test_categories_products_and_language_pairing(self):
        """دو دسته، سه محصول، نامِ انگلیسیِ محصولِ جفت‌شده، شمارِ سایزها."""
        self.assertEqual({c["name"] for c in self.snap["categories"]}, {"شیرآلات", "اتصالات"})
        by = {p["name"]: p for p in self.snap["products"]}
        self.assertEqual(set(by), {"شیر توپی", "شیر کشویی", "زانو"})
        self.assertEqual(by["شیر توپی"]["names"], {"en": "Ball valve"})
        self.assertEqual(len(by["شیر توپی"]["variants"]), 3)
        self.assertEqual(self.snap["counts"]["variants"], 7)
        self.assertEqual(by["شیر کشویی"]["description"], "شیر کشویی برای قطعِ جریانِ آب در ابتدای خط؛ بدنهٔ پلیمری.")
        self.assertEqual(by["شیر توپی"]["description"], "")            # متنِ تکراریِ راهنمای جدول توضیحِ محصول نیست

    def test_dark_text_color_prefers_ink_over_leaf_dark(self):
        """رنگِ «تیره/متن» مرکبِ سایت (--color-ink) است، نه سبزِ تیره‌ای که فقط «dark» در نامش دارد؛ بی‌مرکب ⇒ theme-color."""
        css = {"--color-leaf": "#55b947", "--color-leaf-dark": "#1b5e2a", "--color-ink": "#10303b"}
        self.assertEqual(S.brand_colors(css, "#020912", [])["dark"], "#10303b")
        self.assertEqual(S.brand_colors({"--color-leaf": "#55b947"}, "#020912", [])["dark"], "#020912")

    def test_missing_list_is_honest(self):
        """هر چه سایتِ ساختگی ندارد در «نیست» می‌آید (قیمت، درباره، نشانی، ایمیل، گواهی…) و چیزی ساخته نمی‌شود."""
        keys = {m["key"] for m in self.snap["missing"]}
        self.assertTrue({"prices", "about", "address", "email", "socials", "certificates", "warranty", "persian_name"} <= keys)
        self.assertNotIn("product_images", keys)


class BrandPrefixTests(SimpleTestCase):
    """برداشتنِ پیشوندِ نامِ برند از توضیحِ سایت (برای این‌که متن‌های بازاریابی «نام: نام: …» نشوند)."""

    def test_prefix_is_stripped_only_when_text_remains(self):
        """«فروشگاهِ X: …» و «X - …» برداشته می‌شود؛ متنِ بی‌پیشوند و متنی که فقط نامِ برند است دست‌نخورده می‌ماند."""
        from apps.site_import import branding as B

        self.assertEqual(B.strip_brand_prefix("فروشگاهِ Acme: آبپاش و شیر برای باغ.", "Acme"), "آبپاش و شیر برای باغ.")
        self.assertEqual(B.strip_brand_prefix("Acme - آبپاش و شیر.", "Acme"), "آبپاش و شیر.")
        self.assertEqual(B.strip_brand_prefix("آبپاش و شیر برای باغ.", "Acme"), "آبپاش و شیر برای باغ.")
        self.assertEqual(B.strip_brand_prefix("Acme", "Acme"), "Acme")
        self.assertEqual(B.strip_brand_prefix("", "Acme"), "")


class ImporterTests(TestCase):
    """ساختِ فروشگاه از snapshot: درست، بی‌تکرار و بی‌قیمتِ ساختگی."""

    @classmethod
    def setUpTestData(cls):
        """خزشِ ساختگی + کاربرِ مالک."""
        cls.dir = T.write_crawl(Path(tempfile.mkdtemp(prefix="siteimp_")))
        cls.snap = json.loads((cls.dir / "snapshot.json").read_text(encoding="utf-8"))
        cls.owner = User.objects.create_user("owner-si", password="x")

    def run_import(self, **kw):
        """یک ورودِ کامل (بی‌شبکه) و گزارشش."""
        brief = kw.pop("brief", {"target_audience": "باغدارها", "pronunciations": {"Acme": "اَکمی"}, "tone": "ساده و روشن"})
        kw.setdefault("options", FULL)
        return Importer(self.snap, owner=self.owner, crawl_dir=self.dir, brief=brief, **kw).run()

    def test_creates_store_profile_categories_products(self):
        """فروشگاه، پروفایل، دسته‌ها، محصول‌ها، سایزها، ویژگی‌ها و عکس‌ها ساخته می‌شود."""
        res = self.run_import()
        store = Store.objects.get(pk=res["store_id"])
        self.assertEqual((store.name, store.owner_id), ("Acme", self.owner.pk))
        self.assertEqual(store.contact["phone"], "09120000000")
        self.assertEqual(store.colors["primary"], "#55b947")
        self.assertEqual(store.social_links["website"], T.HOST)
        self.assertEqual(store.target_audience, "باغدارها")
        prof = store.profile
        self.assertEqual(prof.pronunciations["Acme"], "اَکمی")
        self.assertIn("بسته به مقصد", prof.shipping_policy)                # پاسخِ پرسشِ «ارسال» عیناً از سایت
        self.assertIn("پیش‌فاکتور", prof.payment_info)
        self.assertIn("نامعلوم", prof.business_rules)
        self.assertIn("صفحه‌های سایت", prof.business_rules)                # توضیحِ خودِ سایت از صفحه‌های اطلاعاتی (راهنما…)
        self.assertEqual(Category.objects.filter(store=store).count(), 2)
        self.assertEqual(Product.objects.filter(store=store).count(), 3)
        self.assertEqual(ProductVariant.objects.filter(product__store=store).count(), 7)
        p = Product.objects.get(store=store, name="شیر توپی")
        self.assertEqual(p.category.name, "شیرآلات")
        self.assertEqual(p.variants.count(), 3)
        self.assertEqual(sorted(p.variants.values_list("sku", flat=True)), ["0100-001", "0100-002", "0100-003"])
        self.assertEqual(p.images.count(), 2)
        self.assertTrue(p.images.filter(is_main=True).exists())
        self.assertTrue(store.logo)
        keys = set(p.attributes.values_list("key", flat=True))
        self.assertTrue({"گروه کالا", "تعداد سایز", "DN", "نشانی در سایت", "قیمت و موجودی"} <= keys)

    def test_never_invents_price_or_stock(self):
        """قیمت ۰ و موجودی ۰ می‌ماند، وضعیتِ «پیش‌سفارش» و یادداشتِ استعلام؛ هیچ ارقامِ ساختگی در متن‌ها نیست."""
        res = self.run_import()
        for p in Product.objects.filter(store_id=res["store_id"]):
            self.assertEqual(float(p.price), 0.0)
            self.assertEqual(p.stock_quantity, 0)
            self.assertEqual(p.stock_status, Product.StockStatus.PREORDER)
            self.assertIn("استعلام", p.marketing_notes)
            self.assertFalse(p.variants.exclude(price_override=None).exists())

    def test_second_run_is_idempotent(self):
        """اجرای دوباره چیزی دوبرابر نمی‌کند؛ محصولِ بی‌تغییر ``unchanged`` است."""
        first = self.run_import()
        n_prod, n_var, n_img = Product.objects.count(), ProductVariant.objects.count(), ProductImage.objects.count()
        second = Importer(self.snap, owner=self.owner, crawl_dir=self.dir, store=Store.objects.get(pk=first["store_id"]), options=FULL).run()
        self.assertEqual((Product.objects.count(), ProductVariant.objects.count(), ProductImage.objects.count()), (n_prod, n_var, n_img))
        self.assertEqual(second["stats"]["products_unchanged"], 3)
        self.assertEqual(second["stats"]["products_new"], 0)
        self.assertEqual(SiteImportItem.objects.filter(kind="product").count(), 3)

    def test_changed_product_is_updated_not_duplicated(self):
        """اگر سایتِ مبدأ عوض شد (سایزِ تازه) همان محصول به‌روز می‌شود، نه دوباره ساخته."""
        first = self.run_import()
        snap2 = json.loads(json.dumps(self.snap))
        prod = next(p for p in snap2["products"] if p["name"] == "زانو")
        prod["variants"].append({"sku": "0300-009", "name": "32 mm", "attrs": {"DN": "32"}, "price": None})
        res = Importer(snap2, owner=self.owner, crawl_dir=self.dir, store=Store.objects.get(pk=first["store_id"]), options=FULL).run()
        self.assertEqual(res["stats"]["products_updated"], 1)
        self.assertEqual(Product.objects.filter(store_id=first["store_id"]).count(), 3)
        self.assertEqual(Product.objects.get(store_id=first["store_id"], name="زانو").variants.count(), 3)

    def test_price_in_site_is_kept(self):
        """قیمتی که خودِ سایت داده بود ذخیره می‌شود (و یادداشتِ «استعلام» نمی‌آید)."""
        snap = json.loads(json.dumps(self.snap))
        prod = snap["products"][0]
        prod["price"] = 1250000.0
        res = Importer(snap, owner=self.owner, crawl_dir=self.dir, options=FULL).run()
        p = Product.objects.get(store_id=res["store_id"], name=prod["name"])
        self.assertEqual(float(p.price), 1250000.0)
        self.assertEqual(p.marketing_notes, "")

    def test_one_bad_product_does_not_stop_the_rest(self):
        """خطا در یک محصول فقط همان را رد می‌کند و در هشدارها می‌آید."""
        snap = json.loads(json.dumps(self.snap))
        snap["products"][0]["variants"][0]["attrs"] = {"k": object().__class__}      # JSON‌ناپذیر ⇒ خطا
        res = Importer(snap, owner=self.owner, crawl_dir=self.dir, options=FULL).run()
        self.assertEqual(res["stats"]["product_errors"], 1)
        self.assertEqual(Product.objects.filter(store_id=res["store_id"]).count(), 2)
        self.assertTrue(res["warnings"])


class ServiceTests(TestCase):
    """هماهنگ‌کنندهٔ ورود (services.run_import): اجرای دوباره برای همان سایتِ همان مالک."""

    def test_rerun_for_the_same_site_updates_the_same_store(self):
        """بدونِ store ِ صریح هم اجرای دوم همان فروشگاه را به‌روز می‌کند (نه فروشگاهِ دوم)؛ مالکِ دیگر فروشگاهِ خودش را می‌گیرد."""
        d = T.write_crawl(Path(tempfile.mkdtemp(prefix="siteimp_")))
        owner = User.objects.create_user("owner-svc", password="x")
        other = User.objects.create_user("other-svc", password="x")
        with mock.patch.object(services, "crawl_dir_for", return_value=d):
            first = services.run_import(T.HOST + "/", owner=owner, crawl=False, brief={})
            second = services.run_import(T.HOST + "/", owner=owner, crawl=False, brief={})
            third = services.run_import(T.HOST + "/", owner=other, crawl=False, brief={})
        self.assertEqual(first.state, SiteImport.State.DONE)
        self.assertEqual(first.store_id, second.store_id)
        self.assertEqual(Store.objects.filter(owner=owner).count(), 1)
        self.assertEqual((second.stats["products_new"], second.stats["products_unchanged"]), (0, 3))
        self.assertEqual(Product.objects.filter(store=first.store).count(), 3)
        self.assertNotEqual(third.store_id, first.store_id)


class BrandingTests(SimpleTestCase):
    """متن‌ها و تبدیل‌های برند."""

    def test_fa_phone(self):
        """+98… به 0… تبدیل می‌شود."""
        self.assertEqual(branding.fa_phone("+989120000000"), "09120000000")
        self.assertEqual(branding.fa_phone("021-1234"), "0211234")

    def test_svg_to_png_returns_none_without_a_renderer(self):
        """بدونِ cairosvg و sharp لوگوی SVG به PNG نمی‌شود و None برمی‌گردد (نه خطا)."""
        with mock.patch.object(branding, "_sharp_dir", return_value=None):
            self.assertIsNone(branding.svg_to_png(T.LOGO_SVG))
        self.assertIsNone(branding.svg_to_png(""))

    def test_svg_to_png_with_sharp_when_available(self):
        """اگر sharp روی این ماشین هست، لوگو PNG ِ شفاف می‌شود (در غیرِ این صورت رد می‌شود)."""
        if branding._sharp_dir() is None:
            self.skipTest("sharp روی این ماشین نیست")
        png = branding.svg_to_png(S.resolve_svg_vars(T.LOGO_SVG, {"--color-leaf": "#55b947", "--color-water": "#1fb5ce"}))
        self.assertTrue(png and png.startswith(b"\x89PNG"))


class ApiTests(TestCase):
    """API ِ شروعِ ورود: ایمنی و وضعیت."""

    def setUp(self):
        """کاربرِ واردشده."""
        self.user = User.objects.create_user("u-si", password="x")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_requires_login(self):
        """بی‌ورود ⇒ ۴۰۱/۴۰۳."""
        self.assertIn(APIClient().post("/api/v1/site-import/", {"url": "https://acme.example"}, format="json").status_code, (401, 403))

    def test_rejects_internal_addresses(self):
        """نشانیِ داخلی (SSRF) رد می‌شود."""
        r = self.client.post("/api/v1/site-import/", {"url": "http://127.0.0.1:8000/"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("داخلی", r.json()["detail"])

    def test_starts_a_background_import_and_blocks_a_second_one(self):
        """ورودِ معتبر ۲۰۲ می‌دهد و کارِ Celery را صف می‌کند؛ دومی تا پایانِ اولی ۴۰۹ است."""
        with mock.patch("apps.site_import.services.public_guard", return_value=True), mock.patch("apps.site_import.tasks.run_import_task.delay") as delay:
            r = self.client.post("/api/v1/site-import/", {"url": "https://acme.example/", "languages": ["fa", "en"], "max_pages": 50}, format="json")
            self.assertEqual(r.status_code, 202, r.content)
            self.assertEqual(r.json()["state"], "PENDING")
            delay.assert_called_once()
            r2 = self.client.post("/api/v1/site-import/", {"url": "https://acme.example/"}, format="json")
            self.assertEqual(r2.status_code, 409)
        rec = SiteImport.objects.get(pk=r.json()["id"])
        self.assertEqual((rec.owner_id, rec.options["max_pages"], rec.languages), (self.user.pk, 50, ["fa", "en"]))
        self.assertEqual(self.client.get(f"/api/v1/site-import/{rec.pk}/").json()["host"], "acme.example")
        other = APIClient()
        other.force_authenticate(User.objects.create_user("u2-si", password="x"))
        self.assertEqual(other.get(f"/api/v1/site-import/{rec.pk}/").status_code, 404)

    def test_updating_an_existing_store_needs_settings_access(self):
        """ورود روی فروشگاهِ دیگران ⇒ ردِ دسترسی."""
        other_store = Store.objects.create(owner=User.objects.create_user("o3-si", password="x"), name="دیگری")
        with mock.patch("apps.site_import.services.public_guard", return_value=True), mock.patch("apps.site_import.tasks.run_import_task.delay"):
            r = self.client.post("/api/v1/site-import/", {"url": "https://acme.example/", "store_id": other_store.pk}, format="json")
        self.assertIn(r.status_code, (403, 404))

    def test_store_members_see_store_imports_and_strangers_do_not(self):
        """عضوِ فعالِ فروشگاه ورودهای همان فروشگاه را می‌بیند (از لایهٔ دسترسی، نه فقط شروع‌کننده)؛ عضوِ غیرفعال و غریبه ۴۰۴ می‌گیرند؛ ورودِ بی‌فروشگاه فقط برای شروع‌کننده است."""
        store = Store.objects.create(owner=self.user, name="فروشگاهِ آزمایشی")
        member = User.objects.create_user("m-si", password="x")
        Membership.objects.create(store=store, user=member, role=Membership.Role.ADMIN)
        gone = User.objects.create_user("g-si", password="x")
        Membership.objects.create(store=store, user=gone, role=Membership.Role.ADMIN, is_active=False)
        stranger = User.objects.create_user("s-si", password="x")
        mine = SiteImport.objects.start(self.user, store=store, url="https://acme.example/", host="acme.example")
        loose = SiteImport.objects.start(self.user, url="https://loose.example/", host="loose.example")

        def get(user, path):
            """GET با کاربرِ داده‌شده."""
            c = APIClient()
            c.force_authenticate(user)
            return c.get(path)

        self.assertEqual({r["id"] for r in get(self.user, "/api/v1/site-import/").json()}, {mine.pk, loose.pk})
        self.assertEqual({r["id"] for r in get(member, "/api/v1/site-import/").json()}, {mine.pk})
        self.assertEqual(get(member, f"/api/v1/site-import/{mine.pk}/").status_code, 200)
        self.assertEqual(get(member, f"/api/v1/site-import/{loose.pk}/").status_code, 404)
        for nobody in (gone, stranger):
            self.assertEqual(get(nobody, "/api/v1/site-import/").json(), [])
            self.assertEqual(get(nobody, f"/api/v1/site-import/{mine.pk}/").status_code, 404)
        # سقفِ «یک ورودِ فعال» فقط برای خودِ شروع‌کننده است؛ ورودِ همکار مانعِ شما نمی‌شود
        SiteImport.objects.filter(pk=mine.pk).update(state=SiteImport.State.CRAWLING)
        with mock.patch("apps.site_import.services.public_guard", return_value=True), mock.patch("apps.site_import.tasks.run_import_task.delay"):
            c = APIClient()
            c.force_authenticate(member)
            self.assertEqual(c.post("/api/v1/site-import/", {"url": "https://acme.example/"}, format="json").status_code, 202)
            c2 = APIClient()
            c2.force_authenticate(self.user)
            self.assertEqual(c2.post("/api/v1/site-import/", {"url": "https://acme.example/"}, format="json").status_code, 409)
