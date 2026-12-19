"""آزمون‌های «هویتِ کانال»: اعتبارسنجی، نسخه‌بندی و بازگشت، نگهبانِ هم‌خوانی و اصلاحِ یک‌کلیکی، ویزارد، پنلِ الگوریتم، قلاب‌ها در
مولدها و برنامهٔ بازاریابی، و API. همه با فروشگاهِ ساختگی؛ هیچ دادهٔ واقعی‌ای نیست.

Channel identity tests (synthetic store only; no network, no node, no model).
"""
import datetime as dt

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APITestCase

from apps.channel_identity import algorithm, fixes, guard, hooks, schema, service, textutil, wizard
from apps.channel_identity.context import IdentityContext
from apps.channel_identity.models import ChannelIdentity, ConsistencyReport
from apps.mktplan import planner, runner
from apps.mktplan.models import PlanItem
from apps.mktplan.testkit import make_store

BASE = {
    "goal": {"primary": "sales", "secondary": ["awareness"]},
    "niche": {"topic": "قهوه و دم‌آوری در خانه", "summary": "دانهٔ قهوهٔ تازه‌برشته و ابزار دم‌آوری",
              "include": ["قهوه", "اسپرسو", "دم‌آوری"], "exclude": ["سیاست", "ارزِ دیجیتال"], "keywords": ["قهوه", "اسپرسو", "دانه", "برشته", "فرنچ‌پرس"]},
    "audience": {"summary": "علاقه‌مندانِ قهوه در خانه", "interests": ["قهوه", "کافه"]},
    "pillars": [{"key": "tips", "label": "نکتهٔ دم‌آوری", "share": 50, "keywords": ["آسیاب", "دم‌آوری", "فرنچ‌پرس"], "tone": "calm_assured"},
                {"key": "offer", "label": "پیشنهاد و تخفیف", "share": 30, "keywords": ["تخفیف", "پیشنهاد"], "tone": "promo_hype"},
                {"key": "story", "label": "داستانِ مزرعه", "share": 20, "keywords": ["مزرعه", "داستان"], "tone": "storyteller"}],
    "visual": {"colors": ["#3B2A20", "#C8A27A"], "look": "warm", "caption": {"length": "medium", "emoji": "light", "hashtag_min": 3, "hashtag_max": 5,
                                                                              "branded_hashtag": "قهوه_خانه", "cta": "ذخیره کن"}},
    "voice": {"tone": "warm_friendly", "intensity": "medium", "formality": "friendly"},
    "rhythm": {"posts_per_week": 4, "reels_per_week": 2, "stories_per_week": 5, "days": [0, 2, 4]},
    "never": [{"text": "هرگز از «بهترین قهوهٔ دنیا» حرف نزن", "words": ["بهترین قهوهٔ دنیا"]}],
}

GOOD = "امروز دانهٔ قهوهٔ تازه‌برشته رسید ☕ برای دم‌آوری با فرنچ‌پرس آسیابِ متوسط بهترین است. ذخیره کن\n#قهوه_خانه #قهوه #دم‌آوری"


class TextUtilTests(SimpleTestCase):
    """ابزارِ متنِ فارسی."""

    def test_normalise_tokens_and_matching(self):
        """یکسان‌سازیِ ی/ک عربی، حذفِ بی‌اطلاع‌ها و تطبیقِ پیشوندی."""
        self.assertEqual(textutil.normalize("كتاب يك"), "کتاب یک")
        self.assertIn("قهوه", textutil.tokens("قهوه‌های تازه و برای شما"))
        self.assertNotIn("برای", textutil.tokens("قهوه برای شما"))
        self.assertTrue(textutil.matches("قهوهها", {"قهوه"}) or textutil.matches("قهوه‌ای", {"قهوه"}))
        self.assertFalse(textutil.matches("چای", {"قهوه"}))

    def test_emoji_hashtags_register(self):
        """شمارشِ شکلک/هشتگ و نشانه‌های محاوره‌ای/رسمی."""
        self.assertEqual(textutil.count_emoji("سلام ☕🔥 خوبی ✨"), 3)
        self.assertEqual(textutil.hashtags_in("متن #قهوه و #چای_سبز و #قهوه"), ["قهوه", "چای_سبز"])
        self.assertEqual(textutil.strip_emoji("الف ☕🔥 ب ✨", keep=1).count("☕"), 1)
        self.assertGreaterEqual(textutil.register("میخوام بریم اینجوری بگیرین")["colloquial"], 2)
        self.assertGreaterEqual(textutil.register("لطفاً ضمناً مشتریان گرامی توجه فرمایند")["formal"], 2)
        self.assertTrue(textutil.shorten("جملهٔ اول. " * 40, 100).endswith("."))

    def test_fa_text_digits_for_display(self):
        """پیامِ نمایشی با رقمِ فارسی (۵۴٪، ۲٫۵)؛ هشتگ، نامِ لاتین و نشانی دست نمی‌خورند."""
        self.assertEqual(textutil.fa_text("54٪ از متن‌ها، 2.5 ثانیه"), "۵۴٪ از متن‌ها، ۲٫۵ ثانیه")
        self.assertEqual(textutil.fa_text("هشتگِ برند (#shop24) و F0 و https://x.ir/a1"), "هشتگِ برند (#shop24) و F0 و https://x.ir/a1")
        self.assertEqual(textutil.fa_text(None), "")


