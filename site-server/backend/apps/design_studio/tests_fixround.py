"""دورِ «اصلاحِ بازارِ ۱۲/۰۶» در استودیوی طراحی: تصویرِ برند به‌جای کادرِ تهیِ محصولِ بی‌عکس، آمارِ واقعیِ سایت در اسلایدِ «عددهای واقعی»، پر شدنِ «دربارهٔ…» و
اسلایدِ «مقایسه».

هیچ دادهٔ واقعی‌ای نیست؛ همه‌چیز ساختگی است.
"""
from django.contrib.auth.models import User
from django.test import TestCase

from apps.brandchar.models import BrandCharacter
from apps.mktplan import repair
from apps.photoedit.models import PhotoAsset
from apps.products.models import Category, Product
from apps.stores.models import Store

from . import catalog_doc, deck_doc, products as prod
from .models import DesignDoc


def _asset(store, title: str, w: int, h: int, *, alpha: bool = False) -> PhotoAsset:
    """یک عکسِ ساختگیِ کتابخانهٔ ادیتور با عنوان و ابعادِ داده‌شده (بدونِ فایل؛ فقط ردیف)."""
    return PhotoAsset.objects.create(store=store, title=title, original=f"photoedit/s{store.pk}/x.png", width=w, height=h, has_alpha=alpha)


