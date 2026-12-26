"""دورِ «آمادگیِ بازار» (۱۲/۰۵): نامِ فارسیِ برند، جای‌گیرهای «[…]»، هم‌خوانیِ شمارِ خط‌ها، عقب‌نشینیِ پولیشِ هوش مصنوعی، جابه‌جاییِ تاریخِ برنامه،
لینکِ ردیابی‌شده، متنِ گویندهٔ بی‌تکرار و هم‌پوشانیِ دو برنامه.

هیچ دادهٔ واقعی‌ای این‌جا نیست: فروشگاهِ ساختگیِ «ABAone» با نامِ فارسیِ «اباوان» و دانشِ برندِ ساختگی. هیچ شبکه‌ای صدا زده نمی‌شود.
"""
import datetime as dt
import re

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.campaigns.tasks_board import CampaignTask
from apps.products.models import Category, Product, ProductAttribute, ProductVariant
from apps.stores.models import Store, StoreProfile

from . import ai as plan_ai
from . import clock, drafts, facts as facts_mod, knowledge, lines, planner, producers, refs, repair, runner, shift, slots, tracking
from .models import PlanItem
from .testkit import make_store

RULES = """دانشِ برندِ ABAone — برگرفته از سایتِ abaone.test در 2026-12-03؛ نمونهٔ آزمون.
۱) خلاصه: آبپاش و اتصالات برای مزرعه. هر کالا با جدولِ سایز.
آبپاش و اتصالاتِ آبیاری برای مزرعه؛ هر کالا با جدولِ سایز.

۴) روندِ سفارش (به‌نوشتهٔ سایت):
   ۱. ورود با موبایل: شمارهٔ موبایل را می‌دهید و با کدِ پیامکی وارد می‌شوید.
   ۲. فرمِ همکاری: نامِ فروشگاه و شهر را می‌نویسید.
   ۳. بررسی و تأیید: درخواست را بررسی می‌کنیم.

۵) پرسش‌های پرتکرار (پاسخ‌ها عیناً از سایت):
   پرسش: چه کسی می‌تواند همکار شود؟
   پاسخ: هر فروشگاهی که لوازمِ آبیاری می‌فروشد.
   پرسش: قیمت کجاست؟
   پاسخ: کنارِ هر سایز در جدولِ سایزها؛ اگر نبود استعلام بزنید.
   پرسش: پرداخت چطور است؟
   پاسخ: بعد از پیش‌فاکتور؛ روشِ آن هماهنگ می‌شود.
   پرسش: ارسال؟
   پاسخ: بسته به مقصد است و هماهنگ می‌شود.
   پرسش: ثبت‌نام لازم است؟
   پاسخ: فقط با شمارهٔ موبایل؛ رمز لازم نیست.
"""