class SchemaTests(SimpleTestCase):
    """اعتبارسنجیِ پروفایل."""

    def test_clean_roundtrip_is_idempotent(self):
        """پروفایلِ خوب بدونِ خطا؛ دوباره clean کردن همان را می‌دهد."""
        data, errors, notes = schema.clean(BASE)
        self.assertEqual(errors, [])
        self.assertEqual(schema.clean(data)[0], data)
        self.assertEqual(data["visual"]["colors"], ["#3B2A20", "#C8A27A"])

    def test_bad_values_give_persian_errors(self):
        """هدفِ ناشناخته، رنگِ بد، موضوعِ هم‌زمان مجاز و ممنوع ⇒ خطای فارسی."""
        bad = {"goal": {"primary": "world"}, "niche": {"include": ["الف"], "exclude": ["الف"]}, "visual": {"colors": ["red"]}}
        _d, errors, _n = schema.clean(bad)
        self.assertEqual(len(errors), 3)
        self.assertTrue(all(any("؀" <= ch <= "ۿ" for ch in e) for e in errors))

    def test_shares_note_and_empty_notes(self):
        """مجموعِ سهم ≠ ۱۰۰ و حوزهٔ خالی ⇒ یادداشتِ نرم (نه خطا)."""
        data = dict(BASE, pillars=[{"label": "الف", "share": 30}, {"label": "ب", "share": 30}])
        _d, errors, notes = schema.clean(data)
        self.assertEqual(errors, [])
        self.assertTrue(any("۱۰۰" in n for n in notes))
        self.assertTrue(any("حوزه" in n for n in schema.clean({})[2]))

    def test_never_rule_short_text_becomes_a_word_rule(self):
        """«هرگز»ِ کوتاه خودش واژهٔ ممنوع می‌شود؛ جملهٔ بلند بدونِ واژه قاعدهٔ توضیحی می‌ماند."""
        data = schema.clean({"never": ["تضمین", {"text": "این یک جملهٔ بلندِ توضیحی است که واژه ندارد"}]})[0]
        self.assertEqual(data["never"][0]["words"], ["تضمین"])
        self.assertEqual(data["never"][1]["words"], [])

    def test_completeness(self):
        """درصدِ پُربودن و فهرستِ بخش‌های خالی."""
        self.assertEqual(schema.completeness(schema.blank())["percent"], 0)
        self.assertEqual(schema.completeness(schema.clean(BASE)[0])["percent"], 100)

    def test_blank_is_not_shared_between_calls(self):
        """`blank()` هر بار شیءِ تازه می‌دهد (ویرایشِ یکی بقیه را عوض نمی‌کند)."""
        a = schema.blank()
        a["niche"]["include"].append("x")
        self.assertEqual(schema.blank()["niche"]["include"], [])


class ServiceTests(TestCase):
    """نسخه‌بندی، تاریخچه، بازگشت و دروازهٔ خواندنِ مولدها."""

    def setUp(self):
        """فروشگاه و کاربرِ ساختگی."""
        self.owner, self.store, _p = make_store()

    def test_no_identity_means_no_context(self):
        """بدونِ نسخهٔ ثبت‌شده ⇒ `context_for` برابرِ None و همهٔ قلاب‌ها خالی."""
        self.assertIsNone(service.context_for(self.store))
        self.assertEqual(hooks.prompt_block(self.store, "caption"), "")
        self.assertIsNone(hooks.hashtag_policy(self.store))
        self.assertIsNone(hooks.identity_tone(self.store))
        self.assertEqual(hooks.image_suffix(self.store), "")

    def test_versions_are_deliberate(self):
        """نسخهٔ ۱؛ ذخیرهٔ یکسان بی‌اثر؛ تغییر ⇒ نسخهٔ ۲ با فهرستِ تغییرها؛ بازگشت ⇒ نسخهٔ ۳ (تاریخچه خطی)."""
        row, v1, _n = service.save_version(self.store, BASE, user=self.owner, note="اولین بار")
        self.assertEqual((row.current_version, v1.version), (1, 1))
        _r, again, _n = service.save_version(self.store, BASE, user=self.owner)
        self.assertIsNone(again)
        changed = dict(BASE, goal={"primary": "education"})
        _r, v2, _n = service.save_version(self.store, changed, user=self.owner, note="تغییرِ هدف")
        self.assertEqual(v2.version, 2)
        self.assertTrue(any(c["path"] == "goal.primary" and c["before"] == "sales" and c["after"] == "education" for c in v2.changes))
        _r, v3 = service.rollback(self.store, 1, user=self.owner)
        self.assertEqual(v3.version, 3)
        self.assertEqual(service.active_data(self.store)["goal"]["primary"], "sales")
        hist = service.history(self.store)
        self.assertEqual([h["version"] for h in hist], [3, 2, 1])
        self.assertEqual(hist[0]["source"], "rollback")
        self.assertTrue(hist[0]["active"])
        self.assertEqual(ChannelIdentity.objects.get(store=self.store).versions.count(), 3)

    def test_invalid_data_is_refused_and_nothing_is_saved(self):
        """دادهٔ نامعتبر ⇒ `IdentityError` و هیچ نسخه‌ای ساخته نمی‌شود."""
        with self.assertRaises(service.IdentityError) as ctx:
            service.save_version(self.store, {"goal": {"primary": "zzz"}})
        self.assertTrue(ctx.exception.errors)
        self.assertEqual(ChannelIdentity.objects.filter(store=self.store).exclude(current_version=0).count(), 0)

    def test_unknown_version_rollback(self):
        """بازگشت به نسخهٔ ناموجود ⇒ `IdentityError(not_found)`."""
        service.save_version(self.store, BASE)
        with self.assertRaises(service.IdentityError) as ctx:
            service.rollback(self.store, 9)
        self.assertEqual(ctx.exception.code, "not_found")

    def test_context_reads_the_active_version(self):
        """`context_for` نسخه و دادهٔ فعال را می‌دهد؛ بلوکِ پرامپت «هرگز نکن» و شمارهٔ نسخه را دارد."""
        service.save_version(self.store, BASE)
        ctx = service.context_for(self.store)
        self.assertEqual(ctx.version, 1)
        block = ctx.prompt_block("caption")
        self.assertIn("NEVER", block)
        self.assertIn("version 1", block)
        self.assertIn("#قهوه_خانه", block)
        self.assertEqual(ctx.hashtag_policy(), {"min": 3, "max": 5, "branded": "قهوه_خانه"})
        self.assertEqual(ctx.tone_spec().tone, "warm_friendly")
        self.assertIn("#3B2A20", ctx.visual_prompt())
        self.assertIn("Visual identity", ctx.prompt_block("image"))
        self.assertIn("tips", {p["key"] for p in ctx.pillars})
        self.assertAlmostEqual(sum(ctx.pillar_targets().values()), 100.0, places=3)

    def test_other_channel_or_store_is_separate(self):
        """هویتِ هر فروشگاه جداست."""
        service.save_version(self.store, BASE)
        _o2, store2, _p = make_store(name="فروشگاه دیگر")
        self.assertIsNone(service.context_for(store2))


