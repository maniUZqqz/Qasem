"""حرکت‌های بدنیِ آماده، تصویرِ جور با گفتار و حرفِ بیگانه (فیلم‌نامه‌های ۳۴ و ۳۵ چغر، ۱۴۰۵/۱۰/۰۶)."""
import tempfile
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase
from PIL import Image

from apps.common.fatext import native_letters
from services.ai.prompts import captions, moves, tips, video_script

ASK = "سه حرکتِ کششی بعد از تمرین؛ دعوت به ذخیرهٔ پست"
SERVICE = SimpleNamespace(name="توسعهٔ فردی و بدن‌سازی", description="برنامهٔ تمرین و خواب", short_description="", store=SimpleNamespace(name="چغر", display_name="چغر"),
                          tags=[], category=None, id=1)


def scenes(*said, visual="A man in a t-shirt drinks water beside a window"):
    """صحنه‌های خامِ فیلم‌نامه."""
    return [{"narration": s, "visual_prompt": visual, "motion_prompt": "slow push-in", "state": {"objects": ["bottle"]}, "duration": 5} for s in said]


@mock.patch("apps.shoot.plan.is_service", lambda product: product is SERVICE)
class MovesTests(SimpleTestCase):
    """کتابخانهٔ حرکت‌ها (`prompts.moves`)."""

    def test_every_sentence_is_sayable_and_a_real_tip(self):
        from apps.content.caption_rules import is_tip
        from services.audio import narration

        self.assertEqual(len({m[2] for m in moves.MOVES}), len(moves.MOVES))
        for _kind, _parts, text, picture, _guide in moves.MOVES:
            self.assertTrue(is_tip(text, "چغر"), text)
            self.assertTrue(narration.fits(text, 5.0), f"{narration.count_letters(text)} {text}")
            self.assertNotRegex(picture, r"[\u0600-\u06ff]")

    def test_only_a_movement_order_gets_movements(self):
        got = moves.for_objective(ASK, 3)
        self.assertEqual(len(got), 3)
        self.assertTrue(all(t.exact and t.picture.startswith("Candid photo of an Iranian man") and len(t.picture.split()) <= 55 for t in got))
        self.assertNotEqual(got, moves.for_objective(ASK, 3, seed=2))
        self.assertIn("گوش را آرام", moves.for_objective("سه حرکتِ کششی برای گردن، پشتِ میزِ کار و ورزش", 3)[0] + moves.for_objective("یک حرکتِ کششی برای گردن بعد از تمرین", 1)[0])
        self.assertIn("پلانک", " ".join(moves.for_objective("سه تمرینِ خانگی برای شکم", 3)))
        self.assertTrue(moves.for_objective("پنج دقیقه گرم کردن پیش از تمرین، سه حرکت", 3))
        for other in ("سه اشتباهِ رایج در اسکات", "یک حرکت برای کمردرد", "یک عادتِ کوچک برای پیوسته ماندنِ تمرین", "سه نکته برای جلوگیری از گرفتگیِ آبپاش", "سه روش برای گرم کردنِ غذا"):
            self.assertEqual(moves.for_objective(other, 3), [], other)
        story = ("دفترچهٔ سینا سینا بعد از چند هفته تمرین می‌گوید هیچ تغییری نکرده و می‌خواهد ول کند. آرش دفترچهٔ تمرینِ خودِ سینا را باز می‌کند: وزنه‌ای که روزِ اول سنگین بود، امروز گرم کردنش است. بنویس تا ببینی.")
        self.assertEqual(moves.for_objective(story, 3, "باشگاهِ بدن‌سازی"), [])          # داستان است، نه آموزشِ حرکت
        self.assertTrue(moves.for_objective(story + " آخرش سه حرکتِ گرم کردن یاد بده.", 3, "باشگاهِ بدن‌سازی"))

    def test_the_picture_shows_the_movement_that_is_said(self):
        got = moves.for_objective(ASK, 3)
        parsed = {"concept": "سه کشش", "cta": "پست را ذخیره کنید.", "points": list(got),
                  "scenes": scenes("حرکتِ اول را انجام دهید.", "حرکتِ دوم را انجام دهید.", "حرکتِ سوم را انجام دهید.", "این پست را ذخیره کنید.")}
        ok, problems = video_script.validate_video_script(parsed, 5, product=SERVICE, language="fa", objective=ASK, tips=got)
        self.assertTrue(ok, problems)
        for scene, tip in zip(parsed["scenes"], got):
            self.assertEqual(scene["narration"], str(tip))
            self.assertIn(tip.picture.split(", soft natural")[0][30:80], scene["visual_prompt"])
            self.assertEqual(scene["motion_prompt"], tip.motion)
        self.assertIn("drinks water", parsed["scenes"][3]["visual_prompt"])

    def test_every_movement_has_its_own_body_guide(self):
        """فیلمِ ۵۳ چغر: مدلِ عکس کشش را از روی واژه غلط کشید؛ تن حالا از راهنمای همان حرکت می‌آید."""
        from services.ai.modest import modest_people
        from services.video.scene_state import SCENE_WORD_BUDGET

        names = [m[4] for m in moves.MOVES]
        self.assertEqual(len(set(names)), len(names))
        for _kind, _parts, _text, picture, name in moves.MOVES:
            prompt = modest_people(f"{moves._MAN} {picture}, {moves._LOOK}", loosen=True)
            self.assertEqual(getattr(moves.guide_for(prompt), "name", ""), f"{name}.jpg", prompt)
            self.assertLessEqual(len(prompt.split()), SCENE_WORD_BUDGET, name)            # بلندتر، آخرش بریده می‌شود
        for other in ("", "An Iranian man drinks water beside a window", "a sprinkler waters a field"):
            self.assertIsNone(moves.guide_for(other), other)

    def test_the_scene_of_a_movement_is_drawn_from_its_guide(self):
        from apps.content import tasks

        tip = moves.for_objective("یک حرکتِ کششی برای بازو بعد از تمرین", 1)[0]
        scene = SimpleNamespace(index=2, visual_prompt=tip.picture, motion_prompt=tip.motion, transition="NEW_SCENE", speaker_on_camera=False, script=SimpleNamespace(frame=(832, 480), store=None))
        client = mock.Mock(**{"upload_image.return_value": "g.png"})
        with tempfile.TemporaryDirectory() as out, mock.patch.object(tasks.modest_check, "covered_image", lambda shoot, store, prompt, loosen=False: (shoot(prompt, 0), prompt)), \
                mock.patch.object(tasks, "_product_anchor", side_effect=AssertionError("حرکتِ بدن از عکسِ کالا ساخته نمی‌شود")), mock.patch.object(tasks, "patch_workflow", return_value={}) as patched:
            tasks._flux_anchor(client, scene, out, product_image_path="/x/photo.jpg", product=SERVICE)
            made = client.upload_image.call_args.args[0]
            with Image.open(made) as im:
                self.assertEqual(im.size, (832, 480))
        self.assertEqual((patched.call_args.kwargs["image"], patched.call_args.kwargs["denoise"]), ("g.png", moves.GUIDE_DENOISE))
        self.assertIn("elbow", patched.call_args.kwargs["positive"])

    def test_the_guide_keeps_the_whole_body_in_every_frame(self):
        from services.imaging.preprocess import fit_guide

        guide = moves.GUIDES / "circles.jpg"
        with tempfile.TemporaryDirectory() as out:
            for size in ((480, 832), (832, 480), (640, 640), (400, 900)):
                with Image.open(fit_guide(guide, f"{out}/a.png", *size)) as im:
                    self.assertEqual(im.size, size)
                    row = [im.getpixel((x, y)) for x in range(0, size[0], 4) for y in range(0, size[1], 4)]
                    skin = sum(r > 150 and r - b > 40 for r, _g, b in row)
                    self.assertGreater(skin, 12, size)                       # هر دو دستِ باز هنوز در قاب است
                    self.assertNotIn((0, 0, 0), {im.getpixel(c) for c in ((0, 0), (size[0] - 1, 0), (0, size[1] - 1), (size[0] - 1, size[1] - 1))})

    def test_the_summary_tells_the_story_of_the_film(self):
        order = "یک حرکتِ کششیِ ساده برای گردن و شانه، برای کارمندی که پشتِ میز می‌نشیند"
        got = moves.for_objective(order, 3, "باشگاه", 5)
        parsed = {"concept": "برنامهٔ غذاییِ منظم، کلیدِ پیشرفتِ شماست.", "cta": "امروز شروع کنید!", "points": ["نظم"],
                  "scenes": scenes(str(got[0]), "برنامهٔ غذاییِ منظم، کلیدِ پیشرفتِ شماست.", "امروز شروع کنید!")}
        video_script.validate_video_script(parsed, 5, product=SERVICE, language="fa", objective=order, tips=got)
        self.assertEqual(parsed["concept"], f"{moves.hook_for(order)} {got[0]}")
        self.assertNotIn("غذایی", " ".join(s["narration"] for s in parsed["scenes"]))

    def test_the_models_own_wording_of_a_movement_is_replaced(self):
        got = moves.for_objective(ASK, 3)
        near = got[0].replace("آرام ", "")
        parsed = {"concept": "سه کشش", "cta": "ذخیره کنید.", "points": list(got), "scenes": scenes(near, str(got[1]), str(got[2]), "این پست را ذخیره کنید.")}
        video_script.validate_video_script(parsed, 5, product=SERVICE, language="fa", objective=ASK, tips=got)
        self.assertEqual(parsed["scenes"][0]["narration"], str(got[0]))
        self.assertIn("an Iranian man", parsed["scenes"][0]["visual_prompt"])

    def test_a_caption_takes_the_checked_movements_not_the_models(self):
        got = moves.for_objective(ASK, 3)
        wrong = ["پشتِ ران را ۳۰ ثانیه به سمتِ باسن بکشید و نگه دارید.", "سینه را ۳۰ ثانیه به زمین فشار دهید و نفس بکشید.", "ساق را ۳۰ ثانیه به جلو بکشید و رها کنید."]
        parsed = {"points": wrong, "captions": [{"platform": "INSTAGRAM", "short": "بعد از تمرین بکشید", "medium": "بعد از تمرین چه می‌کنید؟ " + wrong[0],
                                                "long": "بعد از تمرین چه می‌کنید؟\n" + "\n".join(f"• {w}" for w in wrong), "hashtags": ["تمرین"], "cta": "این پست را ذخیره کنید."}]}
        captions.validate_captions(parsed, {"INSTAGRAM"}, strict=False, said=ASK, tips=got)
        item = parsed["captions"][0]
        self.assertTrue(all(t.rstrip(".") in item["long"] for t in got), item["long"])
        self.assertFalse(any(w.rstrip(".") in item["long"] + item["medium"] for w in wrong), item["long"] + item["medium"])


