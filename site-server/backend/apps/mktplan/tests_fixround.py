"""دورِ «اصلاحِ بازارِ ۱۲/۰۶»: کپشنِ قدیمیِ «پولیش‌شده»ی خط‌ها، نامِ فارسیِ برند بیرون از برنامه، لینکِ ردیابی (مقصد و نشانیِ پایه)، ارسالِ گروهیِ پیش‌نویس،
بهداشتِ رقم، قالبِ متفاوتِ هر قالب، هم‌آهنگیِ دو برنامه و بررسی‌های تازهٔ ``mktplan_verify``.

هیچ دادهٔ واقعی‌ای این‌جا نیست: فروشگاهِ ساختگیِ «ABAone» (نامِ فارسی «اباوان») از ``tests_marketfix.make_latin_store``. هیچ شبکه‌ای صدا زده نمی‌شود.
"""
import datetime as dt
import re

from django.test import TestCase
from rest_framework.test import APITestCase

from apps.campaigns.models import Campaign
from apps.common import fatext
from apps.inbox.models import Broadcast, CannedReply
from apps.products.models import Product

from . import clock, drafts, facts as facts_mod, lines, planner, repair, runner, tracking
from .models import MarketingPlan, PlanItem
from .tests_marketfix import make_latin_store

#: شکلِ قدیمیِ نشانیِ استعلام در کپشنِ خط‌ها (قالبِ پیش از ۱۲/۰۵) که پولیشِ بی‌تغییر «انجام‌شده» علامتش زده بود
LEGACY_INQUIRY = "قیمت و موجودی: از طریقِ استعلام — https://abaone.test."


def legacy_caption(f: dict, line: dict) -> str:
    """کپشنِ قدیمیِ یک خط: همان قالبِ امروز ولی بی‌راهِ استعلامِ واقعی و بی‌خطِ تماس (مثلِ سه کپشنِ جامانده در دادهٔ زنده)."""
    out = []
    for ln in lines.caption_draft(f, line).split("\n"):
        if ln.startswith("قیمت و موجودی:"):
            out.append(LEGACY_INQUIRY)
        elif ln.startswith("استعلام و سفارش:"):
            continue
        else:
            out.append(ln)
    return "\n".join(out)


