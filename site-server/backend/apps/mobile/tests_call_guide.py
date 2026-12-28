"""آزمون‌های «راهنمای زندهٔ تماس»: وارسیِ واقعیت‌ها، کفِ قیمت، ماندنِ ویرایشِ فروشگاه، تماسِ زنده، دسترسی‌ها و هوش مصنوعیِ خاموش.
اجرا: manage.py test apps.mobile.tests_call_guide
"""
import uuid
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.utils import timezone

from apps.compute import deferred
from apps.customers.models import Customer, Order, OrderItem
from apps.products.models import Product, ProductAttribute
from apps.stores.agent_settings import SalesAgentSettings
from apps.stores.models import Membership, Store, StoreProfile

from . import guide_ai, guide_check, guide_defaults, guide_facts, guide_playbook, tasks
from .models import CallGuideSession, MobileCall, PlaybookLine, ProductPricing
from .tests_base import BASE, MobileTestCase


class GuideCase(MobileTestCase):
    """فروشگاه با یک محصولِ قیمت‌دار و یک همکارِ پشتیبانی."""

    def setUp(self):
        """دادهٔ نمونه."""
        super().setUp()
        self.support = User.objects.create_user("support", "s@example.com", self.password, is_staff=True)
        Membership.objects.create(store=self.store, user=self.support, role=Membership.Role.SUPPORT)
        StoreProfile.objects.update_or_create(store=self.store, defaults={"shipping_policy": "ارسال به همهٔ شهرها ۳ تا ۵ روز کاری طول می‌کشد."})
        self.product = Product.objects.create(store=self.store, name="قهوه‌ساز دستی", price=Decimal("850000"), cost_price=Decimal("600000"),
                                              stock_quantity=7, currency="IRT")
        ProductAttribute.objects.create(product=self.product, key="جنس", value="استیل")
        self.url = f"/api/v1/stores/{self.store.pk}/call-guide/"

    def shop(self):
        """واقعیت‌های فروشگاه و محصول."""
        store = Store.objects.get(pk=self.store.pk)
        shop = guide_facts.shop_facts(store)
        return shop, guide_facts.product_facts(Product.objects.get(pk=self.product.pk), shop)

    def answer(self, key, product=True, **kw):
        """یک اعتراضِ رندرشده."""
        book = guide_playbook.render(Store.objects.get(pk=self.store.pk), Product.objects.get(pk=self.product.pk) if product else None, **kw)
        return next(ln for ln in book["sections"]["objection"] if ln["key"] == key)


class CheckTests(GuideCase):
    """وارسیِ جواب با دادهٔ فروشگاه."""

    def bad(self, text):
        """ایرادهای متن."""
        shop, facts = self.shop()
        return guide_check.problems(text, shop, facts)

    def test_true_statements_pass(self):
        """قیمتِ درست (هر دو شکلِ نوشتن) و زمانِ ارسالِ خودِ فروشگاه رد نمی‌شوند."""
        for text in ("قیمتش ۸۵۰٬۰۰۰ تومان است.", "قیمتش ۸۵۰ هزار تومان است.", "ارسالش ۳ تا ۵ روز کاری طول می‌کشد.",
                     "متوجه‌ام. بدنه‌اش استیل است."):
            self.assertEqual(self.bad(text), [], text)

    def test_invented_claims_are_rejected(self):
        """عدد، تخفیف، هدیه، ضمانت، قولِ زمان، ادعای درمانی/مالی و جملهٔ بلند رد می‌شوند."""
        for text in ("قیمتش ۷۰۰٬۰۰۰ تومان است.", "برای شما ۱۰ درصد تخفیف می‌گذارم.", "ده درصد ارزان‌تر حساب می‌کنم.",
                     "دو ساله ضمانت دارد.", "گارانتی دارد.", "ارسال رایگان است.", "همین امروز می‌رسد.", "برای درمان بیماری عالی است.",
                     "خرید کنید که سرمایه‌گذاری است.", "فقط امروز این قیمت است.", "بله. حتماً. همین است.",
                     "برای خودمان ۶۰۰٬۰۰۰ تومان افتاده.", "۵۰۰٬۰۰۰ تومان هم می‌دهم.", "دو روزه می‌رسد."):
            self.assertTrue(self.bad(text), text)

    def test_never_say_and_out_of_stock(self):
        """عبارتِ «هرگز نگو» و «موجود است» برای کالای تمام‌شده رد می‌شوند."""
        SalesAgentSettings.objects.update_or_create(store=self.store, defaults={"never_say": "مشکلی نیست"})
        Product.objects.filter(pk=self.product.pk).update(stock_quantity=0)
        self.assertTrue(self.bad("مشکلی نیست."))
        self.assertTrue(self.bad("بله موجود است."))

    def test_built_in_answers_never_break_the_rules(self):
        """جمله‌های آماده در حالت‌های گوناگون (بی‌محصول، تخفیف‌دار، ناموجود، استعلامی) از همان وارسی می‌گذرند."""
        variants = [{}, {"compare_at_price": Decimal("990000")}, {"stock_quantity": 0},
                    {"price": 0, "marketing_notes": "استعلام", "compare_at_price": None}]
        for change in [None] + variants:
            if change is not None:
                Product.objects.filter(pk=self.product.pk).update(**change)
            shop, facts = self.shop()
            for f in (facts, None):
                for ln in guide_defaults.build(shop, f, "علی", "out"):
                    if ln["section"] == "benefit" or not ln["text"]:
                        continue
                    self.assertEqual(guide_check.problems(ln["text"], shop, f), [], (change, ln["key"], ln["text"]))


