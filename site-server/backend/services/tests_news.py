"""آزمونِ خبرِ واقعی برای محتوای خبری (services.research.news). بی‌شبکه: فیدها ساختگی‌اند."""
import datetime as dt

from django.test import SimpleTestCase

from services.research import news

NOW = dt.datetime(2026, 12, 26, 17, 0, tzinfo=dt.timezone.utc)


def feed(*items) -> bytes:
    """فیدِ ساختگی. ورودی: (تیتر، خلاصه، زمان)؛ خروجی: XML."""
    rows = "".join(f"<item><title>{t}</title><link>https://x.ir/{i}</link><description><![CDATA[<p>{d}</p>]]></description><pubDate>{w}</pubDate>"
                   f"<category>ورزشی</category></item>" for i, (t, d, w) in enumerate(items))
    return f"<rss><channel><title>x</title>{rows}</channel></rss>".encode()


class NewsTests(SimpleTestCase):
    """تشخیصِ موضوعِ خبری، خواندنِ فید، پالایش و متنِ پرامپت."""

    def test_only_a_real_request_for_news_counts(self):
        """«خبرِ ورزشی» خبری است؛ «خبرِ ساختگی ننویس» و «خبرنامه» نه."""
        self.assertTrue(news.wants_news("خبرِ ورزشیِ روز در باشگاه"))
        self.assertTrue(news.wants_news("", "قالبِ اخبارِ هفته"))
        self.assertFalse(news.wants_news("سه عادتِ تمرین", "خبرِ ساختگی ننویس"))
        self.assertFalse(news.wants_news("عضویت در خبرنامه"))

    def test_topics_follow_the_words(self):
        """باشگاه ⇒ تمرین؛ آبیاری ⇒ کشاورزی؛ متنِ بی‌حوزه ⇒ هیچ."""
        self.assertEqual(news.topics_of("خبرِ ورزشی و درسِ تمرینی برای باشگاه و مربی")[0], "fitness")
        self.assertEqual(news.topics_of("خبرهای آبیاری و کشاورزی")[0], "agriculture")
        self.assertEqual(news.topics_of("سلام"), [])

    def test_both_date_styles_are_read(self):
        """RFC 822، منطقهٔ تهران و ISO ِ بی‌منطقه (ورزش سه) خوانده می‌شوند؛ ردیفِ بی‌تاریخ دور می‌رود."""
        rows = news.parse(feed(("الف ب پ ت", "x", "Sat, 26 Dec 2026 16:15:24 GMT"), ("ث ج چ ح", "x", "26 Dec 2026 20:24:52 +0330"),
                               ("خ د ذ ر", "x", "2026-12-26T16:37:02"), ("ز ژ س ش", "x", "")), "ایسنا")
        self.assertEqual([r["published"][:16] for r in rows], ["2026-12-26T16:15", "2026-12-26T20:24", "2026-12-26T16:37"])
        self.assertEqual(rows[0]["summary"], "x")

    def test_old_and_sensitive_items_are_left_out_and_the_match_comes_first(self):
        """خبرِ کهنه، مرگ و سیاست نمی‌آید؛ خبرِ نزدیک‌تر به موضوع اول است."""
        rows = news.parse(feed(("پیشکسوتِ کشتیِ ایران درگذشت", "a", "Sat, 26 Dec 2026 16:15:24 GMT"),
                               ("نتیجهٔ دیدارهای هفتهٔ هفدهمِ لیگ", "b", "Sat, 26 Dec 2026 16:00:00 GMT"),
                               ("خوابِ کافی اثرِ تمرینِ قدرتی را بیشتر می‌کند", "پژوهشگران گفتند", "Fri, 25 Dec 2026 10:00:00 GMT"),
                               ("کشفِ تازه دربارهٔ تمرینِ قدرتی و خواب", "c", "Tue, 01 Dec 2026 10:00:00 GMT")), "ایسنا")
        got = news.latest("خبرِ تمرینِ قدرتی برای باشگاه", now=NOW, fetch=lambda f: rows)
        self.assertEqual([r["title"] for r in got], ["خوابِ کافی اثرِ تمرینِ قدرتی را بیشتر می‌کند", "نتیجهٔ دیدارهای هفتهٔ هفدهمِ لیگ"])

    def test_a_general_feed_needs_the_field_in_the_title_and_dull_items_go(self):
        """فیدِ عمومی: واژهٔ حوزه باید در تیتر باشد (ترانزیتِ کامیون نه)؛ قیمتِ روز وقتی سه خبرِ بهتر هست نمی‌آید."""
        when = "Sat, 26 Dec 2026 16:00:00 GMT"
        own = news.parse(feed(("روشِ تازهٔ آبیاریِ باغ در زمستان", "a", when), ("آموزشِ کاشتِ گندم در خاکِ شور", "b", when), ("بیمهٔ ذرت در هر هکتار بالا رفت", "c", when),
                              ("پیاز ۳۳۵ هزار تومانی در بازارِ تهران", "کشاورزان", when)), "مهر")
        general = news.parse(feed(("سندِ تازه برای هر کامیونِ ایرانی", "محصولات کشاورزی", when)), "ایسنا")
        got = [r["title"] for r in news.latest("خبرِ کشاورزی", now=NOW, fetch=lambda f: general if f[1].endswith(news.ONLY) else own)]
        self.assertEqual(len(got), 3)
        self.assertFalse([t for t in got if "پیاز" in t or "کامیون" in t])

    def test_medical_news_is_not_for_a_gym(self):
        """خبرِ بارداری و دارو برای باشگاه نمی‌آید تا وقتی خبرِ بهتری هست؛ برای موضوعِ سلامت می‌آید."""
        when = "Sat, 26 Dec 2026 16:00:00 GMT"
        rows = news.parse(feed(("در بارداری نیازی به غذای دو نفر نیست", "پژوهش", when), ("طلای تاریخیِ والیبال در جهان", "b", when),
                               ("رکوردِ تازهٔ کشتی در سالِ نو", "c", when)), "مهر")
        gym = [r["title"] for r in news.latest("خبرِ ورزشی و نکتهٔ تمرینی برای باشگاه", now=NOW, fetch=lambda f: rows)]
        self.assertEqual(len(gym), 2)
        self.assertFalse([t for t in gym if "بارداری" in t])
        self.assertTrue([r for r in news.latest("خبرِ سلامت و تغذیه", now=NOW, fetch=lambda f: rows) if "بارداری" in r["title"]])

    def test_the_prompt_names_the_source_and_the_shamsi_day(self):
        """هر خبر شماره، تیتر و «منبع، روزِ شمسی» دارد."""
        text = news.block([{"title": "تیترِ واقعی", "summary": "خلاصه", "publisher": "ایسنا", "published": "2026-12-26T16:15:24+00:00", "url": "https://x"}])
        self.assertIn("[1] «تیترِ واقعی» — خلاصه (ایسنا، ۵ دی)", text)
        self.assertEqual(news.block([]), "")

    def test_a_broken_feed_gives_no_rows(self):
        """شبکهٔ قطع یا XML ِ خراب ⇒ فهرستِ خالی، نه خطا."""
        from unittest.mock import patch

        with patch("services.research.news.requests.get", side_effect=OSError("down")):
            self.assertEqual(news._fetch(("ایسنا", "https://no.such/feed")), [])

    def test_an_objective_gets_the_items_only_when_it_asks_for_news(self):
        """هدفِ عادی دست‌نخورده می‌ماند؛ هدفِ خبری تیترها را می‌گیرد؛ ایده‌ای که خبرش را دارد دوباره نمی‌گیرد."""
        row = {"title": "تیترِ واقعی", "summary": "", "publisher": "مهر", "published": "2026-12-26T16:15:24+00:00", "url": "https://x"}
        self.assertEqual(news.brief("فروشِ بیشتر", find=lambda *a, **k: [row]), "فروشِ بیشتر")
        self.assertIn("«تیترِ واقعی» (مهر، ۵ دی)", news.brief("خبرِ روزِ ورزش", find=lambda *a, **k: [row]))
        self.assertFalse(news.wants_news("کشتی‌گیرِ سال شد و درسِ آن (خبر: مهر، ۵ دی)"))


