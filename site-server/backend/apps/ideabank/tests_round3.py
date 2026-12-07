"""دورِ سومِ «آمادگیِ بازار» (۱۲/۰۷) در بانکِ ایده: کلیشهٔ «بدونِ ادعای علمی یا پزشکی» در هیچ راهِ ساختنِ ایده برای فروشگاهِ غیرِ سلامت نمی‌آید؛ فرمانِ ideabank_clean ایده‌های قدیمی را پاک می‌کند."""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from apps.stores.models import Store

from . import bank, fill, formulas
from .models import StoreIdea

User = get_user_model()
NOTE = "بدونِ ادعای علمی یا پزشکی"


def store_of(business: str, name: str = "فروشگاه آزمون", owner: str = "r3-owner"):
    """فروشگاهِ ساختگی با نوعِ کسب‌وکارِ داده‌شده ⇒ (user، store)."""
    user = User.objects.create_user(owner, password="x")
    return user, Store.objects.create(owner=user, name=name, business_type=business, target_audience="کشاورزان")


class StripRuleTests(SimpleTestCase):
    """خودِ قاعده: جمله فقط در حوزهٔ سلامت می‌ماند."""

    def test_strip_irrelevant(self):
        """غیرِ سلامت ⇒ جمله (با و بی‌کسره، با «؛») می‌افتد؛ سلامت ⇒ بی‌تغییر؛ تکرارپذیر."""
        t = f"یک توصیه دربارهٔ آبیاری؛ {NOTE}."
        self.assertEqual(fill.strip_irrelevant(t, False), "یک توصیه دربارهٔ آبیاری")
        self.assertEqual(fill.strip_irrelevant(t.replace("نِ", "ن"), False), "یک توصیه دربارهٔ آبیاری")
        self.assertEqual(fill.strip_irrelevant(t, True), t)
        once = fill.strip_irrelevant(t, False)
        self.assertEqual(fill.strip_irrelevant(once, False), once)

    def test_clean_idea_only_touches_text_fields(self):
        """clean_idea فقط فیلدهای متنیِ ایده را می‌شوید و بقیهٔ کلیدها را نگه می‌دارد."""
        idea = {"title": "الف", "logline": f"ب؛ {NOTE}.", "hook": "ج", "format": "photo", "tags": ["x"]}
        out = fill.clean_idea(idea, health=False)
        self.assertEqual(out["logline"], "ب")
        self.assertEqual((out["format"], out["tags"], out["title"]), ("photo", ["x"], "الف"))
        self.assertEqual(fill.clean_idea(idea)["logline"], idea["logline"])        # نه store نه health ⇒ بی‌تغییر


class EveryPathTests(TestCase):
    """هر راهِ ساختنِ ایده برای فروشگاهِ آبیاری بی‌کلیشه است."""

    def test_formula_path_has_no_medical_note_for_irrigation(self):
        """فرمول «نکتهٔ این فصل» (formulas.py خطِ ۶۶) برای حوزهٔ غیرِ سلامت بی‌جمله ساخته می‌شود؛ برای ورزش می‌ماند."""
        _u, irrigation = store_of("آبپاش و اتصالاتِ آبیاری")
        ctx = fill.context(irrigation)
        self.assertFalse(ctx["health"])
        ideas = formulas.rule_ideas(ctx=ctx, topic="اتصال سریع", category="tips", count=12)
        season = [i for i in ideas if i["formula"] == "tip_season"]
        self.assertTrue(season)
        for i in ideas:
            for f in fill.IDEA_TEXT_FIELDS:
                self.assertNotIn("پزشکی", i[f])
        _u2, gym = store_of("باشگاه ورزشی", owner="r3-owner2")
        gideas = formulas.rule_ideas(ctx=fill.context(gym), topic="تمرین", category="tips", count=12)
        self.assertTrue(any(NOTE in i["logline"] for i in gideas if i["formula"] == "tip_season"))

    def test_create_update_and_generated_paths(self):
        """create_idea / update_idea / add_generated برای فروشگاهِ غیرِ سلامت جمله را می‌اندازند، حتی اگر کاربر یا هوش مصنوعی آورده باشد."""
        _u, store = store_of("آبپاش و اتصالاتِ آبیاری")
        data = {"title": "نکتهٔ فصل", "logline": f"یک توصیهٔ کوتاه؛ {NOTE}.", "hook": "این فصل", "category": "tips", "format": "photo"}
        made = bank.create_idea(store, data)
        self.assertNotIn("پزشکی", StoreIdea.objects.get(store=store, key=made["key"]).data["logline"])
        upd = bank.update_idea(store, made["key"], {"logline": f"متنِ تازه؛ {NOTE}."})
        self.assertNotIn("پزشکی", StoreIdea.objects.get(store=store, key=upd["key"]).data["logline"])
        gen = bank.add_generated(store, [{**data, "title": "عنوانِ دیگر"}])
        self.assertNotIn("پزشکی", StoreIdea.objects.get(store=store, key=gen[0]["key"]).data["logline"])

    def test_health_store_keeps_the_note(self):
        """فروشگاهِ ورزش جمله را نگه می‌دارد (آن‌جا معنا دارد)."""
        _u, store = store_of("باشگاه ورزشی", name="باشگاه آزمون")
        made = bank.create_idea(store, {"title": "نکته", "logline": f"توصیه؛ {NOTE}.", "hook": "ه", "category": "tips", "format": "photo"})
        self.assertIn(NOTE, StoreIdea.objects.get(store=store, key=made["key"]).data["logline"])


class CleanCommandTests(TestCase):
    """فرمانِ ideabank_clean ایده‌های قدیمیِ ذخیره‌شده را پاک می‌کند."""

    def test_command_cleans_irrigation_and_leaves_gym(self):
        """ردیفِ قدیمیِ فروشگاهِ آبیاری پاک می‌شود، ردیفِ باشگاه نه؛ --dry-run چیزی نمی‌نویسد؛ اجرای دوباره بی‌اثر."""
        _u, irr = store_of("آبپاش و اتصالاتِ آبیاری")
        _u2, gym = store_of("باشگاه ورزشی", name="باشگاه", owner="r3-owner2")
        old = {"title": "الف", "logline": f"ب؛ {NOTE}.", "hook": "ج", "category": "tips", "format": "photo"}
        a = StoreIdea.objects.create(store=irr, key="u_old1", data=old, origin="generated")
        b = StoreIdea.objects.create(store=gym, key="u_old2", data=old, origin="generated")
        call_command("ideabank_clean", "--dry-run", stdout=StringIO())
        a.refresh_from_db()
        self.assertIn(NOTE, a.data["logline"])
        out = StringIO()
        call_command("ideabank_clean", stdout=out)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertNotIn("پزشکی", a.data["logline"])
        self.assertIn(NOTE, b.data["logline"])
        self.assertIn("1 ایده پاک شد", out.getvalue())
        out2 = StringIO()
        call_command("ideabank_clean", stdout=out2)
        self.assertIn("0 ایده پاک شد", out2.getvalue())