class PlaybookTests(GuideCase):
    """پیش‌فرض‌ها، ویرایش‌ها و کفِ قیمت."""

    def test_defaults_use_real_data_without_ai(self):
        """قیمت، ارسال و موجودیِ واقعی؛ محصولِ استعلامی «۰ تومان» نمی‌گیرد."""
        self.assertIn("۸۵۰٬۰۰۰ تومان", self.answer("price")["text"])
        self.assertIn("۳ تا ۵ روز", self.answer("shipping")["text"])
        self.assertIn("موجود است", self.answer("stock")["text"])
        Product.objects.filter(pk=self.product.pk).update(price=0, marketing_notes="استعلام")
        self.assertIn("استعلام", self.answer("price")["text"])
        self.assertNotIn("۰ تومان", self.answer("price")["text"])

    def test_floor_is_a_private_hint_never_spoken(self):
        """کفِ قیمت فقط در راهنمای خودِ فروشنده است."""
        ProductPricing.objects.create(product=self.product, floor_price_override=Decimal("700000"))
        SalesAgentSettings.objects.update_or_create(store=self.store, defaults={"can_offer_discount": True})
        for key in ("expensive", "discount"):
            line = self.answer(key)
            self.assertNotIn("۷۰۰٬۰۰۰", line["text"])
        self.assertIn("۷۰۰٬۰۰۰", self.answer("expensive")["hint"])

    def test_edit_placeholders_warning_and_reset(self):
        """ویرایشِ فروشگاه با {قیمت} تازه می‌ماند، عددِ بی‌پشتوانه هشدار می‌گیرد و متنِ خالی به پیش‌فرض برمی‌گردد."""
        c = self.panel_client(self.support)
        r = c.put(self.url + "lines/", {"section": "objection", "key": "expensive", "text": "قیمتش {قیمت} است و می‌ارزد."}, format="json")
        self.assertEqual((r.status_code, r.data["warnings"]), (200, []))
        Product.objects.filter(pk=self.product.pk).update(price=Decimal("900000"))
        line = self.answer("expensive")
        self.assertEqual((line["source"], line["text"]), ("owner", "قیمتش ۹۰۰٬۰۰۰ تومان است و می‌ارزد."))
        r = c.put(self.url + "lines/", {"section": "objection", "key": "expensive", "text": "۱۰۰ هزار تومان تخفیف دارد."}, format="json")
        self.assertTrue(r.data["warnings"])
        c.put(self.url + "lines/", {"section": "objection", "key": "expensive", "text": ""}, format="json")
        self.assertEqual(self.answer("expensive")["source"], "default")
        self.assertFalse(PlaybookLine.objects.exists())

    def test_custom_objection_and_hidden_line(self):
        """سطرِ خودساخته اضافه و حذف می‌شود؛ سطرِ پنهان در تماس نمی‌آید ولی در ویرایش هست."""
        c = self.panel_client(self.support)
        r = c.put(self.url + "lines/", {"section": "objection", "title": "رنگ دیگر دارید؟", "text": "کدام رنگ مدِ نظرتان است؟"}, format="json")
        key = r.data["key"]
        self.assertEqual(self.answer(key)["title"], "رنگ دیگر دارید؟")
        c.put(self.url + "lines/", {"section": "objection", "key": "noneed", "hidden": True}, format="json")
        live = c.get(self.url + "live/").data
        self.assertNotIn("noneed", [ln["key"] for ln in live["sections"]["objection"]])
        edit = c.get(self.url + "lines/").data
        self.assertIn("noneed", [ln["key"] for ln in edit["sections"]["objection"]])
        c.put(self.url + "lines/", {"section": "objection", "key": key, "text": ""}, format="json")
        self.assertFalse(PlaybookLine.objects.filter(key=key).exists())
        self.assertEqual(c.put(self.url + "lines/", {"section": "objection", "key": "zzz", "text": "x"}, format="json").status_code, 400)