def make_latin_store(*, brand_fa: str = "", rules: str = RULES, products: int = 4):
    """فروشگاهِ ساختگیِ لاتین‌نام با تلفن/واتساپ/سایت، دانشِ برند و چند دستهٔ محصول (برای فروشگاهِ چندخطی)."""
    owner = User.objects.create_user(f"mf-{User.objects.count()}", password="x")
    store = Store.objects.create(
        owner=owner, name="ABAone", business_type="آبپاش، اتصالات و شیرآلاتِ آبیاری، مستقیم از تولیدکننده", brand_name_fa=brand_fa,
        description="آبپاش و اتصالاتِ آبیاری برای مزرعه. هر کالا با جدولِ سایزهایش، مستقیم از تولیدکننده.\nآبپاش و اتصالات برای مزرعه؛ مستقیم از تولیدکننده.\nگروه‌های کالا در سایت: الف — ۳ خانواده.",
        target_audience="کشاورزان و باغداران", contact={"phone": "09190000000"}, social_links={"website": "https://abaone.test", "whatsapp": "https://wa.me/989190000000"})
    StoreProfile.objects.update_or_create(store=store, defaults={"tone": "ساده و فنی", "business_rules": rules, "pronunciations": {"ABAone": "اباوان"}})
    store = Store.objects.get(pk=store.pk)                                   # نمونهٔ تازه: پروفایلِ کَش‌شدهٔ سیگنال نباید جلوی دادهٔ تازه را بگیرد
    for i, cname in enumerate(("آبپاش", "شیرآلات", "اتصالِ سریع", "رایزر")):
        cat = Category.objects.create(store=store, name=cname)
        for k in range(products // 4 + 1):
            p = Product.objects.create(store=store, category=cat, name=f"{cname} نمونه {k + 1}", short_description=f"{cname} از گروه {cname}", price=0,
                                       marketing_notes="قیمت منتشر نشده؛ استعلام")
            ProductVariant.objects.create(product=p, name="سایز ۱", sku=f"MF{cat.pk}{k}", stock_quantity=0)            # ⇒ خط جدولِ سایز و کد دارد (variants > ۰)
            ProductAttribute.objects.create(product=p, key="گروه کالا", value=cname)
            ProductAttribute.objects.create(product=p, key="تعداد سایز", value="۴۱")                                    # ⇒ خط جدولِ سایز دارد (variants > ۰)
            ProductAttribute.objects.create(product=p, key="سایز (mm)", value="75، 63، 90، 110")
            ProductAttribute.objects.create(product=p, key="نشانی در سایت", value=f"https://abaone.test/p/{cat.pk}-{k}")
    return owner, store


class BrandNameTests(TestCase):
    """نامِ فارسیِ برند: انتخابِ صریح، املای تلفظِ ساده، فروشگاهِ فارسی‌نام؛ و ورودش به متنِ پیش‌نویس‌ها و هشتگ‌ها."""

    def test_display_name_precedence(self):
        """صریح ⇒ تلفظِ ساده برای نامِ لاتین ⇒ خودِ نام؛ تلفظِ دارای اعراب/فاصله نامِ نمایشی نمی‌شود."""
        from apps.stores import brand

        owner, store = make_latin_store(brand_fa="")
        self.assertEqual(brand.display_name(store), "اباوان")                                # از تلفظِ ساده
        store.brand_name_fa = "آباوان"
        self.assertEqual(brand.display_name(store), "آباوان")                                # انتخابِ صریح
        store.brand_name_fa = ""
        store.profile.pronunciations = {"ABAone": "اَبا وان"}
        self.assertEqual(brand.display_name(store), "ABAone")                                # تلفظِ صدا نامِ نمایشی نیست
        _o, fa_store, _p = make_store()
        self.assertEqual(brand.display_name(fa_store), "باشگاه نمونه")                        # فارسی‌نام دست‌نخورده

    def test_drafts_use_the_persian_brand_and_hashtag(self):
        """کپشن، هشتگ و امضای ایمیل نامِ فارسی دارند؛ «ABAone» لاتین وسطِ جمله و «#ABAone» نمی‌آید (نشانیِ سایت لاتین می‌ماند)."""
        _owner, store = make_latin_store(brand_fa="اباوان")
        f = facts_mod.store_facts(store)
        self.assertEqual(f["brand"], "اباوان")
        for kind, pillar in (("post", "intro"), ("carousel", "how"), ("story", "series"), ("reel", "offer")):
            text = drafts.content_draft(kind, pillar, f)
            self.assertNotIn("ABAone", text, (kind, pillar))
        self.assertIn("#اباوان", drafts.hashtags_for(f))
        self.assertNotIn("#ABAone", " ".join(drafts.hashtags_for(f)))
        email = drafts.email_draft(f, "intro")
        self.assertIn("اباوان", email)
        self.assertNotIn("ABAone", email)

    def test_description_is_deduped_and_has_no_iso_date_in_persian_text(self):
        """توضیحِ فروشگاه: جملهٔ هم‌معنا دوباره نمی‌آید؛ تاریخِ میلادیِ ISO در دانشِ برند ⇒ شمسی (گامِ brand، اجرای دوباره بی‌اثر)."""
        _owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store)
        rep = repair.fix_brand(store, lambda m: None)
        store.refresh_from_db()
        store.profile.refresh_from_db()
        self.assertEqual(rep["description"], 1)
        self.assertEqual(store.description.count("مستقیم از تولیدکننده"), 1)
        self.assertNotRegex(store.profile.business_rules, r"20\d\d-\d\d-\d\d")
        self.assertIn("۱۴۰۵/۰۹/۱۲", store.profile.business_rules)
        again = repair.fix_brand(store, lambda m: None)
        self.assertEqual((again["description"], again["rules"]), (0, 0))

    def test_brand_repair_rewrites_unedited_items_and_leaves_decided_ones(self):
        """گامِ brand: «ABAone»ِ داخلِ پیش‌نویس‌ها ⇒ «اباوان» (هشتگ هم)؛ کارِ تأییدشده و نشانیِ لاتین دست‌نخورده."""
        _owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store)
        a, b = plan.items.get(key="d04.post.1"), plan.items.get(key="d09.post.2")
        a.draft = "کپشن از ABAone #ABAone سایت: abaone.test"
        b.draft, b.decision = "کپشن از ABAone", "approved"
        a.save()
        b.save()
        repair.fix_brand(store, lambda m: None)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual(a.draft, "کپشن از اباوان #اباوان سایت: abaone.test")
        self.assertEqual(b.draft, "کپشن از ABAone")


