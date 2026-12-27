"""نکته‌های آموزشی پیش از متن: نکتهٔ کلی رد می‌شود، نکتهٔ مشخص به کپشن و فیلم‌نامه می‌رسد (کپشن‌های ۷۵ و ۸۰ چغر)."""
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from services.ai.prompts import captions, tips

GOOD = ["هر شب ساعتِ تمرینِ فردا را روی یک کاغذ بنویسید.", "بعد از هر جلسه دو دقیقه حالِ بدنتان را یادداشت کنید."]


class TipsTests(SimpleTestCase):
    """درخواستِ جدای نکته‌ها (`prompts.tips`)."""

    def test_only_doable_sentences_stay(self):
        raw = [*GOOD, GOOD[0], "داشتنِ برنامهٔ منظم بسیار مهم است.", "در چغر برنامهٔ خودتان را همین امروز بسازید.", "Write your plan every night before sleeping.",
               "آیا هر شب برنامهٔ فردا را می‌نویسید؟", tips._EXAMPLE, tips._EXAMPLE_NAMED]
        self.assertEqual(tips.clean_tips(raw, "چغر"), GOOD)
        self.assertEqual(tips.validate_tips({"tips": raw[3:]}, "چغر")[0], False)
        self.assertEqual(tips.validate_tips("نه")[0], False)

    def test_prompt_speaks_to_the_doer_and_counts(self):
        text = tips.build_tips_prompt("پنج نکته برای گرم کردن", "باشگاه")
        self.assertIn("8 different tips", text)
        self.assertIn("not about the shop", text)
        self.assertEqual(tips.with_tips("هدف", []), "هدف")
        self.assertIn(GOOD[1], tips.with_tips("هدف", GOOD))

    def test_using_the_shops_tool_is_not_a_tip(self):
        """کپشنِ ۸۱ چغر: موضوع «عادتِ تمرین» بود و نکته‌ها دربارهٔ وارد کردنِ اطلاعات در برنامه."""
        for bad in ("ابتدا اطلاعاتِ دقیقِ تجهیزات و غذاهای موجود را در سیستم وارد کنید.", "هر هفته سه برنامهٔ ورزشی را با این ابزار پیش‌نویس کنید."):
            self.assertEqual(tips.clean_tips([bad]), [])
        good = "هر پاییز یک بار فیلترها را در سیستمِ آبیاری باز کنید و بشویید."
        self.assertEqual(tips.clean_tips([good]), [good])

    def test_counted_things_are_named_one_by_one(self):
        self.assertIn("called by its own Persian name", tips.build_tips_prompt("سه حرکتِ کششی بعد از تمرین", "باشگاه"))
        for plain_tips in ("یک عادتِ کوچک", "سه نکته برای جلوگیری از گرفتگیِ آبپاش"):
            self.assertIn("obstacles", tips.build_tips_prompt(plain_tips, "باشگاه"))
            self.assertNotIn("own Persian name", tips.build_tips_prompt(plain_tips, "باشگاه"))
        self.assertIn("promised exactly this", tips.build_pick_prompt("سه حرکتِ کششی", GOOD))
        self.assertEqual(tips.clean_tips(["حرکتِ اول، پشتِ ران را ۳۰ ثانیه روی زمین بکشید."]), ["پشتِ ران را ۳۰ ثانیه روی زمین بکشید."])

    def test_the_field_is_the_products_own_subject(self):
        from apps.content import tasks
        shop = SimpleNamespace(name="چغر", description="ساختِ برنامه با توکن")
        self.assertIn("خواب و ریکاوری", tasks._subject_of(SimpleNamespace(name="توسعهٔ فردی", description="خواب و ریکاوری", store=shop)))
        self.assertNotIn("توکن", tasks._subject_of(SimpleNamespace(name="توسعهٔ فردی", description="خواب و ریکاوری", store=shop)))
        self.assertIn("توکن", tasks._subject_of(SimpleNamespace(name="توکن", description="", store=shop)))

    def test_a_hollow_caption_gets_the_checked_tips(self):
        hollow = "تمرینِ مداوم نیازمندِ برنامه‌ریزیِ دقیق و هدف‌گذاری است."
        parsed = {"points": [hollow, "داشتنِ انگیزه برای ادامهٔ تمرین بسیار مهم است."], "captions": [{
            "platform": "INSTAGRAM", "short": "از فردا شروع کنید", "medium": f"تمرین را رها می‌کنید؟ {hollow}", "long": f"تمرین را رها می‌کنید؟\n• {hollow}", "hashtags": ["تمرین"], "cta": "این پست را ذخیره کنید."}]}
        ok, problems = captions.validate_captions(parsed, {"INSTAGRAM"}, strict=False, said="یک عادتِ کوچک برای پیوسته ماندنِ تمرین", tips=GOOD)
        self.assertTrue(ok, problems)
        item = parsed["captions"][0]
        self.assertTrue(any(t.rstrip(".") in item["medium"] for t in GOOD), item["medium"])
        self.assertTrue(all(t.rstrip(".") in item["long"] for t in GOOD), item["long"])
        self.assertEqual([w for w in parsed["weak"] if w.startswith("points")], [])

    def test_the_task_asks_for_tips_only_when_the_objective_wants_them(self):
        from apps.content import tasks
        product = SimpleNamespace(store=SimpleNamespace(name="چغر", display_name="چغر", description="برنامهٔ تمرین"))
        with mock.patch("apps.content.poster_copy.facts", return_value="برنامهٔ تمرین"), mock.patch.object(tasks, "recorded_json_call", return_value=({"tips": GOOD}, None)) as call:
            self.assertEqual(tasks._real_tips(None, product, object(), ["m"], "معرفیِ محصول"), [])
            self.assertEqual(call.call_count, 0)
            self.assertEqual(tasks._real_tips(None, product, object(), ["m"], "یک عادتِ کوچک"), GOOD)
        with mock.patch.object(tasks, "recorded_json_call", side_effect=RuntimeError("busy")):
            self.assertEqual(tasks._real_tips(None, product, object(), ["m"], "یک عادتِ کوچک"), [])

    def test_a_made_up_figure_never_comes_back(self):
        """فیلم‌نامهٔ ۴۹ اباوان: «فشار آب را … دقیقاً روی ۲٫۵ بار تنظیم کنید» برای کالایی که فشارش نوشته نشده؛ چون نکتهٔ سالم کم بود، همان برگشته بود."""
        from apps.content import tasks
        bad = "فشار آب را با تنظیم کننده روی آبپاش، دقیقاً روی ۲٫۵ بار تنظیم کنید."
        product = SimpleNamespace(name="آبپاش", description="", store=SimpleNamespace(name="اباوان", display_name="اباوان", description="آبیاری"))
        with mock.patch("apps.content.poster_copy.facts", return_value="ابپاش سایز 1 1/2 اینچ وزن 2 کیلو"):
            with mock.patch.object(tasks, "recorded_json_call", side_effect=[({"tips": [bad]}, None), ({"tips": GOOD}, None)]) as call:
                self.assertEqual(tasks._real_tips(None, product, object(), ["m"], "یک نکته برای مزرعه"), GOOD[:1] if tips.wanted("یک نکته برای مزرعه") == 1 else GOOD)
            self.assertEqual(call.call_count, 2)
            self.assertIn("Rejected", call.call_args.kwargs["prompt"])
            with mock.patch.object(tasks, "recorded_json_call", return_value=({"tips": [bad]}, None)):
                self.assertEqual(tasks._real_tips(None, product, object(), ["m"], "یک نکته برای مزرعه"), [])

    def test_the_topic_is_not_the_invitation(self):
        """«؛ دعوت به ذخیرهٔ پست» موضوع نیست؛ مدل هدف را «ذخیرهٔ پست» فهمیده بود."""
        self.assertEqual(tips.topic("یک عادتِ کوچک برای پیوسته ماندنِ تمرین؛ دعوت به ذخیرهٔ پست"), "یک عادتِ کوچک برای پیوسته ماندنِ تمرین")
        self.assertEqual(tips.topic("دعوت به ذخیرهٔ پست"), "دعوت به ذخیرهٔ پست")
        self.assertEqual(tips.topic("خبرِ ورزشیِ روز و یک نکتهٔ تمرینی برای باشگاه"), "یک نکتهٔ تمرینی برای باشگاه")
        self.assertNotIn("ذخیره", tips.build_tips_prompt("سه حرکتِ کششی؛ دعوت به ذخیرهٔ پست", "باشگاه"))

    def test_the_best_ones_are_picked_and_a_bad_answer_changes_nothing(self):
        """انتخابِ دوم: ترتیبِ مدل، بی عددِ بیرون از فهرست؛ سفارشِ شمرده همیشه به همان شمار می‌رسد."""
        four = ["الف", "ب", "پ", "ت"]
        self.assertEqual(tips.picked({"scores": [{"tip": 1, "score": 6}, {"tip": "3", "score": "9"}, {"tip": 9, "score": 10}, {"tip": 2, "score": 2}, "بد"]}, four, "یک عادت"), ["پ", "الف"])
        self.assertEqual(tips.picked({"scores": "همه"}, four, "یک عادت"), ["الف", "ب", "پ"])
        self.assertEqual(tips.picked({"scores": [{"tip": 4, "score": 8}]}, four, "سه حرکتِ کششی"), ["ت", "الف", "ب"])


