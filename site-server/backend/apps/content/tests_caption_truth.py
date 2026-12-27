"""آزمونِ «کپشن و صحنه فقط حرفِ راست»: ادعای بی‌پشتوانه، «آیا می‌دانید»، بازهٔ وارونه، و کالایی که با «دست» از صحنه می‌افتاد."""
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from apps.common.fatext import normalize
from apps.content import caption_rules as rules
from apps.products.models import Product, ProductAttribute
from apps.stores.models import Store
from services.ai.prompts import captions as prompt
from services.ai.prompts import video_script
from services.video import scene_state

KNOWN = normalize("آبپاش گیربکسی چرخش نرم و یکنواختی پاشش فشارهای پایین کاهش هزینه برق")


class ClaimRuleTests(SimpleTestCase):
    """قاعده‌های متنی، بی مدل و بی دیتابیس."""

    def test_guarantee_becomes_has(self):
        out = rules.without_claims("آبپاش سودو با چرخشِ نرم، پاششِ یکنواختی را تضمین می‌کند.", KNOWN)
        self.assertEqual(out, "آبپاش سودو با چرخشِ نرم، پاششِ یکنواختی دارد.")

    def test_bad_bullet_goes_and_the_rest_stays(self):
        text = "• پاشش یکنواخت است.\n• از آسیب دیدن گیاهان جلوگیری می‌کند.\n• در فشارِ پایین کار می‌کند."
        self.assertEqual(rules.without_claims(text, KNOWN), "• پاشش یکنواخت است.\n• در فشارِ پایین کار می‌کند.")

    def test_tips_are_not_claims(self):
        """«هدف‌گذاریِ دقیق» نکتهٔ آموزشی است، نه ادعای فروش."""
        self.assertEqual(rules.claim_problem("هدف‌گذاری دقیق داشته باشید.", ""), "")

    def test_do_you_know_opening(self):
        self.assertEqual(rules.plain_opening("آیا می‌دانید آبیاریِ نامنظم چه تاثیری بر گیاه دارد؟ باقی"), "آبیاریِ نامنظم چه تاثیری بر گیاه دارد؟ باقی")
        self.assertEqual(rules.plain_opening("آیا می‌دانید عادت‌سازی کلیدِ تمرین است؟"), "عادت‌سازی کلیدِ تمرین است.")
        self.assertEqual(rules.plain_opening("چرا تمرین؟"), "چرا تمرین؟")

    def test_ranges_go_up(self):
        self.assertEqual(rules.ordered_ranges("سایز از ۲۰ تا ۱۶ میلی‌متر"), "سایز از ۱۶ تا ۲۰ میلی‌متر")
        self.assertEqual(rules.ordered_ranges("از ۲۰ تا ۱۶ آذر"), "از ۲۰ تا ۱۶ آذر")


class SceneSubjectTests(SimpleTestCase):
    """موضوعِ صحنه خودِ کالاست."""

    def test_hand_goes_product_stays(self):
        out = scene_state.without_people_text(scene_state.product_in_hand("A hand holding a Lay-flat mini valve, 20mm, on a clean white background, sharp focus."))
        self.assertEqual(out, "Close-up of a Lay-flat mini valve, 20mm, on a clean white background, sharp focus.")
        self.assertEqual(scene_state.product_in_hand("Close-up shot of a farmer's hands connecting a valve to a pipe"), "Close-up of a valve to a pipe")

    def test_no_persian_and_no_codes_in_a_scene(self):
        out = scene_state.readable_scene("Close-up shot of six Lay-flat mini valves (شیر انشعاب لی فلت) with their corresponding codes printed on labels, sharp focus.")
        self.assertEqual(out, "Close-up shot of six Lay-flat mini valves, sharp focus.")


class CaptionTruthTests(TestCase):
    """`validate_captions` با کالای واقعی در دیتابیس."""

    def setUp(self):
        user = get_user_model().objects.create_user("ct", "ct@example.com", "x")
        self.store = Store.objects.create(owner=user, name="اباوان", slug="ct-shop")
        self.valve = Product.objects.create(store=self.store, name="شیر انشعاب لی فلت", price=0, slug="ct1", description="۶ سایز و کد. سایز (mm): 20، 16")
        ProductAttribute.objects.create(product=self.valve, key="نام (en)", value="Lay-flat mini valve")

    def answer(self, **kw):
        row = {"platform": "INSTAGRAM", "short": "آب‌رسانی دقیق، باغ پربار! 💧", "medium": "آیا می‌دانید هر ردیفِ باغ چه شیری می‌خواهد؟ این شیر ۶ سایز دارد.",
               "long": "• هر ردیفِ باغ جدا آب می‌گیرد و شیرِ خودش را دارد.\n• نصب آسان و اتصال محکم.", "hashtags": ["شیر"], "cta": "سایزِ خود را در واتساپ بپرسید."}
        return {"captions": [{**row, **kw}]}

    def test_claims_leave_and_are_reported(self):
        parsed = self.answer()
        ok, problems = prompt.validate_captions(parsed, {"INSTAGRAM"}, product=self.valve, strict=False)
        self.assertTrue(ok, problems)
        item = parsed["captions"][0]
        self.assertEqual(item["long"], "هر ردیفِ باغ چه شیری می‌خواهد؟\n• هر ردیفِ باغ جدا آب می‌گیرد و شیرِ خودش را دارد.")      # با قلاب آغاز می‌شود
        self.assertTrue(item["short"].startswith("هر ردیفِ باغ چه شیری می‌خواهد؟"))
        self.assertEqual(len(parsed["weak"]), 2)
        self.assertIn("پربار", prompt.retry_note(parsed["weak"]))

    def test_clean_answer_has_no_retry(self):
        parsed = self.answer(short="هر ردیف، شیرِ خودش", long="• هر ردیفِ باغ جدا آب می‌گیرد.\n• شش سایز با کدِ جدا دارد.")
        prompt.validate_captions(parsed, {"INSTAGRAM"}, product=self.valve, strict=False)
        self.assertEqual(parsed["weak"], [])
        self.assertEqual(prompt.retry_note([]), "")

    def test_english_name_comes_from_the_attribute(self):
        self.assertEqual(scene_state.english_name(self.valve), "Lay-flat mini valve")

    def test_script_scene_keeps_the_valve(self):
        """فیلم‌نامهٔ ۲۲: صحنه‌ای که با «دست» شروع می‌شد فقط «20mm, on a white background» می‌ماند."""
        parsed = {"concept": "آبیاری", "cta": "تماس بگیرید", "scenes": [{"duration": 5, "visual_prompt": "A hand holding a Lay-flat mini valve, 20mm, on a clean white background, sharp focus.",
                                                                       "motion_prompt": "Slow push-in.", "narration": "هر ردیف جدا آب می‌گیرد."}]}
        video_script.validate_video_script(parsed, 5, product=self.valve, language="fa")
        self.assertIn("valve", parsed["scenes"][0]["visual_prompt"])