class SlotTests(TestCase):
    """جای‌گیرهای «[…]»: پرشدن از دانشِ برند، ماندنِ جای‌گیرِ فقط-مالک، بسته‌شدنِ تأیید."""

    def setUp(self):
        """فروشگاهِ ساختگی با دانشِ برند + برنامهٔ دو هفته."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.plan, _ = planner.ensure_plan(self.store, self.owner)
        self.f = facts_mod.store_facts(self.store)

    def test_knowledge_is_parsed(self):
        """روندِ سفارش و پرسش‌وپاسخ از متنِ دانشِ برند خوانده می‌شود."""
        k = knowledge.parse(RULES)
        self.assertEqual([s["title"] for s in k["steps"]], ["ورود با موبایل", "فرمِ همکاری", "بررسی و تأیید"])
        self.assertEqual(len(k["faq"]), 5)
        self.assertTrue(all(x["q"] and x["a"] for x in k["faq"]))

    def test_how_and_faq_drafts_have_no_open_slot_and_faq_rotates(self):
        """«چطور کار می‌کند» قدم‌های واقعی را می‌نویسد؛ «پرسش‌ها» از پرسش‌وپاسخ؛ دو کارِ هم‌زاویه همان پرسش‌ها را تکرار نمی‌کنند."""
        # قدم‌های ثبت‌شدهٔ این فروشگاه مالِ همکار است: کارِ اول مسیرِ خریدِ مشتری، کارِ بعد همان قدم‌ها برای همکار (4.54)
        buyer, partner = (drafts.content_draft("post", "how", self.f, variant=v) for v in (0, 1))
        self.assertEqual((slots.open_slots(buyer), slots.open_slots(partner)), ([], []))
        self.assertIn("استعلامِ قیمت", buyer)
        self.assertNotIn("فرمِ همکاری", buyer)
        self.assertIn("ورود با موبایل", partner)
        q0, q1 = drafts.content_draft("post", "faq", self.f, variant=0), drafts.content_draft("story", "faq", self.f, variant=1)
        self.assertEqual((slots.open_slots(q0), slots.open_slots(q1)), ([], []))
        self.assertNotEqual(q0, q1)
        self.assertIn("چه کسی می‌تواند همکار شود؟", q0)

    def test_owner_only_pillar_keeps_its_slots_and_blocks_approval(self):
        """«پشتِ صحنه» جای‌گیرِ فقط-مالک دارد ⇒ NEEDS_YOU و تأیید ۴۰۹؛ بعد از ویرایش و پرکردن تأیید باز می‌شود."""
        runner.run_plan(self.plan, force=True, kinds_only={"post"})
        item = self.plan.items.get(key="d13.post.3")
        self.assertEqual(item.status, PlanItem.Status.NEEDS_YOU)
        self.assertIn("[کارِ واقعیِ تیم]", item.meta["open_slots"])
        from rest_framework.test import APIClient

        c = APIClient()
        c.force_authenticate(self.owner)
        url = f"/api/v1/stores/{self.store.pk}/marketing-plan/items/{item.pk}/"
        r = c.patch(url, {"decision": "approved"}, format="json")
        self.assertEqual(r.status_code, 409, r.data)
        self.assertTrue(r.data["open_slots"])
        filled = item.draft.replace("[کارِ واقعیِ تیم]", "بسته‌بندیِ یک سفارش").replace("[دلیلِ واقعی]", "تا کدِ درست برسد")
        r = c.patch(url, {"draft": filled}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["item"]["open_slots"], [])
        self.assertEqual(c.patch(url, {"decision": "approved"}, format="json").status_code, 200)

    def test_no_ready_item_keeps_an_open_bracket_after_a_full_run(self):
        """بعد از اجرای کاملِ برنامه هیچ کارِ DRAFTED/READY جای‌گیرِ پرنشده ندارد؛ هر کارِ دارای جای‌گیر NEEDS_YOU است."""
        runner.run_plan(self.plan, force=True, kinds_only={"post", "carousel", "story", "reel", "email", "profile"})
        for it in self.plan.items.all():
            if slots.has_open(it.draft):
                self.assertEqual(it.status, PlanItem.Status.NEEDS_YOU, it.key)
                self.assertTrue(it.meta.get("open_slots"), it.key)
            elif it.status in (PlanItem.Status.DRAFTED, PlanItem.Status.READY):
                self.assertNotIn("[", re.sub(r"\[ \]", "", it.draft), it.key)

    def test_design_annotations_are_not_open_slots(self):
        """«[دکمه: panel.example.ir]» یادداشتِ طراحیِ مقداردار است، جای‌گیر نیست؛ «[دکمه: ]» خالی و «[نخستین قدمِ مشتری]» جای‌گیرند."""
        self.assertEqual(slots.open_slots("فریمِ آخر: [دکمه: panel.example.ir] و [لینک: https://x.test]"), [])
        self.assertEqual(slots.open_slots("[نخستین قدمِ مشتری] و [دکمه: ] و [ ]"), ["[نخستین قدمِ مشتری]", "[دکمه: ]"])
        self.assertFalse(slots.has_open("متن [تصویر: نمای نزدیک]"))

    def test_fill_known_repairs_an_old_template(self):
        """پیش‌نویسِ قدیمیِ پرنشده با واقعیت‌های فروشگاه پر می‌شود؛ جای‌گیرِ فقط-مالک می‌ماند؛ اجرای دوباره بی‌اثر."""
        old = "قدمِ ۱: [نخستین قدمِ مشتری]\nقدمِ ۲: [قدمِ بعد]\nپرسش ۱ و پاسخِ کوتاه: [از قوانینِ فروشگاه]\nیک کارِ روزمره: [کارِ واقعیِ تیم]"
        new = slots.fill_known(old, self.f)
        self.assertIn("ورود با موبایل", new)
        self.assertIn("فرمِ همکاری", new)
        self.assertNotIn("[از قوانینِ فروشگاه]", new)
        self.assertEqual(slots.open_slots(new), ["[کارِ واقعیِ تیم]"])
        self.assertEqual(slots.fill_known(new, self.f), new)

    def test_drafts_repair_redrafts_unedited_and_keeps_polished(self):
        """گامِ drafts: پیش‌نویسِ دست‌نخورده با قالبِ تازه ساخته می‌شود؛ پولیش‌شده فقط جای‌گیرِ قابلِ‌پرشدنش پر می‌شود."""
        runner.run_plan(self.plan, force=True, kinds_only={"post"})
        a, b = self.plan.items.get(key="d04.post.1"), self.plan.items.get(key="d09.post.2")
        a.draft = "قدمِ ۱: [نخستین قدمِ مشتری]"
        a.meta = {**a.meta, "polished": True}
        b.draft = "پرسش ۱ و پاسخِ کوتاه: [از قوانینِ فروشگاه]"
        a.save()
        b.save()
        repair.fix_drafts(self.store, lambda m: None)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertIn("ورود با موبایل", a.draft)                      # پولیش‌شده: فقط جای‌گیر پر شد
        self.assertNotIn("[", b.draft)                                 # دست‌نخورده: دوباره ساخته شد
        self.assertIn("نوع: پستِ تصویری", b.draft)


class NoopPolishRepairTests(TestCase):
    """«پولیش‌شده»ی قدیمی که فقط همان قالبِ قاعده‌محور بود (پولیشِ قدیمی خروجیِ بی‌تغییر را هم «انجام‌شده» می‌گرفت) دوباره ساخته می‌شود؛ بازنویسیِ واقعی می‌ماند."""

    def setUp(self):
        """فروشگاهِ ساختگی + برنامهٔ دو هفته با پیش‌نویس‌ها."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.plan, _ = planner.ensure_plan(self.store, self.owner)
        runner.run_plan(self.plan, force=True, kinds_only={"carousel", "story"})
        self.f = facts_mod.store_facts(self.store)

    def test_unchanged_polish_is_redrafted_but_a_real_rewrite_is_kept(self):
        """polished=True + متنِ قالبِ قدیمی (برچسب‌های «۱) اسلاید — …») ⇒ با قالبِ تازه ساخته و دوباره ai_wait؛ متنِ واقعاً بازنویسی‌شده دست نمی‌خورد."""
        a = self.plan.items.get(key="d02.carousel.1")
        tpl = drafts.content_draft("carousel", "intro", self.f)
        legacy = re.sub(r"اسلاید [۰-۹0-9]+\) ", lambda m: "  1) اسلاید — ", tpl).replace("اسلاید ۱ (جلد): ", "قلاب (جملهٔ اول): ")   # شکلِ قدیمیِ همان متن
        legacy = legacy.replace(drafts.NOTE_PLAIN, drafts.NOTE_SLOTS)
        self.assertIn("اسلاید — ", legacy)
        a.draft, a.ai_wait = legacy, False
        a.meta = {**a.meta, "polished": True}
        a.save()
        b = self.plan.items.get(key="d02.story.1")
        rewritten = "نوع: استوری (۹:۱۶)\nآبیاریِ مزرعه را با یک نگاهِ تازه ببینید؛ جدولِ سایز و کدِ هر قطعه همین‌جاست و لازم نیست حدس بزنید که کدام اتصال به لولهٔ شما می‌خورد.\nپیام بدهید تا راهنمایی کنیم."
        b.draft, b.ai_wait = rewritten, False
        b.meta = {**b.meta, "polished": True}
        b.save()
        repair.fix_drafts(self.store, lambda m: None)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertNotIn("اسلاید — ", a.draft)                         # قالبِ تازه
        self.assertNotIn("[ ]", a.draft)                               # پانوشتِ «هرچه در [ ] …» بی‌جای‌گیر نمی‌ماند
        self.assertTrue(a.ai_wait)                                     # دوباره در صفِ پولیش
        self.assertFalse(a.meta.get("polished"))
        self.assertEqual(b.draft.split("\n")[1], rewritten.split("\n")[1])   # بازنویسیِ واقعی سالم
        self.assertTrue(b.meta.get("polished"))

    def test_noop_helper_threshold(self):
        """noop_polish: همان قالب ⇒ True؛ متنِ تازه ⇒ False؛ متنِ بی‌خطِ معنادار ⇒ False."""
        tpl = drafts.content_draft("carousel", "intro", self.f)
        self.assertTrue(repair.noop_polish(tpl, tpl))
        self.assertFalse(repair.noop_polish("یک متنِ کاملاً تازهٔ بلند دربارهٔ چیزی دیگر که در قالب نیست و نبوده است.\nجملهٔ دومِ بلندِ دیگری هم اینجاست برای آزمون.", tpl))
        self.assertFalse(repair.noop_polish("", tpl))

    def test_email_has_no_repeated_question_or_second_contact_line(self):
        """ایمیل: پرسشِ یکسان فقط یک نکته می‌سازد و شمارهٔ تماس فقط یک بار (در فراخوان) می‌آید."""
        for pillar in ("offer", "intro", "how"):
            text = drafts.email_draft(self.f, pillar)
            bullets = [ln for ln in text.split("\n") if ln.startswith("• ")]
            questions = [b.split("؟")[0] for b in bullets if "؟" in b]
            self.assertEqual(len(questions), len(set(questions)), text)
            self.assertLessEqual(text.count("09190000000"), 1, text)

    def test_footer_note_follows_the_slots_and_annotations_lose_their_brackets(self):
        """sync_note: بی‌جای‌گیر ⇒ پانوشتِ ساده؛ fill_known: «[دکمه: x]» ⇒ «دکمه: x» (کروشهٔ طراحی شبیهِ جای‌گیرِ پرنشده نیست)."""
        note = drafts.NOTE_SLOTS
        self.assertEqual(drafts.sync_note("متن\n\n" + note), "متن\n\n" + drafts.NOTE_PLAIN)
        self.assertEqual(drafts.sync_note("متن [کارِ واقعیِ تیم]\n\n" + note), "متن [کارِ واقعیِ تیم]\n\n" + note)
        out = slots.fill_known("فریمِ آخر: [دکمه: panel.example.ir] و [نخستین قدمِ مشتری]", self.f)
        self.assertIn("«دکمه: panel.example.ir»", out)
        self.assertNotIn("[دکمه", out)