@mock.patch("apps.shoot.plan.is_service", lambda product: product is SERVICE)
class TipPictureTests(SimpleTestCase):
    """نکتهٔ مدل هم تصویرِ خودش را دارد."""

    def test_the_models_picture_travels_with_the_tip(self):
        row = {"removes": "فراموشی", "tip": "هر شب ساعتِ تمرینِ فردا را روی یک کاغذ بنویسید.", "picture": "A man writes a time on a small paper beside his bed lamp"}
        got = tips.clean_tips([row])
        self.assertEqual(got[0].picture, row["picture"])
        self.assertEqual(tips.clean_tips([{**row, "picture": "مردی می‌نویسد"}])[0].picture, "")

    def test_a_replaced_narration_brings_its_picture(self):
        tip = moves.Tip("هر شب ساعتِ تمرینِ فردا را روی یک کاغذ بنویسید.", "A man writes on a small paper beside his bed lamp")
        parsed = {"concept": "عادت", "cta": "ذخیره کنید.", "points": ["نظم مهم است."], "scenes": scenes("شروع سخت است.", "نظم مهم است.", "این پست را ذخیره کنید.")}
        video_script.validate_video_script(parsed, 5, product=SERVICE, language="fa", objective="یک عادتِ کوچک برای پیوسته ماندنِ تمرین", tips=[tip])
        told = next(s for s in parsed["scenes"] if s["narration"] == str(tip))
        self.assertIn("bed lamp", told["visual_prompt"])

    def test_a_told_tip_shows_itself_and_a_dance_is_not_shown(self):
        """فیلم‌نامهٔ ۴۲ چغر: «روزی پنج دقیقه تمرین» با هم زدنِ ماست."""
        rows = [{"tip": "هر روز، فقط پنج دقیقه تمرین سبک را به برنامهٔ خود اضافه کنید.", "picture": "An adult stretches gently on a yoga mat in their living room."},
                {"tip": "هفته‌ای یک‌بار، تمرینِ جدید و جذابی را امتحان کنید، فقط پانزده دقیقه.", "picture": "An adult tries a new dance move in their garage."}]
        got = tips.clean_tips(rows)
        self.assertEqual(got[1].picture, "")
        parsed = {"concept": "عادت", "cta": "همین امروز شروع کنید.", "points": [], "scenes": scenes(str(got[0]), "شروع آسان است.", "همین امروز شروع کنید.", visual="A woman stirs yogurt in a kitchen")}
        video_script.validate_video_script(parsed, 5, product=SERVICE, language="fa", objective="یک عادتِ کوچک برای پیوسته ماندنِ تمرین", tips=got)
        self.assertIn("An Iranian man in a plain t-shirt and long trousers stretches gently on a yoga mat in his living room", parsed["scenes"][0]["visual_prompt"])
        self.assertIn("yogurt", parsed["scenes"][1]["visual_prompt"])

    def test_the_service_rule_has_no_ready_scene_to_copy(self):
        rule = video_script._people_rule(True)
        self.assertNotIn("running shoes", rule)
        self.assertNotIn("squat", rule)


