"""آزمون‌های «ai» — موضوع: trends (37 آزمون در 5 کلاس).
کلاس‌ها: FetchTests، FreshnessTests، SuggestionTests، TrendAPITests، ShortPromptAndFieldNewsTests.
اجرا: `python manage.py test apps.ai.tests_trends`

Trends: freshness, honesty about sources, and the rule that kills most ideas.

Two properties carry the weight.

**A trend has a clock.** Everything here that looks like a date test is really
about not sending a shop to film for a moment that has passed.

**Most trends fit no shop.** The suggestion layer throws away any idea whose
`why` is empty or generic, so several tests below feed it a model that answers
with plausible-looking nonsense and check that nonsense does not survive. A
trend page that pairs every trend with every product is one a shop stops reading
on the third visit.
"""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.products.models import Product
from apps.stores.models import Store
from services.research import trends as source

from .trend_models import Trend, TrendIdea
from . import trends as engine

RSS = b"""<?xml version="1.0"?>
<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0"><channel>
<item>
  <title>\xd9\xbe\xd8\xa7\xdb\x8c\xdb\x8c\xd8\xb2</title>
  <ht:approx_traffic>20K+</ht:approx_traffic>
  <ht:picture>https://example.com/a.png</ht:picture>
  <ht:news_item><ht:news_item_title>\xd8\xae\xd8\xa8\xd8\xb1 \xdb\x8c\xda\xa9</ht:news_item_title></ht:news_item>
</item>
<item>
  <title>\xd8\xb4\xd8\xa8 \xdb\x8c\xd9\x84\xd8\xaf\xd8\xa7</title>
  <ht:approx_traffic>5K+</ht:approx_traffic>
</item>
</channel></rss>"""


class FetchTests(TestCase):
    """مجموعهٔ آزمون‌های «Fetch Tests» (پایه: TestCase)."""

    def _response(self, content=RSS, status=200):
        """ابزارِ کمکیِ آزمون: response."""
        class Fake:
            """مجموعهٔ آزمون‌های «Fake»."""

            def __init__(self):
                """سازندهٔ ابزارِ کمکیِ آزمون."""
                self.content = content
                self.status_code = status

            def raise_for_status(self):
                """ابزارِ کمکیِ آزمون: raise for status."""
                if self.status_code >= 400:
                    raise source.requests.HTTPError("boom")

        return Fake()

    def test_trends_are_read_from_the_published_feed(self):
        """آزمون: trends are read from the published feed."""
        with patch.object(source.requests, "get", return_value=self._response()):
            rows = source.fetch_region("IR")
        self.assertEqual([r["title"] for r in rows], ["پاییز", "شب یلدا"])

    def test_the_traffic_figure_is_kept_as_written(self):
        """Parsing "20K+" into a number would add precision we do not have and
        would then have to defend."""
        with patch.object(source.requests, "get", return_value=self._response()):
            rows = source.fetch_region("IR")
        self.assertEqual(rows[0]["traffic"], "20K+")

    def test_a_source_that_is_down_says_so_rather_than_returning_nothing(self):
        """"Nothing is trending" and "we could not check" are different answers
        and lead to different decisions."""
        with patch.object(source.requests, "get", side_effect=source.requests.RequestException("down")):
            with self.assertRaises(source.TrendsUnavailable):
                source.fetch_region("IR")

    def test_one_region_failing_does_not_lose_the_others(self):
        """آزمون: one region failing does not lose the others."""
        calls = []

        def sometimes(*args, **kwargs):
            """ابزارِ کمکیِ درونیِ آزمون: sometimes."""
            calls.append(kwargs.get("params", {}).get("geo"))
            if len(calls) == 1:
                raise source.requests.RequestException("down")
            return self._response()

        with patch.object(source.requests, "get", side_effect=sometimes):
            result = source.fetch(["IR", "US"])
        self.assertTrue(result["trends"])
        self.assertEqual(len(result["problems"]), 1)

    def test_an_unknown_region_is_refused(self):
        """آزمون: an unknown region is refused. خطای مورد انتظار: ValueError."""
        with self.assertRaises(ValueError):
            source.fetch_region("XX")

    def test_platforms_we_cannot_measure_are_listed_as_such(self):
        """A shop that cannot see Instagram trends should know we did not
        check, not conclude that nothing is happening there."""
        rows = {row["key"]: row for row in source.available()}
        self.assertFalse(rows["instagram"]["live"])
        self.assertTrue(rows["instagram"]["note"])