class NewsFilmTests(SimpleTestCase):
    """گفتارِ فیلمِ خبری خودِ خبر و منبعش را می‌گوید."""

    ROW = {"title": "نخستین طلای والیبال ایران در جهان", "publisher": "مهر", "published": "2026-12-26T08:00:00+00:00", "summary": ""}

    def _film(self, *lines):
        """فیلم‌نامهٔ سنجیده‌شده با این گفتارها؛ خروجی: گفتارِ صحنه‌ها."""
        from services.ai.prompts.video_script import validate_video_script

        answer = {"concept": "خبر", "cta": "ذخیره کنید", "scenes": [{"visual_prompt": "an empty volleyball court at dawn, wide shot", "narration": x} for x in lines]}
        validate_video_script(answer, 5, language="fa", news=[self.ROW])
        return [s["narration"] for s in answer["scenes"]]

    def test_a_film_that_forgot_the_news_opens_with_it(self):
        self.assertEqual(self._film("هر روز تمرین کنید.", "خوابِ کافی داشته باشید."), ["به گزارشِ مهر: نخستین طلای والیبال ایران در جهان.", "خوابِ کافی داشته باشید."])

    def test_a_film_that_told_it_only_gets_the_source(self):
        got = self._film("والیبالِ ایران نخستین طلای جهان را گرفت.", "پشتِ این طلا تمرینِ پیوسته بود.")
        self.assertEqual(got[0], "به گزارشِ مهر، والیبالِ ایران نخستین طلای جهان را گرفت.")
        self.assertEqual(self._film("مهر: والیبالِ ایران نخستین طلای جهان را گرفت.")[0], "مهر: والیبالِ ایران نخستین طلای جهان را گرفت.")


