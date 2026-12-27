"""آزمون‌های پیامِ کوتاه و ایده‌های وقت‌گذشته (۱۲/۲۶): پیامک و پیامِ خصوصی دلیل و دعوت دارند؛ مناسبتِ گذشته در برنامه نمی‌ماند.

اجرا: ``manage.py test apps.mktplan.tests_shortmsg``."""
import datetime as dt

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from . import drafts, planner, producers, refs, repair, runner
from .tests_marketfix import make_latin_store

GYM = {"name": "نمونه", "brand": "نمونه", "tagline": "با نمونه قوی‌تر شو", "site": "https://a.test", "products": [{"id": 1}], "audience_short": "مربی‌ها",
       "one_liner": "نمونه دستیارِ هوش مصنوعیِ مربی‌هاست: برنامهٔ هر ورزشکار را در یک دقیقه پیش‌نویس می‌کند.",
       "about": "نمونه دستیارِ هوش مصنوعیِ مربی‌هاست: برنامهٔ هر ورزشکار را در یک دقیقه پیش‌نویس می‌کند.",
       "faq": [{"q": "چه کسی همکار می‌شود؟", "a": "ثبت‌نامِ همکار رایگان است."},
               {"q": "چطور شروع کنم؟", "a": "در a.test ثبت‌نام کنید؛ ثبت‌نام و شروع رایگان است و کارتِ اعتباری نمی‌خواهد."},
               {"q": "دستی هم دارد؟", "a": "بله؛ بدونِ هوش مصنوعی و فعلاً بدونِ هزینه."}]}


class ShortMessageTests(SimpleTestCase):
    """پیامک: چه کسی + چرا + دعوت + لغو، زیرِ سقف؛ فقط از واقعیت‌های ثبت‌شده."""

    def test_the_reason_comes_from_the_shops_own_words(self):
        """آزمون: «رایگان» از پرسش‌وپاسخ می‌آید؛ جوابِ همکار، نشانی، و تکهٔ بی‌فعل («بدونِ هوش مصنوعی…») دلیل نیست."""
        self.assertEqual(drafts.reasons(GYM), ["ثبت‌نام و شروع رایگان است و کارتِ اعتباری نمی‌خواهد"])
        shop = {"about": "آبپاش و اتصالات برای مزرعه. هر کالا با جدولِ سایزهایش، مستقیم از تولیدکننده.", "faq": [{"q": "قیمت؟", "a": "قیمتِ هر کالا کنارِ همان سایز در جدول می‌آید."}]}
        self.assertEqual(drafts.reasons(shop), ["هر کالا با جدولِ سایزهایش، مستقیم از تولیدکننده", "قیمتِ هر کالا کنارِ همان سایز در جدول می‌آید"])
        self.assertEqual(drafts.reasons({}), [])

    def test_sms_has_an_invitation_and_stays_short(self):
        """آزمون: معرفی، دلیل، «از این‌جا شروع کنید: نشانی» و جملهٔ لغو؛ در شش دور هم زیرِ سقف."""
        text = drafts.sms_text(GYM)
        self.assertIn("ثبت‌نام و شروع رایگان است", text)
        self.assertIn("از این‌جا شروع کنید: https://a.test\n", text)
        self.assertTrue(text.endswith(drafts.OPT_OUT))
        self.assertIn(drafts.OPT_OUT_WORD, drafts.OPT_OUT)
        for cycle in range(1, 7):
            self.assertFalse(drafts.too_long("sms", drafts.sms_text({**GYM, "cycle": cycle})))
        self.assertNotEqual(drafts.norm_text(text), drafts.norm_text(drafts.sms_text({**GYM, "cycle": 2})))

    def test_sms_without_facts_makes_no_claim(self):
        """آزمون: فروشگاهِ بی‌پرسش‌وپاسخ دلیلِ ساختگی نمی‌گیرد؛ دورِ دوم هم متنِ دیگری است."""
        bare = {"name": "نمونه", "brand": "نمونه", "site": "", "tagline": "ساده و دقیق"}
        one, two = drafts.sms_text(bare), drafts.sms_text({**bare, "cycle": 2})
        self.assertIn("نمونه: ساده و دقیق.", one)
        self.assertNotRegex(one + two, r"رایگان|تخفیف|ضمانت")
        self.assertNotEqual(drafts.norm_text(one), drafts.norm_text(two))

    def test_dm_asks_for_one_small_answer(self):
        """آزمون: پیامِ خصوصی دلیل دارد، جوابِ یک‌کلمه‌ای می‌خواهد و دو «:» پشتِ هم ندارد."""
        text = drafts.dm_text(GYM)
        self.assertIn("بنویسید «بله»", text)
        self.assertIn("رایگان است", text)
        self.assertNotIn("پیام می‌دهم:", text)
        self.assertFalse(drafts.too_long("dm", text))


