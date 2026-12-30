"""گویندهٔ تبلیغِ فیلمِ واقعی: چه وقت خواسته شده، چه می‌گوید، کجا می‌نشیند و وقتی نشد چه می‌شود."""
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings

from services.editing.director import loop, narrator, recipes
from services.editing.director.brief import finish_brief, parse_prompt
from services.editing.director.spec import Ctx, StepError

SAID = "شیلنگ حیاط هر بار گره می‌خورد؟ این آب‌پاش آب را نرم و یکدست پخش می‌کند. دستهٔ بلند دارد و کمر خم نمی‌شود. برای قیمت پیام بدهید."


def film(ref="video:1", secs=12.0):
    """یک برداشتِ سنجیده‌شدهٔ ساختگی."""
    look = [{"t": i * .5, "beauty": .6, "colour": .5, "light": .6, "sharp": .5, "move": .3, "shake": 0, "cx": .5, "cy": .5, "top": .1, "low": .2} for i in range(int(secs * 2))]
    return {"ref": ref, "kind": "video", "title": "فیلم", "duration": secs, "fps": 30.0, "width": 1080, "height": 1920, "has_audio": True, "look": look, "spans": [], "moments": []}


class WantedTests(SimpleTestCase):
    """خواستن و نخواستنِ گوینده از روی حرفِ مالک و دکمهٔ پنل."""

    def test_the_words_of_the_owner(self):
        """«با گوینده» بله، «بدون گوینده» نه، «پشتِ گوینده را محو کن» هیچ‌کدام."""
        for text in ("تبلیغ ۱۵ ثانیه‌ای با گوینده", "با صدای گوینده بساز", "نریشن هم داشته باشد", "گوینده معرفی کند", "یک گوینده بگذار"):
            self.assertIs(parse_prompt(text)["narrator"], True, text)
        for text in ("تبلیغ بدون گوینده", "بی گوینده و با موسیقی", "گوینده نمی‌خواهم"):
            self.assertIs(parse_prompt(text)["narrator"], False, text)
        for text in ("پس‌زمینهٔ پشتِ گوینده را محو کن", "معرفی محصول برای ریلز"):
            self.assertIsNone(parse_prompt(text)["narrator"], text)

    def test_the_owners_own_text_is_kept_whole(self):
        """متنِ چندجمله‌ایِ مالک بریده نمی‌شود و خودش یعنی «با گوینده»."""
        b = parse_prompt("تبلیغ آب‌پاش\nمتن گوینده: حیاط تشنه است؟ این آب‌پاش کمک می‌کند. پیام بدهید.\nقیمت: ۲۰۰ هزار تومان")
        self.assertEqual(b["say"], "حیاط تشنه است؟ این آب‌پاش کمک می‌کند. پیام بدهید.")
        self.assertIs(b["narrator"], True)
        self.assertTrue(b["price"])

    def test_the_chip_of_the_panel(self):
        """دکمهٔ پنل از کلمه‌ها قوی‌تر است؛ متنِ نوشته‌شده در پنل گوینده را روشن می‌کند."""
        b = parse_prompt("با گوینده")
        loop._apply_override(b, {"narrator": False})
        self.assertIs(b["narrator"], False)
        b = parse_prompt("ساده")
        loop._apply_override(b, {"say": " سلام به حیاط شما. "})
        self.assertEqual((b["say"], b["narrator"]), ("سلام به حیاط شما.", True))


