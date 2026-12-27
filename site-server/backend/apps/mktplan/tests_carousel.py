"""آزمونِ اسلایدهای کاروسل (۴٫۵۶): خواندنِ دو قالبِ پیش‌نویس، اندازه و محتوای تصویر، پیوند به کارِ برنامه، و کشیدنِ دوباره فقط وقتی متن عوض شده."""
from __future__ import annotations

import datetime as dt
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings

from apps.mktplan import carousel, refs
from apps.mktplan.models import MarketingPlan, PlanItem
from apps.stores.models import Store

PLAN = """نوع: کاروسل (قابِ ۴:۵)
اسلاید ۱ (جلد): چطور همکارِ گلبرگ شوم؟

  اسلاید ۲) قدمِ ۱: ورود با موبایل — شمارهٔ موبایل را می‌دهید و با کدِ پیامکی وارد می‌شوید.
  اسلاید ۳) بعد: مسیرِ روشن — ثبت‌نام ← خریدِ توکن ← شروع
  اسلاید ۴ (پایان): برای شروع و استعلام: واتساپ و تلفن 09121112233 — golbarg.example.com

دعوت به اقدام: برای شروع: 09121112233
کپشنِ پیشنهادی:
۵) این خط اسلاید نیست
"""
ADOPTED = """اسلایدها (در «ادیتور عکس ⇐ کتابخانه» با همین عنوان‌ها؛ عکس‌های آماده):
  ۱) هزینه‌ها چقدر است؟ — همه‌چیز با توکن حساب می‌شود
  ۲) بستهٔ ۵۰ توکنی — ۶۰۰٬۰۰۰ تومان (قیمتِ منتشرشدهٔ بستهٔ «عادی»)
  ۳) ثبت‌نام و شروع رایگان است — برنامه‌سازِ دستی فعلاً بدونِ هزینه «دکمه: panel.example.com»
کپشن و هشتگ: پنل ⇒ محصول ⇒ «کپشن‌ها» (شمارهٔ ۱۲).
"""


class ParseTest(SimpleTestCase):
    """متنِ پیش‌نویس ⇐ اسلایدها."""

    def test_plan_draft(self):
        """جلد، قدم، مسیرِ پیکانی و پایان درست جدا می‌شوند و کپشن وارد نمی‌شود."""
        s = carousel.parse(PLAN)
        self.assertEqual([x["role"] for x in s], ["cover", "body", "body", "end"])
        self.assertEqual((s[1]["tag"], s[1]["title"]), ("قدمِ ۱", "ورود با موبایل"))
        self.assertEqual(s[2]["steps"], ["ثبت‌نام", "خریدِ توکن", "شروع"])
        self.assertEqual((s[3]["title"], s[3]["phone"], s[3]["phone_label"], s[3]["site"]), ("برای شروع و استعلام", "09121112233", "تلفن و واتساپ", "golbarg.example.com"))

    def test_adopted_draft(self):
        """قالبِ کمپین‌های قبلی: توضیحِ داخلیِ قیمت روی تصویر نمی‌رود و «دکمه: …» نشانیِ پایان می‌شود."""
        s = carousel.parse(ADOPTED)
        self.assertEqual(len(s), 3)
        self.assertEqual(s[1]["body"], "۶۰۰٬۰۰۰ تومان (بستهٔ «عادی»)")
        self.assertEqual((s[2]["role"], s[2]["title"], s[2]["site"], s[2]["phone"]), ("end", "ثبت‌نام و شروع رایگان است", "panel.example.com", ""))

    def test_text_without_slides(self):
        """متنِ بی‌اسلاید (پست، متنِ آزادِ مالک) ⇒ هیچ."""
        self.assertEqual(carousel.parse("یک متنِ ساده\nو یک خطِ دیگر"), [])
        self.assertEqual(carousel.parse(""), [])
        self.assertEqual(carousel.parse("۱) اول\n۲) دوم"), [])