class FreshnessTests(TestCase):
    """مجموعهٔ آزمون‌های «Freshness Tests» (پایه: TestCase)."""

    def test_a_trend_from_today_is_current(self):
        """آزمون: a trend from today is current."""
        trend = Trend.objects.create(title="پاییز", seen_at=timezone.now())
        self.assertFalse(trend.is_stale)

    def test_a_trend_from_last_week_is_not(self):
        """آزمون: a trend from last week is not."""
        old = Trend.objects.create(
            title="نوروز", seen_at=timezone.now() - timedelta(days=7),
        )
        self.assertTrue(old.is_stale)

    def test_stale_trends_are_not_returned_as_current(self):
        """آزمون: stale trends are not returned as current."""
        Trend.objects.create(
            title="نوروز", seen_at=timezone.now() - timedelta(days=7),
        )
        Trend.objects.create(title="پاییز", seen_at=timezone.now())
        self.assertEqual([t.title for t in engine.current()], ["پاییز"])

    def test_refreshing_twice_in_one_day_does_not_duplicate_a_trend(self):
        """A trend still trending this afternoon is the same trend as this
        morning; a row per fetch turns one story into fourteen."""
        payload = {"trends": [{
            "title": "پاییز", "region": "IR", "region_title": "ایران",
            "traffic": "20K+", "image": "", "context": [], "source": "google_trends",
        }], "problems": []}
        with patch.object(source, "fetch", return_value=payload):
            engine.refresh(["IR"])
            second = engine.refresh(["IR"])
        self.assertEqual(Trend.objects.count(), 1)
        self.assertEqual(second["new"], 0)