class WordsTests(SimpleTestCase):
    """گوینده فقط چیزی را می‌گوید که معلوم است."""

    def test_claims_numbers_and_foreign_words_are_cut_out(self):
        """عددِ تازه، «تضمین»، «بهترین» و واژهٔ لاتین می‌رود، جمله‌های راست می‌مانند."""
        known = "آب‌پاش باغچه دسته بلند ۳ حالت"
        out = narrator.honest("آب را نرم پخش می‌کند. با ۱۰ سال ضمانت. ۳ حالت پاشش دارد. مدل Pro است. پیام بدهید.", known)
        self.assertEqual(out, "آب را نرم پخش می‌کند. ۳ حالت پاشش دارد. پیام بدهید.")
        self.assertNotIn("بخرید", narrator.honest("همین حالا بخرید. پیام بدهید.", known, inquiry=True))

    def test_too_long_a_text_loses_its_middle_not_its_invitation(self):
        """متنِ بلند از میانه کوتاه می‌شود؛ شروع و دعوت می‌مانند."""
        out = narrator.shorten(SAID, 16)
        self.assertTrue(out.startswith("شیلنگ حیاط") and out.endswith("پیام بدهید."))
        self.assertLess(len(out.split()), len(SAID.split()))

    def test_the_model_writes_and_without_it_the_facts_speak(self):
        """نوشتهٔ مدل بعد از سنجش می‌آید؛ مدل نبود ⇒ نام، ویژگی‌ها و دعوت."""
        brief = finish_brief({**parse_prompt("تبلیغ آب‌پاش، دستهٔ بلند"), "name": "آب‌پاش باغچه", "points": ["دستهٔ بلند", "پخش یکدست آب"], "duration": 20, "cta": "برای قیمت پیام بدهید"}, [])
        call = mock.Mock(return_value=({"text": SAID}, {"ok": True}))
        out = narrator.text_of(None, "تبلیغ آب‌پاش برای حیاط", dict(brief), [], call=call)
        self.assertTrue(out.startswith("شیلنگ حیاط") and "پیام بدهید" in out, out)
        self.assertIn("آب‌پاش باغچه", call.call_args.kwargs["prompt"])
        for nothing in (None, mock.Mock(return_value=(None, {"ok": False}))):
            out = narrator.text_of(None, "تبلیغ آب‌پاش", dict(brief), [], call=nothing)
            self.assertTrue(out.startswith("آب‌پاش باغچه.") and "دستهٔ بلند" in out and out.endswith("پیام بدهید."), out)


class PlaceTests(SimpleTestCase):
    """جای گوینده روی فیلم، و وقتی نمی‌شود."""

    def run_it(self, prompt, *, say=None, rows=None, speech=False, **opts):
        """یک اجرای کاملِ کارگردان با رسانه و صدای ساختگی."""
        rows = rows or [film("video:1"), film("video:2")]
        voice = {"ref": "audio:9", "title": "گوینده", "kind": "audio", "duration": 17.0, "has_audio": True}
        by_ref = {r["ref"]: r for r in rows}
        an = {"by_ref": by_ref, "has_speech": speech, "has_words": False, "missing": [], "asr_waiting": False}
        ctx = Ctx(describe=lambda r: voice if r == "audio:9" else by_ref.get(r), make_narration=say or (lambda text: {"ref": "audio:9", "seconds": 17.0, "note": ""}))
        with mock.patch.object(loop.analyze_mod, "analyze", return_value=an):
            return loop.run(prompt, rows, ctx, call=lambda *a, **k: (None, {"ok": False}), options=loop.Options(variants=opts.pop("variants", 1), rounds=0, use_ai=False, override=opts))

    def test_the_film_waits_for_the_narrator(self):
        """فیلمِ ۱۲ ثانیه‌ای با حرفِ ۱۷ ثانیه‌ای تا پایانِ حرف ادامه دارد و گوینده روی خطِ صدا می‌نشیند؛ یک صدا برای همهٔ نسخه‌ها."""
        calls = []
        out = self.run_it("تبلیغ آب‌پاش ۱۲ ثانیه با گوینده. نام محصول: آب‌پاش باغچه", variants=2, say=lambda t: calls.append(t) or {"ref": "audio:9", "seconds": 17.0, "note": ""})
        self.assertEqual(len(calls), 1)
        self.assertTrue(any("نام و ویژگی‌ها" in d for d in out["degraded"]))        # the model did not answer: said, not hidden
        self.assertGreaterEqual(out["brief"]["duration"], 18)
        for v in out["variants"]:
            clips = [c for t in v["project"]["tracks"] for c in t["clips"] if c.get("ref") == "audio:9"]
            self.assertEqual(len(clips), 1, v["key"])
            end = max(c["at"] + (float(c.get("duration") or 0) or (c.get("end", 0) - c.get("start", 0))) for t in v["project"]["tracks"] for c in t["clips"] if t.get("kind") != "audio")
            self.assertGreaterEqual(end, 17.3)

    def test_no_voice_never_means_no_film(self):
        """صدا ساخته نشد ⇒ فیلم هست و دلیلش گفته می‌شود."""
        def broken(text):
            """صدایی که ساخته نمی‌شود."""
            raise StepError("سرورِ پردازش خاموش است")

        out = self.run_it("تبلیغ آب‌پاش با گوینده. نام محصول: آب‌پاش باغچه", say=broken)
        self.assertTrue(out["variants"])
        self.assertTrue(any("سرورِ پردازش خاموش است" in d and "بی گوینده" in d for d in out["degraded"]), out["degraded"])

    def test_two_people_never_talk_at_once(self):
        """در فیلم حرف می‌زنند ⇒ گویندهٔ دوم گذاشته نمی‌شود؛ نخواسته ⇒ اصلاً ساخته نمی‌شود."""
        never = mock.Mock(side_effect=AssertionError("نباید ساخته شود"))
        out = self.run_it("تبلیغ آب‌پاش با گوینده", say=never, speech=True)
        self.assertTrue(any("روی هم" in d for d in out["degraded"]))
        self.run_it("تبلیغ آب‌پاش", say=never)

    def test_a_film_of_photos_also_gets_it_and_the_music_steps_back(self):
        """نقشه‌ای که خودش گوینده نمی‌گذارد هم می‌گیرد، پیش از موسیقی، و موسیقی زیرش پایین می‌رود."""
        plan = [recipes.step("add_clip", {"ref": "image:1"}, ""), recipes.step("add_music", {"ref": "audio:3", "volume_db": -12}, ""), recipes.step("auto_mix", {}, "")]
        out = narrator.steps_for({"voice": {"ref": "audio:9", "at": .35}}, plan, recipes.step)
        self.assertEqual([s["tool"] for s in out], ["add_clip", "add_voiceover", "add_music", "auto_mix"])
        self.assertEqual((out[2]["params"]["volume_db"], out[2]["params"]["duck"]), (-18, True))
        self.assertEqual(narrator.steps_for({}, plan, recipes.step), plan)