class LineNumberTests(TestCase):
    """ایرادِ «۳۱۸ به‌جای ۳۲۵»: شمارِ داخلِ پیش‌نویسِ هر کارِ خط باید همیشه با ``meta.line`` یکی باشد."""

    LINE = {"category_id": 1, "name": "اتصالِ سریع", "key": "c1", "families": 26, "variants": 325, "product_id": 1, "product_name": "x", "sample_names": [], "column_notes": []}

    def test_sync_numbers_replaces_only_the_stats(self):
        """«n خانواده، m کدِ کالا» با آمارِ خط عوض می‌شود؛ متنِ دیگر و عددِ دیگر دست نمی‌خورد؛ اجرای دوباره بی‌اثر."""
        old = "ریلزِ «اتصالِ سریع» — ۲۶ خانواده، ۳۱۸ کدِ کالا؛ سبک: glassmorphism · قاب: 9:16"
        new = lines.sync_numbers(old, self.LINE)
        self.assertIn("۲۶ خانواده، ۳۲۵ کدِ کالا", new)
        self.assertIn("قاب: 9:16", new)
        self.assertEqual(lines.sync_numbers(new, self.LINE), new)
        self.assertEqual(lines.number_problems(old, self.LINE), ["۲۶ خانواده، ۳۱۸ کدِ کالا"])
        self.assertEqual(lines.number_problems(new, self.LINE), [])

    def test_repair_linesync_fixes_stale_reel_and_catalog_drafts(self):
        """پیش‌نویسِ ریلز و کاتالوگِ کهنه (۳۱۸) با گامِ linesync ⇒ ۳۲۵؛ هیچ عددی با meta.line نمی‌خواند."""
        _owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, key="lines")
        for it in plan.items.filter(kind__in=("line_reel", "line_catalog")):
            ln = it.meta["line"]
            it.draft = f"متن — {lines.stats_text({**ln, 'variants': 318})}؛ ادامه"
            it.save()
        repair.fix_linesync(store, lambda m: None)
        for it in plan.items.filter(kind__in=lines.LINE_KINDS):
            ln = it.meta.get("line") or {}
            if ln:
                self.assertEqual(lines.number_problems(it.draft, ln), [], it.key)