class SuggestionTests(TestCase):
    """مجموعهٔ آزمون‌های «Suggestion Tests» (پایه: TestCase)."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (ساختِ دادهٔ لازم پیش از اجرای هر متد)."""
        owner = User.objects.create_user("trend-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="فروشگاه کفش")
        self.product = Product.objects.create(
            store=self.store, name="کفش دویدن", price=1_000_000,
        )
        self.trend = Trend.objects.create(title="دو ماراتن", seen_at=timezone.now())

    def _suggest(self, ideas):
        """ابزارِ کمکیِ آزمون: suggest."""
        with patch(
            "apps.ai.services.recorded_json_call", return_value=({"ideas": ideas}, None),
        ):
            return engine.suggest(self.store)

    def _idea(self, **overrides):
        """ابزارِ کمکیِ آزمون: idea."""
        return {
            "trend_id": self.trend.pk,
            "product_id": self.product.pk,
            "kind": "VIDEO",
            "idea": "ویدیوی آماده‌شدن برای ماراتن با این کفش",
            "hook": "سه هفته تا مسابقه",
            "why": "کفش دویدن دقیقاً چیزی است که کسی که برای ماراتن آماده می‌شود می‌خرد",
            **overrides,
        }

    def test_a_well_connected_idea_is_kept(self):
        """آزمون: a well connected idea is kept."""
        result = self._suggest([self._idea()])
        self.assertEqual(len(result["ideas"]), 1)

    def test_an_idea_that_cannot_say_why_is_thrown_away(self):
        """A suggestion nobody can justify is noise wearing the costume of
        insight."""
        result = self._suggest([self._idea(why="این ترند محبوب است")])
        self.assertEqual(result["ideas"], [])
        self.assertEqual(result["dropped"], 1)

    def test_an_empty_reason_is_thrown_away(self):
        """آزمون: an empty reason is thrown away."""
        self.assertEqual(self._suggest([self._idea(why="")])["ideas"], [])

    def test_a_trend_the_model_invented_is_thrown_away(self):
        """آزمون: a trend the model invented is thrown away."""
        self.assertEqual(self._suggest([self._idea(trend_id=9999)])["ideas"], [])

    def test_an_empty_idea_is_thrown_away(self):
        """آزمون: an empty idea is thrown away."""
        self.assertEqual(self._suggest([self._idea(idea="")])["ideas"], [])

    def test_an_unknown_kind_falls_back_rather_than_failing(self):
        """آزمون: an unknown kind falls back rather than failing."""
        result = self._suggest([self._idea(kind="HOLOGRAM")])
        self.assertEqual(result["ideas"][0].kind, TrendIdea.Kind.VIDEO)

    def test_the_list_is_capped(self):
        """A shop reads three ideas and acts on one; it reads twenty and acts
        on none."""
        result = self._suggest([self._idea() for _ in range(20)])
        self.assertLessEqual(len(result["ideas"]), engine.MAX_IDEAS)

    def test_yesterdays_open_ideas_are_replaced_not_accumulated(self):
        """آزمون: yesterdays open ideas are replaced not accumulated."""
        self._suggest([self._idea()])
        self._suggest([self._idea(idea="ایده‌ی تازه")])
        self.assertEqual(
            TrendIdea.objects.filter(state=TrendIdea.State.OPEN).count(), 1,
        )

    def test_an_idea_the_shop_already_used_survives_a_refresh(self):
        """It is a record of what they made, not a suggestion any more."""
        self._suggest([self._idea()])
        used = TrendIdea.objects.first()
        used.state = TrendIdea.State.USED
        used.save()
        self._suggest([self._idea(idea="ایده‌ی تازه")])
        self.assertTrue(TrendIdea.objects.filter(pk=used.pk).exists())

    def test_a_shop_with_no_products_is_told_what_to_do(self):
        """آزمون: a shop with no products is told what to do."""
        Product.objects.all().delete()
        result = engine.suggest(self.store)
        self.assertEqual(result["ideas"], [])
        self.assertIn("محصول", result["note"])

    def test_no_fresh_trends_is_not_an_error(self):
        """آزمون: no fresh trends is not an error."""
        Trend.objects.update(seen_at=timezone.now() - timedelta(days=7))
        result = engine.suggest(self.store)
        self.assertEqual(result["ideas"], [])
        self.assertIn("به‌روزرسانی", result["note"])


@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class ShortPromptAndFieldNewsTests(TestCase):
    """مدل فقط چیزی را می‌بیند که در پنجره‌اش جا می‌شود، و فروشگاهی که ترندِ روز به کارش نمی‌خورد از خبرِ حوزهٔ خودش ایده می‌گیرد (چغر، ۱۴۰۵/۱۰/۰۵)."""

    NEWS = {"title": "پژوهشگران: پیاده‌روی روزانه عملکرد ورزشکاران را بهتر می‌کند", "summary": "نتیجهٔ یک مطالعه روی ورزشکاران", "url": "https://example.ir/1",
            "publisher": "ایسنا", "published": "2026-12-26T06:00:00+00:00"}

    def setUp(self):
        """فروشگاهِ ورزشی با یک کالا، سیزده ترندِ بی‌ربطِ خارجی و دو ترندِ ایران."""
        owner = User.objects.create_user("short-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="باشگاه", business_type="بدنسازی", description="برنامهٔ تمرین برای مربی و ورزشکار")
        self.product = Product.objects.create(store=self.store, name="برنامهٔ تمرین", price=1000)
        news = [{"title": "خبرِ بلند " * 30, "url": "u", "source": "s"}] * 5
        for i in range(40):
            Trend.objects.create(title=f"flood warning {i}", region="GB", seen_at=timezone.now(), context=news)
        self.fit = Trend.objects.create(title="تمرین در خانه", region="GB", seen_at=timezone.now())
        self.iran = Trend.objects.create(title="قیمت دلار", region="IR", seen_at=timezone.now())

    def test_the_related_trend_comes_first_and_the_list_is_short(self):
        """ترندِ هم‌واژه اول، بعد ایران؛ و پرامپت کوتاه می‌ماند هرچقدر هم ترند و خبر زیاد باشد."""
        picked = engine.shortlist(self.store, engine.current(limit=200), [self.product])
        self.assertEqual(picked[0].pk, self.fit.pk)
        self.assertEqual(picked[1].pk, self.iran.pk)
        self.assertLessEqual(len(picked), engine.SEEN_TRENDS)
        self.assertLess(len(engine.build_idea_prompt(self.store, [self.product] * 25, picked)), 9000)

    def _made(self, **ai):
        """جوابِ ساختگیِ ایده‌ساز: یک ایدهٔ خبری و یک فرمولِ بی‌خبر."""
        return {"ai": {"ok": True, **ai}, "ideas": [
            {"title": "روزی چند قدم؟", "logline": "سه نکته از یک پژوهش (خبر: ایسنا، ۵ دی)\n• هر روز راه بروید.", "hook": "امروز راه رفتی؟", "format": "post", "news": self.NEWS},
            {"title": "پشتِ صحنه", "logline": "فرمولِ آماده", "hook": "بیا ببین", "format": "reel", "news": None}]}

    def test_the_shops_own_news_becomes_an_idea_with_its_source(self):
        """ترندی به فروشگاه نمی‌خورد ⇒ ایدهٔ خبریِ حوزهٔ خودش با منبع؛ خبر در فهرستِ ترندهای همه نمی‌آید و مدل بی‌خود دربارهٔ دلار پرسیده نمی‌شود."""
        self.fit.delete()
        with patch("apps.ideabank.generator.generate", return_value=self._made()) as make, patch("apps.ai.services.recorded_json_call") as ask:
            result = engine.suggest(self.store)
        ask.assert_not_called()
        self.assertIn("خبرِ روزِ", make.call_args.kwargs["topic"])
        self.assertEqual(len(result["ideas"]), 1)
        idea = result["ideas"][0]
        self.assertIn("(خبر: ایسنا", idea.idea)
        self.assertEqual((idea.trend.source, idea.product, idea.kind), (engine.FIELD_NEWS, self.product, TrendIdea.Kind.POST))
        self.assertNotIn(idea.trend_id, [t.pk for t in engine.current(limit=200)])
        self.assertIn("خبرهای واقعیِ حوزهٔ خودتان", result["note"])

    def test_a_coaches_app_gets_sport_news_and_no_raw_placeholder(self):
        """نرم‌افزارِ مربی‌ها خبرِ ورزش می‌گیرد نه فناوری؛ «{محصول}» در متنِ ذخیره‌شده با نامِ کالا پر می‌شود."""
        self.store.business_type = "نرم‌افزار و خدمات دیجیتال"
        self.store.description = "اپلیکیشن و هوش مصنوعی برای مربیان؛ فناوری در خدمتِ باشگاه و ورزشکار"
        self.assertEqual(engine.field_of(self.store), "تمرین و تناسبِ اندام")
        self.store.description = "اپلیکیشن و هوش مصنوعی"
        self.assertEqual(engine.field_of(self.store), "فناوری")
        made = self._made()
        made["ideas"][0].update(logline="{محصول} چه کمکی می‌کند؟ (خبر: ایسنا، ۵ دی)", hook="{محصول} را دیده‌ای؟")
        idea = engine.news_ideas(self.store, [self.product], "ورزش", 3, make=lambda *a, **k: made)[0]
        self.assertNotIn("{", idea.idea + idea.hook)
        self.assertIn(self.product.name, idea.hook)

    def test_a_busy_model_parks_the_request_instead_of_an_empty_answer(self):
        """مدل در دسترس نیست ⇒ خطای «قابلِ صف»، نه فهرستِ خالی."""
        from apps.ai.research_llm import LLMUnavailable

        made = {"ai": {"ok": False, "parkable": True, "reason": "مشغول"}, "ideas": []}
        with self.assertRaises(LLMUnavailable):
            engine.news_ideas(self.store, [self.product], "ورزش", 3, make=lambda *a, **k: made)

    def test_an_unproved_claim_is_dropped(self):
        """«آبیاری دقیق را تضمین می‌کند» وقتی در دادهٔ کالا نیست رد می‌شود؛ اگر باشد نه."""
        self.assertTrue(engine.unproved("این برنامه نتیجه را تضمین می‌کند", self.product))
        self.product.description = "نتیجه با قراردادِ کتبی تضمین می‌شود"
        self.assertFalse(engine.unproved("این برنامه نتیجه را تضمین می‌کند", self.product))

    def test_an_english_idea_and_a_copied_example_are_refused(self):
        """ایدهٔ انگلیسی کنار می‌رود؛ جوابی که هیچ شناسهٔ واقعی ندارد دوباره پرسیده می‌شود."""
        row = {"trend_id": self.fit.pk, "product_id": self.product.pk, "kind": "VIDEO", "idea": "Create a short video showcasing a winter coat collection",
               "hook": "پوششِ شیک", "why": "The flood warning trend in the UK indicates winter"}
        with patch.object(engine, "field_of", return_value=""), patch("apps.ai.services.recorded_json_call", return_value=({"ideas": [row]}, None)):
            result = engine.suggest(self.store)
        self.assertEqual(result["ideas"], [])
        self.assertIn("ایده‌های محتوا", result["note"])
        self.assertFalse(engine._answers({"ideas": [{"trend_id": 1}]}, {self.fit.pk})[0])
        self.assertTrue(engine._answers({"ideas": []}, {self.fit.pk})[0])

    def test_the_model_window_grows_with_the_prompt(self):
        """پرامپتِ کوتاه پنجره را عوض نمی‌کند؛ بلند آن را پله‌ای باز می‌کند، تا سقف."""
        from services.ai.ollama import CTX_TOP, room_for

        self.assertEqual(room_for(6000, 8192, 4096), 8192)
        self.assertEqual(room_for(20000, 8192, 4096), 12288)
        self.assertEqual(room_for(90000, 8192, 4096), CTX_TOP)
        self.assertEqual(room_for(90000, 8192, 4096, cap=8192), 8192)


class TrendAPITests(TestCase):
    """مجموعهٔ آزمون‌های «Trend APITests» (پایه: TestCase)."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (ساختِ دادهٔ لازم پیش از اجرای هر متد)."""
        self.owner = User.objects.create_user("trend-api", password="x")
        self.store = Store.objects.create(owner=self.owner, name="فروشگاه ترند")
        self.product = Product.objects.create(
            store=self.store, name="کفش", price=1000,
        )
        self.client.force_login(self.owner)
        self.base = f"/api/v1/stores/{self.store.pk}/trends/"
        self.trend = Trend.objects.create(title="پاییز", seen_at=timezone.now())

    def _idea(self, **overrides):
        """ابزارِ کمکیِ آزمون: idea."""
        return TrendIdea.objects.create(
            store=self.store, trend=self.trend, product=self.product,
            idea="ویدیوی پاییزی", why="کفش پاییزی می‌فروشید", **overrides,
        )

    def test_the_page_says_which_sources_it_could_reach(self):
        """آزمون: the page says which sources it could reach."""
        body = self.client.get(self.base).json()
        self.assertTrue(body["sources"])
        self.assertIn("instagram", [s["key"] for s in body["sources"]])

    def test_stale_trends_are_not_shown(self):
        """آزمون: stale trends are not shown."""
        Trend.objects.update(seen_at=timezone.now() - timedelta(days=7))
        self.assertEqual(self.client.get(self.base).json()["trends"], [])

    def test_using_an_idea_starts_the_generation_itself(self):
        """§6.3: an idea that has to be retyped on another page is an idea most
        shops abandon."""
        idea = self._idea()
        with patch("apps.ai.views_trends.dispatch_job", return_value=None):
            response = self.client.post(f"{self.base}ideas/{idea.pk}/use/")
        self.assertEqual(response.status_code, 202)
        idea.refresh_from_db()
        self.assertEqual(idea.state, TrendIdea.State.USED)
        self.assertIsNotNone(idea.job_id)

    def test_an_idea_on_a_stale_trend_is_refused_not_warned_about(self):
        """The shop is about to spend GPU minutes on a moment that has passed."""
        idea = self._idea()
        Trend.objects.update(seen_at=timezone.now() - timedelta(days=7))
        response = self.client.post(f"{self.base}ideas/{idea.pk}/use/")
        self.assertEqual(response.status_code, 409)

    def test_an_idea_with_no_product_cannot_be_generated(self):
        """آزمون: an idea with no product cannot be generated. وضعیتِ مورد انتظار: 400."""
        idea = self._idea()
        idea.product = None
        idea.save()
        response = self.client.post(f"{self.base}ideas/{idea.pk}/use/")
        self.assertEqual(response.status_code, 400)

    def test_dismissing_an_idea_keeps_it_out_of_the_list(self):
        """آزمون: dismissing an idea keeps it out of the list."""
        idea = self._idea()
        self.client.post(f"{self.base}ideas/{idea.pk}/dismiss/")
        self.assertEqual(self.client.get(self.base).json()["ideas"], [])

    def test_a_stranger_sees_nothing(self):
        """آزمون: a stranger sees nothing. وضعیتِ مورد انتظار: 404."""
        stranger = User.objects.create_user("trend-stranger", password="x")
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(self.base).status_code, 404)

    def test_another_shops_idea_is_invisible(self):
        """آزمون: another shops idea is invisible. وضعیتِ مورد انتظار: 404."""
        other_owner = User.objects.create_user("trend-other", password="x")
        other = Store.objects.create(owner=other_owner, name="دیگری")
        foreign = TrendIdea.objects.create(
            store=other, trend=self.trend, idea="x", why="y",
        )
        response = self.client.post(f"{self.base}ideas/{foreign.pk}/use/")
        self.assertEqual(response.status_code, 404)

    def test_a_dead_trend_source_reports_a_service_error_not_a_crash(self):
        """آزمون: a dead trend source reports a service error not a crash. وضعیتِ مورد انتظار: 503."""
        with patch.object(engine, "refresh", side_effect=RuntimeError("down")):
            response = self.client.post(
                self.base, {"regions": ["IR"]}, content_type="application/json",
            )
        self.assertEqual(response.status_code, 503)
