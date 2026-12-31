"""آزمونِ «گوش»ِ سمتِ سایت: چه چیزی برای شنیدن فرستاده می‌شود، پاسخ چطور خوانده می‌شود، و هشدار به کجا می‌رسد (بی دیتابیس)."""
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from services.audio import listen, narration, node_audio, tts


def job(heard=None):
    """کارِ تمام‌شده با آنچه شنیده شد."""
    return SimpleNamespace(result={"meta": {"heard": heard} if heard else {}})


class WhatIsSent(SimpleTestCase):
    """`check`ِ کار."""

    def test_the_wanted_text_has_no_marks_and_the_other_spelling_is_offered(self):
        """متنی که باید شنیده شود بی اعراب است و نوشتهٔ دیگر برای برداشتِ دوباره می‌رود."""
        check = listen.check_for("معنی عالی است", "معنی عالی است")
        self.assertNotRegex(check["want"], "[\u064b-\u0652]")
        self.assertIn("عالی", check["want"])
        self.assertEqual(check["takes"], 3)
        self.assertNotIn("معنی عالی است", check["alts"])

    def test_numbers_are_expected_as_words(self):
        """عدد همان‌طور که گفته می‌شود انتظار می‌رود."""
        self.assertIn("دویست", listen.check_for("قیمت ۲۰۰ تومان", "قیمت دویست تومان")["want"])

    def test_long_text_is_heard_once_and_english_not_at_all(self):
        """متنِ بلند فقط شنیده می‌شود؛ انگلیسی و خالی نه."""
        self.assertEqual(listen.check_for("سلام دوستان. " * 90, "x")["takes"], 1)
        self.assertEqual(listen.takes_for("ا" * 500), 2)
        self.assertIsNone(listen.check_for("hello", "hello", language="en"))
        self.assertIsNone(listen.check_for("  ", ""))


class WhatComesBack(SimpleTestCase):
    """خواندنِ پاسخِ سیستمِ پردازش."""

    def test_old_agent_and_missing_model_mean_none(self):
        """عاملِ قدیمی یا نبودِ مدلِ شنیدن چیزی را خراب نمی‌کند."""
        for j in (None, job(), job({"score": None}), SimpleNamespace(result=None), job({"score": "x"})):
            self.assertIsNone(listen.heard_of(j))
        self.assertEqual(listen.warning(None), "")

    def test_the_word_times_come_back_clean(self):
        """زمانِ واژه‌ها از پاسخِ کار خوانده می‌شود؛ ردیفِ خراب کنار می‌رود و عاملِ قدیمی چیزی ندارد."""
        rows = [{"w": "سلام", "s": 0.1, "e": 0.5}, {"w": "", "s": 1, "e": 2}, {"w": "x", "s": 3, "e": 1}, {"w": "y"}, {"w": "دوست", "s": "0.6", "e": 1}]
        self.assertEqual(listen.clock_of(SimpleNamespace(result={"meta": {"words": rows}})), [{"w": "سلام", "s": 0.1, "e": 0.5}, {"w": "دوست", "s": 0.6, "e": 1.0}])
        self.assertEqual([listen.clock_of(j) for j in (None, job(), SimpleNamespace(result=None))], [[], [], []])

    def test_a_wrong_word_becomes_one_persian_line(self):
        """هشدار نامِ واژه را می‌گوید و راه را نشان می‌دهد."""
        heard = listen.heard_of(job({"takes": 3, "score": 0.81, "wrong": ["کافی"], "heard": "کاشی"}))
        note = listen.warning(heard, "نریشن صحنهٔ ۱")
        self.assertIn("«کافی»", note)
        self.assertIn("تلفظ‌های فروشگاه", note)
        self.assertEqual(listen.warning({**heard, "wrong": []}), "")