class GuardTests(TestCase):
    """نگهبانِ هم‌خوانی: سه محور، هشدارِ فارسی و اصلاحِ یک‌کلیکی."""

    def setUp(self):
        """هویتِ ثبت‌شده."""
        _o, self.store, _p = make_store()
        service.save_version(self.store, BASE)
        self.ctx = service.context_for(self.store)

    def check(self, text, **kw):
        """میان‌بر: سنجشِ یک متنِ پست."""
        return guard.check(self.ctx, guard.Subject(kind=kw.pop("kind", "post"), text=text, **kw))

    def test_on_brand_caption_is_ok(self):
        """کپشنِ هم‌حوزه، با هشتگ و شکلکِ مجاز ⇒ ok و بدونِ هشدار."""
        r = self.check(GOOD)
        self.assertEqual(r["verdict"], "ok", r["warnings"])
        self.assertGreaterEqual(r["score"], 80)
        self.assertIn("قهوه", r["matched"])

    def test_off_topic_is_flagged(self):
        """متنِ بی‌ربط به حوزه ⇒ انحرافِ موضوع (هشدارِ فارسی)."""
        r = self.check("امروز هوا عالی بود و رفتیم کنارِ دریا قدم زدیم و کلی خوش گذشت با خانواده #سفر #دریا #تعطیلات #خانواده")
        self.assertLess(r["topic"], 50)
        self.assertEqual(r["warnings"][0]["code"], "topic_off")
        self.assertNotEqual(r["verdict"], "ok")

    def test_excluded_topic_and_never_rule_are_hard(self):
        """موضوعِ ممنوع هشدارِ بالا + اصلاح؛ قاعدهٔ «هرگز» حکم را drift می‌کند."""
        r = self.check("قهوه و سیاست؛ قهوه دم‌آوری #قهوه #قهوه_خانه #دم‌آوری")
        self.assertIn("topic_excluded", [w["code"] for w in r["warnings"]])
        r2 = self.check("این بهترین قهوهٔ دنیا است برای دم‌آوری و اسپرسو #قهوه #قهوه_خانه #دم‌آوری")
        self.assertEqual(r2["verdict"], "drift")
        self.assertIn("never_rule", [w["code"] for w in r2["warnings"]])

    def test_style_rules_have_one_click_fixes(self):
        """شکلکِ زیاد، هشتگِ زیاد/کم و نبودِ هشتگِ برند هر کدام هشدار با اصلاحِ یک‌کلیکی‌اند."""
        r = self.check("قهوه تازه و دم‌آوری عالی ☕🔥✨😍🥰💥 #قهوه #چای #دم‌آوری #اسپرسو #کافه #دانه #برشته")
        codes = {w["code"]: w for w in r["warnings"]}
        self.assertIn("emoji_over", codes)
        self.assertIn("hashtag_over", codes)
        self.assertEqual(codes["hashtag_over"]["fix"]["action"], "trim_hashtags")
        self.assertIn("branded_missing", codes)
        self.assertTrue(all(w["fix"] for w in (codes["emoji_over"], codes["branded_missing"])))
        r3 = self.check("قهوهٔ تازه برای دم‌آوری")
        self.assertIn("hashtag_under", [w["code"] for w in r3["warnings"]])

    def test_tone_distance_and_register(self):
        """لحنِ صدایی دور از لحنِ کانال ⇒ هشدار با اصلاحِ «تغییرِ لحن»؛ لحنِ نزدیک ⇒ بی‌هشدار؛ سطحِ زبان هم سنجیده می‌شود."""
        near = self.check(GOOD, kind="reel", tone="calm_assured")
        self.assertNotIn("tone_far", [w["code"] for w in near["warnings"]])
        # «همسایه»ها: لحنِ ستون‌ها هم مجاز است (excited به promo_hype نزدیک است)؛ برای «دور» هویتی بدونِ لحنِ ستون می‌سازیم
        plain = schema.clean(dict(BASE, pillars=[dict(p, tone="") for p in BASE["pillars"]]))[0]
        plain_ctx = IdentityContext(plain, 1, self.store)
        far = guard.check(plain_ctx, guard.Subject(kind="reel", text=GOOD, tone="excited"))
        w = [x for x in far["warnings"] if x["code"] == "tone_far"]
        self.assertTrue(w)
        self.assertEqual(w[0]["fix"], {"action": "set_tone", "label": w[0]["fix"]["label"], "params": {"tone": "warm_friendly", "intensity": "medium"}})
        self.assertLess(far["tone"], near["tone"])
        self.assertNotIn("tone_far", [x["code"] for x in self.check(GOOD, kind="reel", tone="excited")["warnings"]])      # با ستونِ promo_hype همسایه است
        self.assertGreater(guard.tone_distance("serious_formal", "excited"), guard.tone_distance("warm_friendly", "storyteller"))
        data = schema.clean(dict(BASE, voice={"tone": "serious_formal", "formality": "formal"}))[0]
        formal_ctx = IdentityContext(data, 1, self.store)
        r = guard.check(formal_ctx, guard.Subject(kind="post", text="میخوام بریم اینجوری قهوه بگیرین برای دم‌آوری #قهوه #قهوه_خانه #اسپرسو"))
        self.assertIn("register_casual", [w["code"] for w in r["warnings"]])

    def test_empty_text_and_missing_vocabulary_never_invent_problems(self):
        """متنِ خالی یا هویتِ بدونِ حوزه ⇒ امتیازِ کامل (نگهبان مشکل نمی‌سازد)."""
        self.assertEqual(self.check("")["verdict"], "ok")
        bare = IdentityContext(schema.clean({"goal": {"primary": "sales"}})[0], 1, None)
        r = guard.check(bare, guard.Subject(kind="post", text="یک متنِ کاملاً بی‌ربط دربارهٔ هر چیزی که دلتان بخواهد باشد"))
        self.assertEqual(r["topic"], 100.0)

    def test_palette_distance(self):
        """رنگ‌های دور از پالتِ برند هشدارِ سبک می‌دهند؛ رنگِ نزدیک نه."""
        far = self.check(GOOD, colors=["#00FF00"])
        self.assertIn("color_off", [w["code"] for w in far["warnings"]])
        near = self.check(GOOD, colors=["#3C2B21"])
        self.assertNotIn("color_off", [w["code"] for w in near["warnings"]])

    def test_fingerprint_is_stable_and_sensitive(self):
        """اثرِ انگشت با متن/نسخه عوض می‌شود و با تکرارِ ورودی ثابت است."""
        a = guard.Subject(text="الف").fingerprint(1)
        self.assertEqual(a, guard.Subject(text="الف").fingerprint(1))
        self.assertNotEqual(a, guard.Subject(text="ب").fingerprint(1))
        self.assertNotEqual(a, guard.Subject(text="الف").fingerprint(2))

    def test_score_recent_over_last_posts(self):
        """امتیازِ N پستِ اخیر: میانگینِ محورها، توازنِ ستون‌ها و رایج‌ترین هشدار روی کارهای تأییدشده."""
        plan, _info = planner.ensure_plan(self.store)
        items = list(plan.items.filter(kind__in=("post", "carousel", "reel", "story"))[:6])
        texts = [GOOD, GOOD, "سلام دوستان عزیز امروز هوا خیلی خوب بود و رفتیم بیرون #سفر #دریا", GOOD, "قهوه و سیاست و اسپرسو برای دم‌آوری #قهوه", GOOD]
        for it, txt in zip(items, texts):
            it.draft, it.decision = txt, "approved"
            it.save()
        out = guard.score_recent(self.store, self.ctx, n=10)
        self.assertEqual(out["n"], 6)
        self.assertGreater(out["axes"]["topic"], 0)
        self.assertTrue(out["top_warnings"])
        self.assertEqual({r["verdict"] for r in out["rows"]} <= {"ok", "warn", "drift"}, True)
        self.assertEqual(guard.score_recent(self.store, self.ctx, n=10)["score"], out["score"])
        empty_store = make_store(name="خالی")[1]
        self.assertEqual(guard.score_recent(empty_store, self.ctx)["n"], 0)


