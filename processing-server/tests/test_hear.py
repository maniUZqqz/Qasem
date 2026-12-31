# -*- coding: utf-8 -*-
"""آزمونِ «گوشِ گوینده» (hear.py): مقایسهٔ آوایی، انتخابِ بهترین برداشت، و این‌که شنیدن هرگز گفتار را نمی‌شکند."""
import os
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import hear  # noqa: E402

FAKE = textwrap.dedent('''
    import json, sys
    print("loading"); print("READY cpu", flush=True)
    for line in sys.stdin:
        r = json.loads(line)
        text = open(r["file"], encoding="utf-8").read()
        words = [{"w": w, "s": float(i), "e": i + 0.5} for i, w in enumerate(text.split())]
        print("HEARD " + json.dumps({"text": text, **({"words": words} if r.get("words") else {})}), flush=True)
''')


class Compare(unittest.TestCase):
    """غلطِ گوینده با غلطِ املاییِ تشخیصِ گفتار فرق دارد."""

    def test_spelling_of_the_recogniser_is_not_a_mistake(self):
        """آزمون: «سبح»، «میخواهم»، «آب پاش» همان واژه‌اند."""
        for want, got in (("هر روز صبح ورزش کن", "هر روز سبح ورزش کن"), ("می‌خواهم خانه‌ای بخرم", "میخواهم خانه ای بخرم"),
                          ("آبپاش ضربه‌ای", "آب پاش زربه ای"), ("مُصاحِبِه با قهرمان", "مصاحبه با قهرمان"), ("ده دقیقه", "10 دقیقه"),
                          ("ورزش سه، خبر؛ باغ‌ها، آب", "ورزش سه خبر باغها آب"), ("بیست و دو درجه", "22 درجه"),
                          ("هزار و چهارصد و پنج نفر", "۱۴۰۵ نفر"), ("دو میلیون و پانصد هزار تومان", "2,500,000 تومان")):
            res = hear.compare(want, got)
            self.assertEqual((res["score"], res["wrong"]), (1.0, []), (want, got))

    def test_another_word_is_a_mistake(self):
        """آزمون: واژهٔ دیگر با نامِ خودش گزارش می‌شود."""
        self.assertEqual(hear.compare("پروتئین کافی بخور", "پروتئین کاشی بخور")["wrong"], ["کافی"])
        self.assertEqual(hear.compare("مصاحبه با مربی", "مشابه با مربی")["wrong"], ["مصاحبه"])
        self.assertLess(hear.compare("هر روز صبح ورزش کن", "هر روز")["score"], 0.6)

    def test_natural_speech_is_not_a_mistake(self):
        """آزمون: آنچه در گفتارِ طبیعی به هم می‌چسبد غلط نیست (سنجشِ ۳۰۰ گفته: از ۱۰۹ هشدار ۳۴ تا همین‌ها بود)؛ واژهٔ دیگر هنوز غلط است."""
        for want, got in (("آبپاش سودو", "آپاش سودو"), ("انتخابی ایده‌آل", "انتخابی ایدئال"), ("لیگ سه‌گانه ایران", "لیگ سگانه ایران"),
                          ("عملکرد حرفه‌ای خود", "عمل کرد حرفه خود"), ("با برندِ خودت تحویل بده", "با برند خود تحویل بده"), ("بدتر شد", "بتر شد"),
                          ("روزِ شنبه", "روز شمبه")):
            self.assertEqual(hear.compare(want, got)["wrong"], [], (want, got))
        for want, got, bad in (("مصرف برق", "مصرف برگ", "برق"), ("چرم آب را جذب می‌کند", "چرم آب را جلب می کند", "جذب"), ("راه‌آهن تهران", "را آن تهران", "راهآهن")):
            self.assertEqual(hear.compare(want, got)["wrong"], [bad], (want, got))

    def test_share_of_wrong_words(self):
        """آزمون: سهمِ واژه‌های ناواضح، برای جمله‌ای که صفحه به کاربر می‌گوید."""
        res = hear.compare("چرم طبیعی آب را جذب می‌کند", "چرم طبیعی آب را جلب می کند")
        self.assertAlmostEqual(hear.word_error(res, "چرم طبیعی آب را جذب می‌کند"), 1 / 6, places=2)
        self.assertIsNone(hear.word_error({"score": None, "wrong": []}, "سلام"))

    def test_nothing_to_say(self):
        """آزمون: متنِ بی واژه."""
        self.assertEqual(hear.compare("…", "")["score"], 1.0)


