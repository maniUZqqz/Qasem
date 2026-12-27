"""آزمون‌های تحلیلِ رقیبان: جست‌وجوی بی نامِ خودِ برند، کالای هم‌جنس، پیامِ فارسیِ خطا و رقیبِ راست‌گو (بی پایگاه‌داده و شبکه)."""
import requests
from django.test import SimpleTestCase

from services.ai.prompts.market_analysis import _silent_sources, compact_web_items, honest_competitor, validate_market
from services.research import web

OURS = "آبپاش ضربه ای تمام دور پلاستیکی"

#: titles of a real search (Torob and Basalam, 1405/10/06)
REAL = [
    ("torob", "آبپاش ضربه ای تمام دور سایز 3/4", 62500, ""),
    ("torob", "آبپاش ضربه ای تمام دور سایز 3/4", 62500, ""),
    ("torob", "آبپاش کشاورزی پلاستیکی تمام دور", 48000, ""),
    ("basalam", "آبپاش سمپاش مه پاش تلمبه ای 2 دو لیتری پرسیس", 952000, "فلورامی"),
    ("basalam", "آبپاش قطره ای گلدان ", 95460, "کال شاپ"),
    ("basalam", "آبپاش آرایشگری حرفه ای Barber", 581100, "Vertex"),
    ("basalam", "آبپاش تمام دور پیلتار ترکیه سه چهارم اینچ ", 800000, "آبیاری قطره ای نوین"),
]


def rows(data=REAL):
    """ردیف‌های آزمون را به شکلِ خروجیِ بازارگاه‌ها می‌سازد."""
    return [{"source": s, "title": t, "price_toman": p, "seller": v, "url": ""} for s, t, p, v in data]


class MarketQueryTests(SimpleTestCase):
    """عبارتِ جست‌وجو."""

    def test_the_shops_own_brand_is_not_searched(self):
        """آزمون: برندِ خودِ فروشگاه در جست‌وجوی رقیب نمی‌آید، نه از «برند» و نه از نام."""
        own = ("ABAone", "اباوان", "abaone")
        self.assertEqual(web.market_query(OURS, "ABAone", own), OURS)
        self.assertEqual(web.market_query(f"{OURS} اباوان", "", own), OURS)

    def test_a_resold_brand_stays(self):
        """آزمون: برندی که فروشگاه فقط می‌فروشد در جست‌وجو می‌ماند، بی تکرار."""
        self.assertEqual(web.market_query("کفش دویدن", "نایکی", ("کفشِ من",)), "کفش دویدن نایکی")
        self.assertEqual(web.market_query("کفش دویدن نایکی", "نایکی", ()), "کفش دویدن نایکی")

    def test_a_name_made_of_the_brand_is_kept(self):
        """آزمون: وقتی بی نامِ برند چیزی جز اندازه نمی‌ماند، نام دست نمی‌خورد."""
        self.assertEqual(web.market_query("گلناز ۲۵۰ گرم", "", ("گلناز",)), "گلناز ۲۵۰ گرم")


class RelevantTests(SimpleTestCase):
    """کالای هم‌جنس."""

    def test_unrelated_goods_and_repeats_are_left_out(self):
        """آزمون: سمپاش، آبپاشِ آرایشگری و ردیفِ تکراری کنار می‌روند و هم‌جنس‌ها اول‌اند."""
        kept, dropped = web.relevant(rows(), OURS)
        titles = [item["title"] for item in kept]
        self.assertEqual(len(titles), 3)
        self.assertEqual(dropped, 4)
        self.assertFalse([t for t in titles if "سمپاش" in t or "آرایشگری" in t or "گلدان" in t])
        self.assertEqual(kept[0]["match"], "same")

    def test_a_thin_market_is_shown_whole(self):
        """آزمون: وقتی هم‌جنس کم است چیزی پنهان نمی‌شود، فقط نشان می‌خورد."""
        kept, dropped = web.relevant(rows(REAL[3:6]), OURS)
        self.assertEqual((len(kept), dropped), (3, 0))
        self.assertTrue(all(item["match"] == "different" for item in kept))
        self.assertEqual(compact_web_items(kept)[0]["match"], "different")

    def test_web_pages_pass_through(self):
        """آزمون: نتیجهٔ وب کالا نیست و سنجیده نمی‌شود."""
        page = {"source": "web:brave", "title": "فروشگاهِ آبیاری", "url": "https://x.ir"}
        kept, dropped = web.relevant([*rows(), page], OURS)
        self.assertEqual(kept[-1], page)
        self.assertEqual(dropped, 4)


