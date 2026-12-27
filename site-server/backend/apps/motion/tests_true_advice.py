"""موشن: توصیهٔ نادرست عوض می‌شود، نیم‌فاصله درست است و صحنهٔ کم‌متن بی‌دلیل طولانی نمی‌ماند."""
from unittest import mock

from django.test import SimpleTestCase

from apps.common.fatext import half_spaces
from apps.motion import ai

FROST = [
    {"type": "title", "duration": 8, "title": "آماده‌سازی قبل از یخبندان"},
    {"type": "checklist", "duration": 9, "title": "سه کار", "items": ["لوله‌ها را تخلیه کنید", "شیرها را باز بگذارید و یخ‌زدایی را شروع کنید", "آبپاش‌ها را جمع کنید"]},
    {"type": "cta", "duration": 7, "title": "باغ آماده است", "button": "تماس بگیرید"},
]


class HalfSpaceTests(SimpleTestCase):
    def test_detached_suffixes_are_joined(self):
        self.assertEqual(half_spaces("لوله ها را تخلیه کنید"), "لوله‌ها را تخلیه کنید")
        self.assertEqual(half_spaces("می توانید شیر های باغ را ببندید؛ نمی ترکد"), "می‌توانید شیر‌های باغ را ببندید؛ نمی‌ترکد")
        self.assertEqual(half_spaces("مهم ترین کار"), "مهم‌ترین کار")
        self.assertEqual(half_spaces("پایهٔ تنظیم شدنی؛ طعمِ فراموش نشدنی"), "پایهٔ تنظیم‌شدنی؛ طعمِ فراموش‌نشدنی")
        self.assertEqual(half_spaces("این کار شدنی است"), "این کار شدنی است")

    def test_right_text_stays_the_same(self):
        for text in ("لوله‌ها را تخلیه کنید", "هوای تر و تازه", "قدیمی است", "ABAone ۱ ۱/۲ اینچ", "", "سه کارِ مهم برای باغداران", "ها! چه خوب"):
            self.assertEqual(half_spaces(text), text)
            self.assertEqual(half_spaces(half_spaces(text)), half_spaces(text))


class TrueAdviceTests(SimpleTestCase):
    def check(self, tips, scenes=None):
        with mock.patch.object(ai, "_call_json", return_value={"tips": tips}) as call:
            return ai.true_advice(object(), "سه کارِ مهم پیش از یخبندان", scenes or FROST), call

    def test_the_wrong_tip_is_replaced_and_the_rest_stays(self):
        out, call = self.check([{"n": 1, "correct": True, "why": "", "better": "چیزِ دیگری بنویسید لطفاً"},
                                {"n": 2, "correct": False, "why": "پیش از یخبندان یخی نیست", "better": "شیرهای تخلیه را باز بگذارید تا آب نماند"}])
        self.assertEqual(out[1]["items"], ["لوله‌ها را تخلیه کنید", "شیرهای تخلیه را باز بگذارید تا آب نماند", "آبپاش‌ها را جمع کنید"])
        self.assertIn("یخ‌زدایی", FROST[1]["items"][1])                          # ورودی دست نخورده
        self.assertIn("سه کارِ مهم پیش از یخبندان", call.call_args[0][1])

    def test_cards_keep_their_shape(self):
        cards = [{"type": "feature_cards", "cards": [{"icon": "zap", "title": "آب", "text": "لوله را پر از آب نگه دارید"}]}]
        out, _ = self.check([{"n": 1, "correct": False, "why": "می‌ترکد", "better": "لوله را کامل از آب خالی کنید"}], cards)
        self.assertEqual(out[0]["cards"][0], {"icon": "zap", "title": "آب", "text": "لوله را کامل از آب خالی کنید"})

    def test_the_shop_introducing_itself_is_not_advice(self):
        """موشنِ اباوان: «۳۱ خانواده، ۶۵ کالا» توصیه حساب شد و رویش «این اطلاعات مربوط به آبیاری نیست» نوشته شد (۱۴۰۵/۱۰/۰۷)."""
        shop = [{"type": "feature_cards", "title": "ABAone", "cards": [{"title": "اتصالات", "text": "۳۱ خانواده، ۶۵ کالا"}, {"title": "مشاوره", "text": "تخصصِ ما، راهِ شما"}]}]
        out, call = self.check([{"n": 1, "correct": False, "better": "این یک شعارِ تبلیغاتی است و درست نیست"}], shop)
        self.assertEqual((out, call.call_count), (shop, 0))

    def test_a_remark_or_another_subject_never_reaches_the_film(self):
        for better in ("این اطلاعات مربوط به یخبندان نیست", "این جمله را حذف کنید و ننویسید", "لوله‌های تخلیه‌شده در زمستان سالم", "کودِ مناسب به خاک بدهید"):
            self.assertEqual(self.check([{"n": 1, "correct": False, "better": better}])[0][1]["items"], FROST[1]["items"], better)

    def test_useless_answers_and_errors_change_nothing(self):
        for tips in ([{"n": 9, "correct": False, "better": "یک جملهٔ درستِ کوتاه"}], [{"n": 2, "correct": False, "better": "نه"}],
                     [{"n": 2, "correct": False, "better": "open the valves before frost comes"}], ["x"], None):
            self.assertEqual(self.check(tips)[0][1]["items"], FROST[1]["items"])
        with mock.patch.object(ai, "_call_json", side_effect=RuntimeError("node away")):
            self.assertEqual(ai.true_advice(object(), "ایده", FROST), FROST)

    def test_a_film_without_advice_asks_nothing(self):
        out, call = self.check([], [FROST[0], FROST[2]])
        self.assertEqual(call.call_count, 0)
        self.assertEqual(out, [FROST[0], FROST[2]])