class OneTipTests(SimpleTestCase):
    """سفارشِ «یک عادت» همان یک عادت را کامل می‌گوید (کپشنِ ۱۰۱ چغر سه عادتِ گذرا داشت)."""

    TIP = "هر صبح پیش از برداشتنِ گوشی، سه کارِ مهمِ روز را روی کاغذ بنویسید."
    SAID = {"hook": "روزی که با گوشی شروع می‌شود، تا ظهر مالِ دیگران است.",
            "how": "کاغذ و خودکار را از شب کنارِ تخت بگذارید و پیش از بلند شدن فقط سه خط بنویسید؛ اگر یک روز یادتان رفت، همان ظهر بنویسید.",
            "change": "بعد از چند روز می‌دانید صبح را از کجا آغاز کنید و کمتر سردرگم می‌شوید."}

    def test_the_order_for_one(self):
        from services.ai.promise import promises_one

        self.assertTrue(promises_one("یک عادتِ کوچکِ صبح برای رشدِ فردی؛ دعوت به فرستادن برای دوست"))
        self.assertTrue(promises_one("یک نکتهٔ تمرینی"))
        self.assertFalse(promises_one("سه عادتِ کوچک"))
        self.assertFalse(promises_one("یک پستِ معرفیِ محصول"))

    def test_a_vague_or_bodily_answer_is_refused(self):
        from services.ai.prompts import one_tip

        self.assertEqual(one_tip.read(self.SAID, self.TIP)[1], [])
        self.assertTrue(one_tip.read(dict(self.SAID, change="این عادت برای رشدِ شما خیلی مهم است و باید باشد."), self.TIP)[1])
        self.assertTrue(one_tip.read(dict(self.SAID, how=self.TIP), self.TIP)[1])
        again = "هر روز پیش از برداشتنِ گوشی، سه کارِ مهمِ روز را روی کاغذ یادداشت کنید و اگر فراموش شد همان روز انجامش دهید."
        self.assertTrue(one_tip.read(dict(self.SAID, how=again), self.TIP)[1])
        self.assertTrue(one_tip.read("نه", self.TIP)[1])
        self.assertTrue(one_tip.read(dict(self.SAID, change="با این روش دیگر نیازی به تنظیمات پیچیده برای رسیدن به فشار مناسب نیست."), self.TIP)[1])

    def test_the_good_parts_of_two_answers_make_one(self):
        """کپشنِ ۱۰۸ چغر: «چطور» خودِ نکته را هم گفته بود، کلِ جواب رد شد و سه عادت بیرون آمد."""
        from services.ai.prompts import one_tip

        again = "هر روز پیش از برداشتنِ گوشی، سه کارِ مهمِ روز را روی کاغذ یادداشت کنید و اگر فراموش شد همان روز انجامش دهید."
        good, bad = one_tip.parts(dict(self.SAID, how=again), self.TIP)
        self.assertEqual((sorted(good), len(bad)), (["change", "hook", "whole"], 1))
        text = one_tip.text(good, self.TIP)
        self.assertIn(again, text)
        self.assertNotIn(self.TIP, text)                                # دو بار پشتِ هم گفته نمی‌شود
        self.assertEqual(one_tip.text({"hook": "الف."}, "ب"), "الف.\n\nب.")
        self.assertEqual(one_tip.text({**good, "how": self.SAID["how"]}, self.TIP), one_tip.text(self.SAID, self.TIP))

    def test_the_same_hour_in_other_words_is_a_repeat(self):
        """کپشنِ ۱۱۱ چغر، ۱۲/۲۷: نکته و «چطور» هر دو «از ساعت سه بعد از ظهر» می‌گفت و جملهٔ آخر «متوجه خواهند شد» بود."""
        from services.ai.prompts import one_tip

        tip = "بعد از ساعت سه بعد از ظهر، مصرفِ چای و قهوه را به طور کامل متوقف کنید."
        how = "از ساعت سه بعد از ظهر به بعد، نوشیدنی‌های حاوی کافئین را کنار بگذارید؛ اگر فراموش کردید، روز بعد با دقت بیشتری مراقب باشید."
        good, bad = one_tip.parts(dict(self.SAID, how=how, change="به مرور زمان، متوجه خواهند شد که خوابیدن در شب آسان‌تر شده است."), tip)
        self.assertEqual((good["whole"], len(bad)), (how, 1))
        self.assertIn("متوجه خواهید شد", good["change"])
        self.assertEqual(one_tip.text(good, tip).count("ساعت سه"), 1)
        self.assertEqual(one_tip._to_you("کشاورزان متوجه خواهند شد."), "کشاورزان متوجه خواهند شد.")
        # کپشنِ ۱۱۲ اباوان: همان جمله با یک ویرگول و دو واژهٔ دیگر
        self.assertIn("whole", one_tip.parts(dict(self.SAID, how="هر هفته، فیلتر آبپاش را از بدنه جدا کرده و با آب جاری بشویید؛ اگر فراموش کردید، هفته بعد حتماً انجام دهید."),
                                             "هر هفته فیلترِ آبپاش را باز کرده و با آب بشویید تا رسوبات آن پاک شوند.")[0])

    def test_a_refused_answer_never_brings_the_other_tips_back(self):
        from types import SimpleNamespace
        from unittest import mock

        from apps.content import tasks

        product = SimpleNamespace(store=None)
        for answer, story in (({"how": "کوتاه"}, ""), (dict(self.SAID, how="کوتاه"), self.TIP)):
            with mock.patch.object(tasks, "recorded_json_call", return_value=(answer, None)) as call, mock.patch("apps.content.poster_copy.facts", return_value=""):
                got = tasks._one_tip(None, product, None, [], "یک عادتِ کوچکِ شب", [self.TIP, "چای ننوشید.", "مدیتیشن کنید."])
            self.assertEqual(([str(t) for t in got], call.call_count), ([self.TIP], 2))
            self.assertIn(story, got[0].story)

    def test_the_caption_tells_only_that_one(self):
        from services.ai.prompts import one_tip
        from services.ai.prompts.moves import Tip

        tip = Tip(self.TIP)
        tip.story = one_tip.text(self.SAID, self.TIP)
        answer = {"captions": [{"platform": "INSTAGRAM", "short": "صبحونه خوردین؟", "medium": "صبحونه خوردین؟ هدف تعیین کنید. مدیتیشن کنید. سپاسگزاری هم خیلی مهم است!",
                                "long": "مدیتیشن کنید و سپاسگزار باشید.", "hashtags": ["عادت"], "cta": "بفرستید"}]}
        captions.validate_captions(answer, {"INSTAGRAM"}, strict=False, said="یک عادتِ کوچکِ صبح؛ دعوت به فرستادن برای دوست", tips=[tip])
        item = answer["captions"][0]
        self.assertIn("سه کارِ مهمِ روز", item["medium"])
        self.assertIn("کنارِ تخت", item["long"])
        self.assertNotIn("مدیتیشن", item["medium"] + item["long"] + item["short"])
        self.assertTrue(item["short"].startswith("روزی که با گوشی"))
        self.assertIn("بفرستید", item["cta"])
        self.assertIn("exactly ONE thing", tips.with_tips("هدف", [tip]))
        again = {"captions": [dict(answer["captions"][0], long="مدیتیشن کنید و سپاسگزار باشید.")]}
        self.assertEqual(captions.validate_captions(again, {"INSTAGRAM"}, strict=True, said="یک عادتِ کوچکِ صبح؛ دعوت به فرستادن برای دوست", tips=[tip]), (True, []))