class UsefulNewsTests(SimpleTestCase):
    """خبری که به کارِ خوانندهٔ صفحهٔ یک کسب‌وکار نمی‌آید جلو نمی‌افتد (دورِ خبریِ چغر و اباوان، ۱۴۰۵/۱۰/۰۵)."""

    def _latest(self, topic, *titles):
        """خبرهای ساختگیِ یک فید با همین تیترها؛ خروجی: تیترهای برگشتی."""
        now = dt.datetime(2026, 12, 26, 12, tzinfo=dt.timezone.utc)
        rows = [{"title": t, "summary": "", "url": "https://example.com/%d" % n, "publisher": "ایسنا", "published": "2026-12-26T08:00:00+00:00", "section": ""} for n, t in enumerate(titles)]
        seen = []

        def fetch(feed):
            """فقط فیدِ اول پر است."""
            seen.append(feed)
            return rows if len(seen) == 1 else []
        return [x["title"] for x in news.latest(topic, limit=8, now=now, fetch=fetch)]

    def test_office_news_goes_last(self):
        """رکورد و روش جلوتر از «تصویبِ برنامهٔ هیاتِ اجرایی» می‌آید."""
        got = self._latest("خبر ورزشی", "تصویب برنامه هیات اجرایی فدراسیون ورزش های نابینایان", "رکورد تازه کشتی گیر ایرانی در تمرین تیم ملی")
        self.assertEqual(got[0], "رکورد تازه کشتی گیر ایرانی در تمرین تیم ملی")

    def test_market_crisis_and_smuggling_are_out(self):
        """بورس، قاچاق و احتکار محتوای یک فروشگاه نیست."""
        self.assertEqual(self._latest("خبر کشاورزی", "جهش شاخص بورس در نخستین روز هفته", "قاچاق پیاز از کشور ادامه دارد هنوز", "سقف بیمه ذرت برای کشاورزان افزایش یافت"),
                         ["سقف بیمه ذرت برای کشاورزان افزایش یافت"])

    def test_news_of_iran_comes_before_a_foreign_transfer(self):
        """طلای والیبالِ ایران جلوتر از ماجرای مربی‌های لیگِ انگلیس می‌آید."""
        got = self._latest("خبر ورزشی", "قهرمانی مربیان اسپانیایی در لیگ برتر انگلیس", "قهرمانی تاریخی ایران در والیبال جهان")
        self.assertEqual(got[0], "قهرمانی تاریخی ایران در والیبال جهان")

    def test_the_told_item_and_the_ready_line(self):
        """`told` همان خبری را می‌یابد که متن گفته؛ `lead` تیتر و منبع را می‌دهد."""
        row = {"title": "نخستین طلای والیبال ایران در جهان", "publisher": "مهر", "published": "2026-12-26T08:00:00+00:00"}
        self.assertIs(news.told("والیبالِ ایران نخستین طلا را گرفت", [row]), row)
        self.assertIsNone(news.told("هر روز سرِ ساعت تمرین کنید", [row]))
        self.assertEqual(news.lead(row), "نخستین طلای والیبال ایران در جهان\n(منبع: مهر، ۵ دی)")

    def test_idea_must_speak_of_its_news(self):
        """دو واژهٔ معنادارِ تیتر باید در ایده باشد؛ «ورزش» و «باشگاه» ربط را ثابت نمی‌کند."""
        row = {"title": "رکورد جادویی زارع: نبازترین کشتی‌گیر جهان"}
        self.assertTrue(news.related("رکوردِ زارع از کجا می‌آید؟", row))
        self.assertFalse(news.related("چالشِ یک‌هفته‌ایِ ورزش در باشگاه", row))

    def test_headline_takes_the_telling_half(self):
        """«روتیتر/ تیتر» ⇒ تکه‌ای که خبر را می‌گوید."""
        self.assertEqual(news.headline({"title": "ستاره سنگین وزن همه را غافلگیر کرد/ رکورد جادویی زارع: نبازترین کشتی‌گیر جهان! (عکس)"}), "رکورد جادویی زارع: نبازترین کشتی‌گیر جهان!")

    def test_day_matches_the_project_calendar(self):
        """تاریخِ شمسیِ مستقلِ این فایل (برای InstAI هم) با تقویمِ پروژه یکی است، روزهای نوروز و پایانِ سال هم."""
        from apps.common.fatext import fa_datetime

        for day in ("2026-12-26", "2026-03-20", "2026-03-21", "2024-03-20", "2025-03-20", "2029-03-19", "2029-03-20", "2028-03-20", "2026-09-22", "2026-09-23", "2033-03-20"):
            y, m, d = fa_datetime(day + "T09:00:00+00:00", with_time=False).split("/")
            months = news.MONTHS_FA
            num = int(m.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
            self.assertEqual(news.day_fa(day + "T09:00:00+00:00"), f"{d.lstrip('۰')} {months[num - 1]}", day)


class WhichNewsTests(SimpleTestCase):
    """کدام خبر گفته شده، با چه منبعی، و کدام تیتر اصلاً خبر است (کپشن‌های ۶۹ و ۷۰ چغر، ۱۴۰۵/۱۰/۰۶)."""

    ISNA = {"title": "بمب‌های نقل‌وانتقالاتی تاریخ لیگ برتر ایران", "summary": "افزایش احتمال حضور سردار آزمون در استقلال", "publisher": "ایسنا", "published": "2026-12-27T04:00:00+00:00"}
    MEHR = {"title": "قهرمانی تاریخی در ۲۰۲۶؛ نخستین طلای والیبال ایران در جهان", "summary": "قهرمانی تاریخی تیم زیر ۱۷ سال پسر ایران در جهان", "publisher": "مهر",
            "published": "2026-12-26T07:00:00+00:00"}
    TEXT = "خبر فوری: تیم زیر ۱۷ سال پسر ایران در مسابقات جهانی والیبال قهرمان شدند! این موفقیت تاریخی است. منبع: مهر"

    def test_the_closest_item_wins_not_the_first(self):
        self.assertIs(news.told(self.TEXT, [self.ISNA, self.MEHR]), self.MEHR)

    def test_one_source_and_the_right_one(self):
        self.assertEqual(news.with_source(self.TEXT, self.MEHR), self.TEXT)
        wrong = news.with_source(self.TEXT.replace("منبع: مهر", "منبع: ایسنا"), self.MEHR)
        self.assertNotIn("ایسنا", wrong)
        self.assertEqual(wrong.count("منبع"), 1)
        self.assertIn("(منبع: مهر، ۵ دی)", wrong)
        both = news.with_source(self.TEXT + "\n(منبع: ایسنا، ۶ دی)", self.MEHR)
        self.assertEqual((both.count("منبع"), "ایسنا" in both), (1, False))

    def test_yesterday_is_not_breaking_news(self):
        self.assertTrue(news.not_urgent(self.TEXT).startswith("تیم زیر ۱۷ سال"))
        self.assertEqual(news.not_urgent("تیم ملی برد."), "تیم ملی برد.")

    def test_a_headline_without_an_event_is_not_picked_first(self):
        now = dt.datetime(2026, 12, 27, 5, tzinfo=dt.timezone.utc)
        rows = [{**self.ISNA, "url": "https://x.ir/1", "section": "ورزش"}, {**self.MEHR, "url": "https://x.ir/2", "section": "ورزش"}]
        got = news.latest("خبرِ ورزشیِ روز", now=now, fetch=lambda feed: rows)
        self.assertEqual(got[0]["publisher"], "مهر")


class WholeHeadlineTests(SimpleTestCase):
    """کپشنِ ۹۹ چغر «با پیروزی برابر هند در فینال؛» را چاپ کرد: روتیتر بی تیتر."""

    def test_a_kicker_never_stands_alone(self):
        from services.research import news

        said = lambda t: news.headline({"title": t})      # noqa: E731
        self.assertEqual(said("با پیروزی برابر هند در فینال؛/ تیم اسنوکر ایران قهرمان آسیا شد"), "با پیروزی برابر هند در فینال؛ تیم اسنوکر ایران قهرمان آسیا شد")
        self.assertEqual(said("با پیروزی برابر هند در فینال / تیم اسنوکر ایران قهرمان آسیا شد"), "تیم اسنوکر ایران قهرمان آسیا شد")
        self.assertEqual(said("تیم ایران قهرمان آسیا شد / در فینالِ رقابت‌های اسنوکر"), "تیم ایران قهرمان آسیا شد")
        self.assertEqual(said("با هدایتِ مربیِ ایرانی تیم به فینال رسید"), "با هدایتِ مربیِ ایرانی تیم به فینال رسید")
        self.assertFalse(said("سپاهان فاتح لیگ سه‌گانه ایران شد؛").endswith("؛"))


class NewsStoryTests(SimpleTestCase):
    """متنِ سنجیدهٔ کپشنِ خبری (کپشنِ ۱۰۰ چغر: زیرِ خبرِ اسنوکر حرفِ کلیِ «هدف‌گذاری» آمده بود)."""

    ROWS = [{"title": "وزیر ورزش از باشگاه بازدید کرد", "summary": "", "publisher": "ایرنا", "published": "2026-12-27T06:00:00+00:00"},
            {"title": "تیم اسنوکر ایران با پیروزی برابر هند قهرمان آسیا شد", "summary": "ایران در فینال ۳ بر ۱ برنده شد", "publisher": "ورزش سه", "published": "2026-12-27T06:00:00+00:00"}]
    GOOD = {"pick": 2, "what": "تیم ملی اسنوکر ایران در فینال ۳ بر ۱ هند را شکست داد و قهرمان آسیا شد.",
            "lesson": "فینال جای امتحانِ کارِ تازه نیست؛ شما هم روزِ مسابقه یا رکوردگیری همان گرم‌کردنِ همیشگی‌تان را تکرار کنید.",
            "today": "امشب ساعت و جای تمرینِ فردا را روی کاغذ بنویسید."}

    def read(self, **kw):
        """جوابِ مدل با تغییرِ خواسته‌شده."""
        from .ai.prompts import news_story

        return news_story.read(dict(self.GOOD, **kw), self.ROWS)

    def test_a_good_story_becomes_the_medium_text(self):
        from .ai.prompts import captions, news_story

        story, refused = self.read()
        self.assertEqual(refused, [])
        text = news_story.text(story, story["row"])
        self.assertIn("(منبع: ورزش سه، ۶ دی)", text)
        self.assertIn("فینال جای امتحانِ کارِ تازه نیست", text)
        row = dict(story["row"], story=text)
        item = {"short": "x", "medium": "با هدف‌گذاریِ دقیق به اهدافتان برسید.", "long": "نظم داشته باشید."}
        self.assertEqual(captions._tell_news(item, [row], "INSTAGRAM"), [])
        self.assertEqual((item["medium"], item["short"]), (text, "تیم اسنوکر ایران با پیروزی برابر هند قهرمان آسیا شد"))
        self.assertIn("READY MEDIUM TEXT", news.brief("خبر روز", rows=[row]))

    def test_a_lesson_for_any_news_is_refused(self):
        self.assertTrue(self.read(lesson="با هدف‌گذاری دقیق و برنامه‌ریزی منظم می‌توانید به خواسته‌های خود برسید.")[1])
        self.assertTrue(self.read(lesson="تلاشِ تیم اسنوکر ایران نشان داد که تمرین منظم بسیار مهم است و باید ادامه یابد.")[1])
        self.assertTrue(self.read(lesson="این تیم اسنوکر ۱۲ سال هر روز تمرین کرده بود؛ شما هم برنامه‌تان را رها نکنید.")[1])

    def test_a_title_is_not_what_happened(self):
        from .ai.prompts import news_story

        only_title = dict(self.GOOD, what="قهرمانی تیم اسنوکر ایران در آسیا با پیروزی برابر هند")
        self.assertTrue(news_story.read(only_title, self.ROWS)[1])
        self.assertEqual(news_story.read(only_title, self.ROWS, last=True)[1], [])

    def test_a_made_up_number_or_a_vague_action_is_never_printed(self):
        story, _ = self.read(what="تیم اسنوکر ایران در فینال ۵ بر ۰ هند را شکست داد و قهرمان آسیا شد.", today="تلاش مهم است و باید ادامه داشته باشد.")
        self.assertEqual(story["what"], "تیم اسنوکر ایران با پیروزی برابر هند قهرمان آسیا شد")
        self.assertEqual(story["today"], "")
