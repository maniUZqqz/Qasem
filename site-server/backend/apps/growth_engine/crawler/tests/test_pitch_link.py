"""پیامِ معرفی باید نشانیِ سایت داشته باشد، در دو بخشِ پیامک جا شود و ادعای نادرست نگوید (ردیفِ ۶۰، ۱۴۰۵/۱۰/۰۸)."""
from __future__ import annotations

from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase

from apps.growth_engine.compliance.models import GrowthSettings
from apps.growth_engine.crawler import presets
from apps.growth_engine.crawler.services import drafts
from apps.growth_engine.outreach.channels import sms as sms_channel


def mission(key: str, **pitch):
    """مأموریتِ نمونه با متن‌های ذخیره‌شدهٔ دلخواه."""
    return SimpleNamespace(preset_key=key, spec={"pitch": pitch}, store=None)


class SiteLinkTests(SimpleTestCase):
    """خواندنِ نشانی از متنِ معرفی."""

    def test_the_address_is_written_short_and_a_wrong_one_is_left_out(self):
        """https و www و اسلشِ آخر جا می‌گیرند؛ متنی که نشانی نیست در پیام نمی‌آید."""
        for raw, want in (("https://www.chagher.ir/", "chagher.ir"), ("chagher.ir/app", "chagher.ir/app"), ("به‌زودی", ""), ("", ""), (None, "")):
            self.assertEqual(drafts.site_link({"link": raw}), want)

    def test_every_ready_pitch_has_a_site_and_says_nothing_untrue_about_speed(self):
        """همهٔ متن‌های آماده نشانی دارند و «کمتر از یک دقیقه» نمی‌گویند (سنجش: ۳۲ تا ۱۵۱ ثانیه)."""
        for preset in presets.PRESETS.values():
            self.assertTrue(drafts.site_link({"link": preset.pitch.link}), preset.key)
            self.assertNotIn("کمتر از یک دقیقه", preset.pitch.what)

    def test_an_older_wording_kept_in_a_mission_is_replaced_but_the_owners_own_words_stay(self):
        """متنِ کهنه‌ای که هنگامِ ساختِ مأموریت کپی شده بود تازه می‌شود؛ متنِ خودِ کاربر دست نمی‌خورد."""
        old = presets.PRESETS["chagher_gyms_tehran"].pitch
        got = drafts.pitch_of(mission("chagher_gyms_tehran", brand="چغر", what=old.retired[0], sms=old.retired[1], cta="یک تماسِ پنج‌دقیقه‌ای بگذاریم؟"))
        self.assertEqual((got["what"], got["sms"], got["cta"], got["link"]), (old.what, old.sms, "یک تماسِ پنج‌دقیقه‌ای بگذاریم؟", "chagher.ir"))
        own = drafts.pitch_of(mission("chagher_gyms_tehran", brand="چغر", what="چغر کنارِ مربی است.", link="https://chagher.ir/coach"))
        self.assertEqual((own["what"], drafts.site_link(own)), ("چغر کنارِ مربی است.", "chagher.ir/coach"))


class MessageTextTests(TestCase):
    """متنِ نهاییِ هر کانال."""

    def test_the_short_message_of_every_preset_carries_the_address_and_fits_two_parts(self):
        """پیامک با سلام، نشانی، نامِ فرستنده و جملهٔ لغو در دو بخش جا می‌شود."""
        budget = drafts.sms_budget(GrowthSettings.load())
        for preset in presets.PRESETS.values():
            pitch = drafts.pitch_of(mission(preset.key))
            _, body = drafts.template_text(pitch, "sms", budget)
            self.assertTrue(body.endswith(pitch["link"]), body)
            self.assertLessEqual(sms_channel.segments(body)["length"], budget, body)
            self.assertTrue(body.startswith(("سلام", "«")), body)

    def test_the_longer_messages_end_with_the_address_once(self):
        """ایمیل، فرمِ تماس، دایرکت و واتساپ نشانی را یک بار و در خطِ آخر دارند."""
        pitch = drafts.pitch_of(mission("cafes_isfahan"))
        for channel in ("email", "contact_form", "instagram_dm", "whatsapp", "telegram"):
            _, body = drafts.template_text(pitch, channel)
            self.assertEqual((body.count("nmarketing.ir"), body.splitlines()[-1]), (1, "nmarketing.ir"), body)

    def test_a_pitch_without_a_site_is_written_as_before(self):
        """برای کسب‌وکاری که سایت ندارد نشانیِ ساختگی نمی‌آید."""
        pitch = {"brand": "گل‌سرا", "what": "گل‌سرا گل می‌فروشد.", "benefit": "", "cta": "پاسخ بدهید.", "sms": "گلِ تازه، هر روز."}
        self.assertEqual(drafts.sms_lines(pitch)[0], "گلِ تازه، هر روز.")
        self.assertTrue(drafts.template_text(pitch, "whatsapp")[1].endswith("پاسخ بدهید."))
