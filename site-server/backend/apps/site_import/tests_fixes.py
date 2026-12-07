"""رفعِ ایرادهای ورودِ از سایت: شمارِ اعلام‌شدهٔ سایت بر شمارِ شمرده‌شده مقدم است، ``store_id``/``languages`` نامعتبرِ API خطای ۵۰۰ نمی‌دهد،
ورودِ نیمه‌کارِ مانده بسته می‌شود (``expire_stale``) و ضربانِ ورودِ زنده."""
import datetime as dt
import json
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.products.models import Category
from apps.stores.models import Store

from . import lean, services
from .models import STALE_MESSAGE, SiteImport, SiteImportItem


def snap(declared=("۲۶ خانواده", "۳۲۵ کالا"), counted=318):
    """snapshotِ ساختگی: یک دسته با آمارِ اعلام‌شده و یک محصول با ``counted`` سایز."""
    cat = {"url": "https://acme.example/c1", "name": "اتصالِ سریع", "stats": list(declared)}
    prod = {"url": "https://acme.example/p1", "name": "زانو", "category_path": [{"url": cat["url"], "name": cat["name"]}], "variants": [], "variant_total": counted,
            "images": [], "attributes": {}, "price": 0, "description": "x", "names": {}}
    return {"categories": [cat], "products": [prod]}


class DeclaredCountsTests(SimpleTestCase):
    """شمارِ اعلام‌شدهٔ سایت."""

    def test_declared_counts_parse_persian_and_latin_digits(self):
        """«۲۶ خانواده» و «325 کالا» و جداکننده‌ی هزارگان؛ متنِ بی‌ربط نادیده."""
        self.assertEqual(lean.declared_counts({"stats": ["۲۶ خانواده", "۳۲۵ کالا"]}), {"families": 26, "variants": 325})
        self.assertEqual(lean.declared_counts({"stats": ["1,250 کالا", "نامربوط ۵ چیز"]}), {"variants": 1250})
        self.assertEqual(lean.declared_counts({"stats": []}), {})
        self.assertEqual(lean.declared_counts({}), {})

    def test_declared_wins_over_counted_for_totals(self):
        """سایت ۳۲۵ کالا می‌گوید ولی جدول‌ها ۳۱۸ می‌شمرند ⇒ شمارِ دسته ۳۲۵؛ دسته‌ای که چیزی اعلام نکرده همان شمارش است."""
        s = snap()
        self.assertEqual(lean.category_totals(s)["https://acme.example/c1"], {"families": 26, "variants": 325})
        s["categories"][0]["stats"] = []
        self.assertEqual(lean.category_totals(s)["https://acme.example/c1"], {"families": 1, "variants": 318})

    def test_old_snapshot_with_stored_totals_is_corrected_by_slimming(self):
        """snapshotِ قدیمی (با ``category_totals`` ِ ۳۱۸ ذخیره‌شده) هم در ``slim_snapshot`` با آمارِ اعلام‌شده اصلاح می‌شود."""
        s = snap()
        s["category_totals"] = {"https://acme.example/c1": {"families": 26, "variants": 318}}
        out = lean.slim_snapshot(s, lean.ImportOptions())
        self.assertEqual(out["category_totals"]["https://acme.example/c1"]["variants"], 325)
        self.assertEqual(out["categories"][0]["totals"], {"families": 26, "variants": 325})