@mock.patch("apps.shoot.plan.is_service", lambda product: product is SERVICE)
class NewsPictureTests(SimpleTestCase):
    """صحنهٔ خبر رشتهٔ همان خبر را نشان می‌دهد."""

    ROW = {"title": "تیم ملی والیبالِ ایران به نیمه‌نهایی رسید", "summary": "", "publisher": "ایسنا", "topic": "sport"}

    def test_volleyball_news_shows_a_volleyball_hall(self):
        parsed = {"concept": "خبر", "cta": "ذخیره کنید.", "scenes": scenes("به گزارشِ ایسنا، تیم ملی والیبال به نیمه‌نهایی رسید.", "هر روز ده دقیقه تمرین کنید.", "ذخیره کنید.",
                                                                          visual="A man ties his running shoes in a park")}
        video_script.validate_video_script(parsed, 5, product=SERVICE, language="fa", objective="خبرِ ورزشیِ روز", news=[self.ROW])
        self.assertIn("volleyball", parsed["scenes"][0]["visual_prompt"])
        self.assertNotIn("volleyball", parsed["scenes"][1]["visual_prompt"])

    def test_two_news_items_each_name_their_source(self):
        """فیلم‌نامهٔ ۴۳ اباوان: خبرِ بیمهٔ ذرت بی‌منبع گفته شد و خبرِ دوم با منبع."""
        rows = [{"title": "سقفِ بیمهٔ ذرتِ دانه‌ای افزایش یافت", "summary": "", "publisher": "مهر"}, {"title": "با محصولاتِ قابلِ کشت در زمستان آشنا شوید", "summary": "", "publisher": "فودپرس"}]
        got = [{"narration": "سقف بیمه ذرت دانه‌ای افزایش یافت.", "duration": 5}, {"narration": "به گزارشِ فودپرس، با محصولات قابل کشت در زمستان آشنا شوید.", "duration": 5},
               {"narration": "برای استعلام قیمت تماس بگیرید.", "duration": 5}]
        video_script._tell_news(got, rows)
        self.assertEqual([s["narration"] for s in got], ["به گزارشِ مهر، سقف بیمه ذرت دانه‌ای افزایش یافت.", "به گزارشِ فودپرس، با محصولات قابل کشت در زمستان آشنا شوید.", "برای استعلام قیمت تماس بگیرید."])

    def test_a_right_picture_stays_and_an_unknown_subject_is_left_alone(self):
        from services.research import news

        self.assertEqual(news.picture_of(self.ROW, "a volleyball flying over the net"), "")
        self.assertIn("arena", news.picture_of({"title": "کاروانِ ورزشِ ایران راهی شد"}, "a man"))
        for title, seen in (("تیم ملی اسنوکر ایران بر بام آسیا ایستاد", "snooker"), ("استقلال قهرمان ششمین دوره لیگ هاکی روی یخ زنان شد", "ice hockey"),
                            ("محصولات قابل کشت در زمستان؛ راهنمای کشت زمستانه در ایران", "crop field"), ("شناگران ایران رکورد زدند", "swimming pool")):
            self.assertIn(seen, news.picture_of({"title": title, "summary": "شناخت و آشنایی با درخت"}, "a man"), title)
        self.assertEqual(news.picture_of({"title": "توصیه‌های اورژانس برای آلودگی هوا", "summary": "کنار درخت بمانید"}, "a man"), "")
        self.assertIn("racing bicycles", news.picture_of({"title": "قهرمانی سپاهان در لیگ برتر ترای‌اتلون باشگاه‌های کشور"}, "a man"))
        self.assertIn("wheat", news.picture_of({"title": "خریدِ تضمینیِ گندم آغاز شد"}, "a man"))
        self.assertEqual(news.picture_of({"title": "نرخِ ارز تغییر کرد"}, "a man"), "")


