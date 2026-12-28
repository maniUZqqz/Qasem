"""آزمون‌های اعراب‌گذاریِ املای اصلی (services/audio/fa_pron/vocalize.py) و لایهٔ «کتابخانهٔ بزرگ» ِ واژه‌نامه."""
import tempfile
import unicodedata
import unittest
from pathlib import Path

from services.audio.fa_pron import dictionary as D
from services.audio.fa_pron import library as LB
from services.audio.fa_pron import pipeline, render
from services.audio.fa_pron.vocalize import aligns, vocalize

_MARKS = "ًٌٍَُِّْ"


def bare(text):
    """متن بی نشانه‌ها."""
    return "".join(c for c in text if c not in _MARKS)


class Vocalize(unittest.TestCase):
    """واژه با حرف‌های خودش + نشانه."""

    def test_letters_never_change(self):
        """آزمون: املای درست می‌ماند (قبلاً «صبح» به «سُبه» و «مصاحبه» به «مُساهِبه» تبدیل می‌شد)."""
        for word, pn, want in (("صبح", "sobh", "صُبح"), ("مصاحبه", "mosAhebe", "مُصاحِبِه"), ("غذا", "qazA", "غَذا"), ("کشتی", "koSti", "کُشتی"),
                               ("محمد", "mohammad", "مُحَمَّد"), ("تقریبا", "taqriban", "تَقریباً"), ("خواب", "xAb", "خواب"),
                               ("برنامه\u200cای", "barnAmeyi", "بَرنامِه\u200cای"), ("خانه\u200cای", "xAne'i", "خانِه\u200cای")):
            self.assertEqual(unicodedata.normalize("NFC", vocalize(word, pn)), unicodedata.normalize("NFC", want), word)

    def test_a_reading_that_cannot_belong_to_the_word_is_refused(self):
        """آزمون: تلفظی که با حرف‌ها جور نیست برنمی‌گردد (غلطِ واژه‌نامه پیدا می‌شود)."""
        for word, pn in (("مصاحبه", "moSAhebe"), ("کتاب", "ketAr"), ("صبح", "sob"), ("کتاب", "##")):
            self.assertIsNone(vocalize(word, pn), word)

    def test_every_curated_word_aligns_with_its_letters(self):
        """آزمون: هر واژهٔ فارسیِ واژه‌نامهٔ خودمان با املای خودش هم‌تراز است (جز چند نامِ خارجی و کوتاه‌نوشت)."""
        words = [e for e in D.shared_entries() if all("\u0600" <= c <= "\u06ff" or c == "\u200c" for c in e.word)]
        bad = [e.word for e in words if not aligns(e.word, e.pn)]
        self.assertLess(len(bad), len(words) * 0.03, bad[:40])

    def test_text_engines_get_the_same_letters(self):
        """آزمون: متنی که به موتورِ متن‌خوان می‌رود، بی نشانه‌ها، همان متنِ نرمال‌شده است."""
        for text in ("هر روز صبح ورزش کن", "مصاحبه با قهرمان کشتی", "قیمت این برنامه عالی است", "یک برنامه‌ای عالی"):
            prep = pipeline.prepare(text, depth="lexicon", ezafe=False)
            self.assertEqual(bare(render.render(prep, "moss").text), bare(prep.normalized), text)


class BaseLibrary(unittest.TestCase):
    """کتابخانهٔ بزرگ فقط جای خالی را پر می‌کند."""

    def pn(self, text, word, **layers):
        """تلفظِ یک واژه در یک جمله با لایه‌های داده‌شده."""
        prep = pipeline.prepare(text, depth="lexicon", dictionary=D.Dictionary(**layers))
        return next(t.pn for t in prep.tokens if t.text == word)

    def test_it_fills_a_gap(self):
        """آزمون: واژه‌ای که هیچ لایه‌ای ندارد از کتابخانه می‌آید."""
        self.assertIsNone(self.pn("یک زرافه دیدم", "زرافه"))
        self.assertEqual(self.pn("یک زرافه دیدم", "زرافه", base={"زرافه": "zarrAfe"}), "zarrAfe")

    def test_it_never_overrides_us_or_the_shop(self):
        """آزمون: واژه‌نامهٔ خودمان، واژهٔ هم‌نویسه و واژهٔ فروشگاه بر کتابخانه مقدم‌اند."""
        self.assertEqual(self.pn("هر روز صبح", "صبح", base={"صبح": "sabh"}), "sobh")
        self.assertEqual(self.pn("او کشتی گرفت", "کشتی", base={"کشتی": "keSti"}), "koSti")
        self.assertEqual(self.pn("یک زرافه دیدم", "زرافه", store={"زرافه": "zorAfe"}, base={"زرافه": "zarrAfe"}), "zorAfe")


class LibraryFile(unittest.TestCase):
    """ساختن و خواندنِ فایلِ کتابخانه."""

    def setUp(self):
        """یک منبعِ کوچک با واژهٔ عادی، چندخوانشی، غلط و چندواژه‌ای."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        rows = [("زرافه", "['zarrAfe']"), ("کرم", "['kerm','kerem']"), ("پنجره", "['panjere']"), ("کتاب", "['ketAr']"), ("دست خط", "['dastxat']"),
                ("معلم", "['mo?allem','moallem']")]
        (self.dir / "k.csv").write_text("grapheme,phoneme\n" + "\n".join(f'{w},"{p}"' for w, p in rows), encoding="utf-8")
        (self.dir / "f.txt").write_text("پنجره 500\nمعلم 300\n", encoding="utf-8")
        self.out = self.dir / "d" / "library.sqlite3"
        self.stats = LB.build(self.dir / "k.csv", self.out, self.dir / "f.txt")

    def test_only_words_with_one_reading_that_fits_the_letters(self):
        """آزمون: چندخوانشی و ناهمخوان وارد نمی‌شود؛ دو شکلِ نوشتاریِ یک خوانش یکی است."""
        lib = LB.find(self.out)
        self.assertEqual((lib.get("زرافه"), lib.get("پنجره"), lib.get("معلم")), ("zarrAfe", "panjere", "mo'allem"))
        for w in ("کرم", "کتاب", "دست خط", "نیست"):
            self.assertNotIn(w, lib)
        self.assertEqual((self.stats["words"], self.stats["common"], len(lib)), (3, 2, 3))

    def test_a_word_heard_wrong_is_no_longer_used_and_a_rebuild_remembers(self):
        """آزمون: واژه‌ای که غلط شنیده شده کنار می‌رود و ساختِ دوباره آن را برنمی‌گرداند."""
        self.assertTrue(LB.mark(self.out, "زرافه", LB.BAD))
        self.assertIsNone(LB.Library(self.out).get("زرافه"))
        LB.build(self.dir / "k.csv", self.out, self.dir / "f.txt")
        self.assertIsNone(LB.Library(self.out).get("زرافه"))

    def test_no_file_means_no_library_not_an_error(self):
        """آزمون: بی فایل، گفتار مثلِ قبل کار می‌کند."""
        self.assertIsNone(LB.find(self.dir / "nothing.sqlite3"))
        self.assertIsNone(LB.Library(self.dir / "nothing.sqlite3").get("زرافه"))
        self.assertEqual(pipeline.prepare("یک زرافه", depth="lexicon", dictionary=D.Dictionary(base=None)).tokens[1].pn, None)
