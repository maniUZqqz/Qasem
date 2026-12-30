"""جملهٔ گوینده فقط حرف است: یادداشت، برچسب و دستورِ صحنه به صدا و زیرنویس نمی‌رسد (services/ai/prompts/spoken.py)."""
from django.test import SimpleTestCase

from services.ai.prompts.spoken import clean_line
from services.ai.prompts.video_script import validate_video_script


class SpokenLineTests(SimpleTestCase):
    """پاک‌کنندهٔ جمله و نشستنش در فیلم‌نامه."""

    def test_notes_and_labels_are_not_spoken(self):
        """یادداشت و دستور می‌رود، پرانتزِ معمولی می‌ماند."""
        for said, wanted in (
            ("خوابیدن با دهانِ باز مضر نیست. [ادعا: نیاز به بررسی دارد].", "خوابیدن با دهانِ باز مضر نیست."),
            ("راوی: سلام، (مکث) به باغچه خوش آمدید.", "سلام، به باغچه خوش آمدید."),
            ("**امروز** گلدان را آب بدهید (موسیقیِ آرام)", "امروز گلدان را آب بدهید"),
            ("سازمانِ جهانیِ بهداشت (WHO) این را گفته است.", "سازمانِ جهانیِ بهداشت (WHO) این را گفته است."),
            ("(موسیقی)", ""),
        ):
            self.assertEqual(clean_line(said), wanted)

    def test_the_script_keeps_only_the_words(self):
        """گفتارِ فیلم‌نامه پیش از صدا پاک می‌شود."""
        parsed = {"title": "t", "concept": "c", "cta": "همین امروز سفارش بدهید. (لبخند)", "scenes": [
            {"duration": 5, "visual_prompt": "a brass garden sprinkler on wet grass in the morning light", "motion_prompt": "slow push-in",
             "narration": "گوینده: چمن را صبحِ زود آب بدهید. [نما: نزدیک]", "transition": "NEW_SCENE"}]}
        validate_video_script(parsed, 5)
        said = parsed["scenes"][0]["narration"]
        self.assertTrue(said.startswith("چمن را صبحِ زود آب بدهید."), said)
        self.assertFalse(any(mark in said for mark in "[]:"), said)
        self.assertEqual(parsed["cta"], "همین امروز سفارش بدهید.")