class Narration(SimpleTestCase):
    """از گوینده تا هشدارِ صحنه."""

    def test_moss_sends_the_check_and_keeps_what_was_heard(self):
        """گویندهٔ MOSS «گوش» را می‌فرستد و نتیجه را نگه می‌دارد؛ زنجیره هم همان را می‌دهد."""
        with tempfile.TemporaryDirectory() as tmp:
            src, sent = Path(tmp) / "a.wav", {}
            src.write_bytes(b"RIFF" + b"0" * 4000)

            def fake(key, kind, payload, files=None, *, info=None, **kw):
                """به‌جای سیستمِ پردازش."""
                sent.update(payload)
                info["job"] = job({"takes": 2, "score": 0.7, "wrong": ["کشتی"], "heard": "کشتن"})
                return src

            with mock.patch.object(node_audio, "run_and_wait", fake), \
                    mock.patch.object(node_audio, "_require_output", lambda out, name: out):
                chain = tts.ChainTTSProvider([node_audio.NodeMossProvider("arash")])
                chain.synthesize("کشتی آمد", Path(tmp) / "o.wav")
        self.assertIn("want", sent["check"])
        self.assertEqual(chain.last_heard["wrong"], ["کشتی"])

    def test_the_scene_warns_about_the_take_that_was_kept(self):
        """هشدار از برداشتِ برگزیده است."""
        scene = narration.SceneAudio(path=Path("x"))
        narration._note_heard(scene, {"takes": 3, "score": 0.7, "wrong": ["کشتی"], "heard": ""}, "صحنهٔ ۲")
        self.assertEqual(len(scene.warnings), 1)
        self.assertEqual(scene.as_dict()["heard"]["wrong"], ["کشتی"])
        narration._note_heard(scene, None, "صحنهٔ ۳")
        self.assertEqual(len(scene.warnings), 1)


class SayItAgain(SimpleTestCase):
    """«دوباره بگو»: صدای انبارشدهٔ غلط‌دار دیگر برنمی‌گردد."""

    def shelf(self, *rows):
        """انبارِ ساختگی: هر ردیف (چند ثانیه پیش ساخته شده، واژه‌های غلط)؛ خروجی: (make، دانه‌های خواسته‌شده)."""
        from datetime import timedelta

        from django.utils import timezone

        seeds = []

        def make(seed):
            """کارِ بعدیِ انبار؛ سنِ منفی یعنی همین حالا ساخته شد."""
            age, wrong = rows[len(seeds)]
            seeds.append(seed)
            return SimpleNamespace(created_at=timezone.now() - timedelta(seconds=age), result={"meta": {"heard": {"takes": 1, "score": 0.9, "wrong": wrong, "heard": "x"}}})

        return make, seeds

    def test_a_clean_stored_voice_is_reused(self):
        make, seeds = self.shelf((900, []))
        self.assertEqual(listen.heard_of(listen.without_stale_mistakes(make))["wrong"], [])
        self.assertEqual(seeds, [None])

    def test_a_stored_mistake_is_said_again_until_a_fresh_take(self):
        make, seeds = self.shelf((900, ["چغر", "سقف"]), (600, ["چغر", "نظم"]), (-5, []))
        self.assertEqual(listen.heard_of(listen.without_stale_mistakes(make, length=7))["wrong"], [])
        self.assertEqual(len(set(seeds)), 3)

    def test_the_better_one_stays_when_the_fresh_take_is_worse(self):
        make, _ = self.shelf((900, ["چغر"]), (-5, ["چغر", "سقف"]))
        self.assertEqual(listen.heard_of(listen.without_stale_mistakes(make))["wrong"], ["چغر"])

    def test_a_fresh_mistake_is_not_repeated_here(self):
        make, seeds = self.shelf((-5, ["چغر"]))
        listen.without_stale_mistakes(make)
        self.assertEqual(len(seeds), 1)

    def test_a_failed_fresh_take_keeps_the_stored_voice(self):
        make, seeds = self.shelf((900, ["چغر"]))
        self.assertEqual(listen.heard_of(listen.without_stale_mistakes(make))["wrong"], ["چغر"])
        self.assertEqual(len(seeds), 1)