class PolishBackoffTests(TestCase):
    """طوفانِ تکرارِ هوش مصنوعی: عقب‌نشینیِ پلکانی، «همان قالب» ⇒ ai_wait نمی‌ماند-پاک-نمی‌شود، «گره سرگرم» شکست نیست."""

    def setUp(self):
        """فروشگاه + برنامه + یک پیش‌نویسِ منتظرِ پولیش."""
        self.owner, self.store, _p = make_store()
        self.plan, _ = planner.ensure_plan(self.store, self.owner)
        runner.run_plan(self.plan, force=True, kinds_only={"carousel"})
        self.f = facts_mod.store_facts(self.store)
        self.item = self.plan.items.get(key="d02.carousel.1")
        self.assertTrue(self.item.ai_wait)

    def test_unchanged_template_does_not_clear_ai_wait(self):
        """اگر هوش مصنوعی همان قالب را برگرداند، ai_wait می‌ماند، شمارندهٔ noop می‌خورد و موعدِ تلاشِ بعد گذاشته می‌شود."""
        res = runner.polish_item(self.plan, self.item, self.f, ask=lambda s, p: {"draft": self.item.draft})
        self.assertTrue(res.startswith("unchanged:"), res)
        self.item.refresh_from_db()
        self.assertTrue(self.item.ai_wait)
        self.assertEqual(self.item.meta["polish"]["noop"], 1)
        self.assertTrue(self.item.meta["polish"]["next"])
        self.assertFalse(self.item.meta.get("polished"))

    def test_changed_text_clears_ai_wait_and_the_failure_state(self):
        """جوابِ تازه ⇒ ai_wait پاک، شمارنده‌های خطا و عقب‌نشینیِ برنامه برداشته."""
        runner._set_backoff(self.plan, {"fails": 2, "until": runner._until(30), "why": "x"})
        new = self.item.draft + "\nدعوتِ آخر برای شروع."
        self.assertEqual(runner.polish_item(self.plan, self.item, self.f, ask=lambda s, p: {"draft": new}), "ok")
        self.item.refresh_from_db()
        self.plan.refresh_from_db()
        self.assertFalse(self.item.ai_wait)
        self.assertEqual(runner.plan_backoff(self.plan), {})
        self.assertNotIn("polish", self.item.meta)

    def test_failure_backs_off_and_tick_stops_hammering(self):
        """شکستِ واقعی ⇒ عقب‌نشینیِ برنامه؛ تیکِ بعدی به هوش مصنوعی دست نمی‌زند (نه ۳ بار در هر تیک)."""
        calls = []

        def broken(store, prompt):
            """جوابِ خراب: اعتبارِ متیس تمام."""
            calls.append(1)
            raise RuntimeError("HTTP 402 insufficient credit")

        self.plan.items.exclude(pk=self.item.pk).update(decision="skipped")
        res = runner.tick(self.plan.pk, ask=broken)
        self.assertEqual(res["polished"], 0)
        self.assertEqual(len(calls), 1)                                     # بعد از اولین شکست همان تیک بقیه را نمی‌کوبد
        self.plan.refresh_from_db()
        self.assertEqual(runner.plan_backoff(self.plan)["fails"], 1)
        res2 = runner.tick(self.plan.pk, ask=broken)
        self.assertEqual(len(calls), 1)                                     # عقب‌نشینی: هیچ درخواستِ تازه‌ای
        self.assertEqual(res2.get("polish_backoff"), 1)

    def test_busy_node_is_not_a_failure(self):
        """«گره سرگرم/در صف» شکست نیست: شمارندهٔ خطا و عقب‌نشینیِ برنامه نمی‌خورد؛ فقط pending ثبت می‌شود."""
        from apps.ideabank import ai as idea_ai

        def busy(store, prompt):
            """گره سرگرم است."""
            raise idea_ai.AIUnavailable("هوش مصنوعیِ این فروشگاه هنوز در صفِ سرورِ پردازش است", parkable=True)

        res = runner.polish_item(self.plan, self.item, self.f, ask=busy)
        self.assertTrue(res.startswith("busy:"), res)
        self.item.refresh_from_db()
        self.plan.refresh_from_db()
        self.assertTrue(self.item.meta["polish"]["pending_since"])
        self.assertNotIn("fails", self.item.meta["polish"])
        self.assertEqual(runner.plan_backoff(self.plan), {})

    def test_prompt_allows_filling_slots_with_facts(self):
        """پرامپت دیگر «جای‌گیرها را عیناً نگه دار» نمی‌گوید؛ واقعیت‌های پرسش‌وپاسخ/قدم‌ها و نامِ فارسیِ برند را می‌دهد."""
        _o, store = make_latin_store(brand_fa="اباوان")
        f = facts_mod.store_facts(store)
        self.assertNotIn("Keep every [bracket slot] exactly as is", plan_ai.SYSTEM)
        p = plan_ai._prompt(f, "متن", "کاروسل")
        self.assertIn("اباوان", p)
        self.assertIn("faq", p)
        self.assertIn("steps", p)

    def test_fast_models_put_ghost_and_big_models_last(self):
        """مدلی که در کارت جا می‌شود جلوتر از مدلِ بزرگ؛ ترتیب‌های هم‌رده حفظ می‌شود."""
        out = plan_ai.fast_models(["qwq:32b", "qwen3:8b", "qwen3-vl:30b"])
        self.assertEqual(out[0], "qwen3:8b")
        self.assertEqual(set(out), {"qwq:32b", "qwen3:8b", "qwen3-vl:30b"})