class AiTests(GuideCase):
    """آماده‌سازیِ هوش مصنوعی: وارسی، ماندنِ ویرایش‌ها و حالتِ خاموش."""

    def run_with(self, answers=None, error=None):
        """کارِ پس‌زمینه را همان‌جا با مدلِ ساختگی اجرا می‌کند."""
        call = mock.Mock(side_effect=error) if error else mock.Mock(return_value=({"answers": answers, "benefits": ["بدنهٔ استیل"]}, None))
        with mock.patch("apps.ai.services.recorded_json_call", call), \
                mock.patch("services.ai.gateway.text_provider", mock.Mock()), \
                mock.patch.object(tasks.prepare_call_playbook, "delay", side_effect=lambda s, p: tasks.prepare_call_playbook(s, p)):
            r = self.panel_client(self.support).post(self.url + "prepare/", {"product": self.product.pk}, format="json")
        self.assertEqual(r.status_code, 202)
        return r.data["ai"]

    def test_good_answers_used_bad_dropped_owner_kept(self):
        """جوابِ سالم استفاده می‌شود، جوابِ ساختگی نه، و ویرایشِ فروشگاه رونویسی نمی‌شود."""
        self.panel_client(self.support).put(self.url + "lines/", {"section": "objection", "key": "think", "product": self.product.pk,
                                                                   "text": "متنِ خودم."}, format="json")
        state = self.run_with({"expensive": "حق دارید. بدنه‌اش استیل است و قیمتش ۸۵۰٬۰۰۰ تومان.",
                               "discount": "بله، ۲۰ درصد تخفیف دارد.", "think": "جوابِ هوش مصنوعی."})
        self.assertEqual(state["state"], "done")
        self.assertIn("کنار گذاشته", state["message"])
        self.assertEqual(self.answer("expensive")["source"], "ai")
        self.assertEqual(self.answer("discount")["source"], "default")
        think = self.answer("think")
        self.assertEqual((think["source"], think["text"]), ("owner", "متنِ خودم."))
        self.run_with({"think": "پیشنهادِ دوباره."})
        self.assertEqual(self.answer("think")["text"], "متنِ خودم.")

    def test_stale_ai_answer_disappears_when_price_changes(self):
        """قیمت که عوض شد، جوابِ کهنهٔ هوش مصنوعی دیگر نشان داده نمی‌شود."""
        self.run_with({"expensive": "قیمتش ۸۵۰٬۰۰۰ تومان است و می‌ارزد."})
        Product.objects.filter(pk=self.product.pk).update(price=Decimal("950000"))
        line = self.answer("expensive")
        self.assertEqual(line["source"], "default")
        self.assertNotIn("۸۵۰", line["text"])

    def test_model_off_keeps_built_in_answers_and_queues(self):
        """سرورِ پردازش خاموش: درخواست در صف می‌رود و صفحه با جمله‌های آماده کار می‌کند؛ بدونِ صف «ناموفق» می‌شود."""
        with mock.patch.object(deferred, "defer", return_value={"uid": "x"}):
            self.assertEqual(self.run_with(error=deferred.StillDown("off"))["state"], "queued")
        with mock.patch.object(deferred, "defer", return_value=None):
            self.assertEqual(self.run_with(error=deferred.StillDown("off"))["state"], "failed")
        live = self.panel_client(self.support).get(self.url + "live/", {"product": self.product.pk}).data
        self.assertEqual(len(live["sections"]["objection"]), 13)
        self.assertEqual(deferred.FEATURES["mobile.playbook"]["fn"], "apps.mobile.guide_ai:deferred_prepare")
        with self.assertRaises(deferred.StillDown), mock.patch.object(guide_ai, "generate", side_effect=deferred.StillDown("off")):
            guide_ai.deferred_prepare(self.store, product_id=None)

    def test_live_never_calls_the_model(self):
        """صفحهٔ تماس هیچ درخواستِ هوش مصنوعی نمی‌فرستد."""
        with mock.patch("apps.ai.services.recorded_json_call") as call:
            self.assertEqual(self.panel_client(self.support).get(self.url + "live/").status_code, 200)
        call.assert_not_called()