class FixTests(TestCase):
    """اصلاح‌های یک‌کلیکی قطعی‌اند."""

    def setUp(self):
        """هویت و یک کارِ برنامه."""
        _o, self.store, _p = make_store()
        service.save_version(self.store, BASE)
        self.ctx = service.context_for(self.store)

    def test_text_fixes(self):
        """هر اصلاح همان کاری را می‌کند که برچسبش می‌گوید و دوباره اجرا همان نتیجه را می‌دهد."""
        text = "قهوه ☕🔥✨😍 تازه دم‌آوری. جملهٔ دوم. #الف #ب #ج #د #ه #و"
        out, _n = fixes.fix_text(text, "trim_hashtags", {"max": 3}, self.ctx)
        self.assertEqual(textutil.hashtags_in(out), ["الف", "ب", "ج"])
        out, _n = fixes.fix_text(text, "trim_emoji", {"keep": 1}, self.ctx)
        self.assertEqual(textutil.count_emoji(out), 1)
        out, _n = fixes.fix_text("قهوه تازه #قهوه", "add_branded", {"tag": "قهوه_خانه"}, self.ctx)
        self.assertEqual(textutil.hashtags_in(out)[0], "قهوه_خانه")
        out, _n = fixes.fix_text("قهوه تازه", "add_hashtags", {"min": 3, "max": 5}, self.ctx)
        self.assertGreaterEqual(len(textutil.hashtags_in(out)), 3)
        out, _n = fixes.fix_text("قهوه تازه", "append_cta", {"cta": "ذخیره کن"}, self.ctx)
        self.assertTrue(out.endswith("ذخیره کن"))
        out, _n = fixes.fix_text("جملهٔ اول است. " * 80 + "#قهوه", "shorten", {"max_chars": 200}, self.ctx)
        self.assertLessEqual(len(textutil.body_without_hashtags(out)), 200)
        self.assertEqual(textutil.hashtags_in(out), ["قهوه"])
        out, _n = fixes.fix_text("عالیه!!! خیلی خوبه!!! بیایید!!!", "soften_exclaims", {}, self.ctx)
        self.assertEqual(out.count("!"), 1)
        out, _n = fixes.fix_text("قهوه خوب است. اما سیاست بد است. باز هم قهوه.", "remove_words", {"words": ["سیاست"], "sentence": True}, self.ctx)
        self.assertNotIn("سیاست", out)
        self.assertIn("قهوه", out)
        with self.assertRaises(fixes.FixError):
            fixes.fix_text("x", "format_disk", {}, self.ctx)

    def test_apply_to_item_rescans_and_blocks_approved(self):
        """اصلاحِ کارِ برنامه: متن و meta عوض می‌شود، نگهبان دوباره می‌زند؛ کارِ تأییدشده اصلاح نمی‌شود."""
        plan, _i = planner.ensure_plan(self.store)
        item = plan.items.filter(kind="post").first()
        item.draft = "قهوه تازه ☕🔥✨😍🥰💥 #قهوه #چای #دم‌آوری #اسپرسو #کافه #دانه #برشته"
        item.save()
        out = fixes.apply_to_item(item, "trim_emoji", {"keep": 3}, self.ctx)
        item.refresh_from_db()
        self.assertEqual(textutil.count_emoji(item.draft), 3)
        self.assertNotIn("emoji_over", [w["code"] for w in out["report"]["warnings"]])
        self.assertEqual(item.meta["identity"]["fp"], out["report"]["fp"])
        voice_item = plan.items.filter(kind="reel").first()
        fixes.apply_to_item(voice_item, "set_tone", {"tone": "storyteller"}, self.ctx)
        voice_item.refresh_from_db()
        self.assertEqual((voice_item.meta["tone"]["tone"], voice_item.meta["tone_source"]), ("storyteller", "identity_fix"))
        voice_item.decision = "approved"
        voice_item.save()
        with self.assertRaises(fixes.FixError):
            fixes.apply_to_item(voice_item, "trim_emoji", {}, self.ctx)


