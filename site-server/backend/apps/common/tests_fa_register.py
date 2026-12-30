"""آزمونِ `apps.common.fa_register`: یک‌لحن‌کردنِ متنِ فارسی (از کپشن‌های واقعیِ ۱۴۰۵/۱۰/۰۵)."""
from django.test import SimpleTestCase

from . import fa_register as fr


class RegisterTests(SimpleTestCase):
    """تبدیلِ محاوره‌ای به معیار: درست، تکرارپذیر، بی‌آسیب به واژه‌های هم‌شکل."""

    def test_spoken_caption_becomes_written(self):
        """جمله‌های واقعیِ کپشنِ چغر."""
        for spoken, written in (
            ("می‌خواید عادتِ تمرین رو بسازید؟ چغر بهتون کمک می‌کنه.", "می‌خواهید عادتِ تمرین را بسازید؟ چغر به شما کمک می‌کند."),
            ("در برنامه‌ی روزانه‌تون بگنجونید و سطح تمرین‌هاتون رو بالا ببرید.", "در برنامه‌ی روزانه‌تان بگنجانید و سطح تمرین‌هایتان را بالا ببرید."),
            ("هدف‌های کوچیک تعیین کنید و هر روز یه قدم جلو برید تا بدنتون ترمیم بشه.", "هدف‌های کوچک تعیین کنید و هر روز یک قدم جلو برید تا بدنتان ترمیم بشود."),
            ("نمی‌شه، نمی‌تونن، می‌ذارید، میده و می‌گن", "نمی‌شود، نمی‌توانند، می‌گذارید، می‌دهد و می‌گویند"),
            ("آیا می‌دونید چقدر می‌تونه تو ایجاد عادت کمک کنه؟", "آیا می‌دانید چقدر می‌تواند در ایجاد عادت کمک کند؟"),
        ):
            self.assertEqual(fr.to_written(spoken), written)
            self.assertEqual(fr.to_written(written), written)

    def test_words_that_only_look_spoken_stay(self):
        """ستون، بتون، زیتون، «رو به رشد»، آفتِ «کنه»، پیوند و هشتگ دست نمی‌خورند."""
        for text in ("ستونِ بتون و باغِ زیتون رو به رشد است.", "کنه آفتِ گلخانه است؛ سمِ ضد کنه بخرید.", "رو به رو", "https://wa.me/98912 #رو_به_رو @chagher",
                     "می‌روید، می‌رسید، می‌کنید، می‌شوید، می‌دهید، می‌آید، می‌خوانید", "تو قهرمانِ خودت هستی"):
            self.assertEqual(fr.to_written(text), text)

    def test_glued_is_and_give_become_written(self):
        """کپشنِ چغر (۱۲/۲۶): «مهمه»، «ضروریه»، «اهداف‌تانِ.»، «رو به تمرین اختصاص بدید»؛ «لازمهٔ» و «رو به رشد» می‌مانند."""
        for spoken, written in (("استراحت هم مهمه! 😴", "استراحت هم مهم است! 😴"), ("ریکاوری ضروریه.", "ریکاوری ضروری است."), ("رسیدن به اهداف‌تانِ. با", "رسیدن به اهداف‌تان است. با"),
                                ("یک زمان مشخص رو به تمرین اختصاص بدید", "یک زمان مشخص را به تمرین اختصاص بدهید"), ("لازمهٔ پیشرفت و بازارِ رو به رشد", "لازمهٔ پیشرفت و بازارِ رو به رشد"),
                                ("هدف‌تانِ بزرگ", "هدف‌تانِ بزرگ")):
            self.assertEqual(fr.to_written(spoken), written)

    def test_only_a_mixed_caption_is_changed(self):
        """متنِ یک‌دستِ محاوره‌ای انتخابِ خودِ کانال است؛ متنِ دولحنه معیار می‌شود."""
        same = {"short": "تمرینت رو ثبت کن!", "long": "اگه یه روز نشد، فرداش بیا."}
        self.assertFalse(fr.mixed(*same.values()))
        self.assertIs(fr.unify(same), same)
        out = fr.unify({"short": "تمرین رو ثبت کنید", "long": "این عادت به سبکِ زندگی تبدیل می‌شود."})
        self.assertEqual(out["short"], "تمرین را ثبت کنید")