class ShortNameTests(SimpleTestCase):
    """نامِ کوتاه: «درپوش فشاری»ِ آبیاری درِ نمکدان نیست."""

    TRADE = web.trade_words(
        "آبپاش، اتصالات و شیرآلاتِ آبیاری، مستقیم از تولیدکننده",
        "آبپاش، اتصالات و شیرآلاتِ آبیاری برای مزرعه، باغ و گلخانه.",
        "کشاورزان و باغداران (آبیاریِ مزرعه، باغ و گلخانه) و فروشنده‌های لوازمِ آبیاری",
        "اتصالات قطره‌ای",
    )

    def test_the_trade_comes_from_the_shops_own_words(self):
        """آزمون: رشته از متن‌های خودِ فروشگاه، پرتکرارترین اول؛ فقط نامِ کوتاه آن را می‌گیرد."""
        self.assertEqual(self.TRADE[0], "ابیاری")
        self.assertNotIn("اتصالات", self.TRADE)                       # واژهٔ همه‌جایی رشته نیست: با آن درپوشِ آبسردکن و پایهٔ صندلی آمد
        self.assertEqual(web.market_query("درپوش فشاری", "", (), self.TRADE), "درپوش فشاری ابیاری")
        self.assertEqual(web.market_query(OURS, "", (), self.TRADE), OURS)

    def test_lids_of_another_trade(self):
        """آزمون: درِ نمکدان رقیبِ درپوشِ آبیاری نیست؛ حتی وقتی چیزِ دیگری پیدا نشده («رقیبی پیدا نشد» راست است، قیمتِ درِ نمکدان نه)."""
        salt = [("basalam", "درپوش نمکپاش و نمکدان سیلیکونی فشاری", 922000, "آپادانا")]
        pipes = [("basalam", f"درپوش فشاری لوله آبیاری قطره ای {n}", 5000 + n, "آبرسان") for n in (16, 20, 25)]
        self.assertEqual(web.relevant(rows(salt), "درپوش فشاری", None, self.TRADE), ([], 1))
        kept, dropped = web.relevant(rows(salt + pipes), "درپوش فشاری", None, self.TRADE)
        self.assertEqual((len(kept), dropped), (3, 1))
        self.assertTrue(all("لوله" in item["title"] for item in kept))


class PlainErrorTests(SimpleTestCase):
    """پیامِ خطا."""

    def test_the_owner_reads_persian_not_a_traceback(self):
        """آزمون: برای هر جور خطا یک جملهٔ فارسی، بی نشانی و متنِ انگلیسی."""
        response = requests.Response()
        response.status_code = 404
        cases = [
            requests.HTTPError("404 Client Error: Not Found for url: https://x", response=response),
            requests.Timeout("read timed out"), requests.ConnectionError("Max retries"), ValueError("no json"),
        ]
        for exc in cases:
            text = web.plain_error("digikala", exc)
            self.assertIn("دیجی‌کالا", text)
            self.assertNotRegex(text, r"[A-Za-z]")


class HonestCompetitorTests(SimpleTestCase):
    """رقیبِ راست‌گو."""

    @staticmethod
    def rival(**fields):
        """یک رقیبِ کامل با مقدارهای داده‌شده."""
        base = dict.fromkeys(("name", "brand", "product", "price", "where_sells", "how_sells", "source"), "")
        return {**base, "strengths": [], "weaknesses": [], **fields}

    def test_a_marketplace_is_not_a_competitor(self):
        """آزمون: «Torob» به «کجا می‌فروشد» می‌رود."""
        item = honest_competitor(self.rival(name="Torob"))
        self.assertEqual((item["name"], item["where_sells"]), ("فروشنده‌ای در ترب", "ترب"))
        item = honest_competitor(self.rival(name="دیجی‌کالا", brand="پیلتار"))
        self.assertEqual(item["name"], "پیلتار")
        self.assertEqual(honest_competitor(self.rival(name="فلورامی"))["name"], "فلورامی")

    def test_guesses_about_quality_are_dropped(self):
        """آزمون: حدس دربارهٔ کیفیتِ رقیب و «اطلاعاتِ کم» ضعف نیست؛ ضعفِ واقعی می‌ماند."""
        item = honest_competitor(self.rival(name="x", weaknesses=[
            "احتمالاً کیفیت پایین‌تر نسبت به ABAone", "اطلاعات محدودی در مورد برند", "قیمت بالاتر نسبت به ما",
        ]))
        self.assertEqual(item["weaknesses"], ["قیمت بالاتر نسبت به ما"])

    def test_a_silent_marketplace_is_not_quoted(self):
        """آزمون: بازارگاهی که جواب نداد به مدل گفته می‌شود؛ آن که جواب داد نه."""
        text = _silent_sources({"sources": [{"source": "torob", "ok": False}, {"source": "basalam", "ok": True}, {"source": "web", "ok": False}]})
        self.assertIn("ترب", text)
        self.assertNotIn("باسلام", text)
        self.assertEqual(_silent_sources({"sources": [{"source": "basalam", "ok": True}]}), "")

    def test_the_whole_answer_is_cleaned(self):
        """آزمون: همین قاعده روی جوابِ کاملِ مدل هم اجرا می‌شود."""
        parsed = {"competitors": [{"name": "Basalam", "price": "650,000 Toman"}],
                  "comparison": ["شاید کیفیت آن‌ها ضعیف‌تر باشد", "ارزان‌ترند"],
                  "content_patterns": ["استفاده از تصاویر با کیفیت پایین.", "ویدیوی نصب"],
                  "observations": ["فروش در باسalam"]}
        validate_market(parsed)
        self.assertEqual(parsed["competitors"][0]["price"], "650,000 تومان")
        self.assertEqual(parsed["content_patterns"], ["ویدیوی نصب"])
        self.assertEqual(parsed["observations"], ["فروش در باسلام"])
        self.assertEqual(parsed["competitors"][0]["name"], "فروشنده‌ای در باسلام")
        self.assertEqual(parsed["comparison"], ["ارزان‌ترند"])