class RefreshTotalsTests(TestCase):
    """``services.refresh_totals``: فقط داده‌ی دسته، فقط کلیدِ اعلام‌شده."""

    def setUp(self):
        """فروشگاه، ورودِ ثبت‌شده و snapshot.json ِ آمارِ اعلام‌شده در پوشهٔ موقت."""
        self.data = Path(tempfile.mkdtemp(prefix="si-data-"))
        self.ov = override_settings(NM_DATA_DIR=self.data)
        self.ov.enable()
        self.owner = User.objects.create_user("o-rt", password="x")
        self.store = Store.objects.create(owner=self.owner, name="فروشگاه")
        self.cat = Category.objects.create(store=self.store, name="اتصالِ سریع")
        SiteImport.objects.create(owner=self.owner, store=self.store, url="https://acme.example/", host="acme.example", state=SiteImport.State.DONE)
        out = services.crawl_dir_for("https://acme.example/")
        out.mkdir(parents=True, exist_ok=True)
        (out / "snapshot.json").write_text(json.dumps(snap(), ensure_ascii=False), encoding="utf-8")
        self.item = SiteImportItem.objects.create(store=self.store, kind="category", source_url="https://acme.example/c1", object_id=self.cat.pk,
                                                  data={"families": 26, "variants": 318, "imported": 5, "site_name": "اتصالِ سریع"})

    def tearDown(self):
        """پاک‌سازی."""
        self.ov.disable()
        shutil.rmtree(self.data, ignore_errors=True)

    def test_dry_run_reports_and_real_run_writes_once(self):
        """dry_run می‌گوید ولی نمی‌نویسد؛ اجرای واقعی ۳۱۸ ⇒ ۳۲۵ و ``imported`` را نگه می‌دارد؛ دوباره‌اجرا {}."""
        self.assertEqual(services.refresh_totals(self.store, dry_run=True), {"اتصالِ سریع": ({"families": 26, "variants": 318}, {"families": 26, "variants": 325})})
        self.item.refresh_from_db()
        self.assertEqual(self.item.data["variants"], 318)
        services.refresh_totals(self.store)
        self.item.refresh_from_db()
        self.assertEqual((self.item.data["variants"], self.item.data["imported"]), (325, 5))
        self.assertEqual(services.refresh_totals(self.store), {})

    def test_without_snapshot_or_import_nothing_happens(self):
        """بدونِ snapshot.json یا بدونِ ورود ⇒ {} و هیچ تغییری."""
        shutil.rmtree(self.data / "site_crawls", ignore_errors=True)
        self.assertEqual(services.refresh_totals(self.store), {})
        other = Store.objects.create(owner=self.owner, name="بی‌ورود")
        self.assertEqual(services.refresh_totals(other), {})

    def test_declared_totals_sum_only_top_level_groups_with_declared_stats(self):
        """جمعِ آمارِ اعلام‌شدهٔ سایت (۱۸۷ خانواده / ۲٬۰۹۳ کالا در دادهٔ واقعی): فقط گروه‌های اصلی (depth صفر) که آمار اعلام کرده‌اند؛ زیرگروه و گروهِ بی‌آمار نه؛ بدونِ snapshot ⇒ {}."""
        s = snap()
        s["categories"] += [{"url": "https://acme.example/c2", "name": "شیرآلات", "stats": ["۱۵ خانواده", "۲۱۱ کالا"]},
                            {"url": "https://acme.example/c3", "name": "زیرگروه", "depth": 1, "stats": ["۹۹ خانواده", "۹۹۹ کالا"]},
                            {"url": "https://acme.example/c4", "name": "آبپاش", "stats": []}]
        (services.crawl_dir_for("https://acme.example/") / "snapshot.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(services.declared_totals(self.store), {"families": 41, "variants": 536, "groups": 2})
        shutil.rmtree(self.data / "site_crawls", ignore_errors=True)
        self.assertEqual(services.declared_totals(self.store), {})

    def test_group_sentence_of_the_description_follows_the_snapshot(self):
        """جملهٔ «گروه‌های کالا در سایت: …» با گروه‌های فعلیِ snapshot یکی می‌شود (گروهِ جامانده می‌آید)؛ بقیهٔ توضیح دست‌نخورده؛ دوباره‌اجرا و dry_run چیزی نمی‌نویسد؛ بی‌جمله ⇒ False."""
        s = snap()
        s["categories"].append({"url": "https://acme.example/c2", "name": "آبپاش", "stats": ["۵ خانواده", "۶ کالا"]})
        (services.crawl_dir_for("https://acme.example/") / "snapshot.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        self.store.description = "معرفیِ مالک.\nگروه‌های کالا در سایت: اتصالِ سریع — ۲۶ خانواده، ۳۲۵ کالا.\nپایانِ توضیح."
        self.store.save()
        self.assertTrue(services.refresh_group_sentence(self.store, dry_run=True))
        self.assertIn("— ۲۶ خانواده، ۳۲۵ کالا.\nپایانِ", Store.objects.get(pk=self.store.pk).description)                 # dry_run ننوشت
        self.assertTrue(services.refresh_group_sentence(self.store))
        desc = Store.objects.get(pk=self.store.pk).description
        self.assertEqual(desc, "معرفیِ مالک.\nگروه‌های کالا در سایت: اتصالِ سریع — ۲۶ خانواده، ۳۲۵ کالا؛ آبپاش — ۵ خانواده، ۶ کالا.\nپایانِ توضیح.")
        self.assertFalse(services.refresh_group_sentence(Store.objects.get(pk=self.store.pk)))
        self.store.description = "بدونِ فهرستِ گروه‌ها."
        self.store.save()
        self.assertFalse(services.refresh_group_sentence(self.store))

    def test_group_sentence_of_business_rules_follows_the_snapshot_too(self):
        """«۱) خلاصه» در قوانینِ کسب‌وکارِ پروفایل (دانشِ برند) نسخهٔ جدایی از توضیح است و همان گروه را می‌گیرد؛ بخشِ ۳ و بقیهٔ متن دست‌نخورده (۱۲/۰۷: «آبپاش» در خلاصه نبود)."""
        from apps.stores.models import StoreProfile

        s = snap()
        s["categories"].append({"url": "https://acme.example/c2", "name": "آبپاش", "stats": ["۵ خانواده", "۶ کالا"]})
        (services.crawl_dir_for("https://acme.example/") / "snapshot.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        self.store.description = "معرفی."
        self.store.save()
        prof, _ = StoreProfile.objects.get_or_create(store=self.store)
        prof.business_rules = "۱) خلاصه: معرفی.\nگروه‌های کالا در سایت: اتصالِ سریع — ۲۶ خانواده، ۳۲۵ کالا.\n\n۳) گروه‌ها:\n   - آبپاش — ۵ خانواده، ۶ کالا"
        prof.save()
        store = Store.objects.get(pk=self.store.pk)
        self.assertTrue(services.refresh_group_sentence(store, dry_run=True))
        self.assertNotIn("آبپاش — ۵ خانواده، ۶ کالا.\n", StoreProfile.objects.get(store=store).business_rules)
        self.assertTrue(services.refresh_group_sentence(store))
        rules = StoreProfile.objects.get(store=store).business_rules
        self.assertIn("اتصالِ سریع — ۲۶ خانواده، ۳۲۵ کالا؛ آبپاش — ۵ خانواده، ۶ کالا.\n", rules)
        self.assertIn("۳) گروه‌ها:\n   - آبپاش — ۵ خانواده، ۶ کالا", rules)
        self.assertFalse(services.refresh_group_sentence(Store.objects.get(pk=self.store.pk)))


class ApiRobustnessTests(TestCase):
    """ورودیِ نامعتبرِ API ⇒ ۴۰۰ (نه ۵۰۰)."""

    def setUp(self):
        """کاربر و کلاینت."""
        self.user = User.objects.create_user("u-fx", password="x")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def post(self, body):
        """POST با نگهبانِ شبکه و صفِ Celery ِ ساختگی."""
        with mock.patch("apps.site_import.services.public_guard", return_value=True), mock.patch("apps.site_import.tasks.run_import_task.delay"):
            return self.client.post("/api/v1/site-import/", body, format="json")

    def test_non_numeric_store_id_is_a_persian_400_not_a_500(self):
        """``store_id`` غیرعددی، فهرست یا بولی ⇒ ۴۰۰ با پیامِ فارسی؛ فروشگاهِ ناموجود همچنان ۴۰۴؛ «۳۹» فارسی‌رقم مثلِ عدد."""
        for bad in ("abc", [1], {"a": 1}, True, "1e3"):
            r = self.post({"url": "https://acme.example/", "store_id": bad})
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn("عدد", r.json()["detail"])
        self.assertEqual(self.post({"url": "https://acme.example/", "store_id": 987654}).status_code, 404)
        self.assertEqual(self.post({"url": "https://acme.example/", "store_id": "۹۸۷۶۵۴"}).status_code, 404)

    def test_languages_must_be_a_list_and_anything_else_is_ignored(self):
        """``languages`` عدد یا رشته ⇒ نادیده (پیش‌فرض)، نه ۵۰۰؛ فهرستِ معتبر تا ۳ زبان."""
        self.assertEqual(self.post({"url": "https://acme.example/", "languages": 5}).status_code, 202)
        self.assertEqual(SiteImport.objects.latest("id").languages, [])
        SiteImport.objects.all().update(state=SiteImport.State.DONE)
        self.assertEqual(self.post({"url": "https://acme.example/", "languages": ["fa", "en", "de", "tr"]}).status_code, 202)
        self.assertEqual(SiteImport.objects.latest("id").languages, ["fa", "en", "de"])


class StaleImportTests(TestCase):
    """ورودِ نیمه‌کارِ مانده برای همیشه کاربر را قفل نمی‌کند."""

    def setUp(self):
        """کاربر و کلاینت."""
        self.user = User.objects.create_user("u-stale", password="x")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def age(self, rec, minutes):
        """ضربانِ آخرِ ورود را ``minutes`` دقیقه عقب می‌برد (update: بدونِ auto_now)."""
        SiteImport.objects.filter(pk=rec.pk).update(updated_at=timezone.now() - dt.timedelta(minutes=minutes))

    def test_expire_stale_thresholds(self):
        """CRAWLING/BUILDING بعد از ۲۰ دقیقه، PENDING بعد از ۳۰؛ تازه‌ها و تمام‌شده‌ها دست‌نخورده."""
        crawling = SiteImport.objects.start(self.user, url="https://a.example/", host="a.example", state=SiteImport.State.CRAWLING)
        building = SiteImport.objects.start(self.user, url="https://b.example/", host="b.example", state=SiteImport.State.BUILDING)
        pending = SiteImport.objects.start(self.user, url="https://c.example/", host="c.example")
        done = SiteImport.objects.start(self.user, url="https://d.example/", host="d.example", state=SiteImport.State.DONE)
        self.age(crawling, 25)
        self.age(building, 15)
        self.age(pending, 25)
        self.age(done, 600)
        self.assertEqual(SiteImport.objects.expire_stale(), 1)
        for rec in (crawling, building, pending, done):
            rec.refresh_from_db()
        self.assertEqual((crawling.state, building.state, pending.state, done.state), ("FAILED", "BUILDING", "PENDING", "DONE"))
        self.assertEqual(crawling.message, STALE_MESSAGE)
        self.age(pending, 40)
        self.assertEqual(SiteImport.objects.expire_stale(), 1)

    def test_a_stuck_import_no_longer_blocks_new_ones(self):
        """ورودِ مانده (۱ ساعت بی‌ضربان) ⇒ POSTِ تازه ۲۰۲ (نه ۴۰۹) و ردیفِ قدیمی «ناموفق»؛ ورودِ زنده همچنان ۴۰۹ می‌دهد."""
        stuck = SiteImport.objects.start(self.user, url="https://a.example/", host="a.example", state=SiteImport.State.CRAWLING)

        def post():
            """POSTِ ورودِ تازه."""
            with mock.patch("apps.site_import.services.public_guard", return_value=True), mock.patch("apps.site_import.tasks.run_import_task.delay"):
                return self.client.post("/api/v1/site-import/", {"url": "https://acme.example/"}, format="json")

        self.assertEqual(post().status_code, 409)                       # هنوز زنده
        self.age(stuck, 60)
        self.assertEqual(post().status_code, 202)
        stuck.refresh_from_db()
        self.assertEqual(stuck.state, SiteImport.State.FAILED)

    def test_list_and_detail_close_stale_rows_so_the_card_stops_spinning(self):
        """فهرست و جزئیاتِ API ورودِ مانده را «ناموفق» نشان می‌دهند (کارتِ پنل دیگر «در حالِ خواندن…» نمی‌ماند)."""
        stuck = SiteImport.objects.start(self.user, url="https://a.example/", host="a.example", state=SiteImport.State.CRAWLING)
        self.age(stuck, 60)
        rows = self.client.get("/api/v1/site-import/").json()
        self.assertEqual(rows[0]["state"], "FAILED")
        self.assertEqual(rows[0]["message"], STALE_MESSAGE)
        stuck2 = SiteImport.objects.start(self.user, url="https://b.example/", host="b.example", state=SiteImport.State.BUILDING)
        self.age(stuck2, 60)
        self.assertEqual(self.client.get(f"/api/v1/site-import/{stuck2.pk}/").json()["state"], "FAILED")

    def test_redelivered_task_for_a_closed_import_does_not_run(self):
        """کارِ Celery ِ دوباره‌تحویل‌شده برای ورودِ بسته‌شده (ناموفق/تمام) اجرا نمی‌شود."""
        from .tasks import run_import_task

        rec = SiteImport.objects.start(self.user, url="https://a.example/", host="a.example", state=SiteImport.State.FAILED)
        with mock.patch("apps.site_import.services.run_import") as run:
            out = run_import_task(rec.pk)
        run.assert_not_called()
        self.assertEqual(out["state"], "FAILED")

    def test_heartbeat_touches_updated_at_without_changing_state(self):
        """``_beating``: پیام را لاگ می‌کند و ``updated_at`` را تازه می‌کند (وضعیت و پیام دست‌نخورده)؛ بدونِ رکورد هم بی‌خطاست."""
        rec = SiteImport.objects.start(self.user, url="https://a.example/", host="a.example", state=SiteImport.State.CRAWLING, message="می‌خوانم")
        self.age(rec, 10)
        seen = []
        with mock.patch.object(services, "HEARTBEAT_S", 0.0):
            beat = services._beating(rec, seen.append)
            beat("۲۰ صفحه")
            services._beating(None, seen.append)("بی‌رکورد")
        rec.refresh_from_db()
        self.assertEqual(seen, ["۲۰ صفحه", "بی‌رکورد"])
        self.assertEqual((rec.state, rec.message), ("CRAWLING", "می‌خوانم"))
        self.assertGreater(rec.updated_at, timezone.now() - dt.timedelta(minutes=1))