class PersonStrength(unittest.TestCase):
    """صدای هر شخص شبیهِ خودش بماند: لایهٔ فارسی کم شروع می‌شود و با هر برداشتِ دوباره بیشتر."""

    def test_it_starts_low_and_rises_only_with_retakes(self):
        """آزمون: برداشتِ اول کمترین، بعدی‌ها بیشتر، از آخری بالاتر نمی‌رود؛ بی گوش ⇒ میانه."""
        got = [hear.person_strength(n) for n in range(5)]
        self.assertEqual(got, sorted(got))
        self.assertEqual((got[0], got[2], got[4]), (0.5, 0.8, 0.8))
        self.assertEqual(hear.person_strength(None), 0.65)


class Takes(unittest.TestCase):
    """حلقهٔ «بگو، بشنو، دوباره بگو»."""

    def setUp(self):
        """پوشهٔ موقت و گوینده‌ای که متنِ «شنیده‌شونده» را در فایل می‌نویسد."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = os.path.join(tmp.name, "speech.wav")
        self.said = []

    def say_from(self, results):
        """گویندهٔ ساختگی: برداشتِ n اُم همان results[n] را «می‌گوید»."""
        def say(text, seed, path):
            """نوشتنِ برداشت."""
            self.said.append((text, seed))
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(results[len(self.said) - 1])
        return say

    @staticmethod
    def read(path):
        """شنوندهٔ ساختگی."""
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    def test_a_good_first_take_costs_nothing_more(self):
        """آزمون: برداشتِ درست ⇒ همان یک بار."""
        r = hear.speak_checked(self.say_from(["هر روز صبح"]), self.read, "هر روز صبح", self.out, texts=["هَر روز صُبح"], seed=7)
        self.assertEqual((r["takes"], r["score"], self.said), (1, 1.0, [("هَر روز صُبح", 7)]))

    def test_a_wrong_word_is_said_again_and_the_best_take_stays(self):
        """آزمون: واژهٔ غلط ⇒ برداشتِ بعد با بذرِ دیگر و نوشتهٔ دیگر؛ فایلِ نهایی بهترین است و برداشت‌های دیگر پاک می‌شوند."""
        r = hear.speak_checked(self.say_from(["پروتئین کاشی بخور", "پروتئین کافی بخور"]), self.read, "پروتئین کافی بخور", self.out,
                               texts=["پروتِئین کافی بِخور", "پروتئین کافی بخور"], seed=7)
        self.assertEqual((r["takes"], r["wrong"]), (2, []))
        self.assertNotEqual(self.said[0][1], self.said[1][1])
        self.assertEqual(self.said[1][0], "پروتئین کافی بخور")
        self.assertEqual(self.read(self.out), "پروتئین کافی بخور")
        self.assertEqual(os.listdir(os.path.dirname(self.out)), ["speech.wav"])

    def test_a_worse_retake_never_replaces_a_better_one(self):
        """آزمون: برداشتِ بدتر جای بهتر را نمی‌گیرد و واژهٔ مانده گزارش می‌شود."""
        r = hear.speak_checked(self.say_from(["پروتئین کاشی بخور", "سلام", "خداحافظ"]), self.read, "پروتئین کافی بخور", self.out, texts=["x"], seed=1)
        self.assertEqual((r["takes"], r["wrong"], self.read(self.out)), (3, ["کافی"], "پروتئین کاشی بخور"))

    def test_no_ear_means_the_first_take(self):
        """آزمون: مدلِ شنیدن نیست ⇒ همان برداشتِ اول، بی خطا."""
        r = hear.speak_checked(self.say_from(["a", "b"]), lambda p: None, "سلام دوست", self.out, texts=["سلام دوست"])
        self.assertEqual((r["takes"], r["score"], len(self.said)), (1, None, 1))

    def test_the_words_of_the_take_that_stayed_are_timed_once(self):
        """آزمون: زمانِ واژه‌ها فقط یک بار و از فایلِ نهایی گرفته می‌شود؛ گوشِ بی‌زمان کلیدِ words نمی‌گذارد."""
        asked = []

        def clock(path):
            """ساعتِ ساختگی: متنِ همان فایلی که مانده."""
            asked.append(path)
            return [{"w": self.read(path), "s": 0.1, "e": 0.9}]

        r = hear.speak_checked(self.say_from(["پروتئین کاشی بخور", "پروتئین کافی بخور"]), self.read, "پروتئین کافی بخور", self.out, texts=["x"], seed=1, clock=clock)
        self.assertEqual((asked, r["words"][0]["w"]), ([self.out], "پروتئین کافی بخور"))
        r = hear.speak_checked(self.say_from(["", "", "کافی"]), self.read, "کافی", self.out, texts=["x"], takes=1, clock=lambda p: [])
        self.assertNotIn("words", r)

    def test_a_failing_retake_keeps_the_good_file(self):
        """آزمون: خطای برداشتِ دوم گفتار را نمی‌شکند؛ خطای برداشتِ اول خطای واقعی است."""
        r = hear.speak_checked(self.say_from(["کاشی"]), self.read, "کافی", self.out, texts=["کافی"], seed=1)
        self.assertEqual(self.read(self.out), "کاشی")
        self.assertEqual(r["wrong"], ["کافی"])
        with self.assertRaises(IndexError):
            hear.speak_checked(self.say_from([]), self.read, "کافی", self.out, texts=["کافی"])


class EarProcess(unittest.TestCase):
    """فرایندِ ماندگار."""

    def setUp(self):
        """کارگرِ ساختگی که متنِ فایل را برمی‌گرداند."""
        tmp = tempfile.TemporaryDirectory()
        self.dir = tmp.name
        self.worker = os.path.join(self.dir, "w.py")
        with open(self.worker, "w", encoding="utf-8") as fh:
            fh.write(FAKE)
        self.clip = os.path.join(self.dir, "a.wav")
        with open(self.clip, "w", encoding="utf-8") as fh:
            fh.write("سلام دنیا")
        self.addCleanup(tmp.cleanup)

    def test_one_process_hears_many_sentences_and_leaves(self):
        """آزمون: مدل یک بار بار می‌شود، چند جمله شنیده می‌شود و بعدِ بی‌کاری بسته می‌شود."""
        ear = hear.Ear(lambda: [sys.executable, "-X", "utf8", self.worker], idle_s=600)
        self.addCleanup(ear.stop)
        self.assertEqual(ear.hear(self.clip), "سلام دنیا")
        first = ear.proc.pid
        self.assertEqual(ear.hear(self.clip), "سلام دنیا")
        self.assertEqual(ear.proc.pid, first)
        self.assertEqual(ear.clock(self.clip), [{"w": "سلام", "s": 0.0, "e": 0.5}, {"w": "دنیا", "s": 1.0, "e": 1.5}])
        ear.stop()
        self.assertIsNone(ear.proc)

    def test_a_missing_or_dead_worker_is_not_an_error(self):
        """آزمون: نصب نیست یا می‌میرد ⇒ None."""
        self.assertIsNone(hear.Ear(lambda: None).hear(self.clip))
        self.assertFalse(hear.Ear(lambda: None).available())
        self.assertIsNone(hear.Ear(lambda: [sys.executable, "-c", "raise SystemExit(3)"], start_s=20).hear(self.clip))


if __name__ == "__main__":
    unittest.main()
