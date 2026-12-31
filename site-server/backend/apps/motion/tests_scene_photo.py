"""آزمونِ «عکسِ آغازِ موشن» و «نشانِ درست کنارِ نوشته» (`apps.motion.scene_photo`، `apps.motion.icon_words`)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from . import ai, icon_words, scene_photo, sense

TITLE = {"type": "title", "duration": 4, "kicker": "چغر", "title": "توسعهٔ فردی و بدن‌سازی", "subtitle": "سه عادتِ کوچک برای تمرینِ پیوسته"}
CTA = {"type": "cta", "duration": 4, "title": "همین امروز شروع کنید!", "button": "ثبت‌نامِ رایگان"}
GYM = "A quiet modern gym at sunrise, warm light through tall windows, a barbell resting on a black rubber floor"
STORE = SimpleNamespace(pk=34, name="چغر")


class PictureTests(SimpleTestCase):
    """جملهٔ مدل، جای عکس در طرح و رفتار هنگامِ مشکل."""

    def test_the_opening_title_becomes_a_full_picture_with_its_words(self):
        out = scene_photo.with_scene_picture([TITLE, CTA], STORE, GYM, build=lambda *a, **k: "photo:9")
        self.assertEqual([s["type"] for s in out], ["image_hero", "cta"])
        self.assertEqual(out[0]["image"], "photo:9")
        self.assertEqual(out[0]["caption"], "توسعهٔ فردی و بدن‌سازی: سه عادتِ کوچک برای تمرینِ پیوسته")
        self.assertEqual(out[0]["kicker"], "چغر")
        self.assertEqual(TITLE["type"], "title")          # ورودی دست نخورده

    def test_a_plan_that_opens_with_something_else_gets_a_new_first_scene(self):
        scenes = [{"type": "steps", "title": "سه قدم تا عادت", "steps": []}, CTA]
        out = scene_photo.place(scenes, "photo:9")
        self.assertEqual([s["type"] for s in out], ["image_hero", "steps", "cta"])
        self.assertEqual(out[0]["caption"], "سه قدم تا عادت")

    def test_a_real_picture_is_never_replaced_and_failures_leave_the_plan(self):
        real = [{"type": "product", "name": "آبپاش", "image": "pimg:80"}]
        self.assertIs(scene_photo.with_scene_picture(real, STORE, GYM, build=lambda *a, **k: "photo:9"), real)
        plan = [TITLE, CTA]
        self.assertIs(scene_photo.with_scene_picture(plan, STORE, GYM, build=lambda *a, **k: ""), plan)
        self.assertIs(scene_photo.with_scene_picture(plan, STORE, "باشگاه", build=lambda *a, **k: "photo:9"), plan)

    def test_news_never_shows_people_or_flags_and_says_the_picture_is_decorative(self):
        self.assertEqual(scene_photo.clean("A football player celebrating a goal in front of the crowd at night", news=True), scene_photo.NEWS_FALLBACK)
        empty = "A worn leather football resting on wet green grass inside an empty stadium at night"
        self.assertEqual(scene_photo.clean(empty, news=True), empty)
        first = {**TITLE, "kicker": "منبع: ایسنا، ۵ دی"}
        out = scene_photo.with_scene_picture([first, CTA], STORE, empty, news=True, build=lambda *a, **k: "photo:9")
        self.assertEqual(out[0]["kicker"], f"منبع: ایسنا، ۵ دی · {scene_photo.DECOR_NOTE}")
        self.assertIn("empty of people", scene_photo.prompt(empty, news=True))

    def test_the_prompt_keeps_room_for_the_words_and_has_no_letters(self):
        text = scene_photo.prompt(GYM)
        for part in ("lower third", "no text", "no logos", "empty of people"):
            self.assertIn(part, text)
        self.assertNotIn("empty of people", scene_photo.prompt("A woman in sportswear stretching beside a window in soft morning light"))

    def test_waiting_ends_with_the_picture_or_cancels_a_job_that_is_too_late(self):
        from apps.thumbs import aibg

        states = iter([{"state": "QUEUED"}, {"state": "RUNNING"}, {"state": "READY", "asset": {"id": 77}}])
        with mock.patch.object(aibg, "availability", return_value={"online": True}), mock.patch.object(aibg, "request", return_value={"job": "u1"}) as req, \
                mock.patch.object(aibg, "status", side_effect=lambda *a: next(states)):
            self.assertEqual(scene_photo.make(STORE, GYM, "9:16", sleep=lambda s: None), "photo:77")
        self.assertEqual(req.call_args.kwargs["fmt"], "story")
        with mock.patch.object(aibg, "availability", return_value={"online": True}), mock.patch.object(aibg, "request", return_value={"job": "u2"}), \
                mock.patch.object(aibg, "status", return_value={"state": "QUEUED"}), mock.patch.object(aibg, "cancel") as stop:
            self.assertEqual(scene_photo.make(STORE, GYM, "9:16", wait_s=10, sleep=lambda s: None), "")
        stop.assert_called_once_with(STORE, "u2")
        with mock.patch.object(aibg, "availability", return_value={"online": False}), mock.patch.object(aibg, "request") as req:
            self.assertEqual(scene_photo.make(STORE, GYM, "9:16"), "")
        req.assert_not_called()

    def test_goods_with_a_photo_keep_it_and_goods_without_one_are_never_drawn(self):
        with mock.patch("apps.motion.product_shot.main_image_ref", return_value="pimg:80"):
            self.assertFalse(scene_photo.is_wanted(STORE, SimpleNamespace(name="آبپاش")))
        self.assertTrue(scene_photo.is_wanted(STORE, None))
        self.assertFalse(scene_photo.is_wanted(None, None))
        with mock.patch("apps.shoot.plan.is_service", return_value=False):
            self.assertIn("never the product itself", scene_photo.rule(SimpleNamespace(name="اتصال"), False))
        with mock.patch("apps.shoot.plan.is_service", return_value=True):
            self.assertNotIn("never the product itself", scene_photo.rule(SimpleNamespace(name="دوره"), False))
        schema = scene_photo.with_key({"type": "object", "properties": {"scenes": {}}, "required": ["scenes"]})
        self.assertEqual((list(schema["properties"])[0], schema["required"]), ("picture", ["picture", "scenes"]))


class IconTests(SimpleTestCase):
    """نشانِ هر خانه از روی عنوانش."""

    def test_the_icon_follows_the_words_and_is_not_repeated(self):
        scene = {"type": "feature_cards", "cards": [
            {"icon": "clock", "title": "صرفه‌جویی در وقت"}, {"icon": "scale", "title": "بدن‌سازی"}, {"icon": "star", "title": "تمرینِ منظم"},
            {"icon": "rocket", "title": "چیزی که نمی‌شناسیم"}]}
        icons = [c["icon"] for c in icon_words.fix(scene)["cards"]]
        self.assertEqual(icons, ["clock", "dumbbell", "activity", "rocket"])
        self.assertEqual(scene["cards"][1]["icon"], "scale")          # ورودی دست نخورده

    def test_words_of_the_irrigation_trade(self):
        for text, icon in (("آبیاریِ یکنواخت", "droplet"), ("نصبِ آسان", "settings"), ("ضمانتِ کیفیت", "shield-check"), ("ارسال به همهٔ کشور", "truck"), ("توسعهٔ فردی", "brain")):
            self.assertEqual(icon_words.icon_for(text)[:1], (icon,), text)
        self.assertEqual(icon_words.icon_for("رنگِ تازه"), ())

    def test_polish_applies_it(self):
        spec = {"style": "swiss-grid", "aspect": "9:16", "lang": "fa", "scenes": [
            {"type": "icon_grid", "duration": 6, "title": "امکانات", "items": [{"icon": "scale", "label": "بدن‌سازی"}, {"icon": "star", "label": "تغذیه"}]}]}
        items = ai.polish(ai.specs.normalize_spec(spec))["scenes"][0]["items"]
        self.assertEqual([i["icon"] for i in items], ["dumbbell", "salad"])


class SenseTests(SimpleTestCase):
    """کسرِ اینچ، دکمهٔ دعوت و خبرِ اول (`apps.motion.sense`)."""

    def test_mixed_inches_are_written_as_decimals(self):
        for given, wanted in (("سایز: ۱ ۱/۲ اینچ", "سایز: ۱٫۵ اینچ"), ("ورودی 2 1/2 اینچ", "ورودی ۲٫۵ اینچ"), ("۱ ۱/۴ تا ۳ اینچ", "۱٫۲۵ تا ۳ اینچ"),
                              ("سایز: ۳/۴ اینچ", "سایز: ۳/۴ اینچ"), ("دورِ ۲ ۱/۴ نهایی", "دورِ ۲ ۱/۴ نهایی")):
            self.assertEqual(sense.inch_decimals(given), wanted)
        scene = {"type": "product", "name": "آبپاش", "image": "pimg:69", "features": ["سایز: ۱ ۱/۲ اینچ"]}
        self.assertEqual(sense.walk(scene, sense.inch_decimals)["features"], ["سایز: ۱٫۵ اینچ"])

    def test_the_button_says_what_to_do(self):
        out = sense.cta_button({"type": "cta", "title": "برنامه‌ریزی کنید", "button": "با چغر", "note": "chagher.ir"})
        self.assertEqual((out["title"], out["button"]), ("با چغر برنامه‌ریزی کنید", "شروع کنید"))
        self.assertEqual(sense.cta_button({"type": "cta", "title": "اباوان", "button": "کیفیت", "note": "09120000000"})["button"], "تماس بگیرید")
        for button in ("ثبت‌نامِ رایگان", "تماس بگیرید", "همین حالا ببینید", "panel.chagher.ir", "استعلامِ قیمت", ""):
            scene = {"type": "cta", "title": "چغر", "button": button}
            self.assertIs(sense.cta_button(scene), scene, button)

    def test_an_empty_or_repeated_slide_is_dropped(self):
        head = {"type": "title", "title": "نخستین طلای والیبال ایران در جهان", "duration": 4.5}
        cards = {"type": "feature_cards", "title": "رکوردها", "cards": [{"title": "قهرمانی", "text": "تیم زیر ۱۷ سال پسر ایران"},
                                                                      {"title": "تیم رویایی", "text": "سه بازیکن ایرانی انتخاب شدند"}]}
        bare = {"type": "title", "title": "آمار و ارقام", "duration": 3.5}
        same = {"type": "checklist", "title": "نکات مهم", "items": ["تیم زیر ۱۷ سال ایران قهرمان شد", "سه بازیکن ایرانی در تیم رویایی انتخاب شدند"]}
        fresh = {"type": "checklist", "title": "بعدش چه؟", "items": ["مسابقهٔ بعدی مهرِ سالِ آینده است", "ثبت‌نامِ اردوی تازه از فردا باز می‌شود"]}
        self.assertEqual(sense.no_repeats([head, bare, cards, same, fresh, CTA]), [head, cards, fresh, CTA])
        self.assertEqual(sense.no_repeats([head, bare, CTA]), [head, bare, CTA])                       # فیلم زیرِ سه صحنه نمی‌رود
        told = {**bare, "subtitle": "فدراسیونِ جهانی گزارش داد"}
        self.assertEqual(sense.no_repeats([head, told, cards, CTA]), [head, told, cards, CTA])
        name, said = {"type": "kinetic_title", "duration": 3, "text": "مربیِ فعال"}, {"type": "kinetic_title", "duration": 3, "text": "وزنه‌ات را بنویس"}
        self.assertEqual(sense.no_repeats([head, cards, name, said, CTA]), [head, cards, said, CTA])           # نامِ یک چیز حرف نیست؛ جمله می‌ماند

    def test_one_story_and_the_rest_with_their_own_sources(self):
        """زیرِ خبرِ هاکی، کشتی و پاراگلایدر آمده بود با یک منبع؛ خبرهای دیگر صحنه و منبعِ خودشان را دارند."""
        rows = [{"title": "لیگ برتر هاکی روی یخ زنان؛ قهرمانی استقلال در نخستین حضور", "publisher": "ایرنا", "published": "",
                 "summary": "تیم استقلال با شکست حریف در فینال جام را بالای سر برد. رقابت‌ها در تهران بود."},
                {"title": "امیرحسین زارع برترین آزادکار جهان شد", "publisher": "ایسنا", "published": "", "summary": ""},
                {"title": "برترین‌های پاراگلایدینگ قهرمانی ایران معرفی شدند", "publisher": "مهر", "published": "", "summary": ""}]
        head = {"type": "title", "duration": 4.5, "title": rows[0]["title"], "kicker": "منبع: ایرنا"}
        mixed = {"type": "feature_cards", "duration": 7.0, "title": "برترین‌ها", "cards": [{"title": "امیرحسین زارع", "text": "برترین آزادکار جهان شد."},
                                                                                       {"title": "پاراگلایدینگ", "text": "معرفی برترین‌های پاراگلایدینگ قهرمانی ایران."}]}
        out = sense.other_news([head, mixed, CTA], rows)
        self.assertEqual([s["type"] for s in out], ["title", "kinetic_title", "feature_cards", "cta"])
        self.assertIn("فینال", out[1]["text"])
        self.assertEqual((out[2]["title"], [c["title"] for c in out[2]["cards"]]), ("خبرهای دیگرِ امروز", ["ایسنا", "مهر"]))
        same = {"type": "feature_cards", "title": "جزئیات", "cards": [{"title": "فینال", "text": "تیم استقلال حریف را شکست داد"}, {"title": "مکان", "text": "رقابت‌ها در تهران بود"}]}
        self.assertIn(same, sense.other_news([head, same, CTA], rows))
        self.assertEqual(sense.other_news([head, mixed], []), [head, mixed])
        from apps.motion import ai
        told = {**same, "cards": same["cards"] + [{"title": "منبع", "text": "خبر از ایرنا منتشر شد."}]}
        self.assertEqual(len(sense.news_only([head, told, CTA], rows, ai._instructs)[1]["cards"]), 2)

    def test_the_promised_number_is_the_number_of_rows(self):
        """موشنِ «سه اشتباهِ رایج» اباوان فقط دو ردیف داشت؛ عددِ عنوان با ردیف‌ها یکی می‌شود و عددِ درست دست نمی‌خورد."""
        rows = {"type": "checklist", "title": "کارِ درست این است", "items": ["فشارِ آب را اندازه بگیرید", "فیلتر را تمیز کنید"]}
        head = {"type": "title", "title": "سه اشتباهِ رایج", "subtitle": "در آبیاریِ گلخانه"}
        self.assertEqual(sense.count_fits([head, rows, CTA])[0]["title"], "دو اشتباهِ رایج")
        full = {**rows, "items": rows["items"] + ["آب را صبح بدهید"]}
        self.assertEqual(sense.count_fits([head, full, CTA])[0]["title"], "سه اشتباهِ رایج")
        self.assertEqual(sense.count_fits([head, CTA]), [head, CTA])
        self.assertEqual(sense.count_fits([{"type": "title", "title": "هر سه روز یک بار"}, rows])[0]["title"], "هر سه روز یک بار")

    def test_news_opens_with_the_headline_of_the_source(self):
        rows = [{"title": "زارع، شکست‌ناپذیرترین کشتی‌گیر جهان شد", "publisher": "ورزش سه", "published": ""}, {"title": "قرعهٔ لیگِ والیبال مشخص شد", "publisher": "ایسنا", "published": ""}]
        scenes = [{"type": "title", "duration": 5, "kicker": "منبع: ورزش سه، ۵ دی", "title": "اخبار ورزشی امروز", "subtitle": "تمرینات بدن‌سازی و نکات مهم"},
                  {"type": "kinetic_title", "duration": 5, "text": "زارع: شکست‌ناپذیرترین کشتی‌گیر جهان"}, {"type": "list", "title": "نکاتِ تمرینی", "items": ["گرم کنید"]}, CTA]
        out = sense.news_first(scenes, rows)
        self.assertEqual([s["type"] for s in out], ["title", "list", "cta"])
        self.assertIn("شکست‌ناپذیرترین کشتی‌گیر جهان شد", out[0]["title"])
        self.assertEqual(out[0]["kicker"], "منبع: ورزش سه، ۵ دی")
        self.assertIs(sense.news_first(scenes, []), scenes)
        asked = [{"title": "پاز به کدام غول اروپا می‌رود؟/ وسواس اروپایی روی گران‌ترین بازیکن سری آ", "summary": "ارزش او ۱۰۰ میلیون یورو است"}]
        said = [{"type": "title", "title": "پاز به غول اروپا می‌رود", "subtitle": "ارزش نیکو پاز به ۱۰۰ میلیون یورو رسید"}, CTA]
        self.assertEqual(sense.news_first(said, asked)[0]["title"], "وسواس اروپایی روی گران‌ترین بازیکن سری آ")           # پرسش خبرِ قطعی نشد
        from apps.motion import ai
        fact, tip = {"title": "ارزشِ پاز", "text": "۱۰۰ میلیون یورو"}, "پیش از تمرین ده دقیقه گرم کنید"
        film = [said[0], {"type": "feature_cards", "cards": [fact, {"title": "سری آ", "text": "وسواس اروپایی"}]}, {"type": "checklist", "items": ["ارزیابی ریسک", "شناسایی فرصت‌ها", tip]}, CTA]
        self.assertEqual(sense.news_only(film, asked, ai._instructs), [film[0], film[1], CTA])                                # پُرکننده رفت
        self.assertIs(sense.news_only(film[:1] + film[2:], asked, ai._instructs)[1], film[2])                                  # فیلم زیرِ سه صحنه نمی‌رود
        other = [{"type": "title", "title": "تمرین در خانه"}, CTA]
        self.assertIs(sense.news_first(other, rows), other)
