"""آزمونِ تصحیحِ املای گفتارِ شنیده‌شده (`services.editing.heard`) و بریدنِ خطِ زیرنویس."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from services.editing import captions, heard


def spoken(text: str, step: float = 0.4) -> list[dict]:
    """هر واژه با زمانِ پشتِ هم."""
    return [{"w": w, "s": round(i * step, 3), "e": round((i + 1) * step, 3)} for i, w in enumerate(text.split())]


def answers(text):
    """مدلی که همیشه همین متن را می‌دهد."""
    return lambda store, **kw: ({"text": text}, {})


def said(words) -> str:
    """متنِ واژه‌ها."""
    return " ".join(w["w"] for w in words)


class RepairTests(SimpleTestCase):
    """پیشنهادِ هم‌صدا پذیرفته می‌شود و عوض شدنِ حرف نه."""

    def test_same_sounding_words_are_spelled_right_and_keep_their_time(self):
        """ویدیوی اباوان (۱۴۰۵/۱۰/۰۵): «موزره باقو و گل خانه»."""
        words = spoken("آبیاری برای موزره باقو و گل خانه")
        out, ok = heard.repair(words, ask=answers("آبیاری برای مزرعه، باغ و گلخانه."))
        self.assertTrue(ok)
        self.assertEqual(said(out), "آبیاری برای مزرعه، باغ و گلخانه.")
        self.assertEqual((out[0]["s"], out[-1]["e"]), (words[0]["s"], words[-1]["e"]))
        self.assertEqual(out[2]["s"], words[2]["s"])
        self.assertTrue(all(a["e"] <= b["s"] + 0.001 and a["s"] <= a["e"] for a, b in zip(out, out[1:])))

    def test_split_and_joined_words(self):
        """ویدیوی چغر: «شروع را یگانست» دو واژه بود و سه واژه می‌شود."""
        out, _ = heard.repair(spoken("شروع را یگانست بدون کارت اولین برنامهات را بساز"), ask=answers("شروع رایگان است، بدون کارت. اولین برنامه‌ات را بساز."))
        self.assertEqual(said(out), "شروع رایگان است، بدون کارت. اولین برنامه‌ات را بساز.")

    def test_another_word_a_new_word_and_a_new_number_are_refused(self):
        """مدل حق ندارد حرفِ گوینده را عوض کند."""
        words = spoken("قیمت این کالا 250 تومان شد")
        out, _ = heard.repair(words, ask=answers("قیمت ویژهٔ این محصول 350 تومان شد"))
        self.assertEqual(said(out), "قیمت این کالا 250 تومان شد")
        out, _ = heard.repair(words, ask=answers("قیمت این کالا ۲۵۰ تومان شد"))
        self.assertEqual(said(out), "قیمت این کالا ۲۵۰ تومان شد")

    def test_the_meaning_is_never_turned_around(self):
        """نفی و زمانِ فعل با یک حرف عوض می‌شود؛ پیشنهادِ مدل پذیرفته نیست، ولی غلطِ کنارش درست می‌شود."""
        out, _ = heard.repair(spoken("این آبپاش زنگ نمی‌زند و گارانتی ندارد و استلام می‌شود"), ask=answers("این آبپاش زنگ می‌زند و گارانتی دارد و استعلام می‌شد."))
        self.assertEqual(said(out), "این آبپاش زنگ نمی‌زند و گارانتی ندارد و استعلام می‌شود")
        out, _ = heard.repair(spoken("کارر نمی کند"), ask=answers("کار می‌کند"))
        self.assertEqual(said(out), "کار نمی کند")

    def test_a_dropped_part_stays_as_it_was_heard(self):
        """خلاصه کردنِ متن پذیرفته نیست."""
        out, _ = heard.repair(spoken("سلام به همه امروز آبپاش داریم"), ask=answers("سلام به همه."))
        self.assertEqual(said(out), "سلام به همه. امروز آبپاش داریم")

    def test_the_shops_slogan_is_written_its_own_way(self):
        """ویدیوی چغر (۱۲/۲۶): «با چقره چقره ترشو» ⇐ مدل «چغر ترشبو» نوشت؛ شعارِ ثبت‌شده بی‌حدس می‌نشیند و واژهٔ پیش از آن می‌ماند."""
        words = spoken("اولین برنامه را بساز با چغر چغر ترشبو.")
        out, n = heard.own_spelling(words, ["با چغر چغر تر شو"])
        self.assertEqual((said(out), n), ("اولین برنامه را بساز با چغر چغر تر شو.", 1))
        self.assertEqual((out[0]["s"], out[-1]["e"]), (words[0]["s"], words[-1]["e"]))
        self.assertEqual(heard.own_spelling(out, ["با چغر چغر تر شو"])[1], 0)
        other = spoken("با چغر برنامه را زودتر بنویس")
        self.assertEqual(said(heard.own_spelling(other, ["با چغر چغر تر شو"])[0]), said(other))

    def test_the_time_follows_the_sound_not_the_count(self):
        """«را یگانست» و «رایگان است» هر دو دو واژه‌اند ولی مرزِ زمانشان یکی نیست."""
        old = [{"w": "را", "s": 0.5, "e": 0.66}, {"w": "یگانست", "s": 0.66, "e": 1.18}]
        out, _ = heard.apply_text(old, "رایگان است")
        self.assertEqual(said(out), "رایگان است")
        self.assertGreater(out[0]["e"], 0.85)

    def test_no_model_no_persian_or_too_long_leaves_the_words(self):
        """خاموش بودنِ مدلِ متن زیرنویس را نمی‌اندازد."""
        words = spoken("سلام دنیا")

        def broken(store, **kw):
            """مدلِ خراب."""
            raise RuntimeError("off")

        self.assertEqual(heard.repair(words, ask=broken), (words, False))
        self.assertEqual(heard.repair(words, ask=lambda s, **k: (None, {"error": "x"})), (words, False))
        english = spoken("hello world")
        self.assertEqual(heard.repair(english, ask=answers("سلام")), (english, False))
        self.assertEqual(heard.repair([], ask=answers("سلام")), ([], False))

    def test_the_shop_and_its_audience_are_told_to_the_model(self):
        """نامِ کالاها و مخاطبِ فروشگاه در پرسش هست."""
        seen = {}

        def ask(store, prompt="", **kw):
            """پرسش را نگه می‌دارد."""
            seen["prompt"] = prompt
            return {"text": "سلام دنیا"}, {}

        store = SimpleNamespace(description="تولیدکنندهٔ آبپاش", target_audience="باغداران")
        with patch.object(heard, "shop_words", return_value=["اباوان", "رایزر"]):
            heard.repair(spoken("سلام دنیا"), store=store, ask=ask)
        for word in ("اباوان، رایزر", "باغداران", "سلام دنیا"):
            self.assertIn(word, seen["prompt"])

    def test_hint_is_short(self):
        """راهنمای مدلِ شنیدن از اندازه نمی‌گذرد."""
        with patch.object(heard, "shop_words", return_value=["آبپاش بزرگ"] * 60):
            self.assertLessEqual(len(heard.hint(object())), 300)


class LineTests(SimpleTestCase):
    """خطِ زیرنویس روی «و» و «برای» تمام نمی‌شود و نقطهٔ آخرِ خط روی تصویر نمی‌آید."""

    def test_a_joining_word_moves_to_the_next_line(self):
        """«شیرآلات و | گلخانه» ⇐ «شیرآلات | و گلخانه»."""
        groups = captions.group_words(spoken("آبپاش اتصالات شیرآلات و گلخانه مزرعه"), max_words=4)
        self.assertEqual([g["text"] for g in groups], ["آبپاش اتصالات شیرآلات", "و گلخانه مزرعه"])
        self.assertEqual(sum(len(g["words"]) for g in groups), 6)

    def test_a_line_breaks_at_the_comma_and_never_starts_with_ra(self):
        """«شروع رایگان است، بدون کارت | اعتباری …» ⇐ خط سرِ ویرگول می‌شکند؛ «را» از واژهٔ پیش جدا نمی‌شود."""
        groups = captions.group_words(spoken("شروع رایگان است، بدون کارت اعتباری. اولین و بهترین برنامه را بساز"), max_words=4)
        self.assertEqual([g["text"] for g in groups], ["شروع رایگان است،", "بدون کارت اعتباری.", "اولین و بهترین", "برنامه را بساز"])

    def test_a_pause_keeps_the_word_where_it_was_said(self):
        """بعد از مکثِ بلند، واژه به خطِ بعد نمی‌رود."""
        words = spoken("آبپاش اتصالات و")
        words.append({"w": "شیرآلات", "s": 5.0, "e": 5.5})
        self.assertEqual([g["text"] for g in captions.group_words(words)], ["آبپاش اتصالات و", "شیرآلات"])

    def test_the_full_stop_is_not_painted(self):
        """«بساز.» روی تصویر «بساز» است؛ «؟» می‌ماند."""
        clips = captions.caption_clips(captions.group_words(spoken("اولین برنامه را بساز. چطور؟")))
        self.assertEqual([c["text"] for c in clips], ["اولین برنامه را بساز", "چطور؟"])
        self.assertEqual(clips[0]["words"][-1]["w"], "بساز")


class SizeTests(SimpleTestCase):
    """زیرنویس دو خط می‌ماند و بالای نوارِ پایینِ شبکه می‌نشیند."""

    def test_two_lines_at_most_in_a_vertical_frame(self):
        """ویدیوی چغر: سه خطِ درشت تا ۹۰٪ِ قاب آمده بود."""
        from services.editing import titles
        from services.editing.director.tools import CAPTION_STYLES

        text = "شروع رایگان است، بدون کارت اعتباری اولین برنامه‌ات را بساز و همین امروز با چغر شروع کن"
        for name, look in CAPTION_STYLES.items():
            style = look["style"]
            clips = captions.caption_clips(captions.group_words(spoken(text), fits=captions.lines_fit(style, 1080, 1920)), style={**style, "y": captions.safe_y(style, 0.22)})
            self.assertEqual(sum(len(c["words"]) for c in clips), len(text.split()), name)
            for c in clips:
                g = titles._geometry(c, 1080, 1920)
                self.assertLessEqual(titles.estimate_lines(c["text"], g["em"], g["wrap"], g["font"]), 2, (name, c["text"]))
                self.assertLessEqual((g["y"] + g["block_h"] / 2) / 1920, 0.79, name)

    def test_a_wide_frame_keeps_one_long_line(self):
        """قابِ افقی جا دارد؛ خط بی‌دلیل کوتاه نمی‌شود."""
        fits = captions.lines_fit({"size": 6.4, "font": "vazir_black"}, 1920, 1080)
        self.assertEqual([g["text"] for g in captions.group_words(spoken("آبپاش اتصالات شیرآلات گلخانه"), fits=fits)], ["آبپاش اتصالات شیرآلات گلخانه"])


class NameTests(SimpleTestCase):
    """نامِ گونه و ریتمِ خواسته‌شده با خودِ ویدیو می‌خواند."""

    def test_a_calm_talking_video_is_not_called_fast(self):
        """ویدیوی گفتاری با «موسیقیِ ملایم»."""
        from services.editing.director import recipes

        self.assertEqual(recipes.variant_title({"recipe": "polish", "pace": "slow", "pace_explicit": True}, "a"), "زیرنویسِ درشت")
        self.assertEqual(recipes.variant_title({"recipe": "sale", "pace_explicit": False}, "a"), recipes.VARIANTS["a"]["title"])

    def test_a_verb_is_not_a_tempo(self):
        """«جذب کند» ریتمِ کند نیست و «تندرستی» ریتمِ تند."""
        from services.editing.director import brief

        for text, pace in (("ویدیویی که مشتری را جذب کند", ""), ("دربارهٔ تندرستی حرف بزن", ""), ("ریتم تند باشد", "fast"), ("تدوین را کند کن", "slow"), ("موسیقیِ ملایم", "slow")):
            self.assertEqual(brief.parse_prompt(text)["pace"] or "", pace, text)


class MusicTests(SimpleTestCase):
    """آهنگِ زیرِ ویدیو با ضربی گفته می‌شود که شنیده می‌شود."""

    def test_a_double_counted_tempo_is_told_as_it_is_felt(self):
        """آهنگِ آرامِ اباوان «ضرب‌آهنگ ۱۶۲» خوانده می‌شد."""
        from services.editing import music_match as m

        self.assertEqual([m.felt_bpm(b, 60, 95) for b in (162, 72, 45, 120)], [81, 72, 90, 60])
        track = m.describe_track("audio:1", "آرام", bpm=162, energy=0.3, duration=60)
        self.assertIn("ضرب‌آهنگ 81", m.score(track, m.target_for(pace="slow", speech_share=0.8), need_seconds=20)[1])


class HintTests(SimpleTestCase):
    """نام‌های فروشگاه فقط به عاملی فرستاده می‌شود که آن را می‌شناسد."""

    def test_only_a_new_agent_gets_the_hint(self):
        """عاملِ قدیمی همان درخواستِ قدیمی را می‌گیرد."""
        new = SimpleNamespace(capabilities={"asr_models": ["large-v3-turbo"], "asr_hint": True})
        old = SimpleNamespace(capabilities={"asr_models": ["large-v3-turbo"]})
        with patch.object(heard, "hint", return_value="چغر"):
            self.assertEqual(captions.whisper_payload([new], "fa", object())["hint"], "چغر")
            self.assertNotIn("hint", captions.whisper_payload([new, old], "fa", object()))
            self.assertNotIn("hint", captions.whisper_payload([new], "en", object()))
            self.assertNotIn("hint", captions.whisper_payload([new], "fa", None))