class WizardTests(TestCase):
    """ویزارد: پیشنهاد با شاهد، بدونِ ذخیره و بدونِ حدسِ بی‌پشتوانه."""

    def test_empty_store_gets_an_empty_honest_proposal(self):
        """فروشگاهِ بدونِ داده ⇒ `empty` درست و هیچ فیلدی پر نمی‌شود."""
        owner = User.objects.create_user("w1", password="x")
        from apps.stores.models import Store

        store = Store.objects.create(owner=owner, name="تازه")
        out = wizard.propose(store)
        self.assertTrue(out["empty"])
        self.assertEqual(out["data"]["goal"]["primary"], "")
        self.assertIsNone(service.get(store))

    def test_proposal_from_store_products_and_captions(self):
        """از توضیحِ فروشگاه، محصول‌ها و کپشن‌های گذشته: حوزه، کلیدواژه، سیاستِ کپشن و هشتگِ برند همراهِ شاهد."""
        from apps.content.models import Caption

        _o, store, product = make_store()
        for i in range(6):
            Caption.objects.create(store=store, product=product, platform="INSTAGRAM", medium_text=f"قهوهٔ تازه شمارهٔ {i} برای دم‌آوری ☕\n#قهوه_خانه #قهوه #دم‌آوری",
                                   hashtags=["قهوه_خانه", "قهوه", "دم‌آوری"])
        out = wizard.propose(store)
        data = out["data"]
        self.assertFalse(out["empty"])
        self.assertEqual(data["niche"]["topic"], "خدمات ورزشی برای مربیان")
        self.assertEqual(data["visual"]["caption"]["branded_hashtag"], "قهوه_خانه")
        self.assertEqual(data["visual"]["caption"]["emoji"], "light")
        self.assertIn("niche.topic", out["evidence"])
        self.assertTrue(any("کپشن" in s for s in out["evidence"]["visual.caption.branded_hashtag"]))
        self.assertEqual(out["confidence"]["visual.caption.branded_hashtag"], "high")
        if data["goal"]["primary"]:
            self.assertIn("goal.primary", out["evidence"])
        self.assertEqual(out["errors"], [])
        self.assertIsNone(service.get(store))                 # فقط پیشنهاد؛ چیزی ذخیره نشد

    def test_goal_guess_is_marked_as_a_guess(self):
        """هدفِ حدسی همیشه با «حدس است» در شاهد می‌آید و اطمینانِ کم دارد."""
        _o, store, _p = make_store()
        store.description = "فروشگاهِ آنلاین؛ سفارش بدهید و خرید کنید."
        store.save()
        out = wizard.propose(store)
        if "goal.primary" in out["evidence"]:
            self.assertIn("حدس", out["evidence"]["goal.primary"][0])
            self.assertEqual(out["confidence"]["goal.primary"], "low")


class AlgorithmTests(TestCase):
    """پنلِ الگوریتم: منبع‌دار، صادقانه، و بررسیِ برنامه."""

    def test_every_principle_has_a_source_a_date_and_an_honest_class(self):
        """هر اصل منبع (نشانیِ https، تاریخ) و کلاسِ اطمینان دارد؛ «official» فقط برای دامنهٔ اینستاگرام."""
        for p in algorithm.PRINCIPLES:
            self.assertIn(p["confidence"], algorithm.CONFIDENCE_FA)
            self.assertTrue(p["sources"])
            for s in p["sources"]:
                self.assertTrue(s["url"].startswith("https://"))
                self.assertTrue(s["date"] and s["title"])
            if p["confidence"] == "official":          # «رسمی» فقط وقتی همهٔ منبع‌ها از دامنهٔ خودِ اینستاگرام‌اند
                self.assertTrue(all(s["url"].split("/")[2].endswith("instagram.com") for s in p["sources"]), p["key"])
        keys = {p["key"] for p in algorithm.PRINCIPLES}
        self.assertTrue({"signals", "hook", "original", "keywords", "hashtags", "reels_length", "consistency", "surfaces"} <= keys)
        self.assertIn("نه تضمینِ", algorithm.DISCLAIMER)

    def test_no_invented_numbers(self):
        """ادعاهای بی‌منبع (سقفِ رسمیِ ۵ هشتگ، «ارسال ۳ تا ۵ برابرِ لایک»، ساعتِ طلایی) فقط به‌صورتِ «نیافتیم/نیست» می‌آیند، نه ادعا."""
        blob = " ".join(p["claim"] + p["note"] for p in algorithm.PRINCIPLES)
        self.assertIn("نیافتیم", blob)
        self.assertIn("در منبعِ رسمی نیست", blob)
        for p in algorithm.PRINCIPLES:
            self.assertNotRegex(p["claim"], r"تضمین می‌کند|حتماً|همیشه")

    def test_evaluate_without_plan_is_na_and_with_plan_judges(self):
        """بدونِ برنامه ⇒ همه na؛ با برنامه ⇒ برای هر اصل وضعیتِ pass/warn/na با خلاصهٔ فارسی."""
        _o, store, _p = make_store()
        service.save_version(store, BASE)
        ctx = service.context_for(store)
        self.assertTrue(all(r["status"] == "na" for r in algorithm.evaluate(store, ctx)))
        plan, _i = planner.ensure_plan(store)
        for it in plan.items.filter(kind__in=("post", "reel", "story", "carousel")):
            it.draft = GOOD if it.kind in ("post", "carousel") else "چرا قهوهٔ خانگی تلخ می‌شود؟ دم‌آوری درست را ببینید و ذخیره کن #قهوه #قهوه_خانه #دم‌آوری"
            it.save()
        rows = algorithm.evaluate(store, ctx, plan)
        by = {r["key"]: r for r in rows}
        self.assertEqual(by["surfaces"]["status"], "pass")
        self.assertEqual(by["hook"]["status"], "pass")
        self.assertIn(by["hashtags"]["status"], ("pass", "warn"))
        self.assertEqual(by["original"]["status"], "pass")
        self.assertTrue(all(r["summary"] for r in rows))
        self.assertFalse(any(ch.isascii() and ch.isdigit() for r in rows for ch in r["summary"]), "رقمِ لاتین در پیامِ اصل")
        self.assertIn(algorithm.summary(rows)["percent"], range(0, 101))

    def test_hook_detector(self):
        """جملهٔ اولِ قلاب‌دار: پرسش/عدد/واژهٔ قلاب؛ مقدمهٔ طولانی نه."""
        self.assertTrue(algorithm.hook_ok("چرا قهوهٔ شما تلخ می‌شود؟ اینجا می‌گوییم."))
        self.assertTrue(algorithm.hook_ok("۳ اشتباهِ دم‌آوری. اولی ساده است."))
        self.assertFalse(algorithm.hook_ok("سلام و درود فراوان خدمت همهٔ دوستان و همراهان عزیز و گرامی که امروز اینجا هستند و ما را همراهی می‌کنند"))
        self.assertFalse(algorithm.hook_ok(""))


