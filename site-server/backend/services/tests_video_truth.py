"""متنِ گوینده فقط چیزی را می‌گوید که در دادهٔ کالا هست (همان قاعدهٔ کپشن و پوستر)."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from services.ai.prompts import video_script


class SpokenTruthTests(SimpleTestCase):
    """«BBL برای فشارِ کم» از دهانِ گوینده هم بیرون نمی‌آید."""

    def setUp(self):
        self.product = SimpleNamespace(name="شیر انشعاب", short_description="شیر انشعاب لی‌فلت در دو سایزِ ۱۶ و ۲۰ میلی‌متر.", description="")
        facts = patch("apps.content.poster_copy.facts", return_value="شیر انشعاب سایز mm 20 16 مدل bbl rb")
        facts.start()
        self.addCleanup(facts.stop)

    def test_the_made_up_sentence_is_dropped(self):
        text = "برای هر ردیف، سایزِ درست را بردارید. مدل BBL برای فشار کم مناسب است."
        self.assertEqual(video_script._true_only(text, self.product), "برای هر ردیف، سایزِ درست را بردارید.")

    def test_a_scene_is_never_left_silent(self):
        self.product.short_description = "این شیر در دو سایزِ ۱۶ و ۲۰ میلی‌متر ساخته می‌شود."
        self.assertEqual(video_script._true_only("بهترین شیر با ضمانتِ مادام‌العمر!", self.product), self.product.short_description)

    def test_the_stand_in_is_a_sentence_never_a_catalogue_row(self):
        """فیلم‌نامهٔ ۳۰ اباوان: دو صحنه پشتِ هم «آبپاش — ۱ سایز با کد و مشخصات» می‌گفت."""
        p = SimpleNamespace(name="آبپاش ضربه ای تمام دور پلاستیکی", short_description="آبپاش — ۱ سایز با کد و مشخصات", description=(
            "«آبپاش ضربه ای» از گروهِ «آبپاش» در سایتِ اباوان با ۱ سایز و کدِ جداگانه برای هر سایز. سایز (in): 3/4. رزوه: نر. نازل: دو نازل برنجی. "
            "زاویه پرتاب (°): 22. مدل: BOOMI 340.\n\nجدولِ سایز و کد (۱ ردیف):\n• 3/4 in · نر · دو نازل برنجی · 22 ° · BOOMI 340 — 3552000-83532-5003600403401"))
        self.assertEqual(video_script.spoken_facts(p), ["این آبپاش دو نازل برنجی دارد.", "سایز این آبپاش ۳/۴ اینچ و رزوه‌اش نر است.", "زاویه پرتاب این آبپاش ۲۲ درجه است."])
        used = []
        said = [video_script._true_only("بهترین آبپاش با ضمانتِ مادام‌العمر!", p, used) for _ in range(5)]
        self.assertEqual(len(set(said[:3])), 3)
        self.assertEqual(said[3:], ["", ""])

    def test_a_true_sentence_stays_as_it_is(self):
        text = "دو سایز دارد: ۱۶ و ۲۰ میلی‌متر."
        self.assertEqual(video_script._true_only(text, self.product), text)
        self.assertEqual(video_script._true_only(text, None), text)


class InvitationTests(SimpleTestCase):
    """آخرِ فیلم و جمله‌های جایگزین (فیلم‌نامه‌های ۳۸ و ۳۹، ۱۴۰۵/۱۰/۰۶)."""

    @staticmethod
    def scenes(*said):
        """صحنه‌های پنج‌ثانیه‌ای."""
        return [{"narration": s, "duration": 5} for s in said]

    def test_the_last_scene_invites(self):
        cta, fact = "برای استعلام قیمت، همین حالا تماس بگیرید!", "این آبپاش دو نازل برنجی دارد."
        got = self.scenes("مزرعه آب می‌خواهد.", fact)
        self.assertTrue(video_script._say_the_invitation(got, cta + " https://abaone.net/", [fact]))
        self.assertEqual(got[-1]["narration"], cta)
        got = self.scenes("مزرعه آب می‌خواهد.", "همین امروز تماس بگیرید.")
        self.assertEqual(video_script._say_the_invitation(got, cta, []), "")
        self.assertEqual(got[-1]["narration"], "همین امروز تماس بگیرید.")
        self.assertEqual(video_script._say_the_invitation(self.scenes("یک", "دو"), "کیفیتِ خوب", []), "")

    def test_the_asked_invitation_is_the_one_that_is_said(self):
        """فیلم‌نامهٔ ۴۰ چغر: سفارش «دعوت به ذخیرهٔ پست» بود و فیلم با «با چغر برنامه‌ریزی کنید …» تمام شد."""
        order, last = "سه حرکتِ کششی؛ دعوت به ذخیرهٔ پست", "با چغر برنامه‌ریزی کنید تا عادتِ تمرین را حفظ کنید."
        got = self.scenes("یک", last)
        shop = SimpleNamespace(store=SimpleNamespace(name="چغر", display_name="چغر"))
        video_script._say_the_invitation(got, "این تمرین‌ها را ذخیره کنید و با چغر برنامه‌ریزی کنید!", [], order, shop)
        self.assertEqual(got[-1]["narration"], "این تمرین‌ها را ذخیره کنید و با چغر برنامه‌ریزی کنید!")
        got = self.scenes("یک", last)
        video_script._say_the_invitation(got, "همین امروز ثبت‌نام کنید!", [], order, shop)
        self.assertIn("این پست را ذخیره کنید", got[-1]["narration"])
        got = self.scenes("یک", "این پست را ذخیره کنید.")
        self.assertEqual(video_script._say_the_invitation(got, "همین امروز ثبت‌نام کنید!", [], order), "")

    def test_the_facts_read_like_speech(self):
        shop = SimpleNamespace(description="آبپاش، اتصالات و شیرآلات آبیاری برای مزرعه، باغ و گلخانه. هر کالا با جدول سایزهایش، مستقیم از تولیدکننده.")
        p = SimpleNamespace(name="آبپاش ضربه ای", short_description="آبپاش — ۱ سایز", store=shop,
                            description="سایز (in): 3/4. رزوه: نر. نازل: دو نازل برنجی. زاویه پرتاب (°): 22. مدل: BOOMI 340.")
        self.assertEqual(video_script.spoken_facts(p), [
            "این آبپاش برای مزرعه، باغ و گلخانه است.", "این آبپاش دو نازل برنجی دارد.", "سایز این آبپاش ۳/۴ اینچ و رزوه‌اش نر است.", "زاویه پرتاب این آبپاش ۲۲ درجه است.",
            "این آبپاش مستقیم از تولیدکننده به دستِ شما می‌رسد."])

    def test_a_link_is_not_spoken(self):
        self.assertEqual(video_script._plain_promise("همین حالا تماس بگیرید. https://abaone.net/", None), "همین حالا تماس بگیرید.")

    def test_the_owners_own_words_are_a_source(self):
        text = "با فشارِ کمِ آب هم مزرعه را آبیاری کنید."
        with patch("apps.content.poster_copy.facts", return_value="ابپاش سایز 3/4 اینچ"):
            self.assertNotEqual(video_script._true_only(text, SimpleNamespace(name="آبپاش", description="سایز: ۳/۴")), text)
            self.assertEqual(video_script._true_only(text, SimpleNamespace(name="آبپاش", description="سایز: ۳/۴"), None, "آبیاری با فشارِ کم"), text)

    def test_writing_a_plan_is_not_coding(self):
        from apps.common.sizes import true_word

        self.assertEqual(true_word("برنامه‌نویسیِ طاقت‌فرسا تمام شد.", "برنامه ورزشی و غذایی با هوش مصنوعی"), "برنامه‌نوشتنِ طاقت‌فرسا تمام شد.")
        self.assertEqual(true_word("وقتِ زیادی صرفِ برنامه‌نویسی می‌کنید؟", "برنامه ورزشی و غذایی با هوش مصنوعی"), "وقتِ زیادی صرفِ نوشتنِ برنامه می‌کنید؟")
        self.assertEqual(true_word("برنامه‌نویسی یاد بگیرید.", "دوره برنامه نویسی پایتون"), "برنامه‌نویسی یاد بگیرید.")


class TipTests(SimpleTestCase):
    """فیلمی که «یک نکته» وعده داده، خودِ نکته را می‌گوید (فیلمِ ۲۵ چغر: «نظم روزانه ضروری است»)."""

    PRODUCT = SimpleNamespace(store=SimpleNamespace(name="چغر"))
    TIP = "هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید"

    def scenes(self, middle):
        return [{"narration": t} for t in ("به گزارشِ مهر: نخستین طلای والیبال ایران در جهان.", middle, "همین امروز برنامهٔ خودت را با چغر شروع کنید!")]

    def test_a_slogan_is_replaced_by_the_models_own_tip(self):
        scenes = self.scenes("برای رسیدن به هدف، نظم روزانه ضروری است.")
        fixed, fault = video_script._tell_tip(scenes, ["اهمیتِ نظم", self.TIP], self.PRODUCT, {0, 2})
        self.assertTrue(fixed)
        self.assertEqual((scenes[1]["narration"], fault), (self.TIP + ".", ""))

    def test_a_script_that_says_the_tip_is_left_alone(self):
        scenes = self.scenes(self.TIP + ".")
        self.assertEqual(video_script._tell_tip(scenes, [], self.PRODUCT, {0, 2}), ("", ""))

    def test_a_checked_tip_wins_over_a_vague_command(self):
        """«حتماً استراحت کنید» فعلِ امر است ولی نکته نیست (فیلم‌نامهٔ ۲۹)؛ نکتهٔ سنجیده گفته می‌شود."""
        scenes = self.scenes("بعد از هر جلسه، حتماً استراحت کنید.")
        self.assertTrue(video_script._tell_tip(scenes, [], self.PRODUCT, {0, 2}, [self.TIP])[0])
        self.assertEqual(scenes[1]["narration"], self.TIP + ".")
        self.assertEqual(video_script._tell_tip(scenes, [], self.PRODUCT, {0, 2}, [self.TIP]), ("", ""))

    def test_the_panel_notes_say_what_changed_in_plain_persian(self):
        """یادداشت‌های فیلم‌نامه در پنل: اصلاحِ گفتار و «مربی ببیند»، بی شرحِ فنیِ لاتین."""
        from apps.content.serializers import VideoScriptSerializer

        scenes = SimpleNamespace(all=lambda: [SimpleNamespace(narration="پشتِ ران را ۳۰ ثانیه بکشید.")])
        script = SimpleNamespace(scenes=scenes, raw={"repairs": [{"scene": 2, "fix": "visual_prompt انگلیسی نبود"}, {"scene": 3, "fix": "گفتار کوتاه شد"}, "بد"]})
        notes = VideoScriptSerializer().get_notes(script)
        self.assertEqual(len(notes), 2)
        self.assertIn("مربی", notes[0])
        self.assertEqual(notes[1], "صحنهٔ ۳: گفتار کوتاه شد")
        self.assertEqual(VideoScriptSerializer().get_notes(SimpleNamespace(scenes=SimpleNamespace(all=lambda: []), raw=None)), [])

    def test_a_lone_shop_name_at_the_end_goes(self):
        self.assertEqual(video_script._LONE_NAME.sub(r"\1", "عادتِ تمرین را حفظ کنید. چغر."), "عادتِ تمرین را حفظ کنید.")
        self.assertEqual(video_script._LONE_NAME.sub(r"\1", "همین امروز شروع کنید."), "همین امروز شروع کنید.")

    MOVES = ["پشتِ ران را ۳۰ ثانیه بکشید.", "شانه را ۲۰ ثانیه به سمتِ مخالف بکشید.", "عضلهٔ ساق را ۳۰ ثانیه روی پله بکشید."]

    def test_every_promised_thing_is_said(self):
        """«سه حرکتِ کششی»: فیلم‌نامهٔ ۲۷ هیچ حرکتی را نام نبرد."""
        said = lambda *t: [{"narration": x} for x in t]  # noqa: E731
        scenes = said("هر روز سه حرکتِ کششی انجام دهید.", "هدف‌گذاری داشته باشید.", "استراحت کنید.", "این پست را ذخیره کنید.")
        fixed, fault = video_script._tell_points(scenes, self.MOVES, 3, False)
        self.assertTrue(fixed and fault)
        self.assertEqual([s["narration"] for s in scenes], [*self.MOVES, "این پست را ذخیره کنید."])
        self.assertEqual(video_script._tell_points(scenes, self.MOVES, 3, False), ("", ""))
        short = said("سه حرکتِ کششی انجام دهید.", "ذخیره کنید.")
        self.assertEqual(video_script._tell_points(short, self.MOVES, 3, False)[0], "")
        self.assertEqual(short[0]["narration"], "سه حرکتِ کششی انجام دهید.")

    def test_no_tip_anywhere_asks_the_model_again(self):
        fixed, fault = video_script._tell_tip(self.scenes("نظم مهم است."), ["نظم و ریکاوری"], self.PRODUCT, {0, 2})
        self.assertEqual(fixed, "")
        self.assertIn("command", video_script.retry_note([fault]))
