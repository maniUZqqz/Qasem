"""دورِ دومِ آزمونِ چغر: پیش‌نویسِ بی‌هوش‌مصنوعیِ «حالتِ هوش مصنوعی» از ایدهٔ فارسیِ واقعی.

ایدهٔ واقعی: «معرفیِ چغر برای مربی‌های باشگاه؛ سه مزیت: …، …، و کتابخانهٔ بیش از ۱۳۰۰ حرکت. در پایان دعوت به ثبت‌نام.»
پیش‌تر: یک بندِ فهرست وسطِ «بیش از» بریده می‌شد، جملهٔ دستوریِ «در پایان دعوت به ثبت‌نام» روی صفحه می‌آمد و پیامِ خطا دوبار تکرار و ناتمام بود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: RulesDraftTests، ReasonTests، BrandDefaultsTests
# وابسته به: motion.ai، motion.services، motion.specs، services.ai.priority، services.ai.routing
from types import SimpleNamespace

from django.test import SimpleTestCase

from . import ai, services, specs

IDEA = ("معرفیِ چغر برای مربی‌های باشگاه؛ سه مزیت: پیش‌نویسِ برنامهٔ ورزشی و غذایی در کمتر از یک دقیقه، خروجیِ PDF برندشده، "
        "و کتابخانهٔ بیش از ۱۳۰۰ حرکت. در پایان دعوت به ثبت‌نام.")


class RulesDraftTests(SimpleTestCase):
    """گروهِ آزمون‌های «پیش‌نویسِ قواعد» — 6 آزمون."""
    def test_real_chagher_idea_becomes_title_list_and_cta(self):
        """آزمون: ایدهٔ واقعیِ چغر به عنوان، فهرست و CTA تبدیل می‌شود."""
        sc = ai.rules_scenes(IDEA)
        self.assertEqual([s["type"] for s in sc], ["title", "list", "cta"])
        self.assertEqual(sc[0]["title"], "معرفیِ چغر برای مربی‌های باشگاه")
        self.assertEqual(sc[1]["title"], "سه مزیت")
        self.assertEqual(sc[1]["items"], ["پیش‌نویسِ برنامهٔ ورزشی و غذایی در کمتر از یک دقیقه", "خروجیِ PDF برندشده", "کتابخانهٔ بیش از ۱۳۰۰ حرکت"])
        self.assertEqual((sc[2]["title"], sc[2]["button"]), ("همین حالا ثبت‌نام کنید", "ثبت‌نام"))
        specs.normalize_spec({"style": "flat-vector", "aspect": "9:16", "scenes": sc})          # معتبر است

    def test_no_item_ends_on_a_dangling_word_and_no_instruction_reaches_the_screen(self):
        """آزمون: هیچ آیتمی روی واژهٔ معلق تمام نمی‌شود و هیچ دستوری به صفحه نمی‌رسد."""
        for idea in (IDEA, "سه مزیت: " + "، ".join(["کتابخانهٔ بیش از ۱۳۰۰ حرکت با نامِ فارسی و گیف و عکس برای هر ورزشکار و مربی"] * 3)):
            for s in ai.rules_scenes(idea):
                for item in s.get("items", []):
                    self.assertFalse(item.split()[-1] in ("از", "و", "با", "برای", "بیش"), item)
                self.assertNotIn("در پایان", s.get("title", ""))
                self.assertNotIn("دعوت به", s.get("title", ""))

    def test_the_headline_never_repeats_the_button(self):
        """آزمون (موشنِ ۱۰۸ اباوان): پیش‌نویسِ یک جمله‌ای «شروع کنید» را هم تیتر می‌کرد هم دکمه؛ حالا تیترش نامِ کسب‌وکار است."""
        from types import SimpleNamespace

        class Down:
            def generate(self, *a, **k):
                raise ConnectionError("down")

        res = ai.script_from_idea(SimpleNamespace(pk=0, id=0, name="اباوان", description=""), "انتخابِ آبپاش برای زمینِ بزرگ", style="flat-vector", provider=Down())
        last = res["spec"]["scenes"][-1]
        self.assertEqual((res["source"], last["type"], last["title"], last["button"]), ("rules", "cta", "اباوان", "شروع کنید"))
        kept = {"scenes": [{"type": "cta", "title": "همین حالا ثبت‌نام کنید", "button": "ثبت‌نام"}]}
        self.assertEqual(ai.no_echo(kept, "چغر"), kept)

    def test_numbered_steps_without_commas_before_and(self):
        """آزمون: گام‌های شماره‌دار بدونِ ویرگول قبل از «و»."""
        sc = ai.rules_scenes("چهار قدم تا اولین برنامه: ثبت‌نام، خریدِ توکن، واردکردنِ اطلاعاتِ مجموعه و تولیدِ برنامه.")
        self.assertEqual(sc[0]["title"], "چهار قدم تا اولین برنامه")
        self.assertEqual(sc[1]["items"], ["ثبت‌نام", "خریدِ توکن", "واردکردنِ اطلاعاتِ مجموعه", "تولیدِ برنامه"])

    def test_compound_with_and_is_not_split(self):
        """آزمون: ترکیبِ دارای «و» شکسته نمی‌شود."""
        sc = ai.rules_scenes("سه مزیت: برنامهٔ ورزشی و غذایی، خروجیِ PDF، کتابخانهٔ حرکت‌ها")
        lst = next(x for x in sc if x["type"] == "list")
        self.assertEqual(lst["items"][0], "برنامهٔ ورزشی و غذایی")

    def test_english_idea(self):
        """آزمون: ایدهٔ انگلیسی."""
        sc = ai.rules_scenes("Intro to the app; three benefits: fast plans, branded PDF, and a big move library. At the end invite to sign up.", "en")
        self.assertEqual(sc[1]["items"], ["fast plans", "branded PDF", "a big move library"])
        self.assertEqual(sc[2]["button"], "Sign up")

    def test_site_address_phone_and_directives(self):
        """نشانیِ سایت وسطِ جمله شکسته نمی‌شود، شماره روی دکمه می‌نشیند و دستورِ «ننویس» روی صفحه نمی‌آید."""
        sc = ai.rules_scenes("معرفیِ آبپاش گیربکسی برای کشاورز: مستقیم از تولیدکننده، جدولِ سایز و کدِ هر کالا در abaone.net، استعلام قیمت 09199122517")
        self.assertEqual([x["type"] for x in sc], ["title", "list", "cta"])
        self.assertEqual(sc[0]["title"], "معرفیِ آبپاش گیربکسی برای کشاورز")
        self.assertEqual(sc[1]["items"], ["مستقیم از تولیدکننده", "جدولِ سایز و کدِ هر کالا در abaone.net"])
        self.assertEqual(sc[2]["button"], "استعلامِ قیمت: 09199122517")
        sc = ai.rules_scenes("قالبِ خبریِ باشگاه با تیترِ بزرگ؛ خبرِ ساختگی ننویس")
        self.assertNotIn("ننویس", str(sc))
        sc = ai.rules_scenes("سه عادتِ کوچک برای تمرینِ پیوسته؛ آخرش دعوت به ثبت‌نامِ رایگان در panel.chagher.ir")
        self.assertEqual(sc[-1]["button"], "ثبت‌نام: panel.chagher.ir")
        self.assertNotIn("آخرش", str(sc))

    def test_plain_one_liner_still_works(self):
        """آزمون: یک‌خطیِ ساده هنوز کار می‌کند."""
        sc = ai.rules_scenes("یک ویدیوی کوتاه از چغر")
        self.assertEqual([s["type"] for s in sc], ["title", "cta"])


class ReasonTests(SimpleTestCase):
    """گروهِ آزمون‌های «دلیل» — 1 آزمون."""
    def test_unavailable_message_is_short_and_not_repeated(self):
        """آزمون: پیامِ ناموجود کوتاه است و تکرار نمی‌شود."""
        from services.ai.priority import Failure
        from services.ai.routing import AllProvidersFailed

        exc = AllProvidersFailed(
            "هیچ‌کدام از دو مسیرِ هوش مصنوعی جواب ندادند — لوکال: سرورِ پردازش خاموش است.؛ متیس: سیاستِ داده‌ی این فروشگاه اجازه‌ی فرستادنِ این داده به "
            "سرویسِ بیرونی (متیس) را نمی‌دهد. (کلیدِ پیش‌فرض .env) " * 2,
            failures={"local": Failure("offline", "سرورِ پردازش خاموش است.", provider="local"),
                      "metis": Failure("policy", "سیاستِ داده‌ی این فروشگاه اجازه‌ی فرستادنِ این داده را نمی‌دهد.", provider="metis")})

        class Store:
            """کلاسِ «فروشگاه»."""
            name, description = "چغر", ""

        class Prov:
            """کلاسِ «prov»؛ متدهای عمومی: generate."""
            def generate(self, *a, **k):
                """تأمین‌کنندهٔ ساختگی: خطا می‌اندازد.
                ورودی: *a، **k.
                """
                raise exc

        out = ai.script_from_idea(Store(), IDEA, style="flat-vector", provider=Prov(), brand={})
        self.assertEqual(out["source"], "rules")
        self.assertLess(len(out["message"]), 330, out["message"])
        self.assertNotIn("متیس", out["message"])                 # نامِ سرویس و کلید به صاحبِ فروشگاه نمی‌آید (services.ai.away)
        self.assertNotIn("(کلیدِ پیش", out["message"])
        self.assertEqual([s["type"] for s in out["spec"]["scenes"]], ["title", "list", "cta"])


class BrandDefaultsTests(SimpleTestCase):
    """گروهِ آزمون‌های «پیش‌فرض‌های برند» — 2 آزمون."""
    STORE = SimpleNamespace(name="چغر", colors={"primary": "#126F85", "secondary": "#163F75", "soft": "#DBE6FF"}, logo=None)

    def test_missing_brand_takes_the_shops_colours_and_name(self):
        """آزمون: برندِ ناموجود رنگ و نامِ فروشگاه را می‌گیرد."""
        b = services.brand_with_defaults(self.STORE, {"use_brand_colors": True, "show_logo": True, "colors": []})
        self.assertEqual(b["colors"], ["#126F85", "#163F75", "#DBE6FF"])
        self.assertEqual(b["name"], "چغر")
        self.assertNotIn("logo", b)                       # فروشگاهِ بی‌لوگو: چیزی ساخته نمی‌شود

    def test_explicit_choices_stay(self):
        """آزمون: انتخاب‌های صریح می‌مانند."""
        mine = services.brand_with_defaults(self.STORE, {"colors": ["#112233"], "name": "نام من"})
        self.assertEqual((mine["colors"], mine["name"]), (["#112233"], "نام من"))
        off = services.brand_with_defaults(self.STORE, {"use_brand_colors": False, "colors": []})
        self.assertEqual(off["colors"], [])
        self.assertEqual(services.brand_with_defaults(self.STORE, None)["name"], "چغر")


class PromiseTests(SimpleTestCase):
    """موشنِ هوشمند به قولِ ایده عمل می‌کند و شماره و نشانی را گم نمی‌کند (۱۴۰۵/۱۰/۰۵)."""

    IDEA = "توسعهٔ فردی: سه عادتِ کوچک که تمرین را پیوسته نگه می‌دارد؛ ثبت‌نام در panel.chagher.ir"

    def test_missing_items_are_noticed(self):
        from apps.motion import ai

        poor = [{"type": "title", "title": "سه عادت"}, {"type": "kinetic_title", "text": "چغر"}, {"type": "cta", "title": "شروع"}]
        self.assertIn("3", ai.missing_points(poor, self.IDEA))
        good = [{"type": "title", "title": "سه عادت"}, {"type": "checklist", "items": ["الف", "ب", "ج"]}, {"type": "cta", "title": "شروع"}]
        self.assertEqual(ai.missing_points(good, self.IDEA), "")
        self.assertEqual(ai.missing_points(poor, "معرفیِ چغر"), "")

    def test_points_come_first_and_reach_the_screen(self):
        """نکته‌هایی که مدل نوشته جای سه کارتِ تعریف از برند می‌نشیند؛ طرحی که خودش آن‌ها را دارد دست نمی‌خورد (موشنِ ۹۲ چغر)."""
        from apps.motion import ai

        points = ["هر روز ساعتِ ثابتی را برای تمرین نگه دارید", "• شبِ قبل لباسِ تمرین را کنارِ در بگذارید", "۳. بعدِ هر تمرین وزنه‌ها را یادداشت کنید"]
        praise = [{"type": "title", "title": "سه عادتِ کوچک"}, {"type": "kinetic_title", "text": "تمرینِ پیوسته"},
                  {"type": "feature_cards", "title": "چغر چگونه کمک می‌کند؟", "cards": [{"title": "برنامه"}, {"title": "همکاری"}, {"title": "صرفه‌جویی"}]},
                  {"type": "cta", "title": "شروع"}]
        out = ai.place_points(praise, points, self.IDEA)
        self.assertEqual([s["type"] for s in out], ["title", "kinetic_title", "checklist", "cta"])
        self.assertEqual(out[2]["title"], "سه عادتِ کوچک")
        self.assertEqual(out[2]["items"][1], "شبِ قبل لباسِ تمرین را کنارِ در بگذارید")
        self.assertEqual(out[2]["items"][2], "بعدِ هر تمرین وزنه‌ها را یادداشت کنید")
        self.assertEqual(ai.place_points(out, points, self.IDEA), out)
        self.assertEqual([s["type"] for s in ai.place_points([praise[0], praise[3]], points, self.IDEA)], ["title", "checklist", "cta"])
        self.assertEqual(ai.place_points(praise, ["کم"], self.IDEA), praise)
        self.assertEqual(ai.place_points(praise, points, "معرفیِ چغر"), praise)

    def test_the_schema_asks_for_the_points_before_the_scenes(self):
        """کلیدِ points اولِ شِماست و فقط وقتی ایده وعده داده می‌آید."""
        from apps.motion import ai, promptkit

        schema = promptkit.json_schema(["checklist"])
        self.assertEqual(list(ai.with_points_key(schema, self.IDEA)["properties"])[0], "points")
        self.assertEqual(ai.with_points_key(schema, self.IDEA)["properties"]["points"]["minItems"], 3)
        self.assertNotIn("points", schema["properties"])
        self.assertIs(ai.with_points_key(schema, "معرفیِ چغر"), schema)
        self.assertIn("benefit of the product", ai.points_rule("آبپاش: سه مزیتِ واقعی"))
        one = "توسعهٔ فردی: یک عادتِ کوچکِ هرروزه که تمرین را پیوسته نگه می‌دارد"
        self.assertEqual((ai.wanted_points(one), ai.wanted_points("معرفیِ چغر"), ai.wanted_points("یک کارت برای هدیه")), (3, 0, 0))
        self.assertIn("NAMES that one thing", ai.points_rule(one))
        self.assertEqual(ai.with_points_key({"properties": {}, "required": []}, one)["required"], ["points"])
        vague = [{"type": "title", "title": "یک عادت"}, {"type": "checklist", "title": "چطور؟", "items": ["تعیین زمان", "فقط ۵ دقیقه", "هر روز"]}, {"type": "cta", "title": "شروع کنید"}]
        said = ["هر شب پیش از خواب پنج دقیقه حرکاتِ کششی انجام دهید", "لباسِ تمرین را از شبِ قبل کنارِ تخت بگذارید", "اگر یک روز جا افتاد فردا همان پنج دقیقه را انجام دهید"]
        fixed = ai.place_points(vague, said, one)
        self.assertEqual((fixed[1]["items"], fixed[1]["title"]), (said, "یک عادتِ کوچکِ هرروزه"))

    def test_the_viewer_always_learns_where_to_go(self):
        """بی شماره و نشانی در ایده، سایتِ ثبت‌شدهٔ فروشگاه می‌آید؛ اگر شماره‌ای روی صفحه هست چیزی اضافه نمی‌شود."""
        from types import SimpleNamespace

        from apps.motion import ai

        shop = SimpleNamespace(social_links={"website": "https://chagher.ir/"})
        out = ai.store_address([{"type": "title", "title": "خبر"}, {"type": "cta", "title": "شروع", "note": "برنامهٔ اختصاصی"}], shop)
        self.assertEqual(out[-1]["note"], "برنامهٔ اختصاصی | chagher.ir")
        self.assertEqual(ai.store_address(out, shop)[-1]["note"], "برنامهٔ اختصاصی | chagher.ir")
        self.assertNotIn("note", ai.store_address([{"type": "cta", "title": "09199122517"}], shop)[0])
        self.assertNotIn("note", ai.store_address([{"type": "cta", "title": "شروع"}], SimpleNamespace(social_links={}))[0])

    def test_no_currency_after_a_word(self):
        """«استعلام» یکا نمی‌گیرد؛ قیمتِ عددی می‌گیرد."""
        from apps.motion import ai

        base = {"style": "swiss-grid", "aspect": "9:16", "lang": "fa", "fps": 30, "brand": {}}
        for price, unit in (("استعلام", ""), ("۱۲۰٬۰۰۰", "تومان")):
            spec = ai.polish({**base, "scenes": [{"type": "price_card", "duration": 5, "name": "آبپاش", "price": price, "unit": "تومان"}]})
            self.assertEqual(spec["scenes"][0].get("unit") or "", unit)

    def test_address_goes_to_the_last_scene(self):
        from apps.motion import ai

        scenes = ai.keep_contacts([{"type": "title", "title": "سه عادت"}, {"type": "cta", "title": "شروع"}], self.IDEA)
        self.assertEqual(scenes[-1]["note"], "panel.chagher.ir")
        again = ai.keep_contacts(scenes, self.IDEA)
        self.assertEqual(again[-1]["note"], "panel.chagher.ir")


class NewsMotionTests(SimpleTestCase):
    """«خبرِ ورزشیِ روز»: خبرِ واقعی به مدل می‌رسد و نامِ منبع روی صحنهٔ اول می‌آید."""

    ROWS = [{"title": "کشتی‌گیرِ ایرانی شکست‌ناپذیرترینِ سال شد", "summary": "", "publisher": "مهر", "published": "2026-12-26T16:15:24+00:00", "url": "https://x"},
            {"title": "آغازِ لیگِ دستهٔ اولِ والیبال", "summary": "", "publisher": "ایسنا", "published": "2026-12-26T16:15:24+00:00", "url": "https://y"}]

    def test_the_source_of_the_item_that_was_used_is_shown(self):
        """منبعِ همان خبری می‌آید که مدل نوشته، نه اولی."""
        from apps.motion import ai

        out = ai.credit_news([{"type": "title", "title": "لیگِ دستهٔ اولِ والیبال آغاز شد"}, {"type": "cta", "title": "ثبت‌نام"}], self.ROWS)
        self.assertEqual(out[0]["kicker"], "منبع: ایسنا، ۵ دی")

    def test_no_source_is_guessed_when_no_item_was_used(self):
        """متنی که به هیچ خبری ربط ندارد منبع نمی‌گیرد."""
        from apps.motion import ai

        scenes = [{"type": "title", "title": "سه عادتِ کوچک"}]
        self.assertEqual(ai.credit_news(scenes, self.ROWS), scenes)

    def test_an_ordinary_idea_does_not_touch_the_network(self):
        """ایدهٔ عادی دنبالِ خبر نمی‌رود."""
        from unittest.mock import patch

        from apps.motion import ai

        with patch("services.research.news.latest", side_effect=AssertionError("no")):
            self.assertEqual(ai.news_for(None, "سه عادتِ تمرین؛ خبرِ ساختگی ننویس"), [])