class GateAndHookTests(TestCase):
    """اتصال به برنامهٔ بازاریابی و مولدها."""

    def setUp(self):
        """فروشگاه و برنامه."""
        self.owner, self.store, _p = make_store()
        self.plan, _i = planner.ensure_plan(self.store)

    def _post(self):
        """یک کارِ پستِ برنامه."""
        return self.plan.items.filter(kind="post").first()

    def test_without_identity_nothing_changes(self):
        """فروشگاهِ بدونِ هویت: وضعیتِ کارها، پرامپتِ کپشن و پیام‌ها مثلِ پیش است."""
        it = self._post()
        it.draft = "یک متنِ بی‌ربط"
        it.save()
        runner.sync_item(it)
        it.refresh_from_db()
        self.assertEqual(it.status, PlanItem.Status.DRAFTED)
        self.assertNotIn("identity", it.meta)
        from services.ai.prompts.product_analysis import brand_context

        self.assertNotIn("channel's fixed identity", brand_context(self.store))

    def test_drifting_draft_is_held_back_with_a_persian_warning(self):
        """با هویتِ ثبت‌شده، پیش‌نویسِ منحرف «نیازمندِ شما» می‌شود؛ بعد از اصلاح یا «انحرافِ عمدی» آزاد می‌شود."""
        service.save_version(self.store, BASE)
        it = self._post()
        it.draft = "این بهترین قهوهٔ دنیا است #قهوه"
        it.save()
        runner.sync_item(it)
        it.refresh_from_db()
        self.assertEqual(it.status, PlanItem.Status.NEEDS_YOU)
        self.assertIn("هویتِ کانال", it.message)
        self.assertEqual(it.meta["identity"]["verdict"], "drift")
        self.assertTrue(ConsistencyReport.objects.filter(store=self.store, subject_id=str(it.pk)).exists())
        before = ConsistencyReport.objects.count()
        runner.sync_item(it)
        self.assertEqual(ConsistencyReport.objects.count(), before)            # بدونِ تغییر ⇒ دوباره ثبت نمی‌شود
        meta = dict(it.meta)
        meta["identity_ignored"] = {"reason": "عمدی"}
        it.meta = meta
        it.save()
        runner.sync_item(it)
        it.refresh_from_db()
        self.assertEqual(it.status, PlanItem.Status.DRAFTED)
        self.assertTrue(runner.item_public(it)["identity_ignored"])

    def test_good_draft_passes_and_approved_items_are_not_judged(self):
        """پیش‌نویسِ هم‌خوان ⇒ همان وضعیتِ پیشین؛ کارِ تأییدشده سنجیده نمی‌شود."""
        service.save_version(self.store, BASE)
        it = self._post()
        it.draft = GOOD
        it.save()
        runner.sync_item(it)
        it.refresh_from_db()
        self.assertEqual(it.status, PlanItem.Status.DRAFTED)
        self.assertEqual(it.meta["identity"]["verdict"], "ok")
        it2 = self.plan.items.filter(kind="carousel").first()
        it2.draft, it2.decision = "بی‌ربط به همه‌چیز و کاملاً خارج از حوزه #الف", "approved"
        it2.save()
        runner.sync_item(it2)
        it2.refresh_from_db()
        self.assertNotIn("identity", it2.meta)

    def test_plan_gets_tone_suggestions_that_users_keep(self):
        """هر کارِ صدادار لحنِ پیشنهادی با دلیل می‌گیرد؛ انتخابِ کاربر با ساختِ دوبارهٔ برنامه بازنویسی نمی‌شود."""
        service.save_version(self.store, BASE)
        hooks.annotate_plan(self.plan)
        voice_items = list(self.plan.items.filter(kind__in=hooks.TONE_KINDS))
        self.assertTrue(voice_items)
        self.assertTrue(all(i.meta.get("tone", {}).get("tone") and i.meta.get("tone_reason") for i in voice_items))
        target = voice_items[0]
        meta = dict(target.meta)
        meta.update({"tone": {"tone": "serious_formal", "intensity": "high"}, "tone_source": "user"})
        target.meta = meta
        target.save()
        planner.ensure_plan(self.store)
        target.refresh_from_db()
        self.assertEqual(target.meta["tone"]["tone"], "serious_formal")

    def test_generator_prompts_read_the_identity(self):
        """کپشن/اسکریپت، ایده‌ها و پوستر بلوکِ هویت را در پرامپت می‌گیرند؛ بدونِ هویت چیزی اضافه نمی‌شود."""
        from apps.ideabank import generator
        from services.ai.prompts import image_studio
        from services.ai.prompts.product_analysis import brand_context

        _o, store, product = make_store()
        self.assertEqual(image_studio._identity_look(product), "")
        self.assertEqual(generator._identity_block(store), "")
        service.save_version(store, BASE)
        self.assertIn("NEVER", brand_context(store))
        self.assertIn("Allowed topics", generator._identity_block(store))
        self.assertIn("brand color palette", image_studio._identity_look(product))

    def test_voice_defaults_to_the_identity_tone(self):
        """وقتی فروشگاه لحنِ پیش‌فرضِ صدا ندارد، لحنِ هویت به گوینده می‌رسد؛ لحنِ پیش‌فرضِ فروشگاه برتر است."""
        from services.audio import tts

        service.save_version(self.store, BASE)
        self.assertEqual(tts._choose_tone(self.store, None, None).tone, "warm_friendly")
        profile = self.store.profile
        profile.voice_profile = {"tone": "excited", "tone_intensity": "low"}
        profile.save()
        self.store.refresh_from_db()
        self.assertEqual(tts._choose_tone(self.store, None, None).tone, "excited")

    def test_voiceover_producer_passes_the_item_tone(self):
        """تولیدکنندهٔ «گوینده» لحنِ ذخیره‌شده در کارِ برنامه را به `create_speech` می‌دهد."""
        from unittest.mock import patch

        from apps.mktplan import producers

        item = self.plan.items.filter(kind="voiceover").first()
        item.meta = {**(item.meta or {}), "tone": {"tone": "storyteller", "intensity": "high"}, "tone_source": "user"}
        item.save()
        seen = {}

        def fake(store, owner, **kw):
            """جایگزینِ create_speech: فقط آرگومان‌ها را ثبت می‌کند."""
            seen.update(kw)
            raise producers.NodeNotReady("test")

        from apps.mktplan import facts as facts_mod

        failure = []
        with patch("services.audio.studio.voices", return_value=[{"engine": "moss-fa", "id": "moss:mana"}]), patch("services.audio.studio.create_speech", fake):
            ctx = producers.Ctx(plan=self.plan, store=self.store, user=self.owner, f=facts_mod.store_facts(self.store), log=lambda m: None)
            try:
                producers.p_voiceover(ctx, item)
            except producers.NodeNotReady:
                pass                                           # fake همین را برمی‌انگیزد؛ فقط آرگومانِ ارسالی مهم است
            except Exception as exc:  # noqa: BLE001
                failure.append(repr(exc))
        self.assertEqual(failure, [])
        self.assertEqual(seen.get("tone"), {"tone": "storyteller", "intensity": "high"})