class DrawTest(TestCase):
    """کشیدن، ذخیره و پیوند."""

    def setUp(self):
        """فروشگاه، برنامه و یک کارِ کاروسل با پوشهٔ رسانهٔ موقت."""
        self.media = tempfile.mkdtemp(prefix="nm-carousel-")
        self.addCleanup(shutil.rmtree, self.media, True)
        cfg = override_settings(MEDIA_ROOT=self.media)
        cfg.enable()
        self.addCleanup(cfg.disable)
        self.user = get_user_model().objects.create_user("caro", password="x")
        self.store = Store.objects.create(owner=self.user, name="گلبرگ")
        self.plan = MarketingPlan.objects.create(store=self.store, name="برنامه", start_date=dt.date(2026, 12, 27))
        self.item = PlanItem.objects.create(plan=self.plan, key="d02.carousel.1", day=2, kind="carousel", title="کاروسل: همکاری", draft=PLAN)

    def test_pages_fit(self):
        """هیچ متنی از قاب بیرون نمی‌زند و هر چهار اسلاید ۱۰۸۰×۱۳۵۰ است."""
        slides = carousel.parse(PLAN)
        for page in carousel.pages(self.store, slides):
            for e in page["elements"]:
                if e["type"] == "text":
                    self.assertGreaterEqual(e["x"], 0, e["id"])
                    self.assertLessEqual(e["x"] + e["w"], carousel.W, e["id"])
                    self.assertLessEqual(e["y"] + e["lay"]["h"], carousel.H, e["id"])
        ims = carousel.render(self.store, slides)
        self.assertEqual([im.size for im in ims], [(1080, 1350)] * 4)

    def test_long_text_stays_inside(self):
        """جملهٔ بسیار بلند کوچک‌تر نوشته می‌شود و به پایینِ قاب نمی‌رسد."""
        long = "این جمله برای سنجشِ متنِ بلند نوشته شده و باید در قاب جا شود. " * 5
        slides = carousel.parse(f"اسلاید ۱ (جلد): {long[:120]}\nاسلاید ۲) قدمِ ۱: تیترِ کوتاه — {long}\nاسلاید ۳ (پایان): {long[:150]}")
        for page in carousel.pages(self.store, slides):
            low = max(e["y"] + e["lay"]["h"] for e in page["elements"] if e["type"] == "text" and e["id"] in ("title", "body"))
            self.assertLess(low, carousel.H - 100)

    def test_refresh_links_and_redraws(self):
        """بارِ اول چهار عکس وصل می‌شود، بارِ دوم کاری نمی‌کند، متنِ تازه جای قبلی را می‌گیرد؛ وضعِ پیوند «آماده» است."""
        from apps.photoedit.models import PhotoAsset

        self.assertEqual(carousel.refresh(self.item), "drawn")
        first = [r["id"] for r in refs.of_type(self.item, carousel.REF)]
        self.assertEqual(len(first), 4)
        self.assertEqual(refs.state_of(refs.of_type(self.item, carousel.REF)[0])[0], refs.READY)
        self.assertEqual(carousel.refresh(self.item), "same")
        self.item.draft = PLAN.replace("ورود با موبایل", "ثبتِ شماره")
        self.assertEqual(carousel.refresh(self.item), "drawn")
        second = [r["id"] for r in refs.of_type(self.item, carousel.REF)]
        self.assertEqual(len(second), 4)
        self.assertFalse(set(first) & set(second))
        self.assertEqual(PhotoAsset.objects.filter(store=self.store).count(), 4)

    def test_open_slot_and_decided(self):
        """جای خالیِ پرنشده روی تصویر نمی‌رود؛ کارِ تأییدشده اسلایدِ کشیده‌شده‌اش را نگه می‌دارد."""
        self.item.draft = PLAN.replace("شمارهٔ موبایل را می‌دهید", "[نامِ مشتری]")
        self.assertEqual(carousel.refresh(self.item), "slots")
        self.item.draft = PLAN
        carousel.refresh(self.item)
        self.item.decision, self.item.draft = "approved", PLAN.replace("موبایل", "تلفن")
        self.assertEqual(carousel.refresh(self.item), "same")

    def test_refresh_plan_survives_errors(self):
        """خطای یک کاروسل برنامه را نمی‌خواباند."""
        from unittest import mock

        with mock.patch.object(carousel, "render", side_effect=OSError("disk")), self.assertLogs("apps.mktplan.carousel", "ERROR"):
            self.assertEqual(carousel.refresh_plan(self.plan), 0)
        self.assertEqual(carousel.refresh_plan(self.plan), 1)