class ForeignLettersTests(SimpleTestCase):
    """«چغر» یک بار با حرفِ روسی نوشته شد (فیلم‌نامهٔ ۳۴)."""

    def test_russian_letters_inside_a_persian_word_become_persian(self):
        self.assertEqual(native_letters("با \u0427غر تمرین کنید."), "با چغر تمرین کنید.")
        self.assertEqual(native_letters("خواب \u0438 تغذیه"), "خواب و تغذیه")

    def test_chinese_glued_to_persian_goes_away(self):
        self.assertEqual(native_letters("این پمپ 高品质 است."), "این پمپ است.")
        self.assertEqual(native_letters("تمرینِ训练 روزانه"), "تمرینِ روزانه")

    def test_other_languages_and_clean_text_stay(self):
        for text in ("Привет, мир", "高品质 pump", "چغر، 3/4 اینچ — USB‌ها", "", "قیمت: ۱۲٬۰۰۰ تومان"):
            self.assertEqual(native_letters(text), text)

    def test_every_model_answer_passes_through_it(self):
        from services.ai.ollama import strip_reasoning

        self.assertEqual(strip_reasoning('<think>x</think>{"a": "با \u0427غر"}'), '{"a": "با چغر"}')


class WholeListTests(SimpleTestCase):
    """«سه حرکت» یعنی هر سه، با دستورِ کامل (کپشن‌های ۹۴ و ۹۵ چغر)."""

    def test_every_promised_move_is_told_in_full(self):
        from apps.content import caption_rules as rules
        three = moves.for_objective("سه حرکتِ گرم کردن پیش از تمرین", 3, "بدن‌سازی", seed=3)
        self.assertEqual(len(three), 3)
        for text in ("قبل از تمرین، بدن‌تان را گرم کنید. این سه حرکت ساده را انجام بدهید: دایره زدن دست‌ها، حرکت پا به دیوار، و گرد و صاف کردن کمر. با بدن گرم، تمرین بهتر! 💪\n\n• چهار دست‌وپا بمانید و کمر را ۸ بار آرام گرد و صاف کنید.",
                     "قبل از شروع تمرین، حتماً بدن‌تان را گرم کنید.", "گرم کردن وقتِ زیادی نمی‌خواهد.\n• دست‌ها\n• پاها\nاین پست را ذخیره کنید تا یادتان بماند."):
            out = rules.tell_moves(text, three)
            self.assertTrue(all(f"• {m}" in out for m in three), out)
            self.assertEqual(out.count("• "), 3, out)
            self.assertNotIn("دیوار، و گرد", out)
        self.assertTrue(rules.tell_moves("گرم کردن وقتِ زیادی نمی‌خواهد.\nاین پست را ذخیره کنید تا یادتان بماند.", three).endswith("یادتان بماند."))
        self.assertTrue(rules.tell_moves("این سه حرکت را انجام بدهید: دست، پا، کمر. با بدنِ گرم، تمرین بهتر!", three).startswith("این سه حرکت را انجام بدهید:\n• "))