class StaleLineCaptionTests(TestCase):
    """گامِ linesync: کپشنِ «پولیش‌شده»ای که در واقع قالبِ قدیمی است از نو ساخته می‌شود؛ بازنویسیِ واقعی و متنِ ویرایش‌شده دست نمی‌خورد؛ تغییرِ meta.line ذخیره می‌شود."""

    def setUp(self):
        """فروشگاهِ چندخطی + برنامهٔ خط‌ها با کپشن‌های ساخته‌شده."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.plan, _ = planner.ensure_plan(self.store, self.owner, key="lines")
        runner.run_plan(self.plan, force=True, kinds_only={"line_post"})
        self.f = facts_mod.store_facts(self.store)
        self.posts = list(self.plan.items.filter(kind="line_post").order_by("day", "order", "id"))

    def _make_stale(self, item, *, drop_line_meta: bool = True):
        """کپشنِ آیتم را قدیمی + «پولیش‌شده + ai_wait=False» می‌کند و (اختیاری) صفحهٔ محصول و یادداشتِ ستونِ meta.line را می‌اندازد."""
        line = dict(item.meta["line"])
        if drop_line_meta:
            line.pop("site_url", None)
            line["column_notes"] = ["سایز (mm): 75، 63، 90، 110"]
        item.draft = tracking.carry_link(item.draft, legacy_caption(self.f, line))
        item.ai_wait = False
        item.meta = {**item.meta, "line": line, "polished": True}
        item.save()

    def test_stale_polished_caption_is_rebuilt_and_requeued(self):
        """«از طریقِ استعلام» + polished ⇒ قالبِ امروز (تلفن/واتساپ، راهِ استعلام)، polished برداشته، ai_wait دوباره True، لینکِ ردیابی می‌ماند."""
        item = self.posts[0]
        self._make_stale(item)
        self.assertTrue(repair.legacy_line_caption(item.draft))
        rep = repair.fix_linesync(self.store, lambda m: None)
        item.refresh_from_db()
        self.assertGreaterEqual(rep["stale_polish"], 1)
        self.assertFalse(repair.legacy_line_caption(item.draft))
        self.assertIn("09190000000", item.draft)
        self.assertIn("با استعلام", item.draft)
        self.assertTrue(item.ai_wait)
        self.assertFalse(item.meta.get("polished"))
        self.assertEqual(lines.number_problems(item.draft, item.meta["line"]), [])

    def test_line_meta_is_saved_even_when_the_text_does_not_change(self):
        """صفحهٔ محصولِ شاخص و یادداشتِ ستون‌های مرتب‌شدهٔ فارسی در meta.line ذخیره می‌شود حتی اگر متنِ کپشن همان باشد (پیش‌تر فقط در حافظه می‌ماند)."""
        item = self.posts[1]
        line = dict(item.meta["line"])
        line.pop("site_url", None)
        line["column_notes"] = ["سایز (mm): 75، 63، 90، 110"]
        item.meta = {**item.meta, "line": line, "edited": True}              # ویرایش‌شده ⇒ متن بازساخته نمی‌شود
        item.save()
        before = item.draft
        repair.fix_linesync(self.store, lambda m: None)
        item.refresh_from_db()
        self.assertEqual(item.draft, before)
        self.assertTrue(item.meta["line"].get("site_url", "").startswith("https://abaone.test/p/"))
        self.assertIn("۶۳، ۷۵، ۹۰، ۱۱۰", " ".join(item.meta["line"]["column_notes"]))

    def test_a_real_rewrite_and_edited_text_are_kept(self):
        """بازنویسیِ واقعیِ هوش مصنوعی (polished) و متنِ ویرایش‌شده دست‌نخورده می‌ماند."""
        a, b = self.posts[0], self.posts[1]
        rewritten = "آبیاریِ مزرعه را با یک نگاهِ تازه ببینید؛ جدولِ سایز و کدِ هر قطعه همین‌جاست و لازم نیست حدس بزنید کدام اتصال به لولهٔ شما می‌خورد."
        a.draft, a.ai_wait = rewritten, False
        a.meta = {**a.meta, "polished": True}
        a.save()
        b.draft = "متنِ خودِ من"
        b.meta = {**b.meta, "edited": True}
        b.save()
        repair.fix_linesync(self.store, lambda m: None)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual(a.draft, rewritten)
        self.assertTrue(a.meta.get("polished"))
        self.assertEqual(b.draft, "متنِ خودِ من")

    def test_repair_then_links_point_at_the_product_page_and_verify_passes(self):
        """بعد از linesync + links: مقصدِ لینکِ کپشن صفحهٔ محصولِ همان خط است (نه خانهٔ سایت)؛ mktplan_verify بدونِ «caption_stale»."""
        from apps.mktplan.management.commands.mktplan_verify import verify_store

        item = self.posts[0]
        self._make_stale(item)
        before = verify_store(self.store)
        self.assertFalse(before["caption_stale"]["ok"])
        repair.repair_store(self.store, steps=("linesync", "links"), log=lambda m: None)
        item.refresh_from_db()
        self.assertEqual(item.meta["link"]["why"], "product")
        self.assertTrue(item.meta["link"]["target"].startswith("https://abaone.test/p/"))
        self.assertTrue(verify_store(self.store)["caption_stale"]["ok"])


class TrackingFixTests(TestCase):
    """مقصدِ لینکِ نگرانیِ سایز، نشانیِ پایه، متنِ قابلِ‌ارسال و ارسالِ گروهیِ پیش‌نویس."""

    def setUp(self):
        """فروشگاهِ چندخطی + برنامهٔ دو هفته."""
        self.owner, self.store = make_latin_store(brand_fa="اباوان")
        self.plan, _ = planner.ensure_plan(self.store, self.owner)
        self.f = facts_mod.store_facts(self.store)

    def test_objection_landing_follows_the_subject_of_the_item(self):
        """مقصدِ نگرانیِ «سایز و کد» صفحهٔ محصولِ همان خطی است که متن از آن می‌گوید؛ دو کارِ هم‌زاویه به دو صفحهٔ متفاوت می‌روند."""
        stub = PlanItem(meta={"pillar": "objection"})
        urls = {tracking.landing_for(stub, self.f, v)[0] for v in range(3)}
        self.assertGreaterEqual(len(urls), 2)
        for v in range(3):
            row = drafts._size_concern(self.f, "objection", v)
            self.assertEqual(tracking.landing_for(stub, self.f, v), (row["url"], "product"))

    def test_base_problem_warns_for_ip_http_port_and_passes_a_domain(self):
        """آی‌پیِ خام، http بی‌TLS و پورتِ غیراستاندارد هشدارِ فارسی می‌گیرد؛ دامنهٔ https بی‌پورت ⇒ ''؛ نبودِ نشانی ⇒ هشدار."""
        warn = tracking.base_problem("http://87.107.160.17:8040")
        self.assertIn("آی‌پی", warn)
        self.assertIn("http", warn)
        self.assertIn("8040", warn)
        self.assertIn("mktplan_repair", warn)
        self.assertEqual(tracking.base_problem("https://nm.example.ir"), "")
        self.assertIn("تنظیم نشده", tracking.base_problem(""))
        self.assertTrue(tracking.base_problem("https://localhost"))

    def test_sendable_puts_the_tracked_url_where_the_raw_site_url_was(self):
        """متنِ پیامک برای مخاطب: خطِ «لینکِ ردیابی‌شده» برداشته و نشانیِ خامِ سایت با لینکِ ردیابی عوض می‌شود؛ بی‌نشانیِ خام ⇒ لینک خطِ آخر؛ بی‌لینک ⇒ بی‌تغییر."""
        url = "http://h.test/go/p1-sms/"
        text = f"اباوان: هر قطره. https://abaone.test\nبرای لغو «لغو» را بفرستید.\nلینکِ ردیابی‌شده: {url}"
        out = tracking.sendable(text)
        self.assertIn(f"هر قطره. {url}\n", out)
        self.assertNotIn("لینکِ ردیابی‌شده", out)
        self.assertNotIn("https://abaone.test", out)
        self.assertEqual(tracking.sendable(f"پیام کوتاه\nلینکِ ردیابی‌شده: {url}"), f"پیام کوتاه\n{url}")
        self.assertEqual(tracking.sendable("بی لینک"), "بی لینک")
        self.assertEqual(tracking.sendable(out), out)                                   # بی‌اثرِ تکرارپذیر

    def test_sms_broadcast_follows_the_item_unless_the_owner_edited_it(self):
        """ارسالِ گروهیِ پیش‌نویس با متنِ لاتینِ قدیمی ⇒ متنِ فارسی + لینکِ ردیابی؛ متنِ ویرایش‌شدهٔ مالک و ارسالِ تأییدشده دست نمی‌خورد."""
        runner.run_plan(self.plan, force=True, kinds_only={"sms"})
        item = self.plan.items.filter(kind="sms").first()
        self.assertIsNotNone(item)
        ref = next(r for r in item.refs if r["type"] == "broadcast")
        b = Broadcast.objects.get(pk=ref["id"])
        b.text = "ABAone: " + re.sub(r"^[^:]+:\s*", "", tracking.strip_link(item.draft))        # شکلِ قدیمی: نامِ لاتین، بی‌لینکِ ردیابی
        b.save()
        n = tracking.sync_broadcasts(item, brand_pairs=[("ABAone", "اباوان")])
        b.refresh_from_db()
        self.assertEqual(n, 1)
        self.assertTrue(b.text.startswith("اباوان:"), b.text)
        self.assertIn("/go/", b.text)
        self.assertNotIn(tracking.LINE_LABEL, b.text)
        b.text = "متنِ خودِ مالک برای ارسال"
        b.save()
        self.assertEqual(tracking.sync_broadcasts(item, brand_pairs=[("ABAone", "اباوان")]), 0)
        b.refresh_from_db()
        self.assertEqual(b.text, "متنِ خودِ مالک برای ارسال")
        b.status, b.text = Broadcast.Status.APPROVED, "ABAone: تأییدشده"
        b.save()
        self.assertEqual(tracking.sync_broadcasts(item, brand_pairs=[("ABAone", "اباوان")]), 0)

    def test_check_ignores_the_tracked_link_line(self):
        """شناسه و آی‌پیِ خطِ «لینکِ ردیابی‌شده» ادعای عددی نیست (پیش‌تر «عدد ۸۷/۱۰۷/۱۶۰» هشدار می‌داد)."""
        text = "آبپاش از اباوان\nلینکِ ردیابی‌شده: http://87.107.160.17:8040/go/p2-d07-line-post-c5/"
        self.assertEqual(drafts.check(text, self.f), [])


class DigitHygieneTests(TestCase):
    """رقمِ لاتین فقط در نشانه‌های ماشین‌خوان (تلفن، نشانی، کدِ کالا) می‌ماند؛ شماره‌گذاریِ قالب‌ها فارسی است."""

    def setUp(self):
        """فروشگاهِ چندخطی."""
        _o, self.store = make_latin_store(brand_fa="اباوان")
        self.f = facts_mod.store_facts(self.store)

    @staticmethod
    def _latin_digits(text: str) -> list[str]:
        """رقم‌های لاتینِ بیرون از نشانه‌های ماشین‌خوان."""
        return re.findall(r"[0-9]+", fatext._LATIN_KEEP.sub(" ", text))

    def test_no_latin_digit_in_any_template(self):
        """همهٔ قالب‌ها × همهٔ زاویه‌ها: «اسلاید ۲)»، «فریم ۳)»، «۱) …»، «قدمِ ۱:»، «(۸۸ نویسه)» فارسی؛ تلفن لاتین می‌ماند."""
        for pillar in drafts._PILLAR_ORDER:
            for kind in ("post", "carousel", "story", "reel"):
                text = drafts.content_draft(kind, pillar, self.f)
                self.assertEqual(self._latin_digits(text), [], f"{kind}/{pillar}")
                if pillar != "faq":                                                    # فراخوانِ «پرسشِ دیگری دارید؟» سفارشیِ همان زاویه است
                    self.assertIn("09190000000", text)
            self.assertEqual(self._latin_digits(drafts.email_draft(self.f, pillar)), [], f"email/{pillar}")
        self.assertEqual(self._latin_digits(drafts.profile_draft(self.f)), [])
        _o, store2 = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store2, key="lines")
        runner.run_plan(plan, force=True, kinds_only={"line_post"})
        for it in plan.items.filter(kind="line_post"):
            self.assertEqual(self._latin_digits(it.draft), [], it.key)

    def test_shift_message_has_persian_digits(self):
        """پیامِ جابه‌جاییِ تقویم «۴۵ کار» است نه «45 کار»."""
        from . import shift

        _o, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, start=clock.today_tehran() + dt.timedelta(days=1))
        rep = shift.shift_plan(plan, clock.today_tehran() + dt.timedelta(days=5))
        self.assertEqual(self._latin_digits(rep["message"]), [], rep["message"])


class FormatDifferenceTests(TestCase):
    """کاروسل، استوری و ریلزِ یک موضوع قلاب و فراخوانِ خودشان را دارند (نه کپیِ هم)؛ هر کدام هنوز تلفن و سایت دارد."""

    def setUp(self):
        """فروشگاهِ چندخطی."""
        _o, self.store = make_latin_store(brand_fa="اباوان")
        self.f = facts_mod.store_facts(self.store)

    def test_hooks_and_ctas_differ_per_kind_for_the_same_topic(self):
        """زاویهٔ intro: قلابِ کاروسل=شعار، استوری=پرسشِ نظرسنجی، ریلز=پرسشِ گفتنی؛ سه فراخوان متفاوت و همه با تلفن و سایت."""
        t = {k: drafts.content_draft(k, "intro", self.f) for k in ("carousel", "story", "reel")}
        hook = {k: drafts.hook_of(v) for k, v in t.items()}
        self.assertEqual(len(set(hook.values())), 3, hook)
        self.assertTrue(hook["story"].endswith("؟") and "نظرسنجی" in t["story"], hook["story"])
        self.assertTrue(hook["reel"].endswith("؟"), hook["reel"])
        ctas = {k: next(ln for ln in v.split("\n") if ln.startswith(("دعوت به اقدام:", "  ۲۰ تا ۲۵ ثانیه (دعوت):", "  فریمِ آخر:"))) for k, v in t.items()}
        self.assertEqual(len({re.sub(r"^.*?:\s*", "", c) for c in ctas.values()}), 3, ctas)
        for kind, text in t.items():
            self.assertIn("09190000000", text, kind)
            self.assertIn("abaone.test", text, kind)

    def test_question_hooks_stay_the_same_across_kinds(self):
        """زاویه‌ای که قلابش خودش پرسش است («سایز و کدِ درست… چطور پیدا کنم؟») برای همهٔ قالب‌ها همان می‌ماند."""
        hooks = {drafts.hook_of(drafts.content_draft(k, "objection", self.f)) for k in ("carousel", "story", "reel")}
        self.assertEqual(len(hooks), 1)

    def test_story_is_shorter_than_the_carousel(self):
        """استوری دست‌بالا دو نکته دارد و کاروسل همهٔ نکته‌ها را (استوری کپیِ کاروسل نیست)."""
        story = drafts.content_draft("story", "intro", self.f)
        carousel = drafts.content_draft("carousel", "intro", self.f)
        self.assertLessEqual(len(re.findall(r"^  فریم \d+\)|^  فریم [۰-۹]+\)", story, re.M)), 2)
        self.assertGreater(len(re.findall(r"^  اسلاید [۰-۹]+\)", carousel, re.M)), 2)

    def test_offer_for_customers_does_not_mix_in_the_partner_faq(self):
        """«دعوت به شروع» برای مشتری (کشاورز) پرسشِ «چه کسی می‌تواند همکار شود؟» (مخاطبِ فروشنده) را نمی‌آورد؛ مخاطب قاطی نمی‌شود."""
        for kind in ("reel", "post", "carousel", "story"):
            text = drafts.content_draft(kind, "offer", self.f)
            self.assertNotIn("همکار شود", text, kind)
            self.assertNotIn("می‌فروشد یا نصب می‌کند", text, kind)


class MergeTests(APITestCase):
    """«هم‌آهنگ‌کردن»: برنامهٔ «خط‌های محصول» همیشه بعد از «برنامهٔ دو هفته» می‌رود، مستقل از تبی که دکمه در آن زده شد."""

    def _two_plans(self):
        """دو برنامه با تاریخِ شروعِ یکسان."""
        owner, store = make_latin_store(brand_fa="اباوان")
        start = clock.today_tehran() + dt.timedelta(days=1)
        a, _ = planner.ensure_plan(store, owner, start=start)
        b, _ = planner.ensure_plan(store, owner, start=start, key="lines")
        self.client.force_authenticate(owner)
        return store, start, a, b

    def test_clicking_merge_on_the_lines_tab_moves_the_lines_plan(self):
        """action=merge با plan=lines: برنامهٔ «خط‌ها» دو هفته می‌رود و برنامهٔ اصلی سرِ جایش می‌ماند (پیش‌تر برعکس بود)."""
        store, start, a, b = self._two_plans()
        r = self.client.post(f"/api/v1/stores/{store.pk}/marketing-plan/", {"action": "merge", "plan": "lines"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual(a.start_date, start)
        self.assertEqual(b.start_date, start + dt.timedelta(days=14))
        self.assertEqual(r.data["info"]["moved"], "lines")

    def test_merge_never_moves_a_plan_earlier(self):
        """اگر «خط‌ها» از پیش پشتِ برنامهٔ اصلی است، دوباره هم‌آهنگ‌کردن چیزی را جابه‌جا نمی‌کند."""
        store, start, a, b = self._two_plans()
        self.client.post(f"/api/v1/stores/{store.pk}/marketing-plan/", {"action": "merge"}, format="json")
        b.refresh_from_db()
        moved = b.start_date
        r = self.client.post(f"/api/v1/stores/{store.pk}/marketing-plan/", {"action": "merge", "plan": "lines"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        b.refresh_from_db()
        self.assertEqual(b.start_date, moved)
        self.assertEqual(r.data["info"]["items"], 0)

    def test_plan_public_exposes_the_link_base_warning(self):
        """plan_public نشانیِ پایه و هشدارِ فارسیِ آن را می‌دهد (برای نوارِ «آمادهٔ انتشار نیست» در پنل)."""
        _store, _start, a, _b = self._two_plans()
        pub = runner.plan_public(a)
        self.assertIn("url", pub["link_base"])
        self.assertIsInstance(pub["link_base"]["warning"], str)


class VerifyNewChecksTests(TestCase):
    """بررسی‌های تازهٔ mktplan_verify: رقمِ لاتین، نامِ لاتین بیرون از برنامه، کپشنِ قدیمی."""

    def test_digits_and_brand_texts_fail_then_pass_after_repair(self):
        """رقمِ لاتین در متنِ کار + ارسالِ گروهیِ پیش‌نویسِ «ABAone: …» ⇒ FAIL با شاهد؛ بعد از repair همه PASS."""
        from apps.mktplan.management.commands.mktplan_verify import verify_store

        owner, store = make_latin_store(brand_fa="اباوان")
        plan, _ = planner.ensure_plan(store, owner, start=clock.today_tehran() + dt.timedelta(days=1))
        runner.run_plan(plan, force=True, kinds_only={"carousel"})
        item = plan.items.filter(kind="carousel").first()
        item.draft = item.draft.replace("اسلاید ۲)", "اسلاید 2)")
        item.save()
        Broadcast.objects.create(store=store, name="[برنامه] نمونه", text="ABAone: پیامِ نمونه https://abaone.test", channels=["SMS"], status=Broadcast.Status.DRAFT, created_by=owner)
        before = verify_store(store)
        self.assertFalse(before["digits"]["ok"], before["digits"])
        self.assertFalse(before["brand_texts"]["ok"], before["brand_texts"])
        repair.repair_store(store, steps=("brand", "drafts", "linesync", "links"), log=lambda m: None)
        item.refresh_from_db()
        item.draft = drafts.content_draft("carousel", "intro", facts_mod.store_facts(store))              # قالبِ امروز بی‌رقمِ لاتین
        item.save()
        after = verify_store(store)
        self.assertTrue(after["brand_texts"]["ok"], after["brand_texts"])
        self.assertTrue(after["digits"]["ok"], after["digits"])


class CampaignBoardNameTests(TestCase):
    """کارتِ کمپینِ برنامه با نامِ فارسیِ برند ساخته می‌شود و کارتِ قدیمیِ لاتین همان کارت حساب می‌شود."""

    def test_board_uses_persian_brand_and_adopts_a_legacy_board(self):
        """کارتِ «ABAone — برنامهٔ بازاریابی — هفتهٔ ۱» (قدیمی) پیدا و با repair فارسی می‌شود؛ کارتِ تازه «اباوان — …» است و تکرار نمی‌شود."""
        owner, store = make_latin_store(brand_fa="اباوان")
        prod = Product.objects.filter(store=store).first()
        legacy = Campaign.objects.create(store=store, product=prod, name="ABAone — برنامهٔ بازاریابی — هفتهٔ ۱", goal="در دو هفته ABAone را معرفی کنیم")
        plan, _ = planner.ensure_plan(store, owner)
        ctx = repair._ctx(store, plan, lambda m: None)
        from . import producers

        self.assertEqual(producers._plan_campaign(ctx, "هفتهٔ ۱").pk, legacy.pk)
        repair.fix_brand(store, lambda m: None)
        legacy.refresh_from_db()
        self.assertEqual(legacy.name, "اباوان — برنامهٔ بازاریابی — هفتهٔ ۱")
        self.assertNotIn("ABAone", legacy.goal)
        self.assertEqual(producers._plan_campaign(ctx, "هفتهٔ ۱").pk, legacy.pk)
        self.assertEqual(Campaign.objects.filter(store=store, name__contains="هفتهٔ ۱").count(), 1)