class ApiTests(APITestCase):
    """API هویتِ کانال."""

    def setUp(self):
        """کاربر، فروشگاه و آدرس پایه."""
        self.owner, self.store, _p = make_store()
        self.client.force_authenticate(self.owner)
        self.base = f"/api/v1/stores/{self.store.pk}/channel-identity/"

    def test_get_empty_then_put_then_history_and_rollback(self):
        """GET خالی ⇒ PUT نسخهٔ ۱ ⇒ PUT تغییر نسخهٔ ۲ ⇒ تاریخچه ⇒ بازگشت (نسخهٔ ۳)."""
        r = self.client.get(self.base)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data["exists"])
        self.assertIn("goals", r.data["options"])
        self.assertTrue(r.data["options"]["tones"])
        r = self.client.put(self.base, {"data": BASE, "note": "شروع"}, format="json")
        self.assertEqual((r.status_code, r.data["version"], r.data["version_created"]), (200, 1, True))
        r = self.client.put(self.base, {"data": BASE}, format="json")
        self.assertFalse(r.data["version_created"])
        r = self.client.put(self.base, {"data": dict(BASE, goal={"primary": "leads"}), "note": "تغییر"}, format="json")
        self.assertEqual(r.data["version"], 2)
        h = self.client.get(self.base + "history/").data["versions"]
        self.assertEqual([v["version"] for v in h], [2, 1])
        self.assertTrue(h[0]["changes"])
        v = self.client.get(self.base + "versions/1/")
        self.assertEqual(v.data["data"]["goal"]["primary"], "sales")
        self.assertTrue(v.data["diff_to_current"])
        r = self.client.post(self.base + "rollback/", {"version": 1}, format="json")
        self.assertEqual((r.status_code, r.data["version"]), (200, 3))
        self.assertEqual(self.client.post(self.base + "rollback/", {"version": 99}, format="json").status_code, 404)

    def test_put_invalid_is_400_with_errors(self):
        """دادهٔ نامعتبر ⇒ ۴۰۰ با `errors` فارسی و بدونِ نسخه."""
        r = self.client.put(self.base, {"data": {"visual": {"colors": ["نه-رنگ"]}}}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.data["errors"])
        self.assertFalse(self.client.get(self.base).data["exists"])

    def test_check_and_fix_text(self):
        """سنجشِ متن (۴۰۹ بدونِ هویت) و اصلاحِ متن با گزارشِ تازه."""
        r = self.client.post(self.base + "check/", {"text": "قهوه"}, format="json")
        self.assertEqual((r.status_code, r.data["code"]), (409, "no_identity"))
        self.client.put(self.base, {"data": BASE}, format="json")
        r = self.client.post(self.base + "check/", {"text": "قهوه ☕🔥✨😍🥰💥 تازه #قهوه #چای #دم‌آوری #اسپرسو #کافه #دانه", "kind": "post"}, format="json")
        self.assertEqual(r.status_code, 200)
        codes = [w["code"] for w in r.data["warnings"]]
        self.assertIn("emoji_over", codes)
        fix = [w for w in r.data["warnings"] if w["code"] == "hashtag_over"][0]["fix"]
        r2 = self.client.post(self.base + "fix-text/", {"text": "قهوه #الف #ب #ج #د #ه #و", "action": fix["action"], "params": fix["params"]}, format="json")
        self.assertEqual(len(textutil.hashtags_in(r2.data["text"])), 5)
        self.assertEqual(self.client.post(self.base + "fix-text/", {"text": "x", "action": "boom"}, format="json").status_code, 400)

    def test_item_fix_and_ignore_endpoints(self):
        """اصلاحِ یک‌کلیکیِ کارِ برنامه و «انحرافِ عمدی» از API؛ وضعیتِ کار همگام می‌شود."""
        self.client.put(self.base, {"data": BASE}, format="json")
        plan, _i = planner.ensure_plan(self.store)
        item = plan.items.filter(kind="post").first()
        item.draft = "قهوه تازه برای دم‌آوری ☕🔥✨😍🥰💥 #قهوه #قهوه_خانه #اسپرسو"
        item.save()
        runner.sync_item(item)
        r = self.client.post(self.base + f"items/{item.pk}/fix/", {"action": "trim_emoji", "params": {"keep": 3}}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(textutil.count_emoji(r.data["item"]["draft"]), 3)
        self.assertIn("identity", r.data["item"])
        r = self.client.post(self.base + f"items/{item.pk}/ignore/", {"reason": "عمدی"}, format="json")
        self.assertTrue(r.data["item"]["identity_ignored"])

    def test_wizard_consistency_and_algorithm(self):
        """ویزارد (بدونِ ذخیره)، امتیازِ هم‌خوانی (۴۰۹ بدونِ هویت) و پنلِ الگوریتم."""
        r = self.client.get(self.base + "wizard/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("evidence", r.data)
        self.assertFalse(self.client.get(self.base).data["exists"])
        self.assertEqual(self.client.get(self.base + "consistency/").status_code, 409)
        r = self.client.get(self.base + "algorithm/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["principles"]), len(algorithm.PRINCIPLES))
        self.assertIn("disclaimer", r.data)
        self.assertFalse(r.data["has_identity"])
        self.client.put(self.base, {"data": BASE}, format="json")
        r = self.client.get(self.base + "consistency/?n=10")
        self.assertEqual((r.status_code, r.data["n"]), (200, 0))

    def test_other_users_cannot_reach_the_store(self):
        """کاربرِ بیرونی نه می‌خواند و نه می‌نویسد؛ ناشناس هم نه."""
        other = User.objects.create_user("stranger", password="x")
        self.client.force_authenticate(other)
        self.assertIn(self.client.get(self.base).status_code, (403, 404))
        self.assertIn(self.client.put(self.base, {"data": BASE}, format="json").status_code, (403, 404))
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.base).status_code, 401)

    def test_plan_item_tone_override_and_reset(self):
        """کاربر لحنِ یک کار را عوض می‌کند (`tone_source=user`)، لحنِ نامعتبر ۴۰۰ می‌دهد و خالی‌کردن به پیشنهادِ برنامه‌ریز برمی‌گرداند."""
        plan, _i = planner.ensure_plan(self.store)
        item = plan.items.filter(kind__in=hooks.TONE_KINDS).first()
        url = f"/api/v1/stores/{self.store.pk}/marketing-plan/items/{item.pk}/"
        self.assertEqual(item.meta["tone_source"], "planner")
        r = self.client.patch(url, {"tone": "excited", "tone_intensity": "high", "tone_rate": 5}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["item"]["tone"]["tone"], "excited")
        self.assertEqual(r.data["item"]["tone_source"], "user")
        self.assertEqual(r.data["item"]["tone"]["rate"], 5.0)
        self.assertEqual(self.client.patch(url, {"tone": "angry"}, format="json").status_code, 400)
        r = self.client.patch(url, {"tone": ""}, format="json")
        self.assertEqual(r.data["item"]["tone_source"], "planner")
        self.assertTrue(r.data["item"]["tone_reason"])
        r = self.client.patch(url, {"tone": "neutral"}, format="json")
        self.assertEqual(r.data["item"]["tone"]["tone"], "neutral")


class VoiceApiToneTests(APITestCase):
    """تنظیماتِ صدای فروشگاه لحن را می‌گیرد، ذخیره و پیشنهاد می‌دهد."""

    def setUp(self):
        """کاربر و فروشگاه."""
        self.owner, self.store, _p = make_store()
        self.client.force_authenticate(self.owner)
        self.url = f"/api/v1/stores/{self.store.pk}/voice/"

    def test_patch_saves_the_default_tone_and_get_returns_options(self):
        """لحنِ پیش‌فرض ذخیره و برمی‌گردد؛ گزینه‌های لحن (هشت لحن) در `options` است؛ لحنِ نامعتبر ۴۰۰."""
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["options"]["tone"]["tones"]), 9)
        self.assertEqual(r.data["profile"]["tone"], "")
        r = self.client.patch(self.url, {"profile": {"gender": "female", "tone": "warm_friendly", "tone_intensity": "high", "tone_rate": 3, "tone_pitch": -0.5}}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.data["profile"]["tone"], r.data["profile"]["tone_intensity"], r.data["profile"]["tone_rate"]), ("warm_friendly", "high", 3.0))
        self.store.profile.refresh_from_db()
        self.assertEqual(self.store.profile.voice_profile["tone"], "warm_friendly")
        self.assertIn("گرم", r.data["description"])
        bad = self.client.patch(self.url, {"profile": {"gender": "male", "tone": "angry"}}, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_old_saved_profile_without_tone_still_loads(self):
        """پروفایلِ قدیمی (بدونِ کلیدِ لحن) بدونِ خطا بارگذاری می‌شود و بی‌لحن است."""
        p = self.store.profile
        p.voice_profile = {"gender": "male", "rate": 5}
        p.save()
        r = self.client.get(self.url)
        self.assertEqual((r.status_code, r.data["profile"]["tone"], r.data["profile"]["rate"]), (200, "", 5))

    def test_tone_suggest_endpoint(self):
        """پیشنهادِ لحن بر پایهٔ قالب/ستون؛ با هویتِ ثبت‌شده، لحنِ ستونِ هویت اولویت دارد."""
        url = self.url + "tone-suggest/"
        r = self.client.post(url, {"kind": "reel"}, format="json")
        self.assertEqual((r.status_code, r.data["tone"]), (200, "cheerful_energetic"))
        self.client.put(f"/api/v1/stores/{self.store.pk}/channel-identity/", {"data": BASE}, format="json")
        r = self.client.post(url, {"kind": "post", "pillar": "نکتهٔ دم‌آوری"}, format="json")
        self.assertEqual(r.data["tone"], "calm_assured")
        self.assertTrue(r.data["reason"])
