"""«نامِ فارسیِ برند» بیرون از برنامهٔ بازاریابی (۱۲/۰۶): ارسالِ گروهیِ پیش‌نویس، پاسخِ آماده، کارتِ کمپین، توضیحِ محصول‌ها، دانشِ برند، ایده‌ها.

فروشگاهِ ساختگیِ «ABAone» با نامِ فارسیِ «اباوان»؛ هیچ دادهٔ واقعی‌ای نیست.
"""
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.campaigns.models import Campaign
from apps.ideabank.models import StoreIdea
from apps.inbox.models import Broadcast, CannedReply
from apps.products.models import Product

from . import brand_sync
from .models import Store, StoreProfile

RULES = ("دانشِ برندِ ABAone — برگرفته از سایتِ abaone.test.\n"
         "۱) خلاصه: همهٔ گروه‌های کالای ABAone: آبپاش و شیرآلات.\n\n"
         "۸) یادداشتِ مالک: نامِ فارسیِ برند «اباوان» است (املای مالک)؛ در متنِ فارسی و هشتگ‌ها همین را بنویس و «ABAone» لاتین را فقط برای نشانیِ سایت و\n"
         "   لوگو نگه دار.\n\n"
         "۹) تماس: ABAone در واتساپ.")


class BrandSyncTests(TestCase):
    """جایگزینیِ نامِ لاتین با فارسی در متن‌های پیش‌نویس؛ نشانی، فیلدِ برند، متنِ تأییدشده و یادداشتِ مالک دست‌نخورده."""

    def setUp(self):
        """فروشگاهِ ساختگی با داده در هر جدولِ هدف."""
        self.owner = User.objects.create_user("bs-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="ABAone", brand_name_fa="اباوان", business_type="آبپاش")
        StoreProfile.objects.update_or_create(store=self.store, defaults={"business_rules": RULES})
        self.store = Store.objects.get(pk=self.store.pk)
        self.prod = Product.objects.create(store=self.store, name="آبپاش", brand="ABAone", tags=["ABAone"], price=0,
                                           description="«آبپاش» از گروهِ «آبپاش» در سایتِ ABAone با ۱۷ سایز؛ نشانی abaone.test",
                                           short_description="تولیدِ شرکتِ ABAone")
        self.canned = CannedReply.objects.create(store=self.store, title="معرفی", text="ABAone: هر قطره، سرِ جای خودش")
        self.bc = Broadcast.objects.create(store=self.store, name="[برنامه] پیامک", text="ABAone: هر قطره. https://abaone.test", channels=["SMS"], status=Broadcast.Status.DRAFT, created_by=self.owner)
        self.sent = Broadcast.objects.create(store=self.store, name="ارسال‌شده", text="ABAone: قدیمی", channels=["SMS"], status=Broadcast.Status.SENT, created_by=self.owner)
        self.camp = Campaign.objects.create(store=self.store, product=self.prod, name="ABAone — برنامهٔ بازاریابی — هفتهٔ ۱", goal="در دو هفته ABAone را معرفی کنیم")
        self.pub = Campaign.objects.create(store=self.store, product=self.prod, name="ABAone منتشرشده", approval_state=Campaign.ApprovalState.PUBLISHED)
        self.idea = StoreIdea.objects.create(store=self.store, key="k1", data={"title": "دربارهٔ ABAone", "tags": ["ABAone", "abaone.test"], "n": 3})

    def test_texts_are_rewritten_and_the_rest_untouched(self):
        """توضیحِ محصول، پاسخِ آماده، ارسالِ گروهیِ پیش‌نویس، کارتِ کمپین، ایده و دانشِ برند فارسی می‌شود؛ فیلدِ برند/برچسبِ محصول، دامنه، ارسالِ فرستاده‌شده و کمپینِ منتشرشده نه."""
        rep = brand_sync.persianize_store_texts(self.store, log=lambda m: None)
        for label in ("محصول", "دانشِ برند", "پاسخِ آماده", "ارسالِ گروهیِ پیش‌نویس", "کارتِ کمپین", "ایدهٔ بانکِ ایده"):
            self.assertIn(label, rep)
        for obj in (self.prod, self.canned, self.bc, self.sent, self.camp, self.pub, self.idea):
            obj.refresh_from_db()
        self.assertIn("در سایتِ اباوان با ۱۷ سایز", self.prod.description)
        self.assertIn("abaone.test", self.prod.description)                            # دامنه دست‌نخورده
        self.assertEqual(self.prod.short_description, "تولیدِ شرکتِ اباوان")
        self.assertEqual((self.prod.brand, self.prod.tags), ("ABAone", ["ABAone"]))    # نشانِ لاتین
        self.assertEqual(self.canned.text, "اباوان: هر قطره، سرِ جای خودش")
        self.assertEqual(self.bc.text, "اباوان: هر قطره. https://abaone.test")
        self.assertEqual(self.sent.text, "ABAone: قدیمی")                              # ارسال‌شده هرگز
        self.assertEqual(self.camp.name, "اباوان — برنامهٔ بازاریابی — هفتهٔ ۱")
        self.assertEqual(self.camp.goal, "در دو هفته اباوان را معرفی کنیم")
        self.assertEqual(self.pub.name, "ABAone منتشرشده")                              # کمپینِ منتشرشده هرگز
        self.assertEqual(self.idea.data, {"title": "دربارهٔ اباوان", "tags": ["اباوان", "abaone.test"], "n": 3})

    def test_business_rules_keep_the_owner_note_line(self):
        """«۸) یادداشتِ مالک: …» (و ادامهٔ تورفته‌اش) که عمداً هر دو نام را دارد دست‌نخورده می‌ماند؛ بقیهٔ خط‌ها فارسی می‌شود."""
        brand_sync.persianize_store_texts(self.store, log=lambda m: None)
        rules = StoreProfile.objects.get(store=self.store).business_rules
        self.assertIn("همهٔ گروه‌های کالای اباوان", rules)
        self.assertIn("دانشِ برندِ اباوان — برگرفته از سایتِ abaone.test", rules)
        self.assertIn("«ABAone» لاتین را فقط برای نشانیِ سایت و\n   لوگو نگه دار.", rules)
        self.assertIn("۹) تماس: اباوان در واتساپ.", rules)

    def test_idempotent_and_dry_run_writes_nothing(self):
        """dry_run فقط می‌شمارد؛ اجرای دوباره (پس از نوشتن) چیزی عوض نمی‌کند؛ فروشگاهِ فارسی‌نام بی‌اثر است."""
        before = Broadcast.objects.get(pk=self.bc.pk).text
        rep = brand_sync.persianize_store_texts(self.store, log=lambda m: None, dry_run=True)
        self.assertTrue(rep)
        self.assertEqual(Broadcast.objects.get(pk=self.bc.pk).text, before)
        brand_sync.persianize_store_texts(self.store, log=lambda m: None)
        self.assertEqual(brand_sync.persianize_store_texts(self.store, log=lambda m: None, dry_run=True), {})
        persian = Store.objects.create(owner=self.owner, name="چغر")
        self.assertEqual(brand_sync.persianize_store_texts(persian, log=lambda m: None), {})


class RenameApiTests(APITestCase):
    """تغییرِ «نامِ فارسیِ برند» از API متن‌های ذخیره‌شده را هم فارسی می‌کند."""

    def test_patch_brand_name_fa_rewrites_the_stored_texts(self):
        """PATCH /stores/<id>/ با brand_name_fa ⇒ ارسالِ گروهیِ پیش‌نویسِ «ABAone: …» به «اباوان: …» می‌رود؛ بدونِ تغییرِ نام چیزی عوض نمی‌شود."""
        owner = User.objects.create_user("rn-owner", password="x")
        store = Store.objects.create(owner=owner, name="ABAone")
        bc = Broadcast.objects.create(store=store, name="الف", text="ABAone: سلام", channels=["SMS"], status=Broadcast.Status.DRAFT, created_by=owner)
        self.client.force_authenticate(owner)
        r = self.client.patch(f"/api/v1/stores/{store.pk}/", {"description": "بدونِ تغییرِ نام"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(Broadcast.objects.get(pk=bc.pk).text, "ABAone: سلام")
        r = self.client.patch(f"/api/v1/stores/{store.pk}/", {"brand_name_fa": "اباوان"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(Broadcast.objects.get(pk=bc.pk).text, "اباوان: سلام")