class HeadingTests(SimpleTestCase):
    """تیتر و ردیف‌ها یک حرف می‌زنند."""

    def head(self, title, items):
        return ai.true_heading([{"type": "checklist", "title": title, "items": items}])[0]["title"]

    def test_right_actions_do_not_stand_under_do_not(self):
        good = ["هر هفته فیلترها را تمیز کنید", "فشارِ آب را هر ماه بررسی کنید"]
        self.assertEqual(self.head("این سه اشتباه را نکنید", good), "کارِ درست این است")
        self.assertEqual(self.head("سه کارِ مهم", good), "سه کارِ مهم")

    def test_real_mistakes_keep_their_heading(self):
        for items in (["فیلتر را فراموش کردن", "آبیاریِ بیش از حد"], ["در گرمای ظهر آب ندهید", "فیلتر را بدون شست‌وشو نبندید"]):
            self.assertEqual(self.head("این اشتباه‌ها را نکنید", items), "این اشتباه‌ها را نکنید")

    def test_a_card_without_a_title_gets_its_text_as_title(self):
        cards = [{"icon": "zap", "title": "جلوگیری از یخ‌زدگی", "text": "عایق بپوشانید"}, {"icon": "droplet", "text": "آبِ لوله را خالی کنید."}]
        out = ai.whole_cards([{"type": "feature_cards", "cards": cards}])[0]["cards"]
        self.assertEqual(out, [cards[0], {"icon": "droplet", "title": "آبِ لوله را خالی کنید"}])


class DeadTimeTests(SimpleTestCase):
    def test_a_read_title_does_not_stand_still(self):
        out = ai.no_dead_time(FROST, 24)
        self.assertLess(out[0]["duration"], 6.5)
        self.assertGreaterEqual(sum(s["duration"] for s in out), 24 * ai.SHORTEST - 0.2)

    def test_scenes_with_a_picture_or_voice_keep_their_time(self):
        scenes = [{"type": "image_hero", "duration": 6, "caption": "باغ", "image": "asset:1"}, {"type": "title", "duration": 6, "title": "باغ", "narration": "متنِ گفتار"}]
        self.assertEqual(ai.no_dead_time(scenes, 12), scenes)

    def test_a_tight_film_is_left_alone(self):
        scenes = [{"type": "title", "duration": 3.5, "title": "آماده‌سازی باغ برای فصلِ سردِ پیشِ رو"}]
        self.assertEqual(ai.no_dead_time(scenes, 4), scenes)