class RealCaptionTests(SimpleTestCase):
    """کپشن‌های واقعیِ ۱۰/۰۵: هشتگِ چسبیده، لحنِ دوگانه، هشدارِ بی‌جای «ناتمام»."""

    def test_tags_in_one_cell_are_split(self):
        """«آبپاش_#_ABAone_#_GearDriveSprinkler_#آبیاری» چهار هشتگ است، نه یکی."""
        from apps.content import caption_rules, hashtags

        self.assertEqual(hashtags.parse(["آبپاش_#_ABAone_#_GearDriveSprinkler_#آبیاری_#کشاورزی"]), ["آبپاش", "ABAone", "GearDriveSprinkler", "آبیاری", "کشاورزی"])
        self.assertEqual(hashtags.parse(["#چغر", "برنامه ورزشی", "#_"]), ["#چغر", "برنامه ورزشی", "#_"])
        self.assertEqual(caption_rules.clean_hashtags(["#آبپاش #آبیاری #آبپاش"], 8), ["آبپاش", "آبیاری"])

    def test_a_mixed_caption_leaves_the_model_in_one_register(self):
        """خروجیِ `validate_captions` دیگر «می‌کنه» و «می‌شود» را با هم ندارد و هشدار نمی‌گیرد."""
        from types import SimpleNamespace

        from apps.content import caption_guard
        from services.ai.prompts import captions

        item = {"platform": "TELEGRAM", "short": "عادت‌سازی با چغر", "medium": "می‌خواید عادتِ تمرین رو بسازید؟ چغر بهتون کمک می‌کنه.", "cta": "همین حالا ثبت‌نام کنید",
                "long": "تمرینِ منظم به مرورِ زمان به سبکِ زندگی تبدیل می‌شود. بدن برای ترمیم به زمان نیاز دارد.", "hashtags": ["چغر"]}
        parsed = {"captions": [item]}
        captions.validate_captions(parsed, {"TELEGRAM"}, strict=False)
        out = parsed["captions"][0]
        self.assertEqual(out["medium"], "می‌خواهید عادتِ تمرین را بسازید؟ چغر به شما کمک می‌کند.")
        row = SimpleNamespace(short_text=out["short"], medium_text=out["medium"], long_text=out["long"], cta=out["cta"], hashtags=out["hashtags"])
        self.assertNotIn("register_mix", {w["code"] for w in caption_guard.check(row)})

    def test_a_text_that_ends_with_a_contact_is_complete(self):
        """متنی که با پیوندِ واتساپ، شناسه یا شماره تمام می‌شود ناتمام نیست."""
        from types import SimpleNamespace

        from apps.content import caption_guard

        body = "این آبپاش با چرخشِ نرم و بی‌ضربه برای مزرعه و باغ ساخته شده است و در فشارِ پایین هم خوب کار می‌کند. " * 2 + "برای قیمت پیام بدهید: "
        for tail, bad in (("https://wa.me/989120000000", False), ("@abaone", False), ("۰۲۱ ۱۲۳۴۵۶۷۸", False), ("abaone.net", False), ("و همچنین", True)):
            row = SimpleNamespace(short_text="", medium_text="", long_text=body + tail, cta="", hashtags=[])
            self.assertEqual("truncated" in {w["code"] for w in caption_guard.check(row)}, bad, tail)

    def test_spoken_past_and_transform_verbs(self):
        """«می‌دونستید … متحول کنه؟» کنارِ «می‌تواند» (کپشنِ ۸۴ چغر)؛ «کنه»ی گیاه دست نمی‌خورد."""
        text = "می‌دونستید یک کم تنفسِ عمیق می‌تواند تمرینتان را متحول کنه؟"
        self.assertTrue(fr.mixed(text))
        self.assertEqual(fr.to_written(text), "می‌دانستید کمی تنفسِ عمیق می‌تواند تمرینتان را متحول کند؟")
        self.assertEqual(fr.to_written("نمی‌تونستن بیایند"), "نمی‌توانستند بیایند")
        self.assertEqual(fr.to_written("برنامه‌ریزی را آسون کنید"), "برنامه‌ریزی را آسان کنید")
        self.assertEqual(fr.to_written("کنه را با آب بشویید"), "کنه را با آب بشویید")


class OneSpokenVerbTests(SimpleTestCase):
    def test_one_spoken_verb(self):
        """کپشنِ ۹۸ اباوان: یک «خشک نشن» وسطِ متنِ معیار."""
        from apps.common import fa_register

        text = "با این سه نکته آبپاش را در برابرِ سرما محافظت کنید؛ کمی روغن روی اتصالات بزنید تا قطعات خشک نشن."
        self.assertTrue(fa_register.unify({"a": text})["a"].endswith("تا قطعات خشک نشوند."))
        self.assertEqual(fa_register.unify({"a": "تا خسته نشن"})["a"], "تا خسته نشن")          # متنِ یک‌دستِ محاوره‌ای می‌ماند

    def test_spoken_breakfast(self):
        """کپشنِ ۱۰۱ چغر: «صبحونه خوردین؟» بالای متنِ معیار؛ «شیرین» و «آخرین» فعل نیستند."""
        from apps.common import fa_register

        out = fa_register.unify({"a": "صبحونه خوردین؟ یک هدفِ کوچک تعیین کنید؛ سپاسگزاری هم مهم است."})["a"]
        self.assertTrue(out.startswith("صبحانه خوردید؟"))
        self.assertEqual(fa_register.to_written("آخرین میوهٔ شیرین را بچینید"), "آخرین میوهٔ شیرین را بچینید")

    def test_the_verb_stays_with_the_reader(self):
        """وسطِ حرف زدن با «شما» فعل سوم‌شخص نمی‌شود؛ جمله‌ای که فاعل دارد دست نمی‌خورد (کپشنِ واقعیِ چغر، ۱۴۰۵/۱۰/۰۹)."""
        from apps.common import fa_register

        bad = "چغر به شما کمک می‌کند تا یک برنامهٔ منظم داشته باشید. با ایجاد عادت‌های درست و رعایت نظم روزانه، به اهداف ورزشی خود نزدیک‌تر خواهند شد. برای شروع، یک برنامه بسازید!"
        self.assertEqual(fa_register.reader_verb(bad), bad.replace("خواهند شد", "خواهید شد"))
        self.assertEqual(fa_register.unify({"a": bad})["a"], bad.replace("خواهند شد", "خواهید شد"))
        for good in ("برنامه به شما کمک می‌کند. ورزشکارها با تمرین، به اهداف خود نزدیک‌تر خواهند شد.", "به شما کمک می‌کند. با این روش کاربران به هدف خود خواهند رسید.",
                     "شما برنامه می‌سازید. در باشگاه، اعضا به هدف خود خواهند رسید.", "بدون هدف، تمرین‌ها بی‌نتیجه خواهند بود."):
            self.assertEqual(fa_register.reader_verb(good), good)