class LiveTests(GuideCase):
    """تماسِ زنده، کارتِ مشتری، ذخیره و گزارش."""

    def setUp(self):
        """مشتری با یک سفارش و یک تماسِ قبلی، و گوشیِ همکار."""
        super().setUp()
        self.customer = Customer.objects.create(store=self.store, name="مریم رضایی", phone="0912 123 4567")
        order = Order.objects.create(store=self.store, customer=self.customer, status=Order.Status.CONFIRMED, total=850000)
        OrderItem.objects.create(order=order, product=self.product, quantity=1, unit_price=850000)
        self.phone = self.device_client()
        MobileCall.objects.create(number="989121234567", started_at=timezone.now() - timezone.timedelta(days=3),
                                  device=None, summary="x")
        self.client_ = self.panel_client(self.support)

    def ring(self):
        """گوشی تماسِ زنده را خبر می‌دهد."""
        return self.phone.post(BASE + "calls/live/", {"number": "09121234567", "direction": "in"}, format="json").data["uid"]

    def test_live_call_switches_with_caller_card(self):
        """تماسِ زنده با نام، آخرین سفارش، محصولِ همان سفارش و سلامِ شخصی."""
        self.assertIsNone(self.client_.get(self.url + "poll/").data["call"])
        uid = self.ring()
        self.assertEqual(self.client_.get(self.url + "poll/").data["call"]["uid"], uid)
        data = self.client_.get(self.url + "live/").data
        self.assertEqual((data["caller"]["name"], data["product"]["id"]), ("مریم رضایی", self.product.pk))
        self.assertEqual(data["caller"]["orders"][0]["items"], ["قهوه‌ساز دستی × 1"])
        self.assertIn("مریم رضایی", data["sections"]["opening"][0]["text"])
        # تماس که تمام شد، صفحه با شناسهٔ همان تماس هنوز کارتِ مشتری و سلامِ «ورودی» را دارد
        MobileCall.objects.filter(uid=uid).update(live=False)
        after = self.client_.get(self.url + "live/", {"call": uid, "number": "09121234567", "direction": "in"}).data
        self.assertEqual((after["call"]["uid"], after["caller"]["name"]), (uid, "مریم رضایی"))
        self.assertIn("بفرمایید", after["sections"]["opening"][0]["text"])

    def test_manual_call_and_contacts(self):
        """تماسِ دستی با مشتریِ انتخاب‌شده؛ شروعِ خروجی جملهٔ «تماس می‌گیرم» دارد."""
        found = self.client_.get(self.url + "contacts/", {"q": "مریم"}).data["results"]
        self.assertEqual(found[0]["id"], self.customer.pk)
        data = self.client_.get(self.url + "live/", {"customer": self.customer.pk}).data
        self.assertIsNone(data["call"])
        self.assertIn("تماس می‌گیرم", data["sections"]["opening"][0]["text"])

    def test_session_saved_once_shown_on_call_and_counted(self):
        """ذخیرهٔ دوباره تکراری نمی‌سازد؛ یادداشت در جزئیاتِ تماس و شمارش در گزارش می‌آید."""
        uid = self.ring()
        key = str(uuid.uuid4())
        body = {"call_uid": uid, "number": "09121234567", "name": "مریم", "customer_id": self.customer.pk, "notes": "دو تا می‌خواهد",
                "outcome": "sale", "ended": True,
                "taps": [{"key": "expensive", "title": "گران است", "answer": "الف", "at": timezone.now().isoformat()}]}
        for _ in range(2):
            self.assertEqual(self.client_.put(self.url + f"sessions/{key}/", body, format="json").status_code, 200)
        self.assertEqual(CallGuideSession.objects.count(), 1)
        self.assertEqual(CallGuideSession.objects.get().taps.count(), 1)
        self.assertIsNone(self.client_.get(self.url + "poll/").data["call"])
        detail = self.panel_client(self.boss).get(BASE + f"calls/{uid}/").data
        self.assertEqual(detail["guide"][0]["notes"], "دو تا می‌خواهد")
        recent = self.client_.get(self.url + "sessions/").data["results"]
        self.assertEqual((recent[0]["client_key"], recent[0]["outcome_label"]), (key, "فروش شد"))
        self.assertEqual(self.client_.get(self.url + "products/", {"q": "قهوه"}).data["results"][0]["id"], self.product.pk)
        report = self.client_.get(self.url + "report/").data
        row = report["objections"][0]
        self.assertEqual((report["calls"], row["count"], row["sales"], row["answers"][0]["sales"]), (1, 1, 1, 1))
        card = self.client_.get(self.url + "live/", {"customer": self.customer.pk}).data["caller"]
        self.assertIn("دو تا می‌خواهد", [c["notes"] for c in card["calls"]])
        self.assertEqual(self.client_.put(self.url + f"sessions/{uuid.uuid4()}/", {"outcome": "zzz"}, format="json").status_code, 400)

    def test_other_shop_gets_404_and_viewer_cannot_write(self):
        """غیرعضو ۴۰۴ می‌گیرد، نقشِ بی‌دسترسی ۴۰۳، بازدیدکننده فقط می‌خواند و شناسهٔ فروشگاهِ دیگر پذیرفته نمی‌شود."""
        key = str(uuid.uuid4())
        self.client_.put(self.url + f"sessions/{key}/", {"notes": "محرمانه"}, format="json")
        stranger = User.objects.create_user("stranger", password="x", is_staff=True)
        other = Store.objects.create(owner=stranger, name="فروشگاه دیگر")
        c = self.panel_client(stranger)
        for path in ("live/", "poll/", "contacts/", "products/", "lines/", "sessions/", "report/"):
            self.assertEqual(c.get(self.url + path).status_code, 404, path)
        self.assertEqual(c.put(self.url + "lines/", {"section": "objection", "key": "think", "text": "x"}, format="json").status_code, 404)
        self.assertEqual(c.post(self.url + "prepare/", {}, format="json").status_code, 404)
        mine = f"/api/v1/stores/{other.pk}/call-guide/"
        self.assertEqual(c.put(mine + f"sessions/{key}/", {"notes": "y"}, format="json").status_code, 404)
        self.assertEqual(CallGuideSession.objects.get().notes, "محرمانه")
        data = c.get(mine + "live/", {"customer": self.customer.pk, "product": self.product.pk}).data
        self.assertIsNone(data["caller"])
        self.assertIsNone(data["product"])
        self.assertEqual(c.put(mine + "lines/", {"section": "objection", "key": "think", "text": "x", "product": self.product.pk},
                               format="json").status_code, 404)
        self.assertEqual(self.panel_client(self.staff).get(self.url + "live/").status_code, 403)     # نقشِ بازاریابی
        viewer = User.objects.create_user("viewer", password="x")
        Membership.objects.create(store=self.store, user=viewer, role=Membership.Role.VIEWER)
        v = self.panel_client(viewer)
        self.assertEqual(v.get(self.url + "live/").status_code, 200)
        self.assertEqual(v.put(self.url + f"sessions/{uuid.uuid4()}/", {}, format="json").status_code, 403)

    def test_phone_of_two_shops_is_private_to_its_user(self):
        """کسی که عضوِ دو فروشگاه است، تماسش به همکارانِ هیچ‌کدام نشان داده نمی‌شود، فقط به خودش."""
        second = Store.objects.create(owner=self.boss, name="دومی")
        Membership.objects.create(store=second, user=self.staff, role=Membership.Role.MARKETING)
        Membership.objects.filter(store=self.store, user=self.staff).update(role=Membership.Role.SUPPORT)
        uid = self.ring()
        self.assertIsNone(self.client_.get(self.url + "poll/").data["call"])
        self.assertEqual(self.panel_client(self.staff).get(self.url + "poll/").data["call"]["uid"], uid)