class ShiftTests(APITestCase):
    """جابه‌جاییِ تاریخِ برنامه: فقط تقویم؛ محتوا، پیوندها و کارِ منتشرشده دست‌نخورده."""

    def setUp(self):
        """برنامهٔ دو هفته با چند کارِ اجراشده."""
        self.owner, self.store, self.prod = make_store()
        self.plan, _ = planner.ensure_plan(self.store, self.owner, start=clock.today_tehran() + dt.timedelta(days=1))
        runner.run_plan(self.plan, force=True, kinds_only={"post", "carousel"})
        self.client.force_authenticate(self.owner)
        self.url = f"/api/v1/stores/{self.store.pk}/marketing-plan/"

    def test_shift_moves_dates_keeps_content_and_done_items(self):
        """تاریخ‌ها و موعدِ کارِ کمپین عوض می‌شود؛ متن و پیوند همان؛ کارِ done سرِ جایش؛ دوباره‌اجرا بی‌اثر."""
        done = self.plan.items.get(key="d04.post.1")
        done.decision = "done"
        done.save()
        item = self.plan.items.get(key="d02.carousel.1")
        draft0, refs0, when0 = item.draft, list(item.refs), item.scheduled_for
        task = CampaignTask.objects.get(pk=refs.of_type(item, "campaign_task")[0]["id"])
        new_start = clock.today_tehran() + dt.timedelta(days=11)
        rep = shift.shift_plan(self.plan, new_start)
        self.assertEqual(rep["delta_days"], 10)
        self.assertEqual(rep["kept"], 1)
        item.refresh_from_db()
        task.refresh_from_db()
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.start_date, new_start)
        self.assertEqual(item.meta["date"], (new_start + dt.timedelta(days=1)).isoformat())
        self.assertEqual(item.scheduled_for - when0, dt.timedelta(days=10))
        self.assertEqual(item.refs, refs0)
        self.assertEqual(item.draft, draft0)
        self.assertEqual(task.due_at, item.scheduled_for)
        self.assertIn(clock.jalali(new_start + dt.timedelta(days=1)), task.detail)
        self.assertEqual(self.plan.items.get(key="d04.post.1").meta["date"], (clock.today_tehran() + dt.timedelta(days=4)).isoformat())    # done: همان تاریخِ قبلی
        self.assertEqual(shift.shift_plan(self.plan, new_start)["items"], 0)

    def test_api_shift_validates_and_returns_the_plan(self):
        """API: action=shift با تاریخِ آینده ⇒ ۲۰۰ و پیامِ فارسی؛ تاریخِ گذشته ⇒ ۴۰۰؛ بی‌تاریخ ⇒ ۴۰۰."""
        target = (clock.today_tehran() + dt.timedelta(days=5)).isoformat()
        r = self.client.post(self.url, {"action": "shift", "start_date": target}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["plan"]["start_date"], target)
        self.assertIn("جابه‌جا", r.data["info"]["message"])
        past = (clock.today_tehran() - dt.timedelta(days=3)).isoformat()
        self.assertEqual(self.client.post(self.url, {"action": "shift", "start_date": past}, format="json").status_code, 400)
        self.assertEqual(self.client.post(self.url, {"action": "shift"}, format="json").status_code, 400)

    def test_plan_public_flags_an_ended_plan_and_suggests_a_start(self):
        """برنامه‌ای که روزِ آخرش گذشته ``ended`` است و شروعِ پیشنهادی دارد (فردا)."""
        self.plan.start_date = clock.today_tehran() - dt.timedelta(days=30)
        self.plan.save()
        pub = runner.plan_public(self.plan)
        self.assertTrue(pub["ended"])
        self.assertEqual(pub["suggested_start"], (clock.today_tehran() + dt.timedelta(days=1)).isoformat())