class WordsThatLookLikeTipsTests(SimpleTestCase):
    """واژه‌ای که درونِ واژهٔ دیگر است، سفارشِ نکته نیست؛ عددِ ساختگی هم گفته نمی‌شود."""

    def test_when_is_not_a_step_and_sale_is_not_a_method(self):
        from apps.content import caption_rules as rules
        for objective in ("آبیاریِ یکنواختِ مزرعه هنگامِ صبح؛ دعوت به استعلامِ قیمت", "افزایشِ فروش", "معرفیِ فروشگاه", "روشناییِ گلخانه"):
            self.assertFalse(rules.wants_tips(objective), objective)
        for objective in ("سه گام تا شروع", "روشِ نگهداری", "روش‌های آبیاری", "یک عادتِ کوچک", "سه حرکتِ کششی", "پنج نکتهٔ مهم"):
            self.assertTrue(rules.wants_tips(objective), objective)

    def test_an_invented_pressure_is_a_claim_and_a_count_is_not(self):
        from apps.content import caption_rules as rules
        facts = rules.normalize("آبپاش سایز ۱ ۱/۲ اینچ وزن ۲ کیلوگرم عملکرد در فشارهای پایین")
        for text in ("فشار آب را با تنظیم کننده روی آبپاش، دقیقاً روی ۲٫۵ بار تنظیم کنید.", "فشار را بین ۲ تا ۳ بار نگه دارید.", "فشارِ کار ۲.۵ بار است."):
            self.assertTrue(rules.claim_problem(text, facts), text)
        for text in ("فشارِ آب را هفته‌ای ۲ بار بررسی کنید.", "فشار را روزی ۳ بار در هفتهٔ اول نگاه کنید.", "نازل را ماهی ۲ بار بشویید."):
            self.assertEqual(rules.claim_problem(text, facts), "", text)