class ShopTests(TestCase):
    """کالا از نامش پیدا می‌شود و صدا در کتابخانهٔ همان فروشگاه می‌ماند."""

    def setUp(self):
        """یک فروشگاه با دو کالای هم‌نام‌گونه."""
        from apps.stores.models import Store

        user = get_user_model().objects.create_user(username="narr", password="x")
        self.store = Store.objects.create(name="باغ مینا", slug="narr", owner=user)
        self.store.products.create(name="آب‌پاش", slug="n1")
        self.long = self.store.products.create(name="آب‌پاش باغچه", slug="n2", description="دستهٔ بلند دارد")

    def test_the_longest_name_wins_and_part_of_a_word_does_not(self):
        """«آب‌پاش باغچه» از «آب‌پاش» دقیق‌تر است؛ نامِ وسطِ واژهٔ دیگر حساب نیست."""
        self.assertEqual(narrator.product_of(self.store, "تبلیغ برای آب‌پاش باغچه بساز"), self.long)
        self.assertIsNone(narrator.product_of(self.store, "تبلیغ گلدان"))

    def test_the_voice_is_the_shops_own_and_is_kept(self):
        """موتورِ صدای فروشگاه می‌خواند، فایل در کتابخانه می‌ماند، و صدای سادهٔ سایت پنهان نمی‌شود."""
        from apps.ai.models import AudioAsset
        from services.audio import tts
        from services.editing.director.ctx import store_ctx

        class Fake:
            """موتورِ صدای ساختگیِ همان سایت."""

            name, processor = "piper", "Piper روی همین سیستم (آفلاین)"

            def synthesize(self, text, out):
                """فایلِ ساختگی می‌نویسد."""
                Path(out).write_bytes(b"x" * 64)
                return out

        def keep(asset, src, **_k):
            """به‌جای تبدیلِ واقعیِ صدا."""
            asset.file_name, asset.duration, asset.status = "a/b.mp3", 6.5, AudioAsset.Status.READY

        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp), mock.patch.object(tts, "get_tts_provider", return_value=Fake()), \
                mock.patch("services.audio.studio.store_file", side_effect=keep):
            made = store_ctx(self.store).make_narration("آب‌پاش باغچه. دستهٔ بلند.")
        row = AudioAsset.objects.get(store=self.store)
        self.assertEqual((made["ref"], made["seconds"], row.saved), (f"audio:{row.pk}", 6.5, True))
        self.assertIn("صدای سادهٔ سایت", made["note"])
