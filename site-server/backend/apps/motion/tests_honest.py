"""آزمونِ «حرفِ راست در موشن» (`apps.motion.honest`)."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.motion import honest
from apps.products.models import Product, ProductAttribute
from apps.stores.models import Store


class HonestTests(TestCase):
    """ادعای بی‌پشتوانه و سایزِ ناخوانا روی فیلم نمی‌آید."""

    def setUp(self):
        user = get_user_model().objects.create_user("ho", "ho@example.com", "x")
        self.store = Store.objects.create(owner=user, name="اباوان", slug="ho-shop")
        self.valve = Product.objects.create(store=self.store, name="شیر انشعاب لی فلت", price=0, slug="h1", short_description="برای نوارِ تیپ، ۵۱ سایز")
        ProductAttribute.objects.create(product=self.valve, key="سر اول", value="12، 1/2، 3/4، 16، 20")
        ProductAttribute.objects.create(product=self.valve, key="جنس", value="پلی‌پروپیلن")
        self.facts = ["جنس: پلی‌پروپیلن", "مدل: BBL و RB"]

    def run_clean(self, scenes, idea="معرفیِ شیر انشعاب"):
        return honest.clean(scenes, honest.known_text(self.store, self.valve, idea), product=self.valve, facts=self.facts)

    def test_invented_cards_become_real_facts(self):
        """موشنِ ۹۹: «جنسِ باکیفیت» و «نصبِ آسان و اتصالِ محکم» می‌رود و مشخصهٔ واقعی می‌آید."""
        out = self.run_clean([{"type": "title", "title": "شیر انشعاب", "subtitle": "راهی مطمئن برای آبیاری"},
                              {"type": "feature_cards", "title": "چرا این شیر؟", "cards": [
                                  {"title": "تنوع سایز", "text": "۵۱ سایز"}, {"title": "جنس باکیفیت", "text": "پلی‌پروپیلن"},
                                  {"icon": "handshake", "title": "ساده", "text": "نصب آسان و اتصال محکم"}]},
                              {"type": "cta", "title": "برای سفارش", "button": "تماس با ما"}])
        self.assertNotIn("subtitle", out[0])
        self.assertEqual([c["title"] for c in out[1]["cards"]], ["تنوع سایز", "جنس", "مدل"])
        self.assertEqual(out[2]["button"], "تماس با ما")

    def test_unreadable_sizes_and_codes_go(self):
        """سایزِ دو یکایی و کدِ کالا فهرست نمی‌شود؛ فهرستی که چیزی از آن نماند صحنه‌اش هم می‌رود."""
        out = self.run_clean([{"type": "title", "title": "شیر"}, {"type": "product", "name": "شیر", "features": ["سر اول: ۱۲ تا ۲۰", "کد: 097411196401-1612"]},
                              {"type": "checklist", "title": "مشخصات", "items": ["سر اول: 12 تا 20", "جنس: پلی‌پروپیلن"]}, {"type": "cta", "title": "تماس"}])
        self.assertEqual([s["type"] for s in out], ["title", "product", "cta"])
        self.assertEqual(out[1]["features"], self.facts)

    def test_words_of_the_user_are_free(self):
        """ادعایی که خودِ کاربر در ایده نوشته می‌ماند."""
        scene = {"type": "checklist", "items": ["ارسال رایگان", "جنس: پلی‌پروپیلن"]}
        rest = [{"type": "title", "title": "شیر"}, {"type": "cta", "title": "تماس"}]
        self.assertEqual(self.run_clean([scene, *rest], "ارسال رایگان تا جمعه")[0]["items"], scene["items"])
        self.assertNotIn("ارسال رایگان", self.run_clean([scene, *rest])[0].get("items", []))

    def test_nothing_left_keeps_the_plan(self):
        """اگر همه چیز حذف شود، طرحِ خالی ساخته نمی‌شود."""
        scenes = [{"type": "kinetic_title", "text": "بهترین کیفیت"}, {"type": "kinetic_title", "text": "نصب آسان"}]
        self.assertEqual(self.run_clean(scenes), scenes)

    def test_a_plan_without_a_body_is_written_again(self):
        """موشنِ ۹۷: «یک عادتِ کوچک» را وعده داد و هیچ‌جا نگفت کدام عادت؛ بارِ دوم با توضیحِ کمبود پرسیده می‌شود."""
        from types import SimpleNamespace as N
        from unittest import mock

        from apps.motion import ai

        ends = [{"type": "title", "title": "یک عادتِ کوچکِ هرروزه"}, {"type": "cta", "title": "همین حالا شروع کنید", "button": "شروع"}]
        body = [{"type": "kinetic_title", "text": "شبِ قبل کفشِ تمرین را کنارِ در بگذارید"},
                {"type": "checklist", "title": "چطور شروع کنم؟", "items": ["کفش و لباس را شب آماده کنید", "ده دقیقه پیاده‌روی را در تقویم بنویسید"]}]
        asked = []

        def answer(_prov, user, *_a, **_k):
            asked.append(user)
            return {"title": "عادت", "scenes": ends if len(asked) == 1 else [ends[0], *body, ends[1]]}

        self.assertTrue(ai.hollow_plan(ends, 20))
        # یک پایان: دعوتِ وسط و عنوانِ دوم می‌رود، محتوا پیش از دعوت می‌آید (موشن‌های واقعیِ چغر و اباوان)
        plan = [{"type": "title"}, {"type": "checklist"}, {"type": "cta", "n": 1}, {"type": "title"}, {"type": "feature_cards"}, {"type": "cta", "n": 2}, {"type": "kinetic_title"}]
        self.assertEqual([(s["type"], s.get("n")) for s in ai.one_ending(plan)], [("title", None), ("checklist", None), ("feature_cards", None), ("cta", 2)])
        for good in (plan[:3], [*plan[:3], {"type": "logo"}], plan[:2]):
            self.assertEqual(ai.one_ending(good), good)
        said = [{"type": "kinetic_title", "text": "برنامه‌نویسی در کمتر از یک دقیقه"}, ends[1]]
        self.assertEqual(honest.clean(said, "برنامه تمرین")[0]["text"], "برنامه‌ریزی در کمتر از یک دقیقه")
        self.assertEqual(honest.clean(said, "آموزش برنامه نویسی پایتون")[0]["text"], said[0]["text"])
        cta = honest.clean([ends[0], {"type": "cta", "title": "ABAone همراه شماست", "button": "کاتالوگ را ببینید"}], "")[-1]
        self.assertEqual((cta["title"], cta.get("button")), ("کاتالوگ را ببینید", None))
        self.assertEqual(ai.hollow_plan([ends[0], *body, ends[1]], 20), "")
        rows = ["هر روز صبح پس از بیدار شدن پانزده دقیقه تمرینِ قدرتی انجام دهید", "برای شروع یک برنامهٔ ساده با چند حرکتِ اصلی انتخاب کنید"]
        long = [{"type": "title", "duration": 4, "title": "عادتِ روزانه"}, {"type": "kinetic_title", "duration": 5, "text": "هر روز صبح، پانزده دقیقه تمرین"},
                {"type": "checklist", "duration": 12, "title": "یک عادت", "items": rows},
                {"type": "feature_cards", "duration": 7, "title": "چغر چیست؟", "cards": [{"icon": "users", "title": "برای مربی‌ها", "text": "وقتِ مربی صرفِ مربیگری می‌شود"}] * 3},
                {"type": "cta", "duration": 5, "title": "همین حالا ثبت‌نام کنید", "button": "شروع"}]
        fit = ai.fit_seconds(long, 20, promised=True)                                    # ۳۳ ثانیه برای خواستهٔ ۲۰
        self.assertLessEqual(sum(s["duration"] for s in fit), 24.5)
        self.assertEqual((fit[0]["type"], fit[-1]["type"]), ("title", "cta"))
        self.assertIn(rows, [s.get("items") for s in fit])
        self.assertEqual(ai.fit_seconds(long, 32), long)
        with mock.patch.object(ai, "_call_json", side_effect=answer), mock.patch.object(ai, "ensure_available"):
            out = ai.script_from_idea(self.store, "یک عادتِ کوچک که تمرین را پیوسته نگه می‌دارد", style="sport-energy", seconds=20, provider=N())
        self.assertEqual(len(asked), 3)                                                 # طرح، طرحِ دوم، و سنجشِ درستیِ توصیه‌ها
        self.assertIn("hollow", asked[1])
        self.assertIn("practitioner", asked[2])
        self.assertIn("checklist", [s["type"] for s in out["spec"]["scenes"]])

    def test_two_empty_plans_end_in_three_useful_sentences(self):
        """موشنِ چغر، ۱۴۰۵/۱۰/۱۰: صحنهٔ فهرست خراب نوشته شد، دور انداخته شد و از بیست ثانیه فقط عنوان و دکمه ماند."""
        from types import SimpleNamespace as N
        from unittest import mock

        from apps.motion import ai, specs

        ends = [{"type": "title", "title": "وزنه‌ها را ثبت کنید"}, {"type": "cta", "title": "همین حالا شروع کنید", "button": "ثبت‌نام"}]
        tips = ["وزنه و تکرارِ هر ست را همان لحظه بنویسید", "هر هفته عددِ همان حرکت را با هفتهٔ قبل بسنجید", "وقتی همهٔ تکرارها کامل شد کمی وزنه اضافه کنید"]
        asked = []

        def answer(_prov, user, *_a, **_k):
            asked.append(user)
            if "exactly 3 complete sentences" in user:
                return {"heading": "سه قدمِ ساده", "points": tips}
            return {"tips": []} if "Judge each line" in user else {"title": "ثبت", "scenes": [ends[0], {"type": "checklist", "title": "چطور؟", "items": 3}, ends[1]]}

        with mock.patch.object(ai, "_call_json", side_effect=answer), mock.patch.object(ai, "ensure_available"):
            out = ai.script_from_idea(self.store, "ثبت کردنِ وزنه‌ها؛ پیشرفتی که در آینه دیده نمی‌شود", style="sport-energy", seconds=20, provider=N())
        self.assertIn("hollow", asked[1])                                               # صحنه‌ای که دور انداخته می‌شود «محتوا» شمرده نشد
        kinds = [s["type"] for s in out["spec"]["scenes"]]
        self.assertEqual((out["source"], kinds), ("ai", ["title", "checklist", "cta"]))
        self.assertEqual(out["spec"]["scenes"][1]["items"], tips)
        self.assertEqual(ai.teach(N(), "x", [ends[0], {"type": "checklist", "items": tips}, {"type": "kinetic_title", "text": tips[0]}, ends[1]], 20)[1]["items"], tips)      # طرحِ پُر: بی پرسش
        # فهرستی که به شکلِ دیگری نوشته شده دور انداخته نمی‌شود
        one = lambda items: specs.normalize_scene(ai.tidy_lists([{"type": "checklist", "title": "چطور؟", "items": items}])[0], 0)["items"]  # noqa: E731
        self.assertEqual(one("یک کارِ ساده؛ دو کارِ ساده\n- سه کارِ ساده"), ["یک کارِ ساده", "دو کارِ ساده", "سه کارِ ساده"])
        self.assertEqual(one({"1": "یک کارِ ساده", "2": "دو کارِ ساده"}), ["یک کارِ ساده", "دو کارِ ساده"])
        with self.assertRaises(specs.SpecError):
            one(None)

    def test_the_order_s_own_sentence_and_button(self):
        """موشنِ ۱۰۶ اباوان، ۱۲/۲۷: «هر ردیفِ باغ یک شیرِ جدا» و «استعلامِ قیمت» در طرح نبود و سایز و مدل دو بار آمده بود."""
        from apps.motion import ai, sense

        idea = "شیرِ انشعابِ لی‌فلت: هر ردیفِ باغ یک شیرِ جدا؛ استعلامِ قیمت"
        plan = [{"type": "title", "title": "شیرِ انشعابِ لی‌فلت"}, {"type": "product", "name": "شیر انشعاب", "features": ["سایز: ۱۶ و ۲۰ میلی‌متر", "مدل: BBL و RB"]},
                {"type": "feature_cards", "title": "چرا؟", "cards": [{"title": "سایز", "text": "۱۶ و ۲۰ میلی‌متر"}, {"title": "مدل", "text": "BBL و RB"}]},
                {"type": "checklist", "items": ["سایزِ مورد نظر", "کدِ محصول", "استعلامِ قیمت"]}, {"type": "cta", "title": "اطلاعات بیشتر", "button": "مشاهده", "note": "abaone.net"}]
        got = sense.asked_button(sense.kept_message(sense.no_repeats(plan), idea, ai._CTA_KINDS), idea, ai._CTA_KINDS)
        self.assertEqual([s["type"] for s in got], ["title", "product", "checklist", "cta"])
        self.assertEqual(got[0]["subtitle"], "هر ردیفِ باغ یک شیرِ جدا")
        self.assertEqual(got[2]["items"], ["سایزِ مورد نظر", "کدِ محصول"])
        self.assertEqual((got[3]["button"], got[3]["note"]), ("استعلامِ قیمت", "abaone.net"))
        self.assertEqual(sense.kept_message(got, idea, ai._CTA_KINDS), got)                       # بارِ دوم چیزی اضافه نمی‌شود
        half = [plan[0], {"type": "cta", "title": "استعلامِ قیمت", "button": "مشاهده"}]
        self.assertEqual(sense.asked_button(half, idea, ai._CTA_KINDS)[1]["button"], "استعلامِ قیمت")
        full = [{**plan[0], "subtitle": "BBL و RB"}, *plan[1:]]
        self.assertEqual(sense.kept_message(full, idea, ai._CTA_KINDS)[1]["text"], "هر ردیفِ باغ یک شیرِ جدا")
        for quiet in ("یک عادتِ کوچکِ هرروزه که تمرین را پیوسته نگه می‌دارد", "پیش از یخبندان: سه کارِ مهم برای باغداران", "معرفیِ چغر؛ ویدیوی شاد برای مربی‌ها"):
            self.assertEqual(sense.kept_message(plan, quiet, ai._CTA_KINDS), plan)
            self.assertEqual(sense.asked_button(plan, quiet, ai._CTA_KINDS), plan)

    def test_a_sentence_that_only_announces_the_tips_goes(self):
        """موشنِ «پیش از یخبندان» اباوان، ۱۲/۲۷."""
        from apps.motion import ai

        plan = [{"type": "title", "title": "پیش از یخبندان"}, {"type": "kinetic_title", "text": "باغ‌داران عزیز، حواستان به این نکات باشد."},
                {"type": "checklist", "items": ["آبِ لوله‌ها را خالی کنید"]}, {"type": "cta", "title": "سؤالی دارید؟"}]
        self.assertEqual(ai.no_announcement(plan), [plan[0], plan[2], plan[3]])
        for said in ("آبِ مانده در لوله یخ می‌زند و لوله را می‌ترکاند.", "به فشارِ آب توجه کنید؛ نازل را خراب می‌کند."):
            good = [plan[0], {"type": "kinetic_title", "text": said}, plan[2], plan[3]]
            self.assertEqual(ai.no_announcement(good), good)

    def test_a_scene_of_phone_and_email_is_not_a_tip(self):
        """موشنِ «یک عادت» چغر، ۱۲/۲۷: چهار ثانیه «اطلاعات تماس» پیش از دعوت."""
        from apps.motion import ai

        reach = {"type": "feature_cards", "title": "اطلاعات تماس", "cards": [{"icon": "phone", "title": "تلفن", "text": "۰۹۱۲۰۰۰۰۰۰۰"}, {"icon": "mail", "title": "ایمیل", "text": "info@example.com"}]}
        plan = [{"type": "title", "title": "عادت"}, {"type": "checklist", "items": ["هر روز پانزده دقیقه", "با یک جلسهٔ کوتاه شروع کنید"]}, reach, {"type": "cta", "title": "شروع کنید"}]
        self.assertEqual(ai.no_contact_cards(plan, "یک عادتِ کوچکِ هرروزه"), [plan[0], plan[1], plan[3]])
        for kept, idea in ((plan, "معرفی با شمارهٔ تماس"), (plan[:3], "یک عادت"), ([reach, plan[3]], "یک عادت")):
            self.assertEqual(ai.no_contact_cards(kept, idea), kept)
        self.store.social_links = {"website": "https://abaone.net"}
        self.assertEqual(ai.own_contacts_only({"type": "cta", "note": "www.abaone.ir", "image": "pimg:3"}, self.store, ""), {"type": "cta", "note": "abaone.net", "image": "pimg:3"})

    def test_mixed_units(self):
        self.assertTrue(honest.mixed_units("سر اول: 1/2 تا 20"))
        self.assertFalse(honest.mixed_units("سایز: ۱/۲ تا ۲ اینچ"))
        self.assertFalse(honest.mixed_units("۱۶ و ۲۰ میلی‌متر"))