class BrandVisualTests(TestCase):
    """تصویرِ صحنهٔ شخصیتِ برند جای محصولِ بی‌عکس: انتخابِ درست، دسته‌بندیِ نسبتِ ابعاد و چرخشِ بینِ محصول‌ها."""

    def setUp(self):
        """فروشگاهِ ساختگیِ بی‌عکس با شخصیتِ اصلی و چند عکسِ کتابخانه (درست و نادرست)."""
        self.owner = User.objects.create_user("ds-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="چغرِ نمونه")
        BrandCharacter.objects.create(store=self.store, name="مربیِ نمونه", is_primary=True)
        self.wide = _asset(self.store, "شخصیتِ برند «مربیِ نمونه» — اشاره به جلو · افقی ۱۶:۹", 1920, 1080)
        self.portrait = _asset(self.store, "شخصیتِ برند «مربیِ نمونه» — اشاره به بالا · پستِ اینستاگرام ۴:۵", 1080, 1350)
        self.square = _asset(self.store, "شخصیتِ برند «مربیِ نمونه» — شادی · پستِ مربع ۱:۱", 1080, 1080)
        self.tall = _asset(self.store, "شخصیتِ برند «مربیِ نمونه» — فکر · استوری و ریلز ۹:۱۶", 1080, 1920)
        _asset(self.store, "شخصیتِ برند «مربیِ نمونه» — استیکرِ شفاف · ایستاده", 408, 478, alpha=True)           # شفاف
        _asset(self.store, "شخصیتِ برند «مربیِ نمونه» — استیکرِ شفاف · دست", 600, 700)                              # استیکر
        _asset(self.store, "برگهٔ مدلِ شخصیتِ برند «مربیِ نمونه»", 1600, 900)                                      # برگهٔ مدل
        _asset(self.store, "شخصیتِ برند «آزمونِ بازبین» — ایستاده · افقی ۱۶:۹", 1920, 1080)                         # شخصیتِ دیگر
        _asset(self.store, "پست: چغر چیست؟ — اسلاید ۱", 1080, 1350)                                              # عکسِ غیرِ شخصیت

    def test_visuals_are_grouped_by_aspect_and_exclude_stickers_and_tests(self):
        """فقط صحنهٔ بی‌شفافیتِ شخصیتِ اصلی؛ دسته‌ها: wide/portrait/square/tall."""
        v = prod.brand_visuals(self.store)
        self.assertEqual(v, {"wide": [f"photo:{self.wide.pk}"], "portrait": [f"photo:{self.portrait.pk}"], "square": [f"photo:{self.square.pk}"], "tall": [f"photo:{self.tall.pk}"]})

    def test_store_without_character_has_no_visuals(self):
        """فروشگاهِ بی‌شخصیت یا بی‌عکس ⇒ {} (رفتارِ پیشین)."""
        other = Store.objects.create(owner=self.owner, name="دیگری")
        self.assertEqual(prod.brand_visuals(other), {})

    def test_snapshot_gives_imageless_products_a_rotating_brand_scene(self):
        """محصولِ بی‌عکس ⇒ ``photo:<شناسه>`` با ``image_fallback``؛ دو محصول دو تصویرِ متفاوت می‌گیرند."""
        cat = Category.objects.create(store=self.store, name="بسته‌ها")
        a = Product.objects.create(store=self.store, category=cat, name="الف", price=0)
        b = Product.objects.create(store=self.store, category=cat, name="ب", price=0)
        rows = {r["id"]: r for r in prod.snapshot(self.store)}
        self.assertTrue(rows[a.pk]["image_fallback"] and rows[b.pk]["image_fallback"])
        self.assertTrue(rows[a.pk]["images"][0].startswith("photo:"))
        self.assertNotEqual(rows[a.pk]["images"], rows[b.pk]["images"])

    def test_repair_visuals_fills_only_the_empty_slots_and_is_idempotent(self):
        """سندِ نمونه (source=sample): جلدِ بی‌عکس تصویرِ افقی می‌گیرد، محصولِ بی‌عکس تصویرِ برند؛ محصولِ عکس‌دار و متن دست‌نخورده؛ اجرای دوباره بی‌اثر؛ سندِ تصمیم‌گرفته‌شده رد می‌شود."""
        data = {"v": 1, "kind": "catalog", "settings": {}, "products": [{"id": 1, "name": "الف", "images": []}, {"id": 2, "name": "ب", "images": ["product:9"]}],
                "pages": [{"id": "p1", "type": "cover", "image": "", "title": "عنوان"}, {"id": "p2", "type": "hero", "product": 1}]}
        doc = DesignDoc.objects.create(store=self.store, kind="catalog", title="کاتالوگ", data=data, source=DesignDoc.Source.SAMPLE)
        rep = repair.fix_visuals(self.store, lambda m: None)
        doc.refresh_from_db()
        self.assertEqual((rep["docs"], rep["products"], rep["covers"]), (1, 1, 1))
        self.assertEqual(doc.data["pages"][0]["image"], f"photo:{self.wide.pk}")
        self.assertEqual(doc.data["pages"][0]["title"], "عنوان")
        self.assertTrue(doc.data["products"][0]["images"][0].startswith("photo:"))
        self.assertTrue(doc.data["products"][0]["image_fallback"])
        self.assertEqual(doc.data["products"][1]["images"], ["product:9"])
        self.assertEqual(doc.rev, 2)
        self.assertEqual(repair.fix_visuals(self.store, lambda m: None)["docs"], 0)
        self.assertEqual(DesignDoc.objects.get(pk=doc.pk).rev, 2)


class DeckFactsTests(TestCase):
    """«عددهای واقعی»: آمارِ اعلام‌شدهٔ سایت (۱۸۷ خانواده، ۲٬۰۹۳ کد، ۶ گروه) نه شمارِ محصولِ ثبت‌شده در NM؛ «دربارهٔ…» و «مقایسه» پرتر."""

    ITEMS = [{"id": 1, "name": "سه راه", "price": None, "category": "اتصالات", "attrs": [["تعداد سایز", "۴۰"], ["نمونه کد کالا", "0971-1"], ["سایز (mm)", "۶۳"]], "short": "سه راهِ جوشی"},
             {"id": 2, "name": "شیر", "price": None, "category": "شیرآلات", "attrs": [["تعداد سایز", "۱۲"], ["سایز (mm)", "۷۵"]], "short": "شیرِ توپی"}]

    def test_auto_facts_use_the_site_totals_when_given(self):
        """با totals: خانواده/کد/گروه از سایت (ارقامِ فارسی، جداکنندهٔ فارسی)؛ بدونِ totals همان رفتارِ پیشین."""
        out = deck_doc.auto_facts(self.ITEMS, "fa", {"families": 187, "variants": 2093, "groups": 6})
        self.assertEqual([f["value"] for f in out], ["۱۸۷", "۲٬۰۹۳", "۶"])
        self.assertTrue(all("سایت" in f["source"] for f in out))
        legacy = deck_doc.auto_facts(self.ITEMS, "fa")
        self.assertEqual(legacy[0]["value"], "۲")                                       # شمارِ محصولِ ثبت‌شده
        self.assertEqual(deck_doc.auto_facts(self.ITEMS, "fa", {"families": 0}), legacy)

    def test_about_extras_are_real_data_only_and_not_repeated(self):
        """دسته‌های کالا، مخاطب و راهِ استعلام از دادهٔ ثبت‌شده؛ جمله‌ای که از پیش هست تکرار نمی‌شود؛ بی‌دادهٔ بیشتر ⇒ [] ."""
        info = catalog_doc.StoreInfo(name="اباوان", persona={"audience": "کشاورزان"}, contacts=[{"label": "تلفن", "value": "09190000000", "kind": "phone"}])
        out = catalog_doc.about_extras(info, self.ITEMS, ["آبپاش و اتصالات."], samples=True)
        self.assertIn("برای چه کسانی: کشاورزان", out)
        self.assertTrue(any(x.startswith("دسته‌های کالا: ") and "اتصالات" in x and "شیرآلات" in x for x in out))
        self.assertTrue(any(x.startswith("از جمله: ") for x in out))
        self.assertTrue(any("09190000000" in x for x in out))
        self.assertNotIn("برای چه کسانی: کشاورزان", catalog_doc.about_extras(info, self.ITEMS, ["برای چه کسانی: کشاورزان"]))
        self.assertEqual(catalog_doc.about_extras(catalog_doc.StoreInfo(name="خالی"), [], []), [])

    def test_comparison_cards_get_size_code_and_group_points(self):
        """کارتِ مقایسه با ویژگیِ کم، «تعداد سایز و کد»، «نمونه کد» و «گروه» را از دادهٔ ثبت‌شده می‌گیرد (پیش‌تر تقریباً خالی بود)."""
        cols = deck_doc._comparison_columns(self.ITEMS)
        first = " | ".join(cols[0]["points"])
        self.assertIn("تعداد سایز و کد: ۴۰", first)
        self.assertIn("نمونه کد: 0971-1", first)
        self.assertIn("گروه: اتصالات", first)
        self.assertGreaterEqual(len(cols[1]["points"]), 2)