class OverlapTests(APITestCase):
    """دو برنامهٔ هم‌زمانِ یک فروشگاه: هشدار + «هم‌آهنگ‌کردن» برنامهٔ دوم را بعد از اولی شروع می‌کند."""

    def test_overlap_warning_and_merge(self):
        """هم‌پوشانی در plan_public می‌آید؛ merge تقویمِ برنامهٔ «خط‌ها» را بعد از برنامهٔ عمومی می‌برد."""
        owner, store = make_latin_store(brand_fa="اباوان")
        start = clock.today_tehran() + dt.timedelta(days=1)
        a, _ = planner.ensure_plan(store, owner, start=start)
        b, _ = planner.ensure_plan(store, owner, start=start, key="lines")
        self.assertEqual(runner.plan_public(a)["overlap"]["other"], "lines")
        self.client.force_authenticate(owner)
        r = self.client.post(f"/api/v1/stores/{store.pk}/marketing-plan/", {"action": "merge"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        b.refresh_from_db()
        self.assertEqual(b.start_date, start + dt.timedelta(days=14))
        self.assertEqual(runner.plan_public(a)["overlap"], {})


class TrackingTests(TestCase):
    """لینکِ ردیابی‌شدهٔ /go/<شناسه>: ساخت، مقصدِ درست، جایگذاریِ بی‌اثرِ تکرارپذیر در پیش‌نویس، نبودِ لینک برای متنِ ویرایش‌شده."""

    def setUp(self):
        """فروشگاهِ چندخطی + برنامهٔ دو هفته و برنامهٔ خط‌ها."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.plan, _ = planner.ensure_plan(self.store, self.owner)
        self.lplan, _ = planner.ensure_plan(self.store, self.owner, key="lines")
        self.f = facts_mod.store_facts(self.store)

    def test_link_is_created_idempotently_and_added_once(self):
        """هر کارِ محتوایی یک CampaignLink با UTM دارد؛ دوباره‌اجرا همان لینک را برمی‌گرداند و خطِ «لینکِ ردیابی‌شده» یک بار می‌آید."""
        from nm_insight.models import CampaignLink

        runner.run_plan(self.plan, force=True, kinds_only={"post"})
        item = self.plan.items.get(key="d04.post.1")
        link = item.meta["link"]
        self.assertTrue(link["url"].endswith(f"/go/{link['slug']}/"))
        self.assertEqual(link["target"], "https://abaone.test")
        row = CampaignLink.objects.get(slug=link["slug"])
        self.assertEqual(row.utm_content, "d04.post.1")
        self.assertIn(f"store={self.store.pk}", row.notes)
        self.assertEqual(item.draft.count(tracking.LINE_LABEL), 1)
        runner.run_plan(self.plan, force=True, kinds_only={"post"})
        item.refresh_from_db()
        self.assertEqual(item.draft.count(tracking.LINE_LABEL), 1)
        self.assertEqual(CampaignLink.objects.filter(slug=link["slug"]).count(), 1)
        self.assertEqual(tracking.with_link(item.draft, item.meta["link"]), item.draft)

    def test_line_item_points_at_the_product_page_and_edited_text_is_untouched(self):
        """کارِ خطِ محصول ⇒ صفحهٔ محصولِ شاخص (why=product)؛ متنِ ویرایش‌شده خطِ لینک نمی‌گیرد ولی لینک ساخته می‌شود."""
        runner.run_plan(self.lplan, force=True, kinds_only={"line_post"})
        item = self.lplan.items.filter(kind="line_post").first()
        self.assertEqual(item.meta["link"]["why"], "product")
        self.assertTrue(item.meta["link"]["target"].startswith("https://abaone.test/p/"))
        edited = self.lplan.items.filter(kind="line_post").exclude(pk=item.pk).first()
        edited.draft, edited.meta = "متنِ خودم", {**edited.meta, "edited": True}
        edited.save()
        tracking.apply(self.lplan, edited, self.f)
        self.assertNotIn(tracking.LINE_LABEL, edited.draft)
        self.assertTrue(edited.meta["link"]["url"])


class SpokenScriptTests(TestCase):
    """گفتار: پرسشِ تکراری یک بار، «؟.» نه، نشانیِ اینترنتی و شماره خوانده نمی‌شود، عنوانِ صدا از خودِ ریلز."""

    def setUp(self):
        """فروشگاهِ چندخطی."""
        _owner, self.store = make_latin_store(brand_fa="اباوان")
        self.f = facts_mod.store_facts(self.store)

    def test_script_has_no_repeated_question_url_or_phone(self):
        """متنِ گویندهٔ همهٔ زاویه‌ها: بی‌تکرار، بی‌«abaone.test»، بی‌شماره، بدونِ «؟.»؛ فراخوانِ گفتنی «لینکِ سایت را در توضیحات می‌بینید» است."""
        for pillar in drafts._PILLAR_ORDER:
            text = drafts.reel_script(self.f, pillar)
            self.assertNotIn("abaone.test", text, pillar)
            self.assertNotIn("09190000000", text, pillar)
            self.assertNotIn("؟.", text, pillar)
            self.assertNotIn("[", text, pillar)
            sentences = [s.strip() for s in re.split(r"(?<=[.؟!])\s+", text) if s.strip()]
            self.assertEqual(len(sentences), len(set(sentences)), (pillar, text))
        self.assertIn("لینکِ سایت را در توضیحات می‌بینید", drafts.reel_script(self.f, "intro"))

    def test_voice_title_comes_from_the_reel_hook(self):
        """عنوانِ صدا «گوینده — قلابِ ریلزِ همراه» است، نه عنوانِ زاویه."""
        plan, _ = planner.ensure_plan(self.store)
        runner.run_plan(plan, force=True, kinds_only={"reel"})
        ctx = producers.Ctx(plan=plan, store=self.store, user=None, f=self.f)
        voice = plan.items.get(key="d03.voiceover.reel1")
        title = producers._voice_title(ctx, voice)
        self.assertTrue(title.startswith("گوینده — "))
        self.assertNotEqual(title, voice.title[:100])
        self.assertIn(drafts.hook_of(plan.items.get(key="d03.reel.1").draft)[:20], title)


class FormatTemplateTests(TestCase):
    """قالبِ هر قالب (پست، کاروسل، استوری، ریلز) ساختارِ خودش را دارد؛ فراخوانِ واقعی، هشتگِ بیشتر و راهِ استعلام."""

    def test_each_kind_has_its_own_structure_and_real_cta(self):
        """کاروسل «اسلاید»، استوری «فریم»، ریلز بازهٔ ثانیه + جهتِ تصویر + متنِ گویندگی؛ همه تلفن/سایت دارند؛ ≥۵ هشتگ؛ استعلام می‌گوید چطور."""
        _o, store = make_latin_store(brand_fa="اباوان")
        f = facts_mod.store_facts(store)
        texts = {k: drafts.content_draft(k, "objection", f) for k in ("post", "carousel", "story", "reel")}
        self.assertEqual(len(set(texts.values())), 4)
        self.assertIn("اسلاید", texts["carousel"])
        self.assertIn("فریم", texts["story"])
        self.assertIn("ثانیه", texts["reel"])
        self.assertIn("جهتِ تصویر:", texts["reel"])
        self.assertIn("متنِ گویندگی (پیشنهادی):", texts["reel"])
        for k, t in texts.items():
            self.assertIn("09190000000", t, k)
            self.assertIn("abaone.test", t, k)
            self.assertGreaterEqual(len(re.findall(r"#\S+", t)), 5, k)
        self.assertIn("با استعلام", texts["post"])
        self.assertIn("واتساپ", texts["post"])
        self.assertNotIn("از طریقِ استعلام", texts["post"])

    def test_story_hook_is_a_real_question_not_a_label(self):
        """قلابِ استوریِ تعاملی دیگر «چند فریمِ تعاملی» نیست؛ پرسشی دوگزینه‌ای از دو خطِ محصول است."""
        _o, store = make_latin_store(brand_fa="اباوان")
        text = drafts.content_draft("story", "series", facts_mod.store_facts(store))
        self.assertNotIn("چند فریمِ تعاملی", text)
        self.assertRegex(text, r"قلاب\): .+؟")
        self.assertIn("نظرسنجی", text)


class IdeaBalanceTests(TestCase):
    """بانکِ ایده: بینِ خط‌های محصول تقسیم می‌شود؛ جملهٔ «ادعای پزشکی» فقط در حوزهٔ سلامت."""

    def test_medical_note_only_in_health_domains(self):
        """«بدونِ ادعای علمی یا پزشکی» برای آبیاری نمی‌آید و برای باشگاه می‌ماند."""
        from apps.ideabank import fill

        _o, irrigation = make_latin_store()
        _o2, gym, _p = make_store()
        gym.business_type = "باشگاه بدنسازی و مربیگری"
        gym.save()
        text = "نکتهٔ فصل؛ بدونِ ادعای علمی یا پزشکی."
        self.assertNotIn("پزشکی", fill.fill_text(text, fill.context(irrigation)))
        self.assertIn("پزشکی", fill.fill_text(text, fill.context(gym)))
        self.assertFalse(fill.context(irrigation)["health"])
        self.assertTrue(fill.context(gym)["health"])

    def test_ideas_producer_spreads_over_the_product_lines(self):
        """p_ideas در فروشگاهِ چندخطی بینِ ≥۳ خط ایده می‌سازد، نه فقط روی محصولِ شاخص."""
        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        runner.run_plan(plan, force=True, kinds_only={"ideas"})
        item = plan.items.get(key="d01.ideas.bank")
        self.assertGreaterEqual(len([r for r in item.refs if r["type"] == "idea"]), 4)
        blob = item.draft
        mentioned = [name for name in ("آبپاش", "شیرآلات", "اتصالِ سریع", "رایزر") if name in blob]
        self.assertGreaterEqual(len(mentioned), 2, blob)


class VerifyCommandTests(TestCase):
    """``mktplan_verify``: بعد از اصلاح همهٔ بررسی‌ها PASS؛ متنِ کهنه FAIL می‌شود (فقط‌خواندنی)."""

    def test_verify_passes_after_repair_and_fails_on_stale_text(self):
        """پیش‌نویسِ دارای «ABAone» و جای‌گیرِ پرنشده و تاریخِ گذشته ⇒ FAIL با شاهد؛ بعد از repair + shift ⇒ همه PASS؛ اجرای verify چیزی نمی‌نویسد."""
        from apps.mktplan.management.commands.mktplan_verify import verify_store

        _owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, start=clock.today_tehran() - dt.timedelta(days=3))
        runner.run_plan(plan, force=True, kinds_only={"post", "carousel"})
        item = plan.items.get(key="d04.post.1")
        item.draft = "کپشن از ABAone [نخستین قدمِ مشتری]"
        item.save()
        before = verify_store(store)
        self.assertFalse(before["brand"]["ok"])
        self.assertFalse(before["placeholders"]["ok"])
        self.assertFalse(before["dates"]["ok"])
        repair.repair_store(store, steps=("brand", "drafts", "linesync", "links"), log=lambda m: None)
        shift.shift_plan(plan, clock.today_tehran() + dt.timedelta(days=1))
        after = verify_store(store)
        self.assertTrue(all(v["ok"] for v in after.values()), after)
        snapshot = list(PlanItem.objects.order_by("pk").values_list("draft", flat=True))
        verify_store(store)
        self.assertEqual(snapshot, list(PlanItem.objects.order_by("pk").values_list("draft", flat=True)))
