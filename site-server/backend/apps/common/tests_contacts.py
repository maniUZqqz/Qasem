"""آزمونِ «راهِ تماسِ درست در تبلیغ» (`apps.common.contacts`)."""
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.common.contacts import true_contacts

SHOP = SimpleNamespace(contact={"phone": "09121234567", "email": "info@example.ir"}, social_links={"website": "https://chagher.ir", "app": "https://panel.chagher.ir", "instagram": "https://www.instagram.com/cheg_her"})
BARE = SimpleNamespace(contact={}, social_links={})


class ContactTests(SimpleTestCase):
    """نشانی و شمارهٔ ساختگی به مشتری نمی‌رسد."""

    def test_a_made_up_site_becomes_the_shops_own(self):
        """موشن‌های واقعیِ چغر و اباوان: «www.chaghar.com»."""
        self.assertEqual(true_contacts("www.chaghar.com", SHOP), "chagher.ir")
        self.assertEqual(true_contacts("شروع کنید: https://chaghar.com/plan", SHOP), "شروع کنید: chagher.ir")
        self.assertEqual(true_contacts("همین حالا شروع کنید | www.chaghar.com", BARE), "همین حالا شروع کنید")

    def test_own_and_user_given_contacts_stay(self):
        """آنچه ثبت شده یا کاربر نوشته دست نمی‌خورد؛ عددِ سایز و جمله‌ی بی‌نشانی هم."""
        for text in ("chagher.ir", "https://www.chagher.ir/plan", "panel.chagher.ir", "پیج: @cheg_her", "۰۹۱۲۱۲۳۴۵۶۷", "+989121234567", "info@example.ir", "سایز ۱ ۱/۲ اینچ، 21.5 mm", "PE100.PE80"):
            self.assertEqual(true_contacts(text, SHOP), text, text)
        self.assertEqual(true_contacts("ثبت‌نام در event.example.com", SHOP, "جشنواره در event.example.com"), "ثبت‌نام در event.example.com")

    def test_made_up_phone_mail_and_handle(self):
        """شماره، ایمیل و شناسهٔ ناآشنا."""
        self.assertEqual(true_contacts("تماس: ۰۹۱۹ ۹۹۹ ۸۸۷۷", SHOP), "تماس: ۰۹۱۲۱۲۳۴۵۶۷")
        self.assertEqual(true_contacts("تماس: 021-88776655", BARE), "تماس")
        self.assertEqual(true_contacts("hello@chaghar.com", SHOP), "info@example.ir")
        self.assertEqual(true_contacts("ما را در @chagher_official ببینید", SHOP), "ما را در @cheg_her ببینید")