class LastSceneInvitesTests(SimpleTestCase):
    """صحنهٔ آخرِ فیلم دعوت دارد، حتی اگر مدل آن را با یک نکته بسته باشد (فیلم‌نامهٔ ۴۸ چغر)."""

    CTA = "همین امروز چغر را امتحان کنید!"

    def test_a_tip_with_a_command_is_not_an_invitation(self):
        rows = scenes("به گزارشِ ورزش سه: تیمِ ملی قهرمان شد.", "بعد از هر تمرین سنگین، حداقل یک ساعت استراحت کنید.",
                      "برنامهٔ تمرینی خود را در یک دفترچه یادداشت کنید و به آن عمل کنید.")
        self.assertTrue(video_script._say_the_invitation(rows, self.CTA, [], "خبرِ ورزشیِ روز و یک نکتهٔ تمرینی برای باشگاه", SERVICE))
        self.assertIn(self.CTA, rows[-1]["narration"])

    def test_three_moves_and_the_ordered_invitation(self):
        """فیلم‌نامهٔ ۵۳ چغر: سه حرکت هر سه صحنه را پر کرد و «دعوت به ذخیرهٔ پست» گفته نشد."""
        order, last = "سه حرکتِ کششی بعد از تمرین؛ دعوت به ذخیرهٔ پست", "یک دست را جلوی سینه بیاورید و ۲۰ ثانیه با دستِ دیگر نگهش دارید."
        rows = scenes("بایستید، مچِ یک پا را از پشت بگیرید و پاشنه را ۳۰ ثانیه به باسن نزدیک کنید.",
                      "ساعد را به چهارچوبِ در تکیه دهید و سینه را ۳۰ ثانیه آرام جلو بدهید.", last)
        self.assertTrue(video_script._say_the_invitation(rows, self.CTA, [], order, SERVICE))
        self.assertEqual(rows[-1]["narration"], last + " این پست را ذخیره کنید.")
        self.assertEqual(rows[-1]["duration"], 6)
        self.assertEqual(rows[0]["duration"], 5)
        rows = scenes("یک", "دو", " ".join([last] * 2))                 # جمله‌ای که با یک ثانیه بیشتر هم جا نمی‌شود دست نمی‌خورد
        self.assertEqual(video_script._say_the_invitation(rows, self.CTA, [], order, SERVICE), "")

    def test_a_real_invitation_and_a_promised_third_tip_stay(self):
        rows = scenes("هر شب ساعتِ تمرینِ فردا را بنویسید.", "برای شروع، چغر را امتحان کنید.")
        self.assertEqual(video_script._say_the_invitation(rows, self.CTA, [], "یک عادت", SERVICE), "")
        rows = scenes("هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید.", "بعد از هر جلسه دو دقیقه حالِ بدنتان را یادداشت کنید.",
                      "برنامهٔ تمرینی خود را در یک دفترچه یادداشت کنید و به آن عمل کنید.")
        video_script._say_the_invitation(rows, self.CTA, [], "سه عادت برای شروع", SERVICE)
        self.assertIn("دفترچه", rows[-1]["narration"])