class OldShortDraftTests(TestCase):
    """پیش‌نویسِ قالبِ قدیم با ``mktplan_repair --only short`` تازه می‌شود؛ متنِ مالک نه."""

    def test_the_old_template_is_replaced_once(self):
        """آزمون: متنِ «برای لغو دریافتِ پیام» جای خود را به قالبِ امروز می‌دهد؛ ویرایشِ مالک می‌ماند؛ بارِ دوم بی‌اثر."""
        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        sms, dm = plan.items.filter(kind="sms").first(), plan.items.filter(kind="dm").first()
        old = "اباوان: هر قطره، سرِ جای خودش. https://a.test\nبرای لغو دریافتِ پیام، «لغو» را بفرستید."
        sms.draft, dm.draft, dm.meta = old, "سلام. فکر کردم شاید برای شما مفید باشد. «لغو»", {**(dm.meta or {}), "edited": True}
        sms.save(), dm.save()
        self.assertEqual(repair.fix_short(store, lambda m: None)["items"], 1)
        sms.refresh_from_db(), dm.refresh_from_db()
        self.assertNotIn("برای لغو دریافتِ پیام", sms.draft)
        self.assertIn("فکر کردم", dm.draft)
        self.assertEqual(repair.fix_short(store, lambda m: None)["items"], 0)


class StaleIdeaTests(TestCase):
    """ایدهٔ وقت‌گذشته از کارِ «ایده‌ها» جدا می‌شود؛ «دوباره بساز» ایده‌های تازه می‌آورد."""

    def _shop(self):
        """فروشگاه، برنامه و کارِ «بانکِ ایده» با چهار ایدهٔ وصل (اولی خبرِ ده‌روزه)؛ ⇒ (store, plan, item, rows)."""
        from apps.ideabank.models import StoreIdea

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner)
        item = plan.items.get(key="d01.ideas.bank")
        base = {"logline": "کامل.", "hook": "ببین.", "category": "tips", "format": "photo", "channel": "both", "tags": [], "shoot": "", "cta": ""}
        rows = [StoreIdea.objects.create(store=store, key=f"u_old{i}", data={**base, "title": f"ایدهٔ قدیمی {i} با {{محصول}}"}) for i in range(5)]
        rows[0].data = {**rows[0].data, "news": {"title": "خبر", "published": (timezone.now() - dt.timedelta(days=10)).isoformat()}}
        rows[0].save()
        for r in rows:
            refs.add(item, refs.make("idea", r.pk, r.data["title"], "/x"))
        item.save()
        return store, plan, item, rows

    def test_an_expired_idea_leaves_the_plan(self):
        """آزمون: خبرِ ده‌روزه از کار جدا می‌شود، بقیه می‌مانند؛ عنوانِ پیش‌نویس جای‌خالی ندارد."""
        _s, plan, item, rows = self._shop()
        runner.run_plan(plan, force=True, keys={item.key})
        item.refresh_from_db()
        ids = {str(r["id"]) for r in refs.of_type(item, "idea")}
        self.assertNotIn(str(rows[0].pk), ids)
        self.assertIn(str(rows[1].pk), ids)
        self.assertNotIn("قدیمی 0", item.draft)
        self.assertNotIn("{", item.draft)

    def test_again_brings_new_ideas_but_keeps_the_starred_one(self):
        """آزمون: «دوباره بساز» ایده‌های بی‌ستاره را عوض می‌کند؛ ستاره‌دار می‌ماند و هیچ «{محصول}» در پیش‌نویس نیست."""
        from apps.ideabank.models import IdeaMark, StoreIdea

        store, plan, item, rows = self._shop()
        IdeaMark.objects.create(store=store, key=rows[2].key, favorite=True)
        res = runner.run_plan(plan, force=True, keys={item.key}, again=True)
        self.assertEqual(res["ok"], 1, res)
        item.refresh_from_db()
        ids = {str(r["id"]) for r in refs.of_type(item, "idea")}
        self.assertIn(str(rows[2].pk), ids)
        self.assertGreaterEqual(len(ids), producers.MIN_IDEAS)
        self.assertGreaterEqual(len(ids - {str(r.pk) for r in rows}), 3)
        self.assertNotIn("{", item.draft)
        self.assertEqual(StoreIdea.objects.filter(pk__in=[r.pk for r in rows]).count(), 5)          # خودِ بانک دست نمی‌خورد
